"""The repair declared in ``experiments/_predictability-budget/plan.md`` after its first run.

Route 2's step in distance was too coarse. The first run's fits never used Route 2 and are kept;
the numbers that did are made again, against simulations never drawn before. All is SYNTHETIC.

    python -m rupture.pipelines.predictability_budget_repair run --first DIR --work DIR --seconds N
    python -m rupture.pipelines.predictability_budget_repair combine --first DIR --work DIR --out F
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from rupture.pipelines import predictability_budget_check as check
from rupture.pipelines import predictability_budget_judge as judge
from rupture.pipelines.predictability_budget_check import DO, LAWS, Unit, path_of, setup_for, units
from rupture.scoring.predictability_budget import BranchingError
from rupture.scoring.recorded_event.gradient import from_unconstrained

FIRST_CODE = "170c3fdfaf49d584c1ff28e3679dc2ee5ff53b68f22c0fb6a42de91ec88af3e6"
CEILING_SECONDS = 5000.0
FRESH = 1000
"""The first index of the new simulations: the first run stopped far below it."""
BATCHES = {("A2", "C", 0): 60, ("A2", "N", 0): 40, ("A1", "T", 0): 36,
           ("truth", "N", 1000): 400, ("truth", "C", 1000): 400,
           ("truth", "N", 300): 400, ("truth", "C", 300): 400,
           ("truth", "N", 3000): 100, ("truth", "C", 3000): 100}  # fmt: skip


def refits() -> list[Unit]:
    """The fits whose *calculated* estimate is made again."""
    return [u for u in units() if u[0] == "fit" and u[1] in "NC"]


def fresh_units() -> list[Unit]:
    out: list[Unit] = [("route2", law, 0, 0) for law in LAWS]
    for (part, law, size), many in BATCHES.items():
        out += [(part, law, size, FRESH + i) for i in range(many)]
    return out + [("again", *u[1:]) for u in refits()]


def first_run(folder: Path) -> judge.Units:
    out = {}
    for unit in units():
        held = json.loads(path_of(folder, unit).read_text())
        if held["code"] != FIRST_CODE:
            msg = f"{unit} is not of the first run"
            raise RuntimeError(msg)
        out[unit] = held
    return out


def again(fit: dict[str, Any], law: str, size: int) -> dict[str, Any]:
    """Route 2 at a fit's own parameters, as the first run did it, with the finer step."""
    setup = setup_for(law, size)
    p, _ = from_unconstrained(fit["E0"]["x"])
    try:
        time_only, both, kept = check.calculated(p, setup.law, setup.geometry)
    except BranchingError as error:
        return {"calculated_refused": str(error)}
    return {"calculated": {"total": both.per_event, "time": time_only.per_event, "kept": kept}}


def run(first: Path, work: Path, seconds: float) -> bool:
    work.mkdir(parents=True, exist_ok=True)
    held, began = first_run(first), time.monotonic()
    spent = sum(u["processor_seconds"] for u in check.load(work, fresh_units()).values())
    for unit in fresh_units():
        path = path_of(work, unit)
        if path.exists():
            continue
        if spent >= CEILING_SECONDS:
            print("the ceiling of processor time is reached", flush=True)  # noqa: T201
            return True
        if time.monotonic() - began > seconds:
            return False
        start = time.process_time()
        kind, law, size, index = unit
        if kind == "again":
            found = again(held["fit", law, size, index], law, size)
        else:
            found = DO[kind](unit)
        used = time.process_time() - start
        spent += used
        body = {"unit": list(unit), "code": check.code_hash(), "processor_seconds": round(used, 2)}
        partial = path.with_suffix(".partial")
        partial.write_text(json.dumps(body | found))
        partial.replace(path)
        print(f"{path.stem}: {used:.1f} s, {spent:.0f} s so far", flush=True)  # noqa: T201
    return True


def combine(first: Path, work: Path) -> dict[str, Any]:
    """The plan's judge on the kept fits and the fresh comparisons."""
    old, new = first_run(first), check.load(work, fresh_units())
    replaced = {("A2", "N"), ("A2", "C"), ("A1", "T")}
    held = {u: h for u, h in old.items()
            if u[0] not in ("route2", "truth") and u[:2] not in replaced}  # fmt: skip
    for unit in refits():
        fit = {k: v for k, v in held[unit]["E0"].items() if not k.startswith("calculated")}
        done = new.get(("again", *unit[1:]), {})
        extra = {k: v for k, v in done.items() if k.startswith("calculated")}
        held[unit] = held[unit] | {"E0": fit | extra}
    added = [u for u in fresh_units() if u[0] != "again"]
    held |= {u: new[u] for u in added if u in new}
    wanted = [u for u in units() if u in held and u[0] != "route2"] + added
    out = judge.judged(held, wanted)

    # the added rule: B1 against the mean of fresh catalogues at true parameters as well
    pooled = {str(size): judge.pooled_truth(held, size) for size in (300, 1000, 3000)}
    against: dict[str, Any] = {}
    for law in "NC":
        for size in (300, 1000, 3000):
            truth = pooled[str(size)][law]["pooled"]
            rows = judge.cell(held, "fit", law, size) or []
            against[f"{law}-{size}"] = {
                name: judge.summary([judge.estimate(u, name) for u in rows], truth)
                for name in judge.ESTIMATES
            }
    both = {
        name: {size: bool(out["part_b"]["B1"]["useful"][name][size]
                          and all(against[f"{law}-{size}"][name]["useful"] for law in "NC"))
               for size in (300, 1000, 3000)}
        for name in judge.ESTIMATES
    }  # fmt: skip
    from_size = {
        name: next(size for size in useful if useful[size] and useful.get({300: 1000, 1000: 3000}
                   .get(size, size)))
        for name, useful in both.items() if (useful[300] and useful[1000])
        or (useful[1000] and useful[3000])
    }  # fmt: skip
    out["b1_against_both_truths"] = {
        "pooled_truth": pooled, "against_pooled": against, "useful": both, "from": from_size,
        "passed": bool(from_size),
    }  # fmt: skip
    if out["part_b"]["B1"]["passed"] and not from_size and not out["verdict"].startswith("no"):
        out["verdict"] = "drop: no estimate is useful against both truths"
    out |= {
        "first_run": {"evidence": "docs/evidence/predictability_budget.json", "code": FIRST_CODE},
        "ceiling_seconds": CEILING_SECONDS,
        "processor_seconds": round(sum(u["processor_seconds"] for u in new.values()), 1),
        "not_run": ["{}-{}-{}-{}".format(*u) for u in fresh_units() if u not in new],
    }
    # what the first run's file already holds is not written twice
    out["per_catalogue"] = {k: v for k, v in out["per_catalogue"].items() if k.startswith("truth")}
    out["calculated_again"] = {
        "{}-{}-{:03d}".format(*u[1:]): h.get("calculated") for u, h in new.items()
        if u[0] == "again"
    }  # fmt: skip
    return out


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("verb", choices=("run", "combine"))
    parser.add_argument("--first", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=60.0)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if args.verb == "run":
        return 0 if run(args.first, args.work, args.seconds) else 3
    found = combine(args.first, args.work)
    args.out.write_text(json.dumps(found, indent=1, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

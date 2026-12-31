"""ETAS-I against a plain ETAS whose fit takes the catalogue as complete. **SYNTHETIC.**

``experiments/_fitted-recovery/followup-plan.md`` declared this before the code. The E0 of
:mod:`rupture.pipelines.fitted_recovery` is told the completeness curve by its thinned expected
count. The one fitted here, ``E0c``, is told nothing: every level is 0 in its fit. It is then scored
like the others, whose scores are read from that run's evidence::

    python -m rupture.pipelines.fitted_recovery_followup run --work DIR
    python -m rupture.pipelines.fitted_recovery_followup combine --work DIR --out FILE
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from rupture.domain.recorded_events import LevelSteps
from rupture.pipelines.fitted_recovery import (
    END,
    RIGHT,
    WRONG,
    base_of,
    column,
    draw,
    gain,
    later,
    one_start,
    pooled,
    training,
    under,
    verdicts,
)
from rupture.pipelines.recorded_event_fit import FREE, Scored
from rupture.scoring.recorded_event.gradient import ALPHA, model_at, to_unconstrained

# Declared in the plan before the code. Do not edit after a run.
CATALOGUES = 32
CEILING_HOURS = 0.5
FIRST_RUN = Path("docs/evidence/fitted_recovery.json")


def as_if_complete(known: Scored) -> Scored:
    """The same recorded rows with no completeness curve: all are targets, nothing is thinned."""
    rows = known.catalogue
    whole = dataclasses.replace(rows, level=np.zeros(len(rows), dtype=np.int64))
    flat = LevelSteps(edges=np.asarray(known.steps.window), level=np.zeros(1, dtype=np.int64))
    return dataclasses.replace(known, catalogue=whole, steps=flat)


def unit(world: str, index: int) -> dict[str, Any]:
    cat = draw(world, index)
    known = as_if_complete(training(cat, RIGHT))
    fit = one_start("E0", known, known.start("g", "E0"), FREE["E0"])
    seen = under(cat, RIGHT, before=END)
    scored = None if fit is None else later(model_at(base_of("E0"), fit["x"]), seen)
    truth = to_unconstrained(cat.setup.parameters)
    return {"fit": fit, "later": scored, "true alpha": float(truth[ALPHA])}


def run(work: Path) -> int:
    """What is not there yet. 3 if the ceiling stopped it. No result is shown."""
    work.mkdir(parents=True, exist_ok=True)
    spent = 0.0
    for name in (f"{w}-{i:03d}" for i in range(CATALOGUES) for w in "AP"):
        path = work / f"{name}.json"
        if not path.exists():
            if spent >= CEILING_HOURS * 3600.0:
                return 3
            began = time.process_time()
            made = unit(name[0], int(name[2:]))
            made["processor_seconds"] = round(time.process_time() - began, 1)
            path.write_text(json.dumps(made, allow_nan=False) + "\n", encoding="utf-8")
        spent += float(json.loads(path.read_text(encoding="utf-8"))["processor_seconds"])
    return 0


def judge(units: Sequence[Mapping[str, Any]], first: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The plan's verdicts for one world. ``first`` holds the first run's units, in order."""
    both = zip(units, first, strict=True)
    rows = [{**f["later"], "E0c": u["later"]} for u, f in both if u["later"] is not None]
    won, lost = (column(rows, m) - column(rows, "E0c") for m in ("E1", "T"))
    share = pooled(won, lost)
    ahead = gain(rows, "E1", "E0c")
    off = [u["fit"]["x"][ALPHA] - u["true alpha"] for u in units if u["fit"]]
    return {
        "catalogues": len(rows),
        "left_out": len(units) - len(rows),
        "E1 less E0c": ahead,
        "T less E0c": gain(rows, "T", "E0c"),
        "share R": share,
        "D: E0 less E0c": gain(rows, "E0", "E0c"),
        "E1 less E0, the same catalogues": gain(rows, "E1", "E0"),
        "expected over observed of E0c": float(
            column(rows, "E0c", "expected").sum() / column(rows, "E0c", "n").sum()
        ),
        "mean error of alpha": float(np.mean(off)),
        "its standard error": float(np.std(off, ddof=1) / np.sqrt(len(off))),
        "verdicts": verdicts(ahead, [share]),
    }


def wrong_curves(
    world: str, units: Sequence[Mapping[str, Any]], first: Mapping[str, Any]
) -> dict[str, Any]:
    """Not in the plan: asked for by the review once the results were known, and with no new fit.
    E0c, whose fit no curve enters, scored under each wrong curve beside the stored E0 and E1."""
    out: dict[str, Any] = {}
    for name, offset in WRONG.items():
        rows = []
        for index, made in enumerate(units):
            stored = first.get(f"wrong-{world}-{index:03d}")
            if stored is None or made["fit"] is None:
                continue
            seen = under(draw(world, index), offset, before=END)
            scored = later(model_at(base_of("E0"), made["fit"]["x"]), seen)
            rows.append({**stored[name]["later"], "E0c": scored})
        out[name] = {
            "catalogues": len(rows),
            "E0 less E0c": gain(rows, "E0", "E0c"),
            "E1 less E0c": gain(rows, "E1", "E0c"),
        }
    return out


def combine(work: Path, first_run: Path = FIRST_RUN) -> dict[str, Any]:
    first = json.loads(first_run.read_text(encoding="utf-8"))["units"]
    names = [f"{w}-{i:03d}" for w in "AP" for i in range(CATALOGUES)]
    units = {n: json.loads((work / f"{n}.json").read_text(encoding="utf-8")) for n in names}
    return {
        "label": "SYNTHETIC",
        "plan": "experiments/_fitted-recovery/followup-plan.md",
        "processor_hours": round(sum(u["processor_seconds"] for u in units.values()) / 3600.0, 2),
        "answers": {
            w: judge(
                [units[n] for n in names if n[0] == w],
                [first[f"fitted-{n}"] for n in names if n[0] == w],
            )
            for w in "AP"
        },
        "post hoc: under a wrong curve": {
            w: wrong_curves(w, [units[n] for n in names if n[0] == w], first) for w in "AP"
        },
        "units": units,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("run", "combine"))
    parser.add_argument("--work", type=Path, default=Path("data/interim/fitted-recovery-followup"))
    parser.add_argument("--out", type=Path, default=Path("docs/evidence/fitted_recovery_e0c.json"))
    args = parser.parse_args(argv)
    if args.command == "run":
        return run(args.work)
    made = json.dumps(combine(args.work), indent=1, allow_nan=False)
    args.out.write_text(made + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

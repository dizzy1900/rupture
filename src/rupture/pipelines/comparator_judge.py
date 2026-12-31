"""Judges the units of :mod:`rupture.pipelines.comparator_check` by the plan's marks. SYNTHETIC."""

from __future__ import annotations

import argparse
import functools
import json
import math
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

from rupture.pipelines.comparator_check import (
    MANY,
    PARTS,
    SEED,
    TRUTH,
    WORLDS,
    code,
    unit_file,
    unit_slopes,
)


def pooled(which: str, work: Path, rounds: int = 4) -> dict[str, Any]:
    """The best common values over the forty catalogues, by Newton's method from the truth."""
    x = np.log([*TRUTH[which], 1.0])
    for number in range(rounds + 1):
        name = f"pooled-{which}-{number}"
        units = [
            unit_file(work, name, i, functools.partial(unit_slopes, which, i, x.tolist()))
            for i in range(MANY)
        ]
        slopes = np.array([u["slope"] for u in units])
        curve = np.sum([u["curve"] for u in units], axis=0)
        step = np.linalg.solve(-curve, slopes.sum(axis=0))
        if number == rounds or np.max(np.abs(step)) < 0.002:
            break
        x = x + np.clip(step, -0.5, 0.5)
    inverse = np.linalg.inv(-curve)
    error = np.sqrt(np.diag(inverse @ (slopes.T @ slopes) @ inverse))
    away = x - np.log([*TRUTH[which], 1.0])
    return {
        "best": np.exp(x).tolist(), "log_minus_truth": away.tolist(),
        "standard_error": error.tolist(),
        "last_step": float(np.max(np.abs(step))), "rounds": number,
        "standard_errors_away": (away / error).tolist(),
    }  # fmt: skip


def judge_own(which: str, units: Sequence[dict[str, Any]], pool: dict[str, Any]) -> dict[str, Any]:
    fits = units[:MANY]
    limit = {"C2": 7.81, "C3": 9.49}[which]
    short = [2.0 * (max(u["fit"]["score"], u["from_truth"]["score"]) - u["at_truth"]) for u in fits]
    behind = [u["from_truth"]["score"] - u["fit"]["score"] for u in fits]
    factors = np.exp(np.abs(pool["log_minus_truth"]))
    allowed = [2.0, 2.0] if which == "C2" else [2.0, 1.5, 2.0]
    inside = int(np.sum(np.array(short) < limit))
    near = bool(
        np.max(np.abs(pool["standard_errors_away"])) <= 3.0 and np.all(factors[:-1] <= allowed)
    )
    reject = float(np.mean([u["p"] < 0.05 for u in units]))
    count = np.array([u["targets"] for u in units], dtype=float)
    hoped = np.array([u["expected"] for u in units])
    ratio = float(hoped.mean() / count.mean())
    error = float(np.std(hoped - ratio * count, ddof=1) / math.sqrt(len(units)) / count.mean())
    reached = int(np.sum(np.array(behind) <= 0.1))
    return {
        "recovery": {
            "pooled": pool, "limit": limit, "within_limit": inside, "of": len(fits),
            "passed": near and inside >= 34,
        },
        "own_law": {
            "catalogues": len(units), "rejected_share": reject, "compensator_over_count": ratio,
            "standard_error": error, "thrown": int(sum(u["thrown"] for u in units)),
            "mean_targets": float(count.mean()),
            "passed": 0.02 <= reject <= 0.09 and abs(ratio - 1.0) <= 3.0 * error,
        },
        "search": {
            "reached": reached, "of": len(fits), "worst_behind": float(np.max(behind)),
            "mean_evaluations": float(np.mean([u["fit"]["evaluations"] for u in fits])),
            "mean_seconds": float(np.mean([u["fit_seconds"] for u in fits])),
            "at_edge": int(sum(u["fit"]["at_edge"] for u in fits)), "passed": reached >= 36,
        },
        "at_limit": float(np.mean([u["at_limit"] for u in units])),
        "at_floor": float(np.mean([u["at_floor"] for u in units])),
    }  # fmt: skip


def judge_scales(units: Sequence[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name in ("background", "triggered"):
        values = np.array([u[name] for u in units])
        error = float(values.std(ddof=1) / math.sqrt(values.size))
        mean = float(values.mean())
        good = abs(mean) <= 3.0 * error and abs(mean) <= 0.05
        out[name] = {"mean_log": mean, "standard_error": error, "passed": good}
    return out | {"passed": all(v["passed"] for v in out.values())}


def describe_worlds(units: Sequence[dict[str, Any]]) -> dict[str, Any]:
    out = {}
    for name in WORLDS:
        mine = [u for u in units if u["world"] == name]
        gains = {k: np.array([u["gain"][k] for u in mine]) for k in ("C1", "C2", "C3")}
        out[name] = {
            "catalogues": len(mine),
            "mean_targets": float(np.mean([u["targets"] for u in mine])),
            "gain": {
                k: {"mean": float(v.mean()), "se": float(v.std(ddof=1) / math.sqrt(v.size)),
                    "positive": int(np.sum(v > 0.0))}
                for k, v in gains.items()
            },
            "at_limit": {
                k: float(np.mean([u["at_limit"][k] for u in mine])) for k in ("C1", "C2", "C3")
            },
        }  # fmt: skip
    return out


def combine(work: Path) -> dict[str, Any]:
    units: dict[str, list[dict[str, Any]]] = {}
    for part, (count, _) in PARTS.items():
        paths = [work / f"{part}-{i:03d}.json" for i in range(count)]
        units[part] = [json.loads(p.read_text()) for p in paths]
        if any(u["code"] != code() for u in units[part]):
            msg = f"{part}: a unit was made by other code"
            raise RuntimeError(msg)
    pool = {which: pooled(which, work) for which in ("C2", "C3")}

    def worst(part: str, what: str) -> float:
        each = (d for u in units[part] for d in u["differences"].values())
        return max(float(d[what]) for d in each if what in d)

    changed = {k: sum(u["changed"][k] for u in units["ahead"]) for k in ("C1", "C2", "C3")}
    caught = {k: sum(u["caught"][k] for u in units["ahead"]) for k in ("C1", "C2", "C3")}
    nest = {k: worst("nesting", k) for k in ("log_rate", "compensator")}
    slow = {k: worst("slow", k) for k in ("log_rate", "compensator", "factor")}
    own = {w: judge_own(w, units[f"own-{w}"], pool[w]) for w in ("C2", "C3")}
    marks = {
        "B1": nest["log_rate"] <= 1e-10 and nest["compensator"] <= 1e-7,
        "B2": slow["log_rate"] <= 1e-8 and max(slow["compensator"], slow["factor"]) <= 1e-6,
        "B3": not any(changed.values()) and all(caught.values()),
        "B4": own["C2"]["recovery"]["passed"],
        "B5": own["C3"]["recovery"]["passed"],
        "B6": judge_scales(units["scales"])["passed"],
        "B7": own["C2"]["own_law"]["passed"] and own["C3"]["own_law"]["passed"],
        "B8": own["C2"]["search"]["passed"] and own["C3"]["search"]["passed"],
    }
    return {
        "synthetic": True, "plan": "experiments/_forecaster-stage-2/comparator-plan.md",
        "seed": SEED, "code_sha256": code(), "marks": marks,
        "nesting": {"worst": nest, "units": [u["differences"] for u in units["nesting"]]},
        "slow": {"worst": slow, "targets": [u["targets"] for u in units["slow"]]},
        "ahead": {"instants": sum(u["instants"] for u in units["ahead"]), "changed": changed,
                  "caught_in_the_wrong_version": caught,
                  "rates_compared": sum(u["rates_compared"] for u in units["ahead"])},
        "own": own, "scales": judge_scales(units["scales"]),
        "worlds": describe_worlds(units["worlds"]),
        "cost": {k: units["cost"][0][k] for k in ("targets", "processor_seconds")},
        "processor_hours": sum(
            json.loads(p.read_text())["seconds"] for p in work.glob("*.json")
        ) / 3600.0,
    }  # fmt: skip


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    found = combine(args.work)
    args.out.write_text(json.dumps(found, indent=1) + "\n")
    print(json.dumps(found["marks"]))  # noqa: T201
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

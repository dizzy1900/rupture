"""Whether the engine change of ADR-0098 moves the SYNTHETIC evidence of ADR-0097. Marks R1 and R2.

The evidence was made before that change and is bound to the code that made it. ::

    python -m rupture.pipelines.first_fit_check run --part starts --indices 0:4 --work NEW
    python -m rupture.pipelines.first_fit_check run --part starts --indices 24:28 --work NEW
    python -m rupture.pipelines.first_fit_check run --part floors --indices 100:102 --work NEW
    python -m rupture.pipelines.first_fit_engine_check --evidence FILE --rerun NEW --out FILE

The marks were declared in ``experiments/_first-fit/synthetic-plan.md`` before this code.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from rupture.pipelines import first_fit_check as check
from rupture.pipelines.first_fit_order import ORDER, run_in_order
from rupture.pipelines.recorded_event_fit import (
    SAME_MAXIMUM,
    SHARE,
    Model,
    Scored,
    best_of,
    score_of,
)
from rupture.scoring.recorded_event.background import BackgroundMap
from rupture.scoring.recorded_event.gradient import OMEGA, OMEGA_RANGE, model_at
from rupture.scoring.recorded_event.score import evaluate

SAME_SCORE, SAME_END = 1e-6, 1e-3
RERUN_STARTS = (0, 1, 2, 3, 24, 25, 26, 27)
RERUN_FLOORS = (100, 101)
REPAIRED = 1e-4
"""ADR-0098 changed the integral for ``omega`` between 0 and this."""


def score_at(x: Sequence[float], model: Model, held: BackgroundMap | None, s: Scored) -> float:
    table = evaluate(
        model_at(check._base(model, held), np.asarray(x)), s.catalogue, s.law, s.steps, s.geometry,
        [s.window], options=check.FAST, in_sample=True,
    )  # fmt: skip
    return float(table.total())


def _of_starts(unit: Mapping[str, Any]) -> Iterator[tuple[dict[str, Any], float]]:
    scored = check.inputs_of(check.draw(unit["index"])[0])
    e1 = unit["fits"]["E1"]
    names = [n for n in e1 if n != "o"]
    held = check.map_under(np.asarray(e1[best_of(e1, names)]["x"]), scored)
    for model, fits in unit["fits"].items():
        for fit in fits.values():
            yield fit, score_at(fit["x"], model, held if model == "E2" else None, scored)


def _of_floors(unit: Mapping[str, Any]) -> Iterator[tuple[dict[str, Any], float]]:
    index = unit["index"]
    cat, truth, _ = check.draw(index)
    versions = {
        "kept": check.inputs_of(cat),
        "rounded": check.rounded(cat),
        "jittered": check.rounded(cat, np.random.default_rng([check.SEED, index, 1])),
    }
    for name, scored in versions.items():
        held = check.map_under(truth[:SHARE], scored)
        part = unit["versions"][name]
        for fit in (*part["with_floors"].values(), part["without_floors"]):
            yield fit, score_at(fit["x"], "E2", held, scored)


def scored_again(units: Mapping[str, Sequence[Mapping[str, Any]]]) -> dict[str, Any]:
    """Mark R1."""
    points, near, worst = 0, 0, 0.0
    for part, them in units.items():
        for unit in them:
            for fit, again in (_of_floors if part == "floors" else _of_starts)(unit):
                points += 1
                gap = abs(again - fit["score"])
                worst = max(worst, gap if math.isfinite(gap) else math.inf)
                low, high = OMEGA_RANGE
                omega = low + (high - low) / (1.0 + math.exp(-fit["x"][OMEGA]))
                near += 0.0 < omega < REPAIRED
    return {
        "final_points": points,
        "with_omega_in_the_repaired_range": near,
        "largest_change_nats": worst,
        "passed": worst <= SAME_SCORE,
    }


def _verdict(unit: Mapping[str, Any]) -> dict[str, Any]:
    out = {}
    for model, order in ORDER.items():
        fits = unit["fits"][model]
        done = "".join(run_in_order(order, fits))
        out[model] = [
            done,
            check.miss_of(fits, done) > SAME_MAXIMUM,
            check.agrees(fits, order[:2]),
            check.miss_of(fits, order[:2]) > SAME_MAXIMUM,
        ]
    return out


def _pairs(
    old: Mapping[str, Any], new: Mapping[str, Any]
) -> Iterator[tuple[str, dict[str, Any], dict[str, Any]]]:
    if "fits" in old:
        for model, fits in old["fits"].items():
            for name, fit in fits.items():
                yield f"{old['index']} {model} {name}", fit, new["fits"][model][name]
    else:
        for version, part in old["versions"].items():
            for name, fit in part["with_floors"].items():
                again = new["versions"][version]["with_floors"][name]
                yield f"{old['index']} {version} {name}", fit, again


def ran_again(old: Sequence[Mapping[str, Any]], new: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Mark R2."""
    differ, identical, count, worst, verdicts = [], 0, 0, 0.0, True
    for one, two in zip(old, new, strict=True):
        for name, a, b in _pairs(one, two):
            count += 1
            identical += a["x"] == b["x"]
            gap = abs(score_of(a) - score_of(b)) if a["failure"] is None else math.inf
            worst = max(worst, gap)
            if not (
                gap <= SAME_END
                and a["on_the_box"] == b["on_the_box"]
                and a["failure"] == b["failure"]
            ):
                differ.append(
                    {"fit": name, "nats": gap, "bounds": [a["on_the_box"], b["on_the_box"]]}
                )
        if "fits" in one:
            verdicts &= _verdict(one) == _verdict(two)
    return {
        "fits": count,
        "bit_identical": identical,
        "largest_change_nats": worst,
        "fits_that_differ": differ,
        "same_misses_agreement_and_starts_run": verdicts,
        "passed": not differ and verdicts,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="first_fit_engine_check", description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--rerun", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    options = parser.parse_args(argv)
    evidence = json.loads(options.evidence.read_text(encoding="utf-8"))
    stored = {
        (part, u["index"]): u for part in ("starts", "floors") for u in evidence["units"][part]
    }
    chosen = [("starts", i) for i in RERUN_STARTS] + [("floors", i) for i in RERUN_FLOORS]
    again = [check.read_units(options.rerun, part, [i])[0] for part, i in chosen]
    result = {
        "label": "SYNTHETIC",
        "evidence_code": evidence["code"],
        "this_code": check.code(),
        "R1": scored_again(evidence["units"]),
        "R2": ran_again([stored[k] for k in chosen], again),
    }
    options.out.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

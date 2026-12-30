"""Do the era tests proposed for version 2 of the repaired recipe help, and what do they harm?

SYNTHETIC catalogues only (ADR-0090). The beds, the quantities and the marks were committed in
``experiments/_drafts/era-aligned-v2-synthetic-plan.md`` before this module existed. Every rule
sees the same catalogues.

``python -m rupture.pipelines.repaired_v2_rule_check run`` works through the beds and stops at
its budget with exit code 3; run it again to go on. ``judge`` turns the rows into evidence.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy.stats import norm

from rupture.domain.magnitude_grid import bin_index
from rupture.pipelines.baseline_recipe import EraTest, decide_arrays, era_start
from rupture.pipelines.repaired_baseline import run_pending, say, write_json
from rupture.pipelines.repaired_rule_check import Bed, _published_b, _tinti, draw
from rupture.pipelines.repaired_v2 import LOWEST_BIN, RECENT, RECENT_QUIET, EraRule, alarms

FloatArray = npt.NDArray[np.float64]

LABEL = "SYNTHETIC: simulated catalogues with declared parameters; no observation enters"
SEED = 20261230
CATALOGUES = 400
CUTOFFS = (2015.0, 2022.0)
MAINSHOCK = 7.8
RECORDED_ENOUGH = 0.9
QUANTITIES = ("b_error", "rate_error", "split", "admitted", "sequence_lost", "targets")

RULES: dict[str, EraTest] = {
    "v1": era_start,
    "L": LOWEST_BIN,
    "R1": RECENT,
    "R2": RECENT_QUIET,
    "L+R1": EraRule(lowest_bin=True, first_year=3),
    "L+R2": EraRule(lowest_bin=True, first_year=3, quiet_days=30.0),
}


@dataclass(frozen=True, slots=True)
class Case:
    """``step`` is years before the cutoff; ``"random"`` a random year; None no step."""

    name: str
    group: str
    bed: Bed
    step: float | str | None = None
    mainshock: float | None = None  # years before the cutoff


CASES = (
    Case("10/yr, +0.2", "fault L", Bed(10, 1.0, 4.3, 4.5), "random"),
    Case("10/yr, +0.3", "fault L", Bed(10, 1.0, 4.3, 4.6), "random"),
    Case("6/yr, +0.3", "fault L", Bed(6, 1.0, 4.3, 4.6), "random"),
    Case("17/yr, +0.6, step 5 years back", "fault R", Bed(17, 1.1, 4.4, 5.0), 5.0),
    Case("10/yr, +0.7, step 7 years back", "fault R", Bed(10, 1.0, 4.3, 5.0), 7.0),
    Case("17/yr", "clean", Bed(17, 1.1, 4.4, 5.0)),
    Case("10/yr", "clean", Bed(10, 1.0, 4.3, 5.0)),
    Case("6/yr", "clean", Bed(6, 1.0, 4.3, 5.0)),
    Case("17/yr, sequence 6.7 years back", "sequence", Bed(17, 1.1, 4.4, 5.0), None, 6.7),
    Case("17/yr, sequence 4.0 years back", "sequence", Bed(17, 1.1, 4.4, 5.0), None, 4.0),
    Case("17/yr, +0.6", "old fault", Bed(17, 1.1, 4.4, 5.0), "random"),
    Case("10/yr, +0.7", "old fault", Bed(10, 1.0, 4.3, 5.0), "random"),
    Case("17/yr, two steps", "report", Bed(17, 1.1, 4.4, 5.2, middle=4.7), "random"),
    Case("10/yr, +0.7, step 5 years back", "report", Bed(10, 1.0, 4.3, 5.0), 5.0),
)


def recorded_share(bed: Bed, cut: int) -> float:
    """Chance that an early event in bin ``cut`` was recorded, under the bed's detection law."""
    m = (cut + np.linspace(-0.475, 0.475, 20)) * 0.1
    weight = np.exp(-bed.b * math.log(10) * (m - m[0]))
    seen = norm.cdf((m - (bed.early - 0.05) + 2 * bed.softness) / bed.softness)
    return float((seen * weight).sum() / weight.sum())


def one_catalogue(
    rng: np.random.Generator, case: Case, cutoff: float
) -> tuple[FloatArray, FloatArray, float | None]:
    step: float | None
    if case.step == "random":
        step = float(np.floor(rng.uniform(1980, cutoff - 9)))  # to ten years before the cutoff
    else:
        step = None if case.step is None else cutoff - float(case.step)
    if case.mainshock is None:
        t, m = draw(rng, case.bed, cutoff, step)
        return t, m, step
    when = cutoff - case.mainshock
    bed = Bed(case.bed.rate, case.bed.b, case.bed.late, case.bed.early, burst=(when, 450, 3.0))
    t, m = draw(rng, bed, cutoff, step)
    return np.append(t, when), np.append(m, MAINSHOCK), step


def run_case(case: Case, cutoff: float, seed: int, catalogues: int) -> dict[str, Any]:
    rng = np.random.default_rng([seed, CASES.index(case), int(cutoff)])
    rows: dict[str, list[list[float]]] = {name: [] for name in RULES}
    published = []
    raised = []  # added after the marks were judged: how often version 2's two alarms are raised
    complete_after = 6.0 if case.bed.middle is not None else 0.0
    for _ in range(catalogues):
        t, m, step = one_catalogue(rng, case, cutoff)
        bins = bin_index(m)
        published.append(_published_b(m) - case.bed.b)
        for name, test in RULES.items():
            d = decide_arrays(t, m, lambda k: cutoff - k, refuse_query_floor=False, era_test=test)
            if name == "v1":
                raised.append(
                    [a is not None for a in alarms(t, bins, d.cut, lambda k: cutoff - k, d.start)]
                )
            begins = 1976.0 if d.start is None else d.start
            kept = bins[(t >= begins) & (bins >= d.cut)]
            true_rate = case.bed.rate * 10 ** (-case.bed.b * (d.cut * 0.1 - case.bed.late))
            incomplete = step is not None and begins <= step + complete_after - 3
            rows[name].append(
                [
                    _tinti(kept, d.cut) - case.bed.b,
                    math.log(kept.size / (cutoff - begins) / true_rate),
                    float(d.start is not None),
                    float(incomplete and recorded_share(case.bed, d.cut) < RECORDED_ENOUGH),
                    float(case.mainshock is not None and begins > cutoff - case.mainshock),
                    float(kept.size),
                ]
            )
    out: dict[str, Any] = {}
    for name, values in rows.items():
        column = dict(zip(QUANTITIES, np.asarray(values).T, strict=True))
        out[name] = {
            "mean_b_error": float(column["b_error"].mean()),
            "mean_square_b_error": float((column["b_error"] ** 2).mean()),
            "mean_rate_error": float(column["rate_error"].mean()),
            "mean_square_rate_error": float((column["rate_error"] ** 2).mean()),
            "split_found": float(column["split"].mean()),
            "incomplete_era_admitted": float(column["admitted"].mean()),
            "sequence_lost": float(column["sequence_lost"].mean()),
            "median_targets": float(np.median(column["targets"])),
            "fewest_targets": float(column["targets"].min()),
        }
    e = np.asarray(published)
    out["published"] = {
        "mean_b_error": float(e.mean()),
        "mean_square_b_error": float((e**2).mean()),
    }
    return {
        "case": case.name,
        "group": case.group,
        "cutoff": cutoff,
        "catalogues": catalogues,
        "seed": seed,
        "rules": out,
        "alarms": dict(
            zip(("lowest_bin", "recent_step"), np.mean(raised, axis=0).tolist(), strict=True)
        ),
    }


# ------------------------------------------------------------------ marks
def _rms(rows: Sequence[dict[str, Any]], rule: str, what: str) -> float:
    return math.sqrt(float(np.mean([r["rules"][rule][f"mean_square_{what}_error"] for r in rows])))


def _mean(rows: Sequence[dict[str, Any]], rule: str, key: str) -> float:
    return float(np.mean([r["rules"][rule][key] for r in rows]))


def judge(rows: Sequence[dict[str, Any]], rule: str) -> dict[str, Any]:
    """Marks L1, L2, S1, S2 and N1 to N4 for one rule. Marks of a fault it does not claim to
    repair are computed all the same; :func:`verdict` says which ones it needs."""
    of = {
        g: [r for r in rows if r["group"] == g]
        for g in ("fault L", "fault R", "clean", "sequence", "old fault")
    }

    def worst(groups: Sequence[str], what: str) -> float:
        return max(_rms([r], rule, what) / _rms([r], "v1", what) for g in groups for r in of[g])

    admitted = _mean(of["fault L"], rule, "incomplete_era_admitted")
    admitted_v1 = _mean(of["fault L"], "v1", "incomplete_era_admitted")
    rms_l = {k: (_rms(of["fault L"], rule, k), _rms(of["fault L"], "v1", k)) for k in ("b", "rate")}
    bias, bias_v1 = (_mean(of["fault R"], x, "mean_b_error") for x in (rule, "v1"))
    rms_r = {x: _rms(of["fault R"], x, "b") for x in (rule, "v1", "published")}
    false = [r["rules"][rule]["split_found"] for r in (*of["clean"], *of["sequence"])]
    lost = [r["rules"][rule]["sequence_lost"] for r in of["sequence"]]
    clean_b, clean_rate = worst(("clean", "sequence"), "b"), worst(("clean",), "rate")
    old_b, old_rate = worst(("old fault",), "b"), worst(("old fault",), "rate")
    return {
        "L1": {
            "passed": admitted <= 0.75 * admitted_v1,
            "admitted": admitted,
            "admitted_v1": admitted_v1,
        },
        "L2": {
            "passed": all(new <= old for new, old in rms_l.values()),
            "rms_b_and_v1": rms_l["b"],
            "rms_rate_and_v1": rms_l["rate"],
        },
        "S1": {
            "passed": abs(bias) <= 0.05 and abs(bias) <= 0.5 * abs(bias_v1),
            "mean_b_error": bias,
            "mean_b_error_v1": bias_v1,
        },
        "S2": {
            "passed": rms_r[rule] < min(rms_r["v1"], rms_r["published"]) or rule == "v1",
            "rms_b": rms_r,
        },
        "N1": {
            "passed": max(false) <= 0.10,
            "largest_false_split": max(false),
            "mean_false_split": float(np.mean(false)),
        },
        "N2": {
            "passed": max(clean_b, clean_rate) <= 1.10,
            "worst_rms_b_ratio": clean_b,
            "worst_rms_rate_ratio": clean_rate,
        },
        "N3": {"passed": max(lost) <= 0.05, "largest_sequence_lost": max(lost)},
        "N4": {
            "passed": max(old_b, old_rate) <= 1.10,
            "worst_rms_b_ratio": old_b,
            "worst_rms_rate_ratio": old_rate,
        },
    }


NEEDS = {
    "L": ("L1", "L2", "N1", "N2", "N3", "N4"),
    "R1": ("S1", "S2", "N1", "N2", "N3", "N4"),
    "R2": ("S1", "S2", "N1", "N2", "N3", "N4"),
    "L+R1": ("N1", "N2", "N3", "N4"),
    "L+R2": ("N1", "N2", "N3", "N4"),
}


def verdict(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for rule, needed in NEEDS.items():
        marks = judge(rows, rule)
        failed = [k for k in needed if not marks[k]["passed"]]
        out[rule] = {"needs": needed, "failed": failed, "passed": not failed, "marks": marks}
    return out


# ------------------------------------------------------------------ command line
def _path(work: Path, seed: int, catalogues: int, index: int, cutoff: float) -> Path:
    return work / "v2-rules" / f"{seed}-{catalogues}-{index:02d}-{cutoff:.0f}.json"


def pending(work: Path, seed: int, catalogues: int) -> Iterator[Callable[[float], None]]:
    for i, case in enumerate(CASES):
        for cutoff in CUTOFFS:
            path = _path(work, seed, catalogues, i, cutoff)
            if path.exists():
                continue

            def task(
                _left: float, path: Path = path, case: Case = case, cutoff: float = cutoff
            ) -> None:
                write_json(path, run_case(case, cutoff, seed, catalogues))
                say(f"SYNTHETIC {case.name} to {cutoff:.0f}")

            yield task


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m rupture.pipelines.repaired_v2_rule_check")
    parser.add_argument("command", choices=("run", "judge"))
    parser.add_argument("--work", type=Path, default=Path(".scratch/repaired-v2"))
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--catalogues", type=int, default=CATALOGUES)
    parser.add_argument("--budget", type=float, default=50.0, help="seconds before stopping")
    parser.add_argument(
        "--out", type=Path, default=Path("reports/repaired-baseline-v2/synthetic-rules.json")
    )
    args = parser.parse_args()
    if args.command == "run":
        sys.exit(run_pending(pending(args.work, args.seed, args.catalogues), args.budget))
    rows = [
        json.loads(
            _path(args.work, args.seed, args.catalogues, i, cutoff).read_text(encoding="utf-8")
        )
        for i in range(len(CASES))
        for cutoff in CUTOFFS
    ]
    found = verdict(rows)
    for rule, v in found.items():
        say(f"{rule}: passed={v['passed']} failed={v['failed']}")
    write_json(args.out, {"label": LABEL, "seed": args.seed, "verdict": found, "beds": rows})


if __name__ == "__main__":
    main()

"""How the ``era-aligned-v1`` rule behaves: on SYNTHETIC catalogues, and under resampled years.

``synthetic`` runs the rule on catalogues with a declared detection step at a random year and
judges marks A1 to A4 of ADR-0084. Magnitudes are Gutenberg-Richter, times are Poisson with an
optional Omori burst, and nothing is an observation. The beds, the seed and the order of the random
draws are those of the run the marks were fixed on, so this is a regression check.

``resample`` runs it on the two real catalogues before each cutoff, 300 times, with calendar years
drawn with replacement separately on each side of T0 (mark C5). It measures how much the answer
owes to which years happened. It is not an uncertainty for Mc or T0.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy.stats import norm

from rupture.domain.magnitude_grid import bin_index
from rupture.pipelines.baseline_recipe import (
    RULE,
    Decision,
    RecipeRefusedError,
    decide,
    decide_arrays,
    maximum_curvature_bin,
    rule_inputs,
)
from rupture.pipelines.repaired_baseline import (
    CUTOFFS,
    PUBLISHED_MC,
    load_inputs,
    run_pending,
    write_json,
)

FloatArray = npt.NDArray[np.float64]

SEED = 20261224
RECORD_START = 1976.0
COARSE_SHARE = 0.13
ENOUGH = 0.60


@dataclass(frozen=True, slots=True)
class Bed:
    """``rate`` is true events a year at or above the late edge; ``early`` the Mc before a step."""

    rate: float
    b: float
    late: float
    early: float
    middle: float | None = None
    softness: float = 0.15
    burst: tuple[float, float, float] | None = None
    floor: float | None = None


BEDS = {
    "17/yr, +0.6, hard cut": Bed(17, 1.1, 4.4, 5.0, softness=0.0),
    "17/yr, +0.6": Bed(17, 1.1, 4.4, 5.0),
    "17/yr, +0.6, burst": Bed(17, 1.1, 4.4, 5.0, burst=(2015.3, 450, 3.0)),
    "10/yr, +0.5": Bed(10, 1.0, 4.3, 4.8),
    "10/yr, +0.3": Bed(10, 1.0, 4.3, 4.6),
    "10/yr, +0.7": Bed(10, 1.0, 4.3, 5.0),
    "6/yr, +0.7": Bed(6, 1.0, 4.3, 5.0),
    "17/yr, two steps": Bed(17, 1.1, 4.4, 5.2, middle=4.7),
}
STRONG = ("17/yr, +0.6, hard cut", "17/yr, +0.6", "17/yr, +0.6, burst", "10/yr, +0.7", "6/yr, +0.7")


def draw(
    rng: np.random.Generator, bed: Bed, cutoff: float, step: float | None
) -> tuple[FloatArray, FloatArray]:
    """SYNTHETIC recorded years and magnitudes."""
    beta = bed.b * math.log(10)
    edge = bed.late - 0.05
    lowest = edge - 1.0
    more = math.exp(beta * (edge - lowest))
    t = rng.uniform(RECORD_START, cutoff, rng.poisson(bed.rate * more * (cutoff - RECORD_START)))
    if bed.burst is not None and bed.burst[0] < cutoff:
        when, size, _ = bed.burst
        u = rng.uniform(size=rng.poisson(size * more))
        after = when + 0.01 * ((1 - u) ** (-1 / 0.2) - 1) / 365.25  # Omori, p = 1.2, c = 0.01 d
        t = np.concatenate([t, after[after < cutoff]])
    m = lowest + rng.exponential(1 / beta, t.size)
    complete = np.full(t.size, edge)
    if step is not None:
        complete[t < step] = bed.early - 0.05
        if bed.middle is not None:
            complete[(t >= step) & (t < step + 6.0)] = bed.middle - 0.05
    if bed.burst is not None:
        when, _, days = bed.burst
        shaken = (t >= when) & (t < when + days / 365.25)
        complete[shaken] = np.maximum(complete[shaken], edge + 0.5)
    if bed.softness > 0:
        seen = rng.uniform(size=t.size) < norm.cdf((m - complete + 2 * bed.softness) / bed.softness)
    else:
        seen = m >= complete
    t, m = t[seen], m[seen]
    coarse = rng.uniform(size=t.size) < COARSE_SHARE
    m = np.where(coarse, np.floor(m / 0.1 + 0.5) * 0.1, np.floor(m / 0.01 + 0.5) * 0.01)
    return t, m


def _tinti(bins: npt.NDArray[np.int64], cut: int) -> float:
    return math.log(1 + 0.1 / ((bins.mean() - cut) * 0.1)) / 0.1 / math.log(10)


def _published_b(magnitudes: FloatArray) -> float:
    """Mc from all years, ``mw >= Mc``, and a law that starts half a bin lower."""
    cut = maximum_curvature_bin(bin_index(magnitudes))
    return _tinti(bin_index(magnitudes[magnitudes >= cut * 0.1 - 1e-9]), cut)


def _rule(t: FloatArray, m: FloatArray, cutoff: float) -> Decision:
    # the marks are about the era test; the query-floor refusal is off here and tested by itself
    return decide_arrays(t, m, lambda k: cutoff - k, refuse_query_floor=False)


def run_bed(name: str, cutoff: float, catalogues: int, kind: str) -> dict[str, Any]:
    """``kind``: ``none`` (no step), ``step`` (a random year) or ``late`` (5 years before)."""
    bed = BEDS[name]
    rng = np.random.default_rng(SEED)
    rows = []
    for _ in range(catalogues):
        if kind == "none":
            step = None
        elif kind == "late":
            step = cutoff - 5.0
        else:
            step = float(np.floor(rng.uniform(1980, cutoff - RULE.reference_years + 1)))
        used = replace(bed, middle=None) if step is None else bed
        t, m = draw(rng, used, cutoff, step)
        d = _rule(t, m, cutoff)
        inside = bin_index(m[t >= (d.start if d.start is not None else -math.inf)])
        repaired = _tinti(inside[inside >= d.cut], d.cut)
        rows.append((step, d.start, repaired - bed.b, _published_b(m) - bed.b))
    found = np.array([r[1] is not None for r in rows])
    out: dict[str, Any] = {
        "bed": name,
        "kind": kind,
        "cutoff": cutoff,
        "catalogues": catalogues,
        "split_found": float(found.mean()),
        "mean_b_error_repaired": float(np.mean([r[2] for r in rows])),
        "mean_b_error_published": float(np.mean([r[3] for r in rows])),
    }
    if kind != "none":
        # with two steps the era is complete only after the second, six years on
        truth = np.array([r[0] for r in rows]) + (6.0 if bed.middle is not None else 0.0)
        start = np.array([math.nan if r[1] is None else r[1] for r in rows])
        off = start - truth
        out |= {
            "exact_year": float(np.mean(off == 0)),
            "three_or_more_years_early": float(np.mean(off <= -3)),
            "three_or_more_years_late": float(np.mean(off >= 3)),
            "at_first_step": float(np.mean(off == -6.0)) if bed.middle is not None else None,
            "at_cutoff_minus_ten": float(np.mean(start == cutoff - RULE.reference_years)),
        }
    return out


def judge(rows: list[dict[str, Any]]) -> dict[str, Any]:
    none = [r for r in rows if r["kind"] == "none"]
    step = [r for r in rows if r["kind"] == "step"]
    strong = [r for r in step if r["bed"] in STRONG]
    steady = [r for r in step if "burst" not in r["bed"]]
    late = [r for r in rows if r["kind"] == "late"]
    double = [r for r in step if r["bed"] == "17/yr, two steps"]
    return {
        "A1": {
            "passed": max(r["split_found"] for r in none) <= 0.08,
            "largest_share": max(r["split_found"] for r in none),
        },
        "A2": {
            "passed": min(r["split_found"] for r in strong) >= 0.90
            and max(r["three_or_more_years_early"] for r in strong) <= 0.08
            and max(r["three_or_more_years_late"] for r in strong) <= 0.06,
            "smallest_found": min(r["split_found"] for r in strong),
            "largest_early": max(r["three_or_more_years_early"] for r in strong),
            "largest_late": max(r["three_or_more_years_late"] for r in strong),
        },
        "A3": {
            "passed": max(abs(r["mean_b_error_repaired"]) for r in steady) <= 0.03
            and max(r["mean_b_error_published"] for r in steady) <= -0.08,
            "repaired": [
                min(r["mean_b_error_repaired"] for r in steady),
                max(r["mean_b_error_repaired"] for r in steady),
            ],
            "published": [
                min(r["mean_b_error_published"] for r in steady),
                max(r["mean_b_error_published"] for r in steady),
            ],
        },
        "A4": {
            "passed": min(r["at_cutoff_minus_ten"] for r in late) >= 0.80
            and min(r["at_first_step"] for r in double) >= 0.75,
            "late_step_placed_at_cutoff_minus_ten": min(r["at_cutoff_minus_ten"] for r in late),
            "second_step_missed": min(r["at_first_step"] for r in double),
        },
    }


def bed_list() -> list[tuple[str, float, str]]:
    out = []
    for cutoff in (2015.0, 2022.0):
        out += [(name, cutoff, kind) for name in BEDS for kind in ("step", "none")]
        out.append(("17/yr, +0.6", cutoff, "late"))
    return out


def _row_path(work: Path, catalogues: int, index: int) -> Path:
    return work / "rule-check" / f"{catalogues}-{index:02d}.json"


def pending(work: Path, catalogues: int) -> Iterator[Callable[[float], None]]:
    for i, (name, cutoff, kind) in enumerate(bed_list()):
        path = _row_path(work, catalogues, i)
        if not path.exists():


            def task(
                _left: float,
                path: Path = path,
                name: str = name,
                cutoff: float = cutoff,
                kind: str = kind,
            ) -> None:
                write_json(path, run_bed(name, cutoff, catalogues, kind))

            yield task


def synthetic(work: Path, catalogues: int) -> dict[str, Any]:
    rows = [
        json.loads(_row_path(work, catalogues, i).read_text(encoding="utf-8"))
        for i in range(len(bed_list()))
    ]
    return {
        "label": "SYNTHETIC: simulated catalogues with declared parameters; no observation enters",
        "seed": SEED,
        "constants": RULE.model_dump(),
        "marks": judge(rows),
        "beds": rows,
    }


# ------------------------------------------------------------------ resampled years (mark C5)
def year_fraction(when: datetime) -> float:
    start = datetime(when.year, 1, 1, tzinfo=UTC)
    end = datetime(when.year + 1, 1, 1, tzinfo=UTC)
    return when.year + (when - start) / (end - start)


def resample(catalogs: Path, regions: Path, draws: int = 300) -> dict[str, Any]:
    out: dict[str, Any] = {
        "draws": draws,
        "seed": SEED,
        "note": "years drawn with replacement on each side of T0; from all years where there is none",
    }
    for region_id in PUBLISHED_MC:
        catalog, region = load_inputs(catalogs, regions, region_id)
        for cutoff in CUTOFFS:
            recipe = decide(catalog, region, cutoff)
            events = rule_inputs(catalog, region, cutoff)
            t = np.array([year_fraction(e.origin_time) for e in events])
            m = np.array([e.mw for e in events], dtype=np.float64)
            years = np.arange(int(t.min()), cutoff.year)
            of_year = {int(y): np.flatnonzero(np.floor(t) == y) for y in years}
            start = None if recipe.era_start is None else recipe.era_start.year
            sides = [years] if start is None else [years[years < start], years[years >= start]]
            rng = np.random.default_rng(SEED)
            mcs: Counter[float] = Counter()
            starts: Counter[str] = Counter()
            refused = 0

            def years_back(k: int, year: int = cutoff.year) -> float:
                return float(year - k)

            for _ in range(draws):
                times, magnitudes = [], []
                for side in sides:
                    for slot, year in zip(side, rng.choice(side, size=side.size), strict=True):
                        chosen = of_year[int(year)]
                        times.append(t[chosen] - year + slot)
                        magnitudes.append(m[chosen])
                try:
                    d = decide_arrays(
                        np.concatenate(times), np.concatenate(magnitudes), years_back
                    )
                except RecipeRefusedError:
                    refused += 1
                    continue
                mcs[round(d.cut * 0.1, 1)] += 1
                starts["none" if d.start is None else str(int(d.start))] += 1
            same_mc = mcs[round(recipe.mc, 1)] / draws
            same_start = starts["none" if start is None else str(start)] / draws
            out[f"{region_id}/{cutoff:%Y-%m-%d}"] = {
                "adopted": {"mc": recipe.mc, "era_start": start},
                "share_with_adopted_mc": same_mc,
                "share_with_adopted_start": same_start,
                "arms_required": min(same_mc, same_start) < ENOUGH,
                "mc": {str(k): v for k, v in sorted(mcs.items())},
                "era_start": dict(sorted(starts.items())),
                "refused": refused,
                "fullest_bin_margin": recipe.fullest_bin_margin,
            }
    return out


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m rupture.pipelines.repaired_rule_check")
    parser.add_argument("command", choices=("synthetic", "resample"))
    parser.add_argument("--catalogues", type=int, default=400)
    parser.add_argument("--catalogs", type=Path, default=Path("data/catalogs"))
    parser.add_argument("--regions", type=Path, default=Path("data/regions"))
    parser.add_argument("--work", type=Path, default=Path(".scratch/repaired-baseline"))
    parser.add_argument("--budget", type=float, default=240.0, help="seconds before stopping")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "synthetic":
        code = run_pending(pending(args.work, args.catalogues), args.budget)
        if code:
            sys.exit(code)
        payload = synthetic(args.work, args.catalogues)
        sys.stdout.write(f"{payload['marks']}\n")
    else:
        payload = resample(args.catalogs, args.regions)
    write_json(args.out, payload)


if __name__ == "__main__":
    main()

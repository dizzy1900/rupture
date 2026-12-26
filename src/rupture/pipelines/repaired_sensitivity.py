"""Could the rule's constants have steered its answers, and what does its era test miss? (ADR-0084)

Added after the fits, on an independent reviewer's findings. The rule itself is unchanged and
nothing here feeds a fit.

* ``one_constant_changed`` runs the rule at both cutoffs with one constant replaced at a time.
* ``other_cutoffs`` runs the declared rule at every 1 January from 2008 to 2022.
* ``early_checks`` looks inside the era the rule accepted. The rule compares the lowest three bins
  with everything larger, so early years whose histogram peaks *inside* those three bins can pass.
  Two checks that might catch this are tried on the four real decisions and on SYNTHETIC catalogues
  with no step, where every alarm is false. Both were chosen knowing the Türkiye 2015 case, so
  neither is evidence about it.

``python -m rupture.pipelines.repaired_sensitivity --catalogs DIR``
"""

from __future__ import annotations

import argparse
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from rupture.domain import Catalog, Region
from rupture.domain.magnitude_grid import IntArray, bin_centre, bin_index
from rupture.pipelines import baseline_recipe
from rupture.pipelines.baseline_recipe import (
    RULE,
    RecipeRefusedError,
    Times,
    best_split,
    decide,
    decide_arrays,
    maximum_curvature_bin,
    rule_inputs,
)
from rupture.pipelines.repaired_baseline import (
    CUTOFFS,
    PUBLISHED_MC,
    common_arguments,
    load_inputs,
    write_json,
)
from rupture.pipelines.repaired_rule_check import BEDS, SEED, draw, year_fraction

ALTERNATIVES: dict[str, tuple[float, ...]] = {
    "reference_years": (8, 12, 15),
    "low_bins": (1, 2, 4, 5),
    "likelihood_ratio_limit": (4.0, 9.0, 20.0, 50.0),
    "odds_ratio_limit": (0.3, 0.5, 0.9),
    "min_after": (30, 100),
    "min_before": (5, 30),
    # the published estimator's own correction, not a constant chosen for this rule
    "maxc_correction": (0.1, 0.3),
}
OTHER_CUTOFFS = tuple(datetime(year, 1, 1, tzinfo=UTC) for year in range(2008, 2023))
NO_STEP_BEDS = ("17/yr, +0.6", "10/yr, +0.7", "6/yr, +0.7")


@contextmanager
def constant(name: str, value: float) -> Iterator[None]:
    """The rule with one constant replaced. The rule takes no such argument: it is frozen."""
    declared = baseline_recipe.RULE
    baseline_recipe.RULE = declared.model_copy(update={name: value})
    try:
        yield
    finally:
        baseline_recipe.RULE = declared


# ------------------------------------------------------------------ the rule, varied
def answer(catalog: Catalog, region: Region, cutoff: datetime) -> dict[str, Any]:
    try:
        r = decide(catalog, region, cutoff)
    except RecipeRefusedError as refusal:
        return {"refused": str(refusal)}
    return {
        "mc": r.mc,
        "era_start": None if r.era_start is None else r.era_start.year,
        "targets_at_mc": r.n_in_era_at_mc,
        "fullest_bin_margin": r.fullest_bin_margin,
    }


def one_constant_changed(catalog: Catalog, region: Region, cutoff: datetime) -> dict[str, Any]:
    rows: dict[str, Any] = {"declared": answer(catalog, region, cutoff)}
    for name, values in ALTERNATIVES.items():
        rows[name] = {}
        for value in values:
            with constant(name, value):
                rows[name][str(value)] = answer(catalog, region, cutoff)
    return rows


# ------------------------------------------------------------------ inside the accepted era
def early_checks(
    times: Times,
    bins: IntArray,
    cut: int,
    years_back: Callable[[int], float],
    start: float | None,
) -> dict[str, Any]:
    """Two looks at the early years of an accepted era.

    ``fullest_bin``: does maximum curvature on the years before some candidate split give an Mc
    above the adopted one? ``lowest_bin``: does the era test accept a further split, at its own
    limits, when the low band is the lowest bin alone? ``rule`` is the best split the rule itself
    could still have made there.
    """
    inside = np.ones(times.size, dtype=bool) if start is None else times >= start
    t, b = times[inside], bins[inside]
    alarms = []
    k = RULE.reference_years
    while (tau := years_back(k)) > t.min():
        k += 1
        before = t < tau
        n = int((b[before] >= cut).sum())
        if n < RULE.min_before or int((b[~before] >= cut).sum()) < RULE.min_after:
            continue
        own = maximum_curvature_bin(b[before])
        if own > cut:
            alarms.append((own, tau, n))
    own_best = best_split(t, b, cut, years_back)
    with constant("low_bins", 1):
        split = best_split(t, b, cut, years_back)
    accepted = (
        split is not None
        and split.likelihood_ratio >= RULE.likelihood_ratio_limit
        and split.odds_ratio < RULE.odds_ratio_limit
    )
    return {
        "rule": {
            "best_start": None if own_best is None else own_best.start,
            "likelihood_ratio": None if own_best is None else own_best.likelihood_ratio,
        },
        "fullest_bin": {
            "alarm": bool(alarms),
            "candidates": len(alarms),
            "highest_mc_of_the_early_years": bin_centre(max(a[0] for a in alarms))
            if alarms
            else None,
        },
        "lowest_bin": {
            "alarm": accepted,
            "best_start": None if split is None else split.start,
            "likelihood_ratio": None if split is None else split.likelihood_ratio,
            "odds_ratio": None if split is None else split.odds_ratio,
        },
    }


def early_checks_of(catalog: Catalog, region: Region, cutoff: datetime) -> dict[str, Any]:
    recipe = decide(catalog, region, cutoff)
    events = rule_inputs(catalog, region, cutoff)
    bins = bin_index([e.mw for e in events if e.mw is not None])
    times = np.array([year_fraction(e.origin_time) for e in events])
    start = None if recipe.era_start is None else float(recipe.era_start.year)
    cut = int(bin_index(recipe.mc))
    found = early_checks(times, bins, cut, lambda k: float(cutoff.year - k), start)
    # what the checks are about: counts in the four lowest bins before and after the best split
    split = found["lowest_bin"]["best_start"]
    if split is not None:
        inside = np.ones(times.size, dtype=bool) if start is None else times >= start
        early = inside & (times < split)
        late = inside & (times >= split)
        found["counts_from_mc_up"] = {
            name: [int(((bins == cut + i) & which).sum()) for i in range(4)]
            for name, which in (("before", early), ("after", late))
        }
    return found


def false_alarms(catalogues: int) -> dict[str, Any]:
    """SYNTHETIC catalogues without any step: the share on which each check raises an alarm."""
    out: dict[str, Any] = {"label": "SYNTHETIC, no step: every alarm is false", "seed": SEED}
    for name in NO_STEP_BEDS:
        for cutoff in (2015.0, 2022.0):
            rng = np.random.default_rng(SEED)
            raised = {"fullest_bin": 0, "lowest_bin": 0}
            for _ in range(catalogues):
                t, m = draw(rng, BEDS[name], cutoff, None)

                def years_back(k: int, cutoff: float = cutoff) -> float:
                    return cutoff - k

                d = decide_arrays(t, m, years_back, refuse_query_floor=False)
                found = early_checks(t, bin_index(m), d.cut, years_back, d.start)
                for check in raised:
                    raised[check] += bool(found[check]["alarm"])
            out[f"{name}, to {cutoff:.0f}"] = {k: n / catalogues for k, n in raised.items()}
    return out


def sensitivity(catalogs: Path, regions: Path, catalogues: int) -> dict[str, Any]:
    out: dict[str, Any] = {
        "label": "added after the fits; events before each cutoff only; no fit and no score",
        "declared_constants": RULE.model_dump(),
        "one_constant_changed": {},
        "other_cutoffs": {},
        "early_checks": {},
        "early_checks_false_alarms": {"catalogues": catalogues, **false_alarms(catalogues)},
    }
    for region_id in PUBLISHED_MC:
        catalog, region = load_inputs(catalogs, regions, region_id)
        for cutoff in CUTOFFS:
            key = f"{region_id}/{cutoff:%Y-%m-%d}"
            out["one_constant_changed"][key] = one_constant_changed(catalog, region, cutoff)
            out["early_checks"][key] = early_checks_of(catalog, region, cutoff)
        out["other_cutoffs"][region_id] = {
            f"{cutoff:%Y-%m-%d}": answer(catalog, region, cutoff) for cutoff in OTHER_CUTOFFS
        }
    return out


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m rupture.pipelines.repaired_sensitivity")
    common_arguments(parser)
    parser.add_argument("--catalogues", type=int, default=400)
    args = parser.parse_args()
    write_json(
        args.out or Path("reports/repaired-baseline/rule-sensitivity.json"),
        sensitivity(args.catalogs, args.regions, args.catalogues),
    )


if __name__ == "__main__":
    main()

"""Fit the repaired ETAS recipe and say what each repair did (ADR-0084).

Three switches make eight fits per region and cutoff: **E** (targets start at T0), **V** (Mc
estimated before the cutoff) and **A** (the training cut is the magnitude law's lower edge). ``---``
is the published recipe and must reproduce the published fit; ``EVA`` is the repaired one. Two arms
raise the repaired Mc by 0.1 and 0.2.

No event at or after 2022-01-01 enters any computation here. A built catalogue holds them, so they
are read from disk with the file; :func:`load_inputs` drops them before anything else runs.

``python -m rupture.pipelines.repaired_baseline fit --catalogs DIR --budget 240`` works through the
pending fits and stops at the budget with exit code 3; run it again to go on. ``attribute`` turns
the finished fits into one evidence file.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import permutations
from pathlib import Path
from typing import Any

from rupture.adapters.forecasting.etas_repaired import (
    FitPausedError,
    RecipeETAS,
    model_for,
)
from rupture.adapters.forecasting.etas_taper import YEAR_DAYS, offspring_within
from rupture.domain import Catalog, FitResult, Region, sha256_hex
from rupture.domain.baseline_recipe import BaselineRecipe, RecipeSwitches
from rupture.domain.magnitude_grid import bin_index
from rupture.pipelines.baseline_recipe import decide, rule_inputs
from rupture.pipelines.io import load_catalog, load_region
from rupture.validation.etas import PLAUSIBLE

SPENT_FROM = datetime(2022, 1, 1, tzinfo=UTC)
CUTOFFS = (datetime(2015, 1, 1, tzinfo=UTC), SPENT_FROM)
PUBLISHED_MC = {"nepal-himalaya": 4.4, "turkiye-eaf": 4.3}
# The published fits at 2022-01-01 (docs/ETAS_BASELINE.md): parameter and training-slice hashes.
PUBLISHED_HASHES = {
    "nepal-himalaya": (
        "bcd6f66f8bb373913b1886da0bcb0ecab7e58d16e0ed1a2b5ad645b2aa36de49",
        "ee624a98462e165c9d31e726f3db401124e116897f628aacddbcda5b94126e0f",
    ),
    "turkiye-eaf": (
        "f0b0865d96031a8530a1ac4c5f2fe83de3b031f9646041783d9e4d3c9349503b",
        "21ee1d78885f4e53ba2443e90c31d66fe6703a06e9d54abf1f2cd36ed858a7c6",
    ),
}
# Outside the rule and outside the fit: a hard upper magnitude bin at issuance, always shown
# beside the unbounded law. Bird & Kagan (2004) give corners of 8.46 for continental convergent
# boundaries and 8.01 for continental transforms; these are the nearest bins. Used as a cut-off
# they are cruder than the taper ADR-0080 proposes.
M_MAX = {"nepal-himalaya": 8.5, "turkiye-eaf": 8.0}
# Rates and branching ratios of fits with different Mc are compared above one magnitude.
COMMON_EDGE = {"nepal-himalaya": 4.75, "turkiye-eaf": 4.65}
# The branching ratio is an integral to infinite time and rests on a taper the events do not fix
# (adapters/forecasting/etas_taper.py). Direct offspring within these horizons rest on it less.
HORIZON_YEARS = {"1_year": 1.0, "10_years": 10.0}
LARGE_EVENT_EDGE = 5.95

LABELS = ("---", "E--", "-V-", "--A", "EV-", "E-A", "-VA", "EVA")
SHIFTS = (0.1, 0.2)
EXIT_UNFINISHED = 3
FIT_FILE = "fit_result.json"


@dataclass(frozen=True, slots=True)
class Cell:
    region_id: str
    cutoff: datetime
    label: str
    shift: float = 0.0

    @property
    def switches(self) -> RecipeSwitches:
        return RecipeSwitches(
            era=self.label[0] == "E", vintage=self.label[1] == "V", aligned=self.label[2] == "A"
        )

    @property
    def name(self) -> str:
        return self.label if self.shift == 0.0 else f"{self.label}+{self.shift:.1f}"

    def directory(self, baselines: Path) -> Path:
        stamp = f"{self.cutoff:%Y%m%dT%H%M%SZ}"
        if self.name == "EVA":
            return baselines / "etas-era-aligned-v1" / self.region_id / stamp
        folder = "published-recipe" if self.name == "---" else self.name
        return baselines / "etas-attribution" / self.region_id / stamp / folder

    def recipe(
        self, catalog: Catalog, region: Region, m_max: float | None = None
    ) -> BaselineRecipe:
        return decide(
            catalog,
            region,
            self.cutoff,
            switches=self.switches,
            published_mc=PUBLISHED_MC[self.region_id],
            mc_shift=self.shift,
            m_max=m_max,
        )


def cells() -> Iterator[Cell]:
    """The scored cutoff first, corners first, so a stopped run has the most useful fits."""
    for cutoff in CUTOFFS:
        for label in ("---", "EVA", *(x for x in LABELS if x not in ("---", "EVA"))):
            for region_id in PUBLISHED_MC:
                yield Cell(region_id, cutoff, label)
        for shift in SHIFTS:
            for region_id in PUBLISHED_MC:
                yield Cell(region_id, cutoff, "EVA", shift)


def load_inputs(catalogs: Path, regions: Path, region_id: str) -> tuple[Catalog, Region]:
    """A built catalogue without its spent test period, and the region.

    The file is read whole and the later rows are dropped on the same line, before any use.
    """
    region = load_region(regions / region_id)
    catalog = load_catalog(catalogs / region_id).before(SPENT_FROM)
    latest = catalog.max_origin_time()
    if latest is None or latest >= SPENT_FROM:  # pragma: no cover - `before` guarantees it
        msg = "an event of the spent test period was kept"
        raise RuntimeError(msg)
    return catalog, region


# ------------------------------------------------------------------ fitting
def checkpoint_for(work: Path, recipe: BaselineRecipe) -> Path:
    """Cells that hand the package the same events and window share one EM state."""
    same = (
        recipe.region_id,
        recipe.design_cutoff.isoformat(),
        recipe.mc,
        recipe.cut_edge,
        None if recipe.era_start is None else recipe.era_start.isoformat(),
    )
    return work / "em" / f"{sha256_hex(repr(same))[:24]}.json"


def fit_cell(
    cell: Cell, catalog: Catalog, region: Region, *, baselines: Path, work: Path, seconds: float
) -> FitResult:
    recipe = cell.recipe(catalog, region)
    state = checkpoint_for(work, recipe)
    published = Cell(cell.region_id, cell.cutoff, "---").recipe(catalog, region)
    model = model_for(
        recipe,
        checkpoint=state,
        # The published hashes can only be reproduced by the package's own arithmetic. A cell
        # with the published inputs takes the same path, so a repair that changes nothing shows
        # a difference of exactly zero.
        array_steps=state != checkpoint_for(work, published),
        max_seconds=seconds,
    )
    fit = model.fit_recipe(catalog, region)
    out = cell.directory(baselines)
    out.mkdir(parents=True, exist_ok=True)
    text = json.dumps(fit.model_dump(mode="json"), indent=2, sort_keys=True)
    (out / FIT_FILE).write_text(text + "\n", encoding="utf-8")
    return fit


def read_fit(cell: Cell, baselines: Path) -> FitResult:
    path = cell.directory(baselines) / FIT_FILE
    return FitResult.model_validate_json(path.read_text(encoding="utf-8"))


def load_model(
    cell: Cell, catalog: Catalog, region: Region, baselines: Path, m_max: float | None
) -> RecipeETAS:
    model = model_for(cell.recipe(catalog, region, m_max), array_steps=True)
    model.load_fit(read_fit(cell, baselines), region)
    return model


# ------------------------------------------------------------------ marks and quantities
def unbounded_and_bounded_ratio(fit: FitResult, m_max: float) -> tuple[float | None, float | None]:
    """The fitted branching ratio, and the same parameters under a hard upper magnitude."""
    ratio = fit.diagnostics["branching_ratio"]
    if ratio is None:
        return None, None
    p = fit.parameters
    alpha = p["a"] - p["rho"] * p["gamma"]
    span = m_max + 0.05 - (fit.mc - 0.05)
    held = math.expm1((alpha - p["beta"]) * span) / math.expm1(-p["beta"] * span)
    return float(ratio), float(ratio) * held


def quantities(fit: FitResult, region_id: str) -> dict[str, float | None]:
    p = fit.parameters
    alpha = p["a"] - p["rho"] * p["gamma"]
    law_edge = fit.mc - 0.05
    lift = COMMON_EDGE[region_id] - law_edge
    ratio, bounded = unbounded_and_bounded_ratio(fit, M_MAX[region_id])
    area = float(fit.diagnostics["area_km2"])
    held = None if ratio is None or bounded is None else bounded / ratio
    carried = math.exp(-(p["beta"] - alpha) * lift)
    within: dict[str, float | None] = {}
    for name, years in HORIZON_YEARS.items():
        n = offspring_within(p, years * YEAR_DAYS)
        within[f"offspring_within_{name}"] = n
        within[f"offspring_within_{name}_with_m_max"] = (
            None if n is None or held is None else n * held
        )
        within[f"offspring_within_{name}_above_common_edge"] = None if n is None else n * carried
    return {
        "b": p["beta"] / math.log(10.0),
        "branching_ratio": ratio,
        "branching_ratio_with_m_max": bounded,
        # offspring above the common edge per parent above it: n exp(-(beta - alpha) lift)
        "branching_ratio_above_common_edge": None if ratio is None else ratio * carried,
        **within,
        "productivity_exponent": alpha,
        "background_per_year_above_common_edge": 10.0 ** p["log10_mu"]
        * area
        * 365.25
        * math.exp(-p["beta"] * lift),
    }


def large_events(fit: FitResult, catalog: Catalog, region: Region) -> dict[str, Any]:
    """What the era repair costs: the large events the fit keeps only as sources.

    Their aftershock sequences no longer inform the productivity law.
    """
    start = datetime.fromisoformat(fit.diagnostics["timewindow_start"])
    large = [
        e
        for e in rule_inputs(catalog, region, fit.fit_cutoff)
        if e.mw is not None and e.mw >= LARGE_EVENT_EDGE - 1e-9
    ]
    sources = [e for e in large if e.origin_time <= start]
    return {
        "lower_edge": LARGE_EVENT_EDGE,
        "before_cutoff": len(large),
        "targets": len(large) - len(sources),
        "sources_only": [f"{e.origin_time:%Y-%m-%d} M{e.mw:.2f}" for e in sources],
    }


def tinti_mulargia(bins: list[int], lowest: int) -> float:
    """beta of binned magnitudes from the lower edge of bin ``lowest``, computed independently."""
    mean = sum(k - lowest for k in bins) / len(bins) * 0.1
    return math.log1p(0.1 / mean) / 0.1


def fit_marks(fit: FitResult, catalog: Catalog, region: Region) -> dict[str, dict[str, Any]]:
    """Marks B1 to B3 and C1 to C4 for one fit. A failed mark is returned as failed."""
    recipe = BaselineRecipe.model_validate(fit.diagnostics["recipe"])
    lowest = int(bin_index(recipe.mc))
    start = datetime.fromisoformat(fit.diagnostics["timewindow_start"])
    events = [
        (e.origin_time, int(bin_index(e.mw)))
        for e in rule_inputs(catalog, region, fit.fit_cutoff)
        if e.mw is not None and int(bin_index(e.mw)) >= lowest
    ]
    targets = [k for when, k in events if when > start]
    p = fit.parameters
    alpha = p["a"] - p["rho"] * p["gamma"]
    ratio = fit.diagnostics["branching_ratio"]
    outside = [
        f"{k}={p[k]:.3f} outside [{lo:.2f}, {hi:.2f}]"
        for k, (lo, hi) in PLAUSIBLE.items()
        if not lo <= p[k] <= hi
    ]
    marks: dict[str, dict[str, Any]] = {}
    if recipe.switches.aligned:
        n_target, n_source = fit.diagnostics["n_target_events"], fit.diagnostics["n_source_events"]
        beta = tinti_mulargia(targets, lowest)
        marks["B1 counts"] = {
            "passed": (n_target, n_source) == (len(targets), len(events)),
            "package": [n_target, n_source],
            "recipe": [len(targets), len(events)],
        }
        marks["B2 beta"] = {
            "passed": abs(beta - p["beta"]) <= 1e-9,
            "package": p["beta"],
            "independent": beta,
        }
        history = model_for(recipe).history_for(catalog, fit.fit_cutoff)
        below = sum(e.mw is None or int(bin_index(e.mw)) < lowest for e in history.events)
        admitted = {e.id for e in history.events}
        dropped = sum(
            e.id not in admitted
            for e in rule_inputs(catalog, region, fit.fit_cutoff)
            if e.mw is not None and int(bin_index(e.mw)) >= lowest
        )
        marks["B3 edges"] = {
            "passed": below == dropped == 0
            and abs(recipe.cut_edge - (fit.mc - 0.05)) <= 1e-9
            and abs(recipe.law_edge - (fit.mc - 0.05)) <= 1e-9,
            "admitted_below": below,
            "dropped_above": dropped,
        }
    marks["C1 converged"] = {
        "passed": bool(fit.converged),
        "iterations": fit.diagnostics["iterations"],
    }
    marks["C2 no bound, all finite"] = {
        "passed": not fit.diagnostics["at_bound"] and all(map(math.isfinite, p.values())),
        "at_bound": fit.diagnostics["at_bound"],
    }
    marks["C3 plausible"] = {"passed": not outside, "outside": outside}
    marks["C4 stationary"] = {
        "passed": ratio is not None and 0.0 < ratio < 1.0 and alpha < p["beta"],
        "branching_ratio": ratio,
        "note": "true of these parameters only: the taper that makes the ratio finite is set by "
        "the package's optimisation step, not by the events (taper-profile.json)",
    }
    return marks


# ------------------------------------------------------------------ attribution
def attribution(values: Mapping[str, float]) -> dict[str, Any]:
    """Each repair applied first, applied last, and averaged over the six orders (Shapley).

    ``values`` maps the eight labels to one quantity. The three averages sum to the whole
    published-to-repaired difference.
    """

    def value(on: frozenset[str]) -> float:
        return values["".join(x if x in on else "-" for x in "EVA")]

    share = dict.fromkeys("EVA", 0.0)
    for order in permutations("EVA"):
        on: frozenset[str] = frozenset()
        for x in order:
            share[x] += (value(on | {x}) - value(on)) / 6.0
            on = on | {x}
    whole = frozenset("EVA")
    return {
        "published": values["---"],
        "repaired": values["EVA"],
        "difference": values["EVA"] - values["---"],
        "repairs": {
            x: {
                "applied_first": value(frozenset(x)) - value(frozenset()),
                "applied_last": value(whole) - value(whole - {x}),
                "mean_over_orders": share[x],
            }
            for x in "EVA"
        },
    }


def attribute(catalogs: Path, regions: Path, baselines: Path) -> dict[str, Any]:
    out: dict[str, Any] = {
        "label": "ETAS fits on events before each cutoff; nothing is scored here",
        "m_max": M_MAX,
        "common_edge": COMMON_EDGE,
        "fits": {},
        "attribution": {},
        "published_fit_reproduced": {},
    }
    for region_id in PUBLISHED_MC:
        catalog, region = load_inputs(catalogs, regions, region_id)
        for cutoff in CUTOFFS:
            key = f"{region_id}/{cutoff:%Y-%m-%d}"
            found: dict[str, Any] = {}
            for cell in cells():
                if (cell.region_id, cell.cutoff) != (region_id, cutoff):
                    continue
                if not (cell.directory(baselines) / FIT_FILE).exists():
                    found[cell.name] = None
                    continue
                fit = read_fit(cell, baselines)
                recipe = fit.diagnostics["recipe"]
                found[cell.name] = {
                    "mc": fit.mc,
                    "era_start": recipe["era_start"],
                    "n_targets": fit.diagnostics["n_target_events"],
                    "n_sources": fit.diagnostics["n_source_events"],
                    "converged": fit.converged,
                    "iterations": fit.diagnostics["iterations"],
                    "parameters": fit.parameters,
                    "parameter_snapshot_hash": fit.parameter_snapshot_hash,
                    "log_likelihood": fit.log_likelihood,
                    "quantities": quantities(fit, region_id),
                    "large_events": large_events(fit, catalog, region),
                    "marks": fit_marks(fit, catalog, region),
                }
                if cell.name == "---" and cutoff == SPENT_FROM:
                    out["published_fit_reproduced"][region_id] = (
                        fit.parameter_snapshot_hash,
                        fit.training_catalog_hash,
                    ) == PUBLISHED_HASHES[region_id]
            out["fits"][key] = found
            if all(found.get(x) for x in LABELS):
                names = found["EVA"]["quantities"]
                out["attribution"][key] = {
                    q: attribution({x: found[x]["quantities"][q] for x in LABELS})
                    if all(found[x]["quantities"][q] is not None for x in LABELS)
                    else None
                    for q in names
                }
    return out


# ------------------------------------------------------------------ command line
def run_pending(tasks: Iterator[Callable[[float], None]], budget: float) -> int:
    """Run tasks until the budget is spent. A task raises FitPausedError when it ran out."""
    deadline = time.monotonic() + budget
    for task in tasks:
        left = deadline - time.monotonic()
        if left <= 0:
            return EXIT_UNFINISHED
        try:
            task(left)
        except FitPausedError as pause:
            say(str(pause))
            return EXIT_UNFINISHED
    return 0


def say(text: str) -> None:
    sys.stdout.write(text + "\n")
    sys.stdout.flush()


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def _pending_fits(args: argparse.Namespace) -> Iterator[Callable[[float], None]]:
    inputs: dict[str, tuple[Catalog, Region]] = {}
    for cell in cells():
        if (cell.directory(args.baselines) / FIT_FILE).exists():
            continue
        if cell.region_id not in inputs:
            inputs[cell.region_id] = load_inputs(args.catalogs, args.regions, cell.region_id)
        catalog, region = inputs[cell.region_id]

        def task(
            left: float, cell: Cell = cell, catalog: Catalog = catalog, region: Region = region
        ) -> None:
            fit = fit_cell(
                cell, catalog, region, baselines=args.baselines, work=args.work, seconds=left
            )
            say(
                f"{cell.region_id} {cell.cutoff:%Y-%m-%d} {cell.name}: converged={fit.converged} "
                f"iterations={fit.diagnostics['iterations']} "
                f"branching={fit.diagnostics['branching_ratio']}"
            )

        yield task


def common_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--catalogs", type=Path, default=Path("data/catalogs"))
    parser.add_argument("--regions", type=Path, default=Path("data/regions"))
    parser.add_argument("--baselines", type=Path, default=Path("baselines"))
    parser.add_argument("--work", type=Path, default=Path(".scratch/repaired-baseline"))
    parser.add_argument("--budget", type=float, default=240.0, help="seconds before stopping")
    parser.add_argument("--out", type=Path, default=None)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m rupture.pipelines.repaired_baseline")
    parser.add_argument("command", choices=("fit", "attribute"))
    common_arguments(parser)
    args = parser.parse_args()
    if args.command == "fit":
        sys.exit(run_pending(_pending_fits(args), args.budget))
    payload = attribute(args.catalogs, args.regions, args.baselines)
    write_json(args.out or Path("reports/repaired-baseline/attribution.json"), payload)


if __name__ == "__main__":
    main()

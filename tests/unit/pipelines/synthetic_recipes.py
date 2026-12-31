"""A SYNTHETIC region, catalogue and set of committed fits for the baseline-recipe comparison.

Drawn from the ``turkiye-2022-like`` process of :mod:`rupture.pipelines.repaired_recovery`: declared
parameters, thinned early years, no observation. The process runs to 2022; the fits stop earlier so
that the windows after them hold SYNTHETIC targets.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import yaml

from rupture.adapters.forecasting.etas_repaired import model_for
from rupture.domain import Bounds, Catalog, Region
from rupture.pipelines import io
from rupture.pipelines import recipe_comparison_run as run
from rupture.pipelines.baseline_recipe import AS_PUBLISHED, FULL_REPAIR, decide
from rupture.pipelines.calculated_comparison import catalogue_content_hash
from rupture.pipelines.recipe_comparison import committed_fit
from rupture.pipelines.repaired_recovery import BEDS, EAST, NORTH, RECORD_START, SOUTH, WEST
from rupture.pipelines.repaired_recovery import bed_region, catalogues
from rupture.pipelines.repaired_v2 import decide_v2

BED = BEDS["turkiye-2022-like"]
REPLICATE = 0
EDGE = 4.75
EXPERIMENT = "era-aligned-v2-synthetic"
LATE, EARLY = datetime(2012, 1, 1, tzinfo=UTC), datetime(2011, 1, 1, tzinfo=UTC)
HORIZON = timedelta(days=30)
# the first window of P1 holds a SYNTHETIC M 6.3, and the window of P2 no target at all
SCHEDULE = [
    ("P1", LATE, LATE + 25 * HORIZON, 2, 5),
    ("P2", EARLY, EARLY + 2 * HORIZON, 1, 3),
]


def region() -> Region:
    return bed_region(BED).model_copy(update={"cell_size_deg": 0.5})


def catalog(replicate: int = REPLICATE) -> Catalog:
    recorded = catalogues(BED, replicate)[1]
    bounds = Bounds(
        min_longitude=WEST,
        max_longitude=EAST,
        min_latitude=SOUTH,
        max_latitude=NORTH,
        start_time=RECORD_START,
        end_time=BED.cutoff,
    )
    return recorded.model_copy(update={"bounds": bounds, "region_id": region().id})


def write_fits(events: Catalog, where: Region, baselines: Path) -> None:
    """The published and version 1 fits, where the real ones are kept."""
    for _name, cutoff, _first, _n, n_arms in SCHEDULE:
        for _arm, recipe, _model, shift in run.ARMS[:n_arms]:
            if recipe == run.V2:
                continue
            published = recipe == "published-recipe"
            decided = decide(
                events,
                where,
                cutoff,
                switches=AS_PUBLISHED if published else FULL_REPAIR,
                published_mc=BED.mc,
                mc_shift=shift,
            )
            fit = model_for(decided, array_steps=True).fit_recipe(events, where)
            path = committed_fit(baselines, where.id, cutoff, recipe, shift)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(fit.model_dump(mode="json"), indent=1), encoding="utf-8")


def configure(patch: Any, events: Catalog, root: Path) -> None:
    """Tell the runner about the SYNTHETIC experiment, as its tables tell it about the real ones."""
    where = region().id
    patch.setattr(run, "EXPERIMENTS", {EXPERIMENT: where})
    patch.setattr(run, "SCHEDULES", {where: SCHEDULE})
    patch.setattr(run, "TARGET_EDGES", {where: EDGE})
    known = SimpleNamespace(catalog_event_hash=events.event_hash())
    patch.setattr(run, "CATALOGUES", {where: known})
    patch.setattr(run, "_runs_from", lambda given: given == root)


def registration(events: Catalog, root: Path) -> dict[str, Any]:
    """A complete registration of the SYNTHETIC run. ``configure`` must have been called."""
    where = region()
    block = run.fixed_run(root, where.id)
    for part in block["parts"]:
        cutoff = datetime.fromisoformat(part["fit_cutoff"])
        for arm in part["arms"]:
            if arm["recipe"] == run.V2:
                recipe = decide_v2(events, where, cutoff, mc_shift=arm["mc_shift"])
                arm["recipe_hash"] = recipe.content_hash()
    ceilings = {"max_branching_ratio": 0.99, "max_horizon_branching_ratio": 0.98}
    block |= {
        "catalog_content_hash": catalogue_content_hash(events),
        "tails": [
            {"maximum_magnitude": 8.0, **ceilings},
            {"maximum_magnitude": "unbounded", **ceilings},
        ],
        "background_parents": "uniform",
        "max_processor_hours": 1.0,
        "judging_rule": "a description only",
    }
    return {
        "experiment_id": EXPERIMENT,
        "hypothesis": "SYNTHETIC: none, this exercises the runner.",
        "arm": "rate_forecast",
        "region_id": where.id,
        "magnitude_min": EDGE,
        "magnitude_max": 9.0,
        "magnitude_scale": "synthetic",
        "lead_time": "30d",
        "horizon": "30d",
        "recipe_run": block,
        "scoring_rule": "paired difference",
        "reference_baseline": "version 1 and the published recipe",
        "as_of": BED.cutoff.isoformat(),
        "data_vintage": "SYNTHETIC",
        "statistical_power": {"alpha": 0.05, "target_power": 0.8, "effect": "none"},
        "failure_criterion": "none",
        "test_data_paths": [f"data/regions/{where.id}/region.json"],
    }


def write_repository(root: Path, events: Catalog) -> None:
    """Region, code marker and fits, not yet committed."""
    folder = root / "data" / "regions" / region().id
    folder.mkdir(parents=True)
    (folder / "region.json").write_text(region().model_dump_json(), encoding="utf-8")
    (root / "src").mkdir()
    (root / "src" / "kept").write_text("", encoding="utf-8")
    write_fits(events, region(), root / "baselines")


def write_registration(root: Path, record: dict[str, Any]) -> Path:
    folder = root / "experiments" / EXPERIMENT
    folder.mkdir(parents=True, exist_ok=True)
    text = yaml.safe_dump(record, sort_keys=False)
    (folder / "preregistration.yaml").write_text(text, encoding="utf-8")
    return folder / "result.json"


def save_catalog(events: Catalog, folder: Path) -> Path:
    io.save_catalog(events, folder / region().id)
    return folder

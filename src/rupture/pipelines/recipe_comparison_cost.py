"""What one window of the baseline-recipe comparison costs, on **invented** histories (ADR-0094).

The regions, arms, tails, windows and fitted parameters are the real run's, all from git. The events
are not: ``--events`` of them are drawn evenly in time and over the region from the fitted magnitude
law, up to the window that is timed. The number is stated and not guessed from a rate, because an
aftershock sequence inside the windows makes a history much longer than its rate before the cutoff.
No recipe is decided from them, nothing is scored and no target is read. So this measures time and
memory only.

``python -m rupture.pipelines.recipe_comparison_cost --region R --part P1 --parents uniform
--events 1000`` times the last window of one part and adds one line to the evidence file.
"""

from __future__ import annotations

import argparse
import json
import resource
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
from shapely.geometry import Point

from rupture.adapters.forecasting.grid import region_polygon
from rupture.domain import (
    Catalog,
    Event,
    FitResult,
    MagnitudeRecord,
    MagnitudeType,
    Provenance,
    Region,
)
from rupture.domain.baseline_recipe import BaselineRecipe, BaselineRecipeV2, DecidedInputs
from rupture.domain.preregistration import MagnitudeTail, RecipePart, RecipeRun
from rupture.pipelines import io
from rupture.pipelines import recipe_comparison_run as run
from rupture.pipelines.recipe_comparison import (
    V2,
    Recipe,
    committed_fit,
    forecast_window,
    ready_arm,
)
from rupture.pipelines.repaired_baseline import M_MAX, say, write_json
from rupture.pipelines.repaired_v2 import alarms_at

LABEL = (
    "SYNTHETIC: invented histories of a stated size, under the committed fits' "
    "parameters. Time and memory only; no forecast here means anything and nothing is scored"
)
SEED = 20261230
RECORD_START = datetime(1976, 1, 1, tzinfo=UTC)
OUT = Path("reports/repaired-baseline-v2/synthetic-runner-cost.json")


def invented(region: Region, fit: FitResult, end: datetime, n: int) -> Catalog:
    """``n`` events at or above ``fit.mc - 0.05``, up to ``end``."""
    rng = np.random.default_rng(SEED)
    polygon = region_polygon(region)
    west, south, east, north = polygon.bounds
    places: list[tuple[float, float]] = []
    while len(places) < n:
        lon, lat = rng.uniform(west, east), rng.uniform(south, north)
        if polygon.covers(Point(lon, lat)):
            places.append((lon, lat))
    days = np.sort(rng.uniform(0, (end - RECORD_START).days, n))
    above = rng.exponential(1 / fit.parameters["beta"], n)
    magnitudes = np.round(np.minimum(fit.mc - 0.045 + above, 8.0), 2)
    provenance = Provenance(
        source="synthetic",
        retrieved_at=RECORD_START,
        licence="none: simulated",
        adapter_version="rupture.pipelines.recipe_comparison_cost",
        notes=LABEL,
    )
    return Catalog(
        id=f"synthetic/{region.id}",
        region_id=region.id,
        built_at=RECORD_START,
        builder_version="synthetic",
        notes=LABEL,
        events=tuple(
            Event(
                id=f"synthetic-{i}",
                origin_time=RECORD_START + timedelta(days=float(days[i])),
                longitude=places[i][0],
                latitude=places[i][1],
                magnitude=MagnitudeRecord(value=float(magnitudes[i]), type=MagnitudeType.MW),
                mw=float(magnitudes[i]),
                mw_conversion="synthetic",
                source_catalog="synthetic",
                source_event_id=str(i),
                provenance=provenance,
            )
            for i in range(n)
        ),
    )


def stated_recipe(fit: FitResult, catalog: Catalog, region: Region, *, second: bool) -> Recipe:
    """The recipe stored in a committed fit, as version 2's (with this catalogue's alarms) or not.

    The decisions are the stored ones. An alarm is about the invented events, so it means nothing.
    """
    stored = BaselineRecipe.model_validate(fit.diagnostics["recipe"])
    if not second:
        return stored
    lowest, recent = alarms_at(catalog, region, fit.fit_cutoff, stored.mc, stored.era_start)
    return BaselineRecipeV2(
        **{name: getattr(stored, name) for name in DecidedInputs.model_fields},
        lowest_bin_alarm=lowest,
        recent_step_alarm=recent,
    )


def measure(
    root: Path, region_id: str, part_name: str, parents: str, n_events: int
) -> dict[str, Any]:
    """Processor and wall seconds of one window of every arm and tail, and the peak memory."""
    region = io.load_region(root / "data" / "regions" / region_id).model_copy(
        update={"target_min_magnitude": run.TARGET_EDGES[region_id]}
    )
    block = run.fixed_run(root, region_id)
    raw = next(p for p in block["parts"] if p["name"] == part_name)
    cutoff, first = (datetime.fromisoformat(raw[k]) for k in ("fit_cutoff", "first_issue"))
    at = first + (raw["n_windows"] - 1) * run.HORIZON
    fits, recipes = {}, {}
    for arm in raw["arms"]:
        path = committed_fit(
            root / run.BASELINES, region_id, cutoff, arm["recipe"], arm["mc_shift"]
        )
        fit = FitResult.model_validate_json(path.read_text(encoding="utf-8"))
        if arm["name"] == "published":  # the first arm, like the others cut near Mc
            catalog = invented(region, fit, at, n_events)
        recipe = stated_recipe(fit, catalog, region, second=arm["recipe"] == V2)
        arm["recipe_hash"] = recipe.content_hash()
        update = {
            "model_id": arm["model_id"],
            "diagnostics": {**fit.diagnostics, "recipe_hash": arm["recipe_hash"]},
        }
        fits[arm["name"]], recipes[arm["name"]] = fit.model_copy(update=update), recipe
    # wide ceilings: whether a law is trusted is the owner's choice and costs no time
    ceilings = {"max_branching_ratio": 9.0, "max_horizon_branching_ratio": 9.0}
    part = RecipePart.model_validate(raw)
    plan = RecipeRun.model_validate(
        {
            **block,
            "parts": [part],
            "catalog_content_hash": "0" * 64,
            "tails": [
                MagnitudeTail(maximum_magnitude=M_MAX[region_id], **ceilings),
                MagnitudeTail(maximum_magnitude="unbounded", **ceilings),
            ],
            "background_parents": parents,
            "max_processor_hours": 1.0,
            "judging_rule": "none: this measures time",
        }
    )
    arms = {
        a.name: ready_arm(a, recipes[a.name], fits[a.name], catalog, region, plan, run.HORIZON)
        for a in part.arms
    }
    wall, processor = time.perf_counter(), time.process_time()
    made = forecast_window(catalog, region, part, arms, plan, at, run.HORIZON)
    wall, processor = time.perf_counter() - wall, time.process_time() - processor
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return {
        "region_id": region_id,
        "part": part_name,
        "background_parents": parents,
        "windows_in_part": part.n_windows,
        "forecasts_per_window": len(made.keys),
        "cells": made.rates.shape[1],
        "invented_events": len(catalog),
        "processor_seconds_per_window": round(processor, 2),
        "wall_seconds_per_window": round(wall, 2),
        "peak_memory_mb": round(peak / (1 if sys.platform == "darwin" else 1 / 1024) / 1e6, 0),
        "largest_relative_triggered_gap": made.triggered_gap,
        "branching_ratios": {
            tail: {a: round(arms[a].laws[tail]["branching_ratio"], 4) for a in arms}
            for tail in next(iter(arms.values())).laws
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m rupture.pipelines.recipe_comparison_cost")
    parser.add_argument("--region", choices=tuple(run.SCHEDULES), required=True)
    parser.add_argument("--part", choices=("P1", "P2"), default="P1")
    parser.add_argument("--parents", choices=("uniform", "smoothed"), required=True)
    parser.add_argument("--events", type=int, required=True)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    row = measure(Path(), args.region, args.part, args.parents, args.events)
    held: dict[str, Any] = (
        json.loads(args.out.read_text(encoding="utf-8"))
        if args.out.exists()
        else {"label": LABEL, "windows": []}
    )
    key = ("region_id", "part", "background_parents", "invented_events")
    others = [w for w in held["windows"] if [w[k] for k in key] != [row[k] for k in key]]
    held["windows"] = sorted([*others, row], key=lambda w: [w[k] for k in key])
    write_json(args.out, held)
    say(json.dumps(row, indent=1))


if __name__ == "__main__":
    main()

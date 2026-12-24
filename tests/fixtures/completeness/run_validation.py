"""Run both checks of the completeness field and write ``reports/COMPLETENESS_FIELD.json``.

    uv run python -m tests.fixtures.completeness.run_validation synthetic
    uv run python -m tests.fixtures.completeness.run_validation real

``real`` reads only committed fixtures. Windows, neighbourhoods and block lengths are the constants
below. They were fixed and committed before the script was first run on the real slices; what had
been looked at by then was each slice's overall magnitude histogram and its event count per year.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np

from rupture.domain import Catalog, EventType, McMethod
from rupture.domain.completeness_field import CompletenessField
from rupture.domain.completeness_xt import compose_completeness
from rupture.pipelines.b_positive import b_positive_pooled
from rupture.pipelines.completeness import (
    InsufficientDataError,
    b_value_aki,
    b_value_stability,
    bin_magnitudes,
    maximum_curvature,
)
from rupture.pipelines.completeness_field import FieldConfig, estimate_completeness_field
from rupture.pipelines.completeness_validation import (
    SYNTHETIC_START,
    StepTruth,
    heldout_cell_error,
    heldout_magnitude_score,
    step_recovery,
    synthetic_step_catalog,
)
from tests.fixtures.completeness import loader

OUT = Path(__file__).resolve().parents[3] / "reports" / "COMPLETENESS_FIELD.json"
METHODS = (McMethod.MAXIMUM_CURVATURE, McMethod.B_VALUE_STABILITY)  # the first is primary


def _t(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


@dataclass(frozen=True)
class Comparison:
    load: Callable[[], Catalog]
    bbox: tuple[float, float, float, float]
    early_start: datetime
    split: datetime
    later_end: datetime
    config: FieldConfig
    block_days: float
    min_trigger: float


CALIFORNIA = (-122.0, 32.0, -114.0, 37.5)
NEPAL = (80.0, 26.0, 89.0, 31.0)
TURKIYE = (35.0, 35.5, 42.0, 40.0)
DENSE = FieldConfig(lowest_full_bin=0.6)  # queried at 0.5, magnitudes to two decimals
CUT_AT_3 = FieldConfig(lowest_full_bin=3.1)  # queried at 3.0, magnitudes to two decimals
# Teleseismic mb to one decimal, queried at 3.8. Scordilis maps 3.8 and 3.9 into the Mw 4.3 bin.
SPARSE = FieldConfig(cell_size_deg=1.0, n_nearest=100, max_radius_km=300.0, lowest_full_bin=4.3)

COMPARISONS: dict[str, Comparison] = {
    "california-2017": Comparison(
        loader.california_2017, CALIFORNIA,
        _t("2017-01-01"), _t("2017-07-01"), _t("2018-01-01"), DENSE, 7.0, 3.5,
    ),
    "california-2018-2019": Comparison(
        loader.california_2018_2019, CALIFORNIA,
        _t("2018-01-01"), _t("2019-07-04"), _t("2020-01-01"), CUT_AT_3, 7.0, 4.0,
    ),
    "nepal-quiet": Comparison(
        loader.nepal, NEPAL,
        _t("2005-01-01"), _t("2011-01-01"), _t("2015-04-25"), SPARSE, 30.0, 5.0,
    ),
    "nepal-gorkha": Comparison(
        loader.nepal, NEPAL,
        _t("2005-01-01"), _t("2015-04-25T06:11:00"), _t("2015-06-10"), SPARSE, 1.0, 5.0,
    ),
    "turkiye-quiet": Comparison(
        loader.turkiye, TURKIYE,
        _t("2013-01-01"), _t("2021-01-01"), _t("2023-02-06"), SPARSE, 30.0, 5.0,
    ),
    "turkiye-kahramanmaras": Comparison(
        loader.turkiye, TURKIYE,
        _t("2013-01-01"), _t("2023-02-06T01:17:00"), _t("2023-03-20"), SPARSE, 1.0, 5.0,
    ),
}  # fmt: skip


# ---------------------------------------------------------------------- synthetic
def synthetic() -> dict[str, Any]:
    """A SYNTHETIC step in Mc from 1.5 to 2.5, ten recorded events west for each one east."""
    truth = StepTruth(boundary_lon=2.0, mc_west=1.5, mc_east=2.5)
    bbox = (0.0, 0.0, 4.0, 4.0)
    base = FieldConfig(lowest_full_bin=0.0)
    seeds = 20
    rows = []
    for method in METHODS:
        for sigma in (0.0, 0.2):
            for n_nearest in (75, 150, 300):
                cfg = replace(base, method=method, n_nearest=n_nearest)
                groups: dict[str, list[Any]] = {"one_side": [], "straddling": []}
                for seed in range(seeds):
                    cat = synthetic_step_catalog(
                        truth, bbox=bbox, n_west=4000, n_east=400, detection_sigma=sigma, seed=seed
                    )
                    field = estimate_completeness_field(
                        cat,
                        window_start=SYNTHETIC_START,
                        window_end=SYNTHETIC_START + timedelta(days=365),
                        area=bbox,
                        config=cfg,
                    )
                    for k, v in step_recovery(field, truth).items():
                        groups[k].append(v)
                row: dict[str, Any] = {
                    "method": str(method),
                    "detection_sigma": sigma,
                    "n_nearest": n_nearest,
                }
                for k, vs in groups.items():
                    weights = np.array([v.n_known for v in vs], dtype=float)
                    known = [v for v in vs if v.n_known]
                    row[k] = {
                        "cells": int(sum(v.n_cells for v in vs)),
                        "known": int(weights.sum()),
                        **{
                            name: round(
                                float(
                                    np.average(
                                        [getattr(v, name) for v in known],
                                        weights=[v.n_known for v in known],
                                    )
                                ),
                                3,
                            )
                            for name in ("mean_error", "mean_abs_error", "coverage")
                            if known
                        },
                    }
                rows.append(row)
                print(row, flush=True)  # noqa: T201
    return {"label": "SYNTHETIC", "truth": asdict(truth), "seeds": seeds, "rows": rows}


# ---------------------------------------------------------------------- real
def _mags(cat: Catalog, floor: float) -> np.ndarray:
    return np.array(
        [
            e.mw
            for e in sorted(cat.events, key=lambda e: e.origin_time)
            if e.event_type is EventType.EARTHQUAKE and e.mw is not None and e.mw >= floor - 0.05
        ]
    )


def _summary(field: CompletenessField) -> dict[str, Any]:
    known = [c for c in field.cells if c.mc is not None]
    reasons = [str(c.unknown_reason) for c in field.cells if c.mc is None]
    out: dict[str, Any] = {
        "cells": len(field.cells),
        "known": len(known),
        "null": {r: reasons.count(r) for r in sorted(set(reasons))},
        "notes": field.notes,
    }
    if known:
        mc = np.array([c.mc for c in known])
        out["mc_min_median_max"] = [float(np.min(mc)), float(np.median(mc)), float(np.max(mc))]
        out["median_interval_width"] = round(
            float(np.median([(c.mc_high or 0) - (c.mc_low or 0) for c in known])), 3
        )
        out["median_radius_km"] = round(
            float(np.median([c.neighbourhood_radius_km for c in known])), 1
        )
    return out


def _b_check(cat: Catalog, bbox_cell: float, floor: float, mc: float) -> dict[str, Any]:
    """The ordinary b above the scalar Mc, beside b-positive differenced within grid cells."""
    out: dict[str, Any] = {}
    mags = _mags(cat, floor)
    try:
        b, s, n = b_value_aki(bin_magnitudes(mags), mc)
        out["aki"] = {"b": round(b, 3), "sigma": round(s, 3), "n": n, "mc": mc}
    except InsufficientDataError as exc:
        out["aki"] = str(exc)
    cells: dict[tuple[int, int], list[float]] = {}
    for e in sorted(cat.events, key=lambda e: e.origin_time):
        if e.event_type is EventType.EARTHQUAKE and e.mw is not None and e.mw >= floor - 0.05:
            key = (int(e.longitude // bbox_cell), int(e.latitude // bbox_cell))
            cells.setdefault(key, []).append(e.mw)
    for dm_min in (0.1, 0.2):
        try:
            bp = b_positive_pooled(cells.values(), dm_min=dm_min)
            out[f"b_positive_dm{dm_min}"] = {
                "b": round(bp.b, 3), "sigma": round(bp.sigma, 3), "n": bp.n_differences,
            }  # fmt: skip
        except InsufficientDataError as exc:
            out[f"b_positive_dm{dm_min}"] = str(exc)
    return out


def _round(value: Any) -> Any:
    if isinstance(value, float):
        return round(value, 4)
    if isinstance(value, dict):
        return {k: _round(v) for k, v in value.items()}
    return value


def compare(c: Comparison) -> dict[str, Any]:
    cat = c.load()
    floor = c.config.lowest_full_bin
    assert floor is not None
    out: dict[str, Any] = {
        "catalog": cat.id,
        "early": [c.early_start.isoformat(), c.split.isoformat()],
        "later": [c.split.isoformat(), c.later_end.isoformat()],
        "methods": {},
    }
    early, later = cat.between(c.early_start, c.split), cat.between(c.split, c.later_end)
    for method in METHODS:
        cfg = replace(c.config, method=method)
        mags = _mags(early, floor)
        if method is McMethod.MAXIMUM_CURVATURE:
            scalar: float | None = maximum_curvature(mags)
        else:
            stable = b_value_stability(mags)
            scalar = None if stable is None else stable[0]
        field, later_field = (
            estimate_completeness_field(cat, window_start=a, window_end=b, area=c.bbox, config=cfg)
            for a, b in ((c.early_start, c.split), (c.split, c.later_end))
        )
        row: dict[str, Any] = {
            "scalar_mc": scalar,
            "field": _summary(field),
            "later_field": _summary(later_field),
        }
        out["methods"][str(method)] = row
        if scalar is None:
            row["heldout"] = "no regional scalar: the estimator refused"
            continue
        if method is McMethod.MAXIMUM_CURVATURE:
            out["b_early"] = _b_check(early, cfg.cell_size_deg, floor, scalar)
            out["b_later"] = _b_check(later, cfg.cell_size_deg, floor, scalar)
        try:
            score = heldout_magnitude_score(
                cat, field,
                scalar_mc=scalar,
                later_end=c.later_end,
                lowest_bin=floor,
                block_days=c.block_days,
                later_field=later_field,
                composed=compose_completeness(
                    field, cat.events, min_trigger_magnitude=c.min_trigger
                ),
            )  # fmt: skip
            row["heldout"] = _round(asdict(score))
        except ValueError as exc:
            row["heldout"] = f"not computed: {exc}"
        cell_error = heldout_cell_error(field, later_field, scalar_mc=scalar)
        row["cell_error"] = None if cell_error is None else _round(asdict(cell_error))
    return out


def main(which: str) -> None:
    doc = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    if which == "synthetic":
        doc["synthetic"] = synthetic()
    else:
        doc["real"] = {}
        for name, c in COMPARISONS.items():
            doc["real"][name] = compare(c)
            print(name, json.dumps(doc["real"][name], indent=1), flush=True)  # noqa: T201
    doc["generated_by"] = "tests.fixtures.completeness.run_validation"
    OUT.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])

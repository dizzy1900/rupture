"""Rerun the checks of the completeness field behind ``reports/COMPLETENESS_FIELD.json``.

    uv run python -m tests.fixtures.completeness.run_validation synthetic
    uv run python -m tests.fixtures.completeness.run_validation real
    uv run python -m tests.fixtures.completeness.run_validation ridgecrest
    uv run python -m tests.fixtures.completeness.run_validation post_hoc

A second argument to ``real`` or ``post_hoc`` reruns that one entry, e.g. ``real california-2017``.

Results go to ``reports/COMPLETENESS_FIELD.rerun.json``, which git ignores. The committed evidence
came from the original ComCat cuts and is never overwritten; compare the two files instead.

``synthetic`` needs no data. ``ridgecrest``, and the ``california-2017`` and ``ridgecrest`` entries
of ``real`` and ``post_hoc``, read slices that are not in the repository::

    uv run python -m tests.fixtures.completeness.download california-2017
    uv run python -m tests.fixtures.completeness.download ridgecrest-2019

ComCat revises records, so numbers from a new download can differ from the committed ones. The
rerun file says under ``slices`` whether each local copy is the original cut.

Every other entry reads committed fixtures. Windows, neighbourhoods and block lengths are the
constants below. They were fixed and committed before the script was first run on the real slices;
what had been looked at by then was each slice's overall magnitude histogram and its event count per
year.

``ridgecrest`` was added after ``real`` had run, because 2017 holds no large earthquake and so left
the time argument untested; its settings were in turn committed before it was run.

``post_hoc`` was written after seeing the ``real`` results, to explain them. It is exploration.
"""

from __future__ import annotations

import functools
import gzip
import json
import sys
from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
from scipy.special import ndtr

from rupture.domain import Catalog, EventType, MagnitudeType, McMethod
from rupture.domain.completeness import HELMSTETTER_2006, StaiCoefficients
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
    MagnitudeModel,
    Recovery,
    StepTruth,
    block_bootstrap,
    fit_magnitude_model,
    heldout_cell_error,
    heldout_magnitude_score,
    recorded_magnitudes,
    step_recovery,
    synthetic_step_catalog,
)
from tests.fixtures.completeness import loader
from tests.fixtures.completeness.download import CUTS, comparison

OUT = Path(__file__).resolve().parents[3] / "reports" / "COMPLETENESS_FIELD.rerun.json"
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
    seeds = 10
    rows = []
    catalogs = {
        (sigma, seed): synthetic_step_catalog(
            truth, bbox=bbox, n_west=4000, n_east=400, detection_sigma=sigma, seed=seed
        )
        for sigma in (0.0, 0.2)
        for seed in range(seeds)
    }
    for method in METHODS:
        for sigma in (0.0, 0.2):
            for n_nearest in (75, 150, 300):
                cfg = replace(base, method=method, n_nearest=n_nearest)
                groups: dict[str, list[Any]] = {}
                stricter: dict[str, dict[str, list[Any]]] = {}
                for seed in range(seeds):
                    field = estimate_completeness_field(
                        catalogs[sigma, seed],
                        window_start=SYNTHETIC_START,
                        window_end=SYNTHETIC_START + timedelta(days=365),
                        area=bbox,
                        config=cfg,
                    )
                    for k, v in step_recovery(field, truth).items():
                        groups.setdefault(k, []).append(v)
                    for sigmas in (2.5, 3.0) if sigma else ():
                        up = (sigmas - 2.0) * sigma
                        moved = StepTruth(
                            truth.boundary_lon, truth.mc_west + up, truth.mc_east + up
                        )
                        for k, v in step_recovery(field, moved).items():
                            at = f"{100 * ndtr(sigmas):.1f}%_detected"
                            stricter.setdefault(k, {}).setdefault(at, []).append(v)
                row: dict[str, Any] = {
                    "method": str(method),
                    "detection_sigma": sigma,
                    "n_nearest": n_nearest,
                }
                for k, vs in groups.items():
                    row[k] = {
                        "cells": sum(v.n_cells for v in vs),
                        "known": sum(v.n_known for v in vs),
                        **_pooled(
                            vs, "mean_error", "mean_abs_error", "coverage", "high_below_truth"
                        ),
                        **{
                            f"if_mc_means_{at}": _pooled(again, "coverage", "high_below_truth")
                            for at, again in stricter.get(k, {}).items()
                        },
                    }
                rows.append(row)
    return {
        "label": "SYNTHETIC",
        "truth": asdict(truth),
        "truth_means": "gradual detection: the magnitude at which 97.7 % of events are recorded",
        "seeds": seeds,
        "rows": rows,
    }


def _pooled(parts: list[Recovery], *names: str) -> dict[str, float]:
    """Each quantity averaged over the known cells of every catalogue."""
    known = [v for v in parts if v.n_known]
    weights = [v.n_known for v in known]
    return {
        name: round(float(np.average([getattr(v, name) for v in known], weights=weights)), 3)
        for name in names
        if known
    }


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


@functools.cache
def _california_background(
    start: datetime, end: datetime
) -> tuple[CompletenessField, MagnitudeModel]:
    """The 2017 field, and the detection model fitted to the 2017 events in its known cells."""
    cat = loader.california_2017()
    field = estimate_completeness_field(
        cat, window_start=start, window_end=end, area=CALIFORNIA, config=DENSE
    )
    lookup = {(c.lon, c.lat): c.mc for c in field.cells}
    seen = [
        (e.mw, lookup.get((e.longitude // 0.5 * 0.5, e.latitude // 0.5 * 0.5)))
        for e in cat.events
        if e.mw is not None and e.mw >= 0.55
    ]
    known = [(m, mc) for m, mc in seen if mc is not None]
    model = fit_magnitude_model(
        bin_magnitudes([m for m, _ in known]), np.array([mc for _, mc in known]), lowest_bin=0.6
    )
    return field, model


def ridgecrest(
    *, coefficients: StaiCoefficients = HELMSTETTER_2006, min_trigger: float = 3.5
) -> dict[str, Any]:
    """Does Mc(x, t) describe the first two weeks at Ridgecrest better than Mc(x) alone?

    Background and detection model come from 2017 only. The later slice is cut at 1.5, so the model
    is renormalised above 1.6. The share of events below Mc(x, t) is reported beside the share
    expected if it were right, because most recorded events lie below a correct threshold too.

    The third candidate is a *constant* threshold fitted to the later slice itself: it has seen the
    answer, and Mc(x, t) has not. Its likelihood has no interior maximum here, so the fit stops on
    the search box and says so in ``at_bound``. Read its score, not its parameters: moving the bound
    on ``offset`` from -3 to -30 raised its log likelihood by 0.54 in total over the 9,782 events.
    """
    start, end = _t("2017-01-01"), _t("2018-01-01")
    mainshock, lowest = _t("2019-07-04T17:33:49"), 1.6
    later = loader.ridgecrest_2019()
    field, model = _california_background(start, end)
    xt = compose_completeness(
        field, later.events, min_trigger_magnitude=min_trigger, coefficients=coefficients
    )
    rows = []
    for e in later.events:
        if e.mw is None or e.mw < lowest - 0.05 or e.origin_time <= mainshock:
            continue
        at = xt.at(e.longitude, e.latitude, e.origin_time)
        if at.mc is not None:
            days = (e.origin_time - mainshock).total_seconds() / 86400.0
            rows.append((days, e.mw, at.background_mc, at.mc))
    days, raw, base, raised = (np.array(col, dtype=float) for col in zip(*rows, strict=True))
    mags = bin_magnitudes(raw)
    cut = replace(model, lowest_bin=lowest)
    constant = fit_magnitude_model(mags, np.full(mags.size, 2.0), lowest_bin=lowest)
    below = mags < raised - 0.05
    expected = cut.fraction_below(raised)
    log_field = cut.log_prob(mags, base)
    log_xt = cut.log_prob(mags, np.round(raised, 2))
    log_constant = constant.log_prob(mags, np.full(mags.size, 2.0))
    blocks = np.floor(days / 0.25).astype(np.int64)  # six hours
    out: dict[str, Any] = {
        "background_window": [start.isoformat(), end.isoformat()],
        "scored_from": mainshock.isoformat(),
        "n_earthquakes_without_mw": sum(e.mw is None for e in later.events),
        "model_from_2017": _round(asdict(cut)),
        "constant_fitted_to_the_later_slice": _round(asdict(constant)),
        "triggers": len(xt.triggers),
        "periods": {},
    }
    for name, lo, hi in (
        ("all", 0.0, 99.0),
        ("day 0-1", 0.0, 1.0),
        ("day 1-3", 1.0, 3.0),
        ("day 3-14", 3.0, 99.0),
    ):
        k = (days >= lo) & (days < hi)
        rng = np.random.default_rng(0)
        out["periods"][name] = {
            "n": int(k.sum()),
            "median_background_mc": float(np.median(base[k])),
            "median_mc_xt": round(float(np.median(raised[k])), 2),
            "recorded_below_mc_xt": round(float(below[k].mean()), 3),
            "expected_below_if_mc_xt_were_right": round(float(expected[k].mean()), 3),
            "xt_minus_field": _round(
                asdict(block_bootstrap((log_xt - log_field)[k], blocks[k], 2000, rng))
            ),
            "xt_minus_hindsight_constant": _round(
                asdict(block_bootstrap((log_xt - log_constant)[k], blocks[k], 2000, rng))
            ),
            "excess_below": _round(
                asdict(block_bootstrap((below - expected)[k], blocks[k], 2000, rng))
            ),
        }
    return out


# ---------------------------------------------------------------------- post hoc
def _native_mb(cat: Catalog) -> Catalog:
    """Only the mb events, with mb left unconverted in the ``mw`` slot. For this check only."""
    kept = tuple(
        e.model_copy(update={"mw": e.magnitude.value, "mw_conversion": "none:native-mb-check"})
        for e in cat.events
        if e.magnitude.type is MagnitudeType.MB and e.event_type is EventType.EARTHQUAKE
    )
    return cat.model_copy(update={"events": kept, "id": f"{cat.id}/native-mb"})


def lattice_bias() -> list[dict[str, Any]]:
    """SYNTHETIC. MAXC on mb converted to Mw, against MAXC on mb with the *answer* converted.

    Scordilis maps the 0.1 mb lattice onto a 0.085 Mw lattice, so about every sixth 0.1 Mw bin (3
    in 17) receives two mb values. Maximum curvature looks for the fullest bin.
    """
    rows = []
    for mc_mb in (4.0, 4.1, 4.2, 4.3, 4.4, 4.5):
        rng = np.random.default_rng(round(mc_mb * 10))
        truth = 0.85 * mc_mb + 1.03
        errors: dict[str, list[float]] = {"on_converted_mw": [], "on_mb_then_converted": []}
        for _ in range(300):
            mb = recorded_magnitudes(rng, 300, mc=mc_mb, sigma=0.2, b=1.0)
            errors["on_converted_mw"].append(maximum_curvature(0.85 * mb + 1.03) - truth)
            errors["on_mb_then_converted"].append(0.85 * maximum_curvature(mb) + 1.03 - truth)
        rows.append(
            {
                "true_mc_mb": mc_mb,
                "true_mc_mw": round(truth, 3),
                **{
                    k: {"mean_error": round(float(np.mean(v)), 3), "sd": round(float(np.std(v)), 3)}
                    for k, v in errors.items()
                },
            }
        )
    return rows


def aki_above_field(name: str) -> dict[str, Any]:
    """The ordinary b with each event held to its own cell's Mc instead of the scalar."""
    c = COMPARISONS[name]
    cat = c.load()
    field = estimate_completeness_field(
        cat, window_start=c.early_start, window_end=c.split, area=c.bbox, config=c.config
    )
    lookup = {(x.lon, x.lat): x.mc for x in field.cells}
    size = field.cell_size_deg
    out = {}
    for label, part in (
        ("early", cat.between(c.early_start, c.split)),
        ("later", cat.between(c.split, c.later_end)),
    ):
        for margin in (0.0, 0.2):
            above = []
            for e in part.events:
                mc = lookup.get((e.longitude // size * size, e.latitude // size * size))
                if e.mw is None or mc is None:
                    continue
                m = float(bin_magnitudes([e.mw])[0])
                if m >= mc + margin - 0.05:
                    above.append(m - mc - margin)
            b, sigma, n = b_value_aki(np.array(above), 0.0)
            out[f"{label}_mc_plus_{margin}"] = {"b": round(b, 3), "sigma": round(sigma, 3), "n": n}
    return out


def curve_sensitivity() -> list[dict[str, Any]]:
    """The Ridgecrest check with fewer triggers and a lower curve. Tuned on the scored data."""
    rows = []
    for min_trigger in (3.5, 5.0, 6.0):
        for offset in (4.5, 5.0, 5.5, 6.0):
            curve = HELMSTETTER_2006.model_copy(
                update={"offset": offset, "citation": "sensitivity check, not a measurement"}
            )
            got = ridgecrest(coefficients=curve, min_trigger=min_trigger)
            rows.append(
                {
                    "min_trigger": min_trigger,
                    "offset": offset,
                    "recorded_below_mc_xt": got["periods"]["all"]["recorded_below_mc_xt"],
                    "expected_below_if_mc_xt_were_right": got["periods"]["all"][
                        "expected_below_if_mc_xt_were_right"
                    ],
                    "xt_minus_field": {
                        k: [v["xt_minus_field"][x] for x in ("mean", "low", "high")]
                        for k, v in got["periods"].items()
                    },
                }
            )
    return rows


def native_mb(name: str) -> dict[str, Any]:
    c = COMPARISONS[name]
    return compare(
        replace(
            c,
            load=lambda: _native_mb(c.load()),
            config=replace(c.config, lowest_full_bin=3.8),
            min_trigger=99.0,  # the curve is written for the trigger's Mw, not mb
        )
    )


POST_HOC: dict[str, Callable[[], Any]] = {
    "SYNTHETIC_mb_lattice_bias": lattice_bias,
    "ridgecrest_curve_sensitivity": curve_sensitivity,
    "california-2017_aki_above_field": lambda: aki_above_field("california-2017"),
    "nepal-gorkha_native_mb": lambda: native_mb("nepal-gorkha"),
    "turkiye-kahramanmaras_native_mb": lambda: native_mb("turkiye-kahramanmaras"),
}


def main(which: str, only: str | None = None) -> None:
    doc = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    if which in ("real", "post_hoc"):
        parts: dict[str, Callable[[], Any]] = (
            POST_HOC
            if which == "post_hoc"
            else {k: functools.partial(compare, c) for k, c in COMPARISONS.items()}
        )
        block = {} if only is None else doc.get(which, {})
        if which == "post_hoc":
            block["label"] = "exploratory: written after the held-out results had been seen"
        for name in parts if only is None else (only,):
            block[name] = parts[name]()
        doc[which] = block
    else:
        doc[which] = {"synthetic": synthetic, "ridgecrest": ridgecrest}[which]()
    print(json.dumps(doc[which], indent=1))  # noqa: T201
    doc["slices"] = {
        name: comparison(cut, gzip.decompress(cut.path.read_bytes())).splitlines()
        for name, cut in CUTS.items()
        if cut.path.exists()
    }
    doc["generated_by"] = "tests.fixtures.completeness.run_validation"
    OUT.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:])

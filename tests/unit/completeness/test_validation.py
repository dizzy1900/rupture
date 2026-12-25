"""The held-out check can tell a true field from a wrong one, and refuses when it has no data."""

from __future__ import annotations

from datetime import timedelta

import numpy as np
import pytest

from rupture.domain import Catalog
from rupture.domain.completeness_xt import compose_completeness
from rupture.pipelines.completeness_field import FieldConfig, estimate_completeness_field
from rupture.pipelines.completeness_validation import (
    SYNTHETIC_START,
    StepTruth,
    fit_magnitude_model,
    heldout_cell_error,
    heldout_magnitude_score,
    recorded_magnitudes,
    step_recovery,
    synthetic_step_catalog,
)

BBOX = (0.0, 0.0, 4.0, 4.0)
SPLIT = SYNTHETIC_START + timedelta(days=180)
END = SYNTHETIC_START + timedelta(days=365)
CONFIG = FieldConfig(lowest_full_bin=0.0, n_bootstrap=20, cell_size_deg=1.0)


def _step(mc_east: float) -> Catalog:
    return synthetic_step_catalog(
        StepTruth(2.0, 1.5, mc_east),
        bbox=BBOX,
        n_west=2000,
        n_east=2000,
        detection_sigma=0.2,
        seed=5,
    )


def _score(cat: Catalog, scalar: float):
    field = estimate_completeness_field(
        cat, window_start=SYNTHETIC_START, window_end=SPLIT, area=BBOX, config=CONFIG
    )
    return heldout_magnitude_score(
        cat,
        field,
        scalar_mc=scalar,
        later_end=END,
        lowest_bin=0.0,
        block_days=7.0,
        n_bootstrap=300,
    )


def test_magnitude_model_normalises_and_recovers_b() -> None:
    cat = _step(1.5)
    mags = np.array([e.mw for e in cat.events], dtype=float)
    model = fit_magnitude_model(mags, np.full(mags.size, 1.5), lowest_bin=0.0)
    assert model.b == pytest.approx(1.0, abs=0.08)
    assert model.offset == pytest.approx(0.4, abs=0.08)  # Mc is two sigma above the 50 % point
    assert model.sigma == pytest.approx(0.2, abs=0.05)
    bins = np.arange(0.0, 9.05, 0.1)
    assert np.exp(model.log_prob(bins, np.full(bins.size, 1.5))).sum() == pytest.approx(1.0)


def test_most_recorded_events_lie_below_a_correct_threshold() -> None:
    """So "most of the catalogue is below it" does not refute a threshold; an excess does."""
    rng = np.random.default_rng(3)
    mags = recorded_magnitudes(rng, 20_000, mc=1.5, sigma=0.2, b=1.0)  # SYNTHETIC, true Mc 1.5
    model = fit_magnitude_model(mags, np.full(mags.size, 1.5), lowest_bin=0.0)
    expected = model.fraction_below(np.array([1.5, 2.5, 1.5]))
    assert expected[0] == expected[2] > 0.5
    assert expected[0] == pytest.approx((mags < 1.45).mean(), abs=0.02)
    # against a threshold one unit too high, what was recorded below it is far in excess
    assert (mags < 2.45).mean() > expected[1] + 0.2


def test_a_fit_stopped_by_its_search_box_says_so() -> None:
    rng = np.random.default_rng(4)
    mags = recorded_magnitudes(rng, 3000, mc=1.5, sigma=0.2, b=1.0)
    assert fit_magnitude_model(mags, np.full(mags.size, 1.5), lowest_bin=0.0).at_bound == ()
    # a threshold given 4 units too low needs offset = -3.6, outside the box
    stopped = fit_magnitude_model(mags, np.full(mags.size, -2.5), lowest_bin=0.0)
    assert "offset" in stopped.at_bound


def test_the_unsafe_side_of_a_step_is_not_averaged_away() -> None:
    """Astride a step the error sits on the poorly monitored side, and mc_high does not cover it."""
    truth = StepTruth(2.0, 1.5, 2.5)
    cat = synthetic_step_catalog(
        truth, bbox=BBOX, n_west=4000, n_east=400, detection_sigma=0.2, seed=0
    )
    field = estimate_completeness_field(
        cat,
        window_start=SYNTHETIC_START,
        window_end=END,
        area=BBOX,
        config=FieldConfig(lowest_full_bin=0.0),
    )
    got = step_recovery(field, truth)
    assert sum(r.n_cells for r in got.values()) == len(field.cells)
    low, high = got["astride_low_mc"], got["astride_high_mc"]
    assert low.high_below_truth is not None
    assert high.high_below_truth is not None
    assert low.high_below_truth < 0.2 < high.high_below_truth
    assert high.mean_error is not None
    assert high.mean_error < -0.3


def test_a_real_step_is_detected_and_a_shuffled_field_loses() -> None:
    score = _score(_step(2.5), scalar=1.7)
    assert score.field_minus_scalar.low > 0.0
    assert score.shuffled_minus_scalar.mean < score.field_minus_scalar.mean


def test_no_gain_is_claimed_when_there_is_no_spatial_structure() -> None:
    score = _score(_step(1.5), scalar=1.7)
    assert score.field_minus_scalar.low < 0.0


def test_too_little_data_is_refused_not_scored() -> None:
    cat = _step(2.5)
    with pytest.raises(ValueError, match="too few events in resolved cells"):
        _score(cat.model_copy(update={"events": cat.events[::40]}), scalar=1.7)


def test_a_composition_of_another_field_is_refused() -> None:
    cat = _step(2.5)
    field, other = (
        estimate_completeness_field(
            cat, window_start=SYNTHETIC_START, window_end=SPLIT, area=area, config=CONFIG
        )
        for area in (BBOX, (0.0, 0.0, 2.0, 4.0))
    )
    with pytest.raises(ValueError, match="built on another field"):
        heldout_magnitude_score(
            cat,
            field,
            scalar_mc=1.7,
            later_end=END,
            lowest_bin=0.0,
            block_days=7.0,
            composed=compose_completeness(other, cat.events, min_trigger_magnitude=5.0),
        )


def test_cell_error_needs_a_cell_known_in_both_windows() -> None:
    cat = _step(2.5)
    a, b = (
        estimate_completeness_field(cat, window_start=s, window_end=e, area=BBOX, config=CONFIG)
        for s, e in ((SYNTHETIC_START, SPLIT), (SPLIT, END))
    )
    got = heldout_cell_error(a, b, scalar_mc=1.7)
    assert got is not None
    assert got.field < got.scalar
    known = [c.mc for c in a.cells if c.mc is not None]
    assert got.earlier_cell_median == pytest.approx(np.median(known))
    later = {(c.lon, c.lat): c.mc for c in b.cells if c.mc is not None}
    shared = [later[c.lon, c.lat] for c in a.cells if c.mc and (c.lon, c.lat) in later]
    assert got.scalar_cell_median == pytest.approx(
        np.mean([abs(got.earlier_cell_median - m) for m in shared])
    )
    empty = estimate_completeness_field(
        cat, window_start=SYNTHETIC_START, window_end=SPLIT, area=(50, 50, 51, 51), config=CONFIG
    )
    assert heldout_cell_error(empty, b, scalar_mc=1.7) is None

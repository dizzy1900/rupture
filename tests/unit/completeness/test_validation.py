"""The held-out check can tell a true field from a wrong one, and refuses when it has no data."""

from __future__ import annotations

from datetime import timedelta

import numpy as np
import pytest

from rupture.domain import Catalog
from rupture.pipelines.completeness_field import FieldConfig, estimate_completeness_field
from rupture.pipelines.completeness_validation import (
    SYNTHETIC_START,
    StepTruth,
    fit_magnitude_model,
    heldout_cell_error,
    heldout_magnitude_score,
    synthetic_step_catalog,
)
from tests.fixtures.completeness import loader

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


def test_cell_error_needs_a_cell_known_in_both_windows() -> None:
    cat = _step(2.5)
    a, b = (
        estimate_completeness_field(cat, window_start=s, window_end=e, area=BBOX, config=CONFIG)
        for s, e in ((SYNTHETIC_START, SPLIT), (SPLIT, END))
    )
    got = heldout_cell_error(a, b, scalar_mc=1.7)
    assert got is not None
    assert got.field < got.scalar
    empty = estimate_completeness_field(
        cat, window_start=SYNTHETIC_START, window_end=SPLIT, area=(50, 50, 51, 51), config=CONFIG
    )
    assert heldout_cell_error(empty, b, scalar_mc=1.7) is None


def test_the_committed_california_slice_loads_and_is_cut_where_it_says() -> None:
    cat = loader.california_2017()
    assert len(cat) == 18_203
    known = [e.mw for e in cat.events if e.mw is not None]
    assert min(known) >= 0.5
    assert len(known) > 0.95 * len(cat)

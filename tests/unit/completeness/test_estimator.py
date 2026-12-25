"""The spatial Mc estimator: equality with the scalar estimators, nulls, leakage, resolution."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from rupture.adapters.sources.regions import default_regions_root, load_region
from rupture.domain import Catalog, EventType, McMethod
from rupture.domain.completeness_field import UnknownMcReason
from rupture.pipelines.completeness import b_value_stability, bin_magnitudes, maximum_curvature
from rupture.pipelines.completeness_field import (
    FieldConfig,
    estimate_completeness_field,
    maxc_from_counts,
    stability_from_counts,
)
from rupture.pipelines.completeness_validation import (
    SYNTHETIC_START,
    StepTruth,
    recorded_magnitudes,
    step_recovery,
    synthetic_step_catalog,
)
from tests.fixtures.completeness import loader

TRUTH = StepTruth(boundary_lon=2.0, mc_west=1.5, mc_east=2.5)
BBOX = (0.0, 0.0, 4.0, 4.0)
START = SYNTHETIC_START
END = START + timedelta(days=365)
# A perfectly sharp detection step looks exactly like a query cut, so the caller has to say there
# was no cut; test_a_sharp_threshold_and_a_query_cut_look_alike pins the other side of that.
CONFIG = FieldConfig(n_bootstrap=100, lowest_full_bin=1.0)


@pytest.fixture(scope="module")
def synthetic() -> Catalog:
    return synthetic_step_catalog(
        TRUTH, bbox=BBOX, n_west=4000, n_east=4000, detection_sigma=0.0, seed=1
    )


def test_synthetic_catalogue_says_so(synthetic: Catalog) -> None:
    assert synthetic.id.startswith("SYNTHETIC")
    assert {e.provenance.source for e in synthetic.events} == {"SYNTHETIC"}


@pytest.mark.parametrize("n", [40, 90, 400])
def test_count_forms_equal_the_scalar_estimators(n: int) -> None:
    rng = np.random.default_rng(n)
    base = np.round(1.0 + rng.exponential(0.43, size=n) + rng.normal(0, 0.1, size=n), 1)
    index = np.rint(base / 0.1).astype(int)
    first = int(index.min())
    counts = np.bincount(index - first)
    draws = rng.multinomial(n, counts / n, size=60)
    maxc = maxc_from_counts(draws, first, 0.1)
    stab = stability_from_counts(draws, first, 0.1)
    for row, a, b in zip(draws, maxc, stab, strict=True):
        mags = np.repeat((first + np.arange(row.size)) * 0.1, row)
        assert a == pytest.approx(maximum_curvature(mags))
        scalar = b_value_stability(mags)
        if scalar is None:
            assert np.isnan(b)
        else:
            assert b == pytest.approx(scalar[0])


def test_step_is_recovered_away_from_the_boundary(synthetic: Catalog) -> None:
    field = estimate_completeness_field(
        synthetic, window_start=START, window_end=END, area=BBOX, config=CONFIG
    )
    assert len(field.cells) == 64
    assert not field.is_scalar_only
    got = step_recovery(field, TRUTH)["one_side"]
    assert got.n_known == got.n_cells > 20
    # a sharp cut has its mode at Mc, so MAXC's +0.2 correction is the whole expected bias
    assert got.mean_error == pytest.approx(0.2, abs=0.1)


def test_completeness_below_magnitude_zero_is_an_estimate_not_an_error() -> None:
    """SYNTHETIC, true Mc -0.3: dense local networks record events this small."""
    truth = StepTruth(boundary_lon=2.0, mc_west=-0.3, mc_east=-0.3)
    cat = synthetic_step_catalog(
        truth, bbox=BBOX, n_west=2000, n_east=2000, detection_sigma=0.2, seed=1
    )
    field = estimate_completeness_field(
        cat,
        window_start=START,
        window_end=END,
        area=BBOX,
        config=FieldConfig(cell_size_deg=1.0, n_bootstrap=20, lowest_full_bin=-1.9),
    )
    known = [c.mc for c in field.cells if c.mc is not None]
    assert len(known) == len(field.cells) == 16
    assert np.mean(known) == pytest.approx(-0.3, abs=0.2)


def test_a_sharp_threshold_and_a_query_cut_look_alike(synthetic: Catalog) -> None:
    """Undeclared, the floor is inferred conservatively and the well-monitored side goes null."""
    field = estimate_completeness_field(
        synthetic,
        window_start=START,
        window_end=END,
        area=(0.0, 0.0, 1.0, 4.0),
        config=FieldConfig(n_bootstrap=20),
    )
    assert UnknownMcReason.AT_CATALOGUE_FLOOR in {c.unknown_reason for c in field.cells}


def test_an_event_at_or_after_the_window_end_changes_nothing(synthetic: Catalog) -> None:
    cut = START + timedelta(days=180)
    kwargs = {"window_start": START, "window_end": cut, "area": BBOX, "config": CONFIG}
    honest = estimate_completeness_field(synthetic.before(cut), **kwargs)
    at_cut = synthetic.events[0].model_copy(update={"origin_time": cut, "mw": 8.0, "id": "poison"})
    poisoned = synthetic.model_copy(update={"events": (*synthetic.events, *([at_cut] * 500))})
    assert estimate_completeness_field(poisoned, **kwargs).cells == honest.cells


def test_neighbourhood_is_recorded_and_adapts(synthetic: Catalog) -> None:
    small = FieldConfig(n_nearest=60, n_bootstrap=20)
    large = FieldConfig(n_nearest=400, n_bootstrap=20)
    radii = []
    for cfg in (small, large):
        field = estimate_completeness_field(
            synthetic, window_start=START, window_end=END, area=BBOX, config=cfg
        )
        for c in field.cells:
            assert c.n_neighbourhood is not None
            assert c.n_neighbourhood <= cfg.n_nearest
            assert c.neighbourhood_radius_km is not None
            assert c.neighbourhood_radius_km <= cfg.max_radius_km
        radii.append(np.mean([c.neighbourhood_radius_km for c in field.cells]))
    assert radii[0] < radii[1]


def test_too_few_events_is_null_with_a_reason(synthetic: Catalog) -> None:
    far = estimate_completeness_field(
        synthetic,
        window_start=START,
        window_end=END,
        area=(50.0, 50.0, 51.0, 51.0),
        config=CONFIG,
    )
    assert {c.mc for c in far.cells} == {None}
    assert {c.unknown_reason for c in far.cells} == {UnknownMcReason.TOO_FEW_EVENTS}
    assert {c.n_neighbourhood for c in far.cells} == {0}


@pytest.mark.parametrize("method", [McMethod.MAXIMUM_CURVATURE, McMethod.B_VALUE_STABILITY])
def test_a_magnitude_cut_is_not_reported_as_completeness(
    synthetic: Catalog, method: McMethod
) -> None:
    """Cut the catalogue above its true Mc: nothing about the network is left to see."""
    cut = synthetic.model_copy(
        update={"events": tuple(e for e in synthetic.events if (e.mw or 0) >= 2.95)}
    )
    field = estimate_completeness_field(
        cut,
        window_start=START,
        window_end=END,
        area=BBOX,
        config=FieldConfig(
            method=method,
            lowest_full_bin=3.0,
            n_nearest=300,
            max_radius_km=300.0,
            n_bootstrap=20,
        ),
    )
    reasons = [c.unknown_reason for c in field.cells]
    assert reasons.count(UnknownMcReason.AT_CATALOGUE_FLOOR) > 0.8 * len(reasons)


def test_result_does_not_depend_on_the_other_cells(synthetic: Catalog) -> None:
    whole = estimate_completeness_field(
        synthetic, window_start=START, window_end=END, area=BBOX, config=CONFIG
    )
    part = estimate_completeness_field(
        synthetic, window_start=START, window_end=END, area=(1.0, 1.0, 2.0, 2.0), config=CONFIG
    )
    by_origin = {(c.lon, c.lat): c for c in whole.cells}
    assert all(by_origin[(c.lon, c.lat)] == c for c in part.cells)


def test_a_region_keeps_the_cells_whose_centre_its_polygon_covers() -> None:
    """Expected cells were read off the octagon by hand, edge included as in the catalogue build."""
    field = estimate_completeness_field(
        loader.turkiye(),
        window_start=datetime(2013, 1, 1, tzinfo=UTC),
        window_end=datetime(2023, 1, 1, tzinfo=UTC),
        area=load_region(default_regions_root(loader.REPO_ROOT), "turkiye-eaf"),
        config=FieldConfig(cell_size_deg=1.0, n_bootstrap=1),
    )
    assert field.region_id == "turkiye-eaf"
    assert [(c.lat, c.lon) for c in field.cells] == [
        *((36.0, lon) for lon in (36.0, 37.0, 38.0)),
        *((37.0, lon) for lon in (35.0, 36.0, 37.0, 38.0, 39.0)),  # (35.5, 37.5) is on the edge
        *((38.0, lon) for lon in (37.0, 38.0, 39.0, 40.0, 41.0)),
        *((39.0, lon) for lon in (39.0, 40.0, 41.0)),
    ]


def test_events_without_mw_and_non_earthquakes_are_not_read(synthetic: Catalog) -> None:
    blast = synthetic.events[0].model_copy(update={"event_type": EventType.EXPLOSION})
    no_mw = synthetic.events[1].model_copy(update={"mw": None, "mw_conversion": None})
    noisy = synthetic.model_copy(
        update={"events": (*synthetic.events, *([blast] * 300), *([no_mw] * 300))}
    )
    kwargs = {"window_start": START, "window_end": END, "area": BBOX, "config": CONFIG}
    a = estimate_completeness_field(noisy, **kwargs)
    assert a.cells == estimate_completeness_field(synthetic, **kwargs).cells
    assert a.notes is not None
    assert "300 without Mw" in a.notes


def test_config_refuses_impossible_settings() -> None:
    with pytest.raises(ValueError, match="no field estimator"):
        FieldConfig(method=McMethod.MC_KS)
    with pytest.raises(ValueError, match="n_nearest"):
        FieldConfig(n_nearest=40, min_events=50)
    with pytest.raises(ValueError, match="min_events"):
        FieldConfig(min_events=5)


def test_the_real_slice_cut_at_m3_yields_no_field_before_ridgecrest() -> None:
    """The network does better than the query, so the slice cannot say where Mc is."""
    field = estimate_completeness_field(
        loader.california_2018_2019(),
        window_start=datetime(2018, 1, 1, tzinfo=UTC),
        window_end=datetime(2019, 7, 4, tzinfo=UTC),
        area=(-122.0, 32.0, -114.0, 37.5),
        config=FieldConfig(lowest_full_bin=3.1, n_bootstrap=20),
    )
    assert {c.mc for c in field.cells} == {None}
    assert UnknownMcReason.AT_CATALOGUE_FLOOR in {c.unknown_reason for c in field.cells}


def test_converted_magnitudes_are_counted_and_bias_the_mode() -> None:
    """A known defect (ADR-0074), pinned on SYNTHETIC mb so that a fix has to change this test."""
    cat = loader.turkiye()
    field = estimate_completeness_field(
        cat,
        window_start=datetime(2013, 1, 1, tzinfo=UTC),
        window_end=datetime(2023, 1, 1, tzinfo=UTC),
        area=(37.0, 37.0, 38.0, 38.0),
        config=FieldConfig(cell_size_deg=1.0, max_radius_km=300.0, n_bootstrap=20),
    )
    assert field.notes is not None
    assert " 0 of those used have an Mw converted" not in field.notes
    rng = np.random.default_rng(0)
    errors = {}
    for mc_mb in (4.3, 4.5):
        mb = recorded_magnitudes(rng, 5000, mc=mc_mb, sigma=0.2, b=1.0)
        errors[mc_mb] = maximum_curvature(0.85 * mb + 1.03) - (0.85 * mc_mb + 1.03)
        assert abs(0.85 * maximum_curvature(mb) + 1.03 - (0.85 * mc_mb + 1.03)) < 0.15
    assert errors[4.5] - errors[4.3] > 0.2
    # 20 steps of 0.085 span 17 bins of 0.1, so 3 bins in 17 hold two mb values
    bins = bin_magnitudes(0.85 * np.arange(38, 58) / 10 + 1.03)
    _, per_bin = np.unique(np.round(bins, 1), return_counts=True)
    assert (per_bin.size, int((per_bin == 2).sum())) == (17, 3)

"""One law for the background and for the parents of its descendants (ADR-0087, proposed).

Every catalogue and past event here is **SYNTHETIC** unless a test says it uses the committed
California fixture. Nothing is scored.
"""

from __future__ import annotations

import math
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import numpy as np
import pytest
from scipy.special import ndtr

from rupture.adapters.forecasting import etas_expected as ee
from rupture.adapters.forecasting.etas_batch import ContinuationProblem
from rupture.adapters.forecasting.etas_mizrahi import (
    SMOOTHED_PARENTS_TAG,
    CalculatedCounts,
    MizrahiETAS,
    gr_bin_probabilities,
    smoothed_background_mass,
)
from rupture.adapters.forecasting.grid import build_lattice, region_polygon
from rupture.adapters.forecasting.leakage import LeakageError
from rupture.adapters.storage.zarr_store import ZarrGridStore
from rupture.commands.forecast import _describe
from rupture.domain import Catalog, FitResult, ForecastCalculation, ForecastGrid, Region
from rupture.pipelines import background_law_check as check
from tests.unit.forecasting.conftest import FIT_CUTOFF, HORIZON
from tests.unit.forecasting.test_etas_expected import (
    DELTA_M,
    ISSUE,
    M_REF,
    rectangle,
    synthetic_parameters,
)

SETTINGS = CalculatedCounts(max_horizon_branching_ratio=1.0)
SMOOTHED = CalculatedCounts(max_horizon_branching_ratio=1.0, background_parents="smoothed")
NO_SOURCES = ee.SourceTable.from_columns([], [], [], [])


@pytest.fixture(scope="module")
def history(committed_fit: FitResult, fixture_catalog: Catalog) -> Catalog:
    return fixture_catalog.earthquakes().before(FIT_CUTOFF).at_least(committed_fit.mc)


@pytest.fixture(scope="module")
def fitted(committed_fit: FitResult, region: Region) -> MizrahiETAS:
    model = MizrahiETAS(auxiliary_years=0.5)
    model.load_fit(committed_fit, region)
    return model


@pytest.fixture(scope="module")
def default_grid(fitted: MizrahiETAS, history: Catalog) -> ForecastGrid:
    return fitted.forecast(history, FIT_CUTOFF, HORIZON, calculated=SETTINGS)


@pytest.fixture(scope="module")
def smoothed_grid(fitted: MizrahiETAS, history: Catalog) -> ForecastGrid:
    return fitted.forecast(history, FIT_CUTOFF, HORIZON, calculated=SMOOTHED)


@pytest.fixture(scope="module")
def clustered() -> ContinuationProblem:
    return check.background_only(*check.CASES["wide kernel"][:2])


def descendants(background: ee.BackgroundParents | ee.SmoothedParents) -> ee.ExpectedCounts:
    """SYNTHETIC. No history: every triggered event descends from a background event."""
    lattice, _, _ = rectangle(30.0, 36.0, 8, 8)
    return ee.expected_triggered_counts(
        synthetic_parameters(n=0.9),
        NO_SOURCES,
        lattice,
        ISSUE,
        timedelta(days=7),
        m_ref=M_REF,
        delta_m=DELTA_M,
        background=background,
    )


# ------------------------------------------------------------------ the default did not move
def test_the_default_is_the_forecast_made_before_the_choice_existed(
    fitted: MizrahiETAS, history: Catalog, default_grid: ForecastGrid, region: Region
) -> None:
    """Bit for bit: the grid is put together here from the calls ADR-0077 made, and compared."""
    fit = fitted.fit_result
    assert fit is not None
    state = fitted.issuance_state(fitted._inside_region(history, region), FIT_CUTOFF)
    lattice = build_lattice(region)
    old = ee.expected_triggered_counts(
        fit.parameters,
        ee.SourceTable.from_frame(state.sources),
        lattice,
        FIT_CUTOFF,
        HORIZON,
        m_ref=float(state.calc.m_ref),
        delta_m=region.magnitude_bin_width,
        m_max=None,
        background=ee.BackgroundParents(region_polygon(region), state.area_km2),
        max_horizon_branching_ratio=1.0,
    )
    total = 10.0 ** fit.parameters["log10_mu"] * state.area_km2 * 30.0
    past = (state.background_lats, state.background_lons, state.background_weights)
    background = total * smoothed_background_mass(lattice, *past, fitted.gaussian_scale)
    pmf = gr_bin_probabilities(
        fit.parameters["beta"],
        float(state.calc.m_ref) - region.magnitude_bin_width / 2.0,
        region.magnitude_bin_edges(),
        None,
    )
    assert np.array_equal(default_grid.counts(), np.outer(old.triggered + background, pmf))
    assert default_grid.id == ForecastGrid.make_id(fit.model_id, region.id, FIT_CUTOFF, HORIZON)
    assert default_grid.model_version == fitted.model_version
    assert "ADR-0087" not in (default_grid.notes or "")


def test_the_default_totals_are_the_ones_from_before_the_choice_existed(
    fitted: MizrahiETAS, history: Catalog, default_grid: ForecastGrid
) -> None:
    """Totals printed by commit beb1eab, the last one without the choice. Every field of these two
    grids but ``created_at``, and of six others, was also hashed there and here on one machine and
    is identical; between machines the last digits of ``exp`` differ, hence the tolerance."""
    assert default_grid.total_expected() == pytest.approx(1.2205612860104877, rel=1e-10)
    simulated = fitted.forecast(history, FIT_CUTOFF, HORIZON, n_simulations=6, seed=3)
    assert simulated.total_expected() == pytest.approx(1.1224424970636844, rel=1e-10)


def test_saying_uniform_is_saying_nothing(
    fitted: MizrahiETAS, history: Catalog, default_grid: ForecastGrid
) -> None:
    said = CalculatedCounts(max_horizon_branching_ratio=1.0, background_parents="uniform")
    grid = fitted.forecast(history, FIT_CUTOFF, HORIZON, calculated=said)
    ignore = {"created_at"}
    assert grid.model_dump(exclude=ignore) == default_grid.model_dump(exclude=ignore)


# ------------------------------------------------------------------ the choice is recorded
def test_a_smoothed_grid_cannot_pass_for_a_default_one(
    default_grid: ForecastGrid, smoothed_grid: ForecastGrid, tmp_path: Path
) -> None:
    assert smoothed_grid.id == f"{default_grid.id}-{SMOOTHED_PARENTS_TAG}"
    assert smoothed_grid.model_version == f"{default_grid.model_version}+{SMOOTHED_PARENTS_TAG}"
    assert "parents placed by the same smoothed law" in (smoothed_grid.notes or "")
    # the fit is the same one, and both say so
    assert smoothed_grid.parameter_snapshot_hash == default_grid.parameter_snapshot_hash
    assert smoothed_grid.model_id == default_grid.model_id
    store = ZarrGridStore(tmp_path)
    paths = {str(store.save(grid)) for grid in (default_grid, smoothed_grid)}
    assert len(paths) == 2  # one does not overwrite the other


def test_an_unknown_placement_is_refused() -> None:
    with pytest.raises(ValueError, match="background_parents"):
        CalculatedCounts(1.0, background_parents="smooth")  # type: ignore[arg-type]


# ------------------------------------------------------------------ what the choice changes
def test_only_the_place_of_background_descendants_changes(
    fitted: MizrahiETAS,
    history: Catalog,
    default_grid: ForecastGrid,
    smoothed_grid: ForecastGrid,
    region: Region,
) -> None:
    """On the committed fixture: the adapter's grid is the calculation with the state's own law."""
    fit = fitted.fit_result
    assert fit is not None
    state = fitted.issuance_state(fitted._inside_region(history, region), FIT_CUTOFF)
    problem = ContinuationProblem.from_issuance(
        state, region, build_lattice(region), FIT_CUTOFF, HORIZON, m_max=None
    )
    smooth, flat = (
        check.calculate(problem, check.parents_of(problem, p)) for p in ("smoothed", "uniform")
    )
    assert np.array_equal(smooth.first_generation, flat.first_generation)
    assert np.array_equal(smooth.later_generations, flat.later_generations)
    assert smooth.diagnostics.plane_total_background == flat.diagnostics.plane_total_background
    assert smooth.diagnostics.background_parents == "smoothed"
    assert flat.diagnostics.background_parents == "uniform"
    # from the simulator's problem and from the adapter's state: the same law, the same grid
    moved = (smoothed_grid.counts() - default_grid.counts()).sum(axis=1)
    pmf = gr_bin_probabilities(
        fit.parameters["beta"],
        float(state.calc.m_ref) - region.magnitude_bin_width / 2.0,
        region.magnitude_bin_edges(),
        None,
    )
    expected = (smooth.background_descendants - flat.background_descendants) * pmf.sum()
    np.testing.assert_allclose(moved, expected, rtol=0.0, atol=1e-10 * smoothed_grid.counts().max())
    assert np.abs(moved).max() > 1e-3 * smoothed_grid.counts().sum(axis=1).max()


def test_no_event_at_or_after_the_issue_time_is_used(
    fitted: MizrahiETAS, history: Catalog, fixture_catalog: Catalog, region: Region
) -> None:
    """The committed fixture holds Ridgecrest, days after this issue time."""
    fit = fitted.fit_result
    assert fit is not None
    everything = fixture_catalog.earthquakes().at_least(fit.mc)
    assert max(e.origin_time for e in everything.events) > FIT_CUTOFF
    with pytest.raises(LeakageError):
        fitted.forecast(everything, FIT_CUTOFF, HORIZON, calculated=SMOOTHED)
    # and with a lawful history, the places the parents take come from it and from nowhere else
    state = fitted.issuance_state(fitted._inside_region(history, region), FIT_CUTOFF)
    past = {(e.latitude, e.longitude) for e in history.events if e.origin_time < FIT_CUTOFF}
    placed = zip(state.background_lats, state.background_lons, strict=True)
    assert all((float(lat), float(lon)) in past for lat, lon in placed)


# ------------------------------------------------------------------ the law itself
def test_parents_have_the_mass_the_issued_grid_gives_the_background(
    clustered: ContinuationProblem,
) -> None:
    parents = check.parents_of(clustered, "smoothed")
    assert isinstance(parents, ee.SmoothedParents)
    lattice = clustered.lattice
    frame = ee._frame(lattice, None)
    want = smoothed_background_mass(
        lattice, parents.latitude, parents.longitude, parents.weight, parents.sigma_deg
    )
    for per_cell in (1, 4, 16):
        boxes = ee._parent_boxes(parents, lattice, frame, per_cell)
        by_cell = boxes.reshape(frame.ny, per_cell, frame.nx, per_cell).sum(axis=(1, 3))
        assert float(boxes.sum()) == pytest.approx(1.0, abs=1e-13)  # none is lost outside
        got = ee._on_lattice(lattice, frame, by_cell)
        np.testing.assert_allclose(got, want, rtol=0.0, atol=1e-13)
        assert float(got.sum()) == pytest.approx(1.0, abs=1e-12)  # and none is there


def test_parents_keep_to_the_cells_of_an_irregular_lattice() -> None:
    """A lattice with a hole and a notch whose indices do not start at zero, and past events beside
    each: the rule is about cells, not about their bounding rectangle."""
    square, _, _ = rectangle(30.0, 36.0, 12, 10)
    gone = {(5, 5), (5, 6), (6, 5)} | {(ix, iy) for ix in (10, 11) for iy in (0, 1, 2)}
    keys = [k for k in square.index_of if k not in gone and k[0] >= 3 and k[1] <= 8]
    lattice = replace(
        square,
        origins=tuple(square.origins[square.index_of[k]] for k in keys),
        index_of={k: n for n, k in enumerate(keys)},
    )
    parents = ee.SmoothedParents(
        np.array([36.55, 36.25, 36.7]), np.array([30.5, 31.02, 30.31]), np.ones(3), 0.1, 1.0e4
    )
    frame = ee._frame(lattice, None)
    assert (frame.ix0, frame.nx * frame.ny - lattice.n_cells) == (3, len(gone))
    boxes = ee._parent_boxes(parents, lattice, frame, 4)
    by_cell = boxes.reshape(frame.ny, 4, frame.nx, 4).sum(axis=(1, 3))
    got = ee._on_lattice(lattice, frame, by_cell)
    want = smoothed_background_mass(
        lattice, parents.latitude, parents.longitude, parents.weight, parents.sigma_deg
    )
    np.testing.assert_allclose(got, want, rtol=0.0, atol=1e-13)
    assert float(by_cell.sum()) == pytest.approx(float(got.sum()), abs=1e-13)  # none in the hole


def test_mass_is_conserved(clustered: ContinuationProblem) -> None:
    """Whole-plane totals do not depend on the placement, and a lattice much larger than the
    kernel finds nearly all of that total."""
    lattice, uniform, _ = rectangle(24.0, 30.0, 120, 120)
    law = ee.TriggeringLaw.from_fit(synthetic_parameters(n=0.9), m_ref=M_REF, delta_m=DELTA_M)
    weights, variance, plane = ee._descendant_mixture(law, 7.0, ee.Resolution(), uniform.area_km2)
    assert float(weights.sum()) == pytest.approx(plane, rel=1e-5)
    middle = ee.SmoothedParents(
        np.array([36.0]), np.array([30.0]), np.array([1.0]), 0.1, uniform.area_km2
    )
    frame = ee._frame(lattice, None)
    boxes = ee._parent_boxes(middle, lattice, frame, 4)
    near = variance < 50.0**2  # Gaussians that a region of 1,000 km by 1,300 km holds entirely
    field = ee._boxes_field(frame, boxes, np.where(near, weights, 0.0), variance)
    assert float(field.sum()) == pytest.approx(float(weights[near].sum()), rel=1e-9)

    totals = {
        p: check.calculate(clustered, check.parents_of(clustered, p))
        for p in ("smoothed", "uniform")
    }
    planes = {r.diagnostics.plane_total_background for r in totals.values()}
    assert len(planes) == 1
    assert all(0.8 < float(r.triggered.sum()) / planes.copy().pop() < 1.0 for r in totals.values())


@pytest.mark.parametrize("limit", ["many past events", "a very wide law"])
def test_smoothed_tends_to_uniform(limit: str) -> None:
    """SYNTHETIC. Past events on a fine grid reaching beyond the region, or a smoothing far wider
    than it, make the smoothed law uniform in degrees; the uniform code is a separate one."""
    _, uniform, _ = rectangle(30.0, 36.0, 8, 8)
    if limit == "many past events":  # spacing sigma / 2: ripples of exp(-79), margin 8 sigma
        lat, lon = np.meshgrid(np.arange(35.2, 37.6, 0.05), np.arange(29.2, 31.6, 0.05))
        parents = (lat.ravel(), lon.ravel(), np.ones(lat.size), 0.1)
        tolerance = 1e-4
    else:  # the density falls by (0.4 / 100)**2 across the region at most
        parents = (np.array([36.4]), np.array([30.4]), np.array([1.0]), 100.0)
        tolerance = 1e-4
    got = descendants(ee.SmoothedParents(*parents, uniform.area_km2)).triggered
    want = descendants(uniform).triggered
    np.testing.assert_allclose(got, want, rtol=tolerance)
    # and a narrow law from the same place is nowhere near it
    narrow = ee.SmoothedParents(
        np.array([36.4]), np.array([30.4]), np.array([1.0]), 0.1, uniform.area_km2
    )
    assert np.abs(descendants(narrow).triggered / want - 1.0).max() > 0.5


def test_away_from_the_edge_the_smoothing_variance_simply_adds() -> None:
    """A closed form for one Gaussian step: variances in km^2 add, with the jitter **in degrees**
    and therefore narrower in km from east to west."""
    lattice, _, _ = rectangle(29.0, 35.0, 20, 20)
    frame = ee._frame(lattice, None)
    lat, lon, sigma, variance = 36.03, 30.02, 0.1, 25.0
    parents = ee.SmoothedParents(np.array([lat]), np.array([lon]), np.array([1.0]), sigma, 1.0)

    def field(per_cell: int) -> np.ndarray:
        boxes = ee._parent_boxes(parents, lattice, frame, per_cell)
        return ee._boxes_field(frame, boxes, np.ones(1), np.array([variance]))

    def exact(sigma_lon: float) -> np.ndarray:
        scale = float(ee.km_per_degree_lon(lat))
        in_x = np.diff(ndtr((frame.lon_edges - lon) * scale / math.hypot(sigma_lon * scale, 5.0)))
        north = ee.KM_PER_DEGREE_LAT
        in_y = np.diff(ndtr((frame.lat_edges - lat) * north / math.hypot(sigma * north, 5.0)))
        return np.asarray(np.outer(in_y, in_x))

    got = (4.0 * field(16) - field(8)) / 3.0
    want = exact(sigma)
    # what is left is the east-west scale, which varies with latitude in the field and not here
    assert np.abs(got - want).max() < 2e-4 * want.max()
    in_km = exact(sigma / math.cos(math.radians(lat)))  # the jitter if it were isotropic in km
    assert np.abs(got - in_km).max() > 0.05 * want.max()


def test_the_box_size_converges_and_its_error_is_reported(clustered: ContinuationProblem) -> None:
    parents = check.parents_of(clustered, "smoothed")
    law = ee.TriggeringLaw.from_fit(synthetic_parameters(n=0.9), m_ref=M_REF, delta_m=DELTA_M)
    weights, variance, _ = ee._descendant_mixture(law, 7.0, ee.Resolution(), 1.0e5)
    lattice = clustered.lattice
    frame = ee._frame(lattice, None)
    problem = ee._Problem(law, NO_SOURCES, np.zeros(0), lattice, frame, parents, 7.0)
    assert isinstance(parents, ee.SmoothedParents)
    fields = [
        ee._smoothed_field(
            problem, parents, weights, variance, ee.Resolution(parent_boxes_per_cell=k)
        )
        for k in (1, 2, 4, 8)
    ]
    errors = [float(np.abs(f - fields[-1]).max() / fields[-1].max()) for f in fields[:-1]]
    assert errors[0] > 8.0 * errors[1] > 64.0 * errors[2], errors  # fourth order is 16
    assert errors[2] < 2e-4
    result = check.calculate(clustered, parents)
    assert result.diagnostics.resolution.parent_boxes_per_cell >= 8  # the default call refines it
    assert result.cell_error is not None
    assert float(result.cell_error.max()) < 1e-4 * float(result.triggered.max())


@pytest.mark.parametrize("case", sorted(check.CASES))
def test_calculated_and_simulated_descendants_agree(case: str) -> None:
    """SYNTHETIC, at a twentieth of the size of the run ADR-0087 reports. The two wrong
    calculations have to fail the same comparison."""
    found = check.against_simulator(case, scale=0.05)
    assert abs(found["whole_plane_t"]) < found["smoothed"]["t_limit"]
    assert found["smoothed"]["passed"], found["smoothed"]
    assert found["smoothed"]["dense_cells"] > 50
    assert not found["wrong_uniform_parents"]["passed"]
    assert not found["wrong_no_truncation"]["passed"]
    if case == "sloping edge":
        assert not found["wrong_rectangle_for_cells"]["passed"]


# ------------------------------------------------------------------ refusals
@pytest.mark.parametrize(
    "change",
    [
        {"weight": np.array([0.0])},
        {"weight": np.array([-1.0])},
        {"weight": np.array([math.nan])},
        {"latitude": np.array([math.inf])},
        {"latitude": np.array([36.4, 36.5])},
        {"sigma_deg": 0.0},
        {"area_km2": math.nan},
    ],
)
def test_a_law_that_places_nothing_is_refused(change: dict[str, object]) -> None:
    good = ee.SmoothedParents(np.array([36.4]), np.array([30.4]), np.array([1.0]), 0.1, 1.0e4)
    with pytest.raises(ee.ExpectedRateError):
        replace(good, **change)  # type: ignore[arg-type]


def test_a_cell_below_zero_is_refused_and_never_becomes_zero_events() -> None:
    """A jitter of a two-hundredth of a cell: with ``rtol`` off nothing else would notice."""
    lattice, _, _ = rectangle(30.0, 36.0, 8, 8)
    point = ee.SmoothedParents(np.array([36.431]), np.array([30.417]), np.ones(1), 5e-4, 1.0e4)
    narrow = synthetic_parameters(n=0.9)  # and a kernel as narrow, with the same branching ratio
    narrow["log10_k0"] += narrow["rho"] * (-3.0 - narrow["log10_d"])
    narrow["log10_d"] = -3.0
    with pytest.raises(ee.ToleranceError, match="too coarse"):
        ee.expected_triggered_counts(
            narrow,
            NO_SOURCES,
            lattice,
            ISSUE,
            timedelta(days=7),
            m_ref=M_REF,
            delta_m=DELTA_M,
            background=point,
            resolution=ee.Resolution(parent_boxes_per_cell=1),
            refine=False,
            rtol=None,
        )


def test_a_law_with_no_mass_in_any_cell_is_refused() -> None:
    far = ee.SmoothedParents(np.array([0.0]), np.array([0.0]), np.array([1.0]), 0.1, 1.0e4)
    with pytest.raises(ee.ExpectedRateError, match="no mass"):
        descendants(far)


# ------------------------------------------------------------------ the record kept with a forecast
def test_every_part_of_the_record_is_the_calculations_own(
    fitted: MizrahiETAS, history: Catalog, smoothed_grid: ForecastGrid, region: Region
) -> None:
    """Part by part: a sum over the parts, or the record against itself, hides two swapped ones."""
    fit = fitted.fit_result
    assert fit is not None
    grid, record = fitted.forecast_with_calculation(history, FIT_CUTOFF, HORIZON, SMOOTHED)
    assert np.array_equal(grid.counts(), smoothed_grid.counts())
    state = fitted.issuance_state(fitted._inside_region(history, region), FIT_CUTOFF)
    counts = fitted._expected_counts(state, FIT_CUTOFF, HORIZON, SMOOTHED)
    parts = ("first_generation", "later_generations", "background_descendants", "cell_error")
    for name in parts:
        assert np.array_equal(getattr(record, name), getattr(counts, name)), name
    d = record.diagnostics
    assert d == {
        **counts.diagnostics.as_dict(),
        "magnitude_from": fit.mc - region.magnitude_bin_width / 2.0,
        "lattice_total_background": d["lattice_total_background"],
    }
    mass = smoothed_background_mass(
        build_lattice(region),
        state.background_lats,
        state.background_lons,
        state.background_weights,
        fitted.gaussian_scale,
    )
    background = 10.0 ** fit.parameters["log10_mu"] * state.area_km2 * 30.0 * mass
    assert record.background == pytest.approx(background, rel=1e-12)
    for total, part in (
        ("lattice_total_background", record.background),
        ("lattice_total_first_generation", record.first_generation),
        ("lattice_total_later_generations", record.later_generations),
        ("lattice_total_background_descendants", record.background_descendants),
    ):
        assert d[total] == pytest.approx(math.fsum(part), rel=1e-12), total
    assert d["largest_source_magnitude"] == state.sources["magnitude"].max()
    assert d["largest_source_magnitude"] > state.sources["magnitude"].min()


def test_the_printed_figures_are_under_their_own_names() -> None:
    """Whole lines, from a made-up record in which every number is different."""
    record = ForecastCalculation(
        diagnostics={
            "magnitude_from": 2.75,
            "lattice_total_background": 11.0,
            "lattice_total_first_generation": 12.0,
            "lattice_total_later_generations": 13.0,
            "lattice_total_background_descendants": 14.0,
            "branching_ratio": 0.81,
            "horizon_branching_ratio": 0.62,
            "mean_progeny": 1.7,
            "growth_rate_per_day": None,
            "m_max_upper": 8.05,
            "largest_source_magnitude": 6.4,
            "branching_share_above_largest_source": 0.123,
            "productivity_tail_index": 1.9,
            "regional_tail_index": 3.1,
            "refinement_relative_total_change": 2.5e-6,
            "not_covered_by_rtol": "the approximation",
        },
        background=(1.0,),
        first_generation=(1.0,),
        later_generations=(1.0,),
        background_descendants=(1.0,),
        cell_error=None,
    )
    assert _describe(record) == [
        "in the region, M >= 2.75: 11 background, 12 direct aftershocks of past events, 13 later "
        "aftershocks of past events, 14 aftershocks of new background events",
        "direct offspring of a new event: 0.81 on average, 0.62 within the horizon; all its "
        "descendants within the horizon, itself included: 1.7; growth rate per day: none "
        "(none: that number is not above 1)",
        "largest magnitude allowed (upper edge of its bin): 8.05; share of offspring owed to new "
        "events larger than any past one used here (M 6.4): 12.3%",
        "tail index of an event's offspring: 1.9 everywhere, 3.1 inside the region (2 or less: the "
        "count has no variance; none: every moment is finite)",
        "change of the triggered total under a finer calculation: 2.5e-06. Not in it: the "
        "approximation",
        "this is a mean. Its median, quantiles, chance of no event, and value under another "
        "maximum magnitude are not calculated (ADR-0077)",
    ]

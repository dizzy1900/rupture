"""The batched ETAS simulator (ADR-0083, proposed). Every simulated number here is SYNTHETIC.

What can be checked exactly is checked exactly. The distributional checks run at a small share of
the size declared in ``rupture.pipelines.etas_batch_check``, which is where the evidence is.
"""

from __future__ import annotations

import math
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import patch

import csep
import numpy as np
import pytest
from csep.core.forecasts import CatalogForecast
from csep.core.regions import CartesianGrid2D
from etas.mc_b_est import simulate_magnitudes
from etas.simulation import simulate_aftershock_radius
from scipy import stats

from rupture.adapters.forecasting import etas_batch as sim
from rupture.adapters.forecasting.etas_batch_export import csep_catalogs, write_csep_ascii
from rupture.adapters.forecasting.etas_mizrahi import MizrahiETAS
from rupture.adapters.forecasting.grid import build_lattice, magnitude_bin_indices
from rupture.adapters.forecasting.leakage import LeakageError
from rupture.domain import HELMSTETTER_2006, Catalog, FitResult, Region
from rupture.pipelines import etas_batch_check as checks
from tests.unit.forecasting.conftest import FIT_CUTOFF, HORIZON

SEED = checks.SEED
COLUMNS = tuple(sim.EventTable.__dataclass_fields__)
PER_CATALOGUE = (
    "events",
    "events_in_lattice",
    "events_scored",
    "background_events",
    "later_generation_events",
    "generations",
    "censored",
    "lower_bound",
)


def _run(problem: sim.ContinuationProblem, n: int, **options: object) -> sim.SimulationResult:
    arguments: dict[str, object] = {"seed": SEED, "max_events_per_catalog": None, **options}
    return sim.simulate_continuations(problem, n_catalogs=n, **arguments)  # type: ignore[arg-type]


def _assert_same(a: sim.SimulationResult, b: sim.SimulationResult) -> None:
    for name in PER_CATALOGUE:
        assert np.array_equal(getattr(a, name), getattr(b, name)), name
    assert (a.proposals, a.proposals_kept) == (b.proposals, b.proposals_kept)
    for name in sim.SparseCounts.__dataclass_fields__:
        assert np.array_equal(getattr(a.sparse, name), getattr(b.sparse, name)), name
    assert a.table is not None
    assert b.table is not None
    for name in COLUMNS:
        assert np.array_equal(getattr(a.table, name), getattr(b.table, name)), name


# --------------------------------------------------------------------------- the random stream
@pytest.mark.parametrize(
    ("key", "counter", "expected"),
    [
        ((0, 0), (0, 0), (0xC2B6E3A8C2C69865, 0x6F81ED42F350084D)),
        ((2**64 - 1,) * 2, (2**64 - 1,) * 2, (0xE02CB7C4D95D277A, 0xD06633D0893B8B68)),
        (
            (0xA4093822299F31D0, 0x082EFA98EC4E6C89),
            (0x243F6A8885A308D3, 0x13198A2E03707344),
            (0x263C7D30BB0F0AF1, 0x56BE8361D3311526),
        ),
    ],
)
def test_threefry_reproduces_the_random123_vectors(
    key: tuple[int, int], counter: tuple[int, int], expected: tuple[int, int]
) -> None:
    a, b = sim._threefry(key[0], key[1], counter[0], counter[1], 1)
    assert (int(a[0]), int(b[0])) == expected


def test_threefry_does_not_depend_on_where_its_chunks_fall() -> None:
    n = 2 * sim._CHUNK + 5
    ids = np.arange(n, dtype=np.uint64)
    whole = sim._threefry(9, ids, ids[::-1].copy(), 3, n)
    piece = sim._threefry(9, ids[7:], ids[::-1][7:].copy(), 3, n - 7)
    assert np.array_equal(whole[0][7:], piece[0])
    assert np.array_equal(whole[1][7:], piece[1])


def test_uniforms_cannot_reach_either_end() -> None:
    """With 53 bits and a half, the word of all ones rounds to exactly 1 and log(0) follows."""
    words = np.array([0, 2**11, 2**64 - 2**12, 2**64 - 1], dtype=np.uint64)
    u = sim._unit(words)
    assert u.min() > 0.0
    assert u.max() < 1.0
    assert ((words >> np.uint64(11)).astype(float)[-1] + 0.5) * 2.0**-53 == 1.0
    law = checks._quiet().law
    assert np.isfinite(sim._magnitude(law, u)).all()
    assert np.isfinite(sim._radius(law, u, np.full(4, 8.0))).all()


def test_poisson_numbers_match_scipy() -> None:
    rng = np.random.default_rng(1)
    u, mean = rng.random(200_000), rng.random(200_000) * 50.0
    k = sim._poisson_inverse(u, mean)
    different = k != stats.poisson.ppf(u, mean)
    assert different.sum() <= 2
    for lam in (50.0, 1234.5, 1e6):
        k = sim._poisson_inverse(u[:20_000], lam)
        assert (stats.poisson.cdf(k, lam) >= u[:20_000]).all()
        assert (stats.poisson.cdf(k - 1, lam) < u[:20_000]).all()


def test_poisson_numbers_stay_sane_at_the_last_uniform() -> None:
    top = np.full(4, 1.0 - 2.0**-53)
    k = sim._poisson_inverse(top, np.array([1e-9, 0.5, 20.0, 49.9]))
    assert (k <= [3, 20, 80, 130]).all()
    assert sim._poisson_inverse(np.array([0.5]), 0.0).tolist() == [0]


# --------------------------------------------------------------------------- the law, no sampling
@pytest.mark.parametrize("omega", [-0.5, -0.0029, 0.0, 0.0127, 0.3])
@pytest.mark.parametrize("tau", [10.0, 3743.0])
def test_rates_match_the_packages_expected_aftershocks(omega: float, tau: float) -> None:
    law = replace(checks._quiet().law, omega=omega, tau=tau)
    windows = [(0, 1e-3), (0, 1), (0, 365), (0.02, 1.02), (5, 35), (30, 31), (300, 330)]
    if tau > 100.0:  # with tau of ten days nothing is left of a source this old
        windows += [(5000, 5030), (16_000, 16_030)]
    for lo, hi in windows:
        m = np.array([4.35, 4.4, 5.0, 6.1, 7.8, 8.5])
        ages, spans = np.full(6, float(lo)), np.full(6, float(hi - lo))
        kernel = sim._tapered_integral(law, ages, spans)
        ours = law.amplitude * np.exp(law.alpha * (m - law.m0)) * kernel
        package = checks.package_expected(law, (m, ages, ages + spans))
        # The package subtracts two incomplete gamma functions; allow it that cancellation.
        assert ours == pytest.approx(package, rel=1e-9)


def test_proposals_times_keep_probability_is_the_rate() -> None:
    """The thinning identity: dominating mass times the mean keep probability is the true mass."""
    problem = checks._old_sources()
    law, src, days = problem.law, problem.sources, problem.horizon_days
    nodes, weights = np.polynomial.legendre.leggauss(40)
    kept = np.zeros(len(src))
    for x, w in zip((nodes + 1.0) / 2.0, weights / 2.0, strict=True):
        u = np.full(len(src), x)
        kept += w * sim._keep_probability(law, sim._delay(law, u, src.age_days, days))
    mass = sim._dominating_mass(law, src, days) * kept
    assert mass == pytest.approx(problem.first_generation_means(), rel=1e-9)
    magnitude, left = np.array([4.4, 6.0]), np.array([30.0, 0.01])
    assert sim._offspring_mean(law, magnitude, left) == pytest.approx(
        checks.package_expected(replace(law, tau=1e9), (magnitude, np.zeros(2), left)), rel=1e-6
    )


@pytest.mark.parametrize("omega", [-0.5, -1e-9, 0.0, 1e-9, 0.0127, 0.3])
def test_delays_invert_their_own_distribution(omega: float) -> None:
    law = replace(checks._quiet().law, omega=omega)
    u = np.linspace(1e-6, 1.0 - 1e-6, 10_001)
    for age, span in ((0.0, 30.0), (0.02, 1.0), (15_000.0, 1.0)):
        t = sim._delay(law, u, age, span)
        assert (np.diff(t) > 0.0).all()
        reach = sim._log_reach(law, age, span)
        back = sim._phi(sim._log_reach(law, age, t), omega) / sim._phi(reach, omega)
        assert back == pytest.approx(u, rel=1e-12, abs=1e-15)


def test_distances_and_magnitudes_are_the_packages_formulas() -> None:
    law = checks._quiet().law
    u = np.random.default_rng(2).random(5000)
    parents = np.random.default_rng(3).uniform(4.35, 8.0, 5000)
    with patch("numpy.random.uniform", return_value=u):
        r = simulate_aftershock_radius(math.log10(law.d), law.gamma, law.rho, parents, law.m0)
        m = simulate_magnitudes(5000, law.beta, law.m0, law.m_upper)
    assert sim._radius(law, u, parents) == pytest.approx(r, rel=1e-10)
    assert sim._magnitude(law, u) == pytest.approx(m, rel=1e-13)


def test_degrees_use_the_packages_haversine_at_the_parents_latitude() -> None:
    law, n = checks._quiet().law, 1000
    rng = np.random.default_rng(4)
    u, v = rng.random(n), rng.random(n)
    lat, lon, m = rng.uniform(-70, 70, n), rng.uniform(0, 5, n), rng.uniform(4.4, 7, n)
    new_lat, new_lon = sim._displace(law, u, v, (lat, lon, m))
    r, azimuth = checks._offsets_from(lat, lon, new_lat, new_lon)
    assert r == pytest.approx(sim._radius(law, u, m), rel=1e-7)
    assert azimuth == pytest.approx(v, abs=1e-6)


def test_cells_are_the_lattices_own() -> None:
    lattice = checks._quiet().lattice
    rng = np.random.default_rng(5)
    lon, lat = rng.uniform(35, 42, 100_000), rng.uniform(35, 41, 100_000)
    lon[:20_000] = np.round(lon[:20_000], 1)  # on cell edges
    lat[10_000:30_000] = np.round(lat[10_000:30_000], 1)
    raster = sim._Tables.build(checks._quiet()).raster
    assert np.array_equal(sim._cells(lattice, raster, lon, lat), lattice.cell_indices(lon, lat))
    odd = np.array([np.nan, np.inf, -np.inf, 1e300])
    assert (sim._cells(lattice, raster, odd, np.full(4, 37.0)) == -1).all()


def test_slices_expand_every_child_once() -> None:
    counts = np.array([3, 0, 5, 1, 0, 11], dtype=np.int64)
    whole = [(int(r), int(o)) for r, o in zip(*next(sim._slices(counts, 100)), strict=True)]
    assert whole == [(i, k) for i, c in enumerate(counts) for k in range(c)]
    for limit in (1, 2, 4, 7, 20):
        parts = [
            (int(r), int(o))
            for row, ordinal in sim._slices(counts, limit)
            for r, o in zip(row, ordinal, strict=True)
        ]
        assert parts == whole
    assert not list(sim._slices(np.zeros(3, dtype=np.int64), 5))
    assert not list(sim._slices(np.zeros(0, dtype=np.int64), 5))


# --------------------------------------------------------------------------- reproducibility
@pytest.fixture(scope="module")
def active() -> sim.ContinuationProblem:
    return checks._sequence()


@pytest.fixture(scope="module")
def whole(active: sim.ContinuationProblem) -> sim.SimulationResult:
    return _run(active, 2000, keep_events=True)


@pytest.mark.parametrize(
    "options",
    [
        {"batch_size": 1000},
        {"batch_size": 7},
        {"batch_size": 1999},
        {"max_live_events": 1000},
        {"max_live_events": 37, "batch_size": 501},
    ],
)
def test_batches_and_memory_slices_change_nothing(
    active: sim.ContinuationProblem, whole: sim.SimulationResult, options: dict[str, int]
) -> None:
    _assert_same(whole, _run(active, 2000, keep_events=True, **options))


def test_a_catalogue_is_the_same_alone_as_in_a_run(
    active: sim.ContinuationProblem, whole: sim.SimulationResult
) -> None:
    assert whole.table is not None
    for first, n in ((500, 100), (1999, 1), (0, 10)):
        alone = _run(active, n, first_catalog=first, keep_events=True)
        assert alone.table is not None
        assert np.array_equal(alone.events, whole.events[first : first + n])
        inside = (whole.table.catalog >= first) & (whole.table.catalog < first + n)
        for name in COLUMNS:
            assert np.array_equal(getattr(alone.table, name), getattr(whole.table, name)[inside])


def test_smoothed_background_is_batch_free_too() -> None:
    problem = replace(
        checks._background_only(),
        smoothed_background=sim.SmoothedBackground(
            np.array([37.0, 38.0]), np.array([37.0, 39.0]), np.array([1.0, 3.0]), 0.1
        ),
    )
    a = _run(problem, 300, keep_events=True, background="smoothed")
    b = _run(problem, 300, keep_events=True, background="smoothed", batch_size=11)
    _assert_same(a, b)
    assert a.table is not None
    assert (a.table.cell[a.table.is_background] >= 0).all()


def test_seeds_and_stream_versions_give_unrelated_samples(active: sim.ContinuationProblem) -> None:
    base = _run(active, 5000)
    other = _run(active, 5000, seed=SEED + 1)
    versioned = sim._Stream.from_seed(SEED, version=sim.STREAM_VERSION + 1)
    with patch.object(sim._Stream, "from_seed", return_value=versioned):
        later = _run(active, 5000)
    for sample in (other, later):
        r = np.corrcoef(base.events, sample.events)[0, 1]
        assert abs(r) * math.sqrt(5000) <= 3.9
        assert np.mean(base.events == sample.events) < 0.1


def test_forecast_seeds_differ_by_day_and_label() -> None:
    day = datetime(2022, 1, 1, tzinfo=UTC)
    seeds = {
        sim.derive_seed(s, day + timedelta(days=d), label)
        for s in (1, 2)
        for d in range(50)
        for label in ("etas", "etas-i")
    }
    assert len(seeds) == 200
    assert sim.derive_seed(1, day, "etas") == sim.derive_seed(1, day, "etas")


# --------------------------------------------------------------------------- nothing silently lost
def test_counts_tables_and_sparse_counts_agree() -> None:
    law = replace(checks._sequence().law, m_upper=9.55)
    problem = replace(checks._sequence(), law=law)
    result = _run(problem, 5000, keep_events=True)
    table = result.table
    assert table is not None
    assert 2.0 * law.alpha > law.beta
    assert result.n_censored == 0
    assert np.array_equal(np.bincount(table.catalog, minlength=5000), result.events)
    assert np.array_equal(result.lower_bound, result.events)
    scored = (table.cell >= 0) & (table.magnitude_bin >= 0)
    assert np.array_equal(np.bincount(table.catalog[scored], minlength=5000), result.events_scored)
    grid = np.zeros((problem.lattice.n_cells, len(problem.magnitude_edges)))
    np.add.at(grid, (table.cell[scored], table.magnitude_bin[scored]), 1.0)
    assert result.expected_counts() == pytest.approx(grid / 5000)
    assert np.array_equal(
        np.bincount(table.catalog[table.is_background], minlength=5000), result.background_events
    )
    assert ((table.time_days > 0.0) & (table.time_days < problem.horizon_days)).all()
    assert table.magnitude.min() >= law.m0
    assert table.magnitude.max() < float(law.m_upper or 0.0)


def test_generations_and_parents_are_consistent(whole: sim.SimulationResult) -> None:
    table, parent, child = checks._pairs(whole)
    assert np.array_equal(table.generation[child], table.generation[parent] + 1)
    assert (table.time_days[child] >= table.time_days[parent]).all()
    observed = table.parent_source >= 0
    assert (table.generation[observed] == 1).all()
    orphans = (table.parent_event_id == 0) & ~observed
    assert np.array_equal(orphans, table.is_background)
    assert table.is_background.any()
    assert np.unique(table.event_id).size == len(table)


def test_the_cap_is_counted_and_leaves_other_catalogues_alone(
    active: sim.ContinuationProblem, whole: sim.SimulationResult
) -> None:
    cap = 45
    for options in ({}, {"batch_size": 13, "max_live_events": 50}):
        cut = _run(active, 2000, max_events_per_catalog=cap, keep_events=True, **options)
        assert 0 < cut.n_censored < 500
        assert np.array_equal(cut.censored, whole.events > cap)
        assert (cut.lower_bound[cut.censored] > cap).all()
        assert (cut.lower_bound <= whole.events).all()
        assert (cut.events <= cap).all()
        fine = ~cut.censored
        assert np.array_equal(cut.events[fine], whole.events[fine])
        assert cut.table is not None
        assert whole.table is not None
        kept = fine[whole.table.catalog]
        assert np.array_equal(
            cut.table.magnitude[fine[cut.table.catalog]], whole.table.magnitude[kept]
        )
        for x in range(cap + 1):
            assert cut.cdf_bounds(x) == (np.mean(whole.events <= x),) * 2
        diagnostics = cut.diagnostics()
        assert diagnostics["n_censored"] == cut.n_censored
        assert len(diagnostics["censored_lower_bounds"]) == cut.n_censored


@pytest.mark.parametrize("cap", [30, 45])
def test_what_a_censored_catalogue_keeps_does_not_depend_on_its_batch(
    active: sim.ContinuationProblem, cap: int
) -> None:
    """A catalogue past the cap used to run on until another in its batch came close to it."""
    # Much background: catalogues are then censored while events of theirs still have offspring due.
    problem = replace(active, law=replace(active.law, mu=active.law.mu * 300.0))
    whole = _run(problem, 400, max_events_per_catalog=cap, keep_events=True)
    assert whole.n_censored > 50
    assert whole.events[whole.censored].max() > 0
    for options in ({"batch_size": 50}, {"batch_size": 7}, {"batch_size": 1, "max_live_events": 9}):
        cut = _run(problem, 400, max_events_per_catalog=cap, keep_events=True, **options)
        _assert_same(whole, cut)
        assert cut.cdf_bounds(5, "lattice") == whole.cdf_bounds(5, "lattice")


def test_the_cap_bounds_a_supercritical_run_in_any_batch(active: sim.ContinuationProblem) -> None:
    """Where a cap is compulsory it has to hold for a catalogue simulated alone, too."""
    law = replace(active.law, k0=active.law.k0 * 6.0, mu=active.law.mu * 300.0)
    problem = replace(active, law=law)
    assert law.branching_in_window(problem.horizon_days) > 2.0
    limits = {"max_events_per_catalog": 40, "max_total_events": 20_000, "keep_events": True}
    together = _run(problem, 60, **limits)
    alone = _run(problem, 60, batch_size=1, **limits)
    _assert_same(together, alone)
    assert together.n_censored == 60
    assert together.events.max() <= 40
    assert (together.lower_bound > 40).all()


def test_a_censored_run_says_what_it_no_longer_knows(active: sim.ContinuationProblem) -> None:
    whole, cut = _run(active, 2000), _run(active, 2000, max_events_per_catalog=45)
    mean = cut.mean()
    assert mean.is_lower_bound
    assert mean.standard_error is None
    assert mean.value <= whole.mean().value
    assert whole.mean().standard_error is not None
    assert cut.quantile(0.5) == whole.quantile(0.5)
    assert cut.quantile(0.999).is_lower_bound
    low, high = cut.cdf_bounds(5, "lattice")
    assert low <= np.mean(whole.events_scored <= 5) <= high
    with pytest.raises(sim.CensoredCatalogError):
        cut.expected_counts()


def test_a_cap_of_zero_still_gives_the_probability_of_nothing() -> None:
    problem = checks._old_sources()
    whole, cut = _run(problem, 5000), _run(problem, 5000, max_events_per_catalog=0)
    assert np.array_equal(cut.censored, whole.events > 0)
    assert cut.cdf_bounds(0) == whole.cdf_bounds(0)
    assert cut.events.sum() == 0


def test_a_budget_raises_instead_of_returning_a_part(active: sim.ContinuationProblem) -> None:
    with pytest.raises(sim.EventBudgetError):
        _run(active, 2000, max_total_events=1000)


# --------------------------------------------------------------------------- refusals
def test_moments_that_do_not_exist_are_refused(active: sim.ContinuationProblem) -> None:
    free = replace(active.law, m_upper=None)
    infinite_mean = replace(active, law=replace(free, a=free.a + 1.0))
    with pytest.raises(sim.InfiniteMeanError):
        _run(infinite_mean, 1, acknowledge_infinite_variance=True)
    with pytest.raises(sim.InfiniteVarianceError):
        _run(replace(active, law=free), 1)
    result = _run(replace(active, law=free), 200, acknowledge_infinite_variance=True)
    assert result.mean().standard_error is None
    assert result.diagnostics()["variance_finite"] is False
    fierce = replace(active, law=replace(active.law, k0=active.law.k0 * 4.0))
    assert fierce.law.branching_in_window(7.0) > 1.0
    with pytest.raises(sim.SupercriticalWindowError):
        _run(fierce, 1)
    assert _run(fierce, 50, max_events_per_catalog=500).n_censored > 0


@pytest.mark.parametrize("age", [0.0, -1.0])
def test_a_source_at_or_after_the_issue_is_leakage(
    active: sim.ContinuationProblem, age: float
) -> None:
    ages = active.sources.age_days.copy()
    ages[3] = age
    with pytest.raises(LeakageError):
        replace(active.sources, age_days=ages)


def test_malformed_inputs_are_refused(active: sim.ContinuationProblem) -> None:
    n = len(active.sources)
    for bad in (np.full(n, -1.0), np.full(n, np.nan), np.ones(n + 1)):
        with pytest.raises(ValueError):  # noqa: PT011 - three distinct messages
            replace(active.sources, weight=bad)
    changes = ({"tau": math.inf}, {"omega": 1.0}, {"omega": -1.0}, {"m_upper": 4.0}, {"c": 0.0})
    for change in changes:
        with pytest.raises(ValueError):  # noqa: PT011
            replace(active.law, **change)
    for change in ({"seed": -1}, {"batch_size": 0}, {"max_events_per_catalog": -1}):
        with pytest.raises(ValueError):  # noqa: PT011
            _run(active, 1, **change)
    with pytest.raises(ValueError, match="smoothed"):
        _run(active, 1, background="smoothed")
    with pytest.raises(TypeError):
        sim.simulate_continuations(active, n_catalogs=1, seed=1)  # type: ignore[call-arg]
    with pytest.raises(TypeError):
        sim.EtasLaw.from_parameters({}, m_ref=4.0, delta_m=0.1)  # type: ignore[call-arg]


def test_the_fingerprint_covers_every_input(active: sim.ContinuationProblem) -> None:
    """The grid and the magnitude bins used to be left out of it."""
    smooth = sim.SmoothedBackground(np.ones(1), np.ones(1), np.ones(1), 0.1)
    grid = active.lattice
    pair = dict(zip(grid.index_of, [1, 0, *range(2, grid.n_cells)], strict=True))
    changed = {
        "law": replace(active.law, mu=active.law.mu * 2.0),
        "sources": replace(active.sources, weight=active.sources.weight * 2.0),
        "issue_time": active.issue_time + timedelta(days=1),
        "horizon_days": 8.0,
        "polygon_lat_lon": active.polygon_lat_lon.buffer(0.1),
        "area_km2": active.area_km2 * 2.0,
        "lattice": replace(grid, lon0=grid.lon0 + 0.05),
        "magnitude_edges": active.magnitude_edges[5:],
        "magnitude_width": 0.2,
        "smoothed_background": smooth,
    }
    assert set(changed) == set(sim.ContinuationProblem.__dataclass_fields__)
    prints = [
        active.fingerprint(),
        *(replace(active, **{k: v}).fingerprint() for k, v in changed.items()),
    ]
    prints += [replace(active, lattice=replace(grid, cell_size_deg=0.2)).fingerprint()]
    prints += [replace(active, lattice=replace(grid, index_of=pair)).fingerprint()]
    more = replace(grid, origins=(*grid.origins, (0.0, 0.0)))
    prints += [replace(active, lattice=more).fingerprint()]
    assert len(set(prints)) == len(prints)
    assert replace(active).fingerprint() == active.fingerprint()
    same = replace(active, horizon_days=np.float64(active.horizon_days))
    assert same.fingerprint() == active.fingerprint()


def test_the_fingerprint_keeps_columns_apart(active: sim.ContinuationProblem) -> None:
    """The same numbers in the same order, once as sources only and once partly as background."""
    x = np.array([1.0, 2.0])
    two = sim.ObservedSources(x, x, x, x, x)
    smooth = sim.SmoothedBackground(np.ones(3), np.ones(3), np.ones(3), 1.0)
    flat = np.concatenate([np.tile(x, 5), np.ones(10)])
    four = sim.ObservedSources(*flat.reshape(5, 4))
    a = replace(active, sources=two, smoothed_background=smooth)
    b = replace(active, sources=four, smoothed_background=None)
    assert a.fingerprint() != b.fingerprint()


def test_no_history_and_no_background_give_empty_catalogues(
    active: sim.ContinuationProblem,
) -> None:
    empty = sim.ObservedSources(*(np.zeros(0) for _ in range(5)))
    nothing = replace(active, sources=empty, law=replace(active.law, mu=0.0))
    result = _run(nothing, 10, keep_events=True)
    assert result.events.tolist() == [0] * 10
    assert len(result.sparse) == 0
    assert result.table is not None
    assert len(result.table) == 0
    assert result.diagnostics()["max_generation"] == 0


# --------------------------------------------------------------------------- distributions
@pytest.mark.parametrize("name", list(checks.CHECKS))
def test_small_runs_of_the_declared_checks_pass(name: str) -> None:
    scale = {"offspring": 0.01, "weighted_offspring": 0.05, "use": 1.0, "expected": 0.02}.get(
        name, 0.05
    )
    failed = [a.as_dict() for a in checks.CHECKS[name](SEED, None, scale) if not a.passed]
    assert not failed


@pytest.mark.parametrize(
    "name",
    ["M2", "M5", "M6", "M7", "M9", "M10", "M13", "M14", "M16", "M17", "M18", "M19", "M20"],
)
def test_small_runs_notice_a_wrong_simulator(name: str) -> None:
    mutant = checks.MUTANTS[name]
    scale = {"offspring": 0.03, "weighted_offspring": 0.05, "expected": 0.02}.get(
        mutant.caught_by, 0.1
    )
    found = checks.CHECKS[mutant.caught_by](checks.POWER_SEEDS[0], mutant, scale)
    assert min(a.p for a in found) < checks.P_LIMIT


def _shared_draws(result: sim.SimulationResult) -> dict[str, int]:
    """Pairs of events of one catalogue that used the same random number, by what it decided.

    Two independent uniforms agree to 1e-10 about twice in 10^10, so any pair is a shared draw.
    """
    problem, table = result.problem, result.table
    assert table is not None
    _, parent, child = checks._pairs(result)
    law, src, days = problem.law, problem.sources, problem.horizon_days
    born = np.flatnonzero(table.parent_source >= 0)
    j, t = table.parent_source[born], table.time_days[born]
    r1, az1 = checks._offsets(table, parent, child)
    r2, az2 = checks._offsets_from(
        src.latitude[j], src.longitude[j], table.latitude[born], table.longitude[born]
    )
    start = table.time_days[parent]

    def raw(delay: Any, age: Any, span: Any) -> Any:
        """The number a delay was drawn with: the simulator inverts the law before its taper."""
        phi = [-np.expm1(-law.omega * np.log1p(x / (age + law.c))) for x in (delay, span)]
        return phi[0] / phi[1]

    late = raw(table.time_days[child] - start, 0.0, days - start)
    early = raw(t, src.age_days[j], days)
    rows = np.concatenate([child, born])
    root = np.flatnonzero(table.is_background)
    everything = np.arange(len(table))
    values = {
        "azimuth": (rows, np.concatenate([az1, az2])),
        "distance": (
            rows,
            np.concatenate(
                [
                    checks._radius_uniforms(law, r1, table.magnitude[parent]),
                    checks._radius_uniforms(law, r2, src.magnitude[j]),
                ]
            ),
        ),
        "delay": (rows, np.concatenate([late, early])),
        "magnitude": (everything, checks._magnitude_uniforms(law, table.magnitude)),
        "background time": (root, table.time_days[root] / days),
        "background latitude": (root, table.latitude[root]),
        "background longitude": (root, table.longitude[root]),
    }
    shared = {}
    for name, (row, u) in values.items():
        order = np.lexsort((u, table.catalog[row]))
        same = np.diff(table.catalog[row][order]) == 0
        shared[name] = int(np.count_nonzero(same & (np.diff(u[order]) < 1e-10)))
    return shared


def test_no_two_events_of_a_catalogue_share_a_draw(monkeypatch: pytest.MonkeyPatch) -> None:
    """Parents, children, cousins and background events alike.

    The distributional checks pair siblings only. A reviewer found that they do not reliably catch
    a child reusing its parent's place, cousins sharing one, or background events sharing one.
    """
    problems = {"sequence": checks._sequence(), "background": checks._background_only()}
    for problem in problems.values():
        shared = _shared_draws(_run(problem, 300, keep_events=True))
        assert set(shared.values()) == {0}, shared

    original, place = sim._Stream.uniforms, sim._BatchRun._uniform_place

    def few_keys(index: int) -> object:
        def uniforms(self: sim._Stream, catalog: object, event: object, tag: object, k: object = 0):  # type: ignore[no-untyped-def]
            if tag == sim._TAG_ATTRIBUTE and isinstance(k, int) and k == index:
                event = np.asarray(event) & np.uint64(7)
            return original(self, catalog, event, tag, k)  # type: ignore[arg-type]

        return uniforms

    for index, name in ((sim._PLACE, "azimuth"), (sim._DELAY, "delay")):
        with monkeypatch.context() as patched:
            patched.setattr(sim._Stream, "uniforms", few_keys(index))
            found = _shared_draws(_run(problems["sequence"], 300, keep_events=True))
        assert found[name] > 100, (name, found)
    with monkeypatch.context() as patched:
        patched.setattr(
            sim._BatchRun,
            "_uniform_place",
            lambda self, ids, event, attempt: place(self, ids, np.zeros_like(event), attempt),
        )
        found = _shared_draws(_run(problems["background"], 300, keep_events=True))
    assert found["background longitude"] > 100, found


def test_the_checks_before_them_miss_a_misplaced_taper_and_shared_places() -> None:
    """Why ``taper`` and ``siblings`` exist. One seed at 2 % of full size; ADR-0083 has the rest."""
    seed = checks.POWER_SEEDS[0]
    for name, blind in (("M17", "offspring"), ("M17", "delays"), ("M18", "places")):
        found = checks.CHECKS[blind](seed, checks.MUTANTS[name], 0.02)
        assert min(a.p for a in found) >= checks.P_LIMIT, (name, blind)


def test_sibling_pairs_are_disjoint_and_of_one_family() -> None:
    family = np.array([5, 2, 5, 5, 9, 2, 5, 5])
    a, b = checks._sibling_pairs(family, np.arange(8, dtype=np.uint64)[::-1].copy())
    assert np.array_equal(family[a], family[b])
    assert sorted(family[a].tolist()) == [2, 5, 5]
    assert np.unique(np.concatenate([a, b])).size == 6


def test_the_closed_forms_describe_the_package() -> None:
    failed = [a.as_dict() for a in checks.package_oracle(1) if not a.passed]
    assert not failed


@pytest.mark.parametrize("name", ["quiet", "active", "weighted", "background", "short_taper"])
def test_the_mean_lies_between_its_bounds(name: str) -> None:
    result = _run(checks.SCENARIOS[name].problem(), 3000)
    mean, d = result.mean(), result.diagnostics()
    se = mean.standard_error
    assert se is not None
    assert d["mean_lower_bound"] - 3.9 * se <= mean.value <= d["mean_upper_bound"] + 3.9 * se


# --------------------------------------------------------------------------- pyCSEP
def test_csep_ascii_keeps_empty_catalogues_at_both_ends(tmp_path: Path) -> None:
    problem = replace(
        checks._old_sources(), issue_time=datetime(2022, 1, 1, 0, 0, 0, 1, tzinfo=UTC)
    )
    whole = _run(problem, 400, keep_events=True)
    last = int(np.flatnonzero(whole.events > 0)[-1])
    # Stop inside a run of empty catalogues, so that the file has to say so itself.
    empty = np.flatnonzero(whole.events[: last - 1] == 0)
    n = next(int(i) + 1 for i in empty[::-1] if whole.events[i - 1] == 0)
    path = tmp_path / "sim.csv"
    batches = sim.iter_batches(
        problem,
        n_catalogs=n,
        seed=SEED,
        max_events_per_catalog=None,
        keep_events=True,
        batch_size=60,
    )
    assert write_csep_ascii(batches, path) == n
    read = list(csep.load_catalog_forecast(str(path)))
    assert [c.event_count for c in read] == whole.events[:n].tolist()
    assert [c.catalog_id for c in read] == list(range(n))
    assert whole.table is not None
    mine = whole.table.take(whole.table.catalog < n)
    rows = np.concatenate([c.catalog for c in read if c.event_count])
    for name in ("longitude", "latitude", "magnitude"):
        assert np.array_equal(rows[name], getattr(mine, name)), name
    start = problem.issue_time.timestamp() * 1000.0
    assert rows["origin_time"] - start == pytest.approx(mine.time_days * 86_400e3, abs=1.0)
    assert rows["origin_time"].min() >= start


def test_the_written_file_bins_as_the_sparse_counts_do(
    active: sim.ContinuationProblem, tmp_path: Path
) -> None:
    """Magnitudes written to four decimals moved about 3 events in 10,000 up by one bin."""
    result = _run(active, 1500, keep_events=True)
    assert result.table is not None
    path = tmp_path / "sim.csv"
    write_csep_ascii([result], path)
    text = np.genfromtxt(path, delimiter=",", skip_header=1, usecols=(0, 1, 2, 5))
    text = text[np.isfinite(text[:, 0])]
    assert len(text) == len(result.table) > 30_000
    lattice, edges = active.lattice, active.magnitude_edges
    cell = lattice.cell_indices(text[:, 0], text[:, 1])
    bins = magnitude_bin_indices(text[:, 2], edges, active.magnitude_width)
    assert np.array_equal(cell, result.table.cell)
    assert np.array_equal(bins, result.table.magnitude_bin)
    grid = np.zeros((lattice.n_cells, len(edges)))
    scored = (cell >= 0) & (bins >= 0)
    np.add.at(grid, (cell[scored], bins[scored]), 1.0)
    assert np.array_equal(grid / 1500, result.expected_counts())
    # What was wrong before, on these very events.
    rounded = magnitude_bin_indices(np.round(text[:, 2], 4), edges, active.magnitude_width)
    assert (rounded > bins).any()
    assert not (rounded < bins).any()


def test_a_run_of_only_empty_catalogues_round_trips(tmp_path: Path) -> None:
    problem = checks._old_sources()
    quiet = replace(problem, law=replace(problem.law, k0=0.0, mu=0.0))
    path = tmp_path / "sim.csv"
    assert write_csep_ascii([_run(quiet, 5, keep_events=True)], path) == 5
    assert [c.event_count for c in csep.load_catalog_forecast(str(path))] == [0] * 5


def test_pycsep_bins_the_catalogues_as_the_sparse_counts_do(
    active: sim.ContinuationProblem,
) -> None:
    lattice = active.lattice
    region = CartesianGrid2D.from_origins(
        np.array(lattice.origins), dh=lattice.cell_size_deg, magnitudes=active.magnitude_edges
    )
    batches = list(
        sim.iter_batches(
            active,
            n_catalogs=300,
            seed=SEED,
            max_events_per_catalog=None,
            keep_events=True,
            batch_size=100,
        )
    )
    # Keep what pyCSEP would be scored on: events in the lattice at or above the first edge.
    trimmed = []
    for b in batches:
        assert b.table is not None
        scored = (b.table.cell >= 0) & (b.table.magnitude_bin >= 0)
        trimmed.append(replace(b, table=b.table.take(scored)))
    forecast = CatalogForecast(
        catalogs=csep_catalogs(trimmed, region=region),
        n_cat=300,
        region=region,
        start_time=active.issue_time,
        end_time=active.issue_time + timedelta(days=active.horizon_days),
    )
    rates = forecast.get_expected_rates().data
    ours = _run(active, 300).expected_counts()
    assert forecast.n_cat == 300
    assert rates.sum() == pytest.approx(ours.sum())
    assert rates == pytest.approx(ours, abs=1e-12)


def test_exports_refuse_what_would_mislead(active: sim.ContinuationProblem, tmp_path: Path) -> None:
    cut = _run(active, 200, max_events_per_catalog=30, keep_events=True)
    with pytest.raises(sim.CensoredCatalogError):
        list(csep_catalogs([cut]))
    assert len(list(csep_catalogs([cut], allow_censored=True))) == 200
    with pytest.raises(ValueError, match="keep_events"):
        list(csep_catalogs([_run(active, 5)]))
    with pytest.raises(ValueError, match="consecutive"):
        write_csep_ascii([_run(active, 5, first_catalog=3, keep_events=True)], tmp_path / "x.csv")


# --------------------------------------------------------------------------- the adapter's state
def test_a_real_issuance_state_becomes_the_same_problem(
    model: MizrahiETAS, fixture_catalog: Catalog, region: Region
) -> None:
    fit = model.fit_result
    assert fit is not None
    history = MizrahiETAS.training_slice(fixture_catalog, region, FIT_CUTOFF, fit.mc)
    state = model.issuance_state(history, FIT_CUTOFF)
    lattice = build_lattice(region)
    problem = sim.ContinuationProblem.from_issuance(
        state, region, lattice, FIT_CUTOFF, HORIZON, m_max=8.0
    )
    p = fit.parameters
    assert problem.law.m0 == pytest.approx(fit.mc - region.magnitude_bin_width / 2.0)
    assert problem.law.m_upper == pytest.approx(8.0 + region.magnitude_bin_width / 2.0)
    assert problem.law.alpha == pytest.approx(p["a"] - p["rho"] * p["gamma"])
    assert len(problem.sources) == len(state.sources)
    assert (problem.sources.weight == 1.0).all()
    src = problem.sources
    package = checks.package_expected(
        problem.law, (src.magnitude, src.age_days, src.age_days + problem.horizon_days)
    )
    assert problem.first_generation_means() == pytest.approx(package, rel=1e-7)
    result = _run(problem, 500)
    assert result.events.sum() > 0


def test_etas_i_weights_reach_the_simulator(
    committed_fit: FitResult, fixture_catalog: Catalog, region: Region
) -> None:
    issue = datetime(2019, 7, 8, tzinfo=UTC)
    training = MizrahiETAS.training_slice(fixture_catalog, region, issue, committed_fit.mc)
    fit = committed_fit.model_copy(
        update={
            "model_id": "etas-i-mizrahi",
            "fit_cutoff": issue,
            "training_catalog_hash": training.event_hash(),
            "n_events": len(training),
        }
    )
    model = MizrahiETAS(auxiliary_years=0.5, incompleteness=HELMSTETTER_2006)
    model.load_fit(fit, region)
    state = model.issuance_state(training, issue)
    problem = sim.ContinuationProblem.from_issuance(
        state, region, build_lattice(region), issue, timedelta(days=1), m_max=8.0
    )
    weights = state.sources["xi_plus_1"].to_numpy(dtype=float)
    assert (weights > 1.0).sum() > 50
    assert np.array_equal(problem.sources.weight, weights)
    plain = replace(problem, sources=replace(problem.sources, weight=np.ones(weights.size)))
    assert problem.first_generation_means() == pytest.approx(
        weights * plain.first_generation_means()
    )

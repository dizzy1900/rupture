"""The expected-count calculation against the package's own code, closed forms and its simulator.

Every problem in this file that is not the committed California fixture is **synthetic**: invented
parameters and invented sources, chosen so that a property can be checked. None of it is a fit or
a catalogue, and no number computed here is a forecast.
"""

from __future__ import annotations

import itertools
import math
import warnings
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from etas import inversion as etas_inversion
from etas import simulation as etas_sim
from scipy import integrate, interpolate, special, stats
from shapely.geometry import Point, Polygon

from rupture.adapters.forecasting import etas_expected as ee
from rupture.adapters.forecasting.etas_mizrahi import THETA_KEYS, MizrahiETAS
from rupture.adapters.forecasting.grid import (
    Lattice,
    build_lattice,
    region_polygon,
    shape_coords_lat_lon,
)
from rupture.adapters.forecasting.leakage import LeakageError
from rupture.domain import Catalog, FitResult, Region

ISSUE = datetime(2020, 1, 1, tzinfo=UTC)
M_REF, DELTA_M = 3.0, 0.1
M0 = M_REF - DELTA_M / 2.0
PUBLISHED_FITS = sorted(
    (Path(__file__).resolve().parents[3] / "reports" / "simulation-noise" / "work").glob(
        "*/etas/*/fits/*/fit_result.json"
    )
)


def synthetic_parameters(
    *, n: float, alpha: float = 0.8, beta: float = 2.3, m_max: float | None = None
) -> dict[str, float]:
    """SYNTHETIC parameters with a chosen branching ratio (set through ``log10_k0``)."""
    gamma, rho = 1.0, 0.8
    par = {
        "a": alpha + rho * gamma,
        "beta": beta,
        "gamma": gamma,
        "rho": rho,
        "log10_d": 0.5,
        "log10_c": -2.5,
        "omega": -0.05,
        "log10_tau": 3.5,
        "log10_mu": -4.4,
        "log10_k0": 0.0,
    }
    unit = ee.TriggeringLaw.from_fit(par, m_ref=M_REF, delta_m=DELTA_M, m_max=m_max)
    par["log10_k0"] = math.log10(n / unit.branching_ratio)
    return par


def rectangle(
    lon0: float, lat0: float, nx: int, ny: int, step: float = 0.1
) -> tuple[Lattice, ee.BackgroundParents, Polygon]:
    """A lattice of whole cells, its polygon as background support, and the package's polygon."""
    origins: list[tuple[float, float]] = []
    index: dict[tuple[int, int], int] = {}
    for iy in range(ny):
        for ix in range(nx):
            index[(ix, iy)] = len(origins)
            origins.append((lon0 + ix * step, lat0 + iy * step))
    lattice = Lattice(
        cell_size_deg=step, lon0=lon0, lat0=lat0, origins=tuple(origins), index_of=index
    )
    lon1, lat1 = lon0 + nx * step, lat0 + ny * step
    lon_lat = Polygon([(lon0, lat0), (lon1, lat0), (lon1, lat1), (lon0, lat1)])
    lat_lon = Polygon([[lat0, lon0], [lat1, lon0], [lat1, lon1], [lat0, lon1]])
    area = float(etas_inversion.polygon_surface(lat_lon))
    return lattice, ee.BackgroundParents(lon_lat, area), lat_lon


def source_frame(rows: list[tuple[float, float, float, float, float]]) -> pd.DataFrame:
    """SYNTHETIC sources: (latitude, longitude, magnitude, days before issue, xi + 1)."""
    arr = np.array(rows, dtype=np.float64)
    issue_naive = ISSUE.replace(tzinfo=None)
    return pd.DataFrame(
        {
            "latitude": arr[:, 0],
            "longitude": arr[:, 1],
            "magnitude": arr[:, 2],
            "time": [issue_naive - timedelta(days=float(x)) for x in arr[:, 3]],
            "xi_plus_1": arr[:, 4],
        }
    )


SIX_SOURCES = [
    (36.512, 30.487, 5.6, 0.02, 1.0),
    (36.9004, 30.8996, 4.3, 3.0, 1.0),  # at a cell corner
    (36.25, 30.31, 3.0, 0.5, 1.0),
    (36.05, 31.15, 6.1, 400.0, 1.0),
    (37.15, 30.05, 3.7, 1.0e-4, 1.8),  # nine seconds before issue, with an ETAS-I weight
    (36.60, 30.70, 4.9, 40.0, 1.0),
]


def simulate_as_the_adapter_does(
    par: dict[str, float],
    frame: pd.DataFrame,
    polygon_lat_lon: Polygon,
    lattice: Lattice,
    horizon_days: float,
    *,
    m_max: float | None,
    copies: int,
    calls: int,
    seed: int,
    issue: datetime = ISSUE,
    m0: float = M0,
    delta_m: float = DELTA_M,
    auxiliary_start: datetime | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Per-continuation triggered counts from ``simulate_catalog_continuation``.

    The call is the one in ``MizrahiETAS.forecast``, argument for argument. Each call carries
    ``copies`` independent continuations superposed (sources repeated, ``mu`` multiplied), which
    is the same law per continuation and is far cheaper than ``copies`` calls. Returns the mean
    per continuation of every call: ``[calls, n_cells]`` and the whole-plane totals ``[calls]``.
    """
    theta: dict[str, float | None] = {k: par[k] for k in THETA_KEYS}
    theta["log10_iota"] = None
    theta["log10_mu"] = par["log10_mu"] + math.log10(copies)
    start = issue.replace(tzinfo=None)
    end = start + timedelta(days=horizon_days)
    repeated = frame.loc[frame.index.repeat(copies)].reset_index(drop=True)
    grids = np.zeros((calls, lattice.n_cells))
    plane = np.zeros(calls)
    np.random.seed(seed)  # the package draws from numpy's global legacy generator
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for k in range(calls):
            cont = etas_sim.simulate_catalog_continuation(
                repeated,
                auxiliary_start=auxiliary_start or start - timedelta(days=3000),
                auxiliary_end=start,
                polygon=polygon_lat_lon,
                simulation_end=end,
                parameters=theta,
                mc=m0,
                m_max=(m_max + delta_m / 2.0) if m_max is not None else None,
                beta_main=par["beta"],
                background_probs=None,
                filter_polygon=False,
                approx_times=False,
            )
            triggered = cont["is_background"] == False  # noqa: E712 - pandas mask
            cont = cont[(cont["time"] >= start) & (cont["time"] < end) & triggered]
            cells = lattice.cell_indices(cont["longitude"].to_numpy(), cont["latitude"].to_numpy())
            np.add.at(grids[k], cells[cells >= 0], 1.0)
            plane[k] = len(cont)
    return grids / copies, plane / copies


def student(values: np.ndarray, expected: float | np.ndarray) -> np.ndarray:
    """(mean - expected) / standard error over independent simulator calls."""
    se = values.std(axis=0, ddof=1) / math.sqrt(values.shape[0])
    out: np.ndarray = (values.mean(axis=0) - expected) / se
    return out


def block_sums(values: np.ndarray, n: int = 12, block: int = 4) -> np.ndarray:
    """Sums over ``block`` x ``block`` groups of cells of the ``n`` x ``n`` test lattice."""
    k = n // block
    lead = values.shape[:-1]
    out: np.ndarray = (
        values.reshape(*lead, k, block, k, block).sum(axis=(-3, -1)).reshape(*lead, k * k)
    )
    return out


# ------------------------------------------------------------------ the package's definitions
def test_conventions_are_the_packages_own() -> None:
    par = synthetic_parameters(n=0.9)
    law = ee.TriggeringLaw.from_fit(par, m_ref=M_REF, delta_m=DELTA_M, m_max=5.9)
    assert law.m0 == pytest.approx(M_REF - DELTA_M / 2.0)
    assert law.x_max == pytest.approx(5.9 + DELTA_M / 2.0 - law.m0)

    # productivity: what the simulator draws its offspring counts from
    theta = etas_inversion.parameter_dict2array(
        {**{k: par[k] for k in THETA_KEYS}, "log10_iota": None}
    )
    magnitudes = np.array([3.0, 3.7, 5.2, 7.1])
    package = etas_inversion.expected_aftershocks(
        magnitudes, params=[theta[2:], law.m0], no_start=True, no_end=True
    )
    assert law.productivity(magnitudes - law.m0) == pytest.approx(package, rel=1e-12)

    # delay law: the simulator inverts Gamma(-omega, (t + c) / tau) = (1 - y) Gamma(-omega, c / tau)
    delays = np.array([0.0, 1e-4, 0.03, 2.0, 45.0, 4000.0])
    upper = etas_inversion.upper_gamma_ext
    survival = upper(-law.omega, (delays + law.c) / law.tau) / upper(-law.omega, law.c / law.tau)
    assert law.survival(delays) == pytest.approx(survival, rel=1e-12)

    # distances: the simulator's two haversine calls
    for lat in (0.0, 28.0, 37.5, 61.0):
        lon_km = etas_inversion.haversine(
            np.radians(lat), np.radians(lat), np.radians(0), np.radians(1), ee.EARTH_RADIUS_KM
        )
        lat_km = etas_inversion.haversine(
            np.radians(lat - 0.5), np.radians(lat + 0.5), np.radians(0), np.radians(0)
        )
        assert float(ee.km_per_degree_lon(lat)) == pytest.approx(lon_km, rel=1e-13)
        assert pytest.approx(lat_km, rel=1e-13) == ee.KM_PER_DEGREE_LAT


def test_branching_ratio_is_the_simulators_not_the_packages_formula() -> None:
    par = synthetic_parameters(n=0.9)
    theta = etas_inversion.parameter_dict2array(
        {**{k: par[k] for k in THETA_KEYS}, "log10_iota": None}
    )
    unbounded = ee.TriggeringLaw.from_fit(par, m_ref=M_REF, delta_m=DELTA_M)
    assert unbounded.branching_ratio == pytest.approx(
        etas_inversion.branching_ratio(theta, par["beta"]), rel=1e-12
    )

    bounded = ee.TriggeringLaw.from_fit(par, m_ref=M_REF, delta_m=DELTA_M, m_max=4.4)
    assert bounded.x_max is not None
    # the simulator draws magnitudes from the *normalised* truncated law (simulate_magnitudes)
    norm = 1.0 - math.exp(-par["beta"] * bounded.x_max)
    mean_kappa, _ = integrate.quad(
        lambda x: float(bounded.productivity(x)) * par["beta"] * math.exp(-par["beta"] * x) / norm,
        0.0,
        bounded.x_max,
    )
    assert bounded.branching_ratio == pytest.approx(mean_kappa, rel=1e-10)
    # ... which the package's branching_ratio(dm_max=...) leaves out
    package = etas_inversion.branching_ratio(theta, par["beta"], bounded.x_max)
    assert bounded.branching_ratio == pytest.approx(package / norm, rel=1e-12)
    assert bounded.branching_ratio > package * 1.02


@pytest.mark.parametrize("omega", [-0.05, 0.0, 0.012, 0.1, 0.6])
def test_delay_density_and_its_transform_against_quadrature(omega: float) -> None:
    par = {**synthetic_parameters(n=0.9), "omega": omega}
    law = ee.TriggeringLaw.from_fit(par, m_ref=M_REF, delta_m=DELTA_M)
    upper = etas_inversion.upper_gamma_ext
    delays = np.array([0.0, 1e-3, 1.0, 30.0, 3e3])
    package = np.array([float(upper(-omega, (t + law.c) / law.tau)) for t in delays])
    assert law.survival(delays) == pytest.approx(package / package[0], rel=1e-10)
    for lo, hi in ((0.0, 1e-3), (1e-3, 0.5), (0.5, 30.0), (30.0, 5000.0)):
        mass, _ = integrate.quad(lambda t: float(law.density(t)), lo, hi, epsabs=0, epsrel=1e-11)
        assert float(law.survival(lo) - law.survival(hi)) == pytest.approx(mass, rel=1e-8)
    for rate in (0.0, 0.3, 4.0):
        pieces = [0.0, 1e-3, 1e-2, 0.1, 1.0, 10.0, 100.0, 1e3, 1e4, 1e5]
        value = sum(
            integrate.quad(
                lambda t, rate=rate: math.exp(-rate * t) * float(law.density(t)),
                a,
                b,
                epsabs=0,
                epsrel=1e-11,
            )[0]
            for a, b in itertools.pairwise(pieces)
        )
        assert law.delay_transform(rate) == pytest.approx(value, rel=1e-7)
    tail = sum(
        integrate.quad(lambda t: (t + law.c) * float(law.density(t)), a, b, epsrel=1e-11)[0]
        for a, b in itertools.pairwise([1.0, 10.0, 100.0, 1e3, 1e4, 1e5])
    )
    assert float(law._first_moment_tail(np.array([1.0]))[0]) == pytest.approx(tail, rel=1e-7)


# ------------------------------------------------------------------ time only
def exponential_kernel(n: float, mean_delay: float) -> ee.TriggeringLaw:
    """omega = -1 turns the tapered Omori kernel into exp(-t / tau) / tau exactly."""
    par = synthetic_parameters(n=1.0)
    par.update(omega=-1.0, log10_tau=math.log10(mean_delay))
    unit = ee.TriggeringLaw.from_fit(par, m_ref=M_REF, delta_m=DELTA_M)
    par["log10_k0"] += math.log10(n / unit.branching_ratio)
    return ee.TriggeringLaw.from_fit(par, m_ref=M_REF, delta_m=DELTA_M)


@pytest.mark.parametrize(("n", "horizon"), [(0.5, 10.0), (0.97, 40.0), (2.5, 10.0), (4.0, 6.0)])
def test_mean_progeny_has_a_closed_form_for_an_exponential_kernel(n: float, horizon: float) -> None:
    mean_delay = 2.0
    law = exponential_kernel(n, mean_delay)
    assert law.branching_ratio == pytest.approx(n, rel=1e-12)
    # M(t) = 1 + n (1 - exp(-(1 - n) t / tau)) / (1 - n), super- and subcritical alike
    closed = 1.0 + n * math.expm1((n - 1.0) * horizon / mean_delay) / (n - 1.0)
    value, error = ee.mean_progeny(law, horizon)
    assert value == pytest.approx(closed, rel=1e-4)
    assert abs(value / closed - 1.0) < 3.0 * error + 1e-9  # the reported error is honest
    growth = law.growth_rate()
    if n > 1.0:
        assert growth == pytest.approx((n - 1.0) / mean_delay, rel=1e-9)
    else:
        assert growth is None


@pytest.mark.parametrize("n", [0.9, 1.6])
def test_progeny_matches_its_closed_form_laplace_transform(n: float) -> None:
    """int_0^inf exp(-s t) M(t; n) dt = 1 / (s (1 - n g_hat(s))), with the Omori kernel."""
    law = ee.TriggeringLaw.from_fit(synthetic_parameters(n=n), m_ref=M_REF, delta_m=DELTA_M)
    growth = law.growth_rate() or 0.0
    rate = 3.0 + growth
    horizon = 45.0 / (rate - growth)  # the neglected tail is below exp(-45)
    solver = ee._TimeSolver.build(law, horizon, 48)
    mesh = solver.mesh
    progeny = solver.progeny(np.array([n]))[:, 0]
    lo, hi = mesh[:-1], mesh[1:]
    decay_lo, decay_hi = np.exp(-rate * lo), np.exp(-rate * hi)
    slope = np.diff(progeny) / (hi - lo)
    transform = float(
        np.sum((progeny[:-1] * decay_lo - progeny[1:] * decay_hi) / rate)
        + np.sum(slope * (decay_lo - decay_hi) / rate**2)
    )
    closed = 1.0 / (rate * (1.0 - n * law.delay_transform(rate)))
    assert transform == pytest.approx(closed, rel=2e-5)


@pytest.mark.parametrize("n", [0.9, 1.6])
def test_source_weights_against_closed_forms(n: float) -> None:
    """The factor every later generation of the observed history carries, with and without tilt."""
    ages = np.array([1e-4, 0.02, 1.0, 40.0])
    horizon = 7.0
    # exponential kernel: int g(age + L - t) (M(t) - 1) dt = exp(-age / tau) (D(L) - n G(L)) / n
    mean_delay = 2.0
    solver = ee._TimeSolver.build(exponential_kernel(n, mean_delay), horizon, 48)
    descendants = n * math.expm1((n - 1.0) * horizon / mean_delay) / (n - 1.0)
    later = (descendants + n * math.expm1(-horizon / mean_delay)) / n
    value = solver.source_weights(ages) @ solver.descendants(np.array([n]))[:, 0]
    assert value == pytest.approx(np.exp(-ages / mean_delay) * later, rel=1e-4)
    # Omori kernel: integrated against exp(-tilt t), whose tilt is the growth rate or 0, the
    # weights hold int g(age + L - t) dt = G(age + L) - G(age)
    law = ee.TriggeringLaw.from_fit(synthetic_parameters(n=n), m_ref=M_REF, delta_m=DELTA_M)
    solver = ee._TimeSolver.build(law, horizon, 192)
    held = solver.source_weights(ages) @ np.exp(-solver.tilt * solver.mesh)
    assert held == pytest.approx(law.survival(ages) - law.survival(ages + horizon), rel=1e-4)


def test_second_generation_against_direct_quadrature() -> None:
    law = ee.TriggeringLaw.from_fit(synthetic_parameters(n=0.9), m_ref=M_REF, delta_m=DELTA_M)
    horizon = 7.0
    z = 0.004
    both = ee._TimeSolver.build(law, horizon, 48).descendants(np.array([z, -z]))[-1]
    second = float(both.sum()) / (2.0 * z * z)  # M - 1 = z G_1 + z^2 G_2 + ...
    breaks = [0.0, law.c, 10 * law.c, 0.3, 3.0, horizon - 0.3, horizon - 10 * law.c, horizon]
    direct = sum(
        integrate.quad(
            lambda u: float(law.density(u)) * float(1.0 - law.survival(horizon - u)),
            a,
            b,
            epsabs=0,
            epsrel=1e-11,
        )[0]
        for a, b in itertools.pairwise(breaks)
    )
    assert second == pytest.approx(direct, rel=2e-5)


def test_time_solution_converges_at_second_order() -> None:
    law = ee.TriggeringLaw.from_fit(synthetic_parameters(n=0.9), m_ref=M_REF, delta_m=DELTA_M)
    n = np.array([law.branching_ratio])

    def at(per_efold: int) -> float:
        return float(ee._TimeSolver.build(law, 30.0, per_efold).progeny(n)[-1, 0])

    reference = at(384)
    errors = [abs(at(k) - reference) for k in (12, 24, 48, 96)]
    ratios = [a / b for a, b in itertools.pairwise(errors)]
    assert all(r > 3.0 for r in ratios), ratios
    assert errors[1] / reference < 1e-4


def test_a_supercritical_mean_is_resolved_over_many_e_folds() -> None:
    """Omori kernel, n = 3: the mean grows by e^12 and the default mesh still holds 1e-4.

    A mesh uniform in log time alone has last steps half an e-folding time long here; the step
    cap and the tilted unknown are what keep the error from compounding (ADR-0077).
    """
    law = ee.TriggeringLaw.from_fit(synthetic_parameters(n=3.0), m_ref=M_REF, delta_m=DELTA_M)
    growth = law.growth_rate()
    assert growth is not None
    horizon = 12.0 / growth
    solver = ee._TimeSolver.build(law, horizon, 24)
    assert float(np.diff(solver.mesh).max()) * growth <= 1.0 / 24.0 + 1e-12
    assert solver.tilt == growth
    n = np.array([law.branching_ratio])
    reference = float(ee._TimeSolver.build(law, horizon, 192).progeny(n)[-1, 0])
    assert reference > 1e5
    value, error = ee.mean_progeny(law, horizon)  # 48 nodes per e-fold, checked against 24
    assert value == pytest.approx(reference, rel=1e-4)
    assert abs(value / reference - 1.0) < 3.0 * error + 1e-9
    # the tilted unknown levels off: exp(-growth t) (M - 1) changes by < 1 % over the last third
    tilted = solver.descendants(n)[:, 0]
    late = tilted[solver.mesh > 2.0 * horizon / 3.0]
    assert float(late.max() / late.min()) < 1.01


# ------------------------------------------------------------------ space, first generation
def test_first_generation_is_the_kernel_integrated_over_each_cell() -> None:
    """Brute-force 2-D quadrature of the simulator's power law, on its own flat map."""
    par = synthetic_parameters(n=0.9)
    law = ee.TriggeringLaw.from_fit(par, m_ref=M_REF, delta_m=DELTA_M)
    lattice, _, _ = rectangle(30.0, 36.0, 6, 6)
    lat, lon, magnitude, age = 36.262, 30.337, 4.4, 0.8
    horizon = 5.0
    result = ee.expected_triggered_counts(
        par,
        ee.SourceTable.from_columns([ISSUE - timedelta(days=age)], [lon], [lat], [magnitude]),
        lattice,
        ISSUE,
        timedelta(days=horizon),
        m_ref=M_REF,
        delta_m=DELTA_M,
    )
    x = magnitude - law.m0
    count = float(law.productivity(x)) * float(law.survival(age) - law.survival(age + horizon))
    width = float(law.width(x))
    kx, ky = float(ee.km_per_degree_lon(lat)), ee.KM_PER_DEGREE_LAT

    def kernel(v: float, u: float) -> float:
        return law.rho / math.pi * width**law.rho * (u * u + v * v + width) ** (-1.0 - law.rho)

    for ix, iy in ((3, 2), (2, 2), (3, 3), (0, 0), (5, 4)):
        x_lo, x_hi = ((30.0 + (ix + k) * 0.1 - lon) * kx for k in (0, 1))
        y_lo, y_hi = ((36.0 + (iy + k) * 0.1 - lat) * ky for k in (0, 1))
        x_cuts = sorted({x_lo, x_hi, 0.0} if x_lo < 0.0 < x_hi else {x_lo, x_hi})
        y_cuts = sorted({y_lo, y_hi, 0.0} if y_lo < 0.0 < y_hi else {y_lo, y_hi})
        mass = sum(
            integrate.dblquad(kernel, xa, xb, ya, yb, epsabs=0, epsrel=1e-10)[0]
            for xa, xb in itertools.pairwise(x_cuts)
            for ya, yb in itertools.pairwise(y_cuts)
        )
        got = result.first_generation[lattice.index_of[(ix, iy)]]
        assert got == pytest.approx(count * mass, rel=1e-7), (ix, iy)


def test_first_generation_columns_follow_the_student_t_marginal() -> None:
    """Analytic limit: the kernel is a bivariate t, so a full north-south strip is a t CDF."""
    par = synthetic_parameters(n=0.9)
    par.update(rho=1.4, a=0.8 + 1.4 * par["gamma"])
    law = ee.TriggeringLaw.from_fit(par, m_ref=M_REF, delta_m=DELTA_M)
    nx, ny = 5, 400  # 40 degrees of latitude: the strip's missing ends hold < 1e-7
    lattice, _, _ = rectangle(30.0, 10.0, nx, ny)
    lat, lon, magnitude, age, horizon = 30.013, 30.26, 5.0, 2.0, 10.0
    result = ee.expected_triggered_counts(
        par,
        ee.SourceTable.from_columns([ISSUE - timedelta(days=age)], [lon], [lat], [magnitude]),
        lattice,
        ISSUE,
        timedelta(days=horizon),
        m_ref=M_REF,
        delta_m=DELTA_M,
        refine=False,
    )
    x = magnitude - law.m0
    count = float(law.productivity(x)) * float(law.survival(age) - law.survival(age + horizon))
    scale = math.sqrt(float(law.width(x)) / (2.0 * law.rho))
    edges_km = (30.0 + 0.1 * np.arange(nx + 1) - lon) * float(ee.km_per_degree_lon(lat))
    strip = np.diff(stats.t.cdf(edges_km / scale, df=2.0 * law.rho))
    columns = result.first_generation.reshape(ny, nx).sum(axis=0)
    assert columns == pytest.approx(count * strip, rel=2e-6)


def test_the_cell_centre_value_is_not_the_cell_integral() -> None:
    """Why the kernel is integrated: at the source's own cell the centre value is far too large."""
    par = synthetic_parameters(n=0.9)
    law = ee.TriggeringLaw.from_fit(par, m_ref=M_REF, delta_m=DELTA_M)
    lattice, _, _ = rectangle(30.0, 36.0, 5, 5)
    lat, lon, magnitude = 36.25, 30.25, 3.5  # a cell centre
    result = ee.expected_triggered_counts(
        par,
        ee.SourceTable.from_columns([ISSUE - timedelta(days=1)], [lon], [lat], [magnitude]),
        lattice,
        ISSUE,
        timedelta(days=5),
        m_ref=M_REF,
        delta_m=DELTA_M,
        refine=False,
    )
    x = magnitude - law.m0
    count = float(law.productivity(x)) * float(law.survival(1.0) - law.survival(6.0))
    integral = result.first_generation[lattice.index_of[(2, 2)]] / count
    cell_km2 = 0.01 * float(ee.km_per_degree_lon(lat)) * ee.KM_PER_DEGREE_LAT
    centre = law.rho / math.pi / float(law.width(x)) * cell_km2
    assert 0.0 < integral < 1.0
    assert centre > 1.0  # more than the source's whole mass in one cell
    assert centre / integral > 4.0


# ------------------------------------------------------------------ space, by a second route
def published_parameters(name: str) -> tuple[dict[str, float], float]:
    """A published kernel and its reference magnitude (docs/ETAS_BASELINE.md, rounded table)."""
    keys = ("log10_mu", "log10_k0", "a", "log10_c", "omega", "log10_tau", "log10_d")
    keys += ("gamma", "rho", "beta")
    table = {
        "nepal": "-7.1428 1.5137 2.4577 -2.4902 -0.0029 3.5733 2.1779 0.7240 1.5855 2.3549",
        "turkiye": "-7.1908 0.2515 2.2663 -2.3516 -0.0687 3.7436 1.7503 0.4475 1.3948 2.0895",
        "california": "-6.4601 -2.4114 1.8227 -2.8084 -0.0481 3.7316 -0.4531 1.5036 0.6419 2.1374",
    }
    values = [float(v) for v in table[name].split()]
    return dict(zip(keys, values, strict=True)), {"nepal": 4.4, "turkiye": 4.3}.get(name, 2.7)


def gauss(edges: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Sixteen-point Gauss-Legendre nodes and weights on consecutive panels."""
    nodes, weights = np.polynomial.legendre.leggauss(16)
    width = np.diff(edges)[:, None]
    points = edges[:-1, None] + (nodes + 1.0) / 2.0 * width
    return points.ravel(), (weights / 2.0 * width).ravel()


def step_characteristic(xi: np.ndarray, width: np.ndarray | float, rho: float) -> np.ndarray:
    """Characteristic function of one displacement at spatial frequency ``xi`` (1 / km)."""
    w = np.clip(xi * np.sqrt(width), 1e-12, 650.0)
    out: np.ndarray = 2.0 / special.gamma(rho) * (w / 2.0) ** rho * special.kv(rho, w)
    return out


def split_panels(origin: float, centre: float, scale: float, n: int) -> list[np.ndarray]:
    """Panel edges (km from the source) of ``n`` cells of 0.1 degrees, graded toward the source."""
    grade = np.array([0.0, 0.02, 0.1, 0.35, 1.0])
    edges = (origin + 0.1 * np.arange(n + 1) - centre) * scale
    out: list[np.ndarray] = []
    for lo, hi in itertools.pairwise(edges):
        cuts = [lo, 0.0, hi] if lo < 0.0 < hi else [lo, hi]
        parts = [
            u + (v - u) * grade if abs(u) < abs(v) else v - (v - u) * grade[::-1]
            for u, v in itertools.pairwise(cuts)
        ]
        out.append(np.unique(np.concatenate(parts)))
    return out


@pytest.mark.parametrize("below_beta", [None, 0.02])
@pytest.mark.parametrize("name", ["nepal", "turkiye", "california"])
def test_later_generations_against_a_real_frequency_inversion(
    name: str, below_beta: float | None
) -> None:
    """Published kernels, one SYNTHETIC source: every later generation, cell by cell, no draws.

    The module inverts a Laplace transform on a complex contour. Here the characteristic function
    of the same cascade is formed at real frequencies with its own magnitude quadrature, inverted
    by a Hankel transform and integrated over each cell. The time solver (on a finer mesh), the
    source weights, the law's constants and the km per degree are the module's own, so an error in
    one of those is invisible here; each has its own test above. With ``alpha = beta - 0.02`` the
    branching ratio is kept at its published value; the magnitude integral then reaches widths that
    overflow.
    """
    par, m_ref = published_parameters(name)
    published = ee.TriggeringLaw.from_fit(par, m_ref=m_ref, delta_m=DELTA_M)
    if below_beta is not None:
        par["a"] = par["beta"] - below_beta + par["rho"] * par["gamma"]
        moved = ee.TriggeringLaw.from_fit(par, m_ref=m_ref, delta_m=DELTA_M)
        par["log10_k0"] += math.log10(published.branching_ratio / moved.branching_ratio)
    law = ee.TriggeringLaw.from_fit(par, m_ref=m_ref, delta_m=DELTA_M)
    assert law.branching_ratio == pytest.approx(published.branching_ratio)

    n, age, horizon_days = 8, 1.0, 30.0
    lat, magnitude = {"nepal": (27.73, 5.5), "turkiye": (37.73, 6.0)}.get(name, (36.2, 4.5))
    lon, lon0, lat0 = 30.0, 30.0 - 0.437, lat - 0.363
    result = ee.expected_triggered_counts(
        par,
        ee.SourceTable.from_columns([ISSUE - timedelta(days=age)], [lon], [lat], [magnitude]),
        rectangle(lon0, lat0, n, n)[0],
        ISSUE,
        timedelta(days=horizon_days),
        m_ref=m_ref,
        delta_m=DELTA_M,
    )

    scale_x, scale_y = float(ee.km_per_degree_lon(lat)), ee.KM_PER_DEGREE_LAT
    reach, unit = 1.05 * 0.1 * n * math.hypot(scale_x, scale_y), math.sqrt(law.d)
    excess = magnitude - law.m0
    source_width = float(law.width(excess))
    xi, weight = gauss(
        np.concatenate(
            [
                [0.0],
                np.geomspace(1e-9, 2.0 / reach, 50),
                np.arange(2.0 / reach, 38.0 / math.sqrt(source_width) + 6.0 / reach, 6.0 / reach)[
                    1:
                ],
            ]
        )
    )
    delta = law.beta - law.alpha
    top = min(36.0 / delta, 2.0 * math.log(650.0 / (1e-9 * unit)) / law.gamma)
    x, x_weight = gauss(np.linspace(0.0, top, int(top / 0.25) + 1))
    x_weight = x_weight * law.kappa0 * law.beta * np.exp(-delta * x)
    widths = law.d * np.exp(law.gamma * x)
    blocks = np.array_split(xi[:, None], 40)
    z = np.concatenate([step_characteristic(q, widths, law.rho) @ x_weight for q in blocks])
    # twice the module's own finest mesh, so that its time error does not cancel in the comparison
    solver = ee._TimeSolver.build(law, horizon_days, 96)
    in_time = solver.source_weights(np.array([age]))[0] @ solver.descendants(z)
    transform = float(law.productivity(excess)) * in_time
    transform = transform * step_characteristic(xi, source_width, law.rho)
    grid = np.linspace(0.0, math.log1p(reach / (0.15 * unit)), 300)
    density = np.array(
        [
            np.sum(xi * special.j0(xi * r) * transform * weight) / (2.0 * math.pi)
            for r in 0.15 * unit * np.expm1(grid)
        ]
    )
    log_density = interpolate.CubicSpline(grid, np.log(density))
    columns = [gauss(e) for e in split_panels(lon0, lon, scale_x, n)]
    rows = [gauss(e) for e in split_panels(lat0, lat, scale_y, n)]
    reference = np.array(
        [
            wy @ np.exp(log_density(np.log1p(np.hypot(px, py[:, None]) / (0.15 * unit)))) @ wx
            for py, wy in rows
            for px, wx in columns
        ]
    )
    assert np.abs(result.later_generations / reference - 1.0).max() < 1e-4


# ------------------------------------------------------------------ the whole calculation
def six_source_problem(
    par: dict[str, float], horizon_days: float, *, m_max: float | None = None, **kwargs: object
) -> tuple[ee.ExpectedCounts, Lattice, Polygon, pd.DataFrame]:
    lattice, background, polygon_lat_lon = rectangle(30.0, 36.0, 12, 12)
    frame = source_frame(SIX_SOURCES)
    result = ee.expected_triggered_counts(
        par,
        ee.SourceTable.from_frame(frame),
        lattice,
        ISSUE,
        timedelta(days=horizon_days),
        m_ref=M_REF,
        delta_m=DELTA_M,
        m_max=m_max,
        background=background,
        **kwargs,  # type: ignore[arg-type]
    )
    return result, lattice, polygon_lat_lon, frame


@pytest.fixture(scope="module")
def subcritical() -> tuple[ee.ExpectedCounts, Lattice, Polygon, pd.DataFrame, dict[str, float]]:
    par = synthetic_parameters(n=0.9)  # alpha 0.8 < beta / 2: offspring counts have a variance
    return (*six_source_problem(par, 7.0), par)


def test_result_is_deterministic_and_refinement_is_small(
    subcritical: tuple[ee.ExpectedCounts, Lattice, Polygon, pd.DataFrame, dict[str, float]],
) -> None:
    result, _, _, _, par = subcritical
    again, _, _, _ = six_source_problem(par, 7.0)
    assert np.array_equal(result.triggered, again.triggered)  # no random draws anywhere
    diag = result.diagnostics
    assert result.cell_error is not None
    assert diag.refinement_relative_total_change is not None
    assert diag.refinement_relative_total_change < 1e-4
    assert float(result.cell_error.max()) < 1e-4 * float(result.triggered.max())
    assert diag.transform_relative_defect < 1e-8
    assert diag.time_relative_error < 1e-5
    parts = result.first_generation + result.later_generations + result.background_descendants
    assert np.array_equal(result.triggered, parts)
    # the approximation that no refinement sees travels with every result
    assert diag.as_dict()["not_covered_by_rtol"] == ee.FROZEN_EAST_WEST_SCALE
    # nothing is lost or created: the lattice holds less than the whole plane does
    lattice_total = float(result.triggered.sum())
    assert lattice_total < diag.plane_total_history + diag.plane_total_background


def test_refinement_converges(
    subcritical: tuple[ee.ExpectedCounts, Lattice, Polygon, pd.DataFrame, dict[str, float]],
) -> None:
    _, _, _, _, par = subcritical
    coarse = ee.Resolution(nodes_per_efold=12, log_variance_step=0.5, talbot_nodes=14)
    levels = [coarse, coarse.refined(), coarse.refined().refined()]
    fields = [
        six_source_problem(par, 7.0, resolution=level, refine=False, rtol=None)[0].triggered
        for level in levels
    ]
    reference = six_source_problem(
        par, 7.0, resolution=levels[-1].refined(), refine=False, rtol=None
    )[0].triggered
    errors = [float(np.abs(f - reference).max()) for f in fields]
    assert errors[0] > 3.0 * errors[1] > 9.0 * errors[2], errors
    assert errors[2] < 2e-6 * float(reference.max())


def test_agrees_with_the_simulator_where_its_variance_is_finite(
    subcritical: tuple[ee.ExpectedCounts, Lattice, Polygon, pd.DataFrame, dict[str, float]],
) -> None:
    """SYNTHETIC. Judged against the Monte Carlo standard error of independent simulator calls."""
    result, lattice, polygon_lat_lon, frame, par = subcritical
    grids, plane = simulate_as_the_adapter_does(
        par, frame, polygon_lat_lon, lattice, 7.0, m_max=None, copies=1500, calls=16, seed=20261224
    )
    diag = result.diagnostics
    plane_expected = diag.plane_total_history + diag.plane_total_background
    assert abs(float(student(plane, plane_expected))) < 4.0
    assert abs(float(student(grids.sum(axis=1), float(result.triggered.sum())))) < 4.0
    per_cell = student(grids, result.triggered)
    assert float(np.abs(per_cell).max()) < 6.0
    # Student t with 15 degrees of freedom has variance 15/13; 1.8 per cell is four sd above that
    assert float(np.mean(per_cell**2)) < 1.8

    # the test has power: without the later generations of the history it fails outright
    truncated = result.first_generation + result.background_descendants
    assert float(np.mean(student(grids, truncated) ** 2)) > 20.0


def test_a_positive_omega_agrees_with_the_simulator() -> None:
    """SYNTHETIC. The package draws these delays through a numerical inverse of its own."""
    unit = {**synthetic_parameters(n=0.9), "omega": 0.1}
    law = ee.TriggeringLaw.from_fit(unit, m_ref=M_REF, delta_m=DELTA_M)
    par = {**unit, "log10_k0": unit["log10_k0"] + math.log10(0.9 / law.branching_ratio)}
    result, lattice, polygon_lat_lon, frame = six_source_problem(par, 7.0)
    grids, plane = simulate_as_the_adapter_does(
        par, frame, polygon_lat_lon, lattice, 7.0, m_max=None, copies=400, calls=12, seed=11
    )
    diag = result.diagnostics
    assert diag.branching_ratio == pytest.approx(0.9)
    plane_expected = diag.plane_total_history + diag.plane_total_background
    assert abs(float(student(plane, plane_expected))) < 4.0
    assert abs(float(student(grids.sum(axis=1), float(result.triggered.sum())))) < 4.0
    truncated = float((result.first_generation + result.background_descendants).sum())
    assert float(student(grids.sum(axis=1), truncated)) > 10.0


def test_supercritical_bounded_magnitudes_agree_with_the_simulator() -> None:
    """SYNTHETIC. n = 3 with m_max: more than one direct offspring per event inside the window.

    alpha = 1.5 > beta / 2, so without the bound the offspring count would have no variance; with
    it every moment is finite and the simulator is a fair judge. The mean of one event's
    descendants grows roughly ninefold within the day.
    """
    par = synthetic_parameters(n=3.0, alpha=1.5, m_max=5.9)
    horizon = 1.0
    result, lattice, polygon_lat_lon, frame = six_source_problem(par, horizon, m_max=5.9)
    diag = result.diagnostics
    assert diag.branching_ratio == pytest.approx(3.0, rel=1e-9)
    assert diag.horizon_branching_ratio > 1.0
    assert diag.growth_rate_per_day is not None
    assert diag.growth_rate_per_day * horizon > 0.5
    assert diag.mean_progeny > 8.0
    assert diag.productivity_tail_index is None  # bounded magnitudes: no Pareto tail
    assert diag.transform_relative_defect < 1e-7
    # the default resolution misses 1e-4 here (measured 1.4e-4), so one further refinement ran
    assert diag.resolution == ee.Resolution().refined().refined()
    assert diag.refinement_relative_total_change is not None
    assert diag.refinement_relative_total_change < 1e-4
    grids, plane = simulate_as_the_adapter_does(
        par, frame, polygon_lat_lon, lattice, horizon, m_max=5.9, copies=300, calls=12, seed=7
    )
    totals = grids.sum(axis=1)
    expected_total = float(result.triggered.sum())
    plane_expected = diag.plane_total_history + diag.plane_total_background
    assert abs(float(student(plane, plane_expected))) < 4.0
    assert abs(float(student(totals, expected_total))) < 4.0
    # Where the events fall, with the amplitude taken out. Cells of one cascade rise and fall
    # together and single cells are sparse, so per-cell t values are neither independent nor
    # Student here; nine blocks of sixteen cells, each less its expected share of that call's
    # total, have mean exactly zero under the calculation and are each close to t with 11 df.
    blocks = block_sums(grids)
    shares = block_sums(result.triggered) / expected_total
    assert float(np.abs(student(blocks - np.outer(totals, shares), 0.0)).max()) < 5.0
    # the comparison can fail: dropping generations two and later is tens of standard errors off
    truncated = float((result.first_generation + result.background_descendants).sum())
    assert abs(float(student(totals, truncated))) > 10.0


# ------------------------------------------------------------------ ETAS-I weights
def test_etas_i_weights_act_on_observed_sources_only_and_linearly(
    subcritical: tuple[ee.ExpectedCounts, Lattice, Polygon, pd.DataFrame, dict[str, float]],
) -> None:
    _, lattice, _, frame, par = subcritical
    horizon = timedelta(days=7)

    def run(table: ee.SourceTable) -> np.ndarray:
        out = ee.expected_triggered_counts(
            par, table, lattice, ISSUE, horizon, m_ref=M_REF, delta_m=DELTA_M, refine=False
        )
        return out.triggered

    weighted = run(ee.SourceTable.from_frame(frame))
    plain_frame = frame.drop(columns="xi_plus_1")
    plain = run(ee.SourceTable.from_frame(plain_frame))
    ones = run(ee.SourceTable.from_frame(frame.assign(xi_plus_1=1.0)))
    assert np.array_equal(plain, ones)  # xi = 0 everywhere is plain ETAS, bit for bit

    # the fifth source carries xi + 1 = 1.8: the difference is 0.8 of its own unit field,
    # first generation and all its descendants together
    alone = run(ee.SourceTable.from_frame(plain_frame.iloc[[4]]))
    assert weighted - plain == pytest.approx(0.8 * alone, rel=1e-9, abs=1e-15)

    # a duplicated source is a source of weight two
    doubled = pd.concat([plain_frame, plain_frame.iloc[[0]]], ignore_index=True)
    twice = frame.assign(xi_plus_1=[2.0, 1.0, 1.0, 1.0, 1.0, 1.0])
    assert run(ee.SourceTable.from_frame(doubled)) == pytest.approx(
        run(ee.SourceTable.from_frame(twice)), rel=1e-12
    )


# ------------------------------------------------------------------ magnitudes and refusals
def test_infinite_mean_is_refused_and_m_max_makes_it_finite() -> None:
    lattice, _, _ = rectangle(30.0, 36.0, 4, 4)
    table = ee.SourceTable.from_frame(source_frame(SIX_SOURCES[:2]))
    horizon = timedelta(days=2)

    def total(alpha: float, m_max: float | None) -> float:
        par = synthetic_parameters(n=0.2, alpha=1.0)
        par["a"] += alpha - 1.0  # move alpha only; k0 stays where alpha = 1 put it
        out = ee.expected_triggered_counts(
            par,
            table,
            lattice,
            ISSUE,
            horizon,
            m_ref=M_REF,
            delta_m=DELTA_M,
            m_max=m_max,
            refine=False,
        )
        return float(out.triggered.sum())

    for alpha in (2.3, 2.6):  # beta = 2.3
        with pytest.raises(ee.InfiniteMeanError, match="alpha"):
            total(alpha, None)
    # with a bound everything is finite and smooth through alpha = beta
    below, at, above = (total(alpha, 5.9) for alpha in (2.3 - 1e-6, 2.3, 2.3 + 1e-6))
    assert below < at < above
    assert above / below - 1.0 < 1e-4
    # and the mean grows with the bound, by an amount the diagnostics can state
    caps = [total(1.6, m_max) for m_max in (5.0, 6.0, 7.5, 9.0)]
    assert caps == sorted(caps)
    assert caps[-1] < total(1.6, None)


def test_share_of_branching_from_unobserved_magnitudes() -> None:
    par = synthetic_parameters(n=0.9, alpha=1.8)
    law = ee.TriggeringLaw.from_fit(par, m_ref=M_REF, delta_m=DELTA_M)
    delta = law.beta - law.alpha
    assert law.branching_share_above(7.0) == pytest.approx(math.exp(-delta * (7.0 - law.m0)))
    capped = ee.TriggeringLaw.from_fit(par, m_ref=M_REF, delta_m=DELTA_M, m_max=6.95)
    assert capped.branching_share_above(7.0) == 0.0
    assert capped.branching_ratio / law.branching_ratio == pytest.approx(
        (1.0 - law.branching_share_above(7.0)) / (1.0 - math.exp(-law.beta * (7.0 - law.m0))),
        rel=1e-12,
    )
    assert law.productivity_tail_index == pytest.approx(law.beta / law.alpha)


@pytest.mark.parametrize("alpha", [1.8, 2.3, 2.5])
@pytest.mark.parametrize("m_max", [6.95, None])
def test_share_of_branching_above_a_magnitude_against_quadrature(
    alpha: float, m_max: float | None
) -> None:
    """Productivity times magnitude density, integrated. The second is ``alpha = beta``."""
    par = synthetic_parameters(n=0.9, alpha=1.8)
    par["beta"] = 2.3
    par["a"] = alpha + par["rho"] * par["gamma"]
    if m_max is None and alpha >= par["beta"]:
        return
    law = ee.TriggeringLaw.from_fit(par, m_ref=M_REF, delta_m=DELTA_M, m_max=m_max)
    top = 80.0 if law.x_max is None else law.x_max

    def above(x: float) -> float:
        value, _ = integrate.quad(
            lambda y: math.exp((law.alpha - law.beta) * y), x, top, epsabs=0.0, limit=400
        )
        return float(value)

    for x in (0.0, 0.3, 1.0, 2.0, 2.4):
        want = above(x) / above(0.0)
        assert law.branching_share_above(law.m0 + x) == pytest.approx(want, rel=1e-8), x


def test_kernel_branches_that_were_not_derived_are_refused() -> None:
    par = synthetic_parameters(n=0.9)
    for change in ({"omega": 1.0}, {"omega": 1.4}, {"log10_tau": math.inf}):
        with pytest.raises(ee.UnsupportedKernelError):
            ee.TriggeringLaw.from_fit({**par, **change}, m_ref=M_REF, delta_m=DELTA_M)


def test_an_unknown_parameter_is_refused_and_never_becomes_zero_events() -> None:
    lattice, _, _ = rectangle(30.0, 36.0, 3, 3)
    table = ee.SourceTable.from_frame(source_frame(SIX_SOURCES[:1]))
    par = synthetic_parameters(n=0.9)
    with pytest.raises(ee.ExpectedRateError, match="finite"):
        ee.expected_triggered_counts(
            par, table, lattice, ISSUE, timedelta(days=1), m_ref=math.nan, delta_m=DELTA_M
        )
    for key in ("a", "gamma", "omega", "beta", "rho", "log10_mu", "log10_k0", "log10_c", "log10_d"):
        with pytest.raises(ee.ExpectedRateError):
            ee.TriggeringLaw.from_fit({**par, key: math.nan}, m_ref=M_REF, delta_m=DELTA_M)
    for m_max in (math.nan, math.inf, -math.inf):
        with pytest.raises(ee.ExpectedRateError):
            ee.TriggeringLaw.from_fit(par, m_ref=M_REF, delta_m=DELTA_M, m_max=m_max)


@pytest.mark.parametrize("key", ["log10_mu", "log10_k0", "log10_c", "log10_d", "log10_tau"])
@pytest.mark.parametrize("value", [-math.inf, -400.0, 400.0, math.inf])
def test_a_scale_that_leaves_the_float_range_is_refused(key: str, value: float) -> None:
    """``log10_mu = -400`` underflows to a rate of zero: the background would silently vanish."""
    par = {**synthetic_parameters(n=0.9), key: value}
    with pytest.raises(ee.ExpectedRateError, match=key.removeprefix("log10_")):
        ee.TriggeringLaw.from_fit(par, m_ref=M_REF, delta_m=DELTA_M)


@pytest.mark.parametrize("area", [math.nan, math.inf, 0.0, -1.0])
def test_a_background_area_must_be_finite_and_positive(area: float) -> None:
    with pytest.raises(ee.ExpectedRateError, match="area_km2"):
        ee.BackgroundParents(Polygon([(30, 36), (31, 36), (31, 37)]), area)


def test_an_unknown_excess_stays_unknown_in_the_mixing_transform() -> None:
    law = ee.TriggeringLaw.from_fit(synthetic_parameters(n=0.9), m_ref=M_REF, delta_m=DELTA_M)
    assert np.isnan(law.mixing_transform(1e-3, math.nan)).all()


@pytest.mark.parametrize("bad", [math.nan, math.inf])
@pytest.mark.parametrize("part", ["history", "background"])
def test_a_non_finite_result_is_never_returned(
    monkeypatch: pytest.MonkeyPatch, bad: float, part: str
) -> None:
    """One bad contour value, tolerance off: refused on the first call and from the caches."""
    lattice, background, _ = rectangle(30.0, 36.0, 3, 3)
    table = ee.SourceTable.from_frame(source_frame(SIX_SOURCES[:1]))
    if part == "background":
        table = ee.SourceTable.from_columns([], [], [], [])
    original = ee._branching_transform

    def spoiled(law: ee.TriggeringLaw, p: np.ndarray) -> np.ndarray:
        out = original(law, p)
        if out.size > 100:  # the contour, not the self-check's few points
            out.flat[out.size // 2] = bad
        return out

    def clear() -> None:
        ee._tables.cache_clear()
        ee._background_part.cache_clear()

    clear()
    monkeypatch.setattr(ee, "_branching_transform", spoiled)
    try:
        for _ in range(2):
            with (
                np.errstate(all="ignore"),
                pytest.raises(ee.NonFiniteResultError, match="nothing is returned"),
            ):
                ee.expected_triggered_counts(
                    synthetic_parameters(n=0.9),
                    table,
                    lattice,
                    ISSUE,
                    timedelta(days=1),
                    m_ref=M_REF,
                    delta_m=DELTA_M,
                    background=background if part == "background" else None,
                    rtol=None,
                )
    finally:
        clear()


def test_a_source_at_or_after_the_issue_time_is_leakage() -> None:
    lattice, _, _ = rectangle(30.0, 36.0, 3, 3)
    par = synthetic_parameters(n=0.9)
    for late in (ISSUE, ISSUE + timedelta(seconds=1)):
        table = ee.SourceTable.from_columns(
            [ISSUE - timedelta(days=1), late], [30.1, 30.2], [36.1, 36.2], [4.0, 4.0]
        )
        with pytest.raises(LeakageError):
            ee.expected_triggered_counts(
                par, table, lattice, ISSUE, timedelta(days=1), m_ref=M_REF, delta_m=DELTA_M
            )


def test_declared_ceiling_and_tolerance_are_enforced() -> None:
    lattice, _, _ = rectangle(30.0, 36.0, 3, 3)
    table = ee.SourceTable.from_frame(source_frame(SIX_SOURCES[:1]))

    def run(par: dict[str, float], days: float, **kwargs: object) -> ee.ExpectedCounts:
        return ee.expected_triggered_counts(
            par,
            table,
            lattice,
            ISSUE,
            timedelta(days=days),
            m_ref=M_REF,
            delta_m=DELTA_M,
            **kwargs,  # type: ignore[arg-type]
        )

    warm = synthetic_parameters(n=1.4, alpha=1.5, m_max=5.9)
    progeny = run(warm, 3.0, m_max=5.9, refine=False).diagnostics.mean_progeny
    assert progeny > 1.4
    with pytest.raises(ee.NotForecastableError, match="ceiling"):
        run(warm, 3.0, m_max=5.9, max_mean_progeny=0.9 * progeny)
    # the other ceiling: direct offspring of a simulated event that fall inside the horizon
    in_horizon = run(warm, 3.0, m_max=5.9, refine=False).diagnostics.horizon_branching_ratio
    assert 0.5 < in_horizon < 1.0  # n = 1.4: supercritical over all time, not over three days
    assert run(warm, 3.0, m_max=5.9, refine=False, max_horizon_branching_ratio=1.0) is not None
    with pytest.raises(ee.NotForecastableError, match="direct offspring"):
        run(warm, 3.0, m_max=5.9, max_horizon_branching_ratio=0.9 * in_horizon)
    hotter = synthetic_parameters(n=3.0, alpha=1.5, m_max=5.9)
    with pytest.raises(ee.NotForecastableError, match="direct offspring"):
        run(hotter, 1.0, m_max=5.9, max_horizon_branching_ratio=1.0)
    # an unknown ceiling is not "no ceiling": every comparison with NaN is false
    for name in ("max_mean_progeny", "max_horizon_branching_ratio"):
        for unknown in (math.nan, math.inf):
            with pytest.raises(ee.ExpectedRateError, match=name):
                run(hotter, 1.0, m_max=5.9, **{name: unknown})
    # a fit whose mean grows by more than e^30 over the horizon is refused, not computed
    hot = synthetic_parameters(n=4.0, alpha=1.5, m_max=5.9)
    with pytest.raises(ee.NotForecastableError, match="e-folds"):
        run(hot, 30.0, m_max=5.9)
    rough = ee.Resolution(nodes_per_efold=4, log_variance_step=1.0, talbot_nodes=8)
    with pytest.raises(ee.ToleranceError, match="rtol"):
        run(synthetic_parameters(n=0.9), 7.0, resolution=rough, rtol=1e-7)


def test_no_boundary_cuts_the_cascade() -> None:
    """Offspring leave the lattice and trigger back into it: a cell's value does not depend on
    which other cells exist, and a source outside every cell still feeds all of them."""
    par = synthetic_parameters(n=0.9)
    small, _, _ = rectangle(30.0, 36.0, 4, 4)
    large, _, _ = rectangle(29.5, 35.5, 16, 14)
    outside = ee.SourceTable.from_columns([ISSUE - timedelta(hours=1)], [30.7], [36.2], [6.0])

    def run(lattice: Lattice) -> ee.ExpectedCounts:
        return ee.expected_triggered_counts(
            par,
            outside,
            lattice,
            ISSUE,
            timedelta(days=7),
            m_ref=M_REF,
            delta_m=DELTA_M,
            refine=False,
        )

    on_small, on_large = run(small), run(large)
    assert float(on_small.first_generation.min()) > 0.0
    assert float(on_small.later_generations.min()) > 0.0
    for (ix, iy), cell in small.index_of.items():
        twin = large.index_of[(ix + 5, iy + 5)]
        assert on_small.triggered[cell] == pytest.approx(on_large.triggered[twin], rel=1e-12)
    # the whole-plane total is a property of the source alone
    assert on_small.diagnostics.plane_total_history == pytest.approx(
        on_large.diagnostics.plane_total_history, rel=1e-13
    )
    assert float(on_large.triggered.sum()) < on_large.diagnostics.plane_total_history


# ------------------------------------------------------------------ background parents
TRIANGLE = [(30.03, 36.02), (30.77, 36.11), (30.21, 36.74)]  # (lon, lat); every edge cuts cells


def triangle_problem(
    par: dict[str, float], polygon: Polygon, area_km2: float, **kwargs: object
) -> tuple[ee.ExpectedCounts, Lattice, pd.DataFrame]:
    """SYNTHETIC. Descendants of in-window background events only, over a polygon that is not
    made of cells. The simulator needs one source; this one is 2,500 days old and of the smallest
    magnitude, and it is in the calculation too."""
    lattice, _, _ = rectangle(30.0, 36.0, 8, 8)
    old = source_frame([(36.4, 30.4, 3.0, 2500.0, 1.0)])
    result = ee.expected_triggered_counts(
        par,
        ee.SourceTable.from_frame(old),
        lattice,
        ISSUE,
        timedelta(days=7),
        m_ref=M_REF,
        delta_m=DELTA_M,
        background=ee.BackgroundParents(polygon, area_km2),
        **kwargs,  # type: ignore[arg-type]
    )
    return result, lattice, old


def test_background_parents_fill_the_polygon_and_strips_converge() -> None:
    par = synthetic_parameters(n=0.9)
    polygon = Polygon(TRIANGLE)
    area = float(etas_inversion.polygon_surface(Polygon([(lat, lon) for lon, lat in TRIANGLE])))

    lattice, _, _ = rectangle(30.0, 36.0, 8, 8)
    # the cells a region's lattice would hold: those whose centre the polygon covers
    inside = np.array(
        [polygon.covers(Point(lon + 0.05, lat + 0.05)) for lon, lat in lattice.origins]
    )
    assert 20 < int(inside.sum()) < 40

    def field(strips: int) -> np.ndarray:
        level = ee.Resolution(strips_per_cell=strips)
        out, _, _ = triangle_problem(par, polygon, area, resolution=level, refine=False)
        return out.background_descendants

    reference = field(512)
    errors = [float(np.abs(field(k) / reference - 1.0)[inside].max()) for k in (1, 4, 16, 64)]
    # a staircase of a quarter of the step: measured 0.38, 0.034, 8e-4, 5e-5
    assert all(a > 3.0 * b for a, b in itertools.pairwise(errors)), errors
    assert errors[0] > 0.1  # one strip per cell row is plainly wrong in some cell
    assert errors[-1] < 2e-4
    # the default call refines the strips too, so its own error estimate covers them
    result, _, _ = triangle_problem(par, polygon, area)
    assert result.diagnostics.resolution.strips_per_cell >= 2 * ee.Resolution().strips_per_cell
    assert result.cell_error is not None
    behind = np.abs(result.background_descendants - reference)
    assert float(behind.max()) < 1e-4 * float(reference.max())


def test_background_descendants_agree_with_the_simulator_on_a_polygon_that_cuts_cells() -> None:
    """SYNTHETIC. Parents are uniform in degrees over the polygon, as the simulator places them."""
    par = synthetic_parameters(n=0.9)
    par["log10_mu"] = -2.6  # many parents per continuation: this test is about where they are
    polygon = Polygon(TRIANGLE)
    lat_lon = Polygon([(lat, lon) for lon, lat in TRIANGLE])
    area = float(etas_inversion.polygon_surface(lat_lon))
    result, lattice, old = triangle_problem(par, polygon, area)
    assert float(result.background_descendants.sum()) > 0.99 * float(result.triggered.sum())
    grids, plane = simulate_as_the_adapter_does(
        par, old, lat_lon, lattice, 7.0, m_max=None, copies=300, calls=16, seed=5
    )
    diag = result.diagnostics
    assert abs(float(student(plane, diag.plane_total_history + diag.plane_total_background))) < 4.0
    assert abs(float(student(grids.sum(axis=1), float(result.triggered.sum())))) < 4.0
    per_cell = student(grids, result.triggered)
    assert float(np.abs(per_cell).max()) < 6.0
    assert float(np.mean(per_cell**2)) < 1.8

    # the comparison can fail: the same number of parents spread over the polygon's bounding box
    min_lon, min_lat, max_lon, max_lat = polygon.bounds
    bounding_box = Polygon(
        [(min_lon, min_lat), (max_lon, min_lat), (max_lon, max_lat), (min_lon, max_lat)]
    )
    wrong, _, _ = triangle_problem(par, bounding_box, area, refine=False)
    assert float(np.mean(student(grids, wrong.triggered) ** 2)) > 20.0


# ------------------------------------------------------------------ a real fit and a real history
def fixture_problem(
    committed_fit: FitResult, region: Region, fixture_catalog: Catalog, horizon_days: float
) -> tuple[ee.ExpectedCounts, Lattice, pd.DataFrame, datetime, float, dict[str, float]]:
    """The committed California fixture fit at its own cutoff, through the adapter's state."""
    model = MizrahiETAS(auxiliary_years=0.5)
    model.load_fit(committed_fit, region)
    cutoff = committed_fit.fit_cutoff
    history = fixture_catalog.earthquakes().before(cutoff).at_least(committed_fit.mc)
    state = model.issuance_state(model._inside_region(history, region), cutoff)
    lattice = build_lattice(region)
    par = dict(committed_fit.parameters)
    m_ref = float(state.calc.m_ref)
    result = ee.expected_triggered_counts(
        par,
        ee.SourceTable.from_frame(state.sources),
        lattice,
        cutoff,
        timedelta(days=horizon_days),
        m_ref=m_ref,
        delta_m=region.magnitude_bin_width,
        background=ee.BackgroundParents(region_polygon(region), state.area_km2),
    )
    aux_start = state.calc.auxiliary_start
    return result, lattice, state.sources, aux_start, m_ref, par


def test_real_fixture_history_agrees_with_the_simulator(
    committed_fit: FitResult, region: Region, fixture_catalog: Catalog
) -> None:
    """The committed California fixture fit (alpha < beta / 2), issued where it was fitted.

    Sources, polygon and area come from the adapter's own issuance state, so this is the path an
    ``expected`` switch in ``MizrahiETAS.forecast`` would take. The simulated side is synthetic by
    construction; the fit and the history are real.
    """
    horizon_days = 30.0
    result, lattice, sources, aux_start, m_ref, par = fixture_problem(
        committed_fit, region, fixture_catalog, horizon_days
    )
    assert par["a"] - par["rho"] * par["gamma"] < par["beta"] / 2.0  # finite variance
    assert result.diagnostics.n_sources == len(sources)
    assert result.diagnostics.branching_ratio == pytest.approx(
        committed_fit.diagnostics["branching_ratio"], rel=1e-6
    )
    assert float(result.triggered.min()) > 0.0
    assert result.diagnostics.refinement_relative_total_change is not None
    assert result.diagnostics.refinement_relative_total_change < 1e-4

    grids, _ = simulate_as_the_adapter_does(
        par,
        sources,
        Polygon(shape_coords_lat_lon(region)),
        lattice,
        horizon_days,
        m_max=None,
        copies=400,
        calls=12,
        seed=11,
        issue=committed_fit.fit_cutoff,
        m0=m_ref - region.magnitude_bin_width / 2.0,
        delta_m=region.magnitude_bin_width,
        auxiliary_start=aux_start,
    )
    totals = grids.sum(axis=1)
    expected_total = float(result.triggered.sum())
    assert abs(float(student(totals, expected_total))) < 4.0
    # The comparison has to be able to fail: with this standard error, 4 of them are 6 % of the
    # total, and the later generations alone are 21 % of it.
    assert float(totals.std(ddof=1) / math.sqrt(len(totals))) < 0.015 * expected_total
    assert float(result.later_generations.sum()) > 0.15 * expected_total


@pytest.mark.parametrize(
    "path", PUBLISHED_FITS, ids=lambda p: f"{p.parents[2].name}-{p.parent.name}"
)
def test_the_count_in_a_region_can_have_a_variance_where_the_whole_plane_has_none(
    path: Path,
) -> None:
    """ADR-0077 amendment of 2026-12-31, for direct offspring of an event at the centre of a disc
    of the region's area. ``E[(offspring inside)^2]`` is integrated in slices of magnitude far above
    the one where the kernel outgrows the disc: the slices shrink if and only if it is finite."""
    fit = FitResult.model_validate_json(path.read_text(encoding="utf-8"))
    law = ee.TriggeringLaw.from_fit(fit.parameters, m_ref=fit.mc, delta_m=0.1)
    disc = float(fit.diagnostics["area_km2"]) / math.pi  # radius squared

    def slice_of(low: float) -> tuple[float, float]:
        x = np.linspace(low, low + 2.0, 2001)
        weight = law.beta * np.exp(-law.beta * x)
        plane = law.productivity(x)
        inside = plane * -np.expm1(-law.rho * np.log1p(disc / law.width(x)))
        return (
            float(integrate.trapezoid(weight * plane**2, x)),
            float(integrate.trapezoid(weight * inside**2, x)),
        )

    near, far = slice_of(30.0), slice_of(32.0)
    assert far[0] > near[0]  # the whole plane: no variance, for every one of these fits
    assert law.productivity_tail_index is not None
    assert law.productivity_tail_index < 2.0
    assert law.regional_tail_index is not None
    assert (far[1] < near[1]) == (law.regional_tail_index > 2.0)
    early_turkiye = fit.region_id == "turkiye-eaf" and fit.fit_cutoff.year < 2024
    assert (law.regional_tail_index > 2.0) == (not early_turkiye)


def test_the_regional_tail_index_at_its_edges() -> None:
    assert len(PUBLISHED_FITS) == 10  # an empty glob would skip the test above in silence
    par = synthetic_parameters(n=0.9, alpha=0.8)  # gamma 1.0 > alpha: every moment, in a region
    law = ee.TriggeringLaw.from_fit(par, m_ref=M_REF, delta_m=DELTA_M)
    assert law.productivity_tail_index is not None
    assert law.regional_tail_index is None
    still = replace(law, gamma=0.0, a=0.8)  # a kernel that does not widen: as on the plane
    assert still.regional_tail_index == still.productivity_tail_index
    assert replace(still, x_max=4.0).regional_tail_index is None

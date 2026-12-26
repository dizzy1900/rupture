"""Kernels against the pinned ``etas`` package and against quadrature; kernel mass in a polygon."""

from __future__ import annotations

import math
from itertools import pairwise

import numpy as np
import pytest
from etas import inversion as etas_inversion
from scipy.integrate import quad

from rupture.pipelines.recorded_event_checks import brute_force_kernel_mass, exact_radial_mass
from rupture.scoring.recorded_event import kernels
from rupture.scoring.recorded_event.geometry import (
    EARTH_RADIUS_KM,
    RegionGeometry,
    haversine_km,
    kernel_mass_in_region,
)
from rupture.scoring.recorded_event.synthetic import TRUE_PARAMETERS

DM, M_REF = 0.1, 3.0
BOX = RegionGeometry(((0.0, 1.0), (4.0, 1.0), (4.0, 5.0), (0.0, 5.0)))
WEDGE = RegionGeometry(
    ((-118.0, 33.0), (-114.5, 32.5), (-115.0, 36.0), (-117.0, 35.2), (-119.5, 36.5))
)


def _parameters(rng: np.random.Generator) -> kernels.EtasParameters:
    return kernels.EtasParameters(
        log10_mu=-6.0,
        log10_k0=rng.uniform(-3.5, -1.5),
        a=rng.uniform(1.0, 2.5),
        log10_c=rng.uniform(-3.5, -1.0),
        omega=rng.uniform(-0.5, 0.5),
        log10_tau=rng.uniform(0.5, 4.5),
        log10_d=rng.uniform(-1.5, 0.5),
        gamma=rng.uniform(0.5, 1.5),
        rho=rng.uniform(0.4, 1.4),
    )


# ----------------------------------------------------------------- the package's kernel
def test_count_times_two_densities_is_the_packages_triggering_kernel() -> None:
    rng = np.random.default_rng(1)
    for _ in range(20):
        p = _parameters(rng)
        bins = rng.integers(0, 45, 200)
        u = 10.0 ** rng.uniform(-6, 3.5, 200)
        r2 = 10.0 ** rng.uniform(-4, 5, 200)
        theta = etas_inversion.parameter_dict2array(p.as_package())
        package = etas_inversion.triggering_kernel(
            [u, r2, M_REF + DM * bins, None], [theta, M_REF - DM / 2.0]
        )
        mine = (
            kernels.kappa(p, bins, DM)
            * kernels.omori_density(p, u)
            * kernels.spatial_density(r2, kernels.spatial_scale(p, bins, DM), p.rho)
        )
        assert np.max(np.abs(mine / package - 1.0)) < 1e-12


def test_expected_offspring_is_the_packages_whole_plane_integral() -> None:
    rng = np.random.default_rng(2)
    for _ in range(20):
        p = _parameters(rng)
        bins = rng.integers(0, 45, 50)
        start = 10.0 ** rng.uniform(-3, 2, 50)
        end = start + 10.0 ** rng.uniform(-3, 3, 50)
        theta = etas_inversion.parameter_dict2array(p.as_package())
        package = etas_inversion.expected_aftershocks(
            [M_REF + DM * bins, start, end], [theta[2:], M_REF - DM / 2.0]
        )
        mine = kernels.kappa(p, bins, DM) * kernels.omori_mass(p, start, end)
        assert np.max(np.abs(mine / package - 1.0)) < 1e-9


def test_the_distance_cut_is_the_packages() -> None:
    m = np.linspace(2.5, 8.0, 23)
    package = np.asarray(etas_inversion.coppersmith(m, 4)["SSRL"]) * 100.0
    assert np.allclose(kernels.coppersmith_cut_km(m), package, rtol=1e-14, atol=0.0)


def test_parameters_round_trip_through_the_packages_dictionary() -> None:
    p = TRUE_PARAMETERS
    assert kernels.EtasParameters.from_package(p.as_package() | {"beta": 2.3}) == p
    assert p.alpha == pytest.approx(p.a - p.rho * p.gamma)
    with pytest.raises(ValueError, match="omega"):
        p.replaced(omega=1.0)


# ----------------------------------------------------------------- acceptance test 12
def _unnormalised(p: kernels.EtasParameters, lo: float, hi: float) -> float:
    """``integral_lo^hi exp(-u / tau) * (u + c)**(-1 - omega) du`` by adaptive quadrature."""
    c, tau, omega = p.c, p.tau, p.omega

    def f(u: float) -> float:
        return math.exp(-u / tau) * (u + c) ** (-1.0 - omega)

    # Break at decades of (u + c) so that no panel hides the peak at u = 0.
    cuts = [lo]
    k = math.floor(math.log10(lo + c)) + 1
    while 10.0**k - c < hi:
        if 10.0**k - c > lo:
            cuts.append(10.0**k - c)
        k += 1
    cuts.append(hi)
    return math.fsum(
        quad(f, x0, x1, epsabs=0.0, epsrel=1e-12, limit=200)[0] for x0, x1 in pairwise(cuts)
    )


def _reference_mass(p: kernels.EtasParameters, a: float, b: float, whole: float) -> float:
    return _unnormalised(p, a, b) / whole


def test_omori_mass_against_quadrature_on_ten_thousand_random_intervals() -> None:
    rng = np.random.default_rng(12)
    worst_rel = worst_abs = 0.0
    failures = 0
    for _ in range(20):
        p = _parameters(rng)
        start = np.where(rng.random(500) < 0.2, 0.0, 10.0 ** rng.uniform(-6, 3, 500))
        length = 10.0 ** rng.uniform(-9, 4, 500)
        mine = kernels.omori_mass(p, start, start + length)
        whole = _unnormalised(p, 0.0, 60.0 * p.tau)
        for a, ell, got in zip(start, length, mine, strict=True):
            ref = _reference_mass(p, float(a), float(a + ell), whole)
            err = abs(got - ref)
            rel = err / ref if ref > 0.0 else math.inf
            if not (rel <= 1e-9 or err <= 1e-14):
                failures += 1
            if err > 1e-14:
                worst_rel = max(worst_rel, rel)
            worst_abs = max(worst_abs, err)
    assert failures == 0, (worst_rel, worst_abs)


def test_omori_mass_is_additive_across_its_three_rules() -> None:
    p = TRUE_PARAMETERS
    edges = np.concatenate(([0.0], 10.0 ** np.linspace(-11, 3, 400)))
    pieces = kernels.omori_mass(p, edges[:-1], edges[1:])
    whole = kernels.omori_mass(p, 0.0, edges[-1])
    assert math.fsum(pieces.tolist()) == pytest.approx(float(whole), rel=1e-12)
    assert float(kernels.omori_cdf(p, edges[-1])) == pytest.approx(float(whole), rel=1e-12)
    with pytest.raises(ValueError, match="0 <= a <= b"):
        kernels.omori_mass(p, 2.0, 1.0)


def test_the_omori_normaliser_is_the_integral_it_claims_to_be() -> None:
    rng = np.random.default_rng(4)
    for _ in range(10):
        p = _parameters(rng)
        assert kernels.omori_normaliser(p) == pytest.approx(
            _unnormalised(p, 0.0, 60.0 * p.tau), rel=1e-10
        )


@pytest.mark.parametrize("omega", [-0.4, 0.0, 0.3])
def test_upper_gamma_branches_meet_quadrature(omega: float) -> None:
    for x in (1e-4, 0.03, 1.0, 7.0):
        ref = quad(
            lambda s: s ** (-omega - 1.0) * math.exp(-s), x, np.inf, epsabs=0.0, epsrel=1e-12
        )[0]
        assert float(kernels.upper_gamma(-omega, x)) == pytest.approx(ref, rel=1e-9)


# ----------------------------------------------------------------- space
def test_spatial_density_integrates_to_the_radial_mass_on_the_plane() -> None:
    def ring(r: float, delta: float, rho: float) -> float:
        return 2.0 * math.pi * r * float(kernels.spatial_density(r * r, delta, rho))

    for delta, rho in ((0.13, 1.0), (4.0, 0.6), (30.0, 1.7)):
        for radius in (0.5, 10.0, 400.0):
            ref = quad(
                ring,
                0.0,
                radius,
                args=(delta, rho),
                epsabs=0.0,
                epsrel=1e-12,
                points=[min(radius, math.sqrt(delta))],
            )[0]
            assert float(kernels.radial_mass(radius**2, delta, rho)) == pytest.approx(
                ref, rel=1e-10
            )


def test_the_sphere_term_of_the_radial_mass_is_the_series_of_the_exact_area_element() -> None:
    for delta, rho in ((1.0, 0.66), (0.13, 1.0), (50.0, 1.3)):
        radius = np.array([10.0, 100.0, 500.0, 1000.0])
        exact = exact_radial_mass(radius, delta, rho, EARTH_RADIUS_KM)
        series = kernels.radial_mass(radius**2, delta, rho, earth_radius_km=EARTH_RADIUS_KM)
        planar = kernels.radial_mass(radius**2, delta, rho)
        assert np.max(np.abs(series - exact)) < 2e-9
        assert np.all(planar - series > 0.0)
    # The size the specification quotes: about 9e-7 at 1,000 km, delta 1 km^2, rho 0.66.
    gap = float(kernels.radial_mass(1e6, 1.0, 0.66)) - float(
        kernels.radial_mass(1e6, 1.0, 0.66, earth_radius_km=EARTH_RADIUS_KM)
    )
    assert gap == pytest.approx(9e-7, rel=0.1)


def test_region_area_and_membership() -> None:
    expected = (
        EARTH_RADIUS_KM**2
        * math.radians(4.0)
        * (math.sin(math.radians(5.0)) - math.sin(math.radians(1.0)))
    )
    assert BOX.area_km2() == pytest.approx(expected, rel=1e-12)
    clockwise = RegionGeometry(tuple(reversed(BOX.lon_lat_vertices)))
    assert clockwise.area_km2() == pytest.approx(expected, rel=1e-12)
    planar = RegionGeometry(((0.0, 0.0), (3.0, 0.0), (3.0, 2.0), (0.0, 2.0)), earth_radius_km=None)
    assert planar.area_km2() == pytest.approx(6.0)
    assert BOX.contains([2.0, 4.5, -0.1], [3.0, 3.0, 3.0]).tolist() == [True, False, False]
    with pytest.raises(ValueError, match="at least three"):
        RegionGeometry(((0.0, 0.0), (1.0, 1.0)))


def test_haversine_is_the_packages() -> None:
    rng = np.random.default_rng(6)
    lon0, lon1 = rng.uniform(-120, -114, 50), rng.uniform(-120, -114, 50)
    lat0, lat1 = rng.uniform(32, 37, 50), rng.uniform(32, 37, 50)
    package = etas_inversion.haversine(
        np.radians(lat0), np.radians(lat1), np.radians(lon0), np.radians(lon1), 6.3781e3
    )
    assert np.allclose(haversine_km(lon0, lat0, lon1, lat1), package, rtol=1e-13, atol=0.0)


def _probe_sources(
    geometry: RegionGeometry, rng: np.random.Generator, n: int
) -> tuple[np.ndarray, np.ndarray]:
    """Points inside the region, half of them within a few kilometres of an edge."""
    v = geometry.vertices
    lon, lat = [], []
    while len(lon) < n:
        edge = int(rng.integers(v.shape[0]))
        a, b = v[edge], v[(edge + 1) % v.shape[0]]
        along = a + rng.uniform(0.05, 0.95) * (b - a)
        inward = np.array([-(b - a)[1], (b - a)[0]]) / np.hypot(*(b - a))
        depth = rng.uniform(0.005, 0.04) if len(lon) % 2 == 0 else rng.uniform(0.3, 1.2)
        x, y = along + depth * inward
        if geometry.contains([x], [y])[0]:
            lon.append(float(x))
            lat.append(float(y))
    return np.asarray(lon), np.asarray(lat)


@pytest.mark.parametrize("geometry", [BOX, WEDGE])
def test_kernel_mass_in_a_polygon_matches_brute_force_on_the_sphere(
    geometry: RegionGeometry,
) -> None:
    """Acceptance test 13 on a handful of sources; the 200-source run is in the evidence file."""
    rng = np.random.default_rng(13)
    lon, lat = _probe_sources(geometry, rng, 6)
    p = TRUE_PARAMETERS
    delta = kernels.spatial_scale(p, np.array([0, 3, 10, 20, 30, 44]), DM)
    mine = kernel_mass_in_region(lon, lat, delta, p.rho, geometry)
    for i in range(lon.size):
        brute = brute_force_kernel_mass(
            float(lon[i]), float(lat[i]), float(delta[i]), p.rho, geometry
        )
        assert abs(mine[i] - brute) <= 1e-6, (i, mine[i], brute)
    assert np.all((mine > 0.0) & (mine < 1.0))


def test_kernel_mass_of_a_source_outside_the_region_and_on_a_plane() -> None:
    p = TRUE_PARAMETERS
    outside = kernel_mass_in_region([4.2], [3.0], [5.0], p.rho, BOX)[0]
    brute = brute_force_kernel_mass(4.2, 3.0, 5.0, p.rho, BOX)
    assert 0.0 < outside < 0.5
    assert abs(outside - brute) <= 1e-6
    square = RegionGeometry(
        ((0.0, 0.0), (440.0, 0.0), (440.0, 440.0), (0.0, 440.0)), earth_radius_km=None
    )
    for x, y, delta in ((220.0, 220.0, 0.13), (1.5, 200.0, 2.0), (439.0, 439.5, 0.5)):
        mine = kernel_mass_in_region([x], [y], [delta], p.rho, square, max_edge=5.0)[0]
        assert abs(mine - brute_force_kernel_mass(x, y, delta, p.rho, square)) <= 1e-6


def test_kernel_mass_converges_and_does_not_depend_on_a_sources_neighbours() -> None:
    rng = np.random.default_rng(14)
    lon, lat = _probe_sources(BOX, rng, 120)
    p = TRUE_PARAMETERS
    bins = rng.integers(0, 45, 120)
    delta = kernels.spatial_scale(p, bins, DM)
    base = kernel_mass_in_region(lon, lat, delta, p.rho, BOX)
    fine = kernel_mass_in_region(lon, lat, delta, p.rho, BOX, nodes=24, max_edge=0.025)
    offspring = kernels.kappa(p, bins, DM)
    assert abs(np.sum(offspring * base) / np.sum(offspring * fine) - 1.0) < 1e-8
    assert np.max(np.abs(base - fine)) < 1e-8
    # One at a time, in another order, with other neighbours: the same bits.
    for i in (0, 47, 48, 95, 119):
        assert kernel_mass_in_region(lon[[i]], lat[[i]], delta[[i]], p.rho, BOX)[0] == base[i]
    shuffled = rng.permutation(120)
    again = kernel_mass_in_region(lon[shuffled], lat[shuffled], delta[shuffled], p.rho, BOX)
    assert again.tobytes() == base[shuffled].tobytes()


def test_branching_ratio_is_the_mean_offspring_count() -> None:
    p = TRUE_PARAMETERS
    pmf = np.full(10, 0.1)
    assert kernels.branching_ratio(p, pmf, DM) == pytest.approx(
        float(np.mean(kernels.kappa(p, np.arange(10), DM)))
    )

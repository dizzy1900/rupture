"""Okada (1985) against the paper's own checklist, and against limits that do not come from it."""

from __future__ import annotations

import math

import numpy as np
import pytest

from rupture.geodesy.okada import (
    RectangularFault,
    local_east_north_km,
    moment_from_magnitude,
    moment_magnitude,
    okada85_point,
    okada85_rectangle,
)

# Okada (1985) Table 2, p. 1149, transcribed from the page image of
# https://www.bosai.go.jp/e/pdf/Okada_1985_BSSA.pdf (sha256 recorded in docs/DETECTABILITY.md).
# lambda = mu. Columns are ux, uy, uz.
SLIPS = {"strike": (1.0, 0.0, 0.0), "dip": (0.0, 1.0, 0.0), "tensile": (0.0, 0.0, 1.0)}
CASE_1 = {
    "strike": (-9.447e-4, -1.023e-3, -7.420e-4),
    "dip": (-1.172e-3, -2.082e-3, -2.532e-3),
    "tensile": (-3.572e-4, 3.531e-4, -2.007e-4),
}
FINITE = {
    # (x, y, d, dip): L = 3, W = 2
    (2.0, 3.0, 4.0, 70.0): {
        "strike": (-8.689e-3, -4.298e-3, -2.747e-3),
        "dip": (-4.682e-3, -3.527e-2, -3.564e-2),
        "tensile": (-2.660e-4, 1.056e-2, 3.214e-3),
    },
    (0.0, 0.0, 4.0, 90.0): {
        "strike": (0.0, 5.253e-3, 0.0),
        "dip": (0.0, 0.0, 0.0),
        "tensile": (1.223e-2, 0.0, -1.606e-2),
    },
    (0.0, 0.0, 4.0, -90.0): {
        "strike": (0.0, -1.303e-3, 0.0),
        "dip": (0.0, 0.0, 0.0),
        "tensile": (3.507e-3, 0.0, -7.740e-3),
    },
}


def _assert_four_figures(got: np.ndarray, want: tuple[float, float, float]) -> None:
    """Equal to the last printed digit: half a unit in the fourth significant figure."""
    for g, w in zip(got, want, strict=True):
        tolerance = 1e-12 if w == 0.0 else 0.5001 * 10.0 ** (math.floor(math.log10(abs(w))) - 3)
        assert abs(g - w) <= tolerance, (g, w)


@pytest.mark.parametrize("kind", list(SLIPS))
def test_table_2_case_1_point_source(kind: str) -> None:
    got = okada85_point(np.array(2.0), np.array(3.0), 4.0, 70.0, SLIPS[kind])
    _assert_four_figures(got, CASE_1[kind])


@pytest.mark.parametrize("kind", list(SLIPS))
@pytest.mark.parametrize("geometry", list(FINITE))
def test_table_2_cases_2_to_4(geometry: tuple[float, float, float, float], kind: str) -> None:
    x, y, d, dip = geometry
    got = okada85_rectangle(np.array(x), np.array(y), d, dip, 3.0, 2.0, SLIPS[kind])
    _assert_four_figures(got, FINITE[geometry][kind])


@pytest.mark.parametrize("kind", list(SLIPS))
@pytest.mark.parametrize("dip", [12.0, 45.0, 70.0, 90.0])
def test_rectangle_is_the_integral_of_point_sources(kind: str, dip: float) -> None:
    """(25)-(30) must equal Gauss-Legendre quadrature of (8)-(12) over the patch, equation (21)."""
    length, width, depth = 3.0, 2.0, 4.0
    nodes, weights = np.polynomial.legendre.leggauss(24)
    sd, cd = math.sin(math.radians(dip)), math.cos(math.radians(dip))
    x = np.array([-4.0, 0.7, 2.0, 6.0])
    y = np.array([1.5, -2.0, 3.0, 0.4])
    total = np.zeros((4, 3))
    for a, wa in zip(nodes, weights, strict=True):
        for b, wb in zip(nodes, weights, strict=True):
            xi, eta = 0.5 * length * (a + 1.0), 0.5 * width * (b + 1.0)
            total += (wa * wb * length * width / 4.0) * okada85_point(
                x - xi, y - eta * cd, depth - eta * sd, dip, SLIPS[kind]
            )
    got = okada85_rectangle(x, y, depth, dip, length, width, SLIPS[kind])
    np.testing.assert_allclose(got, total, rtol=1e-8, atol=1e-12)


def test_far_field_tends_to_a_point_source_of_equal_potency() -> None:
    x, y = np.array([300.0, -220.0]), np.array([180.0, 400.0])
    finite = okada85_rectangle(x + 1.5, y, 5.0, 40.0, 3.0, 2.0, (1.0, 1.0, 0.0))
    sd, cd = math.sin(math.radians(40.0)), math.cos(math.radians(40.0))
    point = okada85_point(x, y - cd, 5.0 - sd, 40.0, (6.0, 6.0, 0.0))
    np.testing.assert_allclose(finite, point, rtol=2e-4)


def test_long_vertical_strike_slip_fault_matches_the_antiplane_screw_dislocation() -> None:
    """Independent of the paper: two buried screw dislocations and their images.

    Uniform slip between depths a and b on an infinitely long vertical fault gives
    ``|u| = (s / pi) |atan(y / a) - atan(y / b)|``, the hanging wall (right of strike, y < 0)
    moving along +x for left-lateral slip.
    """
    y = np.array([-30.0, -5.0, 5.0, 30.0])
    a, b, length = 10.0, 25.0, 2.0e5
    got = okada85_rectangle(np.full(4, length / 2), y, b, 90.0, length, b - a, (1.0, 0.0, 0.0))
    want = -(np.arctan(y / a) - np.arctan(y / b)) / math.pi
    np.testing.assert_allclose(got[:, 0], want, rtol=1e-6)
    assert got[0, 0] > 0.0 > got[3, 0]


def test_vertical_strike_slip_symmetry() -> None:
    """The quadrant pattern: point-antisymmetric horizontals, centre-symmetric vertical."""
    fault = RectangularFault(0, 0, 8.0, 0.0, 90.0, 0.0, 20.0, 10.0)
    e, n = np.array([7.0, 3.0]), np.array([4.0, 25.0])
    here = fault.displacement(e, n, moment_n_m=1e18)
    there = fault.displacement(-e, -n, moment_n_m=1e18)
    np.testing.assert_allclose(there[:, :2], -here[:, :2], rtol=1e-9)
    np.testing.assert_allclose(there[:, 2], here[:, 2], rtol=1e-9)


def test_reverse_and_normal_slip_have_the_right_sign_above_the_patch() -> None:
    """Strike north, dip 30 east: the hanging wall is to the east; reverse slip lifts it."""
    e, n = np.array([0.0]), np.array([0.0])
    reverse = RectangularFault(0, 0, 10.0, 0.0, 30.0, 90.0, 30.0, 15.0)
    normal = RectangularFault(0, 0, 10.0, 0.0, 30.0, -90.0, 30.0, 15.0)
    up = reverse.displacement(e, n, moment_n_m=1e18)[0]
    down = normal.displacement(e, n, moment_n_m=1e18)[0]
    assert up[2] > 0.0
    assert up[0] < 0.0  # the hanging wall overrides towards the west
    np.testing.assert_allclose(down, -up, atol=1e-15)


def test_rotating_the_whole_problem_rotates_the_answer() -> None:
    e, n = np.array([12.0, -5.0, 40.0]), np.array([3.0, 22.0, -31.0])
    base = RectangularFault(0, 0, 12.0, 0.0, 35.0, 60.0, 25.0, 12.0)
    turned = RectangularFault(0, 0, 12.0, 73.0, 35.0, 60.0, 25.0, 12.0)
    c, s = math.cos(math.radians(73.0)), math.sin(math.radians(73.0))
    u = base.displacement(e, n, moment_n_m=1e19)
    v = turned.displacement(e * c + n * s, -e * s + n * c, moment_n_m=1e19)
    np.testing.assert_allclose(v[:, 0], u[:, 0] * c + u[:, 1] * s, rtol=1e-9)
    np.testing.assert_allclose(v[:, 1], -u[:, 0] * s + u[:, 1] * c, rtol=1e-9)
    np.testing.assert_allclose(v[:, 2], u[:, 2], rtol=1e-9)


def test_moment_is_linear_and_surface_breaking_faults_are_refused() -> None:
    fault = RectangularFault(0, 0, 12.0, 20.0, 35.0, 90.0, 25.0, 12.0)
    e, n = np.array([10.0]), np.array([10.0])
    np.testing.assert_allclose(
        fault.displacement(e, n, moment_n_m=3e18), 3e18 * fault.unit_displacement(e, n)
    )
    assert fault.slip_for_moment(9e18) == pytest.approx(1.0)
    with pytest.raises(ValueError, match="breaks the surface"):
        RectangularFault(0, 0, 2.0, 0.0, 90.0, 0.0, 10.0, 10.0)
    with pytest.raises(ValueError, match="breaks the surface"):
        okada85_rectangle(np.array(0.0), np.array(1.0), 1.0, 90.0, 3.0, 2.0, (1.0, 0.0, 0.0))


def test_a_station_at_the_end_of_a_surface_trace_is_named_not_returned_as_nan() -> None:
    fault = RectangularFault(0, 0, 5.0, 0.0, 90.0, 0.0, 20.0, 10.0)
    assert fault.top_depth_km == 0.0
    with pytest.raises(ValueError, match=r"\[\[0\.0, 10\.0\]\]"):
        fault.displacement(np.array([0.0, 0.0]), np.array([10.0, 12.0]), moment_n_m=1e18)
    beside = fault.displacement(np.array([0.0]), np.array([10.001]), moment_n_m=1e18)
    assert np.all(np.isfinite(beside))


def test_magnitude_round_trip_and_projection() -> None:
    assert moment_from_magnitude(moment_magnitude(4e18)) == pytest.approx(4e18)
    e, n = local_east_north_km(
        np.array([41.0, 40.0, 40.0]), np.array([-111.0, -110.0, -111.0]), origin=(40.0, -111.0)
    )
    assert n[0] == pytest.approx(math.radians(1.0) * 6371.0)
    assert e[1] == pytest.approx(
        math.radians(1.0) * 6371.0 * math.cos(math.radians(40.0)), rel=1e-4
    )
    assert (e[2], n[2]) == (0.0, 0.0)


def test_nearly_vertical_dip_is_continuous_with_the_vertical_formula() -> None:
    """(28) divides by cos(dip) twice; without a switch to (29) it loses its digits near 90."""
    x, y = np.array([2.0, -1.0, 5.0]), np.array([3.0, -2.0, 0.5])
    vertical = okada85_rectangle(x, y, 4.0, 90.0, 3.0, 2.0, (1.0, 1.0, 0.0))
    for offset in (1e-7, 1e-5, 1e-4, 1e-3):
        near = okada85_rectangle(x, y, 4.0, 90.0 - offset, 3.0, 2.0, (1.0, 1.0, 0.0))
        np.testing.assert_allclose(near, vertical, atol=2e-6 + 0.02 * offset)

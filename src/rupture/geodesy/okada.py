"""Surface displacement from slip on a buried rectangle in an elastic half-space (Okada 1985).

Every formula here was read off the page images of Okada, Y. (1985), *Surface deformation due to
shear and tensile faults in a half-space*, BSSA 75(4), 1135-1154, at
https://www.bosai.go.jp/e/pdf/Okada_1985_BSSA.pdf (opened 2026-12-24): equations (8)-(12) for the
point source, (24)-(30) for the finite rectangle, the three singularity rules on p. 1148, and the
Table 2 checklist on p. 1149 that ``tests/unit/geodesy/test_okada.py`` reproduces.

**Okada's frame.** ``x`` along strike, ``z`` up, the medium in ``z <= 0``. The rectangle's *lower*
edge lies on ``y = 0`` at depth ``d``, runs from ``x = 0`` to ``x = L``, and the plane rises
towards ``+y``. It therefore dips towards ``-y``, which is to the *right* of strike: this is the
usual strike/dip convention, not an extra one. Slip is the motion of the hanging wall relative to
the foot wall: ``U1 > 0`` is left-lateral, ``U2 > 0`` is reverse (for ``0 < dip < 90``), ``U3 > 0``
is opening.

**Rupture's frame.** Geographic east/north/up, in metres, with strike clockwise from north, dip
to the right of strike, and rake such that 0 is left-lateral, 90 is reverse, -90 is normal and
180 is right-lateral. :class:`RectangularFault` is described by the centre of its patch and does
the conversion.

What this is not: the Earth. No layering, topography, curvature, viscosity or poroelasticity.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]

POISSON_SOLID_MU_RATIO = 0.5
"""``mu / (lambda + mu)`` for ``lambda = mu`` (Poisson's ratio 0.25), the medium of Table 2."""

DEFAULT_RIGIDITY_PA = 3.0e10
"""Used only to convert moment to slip. Real subduction interfaces are uncertain by a factor of
several at shallow depth, and the moment axis of any detectability curve scales with it."""

_COS_DIP_EPS = 5e-6
"""Below this (28) is replaced by (29). Rounding in (28) grows as eps / cos^2 while the error of
(29) grows as cos, and the two cross near eps^(1/3)."""
_SINGULAR_EPS = 1e-12


def moment_magnitude(moment_n_m: float) -> float:
    """``Mw = (2/3)(log10 M0 - 9.1)``, the form already used in ``rupture.risk.scenarios``."""
    if moment_n_m <= 0.0 or not math.isfinite(moment_n_m):
        msg = f"moment must be finite and positive, got {moment_n_m}"
        raise ValueError(msg)
    return (2.0 / 3.0) * (math.log10(moment_n_m) - 9.1)


def moment_from_magnitude(magnitude: float) -> float:
    """Inverse of :func:`moment_magnitude`, in N m."""
    return float(10.0 ** (1.5 * magnitude + 9.1))


def okada85_point(
    x: FloatArray,
    y: FloatArray,
    depth: float,
    dip_deg: float,
    potency: tuple[float, float, float],
    *,
    mu_ratio: float = POISSON_SOLID_MU_RATIO,
) -> FloatArray:
    """Equations (8)-(12): surface displacement of a point source at ``(0, 0, -depth)``.

    ``potency`` is ``(U1, U2, U3) * area``. Returns ``(..., 3)`` displacements in Okada's frame.
    """
    if depth <= 0.0:
        msg = f"a point source needs positive depth, got {depth}"
        raise ValueError(msg)
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    sd, cd = _sin_cos(dip_deg)
    d = depth
    p = y * cd + d * sd
    q = y * sd - d * cd
    r = np.sqrt(x**2 + y**2 + d**2)
    rd = r + d
    i1 = mu_ratio * y * (1.0 / (r * rd**2) - x**2 * (3.0 * r + d) / (r**3 * rd**3))
    i2 = mu_ratio * x * (1.0 / (r * rd**2) - y**2 * (3.0 * r + d) / (r**3 * rd**3))
    i3 = mu_ratio * x / r**3 - i2
    i4 = -mu_ratio * x * y * (2.0 * r + d) / (r**3 * rd**2)
    i5 = mu_ratio * (1.0 / (r * rd) - x**2 * (2.0 * r + d) / (r**3 * rd**2))
    r5 = r**5
    strike = -np.stack(
        [
            3.0 * x**2 * q / r5 + i1 * sd,
            3.0 * x * y * q / r5 + i2 * sd,
            3.0 * x * d * q / r5 + i4 * sd,
        ],
        axis=-1,
    )
    dip = -np.stack(
        [
            3.0 * x * p * q / r5 - i3 * sd * cd,
            3.0 * y * p * q / r5 - i1 * sd * cd,
            3.0 * d * p * q / r5 - i5 * sd * cd,
        ],
        axis=-1,
    )
    tensile = np.stack(
        [
            3.0 * x * q**2 / r5 - i3 * sd**2,
            3.0 * y * q**2 / r5 - i1 * sd**2,
            3.0 * d * q**2 / r5 - i5 * sd**2,
        ],
        axis=-1,
    )
    out = potency[0] * strike + potency[1] * dip + potency[2] * tensile
    return np.asarray(out / (2.0 * math.pi), dtype=np.float64)


def okada85_rectangle(  # noqa: PLR0917 - the paper's argument list
    x: FloatArray,
    y: FloatArray,
    depth: float,
    dip_deg: float,
    length: float,
    width: float,
    slip: tuple[float, float, float],
    *,
    mu_ratio: float = POISSON_SOLID_MU_RATIO,
) -> FloatArray:
    """Equations (24)-(30): surface displacement of a finite rectangle, in Okada's frame.

    ``depth`` is the depth of the *lower* edge. Lengths share one unit; the result has the unit
    of ``slip``. Returns ``(..., 3)``.
    """
    if length <= 0.0 or width <= 0.0:
        msg = f"fault length and width must be positive, got {length} x {width}"
        raise ValueError(msg)
    sd, cd = _sin_cos(dip_deg)
    if depth - width * sd < -1e-9 * max(depth, width):
        msg = (
            f"the fault breaks the surface: lower edge at {depth}, width {width}, dip {dip_deg} "
            "puts the upper edge above z = 0"
        )
        raise ValueError(msg)
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    p = y * cd + depth * sd
    q = y * sd - depth * cd
    total = np.zeros((*np.broadcast_shapes(x.shape, y.shape), 3), dtype=np.float64)
    # Chinnery's notation, equation (24): f(x,p) - f(x,p-W) - f(x-L,p) + f(x-L,p-W)
    for xi, eta, sign in (
        (x, p, 1.0),
        (x, p - width, -1.0),
        (x - length, p, -1.0),
        (x - length, p - width, 1.0),
    ):
        total += sign * _corner(xi, eta, q, sd, cd, slip, mu_ratio)
    return total / (2.0 * math.pi)


def _corner(  # noqa: PLR0917 - the paper's symbols
    xi: FloatArray,
    eta: FloatArray,
    q: FloatArray,
    sd: float,
    cd: float,
    slip: tuple[float, float, float],
    mu_ratio: float,
) -> FloatArray:
    """The bracketed terms of (25)-(27), signs included, before the factor ``1 / 2 pi``."""
    xi, eta, q = np.broadcast_arrays(xi, eta, q)
    r = np.sqrt(xi**2 + eta**2 + q**2)
    y_t = eta * cd + q * sd
    d_t = eta * sd - q * cd
    scale = np.maximum(r, 1e-300)
    # p. 1148 rule (iii): when R + eta = 0, drop terms with R + eta below and use -ln(R - eta).
    r_eta = r + eta
    singular_eta = r_eta <= _SINGULAR_EPS * scale
    safe_eta = np.where(singular_eta, 1.0, r_eta)
    inv_r_eta = np.where(singular_eta, 0.0, 1.0 / safe_eta)
    ln_r_eta = np.where(
        singular_eta, -np.log(np.where(singular_eta, r - eta, 1.0)), np.log(safe_eta)
    )
    r_xi = r + xi
    singular_xi = r_xi <= _SINGULAR_EPS * scale
    inv_r_xi = np.where(singular_xi, 0.0, 1.0 / np.where(singular_xi, 1.0, r_xi))
    # rule (i): atan(xi eta / q R) = 0 when q = 0.
    q_zero = np.abs(q) <= _SINGULAR_EPS * scale
    atan_term = np.where(q_zero, 0.0, np.arctan(xi * eta / np.where(q_zero, 1.0, q * r)))
    i1, i2, i3, i4, i5 = _i_terms(xi, eta, q, r, y_t, d_t, ln_r_eta, sd, cd, mu_ratio)
    out = np.zeros((*xi.shape, 3), dtype=np.float64)
    if slip[0] != 0.0:
        out -= slip[0] * np.stack(
            [
                xi * q / r * inv_r_eta + atan_term + i1 * sd,
                y_t * q / r * inv_r_eta + q * cd * inv_r_eta + i2 * sd,
                d_t * q / r * inv_r_eta + q * sd * inv_r_eta + i4 * sd,
            ],
            axis=-1,
        )
    if slip[1] != 0.0:
        out -= slip[1] * np.stack(
            [
                q / r - i3 * sd * cd,
                y_t * q / r * inv_r_xi + cd * atan_term - i1 * sd * cd,
                d_t * q / r * inv_r_xi + sd * atan_term - i5 * sd * cd,
            ],
            axis=-1,
        )
    if slip[2] != 0.0:
        bracket = xi * q / r * inv_r_eta - atan_term
        out += slip[2] * np.stack(
            [
                q**2 / r * inv_r_eta - i3 * sd**2,
                -d_t * q / r * inv_r_xi - sd * bracket - i1 * sd**2,
                y_t * q / r * inv_r_xi + cd * bracket - i5 * sd**2,
            ],
            axis=-1,
        )
    return out


def _i_terms(  # noqa: PLR0917 - the paper's symbols
    xi: FloatArray,
    eta: FloatArray,
    q: FloatArray,
    r: FloatArray,
    y_t: FloatArray,
    d_t: FloatArray,
    ln_r_eta: FloatArray,
    sd: float,
    cd: float,
    mu_ratio: float,
) -> tuple[FloatArray, FloatArray, FloatArray, FloatArray, FloatArray]:
    """Equations (28) and, for a vertical fault, (29)."""
    r_d = r + d_t
    if abs(cd) < _COS_DIP_EPS:
        i1 = -0.5 * mu_ratio * xi * q / r_d**2
        i3 = 0.5 * mu_ratio * (eta / r_d + y_t * q / r_d**2 - ln_r_eta)
        i4 = -mu_ratio * q / r_d
        i5 = -mu_ratio * xi * sd / r_d
    else:
        big_x = np.sqrt(xi**2 + q**2)
        # rule (ii): I5 = 0 when xi = 0.
        xi_zero = np.abs(xi) <= _SINGULAR_EPS * np.maximum(r, 1e-300)
        denominator = np.where(xi_zero, 1.0, xi * (r + big_x) * cd)
        numerator = eta * (big_x + q * cd) + big_x * (r + big_x) * sd
        i5 = np.where(xi_zero, 0.0, mu_ratio * 2.0 / cd * np.arctan(numerator / denominator))
        i4 = mu_ratio / cd * (np.log(r_d) - sd * ln_r_eta)
        i3 = mu_ratio * (y_t / (cd * r_d) - ln_r_eta) + sd / cd * i4
        i1 = -mu_ratio / cd * xi / r_d - sd / cd * i5
    i2 = -mu_ratio * ln_r_eta - i3
    return i1, i2, i3, i4, i5


def _sin_cos(dip_deg: float) -> tuple[float, float]:
    """Exact at +/-90 degrees, where the paper switches from (28) to (29)."""
    if not -90.0 <= dip_deg <= 90.0:
        msg = f"dip must lie in [-90, 90] degrees, got {dip_deg}"
        raise ValueError(msg)
    if abs(dip_deg) == 90.0:
        return math.copysign(1.0, dip_deg), 0.0
    dip = math.radians(dip_deg)
    return math.sin(dip), math.cos(dip)


@dataclass(frozen=True, slots=True)
class RectangularFault:
    """A rectangular patch located by its *centre*, with uniform slip in one rake direction.

    ``east_km`` and ``north_km`` place the centre in the caller's local frame, the same frame the
    stations are given in. ``centre_depth_km`` is positive down.
    """

    east_km: float
    north_km: float
    centre_depth_km: float
    strike_deg: float
    dip_deg: float
    rake_deg: float
    length_km: float
    width_km: float
    rigidity_pa: float = DEFAULT_RIGIDITY_PA

    def __post_init__(self) -> None:
        if not 0.0 < self.dip_deg <= 90.0:
            msg = f"dip must lie in (0, 90] degrees, got {self.dip_deg}"
            raise ValueError(msg)
        if self.length_km <= 0.0 or self.width_km <= 0.0 or self.rigidity_pa <= 0.0:
            msg = "fault length, width and rigidity must be positive"
            raise ValueError(msg)
        if self.top_depth_km < 0.0:
            msg = f"the patch breaks the surface: upper edge at depth {self.top_depth_km:.3f} km"
            raise ValueError(msg)

    @property
    def top_depth_km(self) -> float:
        top = self.centre_depth_km - 0.5 * self.width_km * _sin_cos(self.dip_deg)[0]
        return 0.0 if abs(top) < 1e-9 else top

    @property
    def area_m2(self) -> float:
        return self.length_km * self.width_km * 1e6

    def slip_for_moment(self, moment_n_m: float) -> float:
        """Uniform slip in metres carrying ``moment_n_m`` on this fixed patch."""
        return moment_n_m / (self.rigidity_pa * self.area_m2)

    def displacement(
        self, east_km: FloatArray, north_km: FloatArray, *, moment_n_m: float
    ) -> FloatArray:
        """East, north, up surface displacement in metres, shape ``(n, 3)``.

        Refuses a station at the end of a surface trace, where the half-space solution is singular.
        """
        e = np.asarray(east_km, dtype=np.float64) - self.east_km
        n = np.asarray(north_km, dtype=np.float64) - self.north_km
        phi = math.radians(self.strike_deg)
        sin_s, cos_s = math.sin(phi), math.cos(phi)
        # Okada x is along strike; Okada y is to the LEFT of strike, away from the dip direction.
        along = e * sin_s + n * cos_s
        left = -e * cos_s + n * sin_s
        sd, cd = _sin_cos(self.dip_deg)
        rake = math.radians(self.rake_deg)
        slip = self.slip_for_moment(moment_n_m)
        with np.errstate(divide="ignore", invalid="ignore"):  # refused by name just below
            u = okada85_rectangle(
                along + 0.5 * self.length_km,
                left + 0.5 * self.width_km * cd,
                self.top_depth_km + self.width_km * sd,
                self.dip_deg,
                self.length_km,
                self.width_km,
                (slip * math.cos(rake), slip * math.sin(rake), 0.0),
            )
        singular = np.flatnonzero(~np.isfinite(u).all(axis=-1))
        if singular.size:
            at = np.stack(np.broadcast_arrays(east_km, north_km), axis=-1).reshape(-1, 2)
            where = at[singular].tolist()
            msg = (
                f"no finite displacement at [east, north] km {where}: the station is at the end of "
                "the fault's surface trace, or its position is not finite. Move the patch or drop "
                "the station"
            )
            raise ValueError(msg)
        ux, uy, uz = u[..., 0], u[..., 1], u[..., 2]
        return np.stack([ux * sin_s - uy * cos_s, ux * cos_s + uy * sin_s, uz], axis=-1)

    def unit_displacement(self, east_km: FloatArray, north_km: FloatArray) -> FloatArray:
        """Displacement per N m. The problem is linear in moment on a fixed patch."""
        return self.displacement(east_km, north_km, moment_n_m=1.0)


def local_east_north_km(
    latitude_deg: FloatArray, longitude_deg: FloatArray, *, origin: tuple[float, float]
) -> tuple[FloatArray, FloatArray]:
    """Azimuthal equidistant projection on a sphere about ``origin = (lat, lon)``.

    The half-space is flat, so distances beyond a few hundred kilometres are already wrong for a
    reason no projection fixes.
    """
    radius_km = 6371.0
    lat0, lon0 = math.radians(origin[0]), math.radians(origin[1])
    lat = np.radians(np.asarray(latitude_deg, dtype=np.float64))
    dlon = np.radians(np.asarray(longitude_deg, dtype=np.float64)) - lon0
    a = np.cos(lat) * np.sin(dlon)
    b = math.cos(lat0) * np.sin(lat) - math.sin(lat0) * np.cos(lat) * np.cos(dlon)
    c = math.sin(lat0) * np.sin(lat) + math.cos(lat0) * np.cos(lat) * np.cos(dlon)
    s = np.hypot(a, b)
    angle = np.arctan2(s, c)
    factor = np.where(s < 1e-15, 1.0, angle / np.where(s < 1e-15, 1.0, s))
    return radius_km * factor * a, radius_km * factor * b

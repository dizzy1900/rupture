"""The pinned ``etas`` package's kernels, rewritten as a count times two densities.

The package writes the triggering rate of a source of magnitude ``m`` as one product
(``etas.inversion.triggering_kernel``)::

    k0 * exp(a * (m - mc)) * exp(-u / tau) / (u + c)**(1 + omega)
       / (r**2 + d * exp(gamma * (m - mc)))**(1 + rho)

with ``mc = m_ref - delta_m / 2``. The same thing, for a source in bin ``k`` (so that
``m - mc = (k + 1/2) * delta_m``), is ``kappa_k * h(u) * s_k(r)``:

* ``kappa_k = k0 * (pi / rho) * d**(-rho) * I * exp(alpha * (k + 1/2) * delta_m)``, the expected
  number of direct aftershocks over all time and the whole plane, with ``alpha = a - rho * gamma``;
* ``h(u) = exp(-u / tau) * (u + c)**(-1 - omega) / I``, a density in time, where
  ``I = exp(c / tau) * tau**(-omega) * Gamma(-omega, c / tau)``;
* ``s_k(r) = (rho / pi) * delta_k**rho * (r**2 + delta_k)**(-1 - rho)``, a density on the plane,
  with ``delta_k = d * exp(gamma * (k + 1/2) * delta_m)``.

The rewriting matters because a compensator integrates ``h`` and ``s`` separately. The product is
checked term by term against the package in the tests
(``tests/unit/recorded_event/test_kernels_and_geometry.py``).

Units are the package's: days, kilometres, rates per day per square kilometre.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy.special import exp1, gammaincc
from scipy.special import gamma as gamma_function

from rupture.domain.fixed_blocks import in_fixed_blocks

FloatArray = npt.NDArray[np.float64]

PACKAGE_KEYS: tuple[str, ...] = (
    "log10_mu",
    "log10_k0",
    "a",
    "log10_c",
    "omega",
    "log10_tau",
    "log10_d",
    "gamma",
    "rho",
)

MIDPOINT_BELOW = 1e-7
GAUSS_BELOW = 1e-2
"""Relative interval length ``x = (b - a) * (1/(a + c) + 1/tau)`` below which a rule is used.

Below ``MIDPOINT_BELOW`` the midpoint rule's relative error is under ``x**2 / 4 = 2.5e-15``; below
``GAUSS_BELOW`` the three-point Gauss-Legendre rule's is under ``2.6e-3 * x**6 = 2.6e-15`` for
``omega < 1``. Above it the closed form through the incomplete gamma function is used; a
difference of two of those loses about ``1 / x`` of its sixteen digits, which is why it is not
used for short intervals."""

EXTRAPOLATE_BELOW = 1e-4
"""For ``omega`` between zero and this, :func:`upper_gamma` extrapolates instead of dividing a
difference by ``omega`` (ADR-0098). No committed fit has an ``omega`` in there."""

_GAUSS3_X = np.array([-math.sqrt(0.6), 0.0, math.sqrt(0.6)])
_GAUSS3_W = np.array([5.0 / 9.0, 8.0 / 9.0, 5.0 / 9.0])
_UNDERFLOWS_BELOW = 1e-100
_SMALLEST_NORMAL = float(np.finfo(np.float64).tiny)


@dataclass(frozen=True, slots=True)
class EtasParameters:
    """The nine parameters of the package's inversion, in its names and units."""

    log10_mu: float
    log10_k0: float
    a: float
    log10_c: float
    omega: float
    log10_tau: float
    log10_d: float
    gamma: float
    rho: float

    def __post_init__(self) -> None:
        values = [float(getattr(self, key)) for key in PACKAGE_KEYS]
        if not all(math.isfinite(v) for v in values):
            msg = f"parameters must be finite: {dict(zip(PACKAGE_KEYS, values, strict=True))}"
            raise ValueError(msg)
        if not self.rho > 0.0:
            msg = f"rho must be positive, got {self.rho}"
            raise ValueError(msg)
        if not -1.0 < self.omega < 1.0:
            msg = f"omega must lie in (-1, 1), got {self.omega}"
            raise ValueError(msg)

    @classmethod
    def from_package(cls, theta: Mapping[str, Any]) -> EtasParameters:
        """From the package's parameter dictionary. ``log10_iota`` and ``beta`` are ignored."""
        return cls(**{key: float(theta[key]) for key in PACKAGE_KEYS})

    def as_package(self) -> dict[str, float | None]:
        """The dictionary ``etas.inversion.parameter_dict2array`` takes."""
        out: dict[str, float | None] = {key: float(getattr(self, key)) for key in PACKAGE_KEYS}
        out["log10_iota"] = None
        return out

    def replaced(self, **changes: float) -> EtasParameters:
        return replace(self, **changes)

    @property
    def mu(self) -> float:
        """Background rate of events in any bin, per day per square kilometre."""
        return float(10.0**self.log10_mu)

    @property
    def k0(self) -> float:
        return float(10.0**self.log10_k0)

    @property
    def c(self) -> float:
        return float(10.0**self.log10_c)

    @property
    def tau(self) -> float:
        return float(10.0**self.log10_tau)

    @property
    def d(self) -> float:
        return float(10.0**self.log10_d)

    @property
    def alpha(self) -> float:
        """Net productivity exponent per magnitude unit: ``a - rho * gamma``."""
        return self.a - self.rho * self.gamma


def upper_gamma(a: float, x: npt.ArrayLike) -> FloatArray:
    """The upper incomplete gamma function ``Gamma(a, x)`` for ``a > -1``, ``x > 0``.

    ``gammaincc`` for ``a > 0``, ``exp1`` at ``a = 0``, and one step of the recurrence
    ``Gamma(a, x) = (Gamma(a + 1, x) - x**a * exp(-x)) / a`` below zero. The package's
    ``upper_gamma_ext`` does the same.

    That step divides a rounding error by ``a``, so just below zero the value is extrapolated from
    ``a = 0`` and four points above it, where nothing cancels. ``Gamma(a, x)`` is entire in ``a``:
    the error is ``a**5`` times a mean of ``ln(t)**5``, under 3e-12 of the value for ``x > 1e-30``.
    """
    xs = np.asarray(x, dtype=np.float64)
    if a > 0.0:
        with np.errstate(invalid="ignore"):  # 0 * inf, replaced below
            share = gammaincc(a, xs)
            value = np.asarray(share * gamma_function(a), dtype=np.float64)
        if a < _UNDERFLOWS_BELOW:  # E1 is the same number there, and the product may be lost
            lost = (share < _SMALLEST_NORMAL) | (a < _SMALLEST_NORMAL)
            value = np.where(lost, exp1(xs), value)
        return value
    if a == 0.0:
        return np.asarray(exp1(xs), dtype=np.float64)
    if a <= -1.0:
        msg = f"upper_gamma is implemented for a > -1, got {a}"
        raise ValueError(msg)
    if a > -EXTRAPOLATE_BELOW:
        out = 5.0 * upper_gamma(0.0, xs)
        for k, factor in ((1, -10.0), (2, 10.0), (3, -5.0), (4, 1.0)):
            out = out + factor * upper_gamma(-k * a, xs)
        return np.asarray(out, dtype=np.float64)
    above = gammaincc(a + 1.0, xs) * gamma_function(a + 1.0)
    return np.asarray((above - np.power(xs, a) * np.exp(-xs)) / a, dtype=np.float64)


def omori_normaliser(p: EtasParameters) -> float:
    """``I``: the integral of ``exp(-u / tau) * (u + c)**(-1 - omega)`` over ``u > 0``."""
    c, tau = p.c, p.tau
    return float(math.exp(c / tau) * tau ** (-p.omega) * float(upper_gamma(-p.omega, c / tau)))


def omori_log_density(p: EtasParameters, u: npt.ArrayLike, log_normaliser: float) -> FloatArray:
    us = np.asarray(u, dtype=np.float64)
    return np.asarray(
        -us / p.tau - (1.0 + p.omega) * np.log(us + p.c) - log_normaliser, dtype=np.float64
    )


def omori_density(p: EtasParameters, u: npt.ArrayLike) -> FloatArray:
    """``h(u)``, the density of the delay to a direct aftershock, ``u >= 0`` days."""
    return np.asarray(
        np.exp(omori_log_density(p, u, math.log(omori_normaliser(p)))), dtype=np.float64
    )


def omori_cdf(p: EtasParameters, u: npt.ArrayLike) -> FloatArray:
    """``H(u)``: the share of direct aftershocks arriving within ``u`` days. Zero for ``u <= 0``."""
    us = np.maximum(np.asarray(u, dtype=np.float64), 0.0)
    whole = float(upper_gamma(-p.omega, p.c / p.tau))
    return np.asarray(1.0 - upper_gamma(-p.omega, (us + p.c) / p.tau) / whole, dtype=np.float64)


def omori_mass(
    p: EtasParameters, a: npt.ArrayLike, b: npt.ArrayLike, *, rule_scale: float = 1.0
) -> FloatArray:
    """``integral_a^b h(u) du`` for ``0 <= a <= b``, to about fifteen digits at any length.

    Short intervals are integrated by quadrature and long ones by the closed form; see
    :data:`MIDPOINT_BELOW` and :data:`GAUSS_BELOW` for where each applies and why.
    ``rule_scale`` multiplies both thresholds: below 1 it hands more intervals to the more
    accurate rule, which is how the refinement test tightens this quadrature.
    """
    lo, hi = np.broadcast_arrays(np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64))
    if np.any(lo < 0.0) or np.any(hi < lo):
        msg = "omori_mass needs 0 <= a <= b"
        raise ValueError(msg)
    shape = lo.shape
    lo, hi = lo.ravel(), hi.ravel()
    length = hi - lo
    relative = length * (1.0 / (lo + p.c) + 1.0 / p.tau)
    log_i = math.log(omori_normaliser(p))
    out = np.zeros(lo.size, dtype=np.float64)

    midpoint_below, gauss_below = MIDPOINT_BELOW * rule_scale, GAUSS_BELOW * rule_scale

    def density(u: FloatArray) -> FloatArray:
        return np.exp(omori_log_density(p, u, log_i))

    # How many intervals each rule gets depends on the rows, so each is evaluated in fixed blocks.
    mid = relative < midpoint_below
    out[mid] = length[mid] * in_fixed_blocks(density, lo[mid] + 0.5 * length[mid])

    gauss = (relative >= midpoint_below) & (relative < gauss_below)
    if gauss.any():
        half = 0.5 * length[gauss]
        centre = lo[gauss] + half
        # Three explicit terms, not a matrix product: a BLAS routine may add a row's terms in an
        # order that depends on where the row sits, and the leakage test compares bits.
        total = np.zeros_like(half)
        for node, weight in zip(_GAUSS3_X, _GAUSS3_W, strict=True):
            total += weight * in_fixed_blocks(density, centre + half * node)
        out[gauss] = half * total

    closed = relative >= gauss_below
    if closed.any():
        whole = float(upper_gamma(-p.omega, p.c / p.tau))

        def survival(u: FloatArray) -> FloatArray:
            return upper_gamma(-p.omega, (u + p.c) / p.tau)

        out[closed] = (
            in_fixed_blocks(survival, lo[closed]) - in_fixed_blocks(survival, hi[closed])
        ) / whole
    return out.reshape(shape)


def spatial_scale(p: EtasParameters, bin_index: npt.ArrayLike, delta_m: float) -> FloatArray:
    """``delta_k = d * exp(gamma * (k + 1/2) * delta_m)``, square kilometres."""
    k = np.asarray(bin_index, dtype=np.float64)
    return np.asarray(p.d * np.exp(p.gamma * (k + 0.5) * delta_m), dtype=np.float64)


def kappa(p: EtasParameters, bin_index: npt.ArrayLike, delta_m: float) -> FloatArray:
    """Expected direct aftershocks of a bin-``k`` source: any bin, all time, the whole plane."""
    k = np.asarray(bin_index, dtype=np.float64)
    scale = p.k0 * (math.pi / p.rho) * p.d ** (-p.rho) * omori_normaliser(p)
    return np.asarray(scale * np.exp(p.alpha * (k + 0.5) * delta_m), dtype=np.float64)


def spatial_density(r_squared: npt.ArrayLike, delta: npt.ArrayLike, rho: float) -> FloatArray:
    """``s(r) = (rho / pi) * delta**rho * (r**2 + delta)**(-1 - rho)``, per square kilometre."""
    r2 = np.asarray(r_squared, dtype=np.float64)
    dl = np.asarray(delta, dtype=np.float64)
    return np.asarray(
        (rho / math.pi) * np.power(dl, rho) * np.power(r2 + dl, -1.0 - rho), dtype=np.float64
    )


def radial_mass(
    radius_squared: npt.ArrayLike,
    delta: npt.ArrayLike,
    rho: float,
    *,
    earth_radius_km: float | None = None,
) -> FloatArray:
    """Kernel mass within distance ``R`` of the source.

    On the plane this is ``F(R) = 1 - (delta / (R**2 + delta))**rho``. On a sphere the area
    element at geodesic distance ``r`` is ``Re * sin(r / Re)`` rather than ``r``, and the first
    term of the difference is subtracted::

        (rho * delta**rho / (6 * Re**2)) * integral_0^{R**2} u * (u + delta)**(-1 - rho) du

    which has a closed form and comes to about 9e-7 at ``R = 1000 km``, ``delta = 1 km**2``,
    ``rho = 0.66``. The next term is smaller by about ``(R / Re)**2 / 20``.
    """
    r2 = np.asarray(radius_squared, dtype=np.float64)
    dl = np.asarray(delta, dtype=np.float64)
    log_ratio = np.log1p(r2 / dl)
    planar = -np.expm1(-rho * log_ratio)
    if earth_radius_km is None:
        return np.asarray(planar, dtype=np.float64)
    x = (1.0 - rho) * log_ratio
    small = np.abs(x) < 1e-8
    phi = np.where(small, 1.0 + 0.5 * x, np.expm1(x) / np.where(small, 1.0, x))
    correction = (dl / (6.0 * earth_radius_km**2)) * (rho * log_ratio * phi - planar)
    return np.asarray(planar - correction, dtype=np.float64)


def _curvature(x: FloatArray) -> FloatArray:
    """The derivative of ``expm1(x) / x``; a series near zero, where the closed form cancels."""
    small = np.abs(x) < 0.02
    safe = np.where(small, 1.0, x)
    closed = (np.exp(safe) - np.expm1(safe) / safe) / safe
    series = 1 / 2 + x * (1 / 3 + x * (1 / 8 + x * (1 / 30 + x * (1 / 144 + x / 840))))
    return np.where(small, series, closed)


def radial_mass_slopes(
    radius_squared: FloatArray,
    delta: FloatArray,
    rho: float,
    *,
    earth_radius_km: float | None = None,
) -> tuple[FloatArray, FloatArray, FloatArray]:
    """:func:`radial_mass`, bit for bit, and its derivatives in ``ln delta`` and in ``rho``."""
    log_ratio = np.log1p(radius_squared / delta)
    planar = -np.expm1(-rho * log_ratio)
    beyond = 1.0 - planar  # exp(-rho * log_ratio)
    shrink = -radius_squared / (radius_squared + delta)  # d log_ratio / d ln delta
    in_delta, in_rho = rho * beyond * shrink, log_ratio * beyond
    if earth_radius_km is None:
        return planar, in_delta, in_rho
    x = (1.0 - rho) * log_ratio
    small = np.abs(x) < 1e-8
    phi = np.where(small, 1.0 + 0.5 * x, np.expm1(x) / np.where(small, 1.0, x))
    scale = delta / (6.0 * earth_radius_km**2)
    correction = scale * (rho * log_ratio * phi - planar)
    grown = 1.0 + x * phi  # exp(x)
    in_delta = in_delta - correction - scale * rho * (grown - beyond) * shrink
    bend = log_ratio * phi - rho * log_ratio * log_ratio * _curvature(x) - in_rho
    return planar - correction, in_delta, in_rho - scale * bend


def branching_ratio(p: EtasParameters, pmf: npt.ArrayLike, delta_m: float) -> float:
    """Expected direct aftershocks per event under a magnitude law: ``sum_k p_k * kappa_k``."""
    probabilities = np.asarray(pmf, dtype=np.float64)
    return float(np.sum(probabilities * kappa(p, np.arange(probabilities.size), delta_m)))


def coppersmith_cut_km(magnitude: npt.ArrayLike, multiplier: float = 100.0) -> FloatArray:
    """The package's distance cut: subsurface rupture length for oblique faulting, times a factor.

    ``10**(0.59 * m - 2.44)`` is the regression of Wells & Coppersmith (1994) as coded in
    ``etas.inversion.coppersmith(mag, 4)["SSRL"]``. It is used here only to reproduce the
    package's pair selection in the equivalence test; the score itself has no distance cut.
    """
    m = np.asarray(magnitude, dtype=np.float64)
    return np.asarray(np.power(10.0, 0.59 * m - 2.44) * multiplier, dtype=np.float64)

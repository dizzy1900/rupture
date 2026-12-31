"""Expected counts of the ETAS continuation, calculated instead of simulated (ADR-0077).

``MizrahiETAS.forecast`` estimates the triggered part of a forecast by counting events in
stochastic continuations of the history, drawn by ``etas.simulation.simulate_catalog_continuation``.
This module computes the *mean* of exactly that procedure — every generation of triggering, on the
whole plane, binned on the lattice — with no random draws. It reproduces the simulator's law as the
adapter calls it, read from the pinned package's source, not a textbook ETAS:

* one reference magnitude ``m0 = m_ref - delta_m / 2`` serves productivity, kernel width and the
  magnitude law (the adapter passes ``mc = m0`` and leaves the simulator's own ``delta_m`` at 0);
* the time kernel is the tapered Omori law ``exp(-t / tau) * (t + c) ** (-1 - omega)``;
* an offspring is displaced by ``r`` km at a uniform angle, ``r**2 = d_m * ((1 - y) ** (-1 / rho)
  - 1)`` with ``d_m = d * exp(gamma * (m - m0))``, and converted to degrees on a flat map whose
  east-west scale is taken at the **parent's** latitude;
* offspring are never cut by the polygon, so events leave the region and trigger back into it;
* in-window background events are placed uniformly in degrees over the polygon; the adapter
  discards them and keeps their descendants (the polygon is cut into thin east-west strips, each
  an exact interval, so a parent is uniform over the polygon itself and not over lattice cells).
  :class:`SmoothedParents` places them by the smoothed law instead, which is **not** what the
  adapter's simulator does but is what the batched one does with ``background="smoothed"``
  (ADR-0087);
* observed sources carry the ETAS-I factor ``xi + 1`` on their own productivity; every simulated
  event carries 1;
* the simulator also discards any delay longer than ``simulation_end - auxiliary_start``. No
  source the adapter passes predates ``auxiliary_start`` (the package filters its catalogue on
  it), so that cut never binds and is not modelled here; a caller handing in older sources gets
  the mean without it.

The calculation (derivation, error measurements and what is approximate:
``docs/adr/0077-etas-expected-counts.md``):

1. **Time.** ``M(t; z) = 1 + z * int_0^t g(u) M(t - u; z) du`` is solved once on a graded mesh for
   every ``z`` needed. ``M`` is entire in ``z``, so a supercritical fit has a finite mean over a
   finite horizon and needs no special case, only a mesh that resolves its growth.
2. **Space.** The power-law kernel is exactly a Gaussian scale mixture (inverse-gamma variance), so
   a chain of steps is again a scale mixture and the sum over generations is a product of Laplace
   transforms in the variance. The transform is inverted on a Talbot contour.
3. **Cells.** A Gaussian integrates over a cell as a product of two normal-CDF differences. The
   kernel is integrated over each cell, never evaluated at its centre, and no cell area enters.

Nothing here is an alert system, and nothing here is a forecast by itself: the function returns
the triggered component only, and the adapter adds the analytic background and the magnitude law.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Any

import numpy as np
import numpy.typing as npt
import pandas as pd
import shapely
from scipy.optimize import brentq
from scipy.signal import fftconvolve
from scipy.special import exp1, gamma, gammaincc, gammaln, kve, ndtr
from shapely.geometry import Polygon

from rupture.adapters.forecasting.grid import Lattice
from rupture.adapters.forecasting.leakage import LeakageError
from rupture.domain.magnitude_law import MagnitudeLaw

FloatArray = npt.NDArray[np.float64]
ComplexArray = npt.NDArray[np.complex128]

EARTH_RADIUS_KM = 6.3781e3  # the default of etas.simulation.generate_aftershocks
# km per degree of latitude as the simulator computes it: haversine(lat - 0.5, lat + 0.5).
KM_PER_DEGREE_LAT = 2.0 * EARTH_RADIUS_KM * math.asin(math.sin(math.radians(0.5)))

_GAUSS_NODES, _GAUSS_WEIGHTS = np.polynomial.legendre.leggauss(6)
_UNIT_NODES: FloatArray = (_GAUSS_NODES + 1.0) / 2.0
_UNIT_WEIGHTS: FloatArray = _GAUSS_WEIGHTS / 2.0
# An interval of the time mesh is "smooth" for the kernel when it is shorter than this multiple
# of its distance to the kernel's singularity at t = -c; six Gauss points are then exact to about
# 1e-12 and the incomplete-gamma closed form, which cancels badly there, is not used.
_SMOOTH_RATIO = 0.5
# Gauss-Legendre in magnitude for Z(p): 24 nodes on panels of 0.5, narrowed for a steep gamma.
# Against 48 nodes on 0.125 this moved Z by at most 2e-10 on the whole contour (gamma = 1.5).
_MAGNITUDE_PANEL = 0.5
_MAGNITUDE_NODES = 24
_MAGNITUDE_PANEL_GAMMA = 0.75  # panel <= this / gamma
_MAGNITUDE_TAIL_EXPONENT = 34.5  # exp(-34.5) = 1e-15 of the branching ratio is dropped
# Under a tapered magnitude law the panels are half as wide, because the taper changes fastest at
# its corner, and stop where it is below exp(-10 ** (1.5 * 1.3)) = 2e-39 of the untapered law.
_TAPER_PANEL = 0.25
_TAPER_REACH = 1.3
_BESSEL_CUT = 60.0  # the mixing transform is below 1e-24 beyond this real part
_LOG_ARGUMENT_RANGE = (math.log(1.0e-12), 300.0)  # its argument is held inside exp of this
_VARIANCE_FLOOR_FACTOR = 80.0  # the mixing density carries exp(-40) at d / 80
_TRANSFORM_CHECK_POINTS = (1.0e-8, 1.0e-6, 1.0e-4, 1.0e-2)  # 1 / km^2
_SOURCE_CHUNK = 256
_WEIGHT_CHUNK = 1024
_VOLTERRA_BLOCK = 400_000  # matrix elements built at a time
_MAX_EFOLDS = 30.0  # growth * horizon beyond which the mean is refused, not computed
# The contour's weights reach exp(2 N / 5), so its round-off grows with N: 1e-10 at N = 32.
_TALBOT_MAX = 32
# A result that misses the tolerance is recomputed finer at most this many times in all.
_MAX_REFINEMENTS = 3
FROZEN_EAST_WEST_SCALE = (
    "frozen east-west scale: from the second generation on, east-west distances use the latitude "
    "of the observed ancestor (of the strip, for background parents), not of each parent; not in "
    "cell_error and not covered by rtol; about 0.3 % of a cell's later generations "
    "inside the Turkiye and Nepal regions and 0.6 % at 60 degrees of latitude, measured for single "
    "sources (ADR-0077) and not for background parents"
)


WEIGHTS_UNDER_A_TAPER = (
    "ETAS-I source weights are not derived under a tapered magnitude law: every source weight must "
    "be 1 (ADR-0100; ADR-0093 derives them for a maximum magnitude)"
)


class ExpectedRateError(ValueError):
    """The expected-count calculation refuses the request."""


class InfiniteMeanError(ExpectedRateError):
    """``alpha >= beta`` with unbounded magnitudes: the mean does not exist."""


class UnsupportedKernelError(ExpectedRateError):
    """A kernel branch of the package this module has not derived and tested."""


class UnsupportedTailError(ExpectedRateError):
    """A tapered magnitude law asked for together with something not derived for it (ADR-0100)."""


class NotForecastableError(ExpectedRateError):
    """The mean exists but exceeds the caller's declared ceiling on mean progeny."""


class ToleranceError(ExpectedRateError):
    """A numerical self-check exceeded the requested relative tolerance."""


class NonFiniteResultError(ExpectedRateError):
    """The calculation produced a NaN or an infinity. Raised whatever ``rtol`` is."""


# ---------------------------------------------------------------------------- the fitted law
def _upper_gamma(shape: float, x: npt.ArrayLike) -> FloatArray:
    """Unnormalised upper incomplete gamma ``Gamma(shape, x)`` for ``-1 < shape <= 0``, ``x > 0``.

    A fit with ``omega >= 0`` needs it: ``gammaincc`` stops at positive shapes. One step of
    ``Gamma(a + 1, x) = a Gamma(a, x) + x**a exp(-x)``, and ``E1`` at zero. The subtraction loses
    about ``log10(1 / |shape|)`` digits near zero shape and ``log10(x)`` for large ``x``, so above
    -1e-4 the value is extrapolated from the shapes 0 to ``4 |shape|`` instead (ADR-0098).
    """
    at = np.asarray(x, dtype=np.float64)
    if shape > -1e-20:  # E1 to the last digit
        return np.asarray(exp1(at), dtype=np.float64)
    if shape > -1e-4:
        near: FloatArray = 5.0 * exp1(at)
        for k, factor in ((1, -10.0), (2, 10.0), (3, -5.0), (4, 1.0)):
            near = near + factor * gammaincc(-k * shape, at) * gamma(-k * shape)
        return near
    above = gammaincc(shape + 1.0, at) * math.exp(float(gammaln(shape + 1.0)))
    out: FloatArray = (above - np.power(at, shape) * np.exp(-at)) / shape
    return out


@dataclass(frozen=True)
class TriggeringLaw:
    """The simulator's law in physical units (days, km), with the package's conventions applied.

    ``m0`` is the lower edge of the reference bin and ``x_max`` the largest simulated excess
    magnitude above it (``None`` = no maximum). ``magnitude_tail`` tapers the magnitudes of
    simulated events instead (ADR-0100); ``None`` leaves them exponential. Build it with
    :meth:`from_fit`, which is the one place the half-bin conventions are written down.
    """

    k0: float
    a: float
    c: float
    omega: float
    tau: float
    d: float
    gamma: float
    rho: float
    beta: float
    mu: float
    m0: float
    x_max: float | None
    magnitude_tail: MagnitudeLaw | None = None

    def __post_init__(self) -> None:
        if not math.isfinite(self.tau) or self.omega >= 1.0:
            msg = (
                "only the tapered Omori kernel with omega < 1 is derived and tested here "
                f"(got omega={self.omega}, tau={self.tau}); the package uses another code path for "
                "tau = inf"
            )
            raise UnsupportedKernelError(msg)
        unknown = [
            k
            for k, v in self.__dict__.items()
            if v is not None and k != "magnitude_tail" and not math.isfinite(v)
        ]
        if unknown:
            msg = f"parameters must be finite: {unknown}; unknowns are refused, not guessed"
            raise ExpectedRateError(msg)
        positive = {"c": self.c, "d": self.d, "rho": self.rho, "beta": self.beta, "k0": self.k0}
        bad = [name for name, value in positive.items() if not (value > 0.0)]
        if bad:
            msg = f"parameters must be positive: {bad}"
            raise ExpectedRateError(msg)
        if self.x_max is not None and not (self.x_max > 0.0):
            msg = "m_max must lie above the reference magnitude"
            raise ExpectedRateError(msg)
        if self.magnitude_tail is not None:
            if self.x_max is not None:
                msg = "a tapered magnitude law and a maximum magnitude are two laws; give one"
                raise UnsupportedTailError(msg)
            try:
                self.magnitude_tail.require_taper_above(self.m0)
            except ValueError as exc:
                raise UnsupportedTailError(str(exc)) from exc
        elif self.x_max is None and self.alpha >= self.beta:
            msg = (
                f"alpha = a - rho*gamma = {self.alpha:.4f} >= beta = {self.beta:.4f} with no "
                "m_max: the expected number of offspring of a random event is infinite, so the "
                "expected count is infinite in every cell and there is nothing to issue"
            )
            raise InfiniteMeanError(msg)

    @classmethod
    def from_fit(
        cls,
        parameters: Mapping[str, float],
        *,
        m_ref: float,
        delta_m: float,
        m_max: float | None = None,
        magnitude_tail: MagnitudeLaw | None = None,
    ) -> TriggeringLaw:
        """From the fit's parameter mapping (``log10_*`` keys and ``beta``) and bin centres.

        ``m_ref`` and ``m_max`` are bin centres, as ``MizrahiETAS`` holds them. The simulator is
        handed ``mc = m_ref - delta_m / 2`` and ``m_max + delta_m / 2``, so those are the edges
        used here.
        """
        logs = {name: float(parameters[f"log10_{name}"]) for name in ("k0", "c", "tau", "d", "mu")}
        scales: dict[str, float] = {}
        for name, value in logs.items():
            try:
                scales[name] = 10.0**value
            except OverflowError:
                scales[name] = math.inf
        # an underflow to zero is a lost parameter: with mu = 0 the background would just vanish.
        # tau = inf is a kernel of the package, refused as unsupported by __post_init__
        lost = [
            f"log10_{name}={logs[name]}"
            for name, scale in scales.items()
            if not (0.0 < scale < math.inf or (name == "tau" and scale == math.inf))
        ]
        if lost:
            msg = f"parameters must be finite and representable as positive numbers: {lost}"
            raise ExpectedRateError(msg)
        m0 = float(m_ref) - float(delta_m) / 2.0
        x_max = None if m_max is None else float(m_max) + float(delta_m) / 2.0 - m0
        return cls(
            k0=scales["k0"],
            a=float(parameters["a"]),
            c=scales["c"],
            omega=float(parameters["omega"]),
            tau=scales["tau"],
            d=scales["d"],
            gamma=float(parameters["gamma"]),
            rho=float(parameters["rho"]),
            beta=float(parameters["beta"]),
            mu=scales["mu"],
            m0=m0,
            x_max=x_max,
            magnitude_tail=magnitude_tail,
        )

    # ---- magnitudes and productivity
    @property
    def alpha(self) -> float:
        """Productivity exponent net of the kernel's own magnitude scaling."""
        return self.a - self.rho * self.gamma

    @property
    def _shape(self) -> float:
        return -self.omega

    @property
    def _gamma_at_c(self) -> float:
        """``Gamma(-omega, c / tau)``, divided by ``Gamma(-omega)`` where that is finite."""
        return float(self._upper(self.c / self.tau))

    def _upper(self, x: npt.ArrayLike) -> FloatArray:
        if self.omega < 0.0:
            return np.asarray(gammaincc(self._shape, x), dtype=np.float64)
        return _upper_gamma(self._shape, x)

    @property
    def _log_scale(self) -> float:
        """Log of what :meth:`_upper` is divided by: ``Gamma(-omega)``, or 1 for omega >= 0."""
        return float(gammaln(self._shape)) if self.omega < 0.0 else 0.0

    @property
    def kappa0(self) -> float:
        """Expected direct offspring, over all time, of an event at ``m0`` (weight 1)."""
        log_time = (
            self.c / self.tau
            - self.omega * math.log(self.tau)
            + self._log_scale
            + math.log(self._gamma_at_c)
        )
        return self.k0 * math.pi / self.rho * math.exp(log_time - self.rho * math.log(self.d))

    def productivity(self, excess: npt.ArrayLike) -> FloatArray:
        """Expected direct offspring of an event ``excess`` magnitude units above ``m0``."""
        x = np.asarray(excess, dtype=np.float64)
        out: FloatArray = self.kappa0 * np.exp(self.alpha * x)
        return out

    @property
    def branching_ratio(self) -> float:
        """Mean direct offspring of a simulated event, over all time: what the simulator has.

        With ``m_max`` this includes the ``1 / (1 - exp(-beta * x_max))`` normaliser of the
        simulator's truncated magnitude law, which the package's own ``branching_ratio`` omits.
        """
        if self.magnitude_tail is not None:
            return self.kappa0 * _tail_productivity(self, 0.0)
        delta = self.beta - self.alpha
        if self.x_max is None:
            return self.kappa0 * self.beta / delta
        span = self.x_max if abs(delta) < 1e-12 else -math.expm1(-delta * self.x_max) / delta
        return self.kappa0 * self.beta * span / -math.expm1(-self.beta * self.x_max)

    def branching_share_above(self, magnitude: float) -> float:
        """Share of the branching ratio owed to simulated parents above ``magnitude``."""
        x = max(magnitude - self.m0, 0.0)
        if self.magnitude_tail is not None:
            return _tail_productivity(self, x) / _tail_productivity(self, 0.0)
        delta = self.beta - self.alpha
        if self.x_max is None:
            return math.exp(-delta * x)
        if x >= self.x_max:
            return 0.0
        if abs(delta) < 1e-12:
            return 1.0 - x / self.x_max
        rest = math.expm1(-delta * (self.x_max - x)) / math.expm1(-delta * self.x_max)
        return math.exp(-delta * x) * rest

    @property
    def _bounded(self) -> bool:
        """Every moment of the productivity is finite: a maximum magnitude, or a taper."""
        return self.x_max is not None or self.magnitude_tail is not None

    def productivity_density(self, excess: FloatArray) -> FloatArray:
        """Tapered law only: productivity times magnitude density, per unit of ``kappa0``."""
        tail = self.magnitude_tail
        if tail is None:  # pragma: no cover - the exponential laws have closed forms
            msg = "no tapered magnitude law"
            raise ValueError(msg)
        exponent = tail.exponent(excess, beta=self.beta, m_lower=self.m0)
        hazard = tail.hazard(excess, beta=self.beta, m_lower=self.m0)
        out: FloatArray = hazard * np.exp(self.alpha * excess - exponent)
        return out

    @property
    def productivity_tail_index(self) -> float | None:
        """Pareto index ``beta / alpha`` of the offspring count; ``None`` when it is bounded."""
        if self._bounded or self.alpha <= 0.0:
            return None
        return self.beta / self.alpha

    @property
    def regional_tail_index(self) -> float | None:
        """``beta / (alpha - gamma)``: the tail index of an event's offspring inside a bounded
        region. The kernel's area grows like ``exp(gamma x)``, so the share that lands inside falls
        like ``exp(-gamma x)`` once the kernel is wider than the region. Without a maximum the
        count in the region has a variance if and only if this is above 2; on the whole plane
        :attr:`productivity_tail_index` decides. ``None`` when every moment is finite.
        """
        exponent = self.alpha - max(self.gamma, 0.0)
        if self._bounded or exponent <= 0.0:
            return None
        return self.beta / exponent

    # ---- time kernel, normalised to a probability density g on [0, inf)
    def survival(self, delay: npt.ArrayLike) -> FloatArray:
        """P(delay of a direct offspring > ``delay``)."""
        t = np.asarray(delay, dtype=np.float64)
        out: FloatArray = self._upper((t + self.c) / self.tau) / self._gamma_at_c
        return out

    def _first_moment_tail(self, delay: FloatArray) -> FloatArray:
        """``int_delay^inf (t + c) g(t) dt``."""
        shape = self._shape
        upper = gammaincc(shape + 1.0, (delay + self.c) / self.tau)
        # Gamma(shape + 1) in the units of _gamma_at_c; Gamma(shape + 1) / Gamma(shape) = shape
        scale = shape if self.omega < 0.0 else math.exp(float(gammaln(shape + 1.0)))
        out: FloatArray = self.tau * scale * upper / self._gamma_at_c
        return out

    def density(self, delay: npt.ArrayLike) -> FloatArray:
        """The delay density ``g``."""
        t = np.asarray(delay, dtype=np.float64)
        log_norm = (
            self.c / self.tau
            - self.omega * math.log(self.tau)
            + self._log_scale
            + math.log(self._gamma_at_c)
        )
        out: FloatArray = np.exp(-t / self.tau - (1.0 + self.omega) * np.log(t + self.c) - log_norm)
        return out

    def delay_transform(self, rate: float) -> float:
        """Laplace transform of ``g`` at a real ``rate`` >= 0 (closed form)."""
        shifted = rate + 1.0 / self.tau
        upper = float(self._upper(self.c * shifted))
        log_power = self.omega * math.log(shifted * self.tau)
        return math.exp(self.c * rate + log_power) * upper / self._gamma_at_c

    def tilted(self, rate: float) -> tuple[TriggeringLaw, float]:
        """``g(u) exp(-rate u) = factor * g'(u)``: the same family at a shorter taper."""
        if rate == 0.0:
            return self, 1.0
        return replace(self, tau=1.0 / (1.0 / self.tau + rate)), self.delay_transform(rate)

    def growth_rate(self) -> float | None:
        """Malthusian rate ``s`` per day with ``n * g_hat(s) = 1``; ``None`` if ``n <= 1``."""
        n = self.branching_ratio
        if n <= 1.0:
            return None
        ceiling = 600.0 / self.c
        if n * self.delay_transform(ceiling) >= 1.0:
            msg = f"branching ratio {n:.3g} is beyond what this calculation resolves"
            raise NotForecastableError(msg)
        return float(brentq(lambda s: n * self.delay_transform(s) - 1.0, 0.0, ceiling, xtol=1e-14))

    # ---- space: the kernel as a Gaussian scale mixture
    def width(self, excess: npt.ArrayLike) -> FloatArray:
        """``d * exp(gamma * x)`` in km^2."""
        out: FloatArray = self.d * np.exp(self.gamma * np.asarray(excess, dtype=np.float64))
        return out

    def mixing_density(self, variance: FloatArray, excess: float) -> FloatArray:
        """Density of the per-axis variance (km^2) whose Gaussian mixture is the kernel."""
        width = float(self.width(excess))
        out: FloatArray = np.exp(
            self.rho * math.log(width / 2.0)
            - (self.rho + 1.0) * np.log(variance)
            - width / (2.0 * variance)
            - float(gammaln(self.rho))
        )
        return out

    def mixing_transform(self, p: npt.ArrayLike, excess: npt.ArrayLike) -> ComplexArray:
        """Laplace transform of :meth:`mixing_density`: ``(2/Gamma(rho)) (w/2)^rho K_rho(w)``.

        ``w = sqrt(2 p d exp(gamma x))`` is formed from its logarithm. The width alone overflows
        for the magnitudes a fit with alpha just below beta has to be integrated over, and a
        complex product with an infinity is NaN; the transform is zero long before that.
        """
        p_c = np.asarray(p, dtype=np.complex128)
        x = np.asarray(excess, dtype=np.float64)
        log_square = np.log(np.maximum(2.0 * np.abs(p_c), 1e-300)) + math.log(self.d)
        modulus = np.exp(np.clip((log_square + self.gamma * x) / 2.0, *_LOG_ARGUMENT_RANGE))
        w = modulus * np.exp(0.5j * np.angle(p_c))
        near = ~(w.real > _BESSEL_CUT)  # a NaN stays in and propagates; it is not a zero
        w = w[near]
        out: ComplexArray = np.zeros(near.shape, dtype=np.complex128)
        out[near] = np.exp(
            math.log(2.0) - float(gammaln(self.rho)) + self.rho * np.log(w / 2.0) - w
        ) * kve(self.rho, w)
        return out

    def transform_reach(self, p: npt.ArrayLike) -> float:
        """Excess magnitude beyond which :meth:`mixing_transform` is zero for every ``p`` given."""
        p_c = np.asarray(p, dtype=np.complex128)
        size = np.abs(p_c)
        if self.gamma <= 0.0 or not float(size.min()) > 0.0:
            return math.inf
        cosine = np.cos(np.angle(p_c) / 2.0)
        log_square = 2.0 * np.log(_BESSEL_CUT / cosine) - np.log(2.0 * size * self.d)
        return max(float(log_square.max()) / self.gamma, 0.0)


def _panels(low: float, high: float, panel: float) -> tuple[FloatArray, FloatArray]:
    """Gauss-Legendre nodes and weights on equal panels no wider than ``panel``."""
    edges = np.linspace(low, high, max(1, math.ceil((high - low) / panel)) + 1)
    nodes, weights = np.polynomial.legendre.leggauss(_MAGNITUDE_NODES)
    width = np.diff(edges)[:, None]
    x = (edges[:-1, None] + (nodes[None, :] + 1.0) / 2.0 * width).ravel()
    return x, (weights[None, :] / 2.0 * width).ravel()


def _tail_top(law: TriggeringLaw) -> float:
    """Excess magnitude above which a tapered law has nothing left."""
    tail = law.magnitude_tail
    corners = [] if tail is None else [c.corner for c in tail.components]
    return max(corners) + _TAPER_REACH - law.m0


@lru_cache(maxsize=256)
def _tail_productivity(law: TriggeringLaw, above: float) -> float:
    """``E[exp(alpha X); X > above]`` under a tapered law, by the rule ``Z(p)`` uses."""
    top = _tail_top(law)
    if above >= top:
        return 0.0
    x, wx = _panels(above, top, _TAPER_PANEL)
    return float(wx @ law.productivity_density(x))


@dataclass(frozen=True)
class Resolution:
    """Numerical settings; the defaults are the ones the error measurements were made at."""

    nodes_per_efold: int = 24
    log_variance_step: float = 1.0 / 3.0
    talbot_nodes: int = 20
    variance_max_km2: float = 4.0e10
    strips_per_cell: int = 32  # uniform parents
    parent_boxes_per_cell: int = 4  # smoothed parents, along each side of a cell

    def __post_init__(self) -> None:
        if (
            self.nodes_per_efold < 4
            or self.talbot_nodes < 8
            or min(self.strips_per_cell, self.parent_boxes_per_cell) < 1
        ):
            msg = "resolution too coarse to mean anything"
            raise ExpectedRateError(msg)
        if not (0.0 < self.log_variance_step <= 1.0) or self.variance_max_km2 <= 0.0:
            msg = "log_variance_step must lie in (0, 1] and variance_max_km2 be positive"
            raise ExpectedRateError(msg)

    def refined(self) -> Resolution:
        """The settings the default result is checked against."""
        return Resolution(
            nodes_per_efold=2 * self.nodes_per_efold,
            log_variance_step=0.75 * self.log_variance_step,
            talbot_nodes=min(self.talbot_nodes + 4, max(self.talbot_nodes, _TALBOT_MAX)),
            variance_max_km2=self.variance_max_km2,
            strips_per_cell=2 * self.strips_per_cell,
            parent_boxes_per_cell=2 * self.parent_boxes_per_cell,
        )


@dataclass(frozen=True)
class SourceTable:
    """Observed events acting as triggering sources: time, place, magnitude and ETAS-I weight.

    ``weight`` is ``xi + 1`` (ADR-0073) and is 1 for plain ETAS. Magnitudes are the binned values
    the simulator is given. Times are timezone-aware UTC.
    """

    time: pd.DatetimeIndex
    longitude: FloatArray
    latitude: FloatArray
    magnitude: FloatArray
    weight: FloatArray

    def __post_init__(self) -> None:
        n = len(self.time)
        columns = (self.longitude, self.latitude, self.magnitude, self.weight)
        if any(col.shape != (n,) for col in columns):
            msg = "source columns must be one-dimensional and of equal length"
            raise ExpectedRateError(msg)
        if self.time.tz is None:
            msg = "source times must be timezone-aware"
            raise ExpectedRateError(msg)
        if n and not all(bool(np.all(np.isfinite(col))) for col in columns):
            msg = "source table contains a non-finite value; unknowns are refused, not guessed"
            raise ExpectedRateError(msg)
        if n and float(self.weight.min()) < 0.0:
            msg = "source weights must be non-negative"
            raise ExpectedRateError(msg)

    def __len__(self) -> int:
        return len(self.time)

    @property
    def largest_magnitude(self) -> float | None:
        return float(self.magnitude.max()) if len(self) else None

    @classmethod
    def from_columns(
        cls,
        time: Any,
        longitude: npt.ArrayLike,
        latitude: npt.ArrayLike,
        magnitude: npt.ArrayLike,
        weight: npt.ArrayLike | None = None,
    ) -> SourceTable:
        """Build from array-likes. Naive times are taken as UTC, the adapter's own convention."""
        index = pd.DatetimeIndex(pd.to_datetime(time))
        index = index.tz_localize(UTC) if index.tz is None else index.tz_convert(UTC)
        lon = np.asarray(longitude, dtype=np.float64)
        ones = np.ones(len(index), dtype=np.float64)
        return cls(
            time=index,
            longitude=lon,
            latitude=np.asarray(latitude, dtype=np.float64),
            magnitude=np.asarray(magnitude, dtype=np.float64),
            weight=ones if weight is None else np.asarray(weight, dtype=np.float64),
        )

    @classmethod
    def from_frame(cls, frame: pd.DataFrame) -> SourceTable:
        """From the adapter's simulation source frame (``IssuanceState.sources``)."""
        weight = frame["xi_plus_1"] if "xi_plus_1" in frame.columns else None
        return cls.from_columns(
            frame["time"], frame["longitude"], frame["latitude"], frame["magnitude"], weight
        )

    def ages_days(self, issue_time: datetime) -> FloatArray:
        """Days from each source to ``issue_time``; a source at or after it is leakage."""
        if issue_time.tzinfo is None:
            msg = "issue_time must be timezone-aware"
            raise ExpectedRateError(msg)
        if len(self) == 0:
            return np.zeros(0, dtype=np.float64)
        before = self.time - pd.Timestamp(issue_time).tz_convert(UTC)
        ages = -np.asarray(before / pd.Timedelta(days=1), dtype=np.float64)
        if float(ages.min()) <= 0.0:
            n_bad = int(np.sum(ages <= 0.0))
            msg = (
                f"leakage: {n_bad} source(s) at or after the issue time {issue_time.isoformat()} "
                f"(latest source {self.time.max().isoformat()})"
            )
            raise LeakageError(msg)
        return ages


@dataclass(frozen=True)
class BackgroundParents:
    """Where the simulator places in-window background events: uniformly in degrees over a polygon.

    ``polygon`` is in (lon, lat) order (``grid.region_polygon``). ``area_km2`` is the package's
    own ``polygon_surface`` of it, which sets how many there are: ``mu * area_km2 * horizon``.
    """

    polygon: Polygon
    area_km2: float

    def __post_init__(self) -> None:
        if not (0.0 < self.area_km2 < math.inf):
            msg = f"area_km2 must be finite and positive, got {self.area_km2}"
            raise ExpectedRateError(msg)


@dataclass(frozen=True, eq=False)
class SmoothedParents:
    """In-window background events placed by the smoothed law (ADR-0087), not the simulator's.

    The law, which is ``etas_mizrahi.smoothed_background_mass`` as a density and the batched
    simulator's ``background="smoothed"``: pick a past background event with probability
    proportional to ``weight``, add independent ``N(0, sigma_deg^2)`` to its latitude and to its
    longitude **in degrees**, and draw both again if the place is in no lattice cell. Nothing is
    placed outside the cells, and what the Gaussians put there is spread over the whole law in
    proportion, not returned to the event it came from. ``area_km2`` is the package's
    ``polygon_surface``, as in :class:`BackgroundParents`: the *number* of background events does
    not depend on where they are placed.

    The past events carry no times: the caller answers for their being earlier than the issue.
    """

    latitude: FloatArray
    longitude: FloatArray
    weight: FloatArray
    sigma_deg: float
    area_km2: float

    def __post_init__(self) -> None:
        columns = [np.array(c, dtype=np.float64) for c in (self.latitude, self.longitude)]
        columns.append(np.array(self.weight, dtype=np.float64))
        for name, column in zip(("latitude", "longitude", "weight"), columns, strict=True):
            object.__setattr__(self, name, column)
        if columns[0].ndim != 1 or len({c.shape for c in columns}) != 1:
            msg = "past background columns must be one-dimensional and of equal length"
            raise ExpectedRateError(msg)
        if not all(bool(np.all(np.isfinite(c))) for c in columns):
            msg = "past background events contain a non-finite value"
            raise ExpectedRateError(msg)
        if np.any(self.weight < 0.0) or not float(self.weight.sum()) > 0.0:
            msg = "past background weights must be non-negative and not all zero"
            raise ExpectedRateError(msg)
        for label, value in (("sigma_deg", self.sigma_deg), ("area_km2", self.area_km2)):
            if not (0.0 < value < math.inf):
                msg = f"{label} must be finite and positive, got {value}"
                raise ExpectedRateError(msg)


@dataclass(frozen=True)
class ExpectedDiagnostics:
    """What has to be reported beside an expected-count grid (ADR-0077).

    The error fields measure the numerical settings only. ``not_covered_by_rtol`` names the one
    approximation they do not see, which is usually the larger error of a single cell.
    """

    n_sources: int
    horizon_days: float
    alpha: float
    beta: float
    m_max_upper: float | None
    branching_ratio: float
    horizon_branching_ratio: float
    mean_progeny: float
    growth_rate_per_day: float | None
    productivity_tail_index: float | None
    plane_total_history: float
    plane_total_background: float
    lattice_total_first_generation: float
    lattice_total_later_generations: float
    lattice_total_background_descendants: float
    time_relative_error: float
    transform_relative_defect: float
    refinement_relative_total_change: float | None
    refinement_max_cell_change: float | None
    resolution: Resolution
    not_covered_by_rtol: str = FROZEN_EAST_WEST_SCALE
    background_parents: str | None = None  # "uniform", "smoothed", or None: no background
    magnitude_tail: str | None = None  # a tapered magnitude law (ADR-0100), as its own JSON
    regional_tail_index: float | None = None
    largest_source_magnitude: float | None = None
    branching_share_above_largest_source: float | None = None

    def as_dict(self) -> dict[str, float | int | str | None]:
        out: dict[str, float | int | str | None] = {
            k: v for k, v in self.__dict__.items() if k != "resolution"
        }
        out.update(
            nodes_per_efold=self.resolution.nodes_per_efold,
            log_variance_step=self.resolution.log_variance_step,
            talbot_nodes=self.resolution.talbot_nodes,
            variance_max_km2=self.resolution.variance_max_km2,
            strips_per_cell=self.resolution.strips_per_cell,
            parent_boxes_per_cell=self.resolution.parent_boxes_per_cell,
        )
        return out


@dataclass(frozen=True)
class ExpectedCounts:
    """Expected triggered events per lattice cell (all magnitudes >= ``m0``) and how good it is.

    ``triggered`` is the sum of the three parts. ``cell_error`` is the absolute change of each
    cell between the requested resolution and its refinement (``None`` when ``refine=False``);
    the values returned are the refined ones, so it over-states the error of the numerical
    settings. It is **not** a bound on the total error: it does not contain the frozen east-west
    scale (``diagnostics.not_covered_by_rtol``), which is larger in many cells.
    """

    triggered: FloatArray
    first_generation: FloatArray
    later_generations: FloatArray
    background_descendants: FloatArray
    cell_error: FloatArray | None
    diagnostics: ExpectedDiagnostics


# ---------------------------------------------------------------------------- time
def _hat_weights(
    law: TriggeringLaw,
    u1: FloatArray,
    u2: FloatArray,
    *,
    tilt: float = 0.0,
    origin: FloatArray | float = 0.0,
) -> tuple[FloatArray, FloatArray]:
    """Integrals of ``g(u) exp(-tilt (u - origin))`` on ``[u1, u2]`` against its two hats.

    Returns ``(at_u2, at_u1)``: the weights of ``(u - u1) / h`` and of ``(u2 - u) / h``. Exact in
    ``g``: closed form near the kernel's singularity, six-point Gauss where the interval is short
    against its distance to it. The tilted kernel is the same family at a shorter taper, so the
    closed form covers it too.
    """
    h = u2 - u1
    points = u1[..., None] + h[..., None] * _UNIT_NODES
    values = law.density(points) * _UNIT_WEIGHTS
    shift = np.broadcast_to(np.asarray(origin, dtype=np.float64), u1.shape)
    if tilt != 0.0:
        values = values * np.exp(-tilt * (points - shift[..., None]))
    at_u2: FloatArray = h * np.sum(values * _UNIT_NODES, axis=-1)
    at_u1: FloatArray = h * np.sum(values * (1.0 - _UNIT_NODES), axis=-1)
    sharp = h >= _SMOOTH_RATIO * (u1 + law.c)
    if np.any(sharp):
        short, factor = law.tilted(tilt)
        lo, hi, width = u1[sharp], u2[sharp], h[sharp]
        scale = factor * np.exp(tilt * shift[sharp])
        mass = scale * (short.survival(lo) - short.survival(hi))
        moment = scale * (short._first_moment_tail(lo) - short._first_moment_tail(hi))
        upper = np.clip((moment - (lo + law.c) * mass) / width, 0.0, mass)
        at_u2[sharp] = upper
        at_u1[sharp] = mass - upper
    return at_u2, at_u1


def _time_mesh(
    law: TriggeringLaw, horizon: float, per_efold: int, growth: float | None
) -> FloatArray:
    """Nodes on ``[0, horizon]``, ``per_efold`` of them per e-fold of whatever varies fastest.

    Uniform in ``log(t + c)``, which is the natural variable of a power-law kernel, with the step
    capped by the taper (``tau``) and, for a supercritical fit, by the growth rate of the mean.
    The caps do nothing for a fit with ``tau`` of years and ``n < 1``; without the second one the
    last steps of the mesh are longer than the e-folding time they have to resolve.
    """
    span = math.log1p(horizon / law.c)
    n = max(2, math.ceil(per_efold * span))
    mesh: FloatArray = law.c * np.expm1(np.linspace(0.0, span, n + 1))
    mesh[-1] = horizon
    cap = law.tau / per_efold
    if growth is not None and growth > 0.0:
        cap = min(cap, 1.0 / (per_efold * growth))
    wide = np.nonzero(np.diff(mesh) > cap)[0]
    if len(wide):
        first = int(wide[0])
        tail = np.linspace(mesh[first], horizon, math.ceil((horizon - mesh[first]) / cap) + 1)
        mesh = np.concatenate([mesh[:first], tail])
    return mesh


def _growth_within_reach(law: TriggeringLaw, horizon: float) -> float | None:
    """The growth rate, refusing horizons over which the mean grows by more than e^30."""
    growth = law.growth_rate()
    if growth is not None and growth * horizon > _MAX_EFOLDS:
        msg = (
            f"supercritical fit (branching ratio {law.branching_ratio:.4g}, growth "
            f"{growth:.4g} per day): the mean grows by {growth * horizon:.1f} e-folds over "
            f"{horizon:g} days, more than the {_MAX_EFOLDS:g} this calculation resolves, and far "
            "beyond anything that could be scored as a forecast"
        )
        raise NotForecastableError(msg)
    return growth


@dataclass(frozen=True)
class _TimeSolver:
    """The Volterra equation of the mean on a mesh, in an exponentially tilted unknown.

    ``D(t; z) = M(t; z) - 1`` (descendants, the event itself excluded) satisfies
    ``D = z G + z g * D``. The unknown solved for is ``exp(-tilt t) D(t; z)``, piecewise linear
    on the mesh, with ``tilt`` the growth rate of the mean when ``n > 1`` and 0 otherwise. The
    tilted equation has the kernel ``g(u) exp(-tilt u)``, of total mass ``1 / n``, so its
    solution levels off instead of growing and the discretisation error stops compounding over
    e-folds. For ``n <= 1`` this is the plain equation.
    """

    law: TriggeringLaw
    mesh: FloatArray
    tilt: float
    matrix: FloatArray
    forcing: FloatArray

    @classmethod
    def build(cls, law: TriggeringLaw, horizon: float, per_efold: int) -> _TimeSolver:
        growth = _growth_within_reach(law, horizon)
        tilt = growth if growth is not None else 0.0
        mesh = _time_mesh(law, horizon, per_efold, growth)
        n = len(mesh)
        matrix = np.zeros((n, n), dtype=np.float64)
        block = max(1, _VOLTERRA_BLOCK // n)
        for start in range(1, n, block):
            stop = min(n, start + block)
            rows, cols = np.nonzero(np.arange(n - 1)[None, :] < np.arange(start, stop)[:, None])
            rows += start
            at_u2, at_u1 = _hat_weights(
                law, mesh[rows] - mesh[cols + 1], mesh[rows] - mesh[cols], tilt=tilt
            )
            matrix[rows, cols] += at_u2  # each (row, col) pair occurs once per statement
            matrix[rows, cols + 1] += at_u1
        forcing: FloatArray = np.exp(-tilt * mesh) * (1.0 - law.survival(mesh))
        forcing[0] = 0.0
        return cls(law=law, mesh=mesh, tilt=tilt, matrix=matrix, forcing=forcing)

    def descendants(self, z: npt.NDArray[Any]) -> npt.NDArray[Any]:
        """``exp(-tilt t_i) (M(t_i; z) - 1)`` for every ``z``: forward substitution."""
        n = len(self.mesh)
        out = np.zeros((n, len(z)), dtype=np.result_type(z.dtype, np.float64))
        for i in range(1, n):
            carried = self.forcing[i] + self.matrix[i, :i] @ out[:i]
            out[i] = z * carried / (1.0 - z * self.matrix[i, i])
        return out

    def progeny(self, z: npt.NDArray[Any]) -> npt.NDArray[Any]:
        """``M(t_i; z)``: mean events descended from one event within ``t_i``, itself included."""
        out: npt.NDArray[Any] = 1.0 + np.exp(self.tilt * self.mesh)[:, None] * self.descendants(z)
        return out

    def source_weights(self, ages: FloatArray) -> FloatArray:
        """``B[j, i]``: ``int_0^L g(age_j + L - t) (M(t) - 1) dt = sum_i B[j, i] D_i``."""
        horizon = self.mesh[-1]
        u2 = ages[:, None] + (horizon - self.mesh[None, :-1])
        u1 = ages[:, None] + (horizon - self.mesh[None, 1:])
        at_u2, at_u1 = _hat_weights(
            self.law, u1, u2, tilt=self.tilt, origin=ages[:, None] + horizon
        )
        out = np.zeros((len(ages), len(self.mesh)), dtype=np.float64)
        out[:, :-1] += at_u2
        out[:, 1:] += at_u1
        return out

    def window_weights(self) -> FloatArray:
        """``w[i]``: ``int_0^L (M(t) - 1) dt = sum_i w[i] D_i`` (a birth uniform in the window)."""
        lo, h = self.mesh[:-1], np.diff(self.mesh)
        growth = np.exp(self.tilt * (lo[:, None] + h[:, None] * _UNIT_NODES)) * _UNIT_WEIGHTS
        out = np.zeros(len(self.mesh), dtype=np.float64)
        out[:-1] += h * np.sum(growth * (1.0 - _UNIT_NODES), axis=1)
        out[1:] += h * np.sum(growth * _UNIT_NODES, axis=1)
        return out


@lru_cache(maxsize=32)
def mean_progeny(
    law: TriggeringLaw, horizon_days: float, *, nodes_per_efold: int = 24
) -> tuple[float, float]:
    """``M(L; n)`` and its relative discretisation error, by Richardson on a doubled mesh.

    ``M(L; n)`` is the mean number of events descended from one simulated event within ``L``
    days of it, the event itself included. It is finite for every finite ``n``; beyond
    ``exp(30)`` of growth over the horizon it is refused instead of computed.
    """
    z = np.array([law.branching_ratio], dtype=np.float64)
    coarse, fine = (
        float(_TimeSolver.build(law, horizon_days, per_efold).progeny(z)[-1, 0])
        for per_efold in (nodes_per_efold, 2 * nodes_per_efold)
    )
    return fine, abs(fine - coarse) * 4.0 / 3.0 / fine


# ---------------------------------------------------------------------------- space
def _branching_transform(law: TriggeringLaw, p: npt.NDArray[Any]) -> ComplexArray:
    """``Z(p)``: the branching ratio seen at spatial frequency ``|xi|^2 = 2p``; ``n`` as p -> 0."""
    delta = law.beta - law.alpha
    upper = law.x_max if law.magnitude_tail is None else _tail_top(law)
    if delta > 0.0:
        reach = _MAGNITUDE_TAIL_EXPONENT / delta
        upper = reach if upper is None else min(upper, reach)
    if upper is None:  # pragma: no cover - TriggeringLaw refuses this combination
        msg = "alpha >= beta with no m_max"
        raise InfiniteMeanError(msg)
    # Beyond the transform's reach the integrand is zero. Without this the range, and the cost,
    # grow like 1 / (beta - alpha).
    flat = np.asarray(p, dtype=np.complex128).ravel()
    upper = min(upper, max(law.transform_reach(flat), _MAGNITUDE_PANEL))
    panel = min(_MAGNITUDE_PANEL, _MAGNITUDE_PANEL_GAMMA / max(abs(law.gamma), 1e-9))
    if law.magnitude_tail is None:
        x, wx = _panels(0.0, upper, panel)
        norm = 1.0 if law.x_max is None else -1.0 / math.expm1(-law.beta * law.x_max)
        wx = law.kappa0 * law.beta * norm * wx * np.exp(-delta * x)
    else:
        x, wx = _panels(0.0, upper, min(panel, _TAPER_PANEL))
        wx = law.kappa0 * wx * law.productivity_density(x)
    out = np.empty(flat.shape, dtype=np.complex128)
    chunk = 64
    for k in range(0, len(flat), chunk):
        some = flat[k : k + chunk]
        m = int(np.searchsorted(x, law.transform_reach(some), side="right"))
        out[k : k + chunk] = law.mixing_transform(some[:, None], x[None, :m]) @ wx[:m]
    return out.reshape(np.shape(p))


def _talbot(variance: FloatArray, n: int) -> tuple[ComplexArray, ComplexArray]:
    """Fixed Talbot contour (Abate & Valko 2004): ``f(V) = sum_k Re(weight[:, k] F(p[:, k]))``."""
    r = 2.0 * n / (5.0 * variance)
    theta = np.arange(1, n) * math.pi / n
    cot = 1.0 / np.tan(theta)
    s = r[:, None] * theta[None, :] * (cot[None, :] + 1j)
    sigma = theta + (theta * cot - 1.0) * cot
    weight = (r[:, None] / n) * np.exp(variance[:, None] * s) * (1.0 + 1j * sigma[None, :])
    first_weight = (r / n) * 0.5 * np.exp(r * variance)
    p: ComplexArray = np.concatenate([r[:, None].astype(np.complex128), s], axis=1)
    w: ComplexArray = np.concatenate([first_weight[:, None].astype(np.complex128), weight], axis=1)
    return p, w


@dataclass(frozen=True)
class _Tables:
    """Everything that depends on the fit, the horizon and the resolution, but on no source."""

    solver: _TimeSolver
    variance: FloatArray  # [nv] km^2
    variance_weight: FloatArray  # [nv] V * step
    contour: ComplexArray  # [nv, nk]
    contour_weight: ComplexArray  # [nv, nk]
    descendants: ComplexArray  # [nt, nv, nk]: exp(-tilt t) (M(t; Z(p)) - 1)
    descendants_at_n: FloatArray  # [nt]: exp(-tilt t) (M(t; n) - 1)
    time_relative_error: float
    transform_relative_defect: float


@lru_cache(maxsize=8)
def _tables(law: TriggeringLaw, horizon: float, resolution: Resolution) -> _Tables:
    solver = _TimeSolver.build(law, horizon, resolution.nodes_per_efold)
    step = resolution.log_variance_step
    low = law.d / _VARIANCE_FLOOR_FACTOR
    n_nodes = math.ceil(math.log(resolution.variance_max_km2 / low) / step) + 1
    variance: FloatArray = low * np.exp(step * np.arange(n_nodes))
    contour, contour_weight = _talbot(variance, resolution.talbot_nodes)
    z = _branching_transform(law, contour.ravel())
    descendants = solver.descendants(z).reshape(len(solver.mesh), *contour.shape)
    at_n = solver.descendants(np.array([law.branching_ratio], dtype=np.float64))[:, 0]
    _, time_error = mean_progeny(law, horizon, nodes_per_efold=resolution.nodes_per_efold)

    # Self-check of the inversion: the Laplace transform of the recovered mixing density of all
    # descendants of one simulated event, against the transform it was inverted from.
    density = np.sum((contour_weight * descendants[-1]).real, axis=1) * variance * step
    points = np.array(_TRANSFORM_CHECK_POINTS, dtype=np.float64)
    exact = solver.descendants(_branching_transform(law, points).real)[-1]
    recovered = np.exp(-np.outer(points, variance)) @ density
    defect = float(np.max(np.abs(recovered - exact) / np.maximum(np.abs(exact), 1e-300)))
    for array in (solver.mesh, variance, contour, contour_weight, descendants, at_n):
        array.setflags(write=False)
    return _Tables(
        solver=solver,
        variance=variance,
        variance_weight=variance * step,
        contour=contour,
        contour_weight=contour_weight,
        descendants=descendants,
        descendants_at_n=at_n,
        time_relative_error=time_error,
        transform_relative_defect=defect,
    )


def km_per_degree_lon(latitude: npt.ArrayLike) -> FloatArray:
    """km per degree of longitude at a parent latitude, exactly as the simulator computes it."""
    lat = np.radians(np.asarray(latitude, dtype=np.float64))
    out: FloatArray = (
        2.0 * EARTH_RADIUS_KM * np.arcsin(np.abs(np.cos(lat)) * math.sin(math.radians(0.5)))
    )
    return out


@dataclass(frozen=True)
class _Frame:
    """The rectangle of cell-sized boxes holding every lattice cell and the whole polygon."""

    lon0: float
    lat0: float
    step: float
    ix0: int
    iy0: int
    nx: int
    ny: int

    @property
    def lon_edges(self) -> FloatArray:
        return self.lon0 + self.step * (self.ix0 + np.arange(self.nx + 1, dtype=np.float64))

    @property
    def lat_edges(self) -> FloatArray:
        return self.lat0 + self.step * (self.iy0 + np.arange(self.ny + 1, dtype=np.float64))


def _frame(lattice: Lattice, polygon: Polygon | None) -> _Frame:
    keys = np.array(list(lattice.index_of.keys()), dtype=np.int64)
    ix_lo, iy_lo = (int(v) for v in keys.min(axis=0))
    ix_hi, iy_hi = (int(v) for v in keys.max(axis=0))
    if polygon is not None:
        step = lattice.cell_size_deg
        min_lon, min_lat, max_lon, max_lat = polygon.bounds
        ix_lo = min(ix_lo, math.floor((min_lon - lattice.lon0) / step + 1e-9))
        iy_lo = min(iy_lo, math.floor((min_lat - lattice.lat0) / step + 1e-9))
        ix_hi = max(ix_hi, math.ceil((max_lon - lattice.lon0) / step - 1e-9) - 1)
        iy_hi = max(iy_hi, math.ceil((max_lat - lattice.lat0) / step - 1e-9) - 1)
    return _Frame(
        lon0=lattice.lon0,
        lat0=lattice.lat0,
        step=lattice.cell_size_deg,
        ix0=ix_lo,
        iy0=iy_lo,
        nx=ix_hi - ix_lo + 1,
        ny=iy_hi - iy_lo + 1,
    )


def _cell_masses(edges_km: FloatArray, sigma: FloatArray) -> FloatArray:
    """Mass of ``N(0, sigma^2)`` in consecutive intervals: ``[source, variance, cell]``."""
    out: FloatArray = np.diff(ndtr(edges_km[:, None, :] / sigma[None, :, None]), axis=2)
    return out


def _deposit(
    frame: _Frame,
    lon: FloatArray,
    lat: FloatArray,
    sigma: FloatArray,
    *,
    weights: tuple[FloatArray, ...],
    out: tuple[FloatArray, ...],
) -> None:
    """Add ``sum_j sum_i weights[j, i] * (Gaussian mass of variance i centred on source j)``."""
    lon_edges, lat_edges = frame.lon_edges, frame.lat_edges
    for k in range(0, len(lon), _SOURCE_CHUNK):
        rows = slice(k, k + _SOURCE_CHUNK)
        x_km = (lon_edges[None, :] - lon[rows, None]) * km_per_degree_lon(lat[rows])[:, None]
        y_km = (lat_edges[None, :] - lat[rows, None]) * KM_PER_DEGREE_LAT
        mass_x = _cell_masses(x_km, sigma).reshape(-1, frame.nx)
        mass_y = _cell_masses(y_km, sigma).reshape(-1, frame.ny)
        for weight, target in zip(weights, out, strict=True):
            np.add(target, (mass_y * weight[rows].reshape(-1, 1)).T @ mass_x, out=target)


def _antiderivative(z: FloatArray, sigma: float) -> FloatArray:
    """``int_{-inf}^z Phi(t / sigma) dt``: the normal CDF integrated once."""
    scaled = z / sigma
    out: FloatArray = z * ndtr(scaled) + sigma * np.exp(-0.5 * scaled**2) / math.sqrt(2.0 * math.pi)
    return out


def _interval_to_cells(
    edges: FloatArray, low: FloatArray, high: FloatArray, scale: FloatArray | float, sigma: float
) -> FloatArray:
    """P(uniform on ``[low, high]`` plus ``N(0, sigma^2)`` lands in each consecutive cell).

    ``edges``, ``low`` and ``high`` are in degrees and ``scale`` is km per degree; one row per
    interval, one column per cell. Exact: the normal CDF integrated over the parent's interval.
    """
    km = np.asarray(scale, dtype=np.float64) * np.ones_like(low)
    from_low = _antiderivative((edges[None, :] - low[:, None]) * km[:, None], sigma)
    from_high = _antiderivative((edges[None, :] - high[:, None]) * km[:, None], sigma)
    out: FloatArray = np.diff(from_low - from_high, axis=1) / ((high - low) * km)[:, None]
    return out


@dataclass(frozen=True)
class _Strips:
    """The polygon as thin east-west strips: where background parents are uniformly placed."""

    row: npt.NDArray[np.int64]  # [n] which strip each interval lies in
    lon_low: FloatArray  # [n]
    lon_high: FloatArray  # [n]
    share: FloatArray  # [n] of the polygon's area in degrees; sums to 1
    lat_low: FloatArray  # [n_strips]
    height: float
    area_defect: float  # relative difference between the strips' area and the polygon's


@lru_cache(maxsize=16)
def _polygon_strips(polygon_wkb: bytes, frame: _Frame, per_cell: int) -> _Strips:
    """Cut the polygon into ``per_cell`` strips per cell row, each an exact east-west interval.

    A strip is the polygon's cross-section at the strip's mid-latitude, extended over the strip's
    height. East-west edges of the polygon are therefore exact at any ``per_cell``; a sloping
    edge is a staircase whose steps shrink with ``per_cell``, and the error falls as its square.
    """
    polygon = shapely.from_wkb(polygon_wkb)
    height = frame.step / per_cell
    lat_low: FloatArray = frame.lat_edges[0] + height * np.arange(frame.ny * per_cell)
    middle = lat_low + height / 2.0
    west, east = frame.lon_edges[0] - 1.0, frame.lon_edges[-1] + 1.0
    lines = shapely.linestrings(
        np.stack(
            [
                np.stack([np.full_like(middle, west), middle], axis=1),
                np.stack([np.full_like(middle, east), middle], axis=1),
            ],
            axis=1,
        )
    )
    parts, row = shapely.get_parts(shapely.intersection(lines, polygon), return_index=True)
    bounds = shapely.bounds(parts)
    keep = np.isfinite(bounds[:, 0]) & (bounds[:, 2] > bounds[:, 0])
    lon_low: FloatArray = bounds[keep, 0]
    lon_high: FloatArray = bounds[keep, 2]
    length = lon_high - lon_low
    total = float(length.sum())
    if not total > 0.0:
        msg = "the background polygon has no area inside the frame"
        raise ExpectedRateError(msg)
    defect = abs(total * height / float(polygon.area) - 1.0)
    if defect > 0.05:  # pragma: no cover - invariant: the frame is built to hold the polygon
        msg = f"the strips hold {total * height:.6g} deg^2 of a polygon of {polygon.area:.6g}"
        raise ExpectedRateError(msg)
    out = _Strips(
        row=row[keep].astype(np.int64),
        lon_low=lon_low,
        lon_high=lon_high,
        share=length / total,
        lat_low=lat_low,
        height=height,
        area_defect=defect,
    )
    for array in (out.row, out.lon_low, out.lon_high, out.share, out.lat_low):
        array.setflags(write=False)
    return out


def _background_field(
    frame: _Frame, strips: _Strips, weights: FloatArray, variance: FloatArray
) -> FloatArray:
    """Descendants of parents uniform over the polygon: per variance, a separable sum over strips.

    Every parent uses the east-west scale of its own strip's mid-latitude, as the simulator uses
    the parent's own latitude.
    """
    out = np.zeros((frame.ny, frame.nx), dtype=np.float64)
    lon_edges, lat_edges = frame.lon_edges, frame.lat_edges
    middle = strips.lat_low + strips.height / 2.0
    scale_x = km_per_degree_lon(middle)[strips.row]
    floor = 1e-16 * float(np.max(np.abs(weights), initial=0.0))
    for weight, var in zip(weights, variance, strict=True):
        if abs(weight) <= floor:
            continue
        sigma = math.sqrt(var)
        along_y = _interval_to_cells(
            lat_edges, strips.lat_low, strips.lat_low + strips.height, KM_PER_DEGREE_LAT, sigma
        )
        along_x = _interval_to_cells(lon_edges, strips.lon_low, strips.lon_high, scale_x, sigma)
        out += weight * ((along_y[strips.row] * strips.share[:, None]).T @ along_x)
    return out


def _parent_boxes(
    parents: SmoothedParents, lattice: Lattice, frame: _Frame, per_cell: int
) -> FloatArray:
    """Probability that a smoothed parent lies in each of ``per_cell`` x ``per_cell`` boxes per
    cell: ``[south to north, west to east]``, zero outside the lattice, summing to 1.

    Each box's mass is exact (a product of normal-CDF differences per past event). Only the
    position inside a box is approximated, as uniform, so the error falls as the box squared.
    """
    fine = frame.step / per_cell
    lon = frame.lon_edges[0] + fine * np.arange(frame.nx * per_cell + 1)
    lat = frame.lat_edges[0] + fine * np.arange(frame.ny * per_cell + 1)
    mass = np.zeros((frame.ny * per_cell, frame.nx * per_cell), dtype=np.float64)
    weight = parents.weight / parents.weight.sum()
    for k in range(0, len(weight), _SOURCE_CHUNK):
        rows = slice(k, k + _SOURCE_CHUNK)
        in_x = np.diff(ndtr((lon - parents.longitude[rows, None]) / parents.sigma_deg), axis=1)
        in_y = np.diff(ndtr((lat - parents.latitude[rows, None]) / parents.sigma_deg), axis=1)
        mass += (in_y * weight[rows, None]).T @ in_x
    member = np.zeros((frame.ny, frame.nx), dtype=np.float64)
    for ix, iy in lattice.index_of:
        member[iy - frame.iy0, ix - frame.ix0] = 1.0
    mass *= np.repeat(np.repeat(member, per_cell, axis=0), per_cell, axis=1)
    total = float(mass.sum())
    if not total > 0.0:
        msg = "the smoothed background law has no mass in any lattice cell"
        raise ExpectedRateError(msg)
    out: FloatArray = mass / total
    return out


def _boxes_field(
    frame: _Frame, boxes: FloatArray, weights: FloatArray, variance: FloatArray
) -> FloatArray:
    """Descendants of parents distributed as ``boxes``, uniform inside each: per variance, a sum
    over rows of boxes of a one-dimensional convolution.

    As in :func:`_background_field`, a parent uses the east-west scale of its own row's
    mid-latitude. Along a row, P(box ``k`` to cell ``c``) depends on ``c * per_cell - k`` only.
    """
    out = np.zeros((frame.ny, frame.nx), dtype=np.float64)
    per_cell = boxes.shape[0] // frame.ny
    n_x = boxes.shape[1]
    fine = frame.step / per_cell
    south = frame.lat_edges[0] + fine * np.arange(boxes.shape[0], dtype=np.float64)
    used = np.nonzero(boxes.any(axis=1))[0]
    boxes, south = boxes[used], south[used]
    width = fine * km_per_degree_lon(south + fine / 2.0)[:, None]
    # from a box's western edge to a cell's western edge, in boxes; two margins for differences
    steps = np.arange(-n_x, n_x + per_cell + 1, dtype=np.float64)[None, :]
    first = n_x - 1  # where the convolution holds the first cell
    floor = 1e-16 * float(np.max(np.abs(weights), initial=0.0))
    for weight, var in zip(weights, variance, strict=True):
        if abs(weight) <= floor:
            continue
        sigma = math.sqrt(var)
        below = np.diff(_antiderivative(steps * width, sigma), axis=1) / width
        kernel = below[:, per_cell:] - below[:, :-per_cell]
        along_x = fftconvolve(boxes, kernel, axes=1)[:, first : first + n_x : per_cell]
        along_y = _interval_to_cells(frame.lat_edges, south, south + fine, KM_PER_DEGREE_LAT, sigma)
        out += weight * (along_y.T @ along_x)
    return out


# ---------------------------------------------------------------------------- the calculation
@dataclass(frozen=True)
class _Pass:
    first: FloatArray
    later: FloatArray
    background: FloatArray
    plane_history: float
    plane_background: float
    tables: _Tables


def _history_fields(
    law: TriggeringLaw,
    tables: _Tables,
    frame: _Frame,
    ages: FloatArray,
    sources: SourceTable,
) -> tuple[FloatArray, FloatArray, float]:
    first = np.zeros((frame.ny, frame.nx), dtype=np.float64)
    later = np.zeros_like(first)
    plane = 0.0
    sigma = np.sqrt(tables.variance)
    solver = tables.solver
    horizon = float(solver.mesh[-1])
    excess = sources.magnitude - law.m0
    kappa = sources.weight * law.productivity(excess)
    for value in np.unique(excess):
        members = np.nonzero(excess == value)[0]
        transform = law.mixing_transform(tables.contour, float(value))
        # [nt, nv]: mixing density of generations >= 2 per unit first-generation rate at lag t
        cascade = np.einsum(
            "ik,tik->ti", tables.contour_weight * transform, tables.descendants
        ).real
        direct = law.mixing_density(tables.variance, float(value)) * tables.variance_weight
        for k in range(0, len(members), _WEIGHT_CHUNK):
            rows = members[k : k + _WEIGHT_CHUNK]
            time_weights = solver.source_weights(ages[rows])
            in_window = law.survival(ages[rows]) - law.survival(ages[rows] + horizon)
            scale = kappa[rows, None]
            omega_first = scale * in_window[:, None] * direct[None, :]
            omega_later = scale * (time_weights @ cascade) * tables.variance_weight[None, :]
            plane += float(kappa[rows] @ (in_window + time_weights @ tables.descendants_at_n))
            _deposit(
                frame,
                sources.longitude[rows],
                sources.latitude[rows],
                sigma,
                weights=(omega_first, omega_later),
                out=(first, later),
            )
    return first, later, plane


@dataclass(frozen=True)
class _Problem:
    law: TriggeringLaw
    sources: SourceTable
    ages: FloatArray
    lattice: Lattice
    frame: _Frame
    background: BackgroundParents | SmoothedParents | None
    horizon: float

    def __post_init__(self) -> None:
        if self.law.magnitude_tail is not None and np.any(self.sources.weight != 1.0):
            raise UnsupportedTailError(WEIGHTS_UNDER_A_TAPER)


def _descendant_mixture(
    law: TriggeringLaw, horizon: float, resolution: Resolution, area_km2: float
) -> tuple[FloatArray, FloatArray, float]:
    """All descendants of the in-window background events, wherever the parents are: the weight of
    each variance, the variances, and the whole-plane total."""
    tables = _tables(law, horizon, resolution)
    per_day = law.mu * area_km2
    in_time = tables.solver.window_weights()
    transform = np.tensordot(in_time, tables.descendants, axes=(0, 0))  # [nv, nk]
    density = np.sum((tables.contour_weight * transform).real, axis=1)
    return (
        per_day * density * tables.variance_weight,
        tables.variance,
        per_day * float(in_time @ tables.descendants_at_n),
    )


@lru_cache(maxsize=8)
def _background_part(  # noqa: PLR0917 - a cache key, not an interface
    law: TriggeringLaw,
    horizon: float,
    resolution: Resolution,
    polygon_wkb: bytes,
    area_km2: float,
    frame: _Frame,
) -> tuple[FloatArray, float]:
    """Descendants of uniformly placed background events: the field and its whole-plane total.

    It depends on the fit, the horizon and the region but on no source and no issue time, so a
    schedule of windows issued from one fit computes it once.
    """
    weights, variance, plane = _descendant_mixture(law, horizon, resolution, area_km2)
    strips = _polygon_strips(polygon_wkb, frame, resolution.strips_per_cell)
    field = _background_field(frame, strips, weights, variance)
    field.setflags(write=False)
    return field, plane


def _smoothed_field(
    problem: _Problem,
    parents: SmoothedParents,
    weights: FloatArray,
    variance: FloatArray,
    resolution: Resolution,
) -> FloatArray:
    """Descendants of smoothed parents, extrapolated from two box sizes.

    The error of uniform placement inside a box starts at the box's square, so ``(4 F(h/2) -
    F(h)) / 3`` removes the leading term.
    """
    coarse, fine = (
        _boxes_field(
            problem.frame,
            _parent_boxes(parents, problem.lattice, problem.frame, k),
            weights,
            variance,
        )
        for k in (resolution.parent_boxes_per_cell, 2 * resolution.parent_boxes_per_cell)
    )
    out: FloatArray = (4.0 * fine - coarse) / 3.0
    return out


def _one_pass(problem: _Problem, resolution: Resolution) -> _Pass:
    law, frame, background = problem.law, problem.frame, problem.background
    tables = _tables(law, problem.horizon, resolution)
    first, later, plane_history = _history_fields(law, tables, frame, problem.ages, problem.sources)
    field = np.zeros_like(first)
    plane_background = 0.0
    if isinstance(background, SmoothedParents):  # depends on the issue time: nothing to cache
        weights, variance, plane_background = _descendant_mixture(
            law, problem.horizon, resolution, background.area_km2
        )
        field = _smoothed_field(problem, background, weights, variance, resolution)
    elif background is not None:
        field, plane_background = _background_part(
            law,
            problem.horizon,
            resolution,
            shapely.to_wkb(background.polygon),
            background.area_km2,
            frame,
        )
    return _Pass(first, later, field, plane_history, plane_background, tables)


def _on_lattice(lattice: Lattice, frame: _Frame, field: FloatArray) -> FloatArray:
    out = np.zeros(lattice.n_cells, dtype=np.float64)
    for (ix, iy), cell in lattice.index_of.items():
        out[cell] = field[iy - frame.iy0, ix - frame.ix0]
    return out


def expected_triggered_counts(
    parameters: Mapping[str, float],
    sources: SourceTable,
    lattice: Lattice,
    issue_time: datetime,
    horizon: timedelta,
    *,
    m_ref: float,
    delta_m: float,
    m_max: float | None = None,
    magnitude_tail: MagnitudeLaw | None = None,
    background: BackgroundParents | SmoothedParents | None = None,
    resolution: Resolution | None = None,
    refine: bool = True,
    rtol: float | None = 1.0e-4,
    max_mean_progeny: float | None = None,
    max_horizon_branching_ratio: float | None = None,
) -> ExpectedCounts:
    """Expected triggered events per cell over ``[issue_time, issue_time + horizon)``.

    The mean, over the simulator's randomness and given ``sources``, of the count of
    non-background simulated events of magnitude >= ``m_ref - delta_m / 2`` in each lattice cell:
    all generations descended from ``sources`` and, when ``background`` is given, all generations
    descended from the in-window background events (which the adapter itself does not count).
    The class of ``background`` says where those parents are: :class:`BackgroundParents` is the
    adapter's simulator, :class:`SmoothedParents` the law the issued grid gives the background
    itself (ADR-0087).
    Multiply by the magnitude law's bin probabilities to split it over magnitude bins.

    ``refine`` repeats the calculation at :meth:`Resolution.refined` and returns those values
    with the per-cell change as ``cell_error``; if the change misses ``rtol`` it refines again,
    at most three times in all, and ``diagnostics.resolution`` records where it stopped. ``rtol``
    (``None`` disables it) is enforced on the time discretisation, on the inversion self-check
    and, with ``refine``, on the last change of the lattice total and of the largest cell.
    ``max_mean_progeny`` is a ceiling on ``M(L; n)`` and ``max_horizon_branching_ratio`` one on
    ``n * G(L)``, the mean direct offspring of a simulated event that fall inside the horizon;
    both are declared by the caller, and above either the mean is refused as not forecastable
    instead of being returned (ADR-0077 explains why a ceiling is a registration decision and not
    a constant, and recommends ``max_horizon_branching_ratio=1``).

    ``magnitude_tail`` gives simulated events a tapered magnitude law (ADR-0100) in place of
    ``m_max``; split the counts over magnitude bins with its own ``bin_probabilities``. Source
    weights other than 1 are refused with it: ETAS-I's were derived for magnitudes without a taper.

    A result with a NaN or an infinity in it raises :class:`NonFiniteResultError` for every
    ``rtol``, ``None`` included.

    What ``rtol`` does not cover is the one approximation that is not a resolution setting: from
    the second generation on, east-west distances use the scale of the observed ancestor's
    latitude, where the simulator uses each parent's own (ADR-0077 gives the measured size).
    """
    if horizon <= timedelta(0):
        msg = "horizon must be positive"
        raise ExpectedRateError(msg)
    ceilings = {
        "max_mean_progeny": max_mean_progeny,
        "max_horizon_branching_ratio": max_horizon_branching_ratio,
    }
    for name, ceiling in ceilings.items():
        if ceiling is not None and not math.isfinite(ceiling):
            msg = f"{name} must be finite, got {ceiling}; None declares no ceiling"
            raise ExpectedRateError(msg)
    law = TriggeringLaw.from_fit(
        parameters, m_ref=m_ref, delta_m=delta_m, m_max=m_max, magnitude_tail=magnitude_tail
    )
    ages = sources.ages_days(issue_time)
    horizon_days = horizon / timedelta(days=1)
    base = resolution if resolution is not None else Resolution()
    progeny, _ = mean_progeny(law, horizon_days, nodes_per_efold=base.nodes_per_efold)
    in_horizon = law.branching_ratio * float(1.0 - law.survival(horizon_days))
    if max_mean_progeny is not None and progeny > max_mean_progeny:
        msg = (
            f"one simulated event has {progeny:.4g} expected events within {horizon_days:g} days "
            f"(itself included), above the declared ceiling {max_mean_progeny:g}; branching "
            f"ratio {law.branching_ratio:.4g}"
        )
        raise NotForecastableError(msg)
    if max_horizon_branching_ratio is not None and in_horizon > max_horizon_branching_ratio:
        msg = (
            f"one simulated event has {in_horizon:.4g} expected direct offspring within "
            f"{horizon_days:g} days, above the declared ceiling {max_horizon_branching_ratio:g}; "
            f"branching ratio {law.branching_ratio:.4g}"
        )
        raise NotForecastableError(msg)
    placement = {BackgroundParents: "uniform", SmoothedParents: "smoothed"}.get(type(background))
    frame = _frame(
        lattice, background.polygon if isinstance(background, BackgroundParents) else None
    )
    problem = _Problem(law, sources, ages, lattice, frame, background, horizon_days)
    final = _one_pass(problem, base)
    parts = [_on_lattice(lattice, frame, f) for f in (final.first, final.later, final.background)]
    triggered = parts[0] + parts[1] + parts[2]
    _require_finite(triggered, final)
    used = base
    cell_error: FloatArray | None = None
    total_change: float | None = None
    max_change: float | None = None
    for _ in range(_MAX_REFINEMENTS if refine else 0):
        before = triggered
        used = used.refined()
        final = _one_pass(problem, used)
        parts = [
            _on_lattice(lattice, frame, f) for f in (final.first, final.later, final.background)
        ]
        triggered = parts[0] + parts[1] + parts[2]
        _require_finite(triggered, final)
        cell_error = np.abs(triggered - before)
        total = float(triggered.sum())
        total_change = abs(total - float(before.sum())) / total if total > 0.0 else 0.0
        max_change = float(cell_error.max())
        largest = float(triggered.max(initial=0.0))
        if rtol is None or (total_change <= rtol and max_change <= rtol * largest):
            break
    tables = final.tables
    diagnostics = ExpectedDiagnostics(
        n_sources=len(sources),
        horizon_days=horizon_days,
        alpha=law.alpha,
        beta=law.beta,
        m_max_upper=None if law.x_max is None else law.m0 + law.x_max,
        branching_ratio=law.branching_ratio,
        horizon_branching_ratio=in_horizon,
        mean_progeny=progeny,
        growth_rate_per_day=law.growth_rate(),
        productivity_tail_index=law.productivity_tail_index,
        plane_total_history=final.plane_history,
        plane_total_background=final.plane_background,
        lattice_total_first_generation=float(parts[0].sum()),
        lattice_total_later_generations=float(parts[1].sum()),
        lattice_total_background_descendants=float(parts[2].sum()),
        time_relative_error=tables.time_relative_error,
        transform_relative_defect=tables.transform_relative_defect,
        refinement_relative_total_change=total_change,
        refinement_max_cell_change=max_change,
        resolution=used,
        background_parents=placement,
        magnitude_tail=None if magnitude_tail is None else magnitude_tail.canonical_json(),
        regional_tail_index=law.regional_tail_index,
        largest_source_magnitude=sources.largest_magnitude,
        branching_share_above_largest_source=(
            law.branching_share_above(sources.largest_magnitude)
            if sources.largest_magnitude is not None
            else None
        ),
    )
    if rtol is not None:
        _enforce(diagnostics, triggered, rtol)
    if placement == "smoothed":
        _require_non_negative(parts[2])
    return ExpectedCounts(
        triggered=triggered,
        first_generation=parts[0],
        later_generations=parts[1],
        background_descendants=parts[2],
        cell_error=cell_error,
        diagnostics=diagnostics,
    )


def _require_non_negative(background: FloatArray) -> None:
    """The extrapolation in :func:`_smoothed_field` can undershoot zero where the smoothing is much
    narrower than a box. The adapter would turn such a cell into zero events without a word."""
    lowest, largest = float(background.min(initial=0.0)), float(background.max(initial=0.0))
    if lowest < -1.0e-12 * largest:
        msg = (
            f"a cell expects {lowest:.3g} descendants of smoothed background parents; the boxes "
            "may be too coarse for this sigma_deg (Resolution.parent_boxes_per_cell), or the "
            "round-off of the inversion shows (Resolution.talbot_nodes)"
        )
        raise ToleranceError(msg)


def _require_finite(triggered: FloatArray, final: _Pass) -> None:
    """A NaN never leaves this module: a caller that masks non-finite cells would issue zeros."""
    values = {
        "plane total, history": final.plane_history,
        "plane total, background": final.plane_background,
        "time discretisation": final.tables.time_relative_error,
        "inversion self-check": final.tables.transform_relative_defect,
    }
    bad = [name for name, value in values.items() if not math.isfinite(value)]
    n_cells = int(np.sum(~np.isfinite(triggered)))
    if n_cells or bad:
        msg = (
            f"the expected-count calculation is not finite in {n_cells} of {len(triggered)} "
            f"cells (also not finite: {bad or 'nothing else'}); nothing is returned"
        )
        raise NonFiniteResultError(msg)


def _enforce(diagnostics: ExpectedDiagnostics, triggered: FloatArray, rtol: float) -> None:
    largest = float(triggered.max(initial=0.0))
    checks = {
        "time discretisation": diagnostics.time_relative_error,
        "inversion self-check": diagnostics.transform_relative_defect,
        "lattice total under refinement": diagnostics.refinement_relative_total_change or 0.0,
        "largest cell under refinement": (
            (diagnostics.refinement_max_cell_change or 0.0) / largest if largest > 0.0 else 0.0
        ),
    }
    failed = {name: value for name, value in checks.items() if not (value <= rtol)}
    if failed:
        msg = f"expected-count calculation missed rtol={rtol:g}: {failed}"
        raise ToleranceError(msg)

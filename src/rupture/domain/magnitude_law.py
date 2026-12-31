"""Magnitude laws above a lower edge: unbounded, truncated or tapered Gutenberg-Richter.

The law only. It knows no region, no paper and no fit; :mod:`rupture.domain.magnitude_tail` says
which law a region gets (ADR-0080).
"""

from __future__ import annotations

import math
from typing import Literal

import numpy as np
import numpy.typing as npt
from pydantic import Field, model_validator

from rupture.domain.common import RuptureModel

FloatArray = npt.NDArray[np.float64]

MOMENT_EXPONENT = 1.5
"""Seismic moment scales as 10**(1.5 m); the additive constant cancels in every expression here."""

_SIMPSON_INTERVALS = 20_000
_TAIL_REACH = 2.5  # magnitude units above the largest corner where the taper is exp(-10**3.75)


class TaperComponent(RuptureModel):
    weight: float = Field(gt=0.0, le=1.0)
    corner: float


class MagnitudeLaw(RuptureModel):
    """A magnitude law above ``m_lower``: Gutenberg-Richter times an upper-tail modification.

    ``unbounded``  S(m) = exp(-beta (m - m_lower)).
    ``truncated``  the same law conditioned on m <= ``m_max`` (``m_max`` is the upper bound of the
                   continuous law, i.e. what ``MizrahiETAS`` calls ``m_max + delta_m / 2``).
    ``tapered``    S(m) = exp(-beta x) * sum_c w_c exp(e_c - e_c 10**(1.5 x)), x = m - m_lower,
                   e_c = 10**(1.5 (m_lower - corner_c)): a mixture of tapered Gutenberg-Richter
                   laws sharing one ``beta``. One component is the usual form.

    ``beta`` and ``m_lower`` are arguments of every method, not fields, because they belong to a
    fit and the law must be usable with any fit of the region.
    """

    label: str
    kind: Literal["unbounded", "truncated", "tapered"]
    m_max: float | None = None
    components: tuple[TaperComponent, ...] = ()

    @model_validator(mode="after")
    def _consistent(self) -> MagnitudeLaw:
        if (self.kind == "truncated") != (self.m_max is not None):
            msg = "m_max is required for a truncated law and forbidden otherwise"
            raise ValueError(msg)
        if (self.kind == "tapered") != bool(self.components):
            msg = "components are required for a tapered law and forbidden otherwise"
            raise ValueError(msg)
        if self.components and not math.isclose(
            sum(c.weight for c in self.components), 1.0, abs_tol=1e-9
        ):
            msg = "taper weights must sum to 1"
            raise ValueError(msg)
        return self

    # ------------------------------------------------------------------ the law itself
    def _taper(self, x: FloatArray, m_lower: float) -> FloatArray:
        """The factor multiplying the Gutenberg-Richter survival at ``m_lower + x`` (tapered)."""
        out = np.zeros_like(x)
        growth = np.power(10.0, MOMENT_EXPONENT * x)
        for c in self.components:
            eps = 10.0 ** (MOMENT_EXPONENT * (m_lower - c.corner))
            out += c.weight * np.exp(eps * (1.0 - growth))
        return out

    def _taper_hazard(self, x: FloatArray, m_lower: float) -> FloatArray:
        """``-d ln(taper)/dx``: each component's own rate, weighted by its share of the taper.

        The shares are formed from logarithms because the taper itself underflows to zero about
        1.9 magnitude units above the largest corner.
        """
        growth = np.power(10.0, MOMENT_EXPONENT * x)
        eps = np.asarray(
            [10.0 ** (MOMENT_EXPONENT * (m_lower - c.corner)) for c in self.components]
        )
        log_part = np.log([c.weight for c in self.components])[:, None] + np.outer(
            eps, 1.0 - growth
        )
        share = np.exp(log_part - log_part.max(axis=0))
        rate = np.outer(eps, growth) * MOMENT_EXPONENT * math.log(10.0)
        return np.asarray((share * rate).sum(axis=0) / share.sum(axis=0), dtype=np.float64)

    def _span(self, m_lower: float) -> float:
        if self.m_max is None:  # pragma: no cover - guarded by the validator
            msg = "not a truncated law"
            raise ValueError(msg)
        span = self.m_max - m_lower
        if span <= 0.0:
            msg = f"m_max {self.m_max} is not above m_lower {m_lower}"
            raise ValueError(msg)
        return span

    def survival(self, magnitude: npt.ArrayLike, *, beta: float, m_lower: float) -> FloatArray:
        """P(M >= magnitude | M >= m_lower). Magnitudes below ``m_lower`` return 1.

        A tapered law is positive everywhere, but about 1.9 units above its largest corner the
        value is too small for a double and comes back as 0.
        """
        x = np.maximum(np.asarray(magnitude, dtype=np.float64) - m_lower, 0.0)
        gr = np.exp(-beta * x)
        if self.kind == "unbounded":
            return np.asarray(gr, dtype=np.float64)
        if self.kind == "truncated":
            floor = math.exp(-beta * self._span(m_lower))
            return np.asarray(np.clip((gr - floor) / (1.0 - floor), 0.0, 1.0), dtype=np.float64)
        return np.asarray(gr * self._taper(x, m_lower), dtype=np.float64)

    def bin_probabilities(
        self, edges: tuple[float, ...], *, beta: float, m_lower: float
    ) -> FloatArray:
        """Mass of each bin ``[edge_j, edge_j+1)`` given M >= m_lower; the last bin is open.

        Same convention as ``gr_bin_probabilities`` in the ETAS adapter, which this reproduces
        for the unbounded and truncated laws.
        """
        s = self.survival(np.asarray(edges, dtype=np.float64), beta=beta, m_lower=m_lower)
        return np.asarray(s - np.append(s[1:], 0.0), dtype=np.float64)

    def binned_cdf(
        self, centres: npt.ArrayLike, *, beta: float, m_lower: float, bin_width: float
    ) -> FloatArray:
        """Cumulative probability of contiguous bins centred at ``centres``; the last one is 1.

        The first bin must start at ``m_lower``. Everything above the last bin is put in it, so
        choose the last centre where the survival function is already negligible. This is the
        row ``etas.simulation`` accepts as ``mfd_zones`` (one zone): the package's own way of
        being handed a magnitude law, which is how a tapered law reaches a simulated
        continuation without changing the package.
        """
        c = np.asarray(centres, dtype=np.float64)
        if c.ndim != 1 or c.size < 2 or bin_width <= 0.0:
            msg = "need at least two bin centres and a positive bin width"
            raise ValueError(msg)
        if not np.allclose(np.diff(c), bin_width, rtol=0.0, atol=1e-9):
            msg = "bin centres must be ascending and one bin width apart"
            raise ValueError(msg)
        if abs(float(c[0]) - bin_width / 2.0 - m_lower) > 1e-9:
            msg = "the first bin must start at m_lower"
            raise ValueError(msg)
        upper_edges = c[:-1] + bin_width / 2.0
        below = 1.0 - self.survival(upper_edges, beta=beta, m_lower=m_lower)
        return np.asarray(np.append(below, 1.0), dtype=np.float64)

    def admits(self, magnitude: float) -> bool:
        """False only when the law gives ``magnitude`` zero probability (above a hard bound)."""
        return self.m_max is None or magnitude <= self.m_max

    # ------------------------------------------------------------------ the taper, for ETAS code
    # In the excess ``x = m - m_lower``. Logarithms throughout: the survival function itself
    # underflows about 1.9 units above the largest corner.
    def require_taper_above(self, m_lower: float) -> None:
        """Refuse anything but a taper whose every corner lies above ``m_lower``, within reach."""
        if self.kind != "tapered":
            msg = f"law {self.label!r} is {self.kind}, not a taper"
            raise ValueError(msg)
        low = [c.corner for c in self.components if not 0.0 < c.corner - m_lower <= 100.0]
        if low:
            msg = (
                f"corner(s) {low} of law {self.label!r} must be above {m_lower:g} and at most 100 "
                "units above it; for no taper at all use the unbounded law"
            )
            raise ValueError(msg)

    def exponent(self, excess: npt.ArrayLike, *, beta: float, m_lower: float) -> FloatArray:
        """``-ln P(M >= m_lower + excess)`` of a taper; it grows without bound."""
        x = np.asarray(excess, dtype=np.float64)
        eps = 10.0 ** (
            MOMENT_EXPONENT * (m_lower - np.asarray([c.corner for c in self.components]))
        )
        # expm1, not a difference of powers: near x = 0 the two terms agree to many digits
        growth = np.expm1(MOMENT_EXPONENT * math.log(10.0) * x)
        logs = np.log([c.weight for c in self.components]) - growth[..., None] * eps
        largest = logs.max(axis=-1)
        rest = np.log(np.exp(logs - largest[..., None]).sum(axis=-1))
        return np.asarray(beta * x - largest - rest, dtype=np.float64)

    def hazard(self, excess: npt.ArrayLike, *, beta: float, m_lower: float) -> FloatArray:
        """The derivative of :meth:`exponent`: density over survival function."""
        x = np.asarray(excess, dtype=np.float64)
        return np.asarray(
            beta + self._taper_hazard(x.ravel(), m_lower).reshape(x.shape), dtype=np.float64
        )

    def excess_at(self, exponent: npt.ArrayLike, *, beta: float, m_lower: float) -> FloatArray:
        """The inverse of :meth:`exponent`, by bisection to the last digit or so."""
        target = np.asarray(exponent, dtype=np.float64)
        # The taper only adds to beta * x. The second bound is far beyond any use and keeps the
        # powers of ten finite where beta is small.
        furthest = max(c.corner for c in self.components) - m_lower + 100.0
        low, high = np.zeros_like(target), np.minimum(target / beta, furthest)
        for _ in range(64):
            middle = 0.5 * (low + high)
            above = self.exponent(middle, beta=beta, m_lower=m_lower) > target
            low, high = np.where(above, low, middle), np.where(above, middle, high)
        return np.asarray(0.5 * (low + high), dtype=np.float64)

    def taper_key(self) -> tuple[tuple[float, float], ...]:
        """(corner, weight) pairs in order of corner: the same for one taper however written."""
        weights: dict[float, float] = {}
        for c in sorted(self.components, key=lambda c: (c.corner, c.weight)):
            weights[c.corner] = weights.get(c.corner, 0.0) + c.weight
        return tuple(weights.items())

    def describe(self) -> str:
        """The law in a few words, for a record or a note."""
        if self.kind == "tapered":
            parts = ", ".join(f"{c.corner:g} ({c.weight:.4f})" for c in self.components)
            return f"{self.label}: tapered, corner (weight) {parts}"
        return f"{self.label}: {self.kind}" + ("" if self.m_max is None else f" at {self.m_max:g}")

    # ------------------------------------------------------------------ what it does to ETAS
    def productivity_factor(self, alpha: float, *, beta: float, m_lower: float) -> float:
        """E[exp(alpha (M - m_lower))] under the law; ``inf`` where it diverges.

        The ETAS branching ratio is this expectation times a constant that depends on the
        triggering kernel and not on the magnitude law, so the ratio of two branching ratios is
        the ratio of two of these.
        """
        if self.kind == "unbounded":
            return beta / (beta - alpha) if alpha < beta else math.inf
        if self.kind == "truncated":
            span = self._span(m_lower)
            rate = beta - alpha
            integral = span if rate == 0.0 else -math.expm1(-rate * span) / rate
            return beta * integral / -math.expm1(-beta * span)
        reach = max(max(c.corner for c in self.components) - m_lower, 0.0) + _TAIL_REACH
        x = np.linspace(0.0, reach, _SIMPSON_INTERVALS + 1)
        y = np.exp((alpha - beta) * x) * self._taper(x, m_lower)
        # E = 1 + alpha * integral of exp(alpha x) S(x), by parts; composite Simpson.
        simpson = (y[0] + y[-1] + 4.0 * y[1:-1:2].sum() + 2.0 * y[2:-1:2].sum()) * (x[1] / 3.0)
        return 1.0 + alpha * float(simpson)

    def branching_ratio(
        self, alpha: float, *, beta: float, m_lower: float, unbounded_branching_ratio: float
    ) -> float:
        """The branching ratio under this law, from one computed under the unbounded law.

        Arithmetic on stored fit parameters; no refit. Requires ``alpha < beta``, without which
        the unbounded ratio it starts from does not exist.
        """
        if alpha >= beta:
            msg = "alpha >= beta: the unbounded branching ratio is undefined, nothing to rescale"
            raise ValueError(msg)
        unbounded = beta / (beta - alpha)
        factor = self.productivity_factor(alpha, beta=beta, m_lower=m_lower)
        return unbounded_branching_ratio * factor / unbounded

    def sample(
        self,
        n: int,
        *,
        beta: float,
        m_lower: float,
        rng: np.random.Generator | np.random.RandomState,
    ) -> FloatArray:
        """``n`` continuous magnitudes from the law."""
        if self.kind == "truncated":
            norm = -math.expm1(-beta * self._span(m_lower))
            return np.asarray(m_lower - np.log1p(-norm * rng.uniform(size=n)) / beta)
        gr = m_lower + rng.exponential(size=n) / beta
        if self.kind == "unbounded":
            return np.asarray(gr, dtype=np.float64)
        # A tapered Pareto variable is the smaller of a Pareto draw and an exponential draw in
        # moment: the product of their survival functions is the tapered survival function.
        cuts = np.cumsum([c.weight for c in self.components])
        which = np.minimum(np.searchsorted(cuts, rng.uniform(size=n)), len(cuts) - 1)
        corners = np.asarray([c.corner for c in self.components], dtype=np.float64)[which]
        eps = np.power(10.0, MOMENT_EXPONENT * (m_lower - corners))
        moment_draw = m_lower + np.log10(1.0 + rng.exponential(size=n) / eps) / MOMENT_EXPONENT
        return np.asarray(np.minimum(gr, moment_draw), dtype=np.float64)

    def refit_beta(self, magnitudes: npt.ArrayLike, *, m_lower: float) -> float:
        """Maximum-likelihood ``beta`` of continuous magnitudes >= ``m_lower`` under this law.

        ``beta`` is the only parameter of an ETAS fit the tail law touches (ADR-0080, "Existing
        fits need no refit"). Magnitude binning is ignored, so compare the result with its own
        unbounded value on the same magnitudes, not with a binned estimate.
        """
        x = np.asarray(magnitudes, dtype=np.float64) - m_lower
        if x.size == 0 or np.any(x < 0.0) or not float(x.mean()) > 0.0:
            msg = "need magnitudes at or above m_lower, not all equal to it"
            raise ValueError(msg)
        mean = float(x.mean())
        if self.kind == "unbounded":
            return 1.0 / mean
        if self.kind == "truncated":
            span = self._span(m_lower)
            if float(x.max()) > span:
                msg = "a magnitude lies above m_max: the truncated law gives it zero probability"
                raise ValueError(msg)

            def score(beta: float) -> float:
                return 1.0 / beta - span / math.expm1(beta * span) - mean
        else:
            hazard = self._taper_hazard(x, m_lower)

            def score(beta: float) -> float:
                return float(np.mean(1.0 / (beta + hazard))) - mean

        lo, hi = 1e-6, 1.0 / mean  # the score falls with beta and is <= 0 at the unbounded MLE
        if score(lo) <= 0.0:
            msg = "no positive beta maximises the likelihood under this law"
            raise ValueError(msg)
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            if score(mid) > 0.0:
                lo = mid
            else:
                hi = mid
        return 0.5 * (lo + hi)

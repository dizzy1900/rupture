"""SYNTHETIC count laws: Bed I exactly, by recursion, and Bed I-U by simulation.

A window holds a Poisson number of roots. Each root draws a magnitude excess ``x`` from an
exponential law with rate ``beta`` truncated at ``cap`` and contributes a Poisson number of target
events with mean ``K exp(alpha x)``; roots are not counted. That is one generation of offspring,
independent windows, no space and no fitted parameter.

Every law used in stage 1, the same-mean alternatives included, is a compound Poisson law, so one
recursion computes them all: with ``h(j)`` the intensity of clusters of ``j`` events,
``p(0) = exp(-sum h)`` and ``n p(n) = sum_j j h(j) p(n - j)``. Adding an independent Poisson
count of mean ``mu`` adds ``mu`` to ``h(1)``.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import lru_cache

import numpy as np
from numpy.typing import NDArray
from scipy.special import gammaln

IntArray = NDArray[np.int64]
FloatArray = NDArray[np.float64]

QUADRATURE_NODES = 400
TAIL = 1e-12
_MAX_COUNT = 8192


@dataclass(frozen=True, slots=True)
class YieldLaw:
    """Target events contributed by one root, mean ``mean_yield``."""

    alpha: float
    beta: float
    cap: float | None
    mean_yield: float

    def moment(self, s: float) -> float:
        """``E[exp(s x)]`` over the (truncated) magnitude excess."""
        if self.cap is None:
            return self.beta / (self.beta - s) if s < self.beta else math.inf
        gap = self.beta - s
        top = self.cap if gap == 0 else -math.expm1(-gap * self.cap) / gap
        return self.beta * top / -math.expm1(-self.beta * self.cap)

    @property
    def multiplier(self) -> float:
        """``K``, set so that the mean yield is ``mean_yield``."""
        return self.mean_yield / self.moment(self.alpha)

    @property
    def variance_over_mean(self) -> float:
        """Of a window count with this yield, at any number of roots."""
        return 1.0 + self.multiplier * self.moment(2 * self.alpha) / self.moment(self.alpha)

    def scaled(self, factor: float) -> YieldLaw:
        return replace(self, mean_yield=self.mean_yield * factor)


@lru_cache(maxsize=64)
def yield_pmf(law: YieldLaw, length: int, nodes: int = QUADRATURE_NODES) -> FloatArray:
    """``P(yield = n)`` for ``n < length``, by Gauss-Legendre quadrature over the excess."""
    if law.cap is None:
        msg = "an uncapped law has no finite table; simulate it"
        raise ValueError(msg)
    x, w = np.polynomial.legendre.leggauss(nodes)
    x = 0.5 * law.cap * (x + 1.0)
    density = law.beta * np.exp(-law.beta * x) / -math.expm1(-law.beta * law.cap)
    weights = 0.5 * law.cap * w * density
    log_mean = math.log(law.multiplier) + law.alpha * x
    n = np.arange(length, dtype=np.float64)
    out = np.zeros(length)
    for weight, value in zip(weights, log_mean, strict=True):
        out += weight * np.exp(n * value - math.exp(value) - gammaln(n + 1.0))
    return out


@dataclass(frozen=True, slots=True)
class CountLaw:
    """Clusters at rate ``roots``, arriving ``group`` at a time, plus ``poisson`` single events."""

    yields: YieldLaw
    roots: float
    group: int = 1
    poisson: float = 0.0

    @property
    def mean(self) -> float:
        return self.roots * self.yields.mean_yield + self.poisson

    def scaled_k(self, k: float) -> CountLaw:
        """Immigrant intensity times ``k``, clusters intact."""
        return replace(self, roots=self.roots * k, poisson=self.poisson * k)

    def half_clustered(self) -> CountLaw:
        """Half the clusters, and the other half of the mean as single events."""
        return replace(self, roots=self.roots / 2, poisson=self.poisson + self._clustered / 2)

    def poisson_same_mean(self) -> CountLaw:
        return replace(self, roots=0.0, poisson=self.mean)

    def grouped(self, c: int) -> CountLaw:
        """Roots arriving ``c`` at a time, at ``1/c`` of the rate."""
        return replace(self, group=self.group * c)

    def doubled_yield(self) -> CountLaw:
        """Half the roots with twice the yield."""
        return replace(self, yields=self.yields.scaled(2.0), roots=self.roots / 2)

    @property
    def _clustered(self) -> float:
        return self.roots * self.yields.mean_yield


def law_of_mean(yields: YieldLaw, mean: float) -> CountLaw:
    return CountLaw(yields=yields, roots=mean / yields.mean_yield)


@lru_cache(maxsize=16)
def _cluster_sizes(yields: YieldLaw, group: int) -> FloatArray:
    single = yield_pmf(yields, _MAX_COUNT)
    sizes = single
    for _ in range(group - 1):
        sizes = np.convolve(sizes, single)[:_MAX_COUNT]
    return sizes


@lru_cache(maxsize=8192)
def count_pmf(law: CountLaw) -> FloatArray:
    """The window count's distribution, tabulated until the upper tail is below ``TAIL``.

    The remainder is put on the last value and the table renormalised.
    """
    intensity = np.zeros(_MAX_COUNT)
    if law.roots > 0:
        intensity += law.roots / law.group * _cluster_sizes(law.yields, law.group)
    intensity[1] += law.poisson
    intensity[0] = 0.0
    weighted = (intensity * np.arange(_MAX_COUNT))[::-1]
    pmf = np.zeros(_MAX_COUNT)
    pmf[0] = math.exp(-float(intensity.sum()))
    total = float(pmf[0])
    for n in range(1, _MAX_COUNT):
        pmf[n] = np.dot(weighted[_MAX_COUNT - 1 - n : _MAX_COUNT - 1], pmf[:n]) / n
        total += float(pmf[n])
        if 1.0 - total < TAIL:
            table = pmf[: n + 1].copy()
            table[n] += max(0.0, 1.0 - total)
            table /= table.sum()
            table.setflags(write=False)
            return table
    msg = f"{law} still has {1.0 - total:.3g} of its mass beyond {_MAX_COUNT} events"
    raise ValueError(msg)


@lru_cache(maxsize=8192)
def _cdf(law: CountLaw) -> FloatArray:
    cdf = np.cumsum(count_pmf(law))
    cdf[-1] = 1.0
    return cdf


@dataclass(frozen=True, slots=True)
class ScheduleLaw:
    """One count law per window. Windows are independent."""

    windows: tuple[CountLaw, ...]

    def altered(self, change: Callable[[CountLaw], CountLaw]) -> ScheduleLaw:
        """The same change of law in every window."""
        return ScheduleLaw(tuple(change(law) for law in self.windows))

    def scaled_k(self, k: float) -> ScheduleLaw:
        return self.altered(lambda law: law.scaled_k(k))

    def runs(self) -> list[tuple[CountLaw, int, int]]:
        """Maximal runs of windows with the same law, as ``(law, start, stop)``."""
        out: list[tuple[CountLaw, int, int]] = []
        for w, law in enumerate(self.windows):
            if out and out[-1][0] == law:
                out[-1] = (law, out[-1][1], w + 1)
            else:
                out.append((law, w, w + 1))
        return out

    def draw(self, n_schedules: int, rng: np.random.Generator) -> IntArray:
        """Exact schedules, ``(n_schedules, W)``, by inverting each window's cdf."""
        uniforms = rng.random((n_schedules, len(self.windows)))
        counts = np.empty(uniforms.shape, dtype=np.int64)
        for law, start, stop in self.runs():
            counts[:, start:stop] = np.searchsorted(_cdf(law), uniforms[:, start:stop], "right")
        return counts

    def reference_histogram(self, size: int, rng: np.random.Generator) -> IntArray:
        """``size`` independent draws of every window, as ``(W, n)`` counts of counts."""
        tables = [count_pmf(law) for law, _, _ in self.runs()]
        out = np.zeros((len(self.windows), max(t.size for t in tables)), dtype=np.int64)
        for (_, start, stop), table in zip(self.runs(), tables, strict=True):
            out[start:stop, : table.size] = rng.multinomial(size, table, size=stop - start)
        return out


def simulate_counts(
    yields: YieldLaw, mean: float, n_windows: int, rng: np.random.Generator
) -> IntArray:
    """Window counts root by root: the only route for an uncapped law, a check on a capped one."""
    roots = rng.poisson(mean / yields.mean_yield, size=n_windows)
    total = int(roots.sum())
    if yields.cap is None:
        excess = rng.exponential(1.0 / yields.beta, size=total)
    else:
        kept = -math.expm1(-yields.beta * yields.cap)
        excess = -np.log1p(-kept * rng.random(total)) / yields.beta
    offspring = rng.poisson(yields.multiplier * np.exp(yields.alpha * excess))
    running = np.concatenate([[0], np.cumsum(offspring, dtype=np.int64)])
    ends = np.cumsum(roots)
    return np.asarray(running[ends] - running[ends - roots], dtype=np.int64)

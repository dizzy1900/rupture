"""Plain models told what the network is told: ETAS and its kin with a prior. SYNTHETIC.

``experiments/_pretrained-network/plan.md`` section 2 declares them (ADR-0113, proposed). They are
the opponents of the network, so they have to be strong. Each has the two methods of
:class:`rupture.pipelines.practice_worlds.Model`.

**The family.** Six numbers: ``ln background``, ``ln branching``, ``alpha``, ``ln c``,
``ln(p - 1)``, ``s``, where ``c`` of an event of size ``m`` is ``c 10**(s (m - 2.5))``, at most 10
days. With ``s`` held at 0 it is ETAS (:class:`EtasPrior`); with all six, :class:`FormPrior`.

**The prior.** Most training laws are not in the family. So the prior is the spread of the members
that fit 300 training laws best, as a mixture of Gaussians. ``python -m
rupture.pipelines.etas_prior build --out FILE`` makes it from seeds alone.

**The forecast.** The density of the next wait is the average, over draws from the posterior, of
the density each draw gives. A draw that expected an event by now loses weight while none comes.
"""

from __future__ import annotations

import argparse
import functools
import json
import math
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, ClassVar

import numpy as np
from scipy.special import digamma, gammaln, ndtri
from scipy.stats import chi2, qmc

from rupture.pipelines.practice_entrants import (
    HALF_LIVES,
    STRENGTHS,
    Adaptive,
    Etas,
    EtasFit,
)
from rupture.pipelines.practice_worlds import (
    ABOVE,
    BINS,
    EDGES,
    LABEL,
    MODES,
    SHARES,
    STATEMENT,
    TEST_EVENTS,
    WIDTHS,
    Catalogue,
    Decaying,
    FloatArray,
    IntArray,
    World,
    bins_of,
    sweep,
)
from rupture.pipelines.pretrained_worlds import PRIOR, UPTO, Law, generator, random_law, simulate

FILE = Path(__file__).with_suffix(".json")
NAMES = ("ln background", "ln branching", "alpha", "ln c", "ln(p-1)", "s")
FAMILIES = {"etas": 5, "form": 6}
LENGTHS = {125: 16, 500: 10, 2000: 4}
"""Training events the prior is made for, and how many catalogues of a law are fitted together."""
LAWS, FURTHER, MOST_PARTS = 300, 100, 10
LOWEST = np.array([-9.0, -5.0, -0.5, math.log(1e-4), math.log(0.01), -0.5])
HIGHEST = np.array([3.0, 3.0, 3.0, math.log(10.0), math.log(3.0), 2.0])
"""Where the best member of the family for a law is looked for. The prior itself has no edge."""
WIDE = np.array([12.0, 12.0, 12.0, 14.0, 7.0, 12.0])
"""Beyond these sizes a number acts as if it were here, so that no exponential overflows."""
POOL, DRAWS, TAIL = 512, 160, 6.0
"""Draws tried, draws kept, and the degrees of freedom of the Student laws they are tried from."""
ROUNDS, ENOUGH, REFIT_BELOW = 6, 200.0, 48.0
"""At most so many rounds of trying, until so many draws' worth; and when to begin anew."""
TOGETHER, PAIRS = 80, 150
"""``reacting-prior``: draws of the law, and how many pairs of a draw and a setting answer."""

# The sum of exponentials of ``practice_worlds.MODES`` with a step of 1 in place of 0.5: 29 rates,
# and the decay is still right within 0.4 %.
COARSE: FloatArray = np.exp(np.arange(math.log(1e-7), math.log(3e5), 1.0))
LOG_COARSE: FloatArray = np.log(COARSE)
UNTIL_EDGE: FloatArray = -np.expm1(-np.outer(COARSE, EDGES)) / COARSE[:, None]


def log_sum(log: FloatArray) -> FloatArray:
    """Log of the sum of exponentials along the last axis; scipy's is ten times as slow."""
    top = log.max(axis=-1, keepdims=True)
    return np.asarray(top[..., 0] + np.log(np.exp(log - top).sum(axis=-1)))


# ------------------------------------------------------------------------------- the likelihood
def kernels(x: FloatArray, bins: IntArray | None = None) -> tuple[FloatArray, FloatArray]:
    """Background, and the amount of each mode that an event of each bin adds; one row a law."""
    x = np.clip(np.pad(x, ((0, 0), (0, 6 - x.shape[1]))), -WIDE, WIDE)
    above = ABOVE if bins is None else ABOVE[bins]
    less = np.exp(x[:, 4])[:, None]  # p - 1
    log_c = np.minimum(x[:, 3:4] + math.log(10.0) * x[:, 5:] * above, math.log(10.0))
    size = x[:, 1:2] + x[:, 2:3] * above - np.log(np.exp(x[:, 2:3] * ABOVE) @ SHARES)[:, None]
    mode = (1.0 + less) * LOG_COARSE + x[:, 4:5] - gammaln(1.0 + less)
    log = (size + less * log_c)[:, :, None] + mode[:, None, :] - np.exp(log_c)[:, :, None] * COARSE
    return np.exp(x[:, 0]), np.exp(log.astype(np.float32))


class Sums:
    """Everything a likelihood from day 0 needs of one catalogue, or of several fitted together.

    ``rows`` holds, just before each event, the decayed count of earlier events by magnitude bin
    and mode: for the bins that occur, in order of appearance. A law's rates are then one product.
    """

    def __init__(self, catalogues: Sequence[tuple[FloatArray, IntArray]]) -> None:
        every = np.concatenate([bins for _, bins in catalogues])
        seen, first = np.unique(every, return_index=True)
        self.bins: IntArray = seen[np.argsort(first)]
        place = np.zeros(BINS, dtype=np.int64)
        place[self.bins] = np.arange(self.bins.size)
        self.rows = np.empty((every.size, self.bins.size * COARSE.size), dtype=np.float32)
        self.whole, self.days, i = np.zeros((self.bins.size, COARSE.size)), 0.0, 0
        for times, bins in catalogues:
            self.state = np.zeros_like(self.whole)
            fade = np.exp(-np.outer(np.diff(times, prepend=0.0), COARSE))
            for j, k in enumerate(place[bins].tolist()):
                self.state *= fade[j]
                self.rows[i] = self.state.ravel()
                self.state[k] += 1.0
                i += 1
            count = np.bincount(place[bins], minlength=self.bins.size)
            self.whole += (count[:, None] - self.state) / COARSE
            self.days += float(times[-1])

    def log_likelihood(self, x: FloatArray) -> FloatArray:
        out = []
        for part in np.split(x, range(256, x.shape[0], 256)):
            mu, jumps = kernels(part, self.bins)
            flat = jumps.reshape(part.shape[0], -1)
            rate = self.rows @ flat.T + mu.astype(np.float32)
            log = np.log(rate, out=rate).sum(axis=0, dtype=np.float64)
            out.append(log - mu * self.days - flat @ self.whole.ravel())
        return np.concatenate(out)

    def slopes(self, x: FloatArray) -> tuple[float, FloatArray, FloatArray]:
        """The log-likelihood of one law, its slopes, and its curvature (the part that is sure)."""
        mu_all, jumps = kernels(x[None], self.bins)
        mu, jump = float(mu_all[0]), jumps[0].astype(np.float64)
        full = np.clip(np.pad(x, (0, 6 - x.size)), -WIDE, WIDE)
        less, above = math.exp(full[4]), ABOVE[self.bins]
        each = SHARES * np.exp(full[2] * ABOVE)
        log_c = full[3] + math.log(10.0) * full[5] * above
        free = log_c < math.log(10.0)
        log_c = np.minimum(log_c, math.log(10.0))
        by_c = (less - np.outer(np.exp(log_c), COARSE)) * free[:, None]
        by_p = 1.0 + less * (LOG_COARSE - digamma(1.0 + less) + log_c[:, None])
        by = (
            np.ones_like(jump),
            np.repeat((above - each @ ABOVE / each.sum())[:, None], COARSE.size, axis=1),
            by_c,
            by_p,
            by_c * math.log(10.0) * above[:, None],
        )
        table = np.stack([(jump * b).ravel() for b in by[: x.size - 1]], axis=1)
        moved = np.empty((self.rows.shape[0], x.size))
        moved[:, 0] = mu
        moved[:, 1:] = self.rows @ table.astype(np.float32)
        rate = mu + moved[:, 1]
        moved /= rate[:, None]
        whole = np.append(mu * self.days, self.whole.ravel() @ table)
        value = float(np.log(rate).sum()) - float(whole[:2].sum())
        return value, moved.sum(axis=0) - whole, moved.T @ moved


# ------------------------------------------------------------------------------------ the prior
@dataclass(frozen=True)
class Mixture:
    """A mixture of Gaussians, or of Student laws where ``tail`` is given. One row a part."""

    weights: FloatArray
    means: FloatArray
    covariances: FloatArray
    tail: float | None = None

    @functools.cached_property
    def roots(self) -> FloatArray:
        return np.asarray(np.linalg.cholesky(self.covariances))

    @functools.cached_property
    def inverses(self) -> FloatArray:
        return np.asarray(np.linalg.inv(self.covariances))

    def distances(self, x: FloatArray) -> FloatArray:
        """Squared distance of each point (rows) from each part, in that part's own measure."""
        away = x - self.means[:, None, :]
        return np.asarray(((away @ self.inverses) * away).sum(axis=2).T)

    def by_part(self, x: FloatArray) -> FloatArray:
        """Log of weight times density, for each point (rows) and part."""
        d, far = self.means.shape[1], self.distances(x)
        size = np.log(np.einsum("jkk->jk", self.roots)).sum(axis=1)
        head: FloatArray = np.log(self.weights) - size
        if self.tail is None:
            return np.asarray(head - 0.5 * far - 0.5 * d * math.log(2.0 * math.pi))
        half = 0.5 * (self.tail + d)
        head = head + gammaln(half) - gammaln(0.5 * self.tail)
        head = head - 0.5 * d * math.log(math.pi * self.tail)
        return np.asarray(head - half * np.log1p(far / self.tail))

    def log_density(self, x: FloatArray) -> FloatArray:
        return log_sum(self.by_part(x))

    def slopes(self, x: FloatArray) -> tuple[float, FloatArray, FloatArray]:
        """The log density at one point, its slopes, and the mean curvature of its parts."""
        log = self.by_part(x[None])[0]
        share = np.exp(log - log_sum(log))
        pull = np.einsum("jkl,jl->jk", self.inverses, self.means - x)
        return (
            float(log_sum(log)),
            np.asarray(share @ pull),
            np.einsum("j,jkl->kl", share, self.inverses),
        )

    def draw(self, uniform: FloatArray) -> FloatArray:
        """One point for each row of even numbers between 0 and 1: part, tail, then one a number."""
        part = np.searchsorted(np.cumsum(self.weights)[:-1], uniform[:, 0], side="right")
        normal = ndtri(uniform[:, 2:])
        if self.tail is not None:
            normal = normal * np.sqrt(self.tail / chi2.ppf(uniform[:, 1], self.tail))[:, None]
        return np.asarray(self.means[part] + np.einsum("ijk,ik->ij", self.roots[part], normal))


def fit_mixture(points: FloatArray, parts: int, rng: np.random.Generator) -> Mixture:
    """Maximum likelihood by expectation and maximisation, the best of eight starts.

    No part may be thinner than a twentieth of the whole spread in any direction.
    """
    n = points.shape[0]
    floor = np.diag((0.05 * points.std(axis=0)) ** 2)
    best, found = -math.inf, None
    for _ in range(8 if parts > 1 else 1):
        chosen = [int(rng.integers(n))]
        scaled = points / points.std(axis=0)
        while len(chosen) < parts:
            near = ((scaled[:, None] - scaled[chosen]) ** 2).sum(axis=2).min(axis=1)
            chosen.append(int(rng.choice(n, p=near / near.sum())))
        now = Mixture(
            np.full(parts, 1.0 / parts),
            points[chosen],
            np.repeat((np.cov(points.T) / parts + floor)[None], parts, axis=0),
        )
        last = -math.inf
        for _ in range(300):
            log = now.by_part(points)
            every = log_sum(log)
            value = float(every.mean())
            if value < last + 1e-6:
                break
            last = value
            share = np.exp(log - every[:, None]) + 1e-12
            mass = share.sum(axis=0)
            means = share.T @ points / mass[:, None]
            away = points[:, None] - means
            spread = np.einsum("ij,ijk,ijl->jkl", share, away, away) / mass[:, None, None]
            now = Mixture(mass / mass.sum(), means, spread + floor)
        if last > best:
            best, found = last, now
    if found is None:
        msg = "no mixture could be fitted"
        raise RuntimeError(msg)
    return found


@dataclass(frozen=True)
class Prior:
    """What one family is told for one number of training events."""

    mixture: Mixture
    points: FloatArray
    """The best member for each training law: where the search for the posterior begins."""


@dataclass(frozen=True)
class Told:
    """Everything in the file: priors by family and length, and the table for C2 by length."""

    priors: dict[str, dict[int, Prior]]
    settings: dict[int, FloatArray]


def told(made: dict[str, Any]) -> Told:
    """The content of the file as numbers."""
    if made["label"] != LABEL:
        msg = "the prior must be made from synthetic catalogues alone"
        raise ValueError(msg)
    priors: dict[str, dict[int, Prior]] = {family: {} for family in FAMILIES}
    settings = {}
    for length, part in made["lengths"].items():
        settings[int(length)] = np.asarray(part["settings"], dtype=np.float64)
        for family in FAMILIES:
            p = part[family]
            weights, means, spreads = (np.array(p[k]) for k in ("weights", "means", "covariances"))
            mixture = Mixture(weights, means, spreads)
            priors[family][int(length)] = Prior(mixture, np.array(p["points"]))
    return Told(priors, settings)


TOLD = told(json.loads(FILE.read_text(encoding="utf-8"))) if FILE.exists() else None


def nearest(lengths: Sequence[int], events: int) -> int:
    return min(lengths, key=lambda n: abs(math.log(n / events)))


# -------------------------------------------------------------------------------- the posterior
def climb(
    sums: Sums, x: FloatArray, prior: Mixture | None = None
) -> tuple[FloatArray, float, FloatArray, FloatArray]:
    """The nearest top of the likelihood, times the prior if there is one, by damped Newton steps.

    Gives the place, its height, and the slopes and curvature of the log-likelihood alone. Without
    a prior the place is kept between ``LOWEST`` and ``HIGHEST``.
    """
    low, high = (LOWEST, HIGHEST) if prior is None else (-WIDE, WIDE)
    low, high = low[: x.size], high[: x.size]

    def height(at: FloatArray) -> tuple[float, FloatArray, FloatArray, tuple[Any, ...]]:
        own = sums.slopes(at)
        if prior is None:
            return own[0], own[1], own[2], own
        other = prior.slopes(at)
        return own[0] + other[0], own[1] + other[1], own[2] + other[2], own

    x = np.clip(x, low, high)
    value, slope, curve, own = height(x)
    damp = 1e-2
    for _ in range(100):
        free = ~(((x <= low) & (slope < 0.0)) | ((x >= high) & (slope > 0.0)))
        if not free.any():
            break
        bent = curve[np.ix_(free, free)]
        bent = bent + np.diag(damp * np.diag(bent) + 1e-9)
        step = np.zeros(x.size)
        step[free] = np.clip(np.linalg.solve(bent, slope[free]), -1.5, 1.5)
        if float(slope @ step) < (1e-3 if prior is None else 1e-2):
            break
        new = np.clip(x + step, low, high)
        tried = height(new)
        if tried[0] > value:
            x, (value, slope, curve, own) = new, tried
            damp = max(damp / 10.0, 1e-7)
        else:
            damp *= 10.0
            if damp > 1e7:
                break
    return x, value, own[1], own[2]


@functools.cache
def even_numbers(columns: int) -> FloatArray:
    """``ROUNDS`` sets of ``POOL`` rows spread evenly over the cube, the same for every fit."""
    sets = [
        qmc.Sobol(columns, rng=np.random.default_rng([k, columns])).random(POOL)
        for k in range(ROUNDS)
    ]
    return np.asarray(np.clip(np.stack(sets), 1e-9, 1.0 - 1e-9))


def first_guess(
    tops: list[tuple[FloatArray, float, FloatArray, FloatArray]], prior: Mixture
) -> Mixture:
    """The posterior if the log-likelihood were a parabola about each top: a part for each pair.

    A parabola times one Gaussian of the prior is a Gaussian whose mass is known. So a thin part of
    the prior, such as "no slope", gets a thin part here even when the top lies elsewhere.
    """
    logs, means, spreads = [], [], []
    for x, value, slope, curve in tops:
        at = value - float(prior.log_density(x[None])[0])
        bent = curve + prior.inverses
        away = prior.means - x
        pull = slope + np.einsum("jkl,jl->jk", prior.inverses, away)
        move = np.linalg.solve(bent, pull[:, :, None])[:, :, 0]
        logs.append(
            at + prior.by_part(x[None])[0] + 0.5 * (pull * move).sum(axis=1)
            - 0.5 * np.linalg.slogdet(bent)[1]
        )  # fmt: skip
        means.append(x + move)
        spreads.append(np.linalg.inv(bent))
    log = np.concatenate(logs)
    weights = np.exp(log - log_sum(log))
    kept = np.argsort(-weights)[:8]
    kept = kept[weights[kept] > 1e-3]
    weights = 0.9 * weights[kept] / weights[kept].sum() + 0.1 / kept.size
    return Mixture(weights, np.concatenate(means)[kept], 1.2 * np.concatenate(spreads)[kept], TAIL)


def improved(tried: Mixture, x: FloatArray, weight: FloatArray) -> Mixture:
    """The proposal moved towards the weighted draws: one step of expectation and maximisation.

    A draw with more than a twentieth of all the weight shows a place that was missed. It gets a
    part of its own, as wide as the part it came from.
    """
    d = x.shape[1]
    log = tried.by_part(x)
    share = np.exp(log - log_sum(log)[:, None]) * weight[:, None]
    mass = share.sum(axis=0)
    pulled = share * (TAIL + d) / (TAIL + tried.distances(x))
    means, spreads = tried.means.copy(), tried.covariances.copy()
    for j in range(mass.size):
        if share[:, j].sum() ** 2 > 5.0 * d * (share[:, j] ** 2).sum():
            means[j] = pulled[:, j] @ x / pulled[:, j].sum()
            away = x - means[j]
            spreads[j] = (pulled[:, j, None] * away).T @ away / mass[j] + 1e-3 * spreads[j]
    heavy = int(np.argmax(weight))
    if weight[heavy] > 0.05:
        mass = np.append(mass, weight[heavy])
        means = np.concatenate((means, x[heavy : heavy + 1]))
        spreads = np.concatenate((spreads, spreads[np.argmax(share[heavy])][None]))
    return Mixture(0.95 * mass / mass.sum() + 0.05 / mass.size, means, spreads, TAIL)


def worth(log_weight: FloatArray) -> float:
    """How many equal draws the weighted ones are worth."""
    w = np.exp(log_weight - log_weight.max())
    return float(w.sum() ** 2 / (w @ w))


def softened(log_weight: FloatArray, least: float) -> FloatArray:
    """The weights to a power below 1 where they are worth fewer draws than ``least``.

    Otherwise a first guess that missed most of the posterior leaves too few draws to mend it with.
    """
    if worth(log_weight) >= least:
        return log_weight
    low, high = 0.0, 1.0
    for _ in range(30):
        power = 0.5 * (low + high)
        low, high = (power, high) if worth(power * log_weight) > least else (low, power)
    return low * log_weight


def thinned(log_weight: FloatArray, keep: int) -> tuple[IntArray, FloatArray]:
    """``keep`` different draws out of many, and new log weights, with no bias in any average.

    Heavy draws stay as they are; each light one stays with a chance in proportion to its weight.
    """
    w = np.exp(log_weight - log_sum(log_weight))
    if w.size <= keep:
        return np.arange(w.size), np.log(np.maximum(w, 1e-300))
    low, high = 0.0, 1.0
    for _ in range(60):
        level = 0.5 * (low + high)
        low, high = (level, high) if np.minimum(w / level, 1.0).sum() > keep else (low, level)
    reach = np.cumsum(np.minimum(w / high, 1.0))
    chosen = np.searchsorted(reach, (np.arange(keep) + 0.5) * reach[-1] / keep)
    return chosen, np.log(np.maximum(w[chosen], high))


@dataclass(frozen=True)
class Posterior:
    """Weighted draws of a law's numbers given some events, and where each stood after the last."""

    top: FloatArray
    """The most probable numbers."""
    x: FloatArray
    log_weight: FloatArray
    background: FloatArray
    jumps: FloatArray
    state: FloatArray
    """For each draw (rows), the amount of each mode just after the last event."""
    worth: float
    """How many equal draws the tried ones were worth."""


def posterior(times: FloatArray, bins: IntArray, prior: Prior, keep: int = DRAWS) -> Posterior:
    """The posterior given every event from day 0. It depends on nothing else."""
    sums, mixture = Sums([(times, bins)]), prior.mixture
    starts = np.concatenate((prior.points, mixture.means))
    log = sums.log_likelihood(starts) + mixture.log_density(starts)
    tops: list[tuple[FloatArray, float, FloatArray, FloatArray]] = []
    for start in starts[np.argsort(-log)[:3]]:
        new = climb(sums, start, mixture)
        bent = new[3] + mixture.slopes(new[0])[2]
        if all(float((new[0] - t[0]) @ bent @ (new[0] - t[0])) > 0.25 for t in tops):
            tops.append(new)
    tried = first_guess(tops, mixture)
    best, best_x, best_log = -1.0, starts, log
    for uniform in even_numbers(starts.shape[1] + 2):
        x = tried.draw(uniform)
        log = sums.log_likelihood(x) + mixture.log_density(x) - tried.log_density(x)
        log = np.where(np.isfinite(log), log, -1e300)
        if worth(log) > best:
            best, best_x, best_log = worth(log), x, log
        if best > ENOUGH:
            break
        log = softened(log, 12.0 * x.shape[1])
        tried = improved(tried, x, np.exp(log - log_sum(log)))
    chosen, log_weight = thinned(best_log, keep)
    x = best_x[chosen]
    background, jumps = kernels(x)
    full = jumps.astype(np.float64)
    state = (full[:, sums.bins] * sums.state).sum(axis=1)
    top = max(tops, key=lambda t: t[1])[0]
    return Posterior(top, x, log_weight, background, full, state, best)


# --------------------------------------------------------------------------------- the entrants
def law_of(x: FloatArray) -> Law:
    """The numbers of the family as a law that can be simulated."""
    v = np.pad(x, (0, 6 - x.size)).tolist()
    return Law(
        math.exp(v[0]), math.exp(v[1]), v[2], math.exp(v[3]), 1.0 + math.exp(v[4]), slope=v[5]
    )


class Bayes:
    """A family with its prior. The forecast averages the density of the next wait over draws.

    The draws' weights go on being updated by each new event. When too few draws carry the weight,
    the posterior is found anew from every event so far. With ``still`` the weights stay as they
    were after the training events; within a wait they still shift towards the draws that expected
    no event yet, since otherwise the answer would not be the average of the draws' densities.

    ``fitted`` is another of the same class whose fit is used in place of a new one.
    """

    family: ClassVar[str]
    prior: Prior
    found: Posterior

    def __init__(
        self, *, still: bool = False, fitted: Bayes | None = None, tell: Told | None = None,
        draws: int = DRAWS,
    ) -> None:  # fmt: skip
        self.still, self.fitted, self.draws = still, fitted, draws
        known = tell or TOLD
        if known is None:
            msg = f"{FILE.name} is not there: python -m rupture.pipelines.etas_prior build"
            raise RuntimeError(msg)
        self.told, self.priors = known, known.priors[self.family]
        self.training: tuple[FloatArray, FloatArray] | None = None

    def fit(self, times: FloatArray, magnitudes: FloatArray) -> None:
        if self.fitted is not None:
            self.found, self.prior = self.fitted.fit_of(times, magnitudes), self.fitted.prior
        else:
            self.prior = self.priors[nearest(list(self.priors), times.size)]
            self.found = posterior(times, bins_of(magnitudes), self.prior, self.draws)
        self.training = times.copy(), magnitudes.copy()
        self._begin()

    def fit_of(self, times: FloatArray, magnitudes: FloatArray) -> Posterior:
        """The fit, for another entrant, which must have been given the same events."""
        if self.training is None or not (
            np.array_equal(self.training[0], times) and np.array_equal(self.training[1], magnitudes)
        ):
            msg = "the fit handed over was made on other events"
            raise ValueError(msg)
        return self.found

    @property
    def law(self) -> Law:
        """The most probable law given the training events."""
        return law_of(self.found.top)

    @property
    def middle(self) -> Law:
        """The law whose numbers are the averages of the posterior's."""
        weight = np.exp(self.found.log_weight - log_sum(self.found.log_weight))
        return law_of(weight @ self.found.x)

    def rank(self, x: FloatArray) -> FloatArray:
        """The posterior's chance that each number lies below the one given, after training."""
        weight = np.exp(self.found.log_weight - log_sum(self.found.log_weight))
        return np.asarray(weight @ (self.found.x < x[: self.found.x.shape[1]]))

    def _begin(self) -> None:
        if self.training is None:
            msg = "fit() first"
            raise RuntimeError(msg)
        self._seen, self._last = self.training[0].size, float(self.training[0][-1])
        self._use(self.found)

    def _use(self, found: Posterior) -> None:
        self._now, self._state, self._log = found, found.state, found.log_weight

    def _advance(self, times: FloatArray, magnitudes: FloatArray) -> None:
        if self._seen > times.size or times[self._seen - 1] != self._last:
            self._begin()
            if self._seen > times.size or times[self._seen - 1] != self._last:
                msg = "these events do not begin with the training events: fit() first"
                raise ValueError(msg)
        for i in range(self._seen, times.size):
            gap = float(times[i]) - self._last
            left = self._state * np.exp(-COARSE * gap)
            if not self.still:
                rate = self._now.background + left.sum(axis=1)
                spent = self._now.background * gap + (self._state - left) @ (1.0 / COARSE)
                self._log = self._log + np.log(rate) - spent
            self._state = left + self._now.jumps[:, int(bins_of(magnitudes[i]))]
            self._last = float(times[i])
            if not self.still and worth(self._log) < REFIT_BELOW * self.draws / DRAWS:
                past = times[: i + 1], bins_of(magnitudes[: i + 1])
                self._use(posterior(*past, self.prior, self.draws))
        self._seen = times.size

    def rates(self, times: FloatArray, magnitudes: FloatArray, edges: FloatArray) -> FloatArray:
        """Minus the change, slot by slot, of the log of the average chance of no event so far."""
        del edges  # always EDGES
        self._advance(times, magnitudes)
        whole = self._state @ UNTIL_EDGE + np.outer(self._now.background, EDGES)
        least = whole.min(axis=0)
        weight = np.exp(self._log - log_sum(self._log))
        none_yet = least - np.log(weight @ np.exp(least - whole))
        return np.asarray(np.maximum(np.diff(none_yet) / WIDTHS, 1e-9))


class EtasPrior(Bayes):
    """``etas-prior``: ETAS told which numbers are likely."""

    family = "etas"


class FormPrior(Bayes):
    """``form-prior``: the same with the sixth number, so told that ``c`` may grow with size."""

    family = "form"


def credit(background: float, rate: FloatArray, whole: FloatArray, gap: FloatArray) -> FloatArray:
    """The log-likelihood of C2 under each of its settings, as :meth:`Adaptive.fit` counts it.

    One catalogue a row. ``rate`` and ``whole`` are what :func:`practice_worlds.sweep` gives.
    """
    psi, half = (a.ravel() for a in np.meshgrid(STRENGTHS, HALF_LIVES, indexing="ij"))
    seen, expected, total = (np.zeros((rate.shape[0], psi.size)) for _ in range(3))
    for i in range(rate.shape[1]):
        g = (1.0 + psi * seen) / (1.0 + psi * expected)
        triggered = g * rate[:, i, None]
        every = background + triggered
        total += np.log(every) - g * whole[:, i, None]
        fade = np.exp2(-gap[:, i, None] / half)
        seen = seen * fade + triggered / every
        expected = expected * fade + whole[:, i, None]
    return np.asarray(total.sum(axis=0))


class AdaptivePrior(Adaptive):
    """``adaptive-prior``: C2 on the average law of ``form-prior``, its settings with a prior.

    The plan said the most probable law. The average scored higher with few events on validation
    catalogues, and a stronger opponent was wanted; it was changed before the freeze.

    The prior of a setting is how often it was the best one on the prior's laws, plus one.
    """

    def __init__(self, form: FormPrior | None = None, tell: Told | None = None) -> None:
        super().__init__()
        self.told = tell or TOLD
        self.form, self.given = form or FormPrior(tell=tell), form is not None

    def fit(self, times: FloatArray, magnitudes: FloatArray) -> None:
        if self.told is None:  # FormPrior has refused already
            raise RuntimeError(FILE.name)
        if not self.given:
            self.form.fit(times, magnitudes)
        self.form.fit_of(times, magnitudes)
        law = self.form.middle
        self.base = Etas()
        Decaying.__init__(self.base, law.background, law.jumps())
        self.base.found = EtasFit(
            (law.background, law.branching, law.alpha, law.delay, law.power), ()
        )
        rate, whole = sweep(times, self.base.jumps[bins_of(magnitudes)])
        total = credit(law.background, rate[None], whole[None], np.diff(times, prepend=0.0)[None])
        counts = self.told.settings[nearest(list(self.told.settings), times.size)]
        best = int(np.argmax(total + np.log(counts)))
        self.psi = STRENGTHS[best // len(HALF_LIVES)]
        self.half_life = HALF_LIVES[best % len(HALF_LIVES)]
        self._seen, self._counts, self._last = 0, (0.0, 0.0), 0.0
        self._law = Decaying(0.0, self.base.jumps)
        self._state = np.zeros(MODES.size)


class ReactingPrior(FormPrior):
    """``reacting-prior``: ``form-prior`` and C2 in one posterior, so it averages and reacts.

    Every draw of the law with every setting of C2, their weights updated by each event. Added
    before the freeze, after a reviewer saw that no plain model did both things the network does.
    """

    def _use(self, found: Posterior) -> None:
        if self.training is None:
            return
        super()._use(found)
        self._restart(found, *self.training)

    def _restart(self, found: Posterior, times: FloatArray, magnitudes: FloatArray) -> None:
        """Follows the events so far under fewer draws of the law, with every setting."""
        known = self.told.settings[nearest(list(self.told.settings), times.size)]
        counts = np.asarray(known, dtype=np.float64)
        off = len(HALF_LIVES)  # a strength of 0 is one setting, whatever the half-life
        counts = np.concatenate(([counts[:off].sum()], counts[off:]))
        psi, half = (a.ravel() for a in np.meshgrid(STRENGTHS, HALF_LIVES, indexing="ij"))
        self._psi, self._half = psi[off - 1 :], half[off - 1 :]
        chosen, log = thinned(found.log_weight, TOGETHER)
        self._steady, self._jumps = found.background[chosen], found.jumps[chosen]
        shape = (chosen.size, self._psi.size)
        self._left = np.zeros((chosen.size, COARSE.size))
        self._came, self._due, self._both = np.zeros(shape), np.zeros(shape), np.zeros(shape)
        self._alone, self._at = np.zeros(chosen.size), 0.0
        for t, k in zip(times.tolist(), bins_of(magnitudes).tolist(), strict=True):
            self._follow(t, k)
        # The draws stand for the posterior without the reaction: its likelihood is taken out.
        self._both += (log - self._alone)[:, None] + np.log(counts / counts.sum())
        # With the reaction the draws are worth less than without from the start; begin anew only
        # when they have lost most of that again.
        self._enough = worth(log_sum(self._both)) * REFIT_BELOW / DRAWS

    def _follow(self, time: float, size: int) -> None:
        gap = time - self._at
        left = self._left * np.exp(-COARSE * gap)
        rate, whole = left.sum(axis=1), (self._left - left) @ (1.0 / COARSE)
        g = (1.0 + self._psi * self._came) / (1.0 + self._psi * self._due)
        triggered = g * rate[:, None]
        every = self._steady[:, None] + triggered
        self._both += np.log(every) - (self._steady * gap)[:, None] - g * whole[:, None]
        self._alone += np.log(self._steady + rate) - self._steady * gap - whole
        fade = np.exp2(-gap / self._half)
        self._came = self._came * fade + triggered / every
        self._due = self._due * fade + whole[:, None]
        self._left, self._at = left + self._jumps[:, size], time

    def rates(self, times: FloatArray, magnitudes: FloatArray, edges: FloatArray) -> FloatArray:
        del edges  # always EDGES
        for i in range(self._seen, times.size):
            self._follow(float(times[i]), int(bins_of(magnitudes[i])))
            if worth(log_sum(self._both)) < self._enough:
                past = times[: i + 1], magnitudes[: i + 1]
                found = posterior(past[0], bins_of(past[1]), self.prior, self.draws)
                self._restart(found, *past)
        self._seen = times.size
        kept, log = thinned(self._both.ravel(), PAIRS)
        weight = np.exp(log - log_sum(log))
        draw, setting = np.divmod(kept, self._psi.size)
        g = (1.0 + self._psi[setting] * self._came[draw, setting]) / (
            1.0 + self._psi[setting] * self._due[draw, setting]
        )
        whole = g[:, None] * (self._left @ UNTIL_EDGE)[draw] + np.outer(self._steady[draw], EDGES)
        least = whole.min(axis=0)
        none_yet = least - np.log(weight @ np.exp(least - whole))
        return np.asarray(np.maximum(np.diff(none_yet) / WIDTHS, 1e-9))


# ----------------------------------------------------------------- catalogues of the prior's laws
def grow(rng: np.random.Generator, law: Law, training: int, test: int = TEST_EVENTS) -> Catalogue:
    """Event by event under a law with no scatter and nothing missed, whatever its branching.

    The best member for some training laws has more than one direct aftershock an event, spread over
    thousands of years. :func:`pretrained_worlds.simulate` cannot draw from those; this can.
    """
    if law.scatter or law.curve is not None:
        msg = "only for laws of the family"
        raise ValueError(msg)
    n, jumps = training + test, law.jumps()
    bins = np.searchsorted(UPTO, rng.random(n), side="right").astype(np.int64)
    wanted, times = rng.standard_exponential(n), np.empty(n)
    grid = np.append(0.0, np.geomspace(1e-7, 1e7, 281))
    until = -np.expm1(-np.outer(MODES, grid)) / MODES[:, None]
    state, now = np.zeros(MODES.size), 0.0
    for i in range(n):
        whole = law.background * grid + state @ until
        j = int(np.searchsorted(whole, wanted[i])) - 1
        low, high = float(grid[max(j, 0)]), float(grid[min(j + 1, grid.size - 1)])
        wait = 0.5 * (low + high)
        for _ in range(60):
            fade = np.exp(-MODES * wait)
            over = law.background * wait + float(state @ ((1.0 - fade) / MODES)) - wanted[i]
            low, high = (low, wait) if over > 0.0 else (wait, high)
            new = wait - over / (law.background + float(state @ fade))
            new = new if low < new < high else 0.5 * (low + high)
            if abs(new - wait) <= 1e-12 * new:
                break
            wait = new
        now += wait
        times[i] = now
        state = state * np.exp(-MODES * wait) + jumps[bins[i]]
    return Catalogue(
        world=World("prior", "", delays=law.delays), training=training, times=times, bins=bins,
        factor=np.ones(n), everything=(times, bins), children=(0, 0),
    )  # fmt: skip


def from_prior(
    rng: np.random.Generator,
    family: str,
    training: int,
    test: int = TEST_EVENTS,
    tell: Told | None = None,
) -> tuple[FloatArray, Catalogue]:
    """A law's numbers drawn from the prior of one family, and a catalogue of it."""
    known = tell or TOLD
    if known is None:
        raise RuntimeError(FILE.name)
    mixture = known.priors[family][nearest(list(known.priors[family]), training)].mixture
    x = mixture.draw(rng.random((1, FAMILIES[family] + 2)))[0]
    return x, grow(rng, law_of(x), training, test)


# --------------------------------------------------------------------------- making of the prior
def best_members(law: Law, made: Sequence[Catalogue]) -> tuple[dict[str, FloatArray], FloatArray]:
    """The member of each family that fits a law's catalogues best, and C2's score on them."""
    sums = Sums([(c.times, c.bins) for c in made])
    start = np.array(
        [math.log(law.background), math.log(law.branching), law.alpha, math.log(law.delay),
         math.log(law.power - 1.0), law.slope]
    )  # fmt: skip

    def best_from(*starts: FloatArray) -> FloatArray:
        return max((climb(sums, s) for s in starts), key=lambda t: t[1])[0]

    flat = best_from(start[:5], start[:5] + np.array([0.0, 0.3, -0.3, 1.0, -1.0]))
    form = best_from(start, np.append(flat, 0.05))
    best = law_of(form)
    jumps = best.jumps()
    swept = [sweep(c.times, jumps[c.bins]) for c in made]
    total = credit(
        best.background, np.stack([s[0] for s in swept]), np.stack([s[1] for s in swept]),
        np.stack([np.diff(c.times, prepend=0.0) for c in made]),
    )  # fmt: skip
    return {"etas": flat, "form": form}, total


def rounded(values: FloatArray) -> Any:
    return np.vectorize(lambda v: float(f"{v:.9g}"))(values).tolist()


def build(
    laws: int = LAWS, further: int = FURTHER, lengths: dict[int, int] | None = None,
    most_parts: int = MOST_PARTS,
) -> dict[str, Any]:  # fmt: skip
    """The whole file, from seeds alone."""
    out: dict[str, Any] = {}
    drawn = [random_law(generator(PRIOR, None, 0, i)) for i in range(laws + further)]
    for length, stack in (lengths or LENGTHS).items():
        points: dict[str, list[FloatArray]] = {family: [] for family in FAMILIES}
        counts = np.ones(len(STRENGTHS) * len(HALF_LIVES))
        for i, law in enumerate(drawn):
            rng = generator(PRIOR, None, length, i)
            found, total = best_members(law, [simulate(rng, law, length) for _ in range(stack)])
            for family, x in found.items():
                points[family].append(x)
            if i < laws:
                counts[int(np.argmax(total))] += 1
        out[str(length)] = {"catalogues a law": stack, "settings": counts.tolist()}
        for family, d in FAMILIES.items():
            every = np.array(points[family])
            tried = [
                fit_mixture(every[:laws], parts, np.random.default_rng([length, d, parts]))
                for parts in range(1, most_parts + 1)
            ]
            score = [float(m.log_density(every[laws:]).mean()) for m in tried]
            chosen = tried[int(np.argmax(score))]
            out[str(length)][family] = {
                "numbers": NAMES[:d],
                "parts": chosen.weights.size,
                "mean log density of the further laws, by number of parts": rounded(
                    np.array(score)
                ),
                "weights": rounded(chosen.weights),
                "means": rounded(chosen.means),
                "covariances": rounded(chosen.covariances),
                "points": rounded(every[:laws]),
            }
    return {
        "label": LABEL, "statement": STATEMENT, "laws": laws, "further laws": further,
        "strengths": STRENGTHS, "half lives in days": HALF_LIVES, "lengths": out,
    }  # fmt: skip


def main(arguments: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="The priors of the plain models. SYNTHETIC.")
    parser.add_argument("command", choices=["build"])
    parser.add_argument("--out", type=Path, default=FILE)
    chosen = parser.parse_args(arguments)
    chosen.out.write_text(json.dumps(build(), indent=None) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()


__all__ = ["AdaptivePrior", "EtasPrior", "FormPrior", "build", "from_prior", "grow"]

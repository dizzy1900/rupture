"""SYNTHETIC. The ceilings of the made-up practice worlds, by a second and separate route.

Written from sections 2, 3 and 5 of ``experiments/_practice-worlds/plan.md`` only. Made-up
catalogues: this says how a method behaves, and nothing about real earthquakes::

    python practice_worlds_ceiling.py c1
    python practice_worlds_ceiling.py c2 --etas 0.0985 1.84 0.4457 0.0024 1.04
    python practice_worlds_ceiling.py simulate --world clock --work DIR --count 300 --seconds 90
    python practice_worlds_ceiling.py exact
    python practice_worlds_ceiling.py c3 --size 250 --work DIR --count 30 --seconds 90
    python practice_worlds_ceiling.py c4 --work DIR --count 30 --seconds 90
    python practice_worlds_ceiling.py summary --work DIR

``simulate``, ``c3`` and ``c4`` write one file a unit and exit 3 while units remain.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]

SEED = 20270602
SIMULATE, EXACT, HIDDEN, MAP, SAMPLER = 1, 2, 3, 4, 5
BINS, WIDTH = 50, 0.1
BACKGROUND, BRANCHING, ALPHA, P = 0.2, 0.7, 1.3, 1.2
FACTORS, SHARE_HIGH = (2.8, 0.4), 0.25
WINDOW = (1000.0, 3000.0)
TEST_EVENTS = 500
LABEL = "SYNTHETIC"


# ------------------------------------------------------------------------------- the laws
@dataclass(frozen=True)
class World:
    """A law in time: each magnitude bin has its own productivity and its own ``c``."""

    background: float
    kappa: FloatArray
    c: FloatArray
    p: float

    def density(self, u: FloatArray, c: FloatArray) -> FloatArray:
        return np.asarray((self.p - 1.0) / c * (1.0 + u / c) ** (-self.p), dtype=np.float64)

    def share_by(self, u: FloatArray, c: FloatArray) -> FloatArray:
        """The share of direct aftershocks that come within ``u`` days."""
        return np.asarray(-np.expm1((1.0 - self.p) * np.log1p(u / c)), dtype=np.float64)


def magnitude_pmf() -> FloatArray:
    weight = 10.0 ** (-WIDTH * np.arange(BINS))
    return np.asarray(weight / weight.sum(), dtype=np.float64)


def productivity(branching: float, alpha: float) -> FloatArray:
    """Mean direct aftershocks of each bin, ``branching`` over all events."""
    shape = np.exp(alpha * WIDTH * np.arange(BINS))
    return np.asarray(branching * shape / (magnitude_pmf() @ shape), dtype=np.float64)


def etas(mu: float, n: float, alpha: float, c: float, p: float) -> World:
    return World(mu, productivity(n, alpha), np.full(BINS, c), p)


def world(name: str) -> World:
    """*nothing* and *hidden* have one ``c``; in *clock* it grows with the magnitude."""
    kappa = productivity(BRANCHING, ALPHA)
    if name == "clock":
        c = np.minimum(0.001 * 10.0 ** (1.5 * WIDTH * np.arange(BINS)), 1.0)
    else:
        c = np.full(BINS, 0.01)
    return World(BACKGROUND, kappa, c, P)


# ----------------------------------------------------------------- C1 and C2: no simulation
@dataclass(frozen=True)
class Steps:
    """Steps of the calculation in natural logarithms, and nodes of time in the window."""

    age: float = 0.2
    transform: float = 0.35
    window_nodes: int = 6

    def halved(self) -> Steps:
        return Steps(self.age / 2, self.transform / 2, 2 * self.window_nodes)


_X6, _W6 = np.polynomial.legendre.leggauss(6)


def panels(edges: FloatArray) -> tuple[FloatArray, FloatArray]:
    """Six Gauss-Legendre points on each panel, and their weights."""
    half, middle = np.diff(edges) / 2.0, (edges[1:] + edges[:-1]) / 2.0
    return (middle[:, None] + half[:, None] * _X6).ravel(), (half[:, None] * _W6).ravel()


def lagrange(nodes: FloatArray, at: FloatArray, last: int) -> FloatArray:
    """Weights of a local cubic through ``nodes[: last + 1]``, a row for each point of ``at``."""
    use = min(4, last + 1)
    left = np.clip(np.searchsorted(nodes, at) - use // 2, 0, last + 1 - use)
    pick = left[:, None] + np.arange(use)
    x, out, rows = nodes[pick], np.zeros((at.size, nodes.size)), np.arange(at.size)
    for a in range(use):
        others = [b for b in range(use) if b != a]
        weight = np.prod([(at - x[:, b]) / (x[:, a] - x[:, b]) for b in others], axis=0)
        out[rows, pick[:, a]] = weight if others else 1.0
    return out


class ClusterEquation:
    """The functional of one cluster, for a law in which each magnitude has its own kernel.

    With ``a_k(u)`` what an event of bin ``k`` and age ``u`` adds to the true rate and ``b_k(u)``
    what it adds to the other, ``1 - W(u; s) = E exp(-s * other rate of a cluster of age u)`` is
    ``sum_k p_k exp(-s b_k(u) - kappa_k * integral_0^u h_k(v) W(u - v) dv)``. ``D``, the slope of
    the joint transform in the direction of the true rate, obeys the linearised equation."""

    def __init__(self, law: World, longest: float, step: float) -> None:
        self.law, self.pmf = law, magnitude_pmf()
        self.scale = float(law.c.min())
        top = math.log1p(longest / self.scale)
        self.y = np.linspace(0.0, top, math.ceil(top / step) + 1)
        self.u = self.scale * np.expm1(self.y)
        kinds, self.kind = np.unique(law.c, return_inverse=True)
        n = self.y.size
        self.convolve = np.zeros((n, kinds.size, n))
        for i in range(1, n):
            age, middle = float(self.u[i]), float(self.u[i]) / 2.0
            v, dv = panels(np.append(self.u[self.u < middle], middle))
            for delay, rest in ((v, age - v), (age - v, v)):
                h = law.density(delay, kinds[:, None]) * dv
                self.convolve[i] += h @ lagrange(self.y, np.log1p(rest / self.scale), i)
        self.own = self.added(law)

    def added(self, law: World) -> FloatArray:
        """What an event of each age (rows) and bin (columns) adds to the rate of ``law``."""
        return law.kappa * law.density(self.u[:, None], law.c)

    def upto(self, limit: float) -> FloatArray:
        """Weights that integrate a function of age from 0 to ``limit``."""
        x, w = panels(np.append(self.u[self.u < limit], limit))
        return np.asarray(w @ lagrange(self.y, np.log1p(x / self.scale), self.y.size - 1))

    def mean(self, added: FloatArray) -> FloatArray:
        """The mean of what a cluster of each age adds to a rate."""
        out = np.zeros(self.y.size)
        weight = self.pmf * self.law.kappa
        for i in range(self.y.size):
            row = weight @ self.convolve[i][self.kind]
            out[i] = (self.pmf @ added[i] + row[:i] @ out[:i]) / (1.0 - row[i])
        return out

    def solve(self, added: FloatArray, s: FloatArray) -> tuple[FloatArray, FloatArray]:
        """``W`` and ``D`` at every age (rows) for every ``s`` (columns)."""
        n, kappa = self.y.size, self.law.kappa[:, None]
        w, d = np.zeros((n, s.size)), np.zeros((n, s.size))
        for i in range(n):
            row = self.convolve[i][self.kind]
            before = added[i][:, None] * s + kappa * (row[:, :i] @ w[:i])
            last = kappa * row[:, i : i + 1]
            now = w[i - 1] if i else np.zeros(s.size)
            for _ in range(1000):
                new = self.pmf @ -np.expm1(-before - last * now)
                change = float(np.max(np.abs(new - now)))
                now = new
                if change < 1e-12:
                    break
            else:
                msg = "the cluster equation did not settle"
                raise RuntimeError(msg)
            w[i] = now
            left = self.pmf[:, None] * np.exp(-before - last * now)
            known = self.own[i][:, None] + kappa * (row[:, :i] @ d[:i])
            d[i] = np.sum(left * known, axis=0) / (1.0 - np.sum(left * last, axis=0))
        return w, d


def without_simulation(
    law: World, other: World | None, window: tuple[float, float], steps: Steps
) -> dict[str, float]:
    """Gains of the true law in nats an event: over a constant rate, and over ``other``.

    ``ln y = integral of (exp(-s) - exp(-s y)) ds / s`` turns ``E[lambda ln y]`` into an integral
    of ``E[lambda exp(-s y)]``, which is the background factor times ``D``."""
    cluster = ClusterEquation(law, window[1], steps.age)
    x, weight = np.polynomial.legendre.leggauss(steps.window_nodes)
    times = (window[0] + window[1]) / 2.0 + (window[1] - window[0]) / 2.0 * x
    upto, share = np.stack([cluster.upto(float(t)) for t in times]), weight / 2.0
    rates = [law] + ([other] if other else [])
    parts = [cluster.added(r) for r in rates]
    low = math.log(1e-4 / max(float(a.max()) for a in parts))
    high = math.log(60.0 / min(r.background for r in rates))
    lns = np.linspace(low, high, math.ceil((high - low) / steps.transform) + 1)
    s, step = np.exp(lns), float(lns[1] - lns[0])

    means, damped = [], []
    for rate, part in zip(rates, parts, strict=True):
        lift = upto @ cluster.mean(part)
        means.append(float(share @ (rate.background + law.background * lift)))
        w, d = cluster.solve(part, s)
        survive = np.exp(-s * rate.background - law.background * (upto @ w))
        damped.append(share @ (survive * law.background * (1.0 + upto @ d)))

    def integral(f: FloatArray) -> float:
        # below the first node the integrand is proportional to s, so that it adds f[0]
        return step * (float(f.sum()) - 0.5 * float(f[0] + f[-1])) + float(f[0])

    mean = means[0]
    out = {
        "events_in_window": mean * (window[1] - window[0]),
        "mean_rate": mean,
        "gain_over_constant": integral(mean * np.exp(-s * mean) - damped[0]) / mean,
    }
    if other:
        log_part = integral(damped[1] - damped[0])
        out["gain_over_etas"] = (log_part - mean + means[1]) / mean
        out["mean_rate_etas"] = means[1]
    return out


def first_ceiling() -> dict[str, Any]:
    """C1 by the repository's ``temporal_budget`` and by the equation of this program."""
    from rupture.domain.recorded_events import BinnedMagnitudeLaw  # noqa: PLC0415 - slow
    from rupture.scoring.predictability_budget import Meshes, temporal_budget  # noqa: PLC0415
    from rupture.scoring.recorded_event.kernels import EtasParameters, kappa  # noqa: PLC0415

    pmf = magnitude_pmf()
    law = BinnedMagnitudeLaw(
        m_ref=2.5, delta_m=WIDTH, pmf=tuple(pmf.tolist()), kind="gutenberg-richter"
    )
    out: dict[str, Any] = {}
    for log10_tau in (6.0, 10.0, 16.0, 20.0, 24.0):
        p = EtasParameters(0.0, 0.0, ALPHA, -2.0, P - 1.0, log10_tau, 0.0, 0.0, 1.0)
        now = float(pmf @ kappa(p, np.arange(BINS), WIDTH))
        p = p.replaced(log10_k0=math.log10(BRANCHING / now))
        for label, mesh in (("", Meshes()), (" halved", Meshes().halved())):
            b = temporal_budget(p, law, background_per_day=BACKGROUND, window=WINDOW, meshes=mesh)
            out[f"temporal_budget, taper 1e{log10_tau:.0f} days{label}"] = {
                "gain_over_constant": b.per_event,
                "events_in_window": b.mean_rate * (WINDOW[1] - WINDOW[0]),
            }
    for label, steps in (("", Steps()), (" halved", Steps().halved())):
        out["own equation" + label] = without_simulation(world("nothing"), None, WINDOW, steps)
    return out


def second_ceiling(other: World) -> dict[str, Any]:
    """C2 on four meshes, and two identities that the program must obey."""
    law, out = world("clock"), {}
    meshes = {
        "coarse": Steps(0.4, 0.7, 3),
        "standard": Steps(),
        "halved": Steps().halved(),
        "halved twice": Steps().halved().halved(),
    }
    for label, steps in meshes.items():
        out[label] = without_simulation(law, other, WINDOW, steps)
    out["check: clock against itself, must be 0"] = without_simulation(law, law, WINDOW, Steps())
    flat = etas(out["standard"]["mean_rate"], 1e-12, 1.0, 0.01, 1.2)
    out["check: clock against a constant, two gains must agree"] = without_simulation(
        law, flat, WINDOW, Steps()
    )
    return out


# -------------------------------------------------------------------- a generator of our own
@dataclass(frozen=True)
class Rows:
    days: FloatArray
    bins: IntArray
    factor: FloatArray


def generate(
    rng: np.random.Generator, law: World, end: float, *, hidden: bool, first_bin: int | None = None
) -> Rows:
    """One made-up catalogue from an empty start: generation after generation, then sorted.

    ``first_bin`` puts an extra event of that size on day 0, which makes a crowded beginning."""
    pmf = magnitude_pmf()
    days = rng.uniform(0.0, end, rng.poisson(law.background * end))
    bins = rng.choice(BINS, days.size, p=pmf)
    if first_bin is not None:
        days, bins = np.append(days, 0.0), np.append(bins, first_bin)
    kept: list[tuple[FloatArray, IntArray, FloatArray]] = []
    while days.size:
        high = rng.random(days.size) < SHARE_HIGH
        factor = np.where(high, *FACTORS) if hidden else np.ones(days.size)
        kept.append((days, bins, factor))
        parent = np.repeat(np.arange(days.size), rng.poisson(factor * law.kappa[bins]))
        # survival (1 + u / c)**(1 - p), turned round
        wait = law.c[bins[parent]] * np.expm1(-np.log1p(-rng.random(parent.size)) / (law.p - 1.0))
        days = days[parent] + wait
        days = days[days < end]
        bins = rng.choice(BINS, days.size, p=pmf)
    order = np.argsort(np.concatenate([k[0] for k in kept]), kind="stable")
    d, b, f = (np.concatenate([k[i] for k in kept])[order] for i in range(3))
    return Rows(np.asarray(d), np.asarray(b, dtype=np.int64), np.asarray(f))


def sums(law: World, rows: Rows, window: tuple[float, float]) -> tuple[float, float]:
    """The sum of ``ln rate`` at the events of the window, and the integral of the rate."""
    t, size, c = rows.days, law.kappa[rows.bins], law.c[rows.bins]
    lo, hi = window
    total = 0.0
    first = int(np.searchsorted(t, lo))
    for i in range(first, t.size, 200):
        now = t[i : i + 200]
        gap = now[:, None] - t[: i + now.size]
        past = gap > 0.0
        h = np.where(past, law.density(np.where(past, gap, 0.0), c[: i + now.size]), 0.0)
        total += float(np.sum(np.log(law.background + h @ size[: i + now.size])))
    mass = law.share_by(hi - t, c) - law.share_by(np.maximum(lo - t, 0.0), c)
    return total, law.background * (hi - lo) + float(size @ mass)


def simulate_unit(name: str, other: World, index: int) -> dict[str, Any]:
    law = world(name)
    rng = np.random.default_rng([SEED, SIMULATE, int(name == "clock"), index])
    rows = generate(rng, law, WINDOW[1], hidden=False)
    found: dict[str, Any] = {
        "events": int(np.sum(rows.days >= WINDOW[0])),
        "truth": sums(law, rows, WINDOW),
    }
    if name == "clock":
        found["etas"] = sums(other, rows, WINDOW)
    return found


# ----------------------------------------------------------------------- C3 and C4: the odds
@dataclass(frozen=True)
class Problem:
    """What a law with one unknown factor an event needs to know about a catalogue.

    The steps are the events and, if asked, other instants. Between two steps event ``j`` loses
    ``mass[now, j] - mass[before, j]`` of its expected aftershocks."""

    is_event: npt.NDArray[np.bool_]
    time: FloatArray  # of each step
    base: FloatArray  # background rate at each event
    base_per_day: float
    add: FloatArray  # [event, source]: what the source adds at factor 1
    mass: FloatArray  # [step, source]: expected aftershocks so far at factor 1
    high: float
    low: float
    share_high: float

    @property
    def spread(self) -> float:
        return self.high - self.low


def hidden_problem(rows: Rows, count: int) -> Problem:
    """*hidden*, for its first ``count`` events; every step is an event."""
    law, t = world("hidden"), rows.days[:count]
    size, c = law.kappa[rows.bins[:count]], law.c[rows.bins[:count]]
    gap = np.maximum(t[:, None] - t, 0.0)
    earlier = np.tri(count, k=-1)
    return Problem(
        is_event=np.ones(count, dtype=np.bool_), time=t, base=np.full(count, law.background),
        base_per_day=law.background, add=earlier * size * law.density(gap, c),
        mass=earlier * size * law.share_by(gap, c), high=FACTORS[0], low=FACTORS[1],
        share_high=SHARE_HIGH,
    )  # fmt: skip


def known_factors(problem: Problem, factor: FloatArray) -> FloatArray:
    """The log density of each step when every factor is as given."""
    whole = problem.base_per_day * problem.time + problem.mass @ factor
    # a source's mass is zero at its own step, so nothing is lost by differencing
    out = -np.diff(whole, prepend=0.0)
    out[problem.is_event] += np.log(problem.base + problem.add @ factor)
    return np.asarray(out)


def apart(problem: Problem) -> tuple[FloatArray, FloatArray]:
    """The simple filter: each factor's odds are kept apart from the others'.

    Returns the log density of each step, and the chance of the high factor for every source
    just after each step (rows). Exact for one unknown factor; for more, the odds that one event
    ties together are let go."""
    steps, n = problem.mass.shape
    chance = np.full(n, problem.share_high)
    out, seen = np.zeros(steps), np.zeros((steps, n))
    before, clock, event = np.zeros(n), 0.0, 0
    for i in range(steps):
        lost = problem.mass[i, :event] - before[:event]
        q = chance[:event]
        fewer = q * np.expm1(-problem.spread * lost)
        out[i] = -problem.base_per_day * (problem.time[i] - clock)
        out[i] += float(np.sum(np.log1p(fewer) - problem.low * lost))
        q = q * np.exp(-problem.spread * lost) / (1.0 + fewer)
        if problem.is_event[i]:
            add = problem.add[event, :event]
            rate = float(problem.base[event] + (problem.low + problem.spread * q) @ add)
            out[i] += math.log(rate)
            q = q * (rate + problem.spread * (1.0 - q) * add) / rate
        chance[:event] = q
        seen[i] = chance
        before, clock = problem.mass[i], float(problem.time[i])
        event += int(problem.is_event[i])
    return out, seen


class Together:
    """A sampler over all factors at once: weighted patterns, each one moved by Gibbs steps.

    A pattern is a column. A weight is multiplied by the density the pattern gives each new step.
    When the weights become uneven the patterns are drawn again, and single factors are then drawn
    from their law given all events so far and the pattern's other factors. Those moves leave the
    right law unchanged whichever sources are chosen, if the choice does not look at a pattern."""

    def __init__(
        self, problem: Problem, rng: np.random.Generator, patterns: int, *,
        leading: int = 15, at_random: int = 10,
    ) -> None:  # fmt: skip
        self.p, self.rng, self.m = problem, rng, patterns
        self.leading, self.at_random = leading, at_random
        n = problem.add.shape[0]
        self.factor = np.zeros((n, patterns))
        self.rate = np.zeros((n, patterns))
        self.log_weight = np.zeros(patterns)

    def _even_draws(self) -> FloatArray:
        """One uniform number a pattern, evenly spread over them in a random order.

        Each alone is uniform, so nothing is biased; together they scatter less."""
        spread = (np.arange(self.m) + self.rng.random(self.m)) / self.m
        return np.asarray(self.rng.permutation(spread))

    def _move(self, j: int, step: int, event: int) -> None:
        """Draw factor ``j`` again in every pattern; ``event`` events have come by ``step``."""
        add = self.p.add[j + 1 : event, j][:, None]
        old = self.factor[j]
        rate = self.rate[j + 1 : event]
        up, down = rate + (self.p.high - old) * add, rate + (self.p.low - old) * add
        odds = np.sum(np.log(up / down), axis=0) - self.p.spread * self.p.mass[step, j]
        odds += math.log(self.p.share_high / (1.0 - self.p.share_high))
        chance = 1.0 / (1.0 + np.exp(-np.clip(odds, -700.0, 700.0)))
        high = self._even_draws() < chance
        self.factor[j] = np.where(high, self.p.high, self.p.low)
        self.rate[j + 1 : event] = np.where(high, up, down)

    def begin(self, chance: FloatArray, step: int, sweeps: int) -> None:
        """Start after ``step`` from independent draws, then whole sweeps over all factors."""
        event = int(np.sum(self.p.is_event[: step + 1]))
        high = self.rng.random((event, self.m)) < chance[:event, None]
        self.factor[:event] = np.where(high, self.p.high, self.p.low)
        self.rate[:event] = (
            self.p.base[:event, None] + self.p.add[:event, :event] @ self.factor[:event]
        )
        for _ in range(sweeps):
            for j in range(event):
                self._move(j, step, event)

    def run(self, first: int) -> FloatArray:
        """The log density of every step from ``first`` on, each given the steps before it."""
        p = self.p
        out = np.zeros(p.time.size - first)
        event = int(np.sum(p.is_event[:first]))
        for i in range(first, p.time.size):
            before = p.mass[i - 1, :event] if i else np.zeros(event)
            dt = float(p.time[i] - (p.time[i - 1] if i else 0.0))
            gain = -p.base_per_day * dt - (p.mass[i, :event] - before) @ self.factor[:event]
            if p.is_event[i]:
                self.rate[event] = p.base[event] + p.add[event, :event] @ self.factor[:event]
                gain = gain + np.log(self.rate[event])
            weight = np.exp(self.log_weight - self.log_weight.max())
            weight /= weight.sum()
            top = float(np.max(gain))
            value = np.exp(gain - top)
            mean = float(weight @ value)
            out[i - first] = top + math.log(mean)
            self.log_weight = self.log_weight + gain
            if p.is_event[i]:
                high = self._even_draws() < p.share_high
                self.factor[event] = np.where(high, p.high, p.low)
                event += 1
            self._refresh(i, event)
        return out

    def weights(self) -> FloatArray:
        w = np.exp(self.log_weight - self.log_weight.max())
        return np.asarray(w / w.sum())

    def _refresh(self, step: int, event: int) -> None:
        weight = self.weights()
        if 1.0 / float(weight @ weight) > 0.5 * self.m:
            return
        at = (self.rng.random() + np.arange(self.m)) / self.m
        pick = np.minimum(np.searchsorted(np.cumsum(weight), at), self.m - 1)
        self.factor[:event] = self.factor[:event, pick]
        self.rate[:event] = self.rate[:event, pick]
        self.log_weight = np.zeros(self.m)
        # a source that has just added much is where the patterns disagree
        last = self.p.add[max(event - 5, 0) : event, :event].sum(axis=0)
        leading = np.argsort(last)[-self.leading :]
        others = self.rng.integers(0, event, self.at_random)
        for j in np.unique(np.concatenate((leading, others))).tolist():
            self._move(j, step, event)


def all_patterns(problem: Problem) -> FloatArray:
    """The exact log density of each step, by adding up every pattern of factors."""
    n = problem.add.shape[0]
    bits = (np.arange(2**n)[:, None] >> np.arange(n)) & 1
    factor = np.where(bits == 1, problem.high, problem.low)
    log_prior = np.where(
        bits == 1, math.log(problem.share_high), math.log(1.0 - problem.share_high)
    ).sum(axis=1)
    each = np.stack([known_factors(problem, f) for f in factor])
    joint = log_prior[:, None] + np.cumsum(each, axis=1)
    top = joint.max(axis=0)
    whole = top + np.log(np.exp(joint - top).sum(axis=0))
    return np.asarray(np.diff(whole, prepend=0.0))


def exact_check(catalogues: int, patterns: int) -> dict[str, Any]:
    """The sampler, begun empty and begun half way, and the simple filter, against all patterns."""
    out: dict[str, Any] = {}
    count, half = 12, 6
    for label, first_bin in (("as declared", None), ("after a large event", 25)):
        rows = []
        for index in range(catalogues):
            rng = np.random.default_rng([SEED, EXACT, int(first_bin is not None), index])
            made = generate(rng, world("hidden"), 400.0, hidden=True, first_bin=first_bin)
            problem = hidden_problem(made, count)
            truth = all_patterns(problem)
            simple, chance = apart(problem)
            whole = Together(problem, rng, patterns).run(0)
            later = Together(problem, rng, patterns)
            later.begin(chance[half - 1], half - 1, 8)
            ones = known_factors(problem, np.ones(count))
            rows.append([
                float(np.sum(whole - truth)), float(np.sum(later.run(half) - truth[half:])),
                float(np.sum(simple - truth)), float(np.max(np.abs(whole - truth))),
                float(np.sum(truth - ones)),
            ])  # fmt: skip
        table = np.array(rows)
        names = (
            "sampler from empty less exact, 12 events",
            "sampler from event 6 less exact, 6 events",
            "simple filter less exact, 12 events",
            "largest error of one step, sampler",
            "exact less every factor 1, 12 events",
        )
        out[label] = {
            name: {
                "mean": float(column.mean()),
                "standard_error": float(column.std(ddof=1) / math.sqrt(catalogues)),
                "largest": float(np.max(np.abs(column))),
            }
            for name, column in zip(names, table.T, strict=True)
        }
    return out


def beginning_check(catalogues: int, patterns: int) -> dict[str, float]:
    """Steps 250 to 750 of *hidden*: the sampler begun at 250 less the one begun empty."""
    rows = []
    for index in range(catalogues):
        rng = np.random.default_rng([SEED, EXACT, 2, index])
        made = generate(rng, world("hidden"), 12_000.0, hidden=True)
        problem = hidden_problem(made, 250 + TEST_EVENTS)
        whole = Together(problem, rng, patterns).run(0)[250:]
        later = Together(problem, rng, patterns)
        later.begin(apart(problem)[1][249], 249, 4)
        rows.append(float(np.sum(later.run(250) - whole)) / TEST_EVENTS)
    return mean_and_error(np.array(rows))


def four_scores(
    problem: Problem,
    factor: FloatArray,
    first: int,
    rng: np.random.Generator,
    patterns: int,
    *,
    leading: int = 15,
) -> dict[str, Any]:
    """Sums of log densities from step ``first`` on: told, factor 1, simple filter, sampler."""
    simple, chance = apart(problem)
    out: dict[str, Any] = {
        "events": int(np.sum(problem.is_event[first:])),
        "told": float(np.sum(known_factors(problem, factor)[first:])),
        "ones": float(np.sum(known_factors(problem, np.ones_like(factor))[first:])),
        "simple": float(np.sum(simple[first:])),
    }
    if patterns:
        out["sampler"] = []
        for _ in range(2):  # twice, so that its own noise is seen
            sampler = Together(problem, rng, patterns, leading=leading)
            sampler.begin(chance[first - 1], first - 1, 4)
            out["sampler"].append(float(np.sum(sampler.run(first))))
    return out


def hidden_unit(size: int, index: int, patterns: int) -> dict[str, Any]:
    rng = np.random.default_rng([SEED, HIDDEN, size, index])
    rows = generate(rng, world("hidden"), 12_000.0, hidden=True)
    count = size + TEST_EVENTS
    if rows.days.size < count:
        msg = "the catalogue is too short"
        raise RuntimeError(msg)
    own = np.random.default_rng([SEED, SAMPLER, size, index, patterns])
    return four_scores(hidden_problem(rows, count), rows.factor[:count], size, own, patterns)


def map_unit(index: int, patterns: int, *, against_engine: bool) -> dict[str, Any]:
    """World H of ADR-0105: law C with a map, factors 1.6 and 0.4, about 1,000 events."""
    from rupture.pipelines import predictability_budget_check as check  # noqa: PLC0415 - slow
    from rupture.scoring.recorded_event.geometry import (  # noqa: PLC0415
        haversine_km,
        kernel_mass_in_region,
    )
    from rupture.scoring.recorded_event.kernels import (  # noqa: PLC0415
        kappa,
        omori_cdf,
        omori_density,
        spatial_density,
        spatial_scale,
    )
    from rupture.scoring.recorded_event.model import plain_etas  # noqa: PLC0415

    setup = check.setup_for("H", 1000)
    p, rng, thrown = setup.parameters, np.random.default_rng([SEED, MAP, index]), 0
    while True:
        scored, factor = check.draw(rng, "H", setup)
        if 500 <= scored.targets <= 2000:  # the rule of ADR-0105
            break
        thrown += 1
    c = scored.catalogue
    t, n = c.days, c.days.size
    size, delta = kappa(p, c.bin_index, WIDTH), spatial_scale(p, c.bin_index, WIDTH)
    inside = kernel_mass_in_region(c.lon, c.lat, delta, p.rho, scored.geometry)
    steps = np.concatenate((t, check.WINDOW))
    order = np.argsort(steps, kind="stable")
    gap = np.maximum(steps[order][:, None] - t, 0.0)
    far = haversine_km(c.lon[:, None], c.lat[:, None], c.lon, c.lat)
    near = spatial_density(far**2, delta, p.rho)
    earlier = np.tri(n, k=-1)
    problem = Problem(
        is_event=order < n, time=steps[order], base=np.full(n, p.mu),
        base_per_day=p.mu * scored.geometry.area_km2(),
        add=earlier * size * near * omori_density(p, np.maximum(t[:, None] - t, 0.0)),
        mass=size * inside * omori_cdf(p, gap), high=check.SIGNS[0], low=check.SIGNS[1],
        share_high=0.5,
    )  # fmt: skip
    first = int(np.flatnonzero(order == n)[0]) + 1
    own = np.random.default_rng([SEED, SAMPLER, 0, index, patterns])
    # on a map 15 moves at a refresh left the two runs of the sampler 2 nats apart
    out = four_scores(problem, factor, first, own, patterns, leading=60)
    out["thrown"], out["rows"] = thrown, n
    if against_engine:
        truth = plain_etas(p)
        # the engine's total holds the log chance of each magnitude, which is no model's doing
        held = c.bin_index[(t >= check.WINDOW[0]) & (t < check.WINDOW[1])]
        marks = float(np.sum(np.log(scored.law.probabilities()[held])))
        out["engine_ones"] = check.score(truth, scored)["score"] - marks
        out["engine_told"] = check.score(truth, scored, factor)["score"] - marks
    return out


# -------------------------------------------------------------------------------- the command
def make(
    work: Path, stem: str, count: int, seconds: float, unit: Callable[[int], dict[str, Any]]
) -> int:
    """One file a unit. Returns 0 when all are made and 3 when the time is up first."""
    work.mkdir(parents=True, exist_ok=True)
    began = time.monotonic()
    for index in range(count):
        path = work / f"{stem}-{index:04d}.json"
        if path.exists():
            continue
        if time.monotonic() - began > seconds:
            return 3
        start = time.process_time()
        found = {"label": LABEL} | unit(index)
        found["processor_seconds"] = time.process_time() - start
        partial = path.with_suffix(".partial")
        partial.write_text(json.dumps(found))
        partial.replace(path)
    return 0


def mean_and_error(values: FloatArray) -> dict[str, float]:
    error = float(values.std(ddof=1) / math.sqrt(values.size)) if values.size > 1 else math.nan
    return {"mean": float(values.mean()), "standard_error": error}


def ratio(top: FloatArray, events: FloatArray) -> dict[str, float]:
    """Totals over totals, with the error of a ratio."""
    value = float(top.sum() / events.sum())
    left = (top - value * events) / events.mean()
    return {"mean": value, "standard_error": float(left.std(ddof=1) / math.sqrt(top.size))}


def summary(work: Path) -> dict[str, Any]:
    """Every number of ``simulate``, ``c3`` and ``c4`` with its standard error."""
    groups: dict[str, list[dict[str, Any]]] = {}
    for path in sorted(work.glob("*.json")):
        groups.setdefault(path.stem.rsplit("-", 1)[0], []).append(json.loads(path.read_text()))
    out: dict[str, Any] = {}
    for stem, rows in groups.items():
        events = np.array([float(r["events"]) for r in rows])
        body: dict[str, Any] = {
            "catalogues": len(rows),
            "events": mean_and_error(events),
            "processor_seconds": sum(r["processor_seconds"] for r in rows),
        }
        if "truth" in rows[0]:
            score = np.array([r["truth"][0] - r["truth"][1] for r in rows])
            rate = float(events.mean()) / (WINDOW[1] - WINDOW[0])
            constant = events * math.log(rate) - rate * (WINDOW[1] - WINDOW[0])
            body["gain_over_constant"] = ratio(score - constant, events)
            whole = np.array([r["truth"][1] for r in rows])
            body["events less integral of the rate"] = mean_and_error(events - whole)
            if "etas" in rows[0]:
                other = np.array([r["etas"][0] - r["etas"][1] for r in rows])
                body["gain_over_etas"] = ratio(score - other, events)
        else:
            columns = {k: np.array([r[k] for r in rows]) for k in ("told", "ones", "simple")}
            pairs = [("told", "ones"), ("simple", "ones"), ("told", "simple")]
            if "sampler" in rows[0]:
                twice = np.array([r["sampler"] for r in rows])
                variance = float(np.mean((twice[:, 0] - twice[:, 1]) ** 2) / 2.0)
                columns["sampler"] = twice.mean(axis=1)
                # the log of an unbiased estimate is low by half its variance
                columns["corrected"] = columns["sampler"] + variance / 2.0
                body["noise of one run of the sampler, nats a catalogue"] = math.sqrt(variance)
                pairs += [("sampler", "ones"), ("corrected", "ones"), ("sampler", "simple"),
                          ("corrected", "simple"), ("told", "corrected")]  # fmt: skip
            for a, b in pairs:
                body[f"{a} less {b}"] = mean_and_error((columns[a] - columns[b]) / events)
                body[f"{a} less {b}, totals"] = ratio(columns[a] - columns[b], events)
            if "thrown" in rows[0]:
                body["thrown"] = sum(r["thrown"] for r in rows)
                held = [r for r in rows if "engine_ones" in r]
                body["largest difference from the repository's engine, nats"] = max(
                    (abs(r["engine_" + k] - r[k]) for r in held for k in ("ones", "told")),
                    default=None,
                )
        out[stem] = body
    return out


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SYNTHETIC: ceilings of the practice worlds")
    verbs = parser.add_subparsers(dest="verb", required=True)
    verb = {v: verbs.add_parser(v) for v in
            ("c1", "c2", "simulate", "exact", "c3", "c4", "summary")}  # fmt: skip
    for v in ("c2", "simulate"):
        verb[v].add_argument("--etas", type=float, nargs=5, metavar=("MU", "N", "ALPHA", "C", "P"),
                             default=[0.0985, 1.84, 0.4457, 0.0024, 1.04])  # fmt: skip
    for v in ("simulate", "c3", "c4", "summary"):
        verb[v].add_argument("--work", type=Path, required=True)
    for v in ("simulate", "c3", "c4"):
        verb[v].add_argument("--count", type=int, required=True)
        verb[v].add_argument("--seconds", type=float, default=90.0)
    for v, many in (("c3", 200), ("c4", 0), ("exact", 4000)):
        verb[v].add_argument("--patterns", type=int, default=many)
    verb["exact"].add_argument("--catalogues", type=int, default=20)
    verb["simulate"].add_argument("--world", choices=("nothing", "clock"), required=True)
    verb["c3"].add_argument("--size", type=int, required=True)
    args = parser.parse_args(argv)
    start, code = time.process_time(), 0
    found: dict[str, Any] = {}
    if args.verb == "c1":
        found = first_ceiling()
    elif args.verb == "c2":
        found = second_ceiling(etas(*args.etas))
    elif args.verb == "exact":
        found = exact_check(args.catalogues, args.patterns)
        found["begun at event 250 less begun empty, nats an event"] = beginning_check(12, 400)
    elif args.verb == "summary":
        found = summary(args.work)
    elif args.verb == "simulate":
        other = etas(*args.etas)
        code = make(args.work, args.world, args.count, args.seconds,
                    lambda i: simulate_unit(args.world, other, i))  # fmt: skip
    elif args.verb == "c3":
        code = make(args.work, f"hidden-{args.size}-{args.patterns}", args.count, args.seconds,
                    lambda i: hidden_unit(args.size, i, args.patterns))  # fmt: skip
    else:
        code = make(args.work, f"map-{args.patterns}", args.count, args.seconds,
                    lambda i: map_unit(i, args.patterns, against_engine=i < 2))  # fmt: skip
    body = {
        "label": LABEL,
        "verb": args.verb,
        "done": code == 0,
        "processor_seconds": round(time.process_time() - start, 2),
        "results": found,
    }
    sys.stdout.write(json.dumps(body, indent=1) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main())

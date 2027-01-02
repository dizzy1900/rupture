"""How much "dependence on the parent" do independent magnitudes show? SYNTHETIC only.

``experiments/_magnitude-dependence-null/plan.md`` and ``formats.md`` declared the worlds, the
method, the cuts, the scores and the marks before this code; ``amendment-1.md`` corrected them
before any judged catalogue. This module follows a published
procedure as those pages read it; it is not the authors' program::

    python -m rupture.pipelines.magnitude_dependence_null tune --out FILE
    python -m rupture.pipelines.magnitude_dependence_null time --settings FILE --out FILE
    python -m rupture.pipelines.magnitude_dependence_null dev-marks --settings FILE --out FILE
    python -m rupture.pipelines.magnitude_dependence_null check-cases --out check.npz
    python -m rupture.pipelines.magnitude_dependence_null run --settings FILE --work DIR --seconds S

``run`` exits 3 while files remain. A finished file is not made again, and one made by other code,
another plan or other settings is refused. Only ``run`` draws catalogues below 900.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import numpy as np
from scipy import optimize, sparse, stats
from scipy.sparse import csgraph

from rupture.domain import completeness
from rupture.domain.common import sha256_hex
from rupture.pipelines import magnitude_dependence_worlds as worlds
from rupture.pipelines.magnitude_dependence_worlds import (
    CELL_X,
    CELL_Y,
    CELLS,
    JUDGED_END,
    M_STAR,
    M_TOP,
    PROCESSES,
    REACH_DAYS,
    REACH_KM,
    T_TARGETS,
    WORLDS,
    BoolArray,
    Events,
    FloatArray,
    IntArray,
    Observed,
    Occurrence,
    Settings,
    cell_of,
    cell_shares,
    curve_of,
    draw,
    least_k,
    observe,
    patch_of,
    ranges,
)

EXPERIMENT = Path(__file__).parents[3] / "experiments" / "_magnitude-dependence-null"
LAWS = ("2B", "SM", "SEP")
CUTS = ("C0", "C1", "C2", "C3a", "C3b")
GAINS = {"SM": ("2B", "SM"), "SEP": ("2B", "SEP"), "S0": ("SM", "SEP")}
ARM_O_WORLDS = ("A1", "R1", "PA39", "PA74", "PR39")
FINE_WORLDS = ("A4", "R5")
PRUNE = 1e-6
QUARTERS, FORWARD = 16, 10
SHIFTS = {"down": -0.25, "up": 0.25}
ETA_BOX, DELTA_BOX, SLOPE_BOX, LEAST_BETA = 0.5, 1.2, 1.0, 0.05
# a catalogue with more pairs is given up and recorded as failed: amendment 1, section 1
MOST_PAIRS, MOST_REDUCED_PAIRS = 300_000_000, 20_000_000
SHARE_HOUR, PUBLISHED_TARGETS = 0.057, 9568
ALPHAS_R = (1.6, 1.7, 1.8, 1.9, 2.0)
CELL_AREA = CELL_X * CELL_Y
BLOCK_ROWS, BLOCK_FLOATS, KEEP_PAIRS = 400, 2_000_000, 5_000_000
CONSTANT_BOX = ((0.01, 5.0), (0.0, 3.0), (1e-6, 1.0), (0.5, 1.5), (1e-5, 10.0))  # K alpha c p d
LEAST_RATE, MOST_RATE = 1e-9, 1e6  # a cell, events a day; the upper limit only stops overflow
LOGGED = np.array([True, False, True, False, True])


class Clock:
    """Processor seconds by part."""

    def __init__(self) -> None:
        self.parts: dict[str, float] = {}

    @contextmanager
    def __call__(self, part: str) -> Iterator[None]:
        began = time.process_time()
        yield
        self.parts[part] = self.parts.get(part, 0.0) + time.process_time() - began


# ------------------------------------------------------------------------- what the method sees
@dataclass(frozen=True)
class Sample:
    """Kept events in order of time. Targets are those from day 300: positions ``first`` on."""

    t: FloatArray
    x: FloatArray
    y: FloatArray
    k: IntArray
    step: float
    t_fit: float
    t_end: float

    @property
    def m(self) -> FloatArray:
        return np.asarray(self.k * self.step)

    @property
    def m_star(self) -> float:
        return 1.5 - self.step / 2.0

    @property
    def first(self) -> int:
        return int(np.searchsorted(self.t, T_TARGETS))

    @property
    def targets(self) -> int:
        return self.t.size - self.first

    @property
    def train(self) -> int:
        return int(np.searchsorted(self.t, self.t_fit)) - self.first

    @property
    def quarter(self) -> IntArray:
        """Of each test target."""
        t = self.t[self.first + self.train :]
        return np.floor(QUARTERS * (t - self.t_fit) / (self.t_end - self.t_fit)).astype(np.int64)


def sample_of(seen: Observed, settings: Settings) -> Sample:
    e, kept = seen.events, seen.kept
    step = WORLDS[seen.world].step
    return Sample(
        e.t[kept], e.x[kept], e.y[kept], seen.k[kept], step, settings.t_fit, settings.t_end
    )


# ------------------------------------------------------------------------- pairs
@dataclass(frozen=True)
class Block:
    """Candidate mothers of consecutive targets ``low`` to ``high``, in order of target."""

    low: int
    high: int
    row: IntArray  # target position
    source: IntArray  # position among the kept events
    dt: FloatArray
    r2: FloatArray


class Pairs:
    """Every source within 300 days and 50 km of every target, a block of targets at a time.

    The blocks are kept in memory only up to ``KEEP_PAIRS``; beyond it they are found again.
    """

    def __init__(self, sample: Sample) -> None:
        self.sample, self.count = sample, 0
        held: list[Block] | None = []
        for block in self._find():
            self.count += block.row.size
            if held is not None:
                held.append(block)
            if self.count > KEEP_PAIRS:
                held = None
            if self.count > MOST_PAIRS:
                msg = f"more than {MOST_PAIRS} candidate pairs"
                raise ValueError(msg)
        self._held = held

    def blocks(self) -> Iterator[Block]:
        return iter(self._held) if self._held is not None else self._find()

    def _find(self) -> Iterator[Block]:
        s, low = self.sample, 0
        while low < s.targets:
            at = s.first + low
            oldest = int(np.searchsorted(s.t, s.t[at] - REACH_DAYS))
            rows = max(1, min(BLOCK_ROWS, BLOCK_FLOATS // (at - oldest + BLOCK_ROWS)))
            high = min(low + rows, s.targets)
            j, i = slice(at, s.first + high), slice(oldest, s.first + high)
            r2 = (s.x[j, None] - s.x[None, i]) ** 2
            r2 += (s.y[j, None] - s.y[None, i]) ** 2
            dt = s.t[j, None] - s.t[None, i]
            near = np.flatnonzero((r2 <= REACH_KM**2) & (dt > 0.0) & (dt <= REACH_DAYS))
            row, source = np.divmod(near, r2.shape[1])
            yield Block(low, high, row + low, source + oldest, dt.ravel()[near], r2.ravel()[near])
            low = high


# ------------------------------------------------------------------------- the occurrence model
def _power(s: FloatArray | float, p: float) -> tuple[FloatArray, FloatArray]:
    """``(s^(1-p) - 1) / (1 - p)``, the logarithm at ``p = 1``, and its derivative in ``p``."""
    e, log = 1.0 - p, np.log(np.asarray(s))
    value = log if abs(e) < 1e-9 else np.expm1(e * log) / e
    if abs(e) < 1e-5:
        return value, -(log**2 / 2.0 + e * log**3 / 3.0)
    return value, -(log * np.exp(e * log) - value) / e


def pair_rate(
    law: Occurrence, magnitude: FloatArray, source: IntArray, dt: FloatArray, r2: FloatArray
) -> FloatArray:
    """``q`` of formats.md section 4: events a day and km^2 that each source gives its target."""
    spread = law.spread(magnitude)
    total = _power(REACH_DAYS + law.c, law.p)[0] - _power(law.c, law.p)[0]
    lead = law.mean_children(magnitude) * spread * (1.0 + spread / REACH_KM**2) / math.pi / total
    return np.asarray(
        lead[source] * np.exp(-law.p * np.log(dt + law.c)) / (r2 + spread[source]) ** 2
    )


class OccurrenceProblem:
    """The log-likelihood of formats.md section 4 on a given set of pairs, with its gradient.

    The vector is ``ln K, alpha, ln c, p, ln d`` and the logarithms of the forty cell rates.
    """

    def __init__(
        self, sample: Sample, row: IntArray, source: IntArray, dt: FloatArray, r2: FloatArray
    ) -> None:
        self.sample, self.row, self.source, self.dt, self.r2 = sample, row, source, dt, r2
        s = sample
        self.excess = s.m - 1.5
        first = slice(s.first, s.first + s.train)
        self.cell = cell_of(s.x[first], s.y[first])
        self.pair_excess = self.excess[source]
        early = s.t < s.t_fit
        self.until = np.minimum(s.t_fit - s.t[early], REACH_DAYS)
        self.since = np.maximum(T_TARGETS - s.t[early], 0.0)
        self.early_excess = self.excess[early]
        self.evaluations = 0

    @staticmethod
    def pack(law: Occurrence, rates: FloatArray) -> FloatArray:
        five = np.array([law.k, law.alpha, law.c, law.p, law.d])
        return np.concatenate((np.where(LOGGED, np.log(np.maximum(five, 1e-300)), five),
                               np.log(rates)))  # fmt: skip

    @staticmethod
    def unpack(theta: FloatArray) -> tuple[Occurrence, FloatArray]:
        five = [float(math.exp(v) if log else v) for v, log in zip(theta[:5], LOGGED, strict=True)]
        for n, (low, high) in enumerate(CONSTANT_BOX):  # exp(ln limit) may round past the limit
            five[n] = min(max(five[n], low), high)
        return Occurrence(*five), np.exp(theta[5:])

    def expected(self, law: Occurrence, rates: FloatArray) -> float:
        return float(self._expected(law, rates)[0])

    def _expected(self, law: Occurrence, rates: FloatArray) -> tuple[float, FloatArray]:
        """The expected number of training targets and its gradient."""
        days = self.sample.t_fit - T_TARGETS
        upper, upper_p = _power(self.until + law.c, law.p)
        lower, lower_p = _power(self.since + law.c, law.p)
        end, end_p = _power(REACH_DAYS + law.c, law.p)
        start, start_p = _power(law.c, law.p)
        total = end - start
        share = (upper - lower) / total
        children = law.k * np.exp(law.alpha * self.early_excess)
        by_source = children * share
        in_c = (self.until + law.c) ** -law.p - (self.since + law.c) ** -law.p
        total_c = (REACH_DAYS + law.c) ** -law.p - law.c**-law.p
        count = float(by_source.sum())
        gradient = np.empty(5 + CELLS)
        gradient[0] = count
        gradient[1] = by_source @ self.early_excess
        gradient[2] = law.c * float(children @ (in_c - share * total_c) / total)
        gradient[3] = children @ (upper_p - lower_p - share * (end_p - start_p)) / total
        gradient[4] = 0.0
        gradient[5:] = days * rates
        return count + days * float(rates.sum()), gradient

    def log_likelihood(self, theta: FloatArray) -> tuple[float, FloatArray]:
        value, gradient, _ = self._evaluate(theta)
        return value, gradient

    def _evaluate(self, theta: FloatArray) -> tuple[float, FloatArray, FloatArray]:
        """Value, gradient, and the sum of squares of each term's gradient (a rough curvature)."""
        self.evaluations += 1
        law, rates = self.unpack(theta)
        n, row = self.sample.train, self.row
        spread = law.spread(self.sample.m)
        end, end_p = _power(REACH_DAYS + law.c, law.p)
        start, start_p = _power(law.c, law.p)
        total = float(end - start)
        lead = law.mean_children(self.sample.m) * spread * (1.0 + spread / REACH_KM**2)
        lead /= math.pi * total
        pair_spread = spread[self.source]
        late = self.dt + law.c
        log_late = np.log(late)
        near = 1.0 / (self.r2 + pair_spread)
        q = lead[self.source] * np.exp(-law.p * log_late) * near * near
        background = rates[self.cell] / CELL_AREA
        rate = background + np.bincount(row, q, minlength=n)
        w = q / rate[row]
        total_c = (REACH_DAYS + law.c) ** -law.p - law.c**-law.p
        pulls = (
            w,
            w * self.pair_excess,
            w * (-law.p * law.c / late - law.c * total_c / total),
            w * (-log_late - float(end_p - start_p) / total),
            w * (1.0 + pair_spread / (REACH_KM**2 + pair_spread) - 2.0 * pair_spread * near),
        )
        own = background / rate
        expected, gradient = self._expected(law, rates)
        gradient = -gradient
        gradient[:5] += [float(v.sum()) for v in pulls]
        gradient[5:] += np.bincount(self.cell, own, minlength=CELLS)
        curvature = np.concatenate(
            (
                [float(w.sum())]
                + [float((v * v / np.maximum(w, 1e-300)).sum()) for v in pulls[1:]],
                np.bincount(self.cell, own * own, minlength=CELLS),
            )
        )
        return float(np.log(rate).sum()) - expected, gradient, curvature


@dataclass(frozen=True)
class OccurrenceFit:
    law: Occurrence
    rates: FloatArray  # events a day in each cell
    log_likelihood: float  # on the reduced pairs
    expected: float
    converged: bool
    on_edge: bool
    evaluations: int
    pairs: int


def reduced_pairs(
    sample: Sample, pairs: Pairs, start: Occurrence, rates: FloatArray
) -> tuple[IntArray, IntArray, FloatArray, FloatArray]:
    """The training pairs the search runs on: those that matter at the starting constants."""
    wide, cell = replace(start, d=10.0 * start.d), cell_of(sample.x, sample.y)[sample.first :]
    floor, m, rows = 1e-4 * rates[cell] / CELL_AREA, sample.m, []
    total = 0
    for b in pairs.blocks():
        if b.low >= sample.train:
            break
        q = np.maximum(
            pair_rate(start, m, b.source, b.dt, b.r2), pair_rate(wide, m, b.source, b.dt, b.r2)
        )
        use = (q >= floor[b.row]) & (b.row < sample.train)
        rows.append((b.row[use], b.source[use], b.dt[use], b.r2[use]))
        total += int(use.sum())
        if total > MOST_REDUCED_PAIRS:
            msg = f"more than {MOST_REDUCED_PAIRS} pairs in the occurrence search"
            raise ValueError(msg)
    row, source, dt, r2 = (np.concatenate(c) for c in zip(*rows, strict=True))
    return row, source, dt, r2


def fit_occurrence(
    sample: Sample, pairs: Pairs, start: Occurrence, start_rates: FloatArray
) -> OccurrenceFit:
    """Maximum likelihood on the training targets, every variable scaled by its rough error."""
    problem = OccurrenceProblem(sample, *reduced_pairs(sample, pairs, start, start_rates))
    origin = problem.pack(start, start_rates)
    bounds = [
        (math.log(a), math.log(b)) if log else (a, b)
        for (a, b), log in zip(CONSTANT_BOX, LOGGED, strict=True)
    ]
    bounds += [(math.log(LEAST_RATE), math.log(MOST_RATE))] * CELLS
    low, high = np.asarray(bounds).T
    scale = 1.0 / np.sqrt(np.maximum(problem._evaluate(origin)[2], 1.0))

    def down(z: FloatArray) -> tuple[float, FloatArray]:
        value, gradient = problem.log_likelihood(origin + scale * z)
        return -value, -gradient * scale

    found = optimize.minimize(
        down,
        np.zeros(origin.size),
        jac=True,
        method="L-BFGS-B",
        bounds=np.column_stack(((low - origin) / scale, (high - origin) / scale)),
        options={"maxcor": 30, "ftol": 1e-14, "gtol": 1e-6, "maxiter": 1000, "maxfun": 2000},
    )
    law, rates = problem.unpack(np.clip(origin + scale * found.x, low, high))
    five = (law.k, law.alpha, law.c, law.p, law.d)
    edge = any(
        abs(v - limit) <= 1e-6 * max(abs(limit), 1e-300)
        for v, box in zip(five, CONSTANT_BOX, strict=True)
        for limit in box
    )
    return OccurrenceFit(
        law,
        rates,
        -float(found.fun),
        problem.expected(law, rates),
        bool(found.success),
        edge,
        problem.evaluations,
        problem.row.size,
    )


# ------------------------------------------------------------------------- weights
@dataclass(frozen=True)
class Mixture:
    """For every target the weight of the background and of each size of mother.

    Mothers of one reported magnitude are added up: no law of section 5 tells them apart.
    """

    w0: FloatArray
    row: IntArray  # target position, in order
    key: IntArray  # index into ``size``
    w: FloatArray
    size: FloatArray  # the mothers' magnitudes
    largest: FloatArray  # largest weight of one source, before pruning
    squares: FloatArray  # sum of squared source weights, before pruning
    log_rate: float  # sum over training targets of the log of the total rate, all pairs


def weigh(
    sample: Sample, pairs: Pairs, law: Occurrence, rates: FloatArray, prune: float
) -> Mixture:
    """Arms O and F. The target's own magnitude is nowhere used."""
    m, n = sample.m, sample.targets
    least, span = int(sample.k.min()), int(np.ptp(sample.k)) + 1
    background = rates[cell_of(sample.x, sample.y)[sample.first :]] / CELL_AREA
    w0, largest, squares, rate = np.ones(n), np.zeros(n), np.zeros(n), background.copy()
    rows, keys, weights = [], [], []
    for b in pairs.blocks():
        here, count = slice(b.low, b.high), b.high - b.low
        q = pair_rate(law, m, b.source, b.dt, b.r2)
        row = b.row - b.low
        rate[here] += np.bincount(row, q, minlength=count)
        w = q / rate[b.row]
        w0[here] = background[here] / rate[here]
        squares[here] = np.bincount(row, w * w, minlength=count)
        if row.size:
            starts = np.flatnonzero(np.diff(row, prepend=-1))
            largest[b.low + row[starts]] = np.maximum.reduceat(w, starts)
        key = row * span + sample.k[b.source] - least
        if prune > 0.0:
            use = w >= prune
            key, w = key[use], w[use]
        dense = np.bincount(key, w, minlength=count * span).reshape(count, span)
        if prune > 0.0:
            left = w0[here] + dense.sum(axis=1)
            w0[here] /= left
            dense /= left[:, None]
        at, source_key = np.nonzero(dense)
        rows.append(at + b.low)
        keys.append(source_key)
        weights.append(dense[at, source_key])
    log_rate = float(np.log(rate[: sample.train]).sum())
    size = np.asarray((least + np.arange(span)) * sample.step, np.float64)
    return Mixture(
        w0,
        np.concatenate(rows),
        np.concatenate(keys),
        np.concatenate(weights),
        size,
        largest,
        squares,
        log_rate,
    )


def true_tree(seen: Observed, sample: Sample) -> Mixture:
    """Arm T: the true mother with her true magnitude, kept or not."""
    parent = seen.events.parent[seen.kept][sample.first :]
    child = np.flatnonzero(parent >= 0)
    one = (parent >= 0).astype(np.float64)
    return Mixture(1.0 - one, child, np.arange(child.size), np.ones(child.size),
                   seen.events.u[parent[child]], one, one, math.nan)  # fmt: skip


# ------------------------------------------------------------------------- the magnitude laws
def local_exponents(sample: Sample, area: IntArray, areas: int) -> FloatArray:
    """The regularised exponent of each cell or patch, from kept events before ``T_fit``."""
    before = sample.t < sample.t_fit
    excess = sample.m[before] - sample.m_star
    n = np.bincount(area[before], minlength=areas)
    total = np.bincount(area[before], excess, minlength=areas)
    return np.asarray((n + 50.0) / (total + 50.0 * excess.sum() / excess.size))


def _integral(beta: FloatArray, x1: FloatArray, width: float) -> tuple[FloatArray, FloatArray]:
    """``exp(-beta x)`` integrated from ``x1`` over ``width``, and its derivative in ``beta``."""
    at = np.exp(-beta * x1)
    if math.isinf(width):
        value = at / beta
        return value, -value * (x1 + 1.0 / beta)
    value = -at * np.expm1(-beta * width) / beta
    return value, -value * (x1 + 1.0 / beta) + at * width * np.exp(-beta * width) / beta


class Table:
    """A mixture joined to the local exponents: one column for each (area, size of mother)."""

    def __init__(self, mixture: Mixture, m_star: float, area: IntArray, local: FloatArray) -> None:
        self.mixture, self.m_star, self.base = mixture, m_star, local[area]
        sizes = mixture.size.size
        code = area[mixture.row] * sizes + mixture.key
        used = np.flatnonzero(np.bincount(code, minlength=1))
        place = np.zeros(int(used[-1]) + 1 if used.size else 1, np.int64)
        place[used] = np.arange(used.size)
        self.column = place[code]
        self.column_base = local[used // max(sizes, 1)]
        self.size = mixture.size[used % max(sizes, 1)]
        self.pointer = np.searchsorted(mixture.row, np.arange(mixture.w0.size + 1))

    def inside(self, law: str, theta: FloatArray) -> float:
        """The smallest exponent any source of any target would have."""
        if not self.size.size:
            return math.inf
        scaled = self.column_base * math.exp(theta[0])
        if law == "SM":
            return float((scaled * np.exp(theta[2] * (self.size - 2.5))).min())
        return float(scaled.min()) - (abs(float(theta[2])) if law == "2B" else 0.0)


class Masses:
    """The forecast's probability that a magnitude falls in ``[x1, x1 + width)`` above ``m*``,
    for some rows of a table: value and gradient under each law."""

    def __init__(
        self, table: Table, rows: IntArray, x1: FloatArray, width: float, shift: float = 0.0
    ) -> None:
        self.table, self.x1, self.width = table, x1, width
        self.base, self.w0 = table.base[rows], table.mixture.w0[rows]
        count = table.pointer[rows + 1] - table.pointer[rows]
        self.row = np.repeat(np.arange(rows.size), count)
        offset = table.pointer[rows] - (np.cumsum(count) - count)
        pick = np.arange(self.row.size) + offset[self.row]
        self.column, self.w = table.column[pick], table.mixture.w[pick]
        self.sources = np.bincount(self.row, self.w, minlength=rows.size)
        # a mother below the cut after a shift acts as one at the cut: section 5, shift placebo
        self.a = np.maximum(table.size + shift - table.m_star, 0.0)
        a, x = self.a[self.column], x1[self.row]
        above, below = a >= x + width, a <= x
        self.lower = self._matrix(above)
        self.upper = self._matrix(below & ~above)
        self.middle = self._matrix(~above & ~below)

    def _matrix(self, use: BoolArray) -> Any:
        pointer = np.concatenate(
            ([0], np.cumsum(np.bincount(self.row[use], minlength=self.w0.size)))
        )
        shape = (self.w0.size, self.a.size)
        return sparse.csr_matrix((self.w[use], self.column[use], pointer), shape=shape)

    def _background(self, eta: float) -> tuple[FloatArray, FloatArray]:
        beta = self.base * math.exp(eta)
        value, slope = _integral(beta, self.x1, self.width)
        return self.w0 * beta * value, self.w0 * beta * (value + beta * slope)

    def under(self, law: str, theta: FloatArray) -> tuple[FloatArray, FloatArray]:
        value, by_eta_b = self._background(float(theta[1]))
        rest, by_eta_a, by_third = {"2B": self._two_branch, "SM": self._smooth, "SEP": self._plain}[
            law
        ](theta)
        columns = (by_eta_a, by_eta_b) if law == "SEP" else (by_eta_a, by_eta_b, by_third)
        return value + rest, np.column_stack(columns)

    def _plain(self, theta: FloatArray) -> tuple[FloatArray, FloatArray, FloatArray]:
        beta = self.base * math.exp(theta[0])
        value, slope = _integral(beta, self.x1, self.width)
        rest = self.sources * beta
        return rest * value, rest * (value + beta * slope), rest

    def _smooth(self, theta: FloatArray) -> tuple[FloatArray, FloatArray, FloatArray]:
        lever = self.table.size - 2.5
        beta = self.table.column_base * np.exp(theta[0] + theta[2] * lever)
        x, n = self.x1[self.row], self.w0.size
        at = self.w * np.exp(-beta[self.column] * x)
        by_beta = -x * at
        if not math.isinf(self.width):
            left = np.exp(-beta * self.width)
            gone = -np.expm1(-beta * self.width)
            by_beta = by_beta * gone[self.column] + at * (self.width * left)[self.column]
            at = at * gone[self.column]
        by_beta = by_beta * beta[self.column]
        return (
            np.bincount(self.row, at, minlength=n),
            np.bincount(self.row, by_beta, minlength=n),
            np.bincount(self.row, by_beta * lever[self.column], minlength=n),
        )

    def _two_branch(self, theta: FloatArray) -> tuple[FloatArray, FloatArray, FloatArray]:
        """Each pair's share is a product of a term of its row and one of its column."""
        centre, delta, a = self.table.column_base * math.exp(theta[0]), float(theta[2]), self.a
        low, high = centre - delta, centre + delta
        at, under = np.exp(-low * a), -np.expm1(-low * a) / low
        z = under + at / high
        z_low, z_high = (a * at - under) / low - a * at / high, -at / high**2
        one = 1.0 / z
        tilt = np.exp((high - low) * a) / z
        corner = at * (1.0 / high - 1.0 / low) / z

        def stack(v: FloatArray, by_low: FloatArray, by_high: FloatArray) -> FloatArray:
            return np.column_stack((v, centre * (by_low + by_high), by_high - by_low))

        ones = stack(one, -z_low * one**2, -z_high * one**2)
        tilts = stack(tilt, -tilt * (a + z_low / z), tilt * (a - z_high / z))
        corners = stack(
            corner,
            -corner * (a + z_low / z) + at / low**2 / z,
            -corner * z_high / z - at / high**2 / z,
        )
        row_centre = self.base * math.exp(theta[0])
        row_low, row_high = row_centre - delta, row_centre + delta

        def product(row: tuple[FloatArray, FloatArray], sign: float, sums: FloatArray) -> None:
            """Add ``row term * column sums``; ``sign`` is the row exponent's slope in delta."""
            value, slope = row
            total[:, 0] += value * sums[:, 0]
            total[:, 1] += value * sums[:, 1] + row_centre * slope * sums[:, 0]
            total[:, 2] += value * sums[:, 2] + sign * slope * sums[:, 0]

        total = np.zeros((self.w0.size, 3))
        below = _integral(row_low, self.x1, self.width)
        above = _integral(row_high, self.x1, self.width)
        if self.lower.nnz:
            product(below, -1.0, self.lower @ ones)
        if self.upper.nnz:
            product(above, 1.0, self.upper @ tilts)
        if self.middle.nnz:
            product(_integral(row_low, self.x1, math.inf), -1.0, self.middle @ ones)
            if not math.isinf(self.width):
                value, slope = _integral(row_high, self.x1 + self.width, math.inf)
                product((-value, -slope), 1.0, self.middle @ tilts)
            total += self.middle @ corners
        return total[:, 0], total[:, 1], total[:, 2]


class Scorer:
    """``ln P`` of section 5 for a run of targets, with a threshold for each."""

    def __init__(
        self, sample: Sample, table: Table, rows: IntArray, threshold: IntArray, shift: float = 0.0
    ) -> None:
        least, k = least_k(sample.step), sample.k[sample.first :]
        self.table = table
        x1 = np.asarray((k[rows] - least) * sample.step, np.float64)
        self.bins = Masses(table, rows, x1, sample.step, shift)
        self.raised = np.flatnonzero(threshold[rows] > least)
        raised = rows[self.raised]
        x = np.asarray((threshold[raised] - least) * sample.step, np.float64)
        self.above = Masses(table, raised, x, math.inf, shift) if raised.size else None

    def log_p(self, law: str, theta: FloatArray) -> tuple[FloatArray, FloatArray]:
        value, gradient = self.bins.under(law, theta)
        log, gradient = np.log(value), gradient / value[:, None]
        if self.above is not None:
            value, slope = self.above.under(law, theta)
            log[self.raised] -= np.log(value)
            gradient[self.raised] -= slope / value[:, None]
        return log, gradient


def climb(
    objective: Callable[[FloatArray], tuple[float, FloatArray]],
    low: FloatArray,
    high: FloatArray,
    allowed: Callable[[FloatArray], float],
) -> tuple[FloatArray, bool]:
    """Newton's method from 0 inside a box, until a step is under 1e-8; False if it stalls.

    The second derivatives are differences of the analytic gradient.
    """
    theta = np.zeros(low.size)
    value, gradient = objective(theta)
    hessian, last = np.zeros((low.size, low.size)), math.inf
    for _ in range(100):
        if last > 1e-3:
            for n in range(low.size):
                moved = theta.copy()
                moved[n] += 1e-5
                hessian[n] = (objective(moved)[1] - gradient) / 1e-5
        free = ~(((theta <= low) & (gradient < 0.0)) | ((theta >= high) & (gradient > 0.0)))
        if not free.any():
            return theta, True
        root, axes = np.linalg.eigh((hessian + hessian.T)[np.ix_(free, free)] / 2.0)
        size = np.maximum(np.abs(root), 1e-8 * np.abs(root).max() + 1e-12)
        step = np.zeros(low.size)
        step[free] = axes @ ((axes.T @ gradient[free]) / size)
        for _ in range(40):
            trial = np.clip(theta + step, low, high)
            if allowed(trial) >= 0.0:
                new, slope = objective(trial)
                if math.isfinite(new) and new >= value - 1e-9:
                    break
            step /= 2.0
        else:
            return theta, False
        last = float(np.abs(trial - theta).max())
        theta, value, gradient = trial, new, slope
        if last < 1e-8:
            return theta, bool(np.abs(gradient[free] * step[free]).max() < 1e-6)
    return theta, False


def fit_law(law: str, scorer: Scorer, eligible: BoolArray) -> tuple[FloatArray, bool]:
    """Maximum likelihood of one magnitude law over the eligible training targets."""
    third = {"2B": [DELTA_BOX], "SM": [SLOPE_BOX], "SEP": []}[law]
    high = np.array([ETA_BOX, ETA_BOX, *third])

    def objective(theta: FloatArray) -> tuple[float, FloatArray]:
        log, gradient = scorer.log_p(law, theta)
        return float(log[eligible].sum()), np.asarray(gradient[eligible].sum(axis=0))

    def allowed(theta: FloatArray) -> float:
        return scorer.table.inside(law, theta) - LEAST_BETA

    theta, done = climb(objective, -high, high, allowed)
    if done:
        return theta, True
    # the optimum lies where an exponent is at its least: a constrained search from there
    found = optimize.minimize(
        lambda v: (-objective(v)[0], -objective(v)[1]),
        theta,
        jac=True,
        method="SLSQP",
        bounds=np.column_stack((-high, high)),
        constraints=[{"type": "ineq", "fun": allowed}],
        options={"ftol": 1e-12, "maxiter": 200},
    )
    better = found.success and allowed(found.x) >= -1e-9 and -found.fun >= objective(theta)[0]
    return (np.asarray(found.x), True) if better else (theta, False)


# ------------------------------------------------------------------------- cuts and scores
@dataclass(frozen=True)
class Cut:
    eligible: BoolArray  # every target
    threshold: IntArray  # C_j in units of the step
    refitted: bool = True


def _followers(
    sample: Sample, source: IntArray, days: FloatArray | float, km: float
) -> Iterator[tuple[IntArray, IntArray, FloatArray]]:
    """(source, target position, delay) of targets within ``days`` after and ``km`` of a source."""
    t, x, y = sample.t, sample.x, sample.y
    low = np.maximum(np.searchsorted(t, t[source], "right"), sample.first)
    high = np.searchsorted(t, t[source] + np.asarray(days) * (1.0 + 1e-9) + 1e-9, "right")
    for who, j in ranges(low, high):
        i = source[who]
        near = (x[i] - x[j]) ** 2 + (y[i] - y[j]) ** 2 <= km**2
        i, j_near = i[near], j[near]
        yield i, j_near - sample.first, t[j_near] - t[i]


def follows(sample: Sample, magnitude: float, days: float) -> BoolArray:
    """Targets with an event of ``magnitude`` or more within 20 km and ``days`` before them."""
    out = np.zeros(sample.targets, np.bool_)
    large = np.flatnonzero(sample.k >= round(magnitude / sample.step))
    for _, j, dt in _followers(sample, large, days, 20.0):
        out[j[dt <= days]] = True
    return out


def dynamic_threshold(sample: Sample) -> IntArray:
    """``C_j`` of cut C1, in units of the step."""
    curve, m = curve_of(worlds.DECLARED), sample.m
    out = np.full(sample.targets, least_k(sample.step))
    horizon = curve.influence_days(m, 1.5 - 0.2)
    for i, j, dt in _followers(sample, np.arange(m.size), horizon, 20.0):
        e = curve.mc_after(m[i], dt) + 0.2
        np.maximum.at(out, j, np.ceil(e / sample.step - 1e-9).astype(np.int64))
    return out


def crowded(sample: Sample, limit: float) -> BoolArray:
    """Targets whose ten preceding events within 20 km came at more than ``limit`` a day."""
    count = np.zeros(sample.targets, np.int64)
    for _, j, dt in _followers(sample, np.arange(sample.t.size), 10.0 / limit, 20.0):
        count += np.bincount(j[10.0 / dt > limit], minlength=count.size)
    return count >= 10


def make_cuts(sample: Sample) -> dict[str, Cut]:
    plain = np.full(sample.targets, least_k(sample.step))
    raised = dynamic_threshold(sample)
    return {
        "C0": Cut(np.ones(sample.targets, np.bool_), plain),
        "C1": Cut(sample.k[sample.first :] >= raised, raised),
        "C2": Cut(~follows(sample, 4.0, 1.0 / 24.0), plain, refitted=False),
        "C3a": Cut(~crowded(sample, 100.0), plain),
        "C3b": Cut(~crowded(sample, 200.0), plain),
    }


@dataclass(frozen=True)
class Links:
    """Test targets within 1 km and 1 day of each other."""

    a: IntArray
    b: IntArray

    def components(self, eligible: BoolArray) -> IntArray:
        """The component of each eligible target, linked through eligible targets only."""
        use = eligible[self.a] & eligible[self.b]
        place = np.cumsum(eligible) - 1
        n = int(eligible.sum())
        graph = sparse.coo_matrix(
            (np.ones(int(use.sum())), (place[self.a[use]], place[self.b[use]])), shape=(n, n)
        )
        return np.asarray(csgraph.connected_components(graph, directed=False)[1], np.int64)


def link(t: FloatArray, x: FloatArray, y: FloatArray) -> Links:
    rows = [(np.zeros(0, np.int64), np.zeros(0, np.int64))]
    high = np.searchsorted(t, t + 1.0 + 1e-9, "right")
    for i, j in ranges(np.arange(1, t.size + 1), high):
        near = ((x[i] - x[j]) ** 2 + (y[i] - y[j]) ** 2 <= 1.0) & (t[j] - t[i] <= 1.0)
        rows.append((i[near], j[near]))
    a, b = (np.concatenate(c) for c in zip(*rows, strict=True))
    return Links(a, b)


def standard_error(d: FloatArray, component: IntArray) -> float:
    """The printed standard error of ``sum(d)``; not a number with fewer than two components."""
    if not d.size or component.max() == 0:
        return math.nan
    number = int(component.max()) + 1
    sums = np.bincount(component, d - d.mean(), minlength=number)
    return math.sqrt(number / (number - 1.0) * float(sums @ sums))


Logs = dict[str, FloatArray]  # ln P of every test target under each law
Fits = dict[str, FloatArray]


@dataclass(frozen=True)
class Scored:
    """One arm, cut and variant: fitted parameters, and ``ln P`` of every test target."""

    fits: Fits
    logs: Logs
    eligible: BoolArray  # test targets
    train: int
    converged: bool
    shifted: Logs = field(default_factory=dict)

    def d(self, gain: str) -> FloatArray:
        a, b = GAINS[gain]
        return np.asarray((self.logs[a] - self.logs[b])[self.eligible])

    def total(self, gain: str) -> float:
        return float(self.d(gain).sum())

    def positive(self) -> Scored:
        """Variant ``pos``: where the free contrast is negative, the two-branch fit is SEP."""
        if self.fits["2B"][2] >= 0.0:
            return replace(self, shifted={})
        fits = self.fits | {"2B": np.append(self.fits["SEP"], 0.0)}
        return replace(self, fits=fits, logs=self.logs | {"2B": self.logs["SEP"]}, shifted={})


def score_arm(
    sample: Sample, table: Table, cuts: dict[str, Cut], *, shifts: bool
) -> dict[str, Scored]:
    """Fit on the training targets and score the test targets, for every cut given."""
    train, test = np.arange(sample.train), np.arange(sample.train, sample.targets)
    scorers: dict[bytes, tuple[Scorer, Scorer, dict[str, Scorer]]] = {}
    out: dict[str, Scored] = {}
    for name, cut in cuts.items():
        kind = cut.threshold.tobytes()
        if kind not in scorers:
            scorers[kind] = (
                Scorer(sample, table, train, cut.threshold),
                Scorer(sample, table, test, cut.threshold),
                {s: Scorer(sample, table, test, cut.threshold, v) for s, v in SHIFTS.items()}
                if shifts
                else {},
            )
        fitter, scorer, moved = scorers[kind]
        eligible = cut.eligible[test]
        if not cut.refitted:
            out[name] = replace(out["C0"], eligible=eligible)
            continue
        found = {law: fit_law(law, fitter, cut.eligible[train]) for law in LAWS}
        fits = {law: theta for law, (theta, _) in found.items()}
        out[name] = Scored(
            fits,
            {law: scorer.log_p(law, theta)[0] for law, theta in fits.items()},
            eligible,
            int(cut.eligible[train].sum()),
            all(done for _, done in found.values()),
            {s: m.log_p("2B", fits["2B"])[0] for s, m in moved.items()},
        )
    return out


def number(value: float) -> float | None:
    return float(value) if math.isfinite(value) else None


def _window(scored: Scored, links: Links, use: BoolArray) -> dict[str, Any]:
    """``N``, ``L`` and the three gains with their printed errors over some test targets."""
    within = replace(scored, eligible=scored.eligible & use)
    component = links.components(within.eligible)
    out: dict[str, Any] = {"N": component.size, "L": int(component.max(initial=-1)) + 1}
    for gain in GAINS:
        d = within.d(gain)
        g, se = float(d.sum()), standard_error(d, component)
        out[f"G_{gain}"], out[f"SE_{gain}"] = g, number(se)
        out[f"z_{gain}"] = number(g / se) if se > 0.0 else None
    return out


def shift_loss(scored: Scored, use: BoolArray) -> list[float]:
    """Loss of the corner moved down and up, over eligible test targets in ``use``."""
    pick = scored.eligible & use
    return [float((scored.logs["2B"] - scored.shifted[s])[pick].sum()) for s in SHIFTS]


def summary(scored: Scored, sample: Sample, links: Links) -> dict[str, Any]:
    everything, quarter = np.ones(scored.eligible.size, np.bool_), sample.quarter
    out: dict[str, Any] = {
        "n_train": scored.train,
        "fit": {law: [float(v) for v in theta] for law, theta in scored.fits.items()},
        "converged": scored.converged,
        **_window(scored, links, everything),
        "forward": _window(scored, links, quarter < FORWARD),
    }
    q = quarter[scored.eligible]
    out["quarters"] = {"N": np.bincount(q, minlength=QUARTERS).tolist()}
    for gain in ("SM", "SEP"):
        sums = np.bincount(q, scored.d(gain), minlength=QUARTERS)
        out["quarters"][f"G_{gain}"] = sums.tolist()
    if scored.shifted:
        out["shift_loss"] = shift_loss(scored, everything)
    return out


def classes(sample: Sample) -> dict[str, BoolArray]:
    """Test targets by what came just before them: near, hour, later."""
    test = slice(sample.train, None)
    near = follows(sample, 3.0, 2.0 / 1440.0)[test]
    hour = follows(sample, 3.0, 1.0 / 24.0)[test] & ~near
    return {"near": near, "hour": hour, "later": ~near & ~hour}


def where_gain_sits(scored: Scored, sample: Sample) -> dict[str, list[float]]:
    d = scored.logs["2B"] - scored.logs["SM"]
    return {
        name: [float(d[use & scored.eligible].sum()), int((use & scored.eligible).sum())]
        for name, use in classes(sample).items()
    }


# ------------------------------------------------------------------------- one catalogue, one world
def occurrence_record(fit: OccurrenceFit, all_pairs: float) -> dict[str, Any]:
    law = fit.law
    return {
        "K": law.k,
        "alpha": law.alpha,
        "c": law.c,
        "p": law.p,
        "d": law.d,
        "rates": fit.rates.tolist(),
        "loglik_reduced": fit.log_likelihood,
        "loglik_all": all_pairs,
        "on_edge": fit.on_edge,
        "converged": fit.converged,
        "evaluations": fit.evaluations,
        "pairs_reduced": fit.pairs,
    }


def analyse(
    seen: Observed, settings: Settings, *, arm_o: bool, fine: bool, clock: Clock
) -> dict[str, Any]:
    """Every arm, cut and variant of one world's catalogue, as formats.md section 5 lists them."""
    sample = sample_of(seen, settings)
    process = seen.events.process
    law, rates = settings.occurrence(process), settings.background[process] * cell_shares()
    with clock("pairs"):
        pairs = Pairs(sample)
    with clock("occurrence fit"):
        fit = fit_occurrence(sample, pairs, law, rates)
    with clock("weights"):
        mixtures = {"F": weigh(sample, pairs, fit.law, fit.rates, PRUNE)}
        if arm_o:
            mixtures["O"] = weigh(sample, pairs, law, rates, PRUNE)
        mixtures["T"] = true_tree(seen, sample)
    with clock("cuts and links"):
        cuts = make_cuts(sample)
        test = slice(sample.first + sample.train, None)
        links = link(sample.t[test], sample.x[test], sample.y[test])
        cell, patch = cell_of(sample.x, sample.y), patch_of(sample.x, sample.y)
        local = local_exponents(sample, cell, CELLS)
    arms: dict[str, Any] = {}
    for arm, mixture in mixtures.items():
        with clock(f"magnitudes {arm}"):
            table = Table(mixture, sample.m_star, cell[sample.first :], local)
            used = cuts if arm == "F" else {"C0": cuts["C0"]}
            scored = score_arm(sample, table, used, shifts=arm == "F")
            arms[arm] = {c: {"free": summary(s, sample, links)} for c, s in scored.items()}
            if arm != "F":
                continue
            for c, s in scored.items():
                arms[arm][c]["pos"] = summary(s.positive(), sample, links)
            free = arms[arm]["C0"]["free"]
            free["shift_loss_forward"] = shift_loss(scored["C0"], sample.quarter < FORWARD)
            free["classes"] = where_gain_sits(scored["C0"], sample)
            if fine:
                with clock("magnitudes F fine"):
                    local_fine = local_exponents(sample, patch, worlds.PATCHES)
                    table = Table(mixture, sample.m_star, patch[sample.first :], local_fine)
                    one = score_arm(sample, table, {"C0": cuts["C0"]}, shifts=False)["C0"]
                    arms[arm]["C0"]["fine"] = summary(one, sample, links)
    e = seen.events
    visible = (e.t >= 0.0) & (e.u >= M_STAR)
    return {
        "counts": {
            "events": e.t.size,
            "events_from_day_0": int(visible.sum()),
            "kept": sample.t.size,
            "train": sample.train,
            "test": sample.targets - sample.train,
            "share_not_detected": 1.0 - float(seen.detected[visible].mean()),
            "pairs": pairs.count,
            "cuts": {
                name: {
                    "train": int(cut.eligible[: sample.train].sum()),
                    "test": int(cut.eligible[sample.train :].sum()),
                }
                for name, cut in cuts.items()
            },
        },
        "local_exponents": local.tolist(),
        "occurrence": occurrence_record(fit, mixtures["F"].log_rate - fit.expected),
        "arms": arms,
    }


class Catalogues:
    """Draws a process once for all worlds that see it at one index."""

    def __init__(self, settings: Settings, *, judged: bool) -> None:
        self.settings, self.judged = settings, judged
        self._index, self._drawn = -1, dict[str, Events]()

    def events(self, process: str, index: int) -> Events:
        if index != self._index:
            self._index, self._drawn = index, {}
        if process not in self._drawn:
            self._drawn[process] = draw(process, index, self.settings, judged=self.judged)
        return self._drawn[process]


def make_result(
    index: int, world: str, source: Catalogues, *, arm_o: bool, fine: bool
) -> dict[str, Any]:
    """The record of one (index, world). A failure of the arithmetic is recorded, not hidden."""
    began, clock = time.process_time(), Clock()
    record: dict[str, Any] = {"synthetic": True, "index": index, "world": world}
    try:
        with clock("draw and observe"):
            seen = observe(source.events(WORLDS[world].process, index), world, source.settings)
        record |= analyse(seen, source.settings, arm_o=arm_o, fine=fine, clock=clock)
    except (ValueError, FloatingPointError, np.linalg.LinAlgError) as error:
        record["failed"] = repr(error)
    record["seconds_by_part"] = clock.parts
    record["seconds"] = time.process_time() - began
    return record


# ------------------------------------------------------------------------- the judged run
SETTINGS_KEYS = ("alpha_r", "background", "catalogues", "worlds", "worlds_with_arm_o", "fine")


def read_settings(path: Path | None) -> tuple[dict[str, Any], Settings]:
    """A settings file, checked; without one, the plan's values before tuning."""
    if path is None:
        raw: dict[str, Any] = {}
        return raw, Settings()
    raw = json.loads(path.read_text())
    background = Settings().background | raw["background"]
    unknown = set(background) - set(PROCESSES)
    if unknown:
        msg = f"{path} names unknown processes: {sorted(unknown)}"
        raise ValueError(msg)
    return raw, Settings(alpha_r=float(raw["alpha_r"]), background=background)


def check_judged(raw: dict[str, Any]) -> None:
    """The judged run needs every choice of amendment 2 written down."""
    missing = [key for key in SETTINGS_KEYS if key not in raw]
    if missing:
        msg = f"the settings file does not give {', '.join(missing)}"
        raise ValueError(msg)
    unknown = [w for w in (*raw["worlds"], *raw["worlds_with_arm_o"]) if w not in WORLDS]
    unknown += [WORLDS[w].process for w in raw["worlds"] if w in WORLDS
                and WORLDS[w].process not in raw["background"]]  # fmt: skip
    if unknown:
        msg = f"unknown worlds, or processes without a background: {unknown}"
        raise ValueError(msg)
    if not set(raw["worlds_with_arm_o"]) <= set(ARM_O_WORLDS):
        msg = f"arm O is defined only in {ARM_O_WORLDS}"
        raise ValueError(msg)
    if not 0 < int(raw["catalogues"]) <= JUDGED_END:
        msg = f"between 1 and {JUDGED_END} catalogues can be judged"
        raise ValueError(msg)


def stamp(settings_file: Path, experiment: Path = EXPERIMENT) -> dict[str, str]:
    """What every result file of a run must share: program, plan with amendments, settings."""
    program = (Path(str(worlds.__file__)), Path(__file__), Path(str(completeness.__file__)))
    plan = (
        experiment / "plan.md",
        experiment / "formats.md",
        *sorted(experiment.glob("amendment-*.md")),
    )
    return {
        "program": sha256_hex(b"".join(p.read_bytes() for p in program)),
        "plan": sha256_hex(b"".join(p.read_bytes() for p in plan)),
        "settings": sha256_hex(settings_file.read_bytes()),
    }


def result_name(index: int, world: str) -> str:
    return f"w{WORLDS[world].number:02d}-{index:04d}.json"


def run(settings_file: Path, work: Path, seconds: float) -> bool:
    """Make result files until the processor time is used. True when none is left."""
    raw, settings = read_settings(settings_file)
    check_judged(raw)
    mine, began = stamp(settings_file), time.process_time()
    work.mkdir(parents=True, exist_ok=True)
    source = Catalogues(settings, judged=True)
    for index in range(int(raw["catalogues"])):
        for world in raw["worlds"]:
            path = work / result_name(index, world)
            if path.exists():
                if json.loads(path.read_text())["stamp"] != mine:
                    msg = f"{path} was made by other code, plan or settings; use another directory"
                    raise RuntimeError(msg)
                continue
            if time.process_time() - began >= seconds:
                return False
            record = make_result(
                index,
                world,
                source,
                arm_o=world in raw["worlds_with_arm_o"],
                fine=bool(raw["fine"]) and world in FINE_WORLDS,
            )
            partial = path.with_suffix(".part")
            partial.write_text(json.dumps({"stamp": mine, **record}, allow_nan=False))
            partial.replace(path)
    return True


# ------------------------------------------------------------------------- tuning and timing
TUNED = {"A0": "A1", "A4": "A4", "A7": "A7", "R0": "R2a", "R5": "R5", "A39": "PA39",
         "A74": "PA74", "R39": "PR39a", "R74": "PR74b"}  # fmt: skip


def tune(indices: range = range(JUDGED_END, JUDGED_END + 24)) -> dict[str, Any]:
    """Proposes what amendment 2 fixes: draws and observes development catalogues, fits nothing."""
    began = time.process_time()

    def samples(world: str, settings: Settings) -> Iterator[tuple[int, Sample | None]]:
        for index in indices:
            try:
                events = draw(WORLDS[world].process, index, settings)
            except worlds.TooManyEventsError:
                yield index, None
                continue
            yield index, sample_of(observe(events, world, settings), settings)

    def medians(each: list[Any], failed: list[int]) -> dict[str, Any]:
        """A draw that was given up has no count; it is above any that has one."""
        ranked = [math.inf if v is None else float(v) for v in each]
        drawn = [v for v in ranked if math.isfinite(v)]
        return {
            "median": number(float(np.median(ranked))),
            "mean_of_those_drawn": float(np.mean(drawn)) if drawn else None,
            "each": each,
            "given_up": failed,
        }

    shares: dict[float, dict[str, Any]] = {}
    for alpha_r in ALPHAS_R:
        each, failed = [], []
        for index, s in samples("R2a", Settings(alpha_r=alpha_r)):
            if s is None:
                failed.append(index)
            each.append(None if s is None else float(follows(s, 4.0, 1.0 / 24.0)[s.train :].mean()))
        near = [v is not None and 0.5 <= v / SHARE_HOUR <= 2.0 for v in each]
        shares[alpha_r] = medians(each, failed) | {"within_a_factor_2": float(np.mean(near))}

    def distance(alpha_r: float) -> float:
        median = shares[alpha_r]["median"]
        return abs(math.log(median / SHARE_HOUR)) if median else math.inf

    chosen = min(shares, key=distance)
    settings = Settings(alpha_r=chosen)
    scored: dict[str, dict[str, Any]] = {}
    proposed: dict[str, float | None] = {}
    for process, world in TUNED.items():
        drawn = list(samples(world, settings))
        count = [None if s is None else s.targets - s.train for _, s in drawn]
        row = medians(count, [index for index, s in drawn if s is None])
        scored[world] = {"process": process, **row}
        rate = settings.background[process] * PUBLISHED_TARGETS
        proposed[process] = round(rate / row["median"], 2) if row["median"] else None
    return {
        "synthetic": True,
        "indices": [indices.start, indices.stop - 1],
        "background": 3.40,
        "share_removed_by_C2_in_R2a": {str(a): v for a, v in shares.items()},
        "published_share": SHARE_HOUR,
        "alpha_r": chosen,
        "K": {
            "R0": settings.occurrence("R0").k,
            **{
                p: {
                    "lambda": worlds.growth(chosen, PROCESSES[p].planted, PROCESSES[p].top),
                    "K": settings.occurrence(p).k,
                }
                for p in ("R39", "R74")
            },
        },
        "scored_targets": scored,
        "proposed_background": proposed,
        "seconds": time.process_time() - began,
    }


def time_worlds(
    raw: dict[str, Any], settings: Settings, names: list[str], indices: list[int]
) -> dict[str, Any]:
    """The whole program on development catalogues, by part."""
    source, rows = Catalogues(settings, judged=False), []
    for index in indices:
        for world in names:
            record = make_result(
                index,
                world,
                source,
                arm_o=world in raw.get("worlds_with_arm_o", ARM_O_WORLDS),
                fine=bool(raw.get("fine", True)) and world in FINE_WORLDS,
            )
            keep = ("index", "world", "seconds", "seconds_by_part", "counts", "failed")
            rows.append({k: record[k] for k in keep if k in record})
            if "occurrence" in record:
                rows[-1]["evaluations"] = record["occurrence"]["evaluations"]
                rows[-1]["pairs_reduced"] = record["occurrence"]["pairs_reduced"]
    return {"synthetic": True, "rows": rows, "seconds": sum(r["seconds"] for r in rows)}


# ------------------------------------------------------------------------- the stored check cases
CHECK_WORLDS = ("A1", "A3", "A6", "A7", "R2b", "R5", "PA39", "PR39b")


def _meta(world: str, settings: Settings) -> dict[str, Any]:
    what = WORLDS[world]
    law, planted = settings.occurrence(what.process), PROCESSES[what.process].planted
    return {
        "world": world,
        "K": law.k,
        "alpha": law.alpha,
        "c": law.c,
        "p": law.p,
        "d": law.d,
        "background": settings.background[what.process],
        "cell_shares": cell_shares().tolist(),
        "t_fit": settings.t_fit,
        "t_end": settings.t_end,
        "bin": what.step,
        "detection": None if what.detection is None else list(what.detection),
        "error_sd": what.error_sd,
        "has_state": what.states,
        "planted": None
        if planted is None
        else [worlds.BETA_CENTRE, planted, worlds.BETA_BACKGROUND],
    }


def _fit_answer(scored: Scored) -> dict[str, Any]:
    fits = {law: [float(v) for v in theta] for law, theta in scored.fits.items()}
    return {**fits, **{f"G_{g}": scored.total(g) for g in GAINS}}


def _arm_answer(
    sample: Sample,
    mixture: Mixture,
    pruned: Mixture | None,
    cuts: dict[str, Cut],
    links: Links,
    *,
    fine: bool,
) -> dict[str, Any]:
    cell, patch = cell_of(sample.x, sample.y), patch_of(sample.x, sample.y)
    local = local_exponents(sample, cell, CELLS)

    def scores(mix: Mixture, *, shifts: bool) -> dict[str, Scored]:
        return score_arm(sample, Table(mix, sample.m_star, cell[sample.first :], local), cuts,
                         shifts=shifts)  # fmt: skip

    if pruned is None:  # arm T
        fit = {"free": _fit_answer(scores(mixture, shifts=False)["C0"])}
        return {"cuts": {"C0": {"fit": fit}}}
    full, light = scores(mixture, shifts=True), scores(pruned, shifts=False)
    everything = np.ones(sample.targets - sample.train, np.bool_)
    answer: dict[str, Any] = {}
    for name, s in full.items():
        at = np.flatnonzero(s.eligible) + sample.train
        overall = _window(s, links, everything)
        row: dict[str, Any] = {
            "n_train": s.train,
            "test": at.tolist(),
            "C_k": cuts[name].threshold[at].tolist(),
        }
        if cuts[name].refitted:
            row["fit"] = {"free": _fit_answer(s), "pos": _fit_answer(s.positive())}
        row["at_study_fit"] = {
            "d_sm": s.d("SM").tolist(),
            "d_sep": s.d("SEP").tolist(),
            **{f"G_{g}": s.total(g) for g in GAINS},
            "SE_SM": overall["SE_SM"],
            "L": overall["L"],
            "shift_loss": shift_loss(s, everything),
        }
        row["pruned"] = {f"G_{g}": light[name].total(g) for g in ("SM", "SEP")}
        answer[name] = row
    answer["C0"]["at_study_fit"]["classes"] = where_gain_sits(full["C0"], sample)
    if fine:
        table = Table(mixture, sample.m_star, patch[sample.first :],
                      local_exponents(sample, patch, worlds.PATCHES))  # fmt: skip
        one = score_arm(sample, table, {"C0": cuts["C0"]}, shifts=False)["C0"]
        answer["C0"]["fit"]["fine"] = _fit_answer(one)
    return {
        "w0": mixture.w0.tolist(),
        "wmax": mixture.largest.tolist(),
        "wsq": mixture.squares.tolist(),
        "cuts": answer,
    }


def _unpruned(
    world: str, index: int, settings: Settings
) -> tuple[Observed, Sample, Pairs, OccurrenceFit, Mixture]:
    process = WORLDS[world].process
    seen = observe(draw(process, index, settings), world, settings)
    sample = sample_of(seen, settings)
    pairs = Pairs(sample)
    rates = settings.background[process] * cell_shares()
    fit = fit_occurrence(sample, pairs, settings.occurrence(process), rates)
    return seen, sample, pairs, fit, weigh(sample, pairs, fit.law, fit.rates, 0.0)


def check_case(world: str, index: int, settings: Settings) -> tuple[dict[str, Any], dict[str, Any]]:
    """The stored arrays of one check case and the study's answers, all unpruned."""
    seen, sample, pairs, fit, mixture = _unpruned(world, index, settings)
    process, e = WORLDS[world].process, seen.events
    cuts = make_cuts(sample)
    test = slice(sample.first + sample.train, None)
    links = link(sample.t[test], sample.x[test], sample.y[test])
    light = weigh(sample, pairs, fit.law, fit.rates, PRUNE)
    arms = {"F": _arm_answer(sample, mixture, light, cuts, links, fine=world in FINE_WORLDS)}
    only = {"C0": cuts["C0"]}
    if world in ARM_O_WORLDS:
        true = (settings.occurrence(process), settings.background[process] * cell_shares())
        both = [weigh(sample, pairs, *true, prune) for prune in (0.0, PRUNE)]
        arms["O"] = _arm_answer(sample, both[0], both[1], only, links, fine=False)
    arms["T"] = _arm_answer(sample, true_tree(seen, sample), None, only, links, fine=False)
    answers = {
        "world": world,
        "n_kept": sample.t.size,
        "n_train": sample.train,
        "n_test": sample.targets - sample.train,
        "beta_tilde": local_exponents(sample, cell_of(sample.x, sample.y), CELLS).tolist(),
        "occ_loglik": mixture.log_rate - fit.expected,
        "observation": {"detected": int(seen.detected.sum()), "kept": int(seen.kept.sum())},
        "arms": arms,
    }
    law = fit.law
    arrays: dict[str, Any] = {
        "t": e.t, "x": e.x, "y": e.y, "u": e.u, "parent": e.parent, "kind": e.kind,
        "state": seen.state, "det_mark": e.detection_mark, "err_mark": e.error_mark,
        "detected": seen.detected, "k": seen.k, "kept": seen.kept,
        "fit_occ": np.array([law.k, law.alpha, law.c, law.p, law.d]), "fit_m": fit.rates,
        "meta": json.dumps(_meta(world, settings)),
        "study": json.dumps(answers, allow_nan=False),
    }  # fmt: skip
    if e.exponent is not None:
        arrays["patch_exponent"] = e.exponent
    return arrays, answers


def check_full(index: int, settings: Settings) -> dict[str, Any]:
    """World A1 on the full clock: kept events, fitted values and gains, all pairs."""
    _, sample, _, fit, mixture = _unpruned("A1", index, settings)
    cell = cell_of(sample.x, sample.y)
    table = Table(mixture, sample.m_star, cell[sample.first :],
                  local_exponents(sample, cell, CELLS))  # fmt: skip
    plain = np.full(sample.targets, least_k(sample.step))
    only = {"C0": Cut(np.ones(sample.targets, np.bool_), plain)}
    scored = score_arm(sample, table, only, shifts=False)["C0"]
    answer = {"loglik": mixture.log_rate - fit.expected, **_fit_answer(scored)}
    del answer["G_S0"]
    law = fit.law
    return {
        "t": sample.t, "x": sample.x, "y": sample.y, "k": sample.k,
        "fit_occ": np.array([law.k, law.alpha, law.c, law.p, law.d]), "fit_m": fit.rates,
        "meta": json.dumps(_meta("A1", settings)),
        "study": json.dumps(answer, allow_nan=False),
    }  # fmt: skip


def check_settings() -> Settings:
    t_fit, t_end = worlds.SHORT_CLOCK
    return Settings(background=dict.fromkeys(PROCESSES, 1.0), t_fit=t_fit, t_end=t_end)


def write_check_cases(out: Path) -> None:
    arrays: dict[str, Any] = {}
    for world in CHECK_WORLDS:
        case, _ = check_case(world, JUDGED_END, check_settings())
        arrays |= {f"{world}/{k}": v for k, v in case.items()}
    arrays |= {f"A1full/{k}": v for k, v in check_full(JUDGED_END, Settings()).items()}
    partial = out.with_name("part-" + out.name)
    np.savez_compressed(partial, **arrays)
    partial.replace(out)


# ------------------------------------------------------------------------- marks K2 and K6
def _by_z(name: str, statistic: float, expected: float, z: float) -> dict[str, Any]:
    return {"test": name, "statistic": float(statistic), "expected": float(expected),
            "z": float(z), "passed": bool(abs(z) < 4.0)}  # fmt: skip


def _by_ks(name: str, uniform: FloatArray) -> dict[str, Any]:
    found = stats.kstest(uniform, "uniform")
    return {"test": name, "statistic": float(found.statistic), "n": int(uniform.size),
            "p": float(found.pvalue), "passed": bool(found.pvalue >= 1e-4)}  # fmt: skip


def _by_spread(name: str, differences: list[float], statistic: float, expected: float) -> dict[
    str, Any
]:  # fmt: skip
    """A mean difference of 0 judged by its spread over catalogues."""
    d = np.asarray(differences)
    return _by_z(name, statistic, expected, d.mean() / (d.std(ddof=1) / math.sqrt(d.size)))


def _truncated(u: FloatArray, beta: float, low: FloatArray | float, high: FloatArray | float) -> (
    FloatArray
):  # fmt: skip
    return np.asarray(np.expm1(-beta * (u - low)) / np.expm1(-beta * (np.asarray(high) - low)))


def _tree_tests(process: str, drawn: list[Events], settings: Settings) -> list[dict[str, Any]]:
    """Direct offspring, delays and distances, for mothers whose offspring are all kept."""
    law, out = settings.occurrence(process), []
    size, count, delay, distance = [], [], [], []
    for e in drawn:
        whole = (
            (e.u >= M_STAR)
            & (e.t < settings.t_end - REACH_DAYS)
            & (np.abs(e.x - worlds.WIDTH / 2.0) < worlds.WIDTH / 2.0 - REACH_KM)
            & (np.abs(e.y - worlds.HEIGHT / 2.0) < worlds.HEIGHT / 2.0 - REACH_KM)
        )
        child = np.flatnonzero((e.kind == worlds.OFFSPRING) & (e.parent >= 0))
        child = child[whole[e.parent[child]]]
        mother = e.parent[child]
        count.append(np.bincount(mother, minlength=e.t.size)[whole])
        size.append(e.u[whole])
        late = e.t[child] - e.t[mother]
        r2 = (e.x[child] - e.x[mother]) ** 2 + (e.y[child] - e.y[mother]) ** 2
        spread, start = law.spread(e.u[mother]), law.c ** (1.0 - law.p)
        delay.append(
            ((late + law.c) ** (1.0 - law.p) - start)
            / ((REACH_DAYS + law.c) ** (1.0 - law.p) - start)
        )
        distance.append(r2 / (r2 + spread) * (1.0 + spread / REACH_KM**2))
    u, n = np.concatenate(size), np.concatenate(count)
    for low, high in ((M_STAR, 2.0), (2.0, 3.0), (3.0, 4.0), (4.0, PROCESSES[process].top)):
        here = (u >= low) & (u < high)
        expected = float(law.mean_children(u[here]).sum())
        z = (n[here].sum() - expected) / math.sqrt(expected)
        name = f"{process}: direct offspring of mothers {low} to {high}"
        out.append(_by_z(name, float(n[here].sum()), expected, z))
    out.append(_by_ks(f"{process}: delays", np.concatenate(delay)))
    out.append(_by_ks(f"{process}: distances", np.concatenate(distance)))
    return out


def _magnitude_tests(process: str, drawn: list[Events]) -> list[dict[str, Any]]:
    contrast, top = PROCESSES[process].planted or 0.0, PROCESSES[process].top
    low, high = worlds.BETA_CENTRE - contrast, worlds.BETA_CENTRE + contrast
    first = np.concatenate([e.u[e.kind == worlds.BACKGROUND] for e in drawn])
    child = [np.flatnonzero(e.kind == worlds.OFFSPRING) for e in drawn]
    u = np.concatenate([e.u[c] for e, c in zip(drawn, child, strict=True)])
    mother = np.concatenate([e.u[e.parent[c]] for e, c in zip(drawn, child, strict=True)])
    a = mother - M_STAR
    under = (1.0 - np.exp(-low * a)) / low
    share = under / (under + np.exp(-low * a) / high)
    below = share * _truncated(np.minimum(u, mother), low, M_STAR, mother)
    above = (1.0 - share) * _truncated(np.maximum(u, mother), high, mother, top)
    plain = _truncated(first, worlds.BETA_BACKGROUND, M_STAR, top)
    return [
        _by_ks(f"{process}: background magnitudes", plain),
        _by_ks(f"{process}: offspring magnitudes under the planted law", below + above),
    ]


def _branching_ratio(law: Occurrence) -> float:
    beta, a, span = worlds.BETA, law.alpha, M_TOP - M_STAR
    mean = beta / (beta - a) * np.expm1(-(beta - a) * span) / np.expm1(-beta * span)
    return float(law.k * math.exp(a * (M_STAR - 1.5)) * mean)


def _detection_test(world: str, drawn: list[Events], settings: Settings) -> dict[str, Any]:
    detection = WORLDS[world].detection
    missed = expected = variance = total = 0.0
    for e in drawn:
        if detection is None:
            break
        seen = observe(e, world, settings)
        p = worlds.detection_probability(e, seen.detected, detection)
        use = e.kind != worlds.FILLER
        missed += float((~seen.detected[use]).sum())
        expected += float((1.0 - p[use]).sum())
        variance += float((p[use] * (1.0 - p[use])).sum())
        total += float(use.sum())
    z = (missed - expected) / math.sqrt(variance)
    return _by_z(f"{world}: share not detected", missed / total, expected / total, z)


def _error_tests(drawn: list[Events], settings: Settings) -> list[dict[str, Any]]:
    """Kept events of A3 over A1, and the mean excess of A3.

    The error alone is worth 1.0245. A3 keeps reported magnitudes from 1.45 and A1 from 1.495,
    which by itself is worth exp(2.2 * 0.045): amendment 1, section 2.
    """
    plain = [int(observe(e, "A1", settings).kept.sum()) for e in drawn]
    shown = [observe(e, "A3", settings) for e in drawn]
    noisy = [int(s.kept.sum()) for s in shown]
    expected = 1.0245 * math.exp(worlds.BETA * 0.045)
    gaps = [a - expected * b for a, b in zip(noisy, plain, strict=True)]
    out = [_by_spread("A3: kept over A1", gaps, sum(noisy) / sum(plain), expected)]
    step = WORLDS["A3"].step
    excess = np.concatenate([(s.k[s.kept] - least_k(step)) * step for s in shown])
    expected = step / math.expm1(worlds.BETA * step)
    z = (excess.mean() - expected) / (excess.std() / math.sqrt(excess.size))
    out.append(_by_z("A3: mean excess against exponent 2.2", excess.mean(), expected, z))
    return out


def mark_k2(settings: Settings, indices: range = range(JUDGED_END, JUDGED_END + 12)) -> dict[
    str, Any
]:  # fmt: skip
    """The generator against its laws, on development catalogues."""
    tests: list[dict[str, Any]] = []
    drawn = [draw("A0", i, settings) for i in indices]
    tests += _tree_tests("A0", drawn, settings)
    days, n = settings.t_end, _branching_ratio(settings.occurrence("A0"))
    a_day = [float(((e.t >= 0.0) & (e.u >= M_STAR)).sum()) / days for e in drawn]
    expected = settings.background["A0"] / (1.0 - n)
    tests.append(_by_spread("A0: events a day", [v - expected for v in a_day],
                            float(np.mean(a_day)), expected))  # fmt: skip
    filler = [int((e.kind == worlds.FILLER).sum()) for e in drawn]
    others = [e.t.size - f for e, f in zip(drawn, filler, strict=True)]
    each = math.expm1(0.495 * worlds.BETA)
    gaps = [f - each * o for f, o in zip(filler, others, strict=True)]
    tests.append(_by_spread("A0: fillers for each event", gaps, sum(filler) / sum(others), each))
    tests.append(_detection_test("A2", drawn, settings))
    tests += _error_tests(drawn, settings)
    stays = [
        np.diff(worlds.draw_states("A0", i, settings.t_end).changes, axis=1).ravel()
        for i in indices
    ]
    uniform = -np.expm1(-np.concatenate(stays) / worlds.STATE_DAYS)
    tests.append(_by_ks("A6: stays in a state", uniform))
    drawn = [draw("R0", i, settings) for i in indices]
    tests += _tree_tests("R0", drawn, settings)
    tests.append(_detection_test("R2b", drawn, settings))
    for process in ("A39", "A74"):
        tests += _magnitude_tests(process, [draw(process, i, settings) for i in indices])
    bursts = [b for i in indices for b in draw("A7", i, settings).bursts]
    mean = worlds.BURST_MEAN * len(bursts)
    tests.append(_by_z("A7: events in a burst", float(np.mean(bursts)), worlds.BURST_MEAN,
                       (sum(bursts) - mean) / math.sqrt(mean)))  # fmt: skip
    failed = [t["test"] for t in tests if not t["passed"]]
    return {"indices": [indices.start, indices.stop - 1], "tests": tests, "failed": failed,
            "passed": not failed}  # fmt: skip


def mark_k6(
    settings: Settings, names: list[str], indices: range = range(JUDGED_END, JUDGED_END + 6)
) -> dict[str, Any]:
    """The same gain from a search started far from the truth."""
    far, source, rows = (
        Occurrence(0.1, 1.5, 0.01, 1.2, 0.05),
        Catalogues(settings, judged=False),
        [],
    )
    for index in indices:
        for world in names:
            process = WORLDS[world].process
            seen = observe(source.events(process, index), world, settings)
            sample = sample_of(seen, settings)
            pairs, rate = Pairs(sample), settings.background[process]
            cell = cell_of(sample.x, sample.y)
            local = local_exponents(sample, cell, CELLS)
            only = {"C0": Cut(np.ones(sample.targets, np.bool_),
                              np.full(sample.targets, least_k(sample.step)))}  # fmt: skip
            gains, likelihoods, laws = [], [], []
            for law, rates in (
                (settings.occurrence(process), rate * cell_shares()),
                (far, np.full(CELLS, rate / CELLS)),
            ):
                fit = fit_occurrence(sample, pairs, law, rates)
                mixture = weigh(sample, pairs, fit.law, fit.rates, PRUNE)
                table = Table(mixture, sample.m_star, cell[sample.first :], local)
                gains.append(score_arm(sample, table, only, shifts=False)["C0"].total("SM"))
                likelihoods.append(mixture.log_rate - fit.expected)
                laws.append([fit.law.k, fit.law.alpha, fit.law.c, fit.law.p, fit.law.d])
            gap = gains[1] - gains[0]
            rows.append({"index": index, "world": world, "G_SM": gains, "loglik_all": likelihoods,
                         "fits": laws, "difference": gap, "passed": abs(gap) <= 0.1})  # fmt: skip
    good = sum(bool(r["passed"]) for r in rows)
    return {"fits": rows, "within": good, "of": len(rows), "passed": good >= 16}


# ------------------------------------------------------------------------- command line
def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    steps = parser.add_subparsers(dest="step", required=True)
    for name in ("tune", "time", "check-cases", "dev-marks"):
        step = steps.add_parser(name)
        step.add_argument("--out", type=Path, required=True)
        if name in ("time", "dev-marks"):
            step.add_argument("--settings", type=Path, required=name == "dev-marks")
        if name == "time":
            step.add_argument("--worlds", nargs="+", default=list(WORLDS), choices=list(WORLDS))
            step.add_argument("--indices", nargs="+", type=int, default=[900, 901])
        if name == "dev-marks":
            which = step.add_mutually_exclusive_group()
            which.add_argument("--skip-k6", action="store_true")
            which.add_argument("--only-k6", action="store_true")
            step.add_argument("--k6-worlds", nargs="+", default=["A1", "R2b", "PR39b"],
                              choices=["A1", "R2b", "PR39b"])  # fmt: skip
    step = steps.add_parser("run")
    step.add_argument("--settings", type=Path, required=True)
    step.add_argument("--work", type=Path, required=True)
    step.add_argument("--seconds", type=float, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.step == "run":
        return 0 if run(args.settings, args.work, args.seconds) else 3
    if args.step == "check-cases":
        write_check_cases(args.out)
        return 0
    if args.step == "tune":
        result = tune()
        shown = {k: result[k] for k in ("alpha_r", "K", "proposed_background")}
        sys.stdout.write(json.dumps(shown, indent=1) + "\n")
    else:
        began = time.process_time()
        raw, settings = read_settings(args.settings)
        if args.step == "time":
            result = time_worlds(raw, settings, args.worlds, args.indices)
        else:
            result = {"synthetic": True, "stamp": stamp(args.settings)}
            if not args.only_k6:
                result["K2"] = mark_k2(settings)
            if not args.skip_k6:
                result["K6"] = mark_k6(settings, args.k6_worlds)
            result["seconds"] = time.process_time() - began
    args.out.write_text(json.dumps(result, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

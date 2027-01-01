"""What does the foreshock traffic light say when there is no signal? SYNTHETIC only.

``experiments/_traffic-light-null/plan.md`` declared the worlds, the procedure, the sizes, the
seeds and the marks before this code; ``formats.md`` and ``formats-k1.md`` beside it fix the names,
the conventions and the files, and ``amendment-1.md`` what those left open::

    python -m rupture.pipelines.traffic_light_null time --work DIR
    python -m rupture.pipelines.traffic_light_null k1 --work DIR
    python -m rupture.pipelines.traffic_light_null run --work DIR --seconds 540 [--only GA GB]
    python -m rupture.pipelines.traffic_light_null check --work DIR --out FILE

``run`` exits 3 while work remains and 4 at the ceiling. A finished part is not made again, and one
made by other code, sizes or plan is refused. No figure of the result is printed here: the judging
program reads ``labels-*.npz`` and ``rows-*.npz`` once all are there. ``time`` and ``k1`` draw only
batches from 900 on, which are never judged. ``--rehearsal`` takes every step through a small
programme of such batches, to try the whole chain of programs; its files say that they are that.

No earthquake row is read. Every sequence, magnitude and missing event is drawn.
"""

from __future__ import annotations

import argparse
import functools
import itertools
import json
import math
import sys
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy import stats
from scipy.special import ndtr, ndtri
from shapely.geometry import Polygon

from rupture.adapters.forecasting import etas_batch as sim
from rupture.domain.common import sha256_hex
from rupture.pipelines import waveform_null as wn
from rupture.pipelines.waveform_null import (
    LN10,
    MAGNITUDES,
    SQUARE,
    BoolArray,
    Columns,
    FloatArray,
    IntArray,
    World,
)

Array = npt.NDArray[Any]

SYNTHETIC = "SYNTHETIC. No earthquake row was read, fitted or scored."
PLAN = Path(__file__).resolve().parents[3] / "experiments/_traffic-light-null"
PLAN_FILES = ("plan.md", "formats.md", "formats-k1.md")  # and every amendment-*.md
SEED, EXPERIMENT = 20270101, 112
# streams of SeedSequence([SEED, EXPERIMENT, world, stream, ...]); ESTIMATOR is mark K3's own
FIRST, SIMULATOR, SMALL, BACKGROUND, MARKS, ESTIMATOR = 0, 1, 3, 4, 5, 6
DEVELOPMENT = 900  # batches from here on are never judged
CEILING_HOURS = 4.0

HORIZON = 200.0  # days
WITHIN = 100.0  # days in which a larger event counts
REACH_KM = 50.0
LARGER = 0.05
FLOOR = 0.95  # the lowest true magnitude
POOL = 2000
A_CASE, F_CASE, CHAIN, FAR = range(4)
GAP_EDGES = (0.5, 3.0, 10.0)

RED, YELLOW, GREEN = 0, 1, 2
NO_REFERENCE, BLIND, TOO_FEW, NOT_LINEAR, NO_ROW = -1, -2, -3, -4, -9

BLIND_FIRST = (1.0 / 24.0, 0.5, 3.0)  # and the rule
BLIND_MAIN = (1.0, 2.0, 5.0)  # and the rule
MARGINS = (2, 4)  # tenths
WIDTHS = ((250, 400), (150, 250))  # (Npre, Npost)
WIDEST = 400
PRECUT = (2, 0)  # tenths: plus, same
PERIODS = (60.0, 30.0)
READ_AT = (1.0, 3.0, 10.0)
VALUES = ("all", "mean", "median", "first", "max", "maxg")
LEAST = 50  # events at or above Mc
LOG_E = math.log10(math.e)
GRID_F, GRID_M, GRID_RT = 384, 768, 24
K1_F, K1_M, K1_RT = (
    (7 * np.arange(40) + 3) % GRID_F, (19 * np.arange(40) + 5) % GRID_M, 3 * np.arange(8) % GRID_RT,
)  # fmt: skip


# --------------------------------------------------------------------------- the catalogue worlds
@dataclass(frozen=True)
class Curve:
    """``c_j(t) = m_j - offset - decay log10((t - t_j)/day)`` with the width of its detection."""

    offset: float
    decay: float
    sigma: float


DECLARED, FITTED = Curve(4.5, 0.75, 0.2), Curve(3.6, 1.25, 0.65)
CURVES = (DECLARED, FITTED)


@dataclass(frozen=True)
class Catalogue:
    """What a catalogue shows of the one set of drawn events (plan, section 3.2)."""

    name: str
    curve: Curve | None = None
    error: bool = False
    patches: float = 0.0
    bend: bool = False
    lowest: int = 10  # tenths
    planted: bool = False


CATALOGUES = (
    Catalogue("W1"),
    Catalogue("W2a", curve=DECLARED),
    Catalogue("W2b", curve=FITTED),
    Catalogue("W3", error=True, lowest=15),
    Catalogue("W4a", patches=0.1),
    Catalogue("W4b", patches=0.2),
    Catalogue("W5", curve=FITTED, error=True, patches=0.1),
    Catalogue("W6a", bend=True),
    Catalogue("W6b", curve=DECLARED, bend=True),
    Catalogue("PC", planted=True),
    Catalogue("PC2", curve=DECLARED, planted=True),
)
NUMBER = {c.name: i for i, c in enumerate(CATALOGUES)}
# Backgrounds see neither a curve nor a planted change, so these hold the same ones.
SAME_BACKGROUND = {"W2b": "W2a", "PC": "W1", "PC2": "W2a"}
SKELETONS = ("GA", "GB", "GC")
BEFORE, AFTER = 0.85, 1.20  # the planted factors


@dataclass(frozen=True)
class Sizes:
    """What the programme runs. Every cut of the plan's section 7 is one line of this table.

    What is cut keeps its place in the arrays and holds the code of "no such row".
    """

    skeletons: tuple[str, ...] = SKELETONS  # cut: world GC
    worlds: tuple[str, ...] = tuple(NUMBER)  # cut: W4b and W3
    windows: tuple[int, ...] = (0, 1)  # cut: 1, the (150, 250) windows
    periods: tuple[int, ...] = (0, 1)  # cut: 1, the 30-day period
    foreshocks: int = 2000  # cut: 1,500, which makes the A cases 600
    paired: tuple[int, ...] = (0, 1)  # of every five F cases: 800 A cases for 2,000
    batch: int = 2000
    most_batches: int = 120
    first_batch: int = 0  # tests use DEVELOPMENT
    chunk: int = 50  # cases in a part


SIZES = Sizes()
# A small run of the whole chain on batches that are never judged (amendment 1, item 9)
REHEARSAL = Sizes(foreshocks=60, first_batch=DEVELOPMENT, chunk=10)


def generator(world: int, stream: int, *key: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([SEED, EXPERIMENT, world, stream, *key]))


# --------------------------------------------------------------------------- skeletons and labels
def label(m1: float, t: FloatArray, m: FloatArray, dist: FloatArray) -> tuple[int, float, float]:
    """Kind, ``t2`` and ``M2`` of a case from its later events of ``m0`` and more, by time."""
    larger = (m >= m1 + LARGER) & (t <= WITHIN)
    if not larger.any():
        return A_CASE, math.nan, math.nan
    near = np.flatnonzero(larger & (dist <= REACH_KM))
    if near.size == 0:
        return FAR, math.nan, math.nan
    t2, m2 = float(t[near[0]]), float(m[near[0]])
    chain = (m >= m2 + LARGER) & (t > t2) & (t <= t2 + WITHIN)
    return (CHAIN if chain.any() else F_CASE), t2, m2


def gap_class(gap: FloatArray | float) -> Array:
    return np.searchsorted(GAP_EDGES, gap, side="right")


def share_born(world: World, days: FloatArray | float) -> FloatArray:
    """``Omega``: the share of all offspring born within ``days``."""
    return np.asarray(-wn._stretch(world, days))


def skeleton_batch(number: int, batch: int, n: int) -> Columns:
    """``n`` first earthquakes, everything of ``m0`` and more they trigger, and their labels."""
    world = wn.WORLDS[SKELETONS[number]]
    p = np.exp(-world.beta * (MAGNITUDES - MAGNITUDES[0]))
    m1 = generator(number, FIRST, batch).choice(MAGNITUDES, n, p=p / p.sum())
    seed = int(generator(number, SIMULATOR, batch).integers(0, 2**63))
    here = np.zeros(n)
    # As waveform_null.simulate builds it, with another horizon.
    problem = sim.ContinuationProblem(
        law=wn.law_of(world),
        sources=sim.ObservedSources(np.full(n, 1e-8), here, here, m1, np.ones(n)),
        issue_time=datetime(2000, 1, 1, tzinfo=UTC),
        horizon_days=HORIZON,
        polygon_lat_lon=Polygon(SQUARE),
        area_km2=1.0,  # enters the background only, which is zero
        lattice=wn._lattice(),
        magnitude_edges=(world.m0,),
        magnitude_width=0.1,
    )
    result = sim.simulate_continuations(
        problem, n_catalogs=1, seed=seed, max_events_per_catalog=None, first_catalog=batch,
        keep_events=True,
    )  # fmt: skip
    table = result.table
    if table is None or result.n_censored or result.non_finite_coordinates:
        msg = "the simulator did not return whole sequences"
        raise RuntimeError(msg)
    owner = wn._first_ancestor(table)
    order = np.argsort(owner, kind="stable")  # the table is in order of time
    degree = float(sim._km_per_degree_lon(np.zeros(1))[0])
    t, m = table.time_days[order], table.magnitude[order]
    dist = degree * np.hypot(table.latitude[order], table.longitude[order])
    start = np.searchsorted(owner[order], np.arange(n + 1))
    found = [
        label(float(m1[i]), t[a:b], m[a:b], dist[a:b])
        for i, (a, b) in enumerate(itertools.pairwise(start.tolist()))
    ]
    direct = table.generation == 1
    return {
        "batch": np.full(n, batch), "case": np.arange(n), "m1": m1,
        "kind": np.array([f[0] for f in found], dtype=np.int64),
        "t2": np.array([f[1] for f in found], dtype=np.float64),
        "m2": np.array([f[2] for f in found], dtype=np.float64),
        "n_direct": np.bincount(owner[direct], minlength=n),
        "e_direct": world.g0 * np.exp(world.alpha * (m1 - world.m0)) * share_born(world, HORIZON),
        "start": start, "t": t, "m": m, "dist": dist,
    }  # fmt: skip


def judged(
    kind: IntArray, m1: FloatArray, most: int, paired: Sequence[int] = (0, 1)
) -> tuple[IntArray, IntArray, IntArray, int]:
    """Judged F cases, judged A cases, the place of each A case's partner among the F cases, and
    how many F cases found none. Cases are given in order of (batch, case)."""
    first = np.flatnonzero((kind == F_CASE) | (kind == CHAIN))[:most]
    waiting = {
        float(m): iter(np.flatnonzero((kind == A_CASE) & (m1 == m)).tolist()) for m in np.unique(m1)
    }
    taken, partner, unpaired = [], [], 0
    for j, i in enumerate(first.tolist()):
        if j % 5 not in paired:
            continue
        found = next(waiting[float(m1[i])], None)
        if found is None:
            unpaired += 1
        else:
            taken.append(found)
            partner.append(j)
    return first, np.array(taken, dtype=np.int64), np.array(partner, dtype=np.int64), unpaired


# --------------------------------------------------------------------------- dressing
@dataclass(frozen=True)
class Skeleton:
    """One case before its small events. The first earthquake is event 0, at time 0."""

    number: int
    batch: int
    case: int
    kind: int
    m1: float
    t2: float
    m2: float
    t: FloatArray
    m: FloatArray
    dist: FloatArray

    @classmethod
    def of(cls, number: int, made: Columns, i: int) -> Skeleton:
        part = slice(made["start"][i], made["start"][i + 1])
        t, m, dist = (
            np.append(x, made[k][part])
            for x, k in ((0.0, "t"), (made["m1"][i], "m"), (0.0, "dist"))
        )
        return cls(
            number, int(made["batch"][i]), int(made["case"][i]), int(made["kind"][i]),
            float(made["m1"][i]), float(made["t2"][i]), float(made["m2"][i]), t, m, dist,
        )  # fmt: skip

    @property
    def world(self) -> World:
        return wn.WORLDS[SKELETONS[self.number]]

    def small_means(self) -> FloatArray:
        """Small events expected from each skeleton event if the box held everything."""
        w = self.world
        below = math.expm1(w.beta * (w.m0 - FLOOR)) / -math.expm1(-w.beta * (w.m_top - w.m0))
        left = share_born(w, HORIZON - self.t)
        return np.asarray(w.g0 * np.exp(w.alpha * (self.m - w.m0)) * below * left)

    def small_counts(self) -> tuple[np.random.Generator, float, IntArray]:
        """The stream after ``phi`` and the numbers of small events, and both."""
        rng = generator(self.number, SMALL, self.batch, self.case)
        phi = 0.01 * 100.0 ** rng.random()
        return rng, phi, rng.poisson(phi * self.small_means())


def background_size(
    number: int, batch: int, case: int, box: int
) -> tuple[np.random.Generator, int]:
    rng = generator(number, BACKGROUND, batch, case, box)
    return rng, math.floor(150.0 * math.exp(rng.random() * math.log(5000.0 / 150.0)))


@dataclass(frozen=True)
class Box:
    """Background, pool and patches of one judged event."""

    u: FloatArray
    pool_u: FloatArray
    z: FloatArray
    z_pool: float
    before: FloatArray  # the weights ``u`` of the plan
    after: FloatArray  # and ``v``
    det: FloatArray
    err: FloatArray
    patch: FloatArray
    pool_det: FloatArray
    pool_err: FloatArray

    @property
    def n(self) -> int:
        return int(self.u.size)


@dataclass(frozen=True)
class Case:
    """All draws of a case. Event arrays hold the skeleton by time, then the small events."""

    skeleton: Skeleton
    phi: float
    t: FloatArray
    u: FloatArray  # of the small events only
    keep: FloatArray  # of the skeleton events only
    det: FloatArray
    err: FloatArray
    patch: FloatArray
    boxes: tuple[Box, Box]

    @property
    def n_skeleton(self) -> int:
        return int(self.skeleton.t.size)


def dress(skeleton: Skeleton) -> Case:
    """Streams 3, 4 and 5, in the order of formats.md section 3."""
    s, w = skeleton, skeleton.world
    rng, phi, counts = s.small_counts()
    total = int(counts.sum())
    u_delay, u_size = rng.random(total), rng.random(total)
    parent = np.repeat(s.t, counts)
    reach = np.repeat(share_born(w, HORIZON - s.t), counts)
    t = np.concatenate([s.t, parent + wn._unstretch(w, -u_delay * reach)])
    drawn = []
    for box in (0, 1):
        rng, n_bg = background_size(s.number, s.batch, s.case, box)
        drawn.append((rng.random(n_bg), rng.random(POOL)))
    rng = generator(s.number, MARKS, s.batch, s.case)
    keep = rng.random(s.t.size)
    det, err, patch = rng.random(t.size), rng.standard_normal(t.size), rng.random(t.size)
    boxes: list[Box] = []
    for u, pool_u in drawn:
        z = rng.standard_normal(4)
        z_pool = float(rng.standard_normal())
        before, after = (g / g.sum() for g in (rng.standard_gamma(1.0, 4) for _ in range(2)))
        made = Box(
            u, pool_u, z, z_pool, before, after,
            rng.random(u.size), rng.standard_normal(u.size), rng.random(u.size),
            rng.random(POOL), rng.standard_normal(POOL),
        )  # fmt: skip
        boxes.append(made)
    return Case(s, phi, t, u_size, keep, det, err, patch, (boxes[0], boxes[1]))


# --------------------------------------------------------------------------- what is recorded
def magnitude(
    u: FloatArray, beta: FloatArray | float, high: float, which: Array | None = None
) -> FloatArray:
    """True magnitude of uniform marks; ``which`` picks each event's ``beta``."""
    table = np.asarray(beta, dtype=np.float64)
    scale = np.expm1(-table * (high - FLOOR))
    if which is not None:
        table, scale = table[which], scale[which]
    return np.asarray(FLOOR - np.log1p(u * scale) / table)


def patch_of(weights: FloatArray, mark: FloatArray) -> IntArray:
    """The first patch whose cumulative weight exceeds the mark."""
    return np.minimum(np.searchsorted(np.cumsum(weights), mark, side="right"), 3)


def bent(m: FloatArray | float) -> FloatArray:
    return np.where(np.asarray(m) >= 2.0, m, 2.0 - 1.5 * (2.0 - np.asarray(m)))


def tenths(m: FloatArray) -> Array:
    return np.floor(10.0 * m + 0.5).astype(np.int16)


def quiet(m: FloatArray) -> FloatArray:
    """The argument of ``q``: the network without an earthquake."""
    return np.asarray((m - 1.5 + 0.4) / 0.2)


def reported(world: Catalogue, m: FloatArray, err: FloatArray, seen: BoolArray | None) -> Array:
    """Bend, error, rounding, dropping: tenths, and -1 where nothing is listed."""
    if world.bend:
        m = bent(m)
    if world.error:
        m = m + 0.1 * err
    k = tenths(m)
    gone = k < world.lowest
    if seen is not None:
        gone |= ~seen
    k[gone] = -1
    return k


def levels(t_event: FloatArray, m_event: FloatArray, t: FloatArray) -> tuple[FloatArray, ...]:
    """``max_j c_j`` of both curves at the sorted times ``t``, over events of 5.0 and more.

    An earlier event that is no larger than a later one never matters after it.
    """
    large = np.flatnonzero(m_event >= 5.0)
    out = tuple(np.full(t.size, -np.inf) for _ in CURVES)
    times, sizes = t_event[large], m_event[large]
    begin = np.searchsorted(t, times, side="right")
    for i in range(large.size):
        later = np.flatnonzero(sizes[i + 1 :] >= sizes[i])
        end = begin[i + 1 + later[0]] if later.size else t.size
        if end <= begin[i]:
            continue
        part = slice(begin[i], end)
        age = np.log10(t[part] - times[i])
        for curve, level in zip(CURVES, out, strict=True):
            np.maximum(level[part], sizes[i] - curve.offset - curve.decay * age, out=level[part])
    return out


class Shown:
    """One case as every catalogue world reports it."""

    def __init__(self, case: Case) -> None:
        s = case.skeleton
        self.case, self.beta, self.m0, self.top = case, s.world.beta, s.world.m0, s.world.m_top
        self.small = slice(case.n_skeleton, None)
        self.order = np.argsort(case.t, kind="stable")
        self.t_sorted = case.t[self.order]
        self.level = []
        for level in levels(s.t, s.m, self.t_sorted):
            back = np.empty(level.size)
            back[self.order] = level
            self.level.append(back[self.small])
        self.mark = ndtri(case.det[self.small])
        self.late = case.t[self.small] >= s.t2  # False everywhere without a follower
        self._true: dict[tuple[float, bool], FloatArray] = {}

    def true(self, world: Catalogue) -> FloatArray:
        """True magnitudes of the small events."""
        key = (world.patches, world.planted)
        if key not in self._true:
            case, which = self.case, None
            factor: FloatArray = np.ones(1)
            if world.planted:
                follower = case.skeleton.kind in (F_CASE, CHAIN)
                factor = np.array([BEFORE if follower else AFTER, AFTER])
                which = self.late.astype(np.intp)
            elif world.patches:
                factor = np.exp(world.patches * np.concatenate([b.z for b in case.boxes]))
                mark = case.patch[self.small]
                first, second = case.boxes
                which = patch_of(first.after, mark)
                if self.late.any():
                    which = np.where(self.late, 4 + patch_of(second.after, mark), which)
            self._true[key] = magnitude(case.u, self.beta * factor, self.m0, which)
        return self._true[key]

    def seen(self, world: Catalogue) -> BoolArray | None:
        """Which small events are recorded. The smaller of two values of a distribution function
        is above a mark where both arguments are above the mark's quantile."""
        if world.curve is None:
            return None
        m, sigma = self.true(world), world.curve.sigma
        level = self.level[CURVES.index(world.curve)]
        return np.asarray((quiet(m) > self.mark) & ((m - level + 2.0 * sigma) / sigma > self.mark))

    def events(self, world: Catalogue) -> Array:
        """Of every event in stored order."""
        err = self.case.err[self.small]
        small = reported(world, self.true(world), err, self.seen(world))
        return np.concatenate([tenths(self.case.skeleton.m), small])

    def background(self, world: Catalogue, box: int) -> tuple[Array, Array]:
        """The background and the pool of a box."""
        b = self.case.boxes[box]
        factor, which = np.ones(1), None
        pool = 1.0
        if world.patches:
            factor = np.exp(world.patches * b.z)
            which = patch_of(b.before, b.patch)
            pool = math.exp(world.patches * b.z_pool)
        out = []
        for m, det, err in (
            (magnitude(b.u, self.beta * factor, self.top, which), b.det, b.err),
            (magnitude(b.pool_u, self.beta * pool, self.top), b.pool_det, b.pool_err),
        ):
            seen = None if world.curve is None else np.asarray(det < ndtr(quiet(m)))
            out.append(reported(world, m, err, seen))
        return out[0], out[1]

    def held(self) -> BoolArray:
        """Events that a row can hold, in order of time: not the first, not the follower, and the
        other skeleton events by their keep marks."""
        out = np.ones(self.case.t.size, dtype=np.bool_)
        out[: self.case.n_skeleton] = self.kept_skeleton()
        return out[self.order]

    def kept_skeleton(self) -> BoolArray:
        s = self.case.skeleton
        keep = self.case.keep < self.case.phi
        keep[0] = False
        keep[s.t == s.t2] = False
        return keep


# --------------------------------------------------------------------------- samples and windows
def b_value(n: Array, total: Array, mc: Array | int) -> FloatArray:
    """Plan, section 4 step 3, for ``n`` events of ``total`` tenths at or above ``mc`` tenths."""
    with np.errstate(divide="ignore", invalid="ignore"):
        b = LOG_E / (total / n / 10.0 - mc / 10.0 + 0.05)
    return np.where(n >= LEAST, b, np.nan)


@dataclass(frozen=True)
class Estimates:
    """Of many samples at once, each a stretch of the same events."""

    b: FloatArray  # [margin, sample]
    fine: BoolArray | None  # [sample]: linear at the first margin, if that was asked for
    at_mc: Array  # [sample]: the number at or above ``Mc`` for the first margin

    def after(self, more: Estimates) -> Estimates:
        """These samples with ``more`` of them behind."""
        fine = None
        if self.fine is not None and more.fine is not None:
            fine = np.concatenate([self.fine, more.fine])
        return Estimates(
            np.concatenate([self.b, more.b], axis=1),
            fine,
            np.concatenate([self.at_mc, more.at_mc]),
        )


class Kept:
    """The events of one list at or above a cut, in order of time, with running counts and sums.

    Every window and every period is a stretch of them, and what is at or above any magnitude in
    a stretch is a difference of two running sums. So a window's b is worked out once, whatever
    the blind times, periods and margins that use it, and every position can have its window.
    """

    def __init__(self, x: Array, cut: int) -> None:
        self.x, self.cut, self.n = x.astype(np.int32), cut, x.size
        self._running: dict[tuple[int, int], Array] = {}
        self._full: dict[tuple[int, int], tuple[int, int, Estimates]] = {}
        self._growing: dict[tuple[int, int], Estimates] = {}

    def running(self, t: int, power: int) -> Array:
        """Sum of ``k ** power`` over the first 0, 1, 2, ... events, of those with ``k >= t``."""
        if (t, power) not in self._running:
            x = self.x if power < 2 else self.x.astype(np.int64)
            above = x >= t
            out = np.zeros(self.n + 1, dtype=x.dtype)
            np.cumsum(above if power == 0 else above * x**power, out=out[1:], dtype=x.dtype)
            self._running[t, power] = out
        return self._running[t, power]

    def estimates(self, begin: slice, end: slice, *, check: bool) -> Estimates:
        """Of the stretches ``[i, j)``, ``i`` from ``begin`` and ``j`` from ``end``; none empty."""

        def among(t: int, power: int) -> Array:
            running = self.running(t, power)
            return np.asarray(running[end] - running[begin])

        # The fullest bin, from the lowest up. A bin above those seen holds no more than all that
        # lies above them, so the search ends, exactly, once that is no more than the fullest; of
        # equals the lowest counts.
        t, above = self.cut, among(self.cut, 0)
        star, most = np.full(above.size, t), np.zeros(above.size, dtype=above.dtype)
        while (above > most).any():
            higher = among(t + 1, 0)
            held = above - higher
            star[held > most] = t
            np.maximum(most, held, out=most)
            t, above = t + 1, higher
        b = np.full((len(MARGINS), star.size), np.nan)
        at_mc = np.zeros(star.size, dtype=np.int64)
        found: list[tuple[FloatArray, FloatArray, BoolArray]] = []
        t, top, going = int(star.min()) + MARGINS[0], int(star.max()) + MARGINS[-1], True
        while t <= top or (check and going):
            n, total = among(t, 0), among(t, 1)
            here = b_value(n, total, t)
            for i, margin in enumerate(MARGINS):
                np.copyto(b[i], here, where=star == t - margin)
            np.copyto(at_mc, n, where=star == t - MARGINS[0])
            enough = n >= LEAST
            going = bool(enough.any())
            if check and going:
                use = enough & (t >= star + MARGINS[0])
                many, whole = np.maximum(n, 2).astype(np.int64), total.astype(np.int64)
                spread = (many * among(t, 2) - whole * whole) / (100.0 * many)
                root = np.sqrt(np.maximum(spread, 0.0) / (many * (many - 1)))
                value = np.where(use, here, 0.0)
                found.append((value, 2.30 * value * value * root, use))
            t += 1
        return Estimates(b, _linear(found, star.size) if check else None, at_mc)

    def full(self, width: int, first: int, stop: int, *, check: bool, group: int) -> Estimates:
        """The windows of ``width`` that begin at ``first`` up to ``stop``, excluded. What one
        ``group`` of periods has asked for is kept and only added to."""

        def make(i: int, j: int) -> Estimates:
            return self.estimates(slice(i, j), slice(i + width, j + width), check=check)

        key = (width, group)
        if key in self._full:
            lo, hi, held = self._full[key]
            check = check or held.fine is not None
            if check and held.fine is None:
                held = make(min(lo, first), max(hi, stop))
            else:
                if first < lo:
                    held = make(first, lo).after(held)
                if stop > hi:
                    held = held.after(make(hi, stop))
            lo, hi = min(lo, first), max(hi, stop)
        else:
            lo, hi, held = first, stop, make(first, stop)
        self._full[key] = lo, hi, held
        part = slice(first - lo, stop - lo)
        fine = None if held.fine is None else held.fine[part]
        return Estimates(held.b[:, part], fine, held.at_mc[part])

    def growing(self, first: int, most: int, *, check: bool) -> Estimates:
        """The windows from ``first`` of 50, 51, ... and ``most`` events."""
        held = self._growing.get((first, most))
        if held is None or (check and held.fine is None):
            begin, end = slice(first, first + 1), slice(first + LEAST, first + most + 1)
            held = self._growing[first, most] = self.estimates(begin, end, check=check)
        return held


def _linear(found: Sequence[tuple[FloatArray, FloatArray, BoolArray]], size: int) -> BoolArray:
    """Plan, section 4, variant *check*: b, its error and whether it counts, at each cut-off."""
    if len(found) < 5:
        return np.ones(size, dtype=np.bool_)
    b, error = (np.stack([f[i] for f in found]) for i in (0, 1))
    use = np.stack([f[2] for f in found])
    count = use.sum(axis=0)
    many = np.maximum(count, 1)
    mean = b.sum(axis=0) / many
    deviation = np.sqrt((np.where(use, b - mean, 0.0) ** 2).sum(axis=0) / many)
    return np.asarray((count < 5) | (deviation <= error.max(axis=0)))


@dataclass(frozen=True)
class Windowed:
    """Values over the windows of one sample; NaN for none."""

    values: FloatArray  # [margin, mean median first max maxg]
    last: FloatArray  # [margin]
    checked: FloatArray  # the same five at the first margin, for windows that are linear
    every: FloatArray  # [margin, 2 (plain, checked)]: the mean over growing and full windows


def _with_b(b: FloatArray) -> FloatArray:
    none = np.isnan(b)
    return b[~none] if none.any() else b


def _summary(early: FloatArray, full: FloatArray) -> tuple[list[float], float]:
    """mean, median, first, max, maxg; and the mean over growing (``early``) and full windows."""
    first = float(full[0]) if full.size else math.nan
    early, good = _with_b(early), _with_b(full)
    n, every = good.size, good.size + early.size
    if every == 0:
        return [math.nan] * 5, math.nan
    largest = float(early.max()) if early.size else -math.inf
    total = float(early.sum())
    if n == 0:
        return [math.nan, math.nan, first, math.nan, largest], total / every
    whole, top = float(good.sum()), float(good.max())
    places = ((n - 1) // 2, n // 2)
    ordered = np.partition(good, places)
    middle = float(ordered[places[0]] + ordered[places[1]]) / 2.0
    return [whole / n, middle, first, top, max(top, largest)], (total + whole) / every


class Sample:
    """A period or a background: the kept events from ``begin`` up to ``end``, excluded."""

    def __init__(self, kept: Kept, begin: int, end: int, group: int = 0) -> None:
        self.kept, self.begin, self.end, self.group = kept, begin, end, group
        self.n = end - begin
        self.b, self.at_mc = np.full(len(MARGINS), np.nan), 0
        self._windows: dict[tuple[int, bool], Windowed] = {}
        if self.n:
            found = self._whole(check=False)
            self.b, self.at_mc = found.b[:, 0], int(found.at_mc[0])

    def _whole(self, *, check: bool) -> Estimates:
        ends = slice(self.begin, self.begin + 1), slice(self.end, self.end + 1)
        return self.kept.estimates(*ends, check=check)

    def is_linear(self) -> bool:
        fine = self._whole(check=True).fine if self.n else None
        return fine is None or bool(fine[0])

    def windows(self, width: int, *, check: bool = False) -> Windowed:
        """A window at every position, and the growing ones before them."""
        for key in ((width, True), (width, check)):
            if key in self._windows:
                return self._windows[key]
        self._windows[width, check] = found = self._windowed(width, check)
        return found

    def _windowed(self, width: int, check: bool) -> Windowed:
        nothing = np.full((len(MARGINS), 5), np.nan)
        if self.n < LEAST:
            return Windowed(nothing, nothing[:, 0], nothing[0], nothing[:, :2])
        few = min(width - 1, self.n) - LEAST + 1
        most = min(WIDEST - 1, self.n)
        early = self.kept.growing(self.begin, most, check=check)
        full, full_fine = np.empty((len(MARGINS), 0)), np.empty(0, dtype=np.bool_)
        if self.n >= width:
            stop = self.end - width + 1
            found = self.kept.full(width, self.begin, stop, check=check, group=self.group)
            full, full_fine = found.b, full_fine if found.fine is None else found.fine
        values, every = np.empty_like(nothing), np.full((len(MARGINS), 2), np.nan)
        for i in range(len(MARGINS)):
            values[i], every[i, 0] = _summary(early.b[i, :few], full[i])
        last, checked = full[:, -1] if full.size else nothing[:, 0], nothing[0]
        if check and early.fine is not None:
            kept, every[0, 1] = _summary(
                np.where(early.fine[:few], early.b[0, :few], np.nan),
                np.where(full_fine, full[0], np.nan),
            )
            checked = np.array(kept)
        return Windowed(values, last, checked, every)


def rounded(b: FloatArray | float) -> Array:
    return np.floor(10.0 * np.asarray(b) + 0.5) / 10.0


@dataclass(frozen=True)
class Reference:
    """The background's b for one judged event in one catalogue world."""

    star: int  # the fullest bin of the whole recorded background, in tenths
    b: FloatArray  # [margin, windows, reference]
    checked: FloatArray  # [reference] at the first margin and windows
    pool: BoolArray  # [windows]
    n: int  # at or above Mc in the pool's sample, 0 if the pool was not used


def reference_of(background: Array, pool: Array, windows: Sequence[int] = (0, 1)) -> Reference:
    """Plan, section 4 step 4, from tenths with -1 for events that are not listed."""
    x = background[background >= 0]
    star = int(np.bincount(x, minlength=1).argmax())
    x = x[x >= star]
    own = Sample(Kept(x, star), 0, x.size)
    b, checked = np.full((2, 2, 2), np.nan), np.full(2, np.nan)
    from_pool, number = np.zeros(2, np.bool_), 0
    for w in windows:
        width = WIDTHS[w][0]
        if own.n >= width:
            found = own.windows(width, check=w == 0)
            b[:, w, 0] = found.values[:, 1]
            b[:, w, 1] = rounded(found.every[:, 0])
            if w == 0:
                checked[:] = found.checked[1], rounded(found.every[0, 1])
            continue
        from_pool[w] = True
        y = pool[pool >= 0]
        cut = int(np.bincount(y, minlength=1).argmax())
        y = y[y >= cut][:width]
        if y.size < width:
            continue
        sample = Sample(Kept(y, cut), 0, width)
        b[:, w, 0], b[:, w, 1] = sample.b, rounded(sample.b)
        if w == 0:
            number = sample.at_mc
            if sample.is_linear():
                checked[:] = b[0, 0]
    return Reference(star, b, checked, from_pool, number)


def colours(
    value: FloatArray, reason: Array, reference: FloatArray, program: Array
) -> tuple[Array, Array]:
    """Codes and ratios; ``program`` says by which reading. ``reason`` is why there is no value.

    Of several reasons the first in the order of formats.md section 1 is given.
    """
    value, reason, reference, program = np.broadcast_arrays(value, reason, reference, program)
    with np.errstate(invalid="ignore"):
        ratio = value / reference
        v, r = np.floor(100.0 * value + 0.5), np.floor(10.0 * reference + 0.5)
        green = np.where(program, v > 11.0 * r, ratio >= 1.1)
        red = np.where(program, v < 9.0 * r, ratio <= 0.9)
        ratio = np.where(program, v / (10.0 * r), ratio)
    code = np.where(green, GREEN, np.where(red, RED, YELLOW))
    code = np.where(np.isnan(value), reason, code)
    code = np.where(np.isnan(reference) & (reason != NO_ROW), NO_REFERENCE, code)
    ratio = np.where(code >= 0, ratio, np.nan)
    return code.astype(np.int8), ratio.astype(np.float32)


# --------------------------------------------------------------------------- rows
def rule_blind(m_event: float, star: int, add: int) -> float:
    """Days until the declared curve has fallen to the background's level."""
    return float(10.0 ** ((m_event - 4.5 - (star + add) / 10.0) / 0.75))


def careful_cut(world: Catalogue, t_event: FloatArray, m_event: FloatArray, end: float) -> int:
    """``k_L``: the world's own completeness level at the end of the blind time, in tenths."""
    if world.curve is None:
        return 0
    use = (m_event >= 5.0) & (t_event < end)
    level = 1.5
    if use.any():
        c = world.curve
        found = m_event[use] - c.offset - c.decay * np.log10(end - t_event[use])
        level = max(level, float(found.max()))
    if world.bend:
        level = float(bent(level))
    return math.ceil(10.0 * level - 1e-9)


@dataclass(frozen=True)
class RowKind:
    """Where the events of a row come from."""

    name: str
    magnitude: float  # of the judged event
    box: int
    start: float
    lengths: tuple[float, ...]  # of the period, in days after ``start``
    closed: bool  # the period holds its last instant
    blinds: tuple[float, ...]

    @property
    def main(self) -> bool:
        return self.closed


def rows_of(s: Skeleton, gap: float = math.nan) -> tuple[RowKind, ...]:
    """The rows of a case; ``gap`` is that of an A case's partner."""
    if s.kind in (F_CASE, CHAIN):
        f = RowKind("F", s.m1, 0, 0.0, (s.t2,), False, BLIND_FIRST)
        b = RowKind("B", s.m2, 1, s.t2, PERIODS, True, BLIND_MAIN)
        return (f,) if s.kind == CHAIN else (f, b)
    a = RowKind("A", s.m1, 0, 0.0, PERIODS, True, BLIND_MAIN)
    return (a,) if math.isnan(gap) else (a, RowKind("P", s.m1, 0, 0.0, (gap,), False, BLIND_FIRST))


class Raw:
    """Values of one row in every catalogue world before they meet a reference."""

    def __init__(self, row: RowKind) -> None:
        w, periods = len(CATALOGUES), len(row.lengths)
        self.value = np.full((w, 4, 2, 2, 2, periods, 6), np.nan)
        self.reason = np.full(self.value.shape, NO_ROW, dtype=np.int8)
        self.kept = np.full((w, 4, 2, periods), NO_ROW, dtype=np.int32)
        self.variant = np.full((w, 4, 6, 4), np.nan)
        self.variant_reason = np.full(self.variant.shape, NO_ROW, dtype=np.int8)
        self.kept_careful = np.full((w, 4), NO_ROW, dtype=np.int32)
        self.at_mc = np.zeros((w, 4), dtype=np.int32)


class Series:
    """What one catalogue world lists of a case, in order of time."""

    def __init__(self, t: FloatArray, k: Array) -> None:
        self.t, self.k = t, k
        self._fullest: dict[tuple[int, int], int] = {}
        self._kept: dict[int, tuple[Array, Kept]] = {}
        self._samples: dict[tuple[int, int, int], Sample] = {}

    def part(self, begin: float, end: float, *, closed: bool) -> tuple[int, int]:
        """``begin < t < end``, or ``<= end``."""
        lo = int(np.searchsorted(self.t, begin, side="right"))
        return lo, max(lo, int(np.searchsorted(self.t, end, side="right" if closed else "left")))

    def fullest(self, part: tuple[int, int]) -> int:
        if part not in self._fullest:
            self._fullest[part] = int(np.bincount(self.k[slice(*part)], minlength=1).argmax())
        return self._fullest[part]

    def sample(self, part: tuple[int, int], cut: int, group: int) -> Sample:
        """``group``: periods that overlap, and so share their windows."""
        key = (*part, cut)
        if key not in self._samples:
            if cut not in self._kept:
                place = np.flatnonzero(self.k >= cut)
                self._kept[cut] = place, Kept(self.k[place], cut)
            place, kept = self._kept[cut]
            begin, end = np.searchsorted(place, part).tolist()
            self._samples[key] = Sample(kept, begin, end, group)
        return self._samples[key]


def measure(
    raw: Raw, row: RowKind, w: int, series: Series, star: int, *, s: Skeleton, sizes: Sizes
) -> None:
    """Everything of ``row`` in catalogue world ``w``; ``star`` is the background's fullest bin."""
    world = CATALOGUES[w]
    periods = sizes.periods if row.main else (0,)
    for cut, add in enumerate(PRECUT):
        for i, blind in enumerate((*row.blinds, rule_blind(row.magnitude, star, add))):
            for q in periods:
                at = (w, i, slice(None), slice(None), cut, q)
                if blind >= row.lengths[q]:
                    raw.reason[w, i, :, list(sizes.windows), cut, q] = BLIND
                    raw.kept[w, i, cut, q] = 0
                    if cut == 0 and q == 0:
                        raw.variant_reason[w, i] = BLIND
                        raw.kept_careful[w, i] = 0
                    continue
                part = series.part(
                    row.start + blind, row.start + row.lengths[q], closed=row.closed
                )  # fmt: skip
                level = series.fullest(part) + add
                sample = series.sample(part, level, row.box)
                raw.kept[w, i, cut, q] = sample.n
                variants = cut == 0 and q == 0
                for n in sizes.windows:
                    found = sample.windows(WIDTHS[n][1], check=variants and n == 0)
                    raw.value[at][:, n, 0] = sample.b
                    raw.value[at][:, n, 1:] = found.values
                    raw.reason[at][:, n] = TOO_FEW
                if not variants:
                    continue
                raw.at_mc[w, i] = sample.at_mc
                end = careful_cut(world, s.t, s.m, row.start + blind)
                careful = series.sample(part, max(level, end), row.box)
                raw.kept_careful[w, i] = careful.n
                for v, chosen in ((0, sample), (2, careful)):
                    found = chosen.windows(WIDTHS[0][1], check=True)
                    b = float(chosen.b[0])
                    raw.variant[w, i, 0, v] = b
                    raw.variant[w, i, 1:, v] = found.values[0]
                    raw.variant[w, i, 1:, v + 1] = found.checked
                    raw.variant_reason[w, i, :, v : v + 2] = TOO_FEW
                    if not math.isnan(b):
                        if chosen.is_linear():
                            raw.variant[w, i, 0, v + 1] = b
                        else:
                            raw.variant_reason[w, i, 0, v + 1] = NOT_LINEAR


def coloured(row: RowKind, raw: Raw, refs: Mapping[str, Array]) -> Columns:
    """The arrays of formats.md section 4 for one row kind of one case."""
    program = np.array([False, True])
    worlds = len(CATALOGUES)
    # [world, blind, margin, windows, pre-cut, reference, period, value]
    b = refs["b"][:, row.box][:, None, :, :, None, :, None, None]
    code, _ = colours(
        raw.value[:, :, :, :, :, None], raw.reason[:, :, :, :, :, None], b,
        program[:, None, None],
    )  # fmt: skip
    # [world, blind, reference, value, variant]
    plain, checked = refs["b"][:, row.box, 0, 0], refs["checked"][:, row.box]
    both = np.stack([plain, checked, plain, checked], axis=-1)[:, None, :, None, :]
    variant, ratio = colours(
        raw.variant[:, :, None], raw.variant_reason[:, :, None], both, program[:, None, None]
    )
    name = row.name
    return {
        f"grid_{name}": code.reshape(worlds, -1),
        f"nk_{name}": raw.kept if row.main else raw.kept[..., 0],
        f"var_{name}": variant,
        f"rat_{name}": ratio,
        f"nkc_{name}": raw.kept_careful,
        f"fn_{name}": raw.at_mc,
    }


def judge_case(
    case: Case, gap: float = math.nan, sizes: Sizes | None = None,
    clock: dict[str, float] | None = None,
) -> Columns:  # fmt: skip
    """Every row of a case in every catalogue world, and what mark K2 needs."""
    sizes = sizes or SIZES
    s, shown = case.skeleton, Shown(case)
    rows = rows_of(s, gap)
    raws = [Raw(r) for r in rows]
    shape = (len(CATALOGUES), 2)
    refs: dict[str, Array] = {
        "b": np.full((*shape, 2, 2, 2), np.nan), "checked": np.full((*shape, 2), np.nan),
        "pool": np.zeros((*shape, 2), dtype=np.bool_), "n": np.zeros(shape, dtype=np.int32),
    }  # fmt: skip
    live = np.full((len(CATALOGUES), 2, 3, 2, 2), np.nan)
    live_reason = np.full(live.shape, NO_ROW, dtype=np.int8)
    live_kept = np.full((len(CATALOGUES), 2, 3), NO_ROW, dtype=np.int32)
    latest = max(*READ_AT, *(r.start + max(r.lengths) for r in rows))
    held = shown.held() & (shown.t_sorted <= latest)
    known: dict[tuple[str, int], Reference] = {}
    for w, world in enumerate(CATALOGUES):
        if world.name not in sizes.worlds:
            continue
        began = time.process_time()
        stars = {}
        for box in {r.box for r in rows}:
            key = (SAME_BACKGROUND.get(world.name, world.name), box)
            if key not in known:
                known[key] = reference_of(*shown.background(world, box), sizes.windows)
            found = known[key]
            refs["b"][w, box], refs["checked"][w, box] = found.b, found.checked
            refs["pool"][w, box], refs["n"][w, box] = found.pool, found.n
            stars[box] = found.star
        k = shown.events(world)[shown.order]
        listed = held & (k >= 0)
        series = Series(shown.t_sorted[listed], k[listed])
        for row, raw in zip(rows, raws, strict=True):
            measure(raw, row, w, series, stars[row.box], s=s, sizes=sizes)
        for i, blind in enumerate(BLIND_FIRST[:2]):
            for j, read in enumerate(READ_AT):
                if s.t2 <= read:  # False without a follower
                    continue
                part = series.part(blind, read, closed=True)
                sample = series.sample(part, series.fullest(part) + PRECUT[0], 0)
                live[w, i, j, :, 0] = sample.b
                live[w, i, j, :, 1] = sample.windows(WIDTHS[0][1]).last
                live_reason[w, i, j] = TOO_FEW
                live_kept[w, i, j] = sample.n
        if clock is not None:
            clock[world.name] = clock.get(world.name, 0.0) + time.process_time() - began
    out: Columns = {}
    for row, raw in zip(rows, raws, strict=True):
        out |= coloured(row, raw, refs)
    reference = refs["b"][:, 0, :, 0, 0][:, None, None, :, None]
    code, _ = colours(live, live_reason, reference, np.array(False))
    out |= {
        "rt": code.reshape(len(CATALOGUES), -1), "rtk": live_kept,
        "pool": refs["pool"], "refn": refs["n"],
    }  # fmt: skip
    return out | summaries(shown)


# --------------------------------------------------------------------------- what mark K2 needs
STORED_MARKS = 50


@functools.cache
def detection_integral(number: int, curve: Curve) -> tuple[FloatArray, FloatArray]:
    """Share recorded among small events when ``max_j c_j`` is at each level of a grid: the
    detection law over the magnitude law, written apart from the code that draws."""
    w = wn.WORLDS[SKELETONS[number]]
    m = FLOOR + (np.arange(4000) + 0.5) * (w.m0 - FLOOR) / 4000
    weight = np.exp(-w.beta * (m - FLOOR))
    weight /= weight.sum()
    q = ndtr((m - 1.1) / 0.2)
    grid = np.arange(-4.0, 16.0, 0.004)
    share = [
        float(weight @ np.minimum(q, ndtr((m - level) / curve.sigma + 2.0))) for level in grid
    ]  # fmt: skip
    return grid, np.array(share)


def summaries(shown: Shown) -> Columns:
    case, s = shown.case, shown.case.skeleton
    eligible = np.ones(s.t.size, dtype=np.bool_)
    eligible[0] = False
    eligible[s.t == s.t2] = False
    n = case.u.size
    out: Columns = {
        "phi": np.array(case.phi),
        "n_events": np.array(case.t.size),
        "n_small": np.array(n),
        "e_small": np.array(case.phi * float(s.small_means().sum())),
        "n_eligible": np.array(int(eligible.sum())),
        "n_kept_skeleton": np.array(int(shown.kept_skeleton().sum())),
        "n_bg": np.array([b.n for b in case.boxes]),
    }
    few = min(n, STORED_MARKS)
    marks = (
        ("mark_u", case.u),
        ("mark_m", shown.true(CATALOGUES[0])),
        ("mark_det", case.det[shown.small]),
    )
    for name, values in marks:
        out[name] = np.full(STORED_MARKS, np.nan)
        out[name][:few] = values[:few]
    for name in ("W2a", "W2b"):
        world = CATALOGUES[NUMBER[name]]
        seen = shown.seen(world)
        if world.curve is None or seen is None:
            continue
        p = np.interp(
            shown.level[CURVES.index(world.curve)], *detection_integral(s.number, world.curve)
        )
        out[f"rec_{name}"] = np.array(int(np.count_nonzero(seen)))
        out[f"e_rec_{name}"] = np.array(float(p.sum()))
        out[f"v_rec_{name}"] = np.array(float((p * (1.0 - p)).sum()))
    return out


K2_COLUMNS = (
    "phi", "n_small", "e_small", "n_eligible", "n_kept_skeleton", "n_bg", "mark_u", "mark_m",
    "mark_det", "rec_W2a", "e_rec_W2a", "v_rec_W2a", "rec_W2b", "e_rec_W2b", "v_rec_W2b",
)  # fmt: skip


# --------------------------------------------------------------------------- parts on disk
@functools.cache
def code_hash() -> str:
    files = (sim.__file__, wn.__file__, __file__)
    return sha256_hex(b"".join(Path(str(f)).read_bytes() for f in files))[:16]


def plan_hash() -> str:
    """Of the plan, its formats and every amendment, in that order and the last by name."""
    amendments = sorted(p.name for p in PLAN.glob("amendment-*.md"))
    return sha256_hex(b"".join((PLAN / n).read_bytes() for n in (*PLAN_FILES, *amendments)))[:16]


def stamp() -> dict[str, Any]:
    """What every part must share: the code, the plan and the sizes. ``development`` says that the
    programme is one of batches that are never judged."""
    return {
        "code": code_hash(), "plan": plan_hash(), "sizes": json.loads(json.dumps(asdict(SIZES))),
        "development": SIZES.first_batch >= DEVELOPMENT,
    }  # fmt: skip


def save(path: Path, columns: Columns, seconds: float) -> None:
    meta = {
        "label": SYNTHETIC, "stamp": stamp(), "processor_seconds": seconds,
        "written": datetime.now(UTC).isoformat(timespec="seconds"),
    }  # fmt: skip
    partial = path.with_suffix(".part")
    with partial.open("wb") as file:
        np.savez_compressed(file, allow_pickle=False, meta=np.array(json.dumps(meta)), **columns)
    partial.rename(path)


def _meta(file: Any) -> dict[str, Any]:
    return dict(json.loads(str(file["meta"])))


def load(path: Path, *names: str) -> Columns:
    with np.load(path, allow_pickle=False) as file:
        if _meta(file)["stamp"] != stamp():
            msg = f"{path} was made by other code, sizes or plan; use another directory"
            raise RuntimeError(msg)
        return {n: file[n] for n in names or [k for k in file.files if k != "meta"]}


def spent_seconds(work: Path) -> float:
    total = 0.0
    for path in work.glob("*.npz"):
        with np.load(path, allow_pickle=False) as file:
            if "meta" in file.files:  # the judging program leaves files of its own there
                total += float(_meta(file)["processor_seconds"])
    return total


LABELS = ("batch", "case", "kind", "m1", "t2", "m2")


def skeleton_path(work: Path, name: str, batch: int) -> Path:
    return work / f"skeleton-{name}-{batch:03d}.npz"


def enough(kind: IntArray, batches: int) -> bool:
    """The stopping rule of formats.md section 3. It looks at labels only."""
    return bool(
        np.count_nonzero((kind == F_CASE) | (kind == CHAIN)) >= SIZES.foreshocks
        or batches >= SIZES.most_batches
    )


def batches_of(work: Path, name: str) -> list[Path]:
    out: list[Path] = []
    while (path := skeleton_path(work, name, SIZES.first_batch + len(out))).exists():
        out.append(path)
    return out


@dataclass(frozen=True)
class Plan:
    """Which cases of a skeleton world are judged, in the order of its files."""

    labels: Columns
    first: IntArray
    others: IntArray
    partner: IntArray
    unpaired: int

    @classmethod
    def of(cls, work: Path, name: str) -> Plan:
        labels = load(work / f"labels-{name}.npz")
        return cls(
            labels, *judged(labels["kind"], labels["m1"], SIZES.foreshocks, SIZES.paired)
        )  # fmt: skip

    def chunks(self) -> Iterator[tuple[str, int, IntArray, FloatArray]]:
        """(row kind, number, cases, gap of each case's partner)."""
        gaps = self.labels["t2"][self.first[self.partner]]
        nothing = np.full(self.first.size, np.nan)
        for kind, cases, gap in (("F", self.first, nothing), ("A", self.others, gaps)):
            for start in range(0, cases.size, SIZES.chunk):
                part = slice(start, start + SIZES.chunk)
                yield kind, start // SIZES.chunk, cases[part], gap[part]


def part_path(work: Path, name: str, kind: str, number: int) -> Path:
    return work / f"part-{name}-{kind}-{number:03d}.npz"


NOT_KEPT = ("fn_B", "fn_P")  # worked out for every case, kept for K1 only


def judge_chunk(work: Path, name: str, cases: IntArray, gaps: FloatArray, kind: str) -> Columns:
    made: dict[int, Columns] = {}
    rows = []
    for case, gap in zip(cases.tolist(), gaps.tolist(), strict=True):
        batch, i = divmod(case, SIZES.batch)
        if batch not in made:
            made[batch] = load(skeleton_path(work, name, SIZES.first_batch + batch))
        skeleton = Skeleton.of(SKELETONS.index(name), made[batch], i)
        found = judge_case(dress(skeleton), gap)
        if kind == "F" and skeleton.kind == CHAIN:
            found |= no_second_row()
        kept = {k: v for k, v in found.items() if not k.startswith(NOT_KEPT)}
        rows.append({f"{k}_{kind}" if k in ("rt", "rtk") else k: v for k, v in kept.items()})
    return {k: np.stack([r[k] for r in rows]) for k in rows[0]}


def no_second_row() -> Columns:
    """What the B arrays hold for a case without a B row."""
    row = RowKind("B", 0.0, 1, 0.0, PERIODS, True, BLIND_MAIN)
    shape = (len(CATALOGUES), 2)
    refs = {
        "b": np.full((*shape, 2, 2, 2), np.nan), "checked": np.full((*shape, 2), np.nan),
    }  # fmt: skip
    return coloured(row, Raw(row), refs)


def assemble_labels(work: Path, name: str) -> Columns:
    parts = [load(p, *LABELS) for p in batches_of(work, name)]
    return {k: np.concatenate([p[k] for p in parts]) for k in LABELS}


def assemble_rows(work: Path, name: str) -> tuple[Columns, Columns]:
    """``rows-<skeleton>`` and ``k2-<skeleton>``: F cases first, then A cases."""
    plan = Plan.of(work, name)
    parts: dict[str, list[Columns]] = {"F": [], "A": []}
    for kind, number, _, _ in plan.chunks():
        parts[kind].append(load(part_path(work, name, kind, number)))
    judged_cases = np.concatenate([plan.first, plan.others])
    rows: Columns = {k: plan.labels[k][judged_cases] for k in LABELS}
    rows["partner"] = np.concatenate([np.full(plan.first.size, -1), plan.partner])
    rows["unpaired"] = np.array(plan.unpaired)
    k2: Columns = {k: rows[k] for k in ("batch", "case")}
    names = {k: None for kind in ("F", "A") for p in parts[kind] for k in p}
    for key in names:
        joined = np.concatenate([p[key] for kind in ("F", "A") for p in parts[kind] if key in p])
        if key in K2_COLUMNS:
            k2[key] = joined
        if key not in K2_COLUMNS or key == "phi":
            rows[key] = joined
    simulated = [load(p, "m1", "n_direct", "e_direct") for p in batches_of(work, name)]
    for key in ("m1", "n_direct", "e_direct"):
        k2[f"sim_{key}"] = np.concatenate([p[key] for p in simulated])
    return rows, k2


# --------------------------------------------------------------------------- the run
def make_rows(work: Path, name: str) -> Columns:
    """``rows-<skeleton>``, after ``k2-<skeleton>`` has been put beside it."""
    rows, k2 = assemble_rows(work, name)
    save(work / f"k2-{name}.npz", k2, 0.0)
    return rows


def remaining(work: Path, only: Sequence[str]) -> Iterator[tuple[Path, Callable[[], Columns]]]:
    """Every part still to make with how to make it, worked out when it is asked for."""
    for name in only:
        number = SKELETONS.index(name)
        labels, rows = work / f"labels-{name}.npz", work / f"rows-{name}.npz"
        if labels.exists():
            load(labels, "kind")
        else:
            kinds = [load(p, "kind")["kind"] for p in batches_of(work, name)]
            while not kinds or not enough(np.concatenate(kinds), len(kinds)):
                batch = SIZES.first_batch + len(kinds)
                path = skeleton_path(work, name, batch)
                yield path, functools.partial(skeleton_batch, number, batch, SIZES.batch)
                kinds.append(load(path, "kind")["kind"])
            yield labels, functools.partial(assemble_labels, work, name)
        for kind, chunk, cases, gaps in Plan.of(work, name).chunks():
            path = part_path(work, name, kind, chunk)
            if path.exists():
                load(path, "n_events")
            else:
                yield path, functools.partial(judge_chunk, work, name, cases, gaps, kind)
        if rows.exists():
            load(rows, "batch")
            load(work / f"k2-{name}.npz", "batch")
        else:
            yield rows, functools.partial(make_rows, work, name)


def run(work: Path, seconds: float, only: Sequence[str] | None = None) -> int:
    """Make parts until the processor time is up: 0 when none is left, 3 when some are, 4 at the
    ceiling. A part is begun only if the longest so far would still fit."""
    work.mkdir(parents=True, exist_ok=True)
    start, spent, longest = time.process_time(), spent_seconds(work), 0.0
    for path, make in remaining(work, only or SIZES.skeletons):
        if spent >= CEILING_HOURS * 3600.0:
            sys.stderr.write(f"SYNTHETIC: {spent:.0f} processor seconds: ceiling reached\n")
            return 4
        began = time.process_time()
        if longest and began - start + longest > seconds:
            return 3
        columns = make()
        used = time.process_time() - began
        save(path, columns, used)
        spent, longest = spent + used, max(longest, used)
        sys.stdout.write(f"SYNTHETIC {path.stem}: {used:.1f} s\n")
        sys.stdout.flush()
    return 0


def finished(work: Path, only: Sequence[str]) -> bool:
    return next(remaining(work, only), None) is None


def timing(only: Sequence[str], n_first: int = 30) -> dict[str, Any]:
    """A few cases of batch 900 of every skeleton world, never judged, and what the whole would
    take. ``by_events`` puts the line of seconds against events through the events that all F and
    A cases of the batch would have on average, which a few cases estimate poorly."""
    out, total, total_by_events = [], 0.0, 0.0
    for name in only:
        number = SKELETONS.index(name)
        began = time.process_time()
        made = skeleton_batch(number, DEVELOPMENT, SIZES.batch)
        per_batch = time.process_time() - began
        first, others, partner, _ = judged(made["kind"], made["m1"], n_first, SIZES.paired)
        share = float(np.mean((made["kind"] == F_CASE) | (made["kind"] == CHAIN)))
        batches = min(SIZES.most_batches, math.ceil(SIZES.foreshocks / (share * SIZES.batch)))
        detection_integral(number, DECLARED)
        detection_integral(number, FITTED)
        seconds, by_events = batches * per_batch, batches * per_batch
        row: dict[str, Any] = {"skeleton": name, "batch_seconds": per_batch, "batches": batches}
        clock: dict[str, float] = {}
        groups = (
            ("F", first, np.full(first.size, np.nan), SIZES.foreshocks, (F_CASE, CHAIN)),
            ("A", others, made["t2"][first[partner]], SIZES.foreshocks * len(SIZES.paired) // 5,
             (A_CASE,)),
        )  # fmt: skip
        events, used, dressing = [], [], 0.0
        for kind, cases, gaps, many, kinds in groups:
            mine = []
            for i, gap in zip(cases.tolist(), gaps.tolist(), strict=True):
                began = time.process_time()
                case = dress(Skeleton.of(number, made, i))
                dressing += time.process_time() - began
                judge_case(case, gap, clock=clock)
                mine.append(time.process_time() - began)
                events.append(case.t.size)
            used += mine
            seconds += many * float(np.mean(mine))
            of_kind = np.flatnonzero(np.isin(made["kind"], kinds))[:300]
            mean_phi = 0.99 / math.log(100.0)
            expected = mean_phi * float(
                np.mean([Skeleton.of(number, made, i).small_means().sum() for i in of_kind])
            )
            line = np.polyfit(events[-len(mine) :], mine, 1)
            by_events += many * float(np.polyval(line, expected))
            row[kind] = {
                "cases": len(mine), "seconds_per_case": float(np.mean(mine)),
                "slowest": max(mine), "events_mean": float(np.mean(events[-len(mine) :])),
                "events_most": max(events[-len(mine) :]), "events_expected": expected,
            }  # fmt: skip
        row["dressing_seconds_per_case"] = dressing / len(used)
        row["seconds_per_case_by_world"] = {k: v / len(used) for k, v in clock.items()}
        row |= {
            "projected_hours": seconds / 3600.0,
            "projected_hours_by_events": by_events / 3600.0,
        }
        out.append(row)
        total, total_by_events = total + seconds, total_by_events + by_events
    return {
        "label": SYNTHETIC, "stamp": stamp(), "skeletons": out, "projected_hours": total / 3600.0,
        "projected_hours_by_events": total_by_events / 3600.0, "ceiling_hours": CEILING_HOURS,
    }  # fmt: skip


# --------------------------------------------------------------------------- the stored cases
MOST_STORED = 60_000
STORED_LIMIT = 40  # batches looked through


def stored_cases(number: int) -> tuple[list[Skeleton], list[float]]:
    """The cases of formats.md section 3 and the gap each is judged with, in the order of
    formats-k1.md. The F cases stand in order of (batch, case), an added one on the pool last."""
    by_class: dict[int, list[Skeleton]] = {g: [] for g in range(4)}
    others: dict[int, list[Skeleton]] = {k: [] for k in (A_CASE, CHAIN, FAR)}
    most = {A_CASE: 8, CHAIN: 4, FAR: 4}
    on_pool: Skeleton | None = None

    def small_enough(s: Skeleton) -> bool:
        return s.t.size + int(s.small_counts()[2].sum()) <= MOST_STORED

    def few_before(s: Skeleton) -> bool:
        return background_size(s.number, s.batch, s.case, 0)[1] < 250

    for batch in range(DEVELOPMENT, DEVELOPMENT + STORED_LIMIT):
        made = skeleton_batch(number, batch, SIZES.batch)
        for i, kind in enumerate(made["kind"].tolist()):
            if kind == F_CASE:
                mine = by_class[int(gap_class(float(made["t2"][i])))]
                if len(mine) >= 3 and on_pool is not None:
                    continue
                s = Skeleton.of(number, made, i)
                if not small_enough(s):
                    continue
                if len(mine) < 3:
                    mine.append(s)
                if on_pool is None and few_before(s):
                    on_pool = s
            elif len(others[kind]) < most[kind]:
                s = Skeleton.of(number, made, i)
                if kind != A_CASE or small_enough(s):
                    others[kind].append(s)
        if (
            on_pool is not None
            and all(len(v) == 3 for v in by_class.values())
            and all(len(v) == most[k] for k, v in others.items())
        ):
            break
    first = sorted((s for v in by_class.values() for s in v), key=lambda s: (s.batch, s.case))
    gaps = [first[i % len(first)].t2 for i in range(len(others[A_CASE]))]
    if on_pool is not None and not any(few_before(s) for s in first):
        first.append(on_pool)
    last = others[CHAIN] + others[FAR]
    return (
        first + others[A_CASE] + last,
        [s.t2 for s in first] + gaps + [math.nan] * len(last),
    )


def store_cases(number: int) -> Columns:
    """``k1-<skeleton>.npz`` as formats-k1.md lays it out. No window is stepped (amendment 1)."""
    skeletons, gaps = stored_cases(number)
    n, worlds = len(skeletons), len(CATALOGUES)
    only = np.array([s.kind in (CHAIN, FAR) for s in skeletons])
    out: Columns = {
        k: np.array([getattr(s, k) for s in skeletons])
        for k in ("batch", "case", "kind", "m1", "t2", "m2")
    }
    out |= {"label_only": only, "gap": np.array(gaps), "phi": np.full(n, np.nan)}
    out |= {"bg_n": np.zeros((n, 2), dtype=np.int64), "Zr": np.full((n, 2), np.nan)}
    out |= {k: np.full((n, 2, POOL), np.nan) for k in ("pool_u", "pool_det", "pool_err")}
    out |= {k: np.full((n, 2, 4), np.nan) for k in ("Z", "wu", "wv")}
    out["k_pool"] = np.full((worlds, n, 2, POOL), -1, dtype=np.int16)
    for name in "FBAP":
        shape = (n, worlds, 4, 2, 6, 4)
        out[f"var_{name}"] = np.full(shape, NO_ROW, dtype=np.int8)
        out[f"rat_{name}"] = np.full(shape, np.nan, dtype=np.float32)
        out[f"grid_{name}"] = np.full((n, worlds, 40), NO_ROW, dtype=np.int8)
        out[f"stepped_var_{name}"] = np.zeros(shape, dtype=np.bool_)
        out[f"stepped_grid_{name}"] = np.zeros((n, worlds, 40), dtype=np.bool_)
    out["rt"] = np.full((n, worlds, 8), NO_ROW, dtype=np.int8)
    out["stepped_rt"] = np.zeros((n, worlds, 8), dtype=np.bool_)
    events: dict[str, list[Array]] = {
        k: [] for k in ("t", "skel", "m", "dist", "u", "keep", "det", "err", "patch")
    }
    before: dict[str, list[Array]] = {k: [] for k in ("u", "det", "err", "patch")}
    k_ev: list[Array] = []
    k_bg: list[Array] = []
    for i, s in enumerate(skeletons):
        if only[i]:
            # A label-only case carries its skeleton and no marks; its phi is drawn all the same.
            out["phi"][i] = s.small_counts()[1]
            nowhere = np.full(s.t.size, np.nan)
            parts = (s.t, np.ones(s.t.size, np.bool_), s.m, s.dist, *(nowhere,) * 5)
            k_ev.append(np.tile(tenths(s.m), (worlds, 1)))
        else:
            case = dress(s)
            shown, small = Shown(case), case.u.size
            nothing = np.full(small, np.nan)
            out["phi"][i] = case.phi
            parts = (
                case.t, np.arange(case.t.size) < s.t.size, np.append(s.m, nothing),
                np.append(s.dist, nothing), np.append(np.full(s.t.size, np.nan), case.u),
                np.append(case.keep, np.zeros(small)), case.det, case.err, case.patch,
            )  # fmt: skip
            k_ev.append(np.stack([shown.events(w) for w in CATALOGUES]))
            for b, box in enumerate(case.boxes):
                out["bg_n"][i, b], out["Zr"][i, b] = box.n, box.z_pool
                out["pool_u"][i, b], out["pool_det"][i, b] = box.pool_u, box.pool_det
                out["pool_err"][i, b], out["Z"][i, b] = box.pool_err, box.z
                out["wu"][i, b], out["wv"][i, b] = box.before, box.after
                for key, marks in before.items():
                    marks.append(getattr(box, key))
                lists = [shown.background(w, b) for w in CATALOGUES]
                k_bg.append(np.stack([x[0] for x in lists]))
                out["k_pool"][:, i, b] = np.stack([x[1] for x in lists])
            _store_values(out, i, judge_case(case, gaps[i] if s.kind == A_CASE else math.nan))
        for key, values in zip(events, parts, strict=True):
            events[key].append(values)
    out["ev_off"] = np.concatenate([[0], np.cumsum([x.size for x in events["t"]])])
    out |= {f"ev_{k}": np.concatenate(v) for k, v in events.items()}
    out |= {f"bg_{k}": np.concatenate(v) for k, v in before.items()}
    out |= {"k_ev": np.concatenate(k_ev, axis=1), "k_bg": np.concatenate(k_bg, axis=1)}
    return out


def _store_values(out: Columns, i: int, found: Columns) -> None:
    for name, picked in (("F", K1_F), ("P", K1_F), ("A", K1_M), ("B", K1_M)):
        if f"var_{name}" not in found:
            continue
        out[f"var_{name}"][i], out[f"rat_{name}"][i] = found[f"var_{name}"], found[f"rat_{name}"]
        out[f"grid_{name}"][i] = found[f"grid_{name}"][:, picked]
    out["rt"][i] = found["rt"][:, K1_RT]


# --------------------------------------------------------------------------- marks K2 and K3
def _z(found: float, expected: float, variance: float) -> dict[str, float]:
    return {"found": found, "expected": expected, "z": (found - expected) / math.sqrt(variance)}


def constants_of(name: str, k2: Columns) -> dict[str, Any]:
    """K2 for one skeleton world, from the stored summaries.

    Direct followers are counted over all simulated cases: a judged F case is one that has a
    larger follower, and so has more of them than the law says.
    """
    w = wn.WORLDS[name]
    omega = 1.0 - (1.0 + HORIZON / w.c) ** (1.0 - w.p)
    direct = float(np.sum(w.g0 * np.exp(w.alpha * (k2["sim_m1"] - w.m0)) * omega))
    small = float(k2["e_small"].sum())
    phi, eligible = k2["phi"], k2["n_eligible"]
    sizes = np.arange(150, 5000)
    p = np.log1p(1.0 / sizes) / math.log(5000.0 / 150.0)
    mean = float(p @ sizes)
    n_bg = k2["n_bg"].size
    row: dict[str, Any] = {
        "direct_followers": _z(float(k2["sim_n_direct"].sum()), direct, direct),
        "small_events": _z(float(k2["n_small"].sum()), small, small),
        "skeleton_kept": _z(
            float(k2["n_kept_skeleton"].sum()), float((phi * eligible).sum()),
            float((phi * (1.0 - phi) * eligible).sum()),
        ),
        "background_sizes": _z(
            float(k2["n_bg"].sum()), n_bg * mean, n_bg * (float(p @ sizes**2) - mean**2)
        ),
    }  # fmt: skip
    for world in ("W2a", "W2b"):
        row[f"recorded_{world}"] = _z(
            *(float(k2[f"{k}_{world}"].sum()) for k in ("rec", "e_rec", "v_rec"))
        )
    m = k2["mark_m"][~np.isnan(k2["mark_m"])]
    law = (1.0 - np.exp(-w.beta * (m - 0.95))) / (1.0 - math.exp(-w.beta * (w.m0 - 0.95)))
    row["p_small_magnitudes"] = float(stats.kstest(law, "uniform").pvalue)
    for key in ("mark_u", "mark_det"):
        marks = k2[key][~np.isnan(k2[key])]
        row[f"p_{key}"] = float(stats.kstest(marks, "uniform").pvalue)
    row["passed"] = all(
        abs(v["z"]) < 4.0 if isinstance(v, dict) else v >= 1e-4 for v in row.values()
    )
    return row


def mark_constants(work: Path, only: Sequence[str]) -> dict[str, Any]:
    """K2."""
    rows = {name: constants_of(name, load(work / f"k2-{name}.npz")) for name in only}
    return {"passed": all(r["passed"] for r in rows.values()), "skeletons": rows}


def mark_estimator(only: Sequence[str]) -> dict[str, Any]:
    """K3."""
    rows: dict[str, Any] = {}
    for name in only:
        w, rng = wn.WORLDS[name], generator(SKELETONS.index(name), ESTIMATOR, DEVELOPMENT)
        k = tenths(magnitude(rng.random((2000, 400)), w.beta, w.m_top)).astype(np.int64)
        above = k >= 12
        b = b_value(above.sum(axis=1), (k * above).sum(axis=1), np.array(12))
        truth = w.beta / LN10
        big = tenths(magnitude(rng.random(200_000), w.beta, w.m_top))
        row = {
            "b_mean": float(b.mean()), "b_true": truth, "relative": float(b.mean()) / truth - 1.0,
            "fullest_bin": int(np.bincount(big).argmax()) / 10.0,
        }  # fmt: skip
        row["passed"] = bool(abs(row["relative"]) <= 0.01 and row["fullest_bin"] == 1.0)
        rows[name] = row
    return {"passed": all(r["passed"] for r in rows.values()), "skeletons": rows}


def check(work: Path, only: Sequence[str]) -> dict[str, Any]:
    if not finished(work, only):
        msg = "the programme is not finished"
        raise RuntimeError(msg)
    return {
        "label": SYNTHETIC, "synthetic": True, "stamp": stamp(),
        "processor_hours": spent_seconds(work) / 3600.0,
        "K2": mark_constants(work, only), "K3": mark_estimator(only),
    }  # fmt: skip


# --------------------------------------------------------------------------- command line
def main(argv: Sequence[str] | None = None) -> int:
    global SIZES  # noqa: PLW0603
    parser = argparse.ArgumentParser(description="SYNTHETIC: the foreshock traffic light's null")
    parser.add_argument("step", choices=("time", "k1", "run", "check"))
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--seconds", type=float, default=540.0, help="of processor time")
    parser.add_argument("--only", nargs="+", choices=SKELETONS, default=list(SIZES.skeletons))
    parser.add_argument(
        "--rehearsal", action="store_true", help="a small programme of batches from 900 on"
    )
    parser.add_argument("--cases", type=int, default=30, help="F cases that `time` takes")
    args = parser.parse_args(argv)
    if args.rehearsal:
        SIZES = REHEARSAL
    if args.step == "run":
        return run(args.work, args.seconds, args.only)
    if args.step == "check" and args.out is None:
        parser.error("check needs --out")
    args.work.mkdir(parents=True, exist_ok=True)
    if args.step == "k1":
        for name in args.only:
            began = time.process_time()
            columns = store_cases(SKELETONS.index(name))
            used = time.process_time() - began
            save(args.work / f"k1-{name}.npz", columns, used)
            sys.stdout.write(f"SYNTHETIC k1-{name}: {used:.1f} s\n")
        return 0
    found = timing(args.only, args.cases) if args.step == "time" else check(args.work, args.only)
    text = json.dumps(found, indent=1) + "\n"
    if args.step == "time":
        (args.work / "timing.json").write_text(text, encoding="utf-8")
        sys.stdout.write(text)
    else:
        args.out.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

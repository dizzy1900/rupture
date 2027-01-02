"""Made-up catalogues in which aftershocks do, or do not, follow the old map. SYNTHETIC.

``experiments/_old-map-aftershocks/plan.md`` section 3 declares every world, number and rule here
(ADR-0121, proposed). Nothing in this module reads a catalogue. The time law, the magnitudes and the
round zones are those of :mod:`rupture.pipelines.practice_worlds` and of its relatives with a map.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from functools import cached_property

import numpy as np
import numpy.typing as npt
from scipy.special import ndtr

from rupture.pipelines.practice_worlds import (
    ABOVE,
    ALPHA,
    BINS,
    BRANCHING,
    DELAY,
    LABEL,
    POWER,
    SHARES,
    SMALLEST,
    STATEMENT,
    STEP,
    productivity,
)

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]

# Declared in the plan. Do not edit after the judged run.
SEED = 20270121
DEBUGGING, TUNING, SECOND, JUDGING_B, JUDGING_A, CHECKS = 0, 1, 2, 3, 4, 5
SIDE = 100.0
AREA = SIDE**2
CLOUDS: FloatArray = np.asarray(0.25 * 2.0 ** np.arange(10), np.float64)
ZONE, GROWTH, TAIL = 2.0, 0.7, 0.6
QUIET, LIVELY = 0.02, 0.2
"""Background events a day."""
EVEN_SHARE, FAULTS, BLUR, SCATTER = 0.3, 8, 1.0, math.radians(20.0)
POINTS = (-4.0, -2.0, 0.0, 2.0, 4.0)
NODE, AT_NODES = 10.0, 0.2
TURNS = 720
"""Directions on a circle when one is drawn, or averaged over, in proportion to the structure."""


@dataclass(frozen=True)
class World:
    """One made-up law. ``error``: sizes of the recorded place's error along and across one way."""

    name: str
    says: str
    follows: float = 0.0
    background: float = QUIET
    error: tuple[float, float] = (0.0, 0.0)
    stated: float = 1.0
    """The location error the test is told: one standard deviation, in one direction, km."""
    stretched: bool = False
    at_nodes: bool = False
    renewed: bool = False
    loaded: bool = False

    @property
    def exact(self) -> bool:
        """Whether recorded places are true, so that the true law can be scored exactly."""
        return self.error == (0.0, 0.0) and not self.at_nodes


LEAN = (2.5, 0.5)
LEAN_STATED = math.sqrt((LEAN[0] ** 2 + LEAN[1] ** 2) / 2.0)
WORLDS: dict[str, World] = {
    w.name: w
    for w in (
        World("round", "ETAS with round zones is exactly right"),
        World("little", "a fifth of aftershocks follow the lasting structure", 0.2),
        World("middling", "two in five follow it", 0.4),
        World("lot", "nine in ten follow it", 0.9),
        World("stretched", "zones are stretched along the nearest fault", stretched=True),
        World("blurred", "round zones, places wrong by 1 km", error=(1.0, 1.0)),
        World("leaning", "round zones, all errors the same way", error=LEAN, stated=LEAN_STATED),
        World("misstated", "round zones, errors twice the size stated", error=(2.0, 2.0)),
        World("nodes", "round zones, a fifth of events at default places", at_nodes=True),
        World("busy", "round zones, much background", background=LIVELY),
        World("worst", "round, leaning and busy at once", background=LIVELY, error=LEAN,
              stated=LEAN_STATED),
        World("stretched-blurred", "stretched, places wrong by 1 km", error=(1.0, 1.0),
              stretched=True),
        World("middling-leaning", "two in five follow it, all errors the same way", 0.4,
              error=LEAN, stated=LEAN_STATED),
        World("outdated", "two in five follow it, and half the faults are replaced", 0.4,
              renewed=True),
        World("loaded", "aftershocks follow fault length, the background a distorted picture", 0.9,
              loaded=True),
    )
}  # fmt: skip
NULL_WORLDS = ("round", "blurred", "leaning", "misstated", "nodes", "busy", "worst", "stretched",
               "stretched-blurred")  # fmt: skip


def generator(purpose: int, world: str, size: int, index: int) -> np.random.Generator:
    return np.random.default_rng([SEED, purpose, list(WORLDS).index(world), size, index])


def zone_weights(sizes: npt.ArrayLike, tail: float) -> FloatArray:
    """Share of each of the ten clouds in a zone, one row a size."""
    u = np.atleast_1d(np.asarray(sizes, np.float64))[:, None] ** 2 / CLOUDS**2
    log = tail * np.log(u) - 0.5 * u
    share = np.exp(log - log.max(axis=1, keepdims=True))
    return np.asarray(share / share.sum(axis=1, keepdims=True), np.float64)


def share_inside(x: npt.ArrayLike, y: npt.ArrayLike, sd: npt.ArrayLike) -> FloatArray:
    """Share of a round normal cloud around each place that falls inside the square."""
    x, y, sd = (np.asarray(a, np.float64) for a in (x, y, sd))
    return np.asarray(
        (ndtr((SIDE - x) / sd) - ndtr(-x / sd)) * (ndtr((SIDE - y) / sd) - ndtr(-y / sd))
    )


def inside(x: FloatArray, y: FloatArray) -> npt.NDArray[np.bool_]:
    return np.asarray((x >= 0.0) & (x <= SIDE) & (y >= 0.0) & (y <= SIDE))


# ------------------------------------------------------------------------------ the structure
@dataclass(frozen=True)
class Faults:
    """Blurred lines: middle, length, direction and weight of each."""

    x: FloatArray
    y: FloatArray
    length: FloatArray
    way: FloatArray
    weight: FloatArray

    def _along(self, x: FloatArray, y: FloatArray) -> tuple[FloatArray, FloatArray]:
        dx, dy = x[..., None] - self.x, y[..., None] - self.y
        c, s = np.cos(self.way), np.sin(self.way)
        return dx * c + dy * s, dy * c - dx * s

    def each(self, x: FloatArray, y: FloatArray) -> FloatArray:
        """Density a km² of each fault, ``(..., faults)``, whole over the plane."""
        u, v = self._along(x, y)
        out, near = np.zeros(v.shape), np.abs(v) < 9.0 * BLUR  # beyond, less than 1e-18
        half = np.broadcast_to(0.5 * self.length, v.shape)[near]
        ends = ndtr((u[near] + half) / BLUR) - ndtr((u[near] - half) / BLUR)
        across = np.exp(-0.5 * (v[near] / BLUR) ** 2) / (BLUR * math.sqrt(2.0 * math.pi))
        out[near] = ends * across / (2.0 * half)
        return out

    @cached_property
    def whole(self) -> float:
        """The weights' sum, each times the share of its fault inside the square."""
        at, weight = np.polynomial.legendre.leggauss(200)
        u = 0.5 * self.length[:, None] * at
        x = self.x[:, None] + u * np.cos(self.way)[:, None]
        y = self.y[:, None] + u * np.sin(self.way)[:, None]
        return float(self.weight @ (share_inside(x, y, BLUR) @ weight * 0.5))

    def density(self, x: FloatArray, y: FloatArray) -> FloatArray:
        """The structure ``S``: a share even, the rest on the faults. Inside the square only."""
        on = self.each(x, y) @ self.weight / self.whole
        return np.asarray(EVEN_SHARE / AREA + (1.0 - EVEN_SHARE) * on)

    def nearest(self, x: FloatArray, y: FloatArray) -> FloatArray:
        """Direction of the fault whose line, ends included, is nearest."""
        u, v = self._along(x, y)
        beyond = np.maximum(np.abs(u) - 0.5 * self.length, 0.0)
        return np.asarray(self.way[np.argmin(np.hypot(beyond, v), axis=-1)])

    def draw(self, rng: np.random.Generator, n: int) -> tuple[FloatArray, FloatArray]:
        """Places drawn from the structure."""
        x, y = rng.random(n) * SIDE, rng.random(n) * SIDE
        left = np.flatnonzero(rng.random(n) >= EVEN_SHARE)
        while left.size:
            f = rng.choice(self.x.size, left.size, p=self.weight / self.weight.sum())
            u = (rng.random(left.size) - 0.5) * self.length[f]
            x[left] = self.x[f] + u * np.cos(self.way[f]) + rng.normal(size=left.size) * BLUR
            y[left] = self.y[f] + u * np.sin(self.way[f]) + rng.normal(size=left.size) * BLUR
            left = left[~inside(x[left], y[left])]
        return x, y

    def circle(self, x: FloatArray, y: FloatArray, r: FloatArray, turns: int = TURNS) -> FloatArray:
        """The structure along circles, ``(circles, turns)``; 0 outside the square."""
        way = 2.0 * math.pi * (np.arange(turns) + 0.5) / turns
        px, py = x[:, None] + r[:, None] * np.cos(way), y[:, None] + r[:, None] * np.sin(way)
        out = np.zeros(px.shape)
        within = inside(px, py)
        out[within] = self.density(px[within], py[within])
        return out


def draw_faults(rng: np.random.Generator, regional: float) -> Faults:
    length = rng.uniform(20.0, 60.0, FAULTS)
    return Faults(rng.random(FAULTS) * SIDE, rng.random(FAULTS) * SIDE, length,
                  regional + rng.normal(size=FAULTS) * SCATTER, length)  # fmt: skip


@dataclass(frozen=True)
class Hidden:
    """What no model is given. ``parent`` is -1 for background, else the parent's number."""

    x: FloatArray
    y: FloatArray
    parent: IntArray
    background: tuple[Faults, Faults]
    """What the background follows, before and after the faults are renewed."""
    guide: tuple[Faults, Faults]
    """What aftershocks follow."""
    renewed: float = math.inf


@dataclass(frozen=True)
class Catalogue:
    world: World
    times: FloatArray
    bins: IntArray
    x: FloatArray
    y: FloatArray
    hidden: Hidden = field(repr=False)

    @property
    def magnitudes(self) -> FloatArray:
        return np.asarray(SMALLEST + STEP * self.bins, np.float64)


# ------------------------------------------------------------------------------- drawing
@dataclass
class _Rows:
    t: FloatArray
    k: IntArray
    x: FloatArray
    y: FloatArray
    tx: FloatArray
    ty: FloatArray
    parent: IntArray
    """Row number of the parent among all rows so far."""


class _Maker:
    def __init__(self, rng: np.random.Generator, world: World) -> None:
        self.rng, self.world = rng, world
        regional = float(rng.random()) * math.pi
        old = draw_faults(rng, regional)
        new = old
        if world.renewed:
            other, keep = draw_faults(rng, regional), np.arange(FAULTS) >= FAULTS // 2
            new = Faults(*(np.where(keep, a, b) for a, b in
                           ((getattr(old, n), getattr(other, n))
                            for n in ("x", "y", "length", "way", "weight"))))  # fmt: skip
        self.guide = (old, new)
        self.source = self.guide
        if world.loaded:
            load = replace(old, weight=old.length * np.exp(rng.normal(size=FAULTS)))
            self.source = (load, load)
        self.lean = float(rng.random()) * math.pi
        self.sizes: FloatArray = np.asarray(ZONE * np.exp(GROWTH * ABOVE))
        self.clouds = np.cumsum(zone_weights(self.sizes, TAIL), axis=1)
        self.each = productivity(BRANCHING, ALPHA)

    def record(self, tx: FloatArray, ty: FloatArray) -> tuple[FloatArray, FloatArray]:
        rng, n, (a, b) = self.rng, tx.size, self.world.error
        x, y = tx.copy(), ty.copy()
        if a > 0.0:
            u, v = rng.normal(size=n) * a, rng.normal(size=n) * b
            c, s = math.cos(self.lean), math.sin(self.lean)
            x, y = x + u * c - v * s, y + u * s + v * c
        if self.world.at_nodes:
            moved = (rng.random(n) < AT_NODES) & inside(x, y)
            for at in (x, y):
                at[moved] = np.minimum(np.floor(at[moved] / NODE), 9.0) * NODE + 0.5 * NODE
        return x, y

    def background(self, start: float, stop: float, era: int) -> _Rows:
        rng = self.rng
        n = int(rng.poisson(self.world.background * (stop - start)))
        t = start + rng.random(n) * (stop - start)
        tx, ty = self.source[era].draw(rng, n)
        x, y = self.record(tx, ty)
        out = np.flatnonzero(~inside(x, y))
        while out.size:  # an error carried it outside: another place
            tx[out], ty[out] = self.source[era].draw(rng, out.size)
            x[out], y[out] = self.record(tx[out], ty[out])
            out = out[~inside(x[out], y[out])]
        k = rng.choice(BINS, size=n, p=SHARES).astype(np.int64)
        return _Rows(t, k, x, y, tx, ty, np.full(n, -1, np.int64))

    def place(self, tx: FloatArray, ty: FloatArray, k: IntArray, era: int) -> FloatArray:
        """True places of one aftershock of each parent, ``(2, n)``."""
        rng, n = self.rng, tx.size
        cloud = np.minimum((rng.random(n)[:, None] > self.clouds[k]).sum(axis=1), CLOUDS.size - 1)
        step = rng.normal(size=(2, n)) * CLOUDS[cloud]
        if self.world.stretched:
            way = self.guide[era].nearest(tx, ty)
            far = rng.choice(POINTS, n) * self.sizes[k]
            step += far * np.stack((np.cos(way), np.sin(way)))
        at = np.stack((tx, ty)) + step
        again = np.flatnonzero((rng.random(n) < self.world.follows) & inside(at[0], at[1]))
        for some in np.array_split(again, max(1, again.size // 400)):
            r = np.hypot(step[0, some], step[1, some])
            along = np.cumsum(self.guide[era].circle(tx[some], ty[some], r), axis=1)
            seen = along[:, -1] > 0.0  # else a sliver only is inside, and the first place stays
            some, r, along = some[seen], r[seen], along[seen]  # noqa: PLW2901
            pick = (along < (rng.random(some.size) * along[:, -1])[:, None]).sum(axis=1)
            jitter = rng.random(some.size)
            for first in (True, False):
                way = 2.0 * math.pi * (pick + (jitter if first else 0.5)) / TURNS
                new = np.stack((tx[some] + r * np.cos(way), ty[some] + r * np.sin(way)))
                # Where the jitter left the square: the middle of the turn, which is inside.
                these = np.full(some.size, True) if first else ~inside(at[0, some], at[1, some])
                at[:, some[these]] = new[:, these]
        return np.asarray(at)

    def descend(self, rows: _Rows, stop: float, era: int, since: float | None = None) -> _Rows:
        """Adds every descendant that comes before ``stop``. With ``since``, the rows given are the
        past, and only what comes after ``since`` is added."""
        rng, first = self.rng, 0
        while first < rows.t.size:
            t, k = rows.t[first:], rows.k[first:]
            # Chance that a delay is still to come, for parents of the past.
            left = np.ones(t.size)
            if since is not None:
                left = (1.0 + np.maximum(since - t, 0.0) / DELAY) ** (1.0 - POWER)
            source = np.repeat(np.arange(t.size), rng.poisson(self.each[k] * left))
            u = (1.0 - rng.random(source.size)) * left[source]
            when = t[source] + DELAY * np.expm1(-np.log(u) / (POWER - 1.0))
            source, when = source[when < stop], when[when < stop]
            tx, ty = self.place(rows.tx[first + source], rows.ty[first + source], k[source], era)
            x, y = self.record(tx, ty)
            kept = inside(x, y)
            size = int(kept.sum())
            bins = rng.choice(BINS, size=size, p=SHARES).astype(np.int64)
            new = (when[kept], bins, x[kept], y[kept], tx[kept], ty[kept], first + source[kept])
            first = rows.t.size
            rows = _Rows(*(np.concatenate((a, b)) for a, b in
                           zip(vars(rows).values(), new, strict=True)))  # fmt: skip
        return rows


def _sorted(rows: _Rows, count: int) -> _Rows:
    order = np.argsort(rows.t, kind="stable")
    rank = np.empty(order.size, np.int64)
    rank[order] = np.arange(order.size)
    parent = np.where(rows.parent < 0, -1, rank[np.maximum(rows.parent, 0)])
    some = order[:count]
    return _Rows(
        rows.t[some], rows.k[some], rows.x[some], rows.y[some], rows.tx[some], rows.ty[some],
        np.asarray(parent[some], np.int64),
    )  # fmt: skip


def draw(rng: np.random.Generator, name: str, events: int, training: int = 0) -> Catalogue:
    """The first ``events`` events of a world that begins empty on day 0.

    In *outdated* half the faults are renewed when event number ``training`` has come.
    """
    world = WORLDS[name]
    maker = _Maker(rng, world)
    days = 3.0 * events * (1.0 - BRANCHING) / world.background + 1000.0
    rows = maker.descend(maker.background(0.0, days, 0), days, 0)
    if rows.t.size < events:
        msg = f"{name}: only {rows.t.size} of {events} events came"
        raise RuntimeError(msg)
    rows, when = _sorted(rows, events), math.inf
    if world.renewed:
        past = _sorted(rows, training)
        when = float(past.t[-1])
        stop = when + days
        later = maker.descend(past, stop, 1, since=when)
        fresh = maker.descend(maker.background(when, stop, 1), stop, 1)
        fresh.parent[fresh.parent >= 0] += later.t.size
        rows = _sorted(_Rows(*(np.concatenate((a, b)) for a, b in
                               zip(vars(later).values(), vars(fresh).values(),
                                   strict=True))), events)  # fmt: skip
        if rows.t.size < events:
            msg = f"{name}: only {rows.t.size} of {events} events came"
            raise RuntimeError(msg)
    hidden = Hidden(rows.tx, rows.ty, rows.parent, maker.source, maker.guide, when)
    return Catalogue(world, rows.t, rows.k, rows.x, rows.y, hidden)


__all__ = ["LABEL", "STATEMENT", "WORLDS", "Catalogue", "draw", "generator"]

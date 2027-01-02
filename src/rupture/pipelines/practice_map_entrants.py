"""The entrants of the practice worlds with a map: ETAS, its relatives, the network. SYNTHETIC.

``experiments/_practice-worlds-map/plan.md`` section 5 declares them (ADR-0119, proposed). Each has
the two methods of :class:`rupture.pipelines.practice_map_worlds.MapModel` and is scored like
anybody's; each also has ``quick``, which gives the same scores without the whole array (mark M5).
"""

from __future__ import annotations

import copy
import json
import math
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import torch
from scipy.optimize import minimize
from scipy.special import ndtr

from rupture.models.challengers.ntpp.kernels import gr_log_density
from rupture.models.challengers.ntpp.model import FEATURE_NAMES, NeuralKernelHawkes, NTPPConfig
from rupture.models.data import Standardiser
from rupture.pipelines.practice_entrants import CONVERGED, LARGEST_STEP, PATIENCE
from rupture.pipelines.practice_map_worlds import (
    ACROSS,
    CLOUDS,
    EDGES,
    EVEN,
    LINES,
    SIDE,
    SIZES,
    WIDTHS,
    Follower,
    Law,
    MapCatalogue,
    Zones,
    in_lines,
    line_points,
    normal,
    point_rates,
    score_law,
    slot_means,
    slots_and_cells,
    still,
    zone_weights,
)
from rupture.pipelines.practice_worlds import (
    ABOVE,
    BINS,
    SHARES,
    SMALLEST,
    STEP,
    FloatArray,
    IntArray,
    bins_of,
    productivity,
)

# Declared in the plan. Do not edit after the judged run.
SMOOTHING = (4.0, 8.0, 16.0)
FADING = (25.0, 80.0, 250.0)
FADING_WIDTH = 4.0
ROUNDS = 4
LEAST_SHARE = 1e-5
"""A pair of events that gives less than this share of a rate after the first fit is dropped."""
LIKELY = 0.02
FLAT = 1e-7
CLASSES = (0.45, 0.95, 1.45, 1.95)
SEVEN = np.arange(-3, 4)
LOG = math.log
TIME_START = (0.5, 0.5, 1.0, 0.03, 0.1)
"""Background as a share of the mean rate, branching ratio, alpha, c in days, p - 1."""
ZONE_START = (3.0, 0.5, 1.0)
"""Zone size in km, its growth, its tail."""
TIME_BOUNDS = ((-7.0, 1.5), (0.0, 2.25), (LOG(1e-4), LOG(30.0)), (LOG(0.01), LOG(3.0)))
SIZE_BOUNDS, GROWTH_BOUNDS, TAIL_BOUNDS = (LOG(0.2), LOG(60.0)), (-0.5, 2.3), (LOG(0.1), LOG(5.0))
ETAS_DESIGN = np.column_stack((np.ones(BINS), ABOVE))
CLASS_DESIGN = np.eye(len(CLASSES) + 1)[np.digitize(ABOVE, CLASSES)]


# -------------------------------------------------------------------------------------- the maps
def mass_inside(x: FloatArray, y: FloatArray, sd: float) -> FloatArray:
    """Share of a round normal cloud around each place that falls inside the square."""
    return np.asarray(
        (ndtr((SIDE - x) / sd) - ndtr(-x / sd)) * (ndtr((SIDE - y) / sd) - ndtr(-y / sd))
    )


@dataclass(frozen=True)
class StillMap:
    """An even part, and past events smoothed with three widths, each event by its chance of being
    background. ``mix`` holds the four weights."""

    x: FloatArray
    y: FloatArray
    chances: FloatArray
    mix: FloatArray

    def parts(self, x: FloatArray, y: FloatArray, *, own: bool = False) -> FloatArray:
        """Each part's density a km² at some places, ``(4, places)``. ``own``: these are the
        map's own events, and each is left out of its own density."""
        out = [np.full(x.size, 1.0 / SIDE**2)]
        for sd in SMOOTHING:
            near = normal(x[:, None] - self.x, y[:, None] - self.y, sd * sd, sd * sd)
            near /= mass_inside(self.x, self.y, sd)
            if own:
                np.fill_diagonal(near, 0.0)
            left = self.chances.sum() - (self.chances if own else 0.0)
            out.append(near @ self.chances / left)
        return np.stack(out)

    def cells(self) -> FloatArray:
        """Share of the map in each cell."""
        out = self.mix[0] * EVEN
        wide = np.array(SMOOTHING)
        across, up = in_lines(self.x, wide), in_lines(self.y, wide)
        for m, weight in enumerate(self.mix[1:]):
            a, u = across[:, m], up[:, m]
            each = self.chances / (a.sum(axis=1) * u.sum(axis=1) * self.chances.sum())
            out = out + weight * (a.T @ (each[:, None] * u))
        return np.asarray(out, np.float64)


def softmax(logits: FloatArray) -> FloatArray:
    """Weights of the even part, whose logit is 0, and of the others."""
    e = np.exp(np.append(0.0, logits))
    return np.asarray(e / e.sum(), np.float64)


# -------------------------------------------------------------------------- the likelihood of ETAS
@dataclass(frozen=True)
class Shape:
    """What a plain relative adds to round zones: points near the parent, and an added error."""

    points: FloatArray = field(default_factory=lambda: np.zeros((1, BINS, 2)))
    chances: FloatArray = field(default_factory=lambda: np.ones(1))
    widen: float = 0.0


class PairLoss:
    """Minus the log-likelihood of ETAS with a map, and its slopes, over pairs of events.

    The events from number ``first`` on are scored; what came before is history. The numbers are
    ``ln mu``, the map's logits, ``ln n, alpha, ln c, ln(p - 1)``, the zone sizes' ``design``
    coefficients in ``ln d``, and ``ln`` of the tail.
    """

    def __init__(
        self, times: FloatArray, bins: IntArray, x: FloatArray, y: FloatArray, first: int = 0
    ) -> None:
        self.t, self.b, self.x, self.y, self.first = times, bins, x, y, first
        self.start = float(times[first - 1]) if first else 0.0
        self.days = float(times[-1]) - self.start
        target, source = np.tril_indices(times.size, -1)
        scored = target >= first
        target, source = target[scored], source[scored]
        order = np.argsort(bins[source], kind="stable")
        self._keep(target[order], source[order])
        self.design, self.shape = ETAS_DESIGN, Shape()
        self.maps = np.full((1, times.size - first), 1.0 / SIDE**2)
        self.reshape(self.shape)

    def _keep(self, target: IntArray, source: IntArray) -> None:
        self.target, self.source = target - self.first, source
        self.age = self.t[target] - self.t[source]
        self.dx, self.dy = self.x[target] - self.x[source], self.y[target] - self.y[source]
        self.cut = np.searchsorted(self.b[source], np.arange(BINS + 1))

    def reshape(self, shape: Shape) -> None:
        """Each cloud's density for each pair, and its share inside the square for each event."""
        self.shape = shape
        kind = self.b[self.source]
        near = np.zeros((self.source.size, CLOUDS.size))
        inside = np.zeros((self.t.size, CLOUDS.size))
        for p, chance in enumerate(shape.chances):
            dx = self.dx - shape.points[p, kind, 0]
            dy = self.dy - shape.points[p, kind, 1]
            far = -0.5 * (dx * dx + dy * dy)
            x = self.x + shape.points[p, self.b, 0]
            y = self.y + shape.points[p, self.b, 1]
            for c, v in enumerate((CLOUDS**2 + shape.widen**2).tolist()):
                near[:, c] += chance / (2.0 * math.pi * v) * np.exp(far / v)
                inside[:, c] += chance * mass_inside(x, y, math.sqrt(v))
        self.near, self.inside = near, inside

    def prune(self, z: FloatArray, least: float = LEAST_SHARE) -> None:
        kept = self.terms(z)[3] > least
        near = self.near[kept]
        self._keep(self.target[kept] + self.first, self.source[kept])
        self.near = near

    # ------------------------------------------------------------------------------- the numbers
    def split(self, z: FloatArray) -> tuple[float, FloatArray, FloatArray, FloatArray, float]:
        """Background a day, map weights, the four in time, coefficients of ``ln d``, the tail."""
        m = self.maps.shape[0]
        return math.exp(z[0]), softmax(z[1:m]), z[m : m + 4], z[m + 4 : -1], math.exp(z[-1])

    def sizes(self, z: FloatArray) -> FloatArray:
        return np.asarray(np.exp(self.design @ self.split(z)[3]), np.float64)

    def law(self, z: FloatArray) -> Law:
        mu, _, (n, alpha, c, less), _, tail = self.split(z)
        s = self.shape
        zones = Zones(
            zone_weights(self.sizes(z), tail), s.points, s.chances, (s.widen**2, s.widen**2)
        )
        return Law(mu, productivity(math.exp(n), alpha), math.exp(c), 1.0 + math.exp(less), zones)

    def _weights(self, z: FloatArray) -> tuple[FloatArray, FloatArray, FloatArray]:
        """Each cloud's share by bin, and its slopes in ``ln d`` and ``ln tail``."""
        d, tail = self.sizes(z), self.split(z)[4]
        w = zone_weights(d, tail)
        u = d[:, None] ** 2 / CLOUDS**2
        by_size, by_tail = 2.0 * tail - u, tail * np.log(u)
        return (
            w,
            w * (by_size - (w * by_size).sum(axis=1, keepdims=True)),
            w * (by_tail - (w * by_tail).sum(axis=1, keepdims=True)),
        )

    def terms(self, z: FloatArray) -> tuple[float, FloatArray, FloatArray, FloatArray]:
        """Log-likelihood; by event the whole rate and the chance of background; by pair the
        source's share of the rate."""
        value, rate, steady, share, *_ = self._parts(z)
        return value, rate, steady / rate, share

    def _parts(self, z: FloatArray) -> tuple[Any, ...]:
        mu, mix, (n, alpha, log_c, log_less), _, _ = self.split(z)
        c, less = math.exp(log_c), math.exp(log_less)
        each = productivity(math.exp(n), alpha)
        weights = self._weights(z)
        near = np.empty((self.age.size, 3))
        for k in range(BINS):
            a, e = self.cut[k], self.cut[k + 1]
            if e > a:
                near[a:e] = self.near[a:e] @ np.stack([w[k] for w in weights], axis=1)
        old = np.log1p(self.age / c)
        amount = each[self.b[self.source]] * less / c * np.exp(-(1.0 + less) * old)
        triggered = np.bincount(
            self.target, amount * near[:, 0], minlength=self.t.size - self.first
        )
        steady = mu * (mix @ self.maps)
        rate = steady + triggered
        late, early = self.t[-1] - self.t, np.maximum(self.start - self.t, 0.0)
        gone = np.exp(-less * np.log1p(early / c)) - np.exp(-less * np.log1p(late / c))
        inside = np.stack([(w[self.b] * self.inside).sum(axis=1) for w in weights])
        due = each[self.b] * gone
        value = float(np.log(rate).sum()) - mu * self.days - float(due @ inside[0])
        amount = amount / rate[self.target]
        return (value, rate, steady, amount * near[:, 0], amount, near, old, late, early, inside,
                due)  # fmt: skip

    def __call__(self, z: FloatArray) -> tuple[float, FloatArray]:
        mu, mix, (_, alpha, log_c, log_less), _, _ = self.split(z)
        value, rate, steady, share, amount, near, old, late, early, inside, due = self._parts(z)
        c, less = math.exp(log_c), math.exp(log_less)
        size = SHARES * np.exp(alpha * ABOVE)
        above = ABOVE - float(size @ ABOVE / size.sum())
        kind, expected = self.b[self.source], due * inside[0]
        base = steady / mu
        slopes = [mu * (float((base / rate).sum()) - self.days)]
        slopes += [mu * mix[m] * float(((self.maps[m] - base) / rate).sum())
                   for m in range(1, mix.size)]  # fmt: skip
        each = productivity(math.exp(z[mix.size]), alpha)[self.b]
        left, right = (np.exp(-less * np.log1p(s / c)) for s in (early, late))
        by_c = less * (left * early / (c + early) - right * late / (c + late))
        by_p = less * (right * np.log1p(late / c) - left * np.log1p(early / c))
        slopes += [
            float(share.sum() - expected.sum()),
            float(share @ above[kind] - expected @ above[self.b]),
            float(share @ ((1.0 + less) * self.age / (c + self.age) - 1.0)
                  - (each * by_c) @ inside[0]),
            float(share @ (1.0 - less * old) - (each * by_p) @ inside[0]),
        ]  # fmt: skip
        by_bin = np.bincount(kind, amount * near[:, 1], minlength=BINS)
        by_bin -= np.bincount(self.b, due * inside[1], minlength=BINS)
        slopes += (by_bin @ self.design).tolist()
        slopes.append(float(amount @ near[:, 2] - due @ inside[2]))
        return -float(value), -np.array(slopes)

    def bounds(self) -> list[tuple[float, float]]:
        zones = self.design.shape[1]
        plain = zones == 2
        sizes = [SIZE_BOUNDS, GROWTH_BOUNDS] if plain else [SIZE_BOUNDS] * zones
        logits = [(-8.0, 8.0)] * (self.maps.shape[0] - 1)
        return [(-15.0, 10.0), *logits, *TIME_BOUNDS, *sizes, TAIL_BOUNDS]

    def best(self, z: FloatArray, steps: int) -> FloatArray:
        low, high = np.array(self.bounds()).T
        found = minimize(self, np.clip(z, low, high), jac=True, method="L-BFGS-B",
                         bounds=self.bounds(),
                         options={"maxiter": steps, "ftol": FLAT})  # fmt: skip
        return np.asarray(found.x, np.float64)


@dataclass(frozen=True)
class Found:
    """A fitted law with its map, and what a relative adds to the map."""

    law: Law
    map: StillMap
    follows: FloatArray | None = None
    """Weights of the three maps that follow events (`recent`)."""
    cloud: tuple[float, float, float] | None = None
    """Stay, width and share of the cloud that jumps (`spot`)."""


@dataclass
class EtasStart:
    """Fitted ETAS and what its relatives start from."""

    loss: PairLoss
    z: FloatArray
    chances: FloatArray
    map: StillMap

    @property
    def found(self) -> Found:
        return Found(self.loss.law(self.z), replace(self.map, mix=self.loss.split(self.z)[1]))


def fit_etas_map(
    times: FloatArray, bins: IntArray, x: FloatArray, y: FloatArray, *,
    least: float = LEAST_SHARE, rounds: int = ROUNDS,
    start: tuple[float, ...] = (*TIME_START, *ZONE_START),
) -> EtasStart:  # fmt: skip
    """ETAS with round zones and a still map, by maximum likelihood."""
    loss = PairLoss(times, bins, x, y)
    share, n, alpha, c, less, size, growth, tail = start
    z = np.array([LOG(share * times.size / times[-1]), LOG(n), alpha, LOG(c), LOG(less),
                  LOG(size), growth, LOG(tail)])  # fmt: skip
    z = loss.best(z, 12)
    if least > 0.0:
        loss.prune(z, least)
    made = StillMap(x, y, np.ones(x.size), np.full(4, 0.25))
    for turn in range(rounds):
        made = replace(made, chances=loss.terms(z)[2])
        if turn == 0:
            z = np.concatenate((z[:1], np.full(len(SMOOTHING), -1.0), z[1:]))
        loss.maps = made.parts(x, y, own=True)
        z = loss.best(z, 200 if turn == rounds - 1 else 15)
    return EtasStart(loss, z, loss.terms(z)[2], made)


# ------------------------------------------------------------------------------- plain relatives
def simplex(at: FloatArray, steps: list[float]) -> FloatArray:
    return np.asarray(at + np.vstack((np.zeros(at.size), np.diag(steps))), np.float64)


class _Likely:
    """The pairs that fitted ETAS thinks are parent and child, for a quick search of a shape."""

    def __init__(self, loss: PairLoss, z: FloatArray) -> None:
        share = loss.terms(z)[3]
        kept = share > LIKELY
        self.share, self.dx, self.dy = share[kept], loss.dx[kept], loss.dy[kept]
        self.kind = loss.b[loss.source[kept]]
        self.tail = loss.split(z)[4]

    def misfit(self, sizes: FloatArray, shape: Shape) -> float:
        weights = zone_weights(np.clip(sizes, 0.05, 150.0), self.tail)
        spread = (shape.widen**2, shape.widen**2)
        zones = Zones(weights, shape.points, shape.chances, spread)
        return -float(self.share @ np.log(zones.density(self.dx, self.dy, self.kind) + 1e-300))


def _search_shape(start: EtasStart, make: Any, starts: list[list[float]], steps: list[float],
                  first_sizes: list[float]) -> tuple[PairLoss, FloatArray, Shape]:  # fmt: skip
    """Three times: a search of shape and zone size over likely pairs, then a fit of all else."""
    loss, z = copy.copy(start.loss), start.z.copy()
    options = {"maxiter": 200, "xatol": 1e-2, "fatol": 1e-2}
    found: FloatArray | None = None
    for _ in range(3):
        likely = _Likely(loss, z)

        def misfit(q: FloatArray, likely: _Likely = likely) -> float:
            sizes = np.exp(q[-2] + q[-1] * ABOVE)
            return likely.misfit(sizes, make(q[:-2], sizes))

        if found is None:
            tries = [np.array([*s, z[-3] - less, z[-2]]) for s in starts for less in first_sizes]
            found = min(tries, key=misfit)
        first = simplex(found, [*steps, 0.3, 0.2])
        held = minimize(
            misfit, found, method="Nelder-Mead", options={**options, "initial_simplex": first}
        )
        found = np.asarray(held.x, np.float64)
        shape: Shape = make(found[:-2], np.exp(found[-2] + found[-1] * ABOVE))
        loss.reshape(shape)
        z[-3:-1] = found[-2:]
        z = loss.best(z, 60)
    return loss, z, shape


def line_shape(q: FloatArray, sizes: FloatArray) -> Shape:
    """Seven points along a direction ``q[0]``, ``exp(q[1])`` zone sizes apart."""
    points = line_points(SEVEN, math.exp(min(q[1], 3.0)), float(q[0]), sizes)
    return Shape(points, np.full(7, 1.0 / 7.0))


def error_shape(q: FloatArray, sizes: FloatArray) -> Shape:
    """A normal error, the same for every event: ``exp(q[1])`` km along ``q[0]``, and a round one
    of ``q[2]`` km."""
    del sizes
    points = line_points(0.8 * SEVEN, math.exp(min(q[1], 4.0)), float(q[0]), np.ones(BINS))
    chances = np.exp(-0.5 * (0.8 * SEVEN) ** 2)
    return Shape(points, chances / chances.sum(), abs(float(q[2])))


def fit_line(start: EtasStart) -> Found:
    turns = [math.pi * k / 12.0 for k in range(12)]
    starts = [[a, s] for a in turns for s in (-0.3, 0.5)]
    loss, z, _ = _search_shape(start, line_shape, starts, [0.15, 0.4], [0.2, 0.7])
    return Found(loss.law(z), replace(start.map, mix=loss.split(z)[1]))


def fit_error(start: EtasStart) -> Found:
    turns = [math.pi * k / 12.0 for k in range(12)]
    starts = [[a, s, 0.5] for a in turns for s in (0.0, 1.5)]
    loss, z, _ = _search_shape(start, error_shape, starts, [0.15, 0.4, 0.7], [0.2, 0.7])
    return Found(loss.law(z), replace(start.map, mix=loss.split(z)[1]))


def fit_classes(start: EtasStart) -> Found:
    loss = copy.copy(start.loss)
    loss.design = CLASS_DESIGN
    middle = np.array([0.2, 0.7, 1.2, 1.7, 2.3])
    sizes = start.z[-3] + start.z[-2] * middle
    z = loss.best(np.concatenate((start.z[:-3], sizes, start.z[-1:])), 80)
    return Found(loss.law(z), replace(start.map, mix=loss.split(z)[1]))


def followed(t: FloatArray, x: FloatArray, y: FloatArray) -> FloatArray:
    """What the three maps that follow events need: ``[map, 0 or 1, event, past event]``, the fading
    of a past event up to the event before, and the same times its density at the event."""
    near = normal(x[:, None] - x, y[:, None] - y, FADING_WIDTH**2, FADING_WIDTH**2)
    near /= mass_inside(x, y, FADING_WIDTH)
    now = np.append(0.0, t[:-1])
    out = []
    for days in FADING:
        fade = np.tril(np.exp(-np.maximum(now[:, None] - t, 0.0) / days), -1)
        out.append(np.stack((fade, fade * near)))
    return np.stack(out)


def fit_recent(start: EtasStart) -> tuple[Found, FloatArray]:
    """Also the chance of each training event being background, which the maps go on from.

    From two starts, and the one that fits the training events better: from fitted ETAS alone it
    stayed there in many small catalogues of *moving*.
    """
    t, k, follow = start.loss.t, len(SMOOTHING) + 1, len(FADING)
    held = start.loss.maps
    past = followed(t, start.loss.x, start.loss.y)
    bare = np.concatenate((
        [LOG(0.5 * t.size / t[-1])], np.full(k - 1, -1.0), np.ones(follow),
        [LOG(0.5), 1.0, LOG(0.03), LOG(0.1)], start.z[k + 4:],
    ))  # fmt: skip
    near_etas = np.concatenate((start.z[:k], np.zeros(follow), start.z[k:]))
    best: tuple[float, Found, FloatArray] | None = None
    for first, share in ((near_etas, start.chances), (bare, np.full(t.size, 0.5))):
        loss, z, chances = copy.copy(start.loss), first, share
        for _ in range(8):  # with 3 it was still climbing
            weight, near = np.moveaxis(past @ chances, 1, 0)
            loss.maps = np.vstack((held, (near + 1.0 / SIDE**2) / (weight + 1.0)))
            z = loss.best(z, 40)
            value, _, chances, _ = loss.terms(z)
        if best is None or value > best[0]:
            mix = loss.split(z)[1]
            found = Found(loss.law(z), replace(start.map, mix=mix[:k]), follows=mix[k:])
            best = value, found, chances
    assert best is not None
    return best[1], best[2]


def follow_training(  # noqa: PLR0917 - a cloud, and the columns of a catalogue
    cloud: tuple[float, float, float], background: float, t: FloatArray, x: FloatArray,
    y: FloatArray, triggered: FloatArray,
) -> tuple[FloatArray, Follower]:  # fmt: skip
    """The map's density at each event, and the follower after the last of them."""
    follower, gap = Follower(*cloud), np.diff(t, prepend=0.0)
    seen = [
        follower.saw(float(g), float(a), float(b), background, float(r))
        for g, a, b, r in zip(gap, x, y, triggered, strict=True)
    ]
    return np.array(seen), follower


def fit_spot(start: EtasStart) -> Found:
    loss = copy.copy(start.loss)
    k = len(SMOOTHING) + 1
    z = start.z
    q = np.array([LOG(150.0), LOG(4.0), 0.0])

    def cloud(q: FloatArray) -> tuple[float, float, float]:
        return (
            math.exp(min(max(q[0], 0.0), 9.0)),
            math.exp(min(max(q[1], -0.7), 3.0)),
            1.0 / (1.0 + math.exp(-min(max(q[2], -6.0), 6.0))),
        )

    for turn in range(3):
        _, rate, chance, _ = loss.terms(z)
        triggered, mu = rate * (1.0 - chance), math.exp(z[0])

        def misfit(q: FloatArray, triggered: FloatArray = triggered, mu: float = mu) -> float:
            seen, _ = follow_training(cloud(q), mu, loss.t, loss.x, loss.y, triggered)
            return -float(np.log(triggered + mu * seen).sum())

        held = minimize(misfit, q, method="Nelder-Mead", options={
            "maxiter": 25 if turn < 2 else 15, "initial_simplex": simplex(q, [0.7, 0.5, 1.0]),
        })  # fmt: skip
        q = np.asarray(held.x, np.float64)
        loss.maps = follow_training(cloud(q), mu, loss.t, loss.x, loss.y, triggered)[0][None]
        z = loss.best(np.concatenate((z[:1], z[k:])) if turn == 0 else z, 40)
    return Found(loss.law(z), start.map, cloud=cloud(q))


# ---------------------------------------------------------------------- a fitted law as an entrant
class Fitted:
    """A fitted law with its map, as a model. ``fit`` finds it; ``quick`` is the fast route."""

    def __init__(self, found: Found | None = None) -> None:
        self.found = found
        self.chances = np.zeros(0)
        self._begin()

    def _begin(self) -> None:
        self._seen = 0
        self._cells = np.zeros((0, ACROSS * ACROSS))
        self._last: tuple[FloatArray, FloatArray] | None = None
        self._follower: Follower | None = None

    def find(self, start: EtasStart) -> None:
        """What a relative adds. Here nothing."""
        self.found = start.found

    def begin(self, start: EtasStart) -> Fitted:
        """Fits from an ETAS that is already fitted to the same events."""
        self.chances = start.chances
        self.find(start)
        self._begin()
        return self

    def fit(self, times: FloatArray, magnitudes: FloatArray, x: FloatArray, y: FloatArray) -> None:
        self.begin(fit_etas_map(times, bins_of(magnitudes), x, y))

    # ------------------------------------------------------------------- the interface, all of it
    def _learn(self, t: FloatArray, b: IntArray, x: FloatArray, y: FloatArray) -> None:
        """What the maps that follow events take from the events since the last answer."""
        found = self._ready()
        if found.cloud is not None:
            if self._follower is None or self._seen > t.size:
                rate, _ = point_rates(found.law, t, b, x, y, range(t.size))
                mu = found.law.background
                self._follower = follow_training(found.cloud, mu, t, x, y, rate)[1]
            else:
                for i in range(self._seen, t.size):
                    rate, _ = point_rates(found.law, t, b, x, y, range(i, i + 1))
                    self._follower.saw(t[i] - t[i - 1], x[i], y[i], found.law.background, rate[0])
        elif found.follows is not None and self._last is not None:
            steady, whole = self._last
            _, slot, column, row = slots_and_cells(t, x, y, t.size - 1)
            at = (int(slot[0]), int(column[0]), int(row[0]))
            self.chances = np.append(self.chances, steady[at[1:]] / whole[at])

    def _ready(self) -> Found:
        if self.found is None:
            msg = "fit() first"
            raise RuntimeError(msg)
        return self.found

    def rates(  # noqa: PLR0917 - the interface
        self, times: FloatArray, magnitudes: FloatArray, x: FloatArray, y: FloatArray,
        edges: FloatArray, lines: FloatArray,
    ) -> FloatArray:  # fmt: skip
        del edges, lines  # always EDGES and LINES
        found, b = self._ready(), bins_of(magnitudes)
        law = found.law
        new = range(self._cells.shape[0], times.size)
        if new:
            cells = law.zones.cells(x[new], y[new], b[new]) * law.each[b[new], None, None]
            self._cells = np.vstack((self._cells, cells.reshape(len(new), -1)))
        self._learn(times, b, x, y)
        self._seen = times.size
        mean = slot_means(times[-1] - times, law.delay, law.power, WIDTHS.size)
        triggered = (mean.T @ self._cells).reshape(WIDTHS.size, ACROSS, ACROSS)
        if found.cloud is not None and self._follower is not None:
            middle = np.cumsum(WIDTHS) - 0.5 * WIDTHS
            steady = np.stack([self._follower.cells(float(u)) for u in middle])
            return np.asarray(triggered + law.background * steady)
        map_now = found.map.cells()
        if found.follows is not None:
            map_now = map_now + np.einsum(
                "h,hij->ij", found.follows, self._following_cells(times, x, y)
            )
        answer = triggered + law.background * map_now
        self._last = (law.background * map_now, answer)
        return np.asarray(answer, np.float64)

    def _following_cells(self, t: FloatArray, x: FloatArray, y: FloatArray) -> FloatArray:
        across, up = (in_lines(a, np.array([FADING_WIDTH]))[:, 0] for a in (x, y))
        each = self.chances / (across.sum(axis=1) * up.sum(axis=1))
        out = []
        for days in FADING:
            fade = np.exp(-(t[-1] - t) / days)
            made = across.T @ ((each * fade)[:, None] * up) + EVEN
            out.append(made / (float(self.chances @ fade) + 1.0))
        return np.stack(out)

    # ------------------------------------------------------------------------------ the fast route
    def quick(self, catalogue: MapCatalogue) -> FloatArray:
        """The scores of :func:`practice_map_worlds.score_map`, without the whole array."""
        found, n = self._ready(), catalogue.training
        law, t, x, y = found.law, catalogue.times, catalogue.x, catalogue.y
        if found.cloud is None and found.follows is None:
            return score_law(law, catalogue, still(catalogue, found.map.cells()))[0]
        bare, whole, near = score_law(law, catalogue, None)
        _, slot, column, row = slots_and_cells(t, x, y, n)
        share, mu = np.empty(slot.size), law.background
        if found.cloud is not None:
            rate, _ = point_rates(law, t, catalogue.bins, x, y, range(t.size))
            follower = follow_training(found.cloud, mu, t[:n], x[:n], y[:n], rate[:n])[1]
            middle = np.cumsum(WIDTHS) - 0.5 * WIDTHS
            for i in range(slot.size):
                share[i] = follower.in_cell(float(middle[slot[i]]), int(column[i]), int(row[i]))
                follower.saw(t[n + i] - t[n + i - 1], x[n + i], y[n + i], mu, rate[n + i])
        elif found.follows is not None:
            held = still(catalogue, found.map.cells())
            across, up = (in_lines(a, np.array([FADING_WIDTH]))[:, 0] for a in (x, y))
            mass = across.sum(axis=1) * up.sum(axis=1)
            chances = np.append(self.chances[:n], np.zeros(slot.size))
            for i in range(slot.size):
                past = n + i
                there = across[:past, column[i]] * up[:past, row[i]] / mass[:past]
                share[i] = held[i]
                for weight, days in zip(found.follows, FADING, strict=True):
                    left = chances[:past] * np.exp(-(t[past - 1] - t[:past]) / days)
                    share[i] += weight * (left @ there + 1.0 / ACROSS**2) / (left.sum() + 1.0)
                chances[past] = mu * share[i] / (mu * share[i] + near[i])
        return np.column_stack((bare[:, 0], np.log((mu * share + near) / whole)))


class EtasMap(Fitted):
    """The baseline: ETAS with round zones and a still map, fitted to the training events."""


class Line(Fitted):
    """Fitted ETAS, and aftershocks along a direction it learns."""

    def find(self, start: EtasStart) -> None:
        self.found = fit_line(start)


class Classes(Fitted):
    """Fitted ETAS with a zone size for each half unit of magnitude."""

    def find(self, start: EtasStart) -> None:
        self.found = fit_classes(start)


class Recent(Fitted):
    """Fitted ETAS with three more maps that follow events as they fade."""

    def find(self, start: EtasStart) -> None:
        self.found, self.chances = fit_recent(start)


class Spot(Fitted):
    """Fitted ETAS whose background is even but for one cloud that stays a while and jumps."""

    def find(self, start: EtasStart) -> None:
        self.found = fit_spot(start)


class Error(Fitted):
    """Fitted ETAS, and a location error that is the same for every event."""

    def find(self, start: EtasStart) -> None:
        self.found = fit_error(start)


PLAIN: dict[str, type[Fitted]] = {
    "line": Line, "classes": Classes, "recent": Recent, "spot": Spot, "error": Error,
}  # fmt: skip
RIVAL = {"stretched": "line", "steps": "classes", "moving": "spot",
         "blurred": "error"}  # fmt: skip
"""The plain relative shown beside a model in each world."""


BEST_FILE = Path(__file__).with_name("practice_map_best.json")


@lru_cache(maxsize=1)
def best_map() -> dict[str, dict[str, dict[str, list[float]]]]:
    """``etas-best`` and ``etas-told``: for each world and size the one set of ETAS numbers with the
    highest score on the test stretches of 40 other catalogues (``practice_map_run best``).

    Background a day, branching ratio, alpha, c in days, p, zone size in km, growth, tail."""
    held: dict[str, dict[str, dict[str, list[float]]]] = json.loads(
        BEST_FILE.read_text(encoding="utf-8")
    )["numbers"]
    return held


class Numbers:
    """A set of ETAS numbers from elsewhere, with the map that ETAS fits to this catalogue."""

    def __init__(self, z: tuple[float, ...]) -> None:
        mu, n, alpha, c, p, size, growth, tail = z
        zones = Zones(zone_weights(size * np.exp(growth * ABOVE), tail))
        self.law = Law(mu, productivity(n, alpha), c, p, zones)

    def quick(self, catalogue: MapCatalogue, cells: FloatArray) -> FloatArray:
        return score_law(self.law, catalogue, still(catalogue, cells))[0]


def best_etas_map(world: str, training: int, label: str = "etas-best") -> Numbers:
    """The numbers of ``practice_map_best.json`` for the nearest size."""
    near = min(SIZES, key=lambda n: abs(math.log(n / training)))
    return Numbers(tuple(best_map()[label][world][str(near)]))


# ---------------------------------------------------------------------------------- the network
def power_cells(
    low: tuple[FloatArray, FloatArray], high: tuple[FloatArray, FloatArray], scale: FloatArray
) -> FloatArray:
    """Integral of ``(1 + r²/d²)^-1.5 / (2 pi d²)`` over rectangles, by scale in the last axis."""

    def corner(x: FloatArray, y: FloatArray) -> FloatArray:
        a, b = x[..., None], y[..., None]
        return np.asarray(np.arctan(a * b / (scale * np.sqrt(scale**2 + a * a + b * b))))

    whole = corner(high[0], high[1]) - corner(low[0], high[1])
    whole += corner(low[0], low[1]) - corner(high[0], low[1])
    return np.asarray(whole / (2.0 * math.pi))


@dataclass(frozen=True)
class NetworkLaw:
    """``amount[bin, time scale, zone scale]`` direct aftershocks, and the background."""

    background: float
    amount: FloatArray
    delays: FloatArray
    scales: FloatArray
    power: float
    cells: FloatArray
    """The map's share in each cell. Its own map sums to less than 1."""


class MapNetworkSums:
    """The training likelihood of ``NeuralKernelHawkes`` with its map, by a faster route.

    Without depths its weights depend on the magnitude bin alone, so each event needs one sum over
    the past for each bin, time scale and zone scale. They are made once. ``edge``: count only what
    falls inside the square, which the class itself does not.
    """

    def __init__(  # noqa: PLR0917 - a net, a catalogue, its map
        self, net: NeuralKernelHawkes, times: FloatArray, magnitudes: FloatArray, x: FloatArray,
        y: FloatArray, density: FloatArray | None = None, *, edge: bool = True,
    ) -> None:  # fmt: skip
        torch.set_num_threads(1)
        b, n, self.end = bins_of(magnitudes), times.size, float(times[-1])
        net.set_mc(SMALLEST)
        net.set_delta_m(STEP)
        net.set_background(x, y)
        delays, scales = net.time_scales.numpy(), net.space_scales.numpy()
        less, sd = net.config.omori_p - 1.0, net.config.background_sigma_km
        target, source = np.tril_indices(n, -1)
        age = times[target] - times[source]
        far = (x[target] - x[source]) ** 2 + (y[target] - y[source]) ** 2
        into = target * BINS + b[source]
        table = np.empty((n, BINS, delays.size, scales.size))
        near = [(1.0 + far / d**2) ** -1.5 / (2.0 * math.pi * d**2) for d in scales.tolist()]
        for a, c in enumerate(delays.tolist()):
            fade = less / c * (1.0 + age / c) ** -(1.0 + less)
            for s, there in enumerate(near):
                table[:, :, a, s] = np.bincount(into, fade * there, minlength=n * BINS).reshape(
                    n, BINS
                )
        gone = 1.0 - (1.0 + (self.end - times)[:, None] / delays) ** -less
        inside = power_cells((-x, -y), (SIDE - x, SIDE - y), scales)
        if not edge:
            inside = np.ones_like(inside)
        whole = np.zeros((BINS, delays.size, scales.size))
        np.add.at(whole, b, gone[:, :, None] * inside[:, None, :])
        self.steady = 1.0
        if density is None:
            density = normal(x[:, None] - x, y[:, None] - y, sd * sd, sd * sd).mean(axis=1)
            self.steady = float(mass_inside(x, y, sd).mean()) if edge else 1.0
        self.seen = np.unique(b)
        self.table = torch.tensor(table[:, self.seen].reshape(n, -1))
        self.whole = torch.tensor(whole[self.seen].reshape(-1))
        self.map = torch.tensor(density)
        scaler = Standardiser.fit(np.column_stack((ABOVE[b], np.zeros(n))), FEATURE_NAMES)
        grid = scaler.transform(np.column_stack((ABOVE, np.zeros(BINS))))
        clip = net.config.feature_clip
        self.features = torch.tensor(np.clip(grid, -clip, clip))
        self.sizes = torch.tensor(SMALLEST + ABOVE)
        self.counts = torch.tensor(np.bincount(b, minlength=BINS).astype(np.float64))

    def amount(self, net: NeuralKernelHawkes) -> torch.Tensor:
        in_time, in_space = net.kernel_weights(self.features)
        each = net.productivity(self.sizes)[:, None, None]
        return each * in_time[:, :, None] * in_space[:, None, :]

    def log_likelihood(self, net: NeuralKernelHawkes) -> torch.Tensor:
        amount, mu = self.amount(net)[self.seen].reshape(-1), torch.exp(net.log_mu)
        rate = torch.clamp(mu * self.map + self.table @ amount, min=1e-300)
        mark = self.counts @ gr_log_density(self.sizes, SMALLEST - STEP / 2.0, net.log_beta)
        due = mu * self.end * self.steady + self.whole @ amount
        return torch.log(rate).sum() - due + mark


class MapNetwork:
    """The repository's neural point process, map included (``docs/CHALLENGER_NTPP.md``).

    Its class, starting values, optimiser and stopping rule. Its zones and its map lose what falls
    outside the square, the depth is constant, and a fit that did not converge is used all the same.
    ``own_map``: its own background, all training events smoothed with 10 km. Otherwise the map of
    fitted ETAS.
    """

    def __init__(self, config: NTPPConfig | None = None, *, own_map: bool = True) -> None:
        self.config, self.own_map = config or CHOSEN_MAP, own_map
        self.law: NetworkLaw | None = None
        self.epochs, self.converged = 0, False
        self._cells = np.zeros((0, 0, 0))

    def fit(self, times: FloatArray, magnitudes: FloatArray, x: FloatArray, y: FloatArray) -> None:
        start = None if self.own_map else fit_etas_map(times, bins_of(magnitudes), x, y)
        self.begin(times, magnitudes, x, y, start)

    def begin(
        self, times: FloatArray, magnitudes: FloatArray, x: FloatArray, y: FloatArray,
        start: EtasStart | None,
    ) -> MapNetwork:  # fmt: skip
        net = NeuralKernelHawkes(self.config)
        density, sd = None, self.config.background_sigma_km
        if start is None:
            across, up = (in_lines(a, np.array([sd]))[:, 0] for a in (x, y))
            cells = across.T @ up / x.size
        else:
            density = start.loss.split(start.z)[1] @ start.loss.maps
            cells = start.found.map.cells()
        sums = MapNetworkSums(net, times, magnitudes, x, y, density)
        adam = torch.optim.Adam(
            net.parameters(), lr=self.config.learning_rate, weight_decay=self.config.weight_decay
        )
        best, state, idle, self.converged = math.inf, copy.deepcopy(net.state_dict()), 0, False
        for epoch in range(self.config.epochs):
            self.epochs = epoch + 1
            adam.zero_grad()
            loss = -sums.log_likelihood(net)
            loss.backward()  # type: ignore[no-untyped-call]
            torch.nn.utils.clip_grad_norm_(net.parameters(), max_norm=LARGEST_STEP)
            adam.step()
            value = float(loss.item())
            if not math.isfinite(value):
                break
            if value < best - CONVERGED:
                best, idle, state = value, 0, copy.deepcopy(net.state_dict())
            else:
                best, idle = min(best, value), idle + 1
            if idle >= PATIENCE:
                self.converged = True
                break
        net.load_state_dict(state)
        with torch.no_grad():
            self.law = NetworkLaw(
                float(torch.exp(net.log_mu)), sums.amount(net).numpy(), net.time_scales.numpy(),
                net.space_scales.numpy(), self.config.omori_p, cells,
            )  # fmt: skip
        self._cells = np.zeros((0, 0, 0))
        return self

    def _ready(self) -> NetworkLaw:
        if self.law is None:
            msg = "fit() first"
            raise RuntimeError(msg)
        return self.law

    def rates(  # noqa: PLR0917 - the interface
        self, times: FloatArray, magnitudes: FloatArray, x: FloatArray, y: FloatArray,
        edges: FloatArray, lines: FloatArray,
    ) -> FloatArray:  # fmt: skip
        del edges, lines  # always EDGES and LINES
        law, b = self._ready(), bins_of(magnitudes)
        if self._cells.shape[0] == 0:
            self._cells = np.zeros((0, law.delays.size, ACROSS * ACROSS))
        new = range(self._cells.shape[0], times.size)
        for i in new:
            low = np.meshgrid(LINES[:-1] - x[i], LINES[:-1] - y[i], indexing="ij")
            high = np.meshgrid(LINES[1:] - x[i], LINES[1:] - y[i], indexing="ij")
            shares = power_cells((low[0], low[1]), (high[0], high[1]), law.scales)
            made = law.amount[b[i]] @ shares.reshape(-1, law.scales.size).T
            self._cells = np.concatenate((self._cells, made[None]))
        out = np.zeros((WIDTHS.size, ACROSS * ACROSS))
        for a, c in enumerate(law.delays.tolist()):
            mean = slot_means(times[-1] - times, c, law.power, WIDTHS.size)
            out += mean.T @ self._cells[:, a]
        return np.asarray(
            out.reshape(WIDTHS.size, ACROSS, ACROSS) + law.background * law.cells, np.float64
        )

    def quick(self, catalogue: MapCatalogue) -> FloatArray:
        """The scores of :func:`practice_map_worlds.score_map`, without the whole array."""
        law, n = self._ready(), catalogue.training
        t, b, x, y = catalogue.times, catalogue.bins, catalogue.x, catalogue.y
        spent, slot, column, row = slots_and_cells(t, x, y, n)
        inside = np.einsum(
            "nas,ns->na", law.amount[b], power_cells((-x, -y), (SIDE - x, SIDE - y), law.scales)
        )
        total, share = float(law.cells.sum()), still(catalogue, law.cells)
        out = np.empty((slot.size, 2))
        for i in range(slot.size):
            past, s = n + i, int(slot[i])
            # Left over now and at the two ends of the slot: whole slots before it add up.
            ends = np.array([0.0, EDGES[s], EDGES[s + 1]])
            left = (1.0 + (t[past - 1] - t[:past, None, None] + ends) / law.delays[:, None]) ** (
                1.0 - law.power
            )
            mean = (left[..., 1] - left[..., 2]) / WIDTHS[s]
            rate = law.background * total + float((inside[:past] * mean).sum())
            due = float((inside[:past] * (left[..., 0] - left[..., 1])).sum())
            due += law.background * total * EDGES[s] + rate * spent[i, s]
            low = (LINES[column[i]] - x[:past], LINES[row[i]] - y[:past])
            high = (LINES[column[i] + 1] - x[:past], LINES[row[i] + 1] - y[:past])
            shares = power_cells(low, high, law.scales)
            there = np.einsum("nas,ns->na", law.amount[b[:past]], shares)
            near = law.background * share[i] + float((there * mean).sum())
            out[i] = math.log(rate) - due, math.log(near / rate)
        return out


CHOSEN_MAP = NTPPConfig(hidden=16, weight_decay=1e-3)
"""Chosen on tuning catalogues alone (``practice_map_run tune``)."""


__all__ = [
    "CHOSEN_MAP",
    "PLAIN",
    "RIVAL",
    "EtasMap",
    "Fitted",
    "Found",
    "MapNetwork",
    "Numbers",
    "best_etas_map",
    "fit_etas_map",
]

"""ETAS whose aftershock zones lean on the map of past earthquakes, and its plain rivals. SYNTHETIC.

``experiments/_old-map-aftershocks/plan.md`` sections 4 and 5 declare them (ADR-0121, proposed)::

    rate(t, x) = mu b_t(x) + sum_i kappa(m_i) omega(t - t_i) f(r_i; m_i) [1 - L + L b_i(x) / B_i(r)]

``b_s`` is the map of events before ``s``, ``b_i`` that of events before event ``i``, and ``B_i(r)``
its mean along the circle of radius ``r`` around ``i``, inside the square. ``L = 0`` is round ETAS.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace

import numpy as np
import numpy.typing as npt
from scipy.optimize import minimize

from rupture.pipelines.old_map_worlds import (
    AREA,
    CLOUDS,
    EVEN_SHARE,
    SIDE,
    TURNS,
    Catalogue,
    Faults,
    inside,
    share_inside,
    zone_weights,
)
from rupture.pipelines.practice_worlds import ABOVE, BINS, SHARES, SMALLEST, STEP, productivity

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]
Mask = npt.NDArray[np.bool_]

# Declared in the plan. Do not edit after the judged run.
WIDTHS = (1.0, 2.0, 4.0, 8.0, 16.0)
ONE_WIDTH = (10.0,)
GRID, ACROSS = 0.5, 201
NODES: FloatArray = np.asarray(np.arange(ACROSS) * GRID, np.float64)
RADII: FloatArray = np.exp(np.linspace(math.log(0.25), math.log(142.0), 128))
LOG_RADII: FloatArray = np.log(RADII)
_STEP_RADII = float(LOG_RADII[1] - LOG_RADII[0])
RING_WAYS: FloatArray = 2.0 * math.pi * (np.arange(256) + 0.5) / 256
RING: FloatArray = np.stack(
    (np.outer(RADII, np.cos(RING_WAYS)), np.outer(RADII, np.sin(RING_WAYS)))
)
SPREAD = (-2.0, -1.0, 0.0, 1.0, 2.0)
SPACINGS, NEAR = (0.5, 1.0, 2.0, 3.0), (3.0, 10.0)
WAYS = 48
LEAST_SHARE = 1e-5
"""Pairs of events that give less than this share of a rate after the first fit are dropped."""
BURN = 50
ROUNDS = 3
MODELS = ("round", "map", "stretch", "oldmap")


@dataclass(frozen=True)
class Past:
    """What a model may see: recorded events. ``kept``: False for a place left out of the map."""

    t: FloatArray
    k: IntArray
    x: FloatArray
    y: FloatArray
    kept: Mask

    @classmethod
    def of(cls, c: Catalogue, kept: Mask | None = None) -> Past:
        whole = np.ones(c.times.size, np.bool_) if kept is None else kept
        return cls(c.times, c.bins, c.x, c.y, whole)

    def first(self, n: int) -> Past:
        return Past(self.t[:n], self.k[:n], self.x[:n], self.y[:n], self.kept[:n])


@dataclass(frozen=True)
class Numbers:
    """The numbers of a law. ``mix``: the even part's weight, then one for each width."""

    mu: float
    mix: FloatArray
    branching: float
    alpha: float
    c: float
    p: float
    d: float
    growth: float
    tail: float
    extra: float = 0.0
    """``L`` of ``oldmap``, or the stretched share of ``stretch``."""
    spacing: float = 1.0
    near: float = 10.0

    @property
    def each(self) -> FloatArray:
        return productivity(self.branching, self.alpha)

    @property
    def sizes(self) -> FloatArray:
        return np.asarray(self.d * np.exp(self.growth * ABOVE))

    @property
    def clouds(self) -> FloatArray:
        return zone_weights(self.sizes, self.tail)

    def to_come(self, age: FloatArray) -> FloatArray:
        """Share of the aftershocks still to come at an age."""
        return np.asarray((1.0 + age / self.c) ** (1.0 - self.p))

    def rate(self, age: FloatArray) -> FloatArray:
        return np.asarray((self.p - 1.0) / self.c * (1.0 + age / self.c) ** -self.p)


# ----------------------------------------------------------------------------------- the map
class Between:
    """Straight lines between the nodes of the grid, at fixed places."""

    def __init__(self, x: FloatArray, y: FloatArray) -> None:
        u, v = np.clip(x / GRID, 0.0, ACROSS - 1.0), np.clip(y / GRID, 0.0, ACROSS - 1.0)
        i, j = (np.minimum(a.astype(np.int64), ACROSS - 2) for a in (u, v))
        u, v = u - i, v - j
        corner = i * ACROSS + j
        self.at = np.stack((corner, corner + ACROSS, corner + 1, corner + ACROSS + 1))
        self.weight = np.stack(((1 - u) * (1 - v), u * (1 - v), (1 - u) * v, u * v))

    def __call__(self, grid: FloatArray, some: slice | int = slice(None)) -> FloatArray:
        return np.asarray((grid.ravel()[self.at[:, some]] * self.weight[:, some]).sum(axis=0))


class PastMap:
    """Past events smoothed with each width, grown one event at a time."""

    def __init__(self, widths: tuple[float, ...]) -> None:
        self.widths = np.array(widths)
        self.grids = np.zeros((self.widths.size, ACROSS, ACROSS))
        self.amount = 0.0

    def add(self, x: float, y: float, weight: float) -> None:
        if weight <= 0.0:
            return
        h = self.widths[:, None]
        across, up = (np.exp(-0.5 * ((NODES - a) / h) ** 2) for a in (x, y))
        size = weight / (2.0 * math.pi * self.widths**2 * share_inside(x, y, self.widths))
        self.grids += (size[:, None] * across)[:, :, None] * up[:, None, :]
        self.amount += weight

    def parts(self, between: Between, some: slice | int = slice(None)) -> FloatArray:
        """The even part and each ``K``, as densities a km² at some places."""
        smooth = [(1.0 / AREA + between(g, some)) / (1.0 + self.amount) for g in self.grids]
        return np.stack([np.full_like(smooth[0], 1.0 / AREA), *smooth])

    def grid(self, mix: FloatArray) -> FloatArray:
        """The map at the nodes, for the weights ``mix``."""
        smooth = np.tensordot(mix[1:], self.grids, axes=1)
        even = mix[0] / AREA + mix[1:].sum() / AREA / (1.0 + self.amount)
        return np.asarray(even + smooth / (1.0 + self.amount))


def circle_means(grid: FloatArray, x: float, y: float) -> FloatArray:
    """Mean of a map along circles of the radii ``RADII``, over the part inside the square."""
    px, py = x + RING[0], y + RING[1]
    within = inside(px, py)
    values = np.zeros(px.shape)
    values[within] = Between(px[within], py[within])(grid)
    count = within.sum(axis=1)
    mean = values.sum(axis=1) / np.maximum(count, 1)
    return np.asarray(np.where(count > 0, mean, 1.0 / AREA))


def bracket(here: FloatArray, means: FloatArray, r: FloatArray) -> FloatArray:
    """``b(x) / B(r)``; 1 within 0.25 km."""
    far = r >= RADII[0]
    mean = np.interp(np.log(np.maximum(r, RADII[0])), LOG_RADII, means)
    return np.asarray(np.where(far, here / mean, 1.0))


# ----------------------------------------------------------------------- the rate of aftershocks
def clouds_at(square: FloatArray) -> FloatArray:
    """Density a km² of each of the ten round clouds at squared distances, ``(..., 10)``."""
    out = np.empty((*square.shape, CLOUDS.size))
    wide = np.exp(-0.5 * square / CLOUDS[-1] ** 2)
    for j in range(CLOUDS.size - 1, -1, -1):  # each cloud is half as wide as the next
        out[..., j] = wide / (2.0 * math.pi * CLOUDS[j] ** 2)
        wide = wide * wide
        wide = wide * wide
    return out


def triggered(past: Past, law: Numbers, events: range) -> FloatArray:
    """The rate a km² of round aftershock zones at some events, just before each came."""
    each, clouds, out = law.each, law.clouds, np.zeros(len(events))
    for q, j in enumerate(events):
        if j:
            square = (past.x[j] - past.x[:j]) ** 2 + (past.y[j] - past.y[:j]) ** 2
            zone = np.einsum("ic,ic->i", clouds_at(square), clouds[past.k[:j]])
            out[q] = float((each[past.k[:j]] * law.rate(past.t[j] - past.t[:j])) @ zone)
    return out


def walk(past: Past, base: Numbers, trig: FloatArray) -> Iterator[tuple[int, PastMap, FloatArray]]:
    """Before each event: its number, the map so far, and the map's parts where it will fall.

    The chance of background of each event, which is its weight in the map, is judged by ``base``
    from what came before it.
    """
    grown, at = PastMap(WIDTHS), Between(past.x, past.y)
    for j in range(past.t.size):
        parts = grown.parts(at, j)
        yield j, grown, parts
        if past.kept[j]:
            steady = base.mu * float(base.mix @ parts)
            grown.add(float(past.x[j]), float(past.y[j]), steady / (steady + trig[j]))


@dataclass(frozen=True)
class Maps:
    """What every model shares of the past map, at one catalogue."""

    parts: FloatArray
    """``(6, events)``: the even part and the five ``K`` at each event, from events before it."""
    wide: FloatArray
    """``(2, events)``: the even part and the one width of ``round``."""
    chances: FloatArray
    ratio: FloatArray
    """``(events, events)``: row ``i``, column ``j``: ``b_i(x_j) / B_i(r_ij)``, for j after i."""


def make_maps(past: Past, base: Numbers, *, ratio: bool = True) -> Maps:
    n = past.t.size
    trig = triggered(past, base, range(n))
    at, one = Between(past.x, past.y), PastMap(ONE_WIDTH)
    parts, wide = np.empty((len(WIDTHS) + 1, n)), np.empty((2, n))
    chances, ratios = np.empty(n), np.ones((n, n)) if ratio else np.ones((0, 0))
    for j, grown, here in walk(past, base, trig):
        parts[:, j], wide[:, j] = here, one.parts(at, j)
        steady = base.mu * float(base.mix @ here)
        chances[j] = steady / (steady + trig[j])
        if past.kept[j]:
            one.add(float(past.x[j]), float(past.y[j]), chances[j])
        if ratio and j + 1 < n:
            grid, later = grown.grid(base.mix), slice(j + 1, n)
            r = np.hypot(past.x[later] - past.x[j], past.y[later] - past.y[j])
            means = circle_means(grid, float(past.x[j]), float(past.y[j]))
            ratios[j, later] = bracket(at(grid, later), means, r)
    return Maps(parts, wide, chances, ratios)


# ------------------------------------------------------------------------------ stretched zones
class Stretched:
    """Direction and clearness of what was recorded around each event, before each later one."""

    def __init__(self, past: Past, near: float) -> None:
        dx, dy = past.x - past.x[:, None], past.y - past.y[:, None]
        weight = np.exp(-0.5 * (dx * dx + dy * dy) / near**2)

        def before(a: FloatArray) -> FloatArray:
            whole = np.cumsum(a, axis=1)
            return np.asarray(whole - a)

        xx, yy, xy = (before(weight * a) for a in (dx * dx, dy * dy, dx * dy))
        gap = np.hypot(xx - yy, 2.0 * xy)
        self.way = np.mod(0.5 * np.arctan2(2.0 * xy, xx - yy), math.pi)
        self.clear = gap / (xx + yy + near**2)


def spread_shares(past: Past, sizes: FloatArray, spacing: float) -> FloatArray:
    """Share inside the square of each stretched cloud, ``(events, WAYS + 1, 10)``."""
    ways = math.pi * np.arange(WAYS + 1) / WAYS
    far = spacing * sizes[past.k]
    out = np.zeros((past.t.size, WAYS + 1, CLOUDS.size))
    for point in SPREAD:
        x = past.x[:, None] + point * far[:, None] * np.cos(ways)
        y = past.y[:, None] + point * far[:, None] * np.sin(ways)
        out += share_inside(x[..., None], y[..., None], CLOUDS) / len(SPREAD)
    return out


def stretched_clouds(  # noqa: PLR0917 - pairs of events, and the shape
    past: Past, target: IntArray, source: IntArray, seen: Stretched, sizes: FloatArray,
    spacing: float, shares: FloatArray,
) -> FloatArray:  # fmt: skip
    """Each cloud of stretched zones for pairs of events, with the round one's share inside."""
    way = seen.way[source, target]
    dx, dy = past.x[target] - past.x[source], past.y[target] - past.y[source]
    far = spacing * sizes[past.k[source]]
    out = np.zeros((target.size, CLOUDS.size))
    for point in SPREAD:
        ex, ey = dx - point * far * np.cos(way), dy - point * far * np.sin(way)
        out += clouds_at(ex * ex + ey * ey) / len(SPREAD)
    turn = way * WAYS / math.pi
    low = np.minimum(turn.astype(np.int64), WAYS - 1)
    part = (turn - low)[:, None]
    there = (1.0 - part) * shares[source, low] + part * shares[source, low + 1]
    whole = share_inside(past.x[:, None], past.y[:, None], CLOUDS)[source]
    return np.asarray(out * whole / np.maximum(there, 1e-300))


# ------------------------------------------------------------------------------------ the fit
def softmax(logits: FloatArray) -> FloatArray:
    e = np.exp(np.append(0.0, logits))
    return np.asarray(e / e.sum())


LOW = {"mu": -15.0, "branching": -4.0, "alpha": 0.0, "c": -12.0, "p": -5.0, "d": -4.0,
       "growth": 0.0, "tail": -2.5}  # fmt: skip
HIGH = {"mu": 8.0, "branching": 1.0, "alpha": 3.0, "c": 2.0, "p": 2.0, "d": 4.0,
        "growth": 2.5, "tail": 2.0}  # fmt: skip


class Likelihood:
    """Log-likelihood and its slopes, over pairs of events.

    The numbers are ``ln mu``, the map's logits, ``ln branching, alpha, ln c, ln(p - 1)``,
    ``ln d, growth, ln tail``, and ``extra`` in 0 to 1.
    """

    def __init__(self, past: Past, first: int = BURN, start: Numbers | None = None,
                 least: float = 0.0) -> None:  # fmt: skip
        """With ``start``, pairs that give less than ``least`` of a rate there are never kept."""
        self.past, self.first = past, first
        targets, sources = [], []
        for j in range(first, past.t.size):
            some = np.arange(j)
            if start is not None:
                square = (past.x[j] - past.x[:j]) ** 2 + (past.y[j] - past.y[:j]) ** 2
                zone = np.einsum("ic,ic->i", clouds_at(square), start.clouds[past.k[:j]])
                gives = start.each[past.k[:j]] * start.rate(past.t[j] - past.t[:j]) * zone
                some = some[gives > least * (start.mu / AREA + gives.sum())]
            targets.append(np.full(some.size, j))
            sources.append(some)
        self._keep(np.concatenate(targets), np.concatenate(sources))
        self.maps = np.full((1, past.t.size - first), 1.0 / AREA)
        self.more: FloatArray | None = None
        self.share = share_inside(past.x[:, None], past.y[:, None], CLOUDS)

    def _keep(self, target: IntArray, source: IntArray) -> None:
        order = np.argsort(self.past.k[source], kind="stable")
        self.target, self.source = target[order], source[order]
        p = self.past
        self.age = p.t[self.target] - p.t[self.source]
        square = (p.x[self.target] - p.x[self.source]) ** 2
        square += (p.y[self.target] - p.y[self.source]) ** 2
        self.near = clouds_at(square)
        self.cut = np.searchsorted(p.k[self.source], np.arange(BINS + 1))

    def prune(self, z: FloatArray, least: float = LEAST_SHARE) -> None:
        kept = self._parts(z)["share"] > least
        self._keep(self.target[kept], self.source[kept])

    def numbers(self, z: FloatArray) -> Numbers:
        m = self.maps.shape[0]
        n, alpha, c, less, d, growth, tail, extra = z[m:].tolist()
        return Numbers(
            math.exp(z[0]), softmax(z[1:m]), math.exp(n), alpha, math.exp(c), 1.0 + math.exp(less),
            math.exp(d), growth, math.exp(tail), extra,
        )  # fmt: skip

    def bounds(self, *, extra: bool) -> list[tuple[float, float]]:
        names = ("branching", "alpha", "c", "p", "d", "growth", "tail")
        logits = [(-9.0, 9.0)] * (self.maps.shape[0] - 1)
        rest = [(LOW[a], HIGH[a]) for a in names]
        return [(LOW["mu"], HIGH["mu"]), *logits, *rest, (0.0, 1.0 if extra else 0.0)]

    def _parts(self, z: FloatArray) -> dict[str, FloatArray]:
        law, p = self.numbers(z), self.past
        d, w = law.sizes, law.clouds
        u = d[:, None] ** 2 / CLOUDS**2
        by_size, by_tail = 2.0 * law.tail - u, law.tail * np.log(u)
        weights = np.stack((w, w * (by_size - (w * by_size).sum(axis=1, keepdims=True)),
                            w * (by_tail - (w * by_tail).sum(axis=1, keepdims=True))))  # fmt: skip
        near, more = np.empty((3, self.age.size)), np.zeros(self.age.size)
        for k in range(BINS):
            a, e = self.cut[k], self.cut[k + 1]
            if e > a:
                clouds = self.near[a:e]
                if self.more is not None:
                    more[a:e] = self.more[a:e] @ w[k]
                    if law.extra:
                        clouds = clouds + law.extra * self.more[a:e]
                near[:, a:e] = (clouds @ weights[:, k].T).T
        old = np.log1p(self.age / law.c)
        less = law.p - 1.0
        amount = law.each[p.k[self.source]] * less / law.c * np.exp(-law.p * old)
        count = p.t.size - self.first
        here = self.target - self.first
        steady = law.mu * (law.mix @ self.maps)
        rate = steady + np.bincount(here, amount * near[0], minlength=count)
        amount = amount / rate[here]
        return {"rate": rate, "steady": steady, "share": amount * near[0], "amount": amount,
                "near": near, "more": amount * more, "old": old, "weights": weights}  # fmt: skip

    def __call__(self, z: FloatArray) -> tuple[float, FloatArray]:
        """Minus the log-likelihood, and its slopes."""
        law, p, q = self.numbers(z), self.past, self._parts(z)
        less, start, stop = law.p - 1.0, float(p.t[self.first - 1]), float(p.t[-1])
        early, late = np.maximum(start - p.t, 0.0), stop - p.t
        left, right = law.to_come(early), law.to_come(late)
        each, rate, share = law.each[p.k], q["rate"], q["share"]
        inside_ = np.einsum("wic,ic->wi", q["weights"][:, p.k], self.share)
        due = each * (left - right)
        value = float(np.log(rate).sum()) - law.mu * (stop - start) - float(due @ inside_[0])
        by_c = less * (left * early / (law.c + early) - right * late / (law.c + late))
        by_p = less * (right * np.log1p(late / law.c) - left * np.log1p(early / law.c))
        size = SHARES * np.exp(law.alpha * ABOVE)
        above = ABOVE - float(size @ ABOVE / size.sum())
        kind, expected = p.k[self.source], due * inside_[0]
        base = q["steady"] / law.mu
        by_bin = np.bincount(kind, q["amount"] * q["near"][1], minlength=BINS)
        by_bin -= np.bincount(p.k, due * inside_[1], minlength=BINS)
        slopes = [
            law.mu * (float((base / rate).sum()) - (stop - start)),
            *(law.mu * law.mix[m] * float(((self.maps[m] - base) / rate).sum())
              for m in range(1, law.mix.size)),
            float(share.sum() - expected.sum()),
            float(share @ above[kind] - expected @ above[p.k]),
            float(share @ (law.p * self.age / (law.c + self.age) - 1.0)
                  - (each * by_c) @ inside_[0]),
            float(share @ (1.0 - less * q["old"]) - (each * by_p) @ inside_[0]),
            float(by_bin.sum()),
            float(by_bin @ ABOVE),
            float(q["amount"] @ q["near"][2] - due @ inside_[2]),
            float(q["more"].sum()),
        ]  # fmt: skip
        return -value, -np.array(slopes)

    def best(self, z: FloatArray, steps: int, *, extra: bool = False) -> FloatArray:
        low, high = np.array(self.bounds(extra=extra)).T
        found = minimize(self, np.clip(z, low, high), jac=True, method="L-BFGS-B",
                         bounds=self.bounds(extra=extra),
                         options={"maxiter": steps, "ftol": 1e-8})  # fmt: skip
        return np.asarray(found.x, np.float64)


@dataclass(frozen=True)
class Fits:
    """Every model's numbers, all sharing the map that ``base``, the numbers of ``map``, makes."""

    laws: dict[str, Numbers]

    @property
    def base(self) -> Numbers:
        return self.laws["map"]


START = (math.log(0.9), 1.0, math.log(0.03), math.log(0.3), math.log(1.0), 0.5, math.log(0.8), 0.0)


def fit_map(past: Past, least: float = LEAST_SHARE, first: int = BURN
            ) -> tuple[Likelihood, FloatArray]:  # fmt: skip
    """Round ETAS with the map of the past, by maximum likelihood."""
    z = np.array([math.log(0.4 * past.t.size / past.t[-1]), *START])
    begin = Numbers(math.exp(z[0]), np.ones(1), 0.9, 1.0, 0.03, 1.3, 1.0, 0.5, 0.8)
    loss = Likelihood(past, first, begin if least else None, 1e-3 * least)
    z = loss.best(z, 20)
    if least:
        loss.prune(z, least)
    law, grown = loss.numbers(z), np.zeros(len(WIDTHS))
    grown[2] = 1.0
    z = np.concatenate((z[:1], [-1.0, -1.0, 0.0, 0.0, 0.0], z[1:]))
    for turn in range(ROUNDS):
        mix = np.append(0.0, grown) if turn == 0 else law.mix
        whole = replace(law, mix=mix, mu=1e12 if turn == 0 else law.mu)
        loss.maps = make_maps(past, whole, ratio=False).parts[:, first:]
        z = loss.best(z, 150 if turn == ROUNDS - 1 else 25)
        law = loss.numbers(z)
    return loss, z


def _line(rate: FloatArray, gain: FloatArray) -> tuple[float, float]:
    """The share in 0 to 1 that adds most to ``sum ln(rate + share gain)``, and what it adds."""
    low, high = 0.0, 1.0
    for _ in range(30):
        middle = 0.5 * (low + high)
        if float((gain / (rate + middle * gain)).sum()) > 0.0:
            low = middle
        else:
            high = middle
    share = 0.5 * (low + high)
    return share, float(np.log1p(share * gain / rate).sum())


def fit_all(past: Past, models: tuple[str, ...] = MODELS, least: float = LEAST_SHARE) -> Fits:
    loss, z = fit_map(past, least)
    base = loss.numbers(z)
    laws = {"map": base}
    if set(models) == {"map"}:
        return Fits(laws)
    maps = make_maps(past, base, ratio="oldmap" in models)
    first, keep = loss.first, loss.maps
    if "round" in models:
        loss.maps = maps.wide[:, first:]
        zr = loss.best(np.concatenate((z[:1], [0.0], z[len(WIDTHS) + 1 :])), 100)
        laws["round"] = loss.numbers(zr)
    loss.maps = keep
    here = loss.target - first
    if "oldmap" in models:
        loss.more = loss.near * (maps.ratio[loss.source, loss.target] - 1.0)[:, None]
        share, _ = _line(*_gain(loss, z, here))
        laws["oldmap"] = loss.numbers(loss.best(np.append(z[:-1], share), 100, extra=True))
    if "stretch" in models:
        tried: list[tuple[float, float, float, float, FloatArray]] = []
        for near in NEAR:
            seen = Stretched(past, near)
            clear = seen.clear[loss.source, loss.target][:, None]
            for spacing in SPACINGS:
                shares = spread_shares(past, base.sizes, spacing)
                clouds = stretched_clouds(past, loss.target, loss.source, seen, base.sizes,
                                          spacing, shares)  # fmt: skip
                loss.more = clear * (clouds - loss.near)
                share, adds = _line(*_gain(loss, z, here))
                if not tried or adds > tried[0][0]:
                    tried = [(adds, share, spacing, near, loss.more)]
        _, share, spacing, near, loss.more = tried[0]
        law = loss.numbers(loss.best(np.append(z[:-1], share), 100, extra=True))
        laws["stretch"] = replace(law, spacing=spacing, near=near)
    loss.more = None
    return Fits(laws)


def _gain(loss: Likelihood, z: FloatArray, here: IntArray) -> tuple[FloatArray, FloatArray]:
    q = loss._parts(np.append(z[:-1], 0.0))
    return np.ones(q["rate"].size), np.bincount(here, q["more"], minlength=q["rate"].size)


# ---------------------------------------------------------------------------------- the score
def when_score(past: Past, law: Numbers, first: int) -> tuple[FloatArray, FloatArray]:
    """WHEN of each event from number ``first`` on, and the whole rate just before it."""
    share = np.einsum("ic,ic->i", share_inside(past.x[:, None], past.y[:, None], CLOUDS),
                      law.clouds[past.k])  # fmt: skip
    amount = law.each[past.k] * share
    whole, when = np.empty(past.t.size - first), np.empty(past.t.size - first)
    for q, j in enumerate(range(first, past.t.size)):
        now, last = past.t[j] - past.t[:j], past.t[j - 1] - past.t[:j]
        whole[q] = law.mu + float(amount[:j] @ law.rate(now))
        came = law.mu * (past.t[j] - past.t[j - 1])
        came += float(amount[:j] @ (law.to_come(last) - law.to_come(now)))
        when[q] = math.log(whole[q]) - came
    return when, whole


def score(past: Past, fits: Fits, first: int, models: tuple[str, ...] = MODELS
          ) -> dict[str, FloatArray]:  # fmt: skip
    """WHEN and WHERE of each event from number ``first`` on, for each model."""
    base = fits.base
    maps = make_maps(past, base, ratio="oldmap" in models)
    out = {}
    for name in models:
        law = fits.laws[name]
        when, whole = when_score(past, law, first)
        parts = maps.wide if name == "round" else maps.parts
        steady = law.mu * (law.mix @ parts[:, first:])
        seen = Stretched(past, law.near) if name == "stretch" and law.extra else None
        shares = spread_shares(past, base.sizes, law.spacing) if seen else None
        rate = np.empty(whole.size)
        for q, j in enumerate(range(first, past.t.size)):
            square = (past.x[j] - past.x[:j]) ** 2 + (past.y[j] - past.y[:j]) ** 2
            clouds, k = clouds_at(square), past.k[:j]
            if name == "oldmap" and law.extra:
                clouds = clouds * (1.0 - law.extra + law.extra * maps.ratio[:j, j])[:, None]
            if seen is not None and shares is not None:
                source = np.arange(j)
                target = np.full(j, j)
                part = law.extra * seen.clear[:j, j][:, None]
                other = stretched_clouds(past, target, source, seen, base.sizes, law.spacing,
                                         shares)  # fmt: skip
                clouds = (1.0 - part) * clouds + part * other
            zone = np.einsum("ic,ic->i", clouds, law.clouds[k])
            rate[q] = steady[q] + float((law.each[k] * law.rate(past.t[j] - past.t[:j])) @ zone)
        out[name] = np.column_stack((when, np.log(rate) - np.log(whole)))
    return out


def true_means(
    guide: Faults, x: FloatArray, y: FloatArray, r: FloatArray, turns: int = TURNS
) -> FloatArray:
    """Mean of the structure along circles, inside the square: more directions on larger ones."""
    out = np.empty(r.size)
    for low, high, some in ((0.0, 5.0, turns // 8), (5.0, 25.0, turns // 2),
                            (25.0, math.inf, turns)):  # fmt: skip
        these = (r >= low) & (r < high)
        circle = guide.circle(x[these], y[these], r[these], some)
        out[these] = circle.sum(axis=1) / np.maximum((circle > 0.0).sum(axis=1), 1)
    for i in np.flatnonzero(out == 0.0):  # a sliver of the circle is inside
        fine = guide.circle(x[i : i + 1], y[i : i + 1], r[i : i + 1], 100 * turns)
        out[i] = fine[fine > 0.0].mean() if fine.any() else math.inf
    return out


def _true_table(guide: Faults, past: Past) -> FloatArray:
    """Circle means of the structure about every event, from its values on the grid."""
    gx, gy = np.meshgrid(NODES, NODES, indexing="ij")
    grid = guide.density(gx.ravel(), gy.ravel()).reshape(ACROSS, ACROSS)
    return np.array([circle_means(grid, float(a), float(b)) for a, b in
                     zip(past.x, past.y, strict=True)])  # fmt: skip


def score_truth(
    c: Catalogue, law: Numbers, first: int, turns: int = 4 * TURNS, least: float = 1e-3
) -> FloatArray:
    """The true law told its numbers and the structure, where recorded places are true.

    Columns: WHEN, WHERE, the WHERE of a round ETAS told the same (what lies between is the
    pattern), and the whole rate's integral since the event before.
    """
    if not c.world.exact:
        msg = f"{c.world.name}: the true law of recorded places is not calculated"
        raise ValueError(msg)
    past, hidden = Past.of(c), c.hidden
    when, whole = when_score(past, law, first)
    rate, flat = np.empty(whole.size), np.empty(whole.size)
    tables: dict[int, FloatArray] = {}
    for q, j in enumerate(range(first, past.t.size)):
        era = int(past.t[j] > hidden.renewed)
        dx, dy, k = past.x[j] - past.x[:j], past.y[j] - past.y[:j], past.k[:j]
        amount = law.each[k] * law.rate(past.t[j] - past.t[:j])
        zone = np.einsum("ic,ic->i", clouds_at(dx * dx + dy * dy), law.clouds[k])
        here = law.mu * float(
            hidden.background[era].density(past.x[j : j + 1], past.y[j : j + 1])[0]
        )
        flat[q] = here + float(amount @ zone)
        if c.world.stretched:
            way = hidden.guide[era].nearest(past.x[:j], past.y[:j])
            far, zone = law.sizes[k], np.zeros(j)
            for point in (-4.0, -2.0, 0.0, 2.0, 4.0):
                ex, ey = dx - point * far * np.cos(way), dy - point * far * np.sin(way)
                zone += np.einsum("ic,ic->i", clouds_at(ex * ex + ey * ey), law.clouds[k]) / 5.0
        gives = amount * zone
        if c.world.follows:
            guide, part = hidden.guide[era], gives / (here + gives.sum())
            there = float(guide.density(past.x[j : j + 1], past.y[j : j + 1])[0])
            # Exact circles where much hangs on them, a table on the grid for the small parts.
            if era not in tables:
                tables[era] = _true_table(guide, past)
            r = np.hypot(dx, dy)
            at = np.clip(np.searchsorted(LOG_RADII, np.log(np.maximum(r, 1e-9))) - 1, 0,
                         RADII.size - 2)  # fmt: skip
            on = np.clip((np.log(np.maximum(r, 1e-9)) - LOG_RADII[at]) / _STEP_RADII, 0.0, 1.0)
            each, table = np.arange(j), tables[era]
            mean = (1.0 - on) * table[each, at] + on * table[each, at + 1]
            some = part > least
            mean[some] = true_means(guide, past.x[:j][some], past.y[:j][some], r[some], turns)
            gives *= 1.0 - c.world.follows + c.world.follows * there / mean
        rate[q] = here + gives.sum()
    round_where = np.log(flat) - np.log(whole)
    if c.world.stretched:  # the whole rate has the stretched zone's share inside
        when, whole = _stretched_when(past, law, first, hidden.guide[0])
    came = np.log(whole) - when
    return np.column_stack((when, np.log(rate) - np.log(whole), round_where, came))


def _stretched_when(past: Past, law: Numbers, first: int, guide: Faults
                    ) -> tuple[FloatArray, FloatArray]:  # fmt: skip
    way, far = guide.nearest(past.x, past.y), law.sizes[past.k]
    share = np.zeros(past.t.size)
    for point in (-4.0, -2.0, 0.0, 2.0, 4.0):
        at = past.x + point * far * np.cos(way), past.y + point * far * np.sin(way)
        clouds = share_inside(at[0][:, None], at[1][:, None], CLOUDS)
        share += np.einsum("ic,ic->i", clouds, law.clouds[past.k]) / 5.0
    amount, when, whole = law.each[past.k] * share, [], []
    for j in range(first, past.t.size):
        now, last = past.t[j] - past.t[:j], past.t[j - 1] - past.t[:j]
        whole.append(law.mu + float(amount[:j] @ law.rate(now)))
        came = law.mu * (past.t[j] - past.t[j - 1])
        came += float(amount[:j] @ (law.to_come(last) - law.to_come(now)))
        when.append(math.log(whole[-1]) - came)
    return np.array(when), np.array(whole)


# ------------------------------------------------------------------- the sibling's way of asking
class OldMap:
    """``fit`` as in the practice worlds with a map, and a density at a point."""

    def __init__(self, model: str = "oldmap") -> None:
        self.model = model
        self.fits: Fits | None = None

    @staticmethod
    def _past(times: FloatArray, magnitudes: FloatArray, x: FloatArray, y: FloatArray) -> Past:
        bins = np.rint((np.asarray(magnitudes) - SMALLEST) / STEP).astype(np.int64)
        return Past(np.asarray(times, np.float64), bins, np.asarray(x, np.float64),
                    np.asarray(y, np.float64), np.ones(bins.size, np.bool_))  # fmt: skip

    def fit(self, times: FloatArray, magnitudes: FloatArray, x: FloatArray, y: FloatArray) -> None:
        models = tuple(dict.fromkeys(("map", self.model)))
        self.fits = fit_all(self._past(times, magnitudes, x, y), models)

    def log_density(
        self, times: FloatArray, magnitudes: FloatArray, x: FloatArray, y: FloatArray,
        at: tuple[float, float, float],
    ) -> tuple[float, float]:  # fmt: skip
        """WHEN and WHERE of an event at ``(t, x, y)`` after the past given."""
        if self.fits is None:
            msg = "fit() first"
            raise RuntimeError(msg)
        past = self._past(*(np.append(a, b) for a, b in
                            zip((times, magnitudes, x, y), (at[0], SMALLEST, *at[1:]),
                                strict=True)))  # fmt: skip
        when, where = score(past, self.fits, past.t.size - 1, (self.model,))[self.model][0]
        return float(when), float(where)


TRUE_MIX = np.append(EVEN_SHARE, np.zeros(len(WIDTHS)))
Progress = Callable[[str], None]
__all__ = ["SIDE", "Fits", "Numbers", "OldMap", "Past", "fit_all", "score", "score_truth"]

"""Synthetic catalogues for the magnitude-dependence null. SYNTHETIC only: no real row is read.

``experiments/_magnitude-dependence-null/formats.md``, sections 1 to 3 and 6, declared the box, the
clock, the processes, the worlds, the seeds and the observation before this code; ``amendment-1.md``
beside it changed family R, the reporting state and the shortened clock. A process is drawn with its
true tree; a world is one way of seeing it, so worlds of one process share events.

Catalogue indices below ``JUDGED_END`` belong to the judged run. Every function that draws takes an
index without a default and refuses those, unless the caller says ``judged=True``.
"""

from __future__ import annotations

import math
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy.special import ndtr

from rupture.domain.completeness import StaiCoefficients

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]
BoolArray = npt.NDArray[np.bool_]
Columns = tuple[Any, ...]  # arrays of one length: t, x, y, u, parent, generation, kind, ...

SEED = (20270101, 115)
JUDGED_END = 900
WIDTH, HEIGHT = 368.0, 278.0  # km
CELL_X, CELL_Y, CELLS_X, CELLS_Y = 46.0, 55.6, 8, 5
PATCH_X, PATCH_Y, PATCHES_X, PATCHES_Y = 9.2, 11.12, 40, 25
CELLS, PATCHES = CELLS_X * CELLS_Y, PATCHES_X * PATCHES_Y
T_BEGIN, T_TARGETS, T_FIT, T_END = -600.0, 300.0, 908.0, 2369.0  # days
SHORT_CLOCK = (550.0, 800.0)
REACH_DAYS, REACH_KM = 300.0, 50.0
M_STAR, M_FILLER = 1.495, 1.0
M_TOP, M_TOP_RICH = 7.5, 6.5  # families A and R
BETA, BETA_PATCH_SD = 2.2, 0.1
PATCH_LIMIT = 1.5  # family R: patch exponents stop at this many deviations
BRANCHING, MAGNITUDE_BIN = 0.49, 0.005  # family R
BETA_BACKGROUND, BETA_CENTRE = 2.25, 2.09
BETA_SWARM = 2.2 * math.exp(-0.2)
BURST_MEAN, BURST_DAYS, BURST_KM, BURST_CELL, BURST_EDGE = 425.0, 3.0, 1.5, 7, 5.0
BURST_WINDOWS = ((350.0, 850.0), (1000.0, 1600.0), (1650.0, 2250.0))
SHORT_BURST_WINDOWS = ((320.0, 520.0), (560.0, 660.0), (680.0, 780.0))
STATE_DAYS, STATE_FACTORS = 7.0, (0.8, 1.2)
ERROR_SD = 0.1
BACKGROUND, OFFSPRING, SWARM, FILLER = 0, 1, 2, 3
STREAMS = {"process": 0, "patches": 1, "swarms": 2, "fillers": 3, "detection": 4, "error": 5,
           "states": 6}  # fmt: skip
PAIR_BLOCK = 2_000_000
# a draw with more triggering events is given up and recorded as failed: amendment 1, section 1
MOST_EVENTS = 200_000


class TooManyEventsError(ValueError):
    """A drawn process grew past ``MOST_EVENTS``."""


# ------------------------------------------------------------------------- laws and settings
@dataclass(frozen=True)
class Occurrence:
    """Constants of the triggering law, formats.md section 2."""

    k: float
    alpha: float
    c: float = 2.85e-4  # days
    p: float = 0.936
    d: float = 0.005  # km^2

    def spread(self, magnitude: FloatArray) -> FloatArray:
        return np.asarray(self.d * np.exp(0.8 * (magnitude - 1.5)))

    def mean_children(self, magnitude: FloatArray) -> FloatArray:
        return np.asarray(self.k * np.exp(self.alpha * (magnitude - 1.5)))

    def delay(self, mark: FloatArray) -> FloatArray:
        """Days, from uniform marks."""
        e = 1.0 - self.p
        low, high = self.c**e, (REACH_DAYS + self.c) ** e
        return np.asarray((low + mark * (high - low)) ** (1.0 / e) - self.c)

    def distance(self, mark: FloatArray, magnitude: FloatArray) -> FloatArray:
        """Kilometres, from uniform marks."""
        spread = self.spread(magnitude)
        q = mark * REACH_KM**2 / (REACH_KM**2 + spread)
        return np.asarray(np.sqrt(spread * q / (1.0 - q)))


@dataclass(frozen=True)
class Process:
    number: int
    family: str
    planted: float | None = None
    patches: bool = False
    swarms: bool = False
    fillers: bool = False

    @property
    def top(self) -> float:
        """Where magnitudes stop."""
        return M_TOP if self.family == "A" else M_TOP_RICH


@dataclass(frozen=True)
class World:
    number: int
    process: str
    detection: tuple[float, float, float] | None = None  # A, B, sigma
    states: bool = False
    error_sd: float = 0.0
    step: float = 0.01
    fillers: bool = False


PROCESSES = {
    "A0": Process(0, "A", fillers=True),
    "A4": Process(1, "A", patches=True),
    "A7": Process(2, "A", swarms=True),
    "R0": Process(3, "R"),
    "R5": Process(4, "R", patches=True, fillers=True),
    "A39": Process(5, "A", planted=0.39),
    "A74": Process(6, "A", planted=0.74),
    "R39": Process(7, "R", planted=0.39),
    "R74": Process(8, "R", planted=0.74),
}
DECLARED, FITTED = (4.5, 0.75, 0.2), (3.6, 1.25, 0.65)
WORLDS = {
    "A1": World(0, "A0"),
    "A2": World(1, "A0", detection=DECLARED),
    "A3": World(2, "A0", error_sd=ERROR_SD, step=0.1, fillers=True),
    "A4": World(3, "A4"),
    "A6": World(4, "A0", states=True),
    "A7": World(5, "A7"),
    "R1": World(6, "R0"),
    "R2a": World(7, "R0", detection=DECLARED),
    "R2b": World(8, "R0", detection=FITTED),
    "R5": World(9, "R5", detection=FITTED, error_sd=ERROR_SD, fillers=True),
    "PA39": World(10, "A39"),
    "PA74": World(11, "A74"),
    "PR39": World(12, "R39"),
    "PR39a": World(13, "R39", detection=DECLARED),
    "PR39b": World(14, "R39", detection=FITTED),
    "PR74b": World(15, "R74", detection=FITTED),
}


def _default_background() -> dict[str, float]:
    return dict.fromkeys(PROCESSES, 3.40)


@dataclass(frozen=True)
class Settings:
    """What amendment 2 fixes, and the clock. The defaults are the values before any tuning."""

    alpha_r: float = 1.6
    background: dict[str, float] = field(default_factory=_default_background)  # events a day
    t_fit: float = T_FIT
    t_end: float = T_END

    def occurrence(self, process: str) -> Occurrence:
        what = PROCESSES[process]
        if what.family == "A":
            return Occurrence(0.297, 0.871)
        if what.planted is None:
            return Occurrence(rich_k(self.alpha_r), self.alpha_r)
        return Occurrence(BRANCHING / growth(self.alpha_r, what.planted, what.top), self.alpha_r)

    @property
    def burst_windows(self) -> tuple[tuple[float, float], ...]:
        short = (self.t_fit, self.t_end) == SHORT_CLOCK
        return SHORT_BURST_WINDOWS if short else BURST_WINDOWS


def rng_for(process: str, stream: str, index: int) -> np.random.Generator:
    key = [*SEED, 1, PROCESSES[process].number, STREAMS[stream], index]
    return np.random.default_rng(np.random.SeedSequence(key))


def cell_shares() -> FloatArray:
    """Share of the background in each cell: one draw, the same in every catalogue and world."""
    z = np.random.default_rng(np.random.SeedSequence([*SEED, 0])).standard_normal(CELLS)
    return np.asarray(np.exp(z) / np.exp(z).sum())


def cell_of(x: FloatArray, y: FloatArray) -> IntArray:
    row = np.minimum(np.floor(y / CELL_Y), CELLS_Y - 1)
    return np.asarray(CELLS_X * row + np.minimum(np.floor(x / CELL_X), CELLS_X - 1), np.int64)


def patch_of(x: FloatArray, y: FloatArray) -> IntArray:
    row = np.minimum(np.floor(y / PATCH_Y), PATCHES_Y - 1)
    return np.asarray(PATCHES_X * row + np.minimum(np.floor(x / PATCH_X), PATCHES_X - 1), np.int64)


def exponential_magnitude(
    mark: FloatArray, beta: FloatArray | float, low: FloatArray | float, high: FloatArray | float
) -> FloatArray:
    """Magnitudes on ``[low, high)`` with density proportional to ``exp(-beta u)``."""
    span = np.asarray(high) - np.asarray(low)
    return np.asarray(low + -np.log1p(mark * np.expm1(-np.asarray(beta) * span)) / beta)


def share_below_mother(mother: FloatArray, contrast: float) -> FloatArray:
    """Probability that the two-branch law puts an offspring under its mother's magnitude."""
    low, high, a = BETA_CENTRE - contrast, BETA_CENTRE + contrast, mother - M_STAR
    under = -np.expm1(-low * a) / low
    return np.asarray(under / (under + np.exp(-low * a) / high))


def two_branch_magnitude(
    branch: FloatArray, mark: FloatArray, mother: FloatArray, contrast: float, top: float
) -> FloatArray:
    """The planted law: the branch from one uniform mark, the magnitude in it from another."""
    below = exponential_magnitude(mark, BETA_CENTRE - contrast, M_STAR, mother)
    above = exponential_magnitude(mark, BETA_CENTRE + contrast, mother, top)
    return np.where(branch < share_below_mother(mother, contrast), below, above)


def rich_k(alpha: float) -> float:
    """``K_R``: a branching ratio of 0.49 for the plain law cut off at 6.5 (amendment 1)."""
    gap, span = BETA - alpha, M_TOP_RICH - M_STAR
    return BRANCHING * gap / BETA * math.expm1(-BETA * span) / math.expm1(-gap * span)


@lru_cache(maxsize=64)
def growth(alpha: float, contrast: float | None, top: float) -> float:
    """Growth of the mean number of offspring in one generation, for ``K = 1``.

    The largest eigenvalue of ``A[i, j] = exp(alpha (m_i - 1.5)) P(j | i)`` on bins of 0.005 from
    1.495 to ``top``; ``P`` is the planted law cut off at ``top``, with no contrast the plain one.
    """
    edges = np.linspace(M_STAR, top, round((top - M_STAR) / MAGNITUDE_BIN) + 1)
    mother = (edges[:-1] + edges[1:])[:, None] / 2.0
    if contrast is None:
        under = np.expm1(-BETA * (edges - M_STAR)) / math.expm1(-BETA * (top - M_STAR))
        under = np.broadcast_to(under, (mother.size, edges.size))
    else:
        low, high = BETA_CENTRE - contrast, BETA_CENTRE + contrast
        share = share_below_mother(mother, contrast)
        below = np.expm1(-low * (np.minimum(edges, mother) - M_STAR))
        above = np.expm1(-high * (np.maximum(edges, mother) - mother))
        under = share * below / np.expm1(-low * (mother - M_STAR))
        under = under + (1.0 - share) * above / np.expm1(-high * (top - mother))
    matrix = np.exp(alpha * (mother - 1.5)) * np.diff(under, axis=1)
    vector = np.ones(mother.size)
    for _ in range(1000):
        ahead = matrix @ vector
        ratio = ahead / vector  # the eigenvalue lies between the least and the largest of these
        if np.ptp(ratio) <= 1e-12 * ratio.max():
            return float(ratio.max())
        vector = ahead / ahead.max()
    msg = f"no largest eigenvalue at alpha {alpha}, contrast {contrast}"
    raise ArithmeticError(msg)


# ------------------------------------------------------------------------- the process
@dataclass(frozen=True)
class Events:
    """Every event of one process from day -600 in order of time, each with its true parent."""

    process: str
    index: int
    t: FloatArray
    x: FloatArray
    y: FloatArray
    u: FloatArray
    parent: IntArray  # position in these arrays, -1 for none
    generation: IntArray
    kind: npt.NDArray[np.int8]
    detection_mark: FloatArray
    error_mark: FloatArray
    exponent: FloatArray | None  # of each event's patch, where the process has patches
    bursts: tuple[int, ...] = ()  # events drawn for each swarm burst, before any is left out


def guard(index: int, *, judged: bool) -> None:
    if index < 0 or (index < JUDGED_END and not judged):
        msg = f"catalogue {index} is judged (0 to {JUDGED_END - 1}) and only `run` may draw it"
        raise PermissionError(msg)


def _children(
    rng: np.random.Generator,
    law: Occurrence,
    parents: tuple[FloatArray, FloatArray, FloatArray, FloatArray],
    mean: FloatArray,
    t_end: float,
) -> tuple[IntArray, FloatArray, FloatArray, FloatArray]:
    """Parent, time and place of direct offspring inside the box and the clock."""
    t, x, y, u = parents
    who = np.repeat(np.arange(t.size), rng.poisson(mean))
    at = t[who] + law.delay(rng.random(who.size))
    r = law.distance(rng.random(who.size), u[who])
    bearing = 2.0 * math.pi * rng.random(who.size)
    px, py = x[who] + r * np.cos(bearing), y[who] + r * np.sin(bearing)
    there = _inside(px, py) & (at < t_end)
    return who[there], at[there], px[there], py[there]


def _inside(x: FloatArray, y: FloatArray) -> BoolArray:
    return np.asarray((x >= 0.0) & (x < WIDTH) & (y >= 0.0) & (y < HEIGHT))


def _bursts(
    index: int, settings: Settings
) -> tuple[tuple[int, ...], tuple[FloatArray, FloatArray, FloatArray, FloatArray]]:
    rng = rng_for("A7", "swarms", index)
    x0, y0 = CELL_X * (BURST_CELL % CELLS_X), CELL_Y * (BURST_CELL // CELLS_X)
    centre_x = rng.uniform(max(x0, BURST_EDGE), min(x0 + CELL_X, WIDTH - BURST_EDGE))
    centre_y = rng.uniform(max(y0, BURST_EDGE), min(y0 + CELL_Y, HEIGHT - BURST_EDGE))
    numbers, rows = [], []
    for window in settings.burst_windows:
        start, n = rng.uniform(*window), int(rng.poisson(BURST_MEAN))
        numbers.append(n)
        t = start + rng.exponential(BURST_DAYS, n)
        x, y = centre_x + rng.normal(0.0, BURST_KM, n), centre_y + rng.normal(0.0, BURST_KM, n)
        rows.append(np.vstack((t, x, y, exponential_magnitude(rng.random(n), BETA_SWARM, M_STAR,
                                                              M_TOP))))  # fmt: skip
    t, x, y, u = np.concatenate(rows, axis=1)
    there = _inside(x, y) & (t < settings.t_end)
    return tuple(numbers), (t[there], x[there], y[there], u[there])


def draw(process: str, index: int, settings: Settings, *, judged: bool = False) -> Events:
    """One catalogue's whole process, fillers included."""
    guard(index, judged=judged)
    what, law, t_end = PROCESSES[process], settings.occurrence(process), settings.t_end
    rng, rate = rng_for(process, "process", index), settings.background[process]
    patch_beta = np.full(PATCHES, BETA)
    if what.patches:
        z = rng_for(process, "patches", index).standard_normal(PATCHES)
        if what.family == "R":
            z = np.clip(z, -PATCH_LIMIT, PATCH_LIMIT)
        patch_beta = BETA * np.exp(BETA_PATCH_SD * z)

    def sizes(x: FloatArray, y: FloatArray, mother: FloatArray | None) -> FloatArray:
        if what.planted is None:
            mark = rng.random(x.size)
            return exponential_magnitude(mark, patch_beta[patch_of(x, y)], M_STAR, what.top)
        if mother is None:
            return exponential_magnitude(rng.random(x.size), BETA_BACKGROUND, M_STAR, what.top)
        branch, mark = rng.random(x.size), rng.random(x.size)
        return two_branch_magnitude(branch, mark, mother, what.planted, what.top)

    n = int(rng.poisson(rate * (t_end - T_BEGIN)))
    cell = rng.choice(CELLS, n, p=cell_shares())
    t = rng.uniform(T_BEGIN, t_end, n)
    x = CELL_X * (cell % CELLS_X + rng.random(n))
    y = CELL_Y * (cell // CELLS_X + rng.random(n))
    u, kind, bursts = sizes(x, y, None), np.full(n, BACKGROUND), tuple[int, ...]()
    if what.swarms:
        bursts, more = _bursts(index, settings)
        t, x, y, u = (np.concatenate(pair) for pair in zip((t, x, y, u), more, strict=True))
        kind = np.concatenate((kind, np.full(more[0].size, SWARM)))
    rows = [(t, x, y, u, np.full(t.size, -1), np.zeros(t.size, np.int64), kind)]
    first, generation = 0, 0
    while t.size:
        who, at, px, py = _children(rng, law, (t, x, y, u), law.mean_children(u), t_end)
        mothers, first, generation = first + who, first + t.size, generation + 1
        u = sizes(px, py, u[who])
        t, x, y = at, px, py
        if first + t.size > MOST_EVENTS:
            msg = f"{process} {index}: more than {MOST_EVENTS} events by generation {generation}"
            raise TooManyEventsError(msg)
        rows.append((t, x, y, u, mothers, np.full(t.size, generation),
                     np.full(t.size, OFFSPRING)))  # fmt: skip
    columns = _in_time(tuple(np.concatenate(c) for c in zip(*rows, strict=True)))
    if what.fillers:
        small = _in_time(_fillers(process, index, settings, columns, patch_beta), remap=False)
        columns = tuple(np.concatenate(pair) for pair in zip(columns, small, strict=True))
    number = columns[0].size
    columns = _in_time(
        (
            *columns,
            rng_for(process, "detection", index).random(number),
            rng_for(process, "error", index).standard_normal(number),
        )
    )
    t, x, y, u, parent, gen, kind, detection_mark, error_mark = columns
    return Events(
        process, index, t, x, y, u, parent, gen, kind.astype(np.int8), detection_mark, error_mark,
        patch_beta[patch_of(x, y)] if what.patches else None, bursts,
    )  # fmt: skip


def _in_time(columns: Columns, *, remap: bool = True) -> Columns:
    """Columns (time first, parent fifth) in order of time, parents renumbered with them."""
    order = np.argsort(columns[0], kind="stable")
    out = [c[order] for c in columns]
    if remap:
        place = np.empty(order.size, np.int64)
        place[order] = np.arange(order.size)
        parent = np.asarray(out[4], np.int64)
        out[4] = np.where(parent >= 0, place[np.maximum(parent, 0)], -1)
    return tuple(out)


def _fillers(
    process: str,
    index: int,
    settings: Settings,
    columns: Columns,
    patch_beta: FloatArray,
) -> Columns:
    """Events of true magnitude 1.0 to 1.495, which trigger nothing."""
    rng, law = rng_for(process, "fillers", index), settings.occurrence(process)
    t, x, y, u = (np.asarray(c, np.float64) for c in columns[:4])
    extra = np.expm1((M_STAR - M_FILLER) * patch_beta)
    mean = law.mean_children(u) * extra[patch_of(x, y)]
    who, at, px, py = _children(rng, law, (t, x, y, u), mean, settings.t_end)
    column, row = np.arange(PATCHES) % PATCHES_X, np.arange(PATCHES) // PATCHES_X
    share = cell_shares()[CELLS_X * (row // 5) + column // 5] / 25.0
    expected = settings.background[process] * (settings.t_end - T_BEGIN) * share * extra
    patch = np.repeat(np.arange(PATCHES), rng.poisson(expected))
    n = patch.size
    at = np.concatenate((at, rng.uniform(T_BEGIN, settings.t_end, n)))
    px = np.concatenate((px, PATCH_X * (column[patch] + rng.random(n))))
    py = np.concatenate((py, PATCH_Y * (row[patch] + rng.random(n))))
    size = exponential_magnitude(rng.random(at.size), patch_beta[patch_of(px, py)], M_FILLER,
                                 M_STAR)  # fmt: skip
    parent = np.concatenate((who, np.full(n, -1)))
    gen = np.concatenate((np.asarray(columns[5], np.int64)[who] + 1, np.zeros(n, np.int64)))
    return at, px, py, size, parent, gen, np.full(at.size, FILLER)


# ------------------------------------------------------------------------- the observation
def ranges(
    low: IntArray, high: IntArray, cap: int = PAIR_BLOCK
) -> Iterator[tuple[IntArray, IntArray]]:
    """``(k, j)`` for every ``low[k] <= j < high[k]``, in blocks of about ``cap`` pairs."""
    count = np.maximum(high - low, 0)
    total = np.concatenate(([0], np.cumsum(count)))
    start = 0
    while start < count.size:
        stop = max(start + 1, int(np.searchsorted(total, total[start] + cap, side="right")) - 1)
        size = count[start:stop]
        if size.sum():
            who = np.repeat(np.arange(start, stop), size)
            shift = low[start:stop] - total[start:stop] + total[start]
            yield who, np.arange(who.size) + shift[who - start]
        start = stop


def curve_of(detection: tuple[float, float, float]) -> StaiCoefficients:
    return StaiCoefficients(
        offset=detection[0], decay=detection[1], citation="formats.md section 3; SYNTHETIC use"
    )


def _blinding(
    events: Events, sources: BoolArray, detection: tuple[float, float, float]
) -> Iterator[tuple[IntArray, IntArray, FloatArray]]:
    """Blocks of (source, later event, threshold it raises there), while that is at least 0."""
    curve, t = curve_of(detection), events.t
    source = np.flatnonzero(sources)
    until = t[source] + curve.influence_days(events.u[source], 0.0) * (1.0 + 1e-9)
    low, high = np.searchsorted(t, t[source], "right"), np.searchsorted(t, until, "right")
    for who, j in ranges(low, high):
        i = source[who]
        near = (events.x[i] - events.x[j]) ** 2 + (events.y[i] - events.y[j]) ** 2 <= REACH_KM**2
        i, j_near = i[near], j[near]
        c = curve.mc_after(events.u[i], t[j_near] - t[i])
        on = c >= 0.0
        yield i[on], j_near[on], c[on]


def detect(events: Events, detection: tuple[float, float, float]) -> BoolArray:
    """Detected or not, in order of time; only detected events of ``M_STAR`` or more blind.

    The detection probability falls as the threshold rises, so an event is missed exactly when one
    detected earlier event alone is enough to miss it. Only those pairs are walked in time.
    """
    sigma = detection[2]
    sources, missed_by = [np.zeros(0, np.int64)], [np.zeros(0, np.int64)]
    for i, j, c in _blinding(events, events.u >= M_STAR, detection):
        blind = events.detection_mark[j] >= ndtr((events.u[j] - c + 2.0 * sigma) / sigma)
        sources.append(i[blind])
        missed_by.append(j[blind])
    j = np.concatenate(missed_by)
    order = np.argsort(j, kind="stable")
    i, j = np.concatenate(sources)[order], j[order]
    found = [True] * events.t.size
    later, starts = np.unique(j, return_index=True)
    blinders, stops = i.tolist(), np.append(starts[1:], j.size)[: later.size].tolist()
    for event, a, b in zip(later.tolist(), starts.tolist(), stops, strict=True):
        found[event] = not any(found[k] for k in blinders[a:b])
    return np.asarray(found, np.bool_)


def detection_probability(
    events: Events, detected: BoolArray, detection: tuple[float, float, float]
) -> FloatArray:
    """Each event's detection probability given which earlier events were detected."""
    highest = np.full(events.t.size, -np.inf)
    for _, j, c in _blinding(events, detected & (events.u >= M_STAR), detection):
        np.maximum.at(highest, j, c)
    sigma = detection[2]
    return np.asarray(ndtr((events.u - highest + 2.0 * sigma) / sigma))


@dataclass(frozen=True)
class States:
    """The two reporting states of every cell: the state at day -600 and the days of change."""

    first: IntArray
    changes: FloatArray  # (cells, changes)

    def at(self, cell: IntArray, t: FloatArray) -> IntArray:
        out = np.empty(t.size, np.int64)
        for c in range(CELLS):
            here = cell == c
            passed = np.searchsorted(self.changes[c], t[here], "right")
            out[here] = (self.first[c] + passed) % 2
        return out


def draw_states(process: str, index: int, t_end: float, *, judged: bool = False) -> States:
    guard(index, judged=judged)
    rng, span = rng_for(process, "states", index), t_end - T_BEGIN
    first = rng.integers(0, 2, CELLS)
    number = int(span / STATE_DAYS + 12.0 * math.sqrt(span / STATE_DAYS)) + 20
    changes = T_BEGIN + np.cumsum(rng.exponential(STATE_DAYS, (CELLS, number)), axis=1)
    if changes[:, -1].min() < t_end:
        msg = "too few changes of state were drawn"
        raise RuntimeError(msg)
    return States(first, changes)


@dataclass(frozen=True)
class Observed:
    """What one world shows of a process: a flag and an integer magnitude for every event."""

    world: str
    events: Events
    detected: BoolArray
    state: npt.NDArray[np.int8]
    k: IntArray
    kept: BoolArray


def least_k(step: float) -> int:
    return round(1.5 / step)


def observe(
    events: Events, world: str, settings: Settings, *, detected: BoolArray | None = None
) -> Observed:
    """Detection, reporting state, error, rounding and the cut, in that order."""
    what = WORLDS[world]
    if what.process != events.process:
        msg = f"world {world} sees process {what.process}, not {events.process}"
        raise ValueError(msg)
    if detected is None:
        detected = np.ones(events.t.size, np.bool_)
        if what.detection is not None:
            detected = detect(events, what.detection)
    shown, state = events.u, np.full(events.t.size, -1, np.int8)
    if what.states:
        # the process was drawn, so its index has passed the guard already
        states = draw_states(events.process, events.index, settings.t_end, judged=True)
        state = states.at(cell_of(events.x, events.y), events.t).astype(np.int8)
        stretched = M_STAR + np.asarray(STATE_FACTORS)[state] * (shown - M_STAR)
        shown = np.where(shown > M_STAR, stretched, shown)  # fillers are reported as they are
    if what.error_sd:
        shown = shown + what.error_sd * events.error_mark
    k = np.floor(shown / what.step + 0.5).astype(np.int64)
    kept = detected & (k >= least_k(what.step)) & (events.t >= 0.0)
    if not what.fillers:
        kept &= events.kind != FILLER
    return Observed(world, events, detected, state, k, kept)

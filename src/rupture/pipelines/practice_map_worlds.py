"""Practice worlds with a map: made-up catalogues where a model also says where. SYNTHETIC.

``experiments/_practice-worlds-map/plan.md`` declares every world, number and rule here (ADR-0119,
proposed). It is the elder :mod:`rupture.pipelines.practice_worlds` with places; that module, its
worlds and its seeds are untouched. Nothing here reads a catalogue.

A model is any object with two methods::

    fit(times, magnitudes, x, y)                    # the training events; days, and km
    rates(times, magnitudes, x, y, edges, lines)    # an array (70, 25, 25)

Now is ``times[-1]``. ``answer[s, i, j]`` is the mean number of events a day expected between
``edges[s]`` and ``edges[s + 1]`` days from now, in the cell ``lines[i] <= x < lines[i + 1]``,
``lines[j] <= y < lines[j + 1]``, for as long as no new event comes. The program adds the rates up
and never hands over an event that has not happened yet.

:func:`cloud_in_cells` gives the share of a round normal cloud in each cell, :func:`slots_and_cells`
is the same score for a training loop, and :func:`more_map_catalogues` draws catalogues to train on.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol

import numpy as np
import numpy.typing as npt
from scipy.special import ndtr

from rupture.pipelines.practice_worlds import (
    ABOVE,
    ALPHA,
    BACKGROUND,
    BINS,
    BRANCHING,
    DELAY,
    LABEL,
    POWER,
    SHARES,
    SMALLEST,
    STATEMENT,
    STEP,
    FloatArray,
    IntArray,
    ModelError,
    productivity,
)

# Declared in the plan. Do not edit after the judged run.
SEED = 20270119
PRACTICE, TUNING, DEBUGGING, JUDGING, REFERENCE, MARKS, WEAKER = range(7)
SIZES = (250, 500, 1000)
"""Numbers of training events."""
TEST_EVENTS = 500
SIDE, ACROSS = 100.0, 25
CELL = SIDE / ACROSS
LINES: FloatArray = np.linspace(0.0, SIDE, ACROSS + 1)
LINES.setflags(write=False)
SLOTS_A_DECADE = 10
EDGES: FloatArray = np.asarray(np.logspace(-4.0, 3.0, 7 * SLOTS_A_DECADE + 1), np.float64)
EDGES[0] = 0.0
EDGES.setflags(write=False)
WIDTHS: FloatArray = np.diff(EDGES)
CLOUDS: FloatArray = np.asarray(0.25 * 2.0 ** np.arange(10), np.float64)
"""Standard deviations, in km, of the ten round normal clouds that make up every zone."""
ZONE, GROWTH, TAIL = 2.0, 0.7, 0.6
ORDINARY: FloatArray = np.asarray(ZONE * np.exp(GROWTH * ABOVE), np.float64)
EVEN_SHARE, CENTRES, SPREAD = 0.4, 3, 10.0
DIRECTIONS = 12
STAY, SPOT = 100.0, 3.0
MIDDLES: FloatArray = np.asarray((np.arange(ACROSS) + 0.5) * CELL, np.float64)
PLANTED_POINTS = (-2, -1, 0, 1, 2)
EVEN: FloatArray = np.full((ACROSS, ACROSS), 1.0 / ACROSS**2)


class MapModel(Protocol):
    """What the program asks of an entrant."""

    def fit(
        self, times: FloatArray, magnitudes: FloatArray, x: FloatArray, y: FloatArray
    ) -> None: ...

    def rates(  # noqa: PLR0917 - the past, and the two grids
        self, times: FloatArray, magnitudes: FloatArray, x: FloatArray, y: FloatArray,
        edges: FloatArray, lines: FloatArray,
    ) -> FloatArray: ...  # fmt: skip


# ----------------------------------------------------------------------------------- the worlds
@dataclass(frozen=True)
class MapWorld:
    """One made-up law. ``sizes`` is the zone size ``d`` in km for each magnitude bin."""

    name: str
    says: str
    sizes: FloatArray = field(default_factory=lambda: ORDINARY)
    spacing: float = 0.0
    """Distance between the five points of a line, in zone sizes. 0: one round zone."""
    error: tuple[float, float] = (0.0, 0.0)
    """Standard deviation of the recorded place, east-west and north-south, in km."""
    moves: bool = False


MAP_WORLDS: dict[str, MapWorld] = {
    w.name: w
    for w in (
        MapWorld("nothing", "ETAS with round zones and a still map is exactly right"),
        MapWorld(
            "stretched",
            "aftershocks fall along lines that all run one way, and nobody is told which",
            spacing=2.0,
        ),
        MapWorld(
            "steps",
            "zones do not grow smoothly with size: 1 km below magnitude 3.3, 15 km from there on",
            sizes=np.where(ABOVE < 0.75, 1.0, 15.0),
        ),
        MapWorld("moving", "most of the background comes from one place, which jumps", moves=True),
        MapWorld(
            "blurred",
            "ETAS is right, but places are recorded with an error, mostly east-west",
            error=(4.0, 1.0),
        ),
    )
}


@dataclass(frozen=True)
class Hidden:
    """What no model is given: what was true of one catalogue."""

    x: FloatArray
    y: FloatArray
    centres: FloatArray
    direction: int
    jumps: FloatArray
    spots: FloatArray


@dataclass(frozen=True)
class MapCatalogue:
    """One drawn catalogue. ``hidden`` is never given to a model."""

    world: MapWorld
    training: int
    times: FloatArray
    bins: IntArray
    x: FloatArray
    y: FloatArray
    hidden: Hidden

    @property
    def magnitudes(self) -> FloatArray:
        return np.asarray(SMALLEST + STEP * self.bins, dtype=np.float64)


def map_generator(purpose: int, world: str, training: int, index: int) -> np.random.Generator:
    return np.random.default_rng([SEED, purpose, list(MAP_WORLDS).index(world), training, index])


def zone_weights(sizes: npt.ArrayLike, tail: float) -> FloatArray:
    """Share of each of the ten clouds in a zone, one row a size."""
    u = np.atleast_1d(np.asarray(sizes, np.float64))[:, None] ** 2 / CLOUDS**2
    log = tail * np.log(u) - 0.5 * u
    share = np.exp(log - log.max(axis=1, keepdims=True))
    return np.asarray(share / share.sum(axis=1, keepdims=True), np.float64)


def _inside(x: FloatArray, y: FloatArray, side: float) -> npt.NDArray[np.bool_]:
    return (x >= 0.0) & (x < side) & (y >= 0.0) & (y < side)


def along(direction: float) -> FloatArray:
    return np.array([math.cos(direction), math.sin(direction)])


def _background(  # noqa: PLR0917 - the world, the draw, its map
    rng: np.random.Generator, world: MapWorld, t: FloatArray, centres: FloatArray,
    jumps: FloatArray, spots: FloatArray, side: float,
) -> tuple[FloatArray, ...]:  # fmt: skip
    """Recorded and true places of background events, which are kept by their recorded place."""
    n, error = t.size, np.array(world.error)
    seen = rng.random((n, 2)) * side
    true = seen - rng.normal(size=(n, 2)) * error
    if world.moves:
        middle, width = spots[np.searchsorted(jumps, t, side="right") - 1], SPOT
    else:
        middle, width = centres[rng.integers(0, centres.shape[0], n)], SPREAD
    left = np.flatnonzero(rng.random(n) >= EVEN_SHARE)
    while left.size:
        true[left] = middle[left] + rng.normal(size=(left.size, 2)) * width
        seen[left] = true[left] + rng.normal(size=(left.size, 2)) * error
        left = left[~_inside(seen[left, 0], seen[left, 1], side)]
    return seen[:, 0], seen[:, 1], true[:, 0], true[:, 1]


def grow(
    rng: np.random.Generator, world: MapWorld, days: float, branching: float = BRANCHING,
    side: float = SIDE,
) -> tuple[list[FloatArray], Hidden]:  # fmt: skip
    """Every event of ``days``: times, bins, recorded and true places, in no order.

    ``branching`` and ``side`` are for the marks. The background has the same density a km².
    """
    tiles = (side / SIDE) ** 2
    t = rng.random(rng.poisson(BACKGROUND * tiles * days)) * days
    centres = rng.random((round(CENTRES * tiles), 2)) * side
    direction = int(rng.integers(DIRECTIONS))
    jumps, spots = np.zeros(1), np.zeros((1, 2))
    if world.moves:
        stays = rng.exponential(STAY, int(3.0 * days / STAY) + 50)
        jumps = np.concatenate(([0.0], np.cumsum(stays)))
        spots = MIDDLES[rng.integers(0, ACROSS, (jumps.size, 2))]
    x, y, tx, ty = _background(rng, world, t, centres, jumps, spots, side)
    each = productivity(branching, ALPHA) if branching > 0.0 else np.zeros(BINS)
    clouds = np.cumsum(zone_weights(world.sizes, TAIL), axis=1)
    way = along(math.pi * direction / DIRECTIONS)
    rows = []
    while t.size:
        k = rng.choice(BINS, size=t.size, p=SHARES).astype(np.int64)
        rows.append((t, k, x, y, tx, ty))
        source = np.repeat(np.arange(t.size), rng.poisson(each[k]))
        m, kind = source.size, k[source]
        t = t[source] + DELAY * np.expm1(-np.log(1.0 - rng.random(m)) / (POWER - 1.0))
        cloud = np.minimum((rng.random(m)[:, None] > clouds[kind]).sum(axis=1), CLOUDS.size - 1)
        step = rng.normal(size=(m, 2)) * CLOUDS[cloud][:, None]
        if world.spacing:
            point = rng.choice(PLANTED_POINTS, m) * world.spacing * world.sizes[kind]
            step += point[:, None] * way
        tx, ty = tx[source] + step[:, 0], ty[source] + step[:, 1]
        x = tx + rng.normal(size=m) * world.error[0]
        y = ty + rng.normal(size=m) * world.error[1]
        kept = (t < days) & _inside(x, y, side)
        t, x, y, tx, ty = (a[kept] for a in (t, x, y, tx, ty))
    columns = [np.concatenate(column) for column in zip(*rows, strict=True)]
    return columns, Hidden(columns[4], columns[5], centres, direction, jumps, spots)


def draw_map(
    rng: np.random.Generator, name: str | MapWorld, training: int, test: int = TEST_EVENTS,
    branching: float = BRANCHING,
) -> MapCatalogue:  # fmt: skip
    """The first ``training + test`` events of a world that begins empty on day 0."""
    world, wanted = MAP_WORLDS[name] if isinstance(name, str) else name, training + test
    # Some eight times the days needed if no aftershock were lost at the edge: never short so far.
    days = 8.0 * wanted * (1.0 - BRANCHING) / BACKGROUND + 2000.0
    (t, k, x, y, tx, ty), hidden = grow(rng, world, days, branching)
    if t.size < wanted:
        msg = f"{world.name}: only {t.size} of {wanted} events came"
        raise RuntimeError(msg)
    first = np.argsort(t, kind="stable")[:wanted]
    kept = Hidden(
        tx[first], ty[first], hidden.centres, hidden.direction, hidden.jumps, hidden.spots
    )
    return MapCatalogue(
        world, training, t[first], k[first].astype(np.int64), x[first], y[first], kept
    )


def more_map_catalogues(
    world: str, training: int, index: int, test: int = TEST_EVENTS
) -> tuple[FloatArray, FloatArray, FloatArray, FloatArray]:
    """Times, magnitudes, x and y of another catalogue, to train on. None is ever scored."""
    if index < 0:
        msg = "index counts from 0"
        raise ValueError(msg)
    made = draw_map(map_generator(TUNING, world, training, 1000 + index), world, training, test)
    return made.times, made.magnitudes, made.x, made.y


# ------------------------------------------------------------------------------------ the score
def slots_and_cells(
    times: npt.ArrayLike, x: npt.ArrayLike, y: npt.ArrayLike, first: int
) -> tuple[FloatArray, IntArray, IntArray, IntArray]:
    """For the events from number ``first`` on: days each wait spent in each slot, the slot it ended
    in, and the column and row of the cell.

    With ``r`` a model's answers, one a wait, the score of each is
    ``log(r[i, slot[i], column[i], row[i]]) - (r[i].sum(axis=(1, 2)) * spent[i]).sum()``.
    """
    t = np.asarray(times, np.float64)
    wait = np.diff(t[first - 1 :]) if first else np.diff(t, prepend=0.0)
    if wait.size and not (wait.min() >= 0.0 and wait.max() < EDGES[-1]):
        msg = "a wait must lie between 0 and 1000 days"
        raise ValueError(msg)
    spent = np.clip(wait[:, None] - EDGES[:-1], 0.0, WIDTHS)
    slot = np.searchsorted(EDGES, wait, side="right").astype(np.int64) - 1
    column, row = (cell_of(np.asarray(a, np.float64)[first:]) for a in (x, y))
    return spent, slot, column, row


def cell_of(at: FloatArray) -> IntArray:
    return np.asarray(np.searchsorted(LINES, at, side="right") - 1, np.int64)


def _checked(answer: object, event: int) -> FloatArray:
    if np.iscomplexobj(np.asarray(answer)):
        msg = "rates() gave complex numbers"
        raise ModelError(msg)
    rates = np.asarray(answer, dtype=np.float64)
    shape = (WIDTHS.size, ACROSS, ACROSS)
    if rates.shape != shape:
        msg = f"rates() must return an array {shape}: slots, x, y; it returned {rates.shape}"
        raise ModelError(msg)
    if not (rates.min() >= 0.0 and rates.max() < 1e15):
        msg = f"rates() gave a negative, endless or nan rate before test event {event + 1}"
        raise ModelError(msg)
    return rates


def score_map(model: MapModel, catalogue: MapCatalogue) -> FloatArray:
    """WHEN and WHERE of each test event, in nats, for a fitted model. One row an event."""
    n = catalogue.training
    past = (catalogue.times, catalogue.magnitudes, catalogue.x, catalogue.y)
    spent, slot, column, row = slots_and_cells(catalogue.times, catalogue.x, catalogue.y, n)
    out = np.empty((slot.size, 2))
    for i in range(slot.size):
        seen = [a[: n + i].copy() for a in past]
        rates = _checked(
            model.rates(seen[0], seen[1], seen[2], seen[3], EDGES.copy(), LINES.copy()), i
        )
        whole = rates.sum(axis=(1, 2))
        there = float(rates[slot[i], column[i], row[i]])
        if there <= 0.0:
            msg = (
                f"rates() was 0 in the slot and cell where test event {i + 1} came: a score of "
                "minus infinity. Keep every rate above 0, for instance by adding a small constant"
            )
            raise ModelError(msg)
        out[i] = (
            math.log(whole[slot[i]]) - float(whole @ spent[i]),
            math.log(there / whole[slot[i]]),
        )
    return out


def fit_and_score_map(make: Callable[[], MapModel], catalogue: MapCatalogue) -> FloatArray:
    """Makes a model, fits it on the training events of a catalogue and scores it on the rest."""
    n = catalogue.training
    try:
        model = make()
        model.fit(catalogue.times[:n].copy(), catalogue.magnitudes[:n].copy(),
                  catalogue.x[:n].copy(), catalogue.y[:n].copy())  # fmt: skip
        return score_map(model, catalogue)
    except ModelError:
        raise
    except (Exception, SystemExit) as error:
        msg = f"{type(error).__name__}: {error}"
        raise ModelError(msg) from error


# ------------------------------------------------------------------------------------ the zones
def in_lines(at: FloatArray, width: FloatArray) -> FloatArray:
    """Share of a normal cloud in each of the 25 strips: ``(places, widths, 25)``."""
    below = ndtr((LINES - at[:, None, None]) / width[None, :, None])
    return np.diff(below, axis=2)


def cloud_in_cells(x: npt.ArrayLike, y: npt.ArrayLike, sd: float) -> FloatArray:
    """Share of a round normal cloud around each place that falls in each cell: ``(n, 25, 25)``.

    What falls outside the square is missing from the sum.
    """
    wide = np.array([sd], np.float64)
    across, up = (in_lines(np.atleast_1d(np.asarray(a, np.float64)), wide)[:, 0] for a in (x, y))
    return np.asarray(across[:, :, None] * up[:, None, :], np.float64)


def normal(dx: FloatArray, dy: FloatArray, vx: float, vy: float) -> FloatArray:
    return np.asarray(
        np.exp(-0.5 * (dx * dx / vx + dy * dy / vy)) / (2.0 * math.pi * math.sqrt(vx * vy))
    )


@dataclass(frozen=True)
class Zones:
    """Where direct aftershocks fall: the ten clouds around one or more points near the parent."""

    weights: FloatArray
    """``(50, 10)``: share of each cloud, by magnitude bin."""
    points: FloatArray = field(default_factory=lambda: np.zeros((1, BINS, 2)))
    """``(points, 50, 2)``: where each point lies from the parent, in km."""
    chances: FloatArray = field(default_factory=lambda: np.ones(1))
    widen: tuple[float, float] = (0.0, 0.0)
    """Variance added to every cloud, east-west and north-south, in km²."""

    def _strips(self, x: FloatArray, y: FloatArray, b: IntArray, p: int) -> list[FloatArray]:
        return [
            in_lines(at + self.points[p, b, axis], np.sqrt(CLOUDS**2 + self.widen[axis]))
            for axis, at in enumerate((x, y))
        ]

    def cells(self, x: FloatArray, y: FloatArray, b: IntArray) -> FloatArray:
        """Share of each event's zone in each cell: ``(n, 25, 25)``."""
        out = np.zeros((x.size, ACROSS, ACROSS))
        for p, chance in enumerate(self.chances):
            across, up = self._strips(x, y, b, p)
            out += chance * np.einsum("nc,nci,ncj->nij", self.weights[b], across, up, optimize=True)
        return out

    def hits(
        self, x: FloatArray, y: FloatArray, b: IntArray, column: IntArray, row: IntArray
    ) -> tuple[FloatArray, FloatArray]:
        """Share of every event's zone inside the square, and in each of some cells."""
        inside, there = np.zeros(x.size), np.zeros((column.size, x.size))
        for p, chance in enumerate(self.chances):
            across, up = self._strips(x, y, b, p)
            each = chance * self.weights[b]
            inside += (each * across.sum(axis=2) * up.sum(axis=2)).sum(axis=1)
            for c in range(CLOUDS.size):
                there += (each[:, c, None] * across[:, c, column] * up[:, c, row]).T
        return inside, there

    def density(self, dx: FloatArray, dy: FloatArray, b: IntArray) -> FloatArray:
        """Share a km² at ``dx``, ``dy`` from events of bins ``b``."""
        out = np.zeros(np.broadcast(dx, b).shape)
        for p, chance in enumerate(self.chances):
            ex, ey = dx - self.points[p, b, 0], dy - self.points[p, b, 1]
            for c, v in enumerate((CLOUDS**2).tolist()):
                out += chance * self.weights[b, c] * normal(
                    ex, ey, v + self.widen[0], v + self.widen[1]
                )  # fmt: skip
        return out


def line_points(
    points: npt.ArrayLike, spacing: float, direction: float, sizes: FloatArray
) -> FloatArray:
    """``(points, 50, 2)``: places at multiples of ``spacing`` zone sizes along a direction."""
    steps = np.asarray(points, np.float64)[:, None] * spacing * sizes
    return np.asarray(steps[:, :, None] * along(direction), np.float64)


# ------------------------------------------------------------------------ laws, and a fast score
@dataclass(frozen=True)
class Law:
    """Events a day from aftershocks: ``each[bin] * Omori(age) * zone``."""

    background: float
    each: FloatArray
    delay: float
    power: float
    zones: Zones


def slot_means(age: FloatArray, delay: float, power: float, slots: int) -> FloatArray:
    """Mean of the delay density over each of the first slots from now, ``(events, slots)``."""
    left = (1.0 + (age[:, None] + EDGES[: slots + 1]) / delay) ** (1.0 - power)
    return np.asarray((left[:, :-1] - left[:, 1:]) / WIDTHS[:slots], np.float64)


def score_law(
    law: Law, catalogue: MapCatalogue, share: FloatArray | None,
    x: FloatArray | None = None, y: FloatArray | None = None,
) -> tuple[FloatArray, FloatArray, FloatArray]:  # fmt: skip
    """The fast route: the numbers of :func:`score_map` for a law, without the whole array.

    ``share`` is the background's share in the cell each test event fell in. Returned beside the
    scores: the whole rate in the slot and the aftershock rate in slot and cell, by test event.
    ``x`` and ``y`` are where the sources are, if not where they were recorded.
    """
    n, t, b = catalogue.training, catalogue.times, catalogue.bins
    spent, slot, column, row = slots_and_cells(t, catalogue.x, catalogue.y, n)
    inside, there = law.zones.hits(
        catalogue.x if x is None else x, catalogue.y if y is None else y, b, column, row
    )
    amount = law.each[b]
    whole, near, when = np.empty(slot.size), np.empty(slot.size), np.empty(slot.size)
    for i in range(slot.size):
        past, s = n + i, int(slot[i])
        mean = slot_means(t[past - 1] - t[:past], law.delay, law.power, s + 1)
        rate = law.background + (amount[:past] * inside[:past]) @ mean
        whole[i] = rate[s]
        near[i] = (amount[:past] * there[i, :past]) @ mean[:, s]
        when[i] = math.log(rate[s]) - float(rate @ spent[i, : s + 1])
    shares = np.zeros(slot.size) if share is None else share
    with np.errstate(divide="ignore"):
        where = np.log(law.background * shares + near) - np.log(whole)
    return np.column_stack((when, where)), whole, near


def still(catalogue: MapCatalogue, cells: FloatArray) -> FloatArray:
    """A still map's share in the cell each test event fell in."""
    n = catalogue.training
    return np.asarray(cells[cell_of(catalogue.x[n:]), cell_of(catalogue.y[n:])], np.float64)


# --------------------------------------------------------------- the truth and what can be known
def true_law(world: MapWorld, direction: int = 0, widen: tuple[float, float] | None = None) -> Law:
    weights = zone_weights(world.sizes, TAIL)
    spread = (world.error[0] ** 2, world.error[1] ** 2) if widen is None else widen
    zones = Zones(weights, widen=spread)
    if world.spacing:
        points = line_points(
            PLANTED_POINTS, world.spacing, math.pi * direction / DIRECTIONS, world.sizes
        )
        zones = Zones(weights, points, np.full(len(PLANTED_POINTS), 0.2), spread)
    return Law(BACKGROUND, productivity(BRANCHING, ALPHA), DELAY, POWER, zones)


def whole_clouds(at: FloatArray, widths: tuple[float, float]) -> FloatArray:
    """Normal clouds cut off at the edge and made whole, ``(clouds, 25, 25)``."""
    across, up = (in_lines(at[:, a], np.array([widths[a]]))[:, 0] for a in (0, 1))
    across, up = (s / s.sum(axis=1, keepdims=True) for s in (across, up))
    return np.asarray(across[:, :, None] * up[:, None, :], np.float64)


def true_map(catalogue: MapCatalogue) -> FloatArray:
    """Share of the background in each cell. In *moving*, over the long run."""
    world = catalogue.world
    if world.moves:
        strip = in_lines(MIDDLES, np.array([SPOT]))[:, 0]
        mean = (strip / strip.sum(axis=1, keepdims=True)).mean(axis=0)
        return np.asarray(EVEN_SHARE * EVEN + (1.0 - EVEN_SHARE) * np.outer(mean, mean))
    widths = (math.hypot(SPREAD, world.error[0]), math.hypot(SPREAD, world.error[1]))
    clouds = whole_clouds(catalogue.hidden.centres, widths)
    return np.asarray(EVEN_SHARE * EVEN + (1.0 - EVEN_SHARE) * clouds.mean(axis=0))


def _true_share(catalogue: MapCatalogue) -> FloatArray:
    if not catalogue.world.moves:
        return still(catalogue, true_map(catalogue))
    n, h = catalogue.training, catalogue.hidden
    spots = h.spots[np.searchsorted(h.jumps, catalogue.times[n:], side="right") - 1]
    clouds = whole_clouds(spots, (SPOT, SPOT))
    each = clouds[np.arange(spots.shape[0]), cell_of(catalogue.x[n:]), cell_of(catalogue.y[n:])]
    return np.asarray(EVEN_SHARE / ACROSS**2 + (1.0 - EVEN_SHARE) * each)


def map_ceiling(catalogue: MapCatalogue) -> FloatArray:
    """What the true law scores when it is told all there is. WHEN and WHERE, a row an event."""
    h = catalogue.hidden
    law = true_law(catalogue.world, h.direction)
    return score_law(law, catalogue, _true_share(catalogue), h.x, h.y)[0]


def point_rates(  # noqa: PLR0917 - a law and the columns of a catalogue
    law: Law, t: FloatArray, b: IntArray, x: FloatArray, y: FloatArray, events: range
) -> tuple[FloatArray, FloatArray]:
    """At some events: the aftershock rate a km² just before, and its integral over the square
    since the event before."""
    inside = law.zones.hits(x, y, b, np.zeros(0, np.int64), np.zeros(0, np.int64))[0]
    last = events.stop
    rate, whole = np.empty(len(events)), np.empty(len(events))
    amount = law.each[b] * inside
    for q, i in enumerate(events):
        if i == 0:
            rate[q] = whole[q] = 0.0
            continue
        age = t[i] - t[:i]
        left = (1.0 + age / law.delay) ** (1.0 - law.power)
        before = (1.0 + (t[i - 1] - t[:i]) / law.delay) ** (1.0 - law.power)
        whole[q] = amount[:i] @ (before - left)
        now = (law.power - 1.0) * left / (law.delay + age)
        rate[q] = (law.each[b[:i]] * now) @ law.zones.density(x[i] - x[:i], y[i] - y[:i], b[:i])
    assert last <= t.size
    return rate, whole


class Follower:
    """One cloud of the background that stays a while and jumps: the chances of its 625 places."""

    def __init__(self, stay: float, width: float, share: float) -> None:
        self.stay, self.share = stay, share
        strip = in_lines(MIDDLES, np.array([width]))[:, 0]
        mass = strip.sum(axis=1, keepdims=True)
        self.strip = strip / mass
        """``(places, strips)``: a cloud's share of each strip."""
        self.width, self.mass = width, mass[:, 0]
        self.chances = EVEN.copy()

    def _points(self, at: float) -> FloatArray:
        from_middles = np.exp(-0.5 * ((at - MIDDLES) / self.width) ** 2)
        return np.asarray(from_middles / (self.width * math.sqrt(2.0 * math.pi) * self.mass))

    def wait(self, days: float) -> FloatArray:
        """The chances after days without an event."""
        kept = math.exp(-days / self.stay)
        return np.asarray(kept * self.chances + (1.0 - kept) * EVEN)

    def in_cell(self, days: float, column: int, row: int) -> float:
        cloud = float(self.strip[:, column] @ self.wait(days) @ self.strip[:, row])
        return (1.0 - self.share) / ACROSS**2 + self.share * cloud

    def cells(self, days: float) -> FloatArray:
        clouds = self.strip.T @ self.wait(days) @ self.strip
        return np.asarray((1.0 - self.share) * EVEN + self.share * clouds)

    def saw(self, days: float, x: float, y: float, steady: float, triggered: float) -> float:
        """An event came after ``days``. Returns the map's density there, and updates the chances.

        ``steady`` is the background a day, ``triggered`` the aftershock rate a km² at that place.
        """
        chances = self.wait(days)
        each = np.outer(self._points(x), self._points(y))
        density = (1.0 - self.share) / SIDE**2 + self.share * each
        mean = float((chances * density).sum())
        chances *= triggered + steady * density
        self.chances = chances / chances.sum()
        return mean


def _limit_moving(catalogue: MapCatalogue) -> FloatArray:
    law, n = true_law(catalogue.world), catalogue.training
    t, x, y = catalogue.times, catalogue.x, catalogue.y
    rate, _ = point_rates(law, t, catalogue.bins, x, y, range(t.size))
    column, row, gap = cell_of(x), cell_of(y), np.diff(t, prepend=0.0)
    follower, share = Follower(STAY, SPOT, 1.0 - EVEN_SHARE), np.empty(t.size - n)
    for i in range(t.size):
        if i >= n:
            share[i - n] = follower.in_cell(gap[i], int(column[i]), int(row[i]))
        follower.saw(gap[i], x[i], y[i], BACKGROUND, rate[i])
    return score_law(law, catalogue, share)[0]


FORGOTTEN = 1e-12
"""A direction less likely than this is followed no further."""


def true_density(catalogue: MapCatalogue) -> FloatArray:
    """The still true map at the place of each event, a km²."""
    world, h = catalogue.world, catalogue.hidden
    vx, vy = (SPREAD**2 + e**2 for e in world.error)
    clouds = np.zeros(catalogue.x.size)
    for cx, cy in h.centres.tolist():
        mass = 1.0
        for c, v in ((cx, vx), (cy, vy)):
            mass *= float(ndtr((SIDE - c) / math.sqrt(v)) - ndtr(-c / math.sqrt(v)))
        clouds += normal(catalogue.x - cx, catalogue.y - cy, vx, vy) / mass
    return np.asarray(EVEN_SHARE / SIDE**2 + (1.0 - EVEN_SHARE) * clouds / h.centres.shape[0])


def _limit_stretched(catalogue: MapCatalogue, block: int = 50) -> FloatArray:
    n, t = catalogue.training, catalogue.times
    map_here, share = true_density(catalogue), _true_share(catalogue)
    gap = np.diff(t, prepend=0.0)
    log = np.zeros((t.size + 1, DIRECTIONS))  # before each event
    alive = list(range(DIRECTIONS))
    for start in range(0, t.size, block):
        some = range(start, min(start + block, t.size))
        gain = np.full((len(some), DIRECTIONS), -np.inf)
        for k in alive:
            law = true_law(catalogue.world, k)
            rate, whole = point_rates(law, t, catalogue.bins, catalogue.x, catalogue.y, some)
            gain[:, k] = np.log(BACKGROUND * map_here[some] + rate) - BACKGROUND * gap[some] - whole
        log[start + 1 : some.stop + 1] = log[start] + np.cumsum(gain, axis=0)
        if start < n:  # once scoring has begun nothing is dropped
            best = log[some.stop].max()
            alive = [k for k in alive if log[some.stop, k] - best > math.log(FORGOTTEN)]
            if len(alive) == 1:  # the direction is known: the rest is the true law
                return score_law(true_law(catalogue.world, alive[0]), catalogue, share)[0]
    weight = log[n:-1] - log[n:-1].max(axis=1, keepdims=True)
    parts = np.full((t.size - n, DIRECTIONS, 2), -1e9)
    for k in alive:
        parts[:, k] = score_law(true_law(catalogue.world, k), catalogue, share)[0]
    chance = np.exp(weight)
    chance /= chance.sum(axis=1, keepdims=True)
    when = np.log((chance * np.exp(parts[:, :, 0])).sum(axis=1))
    total = np.log((chance * np.exp(parts.sum(axis=2))).sum(axis=1))
    return np.column_stack((when, total - when))


def map_limit(catalogue: MapCatalogue) -> FloatArray:
    """What somebody who knows the law, and sees only the catalogue, can score.

    Exact in every world but *blurred*, where it is a lower bound.
    """
    world = catalogue.world
    if world.moves:
        return _limit_moving(catalogue)
    if world.spacing:
        return _limit_stretched(catalogue)
    law = true_law(world, widen=(2.0 * world.error[0] ** 2, 2.0 * world.error[1] ** 2))
    return score_law(law, catalogue, _true_share(catalogue))[0]


# What a model's author needs. The rest serves the command and the experiment.
__all__ = [
    "EDGES",
    "LABEL",
    "LINES",
    "MAP_WORLDS",
    "STATEMENT",
    "MapModel",
    "cloud_in_cells",
    "more_map_catalogues",
    "slots_and_cells",
]

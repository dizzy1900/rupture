"""Would ordinary aftershock clustering give "10 of 11 against 4 of 57"? SYNTHETIC only.

``experiments/_waveform-null/plan.md`` declared the worlds, the stand-in indices, the sizes, the
seeds and the marks before this code; ``formats.md`` beside it fixes the names and files::

    python -m rupture.pipelines.waveform_null time --work DIR
    python -m rupture.pipelines.waveform_null run --work DIR --seconds 540
    python -m rupture.pipelines.waveform_null check --work DIR --out FILE

``run`` exits 3 while batches remain and 4 at the ceiling. A finished batch is not made again, and
one made by other code, sizes or plan is refused. No figure of the result is printed here:
:mod:`rupture.pipelines.waveform_null_judge` reads the batches once all are there.

No earthquake row is read and no waveform is opened. Every index is a stand-in, not the published Q.
"""

from __future__ import annotations

import argparse
import functools
import json
import math
import sys
import time
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy import stats
from scipy.integrate import quad
from scipy.special import gammaincc
from shapely.geometry import Polygon

from rupture.adapters.forecasting import etas_batch as sim
from rupture.adapters.forecasting.grid import Lattice, build_lattice
from rupture.domain import Region
from rupture.domain.common import sha256_hex
from rupture.domain.region import TectonicSetting

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]
BoolArray = npt.NDArray[np.bool_]
Columns = dict[str, npt.NDArray[Any]]

SYNTHETIC = "SYNTHETIC. No earthquake row was read and no waveform was opened."
PLAN = Path(__file__).resolve().parents[3] / "experiments/_waveform-null"
SEED = 20270101
# streams of SeedSequence([SEED, cell, stream, batch, ...])
DRAW, SIMULATOR, SMALL, PAGE, OTHERS, STORED, CHECK, RESAMPLE = range(8)
TIMING_BATCH, CHECK_BATCH = 900, 901
CEILING_HOURS = 2.0

DAY = 86_400.0
END = 2700  # s: the first 45 minutes
DAYS = 10.0
REACH_KM = 50.0
MAGNITUDES = np.round(6.0 + 0.1 * np.arange(15), 1)
STEP = 0.05  # half a magnitude bin: "larger" is M1 + STEP, "at least as large" M1 - STEP
BELOW = 6.0  # small events reach down to M1 - BELOW
COUNTED = 3.5  # no count looks at events this far below M1, so they are drawn in a second part
BLOCK = 2**20
OTHER, FORESHOCK, EARLY = 0, 1, 2
LN10 = math.log(10.0)


@dataclass(frozen=True)
class Sizes:
    batch: int = 2000
    foreshocks: int = 800
    least: int = 6000
    most: int = 60_000
    others: int = 4000


SIZES = Sizes()


# --------------------------------------------------------------------------- the worlds
@dataclass(frozen=True)
class World:
    """A row of the plan's table. PG has no cascade: ``g0`` holds ``a``, ``m0`` the late limit."""

    name: str
    m0: float
    g0: float
    alpha: float
    c: float
    p: float
    tau: float | None
    d: float
    gamma: float
    rho: float
    beta: float
    m_top: float

    @property
    def cascade(self) -> bool:
        return self.name != "PG"

    @functools.cached_property
    def delay_integral(self) -> float:
        """Of ``(t + c)^(-p)``, tapered where the world is, over all time."""
        if self.tau is None:
            return float(self.c ** (1.0 - self.p) / (self.p - 1.0))
        tau, c, p = self.tau, self.c, self.p
        top = math.log(c + 60.0 * tau)
        value, _ = quad(
            lambda x: math.exp((1.0 - p) * x - (math.exp(x) - c) / tau),
            math.log(c), top, epsabs=0.0, epsrel=1e-12, limit=500,
        )  # fmt: skip
        return float(value)


def _generic() -> World:
    """CR78: branching ratio 0.80 under magnitudes capped at ``m0 + 6.45``."""
    beta, span = LN10, 6.45
    alpha = 0.78 * beta
    u = beta - alpha
    mean = beta / u * -math.expm1(-u * span)
    g0 = 0.80 * -math.expm1(-beta * span) / mean
    return World("CR78", 2.5, g0, alpha, 10**-2.52, 0.98, 10**3.57, 0.5, 1.2, 0.6, beta, 2.5 + span)


WORLDS = {
    w.name: w
    for w in (
        World("GA", 5.0, 0.3632, 0.942, 0.0408, 1.25, None, 141.0, 0.942, 0.95, 2.69, 8.5),
        World("GB", 5.1, 0.1909, 1.70, 0.0083, 1.06, None, 84.64, 1.00, 1.03, LN10, 8.5),
        World("GC", 5.5, 0.14902, 1.2652, 0.14099, 1.2062, None, 368.1, 0.0, 0.6021, LN10, 8.5),
        World("PG", 5.0, -2.09, 0.0, 0.018, 0.88, None, 1.0, 0.0, 1.0, LN10, 8.5),
        _generic(),
    )
}
SCATTER = {
    "GA": (0, 35, 71), "GB": (0, 35, 50, 71), "GC": (0, 35, 71), "PG": (0, 35, 50, 71),
    "CR78": (0, 35, 71),
}  # fmt: skip


@dataclass(frozen=True)
class Cell:
    number: int
    world: World
    s100: int

    @property
    def name(self) -> str:
        return f"{self.world.name}-{self.s100}"

    @property
    def s(self) -> float:
        return self.s100 / 100.0


CELLS = tuple(
    Cell(i, WORLDS[name], s)
    for i, (name, s) in enumerate((w, s) for w in SCATTER for s in SCATTER[w])
)


def generator(*key: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([SEED, *key]))


def draw_first(cell: Cell, n: int, rng: np.random.Generator) -> tuple[FloatArray, FloatArray]:
    """Magnitude and weight of ``n`` first earthquakes."""
    p = np.exp(-cell.world.beta * (MAGNITUDES - MAGNITUDES[0]))
    m1 = rng.choice(MAGNITUDES, n, p=p / p.sum())
    w = 10.0 ** (cell.s * rng.standard_normal(n))
    if cell.world.cascade:
        w = w / math.exp((cell.s * LN10) ** 2 / 2.0)
    return m1, np.asarray(w, dtype=np.float64)


# --------------------------------------------------------------------------- delays and magnitudes
def _stretch(world: World, days: FloatArray | float) -> FloatArray:
    """``(1 + u / c)^(1 - p) - 1``, exact for small ``u``."""
    return np.asarray(np.expm1((1.0 - world.p) * np.log1p(np.asarray(days) / world.c)))


def untapered_mass(world: World, days: FloatArray | float) -> FloatArray:
    """The integral of ``(t + c)^(-p)`` from 0 to ``days``."""
    return np.asarray(world.c ** (1.0 - world.p) / (1.0 - world.p) * _stretch(world, days))


def _unstretch(world: World, q: FloatArray) -> FloatArray:
    return np.asarray(world.c * np.expm1(np.log1p(q) / (1.0 - world.p)))


def _magnitudes(u: FloatArray, lo: FloatArray | float, hi: FloatArray | float, beta: float) -> Any:
    """Exponential between ``lo`` and ``hi``."""
    return lo - np.log1p(u * np.expm1(-beta * (np.asarray(hi) - lo))) / beta


# --------------------------------------------------------------------------- the simulator
@dataclass(frozen=True)
class Drawn:
    """Events of first earthquakes, in order of first earthquake and time. SYNTHETIC."""

    owner: IntArray
    t: FloatArray  # seconds
    mag: FloatArray
    dist: FloatArray  # km from the first earthquake; NaN where the world has no places
    generation: IntArray


SQUARE = ((-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5))


@functools.cache
def _lattice() -> Lattice:
    """A small grid that the simulator needs. Nothing is counted in it."""
    return build_lattice(
        Region(
            id="synthetic",
            name="synthetic",
            polygon=SQUARE,
            depth_min_km=0.0,
            depth_max_km=50.0,
            tectonic_setting=TectonicSetting.TRANSFORM,
            cell_size_deg=0.5,
            target_min_magnitude=5.0,
            magnitude_bin_width=0.1,
        )
    )


def law_of(world: World) -> sim.EtasLaw:
    """The world in the simulator's terms (plan, section 2)."""
    return sim.EtasLaw(
        k0=world.g0 * world.rho * world.d**world.rho / (math.pi * world.delay_integral),
        a=world.alpha + world.rho * world.gamma,
        c=world.c,
        omega=world.p - 1.0,
        tau=1e9 if world.tau is None else world.tau,
        d=world.d,
        gamma=world.gamma,
        rho=world.rho,
        beta=world.beta,
        mu=0.0,
        m0=world.m0,
        m_upper=world.m_top,
    )


def simulate(world: World, m1: FloatArray, w: FloatArray, seed: int, catalog: int) -> Drawn:
    """Ten days after each first earthquake: one problem, one catalogue, one source a case."""
    n = m1.size
    here = np.zeros(n)
    problem = sim.ContinuationProblem(
        law=law_of(world),
        sources=sim.ObservedSources(np.full(n, 1e-8), here, here, m1, w),
        issue_time=datetime(2000, 1, 1, tzinfo=UTC),
        horizon_days=DAYS,
        polygon_lat_lon=Polygon(SQUARE),
        area_km2=1.0,  # enters the background only, which is zero
        lattice=_lattice(),
        magnitude_edges=(world.m0,),
        magnitude_width=0.1,
    )
    result = sim.simulate_continuations(
        problem,
        n_catalogs=1,
        seed=seed,
        max_events_per_catalog=None,
        first_catalog=catalog,
        keep_events=True,
    )
    table = result.table
    if table is None or result.n_censored or result.non_finite_coordinates:
        msg = "the simulator did not return whole sequences"
        raise RuntimeError(msg)
    owner = _first_ancestor(table)
    # Every case sits at 0 N 0 E, where a degree is equally long both ways: planar distance is
    # the distance that the world's law is written in.
    degree = float(sim._km_per_degree_lon(np.zeros(1))[0])
    order = np.argsort(owner, kind="stable")  # the table is in order of time
    return Drawn(
        owner[order],
        DAY * table.time_days[order],
        table.magnitude[order],
        degree * np.hypot(table.latitude[order], table.longitude[order]),
        table.generation[order],
    )


def _first_ancestor(table: sim.EventTable) -> IntArray:
    order = np.argsort(table.event_id, kind="stable")
    ids = table.event_id[order]
    if np.any(ids[1:] == ids[:-1]):
        msg = "two events share an identity"
        raise RuntimeError(msg)
    owner = table.parent_source.copy()
    for g in range(2, int(table.generation.max(initial=1)) + 1):
        row = np.flatnonzero(table.generation == g)
        parent = order[np.searchsorted(ids, table.parent_event_id[row])]
        if not np.array_equal(table.event_id[parent], table.parent_event_id[row]):
            msg = "a parent is missing from the event table"
            raise RuntimeError(msg)
        owner[row] = owner[parent]
    return owner


def page_events(world: World, m1: FloatArray, w: FloatArray, rng: np.random.Generator) -> Drawn:
    """World PG: what may be counted or labelled. Early events of ``M1 - COUNTED`` and more, and
    events of 5.0 and more from 2,700 s on. The early events below are drawn in stage 2."""
    low, cut, top, beta = m1 - BELOW, m1 - COUNTED, world.m_top, world.beta
    early = _stretch(world, END / DAY)
    part = (
        np.expm1(-beta * (top - cut)) / np.expm1(-beta * (top - low)) * np.exp(-beta * (cut - low))
    )
    late = untapered_mass(world, DAYS) - untapered_mass(world, END / DAY)
    counts = (
        rng.poisson(w * 10.0 ** (world.g0 + BELOW) * untapered_mass(world, END / DAY) * part),
        rng.poisson(w * 10.0 ** (world.g0 + m1 - world.m0) * late),
    )
    columns = []
    for n, (q0, q1), floor in (
        (counts[0], (0.0, early), cut),
        (counts[1], (early, _stretch(world, DAYS)), np.full(m1.size, world.m0)),
    ):
        owner = np.repeat(np.arange(m1.size), n)
        t = DAY * _unstretch(world, q0 + rng.random(owner.size) * (q1 - q0))
        columns.append((owner, t, _magnitudes(rng.random(owner.size), floor[owner], top, beta)))
    first, second = columns
    np.clip(first[1], np.nextafter(0.0, 1.0), END, out=first[1])
    np.clip(second[1], np.nextafter(END, np.inf), DAYS * DAY, out=second[1])
    owner, t, mag = (np.concatenate(pair) for pair in zip(first, second, strict=True))
    order = np.lexsort((t, owner))
    nowhere = np.full(t.size, np.nan)
    return Drawn(owner[order], t[order], mag[order], nowhere, np.ones(t.size, dtype=np.int64))


def draw_batch(cell: Cell, batch: int, n: int) -> tuple[FloatArray, FloatArray, Drawn]:
    m1, w = draw_first(cell, n, generator(cell.number, DRAW, batch))
    if not cell.world.cascade:
        return m1, w, page_events(cell.world, m1, w, generator(cell.number, PAGE, batch))
    state = np.random.SeedSequence([SEED, cell.number, SIMULATOR, batch])
    seed = int(state.generate_state(1, np.uint64)[0])
    return m1, w, simulate(cell.world, m1, w, seed, batch)


def labels(
    m1: FloatArray,
    owner: IntArray,
    t: FloatArray,
    mag: FloatArray,
    dist: FloatArray,
    *,
    step: float,
) -> IntArray:
    """0 other, 1 foreshock case, 2 early follower. An event without a place is within reach."""
    large = mag >= m1[owner] + step
    near = ~(dist > REACH_KM)
    out = np.zeros(m1.size, dtype=np.int64)
    out[owner[large & near & (t > END) & (t <= DAYS * DAY)]] = FORESHOCK
    out[owner[large & (t <= END)]] = EARLY
    return out


# --------------------------------------------------------------------------- small events
@dataclass(frozen=True)
class Small:
    """The small events of one case in the first 2,700 s: who triggers them, and how many."""

    world: World
    m1: float
    parent_t: FloatArray  # s
    scale: FloatArray  # expected number from each parent at or above the law's own threshold
    low: float
    cut: float
    high: float

    @classmethod
    def of(cls, world: World, m1: float, w: float, t: FloatArray, mag: FloatArray) -> Small:
        """``t`` and ``mag`` are the case's stored events."""
        low = m1 - BELOW
        if not world.cascade:
            # PG: a Poisson number at or above M_low; what lies above the cut is already drawn.
            time_of, rate = np.zeros(1), np.array([w * 10.0 ** (world.g0 + BELOW)])
            scale = rate * untapered_mass(world, END / DAY)
            return cls(world, m1, time_of, scale, low, m1 - COUNTED, m1 - COUNTED)
        early = t < END
        time_of = np.concatenate([np.zeros(1), t[early]])
        kappa = world.g0 * np.exp(world.alpha * (np.append(m1, mag[early]) - world.m0))
        kappa[0] *= w
        left = untapered_mass(world, (END - time_of) / DAY) / world.delay_integral
        return cls(world, m1, time_of, kappa * left, low, min(m1 - COUNTED, world.m0), world.m0)

    def _band(self, lo: float, hi: float) -> float:
        """Events between two magnitudes for each one the scale counts."""
        world, beta = self.world, self.world.beta
        base = world.m0 if world.cascade else self.low
        part = math.exp(beta * (base - lo)) * -math.expm1(-beta * (hi - lo))
        return part / -math.expm1(-beta * (world.m_top - base))

    def draw(
        self, rng: np.random.Generator, lo: float, hi: float
    ) -> Iterator[tuple[FloatArray, FloatArray]]:
        """Times (s) and magnitudes, a block at a time."""
        if hi <= lo:
            return
        world = self.world
        reach = _stretch(world, (END - self.parent_t) / DAY)
        ends = np.concatenate([[0], np.cumsum(rng.poisson(self.scale * self._band(lo, hi)))])
        for start in range(0, int(ends[-1]), BLOCK):
            taken = np.diff(np.clip(ends, start, start + BLOCK))
            parent = np.repeat(np.arange(taken.size), taken)
            delay = _unstretch(world, rng.random(parent.size) * reach[parent])
            mag = _magnitudes(rng.random(parent.size), lo, hi, world.beta)
            if world.tau is not None:  # the taper, by thinning
                keep = rng.random(parent.size) < np.exp(-delay / world.tau)
                parent, delay, mag = parent[keep], delay[keep], mag[keep]
            t = self.parent_t[parent] + DAY * delay
            yield np.clip(t, np.nextafter(0.0, 1.0), END, out=t), mag

    def both(self, rng: np.random.Generator) -> tuple[FloatArray, FloatArray, Iterator[Any]]:
        """What counts can see, and then, lazily, all that lies below."""
        blocks = list(self.draw(rng, self.cut, self.high))
        t, mag = (np.concatenate([np.zeros(0), *(b[i] for b in blocks)]) for i in range(2))
        return t, mag, self.draw(rng, self.low, self.cut)


def small_generator(cell: Cell, batch: int, case: int) -> np.random.Generator:
    return generator(cell.number, SMALL, batch, case)


# --------------------------------------------------------------------------- the indices
def shape(x: FloatArray | float) -> FloatArray:
    """F of the plan: the envelope of one event, in units of its decay time."""
    return np.asarray(np.log10(x) - 3.5 * np.log10(np.asarray(x) + 0.43))


PEAK_AT = 0.172
F_MAX = float(shape(PEAK_AT))
COUNTS = ("n2", "n3", "nrec")
STORED_INDICES = (
    "Qs", "Qs_abs", "Qs_11", "Qs_58", "Qs_med", "Qs_all", *COUNTS, "negM1", "Qs_cat", "Qs_m50",
    "Qs_m60", "L",
)  # fmt: skip
SECONDS = np.arange(END + 1)
DEEPEST = 6.0  # the lowest floor of any index


def recorded(t: FloatArray, a: FloatArray) -> BoolArray:
    """What ``nrec`` counts: events above a level that falls with time."""
    return np.asarray(a >= -4.5 - 0.75 * np.log10(t / DAY))


@functools.cache
def _first_envelope(tau: float) -> tuple[FloatArray, FloatArray, FloatArray]:
    """By second: F (and so the first earthquake's envelope), the same with its peak held from
    the start (g0), and the largest F from there on."""
    f = np.full(END + 1, -np.inf)
    f[1:] = shape(SECONDS[1:] / tau)
    held = np.where(PEAK_AT * tau >= SECONDS, F_MAX, f)
    later = np.maximum.accumulate(f[:0:-1])[::-1]
    return f, held, later


def later_envelope(best: FloatArray, tau: float) -> FloatArray:
    """The largest envelope of all later events at each second, given the largest relative size
    that arrives in each. Left out is only what stays below the first earthquake's own envelope
    or below every floor, and so can never show."""
    f, _, later = _first_envelope(tau)
    level = max(-DEEPEST, float(f[1:].min()))
    at = np.flatnonzero(best > level - float(later[0]))
    at = at[at < END]
    need = np.searchsorted(-later, best[at] - level, side="left")  # lags at which it matters
    order = np.argsort(-need, kind="stable")
    at, need = at[order], need[order]
    # The few with a long reach go one by one, the many others together, a lag at a time.
    one_by_one = int(np.argmin(np.arange(at.size + 1) + np.append(need, 0)))
    out = np.full(END + 1, -np.inf)
    for second, lags in zip(at[:one_by_one].tolist(), need[:one_by_one].tolist(), strict=True):
        part = out[second + 1 : second + 1 + lags]
        np.maximum(part, best[second] + f[1 : part.size + 1], out=part)
    if one_by_one < at.size:
        rest = np.full(END + 1, -np.inf)
        rest[at[one_by_one:]] = best[at[one_by_one:]]
        for lag in range(1, int(need[one_by_one]) + 1):
            np.maximum(out[lag:], rest[: END + 1 - lag] + f[lag], out=out[lag:])
    return out


def plateau_and_peaks(
    envelope: FloatArray, tau: float, floor: float, second: IntArray, a: FloatArray, *,
    median: bool = False, every: bool = False,
) -> tuple[float, int]:  # fmt: skip
    """``L`` and the number of counted peaks among the events given."""
    first, held, _ = _first_envelope(tau)
    begin = END // 2 + 1 if median else math.ceil(10.0 * tau)
    tail = np.maximum(-floor, np.maximum(first[begin:], envelope[begin:]))
    level = float(np.median(tail) if median else tail.min()) + floor
    candidate = a > -2.0
    if not every:
        before = np.maximum(-floor, np.maximum(held[second], envelope[second]))
        candidate &= a + F_MAX >= before + 0.3
    return level, int(np.count_nonzero(candidate))


def quotient(level: float, peaks: int) -> float:
    return float(peaks * 10.0 ** (-2.0 * level))


def counts_of(t: FloatArray, a: FloatArray) -> dict[str, int]:
    return {
        "n2": int(np.count_nonzero(a > -2.0)),
        "n3": int(np.count_nonzero(a > -3.0)),
        "nrec": int(np.count_nonzero(recorded(t, a))),
    }


def _largest_by_second(t: FloatArray, a: FloatArray, best: FloatArray | None = None) -> FloatArray:
    if best is None:
        best = np.full(END + 1, -np.inf)
    np.maximum.at(best, np.ceil(t).astype(np.int64), a)
    return best


def indices(
    m1: float,
    t: FloatArray,
    a: FloatArray,
    lower: Iterable[tuple[FloatArray, FloatArray]] = (),
) -> tuple[dict[str, float], int]:
    """Every index of one case by the fast form, and how many events ``lower`` held.

    ``t`` and ``a`` (relative sizes) are the events that a count or a peak can see; ``lower``
    yields times and magnitudes of the rest, which only the envelope sees.
    """
    best, below = _largest_by_second(t, a), 0
    for when, mag in lower:
        _largest_by_second(when, mag - m1, best)
        below += when.size
    second = np.ceil(t).astype(np.int64)
    wide = later_envelope(best, 25.0)

    def q(envelope: FloatArray, floor: float, tau: float = 25.0, **how: bool) -> float:
        return quotient(*plateau_and_peaks(envelope, tau, floor, second, a, **how))

    level, peaks = plateau_and_peaks(wide, 25.0, 5.5, second, a)
    seen = recorded(t, a)
    listed = later_envelope(_largest_by_second(t[seen], a[seen]), 25.0)
    out: dict[str, float] = {
        "L": level,
        "Qs": quotient(level, peaks),
        "Qs_abs": q(wide, min(m1 - 1.0, 6.0)),
        "Qs_11": q(later_envelope(best, 11.0), 5.5, 11.0),
        "Qs_58": q(later_envelope(best, 58.0), 5.5, 58.0),
        "Qs_med": q(wide, 5.5, median=True),
        "Qs_all": q(wide, 5.5, every=True),
        "Qs_m50": q(wide, 5.0),
        "Qs_m60": q(wide, 6.0),
        "Qs_cat": quotient(*plateau_and_peaks(listed, 25.0, 5.5, second[seen], a[seen])),
        "negM1": -m1,
        **counts_of(t, a),
    }
    return out, below


def indices_directly(m1: float, t: FloatArray, a: FloatArray) -> dict[str, float]:
    """Section 3 of the plan as it is written, without a shortcut: slow, for the tests."""

    def stand_in(
        t: FloatArray, a: FloatArray, m: float, tau: float, *, med: bool = False, all_: bool = False
    ) -> tuple[float, int]:
        arrival = [math.ceil(x) for x in t]

        def h(i: int, when: int) -> float:
            late = when - arrival[i]
            return float(a[i] + shape(late / tau)) if late > 0 else -math.inf

        def first(when: int) -> float:
            return float(shape(when / tau))

        e = [
            max(-m, first(when), *(h(i, when) for i in range(len(arrival))))
            for when in range(1, END + 1)
        ]
        tail = e[1350:] if med else e[math.ceil(10 * tau) - 1 :]
        plateau = (float(np.median(tail)) if med else min(tail)) + m
        n = 0
        for i, when in enumerate(arrival):
            if not a[i] > -2.0:
                continue
            g0 = F_MAX if when <= 0.172 * tau else first(when)
            level = max(-m, g0, *(h(j, when) for j in range(len(arrival)) if arrival[j] < when))
            n += all_ or a[i] + F_MAX >= level + 0.3
        return plateau, n

    listed = np.array([y >= -4.5 - 0.75 * math.log10(x / DAY) for x, y in zip(t, a, strict=True)])
    listed = listed.astype(np.bool_)
    main = stand_in(t, a, 5.5, 25.0)
    return {
        "L": main[0],
        "Qs": quotient(*main),
        "Qs_abs": quotient(*stand_in(t, a, min(m1 - 1.0, 6.0), 25.0)),
        "Qs_11": quotient(*stand_in(t, a, 5.5, 11.0)),
        "Qs_58": quotient(*stand_in(t, a, 5.5, 58.0)),
        "Qs_med": quotient(*stand_in(t, a, 5.5, 25.0, med=True)),
        "Qs_all": quotient(*stand_in(t, a, 5.5, 25.0, all_=True)),
        "Qs_m50": quotient(*stand_in(t, a, 5.0, 25.0)),
        "Qs_m60": quotient(*stand_in(t, a, 6.0, 25.0)),
        "Qs_cat": quotient(*stand_in(t[listed], a[listed], 5.5, 25.0)),
        "negM1": -m1,
        "n2": sum(y > -2.0 for y in a),
        "n3": sum(y > -3.0 for y in a),
        "nrec": int(listed.sum()),
    }


# --------------------------------------------------------------------------- batches on disk
@functools.cache
def code_hash() -> str:
    return sha256_hex(b"".join(Path(str(f)).read_bytes() for f in (sim.__file__, __file__)))[:16]


def stamp() -> dict[str, Any]:
    """What every batch must share: the code, the plan and the sizes."""
    plan = b"".join((PLAN / name).read_bytes() for name in ("plan.md", "formats.md"))
    return {"code": code_hash(), "plan": sha256_hex(plan)[:16], "sizes": asdict(SIZES)}


def path_of(work: Path, stage: int, cell: Cell, batch: int) -> Path:
    return work / f"stage{stage}-{cell.name}-{batch:03d}.npz"


def save(path: Path, columns: Columns, seconds: float) -> None:
    meta = {"label": SYNTHETIC, "stamp": stamp(), "processor_seconds": seconds}
    partial = path.with_suffix(".part")
    with partial.open("wb") as file:
        np.savez(file, allow_pickle=False, meta=np.array(json.dumps(meta)), **columns)
    partial.rename(path)


def load(path: Path, *names: str) -> Columns:
    with np.load(path, allow_pickle=False) as file:
        if json.loads(str(file["meta"]))["stamp"] != stamp():
            msg = f"{path} was made by other code, sizes or plan; use another directory"
            raise RuntimeError(msg)
        return {n: file[n] for n in names or [k for k in file.files if k != "meta"]}


def spent_seconds(work: Path) -> float:
    total = 0.0
    for path in work.glob("stage?-*.npz"):
        with np.load(path, allow_pickle=False) as file:
            total += float(json.loads(str(file["meta"]))["processor_seconds"])
    return total


def column(work: Path, stage: int, cell: Cell, name: str) -> npt.NDArray[Any]:
    """One column of a cell over its batches, in order of case."""
    batches = len(batches_of(work, cell))
    return np.concatenate([load(path_of(work, stage, cell, b), name)[name] for b in range(batches)])


def batches_of(work: Path, cell: Cell) -> list[Path]:
    """The cell's stage 1 batches, from the first without a gap."""
    out: list[Path] = []
    while (path := path_of(work, 1, cell, len(out))).exists():
        out.append(path)
    return out


def enough(label: IntArray) -> bool:
    """The rule of the plan's section 5. It looks at labels only."""
    full = np.count_nonzero(label == FORESHOCK) >= SIZES.foreshocks and label.size >= SIZES.least
    return bool(full or label.size >= SIZES.most)


def chosen(cell: Cell, label: IntArray) -> BoolArray:
    """Which cases get an envelope: all but the others, and a seeded draw of those."""
    out = np.asarray(label != OTHER)
    others = np.flatnonzero(label == OTHER)
    if others.size > SIZES.others:
        others = generator(cell.number, OTHERS, 0).choice(others, SIZES.others, replace=False)
    out[others] = True
    return out


def first_stage(cell: Cell, batch: int) -> Columns:
    m1, w, drawn = draw_batch(cell, batch, SIZES.batch)
    events = (drawn.owner, drawn.t, drawn.mag, drawn.dist)
    # Kept on disk: the first 45 minutes, and later events large enough to change a label.
    keep = (drawn.t <= END) | (drawn.mag >= m1[drawn.owner] - STEP)
    return {
        "m1": m1,
        "w": w,
        "label": labels(m1, *events, step=STEP),
        "label_atleast": labels(m1, *events, step=-STEP),
        "n_late": np.bincount(drawn.owner[drawn.t > END], minlength=m1.size),
        "start": np.searchsorted(drawn.owner[keep], np.arange(m1.size + 1)),
        "t": drawn.t[keep],
        "mag": drawn.mag[keep],
        "dist": drawn.dist[keep],
    }


def second_stage(
    cell: Cell, batch: int, made: Columns, heavy: BoolArray
) -> tuple[Columns, FloatArray]:
    """Counts of every case, the other indices of the ``heavy`` ones, and seconds for each case."""
    n = made["m1"].size
    out: Columns = {k: np.full(n, np.nan) for k in STORED_INDICES}
    out |= {k: np.zeros(n, dtype=np.int64) for k in ("n_upper", "n_lower")}
    used = np.zeros(n)
    for i in range(n):
        began = time.process_time()
        (t, mag, _), m1 = case_events(made, i), float(made["m1"][i])
        small = Small.of(cell.world, m1, float(made["w"][i]), t, mag)
        ts, ms, lower = small.both(small_generator(cell, batch, i))
        early = t <= END
        when, a = np.concatenate([t[early], ts]), np.concatenate([mag[early], ms]) - m1
        found: Mapping[str, float] = {**counts_of(when, a), "negM1": -m1}
        if heavy[i]:
            found, out["n_lower"][i] = indices(m1, when, a, lower)
        for name, value in found.items():
            out[name][i] = value
        out["n_upper"][i] = ts.size if cell.world.cascade else when.size
        used[i] = time.process_time() - began
    return {**out, "has_index": heavy}, used


def case_events(made: Columns, i: int) -> tuple[FloatArray, FloatArray, FloatArray]:
    """Times, magnitudes and distances of a case's stored events."""
    part = slice(made["start"][i], made["start"][i + 1])
    return made["t"][part], made["mag"][part], made["dist"][part]


def all_small(cell: Cell, batch: int, i: int, made: Columns) -> tuple[FloatArray, FloatArray]:
    """The small events of a case again, all at once."""
    t, mag, _ = case_events(made, i)
    law = Small.of(cell.world, float(made["m1"][i]), float(made["w"][i]), t, mag)
    ts, ms, lower = law.both(small_generator(cell, batch, i))
    blocks = [(ts, ms), *lower]
    return np.concatenate([b[0] for b in blocks]), np.concatenate([b[1] for b in blocks])


def remaining(work: Path) -> Iterator[tuple[int, Cell, int]]:
    """(stage, cell, batch) of every batch still to make, each worked out when it is asked for."""
    for cell in CELLS:
        parts = [load(p, "label")["label"] for p in batches_of(work, cell)]
        while not parts or not enough(np.concatenate(parts)):
            yield 1, cell, len(parts)
            parts.append(load(path_of(work, 1, cell, len(parts)), "label")["label"])
        for batch in range(len(parts)):
            path = path_of(work, 2, cell, batch)
            if path.exists():
                load(path, "has_index")
            else:
                yield 2, cell, batch


def finished(work: Path) -> bool:
    return next(remaining(work), None) is None


def run(work: Path, seconds: float) -> int:
    """Make batches until the time is up: 0 when none is left, 3 when some are, 4 at the ceiling."""
    work.mkdir(parents=True, exist_ok=True)
    clock, spent = time.monotonic(), spent_seconds(work)
    for stage, cell, batch in remaining(work):
        if spent >= CEILING_HOURS * 3600.0:
            sys.stderr.write(f"SYNTHETIC: {spent:.0f} processor seconds: ceiling reached\n")
            return 4
        if time.monotonic() - clock > seconds:
            return 3
        began = time.process_time()
        if stage == 1:
            columns = first_stage(cell, batch)
        else:
            heavy = chosen(cell, column(work, 1, cell, "label"))
            part = slice(batch * SIZES.batch, (batch + 1) * SIZES.batch)
            columns, _ = second_stage(cell, batch, load(path_of(work, 1, cell, batch)), heavy[part])
        used = time.process_time() - began
        save(path_of(work, stage, cell, batch), columns, used)
        spent += used
        sys.stdout.write(f"SYNTHETIC stage {stage} {cell.name} batch {batch}: {used:.1f} s\n")
        sys.stdout.flush()
    return 0


def timing() -> dict[str, Any]:
    """One batch of every cell through both stages, never judged, and what the whole would take."""
    rows, total = [], 0.0
    for cell in CELLS:
        began = time.process_time()
        made = first_stage(cell, TIMING_BATCH)
        first = time.process_time() - began
        label = made["label"]
        _, used = second_stage(cell, TIMING_BATCH, made, np.ones(label.size, dtype=np.bool_))
        _, light = second_stage(cell, TIMING_BATCH, made, np.zeros(label.size, dtype=np.bool_))
        share = float(np.mean(label == FORESHOCK))
        need = max(SIZES.least, SIZES.foreshocks / share if share else SIZES.most)
        batches = math.ceil(min(need, SIZES.most) / SIZES.batch)
        seconds = batches * (first + float(light.sum()))
        for kind in (OTHER, FORESHOCK, EARLY):
            mine = label == kind
            many = batches * int(mine.sum())
            if kind == OTHER:
                many = min(many, SIZES.others)
            if mine.any():
                seconds += many * float(used[mine].mean())
        total += seconds
        row = {
            "cell": cell.name, "stage_1": first, "stage_2": float(used.sum()), "share": share,
            "batches": batches, "projected_seconds": seconds,
        }  # fmt: skip
        rows.append(row)
        sys.stdout.write(json.dumps(row) + "\n")
        sys.stdout.flush()
    return {
        "label": SYNTHETIC, "stamp": stamp(), "cells": rows, "projected_hours": total / 3600.0,
        "ceiling_hours": CEILING_HOURS,
    }  # fmt: skip


# --------------------------------------------------------------------------- marks K2 and K5
# What the formulas of the plan's section 2 give, written apart from everything above: only the
# parameters in WORLDS are shared.
def expected_share(w: World, days: FloatArray | float) -> FloatArray:
    """The share of all offspring born before ``days``."""
    u = np.asarray(days, dtype=np.float64)
    if w.tau is None:
        return np.asarray(1.0 - (1.0 + u / w.c) ** (1.0 - w.p))
    s = 1.0 - w.p
    return np.asarray(1.0 - gammaincc(s, (u + w.c) / w.tau) / gammaincc(s, w.c / w.tau))


def _expected_density(w: World) -> Callable[[float], float]:
    if w.tau is None:
        return lambda t: (w.p - 1.0) / w.c * (1.0 + t / w.c) ** (-w.p)
    s, tau = 1.0 - w.p, w.tau
    whole = math.exp(w.c / tau) * tau**s * math.gamma(s) * float(gammaincc(s, w.c / tau))
    return lambda t: (t + w.c) ** (-w.p) * math.exp(-t / tau) / whole


def expected_second(w: World) -> tuple[float, float]:
    """For each direct offspring that would come in all time: the mean number of events of the
    second generation within ten days, and the variance that a Poisson number of them adds."""
    span, density = w.m_top - w.m0, _expected_density(w)
    norm = 1.0 - math.exp(-w.beta * span)

    def moment(k: int) -> float:
        value, _ = quad(
            lambda x: w.beta * math.exp(-w.beta * x) * (w.g0 * math.exp(w.alpha * x)) ** k,
            0.0,
            span,
        )
        return float(value) / norm

    def pairs(k: int) -> float:
        value, _ = quad(
            lambda y: density(math.exp(y) - w.c)
            * math.exp(y)
            * float(expected_share(w, max(0.0, DAYS + w.c - math.exp(y)))) ** k,
            math.log(w.c), math.log(w.c + DAYS), epsrel=1e-10, limit=300,
        )  # fmt: skip
        return float(value)

    mean = moment(1) * pairs(1)
    return mean, mean + moment(2) * pairs(2)


def _z(found: float, expected: float, variance: float) -> dict[str, float]:
    return {"found": found, "expected": expected, "z": (found - expected) / math.sqrt(variance)}


def check_offspring(cell: Cell) -> dict[str, Any]:
    """Direct offspring, their share within 50 km and the second generation, in batches of their
    own: as many as bring the standard error of the second generation to a quarter of 5 %."""
    w = cell.world
    mean, variance = expected_second(w)
    direct = near = second = e_direct = e_near = v_near = e_all = 0.0
    batch = CHECK_BATCH
    while not e_all or math.sqrt(variance * e_all) / (mean * e_all) > 0.0125:
        m1, weight, drawn = draw_batch(cell, batch, SIZES.batch)
        kappa = weight * w.g0 * np.exp(w.alpha * (m1 - w.m0))
        reach = 1.0 - (1.0 + REACH_KM**2 / (w.d * np.exp(w.gamma * (m1 - w.m0)))) ** -w.rho
        child = drawn.generation == 1
        by_case = np.bincount(drawn.owner[child], minlength=m1.size)
        direct += float(by_case.sum())
        near += float(np.count_nonzero(drawn.dist[child] <= REACH_KM))
        second += float(np.count_nonzero(drawn.generation == 2))
        e_all += float(kappa.sum())
        e_direct += float(kappa.sum() * expected_share(w, DAYS))
        e_near += float(np.sum(by_case * reach))
        v_near += float(np.sum(by_case * reach * (1.0 - reach)))
        batch += 1
    return {
        "check_batches": batch - CHECK_BATCH,
        "direct": _z(direct, e_direct, e_direct),
        "within_50_km": _z(near, e_near, v_near),
        "second_generation": {
            **_z(second, mean * e_all, variance * e_all),
            "relative": second / (mean * e_all) - 1.0,
        },
    }


def births(w: World, days: FloatArray | float) -> Any:
    """PG: the integral of ``(t + c)^(-p)`` from 0."""
    return ((np.asarray(days) + w.c) ** (1 - w.p) - w.c ** (1 - w.p)) / (1 - w.p)


def check_small_number(work: Path, cell: Cell) -> dict[str, Any]:
    """The number of small events in the judged cases; in PG the later events too."""
    w, span = cell.world, END / DAY
    found = expected = late = e_late = 0.0
    for batch in range(len(batches_of(work, cell))):
        made = load(path_of(work, 1, cell, batch))
        done = load(path_of(work, 2, cell, batch), "n_upper", "n_lower", "has_index")
        m1, weight, has = made["m1"], made["w"], done["has_index"]
        if w.cascade:
            size = np.exp(w.beta * (w.m0 - (m1 - 6.0))) - 1.0
            size = size / (1.0 - math.exp(-w.beta * (w.m_top - w.m0)))
            early = made["t"] < END
            owner = np.repeat(np.arange(m1.size), np.diff(made["start"]))[early]
            later = np.exp(w.alpha * (made["mag"][early] - w.m0))
            later = later * expected_share(w, (END - made["t"][early]) / DAY)
            whole = weight * np.exp(w.alpha * (m1 - w.m0)) * expected_share(w, span)
            whole = whole + np.bincount(owner, weights=later, minlength=m1.size)
            expected += float(np.sum((w.g0 * whole * size)[has]))
            found += float((done["n_upper"] + done["n_lower"])[has].sum())
            continue
        # the upper part was drawn for every case, the rest for those with an index
        rate = weight * 10.0 ** (-2.09 + 6.0) * births(w, span)
        bottom, top = 10.0 ** -(m1 - 6.0), 10.0**-8.5
        above = (10.0 ** -(m1 - 3.5) - top) / (bottom - top)
        expected += float(np.sum(rate * np.where(has, 1.0, above)))
        found += float(done["n_upper"].sum() + done["n_lower"][has].sum())
        late += float(made["n_late"].sum())
        rate = weight * 10.0 ** (-2.09 + m1 - 5.0)
        e_late += float(np.sum(rate) * (births(w, DAYS) - births(w, span)))
    out = {"small_events": _z(found, expected, expected)}
    return out if w.cascade else {**out, "events_after_2700_s": _z(late, e_late, e_late)}


def check_small_laws(work: Path, cell: Cell, least: int = 200_000) -> dict[str, Any]:
    """Magnitudes and delays of the small events of the first cases, whatever their labels."""
    w, drawn = cell.world, 0
    made = load(path_of(work, 1, cell, 0))
    size_law: list[FloatArray] = []
    time_law: list[FloatArray] = []
    for i in range(made["m1"].size):
        if drawn > least:
            break
        m1, weight = float(made["m1"][i]), float(made["w"][i])
        t, mag, _ = case_events(made, i)
        ts, ms = all_small(cell, 0, i, made)
        if not w.cascade:
            ts, ms = np.append(ts, t[t <= END]), np.append(ms, mag[t <= END])
        drawn += ts.size
        low, high = m1 - 6.0, w.m0 if w.cascade else w.m_top
        scale = 1.0 - math.exp(-w.beta * (high - low))
        size_law.append((1.0 - np.exp(-w.beta * (ms - low))) / scale)
        if not w.cascade:
            time_law.append(births(w, ts / DAY) / births(w, END / DAY))
            continue
        born, whole = np.zeros(ts.size), 0.0
        parents = [
            (0.0, m1, weight),
            *((a, b, 1.0) for a, b in zip(t, mag, strict=True) if a < END),
        ]
        for a, b, c in parents:
            front = c * math.exp(w.alpha * (b - w.m0))
            born += front * expected_share(w, np.maximum(ts - a, 0.0) / DAY)
            whole += front * float(expected_share(w, (END - a) / DAY))
        time_law.append(born / whole)
    laws = {"p_small_magnitudes": size_law, "p_small_delays": time_law}
    return {k: float(stats.kstest(np.concatenate(v), "uniform").pvalue) for k, v in laws.items()}


def check_first(work: Path, cell: Cell) -> dict[str, Any]:
    """The drawn magnitudes and weights of the judged cases."""
    m1, w = column(work, 1, cell, "m1"), column(work, 1, cell, "w")
    beta = cell.world.beta
    weight = np.array([math.exp(-beta * 0.1 * k) for k in range(15)])
    seen = np.array([np.count_nonzero(np.abs(m1 - (6.0 + 0.1 * k)) < 1e-6) for k in range(15)])
    out: dict[str, Any] = {
        "p_m1": float(stats.chisquare(seen, seen.sum() * weight / weight.sum()).pvalue)
        if seen.sum() == m1.size
        else 0.0
    }
    shift = -(cell.s**2) * math.log(10.0) / 2.0 if cell.world.cascade else 0.0
    if cell.s == 0.0:
        out["p_w"] = float(np.all(w == 1.0))
    else:
        out["p_w"] = float(stats.kstest((np.log10(w) - shift) / cell.s, "norm").pvalue)
    return out


def mark_constants(work: Path) -> dict[str, Any]:
    """K2."""
    rows: dict[str, Any] = {}
    for cell in CELLS:
        row = check_first(work, cell) | check_small_number(work, cell)
        row |= check_small_laws(work, cell)
        if cell.world.cascade:
            row |= check_offspring(cell)
        second = row.get("second_generation", {"relative": 0.0})
        zs = [v["z"] for k, v in row.items() if isinstance(v, dict) and k != "second_generation"]
        ps = [v for k, v in row.items() if k.startswith("p_")]
        row["passed"] = bool(
            all(abs(z) < 4.0 for z in zs)
            and all(p >= 1e-4 for p in ps)
            and abs(second["relative"]) <= 0.05
        )
        rows[cell.name] = row
    return {"passed": all(r["passed"] for r in rows.values()), "cells": rows}


def store_cases(work: Path) -> None:
    """``k1_cases-<cell>.npz``: cases for the slow reference, one file a cell to spare the disk.

    Every event of the first 45 minutes, and the later ones that stage 1 kept.
    """
    for cell in CELLS:
        _store_cell(work, cell)


def _store_cell(work: Path, cell: Cell) -> None:
    table: dict[str, list[float]] = {k: [] for k in ("m1", "w", "label", *STORED_INDICES)}
    label, has = column(work, 1, cell, "label"), column(work, 2, cell, "has_index")
    rng = generator(cell.number, STORED, 0)
    picked: list[int] = []
    for kind, most in ((FORESHOCK, 20), (OTHER, 20), (EARLY, 10)):
        pool = np.flatnonzero((label == kind) & has)
        picked += np.sort(rng.choice(pool, min(most, pool.size), replace=False)).tolist()
    columns = {k: column(work, 1 if k in ("m1", "w", "label") else 2, cell, k) for k in table}
    for name, kept in table.items():
        kept.extend(columns[name][picked].tolist())
    events: dict[str, list[FloatArray]] = {"t": [], "mag": [], "dist_km": []}
    sizes = [0]
    made: Columns = {}
    before: int | None = None
    for case in picked:
        batch, i = divmod(case, SIZES.batch)
        if before != batch:
            made, before = load(path_of(work, 1, cell, batch)), batch
        (t, mag, dist), (ts, ms) = case_events(made, i), all_small(cell, batch, i, made)
        t, mag = np.append(t, ts), np.append(mag, ms)
        dist = np.append(dist, np.full(ts.size, np.nan))
        order = np.argsort(t, kind="stable")
        for name, values in (("t", t), ("mag", mag), ("dist_km", dist)):
            events[name].append(values[order])
        sizes.append(t.size)
    packed: Columns = {k: np.array(v) for k, v in table.items()}
    packed |= {"label": packed["label"].astype(np.int64)}
    packed |= {k: np.concatenate(v) if v else np.zeros(0) for k, v in events.items()}
    partial = work / f"k1_cases-{cell.name}.part"
    with partial.open("wb") as file:
        np.savez_compressed(
            file,
            allow_pickle=False,
            cell=np.full(len(picked), cell.number),
            case=np.array(picked),
            start=np.cumsum(sizes),
            **packed,
        )
    partial.rename(work / f"k1_cases-{cell.name}.npz")


def check(work: Path) -> dict[str, Any]:
    from rupture.pipelines.waveform_null_judge import mark_formula  # noqa: PLC0415

    if not finished(work):
        msg = "the programme is not finished"
        raise RuntimeError(msg)
    store_cases(work)
    return {
        "label": SYNTHETIC,
        "stamp": stamp(),
        "K2": mark_constants(work),
        "K5": mark_formula(work),
    }


# --------------------------------------------------------------------------- command line
def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SYNTHETIC: the waveform index's clustering null")
    parser.add_argument("step", choices=("time", "run", "check"))
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--seconds", type=float, default=540.0)
    args = parser.parse_args(argv)
    if args.step == "run":
        return run(args.work, args.seconds)
    if args.step == "time":
        args.work.mkdir(parents=True, exist_ok=True)
        text = json.dumps(timing(), indent=1) + "\n"
        (args.work / "timing.json").write_text(text, encoding="utf-8")
        sys.stdout.write(text)
        return 0
    if args.out is None:
        parser.error("check needs --out")
    args.out.write_text(json.dumps(check(args.work), indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

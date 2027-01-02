"""Is there a trustworthy test of the aftershock table's chance of an equal or larger earthquake?

**SYNTHETIC only.** ``experiments/_larger-aftershock-chance/plan.md`` declared the reference, the
worlds, the four tests, the seeds and the marks before this code; the constants repeat it. No
earthquake data is read and there is no option that names any. The marks are applied by
:mod:`~rupture.pipelines.larger_aftershock_chance_judge`, never here::

    python -m rupture.pipelines.larger_aftershock_chance fixed       # values two programs compare
    python -m rupture.pipelines.larger_aftershock_chance reference --out FILE
    python -m rupture.pipelines.larger_aftershock_chance calibrate --out experiments/.../rates.json
    python -m rupture.pipelines.larger_aftershock_chance run --seeds rehearsal --out DIR
    python -m rupture.pipelines.larger_aftershock_chance combine --units DIR --out FILE

``run`` writes one file for each world and size, whole or not at all, and passes over a finished
one; it refuses one made by other code, seeds or repetitions. Exit 2 if something is refused.

**How the null draws of T3 and T4 are made cheap.** Given its zone's latent normal ``U``, a case
succeeds with a chance that depends only on its region, its magnitude and the tie. That chance is
tabulated on a fine grid of ``U`` (:meth:`Table.latent`), and a case's success is one uniform
number against it. The law is the one of plan section 4 with the case's own normal averaged out;
:func:`null_counts_plainly` does without the grid, and a test holds the two together.
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import json
import math
import os
import sys
import time
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy.interpolate import CubicSpline
from scipy.special import ndtr, ndtri

from rupture.services.aftershock.generic import GENERIC_RJ, omori_integral

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]
BoolArray = npt.NDArray[np.bool_]

# ---------------------------------------------------------------- declared in the plan; do not edit
REGION_WEIGHTS: dict[str, int] = {
    "ANSR-ABSLDEC": 40,
    "ANSR-ABSLOCB": 31,
    "ANSR-ABSLSHC": 9,
    "ANSR-DEEPCON": 86,
    "ANSR-HOTSPOT": 3,
    "ANSR-OCEANBD": 74,
    "ANSR-SHALCON": 40,
    "SCR-GENERIC": 5,
    "SOR-GENERIC": 3,
    "SZ-GENERIC": 935,
    "SZ-INLBACK": 29,
    "SZ-ONSHORE": 225,
    "SZ-OUTERTR": 142,
}
"""Sequences a region has in Table 2 of Page et al. (2016): the mix the zones are drawn from."""
REGIONS = tuple(REGION_WEIGHTS)
WINDOW_DAYS = 10.0
FOLLOWED_DAYS = 90.0
"""How long a spontaneous earthquake of K has followers; also the blocking time."""
ZONES = 50
CELLS_A_ZONE = 20
SIZES = (250, 500, 1000)
TIES = (0.0, 0.25, 0.5, 0.75, 1.0)
DRAWS = 999
LEVEL = 0.025
STRICTLY_LARGER = 10.0**-0.1
"""The rate of strictly larger earthquakes over that of equal or larger ones, in tenths."""
SPAN_DAYS = 4018.0
BEFORE_DAYS = 100.0
DEEP_SHARE = 0.15
MOVED = ((-1, 0.15), (0, 0.70), (1, 0.15))
"""World D: by how many tenths a printed magnitude moves, and how often."""
BASES = {"rehearsal": 777, "judged": 20270102}
REHEARSAL_REPETITIONS = 100
CALIBRATION_ROUNDS = 3
CALIBRATION_CATALOGUES = 200
FACTORS = (1.41, 2.0, 3.0)
TESTS = ("T1", "T2", "T3", "T4")

# ---------------------------------------------------------------- how it is computed
A_GRID: FloatArray = np.arange(-450, -49, dtype=np.float64) / 100.0
TAIL = 0.0001
LOWEST, HIGHEST = 59, 95
"""Magnitudes are whole tenths. A mainshock of D may be 5.9, and may be read as 9.5."""
MAGNITUDES = HIGHEST - LOWEST + 1
KINDS = len(REGIONS) * MAGNITUDES
"""A kind is a region and a magnitude: everything the table's chance depends on."""
NODE_STEP = 0.002
NODE_END = 6.0
NODES = round(2 * NODE_END / NODE_STEP) + 1
TIE_TOLERANCE = 1e-9
"""Two statistics closer than this count as equal, so that rounding cannot break a tie."""

FILE = Path(__file__)
MODULES = (FILE, FILE.with_name("larger_aftershock_chance_judge.py"))
ROOT = FILE.parents[3]
RATES = ROOT / "experiments/_larger-aftershock-chance/rates.json"


class RefusedError(RuntimeError):
    """What was asked for is not allowed, or not with what is on disk."""


# ---------------------------------------------------------------- the reference, plan section 2
def dropped(weights: FloatArray) -> FloatArray:
    """The software's dropping of the smallest weights, step by step as RJ_AftershockModel does."""
    ascending = np.sort(weights).tolist()
    tail_weight, max_tail, k = ascending[0], 0.0, 1
    while k < len(ascending) and tail_weight <= TAIL:
        if ascending[k] > ascending[k - 1]:
            max_tail = ascending[k - 1]
        tail_weight += ascending[k]
        k += 1
    kept: FloatArray = np.where(weights > max_tail, weights, 0.0)
    return np.asarray(kept / kept.sum())


def weights(region: str, magnitude: float, *, cut: float = -0.5, drop: bool = True) -> FloatArray:
    """The weight of each ``a`` of :data:`A_GRID`. ``cut`` and ``drop`` are for section 2's asides
    on where the Gaussian stops; the reference leaves both alone."""
    row = GENERIC_RJ[region]
    sigma = row.a_sigma_for(magnitude)
    w = np.exp(-((A_GRID - row.a_mean) ** 2) / (2.0 * sigma**2))
    w = np.where(A_GRID - cut > 1e-9, 0.0, w)
    w = w / w.sum()
    return dropped(w) if drop else np.asarray(w)


def lam(
    region: str, a: FloatArray | float, start: float = 0.0, end: float = WINDOW_DAYS
) -> FloatArray:
    """Mean number of followers of the mainshock's size or larger, ``N(a)``, in the window."""
    row = GENERIC_RJ[region]
    return np.asarray(
        10.0 ** np.asarray(a) * omori_integral(row.p_value, row.c_value_days, start, end)
    )


def p(region: str, magnitude: float) -> float:
    """The reference: the software's chance of one or more, averaged over ``a``."""
    return float(np.sum(weights(region, magnitude) * -np.expm1(-lam(region, A_GRID))))


def tilted(w: FloatArray, rate: FloatArray, share: float = STRICTLY_LARGER) -> FloatArray:
    """Weights before the selection that leaves ``w``: a sequence of mean ``rate`` was kept with
    chance ``exp(-share * rate)``, so what was there is ``w`` over that."""
    t = w * np.exp(share * rate)
    return np.asarray(t / t.sum())


def corrected_weights(region: str, magnitude: float) -> FloatArray:
    """World C's weights."""
    return tilted(weights(region, magnitude), lam(region, A_GRID))


def corrected_p(region: str, magnitude: float) -> float:
    """World C's true chance."""
    chance = -np.expm1(-lam(region, A_GRID))
    return float(np.sum(corrected_weights(region, magnitude) * chance))


def shifts(w: FloatArray, rate: FloatArray, factor: float) -> FloatArray:
    """For each row of ``w`` and ``rate``, the shift of every ``a`` that multiplies the mean chance
    by ``factor``, by bisection until the bracket is under 1e-12."""
    target = factor * np.sum(w * -np.expm1(-rate), axis=1)
    lo, hi = np.zeros(len(w)), np.full(len(w), 4.0)
    while float(np.max(hi - lo)) > 1e-12:
        mid = (lo + hi) / 2.0
        short = np.sum(w * -np.expm1(-rate * 10.0 ** mid[:, None]), axis=1) < target
        lo, hi = np.where(short, mid, lo), np.where(short, hi, mid)
    return np.asarray((lo + hi) / 2.0)


# ---------------------------------------------------------------- the reference, tabulated by kind
def kind_of(region: IntArray, tenths: IntArray) -> IntArray:
    return np.asarray(region * MAGNITUDES + (tenths - LOWEST), dtype=np.int64)


@dataclass(slots=True)
class Table:
    """One reading of the table, the printed or the corrected: weights and chances of each kind."""

    w: FloatArray
    """``[kind, a]``"""
    rate: FloatArray
    """``lambda(a)`` for ten days, ``[kind, a]``"""
    chance: FloatArray = field(init=False)
    """The reference chance of each kind."""
    cumulative: FloatArray = field(init=False)
    _flat: FloatArray = field(init=False)
    _latent: dict[float, npt.NDArray[np.float32]] = field(init=False, default_factory=dict)
    _filled: dict[float, BoolArray] = field(init=False, default_factory=dict)

    def __post_init__(self) -> None:
        self.chance = np.sum(self.w * -np.expm1(-self.rate), axis=1)
        c = np.cumsum(self.w, axis=1)
        self.cumulative = c / c[:, -1:]
        self._flat = (self.cumulative + np.arange(len(c))[:, None]).ravel()

    def index_of_a(self, kind: IntArray, z: FloatArray) -> IntArray:
        """The smallest grid value of ``a`` whose cumulative weight reaches ``Phi(z)``. All kinds
        are searched at once by giving each its own unit interval."""
        found = np.searchsorted(self._flat, ndtr(z) + kind, side="left")
        return np.asarray(np.clip(found - kind * len(A_GRID), 0, len(A_GRID) - 1))

    def chance_given(self, kind: int, tie: float, latent: FloatArray) -> FloatArray:
        """A case's chance given its zone's normal, with its own normal averaged out: exact."""
        succeeds = -np.expm1(-self.rate[kind])
        if tie == 0.0:
            return np.full(np.shape(latent), self.chance[kind])
        if tie == 1.0:
            at = np.searchsorted(self.cumulative[kind], ndtr(latent), side="left")
            return np.asarray(succeeds[np.minimum(at, len(A_GRID) - 1)])
        edge = ndtri(self.cumulative[kind])
        below = ndtr((edge - math.sqrt(tie) * np.asarray(latent)[..., None]) / math.sqrt(1.0 - tie))
        return np.asarray(np.diff(below, axis=-1, prepend=0.0) @ succeeds)

    def latent(self, tie: float, kinds: IntArray) -> npt.NDArray[np.float32]:
        """:meth:`chance_given` at every node, ``[kind, node]``; rows are made when first needed.

        For a tie below one it is smooth in ``U``, so it is computed every 0.05 and carried to the
        nodes by a cubic spline. At a full tie it is a staircase and is computed at every node.
        """
        if tie not in self._latent:
            self._latent[tie] = np.zeros((len(self.w), NODES), dtype=np.float32)
            self._filled[tie] = np.zeros(len(self.w), dtype=np.bool_)
        held, filled = self._latent[tie], self._filled[tie]
        nodes = np.linspace(-NODE_END, NODE_END, NODES)
        knots = np.linspace(-NODE_END, NODE_END, 241)
        for kind in kinds[~filled[kinds]].tolist():
            if tie in {0.0, 1.0}:
                held[kind] = self.chance_given(kind, tie, nodes)
            else:
                held[kind] = CubicSpline(knots, self.chance_given(kind, tie, knots))(nodes)
            filled[kind] = True
        return held


@functools.cache
def table(reference: str) -> Table:
    """``printed`` is the software's prior; ``corrected`` is world C's."""
    printed = [weights(r, m / 10.0) for r in REGIONS for m in range(LOWEST, HIGHEST + 1)]
    rate = np.repeat([lam(r, A_GRID) for r in REGIONS], MAGNITUDES, axis=0)
    if reference == "printed":
        return Table(np.array(printed), rate)
    return Table(np.array([tilted(w, x) for w, x in zip(printed, rate, strict=True)]), rate)


@functools.cache
def shift_of(factor: float) -> FloatArray:
    """The shift of each kind for a table low by ``factor``."""
    t = table("printed")
    return shifts(t.w, t.rate, factor)


# ---------------------------------------------------------------- the worlds, plan section 4
@dataclass(frozen=True, slots=True)
class World:
    """One line of the plan's table of worlds."""

    name: str
    kind: str
    tie: float = 0.0
    factor: float = 1.0
    corrected: bool = False
    revised: bool = False
    steeper: bool = False
    split: bool = False
    catalogue: bool = False
    repetitions: int = 1000

    @property
    def references(self) -> tuple[str, ...]:
        return ("printed", "corrected") if self.corrected else ("printed",)


WORLDS: dict[str, World] = {
    w.name: w
    for w in (
        World("A", "right", repetitions=3000),
        World("B25", "right", tie=0.25, repetitions=3000),
        World("B50", "right", tie=0.5, repetitions=3000),
        World("B100", "right", tie=1.0, repetitions=3000),
        World("C", "right", corrected=True, repetitions=3000),
        World("C50", "right", tie=0.5, corrected=True, repetitions=3000),
        World("D", "nuisance", revised=True),
        World("F141", "wrong", factor=1.41),
        World("F2", "wrong", factor=2.0, repetitions=2000),
        World("F3", "wrong", factor=3.0),
        World("G141", "wrong", tie=0.5, factor=1.41),
        World("G2", "wrong", tie=0.5, factor=2.0, repetitions=2000),
        World("G3", "wrong", tie=0.5, factor=3.0),
        World("G2full", "reported", tie=1.0, factor=2.0),
        World("E", "reported", steeper=True),
        World("Z50", "nuisance", tie=0.5, split=True),
        World("Z100", "nuisance", tie=1.0, split=True),
        World("K", "nuisance", catalogue=True),
        World("K50", "nuisance", tie=0.5, catalogue=True),
        World("K2", "reported", factor=2.0, catalogue=True),
    )
}
"""In the plan's order. A world's index for the seeds is its place here, counted from 0."""


@dataclass(frozen=True, slots=True)
class Cases:
    """What a test is told of one repetition, one entry for each case, in the order they come."""

    zone: IntArray
    region: IntArray
    tenths: IntArray
    """The printed magnitude in whole tenths, so that equal means equal."""
    success: BoolArray

    @property
    def magnitude(self) -> FloatArray:
        return self.tenths / 10.0

    def chance(self, reference: str) -> FloatArray:
        return np.asarray(table(reference).chance[kind_of(self.region, self.tenths)])


def magnitude_law(lowest: int) -> tuple[IntArray, FloatArray]:
    """Magnitudes in tenths up to 9.4 and their cumulative chances, ``P(M)`` as ``10 ** -M``."""
    tenths = np.arange(lowest, 95, dtype=np.int64)
    c = np.cumsum(10.0 ** (-(tenths - lowest) / 10.0))
    return tenths, c / c[-1]


def magnitudes(n: int, rng: np.random.Generator, lowest: int = 60) -> IntArray:
    tenths, c = magnitude_law(lowest)
    return np.asarray(tenths[np.searchsorted(c, rng.random(n), side="right")])


def zone_shares() -> FloatArray:
    share = 1.0 / (np.arange(1, ZONES + 1) + 4.0)
    return np.asarray(share / share.sum())


def zone_regions(rng: np.random.Generator) -> IntArray:
    """One region for each zone, drawn anew in every repetition."""
    mix = np.array(list(REGION_WEIGHTS.values()), dtype=np.float64)
    return np.asarray(rng.choice(len(REGIONS), size=ZONES, p=mix / mix.sum()), dtype=np.int64)


def productivity(
    w: World, kind: IntArray, zone: IntArray, rng: np.random.Generator
) -> tuple[FloatArray, FloatArray]:
    """Each case's ``a``, shift included, and its ``lambda(a)`` for ten days."""
    t = table("corrected" if w.corrected else "printed")
    shared = rng.standard_normal(ZONES)
    z = math.sqrt(w.tie) * shared[zone] + math.sqrt(1.0 - w.tie) * rng.standard_normal(len(kind))
    at = t.index_of_a(kind, z)
    shift = shift_of(w.factor)[kind] if w.factor != 1.0 else np.zeros(len(kind))
    return np.asarray(A_GRID[at] + shift), np.asarray(t.rate[kind, at] * 10.0**shift)


def read_as_large(mainshock_moved: IntArray) -> FloatArray:
    """World D: followers that *read* as large as the mainshock reads, over those that are as large.

    A follower lies ``j >= -2`` tenths from the mainshock with ``P(j or more) = 10 ** -((j + 2) /
    10)`` and there are ``10 ** 0.2`` times as many from 0.2 below. It counts if ``j`` plus its own
    move reaches the mainshock's move, which is never more than 2. Thinning a Poisson number leaves
    a Poisson number, so this share of the mean is the whole effect.
    """
    return np.asarray(
        sum(often * 10.0 ** (-(mainshock_moved - own) / 10.0) for own, often in MOVED)
    )


def draw_cases(w: World, size: int, rng: np.random.Generator) -> Cases:
    """One repetition of every world but the catalogues."""
    regions = zone_regions(rng)
    zone = np.searchsorted(np.cumsum(zone_shares())[:-1], rng.random(size), side="right")
    region = regions[zone]
    if w.revised:
        true, moved = _read_six_or_more(size, rng)
    else:
        true, moved = magnitudes(size, rng), np.zeros(size, dtype=np.int64)
    _, rate = productivity(w, kind_of(region, true), zone, rng)
    if w.revised:
        rate = rate * read_as_large(moved)
    if w.steeper:
        rate = rate * 10.0 ** (0.1 * (true / 10.0 - 5.0))
    success = rng.random(size) < -np.expm1(-rate)
    told = 2 * zone + rng.integers(0, 2, size) if w.split else zone
    return Cases(np.asarray(told, dtype=np.int64), region, true + moved, success)


def _read_six_or_more(n: int, rng: np.random.Generator) -> tuple[IntArray, IntArray]:
    """World D's mainshocks, drawn from 5.9 up until ``n`` of them read 6.0 or more."""
    true = np.empty(0, dtype=np.int64)
    moved = np.empty(0, dtype=np.int64)
    while len(true) < n:
        m = magnitudes(2 * n, rng, lowest=59)
        u = rng.random(2 * n)
        d = (u >= MOVED[0][1]).astype(np.int64) + (u >= MOVED[0][1] + MOVED[1][1]) - 1
        reads = m + d >= 60
        true, moved = np.append(true, m[reads]), np.append(moved, d[reads])
    return true[:n], moved[:n]


@dataclass(frozen=True, slots=True)
class Catalogue:
    """Made-up earthquakes of 6.0 or more: where (a cell), when (days), how large, and if deep."""

    cell: IntArray
    time: FloatArray
    tenths: IntArray
    deep: BoolArray


def apply_rule(c: Catalogue, end: float = SPAN_DAYS) -> tuple[IntArray, BoolArray]:
    """Plan section 3 where place is a cell: which entries are cases, by time, and which succeed.

    A case is shallow, lies in ``[0, end - 10)``, and has no earthquake of any size in its cell in
    the 90 days before. It succeeds if one as large or larger follows in its cell within ten days.
    """
    listed = np.flatnonzero(~c.deep)
    listed = listed[np.lexsort((c.time[listed], c.cell[listed]))]
    cell, when, size = c.cell[listed], c.time[listed], c.tenths[listed]
    if not len(listed):
        return listed, np.zeros(0, dtype=np.bool_)
    blocked = np.zeros(len(listed), dtype=np.bool_)
    blocked[1:] = (cell[1:] == cell[:-1]) & (when[1:] - when[:-1] <= FOLLOWED_DAYS)
    is_case = ~blocked & (when >= 0.0) & (when < end - WINDOW_DAYS)
    at = np.flatnonzero(is_case)
    # one line for all cells, each further from the next than any window is long
    line = cell * (end + BEFORE_DAYS + 1000.0) + when
    last = np.searchsorted(line, line[at] + WINDOW_DAYS, side="right")
    success = np.array(
        [bool(np.any(size[i + 1 : j] >= size[i])) for i, j in zip(at, last, strict=True)],
        dtype=np.bool_,
    )
    by_time = np.argsort(when[at], kind="stable")
    return listed[at][by_time], success[by_time]


def decay_times(region: IntArray, rng: np.random.Generator) -> FloatArray:
    """Days after the mainshock, drawn from each region's decay law cut at 90 days."""
    u = rng.random(len(region))
    out = np.empty(len(region))
    for r in np.unique(region).tolist():
        row, here = GENERIC_RJ[REGIONS[r]], region == r
        lo, hi, q = row.c_value_days, row.c_value_days + FOLLOWED_DAYS, 1.0 - row.p_value
        if abs(q) < 1e-6:
            out[here] = lo * (hi / lo) ** u[here] - lo
        else:
            out[here] = (lo**q + u[here] * (hi**q - lo**q)) ** (1.0 / q) - lo
    return out


def draw_catalogue(w: World, rate: float, rng: np.random.Generator) -> tuple[Catalogue, IntArray]:
    """World K before the rule, and the region of each zone. ``rate`` is spontaneous earthquakes a
    day in all. A follower's magnitude has no upper end, as the table's mean number has none."""
    regions = zone_regions(rng)
    n = int(rng.poisson(rate * (SPAN_DAYS + BEFORE_DAYS)))
    when = rng.uniform(-BEFORE_DAYS, SPAN_DAYS, n)
    zone = np.searchsorted(np.cumsum(zone_shares())[:-1], rng.random(n), side="right")
    cell = zone * CELLS_A_ZONE + rng.integers(0, CELLS_A_ZONE, n)
    size = magnitudes(n, rng)
    region = regions[zone]
    a, _ = productivity(w, kind_of(region, size), zone, rng)
    decay = np.array(
        [
            omori_integral(GENERIC_RJ[r].p_value, GENERIC_RJ[r].c_value_days, 0.0, FOLLOWED_DAYS)
            for r in REGIONS
        ]
    )
    followers = rng.poisson(10.0 ** (a + (size - 60) / 10.0) * decay[region])
    deep = rng.random(n) < DEEP_SHARE
    parent = np.repeat(np.arange(n), followers)
    larger_by = np.floor(-10.0 * np.log10(1.0 - rng.random(len(parent)))).astype(np.int64)
    after = when[parent] + decay_times(region[parent], rng)
    inside = after < SPAN_DAYS
    made = Catalogue(
        np.append(cell, cell[parent][inside]),
        np.append(when, after[inside]),
        np.append(size, 60 + larger_by[inside]),
        np.append(deep, deep[parent][inside]),
    )
    return made, regions


def draw(w: World, size: int, rng: np.random.Generator, rate: float | None = None) -> Cases:
    """One repetition of world ``w``. A catalogue needs its spontaneous ``rate``."""
    if not w.catalogue:
        return draw_cases(w, size, rng)
    if rate is None:
        msg = f"world {w.name} needs a rate of spontaneous earthquakes"
        raise RefusedError(msg)
    c, regions = draw_catalogue(w, rate, rng)
    at, success = apply_rule(c)
    zone = c.cell[at] // CELLS_A_ZONE
    return Cases(zone, regions[zone], c.tenths[at], success)


# ---------------------------------------------------------------- the tests, plan section 5
def coin_sum(chances: FloatArray) -> FloatArray:
    """The exact chances of 0, 1, ... successes of independent unequal coins, by convolution.

    Pairs of coins are joined, then pairs of pairs. Every term is a sum of products of positive
    numbers, so nothing cancels in the tails.
    """
    n = len(chances)
    if n == 0:
        return np.ones(1)
    wide = 1 << math.ceil(math.log2(n)) if n > 1 else 1
    padded = np.zeros(wide)
    padded[:n] = chances
    rows = np.stack([1.0 - padded, padded], axis=1)
    while len(rows) > 32:
        left, right = rows[0::2], rows[1::2]
        joined = np.zeros((len(left), 2 * left.shape[1] - 1))
        for k in range(right.shape[1]):
            joined[:, k : k + left.shape[1]] += left * right[:, k : k + 1]
        rows = joined
    parts = list(rows)
    while len(parts) > 1:
        parts = [np.convolve(x, y) for x, y in zip(parts[0::2], parts[1::2], strict=True)]
    return np.asarray(parts[0][: n + 1])


def coin_tails(chances: FloatArray, successes: int) -> tuple[float, float]:
    """``P(S >= s)`` and ``P(S <= s)``: the evidence for "too low" and for "too high"."""
    law = coin_sum(chances)
    return min(1.0, float(law[successes:].sum())), min(1.0, float(law[: successes + 1].sum()))


def first_of_each_zone(zone: IntArray) -> IntArray:
    """T2 keeps these: the place of each zone's first case."""
    return np.asarray(np.unique(zone, return_index=True)[1])


@dataclass(frozen=True, slots=True)
class Layout:
    """One repetition's cases sorted by zone and kind, for the draws of T3 and T4."""

    kind: IntArray
    """Of each group of cases that share a zone and a kind."""
    zone: IntArray
    """Of each group, as a place among the zones that have cases."""
    members: IntArray
    """How many cases each group has."""
    starts: IntArray
    """Where each zone's cases start."""
    expected: FloatArray
    """Each zone's expected number of successes under the reference."""
    observed: IntArray

    @property
    def cases(self) -> int:
        return int(self.members.sum())


def layout(c: Cases, t: Table) -> Layout:
    kind = kind_of(c.region, c.tenths)
    both, members = np.unique(c.zone * KINDS + kind, return_counts=True)
    zones, zone = np.unique(both // KINDS, return_inverse=True)
    held = np.bincount(zone, weights=members)
    starts = np.append(0, np.cumsum(held)[:-1]).astype(np.int64)
    at = np.searchsorted(zones, c.zone)
    return Layout(
        both % KINDS,
        zone,
        members,
        starts,
        np.bincount(at, weights=t.chance[kind], minlength=len(zones)),
        np.bincount(at, weights=c.success, minlength=len(zones)).astype(np.int64),
    )


Draws = npt.NDArray[np.float32]


def null_counts(x: Layout, t: Table, tie: float, normals: Draws, uniforms: Draws) -> IntArray:
    """Successes in each zone for each draw, ``[zone, draw]``, using the tabulated chances.

    ``normals`` is ``[zone, draw]`` and is not read at a tie of 0; ``uniforms`` is ``[case, draw]``
    with the cases in the order of the layout.
    """
    if tie == 0.0:
        wins = uniforms < np.repeat(t.chance[x.kind], x.members).astype(np.float32)[:, None]
    else:
        held = t.latent(tie, x.kind)
        node = np.rint((normals + NODE_END) / NODE_STEP).astype(np.int64)
        np.clip(node, 0, NODES - 1, out=node)
        rows = held.ravel().take(node[x.zone] + x.kind[:, None] * NODES)
        wins = uniforms < np.repeat(rows, x.members, axis=0)
    return np.asarray(
        np.add.reduceat(wins.view(np.uint8), x.starts, axis=0, dtype=np.uint16), np.int64
    )


def null_counts_plainly(
    x: Layout, t: Table, tie: float, normals: Draws, uniforms: Draws
) -> IntArray:
    """:func:`null_counts` case by case and without the grid, for the test that compares them."""
    out = np.zeros((len(x.starts), uniforms.shape[1]), dtype=np.int64)
    case = 0
    for kind, zone, members in zip(x.kind, x.zone, x.members, strict=True):
        chance = t.chance_given(int(kind), tie, normals[zone].astype(np.float64))
        for _ in range(members):
            out[zone] += uniforms[case] < chance
            case += 1
    return out


def zone_statistic(counts: IntArray, expected: FloatArray) -> FloatArray:
    """``sum D_z / sqrt(sum D_z ** 2)`` for each column of ``[zone, draw]``; 0 if all are 0."""
    d = counts - expected[:, None]
    squares = np.sum(d * d, axis=0)
    return np.asarray(np.sum(d, axis=0) / np.sqrt(np.where(squares > 0.0, squares, 1.0)))


def among(drawn: npt.NDArray[Any], observed: float) -> tuple[float, float]:
    """``(1 + as extreme or more) / (draws + 1)``, upwards ("too low") and downwards."""
    high = int(np.count_nonzero(drawn >= observed - TIE_TOLERANCE))
    low = int(np.count_nonzero(drawn <= observed + TIE_TOLERANCE))
    return (1 + high) / (len(drawn) + 1), (1 + low) / (len(drawn) + 1)


def drawn_tests(
    c: Cases, reference: str, rng: np.random.Generator
) -> tuple[dict[float, tuple[float, float]], tuple[float, float]]:
    """T3's two p-values at each tie, and T4's two."""
    t = table(reference)
    x = layout(c, t)
    observed = float(zone_statistic(x.observed[:, None], x.expected)[0])
    normals = np.zeros((len(x.starts), DRAWS), dtype=np.float32)
    uniforms = np.empty((x.cases, DRAWS), dtype=np.float32)
    by_tie: dict[float, tuple[float, float]] = {}
    total = (1.0, 1.0)
    for tie in TIES:
        if tie > 0.0:
            rng.standard_normal(out=normals, dtype=np.float32)
        rng.random(out=uniforms, dtype=np.float32)
        counts = null_counts(x, t, tie, normals, uniforms)
        by_tie[tie] = among(zone_statistic(counts, x.expected), observed)
        if tie == 1.0:
            total = among(counts.sum(axis=0), float(x.observed.sum()))
    return by_tie, total


def four_tests(
    c: Cases, reference: str, rng: np.random.Generator
) -> dict[str, tuple[float, float]]:
    """Each test's two one-sided p-values: that the table is too low, and that it is too high."""
    if not len(c.success):
        return dict.fromkeys(TESTS, (1.0, 1.0))
    chance = c.chance(reference)
    first = first_of_each_zone(c.zone)
    by_tie, total = drawn_tests(c, reference, rng)
    return {
        "T1": coin_tails(chance, int(c.success.sum())),
        "T2": coin_tails(chance[first], int(c.success[first].sum())),
        "T3": (max(v[0] for v in by_tie.values()), max(v[1] for v in by_tie.values())),
        "T4": total,
    }


# ---------------------------------------------------------------- units
def code() -> str:
    """sha256 of the module files, one after the other."""
    return hashlib.sha256(b"".join(f.read_bytes() for f in MODULES)).hexdigest()


def write(path: Path, made: Mapping[str, Any]) -> None:
    """Whole or not at all."""
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(f"{path.name}.{os.getpid()}.part")
    part.write_text(json.dumps(made, indent=1) + "\n", encoding="utf-8")
    part.replace(path)


def generator(seeds: str, world: str, size: int, *more: int) -> np.random.Generator:
    """One stream for each world and size. ``more`` is for calibration, kept off the units'."""
    key = [BASES[seeds], list(WORLDS).index(world), size, *more]
    return np.random.default_rng(np.random.SeedSequence(key))


def make_unit(
    world: str, size: int, seeds: str, repetitions: int, rate: float | None = None
) -> dict[str, Any]:
    """All repetitions of one world at one size. Counts alone are kept."""
    started = time.process_time()
    w = WORLDS[world]
    rng = generator(seeds, world, size)
    says = {t: {r: {"too_low": 0, "too_high": 0} for r in w.references} for t in TESTS}
    cases = successes = 0
    expected = dict.fromkeys(w.references, 0.0)
    for _ in range(repetitions):
        c = draw(w, size, rng, rate)
        cases += len(c.success)
        successes += int(c.success.sum())
        for r in w.references:
            expected[r] += float(c.chance(r).sum())
            for t, (low, high) in four_tests(c, r, rng).items():
                says[t][r]["too_low"] += low <= LEVEL
                says[t][r]["too_high"] += high <= LEVEL
    return {
        "label": "SYNTHETIC",
        "world": world,
        "size": size,
        "seeds": seeds,
        "repetitions": repetitions,
        "says": says,
        "mean_cases": cases / repetitions,
        "mean_successes": successes / repetitions,
        "mean_expected_successes": {r: e / repetitions for r, e in expected.items()},
        "spontaneous_a_day": rate if w.catalogue else None,
        "processor_seconds": time.process_time() - started,
        "code_sha256": code(),
    }


def unit_name(world: str, size: int) -> str:
    return f"{world}-{size}.json"


def read_rates() -> dict[int, float]:
    """K's rate for each size, as ``calibrate`` left it."""
    if not RATES.exists():
        msg = f"{RATES.name} is not there: run 'calibrate' first"
        raise RefusedError(msg)
    held = json.loads(RATES.read_text(encoding="utf-8"))
    return {int(n): float(v["spontaneous_a_day"]) for n, v in held["sizes"].items()}


def run(
    seeds: str,
    out: Path,
    worlds: Sequence[str] = tuple(WORLDS),
    sizes: Sequence[int] = SIZES,
    repetitions: int | None = None,
) -> Iterator[str]:
    """Make the units that are missing, and say one line for each."""
    if seeds == "judged" and repetitions is not None:
        msg = "the judged run takes the plan's repetitions"
        raise RefusedError(msg)
    needs_rates = seeds == "judged" or any(WORLDS[w].catalogue for w in worlds)
    rates = read_rates() if needs_rates else {}
    for world in worlds:
        for size in sizes:
            path = out / unit_name(world, size)
            asked = WORLDS[world].repetitions if seeds == "judged" else REHEARSAL_REPETITIONS
            asked = repetitions or asked
            if path.exists():
                held = json.loads(path.read_text(encoding="utf-8"))
                if (held["code_sha256"], held["seeds"], held["repetitions"]) != (
                    code(),
                    seeds,
                    asked,
                ):
                    msg = f"{path.name} was made by other code, seeds or repetitions"
                    raise RefusedError(msg)
                yield f"{world} {size}: there already"
                continue
            rate = rates[size] if WORLDS[world].catalogue else None
            made = make_unit(world, size, seeds, asked, rate)
            write(path, made)
            yield f"{world} {size}: {asked} repetitions, {made['processor_seconds']:.1f} s"


def mean_cases(rate: float, size: int, step: int) -> float:
    """Mean number of cases of K at a rate, over the calibration's own rehearsal catalogues."""
    rng = generator("rehearsal", "K", size, step)
    total = sum(
        len(draw(WORLDS["K"], size, rng, rate).success) for _ in range(CALIBRATION_CATALOGUES)
    )
    return total / CALIBRATION_CATALOGUES


def calibrate(sizes: Sequence[int] = SIZES) -> dict[str, Any]:
    """K's rate for each size. Start where nothing is blocked; then three times make 200 catalogues
    and scale the rate by wanted over found. 200 more measure what the last rate gives."""
    found: dict[str, Any] = {}
    for size in sizes:
        rate = size / ((1.0 - DEEP_SHARE) * (SPAN_DAYS - WINDOW_DAYS))
        tried = []
        for step in range(1, CALIBRATION_ROUNDS + 1):
            mean = mean_cases(rate, size, step)
            tried.append({"spontaneous_a_day": rate, "mean_cases": mean})
            rate *= size / mean
        found[str(size)] = {
            "spontaneous_a_day": rate,
            "mean_cases": mean_cases(rate, size, CALIBRATION_ROUNDS + 1),
            "tried": tried,
        }
    return {
        "label": "SYNTHETIC",
        "what": "total rate of spontaneous earthquakes of M 6.0 or more in world K, a day, that "
        "gives the wanted mean number of cases; K50 and K2 use it too",
        "seeds": "rehearsal",
        "catalogues_a_round": CALIBRATION_CATALOGUES,
        "sizes": found,
        "code_sha256": code(),
    }


# ---------------------------------------------------------------- values two programs compare
def fixed() -> dict[str, Any]:
    """The reference for 30 rows, and T1's two tails for 5 lists."""
    rows = [(r, m) for m in (6.0, 7.0) for r in REGIONS]
    rows += [("SZ-GENERIC", 6.5), ("SZ-GENERIC", 8.0), ("SZ-GENERIC", 9.0), ("ANSR-SHALCON", 6.5)]
    t1 = []
    for i in range(1, 6):
        chances = np.array([0.01 + 0.009 * ((7 * j) % 11) for j in range(1, 50 * i + 1)])
        s = round(float(chances.sum())) + i
        upper, lower = coin_tails(chances, s)
        t1.append({"i": i, "n": len(chances), "s": s, "upper": upper, "lower": lower})
    return {
        "reference": [
            {"region": r, "magnitude": m, "p": p(r, m), "p_corrected": corrected_p(r, m)}
            for r, m in rows
        ],
        "t1": t1,
    }


# ---------------------------------------------------------------- the command line
def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(prog="larger_aftershock_chance", description="SYNTHETIC only.")
    sub = top.add_subparsers(dest="verb", required=True)
    sub.add_parser("fixed", help="print the values two programs compare")
    reference = sub.add_parser("reference", help="write every figure of plan section 2")
    reference.add_argument("--out", type=Path, required=True)
    reference.add_argument("--regime-table", type=Path, help="TectonicRegimeTable.dat, if at hand")
    rates = sub.add_parser("calibrate", help="find world K's rate, on rehearsal seeds")
    rates.add_argument("--out", type=Path, required=True)
    units = sub.add_parser("run", help="make the units that are missing")
    units.add_argument("--seeds", choices=tuple(BASES), required=True)
    units.add_argument("--out", type=Path, required=True)
    units.add_argument("--world", nargs="+", choices=tuple(WORLDS), default=tuple(WORLDS))
    units.add_argument("--size", nargs="+", type=int, choices=SIZES, default=SIZES)
    units.add_argument("--repetitions", type=int)
    combined = sub.add_parser("combine", help="apply the plan's marks to the units")
    combined.add_argument("--units", type=Path, required=True)
    combined.add_argument("--out", type=Path, required=True)
    combined.add_argument("--rehearsal", action="store_true", help="combine units nobody judges")
    return top


def main(argv: Sequence[str] | None = None) -> int:
    # here and not above, because the judge imports this module
    from rupture.pipelines import larger_aftershock_chance_judge as judge  # noqa: PLC0415

    asked = parser().parse_args(argv)
    say = sys.stdout.write
    try:
        if asked.verb == "fixed":
            say(json.dumps(fixed(), indent=1) + "\n")
        elif asked.verb == "reference":
            write(asked.out, judge.reference_figures(asked.regime_table))
        elif asked.verb == "calibrate":
            write(asked.out, calibrate())
        elif asked.verb == "run":
            for line in run(asked.seeds, asked.out, asked.world, asked.size, asked.repetitions):
                say(line + "\n")
                sys.stdout.flush()
        else:
            made = judge.combine(asked.units, rehearsal=asked.rehearsal)
            write(asked.out, made)
            say(f"{made['outcome']}\n")
    except RefusedError as error:
        sys.stderr.write(f"refused: {error}\n")
        return 2
    return 0


if __name__ == "__main__":
    # run the imported module, not this copy of it, so that the judge raises the same errors
    from rupture.pipelines.larger_aftershock_chance import main as imported

    sys.exit(imported())

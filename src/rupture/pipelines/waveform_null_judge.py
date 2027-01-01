"""Judge the cases that :mod:`rupture.pipelines.waveform_null` made. SYNTHETIC only.

The statistics, marks and words are those of ``experiments/_waveform-null/plan.md``, sections 4, 6
and 7; the keys and the table of cases those of ``formats.md`` beside it::

    python -m rupture.pipelines.waveform_null_judge --work DIR --check FILE --reference FILE \
        [--recount FILE] --out docs/evidence/waveform_null.json --cases .../cases.npz

It refuses a programme that is not finished. Without ``--recount`` marks K6 and K7 are pending and
every word is withheld; the second program then reads the table and the evidence, and a second pass
with ``--recount`` completes them. Nothing here is a statement about the published index Q.
"""

from __future__ import annotations

import argparse
import functools
import itertools
import json
import math
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy import stats
from scipy.special import gammaln

from rupture.domain.common import sha256_hex
from rupture.pipelines import waveform_null as made
from rupture.pipelines.waveform_null import (
    CELLS,
    EARLY,
    FORESHOCK,
    OTHER,
    Columns,
    FloatArray,
    IntArray,
    generator,
)

Flat = dict[str, float | None]
Draws = dict[str, FloatArray]

RESAMPLES, BLOCK = 2000, 200
Q_FORM = ("Qs", "Qs_abs", "Qs_11", "Qs_58", "Qs_med", "Qs_all")
FAMILIES = {"Q-form": Q_FORM, "counts": made.COUNTS}
INDICES = (*Q_FORM, *made.COUNTS, "negM1", "Qs_cat", "Qs_H")
IN_ARMS = ("Qs", *made.COUNTS)
ARMS = ("plain", "Mge", "Mlt", "Mmatch", "K")
PUBLISHED = ("GA", "GB", "GC", "PG")
SHARES = {57: (4, 57), 64: (7, 64)}  # published false alarms, of how many others
LEAST_SHARE, MOST_SHARE, LEAST_CASES = 0.01, 0.15, 300
REACHED, NOT_FOUND, NOT_FOUND_IN_ARMS, ENOUGH = 0.05, 0.001, 0.01, 0.80
LEVELS = (0.001, 0.01, 0.05)
ALPHA = 0.025
NEW_CASES = (8, 11, 20)
TRUE_SHARES = {"0.909": 10 / 11, "0.587": 0.587, "0.5": 0.5, "0.3": 0.3}


# --------------------------------------------------------------------------- exact formulas
def _log_choose(n: FloatArray | float, k: FloatArray | float) -> FloatArray:
    n, k = np.broadcast_arrays(np.asarray(n, dtype=np.float64), np.asarray(k, dtype=np.float64))
    possible = (k >= 0.0) & (k <= n)
    out = np.full(n.shape, -np.inf)
    n, k = n[possible], k[possible]
    out[possible] = gammaln(n + 1.0) - gammaln(k + 1.0) - gammaln(n - k + 1.0)
    return out


@functools.lru_cache(maxsize=256)
def at_most(most: int, pool: int, drawn: int) -> FloatArray:
    """P(at most ``most`` marked cases among ``drawn`` from ``pool``), by the number marked."""
    marked = np.arange(pool + 1.0)
    i = np.arange(most + 1.0)[:, None]
    log_p = _log_choose(marked, i) + _log_choose(pool - marked, drawn - i)
    total = np.sum(np.exp(log_p - _log_choose(pool, drawn)), axis=0)
    table: FloatArray = np.minimum(total, 1.0)
    table.setflags(write=False)
    return table


@dataclass(frozen=True)
class Event:
    """A threshold exists that flags at least ``hits`` of ``cases`` and at most ``false`` of
    ``others``: at most ``false`` others lie at or above the right order statistic of the cases."""

    cases: int
    hits: int
    others: int
    false: int


def _wider(others: int, false: int) -> tuple[Event, ...]:
    """The tables with 11 cases at least as extreme by Fisher's test as the published one."""

    def p(hits: int, alarms: int) -> float:
        return float(stats.hypergeom.sf(hits - 1, 11 + others, hits + alarms, 11))

    limit = p(10, false) * (1.0 + 1e-9)
    found = []
    for hits in range(1, 12):
        alarms = [c for c in range(others + 1) if p(hits, c) <= limit]
        if alarms:
            found.append(Event(11, hits, others, max(alarms)))
    return tuple(found)


SPLITS = {
    "p57": Event(11, 10, 57, 4), "p64": Event(11, 10, 64, 7),
    "p57_10": Event(10, 9, 57, 4), "p57_9": Event(9, 8, 57, 4),
    "p64_10": Event(10, 9, 64, 7), "p64_9": Event(9, 8, 64, 7),
}  # fmt: skip
WIDER = {n: _wider(n, false) for n, (false, _) in SHARES.items()}


# --------------------------------------------------------------------------- two pools of values
class Pools:
    """Foreshock cases ``f`` and others ``o`` by one index, as they are or resampled.

    ``take_f`` and ``take_o`` say how often each value is in the pool, one row a resample.
    """

    def __init__(
        self, f: npt.ArrayLike, o: npt.ArrayLike, take_f: Any = None, take_o: Any = None
    ) -> None:
        f, o = np.asarray(f, dtype=np.float64), np.asarray(o, dtype=np.float64)
        self.n, self.m = f.size, o.size
        by_f, by_o = np.argsort(f, kind="stable"), np.argsort(o, kind="stable")
        self.f, self.o = f[by_f], o[by_o]
        self._f, self._o = self._below(take_f, by_f), self._below(take_o, by_o)
        values = np.unique(self.f)
        ends = np.searchsorted(self.f, values, side="right")
        self.upto = self._f[:, ends]  # foreshock cases at or below each distinct value
        self.before = self._f[:, np.concatenate([[0], ends[:-1]]).astype(np.int64)]
        self.above = self.m - self._o[:, np.searchsorted(self.o, values, side="left")]

    @staticmethod
    def _below(take: Any, order: IntArray) -> npt.NDArray[np.int32]:
        """How many lie among the first ``k`` sorted values, ``k`` = 0 to all."""
        if take is None:
            return np.arange(order.size + 1, dtype=np.int32)[None, :]
        out = np.zeros((take.shape[0], order.size + 1), dtype=np.int32)
        np.cumsum(take[:, order], axis=1, out=out[:, 1:])
        return out

    def _able(self, event: Event) -> bool:
        return self.n >= event.cases and self.m >= event.others

    def split(self, event: Event) -> FloatArray:
        """``P_split`` of the plan's section 4, item 2, for any sizes."""
        if not self._able(event):
            return np.full(self.upto.shape[0], np.nan)
        later = at_most(event.cases - event.hits, self.n, event.cases)
        weight = later[self.before] - later[self.upto]
        return np.asarray(
            np.sum(weight * at_most(event.false, self.m, event.others)[self.above], 1)
        )

    def wider(self, others: int) -> tuple[FloatArray, FloatArray]:
        """The largest of the parts, and their sum."""
        parts = np.array([self.split(e) for e in WIDER[others]])
        return np.asarray(parts.max(axis=0)), np.minimum(parts.sum(axis=0), 1.0)

    def flagged(self, others: int) -> tuple[IntArray, IntArray]:
        """Foreshock cases and others above ``v*``, the largest value whose at-or-above share of
        the others exceeds the published one."""
        if not self.m or not self.n:
            nothing = np.zeros(self.upto.shape[0], dtype=np.int64)
            return nothing, nothing
        false, of = SHARES[others]
        rank = self.m - (false * self.m // of + 1) + 1  # v* counted from the smallest
        star = self.o[np.count_nonzero(self._o[:, 1:] < rank, axis=1)]
        row = np.arange(star.size)
        hits = self.n - self._f[row, np.searchsorted(self.f, star, side="right")]
        return hits, self.m - self._o[row, np.searchsorted(self.o, star, side="right")]

    def hit_share(self, others: int) -> FloatArray:
        if not self.m or not self.n:
            return np.full(self.upto.shape[0], np.nan)
        return np.asarray(self.flagged(others)[0] / self.n)

    def fixed(self, event: Event) -> tuple[float, float]:
        """The chance of the split with the threshold fixed at ``v*``, and at the best one."""
        if not self._able(event):
            return math.nan, math.nan
        missed = at_most(event.cases - event.hits, self.n, event.cases)
        alarms = at_most(event.false, self.m, event.others)
        hits, false = self.flagged(event.others)
        here = missed[self.n - hits[0]] * alarms[false[0]]
        return float(here), float(np.max(missed[self.before[0]] * alarms[self.above[0]]))


def area(f: FloatArray, o: FloatArray) -> float:
    """``P(F > O) + P(F = O) / 2``."""
    if not f.size or not o.size:
        return math.nan
    o = np.sort(o)
    both = np.searchsorted(o, f, side="left") + np.searchsorted(o, f, side="right")
    return float(both.sum() / (2.0 * f.size * o.size))


def hits_at(f: FloatArray, o: FloatArray, others: int = 57) -> tuple[float, float]:
    """``h`` at the published false-alarm share, and the share reached."""
    pools = Pools(f, o)
    hits, false = pools.flagged(others)
    return float(hits[0] / pools.n), float(false[0] / pools.m)


def p_split(f: FloatArray, o: FloatArray, event: Event = SPLITS["p57"]) -> float:
    return float(Pools(f, o).split(event)[0])


def wider_event(f: FloatArray, o: FloatArray, others: int = 57) -> tuple[float, float]:
    low, high = Pools(f, o).wider(others)
    return float(low[0]), float(high[0])


def figures(f: FloatArray, o: FloatArray) -> dict[str, float]:
    """Every figure of ``formats.md`` for one pair of pools."""
    pools = Pools(f, o)
    out = {"auc": area(f, o)}
    for n in SHARES:
        both = hits_at(f, o, n) if f.size and o.size else (math.nan, math.nan)
        out[f"h{n}"], out[f"fa{n}"] = both
        low, high = pools.wider(n)
        out[f"w{n}lo"], out[f"w{n}hi"] = float(low[0]), float(high[0])
    out |= {k: float(pools.split(e)[0]) for k, e in SPLITS.items()}
    out["fixed57"], out["best57"] = pools.fixed(SPLITS["p57"])
    return out


LIMITED: dict[str, Callable[[Pools], FloatArray]] = {
    "p57": lambda x: x.split(SPLITS["p57"]),
    "p64": lambda x: x.split(SPLITS["p64"]),
    "w57hi": lambda x: x.wider(57)[1],
    "p57_10": lambda x: x.split(SPLITS["p57_10"]),
    "h57": lambda x: x.hit_share(57),
    "h64": lambda x: x.hit_share(64),
}


def times_taken(n: int, *key: int) -> npt.NDArray[np.int16]:
    """How often each of ``n`` cases is in each resample, drawn with replacement."""
    if not n:
        return np.zeros((RESAMPLES, 0), dtype=np.int16)
    pick = generator(*key).integers(n, size=(RESAMPLES, n))
    pick += n * np.arange(RESAMPLES)[:, None]
    return np.bincount(pick.ravel(), minlength=RESAMPLES * n).reshape(-1, n).astype(np.int16)


def resampled(f: FloatArray, o: FloatArray, takes: tuple[Any, Any], names: Iterable[str]) -> Draws:
    names = tuple(names)
    parts: dict[str, list[FloatArray]] = {k: [] for k in names}
    for first in range(0, RESAMPLES, BLOCK):
        rows = slice(first, first + BLOCK)
        pools = Pools(f, o, takes[0][rows], takes[1][rows])
        for name in names:
            parts[name].append(LIMITED[name](pools))
    return {k: np.concatenate(v) for k, v in parts.items()}


def limits_of(draws: FloatArray) -> list[float] | None:
    if not np.isfinite(draws).all():
        return None
    low, high = np.percentile(draws, [2.5, 97.5])
    return [float(low), float(high)]


# --------------------------------------------------------------------------- the other direction
def conditional_tail(n: int, odds: float) -> FloatArray:
    """P(X >= x given the flagged total) under Fisher's noncentral law: rows ``x`` = 0 to ``n``,
    columns the total = 0 to ``11 n``."""
    x, total = np.arange(n + 1.0)[:, None], np.arange(11 * n + 1.0)
    log_p = _log_choose(n, x) + _log_choose(10 * n, total - x)
    with np.errstate(divide="ignore", invalid="ignore"):
        log_p = log_p + np.where(x == 0.0, 0.0, x * np.log(odds))
        log_p = log_p - log_p.max(axis=0)
    p = np.exp(log_p)
    return np.asarray(np.cumsum(p[::-1], axis=0)[::-1] / p.sum(axis=0))


def power_binomial(n: int, h0: float, h1: float) -> float:
    if h0 >= 1.0:
        return 0.0
    enough = np.flatnonzero(stats.binom.sf(np.arange(n + 1) - 1, n, h0) <= ALPHA)
    return float(stats.binom.sf(enough[0] - 1, n, h1)) if enough.size else 0.0


@functools.lru_cache(maxsize=512)
def _rejected(n: int, h0: float) -> npt.NDArray[np.bool_]:
    """By hits and false alarms among ``n`` new cases and ``10 n`` comparisons."""
    false, of = SHARES[64]
    tail = conditional_tail(n, h0 / (1.0 - h0) / (false / (of - false)))
    x, y = np.arange(n + 1)[:, None], np.arange(10 * n + 1)
    return np.asarray(tail[x, x + y] <= ALPHA)


def power_two_samples(n: int, h0: float, h1: float) -> float:
    if h0 >= 1.0:
        return 0.0
    false, of = SHARES[64]
    hits = stats.binom.pmf(np.arange(n + 1), n, h1)
    alarms = stats.binom.pmf(np.arange(10 * n + 1), 10 * n, false / of)
    return float(hits @ _rejected(n, h0) @ alarms)


# --------------------------------------------------------------------------- the table of cases
def collect(work: Path) -> Columns:
    """Every simulated case, as ``formats.md`` lays ``cases.npz`` out."""
    first = ("m1", "w", "label", "label_atleast")
    second = ("has_index", *(k for k in made.STORED_INDICES if k != "L"))
    rows = []
    for cell in CELLS:
        row = {k: made.column(work, 1, cell, k) for k in first}
        row |= {k: made.column(work, 2, cell, k) for k in second}
        n = row["m1"].size
        row |= {"cell": np.full(n, cell.number), "case": np.arange(n)}
        rows.append(row)
    whole = {k: np.concatenate([r[k] for r in rows]) for k in rows[0]}
    floors = np.stack([whole.pop("Qs_m50"), whole["Qs"], whole.pop("Qs_m60")])
    whole["Qs_H"] = np.where(whole["label"] == FORESHOCK, floors.max(axis=0), floors.min(axis=0))
    order = ("cell", "case", *first, "has_index", *INDICES)
    return {k: whole[k] for k in order}


def arm_rows(cell: Columns, arm: str) -> tuple[IntArray, IntArray]:
    """Rows of a cell in the foreshock pool and in the others' pool."""
    has, label, m1 = cell["has_index"], cell["label"], cell["m1"]
    f = np.flatnonzero(has & ((label == FORESHOCK) | ((arm == "K") & (label == EARLY))))
    o = np.flatnonzero(has & (label == OTHER))
    if arm == "Mge":
        o = o[m1[o] >= 6.45]
    elif arm == "Mlt":
        o = o[m1[o] < 6.45]
    elif arm == "Mmatch":
        wanted, got = (np.round(10.0 * (m1[x] - 6.0)).astype(np.int64) for x in (f, o))
        n_f, n_o = np.bincount(wanted, minlength=15), np.bincount(got, minlength=15)
        if not f.size:
            return f, o[:0]
        with np.errstate(divide="ignore", invalid="ignore"):
            least = int(np.argmin(np.where(n_f > 0, n_o / n_f, np.inf)))
        keep = n_o[least] * n_f // n_f[least]  # floor(r F_k) in whole numbers
        o = np.sort(np.concatenate([o[got == k][: keep[k]] for k in range(15)]))
    return f, o


def usable(share: float, foreshocks: int) -> tuple[bool, bool]:
    """Marks K3 and K4."""
    k3 = LEAST_SHARE <= share <= MOST_SHARE
    return k3, k3 and foreshocks >= LEAST_CASES


class Measured:
    """Every figure of the plan from the table of cases alone, with its resamples."""

    def __init__(self, cases: Columns) -> None:
        self.flat: Flat = {}
        self.limits: dict[str, list[float] | None] = {}
        self.draws: Draws = {}
        self.rows: dict[str, dict[str, Any]] = {}
        self._cells = {}
        for cell in CELLS:
            mine = cases["cell"] == cell.number
            self._cells[cell.name] = {k: v[mine] for k, v in cases.items()}
            self._describe(cell)
            self._arms(cell)
        for s100 in sorted({c.s100 for c in CELLS}):
            self._regions(s100)
        self._baselines()

    def put(self, key: str, value: float) -> None:
        self.flat[key] = float(value) if math.isfinite(value) else None

    def usable(self, s100: int, worlds: Sequence[str] = tuple(made.SCATTER)) -> list[str]:
        names = [c.name for c in CELLS if c.s100 == s100 and c.world.name in worlds]
        return [n for n in names if self.rows[n]["usable"]]

    def _describe(self, cell: made.Cell) -> None:
        table, name = self._cells[cell.name], cell.name
        label, has = table["label"], table["has_index"]
        n, foreshocks = label.size, int(np.count_nonzero(label == FORESHOCK))
        share = foreshocks / n
        atleast = float(np.mean(table["label_atleast"] == FORESHOCK))
        early = int(np.count_nonzero(label == EARLY))
        k3, both = usable(share, foreshocks)
        self.rows[name] = {
            "world": cell.world.name, "s": cell.s, "cases": n, "foreshock": foreshocks,
            "early": early, "others_with_index": int(np.count_nonzero(has & (label == OTHER))),
            "share": share, "share_atleast": atleast, "K3": k3,
            "K4": foreshocks >= LEAST_CASES, "usable": both,
        }  # fmt: skip
        for key in ("cases", "foreshock", "early", "share", "share_atleast"):
            self.put(f"{name}|{key}", self.rows[name][key])
        again = generator(cell.number, made.RESAMPLE, 99).binomial(n, share, RESAMPLES) / n
        self.limits[f"{name}|share"] = limits_of(again)

    def _pair(
        self, key: str, pools: tuple[FloatArray, FloatArray], takes: tuple[Any, Any], full: bool
    ) -> None:
        names = tuple(LIMITED) if full else ("p57", "p64")
        found = figures(*pools) if full else {k: p_split(*pools, SPLITS[k]) for k in names}
        for name, value in found.items():
            self.put(f"{key}|{name}", value)
        for name, draws in resampled(*pools, takes, names).items():
            self.draws[f"{key}|{name}"] = draws
            self.limits[f"{key}|{name}"] = limits_of(draws)

    def _take(self, cell: made.Cell, n: int, arm: str, side: int) -> Any:
        """One draw of cases for all indices. An arm whose pool is the plain one shares its draw."""
        own = {(0, "K"), (1, "Mge"), (1, "Mlt"), (1, "Mmatch")}
        number = ARMS.index(arm) if (side, arm) in own else 0
        return times_taken(n, cell.number, made.RESAMPLE, number, side)

    def _arms(self, cell: made.Cell) -> None:
        table = self._cells[cell.name]
        for arm in ARMS:
            f, o = arm_rows(table, arm)
            takes = (self._take(cell, f.size, arm, 0), self._take(cell, o.size, arm, 1))
            for index in INDICES if arm == "plain" else IN_ARMS:
                pools = (table[index][f], table[index][o])
                self._pair(f"{cell.name}|{index}|{arm}", pools, takes, full=True)

    def _regions(self, s100: int) -> None:
        """Arm R: foreshock cases from every usable published world, others from one."""
        names = self.usable(s100, PUBLISHED)
        if not names:
            return
        rows = {n: arm_rows(self._cells[n], "plain") for n in names}
        least = min(f.size for f, _ in rows.values())
        take_f = times_taken(least * len(names), 100 + s100, made.RESAMPLE, 0, 0)
        number = {c.name: c for c in CELLS}
        for name in names:
            o = rows[name][1]
            takes = (take_f, self._take(number[name], o.size, "plain", 1))
            for index in IN_ARMS:
                f = np.concatenate([self._cells[n][index][rows[n][0][:least]] for n in names])
                key = f"R-{s100}|{index}|{name.split('-')[0]}"
                self._pair(key, (f, self._cells[name][index][o]), takes, full=False)

    def largest(
        self, names: Sequence[str], indices: Sequence[str], stat: str
    ) -> tuple[float, list[float] | None, str, str] | None:
        """The largest figure over cells and indices, its limits, and where it is."""
        keys = [(n, i) for n in names for i in indices]
        keys = [(n, i) for n, i in keys if self.flat[f"{n}|{i}|plain|{stat}"] is not None]
        if not keys:
            return None
        points = [self.flat[f"{n}|{i}|plain|{stat}"] or 0.0 for n, i in keys]
        draws = np.stack([self.draws[f"{n}|{i}|plain|{stat}"] for n, i in keys]).max(axis=0)
        best = int(np.argmax(points))
        return points[best], limits_of(draws), *keys[best]

    def _baselines(self) -> None:
        """``h0`` and the power of a later test, by index and scatter."""
        for index, s100 in itertools.product(INDICES, sorted({c.s100 for c in CELLS})):
            top = self.largest(self.usable(s100), (index,), "h64")
            if top is None or top[1] is None:
                continue
            h0 = top[1][1]
            self.put(f"h0|{index}|{s100}", h0)
            for n, (name, h1) in itertools.product(NEW_CASES, TRUE_SHARES.items()):
                key = f"power|{index}|{s100}|{n}"
                self.put(f"{key}|binom|{name}", power_binomial(n, h0, h1))
                self.put(f"{key}|two|{name}", power_two_samples(n, h0, h1))


# --------------------------------------------------------------------------- what is said
def result_table(found: Measured) -> dict[str, Any]:
    """The plan's main result: the largest split over usable cells of published worlds."""
    out: dict[str, Any] = {}
    for family, indices in FAMILIES.items():
        for s100 in sorted({c.s100 for c in CELLS}):
            row: dict[str, Any] = {"cells": found.usable(s100, PUBLISHED)}
            for stat in ("p57", "p64"):
                top = found.largest(row["cells"], indices, stat)
                names = ("largest", "limits", "cell", "index")
                row[stat] = None if top is None else dict(zip(names, top, strict=True))
            out.setdefault(family, {})[str(s100 / 100)] = row
    return out


def crossing(s: Sequence[float], p: Sequence[float | None], level: float) -> float | None:
    """Where ``p`` first rises through ``level``, straight in ``log10 p`` between runs."""
    for (s0, p0), (s1, p1) in itertools.pairwise(zip(s, p, strict=True)):
        if p0 and p1 and p0 < level <= p1:
            share = math.log10(level / p0) / math.log10(p1 / p0)
            return float(s0 + (s1 - s0) * share)
    return None


def crossings(found: Measured) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for world in ("PG", "GB"):
        s = [v / 100 for v in made.SCATTER[world]]
        for index in made.COUNTS:
            p = [found.flat[f"{world}-{v}|{index}|plain|p57"] for v in made.SCATTER[world]]
            cross = {str(level): crossing(s, p, level) for level in LEVELS}
            out.setdefault(world, {})[index] = {"s": s, "p57": p, "crosses": cross}
    return out


def power_table(found: Measured) -> dict[str, Any]:
    """By family and scatter: the index that leaves least power, and what it leaves."""
    out: dict[str, Any] = {}
    for family, indices in FAMILIES.items():
        for s100 in sorted({c.s100 for c in CELLS}):
            h0 = {i: found.flat.get(f"h0|{i}|{s100}") for i in indices}
            known = {i: v for i, v in h0.items() if v is not None}
            if not known:
                out.setdefault(family, {})[str(s100 / 100)] = None
                continue
            worst = max(known, key=lambda i: known[i])
            start = f"power|{worst}|{s100}|"
            power = {k.removeprefix(start): v for k, v in found.flat.items() if k.startswith(start)}
            out.setdefault(family, {})[str(s100 / 100)] = {
                "worst_index": worst, "h0": known[worst], "power": power,
            }  # fmt: skip
    return out


def word_for(found: Measured, family: str, s100: int) -> dict[str, Any]:
    """The fixed word of the plan's section 7 for one family and one scatter."""
    every, published = found.usable(s100), found.usable(s100, PUBLISHED)
    if not every:
        return {"word": None, "reason": "no usable cell"}
    indices = FAMILIES[family]

    def end(key: str, which: int) -> float | None:
        both = found.limits.get(key)
        return None if both is None else both[which]

    lower = {f"{n}|{i}": end(f"{n}|{i}|plain|p57", 0) for n in published for i in indices}
    reached = [k for k, v in lower.items() if v is not None and v >= REACHED]
    if reached:
        return {"word": "reached", "decided_by": reached}
    asked = {
        f"{n}|{i}|plain|{stat}": NOT_FOUND
        for n in every for i in indices for stat in ("p57", "p64", "w57hi", "p57_10")
    }  # fmt: skip
    arms = [f"{n}|{i}|{a}" for n in every for i in indices if i in IN_ARMS for a in ARMS[1:]]
    arms += [f"R-{s100}|{i}|{n.split('-')[0]}" for n in published for i in indices if i in IN_ARMS]
    if family == "Q-form":
        arms += [f"{n}|Qs_cat|plain" for n in every]
    asked |= {f"{a}|{stat}": NOT_FOUND_IN_ARMS for a in arms for stat in ("p57", "p64")}
    upper = {k: end(k, 1) for k in asked}
    over = [k for k, bar in asked.items() if (v := upper[k]) is None or not v < bar]
    if over:
        return {"word": "in between", "decided_by": over}
    return {"word": "not found in what was tried", "decided_by": every}


def words(found: Measured, marks: Mapping[str, Any]) -> dict[str, Any]:
    """Every fixed word, or why none is given."""
    missing = [f"{k} {marks[k]['state']}" for k in ("K1", "K2", "K5", "K6", "K7")]
    missing = [m for m in missing if not m.endswith("passed")]
    by_rule = _words_by_rule(found)
    if missing:
        # No verdict. What the rules alone would read is kept beside it as description.
        return {
            "withheld": "; ".join(missing),
            "by rule, before the marks are applied": by_rule,
        }
    return by_rule


def _words_by_rule(found: Measured) -> dict[str, Any]:
    powers: dict[str, Any] = power_table(found)
    out: dict[str, Any] = {}
    for family in FAMILIES:
        rows = {}
        for s100 in sorted({c.s100 for c in CELLS}):
            row = word_for(found, family, s100)
            power = powers[family][str(s100 / 100)]
            if power is not None:
                value = power["power"]["8|two|0.909"]
                row["eight_cases"] = (
                    "enough for the published size" if value >= ENOUGH else "not enough"
                )
                row["eight_cases_power"] = value
            rows[str(s100 / 100)] = row
        out[family] = rows
    return out


# --------------------------------------------------------------------------- marks
def _state(passed: bool | None, **detail: Any) -> dict[str, Any]:
    return {"state": {True: "passed", False: "failed", None: "pending"}[passed], **detail}


def mark_recount(flat: Flat, recount: Mapping[str, Any]) -> dict[str, Any]:
    """K6: every flat figure that both programs give."""
    shared, wrong = 0, []
    for key, mine in flat.items():
        if key not in recount or key.startswith("h0|"):
            continue
        shared += 1
        other = recount[key]
        if mine is None or other is None or not math.isfinite(other):
            same = mine is None and (other is None or not math.isfinite(other))
        else:
            same = abs(mine - other) <= max(1e-15, 1e-9 * max(abs(mine), abs(other)))
        if not same:
            wrong.append({"key": key, "here": mine, "recount": other})
    absent = [k for k in flat if k not in recount and not k.startswith("h0|")]
    return _state(shared > 0 and not wrong, compared=shared, mismatches=wrong, not_recounted=absent)


def mark_closed_form(found: Measured, recount: Mapping[str, Any]) -> dict[str, Any]:
    """K7: world PG against the second program's own integration."""
    rows = {}
    for s100, index in itertools.product(made.SCATTER["PG"], ("n2", "n3")):
        for stat in ("share", "h57", "p57"):
            closed = recount.get(f"closed|PG-{s100}|{index}|{stat}")
            key = f"PG-{s100}|share" if stat == "share" else f"PG-{s100}|{index}|plain|{stat}"
            here, limits = found.flat[key], found.limits[key]
            inside = near = False
            if closed is not None and here is not None and limits is not None:
                inside = limits[0] <= closed <= limits[1]
                near = abs(closed - here) <= 0.15 * here
            rows[f"PG-{s100}|{index}|{stat}"] = {
                "closed": closed, "simulated": here, "limits": limits, "passed": inside or near,
            }  # fmt: skip
    return _state(all(r["passed"] for r in rows.values()), rows=rows)


def marks_of(
    found: Measured, check: Any, reference: Any, recount: Mapping[str, Any] | None
) -> dict[str, Any]:
    out: dict[str, Any] = {"K1": _state(None)}
    if reference is not None:
        k1 = reference.get("K1", reference)
        out["K1"] = _state(k1.get("passed") is True, reference=k1)
    for name in ("K2", "K5"):
        if check["stamp"] != made.stamp():
            out[name] = _state(False, reason="the check was made by other code, sizes or plan")
        else:
            out[name] = _state(check[name]["passed"] is True, check=check[name])
    for name in ("K3", "K4"):
        out[name] = {k: r[name] for k, r in found.rows.items()}
    out["K6"] = _state(None) if recount is None else mark_recount(found.flat, recount)
    out["K7"] = _state(None) if recount is None else mark_closed_form(found, recount)
    return out


def enumerated(f: FloatArray, o: FloatArray, event: Event) -> float:
    """``P_split`` by going through every selection and every threshold: small pools only."""
    left = np.array(list(itertools.combinations(range(o.size), o.size - event.others)), dtype=int)
    reached = total = 0
    for pick in itertools.combinations(f.tolist(), event.cases):
        any_ = np.zeros(left.shape[0], dtype=np.bool_)
        for threshold in {*pick, *o.tolist()}:
            if sum(v >= threshold for v in pick) >= event.hits:
                flag = o >= threshold
                any_ |= np.count_nonzero(flag) - flag[left].sum(axis=1) <= event.false
        reached += int(np.count_nonzero(any_))
        total += any_.size
    return reached / total


def _without_repeats(rng: np.random.Generator, pool: int, size: int, rows: int) -> IntArray:
    """``rows`` selections of ``size`` different cases of a pool."""
    if 4 * pool < size**2:  # most draws would hold a repeat
        return np.array([rng.permutation(pool)[:size] for _ in range(rows)])
    out = np.sort(rng.integers(pool, size=(rows, size)), axis=1)
    while (again := np.flatnonzero((out[:, 1:] == out[:, :-1]).any(axis=1))).size:
        out[again] = np.sort(rng.integers(pool, size=(again.size, size)), axis=1)
    return out


def mark_formula(work: Path, selections: int = 200_000) -> dict[str, Any]:
    """K5, over the judged cases of the three cells with the largest ``P_split`` for n3."""
    rng, event = generator(0, made.CHECK, made.CHECK_BATCH), SPLITS["p57"]
    small: list[dict[str, float]] = []
    while sum(0.01 < r["every_selection"] < 0.99 for r in small) < 3:
        # whole numbers and many zeros; drawn until three pools have a chance worth comparing
        f = np.append(rng.integers(1, 8, 12), 0).astype(np.float64)
        o = np.maximum(rng.integers(-60, 7, 59), 0).astype(np.float64)
        small.append({"formula": p_split(f, o), "every_selection": enumerated(f, o, event)})
    exact = all(abs(r["formula"] - r["every_selection"]) <= 1e-12 for r in small)
    # Without a label to depend on: two pools spread evenly over the same values, so large that
    # drawing without replacement makes no difference above 0.04 %.
    n = 1_000_000
    blind = p_split((np.arange(n) + 0.25) / n, (np.arange(n) + 0.75) / n)
    tail = float(stats.hypergeom.sf(9, 68, 11, 14))
    rows = []
    for cell in CELLS:
        keep = made.column(work, 2, cell, "has_index")
        label, n3 = made.column(work, 1, cell, "label"), made.column(work, 2, cell, "n3")
        f, o = (n3[keep & (label == k)] for k in (FORESHOCK, OTHER))
        if f.size >= event.cases and o.size >= event.others:
            rows.append((p_split(f, o), cell.name, f, o))
    drawn = []
    for p, name, f, o in sorted(rows, key=lambda r: -r[0])[:3]:
        second = np.sort(f[_without_repeats(rng, f.size, event.cases, selections)], axis=1)[:, 1]
        others = o[_without_repeats(rng, o.size, event.others, selections)]
        hits = float(np.mean(np.count_nonzero(others >= second[:, None], axis=1) <= event.false))
        error = math.sqrt(p * (1.0 - p) / selections)
        row = {"cell": name, "formula": p, "drawn": hits, "standard_error": error}
        drawn.append({**row, "passed": abs(hits - p) <= 4.0 * error})
    even = abs(blind / tail - 1.0) <= 1e-3
    return {
        "passed": bool(exact and even and all(r["passed"] for r in drawn)),
        "every_selection": {"passed": exact, "pools": small},
        "label_free": {"passed": even, "formula": blind, "hypergeometric_tail": tail},
        "drawn_selections": drawn,
    }


# --------------------------------------------------------------------------- command line
def judge(work: Path, cases: Columns, check: Any, reference: Any, recount: Any) -> dict[str, Any]:
    found = Measured(cases)
    marks = marks_of(found, check, reference, recount)
    plan = {n: sha256_hex((made.PLAN / n).read_bytes()) for n in ("plan.md", "formats.md")}
    return {
        "synthetic": True,
        "label": made.SYNTHETIC,
        "plan": {f"experiments/_waveform-null/{n}": digest for n, digest in plan.items()},
        "stamp": made.stamp(),
        "processor_hours": made.spent_seconds(work) / 3600.0,
        "cells": found.rows,
        "table": result_table(found),
        "crossings": crossings(found),
        "h0": {k.removeprefix("h0|"): v for k, v in found.flat.items() if k.startswith("h0|")},
        "power": power_table(found),
        "marks": marks,
        "words": words(found, marks),
        "arm_H": {
            "note": "One free choice made knowing the outcome. Nothing suggests this was done.",
            **{k: v for k, v in found.flat.items() if "|Qs_H|" in k and "|plain|" in k},
        },
        "flat": found.flat,
        "limits": found.limits,
    }


def _read(path: Path | None) -> Any:
    return None if path is None else json.loads(path.read_text(encoding="utf-8"))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Judge the SYNTHETIC waveform clustering null")
    for name, needed in (
        ("work", True), ("check", True), ("reference", False), ("recount", False), ("out", True),
        ("cases", True),
    ):  # fmt: skip
        parser.add_argument(f"--{name}", type=Path, required=needed)
    args = parser.parse_args(argv)
    if not made.finished(args.work):
        sys.stderr.write("SYNTHETIC: the programme is not finished, so nothing is judged\n")
        return 3
    cases = collect(args.work)
    result = judge(
        args.work, cases, *(_read(p) for p in (args.check, args.reference, args.recount))
    )
    args.cases.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(args.cases, allow_pickle=False, **cases)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=1, allow_nan=False) + "\n", encoding="utf-8")
    states = {k: v["state"] for k, v in result["marks"].items() if "state" in v}
    sys.stdout.write(f"SYNTHETIC: {json.dumps(states)}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

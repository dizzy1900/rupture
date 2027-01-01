"""Which recorded events a "positive" fit counts, and how much of the rate it is charged for.

After a recorded event, a larger one is unlikely to be missed. So the events larger than the last
recorded one can be used without knowing what the catalogue misses. This is **this project's
construction** from the principle stated in the abstracts of ETAS-positive (van der Elst & Hainzl
2026) and of b-positive (van der Elst 2021). Neither paper could be opened (ADR-0107).

Two readings, each a :class:`PositiveDesign`:

:func:`next_event`
    A row counts if its bin is above that of the last earlier row. Between rows the rate is charged
    by ``q``, the share of magnitudes that would count.
:func:`next_larger_event`
    Every row opens an interval that ends at the next larger row. A row counts once for each
    interval it ends, and the rate is charged by the sum of ``q`` over the open intervals.

Both look only backwards: what is charged at an instant depends on strictly earlier rows. Both are
right only where a recorded event proves that nothing larger is being missed, which fails if
detection differs from place to place.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Callable, Iterator
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from rupture.domain.recorded_events import BinnedMagnitudeLaw

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]


@dataclass(frozen=True, slots=True)
class PositiveDesign:
    """How often each row counts, and the share of the rate charged between instants."""

    count: IntArray
    """Per row, in the order given: 0 for a row that is not counted."""
    edges: FloatArray
    """The window's start, every instant of a row inside it, and its end."""
    charged: FloatArray
    """Per gap between edges: what the total rate is multiplied by."""


def _instants(days: FloatArray) -> Iterator[slice]:
    """Rows sharing an instant, together: none of them is earlier than another."""
    cuts = np.flatnonzero(np.diff(days) > 0.0) + 1
    bounds = [0, *cuts.tolist(), days.size]
    for a, b in itertools.pairwise(bounds):
        if b > a:
            yield slice(a, b)


def _tail(law: BinnedMagnitudeLaw) -> FloatArray:
    """``P(bin >= l)`` for ``l`` from 0 to one past the top bin, where it is 0."""
    return np.append(law.tail(), 0.0)


def _checked(days: npt.ArrayLike, bins: npt.ArrayLike) -> tuple[FloatArray, IntArray]:
    t, k = np.asarray(days, dtype=np.float64), np.asarray(bins, dtype=np.int64)
    if t.ndim != 1 or t.shape != k.shape:
        msg = "days and bins must be one-dimensional and equal in length"
        raise ValueError(msg)
    if np.any(np.diff(t) < 0.0):
        msg = "rows must be in time order: the order is the information"
        raise ValueError(msg)
    return t, k


def last_recorded_bin(days: npt.ArrayLike, bins: npt.ArrayLike) -> IntArray:
    """The bin of the last strictly earlier row, -1 where there is none. Of several rows at that
    instant, the largest."""
    t, k = _checked(days, bins)
    out, last = np.empty(t.size, dtype=np.int64), -1
    for rows in _instants(t):
        out[rows] = last
        last = int(k[rows].max())
    return out


def _over_window(
    days: FloatArray,
    window: tuple[float, float],
    first: float,
    after: Callable[[slice], float],
    count: IntArray,
) -> PositiveDesign:
    lo, hi = window
    if not hi > lo:
        msg = f"window must have positive length, got [{lo}, {hi})"
        raise ValueError(msg)
    edges, charged, now = [lo], [], first
    for rows in _instants(days):
        t = float(days[rows.start])
        if t >= hi:
            break
        if t > edges[-1]:
            edges.append(t)
            charged.append(now)
        now = after(rows)
    edges.append(hi)
    charged.append(now)
    counted = np.where((days >= lo) & (days < hi), count, 0)
    return PositiveDesign(counted, np.asarray(edges), np.asarray(charged))


def next_event(
    days: npt.ArrayLike,
    bins: npt.ArrayLike,
    law: BinnedMagnitudeLaw,
    window: tuple[float, float],
) -> PositiveDesign:
    """A row counts if it is at least one bin above the last earlier row, or is the first."""
    t, k = _checked(days, bins)
    q = _tail(law)
    count = (k > last_recorded_bin(t, k)).astype(np.int64)
    return _over_window(t, window, float(q[0]), lambda rows: float(q[k[rows].max() + 1]), count)


def next_larger_event(
    days: npt.ArrayLike,
    bins: npt.ArrayLike,
    law: BinnedMagnitudeLaw,
    window: tuple[float, float],
) -> PositiveDesign:
    """A row counts once for each earlier row that no row between them has exceeded and it does.

    Intervals open when the window begins count from there, those open at its end up to there. The
    sum is a composite of partial likelihoods and not one itself: its curvature is no variance."""
    t, k = _checked(days, bins)
    q = _tail(law)
    waiting: list[int] = []  # bins of the open intervals, never rising
    count = np.zeros(t.size, dtype=np.int64)
    total: dict[int, float] = {}
    for rows in _instants(t):
        largest = int(k[rows].max())
        for row in range(rows.start, rows.stop):
            smaller = itertools.takewhile(k[row].__gt__, reversed(waiting))
            count[row] = sum(1 for _ in smaller)
        while waiting and waiting[-1] < largest:
            waiting.pop()
        # Rows of one instant cannot end each other's intervals.
        waiting += sorted((int(b) for b in k[rows]), reverse=True)
        total[rows.start] = math.fsum(float(q[b + 1]) for b in waiting)
    return _over_window(t, window, 0.0, lambda rows: total[rows.start], count)


def beta_from_excess(days: npt.ArrayLike, bins: npt.ArrayLike, delta_m: float) -> float:
    """``beta`` from how far each row that counts exceeds the last one. It needs no curve.

    The binned maximum-likelihood estimate for an uncapped Gutenberg-Richter law."""
    t, k = _checked(days, bins)
    last = last_recorded_bin(t, k)
    kept = (last >= 0) & (k > last)
    if not kept.any() or not (mean := float(np.mean(k[kept] - last[kept] - 1))) > 0.0:
        msg = "no row exceeds the last one by more than a bin: beta has no estimate"
        raise ValueError(msg)
    return math.log1p(1.0 / mean) / delta_m


__all__ = [
    "PositiveDesign",
    "beta_from_excess",
    "last_recorded_bin",
    "next_event",
    "next_larger_event",
]

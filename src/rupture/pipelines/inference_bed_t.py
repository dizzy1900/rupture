"""SYNTHETIC. Bed T of the stage 2 calibration: windows that depend on the ones before them.

The frozen file is ``experiments/_inference-calibration/2026-12-26-stage-2.yaml``, key ``bed_T``.
This module drives the batched ETAS simulator (ADR-0083) as that file's ``simulator_call`` says,
and computes ``mu_w``, a window's expected target count given its history, without it.

It sits in ``pipelines`` because ``scoring`` may not import an adapter. What it hands over is arrays
of counts and expected counts; every statistic is computed from those elsewhere. It prints nothing.

Windows are numbered from 1 in the frozen file and in its seed strings. Arrays returned here are
indexed from 0, so window ``w`` is row ``w - 1``.
"""

from __future__ import annotations

import json
import math
import os
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from numpy.polynomial import chebyshev, legendre
from numpy.typing import NDArray
from scipy.integrate import quad
from shapely.geometry import Polygon, box

from rupture.adapters.forecasting.etas_batch import (
    ContinuationProblem,
    EtasLaw,
    ObservedSources,
    SimulationResult,
    simulate_continuations,
)
from rupture.adapters.forecasting.grid import Lattice
from rupture.adapters.forecasting.leakage import LeakageError
from rupture.scoring.calibration.stage2_frozen import BED_T_VARIANTS, Clock, TemporalLaw

IntArray = NDArray[np.int64]
FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]

SeedOf = Callable[[str], int]
"""The simulator's seed for one purpose string, the row, configuration and batch being fixed."""

NODES = 64
"""Quadrature and collocation points of :class:`ConditionalMean`. Doubling them halves its steps."""

_CELL_DEGREES = 1e12
_ONE_CELL = Lattice(
    cell_size_deg=_CELL_DEGREES,
    lon0=-_CELL_DEGREES / 2.0,
    lat0=-_CELL_DEGREES / 2.0,
    origins=((-_CELL_DEGREES / 2.0, -_CELL_DEGREES / 2.0),),
    index_of={(0, 0): 0},
)
_BIN_WIDTH = 0.1
_POLYGON: Polygon = box(-0.5, -0.5, 0.5, 0.5)  # background events are placed here; unused
_ISSUE = datetime(2000, 1, 1, tzinfo=UTC)  # the simulator asks for one and draws nothing from it


class BedTError(RuntimeError):
    """A run did something the frozen file does not allow. None of its numbers may be used."""


# ---------------------------------------------------------------- the simulator
def etas_law(law: TemporalLaw) -> EtasLaw:
    """The simulator's law whose ``amplitude`` is ``A``. Its spatial constants only place events."""
    return EtasLaw(
        k0=law.amplitude / math.pi,
        a=law.alpha,
        c=law.c,
        omega=law.omega,
        tau=law.tau,
        d=1.0,
        gamma=0.0,
        rho=1.0,
        beta=law.beta,
        mu=law.mu_per_day,
        m0=law.m0,
        m_upper=law.m_max,
    )


def assert_whole(result: SimulationResult) -> SimulationResult:
    """Refuse a run with a stray, non-finite or censored event: its counts would be too small."""
    stray = int((result.events - result.events_in_lattice).sum())
    if stray or result.non_finite_coordinates or result.n_censored:
        msg = (
            f"{stray} event(s) outside the cell, {result.non_finite_coordinates} without finite "
            f"coordinates, {result.n_censored} censored catalogue(s)"
        )
        raise BedTError(msg)
    return result


def _continue(
    law: EtasLaw,
    ages: FloatArray,
    magnitudes: FloatArray,
    *,
    horizon_days: float,
    target_edge: float,
    n_catalogs: int,
    seed: int,
    keep_events: bool = False,
) -> SimulationResult:
    origin = np.zeros(ages.size)
    problem = ContinuationProblem(
        law=law,
        sources=ObservedSources(ages, origin, origin, magnitudes, np.ones(ages.size)),
        issue_time=_ISSUE,
        horizon_days=horizon_days,
        polygon_lat_lon=_POLYGON,
        area_km2=1.0,
        lattice=_ONE_CELL,
        magnitude_edges=(target_edge,),
        magnitude_width=_BIN_WIDTH,
    )
    return assert_whole(
        simulate_continuations(
            problem,
            n_catalogs=n_catalogs,
            seed=seed,
            max_events_per_catalog=None,
            background="uniform_degrees",
            keep_events=keep_events,
        )
    )


# ---------------------------------------------------------------- schedules
@dataclass(frozen=True)
class History:
    """Every event of one simulated schedule, in time order. ``times`` are days from the start."""

    times: FloatArray
    magnitudes: FloatArray

    def __post_init__(self) -> None:
        if self.times.shape != self.magnitudes.shape or np.any(np.diff(self.times) < 0.0):
            msg = "a history is two columns of equal length in time order"
            raise ValueError(msg)


@dataclass(frozen=True)
class BedT:
    """The bed for one exponent set."""

    law: TemporalLaw
    clock: Clock

    @property
    def starts(self) -> FloatArray:
        """The issue time of every window."""
        return np.array([self.clock.start(w) for w in range(1, self.clock.n_windows + 1)])

    # ------------------------------------------------------------ histories
    def histories(self, variant: str, seed_of: SeedOf, n_schedules: int) -> tuple[History, ...]:
        """Schedules ``0 .. n_schedules - 1`` of one batch."""
        if variant not in BED_T_VARIANTS:
            msg = f"unknown variant {variant!r}"
            raise ValueError(msg)
        none = np.zeros(0)
        parts = [self._events(none, none, 0.0, seed_of("history"), n_schedules)]
        if variant == "aftershock_1h":
            planted = np.array([self.law.planted_magnitude])
            gap = np.array([self.clock.planted_gap_days])
            begins = self.clock.planted_day + self.clock.planted_gap_days
            parts.append([History(np.array([self.clock.planted_day]), planted)] * n_schedules)
            parts.append(self._events(gap, planted, begins, seed_of("planted"), n_schedules))
        return tuple(_merge(pieces) for pieces in zip(*parts, strict=True))

    def _events(
        self, ages: FloatArray, magnitudes: FloatArray, begins: float, seed: int, n: int
    ) -> list[History]:
        """A continuation from day ``begins`` to the end; the background is in the first alone."""
        law = etas_law(self.law)
        if ages.size:
            law = replace(law, mu=0.0)
        table = _continue(
            law,
            ages,
            magnitudes,
            horizon_days=self.clock.end - begins,
            target_edge=self.law.target_edge,
            n_catalogs=n,
            seed=seed,
            keep_events=True,
        ).table
        if table is None:  # pragma: no cover - keep_events was asked for
            raise BedTError("the simulator kept no events")
        cuts = np.searchsorted(table.catalog, np.arange(1, n))
        times = np.split(table.time_days + begins, cuts)
        return [History(t, m) for t, m in zip(times, np.split(table.magnitude, cuts), strict=True)]

    # ------------------------------------------------------------ windows
    def _window_of(self, history: History) -> IntArray:
        """Row of each event's window; -1 before the first and ``n_windows`` after the last."""
        edges = np.append(self.starts, self.clock.end)
        return np.searchsorted(edges, history.times, side="right").astype(np.int64) - 1

    def window_counts(self, history: History) -> IntArray:
        """Target events in each half-open window."""
        window = self._window_of(history)
        n = self.clock.n_windows
        scored = (history.magnitudes >= self.law.target_edge) & (window >= 0) & (window < n)
        return np.bincount(window[scored], minlength=n).astype(np.int64)

    def largest_magnitudes(self, history: History) -> FloatArray:
        """Largest magnitude in each window, ``-inf`` where it is empty (DOM-T selects on it)."""
        window = self._window_of(history)
        inside = (window >= 0) & (window < self.clock.n_windows)
        out = np.full(self.clock.n_windows, -np.inf)
        np.maximum.at(out, window[inside], history.magnitudes[inside])
        return out

    def sources(self, history: History, w: int) -> tuple[FloatArray, FloatArray]:
        """Ages and magnitudes of every event strictly before the issue of window ``w`` (from 1)."""
        if not 1 <= w <= self.clock.n_windows:
            msg = f"window {w} is not in 1..{self.clock.n_windows}"
            raise ValueError(msg)
        issue = self.clock.start(w)
        n = int(np.searchsorted(history.times, issue, side="left"))
        ages = issue - history.times[:n]
        if np.any(ages <= 0.0) or np.any(history.times[n:] < issue):
            msg = f"the history of window {w} is not exactly the events before day {issue}"
            raise LeakageError(msg)
        return ages, history.magnitudes[:n]

    # ------------------------------------------------------------ forecasts
    def forecast_counts(self, history: History, w: int, *, seed: int, size: int) -> IntArray:
        """Target counts of ``size`` catalogues drawn from the true law of window ``w``."""
        ages, magnitudes = self.sources(history, w)
        result = _continue(
            etas_law(self.law),
            ages,
            magnitudes,
            horizon_days=self.clock.window_days,
            target_edge=self.law.target_edge,
            n_catalogs=size,
            seed=seed,
        )
        return result.events_scored

    def reference_sets(self, history: History, s: int, seed_of: SeedOf, size: int) -> IntArray:
        """``(W, size)`` counts for schedule ``s`` of its batch."""
        windows = range(1, self.clock.n_windows + 1)
        return self._sets(history, {w: seed_of(f"reference:{s}:{w}") for w in windows}, size)

    def extension_sets(
        self, history: History, s: int, near: BoolArray, seed_of: SeedOf, size: int
    ) -> IntArray:
        """The *further* catalogues of the windows marked in ``near``, one row for each, in order.

        ``near`` is ``CountReference.needs_extension``. ``size`` is ``J1 - J0``.
        """
        if near.shape != (self.clock.n_windows,):
            msg = f"expected one flag per window, got shape {near.shape}"
            raise ValueError(msg)
        windows = [int(row) + 1 for row in np.flatnonzero(near)]
        return self._sets(history, {w: seed_of(f"extension:{s}:{w}") for w in windows}, size)

    def _sets(self, history: History, seeds: Mapping[int, int], size: int) -> IntArray:
        """One row of catalogues for each window that has a seed."""
        out = np.empty((len(seeds), size), dtype=np.int64)
        for row, (w, seed) in zip(out, seeds.items(), strict=True):
            row[:] = self.forecast_counts(history, w, seed=seed, size=size)
        return out


def _merge(pieces: tuple[History, ...]) -> History:
    times = np.concatenate([p.times for p in pieces])
    order = np.argsort(times, kind="stable")
    return History(times[order], np.concatenate([p.magnitudes for p in pieces])[order])


# ---------------------------------------------------------------- the conditional mean
def target_share(law: TemporalLaw) -> float:
    """``q``: the chance that an event is a target."""
    below = math.expm1(-law.beta * (law.target_edge - law.m0))
    return 1.0 + below / -math.expm1(-law.beta * (law.m_max - law.m0))


def offspring_scale(law: TemporalLaw) -> float:
    """``n0 = A E[exp(alpha (m - m0))]``; ``m_max`` may be infinite when ``alpha < beta``."""
    gap, span = law.alpha - law.beta, law.m_max - law.m0
    mean = law.beta * math.expm1(gap * span) / gap / -math.expm1(-law.beta * span)
    return law.amplitude * mean


def branching_ratio(law: TemporalLaw, days: float = math.inf) -> float:
    """Expected direct offspring of an average event within ``days`` of it."""
    end = math.log1p(min(days, 60.0 * law.tau) / law.c)  # the taper leaves e^-60 beyond that

    def rate(x: float) -> float:
        return math.exp(-law.omega * x - law.c * math.expm1(x) / law.tau)

    kernel = quad(rate, 0.0, end, epsabs=0.0, epsrel=1e-10, limit=200)[0]
    return float(offspring_scale(law) * law.c**-law.omega * kernel)


class ConditionalMean:
    """``mu_w`` for one law and window length, shared by every history.

    ``M(r)``, the targets expected in the cascade of a new event with ``r`` days left, solves the
    linear equation in the frozen file. It is a Chebyshev series in ``log(1 + r / c)`` fixed by
    ``nodes`` collocation points. A source of age ``a`` then contributes its productivity times
    ``H(a)``, the integral over the window of its direct rate times ``M(days left)``; ``H`` is a
    second series, in ``log(a + c)``. Every integral is split at its middle and taken in log time
    from each end, where one factor varies fast and the other does not. The simulator's code is not
    used, so that each can check the other.
    """

    def __init__(
        self, law: TemporalLaw, window_days: float, oldest_days: float, nodes: int = NODES
    ) -> None:
        self.law, self.nodes = law, nodes
        self.window_days, self.oldest_days = window_days, oldest_days
        self._x, self._weight = legendre.leggauss(nodes)
        points = chebyshev.chebpts1(nodes)
        basis = chebyshev.chebvander(points, nodes - 1)

        self._log_reach = math.log1p(window_days / law.c)
        reach = law.c * np.expm1(self._log_reach * (points + 1.0) / 2.0)
        convolved = np.stack([self._convolve(0.0, r, self._kernel) for r in reach])
        self._cascade = np.linalg.solve(
            basis - offspring_scale(law) * convolved, np.full(nodes, target_share(law))
        )

        self._log_age = math.log1p(oldest_days / law.c)
        ages = law.c * np.expm1(self._log_age * (points + 1.0) / 2.0)
        per_source = np.stack([self._convolve(a, window_days, self._kernel) for a in ages])
        self._per_source = np.linalg.solve(basis, per_source @ self._cascade)
        flat = self._convolve(0.0, window_days, np.ones_like)
        self.background = float(law.mu_per_day * (flat @ self._cascade))
        """Expected targets of a window with no history."""

    def _kernel(self, t: FloatArray) -> FloatArray:
        law = self.law
        return np.asarray((t + law.c) ** (-1.0 - law.omega) * np.exp(-t / law.tau))

    def _convolve(
        self, age: float, reach: float, rate: Callable[[FloatArray], FloatArray]
    ) -> FloatArray:
        """Row ``k`` of ``integral over s in (0, reach) of rate(age + s) T_k(reach - s) ds``."""
        half, c = 0.5 * reach, self.law.c
        early, d_early = self._log_nodes(half, age + c)
        late, d_late = self._log_nodes(half, c)
        elapsed = np.concatenate([early, reach - late])
        left = np.concatenate([reach - early, late])
        weights = np.concatenate([d_early, d_late]) * rate(age + elapsed)
        place = 2.0 * np.log1p(left / c) / self._log_reach - 1.0
        return np.asarray(weights @ chebyshev.chebvander(place, self.nodes - 1))

    def _log_nodes(self, length: float, scale: float) -> tuple[FloatArray, FloatArray]:
        """Nodes and weights on ``(0, length)``, even in ``log(scale + t)``."""
        reach = math.log1p(length / scale)
        t = scale * np.expm1(0.5 * reach * (self._x + 1.0))
        return t, 0.5 * reach * self._weight * (scale + t)

    def cascade(self, days_left: FloatArray) -> FloatArray:
        """``M(r)``."""
        place = 2.0 * np.log1p(days_left / self.law.c) / self._log_reach - 1.0
        return np.asarray(chebyshev.chebval(place, self._cascade))

    def of_sources(self, ages: FloatArray, magnitudes: FloatArray) -> float:
        """``mu_w`` from the ages and magnitudes of everything before the issue."""
        if ages.size and not (ages.min() > 0.0 and ages.max() <= self.oldest_days):
            msg = f"ages must lie in (0, {self.oldest_days}]"
            raise ValueError(msg)
        law = self.law
        place = 2.0 * np.log1p(ages / law.c) / self._log_age - 1.0
        productivity = law.amplitude * np.exp(law.alpha * (magnitudes - law.m0))
        return self.background + float(productivity @ chebyshev.chebval(place, self._per_source))

    def of_windows(self, bed: BedT, history: History) -> FloatArray:
        """``mu_w`` of every window of one schedule."""
        windows = range(1, bed.clock.n_windows + 1)
        return np.array([self.of_sources(*bed.sources(history, w)) for w in windows])


def conditional_mean(bed: BedT, nodes: int = NODES) -> ConditionalMean:
    """The solver for one bed."""
    return ConditionalMean(bed.law, bed.clock.window_days, bed.clock.end, nodes)


def step_halving_change(
    bed: BedT, histories: Sequence[History], tolerance: float, nodes: int = NODES
) -> float:
    """Largest relative change of any ``mu_w`` when the steps are halved; raises above the limit."""
    coarse, fine = conditional_mean(bed, nodes), conditional_mean(bed, 2 * nodes)
    worst = 0.0
    for history in histories:
        a, b = coarse.of_windows(bed, history), fine.of_windows(bed, history)
        worst = max(worst, float(np.max(np.abs(b - a) / a)))
    if not worst <= tolerance:
        msg = f"halving the steps moves a conditional mean by {worst:.2g} of itself"
        raise BedTError(msg)
    return worst


# ---------------------------------------------------------------- histories on disk
def save_histories(path: Path, histories: Sequence[History], origin: Mapping[str, object]) -> None:
    """Write one batch atomically, outside any repository. ``origin`` says what produced it."""
    place = path.resolve()
    if any((parent / ".git").exists() for parent in place.parents):
        msg = f"{path} lies inside a git repository"
        raise ValueError(msg)
    place.parent.mkdir(parents=True, exist_ok=True)
    partial = place.with_name(f"{place.name}.{os.getpid()}.partial")
    with partial.open("wb") as handle:
        np.savez(
            handle,
            origin=np.array(json.dumps({"label": "SYNTHETIC", **origin}, sort_keys=True)),
            sizes=np.array([h.times.size for h in histories], dtype=np.int64),
            times=np.concatenate([h.times for h in histories]),
            magnitudes=np.concatenate([h.magnitudes for h in histories]),
        )
    os.replace(partial, place)


def load_histories(path: Path, origin: Mapping[str, object]) -> tuple[History, ...]:
    """Read a batch back; refuses a file that says it was produced by anything else."""
    with np.load(path, allow_pickle=False) as held:
        if str(held["origin"]) != json.dumps({"label": "SYNTHETIC", **origin}, sort_keys=True):
            msg = f"{path} holds another batch: {held['origin']}"
            raise ValueError(msg)
        cuts = np.cumsum(held["sizes"])[:-1]
        times, magnitudes = np.split(held["times"], cuts), np.split(held["magnitudes"], cuts)
    return tuple(History(t, m) for t, m in zip(times, magnitudes, strict=True))

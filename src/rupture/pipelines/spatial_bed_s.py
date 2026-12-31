"""SYNTHETIC. Bed S of the spatial calibration: the ETAS simulator, with its space.

The frozen file is ``experiments/_inference-calibration/2026-12-31-spatial-v2.yaml``. Histories come
from ``spatial_sizes.schedules``. The forecasts are a fast version of the calculated counts of
ADR-0077, good enough to compare places and checked against the exact ones by row IMP-GRID. It
prints nothing.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from functools import cached_property

import numpy as np
from numpy.typing import NDArray
from scipy import fft

from rupture.adapters.forecasting.etas_batch import EARTH_RADIUS_KM, EtasLaw, ObservedSources
from rupture.pipelines.inference_bed_t import ConditionalMean, target_share
from rupture.pipelines.spatial_sizes import (
    BURN_IN_DAYS,
    N_WINDOWS,
    WINDOW_DAYS,
    Schedule,
    Setting,
    window_of,
)
from rupture.scoring.calibration.spatial_votes import (
    Spatial,
    Votes,
    cluster_votes,
    tally,
    window_votes,
)
from rupture.scoring.calibration.stage2_frozen import TemporalLaw

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]
BoolArray = NDArray[np.bool_]

RIVALS = ("refit", "uniform", "narrow", "wide", "block")
TIES = ("tie_width", "tie_block")
PAIRS = (*RIVALS, *TIES)
"""In a rival pair, A is ``true`` and B the rival."""

_MARGIN = 20  # cells around the region's box in which past events still count
_CLASS = 0.25  # of magnitude, for the kernels
_TIERS = ((0, 40, 6), (40, 500, 2))
"""Sources by rank of strength, and the cells around each in which its own place and width are used.
The rest sit anywhere in their cell. With 40 sources in all, IMP-GRID failed on 2026-12-31."""
_NEAR = max(near for _, _, near in _TIERS)
_NODES = (np.arange(4) + 0.5) / 4.0 - 0.5  # along each side of a cell
_KM_PER_DEGREE = 2.0 * math.pi * EARTH_RADIUS_KM / 360.0
_OLDEST = BURN_IN_DAYS + N_WINDOWS * WINDOW_DAYS


def temporal_law(where: Setting) -> TemporalLaw:
    """The law without its space, for the exact total of a window (stage 2's solver)."""
    law = where.law
    if law.m_upper is None:  # pragma: no cover - the setting declares one
        raise ValueError("a maximum magnitude is needed")
    return TemporalLaw(
        amplitude=law.amplitude,
        alpha=law.alpha,
        beta=law.beta,
        c=law.c,
        omega=law.omega,
        tau=law.tau,
        mu_per_day=law.mu * where.area_km2,
        m0=law.m0,
        m_max=law.m_upper,
        target_edge=where.target_edge,
        planted_magnitude=math.nan,
    )


@dataclass(frozen=True)
class Grid:
    """The region's cells inside a larger rectangle, and the distances between them."""

    where: Setting

    @cached_property
    def index(self) -> IntArray:
        """Column and row of every cell of the region in the larger rectangle."""
        lattice = self.where.lattice
        origin = np.array(lattice.origins) - (lattice.lon0, lattice.lat0)
        return np.rint(origin / lattice.cell_size_deg).astype(np.int64) + _MARGIN

    @cached_property
    def shape(self) -> tuple[int, int]:
        """Rows and columns."""
        columns, rows = self.index.max(axis=0) + 1 + _MARGIN
        return int(rows), int(columns)

    @cached_property
    def km(self) -> tuple[float, float]:
        """Size of a cell, east-west (at the region's middle latitude) and north-south."""
        lattice = self.where.lattice
        latitude = np.mean([o[1] for o in lattice.origins]) + lattice.cell_size_deg / 2.0
        north = _KM_PER_DEGREE * lattice.cell_size_deg
        return north * math.cos(math.radians(float(latitude))), north

    @cached_property
    def padded(self) -> tuple[int, int]:
        rows, columns = (fft.next_fast_len(2 * n - 1, real=True) for n in self.shape)
        return int(rows), int(columns)

    @cached_property
    def distance_km(self) -> FloatArray:
        """Between the centres of the region's cells."""
        x = self.index[:, 0] * self.km[0]
        y = self.index[:, 1] * self.km[1]
        return np.asarray(np.hypot(x[:, None] - x, y[:, None] - y))

    def place(self, longitude: FloatArray, latitude: FloatArray) -> tuple[FloatArray, FloatArray]:
        """Column and row, as real numbers whose whole part is the cell."""
        lattice = self.where.lattice
        return (
            (longitude - lattice.lon0) / lattice.cell_size_deg + _MARGIN,
            (latitude - lattice.lat0) / lattice.cell_size_deg + _MARGIN,
        )

    def region(self, field: FloatArray) -> FloatArray:
        return np.asarray(field[..., self.index[:, 1], self.index[:, 0]])

    @cached_property
    def flat(self) -> FloatArray:
        """The uniform background, summing to 1, on the larger rectangle."""
        out = np.zeros(self.shape)
        out[self.index[:, 1], self.index[:, 0]] = 1.0 / self.index.shape[0]
        return out


def _density(square: FloatArray, width: FloatArray | float, rho: float) -> FloatArray:
    """The power-law kernel per km^2 at a squared distance."""
    return np.asarray(rho / (math.pi * width) * (1.0 + square / width) ** (-1.0 - rho))


class FastForecast:
    """Cell probabilities of every window for one parameter set and one or more kernel widths."""

    def __init__(self, grid: Grid, widths: tuple[float, ...] = (1.0,)) -> None:
        self.grid, self.widths = grid, widths
        self.law: EtasLaw = grid.where.law
        temporal = temporal_law(grid.where)
        self._mean = ConditionalMean(temporal, WINDOW_DAYS, _OLDEST)
        self._share = target_share(temporal)
        top = self.law.m_upper or math.inf
        self._edges = np.arange(self.law.m0, top + _CLASS, _CLASS)
        self._middle = self._edges[:-1] + _CLASS / 2.0
        self._log_age = np.linspace(math.log(self.law.c), math.log(_OLDEST + self.law.c), 4000)
        self._direct = self._direct_table()
        held = [self._transforms(f) for f in widths]
        self._kernels = np.stack([k for k, _ in held])
        self._patches = np.stack([patch for _, patch in held])
        self._later = self._mean_kernels()

    # ------------------------------------------------------------ time
    def _direct_table(self) -> FloatArray:
        """Direct offspring in the window per unit of productivity, by age."""
        ages = np.maximum(np.exp(self._log_age) - self.law.c, 1e-12)
        zero = np.zeros(ages.size)
        base = np.full(ages.size, self.law.m0)
        sources = ObservedSources(ages, zero, zero, base, np.ones(ages.size))
        return _direct_means(self.law, sources)

    def _totals(self, ages: FloatArray, magnitudes: FloatArray) -> tuple[FloatArray, float]:
        """Direct offspring of each source, and all descendants of all of them, in the window."""
        productivity = self.law.amplitude * np.exp(self.law.alpha * (magnitudes - self.law.m0))
        direct = productivity * np.interp(np.log(ages + self.law.c), self._log_age, self._direct)
        targets = self._mean.of_sources(ages, magnitudes) - self._mean.background
        return direct, targets / self._share

    # ------------------------------------------------------------ space
    def _transforms(self, factor: float) -> tuple[FloatArray, FloatArray]:
        """The kernel of each magnitude class at ``factor`` times its width: its transform, and
        its values on the cells near the source."""
        rows, columns = self.grid.padded
        x = fft.fftfreq(columns, 1.0 / columns) * self.grid.km[0]
        y = fft.fftfreq(rows, 1.0 / rows) * self.grid.km[1]
        # a source is anywhere in its cell and so is the offspring: average over both
        steps = (np.arange(-4, 5)) / 5.0
        weight = 1.0 - np.abs(steps)
        weight /= weight.sum()
        out, patches = [], []
        near = np.arange(-_NEAR, _NEAR + 1)
        for m in self._middle:
            width = factor * self.law.d * math.exp(self.law.gamma * (m - self.law.m0))
            field = np.zeros((rows, columns))
            for i, u in enumerate(steps):
                for j, v in enumerate(steps):
                    square = (x + u * self.grid.km[0]) ** 2 + (
                        y[:, None] + v * self.grid.km[1]
                    ) ** 2
                    field += weight[i] * weight[j] * _density(square, width, self.law.rho)
            field *= self.grid.km[0] * self.grid.km[1]
            out.append(fft.rfft2(field))
            patches.append(field[np.ix_(near, near)])
        return np.stack(out), np.stack(patches)

    def _mean_kernels(self) -> FloatArray:
        """The kernel of an average parent, weighted by its offspring."""
        gap = self.law.alpha - self.law.beta
        weight = np.diff(np.exp(gap * np.minimum(self._edges - self.law.m0, 60.0))) / gap
        weight = weight / weight.sum()
        return np.asarray(np.einsum("c,wcij->wij", weight, self._kernels))

    # ------------------------------------------------------------ one window
    def window(self, events: Schedule, w: int) -> FloatArray:
        """``(widths, cells)``: probabilities of the region's cells in window ``w`` (from 0)."""
        grid, law = self.grid, self.law
        issue = BURN_IN_DAYS + WINDOW_DAYS * w
        past = events.time < issue
        magnitude = events.magnitude[past]
        direct, all_triggered = self._totals(issue - events.time[past], magnitude)
        column, row = grid.place(events.longitude[past], events.latitude[past])
        inside = (column >= 0) & (row >= 0) & (column < grid.shape[1]) & (row < grid.shape[0])
        column, row, magnitude, on_grid = (x[inside] for x in (column, row, magnitude, direct))
        ranked = np.argsort(-on_grid)
        east = grid.km[1] * np.cos(np.radians(events.latitude[past][inside]))

        klass = np.minimum(((magnitude - law.m0) / _CLASS).astype(np.int64), self._middle.size - 1)
        used, slot = np.unique(klass, return_inverse=True)
        deposit = np.zeros((used.size, *grid.shape))
        np.add.at(deposit, (slot, row.astype(np.int64), column.astype(np.int64)), on_grid)
        weights = fft.rfft2(deposit, s=grid.padded)

        n_background = law.mu * grid.where.area_km2 * WINDOW_DAYS
        background = n_background * grid.flat
        births = self._mean.background / self._share / n_background
        progeny = all_triggered / float(direct.sum()) if direct.size else 1.0
        out = []
        for k, factor in enumerate(self.widths):
            first = fft.irfft2((weights * self._kernels[k, used]).sum(axis=0), s=grid.padded)
            first = first[: grid.shape[0], : grid.shape[1]]
            for start, stop, near in _TIERS:
                one = ranked[start:stop]
                width = factor * law.d * np.exp(law.gamma * (magnitude[one] - law.m0))
                own = self._own_places((column[one], row[one], east[one]), width, near)
                cut = slice(_NEAR - near, _NEAR + near + 1)
                change = (own - self._patches[k][klass[one], cut, cut]) * on_grid[one, None, None]
                first = self._add_patches(first, column[one], row[one], change)
            later = self._descendants(first, progeny, k) + self._descendants(background, births, k)
            rate = grid.region(background + first + later)
            out.append(rate / rate.sum())
        return np.stack(out)

    def _own_places(
        self, place: tuple[FloatArray, FloatArray, FloatArray], width: FloatArray, near: int
    ) -> FloatArray:
        """``(sources, cells, cells)``: each source's kernel integrated over the cells near it.

        ``place`` is its column, its row and the width of a cell in km at its own latitude, which
        is what the simulator uses.
        """
        column, row, east = place
        cells = np.arange(-near, near + 1)[:, None] + 0.5 + _NODES
        x = (cells - (column % 1.0)[:, None, None]) * east[:, None, None]
        y = (cells - (row % 1.0)[:, None, None]) * self.grid.km[1]
        square = x[:, None, :, None, :] ** 2 + y[:, :, None, :, None] ** 2
        fine = _density(square, width[:, None, None, None, None], self.law.rho).mean(axis=(3, 4))
        return np.asarray(fine * (east * self.grid.km[1])[:, None, None])

    def _add_patches(
        self, field: FloatArray, column: FloatArray, row: FloatArray, patches: FloatArray
    ) -> FloatArray:
        """``field`` plus one patch centred on the cell of each source, cut at the edges."""
        side = patches.shape[1]
        near = side // 2
        out = np.pad(field, near)
        for c, r, patch in zip(column.astype(int), row.astype(int), patches, strict=True):
            out[r : r + side, c : c + side] += patch
        # a kernel integrated on few nodes may fall a hair below what it replaces
        return np.maximum(out[near:-near, near:-near], 0.0)

    def _descendants(self, parents: FloatArray, progeny: float, k: int) -> FloatArray:
        """All later generations of ``parents``, of whom each has ``progeny`` events with itself."""
        n = 1.0 - 1.0 / progeny
        kernel = n * self._later[k]
        field = fft.irfft2(
            fft.rfft2(parents, s=self.grid.padded) * kernel / (1.0 - kernel), s=self.grid.padded
        )
        return np.asarray(np.maximum(field[: self.grid.shape[0], : self.grid.shape[1]], 0.0))


def _direct_means(law: EtasLaw, sources: ObservedSources) -> FloatArray:
    """Integral of the time kernel over the window for each source's age, by quadrature."""
    x, weight = np.polynomial.legendre.leggauss(96)
    reach = np.log1p(WINDOW_DAYS / (sources.age_days + law.c))
    psi = 0.5 * reach[:, None] * (x + 1.0)
    elapsed = sources.age_days[:, None] + (sources.age_days + law.c)[:, None] * np.expm1(psi)
    value = (elapsed + law.c) ** -law.omega * np.exp(-elapsed / law.tau)
    return np.asarray(0.5 * reach * (value @ weight))


# ---------------------------------------------------------------- the pairs of forecasts
def tie_share(
    true: FloatArray, a: FloatArray, other: FloatArray, clip: float
) -> tuple[float, bool]:
    """``t`` such that the clipped log of ``a`` over ``(1 - t) true + t other`` has mean 0.

    The second value is whether there is one; if not, ``t`` is 1.
    """

    def mean(t: float) -> float:
        with np.errstate(divide="ignore"):  # a block is 0 outside itself; the clip bounds it
            r = np.log(a / ((1.0 - t) * true + t * other))
        return float(true @ np.clip(r, -clip, clip))

    if mean(1.0) < 0.0:
        return 1.0, False
    lo, hi = 0.0, 1.0
    for _ in range(30):
        t = 0.5 * (lo + hi)
        lo, hi = (t, hi) if mean(t) < 0.0 else (lo, t)
    return 0.5 * (lo + hi), True


@dataclass(frozen=True)
class BatchResult:
    """One batch of schedules. Axes: schedule, pair, candidate (cluster, window), direction."""

    claims: BoolArray
    lean: FloatArray
    dominated: BoolArray
    no_tie: IntArray
    """Windows of each schedule in which a tie had no solution, by tie."""
    windows_with_targets: IntArray


class BedS:
    """One region: its truth, the other published fit, and the grid they share."""

    def __init__(self, frozen: Spatial, truth: Setting, refit: Setting) -> None:
        self.frozen, self.truth = frozen, truth
        self.grid = Grid(truth)
        self.true = FastForecast(self.grid, (1.0, 0.1, 10.0))
        self.refit = FastForecast(Grid(refit))

    def block(self, rng: np.random.Generator) -> FloatArray:
        """Uniform on the 5 % of cells nearest to a random one."""
        n = self.grid.index.shape[0]
        nearest = np.argsort(self.grid.distance_km[int(rng.integers(n))], kind="stable")
        out = np.zeros(n)
        size = round(0.05 * n)
        out[nearest[:size]] = 1.0 / size
        return out

    def forecasts(
        self, events: Schedule, w: int, blocks: tuple[FloatArray, FloatArray]
    ) -> tuple[FloatArray, tuple[bool, bool]]:
        """``(pairs, 2, cells)`` for window ``w``, and whether each tie has a solution."""
        true, narrow, wide = self.true.window(events, w)
        refit = self.refit.window(events, w)[0]
        uniform = np.full(true.size, 1.0 / true.size)
        with_block = [0.9 * true + 0.1 * b for b in blocks]
        t_width, ok_width = tie_share(true, narrow, uniform, self.frozen.clip)
        t_block, ok_block = tie_share(true, with_block[0], blocks[1], self.frozen.clip)
        # a block alone is 0 outside itself, and a forecast may not be: t = 1 needs a floor
        t_block = min(t_block, 1.0 - 1e-9)
        pairs = [(true, b) for b in (refit, uniform, narrow, wide, with_block[0])]
        pairs.append((narrow, (1.0 - t_width) * true + t_width * uniform))
        pairs.append((with_block[0], (1.0 - t_block) * true + t_block * blocks[1]))
        return np.array(pairs), (ok_width, ok_block)

    def run(self, schedules: list[Schedule], rng: np.random.Generator) -> BatchResult:
        """Every pair and both candidates on each schedule."""
        n = len(schedules)
        claims = np.zeros((n, len(PAIRS), 2, 2), dtype=np.bool_)
        lean = np.zeros((n, len(PAIRS), 2))
        no_tie = np.zeros((n, 2), dtype=np.int64)
        busy = np.zeros(n, dtype=np.int64)
        dominated = np.zeros(n, dtype=np.bool_)
        big = self.truth.region.target_min_magnitude + 3.2
        for s, events in enumerate(schedules):
            blocks = (self.block(rng), self.block(rng))
            window = window_of(events)
            dominated[s] = bool(np.any(events.magnitude[window >= 0] >= big))
            cell = self.truth.lattice.cell_indices(events.longitude, events.latitude)
            target = (window >= 0) & (events.magnitude >= self.truth.target_edge) & (cell >= 0)
            by_cluster: list[FloatArray] = []
            by_window: list[FloatArray] = []
            for w in np.unique(window[target]):
                here = target & (window == w)
                pairs, ok = self.forecasts(events, int(w), blocks)
                no_tie[s] += [not o for o in ok]
                busy[s] += 1
                by_cluster.append(self._cluster(pairs, cell[here], events.magnitude[here]))
                by_window.append(self._window(pairs, cell[here]))
            for c, votes in enumerate((by_cluster, by_window)):
                if not votes:
                    continue
                held = np.concatenate(votes)
                for p in range(len(PAIRS)):
                    one: Votes = tally(
                        held[:, p], np.zeros(held.shape[0], dtype=np.int64), 1, self.frozen.bet
                    )
                    for d, claimed in enumerate(one.claims(self.frozen.log_threshold)):
                        claims[s, p, c, d] = claimed[0]
                    lean[s, p, c] = one.lean[0]
        return BatchResult(claims, lean, dominated, no_tie, busy)

    def _cluster(self, pairs: FloatArray, cells: IntArray, magnitudes: FloatArray) -> FloatArray:
        """``(votes, pairs)`` clipped scores of CLUSTER-BET."""
        flat = pairs.reshape(-1, pairs.shape[-1])
        logs = cluster_votes(flat, cells, magnitudes, self.grid.distance_km)
        logs = logs.reshape(-1, len(PAIRS), 2)
        return np.clip(logs[..., 0] - logs[..., 1], -self.frozen.clip, self.frozen.clip)

    def _window(self, pairs: FloatArray, cells: IntArray) -> FloatArray:
        """``(1, pairs)`` votes of WINDOW-BET."""
        r = np.log(pairs[:, 0][:, cells] / pairs[:, 1][:, cells])
        s = np.clip(r, -self.frozen.clip, self.frozen.clip)
        ones, zero = np.ones(cells.size), np.zeros(cells.size, dtype=np.int64)
        return np.array([[window_votes(row, ones, zero, 1)[0] for row in s]])


def divergence(p: FloatArray, q: FloatArray) -> float:
    """``KL(p, q)`` of two rows of cell probabilities."""
    return float(p @ np.log(p / q))


def with_law(where: Setting, **changes: float) -> Setting:
    """A setting with some fitted parameters replaced (for tests)."""
    return replace(where, parameters={**where.parameters, **changes})

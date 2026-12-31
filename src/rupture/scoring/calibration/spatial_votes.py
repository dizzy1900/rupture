"""SYNTHETIC. Bounded votes on where events fell, and the beds of independent clusters.

The frozen file is ``experiments/_inference-calibration/2026-12-31-spatial-v2.yaml``. This module
holds its two candidates (CLUSTER-BET and WINDOW-BET) as functions of arrays, its location laws, its
Bed IS and its ceiling CEIL-S. It reads no file but the frozen one and the size files the caller
hands over, and it prints nothing. What needs the ETAS simulator is in ``pipelines``.
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import yaml
from numpy.typing import NDArray
from scipy.stats import norm

from rupture.scoring.calibration.bed_i import YieldLaw, yield_pmf
from rupture.scoring.calibration.frozen import git_blob_hash
from rupture.scoring.calibration.stage2_frozen import Stage2, load_stage2

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]
BoolArray = NDArray[np.bool_]

SPATIAL_PATH = "experiments/_inference-calibration/2026-12-31-spatial-v2.yaml"
UNIT = 2.0**-30
"""Log likelihood ratios are rounded to this, so that equal schedules tie exactly (stage 2)."""

_LADDER_STEPS = 201
_LADDER_REACH = 6.0
_MAX_YIELD = 8192
_CHUNK = 2_000


# ---------------------------------------------------------------- the frozen file
@dataclass(frozen=True)
class Spatial:
    """``raw`` is the parsed file; ``blob`` its git blob hash, which seeds every stream."""

    raw: Mapping[str, Any]
    blob: str
    stage2: Stage2

    @property
    def clip(self) -> float:
        return float(self.raw["scores"]["clip"])

    @property
    def bet(self) -> float:
        return float(self.raw["scores"]["bet"])

    @property
    def log_threshold(self) -> float:
        return math.log(self.raw["scores"]["threshold"])

    def digest(self, row: str, config: str, batch: int, purpose: str) -> bytes:
        if row not in self.raw["seeds"]["rows"]:
            msg = f"{row!r} is not a seed row of the frozen file"
            raise ValueError(msg)
        return hashlib.sha256(f"{self.blob}|{row}|{config}|{batch}|{purpose}".encode()).digest()

    def generator(self, row: str, config: str, batch: int, purpose: str) -> np.random.Generator:
        seed = int.from_bytes(self.digest(row, config, batch, purpose), "big")
        return np.random.Generator(np.random.PCG64(np.random.SeedSequence(seed)))

    def simulator_seed(self, row: str, config: str, batch: int, purpose: str) -> int:
        return int.from_bytes(self.digest(row, config, batch, purpose)[:8], "big")

    def means(self, bed: str, n_windows: int) -> FloatArray:
        """Expected targets in each window."""
        if bed != "concentrated":
            return np.full(n_windows, float(self.raw["beds"]["bed_IS"]["means"][bed]))
        busy = np.array(self.stage2.window_means("concentrated", 55))
        return np.concatenate([busy, np.full(n_windows - 55, busy[0])])


def load_spatial(repo_root: Path) -> Spatial:
    content = (repo_root / SPATIAL_PATH).read_bytes()
    return Spatial(yaml.safe_load(content), git_blob_hash(content), load_stage2(repo_root))


# ---------------------------------------------------------------- the candidates
@dataclass(frozen=True)
class Votes:
    """What one candidate made of a set of schedules; one entry per schedule."""

    log_a: FloatArray
    """Log of the product of ``1 + bet * vote``."""
    log_b: FloatArray
    """The same with every vote's sign changed."""
    total: FloatArray
    square: FloatArray
    """Sums of the votes and of their squares."""

    def claims(self, log_threshold: float) -> tuple[BoolArray, BoolArray]:
        """Whether A is claimed, and whether B is."""
        return self.log_a >= log_threshold, self.log_b >= log_threshold

    @property
    def lean(self) -> FloatArray:
        """Sum of votes over the root of the sum of squares; 0 where nothing voted."""
        root = np.sqrt(self.square)
        return np.divide(self.total, root, out=np.zeros_like(root), where=root > 0.0)


def tally(votes: FloatArray, schedule: IntArray, n_schedules: int, bet: float) -> Votes:
    """Combine votes, each in ``[-1 / bet, 1 / bet]``, by schedule."""
    if votes.size and float(np.abs(votes).max()) * bet >= 1.0:
        msg = "a vote is too large for the bet: a factor would not be positive"
        raise ValueError(msg)

    def add(x: FloatArray) -> FloatArray:
        return np.bincount(schedule, weights=x, minlength=n_schedules)

    return Votes(
        add(np.log1p(bet * votes)), add(np.log1p(-bet * votes)), add(votes), add(votes * votes)
    )


def window_votes(clipped: FloatArray, size: FloatArray, window: IntArray, n: int) -> FloatArray:
    """WINDOW-BET: the event mean of the clipped score in each of ``n`` windows, 0 where empty."""
    events = np.bincount(window, weights=size, minlength=n)
    total = np.bincount(window, weights=size * clipped, minlength=n)
    return np.divide(total, events, out=np.zeros(n), where=events > 0.0)


def closing_radius_km(magnitude: float) -> float:
    """``R(m)`` of the frozen file."""
    return float(10.0 ** (0.1238 * magnitude + 0.983))


def cluster_votes(
    forecasts: FloatArray,
    cells: IntArray,
    magnitudes: FloatArray,
    distance_km: FloatArray,
) -> FloatArray:
    """CLUSTER-BET's log probabilities at each voting event of one window.

    ``forecasts`` is ``(k, cells)``, every row positive; ``cells`` and ``magnitudes`` are the
    window's target events in time order; ``distance_km[i, j]`` is between cell centres. Returns
    ``(votes, k)``: the log of each forecast's probability of the voting event's cell among the
    cells still open. The difference of two columns, clipped, is the score.
    """
    is_open = np.ones(forecasts.shape[1], dtype=np.bool_)
    out = []
    for cell, magnitude in zip(cells.tolist(), magnitudes.tolist(), strict=True):
        if is_open[cell]:
            out.append(np.log(forecasts[:, cell]) - np.log(forecasts[:, is_open].sum(axis=1)))
        is_open &= distance_km[cell] > closing_radius_km(magnitude)
    return np.array(out).reshape(-1, forecasts.shape[0])


# ---------------------------------------------------------------- location laws
@dataclass(frozen=True)
class Places:
    """A location law as atoms: the log ratio ``r`` of a place and its probability."""

    r: FloatArray
    p: FloatArray

    def mean(self, clip: float | None = None) -> float:
        r = self.r if clip is None else np.clip(self.r, -clip, clip)
        return float(self.p @ r)

    def tilted(self, t: float, clip: float | None = None) -> Places:
        """Proportional to ``p exp(-t r)``, with ``r`` clipped if asked."""
        r = self.r if clip is None else np.clip(self.r, -clip, clip)
        log_p = np.log(self.p) - t * r
        p = np.exp(log_p - log_p.max())
        return Places(self.r, p / p.sum())

    def tie(self, clip: float | None = None) -> Places:
        """The nearest law under which the (clipped) log ratio has mean 0."""
        lo, hi = 0.0, 1.0
        while self.tilted(hi, clip).mean(clip) > 0.0:
            hi *= 2.0
        for _ in range(200):
            t = 0.5 * (lo + hi)
            lo, hi = (t, hi) if self.tilted(t, clip).mean(clip) > 0.0 else (lo, t)
        return self.tilted(0.5 * (lo + hi), clip)

    def under_b(self) -> Places:
        return self.tilted(1.0)


def _shifted(r: FloatArray, p: FloatArray) -> Places:
    """Shift ``r`` so that the other forecast's probabilities, ``p exp(-r)``, sum to 1."""
    p = p / p.sum()
    return Places(r + math.log(float(p @ np.exp(-r))), p)


def ladder(delta: float) -> Places:
    """``normal/<delta>``."""
    z = np.linspace(-_LADDER_REACH, _LADDER_REACH, _LADDER_STEPS)
    return _shifted(delta + math.sqrt(2.0 * delta) * z, norm.pdf(z))


def hole(e: float) -> Places:
    """``hole/<e>``: a tie in which A misses a rare place."""
    return Places(np.array([-2.0, 2.0 * e / (1.0 - e)]), np.array([e, 1.0 - e]))


def from_sizes(held: Mapping[str, Any]) -> Places:
    """The pooled law of one size file."""
    law = held["log_ratio_under_right"]
    return _shifted(np.array(law["value"]), np.array(law["probability"]))


# ---------------------------------------------------------------- Bed IS
@dataclass(frozen=True)
class Clusters:
    """The visible clusters of every window: a Poisson number, each with a number of targets."""

    rate: FloatArray
    roots: FloatArray
    size_cdf: FloatArray

    def draw(
        self, n_schedules: int, rng: np.random.Generator
    ) -> Iterator[tuple[int, IntArray, FloatArray]]:
        """Chunks of schedules: how many, each cluster's flat window index, each one's size."""
        for first in range(0, n_schedules, _CHUNK):
            n = min(_CHUNK, n_schedules - first)
            counts = rng.poisson(self.rate, size=(n, self.rate.size))
            window = np.repeat(np.arange(counts.size), counts.ravel())
            size = 1 + np.searchsorted(self.size_cdf, rng.random(window.size), side="right")
            yield n, window, size.astype(np.float64)


def clusters(frozen: Spatial, exponents: str, clustering: str, means: FloatArray) -> Clusters:
    law: YieldLaw = frozen.stage2.yield_named(exponents, clustering)
    pmf = yield_pmf(law, _MAX_YIELD)
    seen = 1.0 - float(pmf[0])
    cdf = np.cumsum(pmf[1:]) / seen
    cdf[-1] = max(1.0, float(cdf[-1]))
    roots = means / law.mean_yield
    return Clusters(roots * seen, roots, cdf)


def draw_places(law: Places, n: int, rng: np.random.Generator) -> FloatArray:
    cdf = np.cumsum(law.p)
    cdf[-1] = 1.0
    return law.r[np.searchsorted(cdf, rng.random(n), side="right")]


@dataclass(frozen=True)
class BedISCounts:
    """Claims over the schedules of one cell, by candidate: ``[for A, for B]``."""

    cluster: tuple[int, int]
    window: tuple[int, int]
    events_z: int
    clusters_z: int
    window_log_mean: float
    window_log_variance: float
    """Of a window's ``log(1 + bet * vote)``, for the length that would be needed."""


def run_bed_is(
    frozen: Spatial,
    held: Clusters,
    laws: Sequence[Places],
    law_of_window: IntArray,
    *,
    n_schedules: int,
    rng: np.random.Generator,
) -> BedISCounts:
    """Both candidates and controls on one cell; window ``w`` has ``laws[law_of_window[w]]``."""
    n_windows = held.rate.size
    cluster, window_ = np.zeros(2, dtype=np.int64), np.zeros(2, dtype=np.int64)
    events_z = clusters_z = 0
    log_sum = log_square = 0.0
    for n, window, size in held.draw(n_schedules, rng):
        r = np.empty(window.size)
        which = law_of_window[window % n_windows]
        for k, law in enumerate(laws):
            chosen = which == k
            r[chosen] = draw_places(law, int(chosen.sum()), rng)
        s = np.clip(r, -frozen.clip, frozen.clip)
        schedule = window // n_windows
        by_cluster = tally(s, schedule, n, frozen.bet)
        v = window_votes(s, size, window, n * n_windows)
        by_window = tally(v, np.arange(v.size) // n_windows, n, frozen.bet)
        cluster += [int(c.sum()) for c in by_cluster.claims(frozen.log_threshold)]
        window_ += [int(c.sum()) for c in by_window.claims(frozen.log_threshold)]
        events_z += _z_claims(r, size, schedule, n)
        clusters_z += _z_claims(s, np.ones_like(size), schedule, n)
        logs = np.log1p(frozen.bet * v)
        log_sum, log_square = log_sum + float(logs.sum()), log_square + float(logs @ logs)
    total = n_schedules * n_windows
    mean = log_sum / total
    return BedISCounts(
        (int(cluster[0]), int(cluster[1])),
        (int(window_[0]), int(window_[1])),
        events_z,
        clusters_z,
        mean,
        log_square / total - mean * mean,
    )


def _z_claims(x: FloatArray, weight: FloatArray, schedule: IntArray, n: int) -> int:
    total = np.bincount(schedule, weights=weight * x, minlength=n)
    square = np.bincount(schedule, weights=weight * x * x, minlength=n)
    return int(np.sum((total > 1.96 * np.sqrt(square)) & (square > 0.0)))


# ---------------------------------------------------------------- CEIL-S
def _log_ratio_units(law: Places, tie: Places) -> IntArray:
    return np.rint(np.log(law.p / tie.p) / UNIT).astype(np.int64)


def _sums(
    law: Places, units: IntArray, expected: float, n: int, rng: np.random.Generator
) -> IntArray:
    """``n`` schedules: the summed log ratio of a Poisson number of clusters, by atoms."""
    out = [
        rng.poisson(expected * law.p, size=(min(20_000, n - first), law.p.size)) @ units
        for first in range(0, n, 20_000)
    ]
    return np.concatenate(out)


def ceiling(
    law: Places, expected: float, limits: Mapping[str, int], streams: Sequence[np.random.Generator]
) -> tuple[int, int]:
    """``(upper, lower)`` counts of world 1 beyond the two critical values, as in CEIL-I."""
    tie = law.tie()
    units = _log_ratio_units(law, tie)
    null = np.sort(_sums(tie, units, expected, limits["world0"], streams[0]))[::-1]
    high, low = null[limits["critical_high"] - 1], null[limits["critical_low"] - 1]
    truth = _sums(law, units, expected, limits["world1"], streams[1])
    return int(np.sum(truth >= high)), int(np.sum(truth > low))


Z_LEVEL, Z_POWER = float(norm.ppf(0.975)), float(norm.ppf(0.8))


def clusters_needed_by_best_test(law: Places) -> float:
    """Expected clusters at which the ceiling reaches 0.8, both sums taken as normal."""
    tie = law.tie()
    score = np.log(law.p / tie.p)
    spread = Z_LEVEL * math.sqrt(tie.p @ score**2) + Z_POWER * math.sqrt(law.p @ score**2)
    return float((spread / (law.p @ score - tie.p @ score)) ** 2)


def units_needed(mean: float, variance: float, log_threshold: float) -> float:
    """Units at which a sum of that mean and variance per unit passes the threshold 4 in 5."""
    if mean <= 0.0:
        return math.inf
    spread = Z_POWER * math.sqrt(variance)
    return float(((spread + math.sqrt(spread**2 + 4.0 * mean * log_threshold)) / (2 * mean)) ** 2)

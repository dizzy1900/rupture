"""Rank tests of a forecast's count law (``docs/INFERENCE_DESIGN.md`` sections 3 to 5).

A law is tested by drawing a **reference set** of ``J`` values from it for every window and ranking
what was observed among them. A rank needs no moments, so the test does not care whether the count
has a finite variance. It tests the whole law: it can reject a law whose mean is exactly right,
and it says nothing direct about a mean.

Two forms of the pooled statistic are here. The *seed-free* one scores a tied rank by the mean
normal score over its tie interval, and is referred to a **law-product reference**: schedules built
by redrawing every window from its own reference set. The *randomised* one breaks ties with a
recorded seed; it is exactly calibrated and noisier. Which one is used is decided by calibration
(ADR-0082, proposed), not here.

Arrays in, plain records out: no rupture domain type appears, so the module can be offered upstream
(ADR-0061). **Nothing here has been applied to a real score.** The calibration under
:mod:`rupture.scoring.calibration` runs these functions, not copies of them.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import cached_property, lru_cache

import numpy as np
from numpy.typing import NDArray
from scipy import stats
from scipy.special import ndtri

IntArray = NDArray[np.int64]
FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]

SCORE_BITS = 20
"""Seed-free scores are rounded to multiples of ``2**-SCORE_BITS`` and summed as integers, so that
ties between pooled statistics are exact."""

N_COMPONENTS = 3
"""Location of ranks, dispersion, single window: each is tested at ``alpha / N_COMPONENTS``."""

DEFAULT_ALPHA = 0.05
DEFAULT_REFERENCE_SCHEDULES = 100_000
ESCALATION_WIDTH = 4.0
ESCALATION_FACTOR = 10

_PACK_SHIFT = 33
_PACK_HALF = 1 << (_PACK_SHIFT - 1)
_DRAW_BLOCK = 20_000  # schedules drawn together, so that the sums stay in cache


# ---------------------------------------------------------------- sizes and thresholds
def single_window_threshold(n_windows: int, alpha: float = DEFAULT_ALPHA) -> float:
    """``tau``: the two-sided p-value at or below which one window rejects the law by itself."""
    return alpha / (N_COMPONENTS * n_windows)


def base_size(n_windows: int, alpha: float = DEFAULT_ALPHA) -> int:
    """``J0 = max(10 000, ceil(6 W / alpha))``."""
    return max(10_000, _ceil_ratio(6 * n_windows, alpha))


def extended_size(n_windows: int, alpha: float = DEFAULT_ALPHA) -> int:
    """``J1 = max(100 000, ceil(60 W / alpha))``, the base set included."""
    return max(100_000, _ceil_ratio(60 * n_windows, alpha))


def _ceil_ratio(numerator: int, alpha: float) -> int:
    # 6 * 110 / 0.05 is 13 200 on paper and 13 199.999... or 13 200.000... in binary.
    return math.ceil(round(numerator / alpha, 6))


def single_window_available(size: int, n_windows: int, alpha: float = DEFAULT_ALPHA) -> bool:
    """False when even a window beyond its whole reference set could not reach ``tau``."""
    return 2.0 / (size + 1) <= single_window_threshold(n_windows, alpha)


# ---------------------------------------------------------------- one window
def count_below_and_equal(observed: FloatArray, reference: FloatArray) -> tuple[IntArray, IntArray]:
    """``L`` and ``E``: how many reference values lie below and at each observed one.

    ``observed`` has shape ``(W,)`` and ``reference`` ``(W, J)``; any real-valued statistic will do.
    """
    ordered = np.sort(np.asarray(reference), axis=1)
    values = np.asarray(observed)
    if ordered.ndim != 2 or values.shape != ordered.shape[:1]:
        msg = f"expected (W,) against (W, J), got {values.shape} against {ordered.shape}"
        raise ValueError(msg)
    pairs = list(zip(ordered, values, strict=True))
    below = np.array([np.searchsorted(r, x, "left") for r, x in pairs], dtype=np.int64)
    through = np.array([np.searchsorted(r, x, "right") for r, x in pairs], dtype=np.int64)
    return below, through - below


def p_values(
    below: IntArray, equal: IntArray, size: int
) -> tuple[FloatArray, FloatArray, FloatArray]:
    """Conservative ``p_lo``, ``p_hi`` and ``p_two``. None can be zero."""
    p_lo = (1 + below + equal) / (size + 1)
    p_hi = (1 + size - below) / (size + 1)
    return p_lo, p_hi, np.minimum(1.0, 2.0 * np.minimum(p_lo, p_hi))


@lru_cache(maxsize=16)
def _score_tables(denominator: int) -> tuple[FloatArray, FloatArray]:
    """``phi(z)`` and ``z phi(z)`` at ``z = PhiInv(k / denominator)``; both vanish at the ends."""
    interior = ndtri(np.arange(1, denominator, dtype=np.float64) / denominator)
    density = np.exp(-0.5 * interior**2) / math.sqrt(2.0 * math.pi)
    first = np.zeros(denominator + 1)
    second = np.zeros(denominator + 1)
    first[1:-1] = density
    second[1:-1] = interior * density
    return first, second


def _interval_scores(
    lower: IntArray, upper: IntArray, denominator: int
) -> tuple[IntArray, IntArray]:
    first, second = _score_tables(denominator)
    scale = denominator / (upper - lower) * 2.0**SCORE_BITS
    location = np.rint((first[lower] - first[upper]) * scale)
    dispersion = np.rint((second[lower] - second[upper]) * scale)
    return location.astype(np.int64), dispersion.astype(np.int64)


def observation_scores(below: IntArray, equal: IntArray, size: int) -> tuple[IntArray, IntArray]:
    """Seed-free ``zbar`` and ``qbar - 1`` of an observation, in units of ``2**-SCORE_BITS``.

    The observation is ranked among the ``J + 1`` values it makes with its reference set: its rank
    interval is ``(L / (J+1), (L + E + 1) / (J+1))``.
    """
    return _interval_scores(below, below + equal + 1, size + 1)


def reference_scores(below: IntArray, equal: IntArray, size: int) -> tuple[IntArray, IntArray]:
    """The same for a reference value, ranked among the ``J`` values it belongs to.

    ``equal`` counts the value itself, so it is at least one. The mean over a window's reference
    set is zero (before rounding) whatever the ties.
    """
    return _interval_scores(below, below + equal, size)


def randomised_scores(
    below: IntArray, equal: IntArray, size: int, uniforms: FloatArray
) -> FloatArray:
    """``PhiInv(u)`` with ``u`` uniform over the rank interval, clipped to ``[1, J] / (J + 1)``."""
    u = (below + uniforms * (equal + 1)) / (size + 1)
    clipped = np.clip(u, 1.0 / (size + 1), size / (size + 1))
    return np.asarray(ndtri(clipped), dtype=np.float64)


# ---------------------------------------------------------------- pooled reference
def pack(location: IntArray, dispersion: IntArray) -> IntArray:
    """Both scores in one 64-bit integer, so that one gather and one sum carry the two."""
    return (location << _PACK_SHIFT) + dispersion


def unpack(packed: IntArray) -> tuple[IntArray, IntArray]:
    dispersion = ((packed + _PACK_HALF) & ((1 << _PACK_SHIFT) - 1)) - _PACK_HALF
    return (packed - dispersion) >> _PACK_SHIFT, dispersion


@dataclass(frozen=True)
class LawProduct:
    """Pooled statistics of schedules redrawn window by window from their own reference sets."""

    location: IntArray
    dispersion: IntArray
    signed: Mapping[str, IntArray]

    @property
    def size(self) -> int:
        return int(self.location.size)


def draw_law_product(
    packed: IntArray,
    n_schedules: int,
    rng: np.random.Generator,
    signs: Mapping[str, IntArray] | None = None,
) -> LawProduct:
    """``n_schedules`` sums over windows of one uniformly drawn reference value each.

    ``packed`` is ``(W, J)``. ``signs`` names further statistics ``sum_w s_w zbar_w`` to be computed
    on the same draws, for a score difference whose direction changes between windows.
    """
    n_windows, size = packed.shape
    location, dispersion = unpack(np.array([packed.min(), packed.max()]))
    widest = max(abs(int(location[0])), abs(int(location[1]))) * n_windows
    if widest >= 1 << (62 - _PACK_SHIFT) or _largest_dispersion(size) * n_windows >= _PACK_HALF:
        msg = f"{n_windows} windows at J = {size} overflow the packed sum"
        raise ValueError(msg)
    total = np.zeros(n_schedules, dtype=np.int64)
    signed = {name: np.zeros(n_schedules, dtype=np.int64) for name in (signs or {})}
    for start in range(0, n_schedules, _DRAW_BLOCK):
        block = slice(start, min(start + _DRAW_BLOCK, n_schedules))
        sums = total[block]
        drawn = np.empty(sums.size, dtype=np.int64)
        for w in range(n_windows):
            index = rng.integers(0, size, size=sums.size)
            np.take(packed[w], index, out=drawn, mode="clip")  # every index is already in range
            sums += drawn
            for name, extra in signed.items():
                extra[block] += int((signs or {})[name][w]) * unpack(drawn)[0]
    location, dispersion = unpack(total)
    return LawProduct(location, dispersion, signed)


@lru_cache(maxsize=16)
def _largest_dispersion(size: int) -> int:
    top = reference_scores(np.array([size - 1]), np.array([1]), size)[1]
    return int(top[0])


def upper_p(reference: IntArray, observed: IntArray) -> FloatArray:
    """``(1 + #{reference >= observed}) / (B + 1)`` for sorted ``reference``."""
    n = reference.size
    return np.asarray((1 + n - np.searchsorted(reference, observed, "left")) / (n + 1))


def lower_p(reference: IntArray, observed: IntArray) -> FloatArray:
    """``(1 + #{reference <= observed}) / (B + 1)`` for sorted ``reference``."""
    n = reference.size
    return np.asarray((1 + np.searchsorted(reference, observed, "right")) / (n + 1))


def critical_values(reference: IntArray, level: float) -> tuple[int, int]:
    """``(low, high)``: ``lower_p <= level`` iff observed < low, ``upper_p <= level`` iff > high.

    The same decisions as :func:`lower_p` and :func:`upper_p` without sorting the reference.
    """
    n = reference.size
    most = math.floor(level * (n + 1)) - 1
    if (most + 2) / (n + 1) <= level:
        most += 1
    if most < 0:
        info = np.iinfo(np.int64)
        return int(info.min), int(info.max)
    ordered = np.partition(reference, [most, n - 1 - most])
    return int(ordered[most]), int(ordered[n - 1 - most])


# ---------------------------------------------------------------- a schedule of counts
class CountReference:
    """The reference sets of one law for the ``W`` windows of a schedule, as histograms of counts.

    ``histogram[w, n]`` is the number of reference catalogues of window ``w`` holding ``n`` target
    events; every row sums to ``J``. A count beyond the last column is legal and ranks above every
    reference value.
    """

    def __init__(self, histogram: IntArray) -> None:
        counts = np.asarray(histogram, dtype=np.int64)
        sizes = counts.sum(axis=1)
        if counts.ndim != 2 or counts.min() < 0 or np.unique(sizes).size != 1:
            msg = "a reference histogram is (W, n) with non-negative rows of equal total"
            raise ValueError(msg)
        self.size = int(sizes[0])
        self.n_windows = int(counts.shape[0])
        self._equal = np.concatenate(
            [counts, np.zeros((self.n_windows, 1), dtype=np.int64)], axis=1
        )
        self._below = np.cumsum(self._equal, axis=1) - self._equal
        self._width = int(self._equal.shape[1])
        self._offsets = np.arange(self.n_windows, dtype=np.int64) * self._width

    @classmethod
    def from_counts(cls, reference: IntArray) -> CountReference:
        """From a ``(W, J)`` array of simulated counts."""
        values = np.asarray(reference, dtype=np.int64)
        width = int(values.max()) + 1
        return cls(np.stack([np.bincount(row, minlength=width) for row in values]))

    @cached_property
    def _observed_scores(self) -> IntArray:
        location, dispersion = observation_scores(self._below, self._equal, self.size)
        return pack(location, dispersion).ravel()

    def _index(self, observed: IntArray) -> IntArray:
        return np.minimum(observed, self._width - 1) + self._offsets

    def ranks(self, observed: IntArray) -> tuple[IntArray, IntArray]:
        """``L`` and ``E`` for observations of shape ``(..., W)``."""
        index = self._index(observed)
        return self._below.ravel()[index], self._equal.ravel()[index]

    def pooled(self, observed: IntArray) -> tuple[IntArray, IntArray]:
        """The seed-free ``Z`` and ``Q`` of each schedule, summed over the last axis."""
        return unpack(self._observed_scores[self._index(observed)].sum(axis=-1))

    def signed_location(self, observed: IntArray, signs: IntArray) -> IntArray:
        """``sum_w s_w zbar_w``: the score-difference statistic when ``D_w`` is linear in ``n``."""
        scores = unpack(self._observed_scores[self._index(observed)])[0]
        return np.asarray((scores * signs).sum(axis=-1), dtype=np.int64)

    def packed_values(self) -> IntArray:
        """Packed scores of the reference values themselves, ``(W, J)``."""
        filled = self._equal > 0
        location, dispersion = reference_scores(self._below[filled], self._equal[filled], self.size)
        values = np.repeat(pack(location, dispersion), self._equal[filled])
        return values.reshape(self.n_windows, self.size)

    def needs_extension(self, observed: IntArray, alpha: float = DEFAULT_ALPHA) -> BoolArray:
        """Windows whose base ``p_two`` is at most ten times the single-window threshold."""
        below, equal = self.ranks(observed)
        threshold = 10.0 * single_window_threshold(self.n_windows, alpha)
        return np.asarray(p_values(below, equal, self.size)[2] <= threshold)

    def named_windows(
        self,
        observed: IntArray,
        extend: Callable[[], IntArray],
        alpha: float = DEFAULT_ALPHA,
    ) -> BoolArray:
        """Windows that reject the law by themselves, decided on the extended reference sets.

        ``extend`` returns the histogram of the *further* catalogues, ``(W, n)``; it is called only
        if some window is near the threshold. A window that was not extended cannot be named.
        """
        near = self.needs_extension(observed, alpha)
        if not near.any():
            return near
        further = np.asarray(extend(), dtype=np.int64)
        width = max(further.shape[1], self._width - 1)
        both = np.zeros((self.n_windows, width), dtype=np.int64)
        both[:, : self._width - 1] += self._equal[:, :-1]
        both[:, : further.shape[1]] += further
        enlarged = CountReference(both)
        below, equal = enlarged.ranks(observed)
        threshold = single_window_threshold(self.n_windows, alpha)
        return np.asarray(near & (p_values(below, equal, enlarged.size)[2] <= threshold))


# ---------------------------------------------------------------- decisions
def escalation_band(threshold: float, n_schedules: int) -> float:
    """A Monte Carlo p-value this close to its threshold is recomputed on ten times the draws."""
    return ESCALATION_WIDTH * math.sqrt(threshold * (1.0 - threshold) / n_schedules)


def randomised_limits(n_windows: int, alpha: float = DEFAULT_ALPHA) -> tuple[float, float, float]:
    """``(|location| limit, dispersion low, dispersion high)`` for the randomised components."""
    tail = alpha / (2 * N_COMPONENTS)
    return (
        float(ndtri(1.0 - tail)),
        float(stats.chi2.ppf(tail, n_windows)),
        float(stats.chi2.ppf(1.0 - tail, n_windows)),
    )


@dataclass(frozen=True, slots=True)
class ConsistencyRecord:
    """One schedule's three-component rank test of one law, in the seed-free form."""

    n_windows: int
    reference_size: int
    alpha: float
    location: float
    location_p_low: float
    location_p_high: float
    dispersion: float
    dispersion_p_low: float
    dispersion_p_high: float
    single_window_tested: bool
    named_windows: tuple[int, ...]

    @property
    def rejecting_components(self) -> tuple[str, ...]:
        """Which components reject, with their side. "Ranks low" is not "fewer events"."""
        level = self.alpha / (2 * N_COMPONENTS)
        sides = (
            ("location: ranks low", self.location_p_low <= level),
            ("location: ranks high", self.location_p_high <= level),
            ("dispersion: law too wide", self.dispersion_p_low <= level),
            ("dispersion: law too narrow", self.dispersion_p_high <= level),
            ("single window", bool(self.named_windows)),
        )
        return tuple(name for name, rejects in sides if rejects)

    @property
    def rejected(self) -> bool:
        return bool(self.rejecting_components)


def consistency_test(
    observed: IntArray,
    reference: CountReference,
    pool_rng: np.random.Generator,
    *,
    extend: Callable[[], IntArray] | None = None,
    alpha: float = DEFAULT_ALPHA,
    n_schedules: int = DEFAULT_REFERENCE_SCHEDULES,
) -> ConsistencyRecord:
    """Test one law on one schedule of counts. ``extend=None`` switches the third component off.

    P-values are those of ``n_schedules`` draws; the recomputation near a threshold is the
    caller's, because it needs a second recorded stream (:func:`escalation_band`).
    """
    law = draw_law_product(reference.packed_values(), n_schedules, pool_rng)
    location, dispersion = reference.pooled(observed)
    by_location, by_dispersion = np.sort(law.location), np.sort(law.dispersion)
    named = (
        np.zeros(reference.n_windows, dtype=np.bool_)
        if extend is None
        else reference.named_windows(observed, extend, alpha)
    )
    return ConsistencyRecord(
        n_windows=reference.n_windows,
        reference_size=reference.size,
        alpha=alpha,
        location=float(location) * 2.0**-SCORE_BITS,
        location_p_low=float(lower_p(by_location, location)),
        location_p_high=float(upper_p(by_location, location)),
        dispersion=float(dispersion) * 2.0**-SCORE_BITS,
        dispersion_p_low=float(lower_p(by_dispersion, dispersion)),
        dispersion_p_high=float(upper_p(by_dispersion, dispersion)),
        single_window_tested=extend is not None,
        named_windows=tuple(int(w) for w in np.flatnonzero(named)),
    )


@dataclass(frozen=True, slots=True)
class ScoreDifferenceRecord:
    """The score-difference rank test of one forecast's law. It tests a law, not a mean."""

    n_windows: int
    reference_size: int
    statistic: float
    p_value: float

    def render(self, forecast: str, level: float) -> str:
        """The only wording design section 5.2 allows."""
        verb = "is" if self.p_value <= level else "is not"
        return (
            f"{forecast}'s issued law {verb} rejected by the score-difference statistic "
            f"(p = {self.p_value:.4g}, level {level:g})"
        )


def score_difference_test(
    observed: FloatArray,
    reference: FloatArray,
    pool_rng: np.random.Generator,
    *,
    n_schedules: int = DEFAULT_REFERENCE_SCHEDULES,
) -> ScoreDifferenceRecord:
    """Rank ``D_w = S_other - S_own`` in the tested law's reference set; reject on the high side.

    ``observed`` is ``(W,)`` and ``reference`` ``(W, J)``, the score difference of every reference
    catalogue of the law under test. Any real-valued difference is accepted, spatial ones included.
    """
    below, equal = count_below_and_equal(observed, reference)
    size = int(reference.shape[1])
    statistic = int(observation_scores(below, equal, size)[0].sum())
    ordered = np.sort(reference, axis=1)
    packed = np.empty(ordered.shape, dtype=np.int64)
    for w, row in enumerate(ordered):
        first = np.searchsorted(row, row, "left").astype(np.int64)
        ties = np.searchsorted(row, row, "right").astype(np.int64) - first
        location, dispersion = reference_scores(first, ties, size)
        packed[w] = pack(location, dispersion)
    law = draw_law_product(packed, n_schedules, pool_rng)
    p_value = upper_p(np.sort(law.location), np.asarray(statistic, dtype=np.int64))
    return ScoreDifferenceRecord(
        n_windows=int(observed.shape[0]),
        reference_size=size,
        statistic=statistic * 2.0**-SCORE_BITS,
        p_value=float(p_value),
    )

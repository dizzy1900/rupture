"""SYNTHETIC calibration only: the procedures being judged. None of them is adopted.

The intervals on the mean score difference are CAL-B's candidates. The preference candidate is
design section 5.4 (``family-inversion-v1``): invert a consistency test over a declared family of
laws and prefer a forecast only if it scores higher at every scale the family retains. It exists
to be calibrated and must not be called on a real pair of forecasts.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from enum import IntEnum

import numpy as np
from numpy.typing import NDArray
from scipy import stats

IntArray = NDArray[np.int64]
FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]

THETA_ZERO = 1e-12
"""Expected score differences below this are ties: the exact-tie pairs of CAL-C (c) have a true
difference of zero that arithmetic returns as about 1e-16."""


# ---------------------------------------------------------------- intervals on theta
def t_interval(differences: FloatArray, level: float) -> tuple[FloatArray, FloatArray]:
    """Student's t on the window differences, one interval per row."""
    n = differences.shape[1]
    mean = differences.mean(axis=1)
    half = (
        float(stats.t.ppf(0.5 + level / 2, n - 1)) * differences.std(axis=1, ddof=1) / math.sqrt(n)
    )
    return mean - half, mean + half


def diebold_mariano_interval(
    differences: FloatArray, level: float
) -> tuple[FloatArray, FloatArray]:
    """Normal quantiles and the lag-zero long-run variance (one-step, non-overlapping windows)."""
    n = differences.shape[1]
    mean = differences.mean(axis=1)
    half = float(stats.norm.ppf(0.5 + level / 2)) * differences.std(axis=1) / math.sqrt(n)
    return mean - half, mean + half


def moving_block_means(series: FloatArray, starts: IntArray, block_length: int) -> FloatArray:
    """Resampled means given block starts, ``(ceil(W / L), R)``: circular, truncated to ``W``."""
    n = series.shape[0]
    n_blocks = math.ceil(n / block_length)
    wrapped = np.concatenate([series, series[: block_length - 1]])
    running = np.concatenate([[0.0], np.cumsum(wrapped)])
    full = running[block_length : block_length + n] - running[:n]
    last = n - (n_blocks - 1) * block_length
    partial = running[last : last + n] - running[:n]
    total = partial.take(starts[-1])
    for block in starts[:-1]:
        total += full.take(block)
    return np.asarray(total / n)


def moving_block_interval(
    differences: FloatArray,
    level: float,
    block_length: int,
    n_resamples: int,
    rng: np.random.Generator,
) -> tuple[FloatArray, FloatArray]:
    """The percentile interval of ``rupture.scoring.blocks``, applied to a mean over windows."""
    rows, n = differences.shape
    n_blocks = math.ceil(n / block_length)
    tail = 100 * (1.0 - level) / 2
    lower, upper = np.empty(rows), np.empty(rows)
    for i, series in enumerate(differences):
        starts = rng.integers(0, n, size=(n_blocks, n_resamples), dtype=np.uint8)
        means = moving_block_means(series, starts, block_length)
        lower[i], upper[i] = np.percentile(means, [tail, 100 - tail])
    return lower, upper


def subsampling_block(n_windows: int) -> int:
    return math.floor(1.5 * math.sqrt(n_windows))


def subsampling_interval(differences: FloatArray, level: float) -> tuple[FloatArray, FloatArray]:
    """Self-normalised subsampling over every overlapping run of ``floor(1.5 sqrt(W))`` windows."""
    n = differences.shape[1]
    b = subsampling_block(n)
    runs = np.lib.stride_tricks.sliding_window_view(differences, b, axis=1)
    mean, spread = differences.mean(axis=1), differences.std(axis=1, ddof=1)
    gap = runs.mean(axis=2) - mean[:, None]
    # A run whose mean equals the overall mean gives a gap of rounding error, not of zero.
    gap[np.abs(gap) <= 1e-12 * np.abs(differences).max(axis=1)[:, None]] = 0.0
    flat = runs.max(axis=2) == runs.min(axis=2)
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = math.sqrt(b) * gap / runs.std(axis=2, ddof=1)
    ratio[flat] = np.where(gap[flat] == 0.0, 0.0, np.copysign(np.inf, gap[flat]))
    ordered = np.sort(ratio, axis=1)
    m, tail = ordered.shape[1], (1.0 - level) / 2
    low = ordered[:, _inverse_cdf_index(tail, m)]
    high = ordered[:, _inverse_cdf_index(1.0 - tail, m)]
    constant = differences.max(axis=1) == differences.min(axis=1)
    scale = spread / math.sqrt(n)
    with np.errstate(invalid="ignore"):
        lower = np.where(constant, mean, mean - high * scale)
        upper = np.where(constant, mean, mean - low * scale)
    return lower, upper


def _inverse_cdf_index(q: float, m: int) -> int:
    """Index of the smallest order statistic whose empirical cdf reaches ``q``."""
    return max(0, math.ceil(round(q * m, 9)) - 1)


# ---------------------------------------------------------------- the preference candidate
class Preference(IntEnum):
    """Outcomes in the order they are evaluated."""

    FAMILY_REJECTED = 0
    NOT_DECIDABLE = 1
    A_PREFERRED_IN_FAMILY = 2
    B_PREFERRED_IN_FAMILY = 3
    NOT_DISTINGUISHED = 4


def theta_sign(k: FloatArray, ratio: float) -> IntArray:
    """Sign of the expected score difference if ``A = ratio * B`` and the truth is ``k * B``."""
    theta = k * math.log(ratio) - (ratio - 1.0)
    return np.where(np.abs(theta) < THETA_ZERO, 0, np.sign(theta)).astype(np.int64)


def true_theta_sign(a: float, b: float) -> int:
    """The same for forecasts at ``a`` and ``b`` times a truth of mean one."""
    return int(theta_sign(np.array([1.0 / b]), a / b)[0])


def family_preference(retained: BoolArray, scales: FloatArray, ratio: float) -> IntArray:
    """One :class:`Preference` per row of ``retained``, ``(n, scales)``.

    ``retained[i, s]`` says that at least one clustering at ``scales[s]`` times B's total was not
    rejected on schedule ``i``.
    """
    sign = theta_sign(scales, ratio)
    outcome = np.full(retained.shape[0], int(Preference.NOT_DISTINGUISHED), dtype=np.int64)
    outcome[~(retained & (sign >= 0)).any(axis=1)] = Preference.B_PREFERRED_IN_FAMILY
    outcome[~(retained & (sign <= 0)).any(axis=1)] = Preference.A_PREFERRED_IN_FAMILY
    outcome[retained[:, 0] | retained[:, -1]] = Preference.NOT_DECIDABLE
    outcome[~retained.any(axis=1)] = Preference.FAMILY_REJECTED
    return outcome


def outcome_counts(outcome: IntArray) -> list[int]:
    return [int(n) for n in np.bincount(outcome, minlength=len(Preference))]


# ---------------------------------------------------------------- known-bad controls
def withdrawn_rule(
    gain: FloatArray, law_b_rejected: BoolArray, law_a_rejected: BoolArray
) -> BoolArray:
    """Revision 1's R1 to R3. Withdrawn because it prefers strictly worse forecasts."""
    return np.asarray((gain > 0) & law_b_rejected & ~law_a_rejected)


def supported(rejected: BoolArray, power: Mapping[str, float], floor: float) -> BoolArray:
    """``not_rejected``: no component rejects and every listed power reaches ``floor``."""
    adequate = all(value >= floor for value in power.values())
    return np.asarray(~rejected & adequate)

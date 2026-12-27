"""SYNTHETIC. INT's two one-sided bounds and controls PC-1 and PC-5, on arrays of counts.

Every function takes the window counts of ``S`` schedules and the true expected count ``mu`` of each
window given its history, both ``(S, W)``. On Bed I ``mu`` is the bed's mean; on Bed T it is the
exact conditional mean. Neither the functions nor their answers depend on which.

Neither bound is adopted by anything here (``docs/INFERENCE_DESIGN.md`` section 5.1).
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping

import numpy as np
from numpy.typing import NDArray
from scipy import stats
from scipy.special import logsumexp

from rupture.scoring.calibration.candidates import t_interval
from rupture.scoring.calibration.frozen import factor
from rupture.scoring.calibration.stage2_frozen import Stage2, find, number

IntArray = NDArray[np.int64]
FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]
Flags = dict[str, BoolArray]
"""One value per schedule and statement, so that a caller can also count within a selection."""

TIE, CHALLENGER_RIGHT = "tie", "challenger_right"
OVERREACH_PAIRS = ("flat", "baseline_too_high_when_busy")
"""Pairs on which the file asks how often ``theta(k_L)`` lies above the true ``theta``."""

_BISECTIONS = 80


def tally(flags: Mapping[str, BoolArray], where: BoolArray | None = None) -> dict[str, int]:
    """How many schedules, or how many of the selected ones, each statement holds for."""
    return {k: int((flag if where is None else flag & where).sum()) for k, flag in flags.items()}


# ---------------------------------------------------------------- forecasts and differences
def _lattice_steps(text: str) -> list[int]:
    return [int(j) for j in re.findall(r"10\^\((-?\d+)/20\)", text)]


def forecasts(
    frozen: Stage2, pair: str, mu: FloatArray, centre: float
) -> tuple[FloatArray, FloatArray]:
    """``(A, B)``: expected counts of challenger and baseline. ``centre`` is the file's ``C``."""
    text = frozen.row("INT")["level"]["pairs"][pair]
    steps = _lattice_steps(text)
    b, a = frozen.tie_multipliers
    if pair == TIE:
        return a * mu, b * mu
    if pair == "flat":
        return np.full(mu.shape, a * centre), np.full(mu.shape, b * centre)
    if pair == CHALLENGER_RIGHT:
        return mu, factor(steps[0]) * mu
    if pair == "baseline_right":
        return factor(steps[0]) * mu, mu
    if pair == "baseline_too_high_when_busy":
        baseline = np.where(mu >= centre, number(text, r"B_w = (\d+) mu_w where") * mu, mu)
        return factor(steps[0]) * baseline, baseline
    if pair == "ratio_varies":
        busy, other = steps
        return np.where(mu >= centre, factor(busy), factor(other)) * mu, mu
    msg = f"the pair {pair!r} is in the frozen file and has no code"
    raise ValueError(msg)


def score_difference(counts: IntArray | FloatArray, a: FloatArray, b: FloatArray) -> FloatArray:
    """``D_w``; with the expected counts in place of ``counts``, its expectation."""
    return np.asarray(counts * np.log(a / b) - (a - b), dtype=np.float64)


# ---------------------------------------------------------------- the two candidates
def t_lower(differences: FloatArray, confidence: float) -> FloatArray:
    """INT-TS for ``A >= B``: ``mean - t(confidence, W-1) s / sqrt(W)``; the mean if ``s = 0``."""
    return t_interval(differences, 2 * confidence - 1)[0]


def log_betting_product(
    counts: IntArray, expected: FloatArray, fractions: tuple[float, ...]
) -> FloatArray:
    """``log E(k)`` of INT-BET, with ``expected`` the array ``k Lambda_w``."""
    excess = counts / expected - 1.0
    products = np.stack([np.log1p(g * excess).sum(axis=-1) for g in fractions])
    return np.asarray(logsumexp(products, axis=0) - math.log(len(fractions)))


def betting_rejects(frozen: Stage2, counts: IntArray, expected: FloatArray) -> BoolArray:
    """``E(k) >= 40``: some window's true expected count is above ``expected``."""
    log_e = log_betting_product(counts, expected, frozen.betting_fractions)
    return np.asarray(log_e >= math.log(frozen.betting_threshold))


def betting_bound(frozen: Stage2, counts: IntArray, baseline: FloatArray) -> FloatArray:
    """``k_L``, the largest ``k`` with ``E(k) >= 40``, or 0 for a schedule without events.

    ``E`` falls with ``k``. It is at most 1 where every window's factor is, at the largest
    ``n_w / Lambda_w``, and grows without limit as ``k`` goes to 0 if there is any event.
    """
    high = (counts / baseline).max(axis=-1)
    low = np.zeros_like(high)
    some = high > 0
    for _ in range(_BISECTIONS):
        middle = np.where(some, 0.5 * (low + high), 1.0)
        reached = betting_rejects(frozen, counts, middle[:, None] * baseline) & some
        low = np.where(reached, middle, low)
        high = np.where(reached, high, middle)
    return low


# ---------------------------------------------------------------- misses and detections
def miss_flags(
    frozen: Stage2, counts: IntArray, mu: FloatArray, centre: float | None = None
) -> Flags:
    """Which schedules each bound misses on.

    Without ``centre`` only the tie pair is judged, which on a homogeneous bed stands for all six.
    With it, all six pairs are, and the reported overreach of ``theta(k_L)`` is added.
    """
    pairs = tuple(frozen.row("INT")["level"]["pairs"]) if centre is not None else (TIE,)
    out: Flags = {}
    for pair in pairs:
        a, b = forecasts(frozen, pair, mu, math.nan if centre is None else centre)
        theta = score_difference(mu, a, b).mean(axis=1)
        lower = t_lower(score_difference(counts, a, b), frozen.confidence)
        out[f"INT-TS|{pair}|miss"] = lower > theta
        if pair == TIE:
            k = 1.0 / frozen.tie_multipliers[0]  # the file's k = 2: k Lambda_w is mu_w
            out[f"INT-BET|{pair}|miss"] = betting_rejects(frozen, counts, k * b)
        if pair in OVERREACH_PAIRS:
            k_low = betting_bound(frozen, counts, b)[:, None]
            bound = score_difference(k_low * b, a, b).mean(axis=1)
            out[f"INT-BET|{pair}|theta_at_k_L_above_theta"] = bound > theta
    return out


def detection_steps(frozen: Stage2) -> tuple[int, ...]:
    """Lattice steps of the baseline: the one with a mark first, then the reported ones."""
    spec = frozen.row("INT")
    judged = _lattice_steps(spec["level"]["pairs"][CHALLENGER_RIGHT])
    text = spec["detection"]["set_up"]
    return (*judged, *(int(j) for j in find(text, r"j = (-?\d+) and (-?\d+) are reported")))


def detection_flags(frozen: Stage2, counts: IntArray, mu: FloatArray) -> Flags:
    """Which schedules each bound shows the right challenger to be better on."""
    out: Flags = {}
    for j in detection_steps(frozen):
        a, b = mu, factor(j) * mu
        lower = t_lower(score_difference(counts, a, b), frozen.confidence)
        out[f"INT-TS|detected@{j}"] = lower > 0
        tie_point = (a - b) / np.log(a / b)
        out[f"INT-BET|detected@{j}"] = betting_rejects(frozen, counts, tie_point)
    return out


# ---------------------------------------------------------------- positive controls
def unsafe_side_misses(frozen: Stage2, counts: IntArray, mu: FloatArray) -> BoolArray:
    """PC-5: the t bound on the side an unseen cluster can reach, on the tie pair."""
    a, b = forecasts(frozen, TIE, mu, math.nan)
    upper = t_interval(score_difference(counts, a, b), 2 * frozen.confidence - 1)[1]
    return np.asarray(upper < 0)


def poisson_rejects(counts: IntArray, mu: FloatArray, tail: float) -> BoolArray:
    """PC-1's N-test, window by window: ``P(N <= n)`` or ``P(N >= n)`` at most ``tail``."""
    low, high = stats.poisson.cdf(counts, mu), stats.poisson.sf(counts - 1, mu)
    return np.asarray((low <= tail) | (high <= tail))


def pc_1(frozen: Stage2, counts: IntArray, mu: FloatArray) -> dict[str, int]:
    """The busy windows and how many of them the Poisson N-test rejects the true mean in."""
    spec = frozen.control("PC-1")
    busy = mu >= number(spec["windows"], r"mu_w >= (\d+)")
    tail = number(spec["procedure"], r"at most ([\d.]+) under Poisson")
    rejected = poisson_rejects(counts, mu, tail) & busy
    return {"windows": int(busy.sum()), "rejected": int(rejected.sum())}

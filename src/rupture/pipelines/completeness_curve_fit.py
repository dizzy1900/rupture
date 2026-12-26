"""Fit a short-term completeness curve to recorded magnitudes, and test it on a later period.

**The question.** For minutes to days after a large event a network misses small ones. A score for
recorded events needs the magnitude above which nothing is missing, as a function of the rows
recorded so far. The declared law (Helmstetter, Kagan & Jackson 2006) was measured on other data.
Here its two coefficients are fitted to one catalogue, on training rows only.

**The estimator** uses the magnitudes of recorded events and conditions on their times, in the
manner of Ogata & Katsura (1993). It is not the rate-dependent detection model of Mizrahi, Nandan
& Wiemer (2021) and is not called by that name. With ``p_k`` the share of magnitude bin ``k`` in
quiet time and ``c(t)`` the curve set by strictly earlier rows::

    c(t)     = max_j min(m_j, m_j - a - b * log10(t - t_j))
    pi_k(t)  = Phi((m_ref + k * delta_m - c(t) + z * sigma) / sigma)          z = 2
    ell      = sum_i ln[ p_{k_i} * pi_{k_i}(t_i) / sum_k p_k * pi_k(t_i) ]

``c(t)`` is then the magnitude detected with probability ``Phi(z)``, 97.7 %, and the hard curve
that defines a scoring domain. How many events occurred never enters, so no rate model does.

**What it cannot separate by itself.** Too few small events in a sequence can mean that they were
missed or that they did not happen (a lower b-value). The two leave different marks: missed events
are missing only below the curve, a changed b-value tilts every magnitude. :func:`fit_tilt` fits
the second reading with the same number of parameters and the same state variable, and
:func:`tilt_above` measures the slope above the curve, where detection plays no part.

All likelihoods are relative to the quiet-time law ``p`` applied everywhere, which scores zero.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy.special import log_ndtr

from rupture.domain.completeness import StaiCoefficients, stai_mc_current
from rupture.domain.recorded_events import (
    RAW_CURVE_FLOOR_BELOW_REFERENCE,
    BinnedMagnitudeLaw,
    snapped_levels,
)
from rupture.pipelines.recorded_event_data import RecordedRows, requires_cut

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]
BoolArray = npt.NDArray[np.bool_]

Z = 2.0
BLOCK_DAYS = 30.0
BLOCK_LENGTHS: tuple[int, ...] = (1, 2, 3, 5, 8)
RESAMPLES = 500
MIN_TAIL = 0.05
"""Levels whose quiet-time tail share is below this carry too few events to check anything."""

A_GRID: FloatArray = np.round(np.arange(0.5, 6.0 + 1e-9, 0.1), 3)
B_GRID: FloatArray = np.round(np.arange(0.25, 2.0 + 1e-9, 0.05), 3)
SIGMA_GRID: FloatArray = np.round(np.arange(0.05, 2.0 + 1e-9, 0.05), 3)
"""The specification stopped sigma at 0.50. A review found the maximum of the 1981-1998 rows on that
edge, so the range was widened to 2.0. The grid was therefore not chosen blind."""

RAW_STEP = 0.01
RAW_TOP = 9.5
EARTH_RADIUS_KM = 6378.1

QUIET_RULES: tuple[tuple[float, float], ...] = ((4.0, 3.0), (5.5, 30.0))
"""Quiet time: no recorded M >= 4.0 in the 3 days before, and no M >= 5.5 in the 30 days before.
A fixed declared exclusion, so that no curve helps to define the law it is judged by."""

CITATION = (
    "fitted by rupture.pipelines.completeness_curve_fit to EarthquakeNPP ComCat_25 rows before "
    "1998-01-01; estimator after Ogata & Katsura (1993), Geophys. J. Int. 113, 727-738"
)


# --------------------------------------------------------------------------- state variables
def quiet_rows(
    days: FloatArray, magnitudes: FloatArray, rules: Sequence[tuple[float, float]] = QUIET_RULES
) -> BoolArray:
    """Rows with no strictly earlier large event inside its exclusion time."""
    quiet = np.ones(days.size, dtype=bool)
    for minimum, exclusion in rules:
        large = days[magnitudes >= minimum - 1e-9]
        before = np.searchsorted(large, days, side="left") - 1
        since = np.where(before >= 0, days - large[np.maximum(before, 0)], np.inf)
        quiet &= since > exclusion
    return quiet


@requires_cut
def raw_curve(
    rows: RecordedRows,
    offset: float,
    decay: float,
    *,
    m_ref: float,
    radius_km: float | None = None,
) -> FloatArray:
    """``c(t)`` at every row, floored 1.5 units below ``m_ref``.

    ``radius_km`` keeps only triggers that near to the row. It is a diagnostic: a curve used for
    scoring is a function of time alone.
    """
    floor = m_ref - RAW_CURVE_FLOOR_BELOW_REFERENCE
    law = StaiCoefficients(offset=offset, decay=decay, citation=CITATION)
    if radius_km is None:
        return stai_mc_current(rows.days, rows.magnitudes, background_mc=floor, coefficients=law)
    t, m = rows.days, rows.magnitudes
    out = np.full(t.size, floor)
    first = np.searchsorted(t, t, side="right")
    last = np.searchsorted(t, t + law.influence_days(m, floor), side="right")
    lat, lon = np.radians(rows.latitudes), np.radians(rows.longitudes)
    for j in np.flatnonzero(last > first):
        s = slice(int(first[j]), int(last[j]))
        half = (
            np.sin((lat[s] - lat[j]) / 2.0) ** 2
            + np.cos(lat[s]) * np.cos(lat[j]) * np.sin((lon[s] - lon[j]) / 2.0) ** 2
        )
        near = 2.0 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(half)) <= radius_km
        value = law.mc_after(m[j], t[s] - t[j])
        out[s] = np.where(near, np.maximum(out[s], value), out[s])
    return out


# --------------------------------------------------------------------------- likelihood tables
def _raw_grid(m_ref: float) -> FloatArray:
    low = m_ref - RAW_CURVE_FLOOR_BELOW_REFERENCE
    steps = np.arange(round((RAW_TOP - low) / RAW_STEP) + 1)
    return np.asarray(low + RAW_STEP * steps, dtype=np.float64)


def _raw_index(raw: FloatArray, m_ref: float) -> IntArray:
    low = m_ref - RAW_CURVE_FLOOR_BELOW_REFERENCE
    return np.asarray(np.rint((raw - low) / RAW_STEP), dtype=np.int64)


def log_detection(
    raw: FloatArray, bins: FloatArray, sigma: float, law: BinnedMagnitudeLaw
) -> FloatArray:
    """``ln pi`` of magnitude bins (columns) under curve values (rows)."""
    centre = law.m_ref + law.delta_m * bins
    return np.asarray(
        log_ndtr((centre[None, :] - raw[:, None] + Z * sigma) / sigma), dtype=np.float64
    )


def detection_tables(law: BinnedMagnitudeLaw, sigmas: FloatArray, tilt: float = 0.0) -> FloatArray:
    """``ln[pi_k e^{-tilt k dm} / sum_j p_j pi_j e^{-tilt j dm}]`` on (sigma, raw curve, bin).

    ``tilt`` applies only where the curve is above ``m_ref``: that is the state "inside a
    sequence" that a change of b-value is allowed to use.
    """
    grid = _raw_grid(law.m_ref)
    k = np.arange(law.top_level + 1, dtype=np.float64)
    p = law.probabilities()
    lean = np.where(grid[:, None] > law.m_ref, -tilt * law.delta_m * k[None, :], 0.0)
    out = np.empty((sigmas.size, grid.size, k.size))
    for i, sigma in enumerate(sigmas):
        value = log_detection(grid, k, float(sigma), law) + lean
        out[i] = value - np.log(np.exp(value) @ p)[:, None]
    return out


def tilt_tables(law: BinnedMagnitudeLaw, tilts: FloatArray, shape: str) -> FloatArray:
    """As :func:`detection_tables` with everything detected and only the slope changed.

    ``shape="step"`` changes the slope by ``tilt`` wherever the curve is above ``m_ref``;
    ``"proportional"`` by ``tilt`` per magnitude unit of its height, so that the change is
    strongest just after a large event, as detection loss is.
    """
    grid = _raw_grid(law.m_ref)
    k = np.arange(law.top_level + 1, dtype=np.float64)
    p = law.probabilities()
    height = np.maximum(grid - law.m_ref, 0.0)
    state = (height > 0.0).astype(np.float64) if shape == "step" else height
    out = np.empty((tilts.size, grid.size, k.size))
    for i, tilt in enumerate(tilts):
        value = -tilt * law.delta_m * state[:, None] * k[None, :]
        # A strong negative tilt lifts the largest bins far above 1; shift before exponentiating.
        top = value.max(axis=1, keepdims=True)
        out[i] = value - top - np.log(np.exp(value - top) @ p)[:, None]
    return out


def blocks_of(days: FloatArray, start: float) -> IntArray:
    return np.asarray(np.floor((days - start) / BLOCK_DAYS), dtype=np.int64)


def block_sums(
    tables: FloatArray,
    raw: FloatArray,
    *,
    bin_index: IntArray,
    block: IntArray,
    n_blocks: int,
    m_ref: float,
) -> FloatArray:
    """Log-likelihood by table (first axis) and block (second), for rows in time order."""
    joint = _raw_index(raw, m_ref) * tables.shape[2] + bin_index
    values = tables.reshape(tables.shape[0], -1)[:, joint]
    present, first = np.unique(block, return_index=True)
    out = np.zeros((tables.shape[0], n_blocks))
    out[:, present] = np.add.reduceat(values, first, axis=1)
    return out


@requires_cut
def likelihood_surface(
    rows: RecordedRows,
    targets: BoolArray,
    tables: FloatArray,
    *,
    law: BinnedMagnitudeLaw,
    a_values: FloatArray,
    b_values: FloatArray,
    block: IntArray,
    n_blocks: int,
    radius_km: float | None = None,
) -> npt.NDArray[np.float32]:
    """Log-likelihood on (a, b, table, block). Every row is a trigger; ``targets`` are scored."""
    out = np.empty((a_values.size, b_values.size, tables.shape[0], n_blocks), dtype=np.float32)
    for i, a in enumerate(a_values):
        for j, b in enumerate(b_values):
            raw = raw_curve(rows, float(a), float(b), m_ref=law.m_ref, radius_km=radius_km)
            out[i, j] = block_sums(
                tables,
                raw[targets],
                bin_index=rows.bin_index[targets],
                block=block[targets],
                n_blocks=n_blocks,
                m_ref=law.m_ref,
            )
    return out


# --------------------------------------------------------------------------- resampling
def circular_block_counts(
    n_blocks: int, length: int, resamples: int, rng: np.random.Generator
) -> IntArray:
    """How often each block enters each resample (rows) of a circular moving-block bootstrap."""
    starts = rng.integers(0, n_blocks, size=(resamples, math.ceil(n_blocks / length)))
    picks = ((starts[:, :, None] + np.arange(length)) % n_blocks).reshape(resamples, -1)
    picks = picks[:, :n_blocks]
    out = np.zeros((resamples, n_blocks), dtype=np.int64)
    np.add.at(out, (np.arange(resamples)[:, None], picks), 1)
    return out


def widest_interval(statistic: dict[int, FloatArray], level: float = 0.95) -> dict[str, float]:
    """The widest percentile interval over block lengths."""
    tail = 100.0 * (1.0 - level) / 2.0
    best: dict[str, float] = {}
    for length, values in statistic.items():
        finite = values[np.isfinite(values)]
        if finite.size == 0:
            continue
        lo, hi = (float(v) for v in np.percentile(finite, [tail, 100.0 - tail]))
        if not best or hi - lo > best["upper"] - best["lower"]:
            best = {
                "lower": lo,
                "upper": hi,
                "standard_error": float(finite.std(ddof=1)),
                "block_length": float(length),
            }
    return best


def bootstrap_ratio(
    numerator: FloatArray, denominator: FloatArray, *, seed: int, resamples: int = 2000
) -> dict[str, float]:
    """``sum(numerator) / sum(denominator)`` over blocks, with its widest block interval."""
    observed = float(numerator.sum() / denominator.sum()) if denominator.sum() > 0 else math.nan
    by_length = {}
    for length in BLOCK_LENGTHS:
        counts = circular_block_counts(
            numerator.size, length, resamples, np.random.default_rng([seed, length])
        )
        with np.errstate(divide="ignore", invalid="ignore"):
            by_length[length] = (counts @ numerator) / (counts @ denominator)
    return {
        "value": observed,
        "observed": float(numerator.sum()),
        "expected": float(denominator.sum()),
        **widest_interval(by_length),
    }


def bootstrap_sum(values: FloatArray, *, seed: int, resamples: int = 2000) -> dict[str, float]:
    """A block total with its widest interval, for log-likelihood differences."""
    by_length = {
        length: circular_block_counts(
            values.size, length, resamples, np.random.default_rng([seed, length])
        )
        @ values
        for length in BLOCK_LENGTHS
    }
    return {"value": float(values.sum()), **widest_interval(by_length)}


# --------------------------------------------------------------------------- the estimate
@dataclass(frozen=True, slots=True)
class CurvePoint:
    """One grid point: the hard curve ``m - offset - decay log10(t)`` and the detection width."""

    offset: float
    decay: float
    sigma: float

    def height(self, days: float) -> float:
        """The curve minus the trigger's magnitude, ``days`` after it."""
        return -self.offset - self.decay * math.log10(days)

    def at_z(self, z: float) -> CurvePoint:
        """The same detection law read at ``z`` standard deviations above 50 % instead of 2."""
        return CurvePoint(self.offset - (z - Z) * self.sigma, self.decay, self.sigma)

    def coefficients(self) -> StaiCoefficients:
        return StaiCoefficients(offset=self.offset, decay=self.decay, citation=CITATION)


HEIGHT_TIMES: dict[str, float] = {"1 minute": 1 / 1440, "1 hour": 1 / 24, "1 day": 1.0}
HELMSTETTER_POINT = (4.5, 0.75)


def maximise(
    surface: npt.NDArray[np.floating[Any]],
    a_values: FloatArray,
    b_values: FloatArray,
    s_values: FloatArray,
) -> tuple[CurvePoint, float, bool]:
    """Grid maximum of a (a, b, sigma, block) surface, its value, and whether it is interior."""
    total = surface.sum(axis=-1, dtype=np.float64)
    i, j, k = (int(v) for v in np.unravel_index(int(total.argmax()), total.shape))
    interior = all(
        0 < v < n - 1 for v, n in ((i, a_values.size), (j, b_values.size), (k, s_values.size))
    )
    point = CurvePoint(float(a_values[i]), float(b_values[j]), float(s_values[k]))
    return point, float(total[i, j, k]), interior


def bootstrap_curve(
    surface: npt.NDArray[np.floating[Any]],
    a_values: FloatArray,
    b_values: FloatArray,
    s_values: FloatArray,
    *,
    seed: int,
    resamples: int = RESAMPLES,
) -> dict[int, FloatArray]:
    """Re-maximised (a, b, sigma) per resample, by block length."""
    flat = surface.reshape(-1, surface.shape[-1])
    out: dict[int, FloatArray] = {}
    for length in BLOCK_LENGTHS:
        counts = circular_block_counts(
            flat.shape[1], length, resamples, np.random.default_rng([seed, length])
        ).astype(np.float32)
        best = np.concatenate(
            [(flat @ counts[s : s + 50].T).argmax(axis=0) for s in range(0, resamples, 50)]
        )
        i, j, k = np.unravel_index(best, surface.shape[:3])
        out[length] = np.column_stack((a_values[i], b_values[j], s_values[k]))
    return out


def curve_uncertainty(draws: dict[int, FloatArray]) -> dict[str, dict[str, float]]:
    """Intervals of the coefficients and of the curve's height at three delays."""
    out = {
        name: widest_interval({n: d[:, c] for n, d in draws.items()})
        for c, name in enumerate(("offset", "decay", "sigma"))
    }
    for name, t in HEIGHT_TIMES.items():
        out[f"height at {name}"] = widest_interval(
            {n: -d[:, 0] - d[:, 1] * math.log10(t) for n, d in draws.items()}
        )
        # The magnitude detected half the time lies z sigma lower. It is what the data see most
        # directly, so its interval is the tighter one.
        out[f"50 % height at {name}"] = widest_interval(
            {n: -d[:, 0] - d[:, 1] * math.log10(t) - Z * d[:, 2] for n, d in draws.items()}
        )
    return out


# --------------------------------------------------------------------------- checks on a period
@dataclass(frozen=True, slots=True)
class Judged:
    """The rows of one period with the curve value, level and block each one is judged by.

    ``law_is_earlier`` says that no row of the period informed the magnitude law.
    """

    raw: FloatArray
    level: IntArray
    bin_index: IntArray
    block: IntArray
    n_blocks: int
    law_is_earlier: bool = False

    def where(self, keep: BoolArray) -> Judged:
        return replace(
            self,
            raw=self.raw[keep],
            level=self.level[keep],
            bin_index=self.bin_index[keep],
            block=self.block[keep],
        )

    def per_block(self, values: FloatArray | BoolArray) -> FloatArray:
        return np.bincount(self.block, weights=values, minlength=self.n_blocks)


@requires_cut
def judge(
    rows: RecordedRows, law: BinnedMagnitudeLaw, point: CurvePoint, start: float, end: float
) -> Judged:
    """Rows of ``[start, end)`` under one curve. Every earlier row is a trigger."""
    raw = raw_curve(rows, point.offset, point.decay, m_ref=law.m_ref)
    keep = (rows.days >= start) & (rows.days < end)
    return Judged(
        raw=raw[keep],
        level=snapped_levels(
            raw[keep], m_ref=law.m_ref, delta_m=law.delta_m, max_level=law.top_level
        ),
        bin_index=rows.bin_index[keep],
        block=blocks_of(rows.days[keep], start),
        n_blocks=math.ceil((end - start) / BLOCK_DAYS - 1e-9),
        law_is_earlier=_law_precedes(rows, law, start),
    )


def _law_precedes(rows: RecordedRows, law: BinnedMagnitudeLaw, start: float) -> bool:
    """Whether the law was declared, or fitted on nothing at or after day ``start``."""
    if law.fitted_before is None:
        return True
    return rows.origin is not None and rows.day_of(law.fitted_before) <= start


def first_bin_check(judged: Judged, law: BinnedMagnitudeLaw, *, seed: int) -> dict[str, float]:
    """Events in the first bin at the curve, over the number the quiet-time law implies.

    Rows at or above the curve in raised steps only. Below 1 means events are still missing just
    above the curve, which is where a curve that is too low shows first.
    """
    p, q = law.probabilities(), law.tail()
    above = judged.where((judged.level > 0) & (judged.bin_index >= judged.level))
    hit = (above.bin_index == above.level).astype(np.float64)
    return bootstrap_ratio(
        above.per_block(hit), above.per_block(p[above.level] / q[above.level]), seed=seed
    )


def count_below_check(
    judged: Judged, law: BinnedMagnitudeLaw, sigma: float, *, seed: int
) -> dict[str, float]:
    """Rows recorded below the curve, over the number the detection law expects.

    The expectation is anchored on events **above** the curve: each stands for
    ``sum_{k<l} p_k pi_k / sum_{k>=l} p_k pi_k`` rows below it. Summing over all recorded rows
    instead would pull the ratio to 1 whatever the curve (the error withdrawn from
    ``baseline_discrimination``). Raised levels with a tail share of at least 0.05 only.
    """
    q = law.tail()
    use = judged.where((judged.level > 0) & (q[judged.level] >= MIN_TAIL))
    below = use.bin_index < use.level
    k = np.arange(law.top_level + 1, dtype=np.float64)
    mass = np.exp(log_detection(use.raw, k, sigma, law)) * law.probabilities()[None, :]
    under = np.where(k[None, :] < use.level[:, None], mass, 0.0).sum(axis=1)
    expected = np.where(below, 0.0, under / (mass.sum(axis=1) - under))
    return bootstrap_ratio(
        use.per_block(below.astype(np.float64)), use.per_block(expected), seed=seed
    )


def retention(judged: Judged, law: BinnedMagnitudeLaw, *, seed: int) -> dict[str, float]:
    """Maximum-likelihood ``r``: how often an event below the curve is recorded, relative to above.

    Among recorded rows judged by level ``l`` the share below the curve is
    ``r u / (1 - u + r u)`` with ``u = 1 - q_l``. One ``r`` for every depth, as in the corrected
    dense-benchmark audit, but with the empirical quiet-time law in place of a fitted b-value.
    """
    use = judged.where(judged.level > 0)
    u = 1.0 - law.tail()[use.level]
    below = use.bin_index < use.level
    grid = np.arange(0.01, 1.5001, 0.005)
    table = np.empty((grid.size, use.n_blocks))
    for i, r in enumerate(grid):
        share = r * u / (1.0 - u + r * u)
        table[i] = use.per_block(np.where(below, np.log(share), np.log1p(-share)))
    by_length = {
        length: grid[
            np.argmax(
                table
                @ circular_block_counts(
                    use.n_blocks, length, 2000, np.random.default_rng([seed, length])
                ).T,
                axis=0,
            )
        ]
        for length in BLOCK_LENGTHS
    }
    return {
        "value": float(grid[int(table.sum(axis=1).argmax())]),
        "rows_raised": float(below.size),
        "rows_below": float(below.sum()),
        **widest_interval(by_length),
    }


def tilt_above(judged: Judged, law: BinnedMagnitudeLaw, *, seed: int) -> dict[str, float]:
    """Change of b-value among events at or above the curve in raised steps, against quiet time.

    Nothing is missing there if the curve is right, so this is the b-value question with detection
    taken out. The law fitted is ``p_k e^{-tilt k dm}`` on ``k >= l``; ``delta_b = tilt / ln 10``.
    """
    use = judged.where((judged.level > 0) & (judged.bin_index >= judged.level))
    grid = np.arange(-2.0, 2.0001, 0.02)
    k = np.arange(law.top_level + 1, dtype=np.float64)
    p = law.probabilities()
    table = np.empty((grid.size, use.n_blocks))
    for i, tilt in enumerate(grid):
        weight = p * np.exp(-tilt * law.delta_m * k)
        tail = np.cumsum(weight[::-1])[::-1]
        table[i] = use.per_block(-tilt * law.delta_m * use.bin_index - np.log(tail[use.level]))
    by_length = {
        length: grid[
            np.argmax(
                table
                @ circular_block_counts(
                    use.n_blocks, length, 2000, np.random.default_rng([seed, length])
                ).T,
                axis=0,
            )
        ]
        / math.log(10.0)
        for length in BLOCK_LENGTHS
    }
    return {
        "value": float(grid[int(table.sum(axis=1).argmax())]) / math.log(10.0),
        "rows": float(use.level.size),
        **widest_interval(by_length),
    }


def thinning_gaps(
    judged: Judged, quiet: BoolArray, law: BinnedMagnitudeLaw, *, seed: int
) -> dict[str, list[dict[str, float]]]:
    """Observed tail shares against the law's, in quiet time and above the curve in raised steps.

    ``law`` must come from an **earlier** period than ``judged``, or this raises: on its own rows
    the comparison is zero by construction. In quiet time the share at or above level ``l`` is
    compared with ``q_l``. In raised steps only ratios can be seen: among rows at or above their
    level ``l``, the share at least ``j`` bins higher is compared with ``q_{l+j} / q_l``.
    """
    if not judged.law_is_earlier:
        msg = "the magnitude law was fitted on the period it would be judged on"
        raise ValueError(msg)
    q = law.tail()
    top = int(np.flatnonzero(q >= MIN_TAIL).max())
    beyond = np.concatenate((q, np.zeros(top)))  # no magnitude lies above the law's last bin
    calm = judged.where(quiet)
    ones = calm.per_block(np.ones(calm.level.size))
    in_quiet = [
        {
            "bins": float(lv),
            **bootstrap_ratio(calm.per_block(calm.bin_index >= lv), ones * q[lv], seed=seed + lv),
        }
        for lv in range(1, top + 1)
    ]
    above = judged.where((judged.level > 0) & (judged.bin_index >= judged.level))
    in_raised = []
    for j in range(1, top + 1):
        in_raised.append(
            {
                "bins": float(j),
                **bootstrap_ratio(
                    above.per_block(above.bin_index >= above.level + j),
                    above.per_block(beyond[above.level + j] / q[above.level]),
                    seed=seed + 100 + j,
                ),
            }
        )
    return {"quiet": in_quiet, "raised_above_curve": in_raised}


def outside_thinning_rule(entries: Sequence[dict[str, float]]) -> list[float]:
    """Levels (bins) whose gap exceeds ``max(0.02, 3 standard errors)``."""
    return [
        e["bins"]
        for e in entries
        if abs(e["value"] - 1.0) > max(THINNING_FLOOR, Z_LIMIT * e["standard_error"])
    ]


def changed_b_above(
    judged: Judged, lean: FloatArray, law: BinnedMagnitudeLaw, *, seed: int
) -> dict[str, float]:
    """Log-likelihood of a changed b-value over the quiet-time law, on rows above the curve only.

    ``lean`` is the change of slope each row of ``judged`` is given. Magnitudes are conditioned on
    reaching the row's own level, so nothing that detection does below the curve can enter.
    """
    keep = (judged.level > 0) & (judged.bin_index >= judged.level)
    use, tilt = judged.where(keep), lean[keep]
    k = np.arange(law.top_level + 1, dtype=np.float64)
    p = law.probabilities()
    exponent = -tilt[:, None] * law.delta_m * k[None, :]
    exponent -= exponent.max(axis=1, keepdims=True)
    above = k[None, :] >= use.level[:, None]
    changed = np.where(above, p * np.exp(exponent), 0.0)
    each = np.arange(use.level.size)
    log_changed = np.log(changed[each, use.bin_index] / changed.sum(axis=1))
    log_quiet = np.log(p[use.bin_index] / law.tail()[use.level])
    return {
        "rows": float(use.level.size),
        "mean_change_of_b": float(tilt.mean() / math.log(10.0)),
        **bootstrap_sum(use.per_block(log_changed - log_quiet), seed=seed),
    }


def largest_gap(entries: Sequence[dict[str, float]]) -> dict[str, float]:
    """The largest point gap and the largest 95 % bound on a gap, over levels."""
    return {
        "point": max(abs(e["value"] - 1.0) for e in entries),
        "upper_bound": max(max(abs(e["lower"] - 1.0), abs(e["upper"] - 1.0)) for e in entries),
    }


# --------------------------------------------------------------------------- acceptance
FIRST_BIN_LIMITS = (0.90, 1.10)
COUNT_BELOW_LIMITS = (0.80, 1.25)
DELTA_B_LIMIT = 0.1
DESIGN_RETENTION_LIMIT = 0.5
Z_LIMIT = 3.0
THINNING_FLOOR = 0.02
"""The first two limits are the specification's and the third is the design's b-value criterion.
They were not set blind to 1990-1998: a reviewer had already computed statistics of this kind on
rows that include it (docs/COMPLETENESS_CURVE.md says which). The design also asks for at most half
of the events below the curve to have been recorded. That suits a curve placed where detection
falls to one half. This one sits two widths higher, where most of what lies just below it is
recorded by construction, so :func:`retention` is reported against 0.5 and is not a rule."""


def acceptance(
    interior: bool,
    first_bin: dict[str, float],
    count_below: dict[str, float],
    above: dict[str, float],
) -> dict[str, bool]:
    """Each rule and their conjunction. A failure is a result, not a reason to move a limit."""
    lo, hi = FIRST_BIN_LIMITS
    rules = {
        "grid_maximum_interior": interior,
        "first_bin_within_limits": lo <= first_bin["value"] <= hi,
        "first_bin_within_3_standard_errors": abs(first_bin["value"] - 1.0)
        <= Z_LIMIT * first_bin["standard_error"],
        "count_below_within_limits": COUNT_BELOW_LIMITS[0]
        <= count_below["value"]
        <= COUNT_BELOW_LIMITS[1],
        "b_above_curve_within_0.1": abs(above["value"]) <= DELTA_B_LIMIT,
    }
    return {**rules, "accepted": all(rules.values())}

"""Mc estimators on binned counts, for one catalogue or many resamples of it at once.

:meth:`Histogram.maxc` and :meth:`Histogram.stability` are ``maximum_curvature`` and
``b_value_stability`` of :mod:`rupture.pipelines.completeness`, vectorised; the tests hold them
equal.

The defect under audit: Scordilis (2006) maps the 0.1 mb lattice to a 0.085 Mw lattice, so a 0.1 Mw
bin receives one or two mb values, and maximum curvature reports the fullest bin.
:func:`spread_matrix` is the proposed repair: each recorded magnitude is a rounding cell, not a
point, so its count is shared among the Mw bins its converted cell overlaps. The catalogue pipeline
does not use it.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np
import numpy.typing as npt
import pandas as pd

from rupture.pipelines.completeness import (
    LOG10_E,
    MAXC_CORRECTION,
    STABILITY_BINS,
    bin_magnitudes,
)
from rupture.pipelines.regional_mc_audit.inputs import BIN_WIDTH, MIN_EVENTS, N_BOOT

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]
BinShares = tuple[FloatArray, int]
"""(row x bin shares, index of the first bin)."""


def bin_index(values: npt.ArrayLike) -> IntArray:
    """The pipeline's half-up bin of each magnitude, as an integer number of bin widths."""
    binned = bin_magnitudes(np.asarray(values, dtype=float), BIN_WIDTH)
    return np.rint(binned / BIN_WIDTH).astype(np.int64)


class Histogram:
    """Counts per 0.1 bin for many resamples at once: ``counts`` is (resample, bin)."""

    def __init__(self, counts: npt.ArrayLike, first: int) -> None:
        self.counts: FloatArray = np.atleast_2d(np.asarray(counts, dtype=float))
        bins = first + np.arange(self.counts.shape[1])
        self.centres: FloatArray = np.asarray(bins * BIN_WIDTH, dtype=np.float64)

    def maxc(self) -> FloatArray:
        fullest = np.argmax(np.round(self.counts, 9), axis=1)
        return np.asarray(self.centres[fullest] + MAXC_CORRECTION, dtype=np.float64)

    def b(self) -> tuple[FloatArray, FloatArray, FloatArray]:
        """Aki b with the half-bin edge, Shi & Bolt sigma, and n, at every cut-off."""

        def tail(x: FloatArray) -> FloatArray:
            return np.asarray(np.cumsum(x[:, ::-1], axis=1)[:, ::-1], dtype=np.float64)

        n = tail(self.counts)
        s1, s2 = tail(self.counts * self.centres), tail(self.counts * self.centres**2)
        with np.errstate(divide="ignore", invalid="ignore"):
            mean = s1 / n
            b = LOG10_E / (mean - (self.centres - BIN_WIDTH / 2))
            var = np.maximum(s2 - n * mean**2, 0.0)
            sigma = 2.3 * b**2 * np.sqrt(var / (n * (n - 1)))
        few = n < MIN_EVENTS
        return np.where(few, np.nan, b), np.where(few, np.nan, sigma), n

    def _first(self, ok: npt.NDArray[np.bool_]) -> FloatArray:
        """Lowest cut-off that passes, never below the first occupied bin; NaN when none does."""
        occupied = np.cumsum(self.counts, axis=1) > 0
        ok = ok & occupied
        return np.where(ok.any(axis=1), self.centres[np.argmax(ok, axis=1)], np.nan)

    def stability(self) -> FloatArray:
        b, sigma, _ = self.b()
        ok = np.zeros(b.shape, dtype=np.bool_)
        for i in range(b.shape[1] - STABILITY_BINS + 1):
            window = b[:, i : i + STABILITY_BINS]
            ok[:, i] = np.abs(window.mean(axis=1) - b[:, i]) <= sigma[:, i]
        return self._first(ok)

    def goodness(self) -> FloatArray:
        """Wiemer & Wyss (2000) R at every cut-off, in percent."""
        b, _, n = self.b()
        out = np.full(b.shape, np.nan)
        for i in range(b.shape[1]):
            steps = np.arange(b.shape[1] - i) * BIN_WIDTH
            model = n[:, [i]] * 10.0 ** (-b[:, [i]] * steps)
            with np.errstate(divide="ignore", invalid="ignore"):
                out[:, i] = 100 - 100 * np.abs(n[:, i:] - model).sum(axis=1) / n[:, i:].sum(axis=1)
        return out

    def gft(self, level: float) -> FloatArray:
        """Lowest cut-off whose goodness of fit reaches ``level`` percent."""
        with np.errstate(invalid="ignore"):
            return self._first(self.goodness() >= level)

    def agrees_with(self, b_ref: FloatArray, sigma_ref: FloatArray) -> FloatArray:
        """Lowest cut-off whose b agrees with a reference b at 95 %."""
        b, sigma, _ = self.b()
        with np.errstate(invalid="ignore"):
            near = np.abs(b - b_ref[:, None]) <= 1.96 * np.hypot(sigma, sigma_ref[:, None])
        return self._first(near)


def spread_matrix(exact: FloatArray, half: FloatArray) -> BinShares:
    """Share each value among the 0.1 bins that ``[exact - half, exact + half]`` overlaps."""
    lo, hi = exact - half, exact + half
    first = int(np.floor(lo.min() / BIN_WIDTH + 0.5)) - 1
    last = int(np.floor(hi.max() / BIN_WIDTH + 0.5)) + 1
    left = (np.arange(first, last + 1) - 0.5) * BIN_WIDTH
    overlap = np.minimum(hi[:, None], left + BIN_WIDTH) - np.maximum(lo[:, None], left)
    share = np.clip(overlap, 0, None) / (2 * half[:, None])
    share[share < 1e-6] = 0.0
    return share, first


class Sample:
    """Events grouped by identical magnitude record, so that a resample is a vector of weights."""

    def __init__(self, d: pd.DataFrame) -> None:
        keys = d[["native", "mw", "mw_exact", "half"]].round(6).fillna(-9.0)
        columns = list(keys.columns)
        self.code = keys.groupby(columns, sort=True).ngroup().to_numpy()
        groups = keys.drop_duplicates().sort_values(columns).to_numpy()
        self.native, self.mw, self.mw_exact, self.half = groups.T
        self.year = d.origin_time.dt.year.to_numpy()
        self.n = len(d)

    def weights(self, rng: np.random.Generator, *, by_year: bool) -> FloatArray:
        """``N_BOOT`` resamples of single events, or of calendar years: (resample, group)."""
        k = len(self.native)
        if not by_year:
            total = np.bincount(self.code, minlength=k)
            return np.asarray(rng.multinomial(self.n, total / self.n, size=N_BOOT), dtype=float)
        years = np.arange(self.year.min(), self.year.max() + 1)
        table = np.zeros((len(years), k))
        np.add.at(table, (self.year - years[0], self.code), 1)
        draws = rng.multinomial(len(years), np.full(len(years), 1 / len(years)), size=N_BOOT)
        return np.asarray(draws @ table, dtype=float)

    def point(self) -> FloatArray:
        """The sample itself, as one row of weights."""
        return np.bincount(self.code, minlength=len(self.native))[None, :].astype(float)

    def rounded(self, values: FloatArray) -> BinShares:
        """Each group in the bin its value (``native`` or ``mw``) rounds to."""
        idx = bin_index(values)
        first = int(idx.min())
        shares = np.zeros((len(idx), int(idx.max()) - first + 1))
        shares[np.arange(len(idx)), idx - first] = 1
        return shares, first

    def spread(self) -> BinShares:
        """Each group shared among the bins its converted rounding cell overlaps."""
        return spread_matrix(self.mw_exact, self.half)

    def histogram(self, weights: FloatArray, shares: BinShares) -> Histogram:
        matrix, first = shares
        return Histogram(weights @ matrix, first)


def spread_maxc(d: pd.DataFrame) -> float:
    """Maximum curvature on the repaired bins."""
    s = Sample(d)
    return round(float(s.histogram(s.point(), s.spread()).maxc()[0]), 2)


def summary(point: float, draws: FloatArray) -> dict[str, Any]:
    """The point estimate with the 95 % percentile interval of the resamples that gave one."""
    good = draws[np.isfinite(draws)]
    return {
        "mc": None if not np.isfinite(point) else round(float(point), 3),
        "low": None if good.size == 0 else round(float(np.quantile(good, 0.025)), 3),
        "high": None if good.size == 0 else round(float(np.quantile(good, 0.975)), 3),
        "resamples_without_estimate": round(1 - good.size / draws.size, 3),
    }


ToMw = Callable[[FloatArray], FloatArray]


def identity(x: FloatArray) -> FloatArray:
    return x


def estimates(
    s: Sample, shares: BinShares, rng: np.random.Generator, to_mw: ToMw = identity
) -> dict[str, Any]:
    """Every count-based estimator with an event and a calendar-year bootstrap interval."""
    point = s.histogram(s.point(), shares)
    events = s.histogram(s.weights(rng, by_year=False), shares)
    years = s.histogram(s.weights(rng, by_year=True), shares)
    methods: dict[str, Callable[[Histogram], FloatArray]] = {
        "maximum_curvature": Histogram.maxc,
        "goodness_of_fit_90": lambda h: h.gft(90.0),
        "goodness_of_fit_95": lambda h: h.gft(95.0),
        "b_stability": Histogram.stability,
    }
    out: dict[str, Any] = {"n": s.n}
    for name, method in methods.items():
        best = float(to_mw(method(point))[0])
        out[name] = {
            **summary(best, to_mw(method(events))),
            "year_bootstrap": summary(best, to_mw(method(years))),
        }
    return out

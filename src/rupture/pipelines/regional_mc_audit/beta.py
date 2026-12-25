"""beta exactly as the ``etas`` package computes it, for one sample or many resamples of years."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from rupture.pipelines.regional_mc_audit.counts import FloatArray, IntArray
from rupture.pipelines.regional_mc_audit.inputs import BIN_WIDTH, N_BOOT


def etas_binned(mw: pd.Series) -> FloatArray:
    """The package's rounding, which has no guard against 4.55 / 0.1 = 45.4999.

    Deliberately not ``bin_magnitudes``: the published beta is reproduced only with this one.
    """
    return np.asarray(np.floor(mw.to_numpy() / BIN_WIDTH + 0.5) * BIN_WIDTH, dtype=np.float64)


def tinti_beta(mw: pd.Series, mc: float) -> float:
    """Tinti & Mulargia (1987) beta of binned magnitudes whose lowest bin is centred on ``mc``."""
    return math.log1p(BIN_WIDTH / (float(etas_binned(mw).mean()) - mc)) / BIN_WIDTH


class YearSums:
    """Counts and binned-magnitude sums of ``lo <= mw < hi`` per calendar year."""

    def __init__(self, d: pd.DataFrame, years: IntArray, lo: float, hi: float = np.inf) -> None:
        part = d[(d.mw >= lo - 1e-9) & (d.mw < hi - 1e-9)]
        year = part.origin_time.dt.year.to_numpy()
        binned = etas_binned(part.mw)
        self.n: FloatArray = np.array([(year == y).sum() for y in years], dtype=float)
        self.total: FloatArray = np.array([binned[year == y].sum() for y in years])

    def beta(self, weights: FloatArray, mc: float) -> tuple[FloatArray, FloatArray]:
        """(events, Tinti beta) for each row of year weights; NaN with fewer than 10 events."""
        n = weights @ self.n
        with np.errstate(divide="ignore", invalid="ignore"):
            beta = np.log1p(BIN_WIDTH / (weights @ self.total / n - mc)) / BIN_WIDTH
        return n, np.where(n < 10, np.nan, beta)


def year_draws(rng: np.random.Generator, k: int) -> FloatArray:
    """``N_BOOT`` resamples of ``k`` calendar years, as weights."""
    return rng.multinomial(k, np.full(k, 1 / k), size=N_BOOT).astype(float)


def quantiles(values: FloatArray) -> list[float]:
    """The 95 % percentile interval, ignoring resamples with no estimate."""
    return [round(float(np.nanquantile(values, q)), 2) for q in (0.025, 0.975)]


def b_with_error(beta: float, n: int) -> dict[str, Any]:
    b = beta / math.log(10)
    return {"b": round(b, 3), "b_se": round(b / math.sqrt(n), 3)}

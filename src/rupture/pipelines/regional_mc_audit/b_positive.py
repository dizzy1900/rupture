"""b from positive magnitude differences, and the lowest cut-off whose ordinary b agrees with it."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from rupture.pipelines.regional_mc_audit.counts import FloatArray, Sample, ToMw, summary
from rupture.pipelines.regional_mc_audit.inputs import BIN_WIDTH, MIN_EVENTS, N_BOOT


def positive_differences(d: pd.DataFrame, dm_min: float) -> FloatArray:
    """Positive steps between successive events of one 1-degree cell, in native magnitude."""
    cell = (np.floor(d.longitude) * 1000 + np.floor(d.latitude)).to_numpy()
    order = np.lexsort((np.arange(len(d)), cell))
    value, where = d.native.to_numpy()[order], cell[order]
    steps = np.rint(np.diff(value)[np.diff(where) == 0] / BIN_WIDTH)
    return np.asarray(steps[steps >= round(dm_min / BIN_WIDTH)] * BIN_WIDTH, dtype=np.float64)


def b_positive(steps: FloatArray, dm_min: float) -> tuple[float, float]:
    """(b, sigma): van der Elst (2021) as restated in arXiv:2306.09574 eq. 20, binned form."""
    b = math.log1p(BIN_WIDTH / (float(steps.mean()) - dm_min)) / BIN_WIDTH / math.log(10)
    var = float(((steps - steps.mean()) ** 2).sum()) / (steps.size * (steps.size - 1))
    return b, math.log(10) * b * b * math.sqrt(var)


def b_positive_check(d: pd.DataFrame, rng: np.random.Generator, to_mw: ToMw) -> dict[str, Any]:
    """Lowest cut-off whose ordinary b agrees with b-positive at 95 %. The pairing is ours."""
    out: dict[str, Any] = {}
    s = Sample(d)
    shares = s.rounded(s.native)
    point = s.histogram(s.point(), shares)
    boot = s.histogram(s.weights(rng, by_year=False), shares)
    for dm_min in (0.1, 0.2):
        steps = positive_differences(d, dm_min)
        if steps.size < MIN_EVENTS:
            out[f"dm_min_{dm_min}"] = {"n_differences": int(steps.size), "b_native": None}
            continue
        b, sigma = b_positive(steps, dm_min)
        refs = [b_positive(rng.choice(steps, steps.size), dm_min) for _ in range(N_BOOT)]
        rb, rs = np.array(refs).T
        mc = point.agrees_with(np.array([b]), np.array([sigma]))
        out[f"dm_min_{dm_min}"] = {
            "n_differences": int(steps.size),
            "b_native": round(b, 3),
            "sigma": round(sigma, 3),
            **summary(float(to_mw(mc)[0]), to_mw(boot.agrees_with(rb, rs))),
        }
    return out

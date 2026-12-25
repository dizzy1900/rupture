"""SYNTHETIC catalogues: how far the converted-magnitude defect moves maximum curvature."""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy.special import ndtr

from rupture.pipelines.completeness import LOG10_E, maximum_curvature
from rupture.pipelines.regional_mc_audit.counts import FloatArray, Histogram, spread_matrix
from rupture.pipelines.regional_mc_audit.inputs import BIN_WIDTH
from rupture.pipelines.regional_mc_audit.records import MB_LINE, mb_to_mw

ROUTES = ("raw", "spread", "native_scale")
CATALOGUES_PER_POINT = 200
B_VALUE = 1.1
DETECTION_SIGMA = 0.2


def synthetic_mb(n: int, mc: float, rng: np.random.Generator) -> FloatArray:
    """``n`` Gutenberg-Richter mb thinned by a normal detection curve, 98 % detected at ``mc``."""
    kept: FloatArray = np.empty(0)
    while kept.size < n:
        x = 3.0 + rng.exponential(LOG10_E / B_VALUE, size=20 * n)
        detected = ndtr((x - mc + 2 * DETECTION_SIGMA) / DETECTION_SIGMA)
        kept = np.concatenate([kept, x[rng.random(x.size) < detected]])
    return kept[:n]


def check_unconverted_values_stay_put(rng: np.random.Generator) -> None:
    """The repair must not move maximum curvature of plain 0.1 magnitudes; raise if it does."""
    for _ in range(100):
        plain = np.round(3.0 + rng.exponential(0.4, size=300), 1)
        share, first = spread_matrix(plain, np.full(300, BIN_WIDTH / 2))
        repaired = float(Histogram(share.sum(axis=0), first).maxc()[0])
        if abs(repaired - maximum_curvature(plain)) > 1e-6:
            msg = f"spread_matrix moved unconverted magnitudes to {repaired}"
            raise RuntimeError(msg)


def one_catalogue(
    n: int, mc: float, coarse_share: float, rng: np.random.Generator
) -> dict[str, float]:
    """Each route's Mc, in Mw, for one catalogue with a share of its mb written to 0.1."""
    m = synthetic_mb(n, mc, rng)
    is_coarse = rng.random(n) < coarse_share
    mb = np.where(is_coarse, np.round(m, 1), np.round(m, 2))
    half = MB_LINE[0] * np.where(is_coarse, BIN_WIDTH / 2, 0.005)
    exact = mb_to_mw(mb)
    share, first = spread_matrix(exact, half)
    return {
        "raw": maximum_curvature(np.round(exact, 2)),
        "spread": float(Histogram(share.sum(axis=0), first).maxc()[0]),
        "native_scale": MB_LINE[0] * maximum_curvature(mb) + MB_LINE[1],
    }


def synthetic(rng: np.random.Generator) -> dict[str, Any]:
    """The error of each route as the true threshold moves across the lattice, as in ADR-0074."""
    check_unconverted_values_stay_put(rng)  # first in the random stream, so it stays first
    thresholds = np.round(np.arange(4.0, 4.75, 0.05), 2)
    rows = []
    for coarse_share in (1.0, 0.125):
        for n in (300, 1500):
            means: dict[str, list[float]] = {k: [] for k in ROUTES}
            scatter: dict[str, list[float]] = {k: [] for k in ROUTES}
            for mc in thresholds:
                truth = MB_LINE[0] * mc + MB_LINE[1]
                runs = [
                    one_catalogue(n, float(mc), coarse_share, rng)
                    for _ in range(CATALOGUES_PER_POINT)
                ]
                for k in ROUTES:
                    errors = [run[k] - truth for run in runs]
                    means[k].append(float(np.mean(errors)))
                    scatter[k].append(float(np.std(errors)))
            row: dict[str, Any] = {"share_written_to_0.1": coarse_share, "n_events": n}
            for k in ROUTES:
                row[k] = {
                    "mean_error_min": round(min(means[k]), 3),
                    "mean_error_max": round(max(means[k]), 3),
                    "swing": round(max(means[k]) - min(means[k]), 3),
                    "typical_scatter": round(float(np.mean(scatter[k])), 3),
                }
            rows.append(row)
    return {
        "label": "SYNTHETIC",
        "true_mc_mb": [float(thresholds[0]), float(thresholds[-1])],
        "catalogues_per_point": CATALOGUES_PER_POINT,
        "rows": rows,
    }

"""The Aki (1965) b-value with Utsu's half-bin correction and the Shi & Bolt (1982) uncertainty.

``b = log10(e) / (mean(m) - (Mc - dm/2))``. A formula with no opinion about Mc, so that models
and pipelines can share it; the Mc estimators are in :mod:`rupture.pipelines.completeness`.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

import numpy as np
from numpy.typing import NDArray

LOG10_E = math.log10(math.e)

MagArray = Sequence[float] | NDArray[np.floating[Any]]


class InsufficientDataError(ValueError):
    """Not enough magnitudes for a meaningful estimate."""


def b_value_aki(mags: MagArray, mc: float, delta_m: float = 0.1) -> tuple[float, float, int]:
    """Aki (1965) MLE b with the half-bin correction; Shi & Bolt (1982) uncertainty; n used."""
    arr = np.asarray(mags, dtype=float)
    sel = arr[arr >= mc - delta_m / 2 - 1e-9]
    n = int(sel.size)
    if n < 2:
        msg = f"need >= 2 magnitudes at or above {mc}, have {n}"
        raise InsufficientDataError(msg)
    mean = float(sel.mean())
    denom = mean - (mc - delta_m / 2)
    if denom <= 0:
        msg = "mean magnitude is not above the completeness cut-off"
        raise InsufficientDataError(msg)
    b = LOG10_E / denom
    sigma = 2.3 * b * b * math.sqrt(float(((sel - mean) ** 2).sum()) / (n * (n - 1)))
    return b, sigma, n

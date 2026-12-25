"""The time function of the injected slip: when it starts, and how it grows towards the origin.

Time is in days relative to the origin time, negative before it. A ramp releases a fraction 0 of
its moment at ``-duration_days`` and 1 at the origin, and stays at 1 afterwards because slip is
permanent.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]


class RampShape(StrEnum):
    LINEAR = "linear"
    EXPONENTIAL = "exponential"
    STEP_AT_ONSET = "step_at_onset"


@dataclass(frozen=True, slots=True)
class Ramp:
    """Moment release from ``duration_days`` before the origin up to the origin.

    ``e_folds`` applies to the exponential only: the number of e-foldings of the slip *rate*
    across the ramp. Three e-folds put two thirds of the moment in the last third of the ramp,
    which is why an accelerating precursor is much harder to see early than a linear one.
    """

    duration_days: float
    shape: RampShape = RampShape.EXPONENTIAL
    e_folds: float = 3.0

    def __post_init__(self) -> None:
        if not (self.duration_days > 0.0 and math.isfinite(self.duration_days)):
            msg = f"ramp duration must be positive and finite, got {self.duration_days}"
            raise ValueError(msg)
        if self.shape is RampShape.EXPONENTIAL and not 0.0 < self.e_folds <= 50.0:
            msg = f"e_folds must lie in (0, 50], got {self.e_folds}"
            raise ValueError(msg)

    def released(self, days: FloatArray | float) -> FloatArray:
        """Fraction of the moment released at instants ``days`` relative to the origin."""
        u = np.clip(1.0 + np.asarray(days, dtype=np.float64) / self.duration_days, 0.0, 1.0)
        if self.shape is RampShape.LINEAR:
            return np.asarray(u)
        if self.shape is RampShape.STEP_AT_ONSET:
            return np.where(u > 0.0, 1.0, 0.0)
        return np.asarray(np.expm1(self.e_folds * u) / math.expm1(self.e_folds))

    def mean_released(self, start_days: FloatArray, end_days: FloatArray) -> FloatArray:
        """Mean released fraction over each interval, which is what an averaged position sees.

        A 24-hour solution is one position estimated from a whole day. Sampling the ramp at an
        instant instead would misstate the last, most informative, day before the origin.
        """
        start = np.asarray(start_days, dtype=np.float64)
        end = np.asarray(end_days, dtype=np.float64)
        if np.any(end <= start):
            msg = "each interval must have positive length"
            raise ValueError(msg)
        return np.asarray((self._antiderivative(end) - self._antiderivative(start)) / (end - start))

    def _antiderivative(self, days: FloatArray) -> FloatArray:
        u = np.clip(1.0 + days / self.duration_days, 0.0, 1.0)
        after = np.maximum(days, 0.0)
        if self.shape is RampShape.LINEAR:
            inside = 0.5 * u**2
        elif self.shape is RampShape.STEP_AT_ONSET:
            inside = u
        else:
            k = self.e_folds
            inside = (np.expm1(k * u) / k - u) / math.expm1(k)
        return np.asarray(self.duration_days * inside + after)

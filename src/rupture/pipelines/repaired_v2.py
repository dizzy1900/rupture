"""Version 2 of the repaired recipe (ADR-0090): the era tests it may use."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from rupture.domain.magnitude_grid import IntArray
from rupture.pipelines.baseline_recipe import RULE, Split, Times, accepted, best_split

LARGE_ABOVE_MC = 1.5


@dataclass(frozen=True, slots=True)
class EraRule:
    """Version 1's era test with the candidate changes of ADR-0090. The defaults are version 1.

    ``lowest_bin`` repeats the test on the lowest bin alone when it accepts no more (L).
    ``first_year`` is how many years before the cutoff the latest candidate start lies (R).
    ``quiet_days`` leaves the days after a large event out of the test's counts (R2).
    """

    lowest_bin: bool = False
    first_year: int = 10
    quiet_days: float = 0.0

    def __call__(
        self, times: Times, bins: IntArray, cut: int, years_back: Callable[[int], float]
    ) -> tuple[float | None, tuple[Split, ...]]:
        counted = self._counted(times, bins, cut, years_back)
        bands = (RULE.low_bins, 1) if self.lowest_bin else (RULE.low_bins,)
        start: float | None = None
        splits: list[Split] = []
        while True:
            for low_bins in bands:
                split = best_split(
                    times,
                    bins,
                    cut,
                    years_back,
                    start,
                    low_bins=low_bins,
                    first_year=self.first_year,
                    counted=counted,
                )
                if split is not None and accepted(split):
                    break
            else:
                return start, tuple(splits)
            splits.append(split)
            start = split.start

    def _counted(
        self, times: Times, bins: IntArray, cut: int, years_back: Callable[[int], float]
    ) -> npt.NDArray[np.bool_] | None:
        if self.quiet_days <= 0:
            return None
        length = self.quiet_days * (years_back(0) - years_back(10)) / 3652.5
        counted = np.ones(times.size, dtype=bool)
        for when in times[bins >= cut + round(LARGE_ABOVE_MC / RULE.bin_width)]:
            counted &= ~((times > when) & (times <= when + length))
        return counted


LOWEST_BIN = EraRule(lowest_bin=True)
RECENT = EraRule(first_year=3)
RECENT_QUIET = EraRule(first_year=3, quiet_days=30.0)

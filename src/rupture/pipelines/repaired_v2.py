"""``era-aligned-v2``: version 1's rule, and a long-term map that keeps every recorded year.

Opt-in and beside version 1 (ADR-0090, proposed); nothing issues a forecast with it by default.

* :func:`decide_v2` takes every decision of version 1 (Mc, T0, cut, b, target floor) unchanged.
* :class:`EraAlignedV2ETAS` fits exactly as version 1 does, so the parameters are the same. What
  differs is the forecast: the background is placed by every event at or above Mc before the issue
  time, each weighted by its background probability under the fit, and not by targets alone.

:class:`EraRule` holds three other changes that were tried and **dropped**
(``synthetic-rules.json``). Two of them live on as alarms, which are written in the recipe and
change nothing.

The model is here and not beside version 1's adapter because that package was being changed on
another branch when this was written.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import cast

import numpy as np
import numpy.typing as npt

from rupture.adapters.forecasting.etas_mizrahi import IssuanceState
from rupture.adapters.forecasting.etas_repaired import AlignedRecipeETAS
from rupture.domain import Catalog, Region
from rupture.domain.baseline_recipe import BaselineRecipe, BaselineRecipeV2, DecidedInputs
from rupture.domain.magnitude_grid import IntArray, bin_index
from rupture.pipelines.baseline_recipe import (
    FULL_REPAIR,
    RULE,
    Split,
    Times,
    _instant,
    _microseconds,
    _years_before,
    accepted,
    best_split,
    decided_fields,
    rule_inputs,
)
from rupture.pipelines.repaired_compare import every_year_weights

MODEL_ID_V2 = "etas-mizrahi-era-aligned-v2"
MODEL_ID_V2_ARM = "etas-mizrahi-era-aligned-v2-raised-mc"

LARGE_ABOVE_MC = 1.5


@dataclass(frozen=True, slots=True)
class EraRule:
    """Version 1's era test with the candidate changes of ADR-0090. The defaults are version 1.

    ``lowest_bin`` repeats the test on the lowest bin alone when it accepts no more (L).
    ``first_year`` is how many years before the cutoff the latest candidate start lies (R).
    ``last_year`` is how far back the earliest one lies; only an alarm sets it.
    ``quiet_days`` leaves the days after a large event out of the test's counts (R2).
    """

    lowest_bin: bool = False
    first_year: int = 10
    last_year: int | None = None
    quiet_days: float = 0.0

    def __call__(
        self, times: Times, bins: IntArray, cut: int, years_back: Callable[[int], float]
    ) -> tuple[float | None, tuple[Split, ...]]:
        start: float | None = None
        splits: list[Split] = []
        while (split := self.further(times, bins, cut, years_back, start)) is not None:
            splits.append(split)
            start = split.start
        return start, tuple(splits)

    def further(
        self,
        times: Times,
        bins: IntArray,
        cut: int,
        years_back: Callable[[int], float],
        start: float | None,
    ) -> Split | None:
        """The next split this rule accepts in the era that begins at ``start``."""
        counted = self._counted(times, bins, cut, years_back)
        for low_bins in (RULE.low_bins, 1) if self.lowest_bin else (RULE.low_bins,):
            split = best_split(
                times,
                bins,
                cut,
                years_back,
                start,
                low_bins=low_bins,
                first_year=self.first_year,
                last_year=self.last_year,
                counted=counted,
            )
            if split is not None and accepted(split):
                return split
        return None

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
# the alarm looks only where version 1 cannot: an older start would not be a recent step
RECENT_ALARM = EraRule(first_year=3, last_year=RULE.reference_years - 1, quiet_days=30.0)


def alarms(
    times: Times,
    bins: IntArray,
    cut: int,
    years_back: Callable[[int], float],
    start: float | None,
) -> tuple[float | None, float | None]:
    """Later starts the two dropped tests would still accept: lowest bin, and recent step."""
    lowest, recent = (
        rule.further(times, bins, cut, years_back, start) for rule in (LOWEST_BIN, RECENT_ALARM)
    )
    return (None if lowest is None else lowest.start), (None if recent is None else recent.start)


def decide_v2(
    catalog: Catalog,
    region: Region,
    cutoff: datetime,
    *,
    mc_shift: float = 0.0,
    m_max: float | None = None,
) -> BaselineRecipeV2:
    """Version 1's decisions at ``cutoff`` under version 2's name, with the alarms."""
    fields = decided_fields(
        catalog,
        region,
        cutoff,
        switches=FULL_REPAIR,
        published_mc=None,
        mc_shift=mc_shift,
        m_max=m_max,
    )
    del fields["switches"]  # version 2 has none
    lowest, recent = alarms_at(catalog, region, cutoff, fields["mc"], fields["era_start"])
    return BaselineRecipeV2(**fields, lowest_bin_alarm=lowest, recent_step_alarm=recent)


def alarms_at(
    catalog: Catalog, region: Region, cutoff: datetime, mc: float, start: datetime | None
) -> tuple[datetime | None, datetime | None]:
    """:func:`alarms` for any fit of this family: its Mc and its first year of targets."""
    events = rule_inputs(catalog, region, cutoff)
    lowest, recent = alarms(
        np.asarray([_microseconds(e.origin_time) for e in events], dtype=np.float64),
        bin_index([e.mw for e in events if e.mw is not None]),
        int(bin_index(mc)),
        lambda k: _microseconds(_years_before(cutoff, k)),
        None if start is None else _microseconds(start),
    )
    return (
        None if lowest is None else _instant(lowest),
        None if recent is None else _instant(recent),
    )


class EraAlignedV2ETAS(AlignedRecipeETAS):
    """Version 1's fit; the background placed by every recorded year."""

    def __init__(
        self,
        recipe: BaselineRecipeV2 | BaselineRecipe,
        *,
        checkpoint: Path | None = None,
        max_iterations: int = 200,
        max_seconds: float = 21600.0,
    ) -> None:
        if not isinstance(recipe, BaselineRecipeV2):
            msg = f"version 2 needs a version 2 recipe, not {recipe.name!r}"
            raise TypeError(msg)
        super().__init__(
            # the parent reads the switches here and nowhere else, and version 2 has none
            BaselineRecipe(
                switches=FULL_REPAIR,
                **{name: getattr(recipe, name) for name in DecidedInputs.model_fields},
            ),
            checkpoint=checkpoint,
            array_steps=True,  # as every aligned fit of version 1
            max_iterations=max_iterations,
            max_seconds=max_seconds,
        )
        # from here on every stored recipe and hash is version 2's; the fields read are shared ones
        self.recipe = cast(BaselineRecipe, recipe)
        self.model_id = MODEL_ID_V2 if recipe.mc_shift == 0.0 else MODEL_ID_V2_ARM

    def issuance_state(self, history: Catalog, issue_time: datetime) -> IssuanceState:
        """Version 1's state, with every source and not only every target in the map."""
        state = super().issuance_state(history, issue_time)
        fit, _region, _lattice = self._require_fit()
        events = state.sources
        return replace(
            state,
            background_lats=events["latitude"].to_numpy(dtype=np.float64),
            background_lons=events["longitude"].to_numpy(dtype=np.float64),
            background_weights=every_year_weights(events, state.calc.theta, fit),
        )

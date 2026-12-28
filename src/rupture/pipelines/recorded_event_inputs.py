"""From guarded rows, a magnitude law and a completeness curve to what the scoring engine takes.

The engine (:mod:`rupture.scoring.recorded_event`) wants each row's level and raw curve, the level
as a function of time, a detection law and a region. All of them follow from one curve and one set
of rows, and they must follow from the *same* ones. This module is the only place that derives
them, so a fitted curve reaches the engine by one call::

    curve = read_curve(evidence)
    given = scoring_inputs(rows, region, law=law, curve=curve, window=(start, end))
    evaluate(model, given.catalogue, law, given.steps, given.geometry, [(start, end)],
             detection=given.detection)

It scores nothing. The only real rows it has been run on are the training rows that
:mod:`rupture.pipelines.recorded_event_timing` times, before 1998-01-01.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from rupture.domain import Region
from rupture.domain.recorded_events import (
    WORKFLOW_READ_END,
    BinnedMagnitudeLaw,
    CompletenessCurve,
    LevelSteps,
    event_levels,
    event_raw_curve,
    level_steps,
)
from rupture.pipelines.recorded_event_data import RecordedRows, requires_cut
from rupture.scoring.recorded_event.geometry import RegionGeometry
from rupture.scoring.recorded_event.model import Detection, probit_detection
from rupture.scoring.recorded_event.score import RecordedCatalogue


@dataclass(frozen=True, slots=True)
class ScoringInputs:
    """One catalogue as the engine reads it, under one curve."""

    catalogue: RecordedCatalogue
    steps: LevelSteps
    detection: Detection
    geometry: RegionGeometry


@requires_cut
def scoring_inputs(
    rows: RecordedRows,
    region: Region,
    *,
    law: BinnedMagnitudeLaw,
    curve: CompletenessCurve,
    window: tuple[float, float],
    in_sample: bool = False,
) -> ScoringInputs:
    """Engine inputs for a window of ``rows``, in days on the rows' own axis.

    A law or a curve fitted on rows at or after the window's start is refused, because a score
    under it would be read as out of sample. ``in_sample=True`` says that the caller is fitting on
    that window and not judging a model on it.
    """
    start, end = window
    if rows.origin is not None and not in_sample:
        for name, given in (("magnitude law", law), ("completeness curve", curve)):
            if given.fitted_before is not None and rows.day_of(given.fitted_before) > start:
                msg = f"the {name} was fitted on rows inside the window it would score"
                raise ValueError(msg)
    if not np.allclose(rows.magnitudes, law.m_ref + law.delta_m * rows.bin_index, atol=1e-6):
        msg = "the rows and the magnitude law are not on the same magnitude grid"
        raise ValueError(msg)
    days, magnitudes = rows.days, rows.magnitudes
    m_ref, delta_m, top = law.m_ref, law.delta_m, law.top_level
    return ScoringInputs(
        catalogue=RecordedCatalogue(
            days=days,
            lon=rows.longitudes,
            lat=rows.latitudes,
            bin_index=rows.bin_index,
            level=event_levels(
                days, magnitudes, curve=curve, m_ref=m_ref, delta_m=delta_m, max_level=top
            ),
            raw_curve=event_raw_curve(days, magnitudes, curve=curve, m_ref=m_ref),
            dataset=rows.dataset,
            origin=rows.origin,
            read_before=None if rows.origin is None else WORKFLOW_READ_END,
        ),
        steps=level_steps(
            days,
            magnitudes,
            curve=curve,
            m_ref=m_ref,
            delta_m=delta_m,
            window=(min(start, float(days[0])), end),
            max_level=top,
        ),
        detection=probit_detection(curve),
        geometry=RegionGeometry(region.polygon),
    )

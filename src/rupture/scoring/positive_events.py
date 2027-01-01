"""The score of a "positive" fit, on the recorded-event engine (ADR-0107).

::

    S = sum_i count_i * ln Lambda(t_i, x_i)  -  sum_gaps charged_g * integral_g Lambda

with the counts and charges of a :class:`~rupture.domain.positive_events.PositiveDesign`. The engine
of ADR-0088 and ADR-0091 is used as it stands: it is given a level of zero everywhere and one window
per gap, and what it returns per target and per window is weighted here. No completeness curve
enters, unless a model's *sources* need one. The magnitudes' term is left out: no parameter of the
rate moves it.

For :func:`~rupture.domain.positive_events.next_event` this is a recorded-event log score whose
level is the last recorded bin plus one. For the other design it is a sum of such scores.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from rupture.domain.positive_events import PositiveDesign
from rupture.domain.recorded_events import BinnedMagnitudeLaw, LevelSteps
from rupture.scoring.recorded_event.geometry import RegionGeometry
from rupture.scoring.recorded_event.gradient import model_at, score_with_slopes, slopes_in_x
from rupture.scoring.recorded_event.model import IntensityModel, SourceRule
from rupture.scoring.recorded_event.score import EngineOptions, RecordedCatalogue

FloatArray = npt.NDArray[np.float64]


@dataclass(frozen=True)
class PositiveScore:
    """The score, its derivative in the ten entries of ``x``, and the two sides of a count."""

    score: float
    slopes: FloatArray
    observed: int
    """The counts, summed."""
    expected: float
    """The charged rate, summed. At the true rate its mean is that of ``observed``."""


def flat(catalogue: RecordedCatalogue) -> RecordedCatalogue:
    """The rows with no level: every recorded one is a target."""
    return dataclasses.replace(catalogue, level=np.zeros(len(catalogue), dtype=np.int64))


def positive_score(  # noqa: PLR0917 - x, then what the score is taken of
    x: npt.ArrayLike,
    model: IntensityModel,
    catalogue: RecordedCatalogue,
    law: BinnedMagnitudeLaw,
    geometry: RegionGeometry,
    design: PositiveDesign,
    *,
    sources_by: LevelSteps | None = None,
    options: EngineOptions | None = None,
) -> PositiveScore:
    """``model``'s score at ``x``. ``design.count`` has one entry per **recorded** row.

    A model that chooses and weights its *sources* by a level needs that level, ``sources_by``, and
    the catalogue's rows must carry it. It moves neither the targets nor the charge; a row that
    counts and lies below it is refused. Without it the rows' levels are ignored."""
    if model.sources is SourceRule.IN_DOMAIN and sources_by is None:
        msg = f"{model.name} chooses its sources by a level, and none was given"
        raise ValueError(msg)
    recorded = np.flatnonzero(catalogue.recorded_rows())
    if design.count.shape != recorded.shape:
        msg = "the design needs one count per recorded row"
        raise ValueError(msg)
    count = np.zeros(len(catalogue), dtype=np.int64)
    count[recorded] = design.count
    lo, hi = float(design.edges[0]), float(design.edges[-1])
    rows, steps = catalogue, sources_by
    begin = min(0.0, lo, float(catalogue.days[0]) - 1.0 if len(catalogue) else lo)
    if steps is None:
        rows = flat(catalogue)
        steps = LevelSteps(edges=np.array([begin, hi]), level=np.zeros(1, dtype=np.int64))
    gaps = list(zip(design.edges[:-1].tolist(), design.edges[1:].tolist(), strict=True))
    at_x = model_at(model, x)
    table, slopes = score_with_slopes(
        at_x, rows, law, steps, geometry, gaps, options=options, in_sample=True
    )
    if int(count[table.target_row].sum()) != int(count.sum()):
        msg = "a row that counts lies below the level given for the sources"
        raise ValueError(msg)
    n = count[table.target_row].astype(np.float64)
    spent = design.charged * table.exposure_by_level.sum(axis=1)
    in_rate = (n[:, None] * slopes.log_rate).sum(axis=0)
    in_spent = (design.charged[:, None] * slopes.exposure_by_level.sum(axis=1)).sum(axis=0)
    expected = float(np.sum(spent))
    return PositiveScore(
        score=float(np.sum(n * table.log_rate)) - expected,
        slopes=slopes_in_x(in_rate - in_spent, at_x.parameters),
        observed=int(np.sum(count)),
        expected=expected,
    )


__all__ = ["PositiveScore", "flat", "positive_score"]

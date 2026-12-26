"""A fitted curve reaches the scoring engine. SYNTHETIC rows only: nothing here scores data."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime

import numpy as np
import pytest

from rupture.domain.completeness import stai_mc_current
from rupture.domain.recorded_events import BinnedMagnitudeLaw, CompletenessCurve
from rupture.pipelines import recorded_event_data as red
from rupture.pipelines.completeness_curve_run import read_curve
from rupture.pipelines.recorded_event_inputs import scoring_inputs
from rupture.scoring.recorded_event.model import (
    plain_etas,
    recorded_event_etas_i,
    soft_recorded_event_etas_i,
)
from rupture.scoring.recorded_event.score import evaluate
from rupture.scoring.recorded_event.synthetic import TRUE_PARAMETERS
from tests.unit.catalogs.conftest import REPO_ROOT

REGION = red.benchmark_region("ComCat_25")


@pytest.fixture(scope="module")
def curve() -> CompletenessCurve:
    return read_curve(REPO_ROOT / "docs" / "evidence" / "completeness_curve_comcat25.json")


@pytest.fixture(scope="module")
def law() -> BinnedMagnitudeLaw:
    return BinnedMagnitudeLaw.gutenberg_richter(beta=2.3, m_ref=2.5, delta_m=0.1, m_top=8.95)


@pytest.fixture(scope="module")
def simulated(rows: red.RecordedRows) -> red.RecordedRows:
    return replace(rows, dataset="SYNTHETIC-sequence", origin=None)


def test_the_fitted_curve_scores_synthetic_rows(
    simulated: red.RecordedRows, law: BinnedMagnitudeLaw, curve: CompletenessCurve
) -> None:
    """The window opens after the second row, so the first two are auxiliary."""
    start = float(simulated.days[1]) + 1e-6
    window = (start, float(simulated.days[-1]) + 1.0)
    given = scoring_inputs(simulated, REGION, law=law, curve=curve, window=window)
    raw = stai_mc_current(
        simulated.days, simulated.magnitudes, background_mc=2.5, coefficients=curve.coefficients
    )
    np.testing.assert_array_equal(
        given.catalogue.level, np.ceil((raw - 2.5) / 0.1 - 1e-6).astype(np.int64)
    )
    assert given.catalogue.level.max() > 10
    expected = np.flatnonzero((simulated.days >= start) & (simulated.magnitudes >= raw - 1e-6))
    assert 0 < expected.size < len(simulated) - 2
    totals = set()
    for make in (plain_etas, recorded_event_etas_i, soft_recorded_event_etas_i):
        table = evaluate(
            make(TRUE_PARAMETERS),
            given.catalogue,
            law,
            given.steps,
            given.geometry,
            [window],
            detection=given.detection,
        )
        np.testing.assert_array_equal(table.target_row, expected)
        assert np.isfinite(table.total())
        totals.add(table.total())
    assert len(totals) == 3, "the curve reaches the weights of E1 and E1s"


def test_a_curve_or_law_that_saw_the_window_is_refused(
    rows: red.RecordedRows, law: BinnedMagnitudeLaw, curve: CompletenessCurve
) -> None:
    """Rows named as a real dataset; no score is taken from them."""
    seen = datetime(1992, 7, 1, tzinfo=UTC)
    day = rows.day_of(datetime(1992, 6, 1, tzinfo=UTC))
    window = (day, day + 60.0)
    given = scoring_inputs(rows, REGION, law=law, curve=curve, window=window)
    assert given.catalogue.read_before == red.WORKFLOW_READ_END
    assert given.catalogue.origin == rows.origin
    late_curve = curve.model_copy(update={"fitted_before": seen})
    late_law = law.model_copy(update={"fitted_before": seen})
    with pytest.raises(ValueError, match="completeness curve was fitted"):
        scoring_inputs(rows, REGION, law=law, curve=late_curve, window=window)
    with pytest.raises(ValueError, match="magnitude law was fitted"):
        scoring_inputs(rows, REGION, law=late_law, curve=curve, window=window)
    scoring_inputs(rows, REGION, law=late_law, curve=late_curve, window=window, in_sample=True)


def test_rows_on_another_magnitude_grid_are_refused(
    simulated: red.RecordedRows, curve: CompletenessCurve
) -> None:
    other = BinnedMagnitudeLaw.gutenberg_richter(beta=2.3, m_ref=3.0, delta_m=0.1, m_top=8.95)
    with pytest.raises(ValueError, match="same magnitude grid"):
        scoring_inputs(simulated, REGION, law=other, curve=curve, window=(0.0, 1e4))

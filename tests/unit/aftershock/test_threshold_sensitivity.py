"""The post hoc Mc sensitivity published in docs/AFTERSHOCK.md section 8, and why it is needed."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest

from rupture.services.aftershock.forecaster import AftershockForecaster, RateModel
from rupture.services.aftershock.sequences import (
    SEQUENCES,
    load_parent_region,
    load_sequence_catalog,
)

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize(
    ("sequence", "published", "raised"),
    [("gorkha", (24.5, 7.7), (42.8, 10.5)), ("kahramanmaras", (25.9, 18.4), (48.0, 32.1))],
)
def test_day_one_counts_depend_on_a_threshold_estimated_after_issue(
    sequence: str, published: tuple[float, float], raised: tuple[float, float]
) -> None:
    spec = SEQUENCES[sequence]
    forecaster = AftershockForecaster(rate_model=RateModel.ETAS_RJ_GENERIC)
    zone = forecaster.zone(spec.mainshock, load_parent_region(spec, ROOT))
    catalog = load_sequence_catalog(spec, ROOT)
    assert zone.mc is not None
    assert zone.mc.window_end > spec.mainshock.origin_time
    for shift, expected in ((0.0, published), (0.3, raised)):
        mc = zone.mc.model_copy(update={"mc": round(zone.mc.mc + shift, 1)})
        region = zone.model_copy(update={"mc": mc})
        for offset, value in zip((timedelta(hours=1), timedelta(days=1)), expected, strict=True):
            issue = spec.mainshock.origin_time + offset
            posterior = forecaster.posterior_for(
                history=catalog.before(issue),
                region=region,
                mainshock=spec.mainshock,
                issue_time=issue,
            )
            start = offset / timedelta(days=1)
            count = posterior.expected_count(
                min_magnitude=zone.target_min_magnitude, t1_days=start, t2_days=start + 1
            )
            assert count == pytest.approx(value, abs=0.06)

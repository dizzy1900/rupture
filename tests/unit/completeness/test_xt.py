"""Mc(x, t): the maximum rule, the reach, the leakage refusal, and unknown staying unknown."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from rupture.domain import CompletenessCell, CompletenessField, Event, McMethod, Provenance
from rupture.domain.completeness import HELMSTETTER_2006, stai_mc_current
from rupture.domain.completeness_xt import (
    SEQUENCE_WINDOW_REACH,
    CompletenessLeakageError,
    CompletenessXT,
    StaiTrigger,
    compose_completeness,
)
from rupture.services.aftershock.window import aftershock_zone_radius_km
from tests.unit.conftest import make_event

START = datetime(2019, 1, 1, tzinfo=UTC)
END = datetime(2019, 7, 1, tzinfo=UTC)
SHOCK = datetime(2019, 7, 6, 3, 0, tzinfo=UTC)


def _cell(lon: float, mc: float | None = 2.0) -> CompletenessCell:
    known: dict[str, Any] = {} if mc is None else {"mc_low": mc - 0.1, "mc_high": mc + 0.2}
    return CompletenessCell(
        lon=lon, lat=35.5, mc=mc, n_events=80, method=McMethod.MAXIMUM_CURVATURE, **known
    )


def _field(**overrides: Any) -> CompletenessField:
    kwargs: dict[str, Any] = {
        "cell_size_deg": 0.5,
        "cells": (_cell(-118.0), _cell(-117.5), _cell(-117.0, None), _cell(-100.0)),
        "estimator": "maximum_curvature",
        "window_start": START,
        "window_end": END,
        "computed_at": END,
    }
    return CompletenessField(**(kwargs | overrides))


M7 = StaiTrigger(event_id="m7", origin_time=SHOCK, longitude=-117.6, latitude=35.77, magnitude=7.1)


def test_threshold_rises_then_relaxes_to_background() -> None:
    xt = CompletenessXT(field=_field(), triggers=(M7,))
    before = xt.at(-117.6, 35.7, SHOCK)
    assert before.mc == 2.0  # at its own instant a trigger has raised nothing yet
    assert before.trigger_id is None
    after = xt.at(-117.6, 35.7, SHOCK + timedelta(days=1))
    assert after.mc == pytest.approx(7.1 - 4.5)  # log10(1 day) = 0
    assert after.background_mc == 2.0
    assert after.trigger_id == "m7"
    assert after.mc_low == after.mc_high == after.mc
    earlier = xt.at(-117.6, 35.7, SHOCK + timedelta(hours=1))
    assert earlier.mc is not None
    assert after.mc is not None
    assert earlier.mc > after.mc
    expiry = float(HELMSTETTER_2006.influence_days(7.1, 2.0))
    late = xt.at(-117.6, 35.7, SHOCK + timedelta(days=expiry + 0.1))
    assert (late.mc, late.mc_low, late.mc_high, late.trigger_id) == (2.0, 1.9, 2.2, None)


def test_within_reach_it_is_the_threshold_etas_i_is_fitted_with() -> None:
    """Two evaluators of one curve: at a point here, for a whole catalogue in stai_mc_current."""
    days = [0.0, 0.01, 0.01, 0.4, 2.0, 2.1, 30.0]
    mags = [6.4, 4.0, 5.4, 4.5, 7.1, 5.5, 3.0]
    triggers = tuple(
        M7.model_copy(
            update={"event_id": str(k), "origin_time": SHOCK + timedelta(days=d), "magnitude": m}
        )
        for k, (d, m) in enumerate(zip(days, mags, strict=True))
    )
    xt = CompletenessXT(field=_field(), triggers=triggers)
    got = [xt.at(t.longitude, t.latitude, t.origin_time).mc for t in triggers]
    assert got == pytest.approx(stai_mc_current(days, mags, background_mc=2.0))
    assert got[1] == pytest.approx(6.4 - 4.5 + 0.75 * 2)  # 0.01 days after the 6.4


def test_out_of_reach_is_not_raised() -> None:
    xt = CompletenessXT(field=_field(), triggers=(M7,))
    assert xt.at(-99.9, 35.7, SHOCK + timedelta(hours=1)).mc == 2.0


def test_a_time_inside_the_window_is_refused() -> None:
    xt = CompletenessXT(field=_field())
    with pytest.raises(CompletenessLeakageError, match="read the future"):
        xt.at(-117.6, 35.7, END - timedelta(microseconds=1))
    assert xt.at(-117.6, 35.7, END).mc == 2.0  # half-open: END itself is not in the window
    with pytest.raises(ValueError, match="timezone-aware"):
        xt.at(-117.6, 35.7, datetime(2020, 1, 1))  # noqa: DTZ001


def test_unknown_background_stays_unknown_even_when_the_curve_has_a_value() -> None:
    xt = CompletenessXT(field=_field(), triggers=(M7,))
    got = xt.at(-116.9, 35.7, SHOCK + timedelta(days=1))
    assert got.mc is None
    assert got.stai_mc == pytest.approx(2.6)
    assert xt.at(10.0, 10.0, SHOCK).mc is None


def test_a_scalar_in_disguise_is_refused() -> None:
    with pytest.raises(ValueError, match="is_scalar_only"):
        CompletenessXT(field=_field(is_scalar_only=True))


def test_compose_counts_what_could_not_be_a_trigger(provenance: Provenance) -> None:
    def ev(eid: str, mw: float | None) -> Event:
        return make_event(provenance, eid=eid, when=SHOCK, mw=mw)

    xt = compose_completeness(
        _field(), [ev("a", 5.0), ev("b", 3.0), ev("c", None)], min_trigger_magnitude=4.0
    )
    assert [t.event_id for t in xt.triggers] == ["a"]
    assert xt.notes is not None
    assert "1 earthquakes without homogenised Mw" in xt.notes


@pytest.mark.parametrize("m", [3.0, 5.0, 6.4, 7.1, 7.8, 9.5])
def test_default_reach_is_the_aftershock_service_window(m: float) -> None:
    assert SEQUENCE_WINDOW_REACH.radius_km(m) == pytest.approx(aftershock_zone_radius_km(m))

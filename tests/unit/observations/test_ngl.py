"""NGL tenv3 parser on the committed P595 prefix (Ridgecrest-area station)."""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError
from tests.unit.observations.conftest import FIXTURES, fixture_file

from rupture.adapters.observations.ngl import (
    FINAL_ORBIT_LAG,
    RAPID_ORBIT_LAG,
    NglGnssSource,
    lag_for_product,
    parse_steps,
    parse_tenv3,
    parse_tenv3_coordinates,
    stamp_available_time,
)
from rupture.domain import Provenance
from rupture.domain.observation import GnssPosition, GnssProduct, ObservableKind


def test_p595_fixture_parses_station_finite_coordinates_and_provenance() -> None:
    fx = fixture_file("ngl_gnss", "P595.tenv3.head")
    positions = parse_tenv3(fx.content, provenance=fx.provenance, product=GnssProduct.FINAL)
    assert len(positions) == 21
    assert all(p.station_id == "P595" for p in positions)
    assert all(
        math.isfinite(p.east_m) and math.isfinite(p.north_m) and math.isfinite(p.up_m)
        for p in positions
    )
    assert all(p.provenance.sha256 == fx.provenance.sha256 for p in positions)
    assert all(p.product is GnssProduct.FINAL for p in positions)
    first = positions[0]
    assert first.valid_time == datetime(2005, 10, 22, tzinfo=UTC)
    assert first.east_m == -256 + -0.595907
    assert first.available_time == first.valid_time + FINAL_ORBIT_LAG


def test_final_and_rapid_lags_are_named_constants_not_inline_arithmetic() -> None:
    instant = datetime(2019, 7, 4, tzinfo=UTC)
    assert lag_for_product(GnssProduct.FINAL) is FINAL_ORBIT_LAG
    assert lag_for_product(GnssProduct.RAPID) is RAPID_ORBIT_LAG
    assert stamp_available_time(
        instant, GnssProduct.FINAL, publish_stamp=None
    ) == instant + timedelta(days=14)
    assert stamp_available_time(
        instant, GnssProduct.RAPID, publish_stamp=None
    ) == instant + timedelta(days=1)
    published = datetime(2019, 7, 5, 12, tzinfo=UTC)
    assert stamp_available_time(instant, GnssProduct.FINAL, publish_stamp=published) == published


def test_available_time_has_no_default() -> None:
    provenance = Provenance(
        source="ngl-gnss",
        retrieved_at=datetime(2026, 9, 13, tzinfo=UTC),
        adapter_version="test",
    )
    with pytest.raises(ValidationError):
        GnssPosition(  # type: ignore[call-arg]
            station_id="P595",
            valid_time=datetime(2005, 10, 22, tzinfo=UTC),
            east_m=0.0,
            north_m=0.0,
            up_m=0.0,
            sigma_e=0.001,
            sigma_n=0.001,
            sigma_u=0.001,
            product=GnssProduct.FINAL,
            provenance=provenance,
        )


def test_offline_source_loads_the_fixture_without_fetching() -> None:
    source = NglGnssSource("P595", offline_fixtures=FIXTURES)
    assert source.kind is ObservableKind.GNSS_POSITION
    series = source.series()
    assert series[0].station_id == "P595"
    assert len(series) == 21


def test_coordinates_come_from_the_first_row_and_longitude_is_wrapped() -> None:
    content = fixture_file("ngl_gnss", "P595.tenv3.head").content.decode("ascii")
    header, first = (line.split() for line in content.splitlines()[:2])
    latitude, longitude = parse_tenv3_coordinates(content)
    assert latitude == float(first[header.index("_latitude(deg)")])
    assert -180.0 <= longitude < 180.0
    assert (longitude - float(first[header.index("_longitude(deg)")])) % 360.0 == pytest.approx(0.0)
    with pytest.raises(ValueError, match="no data row"):
        parse_tenv3_coordinates(content.splitlines()[0])
    with pytest.raises(ValueError, match=r"missing columns \['_latitude\(deg\)'\]"):
        parse_tenv3_coordinates(content.replace("_latitude(deg)", "_other"))


def test_steps_table_keeps_equipment_and_earthquake_rows() -> None:
    text = (  # rows of https://geodesy.unr.edu/NGLStationPages/steps.txt, read 2026-12-24
        "P117  12AUG08  1  Antenna_Type_Changed\n"
        "PELL  15SEP16  2   512.861   486.697  7.0 us20003k7w\n"
        "ZLC1  03MAY16  1  Antenna_Type_Changed\n"
    )
    assert parse_steps(text, ("P117", "PELL", "P595")) == {
        "P117": [datetime(2012, 8, 8, tzinfo=UTC)],
        "PELL": [datetime(2015, 9, 16, tzinfo=UTC)],
        "P595": [],
    }
    with pytest.raises(ValueError, match="steps row has 2 columns"):
        parse_steps("P117  12AUG08\n", ("P117",))

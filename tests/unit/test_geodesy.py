"""One great-circle distance, longitude first in the domain and latitude first in the aftershock API."""

from __future__ import annotations

import math

import pytest

from rupture.domain.geodesy import EARTH_RADIUS_KM, great_circle_km
from rupture.pipelines.build_catalog import haversine_km
from rupture.services.aftershock.window import epicentral_distance_km


def test_known_arcs() -> None:
    quarter = math.pi / 2 * EARTH_RADIUS_KM
    got = great_circle_km(10.0, 0.0, [10.0, 100.0, 10.0, -170.0], [0.0, 0.0, 90.0, 0.0])
    assert got == pytest.approx([0.0, quarter, quarter, 2 * quarter])
    # a degree of longitude shrinks with latitude, so swapped arguments cannot pass
    assert great_circle_km(0.0, 60.0, [1.0], [60.0])[0] == pytest.approx(quarter / 180, rel=1e-4)


def test_the_aftershock_order_and_the_catalogue_builder_agree() -> None:
    lons, lats = [-116.0, 84.7], [33.0, 28.2]
    got = great_circle_km(-117.6, 35.7, lons, lats)
    assert (epicentral_distance_km(35.7, -117.6, lats, lons) == got).all()
    # to 1e-5 only: the builder rounds the Earth radius to 6371.0 km
    builder = [haversine_km(35.7, -117.6, la, lo) for la, lo in zip(lats, lons, strict=True)]
    assert got == pytest.approx(builder, rel=1e-5)

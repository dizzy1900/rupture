from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from rupture.domain import Provenance
from rupture.domain.observation import GnssPosition, GnssProduct
from rupture.geodesy.ramp import Ramp, RampShape
from rupture.geodesy.series import inject, network_from_positions
from rupture.geodesy.synthetic import synthetic_network

T0 = datetime(2020, 1, 1, tzinfo=UTC)


@pytest.mark.parametrize("shape", list(RampShape))
def test_ramp_is_zero_before_onset_one_at_the_origin_and_its_mean_is_the_integral(
    shape: RampShape,
) -> None:
    ramp = Ramp(10.0, shape)
    assert ramp.released(-10.0) == 0.0
    assert ramp.released(-25.0) == 0.0
    assert ramp.released(0.0) == pytest.approx(1.0)
    assert ramp.released(4.0) == pytest.approx(1.0)
    starts = np.array([-12.0, -10.5, -4.0, -1.0, -0.5, 3.0])
    ends = starts + 1.0
    fine = (np.arange(20000) + 0.5) / 20000
    numeric = [float(np.mean(ramp.released(s + fine))) for s in starts]
    np.testing.assert_allclose(ramp.mean_released(starts, ends), numeric, atol=5e-5)


def test_exponential_docstring_claim() -> None:
    ramp = Ramp(9.0, RampShape.EXPONENTIAL, e_folds=3.0)
    assert 1.0 - float(ramp.released(-3.0)) == pytest.approx(2.0 / 3.0, abs=0.01)


def test_injection_adds_exactly_the_signal_and_records_itself() -> None:
    lat, lon = np.array([40.0, 40.2]), np.array([-111.0, -111.0])
    base = synthetic_network(latitude_deg=lat, longitude_deg=lon, n_epochs=60, seed=1)
    unit = np.array([[1e-21, 0.0, 2e-21], [0.0, -1e-21, 0.0]])
    out = inject(base, unit, Ramp(5.0, RampShape.LINEAR), moment_n_m=1e18, origin_index=40)
    added = out.positions_m - base.positions_m
    np.testing.assert_allclose(added[:35], 0.0, atol=1e-15)
    np.testing.assert_allclose(added[40:], np.broadcast_to(1e18 * unit, (20, 2, 3)), atol=1e-12)
    assert added[39, 0, 0] == pytest.approx(0.9e-3)  # the daily mean, not the value at midnight
    assert base.injections == ()
    assert len(out.injections) == 1


def _position(day: int, east: float, sigma: float = 0.001) -> GnssPosition:
    at = T0 + timedelta(days=day)
    provenance = Provenance(
        source="unit-test-arithmetic",
        source_url="none",
        retrieved_at=T0,
        sha256="0" * 64,
        licence="none",
        adapter_version="0",
    )
    return GnssPosition(
        station_id="AAAA",
        valid_time=at,
        available_time=at + timedelta(days=14),
        east_m=east,
        north_m=0.0,
        up_m=0.0,
        sigma_e=sigma,
        sigma_n=sigma,
        sigma_u=sigma,
        product=GnssProduct.FINAL,
        provenance=provenance,
    )


def test_gridding_leaves_gaps_drops_on_formal_sigma_and_marks_breaks() -> None:
    rows = [_position(0, 1.0), _position(1, 2.0, sigma=0.5), _position(4, 99.0)]
    net = network_from_positions(
        {"AAAA": rows},
        {"AAAA": (40.0, -111.0)},
        breaks={"AAAA": [T0 + timedelta(days=3)]},
        max_horizontal_sigma_m=0.01,
    )
    east = net.positions_m[:, 0, 0]
    assert net.n_epochs == 5
    assert (east[0], east[4]) == (1.0, 99.0)  # a wild position is kept; only sigma may drop it
    assert all(math.isnan(v) for v in east[1:4])
    assert net.breaks[:, 0].tolist() == [False, False, False, True, False]
    assert net.synthetic is False


def test_gridding_refuses_duplicates_and_off_grid_epochs() -> None:
    where = {"AAAA": (40.0, -111.0)}
    with pytest.raises(ValueError, match="two positions"):
        network_from_positions({"AAAA": [_position(0, 1.0), _position(0, 1.0)]}, where)
    with pytest.raises(ValueError, match="off the"):
        network_from_positions(
            {"AAAA": [_position(0, 1.0), _position(3, 1.0)]}, where, step=timedelta(days=2)
        )

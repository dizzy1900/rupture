"""The harness on real NGL positions: five Wasatch Front stations, 2010-2011.

This proves the path from a real file to a detectability number and records what real noise does to
it. Two years are far too short for a result, and the fault is hypothetical.
"""

from __future__ import annotations

import io
import json
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pytest

from rupture.adapters.fixtures import FixtureFile, load_fixture_dir
from rupture.adapters.observations.ngl import parse_tenv3, parse_tenv3_coordinates
from rupture.adapters.observations.ngl_kenv import KenvSeries, parse_kenv_day, parse_kenv_year
from rupture.geodesy.detectability import Span, measure_detectability
from rupture.geodesy.detector import DetectorConfig
from rupture.geodesy.okada import RectangularFault, local_east_north_km
from rupture.geodesy.ramp import Ramp
from rupture.geodesy.series import NetworkSeries, network_from_positions
from rupture.pipelines.detectability_demo import LABEL, network_from_kenv
from rupture.pipelines.detectability_tables import LARGE_SLIP_M, LARGE_SLIP_MARK, cell, tables

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "geodesy" / "ngl_wasatch"


def _files(suffix: str) -> list[FixtureFile]:
    files = load_fixture_dir(FIXTURES, adapter_version="0.1.0")
    return [f for f in files if f.path.name.endswith(suffix)]


@pytest.fixture(scope="module")
def network() -> NetworkSeries:
    positions, coordinates = {}, {}
    for f in _files(".tenv3"):
        site = f.path.name.split(".")[0]
        positions[site] = parse_tenv3(f.content, provenance=f.provenance)
        coordinates[site] = parse_tenv3_coordinates(f.content)
    return network_from_positions(positions, coordinates, max_horizontal_sigma_m=0.005)


def test_real_series_are_gridded_without_filling_gaps(network: NetworkSeries) -> None:
    assert network.station_ids == ("COON", "P088", "P116", "P117", "RBUT")
    assert network.n_epochs == 730
    assert network.synthetic is False
    p117 = np.isfinite(network.positions_m[:, 3, 0])
    assert p117.sum() <= 703  # 703 data lines in the file; the rest must stay missing
    assert np.all(np.abs(network.latitude_deg - 40.6) < 0.3)
    assert np.all(np.abs(network.longitude_deg + 111.9) < 0.4)


def test_harness_runs_end_to_end_on_real_noise(network: NetworkSeries) -> None:
    fault = RectangularFault(0.0, 0.0, 10.0, 180.0, 50.0, -90.0, 30.0, 15.0)
    e, n = local_east_north_km(network.latitude_deg, network.longitude_deg, origin=(40.6, -111.95))
    ramp = Ramp(7.0)
    result = measure_detectability(
        network,
        DetectorConfig(template=ramp, window_epochs=20),
        injected_ramp=ramp,
        injected_unit_displacement=fault.unit_displacement(e, n),
        calibration=Span(0, 365),
        evaluation=Span(365, 730),
        declared_fpr=0.1,
        n_resamples=200,
    )
    assert result.synthetic_noise is False
    assert result.response_median == pytest.approx(1.0, abs=1e-9)
    assert 0.0 <= result.realised_fpr <= 1.0
    magnitude = result.minimum_detectable_magnitude
    assert magnitude is not None
    # Sanity of scale only: millimetre noise and stations within 40 km of a 10 km deep patch.
    assert 4.5 < magnitude < 7.0


def _two_real_days() -> KenvSeries:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for f in reversed(_files(".kenv.gz")):  # NGL's archives are not in date order
            archive.writestr(f.path.name, f.content)
    return parse_kenv_year(buffer.getvalue())


def test_kenv_days_and_year_archive_parse_from_real_bytes() -> None:
    year = _two_real_days()
    assert year.station_id == "P117"
    assert year.times()[0].isoformat() == "2018-01-01T00:00:00+00:00"
    assert np.all(np.diff(year.gps_seconds) % 300 == 0)
    assert np.all(np.diff(year.gps_seconds) > 0)
    np.testing.assert_allclose(year.enu_m[0], [-0.183990, -0.079226, 0.019997])
    np.testing.assert_allclose(year.sigma_m[0], [0.010849, 0.013084, 0.041376])
    assert year.times()[-1] - year.times()[0] < timedelta(days=2)


def test_kenv_refuses_what_it_does_not_recognise() -> None:
    with pytest.raises(ValueError, match="missing columns"):
        parse_kenv_day("site sec-J2000\nP117 1\n")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("readme.txt", "x")
    with pytest.raises(ValueError, match="unexpected member"):
        parse_kenv_year(buffer.getvalue())


def test_five_minute_grid_places_real_epochs_drops_on_sigma_and_breaks_whole_days() -> None:
    kenv = _two_real_days()
    start, day = datetime(2018, 1, 1, tzinfo=UTC), timedelta(days=1)

    def grid(end: datetime) -> NetworkSeries:
        return network_from_kenv(
            {"P117": kenv},
            {"P117": (40.4, -111.7)},
            {"P117": [start - 9 * day, start + day]},
            start=start,
            end=end,
            max_horizontal_sigma_m=0.012,
        )

    net = grid(start + 3 * day)
    assert (net.start, net.step, net.synthetic) == (start, timedelta(minutes=5), False)
    assert net.positions_m.shape == (3 * 288, 1, 3)
    kept = kenv.sigma_m[:, :2].max(axis=1) <= 0.012
    assert 0 < np.count_nonzero(kept) < kept.size == 576  # the cut must bite for this to test it
    want = np.full((3 * 288, 3), np.nan)
    want[:576][kept] = kenv.enu_m[kept]  # both days are complete, so row i is epoch i
    np.testing.assert_array_equal(net.positions_m[:, 0], want)
    # The step listed for 2 January marks all of that day; the one in 2017 marks nothing.
    assert np.flatnonzero(net.breaks[:, 0]).tolist() == list(range(288, 576))
    with pytest.raises(ValueError, match="off the five-minute grid"):
        grid(start + day)


@pytest.mark.parametrize("arm", ["daily", "five-minute"])
def test_committed_evidence_says_what_it_is(arm: str) -> None:
    root = Path(__file__).resolve().parents[3]
    path = root / "reports" / "detectability" / f"demo-wasatch-{arm}.json"
    report = json.loads(path.read_text(encoding="utf-8"))
    assert report["label"] == LABEL
    assert report["label"].startswith("DEMONSTRATION")
    assert report["synthetic_noise"] is False
    assert report["licence"].startswith("CC-BY-4.0")
    assert all(len(s["sha256"]) == 64 and s["retrieved_at"] for s in report["sources"])
    for row in report["rows"]:
        low, high = row["mdm_interval_mw"]
        assert low <= row["mdm_mw"] <= high
        assert (row["signal_removed_by_filter"] is None) == ("common mode" not in row["network"])


@pytest.mark.parametrize("arm", ["daily", "five-minute"])
def test_the_document_prints_every_threshold_with_its_realised_rate_and_slip(arm: str) -> None:
    """ADR-0076: no threshold without the false-positive rate it was measured at."""
    root = Path(__file__).resolve().parents[3]
    path = root / "reports" / "detectability" / f"demo-wasatch-{arm}.json"
    report = json.loads(path.read_text(encoding="utf-8"))
    document = (root / "docs" / "DETECTABILITY.md").read_text(encoding="utf-8")
    rendered = tables(report)
    for table in rendered:
        assert table in document
    # Every configuration of the evidence is in one of those tables.
    assert sum(table.count("<br>") for table in rendered) == len(report["rows"])
    for row in report["rows"]:
        text = cell(row)
        assert f"{100 * row['realised_fpr']:.1f} %" in text
        assert (LARGE_SLIP_MARK in text) == (row["mdm_slip_m"] > LARGE_SLIP_M)

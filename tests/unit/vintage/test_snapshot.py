"""The draft snapshot job: what it asks for, what it stores, and that a gap stays visible.

Payloads are committed real responses; no provider is contacted.
"""

from __future__ import annotations

import gzip
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from rupture.adapters._http import FetchError, RawPayload
from rupture.adapters.catalogs import comcat, gcmt, isc
from rupture.adapters.sources.regions import load_region
from rupture.domain import Region
from rupture.pipelines.snapshot import OVERLAP, take_snapshot

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "data" / "fixtures"
DAY = datetime(2026, 12, 24, 2, tzinfo=UTC)
REAL = {
    comcat.BASE_URL: FIXTURES / "comcat" / "nepal-2026-landslide-us7000tbwb.geojson",
    isc.BASE_URL: FIXTURES / "isc" / "gorkha-2015-7d-m4.txt",
    gcmt.BASE_URL: FIXTURES / "gcmt" / "apr15.ndk",
}


@pytest.fixture
def region() -> Region:
    return load_region(ROOT / "data" / "regions", "nepal-himalaya")


def _serve(url: str) -> RawPayload:
    path = next(p for base, p in REAL.items() if url.startswith(base))
    return RawPayload(url=url, content=path.read_bytes(), retrieved_at=DAY, status_code=200)


def _comcat_down(url: str) -> RawPayload:
    if url.startswith(comcat.BASE_URL):
        raise FetchError("HTTP 503")
    return _serve(url)


def _updated_after(manifest: dict[str, list[dict[str, str]]]) -> datetime:
    url = next(e["url"] for e in manifest["entries"] if e["source_id"] == comcat.SOURCE_ID)
    text = parse_qs(urlparse(url).query)["updatedafter"][0]
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


def test_objects_are_the_providers_bytes_and_are_stored_once(
    tmp_path: Path, region: Region
) -> None:
    first = take_snapshot(region, tmp_path, DAY, fetch=_serve)
    second = take_snapshot(region, tmp_path, DAY + timedelta(days=1), fetch=_serve)
    assert first["complete"]
    assert [e["new_object"] for e in first["entries"]] == [True, True, True]
    assert [e["new_object"] for e in second["entries"]] == [False, False, False]
    assert second["parent_snapshot_time"] == first["snapshot_time"]
    stored = {gzip.decompress(p.read_bytes()) for p in tmp_path.glob("objects/*/*.gz")}
    assert stored == {p.read_bytes() for p in REAL.values()}


def test_a_failed_provider_is_recorded_and_the_next_query_reaches_back_over_it(
    tmp_path: Path, region: Region
) -> None:
    take_snapshot(region, tmp_path, DAY, fetch=_serve)
    failed = take_snapshot(region, tmp_path, DAY + timedelta(days=1), fetch=_comcat_down)
    assert not failed["complete"]
    assert [e["ok"] for e in failed["entries"]] == [False, True, True]
    recovered = take_snapshot(region, tmp_path, DAY + timedelta(days=2), fetch=_serve)
    assert _updated_after(recovered) == DAY - OVERLAP


def test_a_comcat_answer_cut_off_at_its_row_limit_is_a_failure(
    tmp_path: Path, region: Region, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ComCat does not say when it stops at its limit, so a full page is not a whole answer."""
    take_snapshot(region, tmp_path, DAY, fetch=_serve)
    listed = len(json.loads(REAL[comcat.BASE_URL].read_bytes())["features"])
    with monkeypatch.context() as lowered:
        lowered.setattr(comcat, "PAGE_LIMIT", listed)
        cut_short = take_snapshot(region, tmp_path, DAY + timedelta(days=1), fetch=_serve)
    assert not cut_short["complete"]
    assert [e["ok"] for e in cut_short["entries"]] == [False, True, True]
    assert "cut short" in cut_short["entries"][0]["error"]
    following = take_snapshot(region, tmp_path, DAY + timedelta(days=2), fetch=_serve)
    assert _updated_after(following) == DAY - OVERLAP


def test_a_snapshot_cannot_be_back_dated(tmp_path: Path, region: Region) -> None:
    take_snapshot(region, tmp_path, DAY, fetch=_serve)
    with pytest.raises(ValueError, match="already holds"):
        take_snapshot(region, tmp_path, DAY - timedelta(days=1), fetch=_serve)

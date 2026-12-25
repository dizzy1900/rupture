"""Opt-in network check: the download command's path works, on one event located by USGS itself."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from tests.fixtures.completeness import download as dl
from tests.fixtures.completeness.loader import load_cut

pytestmark = pytest.mark.integration


def test_one_event_downloads_and_loads(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(dl, "RAW_DIR", tmp_path)
    cut = replace(
        dl.CUTS["california-2017"],
        file="gorkha-mainshock.geojson.gz",
        source_url=(
            "https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson"
            "&starttime=2015-04-25T06:00:00&endtime=2015-04-25T06:20:00&minmagnitude=7.5"
        ),
    )
    dl.download(cut)
    cat = load_cut(cut)
    assert [e.source_event_id for e in cat.events] == ["us20002926"]
    assert cat.id.startswith("download-")

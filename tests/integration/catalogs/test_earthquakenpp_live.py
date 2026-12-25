"""Opt-in: the pinned benchmark files are still served, byte for byte.

Downloads about 27 MB from raw.githubusercontent.com. No test-period event is built.
"""

from __future__ import annotations

import shutil
from datetime import UTC, datetime
from pathlib import Path

import pytest

from rupture.adapters.catalogs import earthquakenpp as enpp
from rupture.adapters.fixtures import load_fixture_dir

pytestmark = pytest.mark.integration
REPO_ROOT = Path(__file__).resolve().parents[3]


def test_committed_white_slice_is_verbatim_from_the_pinned_file(tmp_path: Path) -> None:
    source = enpp.EarthquakeNppSource("WHITE_06", cache_dir=tmp_path)
    catalog = source.load_development()
    assert catalog.events[0].provenance.sha256 == source.spec.sha256
    live = next(tmp_path.glob("*.bin")).read_bytes()
    directory = REPO_ROOT / "data" / "fixtures" / "earthquakenpp_white"
    (committed,) = load_fixture_dir(directory, adapter_version=enpp.ADAPTER_VERSION)
    header, body = committed.content.split(b"\n", 1)
    assert live.startswith(header + b"\n")
    assert body in live


def test_comcat_downloads_and_its_recorded_landers_slice_is_reproduced(tmp_path: Path) -> None:
    """The slice is not committed (ADR-0075 item 7); its digest and count are."""
    directory = tmp_path / enpp.LOCAL_DIR
    directory.mkdir(parents=True)
    shutil.copy(REPO_ROOT / enpp.LOCAL_DIR / "manifest.json", directory)
    spec = enpp.DATASETS["ComCat_25"]
    enpp.download(spec, tmp_path, say=print)
    source = enpp.EarthquakeNppSource("ComCat_25", local_root=directory)
    landers = datetime(1992, 6, 28, 11, tzinfo=UTC)
    events = [e for e in source.load_development().events if e.origin_time >= landers]
    assert events[0].magnitude.value == 7.3
    assert events[0].origin_time.replace(microsecond=0) == datetime(
        1992, 6, 28, 11, 57, 34, tzinfo=UTC
    )
    assert events[0].mw is None
    ((name, info),) = enpp.recorded_slices(tmp_path, spec).items()
    rows = (directory / name).read_text().splitlines()[1:]
    assert len(rows) == info["n_events"] == 300
    assert [r.split(",")[0] for r in rows] == [e.source_event_id for e in events[:300]]


def test_scedc_25_development_count_equals_the_published_training_count(tmp_path: Path) -> None:
    source = enpp.EarthquakeNppSource("SCEDC_25", cache_dir=tmp_path)
    assert len(source.load_development()) == source.spec.published_train_events == 43_221

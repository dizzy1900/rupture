"""Opt-in: the pinned benchmark files are still served, byte for byte.

Downloads about 27 MB from raw.githubusercontent.com. No test-period event is built.
"""

from __future__ import annotations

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


def test_comcat_downloads_and_parses(tmp_path: Path) -> None:
    """No ComCat_25 row is committed (ADR-0075 item 7), so only this test reads the real file."""
    enpp.download(enpp.DATASETS["ComCat_25"], tmp_path, say=print)
    source = enpp.EarthquakeNppSource("ComCat_25", local_root=tmp_path / enpp.LOCAL_DIR)
    landers = datetime(1992, 6, 28, 11, tzinfo=UTC)
    first = next(e for e in source.load_development().events if e.origin_time >= landers)
    assert first.magnitude.value == 7.3
    assert first.origin_time.replace(microsecond=0) == datetime(1992, 6, 28, 11, 57, 34, tzinfo=UTC)
    assert first.mw is None


def test_scedc_25_development_count_equals_the_published_training_count(tmp_path: Path) -> None:
    source = enpp.EarthquakeNppSource("SCEDC_25", cache_dir=tmp_path)
    assert len(source.load_development()) == source.spec.published_train_events == 43_221

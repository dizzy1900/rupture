"""Opt-in: the pinned benchmark files are still served, byte for byte.

Downloads about 27 MB from raw.githubusercontent.com. No test-period event is built.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from rupture.adapters.catalogs import earthquakenpp as enpp
from rupture.adapters.fixtures import load_fixture_dir

pytestmark = pytest.mark.integration
FIXTURES = Path(__file__).resolve().parents[3] / "data" / "fixtures"


@pytest.mark.parametrize("name", ["WHITE_06", "ComCat_25"])
def test_committed_slice_is_verbatim_from_the_pinned_file(name: str, tmp_path: Path) -> None:
    source = enpp.EarthquakeNppSource(name, cache_dir=tmp_path)
    catalog = source.load_development()
    assert catalog.events[0].provenance.sha256 == source.spec.sha256
    live = next(tmp_path.glob("*.bin")).read_bytes()
    directory = FIXTURES / f"earthquakenpp_{source.spec.file_key.lower()}"
    (committed,) = load_fixture_dir(directory, adapter_version=enpp.ADAPTER_VERSION)
    header, body = committed.content.split(b"\n", 1)
    assert live.startswith(header + b"\n")
    assert body in live


def test_scedc_25_development_count_equals_the_published_training_count(tmp_path: Path) -> None:
    source = enpp.EarthquakeNppSource("SCEDC_25", cache_dir=tmp_path)
    assert len(source.load_development()) == source.spec.published_train_events == 43_221

"""The slices that are downloaded, not committed: where they go, what they are called, refusals.

The offline checks run on the committed ComCat California slice of 2018-2019, whose real ``ml`` and
``md`` records are the closest committed match to the ones that had to go. Only the last test reads
a downloaded slice, and it skips with the command to run when there is none.
"""

from __future__ import annotations

import gzip
import json
import shutil
import subprocess
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest

from rupture.adapters._http import FetchError, RawPayload
from rupture.domain import sha256_hex
from tests.fixtures.completeness import download as dl
from tests.fixtures.completeness.loader import load_cut
from tests.fixtures.forecasting.loader import GEOJSON, PROVENANCE

REAL = GEOJSON.read_bytes()
REPO_ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def cut(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dl.Cut:
    """The committed 2018-2019 slice, recorded the way the downloaded ones are."""
    monkeypatch.setattr(dl, "RAW_DIR", tmp_path)
    meta = json.loads(PROVENANCE.read_text(encoding="utf-8"))
    assert sha256_hex(REAL) == meta["sha256"]
    return replace(
        dl.CUTS["california-2017"],
        file="comcat-california-2018-2019-m3.geojson.gz",
        source_url=meta["source_url"],
        retrieved_at=meta["retrieved_at"],
        sha256=sha256_hex(gzip.compress(REAL, mtime=0)),
        sha256_uncompressed=meta["sha256"],
        sha256_features=dl.features_digest(REAL),
        event_count=meta["event_count"],
    )


def _serve(monkeypatch: pytest.MonkeyPatch, content: bytes, status: int = 200) -> None:
    now = datetime(2026, 12, 24, tzinfo=UTC)
    monkeypatch.setattr(dl, "fetch_bytes", lambda url: RawPayload(url, content, now, status))


def _served_later(keep: int | None = None) -> bytes:
    """The real response with another time stamp and, given ``keep``, only its first records."""
    doc = json.loads(REAL)
    doc["metadata"]["generated"] += 1000
    doc["features"] = doc["features"][:keep]
    return json.dumps(doc).encode()


def test_a_real_slice_loads_and_is_cut_where_it_says(cut: dl.Cut) -> None:
    cut.path.write_bytes(gzip.compress(REAL, mtime=0))
    cat = load_cut(cut)
    assert cat.id == "fixture-comcat-california-2018-2019-m3"
    assert len(cat) == cut.event_count == 1433
    known = [e for e in cat.events if e.mw is not None]
    assert min(e.mw for e in known if e.mw is not None) >= 3.0
    assert len(known) > 0.95 * len(cat)
    assert {"ml", "md"} <= {e.magnitude.raw_type for e in known}  # taken as Mw, ADR-0019
    assert "not separately covered" in cat.events[0].provenance.licence


@pytest.mark.parametrize(
    ("keep", "verdict"),
    [(None, "every record equals the original's"), (1400, "revised, added or removed")],
)
def test_a_new_download_is_never_called_the_original(
    cut: dl.Cut,
    keep: int | None,
    verdict: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    served = _served_later(keep)
    _serve(monkeypatch, served)
    dl.download(cut)
    said = capsys.readouterr().out
    before, after = said.split("NOT the original cut")
    for announced in (cut.source_url, "MB to download", "no redistribution grant"):
        assert announced in before
    assert verdict in after
    for number in (cut.sha256_uncompressed, sha256_hex(served), "original 1433"):
        assert number in after
    assert f"this copy {keep or 1433}" in after

    cat = load_cut(cut)
    assert cat.id.startswith("download-comcat-california-2018-2019-m3-")
    assert cat.notes is not None
    assert "NOT the original cut" in cat.notes
    assert len(cat) == (keep or 1433)


def test_an_original_copy_is_not_overwritten(cut: dl.Cut, monkeypatch: pytest.MonkeyPatch) -> None:
    cut.path.write_bytes(gzip.compress(REAL, mtime=0))
    monkeypatch.setattr(dl, "fetch_bytes", lambda url: pytest.fail("fetched"))
    dl.download(cut)
    assert gzip.decompress(cut.path.read_bytes()) == REAL


@pytest.mark.parametrize(
    ("content", "status", "why"),
    [(b"", 204, "HTTP 204"), (b"", 404, "HTTP 404"), (_served_later(0), 200, "no events")],
)
def test_a_failed_download_is_loud_and_writes_nothing(
    cut: dl.Cut, content: bytes, status: int, why: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _serve(monkeypatch, content, status)
    with pytest.raises(FetchError, match=why):
        dl.download(cut)
    assert list(dl.RAW_DIR.iterdir()) == []


def test_a_missing_or_altered_file_names_the_command(
    cut: dl.Cut, monkeypatch: pytest.MonkeyPatch
) -> None:
    command = r"python -m tests\.fixtures\.completeness\.download california-2017"
    with pytest.raises(FileNotFoundError, match=command):
        load_cut(cut)
    _serve(monkeypatch, _served_later())
    dl.download(cut)
    cut.path.write_bytes(gzip.compress(_served_later(10), mtime=0))
    with pytest.raises(ValueError, match=command):
        load_cut(cut)


def test_the_slices_cannot_be_committed_by_accident() -> None:
    assert list(dl.FIXTURE_DIR.glob("*.geojson*")) == []
    assert dl.RAW_DIR == REPO_ROOT / "data" / "raw" / "completeness"
    if shutil.which("git") is None or not (REPO_ROOT / ".git").exists():
        pytest.skip("no git checkout here, so the ignore rules cannot be asked")
    for cut in dl.CUTS.values():
        for path in (cut.path, cut.retrieval_path, dl.FIXTURE_DIR / cut.file):
            asked = subprocess.run(
                ["git", "-C", str(REPO_ROOT), "check-ignore", "-q", "--no-index", str(path)],
                check=False,
            )
            assert asked.returncode == 0, f"git does not ignore {path}"


@pytest.mark.parametrize("name", list(dl.CUTS))
def test_the_downloaded_slice_is_cut_where_it_says(name: str) -> None:
    cut = dl.CUTS[name]
    if not cut.path.exists():
        pytest.skip(f"{cut.file} is not in the repository; to run this check: {cut.command}")
    cat = load_cut(cut)
    if cat.id.startswith("fixture-"):  # the original cut; a new download may count differently
        assert len(cat) == cut.event_count == sum(cut.events_by_net.values())
    known = [e.mw for e in cat.events if e.mw is not None]
    assert min(known) >= cut.query["minmagnitude"]
    assert len(known) > 0.95 * len(cat)

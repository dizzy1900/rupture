"""The EarthquakeNPP adapter on a verbatim slice of one of the benchmark's own files.

``data/fixtures/earthquakenpp_white`` (CC BY 4.0 upstream) holds training-period rows cut from the
pinned file. No redistribution grant was found for the other datasets, so no bytes of theirs are
committed; ``rupture catalog fetch-earthquakenpp`` downloads them, and
``tests/integration/catalogs/test_earthquakenpp_live.py`` checks them.
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import replace
from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path

import pytest
from typer.testing import CliRunner

from rupture.adapters._http import FetchError, RawPayload
from rupture.adapters.catalogs import earthquakenpp as enpp
from rupture.adapters.fixtures import load_fixture_dir
from rupture.cli import app
from rupture.domain import EventType, MagnitudeType, Provenance, sha256_hex
from rupture.ports.catalog_source import CatalogSource
from tests.unit.catalogs.conftest import FIXTURES, REPO_ROOT

WHITE = enpp.DATASETS["WHITE_06"]
COMCAT = enpp.DATASETS["ComCat_25"]


def _slice(directory: str) -> tuple[bytes, Provenance]:
    (only,) = load_fixture_dir(FIXTURES / directory, adapter_version="test")
    return only.content, only.provenance


def test_white_slice_maps_to_a_catalog_with_provenance_and_no_invented_fields() -> None:
    source = enpp.EarthquakeNppSource("WHITE_06", offline_fixtures=FIXTURES)
    catalog = source.load_development()
    assert isinstance(source, CatalogSource)
    assert len(catalog) == 400
    first = catalog.events[0]
    assert first.id == f"earthquakenpp:WHITE:{first.source_event_id}"
    assert first.magnitude.type is MagnitudeType.OTHER
    assert first.magnitude.raw_type is None
    assert first.mw is None
    assert first.mw_conversion is None
    assert first.depth_km is None
    assert first.available_time is None
    assert first.event_type is EventType.EARTHQUAKE
    content, _ = _slice("earthquakenpp_white")
    assert first.provenance.sha256 == sha256_hex(content)
    assert first.provenance.licence is not None
    assert first.provenance.licence.startswith("CC-BY-4.0")
    assert first.provenance.source_url == WHITE.url
    assert "fixture slice" in (catalog.notes or "")


def test_mw_filters_see_nothing_until_a_magnitude_policy_is_applied() -> None:
    catalog = enpp.EarthquakeNppSource("WHITE_06", offline_fixtures=FIXTURES).load_development()
    assert min(e.magnitude.value for e in catalog.events) >= WHITE.mc
    assert len(catalog.at_least(WHITE.mc)) == 0
    largest = max(catalog.events, key=lambda e: e.magnitude.value)
    assert largest.magnitude.value == 3.54
    assert largest.origin_time == datetime(2010, 7, 8, 2, 34, 35, 644000, tzinfo=UTC)


def test_published_periods_are_contiguous_and_ordered() -> None:
    for spec in enpp.DATASETS.values():
        windows = [spec.window(split) for split in enpp.Split]
        assert all(start < end for start, end in windows)
        assert all(a[1] == b[0] for a, b in pairwise(windows))
    assert WHITE.window(enpp.Split.TESTING) == (
        datetime(2017, 1, 1, tzinfo=UTC),
        datetime(2021, 1, 1, tzinfo=UTC),
    )
    assert COMCAT.window(enpp.Split.VALIDATION)[0] == datetime(1998, 1, 1, tzinfo=UTC)


def test_cut_is_half_open_and_the_later_rows_are_never_built() -> None:
    content, provenance = _slice("earthquakenpp_white")
    everything = enpp.parse_earthquakenpp_csv(content, spec=WHITE, provenance=provenance)
    cut = everything[100].origin_time
    earlier = enpp.parse_earthquakenpp_csv(content, spec=WHITE, provenance=provenance, before=cut)
    assert len(earlier) == 100
    assert max(e.origin_time for e in earlier) < cut


def test_load_split_partitions_the_slice() -> None:
    source = enpp.EarthquakeNppSource("WHITE_06", offline_fixtures=FIXTURES)
    assert len(source.load_split(enpp.Split.TRAINING)) == 400
    assert len(source.load_split(enpp.Split.AUXILIARY)) == 0
    assert len(source.load_split(enpp.Split.VALIDATION)) == 0


def test_columns_are_read_by_name_not_position() -> None:
    content, provenance = _slice("earthquakenpp_white")
    lines = content.decode().splitlines()
    order = [0, 3, 2, 1, 4, 5, 6]  # id, latitude, longitude, time: the synthetic files' order
    reordered = "\n".join(",".join(line.split(",")[i] for i in order) for line in lines)
    a = enpp.parse_earthquakenpp_csv(content, spec=WHITE, provenance=provenance)
    b = enpp.parse_earthquakenpp_csv(reordered, spec=WHITE, provenance=provenance)
    assert [e.model_dump() for e in a] == [e.model_dump() for e in b]


def test_a_file_without_a_magnitude_column_is_refused() -> None:
    content, provenance = _slice("earthquakenpp_white")
    stripped = "\n".join(",".join(line.split(",")[:4]) for line in content.decode().splitlines())
    with pytest.raises(ValueError, match="not an EarthquakeNPP catalogue"):
        enpp.parse_earthquakenpp_csv(stripped, spec=WHITE, provenance=provenance)


def test_magnitude_cut_follows_the_benchmark_binning() -> None:
    spec = enpp.DATASETS["SCEDC_25"]
    assert enpp.passes_cut(2.45, spec)
    assert not enpp.passes_cut(2.44, spec)
    assert enpp.passes_cut(0.6, WHITE)


def test_bytes_that_are_not_the_pinned_file_are_refused(tmp_path: Path) -> None:
    content, _ = _slice("earthquakenpp_white")
    path = tmp_path / WHITE.path
    path.parent.mkdir(parents=True)
    path.write_bytes(content)
    with pytest.raises(enpp.EarthquakeNppError, match="refusing to read it as the benchmark"):
        enpp.EarthquakeNppSource("WHITE_06", local_root=tmp_path).load_development()


def test_a_missing_local_file_and_a_failed_fetch_are_loud(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(enpp.EarthquakeNppError, match="does not exist"):
        enpp.EarthquakeNppSource("WHITE_06", local_root=tmp_path).load_development()

    def refuse(url: str, **_: object) -> None:
        msg = f"GET {url} -> HTTP 404"
        raise FetchError(msg)

    monkeypatch.setattr(enpp, "fetch_bytes", refuse)
    with pytest.raises(enpp.EarthquakeNppError, match="fetch failed"):
        enpp.EarthquakeNppSource("WHITE_06").load_development()


def test_datasets_without_a_redistribution_grant_have_no_fixture_and_cannot_get_one(
    tmp_path: Path,
) -> None:
    content, _ = _slice("earthquakenpp_white")
    for name, spec in enpp.DATASETS.items():
        if spec.redistributable:
            continue
        with pytest.raises(enpp.EarthquakeNppError, match="may not be committed"):
            enpp.write_fixture(
                spec,
                content,
                tmp_path,
                start=spec.training_start,
                n_rows=1,
                retrieved_at=spec.training_start,
                notes="",
            )
        with pytest.raises(enpp.EarthquakeNppError, match="no fixture"):
            enpp.EarthquakeNppSource(name, offline_fixtures=FIXTURES).load_development()
    assert list(tmp_path.iterdir()) == []
    committed = sorted(p.name for p in FIXTURES.glob("earthquakenpp_*"))
    assert committed == ["earthquakenpp_white"]
    assert [n for n, s in enpp.DATASETS.items() if s.redistributable] == ["WHITE_06"]


def test_the_comcat_licence_carries_the_contributed_network_caveat() -> None:
    manifest = json.loads((REPO_ROOT / enpp.LOCAL_DIR / "manifest.json").read_text())
    assert manifest["licence"] == COMCAT.licence
    assert not COMCAT.licence.startswith("public-domain")
    assert "contributing networks" in COMCAT.licence
    assert "SCSN" in COMCAT.licence


def test_a_missing_file_names_the_command_that_downloads_it(tmp_path: Path) -> None:
    command = "rupture catalog fetch-earthquakenpp ComCat_25"
    for source in (
        enpp.EarthquakeNppSource("ComCat_25", offline_fixtures=FIXTURES),
        enpp.EarthquakeNppSource("ComCat_25", local_root=tmp_path),
    ):
        with pytest.raises(enpp.EarthquakeNppError, match=command):
            source.load_development()


def test_a_cache_directory_that_git_does_not_ignore_is_refused(tmp_path: Path) -> None:
    for tracked in (FIXTURES / "earthquakenpp_comcat", REPO_ROOT / "docs" / "evidence", REPO_ROOT):
        with pytest.raises(enpp.EarthquakeNppError, match="git does not report it as ignored"):
            enpp.EarthquakeNppSource("ComCat_25", cache_dir=tracked)
    for allowed in (REPO_ROOT / enpp.LOCAL_DIR / "cache", tmp_path):
        enpp.EarthquakeNppSource("ComCat_25", cache_dir=allowed)


def test_downloaded_files_are_git_ignored() -> None:
    names = [spec.path for spec in enpp.DATASETS.values()]
    names += list(enpp.recorded_slices(REPO_ROOT, COMCAT))
    assert len(names) == len(enpp.DATASETS) + 1
    for name in names:
        path = str(enpp.LOCAL_DIR / name)
        done = subprocess.run(["git", "check-ignore", "-q", path], cwd=REPO_ROOT, check=False)
        assert done.returncode == 0, path


def _downloadable(tmp_path: Path, slice_sha256: str) -> enpp.EarthquakeNppDataset:
    """A spec whose pinned file is the committed White slice, with one recorded cut of it."""
    content, _ = _slice("earthquakenpp_white")
    spec = replace(WHITE, sha256=sha256_hex(content), size_bytes=len(content), n_rows=400)
    directory = tmp_path / enpp.LOCAL_DIR
    directory.mkdir(parents=True)
    info = {
        "source_url": spec.url,
        "sha256": slice_sha256,
        "n_events": 5,
        "query": {"first_data_row": 11, "n_rows": 5},
    }
    (directory / "manifest.json").write_text(json.dumps({"files": {"cut.csv": info}}))
    return spec


def test_download_states_its_terms_first_then_verifies_and_recuts_the_recorded_slice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    content, _ = _slice("earthquakenpp_white")
    lines = content.splitlines(keepends=True)
    cut = lines[0] + b"".join(lines[11:16])
    spec = _downloadable(tmp_path, sha256_hex(cut))
    said: list[str] = []
    fetched: list[str] = []

    def serve(url: str, **_: object) -> RawPayload:
        printed = "\n".join(said)
        assert spec.url in printed
        assert "about 0.0 MB, 400 rows" in printed
        assert spec.licence in printed
        fetched.append(url)
        return RawPayload(url, content, datetime(2026, 12, 24, tzinfo=UTC), 200)

    monkeypatch.setattr(enpp, "fetch_bytes", serve)
    path = enpp.download(spec, tmp_path, say=said.append)
    assert path == tmp_path / enpp.LOCAL_DIR / spec.path
    assert path.read_bytes() == content
    assert (tmp_path / enpp.LOCAL_DIR / "cut.csv").read_bytes() == cut
    enpp.download(spec, tmp_path, say=said.append)
    assert fetched == [spec.url]


def test_nothing_is_downloaded_where_git_does_not_ignore_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    content, _ = _slice("earthquakenpp_white")
    cut = b"".join(content.splitlines(keepends=True)[i] for i in (0, *range(11, 16)))
    spec = _downloadable(tmp_path, sha256_hex(cut))
    fetched: list[str] = []

    def serve(url: str, **_: object) -> RawPayload:
        fetched.append(url)
        return RawPayload(url, content, datetime(2026, 12, 24, tzinfo=UTC), 200)

    monkeypatch.setattr(enpp, "fetch_bytes", serve)
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    # Ignoring the file but not the slice cut from it is not enough.
    for rules in ("", "/data/raw/earthquakenpp/Datasets/\n"):
        (tmp_path / ".gitignore").write_text(rules)
        with pytest.raises(enpp.EarthquakeNppError, match="git does not report it as ignored"):
            enpp.download(spec, tmp_path, say=lambda _: None)
    assert fetched == []
    assert not (tmp_path / enpp.LOCAL_DIR / spec.path).exists()
    (tmp_path / ".gitignore").write_text("/data/raw/**\n!/data/raw/**/\n")
    enpp.download(spec, tmp_path, say=lambda _: None)
    assert fetched == [spec.url]


def test_the_download_command_has_no_destination_option() -> None:
    result = CliRunner().invoke(
        app, ["catalog", "fetch-earthquakenpp", "ComCat_25", "--root", "data/fixtures"]
    )
    assert result.exit_code == 2


def test_a_download_that_differs_is_reported_with_both_digests_and_counts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    content, _ = _slice("earthquakenpp_white")
    spec = _downloadable(tmp_path, "0" * 64)
    short = b"".join(content.splitlines(keepends=True)[:-1])

    def serve(payload: bytes) -> None:
        raw = RawPayload(spec.url, payload, datetime(2026, 12, 24, tzinfo=UTC), 200)
        monkeypatch.setattr(enpp, "fetch_bytes", lambda _url, **_: raw)

    serve(short)
    with pytest.raises(enpp.EarthquakeNppError) as whole:
        enpp.download(spec, tmp_path, say=lambda _: None)
    for part in (sha256_hex(short), "(399 rows)", spec.sha256, "(400 rows"):
        assert part in str(whole.value)
    assert not (tmp_path / enpp.LOCAL_DIR / spec.path).exists()

    serve(content)
    with pytest.raises(enpp.EarthquakeNppError, match="not the original") as cut:
        enpp.download(spec, tmp_path, say=lambda _: None)
    assert "0" * 64 in str(cut.value)
    assert str(cut.value).count("5 rows") == 2
    assert not (tmp_path / enpp.LOCAL_DIR / "cut.csv").exists()


def test_fixture_writer_refuses_bytes_that_are_not_pinned(tmp_path: Path) -> None:
    content, _ = _slice("earthquakenpp_white")
    with pytest.raises(enpp.EarthquakeNppError, match="refusing to read it"):
        enpp.write_fixture(
            WHITE,
            content,
            tmp_path,
            start=WHITE.training_start,
            n_rows=1,
            retrieved_at=WHITE.training_start,
            notes="",
        )


def test_synthetic_datasets_are_named_and_labelled() -> None:
    synthetic = [s for s in enpp.DATASETS.values() if s.synthetic]
    assert len(synthetic) == 2
    assert all(s.name.startswith("synthetic_") and not s.redistributable for s in synthetic)


def test_unknown_dataset_name_is_refused() -> None:
    with pytest.raises(ValueError, match="unknown EarthquakeNPP dataset"):
        enpp.EarthquakeNppSource("ComCat")

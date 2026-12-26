"""The EarthquakeNPP adapter on a verbatim slice of one of the benchmark's own files.

``data/fixtures/earthquakenpp_white`` (CC BY 4.0 upstream) holds training-period rows cut from the
pinned file. No redistribution grant was found for the other datasets, so no bytes of theirs are
committed; ``rupture catalog fetch-earthquakenpp`` downloads them, and
``tests/integration/catalogs/test_earthquakenpp_live.py`` checks them.
"""

from __future__ import annotations

import subprocess
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path

import pytest
from typer.testing import CliRunner

from rupture.adapters._files import TrackedDestinationError, require_untracked
from rupture.adapters._http import FetchError, RawPayload
from rupture.adapters.catalogs import earthquakenpp as enpp
from rupture.adapters.fixtures import load_fixture_dir
from rupture.cli import app
from rupture.domain import EventType, MagnitudeType, Provenance, Region, sha256_hex
from rupture.ports.catalog_source import CatalogSource
from tests.unit.catalogs.conftest import FIXTURES, REPO_ROOT

WHITE = enpp.DATASETS["WHITE_06"]
COMCAT = enpp.DATASETS["ComCat_25"]


def _slice(directory: str) -> tuple[bytes, Provenance]:
    (only,) = load_fixture_dir(FIXTURES / directory, adapter_version="test")
    return only.content, only.provenance


def _serve(monkeypatch: pytest.MonkeyPatch, content: bytes) -> list[str]:
    """Answer every fetch with ``content``; the returned list collects the URLs asked for."""
    fetched: list[str] = []

    def serve(url: str, **_: object) -> RawPayload:
        fetched.append(url)
        return RawPayload(url, content, datetime(2026, 12, 24, tzinfo=UTC), 200)

    monkeypatch.setattr(enpp, "fetch_bytes", serve)
    return fetched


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


def test_development_stops_at_the_test_period_and_the_testing_split_starts_there(
    tmp_path: Path,
) -> None:
    # The committed rows all lie in the training period, so the boundary is moved inside them.
    content, _ = _slice("earthquakenpp_white")
    source = enpp.EarthquakeNppSource("WHITE_06", offline_fixtures=FIXTURES)
    rows = source.load_development().events
    cut = rows[100].origin_time
    moved = replace(WHITE, validation_start=rows[50].origin_time, testing_start=cut)

    source.spec = moved
    assert source.load_development().events == rows[:100]
    assert source.load_split(enpp.Split.VALIDATION).events == rows[50:100]
    assert source.load_split(enpp.Split.TESTING).events == rows[100:]

    # The later rows are not even read: here their magnitudes are unreadable.
    lines = content.decode().splitlines()
    column = lines[0].split(",").index("magnitude")
    for i in range(101, len(lines)):
        fields = lines[i].split(",")
        fields[column] = "unread"
        lines[i] = ",".join(fields)
    unreadable = "\n".join(lines).encode()
    path = tmp_path / WHITE.path
    path.parent.mkdir(parents=True)
    path.write_bytes(unreadable)
    local = enpp.EarthquakeNppSource("WHITE_06", local_root=tmp_path)
    local.spec = replace(moved, sha256=sha256_hex(unreadable))
    assert [e.id for e in local.load_development().events] == [e.id for e in rows[:100]]
    with pytest.raises(ValueError, match="unread"):
        local.load_split(enpp.Split.TESTING)


def test_fetch_keeps_the_box_the_half_open_window_and_the_magnitude_floor(
    california: Region,
) -> None:
    source = enpp.EarthquakeNppSource("WHITE_06", offline_fixtures=FIXTURES)
    rows = source.load_development().events
    start, end = rows[10].origin_time, rows[300].origin_time
    everywhere = source.fetch(california, start, end)
    assert everywhere.events == rows[10:300]
    assert everywhere.region_id == "california"

    west, east, south, north = -116.5, -116.4, 33.4, 33.5
    ring = ((west, south), (east, south), (east, north), (west, north))
    box = california.model_copy(update={"polygon": ring})
    kept = source.fetch(box, start, end, min_magnitude=1.5)
    by_hand = tuple(
        e
        for e in rows[10:300]
        if west <= e.longitude <= east and south <= e.latitude <= north and e.magnitude.value >= 1.5
    )
    assert kept.events == by_hand
    assert 0 < len(by_hand) < 100
    with pytest.raises(ValueError, match="end must be after start"):
        source.fetch(california, end, end)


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
    assert COMCAT.licence.startswith("no-explicit-grant")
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
        with pytest.raises(TrackedDestinationError, match="not ignored by git"):
            enpp.EarthquakeNppSource("ComCat_25", cache_dir=tracked)
    for allowed in (REPO_ROOT / enpp.LOCAL_DIR / "cache", tmp_path):
        enpp.EarthquakeNppSource("ComCat_25", cache_dir=allowed)


def test_downloaded_files_are_git_ignored() -> None:
    for spec in enpp.DATASETS.values():
        path = str(enpp.LOCAL_DIR / spec.path)
        done = subprocess.run(["git", "check-ignore", "-q", path], cwd=REPO_ROOT, check=False)
        assert done.returncode == 0, path


def _pinned_slice() -> tuple[enpp.EarthquakeNppDataset, bytes]:
    """A spec whose pinned file is the committed White slice, and that file's bytes."""
    content, _ = _slice("earthquakenpp_white")
    return replace(WHITE, sha256=sha256_hex(content), size_bytes=len(content), n_rows=400), content


def test_download_states_its_terms_first_and_fetches_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    spec, content = _pinned_slice()
    fetched = _serve(monkeypatch, content)
    said: list[str] = []

    def say(line: str) -> None:
        assert not fetched or "sha256 as pinned" in line
        said.append(line)

    path = enpp.download(spec, tmp_path, say=say)
    assert path == tmp_path / enpp.LOCAL_DIR / spec.path
    assert path.read_bytes() == content
    assert [p.name for p in path.parent.iterdir()] == [path.name]
    printed = "\n".join(said)
    for part in (spec.url, "about 0.0 MB, 400 rows", spec.licence, str(path)):
        assert part in printed
    enpp.download(spec, tmp_path, say=said.append)
    assert fetched == [spec.url]


def test_nothing_is_downloaded_where_git_does_not_ignore_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    spec, content = _pinned_slice()
    fetched = _serve(monkeypatch, content)
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    # Ignoring the file but not the name it is first written under is not enough.
    for rules in ("", "/data/raw/earthquakenpp/**/*.csv\n"):
        (tmp_path / ".gitignore").write_text(rules)
        with pytest.raises(TrackedDestinationError, match="not ignored by git"):
            enpp.download(spec, tmp_path, say=lambda _: None)
    assert fetched == []
    assert not (tmp_path / enpp.LOCAL_DIR / spec.path).exists()
    (tmp_path / ".gitignore").write_text("/data/raw/**\n!/data/raw/**/\n")
    enpp.download(spec, tmp_path, say=lambda _: None)
    assert fetched == [spec.url]


def test_a_destination_is_refused_when_git_cannot_be_asked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / ".git").mkdir()
    monkeypatch.setenv("PATH", str(tmp_path / "no-git-here"))
    with pytest.raises(TrackedDestinationError, match="not ignored by git"):
        require_untracked(tmp_path / "rows.csv")


def test_a_download_that_differs_is_reported_with_both_digests_and_counts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    spec, content = _pinned_slice()
    short = b"".join(content.splitlines(keepends=True)[:-1])
    _serve(monkeypatch, short)
    with pytest.raises(enpp.EarthquakeNppError) as refused:
        enpp.download(spec, tmp_path, say=lambda _: None)
    for part in (sha256_hex(short), "(399 rows)", spec.sha256, "(400 rows"):
        assert part in str(refused.value)
    assert not (tmp_path / enpp.LOCAL_DIR / spec.path).exists()


def test_an_interrupted_write_is_not_taken_for_the_file_and_the_next_run_recovers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    spec, content = _pinned_slice()
    _serve(monkeypatch, content)
    path = tmp_path / enpp.LOCAL_DIR / spec.path
    whole_write = Path.write_bytes

    def disk_fills(self: Path, data: bytes) -> int:
        whole_write(self, data[: len(data) // 2])
        raise OSError(28, "No space left on device")

    with monkeypatch.context() as broken:
        broken.setattr(Path, "write_bytes", disk_fills)
        with pytest.raises(OSError, match="No space left"):
            enpp.download(spec, tmp_path, say=lambda _: None)
    assert not path.exists()
    enpp.download(spec, tmp_path, say=lambda _: None)
    assert path.read_bytes() == content


def test_a_wrong_file_already_there_is_refused_and_the_error_says_what_to_do(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    spec, content = _pinned_slice()
    fetched = _serve(monkeypatch, content)
    path = tmp_path / enpp.LOCAL_DIR / spec.path
    path.parent.mkdir(parents=True)
    path.write_bytes(content[:1000])
    with pytest.raises(enpp.EarthquakeNppError, match=f"Delete it and run `{spec.fetch_command}`"):
        enpp.download(spec, tmp_path, say=lambda _: None)
    assert fetched == []


def test_the_command_downloads_the_named_datasets_or_all_of_them(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[str] = []

    def download(spec: enpp.EarthquakeNppDataset, root: Path, **_: object) -> None:
        assert root == REPO_ROOT
        seen.append(spec.name)

    monkeypatch.setattr(enpp, "download", download)

    def invoke(*names: str) -> int:
        return CliRunner().invoke(app, ["catalog", "fetch-earthquakenpp", *names]).exit_code

    assert invoke("all") == 0
    assert seen == list(enpp.DATASETS)
    seen.clear()
    assert invoke("ComCat_25") == 0
    assert seen == ["ComCat_25"]
    assert invoke("ComCat") == 1
    assert invoke("ComCat_25", "--root", "data/fixtures") == 2  # no option moves the destination
    assert seen == ["ComCat_25"]


def test_fixture_writer_cuts_verbatim_rows_that_load_back(tmp_path: Path) -> None:
    spec, content = _pinned_slice()
    lines = content.splitlines(keepends=True)
    eleventh = datetime.fromisoformat(lines[11].decode().split(",")[1]).replace(tzinfo=UTC)

    def write(start: datetime, n_rows: int, of: enpp.EarthquakeNppDataset = spec) -> None:
        enpp.write_fixture(
            of,
            content,
            tmp_path / "earthquakenpp_white",
            start=start,
            n_rows=n_rows,
            retrieved_at=datetime(2026, 12, 24, tzinfo=UTC),
            notes="test",
        )

    ends_at_the_cut = replace(spec, testing_start=eleventh + timedelta(microseconds=1))
    with pytest.raises(enpp.EarthquakeNppError, match="reaches the test period"):
        write(eleventh, 2, of=ends_at_the_cut)
    for n_rows in (0, 391):
        with pytest.raises(enpp.EarthquakeNppError, match="does not hold"):
            write(eleventh, n_rows)
    assert not (tmp_path / "earthquakenpp_white").exists()

    write(eleventh, 5)
    (only,) = load_fixture_dir(tmp_path / "earthquakenpp_white", adapter_version="test")
    assert only.content == lines[0] + b"".join(lines[11:16])
    assert (only.query["first_data_row"], only.query["n_rows"]) == (11, 5)
    source = enpp.EarthquakeNppSource("WHITE_06", offline_fixtures=tmp_path)
    assert len(source.load_development()) == 5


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

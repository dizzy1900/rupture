"""The EarthquakeNPP adapter on verbatim slices of two of the benchmark's own files.

``data/fixtures/earthquakenpp_white`` (CC BY 4.0 upstream) and ``earthquakenpp_comcat`` (USGS
public domain upstream) are training-period rows cut from the pinned files. The other datasets
grant no redistribution, so no bytes of theirs are committed.
"""

from __future__ import annotations

from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path

import pytest

from rupture.adapters._http import FetchError
from rupture.adapters.catalogs import earthquakenpp as enpp
from rupture.adapters.fixtures import load_fixture_dir
from rupture.domain import EventType, MagnitudeType, Provenance, sha256_hex
from rupture.ports.catalog_source import CatalogSource
from tests.unit.catalogs.conftest import FIXTURES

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
    catalog = enpp.EarthquakeNppSource("ComCat_25", offline_fixtures=FIXTURES).load_development()
    assert len(catalog) == 300
    assert len(catalog.at_least(COMCAT.mc)) == 0
    main = catalog.events[0]
    assert main.magnitude.value == 7.3  # Landers, 1992-06-28 11:57 UTC
    assert main.origin_time.replace(microsecond=0) == datetime(1992, 6, 28, 11, 57, 34, tzinfo=UTC)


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
    assert committed == ["earthquakenpp_comcat", "earthquakenpp_white"]


def test_the_comcat_licence_travels_with_the_contributed_network_caveat() -> None:
    _, provenance = _slice("earthquakenpp_comcat")
    assert provenance.licence == COMCAT.licence
    assert "contributing networks" in COMCAT.licence
    assert "SCSN" in COMCAT.licence


def test_fixture_writer_refuses_bytes_that_are_not_pinned(tmp_path: Path) -> None:
    content, _ = _slice("earthquakenpp_white")
    with pytest.raises(enpp.EarthquakeNppError, match="not the pinned file"):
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

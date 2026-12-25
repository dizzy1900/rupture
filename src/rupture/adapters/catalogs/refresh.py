"""Regenerate the committed catalogue fixtures from the live services (network; ``rupture catalog
refresh-fixtures``).

The fixture files are byte-exact service responses (ComCat GeoJSON pages, ISC FDSN text, GCMT
monthly NDK files); ``provenance.json`` in each directory records the exact URL, query
parameters, ``retrieved_at``, ``sha256`` and licence. Nothing is edited by hand. This module is
the single place the fixture queries are defined, so a refresh is reproducible.
"""

from __future__ import annotations

import json
import random
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from rupture.adapters._http import FetchError, RawPayload, fetch_bytes
from rupture.adapters.catalogs import comcat, comcat_history, gcmt, isc
from rupture.adapters.fixtures import write_fixture_provenance
from rupture.domain import sha256_hex

BBox = tuple[float, float, float, float]  # min_lon, min_lat, max_lon, max_lat

NEPAL_BBOX: BBox = (80.0, 26.0, 89.0, 31.0)
TURKIYE_BBOX: BBox = (35.0, 35.5, 42.0, 40.0)
CALIFORNIA_BBOX: BBox = (-122.0, 32.0, -114.0, 37.5)


@dataclass(frozen=True, slots=True)
class ServiceSlice:
    """A bbox/time/magnitude query to one FDSN service, saved under ``filename``."""

    filename: str
    start: datetime
    end: datetime
    min_magnitude: float
    bbox: BBox
    notes: str | None = None


COMCAT_SLICES: tuple[ServiceSlice, ...] = (
    ServiceSlice(
        "gorkha-2015-30d-m4.geojson",
        datetime(2015, 4, 25, tzinfo=UTC),
        datetime(2015, 5, 25, tzinfo=UTC),
        4.0,
        NEPAL_BBOX,
        "2015 Gorkha sequence, 30 days",
    ),
    ServiceSlice(
        "kahramanmaras-2023-30d-m4.geojson",
        datetime(2023, 2, 6, tzinfo=UTC),
        datetime(2023, 3, 8, tzinfo=UTC),
        4.0,
        TURKIYE_BBOX,
        "2023 Kahramanmaras doublet, 30 days",
    ),
    ServiceSlice(
        "ridgecrest-2019-30d-m3.5.geojson",
        datetime(2019, 7, 4, tzinfo=UTC),
        datetime(2019, 8, 3, tzinfo=UTC),
        3.5,
        CALIFORNIA_BBOX,
        "2019 Ridgecrest sequence, 30 days",
    ),
    ServiceSlice(
        "nepal-2026-landslide-us7000tbwb.geojson",
        datetime(2026, 8, 20, tzinfo=UTC),
        datetime(2026, 9, 1, tzinfo=UTC),
        4.0,
        NEPAL_BBOX,
        "window containing the landslide-type entry us7000tbwb (2026-08-26); "
        "eventtype unrestricted",
    ),
)

ISC_SLICES: tuple[ServiceSlice, ...] = (
    ServiceSlice(
        "gorkha-2015-7d-m4.txt",
        datetime(2015, 4, 25, tzinfo=UTC),
        datetime(2015, 5, 2, tzinfo=UTC),
        4.0,
        NEPAL_BBOX,
        "2015 Gorkha sequence, first 7 days",
    ),
    ServiceSlice(
        "kahramanmaras-2023-7d-m4.txt",
        datetime(2023, 2, 6, tzinfo=UTC),
        datetime(2023, 2, 13, tzinfo=UTC),
        4.0,
        TURKIYE_BBOX,
        "2023 Kahramanmaras doublet, first 7 days",
    ),
    ServiceSlice(
        "ridgecrest-2019-7d-m3.5.txt",
        datetime(2019, 7, 4, tzinfo=UTC),
        datetime(2019, 7, 11, tzinfo=UTC),
        3.5,
        CALIFORNIA_BBOX,
        "2019 Ridgecrest sequence, first 7 days",
    ),
)

# whole monthly GCMT files covering the three fixture windows (final, not quick, solutions)
GCMT_MONTHS: tuple[tuple[int, int], ...] = (
    (2015, 4),
    (2015, 5),
    (2019, 7),
    (2019, 8),
    (2023, 2),
    (2023, 3),
)

# Stored-version histories (ADR-0072). Each box is wider and each magnitude lower than the replay
# that reads it, because ComCat selects on today's values and the replay needs yesterday's.
HISTORY_SLICES: tuple[ServiceSlice, ...] = (
    ServiceSlice(
        "california-2018-2019.jsonl.gz",
        datetime(2017, 12, 31, tzinfo=UTC),
        datetime(2020, 1, 2, tzinfo=UTC),
        2.5,
        (-122.2, 31.8, -113.8, 37.7),
        "covers tests/fixtures/forecasting (M>=3, 2018-2019) with margin",
    ),
    ServiceSlice(
        "turkiye-2013-2023.jsonl.gz",
        datetime(2013, 1, 1, tzinfo=UTC),
        datetime(2023, 8, 2, tzinfo=UTC),
        3.5,
        (35.2, 35.7, 41.8, 39.8),
        "turkiye-eaf polygon with margin, to six 30-day windows after 2023-02-01",
    ),
    ServiceSlice(
        "nepal-2005-2015.jsonl.gz",
        datetime(2005, 1, 1, tzinfo=UTC),
        datetime(2015, 9, 30, tzinfo=UTC),
        3.5,
        (79.7, 26.2, 89.3, 30.8),
        "nepal-himalaya polygon with margin, to six 30-day windows after 2015-04-01",
    ),
)

COVERAGE_SAMPLE = "coverage-sample.jsonl.gz"
"""Events drawn across networks and years, to measure what the stored history covers."""


def coverage_sample_queries() -> list[tuple[str, str, int, dict[str, str]]]:
    """``(network, seed, how many to keep, list query)`` for :data:`COVERAGE_SAMPLE`.

    Two frames. Five events from each of six networks in each of eleven years, March to July. And
    four from each of three networks in single months either side of the turn of 2013, to date the
    start of kept history.
    """
    frames = []
    for net in ("ci", "nc", "us", "nn", "ak", "uw"):
        for year in (2003, 2009, 2012, 2013, 2014, 2016, 2018, 2020, 2022, 2024, 2026):
            query = {
                "starttime": f"{year}-03-01",
                "endtime": f"{year}-08-01",
                "minmagnitude": "4.5" if net == "us" else "3.0",
                "eventtype": "earthquake",
                "limit": "2000",
            }
            frames.append((net, f"{net}{year}", 5, query))
    months = [(2012, m) for m in (7, 9, 10, 11, 12)] + [(2013, m) for m in (1, 2, 3)]
    for net in ("ci", "nc", "us"):
        for year, month in months:
            query = {
                "starttime": f"{year}-{month:02d}-01",
                "endtime": f"{year}-{month:02d}-28",
                "minmagnitude": "4.5" if net == "us" else "2.5",
                "limit": "300",
            }
            frames.append((net, f"{net}{year}-{month:02d}", 4, query))
    return frames


def coverage_sample_ids(fetch: Callable[[str], RawPayload] | None = None) -> list[str]:
    """Draw the sample. The seeds are fixed; ComCat's lists can change, so the ids are committed."""
    get = fetch if fetch is not None else fetch_bytes
    ids: set[str] = set()
    for net, seed, keep, query in coverage_sample_queries():
        params = {"format": "geojson", "catalog": net, "orderby": "time", **query}
        payload = get(f"{comcat.BASE_URL}/query?{urlencode(params)}")
        if payload.status_code == 204:
            continue
        if payload.status_code != 200:
            msg = f"ComCat list query returned HTTP {payload.status_code} for {payload.url}"
            raise FetchError(msg)
        found = sorted(
            f["id"]
            for f in json.loads(payload.content)["features"]
            if f["properties"]["net"] == net
        )
        random.Random(seed).shuffle(found)
        ids.update(found[:keep])
    return sorted(ids)


REQUIRED_COMCAT_IDS: dict[str, tuple[str, ...]] = {
    "nepal-2026-landslide-us7000tbwb.geojson": ("us7000tbwb",),
    "gorkha-2015-30d-m4.geojson": ("us20002926", "us20002ejl"),
}


def _fmt(t: datetime) -> str:
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S")


def comcat_slice_url(s: ServiceSlice) -> str:
    params = {
        "format": "geojson",
        "starttime": _fmt(s.start),
        "endtime": _fmt(s.end),
        "minmagnitude": f"{s.min_magnitude:g}",
        "minlongitude": f"{s.bbox[0]:g}",
        "maxlongitude": f"{s.bbox[2]:g}",
        "minlatitude": f"{s.bbox[1]:g}",
        "maxlatitude": f"{s.bbox[3]:g}",
        "orderby": "time-asc",
    }
    return f"{comcat.BASE_URL}/query?{urlencode(params)}"


def isc_slice_url(s: ServiceSlice) -> str:
    params = {
        "format": "text",
        "starttime": _fmt(s.start),
        "endtime": _fmt(s.end),
        "minmagnitude": f"{s.min_magnitude:g}",
        "minlongitude": f"{s.bbox[0]:g}",
        "maxlongitude": f"{s.bbox[2]:g}",
        "minlatitude": f"{s.bbox[1]:g}",
        "maxlatitude": f"{s.bbox[3]:g}",
    }
    return f"{isc.BASE_URL}/query?{urlencode(params)}"


def _query_dict(s: ServiceSlice) -> dict[str, Any]:
    return {
        "starttime": _fmt(s.start),
        "endtime": _fmt(s.end),
        "minmagnitude": s.min_magnitude,
        "bbox": {
            "min_longitude": s.bbox[0],
            "min_latitude": s.bbox[1],
            "max_longitude": s.bbox[2],
            "max_latitude": s.bbox[3],
        },
    }


def refresh_comcat(fixtures_root: Path) -> list[str]:
    directory = fixtures_root / "comcat"
    directory.mkdir(parents=True, exist_ok=True)
    files: dict[str, dict[str, Any]] = {}
    report: list[str] = []
    for s in COMCAT_SLICES:
        url = comcat_slice_url(s)
        payload = fetch_bytes(url)
        if payload.status_code != 200:
            msg = f"ComCat returned HTTP {payload.status_code} for {url}"
            raise FetchError(msg)
        events = comcat.parse_comcat_geojson(
            payload.content, provenance=_prov(comcat.SOURCE_ID, url, payload)
        )
        ids = {e.source_event_id for e in events}
        for required in REQUIRED_COMCAT_IDS.get(s.filename, ()):
            if required not in ids:
                msg = f"{s.filename}: expected event {required} is not in the response"
                raise FetchError(msg)
        (directory / s.filename).write_bytes(payload.content)
        files[s.filename] = {
            "source_url": url,
            "retrieved_at": payload.retrieved_at.isoformat(),
            "sha256": payload.sha256,
            "size": len(payload.content),
            "n_events": len(events),
            "query": _query_dict(s),
            "notes": s.notes,
        }
        report.append(f"comcat/{s.filename}: {len(events)} events, {len(payload.content)} bytes")
    write_fixture_provenance(
        directory,
        source=comcat.SOURCE_ID,
        licence=comcat.LICENCE,
        adapter_version=comcat.ADAPTER_VERSION,
        files=files,
        notes=(
            "byte-exact ComCat FDSN GeoJSON responses; eventtype unrestricted so landslide-type "
            "entries are present"
        ),
    )
    return report


def refresh_comcat_history(
    fixtures_root: Path,
    *,
    cache_dir: Path | None = None,
    fetch: Callable[[str], RawPayload] | None = None,
) -> list[str]:
    """Re-cut the stored-version bundles. About 5,000 paced requests, so roughly an hour.

    Not part of :func:`refresh_all` for that reason. ``cache_dir`` makes it resumable.
    """
    directory = fixtures_root / comcat_history.FIXTURE_SUBDIR
    directory.mkdir(parents=True, exist_ok=True)
    files: dict[str, dict[str, Any]] = {}
    report: list[str] = []
    wanted: list[tuple[str, list[str], dict[str, Any], str | None]] = [
        (
            s.filename,
            comcat_history.candidate_event_ids(
                s.bbox, s.start, s.end, min_magnitude=s.min_magnitude, fetch=fetch
            ),
            {**_query_dict(s), "includedeleted": True},
            s.notes,
        )
        for s in HISTORY_SLICES
    ]
    wanted.append(
        (
            COVERAGE_SAMPLE,
            coverage_sample_ids(fetch),
            {"sampling": "rupture.adapters.catalogs.refresh.coverage_sample_queries"},
            "stratified random sample behind ADR-0072's coverage table",
        )
    )
    for filename, ids, query, notes in wanted:
        where = None if cache_dir is None else cache_dir / filename.split(".")[0]
        records = comcat_history.fetch_cuts(ids, cache_dir=where, fetch=fetch)
        content = comcat_history.write_bundle(records)
        (directory / filename).write_bytes(content)
        files[filename] = {
            "source_url": comcat_history.history_url("{event_id}")
            .replace("%7B", "{")
            .replace("%7D", "}"),
            "retrieved_at": max(r["retrieved_at"] for r in records),
            "first_retrieved_at": min(r["retrieved_at"] for r in records),
            "sha256": sha256_hex(content),
            "size": len(content),
            "n_events": len(records),
            "n_origin_versions": sum(len(r["origins"]) for r in records),
            "response_bytes_total": sum(r["response_bytes"] for r in records),
            "query": query,
            "notes": notes,
        }
        report.append(f"comcat_history/{filename}: {len(records)} events, {len(content)} bytes")
    write_fixture_provenance(
        directory,
        source=comcat_history.SOURCE_ID,
        licence=comcat.LICENCE,
        adapter_version=comcat_history.ADAPTER_VERSION,
        files=files,
        notes=(
            "cut from real single-event ComCat responses with includesuperseded=true: the origin "
            "products' identifying fields and stated values, verbatim; every other product type "
            "is dropped. Each line carries its own source_url, retrieved_at and the sha256 of "
            "the full response it was cut from."
        ),
    )
    return report


def refresh_isc(fixtures_root: Path) -> list[str]:
    directory = fixtures_root / "isc"
    directory.mkdir(parents=True, exist_ok=True)
    files: dict[str, dict[str, Any]] = {}
    report: list[str] = []
    for s in ISC_SLICES:
        url = isc_slice_url(s)
        payload = fetch_bytes(url, timeout_s=600.0)
        if payload.status_code != 200:
            msg = f"ISC returned HTTP {payload.status_code} for {url}"
            raise FetchError(msg)
        events = isc.parse_isc_text(payload.content, provenance=_prov(isc.SOURCE_ID, url, payload))
        (directory / s.filename).write_bytes(payload.content)
        files[s.filename] = {
            "source_url": url,
            "retrieved_at": payload.retrieved_at.isoformat(),
            "sha256": payload.sha256,
            "size": len(payload.content),
            "n_events": len(events),
            "query": _query_dict(s),
            "notes": s.notes,
        }
        report.append(f"isc/{s.filename}: {len(events)} events, {len(payload.content)} bytes")
    write_fixture_provenance(
        directory,
        source=isc.SOURCE_ID,
        licence=isc.LICENCE,
        adapter_version=isc.ADAPTER_VERSION,
        files=files,
        notes="byte-exact ISC FDSN text responses (reviewed bulletin)",
    )
    return report


def refresh_gcmt(fixtures_root: Path) -> list[str]:
    directory = fixtures_root / "gcmt"
    directory.mkdir(parents=True, exist_ok=True)
    files: dict[str, dict[str, Any]] = {}
    report: list[str] = []
    for year, month in GCMT_MONTHS:
        rel = gcmt.monthly_file_path(year, month)
        url = f"{gcmt.BASE_URL}/{rel}"
        payload = fetch_bytes(url)
        if payload.status_code != 200:
            msg = f"GCMT returned HTTP {payload.status_code} for {url}"
            raise FetchError(msg)
        events = gcmt.parse_ndk(payload.content, provenance=_prov(gcmt.SOURCE_ID, url, payload))
        name = Path(rel).name
        (directory / name).write_bytes(payload.content)
        files[name] = {
            "source_url": url,
            "retrieved_at": payload.retrieved_at.isoformat(),
            "sha256": payload.sha256,
            "size": len(payload.content),
            "n_events": len(events),
            "query": {"year": year, "month": month, "file": rel},
            "notes": f"whole GCMT monthly (final) NDK file for {year}-{month:02d}",
        }
        report.append(f"gcmt/{name}: {len(events)} events, {len(payload.content)} bytes")
    write_fixture_provenance(
        directory,
        source=gcmt.SOURCE_ID,
        licence=gcmt.LICENCE,
        adapter_version=gcmt.ADAPTER_VERSION,
        files=files,
        notes="whole monthly NDK files as published under NEW_MONTHLY/<yyyy>/",
    )
    return report


def _prov(source: str, url: str, payload: Any) -> Any:
    from rupture.domain import Provenance  # noqa: PLC0415

    return Provenance(
        source=source,
        source_url=url,
        retrieved_at=payload.retrieved_at,
        sha256=payload.sha256,
        adapter_version="refresh",
    )


def refresh_all(fixtures_root: Path) -> list[str]:
    report: list[str] = []
    report += refresh_comcat(fixtures_root)
    report += refresh_isc(fixtures_root)
    report += refresh_gcmt(fixtures_root)
    return report

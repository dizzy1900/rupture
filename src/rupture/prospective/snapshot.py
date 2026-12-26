"""Input and scoring snapshots: the raw ComCat bytes, when they were read, and what was asked.

``fetch_comcat`` has never been run by this package against the live service; the dry run cuts
its snapshots from committed files instead.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from rupture.adapters._http import FetchError, fetch_bytes
from rupture.adapters.catalogs.comcat import PAGE_LIMIT, parse_comcat_geojson, query_url
from rupture.domain import Catalog, Provenance, Region, utc_now
from rupture.pipelines.magnitudes import SourcedMagnitude, preferred_mw
from rupture.prospective.verifier import asked_box, sha256


@dataclass(frozen=True, slots=True)
class Snapshot:
    """``query`` is the URL that was read, or a note when the bytes were cut from a file."""

    raw: bytes
    fetched_at: datetime
    query: str


def whole_cells_url(region: Region, start: datetime, end: datetime, min_magnitude: float) -> str:
    """The query for every cell of the region, which can reach past the polygon by half a cell."""
    w, s, e, n = asked_box(region.polygon, region.cell_size_deg)
    box = region.model_copy(update={"polygon": ((w, s), (e, s), (e, n), (w, n))})
    return query_url(box, start, end, min_magnitude=min_magnitude) + "&includedeleted=true"


def fetch_comcat(region: Region, start: datetime, end: datetime, min_magnitude: float) -> Snapshot:
    """One unpaged query. A window that needs paging is refused rather than cut short."""
    url = whole_cells_url(region, start, end, min_magnitude)
    got = fetch_bytes(url)
    if got.status_code != 200:
        msg = f"ComCat returned HTTP {got.status_code} for {url}"
        raise FetchError(msg)
    if len(json.loads(got.content)["features"]) >= PAGE_LIMIT:
        msg = f"ComCat page limit of {PAGE_LIMIT} reached; shorten the window"
        raise FetchError(msg)
    return Snapshot(got.content, got.retrieved_at, url)


def cut(raw: bytes, start: datetime, end: datetime, *, fetched_at: datetime, note: str) -> Snapshot:
    """The features of a committed file with ``start <= origin < end``, otherwise unchanged."""
    doc: dict[str, Any] = json.loads(raw)
    lo, hi = start.timestamp() * 1000, end.timestamp() * 1000
    keep = [f for f in doc["features"] if lo <= f["properties"]["time"] < hi]
    body = {"type": "FeatureCollection", "features": keep}
    return Snapshot(json.dumps(body, separators=(",", ":")).encode(), fetched_at, note)


def history(shots: Sequence[Snapshot], region: Region, before: datetime) -> Catalog:
    """Earthquakes before ``before`` with Mw from ComCat's preferred magnitude alone (ADR-0017).

    Every record carries the read time and checksum of the snapshot it came from. When two
    snapshots hold the same event, the first one given is used.
    """
    events, seen = [], set()
    for shot in shots:
        is_url = shot.query.startswith("https://")
        prov = Provenance(
            source="usgs-comcat",
            source_url=shot.query if is_url else None,
            retrieved_at=shot.fetched_at,
            sha256=sha256(shot.raw),
            adapter_version="prospective-1",
            notes=None if is_url else shot.query or None,
        )
        live = json.loads(shot.raw)
        live["features"] = [
            f for f in live["features"] if f["properties"].get("status") != "deleted"
        ]
        for e in parse_comcat_geojson(json.dumps(live), provenance=prov):
            deep = e.depth_km is None or region.depth_min_km <= e.depth_km <= region.depth_max_km
            if e.id in seen or not deep or e.origin_time >= before:
                continue
            seen.add(e.id)
            got = preferred_mw(
                [SourcedMagnitude("usgs-comcat", e.magnitude)],
                policy=region.magnitude_policy,
                preferred=e.magnitude,
            )
            events.append(e.model_copy(update={"mw": got.mw, "mw_conversion": got.conversion}))
    events.sort(key=lambda e: (e.origin_time, e.id))
    return Catalog(
        id=f"ledger-{region.id}-{before.astimezone(UTC):%Y%m%dT%H%M%SZ}",
        region_id=region.id,
        events=tuple(events),
        sources=("usgs-comcat",),
        built_at=utc_now(),
        builder_version="prospective-1",
    ).earthquakes()

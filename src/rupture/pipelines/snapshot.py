"""Daily raw snapshots of the catalogue sources, content-addressed (ADR-0072 decision 6).

DRAFT: nothing runs this on a schedule. It needs a storage choice first (``docs/SCHEDULER.md``).

ComCat keeps its own versions, so its snapshot is an independent check of that history and the
only record of when a change actually became readable. ISC and GCMT keep none that they serve,
so for them a snapshot not taken is a vintage lost.

A snapshot stores the bytes each provider returned, never a parsed or merged form, under
``objects/<sha256>.gz``; a manifest per region and instant names them and its parent. An object
already in the store is not written twice. A provider that fails is recorded as failed in the
manifest and the command exits non-zero: a gap has to be visible, because it cannot be refilled.
A ComCat answer cut off at its row limit is a failure too. The next snapshot asks for the same
changes and more, so it fails again until someone splits the query.

A ComCat response holds whatever regional networks contributed, so a store that a git repository
would track is refused (ADR-0072 decision 7).
"""

from __future__ import annotations

import gzip
import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from rupture.adapters._files import write_whole
from rupture.adapters._http import FetchError, RawPayload, fetch_bytes
from rupture.adapters.catalogs import comcat, gcmt, isc
from rupture.adapters.catalogs.history_download import require_untracked
from rupture.domain import Region

SNAPSHOT_VERSION = "0.1.0"
OVERLAP = timedelta(hours=6)
"""ComCat is asked for changes since a little before the previous snapshot. ``updated`` is the
producer's stamp and can precede the moment ComCat served it, so a gapless query would miss
late arrivals. Overlap costs a few duplicate rows; a gap costs the record."""

ISC_TRAILING = timedelta(days=730)
"""The ISC bulletin is still being reviewed for about two years, which is the part that moves."""

ISC_MIN_MAGNITUDE = 3.5


@dataclass(frozen=True, slots=True)
class SnapshotRequest:
    source_id: str
    url: str


def requests_for(
    region: Region, at: datetime, covered_to: datetime | None
) -> list[SnapshotRequest]:
    """What one snapshot asks each provider for; ``covered_to`` is ComCat's last good snapshot."""
    since = (covered_to if covered_to is not None else at - timedelta(days=1)) - OVERLAP
    min_lon, min_lat, max_lon, max_lat = region.bbox()
    changed = {
        "format": "geojson",
        "includedeleted": "true",
        "starttime": "1900-01-01T00:00:00",
        "updatedafter": since.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S"),
        "minlongitude": f"{min_lon:.4f}",
        "maxlongitude": f"{max_lon:.4f}",
        "minlatitude": f"{min_lat:.4f}",
        "maxlatitude": f"{max_lat:.4f}",
        "orderby": "time-asc",
        "limit": str(comcat.PAGE_LIMIT),
    }
    return [
        SnapshotRequest(comcat.SOURCE_ID, f"{comcat.BASE_URL}/query?{urlencode(changed)}"),
        SnapshotRequest(
            isc.SOURCE_ID,
            isc.query_url(region, at - ISC_TRAILING, at, min_magnitude=ISC_MIN_MAGNITUDE),
        ),
        SnapshotRequest(gcmt.SOURCE_ID, f"{gcmt.BASE_URL}/{gcmt.QUICK_FILE}"),
    ]


def manifests(store: Path, region_id: str) -> list[dict[str, Any]]:
    """Every manifest of one region, oldest first."""
    found = sorted((store / "manifests" / region_id).glob("*.json"))
    return [json.loads(p.read_text(encoding="utf-8")) for p in found]


def last_good(history: list[dict[str, Any]], source_id: str) -> datetime | None:
    """When ``source_id`` last answered. A failed day must be covered by the next query."""
    for manifest in reversed(history):
        if any(e["ok"] and e["source_id"] == source_id for e in manifest["entries"]):
            return datetime.fromisoformat(manifest["snapshot_time"])
    return None


def _put(store: Path, payload: RawPayload) -> bool:
    """Write one object; ``False`` when the store already has these bytes."""
    path = store / "objects" / payload.sha256[:2] / f"{payload.sha256}.gz"
    if path.exists():
        return False
    write_whole(path, gzip.compress(payload.content, compresslevel=9, mtime=0))
    return True


def take_snapshot(
    region: Region,
    store: Path,
    at: datetime,
    *,
    fetch: Callable[[str], RawPayload] = fetch_bytes,
) -> dict[str, Any]:
    """Fetch, store and record one snapshot; the returned manifest is what was written."""
    require_untracked(store / "objects" / "00" / "object.gz")
    history = manifests(store, region.id)
    previous = datetime.fromisoformat(history[-1]["snapshot_time"]) if history else None
    if previous is not None and previous >= at:
        msg = f"the store already holds a snapshot of {region.id} at {previous.isoformat()}"
        raise ValueError(msg)
    entries: list[dict[str, Any]] = []
    for request in requests_for(region, at, last_good(history, comcat.SOURCE_ID)):
        entry: dict[str, Any] = {"source_id": request.source_id, "url": request.url}
        try:
            payload = fetch(request.url)
            if request.source_id == comcat.SOURCE_ID:
                comcat.listed_features(payload)
            elif payload.status_code not in {200, 204}:
                msg = f"HTTP {payload.status_code}"
                raise FetchError(msg)
        except FetchError as exc:
            entries.append({**entry, "ok": False, "error": str(exc)[:300]})
            continue
        entries.append(
            {
                **entry,
                "ok": True,
                "status_code": payload.status_code,
                "retrieved_at": payload.retrieved_at.isoformat(),
                "sha256": payload.sha256,
                "bytes": len(payload.content),
                "new_object": _put(store, payload),
            }
        )
    manifest = {
        "snapshot_version": SNAPSHOT_VERSION,
        "region_id": region.id,
        "snapshot_time": at.astimezone(UTC).isoformat(),
        "parent_snapshot_time": None if previous is None else previous.isoformat(),
        "complete": all(e["ok"] for e in entries),
        "entries": entries,
    }
    path = store / "manifests" / region.id / f"{at.astimezone(UTC):%Y%m%dT%H%M%SZ}.json"
    write_whole(path, (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    return manifest

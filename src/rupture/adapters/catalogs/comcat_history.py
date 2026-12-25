"""ComCat's stored product history as an ``ObservationSource`` that restores past values (ADR-0072).

``includesuperseded=true`` on a single-event ComCat query returns every ``origin`` product the
catalogue still stores for that event, each with the ``updateTime`` its producer stamped on it.
That is a provider-published revision history, which is the one thing ADR-0054 decision 7 allows
a past vintage to be built from. The other catalogue sources filter the *current* record by the
time it last changed, so a revised event disappears from the past; this one returns the event
with the magnitude and location it had then.

What an event looked like strictly before an instant is read off the stored versions:

1. keep versions with ``updateTime < instant`` (ADR-0054: strict);
2. per ``(source, code)`` keep the latest of them; a latest version with status ``DELETE``
   withdraws that contributor;
3. of what is left take the highest ``preferredWeight``, then the latest ``updateTime``, which is
   ComCat's own preference order and is checked against its current summaries, not assumed.

Nothing is ever interpolated or filled in. An event none of whose stored versions precedes the
instant is *absent*, and :class:`Standing` says which kind of absent: not published yet, deleted,
or ``HISTORY_UNAVAILABLE`` for an event from before ComCat kept versions as they arrived
(:data:`HISTORY_START`). Only the last is governed by :class:`~rupture.domain.VintagePolicy`.

What the history does not hold, so this cannot restore it: which events were *associated* at the
time (two records now merged may then have been two events), versions ComCat did not keep, and
the delay between a producer stamping a product and ComCat serving it.
"""

from __future__ import annotations

import gzip
import json
import re
import threading
import time
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import requests

from rupture.adapters._http import FetchError, RawPayload, fetch_bytes
from rupture.adapters.catalogs import gcmt, isc_gem
from rupture.adapters.catalogs._common import identity_mw, normalise_magnitude_type
from rupture.adapters.catalogs.comcat import BASE_URL, LICENCE, map_event_type
from rupture.adapters.fixtures import load_fixture_dir
from rupture.domain import (
    Catalog,
    Event,
    MagnitudeRecord,
    Provenance,
    VintagePolicy,
    VintageSummary,
    utc_now,
)
from rupture.domain.observation import ObservableKind

SOURCE_ID = "usgs-comcat-history"
ADAPTER_VERSION = "0.1.0"
FIXTURE_SUBDIR = "comcat_history"

US_GOVERNMENT_SOURCES = frozenset({"us", "atlas", "pt", "at"})
"""Producers that are the US government itself: USGS (NEIC, the ShakeMap Atlas) and NOAA's two
tsunami warning centres. Any other is treated as a contributing network."""

RESTATED_TERMS = {
    "iscgem": f"{isc_gem.LICENCE}; cite Storchak et al. (2013, 2015), Di Giacomo et al. (2015)",
    "gcmt": gcmt.LICENCE,
}
"""Terms on record for catalogues whose solutions ``us`` reissues as its own products."""

_RESTATED_CODE = re.compile(r"(iscgem|gcmt|duputel)")

MAX_CONCURRENT_REQUESTS = 3
MIN_REQUEST_INTERVAL_S = 0.75
"""ComCat answers HTTP 429 past 500 requests in 5 minutes (its own message, read 2026-12-24).
One request every 0.75 s is 400 in that window, which leaves room for whoever shares the address."""

LIST_LIMIT = 20_000

HISTORY_START = datetime(2013, 3, 1, tzinfo=UTC)
"""First whole month in which ComCat kept versions as they arrived, measured in ADR-0072.

No version in any bundle is stamped before 6 February 2013, so an earlier event carries
nothing from its own time; from March 2013 the first stored version is typically minutes old. So
for an earlier event, no version before an instant means the version was not kept. For a later one
it is read as "not published yet", which is an inference: ComCat does not say whether it dropped
an earlier version, and for ``us`` origins nothing stored can settle it (ADR-0072, "Which way the
errors push").
"""

INDEX_TIME_LIVE_FROM = datetime(2021, 2, 1, tzinfo=UTC)
"""From here ``indexTime`` was written as products arrived. Older ones were re-indexed in
November 2020, so theirs says nothing about when they were first served."""


class AvailabilityClock(StrEnum):
    """Which stamp counts as the moment a version became readable (ADR-0072 decision 3)."""

    UPDATED = "updated"
    """The producer's ``updateTime``. Can run early: ComCat may have served it later."""

    INDEXED = "indexed"
    """The later of ``updateTime`` and ``indexTime`` where the latter is live. Can run late: a
    version re-indexed after it was first served looks newer than it was."""


_ORIGIN_KEYS = (
    "magnitude",
    "magnitude-type",
    "magnitude-error",
    "magnitude-source",
    "latitude",
    "longitude",
    "depth",
    "eventtime",
    "horizontal-error",
    "vertical-error",
    "review-status",
    "evaluation-status",
    "event-type",
    "version",
)
_PRODUCT_KEYS = ("id", "source", "code", "status", "updateTime", "indexTime", "preferredWeight")
_EVENT_KEYS = ("mag", "magType", "time", "updated", "status", "net", "code", "ids", "type")


class Standing(StrEnum):
    """Where an event stood in ComCat strictly before an instant."""

    PRESENT = "present"
    NOT_YET_PUBLISHED = "not-yet-published"
    DELETED = "deleted"
    NO_MAGNITUDE = "no-magnitude"
    HISTORY_UNAVAILABLE = "history-unavailable"


@dataclass(frozen=True, slots=True)
class OriginVersion:
    """One stored version of one contributor's ``origin`` product."""

    source: str
    code: str
    deleted: bool
    update_time: datetime
    index_time: datetime | None
    preferred_weight: float
    properties: dict[str, str]

    def available_time(self, clock: AvailabilityClock = AvailabilityClock.UPDATED) -> datetime:
        """When this version became readable, by ``clock``."""
        if (
            clock is AvailabilityClock.INDEXED
            and self.index_time is not None
            and self.update_time >= INDEX_TIME_LIVE_FROM
        ):
            return max(self.update_time, self.index_time)
        return self.update_time


@dataclass(frozen=True, slots=True)
class EventHistory:
    """Every stored origin version of one ComCat event, oldest first, plus its current summary."""

    event_id: str
    versions: tuple[OriginVersion, ...]
    summary: dict[str, Any]
    current_coordinates: tuple[float, float, float | None] | None
    provenance: Provenance

    def contributing_networks(self) -> set[str]:
        """Networks outside the US government whose solutions this history holds."""
        return _contributing_networks(v.source for v in self.versions)

    def restated_catalogues(self) -> set[str]:
        """Other catalogues whose solutions US government producers reissued in this history."""
        return {n for v in self.versions if (n := _restated(v)) is not None}

    def first_origin_time(self) -> datetime | None:
        """Origin time in the oldest version that states one, else the current summary's."""
        for v in self.versions:
            if v.properties.get("eventtime"):
                return _parse_time(v.properties["eventtime"])
        ms = self.summary.get("time")
        return None if ms is None else _from_ms(ms)

    def preferred_before(
        self, instant: datetime, clock: AvailabilityClock = AvailabilityClock.UPDATED
    ) -> tuple[Standing, OriginVersion | None]:
        """The version ComCat would have preferred strictly before ``instant``, and why if none."""
        latest: dict[tuple[str, str], OriginVersion] = {}
        for v in self.versions:
            if v.available_time(clock) < instant:
                latest[v.source, v.code] = v
        if not latest:
            return self._absence(), None
        live = [v for v in latest.values() if not v.deleted]
        if not live:
            return Standing.DELETED, None
        best = max(live, key=lambda v: (v.preferred_weight, v.update_time))
        if not {"magnitude", "latitude", "longitude", "eventtime"} <= best.properties.keys():
            return Standing.NO_MAGNITUDE, None
        return Standing.PRESENT, best

    def _absence(self) -> Standing:
        origin = self.first_origin_time()
        if not self.versions or origin is None:
            return Standing.HISTORY_UNAVAILABLE
        if origin < HISTORY_START:
            return Standing.HISTORY_UNAVAILABLE
        return Standing.NOT_YET_PUBLISHED


def _contributing_networks(sources: Iterable[str]) -> set[str]:
    return set(sources) - US_GOVERNMENT_SOURCES


def _restated(v: OriginVersion) -> str | None:
    """The catalogue a US government product restates, or ``None`` when it states its own values.

    ComCat names it in the product code (``iscgem607260025``) or in ``magnitude-source`` (``GCMT``,
    ``isk``, ``us_isk``). The code comes first: some such products state no magnitude source.
    """
    if v.source not in US_GOVERNMENT_SOURCES:
        return None
    if (code := _RESTATED_CODE.match(v.code)) is not None:
        return code[1]
    stated = v.properties.get("magnitude-source", "").lower().removeprefix("us_")
    return None if stated in {"", "us", "neic"} else stated


def licence_for(sources: Iterable[str], restated: Iterable[str] = ()) -> str:
    """The licence label of a record: who issued its solutions, and whose they restate."""
    contributed = _contributing_networks(sources)
    others = set(restated) - contributed
    if not contributed and not others:
        return LICENCE
    label = f"{LICENCE} for USGS-authored data"
    if contributed:
        label += (
            f"; also holds solutions contributed by {', '.join(sorted(contributed))}, which that "
            "statement does not separately address"
        )
    if others:
        named = ", ".join(
            f"{n} [{RESTATED_TERMS[n]}]" if n in RESTATED_TERMS else n for n in sorted(others)
        )
        label += f"; restates values from {named}, which that statement does not separately address"
    return label


def _from_ms(ms: float) -> datetime:
    return datetime.fromtimestamp(ms / 1000.0, tz=UTC)


def _parse_time(text: str) -> datetime:
    value = datetime.fromisoformat(text)
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _non_negative(text: str | None) -> float | None:
    if text is None:
        return None
    try:
        value = float(text)
    except ValueError:
        return None
    return value if value >= 0.0 else None


# ---------------------------------------------------------------------- cutting and parsing
def history_url(event_id: str) -> str:
    """The exact single-event query. ComCat rejects ``includesuperseded`` on any other shape."""
    params = {"eventid": event_id, "format": "geojson", "includesuperseded": "true"}
    return f"{BASE_URL}/query?{urlencode(params)}"


HISTORY_URL_TEMPLATE = history_url("{event_id}").replace("%7B", "{").replace("%7D", "}")


def cut_response(event_id: str, payload: RawPayload) -> dict[str, Any]:
    """Keep the origin history of one real response and drop the rest.

    A response runs from tens of kilobytes to 14 MB, nearly all of it ShakeMap and felt-report
    listings. The cut copies values verbatim and records the sha256 and size of the full
    response, so any line can be checked against a fresh fetch.
    """
    feature = json.loads(payload.content)
    props = feature.get("properties") or {}
    products = (props.get("products") or {}).get("origin") or []
    versions = []
    for product in products:
        kept = {k: product.get(k) for k in _PRODUCT_KEYS}
        stated = product.get("properties") or {}
        kept["properties"] = {k: stated[k] for k in _ORIGIN_KEYS if k in stated}
        versions.append(kept)
    versions.sort(key=lambda v: (v["updateTime"], v["id"]))
    return {
        "event_id": event_id,
        "source_url": payload.url,
        "retrieved_at": payload.retrieved_at.isoformat(),
        "response_sha256": payload.sha256,
        "response_bytes": len(payload.content),
        "summary": {k: props.get(k) for k in _EVENT_KEYS},
        "coordinates": (feature.get("geometry") or {}).get("coordinates"),
        "origins": versions,
    }


def parse_cut(record: dict[str, Any]) -> EventHistory:
    """One cut record -> :class:`EventHistory`. Pure."""
    versions = [
        OriginVersion(
            source=str(o["source"]),
            code=str(o["code"]),
            deleted=str(o["status"]).upper() == "DELETE",
            update_time=_from_ms(o["updateTime"]),
            index_time=None if o.get("indexTime") is None else _from_ms(o["indexTime"]),
            preferred_weight=float(o.get("preferredWeight") or 0.0),
            properties=dict(o["properties"]),
        )
        for o in record["origins"]
    ]
    versions.sort(key=lambda v: v.update_time)
    restated = {n for v in versions if (n := _restated(v)) is not None}
    coords = record.get("coordinates")
    return EventHistory(
        event_id=str(record["event_id"]),
        versions=tuple(versions),
        summary=dict(record["summary"]),
        current_coordinates=(
            None
            if not coords or coords[0] is None or coords[1] is None
            else (float(coords[0]), float(coords[1]), None if coords[2] is None else coords[2])
        ),
        provenance=Provenance(
            source=SOURCE_ID,
            source_url=record["source_url"],
            retrieved_at=datetime.fromisoformat(record["retrieved_at"]),
            sha256=record["response_sha256"],
            licence=licence_for((v.source for v in versions), restated),
            adapter_version=ADAPTER_VERSION,
        ),
    )


def read_bundle(content: bytes) -> list[EventHistory]:
    """Gzipped JSON lines, one cut record per event."""
    lines = gzip.decompress(content).decode("utf-8").splitlines()
    return [parse_cut(json.loads(line)) for line in lines if line]


def write_bundle(records: Iterable[dict[str, Any]]) -> bytes:
    """The inverse of :func:`read_bundle`; byte-stable for the same records."""
    ordered = sorted(records, key=lambda r: str(r["event_id"]))
    text = "".join(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n" for r in ordered)
    return gzip.compress(text.encode("utf-8"), compresslevel=9, mtime=0)


# ---------------------------------------------------------------------- versions -> events
def _event_from_version(history: EventHistory, v: OriginVersion, clock: AvailabilityClock) -> Event:
    p = v.properties
    mag_type = normalise_magnitude_type(p.get("magnitude-type"))
    value = float(p["magnitude"])
    mw, conversion = identity_mw(mag_type, value)
    depth = p.get("depth")
    return Event(
        id=f"usgs-comcat:{history.event_id}",
        origin_time=_parse_time(p["eventtime"]),
        available_time=v.available_time(clock),
        latitude=float(p["latitude"]),
        longitude=float(p["longitude"]),
        horizontal_uncertainty_km=_non_negative(p.get("horizontal-error")),
        depth_km=None if depth is None else float(depth),
        depth_uncertainty_km=_non_negative(p.get("vertical-error")),
        magnitude=MagnitudeRecord(
            value=value,
            type=mag_type,
            agency=v.source,
            uncertainty=_non_negative(p.get("magnitude-error")),
            raw_type=p.get("magnitude-type"),
        ),
        mw=mw,
        mw_conversion=conversion,
        event_type=map_event_type(p.get("event-type")),
        source_catalog=SOURCE_ID,
        source_event_id=history.event_id,
        contributing_ids=(f"{v.source}:{v.code}@{v.update_time.isoformat()}",),
        provenance=history.provenance,
    )


def _event_from_summary(history: EventHistory) -> Event | None:
    """Today's values with **no** vintage, for ``INCLUDE_UNKNOWN`` only.

    ``available_time`` stays ``None`` so that the record says of itself that nobody knows when
    these values came to exist.
    """
    s = history.summary
    if s.get("mag") is None or s.get("time") is None or history.current_coordinates is None:
        return None
    lon, lat, depth = history.current_coordinates
    mag_type = normalise_magnitude_type(s.get("magType"))
    mw, conversion = identity_mw(mag_type, float(s["mag"]))
    return Event(
        id=f"usgs-comcat:{history.event_id}",
        origin_time=_from_ms(s["time"]),
        available_time=None,
        latitude=lat,
        longitude=lon,
        depth_km=depth,
        magnitude=MagnitudeRecord(
            value=float(s["mag"]), type=mag_type, agency=s.get("net"), raw_type=s.get("magType")
        ),
        mw=mw,
        mw_conversion=conversion,
        event_type=map_event_type(s.get("type")),
        source_catalog=SOURCE_ID,
        source_event_id=history.event_id,
        contributing_ids=(f"usgs-comcat:{history.event_id}",),
        provenance=history.provenance,
    )


# ---------------------------------------------------------------------- the source
class ComCatHistorySource:
    """``ObservationSource`` over a declared set of events' stored ComCat histories.

    The set is declared by the caller (event ids, or a committed or downloaded bundle) because
    ComCat only serves histories one event at a time. An event that is not in the set is not
    known to be absent from the past catalogue; it is simply not covered.
    """

    source_id = SOURCE_ID
    adapter_version = ADAPTER_VERSION
    kind = ObservableKind.CATALOGUE_EVENT

    def __init__(
        self,
        histories: Sequence[EventHistory],
        *,
        region_id: str | None = None,
        notes: str | None = None,
        clock: AvailabilityClock = AvailabilityClock.UPDATED,
    ) -> None:
        seen = Counter(h.event_id for h in histories)
        repeated = sorted(k for k, n in seen.items() if n > 1)
        if repeated:
            msg = f"histories repeat event id(s): {repeated[:5]}"
            raise ValueError(msg)
        self.histories = tuple(histories)
        self.region_id = region_id
        self.notes = notes
        self.clock = clock

    # ------------------------------------------------------------------ constructors
    @classmethod
    def from_fixtures(
        cls,
        fixtures_root: Path,
        name: str,
        *,
        region_id: str | None = None,
        clock: AvailabilityClock = AvailabilityClock.UPDATED,
    ) -> ComCatHistorySource:
        """Read one committed bundle; its sha256 is checked against ``provenance.json``."""
        directory = fixtures_root / FIXTURE_SUBDIR
        for f in load_fixture_dir(directory, adapter_version=ADAPTER_VERSION):
            if f.path.name == name:
                return cls(
                    read_bundle(f.content),
                    region_id=region_id,
                    notes=f"offline fixture {name}",
                    clock=clock,
                )
        msg = f"{name} is not listed in {directory / 'provenance.json'}"
        raise FileNotFoundError(msg)

    @classmethod
    def from_event_ids(
        cls,
        event_ids: Sequence[str],
        *,
        cache_dir: Path | None = None,
        region_id: str | None = None,
    ) -> ComCatHistorySource:
        """Fetch each event's history from ComCat. Fails on the first event it cannot get."""
        records = fetch_cuts(event_ids, cache_dir=cache_dir)
        return cls([parse_cut(r) for r in records], region_id=region_id, notes="online ComCat")

    # ------------------------------------------------------------------ port
    def available_as_of(self, instant: datetime, *, policy: VintagePolicy) -> Catalog:
        """Every covered event as ComCat held it strictly before ``instant``."""
        events: list[Event] = []
        tally: Counter[Standing] = Counter()
        for history in self.histories:
            standing, version = history.preferred_before(instant, self.clock)
            if version is not None:
                events.append(_event_from_version(history, version, self.clock))
            elif standing is Standing.HISTORY_UNAVAILABLE:
                current = _event_from_summary(history)
                origin = history.first_origin_time()
                if origin is None or origin >= instant:
                    standing = Standing.NOT_YET_PUBLISHED
                elif policy is VintagePolicy.INCLUDE_UNKNOWN and current is not None:
                    events.append(current)
            tally[standing] += 1
        events.sort(key=lambda e: (e.origin_time, e.source_event_id))
        counts = ", ".join(f"{s.value}: {tally[s]}" for s in Standing if tally[s])
        return Catalog(
            id=f"{SOURCE_ID}/{self.region_id or 'events'}/asof-{instant.isoformat()}",
            region_id=self.region_id,
            events=tuple(events),
            sources=(SOURCE_ID,),
            built_at=utc_now(),
            builder_version=ADAPTER_VERSION,
            notes=(
                f"restored from stored versions ({policy.value}, {self.clock.value} clock); "
                f"{counts}; {self.notes or ''}"
            ),
        )

    def vintage(self, reference_time: datetime | None = None) -> VintageSummary:
        """Coverage and lag of the *latest* restored state, as the port asks."""
        latest = self.available_as_of(utc_now(), policy=VintagePolicy.INCLUDE_UNKNOWN)
        return latest.vintage_summary(reference_time)

    def standings(self, instant: datetime) -> dict[str, Standing]:
        """Why each covered event is or is not present strictly before ``instant``."""
        return {h.event_id: h.preferred_before(instant, self.clock)[0] for h in self.histories}


# ---------------------------------------------------------------------- fetching
class _Pace:
    """Hands out request slots at a fixed minimum spacing, across threads."""

    def __init__(self, interval_s: float) -> None:
        self._interval = interval_s
        self._lock = threading.Lock()
        self._next = 0.0

    def wait(self) -> None:
        with self._lock:
            now = time.monotonic()
            slot = max(now, self._next)
            self._next = slot + self._interval
        time.sleep(slot - now)


def _fetch_history(url: str) -> RawPayload:
    """Fetch one history, asking again without compression if ComCat fails.

    Its largest responses can come back as HTTP 500 when compressed and 200 when not: seen on the
    14.6 MB history of the Ridgecrest mainshock, ``ci38457511``, on 2026-12-24.
    """
    try:
        return fetch_bytes(url)
    except FetchError:
        with requests.Session() as session:
            session.headers["Accept-Encoding"] = "identity"
            return fetch_bytes(url, session=session)


def fetch_cuts(
    event_ids: Sequence[str],
    *,
    cache_dir: Path | None = None,
    fetch: Callable[[str], RawPayload] | None = None,
) -> list[dict[str, Any]]:
    """Fetch and cut each event's history, paced under ComCat's request limit, resumable.

    The cache holds the cut, not the response: several thousand full responses run to gigabytes
    on disk. A 404 or 409 raises; an event that ComCat will not serve is reported, not skipped.
    """
    get = fetch if fetch is not None else _fetch_history
    pace = _Pace(MIN_REQUEST_INTERVAL_S)

    def one(event_id: str) -> dict[str, Any]:
        cached = None if cache_dir is None else cache_dir / f"{event_id}.json"
        if cached is not None and cached.exists():
            record: dict[str, Any] = json.loads(cached.read_text(encoding="utf-8"))
            return record
        pace.wait()
        payload = get(history_url(event_id))
        if payload.status_code != 200:
            msg = f"ComCat returned HTTP {payload.status_code} for {payload.url}"
            raise FetchError(msg)
        record = cut_response(event_id, payload)
        if cached is not None:
            cached.parent.mkdir(parents=True, exist_ok=True)
            partial = cached.with_suffix(".partial")
            partial.write_text(json.dumps(record), encoding="utf-8")
            partial.replace(cached)
        return record

    with ThreadPoolExecutor(MAX_CONCURRENT_REQUESTS) as pool:
        return list(pool.map(one, event_ids))


def candidate_event_ids(
    bbox: tuple[float, float, float, float],
    start: datetime,
    end: datetime,
    *,
    min_magnitude: float,
    fetch: Callable[[str], RawPayload] | None = None,
) -> list[str]:
    """Ids of every event, deleted ones included, whose history a replay of this box may need.

    ComCat filters on *today's* magnitude and location, so the caller must ask for a wider box
    and a lower magnitude than the replay uses: an event now below the threshold may have been
    above it then. Deleted events that no longer state a magnitude are always included, because
    a magnitude filter would silently drop them.
    """
    get = fetch if fetch is not None else fetch_bytes
    min_lon, min_lat, max_lon, max_lat = bbox
    common = {
        "format": "geojson",
        "starttime": start.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S"),
        "endtime": end.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S"),
        "minlongitude": f"{min_lon:.4f}",
        "maxlongitude": f"{max_lon:.4f}",
        "minlatitude": f"{min_lat:.4f}",
        "maxlatitude": f"{max_lat:.4f}",
        "orderby": "time-asc",
        "limit": str(LIST_LIMIT),
    }
    above = _list_features(
        {**common, "includedeleted": "true", "minmagnitude": f"{min_magnitude:g}"}, get
    )
    deleted = _list_features({**common, "includedeleted": "only"}, get)
    unstated = [f for f in deleted if (f.get("properties") or {}).get("mag") is None]
    return sorted({str(f["id"]) for f in [*above, *unstated]})


def _list_features(
    params: dict[str, str], get: Callable[[str], RawPayload]
) -> list[dict[str, Any]]:
    payload = get(f"{BASE_URL}/query?{urlencode(params)}")
    if payload.status_code == 204:
        return []
    if payload.status_code != 200:
        msg = f"ComCat list query returned HTTP {payload.status_code} for {payload.url}"
        raise FetchError(msg)
    features: list[dict[str, Any]] = json.loads(payload.content)["features"]
    if len(features) >= LIST_LIMIT:
        msg = f"ComCat list query hit the {LIST_LIMIT}-event limit; narrow the window"
        raise FetchError(msg)
    return features

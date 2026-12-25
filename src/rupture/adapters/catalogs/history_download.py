"""ComCat histories that hold regional networks' solutions: fetched on demand, never committed.

The California history and the coverage sample of ADR-0072 are mostly solutions contributed by
regional networks (``ci``, ``nc``, ``nn``, ``uw``, ``ak``). The USGS public-domain statement does
not separately address those, and no grant to redistribute them was found. So the repository holds
the code that fetches them and ``manifest.json``: the query, counts and digests of the cut behind
the published numbers.

    uv run rupture catalog download-history california-2018-2019
    uv run rupture catalog download-history coverage-sample

Downloads go to ``data/raw/comcat_history/`` of the checkout, which git ignores apart from the
manifest. :func:`require_untracked` refuses a checkout whose git would not ignore them.

ComCat revises its records, so a later download may not be the original cut. Each line also stores
when it was fetched, so the *file* digest of a new download never matches. ``content_sha256``
covers what ComCat said and leaves out when it was asked; :func:`compare` reports both.
"""

from __future__ import annotations

import gzip
import json
import random
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from rupture.adapters._http import FetchError, RawPayload, fetch_bytes
from rupture.adapters.catalogs.comcat import BASE_URL
from rupture.adapters.catalogs.comcat_history import (
    FIXTURE_SUBDIR,
    MIN_REQUEST_INTERVAL_S,
    AvailabilityClock,
    ComCatHistorySource,
    read_bundle,
)
from rupture.adapters.catalogs.refresh import (
    ServiceSlice,
    cut_history_bundle,
    cut_history_slice,
)
from rupture.domain import sha256_hex

DIRECTORY = Path("data") / "raw" / "comcat_history"
MANIFEST = DIRECTORY / "manifest.json"

CALIFORNIA = ServiceSlice(
    "california-2018-2019.jsonl.gz",
    datetime(2017, 12, 31, tzinfo=UTC),
    datetime(2020, 1, 2, tzinfo=UTC),
    2.5,
    (-122.2, 31.8, -113.8, 37.7),
    "covers tests/fixtures/forecasting (M>=3, 2018-2019) with margin",
)
COVERAGE_SAMPLE = "coverage-sample.jsonl.gz"
"""Events drawn across networks and years, to measure what the stored history covers."""

DOWNLOADED = (CALIFORNIA.filename, COVERAGE_SAMPLE)


class HistoryNotDownloadedError(FileNotFoundError):
    """A bundle that is not in the repository has not been fetched; the message says how."""


class NotTheRecordedCutError(RuntimeError):
    """A download holds other records than the cut whose digests the manifest carries."""


class TrackedDestinationError(RuntimeError):
    """The destination is in a git repository that would track what is written there."""


def require_untracked(*paths: Path) -> None:
    """Refuse a file that a git repository would track.

    These records may not be published, and in a repository that does not ignore them one
    ``git add`` publishes them. A path outside any repository passes.
    """
    for given in paths:
        path = given.resolve()
        repo = next((d for d in path.parents if (d / ".git").exists()), None)
        if repo is None:
            continue
        done = subprocess.run(
            ["git", "-C", str(repo), "check-ignore", "--quiet", str(path)],
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
        if done.returncode != 0:
            msg = (
                f"{path} is not ignored by git in {repo}. It may hold records contributed by "
                "regional networks, which must not be published. Nothing was fetched. Use an "
                f"ignored folder. {done.stderr.strip()}"
            )
            raise TrackedDestinationError(msg.strip())


# ------------------------------------------------------------------------ which events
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
    """Draw the sample. The seeds are fixed, but ComCat's lists change, so a later draw can differ.

    The manifest records a digest of the ids first drawn, which shows whether it did.
    """
    get = fetch if fetch is not None else fetch_bytes
    ids: set[str] = set()
    for net, seed, keep, query in coverage_sample_queries():
        params = {"format": "geojson", "catalog": net, "orderby": "time", **query}
        payload = get(f"{BASE_URL}/query?{urlencode(params)}")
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


# ------------------------------------------------------------------------ comparison
def describe(content: bytes) -> dict[str, Any]:
    """What a bundle holds, in digests and counts only.

    ``content_sha256`` leaves out each line's fetch time, the size and digest of the response it
    was cut from, and the summary's ``updated``, which moves whenever any product of the event
    does (a felt report, a ShakeMap).
    """
    lines = gzip.decompress(content).decode("utf-8").splitlines()
    records = sorted((json.loads(line) for line in lines), key=lambda r: str(r["event_id"]))
    stated = [
        {
            "event_id": r["event_id"],
            "summary": {k: v for k, v in r["summary"].items() if k != "updated"},
            "coordinates": r["coordinates"],
            "origins": r["origins"],
        }
        for r in records
    ]
    return {
        "sha256": sha256_hex(content),
        "content_sha256": _digest(stated),
        "event_ids_sha256": _digest([r["event_id"] for r in records]),
        "n_events": len(records),
        "n_origin_versions": sum(len(r["origins"]) for r in records),
    }


def _digest(value: Any) -> str:
    return sha256_hex(json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8"))


@dataclass(frozen=True, slots=True)
class Comparison:
    """A bundle on disk against the recorded cut."""

    name: str
    recorded: dict[str, Any]
    found: dict[str, Any]

    @property
    def same_content(self) -> bool:
        return bool(self.found["content_sha256"] == self.recorded["content_sha256"])

    def render(self) -> str:
        if self.found["sha256"] == self.recorded["sha256"]:
            return f"{self.name}: the recorded cut, byte for byte (sha256 {self.found['sha256']})"
        if self.same_content:
            verdict = "same records as the recorded cut, fetched at another time"
        elif self.found["event_ids_sha256"] == self.recorded["event_ids_sha256"]:
            verdict = "NOT the recorded cut: the same events, but ComCat has changed their records"
        else:
            verdict = "NOT the recorded cut: ComCat now returns a different set of events"
        rows = [
            f"  {label:<9} {d['n_events']} events, {d['n_origin_versions']} origin versions, "
            f"content sha256 {d['content_sha256']}, file sha256 {d['sha256']}"
            for label, d in (("recorded:", self.recorded), ("this one:", self.found))
        ]
        return "\n".join([f"{self.name}: {verdict}", *rows])


def recorded_cut(root: Path, filename: str) -> dict[str, Any]:
    """The tracked description of the original cut."""
    manifest = json.loads((root / MANIFEST).read_text(encoding="utf-8"))
    entry: dict[str, Any] = manifest["files"][filename]
    return entry


def compare(root: Path, filename: str) -> Comparison:
    """The downloaded bundle against the recorded cut."""
    content = downloaded_path(root, filename).read_bytes()
    return Comparison(filename, recorded_cut(root, filename), describe(content))


# ------------------------------------------------------------------------ reading
def command_for(filename: str) -> str:
    """The command that fetches ``filename``."""
    return f"uv run rupture catalog download-history {filename.split('.', maxsplit=1)[0]}"


def bundle_path(root: Path, filename: str) -> Path:
    """Where a bundle lives: a git-ignored folder if it is downloaded, else the fixtures."""
    if filename in DOWNLOADED:
        return root / DIRECTORY / filename
    return root / "data" / "fixtures" / FIXTURE_SUBDIR / filename


def downloaded_path(root: Path, filename: str) -> Path:
    """The bundle's path, or :class:`HistoryNotDownloadedError` naming the command to run."""
    path = bundle_path(root, filename)
    if not path.exists():
        msg = (
            f"{path} is missing. It holds records contributed by regional networks, so it is not "
            f"in the repository. Fetch it with: {command_for(filename)}"
        )
        raise HistoryNotDownloadedError(msg)
    return path


def open_history(
    root: Path,
    filename: str,
    *,
    region_id: str | None = None,
    clock: AvailabilityClock = AvailabilityClock.UPDATED,
) -> ComCatHistorySource:
    """A bundle by name, committed or downloaded."""
    if filename not in DOWNLOADED:
        return ComCatHistorySource.from_fixtures(
            root / "data" / "fixtures", filename, region_id=region_id, clock=clock
        )
    return ComCatHistorySource(
        read_bundle(downloaded_path(root, filename).read_bytes()),
        region_id=region_id,
        notes=f"downloaded {filename}",
        clock=clock,
    )


def require_recorded_cut(root: Path, filename: str) -> None:
    """Refuse a downloaded bundle whose records are not those the manifest describes.

    A committed bundle is pinned by git. This is the same promise for one git does not hold.
    """
    if filename in DOWNLOADED and not (found := compare(root, filename)).same_content:
        raise NotTheRecordedCutError(found.render())


# ------------------------------------------------------------------------ fetching
def notice(root: Path, filename: str) -> str:
    """Source, approximate size and terms, for printing before anything is requested."""
    recorded = recorded_cut(root, filename)
    n = recorded["n_events"]
    return "\n".join(
        [
            f"dataset: {filename}",
            f"source:  {recorded['source_url']}",
            f"size:    about {recorded['response_bytes_total'] / 1e6:.0f} MB before compression, "
            f"in {n} requests at ComCat's rate limit, so at least "
            f"{n * MIN_REQUEST_INTERVAL_S / 60:.0f} minutes; {recorded['size'] / 1e6:.2f} MB kept",
            f"terms:   {recorded['licence']}",
            f"to:      {root / DIRECTORY} (kept out of git; do not commit or republish it)",
        ]
    )


def download(
    root: Path,
    filename: str,
    *,
    fetch: Callable[[str], RawPayload] | None = None,
    say: Callable[[str], None] = print,
) -> Comparison:
    """Fetch one bundle into the ignored folder and compare it with the recorded cut.

    Resumable: each event is kept as it arrives. A bundle that is already there is compared, not
    fetched again. Refuses a ``root`` whose git would track the files.
    """
    path = bundle_path(root, filename)
    cache = root / DIRECTORY / filename.split(".", maxsplit=1)[0]
    require_untracked(path, cache / "event.json")
    say(notice(root, filename))
    if path.exists():
        say(f"already downloaded; to fetch it afresh, delete {path} and {cache}")
    else:
        if filename == CALIFORNIA.filename:
            content, _ = cut_history_slice(CALIFORNIA, cache_dir=cache, fetch=fetch)
        else:
            content, _ = cut_history_bundle(
                coverage_sample_ids(fetch), {}, None, cache_dir=cache, fetch=fetch
            )
        partial = path.with_suffix(".partial")
        partial.parent.mkdir(parents=True, exist_ok=True)
        partial.write_bytes(content)
        partial.replace(path)
    found = compare(root, filename)
    say(found.render())
    return found

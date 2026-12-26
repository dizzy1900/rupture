"""Download a California slice behind the completeness-field checks (network). From the repo root::

    uv run python -m tests.fixtures.completeness.download california-2017
    uv run python -m tests.fixtures.completeness.download ridgecrest-2019

The files go to ``data/raw/completeness/``, which git ignores, and must not be committed: most of
their records were contributed by regional networks, and no redistribution grant was found for
those. ``recorded_cuts.json`` keeps the query, digests and counts of the original cuts.

**california-2017, M >= 0.5.** The committed California slice is cut at M 3.0, above the network's
completeness almost everywhere, so it cannot say where completeness is. 2017 was chosen before any
estimate was made on it, because it is a full year ahead of both the 2019 Ridgecrest sequence and
the 2018-2019 slice.

**ridgecrest-2019, 14 days from 2019-07-04, M >= 1.5.** 2017 has no large earthquake in the box, so
it cannot test the time argument of Mc(x, t). This slice can: it is cut low enough that the
threshold after the M 6.4 and M 7.1 is far above the cut.

ComCat revises records, so a download made today is not the original cut. The command says how it
differs, and the loader labels every catalogue read from it.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from rupture.adapters._files import require_untracked, write_whole
from rupture.adapters._http import FetchError, fetch_bytes
from rupture.domain import sha256_hex

FIXTURE_DIR = Path(__file__).resolve().parent
RAW_DIR = FIXTURE_DIR.parents[2] / "data" / "raw" / "completeness"
RECORDED: dict[str, Any] = json.loads(
    (FIXTURE_DIR / "recorded_cuts.json").read_text(encoding="utf-8")
)
ADAPTER_VERSION = "tests.fixtures.completeness.download"


@dataclass(frozen=True)
class Cut:
    """One original cut, as recorded, and where a local copy of it is looked for."""

    name: str
    file: str
    source_url: str
    retrieved_at: str
    sha256: str
    sha256_uncompressed: str
    sha256_features: str
    size_bytes: int
    size_uncompressed_bytes: int
    event_count: int
    events_by_net: dict[str, int]
    query: dict[str, Any]

    @property
    def path(self) -> Path:
        return RAW_DIR / self.file

    @property
    def retrieval_path(self) -> Path:
        """When, and with what digest, the local copy was downloaded."""
        return RAW_DIR / f"{self.file}.retrieval.json"

    @property
    def command(self) -> str:
        return f"uv run python -m tests.fixtures.completeness.download {self.name}"


CUTS = {name: Cut(name=name, **record) for name, record in RECORDED["cuts"].items()}


def features_digest(payload: bytes) -> str:
    """Digest of the records alone, without the response's own time stamp."""
    features = json.loads(payload)["features"]
    text = json.dumps(features, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def comparison(cut: Cut, payload: bytes) -> str:
    """How ``payload`` stands to the original cut, with both digests and both counts."""
    digest, records = sha256_hex(payload), features_digest(payload)
    count = len(json.loads(payload)["features"])
    if digest == cut.sha256_uncompressed:
        return f"{cut.name}: the original cut, byte for byte ({count} events, sha256 {digest})"
    verdict = (
        "every record equals the original's; only the response header differs"
        if records == cut.sha256_features
        else "ComCat has revised, added or removed records since"
    )
    return (
        f"{cut.name}: NOT the original cut: {verdict}\n"
        f"  events:         original {cut.event_count}, this copy {count}\n"
        f"  sha256:         original {cut.sha256_uncompressed}, this copy {digest}\n"
        f"  records sha256: original {cut.sha256_features}, this copy {records}"
    )


def _say(text: str) -> None:
    print(text, flush=True)  # noqa: T201


def download(cut: Cut) -> Path:
    """Fetch ``cut`` again into the git-ignored folder, or raise and leave nothing new there."""
    if cut.path.exists() and sha256_hex(cut.path.read_bytes()) == cut.sha256:
        _say(f"{cut.path} is the original cut, which cannot be downloaded again; left as it is")
        return cut.path
    require_untracked(cut.path, cut.retrieval_path)
    _say(
        f"source:      {cut.source_url}\n"
        f"size:        about {cut.size_uncompressed_bytes / 1e6:.1f} MB to download, "
        f"{cut.size_bytes / 1e6:.1f} MB stored\n"
        f"destination: {cut.path}\n"
        f"terms:       {RECORDED['licence']}"
    )
    got = fetch_bytes(cut.source_url)
    if got.status_code != 200:
        msg = f"GET {cut.source_url} -> HTTP {got.status_code}"
        raise FetchError(msg)
    if not json.loads(got.content).get("features"):
        msg = f"GET {cut.source_url} returned no events"
        raise FetchError(msg)
    packed = gzip.compress(got.content, compresslevel=9, mtime=0)
    retrieval = {
        "source_url": cut.source_url,
        "retrieved_at": got.retrieved_at.isoformat(),
        "sha256": sha256_hex(packed),
        "licence": RECORDED["licence"],
        "adapter_version": ADAPTER_VERSION,
    }
    write_whole(cut.path, packed)
    write_whole(cut.retrieval_path, (json.dumps(retrieval, indent=2) + "\n").encode("utf-8"))
    _say(comparison(cut, got.content))
    return cut.path


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in CUTS:
        sys.exit(f"usage: python -m tests.fixtures.completeness.download {{{'|'.join(CUTS)}}}")
    download(CUTS[sys.argv[1]])

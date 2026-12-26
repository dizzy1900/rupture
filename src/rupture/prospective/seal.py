"""RFC 3161 timestamps through ``openssl``. Nothing here is called by the dry run.

``stamp`` sends one 32-byte digest to the authority named in the registration and nothing else.
It has been exercised only against a throwaway local authority; no request has ever been sent to
a real one.
"""

from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import requests

from rupture.prospective import verifier as v
from rupture.prospective.files import sync, write_new

Post = Callable[[str, bytes], bytes]


def post(url: str, query: bytes) -> bytes:  # pragma: no cover - the only network call
    headers = {"Content-Type": "application/timestamp-query", "User-Agent": "python-requests"}
    got = requests.post(url, data=query, headers=headers, timeout=60)
    got.raise_for_status()
    return got.content


def expires(*certificates: Path) -> datetime:
    """The earliest expiry among the authority's certificates, to state at registration."""
    ends = []
    for path in certificates:
        cmd = ["openssl", "x509", "-in", str(path), "-noout", "-enddate"]
        text = subprocess.run(cmd, capture_output=True, check=True, text=True).stdout
        when = re.sub(r"\s+", " ", text.strip().removeprefix("notAfter=").removesuffix(" GMT"))
        ends.append(datetime.strptime(when, "%b %d %H:%M:%S %Y").replace(tzinfo=UTC))
    return min(ends)


def stamp_missing(root: Path, entries: list[v.Entry], url: str, send: Post = post) -> list[int]:
    """Stamp every entry that has no token, newest first because a forecast cannot wait."""
    bare = [e for e in entries if not (root / "witness" / f"{e.seq:06d}.tsr").exists()]
    for e in reversed(bare):
        stamp(root, e, url, send)
    return [e.seq for e in bare]


def stamp(root: Path, entry: v.Entry, url: str, send: Post = post) -> datetime:
    """Obtain, check and store a token for ``entry``; raise if it does not verify.

    It gets its name only once it is whole and verified, so what bears that name needs no retry.
    """
    query = subprocess.run(
        ["openssl", "ts", "-query", "-digest", entry.digest, "-sha256", "-cert"],
        capture_output=True, check=True,
    ).stdout  # fmt: skip
    token = root / "witness" / f"{entry.seq:06d}.tsr"
    if token.exists():
        msg = f"entry {entry.seq} already has a token"
        raise FileExistsError(msg)
    part = token.with_suffix(".part")
    part.unlink(missing_ok=True)  # left by an attempt that was killed
    write_new(part, send(url, query))
    try:
        got, why = v.token_time(
            entry.digest, part, root / "witness" / "tsa-ca.pem", root / "witness" / "tsa.crt"
        )
        if got is None:
            raise RuntimeError(why)
        os.link(part, token)  # unlike a rename, it fails if a token has appeared meanwhile
        sync(token.parent)
    finally:
        part.unlink()
    return got

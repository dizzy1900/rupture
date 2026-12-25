"""RFC 3161 timestamps through ``openssl``. Nothing here is called by the dry run.

``stamp`` sends one 32-byte digest to the authority named in the registration and nothing else.
It has been exercised only against a throwaway local authority; no request has ever been sent to
a real one.
"""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import requests

from rupture.prospective import verifier as v

Post = Callable[[str, bytes], bytes]


def post(url: str, query: bytes) -> bytes:  # pragma: no cover - the only network call
    headers = {"Content-Type": "application/timestamp-query", "User-Agent": "python-requests"}
    got = requests.post(url, data=query, headers=headers, timeout=60)
    got.raise_for_status()
    return got.content


def stamp(root: Path, entry: v.Entry, url: str, send: Post = post) -> datetime:
    """Obtain, check and store a token for ``entry``; raise if it does not verify."""
    query = subprocess.run(
        ["openssl", "ts", "-query", "-digest", entry.digest, "-sha256", "-cert"],
        capture_output=True, check=True,
    ).stdout  # fmt: skip
    token = root / "witness" / f"{entry.seq:06d}.tsr"
    if token.exists():
        msg = f"entry {entry.seq} already has a token"
        raise FileExistsError(msg)
    token.write_bytes(send(url, query))
    got, why = v.token_time(
        entry.digest, token, root / "witness" / "tsa-ca.pem", root / "witness" / "tsa.crt"
    )
    if got is None:
        token.unlink()
        raise RuntimeError(why)
    return got

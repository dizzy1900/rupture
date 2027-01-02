"""Check a prospective ledger from its files. Standard library only; nothing else to install.

    python3 verifier.py LEDGER_DIR --tsa-ca ca.pem --public-log listing.jsonl
                        [--scoring-catalog REGION=comcat.geojson] [--openssl PATH]

RESEARCH, NOT AN ALERT. The forecasts in a ledger are research records and must not be used to
decide anything about safety.

RUN THE COPY FROM THE RUPTURE REPOSITORY, at the commit the registration names. The ledger holds
a copy too (``rule-c01.py.txt``, one per cohort) as a record of what was registered. Do not run
that one: it is the operator's file, and a rigged copy would vouch for itself.

This one file is the definition of the ledger's rules: the hash chain, the slot statuses, the
score and the decision. Its sha256 is written into the registration. A ledger registered with
any other rule is reported as a problem and gets no verdict.

What it can establish from the files alone: the files agree with each other, which slots are
missing, and what every score is, given the scoring catalogues in the ledger.

What needs something the checker brings:

* ``--tsa-ca``: the timestamp authority's certificate, fetched from the authority. The operator
  chose the authority, and a private one can sign any time it likes.
* ``--public-log``: a listing of the public log, from the checker's own reading. Without it nothing
  shows that an entry was public before its window opened, or that no other version was sealed.
* ``--scoring-catalog``: the checker's own ComCat download. Without it the earthquakes that decide
  a claim are the operator's word.

Without the first two every slot is ``unconfirmed`` and no claim can succeed.

Exit status: 0 when the files hold together, 1 when they do not, 2 when something you gave it (a
path, a listing, a catalogue) cannot be used. Read the page for the verdict; 0 is not "supported".

Needs Python 3.9 or later. Timestamps need OpenSSL; the LibreSSL that macOS ships as
``/usr/bin/openssl`` refuses valid tokens.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import zlib
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from itertools import combinations
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlsplit

UTC = timezone.utc  # noqa: UP017 - datetime.UTC needs Python 3.11 and stock macOS has 3.9
FORMAT = "rupture-ledger/1"
NOTICE = "Research record. Not an alert and not advice. Do not use it for safety decisions."
GENESIS = "0" * 64
KINDS = {  # what the body of each kind of entry must hold
    "registration": ("claims", "cohort", "mode", "models", "n_slots", "regions", "t0"),
    "issue": ("cohort", "forecasts", "inputs", "slot", "snapshot_time"),
    "gap": ("cohort", "reason", "slot"),
    "score": ("catalogs", "cohort", "not_reproduced", "reproduction_checked", "slot"),
    "closure": ("cohort", "reason"),
}
ALSO = {"issue": ("window_end", "window_start")}  # what it may hold besides
REGISTRATION = (  # besides the fields above and the terms
    "code_commit", "container_digest", "public_log_identity", "stop_before_look", "tsa_ca_sha256",
    "tsa_expires", "tsa_url", "verifier_sha256",
)  # fmt: skip
ENTRY = ("body", "clock", "format", "kind", "notice", "prev", "research_only", "seq")
CLOCK = ("operator_time", "warning")
PAYLOAD = ("bytes", "path", "sha256")
READ = (*PAYLOAD, "days_late", "fetched_at", "query")  # a payload that was read from ComCat
# The terms of every cohort. A registration repeats them so that it can be read alone; one that
# states any other value gets no verdict. To change a term, change this file: that changes its
# hash, which is what a cohort registers.
TERMS: dict[str, float] = {
    "alpha_total": 0.05,  # chance of a false claim, shared by every cohort the ledger ever holds
    "step_days": 30,
    "min_notice_days": 14,  # from registration to the first window
    "max_snapshot_age_hours": 6.5,  # from reading the input to the window
    "score_lag_days": 90,  # from the end of a window to its score
    "score_grace_days": 30,  # a later score forfeits the slot
    "missed_unit_charge": 2.0,  # nats of evidence that a forfeited region-month costs
    "uniform_share": 0.001,  # of every forecast, spread evenly so that no cell is zero
    "cell_size_deg": 0.1,  # smaller cells would pay for knowing how places are rounded
    "strict_floor": 4.08,  # Mw from which mb and Ms are both converted; see ``check_registration``
    "max_claim_units": 108,  # region-months in a claim; with thousands any tiny difference wins
    "win_margin": 1e-5,  # nats; less than this is the rounding of the sealed digits
}
MOST_SLOTS = 600  # almost fifty years
MOST_CLAIMS = 100  # and models
MOST_REGIONS = 20
MOST_CELLS = 500_000  # all of Asia has fewer
# What a stop before the registered look reads as. The registration chooses; the first is the rule
# when it says nothing.
STOPS = ("undecided", "not supported")
# sha256 of each rule that a tagged Rupture release has published, and the release. A file cannot
# hold its own hash, so this one is recognised by comparing itself with the registration.
EARLIER_RULES: dict[str, str] = {}
CLOCK_SKEW = timedelta(minutes=5)  # between the operator's clock and the authority's
MAX_PAYLOAD = 1 << 28  # bytes after decompression; a small file can unpack to any size
MAX_WORK = 5_000_000  # cells in a region's bounding box, times the corners of its polygon
MAX_CORNERS = 1000  # of a polygon
MODES = ("prospective", "dry-run")

# Slot statuses. Only the first two count towards a claim; the second exists only in a dry run.
ON_TIME = "on_time"
DRY_RUN = "dry_run"
PENDING = "pending"
MISSING = "missing"
LATE = "late"
UNWITNESSED = "unwitnessed"
UNCONFIRMED = "unconfirmed"
UNPUBLISHED = "unpublished"
NOT_UNIQUE = "not_unique"
STALE = "stale_snapshot"
INCONSISTENT = "inconsistent_times"
UNREGISTERED = "registered_too_late"
COUNTED = (ON_TIME, DRY_RUN)
CANNOT_TELL = (
    "Whether a claim had been lost before the fault cannot be told from these files. Compare an "
    "earlier copy of the ledger."
)
NO_PROOF = "the score has no proof of time"
NO_FORECAST = "no forecast was sealed for this slot"


class LedgerError(ValueError):
    """The files contradict each other or break the format."""


# --------------------------------------------------------------------------- bytes and times
def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(obj: Any) -> bytes:
    """The one serialisation that is hashed: sorted keys, no spaces, UTF-8, no NaN."""
    text = json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )
    return text.encode("utf-8")


def load_json(data: str | bytes) -> Any:
    """``json.loads``, with an error like any other for a document nested too deeply to read."""
    try:
        return json.loads(data)
    except RecursionError as exc:
        msg = "it is nested too deeply"
        raise LedgerError(msg) from exc


_TIME = re.compile(
    r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(:\d\d(\.\d{1,9})?)?([Zz]|[+-]\d\d:\d\d)?", re.ASCII
)


def when(text: str) -> datetime:
    """An ISO 8601 time with its zone, in the one form that every Python reads alike."""
    if not isinstance(text, str) or _TIME.fullmatch(text) is None:
        msg = f"not a time with its zone: {one_line(text, 60)}"
        raise LedgerError(msg)
    text = re.sub(r"\.\d+", lambda m: f"{m[0]:0<7}"[:7], text)  # microseconds, cut off
    t = datetime.fromisoformat(text[:-1] + "+00:00" if text[-1:] in ("Z", "z") else text)
    if t.tzinfo is None:
        msg = f"timestamp without a timezone: {text}"
        raise LedgerError(msg)
    return t.astimezone(UTC)


def iso(t: datetime) -> str:
    return t.astimezone(UTC).isoformat()


def read_payload(root: Path, ref: Mapping[str, Any]) -> bytes:
    """Decompress a payload and refuse it unless it hashes to what the chain recorded."""
    try:
        path = (root / str(ref["path"])).resolve()
        inside = path.is_relative_to(root.resolve())
        if inside and not path.is_file():
            msg = f"payload {ref['path']} cannot be read: not a file"
            raise LedgerError(msg)
        if inside:
            with gzip.open(path) as f:
                data = f.read(MAX_PAYLOAD + 1)
    except LedgerError:
        raise
    except (OSError, EOFError, ValueError, RuntimeError, zlib.error) as exc:  # a loop of links
        msg = f"payload {ref['path']} cannot be read: {exc}"
        raise LedgerError(msg) from exc
    if not inside:
        msg = f"payload path leaves the ledger: {ref['path']}"
        raise LedgerError(msg)
    if len(data) > MAX_PAYLOAD:
        msg = f"payload {ref['path']} unpacks to more than {MAX_PAYLOAD} bytes"
        raise LedgerError(msg)
    if sha256(data) != ref["sha256"]:
        msg = f"payload {ref['path']} does not match the sha256 in the chain"
        raise LedgerError(msg)
    return data


# --------------------------------------------------------------------------- the chain
@dataclass(frozen=True)
class Entry:
    seq: int
    kind: str
    body: Mapping[str, Any]
    digest: str
    path: Path


def chain_files(root: Path) -> list[Path]:
    """What lies in ``chain/`` as an entry would. Hidden files are left by other programs."""
    return sorted(p for p in (root / "chain").glob("*.json") if not p.name.startswith("."))


def file_bytes(path: Path) -> bytes:
    """A dead link, a directory or a locked file is a fault of the ledger, not of the reading."""
    try:
        if path.is_file() and path.stat().st_size <= MAX_PAYLOAD:  # a pipe is never waited for
            return path.read_bytes()
    except (OSError, RuntimeError) as exc:
        msg = f"cannot be read: {type(exc).__name__}"
        raise LedgerError(msg) from exc
    msg = "cannot be read: not a file, or too large"
    raise LedgerError(msg)


def file_hash(path: Path) -> str:
    """The sha256, or a text that no hash equals."""
    try:
        return sha256(file_bytes(path))
    except LedgerError as exc:
        return str(exc)


def _shape(doc: Mapping[str, Any], name: str) -> list[str]:
    """Fields that an entry has no place for, and tables that are none."""
    out = []
    clock = doc.get("clock")
    if set(doc) - set(ENTRY) or not isinstance(clock, dict) or set(clock) - set(CLOCK):
        out.append(f"{name}: the entry has no place for other fields")
    if doc.get("kind") == "registration":
        for k in ("models", "regions"):
            table = doc["body"].get(k)
            if not isinstance(table, dict) or not all(isinstance(x, dict) for x in table.values()):
                out.append(f"{name}: {k} is not a table")
    return out


def _entry(path: Path, i: int, prev: str) -> tuple[Entry | None, list[str]]:
    """Entry ``i`` and its faults of form. ``None`` when it cannot be read at all."""
    try:
        raw = file_bytes(path)
    except LedgerError as exc:
        return None, [f"{path.name}: {exc}"]
    try:
        doc = load_json(raw)
        unchanged = canonical(doc) == raw
    except (ValueError, RecursionError) as exc:
        return None, [f"{path.name}: not JSON ({exc})"]
    if not isinstance(doc, dict) or not isinstance(doc.get("body"), dict):
        return None, [f"{path.name}: not a ledger entry"]
    kind, out = str(doc.get("kind")), []
    if doc.get("seq") != i:
        out.append(f"{path.name}: expected entry {i}; an entry was removed or renamed")
    if not unchanged:
        out.append(f"{path.name}: bytes are not in canonical form")
    if doc.get("prev") != prev:
        out.append(f"{path.name}: does not follow the entry before it (hash chain broken)")
    if doc.get("format") != FORMAT or kind not in KINDS:
        out.append(f"{path.name}: unknown format or kind")
    if absent := [k for k in KINDS.get(kind, ()) if k not in doc["body"]]:
        out.append(f"{path.name}: the entry lacks {', '.join(absent)}")
    if doc.get("notice") != NOTICE or doc.get("research_only") is not True:
        out.append(f"{path.name}: the research-only notice is missing")
    out += _shape(doc, path.name)
    return Entry(i, kind, doc["body"], sha256(raw), path), out


def read_chain(root: Path, before: int | None = None) -> tuple[list[Entry], list[str]]:
    """Every entry in order (or those before entry ``before``), and how the chain is broken.

    Entry i is the file named i. Any other file in ``chain/`` is a fault, unless it is a copy of an
    entry; a reading that stops at ``before`` leaves those files to the shortened page.
    """
    entries: list[Entry] = []
    problems: list[str] = []
    files = {p.name: p for p in chain_files(root)}
    i, prev, unread = 1, GENESIS, False
    while not unread and (before is None or i < before) and f"{i:06d}.json" in files:
        e, faults = _entry(files.pop(f"{i:06d}.json"), i, prev)
        problems += faults
        if e is None:
            unread = True
        else:
            entries.append(e)
            i, prev = i + 1, e.digest
    if before is None or i < before:
        digests = {e.digest for e in entries}
        others = [p for p in files.values() if file_hash(p) not in digests]
        for p in others[:5] if not unread else ():
            why = f"{one_line(p.name, 60)}: expected entry {i}; an entry was removed or renamed"
            problems.append(f"{why}, or this file is no entry")
            problems += [x for x in _entry(p, i, prev)[1] if "not JSON" in x or "cannot be" in x]
        if others and (unread or len(others) > 5):
            problems.append(f"{len(others)} files in chain/ could not be read as entries")
    if not entries:
        problems.append("the ledger has no entries")
    return entries, problems


def disclosed(root: Path) -> tuple[list[Entry], dict[str, str]]:
    """The entries that count as disclosed, and the other files in ``chain/``: name to sha256.

    Disclosed means: in the unbroken run from entry 1, each without a fault of form. An entry holds
    the hash of the one before it, so a version made earlier for the same place cannot be put in
    later; lying in the directory is not enough. A copy of a disclosed entry is not listed.
    """
    run: list[Entry] = []
    files = {p.name: p for p in chain_files(root)}
    while (path := files.get(f"{len(run) + 1:06d}.json")) is not None:
        e, faults = _entry(path, len(run) + 1, run[-1].digest if run else GENESIS)
        if e is None or faults:
            break
        run.append(e)
    known = {e.digest for e in run}
    rest = {name: file_hash(p) for name, p in files.items()}
    return run, {name: d for name, d in rest.items() if d not in known}


def payload_refs(body: Any) -> list[Mapping[str, Any]]:
    """Every payload that the body of an entry names, wherever it stands in it."""
    out, todo = [], [body]
    while todo:
        node = todo.pop()
        if isinstance(node, Mapping):
            if "sha256" in node and "path" in node:
                out.append(node)
            else:
                todo += node.values()
        elif isinstance(node, list):
            todo += node
    return out


def unknown_fields(e: Entry, reg: Mapping[str, Any]) -> list[str]:
    """What an entry holds that its kind or its registration has no place for."""
    out = sorted(set(e.body) - {*KINDS[e.kind], *ALSO.get(e.kind, ())})
    named: dict[str, tuple[Any, Sequence[str]]] = {}  # where a payload may stand, and its fields
    regions = reg.get("regions") or {}
    for part in ("inputs", "catalogs"):
        if isinstance(e.body.get(part), dict):
            named.update((f"{part}/{r}", (x, READ)) for r, x in e.body[part].items())
    if isinstance(e.body.get("forecasts"), dict):
        for r, per_model in e.body["forecasts"].items():
            for m, x in per_model.items() if isinstance(per_model, dict) else ():
                named[f"forecasts/{r}/{m}"] = (x, (*PAYLOAD, "failed"))
                if (reg.get("models") or {}).get(m, {}).get("type", "tempered") == "tempered":
                    out.append(f"a forecast of {m}")
            if r not in regions:
                out.append(f"a forecast for {r}")
    for where, (ref, fields) in named.items():
        if where.split("/")[1] not in regions:
            out.append(where)
        if not isinstance(ref, dict):
            out.append(f"{where} as a {type(ref).__name__}")
            continue
        out += [f"{where}/{k}" for k in sorted(set(ref) - set(fields))]
        out += [f"{where}/{k} as a table or list" for k in ref if isinstance(ref[k], (dict, list))]
    return list(dict.fromkeys(out + _odd_values(e, reg)))


def _odd_values(e: Entry, reg: Mapping[str, Any]) -> list[str]:
    """Simple fields that hold something else, where another version could be noted down."""
    b, k = e.body, e.body.get("slot")
    good: dict[str, Callable[[Any], bool]] = {
        "reason": lambda x: isinstance(x, str),
        "reproduction_checked": lambda x: isinstance(x, bool),
        "not_reproduced": lambda x: isinstance(x, list) and all(isinstance(y, str) for y in x),
        "snapshot_time": lambda x: isinstance(x, str) and _TIME.fullmatch(x) is not None,
        "inputs": lambda x: isinstance(x, dict),
        "catalogs": lambda x: isinstance(x, dict),
        "forecasts": lambda x: isinstance(x, dict) and all(isinstance(y, dict) for y in x.values()),
    }
    out = [f"this value of {f}" for f, ok in good.items() if f in b and not ok(b[f])]
    if "window_start" in b or "window_end" in b:
        slots = [] if size_fault(reg) else calendar(reg)
        want = {}
        if type(k) is int and 0 <= k < len(slots):
            want = {"window_start": iso(slots[k].start), "window_end": iso(slots[k].end)}
        out += [
            f"this value of {f}"
            for f in ("window_start", "window_end")
            if f in b and b[f] != want.get(f)
        ]
    return out


def rule_file(cohort: int) -> str:
    """Where a cohort's registered rule is kept. A record, not a program for checkers to run."""
    return f"rule-c{cohort:02d}.py.txt"


# --------------------------------------------------------------------------- calendar
@dataclass(frozen=True)
class Slot:
    index: int
    start: datetime
    end: datetime


def size_fault(reg: Mapping[str, Any]) -> str | None:
    """Checked before anything is laid out, which a huge number would make endless."""
    for c in reg["claims"]:
        for what, names in (("region", c["regions"]), ("control", c["controls"])):
            if len(set(names)) != len(names):
                return f"a claim names a {what} twice"
    for what, most in (("regions", MOST_REGIONS), ("models", MOST_CLAIMS)):
        if len(reg[what]) > most:
            return f"it has more than {most} {what}"
    if len(reg["claims"]) > MOST_CLAIMS:
        return f"it has more than {MOST_CLAIMS} claims"
    if reg["step_days"] != TERMS["step_days"]:
        return f"step_days is {reg['step_days']}, but the rule says {TERMS['step_days']}"
    if type(reg["n_slots"]) is not int or not 0 < reg["n_slots"] <= MOST_SLOTS:
        return f"n_slots is {reg['n_slots']}, but the rule allows 1 to {MOST_SLOTS}"
    return None


def calendar(reg: Mapping[str, Any]) -> list[Slot]:
    t0, step = when(reg["t0"]), timedelta(days=int(reg["step_days"]))
    return [Slot(k, t0 + k * step, t0 + (k + 1) * step) for k in range(int(reg["n_slots"]))]


# --------------------------------------------------------------------------- time evidence
def _run(*cmd: str) -> tuple[bool, str]:
    """A command that is given nothing to wait for."""
    try:
        done = subprocess.run(
            cmd, capture_output=True, text=True, errors="replace", check=False, timeout=60,
            stdin=subprocess.DEVNULL,
        )  # fmt: skip
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, type(exc).__name__
    return done.returncode == 0, done.stdout + done.stderr


def _is_file(path: Path) -> bool:
    try:
        file_bytes(path)
    except LedgerError:
        return False
    return True


def token_time(
    digest: str, token: Path, ca: Path, untrusted: Path | None, openssl: str | None = None
) -> tuple[datetime | None, str]:
    """Time in an RFC 3161 token over ``digest``, or ``None`` and the reason it does not count.

    Only the signed part of the authority's reply is printed and read (``-token_out``). The rest
    is a status text that nobody signs, and anyone could write a false "Time stamp:" in it.

    The certificates are checked as of the token's own time, so a token outlives the certificate
    that signed it. The price is that a signing key stolen after it expired could backdate.
    """
    exe = openssl or shutil.which("openssl")
    if exe is None:
        return None, "openssl is not installed, so no timestamp can be checked"
    if not _is_file(token):
        return None, "no timestamp token"
    if not _is_file(ca):
        return None, "no authority certificate"
    text = _run(exe, "ts", "-reply", "-in", str(token), "-token_out", "-text")[1]
    clock = r"Time stamp:\s*(\w{3})\s+(\d+) (\d\d):(\d\d):(\d\d)(?:\.\d+)? (\d{4}) GMT"
    m = re.search(clock, text)
    if m is None:
        return None, "the timestamp token does not verify: no time can be read from it"
    month = "JanFebMarAprMayJunJulAugSepOctNovDec".index(m[1]) // 3 + 1
    t = datetime(int(m[6]), month, int(m[2]), int(m[3]), int(m[4]), int(m[5]), tzinfo=UTC)
    cmd = [exe, "ts", "-verify", "-digest", digest, "-in", str(token), "-CAfile", str(ca)]
    cmd += ["-attime", str(int(t.timestamp()))]
    if untrusted is not None and _is_file(untrusted):
        cmd += ["-untrusted", str(untrusted)]
    good, said = _run(*cmd)
    if not good or "Verification: OK" not in said:
        name = _run(exe, "version")[1]
        hint = "; this is LibreSSL, use OpenSSL (--openssl)" if name.startswith("LibreSSL") else ""
        return None, f"the timestamp token does not verify for this entry{hint}"
    return t, "ok"


def certificate_facts(path: Path, openssl: str | None = None) -> str:
    """Hash, name and expiry of a certificate file. Anyone can choose the name, not the hash."""
    if not _is_file(path):
        return "no certificate file"
    exe, text = openssl or shutil.which("openssl"), ""
    if exe is not None:
        text = _run(exe, "x509", "-in", str(path), "-noout", "-subject", "-enddate")[1]
    facts = "; ".join(text.split("\n")[:2])
    return f"sha256 `{sha256(path.read_bytes())}` ({code(facts) if facts else 'unread'})"


def read_public_log(path: Path) -> list[tuple[str, datetime]]:
    """One JSON object per line: ``{"digest": "<sha256>", "logged_at": <time>}``.

    The time is ISO 8601 with a zone, or whole Unix seconds as the log itself states them.

    It must hold EVERY entry logged under the identity named in the registration, and it must come
    from the checker's own reading of the public log, never from the ledger's operator.

    ``logged_at`` is the inclusion time signed by the log (Rekor v1 ``integratedTime``). Rekor v2
    signs none and reports 0; use the time at which the observer first held a checkpoint that
    covers the entry. The time inside a Sigstore bundle's RFC 3161 token will not do: it dates
    the signature, which could have been kept back.
    """
    out = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError) as exc:
        msg = f"the listing cannot be read: {exc}"
        raise LedgerError(msg) from exc
    for i, line in enumerate(lines, start=1):
        if line.strip():
            try:
                row = load_json(line)
                digest, t = str(row["digest"]), log_time(row["logged_at"])
            except (LookupError, TypeError, ValueError, ArithmeticError, OSError) as exc:
                msg = f"line {i} of the listing cannot be read: {type(exc).__name__}: {exc}"
                raise LedgerError(msg) from exc
            if t.year < 2000:  # integratedTime 0, which would pass as "before every window"
                msg = f"the listing gives no time for {digest}: the log did not state one"
                raise LedgerError(msg)
            digest = digest.removeprefix("sha256:").lower()
            if re.fullmatch(r"[0-9a-f]{64}", digest) is None:  # it would pass for a hidden entry
                msg = f"line {i} of the listing: {digest!r} is not a sha256"
                raise LedgerError(msg)
            out.append((digest, t))
    return sorted(out, key=lambda r: r[1])


def log_time(value: Any) -> datetime:
    """Unix seconds (a number, or digits in a string as protobuf JSON writes them) or ISO text."""
    if isinstance(value, str) and not value.isdigit():
        return when(value)
    if isinstance(value, (int, str)) and not isinstance(value, bool):
        return datetime.fromtimestamp(int(value), tz=UTC)
    msg = f"{value!r} is neither an ISO time nor whole Unix seconds"
    raise LedgerError(msg)


# --------------------------------------------------------------------------- grids
@dataclass(frozen=True)
class Grid:
    header: Mapping[str, Any]
    cells: tuple[tuple[float, float], ...]
    rates: tuple[tuple[float, ...], ...]

    def total(self) -> float:
        return math.fsum(math.fsum(r) for r in self.rates)


def cells_sha256(cells: Iterable[tuple[float, float]]) -> str:
    return sha256("\n".join(f"{lon:.6f},{lat:.6f}" for lon, lat in cells).encode())


def parse_grid(data: bytes) -> Grid:
    """First line a JSON header, then one row per cell, named by its lower-left corner.

    A row is ``lon,lat,rate,rate,...``. When the header carries ``magnitude_shares`` the forecast
    has the same magnitude distribution everywhere; a row is then ``lon,lat,total`` and each rate
    is the total times the share.
    """
    lines = data.decode("utf-8").splitlines()
    header = load_json(lines[0])
    if header.get("notice") != NOTICE:
        msg = "a forecast grid lacks the research-only notice"
        raise LedgerError(msg)
    cells, rates = [], []
    shares = header.get("magnitude_shares")
    if shares and len(shares) != len(header["magnitude_edges"]):
        msg = "a forecast grid has the wrong number of magnitude shares"
        raise LedgerError(msg)
    width = 1 if shares else len(header["magnitude_edges"])
    for line in lines[1:]:
        v = [float(x) for x in line.split(",")]
        if len(v) != width + 2:
            msg = "a forecast grid row has the wrong number of columns"
            raise LedgerError(msg)
        row = tuple(v[2] * x for x in shares) if shares else tuple(v[2:])
        if not all(math.isfinite(x) and x > 0.0 for x in (*v[2:], *(shares or ()), *row)):
            msg = "a forecast grid holds a zero, negative or non-finite rate"
            raise LedgerError(msg)
        cells.append((v[0], v[1]))
        rates.append(row)
    return Grid(header, tuple(cells), tuple(rates))


def side(x: float, y: float, ring: Sequence[Sequence[float]]) -> int:
    """1 when a point is inside a polygon, -1 outside, 0 within a millionth of a degree of it."""
    odd = False
    for (x1, y1), (x2, y2) in zip(ring, [*ring[1:], ring[0]]):  # noqa: B905 - Python 3.9
        dx, dy = x2 - x1, y2 - y1
        long = dx * dx + dy * dy
        s = 0.0 if long == 0 else min(1.0, max(0.0, ((x - x1) * dx + (y - y1) * dy) / long))
        if math.hypot(x - x1 - s * dx, y - y1 - s * dy) < 1e-6:
            return 0
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * dx / dy:
            odd = not odd
    return 1 if odd else -1


def outline(ring: Sequence[Sequence[float]], dh: float) -> tuple[float, float, int, int]:
    """Lower-left corner of the lattice over a polygon, and its columns and rows of cells."""
    (w, e), (s, n) = ((min(c), max(c)) for c in zip(*ring))  # noqa: B905 - Python 3.9
    lon0, lat0 = (math.floor(c / dh + 1e-9) * dh for c in (w, s))
    return lon0, lat0, math.ceil((e - lon0) / dh - 1e-9), math.ceil((n - lat0) / dh - 1e-9)


def query_box(ring: Sequence[Sequence[float]], dh: float) -> tuple[float, float, float, float]:
    """West, south, east and north limits that hold every cell WHOLE, not only the polygon.

    A cell belongs to the region by its centre, so its outer part may lie outside the polygon. If
    nobody asked for the earthquakes there, a forecast that knew it would win for that alone.
    """
    lon0, lat0, nx, ny = outline(ring, dh)
    return (
        max(-180.0, lon0),
        max(-90.0, lat0),
        min(180.0, lon0 + nx * dh),
        min(90.0, lat0 + ny * dh),
    )


def asked_box(ring: Sequence[Sequence[float]], dh: float) -> tuple[float, float, float, float]:
    """The same limits for a URL: rounded outwards to four decimals."""
    w, s, e, n = query_box(ring, dh)
    return (
        math.floor(w * 1e4 + 1e-3) / 1e4,
        math.floor(s * 1e4 + 1e-3) / 1e4,
        math.ceil(e * 1e4 - 1e-3) / 1e4,
        math.ceil(n * 1e4 - 1e-3) / 1e4,
    )


def _touch(a: Sequence[float], b: Sequence[float], c: Sequence[float], d: Sequence[float]) -> bool:
    """Whether the segments ab and cd have a point in common."""

    def turn(p: Sequence[float], q: Sequence[float], r: Sequence[float]) -> int:
        x = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        return (x > 1e-12) - (x < -1e-12)

    if any(max(a[k], b[k]) < min(c[k], d[k]) or max(c[k], d[k]) < min(a[k], b[k]) for k in (0, 1)):
        return False
    return turn(a, b, c) * turn(a, b, d) <= 0 and turn(c, d, a) * turn(c, d, b) <= 0


def polygon_faults(ring: Sequence[Sequence[float]]) -> list[str]:
    """Why a polygon does not outline one piece of ground once."""
    pts = [tuple(p) for p in ring]
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts.pop()
    if not 3 <= len(pts) <= MAX_CORNERS:
        return [f"the polygon does not have 3 to {MAX_CORNERS} corners"]
    if not all(-180.0 <= x <= 180.0 and -90.0 <= y <= 90.0 for x, y in pts):  # NaN fails too
        return ["a corner of the polygon is outside longitude -180 to 180 or latitude -90 to 90"]
    if len(set(pts)) != len(pts):
        return ["the polygon has the same corner twice"]
    n = len(pts)
    x0, y0 = pts[0]
    area = math.fsum(
        (pts[k - 1][0] - x0) * (pts[k][1] - y0) - (pts[k][0] - x0) * (pts[k - 1][1] - y0)
        for k in range(n)
    )
    if abs(area) < 1e-9:
        return ["the polygon encloses no area"]
    for k in range(n):
        for m in range(k + 2, n + min(k - 1, 0)):
            if _touch(pts[k], pts[(k + 1) % n], pts[m], pts[(m + 1) % n]):
                return ["the polygon crosses or touches itself"]
    return []


def region_faults(spec: Mapping[str, Any]) -> list[str]:
    """What is wrong with a registered region before any cell of it is looked at."""
    region = spec["region"]
    same = {
        "cell_size_deg": "cell_size_deg", "depth_max_km": "depth_max_km",
        "depth_min_km": "depth_min_km", "magnitude_policy": "magnitude_policy",
        "magnitude_width": "magnitude_bin_width",
    }  # fmt: skip
    out = [f"{k} is not the region's own" for k, own in same.items() if spec[k] != region[own]]
    edges, width, first = (
        spec["magnitude_edges"],
        spec["magnitude_width"],
        region["target_min_magnitude"],
    )
    if not (
        width > 0
        and edges
        and all(abs(m - first - j * width) < 1e-6 for j, m in enumerate(edges))
        and edges[-1] - 1e-6 <= region["magnitude_max"] < edges[-1] + width + 1e-6
    ):
        out.append("the magnitude bins do not run in equal steps from the threshold to the top")
    dh, ring = spec["cell_size_deg"], region["polygon"]
    if wrong := polygon_faults(ring):
        return out + wrong
    if not dh > 0:
        return [*out, "the cell size is not positive"]
    wide, high = (max(c) - min(c) for c in zip(*ring))  # noqa: B905 - Python 3.9
    if (wide / dh + 1) * (high / dh + 1) * len(ring) > MAX_WORK:
        out.append(f"the lattice is too fine to check: cells times corners pass {MAX_WORK}")
    return out


def lattice_faults(spec: Mapping[str, Any], cells: Sequence[tuple[float, float]]) -> list[str]:
    """How the registered cells and magnitude bins differ from those the region itself defines.

    The region's polygon, cell size and magnitudes fix the grid: every cell whose centre is in the
    polygon, once, and nothing else; bins of one width from the threshold to the top. On any other
    grid a forecast could win by where it puts its total instead of by where the earthquakes are.
    """
    if out := region_faults(spec):
        return out
    dh, ring = spec["cell_size_deg"], spec["region"]["polygon"]
    lon0, lat0, nx, ny = outline(ring, dh)
    keys = [(round((x - lon0) / dh), round((y - lat0) / dh)) for x, y in cells]
    have = set(keys)
    if len(have) != len(keys):
        out.append(f"{len(keys) - len(have)} cells are listed twice")
    if any(
        max(abs(x - lon0 - i * dh), abs(y - lat0 - j * dh)) > 2e-6
        for (x, y), (i, j) in zip(cells, keys)  # noqa: B905 - Python 3.9
    ):
        out.append("some cells are not on the region's lattice")
    if any(
        x < -180 - 2e-6 or x + dh > 180 + 2e-6 or y < -90 - 2e-6 or y + dh > 90 + 2e-6
        for x, y in cells
    ):
        out.append("some cells reach past longitude 180 or a pole, where no earthquake is reported")
    where = {
        (i, j): side(lon0 + (i + 0.5) * dh, lat0 + (j + 0.5) * dh, ring)
        for i in range(nx)
        for j in range(ny)
    }
    if extra := sum(where.get(k, -1) < 0 for k in have):
        out.append(f"{extra} cells are outside the region")
    if gone := sum(at > 0 and k not in have for k, at in where.items()):
        out.append(f"{gone} cells of the region are missing")
    return out


def temper(grid: Grid, power: float) -> Grid:
    """The same forecast made less sharp: cell totals to ``power``, overall total unchanged."""
    totals = [math.fsum(r) for r in grid.rates]
    raised = [t**power for t in totals]
    scale = math.fsum(totals) / math.fsum(raised)
    rates = tuple(
        tuple(x * (up * scale / t) for x in row)
        for row, t, up in zip(grid.rates, totals, raised)  # noqa: B905 - Python 3.9
    )
    return Grid(grid.header, grid.cells, rates)


# --------------------------------------------------------------------------- target events
@dataclass(frozen=True)
class Quake:
    id: str
    time: datetime
    lon: float
    lat: float
    mw: float


_MOMENT = {"mw", "mww", "mwc", "mwb", "mwr", "mwp"}
_LOCAL = {"ml", "mlr", "mlg", "md", "mc", "mlv"}


def moment_magnitude(value: float, scale: str | None, policy: str) -> float | None:
    """ComCat preferred magnitude to Mw (ADR-0017, ADR-0019). ``None`` when no rule applies."""
    s = (scale or "").strip().lower()
    if s in _MOMENT:
        return value
    if s == "mb" and 3.5 <= value <= 6.2:
        return round(0.85 * value + 1.03, 2)
    if s in {"ms", "ms_20", "ms20", "msz"}:
        if 3.0 <= value <= 6.1:
            return round(0.67 * value + 2.07, 2)
        if 6.2 <= value <= 8.2:
            return round(0.99 * value + 0.08, 2)
    if policy == "network-preferred-as-mw" and s in _LOCAL:
        return value
    return None


def parse_comcat(data: bytes, region: Mapping[str, Any]) -> list[Quake]:
    """Earthquakes in a raw ComCat GeoJSON file, by the registered magnitude and depth rule."""
    out = []
    for feat in load_json(data)["features"]:
        p, c = feat["properties"], (feat.get("geometry") or {}).get("coordinates") or []
        if p.get("type") != "earthquake" or p.get("status") == "deleted":
            continue
        if p.get("mag") is None or p.get("time") is None or len(c) < 2 or c[0] is None:
            continue
        depth = c[2] if len(c) > 2 else None
        if depth is not None and not region["depth_min_km"] <= depth <= region["depth_max_km"]:
            continue
        mw = moment_magnitude(float(p["mag"]), p.get("magType"), region["magnitude_policy"])
        if mw is not None:
            t = datetime(1970, 1, 1, tzinfo=UTC) + timedelta(milliseconds=int(p["time"]))
            out.append(Quake(str(feat["id"]), t, float(c[0]), float(c[1]), mw))
    return sorted(out, key=lambda q: (q.time, q.id))


def repeated(ids: Iterable[str]) -> list[str]:
    """Ids given more than once. One event listed fifty times would weigh fifty times as much."""
    seen: set[str] = set()
    return sorted({x for x in ids if x in seen or seen.add(x)})  # type: ignore[func-returns-value]


def read_catalog(path: Path) -> bytes:
    """A checker's own ComCat file, refused at once when it is not one.

    Found later, a fault in it would be reported as a fault in the operator's ledger.
    """
    anywhere = {"depth_min_km": -math.inf, "depth_max_km": math.inf, "magnitude_policy": ""}
    try:
        data = path.read_bytes()
        parse_comcat(data, anywhere)
    except (OSError, LookupError, TypeError, ValueError, AttributeError, ArithmeticError) as exc:
        msg = f"{path} is not a ComCat GeoJSON file: {type(exc).__name__}: {exc}"
        raise LedgerError(msg) from exc
    return data


def lowest_reported(floor: float) -> float:
    """Smallest ComCat magnitude on any scale that can become Mw ``floor``, less rounding."""
    mb, ms = (floor - 1.03) / 0.85, (floor - 2.07) / 0.67
    return min(floor, max(3.5, mb - 0.01), max(3.0, ms - 0.01))


_QUERY = {
    "endtime", "format", "includedeleted", "limit", "maxlatitude", "maxlongitude", "minlatitude",
    "minlongitude", "minmagnitude", "orderby", "starttime",
}  # fmt: skip


def query_gaps(query: str, spec: Mapping[str, Any], s: Slot, n_rows: int) -> list[str]:
    """What a sealed ComCat query fails to cover of a window, a region and its magnitudes."""
    url = urlsplit(query)
    if url.netloc != "earthquake.usgs.gov" or url.path != "/fdsnws/event/1/query":
        return ["it is not a ComCat query"]
    said = parse_qsl(url.query, keep_blank_values=True)
    q = dict(said)
    west, south, east, north = query_box(spec["region"]["polygon"], spec["cell_size_deg"])
    slack = 1e-6  # the cells are written to six decimals
    try:
        checks = {
            "the window": when(q["starttime"] + "+00:00") <= s.start
            and when(q["endtime"] + "+00:00") >= s.end,
            "every cell of the region": float(q["minlongitude"]) <= west + slack
            and float(q["maxlongitude"]) >= east - slack
            and float(q["minlatitude"]) <= south + slack
            and float(q["maxlatitude"]) >= north - slack,
            "the magnitude floor": float(q.get("minmagnitude", "-9"))
            <= lowest_reported(spec["magnitude_edges"][0]) + 1e-9,
            "every row (the limit was reached)": n_rows < int(q.get("limit", "20000")),
            "events that are not deleted": q.get("includedeleted", "true") in ("true", "false"),
            "one thing only (a term is given twice)": len(said) == len(q),
        }
    except (KeyError, ValueError) as exc:
        return [f"it cannot be read ({type(exc).__name__}: {exc})"]
    out = [f"it does not cover {k}" for k, ok in checks.items() if not ok]
    extra = sorted(set(q) - _QUERY)
    return out + ([f"it filters by {', '.join(extra)}"] if extra else [])


def targets(
    quakes: Iterable[Quake],
    cells: Sequence[tuple[float, float]],
    reg: Mapping[str, Any],
    slot: Slot,
) -> list[tuple[Quake, int, int]]:
    """Every target with its cell and magnitude bin: in the window, in a cell, above the floor."""
    dh, edges, width = reg["cell_size_deg"], reg["magnitude_edges"], reg["magnitude_width"]
    lon0, lat0 = min(c[0] for c in cells), min(c[1] for c in cells)
    index = {(round((x - lon0) / dh), round((y - lat0) / dh)): i for i, (x, y) in enumerate(cells)}
    out = []
    for q in quakes:
        if not slot.start <= q.time < slot.end or q.mw < edges[0] - 1e-9:
            continue
        key = (math.floor((q.lon - lon0) / dh + 1e-9), math.floor((q.lat - lat0) / dh + 1e-9))
        cell = index.get(key)
        if cell is not None:
            j = min(math.floor((q.mw - edges[0]) / width + 1e-9), len(edges) - 1)
            out.append((q, cell, j))
    return out


def target_bins(
    quakes: Iterable[Quake],
    cells: Sequence[tuple[float, float]],
    reg: Mapping[str, Any],
    slot: Slot,
) -> list[tuple[int, int]]:
    return [(i, j) for _, i, j in targets(quakes, cells, reg, slot)]


def shared_ground(
    names: Sequence[str], regions: Mapping[str, tuple[Sequence[tuple[float, float]], float]]
) -> list[str]:
    """Pairs of a claim's regions in which one earthquake could count twice.

    ``regions`` gives the cells and cell size of each name. Bounding boxes are compared, so two
    regions that interlock without touching are refused as well.
    """
    box = {}
    for r in names:
        (lon, lat), dh = zip(*regions[r][0]), regions[r][1]  # noqa: B905 - Python 3.9
        box[r] = (min(lon), min(lat), max(lon) + dh - 1e-6, max(lat) + dh - 1e-6)
    out = []
    for a, b in combinations(names, 2):
        (w, s, e, n), (w2, s2, e2, n2) = box[a], box[b]
        if w < e2 and w2 < e and s < n2 and s2 < n:
            out.append(f"{a} and {b}")
    return out


# --------------------------------------------------------------------------- score
@dataclass(frozen=True)
class PairScore:
    """One model against one other in one region and slot.

    ``allocation`` decides claims. It is the summed log ratio of the two *normalised* forecasts in
    the CELLS of the target events, over all magnitudes, so neither a constant factor nor anything
    said about magnitudes changes it. Bins of magnitude would pay a copy of the reference that
    knows only how catalogue magnitudes are rounded (ADR-0116). ``joint`` keeps the bins and the
    totals in and is reported only.
    """

    n: int
    allocation: float
    joint: float


def pair_score(a: Grid, b: Grid, targets: Sequence[tuple[int, int]]) -> PairScore:
    ta, tb, n = a.total(), b.total(), len(targets)
    space = math.fsum(
        math.log(math.fsum(a.rates[i])) - math.log(math.fsum(b.rates[i])) for i, _ in targets
    )
    bins = math.fsum(math.log(a.rates[i][j]) - math.log(b.rates[i][j]) for i, j in targets)
    return PairScore(n, space - n * math.log(ta / tb), bins - (ta - tb))


def binomial_tail(n: int, k: int) -> float:
    """P(at least k wins in n) when each win has probability one half."""
    return sum(math.comb(n, i) for i in range(k, n + 1)) / (1 << n)


def wins_needed(n: int, alpha: float) -> int:
    """Smallest win count whose tail is at most ``alpha``; ``n + 1`` when none is."""
    return next((k for k in range(n + 1) if binomial_tail(n, k) <= alpha), n + 1)


def cohort_alpha(cohort: int, total: float) -> float:
    """Cohort k's share of one ledger-wide error budget; the shares sum to ``total``."""
    return float(total * 6.0 / (math.pi**2 * cohort**2))


# --------------------------------------------------------------------------- the report
def pooled_gain(units: Sequence[Unit], rival: str) -> tuple[float, float, int] | None:
    """Mean gain per EVENT over the counted units, 1.96 standard errors, and how many units.

    Descriptive only; it decides nothing. Events of one unit cluster, so the error is taken
    between units. With few units, or one very large one, it is too small.
    """
    got = [(u.n, u.n * m) for u in units if u.counted and (m := u.mean_scores[rival]) is not None]
    if len(got) < 2:
        return None
    n = sum(k for k, _ in got)
    gain = math.fsum(x for _, x in got) / n
    spread = math.fsum((x - gain * k) ** 2 for k, x in got)
    return gain, 1.96 * math.sqrt(spread * len(got) / (len(got) - 1)) / n, len(got)


@dataclass
class Unit:
    slot: int
    region: str
    n: int
    counted: bool
    why: str
    mean_scores: dict[str, float | None]
    joint: float | None


@dataclass
class ClaimState:
    id: str
    verdict: str
    units: list[Unit]
    needed_units: int
    needed_wins: int
    needed_evidence: float
    missed_charge: float
    final: bool = False  # the one registered look, or the end of the term, has been reached
    wins: dict[str, int] = field(default_factory=dict)
    evidence: dict[str, float] = field(default_factory=dict)
    evidence_without_largest: dict[str, float] = field(default_factory=dict)
    runs: int = 0
    pooled: dict[str, tuple[float, float, int] | None] = field(default_factory=dict)
    on_own_catalog: ClaimState | None = None
    reachable: int = 1 << 30  # the most region-months that the term can hold for it


@dataclass(frozen=True)
class Cohort:
    """What scoring needs to know about one registration."""

    reg: Mapping[str, Any]
    slots: list[Slot]
    statuses: Mapping[int, tuple[str, str]]
    issues: Mapping[int, Entry]
    scores: Mapping[int, Entry]
    lost: Mapping[int, str]  # scored, but in a way that forfeits the slot
    closed: str | None
    superseded: int | None  # the later cohort that replaced this one
    overdue: int | None  # the first slot whose score is later than the registration allows
    left: int | None = None  # the last slot issued, when the operator left before the last of all
    more: bool = False  # a shortened reading left out some of its scores


@dataclass
class CohortReport:
    cohort: int
    mode: str
    registered_by: datetime | None
    closed: str | None
    statuses: dict[int, tuple[str, str]]
    slots: list[Slot]
    gaps_recorded: dict[int, str]
    scored: set[int]
    claims: list[ClaimState]
    stop: str | None = None  # what a stop before the look reads as, as registered


@dataclass
class Report:
    entries: int
    head: str
    problems: list[str]
    notes: list[str]
    cohorts: list[CohortReport]
    provenance: list[str]
    void: bool = False  # a problem that voids every claim, whoever caused it
    first_fault: int | None = None  # the entry with which the ledger stopped being whole
    before: int | None = None  # set when the checker asked for a part of the chain
    lost: list[str] = field(default_factory=list)  # claims that were lost before the fault
    whole: Report | None = None  # of a shortened reading: what the whole ledger reads
    left_out: list[Entry] = field(default_factory=list)  # valid entries that it did not read
    strays: list[str] = field(default_factory=list)  # files in chain/ that are not disclosed


def _blank(reg: Mapping[str, Any], why: str) -> CohortReport:
    """A cohort that nothing is said about."""
    claims = [ClaimState(str(c["id"]), why, [], 0, 0, 0.0, 0.0) for c in reg["claims"]]
    return CohortReport(int(reg["cohort"]), reg["mode"], None, None, {}, [], {}, set(), claims)


def _is_rule(copy: Path, digest: str) -> bool:
    """Git on Windows may have changed the line ends."""
    try:
        return sha256(file_bytes(copy).replace(b"\r\n", b"\n")) == digest
    except LedgerError:
        return False


class Verifier:
    """Reads a ledger directory and derives everything from it. Trusts no computed value in it."""

    def __init__(
        self,
        root: Path,
        *,
        now: datetime | None = None,
        public_log: Sequence[tuple[str, datetime]] | None = None,
        tsa_ca: Path | None = None,
        own_catalogs: Mapping[str, Sequence[bytes]] | None = None,
        openssl: str | None = None,
        before: int | None = None,
        probe: bool = False,
    ) -> None:
        self.root = root
        self.before = before
        self.probe = probe  # one step of the search for the first bad entry
        self.now = now or datetime.now(tz=UTC)
        self.public_log = public_log
        self.tsa_ca = tsa_ca
        self.own_catalogs = own_catalogs or {}
        self.openssl = openssl
        self.problems: list[str] = []
        self.rule_problems: list[str] = []
        self.notes: list[str] = []
        self.entries: list[Entry] = []
        self._grids: dict[tuple[str, str, int, str, int], Grid | None] = {}
        self._own: dict[tuple[int, str], list[Quake]] = {}
        self._cell_lists: dict[tuple[str, str, str], list[tuple[float, float]]] = {}

    # ----------------------------------------------------------------- top level
    def run(self) -> Report:
        self.entries, broken = read_chain(self.root, self.before)
        run, self.strays = disclosed(self.root)
        self.known = {e.digest for e in run}
        self.left_out = [e for e in run if self.before is not None and e.seq >= self.before]
        self.problems += broken
        self._check_disclosure()
        cohorts: list[CohortReport] = []
        regs = [e for e in self.entries if e.kind == "registration"]
        if not broken:
            if [e.body["cohort"] for e in regs] != list(range(1, len(regs) + 1)):
                self.problems.append("cohorts are not numbered 1, 2, 3, ... in the chain")
            else:
                self._check_all_payloads()
                self._check_order(regs)
                self._check_fields(regs)
                for e in regs:
                    try:
                        cohorts.append(self._cohort(e, len(regs)))
                    except (
                        LookupError,
                        TypeError,
                        ValueError,
                        AttributeError,
                        ArithmeticError,
                        RecursionError,
                        MemoryError,
                    ) as exc:
                        self.problems.append(
                            f"cohort {e.body['cohort']} cannot be read: {type(exc).__name__}: {exc}"
                        )
        self.problems = list(dict.fromkeys(self.problems))
        if self.problems:  # one found while a claim was being worked out voids that claim too
            for state in (x for c in cohorts for x in c.claims):
                state.verdict, state.on_own_catalog = "not computed: integrity failed", None
        void = bool(self.problems)
        self.problems += self.rule_problems
        head = self.entries[-1].digest if self.entries else GENESIS
        self._say_what_was_not_brought([] if broken else regs)
        rep = Report(
            len(self.entries), head, self.problems, self.notes, cohorts,
            [] if broken else self._provenance(regs) + self._own_query(regs, void=void),
            void, self._first_fault() if void and not self.probe else None, self.before,
            left_out=self.left_out, strays=sorted(self.strays),
        )  # fmt: skip
        if void and not self.probe:
            rep.lost = self._lost_before(rep.first_fault) or self._unknown(rep.first_fault)
        if self.before is not None and not self.probe:
            rep.whole = self._again(None, probe=False).run()
        return rep

    def _say_what_was_not_brought(self, regs: Sequence[Entry]) -> None:
        if self.public_log is None:
            self.notes.append(
                "No independent public-log listing was given, so publication before the window "
                "and uniqueness are NOT CHECKED."
            )
        used: set[str] = set()
        for e in regs:
            used |= set(e.body.get("regions") or ())
        if not used & set(self.own_catalogs):
            self.notes.append(
                "No scoring catalogue of your own was given, so the earthquakes behind every "
                "score are THE OPERATOR'S WORD."
            )
        elif lacking := sorted(used - set(self.own_catalogs)):
            self.notes.append(
                "In some regions the earthquakes are THE OPERATOR'S WORD, and no claim that counts "
                "them was judged on yours, because no scoring catalogue of your own was given for: "
                f"{', '.join(lacking)}."
            )

    def _again(self, before: int | None, *, probe: bool) -> Verifier:
        return Verifier(
            self.root, now=self.now, public_log=self.public_log, tsa_ca=self.tsa_ca,
            own_catalogs=self.own_catalogs, openssl=self.openssl, before=before, probe=probe,
        )  # fmt: skip

    def _lost_before(self, fault: int | None) -> list[str]:
        """Claims that the entries before the fault had already lost. A void must not hide them.

        Nothing is said of a claim that was not lost: a void ledger must not print a success.
        """
        end = len(self.known) + 1 if self.before is None else min(self.before, len(self.known) + 1)
        end = end if fault is None else min(fault, end)
        if end < 2:
            return []
        then = self._again(end, probe=True)
        if self.public_log is not None:  # the undisclosed entries are the fault, not the past
            then.public_log = [(d, t) for d, t in self.public_log if d in self.known]
        states = [(c.cohort, x) for c in then.run().cohorts for x in c.claims]
        lost = [(k, x) for k, x in states if "not supported" in x.verdict]
        # a score that only seems to be overdue may be what was damaged, so it proves no loss
        sure = [(k, x) for k, x in lost if "scoring stopped" not in x.verdict]
        return [
            f"Cohort {k}, claim {code(x.id)}, had been lost before the fault: {x.verdict}."
            for k, x in sure
        ] or ([CANNOT_TELL] if lost else [])

    def _unknown(self, fault: int | None) -> list[str]:
        """A file may be damaged long after its entry, so what was judged in between is gone."""
        later = any(e.kind == "score" and e.seq >= (fault or 0) for e in self.entries)
        if fault is None or not (later or self.strays):
            return []
        return [CANNOT_TELL]

    def _first_fault(self) -> int | None:
        """The entry N such that the ledger is whole before it and is not whole with it.

        ``None`` when the entries alone are whole and the fault is in something else: a file that no
        entry names, or an entry in the public log that the ledger does not hold.
        """

        def bad(n: int) -> bool:
            return self._again(n + 1, probe=True).run().void

        files = len(chain_files(self.root)[: None if self.before is None else self.before - 1])
        if not files or not bad(files):
            return None
        good, first = 0, files
        while first - good > 1:
            middle = (good + first) // 2
            good, first = (good, middle) if bad(middle) else (middle, first)
        return first

    def _own_query(self, regs: Sequence[Entry], *, void: bool) -> list[str]:
        """What a checker's own ComCat query must ask for, so that no cell is cut."""
        out = []
        mine = sha256(Path(__file__).read_bytes())
        for e in regs if not void else ():
            if e.body["verifier_sha256"] != mine:
                continue  # its terms were not checked by this file
            for r, x in e.body["regions"].items():
                w, s, east, n = asked_box(x["region"]["polygon"], x["cell_size_deg"])
                floor = math.floor(lowest_reported(x["magnitude_edges"][0]) * 100) / 100
                out.append(
                    f"Cohort {e.body['cohort']}, region {code(r)}: ask ComCat yourself for "
                    f"longitude {w} to {east}, latitude {s} to {n} and magnitude "
                    f"{floor:g} and up."
                )
        return out

    def _provenance(self, regs: Sequence[Entry]) -> list[str]:
        """Who vouches for the rule, the time and the publication. Each line is for comparing."""
        out = [f"This rule file: sha256 `{sha256(Path(__file__).read_bytes())}`."]
        for e in regs:
            reg = e.body
            k = f"Cohort {reg['cohort']}"
            out.append(f"{k} registered rule: sha256 {code(reg.get('verifier_sha256'))}.")
            if reg["mode"] == "dry-run":
                continue
            ca = self.tsa_ca or self.root / "witness" / "tsa-ca.pem"
            whose = "you supplied" if self.tsa_ca else "THE OPERATOR SUPPLIED; fetch your own"
            out.append(
                f"{k} timestamp authority, chosen by the operator: {code(reg.get('tsa_url'))}. "
                f"Certificate {whose}: {certificate_facts(ca, self.openssl)}."
            )
            out.append(f"{k} public-log identity to list: {code(reg.get('public_log_identity'))}.")
        return out

    def _check_disclosure(self) -> None:
        """A logged entry that is not disclosed was replaced, removed or kept back.

        This holds for every reading, a shortened one too, and for a broken chain.
        """
        if self.probe:
            return
        names = {d: name for name, d in self.strays.items()}
        lying = []
        for d, t in self.public_log or ():
            if d in names:
                lying.append(one_line(names[d], 60))
            elif d not in self.known:
                self.problems.append(f"the public log holds {d} ({iso(t)}), absent from the chain")
        if lying:
            self.problems.append(
                f"the public log holds {len(lying)} files that lie in chain/ but do not follow "
                f"validly there, so they were not disclosed: {', '.join(lying[:5])}"
            )

    def _check_fields(self, regs: Sequence[Entry]) -> None:
        """Nothing but the fields of its kind: a second forecast could lie in a "gap" entry."""
        mine = sha256(Path(__file__).read_bytes())
        for e in self.entries:
            c = e.body["cohort"]
            if type(c) is not int or not 1 <= c <= len(regs) or e.kind == "registration":
                continue
            reg = regs[c - 1].body
            if reg.get("verifier_sha256") == mine:
                try:
                    extra = unknown_fields(e, reg)
                except (LookupError, TypeError, ValueError, ArithmeticError) as exc:
                    self.problems.append(f"entry {e.seq} cannot be read: {type(exc).__name__}")
                    continue
                if extra:
                    names = ", ".join(one_line(x, 60) for x in extra[:5])
                    self.problems.append(
                        f"entry {e.seq}: a {e.kind} entry has no place for {names}"
                    )

    def _check_order(self, regs: Sequence[Entry]) -> None:
        """Each entry follows its cohort's registration, and no forecast follows a closure."""
        closed: set[int] = set()
        for e in self.entries:
            c = e.body["cohort"]
            if type(c) is not int or not 1 <= c <= len(regs) or e.seq < regs[c - 1].seq:
                self.problems.append(f"entry {e.seq}: no cohort {c} was registered before it")
            elif e.kind == "closure":
                closed.add(c)
            elif e.kind == "issue" and c in closed:
                self.problems.append(f"entry {e.seq}: a forecast after cohort {c} was closed")

    def _check_all_payloads(self) -> None:
        listed: set[str] = set()
        seen: set[tuple[str, str]] = set()  # an entry may name one payload a thousand times
        for e in self.entries:
            for ref in payload_refs(e.body):
                listed.add(str(ref["path"]))
                if (key := (str(ref["path"]), str(ref["sha256"]))) in seen:
                    continue
                seen.add(key)
                try:
                    read_payload(self.root, ref)
                except LedgerError as exc:
                    self.problems.append(str(exc))
        on_disk = {
            str(p.relative_to(self.root))
            for p in (self.root / "payloads").rglob("*.gz")
            if not p.name.startswith(".")
        }
        if self.before is not None:  # the whole ledger is judged on these, and not this part of it
            listed |= {str(ref["path"]) for e in self.left_out for ref in payload_refs(e.body)}
            if others := sorted(on_disk - listed):
                names = ", ".join(one_line(x, 100) for x in others[:5])
                self.notes.append(f"{len(others)} payloads that no disclosed entry names: {names}")
            return
        unnamed = sorted(on_disk - listed)
        named = {file_hash(self.root / x) for x in listed} if unnamed else set()
        for extra in unnamed:
            if file_hash(self.root / extra) in named:  # a copy, as file synchronisation makes them
                continue
            self.problems.append(f"payload {extra} is in the directory but not in the chain")

    # ----------------------------------------------------------------- when was it sealed
    def _witness(self, e: Entry, reg: Mapping[str, Any]) -> tuple[datetime | None, str]:
        ca = self.tsa_ca or self.root / "witness" / "tsa-ca.pem"
        if self.tsa_ca is None and _is_file(ca) and file_hash(ca) != reg["tsa_ca_sha256"]:
            return None, "the stored authority certificate is not the registered one"
        token = self.root / "witness" / f"{e.seq:06d}.tsr"
        return token_time(e.digest, token, ca, self.root / "witness" / "tsa.crt", self.openssl)

    def _published(self, e: Entry) -> datetime | None:
        assert self.public_log is not None
        return min((t for d, t in self.public_log if d == e.digest), default=None)

    def _status(
        self, slot: Slot, issues: list[Entry], reg: Mapping[str, Any], since: datetime | None
    ) -> tuple[str, str]:
        if slot.start > self.now and not issues:
            return PENDING, "the window has not opened"
        if not issues:
            return MISSING, NO_FORECAST
        if len(issues) > 1:
            return NOT_UNIQUE, "the chain holds two forecasts for this slot"
        e = issues[0]
        snap = when(e.body["snapshot_time"])
        age = (slot.start - snap).total_seconds() / 3600
        if not 0 <= age <= reg["max_snapshot_age_hours"]:
            return STALE, f"the input snapshot was taken {age:.1f} h before the window"
        if reg["mode"] == "dry-run":
            return DRY_RUN, "replayed on past data; proves nothing about foresight"
        return self._evidence(slot, e, reg, since)

    def _evidence(  # noqa: PLR0911 - one return for each way of not being on time
        self, slot: Slot, e: Entry, reg: Mapping[str, Any], since: datetime | None
    ) -> tuple[str, str]:
        """On time means sealed, public and the only one, all before the window opened."""
        snap = when(e.body["snapshot_time"])
        sealed, why = self._witness(e, reg)
        if sealed is None:
            return UNWITNESSED, why
        if sealed >= slot.start:
            return LATE, f"sealed at {iso(sealed)}, after the window opened"
        if sealed < snap - CLOCK_SKEW:
            return INCONSISTENT, f"sealed at {iso(sealed)}, before its input was read"
        shown = None
        if self.public_log is not None:  # what the listing disproves needs no certificate
            shown = self._published(e)
            if shown is None or shown >= slot.start:
                return UNPUBLISHED, "not in the public log before the window opened"
            if shown < snap - CLOCK_SKEW:
                return INCONSISTENT, f"public at {iso(shown)}, before its input was read"
            lo = since or datetime.min.replace(tzinfo=UTC)
            if any(lo <= t < slot.start and d not in self.known for d, t in self.public_log):
                return (
                    NOT_UNIQUE,
                    "the public log holds an entry that this ledger does not disclose",
                )
        if self.tsa_ca is None:
            return UNCONFIRMED, f"token says {iso(sealed)}; authority not identified (--tsa-ca)"
        if shown is None:
            return UNCONFIRMED, f"sealed at {iso(sealed)}; publication not checked"
        return ON_TIME, f"sealed at {iso(sealed)}, public at {iso(shown)}"

    # ----------------------------------------------------------------- one cohort
    def _cohort(self, e: Entry, n_cohorts: int) -> CohortReport:
        reg = e.body
        cohort = int(reg["cohort"])
        if fault := size_fault(reg):
            self.problems.append(f"cohort {cohort}: {fault}")
            return _blank(reg, "not computed: integrity failed")
        slots = calendar(reg)
        mine = [x for x in self.entries if x.body.get("cohort") == cohort]
        early = self._registered_in_time(e)
        registered = None if reg["mode"] == "dry-run" else self._witness(e, reg)[0]
        copy = self.root / rule_file(cohort)
        if not _is_rule(copy, reg["verifier_sha256"]):  # a record that no verdict rests on
            self.rule_problems.append(f"cohort {cohort}: {copy.name} is not the registered rule")
        if self._other_rule(cohort, reg):
            return _blank(reg, "not computed: registered with another rule")
        self.check_registration(cohort, reg)
        for x in mine:
            k = x.body.get("slot", 0)
            if type(k) is not int or not 0 <= k < len(slots):
                self.problems.append(f"entry {x.seq}: cohort {cohort} has no slot {k}")
        statuses: dict[int, tuple[str, str]] = {}
        gaps = {int(x.body["slot"]): str(x.body["reason"]) for x in mine if x.kind == "gap"}
        for s in slots:
            issues = [x for x in mine if x.kind == "issue" and int(x.body["slot"]) == s.index]
            since = slots[s.index - 1].start if s.index else None
            status = self._with_later(cohort, s, issues, self._status(s, issues, reg, since))
            if not early and status[0] not in (PENDING, MISSING):
                status = UNREGISTERED, f"no proof of registration {reg['min_notice_days']} d ahead"
            statuses[s.index] = status
            if status == (MISSING, NO_FORECAST) and s.index not in gaps:
                self.notes.append(f"cohort {cohort} slot {s.index}: {self._no_gap(cohort, s)}")
            if s.index in gaps and issues:
                self.problems.append(f"cohort {cohort} slot {s.index}: both a gap and a forecast")
        scores, lost = self._scores(cohort, mine, reg, slots)
        closed = next((str(x.body["reason"]) for x in mine if x.kind == "closure"), None)
        issued = {int(x.body["slot"]): x for x in reversed(mine) if x.kind == "issue"}
        lost.update(
            (k, "scored without re-running the forecasts")
            for k, x in scores.items()
            if k in issued and not x.body["reproduction_checked"]
        )
        due = timedelta(days=int(reg["score_lag_days"]) + int(reg["score_grace_days"]))
        more = [s.index for s in slots if self._left_out("score", cohort, s.index)]
        known = {*scores, *more}
        overdue = [s.index for s in slots if s.end + due < self.now and s.index not in known]
        if overdue:
            self.notes.append(f"cohort {cohort}: scoring is overdue for slots {overdue}")
        ctx = Cohort(
            reg, slots, statuses, issued, scores, lost, closed,
            cohort + 1 if cohort < n_cohorts else None, overdue[0] if overdue else None,
            self._left_at(slots, statuses, issued),
            any(k not in scores for k in more)
            or bool(self.before is not None and self.strays and overdue),
        )  # fmt: skip
        self._compare_catalogs(ctx)
        claims = [self._claim(c, ctx) for c in reg["claims"]]
        for c, state in zip(reg["claims"], claims):  # noqa: B905 - Python 3.9
            if set(c["regions"]) <= set(self.own_catalogs):
                state.on_own_catalog = self._claim(c, ctx, own=True)
        return CohortReport(
            cohort, reg["mode"], registered, closed, statuses, slots, gaps, set(scores), claims,
            reg.get("stop_before_look", STOPS[0]),
        )  # fmt: skip

    def _left_at(
        self, slots: Sequence[Slot], statuses: Mapping[int, tuple[str, str]], issued: Iterable[int]
    ) -> int | None:
        """The last slot with a forecast, when at least the last two slots have none.

        A forecast sealed long before its window does not show that the cohort went on. One missed
        month at the end is a loss like any other and no departure, whoever closes or replaces the
        cohort; nobody can tell an outage of two from a departure.
        """
        last, reach = len(slots) - 1, timedelta(hours=float(TERMS["max_snapshot_age_hours"]))
        made = [
            k
            for k in issued
            if 0 <= k <= last
            and statuses[k][0] not in (STALE, INCONSISTENT)
            and slots[k].start <= self.now + reach
        ]
        at = max(made, default=-1)
        return at if at < last - 1 or at < 0 else None

    def _registered_in_time(self, e: Entry) -> bool:
        reg = e.body
        if reg["mode"] == "dry-run":
            return True
        sealed = self._witness(e, reg)[0]
        notice = when(reg["t0"]) - timedelta(days=int(reg["min_notice_days"]))
        if sealed is None or sealed > notice or self.public_log is None:
            return sealed is not None and sealed <= notice
        shown = self._published(e)
        return shown is not None and shown <= notice

    def _no_gap(self, cohort: int, s: Slot) -> str:
        if later := self._left_out("gap", cohort, s.index):
            return f"its gap is entry {later[0]}, left out of this reading"
        return "gap not recorded by the operator"

    def _with_later(
        self, cohort: int, s: Slot, issues: Sequence[Entry], status: tuple[str, str]
    ) -> tuple[str, str]:
        """The status of a slot, in the light of the entries that a shortened reading left out."""
        later = self._left_out("issue", cohort, s.index)
        if later and issues:
            return NOT_UNIQUE, f"entry {later[0]}, left out of this reading, is a second forecast"
        if later and status[0] == MISSING:
            return MISSING, f"its forecast is entry {later[0]}, left out of this reading"
        return status

    def _left_out(self, kind: str, cohort: int, slot: int) -> list[int]:
        """Entries that follow validly after the part that a shortened reading covers."""
        return [
            e.seq
            for e in self.left_out
            if (e.kind, e.body["cohort"], e.body.get("slot")) == (kind, cohort, slot)
        ]

    def _first_scores(self, mine: Sequence[Entry], reg: Mapping[str, Any]) -> dict[int, Entry]:
        first: dict[int, Entry] = {}
        for x in mine:
            if x.kind != "score":
                continue
            if set(x.body["catalogs"]) != set(reg["regions"]):
                self.problems.append(
                    f"slot {x.body['slot']}: not one scoring catalogue per registered region"
                )
            elif first.setdefault(int(x.body["slot"]), x) is not x:
                self.notes.append(f"entry {x.seq}: later rescore, shown but never used")
        return first

    def _scores(
        self, cohort: int, mine: Sequence[Entry], reg: Mapping[str, Any], slots: Sequence[Slot]
    ) -> tuple[dict[int, Entry], dict[int, str]]:
        """The first score of each slot, and why some of them forfeit the slot.

        A score is sealed and logged like a forecast. One that came too late, was not public in
        time or has no token can lose a claim but never help it. Until it is due, one that has no
        token and is not in the log is not a score yet.
        """
        scores: dict[int, Entry] = {}
        lost: dict[int, str] = {}
        first = self._first_scores(mine, reg)
        if reg["mode"] == "dry-run":
            return first, lost
        unproven = [
            x.seq for x in mine if x.kind in ("gap", "closure") and self._witness(x, reg)[0] is None
        ]
        if unproven:
            self.notes.append(f"cohort {cohort}: entries {unproven} have no proof of time")
        for k, x in sorted(first.items()):
            due = slots[k].end + timedelta(days=int(reg["score_lag_days"]))
            limit = due + timedelta(days=int(reg["score_grace_days"]))
            for r, cat in x.body["catalogs"].items():
                rows = len(load_json(read_payload(self.root, cat))["features"])
                for gap in query_gaps(str(cat["query"]), reg["regions"][r], slots[k], rows):
                    self.problems.append(f"slot {k} {r}: the scoring query is unfit: {gap}")
            sealed, why = self._witness(x, reg)
            if sealed is None:
                logged = None if self.public_log is None else self._published(x)
                if logged is not None:
                    why += f"; the public log holds it since {iso(logged)}"
                self.notes.append(f"cohort {cohort} slot {k}: score not accepted: {why}")
                late = self.now > limit
                if logged is not None or late:  # or a token taken away would undo a loss
                    scores[k] = x
                    lost[k] = (
                        NO_PROOF if late else f"{NO_PROOF} yet, and is lost after {iso(limit)}"
                    )
                continue
            scores[k] = x
            fetched = max(when(c["fetched_at"]) for c in x.body["catalogs"].values())
            shown = None if self.public_log is None else self._published(x)
            existed = sealed if shown is None else min(sealed, shown)  # the earliest proof of it
            if existed < due:
                self.problems.append(f"slot {k}: scored before the registered lag")
            elif existed < fetched - CLOCK_SKEW:
                lost[k] = "the score was sealed before its catalogue was read"
            elif sealed > limit:
                lost[k] = f"the score was sealed {(sealed - due).days} days after it was due"
            elif self.public_log is not None and (shown is None or shown > limit):
                lost[k] = "the score was not in the public log in time"
        return scores, lost

    def _compare_catalogs(self, c: Cohort) -> None:
        """Event by event, the sealed targets against the checker's own download."""
        for r in sorted(set(self.own_catalogs) & set(c.reg["regions"])):
            for k in sorted(c.scores):
                sealed = {q.id: (i, j) for q, i, j in self._events(r, c.slots[k], c, own=False)}
                yours = {q.id: (i, j) for q, i, j in self._events(r, c.slots[k], c, own=True)}
                parts = {
                    "only in the ledger": sorted(set(sealed) - set(yours)),
                    "only in yours": sorted(set(yours) - set(sealed)),
                    "in another cell or magnitude bin": sorted(
                        q for q in set(sealed) & set(yours) if sealed[q] != yours[q]
                    ),
                }
                said = [
                    f"{w}: {len(x)} ({', '.join(one_line(q, 40) for q in x[:5])})"
                    for w, x in parts.items()
                    if x
                ]
                if said:
                    self.notes.append(f"slot {k} {r}: target events differ; " + "; ".join(said))

    def _other_rule(self, cohort: int, reg: Mapping[str, Any]) -> bool:
        """Only a rule that Rupture published may judge a cohort, and only that rule does.

        This voids the one cohort. Later cohorts may use a later rule, and each file must still be
        able to judge its own.
        """
        registered = reg["verifier_sha256"]
        if registered == sha256(Path(__file__).read_bytes()):
            return False
        release = EARLIER_RULES.get(registered)
        if release:
            self.notes.append(
                f"cohort {cohort} was registered with the rule of Rupture {release}; check it with "
                "the verifier.py of that release"
            )
        else:
            self.rule_problems.append(
                f"cohort {cohort} was registered with a rule that is neither this file nor one "
                "Rupture had published before it. Do not run the copy in the ledger; get "
                f"verifier.py from the Rupture repository at commit {reg.get('code_commit')} and "
                "compare its sha256"
            )
        return True

    def check_registration(self, cohort: int, reg: Mapping[str, Any]) -> None:
        """The terms are this file's, the claims stay within them, and no region counts twice."""
        for k, x in TERMS.items():
            if reg.get(k) != x:
                self.problems.append(f"cohort {cohort}: {k} is {reg.get(k)}, but the rule says {x}")
        if reg["mode"] not in MODES:
            self.problems.append(f"cohort {cohort}: there is no mode {reg['mode']}")
        if extra := sorted(set(reg) - {*KINDS["registration"], *REGISTRATION, *TERMS}):
            self.problems.append(f"cohort {cohort}: a registration has no place for {extra[:5]}")
        if reg.get("stop_before_look", STOPS[0]) not in STOPS:
            self.problems.append(f"cohort {cohort}: a stop can only read {' or '.join(STOPS)}")
        spent = [c["alpha"] for c in reg["claims"]]
        share = cohort_alpha(cohort, TERMS["alpha_total"])
        if not all(a > 0 for a in spent) or math.fsum(spent) > share * (1 + 1e-9):
            self.problems.append(f"cohort {cohort}: claims spend more than their error budget")
        ground = {r: (self._cells(r, x), x["cell_size_deg"]) for r, x in reg["regions"].items()}
        for r, x in reg["regions"].items():
            if x["region"]["id"] != r:
                self.problems.append(f"cohort {cohort}: region {r} is another region's record")
            self._check_scales(cohort, r, x)
            for fault in lattice_faults(x, ground[r][0]):
                self.problems.append(f"cohort {cohort}: region {r}: {fault}")
        self._check_claims(cohort, reg, ground)

    def _check_claims(
        self,
        cohort: int,
        reg: Mapping[str, Any],
        ground: Mapping[str, tuple[Sequence[tuple[float, float]], float]],
    ) -> None:
        for name, m in reg["models"].items():  # or a failed re-run of the base would go unseen
            if m["type"] == "tempered" and reg["models"][m["base"]]["type"] == "tempered":
                self.problems.append(f"cohort {cohort}: {name} tempers a tempered model")
        for c in reg["claims"]:
            if not 0 < c["n_units"] <= TERMS["max_claim_units"]:
                self.problems.append(
                    f"cohort {cohort}: claim {c['id']} asks for {c['n_units']} region-months, but "
                    f"the rule allows {TERMS['max_claim_units']}"
                )
                continue
            if c["wins_needed"] != wins_needed(c["n_units"], c["alpha"]):
                self.problems.append(f"cohort {cohort}: claim {c['id']} states a wrong win count")
            for pair in shared_ground(c["regions"], ground):
                self.problems.append(f"cohort {cohort}: claim {c['id']} counts {pair} twice")

    def _check_scales(self, cohort: int, r: str, x: Mapping[str, Any]) -> None:
        """Terms of a region that would pay for knowing how a catalogue is written down."""
        if x["cell_size_deg"] != TERMS["cell_size_deg"]:
            self.problems.append(
                f"cohort {cohort}: region {r}: cells of {x['cell_size_deg']} degrees, but the rule "
                f"says {TERMS['cell_size_deg']}"
            )
        floor = TERMS["strict_floor"]
        if x["magnitude_edges"] and x["magnitude_edges"][0] < floor - 1e-9:
            why = f"Mw {floor} is the lowest to which both mb and Ms are converted"
            if x["magnitude_policy"] == "strict":
                self.problems.append(f"cohort {cohort}: region {r}: the floor is too low: {why}")
            else:
                self.notes.append(
                    f"region {r}: {why}, and its floor is {x['magnitude_edges'][0]:g}. An "
                    "earthquake below that is a target only where a network gives another scale, "
                    "and a forecast gains by knowing where that is."
                )

    def _cells(self, region: str, spec: Mapping[str, Any]) -> list[tuple[float, float]]:
        key = (str(spec["cells"]["path"]), str(spec["cells"]["sha256"]), str(spec["cells_sha256"]))
        if key in self._cell_lists:
            return self._cell_lists[key]
        raw = read_payload(self.root, spec["cells"])
        if raw.count(b"\n") > MOST_CELLS:
            msg = f"{region}: more than {MOST_CELLS} cells are registered"
            raise LedgerError(msg)
        cells = [(float(a), float(b)) for a, b in (x.split(",") for x in raw.decode().split())]
        if cells_sha256(cells) != spec["cells_sha256"]:
            self.problems.append(f"{region}: the registered cells do not match their hash")
        self._cell_lists[key] = cells
        return cells

    # ----------------------------------------------------------------- one claim
    def grid(
        self, ref: Mapping[str, Any], region: str, reg: Mapping[str, Any], s: Slot
    ) -> Grid | None:
        name = str(ref["path"])
        key = (name, str(ref["sha256"]), int(reg["cohort"]), region, s.index)
        if key not in self._grids:
            while len(self._grids) >= 6:  # a national grid is large; keep only the current few
                self._grids.pop(next(iter(self._grids)))
            self._grids[key] = None
            try:
                g = parse_grid(read_payload(self.root, ref))
                want = {
                    "region": region, "window_start": iso(s.start), "window_end": iso(s.end),
                    "magnitude_edges": reg["regions"][region]["magnitude_edges"],
                    "magnitude_width": reg["regions"][region]["magnitude_width"],
                    "cell_size_deg": reg["regions"][region]["cell_size_deg"],
                }  # fmt: skip
                bad = [k for k, v in want.items() if g.header.get(k) != v]
                if bad or cells_sha256(g.cells) != reg["regions"][region]["cells_sha256"]:
                    msg = f"grid {name} is not on the registered grid ({', '.join(bad) or 'cells'})"
                    raise LedgerError(msg)
                least = TERMS["uniform_share"] * g.total() / len(g.cells)
                if min(math.fsum(row) for row in g.rates) < least * (1 - 1e-4):
                    msg = "a cell holds less than its even share of the forecast"
                    raise LedgerError(msg)
                self._grids[key] = g
            except (LedgerError, ValueError, KeyError, IndexError) as exc:
                self.problems.append(f"{name}: {exc}")
        return self._grids[key]

    def _model_grid(self, model: str, region: str, s: Slot, c: Cohort) -> Grid | None:
        spec = c.reg["models"][model]
        if spec["type"] == "tempered":
            base = self._model_grid(spec["base"], region, s, c)
            return None if base is None else temper(base, float(spec["power"]))
        ref = c.issues[s.index].body["forecasts"].get(region, {}).get(model, {})
        return self.grid(ref, region, c.reg, s) if "sha256" in ref else None

    def _claim(self, claim: Mapping[str, Any], c: Cohort, *, own: bool = False) -> ClaimState:
        rivals = [claim["reference"], *claim["controls"]]
        state = ClaimState(
            claim["id"], "", [], int(claim["n_units"]), int(claim["wins_needed"]),
            math.log(1 / claim["alpha"]), float(c.reg["missed_unit_charge"]),
            reachable=len(c.slots) * len(claim["regions"]),
        )  # fmt: skip
        if self.problems:
            state.verdict = "not computed: integrity failed"
            return state
        complete = True
        for s in c.slots:
            if s.index not in c.scores:
                complete = False
                break  # never look past a slot that has not been scored
            for region in sorted(claim["regions"]):
                if len(state.units) < state.needed_units:
                    u = self._unit(claim, region, s, c, own=own)
                    if u is not None:
                        state.units.append(u)
        self._summarise(state, rivals)
        state.final = complete or len(state.units) >= state.needed_units
        state.verdict = self._verdict(state, rivals, c)
        if c.reg["mode"] == "dry-run":
            state.verdict = f"DRY RUN, not evidence: {state.verdict}"
        return state

    @staticmethod
    def _verdict(state: ClaimState, rivals: Sequence[str], c: Cohort) -> str:
        """Only the newest cohort issues, so one replaced before its last forecast is abandoned.

        One replaced or closed after it is an ordinary end and goes on being scored. A stop reads as
        registered, also when the empty slots are scored and hold too few earthquakes. Too few in a
        term that was issued to its end is no stop: no operator decides that. ``_left_at`` has what
        counts as its end.
        """
        if len(state.units) >= state.needed_units:
            won = all(
                state.wins[r] >= state.needed_wins and state.evidence[r] >= state.needed_evidence
                for r in rivals
            )
            return "supported" if won else _lost_or_unchecked(state, rivals, c)
        if c.more and not state.final:
            return "not judged here: what this reading leaves out may hold more scores"
        why = None
        if c.left is not None and c.closed is not None:
            why = "the operator stopped the cohort"
        elif c.left is not None and c.superseded is not None:
            last = f"after slot {c.left}" if c.left >= 0 else "before its first forecast"
            why = f"abandoned {last}, replaced by cohort {c.superseded}"
        elif c.left is not None and state.final:
            why = f"no forecast after slot {c.left}" if c.left >= 0 else "no forecast at all"
        elif state.final:
            return "undecided: too few region-months with an earthquake"
        elif c.overdue is not None:
            why = f"scoring stopped at slot {c.overdue}"
        stop = c.reg.get("stop_before_look", STOPS[0])
        return "running" if why is None else f"{stop}: {why}"

    def _events(
        self, region: str, s: Slot, c: Cohort, *, own: bool
    ) -> list[tuple[Quake, int, int]]:
        spec, cat = c.reg["regions"][region], c.scores[s.index].body["catalogs"][region]
        if when(cat["fetched_at"]) < s.end + timedelta(days=int(c.reg["score_lag_days"])):
            self.problems.append(f"slot {s.index} {region}: scored before the registered lag")
        cells = self._cells(region, spec)
        if own:
            key = (int(c.reg["cohort"]), region)
            if key not in self._own:
                files = [parse_comcat(raw, spec) for raw in self.own_catalogs[region]]
                self._own[key] = sorted(
                    {q.id: q for f in files for q in f}.values(), key=lambda q: (q.time, q.id)
                )
            return targets(self._own[key], cells, spec, s)
        sealed = parse_comcat(read_payload(self.root, cat), spec)
        if twice := repeated(q.id for q in sealed):
            self.problems.append(
                f"slot {s.index} {region}: the scoring catalogue holds "
                f"{', '.join(one_line(q, 40) for q in twice[:5])} more than once"
            )
        return targets(sealed, cells, spec, s)

    def _unit(
        self, claim: Mapping[str, Any], region: str, s: Slot, c: Cohort, *, own: bool
    ) -> Unit | None:
        """A region and slot with at least one target; ``None`` when no target occurred."""
        hits = [(i, j) for _, i, j in self._events(region, s, c, own=own)]
        if not hits:
            return None
        rivals = [claim["reference"], *claim["controls"]]
        status, why = c.statuses[s.index]
        counted, joint = status in COUNTED, None
        means: dict[str, float | None] = dict.fromkeys(rivals)
        if s.index in c.issues:
            a = self._model_grid(claim["model"], region, s, c)
            for r in rivals:
                b = self._model_grid(r, region, s, c)
                if a is None or b is None:
                    counted, why = False, "a forecast is missing or invalid"
                    continue
                got = pair_score(a, b, hits)
                mean = got.allocation / got.n
                # two forecasts that differ only by the rounding of the sealed digits are equal
                means[r] = mean if abs(mean) > TERMS["win_margin"] else 0.0
                joint = got.joint if r == claim["reference"] else joint
            models = c.reg["models"]
            used = {claim["model"], *rivals}
            used |= {models[m]["base"] for m in used if models[m]["type"] == "tempered"}
            if used & {
                x.split("/", 1)[1]
                for x in c.scores[s.index].body["not_reproduced"]
                if x.startswith(f"{region}/")
            }:
                counted, why = False, "a forecast could not be reproduced from its sealed inputs"
        if s.index in c.lost:
            counted, why = False, c.lost[s.index]
        return Unit(s.index, region, len(hits), counted, why, means, joint)

    @staticmethod
    def _summarise(state: ClaimState, rivals: list[str]) -> None:
        """Wins and evidence. A unit that does not count is a loss and costs evidence.

        It costs the registered charge, or its own score when that is worse. Without the charge an
        operator who foresaw a bad month could skip it and lose nothing.
        """
        for r in rivals:
            wins, ev = 0, []
            for u in state.units:
                m = u.mean_scores[r]
                wins += u.counted and m is not None and m > 0
                charge = -state.missed_charge
                ev.append(m if u.counted and m is not None else min(charge, m or 0.0))
            state.wins[r], state.evidence[r] = wins, math.fsum(ev)
            big = max(range(len(ev)), key=lambda i: state.units[i].n, default=None)
            state.evidence_without_largest[r] = math.fsum(x for i, x in enumerate(ev) if i != big)
            state.pooled[r] = pooled_gain(state.units, r)
        signs = [u.counted and (u.mean_scores[rivals[0]] or 0) > 0 for u in state.units]
        state.runs = sum(1 for i, v in enumerate(signs) if i == 0 or v != signs[i - 1])


def _lost_or_unchecked(state: ClaimState, rivals: Sequence[str], c: Cohort) -> str:
    """Whether it is lost whatever is still brought, or only for want of a proof."""
    waits = {u.why for u in state.units if u.why.startswith(f"{NO_PROOF} yet")}
    for r in rivals:
        wins, evidence = state.wins[r], state.evidence[r]
        for u in state.units:
            m, (status, why) = u.mean_scores[r], c.statuses[u.slot]
            open_ = (status == UNCONFIRMED and u.why == why) or (
                u.why in waits and status in (*COUNTED, UNCONFIRMED)
            )
            if open_ and m is not None:
                wins += m > 0
                evidence += m - min(-state.missed_charge, m)
        if wins < state.needed_wins or evidence < state.needed_evidence:
            return "not supported"
    if waits:
        return f"not judged yet: {min(waits)}"
    return "not checked: it takes your own --tsa-ca and --public-log"


# --------------------------------------------------------------------------- printing
# characters that Python calls printable and that a page shows as nothing or as a space
_BLANK = re.compile(
    "[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u2800\u3164\ufe00-\ufe0f\uffa0"
    "\U000e0100-\U000e01ef]"
)


def one_line(text: object, limit: int = 500) -> str:
    """Any text on one line, with one space for each run of blank or invisible characters."""
    line = "".join(c if c.isprintable() else " " for c in _BLANK.sub(" ", str(text)))
    line = " ".join(line.split())
    return line if len(line) <= limit else line[:limit] + " [cut]"


def plain(text: object) -> str:
    """Words that may be the operator's, printed as words: no heading, table cell or HTML."""
    return re.sub(r"([\\`*_\[\]<>|~#&!])", r"\\\1", one_line(text))


def quoted(text: object) -> str:
    """A sentence of the operator's, in quotation marks and with its links switched off."""
    words = plain(str(text).replace('"', "'"))
    return '"' + re.sub(r"(?i):(?=//)|(?<=www)\.|@", lambda m: "\\" + m[0], words) + '"'


def code(text: object) -> str:
    """A name in a code span, so that it is seen where the operator's text begins and ends."""
    return f"`{one_line(text).replace('`', chr(39))}`"


def render(rep: Report) -> str:
    """The status page. Generated from the files and the calendar, never from run logs."""
    out = [f"# Forecast ledger status\n\n**{NOTICE}**\n"]
    out.append(f"{rep.entries} entries; head `{rep.head}`.\n")
    out += [f"- {p}" for p in rep.provenance]
    out.append("")
    out += _integrity(rep)
    out += [f"- {plain(n)}" for n in rep.notes]
    for c in rep.cohorts:
        out += _cohort_head(c)
        tally: dict[str, int] = {}
        for status, _ in c.statuses.values():
            tally[status] = tally.get(status, 0) + 1
        out.append("Slots: " + ", ".join(f"{k} {v}" for k, v in sorted(tally.items())) + ".\n")
        out.append("| Slot | Window start | Status | Scored | Detail |\n|---|---|---|---|---|")
        for s in c.slots:
            status, why = c.statuses[s.index]
            why = plain(why)
            if s.index in c.gaps_recorded:
                why += f"; operator says: {quoted(c.gaps_recorded[s.index])}"
            done = "yes" if s.index in c.scored else "no"
            out.append(f"| {s.index} | {s.start:%Y-%m-%d} | {status} | {done} | {why} |")
        if rep.whole is not None and rep.whole.void and not rep.void:
            out.append(
                f"\n**THE WHOLE LEDGER IS VOID. Below is how it stood before entry {rep.before}, "
                "and not its result.**"
            )
        for cl in c.claims:
            out.append(f"\n### Claim {code(cl.id)}: {plain(cl.verdict)}\n")
            if cl.verdict.startswith("not computed"):
                if rep.void:
                    out.append("**Void. Read this as a failed claim, not as an untested one.**")
                continue
            if "undecided" in cl.verdict:
                out.append("**No result. This claim has not been tested to its registered end.**")
            elif "not supported: " in cl.verdict:
                out.append("**Stopped before its registered look, which counts as not supported.**")
            out += _claim_lines(cl)
            if cl.on_own_catalog is not None:
                mine = cl.on_own_catalog
                same = "the same" if mine.verdict == cl.verdict else "**A DIFFERENT VERDICT**"
                out.append(f"\nOn YOUR scoring catalogue: {plain(mine.verdict)} ({same}).\n")
                out += _claim_lines(mine)
    return "\n".join(out) + "\n"


def _cohort_head(c: CohortReport) -> list[str]:
    out = []
    out.append(f"\n## Cohort {c.cohort} ({code(c.mode)})\n")
    if c.mode == "dry-run":
        out.append("**DRY RUN on past data. Nothing here was forecast in advance.**\n")
    out.append(f"Terms, fixed by the rule: {', '.join(f'{k} {x:g}' for k, x in TERMS.items())}.\n")
    if c.stop is not None:
        meaning = (
            "the operator reserved the right to stop without a result, which can hide a loss"
            if c.stop == STOPS[0]
            else "stopping does not avoid a defeat"
        )
        out.append(f"A stop before the registered look reads as {plain(c.stop)}: {meaning}.\n")
    if c.closed:
        out.append(f"**Stopped by the operator, who says:** {quoted(c.closed)}\n")
    return out


def _integrity(rep: Report) -> list[str]:
    out = []
    if rep.before is not None:
        out.append(
            f"**Only the entries before entry {rep.before} were read, as the checker asked. This "
            "is not the state of the whole ledger.**\n"
        )
        out += _rest(rep)
    if rep.void:
        out.append(
            "**INTEGRITY FAILED. Read this ledger as failed, not as untested.** No claim gets a "
            "verdict. The operator can bring this about at any time, for example after seeing that "
            "a claim is lost, so it is never a neutral outcome.\n"
        )
        out += [f"- {plain(p)}" for p in rep.problems]
        out += [f"- **{x}**" for x in rep.lost]
        out += ["", _how_it_stood(rep), ""]
    elif rep.problems:
        unjudged = any(x.verdict.startswith("not computed") for c in rep.cohorts for x in c.claims)
        what = "A cohort could not be judged." if unjudged else "No verdict rests on this fault."
        out.append(f"**{what}**\n")
        out += [f"- {plain(p)}" for p in rep.problems]
    else:
        out.append(
            "Integrity: the files agree with each other. That alone does not show when they were "
            "written or that the catalogues are genuine."
        )
    return out


def _rest(rep: Report) -> list[str]:
    """What a shortened page has to say about everything that it does not show."""
    out = []
    if rep.left_out:
        tally: dict[str, int] = {}
        for e in rep.left_out:
            tally[e.kind] = tally.get(e.kind, 0) + 1
        kinds = ", ".join(f"{k} {n}" for k, n in sorted(tally.items()))
        span = f"{rep.left_out[0].seq} to {rep.left_out[-1].seq}"
        out.append(f"- Left out, and part of the chain: entries {span} ({kinds}).")
    if rep.strays:
        names = ", ".join(code(one_line(x, 60)) for x in rep.strays[:5])
        out.append(
            f"- **In chain/ but NOT part of the chain: {len(rep.strays)} files ({names}).** Each "
            "may be another version of an entry. Only your listing of the public log can tell."
        )
    if (whole := rep.whole) is not None:
        said = "holds together" if not whole.void else "is VOID: INTEGRITY FAILED"
        out.append(f"- **The whole ledger, {whole.entries} entries, {said}.**")
        out += [f"  - {plain(p)}" for p in whole.problems[:5]]
        out += [f"  - **{x}**" for x in whole.lost]
        out += [
            f"  - cohort {c.cohort}, claim {code(x.id)}, on the whole ledger: {plain(x.verdict)}"
            for c in whole.cohorts
            for x in c.claims
        ]
        out += [
            f"  - cohort {c.cohort}, claim {code(x.id)}, on YOUR scoring catalogue: "
            f"**{plain(x.on_own_catalog.verdict)}**"
            for c in whole.cohorts
            for x in c.claims
            if x.on_own_catalog is not None
        ]
    return [*out, ""]


def _how_it_stood(rep: Report) -> str:
    if rep.first_fault is None:
        return (
            "No entry is at fault by itself; the fault lies in a file that no entry names or in "
            f"the public log. To judge the entries alone, add `--before {rep.entries + 1}`."
        )
    if rep.first_fault == 1:
        return (
            "The fault is in entry 1 or in a file that it names, so there is nothing before it. A "
            "damaged or missing file may have been changed later than the entry that names it."
        )
    return (
        f"The first entry at fault is **entry {rep.first_fault}**. To see how the ledger stood "
        f"before it, add `--before {rep.first_fault}`. A damaged or missing file may have been "
        "changed later than the entry that names it."
    )


def _claim_lines(cl: ClaimState) -> list[str]:
    out = [f"{len(cl.units)} of {cl.needed_units} region-months with an earthquake."]
    if cl.needed_units > cl.reachable:
        out.append(f"The term holds at most {cl.reachable}, so this claim can never be decided.")
    if not cl.final:
        return [*out, "Wins are not shown before the single registered look."]
    for r in cl.wins:
        out.append(
            f"- against {code(r)}: {cl.wins[r]} wins (needs {cl.needed_wins}), evidence "
            f"{cl.evidence[r]:+.2f} nats (needs {cl.needed_evidence:.2f}; "
            f"{cl.evidence_without_largest[r]:+.2f} without the busiest unit)"
        )
        gain = cl.pooled.get(r)
        if gain is not None:
            out.append(
                f"  - descriptive, decides nothing: {gain[0]:+.3f} +/- {gain[1]:.3f} nats per "
                f"event over {gain[2]} counted units (rough 95 % interval, too narrow when "
                "one unit holds most of the events)"
            )
    lost = sum(not u.counted for u in cl.units)
    out.append(
        f"- {lost} units counted as losses because a slot failed, each charged at least "
        f"{cl.missed_charge:g} nats; {cl.runs} runs"
    )
    return out


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Verify a prospective forecast ledger.")
    ap.add_argument("ledger", type=Path)
    ap.add_argument("--public-log", type=Path, help="your own listing of the public log (JSONL)")
    ap.add_argument("--tsa-ca", type=Path, help="authority certificate you obtained yourself")
    ap.add_argument("--openssl", help="path of an OpenSSL, if the default one is LibreSSL")
    ap.add_argument(
        "--scoring-catalog", action="append", default=[], metavar="REGION=FILE",
        help="your own ComCat GeoJSON over every scored window; may be repeated",
    )  # fmt: skip
    ap.add_argument(
        "--before", type=int, metavar="ENTRY",
        help="read only the entries before this one, to see how the ledger stood then",
    )  # fmt: skip
    args = ap.parse_args(argv)
    if args.before is not None and args.before < 2:
        ap.error("--before takes the number of an entry after the first")
    if not (args.ledger / "chain").is_dir():
        ap.error(f"{args.ledger} is not a ledger: it has no chain directory")
    if args.tsa_ca and not args.tsa_ca.is_file():
        ap.error(f"--tsa-ca: there is no file {args.tsa_ca}")
    if args.openssl and shutil.which(args.openssl) is None:
        ap.error(f"--openssl: {args.openssl} is not a program")
    regions = {
        r for e in read_chain(args.ledger)[0]
        if e.kind == "registration" and isinstance(e.body.get("regions"), dict)
        for r in e.body["regions"]
    }  # fmt: skip
    own: dict[str, list[bytes]] = {}
    log = None
    try:
        for item in args.scoring_catalog:
            region, sep, name = item.partition("=")
            if not sep:
                ap.error("--scoring-catalog takes REGION=FILE")
            if regions and region not in regions:  # unused, it would pass for a comparison
                ap.error(f"--scoring-catalog: no region {region!r}; it has {sorted(regions)}")
            own.setdefault(region, []).append(read_catalog(Path(name)))
        if args.public_log:
            log = read_public_log(args.public_log)
    except LedgerError as exc:
        ap.error(str(exc))
    rep = Verifier(
        args.ledger,
        public_log=log,
        tsa_ca=args.tsa_ca,
        own_catalogs=own,
        openssl=args.openssl,
        before=args.before,
    ).run()
    if hasattr(sys.stdout, "reconfigure"):  # a name that the terminal cannot show is no traceback
        sys.stdout.reconfigure(errors="backslashreplace")
    sys.stdout.write(render(rep))
    return 1 if rep.problems else 0


if __name__ == "__main__":
    sys.exit(main())

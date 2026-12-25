"""Check a prospective ledger from its files. Standard library only; nothing else to install.

    python3 verify-c01.py LEDGER_DIR [--public-log listing.jsonl] [--tsa-ca ca.pem]

RESEARCH, NOT AN ALERT. The forecasts in a ledger are research records and must not be used to
decide anything about safety.

This one file is the definition of the ledger's rules: the hash chain, the slot statuses, the
score and the decision. A copy is placed in every ledger as ``verify-c01.py`` (one per
cohort) and its sha256 is written into the registration, so the rule cannot change once the
first window has opened.

What it can establish from the files alone: nothing was edited, which slots are missing, what
every score is, and (with ``openssl``) when a timestamp authority saw each entry.

What it cannot establish from the files alone: that an entry was *public* before its window
opened, and that no other version was sealed for the same slot. An operator could hold several
private ledgers and reveal the best. That needs a listing of the public log which the checker
obtained independently (``--public-log``). Without one every slot is reported as ``unconfirmed``
and no claim can succeed.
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
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

FORMAT = "rupture-ledger/1"
NOTICE = "Research record. Not an alert and not advice. Do not use it for safety decisions."
GENESIS = "0" * 64
KINDS = ("registration", "issue", "gap", "score", "closure")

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
UNREGISTERED = "registered_too_late"
COUNTED = (ON_TIME, DRY_RUN)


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


def when(text: str) -> datetime:
    t = datetime.fromisoformat(text)
    if t.tzinfo is None:
        msg = f"timestamp without a timezone: {text}"
        raise LedgerError(msg)
    return t.astimezone(UTC)


def iso(t: datetime) -> str:
    return t.astimezone(UTC).isoformat()


def read_payload(root: Path, ref: Mapping[str, Any]) -> bytes:
    """Decompress a payload and refuse it unless it hashes to what the chain recorded."""
    path = (root / str(ref["path"])).resolve()
    if not path.is_relative_to(root.resolve()):
        msg = f"payload path leaves the ledger: {ref['path']}"
        raise LedgerError(msg)
    try:
        data = gzip.decompress(path.read_bytes())
    except (OSError, EOFError) as exc:
        msg = f"payload {ref['path']} cannot be read: {exc}"
        raise LedgerError(msg) from exc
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
    return sorted((root / "chain").glob("*.json"))


def read_chain(root: Path) -> tuple[list[Entry], list[str]]:
    """Every entry in order, plus every way in which the chain is broken."""
    entries: list[Entry] = []
    problems: list[str] = []
    prev = GENESIS
    for i, path in enumerate(chain_files(root), start=1):
        raw = path.read_bytes()
        try:
            doc = json.loads(raw)
        except ValueError as exc:
            problems.append(f"{path.name}: not JSON ({exc})")
            break
        if path.name != f"{i:06d}.json" or doc.get("seq") != i:
            problems.append(f"{path.name}: expected entry {i}; an entry was removed or renamed")
        if canonical(doc) != raw:
            problems.append(f"{path.name}: bytes are not in canonical form")
        if doc.get("prev") != prev:
            problems.append(f"{path.name}: does not follow the entry before it (hash chain broken)")
        if doc.get("format") != FORMAT or doc.get("kind") not in KINDS:
            problems.append(f"{path.name}: unknown format or kind")
        if doc.get("notice") != NOTICE or doc.get("research_only") is not True:
            problems.append(f"{path.name}: the research-only notice is missing")
        prev = sha256(raw)
        entries.append(Entry(i, str(doc.get("kind")), doc.get("body") or {}, prev, path))
    if not entries:
        problems.append("the ledger has no entries")
    return entries, problems


def rule_file(cohort: int) -> str:
    """Each cohort keeps the exact copy of this file that it was registered with."""
    return f"verify-c{cohort:02d}.py"


# --------------------------------------------------------------------------- calendar
@dataclass(frozen=True)
class Slot:
    index: int
    start: datetime
    end: datetime


def calendar(reg: Mapping[str, Any]) -> list[Slot]:
    t0, step = when(reg["t0"]), timedelta(days=int(reg["step_days"]))
    return [Slot(k, t0 + k * step, t0 + (k + 1) * step) for k in range(int(reg["n_slots"]))]


# --------------------------------------------------------------------------- time evidence
def token_time(
    digest: str, token: Path, ca: Path, untrusted: Path | None
) -> tuple[datetime | None, str]:
    """Time in an RFC 3161 token over ``digest``, or ``None`` and the reason it does not count."""
    exe = shutil.which("openssl")
    if exe is None:
        return None, "openssl is not installed, so no timestamp can be checked"
    if not token.exists():
        return None, "no timestamp token"
    if not ca.exists():
        return None, "no authority certificate"
    cmd = [exe, "ts", "-verify", "-digest", digest, "-in", str(token), "-CAfile", str(ca)]
    if untrusted is not None and untrusted.exists():
        cmd += ["-untrusted", str(untrusted)]
    done = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if done.returncode != 0 or "Verification: OK" not in done.stdout + done.stderr:
        return None, "the timestamp token does not verify for this entry"
    text = subprocess.run(
        [exe, "ts", "-reply", "-in", str(token), "-text"],
        capture_output=True, text=True, check=False,
    ).stdout  # fmt: skip
    m = re.search(r"Time stamp:\s*(\w{3})\s+(\d+) (\d\d):(\d\d):(\d\d)(?:\.\d+)? (\d{4}) GMT", text)
    if m is None:
        return None, "the time in the token could not be read"
    month = "JanFebMarAprMayJunJulAugSepOctNovDec".index(m[1]) // 3 + 1
    return (
        datetime(int(m[6]), month, int(m[2]), int(m[3]), int(m[4]), int(m[5]), tzinfo=UTC),
        "ok",
    )


def read_public_log(path: Path) -> list[tuple[str, datetime]]:
    """One JSON object per line: ``{"digest": "<sha256>", "logged_at": "<ISO time>"}``.

    It must hold EVERY entry logged under the identity named in the registration, and it must come
    from the checker's own reading of the public log, never from the ledger's operator.
    """
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            out.append((str(row["digest"]).removeprefix("sha256:"), when(row["logged_at"])))
    return sorted(out, key=lambda r: r[1])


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
    header = json.loads(lines[0])
    if header.get("notice") != NOTICE:
        msg = "a forecast grid lacks the research-only notice"
        raise LedgerError(msg)
    cells, rates = [], []
    shares = header.get("magnitude_shares")
    width = 1 if shares else len(header["magnitude_edges"])
    for line in lines[1:]:
        v = [float(x) for x in line.split(",")]
        if len(v) != width + 2:
            msg = "a forecast grid row has the wrong number of columns"
            raise LedgerError(msg)
        if not all(math.isfinite(x) and x > 0.0 for x in (*v[2:], *(shares or ()))):
            msg = "a forecast grid holds a zero, negative or non-finite rate"
            raise LedgerError(msg)
        cells.append((v[0], v[1]))
        rates.append(tuple(v[2] * x for x in shares) if shares else tuple(v[2:]))
    return Grid(header, tuple(cells), tuple(rates))


def temper(grid: Grid, power: float) -> Grid:
    """The same forecast made less sharp: cell totals to ``power``, overall total unchanged."""
    totals = [math.fsum(r) for r in grid.rates]
    raised = [t**power for t in totals]
    scale = math.fsum(totals) / math.fsum(raised)
    rates = tuple(
        tuple(x * (up * scale / t) for x in row)
        for row, t, up in zip(grid.rates, totals, raised, strict=True)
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
    for feat in json.loads(data)["features"]:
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


def target_bins(
    quakes: Iterable[Quake],
    cells: Sequence[tuple[float, float]],
    reg: Mapping[str, Any],
    slot: Slot,
) -> list[tuple[int, int]]:
    """(cell, magnitude bin) of every target: in the window, in a cell, at or above the floor."""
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
            out.append((cell, j))
    return out


# --------------------------------------------------------------------------- score
@dataclass(frozen=True)
class PairScore:
    """One model against one other in one region and slot.

    ``allocation`` is the summed log ratio of the two *normalised* forecasts at the target
    events, so multiplying either forecast by a constant changes nothing. ``joint`` keeps the
    totals in and is reported only.
    """

    n: int
    allocation: float
    joint: float


def pair_score(a: Grid, b: Grid, targets: Sequence[tuple[int, int]]) -> PairScore:
    ratio = math.fsum(math.log(a.rates[i][j]) - math.log(b.rates[i][j]) for i, j in targets)
    ta, tb = a.total(), b.total()
    n = len(targets)
    return PairScore(n, ratio - n * math.log(ta / tb), ratio - (ta - tb))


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
    wins: dict[str, int] = field(default_factory=dict)
    evidence: dict[str, float] = field(default_factory=dict)
    evidence_without_largest: dict[str, float] = field(default_factory=dict)
    runs: int = 0


@dataclass(frozen=True)
class Cohort:
    """What scoring needs to know about one registration."""

    reg: Mapping[str, Any]
    slots: list[Slot]
    statuses: Mapping[int, tuple[str, str]]
    issues: Mapping[int, Entry]
    scores: Mapping[int, Entry]
    closed: str | None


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


@dataclass
class Report:
    entries: int
    head: str
    problems: list[str]
    notes: list[str]
    cohorts: list[CohortReport]


class Verifier:
    """Reads a ledger directory and derives everything from it. Trusts no computed value in it."""

    def __init__(
        self,
        root: Path,
        *,
        now: datetime | None = None,
        public_log: Sequence[tuple[str, datetime]] | None = None,
        tsa_ca: Path | None = None,
    ) -> None:
        self.root = root
        self.now = now or datetime.now(tz=UTC)
        self.public_log = public_log
        self.tsa_ca = tsa_ca
        self.problems: list[str] = []
        self.notes: list[str] = []
        self.entries: list[Entry] = []
        self._grids: dict[str, Grid | None] = {}

    # ----------------------------------------------------------------- top level
    def run(self) -> Report:
        self.entries, broken = read_chain(self.root)
        self.problems += broken
        cohorts: list[CohortReport] = []
        if not broken:
            regs = [e for e in self.entries if e.kind == "registration"]
            if [e.body.get("cohort") for e in regs] != list(range(1, len(regs) + 1)):
                self.problems.append("cohorts are not numbered 1, 2, 3, ... in the chain")
            else:
                self._check_all_payloads()
                cohorts = [self._cohort(e) for e in regs]
        head = self.entries[-1].digest if self.entries else GENESIS
        if self.public_log is None:
            self.notes.append(
                "No independent public-log listing was given, so publication before the window "
                "and uniqueness are NOT CHECKED."
            )
        return Report(len(self.entries), head, self.problems, self.notes, cohorts)

    def _check_all_payloads(self) -> None:
        listed: set[str] = set()

        def walk(node: Any) -> None:
            if isinstance(node, Mapping):
                if "sha256" in node and "path" in node:
                    listed.add(str(node["path"]))
                    try:
                        read_payload(self.root, node)
                    except LedgerError as exc:
                        self.problems.append(str(exc))
                else:
                    for v in node.values():
                        walk(v)
            elif isinstance(node, list):
                for v in node:
                    walk(v)

        for e in self.entries:
            walk(e.body)
        on_disk = {str(p.relative_to(self.root)) for p in (self.root / "payloads").rglob("*.gz")}
        for extra in sorted(on_disk - listed):
            self.problems.append(f"payload {extra} is in the directory but not in the chain")

    # ----------------------------------------------------------------- when was it sealed
    def _witness(self, e: Entry, reg: Mapping[str, Any]) -> tuple[datetime | None, str]:
        ca = self.tsa_ca or self.root / "witness" / "tsa-ca.pem"
        if self.tsa_ca is None and ca.exists() and sha256(ca.read_bytes()) != reg["tsa_ca_sha256"]:
            return None, "the stored authority certificate is not the registered one"
        token = self.root / "witness" / f"{e.seq:06d}.tsr"
        return token_time(e.digest, token, ca, self.root / "witness" / "tsa.crt")

    def _published(self, e: Entry) -> datetime | None:
        assert self.public_log is not None
        return min((t for d, t in self.public_log if d == e.digest), default=None)

    def _status(
        self, slot: Slot, issues: list[Entry], reg: Mapping[str, Any], since: datetime | None
    ) -> tuple[str, str]:
        if slot.start > self.now and not issues:
            return PENDING, "the window has not opened"
        if not issues:
            return MISSING, "no forecast was sealed for this slot"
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

    def _evidence(
        self, slot: Slot, e: Entry, reg: Mapping[str, Any], since: datetime | None
    ) -> tuple[str, str]:
        """On time means sealed, public and the only one, all before the window opened."""
        sealed, why = self._witness(e, reg)
        if sealed is None:
            return UNWITNESSED, why
        if sealed >= slot.start:
            return LATE, f"sealed at {iso(sealed)}, after the window opened"
        if self.public_log is None:
            return UNCONFIRMED, f"sealed at {iso(sealed)}; publication not checked"
        shown = self._published(e)
        if shown is None or shown >= slot.start:
            return UNPUBLISHED, "not in the public log before the window opened"
        known = {x.digest for x in self.entries}
        lo = since or datetime.min.replace(tzinfo=UTC)
        if any(lo <= t < slot.start and d not in known for d, t in self.public_log):
            return NOT_UNIQUE, "the public log holds an entry that this ledger does not disclose"
        return ON_TIME, f"sealed at {iso(sealed)}, public at {iso(shown)}"

    # ----------------------------------------------------------------- one cohort
    def _cohort(self, e: Entry) -> CohortReport:
        reg = e.body
        cohort, slots = int(reg["cohort"]), calendar(reg)
        dry = reg["mode"] == "dry-run"
        mine = [x for x in self.entries if x.body.get("cohort") == cohort]
        registered = None if dry else self._witness(e, reg)[0]
        notice = when(reg["t0"]) - timedelta(days=int(reg["min_notice_days"]))
        early = dry or (registered is not None and registered <= notice)
        if early and not dry and self.public_log is not None:
            shown = self._published(e)
            early = shown is not None and shown <= notice
        copy = self.root / rule_file(cohort)
        if not copy.exists() or sha256(copy.read_bytes()) != reg["verifier_sha256"]:
            self.problems.append(f"cohort {cohort}: {copy.name} is not the registered rule")
        if sha256(Path(__file__).read_bytes()) != reg["verifier_sha256"]:
            self.notes.append(f"cohort {cohort} is governed by {copy.name}; run that file for it")
        self._check_registration(cohort, reg)
        statuses: dict[int, tuple[str, str]] = {}
        gaps = {int(x.body["slot"]): str(x.body["reason"]) for x in mine if x.kind == "gap"}
        for s in slots:
            issues = [x for x in mine if x.kind == "issue" and int(x.body["slot"]) == s.index]
            since = slots[s.index - 1].start if s.index else None
            status = self._status(s, issues, reg, since)
            if not early and status[0] not in (PENDING, MISSING):
                status = UNREGISTERED, f"no proof of registration {reg['min_notice_days']} d ahead"
            statuses[s.index] = status
            if status[0] == MISSING and s.index not in gaps:
                self.notes.append(
                    f"cohort {cohort} slot {s.index}: gap not recorded by the operator"
                )
            if s.index in gaps and issues:
                self.problems.append(f"cohort {cohort} slot {s.index}: both a gap and a forecast")
        scores: dict[int, Entry] = {}
        for x in mine:
            if x.kind == "score" and scores.setdefault(int(x.body["slot"]), x) is not x:
                self.notes.append(f"entry {x.seq}: later rescore, shown but never used")
        closed = next((str(x.body["reason"]) for x in mine if x.kind == "closure"), None)
        issued = {int(x.body["slot"]): x for x in reversed(mine) if x.kind == "issue"}
        unchecked = [
            k for k, x in scores.items() if k in issued and not x.body["reproduction_checked"]
        ]
        if unchecked:
            self.notes.append(f"cohort {cohort}: slots {unchecked} were scored without a re-run")
        due = timedelta(days=int(reg["score_lag_days"]) + 14)
        overdue = [s.index for s in slots if s.end + due < self.now and s.index not in scores]
        if overdue:
            self.notes.append(f"cohort {cohort}: scoring is overdue for slots {overdue}")
        ctx = Cohort(reg, slots, statuses, issued, scores, closed)
        claims = [self._claim(c, ctx) for c in reg["claims"]]
        return CohortReport(
            cohort, reg["mode"], registered, closed, statuses, slots, gaps, set(scores), claims
        )

    def _check_registration(self, cohort: int, reg: Mapping[str, Any]) -> None:
        share = cohort_alpha(cohort, reg["alpha_total"])
        if math.fsum(c["alpha"] for c in reg["claims"]) > share * (1 + 1e-9):
            self.problems.append(f"cohort {cohort}: claims spend more than their error budget")
        first = next(e.body for e in self.entries if e.kind == "registration")
        if reg["alpha_total"] != first["alpha_total"]:
            self.problems.append(f"cohort {cohort}: the ledger-wide error budget was changed")
        for c in reg["claims"]:
            if c["wins_needed"] != wins_needed(c["n_units"], c["alpha"]):
                self.problems.append(f"cohort {cohort}: claim {c['id']} states a wrong win count")

    # ----------------------------------------------------------------- one claim
    def grid(
        self, ref: Mapping[str, Any], region: str, reg: Mapping[str, Any], s: Slot
    ) -> Grid | None:
        key = str(ref["path"])
        if key not in self._grids:
            while len(self._grids) >= 6:  # a national grid is large; keep only the current few
                self._grids.pop(next(iter(self._grids)))
            self._grids[key] = None
            try:
                g = parse_grid(read_payload(self.root, ref))
                want = {
                    "region": region, "window_start": iso(s.start), "window_end": iso(s.end),
                    "magnitude_edges": reg["regions"][region]["magnitude_edges"],
                }  # fmt: skip
                bad = [k for k, v in want.items() if g.header.get(k) != v]
                if bad or cells_sha256(g.cells) != reg["regions"][region]["cells_sha256"]:
                    msg = f"grid {key} is not on the registered grid ({', '.join(bad) or 'cells'})"
                    raise LedgerError(msg)
                self._grids[key] = g
            except (LedgerError, ValueError, KeyError, IndexError) as exc:
                self.problems.append(f"{key}: {exc}")
        return self._grids[key]

    def _model_grid(self, model: str, region: str, s: Slot, c: Cohort) -> Grid | None:
        spec = c.reg["models"][model]
        if spec["type"] == "tempered":
            base = self._model_grid(spec["base"], region, s, c)
            return None if base is None else temper(base, float(spec["power"]))
        ref = c.issues[s.index].body["forecasts"].get(region, {}).get(model, {})
        return self.grid(ref, region, c.reg, s) if "sha256" in ref else None

    def _claim(self, claim: Mapping[str, Any], c: Cohort) -> ClaimState:
        rivals = [claim["reference"], *claim["controls"]]
        state = ClaimState(
            claim["id"], "", [], int(claim["n_units"]), int(claim["wins_needed"]),
            math.log(1 / claim["alpha"]),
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
                    u = self._unit(claim, region, s, c)
                    if u is not None:
                        state.units.append(u)
        self._summarise(state, rivals)
        if len(state.units) >= state.needed_units:
            won = all(
                state.wins[r] >= state.needed_wins and state.evidence[r] >= state.needed_evidence
                for r in rivals
            )
            state.verdict = "supported" if won else "not supported"
        elif c.closed is not None:
            state.verdict = "undecided: the operator stopped the cohort"
        elif complete:
            state.verdict = "undecided: too few region-months with an earthquake"
        else:
            state.verdict = "running"
        if c.reg["mode"] == "dry-run":
            state.verdict = f"DRY RUN, not evidence: {state.verdict}"
        return state

    def _targets(self, region: str, s: Slot, c: Cohort) -> list[tuple[int, int]]:
        spec, cat = c.reg["regions"][region], c.scores[s.index].body["catalogs"][region]
        if when(cat["fetched_at"]) < s.end + timedelta(days=int(c.reg["score_lag_days"])):
            self.problems.append(f"slot {s.index} {region}: scored before the registered lag")
        rows = read_payload(self.root, spec["cells"]).decode().split()
        cells = [(float(a), float(b)) for a, b in (x.split(",") for x in rows)]
        if cells_sha256(cells) != spec["cells_sha256"]:
            self.problems.append(f"{region}: the registered cells do not match their hash")
        return target_bins(parse_comcat(read_payload(self.root, cat), spec), cells, spec, s)

    def _unit(self, claim: Mapping[str, Any], region: str, s: Slot, c: Cohort) -> Unit | None:
        """A region and slot with at least one target; ``None`` when no target occurred."""
        targets = self._targets(region, s, c)
        if not targets:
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
                got = pair_score(a, b, targets)
                means[r] = got.allocation / got.n
                joint = got.joint if r == claim["reference"] else joint
            models = c.reg["models"]
            used = {models[m].get("base", m) for m in (claim["model"], *rivals)}
            if used & {
                x.split("/", 1)[1]
                for x in c.scores[s.index].body["not_reproduced"]
                if x.startswith(f"{region}/")
            }:
                counted, why = False, "a forecast could not be reproduced from its sealed inputs"
        return Unit(s.index, region, len(targets), counted, why, means, joint)

    @staticmethod
    def _summarise(state: ClaimState, rivals: list[str]) -> None:
        """Wins and evidence. A unit that does not count is a loss and can never add evidence."""
        for r in rivals:
            wins, ev = 0, []
            for u in state.units:
                m = u.mean_scores[r]
                wins += u.counted and m is not None and m > 0
                ev.append((0.0 if m is None else m) if u.counted else min(0.0, m or 0.0))
            state.wins[r], state.evidence[r] = wins, math.fsum(ev)
            big = max(range(len(ev)), key=lambda i: state.units[i].n, default=None)
            state.evidence_without_largest[r] = math.fsum(x for i, x in enumerate(ev) if i != big)
        signs = [u.counted and (u.mean_scores[rivals[0]] or 0) > 0 for u in state.units]
        state.runs = sum(1 for i, v in enumerate(signs) if i == 0 or v != signs[i - 1])


# --------------------------------------------------------------------------- printing
def render(rep: Report) -> str:
    """The status page. Generated from the files and the calendar, never from run logs."""
    out = [f"# Forecast ledger status\n\n**{NOTICE}**\n"]
    out.append(f"{rep.entries} entries; head `{rep.head}`.\n")
    if rep.problems:
        out.append("**INTEGRITY FAILED.**\n")
        out += [f"- {p}" for p in rep.problems]
    else:
        out.append("Integrity: every hash and the whole chain check out.")
    out += [f"- {n}" for n in rep.notes]
    for c in rep.cohorts:
        out.append(f"\n## Cohort {c.cohort} ({c.mode})\n")
        if c.mode == "dry-run":
            out.append("**DRY RUN on past data. Nothing here was forecast in advance.**\n")
        if c.closed:
            out.append(f"**Stopped by the operator: {c.closed}**\n")
        tally: dict[str, int] = {}
        for status, _ in c.statuses.values():
            tally[status] = tally.get(status, 0) + 1
        out.append("Slots: " + ", ".join(f"{k} {v}" for k, v in sorted(tally.items())) + ".\n")
        out.append("| Slot | Window start | Status | Scored | Detail |\n|---|---|---|---|---|")
        for s in c.slots:
            status, why = c.statuses[s.index]
            why = (
                f"{why}; operator says: {c.gaps_recorded[s.index]}"
                if s.index in c.gaps_recorded
                else why
            )
            done = "yes" if s.index in c.scored else "no"
            out.append(f"| {s.index} | {s.start:%Y-%m-%d} | {status} | {done} | {why} |")
        for cl in c.claims:
            out.append(f"\n### Claim {cl.id}: {cl.verdict}\n")
            out.append(f"{len(cl.units)} of {cl.needed_units} region-months with an earthquake.")
            if "running" in cl.verdict:
                out.append("Wins are not shown until the single registered look.")
                continue
            for r in cl.wins:
                out.append(
                    f"- against {r}: {cl.wins[r]} wins (needs {cl.needed_wins}), evidence "
                    f"{cl.evidence[r]:+.2f} nats (needs {cl.needed_evidence:.2f}; "
                    f"{cl.evidence_without_largest[r]:+.2f} without the busiest unit)"
                )
            lost = sum(not u.counted for u in cl.units)
            out.append(f"- {lost} units counted as losses because a slot failed; {cl.runs} runs")
    return "\n".join(out) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Verify a prospective forecast ledger.")
    ap.add_argument("ledger", type=Path)
    ap.add_argument("--public-log", type=Path, help="your own listing of the public log (JSONL)")
    ap.add_argument("--tsa-ca", type=Path, help="authority certificate you obtained yourself")
    args = ap.parse_args(argv)
    log = read_public_log(args.public_log) if args.public_log else None
    rep = Verifier(args.ledger, public_log=log, tsa_ca=args.tsa_ca).run()
    sys.stdout.write(render(rep))
    return 1 if rep.problems else 0


if __name__ == "__main__":
    sys.exit(main())

"""A small ledger over a 1-degree box around Ridgecrest, cut from the committed real fixture."""

from __future__ import annotations

import gzip
import json
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from rupture.adapters.catalogs.comcat import query_url
from rupture.domain import MagnitudePolicy, Region, TectonicSetting
from rupture.prospective import verifier as v
from rupture.prospective.ledger import Claim, Ledger, Plan, RegionPlan
from rupture.prospective.snapshot import cut

REPO = Path(__file__).resolve().parents[3]
FIXTURE = REPO / "tests/fixtures/forecasting/comcat-california-2018-2019-m3.geojson"
R = "ridgecrest-box"
T0 = datetime(2019, 7, 1, tzinfo=UTC)
LATE = datetime(2026, 9, 3, tzinfo=UTC)
SKIPPED = 2


def region() -> Region:
    return Region(
        id=R,
        name="test box",
        polygon=((-118.2, 35.2), (-117.2, 35.2), (-117.2, 36.2), (-118.2, 36.2)),
        depth_max_km=30.0,
        tectonic_setting=TectonicSetting.TRANSFORM,
        target_min_magnitude=3.45,
        magnitude_policy=MagnitudePolicy.NETWORK_PREFERRED_AS_MW,
    )


def plan(raw: bytes, **changes) -> Plan:
    start, base_end = datetime(2018, 1, 1, tzinfo=UTC), datetime(2019, 6, 1, tzinfo=UTC)
    base = cut(raw, start, base_end, fetched_at=base_end, note="").raw
    models = {
        "narrow": {
            "type": "smoothed-poisson",
            "gap_rule": "declared-empty",
            "regions": {R: {"mc": 3.0, "sigma_deg": 0.1}},
        },
        "broad": {
            "type": "smoothed-poisson",
            "gap_rule": "declared-empty",
            "regions": {R: {"mc": 3.0, "sigma_deg": 1.0}},
        },
        "broad-soft": {"type": "tempered", "base": "broad", "power": 0.9},
    }
    fields = {
        "mode": "dry-run",
        "t0": T0,
        "regions": [RegionPlan(region(), start, base, base_end, 3.0)],
        "models": models,
        "claims": [Claim("narrow-beats-broad", "narrow", "broad", (R,), 6, ("broad-soft",))],
        "code_commit": "test",
        "n_slots": 6,
    }
    return Plan(**{**fields, **changes})


def snapshot(raw: bytes, at: datetime):
    return {R: cut(raw, datetime(2019, 6, 1, tzinfo=UTC), at, fetched_at=at, note="test")}


def scoring(raw: bytes, s: v.Slot, at: datetime = LATE):
    return {R: cut(raw, s.start, s.end, fetched_at=at, note="test")}


@pytest.fixture(scope="session")
def raw() -> bytes:
    return FIXTURE.read_bytes()


@pytest.fixture(scope="session")
def _finished(raw, tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("ledger")
    led = Ledger(root)
    led.register(plan(raw), T0 - timedelta(days=14))
    slots = v.calendar(led.registration())
    for s in slots:
        if s.index != SKIPPED:
            at = s.start - timedelta(hours=6)
            led.issue(snapshot(raw, at), at)
    for s in slots:
        led.score(s.index, scoring(raw, s), LATE)
    return root


@pytest.fixture
def finished(_finished, tmp_path) -> Path:
    """A private copy of the finished dry-run ledger, free to be tampered with."""
    return Path(shutil.copytree(_finished, tmp_path / "ledger"))


@pytest.fixture
def live(raw, tmp_path, monkeypatch) -> SimpleNamespace:
    """A prospective-mode ledger with a stand-in for token times: entry number -> time sealed.

    SYNTHETIC evidence of time. The real token check is tested in ``test_seal.py``.
    """
    root = tmp_path / "live"
    led = Ledger(root)
    reg = led.register(live_plan(raw), T0 - timedelta(days=20))
    e = led.issue(snapshot(raw, T0 - timedelta(hours=5)), T0 - timedelta(hours=5))
    sealed = {reg.digest: T0 - timedelta(days=20), e.digest: T0 - timedelta(hours=4)}

    monkeypatch.setattr(v, "token_time", stand_in(sealed))
    return SimpleNamespace(root=root, ledger=led, reg=reg, issue=e, sealed=sealed)


LIVE = {
    "mode": "prospective",
    "code_commit": "c" * 40,
    "container_digest": "sha256:test",
    "tsa_url": "http://tsa.test",
    "tsa_ca_sha256": "0" * 64,
    "tsa_expires": datetime(2040, 1, 1, tzinfo=UTC),
    "public_log_identity": "the-registered-workflow",
}
CA = Path("a-certificate-the-checker-fetched.pem")


def live_plan(raw: bytes, **changes) -> Plan:
    return plan(raw, **{**LIVE, **changes})


def stand_in(sealed):
    def token_time(digest, *_):
        t = sealed.get(digest)
        return (t, "ok") if t else (None, "no token for these bytes")

    return token_time


def comcat(raw: bytes, s: v.Slot, at: datetime):
    """A scoring snapshot as the live command would record it, query included."""
    query = query_url(region(), s.start, s.end, min_magnitude=3.0)
    return {R: cut(raw, s.start, s.end, fetched_at=at, note=query)}


@pytest.fixture(scope="session")
def _term(raw, tmp_path_factory) -> SimpleNamespace:
    root = tmp_path_factory.mktemp("term") / "ledger"
    led = Ledger(root)
    claim = Claim("narrow-beats-broad", "narrow", "broad", (R,), 6)
    reg = led.register(live_plan(raw, claims=[claim]), T0 - timedelta(days=20))
    sealed = {reg.digest: T0 - timedelta(days=20)}
    slots = v.calendar(led.registration())
    todo = [(s.start - timedelta(hours=5), "issue", s) for s in slots]
    todo += [(s.end + timedelta(days=90, hours=1), "score", s) for s in slots]
    for at, what, s in sorted(todo, key=lambda x: x[0]):
        if what == "issue":
            e = led.issue(snapshot(raw, at), at)
        else:
            e = led.score(s.index, comcat(raw, s, at), at)
        sealed[e.digest] = at + timedelta(minutes=10)
    return SimpleNamespace(root=root, sealed=sealed)


@pytest.fixture
def term(_term, tmp_path, monkeypatch) -> SimpleNamespace:
    """A whole prospective-mode term, issued and scored on schedule. Token times are SYNTHETIC."""
    root = Path(shutil.copytree(_term.root, tmp_path / "term"))
    sealed = dict(_term.sealed)
    monkeypatch.setattr(v, "token_time", stand_in(sealed))
    log = [(d, t + timedelta(minutes=10)) for d, t in sealed.items()]
    return SimpleNamespace(root=root, sealed=sealed, log=log)


def rechain(root: Path, edit) -> dict[str, str]:
    """Rewrite entries as a dishonest operator could. Returns old digest -> new digest."""
    prev, moved = v.GENESIS, {}
    for path in v.chain_files(root):
        old = path.read_bytes()
        doc = json.loads(old)
        edit(doc)
        doc["prev"] = prev
        path.write_bytes(v.canonical(doc))
        prev = v.sha256(path.read_bytes())
        moved[v.sha256(old)] = prev
    return moved


def doctor(root: Path, ref: dict, below: float) -> dict:
    """Replace a sealed catalogue by one without its larger events."""
    doc = json.loads(v.read_payload(root, ref))
    doc["features"] = [f for f in doc["features"] if f["properties"]["mag"] < below]
    data = json.dumps(doc).encode()
    (root / ref["path"]).write_bytes(gzip.compress(data))
    return {**ref, "bytes": len(data), "sha256": v.sha256(data)}

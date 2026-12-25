"""A small ledger over a 1-degree box around Ridgecrest, cut from the committed real fixture."""

from __future__ import annotations

import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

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
    p = plan(
        raw,
        mode="prospective",
        container_digest="sha256:test",
        tsa_url="http://tsa.test",
        tsa_ca_sha256="0" * 64,
        public_log_identity="test",
    )
    reg = led.register(p, T0 - timedelta(days=20))
    e = led.issue(snapshot(raw, T0 - timedelta(hours=5)), T0 - timedelta(hours=5))
    sealed = {reg.digest: T0 - timedelta(days=20), e.digest: T0 - timedelta(hours=4)}

    def token_time(digest, *_):
        t = sealed.get(digest)
        return (t, "ok") if t else (None, "no token for these bytes")

    monkeypatch.setattr(v, "token_time", token_time)
    return SimpleNamespace(root=root, ledger=led, reg=reg, issue=e, sealed=sealed)

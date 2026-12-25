"""Every way of changing the record after the fact that the ledger claims to expose."""

from __future__ import annotations

import gzip
import json
from datetime import timedelta

import pytest

from rupture.prospective import verifier as v
from rupture.prospective.ledger import Ledger, RefusedError

from .conftest import SKIPPED, T0

ON = T0 + timedelta(days=1)


def check(root, **kw) -> v.Report:
    return v.Verifier(root, **kw).run()


def test_untouched_ledger_is_clean(finished):
    rep = check(finished)
    assert rep.problems == []
    assert rep.cohorts[0].claims[0].verdict.startswith("DRY RUN, not evidence")


@pytest.mark.parametrize("which", ["narrow.grid.csv", "input.geojson", "scoring.geojson"])
def test_edited_payload_is_caught(finished, which):
    path = next((finished / "payloads").rglob(f"{which}.gz"))
    data = gzip.decompress(path.read_bytes())
    path.write_bytes(gzip.compress(data.replace(b"3", b"4", 1)))
    rep = check(finished)
    assert any("does not match the sha256" in p for p in rep.problems)
    assert rep.cohorts[0].claims[0].verdict == "not computed: integrity failed"
    assert "INTEGRITY FAILED" in v.render(rep)
    assert v.main([str(finished)]) == 1


def test_corrupt_or_missing_payload_is_caught(finished):
    paths = sorted((finished / "payloads").rglob("narrow.grid.csv.gz"))
    paths[0].write_bytes(b"not gzip")
    paths[1].unlink()
    assert sum("cannot be read" in p for p in check(finished).problems) == 2


def test_undeclared_payload_is_caught(finished):
    extra = finished / "payloads/c01/slot-000/better.grid.csv.gz"
    extra.write_bytes(gzip.compress(b"x"))
    assert any("not in the chain" in p for p in check(finished).problems)


def test_payload_path_cannot_leave_the_ledger(finished):
    with pytest.raises(v.LedgerError, match="leaves the ledger"):
        v.read_payload(finished, {"path": "../../etc/passwd", "sha256": ""})


def test_edited_entry_breaks_the_chain(finished):
    path = finished / "chain/000002.json"
    doc = json.loads(path.read_bytes())
    doc["body"]["snapshot_time"] = "2019-06-30T12:00:00+00:00"
    path.write_bytes(v.canonical(doc))
    assert any("hash chain broken" in p for p in check(finished).problems)


def test_removed_entry_is_caught(finished):
    (finished / "chain/000003.json").unlink()
    assert any("removed or renamed" in p for p in check(finished).problems)


def test_removed_notice_is_caught(finished):
    path = v.chain_files(finished)[-1]
    doc = json.loads(path.read_bytes())
    doc["notice"] = "Earthquake warning"
    path.write_bytes(v.canonical(doc))
    assert any("research-only notice" in p for p in check(finished).problems)


def test_changed_rule_is_caught(finished):
    rule = finished / v.rule_file(1)
    rule.write_text(rule.read_text().replace("x > 0.0", "x >= 0.0"))
    assert any("not the registered rule" in p for p in check(finished).problems)


def test_nothing_is_appended_to_a_broken_chain(finished):
    (finished / "chain/000003.json").unlink()
    with pytest.raises(RefusedError, match="chain is broken"):
        Ledger(finished).close("x", ON)


def test_rebuilt_chain_keeps_its_hashes_but_loses_its_proof_of_time(live):
    """Hashes alone cannot stop someone rewriting every entry; the timestamps do."""
    path = live.root / "chain/000002.json"
    doc = json.loads(path.read_bytes())
    doc["body"]["snapshot_time"] = v.iso(T0 - timedelta(hours=1))
    path.write_bytes(v.canonical(doc))
    rep = check(live.root, now=ON)
    assert rep.problems == []
    assert rep.cohorts[0].statuses[0][0] == v.UNWITNESSED


# --------------------------------------------------------------- publication and uniqueness
def log(live, **extra):
    rows = {live.reg.digest: T0 - timedelta(days=19), live.issue.digest: T0 - timedelta(hours=3)}
    return sorted({**rows, **extra}.items(), key=lambda r: r[1])


def status(live, **kw) -> str:
    return check(live.root, now=ON, **kw).cohorts[0].statuses[0][0]


def test_on_time_needs_a_listing_the_checker_obtained(live):
    assert status(live) == v.UNCONFIRMED
    assert status(live, public_log=log(live)) == v.ON_TIME


def test_timely_token_with_a_late_push_is_not_on_time(live):
    late = log(live, **{live.issue.digest: T0 + timedelta(days=29)})
    assert status(live, public_log=late) == v.UNPUBLISHED
    never = [r for r in log(live) if r[0] != live.issue.digest]
    assert status(live, public_log=never) == v.UNPUBLISHED


def test_second_private_version_for_the_slot_is_not_unique(live):
    twin = log(live, **{"f" * 64: T0 - timedelta(hours=2)})
    assert status(live, public_log=twin) == v.NOT_UNIQUE


def test_seal_after_the_window_opened_is_late(live):
    live.sealed[live.issue.digest] = T0
    assert status(live, public_log=log(live)) == v.LATE


def test_registration_must_be_sealed_and_public_ahead(live):
    live.sealed[live.reg.digest] = T0 - timedelta(days=13)
    assert status(live, public_log=log(live)) == v.UNREGISTERED
    live.sealed[live.reg.digest] = T0 - timedelta(days=20)
    hidden = log(live, **{live.reg.digest: T0 - timedelta(days=1)})
    assert status(live, public_log=hidden) == v.UNREGISTERED


# --------------------------------------------------------------- gaps
def test_gap_is_recorded_and_counts_as_a_loss(finished):
    c = check(finished).cohorts[0]
    assert c.statuses[SKIPPED][0] == v.MISSING
    assert c.gaps_recorded == {SKIPPED: "not known"}
    lost = [u for u in c.claims[0].units if not u.counted]
    assert [u.slot for u in lost] == [SKIPPED]


def test_silence_shows_without_any_record(live):
    """Nobody ran anything for a year: the calendar alone reports it."""
    rep = check(live.root, now=T0 + timedelta(days=365))
    assert [rep.cohorts[0].statuses[k][0] for k in range(1, 6)] == [v.MISSING] * 5
    assert sum("gap not recorded" in n for n in rep.notes) == 5
    assert any("scoring is overdue" in n for n in rep.notes)


def test_forfeited_unit_cannot_add_evidence():
    unit = v.Unit(0, "r", 3, False, "late", {"b": 9.0}, None)
    bad = v.Unit(1, "r", 3, False, "late", {"b": -2.0}, None)
    state = v.ClaimState("c", "", [unit, bad], 2, 2, 3.0)
    v.Verifier._summarise(state, ["b"])
    assert (state.wins["b"], state.evidence["b"]) == (0, -2.0)

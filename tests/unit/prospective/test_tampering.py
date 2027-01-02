"""Every way of changing the record after the fact that the ledger claims to expose."""

from __future__ import annotations

import gzip
import json
from datetime import timedelta
from pathlib import Path

import pytest

from rupture.prospective import verifier as v
from rupture.prospective.ledger import Claim, Ledger, RefusedError

from .conftest import CA, LATE, SKIPPED, T0, R, doctor, plan, rechain, scoring, snapshot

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
    paths[2].write_bytes(paths[2].read_bytes()[:10] + b"\xff" * 40)  # a good header, bad contents
    assert sum("cannot be read" in p for p in check(finished).problems) == 3


def test_number_that_json_does_not_allow_is_reported_not_a_traceback(finished):
    path = v.chain_files(finished)[-1]
    path.write_bytes(path.read_bytes().replace(b'"days_late":', b'"days_late":NaN,"x":'))
    assert any("not JSON" in p for p in check(finished).problems)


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


def test_rigged_rule_registered_with_the_cohort_gets_no_verdict(finished):
    rule = finished / v.rule_file(1)
    rule.write_text(rule.read_text().replace("m is not None and m > 0", "m is not None and m > -9"))

    def register_it(doc):
        if doc["kind"] == "registration":
            doc["body"]["verifier_sha256"] = v.sha256(rule.read_bytes())

    rechain(finished, register_it)
    rep = check(finished)
    assert any("neither this file nor one Rupture had published" in p for p in rep.problems)
    assert rep.cohorts[0].claims[0].verdict == "not computed: registered with another rule"
    assert v.main([str(finished)]) == 1
    assert not rule.name.endswith(".py"), "nobody should be invited to run the operator's copy"


def test_rule_of_an_earlier_release_is_sent_to_that_release(finished, raw, monkeypatch):
    """And a later cohort under this rule can still be judged."""
    at = T0 + timedelta(days=400)
    claim = Claim("again", "narrow", "broad", (R,), 20)
    Ledger(finished).register(plan(raw, t0=at + timedelta(days=20), claims=[claim]), at)

    def older(doc):
        if doc["kind"] == "registration" and doc["body"]["cohort"] == 1:
            doc["body"]["verifier_sha256"] = v.sha256(b"older")

    (finished / v.rule_file(1)).write_bytes(b"older")
    rechain(finished, older)
    monkeypatch.setattr(v, "EARLIER_RULES", {v.sha256(b"older"): "v9"})
    rep = check(finished, now=at)
    assert rep.problems == []
    assert any("rule of Rupture v9" in n for n in rep.notes)
    first, second = (c.claims[0].verdict for c in rep.cohorts)
    assert first == "not computed: registered with another rule"
    assert second.endswith("running")


@pytest.mark.parametrize("term", v.TERMS)
def test_registration_on_other_terms_gets_no_verdict(finished, term):
    """The operator writes the registration; the rule, not the operator, sets the terms."""

    def ease(doc):
        if doc["kind"] == "registration":
            doc["body"][term] *= 0.9

    rechain(finished, ease)
    rep = check(finished)
    assert any(f"{term} is " in p for p in rep.problems)
    assert rep.cohorts[0].claims[0].verdict == "not computed: integrity failed"


@pytest.mark.parametrize(
    ("change", "says"),
    [
        ({"alpha": 0.031}, "more than their error budget"),
        ({"alpha": -0.5}, "more than their error budget"),
        ({"wins_needed": 5}, "a wrong win count"),
        ({"regions": [R, R]}, "twice"),
    ],
)
def test_claim_that_breaks_the_rule_gets_no_verdict(finished, change, says):
    def edit(doc):
        if doc["kind"] == "registration":
            doc["body"]["claims"][0].update(change)

    rechain(finished, edit)
    rep = check(finished)
    assert any(says in p for p in rep.problems)
    given = {c.verdict for cohort in rep.cohorts for c in cohort.claims}
    assert given <= {"not computed: integrity failed"}


@pytest.mark.parametrize(
    ("kind", "key"),
    [("issue", "snapshot_time"), ("score", "not_reproduced"), ("score", "catalogs")],
)
def test_malformed_entry_is_reported_not_a_traceback(finished, kind, key):
    def cut_out(doc):
        if doc["kind"] == kind:
            doc["body"].pop(key)

    rechain(finished, cut_out)
    assert any(f"lacks {key}" in p for p in check(finished).problems)
    assert v.main([str(finished)]) == 1


def test_malformed_value_is_reported_not_a_traceback(finished):
    def spoil(doc):
        if doc["kind"] == "issue":
            doc["body"]["snapshot_time"] = 7

    rechain(finished, spoil)
    assert any("cohort 1 cannot be read" in p for p in check(finished).problems)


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
    return check(live.root, now=ON, **{"tsa_ca": CA, **kw}).cohorts[0].statuses[0][0]


def test_on_time_needs_a_certificate_the_checker_fetched(live):
    """The operator names the authority, and a private one signs whatever time it is told."""
    rep = check(live.root, now=ON, public_log=log(live))
    status_, why = rep.cohorts[0].statuses[0]
    assert status_ == v.UNCONFIRMED
    assert "authority not identified" in why


def test_status_page_names_the_rule_the_authority_and_the_identity(live):
    page = v.render(check(live.root, now=ON))
    assert "THE OPERATOR SUPPLIED" in page
    assert "http://tsa.test" in page
    assert "the-registered-workflow" in page
    assert page.count(v.sha256(Path(v.__file__).read_bytes())) == 2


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


def test_token_older_than_its_input_is_not_on_time(live):
    live.sealed[live.issue.digest] = T0 - timedelta(days=10)
    early = log(live, **{live.issue.digest: T0 - timedelta(days=10)})
    assert status(live, public_log=early) == v.INCONSISTENT


def test_forecast_public_before_its_input_was_read_is_not_on_time(live):
    early = log(live, **{live.issue.digest: T0 - timedelta(days=10)})
    assert status(live, public_log=early) == v.INCONSISTENT


@pytest.mark.parametrize("days", [-40, 1, 200])
def test_undisclosed_log_entry_is_a_problem_whatever_its_date(live, days):
    twin = log(live, **{"f" * 64: T0 + timedelta(days=days)})
    rep = check(live.root, now=ON, public_log=twin, tsa_ca=CA)
    assert any("absent from the chain" in p for p in rep.problems)
    assert rep.cohorts[0].claims[0].verdict == "not computed: integrity failed"


def test_log_entry_without_a_time_is_refused(tmp_path):
    """Rekor v2 reports integratedTime 0. Read as 1970 it would be "before the window"."""
    path = tmp_path / "log.jsonl"
    path.write_text('{"digest": "aa", "logged_at": "1970-01-01T00:00:00+00:00"}\n')
    with pytest.raises(v.LedgerError, match="gives no time"):
        v.read_public_log(path)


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
    gone = v.Unit(2, "r", 3, False, "missing", {"b": None}, None)
    state = v.ClaimState("c", "", [unit, bad, gone], 3, 2, 3.0, missed_charge=1.0)
    v.Verifier._summarise(state, ["b"])
    assert (state.wins["b"], state.evidence["b"]) == (0, -4.0)


# --------------------------------------------------------------- the scoring side
def outcome(term, **kw):
    rep = check(term.root, **{"now": LATE, "tsa_ca": CA, "public_log": term.log, **kw})
    return rep, rep.cohorts[0].claims[0]


def test_term_scored_on_schedule_is_accepted(term):
    rep, claim = outcome(term)
    assert rep.problems == []
    assert {s for s, _ in rep.cohorts[0].statuses.values()} == {v.ON_TIME}
    assert all(u.counted for u in claim.units)
    assert (claim.verdict, claim.wins) == ("not supported", {"broad": 5})


def test_rewritten_last_scores_are_exposed_by_the_listing(term):
    """Nothing is chained after the last scores, so only the public log remembers them."""

    def edit(doc):
        if doc["kind"] == "score" and doc["body"]["slot"] == 5:
            ref = doc["body"]["catalogs"][R]
            doc["body"]["catalogs"][R] = doctor(term.root, ref, 3.4)

    for old, new in rechain(term.root, edit).items():
        if old != new:
            term.sealed[new] = term.sealed[old]
            term.log.append((new, term.sealed[old]))
    rep, claim = outcome(term)
    assert any("absent from the chain" in p for p in rep.problems)
    assert claim.verdict == "not computed: integrity failed"


def test_removed_last_score_is_exposed_by_the_listing(term):
    last = v.chain_files(term.root)[-1]
    (term.root / json.loads(last.read_bytes())["body"]["catalogs"][R]["path"]).unlink()
    last.unlink()
    assert any("absent from the chain" in p for p in outcome(term)[0].problems)
    rep, claim = outcome(term, public_log=None)
    assert rep.problems == [], "without a listing a cut-off tail looks like scoring that stopped"
    assert claim.verdict == "undecided: scoring stopped at slot 5"


def score_digest(term, slot) -> str:
    return next(
        e.digest for e in v.read_chain(term.root)[0]
        if e.kind == "score" and e.body["slot"] == slot
    )  # fmt: skip


def test_score_without_a_token_loses_the_slot(term):
    """It used to read "undecided: scoring stopped", so taking a token away undid a loss."""
    del term.sealed[score_digest(term, 1)]
    rep, claim = outcome(term)
    assert any("slot 1: score not accepted" in n for n in rep.notes)
    assert (claim.units[1].counted, claim.units[1].why) == (False, "the score has no proof of time")


def test_score_sealed_or_published_too_late_loses_the_slot(term):
    """An operator who may choose when to score may choose the ComCat revision that suits."""
    d, late = score_digest(term, 1), v.calendar(Ledger(term.root).registration())[1].end
    late += timedelta(days=121)
    on_schedule = term.sealed[d]
    term.sealed[d] = late
    unit = outcome(term)[1].units[1]
    assert (unit.counted, unit.why) == (False, "the score was sealed 31 days after it was due")
    term.sealed[d] = on_schedule
    slow = [(x, late if x == d else t) for x, t in term.log]
    assert outcome(term, public_log=slow)[1].units[1].why.endswith("not in the public log in time")
    unseen = [r for r in term.log if r[0] != d]
    assert not outcome(term, public_log=unseen)[1].units[1].counted


def test_score_sealed_before_the_lag_is_a_problem_whatever_the_ledger_says(term):
    d = score_digest(term, 1)
    term.sealed[d] -= timedelta(days=30)
    assert any("before the registered lag" in p for p in outcome(term)[0].problems)


def test_score_public_before_the_lag_is_a_problem_whatever_its_token_says(term):
    """A token can be made late on purpose; the log then shows that the score already existed."""
    d = score_digest(term, 1)
    early = [(x, t - timedelta(days=80) if x == d else t) for x, t in term.log]
    rep, _ = outcome(term, public_log=early)
    assert any("before the registered lag" in p for p in rep.problems)


def test_score_older_than_its_catalogue_loses_the_slot(term):
    d = score_digest(term, 1)
    term.sealed[d] -= timedelta(minutes=30)
    unit = outcome(term)[1].units[1]
    assert (unit.counted, unit.why) == (
        False,
        "the score was sealed before its catalogue was read",
    )


def test_checkers_own_catalogue_exposes_a_doctored_one(finished, raw):
    """Both runs verify; only an outside catalogue tells them apart."""

    def edit(doc):
        if doc["kind"] == "score" and doc["body"]["slot"] == 0:
            doc["body"]["catalogs"][R] = doctor(finished, doc["body"]["catalogs"][R], 3.4)

    honest = check(finished, own_catalogs={R: [raw]})
    assert not any("target events differ" in n for n in honest.notes)
    assert honest.cohorts[0].claims[0].on_own_catalog.wins == honest.cohorts[0].claims[0].wins
    rechain(finished, edit)
    rep = check(finished, own_catalogs={R: [raw]})
    claim = rep.cohorts[0].claims[0]
    assert rep.problems == []
    assert any(f"slot 0 {R}: target events differ; only in yours: " in n for n in rep.notes)
    assert claim.on_own_catalog.wins == honest.cohorts[0].claims[0].wins
    assert len(claim.units) < len(claim.on_own_catalog.units)
    assert "A DIFFERENT VERDICT" in v.render(rep)
    assert "THE OPERATOR'S WORD" in v.render(check(finished))


@pytest.mark.parametrize(
    ("change", "says"),
    [
        (("minmagnitude=3", "minmagnitude=3.4"), "the magnitude floor"),
        (("starttime=2019-07-01", "starttime=2019-07-08"), "the window"),
        (("maxlatitude=36", "maxlatitude=35"), "the region"),
        (("limit=20000", "limit=5"), "the limit was reached"),
        (("orderby=time-asc", "maxmagnitude=5"), "filters by maxmagnitude"),
        (("earthquake.usgs.gov", "example.org"), "not a ComCat query"),
    ],
)
def test_scoring_query_that_covers_too_little_is_a_problem(term, change, says):
    def edit(doc):
        if doc["kind"] == "score" and doc["body"]["slot"] == 0:
            ref = doc["body"]["catalogs"][R]
            assert change[0] in ref["query"]
            ref["query"] = ref["query"].replace(*change)

    rechain(term.root, edit)
    assert any(says in p for p in check(term.root, now=LATE).problems)


# --------------------------------------------------------------- stopping without saying so
def unscore(root, keep: int) -> None:
    """Take the ledger back to when only the first ``keep`` slots had been scored."""
    for path in v.chain_files(root)[-(6 - keep) :]:
        doc = json.loads(path.read_bytes())
        (root / doc["body"]["catalogs"][R]["path"]).unlink()
        path.unlink()


def test_handover_after_the_last_forecast_is_not_an_abandonment(finished, raw):
    """Cohort 2 must be registered 14 days ahead, while cohort 1 waits for its last scores."""
    unscore(finished, keep=3)
    led = Ledger(finished)
    at = T0 + timedelta(days=30 * 5 + 5)
    led.register(plan(raw, t0=T0 + timedelta(days=180), claims=[]), at)
    now = T0 + timedelta(days=215)
    rep = check(finished, now=now)
    assert rep.cohorts[0].claims[0].verdict.endswith("running")
    page = v.render(rep)
    assert "Wins are not shown" in page
    assert "against `broad`" not in page, "a look before the registered one"
    for s in v.calendar(led.registration(1))[3:]:
        led.score(s.index, scoring(raw, s), LATE, cohort=1)
    done = check(finished).cohorts[0].claims[0]
    assert done.verdict.endswith(": not supported")
    assert "against `broad`" in v.render(check(finished))


def test_cohort_replaced_before_its_last_forecast_is_abandoned(raw, tmp_path):
    led = Ledger(tmp_path / "x")
    led.register(plan(raw), T0 - timedelta(days=14))
    at = T0 - timedelta(hours=6)
    led.issue(snapshot(raw, at), at)
    led.register(plan(raw, t0=T0 + timedelta(days=30), claims=[]), T0 + timedelta(days=1))
    page = v.render(check(tmp_path / "x", now=ON))
    assert "undecided: abandoned after slot 0, replaced by cohort 2" in page
    assert "This claim has not been tested" in page


def test_closed_cohort_issues_nothing_more(raw, tmp_path):
    led = Ledger(tmp_path / "x")
    led.register(plan(raw), T0 - timedelta(days=14))
    led.close("fell behind", T0 - timedelta(days=1))
    at = T0 - timedelta(hours=6)
    with pytest.raises(RefusedError, match="was closed"):
        led.issue(snapshot(raw, at), at)
    with pytest.raises(RefusedError, match="already closed"):
        led.close("again", at)
    claim = check(tmp_path / "x", now=ON).cohorts[0].claims[0]
    assert claim.verdict.endswith("undecided: the operator stopped the cohort")


def test_scoring_that_stops_is_a_verdict_not_a_footnote(live):
    due = T0 + timedelta(days=30 + 90)
    assert check(live.root, now=due).cohorts[0].claims[0].verdict == "running"
    late = check(live.root, now=due + timedelta(days=31)).cohorts[0].claims[0]
    assert late.verdict == "undecided: scoring stopped at slot 0"

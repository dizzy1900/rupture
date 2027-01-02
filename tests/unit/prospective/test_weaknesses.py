"""The two faults that ADR-0081 wanted settled before any launch, as attacks that now fail.

Commits b9147a4 and a later one hold the first three as they were: they passed because the attack
won. The plan is ``experiments/_ledger-weaknesses/plan.md``, the decision ADR-0116.

SYNTHETIC throughout: invented earthquakes, invented forecasts, stand-in token times.
"""

from __future__ import annotations

import json
import os
import random
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest

from rupture.prospective import verifier as v
from rupture.prospective.ledger import Ledger, RefusedError

from .conftest import CA, LATE, T0, R, plan, rechain, scoring, snapshot, stand_in
from .synthetic import BOX, box, quake, reported_as_mb, richter
from .synthetic import term as term_of
from .test_decision import swap_grid

NOW = LATE + timedelta(days=3650)


def judged(got, monkeypatch, **kw) -> v.Report:
    """What a checker sees who brought the certificate and a complete listing."""
    monkeypatch.setattr(v, "token_time", stand_in(got.sealed))
    return v.Verifier(got.root, now=NOW, tsa_ca=CA, public_log=got.log, **kw).run()


# --------------------------------------------------------------- 1. a second version, hidden
def even(_slot, cells, edges):
    return [richter(edges) for _ in range(cells)]


def first_cell(_slot, cells, edges):
    return [[x * (100 if i == 0 else 1) for x in richter(edges)] for i in range(cells)]


@pytest.fixture
def two_versions(tmp_path):
    """Two versions of the forecast for slot 0 were logged before its window. One is in the chain.

    The other lies in ``chain/`` as a stray last file, as ADR-0081 describes the attack.
    """
    at = [T0 + timedelta(days=30 * k + 3) for k in range(9)]
    quakes = [quake(k, t, (30.05, 38.05), 5.0, "mww") for k, t in enumerate(at)]
    got = term_of(
        tmp_path / "x", box(), {"new": first_cell, "old": even}, quakes, n_units=9, n_slots=9
    )
    other = json.loads((got.root / "chain/000002.json").read_bytes())
    other["body"]["forecasts"]["synthetic-box"]["new"] = {"failed": "the version that is hidden"}
    raw = v.canonical(other)
    (got.root / "chain/000099.json").write_bytes(raw)
    got.hidden = v.sha256(raw)
    got.sealed[got.hidden] = T0 - timedelta(hours=3)
    got.log.append((got.hidden, T0 - timedelta(hours=2)))
    return got


def test_a_shortened_page_cannot_hide_a_second_version(two_versions, monkeypatch):
    """Until ADR-0116 the page that the void one points to said "supported"."""
    whole = judged(two_versions, monkeypatch)
    last = len(v.chain_files(two_versions.root))
    assert (whole.void, whole.first_fault) == (True, last)
    for before in (None, 2, 3, last, last + 1, 99, 100):
        rep = judged(two_versions, monkeypatch, before=before)
        assert rep.void
        given = {x.verdict for c in rep.cohorts for x in c.claims}
        assert given <= {"not computed: integrity failed"}
        page = v.render(rep)
        assert "000099.json" in page
        assert "supported" not in page.replace("not supported", "")


def test_a_hidden_version_that_is_nowhere_voids_a_shortened_page_too(two_versions, monkeypatch):
    (two_versions.root / "chain/000099.json").unlink()
    for before in (None, 5):
        rep = judged(two_versions, monkeypatch, before=before)
        assert any(f"holds {two_versions.hidden}" in p for p in rep.problems)


def test_a_file_that_does_not_follow_is_named_even_if_nobody_logged_it(two_versions, monkeypatch):
    two_versions.log.pop()
    last = len(v.chain_files(two_versions.root))
    rep = judged(two_versions, monkeypatch, before=last)
    assert rep.problems == []
    page = v.render(rep)
    assert "NOT part of the chain: 1 files (`000099.json`)" in page
    assert "THE WHOLE LEDGER IS VOID" in page
    assert "on the whole ledger" not in page, "its chain is broken, so it has no claims to show"


def test_an_honest_ledger_reads_the_same_at_every_entry(two_versions, monkeypatch):
    """And never as stopped, although the later scores are left out of the reading."""
    (two_versions.root / "chain/000099.json").unlink()
    two_versions.log.pop()
    whole = judged(two_versions, monkeypatch)
    assert whole.problems == []
    assert whole.cohorts[0].claims[0].verdict == "supported"
    for before in range(2, whole.entries + 2):
        rep = judged(two_versions, monkeypatch, before=before)
        assert rep.problems == []
        verdict = rep.cohorts[0].claims[0].verdict
        if before <= whole.entries:
            assert verdict.startswith("not judged here"), before
            assert f"entries {before} to {whole.entries}" in v.render(rep)
        else:
            assert verdict == "supported"
        for k, (status, why) in rep.cohorts[0].statuses.items():
            assert status == v.ON_TIME or (k and "left out of this reading" in why) or before == 2


def test_a_copy_of_an_entry_is_harmless(two_versions, monkeypatch):
    """Some programs that synchronise folders leave "000003 2.json" beside "000003.json"."""
    chain = two_versions.root / "chain"
    (chain / "000099.json").unlink()
    two_versions.log.pop()
    (chain / "000003 2.json").write_bytes((chain / "000003.json").read_bytes())
    for before in (None, 3, 4, 20):
        assert judged(two_versions, monkeypatch, before=before).problems == []


def test_a_second_forecast_left_out_of_a_reading_still_costs_the_slot(finished):
    led = Ledger(finished)
    second = led.append("issue", led.issued()[0].body, LATE).seq
    for before in (None, second):
        rep = v.Verifier(finished, before=before).run()
        assert rep.cohorts[0].statuses[0][0] == v.NOT_UNIQUE
        assert not rep.cohorts[0].claims[0].units[0].counted
    assert f"entry {second}, left out" in v.render(rep)


@pytest.mark.parametrize(
    ("kind", "change", "says"),
    [
        ("gap", lambda b: b.update(forecasts_for_slot_0={"sha256": "a"}), "forecasts_for_slot_0"),
        ("issue", lambda b: b["forecasts"][R].update(better={"failed": "x"}), "forecast of better"),
        ("issue", lambda b: b["forecasts"].update(moon={}), "a forecast for moon"),
        ("issue", lambda b: b["forecasts"][R]["narrow"].update(other="a"), "narrow/other"),
        ("issue", lambda b: b["inputs"][R].update(other="a"), "other"),
        ("score", lambda b: b.update(also="a"), "also"),
        ("registration", lambda b: b.update(also="a"), "also"),
    ],
)
def test_a_second_version_has_no_place_inside_another_entry(finished, kind, change, says):
    def edit(doc):
        if doc["kind"] == kind:
            change(doc["body"])

    rechain(finished, edit)
    rep = v.Verifier(finished).run()
    assert any("has no place for" in p and says in p for p in rep.problems), rep.problems


# --------------------------------------------------------------- a void hides no loss
def test_a_void_says_what_had_been_lost_and_never_what_had_been_won(
    term, two_versions, monkeypatch
):
    lost = v.Verifier(term.root, now=LATE, tsa_ca=CA, public_log=[*term.log, ("f" * 64, LATE)])
    monkeypatch.setattr(v, "token_time", stand_in(term.sealed))
    page = v.render(lost.run())
    assert "INTEGRITY FAILED" in page
    assert "`narrow-beats-broad`, had been lost before the fault: not supported" in page
    won = v.render(judged(two_versions, monkeypatch))
    assert "before the fault: " not in won


# --------------------------------------------------------------- 2. won on rounding alone
def scattered(rng: random.Random, n_slots: int, each: int, digits: int = 3) -> list[dict]:
    """``each`` earthquakes a month, anywhere in the box alike, all reported as mb to 0.1.

    Their places are written down to ``digits`` decimals.
    """
    out = []
    for k in range(n_slots * each):
        t = T0 + timedelta(days=30 * (k // each) + 1 + 28 * rng.random())
        place = tuple(min(round(c + 0.499 * rng.random(), digits), c + 0.49) for c in (30.0, 38.0))
        out.append(quake(k, t, place, reported_as_mb(rng, 4.6), "mb"))
    return out


def knows_the_rounding(_slot, cells, edges):
    """The reference everywhere, with the magnitudes that mb to 0.1 can become, and 1 % of it."""
    width, plain = edges[1] - edges[0], richter(edges)
    shares = [0.01 * x for x in plain]
    for tenth in range(35, 63):
        mw, step = v.moment_magnitude(tenth / 10, "mb", "strict"), 0.085
        if mw >= edges[0]:
            j = min(int((mw - edges[0]) / width + 1e-9), len(edges) - 1)
            shares[j] += 10 ** -(mw - step / 2 - edges[0]) - 10 ** -(mw + step / 2 - edges[0])
    return [[x / sum(shares) for x in shares] for _ in range(cells)]


def by_place(slot, cells, edges):
    """The same places; one half of them with another law of magnitudes."""
    other, plain = richter(edges, 0.8), knows_the_rounding(slot, cells, edges)
    return [x if i % 2 else list(other) for i, x in enumerate(plain)]


@pytest.mark.parametrize("width", [0.02, 0.1])
@pytest.mark.parametrize("copy", [knows_the_rounding, by_place])
def test_a_copy_that_knows_only_the_rounding_wins_nothing(tmp_path, monkeypatch, copy, width):
    """Until ADR-0116 it was "supported" at 0.02. Each grid is sealed and read back."""
    region = box(width=width)
    got = term_of(
        tmp_path / "x", region, {"copy": copy, "old": even},
        scattered(random.Random(1), 20, 2), n_units=20, n_slots=20,
    )  # fmt: skip
    rep = judged(got, monkeypatch)
    assert rep.problems == []
    claim = rep.cohorts[0].claims[0]
    assert claim.verdict == "not supported"
    assert (claim.wins["old"], claim.evidence["old"]) == (0, 0.0)


def knows_where_places_are_rounded(_slot, cells, edges):
    """Cells of 0.05 degrees, places written to 0.1: only every other row and column is ever hit."""
    side = round(cells**0.5)
    hit = [i % side % 2 == 0 and i // side % 2 == 0 for i in range(cells)]
    return [[x * (1 if h else 1e-3) for x in richter(edges)] for h in hit]


def by_hand(monkeypatch):
    """An operator who writes the files without the library's refusals."""
    monkeypatch.setattr(v.Verifier, "check_registration", lambda *_: None)


def refused_and_void(monkeypatch, tmp_path, *args, edit=None, **kw) -> list[str]:
    """The library refuses the plan, and the verifier voids it when it is written all the same."""
    if edit is None:
        with pytest.raises(RefusedError):
            term_of(tmp_path / "refused", *args, **kw)
    with monkeypatch.context() as m:
        by_hand(m)
        got = term_of(tmp_path / "x", *args, **kw)
    if edit is not None:
        rechain(got.root, lambda d: d["kind"] == "registration" and edit(d["body"]))
        got.log = []
    rep = judged(got, monkeypatch)
    assert rep.cohorts[0].claims[0].verdict == "not computed: integrity failed"
    return rep.problems


def test_the_same_trick_in_space_needs_small_cells_which_are_refused(tmp_path, monkeypatch):
    got = refused_and_void(
        monkeypatch, tmp_path, box(dh=0.05), {"copy": knows_where_places_are_rounded, "old": even},
        scattered(random.Random(1), 20, 2, digits=1), n_units=20, n_slots=20,
    )  # fmt: skip
    assert got == ["cohort 1: region synthetic-box: cells of 0.05 degrees, but the rule says 0.1"]


def test_a_floor_below_the_conversions_is_refused_under_strict(tmp_path, monkeypatch):
    """Below it mb and Ms have no Mw, so the floor differs with the scale a place reports."""
    got = refused_and_void(
        monkeypatch, tmp_path, box(floor=3.0), {"new": first_cell, "old": even}, [], n_units=9,
        n_slots=2,
    )  # fmt: skip
    assert ["the floor is too low" in p for p in got] == [True]


def test_the_page_warns_of_such_a_floor_under_the_other_policy(finished):
    assert "lowest to which both mb and Ms are converted" in v.render(v.Verifier(finished).run())


def test_the_lowest_floor_is_where_both_conversions_begin():
    lowest = {s: min(x for k in range(20, 62) if (x := v.moment_magnitude(k / 10, s, "strict")))
              for s in ("mb", "ms")}  # fmt: skip
    assert max(lowest.values()) == v.TERMS["strict_floor"]


def test_a_claim_cannot_ask_for_thousands_of_months(tmp_path, monkeypatch):
    got = refused_and_void(
        monkeypatch, tmp_path, box(), {"new": first_cell, "old": even}, [], n_units=30, n_slots=2,
        edit=lambda b: b["claims"][0].update(n_units=10**9),
    )  # fmt: skip
    assert ["asks for 1000000000 region-months" in p for p in got] == [True]
    with pytest.raises(RefusedError, match="at most 108 region-months"):
        term_of(tmp_path / "y", box(), {"new": first_cell, "old": even}, [], n_units=109)


def test_a_claim_that_the_term_cannot_decide_says_so(tmp_path, monkeypatch):
    got = term_of(tmp_path / "x", box(), {"new": first_cell, "old": even}, [], n_units=9, n_slots=2)
    assert "holds at most 2, so this claim can never be decided" in v.render(
        judged(got, monkeypatch)
    )


def test_a_reference_with_an_empty_cell_is_refused(finished):
    """A copy that fills the cell would win by one earthquake there."""

    def edit(data: bytes) -> bytes:
        head, first, rest = data.split(b"\n", 2)
        return b"\n".join([head, first.rsplit(b",", 1)[0] + b",1e-15", rest])

    swap_grid(finished, edit)
    assert any("less than its even share" in p for p in v.Verifier(finished).run().problems)


# --------------------------------------------------------------- 3. quitting before the look
def quitter(raw, root, how, **choice) -> v.Report:
    led = Ledger(root)
    led.register(plan(raw, **choice), T0 - timedelta(days=14))
    at = T0 - timedelta(hours=6)
    led.issue(snapshot(raw, at), at)
    now = T0 + timedelta(days=1)
    if how == "close":
        led.close("fell behind", now)
    elif how == "replace":
        led.register(plan(raw, t0=T0 + timedelta(days=30), claims=[]), now)
    else:
        now = LATE
    return v.Verifier(root, now=now).run()


@pytest.mark.parametrize("how", ["close", "replace", "fall silent"])
def test_a_stop_reads_as_registered_and_the_default_is_undecided(raw, tmp_path, how):
    a = quitter(raw, tmp_path / "a", how)
    assert "undecided: " in a.cohorts[0].claims[0].verdict
    assert "reserved the right to stop without a result" in v.render(a)
    b = quitter(raw, tmp_path / "b", how, stop_before_look="not supported")
    assert b.problems == []
    verdict = b.cohorts[0].claims[0].verdict
    assert verdict == a.cohorts[0].claims[0].verdict.replace("undecided", "not supported")
    page = v.render(b)
    assert "stopping does not avoid a defeat" in page
    assert "Stopped before its registered look, which counts as not supported" in page
    assert "Wins are not shown before" in page


def test_a_stop_cannot_read_as_anything_else(raw, tmp_path):
    with pytest.raises(RefusedError, match="a stop can only read"):
        Ledger(tmp_path / "x").register(plan(raw, stop_before_look="supported"), T0)


def test_an_operator_who_stops_issuing_may_score_to_the_end(raw, tmp_path):
    """The empty slots are losses, and the one look is then a real one."""
    quitter(raw, tmp_path / "x", "close", stop_before_look="not supported")
    led = Ledger(tmp_path / "x")
    for s in v.calendar(led.registration()):
        led.score(s.index, scoring(raw, s), LATE)
    claim = v.Verifier(led.root).run().cohorts[0].claims[0]
    assert (claim.final, claim.verdict) == (True, "DRY RUN, not evidence: not supported")


def test_too_few_earthquakes_is_not_a_stop():
    state = v.ClaimState("c", "", [], 9, 8, 3.0, 2.0, final=True)
    cohort = v.Cohort({"stop_before_look": "not supported"}, [], {}, {}, {}, {}, "x", None, None)
    got = v.Verifier._verdict(state, ["old"], cohort)
    assert got == "undecided: too few region-months with an earthquake"


def test_a_last_forecast_sealed_early_does_not_hide_an_abandoned_cohort(raw, tmp_path):
    led = Ledger(tmp_path / "x")
    led.register(plan(raw), T0 - timedelta(days=14))
    at = T0 - timedelta(hours=6)
    last = v.calendar(led.registration())[5]
    ends = {"window_start": v.iso(last.start), "window_end": v.iso(last.end)}
    body = {**led.issue(snapshot(raw, at), at).body, "slot": 5, **ends}
    led.append("issue", body, at)
    led.register(plan(raw, t0=T0 + timedelta(days=30), claims=[]), T0)
    verdict = v.Verifier(led.root, now=T0).run().cohorts[0].claims[0].verdict
    assert verdict.endswith("undecided: abandoned after slot 0, replaced by cohort 2")


# --------------------------------------------------------------- what a fresh operator then found
def reading(got, monkeypatch, **kw) -> v.Report:
    monkeypatch.setattr(v, "token_time", stand_in(got.sealed))
    kw = {"now": LATE, "tsa_ca": CA, "public_log": got.log} | kw
    return v.Verifier(got.root, **kw).run()


@pytest.mark.parametrize("which", [0, -1])
def test_taking_a_token_away_does_not_undo_a_loss(term, monkeypatch, which):
    """It used to read "undecided: scoring stopped", or "running" before the score was overdue."""
    scores = [e for e in v.read_chain(term.root)[0] if e.kind == "score"]
    assert reading(term, monkeypatch).cohorts[0].claims[0].verdict == "not supported"
    soon = term.sealed.pop(scores[which].digest) + timedelta(days=1)
    for kw in ({}, {"now": soon}):
        rep = reading(term, monkeypatch, **kw)
        assert rep.cohorts[0].claims[0].verdict == "not supported"
        unit = [u for u in rep.cohorts[0].claims[0].units if "no proof of time" in u.why]
        assert unit
        assert not unit[0].counted


def test_a_damaged_file_cannot_hide_whether_a_claim_was_lost(term, monkeypatch):
    ref = Ledger(term.root).issued()[0].body["forecasts"][R]["narrow"]
    (term.root / ref["path"]).write_bytes(b"")
    page = v.render(reading(term, monkeypatch))
    assert "INTEGRITY FAILED" in page
    assert "Whether a claim had been lost before the fault cannot be told" in page


def test_the_record_of_the_rule_carries_no_verdict(term, monkeypatch):
    """Its loss is reported, but it can neither void a lost claim nor fail a checkout on Windows."""
    copy = term.root / v.rule_file(1)
    copy.write_bytes(copy.read_bytes().replace(b"\n", b"\r\n"))
    assert reading(term, monkeypatch).problems == []
    copy.unlink()
    rep = reading(term, monkeypatch)
    assert (rep.void, len(rep.problems)) == (False, 1)
    assert rep.cohorts[0].claims[0].verdict == "not supported"


@pytest.mark.parametrize("name", ["zz.json", "000099.json"])
@pytest.mark.parametrize("kind", ["dead link", "directory"])
def test_something_else_than_a_file_still_gives_a_page(finished, capsys, name, kind):
    path = finished / "chain" / name
    path.symlink_to("nowhere") if kind == "dead link" else path.mkdir()
    for args in ([], ["--before", "4"]):
        assert v.main([str(finished), *args]) == (0 if args else 1)
        assert name in capsys.readouterr().out


def test_what_file_programs_leave_behind_is_harmless(finished):
    (finished / "chain/._000003.json").write_bytes(b"\0\5\x16\7")
    grid = finished / Ledger(finished).issued()[0].body["forecasts"][R]["narrow"]["path"]
    (grid.parent / f"._{grid.name}").write_bytes(b"\0\5\x16\7")
    copy = grid.with_name("narrow.grid.csv (conflicted copy).gz")
    copy.write_bytes(grid.read_bytes())
    assert v.Verifier(finished).run().problems == []
    copy.write_bytes(b"another forecast")
    assert any("conflicted copy" in p for p in v.Verifier(finished).run().problems)


@pytest.mark.parametrize("how", ["close", "replace"])
@pytest.mark.parametrize(("issued", "stopped"), [(5, False), (4, True)])
def test_one_missed_month_at_the_end_is_not_a_departure(raw, tmp_path, how, issued, stopped):
    """Whether its gap is recorded, and when, makes no difference."""
    led = Ledger(tmp_path / "x")
    claim = replace(plan(raw).claims[0], n_units=7)  # so its look is never reached
    led.register(
        plan(raw, stop_before_look="not supported", claims=[claim]), T0 - timedelta(days=14)
    )
    slots = v.calendar(led.registration())
    for s in slots[:issued]:
        at = s.start - timedelta(hours=6)
        led.issue(snapshot(raw, at), at)
    if how == "close":
        led.close("the term is over", slots[-1].end)
    else:
        led.register(plan(raw, t0=LATE, claims=[]), slots[-1].end)
    for now in (slots[-1].end, LATE):
        verdict = v.Verifier(led.root, now=now).run().cohorts[0].claims[0].verdict
        assert ("the operator stopped" in verdict or "abandoned after" in verdict) == stopped


def test_falling_silent_and_scoring_on_is_a_stop_too(raw, tmp_path):
    claim = replace(plan(raw).claims[0], n_units=7)
    led = Ledger(tmp_path / "x")
    led.register(
        plan(raw, stop_before_look="not supported", claims=[claim]), T0 - timedelta(days=14)
    )
    at = T0 - timedelta(hours=6)
    led.issue(snapshot(raw, at), at)
    for s in v.calendar(led.registration()):
        led.score(s.index, scoring(raw, s), LATE)
    verdict = v.Verifier(led.root).run().cohorts[0].claims[0].verdict
    assert verdict.endswith("not supported: no forecast in time after slot 0")


@pytest.mark.parametrize("change", [{"step_days": 0, "n_slots": 10**12}, {"n_slots": 10**12}])
def test_an_endless_calendar_is_never_laid_out(finished, change):
    rechain(finished, lambda d: d["kind"] == "registration" and d["body"].update(change))
    assert any(f"{next(iter(change))} is " in p for p in v.Verifier(finished).run().problems)


@pytest.mark.parametrize("change", [{"models": {"a": 5}}, {"models": [1]}, {"regions": [{}]}])
def test_a_table_that_is_none_gives_a_page(finished, change):
    rechain(finished, lambda d: d["kind"] == "registration" and d["body"].update(change))
    assert "is not a table" in v.render(v.Verifier(finished).run())


@pytest.mark.parametrize("where", [(), ("clock",)])
def test_a_second_forecast_has_no_place_beside_the_body(finished, where):
    def edit(doc):
        for k in where:
            doc = doc[k]
        doc["second"] = "a forecast"

    rechain(finished, edit)
    assert any("no place for other fields" in p for p in v.Verifier(finished).run().problems)


def test_a_gap_that_was_left_out_is_not_called_unrecorded(finished):
    gap = next(e.seq for e in v.read_chain(finished)[0] if e.kind == "gap")
    page = v.render(v.Verifier(finished, before=gap).run())
    assert f"its gap is entry {gap}, left out of this reading" in page
    assert "gap not recorded" not in page


def test_a_reader_without_proofs_is_not_told_that_a_good_claim_was_lost(
    two_versions, term, monkeypatch
):
    (two_versions.root / "chain/000099.json").unlink()
    for kw in ({"tsa_ca": None, "public_log": None}, {"public_log": None}):
        rep = reading(two_versions, monkeypatch, **kw)
        assert rep.cohorts[0].claims[0].verdict.startswith("not checked: it takes your own")
        rep = reading(term, monkeypatch, **kw)
        assert rep.cohorts[0].claims[0].verdict == "not supported"


# --------------------------------------------------------------- what a breaker of the change found
def good_term(root, n: int = 9, **kw):
    """One earthquake a month in the first cell; the challenger says so, and wins."""
    quakes = scattered(random.Random(3), n, 1)
    for q in quakes:
        q["geometry"]["coordinates"][:2] = [30.05, 38.05]
    forecasts = kw.pop("forecasts", {"new": first_cell, "old": even})
    return term_of(root, box(), forecasts, quakes, n_units=kw.pop("n_units", n), n_slots=n, **kw)


def test_damage_does_not_make_a_good_claim_a_lost_one(tmp_path, monkeypatch):
    """One empty file, as a disk or a half-finished copy leaves it."""
    got = good_term(tmp_path / "x", stop_before_look="not supported")
    assert reading(got, monkeypatch).cohorts[0].claims[0].verdict == "supported"
    (got.root / "chain/000012.json").write_bytes(b"")
    page = v.render(reading(got, monkeypatch))
    assert "had been lost before the fault:" not in page
    assert "Whether a claim had been lost before the fault cannot be told" in page
    rep = reading(got, monkeypatch, before=12, public_log=None)
    assert rep.cohorts[0].claims[0].verdict.startswith("not judged here")


def test_scoring_the_empty_slots_does_not_turn_a_stop_into_undecided(raw, tmp_path):
    """The claim asks for more months than the term holds, so its look is never reached."""
    claim = replace(plan(raw).claims[0], n_units=7)
    choice = {"stop_before_look": "not supported", "claims": [claim]}
    quitter(raw, tmp_path / "x", "close", **choice)
    led = Ledger(tmp_path / "x")
    for s in v.calendar(led.registration()):
        led.score(s.index, scoring(raw, s), LATE)
    verdict = v.Verifier(led.root).run().cohorts[0].claims[0].verdict
    assert verdict.endswith("not supported: the operator stopped the cohort")


def test_closing_after_the_last_forecast_is_an_ordinary_end(raw, tmp_path):
    led = Ledger(tmp_path / "x")
    led.register(plan(raw, stop_before_look="not supported"), T0 - timedelta(days=14))
    slots = v.calendar(led.registration())
    for s in slots:
        at = s.start - timedelta(hours=6)
        led.issue(snapshot(raw, at), at)
    led.close("the term is over", slots[-1].start + timedelta(days=2))
    now = slots[-1].start + timedelta(days=3)
    claim = v.Verifier(led.root, now=now).run().cohorts[0].claims[0]
    assert claim.verdict.endswith("running") or "scoring stopped" in claim.verdict
    assert "stopped the cohort" not in claim.verdict


def test_a_forecast_for_a_far_slot_does_not_hide_an_abandoned_cohort(raw, tmp_path):
    led = Ledger(tmp_path / "x")
    led.register(plan(raw), T0 - timedelta(days=14))
    at = T0 - timedelta(hours=6)
    body = dict(led.issue(snapshot(raw, at), at).body)
    last = v.calendar(led.registration())[5]
    body |= {"slot": 5, "window_start": v.iso(last.start), "window_end": v.iso(last.end)}
    body["snapshot_time"] = v.iso(last.start - timedelta(hours=5))
    led.append("issue", body, at)
    led.register(plan(raw, t0=T0 + timedelta(days=30), claims=[]), T0)
    verdict = v.Verifier(led.root, now=T0).run().cohorts[0].claims[0].verdict
    assert verdict.endswith("abandoned after slot 0, replaced by cohort 2")


def test_the_whole_ledger_is_also_judged_on_the_catalogue_of_the_checker(tmp_path, monkeypatch):
    got = good_term(tmp_path / "x")
    mine = scattered(random.Random(3), 9, 1)
    for q in mine:
        q["geometry"]["coordinates"][:2] = [30.45, 38.45]
    raw = json.dumps({"type": "FeatureCollection", "features": mine}).encode()
    page = v.render(reading(got, monkeypatch, before=19, own_catalogs={BOX: [raw]}))
    assert "on the whole ledger: supported" in page
    assert "on YOUR scoring catalogue: **not supported**" in page


def test_a_listing_that_proves_a_forecast_late_needs_no_certificate(tmp_path, monkeypatch):
    got = good_term(tmp_path / "x")
    late = [(d, t + timedelta(days=5)) for d, t in got.log]
    rep = reading(got, monkeypatch, public_log=late, tsa_ca=None)
    assert rep.cohorts[0].claims[0].verdict == "not supported"


def test_a_token_that_is_late_by_hours_gives_no_verdict_yet(tmp_path, monkeypatch):
    """One registered look must not read "not supported" first and "supported" afterwards."""
    got = good_term(tmp_path / "x")
    for e in [e for e in v.read_chain(got.root)[0] if e.kind == "score"][-2:]:
        at = got.sealed.pop(e.digest)  # with one month lost it would still be supported
    soon = reading(got, monkeypatch, now=at + timedelta(hours=1)).cohorts[0].claims[0]
    assert soon.verdict.startswith("not judged yet: the score has no proof of time yet")
    assert reading(got, monkeypatch).cohorts[0].claims[0].verdict == "not supported"


@pytest.mark.parametrize(
    "change",
    [
        lambda b: b.update(window_end={"second": "a"}),
        lambda b: b.update(window_start="2019-07-02T00:00:00+00:00"),
        lambda b: b["inputs"].update({R: [b["inputs"][R], "a"]}),
        lambda b: b["inputs"][R].update(query={"second": "a"}),
    ],
)
def test_a_second_version_has_no_place_inside_a_value(finished, change):
    rechain(finished, lambda d: d["kind"] == "issue" and change(d["body"]))
    assert any("has no place for" in p for p in v.Verifier(finished).run().problems)


@pytest.mark.parametrize("where", ["payload", "token", "certificate", "entry"])
def test_a_pipe_or_a_loop_of_links_neither_hangs_nor_crashes(term, capsys, where):
    """These would wait for ever. The reading is done by the real program, without a stand-in."""
    first = Ledger(term.root).issued()[0]
    path = {
        "payload": term.root / first.body["forecasts"][R]["narrow"]["path"],
        "token": term.root / f"witness/{first.seq:06d}.tsr",
        "certificate": term.root / "witness/tsa-ca.pem",
        "entry": term.root / "chain/zz.json",
    }[where]
    path.parent.mkdir(exist_ok=True)
    for make in (os.mkfifo, lambda p: p.symlink_to(p.name), Path.mkdir):
        path.unlink(missing_ok=True)
        make(path)
        assert v.main([str(term.root)]) in (0, 1)
        assert "Forecast ledger status" in capsys.readouterr().out


def test_one_payload_named_a_thousand_times_is_read_once(finished, monkeypatch):
    ref = Ledger(finished).issued()[0].body["inputs"][R]
    rechain(finished, lambda d: d["kind"] == "gap" and d["body"].update(reason=[ref] * 1000))
    seen = []
    real = v.read_payload
    monkeypatch.setattr(v, "read_payload", lambda r, x: seen.append(x["path"]) or real(r, x))
    v.Verifier(finished, probe=True).run()
    assert seen.count(ref["path"]) < 5


@pytest.mark.parametrize("text", ["2019-07-01T00+0000", "2019-07-01", "20190701", 5])
def test_a_time_that_only_some_pythons_read_is_refused(text):
    with pytest.raises(v.LedgerError, match="not a time"):
        v.when(text)


@pytest.mark.parametrize("fraction", [".5", ".50", ".500000", ".500000999"])
def test_a_fraction_of_a_second_is_read_alike_everywhere(fraction):
    assert v.iso(v.when(f"2019-07-01T00:00:00{fraction}Z")) == v.iso(
        T0.replace(year=2019, month=7, day=1, hour=0, minute=0, second=0, microsecond=500000)
    )


def test_a_claim_may_not_repeat_a_region(finished):
    def edit(doc):
        if doc["kind"] == "registration":
            doc["body"]["claims"][0]["regions"] *= 2

    rechain(finished, edit)
    assert any("twice" in p for p in v.Verifier(finished).run().problems)


def test_a_region_and_a_control_may_share_a_name():
    claim = {"regions": ["california"], "controls": ["california"]}
    reg = {"claims": [claim], "regions": {}, "models": {}, "step_days": 30, "n_slots": 6}
    assert v.size_fault(reg) is None
    assert "regions" in str(v.size_fault(reg | {"regions": dict.fromkeys(range(21))}))


def test_a_huge_table_of_cells_is_not_laid_out(finished, monkeypatch):
    monkeypatch.setattr(v, "MOST_CELLS", 3)
    assert any("more than 3 cells" in p for p in v.Verifier(finished).run().problems)


def test_a_void_after_scoring_had_stopped_says_that_it_cannot_tell(raw, tmp_path):
    quitter(raw, tmp_path / "x", "fall silent", stop_before_look="not supported")
    (tmp_path / "x/payloads/another.gz").write_bytes(b"x")
    page = v.render(v.Verifier(tmp_path / "x", now=LATE).run())
    assert "Whether a claim had been lost before the fault cannot be told" in page


@pytest.mark.parametrize("hidden", ["depth", "scale"])
def test_still_open_a_rule_of_the_catalogue_that_differs_by_place_wins(
    tmp_path, monkeypatch, hidden
):
    """NOT closed (docs/LEDGER_WEAKNESSES.md section 5). Both halves are equally active, but the
    western earthquakes do not count, being too deep or on a scale without a conversion."""

    def copy(_slot, cells, edges):
        return [[x * (0.01 if i < 10 else 1) for x in richter(edges)] for i in range(cells)]

    quakes = []
    for k in range(20):
        t = T0 + timedelta(days=30 * k + 5)
        west = quake(2 * k, t, (30.05, 38.25), 5.2, "ml" if hidden == "scale" else "mw")
        if hidden == "depth":
            west["geometry"]["coordinates"][2] = 33.0
        quakes += [west, quake(2 * k + 1, t, (30.45, 38.25), 5.2, "mw")]
    forecasts = {"copy": copy, "old": even}
    got = term_of(tmp_path / "x", box(), forecasts, quakes, n_units=20, n_slots=20)
    assert judged(got, monkeypatch).cohorts[0].claims[0].verdict == "supported"


def test_a_late_or_unproven_last_forecast_does_not_undo_a_stop(raw, tmp_path):
    """Its entry used to make a cohort that had stopped look as if it had gone on."""
    claim = replace(plan(raw).claims[0], n_units=7)
    led = Ledger(tmp_path / "x")
    led.register(
        plan(raw, stop_before_look="not supported", claims=[claim]), T0 - timedelta(days=14)
    )
    slots = v.calendar(led.registration())
    for status in (v.LATE, v.UNWITNESSED, v.NOT_UNIQUE, v.STALE, v.INCONSISTENT, v.MISSING):
        statuses = {0: (v.ON_TIME, ""), 5: (status, "")}
        assert v.Verifier(led.root, now=LATE)._left_at(slots, statuses, [0, 5]) == 0
    statuses[5] = (v.ON_TIME, "")
    assert v.Verifier(led.root, now=LATE)._left_at(slots, statuses, [0, 5]) is None


def test_cutting_off_the_last_score_does_not_hide_a_loss(term, monkeypatch):
    """Under the default reading the page used to say nothing of it."""
    last = v.chain_files(term.root)[-1]
    last.unlink()
    rep = reading(term, monkeypatch)
    assert rep.void
    assert rep.lost == [v.CANNOT_TELL]


def test_every_void_page_says_the_same_about_other_claims(two_versions, monkeypatch):
    """So that silence does not stand for a success."""
    assert judged(two_versions, monkeypatch).lost == [v.CANNOT_TELL]


@pytest.mark.parametrize(
    "change", [{"n_slots": 601}, {"n_slots": 0}, {"models": {f"m{i}": {} for i in range(101)}}]
)
def test_the_library_seals_nothing_that_the_limits_would_void(raw, tmp_path, change):
    led = Ledger(tmp_path / "x")
    with pytest.raises((RefusedError, LookupError)):
        led.register(plan(raw, **change), T0 - timedelta(days=14))
    assert v.chain_files(led.root) == []

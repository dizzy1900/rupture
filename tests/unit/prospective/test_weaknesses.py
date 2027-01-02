"""The two faults that ADR-0081 wanted settled before any launch, as attacks that now fail.

Commits b9147a4 and a later one hold the first three as they were: they passed because the attack
won. The plan is ``experiments/_ledger-weaknesses/plan.md``, the decision ADR-0116.

SYNTHETIC throughout: invented earthquakes, invented forecasts, stand-in token times.
"""

from __future__ import annotations

import json
import random
from datetime import timedelta

import pytest

from rupture.prospective import verifier as v
from rupture.prospective.ledger import Ledger, RefusedError

from .conftest import CA, LATE, T0, R, plan, rechain, scoring, snapshot, stand_in
from .synthetic import box, quake, reported_as_mb, richter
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
    body = {**led.issue(snapshot(raw, at), at).body, "slot": 5}
    led.append("issue", body, at)
    led.register(plan(raw, t0=T0 + timedelta(days=30), claims=[]), T0)
    verdict = v.Verifier(led.root, now=T0).run().cohorts[0].claims[0].verdict
    assert verdict.endswith("undecided: abandoned after slot 0, replaced by cohort 2")


def test_taking_a_token_away_is_seen_in_the_listing(term):
    gone = next(e for e in v.read_chain(term.root)[0] if e.kind == "score")
    del term.sealed[gone.digest]
    rep = v.Verifier(term.root, now=LATE, tsa_ca=CA, public_log=term.log).run()
    assert any("score not accepted" in n and "log holds it since" in n for n in rep.notes)

"""The rule by which a claim is supported or not, one condition at a time.

Most of these are SYNTHETIC: a few hand-made two-cell forecasts with chosen scores, put through the
verifier's own path from a scored slot to a verdict. They test the rule, not any model.
"""

from __future__ import annotations

import dataclasses
import gzip
import json
import math
from datetime import timedelta
from pathlib import Path

import pytest

from rupture.prospective import verifier as v
from rupture.prospective.ledger import Claim, Ledger, RefusedError

from .conftest import (
    CA,
    LATE,
    LIVE,
    SKIPPED,
    T0,
    R,
    live_plan,
    plan,
    rechain,
    scoring,
    snapshot,
)

D = timedelta(days=1)
ALPHA = v.cohort_alpha(1, 0.05)
NEED = math.log(1 / ALPHA)
MODELS = {
    "new": {"type": "x"},
    "old": {"type": "x"},
    "other": {"type": "x"},
    "soft": {"type": "tempered", "base": "other", "power": 0.9},
}


class Paper(v.Verifier):
    """A verifier whose forecasts and earthquakes are given, not read.

    ``months`` holds one row for each slot: the number of earthquakes and the score of ``new``
    against each rival. Every earthquake falls in the first of two cells.
    """

    def __init__(self, months, *, missing=(), problems=()):
        super().__init__(Path("nowhere"), now=LATE)
        self.months, self.missing, self.problems = months, set(missing), list(problems)

    def _events(self, region, s, c, *, own):
        quake = v.Quake("q", s.start, 0.0, 0.0, 5.0)
        return [(quake, 0, 0)] * self.months[s.index][0]

    def _model_grid(self, model, region, s, c):
        if model in self.missing:
            return None
        share = 0.05 if model == "new" else 0.05 * math.exp(-self.months[s.index][1][model])
        return v.Grid({}, ((0.0, 0.0), (1.0, 0.0)), ((share,), (1 - share,)))


def judge(months, *, units=None, controls=("other",), **case) -> v.ClaimState:
    """The verdict on ``new`` against ``old`` and the controls, over one region."""
    n = units or len(months)
    claim = {
        "alpha": ALPHA, "controls": list(controls), "id": "c", "model": "new", "n_units": n,
        "reference": "old", "regions": [R], "wins_needed": v.wins_needed(n, ALPHA),
    }  # fmt: skip
    reg = {
        "mode": "prospective", "models": MODELS, "missed_unit_charge": 2.0,
        "n_slots": len(months), "step_days": 30, "t0": v.iso(T0),
    }  # fmt: skip
    slots = v.calendar(reg)
    unscored = case.get("unscored", ())
    bad = case.get("not_reproduced", {})
    statuses = {k: (v.ON_TIME, "") for k in range(len(slots))} | case.get("statuses", {})
    entry = {
        k: v.Entry(k + 1, "score", {"not_reproduced": bad.get(k, [])}, "", Path())
        for k in range(len(slots))
        if k not in unscored
    }
    gone = [k for k, (status, _) in statuses.items() if status == v.MISSING]
    cohort = v.Cohort(
        reg, slots, statuses, {k: e for k, e in entry.items() if k not in gone}, entry,
        case.get("lost", {}), None, None, None,
    )  # fmt: skip
    paper = Paper(months, missing=case.get("missing", ()), problems=case.get("problems", ()))
    return paper._claim(claim, cohort)


def even(old: float, other: float | None = None, n: int = 3):
    return (n, {"old": old, "other": old if other is None else other, "soft": old})


# --------------------------------------------------------------- the two conditions
def test_enough_wins_and_enough_evidence_is_supported():
    """The one case that passes. Without it every test below could pass on a rule that says no."""
    state = judge([even(0.5)] * 9)
    assert (state.needed_wins, state.verdict) == (8, "supported")
    assert state.wins == {"old": 9, "other": 9}
    assert state.evidence == {"old": pytest.approx(4.5), "other": pytest.approx(4.5)}


def test_enough_wins_but_too_little_evidence_is_not_supported():
    """Nine tiny wins in nine months: the count is met and the margin is worthless."""
    state = judge([even(0.01)] * 9)
    assert state.wins["old"] == 9 >= state.needed_wins
    assert state.evidence["old"] < state.needed_evidence
    assert state.verdict == "not supported"


def test_enough_evidence_but_too_few_wins_is_not_supported():
    state = judge([even(2.0)] * 7 + [even(-0.1)] * 2)
    assert state.evidence["old"] > state.needed_evidence
    assert state.wins["old"] == 7 == state.needed_wins - 1
    assert state.verdict == "not supported"


def test_the_two_limits_are_where_the_rule_puts_them():
    """Wins: a binomial tail of at most alpha. Evidence: ln(1 / alpha), and equal is enough."""
    assert v.binomial_tail(9, 8) <= ALPHA < v.binomial_tail(9, 7)
    assert judge([even(1.0)] * 8 + [even(-0.1)]).verdict == "supported"
    assert judge([even(1.0)] * 7 + [even(-0.1)] * 2).verdict == "not supported"
    just = NEED / 9
    assert judge([even(just * 1.001)] * 9).verdict == "supported"
    assert judge([even(just * 0.999)] * 9).verdict == "not supported"
    state = v.ClaimState("c", "", judge([even(1.0)] * 9).units, 9, 8, NEED, 2.0)
    state.wins, state.evidence = {"old": 8}, {"old": NEED}
    cohort = v.Cohort({}, [], {}, {}, {}, {}, None, None, None)
    assert v.Verifier._verdict(state, ["old"], cohort) == "supported"


def test_a_month_is_won_only_above_zero():
    state = judge([even(0.0)] * 9)
    assert state.wins["old"] == 0


def test_a_busy_month_counts_once_and_its_events_are_averaged():
    """160 aftershocks are one unit, and their evidence is a mean and not a sum."""
    state = judge([even(0.3, n=160)] + [even(0.3, n=1)] * 8)
    assert state.wins["old"] == 9
    assert state.evidence["old"] == pytest.approx(2.7)
    assert state.verdict == "not supported"


# --------------------------------------------------------------- the controls
@pytest.mark.parametrize(
    "control", [-0.1, 0.01], ids=["lost on wins", "won every month, too little evidence"]
)
def test_one_control_lost_is_not_supported(control):
    """The reference is beaten easily; one cheap rival is not."""
    state = judge([even(1.0, control)] * 9)
    assert state.wins["old"] >= state.needed_wins
    assert state.evidence["old"] >= state.needed_evidence
    assert state.verdict == "not supported"


def test_every_control_counts_and_not_only_the_last():
    first = [(3, {"old": 1.0, "other": -0.1, "soft": 1.0})] * 9
    last = [(3, {"old": 1.0, "other": 1.0, "soft": -0.1})] * 9
    fine = [(3, {"old": 1.0, "other": 1.0, "soft": 1.0})] * 9
    got = [judge(m, controls=("other", "soft")).verdict for m in (first, last, fine)]
    assert got == ["not supported", "not supported", "supported"]


def test_beating_the_controls_does_not_replace_beating_the_reference():
    assert judge([even(-0.1, 1.0)] * 9).verdict == "not supported"


# --------------------------------------------------------------- what cannot count
def test_a_forecast_that_cannot_be_reproduced_loses_the_month_and_costs_evidence():
    months = [even(0.6)] * 9
    assert judge(months).evidence["old"] == pytest.approx(5.4)
    for model in ("new", "old", "other"):
        state = judge(months, not_reproduced={0: [f"{R}/{model}"]})
        assert not state.units[0].counted
        assert "could not be reproduced" in state.units[0].why
        assert state.wins["old"] == 8 >= state.needed_wins
        assert state.evidence["old"] == pytest.approx(8 * 0.6 - 2.0)
        assert state.verdict == "not supported", model


def test_a_tempered_control_fails_with_the_forecast_it_is_made_from():
    """Its base is in the claim under no other name, so nothing else would notice."""
    months, bad = [even(0.6)] * 9, {0: [f"{R}/other"]}
    state = judge(months, controls=("soft",), not_reproduced=bad)
    assert not state.units[0].counted


def test_a_failed_re_run_of_another_model_or_region_changes_nothing():
    bad = {0: [f"{R}/unused", "elsewhere/new"]}
    state = judge([even(0.6)] * 9, not_reproduced=bad)
    assert state.verdict == "supported"


@pytest.mark.parametrize(
    "status",
    [v.MISSING, v.LATE, v.UNWITNESSED, v.UNCONFIRMED, v.UNPUBLISHED, v.NOT_UNIQUE, v.STALE,
     v.INCONSISTENT, v.UNREGISTERED],
)  # fmt: skip
def test_only_an_on_time_forecast_can_win(status):
    """Eight wins of nine would do, so the charge of 2 nats is what decides here."""
    state = judge([even(0.6)] * 9, statuses={3: (status, "why")})
    assert (state.wins["old"], state.units[3].counted) == (8, False)
    assert state.evidence["old"] == pytest.approx(8 * 0.6 - 2.0)
    if status == v.UNCONFIRMED:  # the checker brought no proof, which is no defeat
        assert state.verdict.startswith("not checked")
    else:
        assert state.verdict == "not supported"


def test_a_lost_month_costs_its_own_score_when_that_is_worse():
    months = [even(-2.5)] + [even(1.0)] * 8
    state = judge(months, lost={0: "sealed too late"})
    assert state.evidence["old"] == pytest.approx(8 - 2.5)
    assert state.units[0].why == "sealed too late"


def test_a_missing_forecast_of_a_rival_is_not_a_win():
    state = judge([even(1.0)] * 9, missing=["other"])
    assert state.wins == {"old": 0, "other": 0}
    assert state.verdict == "not supported"


def test_a_month_without_an_earthquake_is_no_unit_whatever_happened_to_its_slot():
    months = [even(1.0)] * 4 + [even(1.0, n=0)] + [even(1.0)] * 5
    state = judge(months, units=9, statuses={4: (v.MISSING, "")})
    assert [u.slot for u in state.units] == [0, 1, 2, 3, 5, 6, 7, 8, 9]
    assert state.verdict == "supported"


# --------------------------------------------------------------- one look, in order
def test_an_unscored_slot_hides_every_slot_after_it():
    """Ten slots, nine scored, nine units registered. The gap is not stepped over."""
    state = judge([even(1.0)] * 10, units=9, unscored=[2])
    assert [u.slot for u in state.units] == [0, 1]
    assert (state.verdict, state.final) == ("running", False)
    assert "Wins are not shown" in "\n".join(v._claim_lines(state))


def test_a_score_behind_an_unscored_slot_is_not_used(term):
    """The same on a whole ledger: slot 1 has no proof of time yet, and slots 2 to 5 are scored."""
    entries = v.read_chain(term.root)[0]
    one = next(e.digest for e in entries if e.kind == "score" and e.body["slot"] == 1)
    del term.sealed[one]
    log = [x for x in term.log if x[0] != one]
    limit = v.calendar(entries[0].body)[1].end + timedelta(days=120)
    rep = v.Verifier(term.root, now=limit, tsa_ca=CA, public_log=log).run()
    claim = rep.cohorts[0].claims[0]
    assert rep.cohorts[0].scored == {0, 2, 3, 4, 5}
    assert [u.slot for u in claim.units] == [0]
    assert claim.verdict == "running"


def test_units_after_the_registered_number_are_never_looked_at():
    """Nine good months decide; a tenth and eleventh, however bad, come too late to matter."""
    state = judge([even(1.0)] * 9 + [even(-2.9)] * 2, units=9)
    assert (len(state.units), state.verdict) == (9, "supported")
    state = judge([even(-0.1)] * 9 + [even(2.9)] * 9, units=9)
    assert (len(state.units), state.verdict) == (9, "not supported")


def test_too_few_earthquakes_is_undecided_and_not_a_pass():
    state = judge([even(2.0)] * 8 + [even(2.0, n=0)], units=9)
    assert state.evidence["old"] > state.needed_evidence
    assert state.verdict == "undecided: too few region-months with an earthquake"


def test_a_ledger_with_a_problem_gets_no_verdict():
    state = judge([even(1.0)] * 9, problems=["something is wrong"])
    assert (state.verdict, state.units) == ("not computed: integrity failed", [])


# --------------------------------------------------------------- grids
def swap_grid(root: Path, edit) -> None:
    """Replace the sealed ``narrow`` grid of slot 0 and rebuild the chain around it."""

    def change(doc):
        if doc["kind"] == "issue" and doc["body"]["slot"] == 0:
            ref = doc["body"]["forecasts"][R]["narrow"]
            data = edit(v.read_payload(root, ref))
            (root / ref["path"]).write_bytes(gzip.compress(data))
            doc["body"]["forecasts"][R]["narrow"] = {
                **ref, "bytes": len(data), "sha256": v.sha256(data)
            }  # fmt: skip

    rechain(root, change)


def moved(data: bytes) -> bytes:
    """The same rates, every cell a tenth of a degree further east."""
    head, *rows = data.decode().splitlines()
    out = [head]
    for row in rows:
        lon, rest = row.split(",", 1)
        out.append(f"{float(lon) + 0.1:.6f},{rest}")
    return "\n".join(out).encode()


def reheaded(**change):
    def edit(data: bytes) -> bytes:
        head, rows = data.split(b"\n", 1)
        return v.canonical({**json.loads(head), **change}) + b"\n" + rows

    return edit


@pytest.mark.parametrize(
    ("edit", "says"),
    [
        (moved, "not on the registered grid (cells)"),
        (lambda d: d.rstrip().rsplit(b"\n", 1)[0], "not on the registered grid (cells)"),
        (reheaded(region="elsewhere"), "not on the registered grid (region)"),
        (reheaded(window_start=v.iso(T0 + 30 * D)), "not on the registered grid (window_start)"),
        (reheaded(window_end=v.iso(T0 + 60 * D)), "not on the registered grid (window_end)"),
        (reheaded(magnitude_shares=[1.0]), "wrong number of magnitude shares"),
        (reheaded(magnitude_shares=[1.0], magnitude_edges=[3.45]), "grid (magnitude_edges)"),
        (reheaded(notice="Earthquake warning"), "lacks the research-only notice"),
    ],
    ids=["cells moved", "a cell removed", "region", "start", "end", "shares", "edges", "notice"],
)
def test_a_grid_on_the_wrong_cells_or_window_gets_no_verdict(finished, edit, says):
    swap_grid(finished, edit)
    rep = v.Verifier(finished).run()
    assert any(says in p for p in rep.problems), rep.problems
    assert rep.cohorts[0].claims[0].verdict == "not computed: integrity failed"


def test_a_zero_rate_gets_no_verdict(finished):
    swap_grid(finished, lambda d: d.rstrip().rsplit(b",", 1)[0] + b",0")
    rep = v.Verifier(finished).run()
    assert any("zero, negative or non-finite rate" in p for p in rep.problems)


# --------------------------------------------------------------- the time of a score
@pytest.mark.parametrize("proof", ["token", "log"])
def test_a_score_sealed_before_its_catalogue_was_read_loses_the_slot(term, proof):
    """Either proof of an earlier existence is enough; ten minutes is beyond the clock allowance."""
    entry = next(
        e for e in v.read_chain(term.root)[0] if e.kind == "score" and e.body["slot"] == 1
    )  # fmt: skip
    read = v.when(entry.body["catalogs"][R]["fetched_at"])

    def unit(at):
        sealed, log = dict(term.sealed), dict(term.log)
        (sealed if proof == "token" else log)[entry.digest] = at
        term.sealed.clear()
        term.sealed.update(sealed)
        rows = sorted(log.items(), key=lambda r: r[1])
        rep = v.Verifier(term.root, now=LATE, tsa_ca=CA, public_log=rows).run()
        assert rep.problems == []
        return rep.cohorts[0].claims[0].units[1]

    assert unit(read).counted
    assert unit(read - v.CLOCK_SKEW).counted
    early = unit(read - timedelta(minutes=10))
    assert (early.counted, early.why) == (
        False, "the score was sealed before its catalogue was read"
    )  # fmt: skip


# --------------------------------------------------------------- refusals of a registration
def two_boxes(p):
    """The plan with a second region that touches the first and shares its models."""
    box = p.regions[0]
    east = tuple((lon + 1.0, lat) for lon, lat in box.region.polygon)
    twin = dataclasses.replace(
        box, region=box.region.model_copy(update={"id": "east", "polygon": east})
    )
    return dataclasses.replace(p, regions=[box, twin])


def claim(**change) -> Claim:
    return dataclasses.replace(Claim("c", "narrow", "broad", (R,), 6, ("broad-soft",)), **change)


TWICE = {"type": "tempered", "base": "broad-soft", "power": 0.9}


@pytest.mark.parametrize(
    ("edit", "says"),
    [
        ({"mode": "live"}, "mode is"),
        ({"t0": T0 + timedelta(seconds=-1)}, "14 days before"),
        *[({k: None}, k) for k in LIVE if k not in ("mode", "code_commit")],
        ({"code_commit": "main"}, "full commit hash"),
        ({"code_commit": "c" * 39}, "full commit hash"),
        ({"tsa_expires": T0 + (6 * 30 + 90 + 30) * D - timedelta(seconds=1)}, "expires before"),
        ({"claims": [claim(model="best")]}, "best is not registered"),
        ({"claims": [claim(reference="best")]}, "best is not registered"),
        ({"claims": [claim(controls=("best",))]}, "best is not registered"),
        ({"claims": [claim(regions=("nepal",))]}, "does not cover"),
        ({"claims": [claim(regions=(R, R))]}, "count twice"),
        ({"claims": [claim(n_units=5)]}, "cannot reach significance"),
        ({"claims": [claim(), claim(id="d")]}, "cannot reach significance"),
    ],
)
def test_each_refusal_of_a_registration_writes_nothing(raw, tmp_path, edit, says):
    led = Ledger(tmp_path / "x")
    with pytest.raises(RefusedError, match=says):
        led.register(live_plan(raw, **edit), T0 - 14 * D)
    assert [p for p in tmp_path.rglob("*") if p.is_file()] == []


def test_a_plan_at_every_limit_is_registered(raw, tmp_path):
    """The other side of the refusals above."""
    last = T0 + (6 * 30 + 90 + 30) * D
    led = Ledger(tmp_path / "x")
    led.register(live_plan(raw, tsa_expires=last), T0 - 14 * D)
    assert len(led.entries()) == 1


def test_a_control_must_be_registered_for_every_region_and_not_tempered_twice(raw, tmp_path):
    p = two_boxes(live_plan(raw, claims=[claim(regions=(R, "east"))]))
    with pytest.raises(RefusedError, match=r"does not cover \['east'\]"):
        Ledger(tmp_path / "x").register(p, T0 - 20 * D)
    p = live_plan(raw, claims=[claim(controls=("softer",))])
    p = dataclasses.replace(p, models={**p.models, "softer": TWICE})
    with pytest.raises(RefusedError, match="tempers a tempered model"):
        Ledger(tmp_path / "x").register(p, T0 - 20 * D)


def edit_registration(root: Path, change) -> list[str]:
    """Problems found after the operator writes the registration by hand."""

    def edit(doc):
        if doc["kind"] == "registration":
            change(doc["body"])

    rechain(root, edit)
    rep = v.Verifier(root).run()
    given = {c.verdict for cohort in rep.cohorts for c in cohort.claims}
    assert given <= {"not computed: integrity failed"}
    return rep.problems


def loosen(body):
    body["alpha_total"], body["claims"][0]["alpha"] = 0.5, 0.3


def split(body):
    body["claims"].append({**body["claims"][0], "id": "second"})


def rename_cells(body):
    body["regions"][R]["cells_sha256"] = "0" * 64


@pytest.mark.parametrize(
    ("change", "says"),
    [
        (loosen, "alpha_total is 0.5"),
        (split, "more than their error budget"),
        (lambda b: b["claims"][0].update(alpha=0), "more than their error budget"),
        (lambda b: b["claims"][0].update(n_units=20), "states a wrong win count"),
        (lambda b: b["models"].update(softer=TWICE), "tempers a tempered model"),
        (rename_cells, "do not match their hash"),
        (lambda b: b.update(cohort=2), "not numbered 1, 2, 3"),
        (lambda b: b.pop("claims"), "lacks claims"),
        (lambda b: b["claims"][0].pop("controls"), "cannot be read"),
    ],
)
def test_a_registration_written_by_hand_gets_no_verdict(finished, change, says):
    problems = edit_registration(finished, change)
    assert any(says in p for p in problems), problems


@pytest.mark.parametrize(
    ("kind", "slot"), [("score", 6), ("issue", 99), ("issue", -1)], ids=["score", "issue", "minus"]
)
def test_an_entry_for_a_slot_that_does_not_exist_is_a_problem(finished, kind, slot):
    """A forecast for "slot 99" would make an abandoned cohort look finished."""

    def edit(doc):
        if doc["kind"] == kind and doc["body"]["slot"] == 5:
            doc["body"]["slot"] = slot

    rechain(finished, edit)
    assert any(f"has no slot {slot}" in p for p in v.Verifier(finished).run().problems)


def test_a_score_without_a_catalogue_for_every_region_is_a_problem(finished):
    def edit(doc):
        if doc["kind"] == "score" and doc["body"]["slot"] == 0:
            refs = doc["body"]["catalogs"]
            refs["elsewhere"] = refs.pop(R)

    rechain(finished, edit)
    rep = v.Verifier(finished).run()
    assert "slot 0: not one scoring catalogue per registered region" in rep.problems
    assert rep.cohorts[0].claims[0].verdict == "not computed: integrity failed"


# --------------------------------------------------------------- the same on real files
def test_a_skipped_slot_is_charged_on_a_whole_ledger(finished):
    claim_ = v.Verifier(finished).run().cohorts[0].claims[0]
    kept = [u.mean_scores["broad"] for u in claim_.units if u.slot != SKIPPED]
    assert claim_.evidence["broad"] == pytest.approx(sum(kept) - 2.0)
    assert claim_.wins["broad"] == sum(x > 0 for x in kept)


def test_an_unreproducible_forecast_is_not_counted_on_a_whole_ledger(raw, tmp_path, monkeypatch):
    led = Ledger(tmp_path / "x")
    led.register(plan(raw), T0 - 14 * D)
    at = T0 - timedelta(hours=6)
    led.issue(snapshot(raw, at), at)
    monkeypatch.setattr(Ledger, "reproduce", lambda *_, **__: {f"{R}/broad": 0.5, f"{R}/narrow": 0})
    led.score(0, scoring(raw, v.calendar(led.registration())[0]), LATE)
    unit = v.Verifier(tmp_path / "x").run().cohorts[0].claims[0].units[0]
    assert (unit.counted, unit.why) == (
        False, "a forecast could not be reproduced from its sealed inputs"
    )  # fmt: skip

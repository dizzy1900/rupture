"""The evidence of ADR-0109 says what its units say, and its page quotes the evidence."""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

import pytest

from rupture.pipelines import sequence_wrong_curve_judge as judge

ROOT = Path(__file__).resolve().parents[3]
LIMITS = ("none", "0.98")
MINUS = "\N{MINUS SIGN}"
Unit = Mapping[str, Any]


@pytest.fixture(scope="module")
def evidence() -> Unit:
    text = (ROOT / "docs/evidence/sequence_wrong_curve.json").read_text(encoding="utf-8")
    made: Unit = json.loads(text)
    return made


@pytest.fixture(scope="module")
def page() -> str:
    return (ROOT / "docs/SEQUENCE_WRONG_CURVE.md").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def first(page: str) -> str:
    """The owner's page alone."""
    start, end = page.index("## 1. One page for the owner"), page.index("## 2. What was run")
    return page[start:end]


@pytest.fixture(scope="module")
def record() -> str:
    return (ROOT / "docs/adr/0109-sequence-wrong-curve.md").read_text(encoding="utf-8")


def _gains(evidence: Unit, cell: str, arm: str, limit: str) -> tuple[float, list[float]]:
    """A cell's gain and each catalogue's, recounted from the stored sequences."""
    units = [u for k, u in evidence["units"].items() if k.startswith(f"cat-{cell}-")]
    gain = [math.fsum(u["arms"][arm][limit]["gain"]) for u in units]
    n = [sum(u["targets"]) for u in units]
    return sum(gain) / sum(n), [g / k for g, k in zip(gain, n, strict=True)]


def _signed(value: float) -> str:
    """A figure as the page prints it: four places, a sign, a true minus."""
    text = f"{value:+.4f}"
    if float(text) == 0.0:
        text = f"{math.copysign(0.0, value):+.4f}"
    return text.replace("-", MINUS)


def _quoted(made: Unit, *, brackets: bool = False) -> str:
    low, high = (_signed(v) for v in made["interval_95"])
    if brackets:
        return f"{_signed(made['gain'])} [{low}, {high}]"
    return f"| {_signed(made['gain'])} | {low}, {high} |"


def _owner(made: Unit, *, row: bool = False) -> str:
    """The owner's page gives a range as 'low to high', and no sign to a plain size."""
    low, high = (_signed(v) for v in made["interval_95"])
    if row:
        return f"{_signed(made['gain'])}** | {low} to {high} |"
    return f"{made['gain']:.4f} ({low} to {high})".replace("+", "").replace("-", MINUS)


def test_it_is_synthetic_and_every_mark_passed(evidence: Unit) -> None:
    assert evidence["label"].startswith("SYNTHETIC")
    marks = evidence["marks"]
    for name in ("N1", "N2", "N3", "N4", "N5", "N6", "N1_in_the_run"):
        assert marks[name]["passed"] is True
    assert marks["N1_in_the_run"]["twins"] == 42
    assert marks["N1_in_the_run"]["not_as_committed"] == []


def test_what_ran_and_what_did_not(evidence: Unit, page: str, first: str) -> None:
    whole = {"1": "whole", "2": "whole", "3": "whole", "4": "whole", "5": "unfinished"}
    assert evidence["ranks_run"] == whole
    assert set(evidence["ranks_left_out"]) == {"6", "7", "8"}
    assert evidence["stopped_at_the_ceiling"] is True
    assert f"{evidence['processor_hours']:.3f}" == "4.015"
    assert "4.015 processor hours" in page
    assert round((evidence["processor_hours"] - 4.0) * 3600.0) == 54
    assert "54 seconds over the ceiling" in first
    assert "Of eight parts planned, three were left out" in first
    units = evidence["units"]
    assert sum(k.startswith("cat-P0-") for k in units) == 18
    assert not any(k.startswith(("cat-M0-", "base-M0-")) for k in units)
    assert "18 of 21 catalogues of plain ETAS on P and none on M" in page
    judged = sum(
        u["processor_seconds"] for k, u in units.items() if k.split("-")[1] != "P0"
    )  # fmt: skip
    assert f"{judged / 3600.0:.2f}" == "3.53"
    assert not any(u.get("replaced") or u.get("empty") for k, u in units.items() if "base" in k)
    for limit in LIMITS:
        skipped = evidence["limits"][limit]["not_judged"]
        assert set(skipped) == {"P0", "M0", "HP"}
        assert "absent" in evidence["limits"][limit]["plain_etas_against_right_curve"]


@pytest.mark.parametrize("limit", LIMITS)
def test_the_cells_say_what_their_units_say(evidence: Unit, page: str, limit: str) -> None:
    judged = evidence["limits"][limit]
    bar = judged["T"]
    assert bar == 0.0045
    cells = {
        "F": ("F", "E1", "clearly smaller"),
        "H": ("H", "E1", "clearly smaller"),
        "A-shifted": ("A", "shifted", "comparable"),
        "A-refitted": ("A", "refitted", "comparable"),
    }
    for name, (cell, arm, verdict) in cells.items():
        gain, each = _gains(evidence, cell, arm, limit)
        held = judged["nothing_to_find"][name]
        assert len(each) == 21
        assert gain == pytest.approx(held["gain"], abs=1e-8)
        assert each == pytest.approx(held["by_catalogue"], rel=1e-6, abs=1e-9)  # stored to 7 digits
        assert held["verdict"] == verdict
        assert (held["interval_95"][1] < bar) is (verdict == "clearly smaller")
        assert _quoted(held) in page
    for name in ("F", "H"):
        held = judged["nothing_to_find"][name]
        assert held["upper_end_under_0.003"] is True
        assert held["interval_95"][1] < 0.003
    effect, each = _gains(evidence, "FP", "E1", limit)
    assert effect == pytest.approx(judged["effect"]["gain"], abs=1e-8)
    assert judged["effect"]["found"] is True
    assert judged["effect"]["interval_95"][0] > max(
        judged["nothing_to_find"][c]["interval_95"][1] for c in ("F", "H")
    )
    assert _quoted(judged["effect"]) in page
    for twin in ("M", "P"):
        again, _ = _gains(evidence, twin, "E1", limit)
        assert again == pytest.approx(judged["twins"][twin]["gain"], abs=1e-8)
        assert _quoted(judged["twins"][twin]) in page


def test_the_table_of_the_owners_page(evidence: Unit, first: str) -> None:
    judged = evidence["limits"]["none"]
    for held in (judged["nothing_to_find"]["F"], judged["nothing_to_find"]["H"], judged["effect"]):
        assert _owner(held, row=True) in first
    twin = judged["twins"]["P"]
    low, high = (_signed(v) for v in twin["interval_95"])
    assert f"| {_signed(twin['gain'])} | {low} to {high} |" in first
    shifted, refitted = (judged["nothing_to_find"][f"A-{a}"] for a in ("shifted", "refitted"))
    assert f"**{_signed(refitted['gain'])} and {_signed(shifted['gain'])}**" in first
    ends = (_signed(refitted["interval_95"][0]), _signed(shifted["interval_95"][1]))
    assert f"| {ends[0]} to {ends[1]} |" in first
    for size in (f"{judged['effect']['gain']:.4f}", f"{twin['gain']:.4f}"):
        assert f"shows {size}" in first or f"gave {size}" in first
    ride = judged["ride_along"]["F"]
    low, high = (_signed(v) for v in ride["interval_95"])
    assert f"is {_signed(ride['gain'])} ({low} to {high})" in first
    plain = judged["plain_etas"]
    assert f"gained {_owner(plain['FP']['adapting_plain_etas'])}" in first
    assert f"and {plain['F']['adapting_plain_etas']['gain']:.4f} where they do not" in first
    ahead = plain["FP"]["a_less_e0f"]
    low, high = (_signed(v) for v in ahead["interval_95"])
    assert f"{_signed(ahead['gain'])} ({low} to {high})" in first
    behind = sorted(plain[c]["e_f"]["gain"] for c in ("F", "FP"))
    assert [f"{v:.3f}" for v in behind] == ["0.012", "0.015"]
    assert first.count("0.012 to 0.015") == 2
    assert "0.0060 to 0.0078" in first


@pytest.mark.parametrize("limit", LIMITS)
def test_the_outcome_is_the_one_the_page_gives(evidence: Unit, page: str, limit: str) -> None:
    outcome = evidence["limits"][limit]["outcome"]
    assert outcome["row"] == 3
    assert outcome["riders"] == []
    assert outcome["alpha_too_high"] == "comparable"
    assert outcome["because"] == {
        "F": "clearly smaller", "F_ride_along": "none shown, under T",
        "H": "clearly smaller", "H_ride_along": "none shown, under T",
        "FP_found": True, "I": "none shown, under T",
    }  # fmt: skip
    headline = evidence["headline"]
    assert (headline["row"], headline["hangs_on_the_limit"]) == (3, False)
    assert headline["text"].rstrip(".") in page
    assert headline["alpha_too_high"]["verdict"] == "comparable"


def test_the_narrow_pass_is_as_narrow_as_the_page_says(
    evidence: Unit, page: str, first: str, record: str
) -> None:
    for limit in LIMITS:
        ride = evidence["limits"][limit]["ride_along"]
        assert ride["psi"] == 0.1
        for cell in ("F", "H"):
            assert ride[cell]["word"] == "none shown, under T"
            assert _quoted(ride[cell], brackets=True) in page
    hard = evidence["limits"]["0.98"]["ride_along"]["H"]
    bar = evidence["limits"]["0.98"]["T"]
    assert 0.0 < bar - hard["interval_95"][1] < 0.00015
    assert hard["above_0"] == 17
    assert "17 of 21 pairs" in page
    assert evidence["limits"]["0.98"]["ride_along"]["F"]["above_0"] == 14
    sign = 2 * sum(math.comb(21, k) for k in range(17, 22)) / 2**21
    assert (f"{sign:.3f}", f"{4 * sign:.2f}") == ("0.007", "0.03")
    assert "sign test p = 0.007; 0.03 after" in page
    psis = evidence["limits"]["0.98"]["effect"]["described"]["psi"]
    assert (psis.count(0.1), psis.count(0.3)) == (11, 8)
    assert "was met by 0.0001" in first
    assert "on which the headline hangs" in page
    assert "0.0001 under T" in record


def test_the_single_catalogues_of_the_page(evidence: Unit, page: str) -> None:
    def at(cell: str, arm: str, limit: str, size: float) -> int:
        return sum(g >= size for g in _gains(evidence, cell, arm, limit)[1])

    assert [at("F", "E1", k, 0.0045) for k in LIMITS] == [1, 2]
    assert [at("H", "E1", k, 0.0045) for k in LIMITS] == [0, 1]
    assert max(at(c, "E1", k, 0.009) for c in ("F", "H") for k in LIMITS) == 0
    assert [at("A", a, "none", 0.0045) for a in ("shifted", "refitted")] == [14, 13]
    assert [at("A", a, "none", 0.009) for a in ("shifted", "refitted")] == [8, 5]
    assert [at("FP", "E1", k, 0.02) for k in LIMITS] == [6, 6]
    for limit, zeros in (("none", (13, 16)), ("0.98", (13, 15))):
        found = evidence["limits"][limit]["nothing_to_find"]
        assert (found["F"]["exactly_0"], found["H"]["exactly_0"]) == zeros
    psis = evidence["limits"]["none"]["effect"]["described"]["psi"]
    assert sum(p >= 0.1 for p in psis) == 15


@pytest.mark.parametrize("limit", LIMITS)
def test_plain_etas_is_told_as_it_stands(evidence: Unit, page: str, limit: str) -> None:
    plain = evidence["limits"][limit]["plain_etas"]
    assert set(plain) == {"F", "FP"}
    assert plain["F"]["a_less_e0f"]["word"] == "below 0"
    assert plain["FP"]["a_less_e0f"]["word"] == "not settled"
    assert plain["FP"]["e_f_less_half_the_gain"]["word"] == "not settled"
    for cell in ("F", "FP"):
        assert plain[cell]["e_f"]["interval_95"][0] > 0.0
        assert plain[cell]["b_less_e0"]["interval_95"][1] < 0.0
        assert 0.0115 < plain[cell]["e_f"]["gain"] < 0.0155
    assert plain["FP"]["adapting_plain_etas"]["interval_95"][0] > 0.0
    if limit == "none":
        for cell in ("F", "FP"):
            for what in ("e_f", "a_less_e0f", "a_less_e0", "b_less_e0", "adapting_plain_etas"):
                assert _quoted(plain[cell][what], brackets=True) in page
        assert _quoted(plain["FP"]["e_f_less_half_the_gain"], brackets=True) in page


def test_what_was_worked_out_after_the_result(evidence: Unit, page: str, first: str) -> None:
    """Descriptions made from the stored units after the result, with the plan's resampling."""
    units = evidence["units"]
    gain = judge.chosen("E1", "none")

    def adapting(u: Unit) -> float:
        return math.fsum(u["plain"]["limits"]["none"]["adapting"]["gain"])

    more = judge.judged(judge.column(units, "FP", lambda u: gain(u) - adapting(u)))
    assert _quoted(more, brackets=True) in page
    assert more["above_0"] == 13
    ahead = judge.judged(judge.column(units, "FP", lambda u: judge.e_f(u) + adapting(u) - gain(u)))
    assert _quoted(ahead, brackets=True) in page
    assert ahead["above_0"] == 20
    assert f"by {_owner(ahead)}, in 20 of 21 catalogues" in first
    # the one sequence
    one = units["cat-FP-08"]
    gains = one["arms"]["E1"]["none"]["gain"]
    where = max(range(len(gains)), key=gains.__getitem__)
    total = sum(gain(units[f"cat-FP-{i:02d}"]) for i in range(21))
    assert gains[where] == max(
        max(units[f"cat-FP-{i:02d}"]["arms"]["E1"]["none"]["gain"]) for i in range(21)
    )
    assert (one["targets"][where], one["first_magnitude"][where]) == (12, 5.6)
    assert not one["is_planted"][where]
    there = one["plain"]["limits"]["none"]["adapting"]["gain"][where]
    told = (gains[where], total, one["plain"]["e_f"][where], there)
    assert [f"{v:.1f}" for v in told] == ["58.9", "301.6", "61.3", "2.0"]
    assert "gives 58.9 of FP's 301.6 nats" in page
    assert 0.19 < gains[where] / total < 0.20
    twin = units["cat-P-08"]["arms"]["E1"]["none"]["gain"]
    assert f"{max(twin):.1f} of the right-curve twin's" in page
    rest = [i for i in range(21) if i != 8]
    without = [
        sum(f(units[f"cat-FP-{i:02d}"]) for i in rest)
        / sum(sum(units[f"cat-FP-{i:02d}"]["targets"]) for i in rest)
        for f in (gain, adapting)
    ]
    assert f"the two gains are {without[0]:.4f} and {without[1]:.4f}" in page

    # the paired change at the chosen psi
    def at(limit: str) -> Callable[[str], Callable[[Unit], float]]:
        return lambda arm: judge.chosen(arm, limit)

    for limit in LIMITS:
        for cell in ("F", "H"):
            made = judge.paired(units, (cell, "M"), "E1", at(limit), 0.0045)
            assert _quoted(made, brackets=True) in page
    first_made = judge.paired(units, ("F", "M"), "E1", at("none"), 0.0045)
    low, high = (_signed(v) for v in first_made["interval_95"])
    assert f"{_signed(first_made['gain'])} ({low} to {high})" in first
    # where the deficit lies
    for cell, share in (("F", "38 %"), ("FP", "32 %")):
        planted = rest_nats = planted_targets = rest_targets = 0.0
        for i in range(21):
            u = units[f"cat-{cell}-{i:02d}"]
            for e, n, p in zip(u["plain"]["e_f"], u["targets"], u["is_planted"], strict=True):
                if p:
                    planted, planted_targets = planted + e, planted_targets + n
                else:
                    rest_nats, rest_targets = rest_nats + e, rest_targets + n
        assert f"{100 * planted / (planted + rest_nats):.0f} %" == share
        assert f"{100 * planted_targets / (planted_targets + rest_targets):.0f} %" == "6 %"
        assert f"{_signed(rest_nats / rest_targets)} [" in page
    # the unfinished rank, described
    done = [int(k.split("-")[2]) for k in units if k.startswith("cat-P0-")]

    def mean(cell: str) -> float:
        held = [units[f"cat-{cell}-{i:02d}"] for i in done]
        return sum(judge.e_f(u) for u in held) / sum(sum(u["targets"]) for u in held)

    assert (
        f"`e_f` is {mean('P0'):.4f}; on the same 18 under the wrong curve it is {mean('FP'):.4f}"
        in page
    )
    each = {
        c: [
            judge.e_f(units[f"cat-{c}-{i:02d}"]) / sum(units[f"cat-{c}-{i:02d}"]["targets"])
            for i in done
        ]
        for c in ("P0", "FP")
    }
    assert sum(a > b for a, b in zip(each["FP"], each["P0"], strict=True)) == 16


def test_alpha_too_high_and_own_rows(evidence: Unit, page: str, first: str) -> None:
    for limit in LIMITS:
        judged = evidence["limits"][limit]
        alpha = judged["alpha_too_high"]
        assert alpha["verdict"] == "comparable"
        for base in ("shifted", "refitted"):
            assert alpha[f"{base}_less_M"]["word"] == "above 0 by T or more"
            by_base = judged["nothing_to_find"][f"A-{base}"]["by_base"]
            assert sum(v >= judged["T"] for v in by_base.values()) == 5
        own = judged["own_rows"]
        assert (own["pairs"], own["warning"]) == (7, False)
        assert min(own["differences"]) > -0.00035
        assert max(own["differences"]) < 0.00095
    zeros = [
        sum(abs(v) < 1e-12 for v in evidence["limits"][k]["own_rows"]["differences"])
        for k in LIMITS
    ]
    assert zeros == [5, 4]
    assert "five at exactly 0, then" in page
    assert "four at exactly 0, then" in page
    assert "Only 2 or 3 of the 7 pairs" in first
    none = evidence["limits"]["none"]["alpha_too_high"]
    for base in ("shifted", "refitted"):
        assert page.count(_quoted(none[f"{base}_less_M"], brackets=True)) == 2
        assert none[f"{base}_less_M"]["above_0"] == 20
    off = [
        fit["E1"]["alpha"] - fit["E1"]["alpha_true"]
        for name, fit in evidence["bases"].items()
        if name.startswith(("base-F-", "base-FP-", "base-H-", "base-S-"))
    ]
    assert len(off) == 28
    assert (f"{min(off):.2f}", f"{max(off):.2f}") == ("-0.19", "0.02")
    assert "between 0.19 too low and 0.02 too high" in first
    assert round(0.3 / max(off)) == 14
    shifted = [
        fit["E1"]["alpha"] - fit["E1"]["alpha_true"]
        for name, fit in evidence["bases"].items()
        if name.startswith("shifted-M-")
    ]
    assert (f"{min(shifted):.2f}", f"{max(shifted):.2f}") == ("0.29", "0.34")
    on_the_bound = [
        name
        for name, fit in evidence["bases"].items()
        if name.startswith("base-") and "E1" in fit and fit["E1"]["on_the_box"]
    ]
    assert sorted(on_the_bound) == ["base-A-01", "base-F-01", "base-H-01", "base-H-05"]


def test_the_fixed_psi_tables_and_the_exposure(evidence: Unit, page: str) -> None:
    for limit in LIMITS:
        fixed = evidence["limits"][limit]["fixed_psi"]
        for cell in ("F", "H", "FP", "A-shifted"):
            for psi in ("0.01", "0.03", "0.1", "0.3", "1.0"):
                assert _quoted(fixed[cell][psi]["less_twin"], brackets=True) in page
        for cell in ("F", "H"):
            assert fixed[cell]["1.0"]["less_twin"]["word"] == "below 0"
        rows = fixed["FP"]
        assert all(rows[psi]["less_twin"]["gain"] < 0.0 for psi in rows if psi != "0.0")
        effect = evidence["limits"][limit]["effect"]["I"]
        assert _quoted(effect, brackets=True) in page
        assert effect["under_0"] == {"none": 14, "0.98": 13}[limit]
    for cell, told in (("F", "4,300 (25 %)"), ("H", "1,629 (11 %)"), ("FP", "4,106 (23 %)")):
        held = [u for k, u in evidence["units"].items() if k.startswith(f"cat-{cell}-")]
        exposed = sum(sum(u["exposed_targets"]) for u in held)
        share = 100 * exposed / sum(sum(u["targets"]) for u in held)
        assert f"{exposed:,} ({share:.0f} %)" == told
        assert told in page


def test_the_record_quotes_the_same_figures(evidence: Unit, record: str) -> None:
    for limit in LIMITS:
        judged = evidence["limits"][limit]
        for cell in ("F", "H"):
            assert _quoted(judged["nothing_to_find"][cell], brackets=True) in record
    none = evidence["limits"]["none"]
    for held in (
        none["nothing_to_find"]["A-shifted"],
        none["nothing_to_find"]["A-refitted"],
        none["effect"]["I"],
        none["ride_along"]["F"],
        none["ride_along"]["H"],
        evidence["limits"]["0.98"]["ride_along"]["H"],
        none["plain_etas"]["FP"]["a_less_e0f"],
    ):
        assert _quoted(held, brackets=True) in record
    assert "SYNTHETIC" in record
    assert "**Status:** proposed" in record

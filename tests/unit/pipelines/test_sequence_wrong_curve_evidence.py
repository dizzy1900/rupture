"""The evidence of ADR-0109 says what its units say, and its page quotes the evidence."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
LIMITS = ("none", "0.98")
MINUS = "\N{MINUS SIGN}"


@pytest.fixture(scope="module")
def evidence() -> dict[str, Any]:
    text = (ROOT / "docs/evidence/sequence_wrong_curve.json").read_text(encoding="utf-8")
    made: dict[str, Any] = json.loads(text)
    return made


@pytest.fixture(scope="module")
def page() -> str:
    return (ROOT / "docs/SEQUENCE_WRONG_CURVE.md").read_text(encoding="utf-8")


def _gains(evidence: dict[str, Any], cell: str, arm: str, limit: str) -> tuple[float, list[float]]:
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


def _quoted(made: dict[str, Any], *, brackets: bool = False) -> str:
    low, high = (_signed(v) for v in made["interval_95"])
    if brackets:
        return f"{_signed(made['gain'])} [{low}, {high}]"
    return f"| {_signed(made['gain'])} | {low}, {high} |"


def test_it_is_synthetic_and_every_mark_passed(evidence: dict[str, Any]) -> None:
    assert evidence["label"].startswith("SYNTHETIC")
    marks = evidence["marks"]
    for name in ("N1", "N2", "N3", "N4", "N5", "N6", "N1_in_the_run"):
        assert marks[name]["passed"] is True
    assert marks["N1_in_the_run"]["twins"] == 42
    assert marks["N1_in_the_run"]["not_as_committed"] == []


def test_what_ran_and_what_did_not(evidence: dict[str, Any], page: str) -> None:
    whole = {"1": "whole", "2": "whole", "3": "whole", "4": "whole", "5": "unfinished"}
    assert evidence["ranks_run"] == whole
    assert set(evidence["ranks_left_out"]) == {"6", "7", "8"}
    assert evidence["stopped_at_the_ceiling"] is True
    assert f"{evidence['processor_hours']:.3f}" == "4.015"
    assert "4.015 processor hours" in page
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
def test_the_cells_say_what_their_units_say(
    evidence: dict[str, Any], page: str, limit: str
) -> None:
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


@pytest.mark.parametrize("limit", LIMITS)
def test_the_outcome_is_the_one_the_page_gives(
    evidence: dict[str, Any], page: str, limit: str
) -> None:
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
    assert headline["text"] in page
    assert headline["alpha_too_high"]["verdict"] == "comparable"


def test_the_narrow_pass_is_as_narrow_as_the_page_says(evidence: dict[str, Any], page: str) -> None:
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


def test_the_single_catalogues_of_the_page(evidence: dict[str, Any], page: str) -> None:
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
def test_plain_etas_is_told_as_it_stands(evidence: dict[str, Any], page: str, limit: str) -> None:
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


def test_alpha_too_high_and_own_rows(evidence: dict[str, Any], page: str) -> None:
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
    none = evidence["limits"]["none"]["alpha_too_high"]
    for base in ("shifted", "refitted"):
        assert _quoted(none[f"{base}_less_M"], brackets=True) in page
        assert none[f"{base}_less_M"]["above_0"] == 20
    off = [
        fit["E1"]["alpha"] - fit["E1"]["alpha_true"]
        for name, fit in evidence["bases"].items()
        if name.startswith(("base-F-", "base-FP-", "base-H-", "base-S-"))
    ]
    assert len(off) == 28
    assert (f"{min(off):.2f}", f"{max(off):.2f}") == ("-0.19", "0.02")
    on_the_bound = [
        name
        for name, fit in evidence["bases"].items()
        if name.startswith("base-") and "E1" in fit and fit["E1"]["on_the_box"]
    ]
    assert sorted(on_the_bound) == ["base-A-01", "base-F-01", "base-H-01", "base-H-05"]


def test_the_fixed_psi_table_of_the_page(evidence: dict[str, Any], page: str) -> None:
    fixed = evidence["limits"]["none"]["fixed_psi"]
    for cell in ("F", "H", "FP", "A-shifted"):
        for psi in ("0.01", "0.03", "0.1", "0.3", "1.0"):
            assert _quoted(fixed[cell][psi]["less_twin"], brackets=True) in page
    for cell in ("F", "H"):
        assert fixed[cell]["1.0"]["less_twin"]["word"] == "below 0"
    effect = evidence["limits"]["none"]["effect"]["I"]
    assert _quoted(effect, brackets=True) in page
    assert effect["above_0"] == 7

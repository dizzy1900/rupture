"""docs/LEDGER_WEAKNESSES.md and ADR-0116 say what ledger_weaknesses.json holds."""

from __future__ import annotations

import importlib
import json
import math
from pathlib import Path

import pytest

from rupture.prospective import verifier as v

REPO = Path(__file__).resolve().parents[3]
PAGE = (REPO / "docs/LEDGER_WEAKNESSES.md").read_text(encoding="utf-8")
ADR = next((REPO / "docs/adr").glob("0116-*.md")).read_text(encoding="utf-8")
DATA = json.loads((REPO / "docs/evidence/ledger_weaknesses.json").read_bytes())
MONTHS = ("20", "33", "53", "69", "108")


def percent(x: float) -> str:
    """Two figures; what is nearly certain or nearly impossible is not rounded to it."""
    if x < 0.0001:
        return "under 0.01 %"
    if x > 0.9995:
        return "over 99.9 %"
    return f"{100 * x:.{max(0, 1 - math.floor(math.log10(100 * x)))}f} %"


def upper(x: dict, months=MONTHS) -> list[str]:
    return [percent(x[n][1]) for n in months]


def row(*cells: object) -> str:
    return "| " + " | ".join(map(str, cells)) + " |"


@pytest.mark.parametrize("width", ["0.01", "0.02", "0.05", "0.1", "0.2", "0.5"])
def test_what_a_copy_could_win(width):
    got = DATA["copy_that_knows_the_rounding"]
    mixes = ("mb to 0.1", "half mb, half Mw to 0.1", "Mw to 0.1", "Mw to 0.01")
    cells = [percent(got[f"{m} | {width}"]["before"]["33"][1]) for m in mixes]
    assert row(width, *cells) in PAGE


@pytest.mark.parametrize("gain", ["0.05", "0.1", "0.2", "0.3", "0.5"])
def test_what_an_honest_forecaster_can_expect(gain):
    got = DATA["better_in_space"]
    one = got[f"{gain} | variance 2g | independent"]
    hard = got[f"{gain} | variance 6g | clustered"]
    cells = [*upper(one, ("33", "69", "108")), *upper(hard, ("33", "69", "108"))]
    assert row(gain, *cells) in PAGE


@pytest.mark.parametrize("gap", ["0.0925", "0.15", "0.2", "0.3", "1.0"])
def test_what_a_threshold_that_differs_by_place_is_worth(gap):
    kinds = [DATA["two_halves"][f"{gap} | {c}"] for c in ("independent", "clustered")]
    worst = [percent(max(k[n][1] for k in kinds)) for n in MONTHS]
    assert row(gap, *worst) in PAGE


def test_the_widest_gap_and_the_places():
    assert row(
        "Largest gap within the error budget", *DATA["widest_gap_within_alpha"].values()
    ) in (PAGE)
    for name, (least, most) in DATA["places_in_a_cell"].items():
        assert row(name, least, most) in PAGE


@pytest.mark.parametrize("gain", ["0.1", "0.2", "0.3"])
@pytest.mark.parametrize("b", ["0.9", "1.1"])
def test_what_a_wrong_b_costs(gain, b):
    got = [DATA["wrong_b"][f"{gain} | b {b} | {n}"] for n in (33, 69)]
    cells = [f"{100 * x[k]:.0f} %" for x in got for k in ("before", "S", "M")]
    assert row(gain, b, *cells) in PAGE


@pytest.mark.parametrize("b", ["0.8", "1.2", "1.5"])
def test_skill_in_magnitude_only_is_the_price(b):
    """Calculated after the judging run; the first is also in it."""
    got = json.loads((REPO / "docs/evidence/ledger_weaknesses_after.json").read_bytes())[b]
    assert row(b, *upper(got["before"])) in PAGE
    if b == "0.8":
        assert got["before"] == DATA["better_in_magnitude_only"]["before"]


def test_skill_in_magnitude_only_as_planned():
    got = DATA["better_in_magnitude_only"]
    assert max(hi for _, hi in got["before"].values()) < 0.004
    assert got["for_half"] is None
    assert "at most 0.4 %" in PAGE


@pytest.mark.parametrize("gain", ["0.2", "0.3", "0.5"])
def test_how_late_a_stop_is_safe(gain):
    safe = DATA["safe_if_stopped"][gain]["safe_after"]
    assert row(gain, *(f"{100 * safe[n]:.0f} %" for n in ("26", "28", "30", "32"))) in PAGE


def test_the_marks_were_met_by_this_rule_in_the_one_judging_run():
    assert DATA["marks"] == dict.fromkeys(("K0", "K1", "K2", "K3", "K4"), True)
    assert DATA["seeds"] == [20270102, 20270103]
    assert DATA["processor_minutes"] < 60
    assert DATA["verifier_sha256"] in PAGE
    assert v.sha256(Path(v.__file__).read_bytes()) in ADR
    assert "SYNTHETIC" in PAGE
    assert "SYNTHETIC" in ADR


def test_the_scoring_parts_are_still_the_ones_that_were_judged(monkeypatch):
    """The rest of the rule may change without another run, but not what these figures rest on."""
    monkeypatch.syspath_prepend(str(REPO / "docs/evidence"))
    assert DATA["scoring_sha256"] == importlib.import_module("ledger_weaknesses").scoring_sha256()


def test_the_headline_figures():
    copy = DATA["copy_that_knows_the_rounding"]
    usual = copy["mb to 0.1 | 0.1"]["before"]
    for text in (PAGE, ADR):
        assert percent(usual["33"][1]) in text
        assert percent(usual["108"][1]) in text
        assert percent(DATA["alpha"]) in text

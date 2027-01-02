"""The evidence of ADR-0114 says what its units say, and its page quotes the evidence."""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
MINUS = "\N{MINUS SIGN}"
LINE = 0.0045
Made = Mapping[str, Any]
CELLS = ("FR44", "FPR44", "OFF44", "FR78", "HR44", "FPR78", "HPR44")


@pytest.fixture(scope="module")
def evidence() -> Made:
    text = (ROOT / "docs/evidence/sequence_go_or_stop.json").read_text(encoding="utf-8")
    made: Made = json.loads(text)
    return made


@pytest.fixture(scope="module")
def page() -> str:
    return (ROOT / "docs/SEQUENCE_GO_OR_STOP.md").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def first(page: str) -> str:
    """The owner's page alone."""
    return page[page.index("## 1. One page for the owner") : page.index("## 2. What was run")]


@pytest.fixture(scope="module")
def record() -> str:
    return (ROOT / "docs/adr/0114-sequence-go-or-stop.md").read_text(encoding="utf-8")


def _units(evidence: Made, cell: str) -> list[Made]:
    return [evidence["units"][f"cat-{cell}-{i:02d}"] for i in range(21)]


def _each(evidence: Made, cell: str, at: str) -> tuple[float, list[float]]:
    """A cell's gain and each catalogue's, recounted from the stored sequences."""
    gains, sizes = [], []
    for unit in _units(evidence, cell):
        key = f"{unit['guard']['repaired']:.1f}" if at == "repaired" else at
        gains.append(math.fsum(unit["at"][key]["gain"]))
        sizes.append(sum(unit["targets"]))
    return sum(gains) / sum(sizes), [g / n for g, n in zip(gains, sizes, strict=True)]


def _signed(value: float) -> str:
    """A figure as the page prints it: four places, a sign, a true minus, a bare zero."""
    text = f"{value:+.4f}"
    return ("0.0000" if float(text) == 0.0 else text).replace("-", MINUS)


def _range(made: Made) -> str:
    low, high = (_signed(v) for v in made["interval_95"])
    return f"{_signed(made['gain'])} [{low}, {high}]"


def test_what_ran_and_the_marks(evidence: Made, page: str) -> None:
    assert evidence["label"].startswith("SYNTHETIC")
    assert set(evidence["ranks_run"]) == {"1", "2", "3", "4", "5", "6", "7"}
    assert set(evidence["ranks_left_out"]) == {"8"}
    assert evidence["processor_hours"] < 5.0
    assert f"{evidence['processor_hours']:.3f} processor hours" in page
    marks = evidence["marks"]
    assert all(marks[q]["passed"] is True for q in ("Q1", "Q2", "Q3", "Q4"))
    assert marks["Q1"]["passed_as_worded"] is False
    assert "**Q1 failed as worded**" in page
    judge = ROOT / "src/rupture/pipelines/sequence_go_or_stop_judge.py"
    assert hashlib.sha256(judge.read_bytes()).hexdigest() == evidence["judge_sha256"]


@pytest.mark.parametrize("cell", CELLS)
def test_every_cell_is_its_units_and_is_in_the_table(evidence: Made, page: str, cell: str) -> None:
    effect = cell in evidence["effects"]
    for at, held in evidence["gains"][cell].items():
        gain, each = _each(evidence, cell, at)
        assert gain == pytest.approx(held["gain"], abs=1e-8)
        assert each == pytest.approx(held["by_catalogue"], rel=1e-5, abs=1e-8)
        reach = sum(g >= LINE for g in each)
        off = sum(g == 0.0 for g in each)
        assert (reach, off) == (held["at_or_above_the_line"], held["exactly_0"])
        low, high = held["interval_95"]
        if effect:
            word = "found" if low >= LINE else "not found" if low <= 0.0 else "not settled"
        else:
            word = "clearly smaller" if high < LINE else "comparable"
            assert word == held["verdict"]
        assert f"| {_range(held)} | {word} | {reach} | {off} |" in page


def test_the_owners_table(evidence: Made, first: str) -> None:
    gains = evidence["gains"]
    rows = [("FR44", "0.0"), ("FR44", "0.2"), ("FR44", "0.3"), ("FR44", "repaired")]
    rows += [("FPR44", "0.0"), ("HPR44", "0.0")]
    table = [r for r in first.replace("**", "").splitlines() if r.startswith("|")][2:]
    assert len(table) == len(rows)
    for line, (cell, at) in zip(table, rows, strict=True):
        made = gains[cell][at]
        low, high = (_signed(v) for v in made["interval_95"])
        false = ", false" if (cell, at) == ("FR44", "0.3") else ""
        assert line.endswith(f"| {_signed(made['gain'])}{false} | {low} to {high} |")


def test_the_guard_recounted(evidence: Made, page: str, first: str) -> None:
    t = evidence["threshold"]
    assert t == 0.2
    stopped, missed = {}, {}
    for cell in ("FR44", "FPR44", "OFF44", "FR78"):
        d = [u["guard"]["d"] for u in _units(evidence, cell)]
        error = evidence["G2"]["cells"][cell]["epsilon"]
        if cell != "FR44":  # its bases are the earlier check's and have no unit here
            fits = [evidence["units"][f"base-{cell}-{i:02d}"]["fit"] for i in range(7)]
            own = [fits[i % 7]["epsilon"] for i in range(21)]  # three catalogues to a base
            assert error == pytest.approx(own, abs=1e-6)
        stopped[cell] = [i for i, v in enumerate(d) if -v > t]
        for size in (0.1, 0.2, 0.3):
            missed[cell, size] = [
                i for i, (v, e) in enumerate(zip(d, error, strict=True)) if v + e >= size - t
            ]
    assert [len(stopped[c]) for c in ("FR44", "FPR44", "FR78")] == [0, 2, 0]
    assert len(missed["FR44", 0.3]) == 2
    assert len(missed["FPR44", 0.3]) == 0
    assert len(missed["FR44", 0.2]) == 15
    through = [i for i in range(21) if i not in stopped["OFF44"]]
    assert through == missed["FR44", 0.3]  # the same two catalogues
    slipped = [u["guard"]["d"] - 0.3 >= -t for u in _units(evidence, "FPR44")]
    assert sum(slipped) == 5
    assert evidence["G2"]["word"] == evidence["G3"]["word"] == "works"
    assert evidence["errors_of_alpha"]["E_star"] == 0.3
    assert "19 of 21 cases and stopped 2 of 42 honest runs" in first
    assert "let through 15 of 21 where nothing differs" in page
    assert "5 of 21 pass" in page
    share = evidence["G3"]["share_of_the_effect_kept"]
    assert f"keeps {share:.2f} of itself" in page
    errors = [
        evidence["units"][f"base-{c}-{i:02d}"]["fit"]["epsilon"]
        for c in ("FPR44", "FR78", "HR44", "FPR78", "HPR44")
        for i in range(7)
    ]
    assert len(errors) == 35
    assert f"{-min(errors):.2f} too low and {max(errors):.3f} too high" in page


def test_the_value_question(evidence: Made, page: str, first: str) -> None:
    value = evidence["V"]
    assert value["1"] == value["2"] == value["3"] == "fails"
    assert all(value["reasons"][k] for k in ("1", "2"))
    _, each = _each(evidence, "FPR44", "0.0")
    assert sum(g >= LINE for g in each) == 15
    assert sum(g >= 0.02 for g in each) == 5
    assert f"ran from {_signed(min(each))} to {_signed(max(each))}" in page
    assert "15 of 21 single catalogues reached the line, and we had asked for 17" in first
    for cell in ("FR44", "FR78", "HR44"):
        assert max(_each(evidence, cell, "0.0")[1]) < LINE
    columns = (("FPR44", "0.0"), ("HPR44", "0.0"), ("FR44", "0.0"), ("FR44", "0.2"))
    for line in (0.002, 0.003, LINE, 0.009, 0.02):
        reach = [sum(g >= line for g in _each(evidence, c, at)[1]) for c, at in columns]
        assert f"| {line} | " + " | ".join(map(str, reach)) + " |" in page
    _, harsher = _each(evidence, "HPR44", "0.0")
    assert sum(h < g for h, g in zip(harsher, each, strict=True)) == 19


def test_one_recommendation_and_it_is_the_tables(
    evidence: Made, first: str, page: str, record: str
) -> None:
    decision = evidence["decision"]
    assert decision["outcome"] == decision["recommendation"] == "STOP"
    assert set(decision["rows"]) == {"1", "5"}
    last = first.strip().splitlines()[-1]
    assert last.startswith("**Recommendation: STOP.")
    assert len(re.findall(r"Recommendation:", page)) == 1
    assert "**Status:** proposed" in record
    for cell, at in (("FR44", "0.0"), ("FR78", "0.0")):
        assert _range(evidence["gains"][cell][at]) in record
    for cell in ("FPR44", "FPR78", "HPR44"):
        text = _range(evidence["gains"][cell]["0.0"]).replace("+", "")
        assert text in record

"""The figures ``docs/WHERE_IT_CAN_BE_SEEN.md`` quotes are the committed ones.

Every phrase below is built from ``docs/evidence/where_it_can_be_seen_power.json`` and must stand
in the page as built. No earthquake is read: the evidence is arithmetic on published values and
on the generic aftershock table committed in this repository. Run this file as a program to print
the phrases.
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
PAGE_PATH = ROOT / "docs" / "WHERE_IT_CAN_BE_SEEN.md"
RECORDS = ROOT / "experiments" / "_where-it-can-be-seen"
PROGRAM = ROOT / "docs" / "evidence" / "where_it_can_be_seen_power.py"
EVIDENCE = ROOT / "docs" / "evidence" / "where_it_can_be_seen_power.json"
HELD: dict[str, Any] = json.loads(EVIDENCE.read_text(encoding="utf-8"))
FOUND: dict[str, Any] = HELD["results"]
MARKS: dict[str, Any] = HELD["marks"]
REGIMES = ("SZ-GENERIC", "ANSR-SHALCON", "ANSR-OCEANBD")


def page() -> str:
    return PAGE_PATH.read_text(encoding="utf-8")


def judging() -> str:
    return (RECORDS / "judging.md").read_text(encoding="utf-8")


def whole(value: float) -> str:
    return f"{value:,.0f}"


def per_cent(value: float) -> str:
    return f"{100 * value:.1f} %"


def three(values: dict[str, Any], keys: tuple[str, ...], last: str = "or") -> str:
    a, b, c = (whole(values[k]) for k in keys)
    return f"{a}, {b} {last} {c}"


def readings(which: str) -> tuple[float, float, float]:
    a, b, c = (FOUND["K4_readings"][regime][which] for regime in REGIMES)
    return a, b, c


def phrases_page() -> list[str]:
    """Each phrase as the page must carry it."""
    k1, k2, k3, k4, k5, k6 = (FOUND[k] for k in ("K1", "K2", "K3", "K4", "K5", "K6"))
    low = FOUND["K4_low_chance"]
    chances = ("0.03", "0.05", "0.07")
    split = {share: k1["split"][share]["0.07"]["cases"] for share in ("0.5", "0.25", "0.1")}
    windows = {k: math.ceil(v) for k, v in k2["windows_for_ratio"].items()}
    averaged = readings("spread_averaged")
    factor = readings("low_by_selection_factor")
    subduction = FOUND["K4_readings"]["SZ-GENERIC"]
    wrong = MARKS["W6"]["first_version_wrong"].values()
    first = [whole(w["first_version"]) for w in wrong]
    right = [whole(w["recount"]) for w in wrong]
    return [
        f"rule of {FOUND['total_nats']:.2f} nats †",
        # the short list
        f"For a factor of 2: {three(k4['cases_published'], chances)} sequences where the chance "
        f"is 3, 5 or 7 %; {low['cases_published']} where it is {per_cent(low['chance'])}. "
        f"For a no: {', '.join(whole(k4['cases_for_a_no'][c]) for c in chances)}; "
        f"{low['cases_for_a_no']}",
        f"{split['0.5']} cases if a two-way split keeps half of the published gain, "
        f"{split['0.25']} for a quarter, {split['0.1']} for a tenth "
        f"(at the shrunk {k1['shrunk_gain']:.2f} nats an event)",
        f"{k2['cases_published']} new sources of M ≥ 7.5, or {k2['cases_shrunk']} at the shrunk",
        f"{windows['1.0']} windows if counts were Poisson, {windows['7.0']} at the scatter",
        f"a power of {k2['power_at']['15']:.2f} to {k2['power_at']['20']:.2f}",
        f"{k6['cases']['0.7']} families at a share of 0.70, {k6['cases']['0.625']} at 0.625, "
        f"{k6['cases']['0.6']} at 0.60",
        f"{k3['cases']['0.6']} clusters for a share of 0.60, {k3['cases']['0.65']} for 0.65, "
        f"{k3['cases']['0.67']} for 0.67",
        f"of at least {k3['cases']['0.65']} †",
        f"{k5['cases']['0.5']} sequences for half a magnitude unit, {k5['cases']['0.25']} for a "
        "quarter",
        f"needs only {k5['cases']['0.5']} sequences †",
        f"needs {k2['cases_published']} new earthquakes of M ≥ 7.5",
        # the nearest candidate
        f"{per_cent(averaged[0])} in subduction zones, {per_cent(averaged[1])} in shallow "
        f"continental crust and {per_cent(averaged[2])} at oceanic boundaries",
        f"{per_cent(subduction['at_mean_a'])} at the table's mean productivity, "
        f"{per_cent(subduction['at_most_likely_a'])} at its most likely one and "
        f"{per_cent(subduction['spread_averaged'])} averaged over its spread †",
        f"{low['cases_published']} for a yes, {low['cases_for_a_no']} for a no †",
        f"a factor of {factor[0]:.2f} in subduction zones, {factor[1]:.2f} in shallow continental "
        f"crust and {factor[2]:.2f} at oceanic boundaries †",
        f"it would need {three(k4['cases_shrunk'], chances)} sequences †",
        # the marks
        f"smallest gain for 150 targets, {MARKS['W1']['gain']:.3f} †",
        f"the largest is {100 * MARKS['W2']['largest_size']:.2f} % †",
        f"returns its committed {MARKS['W5']['power']:.2f} †",
        f"agreed on {MARKS['W6']['compared'] - len(first)} of {MARKS['W6']['compared']} figures",
        f"{first[0]}, {first[1]} and {first[2]} where {right[0]}, {right[1]} and {right[2]} are "
        "right †",
        "| **W6** | **A second agent's own program agrees on every figure** | **failed** |",
    ]


def phrases_judging() -> list[str]:
    """The author's part of the judging record quotes the same file."""
    subduction = FOUND["K4_readings"]["SZ-GENERIC"]
    factor = readings("low_by_selection_factor")
    low = FOUND["K4_low_chance"]
    return [
        f"gives {per_cent(subduction['at_mean_a'])}, {per_cent(subduction['at_most_likely_a'])} "
        f"or {per_cent(subduction['spread_averaged'])} †",
        f"{per_cent(subduction['spread_averaged_in_table_range'])} † for a subduction M 6",
        f"a factor of {factor[0]:.2f} in subduction zones, {factor[1]:.2f} in shallow continental "
        f"crust and {factor[2]:.2f} at oceanic boundaries †",
        f"needs {low['cases_published']} sequences for a yes and {low['cases_for_a_no']} for a "
        "no †",
    ]


@pytest.mark.parametrize("phrase", phrases_page())
def test_the_page_carries_the_committed_figure(phrase: str) -> None:
    assert phrase in page()


@pytest.mark.parametrize("phrase", phrases_judging())
def test_the_judging_record_carries_the_committed_figure(phrase: str) -> None:
    assert phrase in judging()


def test_the_marks_are_reported_as_they_fell() -> None:
    """Five marks met; the sixth failed and stays failed, with nothing apart after correction."""
    assert [MARKS[f"W{i}"]["pass"] for i in range(1, 7)] == [True] * 5 + [False]
    assert MARKS["W6"]["apart_after_correction"] == {}
    assert len(MARKS["W6"]["first_version_wrong"]) == 3
    for mark in ("W1", "W2", "W3", "W4", "W5"):
        assert f"| {mark} |" in page()


def test_the_page_says_what_it_is() -> None:
    first = page().split("\n## 1.")[0]
    assert "Nothing here is decided, registered or run." in first
    assert "no experiment that could be a go was found" in first
    assert "No earthquake catalogue, event list or waveform was downloaded or opened" in first


def test_the_evidence_was_made_from_the_program_as_committed() -> None:
    """The inputs in the evidence file are the program's, and one cheap figure is recomputed."""
    spec = importlib.util.spec_from_file_location("where_it_can_be_seen_power", PROGRAM)
    assert spec is not None
    assert spec.loader is not None
    program = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = program
    try:
        spec.loader.exec_module(program)
        assert json.loads(json.dumps(program.INPUTS)) == HELD["inputs"]
        again = program.table_readings("SZ-GENERIC", 6.0, 10.0)
        held = FOUND["K4_readings"]["SZ-GENERIC"]
        assert again == pytest.approx(held, rel=1e-9)
        assert program.upper_limit(0, 20) == pytest.approx(1 - 0.025 ** (1 / 20), rel=1e-9)
    finally:
        del sys.modules[spec.name]


if __name__ == "__main__":
    sys.stdout.write("\n".join([*phrases_page(), "", *phrases_judging()]) + "\n")

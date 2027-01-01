"""The figures ``docs/WAVEFORM_INDEX.md`` quotes are the committed ones. SYNTHETIC evidence."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
PAGE = (ROOT / "docs" / "WAVEFORM_INDEX.md").read_text(encoding="utf-8").replace("\u2212", "-")
HELD: dict[str, Any] = json.loads(
    (ROOT / "docs" / "evidence" / "waveform_null.json").read_text(encoding="utf-8")
)
FLAT: dict[str, float | None] = HELD["flat"]
LIMITS: dict[str, list[float] | None] = HELD["limits"]
CELLS = list(HELD["cells"])
FAMILIES = {"counts": "Plain counts", "Q-form": "Stand-ins of the Q form"}
SCATTERS = ("0.0", "0.35", "0.5", "0.71")
Q_FORM = ("Qs", "Qs_abs", "Qs_11", "Qs_58", "Qs_med", "Qs_all")
COUNTS = ("n2", "n3", "nrec")
TIMES = "\u00d7"


def show(p: float | None) -> str:
    """Two figures, as the page prints a chance."""
    if p is None:
        return "none"
    if p == 0:
        return "0"
    text = f"{p:.2g}"
    if "e" in text:
        mantissa, power = text.split("e")
        return f"{mantissa} {TIMES} 10^-{abs(int(power))}"
    return text


def value(key: str) -> float:
    found = FLAT[key]
    assert found is not None, key
    return found


def with_limits(key: str) -> str:
    limits = LIMITS[key]
    assert limits is not None, key
    return f"{show(value(key))} [{show(limits[0])}, {show(limits[1])}]"


def name_of(cell: str) -> str:
    world, scatter = cell.split("-")
    return f"{world}, {int(scatter) / 100:g}"


def test_it_is_synthetic_and_names_the_plan_it_ran_under() -> None:
    assert HELD["synthetic"] is True
    for path, digest in HELD["plan"].items():
        assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == digest
    assert "**SYNTHETIC**" in PAGE


def test_one_mark_failed_and_every_fixed_word_is_withheld() -> None:
    states = {k: v["state"] for k, v in HELD["marks"].items() if "state" in v}
    assert states == {
        "K1": "passed",
        "K2": "passed",
        "K5": "passed",
        "K6": "passed",
        "K7": "failed",
    }
    assert HELD["words"]["withheld"] == "K7 failed"
    assert "**no formal verdict**" in PAGE
    assert "**K7 failed, so there is no verdict.**" in PAGE
    rows = HELD["marks"]["K7"]["rows"]
    assert sorted(k for k, r in rows.items() if not r["passed"]) == [
        "PG-0|n2|p57",
        "PG-71|n2|p57",
    ]
    assert len(rows) == 24
    assert "on 2 of its 24 comparisons" in PAGE
    k6 = HELD["marks"]["K6"]
    assert (k6["compared"], k6["mismatches"], k6["not_recounted"]) == (9441, [], [])
    assert "passed: 9,441 figures" in PAGE
    assert HELD["marks"]["K1"]["reference"]["cases"] == 850


def test_the_sizes_the_page_gives() -> None:
    rows = HELD["cells"].values()
    assert sum(r["cases"] for r in rows) == 580_000
    assert min(r["foreshock"] for r in rows) >= 800
    assert all(r["usable"] for r in rows)
    assert len(CELLS) == 17
    assert "17 cells (world and scatter), 580,000 cases" in PAGE
    assert f"{HELD['processor_hours']:.3f} processor hours" in PAGE


def test_what_the_rules_alone_would_read_is_told_as_it_is() -> None:
    by_rule = HELD["words"]["by rule, before the marks are applied"]
    words = {f: [by_rule[f][s]["word"] for s in SCATTERS] for f in FAMILIES}
    assert words["Q-form"] == [*["not found in what was tried"] * 3, "in between"]
    assert words["counts"] == ["in between"] * 4
    decided = by_rule["counts"]["0.0"]["decided_by"]
    assert all("|Mge|" in key or key.startswith("R-0|") for key in decided)
    assert "at 0 only because of the two selection arms" in PAGE


@pytest.mark.parametrize("family", FAMILIES)
@pytest.mark.parametrize("scatter", SCATTERS)
def test_the_main_table_repeats(family: str, scatter: str) -> None:
    cells = []
    for stat in ("p57", "p64"):
        top = HELD["table"][family][scatter][stat]
        low, high = top["limits"]
        cells.append(f"{show(top['largest'])} [{show(low)}, {show(high)}]")
        cells.append(f"{top['index']} in {top['cell'].split('-')[0]}")
    row = f"| {FAMILIES[family]} | {float(scatter):g} | " + " | ".join(cells) + " |"
    assert row in PAGE


@pytest.mark.parametrize("cell", CELLS)
def test_the_table_of_the_count_repeats(cell: str) -> None:
    key = f"{cell}|n3|plain|"
    row = " | ".join(
        [
            f"| {name_of(cell)}",
            f"{100 * value(cell + '|share'):.1f} %",
            f"{value(key + 'auc'):.2f}",
            f"{100 * value(key + 'h64'):.0f} %",
            with_limits(key + "p57"),
            show(value(key + "p64")),
            f"{show(value(key + 'w57lo'))} to {show(value(key + 'w57hi'))}",
            f"{show(value(key + 'p57_10'))} |",
        ]
    )
    assert row in PAGE


@pytest.mark.parametrize("cell", CELLS)
def test_the_table_of_the_stand_ins_repeats(cell: str) -> None:
    key = f"{cell}|Qs|plain|"
    best = max(Q_FORM, key=lambda i: value(f"{cell}|{i}|plain|p57"))
    row = " | ".join(
        [
            f"| {name_of(cell)}",
            f"{value(key + 'auc'):.2f}",
            f"{100 * value(key + 'h64'):.0f} %",
            with_limits(key + "p57"),
            f"{show(value(f'{cell}|{best}|plain|p57'))} ({best})",
            f"{show(value(f'{cell}|Qs_cat|plain|p57'))} |",
        ]
    )
    assert row in PAGE


@pytest.mark.parametrize("cell", CELLS)
def test_the_tables_of_arms_repeat(cell: str) -> None:
    arms = [show(value(f"{cell}|n3|{a}|p57")) for a in ("plain", "Mge", "Mlt", "Mmatch", "K")]
    fixed = show(value(f"{cell}|n3|plain|fixed57"))
    assert f"| {name_of(cell)} | " + " | ".join(arms) + f" | {fixed} |" in PAGE
    free = with_limits(f"{cell}|Qs_H|plain|p57")
    assert f"| {name_of(cell)} | {show(value(f'{cell}|Qs|plain|p57'))} | {free} |" in PAGE


def test_the_table_of_regions_repeats() -> None:
    keys = [k for k in FLAT if k.startswith("R-") and "|n3|" in k and k.endswith("|p57")]
    assert len(keys) == 14
    for key in keys:
        scatter, _, world, _ = key.split("|")
        others = [show(value(f"{scatter}|{i}|{world}|p57")) for i in ("nrec", "Qs")]
        row = f"| {int(scatter[2:]) / 100:g} | {world} | {with_limits(key)} | "
        assert row + " | ".join(others) + " |" in PAGE


@pytest.mark.parametrize("family", FAMILIES)
@pytest.mark.parametrize("scatter", SCATTERS)
def test_the_table_of_power_repeats(family: str, scatter: str) -> None:
    held = HELD["power"][family][scatter]
    power = held["power"]
    names = ("8|two|0.909", "8|two|0.587", "8|two|0.5", "8|two|0.3", "20|two|0.909")
    shown = [f"{100 * power[k]:.0f} %" for k in (*names, "8|binom|0.909")]
    start = f"| {FAMILIES[family]} | {float(scatter):g} | {held['h0']:.2f} ({held['worst_index']})"
    assert start + " | " + " | ".join(shown) + " |" in PAGE


def test_the_closed_form_rows_and_the_crossings_repeat() -> None:
    for key, row in HELD["marks"]["K7"]["rows"].items():
        cell, index, stat = key.split("|")
        if stat != "p57":
            continue
        low, high = row["limits"]
        simulated = f"{show(row['simulated'])} [{show(low)}, {show(high)}]"
        word = "passed" if row["passed"] else "**failed**"
        start = f"| {int(cell.split('-')[1]) / 100:g} | {index} | {show(row['closed'])}"
        assert f"{start} | {simulated} | {word} |" in PAGE
    for world, per in HELD["crossings"].items():
        for index, row in per.items():
            crosses = [row["crosses"][k] for k in ("0.001", "0.01", "0.05")]
            shown = ["not reached" if x is None else f"{x:.2f}" for x in crosses]
            assert f"| {world} | {index} | " + " | ".join(shown) + " |" in PAGE


def test_the_first_page_says_what_the_tables_say() -> None:
    """The owner's page in round numbers, each tied to the figure it rounds."""
    plain = {s: HELD["table"]["counts"][s]["p57"]["largest"] for s in SCATTERS}
    assert 1.5e-6 < plain["0.0"] < 2.5e-6  # "at most about 2 times in a million"
    assert max(value(f"{c}|{i}|plain|p57") for c in CELLS for i in COUNTS) == max(plain.values())
    good = [value(f"{c}|{i}|plain|p57") for c in CELLS if c.endswith("-71") for i in COUNTS[1:]]
    assert min(good) >= 0.0195  # "2 to 4 times in 100"
    assert max(good) < 0.045
    wider = max(value(f"{c}|{i}|plain|w57hi") for c in CELLS for i in COUNTS)
    assert 0.095 < wider < 0.105  # "up to 10 times in 100"
    for world in ("PG", "GB"):  # "near 0.45 ... near 0.6"
        for index in COUNTS[1:]:
            crosses = HELD["crossings"][world][index]["crosses"]
            assert 0.42 < crosses["0.001"] < 0.48
            assert 0.6 < crosses["0.01"] < 0.63
    stand_ins = sorted((value(f"{c}|{i}|plain|p57"), c) for c in CELLS for i in (*Q_FORM, "Qs_cat"))
    assert stand_ins[-1][0] < 0.002  # "at most 2 times in 1,000"
    assert {c for p, c in stand_ins if p >= 1e-4} == {"GC-71", "CR78-71"}  # "in two worlds"
    assert show(value("R-0|n3|GC|p57")) == "0.021"
    assert show(value("R-71|n3|GC|p57")) == "0.29"
    assert show(value("GA-0|nrec|Mge|p57")) == "0.37"
    rest = [value(f"{c}|{i}|Mge|p57") for c in CELLS if c.endswith("-0") for i in COUNTS]
    assert sorted(rest)[-3] < 0.001  # all but GA's n3 and nrec
    power = HELD["power"]["counts"]
    shown = [round(100 * power[s]["power"]["8|two|0.909"]) for s in SCATTERS]
    assert shown == [98, 65, 44, 3]
    assert round(100 * power["0.71"]["power"]["20|two|0.909"]) == 47
    assert (
        "98 in 100 with no scatter, 65 with a scatter of 0.35, 44 with 0.5 and 3 with 0.71; "
        "20 cases give 47 in 100 at 0.71"
    ) in PAGE


def test_the_sentences_about_the_arms_hold() -> None:
    last = [c for c in CELLS if c.endswith("-71")]

    def ratios(top: str, bottom: str) -> list[float]:
        return [value(f"{c}|n3|{top}") / value(f"{c}|n3|{bottom}") for c in last]

    assert all(1.15 <= r <= 2.55 for r in ratios("K|p57", "plain|p57"))
    assert all(4.0 <= r <= 5.5 for r in ratios("plain|p57", "plain|fixed57"))
    assert all(1.35 <= r <= 1.55 for r in ratios("plain|p57_10", "plain|p57"))
    for cell in CELLS:
        n3, nrec = value(f"{cell}|n3|plain|p57"), value(f"{cell}|nrec|plain|p57")
        assert max(n3 / nrec, nrec / n3) < 2.5
        assert value(f"{cell}|n2|plain|p57") < n3
    none = [c for c in CELLS if c.endswith("-0")]
    assert [round(value(f"{c}|n3|plain|auc"), 2) for c in none] == [0.61, 0.52, 0.55, 0.50, 0.53]
    hits = [round(100 * value(f"{c}|n3|plain|h64")) for c in last]
    assert (min(hits), max(hits)) == (59, 65)
    areas = [value(f"{c}|Qs|plain|auc") for c in CELLS]
    assert (round(min(areas), 2), round(max(areas), 2)) == (0.48, 0.69)

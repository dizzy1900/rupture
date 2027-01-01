"""The figures ``docs/TRAFFIC_LIGHT_NULL.md`` quotes are the committed ones. SYNTHETIC evidence."""

from __future__ import annotations

import hashlib
import json
import statistics
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
PAGE = (ROOT / "docs" / "TRAFFIC_LIGHT_NULL.md").read_text(encoding="utf-8").replace("\u2212", "-")
FIRST = PAGE.split("\n## 2.")[0]
HELD: dict[str, Any] = json.loads(
    (ROOT / "docs" / "evidence" / "traffic_light_null.json").read_text(encoding="utf-8")
)
FLAT: dict[str, Any] = HELD["flat"]
LIMITS: dict[str, Any] = HELD["limits"]
WORDS: dict[str, Any] = HELD["words"]["by the marks and the limits"]
PLAN = ROOT / "experiments" / "_traffic-light-null"
SKELETONS = ("GA", "GB", "GC")
NULLS = ("W1", "W2a", "W2b", "W3", "W4a", "W4b", "W5", "W6a", "W6b")
WORLDS = (*NULLS, "PC", "PC2")
TIMES = "\u00d7"


def value(table: str, row: str, column: str) -> float | None:
    held = FLAT[table]
    found = held["rows"][row][held["columns"].index(column)]
    return None if found is None else float(found)


def sure(table: str, row: str, column: str) -> float:
    found = value(table, row, column)
    assert found is not None, (table, row, column)
    return found


def limits(table: str, row: str, column: str) -> tuple[float, float] | None:
    held = LIMITS.get(table)
    if held is None or row not in held["rows"] or column not in held["columns"]:
        return None
    pair = held["rows"][row][held["columns"].index(column)]
    if pair is None or pair[0] is None or pair[1] is None:
        return None
    return float(pair[0]), float(pair[1])


def word(table: str, row: str, column: str) -> str:
    held = WORDS[table]
    return str(held["rows"][row][held["columns"].index(column)])


def show(x: float | None) -> str:
    """Two figures, as the page prints a share or a chance."""
    if x is None:
        return "none"
    if x == 0:
        return "0"
    if abs(x) < 0.001:
        mantissa, power = f"{x:.1e}".split("e")
        return f"{mantissa} {TIMES} 10^-{abs(int(power))}"
    return f"{x:.2g}"


def with_limits(table: str, row: str, column: str) -> str:
    text = show(value(table, row, column))
    pair = limits(table, row, column)
    return text if pair is None else f"{text} [{show(pair[0])}, {show(pair[1])}]"


def span(values: list[float]) -> str:
    low, high = show(min(values)), show(max(values))
    return low if low == high else f"{low} to {high}"


def in_100(x: float) -> str:
    scaled = 100 * x
    if scaled >= 1:
        return f"{scaled:.0f}"
    return f"{scaled:.1g}"


def span_100(values: list[float]) -> str:
    low, high = in_100(min(values)), in_100(max(values))
    return f"{low} in 100" if low == high else f"{low} to {high} in 100"


def share(where: str, rv: str, row: str, colour: str) -> float:
    """A share under setting K, plain; ``where`` is a skeleton world, a bar, a catalogue world."""
    table = "shares, F and P rows" if row[0] in "FP" else "shares, A, B and M rows"
    return sure(table, f"{where}|K|{rv}|plain", f"{row}|full|{colour}")


def chance(kind: str, skeleton: str, world: str, reading: str, variant: str = "plain") -> float:
    if kind == "PM":
        rv = "program:maxg" if reading == "program" else "text:mean"
        return sure("PM", f"PM|{skeleton}|{world}|2d|{rv}", variant)
    return sure(kind, f"{kind}|{skeleton}|{world}|{reading}", variant)


def table_of_chances() -> list[str]:
    rows = []
    for skeleton in SKELETONS:
        for world in WORLDS:
            cells = [skeleton, world]
            for table, row in (
                ("PF", f"PF|{skeleton}|{world}|program"),
                ("PM", f"PM|{skeleton}|{world}|2d|program:maxg"),
                ("PM", f"PM|{skeleton}|{world}|2d|text:mean"),
                ("Ptable", f"Ptable|{skeleton}|{world}|program"),
                ("Ptable", f"Ptable|{skeleton}|{world}|text"),
            ):
                cells.append(f"{with_limits(table, row, 'plain')}: {word(table, row, 'plain')}")
            rows.append("| " + " | ".join(cells) + " |")
    return rows


def table_of_shares() -> list[str]:
    rows = []
    for skeleton in SKELETONS:
        for world in WORLDS:
            first = f"{skeleton}|{world}|K|text:all|plain"
            mean = f"{skeleton}|{world}|K|text:mean|plain"
            largest = f"{skeleton}|{world}|K|program:maxg|plain"
            later = "shares, A, B and M rows"
            cells = [
                skeleton,
                world,
                with_limits("shares, F and P rows", first, "F|full|red"),
                show(value("shares, F and P rows", first, "F|full|green")),
                with_limits("shares, F and P rows", first, "P|full|red"),
                with_limits(later, mean, "M|full|green"),
                show(value(later, mean, "M|full|red")),
                with_limits(later, largest, "M|full|green"),
                show(value(later, largest, "M|full|red")),
            ]
            rows.append("| " + " | ".join(cells) + " |")
    return rows


def table_of_accuracy() -> list[str]:
    rows = []
    for skeleton in SKELETONS:
        for world in ("W1", "W2a", "PC"):
            for reading in ("program", "text"):
                row = f"{skeleton}|{world}|K|{reading}|plain"
                cells = [skeleton, world, reading]
                cells += [
                    with_limits("accuracy", row, column)
                    for column in ("acc", "bacc", "acc_strict", "bacc_strict")
                ]
                rows.append("| " + " | ".join(cells) + " |")
    return rows


def real_time(skeleton: str, world: str) -> tuple[int, list[float], int]:
    """Rules with 100 rows on both sides: how many, their odds ratios, how many exclude 1."""
    held = FLAT["rt"]
    columns = held["columns"]
    ratios, above = [], 0
    for row, cells in held["rows"].items():
        if not row.startswith(f"rt|{skeleton}|{world}|"):
            continue
        if min(cells[columns.index("F|n")] or 0, cells[columns.index("M|n")] or 0) < 100:
            continue
        ratio = cells[columns.index("psi")]
        if ratio is None:
            continue
        ratios.append(float(ratio))
        pair = limits("rt", row, "psi")
        above += int(pair is not None and pair[0] > 1)
    return len(ratios), ratios, above


def table_of_real_time() -> list[str]:
    rows = []
    for skeleton in SKELETONS:
        for world in WORLDS:
            count, ratios, above = real_time(skeleton, world)
            if not count:
                rows.append(f"| {skeleton} | {world} | 0 | none | none | none | 0 |")
                continue
            rows.append(
                f"| {skeleton} | {world} | {count} | {min(ratios):.2f} | "
                f"{statistics.median(ratios):.2f} | {max(ratios):.2f} | {above} |"
            )
    return rows


def table_of_sizes() -> list[str]:
    rows = []
    for true in ("0.9", "0.75", "0.5"):
        for false in ("0.04", "0.1", "0.2"):
            cells = [true, false]
            for odds in ("1", "2", "3", "5", "10"):
                need = sure("need", f"need|19|{odds}|{true}", false)
                cells.append("more than 200" if need <= 0 or need > 200 else f"{need:.0f}")
            rows.append("| " + " | ".join(cells) + " |")
    return rows


def table_of_green() -> list[str]:
    rows = []
    for true in ("0.46", "0.667", "0.8"):
        cells = [true]
        for null in ("0.1", "0.2", "0.3", "0.4", "0.5"):
            need = sure("needM", f"needM|{true}", null)
            cells.append("none up to 500" if need <= 0 else f"{need:.0f}")
        rows.append("| " + " | ".join(cells) + " |")
    return rows


TABLES = {
    "chances": table_of_chances,
    "shares": table_of_shares,
    "accuracy": table_of_accuracy,
    "real time": table_of_real_time,
    "sizes": table_of_sizes,
    "green": table_of_green,
}


def first_page() -> dict[str, str]:
    """Every figure of the first page, by what it says."""
    every = SKELETONS

    def shares(world: str, rv: str, row: str, colour: str) -> list[float]:
        return [share(f"{s}|{world}", rv, row, colour) for s in every]

    def chances(kind: str, worlds: tuple[str, ...], reading: str) -> list[float]:
        return [chance(kind, s, w, reading) for s in every for w in worlds]

    def accuracies(world: str, reading: str, column: str) -> list[float]:
        return [sure("accuracy", f"{s}|{world}|K|{reading}|plain", column) for s in every]

    ratios = [r for s in every for w in NULLS[:7] for r in real_time(s, w)[1]]
    return {
        "perfect, first rows red": span_100(shares("W1", "text:all", "F", "red")),
        "perfect, first rows green": span_100(shares("W1", "text:all", "F", "green")),
        "perfect, mean, green": span_100(shares("W1", "text:mean", "M", "green")),
        "perfect, mean, red": span_100(shares("W1", "text:mean", "M", "red")),
        "perfect, largest, green": span_100(shares("W1", "program:maxg", "M", "green")),
        "missing, first rows red": span_100(shares("W2a", "text:all", "F", "red")),
        "missing, placebo red": span_100(shares("W2a", "text:all", "P", "red")),
        "two of two, perfect": span_100(
            chances("PF", ("W1",), "program") + chances("PF", ("W1",), "text")
        ),
        "two of two, missing": span_100(
            chances("PF", ("W2a",), "program") + chances("PF", ("W2a",), "text")
        ),
        "two of two, harshest": span_100(
            chances("PF", ("W2b", "W5"), "program") + chances("PF", ("W2b", "W5"), "text")
        ),
        "two of two, planted": span_100(
            chances("PF", ("PC",), "program") + chances("PF", ("PC",), "text")
        ),
        "green side, largest, perfect": span_100(chances("PM", ("W1",), "program")),
        "green side, mean, most": show(max(chances("PM", NULLS, "text"))),
        "green side, planted, least": show(
            min(chances("PM", ("PC", "PC2"), "program") + chances("PM", ("PC", "PC2"), "text"))
        ),
        "table, perfect": span_100(chances("Ptable", ("W1",), "program")),
        "table, missing": span_100(chances("Ptable", ("W2a",), "program")),
        "table, text, most": show(max(chances("Ptable", NULLS, "text"))),
        "table, planted": span_100(
            chances("Ptable", ("PC",), "program") + chances("Ptable", ("PC",), "text")
        ),
        "accuracy, largest, perfect": span(accuracies("W1", "program", "acc")),
        "balanced, largest, perfect": span(accuracies("W1", "program", "bacc")),
        "balanced, largest, missing": span(accuracies("W2a", "program", "bacc")),
        "accuracy, mean, perfect": span(accuracies("W1", "text", "acc")),
        "balanced, mean, perfect": span(accuracies("W1", "text", "bacc")),
        "odds, least": f"{min(ratios):.1f}",
        "odds, most": f"{max(ratios):.1f}",
    }


PHRASES = {
    "perfect, first rows red": "red for {} of first earthquakes",
    "perfect, first rows green": "green for {}",
    "perfect, mean, green": "green for {} and",
    "perfect, mean, red": "and red for {}.",
    "perfect, largest, green": "green for {} of mainshocks",
    "missing, first rows red": "red for {} of first earthquakes that a larger one followed",
    "missing, placebo red": "and for {} of those that nothing followed",
    "two of two, perfect": "perfect catalogue: {}",
    "two of two, missing": "uses: {}",
    "two of two, harshest": "harsher curve of ours: {}",
    "two of two, planted": "planted: {}",
    "green side, largest, perfect": "with no signal at all, {}",
    "green side, mean, most": "at most {}",
    "green side, planted, least": "at least {}",
    "table, perfect": "whole table: {} in a perfect catalogue",
    "table, missing": "{} with early aftershocks missing",
    "table, text, most": "never above {}",
    "table, planted": "effect planted it comes out {}",
    "accuracy, largest, perfect": "scores {} in plain accuracy",
    "balanced, largest, perfect": "{} in balanced accuracy in a perfect catalogue",
    "balanced, largest, missing": "{} with early aftershocks missing",
    "accuracy, mean, perfect": "the mean it scores {}",
    "balanced, mean, perfect": "and {} balanced",
    "odds, least": "between {}",
    "odds, most": "and {}",
}


def test_it_is_synthetic_and_names_the_plan_it_ran_under() -> None:
    assert HELD["synthetic"] is True
    assert "SYNTHETIC" in PAGE.split("\n## 1.")[0]
    assert HELD["stamp"]["study"]["development"] is False
    for name, digest in HELD["plan"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
    assert sorted(Path(name).name for name in HELD["plan"]) == sorted(
        path.name
        for path in PLAN.iterdir()
        if path.name in ("plan.md", "formats.md", "formats-k1.md")
        or path.name.startswith("amendment-")
    )


def test_the_marks_are_told_as_they_fell() -> None:
    states = {name: mark["state"] for name, mark in HELD["marks"].items()}
    assert states == {
        "K1": "passed",
        "K2": "passed",
        "K3": "passed",
        "K4": "passed",
        "K5": "passed",
        "K6": "passed",
        "K7": "applied",
        "K8": "not needed",
    }
    assert "K1 to K6 passed" in PAGE
    recount = HELD["marks"]["K5"]
    assert recount["differing"] == 0
    assert f"{recount['compared']:,} figures" in PAGE
    too_few = HELD["marks"]["K7"]
    assert f"{too_few['too_few']} of {too_few['cells']}" in PAGE


def test_the_sizes_the_page_gives() -> None:
    cases = FLAT["cases"]
    columns = cases["columns"]
    drawn = sum(
        sum(cases["rows"][s][columns.index(f"cases|{k}")] for k in range(4)) for s in SKELETONS
    )
    first = sum(cases["rows"][s][columns.index("judged|F")] for s in SKELETONS)
    others = sum(cases["rows"][s][columns.index("judged|A")] for s in SKELETONS)
    assert all(cases["rows"][s][columns.index("unpaired")] == 0 for s in SKELETONS)
    assert f"{drawn:,.0f} invented sequences" in PAGE
    assert f"{first:,.0f} foreshock cases" in FIRST
    assert f"{others:,.0f} mainshock cases" in FIRST
    assert f"{HELD['processor_hours']:.2f} processor hours" in PAGE
    assert HELD["processor_hours"] < 4


def test_the_published_table_and_the_rule_that_knows_nothing() -> None:
    published = FLAT["published"]["rows"]["published"]
    assert [round(x, 3) for x in published] == [0.952, 0.974, 0.69, 0.833]
    assert round(FLAT["knownothing"]["rows"]["knownothing"][0], 3) == 0.905
    for text in ("20 of 21 = 0.952", "19 of 21 = 0.905", "0.974", "20 of 29 = 0.69"):
        assert text in PAGE, text
    assert "by one row" in FIRST


@pytest.mark.parametrize("name", sorted(TABLES))
def test_each_table_repeats(name: str) -> None:
    for row in TABLES[name]():
        assert row in PAGE, row


@pytest.mark.parametrize("name", sorted(PHRASES))
def test_the_first_page_says_what_the_tables_say(name: str) -> None:
    sentence = PHRASES[name].format(first_page()[name])
    assert sentence in FIRST, sentence


def test_the_words_of_the_first_page_are_the_fixed_ones() -> None:
    """The fixed words behind the first page's four findings."""
    every = SKELETONS
    for reading in ("program", "text"):
        assert {word("PF", f"PF|{s}|W1|{reading}", "plain") for s in every} == {"rare"}
    assert {word("PM", f"PM|{s}|W1|2d|program:maxg", "plain") for s in every} == {"reached"}
    mean = {word("PM", f"PM|{s}|{w}|2d|text:mean", "plain") for s in every for w in NULLS}
    assert mean == {"not found in what was tried", "too few rows"}
    assert word("PF", "PF|GA|W2a|program", "plain") == "reached"
    assert word("PF", "PF|GA|W2a|program", "careful") == "too few rows"
    assert {word("PF", f"PF|{s}|W2a|program", "plain") for s in ("GB", "GC")} == {"too few rows"}
    assert {word("Ptable", f"Ptable|{s}|W1|program", "plain") for s in every} == {"rare"}
    assert word("Ptable", "Ptable|GA|W2a|program", "plain") == "in between"
    reached = {
        (s, w)
        for s in every
        for w in NULLS
        if word("Ptable", f"Ptable|{s}|{w}|program", "plain") == "reached"
    }
    assert reached == {("GA", "W2b"), ("GA", "W5")}
    assert "in the harshest worlds only" in PAGE
    text = {word("Ptable", f"Ptable|{s}|{w}|text", "plain") for s in every for w in NULLS}
    assert text == {"not found in what was tried", "too few rows"}
    planted = {
        word("Ptable", f"Ptable|{s}|PC|{r}", "plain") for s in every for r in ("program", "text")
    }
    assert planted == {"reached"}


def test_the_label_adds_nothing_in_a_perfect_catalogue() -> None:
    """F minus P in W1: every interval holds 0 but one, and the page says which."""
    outside = []
    for skeleton in SKELETONS:
        for setting in "KRA":
            for rv in ("text:all", "program:all"):
                row = f"d|FP|{skeleton}|W1|{setting}|{rv}|plain"
                pair = limits("d|FP", row, "all|red")
                assert pair is not None, row
                if not pair[0] <= 0 <= pair[1]:
                    outside.append((skeleton, setting, rv))
    assert outside == [("GB", "K", "program:all")]
    assert "17 of the 18" in PAGE
    window = [sure("d|PA", f"d|PA|{s}|W2a|K|text:all|plain", "red") for s in SKELETONS]
    assert f"adds {span(window)} to the red share" in PAGE


def test_the_bent_scale_with_the_careful_cut_is_told() -> None:
    chances = [sure("PM", f"PM|{s}|W6b|2d|text:mean", "careful") for s in SKELETONS]
    assert f"{span(chances)} at 2 days" in PAGE
    at_one_day = sure("PM", "PM|GA|W6b|1d|text:mean", "careful")
    assert f"{show(at_one_day)} at 1 day" in PAGE
    green = [
        sure("shares, A, B and M rows", f"{s}|W6b|R|text:mean|careful", "M|full|green")
        for s in SKELETONS
    ]
    assert f"green for {span(green)} of mainshock rows" in PAGE


def test_the_ranges_over_the_open_choices() -> None:
    held = FLAT["range"]
    columns = held["columns"]
    for skeleton in SKELETONS:
        cells = held["rows"][f"range|{skeleton}|W1"]
        row = (
            f"| {skeleton} | "
            + " | ".join(
                f"{show(cells[columns.index(f'{kind}|min')])} to "
                f"{show(cells[columns.index(f'{kind}|max')])} "
                f"(median {show(cells[columns.index(f'{kind}|median')])})"
                for kind in ("F|red", "M|green", "M|red")
            )
            + " |"
        )
        assert row in PAGE, row


def test_the_years_are_the_plain_arithmetic_the_page_says() -> None:
    per_row = 34 / 2
    for rows in (4, 10, 40):
        assert f"{rows} foreshock rows" in PAGE
        assert f"{rows * per_row:.0f} years" in PAGE
    assert sure("need", "need|19|3|0.9", "0.04") == 4
    assert sure("need", "need|19|3|0.75", "0.1") == 10
    assert sure("need", "need|19|3|0.5", "0.1") == 40
    others = [sure("rt ratio", f"rt|{s}|ratio", "0") for s in SKELETONS]
    assert f"{min(others):.0f} to {max(others):.0f} cases that nothing followed" in PAGE
    cases = FLAT["cases"]["rows"]
    waiting = [
        cases[s][0] / n / (cases[s][1] + cases[s][2])
        for s, n in zip(SKELETONS, others, strict=True)
    ]
    assert f"{min(waiting):.2f} to {max(waiting):.2f} of our foreshock cases" in PAGE


def test_the_positive_control_is_told_as_it_fell() -> None:
    rows = HELD["marks"]["K4"]["rows"]
    assert len(rows) == 9
    assert all(row["passed"] and not row["left_out"] for row in rows.values())
    first = [row["F_median"] for row in rows.values()]
    later = [row["A_median"] for row in rows.values()]
    above = [row["F_share"] - row["F_share_W1"] for row in rows.values()]
    above += [row["A_share"] - row["A_share_W1"] for row in rows.values()]
    assert f"median ratio of F rows {span(first)}, of mainshock rows {span(later)}" in PAGE
    assert f"shares {span(above)} above" in PAGE


def test_what_stands_beside_the_tables() -> None:
    def shares(worlds: tuple[str, ...], rv: str, row: str, colour: str) -> list[float]:
        return [share(f"{s}|{w}", rv, row, colour) for s in SKELETONS for w in worlds]

    missing = ("W2a", "W2b", "W5")
    assert f"F rows are red for {span(shares(missing, 'text:all', 'F', 'red'))}" in PAGE
    planted = ("PC", "PC2")
    green = shares(planted, "text:mean", "M", "green")
    green += shares(planted, "program:maxg", "M", "green")
    assert (
        f"F rows are red for {span(shares(planted, 'text:all', 'F', 'red'))}, "
        f"mainshock rows green for {span(green)}, "
        f"placebo rows red for at most {show(max(shares(planted, 'text:all', 'P', 'red')))}"
    ) in PAGE
    mean = shares(NULLS, "text:mean", "M", "green")
    largest = shares(NULLS, "program:maxg", "M", "green")
    assert f"With the mean the null's green share is {span(mean)}" in PAGE
    assert f"With the largest window the null's share is {span(largest)}" in PAGE
    readings = ("program", "text")
    both = [chance("Ptable", s, w, r) for s in SKELETONS for w in planted for r in readings]
    assert f"**The published effect gives the table** {span(both)} of the time" in PAGE
    assert f"{with_limits('PF', 'PF|GA|W2a|program', 'careful')}, on fewer than 100 rows" in PAGE
    label = with_limits("d|FP", "d|FP|GA|W2a|R|text:all|plain", "all|red")
    later = with_limits("d|FP", "d|FP|GA|W2a|A|text:all|plain", "all|red")
    assert f"by {label} with a blind time of 12 hours and {later} with 3 days" in PAGE
    linear = FLAT["linearity"]["rows"]
    plain = [cells[0] for key, cells in linear.items() if key.split("|")[-1] in NULLS[:7]]
    bent = [cells[0] for key, cells in linear.items() if key.split("|")[-1] in NULLS[7:]]
    assert f"at most {show(max(plain))} of the values in W1 to W5 and {span(bent)} in" in PAGE

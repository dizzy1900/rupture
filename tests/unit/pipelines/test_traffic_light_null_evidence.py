"""The figures ``docs/TRAFFIC_LIGHT_NULL.md`` quotes are the committed ones. SYNTHETIC evidence."""

from __future__ import annotations

import hashlib
import json
import math
import statistics
from pathlib import Path
from typing import Any

import numpy as np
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
                ("PM", f"PM|{skeleton}|{world}|2d|text:max"),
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


def by_size(key: str) -> str:
    cells = HELD["by_size"]["all"]["rows"][key][0]
    if cells[0] is None:
        return "none"
    text = show(cells[0])
    if cells[1] is not None and cells[2] is not None:
        text += f" [{show(cells[1])}, {show(cells[2])}]"
    return f"{text}: {cells[3]}"


def table_of_classes() -> list[str]:
    """The largest window by the number of events: shares of mainshock rows and the green side."""
    rows = []
    table = "shares by size and reference, A, B and M rows"
    for skeleton in SKELETONS:
        for world in ("W1", "W2a"):
            row = f"{skeleton}|{world}|K|program:maxg|plain"
            cells = [skeleton, world]
            for size in ("mid", "big"):
                green = show(value(table, row, f"M|{size}|green"))
                cells.append(f"{green} ({sure(table, row, f'A|{size}|n'):.0f})")
            for size in ("mid", "big"):
                cells.append(by_size(f"{size}|PM|{skeleton}|{world}|2d|program:maxg"))
            rows.append("| " + " | ".join(cells) + " |")
    return rows


def table_of_blind_times() -> list[str]:
    """Red among foreshock and placebo rows by blind time, the text's reading."""
    rows = []
    table = "shares, F and P rows"
    for skeleton in SKELETONS:
        for world, variant in (("W1", "plain"), ("W2a", "plain"), ("W2a", "careful")):
            cells = [skeleton, world, variant]
            for kind in "FP":
                for setting in "KRA":
                    row = f"{skeleton}|{world}|{setting}|text:all|{variant}"
                    if value(table, row, f"{kind}|full|red") is None:
                        cells.append("none")
                        continue
                    count = sure(table, row, f"{kind}|full|n")
                    cells.append(f"{with_limits(table, row, f'{kind}|full|red')} ({count:.0f})")
            rows.append("| " + " | ".join(cells) + " |")
    return rows


TABLES = {
    "classes": table_of_classes,
    "blind times": table_of_blind_times,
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
    fp = "shares, F and P rows"
    classes = "shares by size and reference, A, B and M rows"
    both = ("program", "text")

    def shares(world: str, rv: str, row: str, colour: str) -> list[float]:
        return [share(f"{s}|{world}", rv, row, colour) for s in every]

    def later(kind: str) -> list[float]:
        rows = [f"{s}|W2a|{setting}|text:all|plain" for s in every for setting in "RA"]
        return [sure(fp, row, f"{kind}|full|red") for row in rows]

    def chances(kind: str, worlds: tuple[str, ...], readings: tuple[str, ...]) -> list[float]:
        return [chance(kind, s, w, r) for s in every for w in worlds for r in readings]

    def accuracies(world: str, reading: str, column: str) -> list[float]:
        return [sure("accuracy", f"{s}|{world}|K|{reading}|plain", column) for s in every]

    def largest(size: str) -> list[float]:
        return [sure(classes, f"{s}|W1|K|program:maxg|plain", f"M|{size}|green") for s in every]

    def green_side(size: str) -> list[float]:
        rows = HELD["by_size"]["all"]["rows"]
        return [float(rows[f"{size}|PM|{s}|W1|2d|program:maxg"][0][0]) for s in every]

    label = [
        sure("d|FP", f"d|FP|GA|W2a|R|{rv}|plain", "all|red") for rv in ("text:all", "program:all")
    ]
    bent = [sure("PM", f"PM|{s}|W6b|1d|text:mean", "careful") for s in every]
    red = [share(f"{s}|W1", "program:maxg", "M", "red") for s in every]
    one_red = [1 - (1 - r) ** 27 for r in red]
    best = limits("PF", "PF|GA|W2a|program", "plain")
    assert best is not None
    held = f"{in_100(chance('PF', 'GA', 'W2a', 'program'))} [{in_100(best[0])}, {in_100(best[1])}]"
    ratios = [r for s in every for w in NULLS[:7] for r in real_time(s, w)[1]]
    bent_ratios = [r for s in every for w in NULLS[7:] for r in real_time(s, w)[1]]
    return {
        "perfect, first rows red": span_100(shares("W1", "text:all", "F", "red")),
        "perfect, first rows red, program": span_100(shares("W1", "program:all", "F", "red")),
        "perfect, first rows green": span_100(shares("W1", "text:all", "F", "green")),
        "two of two, perfect": span_100(chances("PF", ("W1",), both)),
        "missing, first rows red": span_100(shares("W2a", "text:all", "F", "red")),
        "missing, placebo red": span_100(shares("W2a", "text:all", "P", "red")),
        "missing, later, first rows": span_100(later("F")),
        "missing, later, placebo": span_100(later("P")),
        "missing, later, label": span_100(label),
        "two of two, missing": span_100(chances("PF", ("W2a",), both)),
        "two of two, best filled": held,
        "two of two, planted": span_100(chances("PF", ("PC2",), both)),
        "largest, shorter": span_100(largest("mid")),
        "largest, longer": span_100(largest("big")),
        "green side, shorter": span_100(green_side("mid")),
        "green side, longer": span_100(green_side("big")),
        "perfect, mean, green": span_100(shares("W1", "text:mean", "M", "green")),
        "green side, planted, least": in_100(min(chances("PM", ("PC", "PC2"), both))),
        "green side, bent": span_100(bent),
        "table, perfect": span_100(chances("Ptable", ("W1",), ("program",))),
        "table, missing": span_100(chances("Ptable", ("W2a",), ("program",))),
        "table, planted": span_100(chances("Ptable", ("PC", "PC2"), both)),
        "one red": span_100(one_red),
        "accuracy, largest, perfect": span(accuracies("W1", "program", "acc")),
        "balanced, largest, perfect": span(accuracies("W1", "program", "bacc")),
        "balanced, largest, missing": span(accuracies("W2a", "program", "bacc")),
        "accuracy, mean, perfect": span(accuracies("W1", "text", "acc")),
        "balanced, mean, perfect": span(accuracies("W1", "text", "bacc")),
        "odds, least": f"{min(ratios):.1f}",
        "odds, most": f"{max(ratios):.1f}",
        "odds, bent": f"{max(bent_ratios):.0f}",
    }


PHRASES = {
    "perfect, first rows red": "red for {} of first earthquakes",
    "perfect, first rows red, program": "({} with the reference as the authors' program takes it)",
    "perfect, first rows green": "green for {}, whether",
    "two of two, perfect": "perfect catalogue: {}",
    "missing, first rows red": "red for {} of foreshocks and",
    "missing, placebo red": "and for {} of placebos",
    "missing, later, first rows": "still red for {} of foreshocks",
    "missing, later, placebo": "and for {} of placebos",
    "missing, later, label": "redder than placebos by {}",
    "two of two, missing": "came out {} (",
    "two of two, best filled": "the best-filled world: {}",
    "two of two, planted": "against {} with the published effect planted",
    "largest, shorter": "green for {} of mainshocks with 400 to 1,999 earthquakes",
    "largest, longer": "and for {} with more",
    "green side, shorter": "came out {} for the shorter sequences",
    "green side, longer": "and {} for the longer",
    "perfect, mean, green": "the light was green for {}, and",
    "green side, planted, least": "planted at least {} in 100",
    "green side, bent": "with a mean {}",
    "table, perfect": "largest window: {} in a perfect catalogue",
    "table, missing": "{} with early aftershocks missing",
    "table, planted": "With the effect planted: {}",
    "one red": "only {} times",
    "accuracy, largest, perfect": "scores {} the paper's way",
    "balanced, largest, perfect": "Balanced accuracy there is {}",
    "balanced, largest, missing": "({} with early aftershocks missing",
    "accuracy, mean, perfect": "perfect catalogue scores {},",
    "balanced, mean, perfect": "and {} balanced",
    "odds, least": "were red {} to",
    "odds, most": "to {} times as often",
    "odds, bent": "up to {} times with a bent one",
}


def test_the_sentences_that_say_never_hold_everywhere() -> None:
    """Sentences with "any", "never" and "no": over every cell they speak of."""
    chances = FLAT["PM"]
    plain, check = chances["columns"].index("plain"), chances["columns"].index("check")
    careful = [chances["columns"].index(name) for name in ("careful", "careful+check")]
    kinds = ("text:mean", "text:median", "text:all", "program:all")
    cut, above = [], []
    for skeleton in SKELETONS:
        for world in NULLS:
            for blind in ("1d", "2d"):
                for kind in kinds:
                    cells = chances["rows"][f"PM|{skeleton}|{world}|{blind}|{kind}"]
                    cut += [cells[plain] or 0.0, cells[check] or 0.0]
                    if world != "W6b":
                        above += [cells[i] or 0.0 for i in careful]
    assert max(cut) < 3e-5
    assert max(above) < 3e-5
    assert "at most 3 in 100,000" in FIRST
    tables = FLAT["Ptable"]["rows"]
    mean = [
        c or 0.0
        for key, cells in tables.items()
        for c in cells
        if key.endswith("|text") and key.split("|")[2] in NULLS
    ]
    assert max(mean) < 1e-6
    assert "never above 1 in a million" in FIRST
    accuracy = FLAT["accuracy"]
    column = accuracy["columns"].index("bacc_strict")
    strict = {
        key: cells[column] or 0.0
        for key, cells in accuracy["rows"].items()
        if key.split("|")[1] in NULLS
    }
    best = max(strict, key=lambda key: strict[key])
    assert best.split("|")[1] == "W2b"
    assert f"the highest was {show(strict[best])}, in one of our harshest" in FIRST
    at_or_above = sum(
        share(f"{s}|{w}", "program:maxg", "M", "green") >= 18 / 27 for s in SKELETONS for w in NULLS
    )
    assert f"in {at_or_above} of {len(SKELETONS) * len(NULLS)} catalogues" in PAGE


def test_the_words_the_linearity_check_changes_are_listed() -> None:
    changed = []
    for table in ("PF", "Ptable"):
        held = WORDS[table]
        plain, check = held["columns"].index("plain"), held["columns"].index("check")
        for key, cells in held["rows"].items():
            if cells[plain] != cells[check]:
                _, skeleton, world, reading = key.split("|")
                changed.append((table, skeleton, world, reading, cells[plain], cells[check]))
    assert len(changed) == 5
    assert {(skeleton, world) for _, skeleton, world, _, _, _ in changed} == {
        ("GA", "W4b"),
        ("GC", "W6a"),
    }
    assert "in five cells of two catalogues" in PAGE
    held = WORDS["PM"]
    plain, check = held["columns"].index("plain"), held["columns"].index("check")
    for key, cells in held["rows"].items():
        if "|2d|" in key and key.endswith(("program:maxg", "text:mean")):
            assert cells[plain] == cells[check], key


def _product(world: str, rv: str, kind: str) -> float:
    """One row of each of the two published places, GA: gap class 1 under K, 3 under A."""
    table = "shares, F and P rows"
    first = sure(table, f"GA|{world}|K|{rv}|plain", f"{kind}1|full|red")
    second = sure(table, f"GA|{world}|A|{rv}|plain", f"{kind}3|full|red")
    return first * second


def _bent(table: str, settings: str, rv: str, column: str) -> list[float]:
    return [sure(table, f"{s}|W6b|{st}|{rv}|careful", column) for s in SKELETONS for st in settings]


def _ratios(worlds: tuple[str, ...]) -> list[tuple[float, str]]:
    held = FLAT["rt"]
    columns = held["columns"]
    found = []
    for row, cells in held["rows"].items():
        if row.split("|")[2] not in worlds or cells[columns.index("psi")] is None:
            continue
        if min(cells[columns.index("F|n")] or 0, cells[columns.index("M|n")] or 0) >= 100:
            found.append((float(cells[columns.index("psi")]), row))
    return sorted(found)


def _pair(pair: tuple[float, float] | None) -> str:
    assert pair is not None
    return f"{show(pair[0])} to {show(pair[1])}"


def beside() -> dict[str, tuple[str, str]]:
    """Figures in the running text: what is printed, and the words it stands in."""
    fp, am = "shares, F and P rows", "shares, A, B and M rows"
    accuracy = FLAT["accuracy"]
    strict = accuracy["columns"].index("bacc_strict")
    null = {k: c[strict] or 0.0 for k, c in accuracy["rows"].items() if k.split("|")[1] in NULLS}
    best = max(null, key=lambda key: null[key])
    mild = [v for k, v in null.items() if k.split("|")[1] in ("W1", "W2a")]
    plain, bent = _ratios(NULLS[:7]), _ratios(NULLS[7:])
    above = sum(1 for _, row in plain if (limits("rt", row, "psi") or (0, 0))[1] > 3)
    text_w2a = [f"{s}|W2a|K|text|plain" for s in SKELETONS]
    return {
        "pf mid": (by_size("mid|PF|GA|W2a|program"), "{} for the shorter class"),
        "pf big": (by_size("big|PF|GA|W2a|program"), "{} for the longer"),
        "max GA": (with_limits("PM", "PM|GA|W1|2d|text:max", "plain"), "reached in GA ({})"),
        "max GB": (with_limits("PM", "PM|GB|W1|2d|text:max", "plain"), "**rare** in GB ({})"),
        "max GC": (with_limits("PM", "PM|GC|W1|2d|text:max", "plain"), "in between in GC ({})"),
        "placebo program": (show(_product("W2a", "program:all", "P")), "is {} in the program's"),
        "placebo text": (show(_product("W2a", "text:all", "P")), "and {} in the text's"),
        "pair program": (show(chance("PF", "GA", "W2a", "program")), "against {} and"),
        "pair text": (show(chance("PF", "GA", "W2a", "text")), "and {} for foreshock rows"),
        "placebo W1": (
            span([_product("W1", rv, "P") for rv in ("program:all", "text:all")]),
            "the placebo product is {}, as",
        ),
        "B green": (
            span([share(f"{s}|W1", "program:maxg", "B", "green") for s in SKELETONS]),
            "are green for {} with no signal",
        ),
        "text W2a acc": (
            span([sure("accuracy", row, "acc") for row in text_w2a]),
            "the mean gives {} and",
        ),
        "text W2a bacc": (
            span([sure("accuracy", row, "bacc") for row in text_w2a]),
            "and {} balanced.",
        ),
        "strict best": (with_limits("accuracy", best, "bacc_strict"), "the highest is {}, in GA"),
        "strict W1 W2a": (show(max(mild)), "it is at most {}. This"),
        "label program R": (
            with_limits("d|FP", "d|FP|GA|W2a|R|program:all|plain", "all|red"),
            "and by {} and",
        ),
        "label program A": (
            with_limits("d|FP", "d|FP|GA|W2a|A|program:all|plain", "all|red"),
            "and {} in the program's",
        ),
        "label GC": (
            with_limits("d|FP", "d|FP|GC|W2a|A|program:all|plain", "all|red"),
            "GC has {} at 3 days",
        ),
        "label W2b R": (
            with_limits("d|FP", "d|FP|GA|W2b|R|text:all|plain", "all|red"),
            "GA has {} and",
        ),
        "label W2b A": (
            with_limits("d|FP", "d|FP|GA|W2b|A|text:all|plain", "all|red"),
            "and {}.\n- **Two routes",
        ),
        "window GC": (
            with_limits("d|PA", "d|PA|GC|W2a|R|program:all|plain", "red"),
            "in the program's reading ({})",
        ),
        "bent M 1d": (span(_bent(am, "A", "text:mean", "M|full|green")), "at 1 day for {}."),
        "bent F early": (
            span(
                [
                    v
                    for s in SKELETONS
                    for st in "KR"
                    if (v := value(fp, f"{s}|W6b|{st}|text:all|careful", "F|full|green"))
                    is not None
                ]
            ),
            "{} read after 1 hour or 12 hours",
        ),
        "bent F late": (span(_bent(fp, "A", "text:all", "F|full|green")), "{} after 3 days."),
        "bent GA": (with_limits("PM", "PM|GA|W6b|1d|text:mean", "careful"), "in GA ({})"),
        "bent GC": (with_limits("PM", "PM|GC|W6b|1d|text:mean", "careful"), "and GC ({})"),
        "bent GB": (show(sure("PM", "PM|GB|W6b|1d|text:mean", "careful")), "GB has {} on too few"),
        "bent M red": (
            show(max(_bent(am, "KRA", "text:mean", "M|full|red"))),
            "at most {} of mainshock rows",
        ),
        "bent F red": (
            span(_bent(fp, "A", "text:all", "F|full|red")),
            "and {} of foreshock rows read after 3 days",
        ),
        "rt rules": (str(len(plain)), "point values over {} rules"),
        "rt above": (str(above), "{} of them have an upper limit above 3"),
        "rt largest": (_pair(limits("rt", plain[-1][1], "psi")), "the largest has limits {}."),
        "rt bent": (_pair(limits("rt", bent[-1][1], "psi")), "up to 15 (limits {})"),
    }


@pytest.mark.parametrize("name", sorted(beside()))
def test_the_running_text_says_what_the_evidence_says(name: str) -> None:
    printed, around = beside()[name]
    assert around.format(printed) in PAGE, around.format(printed)


def test_the_careful_cut_by_blind_time_is_told() -> None:
    table = "shares, F and P rows"
    kept = []
    for setting in "KRA":
        careful = sure(table, f"GA|W2a|{setting}|text:all|careful", "F|full|n")
        plain = sure(table, f"GA|W2a|{setting}|text:all|plain", "F|full|n")
        kept.append(f"{careful:.0f} of {plain:.0f}")
    assert (
        f"leaves {kept[0]} one-hour rows, {kept[1]} twelve-hour rows and {kept[2]} three-day rows"
    ) in PAGE
    plain = sure(table, "GA|W2a|R|text:all|plain", "F|full|red")
    careful = sure(table, "GA|W2a|R|text:all|careful", "F|full|red")
    perfect = sure(table, "GA|W1|R|text:all|plain", "F|full|red")
    assert f"falls from {show(plain)} to {show(careful)}" in PAGE
    assert f"the perfect catalogue's {perfect:.2f}" in PAGE
    late = [sure(table, f"GA|W2a|A|text:all|{v}", "F|full|red") for v in ("careful", "plain")]
    assert f"it stays at {span(late)}" in PAGE
    counts = [
        sure(table, "GA|W2a|K|text:all|plain", "P1|full|n"),
        sure(table, "GA|W2a|A|text:all|plain", "P3|full|n"),
    ]
    assert f"rests on {counts[0]:.0f} and {counts[1]:.0f} rows" in PAGE


def test_the_years_of_the_other_rows_and_of_the_candidate_list() -> None:
    assert f"76 others take {76 / 27 * 34:.0f} years" in PAGE
    each = 1 / (58 / 34 / 20)
    assert f"one foreshock candidate in about {each:.0f} years" in PAGE
    assert f"between about {4 * each:.0f} years" in PAGE
    assert f"and about {8 * each:.0f}." in PAGE
    assert f"as low as {0.025**0.5:.2f}" in PAGE
    needs = FLAT["needM"]
    cells = needs["rows"]["needM|0.667"]
    against = [cells[needs["columns"].index(c)] for c in ("0.4", "0.5")]
    assert (
        f"({against[0]:.0f} against a null share of 0.4 and {against[1]:.0f} against 0.5)" in PAGE
    )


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


def test_the_size_classes_are_named_where_the_word_differs() -> None:
    rows = HELD["by_size"]["all"]["rows"]

    def by_class(size: str, key: str) -> str:
        return str(rows[f"{size}|{key}"][0][3])

    green = {s: by_class("mid", f"PM|{s}|W1|2d|program:maxg") for s in SKELETONS}
    assert green == {"GA": "in between", "GB": "reached", "GC": "reached"}
    longer = {s: by_class("big", f"PM|{s}|W1|2d|program:maxg") for s in SKELETONS}
    assert longer == {"GA": "reached", "GB": "too few rows", "GC": "too few rows"}
    assert by_class("mid", "PF|GA|W2a|program") == "in between"
    assert by_class("big", "PF|GA|W2a|program") == "too few rows"
    assert "**in between** in GA and **reached** in GB and GC" in PAGE
    assert "**reached** in GA and has too few rows in GB and GC" in PAGE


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
    words = [word("PM", f"PM|{s}|W6b|1d|text:mean", "careful") for s in SKELETONS]
    assert words == ["reached", "too few rows", "reached"]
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


def _green_side(a: Any, b: Any) -> float:
    """At least 18 green and at most 1 red of 25 rows with shares ``a`` and 2 with ``b``."""

    def chances(n: int, red: float, green: float) -> dict[tuple[int, int], float]:
        yellow = max(1.0 - red - green, 0.0)
        return {
            (i, j): math.comb(n, i)
            * math.comb(n - i, j)
            * green**i
            * red**j
            * yellow ** (n - i - j)
            for i in range(n + 1)
            for j in range(min(n - i, 1) + 1)
        }

    pair = chances(2, *b)
    return sum(
        p * q
        for (i, j), p in chances(25, *a).items()
        for (k, m), q in pair.items()
        if i + k >= 18 and j + m <= 1
    )


def test_the_green_side_under_the_programs_reference_is_recounted_from_the_stored_counts() -> None:
    """The evidence file has no mean or median with the program's reference; the counts do."""
    counts = np.load(ROOT / "experiments" / "_traffic-light-null" / "counts.npz")

    def shares(table: str, world: int, blind: int, ref: int, value: int) -> Any:
        # axes: world, gap class, size class, blind, reference, value, variant, code from -4 to 2
        cells = counts[table][world, :, 1:, blind, ref, value, 0]
        codes = cells.reshape(-1, 7).sum(axis=0)[4:].astype(float)
        return codes[0] / codes.sum(), codes[2] / codes.sum()

    found = {
        (skeleton, name, blind, ref, value): _green_side(
            shares(f"{skeleton}|var_A", world, blind, ref, value),
            shares(f"{skeleton}|var_B", world, blind, ref, value),
        )
        for skeleton in SKELETONS
        for world, name in enumerate(NULLS)
        for blind in (0, 1)
        for ref in (0, 1)
        for value in (0, 1, 2)
    }
    held = FLAT["PM"]["rows"]["PM|GC|W6b|2d|text:mean"][FLAT["PM"]["columns"].index("plain")]
    assert found["GC", "W6b", 1, 0, 1] == pytest.approx(held, rel=1e-3)
    assert max(v for k, v in found.items() if k[3] == 0) < 3e-5
    assert 3e-4 < max(found.values()) < 4e-4
    assert {k[1] for k, v in found.items() if v > 3e-5} == {"W6a", "W6b"}
    assert "at most 4 in 10,000, and above 3 in 100,000 only on a bent magnitude scale" in FIRST

"""The figures ``docs/WAVEFORM_INDEX.md`` quotes are the committed ones. SYNTHETIC evidence."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest
from scipy import stats

ROOT = Path(__file__).resolve().parents[3]
PAGE = (ROOT / "docs" / "WAVEFORM_INDEX.md").read_text(encoding="utf-8").replace("\u2212", "-")
HELD: dict[str, Any] = json.loads(
    (ROOT / "docs" / "evidence" / "waveform_null.json").read_text(encoding="utf-8")
)
FLAT: dict[str, float | None] = HELD["flat"]
LIMITS: dict[str, list[float] | None] = HELD["limits"]
EXPERIMENT = ROOT / "experiments" / "_waveform-null"
AFTER: dict[str, Any] = json.loads((EXPERIMENT / "after-review.json").read_text(encoding="utf-8"))
LOOK: dict[str, Any] = json.loads((EXPERIMENT / "k7-diagnostic.json").read_text(encoding="utf-8"))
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


def said(sentence: str) -> None:
    """The page says this, in these words."""
    assert sentence in PAGE, sentence


def first(sentence: str) -> None:
    """The owner's page says this, in these words."""
    page = PAGE[PAGE.index("## 1. For the owner") : PAGE.index("## 2. Can the index")]
    assert sentence in page, sentence


def cells_at(scatter: int) -> list[str]:
    return [c for c in CELLS if c.endswith(f"-{scatter}")]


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
    assert "**No word of the plan is given.**" in PAGE
    # The first page describes and does not borrow the plan's fixed words.
    first = PAGE[PAGE.index("## 1. For the owner") : PAGE.index("## 2. Can the index")]
    assert "not found in what was tried" not in first
    assert "reached in what was tried" not in first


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
    fixed = " | ".join(show(value(f"{cell}|n3|plain|{k}")) for k in ("fixed57", "best57"))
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
            if (world, index) == ("PG", "n2"):  # made by the pool that failed K7
                closed = HELD["marks"]["K7"]["rows"]["PG-71|n2|p57"]["closed"]
                assert closed < 0.01 < value("PG-71|n2|plain|p57")
                shown[1] += " in the judged pool, a high draw; by the closed form not reached"
            assert f"| {world} | {index} | " + " | ".join(shown) + " |" in PAGE


def test_the_first_page_says_what_the_tables_say() -> None:
    """The owner's page in round numbers: each sentence is there, beside the figure it rounds."""
    plain = {s: HELD["table"]["counts"][s]["p57"]["largest"] for s in SCATTERS}
    none, last = cells_at(0), cells_at(71)
    assert 1.5e-6 < plain["0.0"] < 2.5e-6
    assert max(value(f"{c}|{i}|plain|p57") for c in none for i in COUNTS) == plain["0.0"]
    first("at most about 2 times in a million, in every world tried")
    blind = float(stats.hypergeom.sf(9, 68, 11, 14))  # 10 of 11 among the 14 highest of 68
    assert abs(blind / HELD["marks"]["K5"]["check"]["label_free"]["hypergeometric_tail"] - 1) < 1e-9
    assert show(blind) == f"3.5 {TIMES} 10^-8"
    assert show(float(stats.hypergeom.sf(9, 75, 11, 17))) == f"2.3 {TIMES} 10^-7"
    first("An index that knows nothing does it 4 times in a hundred million.")
    said(f"reaches the first 3.5 {TIMES} 10^-8 of the time and the second 2.3 {TIMES} 10^-7")

    two = [value(f"{c}|{i}|plain|p57") for c in last for i in COUNTS[1:]]
    assert 0.0195 <= min(two) < 0.025
    assert 0.035 < max(two) < 0.045
    other = [value(f"{c}|{i}|plain|p64") for c in last for i in COUNTS[1:]]
    assert 0.045 < min(other) < 0.055
    assert 0.085 < max(other) < 0.095
    narrow = [value(f"{c}|n2|plain|p57") for c in last]
    assert 0.0015 < min(narrow) < 0.0025
    assert 0.0145 < max(narrow) < 0.0155
    assert narrow.index(max(narrow)) == last.index("PG-71")  # the pool that failed K7
    assert 0.0095 < sorted(narrow)[-2] < 0.0105
    first(
        "two of our three counts reached the split 2 to 4 times in 100 (5 to 9 with the paper's "
        "other total, 7 of 64) and the narrowest count 0.2 to 1 time in 100 (1.5 in the one pool "
        "that § 6 shows to be a high draw)"
    )
    ends = [value(f"GA-71|{i}|plain|w57{end}") for i in COUNTS[1:] for end in ("lo", "hi")]
    assert 0.035 < min(ends) < 0.045
    assert 0.095 < max(ends) < 0.105
    assert max(value(f"{c}|{i}|plain|w57hi") for c in CELLS for i in COUNTS) == max(ends)
    more = [value(f"GA-71|{i}|plain|w64{end}") for i in COUNTS[1:] for end in ("lo", "hi")]
    assert 0.085 < min(more) < 0.095
    assert 0.3 < max(more) < 0.31
    first("came up between 4 and 10 times in 100 (between 9 and 31 against 64 others)")
    fixed = [
        value(f"{c}|{i}|plain|{k}") for c in last for i in COUNTS[1:] for k in ("fixed57", "best57")
    ]
    assert 0.003 <= min(fixed) < 0.0035
    assert 0.015 < max(fixed) < 0.0155
    first("With a threshold fixed beforehand the two counts reached it 0.3 to 1.5 times in 100.")
    for world in ("PG", "GB"):
        for index in COUNTS[1:]:
            crosses = HELD["crossings"][world][index]["crosses"]
            assert 0.42 < crosses["0.001"] < 0.48
            assert 0.6 < crosses["0.01"] < 0.63
    first("The chance passes 1 in 1,000 at a scatter near 0.45 and 1 in 100 near 0.6.")


def test_the_first_page_on_stand_ins_and_selection() -> None:
    none = cells_at(0)
    stand_ins = sorted((value(f"{c}|{i}|plain|p57"), c) for c in CELLS for i in (*Q_FORM, "Qs_cat"))
    assert 0.0015 < stand_ins[-1][0] < 0.002
    assert {c for p, c in stand_ins if p >= 1e-4} == {"GC-71", "CR78-71"}
    wider = max(value(f"{c}|{i}|plain|p64") for c in CELLS for i in Q_FORM)
    assert 0.0045 < wider < 0.0055
    first(
        "at most 2 times in 1,000 when both groups are picked alike (5 in 1,000 against 64 others)"
    )
    floors = AFTER["floors"]
    assert sorted(floors) == sorted(cells_at(71))
    low = [w[f"Qs, floor {f}"]["p57"] for w in floors.values() for f in (3.5, 3.0)]
    planned = [w["Qs, floor 5.5"]["p57"] for w in floors.values()]
    assert 0.0015 < min(low) < 0.0025
    assert 0.0115 < max(low) < 0.0125
    assert 1e-8 < min(planned) < 1.5e-8
    assert 0.0015 < max(planned) < 0.002
    first(
        "It reached the split 2 to 12 times in 1,000 in the five worlds, where as planned it had "
        "ranged from 1 in a hundred million to 2 in 1,000"
    )
    quiet = floors["GC-71"]
    assert abs(quiet["Qs, floor 3.0"]["p57"] / quiet["Qs, floor 5.5"]["p57"] - 1) < 0.1
    first("in the quietest world the noise made no difference")
    first("An unplanned check after the review, at the largest scatter only")
    first("**the stand-ins do not settle what clustering does to the authors' index.**")

    assert show(value("R-0|n3|GC|p57")) == "0.021"
    assert show(value("R-71|n3|GC|p57")) == "0.29"
    assert show(value("R-71|Qs|GC|p57")) == "0.03"
    first(
        "a count reached the split 2 times in 100 without any scatter and 29 in 100 with 0.71, "
        "and the main stand-in 3 in 100 with 0.71"
    )
    typical = {c[:-2]: AFTER["cases"][c]["median n3 of the others"] for c in none}
    assert (typical["GC"], typical["PG"], typical["GB"], typical["GA"]) == (2, 5, 8, 19)
    first("typical early counts 2.5 to 10 times lower")
    alone = [AFTER["cases"][c]["negM1, others of 6.5 or more"]["p57"] for c in none]
    assert 0.085 < min(alone) < 0.095
    assert 0.645 < max(alone) < 0.655
    assert show(value("GA-0|nrec|Mge|p57")) == "0.37"
    rest = [value(f"{c}|{i}|Mge|p57") for c in none for i in COUNTS]
    assert sorted(rest)[-3] < 0.001  # all but GA's n3 and nrec
    first(
        "the first earthquake's magnitude alone reached it 9 to 65 times in 100 without scatter, "
        "and a count up to 37 in 100 in the world where counts fall most steeply with magnitude"
    )
    busy = [value(f"R-{s}|{i}|GA|p57") for s in (0, 35, 71) for i in COUNTS[1:]]
    assert 0.002 < max(busy) < 0.0025
    first(
        "If the others came from a busier kind of region instead, the chance falls, "
        "to 2 in 1,000 or less."
    )


def test_the_first_page_on_eight_cases() -> None:
    power = HELD["power"]["counts"]
    shown = [round(100 * power[s]["power"]["8|two|0.909"]) for s in SCATTERS]
    assert shown == [98, 65, 44, 3]
    assert round(100 * power["0.71"]["power"]["20|two|0.909"]) == 47
    first(
        "98 in 100 with no scatter, 65 with a scatter of 0.35, 44 with 0.5 and 3 with 0.71; "
        "20 cases give 47 in 100 at 0.71"
    )
    middle = [AFTER["power"][f"counts, {s}"]["middle world"] for s in ("0.35", "0.5", "0.71")]
    found = [round(100 * m["8 cases"]) for m in middle] + [round(100 * middle[-1]["20 cases"])]
    assert found == [81, 58, 17, 73]
    first("With the count at its middle value the last four are 81, 58, 17 and 73.")
    few = AFTER["hits in 8"]
    limit = "upper 97.5 % limit of the hit share"
    assert few["4"][limit] < 10 / 11 < few["5"][limit]
    assert few["1"][limit] < 0.587 < few["2"][limit]
    first(
        "4 hits or fewer exclude a hit share of 10 in 11; one or none excludes even its lower limit"
    )


def test_the_checks_made_after_the_review_repeat() -> None:
    """Section 4.3's table of noise floors and section 5.1's second table. Unjudged, SYNTHETIC."""
    assert AFTER["label"].startswith("SYNTHETIC, unjudged")
    worlds = ("PG", "GA", "GB", "GC", "CR78")
    floors = {w: AFTER["floors"][f"{w}-71"] for w in worlds}
    share = "share of cases whose plateau is the floor"
    span = "powers of ten spanned by the values above zero"
    for floor in (5.5, 5.0, 4.5, 4.0, 3.5, 3.0):
        key = f"Qs, floor {floor}"
        shares = [100 * floors[w][key][share] for w in worlds]
        spans = [floors[w][key][span] for w in worlds]
        planned = " (as planned)" if floor == 5.5 else ""
        said(
            f"| Qs, noise {floor:g} units below the peak{planned} | "
            + " | ".join(show(floors[w][key]["p57"]) for w in worlds)
            + f" | {min(shares):.0f} to {max(shares):.0f} %"
            + f" | {min(spans):.1f} to {max(spans):.1f} |"
        )
    for count in ("n2", "n3"):
        cells = " | ".join(show(floors[w][count]["p57"]) for w in worlds)
        said(f"| the count {count}, same cases | {cells} | | |")
    said(
        "; ".join(
            f"{w} {floors[w]['foreshock_cases']:,} and {floors[w]['others']:,}" for w in worlds
        )
    )

    def moved(world: str) -> float:
        return float(floors[world]["Qs, floor 3.0"]["p57"] / floors[world]["Qs, floor 5.5"]["p57"])

    assert 10**5.5 < moved("PG") < 10**6
    assert 10**3.5 < moved("GA") < 10**4
    assert 250 < moved("GB") < 270
    assert 2.5 < moved("CR78") < 3.5
    assert 0.95 < moved("GC") < 1.1
    tops = [max(w[f"Qs, floor {f}"]["p57"] for w in floors.values()) for f in (5.5, 3.0)]
    assert 6 < tops[1] / tops[0] < 7
    said(
        "In PG and GA the chance moves by about six and about four powers of ten with this one "
        "choice; in GB about 260 times, in CR78 3 times, in GC not at all. The largest chance over "
        "the five worlds moves 6 times, from 0.002 to 0.012."
    )
    for w in floors.values():
        for f in (3.5, 3.0):
            assert w[f"Qs, floor {f}"][span] < 2
            assert w[f"Qs, floor {f}"]["p57"] < 1.05 * w["n2"]["p57"]
            assert w[f"Qs, floor {f}"]["p57"] < w["n3"]["p57"]
        assert 2.85 < w["Qs, floor 5.5"][span] <= 4.0
    said(
        "A count of visible peaks spans less than two here; "
        "the stand-in as planned spans three to four."
    )
    said("does about what the count `n2` does on the same cases, and less than `n3`")

    readings = ("upper limit, as planned", "largest simulated", "middle world")
    for scatter in ("0", "0.35", "0.5", "0.71"):
        row = AFTER["power"][f"counts, {scatter}"]
        held = HELD["power"]["counts"][str(float(scatter))]
        assert row["index"] == held["worst_index"]
        assert row[readings[0]]["hit share"] == held["h0"]
        assert abs(row[readings[0]]["8 cases"] - held["power"]["8|two|0.909"]) < 1e-12
        cells = []
        for how in readings:
            got = row[how]
            cells += [
                f"{got['hit share']:.2f}",
                f"{100 * got['8 cases']:.0f} %",
                f"{100 * got['20 cases']:.0f} %",
            ]
        sizes = [row[how]["size of the test with 8 cases"] for how in readings]
        assert max(sizes) < 0.025
        said(f"| {scatter} | " + " | ".join(cells) + f" | {min(sizes):.3f} to {max(sizes):.3f} |")
    said("At 0.35 they give 65 to 81 %, at 0.5 44 to 58 %, and at 0.71 3 to 17 %")
    said("its real size is 0.003 to 0.011 where 0.025 is allowed")


def test_the_failed_mark_is_told_as_two_tail_draws() -> None:
    """Section 6, from the unjudged look at fresh cases of world PG."""
    rows = HELD["marks"]["K7"]["rows"]
    low, high = LOOK["PG-0"], LOOK["PG-71"]
    assert (low["cases"], high["cases"]) == (120_000, 120_000)
    assert low["foreshock"] == 4355
    said("being drawn from one set of 4,355")
    judged = rows["PG-0|n2|p57"]["simulated"]
    assert judged < low["n2_p57_pools_of_900"][0]
    assert show(judged) == f"9 {TIMES} 10^-12"
    said(
        f"give {show(low['n2_p57_all'])} where the closed form has "
        f"{show(rows['PG-0|n2|p57']['closed'])}, "
        f"and the middle 95 % of forty pools of 900 foreshock cases drawn from them runs from "
        f"{show(low['n2_p57_pools_of_900'][0])} to {show(low['n2_p57_pools_of_900'][2])}, "
        f"above the judged {show(judged)}"
    )
    judged = rows["PG-71|n2|p57"]["simulated"]
    assert judged > high["n2_p57_pools_of_900"][2]
    assert (show(high["n2_p57_all"]), show(high["n3_p57_all"])) == ("0.0085", "0.026")
    assert [show(rows[f"PG-71|{i}|p57"]["closed"]) for i in ("n2", "n3")] == ["0.0079", "0.025"]
    assert [show(x) for x in high["n2_p57_pools_of_900"][::2]] == ["0.0054", "0.012"]
    assert show(judged) == "0.015"
    said(
        "120,000 fresh cases give 0.0085 for `n2` and 0.026 for `n3`, against closed forms of "
        "0.0079 and 0.025; the middle 95 % of forty such pools runs from 0.0054 to 0.012, "
        "below the judged 0.015"
    )
    too_high = [
        value(f"PG-71|{i}|plain|p57") / rows[f"PG-71|{i}|p57"]["closed"] for i in ("n2", "n3")
    ]
    assert [round(x, 1) for x in too_high] == [1.9, 1.4]
    said("too high by about 1.9 and 1.4 times")
    said("So: two unlucky draws in one run.")


def test_the_sentences_about_the_arms_hold() -> None:
    none, last = cells_at(0), cells_at(71)

    def ratios(top: str, bottom: str) -> list[float]:
        return [value(f"{c}|n3|{top}") / value(f"{c}|n3|{bottom}") for c in last]

    assert all(1.15 <= r <= 2.55 for r in ratios("K|p57", "plain|p57"))
    assert all(4.0 <= r <= 5.5 for r in ratios("plain|p57", "plain|fixed57"))
    assert all(1.85 <= r <= 2.95 for r in ratios("plain|p57", "plain|best57"))
    said(
        "it multiplies the chance by 4 to 5 against a threshold set beforehand at a false-alarm "
        "share of 4 in 57, and by 2 to 3 against the best single threshold"
    )
    lower = [
        value(f"{c}|n3|plain|p57") / value(f"{c}|n3|plain|best57")
        for c in CELLS
        if not c.endswith("-71")
    ]
    assert (round(min(lower), 1), round(max(lower), 1)) == (1.1, 3.6)
    said("and by 1.1 to 3.6 against the best fixed one")
    larger = [
        value(f"{c}|n3|Mge|p57") / value(f"{c}|n3|plain|p57") for c in ("GB-0", "GC-0", "CR78-0")
    ]
    assert 200 < min(larger) < max(larger) < 2100
    assert 0.8 < value("PG-0|n3|Mge|p57") / value("PG-0|n3|plain|p57") < 1.2
    said("where large others raise far smaller chances 200 to 2,000 times; only PG is flat")
    assert all(1.35 <= r <= 1.55 for r in ratios("plain|p57_10", "plain|p57"))
    for cell in CELLS:
        n3, nrec = value(f"{cell}|n3|plain|p57"), value(f"{cell}|nrec|plain|p57")
        assert max(n3 / nrec, nrec / n3) < 2.5
        assert value(f"{cell}|n2|plain|p57") < n3
    assert [round(value(f"{c}|n3|plain|auc"), 2) for c in none] == [0.61, 0.52, 0.55, 0.50, 0.53]
    hits = [round(100 * value(f"{c}|n3|plain|h64")) for c in none]
    alarms = [round(100 * value(f"{c}|n3|plain|fa64")) for c in none]
    assert (min(hits), max(hits), min(alarms), max(alarms)) == (9, 16, 7, 9)
    said(
        "hits of 9 to 16 % where an index that knows nothing would have "
        "the false-alarm share itself"
    )
    said("which ties bring to 7 to 9 % here")
    hits = [round(100 * value(f"{c}|n3|plain|h64")) for c in last]
    assert (min(hits), max(hits)) == (59, 65)

    blind = [round(value(f"{c}|Qs|plain|auc"), 2) for c in none]
    seeing = [round(value(f"{c}|Qs|plain|auc"), 2) for c in last]
    assert (min(blind), max(blind), min(seeing), max(seeing)) == (0.48, 0.54, 0.63, 0.69)
    said("close to blind without scatter (areas of 0.48 to 0.54)")
    said("its areas are 0.63 to 0.69")
    moved = [value(f"{c}|Qs_cat|plain|p57") / value(f"{c}|Qs|plain|p57") for c in CELLS]
    assert 70 < max(*moved, 1 / min(moved)) < 80
    assert max(value(f"{c}|Qs_cat|plain|p57") for c in CELLS) < 0.002
    said("moves the chance by up to about 75 times in single cells and never above 0.002")

    # What selection does to a stand-in: every arm, not the plain draw alone.
    assert show(value("R-71|Qs|GC|p64")) == "0.084"
    said("the main stand-in 3 in 100 at 0.71 (8 in 100 against 64 others)")
    assert show(value("R-71|n3|GA|p57")) == "0.002"
    assert max(value(f"R-{s}|n3|GA|p57") for s in (0, 35, 71)) == value("R-71|n3|GA|p57")
    said("If they come from GA a count reaches it at most 2 times in 1,000.")
    large = {c: AFTER["cases"][c]["Qs_abs, others of 6.5 or more"]["p57"] for c in CELLS}
    assert show(large["GA-0"]) == "0.045"
    assert 0.0165 < max(p for c, p in large.items() if c != "GA-0") < 0.0175
    below = [AFTER["cases"][c]["share of foreshock cases below 6.5"] for c in CELLS]
    assert (round(100 * min(below)), round(100 * max(below))) == (68, 91)
    said("68 to 91 % of foreshock cases are below 6.5")
    said("reaches it 4.5 times in 100 in GA without scatter and at most 1.7 in 100 elsewhere")
    said("reaches 0.045 when the others are all of magnitude 6.5 or more")

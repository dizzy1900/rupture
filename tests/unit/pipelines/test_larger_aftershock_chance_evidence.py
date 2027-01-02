"""The evidence of proposed ADR-0120 says what its units say, and its page quotes the evidence.

SYNTHETIC worlds only. Nothing here draws a world: the units are recounted, the plan's marks are
applied again by code that shares nothing with ``larger_aftershock_chance_judge.combine``, and
every figure of the page's tables is looked for in the page.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

from rupture.pipelines import larger_aftershock_chance as chance

ROOT = Path(__file__).resolve().parents[3]
Made = Mapping[str, Any]
SIZES = (250, 500, 1000)
TESTS = ("T1", "T2", "T3", "T4")
RIGHT = (
    ("A", "printed"),
    ("B25", "printed"),
    ("B50", "printed"),
    ("B100", "printed"),
    ("C", "corrected"),
    ("C50", "corrected"),
)
NUISANCE = ("D", "K", "K50", "Z50", "Z100")
REPETITIONS = dict.fromkeys(("A", "B25", "B50", "B100", "C", "C50"), 3000) | {
    "F2": 2000,
    "G2": 2000,
}
ROWS = (
    ("A", "printed", "A"),
    ("B25", "printed", "B25"),
    ("B50", "printed", "B50"),
    ("B100", "printed", "B100"),
    ("C", "corrected", "C, against the corrected chance"),
    ("C50", "corrected", "C50, against the corrected chance"),
    ("C", "printed", "C, against the printed chance"),
    ("C50", "printed", "C50, against the printed chance"),
    ("D", "printed", "D"),
    ("Z50", "printed", "Z50"),
    ("Z100", "printed", "Z100"),
    ("K", "printed", "K"),
    ("K50", "printed", "K50"),
    ("F141", "printed", "F141"),
    ("G141", "printed", "G141"),
    ("F2", "printed", "F2"),
    ("G2", "printed", "G2"),
    ("G2full", "printed", "G2full"),
    ("K2", "printed", "K2"),
    ("F3", "printed", "F3"),
    ("G3", "printed", "G3"),
    ("E", "printed", "E"),
)
OWNER = {
    "T1": "T1, the exact sum of coin tosses",
    "T2": "T2, one case a zone",
    "T3": "T3, zone-robust",
    "T4": "T4, the table's own worst case",
}


@pytest.fixture(scope="module")
def evidence() -> Made:
    text = (ROOT / "docs/evidence/larger_aftershock_chance.json").read_text(encoding="utf-8")
    made: Made = json.loads(text)
    return made


@pytest.fixture(scope="module")
def reference() -> Made:
    text = (ROOT / "docs/evidence/larger_aftershock_reference.json").read_text(encoding="utf-8")
    made: Made = json.loads(text)
    return made


@pytest.fixture(scope="module")
def page() -> str:
    return (ROOT / "docs/LARGER_AFTERSHOCK_CHANCE.md").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def first(page: str) -> str:
    """The owner's page alone."""
    return page[page.index("## 1. One page for the owner") : page.index("## 2. ")]


@pytest.fixture(scope="module")
def record() -> str:
    return (ROOT / "docs/adr/0120-larger-aftershock-chance.md").read_text(encoding="utf-8")


def _unit(evidence: Made, world: str, size: int) -> Made:
    found = [u for u in evidence["units"] if u["world"] == world and u["size"] == size]
    assert len(found) == 1
    unit: Made = found[0]
    return unit


def _said(evidence: Made, world: str, size: int, test: str, *which: str) -> int:
    """``which`` is the reference, then "too_low" or "too_high"."""
    reference, way = which
    return int(_unit(evidence, world, size)["says"][test][reference][way])


def percent(count: int, out_of: int) -> str:
    """One decimal, halves upwards, in whole numbers so that no rounding of floats decides."""
    tenths = (2000 * count + out_of) // (2 * out_of)
    return f"{tenths // 10}.{tenths % 10}"


def _cell(evidence: Made, world: str, test: str, reference: str, way: str) -> str:
    return ", ".join(
        percent(
            _said(evidence, world, size, test, reference, way),
            _unit(evidence, world, size)["repetitions"],
        )
        for size in SIZES
    )


def table_row(evidence: Made, world: str, reference: str, name: str, way: str) -> str:
    """A row of the full tables of the page: per cent at 250, 500 and 1,000 cases, test by test."""
    cells = " | ".join(_cell(evidence, world, test, reference, way) for test in TESTS)
    return f"| {name} | {cells} |"


def _worst(evidence: Made, test: str, size: int | None = None) -> tuple[int, int]:
    """The largest share of "too low" in a right world, as a count and its repetitions."""
    sizes = SIZES if size is None else (size,)
    return max(
        (
            (
                _said(evidence, world, at, test, ref, "too_low"),
                _unit(evidence, world, at)["repetitions"],
            )
            for world, ref in RIGHT
            for at in sizes
        ),
        key=lambda pair: pair[0] / pair[1],
    )


def owner_row(evidence: Made, test: str) -> str:
    """A row of the owner's table: worst right world, then a table low by 2 at 1,000 cases."""
    found = [
        percent(
            _said(evidence, world, 1000, test, "printed", "too_low"),
            _unit(evidence, world, 1000)["repetitions"],
        )
        for world in ("F2", "G2")
    ]
    return f"| {OWNER[test]} | {percent(*_worst(evidence, test))} % | {found[0]} % | {found[1]} % |"


def _holds(evidence: Made, test: str, size: int) -> bool:
    """Marks M1 and M2 of the plan, with three standard errors on M1 as the 3.4 % it names."""
    right = all(
        1000 * _said(evidence, world, size, test, ref, "too_low")
        <= 34 * _unit(evidence, world, size)["repetitions"]
        for world, ref in RIGHT
    )
    nuisance = all(
        10 * _said(evidence, world, size, test, "printed", "too_low")
        <= _unit(evidence, world, size)["repetitions"]
        for world in NUISANCE
    )
    return right and nuisance


def _finds(evidence: Made, test: str, size: int) -> bool:
    return all(
        10 * _said(evidence, world, size, test, "printed", "too_low")
        >= 8 * _unit(evidence, world, size)["repetitions"]
        for world in ("F2", "G2")
    )


def _passes_from(evidence: Made, test: str) -> int | None:
    for at, size in enumerate(SIZES):
        if (
            _holds(evidence, test, size)
            and _finds(evidence, test, size)
            and all(_holds(evidence, test, larger) for larger in SIZES[at + 1 :])
        ):
            return size
    return None


def test_what_ran(evidence: Made) -> None:
    assert evidence["label"] == "SYNTHETIC"
    assert evidence["seeds"] == "judged"
    assert len(evidence["units"]) == 60
    assert {(u["world"], u["size"]) for u in evidence["units"]} == {
        (world, size) for world in chance.WORLDS for size in SIZES
    }
    for unit in evidence["units"]:
        assert unit["repetitions"] == REPETITIONS.get(unit["world"], 1000)
        for test in TESTS:
            for said in unit["says"][test].values():
                assert 0 <= said["too_low"] + said["too_high"] <= unit["repetitions"]
    assert evidence["processor_seconds"] < 2 * 3600


def test_the_code_that_drew_the_units_is_the_code_here(evidence: Made, reference: Made) -> None:
    """An edit to either module after the judged run would show here."""
    assert evidence["units_code_sha256"] == chance.code()
    assert evidence["combined_by_code_sha256"] == chance.code()
    assert reference["code_sha256"] == chance.code()


def test_the_marks_applied_again(evidence: Made) -> None:
    passes = {test: _passes_from(evidence, test) for test in TESTS}
    assert passes == {"T1": None, "T2": None, "T3": 1000, "T4": None}
    assert passes == {test: evidence["tests"][test]["passes_from_size"] for test in TESTS}
    assert evidence["outcome"] == "PASS"
    assert evidence["a_pass_is_for"] == "ties up to one half"
    for test in TESTS:
        for size in SIZES:
            stored = evidence["tests"][test]["by_size"][str(size)]
            assert stored["holds"] == _holds(evidence, test, size)
            assert stored["finds_2"] == _finds(evidence, test, size)
    # What the page says of each test in words.
    assert not any(_holds(evidence, "T1", size) for size in SIZES)
    assert all(_holds(evidence, test, size) for test in ("T2", "T3", "T4") for size in SIZES)
    assert not any(_finds(evidence, test, size) for test in ("T2", "T4") for size in SIZES)
    assert [_finds(evidence, "T3", size) for size in SIZES] == [False, False, True]


@pytest.mark.parametrize("way", ["too_low", "too_high"])
@pytest.mark.parametrize("row", ROWS, ids=[f"{r[0]}-{r[1]}" for r in ROWS])
def test_every_row_of_the_full_tables_is_in_the_page(
    evidence: Made, page: str, row: tuple[str, str, str], way: str
) -> None:
    start = "### Too low" if way == "too_low" else "### Too high"
    section = page[page.index(start) :]
    section = section[: section.index("\n### ", 5)]
    assert table_row(evidence, *row, way) in section


@pytest.mark.parametrize("test", TESTS)
def test_the_owners_table(evidence: Made, first: str, test: str) -> None:
    assert owner_row(evidence, test) in first


def test_the_owners_sentences(evidence: Made, first: str, record: str) -> None:
    def share(world: str, size: int, test: str = "T3", ref: str = "printed") -> str:
        unit = _unit(evidence, world, size)
        return percent(_said(evidence, world, size, test, ref, "too_low"), unit["repetitions"])

    near = _unit(evidence, "G2", 500)
    p = _said(evidence, "G2", 500, "T3", "printed", "too_low") / near["repetitions"]
    error = percent(round(math.sqrt(near["repetitions"] * p * (1 - p))), near["repetitions"])
    for text in (first, record):
        assert f"{share('G2', 500)} %" in text  # the near miss at 500
        assert f"{share('G2full', 1000)} %" in text  # a full tie
        assert f"{share('C', 1000)} %" in text  # the table as its own rule would fit it
    assert f"{share('F2', 500)} %" in first
    assert f"{share('F2', 250)} %" in first  # independent sequences need far fewer
    assert f"{share('E', 1000)} %" in first
    assert f"{share('F141', 1000)} %" in first
    assert f"{share('G141', 1000)} %" in first
    assert f"up to {share('K', 1000)} %" in first  # right, and not among the plan's "right" worlds
    assert f"{share('G2full', 1000, 'T4')} %" in first  # the best of the tests that hold
    assert f"±{error}" in first
    held = [t for t in TESTS if all(_holds(evidence, t, size) for size in SIZES)]
    assert max(
        _said(evidence, "G2full", size, t, "printed", "too_low") for t in held for size in SIZES
    ) == (_said(evidence, "G2full", 1000, "T4", "printed", "too_low"))
    assert share("G2", 500) == "79.6"
    assert 800 - 1000 * p < 3 * 1000 * math.sqrt(p * (1 - p) / near["repetitions"])


def test_the_rule_adds_a_little_in_world_k(evidence: Made, page: str) -> None:
    unit = _unit(evidence, "K", 1000)
    over = unit["mean_successes"] / unit["mean_expected_successes"]["printed"]
    assert f"{over:.2f}" in page
    assert 1.02 < over < 1.06


def test_the_reference_figures_are_the_pages(reference: Made, page: str, first: str) -> None:
    rows = {(r["region"], r["magnitude"]): r for r in reference["three_readings"]}
    subduction = rows[("SZ-GENERIC", 6.0)]
    for key in ("at_mean_a", "at_most_likely_a", "as_the_software_averages"):
        assert f"{100 * subduction[key]:.2f} %" in first
    assert f"{subduction['over_mean_a']:.1f} times" in first
    for row in rows.values():
        assert f"{100 * row['as_the_software_averages']:.2f} %" in page
    mix = reference["mix_mean_chance"]
    assert f"{100 * mix['ten_days_from_the_origin']:.2f} %" in first
    assert f"{100 * mix['a_week_from_thirty_minutes']:.2f} %" in first
    assert f"{100 * mix['a_week_from_the_origin']:.2f} %" in page
    window = reference["felzer_2004_window"]
    assert f"{window['published_share']:.4f}" in first
    assert f"{window['two_days_strictly_larger_from_M6.0']:.3f}" in first
    assert f"{window['two_days_strictly_larger_from_M5.6']:.3f}" in first
    larger = {row["cut"]: row for row in reference["selection"]["larger"]}
    assert f"{larger[-0.5]['over_the_mix']:.2f}" in first
    for cut in (-0.5, -0.8, -1.0):
        assert f"{larger[cut]['over_the_mix']:.2f}" in page
    assert f"{larger[-0.5]['subduction_M6']:.2f}" in page
    known = reference["known_answers"]
    for key in ("most_likely_a", "distribution_of_a", "mean_a_against_their_distribution"):
        assert f"{known['largest_difference'][key]:.3f}" in page
    where = reference["region_of_a_place"]
    assert where["returned_as_expected"] == where["points"] == 37
    assert where["wrong"] == []
    kept = ROOT / "data/reference/oaf_tectonic_regime/provenance.json"
    assert where["sha256"] in kept.read_text(encoding="utf-8")


def test_one_decision_and_the_advice_fixed_beforehand(first: str, record: str) -> None:
    plan = (ROOT / "experiments/_larger-aftershock-chance/plan.md").read_text(encoding="utf-8")
    assert "the advice to the owner is fixed now: do not run the count" in plan
    assert first.count("**The one decision") == 1
    assert "**Our advice: no.**" in first
    assert "- **Status:** proposed" in record
    assert "accepted" not in record.split("## Context", maxsplit=1)[0].lower()


RECOUNT = ROOT / "experiments/_larger-aftershock-chance/recount"
ATTACKS = ROOT / "experiments/_larger-aftershock-chance/result-attacks"


def _read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def test_the_second_program_agrees_as_the_plan_asked(page: str) -> None:
    """Plan section 8, step 2: three marks, recomputed from the two programs' committed outputs."""
    first, second = _read(RECOUNT / "first_fixed.json"), _read(RECOUNT / "second_fixed.json")
    assert len(first["reference"]) == len(second["reference"]) == 30
    rows = zip(first["reference"], second["reference"], strict=True)
    widest = max(abs(a[key] - b[key]) for a, b in rows for key in ("p", "p_corrected"))
    assert widest < 1e-9
    lists = zip(first["t1"], second["t1"], strict=True)
    tails = max(abs(a[key] - b[key]) for a, b in lists for key in ("upper", "lower"))
    assert len(first["t1"]) == 5
    assert tails < 1e-9
    now = chance.fixed()  # the first program still gives what is kept here, to rounding
    assert len(now["reference"]) == 30
    for kept, fresh in zip(first["reference"], now["reference"], strict=True):
        assert {k: v for k, v in kept.items() if not isinstance(v, float)} == {
            k: v for k, v in fresh.items() if not isinstance(v, float)
        }
        for key in ("magnitude", "p", "p_corrected"):
            assert abs(kept[key] - fresh[key]) < 1e-12
    for kept, fresh in zip(first["t1"], now["t1"], strict=True):
        assert (kept["i"], kept["n"], kept["s"]) == (fresh["i"], fresh["n"], fresh["s"])
        for key in ("upper", "lower"):
            assert abs(kept[key] - fresh[key]) < 1e-12

    ours, theirs = _read(RECOUNT / "first_rates_400.json"), _read(RECOUNT / "second_rates.json")
    apart = {}
    for world in ("A", "B50", "F2", "G2"):
        a, b = ours["units"][world], theirs["worlds"][world]
        assert a["size"] == theirs["cases"] == 500
        assert a["repetitions"] == b["repetitions"] == 400
        assert a["code_sha256"] == chance.code()
        for test in TESTS:
            x = a["says"][test]["printed"]["too_low"] / 400
            y = b["too_low"][test] / 400
            least = 1 / 400 * (1 - 1 / 400)
            error = math.sqrt(max(x * (1 - x), least) / 400 + max(y * (1 - y), least) / 400)
            apart[world, test] = abs(x - y) / error
    assert max(apart.values()) < 3.0
    assert max(apart, key=lambda k: apart[k]) == ("G2", "T3")
    assert f"within {max(apart.values()):.1f} combined standard errors" in page
    g2 = (
        ours["units"]["G2"]["says"]["T3"]["printed"]["too_low"],
        theirs["worlds"]["G2"]["too_low"]["T3"],
    )
    assert f"{percent(g2[0], 400)} % against {percent(g2[1], 400)} %" in page


def test_the_worlds_that_break_the_passing_test_are_on_record(first: str, page: str) -> None:
    """The attack on the result, and the author's own check of it. SYNTHETIC; read, not rerun."""
    theirs = {}
    for line in (ATTACKS / "attacker_worlds.out.txt").read_text(encoding="utf-8").splitlines():
        name, rest = line.split(maxsplit=1)
        theirs[name] = float(rest.split("T3 low ")[1].split("±")[0])
    broken = [
        "fives_tie0.5",
        "zone0.4+world0.1",
        "same_region_shares_tie0.5",
        "fives_tie0.5_n1000",
        "zone0.4+world0.1_n1000",
        "region_shares_tie0.5_n1000",
    ]
    for name in broken:
        assert f"{theirs[name]:.1f} %" in page
    assert min(theirs[name] for name in broken) >= 8.0
    assert max(theirs[name] for name in broken) <= 16.0
    assert "8 to 16 %" in first
    assert f"{theirs['POWER2_10zones_tie0.5_n1000']:.1f} %" in page
    assert f"{theirs['POWER2_fives_tie0.5_n1000']:.1f} %" in page
    sound = [n for n in theirs if n not in broken and not n.startswith("POWER2")]
    unbroken = [n for n in sound if "fives" not in n and "world" not in n and "map4x" not in n]
    assert max(theirs[n] for n in unbroken) <= 2.7  # with independent zones, or pairs, no break

    ours = {}
    for line in (ATTACKS / "own_check.out.txt").read_text(encoding="utf-8").splitlines():
        ours[line.split(":")[0]] = float(line.split("too low ")[1].split("(")[1].split(" %")[0])
    assert ours["independent zones, tie 0.5"] == 1.5
    others = sorted(v for k, v in ours.items() if not k.startswith("independent"))
    assert others == [10.0, 10.4, 13.0]
    for value in ours.values():
        assert f"{value:.1f} %" in page
    assert "10 to 13 %" in first

    runs = _read(ATTACKS / "count_synthetic_runs.json")
    assert runs["label"] == "SYNTHETIC"
    for run in runs["runs"]:
        assert f"| `{run['printed']}` | {run['processor_seconds']} s |" in page


def test_nothing_real_and_nothing_approved(evidence: Made, reference: Made) -> None:
    assert not (ROOT / "experiments/_larger-aftershock-chance/approval.json").exists()
    rule = (ROOT / "experiments/_drafts/larger-aftershock-count-rule.md").read_text(
        encoding="utf-8"
    )
    assert "\nStatus: DRAFT\n" in rule
    assert rule.count("Status:") == 1
    for name in ("larger_aftershock_chance.json", "larger_aftershock_reference.json"):
        raw = (ROOT / "docs/evidence" / name).read_bytes()
        assert len(raw) < 2_000_000
        assert b"/Users/" not in raw
        assert b"/home/" not in raw
    assert "no earthquake is read" in reference["label"]

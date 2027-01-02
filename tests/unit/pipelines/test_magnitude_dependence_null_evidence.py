"""The figures ``docs/MAGNITUDE_DEPENDENCE_NULL.md`` quotes are the committed ones. SYNTHETIC.

Every table row of the page is built here from ``docs/evidence/magnitude_dependence_null.json``
and must stand in the page as built. Run this file as a program to print the rows.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
PAGE_PATH = ROOT / "docs" / "MAGNITUDE_DEPENDENCE_NULL.md"
EVIDENCE = ROOT / "docs" / "evidence" / "magnitude_dependence_null.json"
CATALOGUES = ROOT / "docs" / "evidence" / "magnitude_dependence_null_catalogues.json.gz"
PLAN = ROOT / "experiments" / "_magnitude-dependence-null"
HELD: dict[str, Any] = json.loads(EVIDENCE.read_text(encoding="utf-8"))

NULLS = ("A1", "A2", "A3", "A4", "A6", "A7", "R1", "R2a", "R2b", "R5")
PLAIN = ("A1", "A2", "A3", "A4", "A6", "A7")
RICH = ("R1", "R2a", "R2b", "R5")
PLANTED = ("PA39", "PA74", "PR39", "PR39a", "PR39b", "PR74b")
CUTS = ("C0", "C1", "C2", "C3a", "C3b")
FIGURES = (*CUTS, "forward")
SIZE = "a gain of that size"
RESULT = "the published result"


def page() -> str:
    return PAGE_PATH.read_text(encoding="utf-8").replace("\u2212", "-")


def first_page() -> str:
    return page().split("\n## 2.")[0]


def count(held: dict[str, Any]) -> str:
    return f"{held['count']} of {held['of']}"


def total(world: str, cut: str = "C0", gain: str = "SM") -> dict[str, float]:
    found: dict[str, float] = HELD["gains"][world][cut][gain]["total"]
    return found


def figure(world: str, which: str, level: str = SIZE) -> dict[str, Any]:
    found: dict[str, Any] = HELD["figures"][world][which]["total"][level]
    return found


def figure_cell(world: str, which: str) -> str:
    held = figure(world, which)
    if "idle" in str(held.get("word", "")):
        return f"cap idle ({held['count']})"
    return count(held)


def rows_null_gains() -> list[str]:
    """Section 5.1: the gain over the smooth law where magnitudes are independent."""
    rows = []
    for world in NULLS:
        held = total(world)
        each = HELD["gains"][world]["C0"]["SM"]["per event"]
        contrast = HELD["contrast"][world]["C0"]["contrast"]
        rows.append(
            f"| {world} | {held['mean']:+.2f} ± {held['se']:.2f} | {held['sd']:.2f} | "
            f"{held['p95']:.2f} | {held['max']:.2f} | {1000 * each['mean']:+.3f} | "
            f"{1000 * each['sd']:.3f} | {contrast['mean']:+.3f} | {contrast['max']:.3f} |"
        )
    return rows


def rows_figures(worlds: tuple[str, ...]) -> list[str]:
    """Sections 5.2 and 6: catalogues at or above each published figure."""
    return [
        f"| {world} | " + " | ".join(figure_cell(world, which) for which in FIGURES) + " |"
        for world in worlds
    ]


def rows_exposure() -> list[str]:
    """Section 3: how much each cut removes, by the median catalogue, in per cent."""
    rows = []
    for world in (*NULLS, *PLANTED):
        held = HELD["exposure"][world]
        targets = HELD["planted"][world]["C0"]["targets"] if world in PLANTED else None
        if targets is None:
            targets = HELD["arms"][world]["F"]["targets"]
        shares = " | ".join(f"{100 * held[cut]['removed']['p50']:.2f}" for cut in CUTS[1:])
        rows.append(f"| {world} | {targets:,.0f} | {shares} |")
    return rows


def rows_claimed() -> list[str]:
    """Section 5.3: how often a dependence would be claimed, and the printed error."""
    rows = []
    for world in (*NULLS, *PLANTED):
        held = HELD["claimed"][world]["C0"]
        error = HELD["printed_error"][world]["C0"]["whole span"]["SM"]
        rows.append(
            f"| {world} | {count(held['above 8.12 nats'])} | "
            f"{count(held['normal test, whole span'])} | "
            f"{count(held['normal test, forward window'])} | {count(held['sign count'])} | "
            f"{error['mean printed error']:.2f} | {error['deviation over catalogues']:.2f} | "
            f"{error['ratio']:.2f} |"
        )
    return rows


def rows_fault_adds() -> list[str]:
    """Section 5.4: what each fault adds to the complete world of its family."""
    rows = []
    for world in NULLS:
        held = HELD["fault_adds"].get(world)
        if not isinstance(held, dict):
            continue
        corner = held["C0"]["SM"]["total"]
        smooth = held["C0"]["S0"]["total"]
        before = HELD["contrast"][world]["C0"]["contrast"]["mean"]
        after = HELD["contrast"][world]["C1"]["contrast"]["mean"]
        rows.append(
            f"| {world} | {held['less']} | {corner['difference']:+.2f} ± {corner['se']:.2f} | "
            f"{smooth['difference']:+.2f} ± {smooth['se']:.2f} | {before:+.3f} | {after:+.3f} |"
        )
    return rows


def rows_arms() -> list[str]:
    """Section 5.5: the gain with the true parents and with fitted ones."""
    rows = []
    for world in ("A1", "A6", "R1", "R2a", "R5", "PA39", "PA74", "PR39"):
        held = HELD["arms"][world]
        true = held["T"]["SM"]["total"]
        fitted = held["F"]["SM"]["total"]
        less = held["T less F"]
        rows.append(
            f"| {world} | {true['mean']:+.2f} | {fitted['mean']:+.2f} | "
            f"{less['difference']:+.2f} ± {less['se']:.2f} |"
        )
    return rows


def rows_planted() -> list[str]:
    """Section 6: the planted worlds, and what the authors' cuts keep."""
    rows = []
    for world in PLANTED:
        held = HELD["planted"][world]
        gain = total(world)
        kept = held["C1"]["of those found under C0, kept"]
        contrast = HELD["contrast"][world]["C0"]["contrast"]["mean"]
        rows.append(
            f"| {world} | {held['matched null']} | {gain['mean']:.2f} | {gain['sd']:.2f} | "
            f"{contrast:.3f} | {count(held['C0']['found'])} | {count(held['C1']['found'])} | "
            f"{count(held['C2']['found'])} | {count(kept)} |"
        )
    return rows


def rows_by_cut() -> list[str]:
    """Section 6: the mean gain and the mean fitted contrast under each cut."""
    rows = []
    for world in ("R1", "R2a", "R2b", "R5", *PLANTED):
        gains = " | ".join(f"{total(world, cut)['mean']:+.2f}" for cut in CUTS)
        before = HELD["contrast"][world]["C0"]["contrast"]["mean"]
        after = HELD["contrast"][world]["C1"]["contrast"]["mean"]
        rows.append(f"| {world} | {gains} | {before:+.3f} | {after:+.3f} |")
    return rows


def rows_power() -> list[str]:
    """Section 7: events for 80 % power, by extrapolation from each pair of worlds."""
    rows = []
    for world in PLANTED:
        held = HELD["power"]["extrapolation"][world]
        share = HELD["power"]["simulated"][world]
        stays = held["null mean stays"]
        grows = held["null mean grows in proportion"]
        second = f"{grows['events']:,}" if isinstance(grows, dict) else "not given"
        rows.append(
            f"| {world} | {share['matched null']} | {count(share)} | "
            f"{100 * share['low']:.0f} to {100 * share['high']:.0f} | {stays['events']:,} | "
            f"{stays['times the simulated size']:.2f} | {second} |"
        )
    return rows


def rows_scatter() -> list[str]:
    """Section 7: the arithmetic on the printed errors."""
    rows = []
    for name, held in HELD["power"]["printed scatter"].items():
        less = ", ".join(
            f"{world} {found['events']:,.0f}" for world, found in held["less a null's mean"].items()
        )
        rows.append(f"| {name} | {held['events']:,.0f} | {less or 'as it stands'} |")
    return rows


def rows_marks() -> list[str]:
    """Section 4: the nine marks."""
    return [
        f"| {name} | {'passed' if HELD['marks'][name]['passed'] else '**failed**'} |"
        for name in sorted(HELD["marks"])
    ]


TABLES = {
    "null gains": rows_null_gains,
    "figures, null worlds": lambda: rows_figures(NULLS),
    "figures, planted worlds": lambda: rows_figures(PLANTED),
    "exposure": rows_exposure,
    "claimed": rows_claimed,
    "fault adds": rows_fault_adds,
    "arms": rows_arms,
    "planted": rows_planted,
    "by cut": rows_by_cut,
    "power": rows_power,
    "scatter": rows_scatter,
    "marks": rows_marks,
}


@pytest.mark.parametrize("name", sorted(TABLES))
def test_every_table_row_of_the_page_is_the_evidence(name: str) -> None:
    text = page()
    for row in TABLES[name]():
        assert row in text, (name, row)


def test_the_page_says_synthetic_and_no_verdict_on_its_first_page() -> None:
    first = first_page()
    assert HELD["synthetic"] is True
    assert "SYNTHETIC" in first
    assert HELD["verdict"]["verdict"] == "no: a mark failed"
    assert HELD["verdict"]["failed"] == ["K3"]
    assert "no verdict" in first.lower()
    assert "K3" in first


def test_the_first_page_counts_are_the_evidence() -> None:
    first = first_page()
    plain = [figure(world, "C0") for world in PLAIN]
    rich = [figure(world, "C0") for world in RICH]
    assert sum(held["count"] for held in plain) == 0
    assert f"{sum(held['of'] for held in plain):,}" in first
    reached = sum(held["count"] for held in rich)
    tried = sum(held["of"] for held in rich)
    assert f"{reached} of {tried:,}" in first
    both = [figure(world, which, RESULT) for world in NULLS for which in FIGURES]
    assert sum(held["count"] for held in both) == 0
    assert count(figure("PA39", "C0")) in first
    assert count(figure("PA39", "C0", RESULT)).split(" of ")[0] == "1"
    assert f"{total('PA39')['mean']:.1f}" in first
    assert f"{total('PA39')['sd']:.1f}" in first
    for world in ("PA39", "PR39", "PR39a", "PR39b"):
        assert count(HELD["power"]["simulated"][world]) in first, world
    for world in ("PA39", "PR39", "PR39b", "PR39a"):
        events = HELD["power"]["extrapolation"][world]["null mean stays"]["events"]
        assert f"{round(events, -2):,}" in first, world


def test_the_first_page_gives_the_largest_null_shares_after_the_cuts() -> None:
    first = first_page()
    most = max(
        (
            figure(world, which)
            for world in RICH
            for which in ("C3a", "C3b", "forward")
            if "idle" not in str(figure(world, which).get("word", ""))
        ),
        key=lambda held: held["count"] / held["of"],
    )
    assert count(most) in first
    assert count(HELD["claimed"]["A1"]["C0"]["normal test, whole span"]) in first
    assert count(HELD["claimed"]["A4"]["C0"]["normal test, whole span"]) in first
    assert count(HELD["claimed"]["R1"]["C0"]["normal test, whole span"]) in first


def test_the_check_against_the_authors_nulls_is_reported_as_it_fell() -> None:
    held = HELD["authors_nulls"]
    assert held["fails"] is True
    assert count(held["PA39"]["above"]) in first_page()
    assert count(held["A2"]["above"]) in page()
    assert count(held["A6"]["above"]) in page()


def test_the_failed_mark_is_given_with_its_numbers() -> None:
    text = page()
    numbers = HELD["marks"]["K3"]["numbers"]
    for key in ("A1 T: slope", "A1 F: slope", "A3 F: slope", "R1 F: slope"):
        held = numbers[key]
        assert f"{held['mean']:+.4f} ± {held['se']:.4f}" in text, key
    after = json.loads((PLAN / "after_k3.json").read_text(encoding="utf-8"))["summary"]
    for which in ("local", "one", "local less one"):
        for what in ("contrast", "slope"):
            held = after[which][what]
            assert f"{held['mean']:+.4f} ± {held['se']:.4f}" in text, (which, what)


def test_the_run_is_described_as_it_ran() -> None:
    text = page()
    run = HELD["run"]
    assert run["catalogues complete for every world"] == 256
    assert f"{run['processor_hours']:.2f} processor hours" in text
    failed = {world: n for world, n in run["failed, by world"].items() if n}
    assert failed == {"R5": 5, "PR39": 1}
    assert "5 of 256" in text


def test_the_recount_covers_what_the_page_says_it_covers() -> None:
    held = HELD["marks"]["K5"]
    assert held["passed"] is True
    report = PLAN / "recount.json"
    assert hashlib.sha256(report.read_bytes()).hexdigest() == held["report_sha256"]
    assert "words" in held["not recounted"]
    assert "gains" in held["recounted"]
    assert "figures" in held["recounted"]
    assert "covers the tables, not the sentences" in page()
    assert CATALOGUES.exists()


def test_the_prose_figures_are_the_evidence() -> None:
    text = page()
    sits = HELD["where_the_gain_sits"]["R1"]
    gain = sits["near"]["share of the mean gain"] + sits["hour"]["share of the mean gain"]
    targets = sits["near"]["share of targets"] + sits["hour"]["share of targets"]
    assert f"{100 * gain:.0f} % sits in the {100 * targets:.0f} % of scored earthquakes" in text
    for world, said in (("PA39", "12 %"), ("PR39", "24 %")):
        arms = HELD["arms"][world]
        cost = arms["T less F"]["difference"] / arms["T"]["SM"]["total"]["mean"]
        assert f"{100 * cost:.0f} %" == said, world
        assert said in text
    ratios = [HELD["printed_error"][w]["C0"]["whole span"]["SM"]["ratio"] for w in NULLS]
    assert f"factor of {min(ratios):.1f} to {max(ratios):.1f} in the null worlds" in text
    largest = max(HELD["contrast"][w]["C0"]["contrast"]["max"] for w in NULLS)
    assert f"The largest contrast in any null catalogue was {largest:.3f}" in first_page()
    assert largest < HELD["contrast"]["PA39"]["C0"]["published contrast"]
    means = [total(w)["mean"] for w in NULLS]
    assert sum(abs(m) < 1.5 for m in means) == 9
    pos = HELD["variants"]["pos"]
    assert all(pos[w]["C0"]["figure"]["total"][SIZE]["count"] == 0 for w in PLAIN)
    assert pos["R1"]["C0"]["figure"]["total"][SIZE]["count"] == 4
    assert pos["R2a"]["C0"]["figure"]["total"][SIZE]["count"] == 5
    between = [
        (w, which)
        for w in NULLS
        for which in FIGURES
        if figure(w, which).get("word") == "in between"
    ]
    assert len(between) == 7
    assert "Seven cells" in text
    assert all(w in RICH and which != "C0" for w, which in between)


def test_the_page_under_claims() -> None:
    text = page().lower()
    for phrase in ("cannot be", "proves", "is an artefact", "is refuted", "is confirmed"):
        assert phrase not in text, phrase
    assert "not found in" in text


if __name__ == "__main__":
    for title, build in TABLES.items():
        sys.stdout.write(f"\n{title}\n" + "\n".join(build()) + "\n")

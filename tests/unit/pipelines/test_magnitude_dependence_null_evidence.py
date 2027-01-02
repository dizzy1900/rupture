"""The figures ``docs/MAGNITUDE_DEPENDENCE_NULL.md`` quotes are the committed ones. SYNTHETIC.

Every table row of the page is built here from ``docs/evidence/magnitude_dependence_null.json``
and must stand in the page as built. Run this file as a program to print the rows.
"""

from __future__ import annotations

import gzip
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
REVIEW: dict[str, Any] = json.loads((PLAN / "after_review.json").read_text(encoding="utf-8"))
LOOK: dict[str, Any] = json.loads((PLAN / "after_k3.json").read_text(encoding="utf-8"))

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
        here = total(world, "C0", "S0")
        before = HELD["contrast"][world]["C0"]["contrast"]["mean"]
        after = HELD["contrast"][world]["C1"]["contrast"]["mean"]
        rows.append(
            f"| {world} | {held['less']} | {corner['difference']:+.2f} ± {corner['se']:.2f} | "
            f"{smooth['difference']:+.2f} ± {smooth['se']:.2f} | "
            f"{here['mean']:+.2f} ± {here['se']:.2f} | {before:+.3f} | {after:+.3f} |"
        )
    return rows


def rows_result() -> list[str]:
    """Section 6: planted catalogues with the gain and the contrast of each published figure."""
    rows = []
    for world in PLANTED:
        cells = []
        for which in FIGURES:
            held = figure(world, which, RESULT)
            idle = "idle" in str(held.get("word", ""))
            cells.append(f"cap idle ({held['count']})" if idle else count(held))
        rows.append(f"| {world} | " + " | ".join(cells) + " |")
    return rows


def per_cent(pair: list[float]) -> str:
    return f"{100 * pair[0]:.0f} to {100 * pair[1]:.0f}"


def hundreds(pair: list[float]) -> str:
    return f"{round(pair[0], -2):,.0f} to {round(pair[1], -2):,.0f}"


def rows_firm() -> list[str]:
    """Section 6: how far the found shares move when the catalogues are resampled."""
    held = REVIEW["found above the matched null"]
    key = "share, 5th to 95th percentile of the resampling"
    rows = []
    for world in ("PA39", "PR39", "PR39a", "PR39b"):
        first, second = held["C0"][world], held["C1"][world]
        assert first["found"] == HELD["planted"][world]["C0"]["found"]["count"]
        assert second["found"] == HELD["planted"][world]["C1"]["found"]["count"]
        rows.append(
            f"| {world} | {first['matched null']} | {first['found']} of {first['of']} | "
            f"{per_cent(first[key])} | {second['found']} of {second['of']} | "
            f"{per_cent(second[key])} |"
        )
    return rows


def rows_published() -> list[str]:
    """Section 2: the published figures the evidence file holds."""
    rows = []
    for name in ("primary", "dynamic threshold", "rate cap 100 a day", "forward"):
        held = HELD["published"]["figures"][name]
        targets = f"{held['targets']:,}" if held["targets"] else "not printed"
        rows.append(f"| {targets} | {held['gain']:.2f} ± {held['se']:.2f} |")
    return rows


def rows_k3() -> list[str]:
    """Section 4: the five places where mark K3 failed."""
    names = {
        "A1 T: slope": "A1, true parents",
        "A1 O: slope": "A1, true constants",
        "A1 F: slope": "A1, fitted",
        "A3 F: slope": "A3, fitted",
        "R1 F: slope": "R1, fitted",
    }
    numbers = HELD["marks"]["K3"]["numbers"]
    assert sorted(HELD["marks"]["K3"]["failed"]) == sorted(names)
    return [
        f"| {said} | {numbers[key]['mean']:+.4f} ± {numbers[key]['se']:.4f} |"
        for key, said in names.items()
    ]


def rows_look() -> list[str]:
    """Section 4: the look after the run, on development catalogues."""
    names = {
        "local": "Local b-values, as the procedure has them",
        "one": "One b-value for every cell",
        "local less one": "Difference, catalogue by catalogue",
    }
    rows = []
    for key, said in names.items():
        held = LOOK["summary"][key]
        rows.append(
            f"| {said} | {held['contrast']['mean']:+.4f} ± {held['contrast']['se']:.4f} | "
            f"{held['slope']['mean']:+.4f} ± {held['slope']['se']:.4f} |"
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
        again = REVIEW["events for 80 % power, no cut"].get(world)
        if again is None:
            moved = "not resampled"
        else:
            assert again["events"] == stays["events"]
            moved = hundreds(again["5th to 95th percentile of the resampling"])
        rows.append(
            f"| {world} | {share['matched null']} | {count(share)} | {stays['events']:,} | "
            f"{moved} | {stays['times the simulated size']:.2f} | {second} |"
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
    "planted, with the contrast": rows_result,
    "how firm the found shares are": rows_firm,
    "published": rows_published,
    "K3": rows_k3,
    "the look afterwards": rows_look,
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


def counts(worlds: tuple[str, ...], which: str, level: str = SIZE) -> list[int]:
    return [int(figure(world, which, level)["count"]) for world in worlds]


def listed(numbers: list[int]) -> str:
    return ", ".join(str(n) for n in numbers[:-1]) + f" and {numbers[-1]}"


def test_the_first_page_opens_as_the_plan_requires() -> None:
    held = HELD["authors_nulls"]
    assert held["fails"] is True
    opening = first_page().split("**In short.**")[1].split("\n")[0]
    assert "Our version of the procedure or of the worlds is not the authors'" in opening
    assert count(held["PA39"]["above"]) in opening
    assert "64 of 64" in opening
    text = page()
    assert (
        f"Of A2, our nearest to their first null, {count(held['A2']['above'])} catalogues" in text
    )
    assert f"of A6, our nearest to their second, {count(held['A6']['above'])} exceeded" in text
    for world in ("A2", "A6"):
        assert f"{held[world]['median contrast']:.3f} in {world}" in text
        assert f"{held[world]['largest gain']:.2f}" in text


def test_the_first_page_counts_of_the_primary_figure_are_the_evidence() -> None:
    first = first_page()
    assert counts(PLAIN, "C0") == [0] * 6
    assert all(figure(world, "C0")["of"] == 256 for world in PLAIN)
    assert "came out in 0 of 256 catalogues in each of six worlds" in first
    assert f"in {listed(counts(RICH, 'C0'))} of about 256" in first
    planted = ("PR39", "PR39a", "PR39b")
    assert f"in {listed(counts(planted, 'C0'))} of about 256 with the dependence planted" in first
    assert f"came out in {count(figure('PA39', 'C0'))}" in first
    assert sum(counts(NULLS, which, RESULT)[0] for which in FIGURES) == 0
    assert all(sum(counts(NULLS, which, RESULT)) == 0 for which in FIGURES)
    whole = [figure(world, "C0", RESULT) for world in ("PA39", *planted)]
    assert [held["count"] for held in whole] == [1, 0, 0, 0]
    assert f"0 of {sum(held['of'] for held in whole[1:])}" in first
    reaching = REVIEW["reaching a published figure"]["C0"]
    distinct = (
        reaching["distinct draws of the R process (R1, R2a, R2b)"] + reaching["catalogues of R5"]
    )
    assert distinct == 5
    assert "five distinct drawn catalogues" in first
    for world in RICH:
        assert len(reaching["indices"][world]) == figure(world, "C0")["count"], world
    assert (
        f"{total('PA39')['mean']:.1f} nats on average with a spread of {total('PA39')['sd']:.1f}"
        in first
    )
    assert f"{total('PR39')['mean']:.1f} nats on average" in first


def test_the_first_page_contrast_counts_are_the_per_catalogue_file() -> None:
    with gzip.open(CATALOGUES, "rt", encoding="utf-8") as handle:
        worlds = json.load(handle)["worlds"]
    published = HELD["published"]["figures"]["primary"]["contrast"]
    for world in NULLS:
        for cut in CUTS:
            held = [x for x in worlds[world][f"F.{cut}.free.delta"] if x is not None]
            assert max(held) < published, (world, cut)
    first = first_page()
    for world in ("PA39", "PR39"):
        held = worlds[world]["F.C0.free.delta"]
        assert f"{sum(x >= published for x in held)} of {len(held)}" in first, world


def test_the_first_page_counts_after_the_cuts_are_the_evidence() -> None:
    first = first_page()
    assert counts(PLAIN, "C1") == [0] * 6
    assert counts(PLAIN, "C2") == [0] * 6
    assert f"in {listed(counts(RICH, 'C1'))} of about 256 in the sequence-rich ones" in first
    assert f"in {listed(counts(RICH, 'C2'))} of about 256" in first
    assert f"in {count(figure('PA39', 'C1'))} (plain) and {count(figure('PR39', 'C1'))}" in first
    words = {
        (world, which): figure(world, which)
        for world in RICH
        for which in ("C3a", "C3b", "forward")
        if "idle" not in str(figure(world, which).get("word", ""))
    }
    caps = max(h["count"] for (_, which), h in words.items() if which != "forward")
    later = max(h["count"] for (_, which), h in words.items() if which == "forward")
    assert f"in up to {caps} of 256 null catalogues" in first
    assert f"in {count(figure('PA39', 'C2'))} and {count(figure('PR39', 'C2'))}" in first
    both_caps = f"in {figure('PR39', 'C3a')['count']} and {count(figure('PR39', 'C3b'))}"
    assert f"(7.55 and 8.25 nats) came out without any dependence in up to {caps} of 256" in first
    assert f"{both_caps} with it planted" in first
    assert f"in up to {later} of 256" in first
    carrying = [
        (world, which)
        for world in NULLS
        for which in FIGURES
        if "idle" not in str(figure(world, which).get("word", ""))
    ]
    assert f"the largest of {len(carrying)} world-and-figure pairs" in first
    planted = [figure("PR39", which)["count"] for which in ("C3a", "C3b", "forward")]
    assert f"in {listed(planted)} of 255 sequence-rich catalogues" in first
    assert f"against {count(figure('PA39', 'C1', RESULT))} (plain, dynamic cut)" in first
    both = sorted(figure("PR39", which, RESULT)["count"] for which in ("C3a", "C3b"))
    assert f"{both[0]} to {both[1]} of 255 (sequence-rich, caps)" in first


def test_the_first_page_power_figures_are_the_evidence() -> None:
    first = first_page()
    for world in ("PA39", "PR39", "PR39a", "PR39b"):
        assert count(HELD["power"]["simulated"][world]) in first, world
        assert count(HELD["planted"][world]["C1"]["found"]) in first or world == "PA39", world
        events = HELD["power"]["extrapolation"][world]["null mean stays"]["events"]
        assert f"{round(events, -2):,}" in first, world
        again = REVIEW["events for 80 % power, no cut"][world]
        assert hundreds(again["5th to 95th percentile of the resampling"]) in first, world
    firm = REVIEW["found above the matched null"]["C0"]
    key = "share, 5th to 95th percentile of the resampling"
    said = ", ".join(per_cent(firm[w][key]) for w in ("PR39", "PR39a"))
    assert f"from {said} and {per_cent(firm['PR39b'][key])} in 100" in first
    lost = [
        HELD["planted"][w]["C1"]["found under C0 and lost"]["count"]
        for w in ("PA39", "PR39", "PR39a", "PR39b")
    ]
    assert f"lost at most {max(lost)} of those found without it" in first
    assert "by extrapolation" in first
    assert "with no cut" in first


def test_the_first_page_says_what_missing_aftershocks_did_and_no_more() -> None:
    first = first_page()
    assert "**Missing early aftershocks: not tested at a realistic exposure.**" in first
    for world in ("R2a", "R2b"):
        adds = HELD["fault_adds"][world]["C0"]
        assert f"{adds['S0']['total']['difference']:.1f}" in first, world
        assert f"{-adds['SM']['total']['difference']:.1f}" in first, world
        here = total(world, "C0", "S0")
        assert f"+{here['mean']:.1f} ± {here['se']:.1f}" in first, world
        assert abs(here["mean"]) < 3 * here["se"], world
    harsh = total("R5", "C0", "S0")
    assert f"{harsh['mean']:.2f} ± {harsh['se']:.2f} nats" in first
    shares = [HELD["exposure"][w]["C2"]["removed"]["p50"] for w in ("A2", "R2a", "R2b", "R5")]
    assert f"{100 * min(shares):.1f} % to {100 * max(shares):.1f} %" in first


def test_the_first_page_test_rates_are_the_evidence() -> None:
    first = first_page()
    for world in ("A1", "A4", "R1"):
        assert count(HELD["claimed"][world]["C0"]["normal test, whole span"]) in first, world
    ratio = HELD["printed_error"]["R1"]["C0"]["whole span"]["SM"]["ratio"]
    assert f"scatters {ratio:.1f} times as much" in first
    spreads = [total(w)["sd"] for w in PLAIN]
    assert f"by {min(spreads):.1f} to {max(spreads):.1f} nats in the plain worlds" in first
    rich = [total(w)["sd"] for w in ("R1", "R2a", "R2b")]
    assert f"{min(rich):.1f} to {max(rich):.1f} in three sequence-rich ones" in first
    above = max(HELD["claimed"][w]["C0"]["above 8.12 nats"]["count"] for w in NULLS)
    assert f"other null worlds did, up to {above} of 256" in first


NOTES = (
    "docs/adr/0115-magnitude-dependence-null.md",
    "docs/HANDOVER.md",
    "docs/ROADMAP.md",
    "docs/PROGRAMME_REVIEW.md",
)


def note(path: str) -> str:
    """The lines of a document that name this study, or the whole of its own record."""
    text = (ROOT / path).read_text(encoding="utf-8").replace("\u2212", "-")
    if path.endswith("0115-magnitude-dependence-null.md"):
        return text
    return "\n".join(line for line in text.split("\n") if "adr/0115-" in line or "ADR-0115" in line)


@pytest.mark.parametrize("path", NOTES)
def test_the_record_and_the_notes_carry_the_same_counts(path: str) -> None:
    text = note(path)
    assert "no verdict" in text.lower()
    assert "SYNTHETIC" in text
    assert "not the authors'" in text
    assert f"in {listed(counts(RICH, 'C0'))} of about 256" in text
    assert count(figure("PA39", "C0")) in text
    assert f"{count(figure('PA39', 'C1'))} and {count(figure('PR39', 'C1'))}" in text
    assert f"{figure('PR39', 'C3a')['count']} and {count(figure('PR39', 'C3b'))}" in text
    assert "11 of 256 where the cap acts" in text or "null catalogues where the cap acts" in text
    assert "1,536" not in text
    assert "1,019" not in text


def test_the_ledger_says_what_ran_and_what_did_not() -> None:
    text = (ROOT / "RELEASE_STATUS.md").read_text(encoding="utf-8")
    held = next(line for line in text.split("\n") if "ADR-0115" in line)
    assert "no verdict" in held
    assert "SYNTHETIC" in held
    assert "not the authors'" in held
    assert "Did not run" in held
    assert f"{HELD['run']['processor_hours']:.2f} processor hours" in held


def test_the_look_afterwards_is_kept_apart_and_its_residual_is_said() -> None:
    text = page()
    assert LOOK["what"].startswith("after the judged run, not judged")
    assert "not part of the judged run" in text
    left = LOOK["summary"]["one"]["slope"]
    assert f"{left['mean'] / left['se']:.1f} standard errors from zero" in text
    offset = LOOK["summary"]["local"]["contrast"]
    assert f"{abs(offset['mean']) / offset['se']:.1f} errors from zero" in text
    part = (
        LOOK["summary"]["local less one"]["slope"]["mean"]
        / LOOK["summary"]["local"]["slope"]["mean"]
    )
    assert 0.6 < part < 0.75
    assert "about two thirds" in first_page()


def test_the_run_is_described_as_it_ran() -> None:
    text = page()
    run = HELD["run"]
    assert run["catalogues complete for every world"] == 256
    assert f"{run['processor_hours']:.2f} processor hours" in text
    failed = {world: n for world, n in run["failed, by world"].items() if n}
    assert failed == {"R5": 5, "PR39": 1}
    assert "Five catalogues of R5 and one of PR39 failed" in text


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
    for world in ("PA39", "PA74"):
        arms = HELD["arms"][world]
        cost = arms["T less F"]["difference"] / arms["T"]["SM"]["total"]["mean"]
        assert f"{100 * cost:.0f} %" == "12 %", world
        for key in ("T less O", "O less F"):
            held = arms[key]
            assert f"{held['difference']:.2f} ± {held['se']:.2f}" in text, (world, key)
    assert "it costs 12 % of the gain (PA39 and PA74" in text
    ratios = [HELD["printed_error"][w]["C0"]["whole span"]["SM"]["ratio"] for w in NULLS]
    assert f"factor of {min(ratios):.1f} to {max(ratios):.1f} in the null worlds" in text
    assert f"too small by {min(ratios):.1f} to {max(ratios):.1f} (§ 5.3)" in text
    assert f"up to a factor of {max(ratios):.1f}" in text
    largest = max(HELD["contrast"][w]["C0"]["contrast"]["max"] for w in NULLS)
    assert f"The largest contrast in any null catalogue was {largest:.3f}" in first_page()
    assert largest < HELD["contrast"]["PA39"]["C0"]["published contrast"]
    means = [total(w)["mean"] for w in NULLS]
    assert sum(abs(m) < 1.5 for m in means) == 9
    pos = HELD["variants"]["pos"]
    assert all(pos[w]["C0"]["figure"]["total"][SIZE]["count"] == 0 for w in PLAIN)
    said = [pos[w]["C0"]["figure"]["total"][SIZE]["count"] for w in RICH]
    assert said == [4, 5, 2, 2]
    assert "in 4, 5 and 2 of 256 and 2 of 251 of R1, R2a, R2b and R5" in text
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

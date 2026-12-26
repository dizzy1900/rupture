"""The tables of docs/ETAS_BASELINE_REPAIRED.md that carry the reviewed claims are the evidence."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from rupture.pipelines.repaired_baseline import CUTOFFS, Cell, large_events, quantities, read_fit
from tests.fixtures.baseline_recipe.loader import load

REPO = Path(__file__).resolve().parents[3]
DOCUMENT = (REPO / "docs/ETAS_BASELINE_REPAIRED.md").read_text(encoding="utf-8")
DECISION = (REPO / "docs/adr/0084-era-aligned-baseline-recipe.md").read_text(encoding="utf-8")
EVIDENCE = REPO / "reports/repaired-baseline"
CASES = [(r, c) for r in ("nepal-himalaya", "turkiye-eaf") for c in CUTOFFS]
CORNERS = {"---": "published", "EVA": "repaired"}


def _evidence(name: str) -> dict:
    return json.loads((EVIDENCE / name).read_text(encoding="utf-8"))


def _case(region_id: str, cutoff: datetime) -> str:
    return f"{'Nepal' if region_id.startswith('nepal') else 'Türkiye'} {cutoff.year}"


@pytest.mark.parametrize(("region_id", "cutoff"), CASES)
def test_the_evidence_holds_what_the_code_computes_from_the_fits(region_id, cutoff) -> None:
    fits = _evidence("attribution.json")["fits"][f"{region_id}/{cutoff:%Y-%m-%d}"]
    for label in CORNERS:
        fit = read_fit(Cell(region_id, cutoff, label), REPO / "baselines")
        assert fits[label]["quantities"] == pytest.approx(quantities(fit, region_id), rel=1e-9)
        assert fits[label]["large_events"] == large_events(fit, *load(region_id))


@pytest.mark.parametrize(("region_id", "cutoff"), CASES)
def test_every_ratio_is_shown_with_its_mc_and_within_a_horizon(region_id, cutoff) -> None:
    fits = _evidence("attribution.json")["fits"][f"{region_id}/{cutoff:%Y-%m-%d}"]
    for label, recipe in CORNERS.items():
        q = fits[label]["quantities"]
        numbers = [
            q["offspring_within_1_year"],
            q["offspring_within_10_years"],
            q["branching_ratio"],
            q["branching_ratio_above_common_edge"],
        ]
        cells = [_case(region_id, cutoff), recipe, f"{fits[label]['mc']:.1f}"]
        row = " | ".join([*cells, *(f"{n:.3f}" for n in numbers)])
        assert f"| {row} |" in DOCUMENT


@pytest.mark.parametrize(("region_id", "cutoff"), CASES)
def test_the_taper_table_is_the_profile(region_id, cutoff) -> None:
    fits = _evidence("taper-profile.json")["fits"]
    for label, recipe in CORNERS.items():
        found = fits[f"{region_id}/{cutoff:%Y-%m-%d}/{label}"]
        old, new = found["stored"], found["maximum"]
        ten = "offspring_within_10_years"
        row = " | ".join(
            [
                _case(region_id, cutoff),
                recipe,
                f"{old['log10_tau']:.2f} / {new['log10_tau']:.2f}",
                f"{new['log_likelihood'] - old['log_likelihood']:.1f}",
                f"{old[ten]:.3f} / {new[ten]:.3f}",
                f"{old['branching_ratio']:.2f} / {new['branching_ratio']:.1f}",
            ]
        )
        assert f"| {row} |" in DOCUMENT


@pytest.mark.parametrize(("region_id", "cutoff"), CASES)
def test_the_large_events_lost_as_targets_are_named(region_id, cutoff) -> None:
    fits = _evidence("attribution.json")["fits"][f"{region_id}/{cutoff:%Y-%m-%d}"]
    cost = fits["EVA"]["large_events"]
    named = ", ".join(f"{e[:4]} {e[11:]}" for e in cost["sources_only"]) or "none"
    row = f"{_case(region_id, cutoff)} | {cost['before_cutoff']} | {cost['targets']} | {named}"
    assert f"| {row} |" in DOCUMENT
    assert fits["---"]["large_events"]["sources_only"] == []


def test_no_event_of_the_spent_period_is_in_a_large_event_list() -> None:
    fits = _evidence("attribution.json")["fits"]
    spent = datetime(2022, 1, 1, tzinfo=UTC)
    for by_label in fits.values():
        for fit in by_label.values():
            for e in fit["large_events"]["sources_only"]:
                assert datetime.fromisoformat(e[:10]).replace(tzinfo=UTC) < spent


# ------------------------------------------------------------------ the comparison
COLUMNS = [(r, tail) for r in ("nepal-himalaya", "turkiye-eaf") for tail in ("bounded", "none")]


def _prose(text: str) -> str:
    return " ".join(text.replace("**", "").split())


def _comparison(region_id: str) -> dict:
    return _evidence(f"exploratory-2015-2021-{region_id}.json")["tables"]["bin-edge"]


def _signed(value: float) -> str:
    return f"{value:+.1f}"


def test_the_comparison_table_is_the_evidence() -> None:
    """Every row, rebuilt from the JSON at the precision the document prints."""
    tails = [_comparison(r)["tails"][tail] for r, tail in COLUMNS]
    parts = [t["repaired_minus_published"] for t in tails]
    joint = [p["joint"] for p in parts]
    assert all(len(j["blocks"]) == 1 for j in joint)
    events = [f"{j['blocks'][0]['target_events']:.0f}" for j in joint]
    outside = [j["outside_every_block"] for j in joint]

    def first_of_region(cells: list[str], counts: list[str]) -> list[str]:
        return [
            f"{c} ({n} events)" if i % 2 == 0 else c
            for i, (c, n) in enumerate(zip(cells, counts, strict=True))
        ]

    rows = {
        "Target events": [f"{j['target_events']:.0f}" for j in joint],
        "Forecast events, published / repaired": [
            f"{t['forecast_total']['published']:.1f} / {t['forecast_total']['repaired']:.1f}"
            for t in tails
        ],
        "**Total difference**": [f"**{_signed(j['total'])}**" for j in joint],
        "Per target event": [f"{j['per_target_event']:+.2f}" for j in joint],
        "Seed SD": [f"{j['seed_standard_deviation']:.1f}" for j in joint],
        "Total resolved above simulation noise": [
            "yes" if j["resolved_above_simulation_noise"] else "no" for j in joint
        ],
        "count / space / magnitude part": [
            " / ".join(_signed(p[k]["total"]) for k in ("count", "space", "magnitude"))
            for p in parts
        ],
        "Largest single window": [_signed(j["largest_1_window"]["difference"]) for j in joint],
        "Sequence block": first_of_region(
            [_signed(j["blocks"][0]["difference"]) for j in joint], events
        ),
        "Everything outside the block": first_of_region(
            [_signed(o["difference"]) for o in outside],
            [f"{o['target_events']:.0f}" for o in outside],
        ),
        "Same, scoring the average of the five forecasts": [
            _signed(t["repaired_minus_published_from_averaged_rates"]["joint"]["total"])
            for t in tails
        ],
    }
    for name, cells in rows.items():
        row = f"| {name} | {' | '.join(cells)} |"
        assert row in DOCUMENT, row


def test_the_headline_sentences_are_the_evidence() -> None:
    table = _comparison("nepal-himalaya")
    parts = table["tails"]["bounded"]["repaired_minus_published"]
    total = _signed(parts["joint"]["total"])
    block = _signed(parts["joint"]["blocks"][0]["difference"])
    document, decision = _prose(DOCUMENT), _prose(DECISION)
    assert f"scores worse: {total} nats over 85 windows" in document
    assert f"The six-window Gorkha block accounts for {block} of it" in document
    assert f"The difference is {total} nats on 135 events" in decision
    assert f"with {block} in the six-window Gorkha block" in decision

    whole = table["attribution_bounded_tail_one_seed"]["joint"]
    share = {k: _signed(v["mean_over_orders"]) for k, v in whole["repairs"].items()}
    said = f"E {share['E']}, V {share['V']}, A {share['A']} of a total"
    assert f"{said} {_signed(whole['difference'])} in Nepal" in document

    count = parts["count"]
    assert not count["resolved_above_simulation_noise"]
    said = f"{_signed(count['total'])} with a seed SD of {count['seed_standard_deviation']:.1f}"
    assert f"Nepal's bounded count part is unresolved: {said}" in document


def test_the_background_rates_are_the_evidence() -> None:
    fits = _evidence("attribution.json")["fits"]
    said = "; ".join(
        f"{_case(r, c)} "
        + " to ".join(
            f"{fits[f'{r}/{c:%Y-%m-%d}'][x]['quantities']['background_per_year_above_common_edge']:.2f}"
            for x in CORNERS
        )
        for r, c in CASES
    )
    assert f"(4.75 Nepal, 4.65 Türkiye): {said}." in _prose(DOCUMENT)


def test_the_blocks_in_the_evidence_are_six_windows_long() -> None:
    for region_id in ("nepal-himalaya", "turkiye-eaf"):
        blocks = _evidence(f"exploratory-2015-2021-{region_id}.json")["sequence_blocks"]
        assert [len(b["windows"]) for b in blocks] == [6]


# ------------------------------------------------------------------ what the rule does to b
def test_synthetic_b_errors_are_stated_with_the_beds_where_the_repair_is_worse() -> None:
    beds = _evidence("synthetic-rule.json")["beds"]
    # the simulated burst is in 2015.3, so a bed that ends in 2015 has none
    burst = [b for b in beds if "burst" in b["bed"] and b["cutoff"] == 2022.0]
    late = [b for b in beds if b["kind"] == "late"]
    rest = [b for b in beds if b not in burst and b not in late]
    assert len(late) == 2
    assert max(abs(b["mean_b_error_repaired"]) for b in rest) < 0.020
    low = [-b["mean_b_error_published"] for b in rest]
    document, decision = _prose(DOCUMENT), _prose(DECISION)
    assert "mean b error is within 0.020" in document
    assert f"the published recipe is low by {min(low):.2f} to {max(low):.2f}" in document
    worst = max(-b["mean_b_error_repaired"] for b in burst)
    assert f"still low, by up to {worst:.2f}" in document
    for b in late:
        repaired, published = b["mean_b_error_repaired"], b["mean_b_error_published"]
        assert repaired < published < 0  # the repair makes it worse
        early = f"{b['three_or_more_years_early'] * b['catalogues']:.0f} of {b['catalogues']}"
        row = f"| cutoff {b['cutoff']:.0f} | {repaired:.3f} | {published:.3f} | {early} |"
        assert row in DOCUMENT
        assert f"{repaired:.3f} ({b['cutoff']:.0f})" in decision
        assert f"{published:.3f}" in decision
    for text in (document, decision):
        # both beds have their step five years before the cutoff; no other late step was tried
        assert "With a step five years before the cutoff the repair makes b worse" in text


def test_neither_document_offers_the_recipe_for_adoption() -> None:
    assert DOCUMENT.index("Not for adoption as designed") < DOCUMENT.index("**In short**")
    assert "- **Status:** proposed; **not for adoption as designed**" in DECISION
    for text in (_prose(DOCUMENT), _prose(DECISION)):
        assert "needs a second version before anyone adopts it" in text


def test_what_the_likelihood_says_of_the_taper_is_the_profile() -> None:
    fits = _evidence("taper-profile.json")["fits"]
    assert all(f["maximum"]["branching_ratio"] > 1 for f in fits.values())
    said = []
    for label, recipe in CORNERS.items():
        fit = fits[f"turkiye-eaf/2022-01-01/{label}"]
        (held,) = (p for p in fit["profile"] if p["log10_tau"] == 4.5)
        below = fit["maximum"]["log_likelihood"] - held["log_likelihood"]
        said.append(f"{below:.1f} nats ({recipe}, ratio {held['branching_ratio']:.2f})")
    assert f"costs {' and '.join(said)}" in _prose(DOCUMENT)

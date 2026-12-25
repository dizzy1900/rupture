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

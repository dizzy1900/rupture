"""What the rule's constants decide, and what the era test misses (ADR-0084, added after the fits).

Real timestamps, except the test named ``synthetic``.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from rupture.domain.magnitude_grid import bin_index
from rupture.pipelines import baseline_recipe
from rupture.pipelines.baseline_recipe import RULE, decide, rule_inputs
from rupture.pipelines.repaired_baseline import CUTOFFS
from rupture.pipelines.repaired_sensitivity import (
    answer,
    constant,
    early_checks_of,
    false_alarms,
    one_constant_changed,
)
from tests.fixtures.baseline_recipe.loader import PUBLISHED_MC, load

COMMITTED = json.loads(
    (
        Path(__file__).resolve().parents[3] / "reports/repaired-baseline/rule-sensitivity.json"
    ).read_text(encoding="utf-8")
)
CASES = [(r, c) for r in PUBLISHED_MC for c in CUTOFFS]


def test_a_replaced_constant_is_put_back_even_after_an_error() -> None:
    declared = baseline_recipe.RULE

    def fails_inside() -> None:
        with constant("low_bins", 1):
            assert baseline_recipe.RULE.low_bins == 1
            raise RuntimeError

    with pytest.raises(RuntimeError):
        fails_inside()
    assert baseline_recipe.RULE is declared is RULE


@pytest.mark.parametrize(("region_id", "cutoff"), CASES)
def test_the_committed_sweep_is_what_the_committed_slices_give(region_id, cutoff) -> None:
    key = f"{region_id}/{cutoff:%Y-%m-%d}"
    rows = one_constant_changed(*load(region_id), cutoff)
    assert rows == COMMITTED["one_constant_changed"][key]
    # only the published estimator's own + 0.2 moves Mc
    chosen = [v for k, v in rows.items() if k not in ("declared", "maxc_correction")]
    assert {a["mc"] for row in chosen for a in row.values()} == {rows["declared"]["mc"]}


def test_two_constants_decide_whether_turkiye_2015_has_an_era_start() -> None:
    rows = COMMITTED["one_constant_changed"]["turkiye-eaf/2015-01-01"]
    assert rows["declared"]["era_start"] is None
    found = {
        (name, value)
        for name, row in rows.items()
        if name != "declared"
        for value, a in row.items()
        if a["era_start"] is not None
    }
    assert found == {("low_bins", "1"), ("maxc_correction", "0.1")}
    moved = rows["maxc_correction"]["0.1"]
    assert (moved["mc"], moved["era_start"]) == (4.5, 1996)


def test_the_lowest_bin_check_is_raised_for_nepal_2022_as_well() -> None:
    raised = {k: v["lowest_bin"] for k, v in COMMITTED["early_checks"].items()}
    assert {k for k, v in raised.items() if v["alarm"]} == {
        "nepal-himalaya/2022-01-01",
        "turkiye-eaf/2015-01-01",
    }
    nepal = raised["nepal-himalaya/2022-01-01"]
    assert (round(nepal["likelihood_ratio"], 1), nepal["best_start"]) == (10.8, 1997.0)


def test_the_era_kept_for_turkiye_2015_is_short_of_its_smallest_events() -> None:
    """The fault the repair was for, still there: G-R counts must fall with magnitude."""
    region_id, cutoff = "turkiye-eaf", datetime(2015, 1, 1, tzinfo=UTC)
    catalog, region = load(region_id)
    recipe = decide(catalog, region, cutoff)
    assert (recipe.mc, recipe.era_start) == (4.6, None)
    early = [
        int(bin_index(e.mw))
        for e in rule_inputs(catalog, region, cutoff)
        if e.origin_time.year < 1996
    ]
    counts = [early.count(k) for k in (46, 47, 48, 49)]
    assert counts == [16, 21, 25, 21]
    # at the fitted b the lowest bin should hold over 1.5 times the third; it holds under 0.7
    assert 10 ** (0.2 * recipe.b_value) > 1.5
    assert counts[0] / counts[2] < 0.7
    found = early_checks_of(catalog, region, cutoff)
    assert found == COMMITTED["early_checks"]["turkiye-eaf/2015-01-01"]
    assert found["lowest_bin"]["alarm"]
    # why the rule itself said nothing: its own best split is far under its limit of 7.0
    assert found["rule"]["likelihood_ratio"] == pytest.approx(2.9, abs=0.05)


def test_synthetic_the_fullest_bin_check_cannot_be_a_gate() -> None:
    """On catalogues with nothing wrong it is raised most of the time; the lowest bin is not."""
    for name, share in false_alarms(40).items():
        if name not in ("label", "seed"):
            assert share["fullest_bin"] > 0.4, name
            assert share["lowest_bin"] <= 0.15, name


def test_every_other_cutoff_is_before_the_spent_period_and_answers_as_committed() -> None:
    for region_id in PUBLISHED_MC:
        rows = COMMITTED["other_cutoffs"][region_id]
        assert max(rows) == "2022-01-01"
        for when in ("2008-01-01", "2014-01-01", "2021-01-01"):
            cutoff = datetime.fromisoformat(when).replace(tzinfo=UTC)
            assert answer(*load(region_id), cutoff) == rows[when]

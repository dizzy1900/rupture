"""C1, C2 and C3 (ADR-0101) on small SYNTHETIC catalogues: what the full check does at length."""

from __future__ import annotations

import dataclasses
import json
import math
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pytest

from rupture.pipelines import comparator_check as check
from rupture.pipelines.comparator_fit import fit_global, fit_regional
from rupture.pipelines.comparator_judge import judge_scales
from rupture.scoring.recorded_event.comparators import (
    BRANCHING_LIMIT,
    HIGHEST,
    LOWEST,
    GlobalMultiplier,
    GlobalObjective,
    Problem,
    RegionalMultiplier,
    RegionalOptions,
    RegionalPass,
    Scales,
    best_scales,
    global_multiplier,
    periodic_refit,
    prepare,
)
from rupture.scoring.recorded_event.score import ReadLimitError, RecordedCatalogue
from rupture.scoring.recorded_event.synthetic import SyntheticCatalogue

EVIDENCE = Path(__file__).resolve().parents[3] / "docs/evidence/forecaster_comparators.json"


@pytest.fixture(scope="module")
def small() -> tuple[SyntheticCatalogue, Problem]:
    cat, _, _ = check.draw(91, 0, check.setting(150.0, 280.0), check.C3, between=(100, 250))
    return cat, check.problem_of(cat, check.windows(130.0, 280.0))


def test_each_is_its_base_when_switched_off() -> None:
    for name, d in check.unit_nesting(97)["differences"].items():
        assert d["log_rate"] <= 1e-10, name
        assert d["compensator"] <= 1e-7, name


@pytest.mark.parametrize("index", [98, 99])
def test_each_agrees_with_the_slow_calculation(index: int) -> None:
    for name, d in check.unit_slow(index)["differences"].items():
        assert d["log_rate"] <= 1e-8, name
        assert max(d["compensator"], d["factor"]) <= 1e-6, name


def test_nothing_at_or_after_an_instant_changes_a_bit_before_it() -> None:
    found = check.unit_ahead(97)
    assert found["changed"] == {"C1": 0, "C2": 0, "C3": 0}
    assert min(found["caught"].values()) > 10, "the test must see a comparator that looks ahead"


def test_the_scores_of_the_searches_are_those_of_the_tables(
    small: tuple[SyntheticCatalogue, Problem],
) -> None:
    cat, problem = small
    base, scales = check.base_of(cat.setup.parameters), Scales(0.8, 1.2)
    made, run = prepare(base, problem), RegionalPass(base, problem)
    c2, c3 = GlobalMultiplier(0.4, 20.0), RegionalMultiplier(1.0, 30.0, 90.0)
    table = global_multiplier(made, c2, scales=scales).table
    whole = float(table.log_rate.sum() - table.compensator().sum())
    assert GlobalObjective(made)(c2, scales) == pytest.approx(whole, abs=1e-8)
    table = run.run(c3, scales=scales).table
    whole = float(table.log_rate.sum() - table.compensator().sum())
    assert run.score(c3, scales) == pytest.approx(whole, abs=1e-8)


def test_c3_does_not_depend_on_what_it_keeps(small: tuple[SyntheticCatalogue, Problem]) -> None:
    cat, problem = small
    base, c3 = check.base_of(cat.setup.parameters), RegionalMultiplier(1.0, 30.0, 90.0)
    kept = RegionalPass(base, problem)
    made_again = RegionalPass(base, problem, blocks=RegionalOptions(keep_pairs_below=0))
    assert kept.keeps_pairs
    assert not made_again.keeps_pairs
    assert kept.score(c3) == made_again.score(c3)


def test_the_multipliers_stay_inside_their_limits(
    small: tuple[SyntheticCatalogue, Problem],
) -> None:
    cat, problem = small
    base = check.base_of(cat.setup.parameters)
    run = RegionalPass(base, problem)
    m = run.run(RegionalMultiplier(100.0, 100.0, 1000.0)).source_factor
    top = min(HIGHEST, BRANCHING_LIMIT / run.made.branching)
    assert m.min() >= LOWEST
    assert m.max() <= top
    assert np.any(m == top), "the limit has to bind for this to test it"
    made = prepare(base, problem)
    held = global_multiplier(made, GlobalMultiplier(5.0, 5.0))
    assert held.at_limit > 0.0
    assert periodic_refit(made).triggered_factor.max() <= BRANCHING_LIMIT / made.branching


def test_the_two_factors_of_c1_top_the_score() -> None:
    rng = np.random.default_rng(5)
    x, y = rng.random(200) + 0.1, rng.exponential(1.0, 200)

    def score(a: float, b: float) -> float:
        return float(np.log(a * x + b * y).sum()) - a * 80.0 - b * 150.0

    for most in (math.inf, 0.5):
        a, b = best_scales(x, y, 80.0, 150.0, most=most)
        best = score(a, b)
        for i, j in ((1.001, 1.0), (0.999, 1.0), (1.0, 1.001), (1.0, 0.999)):
            if b * j <= most:
                assert score(a * i, b * j) <= best + 1e-9


def test_a_fit_is_never_below_its_base(small: tuple[SyntheticCatalogue, Problem]) -> None:
    cat, problem = small
    base = check.base_of(cat.setup.parameters)
    made = prepare(base, problem)
    for fitted in (fit_global(made), fit_regional(RegionalPass(base, problem), made)):
        assert fitted.score >= fitted.base_score
        assert fitted.base_score >= GlobalObjective(made)(GlobalMultiplier(0.0, 1.0))


def test_it_refuses_what_it_should(small: tuple[SyntheticCatalogue, Problem]) -> None:
    cat, problem = small
    with pytest.raises(ValueError, match="without a gap"):
        dataclasses.replace(problem, windows=((130.0, 160.0), (161.0, 190.0)))
    with pytest.raises(ValueError, match="whole day"):
        dataclasses.replace(problem, first_day=100.5)
    explosive = check.base_of(check.scaled(cat.setup.parameters, 1.0, 1.7))
    with pytest.raises(ValueError, match="branching ratio"):
        prepare(explosive, problem)


def test_it_scores_no_real_row_past_the_read_limit(
    small: tuple[SyntheticCatalogue, Problem],
) -> None:
    """The rows are SYNTHETIC ones given a real label, to be refused; they are not data."""
    cat, problem = small
    rows = problem.catalogue
    doctored = RecordedCatalogue(
        days=rows.days[:20], lon=rows.lon[:20], lat=rows.lat[:20], bin_index=rows.bin_index[:20],
        level=rows.level[:20], dataset="doctored-input-to-a-guard",
        origin=datetime(1998, 1, 1, tzinfo=UTC) - timedelta(days=200),
        read_before=datetime(1998, 1, 1, tzinfo=UTC),
    )  # fmt: skip
    with pytest.raises(ReadLimitError):
        prepare(
            check.base_of(cat.setup.parameters), dataclasses.replace(problem, catalogue=doctored)
        )


def test_the_judge_can_fail() -> None:
    rng = np.random.default_rng(3)
    good = [{"background": v, "triggered": -v} for v in rng.normal(0.0, 0.05, 40).tolist()]
    assert judge_scales(good)["passed"]
    assert not judge_scales([{**u, "triggered": 0.1 + u["triggered"]} for u in good])["passed"]


def test_the_committed_evidence_is_labelled_and_whole() -> None:
    found = json.loads(EVIDENCE.read_text())
    assert found["synthetic"] is True
    assert set(found["marks"]) == {f"B{k}" for k in range(1, 9)}
    assert found["seed"] == check.SEED

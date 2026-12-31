"""The calculated comparison: its score, its refusals, and that it never simulates.

Every catalogue here is SYNTHETIC. Nothing registered is scored.
"""

from __future__ import annotations

import json
import math
from dataclasses import replace
from datetime import timedelta
from typing import Any

import numpy as np
import pytest

from rupture.adapters.forecasting import etas_batch as sim
from rupture.adapters.forecasting.etas_mizrahi import (
    MODEL_ID,
    MODEL_ID_INCOMPLETE,
    CalculatedCounts,
    MizrahiETAS,
)
from rupture.adapters.forecasting.grid import build_lattice
from rupture.domain import Catalog, FitResult, ForecastGrid, snapshot_hash
from rupture.pipelines import calculated_comparison as cc
from rupture.pipelines import etas_i_comparison as pair
from rupture.pipelines import synthetic_etas as s
from rupture.pipelines.calculated_comparison import ComparisonRefusedError, CountRule
from tests.unit.pipelines.synthetic_catalogue import (
    ORIGIN,
    synthetic_catalog,
    synthetic_event,
    synthetic_region,
    true_fit,
)

REGION = synthetic_region()
RULE = CountRule("uniform", None, max_branching_ratio=1.0, max_horizon_branching_ratio=1.0)
ISSUE = ORIGIN + timedelta(days=400)
PLAN = pair.ComparisonPlan(
    fit_cutoff=ISSUE,
    first_issue=ISSUE,
    horizon=timedelta(days=30),
    n_windows=3,
    refit="none",
    mc=s.MC,
    auxiliary_years=0.16,
    incompleteness=s.SYNTHETIC_STAI,
    counts=RULE,
)


@pytest.fixture(scope="module")
def catalog() -> Catalog:
    """Recorded events, with an M6.0 and two aftershocks recorded while it still raises Mc(t)."""
    drawn = synthetic_catalog(5, 500.0)
    added = (
        synthetic_event(9001, 398.0, 6.0, 2.0, 3.0),
        synthetic_event(9002, 398.05, 5.6, 2.05, 3.05),
        synthetic_event(9003, 398.3, 5.2, 1.95, 3.0),
    )
    # nothing smaller is recorded in the days the synthetic network is blinded by the M6.0
    quiet = [
        e for e in drawn.events if not 398.0 <= (e.origin_time - ORIGIN) / timedelta(days=1) < 399.0
    ]
    events = tuple(sorted((*quiet, *added), key=lambda e: e.origin_time))
    return drawn.model_copy(update={"events": events})


def _arm(plan: pair.ComparisonPlan = PLAN, *, incomplete: bool, **changed: Any) -> pair.Fitted:
    model = plan.model(incomplete=incomplete)
    fit = true_fit(model.model_id, model.model_version, REGION, plan.fit_cutoff)
    model.load_fit(fit.model_copy(update=changed), REGION)
    return {plan.fit_cutoff: model}


@pytest.fixture(scope="module")
def compared(catalog: Catalog) -> dict[str, Any]:
    return pair.compare(catalog, REGION, PLAN, _arm(incomplete=True), _arm(incomplete=False))


# ------------------------------------------------------------------ the score
def _row(day: int, a: list[float], b: list[float], n_a: float, n_b: float) -> dict[str, Any]:
    return {"issue_time": f"2020-01-{day:02d}", "pooling": cc.pooling(a, n_a, b, n_b)}


def test_the_difference_is_the_poisson_score_and_splits_exactly() -> None:
    a, b, n_a, n_b = [math.log(0.3), math.log(0.02)], [math.log(0.1), math.log(0.05)], 4.0, 3.0
    window = cc.window_difference(_row(1, a, b, n_a, n_b))
    assert window["nats"] == pytest.approx(math.log(3.0) + math.log(0.4) - 1.0)
    assert window["count_term"] + window["conditional_term"] == pytest.approx(window["nats"])
    # a uniform change of rate has no conditional term
    doubled = cc.window_difference(_row(1, [v + math.log(2.0) for v in b], b, 2 * n_b, n_b))
    assert doubled["conditional_term"] == pytest.approx(0.0, abs=1e-12)
    assert doubled["count_term"] == pytest.approx(2 * math.log(2.0) - n_b)


def test_totals_with_and_without_the_busiest_window_and_no_judgement() -> None:
    rows = [
        _row(1, [-1.0], [-2.0], 1.0, 1.0),
        _row(2, [-1.0, -1.0, -1.0], [-1.5, -1.5, -1.5], 2.0, 1.0),
        _row(3, [], [], 1.0, 1.5),
        _row(4, [-1.0], [-1.0], 1.0, 1.0),
    ]
    out = cc.describe(rows, judging_rule="the owner's words")
    assert [w["nats"] for w in out["windows"]] == pytest.approx([1.0, 0.5, 0.5, 0.0])
    assert out["total"]["nats"] == pytest.approx(2.0)
    assert out["total"]["target_events"] == 5
    assert out["total"]["nats_per_event"] == pytest.approx(0.4)
    left = out["without_busiest_window"]
    assert (left["left_out"], left["its_target_events"]) == ("2020-01-02", 3)
    assert (left["nats"], left["target_events"]) == (pytest.approx(1.5), 2)
    assert out["windows_that_differ"]["windows"] == 3
    assert out["interval"] is out["p_value"] is out["verdict"] is None
    assert out["judging_rule"] == "the owner's words"


def test_the_windows_that_differ_are_given_without_their_own_busiest_window() -> None:
    """The busiest window of all holds equal grids, so leaving it out would hide what matters."""
    quiet = {**_row(1, [-1.0] * 9, [-1.0] * 9, 1.0, 1.0), "identical_grids": True}
    rows = [
        quiet,
        {**_row(2, [-1.0] * 3, [-2.0] * 3, 1.0, 1.0), "identical_grids": False},
        {**_row(3, [-1.0], [-1.5], 1.0, 1.0), "identical_grids": False},
    ]
    out = cc.describe(rows, judging_rule=None)
    assert out["without_busiest_window"]["left_out"] == "2020-01-01"
    assert out["windows_that_differ"]["nats"] == pytest.approx(3.5)
    differ = out["windows_that_differ_without_busiest"]
    assert (differ["left_out"], differ["nats"]) == ("2020-01-02", pytest.approx(0.5))
    alone = cc.describe(rows[:1], judging_rule=None)
    assert alone["without_busiest_window"] is None
    assert alone["windows_that_differ_without_busiest"] is None


def test_the_content_hash_sees_what_the_event_hash_does_not(catalog: Catalog) -> None:
    first = catalog.events[0]
    for change in ({"mw": 9.0}, {"latitude": 1.5}, {"longitude": 0.5}, {"depth_km": 1.0}):
        events = (first.model_copy(update=change), *catalog.events[1:])
        other = catalog.model_copy(update={"events": events})
        assert other.event_hash() == catalog.event_hash()
        assert cc.catalogue_content_hash(other) != cc.catalogue_content_hash(catalog)


def test_a_target_in_a_bin_without_rate_makes_the_total_undefined_and_is_not_dropped() -> None:
    rows = [_row(1, [-1.0], [-2.0], 1.0, 1.0), _row(2, [-math.inf], [-2.0], 1.0, 1.0)]
    out = cc.describe(rows, judging_rule=None)
    json.dumps(out, allow_nan=False)
    assert out["windows"][1]["nats"] is None
    assert out["total"]["nats"] is out["total"]["nats_per_event"] is None
    assert out["total"]["undefined_windows"] == ["2020-01-02"]


# ------------------------------------------------------------------ end to end, SYNTHETIC
def test_two_identical_models_differ_by_exactly_zero(catalog: Catalog) -> None:
    out = pair.compare(catalog, REGION, PLAN, _arm(incomplete=False), _arm(incomplete=False))
    summary = out["summary"]
    assert summary["total"]["target_events"] > 0
    for window in summary["windows"]:
        assert window["identical"]
        assert window["nats"] == window["count_term"] == window["conditional_term"] == 0.0
    assert summary["total"]["nats"] == 0.0
    assert summary["windows_that_differ"]["windows"] == 0


def test_etas_i_is_calculated_and_its_weights_move_the_forecast(
    compared: dict[str, Any], catalog: Catalog
) -> None:
    history = pair.history_for(catalog, ISSUE, s.MC)
    model = _arm(incomplete=True)[ISSUE]
    weights = model.issuance_state(history, ISSUE).sources["xi_plus_1"].to_numpy(dtype=float)
    assert (weights > 1.01).sum() >= 2, "the synthetic mainshock must raise Mc(t)"
    first = compared["summary"]["windows"][0]
    assert not first["identical"]
    # equal parameters, and every aftershock here lies above its own Mc(t), so none is left out as a
    # source and the only difference is weights above 1
    assert first["expected"] > first["reference_expected"]


def test_the_result_says_how_the_counts_were_made(compared: dict[str, Any]) -> None:
    counts = compared["counts"]
    assert counts["method"] == "calculated"
    assert counts["background_parents"] == "uniform"
    assert counts["maximum_magnitude"] == "unbounded"
    assert "seeds" not in counts
    assert "no simulation noise" in counts["simulation_noise"]
    assert [f["model_id"] for f in compared["fits"]] == [MODEL_ID_INCOMPLETE, MODEL_ID]
    assert all(not f["law"]["supercritical"] for f in compared["fits"])
    for window in compared["windows"]:
        for notes in window["calculation"].values():
            assert "calculated mean (ADR-0077)" in notes
            assert "seed=None" in notes
    json.dumps(compared, allow_nan=False)


def test_no_event_at_or_after_the_issue_time_reaches_a_forecast(
    compared: dict[str, Any], catalog: Catalog
) -> None:
    """Everything from the first issue time on is replaced. The first window's two grids are
    unchanged to the last bit, and the next window, which may see the change, is not."""
    past = [e for e in catalog.events if e.origin_time < ISSUE]
    invented = [
        synthetic_event(8000, 400.0, 6.5, 1.0, 2.0),  # exactly at the issue time
        synthetic_event(8001, 410.0, 5.0, 1.0, 2.0),
    ]
    changed = catalog.model_copy(update={"events": (*past, *invented)})
    out = pair.compare(changed, REGION, PLAN, _arm(incomplete=True), _arm(incomplete=False))
    for now, then in zip(out["windows"], compared["windows"], strict=True):
        same = now["issue_time"] == ISSUE.isoformat()
        for key in ("n_forecast", "benchmark_n_forecast"):
            assert (now["pooling"][key] == then["pooling"][key]) is same
    assert out["windows"][0]["calculation"] == compared["windows"][0]["calculation"]
    assert out["windows"][0]["target_catalog_hash"] != compared["windows"][0]["target_catalog_hash"]


def test_the_calculated_arms_agree_with_simulation(catalog: Catalog) -> None:
    """SYNTHETIC, both arms, at parameters where a simulated mean converges (alpha < beta / 2).

    The batched simulator (ADR-0083) shares no code with the calculation. Its 20000 catalogues per
    arm give the Monte Carlo standard error, under 1 % of each total, and the limit is 4 of them.
    The gain of ETAS-I over ETAS near the synthetic mainshock is compared too. Background events
    cancel in it, so it tests the source weights alone.
    """
    history = pair.history_for(catalog, ISSUE, s.MC)
    exact, drawn, errors = {}, {}, {}
    for incomplete in (True, False):
        model = _arm(incomplete=incomplete)[ISSUE]
        grid = cc.issue(model, history, ISSUE, PLAN.horizon, RULE)
        problem = sim.ContinuationProblem.from_issuance(
            model.issuance_state(history, ISSUE),
            REGION,
            build_lattice(REGION),
            ISSUE,
            PLAN.horizon,
            m_max=None,
        )
        runs = [
            sim.simulate_continuations(
                problem, n_catalogs=1000, seed=100 * incomplete + k, max_events_per_catalog=None
            )
            for k in range(20)
        ]
        batches = np.array([run.expected_counts() for run in runs])
        assert batches.shape[1:] == grid.counts().shape
        exact[incomplete], drawn[incomplete] = grid.counts(), batches.mean(axis=0)
        totals = batches.sum(axis=(1, 2))
        error = totals.std(ddof=1) / math.sqrt(len(runs))
        assert error < 0.01 * grid.total_expected()
        assert abs(totals.mean() - grid.total_expected()) < 4.0 * error
        near = [k for k, (x, y) in enumerate(grid.cell_origins) if 1.4 < x < 2.1 and 2.4 < y < 3.1]
        errors[incomplete] = batches[:, near].sum(axis=(1, 2)).std(ddof=1) / math.sqrt(len(runs))
    gain = (exact[True] - exact[False])[near].sum()
    error = math.hypot(errors[True], errors[False])
    assert gain > 8.0 * error
    assert abs((drawn[True] - drawn[False])[near].sum() - gain) < 4.0 * error


# ------------------------------------------------------------------ refusals
def _with(**parameters: float) -> dict[str, Any]:
    values = {**s.TRUE_PARAMETERS, **parameters}
    return {"parameters": values, "parameter_snapshot_hash": snapshot_hash(values)}


def _fit(**changed: Any) -> FitResult:
    fit = _arm(incomplete=False, **changed)[ISSUE].fit_result
    assert fit is not None
    return fit


@pytest.mark.parametrize("converged", [False, None])
def test_a_fit_that_did_not_converge_is_refused(converged: bool | None) -> None:
    with pytest.raises(ComparisonRefusedError, match="did not converge"):
        cc.check_law(_fit(converged=converged), REGION, RULE, PLAN.horizon)


def test_a_supercritical_law_is_refused_unless_the_ceiling_admits_it() -> None:
    fit = _fit(**_with(log10_k0=s.TRUE_PARAMETERS["log10_k0"] + math.log10(2.0)))
    with pytest.raises(ComparisonRefusedError, match=r"branching ratio 1\.14.*supercritical"):
        cc.check_law(fit, REGION, RULE, PLAN.horizon)
    admitted = replace(RULE, max_branching_ratio=1.2, max_horizon_branching_ratio=1.2)
    law = cc.check_law(fit, REGION, admitted, PLAN.horizon)
    assert law["supercritical"]
    tight = replace(admitted, max_horizon_branching_ratio=0.5)
    with pytest.raises(ComparisonRefusedError, match="inside the horizon"):
        cc.check_law(fit, REGION, tight, PLAN.horizon)


def test_a_law_without_a_mean_asks_for_the_maximum_magnitude_it_needs() -> None:
    fit = _fit(**_with(a=s.BETA + 1.1, log10_k0=-5.0))
    with pytest.raises(ComparisonRefusedError, match="maximum magnitude is required"):
        cc.check_law(fit, REGION, RULE, PLAN.horizon)
    bounded = replace(RULE, maximum_magnitude=7.0)
    assert cc.check_law(fit, REGION, bounded, PLAN.horizon)["branching_ratio"] < 1.0
    with pytest.raises(ComparisonRefusedError, match="below the smallest target"):
        cc.check_law(fit, REGION, replace(RULE, maximum_magnitude=3.2), PLAN.horizon)


@pytest.mark.parametrize("ceiling", [math.nan, math.inf, 0.0, -1.0])
def test_a_ceiling_has_to_be_a_number(ceiling: float) -> None:
    with pytest.raises(ComparisonRefusedError, match="must be a declared positive number"):
        replace(RULE, max_branching_ratio=ceiling)


def test_every_law_is_checked_before_any_window_is_issued(
    catalog: Catalog, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(pair, "issue", lambda *_a, **_k: pytest.fail("a window was issued"))
    yearly = replace(PLAN, refit="yearly", fit_cutoff=ORIGIN + timedelta(days=300))
    assert len(yearly.cutoffs()) == 2
    good = {**_arm(yearly, incomplete=False)}
    late = yearly.cutoffs()[1]
    model = yearly.model(incomplete=False)
    base = true_fit(model.model_id, model.model_version, REGION, late)
    model.load_fit(base.model_copy(update={"converged": False}), REGION)
    arm = {**good, late: model}
    with pytest.raises(ComparisonRefusedError, match="did not converge"):
        pair.compare(catalog, REGION, yearly, arm, arm)
    with pytest.raises(ComparisonRefusedError, match="no fit at the cutoff"):
        pair.compare(catalog, REGION, yearly, good, good)


def test_an_arm_bounded_in_the_forecast_only_is_refused(catalog: Catalog) -> None:
    """``MizrahiETAS(m_max=...)`` is fitted without a maximum: neither arm may be such a model."""
    bounded = replace(PLAN, counts=replace(RULE, maximum_magnitude=7.0))

    def half(*, incomplete: bool) -> pair.Fitted:
        law = s.SYNTHETIC_STAI if incomplete else None
        model = MizrahiETAS(auxiliary_years=0.16, m_max=7.0, incompleteness=law)
        model.load_fit(true_fit(model.model_id, model.model_version, REGION, ISSUE), REGION)
        return {ISSUE: model}

    both = half(incomplete=True), half(incomplete=False)
    with pytest.raises(ComparisonRefusedError, match=r"none in its fit, declared 7\.0"):
        pair.compare(catalog, REGION, bounded, *both)
    # the unbounded ETAS-I still refuses a maximum by itself, wherever Mc(t) was raised
    history = MizrahiETAS.training_slice(catalog, REGION, ISSUE, s.MC)
    with pytest.raises(ValueError, match="m_max"):
        both[0][ISSUE].issuance_state(history, ISSUE)


def test_smoothed_parents_are_used_or_refused_but_never_ignored() -> None:
    smoothed = replace(RULE, background_parents="smoothed")
    if "background_parents" in CalculatedCounts.__dataclass_fields__:
        assert vars(smoothed.settings())["background_parents"] == "smoothed"
    else:
        with pytest.raises(ComparisonRefusedError, match="ADR-0087"):
            smoothed.settings()
    with pytest.raises(ComparisonRefusedError):
        replace(RULE, background_parents="somewhere").settings()


@pytest.fixture(scope="module")
def grid(catalog: Catalog) -> ForecastGrid:
    history = pair.history_for(catalog, ISSUE, s.MC)
    return cc.issue(_arm(incomplete=False)[ISSUE], history, ISSUE, PLAN.horizon, RULE)


def test_grids_on_other_cells_windows_or_cutoffs_are_not_compared(grid: ForecastGrid) -> None:
    cc.refuse_mismatched(grid, grid)
    moved = tuple((lon + 0.5, lat) for lon, lat in grid.cell_origins)
    for change in (
        {"cell_origins": moved},
        {"fit_cutoff": grid.fit_cutoff - timedelta(days=1)},
        {"issue_time": grid.issue_time + timedelta(days=1)},
        {"horizon": timedelta(days=7)},
        {"magnitude_bin_width": 0.2},
    ):
        with pytest.raises(ComparisonRefusedError, match=next(iter(change))):
            cc.refuse_mismatched(grid, grid.model_copy(update=change))


def test_a_simulated_grid_is_refused_where_a_calculated_one_was_asked_for(
    grid: ForecastGrid, catalog: Catalog, monkeypatch: pytest.MonkeyPatch
) -> None:
    history = pair.history_for(catalog, ISSUE, s.MC)
    model = _arm(incomplete=False)[ISSUE]
    simulated = grid.model_copy(update={"n_simulations": 100})
    monkeypatch.setattr(MizrahiETAS, "forecast", lambda *_a, **_k: simulated)
    with pytest.raises(ComparisonRefusedError, match="was simulated"):
        cc.issue(model, history, ISSUE, PLAN.horizon, RULE)
    with pytest.raises(ComparisonRefusedError, match="maximum magnitude"):
        cc.issue(model, history, ISSUE, PLAN.horizon, replace(RULE, maximum_magnitude=8.0))


def test_a_grid_made_with_other_parents_than_declared_is_refused(
    grid: ForecastGrid, catalog: Catalog, monkeypatch: pytest.MonkeyPatch
) -> None:
    tagged = grid.model_copy(update={"model_version": f"{grid.model_version}+smoothed-parents"})
    monkeypatch.setattr(MizrahiETAS, "forecast", lambda *_a, **_k: tagged)
    history = pair.history_for(catalog, ISSUE, s.MC)
    with pytest.raises(ComparisonRefusedError, match="uniform parents"):
        cc.issue(_arm(incomplete=False)[ISSUE], history, ISSUE, PLAN.horizon, RULE)


def test_arms_fitted_to_different_events_or_alike_only_in_name_are_refused(
    catalog: Catalog,
) -> None:
    for changed in ({"training_catalog_hash": "another"}, {"mc": 3.1}):
        with pytest.raises(ComparisonRefusedError, match="not comparable"):
            pair.compare(
                catalog, REGION, PLAN, _arm(incomplete=True, **changed), _arm(incomplete=False)
            )


def test_a_catalogue_that_ends_before_the_schedule_is_refused(catalog: Catalog) -> None:
    longer = replace(PLAN, n_windows=4)
    with pytest.raises(ComparisonRefusedError, match="the catalogue reaches"):
        pair.compare(catalog, REGION, longer, _arm(incomplete=True), _arm(incomplete=False))

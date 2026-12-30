"""The replay with calculated counts, end to end on SYNTHETIC catalogues, and its refusals.

The simulated replay is what every registration up to 2026-12-30 states. It stays the default, and
``test_a_plan_without_a_count_rule_simulates_exactly_as_before`` holds it to that on the windows of
``test_replay.py``, which belong to no experiment.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import yaml
from typer.testing import CliRunner

from rupture.adapters.forecasting.etas_mizrahi import MizrahiETAS
from rupture.cli import app
from rupture.domain import Catalog, Event, FitResult, ForecastGrid, Region, VintagePolicy
from rupture.domain.preregistration import RateRun
from rupture.pipelines import replay_experiments as experiments
from rupture.pipelines import synthetic_etas as s
from rupture.pipelines.calculated_comparison import ComparisonRefusedError, CountRule
from rupture.pipelines.replay import (
    SERIES,
    ReplayPlan,
    describe_replay,
    log_rates,
    run_replay,
    summarise,
)
from rupture.pipelines.replay_experiments import SEQUENCES, inputs_for, plan_for
from rupture.preregistration.check import RegistrationRefusedError, require_passing
from rupture.validation.prereg import run as prereg_gate
from rupture.validation.result import GateStatus
from tests.unit.pipelines.synthetic_catalogue import (
    ORIGIN,
    synthetic_catalog,
    synthetic_region,
    true_fit,
)
from tests.unit.preregistration.test_gate import _commit, _init_repo, _run_git
from tests.unit.vintage.test_replay import PLAN as SIMULATED
from tests.unit.vintage.test_replay import ROOT, NothingIsEverRevised

RULE = CountRule("uniform", None, max_branching_ratio=1.0, max_horizon_branching_ratio=1.0)
CUTOFF = ORIGIN + timedelta(days=300)
PLAN = ReplayPlan(
    fit_cutoff=CUTOFF,
    first_issue=ORIGIN + timedelta(days=310),
    horizon=timedelta(days=20),
    n_windows=2,
    mc=s.MC,
    auxiliary_years=0.16,
    n_simulations=None,
    seeds=(),
    evaluation_simulations=None,
    counts=RULE,
)
REGION = synthetic_region()


def unchanged(event: Event) -> Event:
    return event


class PublishedLateAndSmaller(NothingIsEverRevised):
    """Every fifth event is published 15 days late, and the rest read 0.1 lower for 15 days."""

    def available_as_of(self, instant: datetime, *, policy: VintagePolicy) -> Catalog:
        held = super().available_as_of(instant, policy=policy)
        events = []
        for e in held.events:
            recent = instant - e.origin_time < timedelta(days=15)
            if recent and int(e.source_event_id) % 5 == 0:
                continue
            lower = {"mw": round((e.mw or 0.0) - 0.1, 1)}
            events.append(e.model_copy(update=lower) if recent and (e.mw or 0.0) > s.MC else e)
        return held.model_copy(update={"events": tuple(events)})


@pytest.fixture(scope="module")
def catalog() -> Catalog:
    return synthetic_catalog(5, 360.0)


@pytest.fixture(scope="module")
def known_parameters() -> Any:
    """Both arms take the declared parameters instead of an inversion, which other tests run."""

    def fit(
        self: MizrahiETAS, _catalog: Catalog, region: Region, cutoff: datetime, *, mc: float
    ) -> FitResult:
        assert mc == s.MC
        result = true_fit(self.model_id, self.model_version, region, cutoff)
        self.load_fit(result, region)
        return result

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(MizrahiETAS, "fit", fit)
        yield


@pytest.fixture(scope="module")
def unrevised(catalog: Catalog, known_parameters: None) -> dict[str, Any]:
    return run_replay(catalog, NothingIsEverRevised(catalog), REGION, PLAN, unchanged)


@pytest.fixture(scope="module")
def revised(catalog: Catalog, known_parameters: None) -> dict[str, Any]:
    return run_replay(catalog, PublishedLateAndSmaller(catalog), REGION, PLAN, unchanged)


# ------------------------------------------------------------------ the default is unchanged
def test_a_plan_without_a_count_rule_simulates_exactly_as_before(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Every call to the model, and every number made from its grids, against 1.2.0's own rule."""
    original = MizrahiETAS.forecast
    calls: list[dict[str, Any]] = []
    grids: list[ForecastGrid] = []

    def recorded(self: MizrahiETAS, *args: Any, **kwargs: Any) -> ForecastGrid:
        grid = original(self, *args, **kwargs)
        calls.append(kwargs)
        grids.append(grid)
        return grid

    monkeypatch.setattr(MizrahiETAS, "forecast", recorded)
    final, source, region, convert = inputs_for(ROOT, SEQUENCES["turkiye"])
    result = run_replay(final, source, region, SIMULATED, convert)
    assert calls == [{"n_simulations": 5, "seed": seed} for seed in (1, 2)] * 3
    window = result["windows"][0]
    targets = (
        final.earthquakes()
        .between(SIMULATED.first_issue, SIMULATED.first_issue + SIMULATED.horizon)
        .at_least(region.target_min_magnitude)
    )
    arms = {"final": grids[:2], "as_of": grids[2:4], "published_only": grids[4:]}
    for name, pair in arms.items():
        assert window["expected"][name] == float(np.mean([g.counts().sum() for g in pair]))
    pooling = window["delta"]["pooling"]
    for key, name in (("log_rates", "final"), ("benchmark_log_rates", "as_of")):
        assert pooling[key] == list(np.mean([log_rates(g, targets) for g in arms[name]], axis=0))
    assert result["counts"]["method"] == "simulated"
    assert result["counts"]["seeds"] == [1, 2]
    assert summarise(result, n_resamples=20)["simulation_noise"]["standard_deviation"] is not None


def test_the_plan_of_an_existing_registration_is_the_one_it_always_had() -> None:
    """The closed registrations hold no ``rate_run`` block, and without one nothing changes."""
    for experiment in experiments.CLOSED:
        assert require_passing(ROOT, experiment).record.rate_run is None
    for sequence in SEQUENCES.values():
        plan = plan_for(sequence)
        assert (plan.counts, plan.n_simulations, plan.seeds) == (None, 200, tuple(range(23, 33)))
        assert plan.evaluation_simulations == 500
        assert "counts" not in plan.record()


# ------------------------------------------------------------------ calculated
def test_without_revisions_the_calculated_delta_is_exactly_zero(unrevised: dict[str, Any]) -> None:
    out = describe_replay(unrevised, judging_rule=None)
    assert out["delta"]["total"]["target_events"] > 0
    assert out["delta"]["total"]["nats"] == 0.0
    assert all(w["identical"] and w["nats"] == 0.0 for w in out["delta"]["windows"])
    # the skill series compares with a uniform process, so zero is not built into the arithmetic
    assert out["final_skill"]["total"]["nats"] != 0.0


def test_late_and_revised_records_move_the_delta_and_the_parts_add_up(
    revised: dict[str, Any],
) -> None:
    out = describe_replay(revised, judging_rule="to be read by the owner")
    parts = [
        out[name]["total"]["nats"] for name in ("missing_events_delta", "revised_values_delta")
    ]
    assert min(abs(p) for p in parts) > 0.0
    assert sum(parts) == pytest.approx(out["delta"]["total"]["nats"])
    for name in SERIES:
        assert out[name]["interval"] is out[name]["p_value"] is out[name]["verdict"] is None
        assert out[name]["judging_rule"] == "to be read by the owner"
    assert out["simulation_noise"]["applicable"] is False
    json.dumps(revised, allow_nan=False)


def test_a_calculated_replay_repeats_to_the_last_bit_and_says_how_it_was_made(
    revised: dict[str, Any], catalog: Catalog, known_parameters: None
) -> None:
    np.random.seed(1)
    before = np.random.get_state()[1].copy()  # type: ignore[index,union-attr]
    again = run_replay(catalog, PublishedLateAndSmaller(catalog), REGION, PLAN, unchanged)
    assert (np.random.get_state()[1] == before).all()  # type: ignore[index]
    assert again["windows"] == revised["windows"]
    assert again["counts"]["method"] == "calculated"
    assert again["counts"]["background_parents"] == "uniform"
    assert again["counts"]["maximum_magnitude"] == "unbounded"
    window = again["windows"][0]
    assert "tests" not in window
    assert "delta_nats_by_seed" not in window
    assert all("seed=None" in notes for notes in window["calculation"].values())
    record = PLAN.record()
    assert not {"seeds", "n_simulations", "evaluation_simulations"} & record.keys()
    assert record["counts"] == again["counts"]


def test_a_calculated_replay_reads_nothing_from_the_issue_time_on(
    revised: dict[str, Any], catalog: Catalog, known_parameters: None
) -> None:
    kept = tuple(e for e in catalog.events if e.origin_time < PLAN.first_issue)
    past_only = catalog.model_copy(update={"events": kept})
    one = replace(PLAN, n_windows=1)
    out = run_replay(past_only, PublishedLateAndSmaller(past_only), REGION, one, unchanged)
    assert out["windows"][0]["expected"] == revised["windows"][0]["expected"]
    assert out["windows"][0]["calculation"] == revised["windows"][0]["calculation"]


def test_a_calculated_replay_is_never_judged(revised: dict[str, Any]) -> None:
    with pytest.raises(ComparisonRefusedError, match="described, not judged"):
        summarise(revised)


def test_a_plan_states_seeds_if_and_only_if_it_simulates() -> None:
    for change in ({"seeds": (1,)}, {"n_simulations": 5}, {"evaluation_simulations": 20}):
        with pytest.raises(ValueError, match="draws nothing"):
            replace(PLAN, **change)
    for change in ({"seeds": ()}, {"n_simulations": None}):
        with pytest.raises(ValueError, match="simulated plan"):
            replace(SIMULATED, **change)


def test_a_law_above_its_ceiling_stops_the_replay_before_any_window(
    catalog: Catalog, known_parameters: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(MizrahiETAS, "forecast", lambda *_a, **_k: pytest.fail("issued a window"))
    strict = replace(PLAN, counts=replace(RULE, max_branching_ratio=0.5))
    with pytest.raises(ComparisonRefusedError, match=r"not below the declared ceiling 0\.5"):
        run_replay(catalog, NothingIsEverRevised(catalog), REGION, strict, unchanged)


# ------------------------------------------------------------------ the registration
def _run(name: str, **changed: Any) -> RateRun:
    plan = plan_for(SEQUENCES[name])
    fields: dict[str, Any] = {
        "model_id": "etas-mizrahi",
        "reference_model_id": "etas-mizrahi",
        "fit_cutoff": plan.fit_cutoff,
        "refit": "none",
        "first_issue": plan.first_issue,
        "n_windows": plan.n_windows,
        "mc": plan.mc,
        "auxiliary_years": plan.auxiliary_years,
        "catalog_event_hash": None,
        "catalog_content_hash": None,
        "mc_t_offset": None,
        "mc_t_decay": None,
        "count_method": "calculated",
        "background_parents": "uniform",
        "maximum_magnitude": "unbounded",
        "max_branching_ratio": 1.0,
        "max_horizon_branching_ratio": 1.0,
        "judging_rule": "a test's words",
    }
    return RateRun.model_validate({**fields, **changed})


@pytest.fixture
def registered() -> Callable[..., Any]:
    """A closed registration with a block added in memory. Nothing is written or registered."""

    def make(name: str, run: RateRun | None) -> Any:
        passed = require_passing(ROOT, f"vintage-replay-etas-{name}-1d")
        update = {
            "experiment_id": f"vintage-replay-etas-{name}-after-1d",
            "as_of": plan_for(SEQUENCES[name]).first_issue,
            "rate_run": run,
        }
        return replace(passed, record=passed.record.model_copy(update=update))

    return make


def test_the_replacements_are_calculated_by_the_registered_rule_or_refused(
    registered: Callable[..., Any],
) -> None:
    region = experiments.region_for(ROOT, SEQUENCES["nepal"])
    run = _run("nepal")
    plan = plan_for(SEQUENCES["nepal"], run)
    assert plan.counts == CountRule("uniform", None, 1.0, 1.0)
    assert (plan.n_simulations, plan.seeds, plan.evaluation_simulations) == (None, (), None)
    experiments.refuse_unless_registered(registered("nepal", run), region, plan)

    with pytest.raises(RegistrationRefusedError, match="not simulated instead"):
        experiments.refuse_unless_registered(
            registered("nepal", None), region, plan_for(SEQUENCES["nepal"])
        )
    for change in ({"mc": 4.5}, {"n_windows": 30}, {"refit": "yearly"}, {"auxiliary_years": 1.0}):
        with pytest.raises(RegistrationRefusedError, match=next(iter(change))):
            experiments.refuse_unless_registered(
                registered("nepal", _run("nepal", **change)), region, plan
            )


def test_a_calculated_report_carries_its_block_plan_and_description(
    registered: Callable[..., Any],
    unrevised: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The runner is replaced by a finished SYNTHETIC run, so no real window is scored."""
    monkeypatch.setattr(experiments, "run_replay", lambda *_a, **_k: unrevised)
    monkeypatch.setattr(experiments, "git", lambda *_a: "a-commit")
    run = _run("nepal")
    payload = experiments.score(ROOT, registered("nepal", run))
    assert payload["rate_run"] == run.model_dump(mode="json")
    assert payload["plan"]["counts"]["maximum_magnitude"] == "unbounded"
    for clock in payload["clocks"].values():
        assert clock["summary"]["delta"]["judging_rule"] == "a test's words"
        assert "outcome" not in clock["summary"]
        assert "family_wise" not in clock["summary"]
    json.dumps(payload, allow_nan=False)


def test_the_replay_report_must_carry_the_registered_block(tmp_path: Path) -> None:
    from rupture.preregistration.check import check_registration  # noqa: PLC0415
    from rupture.validation.prereg import _replay_problem  # noqa: PLC0415

    name = "vintage-replay-etas-nepal-30d"
    check = check_registration(ROOT, ROOT / "experiments" / name / "preregistration.yaml")
    assert check.record is not None
    run = _run("nepal")
    declared = replace(check, record=check.record.model_copy(update={"rate_run": run}))
    payload = json.loads((ROOT / "reports" / "replay" / f"{name}.json").read_text(encoding="utf-8"))
    path = tmp_path / f"{name}.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    assert "registered rate_run" in (_replay_problem(path, declared) or "")
    named = {**payload, "rate_run": run.model_dump(mode="json")}
    path.write_text(json.dumps(named), encoding="utf-8")
    assert "with method None" in (_replay_problem(path, declared) or "")
    made = {"method": "calculated", "background_parents": "uniform"}
    for largest, problem in (("unbounded", None), (9.0, "maximum_magnitude 9.0")):
        counts = {**made, "maximum_magnitude": largest}
        path.write_text(json.dumps({**named, "counts": counts}), encoding="utf-8")
        found = _replay_problem(path, declared)
        assert (found is None) if problem is None else (problem in (found or ""))


@pytest.mark.parametrize("ceiling", [1.0, 0.5])
def test_the_command_runs_a_committed_registration_or_writes_nothing(
    ceiling: float,
    tmp_path: Path,
    catalog: Catalog,
    known_parameters: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """From a registration committed in its own repository to a report the gate accepts."""
    name = "vintage-replay-etas-synthetic-after-1d"
    one = replace(PLAN, n_windows=1)
    record = require_passing(ROOT, "vintage-replay-etas-nepal-1d").record.model_dump(mode="json")
    run = _run("nepal").model_dump(mode="json") | {
        "fit_cutoff": one.fit_cutoff.isoformat(),
        "first_issue": one.first_issue.isoformat(),
        "n_windows": 1,
        "mc": one.mc,
        "auxiliary_years": one.auxiliary_years,
        "max_branching_ratio": ceiling,
    }
    record |= {
        "experiment_id": name,
        "region_id": REGION.id,
        "magnitude_min": REGION.target_min_magnitude,
        "horizon": "20d",
        "lead_time": "20d",
        "as_of": one.first_issue.isoformat(),
        "test_data_paths": ["data.txt"],
        "rate_run": run,
    }
    _init_repo(tmp_path)
    (tmp_path / "data.txt").write_text("SYNTHETIC", encoding="utf-8")
    folder = tmp_path / "experiments" / name
    folder.mkdir(parents=True)
    (folder / "preregistration.yaml").write_text(yaml.safe_dump(record), encoding="utf-8")
    _run_git(tmp_path, "add", ".")
    _commit(tmp_path, "register")

    monkeypatch.setattr(experiments, "EXPERIMENTS", {name: "synthetic"})
    monkeypatch.setattr(experiments, "SEQUENCES", {"synthetic": SEQUENCES["nepal"]})
    monkeypatch.setattr(experiments, "INPUT_PATHS", ("data.txt",))
    monkeypatch.setattr(experiments, "region_for", lambda *_a: REGION)
    monkeypatch.setattr(experiments, "require_recorded_cut", lambda *_a: None)
    monkeypatch.setattr(experiments, "input_files", lambda *_a: [tmp_path / "data.txt"])
    monkeypatch.setattr(
        experiments, "plan_for", lambda _s, run: replace(one, counts=CountRule.declared(run))
    )
    monkeypatch.setattr(
        experiments,
        "inputs_for",
        lambda *_a: (catalog, NothingIsEverRevised(catalog), REGION, unchanged),
    )
    command = ["evaluate", "replay", "--experiment", name, "--root", str(tmp_path)]
    done = CliRunner().invoke(app, command)
    report = tmp_path / "reports" / "replay" / f"{name}.json"
    if ceiling < 0.55:
        assert done.exit_code == 1
        assert "Nothing was written" in done.output
        assert not report.exists()
        return
    assert done.exit_code == 0, done.output
    assert "not judged" in done.output
    assert prereg_gate(tmp_path).status is GateStatus.PASSED

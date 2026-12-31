"""What the recipe comparison refuses before it computes anything, and the two drafts.

SYNTHETIC catalogue and region; the drafts of the real run are only read.
"""

from __future__ import annotations

import copy
import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from rupture.domain import Catalog
from rupture.domain.preregistration import Preregistration, PrimaryMetric, RecipeRun
from rupture.pipelines import io
from rupture.pipelines import recipe_comparison as rc
from rupture.pipelines import recipe_comparison_run as run
from rupture.pipelines.baseline_recipe import RecipeRefusedError
from rupture.pipelines.calculated_comparison import (
    ComparisonRefusedError,
    CountRule,
    catalogue_content_hash,
    window_problems,
)
from rupture.preregistration.check import (
    FROZEN_WITHOUT_A_METRIC,
    RegistrationRefusedError,
    metric_problems,
)
from rupture.preregistration.load import parse_preregistration_yaml
from rupture.validation.prereg import run as prereg_gate
from rupture.validation.result import GateStatus
from tests.unit.pipelines import synthetic_recipes as world
from tests.unit.preregistration.test_gate import _commit, _run_git

ROOT = Path(__file__).resolve().parents[3]
DRAFTS = ROOT / "experiments" / "_drafts" / "era-aligned-v2"
DRAFT_REGIONS = dict(run.EXPERIMENTS)  # before a test replaces it


@pytest.fixture(scope="module")
def events() -> Catalog:
    return world.catalog()


@pytest.fixture
def root(
    tmp_path: Path, recipe_repository: Path, events: Catalog, monkeypatch: pytest.MonkeyPatch
) -> Path:
    folder = tmp_path / "repo"
    shutil.copytree(recipe_repository, folder)
    world.configure(monkeypatch, events, folder)
    return folder


@pytest.fixture
def record(root: Path, events: Catalog) -> dict[str, Any]:
    return world.registration(events, root)


def _register(root: Path, record: dict[str, Any]) -> Path:
    result = world.write_registration(root, record)
    _run_git(root, "add", ".")
    _commit(root, "register")
    return result


def _change(record: dict[str, Any], where: str, value: Any) -> dict[str, Any]:
    out = copy.deepcopy(record)
    at: Any = out
    *path, last = (int(k) if k.isdigit() else k for k in where.split("/"))
    for key in path:
        at = at[key]
    if value is ...:
        del at[last]
    else:
        at[last] = value
    return out


def _run(root: Path, tmp: Path) -> Path:
    return run.run_comparison(
        root, world.EXPERIMENT, catalogs_dir=tmp / "catalogs", work_dir=tmp / "work"
    )


# ------------------------------------------------------------------ the registration
def test_an_experiment_without_a_committed_registration_is_refused(
    root: Path, record: dict[str, Any], tmp_path: Path
) -> None:
    with pytest.raises(ComparisonRefusedError, match="unknown experiment"):
        run.check_ready(root, "something-else")
    with pytest.raises(RegistrationRefusedError, match="no pre-registration"):
        run.check_ready(root, world.EXPERIMENT)
    result = world.write_registration(root, record)
    with pytest.raises(RegistrationRefusedError, match="add-commit"):
        _run(root, tmp_path)
    _run_git(root, "add", ".")
    _commit(root, "register")
    assert run.check_ready(root, world.EXPERIMENT).run.background_parents == "uniform"
    world.write_registration(root, _change(record, "recipe_run/judging_rule", "another rule"))
    with pytest.raises(RegistrationRefusedError, match="differs from the file registered"):
        run.check_ready(root, world.EXPERIMENT)
    assert not result.exists()
    assert not (tmp_path / "work").exists()


BLOCK = "recipe_run"
ARM = f"{BLOCK}/parts/0/arms"


@pytest.mark.parametrize(
    ("where", "value", "reason"),
    [
        (BLOCK, ..., "no primary_metric"),
        ("magnitude_min", 4.65, "minimum magnitude"),
        ("magnitude_max", 8.0, "maximum magnitude of 8.0"),
        ("horizon", "7d", "horizon"),
        ("lead_time", "1d", "lead time"),
        ("region_id", "elsewhere", "region"),
        ("as_of", "2012-06-01T00:00:00+00:00", "after the registered as_of"),
        (f"{BLOCK}/catalog_event_hash", "0" * 64, "catalog_event_hash"),
        (f"{BLOCK}/parts/0/name", "P9", "parts[0].name"),
        (f"{BLOCK}/parts/0/fit_cutoff", "2011-06-01T00:00:00Z", "parts[0].fit_cutoff"),
        (f"{BLOCK}/parts/0/first_issue", "2012-01-01T00:00:00Z", "parts[0].first_issue"),
        (f"{BLOCK}/parts/0/n_windows", 1, "parts[0].n_windows"),
        (f"{BLOCK}/parts/0/pairs", [["v1", "v2"]], "parts[0].pairs"),
        (f"{BLOCK}/parts", ..., "parts"),
        (f"{ARM}/0/recipe", "era-aligned-v1", "arms[0].recipe"),
        (f"{ARM}/1/model_id", "etas-mizrahi", "arms[1].model_id"),
        (f"{ARM}/1/mc", 4.5, "arms[1].mc"),
        (f"{ARM}/1/era_start", None, "arms[1].era_start"),
        (f"{ARM}/3/mc_shift", 0.2, "no version 1 arm at the same Mc"),
        (f"{ARM}/1/recipe_hash", "0" * 64, "arms[1].recipe_hash"),
        (f"{ARM}/2/parameter_snapshot_hash", "0" * 64, "arms[2].parameter_snapshot_hash"),
        (f"{BLOCK}/tails/0/maximum_magnitude", 4.0, "maximum magnitude 4.0"),
        (f"{BLOCK}/tails/0/maximum_magnitude", 8.05, "maximum magnitude 8.05"),
        (f"{BLOCK}/numerics/count_rtol", 1e-3, "numerics.count_rtol"),
        (f"{BLOCK}/numerics/nodes_per_efold", 12, "numerics.nodes_per_efold"),
        (f"{BLOCK}/numerics/log_variance_step", 0.5, "numerics.log_variance_step"),
        (f"{BLOCK}/numerics/talbot_nodes", 16, "numerics.talbot_nodes"),
        (f"{BLOCK}/numerics/variance_max_km2", 1e9, "numerics.variance_max_km2"),
        (f"{BLOCK}/numerics/strips_per_cell", 8, "numerics.strips_per_cell"),
        (f"{BLOCK}/numerics/parent_boxes_per_cell", 2, "numerics.parent_boxes_per_cell"),
        (f"{BLOCK}/numerics/map_jitter_deg", 0.2, "numerics.map_jitter_deg"),
        (f"{BLOCK}/numerics/em_tolerance", 0.01, "numerics.em_tolerance"),
        (f"{BLOCK}/numerics/em_max_iterations", 50, "numerics.em_max_iterations"),
    ],
)
def test_a_field_that_is_not_what_runs_is_refused(  # noqa: PLR0917
    root: Path, record: dict[str, Any], tmp_path: Path, where: str, value: Any, reason: str
) -> None:
    result = world.write_registration(root, _change(record, where, value))
    _run_git(root, "add", ".")
    _commit(root, "register")
    with pytest.raises((ComparisonRefusedError, RegistrationRefusedError), match=re.escape(reason)):
        _run(root, tmp_path)
    assert not result.exists()
    assert not (tmp_path / "work").exists(), "nothing may be computed for a refused run"


def test_a_named_metric_does_not_stand_in_for_the_block(root: Path, record: dict[str, Any]) -> None:
    """Such a registration is valid, and does not say how to run this comparison."""
    named = _change(record, BLOCK, ...) | {"primary_metric": "information_gain_per_event"}
    _register(root, named)
    assert prereg_gate(root).status is GateStatus.PASSED
    with pytest.raises(ComparisonRefusedError, match="no recipe_run block"):
        run.check_ready(root, world.EXPERIMENT)


def _fields(value: Any, where: str = "") -> list[str]:
    if isinstance(value, dict):
        return [f"{where}/{k}" for k in value] + [
            line for k, v in value.items() for line in _fields(v, f"{where}/{k}")
        ]
    if isinstance(value, list) and value and isinstance(value[0], dict):
        return _fields(value[0], f"{where}/0")
    return []


def test_no_field_of_the_block_has_a_default(record: dict[str, Any]) -> None:
    fields = _fields(record[BLOCK])
    assert len(fields) > 35
    for name in ("background_parents", "max_processor_hours", "judging_rule"):
        assert f"/{name}" in fields
    for where in fields:
        with pytest.raises(ValidationError, match=where.rsplit("/", maxsplit=1)[-1]):
            RecipeRun.model_validate(_change(record[BLOCK], where.strip("/"), ...))
    assert RecipeRun.model_validate(record[BLOCK])


@pytest.mark.parametrize(
    ("where", "value", "reason"),
    [
        (f"{BLOCK}/count_method", "simulated", "count_method"),
        (f"{BLOCK}/background_parents", "map", "background_parents"),
        (f"{BLOCK}/background_parents", "<<OWNER: choose>>", "background_parents"),
        (f"{BLOCK}/judging_rule", "<<OWNER: choose>>", "open choice"),
        (f"{BLOCK}/tails/0/max_branching_ratio", float("nan"), "max_branching_ratio"),
        (f"{BLOCK}/tails/0/max_branching_ratio", float("inf"), "max_branching_ratio"),
        (f"{BLOCK}/tails/1/maximum_magnitude", 8.0, "listed twice"),
        (f"{BLOCK}/tails/0/maximum_magnitude", float("nan"), "maximum_magnitude"),
        (f"{BLOCK}/parts/0/refit", "yearly", "refit"),
        (f"{BLOCK}/parts/0/first_issue", "2010-01-01T00:00:00Z", "before the fit cutoff"),
        (f"{BLOCK}/parts/0/pairs", [["v2", "v9"]], "two different arms"),
        (f"{BLOCK}/parts/0/arms/1/name", "v2", "listed twice"),
        (f"{BLOCK}/max_processor_hours", 0.0, "max_processor_hours"),
        ("arm", "simulated_catalogues", "recipe_run needs arm rate_forecast"),
    ],
)
def test_a_block_that_cannot_be_run_is_not_a_registration(
    record: dict[str, Any], where: str, value: Any, reason: str
) -> None:
    with pytest.raises(ValueError, match=reason):
        parse_preregistration_yaml(yaml.safe_dump(_change(record, where, value)))


# ------------------------------------------------------------------ code, fits and catalogue
def test_uncommitted_code_and_ignored_fits_are_refused(
    root: Path, record: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    _register(root, record)
    run.check_ready(root, world.EXPERIMENT)
    (root / "src" / "kept").write_text("changed", encoding="utf-8")
    with pytest.raises(ComparisonRefusedError, match="uncommitted inputs"):
        run.check_ready(root, world.EXPERIMENT)
    (root / "src" / "kept").write_text("", encoding="utf-8")
    monkeypatch.undo()
    monkeypatch.setattr(run, "EXPERIMENTS", {world.EXPERIMENT: world.region().id})
    assert not run._runs_from(root)
    assert run._runs_from(ROOT)


def test_a_fit_git_does_not_hold_is_refused(root: Path, record: dict[str, Any]) -> None:
    """``git status`` says nothing about an ignored file, so the runner asks git for the bytes."""
    (root / ".gitignore").write_text("baselines/\n", encoding="utf-8")
    _run_git(root, "rm", "-r", "-q", "--cached", "baselines")
    _register(root, record)
    with pytest.raises(ComparisonRefusedError, match="is not the file in git"):
        run.check_ready(root, world.EXPERIMENT)


def test_a_missing_fit_is_refused(root: Path, record: dict[str, Any]) -> None:
    _register(root, record)
    next((root / "baselines").rglob("fit_result.json")).unlink()
    with pytest.raises(ComparisonRefusedError, match="is missing"):
        run.check_ready(root, world.EXPERIMENT)


def test_other_code_than_the_repositorys_is_refused(
    root: Path, record: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    _register(root, record)
    monkeypatch.setattr(run, "_runs_from", lambda _root: False)
    with pytest.raises(ComparisonRefusedError, match="the code that would run is not the one in"):
        run.check_ready(root, world.EXPERIMENT)


def test_an_existing_result_is_never_overwritten(root: Path, record: dict[str, Any]) -> None:
    result = _register(root, record)
    result.write_text("{}", encoding="utf-8")
    with pytest.raises(ComparisonRefusedError, match="never overwritten"):
        run.check_ready(root, world.EXPERIMENT)


def test_synthetic_another_catalogue_is_refused(
    root: Path, record: dict[str, Any], events: Catalog, tmp_path: Path
) -> None:
    result = _register(root, record)
    folder = tmp_path / "catalogs" / world.region().id
    louder = tuple(e.model_copy(update={"mw": (e.mw or 0.0) + 0.1}) for e in events.events)
    revised = events.model_copy(update={"events": louder})
    assert revised.event_hash() == events.event_hash()
    for other in (events.model_copy(update={"events": events.events[:-1]}), revised):
        io.save_catalog(other, folder)
        with pytest.raises(ComparisonRefusedError, match="G1"):
            _run(root, tmp_path)
    assert not result.exists()


def test_synthetic_a_catalogue_that_ends_early_is_refused(
    root: Path, record: dict[str, Any], events: Catalog, tmp_path: Path
) -> None:
    _register(root, record)
    assert events.bounds is not None
    short = events.bounds.model_copy(update={"end_time": world.LATE})
    world.save_catalog(events.model_copy(update={"bounds": short}), tmp_path / "catalogs")
    with pytest.raises(ComparisonRefusedError, match="ends before the last window"):
        _run(root, tmp_path)


def test_synthetic_a_recipe_the_catalogue_does_not_give_is_refused(
    root: Path, record: dict[str, Any], events: Catalog, tmp_path: Path
) -> None:
    """Version 2's hash cannot be compared before the catalogue is open, so it is compared then."""
    result = _register(root, _change(record, f"{ARM}/2/recipe_hash", "0" * 64))
    world.save_catalog(events, tmp_path / "catalogs")
    with pytest.raises(ComparisonRefusedError, match="not the registered recipe: recipe_hash"):
        _run(root, tmp_path)
    assert not result.exists()


def test_synthetic_a_committed_fit_of_another_recipe_or_catalogue_is_refused(
    root: Path, record: dict[str, Any], events: Catalog
) -> None:
    _register(root, record)
    ready = run.check_ready(root, world.EXPERIMENT)
    arm, cutoff = ready.run.parts[0].arms[1], ready.run.parts[0].fit_cutoff
    path = rc.committed_fit(root / "baselines", ready.region.id, cutoff, arm.recipe, 0.0)
    assert rc.read_committed(path, arm, events, ready.region).model_id == arm.model_id
    before = [e for e in events.events if e.origin_time < cutoff and (e.mw or 0) > 4.5]
    fewer = events.model_copy(update={"events": tuple(e for e in events.events if e != before[5])})
    with pytest.raises(ComparisonRefusedError, match="trained on other events"):
        rc.read_committed(path, arm, fewer, ready.region)
    with pytest.raises(ComparisonRefusedError, match="made under recipe"):
        rc.read_committed(
            path, arm.model_copy(update={"recipe_hash": "0" * 64}), events, ready.region
        )
    with pytest.raises(ComparisonRefusedError, match="not the registered fit"):
        rc.read_committed(
            path, arm.model_copy(update={"parameter_snapshot_hash": "0" * 64}), events, ready.region
        )


def test_version_2_needs_a_version_1_arm_at_its_mc(root: Path, record: dict[str, Any]) -> None:
    part = RecipeRun.model_validate(record[BLOCK]).parts[0]
    assert rc.twin(part, part.arms[4]).name == "v1+0.1"
    alone = part.model_copy(update={"arms": part.arms[2:3]})
    with pytest.raises(ComparisonRefusedError, match="no version 1 arm"):
        rc.twin(alone, part.arms[2])
    assert root.exists()


# ------------------------------------------------------------------ the gate
def _named_result(root: Path) -> dict[str, Any]:
    """The part of a result that says what it was scored under."""
    ready = run.check_ready(root, world.EXPERIMENT)
    return {
        "registration": {
            "registration_commit": ready.registration.registration_commit,
            "sha256": ready.registration.sha256,
        },
        "recipe_run": ready.run.model_dump(mode="json"),
        "counts": {"method": "calculated", "background_parents": "uniform"},
    }


def test_the_gate_refuses_a_result_made_otherwise(root: Path, record: dict[str, Any]) -> None:
    result = _register(root, record)
    payload = _named_result(root)
    result.write_text(json.dumps(payload), encoding="utf-8")
    assert prereg_gate(root).status is GateStatus.PASSED
    for where, value, reason in (
        ("recipe_run/judging_rule", "another", "registered recipe_run"),
        ("counts/background_parents", "smoothed", "background_parents 'smoothed'"),
        ("counts/method", "simulated", "method 'simulated'"),
    ):
        result.write_text(json.dumps(_change(payload, where, value)), encoding="utf-8")
        gate = prereg_gate(root)
        assert gate.status is GateStatus.FAILED
        assert any(reason in f for f in gate.findings)


# ------------------------------------------------------------------ ADR-0095 on this block
@pytest.mark.parametrize(
    ("where", "value", "reason"),
    [
        (f"{BLOCK}/judging_rule", "the higher AUC", "recipe_run.judging_rule names the refused"),
        ("scoring_rule", "accuracy over cells", "scoring_rule names the refused"),
        ("failure_criterion", "RMSE above 0.3", "failure_criterion names the refused"),
        ("reference_baseline", "none", "is no baseline"),
    ],
)
def test_a_metric_that_rewards_no_skill_stops_the_run_and_the_gate(  # noqa: PLR0917
    root: Path, record: dict[str, Any], tmp_path: Path, where: str, value: str, reason: str
) -> None:
    result = _register(root, _change(record, where, value))
    with pytest.raises(RegistrationRefusedError, match=re.escape(reason)):
        _run(root, tmp_path)
    assert not result.exists()
    gate = prereg_gate(root)
    assert gate.status is GateStatus.FAILED
    assert any(reason in f for f in gate.findings)


def test_the_block_fixes_the_metric_and_nothing_else_may_name_one(record: dict[str, Any]) -> None:
    assert metric_problems(parse_preregistration_yaml(yaml.safe_dump(record))) == []
    without = yaml.safe_dump(_change(record, BLOCK, ...))
    assert any(
        "no primary_metric" in p for p in metric_problems(parse_preregistration_yaml(without))
    )
    for metric in PrimaryMetric:
        with pytest.raises(ValueError, match="leave primary_metric out"):
            parse_preregistration_yaml(yaml.safe_dump({**record, "primary_metric": metric.value}))
    assert not FROZEN_WITHOUT_A_METRIC & {world.EXPERIMENT, *DRAFT_REGIONS}


def test_a_replay_report_under_this_block_is_held_to_it(root: Path, record: dict[str, Any]) -> None:
    """No runner writes one, so it would be made by hand; ``rate_run`` refuses the same."""
    _register(root, record)
    named = _named_result(root)
    report = root / "reports" / "replay" / f"{world.EXPERIMENT}.json"
    report.parent.mkdir(parents=True)
    payload = {
        "experiment_id": world.EXPERIMENT,
        "preregistration_commit": named["registration"]["registration_commit"],
        "preregistration_sha256": named["registration"]["sha256"],
        "score": 1,
    }
    report.write_text(json.dumps(payload), encoding="utf-8")
    gate = prereg_gate(root)
    assert gate.status is GateStatus.FAILED
    assert any("registered recipe_run" in f for f in gate.findings)


def test_a_refused_metric_in_a_result_under_this_block_fails_the_gate(
    root: Path, record: dict[str, Any]
) -> None:
    result = _register(root, record)
    payload = _named_result(root)
    result.write_text(json.dumps(payload), encoding="utf-8")
    assert prereg_gate(root).status is GateStatus.PASSED
    for extra in ({"parts": {"P1": {"roc_auc": 0.97}}}, {"metric": "accuracy"}):
        result.write_text(json.dumps({**payload, **extra}), encoding="utf-8")
        gate = prereg_gate(root)
        assert gate.status is GateStatus.FAILED
        assert any("reports the refused metric" in f for f in gate.findings)


# ------------------------------------------------------------------ before registering
def test_synthetic_the_inputs_command_gives_what_the_registration_needs(
    root: Path,
    record: dict[str, Any],
    events: Catalog,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    catalogs = world.save_catalog(events, tmp_path / "catalogs")
    found = run.registration_inputs(root, world.region().id, catalogs)
    assert found["catalog_content_hash"] == record[BLOCK]["catalog_content_hash"]
    declared = {
        f"{p['name']} {a['name']}": a["recipe_hash"]
        for p in record[BLOCK]["parts"]
        for a in p["arms"]
        if a["recipe"] == rc.V2
    }
    assert {k: v["recipe_hash"] for k, v in found["version_2_recipes"].items()} == declared
    assert all(v["same_mc_and_start_as_version_1"] for v in found["version_2_recipes"].values())

    def refusing(*_args: Any, **_kwargs: Any) -> Any:
        raise RecipeRefusedError("a query floor")

    with monkeypatch.context() as patch:
        patch.setattr(run, "decide_v2", refusing)
        with pytest.raises(ComparisonRefusedError, match="a query floor"):
            run.registration_inputs(root, world.region().id, catalogs)
    world.save_catalog(events.model_copy(update={"events": events.events[1:]}), catalogs)
    with pytest.raises(ComparisonRefusedError, match="not the published one"):
        run.registration_inputs(root, world.region().id, catalogs)


OPEN = {"catalog_content_hash", "max_processor_hours", "judging_rule"}


@pytest.mark.parametrize("experiment", run.EXPERIMENTS)
def test_a_draft_is_open_where_its_readme_says_and_otherwise_what_runs(experiment: str) -> None:
    text = (DRAFTS / f"{experiment}.draft.yaml").read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="recipe_run"):
        parse_preregistration_yaml(text)
    raw = yaml.safe_load(text)
    block = raw[BLOCK]
    assert {k for k, v in block.items() if "<<" in str(v)} == OPEN | {"parts", "tails"}
    readme = (DRAFTS / "README.md").read_text(encoding="utf-8")
    assert all(f"`{name}`" in readme for name in (*OPEN, "max_branching_ratio", "recipe_hash"))
    for part in block["parts"]:
        for arm in part["arms"]:
            assert ("<<" in arm["recipe_hash"]) == (arm["recipe"] == rc.V2)
            arm["recipe_hash"] = arm["recipe_hash"] if "<<" not in arm["recipe_hash"] else "0" * 64
    for tail in block["tails"]:
        assert "<<" in tail["max_branching_ratio"]
        tail["max_branching_ratio"] = 9.0
    assert "<<OWNER" in raw["failure_criterion"]
    raw["failure_criterion"] = "a test's words"
    block |= {
        "catalog_content_hash": "0" * 64,
        "max_processor_hours": 1.0,
        "judging_rule": "a test's words",
    }
    assert "<<" not in json.dumps(raw)
    record: Preregistration = parse_preregistration_yaml(yaml.safe_dump(raw))
    assert record.recipe_run is not None
    assert metric_problems(record) == []
    assert record.recipe_run.background_parents == "smoothed"  # ADR-0096
    region_id = run.EXPERIMENTS[experiment]
    declared = record.recipe_run.model_dump(mode="json")
    assert run.differences(declared, run.fixed_run(ROOT, region_id), BLOCK) == []
    region = io.load_region(ROOT / "data" / "regions" / region_id).model_copy(
        update={"target_min_magnitude": run.TARGET_EDGES[region_id]}
    )
    assert window_problems(record, region, run.HORIZON) == []
    for part in record.recipe_run.parts:
        assert rc.issue_times(part, run.HORIZON)[-1] + run.HORIZON <= record.as_of
    assert record.experiment_id == experiment


def test_the_content_hash_is_the_shared_one(events: Catalog, record: dict[str, Any]) -> None:
    assert record[BLOCK]["catalog_content_hash"] == catalogue_content_hash(events)
    with pytest.raises(ComparisonRefusedError):
        CountRule("uniform", None, max_branching_ratio=0.0, max_horizon_branching_ratio=1.0)

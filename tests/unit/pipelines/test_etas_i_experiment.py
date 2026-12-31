"""ETAS-I against ETAS from registration to committed result, on a SYNTHETIC catalogue.

The run happens in its own git repository with its own region and registration. The drafts of the
real experiments are only read: filled in memory, they must be the runs the runners make.
"""

from __future__ import annotations

import json
import re
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import yaml
from typer.testing import CliRunner

from rupture.cli import app
from rupture.domain import Catalog
from rupture.pipelines import etas_i_comparison as pair
from rupture.pipelines import io
from rupture.pipelines import synthetic_etas as s
from rupture.pipelines.calculated_comparison import (
    ComparisonRefusedError,
    CountRule,
    catalogue_content_hash,
    refuse_other_mc,
    run_problems,
    window_problems,
)
from rupture.preregistration.check import RegistrationRefusedError
from rupture.preregistration.load import parse_preregistration_yaml
from rupture.validation.prereg import run as prereg_gate
from rupture.validation.result import GateStatus
from tests.unit.pipelines.synthetic_catalogue import (
    ORIGIN,
    synthetic_catalog,
    synthetic_event,
    synthetic_region,
)
from tests.unit.preregistration.test_gate import _commit, _init_repo, _run_git

ROOT = Path(__file__).resolve().parents[3]
DRAFTS = ROOT / "experiments" / "_drafts" / "needs-expected-counts"
REGION = synthetic_region()
EXPERIMENT = "etas-i-vs-etas-synthetic"
CUTOFF = ORIGIN + timedelta(days=300)
RULE = CountRule("uniform", None, max_branching_ratio=0.99, max_horizon_branching_ratio=0.98)
PLAN = pair.ComparisonPlan(
    fit_cutoff=CUTOFF,
    first_issue=CUTOFF,
    horizon=timedelta(days=30),
    n_windows=1,
    refit="none",
    mc=s.MC,
    auxiliary_years=0.16,
    incompleteness=s.SYNTHETIC_STAI,
    counts=RULE,
)


BOUNDED: dict[str, Any] = {
    "model_id": "etas-i-mizrahi-bounded",
    "reference_model_id": "etas-mizrahi-bounded",
    "maximum_magnitude": 7.5,
}


@pytest.fixture(scope="module")
def catalog() -> Catalog:
    return synthetic_catalog(5, 340.0)


def _registration(
    catalog: Catalog, record_changes: dict[str, Any] | None = None, **changed: Any
) -> str:
    run = {
        "model_id": "etas-i-mizrahi",
        "reference_model_id": "etas-mizrahi",
        "fit_cutoff": CUTOFF.isoformat(),
        "refit": "none",
        "first_issue": CUTOFF.isoformat(),
        "n_windows": 1,
        "mc": s.MC,
        "auxiliary_years": 0.16,
        "catalog_event_hash": catalog.event_hash(),
        "catalog_content_hash": catalogue_content_hash(catalog),
        "mc_t_offset": s.SYNTHETIC_STAI.offset,
        "mc_t_decay": s.SYNTHETIC_STAI.decay,
        "count_method": "calculated",
        "background_parents": "uniform",
        "maximum_magnitude": "unbounded",
        "max_branching_ratio": 0.99,
        "max_horizon_branching_ratio": 0.98,
        "judging_rule": "a description only",
        **changed,
    }
    record = {
        "experiment_id": EXPERIMENT,
        "hypothesis": "SYNTHETIC: none, this exercises the runner.",
        "arm": "rate_forecast",
        "region_id": REGION.id,
        "magnitude_min": REGION.target_min_magnitude,
        "magnitude_max": 9.0,
        "magnitude_scale": "synthetic",
        "lead_time": "30d",
        "horizon": "30d",
        "rate_run": {k: v for k, v in run.items() if v is not ...},
        "scoring_rule": "paired difference",
        "reference_baseline": "etas-mizrahi",
        "as_of": PLAN.end.isoformat(),
        "data_vintage": "SYNTHETIC",
        "statistical_power": {"alpha": 0.05, "target_power": 0.8, "effect": "none"},
        "failure_criterion": "none",
        "test_data_paths": ["data/regions/synthetic-square/region.json"],
    }
    record |= record_changes or {}
    return yaml.safe_dump(record, sort_keys=False)


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A git repository holding the SYNTHETIC region, and the runner told about the experiment."""
    root = tmp_path / "repo"
    (root / "data" / "regions" / REGION.id).mkdir(parents=True)
    (root / "src").mkdir()
    (root / "src" / "kept").write_text("", encoding="utf-8")
    (root / "data" / "regions" / REGION.id / "region.json").write_text(
        REGION.model_dump_json(), encoding="utf-8"
    )
    _init_repo(root)
    _run_git(root, "add", ".")
    _commit(root, "synthetic region")

    class Known:
        catalog_event_hash = synthetic_catalog(5, 340.0).event_hash()

    monkeypatch.setattr(pair, "EXPERIMENTS", {EXPERIMENT: REGION.id})
    monkeypatch.setattr(pair, "CATALOGUES", {REGION.id: Known})
    monkeypatch.setattr(pair, "plan_for", lambda _r, counts: replace(PLAN, counts=counts))
    return root


def _register(root: Path, text: str, *, commit: bool = True) -> Path:
    folder = root / "experiments" / EXPERIMENT
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "preregistration.yaml").write_text(text, encoding="utf-8")
    if commit:
        _run_git(root, "add", ".")
        _commit(root, "register")
    return folder / "result.json"


def _invoke(root: Path, tmp: Path) -> Any:
    options = ["--catalogs", str(tmp / "catalogs"), "--work-dir", str(tmp / "work")]
    return CliRunner().invoke(
        app, ["evaluate", "etas-i", "--experiment", EXPERIMENT, "--root", str(root), *options]
    )


def test_from_registration_to_a_result_the_gate_accepts(
    repo: Path, tmp_path: Path, catalog: Catalog
) -> None:
    result = _register(repo, _registration(catalog))
    io.save_catalog(catalog, tmp_path / "catalogs" / REGION.id)

    done = _invoke(repo, tmp_path)
    assert done.exit_code == 0, done.output
    payload = json.loads(result.read_text(encoding="utf-8"))
    assert payload["counts"]["method"] == "calculated"
    assert payload["counts"]["background_parents"] == "uniform"
    assert payload["counts"]["maximum_magnitude"] == "unbounded"
    summary = payload["summary"]
    assert summary["judging_rule"] == "a description only"
    assert summary["interval"] is summary["p_value"] is summary["verdict"] is None
    candidate, reference = payload["fits"]
    assert candidate["training_catalog_hash"] == reference["training_catalog_hash"]
    assert candidate["parameter_snapshot_hash"] != reference["parameter_snapshot_hash"]
    assert candidate["n_events_above_background_mc"] > 0
    assert not (repo / "baselines").exists()

    _run_git(repo, "add", ".")
    _commit(repo, "result")
    assert prereg_gate(repo).status is GateStatus.PASSED
    payload["rate_run"]["maximum_magnitude"] = 9.0
    result.write_text(json.dumps(payload), encoding="utf-8")
    refused = prereg_gate(repo)
    assert refused.status is GateStatus.FAILED
    assert any("registered rate_run" in f for f in refused.findings)

    again = _invoke(repo, tmp_path)
    assert again.exit_code == 1
    assert "never overwritten" in again.output

    _check_the_fits_left_behind(repo, tmp_path, catalog, reference["parameter_snapshot_hash"])


def test_with_a_maximum_both_arms_declare_it_and_differ_in_etas_i_alone(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    catalog = synthetic_catalog(5, 240.0)
    early = ORIGIN + timedelta(days=200)
    plan = replace(PLAN, fit_cutoff=early, first_issue=early)
    monkeypatch.setattr(
        pair, "CATALOGUES", {REGION.id: SimpleNamespace(catalog_event_hash=catalog.event_hash())}
    )
    monkeypatch.setattr(pair, "plan_for", lambda _r, counts: replace(plan, counts=counts))
    when = {"fit_cutoff": early.isoformat(), "first_issue": early.isoformat()}
    result = _register(repo, _registration(catalog, **when, **BOUNDED))
    io.save_catalog(catalog, tmp_path / "catalogs" / REGION.id)
    done = _invoke(repo, tmp_path)
    assert done.exit_code == 0, done.output

    payload = json.loads(result.read_text(encoding="utf-8"))
    assert payload["counts"]["maximum_magnitude"] == 7.5
    candidate, reference = payload["fits"]
    assert candidate["model_id"] == "etas-i-mizrahi-bounded"
    assert reference["model_id"] == "etas-mizrahi-bounded"
    assert candidate["model_version"] == reference["model_version"]
    assert candidate["maximum_magnitude"] == reference["maximum_magnitude"] == 7.5
    assert candidate["training_catalog_hash"] == reference["training_catalog_hash"]
    calculation = payload["windows"][0]["calculation"]
    assert all("maximum magnitude 7.5 in the fit" in notes for notes in calculation.values())

    # the fits are used again under the same maximum only, in both arms, and never mixed
    region = io.load_region(repo / "data" / "regions" / REGION.id)
    bounded = replace(plan, counts=replace(RULE, maximum_magnitude=7.5))
    work = tmp_path / "work"
    arms = [pair.fit_arm(catalog, region, bounded, work, incomplete=i) for i in (True, False)]
    higher = replace(plan, counts=replace(RULE, maximum_magnitude=8.0))
    with pytest.raises(ComparisonRefusedError, match="maximum_magnitude"):
        pair.fit_arm(catalog, region, higher, work, incomplete=True)
    for other, said in ((higher, "7.5 in its fit, declared 8.0"), (plan, "declared none")):
        with pytest.raises(ComparisonRefusedError, match=said):
            pair.compare(catalog, region, other, *arms)

    # an event above the maximum refuses the run, also when it comes after every fit
    giant = synthetic_event(9999, 210.0, 7.6, 2.0, 3.0)
    contradicted = catalog.model_copy(update={"events": (*catalog.events, giant)})
    with pytest.raises(ComparisonRefusedError, match=r"1 event.* above the maximum 7\.5"):
        pair.compare(contradicted, region, bounded, *arms)


def _check_the_fits_left_behind(
    repo: Path, tmp_path: Path, catalog: Catalog, snapshot: str
) -> None:
    # the fits it left behind are used again, and refused under any other setting
    region = io.load_region(repo / "data" / "regions" / REGION.id)
    kept = pair.fit_arm(catalog, region, PLAN, tmp_path / "work", incomplete=False)
    fit = kept[CUTOFF].fit_result
    assert fit is not None
    assert fit.parameter_snapshot_hash == snapshot
    other = replace(PLAN, auxiliary_years=0.2)
    with pytest.raises(ComparisonRefusedError, match="auxiliary_years"):
        pair.fit_arm(catalog, region, other, tmp_path / "work", incomplete=False)
    louder = tuple(e.model_copy(update={"mw": (e.mw or 0.0) + 0.1}) for e in catalog.events)
    revised = catalog.model_copy(update={"events": louder})
    with pytest.raises(ComparisonRefusedError, match="catalog_content_hash"):
        pair.fit_arm(revised, region, PLAN, tmp_path / "work", incomplete=False)
    fit_file = next(
        p
        for p in (tmp_path / "work").rglob(pair.FIT_RESULT_FILE)
        if (p.with_name(pair.FIT_INPUTS_FILE)).exists()
        and json.loads(p.read_text(encoding="utf-8"))["model_id"] == "etas-mizrahi"
    )
    kept_text = fit_file.read_text(encoding="utf-8")
    swapped = json.loads(kept_text)
    swapped["training_catalog_hash"] = "from-another-catalogue"
    swapped["diagnostics"]["auxiliary_years"] = 9.0
    fit_file.write_text(json.dumps(swapped), encoding="utf-8")
    with pytest.raises(ComparisonRefusedError, match="training events, auxiliary_years"):
        pair.fit_arm(catalog, region, PLAN, tmp_path / "work", incomplete=False)
    fit_file.write_text(kept_text, encoding="utf-8")
    for inputs in (tmp_path / "work").rglob(pair.FIT_INPUTS_FILE):
        inputs.unlink()
    with pytest.raises(ComparisonRefusedError, match="does not say what it was made from"):
        pair.fit_arm(catalog, region, PLAN, tmp_path / "work", incomplete=False)


@pytest.mark.parametrize(
    ("changed", "reason"),
    [
        ({"maximum_magnitude": 9.0}, "rate_run.model_id is etas-i-mizrahi, runs etas-i-mizrahi-b"),
        ({**BOUNDED, "maximum_magnitude": "unbounded"}, "runs etas-i-mizrahi;"),
        ({**BOUNDED, "reference_model_id": "etas-mizrahi"}, "reference_model_id"),
        ({**BOUNDED, "maximum_magnitude": 7.55}, "not the centre of a 0.1 bin"),
        ({**BOUNDED, "maximum_magnitude": 3.4}, "below the smallest target"),
        ({**BOUNDED, "maximum_magnitude": float("nan")}, "finite"),
        ({"background_parents": "smoothed"}, "ADR-0087"),
        ({"n_windows": 2}, "n_windows"),
        ({"mc": 3.1}, "mc"),
        ({"model_id": "etas-mizrahi"}, "model_id"),
        ({"catalog_event_hash": "0" * 64}, "catalog_event_hash"),
        ({"catalog_content_hash": None}, "catalog_content_hash"),
        ({"mc_t_offset": 4.5}, "mc_t_offset"),
        ({"record_changes": {"lead_time": "1d"}}, "lead time"),
        ({"record_changes": {"horizon": "7d"}}, "horizon"),
        ({"record_changes": {"magnitude_max": 6.0}}, "maximum magnitude of 6.0"),
        ({"record_changes": {"as_of": CUTOFF.isoformat()}}, "after the registered as_of"),
    ],
)
def test_a_registration_the_runner_would_not_follow_is_refused(
    repo: Path, tmp_path: Path, catalog: Catalog, changed: dict[str, Any], reason: str
) -> None:
    if (
        reason == "ADR-0087"
        and "background_parents"
        in pair.CountRule.settings.__globals__["CalculatedCounts"].__dataclass_fields__
    ):
        pytest.skip("ADR-0087 is merged, so smoothed parents are supported")
    result = _register(repo, _registration(catalog, **changed))
    out = _invoke(repo, tmp_path)
    assert out.exit_code == 1
    assert reason in out.output
    assert "No result was written" in out.output
    assert not result.exists()
    assert not (tmp_path / "work").exists(), "nothing may be fitted for a refused run"


def test_a_registration_that_is_not_committed_or_not_complete_is_refused(
    repo: Path, tmp_path: Path, catalog: Catalog
) -> None:
    with pytest.raises(RegistrationRefusedError):
        pair.check_ready(repo, EXPERIMENT)
    _register(repo, _registration(catalog), commit=False)
    out = _invoke(repo, tmp_path)
    assert out.exit_code == 1
    assert "No result was written" in out.output
    with pytest.raises(ValueError, match="<<"):
        parse_preregistration_yaml(_registration(catalog, judging_rule="<<OWNER: choose>>"))


def test_uncommitted_code_or_another_catalogue_is_refused(
    repo: Path, tmp_path: Path, catalog: Catalog
) -> None:
    result = _register(repo, _registration(catalog))
    (repo / "src" / "kept").write_text("changed", encoding="utf-8")
    assert "uncommitted inputs" in _invoke(repo, tmp_path).output
    (repo / "src" / "kept").write_text("", encoding="utf-8")
    fewer = catalog.model_copy(update={"events": catalog.events[:-1]})
    io.save_catalog(fewer, tmp_path / "catalogs" / REGION.id)
    out = _invoke(repo, tmp_path)
    assert out.exit_code == 1
    assert "is not the registered one" in out.output
    louder = tuple(e.model_copy(update={"mw": (e.mw or 0.0) + 0.1}) for e in catalog.events)
    revised = catalog.model_copy(update={"events": louder})
    assert revised.event_hash() == catalog.event_hash()
    io.save_catalog(revised, tmp_path / "catalogs" / REGION.id)
    assert "is not the registered one" in _invoke(repo, tmp_path).output
    assert not result.exists()


# ------------------------------------------------------------------ the rate_run block
def test_no_choice_about_counts_has_a_default(catalog: Catalog) -> None:
    choices = (
        "background_parents",
        "maximum_magnitude",
        "max_branching_ratio",
        "max_horizon_branching_ratio",
        "judging_rule",
        "count_method",
        "catalog_event_hash",
    )
    for name in choices:
        with pytest.raises(ValueError, match=name):
            parse_preregistration_yaml(_registration(catalog, **{name: ...}))
    with pytest.raises(ValueError, match="count_method"):
        parse_preregistration_yaml(_registration(catalog, count_method="simulated"))
    for bad in (float("nan"), float("inf"), 0.0):
        with pytest.raises(ValueError, match="max_branching_ratio"):
            parse_preregistration_yaml(_registration(catalog, max_branching_ratio=bad))


OPEN = {
    "background_parents",
    "max_branching_ratio",
    "max_horizon_branching_ratio",
    "judging_rule",
}
DRAFT_FILES = sorted(DRAFTS.glob("*.draft.yaml"))


@pytest.mark.parametrize("path", DRAFT_FILES, ids=lambda p: p.name)
def test_a_draft_is_open_where_the_readme_says_and_otherwise_what_the_runner_runs(
    path: Path,
) -> None:
    from rupture.pipelines import replay_experiments as replays  # noqa: PLC0415

    text = path.read_text(encoding="utf-8")
    with pytest.raises(ValueError, match=r"rate_run|open choice"):
        parse_preregistration_yaml(text)
    raw = yaml.safe_load(text)
    etas_i = raw["experiment_id"] in pair.EXPERIMENTS
    still_open = {k for k, v in raw["rate_run"].items() if "<<" in str(v)}
    expected = {"catalog_content_hash"} if etas_i else {"maximum_magnitude"}
    assert still_open == OPEN | expected
    assert "<<OWNER" in raw["failure_criterion"]
    others = {k: v for k, v in raw.items() if k not in {"rate_run", "failure_criterion"}}
    assert "<<" not in json.dumps(others, default=str)
    readme = (DRAFTS / "README.md").read_text(encoding="utf-8")
    assert all(re.search(rf"`rate_run\.{name}`", readme) for name in still_open)

    choice = {"background_parents": "uniform", "judging_rule": "a test's words"}
    choice["catalog_content_hash"] = "0" * 64
    raw["rate_run"].update({k: choice.get(k, 9.0) for k in still_open})
    raw["failure_criterion"] = "a test's words"
    record = parse_preregistration_yaml(yaml.safe_dump(raw))
    run = record.rate_run
    assert run is not None
    if etas_i:
        region_id = pair.EXPERIMENTS[record.experiment_id]
        plan = pair.plan_for(region_id, CountRule.declared(run))
        pair.check_support(plan, io.load_region(ROOT / "data" / "regions" / region_id))
        fixed: dict[str, Any] = {
            "fit_cutoff": plan.fit_cutoff,
            "refit": plan.refit,
            "first_issue": plan.first_issue,
            "n_windows": plan.n_windows,
            "mc": plan.mc,
            "auxiliary_years": plan.auxiliary_years,
            "mc_t_offset": plan.incompleteness.offset,
            "mc_t_decay": plan.incompleteness.decay,
            "catalog_event_hash": pair.CATALOGUES[region_id].catalog_event_hash,
        }
        region = io.load_region(ROOT / "data" / "regions" / region_id)
        assert window_problems(record, region, plan.horizon) == []
        assert record.as_of >= plan.end
        refuse_other_mc(region, plan.mc)
    else:
        sequence = replays.SEQUENCES[replays.EXPERIMENTS[record.experiment_id]]
        replay = replays.plan_for(sequence, run)
        fixed = replays._runs(replay)
        region = replays.region_for(ROOT, sequence)
        assert window_problems(record, region, replay.horizon) == []
        assert record.as_of == replay.first_issue
        refuse_other_mc(region, replay.mc)
    assert run_problems(run, fixed) == []

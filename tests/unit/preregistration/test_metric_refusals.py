"""A metric or a baseline that cannot support a claim fails the gate (ADR-0095)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
import yaml
from tests.unit.preregistration.test_gate import _commit, _init_repo, _run_git
from tests.unit.preregistration.test_schema import SAMPLE_YAML

from rupture.domain.preregistration import PrimaryMetric
from rupture.preregistration.check import (
    FROZEN_WITHOUT_A_METRIC,
    RegistrationRefusedError,
    check_registration,
    metric_problems,
    require_passing,
)
from rupture.preregistration.load import discover, parse_preregistration_yaml
from rupture.validation.prereg import _alarm_result_problem, run
from rupture.validation.result import GateStatus

ROOT = Path(__file__).resolve().parents[3]
ID = "demo"


def _yaml(**changes: object) -> str:
    fields = yaml.safe_load(SAMPLE_YAML) | {"experiment_id": ID, "test_data_paths": []} | changes
    return yaml.safe_dump({k: v for k, v in fields.items() if v is not None})


def _registered(root: Path, **changes: object) -> Path:
    _init_repo(root)
    folder = root / "experiments" / ID
    folder.mkdir(parents=True)
    (folder / "preregistration.yaml").write_text(_yaml(**changes), encoding="utf-8")
    _run_git(root, "add", "--", ".")
    _commit(root, "register")
    return folder


def test_a_legitimate_registration_passes(tmp_path: Path) -> None:
    _registered(tmp_path)
    assert run(tmp_path).status is GateStatus.PASSED
    assert require_passing(tmp_path, ID).record.primary_metric is PrimaryMetric.AREA_SKILL


@pytest.mark.parametrize("metric", list(PrimaryMetric))
def test_every_listed_metric_may_be_declared(metric: PrimaryMetric) -> None:
    assert metric_problems(parse_preregistration_yaml(_yaml(primary_metric=metric.value))) == []


@pytest.mark.parametrize(
    ("changes", "why"),
    [
        ({"scoring_rule": "AUC over grid cells"}, "information gain per event"),
        ({"scoring_rule": "F1 over grid cells"}, "no baseline in it"),
        ({"scoring_rule": "share of cells called correctly"}, "21-24 %"),
        ({"hypothesis": "The network reaches 98 % accuracy."}, "21-24 %"),
        ({"failure_criterion": "RMSE above 0.3"}, "power-law"),
        ({"data_vintage": "random split 80/20 into train and test"}, "not chronological"),
        (
            {"statistical_power": {"alpha": 0.05, "target_power": 0.8, "effect": "AUC of 0.8"}},
            "statistical_power.effect",
        ),
        ({"reference_baseline": "none"}, "is no baseline"),
        ({"reference_baseline": "random chance"}, "is no baseline"),
        ({"primary_metric": None, "scoring_rule": "cell concordance"}, "no primary_metric"),
    ],
)
def test_a_bad_metric_or_baseline_stops_the_gate_and_the_scoring_path(
    tmp_path: Path, changes: dict[str, object], why: str
) -> None:
    _registered(tmp_path, **changes)
    result = run(tmp_path)
    assert result.status is GateStatus.FAILED
    assert any(why in line for line in result.findings)
    with pytest.raises(RegistrationRefusedError, match=why):
        require_passing(tmp_path, ID)


def test_a_metric_outside_the_closed_list_is_refused_by_the_schema() -> None:
    with pytest.raises(ValueError, match="primary_metric"):
        parse_preregistration_yaml(_yaml(primary_metric="ranking_quality"))


def test_the_list_of_frozen_registrations_is_the_ones_without_a_metric() -> None:
    lacking = set()
    for path in discover(ROOT):
        record = check_registration(ROOT, path).record
        assert record is not None
        blocks = (record.alarm_run, record.rate_run, record.recipe_run)
        if not (record.primary_metric or any(blocks)):
            lacking.add(record.experiment_id)
    assert lacking == FROZEN_WITHOUT_A_METRIC


def _write_result(root: Path, folder: Path, **extra: object) -> None:
    """The committed one-neuron score under this registration's name: a real scorer's output."""
    passed = require_passing(root, ID)
    source = ROOT / "experiments" / "one-neuron-gorkha-2015" / "result.json"
    payload = json.loads(source.read_text(encoding="utf-8"))
    payload["registration"] = {
        "registration_commit": passed.registration_commit,
        "sha256": passed.sha256,
    }
    (folder / "result.json").write_text(json.dumps({**payload, **extra}), encoding="utf-8")


def test_a_result_must_repeat_the_metric_and_stay_the_scorers_own(tmp_path: Path) -> None:
    folder = _registered(tmp_path)
    _write_result(tmp_path, folder)
    assert any("registered primary_metric" in line for line in run(tmp_path).findings)
    _write_result(tmp_path, folder, primary_metric="area_skill_score")
    assert run(tmp_path).status is GateStatus.PASSED
    for extra, why in (({"roc_auc": 0.97}, "DeVries"), ({"ranking_quality": 0.97}, "not compute")):
        _write_result(tmp_path, folder, primary_metric="area_skill_score", **extra)
        refused = run(tmp_path)
        assert refused.status is GateStatus.FAILED
        assert any(why in line for line in refused.findings)


def test_an_audit_of_an_alarm_may_report_its_own_figure(tmp_path: Path) -> None:
    folder = _registered(tmp_path, primary_metric="no_skill_claim")
    _write_result(tmp_path, folder, primary_metric="no_skill_claim", mean_difference=0.1)
    assert run(tmp_path).status is GateStatus.PASSED


def test_an_audit_needs_no_baseline_and_a_claim_does() -> None:
    fields = {"reference_baseline": "not applicable"}
    audit = parse_preregistration_yaml(_yaml(primary_metric="no_skill_claim", **fields))
    assert metric_problems(audit) == []
    assert metric_problems(parse_preregistration_yaml(_yaml(**fields)))


def test_the_judging_rule_is_read_and_a_run_block_fixes_the_metric() -> None:
    draft = ROOT / "experiments/_drafts/needs-expected-counts"
    text = (draft / "vintage-replay-etas-nepal-after-1d.draft.yaml").read_text(encoding="utf-8")
    fields = yaml.safe_load(text)
    run_block = {k: 9.0 if "<<" in str(v) else v for k, v in fields["rate_run"].items()}
    run_block |= {"judging_rule": "the higher AUC", "background_parents": "uniform"}
    fields = {k: "chosen" if "<<" in str(v) else v for k, v in fields.items()}
    fields["rate_run"] = run_block
    record = parse_preregistration_yaml(yaml.safe_dump(fields))
    assert any("rate_run.judging_rule" in p for p in metric_problems(record))
    fields["primary_metric"] = "information_gain_per_event"
    with pytest.raises(ValueError, match="leave primary_metric out"):
        parse_preregistration_yaml(yaml.safe_dump(fields))


@pytest.mark.parametrize(
    ("where", "text"),
    [
        ("reports/challenger/x/schedule.json", '{"windows": [{"accuracy": 0.99}]}'),
        ("reports/protocol/x/eval/latest.json", '{"metric": "AUC"}'),
        ("reports/MODEL_CARD_x.md", "The model has an accuracy of 97.97 %.\n"),
        ("reports/challenger/x/broken.json", "{"),
        ("reports/aftershock/x.json", '{"roc_auc": 0.97}'),
        ("reports/replay/comcat-coverage.json", '{"test_acc": 0.99}'),
        ("reports/deep.json", "[" * 100_000 + "]" * 100_000),
    ],
    ids=lambda value: value if value.startswith("reports/") else "",  # git inherits the test's id
)
def test_a_published_report_with_a_refused_metric_fails(
    tmp_path: Path, where: str, text: str
) -> None:
    _init_repo(tmp_path)
    path = tmp_path / where
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")
    result = run(tmp_path)
    assert result.status is GateStatus.FAILED
    assert any(where in line for line in result.findings)
    shutil.rmtree(tmp_path / "reports")
    assert run(tmp_path).status is GateStatus.PASSED


def test_an_alarm_result_holds_the_scorers_fields_against_a_varying_reference() -> None:
    path = ROOT / "experiments" / "one-neuron-gorkha-2015" / "result.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert _alarm_result_problem(payload) is None
    renamed = {**payload, "score": {**payload["score"], "ranking_quality": 0.97}}
    assert "ranking_quality" in (_alarm_result_problem(renamed) or "")
    assert "map_agreement" in (_alarm_result_problem({**payload, "map_agreement": 0.99}) or "")
    uniform = {**payload, "score": {**payload["score"], "reference_kind": "spatially-uniform"}}
    assert "uniform reference" in (_alarm_result_problem(uniform) or "")
    contrast = {**payload["uniform_contrast"], "ranking_quality": 0.97}
    assert "ranking_quality" in (
        _alarm_result_problem({**payload, "uniform_contrast": contrast}) or ""
    )

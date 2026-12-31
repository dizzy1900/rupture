"""The experiment scoring path refuses to run without a passing pre-registration (ADR-0056)."""

from __future__ import annotations

import dataclasses
import json
import subprocess
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from typer.testing import CliRunner

from rupture.commands.alarm import app
from rupture.pipelines import experiment, one_neuron
from rupture.preregistration import check
from rupture.preregistration.check import RegistrationRefusedError, require_passing
from rupture.validation.prereg import run as prereg_gate
from rupture.validation.result import GateStatus
from tests.unit.scoring.conftest import HORIZON, ISSUE, make_alarm, make_catalog, make_reference

ID = "demo"
REL = f"experiments/{ID}/preregistration.yaml"
YAML = f"""\
experiment_id: {ID}
hypothesis: The alarm beats its reference.
arm: alarm_set
region_id: synthetic
magnitude_min: 4.0
magnitude_max: 9.0
magnitude_scale: Mw (test)
lead_time: 1d
horizon: {HORIZON.days}d
alarm_rate: 0.1
alarm_run:
  alarm_model_id: test-alarm
  alarm_model_version: 1.0.0
  issue_time: "2020-01-01T00:00:00Z"
  reference_model_id: test-reference
  catalog: data.txt
  n_simulations: 50
  seed: 1
scoring_rule: probability gain at the declared alarm fraction
reference_baseline: a clustering-aware reference
as_of: "2020-01-01T00:00:00Z"
data_vintage: synthetic
statistical_power:
  alpha: 0.01
  target_power: 0.9
  effect: G = 2
failure_criterion: p(G) above alpha
test_data_paths:
  - data.txt
"""


def _git(root: Path, *args: str) -> str:
    identity = ["-c", "user.email=t@t", "-c", "user.name=t", "-c", "commit.gpgsign=false"]
    return subprocess.run(
        ["git", "-C", str(root), *identity, "-c", "core.hooksPath=/dev/null", *args],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Data committed first, then the registration: the usual, weak, retrospective case."""
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-b", "main")
    (root / "data.txt").write_text("events\n", encoding="utf-8")
    _git(root, "add", "data.txt")
    _git(root, "commit", "-m", "data")
    path = root / REL
    path.parent.mkdir(parents=True)
    path.write_text(YAML, encoding="utf-8")
    _git(root, "add", REL)
    _git(root, "commit", "-m", "register")
    return root


@pytest.fixture
def inputs(cell_origins, scoring_provenance) -> dict[str, Any]:  # type: ignore[no-untyped-def]
    """100 cells of equal reference mass; the alarm covers the ten that hold the targets."""
    values = np.linspace(0.0, 0.4, 100)
    values[:10] = 0.9
    return {
        "alarm": make_alarm(cell_origins, values),
        "catalog": make_catalog(scoring_provenance, list(cell_origins[:10])),
        "reference": make_reference(cell_origins, np.ones(100)),
    }


def _score(root: Path, inputs: dict[str, Any], experiment_id: str = ID) -> Any:
    return experiment.score_registered_alarm(root, experiment_id, **inputs)


def test_a_registered_experiment_is_scored_and_carries_its_registration(
    repo: Path, inputs: dict[str, Any]
) -> None:
    result = _score(repo, inputs)
    assert result.score.declared_hits == 10
    assert result.score.alpha == 0.01  # the registration's, not the scorer's default
    assert result.score.target_power == 0.9
    assert result.registration.registration_commit == _git(repo, "rev-parse", "HEAD")
    assert result.registration.ancestry == "weak (data predates registration)"

    path = experiment.write_result(repo, result)
    recorded = json.loads(path.read_text(encoding="utf-8"))["registration"]
    assert recorded["sha256"] == require_passing(repo, ID).sha256
    assert prereg_gate(repo).status is GateStatus.PASSED


def _uncommitted(root: Path) -> None:
    _git(root, "rm", "--cached", REL)
    _git(root, "commit", "-m", "forget")
    _git(root, "reset", "--soft", "HEAD~2")


def _edited(root: Path) -> None:
    (root / REL).write_text(YAML.replace("0.1", "0.2"), encoding="utf-8")


def _amended(root: Path) -> None:
    _edited(root)
    _git(root, "commit", "-am", "amend")


def _undated_data(root: Path) -> None:
    _git(root, "rm", "data.txt")
    _git(root, "commit", "-m", "drop")
    (root / "data.txt").write_text("events\n", encoding="utf-8")
    _git(root, "add", "data.txt")
    _git(root, "commit", "-m", "re-add")


@pytest.mark.parametrize(
    ("spoil", "why"),
    [
        (_uncommitted, "exactly one add-commit"),
        (_edited, "working copy differs"),
        (_amended, "amended after"),
        (_undated_data, "exactly one add-commit"),
        (lambda root: (root / REL).unlink(), "no pre-registration"),
        (lambda root: (root / REL).write_text("hypothesis: only\n"), "invalid preregistration"),
    ],
)
def test_a_registration_that_does_not_pass_stops_the_scorer(
    repo: Path,
    inputs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    spoil: Callable[[Path], object],
    why: str,
) -> None:
    monkeypatch.setattr(experiment, "scorer_for", lambda _arm: pytest.fail("scored anyway"))
    spoil(repo)
    with pytest.raises(RegistrationRefusedError, match=why):
        _score(repo, inputs)


def test_a_shallow_clone_cannot_score(repo: Path, inputs: dict[str, Any], tmp_path: Path) -> None:
    shallow = tmp_path / "shallow"
    _git(tmp_path, "clone", "--depth", "1", f"file://{repo}", str(shallow))
    with pytest.raises(RegistrationRefusedError, match="shallow clone"):
        _score(shallow, inputs)


@pytest.mark.parametrize("name", ["unregistered", "../demo", ""])
def test_an_unregistered_id_is_refused(repo: Path, inputs: dict[str, Any], name: str) -> None:
    with pytest.raises(RegistrationRefusedError, match="no pre-registration"):
        _score(repo, inputs, name)


@pytest.mark.parametrize(
    ("change", "why"),
    [
        ({"region_id": "elsewhere"}, "region is elsewhere"),
        ({"horizon": HORIZON / 2}, "horizon is"),
        ({"target_min_magnitude": 4.5}, "minimum magnitude is 4.5"),
        ({"declared_threshold": 0.35}, "alarm fraction is"),
        ({"declared_threshold": 0.95}, "covers no cell"),
        ({"declared_threshold": None}, "no operating point declared"),
        ({"model_id": "oracle-built-from-targets"}, "alarm model is oracle-built-from-targets"),
        ({"model_version": "2.0.0"}, "alarm model version is 2.0.0"),
        ({"issue_time": ISSUE + timedelta(days=5)}, "issue time is 2020-01-06"),
    ],
)
def test_an_alarm_that_is_not_the_registered_one_is_refused(
    repo: Path, inputs: dict[str, Any], change: dict[str, Any], why: str
) -> None:
    inputs["alarm"] = inputs["alarm"].model_copy(update=change)
    with pytest.raises(RegistrationRefusedError, match=why):
        _score(repo, inputs)


@pytest.mark.parametrize(
    ("change", "why"),
    [
        ({"model_id": "poisson-uniform-forecast"}, "reference model is poisson-uniform-forecast"),
        ({"issue_time_iso": "2020-01-02T00:00:00+00:00"}, "reference issued at 2020-01-02"),
    ],
)
def test_a_reference_that_is_not_the_registered_one_is_refused(
    repo: Path, inputs: dict[str, Any], change: dict[str, Any], why: str
) -> None:
    inputs["reference"] = dataclasses.replace(inputs["reference"], **change)
    with pytest.raises(RegistrationRefusedError, match=why):
        _score(repo, inputs)


def _reregister(root: Path, text: str) -> None:
    """The same experiment registered differently, as its own single add-commit."""
    _git(root, "reset", "--hard", "HEAD~1")
    (root / REL).parent.mkdir(parents=True)
    (root / REL).write_text(text, encoding="utf-8")
    _git(root, "add", REL)
    _git(root, "commit", "-m", "register")


@pytest.mark.parametrize(
    ("catalog", "declared", "label"),
    [
        ("data.txt", "[]", "weak (data predates registration)"),
        ("data.txt", "[later.txt]", "weak (data predates registration)"),
        ("later.txt", "[]", "strong"),
        ("ignored.txt", "[]", "unverified (the scored catalogue is not in git)"),
        ("ignored.txt", "[later.txt]", "unverified (the scored catalogue is not in git)"),
        ("ignored.txt", "[data.txt]", "weak (data predates registration)"),
    ],
)
def test_the_scored_catalogue_counts_towards_the_label_when_it_is_not_declared(
    repo: Path, catalog: str, declared: str, label: str
) -> None:
    text = YAML.replace("catalog: data.txt", f"catalog: {catalog}")
    text = text.replace("test_data_paths:\n  - data.txt", f"test_data_paths: {declared}")
    _reregister(repo, text)
    (repo / "later.txt").write_text("events\n", encoding="utf-8")
    _git(repo, "add", "later.txt")
    _git(repo, "commit", "-m", "data after registration")
    assert require_passing(repo, ID).ancestry == label


def test_a_registration_without_the_run_needs_a_transcription_and_cannot_be_contradicted(
    repo: Path, inputs: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(check, "FROZEN_WITHOUT_A_METRIC", {ID})  # as the one-neuron files are
    run = require_passing(repo, ID).record.alarm_run
    assert run is not None
    with pytest.raises(RegistrationRefusedError, match="not the registered alarm_run"):
        experiment.score_registered_alarm(
            repo, ID, **inputs, transcribed=run.model_copy(update={"seed": 2})
        )
    block = YAML[YAML.index("alarm_run:") : YAML.index("scoring_rule:")]
    _reregister(repo, YAML.replace(block, ""))
    with pytest.raises(RegistrationRefusedError, match="no alarm_run block"):
        _score(repo, inputs)
    assert any("no alarm_run block" in line for line in prereg_gate(repo).findings)
    scored = experiment.score_registered_alarm(repo, ID, **inputs, transcribed=run)
    assert scored.score.area_skill_simulations == 50


def test_an_existing_result_is_never_overwritten(repo: Path, inputs: dict[str, Any]) -> None:
    path = experiment.write_result(repo, _score(repo, inputs))
    before = path.read_bytes()
    assert experiment.write_result(repo, _score(repo, inputs)) == path  # reproduces it
    assert path.read_bytes() == before  # even scored_at is the first run's

    inputs["catalog"] = inputs["catalog"].model_copy(
        update={"events": inputs["catalog"].events[:5]}
    )
    with pytest.raises(experiment.ResultExistsError, match="already holds a different result"):
        experiment.write_result(repo, _score(repo, inputs))
    assert path.read_bytes() == before


@pytest.mark.parametrize(
    ("field", "shift", "reproduced"),
    [("threshold", 1e-6, True), ("threshold", 1e-3, False), ("tau", 1e-6, False)],
)
def test_only_a_threshold_may_carry_the_optimisers_stopping_error(
    repo: Path, inputs: dict[str, Any], field: str, shift: float, reproduced: bool
) -> None:
    result = _score(repo, inputs)
    path = experiment.write_result(repo, result)
    payload = json.loads(path.read_text(encoding="utf-8"))
    committed = payload["score"]["trajectory"][0][field]
    payload["score"]["trajectory"][0][field] = committed * (1.0 + shift)
    path.write_text(json.dumps(payload), encoding="utf-8")
    if reproduced:
        assert experiment.write_result(repo, result) == path
        return
    with pytest.raises(experiment.ResultExistsError, match=rf"trajectory\[0\]\.{field}: .*, now "):
        experiment.write_result(repo, result)


def test_the_gate_refuses_a_result_scored_with_another_run(
    repo: Path, inputs: dict[str, Any]
) -> None:
    path = experiment.write_result(repo, _score(repo, inputs))
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["alarm_run"]["seed"] = 2
    path.write_text(json.dumps(payload), encoding="utf-8")
    assert any("registered alarm_run" in line for line in prereg_gate(repo).findings)
    assert prereg_gate(repo).status is GateStatus.FAILED


def test_the_gate_refuses_a_result_with_no_or_another_registration(
    repo: Path, inputs: dict[str, Any]
) -> None:
    path = experiment.write_result(repo, _score(repo, inputs))
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["registration"]["sha256"] = "0" * 64
    path.write_text(json.dumps(payload), encoding="utf-8")
    result = prereg_gate(repo)
    assert result.status is GateStatus.FAILED
    assert any("different registration" in line for line in result.findings)

    orphan = repo / "experiments" / "orphan"
    orphan.mkdir()
    (orphan / "result.json").write_text("{}", encoding="utf-8")
    assert any("no pre-registration beside it" in line for line in prereg_gate(repo).findings)


def test_the_cli_refuses_before_reading_any_data(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(repo)
    monkeypatch.setattr(one_neuron, "build_inputs", lambda *_: pytest.fail("built anyway"))
    runner = CliRunner()
    ran = runner.invoke(app, ["one-neuron", "--experiment", "unregistered"])
    stored = ["--alarm", "absent.json", "--reference-forecast", "absent"]
    scored = runner.invoke(app, ["score", "--experiment", "unregistered", *stored])
    assert (ran.exit_code, scored.exit_code) == (1, 1)
    assert "refused" in ran.output
    assert "refused" in scored.output

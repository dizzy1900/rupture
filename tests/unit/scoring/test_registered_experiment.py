"""The experiment scoring path refuses to run without a passing pre-registration (ADR-0056)."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from typer.testing import CliRunner

from rupture.commands.alarm import app
from rupture.pipelines import experiment, one_neuron
from rupture.preregistration.check import RegistrationRefusedError, require_passing
from rupture.validation.prereg import run as prereg_gate
from rupture.validation.result import GateStatus
from tests.unit.scoring.conftest import HORIZON, make_alarm, make_catalog, make_reference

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
    return experiment.score_registered_alarm(
        root, experiment_id, **inputs, n_simulations=50, seed=1
    )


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
    ],
)
def test_an_alarm_that_is_not_the_registered_one_is_refused(
    repo: Path, inputs: dict[str, Any], change: dict[str, Any], why: str
) -> None:
    inputs["alarm"] = inputs["alarm"].model_copy(update=change)
    with pytest.raises(RegistrationRefusedError, match=why):
        _score(repo, inputs)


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

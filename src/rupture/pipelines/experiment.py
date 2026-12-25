"""Scoring a registered experiment. There is no unregistered way through this module (ADR-0056).

:func:`score_registered_alarm` asks for the experiment's id, not for its registration, and checks
the committed file itself before the scorer is called. A missing, uncommitted, edited, amended or
unverifiable registration raises
:class:`~rupture.preregistration.check.RegistrationRefusedError`, and so does an alarm that is not
the one registered: another region, window length, magnitude threshold, alarm fraction, model,
issue time or reference model. The test's alpha and target power, the simulation count and the
seed are read from the registration, so they cannot be passed in. An existing result is never
overwritten: :func:`write_result` accepts a re-score only when it reproduces the committed one.

The model, issue time, reference, catalogue, simulation count and seed come from the registration's
``alarm_run`` block. The two one-neuron registrations were frozen before that block existed and
state the same facts in prose; :mod:`rupture.pipelines.one_neuron` transcribes them. A registration
with neither is refused.

**What this does not guard.** An alarm file says which model made it, and that label is all that is
compared: a file built from the targets and labelled with the registered model id would be scored.
Building the alarm in code, as ``one_neuron`` does, is the only protection against that. The data
files themselves are compared with nothing here (``experiments/README.md``).

The scorers in :mod:`rupture.scoring` stay importable on their own, by design
(ADR-0061): a caller who uses the scorer directly gets a number with no registration attached.
``validate-alarm`` does exactly that, because it checks machinery and claims nothing. What such a
number cannot become is an ``experiments/<id>/result.json``: ``validate-prereg`` refuses one that
does not name a passing registration. The rate-forecast schedules (``rupture evaluate schedule``
and the challenger runs) predate ADR-0056 and are not routed through here.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np

from rupture.domain.alarm import AlarmScore, AlarmSet
from rupture.domain.catalog import Catalog
from rupture.domain.preregistration import AlarmRun
from rupture.preregistration.check import (
    PassedRegistration,
    RegistrationRefusedError,
    require_passing,
)
from rupture.preregistration.load import EXPERIMENTS_DIRNAME, RESULT_FILENAME
from rupture.scoring.alarm import target_events
from rupture.scoring.reference import ReferenceMeasure, uniform_like
from rupture.scoring.registry import scorer_for

_MASS_TOLERANCE = 1e-9
_RESCORE_TOLERANCE = 1e-9
_THRESHOLD_TOLERANCE = 1e-5
_THRESHOLDS = frozenset({"threshold", "declared_threshold"})
"""An alarm threshold is a fitted model's output, so it carries the optimiser's stopping error.
That differs between processors, by about 5e-7 for the one-neuron fits. A threshold only labels a
point: the score depends on the order of the cells, and every mass, hit count, gain and p-value is
held to ``_RESCORE_TOLERANCE``, so a changed order still counts as a different result."""
_NOT_COMPARED = frozenset({"scored_at", "scorer_version", "notes", "alarm_run"})
"""Fields that may differ when a result is reproduced: when, by which build, and its wording."""


class ResultExistsError(RuntimeError):
    """The experiment already has a result, and this score is not the same one."""


@dataclass(frozen=True, slots=True)
class ExperimentResult:
    """A score, its uniform contrast, and the registration both were computed under."""

    registration: PassedRegistration
    run: AlarmRun
    score: AlarmScore
    uniform_contrast: AlarmScore

    def payload(self) -> dict[str, Any]:
        contrast = json.loads(self.uniform_contrast.model_dump_json())
        contrast.pop("trajectory")  # a contrast is quoted, never redrawn
        return {
            "experiment_id": self.registration.record.experiment_id,
            "registration": {
                "path": self.registration.path,
                "sha256": self.registration.sha256,
                "registration_commit": self.registration.registration_commit,
                "preregistration": self.registration.ancestry,
            },
            "alarm_run": json.loads(self.run.model_dump_json()),
            "score": json.loads(self.score.model_dump_json()),
            "uniform_contrast": contrast,
        }


def registered_run(registration: PassedRegistration, transcribed: AlarmRun | None) -> AlarmRun:
    """The run the registration fixes. ``transcribed`` serves files frozen without the block."""
    record = registration.record
    declared = record.alarm_run
    if declared is not None and transcribed is not None and declared != transcribed:
        msg = f"{record.experiment_id}: the run in code is not the registered alarm_run"
        raise RegistrationRefusedError(msg)
    run = declared or transcribed
    if run is None:
        msg = (
            f"{record.experiment_id}: the registration has no alarm_run block, so the alarm's "
            "model, issue time and reference cannot be checked against it "
            "(experiments/README.md)"
        )
        raise RegistrationRefusedError(msg)
    return run


def score_registered_alarm(
    repo_root: Path,
    experiment_id: str,
    alarm: AlarmSet,
    catalog: Catalog,
    reference: ReferenceMeasure,
    *,
    transcribed: AlarmRun | None = None,
) -> ExperimentResult:
    """Score ``alarm`` under its registration, or refuse before anything is computed."""
    registration = require_passing(repo_root, experiment_id)
    record = registration.record
    run = registered_run(registration, transcribed)
    scorer = scorer_for(record.arm).scorer
    problems = _mismatches(registration, run, alarm, catalog, reference)
    if problems:
        msg = f"{experiment_id}: this is not the registered experiment: " + "; ".join(problems)
        raise RegistrationRefusedError(msg)
    options: dict[str, Any] = {
        "alpha": record.statistical_power.alpha,
        "target_power": record.statistical_power.target_power,
        "n_simulations": run.n_simulations,
        "seed": run.seed,
    }
    return ExperimentResult(
        registration=registration,
        run=run,
        score=scorer(alarm, catalog, reference, **options),
        uniform_contrast=scorer(
            alarm, catalog, uniform_like(reference), as_contrast=True, **options
        ),
    )


def write_result(repo_root: Path, result: ExperimentResult) -> Path:
    """Write ``experiments/<id>/result.json``, where ``validate-prereg`` looks for it.

    A result already there is left byte for byte as it is. If this score reproduces it, its path
    is returned; if not, :class:`ResultExistsError` names what differs.
    """
    experiment_id = result.registration.record.experiment_id
    path = Path(repo_root) / EXPERIMENTS_DIRNAME / experiment_id / RESULT_FILENAME
    if path.exists():
        existing = json.loads(path.read_text(encoding="utf-8"))
        differing = _differences(existing, result.payload())
        if differing:
            msg = (
                f"{path} already holds a different result ({'; '.join(differing[:5])}). It is "
                "not overwritten: a changed experiment needs a new registration"
            )
            raise ResultExistsError(msg)
        return path
    path.write_text(json.dumps(result.payload(), indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return path


def _differences(old: Any, new: Any, at: str = "") -> list[str]:
    """Where two payloads differ, with both values, ignoring :data:`_NOT_COMPARED`."""
    if isinstance(old, dict) and isinstance(new, dict):
        keys = sorted((old.keys() | new.keys()) - _NOT_COMPARED)
        return [d for k in keys for d in _differences(old.get(k), new.get(k), f"{at}.{k}")]
    if isinstance(old, list) and isinstance(new, list) and len(old) == len(new):
        pairs = enumerate(zip(old, new, strict=True))
        return [d for i, (a, b) in pairs for d in _differences(a, b, f"{at}[{i}]")]
    if isinstance(old, float) and isinstance(new, float):
        fitted = at.rpartition(".")[2] in _THRESHOLDS
        tolerance = _THRESHOLD_TOLERANCE if fitted else _RESCORE_TOLERANCE
        same = math.isclose(old, new, rel_tol=tolerance, abs_tol=_RESCORE_TOLERANCE)
    else:
        same = old == new
    return [] if same else [f"{at.lstrip('.')}: {old!r}, now {new!r}"]


def _mismatches(
    registration: PassedRegistration,
    run: AlarmRun,
    alarm: AlarmSet,
    catalog: Catalog,
    reference: ReferenceMeasure,
) -> list[str]:
    record = registration.record
    problems = [
        f"{what} is {found}, registered as {declared}"
        for what, found, declared in (
            ("region", alarm.region_id, record.region_id),
            ("horizon", alarm.horizon, record.horizon),
            ("minimum magnitude", alarm.target_min_magnitude, record.magnitude_min),
            ("alarm model", alarm.model_id, run.alarm_model_id),
            ("alarm model version", alarm.model_version, run.alarm_model_version),
            ("issue time", alarm.issue_time, run.issue_time),
            ("reference model", reference.model_id, run.reference_model_id),
        )
        if found != declared
    ]
    if reference.issue_time_iso is not None:
        issued = datetime.fromisoformat(reference.issue_time_iso)
        if issued != run.issue_time:
            problems.append(f"reference issued at {issued}, registered as {run.issue_time}")
    above = [
        e.id
        for e in target_events(alarm, catalog)
        if e.mw is not None and e.mw > record.magnitude_max
    ]
    if above:
        problems.append(f"target(s) above the registered maximum magnitude: {', '.join(above)}")
    if record.alarm_rate is not None:
        problems.extend(_alarm_rate_problem(alarm, reference, record.alarm_rate))
    return problems


def _alarm_rate_problem(alarm: AlarmSet, reference: ReferenceMeasure, declared: float) -> list[str]:
    """The operating point must be the first on the trajectory to cover the declared fraction.

    Cells are discrete, so the covered fraction lands at or a little above the declared one. It
    may exceed it only by cells that could not be left out: those sharing the lowest alarmed value.
    """
    if alarm.declared_threshold is None:
        return [f"no operating point declared; registered alarm fraction is {declared}"]
    if reference.cell_origins != alarm.cell_origins:
        return []  # the scorer refuses this itself, with the better message
    values = alarm.values()
    alarmed = values >= alarm.declared_threshold
    covered = float(reference.probabilities[alarmed].sum())
    if not alarmed.any():
        return [f"the alarm covers no cell; registered alarm fraction is {declared}"]
    last = alarmed & (values == float(np.min(values[alarmed])))
    without_last = covered - float(reference.probabilities[last].sum())
    if covered < declared - _MASS_TOLERANCE or without_last >= declared + _MASS_TOLERANCE:
        return [f"alarm fraction is {covered:.4g}, registered as {declared}"]
    return []

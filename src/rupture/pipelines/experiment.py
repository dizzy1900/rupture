"""Scoring a registered experiment. There is no unregistered way through this module (ADR-0056).

:func:`score_registered_alarm` asks for the experiment's id, not for its registration, and checks
the committed file itself before the scorer is called. A missing, uncommitted, edited, amended or
unverifiable registration raises
:class:`~rupture.preregistration.check.RegistrationRefusedError`, and so does an alarm that is not
the one registered: another region, window length, magnitude threshold or alarm fraction. The
test's alpha and target power are read from the registration, so they cannot be passed in.

**What this does not guard.** :mod:`rupture.scoring` stays importable on its own, by design
(ADR-0061): a caller who uses the scorer directly gets a number with no registration attached.
``validate-alarm`` does exactly that, because it checks machinery and claims nothing. What such a
number cannot become is an ``experiments/<id>/result.json``: ``validate-prereg`` refuses one that
does not name a passing registration. The rate-forecast schedules (``rupture evaluate schedule``
and the challenger runs) predate ADR-0056 and are not routed through here.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from rupture.domain.alarm import AlarmScore, AlarmSet
from rupture.domain.catalog import Catalog
from rupture.preregistration.check import (
    PassedRegistration,
    RegistrationRefusedError,
    require_passing,
)
from rupture.preregistration.load import EXPERIMENTS_DIRNAME, RESULT_FILENAME
from rupture.scoring.alarm import DEFAULT_SIMULATIONS, target_events
from rupture.scoring.reference import ReferenceMeasure, uniform_like
from rupture.scoring.registry import scorer_for

_MASS_TOLERANCE = 1e-9


@dataclass(frozen=True, slots=True)
class ExperimentResult:
    """A score, its uniform contrast, and the registration both were computed under."""

    registration: PassedRegistration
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
            "score": json.loads(self.score.model_dump_json()),
            "uniform_contrast": contrast,
        }


def score_registered_alarm(
    repo_root: Path,
    experiment_id: str,
    alarm: AlarmSet,
    catalog: Catalog,
    reference: ReferenceMeasure,
    *,
    n_simulations: int = DEFAULT_SIMULATIONS,
    seed: int | None = None,
) -> ExperimentResult:
    """Score ``alarm`` under its registration, or refuse before anything is computed."""
    registration = require_passing(repo_root, experiment_id)
    record = registration.record
    scorer = scorer_for(record.arm).scorer
    problems = _mismatches(registration, alarm, catalog, reference)
    if problems:
        msg = f"{experiment_id}: this is not the registered experiment: " + "; ".join(problems)
        raise RegistrationRefusedError(msg)
    options: dict[str, Any] = {
        "alpha": record.statistical_power.alpha,
        "target_power": record.statistical_power.target_power,
        "n_simulations": n_simulations,
        "seed": seed,
    }
    return ExperimentResult(
        registration=registration,
        score=scorer(alarm, catalog, reference, **options),
        uniform_contrast=scorer(
            alarm, catalog, uniform_like(reference), as_contrast=True, **options
        ),
    )


def write_result(repo_root: Path, result: ExperimentResult) -> Path:
    """Write ``experiments/<id>/result.json``, where ``validate-prereg`` looks for it."""
    experiment_id = result.registration.record.experiment_id
    path = Path(repo_root) / EXPERIMENTS_DIRNAME / experiment_id / RESULT_FILENAME
    path.write_text(json.dumps(result.payload(), indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return path


def _mismatches(
    registration: PassedRegistration,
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
        )
        if found != declared
    ]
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

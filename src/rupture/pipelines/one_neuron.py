"""The one-neuron comparator on the AlarmSet arm, as ``experiments/one-neuron-*`` registered it.

Issue one day after the mainshock, fit :class:`OneNeuronAftershockModel` on what precedes that
instant, alarm the cells it ranks highest, and score the alarm against plain ETAS issued at the
same instant from the committed fit. Everything the registration fixes is read from it or stated
here as a constant; nothing is searched.

The model's one feature is log distance to the nearest M >= 6 event. That is not Mignan and
Broccardo's input, which was a stress metric, so no result here is a result about their model.
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from rupture.domain.alarm import AlarmSet
from rupture.domain.catalog import Catalog
from rupture.domain.preregistration import Preregistration
from rupture.models.comparators import OneNeuronAftershockModel, alarm_from_logistic
from rupture.pipelines.experiment import ExperimentResult, score_registered_alarm
from rupture.preregistration.check import RegistrationRefusedError, require_passing
from rupture.scoring.reference import ReferenceMeasure, from_forecast_grid
from rupture.services.aftershock.forecaster import AftershockForecaster, scheduled_fit_cutoff
from rupture.services.aftershock.sequences import (
    SEQUENCES,
    load_committed_fits,
    load_parent_region,
    load_sequence_catalog,
)

ISSUE_OFFSET = timedelta(days=1)
N_SIMULATIONS = 10_000
SEED = 20261224


def run_one_neuron(
    repo_root: Path, experiment_id: str, *, n_simulations: int = N_SIMULATIONS
) -> ExperimentResult:
    """Run one registered experiment. The registration is checked before any data is read."""
    record = require_passing(repo_root, experiment_id).record
    alarm, catalog, reference = build_inputs(repo_root, record)
    return score_registered_alarm(
        repo_root,
        experiment_id,
        alarm,
        catalog,
        reference,
        n_simulations=n_simulations,
        seed=SEED,
    )


def build_inputs(
    repo_root: Path, record: Preregistration
) -> tuple[AlarmSet, Catalog, ReferenceMeasure]:
    """The alarm, the target catalogue and the ETAS reference for ``record``'s region."""
    if record.alarm_rate is None:
        msg = f"{record.experiment_id}: no alarm_rate declared"
        raise RegistrationRefusedError(msg)
    forecaster = AftershockForecaster()  # plain ETAS at the settings of the published reports
    for spec in SEQUENCES.values():
        region = forecaster.zone(spec.mainshock, load_parent_region(spec, repo_root))
        if region.id == record.region_id:
            break
    else:
        msg = f"{record.experiment_id}: no committed sequence has region {record.region_id!r}"
        raise RegistrationRefusedError(msg)

    catalog = load_sequence_catalog(spec, repo_root)
    issue_time = spec.mainshock.origin_time + ISSUE_OFFSET
    cutoff = scheduled_fit_cutoff(spec.mainshock.origin_time, issue_time).isoformat()
    fits = load_committed_fits(spec, repo_root)
    if cutoff not in fits:
        msg = f"{record.experiment_id}: no committed ETAS fit at {cutoff}; it is not refitted here"
        raise FileNotFoundError(msg)
    history = catalog.before(issue_time)
    grid = forecaster.issue(
        history=history,
        region=region,
        mainshock=spec.mainshock,
        fit=fits[cutoff],
        issue_time=issue_time,
        horizon=record.horizon,
    ).grid
    reference = from_forecast_grid(grid, min_magnitude=region.target_min_magnitude)

    model = OneNeuronAftershockModel()
    model.fit(catalog, region, issue_time)
    alarm = alarm_from_logistic(
        model,
        history,
        tau=record.alarm_rate,
        reference=reference,
        issue_time=issue_time,
        horizon=record.horizon,
        target_min_magnitude=region.target_min_magnitude,
    )
    return alarm, catalog, reference

"""The sequence measurement on real rows (ADR-0106). **It refuses today, whatever is committed.**

::

    python -m rupture.pipelines.sequence_run settings --limit 0.98
    python -m rupture.pipelines.sequence_run measure --experiment ID --benchmark DIR

``settings`` prints what would run and its sha256, and reads nothing. ``measure`` starts only if

* a scorer for a continuous-time log score has been registered (ADR-0055 decision 2). None has, so
  :data:`SCORER` is None, and only a reviewed change to this file can alter that;
* ``experiments/<ID>/preregistration.yaml`` is committed and passes (ADR-0056);
* ``run-settings.json`` beside it was committed with it, equals what would run, and its sha256 is
  in the registration's ``scoring_rule``;
* the code that would run is the code in git, and there is no result yet.

Only then is a row read, and only through ``load_before_cut``, which stops at 1998-01-01. The result
describes: it calls nothing better. C1 and C3 (ADR-0101) are not laid beside it here.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from rupture.adapters.catalogs.earthquakenpp import DATASETS, LOCAL_DIR
from rupture.domain import HELMSTETTER_2006
from rupture.domain.common import sha256_hex
from rupture.domain.preregistration import PrimaryMetric
from rupture.domain.recorded_events import WORKFLOW_READ_END, BinnedMagnitudeLaw, CompletenessCurve
from rupture.pipelines.calculated_comparison import ComparisonRefusedError, git
from rupture.pipelines.first_fit_order import ORDER, RUN_AT_LEAST, next_start
from rupture.pipelines.first_fit_run import (
    ANY,
    M_TOP,
    Limits,
    StoppedError,
    running_code,
    scored_rows,
)
from rupture.pipelines.first_fit_run import (
    describe as describe_fit,
)
from rupture.pipelines.recipe_comparison_run import (
    Budget,
    Stages,
    StagesRemainError,
    _runs_from,
)
from rupture.pipelines.recorded_event_data import (
    FIT_END,
    FIT_START,
    RecordedRows,
    benchmark_region,
    load_before_cut,
    requires_cut,
    to_rows,
)
from rupture.pipelines.recorded_event_fit import FREE, Model, Scored, best_of, climb
from rupture.pipelines.recorded_event_inputs import scoring_inputs
from rupture.preregistration.ancestry import GitError, blob_at
from rupture.preregistration.check import (
    PassedRegistration,
    RegistrationRefusedError,
    require_passing,
)
from rupture.preregistration.load import EXPERIMENTS_DIRNAME, RESULT_FILENAME
from rupture.scoring.recorded_event.gradient import model_at
from rupture.scoring.recorded_event.model import (
    IntensityModel,
    plain_etas,
    recorded_event_etas_i,
)
from rupture.scoring.recorded_event.sequences import (
    PSIS,
    SCALES,
    Adaptation,
    SequenceRule,
    Track,
    apply,
    describe,
    fit_adaptation,
    follow,
    highest_multiplier,
)

FloatArray = npt.NDArray[np.float64]

SCORER: str | None = None
"""The ADR that registers a scorer for a continuous-time log score. There is none."""
SETTINGS = "run-settings.json"
SCHEMA = "sequence-measurement/0.1.0"
DATASET = "ComCat_25"
LIMITS: Mapping[str, float | None] = {"none": None, "0.98": 0.98}
FITTED: tuple[Model, ...] = ("E0", "E1")
SETTLED = "maximum supported by two starts"
LEAST_SEQUENCES = 30
CEILING_HOURS = 6.0
WORK = Path("data/interim")
COMMITTED = ("src", "uv.lock")


class NoScorerError(ComparisonRefusedError):
    """No scorer is registered for what this module would compute."""


# ------------------------------------------------------------------ the settings and the refusals
def settings_of(limit: str) -> dict[str, Any]:
    """Everything that decides what the run does. The one setting here is the limit:
    the base (E1) and the curve (published, 2006) are fixed in this code, so that another choice of
    the owner's needs a change of it."""
    if limit not in LIMITS:
        msg = f"the limit is one of {', '.join(LIMITS)}, not {limit!r}"
        raise ComparisonRefusedError(msg)
    return {
        "schema": SCHEMA,
        "protocol": "ADR-0106",
        "dataset": DATASET,
        "dataset_sha256": DATASETS[DATASET].sha256,
        "sources_from": DATASETS[DATASET].auxiliary_start.isoformat(),
        "fitted_on": [FIT_START.isoformat(), FIT_END.isoformat()],
        "scored_on": [FIT_END.isoformat(), WORKFLOW_READ_END.isoformat()],
        "base": "E1",
        "beside_it": ["E0"],
        "not_beside_it": ["C1", "C3"],
        "starts": {m: list(ORDER[m]) for m in FITTED},
        "curve": [HELMSTETTER_2006.offset, HELMSTETTER_2006.decay],
        "curve_is": "a published constant of 2006, not fitted on the fitted span (ADR-0106)",
        "maximum_magnitude": M_TOP,
        "rule": json.loads(json.dumps(asdict(SequenceRule()))),
        "scales": list(SCALES),
        "psis": list(PSIS),
        "limit_on_branching": limit,
        "fewer_sequences_than_this_are_said_to_be_few": LEAST_SEQUENCES,
        "ceiling_processor_hours": CEILING_HOURS,
        "code": running_code(),
    }


def settings_text(settings: Mapping[str, Any]) -> str:
    return json.dumps(settings, indent=1, sort_keys=True) + "\n"


@dataclass(frozen=True, slots=True)
class Ready:
    """A run that may start: nothing in it has read a row."""

    root: Path
    experiment: str
    registration: PassedRegistration
    settings: dict[str, Any]


def check_ready(root: Path, experiment: str) -> Ready:
    """The settings of a committed registration, or a refusal. Reads no catalogue."""
    if SCORER is None:
        msg = "no scorer is registered for a continuous-time log score (ADR-0055 decision 2)"
        raise NoScorerError(msg)
    registration = require_passing(root, experiment)
    record = registration.record
    folder = root / EXPERIMENTS_DIRNAME / experiment
    path = folder / SETTINGS
    try:
        text = path.read_bytes()
        same = blob_at(root, registration.registration_commit, _git_path(root, path)) == text
    except (OSError, GitError):
        text, same = b"", False
    if not same:
        msg = f"{experiment}: {SETTINGS} is not the one committed with the registration"
        raise ComparisonRefusedError(msg)
    problems = []
    if f"{SETTINGS} sha256 {sha256_hex(text)}" not in " ".join(record.scoring_rule.split()):
        problems.append(f"scoring_rule does not name the sha256 of {SETTINGS}")
    held = json.loads(text)
    runs = settings_of(str(held.get("limit_on_branching")))
    problems += [
        f"{k}: registered {held.get(k)!r}, would run {runs.get(k)!r}"
        for k in sorted({*held, *runs})
        if held.get(k) != runs.get(k)
    ]
    region = benchmark_region(DATASET)
    for name, given, wanted in (
        ("region_id", record.region_id, region.id),
        ("magnitude_min", record.magnitude_min, region.target_min_magnitude),
        ("magnitude_max", record.magnitude_max, M_TOP),
        ("horizon", record.horizon, timedelta(days=SequenceRule().days)),
        ("primary_metric", record.primary_metric, PrimaryMetric.NO_SKILL_CLAIM),
        ("alarm_run", record.alarm_run, None),
        ("rate_run", record.rate_run, None),
        ("recipe_run", record.recipe_run, None),
    ):
        if given != wanted:
            problems.append(f"{name}: registered {given!r}, would run {wanted!r}")
    if record.as_of < WORKFLOW_READ_END:
        problems.append(f"as_of {record.as_of} is before the last row that would be scored")
    result = folder / RESULT_FILENAME
    if result.exists() or git(root, "log", "--all", "--format=%H", "--", _git_path(root, result)):
        problems.append("it already has a result, here or in git, which is never overwritten")
    if changed := git(root, "status", "--porcelain", "--", *COMMITTED):
        problems.append(f"uncommitted code:\n{changed}")
    if not _runs_from(root):
        problems.append(f"the code that would run is not the one in {root}")
    if problems:
        msg = f"{experiment}: this is not the registered measurement: " + "; ".join(problems)
        raise ComparisonRefusedError(msg)
    return Ready(root, experiment, registration, runs)


def _git_path(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


# ------------------------------------------------------------------ the rows
def load_rows(ready: Ready, benchmark: Path) -> RecordedRows:
    """Every row before 1998-01-01, in days from 1971-01-01, for a run that may start."""
    end = min(datetime.fromisoformat(ready.settings["scored_on"][1]), WORKFLOW_READ_END)
    catalog = load_before_cut(DATASET, before=end, local_root=benchmark)
    return to_rows(catalog, benchmark_region(DATASET), DATASET, DATASETS[DATASET].auxiliary_start)


@requires_cut
def rows_to_fit(rows: RecordedRows) -> Scored:
    """What the two models are fitted on. The rows from 1990 on are gone before a fit sees them."""
    n = int(np.searchsorted(rows.days, rows.day_of(FIT_END), side="left"))
    early = RecordedRows(
        dataset=rows.dataset, origin=rows.origin, days=rows.days[:n],
        longitudes=rows.longitudes[:n], latitudes=rows.latitudes[:n],
        magnitudes=rows.magnitudes[:n], bin_index=rows.bin_index[:n],
    )  # fmt: skip
    return scored_rows(early, FIT_START, FIT_END)


def fit_models(scored: Scored, stages: Stages, limits: Limits) -> dict[str, dict[str, Any]]:
    """E0 and E1 by the starts of ADR-0097, each start one stage."""
    out: dict[str, dict[str, Any]] = {}
    for model in FITTED:
        base = plain_etas(ANY) if model == "E0" else recorded_event_etas_i(ANY)
        out[model] = {}
        while (name := next_start(ORDER[model], out[model], RUN_AT_LEAST[model])) is not None:
            held = stages.read(f"{model}-{name}.npz")
            if held is None:
                limits.check(stages.folder, f"start {name} of {model}")
                with stages.timed():
                    made = climb(base, scored.start(name, model), scored, FREE[model])
                stages.write(f"{model}-{name}.npz", made)
                held = made, {}
            out[model][name] = held[0]
    return out


# ------------------------------------------------------------------ the measurement
@requires_cut
def measure(
    rows: RecordedRows,
    law: BinnedMagnitudeLaw,
    models: tuple[IntensityModel, IntensityModel],
    days: tuple[float, float, float],
    limit: float | None,
) -> dict[str, Any]:
    """A less B on the sequences after ``days[1]``, with everything fitted on those before it.

    ``models`` are E0 and E1; ``days`` are the start of the fitted span, its end, and the end of
    the rows.
    """
    since, split, end = days
    if rows.origin is not None and (
        law.fitted_before is None or rows.day_of(law.fitted_before) > split
    ):
        msg = "the magnitude law was not fitted on rows before the split alone"
        raise ValueError(msg)
    e0, e1 = models
    curve = CompletenessCurve(coefficients=HELMSTETTER_2006, sigma=0.0)
    given = scoring_inputs(
        rows, benchmark_region(DATASET), law=law, curve=curve, window=(since, end), in_sample=True
    )
    span = (since, end)
    made = follow(e1, given.catalogue, law, given.steps, given.geometry, span)
    plain = follow(e0, given.catalogue, law, given.steps, given.geometry, span)
    first = float(given.catalogue.days[0])
    highest = None if limit is None else highest_multiplier(e1, law, limit, split - first)
    fitted = [t for t in made.tracks if t.sequence.closes <= split]
    if not fitted:
        msg = "no sequence closes inside the fitted span: nothing can be fitted"
        raise StoppedError(msg)
    a = fit_adaptation(fitted, highest)
    pairs = [
        (t, p) for t, p in zip(made.tracks, plain.tracks, strict=True) if t.sequence.opens > split
    ]
    told = describe([t for t, _ in pairs], a, law)
    targets = max(told["targets"], 1)
    unadapted = Adaptation(a.factors)
    return {
        "fitted_sequences": len(fitted),
        "factors": list(a.factors),
        "scale": a.scale,
        "psi": a.psi,
        "highest_multiplier": highest,
        "a_less_b": told,
        "a_less_e0_a_target": sum(over_e0(t, p, a) for t, p in pairs) / targets,
        "b_less_e0_a_target": sum(over_e0(t, p, unadapted) for t, p in pairs) / targets,
        "few_sequences": told["sequences"] < LEAST_SEQUENCES,
    }


def over_e0(track: Track, plain: Track, a: Adaptation) -> float:
    """The score of ``a`` on one sequence less plain ETAS's there: same targets, same zone."""
    if not np.array_equal(track.target_row, plain.target_row):
        msg = "the two models were followed over different targets"
        raise RuntimeError(msg)
    made = apply(track, a, keep=True)
    assert made.multiplier is not None
    assert made.spent is not None
    on = track.target_scored
    rates = np.log(track.background + made.multiplier * track.rate) - np.log(
        plain.background + plain.rate
    )
    counts = track.ground + made.spent - plain.ground - plain.exposure
    return float(rates[on].sum() - counts[track.scored].sum())


def run(root: Path, experiment: str, benchmark: Path, budget_seconds: float | None = None) -> Path:
    """The registered measurement, once, or on from where it stopped."""
    root = root.resolve()
    ready = check_ready(root, experiment)
    registration = ready.registration
    binding = {
        "code": ready.settings["code"],
        "plan": {
            "experiment": experiment,
            "registration_sha256": registration.sha256,
            "settings_sha256": sha256_hex(settings_text(ready.settings)),
        },
    }
    folder = root / WORK / experiment
    folder.mkdir(parents=True, exist_ok=True)
    stages = Stages(folder, binding, CEILING_HOURS)
    rows = load_rows(ready, benchmark)
    scored = rows_to_fit(rows)
    fits = fit_models(scored, stages, Limits(Budget(budget_seconds, time.monotonic())))
    told = {m: describe_fit(m, f, scored) for m, f in fits.items()}
    payload: dict[str, Any] = {
        "schema": SCHEMA,
        "experiment_id": experiment,
        "preregistration_commit": registration.registration_commit,
        "preregistration_sha256": registration.sha256,
        "ancestry": str(registration.ancestry),
        "code_commit": git(root, "rev-parse", "HEAD"),
        "settings": ready.settings,
        "registered_scoring_rule": registration.record.scoring_rule,
        "registered_baseline": registration.record.reference_baseline,
        "models": told,
        "measurement": None,
        "stopped": None,
        "note": (
            "Rupture research output, not an operational alert. A description, not a verdict: no "
            "rule supports calling either model better (ADR-0102). Where the registration's words "
            "and the settings differ, the settings are what ran."
        ),
    }
    unsettled = [m for m in FITTED if told[m]["state"] != SETTLED]
    if unsettled:
        payload["stopped"] = f"the fit of {' and '.join(unsettled)} did not settle"
    else:
        blank = {"E0": plain_etas(ANY), "E1": recorded_event_etas_i(ANY)}
        e0, e1 = (model_at(blank[m], fits[m][best_of(fits[m])]["x"]) for m in FITTED)
        with stages.timed():
            payload["measurement"] = measure(
                rows,
                scored.law,
                (e0, e1),
                (rows.day_of(FIT_START), rows.day_of(FIT_END), rows.day_of(WORKFLOW_READ_END)),
                LIMITS[ready.settings["limit_on_branching"]],
            )
    payload["processor_hours"] = round(stages.spent() / 3600.0, 2)
    path = root / EXPERIMENTS_DIRNAME / experiment / RESULT_FILENAME
    text = json.dumps(payload, indent=1, sort_keys=True, allow_nan=False) + "\n"
    with path.open("x", encoding="utf-8") as file:  # never over an existing result
        file.write(text)
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sequence_run", description=__doc__)
    parser.add_argument("what", choices=("settings", "measure"))
    parser.add_argument("--root", type=Path, default=Path())
    parser.add_argument("--limit", choices=tuple(LIMITS), default="none")
    parser.add_argument("--experiment", default="")
    parser.add_argument("--benchmark", type=Path, default=LOCAL_DIR)
    parser.add_argument("--budget-seconds", type=float)
    given = parser.parse_args(argv)
    try:
        if given.what == "settings":
            text = settings_text(settings_of(given.limit))
            sys.stdout.write(text)
            sys.stderr.write(f"{SETTINGS} sha256 {sha256_hex(text)}\n")
            return 0
        path = run(given.root, given.experiment, given.benchmark, given.budget_seconds)
    except StagesRemainError as left:
        sys.stderr.write(f"not finished: {left}. Run it again\n")
        return 3
    except (ComparisonRefusedError, RegistrationRefusedError) as refused:
        sys.stderr.write(f"refused: {refused}\n")
        return 2
    except StoppedError as stopped:
        sys.stderr.write(f"stopped, and what is finished is kept: {stopped}\n")
        return 4
    sys.stdout.write(f"{path}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

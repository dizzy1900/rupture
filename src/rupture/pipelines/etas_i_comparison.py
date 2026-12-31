"""ETAS-I against plain ETAS on one schedule, with calculated counts on both sides (ADR-0089).

One region is one experiment, ``experiments/etas-i-vs-etas-<region>``. Both models are fitted at the
same cutoffs to the same training events, issue every window from the same history by the same
:class:`~rupture.pipelines.calculated_comparison.CountRule`, and are scored on the same targets.
ETAS-I (ADR-0073) differs in one thing: the declared ``Mc(t)`` and the source weights it implies.

**Without a maximum magnitude** the arms are ``etas-i-mizrahi`` and ``etas-mizrahi``. The weight
``xi + 1`` enters the calculated mean as a factor on each observed source.

**With one**, both arms are the models of ADR-0093 (proposed), ``etas-i-mizrahi-bounded`` and
``etas-mizrahi-bounded``: one declared maximum in both fits and both forecasts, so that the arms
still differ in ETAS-I alone. The registration has to name those models. Plain ETAS bounded in the
forecast only, which the replays use, is not an arm here: its ``beta`` is estimated for magnitudes
without a limit, and the other arm's is not.

**What is refused**, before any window is scored: a fit that did not converge, a law that needs a
maximum magnitude and has none, a law not below its declared ceilings, a maximum off the magnitude
grid or below the smallest target, an event above it, a fit made with another maximum than the
declared one, two fits that do not share their training events and settings, a catalogue that is not
the registered one or ends before the schedule does, and an experiment without a committed
registration. No result is written when a run is refused.

**What the registration check does not cover.** ``as_of`` is only required not to precede the end of
the schedule. The prose fields are for a reader. The EM's starting point and its limits (200
iterations, ``max_seconds``) are fixed in this code, not registered; the time limit can decide
whether a fit converges, and a fit that does not is refused.

The result holds totals, log rates, scores, counts and fitted values. It holds no catalogue row.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from rupture.adapters.forecasting.etas_bounded import BoundedETAS
from rupture.adapters.forecasting.etas_mizrahi import (
    FIT_RESULT_FILE,
    MizrahiETAS,
    archive_dir,
)
from rupture.domain import (
    HELMSTETTER_2006,
    Catalog,
    FitResult,
    Region,
    StaiCoefficients,
    format_horizon,
)
from rupture.pipelines import io
from rupture.pipelines.calculated_comparison import (
    ComparisonRefusedError,
    CountRule,
    catalogue_content_hash,
    check_law,
    describe,
    exact_log_rates,
    git,
    issue,
    pooling,
    refuse_mismatched,
    refuse_other_mc,
    run_problems,
    window_problems,
)
from rupture.pipelines.evaluate import target_slice
from rupture.pipelines.fit_etas import fit_etas
from rupture.pipelines.run_forecast import history_for
from rupture.pipelines.schedule import RefitPolicy, check_fit_training, refit_boundaries
from rupture.pipelines.simulation_noise import REGIONS as CATALOGUES
from rupture.preregistration.check import PassedRegistration, require_passing
from rupture.preregistration.load import EXPERIMENTS_DIRNAME, RESULT_FILENAME

SCHEMA = "etas-i-comparison/1.0.0"
COMMITTED_INPUTS = ("src", "data/regions")
Fitted = Mapping[datetime, MizrahiETAS]
"""One model per fit cutoff, each holding that cutoff's fit."""


@dataclass(frozen=True, slots=True)
class ComparisonPlan:
    """Everything the comparison fixes before it runs."""

    fit_cutoff: datetime
    first_issue: datetime
    horizon: timedelta
    n_windows: int
    refit: RefitPolicy
    mc: float
    auxiliary_years: float
    incompleteness: StaiCoefficients
    counts: CountRule
    max_seconds: float = 21600.0

    def __post_init__(self) -> None:
        if self.n_windows < 1 or self.horizon <= timedelta(0):
            msg = "a schedule needs at least one window of positive length"
            raise ValueError(msg)
        if self.fit_cutoff > self.first_issue:
            msg = "the first fit cutoff must not lie after the first issue time"
            raise ValueError(msg)

    def issues(self) -> list[datetime]:
        return [self.first_issue + k * self.horizon for k in range(self.n_windows)]

    @property
    def end(self) -> datetime:
        return self.first_issue + self.n_windows * self.horizon

    def cutoffs(self) -> list[datetime]:
        return [
            self.fit_cutoff,
            *refit_boundaries(self.refit, self.fit_cutoff, self.issues()[-1]),
        ]

    def model(self, *, incomplete: bool) -> MizrahiETAS:
        """An unfitted arm. The declared ``Mc(t)`` is the only setting the two do not share."""
        settings: dict[str, Any] = {
            "auxiliary_years": self.auxiliary_years,
            "max_seconds": self.max_seconds,
            "incompleteness": self.incompleteness if incomplete else None,
        }
        largest = self.counts.maximum_magnitude
        if largest is None:
            return MizrahiETAS(**settings)
        try:
            return BoundedETAS(m_max=largest, **settings)
        except ValueError as exc:
            raise ComparisonRefusedError(str(exc)) from exc

    def record(self) -> dict[str, Any]:
        return {
            "fit_cutoffs": [c.isoformat() for c in self.cutoffs()],
            "first_issue": self.first_issue.isoformat(),
            "schedule_end": self.end.isoformat(),
            "horizon": format_horizon(self.horizon),
            "n_windows": self.n_windows,
            "refit": self.refit,
            "mc": self.mc,
            "auxiliary_years": self.auxiliary_years,
            "incompleteness": self.incompleteness.model_dump(mode="json"),
        }


# ---------------------------------------------------------------------------- refusals
def check_support(plan: ComparisonPlan, region: Region) -> None:
    """Refuse a declared maximum that neither arm could use. Reads no catalogue."""
    largest = plan.counts.maximum_magnitude
    if largest is not None:
        width = region.magnitude_bin_width
        bins = (largest - plan.mc) / width
        if not math.isfinite(largest) or abs(bins - round(bins)) > 1e-6:
            msg = f"maximum magnitude {largest} is not the centre of a {width} bin above {plan.mc}"
            raise ComparisonRefusedError(msg)
        smallest = region.target_min_magnitude
        if largest < max(smallest, plan.mc + width):
            msg = f"maximum magnitude {largest} is below the smallest target {smallest} or the cut"
            raise ComparisonRefusedError(msg)
    plan.counts.settings()


def refuse_events_above(catalog: Catalog, region: Region, plan: ComparisonPlan) -> None:
    """An event above the declared maximum, target or not, refuses the run before any fit."""
    largest = plan.counts.maximum_magnitude
    if largest is None:
        return
    edge = largest + region.magnitude_bin_width / 2
    inside = MizrahiETAS.training_slice(catalog, region, plan.end, plan.mc)
    n = sum(e.mw is not None and e.mw >= edge for e in inside.events)
    if n:
        msg = f"{n} event(s) before {plan.end.isoformat()} lie above the maximum {largest}"
        raise ComparisonRefusedError(msg)


_SHARED = (
    "auxiliary_start",
    "timewindow_start",
    "timewindow_end",
    "delta_m",
    "coppersmith_multiplier",
    "theta_0",
    "beta_fixed",
    "maximum_magnitude",
)


def refuse_different_fits(candidate: FitResult, reference: FitResult) -> None:
    """The two arms must have been fitted to the same events, up to the same cutoff, alike."""
    names = ("region_id", "fit_cutoff", "training_catalog_hash", "n_events", "mc", "model_version")
    differ = [n for n in names if getattr(candidate, n) != getattr(reference, n)]
    differ += [n for n in _SHARED if candidate.diagnostics.get(n) != reference.diagnostics.get(n)]
    if differ:
        msg = (
            f"the fits of {candidate.model_id} and {reference.model_id} at "
            f"{candidate.fit_cutoff.isoformat()} are not comparable: different {', '.join(differ)}"
        )
        raise ComparisonRefusedError(msg)


def _refuse_short_catalogue(catalog: Catalog, plan: ComparisonPlan) -> None:
    """A schedule running past the catalogue would score missing events as quiet windows."""
    end = catalog.bounds.end_time if catalog.bounds else catalog.max_origin_time()
    if end is None or end < plan.end:
        reached = "nothing" if end is None else end.isoformat()
        msg = f"the catalogue reaches {reached}, the schedule ends {plan.end.isoformat()}"
        raise ComparisonRefusedError(msg)


# ---------------------------------------------------------------------------- fits
def fit_arm(
    catalog: Catalog, region: Region, plan: ComparisonPlan, work_dir: Path, *, incomplete: bool
) -> dict[datetime, MizrahiETAS]:
    """One arm at every cutoff. A fit found in ``work_dir`` is used only if it is this very one."""
    refuse_other_mc(region, plan.mc)
    content = catalogue_content_hash(catalog)
    out: dict[datetime, MizrahiETAS] = {}
    for cutoff in plan.cutoffs():
        model = plan.model(incomplete=incomplete)
        path = archive_dir(work_dir, region.id, cutoff, model.model_id) / FIT_RESULT_FILE
        inputs_file = path.with_name(FIT_INPUTS_FILE)
        inputs = _fit_inputs(model, region, cutoff, plan.mc, content)
        if path.exists():
            _refuse_stale_fit(inputs_file, inputs)
            fit = FitResult.model_validate_json(path.read_text(encoding="utf-8"))
            trained = MizrahiETAS.training_slice(catalog, region, cutoff, plan.mc).event_hash()
            _refuse_swapped_fit(path, fit, inputs, trained)
            model.load_fit(fit, region)
        else:
            # written first, so that an interrupted fit leaves no fit without its inputs
            path.parent.mkdir(parents=True, exist_ok=True)
            inputs_file.write_text(json.dumps(inputs, indent=1, sort_keys=True), encoding="utf-8")
            fit_etas(
                catalog,
                region,
                cutoff,
                baselines_dir=work_dir,
                mc=plan.mc,
                model=model,
                kind="refit",
            )
        out[cutoff] = model
    return out


FIT_INPUTS_FILE = "comparison_inputs.json"


def _fit_inputs(
    model: MizrahiETAS, region: Region, cutoff: datetime, mc: float, content: str
) -> dict[str, Any]:
    """Everything a fit depends on, written beside it and compared before it is used again."""
    law = model.incompleteness
    inputs = {
        "model_id": model.model_id,
        "model_version": model.model_version,
        "fit_cutoff": cutoff.isoformat(),
        "catalog_content_hash": content,
        "region": region.model_dump(mode="json"),
        "mc": mc,
        "auxiliary_years": model.auxiliary_years,
        "coppersmith_multiplier": model.coppersmith_multiplier,
        "fixed_beta": model.fixed_beta,
        "theta_0": model.theta_0,
        "max_iterations": model.max_iterations,
        "max_seconds": model.max_seconds,
        "incompleteness": None if law is None else law.model_dump(mode="json"),
        "maximum_magnitude": model.m_max,
    }
    out: dict[str, Any] = json.loads(json.dumps(inputs))
    return out


def _refuse_swapped_fit(
    path: Path, fit: FitResult, inputs: Mapping[str, Any], trained: str
) -> None:
    """The fit's own record must agree with the inputs beside it: either file can be replaced."""
    said = fit.diagnostics
    pairs = {
        "model_id": (fit.model_id, inputs["model_id"]),
        "model_version": (fit.model_version, inputs["model_version"]),
        "fit_cutoff": (fit.fit_cutoff.isoformat(), inputs["fit_cutoff"]),
        "mc": (fit.mc, inputs["mc"]),
        "training events": (fit.training_catalog_hash, trained),
        "auxiliary_years": (said.get("auxiliary_years"), inputs["auxiliary_years"]),
        "coppersmith_multiplier": (
            said.get("coppersmith_multiplier"),
            inputs["coppersmith_multiplier"],
        ),
        "fixed_beta": (said.get("beta_fixed"), inputs["fixed_beta"] is not None),
        "theta_0": (said.get("theta_0"), inputs["theta_0"]),
        "incompleteness": (
            (said.get("incompleteness") or {}).get("coefficients"),
            inputs["incompleteness"],
        ),
        "maximum_magnitude": (said.get("maximum_magnitude"), inputs["maximum_magnitude"]),
    }
    wrong = [name for name, (held, needed) in pairs.items() if held != needed]
    if wrong:
        msg = f"{path} was not made from the inputs beside it: different {', '.join(wrong)}"
        raise ComparisonRefusedError(msg)


def _refuse_stale_fit(inputs_file: Path, needed: Mapping[str, Any]) -> None:
    if not inputs_file.exists():
        msg = f"the fit in {inputs_file.parent} does not say what it was made from. Move it away"
        raise ComparisonRefusedError(msg)
    held = json.loads(inputs_file.read_text(encoding="utf-8"))
    wrong = sorted(k for k in held.keys() | needed.keys() if held.get(k) != needed.get(k))
    if wrong:
        msg = (
            f"the fit in {inputs_file.parent} is not the one this comparison needs: different "
            f"{', '.join(wrong)}. Move it away"
        )
        raise ComparisonRefusedError(msg)


def _fit_row(fit: FitResult, law: Mapping[str, Any]) -> dict[str, Any]:
    incompleteness = fit.diagnostics.get("incompleteness") or {}
    return {
        "model_id": fit.model_id,
        "model_version": fit.model_version,
        "fit_cutoff": fit.fit_cutoff.isoformat(),
        "parameter_snapshot_hash": fit.parameter_snapshot_hash,
        "training_catalog_hash": fit.training_catalog_hash,
        "n_events": fit.n_events,
        "mc": fit.mc,
        "parameters": fit.parameters,
        "law": dict(law),
        "iterations": fit.diagnostics.get("iterations"),
        "at_bound": fit.diagnostics.get("at_bound"),
        "maximum_magnitude": fit.diagnostics.get("maximum_magnitude"),
        "n_events_above_background_mc": incompleteness.get("n_events_above_background_mc"),
        "n_events_below_their_mc_current": incompleteness.get("n_events_below_their_mc_current"),
    }


# ---------------------------------------------------------------------------- the comparison
def compare(
    catalog: Catalog,
    region: Region,
    plan: ComparisonPlan,
    candidate: Fitted,
    reference: Fitted,
    *,
    judging_rule: str | None = None,
) -> dict[str, Any]:
    """Score ``candidate`` minus ``reference`` over the whole schedule, or refuse all of it.

    Every fit's law is checked before the first window is issued, so a refusal never depends on how
    the scores were turning out.
    """
    check_support(plan, region)
    _refuse_short_catalogue(catalog, plan)
    refuse_events_above(catalog, region, plan)
    cutoffs = plan.cutoffs()
    fits: list[dict[str, Any]] = []
    for cutoff in cutoffs:
        pair = []
        for arm in (candidate, reference):
            fit = arm[cutoff].fit_result if cutoff in arm else None
            if fit is None or fit.fit_cutoff != cutoff:
                msg = f"an arm holds no fit at the cutoff {cutoff.isoformat()}"
                raise ComparisonRefusedError(msg)
            check_fit_training(fit)
            _refuse_other_maximum(fit, plan)
            fits.append(_fit_row(fit, check_law(fit, region, plan.counts, plan.horizon)))
            pair.append(fit)
        refuse_different_fits(*pair)
        if pair[0].mc != plan.mc:
            msg = f"the fits use mc {pair[0].mc}, the plan states {plan.mc}"
            raise ComparisonRefusedError(msg)
    windows = []
    for at in plan.issues():
        cutoff = max(c for c in cutoffs if c <= at)
        windows.append(_window(catalog, region, plan, at, candidate[cutoff], reference[cutoff]))
    return {
        "counts": plan.counts.record(),
        "plan": plan.record(),
        "fits": fits,
        "summary": describe(windows, judging_rule=judging_rule),
        "windows": windows,
    }


def _refuse_other_maximum(fit: FitResult, plan: ComparisonPlan) -> None:
    fitted, declared = fit.diagnostics.get("maximum_magnitude"), plan.counts.maximum_magnitude
    if fitted != declared:
        msg = (
            f"{fit.model_id} fitted at {fit.fit_cutoff.isoformat()} has maximum magnitude "
            f"{fitted or 'none'} in its fit, declared {declared or 'none'}"
        )
        raise ComparisonRefusedError(msg)


def _window(  # noqa: PLR0917 - internal
    catalog: Catalog,
    region: Region,
    plan: ComparisonPlan,
    at: datetime,
    candidate: MizrahiETAS,
    reference: MizrahiETAS,
) -> dict[str, Any]:
    history = history_for(catalog, at, plan.mc)
    first = issue(candidate, history, at, plan.horizon, plan.counts)
    second = issue(reference, history, at, plan.horizon, plan.counts)
    refuse_mismatched(first, second)
    target = target_slice(catalog, first, region)
    a, b = exact_log_rates(first, target), exact_log_rates(second, target)
    return {
        "issue_time": at.isoformat(),
        "window_end": (at + plan.horizon).isoformat(),
        "fit_cutoff": first.fit_cutoff.isoformat(),
        "history_events": len(history),
        "target_catalog_hash": target.event_hash(),
        "identical_grids": first.expected_counts == second.expected_counts,
        "pooling": pooling(a, first.total_expected(), b, second.total_expected()),
        "calculation": {"candidate": first.notes, "reference": second.notes},
    }


# ---------------------------------------------------------------------------- the experiments
MC = {"turkiye-eaf": 4.3, "nepal-himalaya": 4.4}
EXPERIMENTS: dict[str, str] = {f"etas-i-vs-etas-{region}": region for region in MC}
FIRST_ISSUE = datetime(2022, 1, 1, tzinfo=UTC)
N_WINDOWS = 55
HORIZON = timedelta(days=30)


def plan_for(region_id: str, counts: CountRule) -> ComparisonPlan:
    """The protocol schedule: 55 windows of 30 days from 2022-01-01, refitted every 1 January."""
    return ComparisonPlan(
        fit_cutoff=FIRST_ISSUE,
        first_issue=FIRST_ISSUE,
        horizon=HORIZON,
        n_windows=N_WINDOWS,
        refit="yearly",
        mc=MC[region_id],
        auxiliary_years=2.0,
        incompleteness=HELMSTETTER_2006,
        counts=counts,
    )


def check_ready(root: Path, experiment: str) -> tuple[PassedRegistration, ComparisonPlan, Region]:
    """The registration and plan to run, or a refusal. Reads no catalogue."""
    if experiment not in EXPERIMENTS:
        msg = f"unknown experiment; one of: {', '.join(EXPERIMENTS)}"
        raise ComparisonRefusedError(msg)
    region_id = EXPERIMENTS[experiment]
    registration = require_passing(root, experiment)
    record = registration.record
    run = record.rate_run
    if run is None:
        msg = f"{experiment}: the registration has no rate_run block, so it does not say how to run"
        raise ComparisonRefusedError(msg)
    region = io.load_region(root / "data" / "regions" / region_id)
    plan = plan_for(region_id, CountRule.declared(run))
    problems = window_problems(record, region, plan.horizon)
    if record.as_of < plan.end:
        problems.append(f"the schedule ends {plan.end}, after the registered as_of {record.as_of}")
    if run.catalog_content_hash is None:
        problems.append("catalog_content_hash is null, and the catalogue is not a file in git")
    problems += run_problems(
        run,
        {
            "model_id": plan.model(incomplete=True).model_id,
            "reference_model_id": plan.model(incomplete=False).model_id,
            "fit_cutoff": plan.fit_cutoff,
            "refit": plan.refit,
            "first_issue": plan.first_issue,
            "n_windows": plan.n_windows,
            "mc": plan.mc,
            "auxiliary_years": plan.auxiliary_years,
            "catalog_event_hash": CATALOGUES[region_id].catalog_event_hash,
            "mc_t_offset": plan.incompleteness.offset,
            "mc_t_decay": plan.incompleteness.decay,
        },
    )
    if modified := git(root, "status", "--porcelain", "--", *COMMITTED_INPUTS):
        problems.append(f"uncommitted inputs:\n{modified}")
    if (root / EXPERIMENTS_DIRNAME / experiment / RESULT_FILENAME).exists():
        problems.append("it already has a result, which is never overwritten")
    if problems:
        msg = f"{experiment}: this is not the registered comparison: " + "; ".join(problems)
        raise ComparisonRefusedError(msg)
    check_support(plan, region)
    refuse_other_mc(region, plan.mc)
    return registration, plan, region


def run_comparison(root: Path, experiment: str, *, catalogs_dir: Path, work_dir: Path) -> Path:
    """Run one registered comparison and write ``experiments/<id>/result.json``."""
    registration, plan, region = check_ready(root, experiment)
    run = registration.record.rate_run
    if run is None:  # pragma: no cover - check_ready has refused this
        raise ComparisonRefusedError("no rate_run block")
    catalog = io.load_catalog(catalogs_dir / region.id)
    found = catalogue_content_hash(catalog)
    if (catalog.event_hash(), found) != (run.catalog_event_hash, run.catalog_content_hash):
        msg = (
            f"the catalogue in {catalogs_dir} is not the registered one: event hash "
            f"{catalog.event_hash()}, content hash {found}"
        )
        raise ComparisonRefusedError(msg)
    refuse_events_above(catalog, region, plan)
    commit = git(root, "rev-parse", "HEAD")
    candidate = fit_arm(catalog, region, plan, work_dir, incomplete=True)
    reference = fit_arm(catalog, region, plan, work_dir, incomplete=False)
    result = compare(catalog, region, plan, candidate, reference, judging_rule=run.judging_rule)
    payload = {
        "schema": SCHEMA,
        "experiment_id": experiment,
        "registration": {
            "registration_commit": registration.registration_commit,
            "sha256": registration.sha256,
            "ancestry": str(registration.ancestry),
        },
        "code_commit": commit,
        "catalog_event_hash": catalog.event_hash(),
        "catalog_content_hash": found,
        "rate_run": run.model_dump(mode="json"),
        **result,
        "note": "Rupture research output, not an operational alert. A description, not a verdict.",
    }
    path = root / EXPERIMENTS_DIRNAME / experiment / RESULT_FILENAME
    text = json.dumps(payload, indent=1, sort_keys=True, allow_nan=False) + "\n"
    path.write_text(text, encoding="utf-8")
    return path

"""The vintage replays: which sequences, on what plan, and what must hold before one is scored.

Each experiment is one region and one schedule, registered at
``experiments/<id>/preregistration.yaml``. :func:`check_ready` lets one through only if its
registration passes the check ``validate-prereg`` and the alarm arm use
(:func:`~rupture.preregistration.check.require_passing`) and is the replay the code runs, if its
code and inputs are committed, and if it has no report yet. :func:`score` then runs it on each
availability clock and names in the payload the registration, the plan and every input file.
California's history is not in the repository; ``rupture catalog download-history
california-2018-2019`` fetches it, and a download that is not the recorded cut is refused.

**What the registration check covers.** Arm, region, horizon, minimum magnitude and the first issue
time, which the registrations state as ``as_of``. A registration with a ``rate_run`` block states
the fit cutoff, the number of windows, Mc, the auxiliary years and how counts are calculated as
well, and all of it is compared. The registrations frozen without one state those in prose only, so
nothing here compares them. They are written into the report as ``plan`` for a reader to compare.

**How counts are made.** A registration without a ``rate_run`` block runs as it always did,
simulated. The ``*-after-1d`` replays are refused without one: they never fall back to simulation
(ADR-0089).

The first six registrations are closed. Two were scored and are inconclusive; four were withdrawn
unscored, because their rule could turn an underpowered null into grounds for abandoning T1 and
because simulated ETAS rates did not converge. ``experiments/README.md`` has the account. The
``*-after-1d`` replays are their replacements. They are calculated, and stay unregistered until the
owner fills the open choices in their drafts.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from rupture.adapters.catalogs.comcat_history import AvailabilityClock, ComCatHistorySource
from rupture.adapters.catalogs.history_download import (
    MANIFEST,
    HistoryNotDownloadedError,
    NotTheRecordedCutError,
    bundle_path,
    open_history,
    require_recorded_cut,
)
from rupture.adapters.forecasting.etas_mizrahi import MODEL_ID
from rupture.adapters.sources.regions import load_region
from rupture.domain import Catalog, Event, HypothesisArm, Region, VintagePolicy
from rupture.domain.preregistration import RateRun
from rupture.pipelines.calculated_comparison import (
    ComparisonRefusedError,
    CountRule,
    git,
    run_problems,
)
from rupture.pipelines.california_fixture import FIXTURE_REL, load_fixture
from rupture.pipelines.magnitudes import SourcedMagnitude, preferred_mw
from rupture.pipelines.replay import (
    ReplayPlan,
    describe_replay,
    homogenised,
    run_replay,
    summarise,
)
from rupture.preregistration.check import (
    PassedRegistration,
    RegistrationRefusedError,
    require_passing,
)
from rupture.preregistration.load import file_sha256

N_SIMULATIONS = 200
EVALUATION_SIMULATIONS = 500
SEEDS = tuple(range(23, 33))
"""Ten seeds, for a simulated plan. The replacement replays are calculated and use none."""


@dataclass(frozen=True, slots=True)
class Sequence:
    """One region's replay inputs; the two schedules share them."""

    bundle: str
    protocol_region: str | None
    fit_cutoff: datetime
    first_mainshock: datetime
    mc: float
    auxiliary_years: float


SEQUENCES: dict[str, Sequence] = {
    # The fit of validate-asof: 2019-07-01, M >= 3 inputs.
    "california": Sequence(
        "california-2018-2019.jsonl.gz",
        None,
        datetime(2019, 7, 1, tzinfo=UTC),
        datetime(2019, 7, 4, 17, 33, 49, tzinfo=UTC),
        3.0,
        0.5,
    ),
    "turkiye": Sequence(
        "turkiye-2013-2023.jsonl.gz",
        "turkiye-eaf",
        datetime(2023, 2, 1, tzinfo=UTC),
        datetime(2023, 2, 6, 1, 17, 34, tzinfo=UTC),
        4.3,
        2.0,
    ),
    "nepal": Sequence(
        "nepal-2005-2015.jsonl.gz",
        "nepal-himalaya",
        datetime(2015, 4, 1, tzinfo=UTC),
        datetime(2015, 4, 25, 6, 11, 25, tzinfo=UTC),
        4.4,
        2.0,
    ),
}

CLOSED: dict[str, str] = {
    "vintage-replay-etas-turkiye-30d": "scored once at 23dde09; inconclusive, and not re-run",
    "vintage-replay-etas-nepal-30d": "scored once at 23dde09; inconclusive, and not re-run",
    "vintage-replay-etas-california-30d": "withdrawn unscored",
    "vintage-replay-etas-california-1d": "withdrawn unscored",
    "vintage-replay-etas-turkiye-1d": "withdrawn unscored",
    "vintage-replay-etas-nepal-1d": "withdrawn unscored",
}

EXPERIMENTS: dict[str, str] = {f"vintage-replay-etas-{name}-after-1d": name for name in SEQUENCES}

CALCULATED_ONLY = frozenset(EXPERIMENTS)
"""Experiments that are never simulated. Without a ``rate_run`` block they are refused."""


def plan_for(sequence: Sequence, run: RateRun | None = None) -> ReplayPlan:
    """Twenty-nine daily windows from the first 00:00 UTC after the first mainshock.

    A window issued before the mainshock has the same inputs in both arms or nearly so, holds most
    of the targets, and can only dilute the delta.

    ``run`` is the registration's block. With one the counts are calculated by its rule and there is
    no seed; without one they are simulated.
    """
    midnight = sequence.first_mainshock.replace(hour=0, minute=0, second=0, microsecond=0)
    return ReplayPlan(
        fit_cutoff=sequence.fit_cutoff,
        first_issue=midnight + timedelta(days=1),
        horizon=timedelta(days=1),
        n_windows=29,
        mc=sequence.mc,
        auxiliary_years=sequence.auxiliary_years,
        n_simulations=N_SIMULATIONS if run is None else None,
        seeds=SEEDS if run is None else (),
        evaluation_simulations=EVALUATION_SIMULATIONS if run is None else None,
        counts=None if run is None else CountRule.declared(run),
    )


INPUT_PATHS = (
    "src",
    "data/regions",
    "data/fixtures",
    FIXTURE_REL.as_posix(),
    MANIFEST.as_posix(),
)
"""Everything that sets a replay's numbers. An uncommitted edit under any of them is refused."""


class ReplayRefusedError(RuntimeError):
    """A replay may not be scored; the message says why and what would change that."""


def _runs(plan: ReplayPlan) -> dict[str, Any]:
    """What the code runs, under the names a ``rate_run`` block uses."""
    return {
        "model_id": MODEL_ID,
        "reference_model_id": MODEL_ID,
        "fit_cutoff": plan.fit_cutoff,
        "refit": "none",
        "first_issue": plan.first_issue,
        "n_windows": plan.n_windows,
        "mc": plan.mc,
        "auxiliary_years": plan.auxiliary_years,
        "catalog_event_hash": None,
    }


def refuse_unless_registered(
    registration: PassedRegistration, region: Region, plan: ReplayPlan
) -> None:
    """Compare every plan value the registration states in a field (see the module docstring)."""
    record = registration.record
    problems = [
        f"{what} is {found}, registered as {declared}"
        for what, found, declared in (
            ("arm", HypothesisArm.RATE_FORECAST, record.arm),
            ("region", region.id, record.region_id),
            ("horizon", plan.horizon, record.horizon),
            ("minimum magnitude", region.target_min_magnitude, record.magnitude_min),
            ("first issue time", plan.first_issue, record.as_of),
        )
        if found != declared
    ]
    if (run := record.rate_run) is not None:
        problems += run_problems(run, _runs(plan))
    elif record.experiment_id in CALCULATED_ONLY:
        problems.append(
            "it has no rate_run block, this experiment is only ever calculated, and it is not "
            "simulated instead"
        )
    if problems:
        msg = f"{record.experiment_id}: this is not the registered replay: " + "; ".join(problems)
        raise RegistrationRefusedError(msg)


def input_files(root: Path, sequence: Sequence) -> list[Path]:
    """The data files behind one sequence's score: history bundle, region, and final-arm slice."""
    files = [bundle_path(root, sequence.bundle)]
    if sequence.protocol_region is None:
        slices = root / FIXTURE_REL
        files += [slices / "loader.py", *slices.glob("*.geojson")]
    else:
        files += (root / "data" / "regions" / sequence.protocol_region).glob("region.*")
    return sorted(files)


def reported_as_mw(event: Event) -> Event:
    """The committed California fixture's own rule (``tests/fixtures/forecasting/loader.py``)."""
    raw = (event.magnitude.raw_type or "other").lower()
    return event.model_copy(
        update={"mw": event.magnitude.value, "mw_conversion": f"reported-as-mw:{raw}"}
    )


def protocol_mw(region: Region) -> Callable[[Event], Event]:
    """The protocol's homogenisation, given the one magnitude a ComCat origin states."""

    def convert(event: Event) -> Event:
        result = preferred_mw(
            [SourcedMagnitude("usgs-comcat", event.magnitude)],
            policy=region.magnitude_policy,
            preferred=event.magnitude,
        )
        return event.model_copy(update={"mw": result.mw, "mw_conversion": result.conversion})

    return convert


def region_for(root: Path, sequence: Sequence) -> Region:
    """The region alone, which a registration can be checked against without the history."""
    if sequence.protocol_region is None:
        return load_fixture(root)[1]
    return load_region(root / "data" / "regions", sequence.protocol_region)


def inputs_for(
    root: Path, sequence: Sequence, clock: AvailabilityClock = AvailabilityClock.UPDATED
) -> tuple[Catalog, ComCatHistorySource, Region, Callable[[Event], Event]]:
    """Today's catalogue, the history behind it, the region, and the rule both arms share."""
    source = open_history(root, sequence.bundle, clock=clock)
    if sequence.protocol_region is None:
        final, region = load_fixture(root)
        return final, source, region, reported_as_mw
    region = region_for(root, sequence)
    convert = protocol_mw(region)
    today = max(h.provenance.retrieved_at for h in source.histories)
    current = source.available_as_of(today, policy=VintagePolicy.EXCLUDE_UNKNOWN)
    return homogenised(current, convert), source, region, convert


def check_ready(root: Path, experiment: str, report: Path) -> PassedRegistration:
    """The registration to score ``experiment`` under, or :class:`ReplayRefusedError`."""
    if experiment in CLOSED:
        raise ReplayRefusedError(CLOSED[experiment])
    if experiment not in EXPERIMENTS:
        msg = f"unknown experiment; one of: {', '.join(EXPERIMENTS)}"
        raise ReplayRefusedError(msg)
    if report.exists():
        msg = f"{report} already exists, and a report is never overwritten"
        raise ReplayRefusedError(msg)
    sequence = SEQUENCES[EXPERIMENTS[experiment]]
    try:
        registration = require_passing(root, experiment)
        plan = plan_for(sequence, registration.record.rate_run)
        refuse_unless_registered(registration, region_for(root, sequence), plan)
        if plan.counts is not None:
            plan.counts.settings()
        require_recorded_cut(root, sequence.bundle)
    except (
        RegistrationRefusedError,
        ComparisonRefusedError,
        HistoryNotDownloadedError,
        NotTheRecordedCutError,
    ) as exc:
        raise ReplayRefusedError(str(exc)) from exc
    if modified := git(root, "status", "--porcelain", "--", *INPUT_PATHS):
        msg = f"uncommitted inputs:\n{modified}"
        raise ReplayRefusedError(msg)
    return registration


def score(root: Path, registration: PassedRegistration, *, workers: int = 1) -> dict[str, Any]:
    """Run the replay :func:`check_ready` let through, on each availability clock.

    A calculated one that turns out to have a law it may not use raises
    :class:`~rupture.pipelines.calculated_comparison.ComparisonRefusedError` and returns nothing.
    """
    run = registration.record.rate_run
    experiment = registration.record.experiment_id
    sequence = SEQUENCES[EXPERIMENTS[experiment]]
    plan = plan_for(sequence, run)
    clocks: dict[str, Any] = {}
    for clock in AvailabilityClock:
        final, source, region, convert = inputs_for(root, sequence, clock)
        result = run_replay(final, source, region, plan, convert, workers=workers)
        clocks[clock.value] = {
            "summary": (
                summarise(result, family_size=len(EXPERIMENTS))
                if run is None
                else describe_replay(result, judging_rule=run.judging_rule)
            ),
            **result,
        }
    return {
        "experiment_id": experiment,
        "preregistration_commit": registration.registration_commit,
        "preregistration_sha256": registration.sha256,
        "code_commit": git(root, "rev-parse", "HEAD"),
        "inputs_sha256": {
            f.relative_to(root).as_posix(): file_sha256(f) for f in input_files(root, sequence)
        },
        "plan": plan.record(),
        **({} if run is None else {"rate_run": run.model_dump(mode="json")}),
        "clocks": clocks,
    }

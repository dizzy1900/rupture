"""`rupture evaluate replay` — the registered vintage replays, offline from local files.

Each experiment is one region and one schedule, registered at
``experiments/<id>/preregistration.yaml``. The command scores a registration only if it passes the
check ``validate-prereg`` and the alarm arm use (:func:`~rupture.preregistration.check.\
require_passing`) and names the region, horizon and magnitude threshold the replay really runs. It
writes the hashes of the registration and of every input file into the report, refuses to run on
uncommitted code or inputs, and never overwrites a report. California's history is not in the
repository; ``rupture catalog download-history california-2018-2019`` fetches it, and a download
that is not the recorded cut is refused.

The first six registrations are closed. Two were scored and are inconclusive; four were withdrawn
unscored, because their rule could turn an underpowered null into grounds for abandoning T1 and
because simulated ETAS rates did not converge. ``experiments/README.md`` has the account. The
``*-after-1d`` replays are their replacements and stay unregistered until ETAS expected rates can
be computed without simulation.
"""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, Any

import typer

from rupture.adapters.catalogs.comcat_history import AvailabilityClock, ComCatHistorySource
from rupture.adapters.catalogs.history_download import (
    MANIFEST,
    HistoryNotDownloadedError,
    NotTheRecordedCutError,
    bundle_path,
    open_history,
    require_recorded_cut,
)
from rupture.adapters.sources.regions import load_region
from rupture.domain import Catalog, Event, HypothesisArm, Region, VintagePolicy
from rupture.pipelines.california_fixture import FIXTURE_REL, load_fixture
from rupture.pipelines.magnitudes import SourcedMagnitude, preferred_mw
from rupture.pipelines.replay import ReplayPlan, homogenised, run_replay, summarise
from rupture.preregistration.check import (
    PassedRegistration,
    RegistrationRefusedError,
    require_passing,
)
from rupture.preregistration.load import file_sha256

REPO_ROOT = Path(__file__).resolve().parents[3]
N_SIMULATIONS = 200
SEEDS = tuple(range(23, 33))
"""Ten seeds, fixed before any replacement replay is registered."""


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


def plan_for(sequence: Sequence) -> ReplayPlan:
    """Twenty-nine daily windows from the first 00:00 UTC after the first mainshock.

    A window issued before the mainshock has the same inputs in both arms or nearly so, holds most
    of the targets, and can only dilute the delta.
    """
    midnight = sequence.first_mainshock.replace(hour=0, minute=0, second=0, microsecond=0)
    return ReplayPlan(
        fit_cutoff=sequence.fit_cutoff,
        first_issue=midnight + timedelta(days=1),
        horizon=timedelta(days=1),
        n_windows=29,
        mc=sequence.mc,
        auxiliary_years=sequence.auxiliary_years,
        n_simulations=N_SIMULATIONS,
        seeds=SEEDS,
    )


INPUT_PATHS = (
    "src",
    "data/regions",
    "data/fixtures",
    FIXTURE_REL.as_posix(),
    MANIFEST.as_posix(),
)
"""Everything that sets a replay's numbers. An uncommitted edit under any of them is refused."""


def refuse_unless_registered(
    registration: PassedRegistration, region: Region, plan: ReplayPlan
) -> None:
    """The plan lives in this module, so what the registration states of it is compared."""
    record = registration.record
    problems = [
        f"{what} is {found}, registered as {declared}"
        for what, found, declared in (
            ("arm", HypothesisArm.RATE_FORECAST, record.arm),
            ("region", region.id, record.region_id),
            ("horizon", plan.horizon, record.horizon),
            ("minimum magnitude", region.target_min_magnitude, record.magnitude_min),
        )
        if found != declared
    ]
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


def _git(root: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True, check=True, timeout=60
    )
    return done.stdout.strip()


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


def replay(
    experiment: Annotated[str, typer.Option("--experiment", help="Registered experiment id.")],
    out: Annotated[Path | None, typer.Option("--out", help="Output directory.")] = None,
    workers: Annotated[int, typer.Option("--workers", help="Windows scored in parallel.")] = 1,
    root: Annotated[Path, typer.Option("--root", help="Repository root.")] = REPO_ROOT,
) -> None:
    """Score ETAS on today's catalogue against ETAS on the catalogue of the day."""
    if experiment in CLOSED:
        typer.echo(f"refusing to score {experiment}: {CLOSED[experiment]}", err=True)
        raise typer.Exit(1)
    if experiment not in EXPERIMENTS:
        typer.echo(f"unknown experiment; one of: {', '.join(EXPERIMENTS)}", err=True)
        raise typer.Exit(1)
    directory = out if out is not None else root / "reports" / "replay"
    path = directory / f"{experiment}.json"
    sequence = SEQUENCES[EXPERIMENTS[experiment]]
    plan = plan_for(sequence)
    try:
        registration = require_passing(root, experiment)
        refuse_unless_registered(registration, region_for(root, sequence), plan)
        require_recorded_cut(root, sequence.bundle)
    except (RegistrationRefusedError, HistoryNotDownloadedError, NotTheRecordedCutError) as exc:
        typer.echo(f"refusing to score: {exc}", err=True)
        raise typer.Exit(1) from exc
    modified = _git(root, "status", "--porcelain", "--", *INPUT_PATHS)
    if modified or path.exists():
        why = f"{path} already exists" if path.exists() else f"uncommitted inputs:\n{modified}"
        typer.echo(f"refusing to score {experiment}: {why}", err=True)
        raise typer.Exit(1)
    payload: dict[str, Any] = {
        "experiment_id": experiment,
        "preregistration_commit": registration.registration_commit,
        "preregistration_sha256": registration.sha256,
        "code_commit": _git(root, "rev-parse", "HEAD"),
        "inputs_sha256": {
            f.relative_to(root).as_posix(): file_sha256(f) for f in input_files(root, sequence)
        },
        "clocks": {},
    }
    for clock in AvailabilityClock:
        final, source, region, convert = inputs_for(root, sequence, clock)
        result = run_replay(final, source, region, plan, convert, workers=workers)
        summary = summarise(result, family_size=len(EXPERIMENTS))
        payload["clocks"][clock.value] = {"summary": summary, **result}
        delta = summary["delta"]
        typer.echo(
            f"{experiment} ({clock.value} clock): final minus as-of "
            f"{delta['nats_per_event']:+.4f} nats/event on {delta['n_events']} targets; "
            f"{summary['outcome']}"
        )
    directory.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    typer.echo(f"wrote {path}")

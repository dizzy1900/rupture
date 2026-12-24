"""`rupture evaluate replay` — the registered vintage replays, offline from committed fixtures.

Each experiment is one region and one schedule, registered at
``experiments/<id>/preregistration.yaml``. The command refuses to score one whose registration is
not committed, so the order "hypothesis, then result" is checked rather than remembered.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, Any

import typer

from rupture.adapters.catalogs.comcat_history import ComCatHistorySource
from rupture.adapters.sources.regions import load_region
from rupture.domain import Catalog, Event, Region, VintagePolicy
from rupture.pipelines.magnitudes import SourcedMagnitude, preferred_mw
from rupture.pipelines.replay import ReplayPlan, homogenised, run_replay, summarise
from rupture.preregistration.ancestry import add_commits
from rupture.validation._fixture import load_fixture

REPO_ROOT = Path(__file__).resolve().parents[3]
N_SIMULATIONS = 200
SEED, NULL_SEED = 23, 1023


@dataclass(frozen=True, slots=True)
class Sequence:
    """One region's replay inputs; the two schedules share them."""

    bundle: str
    protocol_region: str | None
    fit_cutoff: datetime
    first_day: datetime
    mc: float
    auxiliary_years: float


SEQUENCES: dict[str, Sequence] = {
    # The windows of validate-asof: fit at 2019-07-01, six 30-day windows, M >= 3 inputs.
    "california": Sequence(
        "california-2018-2019.jsonl.gz",
        None,
        datetime(2019, 7, 1, tzinfo=UTC),
        datetime(2019, 7, 4, tzinfo=UTC),
        3.0,
        0.5,
    ),
    "turkiye": Sequence(
        "turkiye-2013-2023.jsonl.gz",
        "turkiye-eaf",
        datetime(2023, 2, 1, tzinfo=UTC),
        datetime(2023, 2, 6, tzinfo=UTC),
        4.3,
        2.0,
    ),
    "nepal": Sequence(
        "nepal-2005-2015.jsonl.gz",
        "nepal-himalaya",
        datetime(2015, 4, 1, tzinfo=UTC),
        datetime(2015, 4, 25, tzinfo=UTC),
        4.4,
        2.0,
    ),
}

EXPERIMENTS: dict[str, tuple[str, str]] = {
    f"vintage-replay-etas-{name}-{schedule}": (name, schedule)
    for name in SEQUENCES
    for schedule in ("30d", "1d")
}


def plan_for(sequence: Sequence, schedule: str) -> ReplayPlan:
    """``30d``: six windows from the fit cutoff. ``1d``: thirty from the first mainshock's day."""
    monthly = schedule == "30d"
    return ReplayPlan(
        fit_cutoff=sequence.fit_cutoff,
        first_issue=sequence.fit_cutoff if monthly else sequence.first_day,
        horizon=timedelta(days=30 if monthly else 1),
        n_windows=6 if monthly else 30,
        mc=sequence.mc,
        auxiliary_years=sequence.auxiliary_years,
        n_simulations=N_SIMULATIONS,
        seed=SEED,
        null_seed=NULL_SEED,
    )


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


def inputs_for(
    root: Path, sequence: Sequence
) -> tuple[Catalog, ComCatHistorySource, Region, Callable[[Event], Event]]:
    """Today's catalogue, the history behind it, the region, and the rule both arms share."""
    source = ComCatHistorySource.from_fixtures(root / "data" / "fixtures", sequence.bundle)
    if sequence.protocol_region is None:
        final, region = load_fixture(root)
        return final, source, region, reported_as_mw
    region = load_region(root / "data" / "regions", sequence.protocol_region)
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
    if experiment not in EXPERIMENTS:
        typer.echo(f"unknown experiment; one of: {', '.join(EXPERIMENTS)}", err=True)
        raise typer.Exit(1)
    registration = f"experiments/{experiment}/preregistration.yaml"
    commits = add_commits(root, registration)
    if len(commits) != 1:
        typer.echo(f"refusing to score: {registration} is not committed exactly once", err=True)
        raise typer.Exit(1)
    name, schedule = EXPERIMENTS[experiment]
    sequence = SEQUENCES[name]
    final, source, region, convert = inputs_for(root, sequence)
    result = run_replay(
        final, source, region, plan_for(sequence, schedule), convert, workers=workers
    )
    payload: dict[str, Any] = {
        "experiment_id": experiment,
        "preregistration_commit": commits[0],
        "summary": summarise(result, family_size=len(EXPERIMENTS)),
        **result,
    }
    directory = out if out is not None else root / "reports" / "replay"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{experiment}.json"
    path.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    delta = payload["summary"]["delta"]
    typer.echo(
        f"{experiment}: final minus as-of {delta['nats_per_event']:+.4f} nats/event on "
        f"{delta['n_events']} targets; vintage effect shown: "
        f"{payload['summary']['vintage_effect_shown']}; wrote {path}"
    )

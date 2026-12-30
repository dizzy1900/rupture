"""`rupture evaluate replay` — the registered vintage replays, offline from local files.

What is replayed, and what is refused, is in :mod:`rupture.pipelines.replay_experiments`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Any

import typer

from rupture.pipelines.calculated_comparison import ComparisonRefusedError
from rupture.pipelines.replay_experiments import ReplayRefusedError, check_ready, score
from rupture.preregistration.load import REPLAY_REPORTS

REPO_ROOT = Path(__file__).resolve().parents[3]


def one_line(described: dict[str, Any]) -> str:
    """A described difference for the terminal: what was measured, and that it was not judged."""

    def nats(part: dict[str, Any] | None) -> str:
        if part is None:
            return "nothing left"
        value = part["nats_per_event"]
        shown = "undefined" if value is None else f"{value:+.4f} nats/event"
        return f"{shown} on {part['target_events']} targets"

    return (
        f"calculated counts, first minus reference {nats(described['total'])}; without the busiest "
        f"window {nats(described['without_busiest_window'])}; not judged (ADR-0082)"
    )


def replay(
    experiment: Annotated[str, typer.Option("--experiment", help="Registered experiment id.")],
    out: Annotated[Path | None, typer.Option("--out", help="Output directory.")] = None,
    workers: Annotated[int, typer.Option("--workers", help="Windows scored in parallel.")] = 1,
    root: Annotated[Path, typer.Option("--root", help="Repository root.")] = REPO_ROOT,
) -> None:
    """Score ETAS on today's catalogue against ETAS on the catalogue of the day."""
    path = (out if out is not None else root / REPLAY_REPORTS) / f"{experiment}.json"
    try:
        registration = check_ready(root, experiment, path)
    except ReplayRefusedError as exc:
        typer.echo(f"refusing to score {experiment}: {exc}", err=True)
        raise typer.Exit(1) from exc
    try:
        payload = score(root, registration, workers=workers)
    except ComparisonRefusedError as exc:
        typer.echo(f"refusing to score {experiment}: {exc}. Nothing was written.", err=True)
        raise typer.Exit(1) from exc
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    for clock, result in payload["clocks"].items():
        delta = result["summary"]["delta"]
        if "outcome" not in result["summary"]:
            typer.echo(f"{experiment} ({clock} clock): {one_line(delta)}")
            continue
        typer.echo(
            f"{experiment} ({clock} clock): final minus as-of "
            f"{delta['nats_per_event']:+.4f} nats/event on {delta['n_events']} targets; "
            f"{result['summary']['outcome']}"
        )
    typer.echo(f"wrote {path}")

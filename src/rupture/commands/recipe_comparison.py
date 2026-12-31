"""`rupture evaluate recipes` and `recipe-inputs` — the registered comparison of baseline recipes.

What is compared, and what is refused, is in :mod:`rupture.pipelines.recipe_comparison_run`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Any

import typer

from rupture.commands.replay import REPO_ROOT
from rupture.pipelines.calculated_comparison import ComparisonRefusedError
from rupture.pipelines.recipe_comparison_run import (
    EXPERIMENTS,
    StagesRemainError,
    registration_inputs,
    run_comparison,
)
from rupture.preregistration.check import RegistrationRefusedError

EXIT_UNFINISHED = 3
CATALOGS = typer.Option("--catalogs", help="Catalogues (default data/catalogs).")
ROOT = typer.Option("--root", help="Repository root.")


def _nats(part: dict[str, Any] | None) -> str:
    if part is None:
        return "not available"
    return "undefined" if part["nats"] is None else f"{part['nats']:+.3f} nats"


def _lines(payload: dict[str, Any]) -> list[str]:
    """Every pair with its largest window left out, and the alarms of its two fits."""
    out = []
    for name, part in payload["parts"].items():
        for tail, scored in part["tails"].items():
            for pair, d in scored["pairs"].items():
                window = d["without_largest_window"]
                raised = [a for a, r in d["alarms"].items() if r["reading"].startswith("possibly")]
                out.append(
                    f"{name} {tail} ({scored['role']}): {pair} {_nats(d['total'])} on "
                    f"{d['total']['target_events']} targets; without the largest window "
                    f"{_nats(window and window['rest'])}; "
                    + (
                        f"ALARM: {', '.join(raised)} possibly still on incomplete years"
                        if raised
                        else "no alarm"
                    )
                )
    return out


def recipes(
    experiment: Annotated[str, typer.Option("--experiment", help="Registered experiment id.")],
    work_dir: Annotated[Path, typer.Option("--work-dir", help="Where finished stages are kept.")],
    catalogs: Annotated[Path | None, CATALOGS] = None,
    budget: Annotated[
        float | None,
        typer.Option("--budget", help="Seconds after which no new stage starts (exit code 3)."),
    ] = None,
    root: Annotated[Path, ROOT] = REPO_ROOT,
) -> None:
    """Score era-aligned-v2 against version 1 and the published recipe. Described, not judged."""
    try:
        path = run_comparison(
            root,
            experiment,
            catalogs_dir=catalogs or root / "data" / "catalogs",
            work_dir=work_dir,
            budget_seconds=budget,
        )
    except StagesRemainError as exc:
        typer.echo(f"{experiment}: {exc}. Nothing is scored yet; run it again to go on.", err=True)
        raise typer.Exit(EXIT_UNFINISHED) from exc
    except (ComparisonRefusedError, RegistrationRefusedError) as exc:
        typer.echo(f"refusing to score {experiment}: {exc}. No result was written.", err=True)
        raise typer.Exit(1) from exc
    for line in _lines(json.loads(path.read_text(encoding="utf-8"))):
        typer.echo(line)
    typer.echo(f"not judged (ADR-0082); wrote {path}")


def recipe_inputs(
    region: Annotated[str, typer.Option("--region", help="nepal-himalaya or turkiye-eaf.")],
    catalogs: Annotated[Path | None, CATALOGS] = None,
    root: Annotated[Path, ROOT] = REPO_ROOT,
) -> None:
    """Print the hashes a registration needs from the private catalogue. Fits and scores nothing."""
    if region not in EXPERIMENTS.values():
        typer.echo(f"unknown region; one of: {', '.join(EXPERIMENTS.values())}", err=True)
        raise typer.Exit(1)
    try:
        found = registration_inputs(root, region, catalogs or root / "data" / "catalogs")
    except (ComparisonRefusedError, FileNotFoundError) as exc:
        typer.echo(f"refusing: {exc}", err=True)
        raise typer.Exit(1) from exc
    typer.echo(json.dumps(found, indent=1))

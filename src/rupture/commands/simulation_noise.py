"""`rupture evaluate simulation-noise` — the registered audit of the published ETAS scores.

What is rebuilt, replaced and reported is in :mod:`rupture.pipelines.simulation_noise`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer

from rupture.commands.replay import REPO_ROOT
from rupture.pipelines.simulation_noise import AuditRefusedError, run_audit
from rupture.preregistration.check import RegistrationRefusedError


def simulation_noise(
    region: Annotated[str, typer.Option("--region", help="Region id.")],
    work_dir: Annotated[Path, typer.Option("--work-dir", help="Refits and finished windows.")],
    catalogs: Annotated[
        Path | None, typer.Option("--catalogs", help="Catalogues (default data/catalogs).")
    ] = None,
    workers: Annotated[int, typer.Option("--workers", help="Windows in parallel.")] = 1,
    root: Annotated[Path, typer.Option("--root", help="Repository root.")] = REPO_ROOT,
) -> None:
    """Rescore the published ETAS windows with calculated instead of simulated rates."""
    try:
        path = run_audit(
            root,
            region,
            catalogs_dir=catalogs or root / "data" / "catalogs",
            work_dir=work_dir,
            workers=workers,
        )
    except (AuditRefusedError, RegistrationRefusedError) as exc:
        typer.echo(f"refusing to audit {region}: {exc}", err=True)
        raise typer.Exit(1) from exc
    summary = json.loads(path.read_text(encoding="utf-8"))["summary"]
    main = summary["baseline"]["reproduced"]
    typer.echo(
        f"{region}: calculated minus published {main['per_event']} nats/event on "
        f"{main['target_events']} targets in {main['windows']} reproduced windows; "
        f"{summary['verdict']}"
    )
    typer.echo(f"wrote {path}")

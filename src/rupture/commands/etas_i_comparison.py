"""`rupture evaluate etas-i` — the registered comparison of ETAS-I with ETAS.

What is compared, and what is refused, is in :mod:`rupture.pipelines.etas_i_comparison`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer

from rupture.commands.replay import REPO_ROOT, one_line
from rupture.pipelines.calculated_comparison import ComparisonRefusedError
from rupture.pipelines.etas_i_comparison import run_comparison
from rupture.preregistration.check import RegistrationRefusedError


def etas_i(
    experiment: Annotated[str, typer.Option("--experiment", help="Registered experiment id.")],
    work_dir: Annotated[Path, typer.Option("--work-dir", help="Where the yearly fits are kept.")],
    catalogs: Annotated[
        Path | None, typer.Option("--catalogs", help="Catalogues (default data/catalogs).")
    ] = None,
    root: Annotated[Path, typer.Option("--root", help="Repository root.")] = REPO_ROOT,
) -> None:
    """Score ETAS-I against ETAS with calculated counts on both sides. Described, not judged."""
    try:
        path = run_comparison(
            root,
            experiment,
            catalogs_dir=catalogs or root / "data" / "catalogs",
            work_dir=work_dir,
        )
    except (ComparisonRefusedError, RegistrationRefusedError) as exc:
        typer.echo(f"refusing to score {experiment}: {exc}. No result was written.", err=True)
        raise typer.Exit(1) from exc
    summary = json.loads(path.read_text(encoding="utf-8"))["summary"]
    typer.echo(f"{experiment}: {one_line(summary)}")
    typer.echo(f"wrote {path}")

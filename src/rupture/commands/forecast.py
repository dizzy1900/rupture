"""`rupture forecast ...` — fit the ETAS baseline and issue forecast grids.

``fit`` uses only events with ``origin_time < cutoff``;
``issue`` uses only events with ``origin_time < issue_time`` and a fit whose cutoff is not after
the issue time. Any other input raises ``LeakageError`` and exits non-zero.
"""

from __future__ import annotations

from dataclasses import replace
from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer

from rupture.adapters.forecasting.etas_expected import ExpectedRateError
from rupture.adapters.forecasting.etas_mizrahi import (
    MODEL_NAMES,
    MizrahiETAS,
    incompleteness_for,
    load_fit,
)
from rupture.adapters.storage.run_log import JsonlTracker
from rupture.adapters.storage.zarr_store import ZarrGridStore
from rupture.commands._stub import EXIT_NOT_IMPLEMENTED
from rupture.domain import ForecastCalculation, parse_horizon
from rupture.pipelines import io
from rupture.pipelines.fit_etas import fit_etas
from rupture.pipelines.run_forecast import NEW_FORECASTS, issue_forecast

app = typer.Typer(help="Fit models and issue forecasts.", no_args_is_help=True)

PUBLISHED_SIMULATIONS = 100


class Counts(StrEnum):
    """Where a forecast's expected counts come from (ADR-0096)."""

    calculated = "calculated"
    simulated = "simulated"


def _model(
    name: str, *, auxiliary_years: float, max_iterations: int = 200, max_seconds: float = 1800.0
) -> MizrahiETAS:
    if name not in MODEL_NAMES:
        typer.echo(
            f"rupture forecast: model {name!r} is not available; one of {', '.join(MODEL_NAMES)}",
            err=True,
        )
        raise typer.Exit(EXIT_NOT_IMPLEMENTED)
    return MizrahiETAS(
        auxiliary_years=auxiliary_years,
        max_iterations=max_iterations,
        max_seconds=max_seconds,
        incompleteness=incompleteness_for(name),
    )


def _describe(calculation: ForecastCalculation) -> list[str]:
    """The main figures ADR-0077 wants beside a calculated mean, and what is not calculated."""
    d = calculation.diagnostics

    def show(name: str, unit: str = "") -> str:
        value = d[name]
        return "none" if value is None else f"{value:.4g}{unit}"

    error = d["refinement_relative_total_change"]
    share = d["branching_share_above_largest_source"]
    return [
        f"in the region, M >= {d['magnitude_from']:.2f}: "
        f"{show('lattice_total_background')} background, "
        f"{show('lattice_total_first_generation')} direct aftershocks of past events, "
        f"{show('lattice_total_later_generations')} later aftershocks of past events, "
        f"{show('lattice_total_background_descendants')} aftershocks of new background events",
        f"direct offspring of a new event: {show('branching_ratio')} on average, "
        f"{show('horizon_branching_ratio')} within the horizon; all its descendants within the "
        f"horizon, itself included: {show('mean_progeny')}; growth rate per day: "
        f"{show('growth_rate_per_day')}"
        + (" (none: that number is not above 1)" if d["growth_rate_per_day"] is None else ""),
        f"largest magnitude allowed (upper edge of its bin): {show('m_max_upper')}; share of "
        "offspring owed to new events larger than any past one used here"
        + (
            ": unknown"
            if share is None
            else f" (M {show('largest_source_magnitude')}): {share:.1%}"
        ),
        f"tail index of an event's offspring: {show('productivity_tail_index')} everywhere, "
        f"{show('regional_tail_index')} inside the region (2 or less: the count has no variance; "
        "none: every moment is finite)",
        "change of the triggered total under a finer calculation: "
        + ("unknown" if error is None else f"{error:.1e}")
        + f". Not in it: {d['not_covered_by_rtol']}",
        "this is a mean. Its median, quantiles, chance of no event, and value under another "
        "maximum magnitude are not calculated (ADR-0077)",
    ]


def _catalog_path(catalog: Path | None, data_dir: Path, region_id: str) -> Path:
    return catalog if catalog is not None else data_dir / "catalogs" / region_id


@app.command("fit")
def fit(  # noqa: PLR0917 - typer options
    region: Annotated[str, typer.Option("--region", help="Region id (data/regions/<id>).")],
    cutoff: Annotated[
        str, typer.Option("--cutoff", help="Hard cutoff, ISO 8601 UTC; only earlier events.")
    ],
    model: Annotated[str, typer.Option("--model", help="Model: etas or etas-i.")] = "etas",
    catalog: Annotated[
        Path | None,
        typer.Option("--catalog", help="Catalogue dir (events.parquet + catalog.meta.json)."),
    ] = None,
    mc: Annotated[
        float | None,
        typer.Option("--mc", help="Explicit Mc when neither region nor catalogue carries one."),
    ] = None,
    data_dir: Annotated[Path, typer.Option("--data-dir", help="Data root.")] = Path("data"),
    baselines: Annotated[
        Path, typer.Option("--baselines", help="Where baselines/etas/<region>/ is written.")
    ] = Path("baselines"),
    auxiliary_years: Annotated[
        float, typer.Option("--auxiliary-years", help="Auxiliary window length in years.")
    ] = 2.0,
    max_iterations: Annotated[
        int,
        typer.Option(
            "--max-iterations",
            help="EM iteration cap; the fit stops and is "
            "persisted with converged=false when it is hit.",
        ),
    ] = 200,
    max_seconds: Annotated[
        float,
        typer.Option(
            "--max-seconds",
            help="EM wall-clock cap in seconds; large "
            "catalogues (California at its Mc) need hours, not the 1800 s default.",
        ),
    ] = 1800.0,
) -> None:
    """Fit on events with origin_time < cutoff; persist FitResult + diagnostics under baselines/."""
    m = _model(
        model,
        auxiliary_years=auxiliary_years,
        max_iterations=max_iterations,
        max_seconds=max_seconds,
    )
    cut = io.parse_utc(cutoff)
    region_obj = io.load_region(data_dir / "regions" / region)
    cat = io.load_catalog(_catalog_path(catalog, data_dir, region))
    tracker = JsonlTracker(JsonlTracker.default_path(data_dir, region))
    result = fit_etas(
        cat, region_obj, cut, baselines_dir=baselines, mc=mc, model=m, tracker=tracker
    )
    typer.echo(
        f"fit {result.model_id} {result.region_id} cutoff={result.fit_cutoff.isoformat()} "
        f"n_events={result.n_events} mc={result.mc} converged={result.converged} "
        f"iterations={result.diagnostics.get('iterations')} "
        f"branching_ratio={result.diagnostics.get('branching_ratio')} "
        f"snapshot={result.parameter_snapshot_hash[:12]}"
    )
    for k, v in result.parameters.items():
        typer.echo(f"  {k} = {v:.6f}")
    if not result.converged:
        typer.echo("fit did not converge; it must not be used", err=True)
        raise typer.Exit(1)


@app.command("issue")
def issue(  # noqa: PLR0917 - typer options
    region: Annotated[str, typer.Option("--region", help="Region id.")],
    issue: Annotated[str, typer.Option("--issue", help="Issue time, ISO 8601 UTC.")],
    horizon: Annotated[str, typer.Option("--horizon", help="Horizon, e.g. 30d, 7d, 1d.")] = "30d",
    model: Annotated[str, typer.Option("--model", help="Model: etas or etas-i.")] = "etas",
    catalog: Annotated[Path | None, typer.Option("--catalog", help="Catalogue dir.")] = None,
    counts: Annotated[
        Counts,
        typer.Option(
            "--counts",
            help="calculated: the mean, without random draws, with one smoothed background law. "
            "simulated: how every published forecast was made; use it to reproduce one.",
        ),
    ] = Counts.calculated,
    max_branching: Annotated[
        float | None,
        typer.Option(
            "--max-horizon-branching-ratio",
            help="calculated only: refuse a fit whose events have more direct offspring than this, "
            f"on average, inside the horizon. Default {NEW_FORECASTS.max_horizon_branching_ratio}.",
        ),
    ] = None,
    n_simulations: Annotated[
        int | None,
        typer.Option(
            "--n-simulations",
            help=f"simulated only: continuations to average. Default {PUBLISHED_SIMULATIONS}.",
        ),
    ] = None,
    seed: Annotated[
        int | None, typer.Option("--seed", help="simulated only: numpy global seed.")
    ] = None,
    data_dir: Annotated[Path, typer.Option("--data-dir", help="Data root.")] = Path("data"),
    baselines: Annotated[Path, typer.Option("--baselines", help="Baselines root.")] = Path(
        "baselines"
    ),
) -> None:
    """Issue a ForecastGrid at --issue from the persisted fit; store it as zarr + STAC."""
    unused = (
        {"--n-simulations": n_simulations, "--seed": seed}
        if counts is Counts.calculated
        else {"--max-horizon-branching-ratio": max_branching}
    )
    given = [name for name, value in unused.items() if value is not None]
    if given:
        typer.echo(
            f"rupture forecast issue: {', '.join(given)} does nothing with --counts {counts}",
            err=True,
        )
        raise typer.Exit(1)
    calculated = None
    if counts is Counts.calculated:
        calculated = NEW_FORECASTS
        if max_branching is not None:
            calculated = replace(calculated, max_horizon_branching_ratio=max_branching)
    issue_time = io.parse_utc(issue)
    region_obj = io.load_region(data_dir / "regions" / region)
    cat = io.load_catalog(_catalog_path(catalog, data_dir, region))
    m = _model(model, auxiliary_years=2.0)
    m.load_fit(load_fit(baselines, region, m.model_id), region_obj)
    store = ZarrGridStore(data_dir / "forecasts")
    tracker = JsonlTracker(JsonlTracker.default_path(data_dir, region))
    try:
        grid = issue_forecast(
            m,
            cat,
            issue_time,
            parse_horizon(horizon),
            n_simulations=PUBLISHED_SIMULATIONS if n_simulations is None else n_simulations,
            seed=seed,
            calculated=calculated,
            store=store,
            tracker=tracker,
        )
    except ExpectedRateError as exc:
        typer.echo(f"rupture forecast issue: refused, nothing issued: {exc}", err=True)
        raise typer.Exit(1) from exc
    typer.echo(
        f"issued {grid.id}: {len(grid.cell_origins)} cells x {len(grid.magnitude_bin_edges)} "
        f"bins, total expected {grid.total_expected():.4f} events "
        f"(M >= {grid.magnitude_bin_edges[0]}), stored under {store.path_for(grid)}"
    )
    calculation = store.load_calculation(grid.id)
    for line in [] if calculation is None else _describe(calculation):
        typer.echo(f"  {line}")

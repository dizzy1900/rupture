"""`rupture evaluate ...` — CSEP consistency tests and the pseudo-prospective schedule.

these commands score the rate forecasts it issues.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from rupture.adapters.evaluation.pycsep import PyCSEPEvaluator
from rupture.adapters.forecasting.etas_mizrahi import (
    MODEL_NAMES,
    MizrahiETAS,
    incompleteness_for,
)
from rupture.adapters.storage.run_log import JsonlTracker
from rupture.adapters.storage.zarr_store import ZarrGridStore
from rupture.commands._stub import EXIT_NOT_IMPLEMENTED
from rupture.commands.etas_i_comparison import etas_i
from rupture.commands.recipe_comparison import recipe_inputs, recipes
from rupture.commands.replay import replay
from rupture.commands.simulation_noise import simulation_noise
from rupture.domain import Region, TestName, parse_horizon
from rupture.pipelines import consistency_power, io
from rupture.pipelines.evaluate import DEFAULT_TESTS, evaluate_forecast
from rupture.pipelines.schedule import run_schedule

app = typer.Typer(help="Evaluate forecasts with CSEP-style tests.", no_args_is_help=True)
app.command("replay")(replay)
app.command("etas-i")(etas_i)
app.command("recipes")(recipes)
app.command("recipe-inputs")(recipe_inputs)
app.command("simulation-noise")(simulation_noise)


def _tests(text: str) -> list[TestName]:
    names = [t.strip().upper() for t in text.split(",") if t.strip()]
    try:
        return [TestName(n) for n in names]
    except ValueError as exc:
        typer.echo(f"rupture evaluate: unknown test in {text!r} ({exc})", err=True)
        raise typer.Exit(1) from exc


def _region_for_depth_filter(
    data_dir: Path, region_id: str, *, no_depth_filter: bool
) -> Region | None:
    """The region record drives the protocol depth filter; its absence is an error unless waived."""
    path = data_dir / "regions" / region_id / io.REGION_FILE
    if path.exists():
        return io.load_region(path)
    if no_depth_filter:
        typer.echo(f"warning: no region file at {path}; depth filter waived", err=True)
        return None
    typer.echo(
        f"rupture evaluate run: no region file at {path}; the protocol depth filter cannot be "
        "applied. Provide the region or pass --no-depth-filter to waive it explicitly.",
        err=True,
    )
    raise typer.Exit(1)


@app.command("run")
def run(  # noqa: PLR0917 - typer options
    forecast: Annotated[str, typer.Option("--forecast", help="Forecast id (zarr store).")],
    catalog: Annotated[Path | None, typer.Option("--catalog", help="Catalogue dir.")] = None,
    tests: Annotated[str, typer.Option("--tests", help="Comma list of N,M,S,L,CL.")] = "N,M,S,L,CL",
    out: Annotated[
        Path | None, typer.Option("--out", help="Report dir (default reports/eval/<id>/).")
    ] = None,
    n_simulations: Annotated[int, typer.Option("--n-simulations")] = 1000,
    alpha: Annotated[float, typer.Option("--alpha")] = 0.05,
    seed: Annotated[int | None, typer.Option("--seed")] = None,
    data_dir: Annotated[Path, typer.Option("--data-dir")] = Path("data"),
    no_plots: Annotated[bool, typer.Option("--no-plots", help="Skip the plot bundle.")] = False,
    no_depth_filter: Annotated[
        bool,
        typer.Option("--no-depth-filter", help="Waive the protocol depth filter (no region file)."),
    ] = False,
    force: Annotated[
        bool, typer.Option("--force", help="Re-score even if results for this target hash exist.")
    ] = False,
) -> None:
    """Run the consistency tests on one stored forecast; write results, target.parquet, plots."""
    store = ZarrGridStore(data_dir / "forecasts")
    grid = store.load(forecast)
    region = _region_for_depth_filter(data_dir, grid.region_id, no_depth_filter=no_depth_filter)
    cat = io.load_catalog(catalog or data_dir / "catalogs" / grid.region_id)
    out_dir = out or Path("reports") / "eval" / grid.id
    tracker = JsonlTracker(JsonlTracker.default_path(data_dir, grid.region_id))
    results = evaluate_forecast(
        grid,
        cat,
        PyCSEPEvaluator(),
        out_dir=out_dir,
        region=region,
        tests=_tests(tests),
        n_simulations=n_simulations,
        alpha=alpha,
        seed=seed,
        plots=not no_plots,
        tracker=tracker,
        force=force,
    )
    for r in results:
        q = (
            f"q_low={r.quantile_low:.4f} q_high={r.quantile_high:.4f}"
            if r.quantile_low is not None and r.quantile_high is not None
            else f"quantile={r.quantile}"
        )
        typer.echo(
            f"{r.test_name.value:>2}: statistic={r.statistic:.4f} {q} passed={r.passed} "
            f"n_target={r.n_target_events}"
        )
    typer.echo(f"wrote {out_dir} (results keyed by target hash; see latest.json)")


@app.command("schedule")
def schedule(  # noqa: PLR0917 - typer options
    region: Annotated[str, typer.Option("--region")],
    start: Annotated[str, typer.Option("--from", help="First issue time, ISO 8601 UTC.")],
    end: Annotated[str, typer.Option("--to", help="Schedule end, ISO 8601 UTC.")],
    model: Annotated[str, typer.Option("--model")] = "etas",
    step: Annotated[str, typer.Option("--step")] = "30d",
    horizon: Annotated[str, typer.Option("--horizon")] = "30d",
    refit: Annotated[str, typer.Option("--refit", help="yearly | none")] = "yearly",
    catalog: Annotated[Path | None, typer.Option("--catalog")] = None,
    mc: Annotated[float | None, typer.Option("--mc")] = None,
    n_simulations: Annotated[int, typer.Option("--n-simulations")] = 100,
    eval_simulations: Annotated[int, typer.Option("--eval-simulations")] = 1000,
    seed: Annotated[int | None, typer.Option("--seed")] = None,
    tests: Annotated[str, typer.Option("--tests")] = "N,M,S,L,CL",
    data_dir: Annotated[Path, typer.Option("--data-dir")] = Path("data"),
    baselines: Annotated[Path, typer.Option("--baselines")] = Path("baselines"),
    reports: Annotated[Path, typer.Option("--reports")] = Path("reports"),
    plots: Annotated[bool, typer.Option("--plots", help="Write plot bundles per window.")] = False,
    auxiliary_years: Annotated[float, typer.Option("--auxiliary-years")] = 2.0,
) -> None:
    """Rolling pseudo-prospective issue-and-evaluate; aggregates pass rates per test.

    Simulates its forecasts, as the published schedules did (ADR-0096). To score calculated ones,
    use a registered comparison: `rupture evaluate etas-i` or `rupture evaluate replay`.
    """
    if model not in MODEL_NAMES:
        typer.echo(f"rupture evaluate schedule: model {model!r} not available", err=True)
        raise typer.Exit(EXIT_NOT_IMPLEMENTED)
    if refit not in {"yearly", "none"}:
        typer.echo("--refit must be 'yearly' or 'none'", err=True)
        raise typer.Exit(1)
    region_obj = io.load_region(data_dir / "regions" / region)
    cat = io.load_catalog(catalog or data_dir / "catalogs" / region)
    report = run_schedule(
        cat,
        region_obj,
        start=io.parse_utc(start),
        end=io.parse_utc(end),
        step=parse_horizon(step),
        horizon=parse_horizon(horizon),
        baselines_dir=baselines,
        forecasts_dir=data_dir / "forecasts",
        reports_dir=reports,
        refit="yearly" if refit == "yearly" else "none",
        model=MizrahiETAS(
            auxiliary_years=auxiliary_years, incompleteness=incompleteness_for(model)
        ),
        evaluator=PyCSEPEvaluator(),
        tracker=JsonlTracker(JsonlTracker.default_path(data_dir, region)),
        tests=_tests(tests) if tests else list(DEFAULT_TESTS),
        n_simulations=n_simulations,
        eval_simulations=eval_simulations,
        seed=seed,
        mc=mc,
        plots=plots,
    )
    typer.echo(
        f"schedule {region}: issued {report['n_issued']}, scored {report['n_scored']}, "
        f"refits {len(report['refits'])}"
    )
    for name, agg in report["pass_rates"].items():
        rate = "n/a" if agg["rate"] is None else f"{agg['rate']:.2f}"
        typer.echo(f"  {name:>2}: {agg['passed']}/{agg['scored']} passed (rate {rate})")
    typer.echo(f"wrote {report['report_path']}")


@app.command("power")
def power(
    root: Annotated[Path, typer.Option("--root", help="Repository root.")] = Path(),
    out: Annotated[
        Path | None, typer.Option("--out", help="Report dir (default reports/protocol).")
    ] = None,
    n_simulations: Annotated[int, typer.Option("--n-simulations", min=100)] = 2000,
) -> None:
    """Power of the published N- and M-tests, from committed evidence; refits nothing."""
    report = consistency_power.build_report(root, n_simulations=n_simulations)
    _, md_path = consistency_power.write_report(
        report, out or root / consistency_power.PROTOCOL_DIR
    )
    typer.echo(md_path.read_text(encoding="utf-8"))

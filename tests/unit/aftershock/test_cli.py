"""The `rupture aftershock` verbs are wired and validate their arguments.

No EM fit and no server is started here: ``refit --dry-run`` walks the schedule and prints it, and
``serve`` is only exercised for the argument checks that happen before ``uvicorn.run``.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from rupture.cli import app as root_app
from rupture.commands import aftershock as cli
from rupture.domain import TectonicSetting
from rupture.services.aftershock.forecaster import AftershockForecaster

runner = CliRunner()


def test_the_verbs_are_mounted_on_the_root_application() -> None:
    result = runner.invoke(root_app, ["aftershock", "--help"])
    assert result.exit_code == 0
    for verb in ("forecast", "refit", "validate", "compare", "serve"):
        assert verb in result.output


def test_refit_dry_run_lists_the_schedule_without_fitting(repo_root: Path) -> None:
    result = runner.invoke(
        cli.app, ["refit", "--sequence", "gorkha", "--dry-run", "--root", str(repo_root)]
    )
    assert result.exit_code == 0, result.output
    assert "+0h" in result.output
    assert "already-fitted" in result.output  # the committed early-hours fits
    assert "dry run" in result.output


def test_refit_dry_run_is_bounded_by_through(repo_root: Path) -> None:
    result = runner.invoke(
        cli.app,
        ["refit", "--sequence", "gorkha", "--through", "6h", "--dry-run", "--root", str(repo_root)],
    )
    assert result.exit_code == 0, result.output
    assert "+12h" not in result.output
    assert "of 4 scheduled cutoffs" in result.output


def test_refit_without_a_sequence_or_a_catalogue_is_refused() -> None:
    result = runner.invoke(cli.app, ["refit"])
    assert result.exit_code == 1
    assert "give --sequence" in result.output


def test_refit_with_a_catalogue_needs_the_region_the_mainshock_and_an_output(
    tmp_path: Path,
) -> None:
    result = runner.invoke(cli.app, ["refit", "--catalog", str(tmp_path)])
    assert result.exit_code == 1
    assert "--catalog needs --region, --mainshock and --out" in result.output


def test_serve_refuses_an_unknown_surface() -> None:
    result = runner.invoke(cli.app, ["serve", "--surface", "everything"])
    assert result.exit_code == 1
    assert "unknown --surface" in result.output


def test_serve_refuses_a_catalogue_without_a_region() -> None:
    result = runner.invoke(cli.app, ["serve", "--surface", "aftershock", "--catalog", "/nowhere"])
    assert result.exit_code == 1
    assert "--catalog needs --region" in result.output


def test_the_combined_surface_does_not_take_per_request_refit_flags() -> None:
    """`--allow-refit` is aftershock-only; the combined app reads the environment instead."""
    result = runner.invoke(cli.app, ["serve", "--allow-refit"])
    assert result.exit_code == 1
    assert "RUPTURE_AFTERSHOCK_ALLOW_REFIT" in result.output


def test_refit_names_the_selected_rate_model(repo_root: Path) -> None:
    args = ["refit", "--sequence", "gorkha", "--dry-run", "--root", str(repo_root)]
    assert "rate model etas" in runner.invoke(cli.app, args).output
    chosen = runner.invoke(cli.app, [*args, "--rate-model", "etas-rj-generic"])
    assert chosen.exit_code == 0, chosen.output
    assert "rate model etas-rj-generic" in chosen.output


@pytest.mark.parametrize(
    "verb",
    [
        ["forecast", "--mainshock", "us20002926", "--horizon", "1d", "--issue", "2015-04-26"],
        ["refit", "--sequence", "gorkha", "--force"],
    ],
)
def test_a_zone_with_no_generic_regime_is_refused_before_any_fitting(
    repo_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, verb: list[str]
) -> None:
    load = cli.load_parent_region
    monkeypatch.setattr(
        cli,
        "load_parent_region",
        lambda *a: load(*a).model_copy(update={"tectonic_setting": TectonicSetting.MIXED}),
    )
    monkeypatch.setattr(cli, "load_committed_fits", lambda *_: {})
    monkeypatch.setattr(AftershockForecaster, "fit", lambda *_: pytest.fail("fitted anyway"))
    out = ["--out", str(tmp_path)] if verb[0] == "refit" else []
    result = runner.invoke(
        cli.app, [*verb, *out, "--root", str(repo_root), "--rate-model", "etas-rj-generic"]
    )
    assert result.exit_code == 1, result.output
    assert isinstance(result.exception, SystemExit)  # a message, not a traceback
    assert "has no generic-parameter regime; use rate model 'etas'" in result.output


def test_compare_shows_the_window_where_the_untouched_prior_loses(
    repo_root: Path, tmp_path: Path
) -> None:
    """Kahramanmaras +1d/1d: obs/ETAS 2.83, obs/generic 5.29, obs/updated 2.28."""
    result = runner.invoke(
        cli.app,
        [
            "compare",
            "--sequence",
            "kahramanmaras",
            "--root",
            str(repo_root),
            "--out",
            str(tmp_path),
        ],
    )
    assert result.exit_code == 0, result.output
    text = (tmp_path / "kahramanmaras-generic-comparison.md").read_text(encoding="utf-8")
    row = next(line for line in text.splitlines() if line.startswith("| +1d | 1d |"))
    assert "| 2.83 | 5.29 | 2.28 |" in row

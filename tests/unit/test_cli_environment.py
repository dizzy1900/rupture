"""What a newcomer meets first: ``.env``, ``make help`` and figures that are suspended."""

from __future__ import annotations

import os
import re
from pathlib import Path

import dotenv
import pytest
from typer.testing import CliRunner

from rupture import cli
from rupture.adapters.cascade.serac import SeracSlopeUnitSource
from rupture.scoring.evidence import STANDING
from rupture.validation.challengers import _power_of_the_published_results

NEW, KEPT = "RUPTURE_TEST_ONLY_NEW", "RUPTURE_TEST_ONLY_KEPT"
ROOT = Path(__file__).resolve().parents[2]


def test_the_command_reads_the_repository_env_file_and_overrides_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / ".env").write_text(f"{NEW}=from-file\n{KEPT}=from-file\n", encoding="utf-8")
    monkeypatch.setattr(cli, "load_dotenv", dotenv.load_dotenv)
    monkeypatch.setattr(cli, "REPO_ROOT", tmp_path)
    monkeypatch.setenv(NEW, "placeholder, so that monkeypatch clears it afterwards")
    monkeypatch.delenv(NEW)
    monkeypatch.setenv(KEPT, "from-shell")
    result = CliRunner().invoke(cli.app, ["region", "list"])
    assert result.exit_code == 0, result.output
    assert os.environ[NEW] == "from-file"
    assert os.environ[KEPT] == "from-shell"


@pytest.mark.parametrize("verb", ["evidence-power", "clustering"])
def test_suspended_figures_are_printed_under_their_standing(verb: str) -> None:
    arguments = ["alarm", verb, "--reports", str(ROOT / "reports" / "challenger")]
    if verb == "clustering":
        arguments += ["--resamples", "200"]
    result = CliRunner().invoke(cli.app, arguments)
    assert result.exit_code == 0, result.output
    assert result.output.startswith(STANDING)


def test_the_challengers_gate_prints_that_standing_first() -> None:
    lines, failures = _power_of_the_published_results(ROOT)
    assert failures == []
    assert lines[0] == STANDING


def test_a_gate_reads_the_committed_slope_units_whatever_the_environment_says(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SERAC_EXPORT_DIR", str(tmp_path))
    assert SeracSlopeUnitSource(repo_root=ROOT).export_dir == tmp_path
    assert SeracSlopeUnitSource.committed(ROOT).export_dir is None
    assert "SeracSlopeUnitSource(repo_root" not in (
        ROOT / "src/rupture/validation/cascade.py"
    ).read_text("utf-8")


def test_make_help_does_not_print_file_names() -> None:
    recipe = re.search(r"^help:.*\n\t(.*)$", (ROOT / "Makefile").read_text("utf-8"), re.MULTILINE)
    assert recipe is not None
    assert "grep -hE" in recipe[1]

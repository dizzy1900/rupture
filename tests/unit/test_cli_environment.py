"""What a newcomer meets first: ``.env``, ``make help`` and figures that are suspended."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from rupture import cli
from rupture.scoring.evidence import STANDING

NEW, KEPT = "RUPTURE_TEST_ONLY_NEW", "RUPTURE_TEST_ONLY_KEPT"
ROOT = Path(__file__).resolve().parents[2]


def test_the_command_reads_the_repository_env_file_and_overrides_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / ".env").write_text(f"{NEW}=from-file\n{KEPT}=from-file\n", encoding="utf-8")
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


def test_make_help_does_not_print_file_names() -> None:
    recipe = re.search(r"^help:.*\n\t(.*)$", (ROOT / "Makefile").read_text("utf-8"), re.MULTILINE)
    assert recipe is not None
    assert "grep -hE" in recipe[1]

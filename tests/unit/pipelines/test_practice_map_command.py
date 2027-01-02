"""`rupture practice ... --map`: the worlds where a model also says where. SYNTHETIC."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from rupture.cli import app
from rupture.pipelines.practice_map_worlds import MAP_WORLDS

QUICK = ["--map", "--training", "250", "--catalogues", "2", "--world"]


def call(*arguments: str) -> tuple[int, str]:
    result = CliRunner().invoke(app, ["practice", *arguments])
    return result.exit_code, result.output


def test_the_example_scores_and_every_line_is_labelled(tmp_path: Path) -> None:
    code, text = call("example", "--map")
    assert code == 0
    mine, out = tmp_path / "my_model.py", tmp_path / "scores.json"
    mine.write_text(text, encoding="utf-8")
    code, said = call("score", f"{mine}:MyModel", *QUICK, "steps", "--out", str(out))
    assert code == 0, said
    assert all(line.startswith("SYNTHETIC") for line in said.splitlines())
    for word in ("information gain", "skill", "beats ETAS"):
        assert word not in said
    held = json.loads(out.read_text(encoding="utf-8"))
    assert held["map"] is True
    assert held["data"] == "SYNTHETIC"
    assert set(held["worlds"]) == {"steps"}
    assert len(held["worlds"]["steps"]["when_and_where"]["model"]) == 2


def test_the_worlds_are_listed() -> None:
    code, said = call("worlds", "--map")
    assert code == 0
    for name in MAP_WORLDS:
        assert name in said
    assert "hidden" not in call("worlds", "--map")[1].split()
    assert "stretched" not in call("worlds")[1]


@pytest.mark.parametrize(
    "asked", [["--world", "hidden"], ["--training", "4000"], ["--world", "california"]]
)
def test_only_the_worlds_and_sizes_with_a_map_are_taken(asked: list[str]) -> None:
    assert call("score", "--map", *asked)[0] == 2


def test_a_world_with_a_map_needs_the_option() -> None:
    assert call("score", "--world", "stretched")[0] == 2


def test_a_model_without_places_is_told_so(tmp_path: Path) -> None:
    mine = tmp_path / "elder.py"
    mine.write_text(
        "class Elder:\n    def fit(self, t, m): pass\n"
        "    def rates(self, t, m, edges): return 0 * edges[1:] + 1\n",
        encoding="utf-8",
    )
    code, said = call("score", f"{mine}:Elder", *QUICK, "nothing")
    assert code == 1
    assert "failed on catalogue 1" in said

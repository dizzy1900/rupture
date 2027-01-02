"""`rupture practice`: one command, no data argument, everything labelled SYNTHETIC."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import typer.main
from typer.testing import CliRunner

from rupture.cli import app
from rupture.commands import practice
from rupture.pipelines import practice_run as experiment
from rupture.pipelines import practice_worlds as worlds
from rupture.pipelines.practice_entrants import BEST, LooksItUp

QUICK = ["--training", "125", "--catalogues", "2", "--world", "nothing"]


def call(*arguments: str) -> tuple[int, str]:
    result = CliRunner().invoke(app, ["practice", *arguments])
    return result.exit_code, result.output


def test_the_example_of_the_command_scores_and_every_line_is_labelled(tmp_path: Path) -> None:
    code, text = call("example")
    assert code == 0
    mine, out = tmp_path / "my_model.py", tmp_path / "scores.json"
    mine.write_text(text, encoding="utf-8")
    code, said = call("score", f"{mine}:MyModel", *QUICK, "--out", str(out))
    assert code == 0, said
    assert all(line.startswith("SYNTHETIC") for line in said.splitlines())
    for word in ("information gain", "skill", "beats ETAS"):
        assert word not in said
    held = json.loads(out.read_text(encoding="utf-8"))
    assert (held["data"], held["statement"]) == (worlds.LABEL, worlds.STATEMENT)
    assert len(held["worlds"]["nothing"]["above_fitted_etas"]["model"]) == 2


def test_nothing_in_the_command_takes_data() -> None:
    command = typer.main.get_command(app).commands["practice"].commands["score"]  # type: ignore[attr-defined]
    names = "model world training catalogues minutes fresh repeat out with_map"
    assert {p.name for p in command.params} == set(names.split())
    assert call("score", "--world", "california")[0] == 2


def test_a_broken_model_is_named_and_gets_no_mean(tmp_path: Path) -> None:
    mine = tmp_path / "bad.py"
    mine.write_text(
        "class Bad:\n    def fit(self, t, m): pass\n"
        "    def rates(self, t, m, edges): return 0 * edges[1:]\n",
        encoding="utf-8",
    )
    code, said = call("score", f"{mine}:Bad", *QUICK)
    assert code == 1
    assert "minus infinity" in said
    assert call("score", f"{mine}:Missing", *QUICK)[0] == 2
    mine.write_text(
        "import sys\nclass Bad:\n    def fit(self, t, m): sys.exit(0)\n    rates = fit\n",
        encoding="utf-8",
    )
    assert call("score", f"{mine}:Bad", *QUICK)[0] == 1
    for odd in (["--minutes", "nan"], ["--fresh", "--repeat", "1"]):
        assert call("score", *QUICK, *odd)[0] == 2
    mine.write_text(
        "class Bad:\n    def __init__(self, needed): pass\n"
        "    def fit(self, t, m): pass\n    def rates(self, t, m, edges): pass\n",
        encoding="utf-8",
    )
    assert "needed" in call("score", f"{mine}:Bad", *QUICK)[1]
    assert call("score", *QUICK, "--out", str(mine))[0] == 2
    assert call("score", "data/catalogs/nepal-himalaya", *QUICK)[0] == 2


def test_a_world_named_twice_is_scored_once_and_time_runs_out() -> None:
    code, said = call("score", *QUICK, "--world", "nothing", "--catalogues", "9", "--minutes", "0")
    assert code == 0
    assert re.search(r"nothing +2 ", said)


def test_a_look_up_is_refused_on_public_seeds_and_not_on_fresh_ones(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(practice, "_maker", lambda _: lambda: LooksItUp(3))
    quick = ["--training", "125", "--catalogues", "3", "--world", "nothing"]
    code, said = call("score", "cheat", *quick)
    assert code == 1
    assert "REFUSED" in said
    code, said = call("score", "cheat", *quick, "--fresh")
    assert code == 0, said
    assert re.search(r"nothing +3 +\+0\.000 ±0\.000", said)
    number = re.search(r"--repeat (\d+)", said)
    assert number is not None
    again = call("score", "cheat", *quick, "--repeat", number[1])[1]
    assert re.sub(r"\d+ s\n|SYNTHETIC  Choices.*\n", "", again) == re.sub(r"\d+ s\n", "", said)
    assert "Choices made" in again


def test_the_reference_is_there_for_every_world() -> None:
    assert {w: tuple(v) for w, v in BEST.items()} == dict.fromkeys(worlds.WORLDS, worlds.SIZES)


# ------------------------------------------------------------------------------- the verdicts
def rows(
    gain: float, over_best: float, scatter: float = 0.01, many: int = 60
) -> list[dict[str, Any]]:
    rng = np.random.default_rng(3)
    made = []
    for base in rng.normal(-1.0, 0.3, many):
        noise = rng.normal(0.0, scatter, 2)
        etas = np.full(2, base)
        made.append({
            "etas": etas.tolist(), "etas-best": (etas + gain - over_best).tolist(),
            "ceiling": (etas + 0.05).tolist(), "constant": (etas - 0.5).tolist(),
            "leaky": (etas + gain).tolist(), "learned": (etas + gain + noise).tolist(),
            "adaptive": etas.tolist(),
            "fits": {"starts_differ": 0.0, "converged": True, "psi": 0.0},
        })  # fmt: skip
    return made


def test_a_pattern_needs_both_references() -> None:
    yes = experiment.judge_cell(rows(0.02, 0.01), "clock", 1)["learned"]
    assert (yes["clearly_over_etas"], yes["clearly_over_etas_best"], yes["pattern"]) == (
        "yes", "yes", "yes")  # fmt: skip
    only_fitted = experiment.judge_cell(rows(0.02, -0.01), "nothing", 1)["learned"]
    assert (only_fitted["clearly_over_etas"], only_fitted["pattern"]) == ("yes", "no")


def test_a_failure_counts_both_ways() -> None:
    made = rows(0.02, 0.01)
    for row in made[:6]:
        row["learned"] = None
    made[7]["learned"] = [v - 1.0 for v in made[7]["etas"]]
    cell = experiment.judge_cell(made, "clock", 1)["learned"]
    assert cell["failed"] == 6
    assert cell["pattern"] != "yes"


def test_the_bracket_and_the_length_for_one_catalogue() -> None:
    sizes = (125, 250, 500)

    def of(*v: str) -> dict[str, Any]:
        return experiment.bracket(dict(zip(sizes, v, strict=True)))

    assert of("no", "yes", "yes") == {"above": 125, "at_most": 250, "says": "recovered"}
    assert of("yes", "no", "yes")["says"].startswith("not determined")
    assert of("no", "no", "no")["at_most"] is None
    rng = np.random.default_rng(5)
    half = rng.normal(0.015, 0.02, (4000, 2))
    length = experiment.test_events_for_one(half.mean(axis=1), half)
    assert length == pytest.approx(500 * (2.487 * 0.02 / 2**0.5 / 0.015) ** 2, rel=0.25)
    fit = half + rng.normal(0.0, 0.02, (4000, 1))
    assert experiment.test_events_for_one(fit.mean(axis=1), fit) == "no number is enough"
    assert experiment.test_events_for_one(half.mean(axis=1) - 0.012, half - 0.012) == "over 5000"
    assert experiment.test_events_for_one(-np.ones(5), half[:5]) is None

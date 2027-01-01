"""The evidence of ADR-0111 holds the figures its page quotes, recounted from its scores."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from scipy import stats

ROOT = Path(__file__).resolve().parents[3]
PAGE = (ROOT / "docs/PRACTICE_WORLDS.md").read_text(encoding="utf-8").replace("\u2212", "-")
SIZES = (125, 250, 500, 1000, 2000, 4000, 8000)


@pytest.fixture(scope="module")
def evidence() -> dict[str, Any]:
    text = (ROOT / "docs/evidence/practice_worlds.json").read_text(encoding="utf-8")
    made: dict[str, Any] = json.loads(text)
    return made


def _gain(evidence: dict[str, Any], cell: str, model: str, less: str) -> np.ndarray:
    units = evidence["units"][cell]
    return np.asarray(np.array(units[model]).mean(axis=1) - np.array(units[less]).mean(axis=1))


def _rows(heading: str) -> list[list[str]]:
    part = PAGE.split(heading)[1].split("\n### ")[0].split("\n## ")[0]
    return [[c.strip(" *") for c in line.split("|")[1:-1]]
            for line in part.splitlines() if line.startswith("| *")]  # fmt: skip


@pytest.mark.parametrize(
    ("model", "heading", "worlds"),
    [("learned", "### The network", 4), ("adaptive", "### The simple model", 2)],
)
def test_the_tables_say_what_the_scores_say(
    evidence: dict[str, Any], model: str, heading: str, worlds: int
) -> None:
    rows = _rows(heading)
    assert len(rows) == worlds * len(SIZES)
    for world, size, fitted, best, said, *_ in rows:
        cell, clear = f"{world}-{size.replace(',', '')}", []
        for shown, less in ((fitted, "etas"), (best, "etas-best")):
            x = _gain(evidence, cell, model, less)
            assert x.size == 200
            mean, error = (float(v) for v in shown.split(" ± "))
            assert mean == pytest.approx(x.mean(), abs=6e-5)
            assert error == pytest.approx(stats.sem(x), abs=6e-5)
            clear.append(stats.ttest_1samp(x, 0.0, alternative="greater").pvalue < 1e-3)
        assert (said == "found") == all(clear), cell
        if world in {"nothing", "missing"}:
            assert not any(clear)


def test_the_first_page(evidence: dict[str, Any]) -> None:
    def share(world: str, n: int, model: str, top: str) -> float:
        cell = f"{world}-{n}"
        room = _gain(evidence, cell, top, "etas-best").mean()
        return float(_gain(evidence, cell, model, "etas-best").mean() / room)

    clock = [round(100 * share("clock", n, "learned", "ceiling")) for n in SIZES[1:]]
    assert clock == [19, 52, 66, 77, 85, 87]
    hidden = [round(100 * share("hidden", n, "adaptive", "filter")) for n in SIZES[4:]]
    assert hidden == [25, 31, 30]
    alone = [np.mean(_gain(evidence, f"nothing-{n}", "learned", "etas") > 0) for n in SIZES]
    assert (round(min(alone), 2), round(max(alone), 2)) == (0.26, 0.46)
    needs = evidence["training_events_needed_with_100000_test_events"]
    assert needs["learned in clock"] == {"above": 125, "at_most": 250, "says": "recovered"}
    assert needs["adaptive in hidden"]["at_most"] == 2000
    for name in ("learned in nothing", "learned in missing", "learned in hidden"):
        assert needs[name]["at_most"] is None
    at_1000 = evidence["cells"]["clock-1000"]["learned"]["over_etas_best"]
    assert at_1000["test_events_for_one_catalogue"] == pytest.approx(870, rel=0.01)


def test_no_figure_where_more_test_events_cannot_help(evidence: dict[str, Any]) -> None:
    for world, model in (("clock", "learned"), ("hidden", "adaptive")):
        for n in SIZES[1:]:
            units = evidence["units"][f"{world}-{n}"]
            halves = np.array(units[model]) - np.array(units["etas-best"])
            together = np.prod(halves - halves.mean(axis=0), axis=1)
            said = evidence["cells"][f"{world}-{n}"][model]["over_etas_best"]
            stuck = halves.mean() > 0 and together.mean() > 2 * stats.sem(together)
            assert (said["test_events_for_one_catalogue"] == "no number is enough") == stuck
    alone = np.mean(_gain(evidence, "clock-250", "learned", "etas-best") > 0)
    assert round(float(alone), 2) == 0.68


def test_the_pattern_at_other_times() -> None:
    made = json.loads(
        (ROOT / "docs/evidence/practice_worlds_delays.json").read_text(encoding="utf-8")
    )
    assert made["data"] == "SYNTHETIC"
    part = PAGE.split("### The same planted pattern at other times")[1].split("\n### ")[0]
    cells = list(made["cells"].values())
    rows = [
        [c.strip() for c in r.split("|")[1:-1]] for r in part.splitlines() if r.startswith("| 0.0")
    ]
    assert len(rows) == len(cells) == 8
    for (_, _, room, shown, share), cell in zip(rows, cells, strict=True):
        gain = cell["over_etas_best"]
        assert float(room) == pytest.approx(cell["there_to_find"]["mean"], abs=6e-4)
        assert float(shown.split()[0]) == pytest.approx(gain["mean"], abs=6e-5)
        assert (share == "–") == (gain["mean"] <= 0)  # noqa: RUF001 - the page's own dash


def test_the_leak_as_the_page_shows_it(evidence: dict[str, Any]) -> None:
    for name, *cells in _rows("### The leak"):
        world, kind = re.split(r"\*?, ", name)
        model = "leaky" if kind == "leaky" else "learned"
        for shown, n in zip(cells, SIZES, strict=True):
            x = _gain(evidence, f"{world}-{n}", model, "etas")
            assert float(shown.split()[0]) == pytest.approx(x.mean(), abs=6e-4)
            if kind == "leaky":
                over = _gain(evidence, f"{world}-{n}", model, "ceiling")
                p = stats.ttest_1samp(over, 0.0, alternative="greater").pvalue
                assert ("refused" in shown) == (over.mean() > 0.003 and p < 1e-3)


def test_everything_is_synthetic_and_every_mark_passed(evidence: dict[str, Any]) -> None:
    second = json.loads(
        (ROOT / "docs/evidence/practice_worlds_ceiling.json").read_text(encoding="utf-8")
    )
    for held in (evidence, second, evidence["marks"]):
        assert held["data"] == "SYNTHETIC"
        assert "nothing about real earthquakes" in held["statement"]
    marks = evidence["marks"]
    assert all(v["passed"] for k, v in marks.items() if k.startswith("M"))
    for ours, theirs, bar in (
        (marks["C1 route 1"]["over_constant"], second["c1"]["own equation"], 0.03),
        (marks["C2 route 1"]["over_etas_best"], second["c2"]["standard"], 0.05),
    ):
        other = theirs["gain_over_constant" if bar == 0.03 else "gain_over_etas"]
        assert abs(ours[0] - other) < 3 * ours[1]
        assert ours[1] < bar * ours[0]

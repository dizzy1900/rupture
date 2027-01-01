"""``docs/ETAS_POSITIVE.md`` quotes the evidence, which follows from its own catalogues."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from rupture.pipelines import etas_positive as check
from rupture.pipelines import etas_positive_judge as judge
from rupture.scoring.recorded_event.gradient import to_unconstrained

DOCS = Path(__file__).resolve().parents[3] / "docs"


def held(name: str) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads((DOCS / "evidence" / name).read_text(encoding="utf-8"))
    return loaded


FOUND, AFTER = held("etas_positive.json"), held("etas_positive_followup.json")
WORLDS = ("A", "P", "B")
SHOWN = ("N", "E0", "E1", "E1 low", "E1 high", "P1", "P2", "P1w", "P1w low", "PW", "P1 true")
RIVALS = ("N", "E0", "E1", "E1 low", "E1 high")


def signed(value: float, places: int = 2) -> str:
    """A rounded number with its sign, and a plain zero without one."""
    text = f"{value:+.{places}f}"
    return (text[1:] if float(text) == 0.0 else text).replace("-", "\u2212")


def between(ends: list[float], places: int = 2) -> str:
    return f"[{', '.join(signed(v, places) for v in ends)}]"


def error_row(name: str) -> str:
    cells = []
    for world in WORLDS:
        for key in ("alpha", "ln_n100"):
            e = FOUND["worlds"][world]["errors"][name][key]
            mark = {"recovered": "", "open": " ?", "biased": " ✗"}[e["verdict"]]
            cells.append(f"{signed(e['mean'])} {between(e['interval_95'])}{mark}")
    return f"| {name} | " + " | ".join(cells) + " |"


def bias_row(mine: str, rival: str) -> str:
    verdicts = [
        FOUND["worlds"][w]["less_biased"][f"{mine} against {rival}"]["verdict"] for w in WORLDS
    ]
    return f"| {mine} against {rival} | " + " | ".join(verdicts) + " |"


def gain_row(mine: str, rival: str) -> str:
    cells = []
    for world in WORLDS:
        g = FOUND["worlds"][world]["gain"]["curve"][f"{mine} over {rival}"]
        cells.append(f"{signed(g['nats_per_event'], 4)} {between(g['interval_95'], 4)}")
    return f"| {mine} over {rival} | " + " | ".join(cells) + " |"


def after_row(mine: str, rival: str) -> str:
    cells = []
    for world in ("A", "P"):
        x = AFTER["worlds"][world]
        g = x["gain"][f"{mine} over {rival}"]
        cells += [
            x["less_biased"][f"{mine} against {rival}"]["verdict"],
            f"{signed(g['nats_per_event'], 4)} {between(g['interval_95'], 4)}",
        ]
    return f"| {mine} against {rival} | " + " | ".join(cells) + " |"


ROWS = (
    [error_row(n) for n in SHOWN]
    + [bias_row(m, r) for m in ("P1", "P2") for r in RIVALS]
    + [bias_row("P1w", "E1"), bias_row("P1w low", "E1 low")]
    + [gain_row(m, r) for m in ("P1", "P2") for r in RIVALS]
    + [gain_row("E1", "E0"), gain_row("E1 high", "E1")]
    + [after_row(m, r) for m in ("P1", "P2") for r in ("E0 low", "E0 high")]
)


@pytest.mark.parametrize("row", ROWS, ids=lambda r: r.split("|")[1].strip())
def test_the_page_shows_the_committed_row(row: str) -> None:
    assert row in (DOCS / "ETAS_POSITIVE.md").read_text(encoding="utf-8").splitlines()


def test_every_catalogue_ran_and_the_verdicts_are_the_ones_reported() -> None:
    assert FOUND["not_run"] == []
    assert all(FOUND["marks"][m]["passed"] for m in ("V1", "V2", "V3", "V5"))
    assert FOUND["outcome"] == {
        "P1": "dropped in favour of E1",
        "P2": "dropped in favour of E1",
        "P1w low against E1 low": "not shown to help",
    }


def test_the_evidence_follows_from_its_own_catalogues() -> None:
    for world in WORLDS:
        units, said = FOUND["catalogues"][world], FOUND["worlds"][world]
        assert len(units) == said["catalogues"] == 30
        for rival in RIVALS:
            assert judge.against(units, "P1", rival) == said["less_biased"][f"P1 against {rival}"]
            assert judge.gain(units, "P1", rival) == said["gain"]["curve"][f"P1 over {rival}"]
    assert judge.moved_by_place(FOUND["catalogues"]) == FOUND["detection_by_place"]
    worlds = FOUND["worlds"]
    assert judge.outcome(worlds, FOUND["marks"]) == FOUND["outcome"]


def test_the_errors_are_the_fitted_numbers_less_the_true_ones() -> None:
    for world in WORLDS:
        setup = check.setup_of(world)
        truth = check.readable(to_unconstrained(setup.parameters), setup.law)
        for name, one in FOUND["catalogues"][world][0]["fits"].items():
            got = check.readable(one["x"], setup.law)
            want = {k: got[k] - truth[k] for k in truth}
            assert one["error"] == pytest.approx(want, abs=1e-9), (world, name)

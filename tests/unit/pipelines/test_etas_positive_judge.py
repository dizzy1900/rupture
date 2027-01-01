"""The verdicts of ADR-0107 on made-up numbers: each row of the plan's tables, and partial runs."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from rupture.pipelines import etas_positive as made
from rupture.pipelines import etas_positive_judge as judge

Size = Callable[[str, str], float]
NOISE = np.random.default_rng(3).normal(0.0, 0.02, size=(64, 9))


def _unit(world: str, index: int, size: Size, **change: Any) -> dict[str, Any]:
    names = made.names_for(world, index)
    noise = NOISE[index]

    def one(name: str) -> dict[str, Any]:
        error = {k: size(world, name) + noise[i] for i, k in enumerate(judge.JUDGED)}
        return {
            "x": [0.0], "score": 1.0, "failure": None, "on_the_box": [], "evaluations": 9,
            "processor_seconds": 1.0, "error": error | {"ln_c": noise[3], "p": noise[4]},
        }  # fmt: skip

    scores = {n: {"score": 10.0 + noise[5], "expected": 100.0} for n in names}
    truth = {
        "observed": 100, "expected": 100.0 + 9.0 * noise[6], "slopes": noise.tolist(),
        "effective_targets": 90.0,
    }  # fmt: skip
    missing = {
        "events": 100, "missed": 9, "above_the_last": 40, "missed_above_the_last": 0,
        "missed_equal_to_the_last": 0, "beta": 2.3 + noise[7],
    }  # fmt: skip
    unit = {
        "missing": missing,
        "fits": {n: one(n) for n in names},
        "later": {"curve": {"n": 100} | scores, "positive": {"n": 40} | scores},
        "at_the_truth": {"P1": dict(truth), "P2": dict(truth)},
        "code": made.code(),
        "processor_seconds": 2.0,
    }
    if world in "APB" and index < made.TWO_STARTS:
        unit["second"] = {n: one(n) for n in made.TWICE}
    for path, value in change.items():
        *first, last = path.split("__")
        part = unit
        for key in first:
            part = part[key]
        part[last] = value
    return unit


def _combined(work: Path, size: Size, worlds: str = "A P B A0 B0 S", **change: Any) -> Any:
    for world, index in made.queue():
        if world in worlds.split():
            unit = _unit(world, index, size, **change)
            (work / f"{world}-{index:03d}.json").write_text(json.dumps(unit))
    found = judge.combine(work)
    json.dumps(found, allow_nan=False)
    return found


def _sizes(**by_name: float) -> Size:
    return lambda _world, name: by_name.get(name.replace(" ", "_"), 0.0)


def test_each_row_of_the_table(tmp_path: Path) -> None:
    rows = {
        "could replace E1": _sizes(E1_low=0.3),
        "could stand beside E1": _sizes(P1=0.2, E1_low=0.4),
        "dropped in favour of E1": _sizes(P1=0.4, E1_low=0.2),
    }
    for number, (verdict, size) in enumerate(rows.items()):
        (work := tmp_path / str(number)).mkdir()
        found = _combined(work, size)
        assert found["marks"]["V2"]["passed"]
        assert found["outcome"]["P1"] == verdict


def test_one_world_the_other_way_is_enough_to_drop(tmp_path: Path) -> None:
    def size(world: str, name: str) -> float:
        low, mine = (0.2, 0.4) if world == "B" else (0.4, 0.2)
        return {"E1 low": low, "P1": mine}.get(name, 0.0)

    assert _combined(tmp_path, size)["outcome"]["P1"] == "dropped in favour of E1"


@pytest.mark.parametrize(
    ("change", "mark"),
    [
        ({"missing__missed_above_the_last": 1}, "V1"),
        ({"at_the_truth__P1__expected": 150.0}, "V2"),
        ({"at_the_truth__P2__slopes": [1.0] * 9}, "V2"),
    ],
)
def test_no_verdict_where_the_construction_is_not_shown_right(
    tmp_path: Path, change: dict[str, Any], mark: str
) -> None:
    found = _combined(tmp_path, _sizes(), **change)
    assert not found["marks"][mark]["passed"]
    assert found["outcome"]["P1"].startswith("no verdict")


def _marks(change: Callable[[str, dict[str, Any]], None]) -> Any:
    units = {w: [_unit(w, i, _sizes()) for i in range(made.CATALOGUES[w])] for w in made.CATALOGUES}
    for world, here in units.items():
        for u in here:
            change(world, u)
    return judge.marks(units)


def test_v3_and_v5_can_fail() -> None:
    def slopes(world: str, u: dict[str, Any]) -> None:
        if world == "A0":
            u["at_the_truth"]["P2"]["slopes"] = [1.0 + s for s in u["at_the_truth"]["P2"]["slopes"]]

    def ends(_world: str, u: dict[str, Any]) -> None:
        for one in u.get("second", {}).values():
            one["score"] = 1.02

    def failed(_world: str, u: dict[str, Any]) -> None:
        u["fits"]["P1"]["failure"] = "refused: x"

    assert _marks(lambda *_: None)["V3"]["passed"]
    assert _marks(lambda *_: None)["V5"]["passed"]
    found = _marks(slopes)
    assert not found["V3"]["passed"]
    assert found["V2"]["passed"]
    assert not _marks(ends)["V5"]["passed"]
    assert not _marks(failed)["V5"]["passed"]


def test_a_forecast_loss_beyond_the_limit_forbids_replacing(tmp_path: Path) -> None:
    sizes = _sizes(E1_low=0.3)
    assert _combined(tmp_path, sizes)["outcome"]["P1"] == "could replace E1"
    behind = _combined(tmp_path, sizes, later__curve__P1={"score": 4.0, "expected": 100.0})
    assert behind["outcome"]["P1"] == "could stand beside E1"


@pytest.mark.parametrize("worlds", ["A P B", "A P", "S", ""])
def test_a_partial_run_is_judged_as_far_as_it_goes(tmp_path: Path, worlds: str) -> None:
    found = _combined(tmp_path, _sizes(), worlds)
    assert "S-000" in found["not_run"] or worlds == "S"
    if worlds == "A P B":
        assert found["outcome"]["P1"] == "could replace E1"
    else:
        assert "replace" not in found["outcome"]["P1"]
        assert not found["marks"]["V1"]["passed"]
    if "S" not in worlds:
        assert found["detection_by_place"] == {"verdict": judge.NOT_JUDGED}


def test_detection_by_place_is_the_change_from_a_to_s(tmp_path: Path) -> None:
    def size(world: str, name: str) -> float:
        moved = 0.3 * NOISE[0, 0] if world == "S" else 0.0
        return 0.5 + (0.3 + moved if world == "S" and name == "P1" else 0.0)

    units = {
        w: [_unit(w, i, size) | {"index": i} for i in range(made.CATALOGUES[w])]
        for w in made.CATALOGUES
    }
    for u in units["S"]:  # the change needs a spread to be judged
        for f in u["fits"].values():
            f["error"] = {k: v + 0.1 * NOISE[u["index"] + 20, 1] for k, v in f["error"].items()}
    found = judge.moved_by_place(units)
    assert found["P1"]["verdict"] == "moved"
    assert found["E1"]["verdict"] == "not shown to move"
    assert _combined(tmp_path, size)["label"] == "SYNTHETIC"


def test_failed_fits_are_left_out_and_counted() -> None:
    units = [_unit("A", i, _sizes(P1=0.2)) for i in range(4)]
    units[0]["fits"]["P1"] = {"failure": "refused: x"}
    assert judge.bias(judge.errors(units, "P1", "alpha"))["catalogues"] == 3
    for u in units:
        u["fits"]["P1"] = {"failure": "refused: x"}
    assert judge.bias(judge.errors(units, "P1", "alpha"))["verdict"] == judge.NOT_JUDGED
    assert judge.against(units, "P1", "E1") == {"verdict": judge.NOT_JUDGED}
    assert judge.in_errors(np.array([1.0, 1.0]))["z"] is None


def test_bias_and_gain_use_the_declared_limits() -> None:
    near = np.array([0.01, -0.02, 0.015, -0.01] * 5)
    assert judge.bias(near)["verdict"] == "recovered"
    assert judge.bias(near + 0.3)["verdict"] == "biased"
    assert judge.bias(np.array([-0.5, 0.6] * 10))["verdict"] == "open"
    units = [_unit("A", i, _sizes()) for i in range(6)]
    for u in units:
        u["later"]["curve"]["P1"] = {"score": 15.0, "expected": 100.0}
    won = judge.gain(units, "P1", "E1")
    assert won["nats_per_event"] == pytest.approx(0.05, abs=0.001)
    assert (won["verdict"], won["matters"]) == ("better", "yes")

"""The verdicts of the model told beforehand, on made-up rows with known answers. SYNTHETIC."""

from __future__ import annotations

import json

import numpy as np
import pytest

from rupture.pipelines import told_run as run
from rupture.pipelines import told_worlds as worlds

RNG = np.random.default_rng(7)


@pytest.fixture(autouse=True)
def _nothing_cut(monkeypatch: pytest.MonkeyPatch) -> None:
    """The tests speak of the plan as it was committed, whatever was cut or dropped later."""
    monkeypatch.setattr(run, "_cuts", dict)
    monkeypatch.setattr(run, "dropped", list)


def rows(n: int = 60, warned: int = 0, **shift: float | np.ndarray) -> list[run.Row]:
    """``n`` catalogues: fitted ETAS scores 0 with a scatter of its own; the others a shift off."""
    base = RNG.normal(0.0, 0.5, n)
    every = {"etas": 0.0, "etas-penalised": 0.0, "etas-wide": 0.0, "told-soft": 0.0, "told": 0.0,
             "truth": 0.5} | shift  # fmt: skip
    out = []
    for i in range(n):
        row: run.Row = {"warning": [0.5 if i < warned else 0.001, i < warned], "fits": [1, 1]}
        for k, v in every.items():
            value = float(np.asarray(v).ravel()[i % np.asarray(v).size]) + base[i]
            row[k] = [value, value]
        out.append(row)
    return out


def noise(n: int, scale: float = 0.002) -> np.ndarray:
    return np.random.default_rng(n).normal(0.0, scale, n)


def verdict(d: np.ndarray) -> run.Row:
    return run._verdict(np.asarray(d, dtype=float), 1)


def test_better_needs_the_mean_and_the_typical_catalogue() -> None:
    assert verdict(0.01 + noise(60))["verdict"] == "better"
    # One terrible fit of the opponent no longer spoils the mean test: the gain is clipped.
    d = 0.01 + noise(60)
    d[0] = 40.0
    found = verdict(d)
    assert found["verdict"] == "better"
    assert found["mean"] > 0.5 > found["clipped_mean"]
    # A few large gains and a typical catalogue that is behind: the mean alone.
    lopsided = np.where(np.arange(120) < 30, 0.09, -0.002) + noise(120, 0.0002)
    found = verdict(lopsided)
    assert found["verdict"] == "better in the mean only"
    assert found["typical"] == "behind"
    # Nearly all ahead by a hair, and a scatter too wide for the mean.
    hair = np.where(np.arange(60) < 52, 0.0005, -0.03) + noise(60, 0.0001)
    assert verdict(hair)["verdict"] == "ahead in the typical catalogue only"


def test_harm_has_a_smallest_size_and_a_clear_small_loss_is_not_harm() -> None:
    assert verdict(-0.01 + noise(60))["verdict"] == "harm"
    small = verdict(-0.001 + noise(60, 0.0005))
    assert small["verdict"] == "a clear small loss"
    assert small["level"]
    deep = noise(60)
    deep[:2] = -0.5
    assert verdict(deep)["verdict"] == "harm"
    one = noise(60)
    one[0] = -0.5
    assert verdict(one)["verdict"] == "not settled"
    assert verdict(noise(60))["level"]
    assert not verdict(noise(60, 0.05))["level"]


def test_few_catalogues_get_figures_and_no_verdict() -> None:
    found = verdict(0.01 + noise(29))
    assert found["verdict"] == "no verdict: fewer than 30 catalogues"
    assert found["ahead_in"] == 29
    assert "lower_95" not in found
    assert verdict(np.zeros(0))["verdict"] == "not run"


def test_ties_are_left_out_of_the_sign_test_and_counted() -> None:
    d = np.concatenate((np.zeros(40), 0.01 + noise(40)))
    found = verdict(d)
    assert found["ties"] == 40
    assert found["ahead_in"] + found["behind_in"] == 40
    assert found["typical"] == "ahead"


def test_the_cell_fills_failed_answers_in_both_ways() -> None:
    made = rows(60, told=0.01 + noise(60))
    made[0]["told"], made[0]["failed told"] = None, "ValueError: x"
    cell = run.Cell(made, 3)
    assert cell.failed["told"] == 1
    assert len(cell.both("told", "etas")) == 2
    assert cell.compare("told", "etas")["verdict"] == "better"
    # Scored as fitted ETAS the failures are ties; scored as the worst of the cell they are deep
    # losses. The two ways disagree, so nothing is settled.
    made[59]["told"] = [made[59]["etas"][0] - 0.3] * 2
    for r in made[:30]:
        r["told"], r["failed told"] = None, "ValueError: x"
    found = run.Cell(made, 3).compare("told", "etas")
    assert found["verdict"] == "not settled"
    assert "disagree" in found["why"]


def test_where_the_switch_answered_the_cell_says_so() -> None:
    made = rows(60, warned=40)
    found = run.judge_cell(made, "far", 500, 2)
    assert found["warned"] == 40
    assert found["compare"]["told less etas-wide"]["verdict"] == "answered as etas-wide in 40 of 60"
    assert found["compare"]["told less etas-wide"]["ties"] == 60


def test_damage_is_counted_against_the_better_of_two_rivals() -> None:
    loss = np.where(np.arange(60) < 12, -0.05, 0.0)
    made = rows(60, warned=4, **{"told-soft": loss, "etas-wide": 0.02})
    found = run.judge_cell(made, "far", 500, 2)
    assert found["damaged"] == 60  # 0.02 below etas-wide everywhere
    assert found["damaged_and_silent"] == 56
    made = rows(60, warned=4, **{"told-soft": loss})
    found = run.judge_cell(made, "far", 500, 2)
    assert (found["damaged"], found["damaged_and_silent"], found["others_warned"]) == (12, 8, 0)


def test_above_the_truth_is_refused_as_a_leak() -> None:
    made = rows(60, told=0.6 + noise(60))
    assert "told" in run.judge_cell(made, "nothing", 125, 1)["refused"]
    assert run.judge_cell(rows(60, told=0.01 + noise(60)), "nothing", 125, 1)["refused"] == []


def cells(gain: float, wrong: float, warned: int = 30) -> run.Row:
    out = {}
    for seed, world in enumerate(worlds.WORLDS):
        for n in worlds.SIZES:
            shift = wrong if world in worlds.OUTSIDE else gain
            made = rows(60, warned if world in worlds.OUTSIDE else 3,
                        **{"told": shift + noise(60), "told-soft": shift + noise(60),
                           "etas-prior": 0.004 + noise(60), "told-wide": noise(60)})  # fmt: skip
            if world == "home":
                for r in made:
                    r["law"] = {"slope": True, "scatter": False, "curve": False, "edge": False}
            out[f"{world}-{n}"] = run.judge_cell(made, world, n, seed)
    return out


def test_the_answers_are_put_in_the_plans_words() -> None:
    good = run.answers(cells(0.02, 0.0))
    first = good["1 stronger when told right"]
    assert first["answer"] == "yes, up to 500 events"
    assert first["cells"] == 15
    assert first["over_the_best_earlier_told_model_in_home"]["125"]["best_earlier"] == "etas-prior"
    second = good["2 nothing lost when told wrong"]
    assert second["answer"] == "yes"
    assert second["cells_judged"] == 30
    third = good["3 says so"]
    assert third["by_world"]["far"]["silent"] == 150
    assert third["by_world"]["far"]["shown_to_warn"]
    assert third["false_alarms"]["home"]["warned"] == 15

    bad = run.answers(cells(0.0, -0.02))
    assert bad["1 stronger when told right"]["answer"] == "not found in what was tried"
    assert bad["2 nothing lost when told wrong"]["answer"] == "no"

    no_more = run.answers(cells(0.004, 0.0))
    assert no_more["1 stronger when told right"]["answer"].endswith("models we already had do it")

    silent = run.answers(cells(0.02, 0.0, warned=3))
    assert not silent["3 says so"]["by_world"]["near"]["shown_to_warn"]


def test_every_rival_gets_three_counts_and_never_the_word_unbeaten() -> None:
    found = run.tally_rivals(cells(0.02, 0.0))
    assert found["etas"]["told better"] == 25  # the five worlds told right, five sizes
    assert sum(v for k, v in found["etas"].items() if k.startswith(("told", "not"))) == 55
    assert found["etas-prior"]["largest_lead_not_excluded"] >= 0.0


def test_the_band_of_false_alarms_is_the_one_in_the_plan() -> None:
    assert run.alarm_band(360) == [8, 33]
    assert run.exact_interval(0, 50)[0] == 0.0
    assert run.exact_interval(0, 50)[1] == pytest.approx(0.0711, abs=1e-3)
    assert run.exact_interval(5, 0) == [0.0, 1.0]


def test_the_cuts_are_those_of_the_plans_list(monkeypatch: pytest.MonkeyPatch) -> None:
    assert [run.catalogues_at("home", n) for n in worlds.SIZES] == [100, 100, 100, 30, 30]
    assert run.catalogues_at("clock", 125) == 60
    assert run.catalogues_at("sealed-a", 500) == 50
    total = sum(run.catalogues_at(w, n) for w in worlds.WORLDS for n in worlds.SIZES)
    assert total == 2580
    names = set(run.entrants("home", 125, 0, rivals=False))
    assert names == {"etas-wide", "told-soft", "told", "told-wide", "without-D", "etas-penalised",
                     "told-still", "only-BC", "only-AC", "only-AB", "only-A"}  # fmt: skip
    assert "only-A" not in run.entrants("hidden", 125, 0, rivals=False)
    assert "only-BC" not in run.entrants("home", 250, 0, rivals=False)
    assert "told-still" not in run.entrants("far", 125, 0, rivals=False)
    assert "only-BC" not in run.entrants("far", 125, 30, rivals=False)
    made = run.entrants("home", 125, 0, rivals=False)["only-AB"]
    assert made.parts == frozenset("AB")

    cut = {"fewer_catalogues": True, "no_large_outside": True, "switched_first": 20,
           "switched_at": [125, 500]}  # fmt: skip
    monkeypatch.setattr(run, "_cuts", lambda: cut)
    monkeypatch.setattr(run, "dropped", lambda: ["sealed-b"])
    assert run.catalogues_at("home", 125) == 80
    assert run.catalogues_at("far", 2000) == 0
    assert run.catalogues_at("sealed-b", 125) == 0
    assert run.catalogues_at("nothing", 2000) == 30
    assert "only-BC" not in run.entrants("home", 2000, 0, rivals=False)
    assert "only-BC" not in run.entrants("home", 125, 20, rivals=False)


def test_the_background_of_a_sealed_law_comes_from_the_freeze_commit() -> None:
    a, b = worlds.factor_of("0" * 40, "sealed-a"), worlds.factor_of("0" * 40, "sealed-b")
    assert a != b
    assert all(0.8 <= v <= 1.25 for v in (a, b))
    assert worlds.factor_of("1" * 40, "sealed-a") != a
    assert worlds.factor_of("0" * 40, "sealed-a") == a


def test_the_seeds_are_new_and_the_worlds_are_eleven() -> None:
    assert worlds.SEED == 20270801
    assert len(worlds.WORLDS) == 11
    assert len(worlds.OUTSIDE) == 6
    with pytest.raises(RuntimeError, match="after the freeze"):
        worlds.generator(worlds.JUDGING, "home", 125, 0)
    first = worlds.generator(worlds.CHECKS, "home", 125, 0).random()
    assert first != worlds.generator(worlds.DESIGN, "home", 125, 0).random()
    made, truth, law = worlds.judged(worlds.DESIGN, "near", 60, 0)
    assert made.times.size == 560
    assert truth is not None
    assert law is None
    assert worlds.reference("home", 125) is None
    assert worlds.reference("near", 125) is not None
    assert worlds.edge_of_range(worlds.NEAR)


def test_no_verdict_is_never_a_yes() -> None:
    """Twenty-five catalogues a cell, and ``told`` 0.05 below every rival outside its range."""
    out = {}
    for seed, world in enumerate(worlds.WORLDS):
        for n in worlds.SIZES:
            shift = -0.05 if world in worlds.OUTSIDE else 0.02
            made = rows(25, 3, **{"told": shift + noise(25), "told-soft": shift + noise(25)})
            if world == "home":
                for r in made:
                    r["law"] = {"slope": True, "scatter": False, "curve": False, "edge": False}
            out[f"{world}-{n}"] = run.judge_cell(made, world, n, seed)
    found = run.answers(out)
    second = found["2 nothing lost when told wrong"]
    assert second["cells_judged"] == 0
    assert second["answer"] != "yes"
    assert "30 cells left without a verdict" in second["answer"]
    assert found["1 stronger when told right"]["answer"] == "not found in what was tried"
    del out["far-125"]  # a cell that never ran is left out too, and said
    assert (
        "30 cells left without a verdict"
        in run.answers(out)["2 nothing lost when told wrong"]["answer"]
    )


def test_harm_under_one_way_of_filling_failed_answers_is_not_nothing() -> None:
    d = 0.01 + noise(50)
    d[0] = -0.12
    made = rows(50, told=d)
    for r in made[1:3]:
        r["told"], r["failed told"] = None, "ValueError: x"
    found = run.Cell(made, 1).compare("told", "etas")
    assert found["harm_either_way"]
    assert found["verdict"] == "not settled"
    assert run._matters(found) == "not settled"
    assert found["lower_95"] <= found["filled_as_worst"]["lower_95"]


def test_what_scores_above_the_truth_is_held_back_and_blocks_a_yes() -> None:
    held = cells(0.6, 0.0)
    assert held["home-125"]["compare"]["told less etas"]["verdict"] == run.HELD_BACK
    found = run.answers(held)
    assert found["1 stronger when told right"]["answer"].startswith("held back")
    leak = cells(0.02, 0.6)
    assert run.answers(leak)["2 nothing lost when told wrong"]["answer"] != "yes"
    assert run.tally_rivals(leak)["etas"]["held back"] == 30


def test_deep_losses_are_also_asked_over_the_sizes_of_a_world() -> None:
    by_cell = {}
    for world in ("far", "home"):
        for n in worlds.SIZES:
            d = noise(40)
            d[0] = -0.5  # one in each size: no cell is harmed, the world is
            made = rows(40, 3, **{"told": d, "told-soft": d})
            if world == "home":
                for r in made:
                    r["law"] = {"slope": True, "scatter": False, "curve": False, "edge": False}
            by_cell[f"{world}-{n}"] = made
    judged = {k: run.judge_cell(v, k.rsplit("-", 1)[0], 125, 1) for k, v in by_cell.items()}
    assert all(c["compare"]["told less etas"]["verdict"] != "harm" for c in judged.values())
    pooled = run.deep_over_sizes(by_cell)
    assert pooled["far"]["told less etas"] == {
        "catalogues": 200, "deep_losses": 5, "deep_losses_filled_as_worst": 5, "harm": True,
        "harm_either_way": True,
    }  # fmt: skip
    found = run.answers(judged, pooled)
    assert found["2 nothing lost when told wrong"]["answer"] == "no"
    assert found["1 stronger when told right"]["answer"] == "no: harm"
    assert "home over its sizes" in found["1 stronger when told right"]["harm_in"]


def test_a_model_that_fails_is_recorded_and_the_run_goes_on() -> None:
    class Broken:
        def fit(self, times: np.ndarray, magnitudes: np.ndarray) -> None:
            raise AttributeError("no branch")

        def rates(self, times: np.ndarray, magnitudes: np.ndarray, edges: np.ndarray) -> None:
            return None

    made, _, _ = worlds.judged(worlds.DESIGN, "nothing", 125, 0)
    row, took = run.score_all(made, {"broken": Broken()})
    assert row["broken"] is None
    assert row["failed broken"] == "AttributeError: no branch"
    assert "broken" in took
    silent = rows(40)
    silent[0]["warning"] = None  # the model's own fit failed: no warning, counted as silent
    found = run.judge_cell(silent, "far", 125, 1)
    assert found["no_warning_number"] == 1
    assert found["warned"] == 0


def test_only_the_plans_cuts_can_be_made(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.undo()
    run._cuts.cache_clear()
    monkeypatch.setattr(run, "FOLDER", tmp_path)
    (tmp_path / "cuts.json").write_text('{"switched_first": 5}')
    with pytest.raises(RuntimeError, match="not a cut of the plan"):
        run._cuts()
    run._cuts.cache_clear()
    (tmp_path / "cuts.json").write_text('{"switched_first": 20, "no_large_outside": true}')
    assert run._cuts()["switched_first"] == 20
    run._cuts.cache_clear()


def test_the_judged_files_combine_into_one_result_that_can_be_written(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:  # type: ignore[no-untyped-def]
    label = {"SAYS": "a law", "KIND": "in kind", "OUTSIDE": True}
    monkeypatch.setattr(worlds, "sealed", lambda world: label)
    by_cell = {}
    for world in worlds.WORLDS:
        for n in worlds.SIZES:
            shift = 0.0 if world in worlds.OUTSIDE else 0.02
            made = rows(35, 20 if world == "far" else 2,
                        **{"told": shift + noise(35), "told-soft": shift + noise(35),
                           "without-D": shift + noise(35), "fifth": 0.01 + noise(35)})  # fmt: skip
            for i, r in enumerate(made):
                r["worth"] = [3.5, 2.0]
                if world == "home":
                    r["law"] = {"slope": i % 2 == 0, "scatter": False, "curve": False,
                                "edge": False}  # fmt: skip
                if i < 20:
                    r["only-AB"] = [v - 0.001 for v in r["without-D"]]
            made[3]["told-soft"], made[3]["failed told-soft"] = None, "LinAlgError: singular"
            made[3]["warning"] = None
            by_cell[f"{world}-{n}"] = made
    for index in range(35):
        body = {"code": {"A": "a", "B": "b", "C": "c"}, "index": index, "processor_seconds": 2.0,
                "cells": {k: v[index] for k, v in by_cell.items()}}  # fmt: skip
        (tmp_path / f"judged-{index:03d}.json").write_text(json.dumps(body))
    found = run.combine(tmp_path)
    again = json.loads(json.dumps(found))  # nothing in it that cannot be written
    assert again["indexes"] == 35
    assert again["cut_short"]
    assert again["processor_seconds"] == 70
    assert again["sealed_worlds_own_labels"]["sealed-c"]["KIND"] == "in kind"
    assert again["answers"]["1 stronger when told right"]["answer"].startswith("yes, up to 500")
    cell = again["cells"]["home-125"]
    assert cell["failed"] == {"told-soft": 1}
    assert cell["no_warning_number"] == 1
    assert cell["compare"]["without-D less only-AB"]["catalogues"] == 20
    assert cell["compare"]["without-D less only-AB"]["verdict"].startswith("no verdict")
    assert again["scores"]["home-125"]["warning"][3] is None
    assert again["scores"]["home-125"]["worth_at_fit"][0] == 3.5
    assert again["answers"]["3 says so"]["by_world"]["far"]["warned"] == 95  # one gave no number
    assert again["deep_losses_over_sizes"]["far"]["told less etas"]["catalogues"] == 175
    (tmp_path / "judged-035.json").write_text(
        json.dumps({"code": {"A": "z"}, "index": 35, "processor_seconds": 1.0, "cells": {}})
    )
    with pytest.raises(RuntimeError, match="different code"):
        run.combine(tmp_path)

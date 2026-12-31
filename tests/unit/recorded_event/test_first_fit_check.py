"""The starts, the floors and the rules that judge them (ADR-0097). SYNTHETIC only."""

from __future__ import annotations

import json
import math
from itertools import combinations
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from rupture.pipelines import first_fit_check as check
from rupture.pipelines import recorded_event_fit as fit
from rupture.scoring.recorded_event.gradient import SIGMA, TAU, model_at
from rupture.scoring.recorded_event.gradient import D as DISTANCE
from rupture.scoring.recorded_event.model import recorded_event_etas_i
from rupture.scoring.recorded_event.synthetic import TRUE_PARAMETERS, default_setup

LAW = default_setup("hard").law


def _start(name: str, model: fit.Model) -> np.ndarray:
    return fit.declared_start(name, model, targets=1000, days=1200.0, area_km2=2e5, law=LAW)


def test_every_pair_of_declared_starts_differs_in_every_free_parameter() -> None:
    for model in check.MODELS:
        starts = [_start(n, model)[list(fit.FREE[model])] for n in "gpm"]
        for a, b in combinations(starts, 2):
            assert np.all(a != b)


def test_starts_lie_inside_the_box_and_say_what_they_say() -> None:
    for model in check.MODELS:
        for name in "gpm":
            x = _start(name, model)
            assert all(a < v < b for v, (a, b) in zip(x, fit.FIT_BOX, strict=False))
    p = model_at(recorded_event_etas_i(TRUE_PARAMETERS), _start("g", "E1")).parameters
    assert p.tau == pytest.approx(365.0)
    assert p.omega == pytest.approx(0.0, abs=1e-12)  # 2e-16 since ADR-0098, which made that safe
    assert p.mu == pytest.approx(0.5 * 1000 / (1200.0 * 2e5))
    kappa0 = math.exp(_start("g", "E1")[1])
    assert kappa0 * fit.mean_productivity(1.1, LAW) == pytest.approx(0.5)


def test_the_start_after_e1_keeps_or_resets_the_taper_only() -> None:
    e1 = _start("p", "E1")
    kept, reset = (fit.start_after_e1(e1, reset_tau=r) for r in (False, True))
    assert kept[TAU] == e1[TAU]
    assert reset[TAU] == pytest.approx(math.log(365.0))
    assert np.flatnonzero(kept != reset).tolist() == [TAU]


def test_the_floors_are_the_declared_ones() -> None:
    assert math.exp(fit.FIT_BOX[SIGMA][0]) == pytest.approx(2.0)
    assert math.exp(fit.FIT_BOX[DISTANCE][0]) == pytest.approx(0.1)


def _fits(**scores: float | None) -> dict[str, dict[str, Any]]:
    return {
        n: {"score": s, "failure": "refused" if s is None else None, "evaluations": 10}
        for n, s in scores.items()
    }


def _unit(index: int, fits: dict[str, dict[str, Any]]) -> dict[str, Any]:
    return {"index": index, "fits": {"E1": fits}}


def test_a_recipe_is_held_to_the_best_of_all_starts() -> None:
    good = _unit(0, _fits(g=5.0, p=5.005, m=1.0, o=5.0))
    beaten = _unit(1, _fits(g=5.0, p=5.0, m=5.0, o=5.3))
    far = _unit(2, _fits(g=5.0, p=5.0, m=5.0, o=6.0))
    assert check.judge_recipe([good, beaten], "E1", "gp")["passed"]
    assert not check.judge_recipe([good, far], "E1", "gp")["passed"]  # one miss, but too large
    assert not check.judge_recipe([beaten, beaten], "E1", "gp")["passed"]
    found = check.judge_recipe([good, beaten, far], "E1", "gp")
    assert (found["misses"], found["misses_where_they_agree"], found["two_best_agree"]) == (2, 2, 3)


def test_a_failed_start_counts_as_no_score() -> None:
    fits = _fits(g=None, p=None, o=5.0)
    assert check.miss_of(fits, "gp") == math.inf
    assert not check.judge_recipe([_unit(0, fits)], "E1", "gp")["passed"]
    assert check.miss_of(_fits(g=None, p=5.0, o=5.0), "gp") == 0.0


def test_the_cheapest_passing_recipe_is_chosen() -> None:
    fits = {
        n: {"score": 5.0, "failure": None, "evaluations": e, "on_the_box": []}
        for n, e in (("g", 30), ("p", 40), ("m", 20), ("o", 9), ("a", 50), ("b", 10))
    }
    units = [{"index": i, "fits": dict.fromkeys(check.MODELS, fits)} for i in range(3)]
    found = check.select(units)
    assert found["E1"]["chosen"] == "gm"
    assert found["E2"]["chosen"] == "bm"


def test_rounding_makes_places_coincide_and_the_jitter_parts_them() -> None:
    cat, truth, _ = check.draw(902)
    assert cat.as_recorded().synthetic
    sharp = check.rounded(cat)
    held = check.map_under(truth[: check.SHARE], sharp)
    assert check.coincident(sharp, held) > 0
    assert check.coincident(sharp, None) > 0
    moved = check.rounded(cat, np.random.default_rng(1))
    assert check.coincident(moved, check.map_under(truth[: check.SHARE], moved)) == 0
    a, b = sharp.catalogue, moved.catalogue
    assert float(np.max(np.abs(a.lon - b.lon))) <= check.JITTER
    assert np.array_equal(a.days, b.days)


def test_a_bounded_score_does_not_pass_for_an_unbounded_one() -> None:
    assert check._rises([0.0, 1.0, 11.0, 21.0], 10.0)["passed"]
    assert not check._rises([0.0, 1.0, 11.0, 12.0], 10.0)["passed"]
    assert not check._rises([0.0, 0.0, 0.0, 0.0], 0.0)["passed"]


def test_one_climb_from_a_declared_start_beats_the_start() -> None:
    cat, _, _ = check.draw(903)
    scored = check.inputs_of(cat)
    x0 = scored.start("g", "E1")
    found = fit.climb(check._base("E1"), x0, scored, [0, 1])
    assert found["failure"] is None
    assert found["x"][2:] == x0[2:].tolist()
    again = fit.climb(check._base("E1"), np.asarray(found["x"]), scored, [0, 1])
    assert abs(again["score"] - found["score"]) < fit.SAME_MAXIMUM


def test_confirmation_waits_for_the_choice(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="wait for the choice"):
        check.run("starts", range(24, 25), tmp_path, tmp_path / "none.json")


def test_a_unit_of_other_code_is_refused(tmp_path: Path) -> None:
    (tmp_path / "starts-0.json").write_text(json.dumps({"code": "other"}))
    with pytest.raises(RuntimeError, match="other code"):
        check.read_units(tmp_path, "starts", [0])


def test_the_ceiling_stops_the_run(tmp_path: Path) -> None:
    spent = {"processor_seconds": 3600.0 * check.CEILING_HOURS}
    (tmp_path / "starts-0.json").write_text(json.dumps(spent))
    assert check.run("starts", range(1, 2), tmp_path, tmp_path / "none.json") == 3
    assert not (tmp_path / "starts-1.json").exists()

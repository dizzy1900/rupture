"""The old map: its worlds, the model that leans on it, its rivals and the tests. SYNTHETIC."""

from __future__ import annotations

import math
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from rupture.pipelines import old_map_checks as checks
from rupture.pipelines import old_map_models as models
from rupture.pipelines import old_map_run as runs
from rupture.pipelines import old_map_tests as tests
from rupture.pipelines import old_map_worlds as worlds


def made(name: str, events: int = 300, index: int = 0, training: int = 200) -> worlds.Catalogue:
    rng = worlds.generator(worlds.DEBUGGING, name, events, index)
    return worlds.draw(rng, name, events, training)


@pytest.mark.parametrize("name", list(worlds.WORLDS))
def test_a_world_is_a_catalogue(name: str) -> None:
    c = made(name)
    assert c.times.size == 300
    assert np.all(np.diff(c.times) > 0.0)
    assert worlds.inside(c.x, c.y).all()
    child = np.flatnonzero(c.hidden.parent >= 0)
    assert np.all(c.hidden.parent[child] < child)
    same = np.array_equal(c.x, c.hidden.x)
    assert same == c.world.exact


def test_outdated_renews_half_the_faults_when_training_ends() -> None:
    c = made("outdated")
    old, new = c.hidden.guide
    assert c.hidden.renewed == c.times[199]
    assert np.array_equal(old.x == new.x, [False] * 4 + [True] * 4)


def test_the_structure_adds_up_to_one() -> None:
    faults = made("lot").hidden.guide[0]
    middle = np.arange(0.25, 100.0, 0.5)
    x, y = (a.ravel() for a in np.meshgrid(middle, middle))
    assert faults.density(x, y).sum() * 0.25 == pytest.approx(1.0, abs=1e-3)


def test_the_slopes_of_the_likelihood() -> None:
    past = models.Past.of(made("middling", 200))
    loss = models.Likelihood(past)
    maps = models.make_maps(past, checks.GIVEN)
    loss.maps = maps.parts[:, loss.first :]
    loss.more = loss.near * (maps.ratio[loss.source, loss.target] - 1.0)[:, None]
    z = np.array([math.log(0.02), 0.1, -0.2, 0.3, 0.0, -0.5, math.log(0.6), 1.2, math.log(0.02),
                  math.log(0.25), math.log(1.5), 0.6, math.log(0.7), 0.35])  # fmt: skip
    steps = np.eye(z.size) * 1e-5
    counted = [(loss(z + e)[0] - loss(z - e)[0]) / 2e-5 for e in steps]
    assert loss(z)[1] == pytest.approx(counted, abs=1e-4)


def test_no_lean_is_round_etas_and_nothing_looks_ahead() -> None:
    assert checks.k5()["passes"]
    past = models.Past.of(made("lot", 260))
    fits = models.Fits(dict.fromkeys(models.MODELS, checks.GIVEN))
    rows = models.score(past, fits, 200, ("map", "oldmap", "stretch"))
    assert np.array_equal(rows["map"], rows["oldmap"])
    assert np.array_equal(rows["map"], rows["stretch"])


def test_leaning_on_the_map_leaves_the_whole_rate_alone() -> None:
    past = models.Past.of(made("lot", 260))
    law = checks.GIVEN
    fits = models.Fits({"map": law, "oldmap": replace(law, extra=0.9)})
    rows = models.score(past, fits, 200, ("map", "oldmap"))
    assert np.array_equal(rows["map"][:, 0], rows["oldmap"][:, 0])
    assert not np.array_equal(rows["map"][:, 1], rows["oldmap"][:, 1])


def test_the_circle_mean_of_an_even_map_is_even() -> None:
    grid = np.full((models.ACROSS, models.ACROSS), 2.0)
    means = models.circle_means(grid, 1.0, 99.0)
    far = math.hypot(99.0, 99.0) < models.RADII
    assert means[~far] == pytest.approx(2.0)
    assert means[far] == pytest.approx(1.0 / worlds.AREA)


def test_cases_are_chosen_without_looking_at_direction() -> None:
    past = models.Past.of(made("blurred", 900))
    cases = tests.find_cases(past, 1.0, first=100)
    assert cases.shape[0] > 10
    turned = models.Past(past.t, past.k, past.y, 100.0 - past.x, past.kept)
    assert np.array_equal(cases, tests.find_cases(turned, 1.0, first=100))
    r = np.hypot(*(a[cases[:, 1]] - a[cases[:, 0]] for a in (past.x, past.y)))
    assert np.all((r >= 3.0) & (r <= 30.0))


def test_default_places_are_left_out() -> None:
    c = made("nodes", 600)
    kept = tests.kept_places(c.x, c.y)
    at_node = (c.x % 10.0 == 5.0) & (c.y % 10.0 == 5.0)
    assert np.all(at_node[~kept])
    assert (~kept).sum() > 50


def test_opposite_points_share_one_coin() -> None:
    c = made("middling", 900)
    past = models.Past.of(c)
    terms = tests.case_terms(past, checks.GIVEN, tests.find_cases(past, 1.0, first=100))
    pull = np.array([1.5, -0.4, 0.7])
    other = replace(terms, map_there=terms.map_there[:, ::-1], lean=terms.lean[:, ::-1],
                    rest=terms.rest[:, ::-1], step=-terms.step)  # fmt: skip
    assert terms.chance(pull, 0.3) + other.chance(pull, 0.3) == pytest.approx(1.0)


def test_the_true_law_beats_a_wrong_one() -> None:
    c = made("lot", 700)
    law = runs.truth_numbers(c.world)
    rows = models.score_truth(c, law, 400)
    assert rows[:, 1].mean() > rows[:, 2].mean()
    with pytest.raises(ValueError, match="not calculated"):
        models.score_truth(made("blurred"), law, 200)


def test_the_way_the_sibling_asks() -> None:
    c = made("lot", 220)
    t, m, x, y = (a[:200] for a in (c.times, c.magnitudes, c.x, c.y))
    model = models.OldMap()
    model.fit(t, m, x, y)
    when, where = model.log_density(t, m, x, y, (float(t[-1]) + 1.0, 50.0, 50.0))
    assert math.isfinite(when)
    assert math.isfinite(where)


def test_judging_needs_a_committed_amendment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(runs, "AMENDMENT", "experiments/_old-map-aftershocks/never.md")
    assert runs.main(["test", "--work", str(tmp_path), "--judging"]) == 2
    assert not list(tmp_path.iterdir())


def test_the_verdicts() -> None:
    rng = np.random.default_rng(1)

    def rows(gain: float) -> dict[str, dict[str, object]]:
        return {
            f"lot/400/{i}": {
                "round": [0.0, -7.1], "map": [0.0, -7.0], "stretch": [0.0, -7.0],
                "oldmap": [0.0, -7.0 + gain + 0.01 * rng.normal()], "follows": 0.9,
                "line": [0.1, 1.0, 3.0],
            }
            for i in range(40)
        }  # fmt: skip

    said = {g: runs.judge_forecasts(rows(g))["lot/400"]["verdict"] for g in (0.1, 0.03, 0.0)}
    assert said == {0.1: "found", 0.03: "there, but small", 0.0: "not found"}

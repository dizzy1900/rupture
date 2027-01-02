"""The practice worlds with a map: honest places, a known best score, no look ahead. SYNTHETIC."""

from __future__ import annotations

import math
from dataclasses import replace
from functools import partial
from typing import Any

import numpy as np
import pytest

from rupture.pipelines import practice_map_entrants as own
from rupture.pipelines import practice_map_run as run
from rupture.pipelines import practice_map_worlds as worlds
from rupture.pipelines.practice_worlds import ABOVE, ModelError, productivity, refused

NAMES = list(worlds.MAP_WORLDS)


def drawn(name: str, training: int = 80, test: int = 30, index: int = 0) -> worlds.MapCatalogue:
    rng = worlds.map_generator(worlds.DEBUGGING, name, training, index)
    return worlds.draw_map(rng, name, training, test)


@pytest.mark.parametrize("name", NAMES)
def test_a_catalogue_is_in_the_square_in_order_and_comes_again(name: str) -> None:
    made, again = drawn(name), drawn(name)
    assert np.array_equal(made.x, again.x)
    assert np.all(np.diff(made.times) >= 0.0)
    for at in (made.x, made.y):
        assert at.min() >= 0.0
        assert at.max() < worlds.SIDE


def test_no_two_purposes_share_a_catalogue() -> None:
    first = {
        float(worlds.map_generator(p, w, n, 0).random())
        for p in range(7) for w in NAMES for n in worlds.SIZES
    }  # fmt: skip
    assert len(first) == 7 * 5 * 3


@pytest.mark.parametrize("name", ["nothing", "stretched", "steps"])
def test_the_true_law_is_the_plain_sum_over_every_past_event(name: str) -> None:
    """The best score worked out again event by event, with brute force inside the cell."""
    made = drawn(name, 40, 6)
    law = run.hidden_law(made)
    got = worlds.map_ceiling(made)
    cells, n = worlds.true_map(made), made.training
    number = productivity(0.7, 1.3)
    grid = (np.arange(40) + 0.5) / 40 * worlds.CELL
    for q in range(6):
        i = n + q
        wait = made.times[i] - made.times[i - 1]
        slot = int(np.searchsorted(worlds.EDGES, wait, side="right")) - 1
        column, row = int(made.x[i] // worlds.CELL), int(made.y[i] // worlds.CELL)
        total, here, due = 0.2, 0.2 * cells[column, row], 0.2 * wait
        for j in range(i):
            k, age = made.bins[j], made.times[i - 1] - made.times[j]

            def left(u: float, age: float = age) -> float:
                return float((1.0 + (age + u) / 0.01) ** -0.2)

            a, b = worlds.EDGES[slot], worlds.EDGES[slot + 1]
            fade = (left(a) - left(b)) / (b - a)
            at = (made.x[j : j + 1], made.y[j : j + 1], made.bins[j : j + 1])
            inside = float(law.zones.cells(*at).sum())
            gx = worlds.LINES[column] + grid - made.x[j]
            gy = worlds.LINES[row] + grid - made.y[j]
            dx, dy = (a.ravel() for a in np.meshgrid(gx, gy))
            hit = float(law.zones.density(dx, dy, np.full(dx.size, k)).mean()) * worlds.CELL**2
            total += number[k] * fade * inside
            here += number[k] * fade * hit
            due += number[k] * inside * (
                _slot_integral(left, slot, wait) if slot else fade * wait
            )  # fmt: skip
        assert got[q, 0] == pytest.approx(math.log(total) - due, abs=1e-9)
        assert got[q, 1] == pytest.approx(math.log(here / total), abs=0.02)


def _slot_integral(left: Any, slot: int, wait: float) -> float:
    """Whole slots exactly, and the last one in part, at its mean."""
    a, b = float(worlds.EDGES[slot]), float(worlds.EDGES[slot + 1])
    return float(left(0.0) - left(a) + (left(a) - left(b)) * (wait - a) / (b - a))


def test_what_falls_outside_the_square_is_counted_out() -> None:
    law = worlds.true_law(worlds.MAP_WORLDS["nothing"])
    edge, middle = (
        float(law.zones.cells(np.array([x]), np.array([50.0]), np.array([0])).sum())
        for x in (0.0, 50.0)
    )
    assert edge == pytest.approx(0.5, abs=0.01)
    assert middle > 0.95


def test_the_limit_is_the_ceiling_where_nothing_is_hidden() -> None:
    for name in ("nothing", "steps"):
        made = drawn(name)
        assert np.array_equal(worlds.map_limit(made), worlds.map_ceiling(made))


def test_every_wrong_edge_or_place_is_noticed() -> None:
    """Small copies of marks M1, M2 and M3(b)."""
    held = run.judge_world("nothing", [run.world_piece("nothing", 90, 12)])
    assert held["M1 nothing"]["passed"]
    assert held["M2 nothing"]["passed"]
    made = drawn("blurred", 250, 200)
    top = worlds.map_ceiling(made).sum(axis=1).mean()
    wrong = run.wrong_laws(made)
    for label in ("the error turned", "around the recorded place", "the map moved by one cell"):
        assert wrong[label]().sum(axis=1).mean() < top, label


@pytest.mark.parametrize("name", ["stretched", "moving"])
def test_every_entrant_scores_the_same_both_ways(name: str) -> None:
    made = drawn(name)
    for label, make in run.makers().items():
        quick = make(made).quick(made)
        slow = worlds.score_map(make(made), made)
        assert np.abs(quick - slow).max() < 1e-8, label


def test_a_later_event_changes_no_earlier_answer() -> None:
    made = drawn("moving")
    other = replace(made, x=np.append(made.x[:-10], 100.0 - made.x[-10:] - 1e-9))
    for label in ("recent", "spot"):
        make = run.makers()[label]
        a, b = (worlds.score_map(make(c), c)[:-10] for c in (made, other))
        assert np.array_equal(a, b), label


@pytest.mark.parametrize("classes", [False, True])
def test_the_slopes_of_the_likelihood_are_its_slopes(classes: bool) -> None:
    made = drawn("nothing", 80, 30)
    loss = own.PairLoss(made.times, made.bins, made.x, made.y, 40)
    if classes:
        loss.design = own.CLASS_DESIGN
        loss.reshape(own.error_shape(np.array([0.3, 1.0, 0.5]), worlds.ORDINARY))
    sizes = [0.2, 0.5, 0.8, 1.0, 1.2] if classes else [0.7, 0.5]
    z = np.array([-1.5, -0.6, 1.1, -3.5, -2.0, *sizes, -0.4])
    slopes = loss(z)[1]
    for k, step in enumerate(1e-5 * np.eye(z.size)):
        by_hand = (loss(z + step)[0] - loss(z - step)[0]) / 2e-5
        assert slopes[k] == pytest.approx(by_hand, abs=1e-4)


def test_the_network_is_the_one_of_the_repository() -> None:
    assert run.mark_network(60)["M9"]["passed"]


def test_answering_with_the_next_event_is_refused() -> None:
    gain = []
    for index in range(2):
        rng = worlds.map_generator(worlds.PRACTICE, "nothing", 250, index)
        made = worlds.draw_map(rng, "nothing", 250)
        cheat = worlds.fit_and_score_map(partial(run.LooksItUp, "nothing", 2), made)
        gain.append(float((cheat - worlds.map_ceiling(made)).sum(axis=1).mean()))
    assert refused(np.array(gain))


class _Fixed:
    """A model that gives one answer."""

    def __init__(self, answer: Any) -> None:
        self.answer = answer

    def fit(self, *columns: Any) -> None:
        del columns

    def rates(self, *given: Any) -> Any:
        del given
        return self.answer


@pytest.mark.parametrize(
    "answer", [np.ones((70, 625)), np.full((70, 25, 25), -1.0), np.full((70, 25, 25), np.nan),
               np.zeros((70, 25, 25)), None, "x"],
)  # fmt: skip
def test_an_answer_that_is_no_rate_is_refused_by_name(answer: Any) -> None:
    with pytest.raises(ModelError):
        worlds.fit_and_score_map(lambda: _Fixed(answer), drawn("nothing"))


def test_an_even_model_has_the_score_of_an_even_model() -> None:
    made = drawn("nothing")
    even = worlds.fit_and_score_map(lambda: _Fixed(np.full((70, 25, 25), 0.3 / 625)), made)
    wait = np.diff(made.times[made.training - 1 :])
    assert even[:, 0] == pytest.approx(math.log(0.3) - 0.3 * wait)
    assert even[:, 1] == pytest.approx(np.full(wait.size, -math.log(625.0)))


def test_places_to_train_on_are_never_scored() -> None:
    t, size, x, y = worlds.more_map_catalogues("steps", 250, 0, test=10)
    assert t.size == size.size == x.size == y.size == 260
    with pytest.raises(ValueError, match="0"):
        worlds.more_map_catalogues("steps", 250, -1)


def test_the_verdict_needs_both_parts() -> None:
    """A gain in WHEN alone is not a find about where."""
    rng = np.random.default_rng(1)
    noise = {k: rng.normal(0.0, 0.01, (60, 4)) for k in ("a", "b")}
    row = [-1.0, -1.0, -5.0, -5.0]
    base = {k: row for k in ("ceiling", "limit", "etas", "etas-best", "etas-told", "smoothed",
                             "leaky", *run.JUDGED)}  # fmt: skip
    rows = []
    for i in range(60):
        when = (np.array(row) + [0.2, 0.2, 0.0, 0.0] + noise["a"][i] * [1, 1, 0, 0]).tolist()
        where = (np.array(row) + [0.0, 0.0, 0.1, 0.1] + noise["b"][i]).tolist()
        rows.append(base | {"ceiling": [0.0] * 4, "line": when, "spot": where})
    held = run.judge_cell(rows, "stretched", run.Clearly(60))
    assert held["line"]["verdict"] == "not settled"
    assert held["spot"]["verdict"] == "found"
    assert held["recent"]["verdict"] == "not found"


def test_the_magnitudes_are_those_of_the_elder_worlds() -> None:
    assert worlds.ORDINARY[0] == pytest.approx(2.0)
    assert worlds.ORDINARY.shape == ABOVE.shape

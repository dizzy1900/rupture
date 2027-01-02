"""`rupture practice ... --map` — the practice worlds where a model also says where. SYNTHETIC.

The elder command and its worlds stay as they are; this is what ``--map`` adds to it
(``docs/PRACTICE_WORLDS_MAP.md``, ADR-0119, proposed). Nothing here reads a catalogue.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import partial
from typing import Any

import numpy as np

from rupture.commands.practice import _plus_minus, _say, made_from
from rupture.pipelines import practice_map_entrants as own
from rupture.pipelines.practice_map_worlds import (
    MAP_WORLDS,
    PRACTICE,
    SEED,
    SIZES,
    MapCatalogue,
    MapModel,
    draw_map,
    fit_and_score_map,
    map_ceiling,
    map_generator,
    map_limit,
)
from rupture.pipelines.practice_worlds import (
    FloatArray,
    ModelError,
    refused,
    smallest_refused,
)

EXAMPLE_MAP = '''"""A practice model with a map: a smoothed map, and aftershocks in two round clouds. SYNTHETIC use only.

An event is a time, a magnitude and a place. Times are in days from 0, magnitudes start at 2.5, places
are km in a square of 100 by 100, cut into 25 by 25 cells. Now is times[-1].
"""

import numpy as np
from scipy.optimize import minimize

from rupture.pipelines.practice_map_worlds import EDGES, cloud_in_cells, slots_and_cells


def fading(times, magnitudes, edges):
    """Mean of (size of each past event) / (its age + 0.01), in each slot from now: (events, 70)."""
    size = 10.0 ** (0.6 * (magnitudes - 2.5))
    upto = np.log1p((times[-1] - times[:, None] + edges) / 0.01)
    return size[:, None] * np.diff(upto, axis=1) / np.diff(edges)


def parts(x, y):
    """Shares of the 625 cells: an even map, a smoothed map after each event, two clouds an event."""
    wide, near, far = (cloud_in_cells(x, y, km).reshape(len(x), -1) for km in (10.0, 2.0, 8.0))
    wide /= wide.sum(axis=1, keepdims=True)
    smoothed = np.cumsum(wide, axis=0) / np.arange(1, len(x) + 1)[:, None]
    return np.full(625, 1 / 625), smoothed, near, far


class MyModel:
    def fit(self, times, magnitudes, x, y):
        """Called once for each catalogue, with the training events."""
        first = 50  # learn from the events that have this much history
        spent, slot, column, row = slots_and_cells(times, x, y, first)
        cell = 25 * column + row
        even, smoothed, near, far = parts(x, y)
        whole, there = np.ones((len(slot), 70, 4)), np.empty((len(slot), 4))
        for k, i in enumerate(range(first, len(times))):  # what each part gives, for a rate of 1
            fade = fading(times[:i], magnitudes[:i], EDGES)
            there[k, :2] = even[cell[k]], smoothed[i - 1, cell[k]]
            for part, cloud in ((2, near), (3, far)):
                whole[k, :, part] = cloud[:i].sum(axis=1) @ fade
                there[k, part] = cloud[:i, cell[k]] @ fade[:, slot[k]]
        due = np.einsum("ks,ksp->p", spent, whole)

        def loss(p):  # minus the practice score, summed
            return due @ np.exp(p) - np.log(there @ np.exp(p)).sum()

        self.amount = np.exp(minimize(loss, [-3.0, -2.0, -4.0, -4.0]).x)

    def rates(self, times, magnitudes, x, y, edges, lines):
        """Called before each test event, with everything so far. Events a day: (70, 25, 25)."""
        even, smoothed, near, far = parts(x, y)
        a = self.amount
        fade = fading(times, magnitudes, edges)
        answer = a[0] * even + a[1] * smoothed[-1] + fade.T @ (a[2] * near + a[3] * far)
        return answer.reshape(70, 25, 25)
'''  # noqa: E501 - printed for the reader

__all__ = ["BUILT_IN", "EXAMPLE_MAP", "MAP_WORLDS", "MapArena", "MapTable"]

BUILT_IN: dict[str, Callable[[], MapModel]] = {
    "learned": partial(own.MapNetwork, own_map=False), "learned-own-map": own.MapNetwork,
    "etas": own.EtasMap, **own.PLAIN,
}  # fmt: skip


class MapTable:
    """Scores by world, WHEN and WHERE, one row a catalogue, and why a model has none."""

    def __init__(self, names: list[str]) -> None:
        self.scores: dict[str, dict[str, list[FloatArray]]] = {
            n: {k: [] for k in ("model", "best ETAS", "rival", "limit", "ceiling", "etas")}
            for n in names
        }
        self.failed: dict[str, str] = {}

    def add(self, make: Callable[[], MapModel], name: str, made: MapCatalogue) -> None:
        n = made.training
        start = own.fit_etas_map(made.times[:n], made.bins[:n], made.x[:n], made.y[:n])
        row = {
            "etas": own.Fitted(start.found).quick(made),
            "best ETAS": own.best_etas_map(name, n).quick(made, start.found.map.cells()),
            "limit": map_limit(made), "ceiling": map_ceiling(made),
        }  # fmt: skip
        if name in own.RIVAL:
            row["rival"] = own.PLAIN[own.RIVAL[name]]().begin(start).quick(made)
        if name not in self.failed:
            try:
                row["model"] = fit_and_score_map(make, made)
            except ModelError as error:
                here = len(self.scores[name]["etas"]) + 1
                self.failed[name] = f"failed on catalogue {here}: {error}"
        for label, score in row.items():
            self.scores[name][label].append(score.mean(axis=0))

    def show(self) -> dict[str, Any]:
        """Prints the table and returns what it holds."""
        _say("practice score above ETAS with a map fitted to the same events, nats an event;")
        _say("on the right: you less the best ETAS, and how much of it is about WHEN and WHERE")
        heads = ("your model", "best ETAS", "plain rival", "limit")
        last = ("you - best", "of it WHEN", "of it WHERE")
        _say(f"{'world':9} {'catalogues':>10} " + " ".join(f"{h:>13}" for h in heads)
             + "  |" + " ".join(f"{h:>13}" for h in last))  # fmt: skip
        notes, result = [], {}
        for name, held in self.scores.items():
            # A model that failed on any catalogue gets no mean, not even over the others.
            bad = {"model"} if name in self.failed else set()
            score = {k: np.array(v) for k, v in held.items() if v and k not in bad}
            total = {k: v.sum(axis=1) for k, v in score.items()}
            above = {k: total[k] - total["etas"] for k in total if k != "etas"}
            verdict, over_best = self.failed.get(name), None
            if verdict is None:
                over_best = score["model"] - score["best ETAS"]
                over = score["model"] - score["ceiling"]
                each = {"in all": over.sum(axis=1), "in WHEN": over[:, 0], "in WHERE": over[:, 1]}
                leaks = [k for k, v in each.items() if refused(v)]
                if leaks:
                    size = each[leaks[0]].mean()
                    verdict = (f"REFUSED: {size:+.3f} above the best possible {leaks[0]}, "
                               "so it is a leak")  # fmt: skip
                else:
                    least = smallest_refused(each["in all"]) - each["in all"].mean()
                    notes.append(f"{name} {least:.3f}")
            left = [
                "failed" if k in bad
                else _plus_minus(above[k]) if k in above else "-"
                for k in ("model", "best ETAS", "rival", "limit")
            ]  # fmt: skip
            right = ["", "", ""] if over_best is None else [
                _plus_minus(v) for v in (over_best.sum(axis=1), over_best[:, 0], over_best[:, 1])
            ]  # fmt: skip
            _say(f"{name:9} {total['etas'].size:>10} " + " ".join(f"{c:>13}" for c in left)
                 + "  |" + " ".join(f"{c:>13}" for c in right) + f"  {verdict or ''}")  # fmt: skip
            result[name] = {
                "above_fitted_etas": {k: v.tolist() for k, v in above.items()},
                "when_and_where": {k: v.tolist() for k, v in score.items()},
                "verdict": verdict,
            }
        self._explain(notes)
        return result

    def _explain(self, notes: list[str]) -> None:
        _say("best ETAS: the one set of ETAS numbers that does best in that world, with the map "
             "fitted to the same events.")  # fmt: skip
        _say("Only the right-hand side says whether a model found something round ETAS cannot, or "
             "has a better map; only WHERE, whether it is about where.")  # fmt: skip
        rivals = ", ".join(f"{own.RIVAL[n]} in {n}" for n in self.scores if n in own.RIVAL)
        if rivals:
            _say(f"plain rival: fitted ETAS with one thing added, made for that world: {rivals}.")
        _say("limit: the best a model can do that knows the world and sees only the catalogue. "
             "In blurred it is a lower bound.")  # fmt: skip
        if "nothing" in self.scores:
            _say("nothing: round ETAS is the truth here. A gain over the best ETAS is luck, "
                 "a better map or a fault; over fitted ETAS, maybe just a better fit.")  # fmt: skip
        if "blurred" in self.scores:
            _say("blurred: aftershocks are round here. A gain larger than in nothing is about how "
                 "places were recorded, not about the Earth.")  # fmt: skip
        _say("±: one standard error over catalogues. Below about three of them, call it luck.")
        if notes:
            _say("leak check: only a leak worth at least this much in all would have been refused: "
                 + ", ".join(notes))  # fmt: skip


class MapArena:
    """The worlds with a map, and what scores a model there."""

    worlds, sizes, table = tuple(MAP_WORLDS), SIZES, MapTable

    @staticmethod
    def maker(model: str) -> Callable[[], MapModel]:
        return made_from(model, BUILT_IN, EXAMPLE_MAP)

    @staticmethod
    def catalogue(name: str, training: int, index: int, number: int | None) -> MapCatalogue:
        """From the public seeds, or from those of a ``--fresh`` run."""
        rng = map_generator(PRACTICE, name, training, index)
        if number is not None:
            key = [SEED, number, 2**41, list(MAP_WORLDS).index(name), index]
            rng = np.random.default_rng(key)
        return draw_map(rng, name, training)

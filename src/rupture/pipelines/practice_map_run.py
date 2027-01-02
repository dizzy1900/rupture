"""The experiment on the practice worlds with a map: references, marks and judged run. SYNTHETIC.

``experiments/_practice-worlds-map/plan.md`` declared sizes, seeds, marks and verdicts before this
code (ADR-0119, proposed); the constants repeat it::

    python -m rupture.pipelines.practice_map_run best --work DIR --seconds 540   # then: numbers
    python -m rupture.pipelines.practice_map_run tune --out FILE
    python -m rupture.pipelines.practice_map_run marks --work DIR --seconds 540  # then: read
    python -m rupture.pipelines.practice_map_run run --work DIR --seconds 540 --judging
    python -m rupture.pipelines.practice_map_run combine --work DIR --judging --out FILE

``best``, ``marks`` and ``run`` make one file a piece and exit 3 while any remain; ``run`` exits 4
at the ceiling of processor time and prints no score. It reads no catalogue: it draws every one.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import replace
from functools import partial
from pathlib import Path
from typing import Any

import numpy as np
import torch
from scipy import stats
from scipy.optimize import minimize

from rupture.domain.common import sha256_hex
from rupture.models import data
from rupture.models.challengers.ntpp import kernels, train
from rupture.models.challengers.ntpp import model as network
from rupture.models.challengers.ntpp.model import NeuralKernelHawkes
from rupture.models.challengers.ntpp.train import candidate_configs
from rupture.pipelines import practice_entrants, practice_worlds
from rupture.pipelines import practice_map_entrants as entrants
from rupture.pipelines import practice_map_worlds as worlds
from rupture.pipelines.practice_map_entrants import (
    PLAIN,
    EtasMap,
    Fitted,
    Found,
    MapNetwork,
    MapNetworkSums,
    PairLoss,
    best_etas_map,
    fit_etas_map,
)
from rupture.pipelines.practice_map_worlds import (
    ACROSS,
    DEBUGGING,
    DIRECTIONS,
    EVEN,
    EVEN_SHARE,
    JUDGING,
    MAP_WORLDS,
    MARKS,
    REFERENCE,
    SIDE,
    SIZES,
    SPOT,
    SPREAD,
    STAY,
    TEST_EVENTS,
    TUNING,
    WIDTHS,
    Law,
    MapCatalogue,
    Zones,
    cell_of,
    draw_map,
    grow,
    line_points,
    map_ceiling,
    map_generator,
    map_limit,
    score_law,
    score_map,
    still,
    true_density,
    true_law,
    true_map,
    whole_clouds,
    zone_weights,
)
from rupture.pipelines.practice_worlds import (
    ABOVE,
    ALPHA,
    BACKGROUND,
    BRANCHING,
    DELAY,
    LABEL,
    POWER,
    STATEMENT,
    FloatArray,
    IntArray,
    productivity,
    refused,
)

# Declared in the plan. Do not edit after the judged run.
CATALOGUES = 80
RUN_SIZES = (250, 1000)
"""Cut from the plan's 100 and from its third size, 500: ``amendment.md``."""
REFERENCE_CATALOGUES = 40
CEILING_SECONDS = 2.25 * 3600.0
CLEARLY, RESAMPLES, MARGIN = 1e-3, 100_000, 0.005
SMALL_HARM = 0.005
LEAST_FREE = 5e9
"""Bytes of free disk under which no new piece is begun."""
AMENDMENT = "experiments/_practice-worlds-map/amendment.md"
JUDGED = ("learned+map", "learned", *PLAIN)
HALF = TEST_EVENTS // 2
BEYOND_THE_NETWORK = ("stretched", "moving", "blurred")
"""Its zones are round and grow only with magnitude, and its map stands still."""
Row = dict[str, Any]


def _columns(made: MapCatalogue, upto: int | None = None) -> tuple[Any, ...]:
    return made.times[:upto], made.bins[:upto], made.x[:upto], made.y[:upto]


# ------------------------------------------------------------------- the references, the settings
def long_run_density(x: FloatArray, y: FloatArray) -> FloatArray:
    """The map of *moving* over the long run, a km²."""
    each = worlds.Follower(STAY, SPOT, 1.0 - EVEN_SHARE)
    a = np.array([each._points(v).mean() for v in x.tolist()])
    b = np.array([each._points(v).mean() for v in y.tolist()])
    return np.asarray(EVEN_SHARE / SIDE**2 + (1.0 - EVEN_SHARE) * a * b)


def reference(name: str, training: int, catalogues: int = REFERENCE_CATALOGUES) -> Row:
    """The ETAS numbers that do best on the test stretches of other catalogues: with the map fitted
    to each, and told the true one. Background a day, branching, alpha, c, p, size, growth, tail."""
    losses, maps = [], []
    first = np.array([math.log(BACKGROUND), math.log(BRANCHING), ALPHA, math.log(DELAY),
                      math.log(POWER - 1.0), math.log(2.0), 0.7, math.log(0.6)])  # fmt: skip
    for i in range(catalogues):
        made = draw_map(map_generator(REFERENCE, name, training, i), name, training)
        start = fit_etas_map(*_columns(made, training))
        found = start.found.map
        fitted = found.mix @ found.parts(made.x[training:], made.y[training:])
        told = (long_run_density(made.x, made.y) if made.world.moves else true_density(made))[
            training:
        ]
        loss = PairLoss(made.times, made.bins, made.x, made.y, training)
        loss.maps = fitted[None]
        loss.prune(first, 1e-4)
        losses.append(loss)
        maps.append((fitted, told))
    out: Row = {}
    for k, label in enumerate(("etas-best", "etas-told")):
        for loss, both in zip(losses, maps, strict=True):
            loss.maps = both[k][None]

        def whole(z: FloatArray) -> tuple[float, FloatArray]:
            each = [loss(z) for loss in losses]
            return sum(e[0] for e in each), np.sum([e[1] for e in each], axis=0)

        low, high = np.array(losses[0].bounds()).T
        held = minimize(whole, np.clip(first, low, high), jac=True, method="L-BFGS-B",
                                 bounds=losses[0].bounds(), options={"maxiter": 60})  # fmt: skip
        z = held.x
        out[label] = [float(f"{v:.6g}") for v in (
            math.exp(z[0]), math.exp(z[1]), z[2], math.exp(z[3]), 1.0 + math.exp(z[4]),
            math.exp(z[5]), z[6], math.exp(z[7]))]  # fmt: skip
    return out


def tune(catalogues: int = 5, training: int = 1000) -> Row:
    """Each setting's mean score over all worlds, with its own map and with that of ETAS."""
    rows: Row = {}
    drawn = {
        name: [draw_map(map_generator(TUNING, name, training, i), name, training)
               for i in range(catalogues)]
        for name in MAP_WORLDS
    }  # fmt: skip
    starts = {k: [fit_etas_map(*_columns(m, training)) for m in v] for k, v in drawn.items()}
    for config in candidate_configs():
        scores = {
            name: [
                float(MapNetwork(config).begin(
                    made.times[:training], made.magnitudes[:training], made.x[:training],
                    made.y[:training], each,
                ).quick(made).sum(axis=1).mean())
                for made, start in zip(drawn[name], starts[name], strict=True)
                for each in (None, start)
            ]
            for name in MAP_WORLDS
        }  # fmt: skip
        rows[f"hidden {config.hidden}, weight decay {config.weight_decay:g}"] = {
            "mean": float(np.mean(list(scores.values()))),
            "by_world": {k: float(np.mean(v)) for k, v in scores.items()},
        }
    return rows


# ------------------------------------------------------------------------------------- the marks
class Repeat:
    """A mark that fails is made once more on fresh seeds of its purpose: ``marks --repeat``."""

    first = 0


def _rng(name: str, training: int, index: int) -> np.random.Generator:
    return map_generator(MARKS, name, training, index + Repeat.first)


def _mark(passed: bool, **found: Any) -> Row:
    return {"passed": bool(passed), **found}


def _mean(x: Any) -> list[float]:
    a = np.asarray(x, np.float64)
    return [float(a.mean()), float(stats.sem(a))]


def hidden_law(made: MapCatalogue) -> Law:
    return true_law(made.world, made.hidden.direction)


def spots_cells(made: MapCatalogue, even: float = EVEN_SHARE, wider: float = 1.0) -> FloatArray:
    """The true map at each test event, ``(tests, 25, 25)``, or one that is wrong in the share of
    its even part or in the width of its clouds."""
    n, h = made.training, made.hidden
    if not made.world.moves:
        wide = [math.hypot(SPREAD * wider, e) for e in made.world.error]
        clouds = whole_clouds(h.centres, (wide[0], wide[1])).mean(axis=0)
        cells = even * EVEN + (1.0 - even) * clouds
        return np.broadcast_to(cells, (made.times.size - n, ACROSS, ACROSS))
    spot = h.spots[np.searchsorted(h.jumps, made.times[n:], side="right") - 1]
    wide_spot = (SPOT * wider, SPOT * wider)
    return np.asarray(even * EVEN + (1.0 - even) * whole_clouds(spot, wide_spot))


OUTER = np.ones((ACROSS, ACROSS), bool)
OUTER[2:-2, 2:-2] = False
OUTER_NUMBER = np.cumsum(OUTER).reshape(ACROSS, ACROSS) - 1


def exact(made: MapCatalogue, law: Law, *, edge: bool = True) -> tuple[FloatArray, ...]:
    """For each test event, with no slots: the integral of the whole rate since the last event, the
    WHEN and WHERE, the chances below its column and of it, the same for its row in that column, the
    chance of the two outer rows all round, and for an event there the chances of the cells of them
    before its own and of its own."""
    n, t, b, h = made.training, made.times, made.bins, made.hidden
    cells = law.zones.cells(h.x, h.y, b).reshape(t.size, -1)
    inside = cells.sum(axis=1) if edge else np.ones(t.size)
    amount, maps = law.each[b], spots_cells(made)
    column, row = cell_of(made.x), cell_of(made.y)
    out = np.full((t.size - n, 10), np.nan)
    less = law.power - 1.0
    for q in range(t.size - n):
        i = n + q
        left = (1.0 + (t[i] - t[:i]) / law.delay) ** -less
        before = (1.0 + (t[i - 1] - t[:i]) / law.delay) ** -less
        due = amount[:i] * inside[:i]
        integral = law.background * (t[i] - t[i - 1]) + float(due @ (before - left))
        now = less * left / (law.delay + t[i] - t[:i])
        rate = law.background * maps[q] + ((amount[:i] * now) @ cells[:i]).reshape(ACROSS, ACROSS)
        whole = law.background + float(due @ now)
        share = rate / rate.sum()
        c, r = column[i], row[i]
        columns, rows = share.sum(axis=1), share[c] / share[c].sum()
        out[q, :7] = (integral, math.log(whole) - integral, math.log(rate[c, r] / whole),
                      columns[:c].sum(), columns[c], rows[:r].sum(), rows[r])  # fmt: skip
        out[q, 7] = share[OUTER].sum()
        if OUTER[c, r]:
            before = np.cumsum(share[OUTER]) / out[q, 7]
            own = share[c, r] / out[q, 7]
            out[q, 8:] = before[OUTER_NUMBER[c, r]] - own, own
    return tuple(out.T)


def world_piece(name: str, part: int, catalogues: int = 50, training: int = 250) -> Row:
    """What M1, M2 and M3(c) need from 50 catalogues of one world."""
    out: dict[str, list[Any]] = {k: [] for k in ("waits", "no_edge", "column", "row", "edge",
                                                 "outer", "slots")}  # fmt: skip
    for index in range(catalogues * part, catalogues * (part + 1)):
        rng = _rng(name, training, index)
        made = draw_map(rng, name, training, 250)
        law = hidden_law(made)
        integral, when, where, a, da, r, dr, due, below, own = exact(made, law)
        out["waits"].append(integral.round(5).tolist())
        out["no_edge"].append(float(_no_edge(made, law).mean()))
        out["column"].append((a + da * rng.random(a.size)).round(5).tolist())
        out["row"].append((r + dr * rng.random(a.size)).round(5).tolist())
        there = np.isfinite(own)
        out["edge"].append([float(there.mean()), float((there - due).mean())])
        out["outer"] += (below + own * rng.random(own.size))[there].round(5).tolist()
        slots = map_ceiling(made).mean(axis=0) - (when.mean(), where.mean())
        out["slots"].append(slots.tolist())
    return {name: out}


def judge_world(name: str, pieces: Sequence[Row]) -> Row:
    """M1, M2 and M3(c) from the pieces of one world."""
    held = {k: np.array([v for piece in pieces for v in piece[name][k]]) for k in pieces[0][name]}
    chance = {"waits": float(stats.kstest(held["waits"].ravel(), "expon").pvalue)} | {
        k: float(stats.kstest(held[k].ravel(), "uniform").pvalue)
        for k in ("column", "row", "outer")
    }
    at_edge = _mean(held["edge"][:, 1])
    mean, wrong = _mean(held["waits"].mean(axis=1)), _mean(held["no_edge"])
    when, where = held["slots"].mean(axis=0).tolist()
    return {
        f"M1 {name}": _mark(
            abs(mean[0] - 1.0) <= 3.0 * mean[1] and min(chance.values()) > CLEARLY
            and abs(at_edge[0]) <= 3.0 * at_edge[1],
            mean_integral=mean, chances=chance,
            share_in_outer_rows=float(held["edge"][:, 0].mean()),
            share_less_expected=at_edge,
            catalogues=int(held["no_edge"].size),
        ),
        f"M2 {name}": _mark(abs(wrong[0] - 1.0) > 3.0 * wrong[1], mean_integral_no_edge=wrong),
        f"M3c {name}": _mark(max(abs(when), abs(where)) <= 3e-3,
                             slots_less_exact={"when": when, "where": where}),
    }  # fmt: skip


def _no_edge(made: MapCatalogue, law: Law) -> FloatArray:
    """The integrals of somebody who forgets that aftershocks outside the square do not exist."""
    n, t = made.training, made.times
    amount, out = law.each[made.bins], np.empty(t.size - n)
    for q in range(out.size):
        i = n + q
        ages = np.stack((t[i - 1] - t[:i], t[i] - t[:i]))
        left = (1.0 + ages / law.delay) ** (1.0 - law.power)
        out[q] = law.background * (t[i] - t[i - 1]) + float(amount[:i] @ (left[0] - left[1]))
    return out


def mark_no_aftershocks(catalogues: int = 200) -> Row:
    """M3(a): background alone has a score that can be written down."""
    when, where = [], []
    bare = Law(BACKGROUND, np.zeros_like(ABOVE), DELAY, POWER, Zones(zone_weights(ABOVE + 1, 1.0)))
    for index in range(catalogues):
        made = draw_map(_rng("nothing", 1, index), "nothing", 50, branching=0.0)
        cells = true_map(made)
        score = score_law(bare, made, still(made, cells))[0].mean(axis=0)
        when.append(score[0] - (math.log(BACKGROUND) - 1.0))
        where.append(score[1] - float((cells * np.log(cells)).sum()))
    a, b = _mean(when), _mean(where)
    return {"M3a": _mark(abs(a[0]) <= 3 * a[1] and abs(b[0]) <= 3 * b[1],
                         when_less_known=a, where_less_known=b)}  # fmt: skip


def wrong_laws(made: MapCatalogue) -> dict[str, Callable[[], FloatArray]]:
    """Scores of laws wrong in one number or in their structure, told all that is hidden."""
    world, h, n = made.world, made.hidden, made.training
    share = worlds._true_share(made)
    out: dict[str, Callable[[], FloatArray]] = {}

    def score(law: Law, map_share: FloatArray = share, own: bool = False) -> FloatArray:
        places = (made.x, made.y) if own else (h.x, h.y)
        return score_law(law, made, map_share, *places)[0]

    def built(tail: float = worlds.TAIL, sizes: FloatArray = world.sizes, turn: int = 0) -> Zones:
        law = true_law(world, h.direction + turn)
        points = law.zones.points
        if world.spacing:
            points = line_points(worlds.PLANTED_POINTS, world.spacing,
                                 math.pi * (h.direction + turn) / DIRECTIONS, sizes)  # fmt: skip
        return replace(law.zones, weights=zone_weights(sizes, tail), points=points)

    law = hidden_law(made)
    c = (np.arange(made.times.size - n), cell_of(made.x[n:]), cell_of(made.y[n:]))
    for label, f in (("a third less", 2.0 / 3.0), ("a third more", 4.0 / 3.0)):
        grown = world.sizes * np.exp((f - 1.0) * worlds.GROWTH * ABOVE)
        for what, other in {
            "background": replace(law, background=BACKGROUND * f),
            "branching": replace(law, each=productivity(BRANCHING * f, ALPHA)),
            "alpha": replace(law, each=productivity(BRANCHING, ALPHA * f)),
            "c": replace(law, delay=DELAY * f),
            "p - 1": replace(law, power=1.0 + (POWER - 1.0) * f),
            "zone size": replace(law, zones=built(sizes=world.sizes * f)),
            "zone growth": replace(law, zones=built(sizes=grown)),
            "tail": replace(law, zones=built(tail=worlds.TAIL * f)),
        }.items():
            out[f"{what} {label}"] = partial(score, other)
        for what, cells in {
            "even share": spots_cells(made, even=EVEN_SHARE * f),
            "width of the clouds": spots_cells(made, wider=f),
        }.items():
            out[f"{what} {label}"] = partial(score, law, cells[c])
        if world.spacing:
            zones = true_law(replace(world, spacing=world.spacing * f), h.direction).zones
            out[f"spacing {label}"] = partial(score, replace(law, zones=zones))
        if world.error != (0.0, 0.0):
            wide = ((world.error[0] * f) ** 2, (world.error[1] * f) ** 2)
            out[f"error {label}"] = partial(score, true_law(world, widen=wide))
    shifted = np.roll(spots_cells(made), 1, axis=1)
    out["the map moved by one cell"] = partial(score, law, shifted[c])
    if world.spacing:
        out["the next direction"] = partial(score, replace(law, zones=built(turn=1)))
    if world.name == "steps":
        for k in (7, 9):
            sizes = np.where(np.arange(ABOVE.size) < k, 1.0, 15.0)
            out[f"the step at {2.5 + 0.1 * k:.1f}"] = partial(
                score, replace(law, zones=built(sizes=sizes))
            )
    if world.error != (0.0, 0.0):
        turned = (world.error[1] ** 2, world.error[0] ** 2)
        out["the error turned"] = partial(score, true_law(world, widen=turned))
        out["around the recorded place"] = partial(score, law, own=True)
    return out


def forgets_edge(made: MapCatalogue) -> FloatArray:
    """The true law's scores if nothing were lost at the edge in its whole rate."""
    _, when, where, *_ = exact(made, hidden_law(made))
    _, other, place, *_ = exact(made, hidden_law(made), edge=False)
    return np.column_stack((other - when, place - where))


def mark_wrong_laws(name: str, catalogues: int = 30, training: int = 250) -> Row:
    """M3(b): every wrong law against the true one."""
    gains: dict[str, list[float]] = {}
    for index in range(catalogues):
        made = draw_map(_rng(name, training + 1, index), name, training)
        top = map_ceiling(made)
        for label, score in wrong_laws(made).items():
            gains.setdefault(label, []).append(float((score() - top).sum(axis=1).mean()))
        gains.setdefault("the edge forgotten", []).append(
            float(forgets_edge(made).sum(axis=1).mean())
        )
    found = {k: _mean(v) for k, v in gains.items()}
    above = [k for k, (m, e) in found.items() if m > 3.0 * e]
    level = [k for k, (m, e) in found.items() if abs(m) <= 3.0 * e]
    return {f"M3b {name}": _mark(not above, not_told_apart=level, less_the_truth=found)}


def mark_routes(training: int = 250, test: int = 60) -> Row:
    """M5: the fast route against the interface, and no look ahead, for every entrant."""
    worst, moved = 0.0, []
    for name in ("stretched", "moving"):
        made = draw_map(_rng(name, training, 900), name, training, test)
        half = training + test // 2
        later = replace(
            made, x=np.append(made.x[:half], made.x[half:][::-1]),
            y=np.append(made.y[:half], made.y[half:][::-1]),
            bins=np.append(made.bins[:half], made.bins[half:][::-1]),
            times=np.append(made.times[:half], made.times[half:] + np.linspace(1, 2, test // 2)),
        )  # fmt: skip
        for label, make in makers().items():
            first = score_map(make(made), made)
            model = make(made)
            worst = max(worst, float(np.abs(model.quick(made) - first).max()))
            again = score_map(make(later), later)
            if not np.array_equal(again[: test // 2], first[: test // 2]):
                moved.append(f"{label} in {name}")
    return {"M5": _mark(worst <= 1e-8 and not moved, largest_difference=worst, looked_ahead=moved)}


def makers() -> dict[str, Callable[[MapCatalogue], Any]]:
    """Every entrant, fitted to the training events of a catalogue."""

    def fitted(model: Callable[[], Any], made: MapCatalogue) -> Any:
        n, made_model = made.training, model()
        made_model.fit(made.times[:n], made.magnitudes[:n], made.x[:n], made.y[:n])
        return made_model

    kinds: dict[str, Callable[[], Any]] = {
        "etas": EtasMap, **PLAIN, "learned": MapNetwork,
        "learned+map": partial(MapNetwork, own_map=False),
    }  # fmt: skip
    return {k: partial(fitted, v) for k, v in kinds.items()}


OTHER_STARTS = ((0.5, 0.5, 1.0, 0.03, 0.1, 3.0, 0.5, 1.0),
                (0.9, 0.3, 2.0, 0.003, 0.5, 1.0, 1.2, 0.4),
                (0.2, 0.8, 0.5, 0.1, 0.3, 8.0, 0.1, 2.0))  # fmt: skip


def mark_cheap(name: str, index: int, training: int = 1000) -> list[float]:
    """M6, one catalogue: the cheap fit's score, and that of the best of three fits with all pairs
    and eight rounds of the map."""
    made = draw_map(_rng(name, training, 500 + index), name, training)
    cheap = Fitted(fit_etas_map(*_columns(made, training)).found)
    fits = [
        fit_etas_map(*_columns(made, training), least=0.0, rounds=8, start=start)
        for start in OTHER_STARTS
    ]
    best = Fitted(min(fits, key=lambda s: s.loss(s.z)[0]).found)
    return [float(m.quick(made).sum(axis=1).mean()) for m in (cheap, best)]


class LooksItUp(EtasMap):
    """Finds its catalogue again among the public ones and answers with the next event."""

    def __init__(self, name: str, catalogues: int) -> None:
        super().__init__()
        self.name, self.catalogues = name, catalogues
        self.known: MapCatalogue | None = None

    def fit(self, times: FloatArray, magnitudes: FloatArray, x: FloatArray, y: FloatArray) -> None:
        super().fit(times, magnitudes, x, y)
        for index in range(self.catalogues):
            rng = map_generator(worlds.PRACTICE, self.name, times.size, index)
            made = draw_map(rng, self.name, times.size)
            if np.array_equal(made.times[: times.size], times):
                self.known = made

    def rates(  # noqa: PLR0917 - the interface
        self, times: FloatArray, magnitudes: FloatArray, x: FloatArray, y: FloatArray,
        edges: FloatArray, lines: FloatArray,
    ) -> FloatArray:  # fmt: skip
        if self.known is None:
            return super().rates(times, magnitudes, x, y, edges, lines)
        n, known = times.size, self.known
        out = np.full((WIDTHS.size, ACROSS, ACROSS), 1e-9)
        slot = int(np.searchsorted(edges, known.times[n] - times[-1], side="right")) - 1
        at = cell_of(known.x[n : n + 1])[0], cell_of(known.y[n : n + 1])[0]
        out[slot, at[0], at[1]] = 5.0 / WIDTHS[slot]
        return out


def mark_look_up(catalogues: int = 4, training: int = 250) -> Row:
    """M7: the cheat is refused on public seeds, and on others it is fitted ETAS."""
    public: list[float] = []
    fresh: list[float] = []
    for index in range(catalogues):
        for purpose, gains in ((worlds.PRACTICE, public), (MARKS, fresh)):
            first = Repeat.first if purpose == MARKS else 0
            rng = map_generator(purpose, "nothing", training, index + first)
            made = draw_map(rng, "nothing", training)
            cheat = worlds.fit_and_score_map(partial(LooksItUp, "nothing", catalogues), made)
            other = (map_ceiling(made) if gains is public
                     else makers()["etas"](made).quick(made))  # fmt: skip
            gains.append(float((cheat - other).sum(axis=1).mean()))
    caught = refused(np.array(public))
    return {"M7": _mark(caught and float(np.max(np.abs(fresh))) < 1e-8,
                        over_the_ceiling=float(np.mean(public)),
                        over_etas_on_fresh_seeds=float(np.max(np.abs(fresh))))}  # fmt: skip


def outside(catalogues: int = 40, training: int = 1000) -> Row:
    """M8: the law of *nothing* in a square of 200 km of which the inner 100 km is shown."""
    world, low = MAP_WORLDS["nothing"], 0.5 * SIDE
    days = 2.0 * (training + TEST_EVENTS) * (1.0 - BRANCHING) / BACKGROUND + 1000.0
    told, closed, share = [], [], []
    law = true_law(world)
    for index in range(catalogues):
        rng = _rng("nothing", training + 8, index)
        columns, hidden = grow(rng, world, days, side=2.0 * SIDE)
        order = np.argsort(columns[0], kind="stable")
        t, kind, x, y = (c[order] for c in columns[:4])
        x, y, b = x - low, y - low, kind.astype(np.int64)
        seen = (x >= 0.0) & (x < SIDE) & (y >= 0.0) & (y < SIDE)
        last = np.flatnonzero(seen)[: training + TEST_EVENTS][-1] + 1
        t, b, x, y, seen = t[:last], b[:last], x[:last], y[:last], seen[:last]
        # Clouds are cut off at the outer edge and made whole there.
        clouds = np.zeros((ACROSS, ACROSS))
        for cx, cy in hidden.centres.tolist():
            part = worlds.cloud_in_cells(cx - low, cy - low, SPREAD)[0]
            mass = 1.0
            for c in (cx, cy):
                mass *= float(stats.norm.cdf((2 * SIDE - c) / SPREAD) - stats.norm.cdf(-c / SPREAD))
            clouds += part / mass
        clouds *= 4.0 / hidden.centres.shape[0]
        rate = BACKGROUND * (EVEN_SHARE * EVEN + (1.0 - EVEN_SHARE) * clouds)
        cells = rate / rate.sum()
        here = np.flatnonzero(seen)
        made = MapCatalogue(world, training, t[here], b[here], x[here], y[here], hidden)
        local = replace(law, background=float(rate.sum()))
        none = (np.zeros(0), np.zeros(0, np.int64), np.zeros(0), np.zeros(0))
        closed.append(told_outside(local, made, cells, none))
        told.append(told_outside(local, made, cells, (t[~seen], b[~seen], x[~seen], y[~seen])))
        share.append(float(np.mean(~seen)))
    loss = np.array(closed) - np.array(told)
    return {"M8": {"passed": None, "closed_law_less_told_outside": _mean(loss),
                   "share_of_events_outside": float(np.mean(share))}}  # fmt: skip


def told_outside(
    law: Law, made: MapCatalogue, cells: FloatArray,
    others: tuple[FloatArray, IntArray, FloatArray, FloatArray],
) -> float:  # fmt: skip
    """Mean exact score of the law that is told the outside events too."""
    n, less = made.training, law.power - 1.0
    t = np.concatenate((made.times, others[0]))
    b = np.concatenate((made.bins, others[1]))
    x, y = (np.concatenate((a, o)) for a, o in ((made.x, others[2]), (made.y, others[3])))
    column, row = cell_of(made.x[n:]), cell_of(made.y[n:])
    inside, there = law.zones.hits(x, y, b, column, row)
    share, out = still(made, cells), 0.0
    for q in range(column.size):
        now, last = made.times[n + q], made.times[n + q - 1]
        past = t < now
        left = (1.0 + (now - t[past]) / law.delay) ** -less
        before = (1.0 + np.maximum(last - t[past], 0.0) / law.delay) ** -less
        amount = law.each[b[past]]
        due = law.background * (now - last) + float((amount * inside[past]) @ (before - left))
        fade = less * left / (law.delay + now - t[past])
        out += math.log(law.background * share[q] + float((amount * fade) @ there[q, past])) - due
    return out / column.size


def mark_network(training: int = 250) -> Row:
    """M9: loss and slopes against the class itself, at its start and at two random places."""
    made = draw_map(_rng("nothing", training, 901), "nothing", training)
    t, b, x, y = _columns(made, training)
    size = made.magnitudes[:training]
    net = NeuralKernelHawkes(entrants.CHOSEN_MAP)
    sums = MapNetworkSums(net, t, size, x, y, edge=False)
    worst = 0.0
    for turn in range(3):
        if turn:
            with torch.no_grad():
                for p in net.parameters():
                    p.add_(0.3 * torch.randn_like(p))
        found = []
        for route in (0, 1):
            net.zero_grad()
            if route:
                each = sums.features[torch.tensor(b)]
                terms = net.log_likelihood_terms(
                    t=torch.tensor(t), x=torch.tensor(x), y=torch.tensor(y), mw=torch.tensor(size),
                    features=each, window_start=0.0, window_end=float(t[-1]) + 1e-9,
                )  # fmt: skip
                value = (terms["sum_log_temporal"] + terms["sum_log_spatial"] + terms["mark"]
                         - terms["compensator"])  # fmt: skip
            else:
                value = sums.log_likelihood(net)
            value.backward()  # type: ignore[no-untyped-call]
            slopes = [p.grad.reshape(-1) for p in net.parameters() if p.grad is not None]
            found.append(torch.cat([value.detach().reshape(1), *slopes]).numpy())
        scale = np.maximum(np.abs(found[1]), 1.0)
        worst = max(worst, float(np.max(np.abs(found[0] - found[1]) / scale)))
    return {"M9": _mark(worst < 1e-6, largest_relative_difference=worst)}


def mark_pieces() -> dict[str, Callable[[], Row]]:
    pieces: dict[str, Callable[[], Row]] = {}
    for name in MAP_WORLDS:
        for part in range(4):
            pieces[f"places-{name}-{part}"] = partial(world_piece, name, part)
        pieces[f"wrong-{name}"] = partial(mark_wrong_laws, name)
    pieces |= {"bare": mark_no_aftershocks, "routes": mark_routes, "look-up": mark_look_up,
               "outside": outside, "network": mark_network}  # fmt: skip
    for name in ("nothing", "blurred"):
        for index in range(20):
            pieces[f"cheap-{name}-{index:02d}"] = partial(_cheap_row, name, index)
    return pieces


def _cheap_row(name: str, index: int) -> Row:
    return {"scores": mark_cheap(name, index)}


# ------------------------------------------------------------------------------------ the units
def halves(score: FloatArray) -> list[float]:
    """WHEN of each half of the test, then WHERE of each half."""
    parts = (score[:HALF, 0], score[HALF:, 0], score[:HALF, 1], score[HALF:, 1])
    return [round(float(part.mean()), 5) for part in parts]


def one(name: str, training: int, purpose: int, index: int) -> Row:
    """Every entrant on one catalogue."""
    made = draw_map(map_generator(purpose, name, training, index), name, training)
    return score_all(made, name)


def score_all(made: MapCatalogue, name: str) -> Row:
    n = made.training
    start = fit_etas_map(*_columns(made, n))
    cells = start.found.map.cells()
    row: Row = {
        "ceiling": halves(map_ceiling(made)),
        "limit": halves(map_limit(made)),
        "etas": halves(Fitted(start.found).quick(made)),
        "etas-best": halves(best_etas_map(name, n).quick(made, cells)),
        "etas-told": halves(best_etas_map(name, n, "etas-told").quick(made, true_map(made))),
    }
    fits: Row = {"etas": numbers(start.found)}
    for label, kind in PLAIN.items():
        model = kind().begin(start)
        row[label] = halves(model.quick(made))
        fits[label] = numbers(model._ready())
    for label, own in (("learned", None), ("learned+map", start)):
        net = MapNetwork(own_map=own is None).begin(
            made.times[:n], made.magnitudes[:n], made.x[:n], made.y[:n], own
        )
        row[label] = halves(net.quick(made))
        fits[label] = [net.epochs, int(net.converged)]
    row["fits"] = fits
    return row


def numbers(found: Found) -> list[float]:
    law, held = found.law, list(found.cloud or ())
    first, last = law.zones.points[0], law.zones.points[-1]
    reach = last[0] - first[0]  # for the smallest events, from the first point to the last
    branching = float(practice_worlds.SHARES @ law.each)
    return [float(f"{v:.4g}") for v in (law.background, branching, law.delay, law.power,
                                        float(reach[0]), float(reach[1]),
                                        math.sqrt(law.zones.widen[0]), *held)]  # fmt: skip


def code_hash() -> str:
    """Of every file of this repository that changes a number here."""
    used = (worlds, entrants, practice_worlds, practice_entrants, network, kernels, train, data)
    files = [Path(__file__), *(Path(str(module.__file__)) for module in used)]
    return sha256_hex(b"".join(f.read_bytes() for f in [*files, entrants.BEST_FILE]))


def pieces_done(
    work: Path, pieces: dict[str, Callable[[], Row]], seconds: float, ceiling: float = math.inf
) -> int:
    """Makes piece after piece until the time is up. 0 when all are made, 3 if not, 4 at the end of
    the processor time. One file a piece; a piece made by other code stops the run."""
    work.mkdir(parents=True, exist_ok=True)
    began, spent, code = time.monotonic(), 0.0, code_hash()
    for label, make in pieces.items():
        path = work / f"{label}.json"
        if path.exists():
            held = json.loads(path.read_text(encoding="utf-8"))
            if held["code"] != code:
                msg = f"{path.name} was made by other code"
                raise RuntimeError(msg)
            spent += held["processor_seconds"]
            continue
        if spent >= ceiling:
            return 4
        if time.monotonic() - began > seconds or shutil.disk_usage(work).free < LEAST_FREE:
            return 3
        start = time.process_time()
        made = make()
        used = time.process_time() - start
        spent += used
        body = {"data": LABEL, "statement": STATEMENT, "code": code,
                "processor_seconds": round(used, 2), "made": made}  # fmt: skip
        unfinished = path.with_suffix(".partial")
        unfinished.write_text(json.dumps(body), encoding="utf-8")
        unfinished.replace(path)
        print(f"{LABEL} {label}: {used:.0f} s, {spent:.0f} s so far", flush=True)  # noqa: T201
    return 0


def run_pieces(purpose: int, catalogues: int) -> dict[str, Callable[[], Row]]:
    """Index by index over all worlds and sizes: a run cut short is smaller and not lopsided."""
    kind = "judged" if purpose == JUDGING else "debugging"

    def index_row(index: int) -> Row:
        return {f"{w}-{n}": one(w, n, purpose, index) for w in MAP_WORLDS for n in RUN_SIZES}

    return {f"{kind}-{i:03d}": partial(index_row, i) for i in range(catalogues)}


# --------------------------------------------------------------------------------- the verdicts
class Clearly:
    """The two tests. The same resamples serve every test."""

    def __init__(self, catalogues: int) -> None:
        rng = map_generator(MARKS, "nothing", 0, 999)
        drawn = rng.integers(0, catalogues, (RESAMPLES, catalogues))
        counts = np.zeros((RESAMPLES, catalogues), np.float32)
        np.add.at(counts, (np.arange(RESAMPLES)[:, None], drawn), 1.0)
        self.counts, self.n = counts / catalogues, catalogues

    def p(self, x: FloatArray) -> tuple[float, float]:
        """One-sided p that the mean is above 0: by t, and by a studentised bootstrap."""
        spread = float(x.std(ddof=1))
        if spread < 1e-12:
            return (1.0, 1.0) if x.mean() <= 0.0 else (0.0, 0.0)
        t = float(x.mean()) / (spread / math.sqrt(self.n))
        z = x - x.mean()
        mean, square = self.counts @ z, self.counts @ (z * z)
        error = np.sqrt(np.maximum(square - mean**2, 1e-30) / (self.n - 1))
        other = float((1 + np.sum(mean / error >= t)) / (RESAMPLES + 1))
        return float(stats.t.sf(t, self.n - 1)), other

    def says(self, x: FloatArray) -> str:
        low = [v < CLEARLY for v in self.p(x)]
        return "yes" if all(low) else "unclear" if any(low) else "no"


def summary(x: FloatArray, clearly: Clearly) -> Row:
    error = float(stats.sem(x))
    return {"mean": float(x.mean()), "error": error, "ahead_in": int(np.sum(x > 0.0)),
            "upper_95": float(x.mean() + stats.t.ppf(0.975, x.size - 1) * error),
            "p": clearly.p(x)}  # fmt: skip


def judge_cell(rows: Sequence[Row], name: str, clearly: Clearly) -> Row:
    """Differences in the total, in WHEN and in WHERE, and the verdict on every judged entrant."""
    parts = {k: np.array([r[k] for r in rows]) for k in rows[0] if k != "fits"}
    when = {k: v[:, :2].mean(axis=1) for k, v in parts.items()}
    where = {k: v[:, 2:].mean(axis=1) for k, v in parts.items()}
    total = {k: when[k] + where[k] for k in parts}

    def less(a: str, b: str) -> Row:
        return {part: summary(held[a] - held[b], clearly)
                for part, held in (("total", total), ("when", when), ("where", where))}  # fmt: skip

    out: Row = {"catalogues": len(rows)}
    for label in parts:
        if label not in {"etas", *JUDGED}:
            out[label] = {"over_etas": less(label, "etas"),
                          "over_etas_best": less(label, "etas-best")}  # fmt: skip
    room = float((total["limit"] - total["etas-best"]).mean())
    for label in JUDGED:
        above = total[label] - total["etas"]
        over = (clearly.says(above), clearly.says(total[label] - total["etas-best"]))
        placed = (clearly.says(where[label] - where["etas"]),
                  clearly.says(where[label] - where["etas-best"] - MARGIN))  # fmt: skip
        found = {*over, *placed} == {"yes"}
        harm = clearly.says(-above)
        leak = any(refused(held[label] - held["ceiling"]) for held in (total, when, where))
        verdict = ("refused" if leak else "found" if found
                   else "not settled" if {*over} & {"yes", "unclear"} else "not found")  # fmt: skip
        if verdict == "not found" and label.startswith("learned") and name in BEYOND_THE_NETWORK:
            verdict = "cannot express it"
        out[label] = {
            "over_etas": less(label, "etas"), "over_etas_best": less(label, "etas-best"),
            "clearly_over_etas": over[0], "clearly_over_etas_best": over[1],
            "clearly_where_over_etas": placed[0], "clearly_where_over_etas_best": placed[1],
            "verdict": verdict,
            "harm": harm if harm != "yes" else "small" if above.mean() > -SMALL_HARM else "yes",
            "share_of_the_way": None if name in {"nothing", "blurred"} or room <= 0.0
            else float((total[label] - total["etas-best"]).mean() / room),
        }  # fmt: skip
    best = max(PLAIN, key=lambda k: float(total[k].mean()))
    for label in ("learned", "learned+map"):
        gain = total[label] - total[best]
        out[label]["against_the_best_plain_rival"] = {
            "rival": best, **summary(gain, clearly),
            "says": "above" if clearly.says(gain) == "yes"
            else "below" if clearly.says(-gain) == "yes" else "no clear difference",
        }  # fmt: skip
    apart = total["line"] - total["error"]
    out["line_less_error"] = summary(apart, clearly) | {
        "line_clearly_ahead": clearly.says(apart),
        "error_clearly_ahead": clearly.says(-apart),
    }
    return out


def combine(work: Path, purpose: int = JUDGING) -> Row:
    kind = "judged" if purpose == JUDGING else "debugging"
    units = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(work.glob(f"{kind}-*.json"))]
    if len({u["code"] for u in units}) != 1:
        msg = "no units, or units made by different code"
        raise RuntimeError(msg)
    seconds = sum(u["processor_seconds"] for u in units)
    if purpose == JUDGING:
        _named_in_the_amendment(units[0]["code"])
        if len(units) != CATALOGUES and seconds < CEILING_SECONDS:
            msg = f"only {len(units)} of {CATALOGUES} catalogues are made, and there is time left"
            raise RuntimeError(msg)
    clearly, names = Clearly(len(units)), list(units[0]["made"])
    cells = {c: judge_cell([u["made"][c] for u in units], c.split("-")[0], clearly) for c in names}
    return {
        "data": LABEL, "statement": STATEMENT, "code": units[0]["code"],
        "processor_seconds": round(seconds, 1),
        "cells": cells,
        "units": {c: {k: [u["made"][c][k] for u in units] for k in units[0]["made"][c]
                      if k != "fits"} for c in names},
        "fits": {c: {k: [u["made"][c]["fits"][k] for u in units]
                     for k in units[0]["made"][c]["fits"]} for c in names},
    }  # fmt: skip


def read_numbers(work: Path) -> Row:
    """``etas-best`` and ``etas-told`` by world and size, from the pieces of ``best``."""
    out: Row = {"etas-best": {}, "etas-told": {}}
    for name in MAP_WORLDS:
        for n in SIZES:
            text = (work / f"best-{name}-{n}.json").read_text(encoding="utf-8")
            for label, z in json.loads(text)["made"].items():
                out[label].setdefault(name, {})[str(n)] = z
    return out


def read_marks(work: Path, only: str = "") -> Row:
    """The pieces of the marks put together, every one of them and all made by this code."""
    wanted = {k for k in mark_pieces() if k.startswith(only)}
    held = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(work.glob("*.json"))}
    if set(held) != wanted or {v["code"] for v in held.values()} != {code_hash()}:
        msg = f"missing {sorted(wanted - set(held))}, or pieces made by other code"
        raise RuntimeError(msg)
    made = {k: v["made"] for k, v in held.items()}
    out: Row = {}
    for name in MAP_WORLDS:
        pieces = [v for k, v in made.items() if k.startswith(f"places-{name}-")]
        if pieces:
            out |= judge_world(name, pieces)
    for label, piece in made.items():
        if not label.startswith(("places", "cheap")):
            out |= piece
    for name in ("nothing", "blurred"):
        rows = [v["scores"] for k, v in made.items() if k.startswith(f"cheap-{name}")]
        if rows:
            x = np.array(rows)
            lost = _mean(x[:, 1] - x[:, 0])
            out[f"M6 {name}"] = _mark(abs(lost[0]) < 3e-3, full_fit_less_cheap=lost, each=rows)
    return out


def _git(*args: str) -> str:
    root = Path(__file__).resolve().parents[3]
    return subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True, check=True
    ).stdout


def _named_in_the_amendment(code: str) -> None:
    if code not in _git("show", f"HEAD:{AMENDMENT}"):
        msg = "the amendment does not name this code"
        raise RuntimeError(msg)


def may_judge() -> None:
    """The judged seeds are drawn only from a clean tree whose amendment names this code."""
    if _git("status", "--porcelain", "--", "src", "experiments").strip():
        msg = "commit the code and the amendment first"
        raise RuntimeError(msg)
    _named_in_the_amendment(code_hash())


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "verb", choices=("best", "numbers", "tune", "marks", "read", "run", "combine")
    )
    parser.add_argument("--work", type=Path)
    parser.add_argument("--seconds", type=float, default=540.0)
    parser.add_argument("--catalogues", type=int, default=CATALOGUES)
    parser.add_argument("--judging", action="store_true", help="the seeds kept for the verdict")
    parser.add_argument("--repeat", action="store_true", help="marks on fresh seeds")
    parser.add_argument("--only", default="", help="marks whose piece begins with this")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    purpose = JUDGING if args.judging else DEBUGGING
    if args.judging and args.catalogues != CATALOGUES:
        parser.error("the number of judged catalogues is declared")
    if args.verb == "run":
        if args.judging:
            may_judge()
        pieces = run_pieces(purpose, args.catalogues)
        return pieces_done(args.work, pieces, args.seconds, CEILING_SECONDS)
    if args.verb == "marks":
        Repeat.first = 10_000 if args.repeat else 0
        pieces = {k: v for k, v in mark_pieces().items() if k.startswith(args.only)}
        return pieces_done(args.work, pieces, args.seconds)
    if args.verb == "best":
        each: dict[str, Callable[[], Row]] = {
            f"best-{w}-{n}": partial(reference, w, n) for w in MAP_WORLDS for n in SIZES
        }
        return pieces_done(args.work, each, args.seconds)
    made: Row
    if args.verb == "numbers":
        made = {"numbers": read_numbers(args.work)}
    elif args.verb == "read":
        made = read_marks(args.work, args.only)
    elif args.verb == "tune":
        made = tune()
    else:
        made = combine(args.work, purpose)
    text = json.dumps({"data": LABEL, "statement": STATEMENT} | made, sort_keys=True)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main())

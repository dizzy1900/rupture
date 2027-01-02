"""The worlds the model told beforehand is judged in, and catalogues of its own prior. SYNTHETIC.

``experiments/_told-beforehand/plan.md`` sections 6 and 7 declare the worlds and the seeds
(ADR-0117, proposed). The four practice worlds are those of
:mod:`rupture.pipelines.practice_worlds`, *far* and the opened blind world those of
:mod:`rupture.pipelines.pretrained_worlds`, all drawn from new seeds. No earthquake catalogue is
read.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Callable
from functools import cache
from pathlib import Path
from typing import Any

import numpy as np

from rupture.pipelines import etas_prior, told_model
from rupture.pipelines import practice_worlds as practice
from rupture.pipelines.etas_prior import law_of
from rupture.pipelines.practice_entrants import best_etas
from rupture.pipelines.practice_worlds import (
    MODES,
    TEST_EVENTS,
    Catalogue,
    Decaying,
    FloatArray,
    IntArray,
    World,
    etas_jumps,
)
from rupture.pipelines.pretrained_worlds import FAR, UPTO, Law, blind_law, random_law, simulate
from rupture.pipelines.pretrained_worlds import truth as told_all
from rupture.pipelines.told_model import BELOW, GAPS, SHAPES, Levels

# Declared in the plan. Do not edit after the freeze.
SEED = 20270801
DESIGN, THRESHOLDS, CHECKS, REFERENCE, REHEARSAL, JUDGING = range(6)
"""Purposes of a seed."""
RIGHT = ("home", "nothing", "clock", "hidden", "missing")
KNOWN = ("near", "far", "blind")
SEALED = ("sealed-a", "sealed-b", "sealed-c")
WORLDS = (*RIGHT, *KNOWN, *SEALED)
OUTSIDE = (*KNOWN, *SEALED)
"""The six worlds outside the range the model was told."""
SIZES = (125, 250, 500, 1000, 2000)
NEAR = Law(0.2, 0.6, 0.55, 0.15, 1.5)
"""ETAS with three numbers just outside the range, each by about a tenth of its width."""
FACTOR = (0.8, 1.25)
"""Each sealed law's background rate is multiplied by a number between these, set at the freeze."""

ROOT = Path(__file__).resolve().parents[3]
FOLDER = ROOT / "experiments" / "_told-beforehand"
EVIDENCE = ROOT / "docs" / "evidence"
BLIND = EVIDENCE / "pretrained_blind_world.py"
Truth = Callable[[], FloatArray] | None


JUDGING_ALLOWED = False
"""Set by ``told_run.may_judge`` alone: after the freeze, the opening and the amendment."""


def generator(purpose: int, world: str, n: int, index: int) -> np.random.Generator:
    """Always five numbers. Catalogues of the told range for design and checks use *home*."""
    if purpose == JUDGING and not JUDGING_ALLOWED:
        msg = "the judged seeds are drawn only after the freeze and the amendment are committed"
        raise RuntimeError(msg)
    return np.random.default_rng([SEED, purpose, WORLDS.index(world), n, index])


# ---------------------------------------------------------------------------- the sealed worlds
def factor_of(commit: str, world: str) -> float:
    """The number a sealed law's background is multiplied by: from the freeze commit's hash."""
    share = int(hashlib.sha256(f"{commit} {world}".encode()).hexdigest()[:12], 16) / 16.0**12
    return float(FACTOR[0] * (FACTOR[1] / FACTOR[0]) ** share)


def sealed_file(world: str) -> Path:
    return EVIDENCE / f"told_sealed_world_{world[-1]}.py"


@cache
def opened() -> dict[str, Any]:
    """What was written when the sealed worlds were opened: the freeze commit and who dropped."""
    held: dict[str, Any] = json.loads((FOLDER / "sealed" / "opened.json").read_text("utf-8"))
    return held


@cache
def sealed(world: str) -> dict[str, Any]:
    """A sealed world's own functions, if it is the file whose hash was pushed before the model."""
    file = sealed_file(world)
    listed = (FOLDER / "sealed" / "sha256.txt").read_text(encoding="utf-8").splitlines()
    if f"{hashlib.sha256(file.read_bytes()).hexdigest()}  world-{world[-1]}.py" not in listed:
        msg = f"{file.name} is not the sealed world"
        raise RuntimeError(msg)
    space: dict[str, Any] = {
        "__name__": world.replace("-", "_"),
        "BACKGROUND_FACTOR": factor_of(opened()["freeze_commit"], world),
    }
    exec(compile(file.read_text(encoding="utf-8"), file.name, "exec"), space)
    return space


@cache
def _blind() -> dict[str, Any]:
    return blind_law(BLIND)


@cache
def _references() -> dict[str, Any]:
    new = json.loads((FOLDER / "references.json").read_text(encoding="utf-8"))
    old = json.loads((ROOT / "experiments/_pretrained-network/references.json").read_text("utf-8"))
    return {"blind": old["blind"], **{w: new[w] for w in SEALED if w in new}}


def reference(world: str, training: int) -> Decaying | None:
    """``etas-best``: the best ETAS for a world and size. In *near* and *far* it is the truth."""
    if world == "home":
        return None
    if world in practice.WORLDS:
        return best_etas(world, training)
    if world in {"near", "far"}:
        law = NEAR if world == "near" else FAR
        return Decaying(law.background, law.jumps())
    values = _references()[world][str(training)]
    return Decaying(values[0], etas_jumps(*values[1:]))


# ----------------------------------------------------------------------------------- catalogues
def _foreign(space: dict[str, Any], rng: np.random.Generator, world: str, training: int) -> Any:
    times, bins, hidden = space["draw"](rng, training + TEST_EVENTS)
    times, bins = np.asarray(times, dtype=np.float64), np.asarray(bins, dtype=np.int64)
    made = Catalogue(
        world=World(world, space["SAYS"]), training=training, times=times, bins=bins,
        factor=np.ones(times.size), everything=(times, bins), children=(0, 0),
    )  # fmt: skip
    return made, lambda: np.asarray(space["log_density"](times, bins, hidden, training)), hidden


def judged(purpose: int, world: str, training: int, index: int) -> tuple[Catalogue, Truth, Any]:
    """One catalogue of a world; what gives the true law's score of its test, where that is
    known; and for *home* the law it was drawn from."""
    rng = generator(purpose, world, training, index)
    if world == "home":
        law = random_law(rng)
        made = simulate(rng, law, training, name=world)
        return made, (None if law.curve is not None else lambda: told_all(law, made)), law
    if world in practice.WORLDS:
        made = practice.draw(rng, world, training)
        return made, lambda: practice.ceiling(made), None
    if world in {"near", "far"}:
        law = NEAR if world == "near" else FAR
        made = simulate(rng, law, training, name=world)
        return made, lambda: told_all(law, made), None
    made, truth, _ = _foreign(_blind() if world == "blind" else sealed(world), rng, world, training)
    return made, truth, None


def integrals(purpose: int, world: str, training: int, index: int) -> FloatArray:
    """The integrals of a foreign world's true rate over the test waits of one catalogue."""
    space = _blind() if world == "blind" else sealed(world)
    made, _, hidden = _foreign(space, generator(purpose, world, training, index), world, training)
    return np.asarray(space["integrals"](made.times, made.bins, hidden, training))


def edge_of_range(law: Law) -> bool:
    """Whether any of a law's numbers lies in the outer tenth of its range, at either end."""
    shares = [
        math.log(law.background / 0.05) / math.log(20.0),
        (law.branching - 0.3) / 0.6,
        (law.alpha - 0.7) / 1.3,
        (math.log10(law.delay) + 3.0) / 2.0,
        (law.power - 1.05) / 0.4,
    ]
    return any(v < 0.1 or v > 0.9 for v in shares)


# ------------------------------------------------------------- catalogues of the model's own prior
@cache
def _until() -> tuple[FloatArray, FloatArray]:
    grid = np.append(0.0, np.geomspace(1e-7, 1e7, 281))
    return grid, -np.expm1(-np.outer(MODES, grid)) / MODES[:, None]


def own(  # noqa: PLR0917
    rng: np.random.Generator, x: FloatArray, scatter: int | None, gap: int | None, training: int,
    test: int = TEST_EVENTS,
) -> tuple[FloatArray, IntArray, FloatArray]:  # fmt: skip
    """The recorded events of a law as the model itself takes it, event by event.

    ``x`` are the six numbers; ``scatter`` the place in ``SHAPES`` of the gamma law of the factors,
    or None for none; ``gap`` the place of ``G`` in ``GAPS``, or None if nothing is missed. A
    missed event has no aftershocks, as the model takes it. Gives times, bins, and the integral
    of the rate of recorded events over each wait.
    """
    law, n = law_of(x), training + test
    jumps = law.jumps()
    grid, until = _until()
    times, bins, whole = np.empty(n), np.empty(n, dtype=np.int64), np.empty(n)
    state, now, levels, spent, i = np.zeros(MODES.size), 0.0, Levels(), 0.0, 0
    while i < n:
        wanted = rng.standard_exponential()
        total = law.background * grid + state @ until
        j = int(np.searchsorted(total, wanted)) - 1
        low, high = float(grid[max(j, 0)]), float(grid[min(j + 1, grid.size - 1)])
        wait = 0.5 * (low + high)
        for _ in range(60):
            fade = np.exp(-MODES * wait)
            over = law.background * wait + float(state @ ((1.0 - fade) / MODES)) - wanted
            low, high = (low, wait) if over > 0.0 else (wait, high)
            new = wait - over / (law.background + float(state @ fade))
            new = new if low < new < high else 0.5 * (low + high)
            if abs(new - wait) <= 1e-12 * new:
                break
            wait = new
        size = int(np.searchsorted(UPTO, rng.random(), side="right"))
        if gap is None:
            spent, level = spent + wanted, 0
        else:
            cut = levels.cut(now, wait)
            if cut is None:
                spent, level = spent + wanted, 0
            else:
                seen = BELOW[np.clip(cut[1] - gap, 0, BELOW.size - 1)]
                fade = np.exp(-np.outer(cut[0], MODES))
                parts = law.background * np.diff(cut[0]) + (fade[:-1] - fade[1:]) @ (state / MODES)
                spent, level = spent + float(seen @ parts), max(int(cut[1][-1]) - gap, 0)
        state, now = state * np.exp(-MODES * wait), now + wait
        if size < level:
            continue  # missed: not recorded, and it sets nothing off
        f = 1.0 if scatter is None else rng.gamma(SHAPES[scatter], 1.0 / SHAPES[scatter])
        state = state + f * jumps[size]
        levels.add(now, size)
        times[i], bins[i], whole[i], spent, i = now, size, spent, 0.0, i + 1
    return times, bins, whole


def drawn_own(
    rng: np.random.Generator, training: int, *, parts: str = "ABC", test: int = TEST_EVENTS
) -> tuple[Catalogue, FloatArray, int | None, int | None]:
    """A catalogue of the model's own prior with part D off, and the truth behind it."""
    if etas_prior.TOLD is None:
        raise RuntimeError(etas_prior.FILE.name)
    family = "form" if "B" in parts else "etas"
    priors = etas_prior.TOLD.priors[family]
    mixture = priors[etas_prior.nearest(list(priors), training)].mixture
    x = mixture.draw(rng.random((1, etas_prior.FAMILIES[family] + 2)))[0]
    scatter = None if "A" not in parts or rng.random() < told_model.NO_SCATTER else int(
        rng.integers(SHAPES.size)
    )  # fmt: skip
    gap = None if "C" not in parts or rng.random() < told_model.NOTHING_MISSED else int(
        rng.integers(GAPS.size)
    )  # fmt: skip
    times, bins, _ = own(rng, x, scatter, gap, training, test)
    made = Catalogue(
        world=World("own", ""), training=training, times=times, bins=bins,
        factor=np.ones(times.size), everything=(times, bins), children=(0, 0),
    )  # fmt: skip
    return made, x, scatter, gap


__all__ = ["NEAR", "OUTSIDE", "RIGHT", "SEALED", "SIZES", "WORLDS", "generator", "judged", "own"]

"""Laws to train a network on beforehand, and the worlds it is judged in. SYNTHETIC.

``experiments/_pretrained-network/plan.md`` sections 3 and 4 declare the range, the worlds and the
seeds (ADR-0113, proposed). The four older worlds, their laws and the score are those of
:mod:`rupture.pipelines.practice_worlds`, unchanged. No earthquake catalogue is read.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from rupture.pipelines import practice_worlds as practice
from rupture.pipelines.practice_worlds import (
    ABOVE,
    SHARES,
    TEST_EVENTS,
    Catalogue,
    FloatArray,
    World,
    exact_score,
    omori,
    productivity,
)
from rupture.pipelines.sequence_worlds import recorded

# Declared in the plan. Do not edit after the judged run.
SEED = 20270701
TRAINING, VALIDATION, PRIOR, REFERENCE, REHEARSAL, CHECKS, JUDGING = range(7)
"""Purposes of a seed."""
WORLDS = ("nothing", "clock", "hidden", "missing", "far", "blind")
SIZES = (125, 250, 500, 1000, 2000, 8000)
UPTO = np.cumsum(SHARES)
UPTO[-1] = 1.0


def generator(purpose: int, world: str | None, n: int, index: int) -> np.random.Generator:
    """Always five numbers. Training laws have no world: 0, and ``n`` is the length."""
    return np.random.default_rng(
        [SEED, purpose, WORLDS.index(world) if world is not None else 0, n, index]
    )


@dataclass(frozen=True)
class Law:
    """ETAS in time, with what the training range adds to it."""

    background: float
    branching: float
    alpha: float
    delay: float
    power: float
    slope: float = 0.0
    """``c`` is ``delay * 10**(slope * (m - 2.5))`` days, at most ``longest``."""
    scatter: float = 0.0
    """Standard deviation of the logarithm of each event's own factor, whose mean is 1."""
    curve: float | None = None
    """Events below ``M - curve - 0.75 log10(days)`` after a recorded ``M`` are missed."""
    longest: float = 10.0

    @property
    def delays(self) -> FloatArray:
        return np.minimum(self.delay * 10.0 ** (self.slope * ABOVE), self.longest)

    def jumps(self) -> FloatArray:
        kernels = np.stack([omori(c, self.power) for c in self.delays.tolist()])
        return np.asarray(productivity(self.branching, self.alpha)[:, None] * kernels)


CENTRE = Law(math.sqrt(0.05), 0.6, 1.35, 0.01, 1.25)
"""The middle of the range."""
FAR = Law(0.2, 0.6, 0.3, 0.5, 1.8)


def random_law(rng: np.random.Generator, *, plain: bool = False) -> Law:
    """One law of the training range. ``plain``: without the three additions, so ETAS."""
    a = rng.random(8)
    slope, scatter, curve = (not plain and bool(v < 0.5) for v in rng.random(3))
    return Law(
        background=0.05 * 20.0 ** a[0],
        branching=0.3 + 0.6 * a[1],
        alpha=0.7 + 1.3 * a[2],
        delay=10.0 ** (-3.0 + 2.0 * a[3]),
        power=1.05 + 0.4 * a[4],
        slope=a[5] if slope else 0.0,
        scatter=0.3 + 1.2 * a[6] if scatter else 0.0,
        curve=3.0 + 1.5 * a[7] if curve else None,
    )


def simulate(
    rng: np.random.Generator, law: Law, training: int, test: int = TEST_EVENTS, name: str = "drawn"
) -> Catalogue:
    """The first ``training + test`` recorded events under a law, from an empty day 0."""
    wanted = training + test
    needed = 2 * wanted if law.curve is not None else wanted
    days = 2.5 * needed * (1.0 - law.branching) / law.background + 2000.0
    mean, delays = productivity(law.branching, law.alpha), law.delays
    while True:
        t = rng.random(rng.poisson(law.background * days)) * days
        rows, born, parents = [], 0, 0
        while t.size:
            k = np.searchsorted(UPTO, rng.random(t.size), side="right")
            f = np.ones(t.size)
            if law.scatter:
                f = np.exp(law.scatter * rng.standard_normal(t.size) - law.scatter**2 / 2.0)
            rows.append((t, k, f))
            source = np.repeat(np.arange(t.size), rng.poisson(f * mean[k]))
            parents, born = parents + t.size, born + source.size
            share = 1.0 - rng.random(source.size)
            t = t[source] + delays[k[source]] * np.expm1(-np.log(share) / (law.power - 1.0))
            t = t[t < days]
        t, k, f = (np.concatenate(column) for column in zip(*rows, strict=True))
        order = np.argsort(t, kind="stable")[:needed]
        t, k, f = t[order], k[order].astype(np.int64), f[order]
        kept = np.arange(t.size)
        if law.curve is not None:
            kept = np.flatnonzero(recorded(t, k, law.curve))
        if kept.size >= wanted:
            break
        days *= 2.0  # drawn again from the start; rare
    kept = kept[:wanted]
    upto = int(kept[-1]) + 1
    return Catalogue(
        world=World(name, "", delays=delays, curve=law.curve), training=training,
        times=t[kept], bins=k[kept], factor=f[kept], everything=(t[:upto], k[:upto]),
        children=(born, parents),
    )  # fmt: skip


def truth(law: Law, made: Catalogue) -> FloatArray:
    """The exact log density of each test wait for somebody told the law and every factor.

    Not for a law with missing events.
    """
    if law.curve is not None:
        msg = "not known event by event where events are missed"
        raise ValueError(msg)
    return exact_score(law.background, made, law.jumps()[made.bins] * made.factor[:, None])


# ---------------------------------------------------------------------------- the judged worlds
def blind_law(file: Path) -> dict[str, Any]:
    """The sealed world's own functions: ``draw``, ``log_density``, ``integrals`` and ``SAYS``."""
    space: dict[str, Any] = {"__name__": "blind_world"}
    exec(compile(file.read_text(encoding="utf-8"), str(file), "exec"), space)
    return space


def judged(
    purpose: int, world: str, training: int, index: int, blind: dict[str, Any] | None = None
) -> tuple[Catalogue, Callable[[], FloatArray]]:
    """One catalogue of a judged world, and what gives the true law's score of its test."""
    rng = generator(purpose, world, training, index)
    if world == "far":
        made = simulate(rng, FAR, training, name=world)
        return made, lambda: truth(FAR, made)
    if world != "blind":
        made = practice.draw(rng, world, training)
        return made, lambda: practice.ceiling(made)
    if blind is None:
        msg = "the blind world is sealed until the networks are frozen"
        raise RuntimeError(msg)
    times, bins, hidden = blind["draw"](rng, training + TEST_EVENTS)
    made = Catalogue(
        world=World(world, blind["SAYS"]), training=training, times=times, bins=bins,
        factor=np.ones(times.size), everything=(times, bins), children=(0, 0),
    )  # fmt: skip
    return made, lambda: np.asarray(blind["log_density"](times, bins, hidden, training))

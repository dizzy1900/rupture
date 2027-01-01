"""The sequence measurement told a wrong completeness curve. **SYNTHETIC only** (proposed ADR-0109).

``experiments/_sequence-wrong-curve/plan.md`` declared the worlds, seeds, sizes, marks and words
before this code; the constants repeat it. This module makes the units. The judging is
:mod:`~rupture.pipelines.sequence_wrong_curve_judge`'s::

    python -m rupture.pipelines.sequence_wrong_curve time --work DIR      # seconds and counts alone
    python -m rupture.pipelines.sequence_wrong_curve run --work DIR --seconds 86400
    python -m rupture.pipelines.sequence_wrong_curve run --work DIR --ranks 1 --only '*-F-*'

``run`` makes the units of :data:`RANKS_RUN`, or of some of them, in their order. It exits 3 while
units remain and 4 at the ceiling. A finished unit is not made again, and one made by other code is
refused. It prints names and seconds, nothing else. The same command may run twice at a time: each
runner claims a unit before it makes it. ``--seconds`` is asked between units only, so a time limit
from outside would kill a unit; its seconds are then charged by the next run.

A catalogue is an earlier one (:mod:`~rupture.pipelines.sequence_worlds`) drawn with nothing missing
and thinned here, by what came before each event alone. The model is always given the rows and the
published curve, never the truth.
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import fnmatch
import functools
import json
import math
import os
import signal
import sys
import threading
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Literal

import numpy as np
import numpy.typing as npt
from scipy.special import ndtr

from rupture.domain.common import sha256_hex
from rupture.domain.completeness import StaiCoefficients, snap_mc_up
from rupture.domain.recorded_events import RAW_CURVE_FLOOR_BELOW_REFERENCE, event_levels
from rupture.pipelines.recorded_event_fit import FREE, Scored, climb, mean_productivity
from rupture.pipelines.sequence_check import (
    BACKGROUND_A_DAY,
    BASE,
    BASE_END,
    BASES,
    CATALOGUE,
    CEILING_HOURS,
    CLEAR_OF_END,
    COUNTED,
    DEBUG,
    END,
    IN_FITTED,
    IN_SCORED,
    LIMITS,
    ROW_NUMBER,
    SEED,
    SPLIT,
    START,
    WORLD_NUMBER,
    there,
    true_base,
)
from rupture.pipelines.sequence_check import summary as summary_of_base
from rupture.pipelines.sequence_run import over_e0
from rupture.pipelines.sequence_worlds import (
    DECAY,
    DELTA_M,
    M_REF,
    NEVER,
    RIGHT,
    SPREAD,
    Drawn,
    Planted,
    TooManyEventsError,
    World,
    california,
    draw,
    law_of,
)
from rupture.scoring.recorded_event.gradient import ALPHA, KAPPA0, model_at, to_unconstrained
from rupture.scoring.recorded_event.kernels import omori_cdf
from rupture.scoring.recorded_event.model import (
    IntensityModel,
    plain_etas,
    recorded_event_etas_i,
)
from rupture.scoring.recorded_event.score import _code_digest
from rupture.scoring.recorded_event.sequences import (
    PSIS,
    Adaptation,
    Track,
    apply,
    combinations,
    fit_adaptation,
    fit_factors,
    follow,
    gains,
    highest_multiplier,
)

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]
BoolArray = npt.NDArray[np.bool_]
Unit = Mapping[str, Any]
Truth = Literal["declared", "hard", "fitted"]
Factors = tuple[float, float, float]
Limits = Mapping[str, float | None]

RANKS_RUN = (1, 2, 3, 4, 5)
"""Fixed by experiments/_sequence-wrong-curve/amendment.md before the first counted unit. Do not
edit after it."""

# Declared in the plan before the first counted run. Do not edit after it.
ROW = "R44"
THINNING_SEED = 11
"""Second entry of the seed of the gradual law's uniform numbers."""
PASSED = StaiCoefficients(
    offset=3.6, decay=1.25, citation="docs/evidence/completeness_curve_comcat25.json, fit fold"
)
"""U, the curve that passed the checks. D, the declared one, is ``RIGHT`` and ``DECAY``."""
SIGMA, Z = 0.65, 2.0
FLOOR = M_REF - RAW_CURVE_FLOOR_BELOW_REFERENCE
ALPHA_ERROR = 0.3
TRIES = 6
"""A base's first index, then the next one up to five times."""
OWN = 7
"""Catalogues of world S."""
FIXED_PSI = 0.1
AGE_RANGES = 3
ADDS_UP = 1e-9
TIE = 1e-9
"""Nats. Gains over the fitted sequences that are this near differ by rounding alone."""
HEARTBEAT = 30.0
"""Seconds between two signs of life of a unit that is being made."""
EVIDENCE = Path(__file__).resolve().parents[3] / "docs/evidence/sequence_check.json"
FILE = Path(__file__)
BOUND = (
    FILE.name, "sequence_wrong_curve_judge.py", "sequence_worlds.py", "sequence_check.py",
    "sequence_run.py", "recorded_event_fit.py", "gate_chain.py",
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class Cell:
    """A world of the plan: whose process it is, what was truly recorded, and which bases are
    fitted for it. Without E1 among ``fitted`` the committed E1 of the twin is used."""

    process: Literal["M", "P"]
    truth: Truth
    fitted: tuple[Literal["E0", "E1"], ...] = ()
    many: int = COUNTED


CELLS: Mapping[str, Cell] = {
    "F": Cell("M", "fitted", ("E1", "E0")),
    "FP": Cell("P", "fitted", ("E1", "E0")),
    "M": Cell("M", "declared"),
    "P": Cell("P", "declared"),
    "H": Cell("M", "hard", ("E1",)),
    "A": Cell("M", "declared", ("E1",)),
    "S": Cell("M", "fitted", ("E1",), OWN),
    "P0": Cell("P", "declared", ("E0",)),
    "M0": Cell("M", "declared", ("E0",)),
    "HP": Cell("P", "hard", ("E1",)),
}
"""``M0`` and ``P0`` are the twins again, with plain ETAS beside them (rank 5)."""
RANKS: Mapping[int, tuple[tuple[str, ...], ...]] = {
    1: (("F", "FP", "M", "P"),),
    2: (("H",),),
    3: (("A",),),
    4: (("S",),),
    5: (("P0",), ("M0",)),
    6: (("HP",),),
}
"""Cells in one group go together by index, so that a stop leaves them equal. Ranks 7 and 8 of the
plan lie past any reading of the ceiling and have no code."""
LEFT_OUT: Mapping[int, str] = {
    rank: what
    for rank, what in {
        5: "plain ETAS on the twins P, then M",
        6: "HP: the effect under hard U",
        7: "F in R78, then F on fresh processes",
        8: "the opposite direction",
    }.items()
    if rank not in RANKS_RUN
}
"""Ranks of the plan that do not run. The evidence names them."""


@dataclass(frozen=True, slots=True)
class Spans:
    """Start of the fitted span, its end, and the end of the rows."""

    start: float = START
    split: float = SPLIT
    end: float = END


WHOLE = Spans()


# --------------------------------------------------------------------------- what is recorded
def hard_flags(days: FloatArray, bins: IntArray, offset: float, decay: float) -> BoolArray:
    """Which events reach the level set by the rows recorded before them.

    As :func:`~.sequence_worlds.recorded`, for a curve of any decay.
    """
    size = (M_REF + DELTA_M * bins).tolist()
    keep = np.zeros(days.size, dtype=bool)
    active: list[tuple[float, float, float]] = []
    """Until when a row counts, its time and its magnitude."""
    for i, (t, m) in enumerate(zip(days.tolist(), size, strict=True)):
        active = [a for a in active if a[0] >= t]
        raw = _highest(active, t, offset, decay, M_REF)
        level = round(float(snap_mc_up(raw, DELTA_M) - M_REF) / DELTA_M)
        if bins[i] >= level:
            keep[i] = True
            _add(active, t, m, offset, decay, M_REF)
    return keep


def gradual_flags(
    days: FloatArray, bins: IntArray, uniform: FloatArray, curve: StaiCoefficients = PASSED
) -> BoolArray:
    """Which events are recorded under the law as it was fitted: ``u < Phi((m - c + 2 s) / s)``.

    ``uniform`` holds one number for each event, recorded or not. A row raises ``c`` for later ones
    until its own curve is back at :data:`FLOOR`.
    """
    size = (M_REF + DELTA_M * bins).tolist()
    keep = np.zeros(days.size, dtype=bool)
    active: list[tuple[float, float, float]] = []
    for i, (t, m, u) in enumerate(zip(days.tolist(), size, uniform.tolist(), strict=True)):
        active = [a for a in active if a[0] >= t]
        raw = _highest(active, t, curve.offset, curve.decay, FLOOR)
        if u < float(ndtr((m - raw + Z * SIGMA) / SIGMA)):
            keep[i] = True
            _add(active, t, m, curve.offset, curve.decay, FLOOR)
    return keep


def _highest(
    active: Sequence[tuple[float, float, float]],
    t: float,
    offset: float,
    decay: float,
    floor: float,
) -> float:
    """The raw curve at ``t`` from rows strictly before it, not below ``floor``."""
    here = (min(m - offset - decay * math.log10(t - s), m) for _, s, m in active if s < t)
    return max(max(here, default=floor), floor)


def _add(  # noqa: PLR0917 - a row, then the curve
    active: list[tuple[float, float, float]],
    t: float,
    m: float,
    offset: float,
    decay: float,
    floor: float,
) -> None:
    lasts = 10.0 ** ((m - offset - floor) / decay)
    if t + lasts > t:
        active.append((t + 1.001 * lasts, t, m))


def thinned(whole: Drawn, keep: BoolArray) -> Drawn:
    """What is left of a whole process, with its planted events found again."""
    after = np.cumsum(keep) - 1
    return replace(
        whole, days=whole.days[keep], lon=whole.lon[keep], lat=whole.lat[keep],
        bins=whole.bins[keep],
        planted_rows=tuple(int(after[k]) for k in whole.planted_rows if keep[k]),
    )  # fmt: skip


def flags(whole: Drawn, truth: Truth, uniform: FloatArray | None) -> BoolArray:
    """Which events of a whole process are recorded, under one of the plan's three truths."""
    if truth == "declared":
        return hard_flags(whole.days, whole.bins, RIGHT, DECAY)
    if truth == "hard":
        return hard_flags(whole.days, whole.bins, PASSED.offset, PASSED.decay)
    if uniform is None:
        msg = "the gradual law needs a number for each event"
        raise ValueError(msg)
    return gradual_flags(whole.days, whole.bins, uniform)


# --------------------------------------------------------------------------- drawing
def whole_process(process: str, purpose: int, index: int) -> tuple[Drawn, int]:
    """An earlier catalogue with nothing missing, and how many draws before it were too large.

    Same seed, laws, planted events and refusals as ``sequence_check.make_catalogue``.
    """
    world = World(process, true_curve=NEVER, spread=SPREAD if process == "P" else 0.0)
    end = BASE_END
    planted: tuple[Planted, ...] = (Planted(IN_FITTED, START, BASE_END - CLEAR_OF_END),)
    if purpose == CATALOGUE:
        end = END
        planted = (
            Planted(IN_FITTED, START, SPLIT - CLEAR_OF_END),
            Planted(IN_SCORED, SPLIT, END - CLEAR_OF_END),
        )
    for again in range(100):
        seed = [SEED, ROW_NUMBER[ROW], WORLD_NUMBER[process], purpose, index + 100 * again]
        try:
            whole = draw(
                np.random.default_rng(seed), ROW, world, geometry=california(),
                background_a_day=BACKGROUND_A_DAY[ROW], end=end, planted=planted,
            )  # fmt: skip
        except TooManyEventsError:
            continue
        return whole, again
    msg = f"{process}: a hundred draws had too many events"
    raise RuntimeError(msg)


def uniforms(process: str, purpose: int, index: int, many: int) -> FloatArray:
    """The gradual law's numbers: one for each event of the whole process, in time order."""
    seed = [SEED, THINNING_SEED, ROW_NUMBER[ROW], WORLD_NUMBER[process], purpose, index]
    return np.random.default_rng(seed).random(many)


def make_catalogue(cell: str, purpose: int, index: int) -> tuple[Drawn, int]:
    """A catalogue of the plan as its network recorded it, and how often it was drawn again."""
    of = CELLS[cell]
    whole, again = whole_process(of.process, purpose, index)
    numbers = uniforms(of.process, purpose, index, whole.days.size)
    return thinned(whole, flags(whole, of.truth, numbers)), again


# --------------------------------------------------------------------------- bases
def blank(model: str, drawn: Drawn) -> IntensityModel:
    """E0 or E1 at the truth of a draw."""
    made = plain_etas if model == "E0" else recorded_event_etas_i
    return made(drawn.parameters, name=model)


def with_alpha_raised(x: Sequence[float] | FloatArray, row: str = ROW) -> FloatArray:
    """``alpha`` up by :data:`ALPHA_ERROR` and ``kappa0`` down to the same branching ratio."""
    out = np.array(x, dtype=np.float64)
    law, before = law_of(row), float(out[ALPHA])
    out[ALPHA] = before + ALPHA_ERROR
    out[KAPPA0] += math.log(
        mean_productivity(before, law) / mean_productivity(before + ALPHA_ERROR, law)
    )
    return out


def fitted_on(
    drawn: Drawn, model: Literal["E0", "E1"], span: tuple[float, float], *, hold_alpha: bool = False
) -> dict[str, Any]:
    """Nine parameters, or eight with ``alpha`` held too high, climbed from the truth."""
    rows, steps = drawn.seen()
    base = blank(model, drawn)
    start, free = to_unconstrained(base.parameters), list(FREE[model])
    if hold_alpha:
        start, free = with_alpha_raised(start), [k for k in free if k != ALPHA]
    scored = Scored(rows, drawn.law, steps, drawn.geometry, span)
    return climb(base, start, scored, free) | {"targets": scored.targets}


def days_fitted_on(cell: str, spans: Spans = WHOLE) -> float:
    """The length of the rows a base of ``cell`` was fitted on, which the limit 0.98 needs."""
    return spans.split if cell == "S" else BASE_END


def own_rows_fit(
    drawn: Drawn, model: Literal["E0", "E1"] = "E1", spans: Spans = WHOLE
) -> dict[str, Any]:
    """World S: a base fitted on the catalogue's own rows. Those from the split on are cut off
    before the fit sees it, and its window ends there."""
    return fitted_on(drawn.before(spans.split), model, (spans.start, spans.split))


def told(model: str, made: Unit, days: float) -> dict[str, Any]:
    """What is kept of a fit."""
    base = model_at(_empty(model), made["x"])
    facts = summary_of_base(base, ROW)
    within = facts["branching"] * float(omori_cdf(base.parameters, days))
    return {
        "x": made["x"],
        "targets": made["targets"],
        "passes": made["evaluations"],
        "on_the_box": made["on_the_box"],
        "seconds": made["processor_seconds"],
        **facts,
        "branching_within_rows": within,
    }


def told_of(x: Sequence[float]) -> dict[str, Any]:
    """What a base that was not fitted here says of the laws."""
    return summary_of_base(model_at(_empty("E1"), x), ROW)


def _empty(model: str) -> IntensityModel:
    truth = true_base(ROW).parameters
    return plain_etas(truth) if model == "E0" else recorded_event_etas_i(truth, name="E1")


def make_base(cell: str, index: int) -> dict[str, Any]:
    """The fits of a slot, all on one base catalogue, or of S on its own catalogue's fitted span.

    If one fails, all are replaced by the next index. A slot where nothing worked is *empty*.
    """
    of = CELLS[cell]
    # S has one catalogue, and the twins' E0 has to share the one of the committed E1.
    tries = TRIES if "E1" in of.fitted and cell != "S" else 1
    failed: list[dict[str, Any]] = []
    for number in (index + BASES * k for k in range(tries)):
        drawn, _ = make_catalogue(cell, CATALOGUE if cell == "S" else BASE, number)
        fits: dict[str, Any] = {}
        for model in of.fitted:
            if cell == "S":
                made = own_rows_fit(drawn, model)
            else:
                made = fitted_on(drawn, model, (START, BASE_END), hold_alpha=cell == "A")
            if made["failure"] is not None:
                failed.append(
                    {
                        "index": number, "model": model, "failure": made["failure"],
                        "passes": made["evaluations"], "seconds": made["processor_seconds"],
                    }
                )  # fmt: skip
                break
            fits[model] = told(model, made, days_fitted_on(cell))
        else:
            return {"empty": False, "index": number, "replaced": failed, "fits": fits}
    return {"empty": True, "index": None, "replaced": failed, "fits": {}}


@functools.cache
def committed() -> Mapping[str, Any]:
    """The units of the earlier check, as they are in git."""
    units: dict[str, Any] = json.loads(EVIDENCE.read_text(encoding="utf-8"))["units"]
    return units


def committed_base(process: str, slot: int) -> list[float]:
    x: list[float] = committed()[f"base-{process}-{ROW}-{slot:02d}"]["x"]
    return x


# --------------------------------------------------------------------------- one catalogue
def parts(tracks: Sequence[Track], spans: Spans = WHOLE) -> tuple[list[Track], list[Track]]:
    """What is fitted on, and what is scored. As ``sequence_check.split``, for any spans."""
    return (
        [t for t in tracks if t.sequence.opens >= spans.start and t.sequence.closes <= spans.split],
        [t for t in tracks if t.sequence.opens > spans.split and t.sequence.closes <= spans.end],
    )


def refuse_if_not_alike(made: Sequence[Track], plain: Sequence[Track]) -> None:
    """Mark N5: two bases have to have been followed over the same targets, pieces and zones."""
    fields = ("target_row", "start", "end", "level", "age", "scored", "area")
    alike = len(made) == len(plain) and all(
        np.array_equal(getattr(t, name), getattr(p, name))
        for t, p in zip(made, plain, strict=True)
        for name in fields
    )
    if not alike:
        msg = "E0 and E1 were not followed over the same targets, pieces, levels, ages and areas"
        raise RuntimeError(msg)


def totals(tracks: Sequence[Track], factors: Factors, highest: float | None) -> FloatArray:
    """The gain over ``tracks`` at every ``(c, psi)`` of the grid, added as the device adds it."""
    combos = combinations()
    total = np.zeros(len(combos))
    for t in tracks:
        total += gains(t, factors, combos, highest).gain
    return total


def best_at(fitted: FloatArray, psi: float) -> int:
    """The place in the grid of the best ``c`` at ``psi``: the first of equals, by the grid's
    order.

    Where a limit holds at every instant, several ``c`` are one model and their sums differ in the
    last bits only. Those are equals too.
    """
    here = np.flatnonzero(combinations()[:, 1] == psi)
    return int(here[int(np.argmax(fitted[here] >= fitted[here].max() - TIE))])


def by_age(track: Track, a: Adaptation) -> list[float]:
    """The sequence's gain in each of the three ranges of age."""
    made = apply(track, a, keep=True)
    assert made.multiplier is not None
    assert made.spent is not None
    factor = np.asarray(a.factors)[track.age]
    mine, old = track.age[track.target_piece], factor[track.target_piece]
    rates = np.log(track.background + made.multiplier * track.rate) - np.log(
        track.background + old * track.rate
    )
    counts = made.spent - factor * track.exposure
    out = [
        float(rates[track.target_scored & (mine == k)].sum())
        - float(counts[track.scored & (track.age == k)].sum())
        for k in range(AGE_RANGES)
    ]
    if abs(math.fsum(out) - float(made.gain[0])) > ADDS_UP:
        msg = "the gains by age do not add up to the sequence's"
        raise RuntimeError(msg)
    return out


def plain_over_b(track: Track, plain: Track, f: Factors, f0: Factors) -> float:
    """``e_f`` of one sequence: plain ETAS with factors of its own, less B."""
    b, e = np.asarray(f)[track.age], np.asarray(f0)[plain.age]
    rates = np.log(plain.background + e[plain.target_piece] * plain.rate) - np.log(
        track.background + b[track.target_piece] * track.rate
    )
    counts = (plain.ground + e * plain.exposure) - (track.ground + b * track.exposure)
    return float(rates[track.target_scored].sum() - counts[track.scored].sum())


def device(
    fitted: Sequence[Track], scored: Sequence[Track], highest: float | None
) -> dict[str, Any]:
    """The measurement with one base under one limit, and the gain at each fixed ``psi``."""
    a, combos = fit_adaptation(fitted, highest), combinations()
    on_fitted = totals(fitted, a.factors, highest)
    if combos[int(np.argmax(on_fitted))].tolist() != [a.scale, a.psi]:
        msg = "the best of the grid is not what the device chose"
        raise RuntimeError(msg)
    on_scored = totals(scored, a.factors, highest)
    at = {psi: best_at(on_fitted, psi) for psi in PSIS}
    fixed = Adaptation(a.factors, float(combos[at[FIXED_PSI], 0]), FIXED_PSI, highest)
    chosen = [apply(t, a) for t in scored]
    return {
        "factors": list(a.factors),
        "scale": a.scale,
        "psi": a.psi,
        "highest": highest,
        "gain": [float(g.gain[0]) for g in chosen],
        "quiet": [float(g.quiet[0]) for g in chosen],
        "in_time": [float(g.in_time[0]) for g in chosen],
        "held": [float(g.held[0]) for g in chosen],
        "fitted_totals": on_fitted.tolist(),
        "scored_totals": on_scored.tolist(),
        "fixed_scale": [float(combos[at[psi], 0]) for psi in PSIS],
        "fixed_gain": [float(on_scored[at[psi]]) for psi in PSIS],
        "gain_at_fixed": [float(apply(t, fixed).gain[0]) for t in scored],
        "by_age": [by_age(t, a) for t in scored],
        "by_age_at_fixed": [by_age(t, fixed) for t in scored],
    }


def highest_for(
    base: IntensityModel, drawn: Drawn, limit: float | None, days: float
) -> float | None:
    return None if limit is None else highest_multiplier(base, drawn.law, limit, days)


@dataclass(frozen=True)
class Followed:
    """One base along the sequences of a catalogue: the fitted ones and the scored ones."""

    base: IntensityModel
    fitted: list[Track]
    scored: list[Track]


def followed(drawn: Drawn, bases: Sequence[IntensityModel], spans: Spans = WHOLE) -> list[Followed]:
    """Each base over the rows and the declared curve, refused unless all saw the same targets."""
    rows, steps = drawn.seen()
    span = (spans.start, spans.end)
    made = [follow(b, rows, drawn.law, steps, drawn.geometry, span).tracks for b in bases]
    for other in made[1:]:
        refuse_if_not_alike(made[0], other)
    return [Followed(b, *parts(t, spans)) for b, t in zip(bases, made, strict=True)]


def arm(one: Followed, drawn: Drawn, fitted_days: float, limits: Limits) -> dict[str, Any]:
    """The device with one base, for each limit."""
    return {
        name: device(one.fitted, one.scored, highest_for(one.base, drawn, limit, fitted_days))
        for name, limit in limits.items()
    }


def plain_beside(  # noqa: PLR0917 - two bases, then what the first gave
    e1: Followed, e0: Followed, arm_e1: Unit, drawn: Drawn, fitted_days: float, limits: Limits
) -> dict[str, Any]:
    """Plain ETAS on the same targets: with its own factors, without any, and adapting itself."""
    own = fit_factors(e0.fitted)
    pairs = list(zip(e1.scored, e0.scored, strict=True))
    under = {}
    for name, limit in limits.items():
        held = arm_e1[name]
        a = Adaptation(tuple(held["factors"]), held["scale"], held["psi"], held["highest"])
        under[name] = {
            "a_less_e0": [over_e0(t, p, a) for t, p in pairs],
            "adapting": device(
                e0.fitted, e0.scored, highest_for(e0.base, drawn, limit, fitted_days)
            ),
        }
    # B is the same under every limit.
    f: Factors = tuple(next(iter(arm_e1.values()))["factors"])
    return {
        "factors": list(own),
        "e_f": [plain_over_b(t, p, f, own) for t, p in pairs],
        "b_less_e0": [over_e0(t, p, Adaptation(f)) for t, p in pairs],
        "limits": under,
    }


def counts_of(drawn: Drawn, scored: Sequence[Track]) -> dict[str, Any]:
    """What a unit says of its catalogue: counts, and how much lies where the curves differ."""
    rows, _ = drawn.seen()
    under_u = event_levels(
        drawn.days, drawn.magnitudes(), curve=PASSED, m_ref=M_REF, delta_m=DELTA_M,
        max_level=drawn.law.top_level,
    )  # fmt: skip
    higher = under_u > rows.level
    planted = drawn.planted_rows[-1] if drawn.planted_rows else -1
    return {
        "events": drawn.events,
        "rows": len(rows),
        "rows_under_level": int(np.sum(drawn.bins < rows.level)),
        "targets": [t.targets for t in scored],
        "quiet_targets": [int(np.sum(t.target_scored & (t.target_level == 0))) for t in scored],
        "exposed_targets": [int(np.sum(higher[t.target_row[t.target_scored]])) for t in scored],
        "first_magnitude": [round(2.5 + 0.1 * t.sequence.bin_index, 1) for t in scored],
        "is_planted": [t.sequence.row == planted for t in scored],
    }


def measured(
    drawn: Drawn,
    e1: Mapping[str, IntensityModel],
    e0: IntensityModel | None,
    fitted_days: float,
    spans: Spans = WHOLE,
    *,
    limits: Limits = LIMITS,
) -> dict[str, Any]:
    """Everything of the plan's section 4 on one catalogue. ``e1`` names each base judged.

    Every counted number is made here, and so is what the marks N3 and N4 look at.
    """
    bases = [*e1.values(), *([] if e0 is None else [e0])]
    made = followed(drawn, bases, spans)
    arms = {
        name: arm(one, drawn, fitted_days, limits)
        for name, one in zip(e1, made[: len(e1)], strict=True)
    }
    out = counts_of(drawn, made[0].scored) | {
        "fitted_sequences": len(made[0].fitted),
        "arms": arms,
    }
    if e0 is not None:
        first = next(iter(arms.values()))
        out["plain"] = plain_beside(made[0], made[-1], first, drawn, fitted_days, limits)
    return out


# --------------------------------------------------------------------------- units on disk
@functools.cache
def code() -> str:
    texts = [FILE.with_name(n).read_bytes() for n in BOUND]
    return sha256_hex(_code_digest().encode() + b"".join(texts))


def read(work: Path, name: str) -> dict[str, Any]:
    unit: dict[str, Any] = json.loads((work / f"{name}.json").read_text(encoding="utf-8"))
    if unit["code"] != code():
        msg = f"{name} was made by other code: move it away and run it again"
        raise RuntimeError(msg)
    return unit


def slot_of(cell: str, index: int) -> int:
    """The base a catalogue is judged with. S's is fitted on the catalogue itself."""
    return index if cell == "S" or index >= DEBUG else index % BASES


def base_unit(cell: str, index: int) -> str | None:
    """The unit a catalogue waits for, or None where every base is committed.

    Debugging catalogues of FP, H and HP borrow F's base: what is timed there is the catalogue.
    """
    if not CELLS[cell].fitted:
        return None
    of = "F" if index >= DEBUG and cell in {"FP", "H", "HP"} else cell
    return f"base-{of}-{slot_of(cell, index):02d}"


def make(name: str, work: Path) -> dict[str, Any]:
    """One unit, from its name, the committed evidence and the base it waits for.

    Where a cell has fitted bases, no committed one is ever taken in their place.
    """
    kind, cell, number = name.split("-")
    index = int(number)
    if kind == "base":
        return make_base(cell, index)
    of, waits = CELLS[cell], base_unit(cell, index)
    held: Unit = {"empty": False, "fits": {}} if waits is None else read(work, waits)
    if held["empty"] and cell != "A":
        msg = f"{name} has no base: {waits} is an empty slot"
        raise RuntimeError(msg)
    fits = {model: fit["x"] for model, fit in held["fits"].items()}
    e1: dict[str, Any] = {}
    if cell == "A":
        e1["shifted"] = with_alpha_raised(committed_base(of.process, index % BASES)).tolist()
        if not held["empty"]:
            e1["refitted"] = fits["E1"]
    else:
        e1["E1"] = fits["E1"] if "E1" in of.fitted else committed_base(of.process, index % BASES)
    e0 = fits["E0"] if "E0" in of.fitted else None
    drawn, again = make_catalogue(cell, CATALOGUE, index)
    made = measured(
        drawn,
        {k: model_at(_empty("E1"), x) for k, x in e1.items()},
        None if e0 is None else model_at(_empty("E0"), e0),
        days_fitted_on(cell),
    )
    bases = e1 if e0 is None else e1 | {"E0": e0}
    return {"drawn_again": again, "bases": bases} | made


def names_of(rank: int) -> list[str]:
    """Every unit of a rank, in the order it is made."""
    out: list[str] = []
    for group in RANKS[rank]:
        for i in range(max(CELLS[c].many for c in group)):
            if i < BASES:
                out += [f"base-{c}-{i:02d}" for c in group if CELLS[c].fitted]
            out += [f"cat-{c}-{i:02d}" for c in group if i < CELLS[c].many]
    return out


def runs(name: str, is_empty: Callable[[str], bool]) -> bool:
    """False for a catalogue whose slot is empty. A's has its shifted base all the same."""
    kind, cell, number = name.split("-")
    if kind == "base" or cell == "A":
        return True
    waits = base_unit(cell, int(number))
    return waits is None or not is_empty(waits)


def spent_hours(work: Path) -> float:
    """Processor hours on disk, with what was lost when a unit broke off."""
    units = [p for k in ("base", "cat", "lost") for p in work.glob(f"{k}-*.json")]
    return sum(float(json.loads(p.read_text())["processor_seconds"]) for p in units) / 3600.0


def write(path: Path, unit: Unit) -> None:
    """Whole or not at all. Two processes never share a temporary file."""
    temporary = path.with_name(f"{path.name}.{os.getpid()}.part")
    temporary.write_text(json.dumps(unit, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


@contextlib.contextmanager
def one_at_a_time(work: Path) -> Iterator[None]:
    """Claims are made, and dead ones cleared, by one process at a time."""
    with (work / "claims.lock").open("a", encoding="utf-8") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        yield


def holder(work: Path, name: str) -> int | None:
    """The process that has claimed a unit, if it is alive."""
    try:
        pid = int((work / f"{name}.claim").read_text(encoding="utf-8"))
        os.kill(pid, 0)
    except (FileNotFoundError, ValueError, ProcessLookupError):
        return None
    except PermissionError:
        pass  # alive, and someone else's
    return pid


def claim(name: str, work: Path) -> bool:
    """Take a unit, unless it is made already or a living process has it.

    Call :func:`finish` for what was taken: it gives the claim back.
    """
    with one_at_a_time(work):
        _clear(work)
        if there(work, name) or holder(work, name) is not None:
            return False
        with (work / f"{name}.claim").open("x", encoding="utf-8") as made:
            made.write(str(os.getpid()))
    return True


def clear(work: Path) -> None:
    """Charge what a killed process had begun, and give its claims back."""
    with one_at_a_time(work):
        _clear(work)


def _clear(work: Path) -> None:
    """A unit begun by a process that is gone is *lost*, and charged with the wall-clock seconds
    from its start to its last sign of life and one :data:`HEARTBEAT` more, the longest it can have
    lived after that. Wall clock is never less than what one thread can have used."""
    for path in sorted(work.glob("begun-*.json")):
        name = path.stem.removeprefix("begun-")
        if holder(work, name) is not None:
            continue
        if not there(work, name):
            try:
                started = float(json.loads(path.read_text(encoding="utf-8"))["started"])
            except ValueError:  # killed while it wrote its first line
                started = path.stat().st_mtime
            lived = max(path.stat().st_mtime - started, 0.0) + HEARTBEAT
            _lost(work, name, lived, "the process was killed; wall-clock seconds")
        path.unlink()
    for path in sorted(work.glob("*.claim")):
        if holder(work, path.stem) is None:
            path.unlink()


def _lost(work: Path, name: str, seconds: float, why: str) -> None:
    number = len(list(work.glob(f"lost-{name}-*.json")))
    record = {"processor_seconds": round(seconds, 1), "why": why}
    write(work / f"lost-{name}-{number}.json", record)


@contextlib.contextmanager
def signs_of_life(path: Path) -> Iterator[None]:
    """Touch a file every :data:`HEARTBEAT` seconds while something runs."""
    over = threading.Event()

    def beat() -> None:
        while not over.wait(HEARTBEAT):
            path.touch()

    thread = threading.Thread(target=beat, daemon=True)
    thread.start()
    try:
        yield
    finally:
        over.set()
        thread.join()


def finish(name: str, work: Path, keep: Callable[[Unit], Unit] = dict) -> tuple[Unit, float]:
    """Make a claimed unit, write it and give the claim back.

    If it breaks off, by an error, by Ctrl-C or by SIGTERM, its seconds are written as *lost* and
    count. If the process is killed outright, what it had begun stays for :func:`clear`.
    """
    begun, start = work / f"begun-{name}.json", time.process_time()
    try:
        write(begun, {"started": time.time(), "process_time": start, "pid": os.getpid()})
        with signs_of_life(begun):
            unit = make(name, work)
        used = time.process_time() - start
        stated = {"label": "SYNTHETIC", "code": code(), "processor_seconds": round(used, 1)}
        unit = {**keep(unit), **stated}
        write(work / f"{name}.json", unit)
    except BaseException as broke:
        if not there(work, name):
            _lost(work, name, time.process_time() - start, type(broke).__name__)
        raise
    finally:
        begun.unlink(missing_ok=True)
        (work / f"{name}.claim").unlink(missing_ok=True)
    return unit, used


def _stop(number: int, _: object) -> None:
    raise SystemExit(128 + number)


@contextlib.contextmanager
def sigterm_raises() -> Iterator[None]:
    """Let SIGTERM end a unit as an error would, so that its seconds are written."""
    before = signal.signal(signal.SIGTERM, _stop)
    try:
        yield
    finally:
        signal.signal(signal.SIGTERM, before)


def ready(name: str, work: Path) -> bool:
    """Whether the base a catalogue waits for is there."""
    kind, cell, number = name.split("-")
    waits = base_unit(cell, int(number)) if kind == "cat" else None
    return waits is None or there(work, waits)


def remaining(work: Path, names: Sequence[str]) -> list[str]:
    """What is neither made nor left out with an empty slot."""
    return [
        n for n in names
        if not there(work, n)
        and runs(n, lambda base: there(work, base) and bool(read(work, base)["empty"]))
    ]  # fmt: skip


def run(
    work: Path, seconds: float, ranks: Sequence[int] = RANKS_RUN, only: Sequence[str] = ()
) -> int:
    """What is not there yet, in the order of the ranks. No result is shown.

    Two processes may work in one directory. A unit that the other has claimed, and a catalogue
    whose base is not there yet, are passed over, not failed.
    """
    if not set(ranks) <= set(RANKS_RUN):
        msg = f"ranks {sorted(set(ranks) - set(RANKS_RUN))} were left out by the amendment"
        raise ValueError(msg)
    work.mkdir(parents=True, exist_ok=True)
    clear(work)
    began = time.monotonic()
    names = [n for rank in sorted(set(ranks)) for n in names_of(rank)]
    if only:
        names = [n for n in names if any(fnmatch.fnmatchcase(n, glob) for glob in only)]
    while left := remaining(work, names):
        spent = spent_hours(work)
        if spent >= CEILING_HOURS:
            sys.stderr.write(f"{spent:.2f} processor hours are spent: the ceiling is reached\n")
            return 4
        late = time.monotonic() - began > seconds
        name = None if late else next((n for n in left if ready(n, work) and claim(n, work)), None)
        if name is None:
            left = remaining(work, names)
            if not late and not left:
                return 0  # another runner made the last of them meanwhile
            waiting = "" if late else ", each waiting for a base or held by another runner"
            sys.stderr.write(f"{len(left)} units remain{waiting}, {spent:.2f} hours spent\n")
            return 3
        _, used = finish(name, work)
        sys.stdout.write(f"{name} {used:.0f} s\n")
        sys.stdout.flush()
    return 0


# --------------------------------------------------------------------------- timing
TIMED = (
    "base-F-900", "base-A-900", "base-S-900",
    *(f"cat-{c}-900" for c in ("F", "FP", "M", "P", "H", "A", "S")),
)  # fmt: skip
SHOWN = ("events", "rows", "rows_under_level", "fitted_sequences", "sequences", "targets")


def counted_only(unit: Unit) -> dict[str, Any]:
    """Seconds and counts of a unit, and nothing else: no gain, factor, choice or parameter."""
    out: dict[str, Any] = {"processor_seconds": unit.get("processor_seconds")}
    if "fits" in unit:
        out["fits"] = {
            m: {k: f[k] for k in ("targets", "passes", "seconds")} for m, f in unit["fits"].items()
        }
        out["failed_fits"] = len(unit["replaced"])
        return out
    held = {**unit}
    if "sequences" not in held:
        held |= {"sequences": len(unit["targets"]), "targets": sum(unit["targets"])}
    return out | {k: held[k] for k in SHOWN}


def timing(work: Path, seconds: float, only: Sequence[str] = ()) -> int:
    """Debugging units, in a directory of their own. A catalogue's results are not even kept; a
    base's parameters are, because its catalogues need them, and are not shown."""
    work.mkdir(parents=True, exist_ok=True)
    clear(work)
    began = time.monotonic()
    for name in only or TIMED:
        if int(name.split("-")[2]) < DEBUG:
            msg = f"{name} is not a debugging unit"
            raise ValueError(msg)
        if there(work, name):
            unit: Unit = read(work, name)
        elif time.monotonic() - began > seconds or not claim(name, work):
            return 3
        else:
            is_base = name.startswith("base")
            unit, _ = finish(name, work, dict if is_base else counted_only)
        sys.stdout.write(f"{name} {json.dumps(counted_only(unit))}\n")
        sys.stdout.flush()
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="The sequence measurement told a wrong curve")
    parser.add_argument("what", choices=("run", "time"))
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=540.0)
    parser.add_argument(
        "--ranks", type=int, nargs="+", choices=RANKS_RUN, default=RANKS_RUN, help="some of them"
    )
    parser.add_argument("--only", nargs="*", default=(), help="globs (run), or names (time)")
    given = parser.parse_args(argv)
    with sigterm_raises():
        if given.what == "time":
            return timing(given.work, given.seconds, given.only)
        return run(given.work, given.seconds, given.ranks, given.only)


if __name__ == "__main__":
    sys.exit(main())

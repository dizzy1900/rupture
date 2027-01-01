"""The sequence measurement, go or stop: the units. **SYNTHETIC only** (proposed ADR-0114).

``experiments/_sequence-go-or-stop/plan.md`` declared the worlds, seeds, guards, sizes and words
before this code; the constants repeat it. The judging is
:mod:`~rupture.pipelines.sequence_go_or_stop_judge`'s::

    python -m rupture.pipelines.sequence_go_or_stop marks       # Q1 to Q3
    python -m rupture.pipelines.sequence_go_or_stop tune        # the threshold, on earlier rows
    python -m rupture.pipelines.sequence_go_or_stop time        # seconds and counts alone
    python -m rupture.pipelines.sequence_go_or_stop run --seconds 540

``run`` refuses until the amendment has filled :data:`RANKS_RUN`, :data:`THRESHOLD` and
:data:`G2_ALIVE`, and until then no catalogue that will be judged can be drawn. ``run`` and ``time``
print names, seconds and counts, never a gain. ``tune`` shows its results: its catalogues are the
earlier check's. All but ``marks`` can be stopped and go on where they were: exit 3 while units
remain, 4 at the ceiling, 2 if refused. A finished unit is not made again, and one made by other
code is refused.

The device and the worlds are the earlier checks', unchanged. New here are the drawing with any
seed and row, the base moved along ``alpha`` (:func:`moved`), and the guard that reads the fitted
sequences (:func:`asked`).
"""

from __future__ import annotations

import argparse
import fnmatch
import functools
import json
import math
import os
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np
import numpy.typing as npt

from rupture.domain.common import sha256_hex
from rupture.domain.recorded_events import BinnedMagnitudeLaw
from rupture.pipelines import sequence_wrong_curve as wc
from rupture.pipelines import sequence_wrong_curve_marks as earlier_marks
from rupture.pipelines.gate_chain import ROWS
from rupture.pipelines.recorded_event_fit import FREE, Scored, mean_productivity
from rupture.pipelines.sequence_check import (
    BACKGROUND_A_DAY,
    BASE,
    BASE_END,
    BASES,
    CATALOGUE,
    CLEAR_OF_END,
    COUNTED,
    DEBUG,
    END,
    IN_FITTED,
    IN_SCORED,
    ROW_NUMBER,
    SPLIT,
    START,
    WORLD_NUMBER,
    summary,
    there,
    true_base,
)
from rupture.pipelines.sequence_check import SEED as EARLIER_SEED
from rupture.pipelines.sequence_marks import changed, without
from rupture.pipelines.sequence_worlds import (
    NEVER,
    SPREAD,
    Drawn,
    Planted,
    TooManyEventsError,
    World,
    california,
    draw,
    law_of,
)
from rupture.pipelines.sequence_wrong_curve import (
    THINNING_SEED,
    TIE,
    TRIES,
    WHOLE,
    Spans,
    Truth,
    Unit,
    write,
)
from rupture.scoring.recorded_event.gradient import (
    ALPHA,
    KAPPA0,
    model_at,
    negative_score_per_target,
    to_unconstrained,
)
from rupture.scoring.recorded_event.kernels import branching_ratio
from rupture.scoring.recorded_event.model import IntensityModel, plain_etas
from rupture.scoring.recorded_event.sequences import Track, fit_factors

FloatArray = npt.NDArray[np.float64]

# Fixed by experiments/_sequence-go-or-stop/amendment.md before the first counted unit. Until then
# nothing is run or judged. Do not edit after it.
RANKS_RUN: tuple[int, ...] = (1, 2, 3, 4, 5, 6, 7)
THRESHOLD: float | None = 0.20
"""``t``: the guard stops if the sequences ask for an ``alpha`` lower than the base's by more."""
G2_ALIVE: bool | None = True
"""False if tuning gave G2 too small a chance: then it has failed."""

# Declared in the plan. Do not edit.
SEED = 20270601
CEILING_HOURS = 5.0
STEP = 0.1
GRID = tuple(k / 10 for k in range(-4, 5))
NOUGHT = GRID.index(0.0)
LEAST_SEQUENCES = 10
FORWARD = 0.01
"""Step of the forward differences of G1."""
SAME = 1e-5
KEEPS = 1e-9
WORK = Path("data/interim/sequence-go-or-stop")
FILE = Path(__file__)
EVIDENCE = FILE.parents[3] / "docs/evidence/sequence_wrong_curve.json"
FITTED_EARLIER = FILE.parents[3] / "data/interim/sequence-wrong-curve"
"""The wrong-curve check's units with all their digits. Not in git."""
HELPERS = ("sequence_wrong_curve_marks.py", "sequence_marks.py")
Q1_TWINS = (("F", 4), ("F", 7), ("F", 11), ("FP", 1), ("FP", 8), ("FP", 16))
Q3_CATALOGUES = 2


class RefusedError(RuntimeError):
    """What was asked for is not allowed yet, or not with what is on disk."""


@dataclass(frozen=True, slots=True)
class Cell:
    """One line of the plan's table: where its catalogues and its bases come from, and at which
    errors of ``alpha`` the whole measurement is made."""

    row: Literal["R44", "R78"]
    process: Literal["M", "P"]
    truth: Truth
    base: Literal["committed", "fitted", "held", "own"]
    """The earlier check's; fitted on a fresh base catalogue; fitted on an earlier one of F's with
    ``alpha`` held 0.3 too high; or fitted on the catalogue's own rows before the split."""
    deltas: tuple[float, ...]
    guarded: bool
    """Whether the guard is asked, and the measurement made again with the repaired base."""
    many: int = COUNTED


CELLS: Mapping[str, Cell] = {
    "FR44": Cell("R44", "M", "fitted", "committed", (-0.2, -0.1, 0.0, 0.1, 0.2, 0.3), True),
    "FPR44": Cell("R44", "P", "fitted", "fitted", (0.0,), True),
    "OFF44": Cell("R44", "M", "fitted", "held", (0.0,), True),
    "FR78": Cell("R78", "M", "fitted", "fitted", (0.0, 0.2), True),
    "HR44": Cell("R44", "M", "hard", "fitted", (0.0,), False),
    "FPR78": Cell("R78", "P", "fitted", "fitted", (0.0,), False),
    "HPR44": Cell("R44", "P", "hard", "fitted", (0.0,), False),
    "OWN44": Cell("R44", "P", "fitted", "own", (), True, BASES),
}
"""FR44 and OFF44 have the same catalogues, and so have FPR44 and OWN44."""
RANKS: Mapping[int, str] = dict(enumerate(CELLS, start=1))
STORED_HOURS = {1: 0.8, 2: 0.6, 3: 0.6, 4: 1.0, 5: 0.4, 6: 0.55, 7: 0.4, 8: 0.7}
"""The plan's, from the means of stored units."""
KEPT = ("factors", "scale", "psi", "gain", "fitted_totals")


# --------------------------------------------------------------------------- drawing
def catalogue(  # noqa: PLR0917 - a process, what is recorded of it, and which draw
    seed: int, row: str, process: str, truth: Truth, purpose: int, index: int
) -> tuple[Drawn, int]:
    """A catalogue as its network recorded it, and how many draws before it were too large.

    As ``sequence_wrong_curve.make_catalogue``, for any seed and row; mark Q1 compares them.
    """
    if seed == SEED and index < DEBUG and not RANKS_RUN:
        msg = "no catalogue that will be judged may be drawn before the amendment"
        raise RefusedError(msg)
    end = BASE_END
    planted: tuple[Planted, ...] = (Planted(IN_FITTED, START, BASE_END - CLEAR_OF_END),)
    if purpose == CATALOGUE:
        end = END
        planted = (
            Planted(IN_FITTED, START, SPLIT - CLEAR_OF_END),
            Planted(IN_SCORED, SPLIT, END - CLEAR_OF_END),
        )
    world = World(process, true_curve=NEVER, spread=SPREAD if process == "P" else 0.0)
    of = (ROW_NUMBER[row], WORLD_NUMBER[process], purpose)
    for again in range(100):
        try:
            whole = draw(
                np.random.default_rng([seed, *of, index + 100 * again]), row, world,
                geometry=california(), background_a_day=BACKGROUND_A_DAY[row], end=end,
                planted=planted,
            )  # fmt: skip
        except TooManyEventsError:
            continue
        uniform = np.random.default_rng([seed, THINNING_SEED, *of, index]).random(whole.days.size)
        return wc.thinned(whole, wc.flags(whole, truth, uniform)), again
    msg = f"{process} in {row}: a hundred draws had too many events"
    raise RuntimeError(msg)


# --------------------------------------------------------------------------- bases
def moved(x: Sequence[float] | FloatArray, delta: float, law: BinnedMagnitudeLaw) -> FloatArray:
    """``alpha`` by ``delta`` higher, with ``kappa0`` moved to keep the branching ratio."""
    out = np.array(x, dtype=np.float64)
    before = float(out[ALPHA])
    out[ALPHA] = before + delta
    out[KAPPA0] += math.log(
        mean_productivity(before, law) / mean_productivity(float(out[ALPHA]), law)
    )
    return out


def told(x: Sequence[float], row: str) -> dict[str, Any]:
    """A base, what it says of the laws, and ``epsilon``: its ``alpha`` less the row's own."""
    facts = summary(model_at(plain_etas(true_base(row).parameters), x), row)
    return {"x": list(x), **facts, "epsilon": facts["alpha"] - facts["alpha_true"]}


@functools.cache
def committed() -> Mapping[str, Any]:
    """The units of the wrong-curve check, as they are in git."""
    units: dict[str, Any] = json.loads(EVIDENCE.read_text(encoding="utf-8"))["units"]
    return units


def committed_x(cell: str, slot: int) -> list[float]:
    """Plain ETAS as the wrong-curve check fitted it for its F or FP."""
    x: list[float] = committed()[f"base-{cell}-{slot:02d}"]["fits"]["E0"]["x"]
    return x


def slot_of(cell: str, index: int) -> int:
    """The base a catalogue is judged with. OWN44's is fitted on the catalogue itself."""
    return index if CELLS[cell].base == "own" else index % BASES


def make_base(cell: str, index: int) -> dict[str, Any]:
    """Plain ETAS fitted from the truth. One that fails is replaced by index + 7, five times at
    most, and a slot where nothing worked is *empty*. A catalogue's own rows are never replaced."""
    of = CELLS[cell]
    failed: list[dict[str, Any]] = []
    for number in (index + BASES * k for k in range(1 if of.base == "own" else TRIES)):
        seed = EARLIER_SEED if of.base == "held" else SEED
        purpose = CATALOGUE if of.base == "own" else BASE
        drawn, _ = catalogue(seed, of.row, of.process, of.truth, purpose, number)
        span = (START, BASE_END)
        if of.base == "own":
            drawn, span = drawn.before(SPLIT), (START, SPLIT)
        # Held, alpha is 0.3 over the truth of R44, which is OFF44's row.
        made = wc.fitted_on(drawn, "E0", span, hold_alpha=of.base == "held")
        facts = {"passes": made["evaluations"], "seconds": made["processor_seconds"]}
        if made["failure"] is None:
            facts |= {"targets": made["targets"], "on_the_box": made["on_the_box"]}
            return {
                "empty": False, "index": number, "replaced": failed,
                "fit": told(made["x"], of.row) | facts,
            }  # fmt: skip
        failed.append({"index": number, "failure": made["failure"], **facts})
    return {"empty": True, "index": None, "replaced": failed, "fit": None}


# --------------------------------------------------------------------------- the guard
def top_of(values: Sequence[float] | FloatArray) -> tuple[float, bool]:
    """``d`` of a profile over :data:`GRID`, and whether it is an end of the grid."""
    v = [float(a) for a in values]
    if len(v) != len(GRID) or not all(map(math.isfinite, v)):
        msg = "a profile has one finite value for each step of the grid"
        raise ValueError(msg)
    equal = [k for k, a in enumerate(v) if a >= max(v) - TIE]
    k = min(equal, key=lambda j: (abs(GRID[j]), GRID[j]))
    if k in {0, len(v) - 1}:
        return GRID[k], True
    left, right = (v[k] if abs(v[j] - v[k]) <= TIE else v[j] for j in (k - 1, k + 1))
    bend = left - 2.0 * v[k] + right
    return GRID[k] + (0.5 * STEP * (left - right) / bend if bend else 0.0), False


def nearest(d: float) -> float:
    """The grid value G3 repairs to. Halfway it is the one nearer 0."""
    return min(GRID, key=lambda g: (round(abs(g - d), 9), abs(g), g))


def by_sequence(along: Sequence[Sequence[Track]]) -> FloatArray:
    """The profile of each fitted sequence: a row for each, a column for each step of the grid.

    ``along`` holds the same sequences followed with the base at each step.
    """
    factors, middle = [fit_factors(tracks) for tracks in along], along[NOUGHT]
    return np.array(
        [
            [
                wc.plain_over_b(t, one[i], factors[NOUGHT], f)
                for one, f in zip(along, factors, strict=True)
            ]
            for i, t in enumerate(middle)
        ]
    ).reshape(len(middle), len(GRID))


def asked(along: Sequence[Sequence[Track]]) -> dict[str, Any]:
    """The ``alpha`` the fitted sequences ask for, with its error, and what G3 would repair to."""
    many = len(along[NOUGHT])
    profile = by_sequence(along).sum(axis=0)
    d, at_an_end = top_of(profile)
    left_out = [
        top_of(by_sequence([[*t[:i], *t[i + 1 :]] for t in along]).sum(axis=0))
        for i in range(many if many > 1 else 0)
    ]
    each = np.array([v for v, _ in left_out])
    spread = math.sqrt((many - 1) / many * float(np.sum((each - each.mean()) ** 2))) if (
        left_out
    ) else None  # fmt: skip
    return {
        "sequences": many,
        "profile": profile.tolist(),
        "factors": [list(fit_factors(t)) for t in along],
        "d": d,
        "at_an_end": at_an_end,
        "left_one_out": each.tolist(),
        "left_one_out_at_an_end": sum(end for _, end in left_out),
        "error": None if at_an_end else spread,
        "repaired": nearest(d),
    }


def bases_at(
    drawn: Drawn, x: Sequence[float] | FloatArray, deltas: Sequence[float]
) -> list[IntensityModel]:
    blank = plain_etas(drawn.parameters, name="E0")
    return [model_at(blank, moved(x, delta, drawn.law)) for delta in deltas]


def along_grid(
    drawn: Drawn, x: Sequence[float] | FloatArray, spans: Spans = WHOLE
) -> list[list[Track]]:
    """The fitted sequences with the base at each step. Rows from the split on are cut off before
    anything is worked out."""
    before = Spans(spans.start, spans.split, spans.split)
    made = wc.followed(drawn.before(spans.split), bases_at(drawn, x, GRID), before)
    return [one.fitted for one in made]


def measured(  # noqa: PLR0917 - a catalogue, a base, and what is asked of them
    drawn: Drawn,
    x: Sequence[float],
    row: str,
    deltas: Sequence[float],
    guarded: bool,
    spans: Spans = WHOLE,
) -> dict[str, Any]:
    """Everything a unit holds of one catalogue and one base. Every counted number is made here.

    ``at`` has the whole measurement for each error of ``alpha``, by :func:`key`; the one with the
    repaired base is the one at ``guard.repaired``.
    """
    guard = asked(along_grid(drawn, x, spans)) if guarded else None
    out: dict[str, Any] = {"base": told(x, row), "guard": guard, "at": {}}
    if not deltas:
        return out | {"events": drawn.events, "rows": int(drawn.days.size)}
    wanted = sorted({*deltas, *([guard["repaired"]] if guard else [])})
    made = wc.followed(drawn, bases_at(drawn, x, wanted), spans)
    for delta, one in zip(wanted, made, strict=True):
        arm = wc.device(one.fitted, one.scored, None)
        out["at"][key(delta)] = {k: arm[k] for k in KEPT}
    return out | wc.counts_of(drawn, made[0].scored) | {"fitted_sequences": len(made[0].fitted)}


def key(delta: float) -> str:
    return f"{delta:.1f}"


# --------------------------------------------------------------------------- units on disk
@functools.cache
def code() -> str:
    """Of everything that makes a unit or a mark."""
    texts = [FILE.read_bytes(), *(FILE.with_name(n).read_bytes() for n in HELPERS)]
    return sha256_hex(wc.code().encode() + b"".join(texts))


def read(work: Path, name: str) -> dict[str, Any]:
    unit: dict[str, Any] = json.loads((work / f"{name}.json").read_text(encoding="utf-8"))
    if unit["code"] != code():
        msg = f"{name} was made by other code: move it away and run it again"
        raise RefusedError(msg)
    return unit


def names_of(rank: int) -> list[str]:
    """Every unit of a rank, in the order it is made."""
    cell = RANKS[rank]
    of, out = CELLS[cell], []
    for i in range(of.many):
        if i < BASES and of.base != "committed":
            out.append(f"base-{cell}-{i:02d}")
        out.append(f"cat-{cell}-{i:02d}")
    return out


def base_unit(name: str) -> str | None:
    """The unit a catalogue waits for."""
    kind, cell, number = name.split("-")
    if kind != "cat" or CELLS[cell].base == "committed" or int(number) >= DEBUG:
        return None
    return f"base-{cell}-{slot_of(cell, int(number)):02d}"


def make(name: str, work: Path) -> dict[str, Any]:
    """One unit, from its name and the base it waits for. A debugging catalogue takes the truth for
    its base: what is timed there is the catalogue."""
    kind, cell, number = name.split("-")
    of, index, waits = CELLS[cell], int(number), base_unit(name)
    if kind == "base":
        return make_base(cell, index)
    if index >= DEBUG:
        x = to_unconstrained(true_base(of.row).parameters).tolist()
    elif waits is None:
        x = committed_x("F", slot_of(cell, index))
    else:
        x = read(work, waits)["fit"]["x"]
    drawn, again = catalogue(SEED, of.row, of.process, of.truth, CATALOGUE, index)
    return {"drawn_again": again} | measured(drawn, x, of.row, of.deltas, of.guarded)


def finish(name: str, work: Path, making: Callable[[str], Unit]) -> float:
    """Make a claimed unit, write it, give the claim back and say how long it took. As
    ``sequence_wrong_curve.finish``, whose runner knows its own units alone."""
    begun, start = work / f"begun-{name}.json", time.process_time()
    try:
        write(begun, {"started": time.time(), "process_time": start, "pid": os.getpid()})
        with wc.signs_of_life(begun):
            unit = making(name)
        used = time.process_time() - start
        stated = {"label": "SYNTHETIC", "code": code(), "processor_seconds": round(used, 1)}
        write(work / f"{name}.json", {**unit, **stated})
    except BaseException as broke:
        if not there(work, name):
            wc._lost(work, name, time.process_time() - start, type(broke).__name__)
        raise
    finally:
        begun.unlink(missing_ok=True)
        (work / f"{name}.claim").unlink(missing_ok=True)
    return used


def has_no_base(work: Path, name: str) -> bool:
    waits = base_unit(name)
    return waits is not None and there(work, waits) and bool(read(work, waits)["empty"])


def work_through(
    work: Path,
    names: Sequence[str],
    making: Callable[[str], Unit],
    seconds: float,
    ceiling: float = math.inf,
) -> int:
    """What is not there yet, in the order given. It prints names and seconds."""
    work.mkdir(parents=True, exist_ok=True)
    wc.clear(work)
    for name in names:
        if there(work, name):
            read(work, name)  # refused here if other code made it
    began = time.monotonic()
    for name in names:
        if there(work, name) or has_no_base(work, name):
            continue
        spent = wc.spent_hours(work)
        if spent >= ceiling:
            sys.stderr.write(f"{spent:.2f} processor hours are spent: the ceiling is reached\n")
            return 4
        if time.monotonic() - began > seconds or not wc.claim(name, work):
            sys.stderr.write(f"units remain, {name} the first, or held by another runner\n")
            return 3
        used = finish(name, work, making)
        sys.stdout.write(f"{name} {used:.0f} s\n")
        sys.stdout.flush()
    return 0


def run(work: Path, seconds: float) -> int:
    """The judged units, in the order of the ranks. No result is shown."""
    if not RANKS_RUN or THRESHOLD is None or G2_ALIVE is None:
        msg = "the amendment has not fixed the ranks, the threshold and whether G2 is alive"
        raise RefusedError(msg)
    names = [n for rank in RANKS_RUN for n in names_of(rank)]
    return work_through(work, names, lambda n: make(n, work), seconds, CEILING_HOURS)


# --------------------------------------------------------------------------- timing
TIMED = tuple(
    f"{kind}-{cell}-{DEBUG + i}"
    for cell, of in CELLS.items()
    for kind in ("base", "cat")
    for i in range(3)
    if kind == "cat" or of.base != "committed"
)


def counted_only(unit: Unit) -> dict[str, Any]:
    """Counts of a unit, and nothing else: no gain, factor, choice, profile or parameter."""
    if "fit" in unit:
        fit = unit["fit"] or {}
        return {k: fit.get(k) for k in ("targets", "passes")} | {
            "failed_fits": len(unit["replaced"])
        }
    guard, targets = unit["guard"] or {}, unit.get("targets", [])
    return {
        "events": unit["events"], "rows": unit["rows"],
        "fitted_sequences": unit.get("fitted_sequences", guard.get("sequences")),
        "sequences": len(targets), "targets": sum(targets),
    }  # fmt: skip


def chosen(names: Sequence[str], only: Sequence[str]) -> list[str]:
    return [n for n in names if not only or any(fnmatch.fnmatchcase(n, g) for g in only)]


def timing(work: Path, seconds: float, only: Sequence[str] = ()) -> int:
    """Debugging units, in a directory of their own, of which only counts are kept."""
    done = work_through(
        work, chosen(TIMED, only), lambda n: counted_only(make(n, work)), seconds
    )  # fmt: skip
    means: dict[str, float] = {}
    for kind in dict.fromkeys(n.rsplit("-", 1)[0] for n in TIMED):
        held = [read(work, n) for n in TIMED if n.startswith(f"{kind}-") and there(work, n)]
        if held:
            means[kind] = math.fsum(u["processor_seconds"] for u in held) / len(held)
            shown = {k: v for k, v in held[-1].items() if k not in {"code", "label"}}
            sys.stdout.write(f"{kind}: {means[kind]:.1f} s over {len(held)}, last {shown}\n")
    for rank, cell in RANKS.items():
        parts = {n.rsplit("-", 1)[0] for n in names_of(rank)}
        if parts <= means.keys():
            timed = sum(means[n.rsplit("-", 1)[0]] for n in names_of(rank)) / 3600.0
            hours = 1.1 * max(STORED_HOURS[rank], timed)
            sys.stdout.write(f"rank {rank} {cell}: timed {timed:.2f} h, projected {hours:.2f} h\n")
    return done


# --------------------------------------------------------------------------- tuning, and G1
TUNED = tuple(
    [f"tune-{c}-{i:02d}" for i in range(COUNTED) for c in ("F", "FP")]
    + [f"info-{c}-{i:02d}" for i in range(BASES) for c in ("F", "FP")]
)


def earlier(cell: str, purpose: int, index: int) -> Drawn:
    """A catalogue of the wrong-curve check's F or FP."""
    process = wc.CELLS[cell].process
    return catalogue(EARLIER_SEED, wc.ROW, process, "fitted", purpose, index)[0]


def make_tuning(name: str) -> dict[str, Any]:
    """The guard on an earlier catalogue with its committed base, or G1 at a committed base."""
    kind, cell, number = name.split("-")
    index = int(number)
    x = committed_x(cell, index % BASES)
    if kind == "tune":
        drawn = earlier(cell, CATALOGUE, index).before(SPLIT)
        return {"base": told(x, wc.ROW), "guard": asked(along_grid(drawn, x))}
    drawn = earlier(cell, BASE, int(committed()[f"base-{cell}-{index:02d}"]["index"]))
    return {"base": told(x, wc.ROW), "stated": stated_error(drawn, x)}


def stated_error(
    drawn: Drawn, x: Sequence[float], span: tuple[float, float] = (START, BASE_END)
) -> dict[str, Any]:
    """G1: the error of ``alpha`` that the curvature of a fit's own score states."""
    rows, steps = drawn.seen()
    scored = Scored(rows, drawn.law, steps, drawn.geometry, span)
    model, free = plain_etas(drawn.parameters, name="E0"), list(FREE["E0"])
    given = (rows, drawn.law, steps, drawn.geometry, [span])

    def slope(at: FloatArray) -> FloatArray:
        return negative_score_per_target(at, model, *given)[1][free]

    middle = np.array(x, dtype=np.float64)
    here = slope(middle)
    bent = np.array([slope(middle + FORWARD * np.eye(middle.size)[k]) - here for k in free])
    h = scored.targets * bent / FORWARD
    h = 0.5 * (h + h.T)
    place = free.index(ALPHA)
    lowest = float(np.linalg.eigvalsh(h)[0])
    error = math.sqrt(float(np.linalg.inv(h)[place, place])) if lowest > 0.0 else None
    return {
        "targets": scored.targets,
        "lowest_eigenvalue": lowest,
        "error": error,
        "nats_lost_0.3_off": None if error is None else 0.5 * (0.3 / error) ** 2,
    }


def tune(work: Path, seconds: float, only: Sequence[str] = ()) -> int:
    """Every tuning unit and, once all are there, ``tuning.json`` and its summary."""
    from rupture.pipelines.sequence_go_or_stop_judge import tuned, tuned_text  # noqa: PLC0415

    done = work_through(work, chosen(TUNED, only), make_tuning, seconds)
    if done == 0 and all(there(work, n) for n in TUNED):
        made = tuned({n: read(work, n) for n in TUNED})
        write(work / "tuning.json", {"code": code(), **made})
        sys.stdout.write(tuned_text(made))
    return done


# --------------------------------------------------------------------------- the marks
def largest_gap(new: Sequence[float], old: Sequence[float]) -> float:
    """The largest difference from numbers kept to seven digits, less what the rounding can do."""
    pairs = list(zip(new, old, strict=True))
    return max(
        max(abs(a - b) - 0.5 * 10.0 ** (math.floor(math.log10(abs(b))) - 6) if b else abs(a), 0.0)
        for a, b in pairs
    )


def like_committed(drawn: Drawn, x: Sequence[float], old: Unit) -> dict[str, Any]:
    """A unit made here against the committed plain ETAS of one catalogue."""
    unit = measured(drawn, x, wc.ROW, (0.0,), False)
    new, held = unit["at"]["0.0"], old["plain"]["limits"]["none"]["adapting"]
    gaps = {k: largest_gap(new[k], held[k]) for k in ("factors", "gain", "fitted_totals")}
    same = all(unit[k] == old[k] for k in ("events", "rows", "targets"))
    same &= (new["scale"], new["psi"]) == (held["scale"], held["psi"])
    return {
        "same_counts_and_choices": bool(same), "largest_differences": gaps,
        "passed": bool(same and max(gaps.values()) <= SAME),
    }  # fmt: skip


def earlier_results_come_back(twins: Sequence[tuple[str, int]] = Q1_TWINS) -> dict[str, Any]:
    """Q1: with the earlier seeds and bases, the earlier rows and results.

    The committed bases have seven digits, and the committed results came from all of them. A twin
    that is further off than the plan allows is made again from the base as it was fitted, if this
    machine still has it. By the amendment the mark is read on that; ``passed_as_worded`` keeps the
    answer with the committed digits.
    """
    out: dict[str, Any] = {}
    for cell, index in twins:
        was, _ = wc.make_catalogue(cell, CATALOGUE, index)
        drawn, old = earlier(cell, CATALOGUE, index), committed()[f"cat-{cell}-{index:02d}"]
        one = like_committed(drawn, committed_x(cell, index % BASES), old)
        one["same_rows"] = earlier_marks.same_rows(drawn, was)
        one["passed"] = one["passed"] and one["same_rows"]
        whole = FITTED_EARLIER / f"base-{cell}-{index % BASES:02d}.json"
        if not one["passed"] and whole.exists():
            x = json.loads(whole.read_text(encoding="utf-8"))["fits"]["E0"]["x"]
            again = like_committed(drawn, x, old)
            one["with_all_digits_of_the_base"] = again
            one["passed_with_all_digits"] = again["passed"] and one["same_rows"]
        out[f"{cell}-{index:02d}"] = one
    return {
        "twins": out,
        "passed_as_worded": all(v["passed"] for v in out.values()),
        "passed": all(v["passed"] or v.get("passed_with_all_digits", False) for v in out.values()),
    }


def alpha_is_moved_rightly() -> dict[str, Any]:
    """Q2: nothing moves at 0, the branching ratio stays, and the truth is the row's own."""
    largest, still, right, tried = 0.0, True, True, 0
    for row in ("R44", "R78"):
        law, truth = law_of(row), true_base(row).parameters
        blank = plain_etas(truth)
        fits = [to_unconstrained(truth).tolist()]
        fits += [wc.committed()[f"base-M-{row}-{slot:02d}"]["x"] for slot in range(BASES)]
        if row == wc.ROW:
            fits += [committed_x(cell, slot) for cell in ("F", "FP") for slot in range(BASES)]
        for x in fits:
            same = moved(x, 0.0, law)
            still &= same.tobytes() == np.array(x).tobytes()
            still &= model_at(blank, same) == model_at(blank, x)
            right &= abs(told(x, row)["alpha_true"] - ROWS[row].alpha) <= KEEPS
            ratios = [
                branching_ratio(model_at(blank, v).parameters, law.probabilities(), law.delta_m)
                for v in (x, *(moved(x, delta, law) for delta in GRID))
            ]
            right &= all(moved(x, g, law)[ALPHA] == x[ALPHA] + g for g in GRID)
            largest = max(largest, *(abs(r - ratios[0]) for r in ratios))
            tried += 1
    return {
        "bases": tried, "nothing_moves_at_0": bool(still), "alpha_is_the_rows": bool(right),
        "largest_change_of_the_branching_ratio": largest,
        "passed": bool(still and right and largest <= KEEPS),
    }  # fmt: skip


def before_the_split(drawn: Drawn, x: Sequence[float], spans: Spans) -> dict[str, Any]:
    """What the function that makes a unit works out from the fitted span: the guard, the repaired
    base, and what the device fits and chooses."""
    made = measured(drawn, x, wc.ROW, (0.0,), True, spans)
    repaired = moved(x, made["guard"]["repaired"], drawn.law).tolist()
    arms = {
        name: {k: a[k] for k in ("factors", "scale", "psi", "fitted_totals")}
        for name, a in made["at"].items()
    }
    return {"guard": made["guard"], "repaired_base": repaired, "arms": arms}


def guard_reads_no_later_row(catalogues: int = Q3_CATALOGUES) -> dict[str, Any]:
    """Q3, on small catalogues of the earlier marks, with the earlier seed."""
    spans, rng = earlier_marks.OWN, np.random.default_rng([*earlier_marks.SEED, 9100])
    changed_bits = uncut = compared = late = sequences = 0
    for index in range(catalogues):
        drawn = earlier_marks.own_rows_case(index)
        late += int(np.sum(drawn.days >= spans.split))
        x = moved(to_unconstrained(drawn.parameters), 0.15, drawn.law).tolist()
        whole = before_the_split(drawn, x, spans)
        sequences += whole["guard"]["sequences"]
        for other in (without(drawn, spans.split), changed(drawn, spans.split, rng)):
            compared += 1
            changed_bits += before_the_split(other, x, spans) != whole
        on_all_rows = [o.fitted for o in wc.followed(drawn, bases_at(drawn, x, GRID), spans)]
        uncut += asked(on_all_rows) != whole["guard"]
    return {
        "compared": compared, "changed": changed_bits, "differ_from_uncut_rows": uncut,
        "rows_from_the_split_on": late, "fitted_sequences": sequences,
        "passed": bool(changed_bits == uncut == 0 and min(compared, late, sequences) > 0),
    }  # fmt: skip


def marks(work: Path) -> int:
    """Q1 to Q3. It prints pass or fail, counts and the largest differences."""
    made = {
        "Q2": alpha_is_moved_rightly(),
        "Q3": guard_reads_no_later_row(),
        "Q1": earlier_results_come_back(),
    }
    work.mkdir(parents=True, exist_ok=True)
    write(work / "marks.json", {"code": code(), **made})
    for name in sorted(made):
        said = "passed" if made[name]["passed"] else "FAILED"
        sys.stdout.write(f"{name} {said} {json.dumps(made[name])}\n")
    return 0 if all(m["passed"] for m in made.values()) else 1


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="The sequence measurement, go or stop, SYNTHETIC")
    parser.add_argument("what", choices=("run", "time", "tune", "marks"))
    parser.add_argument("--work", type=Path, default=WORK)
    parser.add_argument("--seconds", type=float, default=270.0)
    parser.add_argument("--only", nargs="*", default=(), help="globs, for time and tune")
    given = parser.parse_args(argv)
    try:
        with wc.sigterm_raises():
            if given.what == "run":
                if given.only:
                    msg = "the judged units are made in their order, not picked"
                    raise RefusedError(msg)
                return run(given.work, given.seconds)
            if given.what == "marks":
                return marks(given.work)
            doing = timing if given.what == "time" else tune
            return doing(given.work / given.what, given.seconds, given.only)
    except RefusedError as refused:
        sys.stderr.write(f"refused: {refused}\n")
        return 2


if __name__ == "__main__":
    sys.exit(main())

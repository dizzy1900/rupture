"""Would the sequence measurement mislead? **SYNTHETIC catalogues only** (ADR-0106).

``experiments/_sequence-measurement/plan.md`` declared the worlds, seeds, sizes, marks and the
stopping rule before this code; the constants repeat it::

    python -m rupture.pipelines.sequence_check marks --work DIR       # the marks on the code
    python -m rupture.pipelines.sequence_check run --work DIR --seconds 540
    python -m rupture.pipelines.sequence_check combine --work DIR --out FILE

``run`` exits 3 while units remain and 4 at the ceiling. A finished unit is not made again, and one
made by other code is refused. No gain is printed before ``combine``.
"""

from __future__ import annotations

import argparse
import functools
import json
import math
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from rupture.domain.common import sha256_hex
from rupture.pipelines.recorded_event_fit import FREE, Scored, climb
from rupture.pipelines.sequence_worlds import (
    WORLDS,
    Drawn,
    Planted,
    TooManyEventsError,
    california,
    draw,
    law_of,
    parameters_of,
)
from rupture.scoring.recorded_event.gradient import model_at, to_unconstrained
from rupture.scoring.recorded_event.kernels import branching_ratio, omori_cdf
from rupture.scoring.recorded_event.model import IntensityModel, recorded_event_etas_i
from rupture.scoring.recorded_event.score import _code_digest
from rupture.scoring.recorded_event.sequences import (
    Adaptation,
    Track,
    apply,
    fit_adaptation,
    follow,
    highest_multiplier,
)

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]
Unit = Mapping[str, Any]

# Declared in the plan and in amendment-sizes.md before the first counted run. Do not edit after it.
SEED = 20270401
ROW_NUMBER = {"R44": 1, "R78": 3}
WORLD_NUMBER = {"M": 0, "E": 1, "B": 2, "C": 3, "P": 4, "W": 5}
CATALOGUE, BASE = 0, 1
BACKGROUND_A_DAY = {"R44": 0.8, "R78": 1.15}
"""Set on counts of sequences in debugging draws (index 900 and up): a mean near 89 in 17 years."""
START, SPLIT, END = 1000.0, 4287.0, 7209.0
BASE_END = 2600.0
IN_FITTED, IN_SCORED, CLEAR_OF_END = 6.9, 7.3, 60.0
BASES = 7
COUNTED, CONTROLS, DESCRIBED = 21, 8, 8
DEBUG = 900
LEAST = 16
LIMITS: Mapping[str, float | None] = {"none": None, "0.98": 0.98}
CEILING_HOURS, KEPT_BACK_HOURS = 4.0, 0.5
SMALLEST_EXPECTED = 0.009
RESAMPLES = 10_000
MOST_AT_ONCE, FEW_AT_ONCE, MOST_BASES_OVER = 0.20, 0.10, 1
FIXED = Adaptation(psi=0.1)
FIRST = (("M", "R44"), ("M", "R78"), ("E", "R44"), ("E", "R78"), ("P", "R44"))
THEN = (("B", "R78"), ("B", "R44"))
LAST = (("P", "R78"), ("W", "R78"))
NOTHING_TO_FIND = tuple(f"{w}-{r}" for w, r in (*FIRST[:4], *THEN))
EFFECT = "P-R44"
FILE = Path(__file__)


# --------------------------------------------------------------------------- drawing and fitting
def make_catalogue(world: str, row: str, purpose: int, index: int) -> tuple[Drawn, int]:
    """A catalogue of the plan, and how many draws before it had too many events."""
    end = BASE_END
    planted: tuple[Planted, ...] = (Planted(IN_FITTED, START, BASE_END - CLEAR_OF_END),)
    if purpose == CATALOGUE:
        end = END
        planted = (
            Planted(IN_FITTED, START, SPLIT - CLEAR_OF_END),
            Planted(IN_SCORED, SPLIT, END - CLEAR_OF_END),
        )
    for again in range(100):
        seed = [SEED, ROW_NUMBER[row], WORLD_NUMBER[world], purpose, index + 100 * again]
        try:
            drawn = draw(
                np.random.default_rng(seed),
                row,
                WORLDS[world],
                geometry=california(),
                background_a_day=BACKGROUND_A_DAY[row],
                end=end,
                planted=() if world == "C" else planted,
            )
        except TooManyEventsError:
            continue
        return drawn, again
    msg = f"{world}-{row}: a hundred draws had too many events"
    raise RuntimeError(msg)


def true_base(row: str) -> IntensityModel:
    return recorded_event_etas_i(
        parameters_of(row, BACKGROUND_A_DAY[row], california().area_km2()), name="E1"
    )


def fit_base(world: str, row: str, index: int) -> dict[str, Any]:
    """E1's nine parameters on a catalogue of their own, from the truth. A fit that fails is
    replaced by the next index that no base uses, and counted."""
    base = true_base(row)
    failures: list[str] = []
    for replaced in range(6):
        drawn, _ = make_catalogue(world, row, BASE, index + BASES * replaced)
        rows, steps = drawn.seen()
        scored = Scored(rows, drawn.law, steps, drawn.geometry, (START, BASE_END))
        made = climb(base, to_unconstrained(base.parameters), scored, FREE["E1"])
        if made["failure"] is None:
            return {
                "x": made["x"],
                "targets": scored.targets,
                "passes": made["evaluations"],
                "on_the_box": made["on_the_box"],
                "replaced": failures,
                **summary(model_at(base, made["x"]), row),
            }
        failures.append(str(made["failure"]))
    msg = f"base {world}-{row}-{index}: {failures}"
    raise RuntimeError(msg)


def summary(base: IntensityModel, row: str) -> dict[str, Any]:
    p, law = base.parameters, law_of(row)
    whole = branching_ratio(p, law.probabilities(), law.delta_m)
    return {
        "alpha": p.alpha,
        "alpha_true": true_base(row).parameters.alpha,
        "tau_days": p.tau,
        "branching": whole,
        "branching_within_rows": whole * float(omori_cdf(p, BASE_END)),
        "d_km2": p.d,
        "gamma": p.gamma,
        "rho": p.rho,
    }


# --------------------------------------------------------------------------- one catalogue
def split(tracks: Sequence[Track]) -> tuple[list[Track], list[Track]]:
    """What the factors are fitted on, and what is scored."""
    return (
        [t for t in tracks if t.sequence.opens >= START and t.sequence.closes <= SPLIT],
        [t for t in tracks if t.sequence.opens > SPLIT and t.sequence.closes <= END],
    )


def measured(world: str, row: str, index: int, base: IntensityModel) -> dict[str, Any]:
    """The whole measurement on one catalogue, for each limit."""
    drawn, again = make_catalogue(world, row, CATALOGUE, index)
    rows, steps = drawn.seen()
    made = follow(base, rows, drawn.law, steps, drawn.geometry, (START, END)).tracks
    fitted, scored = split(made)
    planted = drawn.planted_rows[-1] if drawn.planted_rows else -1
    out: dict[str, Any] = {
        "events": drawn.events,
        "rows": len(rows),
        "drawn_again": again,
        "fitted_sequences": len(fitted),
        "targets": [t.targets for t in scored],
        "quiet_targets": [int(np.sum(t.target_scored & (t.target_level == 0))) for t in scored],
        "first_magnitude": [round(2.5 + 0.1 * t.sequence.bin_index, 1) for t in scored],
        "is_planted": [t.sequence.row == planted for t in scored],
        "limits": {},
    }
    for name, limit in LIMITS.items():
        highest = None if limit is None else highest_multiplier(base, drawn.law, limit, BASE_END)
        a = fit_adaptation(fitted, highest)
        gains = [apply(t, a) for t in scored]
        out["limits"][name] = {
            "factors": list(a.factors),
            "scale": a.scale,
            "psi": a.psi,
            "highest": highest,
            "gain": [float(g.gain[0]) for g in gains],
            "quiet": [float(g.quiet[0]) for g in gains],
            "in_time": [float(g.in_time[0]) for g in gains],
            "held": [float(g.held[0]) for g in gains],
        }
    if world == "C":
        out["control"] = [control(t) for t in made]
    return out


def control(track: Track) -> dict[str, float]:
    """K6: targets, their expected number, and ``D_s`` at fixed ``psi``, with the truth as base."""
    on = track.scored
    return {
        "targets": track.targets,
        "expected": float(np.sum(track.exposure[on]) + np.sum(track.ground[on])),
        "gain": float(apply(track, FIXED).gain[0]),
    }


# --------------------------------------------------------------------------- units on disk
@functools.cache
def code() -> str:
    names = (FILE.name, "sequence_worlds.py", "gate_chain.py", "recorded_event_fit.py")
    texts = [FILE.with_name(n).read_bytes() for n in names]
    return sha256_hex(_code_digest().encode() + b"".join(texts))


def there(work: Path, name: str) -> bool:
    return (work / f"{name}.json").exists()


def read(work: Path, name: str) -> dict[str, Any]:
    unit: dict[str, Any] = json.loads((work / f"{name}.json").read_text(encoding="utf-8"))
    if unit["code"] != code():
        msg = f"{name} was made by other code: move it away and run it again"
        raise RuntimeError(msg)
    return unit


def base_for(work: Path, world: str, row: str, index: int) -> IntensityModel:
    """The base a catalogue is judged with: fitted on other rows. C's is the truth."""
    if world == "C":
        return true_base(row)
    of = "M" if world == "W" else world
    number = index if index >= DEBUG else index % BASES
    return model_at(true_base(row), read(work, f"base-{of}-{row}-{number:02d}")["x"])


def mean_base(work: Path, world: str, row: str) -> IntensityModel:
    x = np.array([read(work, f"base-{world}-{row}-{k:02d}")["x"] for k in range(BASES)])
    return model_at(true_base(row), x.mean(axis=0))


def make(name: str, work: Path) -> dict[str, Any]:
    kind, world, row, number = name.split("-")
    index = int(number)
    if kind == "base":
        return fit_base(world, row, index)
    base = mean_base(work, world, row) if kind == "mean" else base_for(work, world, row, index)
    return measured(world, row, index, base)


def together(cells: Sequence[tuple[str, str]], many: int, *, controls: int = 0) -> list[str]:
    """Units by index, not by cell, so that a stop leaves the cells equal."""
    out: list[str] = []
    for i in range(many):
        if i < BASES:
            out += [f"base-{w}-{r}-{i:02d}" for w, r in cells if w != "W"]
        out += [f"cat-{w}-{r}-{i:02d}" for w, r in cells]
        if i < controls:
            out.append(f"cat-C-R44-{i:02d}")
    return out


def queue(work: Path) -> list[str]:
    """Every unit in the declared order."""
    units = together(FIRST, COUNTED, controls=CONTROLS) + together(THEN, COUNTED)
    if all(there(work, u) for u in units):
        units += [f"mean-{c}-{i:02d}" for c in comparable_cells(work) for i in range(COUNTED)]
        units += together(LAST, DESCRIBED)
    return units


def comparable_cells(work: Path) -> list[str]:
    """Cells that § 5 asks to be run again with their mean base."""
    limits = judge(work, mean=False)["limits"]
    return [
        c
        for c in NOTHING_TO_FIND
        if any(limits[n]["cells"][c]["verdict"] == "comparable" for n in LIMITS)
    ]


def spent_hours(work: Path) -> float:
    units = [p for k in ("base", "cat", "mean") for p in work.glob(f"{k}-*.json")]
    return sum(float(json.loads(p.read_text())["processor_seconds"]) for p in units) / 3600.0


def write(path: Path, unit: Unit) -> None:
    temporary = path.with_suffix(".part")
    temporary.write_text(json.dumps(unit, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def run(work: Path, seconds: float, only: Sequence[str] = ()) -> int:
    """What is not there yet, one after the other. No result is shown."""
    work.mkdir(parents=True, exist_ok=True)
    began, spent = time.monotonic(), spent_hours(work)
    while True:
        left = [u for u in (only or queue(work)) if not there(work, u)]
        if not left:
            return 0
        name = left[0]
        ceiling = CEILING_HOURS - (0.0 if name.startswith("mean") else KEPT_BACK_HOURS)
        if spent >= ceiling:
            sys.stderr.write(f"{spent:.2f} processor hours are spent: the ceiling is reached\n")
            return 4
        if time.monotonic() - began > seconds:
            sys.stderr.write(f"{len(left)} units remain, {spent:.2f} hours spent\n")
            return 3
        start = time.process_time()
        unit = make(name, work)
        used = time.process_time() - start
        stated = {"label": "SYNTHETIC", "code": code(), "processor_seconds": round(used, 1)}
        write(work / f"{name}.json", unit | stated)
        spent += used / 3600.0
        sys.stdout.write(f"{name} {used:.0f} s\n")
        sys.stdout.flush()


# --------------------------------------------------------------------------- judging
def cell(work: Path, name: str, limit: str, kind: str = "cat") -> dict[str, Any] | None:
    """A cell's gain with its two-stage interval, by the plan's section 5."""
    numbers = [i for i in range(COUNTED) if there(work, f"{kind}-{name}-{i:02d}")]
    if not numbers:
        return None
    units = [read(work, f"{kind}-{name}-{i:02d}") for i in numbers]
    of = [u["limits"][limit] for u in units]
    gain = np.array([math.fsum(u["gain"]) for u in of])
    targets = np.array([sum(u["targets"]) for u in units], dtype=np.float64)
    # With a mean base every catalogue shares the one base, and nothing is left to draw first.
    index = np.array(numbers, dtype=np.int64)
    group = index % BASES if kind == "cat" else index
    each = gain / targets
    return {
        "catalogues": len(units),
        "sequences": sum(len(u["targets"]) for u in units),
        "scored_targets": int(targets.sum()),
        "gain": float(gain.sum() / targets.sum()),
        "interval_95": two_stage(gain, targets, group),
        "spread_between_catalogues": float(np.std(each, ddof=1)) if len(units) > 1 else None,
        "by_catalogue": each.tolist(),
        "by_base": {
            str(b): float(gain[group == b].sum() / targets[group == b].sum())
            for b in np.unique(group).tolist()
        },
        "psi": [o["psi"] for o in of],
        "scale": [o["scale"] for o in of],
        "held_share": float(
            sum(np.dot(o["held"], u["targets"]) for o, u in zip(of, units, strict=True))
            / targets.sum()
        ),
        "in_time": float(sum(math.fsum(o["in_time"]) for o in of) / targets.sum()),
        "first_event_under_6": part(units, of, lambda u: [m < 5.95 for m in u["first_magnitude"]]),
        "planted": part(units, of, lambda u: list(u["is_planted"])),
        "without_planted": part(units, of, lambda u: [not k for k in u["is_planted"]]),
        "level_at_reference": part(
            units, of, lambda u: [True] * len(u["targets"]), "quiet", "quiet_targets"
        ),
    }


def part(
    units: Sequence[Unit],
    of: Sequence[Unit],
    keep: Callable[[Unit], Sequence[bool]],
    gain: str = "gain",
    targets: str = "targets",
) -> dict[str, Any]:
    """The gain of some sequences, or of some of their time, for each target there."""
    kept = [np.asarray(keep(u), dtype=bool) for u in units]
    total = sum(float(np.asarray(o[gain])[k].sum()) for o, k in zip(of, kept, strict=True))
    n = sum(int(np.asarray(u[targets])[k].sum()) for u, k in zip(units, kept, strict=True))
    return {"gain": total / n if n else None, "targets": n}


def two_stage(gain: FloatArray, targets: FloatArray, group: IntArray) -> list[float]:
    """Bases drawn first, then catalogues within each base drawn."""
    rng = np.random.default_rng([SEED, 9])
    order = np.argsort(group, kind="stable")
    _, first, size = np.unique(group[order], return_index=True, return_counts=True)
    drawn = rng.integers(size.size, size=(RESAMPLES, size.size, 1))
    slot = np.arange(size.max())
    within = np.floor(rng.random((RESAMPLES, size.size, slot.size)) * size[drawn]).astype(np.int64)
    picks, used = order[first[drawn] + within], slot < size[drawn]
    total = np.sum(gain[picks] * used, axis=(1, 2)) / np.sum(targets[picks] * used, axis=(1, 2))
    return [float(v) for v in np.percentile(total, [2.5, 97.5])]


def share_at(made: Unit, bar: float) -> float:
    return float(np.mean(np.asarray(made["by_catalogue"]) >= 2.0 * bar))


def verdict_of(made: Unit, bar: float) -> str:
    if made["catalogues"] < LEAST:
        return "not run far enough"
    alone = share_at(made, bar)
    if made["gain"] >= bar or alone > MOST_AT_ONCE:
        return "comparable"
    over = sum(v >= bar for v in made["by_base"].values())
    if made["interval_95"][1] < bar and over <= MOST_BASES_OVER and alone <= FEW_AT_ONCE:
        return "clearly smaller"
    return "not settled"


def judge(work: Path, *, mean: bool = True) -> dict[str, Any]:
    """The plan's section 5, for each choice of limit."""
    out: dict[str, Any] = {"limits": {}}
    for limit in LIMITS:
        effect = cell(work, EFFECT, limit)
        found = effect is not None and effect["interval_95"][0] > 0.0
        bar = min(0.5 * SMALLEST_EXPECTED, 0.5 * effect["gain"]) if effect and found else None
        cells: dict[str, Any] = {} if effect is None else {EFFECT: effect}
        for name in NOTHING_TO_FIND:
            made = cell(work, name, limit)
            if made is None:
                continue
            made["verdict"] = "T is not defined"
            if bar is not None:
                made |= {"verdict": verdict_of(made, bar), "share_at_2T": share_at(made, bar)}
                again = cell(work, name, limit, "mean") if mean else None
                if again is not None and again["catalogues"] == made["catalogues"]:
                    again |= {"share_at_2T": share_at(again, bar)}
                    again["verdict"] = verdict_with_one_base(again, bar)
                    made["with_mean_base"] = again
                    if (made["verdict"], again["verdict"]) == ("comparable", "clearly smaller"):
                        made["verdict"] = "not settled (precision of the base)"
            cells[name] = made
        for w, r in LAST:
            described = cell(work, f"{w}-{r}", limit)
            if described is not None:
                cells[f"{w}-{r}"] = described | {"verdict": "described"}
        out["limits"][limit] = {"T": bar, "cells": cells, "outcome": outcome(cells, bar)}
    return out


def verdict_with_one_base(made: Unit, bar: float) -> str:
    """With one base there is no count of bases over the bar to make."""
    return verdict_of({**made, "by_base": {}}, bar)


def outcome(cells: Unit, bar: float | None) -> str:
    verdicts = {n: cells[n]["verdict"] for n in NOTHING_TO_FIND if n in cells}
    if bar is None:
        return "not settled: the device does not find the published effect"
    if "comparable" in verdicts.values():
        return "must not be made in this form"
    done = len(verdicts) == len(NOTHING_TO_FIND) and set(verdicts.values()) == {"clearly smaller"}
    lower = cells[EFFECT]["interval_95"][0]
    if done and all(lower > cells[n]["interval_95"][1] for n in verdicts if n.endswith("R44")):
        return "may be put to the owner"
    return "not settled"


def controls(work: Path) -> dict[str, Any]:
    """K6, on world C."""
    names = [f"cat-C-R44-{i:02d}" for i in range(CONTROLS)]
    names = [name for name in names if there(work, name)]
    if len(names) < 2:
        return {"catalogues": len(names), "passed": False}
    units = [read(work, name)["control"] for name in names]
    n = np.array([sum(s["targets"] for s in u) for u in units], dtype=np.float64)
    e = np.array([math.fsum(s["expected"] for s in u) for u in units])
    ratio = float(e.sum() / n.sum())
    error = float(np.std(e - ratio * n, ddof=1) * math.sqrt(n.size) / n.sum())
    d = np.array([s["gain"] for u in units for s in u])
    grown, root = np.exp(d), math.sqrt(d.size)
    z_grown = float((grown.mean() - 1.0) / (np.std(grown, ddof=1) / root))
    z_gain = float(d.mean() / (np.std(d, ddof=1) / root))
    sound = abs(ratio - 1.0) <= 3.0 * error and abs(z_grown) <= 4.0 and z_gain <= 3.0
    return {
        "catalogues": len(units),
        "sequences": int(d.size),
        "expected_over_observed": ratio,
        "standard_error": error,
        "mean_of_exp_gain": float(grown.mean()),
        "z_of_exp_gain": z_grown,
        "mean_gain": float(d.mean()),
        "z_of_gain": z_gain,
        "passed": bool(len(units) == CONTROLS and sound),
    }


def combine(work: Path) -> dict[str, Any]:
    dropped = {"code", "label", "control"}
    units = {
        p.stem: {k: v for k, v in read(work, p.stem).items() if k not in dropped}
        for kind in ("base", "cat", "mean")
        for p in sorted(work.glob(f"{kind}-*.json"))
    }
    marks = json.loads((work / "marks.json").read_text()) if there(work, "marks") else {}
    return {
        "label": "SYNTHETIC. No earthquake row was read, fitted or scored.",
        "plan": "experiments/_sequence-measurement/plan.md",
        "code": code(),
        "processor_hours": spent_hours(work),
        "marks": marks | {"K6": controls(work)},
        **judge(work),
        "units": units,
    }


def rounded(value: Any) -> Any:
    """Seven significant digits: more than any published figure uses."""
    if isinstance(value, float):
        return float(f"{value:.7g}")
    if isinstance(value, dict):
        return {k: rounded(v) for k, v in value.items()}
    return [rounded(v) for v in value] if isinstance(value, list) else value


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="The sequence measurement on SYNTHETIC worlds")
    parser.add_argument("what", choices=("marks", "run", "combine"))
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=540.0)
    parser.add_argument("--only", nargs="*", default=())
    parser.add_argument("--out", type=Path)
    given = parser.parse_args(argv)
    if given.what == "run":
        return run(given.work, given.seconds, given.only)
    if given.what == "marks":
        from rupture.pipelines.sequence_marks import all_marks  # noqa: PLC0415 - it imports this

        given.work.mkdir(parents=True, exist_ok=True)
        write(given.work / "marks.json", all_marks())
        return 0
    text = json.dumps(rounded(combine(given.work)), allow_nan=False) + "\n"
    if given.out is None:
        sys.stdout.write(text)
    else:
        given.out.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

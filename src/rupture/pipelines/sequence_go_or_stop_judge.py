"""The words of the go-or-stop check, mechanically (proposed ADR-0114). **SYNTHETIC only.**

Sections 3, 5 and 6 of ``experiments/_sequence-go-or-stop/plan.md``, written before any counted
unit::

    python -m rupture.pipelines.sequence_go_or_stop_judge combine --out FILE --q4 passed \
        --v1 fails --v1-reason "..." --v2 fails --v2-reason "..."

It works on the units as they go into the file, to seven significant digits, so that every judged
number can be worked out again from the file alone. It refuses while a unit of
:data:`~.sequence_go_or_stop.RANKS_RUN` is missing, or if the marks were made by other code.
``--stopped`` says that the ceiling ended the run, and is refused if the hours on disk do not reach
it: then an unfinished rank judges nothing. Conditions 1 and 2 of V are decided by a person, who
has to give a reason; this module only carries them into the table.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy.stats import chi2

from rupture.domain.common import sha256_hex
from rupture.pipelines import sequence_go_or_stop as gs
from rupture.pipelines import sequence_wrong_curve as wc
from rupture.pipelines.sequence_check import (
    BASES,
    COUNTED,
    LEAST,
    SEED,
    rounded,
    share_at,
    there,
    verdict_of,
)
from rupture.pipelines.sequence_wrong_curve import TIE
from rupture.pipelines.sequence_wrong_curve_judge import (
    BAR,
    COMPARABLE,
    SMALLER,
    UNSETTLED,
    Column,
    judged,
    picks_of,
)

Unit = Mapping[str, Any]
Units = Mapping[str, Unit]
BoolArray = npt.NDArray[np.bool_]

LINE = 0.0045
"""Of condition 3 of V."""
V_FOUND, V_OTHER = 17, 2
FALSE_STOPS, MISSES, THROUGH = 4, 2, 2
"""The most at which G2 works, in 21."""
MANY_STOPS, MANY_MISSES = 9, 6
"""From here on it fails."""
THRESHOLDS, AT_TUNING = (0.05, 0.10, 0.15, 0.20, 0.25), 2
ERRORS = (0.1, 0.2, 0.3)
LEAST_CHANCE = 0.1
TUNING_SEEDS = {"F": (SEED, 21), "FP": (SEED, 22)}
"""Of the resampling. They draw no catalogue. The two cells share no catalogue and no base."""

FOUND, NOT_FOUND, FEW = "found", "not found", "not run far enough"
WORKS, FAILS, MET, ABSENT = "works", "fails", "met", "not judged"
GO_ON, STOP, CANNOT_TELL = "go on", "stop", "cannot tell"
DECIDED = (MET, FAILS, "not decided")
NO_ERROR = "no error up to 0.3 was found to mislead on plain ETAS"
ROWS = {
    1: "STOP: condition 1, 2 or 3 of V fails",
    2: "STOP: the tool is not honest enough, or too weak",
    3: "STOP: a real run could not show, or repair, an alpha that is too high",
    4: "GO",
    5: "not settled; the recommendation is STOP, with the one thing that would reopen it",
}
SLOW_TEST = "tests/unit/recorded_event/test_go_or_stop_slow.py"
SLOW_FILES = (SLOW_TEST, "tests/unit/recorded_event/slow_go_or_stop.py")


# --------------------------------------------------------------------------- the guard's answers
@dataclass(frozen=True, slots=True)
class Reading:
    """What G2 has of one run: ``d``, the base's own error, and how many sequences it read."""

    d: float
    epsilon: float
    sequences: int
    slot: int

    def says(self, t: float) -> str:
        if self.sequences < gs.LEAST_SEQUENCES:
            return CANNOT_TELL
        return STOP if -self.d > t + TIE else GO_ON

    def misses(self, t: float, error: float) -> bool:
        """Whether a base ``error`` above the *truth* would have been let through."""
        enough = self.sequences >= gs.LEAST_SEQUENCES
        return enough and self.d + self.epsilon >= error - t - TIE


def reading_of(unit: Unit, slot: int) -> Reading:
    guard = unit["guard"]
    return Reading(guard["d"], unit["base"]["epsilon"], guard["sequences"], slot)


def told_by_guard(readings: Sequence[Reading], t: float) -> dict[str, Any]:
    """Counts of one cell, whole and by base. A stop is false where the base is an honest one."""

    def count(what: Callable[[Reading], bool]) -> dict[str, Any]:
        slots = sorted({r.slot for r in readings})
        by = {str(s): sum(what(r) for r in readings if r.slot == s) for s in slots}
        return {"runs": sum(by.values()), "by_base": by}

    def missed(error: float) -> dict[str, Any]:
        return count(lambda r: r.misses(t, error))

    d = [r.d for r in readings]
    return {
        "catalogues": len(readings),
        "d": d,
        "epsilon": [r.epsilon for r in readings],
        "mean_d": float(np.mean(d)) if d else None,
        "spread_of_d": float(np.std(d, ddof=1)) if len(d) > 1 else None,
        "at_an_end": sum(abs(v) >= gs.GRID[-1] for v in d),
        "cannot_tell": sum(r.says(t) == CANNOT_TELL for r in readings),
        "stopped": count(lambda r: r.says(t) != GO_ON),
        "let_through": count(lambda r: r.says(t) == GO_ON),
        "missed_at": {gs.key(e): missed(e) for e in ERRORS},
    }


# --------------------------------------------------------------------------- the rules, one by one
def bar_of(effect: float | None) -> float | None:
    """T: 0.0045, or half of FP's gain if that is smaller. None without a gain above 0."""
    return None if effect is None or effect <= 0.0 else min(BAR, 0.5 * effect)


def found_word(made: Unit, bar: float | None) -> str:
    """Whether an effect is found. At or below 0 needs no T."""
    low = made["interval_95"][0]
    if made["catalogues"] < LEAST:
        return FEW
    if low <= 0.0:
        return NOT_FOUND
    return FOUND if bar is not None and low >= bar else UNSETTLED


def misleading_from(verdicts: Mapping[float, str]) -> float | None:
    """``E*``: the smallest error above 0 that is comparable, as is every larger one tried."""
    up = sorted(e for e in verdicts if e > 0.0)
    for e in up:
        if all(verdicts[k] == COMPARABLE for k in up if k >= e):
            return e
    return None


def g2_word(
    cells: Mapping[str, Unit | None],
    t: float,
    e_star: float | None,
    *,
    alive: bool = True,
    downward: bool = False,
) -> str:
    """``cells`` are F and FP in R44 and the off-path one, as :func:`told_by_guard` tells them.

    A catalogue that is not there counts against "works" and not for "fails". ``downward`` says that
    an ``alpha`` too low was comparable: then one side is not enough.
    """
    if not alive:
        return FAILS
    if downward:
        return UNSETTLED
    error = e_star if e_star is not None else ERRORS[-1]
    if t >= error - TIE:
        return FAILS
    works, judged_all = True, True
    for name in ("FR44", "FPR44"):
        of = cells.get(name)
        if of is None or of["catalogues"] < LEAST:
            works = judged_all = False
            continue
        stops, misses = of["stopped"]["runs"], of["missed_at"][gs.key(error)]["runs"]
        if stops >= MANY_STOPS or misses >= MANY_MISSES:
            return FAILS
        gone = COUNTED - of["catalogues"]
        works &= stops + gone <= FALSE_STOPS and misses + gone <= MISSES
    off = cells.get("OFF44")
    if off is None or off["catalogues"] < LEAST:
        works = False
    else:
        works &= off["let_through"]["runs"] + COUNTED - off["catalogues"] <= THROUGH
    if works:
        return WORKS
    return UNSETTLED if judged_all else ABSENT


def g3_word(verdicts: Mapping[str, str], found: str, kept: float | None) -> str:
    """After repair: the three cells with nothing to find, FP, and the share of its gain kept."""
    three = [verdicts.get(c, ABSENT) for c in ("FR44", "FR78", "OFF44")]
    if COMPARABLE in three or found == NOT_FOUND:
        return FAILS
    if set(three) == {SMALLER} and found == FOUND and kept is not None and kept >= 0.5:
        return WORKS
    return UNSETTLED


def one_catalogue_can_tell(at_the_line: Mapping[str, tuple[int, int] | None]) -> str:
    """Condition 3 of V. For each cell: catalogues at or above the line, and catalogues there."""
    words = []
    for name in ("FPR44", "FR44", "OFF44"):
        of = at_the_line.get(name)
        if of is None or of[1] < LEAST:
            words.append(UNSETTLED)
            continue
        over, gone = of[0], COUNTED - of[1]
        if name == "FPR44":
            good, bad = over >= V_FOUND, over + gone < V_FOUND
        else:
            good, bad = over + gone <= V_OTHER, over > V_OTHER
        words.append(MET if good else FAILS if bad else UNSETTLED)
    return FAILS if FAILS in words else MET if set(words) == {MET} else UNSETTLED


@dataclass(frozen=True, slots=True)
class Findings:
    """Everything the decision table reads."""

    v: tuple[str, str, str]
    nothing: Mapping[str, str]
    """The verdicts of F in both exponents and of H, at no error."""
    effect: Mapping[str, str]
    """Whether FP in both exponents and HP are found."""
    g2: str
    g3: str
    e_star: float | None
    marks: bool


def rows_of(f: Findings) -> list[int]:
    """Every row that applies. Row 5 stands beside row 1 where the simulations settle nothing
    either, and alone where no other row applies."""
    nothing = [f.nothing.get(c, ABSENT) for c in ("FR44", "FR78", "HR44")]
    effect = [f.effect.get(c, ABSENT) for c in ("FPR44", "FPR78", "HPR44")]
    sound = (
        set(nothing) == {SMALLER} and set(effect) == {FOUND} and WORKS in {f.g2, f.g3} and f.marks
    )
    rows = []
    if FAILS in f.v:
        rows.append(1)
    if COMPARABLE in nothing or NOT_FOUND in effect:
        rows.append(2)
    if f.g2 == f.g3 == FAILS and f.e_star is not None:
        rows.append(3)
    if set(f.v) == {MET} and sound:
        rows.append(4)
    if not rows or (rows == [1] and not sound):
        rows.append(5)
    return rows


def outcome_of(f: Findings) -> dict[str, Any]:
    rows = rows_of(f)
    said = "GO" if 4 in rows else "STOP" if rows[0] < 4 else "not settled"
    wanted = {
        **{f"condition {k} of V": (word, MET) for k, word in enumerate(f.v, start=1)},
        **{c: (f.nothing.get(c, ABSENT), SMALLER) for c in ("FR44", "FR78", "HR44")},
        **{c: (f.effect.get(c, ABSENT), FOUND) for c in ("FPR44", "FPR78", "HPR44")},
    }
    open_ = {k: word for k, (word, good) in wanted.items() if word != good}
    if WORKS not in {f.g2, f.g3}:
        open_ |= {"G2": f.g2, "G3": f.g3}
    if not f.marks:
        open_["marks"] = "failed or not run"
    return {
        "outcome": said,
        "recommendation": "GO" if said == "GO" else "STOP",
        "rows": {str(r): ROWS[r] for r in rows},
        "stands_between_this_and_GO": open_,
    }


# --------------------------------------------------------------------------- reading the units
def state(units: Units, rank: int) -> str:
    """Whether a rank was run whole. A catalogue whose slot is empty is not waited for."""
    for name in gs.names_of(rank):
        waits = gs.base_unit(name)
        if name not in units and not (waits and units.get(waits, {}).get("empty")):
            return "unfinished"
    return "whole"


def held_of(units: Units, cell: str) -> list[tuple[int, Unit]]:
    names = ((i, f"cat-{cell}-{i:02d}") for i in range(gs.CELLS[cell].many))
    return [(i, units[name]) for i, name in names if name in units]


def at_error(units: Units, cell: str, delta: float | None) -> Column:
    """The gain of a cell with ``alpha`` moved by ``delta``, or, for None, with the repaired
    base."""
    held = held_of(units, cell)

    def nats(u: Unit) -> float:
        of = u["guard"]["repaired"] if delta is None else delta
        return math.fsum(u["at"][gs.key(of)]["gain"])

    return Column(
        tuple(i for i, _ in held),
        np.array([nats(u) for _, u in held], dtype=np.float64),
        np.array([sum(u["targets"]) for _, u in held], dtype=np.float64),
        np.array([gs.slot_of(cell, i) for i, _ in held], dtype=np.int64),
    )


def gain_of(units: Units, cell: str, delta: float | None) -> dict[str, Any]:
    """A cell's gain and interval, how many catalogues reach the line, and what was chosen."""
    made = judged(at_error(units, cell, delta))
    arms = [
        u["at"][gs.key(u["guard"]["repaired"] if delta is None else delta)]
        for _, u in held_of(units, cell)
    ]
    return made | {
        "at_or_above_the_line": sum(v >= LINE for v in made["by_catalogue"]),
        "spread_between_catalogues": float(np.std(made["by_catalogue"], ddof=1))
        if len(arms) > 1
        else None,
        "psi": [a["psi"] for a in arms],
        "scale": [a["scale"] for a in arms],
    }


def with_verdict(made: dict[str, Any], bar: float | None) -> dict[str, Any]:
    if bar is None:
        return made | {"verdict": "T is not defined"}
    return made | {"verdict": verdict_of(made, bar), "share_at_2T": share_at(made, bar)}


# --------------------------------------------------------------------------- the judging
def judge(
    units: Units,
    cells: Sequence[str],
    t: float,
    *,
    alive: bool,
    v: tuple[str, str],
    marks: bool,
) -> dict[str, Any]:
    """Sections 3, 5 and 6, on the cells that were run whole."""
    here = [c for c in cells if held_of(units, c)]
    plain = {
        c: {d: gain_of(units, c, d) for d in gs.CELLS[c].deltas}
        for c in here if gs.CELLS[c].deltas
    }  # fmt: skip
    repaired = {c: gain_of(units, c, None) for c in plain if gs.CELLS[c].guarded}
    bar = bar_of(plain["FPR44"][0.0]["gain"] if "FPR44" in plain else None)
    after = bar_of(repaired["FPR44"]["gain"] if "FPR44" in repaired else None)

    gains: dict[str, Any] = {}
    for c, by in plain.items():
        effect = gs.CELLS[c].process == "P"
        gains[c] = {
            gs.key(d): made | {"found": found_word(made, bar)} if effect else with_verdict(
                made, bar)
            for d, made in by.items()
        }  # fmt: skip
        if c in repaired:
            made = repaired[c]
            gains[c]["repaired"] = (
                made | {"found": found_word(made, after)} if effect else with_verdict(made, after)
            )

    def word(c: str, at: str, what: str) -> str:
        return str(gains[c][at][what]) if c in gains else ABSENT

    errors = {
        float(d): made["verdict"]
        for d, made in gains.get("FR44", {}).items()
        if d not in {"repaired", "0.0"}
    }
    e_star = misleading_from(errors)
    readings = {
        c: told_by_guard([reading_of(u, gs.slot_of(c, i)) for i, u in held_of(units, c)], t)
        for c in here
        if gs.CELLS[c].guarded
    }
    downward = any(w == COMPARABLE for d, w in errors.items() if d < 0.0)
    g2 = g2_word(readings, t, e_star, alive=alive, downward=downward)
    kept = (
        repaired["FPR44"]["nats"] / plain["FPR44"][0.0]["nats"]
        if "FPR44" in plain and plain["FPR44"][0.0]["nats"] > 0.0
        else None
    )
    after_repair = {c: word(c, "repaired", "verdict") for c in ("FR44", "FR78", "OFF44")}
    g3 = g3_word(after_repair, word("FPR44", "repaired", "found"), kept)

    def at_the_line(c: str, at: str) -> tuple[int, int] | None:
        of = gains.get(c, {}).get(at)
        return None if of is None else (of["at_or_above_the_line"], of["catalogues"])

    line = {
        "FPR44": at_the_line("FPR44", "0.0"),
        "FR44": at_the_line("FR44", "0.0"),
        "OFF44": at_the_line("OFF44", "repaired"),
    }
    third = one_catalogue_can_tell(line)
    findings = Findings(
        v=(*v, third),
        nothing={c: word(c, "0.0", "verdict") for c in ("FR44", "FR78", "HR44")},
        effect={c: word(c, "0.0", "found") for c in ("FPR44", "FPR78", "HPR44")},
        g2=g2, g3=g3, e_star=e_star, marks=marks,
    )  # fmt: skip
    return {
        "decision": outcome_of(findings),
        "T": bar,
        "T_after_repair": after,
        "threshold": t,
        "nothing_to_find": dict(findings.nothing),
        "effects": dict(findings.effect),
        "errors_of_alpha": {
            "verdicts": {gs.key(d): "doubtful" if w == UNSETTLED else w for d, w in errors.items()},
            "E_star": e_star,
            "in_words": NO_ERROR if e_star is None and errors else None,
            "an_alpha_too_low_is_comparable": downward,
            "R78_at_0.2": word("FR78", "0.2", "verdict"),
        },
        "G2": {
            "word": g2, "alive_after_tuning": alive,
            "misses_counted_at": ERRORS[-1] if e_star is None else e_star, "cells": readings,
        },
        "G3": {"word": g3, "after_repair": after_repair,
               "effect_after_repair": word("FPR44", "repaired", "found"),
               "share_of_the_effect_kept": kept},
        "V": {"1": v[0], "2": v[1], "3": third, "line": LINE,
              "catalogues_at_or_above_the_line_of_all": line},
        "gains": gains,
    }  # fmt: skip


# --------------------------------------------------------------------------- tuning
def tuned(units: Units) -> dict[str, Any]:
    """Section 3's tuning, on the units of the earlier catalogues, and G1."""
    readings = {
        c: [
            reading_of(units[f"tune-{c}-{i:02d}"], i % BASES) for i in range(COUNTED)
        ] for c in ("F", "FP")
    }  # fmt: skip
    stops = {
        str(t): {c: sum(r.says(t) != GO_ON for r in of) for c, of in readings.items()}
        for t in THRESHOLDS
    }
    quiet = [t for t in THRESHOLDS if max(stops[str(t)].values()) <= AT_TUNING]
    t = quiet[0] if quiet else THRESHOLDS[-1]
    chances = {gs.key(e): chance_to_work(readings, t, e) for e in ERRORS}
    return {
        "label": "SYNTHETIC. The catalogues and bases of the wrong-curve check.",
        "stopped_of_21_by_threshold": stops,
        "t": t,
        "no_threshold_was_quiet_enough": not quiet,
        "chance_that_G2_works": chances,
        "chance_is_of": "F and FP alone: no off-path base was tuned on, so it is an upper limit",
        "G2_alive": max(chances.values()) >= LEAST_CHANCE,
        "cells": {
            c: told_by_guard(of, t) | {
                "error_left_one_out": [
                    units[f"tune-{c}-{i:02d}"]["guard"]["error"] for i in range(COUNTED)
                ],
                "profiles": [
                    units[f"tune-{c}-{i:02d}"]["guard"]["profile"] for i in range(COUNTED)
                ],
            }
            for c, of in readings.items()
        },
        "G1": {
            c: stated_against_actual([units[f"info-{c}-{i:02d}"] for i in range(BASES)])
            for c in ("F", "FP")
        },
        "processor_hours": math.fsum(u["processor_seconds"] for u in units.values()) / 3600.0,
    }  # fmt: skip


def chance_to_work(readings: Mapping[str, Sequence[Reading]], t: float, error: float) -> float:
    """How often G2 works when bases, then catalogues within them, are drawn again."""
    if t >= error - TIE:
        return 0.0
    good: BoolArray | None = None
    for c, of in readings.items():
        picks, used = picks_of(np.array([r.slot for r in of], dtype=np.int64), TUNING_SEEDS[c])
        stops = np.array([r.says(t) != GO_ON for r in of])
        misses = np.array([r.misses(t, error) for r in of])
        fine = (np.sum(stops[picks] & used, axis=(1, 2)) <= FALSE_STOPS) & (
            np.sum(misses[picks] & used, axis=(1, 2)) <= MISSES
        )
        good = fine if good is None else good & fine
    return float(np.mean(good)) if good is not None else 0.0


def stated_against_actual(units: Sequence[Unit]) -> dict[str, Any]:
    """G1: stated error over the root mean square of the actual ones, with the 95 % range that so
    few fits allow if the actual errors are normal about the truth."""
    stated = [u["stated"]["error"] for u in units]
    actual = [u["base"]["epsilon"] for u in units]
    known = [s for s in stated if s is not None]
    ratio = math.sqrt(np.mean(np.square(known)) / np.mean(np.square(actual))) if known else None
    low, high = (math.sqrt(chi2.ppf(q, len(actual)) / len(actual)) for q in (0.025, 0.975))
    return {
        "stated": stated,
        "actual": actual,
        "ratio": ratio,
        "range_95": None if ratio is None else [ratio * low, ratio * high],
        "nats_lost_0.3_off": [u["stated"]["nats_lost_0.3_off"] for u in units],
    }


def tuned_text(made: Unit) -> str:
    """What the amendment prints."""
    lines = []
    for c, of in made["cells"].items():
        for i, (d, e, eps) in enumerate(
            zip(of["d"], of["error_left_one_out"], of["epsilon"], strict=True)
        ):
            error = "  at an end" if e is None else f"{e:11.3f}"
            lines.append(f"{c:2} {i:02d}  d {d:+.3f}  error {error}  epsilon {eps:+.3f}")
        lines.append(
            f"{c}: mean d {of['mean_d']:+.3f}, spread {of['spread_of_d']:.3f}, "
            f"at an end {of['at_an_end']}, stopped {of['stopped']}, missed {of['missed_at']}"
        )
    lines += [f"G1 {c}: {json.dumps(rounded(g))}" for c, g in made["G1"].items()]
    lines += [
        f"stopped of 21, by threshold: {json.dumps(made['stopped_of_21_by_threshold'])}",
        f"t = {made['t']}, chance that G2 works: {json.dumps(made['chance_that_G2_works'])}",
        f"G2 alive: {made['G2_alive']}; {made['processor_hours']:.2f} processor hours",
    ]
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- the file
def gather(work: Path, *, stopped: bool) -> dict[str, dict[str, Any]]:
    """The units of the ranks that run, refused while any is missing unless the ceiling ended the
    run."""
    if not gs.RANKS_RUN or gs.THRESHOLD is None or gs.G2_ALIVE is None:
        msg = "the amendment has not fixed the ranks, the threshold and whether G2 is alive"
        raise gs.RefusedError(msg)
    wc.clear(work)
    if being_made := sorted(p.stem for p in work.glob("*.claim")):
        msg = f"still being made: {being_made}"
        raise gs.RefusedError(msg)
    if stopped and wc.spent_hours(work) < gs.CEILING_HOURS:
        msg = f"{wc.spent_hours(work):.2f} hours are spent: the ceiling has not stopped the run"
        raise gs.RefusedError(msg)
    wanted = [n for rank in gs.RANKS_RUN for n in gs.names_of(rank)]
    units = {n: gs.read(work, n) for n in wanted if there(work, n)}
    other = {p.stem for k in ("base", "cat") for p in work.glob(f"{k}-*.json")} - set(units)
    if other:
        msg = f"units of ranks that do not run: {sorted(other)[:5]}"
        raise gs.RefusedError(msg)
    unfinished = [r for r in gs.RANKS_RUN if state(units, r) == "unfinished"]
    if unfinished and not stopped:
        msg = f"ranks {unfinished} are unfinished: nothing is shown before every unit is there"
        raise gs.RefusedError(msg)
    return units


def held_file(path: Path, what: str) -> dict[str, Any]:
    if not path.exists():
        msg = f"there is no {path.name}: run {what} first"
        raise gs.RefusedError(msg)
    made: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return made


def combine(
    work: Path, v: Mapping[str, tuple[str, str]], q4: str, *, stopped: bool = False
) -> dict[str, Any]:
    """The evidence. ``v`` has the word and the reason for conditions 1 and 2, and ``q4`` how the
    comparison with the slow program, which is a test, ended at this code."""
    for name, (said, reason) in v.items():
        if said != "not decided" and not reason.strip():
            msg = f"condition {name} of V is decided without a reason"
            raise gs.RefusedError(msg)
    full = gather(work, stopped=stopped)
    tuning = held_file(work / "tune" / "tuning.json", "tune")
    if (tuning["t"], tuning["G2_alive"]) != (gs.THRESHOLD, gs.G2_ALIVE):
        msg = "the threshold, or whether G2 is alive, is not what tuning gave"
        raise gs.RefusedError(msg)
    marks = held_file(work / "marks.json", "marks")
    if marks.pop("code") != gs.code():
        msg = "the marks were made by other code: run them again"
        raise gs.RefusedError(msg)
    root = gs.FILE.parents[3]
    marks["Q4"] = {
        "passed": q4 == "passed", "typed": q4, "where": SLOW_TEST,
        "sha256": {
            n: sha256_hex((root / n).read_bytes()) if (root / n).exists() else None
            for n in SLOW_FILES
        },
    }  # fmt: skip
    units = {
        n: rounded({k: u for k, u in unit.items() if k not in {"code", "label"}})
        for n, unit in full.items()
    }
    states = {r: state(units, r) for r in gs.RANKS_RUN}
    assert gs.THRESHOLD is not None
    made = judge(
        units,
        [gs.RANKS[r] for r in gs.RANKS_RUN if states[r] == "whole"],
        gs.THRESHOLD,
        alive=bool(gs.G2_ALIVE),
        v=(v["1"][0], v["2"][0]),
        marks=all(marks.get(q, {}).get("passed", False) for q in ("Q1", "Q2", "Q3", "Q4")),
    )
    made["V"]["reasons"] = {name: reason for name, (_, reason) in v.items()}
    return {
        "label": "SYNTHETIC. No earthquake row was read, fitted or scored.",
        "plan": "experiments/_sequence-go-or-stop/plan.md",
        "code": gs.code(),
        "judge_sha256": sha256_hex(Path(__file__).read_bytes()),
        "processor_hours": wc.spent_hours(work),
        "ranks_run": {str(r): f"{gs.RANKS[r]}: {s}" for r, s in states.items()},
        "ranks_left_out": {str(r): c for r, c in gs.RANKS.items() if r not in gs.RANKS_RUN},
        "stopped_at_the_ceiling": stopped,
        "marks": marks,
        "tuning": tuning,
        **made,
        "units": units,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="The words of the go-or-stop check, SYNTHETIC")
    parser.add_argument("what", choices=("combine",))
    parser.add_argument("--work", type=Path, default=gs.WORK)
    parser.add_argument("--out", type=Path, required=True)
    for k in ("1", "2"):
        parser.add_argument(f"--v{k}", choices=DECIDED, default="not decided")
        parser.add_argument(f"--v{k}-reason", default="")
    parser.add_argument("--q4", choices=("passed", "failed", "not run"), default="not run")
    parser.add_argument("--stopped", action="store_true")
    given = parser.parse_args(argv)
    v = {"1": (given.v1, given.v1_reason), "2": (given.v2, given.v2_reason)}
    try:
        made = combine(given.work, v, given.q4, stopped=given.stopped)
    except gs.RefusedError as refused:
        sys.stderr.write(f"refused: {refused}\n")
        return 2
    given.out.write_text(json.dumps(rounded(made), allow_nan=False) + "\n", encoding="utf-8")
    sys.stdout.write(json.dumps(made["decision"], indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

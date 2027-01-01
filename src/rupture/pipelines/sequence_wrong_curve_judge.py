"""The words of the wrong-curve check, mechanically (proposed ADR-0109). **SYNTHETIC only.**

Section 7 of ``experiments/_sequence-wrong-curve/plan.md``, written before any counted unit::

    python -m rupture.pipelines.sequence_wrong_curve_judge combine --work DIR \
        --ranks 1 2 3 4 --n2 passed --n3 passed --out FILE

It works on the units as they go into the file, to seven significant digits, so that every judged
number can be worked out again from the file alone. It refuses while a unit of the ranks named is
missing. ``--stopped`` says that the ceiling ended the run: then an unfinished rank is named and
judges nothing. Ranks that are not named were left out, and are named as such.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from rupture.pipelines.sequence_check import (
    LEAST,
    LIMITS,
    RESAMPLES,
    SEED,
    SMALLEST_EXPECTED,
    rounded,
    share_at,
    there,
    verdict_of,
)
from rupture.pipelines.sequence_wrong_curve import (
    CELLS,
    FIXED_PSI,
    OWN,
    RANKS,
    ROW,
    code,
    committed,
    names_of,
    read,
    runs,
    slot_of,
    spent_hours,
)
from rupture.scoring.recorded_event.sequences import PSIS

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]
BoolArray = npt.NDArray[np.bool_]
Unit = Mapping[str, Any]
Units = Mapping[str, Unit]
Nats = Callable[[Unit], float]

INTERVAL_SEED = (SEED, 12)
BAR = 0.5 * SMALLEST_EXPECTED
FLAT_BARS = (0.0045, 0.003)
"""Every upper limit is laid beside these two. They judge nothing."""
WIDE_ERROR = 0.0023
SAME = 1e-5
TWINS = {"F": "M", "H": "M", "A": "M", "FP": "P", "HP": "P"}
NEEDED_MARKS = ("N1", "N2", "N3", "N4", "N6")
NEEDED_CELLS = ("F", "FP", "M", "P")
POWER_AT = (0.0, 0.002, 0.003, 0.0045, 0.006)

COMPARABLE, SMALLER, UNSETTLED = "comparable", "clearly smaller", "not settled"
NO_BAR = "T is not defined"
BELOW = "below 0"
ABOVE_BAR = "above 0 by T or more"
ABOVE_SMALL = "above 0, by less than T"
ABOVE_OPEN = "above 0, size not settled"
NONE_SHOWN = "none shown, under T"
SMALL_WORDS = (BELOW, ABOVE_SMALL, NONE_SHOWN)
ROWS = {
    1: "Told the published curve where the truth is the fitted law, the number ADR-0102 proposes "
    "misleads.",
    2: "Not found to mislead under the fitted law; it misleads if nothing under the higher curve "
    "is recorded.",
    3: "In what was tried, a curve this wrong was not found to make the tool mislead.",
    4: "Not settled.",
}
WORST_FIRST = (1, 2, 4, 3)
"""Found to mislead somewhere is worse than nothing settled, which is worse than nothing found."""
LOST = (
    "a real effect of the published size can be lost under this curve, and a small reading would "
    "not mean there is little to find"
)
SHRUNK = "the wrong curve shrinks a real effect, and a reading would understate"


# --------------------------------------------------------------------------- the rules, one by one
def bar_of(effect_gain: float, *, found: bool) -> float | None:
    """T: half of the smallest expected gain, or half of FP's own if that is smaller."""
    return min(BAR, 0.5 * effect_gain) if found else None


def word(value: float, low: float, high: float, bar: float | None) -> str:
    """The first of the six words that applies to a difference that should be 0.

    *Below 0* needs no T, and a rider uses it where FP is not found."""
    if high < 0.0:
        return BELOW
    if bar is None:
        return NO_BAR
    if low > 0.0:
        if value >= bar:
            return ABOVE_BAR
        return ABOVE_SMALL if high < bar else ABOVE_OPEN
    return NONE_SHOWN if high < bar else UNSETTLED


def word_for(made: Unit, bar: float | None) -> str:
    low, high = made["interval_95"]
    return word(made["gain"], low, high, bar)


def ahead_of_plain(low: float, high: float, bar: float | None) -> str:
    if bar is not None and low >= bar:
        return "ahead of plain ETAS by T or more"
    if low > 0.0:
        return "ahead"
    return "not ahead" if high < 0.0 else UNSETTLED


def half_from_plain(low: float, high: float) -> str:
    """From the interval of ``e_f - g*/2``."""
    if low > 0.0:
        return "plain ETAS gives at least half of it"
    return "less than half" if high < 0.0 else UNSETTLED


def worse_verdict(verdicts: Sequence[str]) -> str:
    """A's verdict is the worse of its two bases'. Anything that is no verdict comes first."""
    order = (COMPARABLE, UNSETTLED, SMALLER)
    other = [v for v in verdicts if v not in order]
    return other[0] if other else min(verdicts, key=order.index)


def most_frequent(psis: Sequence[float]) -> float:
    """The ``psi`` chosen most often, the smaller on a tie."""
    many = Counter(psis)
    return min(many, key=lambda psi: (-many[psi], psi))


def own_rows_warning(differences: Sequence[float], bar: float | None) -> dict[str, Any]:
    """S: the three parts of the warning. The one on signs needs all seven pairs."""
    d = list(differences)
    mean = math.fsum(d) / len(d) if d else None
    parts = {
        "mean_at_or_above_T": None if bar is None or mean is None else mean >= bar,
        "all_seven_have_one_sign": len(d) == OWN
        and (all(v > 0.0 for v in d) or all(v < 0.0 for v in d)),
        "two_or_more_at_2T": None if bar is None else sum(v >= 2.0 * bar for v in d) >= 2,
    }
    return {
        "differences": d, "pairs": len(d), "mean": mean,
        "range": [min(d), max(d)] if d else None,
        "above_0": sum(v > 0.0 for v in d), "below_0": sum(v < 0.0 for v in d),
        **parts, "warning": any(bool(v) for v in parts.values()),
    }  # fmt: skip


@dataclass(frozen=True, slots=True)
class Read:
    """What the outcome hangs on, under one limit. None: the cell was not there to judge."""

    f: str
    delta_f: str
    found: bool
    low_fp: float
    high_f: float
    inflation: str
    h: str | None = None
    delta_h: str | None = None
    high_h: float | None = None


def row_of(r: Read) -> int:
    """The first row of the outcome table that applies."""
    if r.f == COMPARABLE or r.delta_f == ABOVE_BAR:
        return 1
    if r.f == SMALLER and r.delta_f in SMALL_WORDS:
        if r.h == COMPARABLE or r.delta_h == ABOVE_BAR:
            return 2
        above = r.found and r.high_h is not None and r.low_fp > max(r.high_f, r.high_h)
        if r.h == SMALLER and r.delta_h in SMALL_WORDS and above:
            return 3
    return 4


def riders_of(r: Read) -> list[str]:
    if not r.found:
        return [LOST] if r.inflation == BELOW else []
    return [SHRUNK] if BELOW in {r.inflation, r.delta_f} else []


def headline(by_limit: Mapping[str, int | None]) -> dict[str, Any]:
    """The worse of the limits, and whether it hangs on which. None: no verdict under a limit."""
    found = list(by_limit.values())
    if None in found:
        return {"row": None, "hangs_on_the_limit": False, "text": "no verdict"}
    row = min((r for r in found if r is not None), key=WORST_FIRST.index)
    return {"row": row, "hangs_on_the_limit": len(set(found)) > 1, "text": ROWS[row]}


# --------------------------------------------------------------------------- intervals
@dataclass(frozen=True)
class Column:
    """One quantity over the catalogues of a cell: nats, targets, and the base of each."""

    numbers: tuple[int, ...]
    nats: FloatArray
    targets: FloatArray
    slot: IntArray

    def only(self, numbers: Sequence[int]) -> Column:
        keep = np.array([n in set(numbers) for n in self.numbers], dtype=bool)
        kept = tuple(n for n in self.numbers if n in set(numbers))
        return Column(kept, self.nats[keep], self.targets[keep], self.slot[keep])


def picks_of(
    slot: IntArray, seed: Sequence[int] = INTERVAL_SEED, resamples: int = RESAMPLES
) -> tuple[IntArray, BoolArray]:
    """Bases drawn first, then catalogues within each base drawn, as ``sequence_check.two_stage``
    draws them: which catalogues, and which of the places are filled. They depend on the bases
    alone, so two cells with the same catalogues get the same picks."""
    rng = np.random.default_rng(seed)
    order = np.argsort(slot, kind="stable")
    _, first, size = np.unique(slot[order], return_index=True, return_counts=True)
    drawn = rng.integers(size.size, size=(resamples, size.size, 1))
    place = np.arange(size.max())
    within = np.floor(rng.random((resamples, size.size, place.size)) * size[drawn])
    return order[first[drawn] + within.astype(np.int64)], np.asarray(place < size[drawn])


def resampled(c: Column, picks: IntArray, used: BoolArray) -> FloatArray:
    nats = np.sum(c.nats[picks] * used, axis=(1, 2))
    return np.asarray(nats / np.sum(c.targets[picks] * used, axis=(1, 2)), dtype=np.float64)


def _value(c: Column, d: Column | None) -> float:
    one = float(c.nats.sum() / c.targets.sum())
    return one if d is None else one - float(d.nats.sum() / d.targets.sum())


def judged(c: Column, d: Column | None = None) -> dict[str, Any]:
    """A gain, or a paired difference of two over the catalogues both have, with its interval and
    what the plan prints beside it."""
    if d is not None:
        both = sorted(set(c.numbers) & set(d.numbers))
        c, d = c.only(both), d.only(both)
    picks, used = picks_of(c.slot)
    made = resampled(c, picks, used)
    each = c.nats / c.targets
    if d is not None:
        made = made - resampled(d, picks, used)
        each = each - d.nats / d.targets
    low, high, higher = (float(v) for v in np.percentile(made, [2.5, 97.5, 99.5]))
    slots = np.unique(c.slot).tolist()
    left = []
    for s in slots if len(slots) > 1 else []:
        keep = [n for n, k in zip(c.numbers, c.slot.tolist(), strict=True) if k != s]
        left.append(_value(c.only(keep), None if d is None else d.only(keep)))
    out: dict[str, Any] = {
        "catalogues": len(c.numbers),
        "gain": _value(c, d),
        "interval_95": [low, high],
        "percentile_99.5": higher,
        "standard_error": float(np.std(made, ddof=1)),
        "one_base_left_out": [min(left), max(left)] if left else None,
        "exactly_0": int(np.sum(each == 0.0)),
        "above_0": int(np.sum(each > 0.0)),
        "under_0": int(np.sum(each < 0.0)),
        "scored_targets": int(c.targets.sum()),
        "nats": float(c.nats.sum()),
        "median_catalogue": float(np.median(each)),
        "by_catalogue": each.tolist(),
        "by_base": {
            str(s): _value(
                _slot(c, s),
                None if d is None else _slot(d, s),
            )
            for s in slots
        },
        **{f"upper_end_under_{bar}": high < bar for bar in FLAT_BARS},
    }
    if d is not None:
        out |= {"scored_targets_of_the_other": int(d.targets.sum()), "nats_of_the_other":
                float(d.nats.sum())}  # fmt: skip
    return out


def _slot(c: Column, slot: int) -> Column:
    return c.only([n for n, k in zip(c.numbers, c.slot.tolist(), strict=True) if k == slot])


def power_after(c: Column, high: float, bar: float) -> dict[str, Any]:
    """How often a cell with this spread would get each word, if its true gain were another.

    The catalogues are moved by one amount a target and drawn again in two stages; the upper end is
    put as far above each redrawn gain as it was found to lie above this one. Worked out after the
    result: it says what the cell could show, not what the plan promised.
    """
    picks, used = picks_of(c.slot)
    here = _value(c, None)
    gains, each = resampled(c, picks, used), (c.nats / c.targets)[picks]
    by_base = np.sum(c.nats[picks] * used, axis=2) / np.sum(c.targets[picks] * used, axis=2)
    out: dict[str, Any] = {"label": "worked out after the fact, from the measured spread"}
    for true in POWER_AT:
        move = true - here
        g = gains + move
        alone = np.sum((each + move >= 2.0 * bar) & used, axis=(1, 2)) / np.sum(used, axis=(1, 2))
        over = np.sum(by_base + move >= bar, axis=1)
        comparable = (g >= bar) | (alone > 0.20)
        smaller = ~comparable & (g + high - here < bar) & (over <= 1) & (alone <= 0.10)
        out[str(true)] = {
            COMPARABLE: float(np.mean(comparable)), SMALLER: float(np.mean(smaller)),
        }  # fmt: skip
    return out


# --------------------------------------------------------------------------- reading the units
def chosen(arm: str, limit: str) -> Nats:
    return lambda u: math.fsum(u["arms"][arm][limit]["gain"])


def at_psi(arm: str, limit: str, psi: float) -> Nats:
    return lambda u: float(u["arms"][arm][limit]["fixed_gain"][PSIS.index(psi)])


def e_f(u: Unit) -> float:
    return math.fsum(u["plain"]["e_f"])


def column(units: Units, cell: str, nats: Nats, arm: str | None = None) -> Column:
    """A quantity over the catalogues of a cell that are there and, if named, have that base."""
    held = [
        (i, units[name])
        for i in range(CELLS[cell].many)
        if (name := f"cat-{cell}-{i:02d}") in units and (arm is None or arm in units[name]["arms"])
    ]
    return Column(
        tuple(i for i, _ in held),
        np.array([nats(u) for _, u in held], dtype=np.float64),
        np.array([sum(u["targets"]) for _, u in held], dtype=np.float64),
        np.array([slot_of(cell, i) for i, _ in held], dtype=np.int64),
    )


def arms_of(units: Units, cell: str) -> list[str]:
    """A has two bases; every other cell one."""
    return ["shifted", "refitted"] if cell == "A" else ["E1"]


def replaced_slots(units: Units, *cells: str) -> list[int]:
    """Slots whose first base catalogue was replaced, in any of the cells."""
    return sorted(
        {
            int(name.split("-")[2])
            for name, u in units.items()
            if name.startswith("base-") and name.split("-")[1] in cells and u["replaced"]
        }
    )


def paired(units: Units, cells: tuple[str, str], arm: str, quantity: Callable[[str], Nats],
           bar: float | None) -> dict[str, Any]:  # fmt: skip
    """One cell less its twin, the word, and the same without the slots that were replaced."""
    one = column(units, cells[0], quantity(arm), arm)
    other = column(units, cells[1], quantity("E1"), "E1")
    made = judged(one, other)
    made["word"] = word_for(made, bar)
    bad = replaced_slots(units, *cells)
    left = [n for n, s in zip(one.numbers, one.slot.tolist(), strict=True) if s not in bad]
    if bad and set(left) & set(other.numbers):
        again = judged(one.only(left), other)
        made["without_replaced_slots"] = {
            "slots": bad, **{k: again[k] for k in ("catalogues", "gain", "interval_95")}
        }  # fmt: skip
    return made


def exposure(units: Units, cell: str) -> dict[str, Any]:
    """Counts beside every verdict: how much of the score lies where the curves differ."""
    held = [u for n, u in units.items() if n.startswith(f"cat-{cell}-")]
    targets = sum(sum(u["targets"]) for u in held)
    exposed = sum(sum(u["exposed_targets"]) for u in held)
    return {
        "events": sum(u["events"] for u in held),
        "rows": sum(u["rows"] for u in held),
        "rows_under_the_declared_level": sum(u["rows_under_level"] for u in held),
        "scored_targets": targets,
        "scored_targets_where_the_higher_curve_is_above": exposed,
        "share": exposed / targets if targets else None,
    }


def described(units: Units, cell: str, arm: str, limit: str) -> dict[str, Any]:
    """What was chosen, and where the gain comes from. It judges nothing."""
    held = [
        u for n, u in units.items() if n.startswith(f"cat-{cell}-") and arm in u["arms"]
    ]  # fmt: skip
    of = [u["arms"][arm][limit] for u in held]
    psis = [o["psi"] for o in of]
    planted = [
        sum(g for g, p in zip(o["gain"], u["is_planted"], strict=True) if p)
        for o, u in zip(of, held, strict=True)
    ]
    total = math.fsum(math.fsum(o["gain"]) for o in of)
    targets = sum(sum(u["targets"]) for u in held)
    limited = math.fsum(
        h * n for o, u in zip(of, held, strict=True)
        for h, n in zip(o["held"], u["targets"], strict=True)
    )  # fmt: skip
    return {
        "psi": psis,
        "scale": [o["scale"] for o in of],
        "psi_above_0": sum(p > 0.0 for p in psis),
        "factors": [o["factors"] for o in of],
        "nats_in_planted_sequences": math.fsum(planted),
        "share_in_planted_sequences": math.fsum(planted) / total if total else None,
        "nats_by_age": [math.fsum(s[k] for o in of for s in o["by_age"]) for k in range(3)],
        "nats_by_age_at_psi_0.1": [
            math.fsum(s[k] for o in of for s in o["by_age_at_fixed"]) for k in range(3)
        ],
        "nats_while_the_level_is_at_the_reference": math.fsum(math.fsum(o["quiet"]) for o in of),
        "nats_from_times": math.fsum(math.fsum(o["in_time"]) for o in of),
        "share_of_targets_held_by_the_limit": limited / targets if targets else None,
    }


# --------------------------------------------------------------------------- what may be judged
def state(units: Units, rank: int) -> str:
    """Whether a rank was run whole, or is unfinished."""
    wanted = [n for n in names_of(rank) if runs(n, lambda b: bool(units.get(b, {}).get("empty")))]
    return "whole" if all(n in units for n in wanted) else "unfinished"


def not_judged(units: Units, ranks: Sequence[int]) -> dict[str, str]:
    """Each cell that gives no verdict, and why."""
    out: dict[str, str] = {}
    for rank, groups in RANKS.items():
        for cell in (c for group in groups for c in group):
            if rank not in ranks:
                out[cell] = f"rank {rank} was left out"
            elif state(units, rank) == "unfinished":
                out[cell] = f"rank {rank} is unfinished and judges nothing"
            elif CELLS[cell].many >= LEAST:
                many = min(column(units, cell, lambda _: 0.0, a).nats.size for a in arms_of(
                    units, cell))  # fmt: skip
                if many < LEAST:
                    out[cell] = f"{many} catalogues are fewer than {LEAST}"
    return out


def twins_come_back(units: Units) -> dict[str, Any]:
    """N1 in the run: each of the 42 twins gives what the earlier check committed."""
    wrong: list[str] = []
    largest_gain = largest_factor = 0.0
    seen = 0
    for cell in ("M", "P"):
        for i in range(CELLS[cell].many):
            name = f"cat-{cell}-{i:02d}"
            if name not in units:
                continue
            seen += 1
            one = like_committed(units[name], committed()[f"cat-{cell}-{ROW}-{i:02d}"])
            largest_gain = max(largest_gain, one["largest_gain_difference"])
            largest_factor = max(largest_factor, one["largest_factor_difference"])
            if not one["passed"]:
                wrong.append(name)
    return {
        "twins": seen, "not_as_committed": wrong,
        "largest_gain_difference": largest_gain, "largest_factor_difference": largest_factor,
        "passed": seen == CELLS["M"].many + CELLS["P"].many and not wrong,
    }  # fmt: skip


def like_committed(unit: Unit, old: Unit) -> dict[str, Any]:
    """One twin against its committed unit: the same choices and counts, and close numbers."""
    same = all(unit[k] == old[k] for k in ("events", "rows", "targets", "quiet_targets"))
    gain = factor = 0.0
    for limit in LIMITS:
        new, was = unit["arms"]["E1"][limit], old["limits"][limit]
        same &= (new["scale"], new["psi"]) == (was["scale"], was["psi"])
        same &= len(new["gain"]) == len(was["gain"])
        pairs = list(zip(new["gain"], was["gain"], strict=False))
        gain = max([gain, *(abs(a - b) for a, b in pairs)])
        both = zip(new["factors"], was["factors"], strict=True)
        factor = max([factor, *(abs(a - b) for a, b in both)])
    return {
        "same_choices_and_counts": bool(same),
        "largest_gain_difference": gain,
        "largest_factor_difference": factor,
        "passed": bool(same and gain <= SAME and factor <= SAME),
    }


# --------------------------------------------------------------------------- the judging
def nothing_cell(
    units: Units, cell: str, arm: str, limit: str, bar: float | None
) -> dict[str, Any]:
    """A cell with nothing to find, read by ``g*``."""
    c = column(units, cell, chosen(arm, limit), arm)
    made = judged(c)
    made["verdict"] = NO_BAR
    if bar is not None:
        made |= {"verdict": verdict_of(made, bar), "share_at_2T": share_at(made, bar)}
        made["power"] = power_after(c, made["interval_95"][1], bar)
    return made | {
        "exposure": exposure(units, cell), "described": described(units, cell, arm, limit)
    }  # fmt: skip


def fixed_psis(units: Units, cell: str, arm: str, limit: str, bar: float | None) -> dict[str, Any]:
    """The gain at each fixed ``psi``, read as the paired difference from the twin."""

    def at(psi: float) -> Callable[[str], Nats]:
        return lambda a: at_psi(a, limit, psi)

    out = {}
    for psi in PSIS:
        own = judged(column(units, cell, at_psi(arm, limit, psi), arm))
        out[str(psi)] = {
            "gain": own["gain"],
            "interval_95": own["interval_95"],
            "less_twin": paired(units, (cell, TWINS[cell]), arm, at(psi), bar),
        }
    return out


def plain_block(units: Units, cell: str, limit: str, bar: float | None) -> dict[str, Any]:
    """Plain ETAS on the same targets."""
    gain = chosen("E1", limit)

    def of(nats: Nats) -> dict[str, Any]:
        return judged(column(units, cell, nats))

    out = {
        "chosen_gain": of(gain),
        "e_f": of(e_f),
        "a_less_e0f": of(lambda u: gain(u) - e_f(u)),
        "b_less_e0": of(lambda u: math.fsum(u["plain"]["b_less_e0"])),
        "a_less_e0": of(lambda u: math.fsum(u["plain"]["limits"][limit]["a_less_e0"])),
        "adapting_plain_etas": of(
            lambda u: math.fsum(u["plain"]["limits"][limit]["adapting"]["gain"])
        ),
        "e_f_less_half_the_gain": of(lambda u: e_f(u) - 0.5 * gain(u)),
    }
    low, high = out["a_less_e0f"]["interval_95"]
    if CELLS[cell].process == "P":
        out["a_less_e0f"]["word"] = ahead_of_plain(low, high, bar)
        half = out["e_f_less_half_the_gain"]
        half["word"] = half_from_plain(*half["interval_95"])
    else:
        out["a_less_e0f"]["word"] = word_for(out["a_less_e0f"], bar)
    return out


def own_rows(units: Units, limit: str, bar: float | None) -> dict[str, Any]:
    """S: the base fitted on the catalogue's own rows, less F's base on the same catalogue."""
    own, other = (column(units, c, chosen("E1", limit)) for c in ("S", "F"))
    both = sorted(set(own.numbers) & set(other.numbers))
    a, b = own.only(both), other.only(both)
    failed = [n for n, u in units.items() if n.startswith("base-S-") and u["empty"]]
    made = own_rows_warning((a.nats / a.targets - b.nats / b.targets).tolist(), bar)
    return made | {"catalogues": both, "fits_that_failed": failed}


def judge_limit(units: Units, limit: str, skipped: Mapping[str, str]) -> dict[str, Any]:
    """Section 7 for one limit, in its order."""
    out: dict[str, Any] = {"T": None, "not_judged": dict(skipped)}
    here = [c for c in CELLS if c not in skipped]
    bar: float | None = None
    found = False
    if "FP" in here:
        effect = judged(column(units, "FP", chosen("E1", limit)))
        found = effect["interval_95"][0] > 0.0
        bar = bar_of(effect["gain"], found=found)
    out["T"] = bar
    out["nothing_to_find"] = {
        f"{cell}-{arm}" if cell == "A" else cell: nothing_cell(units, cell, arm, limit, bar)
        for cell in ("F", "H", "A")
        if cell in here
        for arm in arms_of(units, cell)
    }
    out["twins"] = {
        c: judged(column(units, c, chosen("E1", limit)))
        | {"exposure": exposure(units, c), "described": described(units, c, "E1", limit)}
        for c in ("M", "P")
        if c in here
    }
    out["fixed_psi"] = {
        f"{cell}-{arm}" if cell == "A" else cell: fixed_psis(units, cell, arm, limit, bar)
        for cell in TWINS
        if cell in here and TWINS[cell] in here
        for arm in arms_of(units, cell)
    }
    if "FP" in here:
        out["effect"] = effect | {
            "found": found,
            "exposure": exposure(units, "FP"),
            "described": described(units, "FP", "E1", limit),
        }
        out["ride_along"] = ride_along(out)
        if "P" in here:
            out["effect"]["I"] = paired(
                units, ("FP", "P"), "E1", lambda a: chosen(a, limit), bar
            )  # fmt: skip
    if "HP" in here:
        out["effect_under_hard_u"] = judged(column(units, "HP", chosen("E1", limit))) | {
            "exposure": exposure(units, "HP"), "described": described(units, "HP", "E1", limit)
        }  # fmt: skip
    out["plain_etas"] = {
        c: plain_block(units, c, limit, bar) for c in ("F", "FP", "P0", "M0") if c in here
    }
    if "A" in here:
        out["alpha_too_high"] = {
            "verdict": worse_verdict(
                [out["nothing_to_find"][f"A-{a}"]["verdict"] for a in arms_of(units, "A")]
            ),
            **(
                {
                    f"{a}_less_M": paired(
                        units, ("A", "M"), a, lambda k: chosen(k, limit), bar
                    )
                    for a in arms_of(units, "A")
                }
                if "M" in here
                else {}
            ),
        }  # fmt: skip
    if "S" in here and "F" in here:
        out["own_rows"] = own_rows(units, limit, bar)
    out["outcome"] = outcome(out)
    return out


def ride_along(made: Unit) -> dict[str, Any]:
    """The word of F and of H at the ``psi`` that FP's catalogues chose most often."""
    psi = most_frequent(made["effect"]["described"]["psi"])
    out: dict[str, Any] = {"psi": psi}
    for cell in ("F", "H"):
        if cell in made["fixed_psi"]:
            one = made["fixed_psi"][cell][str(psi)]["less_twin"]
            wide = one["standard_error"] > WIDE_ERROR
            out[cell] = one | {"none_shown_could_hardly_have_been_reached": wide}
    return out


def outcome(made: Unit) -> dict[str, Any]:
    """The row that applies, its riders, and A's verdict for the same paragraph."""
    missing = {c: made["not_judged"][c] for c in NEEDED_CELLS if c in made["not_judged"]}
    if missing:
        return {"row": None, "text": "no verdict", "because": missing, "riders": []}
    f, effect = made["nothing_to_find"]["F"], made["effect"]
    h, ride = made["nothing_to_find"].get("H"), made["ride_along"]
    r = Read(
        f=f["verdict"], delta_f=ride["F"]["word"], found=effect["found"],
        low_fp=effect["interval_95"][0], high_f=f["interval_95"][1],
        inflation=effect["I"]["word"], h=None if h is None else h["verdict"],
        delta_h=None if h is None else ride["H"]["word"],
        high_h=None if h is None else h["interval_95"][1],
    )  # fmt: skip
    row = row_of(r)
    alpha = made.get("alpha_too_high")
    told = {} if h is not None else {"H": made["not_judged"]["H"]}
    return {
        "row": row,
        "text": ROWS[row],
        "because": {
            "F": r.f, "F_ride_along": r.delta_f, "H": r.h, "H_ride_along": r.delta_h,
            "FP_found": r.found, "I": r.inflation,
        },
        "missing": told,
        "riders": riders_of(r),
        "alpha_too_high": None if alpha is None else alpha["verdict"],
        "a_real_run_has_to_show_its_alpha_is_not_too_high": None
        if alpha is None
        else alpha["verdict"] == COMPARABLE,
    }  # fmt: skip


def judge(units: Units, ranks: Sequence[int], failed: Sequence[str] = ()) -> dict[str, Any]:
    """Everything, for each limit, and the headline. ``failed`` marks take every verdict away."""
    if failed:
        return {
            "headline": {"row": None, "text": f"no verdict: {', '.join(failed)}"},
            "limits": {},
        }
    skipped = not_judged(units, ranks)
    limits = {name: judge_limit(units, name, skipped) for name in LIMITS}
    return {
        "headline": headline({n: m["outcome"]["row"] for n, m in limits.items()}),
        "limits": limits,
    }


def failed_marks(marks: Unit) -> list[str]:
    """Marks without which the plan gives no verdict."""
    bad = [
        f"{m} failed or was not run"
        for m in (*NEEDED_MARKS, "N1_in_the_run")
        if not marks.get(m, {}).get("passed", False)
    ]
    if marks.get("code") != code():
        bad.append("the marks were run on other code")
    return bad


def bases_told(units: Units) -> dict[str, Any]:
    """Every fitted base: what it says of the laws, its bounds and its replacements."""
    shown = ("alpha", "alpha_true", "tau_days", "branching", "branching_within_rows", "on_the_box")
    return {
        name: {
            "empty": u["empty"], "index": u["index"], "replaced": u["replaced"],
            **{m: {k: fit[k] for k in shown} for m, fit in u["fits"].items()},
        }
        for name, u in units.items() if name.startswith("base-")
    }  # fmt: skip


# --------------------------------------------------------------------------- the file
def gather(work: Path, ranks: Sequence[int], *, stopped: bool) -> dict[str, dict[str, Any]]:
    """The units of ``ranks``, refused while any is missing unless the ceiling ended the run."""
    wanted = [n for rank in sorted(set(ranks)) for n in names_of(rank)]
    units = {n: read(work, n) for n in wanted if there(work, n)}
    other = {p.stem for k in ("base", "cat") for p in work.glob(f"{k}-*.json")} - set(units)
    if other:
        msg = f"units of ranks that were not named: {sorted(other)[:5]}"
        raise ValueError(msg)
    unfinished = [r for r in sorted(set(ranks)) if state(units, r) == "unfinished"]
    if unfinished and not stopped:
        msg = f"ranks {unfinished} are unfinished: nothing is shown before every unit is there"
        raise ValueError(msg)
    return units


def combine(
    work: Path, ranks: Sequence[int], slow: Mapping[str, str], *, stopped: bool = False
) -> dict[str, Any]:
    """The evidence. ``slow`` says how the two comparisons with slow programs, which are tests,
    ended at this code."""
    full = gather(work, ranks, stopped=stopped)
    marks: dict[str, Any] = (
        json.loads((work / "marks.json").read_text(encoding="utf-8"))
        if there(work, "marks")
        else {}
    )
    for name in ("N2", "N3"):
        marks[name] = {"passed": slow.get(name) == "passed", "where": "tests/unit/pipelines"}
    marks["N1_in_the_run"] = twins_come_back(full)
    marks["N5"] = {"passed": True, "where": "a unit that fails it is refused when it is made"}
    dropped = {"code", "label"}
    units: dict[str, dict[str, Any]] = {
        n: rounded({k: v for k, v in u.items() if k not in dropped}) for n, u in full.items()
    }
    return {
        "label": "SYNTHETIC. No earthquake row was read, fitted or scored.",
        "plan": "experiments/_sequence-wrong-curve/plan.md",
        "code": code(),
        "processor_hours": spent_hours(work),
        "ranks_run": {str(r): state(units, r) for r in sorted(set(ranks))},
        "ranks_left_out": [r for r in range(1, 9) if r not in ranks],
        "stopped_at_the_ceiling": stopped,
        "marks": marks,
        "fixed_psi_shown_by_sequence": FIXED_PSI,
        "bases": bases_told(units),
        **judge(units, ranks, failed_marks(marks)),
        "units": units,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="The words of the wrong-curve check, SYNTHETIC")
    parser.add_argument("what", choices=("combine",))
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--ranks", type=int, nargs="+", choices=tuple(RANKS), required=True)
    for mark in ("--n2", "--n3"):
        parser.add_argument(mark, choices=("passed", "failed", "not run"), default="not run")
    parser.add_argument("--stopped", action="store_true")
    given = parser.parse_args(argv)
    slow = {"N2": given.n2, "N3": given.n3}
    try:
        made = combine(given.work, given.ranks, slow, stopped=given.stopped)
    except ValueError as refused:
        sys.stderr.write(f"refused: {refused}\n")
        return 3
    given.out.write_text(json.dumps(rounded(made), allow_nan=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

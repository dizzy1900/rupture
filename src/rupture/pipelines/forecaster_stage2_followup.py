"""What the review of ADR-0101 asked for, by ``experiments/_forecaster-stage-2/followup-plan.md``.

SYNTHETIC only. Units are kept in ``--work``, so a stopped run goes on where it was.
"""

from __future__ import annotations

import argparse
import dataclasses
import functools
import hashlib
import json
import math
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from rupture.pipelines import comparator_check as check
from rupture.pipelines.gate_chain import SEQUENCE_DAYS, TEST_DAYS
from rupture.scoring.recorded_event.comparators import (
    Adapted,
    GlobalMultiplier,
    Pass,
    Problem,
    RegionalMultiplier,
    RegionalPass,
    global_multiplier,
    periodic_refit,
    prepare,
)
from rupture.scoring.recorded_event.model import IntensityModel
from rupture.scoring.recorded_event.score import EngineOptions, _source_weights, evaluate

FloatArray = npt.NDArray[np.float64]
SEED = 20270203
GRID = 1024
INSTANTS = 25
RISE = 1.4


# --------------------------------------------------------------------------- F1
def passes_condition_two(discordant: float, wins: float, comparators: int) -> float:
    """The exact chance that RP-ETAS-I never trails on one test, against one comparator or two.

    Days are independent. A lead is a sum over days, so its law is a power of one day's, taken by
    Fourier transform on a grid that no lead can cross. It may trail in neither sequence window
    nor over the whole test period.
    """
    day = np.zeros((GRID, GRID))
    half = discordant / 2.0
    for step, chance in ((1, wins), (-1, 1.0 - wins)):
        if comparators == 1:
            day[step, 0] += discordant * chance
        else:  # half of each comparator's discordant days are shared by both
            day[step, step] += half * chance
            day[step, 0] += half * chance
            day[0, step] += half * chance
    day[0, 0] += 1.0 - day.sum()
    one = np.fft.fft2(day)
    ahead = np.arange(GRID) < GRID // 2
    both = ahead[:, None] & ahead[None, :]
    window = np.where(both, np.fft.ifft2(one**SEQUENCE_DAYS).real, 0.0)
    rest = one ** (TEST_DAYS - 2 * SEQUENCE_DAYS)
    whole = np.fft.ifft2(np.fft.fft2(window) ** 2 * rest).real
    return float(whole[both].sum())


def condition_two() -> dict[str, Any]:
    out = {}
    for discordant in (0.002, 0.01, 0.03):
        for wins in (0.5, 0.6, 0.75):
            row = {}
            for comparators in (2, 1):
                one = passes_condition_two(discordant, wins, comparators)
                row[f"tests independent, comparators {comparators}"] = one**3
                row[f"tests fully dependent, comparators {comparators}"] = one
            out[f"discordant {discordant} per test, wins {wins}"] = row
    return out


# --------------------------------------------------------------------------- F2
@dataclasses.dataclass(frozen=True)
class Seen:
    """What a comparator gave, right or wrong: per target, and per window."""

    row: npt.NDArray[np.int64]
    log_rate: FloatArray
    compensator: FloatArray


def _by_window(made: Pass, spent: FloatArray) -> FloatArray:
    w = np.asarray(made.problem.windows)
    middle = 0.5 * (made.piece_start + made.piece_end)
    inside = middle > w[0, 0]
    out = np.zeros(w.shape[0])
    np.add.at(out, np.searchsorted(w[:, 0], middle[inside], side="right") - 1, spent[inside])
    return out


def _late(made: Pass, got: Adapted, wait: float) -> Seen:
    """C1 or C2 with every factor taken from ``wait`` days later, in rates and in integrals."""
    q = made.thinning[made.piece_level]
    a = _background_factor(made, got)
    grown = q * made.piece_triggered
    factor = np.divide(
        got.piece_spent - a * q * made.piece_background, grown,
        out=np.ones_like(grown), where=grown > 0.0,
    )  # fmt: skip
    last = made.piece_start.size - 1

    def later(days: FloatArray) -> npt.NDArray[np.int64]:
        at = np.searchsorted(made.piece_start, days + wait, side="right") - 1
        return np.minimum(at, last).astype(np.int64)

    of_piece = later(made.piece_start)
    of_target = later(made.target_days)
    scored = made.target_days >= made.problem.windows[0][0]
    rate = a[of_target] * made.background + factor[of_target] * made.triggered
    spent = a[of_piece] * q * made.piece_background + factor[of_piece] * grown
    return Seen(made.target_row[scored], np.log(rate[scored]), _by_window(made, spent))


def _background_factor(made: Pass, got: Adapted) -> FloatArray:
    """What the background was multiplied by in each piece: C1 has one a window, C2 only 1."""
    w = np.asarray(made.problem.windows)
    area = made.base.parameters.mu * made.problem.geometry.area_km2()
    exposure = got.table.background_exposure_by_level.sum(axis=1)
    factor = exposure / (area * (w[:, 1] - w[:, 0]))
    window = np.searchsorted(w[:, 0], made.piece_start, side="right") - 1
    return np.where(window >= 0, factor[np.maximum(window, 0)], 1.0)


def _seen(got: Adapted) -> Seen:
    return Seen(got.table.target_row, got.table.log_rate, got.table.compensator())


def right_and_wrong(base: IntensityModel, problem: Problem) -> dict[str, tuple[Seen, Seen]]:
    made = prepare(base, problem)
    c1 = periodic_refit(made)
    c2 = global_multiplier(made, GlobalMultiplier(0.3, 30.0))
    c3 = RegionalPass(base, problem).run(RegionalMultiplier(1.0, 40.0, 60.0))
    days = problem.catalogue.days
    born = np.searchsorted(days, np.floor(days) + 1.0)
    shifted = np.append(c3.source_factor, 1.0)[born]
    weight = _source_weights(base, problem.catalogue, problem.law, None, None)[1] * shifted
    wrong = evaluate(
        base, problem.catalogue, problem.law, problem.steps, problem.geometry, problem.windows,
        options=EngineOptions(method="fast"), source_weight_override=weight,
    )  # fmt: skip
    return {
        "C1": (_seen(c1), _late(made, c1, 30.0)),
        "C2": (_seen(c2), _late(made, c2, 1.0)),
        "C3": (_seen(c3), Seen(wrong.target_row, wrong.log_rate, wrong.compensator())),
    }


def _moved(a: Seen, b: Seen, rows: int, ended: npt.NDArray[np.bool_]) -> tuple[bool, bool]:
    x, y = a.log_rate[a.row < rows], b.log_rate[b.row < rows]
    return x.tobytes() != y.tobytes(), (
        a.compensator[ended].tobytes() != b.compensator[ended].tobytes()
    )


def unit_ahead(index: int) -> dict[str, Any]:
    """Mark B3's catalogue ``index``, with everything at or after an instant deleted."""
    device = check.own_device(index)
    cat, _, _ = check.draw(3, index, check.setting(250.0, 400.0), device, between=(150, 500))
    rng = np.random.default_rng([SEED, 2, index])
    base = check.base_of(cat.setup.parameters, check._map(cat, 130.0) if index % 2 else None)
    scored = check.windows(130.0, 400.0)

    def run(n: int) -> dict[str, tuple[Seen, Seen]]:
        rows, steps = check._rebuilt(cat, cat.days[:n], cat.lon[:n], cat.lat[:n], cat.bin_index[:n])
        return right_and_wrong(base, check.problem_of(cat, scored, rows, steps))

    whole = run(cat.days.size)
    kinds = ("right: rates", "right: compensators", "wrong: rates", "wrong: compensators")
    count = {name: dict.fromkeys(kinds, 0) for name in whole}
    ends = np.asarray(scored)[:, 1]
    for t in rng.choice(cat.days[cat.days > 165.0], INSTANTS).tolist():
        n = int(np.searchsorted(cat.days, t, side="left"))
        cut = run(n)
        for name, pair in whole.items():
            for which in (0, 1):
                moved = _moved(pair[which], cut[name][which], n, ends <= t)
                for k in (0, 1):
                    count[name][kinds[2 * which + k]] += moved[k]
    return {"instants": INSTANTS, "changed": count}


# --------------------------------------------------------------------------- F3
def unit_rise(index: int) -> dict[str, Any]:
    cat, _, _ = check.draw(
        12, index, check.setting(), None, lambda t, _: RISE if t >= check.CHANGE else 1.0
    )
    return check.gains_on(cat, "productivity rises")


def summary(units: Sequence[dict[str, Any]]) -> dict[str, Any]:
    gains = {k: np.array([u["gain"][k] for u in units]) for k in ("C1", "C2", "C3")}
    return {
        "catalogues": len(units),
        "mean_targets": float(np.mean([u["targets"] for u in units])),
        "gain": {
            k: {"mean": float(v.mean()), "se": float(v.std(ddof=1) / math.sqrt(v.size))}
            for k, v in gains.items()
        },
        "at_limit": {k: float(np.mean([u["at_limit"][k] for u in units])) for k in gains},
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    mine = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()

    def units(part: str, count: int, make: Any) -> list[dict[str, Any]]:
        out = []
        for i in range(count):
            name = f"followup-{mine[:12]}-{part}"
            out.append(check.unit_file(args.work, name, i, functools.partial(make, i)))
            print(f"{part} {i}: {out[-1]['seconds']:.1f} s", flush=True)  # noqa: T201
        return out

    ahead = units("ahead", 4, unit_ahead)
    total = {
        c: {k: sum(u["changed"][c][k] for u in ahead) for k in ahead[0]["changed"][c]}
        for c in ("C1", "C2", "C3")
    }
    passed = all(
        v["right: rates"] == v["right: compensators"] == 0
        and min(v["wrong: rates"], v["wrong: compensators"]) >= 10
        for v in total.values()
    )
    found = {
        "synthetic": True,
        "plan": "experiments/_forecaster-stage-2/followup-plan.md",
        "seed": SEED,
        "code_sha256": {"this file": mine, "comparators and checks": check.code()},
        "F1_condition_two": condition_two(),
        "F2_look_ahead": {"instants": 4 * INSTANTS, "changed": total, "passed": passed},
        "F3_productivity_rises": summary(units("rise", check.MANY, unit_rise)),
    }
    args.out.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(found["F2_look_ahead"]))  # noqa: T201
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

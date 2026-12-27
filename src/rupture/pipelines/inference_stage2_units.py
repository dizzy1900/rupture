"""SYNTHETIC. What one unit of each part of stage 2 computes. Everything a count depends on is here.

A unit is a function of the frozen file, a configuration and a number, and returns counts. It
prints nothing and judges nothing. :mod:`rupture.pipelines.inference_stage2` runs these.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import lru_cache, partial
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from rupture.pipelines.inference_bed_t import (
    BedT,
    BedTError,
    ConditionalMean,
    History,
    SeedOf,
    conditional_mean,
    load_histories,
    save_histories,
    step_halving_change,
)
from rupture.scoring.calibration import stage2_plan as plan
from rupture.scoring.calibration.rows import Config, Streams
from rupture.scoring.calibration.stage2_bounds import (
    Flags,
    detection_flags,
    miss_flags,
    pc_1,
    tally,
)
from rupture.scoring.calibration.stage2_counts import (
    ceil_i,
    ceil_i_effects,
    gate_110,
    gate_110_step_2_forecasts,
    int_bed_i,
    pc_5,
    rep_win,
)
from rupture.scoring.calibration.stage2_frozen import (
    BED_T,
    BED_T_RERUN,
    BED_T_VARIANTS,
    Clock,
    Stage2,
    TemporalLaw,
    number,
)
from rupture.scoring.calibration.stage2_rank import (
    DOM_PLANTED,
    ScheduleTests,
    b_law_levels,
    b_law_steps,
    dominated,
    imp_mean,
    imp_mean_schedules,
    kish_effective_windows,
)

IntArray = NDArray[np.int64]
FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]
UnitCounts = dict[str, Any]
"""Integers, lists of integers, and the few sums that are not counts."""

QUIET = BED_T_VARIANTS[0]


# ---------------------------------------------------------------- Bed T
class Batch:
    """The schedules of one batch of one Bed T configuration, with their conditional means."""

    def __init__(
        self,
        frozen: Stage2,
        row: str,
        config: Config,
        batch: int,
        *,
        paths: Path | None = None,
        code: str = "",
    ) -> None:
        self.frozen, self.row, self.config, self.batch = frozen, row, config, batch
        self.variant = config.bed.removeprefix("bedT-")
        self.bed = BedT(frozen.temporal_law(config.exponents), frozen.clock)
        self.size = frozen.batch_size(BED_T)
        self.histories = self._histories(paths, code)
        self.counts = np.stack([self.bed.window_counts(h) for h in self.histories])
        solver = _solver(self.bed.law, self.bed.clock)
        self.mu = np.stack([solver.of_windows(self.bed, h) for h in self.histories])

    @property
    def seed_of(self) -> SeedOf:
        return partial(self.frozen.simulator_seed, self.row, self.config.slug, self.batch)

    def _histories(self, paths: Path | None, code: str) -> tuple[History, ...]:
        """Read from disk if this batch is there, else simulated, and kept if ``paths`` is given."""
        if paths is None:
            return self.bed.histories(self.variant, self.seed_of, self.size)
        slug = self.config.slug.replace("/", "_")
        path = paths / f"{slug}~{self.batch:04d}~{code[:8]}.npz"
        origin = {
            "blob": self.frozen.blob,
            "row": self.row,
            "config": self.config.slug,
            "batch": self.batch,
            "code": code,
        }
        if not path.exists():
            made = self.bed.histories(self.variant, self.seed_of, self.size)
            save_histories(path, made, origin)
        return load_histories(path, origin)

    def selections(self) -> dict[str, BoolArray]:
        largest = np.stack([self.bed.largest_magnitudes(h) for h in self.histories])
        return dominated(self.frozen, self.config.exponents, self.counts, largest)

    def tests(self, s: int) -> tuple[ScheduleTests, IntArray]:
        """Schedule ``s`` with its simulated reference sets."""
        history = self.histories[s]
        size = self.frozen.reference_size(self.config.level, self.config.n_windows)
        further = self.frozen.extended_size(self.config.n_windows) - size
        sets = self.bed.reference_sets(history, s, self.seed_of, size)

        def extend(near: BoolArray) -> IntArray:
            return self.bed.extension_sets(history, s, near, self.seed_of, further)

        streams = Streams(self.frozen, self.row, self.config, self.batch)
        centre = self.frozen.pooled_total(self.config.exponents)
        made = ScheduleTests(
            streams,
            s,
            counts=self.counts[s],
            mu=self.mu[s],
            centre=centre,
            sets=sets,
            extend=extend,
        )
        return made, sets


@lru_cache(maxsize=4)
def _solver(law: TemporalLaw, clock: Clock) -> ConditionalMean:
    return conditional_mean(BedT(law, clock))


def bed_t_paths(
    frozen: Stage2, config: Config, batch: int, *, paths: Path | None = None, code: str = ""
) -> UnitCounts:
    """Histories and ``mu_w``, then INT and PC-1, which need no reference set."""
    made = Batch(frozen, BED_T, config, batch, paths=paths, code=code)
    counts, mu = made.counts, made.mu
    out: UnitCounts = {}
    if batch == 0:
        text = frozen.raw["beds"]["bed_T"]["conditional_mean"]
        checked = int(number(text, r"of the first (\d+) schedules"))
        if checked > made.size:
            raise BedTError("the step-halving check needs more schedules than a batch holds")
        limit = number(text, r"by more than (\S+) of itself")
        out["step_halving_change"] = step_halving_change(made.bed, made.histories[:checked], limit)
    misses = miss_flags(frozen, counts, mu, frozen.pooled_total(config.exponents))
    out |= tally(misses | detection_flags(frozen, counts, mu))
    out |= {f"PC-1|{key}": count for key, count in pc_1(frozen, counts, mu).items()}
    if made.variant == QUIET:
        selected = made.selections()[DOM_PLANTED]
        out["selected|schedules"] = int(selected.sum())
        out |= {f"selected|{key}": n for key, n in tally(misses, selected).items()}
    return out


def bed_t_ranks(
    frozen: Stage2, config: Config, batch: int, *, paths: Path | None = None, code: str = ""
) -> UnitCounts:
    """Reference sets for every window of every schedule, then every rank row."""
    made = Batch(frozen, BED_T, config, batch, paths=paths, code=code)
    steps, levels = b_law_steps(frozen), b_law_levels(frozen)
    seen: list[Flags] = []
    out: UnitCounts = {
        "randomised|lag_one_sum": 0.0,
        "windows_extended": 0,
        "kish": [round(kish_effective_windows(n), 4) for n in made.counts],
    }
    for s in range(made.size):
        tests, sets = made.tests(s)
        flags, lag_one = tests.randomised_form(steps, levels[0])
        seen.append(tests.seed_free(steps, levels) | flags)
        out["randomised|lag_one_sum"] += lag_one
        out["windows_extended"] += int(tests.near.sum())
        if batch * made.size + s < imp_mean_schedules(frozen):
            for key, value in imp_mean(frozen, sets, made.mu[s]).items():
                out[key] = out.get(key, 0) + value
    together = _join(seen)
    out |= tally(together)
    if made.variant == QUIET:
        for rule, selected in made.selections().items():
            out[f"{rule}|schedules"] = int(selected.sum())
            chosen = {k: v for k, v in together.items() if not k.startswith("randomised|")}
            out |= {f"{rule}|{key}": n for key, n in tally(chosen, selected).items()}
    return out


def bed_t_rerun(frozen: Stage2, config: Config, batch: int) -> UnitCounts:
    """IMP-RANK alone, from the re-run's own seeds. No other row reads these schedules."""
    made = Batch(frozen, BED_T_RERUN, config, batch)
    steps, at = b_law_steps(frozen), b_law_levels(frozen)[0]
    results = [made.tests(s)[0].randomised_form(steps, at) for s in range(made.size)]
    out: UnitCounts = dict(tally(_join([flags for flags, _ in results])))
    out["randomised|lag_one_sum"] = sum(lag_one for _, lag_one in results)
    return out


def _join(schedules: list[Flags]) -> Flags:
    return {key: np.concatenate([flags[key] for flags in schedules]) for key in schedules[0]}


# ---------------------------------------------------------------- every part
def _ceiling(frozen: Stage2, config: Config, unit: int) -> UnitCounts:
    return dict(ceil_i(frozen, config, ceil_i_effects(frozen)[unit]))


def _rep_win(frozen: Stage2, config: Config, unit: int) -> UnitCounts:
    return {str(j): probability for j, probability in rep_win(frozen, config).items()}


def _gate_step_2(frozen: Stage2, config: Config, batch: int) -> UnitCounts:
    judged, reported = gate_110_step_2_forecasts(frozen, config.exponents)
    return dict(gate_110(frozen, config, batch, (*judged, *reported)))


_COUNTS_ALONE: dict[str, Callable[[Stage2, Config, int], UnitCounts]] = {
    plan.CEILING: _ceiling,
    plan.REP_WIN: _rep_win,
    plan.GATE_STEP_1: lambda frozen, config, batch: dict(gate_110(frozen, config, batch)),
    plan.GATE_STEP_2: _gate_step_2,
    plan.INT: lambda frozen, config, batch: dict(int_bed_i(frozen, config, batch)),
    plan.PC_5: lambda frozen, config, batch: dict(pc_5(frozen, config, batch)),
    plan.RERUN: bed_t_rerun,
}


def compute(
    frozen: Stage2, part: str, config: Config, unit: int, *, paths: Path | None, code: str
) -> UnitCounts:
    """One unit. ``paths`` is the folder of Bed T's saved histories, ``code`` the engine's hash."""
    if part == plan.PATHS:
        return bed_t_paths(frozen, config, unit, paths=paths, code=code)
    if part == plan.RANKS:
        return bed_t_ranks(frozen, config, unit, paths=paths, code=code)
    return _COUNTS_ALONE[part](frozen, config, unit)

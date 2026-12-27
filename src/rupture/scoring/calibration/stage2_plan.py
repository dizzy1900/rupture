"""SYNTHETIC. Which pieces of work stage 2 consists of, in the frozen order.

A piece of work is all units of one part for one configuration. A unit is one batch of schedules,
except for CEIL-I: its critical values are order statistics over every batch, so its unit is one
effect. A chunk is a fixed run of units, so whether one is finished is whether its file exists.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from rupture.scoring.calibration.rows import Config, Counts
from rupture.scoring.calibration.stage2_counts import (
    ceil_i_effects,
    pc_5_configuration,
    rep_win_configurations,
)
from rupture.scoring.calibration.stage2_frozen import (
    BED_T,
    BED_T_VARIANTS,
    CEIL_I,
    GATE_110,
    INT_I,
    Stage2,
    number,
)

EXPONENTS = ("turkiye", "nepal")

CEILING, REP_WIN = "CEIL-I", "REP-WIN"
GATE_STEP_1, GATE_STEP_2 = "GATE-110-step-1", "GATE-110-step-2"
INT, PC_5 = "INT-bed-I", "PC-5"
PATHS, RANKS, RERUN = "BED-T-paths", "BED-T-ranks", "BED-T-rerun"
"""Bed T's histories, conditional means, INT and PC-1; then its reference sets and rank rows."""

UNITS_PER_CHUNK = {CEILING: 8, REP_WIN: 1, GATE_STEP_1: 40, GATE_STEP_2: 10, INT: 10, PC_5: 10}
"""About a minute or less. Bed T's chunks are one batch each."""

FOLLOW_UPS = (GATE_STEP_2, RERUN)
"""Work that exists only if a result calls for it. A run does not name it while it runs."""


@dataclass(frozen=True, slots=True)
class Work:
    part: str
    config: Config
    n_units: int

    @property
    def n_chunks(self) -> int:
        return math.ceil(self.n_units / UNITS_PER_CHUNK.get(self.part, 1))

    def units(self, chunk: int) -> range:
        size = UNITS_PER_CHUNK.get(self.part, 1)
        return range(chunk * size, min((chunk + 1) * size, self.n_units))


Load = Callable[[Work], Mapping[int, Counts]]
"""Finished units of a piece of work, by unit number."""


def bed_t_configurations(frozen: Stage2) -> list[Config]:
    """Quiet before aftershock, Türkiye before Nepal: the order the file publishes them in."""
    return [frozen.bed_t_config(e, variant) for variant in BED_T_VARIANTS for e in EXPONENTS]


def bed_t_replicates(frozen: Stage2) -> int:
    """The rows on Bed T read the same schedules, so they must ask for the same number."""
    asked = {int(frozen.row(row)["replicates"]) for row in ("RANK-T", "IMP-RANK")}
    asked.add(int(frozen.row("INT")["level"]["replicates"]["bed_T"]))
    if len(asked) != 1:
        msg = f"the Bed T rows ask for different numbers of schedules: {sorted(asked)}"
        raise ValueError(msg)
    return asked.pop()


def ceiling(frozen: Stage2) -> list[Work]:
    n = len(ceil_i_effects(frozen))
    return [Work(CEILING, config, n) for config in frozen.configurations(CEIL_I)]


def rep_win(frozen: Stage2) -> list[Work]:
    return [Work(REP_WIN, config, 1) for config in rep_win_configurations(frozen)]


def gate(frozen: Stage2, step: str) -> list[Work]:
    configs = frozen.configurations(GATE_110)
    return [Work(step, config, frozen.n_batches(GATE_110, config)) for config in configs]


def intervals(frozen: Stage2) -> list[Work]:
    configs = frozen.configurations(INT_I)
    return [Work(INT, config, frozen.n_batches(INT_I, config)) for config in configs]


def pc_5(frozen: Stage2) -> Work:
    replicates = int(frozen.control("PC-5")["replicates"])
    return Work(PC_5, pc_5_configuration(frozen), replicates // frozen.batch_size(INT_I))


def bed_t(frozen: Stage2, part: str) -> list[Work]:
    n = bed_t_replicates(frozen) // frozen.batch_size(BED_T)
    return [Work(part, config, n) for config in bed_t_configurations(frozen)]


def rerun(frozen: Stage2, config: Config) -> Work:
    return Work(RERUN, config, frozen.rerun_replicates // frozen.batch_size(BED_T))


def before_the_gate_is_read(frozen: Stage2) -> list[Work]:
    return [*ceiling(frozen), *rep_win(frozen), *gate(frozen, GATE_STEP_1)]


def after_the_gate_is_read(frozen: Stage2) -> list[Work]:
    return [
        *intervals(frozen),
        pc_5(frozen),
        *bed_t(frozen, PATHS),
        *bed_t(frozen, RANKS),
    ]


def first_runs(frozen: Stage2) -> list[Work]:
    """Everything that runs whatever is found."""
    return [*before_the_gate_is_read(frozen), *after_the_gate_is_read(frozen)]


def budget_seconds(frozen: Stage2) -> float:
    """CPU time after which the run ends."""
    text = frozen.raw["execution"]["stopping_early"]
    return 3600.0 * number(text, r"only when ([\d.]+) CPU-hours have been used")

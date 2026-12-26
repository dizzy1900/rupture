"""SYNTHETIC. Which batches stage 1 runs, in the frozen order, and which cells they decide."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass

from rupture.scoring.calibration import candidates as cand
from rupture.scoring.calibration import rows
from rupture.scoring.calibration.frozen import Frozen, factor
from rupture.scoring.calibration.rows import Config, Counts, Pair, Streams

EXPONENTS = ("turkiye", "nepal")
LEVELS = ("J999", "J0")
CHALLENGERS_BELOW = (-6, -4, -3, -2)
CHALLENGERS_ABOVE = (6, 4, 3, 2)
CAL_D_CHALLENGERS = (-6, -4, -2, 2, 4, 6)
CAL_C_BEDS = (("quiet", 55), ("quiet", 110), ("mean6", 55), ("mean6", 110), ("concentrated", 55))
CAL_D_ONLY_BEDS = (("mean3", 55), ("mean3", 110), ("active", 55), ("active", 110))

STAGE_ORDER = ("IMP-1", "CAL-A", "PC-2", "PC-3", "PC-4", "CAL-B", "CAL-E", "CAL-CD", "CAL-C-e")
"""Seed rows. ``CAL-CD`` serves CAL-C (a) to (d) and CAL-D."""

RERUN_BATCHES = 200
RERUN_BATCHES_IMP_1 = 20


@dataclass(frozen=True, slots=True)
class Work:
    """All batches of one configuration of one seed row."""

    row: str
    config: Config
    n_batches: int
    pairs: tuple[Pair, ...] = ()

    def run(self, frozen: Frozen, batch: int) -> Counts:
        streams = Streams(frozen, self.row, self.config, batch)
        row = self.row.removesuffix(":rerun")
        if row in ("CAL-CD", "CAL-C", "CAL-D"):
            return rows.family(streams, self.pairs)
        return _FUNCTIONS[row](streams)


_FUNCTIONS: dict[str, Callable[[Streams], Counts]] = {
    "IMP-1": rows.imp_1,
    "CAL-A": rows.cal_a,
    "CAL-B": rows.cal_b,
    "CAL-E": rows.cal_e,
    "CAL-C-e": rows.cal_c_e,
    "PC-2": rows.pc_2,
    "PC-3": rows.pc_3,
    "PC-4": rows.pc_4,
}


def configs(beds: Iterable[tuple[str, int]], levels: tuple[str, ...]) -> list[Config]:
    return [Config(e, bed, w, j) for e in EXPONENTS for bed, w in beds for j in levels]


def _both_lengths(*beds: str) -> list[tuple[str, int]]:
    return [(bed, w) for bed in beds for w in (55, 110)]


# ---------------------------------------------------------------- pairs
def cal_c_pairs(frozen: Frozen) -> list[Pair]:
    pairs = [Pair(f"C-a|0|{a}", "base", 0, factor(a)) for a in (-6, -4, -3, -2, 2, 3, 4, 6)]
    for b, challengers in (
        *((b, CHALLENGERS_BELOW) for b in (1, 2, 3, 4)),
        *((b, CHALLENGERS_ABOVE) for b in (-1, -2, -3, -4)),
    ):
        pairs += [Pair(f"C-b|{b}|{a}", "base", b, factor(a)) for a in challengers]
    text = frozen.row("CAL-C")["c_reported"]
    partner = float(text.split("its partner ")[1].split(",")[0])
    pairs.append(Pair("C-c|-6|tie", "base", -6, partner))
    return pairs + [Pair(f"C-d|{b}|0", "base", b, 1.0) for b in (6, 3, -4, -6)]


def cal_d_pairs(frozen: Frozen) -> list[Pair]:
    return [
        Pair(f"D|{truth}|{a}", truth, 0, factor(a))
        for truth in ("base", *frozen.wrong_tail_truths)
        for a in CAL_D_CHALLENGERS
    ]


def challenger_is_worse(pair: Pair) -> bool:
    """Every truth here has mean one in units of the truth, so this is a statement about means."""
    return cand.true_theta_sign(pair.a, factor(pair.b)) < 0


# ---------------------------------------------------------------- work
_ALL_BEDS = (*_both_lengths("quiet", "mean3", "mean6", "active"), ("concentrated", 55))
_IMP_1_BEDS = tuple((bed, 1) for bed in ("quiet", "mean6", "uncapped-quiet", "uncapped-mean6"))

_GRID: dict[str, tuple[tuple[tuple[str, int], ...], tuple[str, ...], str]] = {
    "IMP-1": (_IMP_1_BEDS, LEVELS, "IMP-1"),
    "CAL-A": (_ALL_BEDS, LEVELS, "CAL-A"),
    "PC-2": ((("uncapped-quiet", 55),), ("Jnone",), "PC-2"),
    "PC-3": ((("mean6", 55),), ("J0", "J999"), "PC-3"),
    "PC-4": ((("mean6", 55),), ("J0", "J999"), "PC-4"),
    "CAL-B": (_ALL_BEDS, ("Jnone",), "CAL-B"),
    "CAL-E": (tuple(_both_lengths("quiet", "mean6")), LEVELS, "CAL-E"),
    "CAL-C-e": ((("quiet", 55), ("mean6", 55), ("concentrated", 55)), LEVELS, "CAL-C"),
}
"""Beds, reference sizes and the frozen row that states the replicate count."""


def first_runs(frozen: Frozen, row: str) -> list[Work]:
    """The first run of a seed row, configuration by configuration."""
    if row == "CAL-CD":
        return _family_runs(frozen, int(frozen.row("CAL-D")["replicates"]) // rows.BATCH)
    beds, levels, source = _GRID[row]
    spec = frozen.control(source) if source.startswith("PC") else frozen.row(source)
    size = rows.WINDOWS_PER_IMP1_BATCH if row == "IMP-1" else rows.BATCH
    return [Work(row, c, int(spec["replicates"]) // size) for c in configs(beds, levels)]


def _family_runs(frozen: Frozen, n_batches: int) -> list[Work]:
    c, d = tuple(cal_c_pairs(frozen)), tuple(cal_d_pairs(frozen))
    out = [
        Work("CAL-CD", config, n_batches, c if config.bed == "concentrated" else c + d)
        for config in configs(CAL_C_BEDS, LEVELS)
    ]
    return out + [
        Work("CAL-CD", config, n_batches, d) for config in configs(CAL_D_ONLY_BEDS, LEVELS)
    ]


def rerun(row: str, config: Config, pair: Pair | None = None) -> Work:
    """The one re-run a row may have, in its single failing cell, from its own seeds."""
    n = RERUN_BATCHES_IMP_1 if row == "IMP-1" else RERUN_BATCHES
    return Work(f"{row}:rerun", config, n, () if pair is None else (pair,))


def all_first_runs(frozen: Frozen) -> Iterator[Work]:
    for row in STAGE_ORDER:
        yield from first_runs(frozen, row)

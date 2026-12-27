"""SYNTHETIC. A stage 2 file with invented laws, lengths, sizes and seeds.

The stage 2 row code is tested on this and never on a frozen cell, whose counts nobody may see
before the run. Only wording and structure are the frozen file's.
"""

from __future__ import annotations

import copy
from typing import Any

import numpy as np

from rupture.scoring.calibration.stage2_frozen import Stage2

N_WINDOWS = 12
ALPHA, BETA, CAP = 1.05, 1.9, 1.7


def _replace(text: str, *changes: tuple[str, str]) -> str:
    for old, new in changes:
        assert old in text, old
        text = text.replace(old, new)
    return text


def made_up(stage2: Stage2) -> Stage2:
    raw: dict[str, Any] = copy.deepcopy(dict(stage2.raw))
    for exponents, shift in (("turkiye", 0.0), ("nepal", 0.13)):
        raw["exponents"][exponents] |= {"alpha": ALPHA - shift, "beta": BETA}
        for row in raw["count_law"]["must_reproduce"][exponents].values():
            row |= {"alpha": ALPHA - shift, "cap": None if row["cap"] is None else CAP}
    raw["count_law"]["base"] = {"y": 0.45, "cap": CAP}
    bed = raw["beds"]["bed_I"]
    bed["homogeneous_means"] = {"quiet": 1.7, "mean6": 3.3, "active": 7.1}
    bed["concentrated"]["means"] = (
        "1.1 in 9 windows; 14, 5, 2 in windows 4 to 6 (1-based), in order"
    )
    raw["reference_sets"]["J_levels"]["J0"] = {f"W{N_WINDOWS}": 2_000}
    raw["reference_sets"]["extension"]["J1"] = {f"W{N_WINDOWS}": 20_000}
    ceiling = raw["rows"]["CEIL-I"]
    ceiling["draws"] = _replace(
        ceiling["draws"],
        ("200 000 schedules", "6 000 schedules"),
        ("20 000 schedules", "4 000 schedules"),
        ("5 209th", "186th"),
        ("4 791st", "114st"),
    )
    raw["seeds"]["batch"] = _replace(
        raw["seeds"]["batch"],
        ("CEIL-I: 10 000", "CEIL-I: 2 000"),
        ("Bed T: 50", "Bed T: 7"),
        ("IU: 1 000", "IU: 40"),
    )
    return Stage2(raw=raw, blob="unit-test")


def _edit(holder: dict[str, Any], key: str, *changes: tuple[str, str]) -> None:
    holder[key] = _replace(holder[key], *changes)


def made_up_whole(stage2: Stage2) -> dict[str, Any]:
    """The same with an invented Bed T and few schedules everywhere, so that all of it can be run.

    Marks that no run this small could meet are opened, so that nothing downstream is blocked.
    """
    raw: dict[str, Any] = copy.deepcopy(dict(made_up(stage2).raw))
    rows, controls, level = raw["rows"], raw["positive_controls"], raw["rows"]["INT"]["level"]
    raw["reference_sets"]["extension"]["J1"] = {f"W{N_WINDOWS}": 4_000}
    _edit(raw["seeds"], "batch", ("Bed T: 7", "Bed T: 2"))
    _edit(rows["CEIL-I"], "cells", ("W 55", f"W {N_WINDOWS}"), ("W 110", "W 9"))
    rows["CEIL-I"]["effects"] = "j = -6, 6"
    _edit(rows["CEIL-I"], "decisive", ("W = 55", f"W = {N_WINDOWS}"))
    _edit(rows["CEIL-I"], "also_reported_REP-WIN", ("W = 55", f"W = {N_WINDOWS}"))
    gate = rows["GATE-110"]
    gate["replicates"] = 4
    _edit(gate, "cells", ("W 110", f"W {N_WINDOWS}"))
    gate["step_2_judged_forecasts"] = {"turkiye": ["yield_x3"], "nepal": ["alpha_plus_0.3"]}
    step_1 = "step_1_can_a_true_law_earn_it"
    _edit(gate, step_1, ("least 28 of", "least 0 of"), ("least 1 000 of", "least 0 of"))
    _edit(level, "judged_cells_bed_I", ("W 55", f"W {N_WINDOWS}"))
    level["replicates"] = {"bed_I": 80, "bed_IU": 80, "bed_T": 4}
    controls["PC-5"] |= {"bed": f"bed_I turkiye quiet W {N_WINDOWS}, base law", "replicates": 80}

    bed = raw["beds"]["bed_T"]
    bed["m_max"] = 6.0
    for exponents, shift in (("turkiye", 0.0), ("nepal", 0.2)):
        bed["constants"][exponents] = {
            "A": 0.05, "alpha": 1.0 - shift, "beta": 2.3, "log10_c": -2.0, "omega": 0.05,
            "log10_tau": 2.6, "mu_per_day": 0.03, "m0": 3.0, "target_edge": 3.3,
            "planted_magnitude": 4.4,
        }  # fmt: skip
    _edit(bed, "clock", ("Burn-in 7 305", "Burn-in 60"), ("W = 55 half", f"W = {N_WINDOWS} half"))
    _edit(bed, "conditional_mean", ("first 50 schedules", "first 2 schedules"))
    _edit(raw["judging_rules"], "rerun", ("again at 10 000", "again at 4"))
    _edit(rows["IMP-MEAN"], "cells", ("first 40", "first 3"))
    _edit(rows["IMP-MEAN"], "pass_if", ("<= 4 times", "<= 40 times"), ("least 99 %", "least 5 %"))
    rows["RANK-T"]["replicates"] = rows["IMP-RANK"]["replicates"] = 4
    for limit in rows["IMP-RANK"]["pass_if"].values():
        limit.update({"max_abs": 9.0} if "max_abs" in limit else {"min_count": 0})
    _edit(rows["DOM-T"], "minimum", ("Fewer than 100", "Fewer than 1"))
    return raw


class Recording(Stage2):
    """Remembers which streams were opened."""

    def generator(self, row: str, config: str, batch: int, purpose: str) -> np.random.Generator:
        self.__dict__.setdefault("opened", []).append((row, config, batch, purpose))
        return super().generator(row, config, batch, purpose)

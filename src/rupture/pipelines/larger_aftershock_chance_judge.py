"""The marks of the larger-aftershock check, and the figures of its reference. **SYNTHETIC only.**

Two things that need no simulation of their own. :func:`combine` reads the finished units of
:mod:`~rupture.pipelines.larger_aftershock_chance` and applies plan section 6 as it is written:
what holds, what finds a factor of 2, what passes, and the one word of the outcome.
:func:`reference_figures` recomputes every figure of plan section 2, so that a test can hold the
page to them; what it compares with was published by Page et al. (2016) or is a unit-test answer
of the USGS software.
"""

from __future__ import annotations

import functools
import hashlib
import json
import math
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from rupture.pipelines.larger_aftershock_chance import (
    A_GRID,
    FACTORS,
    REGION_WEIGHTS,
    REGIONS,
    SIZES,
    STRICTLY_LARGER,
    TESTS,
    WINDOW_DAYS,
    WORLDS,
    FloatArray,
    RefusedError,
    code,
    corrected_p,
    lam,
    p,
    tilted,
    unit_name,
    weights,
)
from rupture.services.aftershock.generic import GENERIC_RJ

Unit = dict[str, Any]
Units = Mapping[tuple[str, int], Unit]

# ---------------------------------------------------------------- plan section 6; do not edit
RIGHT_LIMIT = 34
"""M1: "too low" in at most 3.4 % of repetitions, in thousandths so that the edge is exact."""
NUISANCE_LIMIT = 100
FOUND = 800
RIGHT = {"A": "printed", "B25": "printed", "B50": "printed", "B100": "printed"} | {
    "C": "corrected",
    "C50": "corrected",
}
"""The right worlds and the reference each is right against."""
NUISANCE = ("D", "K", "K50", "Z50", "Z100")
PAIRS = {1.41: ("F141", "G141"), 2.0: ("F2", "G2"), 3.0: ("F3", "G3")}
REHEARSAL_WORD = "REHEARSAL, NOT JUDGED"


def at_most(count: int, repetitions: int, thousandths: int) -> bool:
    return count * 1000 <= thousandths * repetitions


def said(units: Units, test: str, world: str, size: int, way: str = "too_low") -> tuple[int, int]:
    """How many repetitions said it, and of how many, against the reference that counts."""
    unit = units[world, size]
    return int(unit["says"][test][RIGHT.get(world, "printed")][way]), int(unit["repetitions"])


def found(units: Units, test: str, world: str, size: int) -> bool:
    count, repetitions = said(units, test, world, size)
    return count * 1000 >= FOUND * repetitions


def at_size(units: Units, test: str, size: int) -> dict[str, Any]:
    """Whether a test holds at a size, what broke it, and which factors it finds."""
    broke = [w for w in RIGHT if not at_most(*said(units, test, w, size), RIGHT_LIMIT)]
    nuisance = [w for w in NUISANCE if not at_most(*said(units, test, w, size), NUISANCE_LIMIT)]
    finds = {f: all(found(units, test, w, size) for w in PAIRS[f]) for f in FACTORS}
    return {
        "holds": not broke and not nuisance,
        "broken_in_right_worlds": broke,
        "broken_in_nuisance_worlds": nuisance,
        "finds_2_in_F2": found(units, test, "F2", size),
        "finds_2_in_G2": found(units, test, "G2", size),
        "finds_2": finds[2.0],
        "smallest_factor_found": min((f for f in FACTORS if finds[f]), default=None),
        "says_too_high_too_often_in": [
            w for w in RIGHT if not at_most(*said(units, test, w, size, "too_high"), RIGHT_LIMIT)
        ],
    }


def passes_from(by_size: Mapping[int, Mapping[str, Any]]) -> int | None:
    """The smallest size at which a test holds and finds a factor of 2, and holds at every larger
    size tried. None if it does not pass."""
    for size in sorted(by_size):
        holds = all(by_size[n]["holds"] for n in by_size if n >= size)
        if holds and by_size[size]["finds_2"]:
            return size
    return None


def outcome_of(tests: Mapping[str, Mapping[int, Mapping[str, Any]]]) -> str:
    """The word of plan section 6."""
    if any(passes_from(by_size) is not None for by_size in tests.values()):
        return "PASS"
    hangs_on_the_tie = any(
        v["holds"] and v["finds_2_in_F2"] and not v["finds_2_in_G2"]
        for by_size in tests.values()
        for v in by_size.values()
    )
    return "NOT SETTLED" if hangs_on_the_tie else "STOP"


def gather(folder: Path, seeds: str) -> dict[tuple[str, int], Unit]:
    """Every unit, or a refusal that says what is wrong with them."""
    units: dict[tuple[str, int], Unit] = {}
    for world in WORLDS:
        for size in SIZES:
            path = folder / unit_name(world, size)
            if not path.exists():
                msg = f"{path.name} is missing"
                raise RefusedError(msg)
            unit = json.loads(path.read_text(encoding="utf-8"))
            if (unit["world"], unit["size"]) != (world, size):
                msg = f"{path.name} holds another unit"
                raise RefusedError(msg)
            if unit["seeds"] != seeds:
                msg = f"{path.name} was made on {unit['seeds']} seeds, not {seeds} ones"
                raise RefusedError(msg)
            if seeds == "judged" and unit["repetitions"] != WORLDS[world].repetitions:
                msg = f"{path.name} does not have the plan's repetitions"
                raise RefusedError(msg)
            units[world, size] = unit
    if len({u["code_sha256"] for u in units.values()}) != 1:
        msg = "the units were made by more than one version of the code"
        raise RefusedError(msg)
    return units


def cell(unit: Unit) -> dict[str, Any]:
    """A unit as it is published: its counts, and the same as shares."""
    kept = {k: v for k, v in unit.items() if k not in {"label", "seeds", "code_sha256"}}
    n = unit["repetitions"]
    kept["shares"] = {
        t: {r: {way: count / n for way, count in ways.items()} for r, ways in by.items()}
        for t, by in unit["says"].items()
    }
    return kept | {"kind": WORLDS[unit["world"]].kind}


def combine(folder: Path, *, rehearsal: bool = False) -> dict[str, Any]:
    """All units and the marks applied to them."""
    seeds = "rehearsal" if rehearsal else "judged"
    units = gather(folder, seeds)
    tests = {t: {n: at_size(units, t, n) for n in SIZES} for t in TESTS}
    return {
        "label": "SYNTHETIC",
        "what": "how often four tests call the aftershock table's chance of an equal or larger "
        "earthquake too low or too high, in made-up worlds whose truth is known",
        "plan": "experiments/_larger-aftershock-chance/plan.md",
        "seeds": seeds,
        "outcome": REHEARSAL_WORD if rehearsal else outcome_of(tests),
        "a_pass_is_for": "ties up to one half",
        "marks_in_thousandths": {
            "M1_right_worlds_at_most": RIGHT_LIMIT,
            "M2_nuisance_worlds_at_most": NUISANCE_LIMIT,
            "found_at_least": FOUND,
        },
        "tests": {
            t: {
                "passes_from_size": passes_from(by_size),
                "by_size": {str(n): v for n, v in by_size.items()},
            }
            for t, by_size in tests.items()
        },
        "units": [cell(u) for u in units.values()],
        "processor_seconds": sum(u["processor_seconds"] for u in units.values()),
        "units_code_sha256": next(iter(units.values()))["code_sha256"],
        "combined_by_code_sha256": code(),
    }


# ---------------------------------------------------------------- plan section 2
PAGE_TABLE_2: dict[str, tuple[float, float]] = {
    "ANSR-ABSLDEC": (1.11, 1.32),
    "ANSR-ABSLOCB": (1.12, 1.82),
    "ANSR-ABSLSHC": (1.47, 1.81),
    "ANSR-DEEPCON": (1.09, 1.17),
    "ANSR-HOTSPOT": (1.83, 1.93),
    "ANSR-OCEANBD": (1.71, 2.13),
    "ANSR-SHALCON": (1.23, 1.45),
    "SCR-GENERIC": (1.38, 1.86),
    "SOR-GENERIC": (2.03, 2.03),
    "SZ-GENERIC": (1.20, 1.52),
    "SZ-INLBACK": (1.20, 1.48),
    "SZ-ONSHORE": (1.13, 1.42),
    "SZ-OUTERTR": (1.07, 1.48),
}
"""Page et al. (2016), Table 2: the median difference between a mainshock and its largest
aftershock in ten days, from the most likely ``a`` and from the distribution of ``a``."""

# Points and region names printed by the USGS software's own unit test, outside California:
# deployment/unittest/configs/rj01.txt of opensha/opensha-oaf (CC0-1.0), commit
# 287978f775f757f43da83e3bc6b7e4b621189c74. Latitude, longitude, depth, region. Not earthquakes.
REGION_POINTS: tuple[tuple[float, float, float, str], ...] = (
    (56.0464, -149.0728, 25.0, "SZ (outer-trench)"),
    (56.0464, 210.9272, 25.0, "SZ (outer-trench)"),
    (56.0464, 210.9272, 20.0, "SZ (outer-trench)"),
    (56.0464, 210.9272, 15.0, "SZ (outer-trench)"),
    (56.0464, 210.9272, 10.0, "SZ (outer-trench)"),
    (56.0464, 210.9272, 5.0, "SZ (outer-trench)"),
    (56.0464, 210.9272, 0.0, "SZ (outer-trench)"),
    (28.2305, 84.7314, 8.22, "ACR (deep)"),
    (35.0, -50.0, 7.0, "SOR (generic)"),
    (64.8434, -147.7452, 15.0, "ACR shallow (above slab)"),
    (58.2022, -134.7586, 15.0, "ACR (shallow)"),
    (54.1402, -165.8121, 15.0, "SZ (generic)"),
    (21.307, -157.8597, 15.0, "ACR (hot spot)"),
    (18.399, -66.098, 15.0, "SZ (generic)"),
    (13.4172, 144.7492, 15.0, "SZ (on-shore)"),
    (15.0207, 145.6244, 15.0, "SZ (on-shore)"),
    (-14.2817, -170.7003, 15.0, "ACR (hot spot)"),
    (29.7531, -95.3778, 15.0, "SCR (generic)"),
    (41.8768, -87.6411, 15.0, "SCR (generic)"),
    (47.6042, -122.3369, 15.0, "SZ (on-shore)"),
    (25.7653, -80.2012, 15.0, "SCR (generic)"),
    (42.3628, -71.0586, 15.0, "SCR (generic)"),
    (38.0, 80.0, 15.0, "ACR deep (above slab)"),
    (-15.0, 175.0, 15.0, "ACR oceanic boundary (above slab)"),
    (60.0, -175.0, 15.0, "ACR shallow (above slab)"),
    (32.0, 100.0, 15.0, "ACR (deep)"),
    (-45.0, 70.0, 15.0, "ACR (hot spot)"),
    (-65.0, 175.0, 15.0, "ACR (oceanic boundary)"),
    (68.0, -175.0, 15.0, "ACR (shallow)"),
    (0.0, -70.0, 15.0, "SCR (above slab)"),
    (40.0, -90.0, 15.0, "SCR (generic)"),
    (-2.0, 158.0, 15.0, "SOR (above slab)"),
    (35.0, -140.0, 15.0, "SOR (generic)"),
    (-6.0, 156.0, 15.0, "SZ (generic)"),
    (18.0, 145.0, 15.0, "SZ (inland/back-arc)"),
    (45.0, -123.0, 15.0, "SZ (on-shore)"),
    (50.0, -150.0, 15.0, "SZ (outer-trench)"),
)
REGION_NAMES = (
    "ACR (deep)",
    "ACR (hot spot)",
    "ACR (oceanic boundary)",
    "ACR (shallow)",
    "ACR deep (above slab)",
    "ACR oceanic boundary (above slab)",
    "ACR shallow (above slab)",
    "SCR (above slab)",
    "SCR (generic)",
    "SOR (above slab)",
    "SOR (generic)",
    "SZ (generic)",
    "SZ (inland/back-arc)",
    "SZ (on-shore)",
    "SZ (outer-trench)",
)
"""In the order of TectonicRegimeTable.java, which the file's numbers refer to."""
ROWS, COLUMNS = 3601, 7201
MINUTES_30 = 1.0 / 48.0
SUBDUCTION = "SZ-GENERIC"


@functools.cache
def cut_weights(region: str, magnitude: float, cut: float) -> FloatArray:
    """Without the dropping of small weights, which moves no chance by more than 0.6 %."""
    return weights(region, magnitude, cut=cut, drop=False)


def over_the_mix(of: Callable[[str, float], float], lowest: float = 6.0) -> float:
    """Mean over the paper's mix of regions and the plain magnitude law from ``lowest`` to 9.4."""
    tenths = np.arange(round(lowest * 10), 95)
    law = 10.0 ** (-(tenths - tenths[0]) / 10.0)
    law = law / law.sum()
    whole = sum(REGION_WEIGHTS.values())
    return float(
        sum(
            n / whole * sum(q * of(r, m / 10.0) for q, m in zip(law, tenths, strict=True))
            for r, n in REGION_WEIGHTS.items()
        )
    )


def chance_in(start: float, end: float, share: float = 1.0) -> Callable[[str, float], float]:
    """The software's chance for another window; ``share`` for strictly larger ones alone."""

    def of(region: str, magnitude: float) -> float:
        rate = share * lam(region, A_GRID, start, end)
        return float(np.sum(weights(region, magnitude) * -np.expm1(-rate)))

    return of


def point_chance(region: str, a: float) -> float:
    return float(-np.expm1(-lam(region, a)))


def three_readings() -> list[dict[str, Any]]:
    rows = (("SZ-GENERIC", 6.0), ("SZ-GENERIC", 7.0), ("ANSR-SHALCON", 6.0), ("ANSR-OCEANBD", 6.0))
    made = []
    for region, magnitude in rows:
        row = GENERIC_RJ[region]
        mean = point_chance(region, row.a_mean)
        likely = point_chance(region, row.a_max_likelihood)
        averaged = p(region, magnitude)
        made.append(
            {
                "region": region,
                "magnitude": magnitude,
                "at_mean_a": mean,
                "at_most_likely_a": likely,
                "as_the_software_averages": averaged,
                "over_mean_a": averaged / mean,
                "over_most_likely_a": averaged / likely,
            }
        )
    return made


def median_differences(region: str) -> tuple[float, float, float]:
    """How far below the mainshock its largest aftershock lies in half the sequences: at the most
    likely ``a``, over the distribution of ``a`` (the table's one sigma, uncut, as in the paper),
    and at the mean ``a``."""
    row = GENERIC_RJ[region]

    def at(a: float) -> float:
        return math.log10(math.log(2.0) / float(lam(region, a)))

    x = np.linspace(-10.0, 10.0, 20001)
    w = np.exp(-x * x / 2.0)
    w = w / w.sum()
    rate = lam(region, row.a_mean + row.a_sigma * x)
    lo, hi = 0.0, 4.0
    for _ in range(60):
        mid = (lo + hi) / 2.0
        if float(np.sum(w * np.exp(-rate * 10.0**mid))) > 0.5:
            lo = mid
        else:
            hi = mid
    return at(row.a_max_likelihood), lo, at(row.a_mean)


def known_answers() -> dict[str, Any]:
    ours = {r: median_differences(r) for r in REGIONS}
    gaps = {
        "most_likely_a": [ours[r][0] - PAGE_TABLE_2[r][0] for r in REGIONS],
        "distribution_of_a": [ours[r][1] - PAGE_TABLE_2[r][1] for r in REGIONS],
        "mean_a_against_their_distribution": [ours[r][2] - PAGE_TABLE_2[r][1] for r in REGIONS],
    }
    return {
        "published": "Page et al. (2016), Table 2",
        "rows": [
            {
                "region": r,
                "most_likely_a": {"published": PAGE_TABLE_2[r][0], "ours": ours[r][0]},
                "distribution_of_a": {"published": PAGE_TABLE_2[r][1], "ours": ours[r][1]},
                "ours_at_mean_a": ours[r][2],
            }
            for r in REGIONS
        ],
        "largest_difference": {k: max(abs(x) for x in v) for k, v in gaps.items()},
        "mean_difference": {k: sum(v) / len(v) for k, v in gaps.items()},
    }


def selection(cut: float, share: float) -> dict[str, float]:
    """The chance before Page's selection over the chance after it, where the Gaussian stops at
    ``cut`` and a sequence was left out for a follower of ``share`` times the rate."""

    def before(region: str, magnitude: float) -> float:
        rate = lam(region, A_GRID)
        return float(
            np.sum(tilted(cut_weights(region, magnitude, cut), rate, share) * -np.expm1(-rate))
        )

    def after(region: str, magnitude: float) -> float:
        rate = lam(region, A_GRID)
        return float(np.sum(cut_weights(region, magnitude, cut) * -np.expm1(-rate)))

    return {
        "cut": cut,
        "over_the_mix": over_the_mix(before) / over_the_mix(after),
        "subduction_M6": before(SUBDUCTION, 6.0) / after(SUBDUCTION, 6.0),
    }


def stack_bound() -> dict[str, float]:
    """A chance cannot exceed the mean number; the paper's stacked fit gives this mean number."""

    def stacked(region: str, _: float) -> float:
        return float(lam(region, GENERIC_RJ[region].a_max_likelihood))

    each = weights(SUBDUCTION, 6.0) * -np.expm1(-lam(SUBDUCTION, A_GRID))
    return {
        "subduction_M6_stacked_mean_number": stacked(SUBDUCTION, 6.0),
        "subduction_M6_chance": p(SUBDUCTION, 6.0),
        "subduction_M6_share_from_a_above_minus_1.5": float(each[A_GRID > -1.5].sum() / each.sum()),
        "mix_stacked_mean_number": over_the_mix(stacked),
        "mix_chance": over_the_mix(p),
    }


def regions_of(text: str) -> Callable[[float, float], str]:
    """A reader of TectonicRegimeTable.dat, from the format described in TectonicRegimeTable.java:
    15 counts, then for each row of latitude the number of runs, where each starts, and whose each
    is."""
    numbers = np.array(text.split(), dtype=np.int64)
    at, rows = len(REGION_NAMES), []
    for _ in range(ROWS):
        n = int(numbers[at])
        rows.append((numbers[at + 1 : at + 1 + n], numbers[at + 1 + n : at + 1 + 2 * n]))
        at += 1 + 2 * n
    if at != len(numbers) or int(numbers[: len(REGION_NAMES)].sum()) != ROWS * COLUMNS:
        msg = "the regime table does not have the format TectonicRegimeTable.java describes"
        raise RefusedError(msg)

    def region(latitude: float, longitude: float) -> str:
        row = math.floor((latitude + 90.0) / 180.0 * (ROWS - 1) + 0.5)
        around = (longitude + 180.0) % 360.0
        starts, whose = rows[min(max(row, 0), ROWS - 1)]
        column = math.floor(around / 360.0 * (COLUMNS - 1) + 0.5)
        return REGION_NAMES[int(whose[np.searchsorted(starts, column, side="right") - 1])]

    return region


def region_check(path: Path | None) -> dict[str, Any] | str:
    if path is None:
        return "not run here"
    raw = path.read_bytes()
    region = regions_of(raw.decode("ascii"))
    wrong = [
        {"latitude": y, "longitude": x, "expected": name, "read": region(y, x)}
        for y, x, _, name in REGION_POINTS
        if region(y, x) != name
    ]
    return {
        "file": "TectonicRegimeTable.dat, opensha/opensha-oaf, CC0-1.0, not committed here",
        "sha256": hashlib.sha256(raw).hexdigest(),
        "bytes": len(raw),
        "points": len(REGION_POINTS),
        "returned_as_expected": len(REGION_POINTS) - len(wrong),
        "wrong": wrong,
    }


def reference_figures(regime_table: Path | None = None) -> dict[str, Any]:
    """Every figure of plan section 2."""
    cuts: Sequence[float] = (-0.5, -0.8, -1.0)
    return {
        "label": "computed from a published table; no earthquake is read",
        "plan": "experiments/_larger-aftershock-chance/plan.md, section 2",
        "three_readings": three_readings(),
        "mix_mean_chance": {
            "ten_days_from_the_origin": over_the_mix(chance_in(0.0, WINDOW_DAYS)),
            "a_week_from_the_origin": over_the_mix(chance_in(0.0, 7.0)),
            "a_week_from_thirty_minutes": over_the_mix(chance_in(MINUTES_30, 7.0 + MINUTES_30)),
        },
        "known_answers": known_answers(),
        "felzer_2004_window": {
            "published_share": 0.0238,
            "two_days_strictly_larger_from_M6.0": over_the_mix(
                chance_in(0.0, 2.0, STRICTLY_LARGER)
            ),
            "two_days_strictly_larger_from_M5.6": over_the_mix(
                chance_in(0.0, 2.0, STRICTLY_LARGER), 5.6
            ),
        },
        "selection": {
            "larger": [selection(c, STRICTLY_LARGER) for c in cuts],
            "equal_or_larger": [selection(c, 1.0) for c in cuts],
            "larger_with_the_softwares_dropping": {
                "over_the_mix": over_the_mix(corrected_p) / over_the_mix(p),
                "subduction_M6": corrected_p(SUBDUCTION, 6.0) / p(SUBDUCTION, 6.0),
            },
        },
        "stack_bound": stack_bound(),
        "region_of_a_place": region_check(regime_table),
        "code_sha256": code(),
    }

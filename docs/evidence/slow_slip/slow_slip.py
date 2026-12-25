"""The numbers behind docs/SLOW_SLIP_FEASIBILITY.md. One script, two commands, two outputs.

    cd docs/evidence/slow_slip
    python slow_slip.py catalogue <dir> > catalogue.md
    python slow_slip.py simulate > simulations.md

`catalogue` reads published event lists (dates, centroids, magnitudes; ALREADY SEEN) and prints
derived figures only: the source states no data licence, so its rows are not reprinted. <dir> holds
the three files named in SOURCES, which are checked by sha256.

`simulate` is SYNTHETIC. Its only empirical inputs are the interval statistics and the onset lags
that `catalogue` prints. Nothing here reads a waveform or a spectrum, or fits a model to data.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import math
import statistics as st
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np
import scipy
from numpy.typing import NDArray
from scipy import stats
from scipy.special import log_ndtr

Array = NDArray[Any]

# ------------------------------------------------------------------------------------- catalogue

SOURCES = {  # https://github.com/gcostantino/sse-cascadia, directory catalogues/
    "0.07": "3f6fe212a85a5eb148fe971dbfa82caed103de292c594b06ab1bfa742f41f549",
    "0.3": "505aa61a0fda3d161c3f8ccb3624c35ee8a89a754d9ef515a25d7db64e5b2a7c",
    "0.5": "d0d820d86d11bd6ea846e9a83d2db3b7917886700bec4c15a5ad59b3ca3eb97a",
}
CUT = dt.date(2018, 1, 1)
RECENT = dt.date(2019, 1, 1)  # the 2018 episodes were in the original study's test set
B001 = (48.043072, -123.131409)  # Olympic Peninsula, the paper's best station (FDSN metadata)
B926 = (48.820202, -124.131203)  # Vancouver Island (FDSN metadata)
# Port Angeles entries of the University of Washington list (Schmidt and Gao), year and month.
# https://faculty.washington.edu/dasc/site/research:catalog, CC BY-SA 4.0. The Mw 6.0 entry of
# 2004-01 is held apart because the text quotes the figures with and without it.
UW_ONSETS = [
    (1998, 7), (1999, 8), (2000, 12), (2002, 2), (2003, 2), (2004, 7),
    (2005, 9), (2007, 1), (2008, 5), (2009, 4), (2010, 8),
]  # fmt: skip
UW_SMALL = (2004, 1)


@dataclass(frozen=True)
class Row:
    """One catalogue row: a slip episode as the source lists it."""

    onset: dt.date
    end: dt.date
    lat: float
    lon: float
    mw: float

    def km(self, station: tuple[float, float]) -> float:
        east = (self.lon - station[1]) * math.cos(math.radians(station[0]))
        return 111.2 * math.hypot(self.lat - station[0], east)

    @property
    def segment(self) -> str:
        """The study's latitude cut, not the catalogue authors'."""
        return "north" if self.lat >= 47 else ("central" if self.lat >= 43.5 else "south")


@dataclass
class Episode:
    """Rows joined because each starts soon after the previous one ends."""

    rows: list[Row]
    end: dt.date

    @property
    def onset(self) -> dt.date:
        return self.rows[0].onset

    def km(self, station: tuple[float, float]) -> float:
        return min(row.km(station) for row in self.rows)


def load(directory: Path, threshold: str) -> list[Row]:
    path = directory / f"sse_catalogue_thresh_{threshold}.txt"
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCES[threshold]:
        raise SystemExit(f"{path} is not the version used here (sha256 {SOURCES[threshold]})")
    rows = []
    for line in raw.decode().splitlines():
        cells = line.split(",")
        if not cells[0].strip().isdigit():
            continue  # header
        onset, end = (dt.date(*map(int, cell.split())) for cell in cells[1:3])
        rows.append(Row(onset, end, float(cells[4]), float(cells[3]), float(cells[6])))
    return sorted(rows, key=lambda row: row.onset)


def merge(rows: list[Row], gap: int) -> list[Episode]:
    """Join a row to the episode before it when it starts within `gap` days of that one's end."""
    episodes: list[Episode] = []
    for row in rows:
        if episodes and (row.onset - episodes[-1].end).days <= gap:
            episodes[-1].rows.append(row)
            episodes[-1].end = max(episodes[-1].end, row.end)
        else:
            episodes.append(Episode([row], row.end))
    return episodes


def intervals(days: list[float]) -> str:
    """Number, mean and coefficient of variation of a list of intervals, as table cells."""
    if len(days) < 2:
        return f"{len(days)} | |"
    return f"{len(days)} | {st.mean(days):.0f} | {st.stdev(days) / st.mean(days):.2f}"


def gaps(items: Sequence[Row | Episode]) -> list[float]:
    return [(b.onset - a.onset).days for a, b in pairwise(items)]


def lags(strict: list[Row], sensitive: list[Row]) -> list[int]:
    """Days by which each strict row starts after the earliest sensitive row that overlaps it."""
    out = []
    for row in strict:
        starts = [
            other.onset
            for other in sensitive
            if other.onset <= row.onset <= other.end and abs(other.lat - row.lat) < 1.5
        ]
        if not starts:
            raise ValueError(
                "a strict row has no overlapping sensitive row; decide how to count it"
            )
        out.append((row.onset - min(starts)).days)
    return out


def coincidences(
    first: list[Row], second: list[Row], start: dt.date, window: int
) -> tuple[int, float]:
    """`second` onsets within `window` days of a `first` onset: seen, and expected by chance.

    By chance means placed uniformly between `start` and the cut.
    """
    length = (CUT - start).days
    seen = sum(any(abs((a.onset - b.onset).days) <= window for a in first) for b in second)
    covered = {
        (row.onset - start).days + shift for row in first for shift in range(-window, window + 1)
    }
    share = len([day for day in covered if 0 <= day < length]) / length
    return seen, share * len(second)


def catalogue(directory: Path) -> None:
    rows = {threshold: load(directory, threshold) for threshold in SOURCES}
    north = [row for row in rows["0.3"] if row.segment == "north" and row.mw >= 6.0]
    print(
        "# Catalogue figures behind SLOW_SLIP_FEASIBILITY.md (ALREADY SEEN)\n\n"
        "Written by `slow_slip.py catalogue`; do not edit. Source: Costantino et al. (2026), "
        "slip threshold 0.3 unless stated, 2007 to 2022-09. North means a centroid at or above "
        "47 N. An episode joins rows that start within the merge gap of the previous row's end.\n"
    )
    print_intervals(rows["0.3"], north)
    print_places(merge(north, 15))
    print_sensitivity(rows, north)
    print_lags(north, rows["0.07"])
    print_segments([row for row in rows["0.3"] if row.onset < CUT])
    print_projection(rows["0.3"], merge(north, 15))


def print_intervals(every: list[Row], north: list[Row]) -> None:
    print("## Intervals between onsets before 2018, and episodes since\n")
    print("| Unit | Merge gap (d) | Intervals | Mean (d) | CV | In 2018 | 2019 to 2022-09 |")
    print("|---|---|---|---|---|---|---|")

    def line(name: str, gap: str, items: Sequence[Row | Episode]) -> None:
        old = [item for item in items if item.onset < CUT]
        recent = sum(item.onset >= RECENT for item in items)
        year = len(items) - len(old) - recent
        print(f"| {name} | {gap} | {intervals(gaps(old))} | {year} | {recent} |")

    line("B: north, Mw 6.3+", "none", [row for row in north if row.mw >= 6.3])
    line("C: north, Mw 6.0+", "none", north)
    for gap in (15, 30):
        line("C: north, Mw 6.0+", str(gap), merge(north, gap))
    for gap in (7, 15, 30):
        line("whole margin, all rows", str(gap), merge(every, gap))
    monthly = merge(north, 30)
    for radius in (60, 80, 105, 130):
        near = [episode for episode in monthly if episode.km(B001) <= radius]
        line(f"N: a north row within {radius} km of B001", "30", near)

    def uw(months: list[tuple[int, int]]) -> str:
        count = [12 * year + month for year, month in sorted(months)]
        return intervals([30.44 * (b - a) for a, b in pairwise(count)])

    print(
        "\n## Unit A: University of Washington list, Port Angeles, 1998 to 2010 (month resolution)"
    )
    print("\n| Entries | Intervals | Mean (d) | CV |\n|---|---|---|---|")
    print(f"| without the Mw 6.0 entry of 2004-01 | {uw(UW_ONSETS)} |")
    print(f"| all | {uw([*UW_ONSETS, UW_SMALL])} |")


def print_places(episodes: list[Episode]) -> None:
    print("\n## Where the northern episodes are (merged at 15 days, distance to the nearest row)\n")
    print("| Onset | km from B001 | km from B926 |\n|---|---|---|")
    for episode in episodes:
        if episode.onset >= RECENT:
            spread = sorted(round(row.km(B001)) for row in episode.rows)
            print(
                f"| {episode.onset} | {' and '.join(map(str, spread))} | {episode.km(B926):.0f} |"
            )
    old = [episode.km(B001) for episode in episodes if episode.onset < CUT]
    between = sorted(round(km) for km in old if 80 < km <= 105)
    far = sorted(round(km) for km in old if km > 105)
    print(f"\nBefore 2018, episodes 80 to 105 km from B001: {between}; farther: {far}.")


def print_sensitivity(rows: dict[str, list[Row]], north: list[Row]) -> None:
    every = rows["0.3"]
    fortnight = merge(north, 15)
    print("\n## What the counts depend on\n")
    sizes = ", ".join(
        f"{sum(r.segment == 'north' and r.mw >= 6.3 and r.onset >= CUT for r in listed)} at {name}"
        for name, listed in rows.items()
    )
    print(f"- Northern rows of Mw 6.3 or larger since 2018-01-01, by threshold: {sizes}.")
    joined = ", ".join(f"{len(merge(every, gap))} at {gap} days" for gap in (0, 7, 15, 30))
    print(f"- All {len(every)} rows, merged: {joined}.")
    late = [
        f"{(b.onset - a.end).days} days ({b.onset:%Y-%m})"
        for a, b in pairwise(fortnight)
        if (b.onset - a.end).days <= 30
    ]
    print(f"- Pairs joined by a 30-day merge and not by a 15-day one: {', '.join(late)} apart.")
    for gap in (15, 30):
        merged = merge(north, gap)
        summer = [str(episode.onset) for episode in merged if episode.onset.month in (6, 7)]
        print(
            f"- Merged at {gap} days, {len(summer)} of {len(merged)} northern episodes start in "
            f"June or July{': ' + ', '.join(summer) if summer else ''}."
        )


def print_lags(north: list[Row], sensitive: list[Row]) -> None:
    print("\n## How late the stricter threshold dates an onset (rows before 2018 only)\n")
    found = lags([row for row in north if row.onset < CUT], sensitive)
    print(
        "Days from the start of the earliest overlapping threshold-0.07 row (within 1.5 degrees of "
        f"latitude) to the threshold-0.3 onset, northern Mw 6.0+ rows: {found}. Median "
        f"{st.median(found):.0f}; more than 7 days in {sum(lag > 7 for lag in found)} of "
        f"{len(found)}. The simulations use these with the {max(found)}-day value left out."
    )
    if sorted(found)[:-1] != sorted(LAGS):
        raise ValueError("the lags used by `simulate` are not the ones measured here")


def print_segments(before: list[Row]) -> None:
    print("\n## Do segments start together? (rows before 2018 only)\n")
    parts = {
        name: [row for row in before if row.segment == name]
        for name in ("north", "central", "south")
    }
    for name in ("central", "south"):
        seen, expected = coincidences(parts["north"], parts[name], before[0].onset, 30)
        print(
            f"- {name} onsets within 30 days of a northern one: {seen} of {len(parts[name])}, "
            f"{expected:.1f} expected by chance."
        )


def print_projection(every: list[Row], episodes: list[Episode]) -> None:
    print("\n## Northern episodes by the end of 2026, if a past rate continued from 2019\n")
    recent = sum(episode.onset >= RECENT for episode in episodes)
    observed = (max(row.onset for row in every) - RECENT).days / 365.25
    earlier = sum(episode.onset < CUT for episode in episodes)
    print(
        f"{8 * recent / observed:.1f} at the 2019 to 2022-09 rate, "
        f"{8 * earlier / 11:.1f} at the 2007 to 2017 rate (merged at 15 days). A projection, "
        "not a count."
    )


# ------------------------------------------------------------------------------------ simulation

CLOCKS = {  # mean interval (days), coefficient of variation, simulated cycles
    "N": (409, 0.10, 8000),
    "A": (441, 0.14, 8000),
    "C": (265, 0.55, 12000),
}
PRECURSORS = {  # share of onsets preceded, mean lead (days), share of other days falsely on
    "reliable weeks": (0.95, 30, 0.02),
    "weeks": (0.8, 30, 0.05),
    "two weeks": (0.8, 14, 0.03),
    "build-up": (0.8, 100, 0.10),
    "none": (1.0, 1, 0.02),  # on from one day before slip: "an episode is in progress"
}
TREMOR = (0.9, 5, 0.03)
LAGS = [0, 4, 4, 8, 1, 6, 9, 3, 0, 5, 20, 0, 7, 3]  # printed by `catalogue`
TAIL = 15  # days of the episode during which both states stay on
UNSCORED = 25  # days after a labelled onset that are not scored: the episode plus ten days
NS = (3, 5, 6, 10, 12, 15, 20, 30)


def bpt_survival(mean: float, cv: float, days: int) -> Array:
    """Brownian-passage-time survival at 0, 1, ... `days` days after an onset."""
    lam = mean / cv**2
    t = np.arange(0, days + 1, dtype=float)
    t[0] = 1e-9
    a = np.sqrt(lam / t) * (t / mean - 1.0)
    b = -np.sqrt(lam / t) * (t / mean + 1.0)
    cdf = np.exp(log_ndtr(a)) + np.exp(2 * lam / mean + log_ndtr(b))
    return np.clip(1.0 - cdf, 0.0, 1.0)


def bpt_daily(mean: float, cv: float, days: int) -> Array:
    """The clock: chance of an onset on each day, given none since the last."""
    survival = bpt_survival(mean, cv, days + 1)
    known = survival[:-1] > 1e-10
    p = np.where(known, (survival[:-1] - survival[1:]) / np.maximum(survival[:-1], 1e-300), 0.0)
    last = int(np.nonzero(known)[0].max())
    p[last + 1 :] = p[last]
    return np.clip(p, 1e-9, 0.5)


def state(
    days: int, onsets: Array, precursor: tuple[float, float, float], rng: np.random.Generator
) -> Array:
    """A binary daily state: on before some onsets and through each such episode; at times false."""
    share, lead_mean, false_share = precursor
    on = np.zeros(days, bool)
    lead = np.maximum(1, np.rint(rng.gamma(4.0, lead_mean / 4.0, len(onsets)))).astype(int)
    hit = rng.random(len(onsets)) < share
    for onset, length in zip(onsets[hit], lead[hit], strict=True):
        on[max(0, onset - length) : onset + TAIL] = True
    count = int(false_share * days / (lead_mean + TAIL))
    starts = rng.integers(0, days, count)
    lengths = np.maximum(1, np.rint(rng.gamma(4.0, lead_mean / 4.0, count))).astype(int) + TAIL
    for start, length in zip(starts, lengths, strict=True):
        on[start : start + length] = True
    return on


def learn(  # noqa: PLR0917
    y: Array, age: Array, seen: Array, clock: Array, train: Array, states: int
) -> Array:
    """Onset frequency by (age bin, state) on training days, shrunk to clock times state factor."""
    key = np.minimum(age // 10, 400) * states + seen
    size = 401 * states
    events = np.bincount(key[train], weights=y[train], minlength=size)
    days = np.bincount(key[train], minlength=size).astype(float)
    expected = np.bincount(key[train], weights=clock[train], minlength=size)
    factor = state_factors(y, seen, clock, train, states)
    prior = np.where(days > 0, expected / np.maximum(days, 1), 0.0)
    prior = prior * factor[np.arange(size) % states]
    p = (events + 200.0 * prior) / (days + 200.0)
    return np.clip(p[key], 1e-9, 0.999)


def learn_from_few(  # noqa: PLR0917
    y: Array, age: Array, seen: Array, clock: Array, train: Array, states: int
) -> Array:
    """The clock times one factor per state: all that a dozen cycles can support."""
    del age
    return np.clip(clock * state_factors(y, seen, clock, train, states)[seen], 1e-9, 0.999)


def state_factors(y: Array, seen: Array, clock: Array, train: Array, states: int) -> Array:
    return np.array(
        [
            (y[train & (seen == s)].sum() + 1.0) / (clock[train & (seen == s)].sum() + 1.0)
            for s in range(states)
        ]
    )


def log_score(y: Array, p: Array) -> Array:
    return y * np.log(p) + (1 - y) * np.log1p(-p)


@dataclass(frozen=True)
class Case:
    """One simulated world and the way it is forecast."""

    clock: str
    precursor: str
    lead: int = 7
    error: float = 5.5  # Laplace scale of the onset-date error, days
    late: bool = False  # date onsets late, by a lag drawn from LAGS, instead
    learned_from: int = 0  # cycles the models learn from; 0 means half of all simulated cycles
    seed: int = 31


def world(case: Case, rng: np.random.Generator) -> tuple[Array, Array, Array]:
    """Labelled onsets, and the daily energy and tremor states."""
    mean, cv, cycles = CLOCKS[case.clock]
    gap = np.maximum(30, np.rint(rng.wald(mean, mean / cv**2, cycles))).astype(np.int64)
    onsets = np.cumsum(gap)
    days = int(onsets[-1]) + 80
    energy = state(days, onsets, PRECURSORS[case.precursor], rng)
    tremor = state(days, onsets, TREMOR, rng)
    labels = onsets.copy()
    if case.error > 0:
        labels = labels + np.rint(rng.laplace(0, case.error, cycles)).astype(np.int64)
    if case.late:
        labels = labels + rng.choice(np.asarray(LAGS, dtype=np.int64), cycles)
    labels = np.unique(np.maximum.accumulate(np.maximum(labels, 1)))
    return labels[labels < days - 1], energy, tremor


def gains(case: Case) -> dict[str, Array]:
    """Per-cycle log-score differences: M1 over B1, M2 over B2, B2 over B1."""
    rng = np.random.default_rng(case.seed)
    labels, energy, tremor = world(case, rng)
    previous, following = labels[:-1], labels[1:]
    length = np.maximum(0, following - previous - UNSCORED - case.lead + 1)
    cycle = np.repeat(np.arange(len(previous)), length)
    age = np.arange(int(length.sum())) - np.repeat(np.cumsum(length) - length, length)
    age = age + UNSCORED + case.lead
    day = previous[cycle] + age
    y = (day == following[cycle]).astype(float)
    mean, cv, _ = CLOCKS[case.clock]
    clock = bpt_daily(mean, cv, int(age.max()) + 5)[age]
    e = energy[day - case.lead].astype(np.int64)
    t = tremor[day - case.lead].astype(np.int64)

    cycles = len(labels) - 1
    train_cycles = case.learned_from or cycles // 2
    block = train_cycles + 15 if case.learned_from else cycles
    learner = learn_from_few if case.learned_from else learn
    first = np.searchsorted(cycle, np.arange(cycles + 1))
    out: dict[str, list[Array]] = {"M1-B1": [], "M2-B2": [], "B2-B1": []}
    for start in range(0, cycles // block * block, block):
        part = slice(first[start], first[start + block])
        inside = cycle[part] - start
        train = inside < train_cycles

        def score(seen: Array, states: int, part: slice = part, train: Array = train) -> Array:
            return log_score(y[part], learner(y[part], age[part], seen, clock[part], train, states))

        b1 = score(np.zeros_like(e[part]), 1)
        m1 = score(e[part], 2)
        b2 = score(t[part], 2)
        m2 = score(t[part] * 2 + e[part], 4)
        scored = length[start + train_cycles : start + block] > 0
        for name, difference in (("M1-B1", m1 - b1), ("M2-B2", m2 - b2), ("B2-B1", b2 - b1)):
            total = np.bincount(
                inside[~train] - train_cycles,
                weights=difference[~train],
                minlength=block - train_cycles,
            )
            out[name].append(total[scored])
    return {name: np.concatenate(parts) for name, parts in out.items()}


def t_statistic(x: Array, n: int) -> Array:
    return x.mean(1) / (x.std(1, ddof=1) / math.sqrt(n) + 1e-12)


def summarise(d: Array, rng: np.random.Generator) -> dict[str, Any]:
    """How often samples of n cycles drawn from `d` lead to each decision."""
    gain = float(d.mean())
    by_n = {}
    for n in NS:
        x = rng.choice(d, (20000, n))
        null = t_statistic(rng.choice(d - gain, (20000, n)), n)
        t = t_statistic(x, n)
        upper = x.mean(1) + stats.t.ppf(0.975, n - 1) * x.std(1, ddof=1) / math.sqrt(n)
        by_n[n] = {
            "power05": float((t > stats.t.ppf(0.95, n - 1)).mean()),
            "power01": float((t > stats.t.ppf(0.99, n - 1)).mean()),
            "level05": float((null > stats.t.ppf(0.95, n - 1)).mean()),
            "level01": float((null > stats.t.ppf(0.99, n - 1)).mean()),
            "not_above_zero": float((x.mean(1) <= 0).mean()),
            "excluded": float((upper < gain).mean()),
        }
    enough = None
    for n in [*range(3, 61), *range(65, 201, 5)]:
        t = t_statistic(rng.choice(d, (4000, n)), n)
        if (t > stats.t.ppf(0.99, n - 1)).mean() >= 0.8:
            enough = n
            break
    return {"gain": gain, "by_n": by_n, "n80": enough}


def evaluate(case: Case) -> dict[str, dict[str, Any]]:
    rng = np.random.default_rng(case.seed + 1000)
    return {name: summarise(d, rng) for name, d in gains(case).items()}


SECTIONS: dict[str, list[Case]] = {
    "Seven-day lead": [Case(clock, name) for clock in CLOCKS for name in list(PRECURSORS)[:4]],
    "Seven-day lead, second seed": [Case(clock, "reliable weeks", seed=41) for clock in ("N", "C")],
    "Fourteen-day lead": [
        Case(clock, name, lead=14) for clock in ("N", "C") for name in list(PRECURSORS)[:3]
    ],
    "Seven-day lead, models learned from 14 cycles": [
        Case(clock, "reliable weeks", learned_from=14) for clock in ("N", "C")
    ],
    "Day of onset, exact dates (the roadmap's rule)": [
        Case("A", name, lead=0, error=0) for name in ("reliable weeks", "weeks", "build-up")
    ],
    "No precursor, exact dates": [Case(clock, "none", error=0) for clock in ("N", "C")],
    "No precursor, onsets dated late": [
        Case(clock, "none", lead=lead, error=0, late=True)
        for clock in ("N", "C")
        for lead in (7, 14, 21)
    ],
}


def clock_correlation(mean: float, cv: float) -> tuple[float, float, float]:
    """Correlation of the clock's expected remaining time with the true one: median, 5 %, 95 %.

    Over spans of 2,374 days, about the length of the published study's test half.
    """
    span = 2374
    rng = np.random.default_rng(5)
    gap = np.maximum(2, np.rint(rng.wald(mean, mean / cv**2, 6000))).astype(int)
    onsets = np.cumsum(gap)
    survival = bpt_survival(mean, cv, int(gap.max()) + 10)
    tail = np.cumsum(survival[::-1])[::-1]
    remaining = np.where(survival > 1e-10, tail / np.maximum(survival, 1e-300), 0.0)
    days = np.arange(int(onsets[-1]))
    index = np.searchsorted(onsets, days, side="left")
    truth = onsets[index] - days
    since = days - np.concatenate(([0], onsets))[index]
    estimate = remaining[np.minimum(since, len(remaining) - 1)]
    found = [
        np.corrcoef(truth[s : s + span], estimate[s : s + span])[0, 1]
        for s in range(0, len(days) - span, span)
    ]
    low, high = np.percentile(found, [5, 95])
    return float(np.median(found)), float(low), float(high)


def simulate() -> None:
    print(
        "# SYNTHETIC simulations behind SLOW_SLIP_FEASIBILITY.md\n\n"
        "Written by `slow_slip.py simulate`; do not edit. The worlds are invented; nothing here is "
        "evidence about any real signal. Method and names: sections 3 and 4 of that study. "
        "M1-B1 is energy added to the clock; M2-B2 is energy added to clock plus tremor; B2-B1 is "
        "tremor added to the clock. "
        "Gain is in nats per episode. `n for 0.8` is the smallest number of episodes with 80 % "
        "power at the nominal 0.01 level (`>200`: none up to 200). `Better average` is the share "
        "of samples whose mean gain is above zero. `Real level` is the share of samples of 3 to "
        "15 episodes rejected when the mean gain is removed and the shape kept, lowest and "
        "highest over the sample sizes. `Excluded` is the highest share of samples of 3 to 30 "
        "whose 95 % upper limit falls below the true gain (nominal 2.5 %). Power is a share of "
        "20,000 resamples of simulated cycles; a second seed moves it by at most 0.04. "
        f"numpy {np.__version__}, scipy {scipy.__version__}."
    )
    clocks = "; ".join(f"{k} {mean} d, CV {cv:.2f}" for k, (mean, cv, _) in CLOCKS.items())
    print(f"\nClocks: {clocks}.")
    for title, cases in SECTIONS.items():
        print(f"\n## {title}\n")
        print(
            "| Clock | Precursor | Lead (d) | Contrast | Gain "
            "| Power at 0.01: n = 3 | 6 | 12 | 15 | 30 | n for 0.8 "
            "| Power at 0.05: n = 3 | 15 | 30 | Better average: n = 3 | 5 "
            "| Real level at 0.01 (%) | at 0.05 (%) | Excluded (%) |"
        )
        print("|" + "---|" * 19)
        for case in cases:
            for name, result in evaluate(case).items():
                by_n = result["by_n"]
                cells = [case.clock, case.precursor, str(case.lead), name, f"{result['gain']:.2f}"]
                cells += [f"{by_n[n]['power01']:.2f}" for n in (3, 6, 12, 15, 30)]
                cells.append(str(result["n80"] or ">200"))
                cells += [f"{by_n[n]['power05']:.2f}" for n in (3, 15, 30)]
                cells += [f"{1 - by_n[n]['not_above_zero']:.2f}" for n in (3, 5)]
                for key in ("level01", "level05"):
                    level = [100 * by_n[n][key] for n in NS if n <= 15]
                    cells.append(f"{min(level):.1f} to {max(level):.1f}")
                cells.append(f"{100 * max(by_n[n]['excluded'] for n in NS):.1f}")
                print("| " + " | ".join(cells) + " |")
    print("\n## Correlation with days to the next onset that the clock alone reaches\n")
    print("| Mean interval (d) | CV | Median | 5 % | 95 % |\n|---|---|---|---|---|")
    for mean, cv in ((441, 0.14), (401, 0.23), (530, 0.39)):
        median, low, high = clock_correlation(mean, cv)
        print(f"| {mean} | {cv} | {median:.2f} | {low:.2f} | {high:.2f} |")


def main(arguments: list[str]) -> None:
    match arguments:
        case ["catalogue", directory]:
            catalogue(Path(directory))
        case ["simulate"]:
            simulate()
        case _:
            raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])

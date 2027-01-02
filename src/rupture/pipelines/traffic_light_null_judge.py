"""Judge the rows that the traffic-light null stored. SYNTHETIC only.

The statistics, marks and words are those of ``experiments/_traffic-light-null/plan.md``, sections
2, 5, 6, 8 and 9; the arrays read and the keys written those of ``formats.md`` beside it, sections
1, 4 and 5, as ``amendment-1.md`` completes them::

    python -m rupture.pipelines.traffic_light_null_judge judge --work DIR --evidence FILE \
        [--check check.json --recount recount.json --program-check FILE]
    python -m rupture.pipelines.traffic_light_null_judge tables --evidence FILE

``judge`` computes every key of section 5, over a million for each skeleton world, and writes them
all to ``judged-<skeleton>.npz`` in the work directory. The evidence file holds those a reader of
the results needs, rounded to 6 digits and limits to 4, as tables: a key is the name of a row, a
bar, and the name of a column. The names of its keys go to ``shown-keys.json`` in the work
directory, for the recount, which is then run as ::

    check_reference.py recount --work DIR --out recount.json \
        --keys DIR/shown-keys.json DIR/judged-GA.npz DIR/judged-GB.npz DIR/judged-GC.npz

and ``judge`` once more with its file. A mark whose file is not given is pending, and until K1 to
K6 have passed every word is withheld. ``--development`` judges a rehearsal on batches that are
never judged, and only into files outside the repository's record. Nothing here says whether the
published traffic light works: in these catalogues there is nothing for it to find.

``tables`` prints, from the evidence file alone: the headline probabilities with their words, the
other variants and values beside them, the words by size class, the shares of the named settings,
why rows have no value, the shares by size and by reference, the table beside the published one,
what a fault, the label and the short window add, the ranges over the open choices and arm X, the
real-time rules, and the sizes of a later test.
"""

from __future__ import annotations

import argparse
import functools
import itertools
import json
import math
import sys
import time
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy import stats
from scipy.special import gammaln

from rupture.domain.common import sha256_hex
from rupture.pipelines import waveform_null

FloatArray = npt.NDArray[np.float64]
BoolArray = npt.NDArray[np.bool_]
AnyArray = npt.NDArray[Any]
Columns = dict[str, AnyArray]

SYNTHETIC = "SYNTHETIC. No earthquake row was read. Nothing here is a statement about a real event."
PLAN = waveform_null.PLAN.parent / "_traffic-light-null"
PAGES = ("plan.md", "formats.md", "formats-k1.md")  # and every amendment-*.md
RECORD = PLAN.parents[1] / "docs/evidence"
SEED = (20270101, 112)
RESAMPLE, DRAWN_TABLES = 99, 98  # streams of this program; the study's are 0 to 5
RESAMPLES = 1000
FIRST_DEVELOPMENT_BATCH = 900

SKELETONS = ("GA", "GB", "GC")
WORLDS = ("W1", "W2a", "W2b", "W3", "W4a", "W4b", "W5", "W6a", "W6b", "PC", "PC2")
SETTINGS = {"K": (0, 1), "R": (1, 1), "A": (2, 0)}  # blind after a first event, after a mainshock
MAIN_BLINDS = {"1d": 2, "2d": 0}  # a named setting (by place) that has this mainshock blind time
REFERENCES = ("text", "program")
VALUES = ("all", "mean", "median", "first", "max", "maxg")
READINGS = {"program": (1, 0, 5), "text": (0, 0, 1)}  # reference, value of F and P, of A and B
VARIANTS = ("plain", "check", "careful", "careful+check")
BY_HAND = ("plain", "careful")
CLASSES = ("full", "small", "mid", "big", "all", "box", "pool")
STATS = ("red", "yellow", "green", "n", "usable")
N_POST = (400, 250)
BIG = 2000
TIMES = (1.0, 3.0, 10.0)
LEAST_ROWS, LEAST_B_ROWS = 100, 30
MANY_A, MANY_B = 25, 2  # mainshock rows of the published table: none followed, second events
LEAST_GREEN, MOST_RED = 18, 1  # of those 27 in the published table
FIRST_ROWS = ("F", "F0", "F1", "F2", "F3", "P", "P0", "P1", "P2", "P3")
ROWS = (*FIRST_ROWS, "A", "B", "M")
# What the evidence file shows of the twelve reference-and-value pairs; the last four of the main
# ones only in ``PM``
SHOWN_FIRST = ("program:all", "text:all")
SHOWN_MAIN = (
    "program:maxg", "text:mean", "text:median", "text:all", "text:max", "program:all",
)  # fmt: skip
READ_MAIN = SHOWN_MAIN[:2]
REASONS = {-1: "no reference", -2: "blind to the end", -3: "too few events", -4: "not linear"}

RED_FIRST, RED_SECOND, RARE, NOT_FOUND = "F1", "F3", 0.05, 0.001
TOO_FEW = "too few rows"
MADE_UP = (
    ((0.70, 0.02), (0.50, 0.10)),
    ((0.55, 0.05), (0.90, 0.00)),
    ((0.80, 0.01), (0.20, 0.30)),
)
TABLES_DRAWN = 200_000

ALPHA, ENOUGH = 0.025, 0.80
RATIOS, ODDS = (19, 30), (1, 2, 3, 5, 10)
HITS, ALARMS = (0.9, 0.75, 0.5), (0.04, 0.1, 0.2)
NEW_ROWS = (*range(1, 21), 25, 30, 40, 50, 75, 100, 150, 200)
GREEN_TRUE = {"0.46": 0.46, "0.667": 18 / 27, "0.8": 0.8}
GREEN_NULL = (0.1, 0.2, 0.3, 0.4, 0.5)
RECORD_COUNT, RECORD_YEARS = 2, 34.0  # usable foreshock rows in the method's own record

# Plan, section 2: two foreshock rows, both red; 27 others, 1 red, 8 yellow, 18 green.
PUBLISHED = {
    "published|acc": 20 / 21,
    "published|bacc": 0.5 * (1.0 + 18 / 19),
    "published|acc_strict": 20 / 29,
    "published|bacc_strict": 0.5 * (1.0 + 18 / 27),
    "knownothing|acc": 19 / 21,
}
# The same rule by the other three figures of plan, section 2. formats.md has no keys for them.
KNOWS_NOTHING = {"bacc": 0.5, "acc_strict": 27 / 29, "bacc_strict": 0.5}


def stream(*key: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([*SEED, *key]))


def plan_pages() -> dict[str, bytes]:
    """The plan, its formats and every amendment, in that order and the last by name."""
    names = [*PAGES, *sorted(p.name for p in PLAN.glob("amendment-*.md"))]
    return {n: (PLAN / n).read_bytes() for n in names}


def plan_hash() -> str:
    return sha256_hex(b"".join(plan_pages().values()))[:16]


# --------------------------------------------------------------------------- the stored files
@dataclass(frozen=True)
class Stamp:
    """What a stored file says about its making."""

    made_by: dict[str, Any]
    seconds: float


def parse_stamp(meta: Mapping[str, Any]) -> Stamp:
    """Hash of the code, hash of the plan, and processor seconds, flat or under ``stamp``."""
    inner = meta.get("stamp", meta)
    if not isinstance(inner, Mapping) or not {"code", "plan"} <= set(inner):
        raise RuntimeError("a stored file has no stamp with the hashes of its code and plan")
    seconds = [
        float(holder[k])
        for holder in (meta, inner)
        for k in ("processor_seconds", "seconds")
        if k in holder
    ]
    made_by = {k: v for k, v in inner.items() if k not in ("processor_seconds", "seconds")}
    return Stamp(made_by, seconds[0] if seconds else math.nan)


def read_file(path: Path) -> tuple[Columns, Stamp]:
    with np.load(path, allow_pickle=False) as file:
        held = [n for n in ("meta", "stamp") if n in file.files]
        if held:
            meta = json.loads(str(file[held[0]]))
        else:
            loose = ("code", "plan", "seconds", "processor_seconds")
            meta = {n: file[n].item() for n in loose if n in file.files}
        try:
            stamp = parse_stamp(meta)
        except RuntimeError as error:
            raise RuntimeError(f"{path}: {error}") from error
        return {n: file[n] for n in file.files if n not in ("meta", "stamp")}, stamp


@dataclass
class Stored:
    """Everything the study left in a work directory, for the skeleton worlds it ran."""

    rows: dict[str, Columns]
    labels: dict[str, Columns]
    made_by: dict[str, Any]
    seconds: dict[str, float]


def load(work: Path, development: bool = False) -> Stored:
    """The files of every skeleton world present, or a refusal."""
    out = Stored({}, {}, {}, {})
    for name in SKELETONS:
        paths = {k: work / f"{k}-{name}.npz" for k in ("rows", "labels")}
        if not any(p.exists() for p in paths.values()):
            continue
        for kind, path in paths.items():
            columns, stamp = read_file(path)
            out.made_by = out.made_by or stamp.made_by
            if stamp.made_by != out.made_by:
                raise RuntimeError(f"{path} was made by other code, sizes or plan than the rest")
            (out.rows if kind == "rows" else out.labels)[name] = columns
        _same_cases(name, out.rows[name], out.labels[name])
        if not development and int(out.labels[name]["batch"].max()) >= FIRST_DEVELOPMENT_BATCH:
            raise RuntimeError(f"{name} holds batches from 900 on, which are never judged")
    if not out.rows:
        raise RuntimeError(f"no rows-<skeleton>.npz in {work}")
    if out.made_by["plan"] != plan_hash():
        raise RuntimeError("the rows were made for other pages of the plan than these")
    if out.made_by.get("development") and not development:
        raise RuntimeError("the rows are those of a rehearsal")
    out.seconds["every stored file"] = _seconds_spent(work)
    return out


def _seconds_spent(work: Path) -> float:
    """Processor seconds of every file the study left in the work directory."""
    total = 0.0
    for path in sorted(work.glob("*.npz")):
        with np.load(path, allow_pickle=False) as file:
            if "meta" in file.files:
                total += float(json.loads(str(file["meta"])).get("processor_seconds", 0.0))
    return total


def _same_cases(name: str, rows: Columns, labels: Columns) -> None:
    """The judged cases must be simulated cases with the same label."""
    known = {
        (int(b), int(c)): (int(k), float(t))
        for b, c, k, t in zip(
            labels["batch"], labels["case"], labels["kind"], labels["t2"], strict=True
        )
    }
    for b, c, k, t in zip(rows["batch"], rows["case"], rows["kind"], rows["t2"], strict=True):
        kind, t2 = known.get((int(b), int(c)), (None, math.nan))
        if kind != int(k) or not (t2 == t or (math.isnan(t2) and math.isnan(t))):
            raise RuntimeError(f"{name}: case {b}/{c} of the rows is not that of the labels")


# --------------------------------------------------------------------------- figures with limits
def limits_of(draws: FloatArray) -> tuple[FloatArray, FloatArray]:
    """The 2.5 and 97.5 percentiles of each column, or none where a resample has no value."""
    columns = np.ascontiguousarray(draws.T)
    n = columns.shape[1]
    undefined = np.isnan(columns).any(axis=1)
    ends = []
    places = [divmod(q * (n - 1), 1.0) for q in (0.025, 0.975)]
    wanted = sorted({min(int(i) + d, n - 1) for i, _ in places for d in (0, 1)})
    columns.partition(wanted, axis=1)
    for whole, part in places:
        low = columns[:, int(whole)]
        end = low + part * (columns[:, min(int(whole) + 1, n - 1)] - low)
        ends.append(np.where(undefined, np.nan, end))
    return ends[0], ends[1]


@dataclass
class Found:
    """Flat keys in order, each with its value, its limits and whether the evidence shows it."""

    keys: list[str] = field(default_factory=list)
    _parts: list[tuple[FloatArray, FloatArray, FloatArray, BoolArray]] = field(default_factory=list)

    def put(
        self, keys: Sequence[str], draws: npt.ArrayLike, show: bool | BoolArray = True
    ) -> tuple[FloatArray, FloatArray, FloatArray]:
        """``draws``: the figure itself in row 0, then its resamples, if it has any."""
        table = np.asarray(draws, dtype=np.float64)
        table = table.reshape(table.shape[0], -1)
        if table.shape[1] != len(keys):
            raise ValueError("one key a figure")
        none = np.full(len(keys), np.nan)
        low, high = limits_of(table[1:]) if table.shape[0] > 1 else (none, none)
        self.keys.extend(keys)
        self._parts.append((table[0].copy(), low, high, np.broadcast_to(show, len(keys))))
        return table[0], low, high

    def one(self, key: str, value: float) -> None:
        self.put([key], [[value]])

    def columns(self) -> tuple[FloatArray, FloatArray, FloatArray, BoolArray]:
        value, low, high, show = (np.concatenate(p) for p in zip(*self._parts, strict=True))
        return value, low, high, show

    def flat(self) -> dict[str, float | None]:
        return {k: _number(v) for k, v in zip(self.keys, self.columns()[0].tolist(), strict=True)}

    def shown(self) -> Found:
        """Only what the evidence file shows; the rest is large and is kept on disk."""
        *columns, show = self.columns()
        keep = np.flatnonzero(show)
        value, low, high = (c[keep] for c in columns)
        part = (value, low, high, np.ones(keep.size, dtype=np.bool_))
        return Found([self.keys[i] for i in keep], [part])

    def save(self, path: Path) -> None:
        value, low, high, _ = self.columns()
        keys = np.array([k.encode("ascii") for k in self.keys])
        np.savez_compressed(path, key=keys, value=value, low=low, high=high)


def _number(value: float, digits: int = 17) -> float | None:
    return float(f"{value:.{digits}g}") if math.isfinite(value) else None


# --------------------------------------------------------------------------- exact formulas
def table_chance(a: FloatArray, b: FloatArray) -> FloatArray:
    """``P_M``: 25 rows with the shares ``a`` and 2 with ``b`` (red, yellow, green on the last
    axis) hold at least 18 green and at most 1 red. Exact: every table that counts is added up."""
    red, yellow, green = (a[..., i] for i in range(3))
    greens, yellows = [np.ones_like(green)], [np.ones_like(green)]
    for _ in range(MANY_A):
        greens.append(greens[-1] * green)
        yellows.append(yellows[-1] * yellow)
    # tail[j][least]: exactly j red and at least `least` green among the first MANY_A
    tail: list[dict[int, FloatArray]] = []
    for reds in range(MOST_RED + 1):
        total, by_least = np.zeros_like(green), {}
        for g in range(MANY_A - reds, max(LEAST_GREEN - MANY_B, 0) - 1, -1):
            ways = math.comb(MANY_A, g) * math.comb(MANY_A - g, reds)
            total = total + ways * greens[g] * yellows[MANY_A - g - reds] * red**reds
            by_least[g] = total
        tail.append(by_least)
    chance = np.zeros_like(green)
    for g, r in ((g, r) for g in range(MANY_B + 1) for r in range(MOST_RED + 1) if g + r <= MANY_B):
        ways = math.comb(MANY_B, g) * math.comb(MANY_B - g, r)
        second = ways * b[..., 2] ** g * b[..., 0] ** r * b[..., 1] ** (MANY_B - g - r)
        for reds in range(MOST_RED + 1 - r):
            chance = chance + second * tail[reds].get(LEAST_GREEN - g, 0.0)
    return np.asarray(chance)


def enumerated(a: Sequence[float], b: Sequence[float]) -> float:
    """``P_M`` by going through the counts of all ``3^27`` outcomes; shares red, yellow, green."""
    total = []
    for ra, ga in itertools.product(range(MANY_A + 1), repeat=2):
        ya = MANY_A - ra - ga
        if ya < 0:
            continue
        ways_a = math.factorial(MANY_A) // math.prod(math.factorial(i) for i in (ra, ga, ya))
        for rb, gb in itertools.product(range(MANY_B + 1), repeat=2):
            yb = MANY_B - rb - gb
            if yb < 0 or ga + gb < LEAST_GREEN or ra + rb > MOST_RED:
                continue
            ways_b = math.factorial(MANY_B) // math.prod(math.factorial(i) for i in (rb, gb, yb))
            p = ways_a * ways_b * a[0] ** ra * a[1] ** ya * a[2] ** ga
            total.append(p * b[0] ** rb * b[1] ** yb * b[2] ** gb)
    return math.fsum(total)


def rejected(k: int, odds: float, n: int) -> BoolArray:
    """By red among ``n`` F rows (rows) and among ``k n`` others (columns): does the exact
    conditional test say that the odds ratio is above ``odds``?"""
    others = k * n
    log_factorial = gammaln(np.arange(others + n + 1.0) + 1.0)

    def log_choose(of: int, i: AnyArray) -> FloatArray:
        inside = np.clip(i, 0, of)
        value = log_factorial[of] - log_factorial[inside] - log_factorial[of - inside]
        return np.where((i >= 0) & (i <= of), value, -np.inf)

    x, total = np.arange(n + 1)[:, None], np.arange(others + n + 1)
    log_p = log_choose(n, x) + log_choose(others, total - x) + x * math.log(odds)
    p = np.exp(log_p - log_p.max(axis=0))
    tail = np.cumsum(p[::-1], axis=0)[::-1] / p.sum(axis=0)
    return np.asarray(tail[x, x + np.arange(others + 1)] <= ALPHA)


def power_of(reject: BoolArray, hit: float, alarm: float) -> float:
    """The chance that a future table is one of the ``reject``-ed ones."""
    n, others = reject.shape[0] - 1, reject.shape[1] - 1
    low, high = (int(stats.binom.ppf(q, others, alarm)) for q in (1e-10, 1.0 - 1e-10))
    y = np.arange(low, high + 1)
    hits = stats.binom.pmf(np.arange(n + 1), n, hit)
    return float(hits @ reject[:, y] @ stats.binom.pmf(y, others, alarm))


def need_green(g1: float, g0: float, most: int = 500) -> int:
    """The fewest mainshock rows that show a green share of ``g1`` to be above ``g0``."""
    for n in range(1, most + 1):
        from_ = np.flatnonzero(stats.binom.sf(np.arange(n + 1) - 1, n, g0) <= ALPHA)
        if from_.size and stats.binom.sf(from_[0] - 1, n, g1) >= ENOUGH:
            return n
    return 0


def sizes(new_rows: Sequence[int] = NEW_ROWS) -> Found:
    """The figures that rest on no simulated row: published ones and the sizes of a later test."""
    found = Found()
    for key, value in PUBLISHED.items():
        found.one(key, value)
    for k, odds in itertools.product(RATIOS, ODDS):
        tests = {n: rejected(k, odds, n) for n in new_rows}
        for hit, alarm in itertools.product(HITS, ALARMS):
            key = f"{k}|{odds}|{hit}|{alarm}"
            power = {n: power_of(reject, hit, alarm) for n, reject in tests.items()}
            for n, value in power.items():
                found.one(f"power|{key}|{n}", value)
            found.one(f"need|{key}", next((n for n, p in power.items() if p >= ENOUGH), 0))
    for (name, g1), g0 in itertools.product(GREEN_TRUE.items(), GREEN_NULL):
        found.one(f"needM|{name}|{g0}", need_green(g1, g0))
    return found


# --------------------------------------------------------------------------- words
def word_of(low: float, high: float, enough: bool) -> str:
    """The strongest word of the plan's section 9 that the limits allow."""
    if not enough or math.isnan(low) or math.isnan(high):
        return TOO_FEW
    if low >= RARE:
        return "reached"
    if high < NOT_FOUND:
        return "not found in what was tried"
    return "rare" if high < RARE else "in between"


# --------------------------------------------------------------------------- weighted counts
def times_taken(n: int, rng: np.random.Generator) -> npt.NDArray[np.float32]:
    """Row 0: every case once. Then how often each case is in each resample."""
    drawn = (
        rng.multinomial(n, np.full(n, 1.0 / n), size=RESAMPLES) if n else np.zeros((RESAMPLES, 0))
    )
    return np.concatenate([np.ones((1, n)), drawn]).astype(np.float32)


def weigh(weights: npt.NDArray[np.float32], flags: AnyArray) -> FloatArray:
    """How many cases carry each flag, in the sample and in each resample (whole numbers)."""
    # the second length is given, for there may be no case at all
    wide = flags.reshape(flags.shape[0], math.prod(flags.shape[1:]))
    summed = weights @ wide.astype(np.float32)
    return summed.reshape(weights.shape[0], *flags.shape[1:]).astype(np.float64)


def size_class(kept: AnyArray, window: AnyArray | int) -> AnyArray:
    """0 small, 1 mid, 2 big."""
    return np.asarray((kept >= window).astype(np.int8) + (kept >= BIG))


_CELLS = {  # of the six cells size + 3 x pool
    "full": (1, 2, 4, 5), "small": (0, 3), "mid": (1, 4), "big": (2, 5),
    "all": (0, 1, 2, 3, 4, 5), "box": (1, 2), "pool": (4, 5),
}  # fmt: skip


def tally(
    weights: npt.NDArray[np.float32], rows: AnyArray, codes: AnyArray, cells: AnyArray
) -> FloatArray:
    """Rows by class and colour: ``[resample, ...codes, class, colour]``."""
    wide = np.broadcast_to(cells, codes.shape)[rows]
    picked = codes[rows]
    place = np.where(picked >= 0, 3 * wide + picked, -1)
    held = weigh(weights[:, rows], place[..., None] == np.arange(18))
    held = held.reshape(*held.shape[:-1], 6, 3)
    return np.stack([held[..., list(_CELLS[c]), :].sum(axis=-2) for c in CLASSES], axis=-2)


def _over(part: AnyArray, whole: AnyArray) -> FloatArray:
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.asarray(np.where(whole > 0, part / whole, np.nan), dtype=np.float64)


def shares_of(counts: FloatArray, judged: FloatArray) -> FloatArray:
    """The five statistics of a share key on the last axis."""
    n = counts.sum(axis=-1)
    usable = _over(n, judged.reshape(-1, *[1] * (n.ndim - 1)))
    return np.concatenate([_over(counts, n[..., None]), n[..., None], usable[..., None]], axis=-1)


def pooled(a: FloatArray, b: FloatArray) -> FloatArray:
    return (MANY_A * a + MANY_B * b) / (MANY_A + MANY_B)


def _shown(name: tuple[str, str, str], row: str, cls: str, stat: str) -> bool:
    """Whether the evidence file shows a share (the work directory keeps all). Yellow is what red
    and green leave, and is not written."""
    _, rv, variant = name
    if rv not in (SHOWN_FIRST if row[0] in "FP" else READ_MAIN):
        return False
    if cls == "full":
        return stat in ("red", "green", "n") or (stat == "usable" and variant == "plain")
    return variant == "plain" and len(row) == 1 and cls != "all" and stat in ("red", "green", "n")


NAMES = [
    (s, f"{r}:{v}", x) for s, r, v, x in itertools.product(SETTINGS, REFERENCES, VALUES, VARIANTS)
]


@functools.cache
def _tails(row: str) -> tuple[list[str], BoolArray, BoolArray]:
    """The keys of one row after its worlds, in the order of the arrays, and what is shown."""
    every = [(n, c, s) for n in NAMES for c, s in itertools.product(CLASSES, STATS)]
    keys = [f"{s}|{rv}|{x}|{row}|{c}|{stat}" for (s, rv, x), c, stat in every]
    shown = np.array([_shown(n, row, c, stat) for n, c, stat in every])
    added = [
        c == "full" and stat in ("red", "green") and row in ("F", "P", "M") and n[2] in BY_HAND
        and n[1] in (SHOWN_FIRST if row in "FP" else READ_MAIN)
        for n, c, stat in every
    ]  # fmt: skip
    return keys, shown, np.array(added)


# --------------------------------------------------------------------------- one skeleton world
Shares = dict[str, FloatArray]
RED, YELLOW, GREEN, N = range(4)


class Skeleton:
    """Every figure of one skeleton world, from its stored rows and labels alone."""

    def __init__(self, name: str, rows: Columns, labels: Columns) -> None:
        self.name, self.rows, self.labels = name, rows, labels
        self.found = Found()
        self.words: dict[str, str] = {}
        self.behind: dict[str, list[int]] = {}  # the rows with a value behind each word
        self.by_size: dict[str, list[Any]] = {}  # value, its two limits, word
        kind = rows["kind"]
        is_f = (kind == 1) | (kind == 2)
        n_f = int(is_f.sum())
        if not is_f[:n_f].all() or (kind[n_f:] != 0).any():
            raise RuntimeError(f"{name}: the judged F cases must come first, then the A cases")
        self.n_f, self.n_a = n_f, kind.size - n_f
        # One draw over the F cases and one over the A cases, shared by everything below.
        rng = stream(RESAMPLE, SKELETONS.index(name))
        self.w_f, self.w_a = times_taken(n_f, rng), times_taken(self.n_a, rng)
        gap = rows["t2"][:n_f].astype(np.float64)
        self.partner = np.asarray(rows["partner"][n_f:], dtype=np.int64)
        self.gap_f = np.searchsorted([0.5, 3.0, 10.0], gap, side="right")
        self.single = np.flatnonzero(kind[:n_f] == 1)
        paired = self.partner >= 0
        gap_p = np.where(paired, self.gap_f[np.where(paired, self.partner, 0)], -1)
        every = np.arange(self.n_a)
        self.which = {f"F{g}": np.flatnonzero(self.gap_f == g) for g in range(4)}
        self.which |= {f"P{g}": np.flatnonzero(gap_p == g) for g in range(4)}
        self.which |= {"A": every, "B": self.single}
        self.judged = {
            r: self._weights(r)[:, rows_].sum(axis=1).astype(np.float64)
            for r, rows_ in self.which.items()
        }
        for r in "FP":
            self.judged[r] = np.sum([self.judged[f"{r}{g}"] for g in range(4)], axis=0)
        self._describe()
        self._first_world = self._counts(0)
        for world in range(len(WORLDS)):
            self._world(world)
        self._noise_alone()

    def _weights(self, row: str) -> npt.NDArray[np.float32]:
        return self.w_f if row[0] in "FB" else self.w_a

    def _array(self, name: str, row: str) -> AnyArray:
        """A stored array of one kind of row, by the judged cases of its own kind."""
        return self.rows[f"{name}_{row}"]

    def _describe(self) -> None:
        name, kinds, t2 = self.name, self.labels["kind"], self.labels["t2"]
        put = self.found.one
        for kind in range(4):
            put(f"{name}|cases|{kind}", int((kinds == kind).sum()))
        for row in ("F", "A", "B", "P"):
            put(f"{name}|judged|{row}", self.judged[row][0])
        wanted = int((np.arange(self.n_f) % 5 < 2).sum())
        put(f"{name}|unpaired", wanted - int((self.partner >= 0).sum()))
        follower = (kinds == 1) | (kinds == 2)
        for i, read_at in enumerate(TIMES):
            after = int((follower & (t2 > read_at)).sum())
            ratio = (kinds == 0).sum() / after if after else math.nan
            put(f"rt|{name}|ratio|{i}", ratio)

    # ------------------------------------------------------------------ named settings
    def _cells(self, row: str, world: int) -> AnyArray:
        """Size class and source of the reference, ``[case, blind, variant]``."""
        kept = self._array("nk", row)[:, world]
        kept = kept[:, :, 0] if row in "FP" else kept[:, :, 0, 0]
        careful = self._array("nkc", row)[:, world]
        size = size_class(np.stack([kept, kept, careful, careful], axis=-1), N_POST[0])
        return np.asarray(size + 3 * self._pool(row, world)[:, None, None])

    def _pool(self, row: str, world: int) -> AnyArray:
        pool = self.rows["pool"][:, world, 1 if row == "B" else 0, 0].astype(np.int8)
        return pool[: self.n_f] if row in "FB" else pool[self.n_f :]

    def _counts(self, world: int) -> dict[str, FloatArray]:
        out: dict[str, FloatArray] = {}
        for row in "FPAB":
            place = 0 if row in "FP" else 1
            blinds = [b[place] for b in SETTINGS.values()]
            codes = self._array("var", row)[:, world][:, blinds]
            cells = self._cells(row, world)[:, blinds][:, :, None, None, :]
            for part in [row] if row in "AB" else [f"{row}{g}" for g in range(4)]:
                out[part] = tally(self._weights(row), self.which[part], codes, cells)
        for row in "FP":
            out[row] = np.sum([out[f"{row}{g}"] for g in range(4)], axis=0)
        return out

    def _shares(self, counts: Mapping[str, FloatArray], row: str) -> FloatArray:
        if row != "M":
            return shares_of(counts[row], self.judged[row])
        a, b = self._shares(counts, "A"), self._shares(counts, "B")
        out = pooled(a, b)
        out[..., N] = a[..., N]
        return out

    def _world(self, world: int) -> None:
        counts = self._counts(world)
        start = f"{self.name}|{WORLDS[world]}"
        kept: Shares = {}
        for row in ROWS:
            tails, shown, added = _tails(row)
            shares = self._shares(counts, row)
            self.found.put([f"{start}|{k}" for k in tails], shares, shown)
            if world:
                plain = self._shares(self._first_world, row)
                self.found.put([f"d|W1|{start}|{k}" for k in tails], shares - plain, added)
            # [resample, setting, reference, value, variant, class, statistic]
            kept[row] = shares[..., [CLASSES.index(c) for c in ("full", "mid", "big")], :]
        self._differences(start, kept)
        self._table(start, kept)
        for place, cls in enumerate(("full", "mid", "big")):
            self._headline(start, {k: v[..., place, :] for k, v in kept.items()}, cls)
        self._together(start, world)
        self._ranges(start, world)
        self._arm_x(start, world)
        self._real_time(start, world)
        self._linearity(start, world)

    def _differences(self, start: str, kept: Shares) -> None:
        full = {k: v[..., 0, RED] for k, v in kept.items()}
        shown = np.array([rv in SHOWN_FIRST and x in BY_HAND for _, rv, x in NAMES])
        for g in ("0", "1", "2", "3", "all"):
            tail = "" if g == "all" else g
            keys = [f"d|FP|{start}|{s}|{rv}|{x}|{g}|red" for s, rv, x in NAMES]
            self.found.put(keys, full[f"F{tail}"] - full[f"P{tail}"], shown)
        every = [n for n in NAMES if n[1].endswith(":all")]
        keys = [f"d|PA|{start}|{s}|{rv}|{x}|red" for s, rv, x in every]
        shown = np.array([x in BY_HAND for *_, x in every])
        self.found.put(keys, (full["P"] - full["A"])[:, :, :, VALUES.index("all")], shown)

    def _table(self, start: str, kept: Shares) -> None:
        for reading, (ref, of_f, of_m) in READINGS.items():
            f, m = kept["F"][:, :, ref, of_f, :, 0], kept["M"][:, :, ref, of_m, :, 0]
            r_f, g_f, r_m, g_m = f[..., RED], f[..., GREEN], m[..., RED], m[..., GREEN]
            right = 2.0 * r_f + 27.0 * g_m
            figures = {
                "acc": _over(right, 2.0 * (r_f + g_f) + 27.0 * (g_m + r_m)),
                "bacc": 0.5 * (_over(r_f, r_f + g_f) + _over(g_m, g_m + r_m)),
                "acc_strict": right / 29.0,
                "bacc_strict": 0.5 * (r_f + g_m),
            }
            for name, value in figures.items():
                keys = [
                    f"{start}|{s}|{reading}|{x}|{name}"
                    for s, x in itertools.product(SETTINGS, VARIANTS)
                ]
                self.found.put(keys, value)

    # ------------------------------------------------------------------ the published table
    def _headline(self, start: str, kept: Shares, cls: str) -> None:
        """``PF``, ``PFany``, ``PM`` and ``Ptable``; for one size class only kept apart."""
        main = list(MAIN_BLINDS.values())
        a, b = kept["A"][:, main], kept["B"][:, main]
        p_m = table_chance(a[..., :3], b[..., :3])  # [resample, blind, reference, value, variant]
        names = [
            (blind, f"{r}:{v}", x)
            for blind, r, v, x in itertools.product(MAIN_BLINDS, REFERENCES, VALUES, VARIANTS)
        ]
        keys = [f"PM|{start}|{blind}|{rv}|{x}" for blind, rv, x in names]
        shown = np.array([rv in SHOWN_MAIN for _, rv, _ in names])
        behind_m = np.stack([a[0][..., N], b[0][..., N]], axis=-1)
        self._say(
            keys, p_m, behind_m.reshape(-1, 2), (LEAST_ROWS, LEAST_B_ROWS), cls=cls, shown=shown
        )
        for reading, (ref, of_f, of_m) in READINGS.items():
            first = kept[RED_FIRST][:, 0, ref, of_f]  # setting K
            second = kept[RED_SECOND][:, 2, ref, of_f]  # setting A
            p_f = first[..., RED] * second[..., RED]
            behind = np.stack([first[0][:, N], second[0][:, N]], axis=-1)
            both = np.concatenate([behind, behind_m[1, ref, of_m]], axis=-1)
            tails = [f"{start}|{reading}|{x}" for x in VARIANTS]
            least = (LEAST_ROWS,) * 2
            self._say([f"PF|{t}" for t in tails], p_f, behind, least, cls=cls)
            least_all = (*least, LEAST_ROWS, LEAST_B_ROWS)
            product = p_f * p_m[:, 1, ref, of_m]
            self._say([f"Ptable|{t}" for t in tails], product, both, least_all, cls=cls)
            if cls == "full":
                keys = [
                    f"PFany|{start}|{s}|{reading}|{x}"
                    for s, x in itertools.product(SETTINGS, VARIANTS)
                ]
                self.found.put(keys, kept["F"][:, :, ref, of_f, :, RED] ** 2)

    def _say(
        self, keys: list[str], draws: FloatArray, behind: FloatArray, least: tuple[int, ...],
        *, cls: str, shown: bool | BoolArray = True,
    ) -> None:  # fmt: skip
        """Keep a probability with its limits, the rows behind it and its word."""
        found = self.found if cls == "full" else Found()
        value, low, high = found.put(keys, draws, shown)
        for i, show in enumerate(np.broadcast_to(shown, len(keys))):
            if not show:
                continue
            enough = bool((behind[i] >= least).all())
            word = word_of(float(low[i]), float(high[i]), enough)
            if cls == "full":
                self.words[keys[i]] = word
                self.behind[keys[i]] = [int(n) for n in behind[i]]
            elif _by_size(keys[i]):
                ends = _pair(low[i], high[i]) or (None, None)
                self.by_size[f"{cls}|{keys[i]}"] = [_number(value[i], DIGITS), *ends, word]

    def _together(self, start: str, world: int) -> None:
        """Do the two rows of one F case go together?"""
        rows = self.single
        for reading, (ref, of_f, of_m) in READINGS.items():
            f = self.rows["var_F"][rows, world, 0, ref, of_f, 0]
            b = self.rows["var_B"][rows, world, 1, ref, of_m, 0]
            full_f = self._cells("F", world)[rows, 0, 0] % 3 > 0
            full_b = self._cells("B", world)[rows, 1, 0] % 3 > 0
            both = (f >= 0) & (b >= 0) & full_f & full_b
            flags = np.stack(
                [both, both & (f == 0), both & (b == 2), both & (f == 0) & (b == 2)], axis=-1
            )
            n, red, green, joint = weigh(self.w_f[:, rows], flags).T
            value = _over(joint, n) - _over(red, n) * _over(green, n)
            self.found.put([f"dep|{start}|{reading}"], value)

    # ------------------------------------------------------------------ the grid and arm X
    def _ranges(self, start: str, world: int) -> None:
        window = np.array(N_POST)[:, None]
        counts = {}
        for row in "FAB":
            kept = self._array("nk", row)[:, world]
            shape: tuple[int, ...]
            if row == "F":  # blind, margin, windows, pre-cut, reference, value
                full = (kept[:, :, None, None] >= window)[..., None, None]
                shape = (4, 2, 2, 2, 2, 6)
            else:  # ... reference, period, value
                full = (kept[:, :, None, None] >= window[..., None])[:, :, :, :, :, None, :, None]
                shape = (4, 2, 2, 2, 2, 2, 6)
            codes = self._array("grid", row)[:, world].reshape(-1, *shape)
            held = [(codes == c) & full for c in range(3)]
            counts[row] = np.stack([h.sum(axis=0).ravel() for h in held], axis=-1).astype(float)
        n = {k: v.sum(axis=-1) for k, v in counts.items()}
        share = {k: _over(v, n[k][:, None]) for k, v in counts.items()}
        main = (n["A"] >= LEAST_ROWS) & (n["B"] >= LEAST_B_ROWS)
        both = pooled(share["A"], share["B"])
        for name, values in (
            ("F|red", share["F"][n["F"] >= LEAST_ROWS, RED]),
            ("M|green", both[main, GREEN]),
            ("M|red", both[main, RED]),
        ):
            ends = (
                (values.min(), np.median(values), values.max()) if values.size else [math.nan] * 3
            )
            for stat, value in zip(("min", "median", "max"), ends, strict=True):
                self.found.one(f"range|{start}|{name}|{stat}", float(value))
            self.found.one(f"range|{start}|{name}|count", values.size)

    def _arm_x(self, start: str, world: int) -> None:
        """The blind time chosen row by row, in the way kindest to the method and least kind."""
        for reading, (ref, of_f, of_m) in READINGS.items():
            share = {}
            for row in "FAB":
                value = of_f if row == "F" else of_m
                codes = self._array("var", row)[:, world, :, ref, value, 0]
                has, wanted = codes >= 0, codes == (RED if row == "F" else GREEN)
                any_value = has.any(axis=1)
                flags = [any_value, wanted.any(axis=1), any_value & (wanted | ~has).all(axis=1)]
                flags.append((codes == RED).any(axis=1))
                rows = self.which["B"] if row == "B" else np.arange(codes.shape[0])
                held = weigh(self._weights(row)[:, rows], np.stack(flags, axis=-1)[rows])
                share[row] = _over(held[:, 1:], held[:, :1])
            m = pooled(share["A"], share["B"])
            for key, value_ in (
                (f"X|kind|{start}|{reading}|F|red", share["F"][:, 0]),
                (f"X|kind|{start}|{reading}|M|green", m[:, 0]),
                (f"X|unkind|{start}|{reading}|F|red", share["F"][:, 1]),
                (f"X|unkind|{start}|{reading}|M|green", m[:, 1]),
                (f"X|unkind|{start}|{reading}|M|red", m[:, 2]),
            ):
                self.found.put([key], value_)

    # ------------------------------------------------------------------ in real time, and noise
    def _real_time(self, start: str, world: int) -> None:
        names = [
            f"b{b}t{t}m{m}v{v}"
            for b, t, m, v in itertools.product((0, 1), range(3), (0, 1), (0, 1))
        ]
        held = {}
        for row, column in (("F", "F"), ("M", "A")):
            codes = self.rows[f"rt_{column}"][:, world]
            kept = self.rows[f"rtk_{column}"][:, world]  # [case, blind, time]
            full = np.repeat((kept >= N_POST[0]).reshape(-1, 6), 4, axis=1)
            flags = (codes[..., None] == np.arange(3)) & full[..., None]
            counts = weigh(self._weights(column), flags)
            n = counts.sum(axis=-1)
            held[row] = (counts[..., RED], n)
            for stat, value in (
                (f"{row}|red", _over(counts[..., RED], n)),
                (f"{row}|n", n),
                (f"coloured|{row}", _over(n - counts[..., YELLOW], n)),
            ):
                self.found.put([f"rt|{start}|{r}|{stat}" for r in names], value)
        (x_f, n_f), (x_m, n_m) = held["F"], held["M"]
        odds = (x_f + 0.5) * (n_m - x_m + 0.5) / ((n_f - x_f + 0.5) * (x_m + 0.5))
        self.found.put([f"rt|{start}|{r}|psi" for r in names], odds)

    def _noise_alone(self) -> None:
        """What the F distribution gives for the rows of W1 that lean on the pool."""
        for s, (blind, _) in SETTINGS.items():
            codes = self.rows["var_F"][:, 0, blind, 0, 0, 0]
            rows = np.flatnonzero((codes >= 0) & (self._cells("F", 0)[:, blind, 0] >= 4))
            shares = [math.nan, math.nan]
            if rows.size:
                own = 2.0 * self.rows["fn_F"][rows, 0, blind]
                other = 2.0 * self.rows["refn"][rows, 0, 0]
                law = stats.f(other, own)
                shares = [float(np.mean(law.cdf(0.9))), float(np.mean(law.sf(1.1)))]
            for colour, share in zip(("red", "green"), shares, strict=True):
                self.found.one(f"fdist|{self.name}|{s}|{colour}", share)

    def _linearity(self, start: str, world: int) -> None:
        total = np.zeros((RESAMPLES + 1, 2))
        for row in "FA":
            blind = SETTINGS["K"][0 if row == "F" else 1]
            codes = self._array("var", row)[:, world, blind, 0, 0]
            full = self._cells(row, world)[:, blind, 0] % 3 > 0
            has = (codes[:, 0] >= 0) & full
            flags = np.stack([has, has & (codes[:, 1] < 0)], axis=-1)
            total += weigh(self._weights(row), flags)
        self.found.put([f"linearity|{start}|removed"], _over(total[:, 1], total[:, 0]))

    # ------------------------------------------------------------------ beside the keys
    def reasons(self) -> dict[str, list[int]]:
        """Of the judged rows, how many have no value for each reason (codes -1 to -4)."""
        out = {}
        for world, (s, blinds), (reading, (ref, of_f, of_m)), variant, row in itertools.product(
            range(len(WORLDS)), SETTINGS.items(), READINGS.items(), range(len(VARIANTS)), "FPAB"
        ):
            first = row in "FP"
            codes = self._array("var", row)[:, world, blinds[0 if first else 1], ref]
            codes = codes[:, of_f if first else of_m, variant]
            if row == "B":
                codes = codes[self.single]
            elif row == "P":
                codes = codes[self.partner >= 0]
            key = f"{self.name}|{WORLDS[world]}|{s}|{reading}|{VARIANTS[variant]}|{row}"
            out[key] = [int(np.count_nonzero(codes == c)) for c in REASONS]
        return out

    def positive_control(self) -> dict[str, Any]:
        """Mark K4 for this world: is a planted change found?"""
        control, out = WORLDS.index("PC"), {}
        for s, (blind_f, blind_m) in SETTINGS.items():
            row: dict[str, Any] = {}
            for kind, blind, middle, width, colour in (
                ("F", blind_f, 0.85, 0.04, RED), ("A", blind_m, 1.20, 0.05, GREEN),
            ):  # fmt: skip
                share = {}
                for world in (control, 0):
                    codes = self._array("var", kind)[:, world, blind, 0, 0, 0]
                    keep = (codes >= 0) & (self._cells(kind, world)[:, blind, 0] % 3 > 0)
                    share[world] = float(np.mean(codes[keep] == colour)) if keep.any() else 0.0
                    if world == control:
                        ratios = self._array("rat", kind)[keep, world, blind, 0, 0, 0]
                        row[f"{kind}_rows"] = int(keep.sum())
                        row[f"{kind}_median"] = float(np.median(ratios)) if keep.any() else None
                row[f"{kind}_share"], row[f"{kind}_share_W1"] = share[control], share[0]
                row[f"{kind}_passed"] = (
                    row[f"{kind}_median"] is not None
                    and abs(row[f"{kind}_median"] - middle) <= width
                    and share[control] - share[0] >= 0.30
                )
            row["left_out"] = min(row["F_rows"], row["A_rows"]) < LEAST_ROWS
            row["passed"] = bool(row["F_passed"] and row["A_passed"])
            out[s] = row
        return out

    @staticmethod
    def _three(flat: Mapping[str, float | None], start: str) -> FloatArray:
        """Red, yellow and green; yellow is what the others leave."""
        red, green = (flat[f"{start}|{c}"] or 0.0 for c in ("red", "green"))
        return np.array([red, max(0.0, 1.0 - red - green), green])

    def drawn_tables(self) -> list[dict[str, Any]]:
        """Mark K6, second half: the formula against tables drawn from the shares of PC."""
        rng = stream(DRAWN_TABLES, SKELETONS.index(self.name))
        flat, out = self.found.flat(), []
        for rv in READ_MAIN:
            start = f"{self.name}|PC|K|{rv}|plain"
            p = flat[f"PM|{self.name}|PC|2d|{rv}|plain"]
            row: dict[str, Any] = {"cell": f"{self.name}|PC|2d|{rv}|plain", "formula": p}
            if p is None:
                out.append({**row, "passed": False, "reason": "no rows with a value"})
                continue
            a, b = (self._three(flat, f"{start}|{r}|full") for r in "AB")
            drawn: AnyArray = rng.multinomial(MANY_A, a, size=TABLES_DRAWN)
            drawn = drawn + rng.multinomial(MANY_B, b, size=TABLES_DRAWN)
            share = float(np.mean((drawn[:, GREEN] >= LEAST_GREEN) & (drawn[:, RED] <= MOST_RED)))
            error = math.sqrt(max(p * (1.0 - p), 0.0) / TABLES_DRAWN)
            row |= {"drawn": share, "standard_error": error}
            out.append({**row, "passed": abs(share - p) <= 4.0 * error + 1e-15})
        return out

    # ------------------------------------------------------------------ files beside the plan
    def code_counts(self) -> Columns:
        """Counts of the codes -4 to 2 by world, gap class, size class and combination."""
        out: Columns = {}
        gaps = {"F": self.gap_f, "B": self.gap_f, "A": np.zeros(self.n_a, dtype=np.int64)}
        paired = self.partner >= 0
        gaps["P"] = np.where(paired, self.gap_f[np.where(paired, self.partner, 0)], 0)
        window = np.array(N_POST)[:, None]
        for row in "FPAB":
            shape: tuple[int, ...]
            classes = 4 if row in "FPB" else 1
            kept = self._array("nk", row)
            if row in "FP":
                size = size_class(kept[:, :, :, None, None], window)[..., None, None]
                shape = (4, 2, 2, 2, 2, 6)
            else:
                size = size_class(kept[:, :, :, None, None], window[..., None])
                size = size[:, :, :, :, :, :, None, :, None]
                shape = (4, 2, 2, 2, 2, 2, 6)
            codes = self._array("grid", row)
            grid = codes.reshape(codes.shape[0], len(WORLDS), *shape)
            out[f"{self.name}|grid_{row}"] = _count_codes(grid, size, gaps[row], classes)
            size = np.stack([self._cells(row, w) % 3 for w in range(len(WORLDS))], axis=1)
            size = size[:, :, :, None, None, :]
            counted = _count_codes(self._array("var", row), size, gaps[row], classes)
            out[f"{self.name}|var_{row}"] = counted
        return out

    def named_rows(self) -> Columns:
        """For each judged case what every headline number needs, by ``formats.md`` section 4."""
        first, main = [b for b, _ in SETTINGS.values()], [0, 1]
        out: Columns = {
            "kind": self.rows["kind"], "batch": self.rows["batch"], "case": self.rows["case"],
            "gap_class": self.gap_f.astype(np.int8), "partner": self.partner.astype(np.int32),
            "pool": self.rows["pool"][:, :, :, 0].astype(np.bool_),
        }  # fmt: skip
        pairs = [rv.split(":") for rv in SHOWN_MAIN]
        refs, values = [REFERENCES.index(r) for r, _ in pairs], [VALUES.index(v) for _, v in pairs]
        for row in "FPAB":
            codes = self._array("var", row)
            size = np.stack([self._cells(row, w) % 3 for w in range(len(WORLDS))], axis=1)
            blinds = first if row in "FP" else main
            out[f"size_{row}"] = size[:, :, blinds][..., [0, 2]].astype(np.int8)
            if row in "FP":  # [case, world, setting, reading (program, text), variant]
                out[f"code_{row}"] = codes[:, :, first][:, :, :, [1, 0], 0]
            else:  # [case, world, blind (1 d, 2 d), one of SHOWN_MAIN, variant]
                out[f"code_{row}"] = codes[:, :, main][:, :, :, refs, values]
        return {f"{self.name}|{k}": v for k, v in out.items()}


def _count_codes(codes: AnyArray, size: AnyArray, gap: AnyArray, gaps: int) -> AnyArray:
    """``[world, gap class, size class, ...combination, code + 4]``."""
    size = np.broadcast_to(size, codes.shape)
    out = np.zeros((codes.shape[1], gaps, 3, *codes.shape[2:], 7), dtype=np.int16)
    for g, s, c in itertools.product(range(gaps), range(3), range(7)):
        mine = gap == g
        out[:, g, s, ..., c] = ((codes[mine] == c - 4) & (size[mine] == s)).sum(axis=0)
    return out


# Significant digits of the numbers in the evidence file. Those of a limit are finer than what
# another 1,000 resamples would change.
DIGITS, LIMIT_DIGITS = 6, 4


def _by_size(key: str) -> bool:
    """The headline cells of the plan's section 9: plain and careful, the mainshock side at 2
    days and for the two readings."""
    what, *_, rv, variant = key.split("|")
    return variant in BY_HAND and (what != "PM" or ("|2d|" in key and rv in READ_MAIN))


def _pair(low: float, high: float) -> list[float] | None:
    ends = (_number(float(low), LIMIT_DIGITS), _number(float(high), LIMIT_DIGITS))
    return None if ends[0] is None or ends[1] is None else [ends[0], ends[1]]


# --------------------------------------------------------------------------- marks
def _state(passed: bool | None, **detail: Any) -> dict[str, Any]:
    return {"state": {True: "passed", False: "failed", None: "pending"}[passed], **detail}


def agree(mine: float | None, other: float | None) -> bool:
    """The tolerance of K5: 1e-9 relative or 1e-12 absolute. For a count that means equal."""
    mine = None if mine is None or not math.isfinite(mine) else mine
    other = None if other is None or not math.isfinite(other) else other
    if mine is None or other is None:
        return mine is other
    return abs(mine - other) <= max(1e-12, 1e-9 * max(abs(mine), abs(other)))


class Recount:
    """Mark K5: every figure that both programs give."""

    def __init__(self, recount: Mapping[str, Any] | None) -> None:
        flat = None if recount is None else recount.get("flat", recount)
        self.flat: Mapping[str, Any] | None = flat
        self.limits: Mapping[str, Any] = {} if recount is None else recount.get("limits", {})
        self.compared = self.differing = self.seen_shown = 0
        self.wrong: list[dict[str, Any]] = []
        self.missing: list[str] = []
        self.missing_shown = self.limits_compared = self.limits_near = 0
        self.whole: dict[str, dict[str, Any]] = {}

    def compare(self, found: Found) -> None:
        if self.flat is None:
            return
        value, low, high, show = found.columns()
        for i, key in enumerate(found.keys):
            if key not in self.flat:
                self.missing_shown += bool(show[i])
                if show[i] and len(self.missing) < 20:
                    self.missing.append(key)
                continue
            self.compared += 1
            mine = float(value[i])
            if not agree(mine, self.flat[key]):
                self.differing += 1
                if len(self.wrong) < 50:
                    row = {"key": key, "here": _number(mine), "recount": self.flat[key]}
                    self.wrong.append(row)
            other = self.limits.get(key)
            if other and None not in other and math.isfinite(low[i]):
                self.limits_compared += 1
                room = 0.2 * (high[i] - low[i]) + 1e-12
                off = max(abs(other[0] - low[i]), abs(other[1] - high[i]))
                self.limits_near += bool(off <= room)

    def compare_whole(self, name: str, found: Found, recount: Mapping[str, Any], at: Path) -> None:
        """Every key of a skeleton world, from the file that the recount left beside its own."""
        path = at / f"recount-judged-{name}.npz"
        listed = recount.get("large_lists", {}).get(path.name)
        if listed is None or not path.exists():
            self.whole[name] = {"state": "not recounted"}
            return
        if sha256_hex(path.read_bytes()) != listed["sha256"]:
            self.whole[name] = {"state": "failed", "reason": "not the file the recount wrote"}
            return
        if unknown := recount.get("keys_not_understood"):
            # They stand in the file without a value, and would agree with one that has none.
            self.whole[name] = {"state": "failed", "reason": f"{len(unknown)} keys not understood"}
            return
        with np.load(path, allow_pickle=False) as file:
            keys, other = file["key"], file["value"]
        mine = found.columns()[0]
        if not np.array_equal(keys, np.array([k.encode("ascii") for k in found.keys])):
            self.whole[name] = {"state": "failed", "reason": "the recount holds other keys"}
            return
        none = np.isnan(mine)
        room = np.maximum(1e-12, 1e-9 * np.maximum(np.abs(mine), np.abs(other)))
        wrong = np.flatnonzero(~np.where(none, np.isnan(other), np.abs(mine - other) <= room))
        self.whole[name] = {
            "state": "failed" if wrong.size else "passed",
            "compared": int(mine.size),
            "without_a_value": int(none.sum()),
            "differing": int(wrong.size),
            "examples": [
                {"key": found.keys[i], "here": _number(mine[i]), "recount": _number(other[i])}
                for i in wrong[:20]
            ],
        }

    def mark(self) -> dict[str, Any]:
        if self.flat is None:
            return _state(None)
        only_there = len(self.flat) - self.compared
        states = [w["state"] for w in self.whole.values()]
        passed: bool | None = bool(
            self.compared and not self.differing and not self.missing_shown
            and "failed" not in states
        )  # fmt: skip
        if passed and "not recounted" in states:
            passed = None
        return _state(
            passed,
            compared=self.compared, differing=self.differing, examples=self.wrong,
            evidence_keys_not_recounted=self.missing_shown, not_recounted_examples=self.missing,
            keys_only_in_recount=only_there, every_key_of_the_work_directory=self.whole,
            limits={
                "compared": self.limits_compared,
                "both_ends_within_a_fifth_of_the_width": self.limits_near,
                "note": "description; the recount judges the limits with its own seed",
            },
        )  # fmt: skip


def said(check: Mapping[str, Any] | None, name: str) -> bool | None:
    """What a check file says of one mark: ``passed`` under its name, or its name under it."""
    if check is None:
        return None
    for holder in (check, check.get("marks"), check.get("passed")):
        held = holder.get(name) if isinstance(holder, Mapping) else None
        if isinstance(held, Mapping):
            held = held.get("passed")
        if isinstance(held, bool):
            return held
    return None


def mark_from(check: Mapping[str, Any] | None, name: str) -> dict[str, Any]:
    passed = said(check, name)
    if check is None or passed is not None:
        return _state(passed)
    return _state(None, reason=f'the file given has no "passed" for {name}')


def mark_formula(worlds: Sequence[Skeleton]) -> dict[str, Any]:
    """K6."""
    exact = []
    for (ga, ra), (gb, rb) in MADE_UP:
        a, b = (ra, 1.0 - ra - ga, ga), (rb, 1.0 - rb - gb, gb)
        formula, full = float(table_chance(np.array(a), np.array(b))), enumerated(a, b)
        exact.append(
            {"formula": formula, "enumerated": full, "passed": abs(formula - full) <= 1e-12}
        )
    drawn = [row for w in worlds for row in w.drawn_tables()]
    passed = all(r["passed"] for r in exact) and all(r["passed"] for r in drawn)
    return _state(bool(passed), made_up_shares=exact, drawn_tables=drawn)


def mark_control(worlds: Sequence[Skeleton]) -> dict[str, Any]:
    """K4."""
    rows = {f"{w.name}|{s}": r for w in worlds for s, r in w.positive_control().items()}
    used = [r for r in rows.values() if not r["left_out"]]
    left = [k for k, r in rows.items() if r["left_out"]]
    passed = bool(used) and all(r["passed"] for r in used)
    return _state(passed, left_out=left, rows=rows)


def other_making(file: Any, made_by: Mapping[str, Any]) -> str | None:
    """Why a file of marks does not speak of the rows at hand, or None. It names the study that it
    checked, or is the study's own."""
    if file is None:
        return None
    study = file.get("study", file.get("stamp"))
    if not isinstance(study, Mapping) or any(
        study.get(k) != made_by.get(k) for k in ("code", "plan")
    ):
        return "the check was made of other code or plan"
    if file.get("stamp", study).get("plan") != made_by["plan"]:
        return "the checking program read other pages of the plan"
    return None


def marks_of(
    stored: Stored, worlds: Sequence[Skeleton], recount: Recount, *,
    check: Any = None, program: Any = None, counted: Any = None,
) -> dict[str, Any]:  # fmt: skip
    words = {k: w for skeleton in worlds for k, w in skeleton.words.items()}
    few = [w for w in words.values() if w == TOO_FEW]
    out = {
        "K1": mark_from(check, "K1"), "K2": mark_from(program, "K2"),
        "K3": mark_from(program, "K3"), "K4": mark_control(worlds), "K5": recount.mark(),
        "K6": mark_formula(worlds),
        "K7": {"state": "applied", "least": {"rows": LEAST_ROWS, "B rows": LEAST_B_ROWS},
               "cells": len(words), "too_few": len(few)},
        "K8": {"state": "not needed", "reason": "no window is stepped (amendment 1, section 1)"},
    }  # fmt: skip
    for file, names in ((check, ("K1",)), (program, ("K2", "K3")), (counted, ("K5",))):
        if reason := other_making(file, stored.made_by):
            out |= {name: _state(False, reason=reason) for name in names}
    stepped = (check or {}).get("stepped_all_files", {}).get("entries_with_both_values")
    if stepped:
        out["K1"] = _state(False, reason="stepped windows are flagged, and there are to be none")
    return out


def words_of(words: Mapping[str, str], marks: Mapping[str, Any]) -> dict[str, Any]:
    """Every word, or why it is withheld. What the limits alone would say is kept beside it."""
    states = {k: marks[k]["state"] for k in ("K1", "K2", "K3", "K4", "K5", "K6")}
    missing = [f"{k} {s}" for k, s in states.items() if s != "passed"]
    if missing:
        return {"withheld": "; ".join(missing), "by limits, before the marks": dict(words)}
    return dict(words)


# --------------------------------------------------------------------------- the evidence
def place_of(key: str) -> tuple[str, str, str]:
    """(table, row, column) of a key in the evidence file; row, bar and column make the key."""
    what, *rest = key.split("|")
    table, columns = what, 1
    if what in SKELETONS and len(rest) == 7:
        row, cls, stat = rest[4:]
        table = "F and P rows" if row[0] in "FP" else "A, B and M rows"
        table = f"shares, {table}" if cls == "full" else f"shares by size and reference, {table}"
        table, columns = ("usable" if stat == "usable" else table), 3
        if stat == "usable":
            table = f"usable, {'F and P rows' if row[0] in 'FP' else 'A, B and M rows'}"
    elif what in SKELETONS:
        table, columns = ("accuracy", 1) if len(rest) == 5 else ("cases", len(rest))
    elif what == "d":
        table, columns = f"d|{rest[0]}", {"W1": 3, "FP": 2, "PA": 1}[rest[0]]
        if rest[0] == "W1":
            table += f", {'F and P rows' if rest[6] in 'FP' else 'A, B and M rows'}"
    elif what == "rt":
        table, columns = ("rt ratio", 1) if rest[1] == "ratio" else ("rt", len(rest) - 3)
    elif what in ("range", "X"):
        table, columns = (what, 3) if what == "range" else (f"X|{rest[0]}", 2)
    parts = key.split("|")
    return table, "|".join(parts[:-columns]), "|".join(parts[-columns:])


Packed = dict[str, dict[str, Any]]


def packed(cells: Mapping[str, Any], *, whole: bool = False) -> Packed:
    """Flat keys as tables. ``whole``: no table may have a hole."""
    tables: dict[str, dict[str, dict[str, Any]]] = {}
    for key, cell in cells.items():
        table, row, column = place_of(key)
        tables.setdefault(table, {}).setdefault(row, {})[column] = cell
    out: Packed = {}
    for name, rows in tables.items():
        columns = list(dict.fromkeys(c for row in rows.values() for c in row))
        if whole and any(len(row) != len(columns) for row in rows.values()):
            raise ValueError(f"the table {name} has holes")
        lines = {row: [held.get(c) for c in columns] for row, held in rows.items()}
        out[name] = {"columns": columns, "rows": lines}
    return out


def unpacked(tables: Mapping[str, Any]) -> dict[str, Any]:
    return {
        f"{row}|{column}": cell
        for table in tables.values()
        for row, cells in table["rows"].items()
        for column, cell in zip(table["columns"], cells, strict=True)
    }


LAYOUT = (
    "flat, limits, words, by_size and no_value are tables: the key of a number in formats.md, "
    "section 5, is the name of its row, a bar, and the name of its column. Numbers have 6 digits, "
    "limits 4. The yellow share is what the red and the green one leave. limits: the 2.5 and 97.5 "
    "percentiles over 1,000 resamples. by_size: value, its limits, the word they alone give. "
    "no_value: judged rows without a value because of no reference, a blind time to the end of "
    "the period, too few events, a sample that is not linear. Every other key of section 5 is in "
    "the work directory, which the seeds make again."
)


def _with_limits(key: str) -> bool:
    """Whether the evidence shows the limits of a figure that has them. To keep the file small it
    does not for counts, by size and reference, for a gap class under the linearity check, and in
    real time for anything but the odds ratio."""
    what, *rest = key.split("|")
    if what == "rt":
        return rest[-1] == "psi"
    if what not in SKELETONS or len(rest) != 7:
        return True
    variant, row, cls, stat = rest[3:]
    return cls == "full" and stat in STATS[:3] and (len(row) == 1 or variant in BY_HAND)


def evidence_of(
    stored: Stored, worlds: Sequence[Skeleton], marks: Mapping[str, Any], sizes_: Found
) -> dict[str, Any]:
    flat: dict[str, float | None] = {}
    limits: dict[str, list[float] | None] = {}
    for found in [*(w.found for w in worlds), sizes_]:
        value, low, high, show = found.columns()
        for i in np.flatnonzero(show):
            key = found.keys[i]
            flat[key] = _number(float(value[i]), DIGITS)
            if math.isfinite(low[i]) and _with_limits(key):
                limits[key] = _pair(low[i], high[i])
    words = words_of({k: v for w in worlds for k, v in w.words.items()}, marks)
    if "withheld" in words:
        before = "by limits, before the marks"
        words = {"withheld": words["withheld"], before: packed(words[before])}
    else:
        words = {"by the marks and the limits": packed(words)}
    pages = {f"experiments/{PLAN.name}/{n}": sha256_hex(p) for n, p in plan_pages().items()}
    return {
        "synthetic": True,
        "label": SYNTHETIC,
        "layout": LAYOUT,
        "plan": pages,
        "stamp": {"study": stored.made_by, "judge": sha256_hex(Path(__file__).read_bytes())[:16]},
        "processor_hours": None,
        "processor_seconds": {k: _number(v, DIGITS) for k, v in stored.seconds.items()},
        "marks": dict(marks),
        "words": words,
        "by_size": _by_row({k: v for w in worlds for k, v in w.by_size.items()}, 1),
        "no_value": _by_row({k: v for w in worlds for k, v in w.reasons().items()}, 2),
        "flat": packed(flat, whole=True),
        "limits": packed(limits),
    }


def _by_row(cells: Mapping[str, Any], columns: int) -> Packed:
    """One table, whose columns are the last ``columns`` parts of the keys."""
    rows: dict[str, dict[str, Any]] = {}
    for key, cell in cells.items():
        parts = key.split("|")
        rows.setdefault("|".join(parts[:-columns]), {})["|".join(parts[-columns:])] = cell
    names = list(next(iter(rows.values()))) if rows else []
    lines = {row: [held[c] for c in names] for row, held in rows.items()}
    return {"all": {"columns": names, "rows": lines}}


def write_evidence(path: Path, evidence: Mapping[str, Any]) -> None:
    """One line a row of each table, so that a change of one figure is one line."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_written(evidence) + "\n", encoding="utf-8")


def _written(value: Any) -> str:
    if isinstance(value, Mapping) and value and not _is_row(value):
        return (
            "{\n" + ",\n".join(f"{json.dumps(k)}:{_written(v)}" for k, v in value.items()) + "\n}"
        )
    return json.dumps(value, separators=(",", ":"), allow_nan=False)


def _is_row(value: Mapping[str, Any]) -> bool:
    """A small group of plain values, which is written on one line."""
    return not any(isinstance(v, (Mapping, list)) for v in value.values())


NAMED_LIMIT = 10_000_000


def write_beside(
    beside: Path, worlds: Sequence[Skeleton], limit: int = NAMED_LIMIT
) -> dict[str, Any]:
    """``counts.npz`` and, if it is small enough, ``named.npz``."""
    beside.mkdir(parents=True, exist_ok=True)
    note = np.array(SYNTHETIC)
    counts = {k: v for w in worlds for k, v in w.code_counts().items()}
    np.savez_compressed(beside / "counts.npz", allow_pickle=False, label=note, **counts)
    named = {k: v for w in worlds for k, v in w.named_rows().items()}
    partial = beside / "named.part.npz"
    np.savez_compressed(partial, allow_pickle=False, label=note, **named)
    size = partial.stat().st_size
    out: dict[str, Any] = {"counts.npz": (beside / "counts.npz").stat().st_size, "named.npz": size}
    if size < limit:
        partial.replace(beside / "named.npz")
    else:
        partial.unlink()
        out["note"] = "named.npz would be 10 MB or more and is left out"
    return out


def judge(
    stored: Stored, *, check: Any = None, recount: Any = None, program: Any = None,
    keep: Path | None = None, recount_at: Path | None = None,
    new_rows: Sequence[int] = NEW_ROWS,
) -> tuple[dict[str, Any], list[Skeleton]]:  # fmt: skip
    compared, worlds = Recount(recount), []
    for name, rows in stored.rows.items():
        world = Skeleton(name, rows, stored.labels[name])
        compared.compare(world.found)
        if recount is not None and recount_at is not None:
            compared.compare_whole(name, world.found, recount, recount_at)
        if keep is not None:
            world.found.save(keep / f"judged-{name}.npz")
        world.found = world.found.shown()
        worlds.append(world)
    fixed = sizes(new_rows)
    compared.compare(fixed)
    if keep is not None:
        shown = [k for found in (*(w.found for w in worlds), fixed) for k in found.keys]
        (keep / "shown-keys.json").write_text(json.dumps(shown) + "\n", encoding="utf-8")
    marks = marks_of(stored, worlds, compared, check=check, program=program, counted=recount)
    return evidence_of(stored, worlds, marks, fixed), worlds


# --------------------------------------------------------------------------- tables to read
class Reader:
    """An evidence file, as the tables ask for it."""

    def __init__(self, evidence: Mapping[str, Any]) -> None:
        self.flat, self.limits = unpacked(evidence["flat"]), unpacked(evidence["limits"])
        for key in [k for k in self.flat if k.endswith("|red") and place_of(k)[0][:6] == "shares"]:
            start = key.removesuffix("red")
            red, green = self.flat[key], self.flat[f"{start}green"]
            self.flat[f"{start}yellow"] = None if red is None else max(0.0, 1.0 - red - green)
        words = dict(evidence["words"])
        self.withheld = words.pop("withheld", None)
        self.words = unpacked(next(iter(words.values())))
        self.by_size = unpacked(evidence["by_size"])
        self.no_value = unpacked(evidence["no_value"])
        self.skeletons = [s for s in SKELETONS if f"{s}|cases|0" in self.flat]

    def number(self, key: str) -> str:
        value = self.flat.get(key)
        return "none" if value is None else _short(value)

    def both(self, key: str) -> str:
        pair = self.limits.get(key)
        if pair is None or self.flat.get(key) is None:
            return self.number(key)
        return f"{self.number(key)} ({_short(pair[0])} to {_short(pair[1])})"

    def said(self, key: str) -> str:
        return f"{self.both(key)}: {self.words.get(key, 'no word')}"


def _short(value: float) -> str:
    if value == 0 or (float(value).is_integer() and abs(value) < 1e6):
        return str(int(value))
    return f"{value:.3f}" if abs(value) >= 0.0995 else f"{value:.2g}"


def _markdown(title: str, head: Sequence[str], rows: Iterable[Sequence[str]]) -> str:
    lines = [f"### {title}", "", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(lines) + "\n"


SHOWN_CLASSES = tuple(c for c in CLASSES if c not in ("full", "all"))


def _cells_of(variants: Sequence[str] = BY_HAND) -> Iterator[tuple[str, str, str]]:
    return itertools.product(WORLDS, READINGS, variants)


def _reading_rv(reading: str, main: bool) -> str:
    ref, of_f, of_m = READINGS[reading]
    return f"{REFERENCES[ref]}:{VALUES[of_m if main else of_f]}"


def table_headline(r: Reader, s: str) -> str:
    rows = []
    for w, rd, x in _cells_of():
        m = f"PM|{s}|{w}|2d|{_reading_rv(rd, True)}|{x}"
        keys = (f"PF|{s}|{w}|{rd}|{x}", m, f"Ptable|{s}|{w}|{rd}|{x}")
        rows.append([w, rd, x, *(r.said(k) for k in keys)])
    head = ["World", "Reading", "Variant", "Two of two rows red", "Mainshock side, 2 days", "Both"]
    return _markdown(f"{s}: how often the published table comes out", head, rows)


def table_beside(r: Reader, s: str) -> str:
    rows = []
    for w, rd in itertools.product(WORLDS, READINGS):
        rv = _reading_rv(rd, True)
        cells = [r.both(f"PF|{s}|{w}|{rd}|{x}") for x in ("check", "careful+check")]
        cells += [r.both(f"PM|{s}|{w}|2d|{rv}|{x}") for x in ("check", "careful+check")]
        rows.append([w, rd, *cells, *(r.both(f"PM|{s}|{w}|1d|{rv}|{x}") for x in BY_HAND)])
    head = ["World", "Reading", "PF, check", "PF, careful and check", "PM, check",
            "PM, careful and check", "PM at 1 day", "PM at 1 day, careful"]  # fmt: skip
    first = _markdown(f"{s}: the check variants and the other blind time", head, rows)
    others = SHOWN_MAIN[2:]
    rows = [
        [w, x, *(r.both(f"PM|{s}|{w}|2d|{rv}|{x}") for rv in others)]
        for w, x in itertools.product(WORLDS, BY_HAND)
    ]
    second = _markdown(
        f"{s}: the mainshock side at 2 days by other values", ["World", "Variant", *others], rows
    )
    settings = [f"two F rows of any gap, {name}" for name in SETTINGS]
    rows = [
        [w, rd, *(r.both(f"PFany|{s}|{w}|{name}|{rd}|plain") for name in SETTINGS),
         r.both(f"dep|{s}|{w}|{rd}")]
        for w, rd in itertools.product(WORLDS, READINGS)
    ]  # fmt: skip
    head = ["World", "Reading", *settings, "dependence of an F row and its B row"]
    return "\n".join([first, second, _markdown(f"{s}: two rows of any gap", head, rows)])


def table_shares(r: Reader, s: str) -> str:
    parts = []
    for name, variant in itertools.product(SETTINGS, BY_HAND):
        rows = []
        for w, rd in itertools.product(WORLDS, READINGS):
            for row in ("F", "F0", "F1", "F2", "F3", "P", "A", "B", "M"):
                start = f"{s}|{w}|{name}|{_reading_rv(rd, row in 'ABM')}|{variant}|{row}|full"
                colours = [r.both(f"{start}|{c}") for c in STATS[:3]]
                rows.append([w, rd, row, *colours, r.number(f"{start}|n")])
        head = ["World", "Reading", "Rows", "Red", "Yellow", "Green", "Rows with a value"]
        title = f"{s}, setting {name}, {variant}: shares among rows with a full window"
        parts.append(_markdown(title, head, rows))
    return "\n".join(parts)


def table_no_value(r: Reader, s: str) -> str:
    """Why rows have no value, as shares of the judged rows, and how many have one and a full
    window."""
    rows = []
    for w, name, rd, x, row in itertools.product(WORLDS, SETTINGS, READINGS, VARIANTS, "FPAB"):
        counts = r.no_value[f"{s}|{w}|{name}|{rd}|{x}|{row}"]
        judged = r.flat[f"{s}|judged|{row}"]
        full = r.flat[f"{s}|{w}|{name}|{_reading_rv(rd, row in 'AB')}|{x}|{row}|full|n"]
        shares = [c / judged if judged else 0.0 for c in (*counts, sum(counts), full)]
        rows.append([w, name, rd, x, row, *(_short(v) for v in shares)])
    head = ["World", "Setting", "Reading", "Variant", "Rows", *REASONS.values(), "No value at all",
            "A value and a full window"]  # fmt: skip
    return _markdown(f"{s}: why rows have no value, shares of the judged rows", head, rows)


def table_accuracy(r: Reader, s: str) -> str:
    """The null's expected table in the shape of the published one."""
    names = ("acc", "bacc", "acc_strict", "bacc_strict")
    rows = [
        ["published", "", "", "2, 0, 0", "1, 8, 18", *(r.number(f"published|{n}") for n in names)],
        ["knows nothing", "", "", "0, 0, 2", "0, 0, 27",
         r.number("knownothing|acc"), *(_short(KNOWS_NOTHING[n]) for n in names[1:])],
    ]  # fmt: skip
    for w, name, (rd, x) in itertools.product(
        WORLDS, SETTINGS, itertools.product(READINGS, BY_HAND)
    ):
        expected = []
        for row, many in (("F", 2), ("M", 27)):
            start = f"{s}|{w}|{name}|{_reading_rv(rd, row == 'M')}|{x}|{row}|full"
            shares = [r.flat.get(f"{start}|{c}") for c in STATS[:3]]
            expected.append(", ".join("none" if v is None else f"{many * v:.1f}" for v in shares))
        figures = [r.both(f"{s}|{w}|{name}|{rd}|{x}|{n}") for n in names]
        rows.append([w, name, f"{rd}, {x}", *expected, *figures])
    head = ["World", "Setting", "Reading", "2 foreshock rows: red, yellow, green",
            "27 others: red, yellow, green", "Accuracy", "Balanced", "Accuracy, yellow counted",
            "Balanced, yellow counted"]  # fmt: skip
    return _markdown(f"{s}: the published table beside the null's", head, rows)


def table_faults(r: Reader, s: str) -> str:
    rows, label = [], []
    for w, name, rd in itertools.product(WORLDS, SETTINGS, READINGS):
        f, m = _reading_rv(rd, False), _reading_rv(rd, True)
        if w != "W1":
            start = f"d|W1|{s}|{w}|{name}"
            keys = [f"{start}|{rv}|plain|{row}|full|{c}" for rv, row, c in (
                (f, "F", "red"), (f, "P", "red"), (m, "M", "green"), (m, "M", "red"))]  # fmt: skip
            rows.append([w, name, rd, *(r.both(k) for k in keys)])
        start = f"{s}|{w}|{name}|{f}|plain"
        gaps = [r.both(f"d|FP|{start}|{g}|red") for g in ("all", "0", "1", "2", "3")]
        label.append([w, name, rd, *gaps, r.both(f"d|PA|{start}|red")])
    head = ["World", "Setting", "Reading", "Red, F", "Red, P", "Green, M", "Red, M"]
    first = _markdown(f"{s}: what each fault adds to the share in W1, plain", head, rows)
    head = ["World", "Setting", "Reading", "F minus P, all gaps", "under 12 h", "12 h to 3 d",
            "3 to 10 d", "10 to 100 d", "P minus A"]  # fmt: skip
    second = _markdown(f"{s}: what the label and the short window add to red, plain", head, label)
    return f"{first}\n{second}"


def table_ranges(r: Reader, s: str) -> str:
    rows = []
    for w in WORLDS:
        cells = []
        for name in ("F|red", "M|green", "M|red"):
            low, middle, high, count = (
                r.number(f"range|{s}|{w}|{name}|{k}") for k in ("min", "median", "max", "count")
            )
            cells += [f"{low}, {middle}, {high}", count]
        rows.append([w, *cells])
    head = ["World", "Red, F (of 384)", "with rows", "Green, M (of 768)", "with rows",
            "Red, M (of 768)", "with rows"]  # fmt: skip
    first = _markdown(f"{s}: smallest, median, largest over the grid", head, rows)
    ends = (("kind", "F|red"), ("unkind", "F|red"), ("kind", "M|green"), ("unkind", "M|green"),
            ("unkind", "M|red"))  # fmt: skip
    rows = [
        [w, rd, *(r.both(f"X|{end}|{s}|{w}|{rd}|{what}") for end, what in ends)]
        for w, rd in itertools.product(WORLDS, READINGS)
    ]
    head = ["World", "Reading", *(f"{what.replace('|', ' ')}, {end}" for end, what in ends)]
    return first + "\n" + _markdown(f"{s}: blind time chosen row by row (arm X)", head, rows)


def on_grid(odds: float | None) -> str:
    """Where an odds ratio lies among those the sizes are given for."""
    if odds is None:
        return "none"
    below = [k for k in ODDS if k <= odds]
    above = [k for k in ODDS if k > odds]
    if not below:
        return f"under {ODDS[0]}"
    return f"{below[-1]} to {above[0]}" if above else f"{ODDS[-1]} or more"


def table_real_time(r: Reader, s: str) -> str:
    rows = []
    for w, b, t, m, v in itertools.product(WORLDS, (0, 1), range(3), (0, 1), (0, 1)):
        start = f"rt|{s}|{w}|b{b}t{t}m{m}v{v}"
        rule = f"{('1 h', '12 h')[b]}, {TIMES[t]:.0f} d, {('0.2', '0.4')[m]}, {('all', 'last')[v]}"
        odds = r.flat.get(f"{start}|psi")
        cells = [r.both(f"{start}|F|red"), r.number(f"{start}|F|n"), r.both(f"{start}|M|red"),
                 r.number(f"{start}|M|n"), r.both(f"{start}|psi"), on_grid(odds),
                 r.number(f"{start}|coloured|F"), r.number(f"{start}|coloured|M")]  # fmt: skip
        rows.append([w, rule, *cells])
    head = ["World", "Blind, read at, margin, value", "Red, F", "rows", "Red, M", "rows",
            "Odds ratio", "on the grid", "Coloured, F", "Coloured, M"]  # fmt: skip
    first = _markdown(f"{s}: read in real time", head, rows)
    ratio = [[f"{t:.0f} d", r.number(f"rt|{s}|ratio|{i}"), _short(_readable(r, s, i))]
             for i, t in enumerate(TIMES)]  # fmt: skip
    head = ["Read at", "Cases none followed for each still to be followed", "Share of F cases left"]
    return first + "\n" + _markdown(f"{s}: how many at each reading time", head, ratio)


def _readable(r: Reader, s: str, i: int) -> float:
    """The share of F cases whose follower comes after the reading time."""
    ratio, cases = r.flat.get(f"rt|{s}|ratio|{i}"), [r.flat[f"{s}|cases|{k}"] for k in range(3)]
    followed = cases[1] + cases[2]
    return float(cases[0] / ratio / followed) if ratio and followed else 0.0


def years(n: float) -> tuple[float, float, float]:
    """Years to ``n`` usable foreshock rows at the rate of the method's own record, with the ends
    that the exact Poisson interval of its count of 2 gives."""
    low = stats.chi2.ppf(0.025, 2 * RECORD_COUNT) / 2.0
    high = stats.chi2.ppf(0.975, 2 * RECORD_COUNT + 2) / 2.0
    return n * RECORD_YEARS / RECORD_COUNT, n * RECORD_YEARS / high, n * RECORD_YEARS / low


def table_need(r: Reader) -> str:
    parts = []
    for k in RATIOS:
        rows = []
        for hit, alarm in itertools.product(HITS, ALARMS):
            cells = []
            for odds in ODDS:
                n = r.flat.get(f"need|{k}|{odds}|{hit}|{alarm}")
                middle, low, high = years(n or 0)
                cells.append(f"{n:.0f} rows, {middle:.0f} years ({low:.0f} to {high:.0f})"
                             if n else "more than 200")  # fmt: skip
            rows.append([str(hit), str(alarm), *cells])
        head = ["True red share, F", "False alarms", *(f"odds above {o}" for o in ODDS)]
        parts.append(_markdown(f"Foreshock rows needed, {k} others for each", head, rows))
    rows = [
        [g1, *(r.number(f"needM|{g1}|{g0}") if r.flat.get(f"needM|{g1}|{g0}") else "none to 500"
               for g0 in GREEN_NULL)]
        for g1 in GREEN_TRUE
    ]  # fmt: skip
    head = ["True green share", *(f"null's {g0}" for g0 in GREEN_NULL)]
    parts.append(_markdown("Mainshock rows needed", head, rows))
    shares = [[s, *(_short(_readable(r, s, i)) for i in range(3))] for s in r.skeletons]
    title = "Divide the years by this: F cases whose follower is still to come"
    parts.append(_markdown(title, ["World", *(f"at {t:.0f} d" for t in TIMES)], shares))
    return "\n".join(parts)


def table_noise(r: Reader, s: str) -> str:
    """By size class and reference, with the F distribution beside the pool rows of W1."""
    head = ["World", "Setting", "Reading", "Class", "Red, F", "Green, F", "rows", "Red, M",
            "Green, M", "A rows"]  # fmt: skip
    rows = []
    for w, name, rd, c in itertools.product(WORLDS, SETTINGS, READINGS, SHOWN_CLASSES):
        f = f"{s}|{w}|{name}|{_reading_rv(rd, False)}|plain|F|{c}"
        m = f"{s}|{w}|{name}|{_reading_rv(rd, True)}|plain|M|{c}"
        cells = [r.both(f"{f}|red"), r.both(f"{f}|green"), r.number(f"{f}|n")]
        cells += [r.both(f"{m}|red"), r.both(f"{m}|green"), r.number(f"{m}|n")]
        rows.append([w, name, rd, c, *cells])
    first = _markdown(f"{s}: by number of events and by reference, plain", head, rows)
    rows = []
    for name in SETTINGS:
        own = f"{s}|W1|{name}|text:all|plain|F|pool"
        keys = (f"{own}|red", f"fdist|{s}|{name}|red", f"{own}|green", f"fdist|{s}|{name}|green")
        rows.append([name, *(r.number(k) for k in keys)])
    head = ["Setting", "Red", "by the F distribution", "Green", "by the F distribution"]
    second = _markdown(f"{s}: rows of W1 on the pool", head, rows)
    rows = [[w, r.both(f"linearity|{s}|{w}|removed")] for w in WORLDS]
    head = ["World", "Share of rows that lose their value"]
    third = _markdown(f"{s}: what the linearity check removes", head, rows)
    return "\n".join([first, second, third])


def table_sizes(r: Reader, s: str) -> str:
    """The headline cells for middle and large sequences apart: does the word differ?"""
    rows = []
    for key, (value, low, high, word) in r.by_size.items():
        cls, what, skeleton, world, *tail = key.split("|")
        if skeleton == s:
            shown = "none" if value is None else _short(value)
            if low is not None:
                shown += f" ({_short(low)} to {_short(high)})"
            whole = r.words[key.split("|", 1)[1]]
            rows.append([world, what, ", ".join(tail), cls, shown, word, whole])
    head = ["World", "Figure", "Cell", "Class", "Value", "Word by limits", "Word of both classes"]
    return _markdown(f"{s}: headline cells by size class", head, rows)


PER_SKELETON: tuple[Callable[[Reader, str], str], ...] = (
    table_headline, table_beside, table_sizes, table_shares, table_no_value, table_noise,
    table_accuracy, table_faults, table_ranges, table_real_time,
)  # fmt: skip


def tables(evidence: Mapping[str, Any]) -> str:
    """Every table of a results page, as GitHub markdown."""
    r = Reader(evidence)
    states = ", ".join(f"{k} {m['state']}" for k, m in evidence["marks"].items())
    parts = [f"{evidence['label']}\n\nMarks: {states}.\n"]
    if evidence.get("development"):
        parts.append("**Development batches or made-up rows: not a result.**\n")
    if r.withheld:
        parts.append(
            f"**No verdict ({r.withheld}).** The words below are what the limits alone say.\n"
        )
    for s in r.skeletons:
        parts += [table(r, s) for table in PER_SKELETON]
    return "\n".join([*parts, table_need(r)])


# --------------------------------------------------------------------------- command line
def _read(path: Path | None) -> Any:
    return None if path is None else json.loads(path.read_text(encoding="utf-8"))


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Judge the SYNTHETIC traffic-light null")
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("judge", help="stored rows to figures, limits, marks and words")
    two = commands.add_parser("tables", help="an evidence file to markdown tables")
    for command in (one, two):
        place = Path("docs/evidence/traffic_light_null.json")
        command.add_argument("--evidence", type=Path, default=place)
    one.add_argument("--work", type=Path, required=True)
    for name in ("check", "recount", "program-check"):
        one.add_argument(f"--{name}", type=Path)
    one.add_argument("--beside", type=Path, help="for counts.npz and named.npz; beside the plan")
    one.add_argument(
        "--development", action="store_true", help="accept batches from 900 on; never a result"
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "tables":
        sys.stdout.write(tables(_read(args.evidence)))
        return 0
    started = time.process_time()
    beside = args.beside or PLAN
    if args.development and {beside.resolve(), args.evidence.resolve().parent} & {PLAN, RECORD}:
        sys.stderr.write("SYNTHETIC: a rehearsal is not written into the repository's record\n")
        return 2
    try:
        stored = load(args.work, args.development)
    except (OSError, RuntimeError) as error:
        sys.stderr.write(f"SYNTHETIC: nothing is judged: {error}\n")
        return 3
    check, recount = _read(args.check), _read(args.recount)
    for name, file in (("reference, stored cases", check), ("reference, recount", recount)):
        if file is not None:
            stored.seconds[name] = float(file.get("stamp", {}).get("processor_seconds", 0.0))
    evidence, worlds = judge(
        stored,
        check=check,
        recount=recount,
        program=_read(args.program_check),
        keep=args.work,
        recount_at=None if args.recount is None else args.recount.parent,
    )
    evidence["files"] = write_beside(beside, worlds)
    if args.development:
        evidence["development"] = True
    spent = time.process_time() - started
    evidence["processor_seconds"]["judge"] = round(spent, 1)
    evidence["processor_hours"] = _number(
        sum(evidence["processor_seconds"].values()) / 3600.0, DIGITS
    )
    write_evidence(args.evidence, evidence)
    states = {k: m["state"] for k, m in evidence["marks"].items()}
    sys.stdout.write(f"SYNTHETIC: {json.dumps(states)}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""The blind count: are there enough cases to test the aftershock table's chance of a larger one?

It prints one word, and nothing else anywhere::

    python -m rupture.pipelines.larger_aftershock_count --synthetic SEED [--about N]
    python -m rupture.pipelines.larger_aftershock_count --catalogue FILE

The first draws a SYNTHETIC catalogue in memory and prints ``SYNTHETIC: enough`` or ``SYNTHETIC:
not enough``. The second is for a real list and prints ``enough`` or ``not enough``; it refuses
every file (one line on stderr, exit 2) unless the rule,
``experiments/_drafts/larger-aftershock-count-rule.md``, carries the one line ``Status: FROZEN``
(today it says ``Status: DRAFT``), while the zones in this file are a stand-in (they are), and
after that every file without a committed approval that names the rule, the file and this program.

**It never records, for a case, whether anything followed it, or how large that was.**
:func:`open_cases` returns a zone, a region and a magnitude for each case and no more. It looks past
a case in two places: for a listed earthquake inside a reserved area within ten days (its place
only), and for one in the same second. Followers matter in one further way: they block later
earthquakes, so they lower the number of cases and can reach the word.
No number of cases is printed, logged or written, nor is any error that could hold one. How long a
run takes does grow with the number of cases: whoever runs it on a real file should not time it.

The refusals guard against an accident, not against intent: they are on the command line only, the
functions below can be imported, and "committed" means at the HEAD of this checkout. The rule asks
for the approval to reach ``main`` through a pull request of the owner's before any run.

What the word means: with the cases as they lie, test T3 of ``experiments/_larger-aftershock-chance/
plan.md`` says "too low" often enough in made-up outcomes of a table low by a factor of 2.
"""

from __future__ import annotations

import argparse
import csv
import functools
import hashlib
import io
import json
import math
import os
import subprocess
import sys
import warnings
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

import numpy as np
from shapely.geometry import Polygon

from rupture.adapters.sources.regions import (
    contains,
    default_regions_root,
    load_region,
    region_polygon,
)
from rupture.pipelines.larger_aftershock_chance import (
    LEVEL,
    REGIONS,
    BoolArray,
    Cases,
    FloatArray,
    IntArray,
    code,
    drawn_tests,
    kind_of,
    shift_of,
    table,
)
from rupture.pipelines.larger_aftershock_chance_judge import COLUMNS, REGION_NAMES, ROWS

ROOT = Path(__file__).resolve().parents[3]
RULE = "experiments/_drafts/larger-aftershock-count-rule.md"
APPROVAL = "experiments/_larger-aftershock-chance/approval.json"
REGIME = "data/reference/oaf_tectonic_regime"
REGIME_FILE = "TectonicRegimeTable.dat"
DRAFT_LINE = "Status: DRAFT"
FROZEN_LINE = "Status: FROZEN"
APPROVAL_KEYS = (
    "approved_by",
    "approved_on",
    "rule_sha256",
    "catalogue_sha256",
    "program_sha256",
    "retrieved_at",
)
COLUMNS_READ = ("time", "latitude", "longitude", "depth", "mag", "magType")

# ---------------------------------------------------------------- the rule
FIRST_DAY = datetime(2016, 3, 22, tzinfo=UTC)
"""PROPOSED, and OPEN in the draft rule: the day after the date in the name of the table's file."""
LIST_FROM = datetime(2013, 3, 22, tzinfo=UTC)
"""Three years before the first day: the list has to start by then."""
MOMENT_TYPES = frozenset({"mww", "mwc", "mwb", "mwr", "mw"})
LOWEST_LISTED = 60
DEEPEST_LISTED_KM = 70.0
DEEPEST_CASE_KM = 50.0
HIGHEST_IN_TABLE = 94
EARTH_KM = 6371.0
LEAST_REACH_KM = 5.0
RESERVED = ("california", "nepal-himalaya", "turkiye-eaf")
ZONE_DEGREES = 15
ZONES_ARE_A_STAND_IN = True
"""Squares are not zones. While this is true no real list is read, whatever is approved."""
ZONE_ROWS, ZONE_COLUMNS = 180 // ZONE_DEGREES, 360 // ZONE_DEGREES

SECOND = 1_000_000
DAY = 86_400 * SECOND
"""Times are whole microseconds since 1970, UTC."""
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
BLOCKS_DAYS = (90, 365, 1095)
"""Under M 7, from M 7, from M 8."""
RESERVED_BEFORE, RESERVED_AFTER, LAST_DAYS = 90 * DAY, 10 * DAY, 10 * DAY

# ---------------------------------------------------------------- what "enough" is
SEED = (20270102, 120)
REPETITIONS = 1000
FACTOR = 2.0
TRUTH_TIES = (0.0, 0.5)
FOUND_SHARE = 0.8

TABLE_KEY: dict[str, str] = {
    "ACR (deep)": "ANSR-DEEPCON",
    "ACR (hot spot)": "ANSR-HOTSPOT",
    "ACR (oceanic boundary)": "ANSR-OCEANBD",
    "ACR (shallow)": "ANSR-SHALCON",
    "ACR deep (above slab)": "ANSR-ABSLDEC",
    "ACR oceanic boundary (above slab)": "ANSR-ABSLOCB",
    "ACR shallow (above slab)": "ANSR-ABSLSHC",
    "SCR (above slab)": "SCR-GENERIC",
    "SCR (generic)": "SCR-GENERIC",
    "SOR (above slab)": "SOR-GENERIC",
    "SOR (generic)": "SOR-GENERIC",
    "SZ (generic)": "SZ-GENERIC",
    "SZ (inland/back-arc)": "SZ-INLBACK",
    "SZ (on-shore)": "SZ-ONSHORE",
    "SZ (outer-trench)": "SZ-OUTERTR",
}
"""The regime file's 15 names and the plan's 13 regions. The table gives the two stable regions
above a slab the same parameters as their generic rows."""


class CountRefusedError(RuntimeError):
    """Its message is a fixed sentence and never holds a number taken from a catalogue."""


def microseconds(when: datetime) -> int:
    return (when - EPOCH) // timedelta(microseconds=1)


# ---------------------------------------------------------------- the list
@dataclass(frozen=True, slots=True)
class Earthquakes:
    """One entry for each row. Magnitudes are whole tenths, as printed."""

    time: IntArray
    latitude: FloatArray
    longitude: FloatArray
    depth: FloatArray
    tenths: IntArray
    moment: BoolArray
    """Whether the magnitude is of a moment type."""

    def take(self, at: IntArray) -> Earthquakes:
        return Earthquakes(
            self.time[at],
            self.latitude[at],
            self.longitude[at],
            self.depth[at],
            self.tenths[at],
            self.moment[at],
        )


def listed(every: Earthquakes) -> Earthquakes:
    """What the rule sees at all, by time. The rest opens no case and blocks nothing."""
    kept = np.flatnonzero(
        every.moment & (every.tenths >= LOWEST_LISTED) & (every.depth <= DEEPEST_LISTED_KM)
    )
    return every.take(kept[np.argsort(every.time[kept], kind="stable")])


def reach_km(tenths: IntArray) -> FloatArray:
    """Three fault lengths (Wells & Coppersmith 1994), at least 5 km."""
    return np.asarray(np.maximum(LEAST_REACH_KM, 3.0 * 10.0 ** (-2.44 + 0.59 * (tenths / 10.0))))


def blocks_for(tenths: IntArray) -> IntArray:
    days = np.array(BLOCKS_DAYS, dtype=np.int64)
    return np.asarray(days[(tenths >= 70).astype(np.int64) + (tenths >= 80)] * DAY)


def distance_km(
    latitude: float, longitude: float, latitudes: FloatArray, longitudes: FloatArray
) -> FloatArray:
    """Great circle, by haversines."""
    y, ys = math.radians(latitude), np.radians(latitudes)
    across = np.radians(longitudes - longitude)
    h = np.sin((ys - y) / 2.0) ** 2 + math.cos(y) * np.cos(ys) * np.sin(across / 2.0) ** 2
    return np.asarray(2.0 * EARTH_KM * np.arcsin(np.sqrt(np.minimum(h, 1.0))))


# ---------------------------------------------------------------- places
def regime_reader(raw: bytes) -> Callable[[float, float], str]:
    """Nearest grid point of TectonicRegimeTable.dat, as TectonicRegimeTable.java looks it up.

    15 counts, then for each row of latitude the number of runs, where each starts, and whose each
    is. Longitude +180 is the last column and -180 the first.
    """
    numbers = np.array(raw.decode("ascii").split(), dtype=np.int64)
    at, rows = len(REGION_NAMES), []
    for _ in range(ROWS):
        n = int(numbers[at])
        rows.append((numbers[at + 1 : at + 1 + n], numbers[at + 1 + n : at + 1 + 2 * n]))
        at += 1 + 2 * n
    if at != len(numbers) or int(numbers[: len(REGION_NAMES)].sum()) != ROWS * COLUMNS:
        msg = "the regime table does not have its format"
        raise CountRefusedError(msg)

    def name(latitude: float, longitude: float) -> str:
        east = longitude - 360.0 if longitude > 180.0 else longitude
        row = math.floor((latitude + 90.0) / 180.0 * (ROWS - 1) + 0.5)
        column = math.floor((east + 180.0) / 360.0 * (COLUMNS - 1) + 0.5)
        starts, whose = rows[row]
        return REGION_NAMES[int(whose[np.searchsorted(starts, column, side="right") - 1])]

    return name


@dataclass(frozen=True, slots=True)
class Places:
    """Which region of the table a point has, and which points are reserved."""

    regime: Callable[[float, float], str]
    reserved: tuple[Polygon, ...]

    def region(self, latitude: float, longitude: float) -> int:
        return REGIONS.index(TABLE_KEY[self.regime(latitude, longitude)])

    def is_reserved(self, latitude: float, longitude: float) -> bool:
        return any(contains(polygon, longitude, latitude) for polygon in self.reserved)


@functools.cache
def places(root: Path = ROOT) -> Places:
    folder = root / REGIME
    raw = (folder / REGIME_FILE).read_bytes()
    provenance = json.loads((folder / "provenance.json").read_text(encoding="utf-8"))
    if hashlib.sha256(raw).hexdigest() != provenance["files"][REGIME_FILE]["sha256"]:
        msg = "the regime table is not the file its provenance records"
        raise CountRefusedError(msg)
    regions = default_regions_root(root)
    return Places(
        regime_reader(raw), tuple(region_polygon(load_region(regions, r)) for r in RESERVED)
    )


def zone_of(latitude: float, longitude: float) -> int:
    """A STAND-IN: squares of 15 degrees. The draft rule leaves the zones OPEN, and says that
    nobody should count with these."""
    east = longitude - 360.0 if longitude > 180.0 else longitude
    row = min(math.floor((latitude + 90.0) / ZONE_DEGREES), ZONE_ROWS - 1)
    column = min(math.floor((east + 180.0) / ZONE_DEGREES), ZONE_COLUMNS - 1)
    return row * ZONE_COLUMNS + column


# ---------------------------------------------------------------- the cases
@dataclass(frozen=True, slots=True)
class Found:
    """The cases by time, and all that is ever known of them."""

    zone: IntArray
    region: IntArray
    tenths: IntArray


def open_cases(every: Earthquakes, retrieved: int, where: Places) -> Found:
    """Section 3 of the draft rule. ``retrieved`` is in microseconds, as every time is."""
    x = listed(every)
    reach, blocks, second = reach_km(x.tenths), blocks_for(x.tenths), x.time // SECOND
    is_reserved = np.array(
        [where.is_reserved(a, b) for a, b in zip(x.latitude, x.longitude, strict=True)],
        dtype=np.bool_,
    )
    reserved = x.take(np.flatnonzero(is_reserved))

    def near(i: int, y: Earthquakes, lo: int, hi: int) -> FloatArray:
        return distance_km(
            float(x.latitude[i]), float(x.longitude[i]), y.latitude[lo:hi], y.longitude[lo:hi]
        )

    def opens(i: int) -> bool:
        now = int(x.time[i])
        lo, hi = np.searchsorted(x.time, [now - max(BLOCKS_DAYS) * DAY, now], side="left").tolist()
        within = near(i, x, lo, hi) <= np.maximum(reach[i], reach[lo:hi])
        if np.any(within & (now - x.time[lo:hi] <= blocks[lo:hi])):
            return False
        lo = int(np.searchsorted(second, second[i], side="left"))
        hi = int(np.searchsorted(second, second[i], side="right"))
        together = near(i, x, lo, hi) <= np.maximum(reach[i], reach[lo:hi])
        if np.count_nonzero(together) > 1:  # itself, and another
            return False
        # the one look at what comes after a case, and only at whether its place is reserved
        lo = int(np.searchsorted(reserved.time, now - RESERVED_BEFORE, side="left"))
        hi = int(np.searchsorted(reserved.time, now + RESERVED_AFTER, side="right"))
        return not (is_reserved[i] or np.any(near(i, reserved, lo, hi) <= reach[i]))

    may = (
        (x.depth <= DEEPEST_CASE_KM)
        & (x.time >= microseconds(FIRST_DAY))
        & (x.time < retrieved - LAST_DAYS)
    )
    at = np.array([i for i in np.flatnonzero(may).tolist() if opens(i)], dtype=np.int64)
    points = [(float(x.latitude[i]), float(x.longitude[i])) for i in at]
    return Found(
        np.array([zone_of(*p) for p in points], dtype=np.int64),
        np.array([where.region(*p) for p in points], dtype=np.int64),
        np.minimum(x.tenths[at], HIGHEST_IN_TABLE),
    )


# ---------------------------------------------------------------- enough
def needed(repetitions: int) -> int:
    """80 % and three standard errors: 838 of 1,000."""
    error = math.sqrt(FOUND_SHARE * (1.0 - FOUND_SHARE) / repetitions)
    return math.ceil(repetitions * (FOUND_SHARE + 3.0 * error))


def made_up_outcomes(found: Found, tie: float, rng: np.random.Generator) -> Cases:
    """SYNTHETIC outcomes for the cases, from the table moved up by a factor of 2: worlds F2 (tie 0)
    and G2 (tie one half) of the plan, with the cases held where they are."""
    t, kind = table("printed"), kind_of(found.region, found.tenths)
    names, zone = np.unique(found.zone, return_inverse=True)
    shared = rng.standard_normal(len(names))
    z = math.sqrt(tie) * shared[zone] + math.sqrt(1.0 - tie) * rng.standard_normal(len(kind))
    rate = t.rate[kind, t.index_of_a(kind, z)] * 10.0 ** shift_of(FACTOR)[kind]
    return Cases(
        np.asarray(zone, dtype=np.int64),
        found.region,
        found.tenths,
        rng.random(len(kind)) < -np.expm1(-rate),
    )


def says_too_low(made: Cases, rng: np.random.Generator) -> bool:
    """Test T3 of the plan against the printed reference."""
    by_tie, _ = drawn_tests(made, "printed", rng)
    return max(low for low, _ in by_tie.values()) <= LEVEL


def is_enough(found: Found, repetitions: int, *, stop_early: bool = True) -> bool:
    """Each truth has a stream of its own, so stopping early in one cannot move the other."""
    if not len(found.zone):
        return False
    wanted = needed(repetitions)
    streams = np.random.SeedSequence(SEED).spawn(len(TRUTH_TIES))
    answers = []
    for tie, stream in zip(TRUTH_TIES, streams, strict=True):
        rng, hits = np.random.default_rng(stream), 0
        for done in range(repetitions):
            settled = hits >= wanted or hits + repetitions - done < wanted
            if stop_early and settled:
                break
            hits += says_too_low(made_up_outcomes(found, tie, rng), rng)
        answers.append(hits >= wanted)
        if stop_early and not answers[-1]:
            break
    return all(answers)


# ---------------------------------------------------------------- SYNTHETIC catalogues
SPAN = (LIST_FROM, datetime(2027, 1, 2, tzinfo=UTC))
CENTRES = 300
CENTRE_KM = 50.0
FOLLOWERS, FOLLOWER_DAYS, FOLLOWER_KM = 0.4, 30, 30.0
SHARE_OPENING = 0.64
"""Roughly the share of spontaneous earthquakes after the first day that open a case."""


def _moved(
    latitude: FloatArray, longitude: FloatArray, km: float, rng: np.random.Generator
) -> tuple[FloatArray, FloatArray]:
    """Each point moved up to ``km`` in any direction."""
    far = rng.uniform(0.0, km / EARTH_KM, len(latitude))
    way = rng.uniform(0.0, 2.0 * math.pi, len(latitude))
    y = np.radians(latitude)
    to = np.arcsin(np.sin(y) * np.cos(far) + np.cos(y) * np.sin(far) * np.cos(way))
    across = np.arctan2(np.sin(way) * np.sin(far) * np.cos(y), np.cos(far) - np.sin(y) * np.sin(to))
    return np.degrees(to), (longitude + np.degrees(across) + 180.0) % 360.0 - 180.0


def _sizes(n: int, rng: np.random.Generator) -> IntArray:
    """6.0 to 9.0 in tenths, ``P(M)`` as ``10 ** -M``."""
    tenths = np.arange(60, 91, dtype=np.int64)
    law = 10.0 ** (-(tenths - 60) / 10.0)
    return np.asarray(rng.choice(tenths, size=n, p=law / law.sum()))


def synthetic_catalogue(seed: int, about: int) -> Earthquakes:
    """A SYNTHETIC catalogue, derived from no real one, that has roughly ``about`` cases.

    Spontaneous earthquakes near 300 made-up centres, Poisson in time; each has a few followers
    near it within 30 days, at its depth. One in ten has a magnitude that is not a moment one.
    """
    rng = np.random.default_rng(np.random.SeedSequence(seed))
    start, end = (microseconds(t) for t in SPAN)
    a_day = about / (SHARE_OPENING * ((end - microseconds(FIRST_DAY)) / DAY - 10.0))
    n = int(rng.poisson(a_day * (end - start) / DAY))
    centre = rng.integers(0, CENTRES, n)
    latitude, longitude = _moved(
        np.degrees(np.arcsin(rng.uniform(-1.0, 1.0, CENTRES)))[centre],
        rng.uniform(-180.0, 180.0, CENTRES)[centre],
        CENTRE_KM,
        rng,
    )
    when = rng.integers(start, end, n)
    u = rng.random(n)
    depth = np.where(u < 0.75, rng.uniform(5.0, 50.0, n), rng.uniform(50.0, 70.0, n))
    depth = np.where(u >= 0.9, rng.uniform(70.0, 600.0, n) + 0.001, depth)
    parent = np.repeat(np.arange(n), rng.poisson(FOLLOWERS, n))
    after = when[parent] + rng.integers(1, FOLLOWER_DAYS * DAY, len(parent))
    near_latitude, near_longitude = _moved(latitude[parent], longitude[parent], FOLLOWER_KM, rng)
    time = np.append(when, after)
    return Earthquakes(
        time,
        np.append(latitude, near_latitude),
        np.append(longitude, near_longitude),
        np.append(depth, depth[parent]),
        _sizes(len(time), rng),
        rng.random(len(time)) >= 0.1,
    ).take(np.flatnonzero(time < end))


# ---------------------------------------------------------------- a real file, and its refusals
def committed(root: Path, path: str) -> bytes | None:
    """A file as it is at HEAD, or None if it is not there or git cannot say."""
    clean = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    git = ["git", "-C", str(root), "cat-file"]
    try:
        there = subprocess.run(
            [*git, "-e", f"HEAD:{path}"], capture_output=True, check=False, env=clean
        )
        if there.returncode != 0:
            return None
        return subprocess.run(
            [*git, "blob", f"HEAD:{path}"], capture_output=True, check=True, env=clean
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return None


def program() -> str:
    """The sha256 of this module and of the two it draws its test from, as they are on disk."""
    mine = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    return hashlib.sha256(f"{mine}{code()}".encode()).hexdigest()


def on_disk(path: Path, otherwise: str) -> bytes:
    try:
        return path.read_bytes()
    except OSError:
        raise CountRefusedError(otherwise) from None


def _approval(root: Path) -> tuple[dict[str, Any], int]:
    """The committed approval, and its retrieval time in microseconds."""
    msg = "no committed approval"
    held = committed(root, APPROVAL)
    if held is None:
        raise CountRefusedError(msg)
    if on_disk(root / APPROVAL, msg) != held:
        msg = "the approval on disk is not the committed one"
        raise CountRefusedError(msg)
    msg = "the approval is incomplete or cannot be read"
    try:
        approval = json.loads(held)
        retrieved = datetime.fromisoformat(approval["retrieved_at"])
        whole = all(k in approval for k in APPROVAL_KEYS) and bool(approval["approved_by"].strip())
    except (ValueError, KeyError, TypeError, AttributeError):
        raise CountRefusedError(msg) from None
    if not whole or retrieved.utcoffset() != timedelta(0):
        raise CountRefusedError(msg)
    return approval, microseconds(retrieved)


def approved_bytes(file: Path, root: Path = ROOT) -> tuple[bytes, int]:
    """The file's bytes and its retrieval time, if every condition holds. The bytes that are hashed
    are the bytes that are parsed."""
    rule = on_disk(root / RULE, "the rule cannot be read")
    status = [line.strip() for line in rule.decode("utf-8").splitlines() if "Status:" in line]
    if status != [FROZEN_LINE]:  # anything but that one line is a draft, however it is spelt
        msg = "the rule is a draft"
        raise CountRefusedError(msg)
    if ZONES_ARE_A_STAND_IN:
        msg = "the zones in the program are a stand-in"
        raise CountRefusedError(msg)
    approval, retrieved = _approval(root)
    if committed(root, RULE) != rule or approval["rule_sha256"] != hashlib.sha256(rule).hexdigest():
        msg = "the rule is not the committed rule that was approved"
        raise CountRefusedError(msg)
    if approval["program_sha256"] != program():
        msg = "the program is not the one that was approved"
        raise CountRefusedError(msg)
    raw = on_disk(file, "the file cannot be read")
    if approval["catalogue_sha256"] != hashlib.sha256(raw).hexdigest():
        msg = "the file is not the one that was approved"
        raise CountRefusedError(msg)
    return raw, retrieved


def _numbers(row: dict[str, str]) -> tuple[int, float, float, float, int, bool]:
    when = datetime.fromisoformat(row["time"])
    latitude, longitude, depth = (float(row[k]) for k in ("latitude", "longitude", "depth"))
    # halves go up, in decimal arithmetic, so that 6.05 is 6.1 whatever its binary neighbour is
    tenths = int((Decimal(row["mag"]) * 10).to_integral_value(rounding=ROUND_HALF_UP))
    if not (abs(latitude) <= 90.0 and -180.0 <= longitude <= 360.0 and math.isfinite(depth)):
        raise ValueError
    return (
        microseconds(when),
        latitude,
        longitude,
        depth,
        tenths,
        row["magType"].strip().lower() in MOMENT_TYPES,
    )


def read_catalogue(raw: bytes) -> Earthquakes:
    """Six columns of a ComCat CSV. A row that cannot be read refuses the file: dropping it would
    be a silent choice, and naming it would say something about the list."""
    try:
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
        if not set(COLUMNS_READ) <= set(reader.fieldnames or ()):
            raise ValueError
        rows = [_numbers(row) for row in reader]
    except (ValueError, ArithmeticError, TypeError, AttributeError, csv.Error):
        msg = "the file cannot be read as a catalogue"
        raise CountRefusedError(msg) from None
    if not rows or min(r[0] for r in rows) > microseconds(LIST_FROM):
        msg = "the list does not start three years before the first day"
        raise CountRefusedError(msg)
    time, latitude, longitude, depth, tenths, moment = zip(*rows, strict=True)
    return Earthquakes(
        np.array(time, dtype=np.int64),
        np.array(latitude, dtype=np.float64),
        np.array(longitude, dtype=np.float64),
        np.array(depth, dtype=np.float64),
        np.array(tenths, dtype=np.int64),
        np.array(moment, dtype=np.bool_),
    )


# ---------------------------------------------------------------- the command line
def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(
        prog="larger_aftershock_count",
        description="Prints 'enough' or 'not enough', and nothing else.",
        allow_abbrev=False,
    )
    which = top.add_mutually_exclusive_group(required=True)
    which.add_argument("--synthetic", type=int, metavar="SEED", help="a SYNTHETIC catalogue")
    which.add_argument("--catalogue", type=Path, metavar="FILE", help="a real list, if approved")
    top.add_argument("--about", type=int, metavar="N", help="SYNTHETIC cases to aim for (1000)")
    return top


def answer(asked: argparse.Namespace, root: Path) -> str:
    """The one line."""
    if asked.catalogue is None:
        label, retrieved = "SYNTHETIC: ", microseconds(SPAN[1])
        about = 1000 if asked.about is None else asked.about
        every = synthetic_catalogue(asked.synthetic, about)
    else:
        raw, retrieved = approved_bytes(asked.catalogue, root)
        label, every = "", read_catalogue(raw)
    enough = is_enough(open_cases(every, retrieved, places(root)), REPETITIONS)
    return label + ("enough" if enough else "not enough")


def main(argv: Sequence[str] | None = None, root: Path = ROOT) -> int:
    top = parser()
    asked = top.parse_args(argv)
    if asked.about is not None and asked.catalogue is not None:
        top.error("--about goes with --synthetic")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # a warning would be a second line of output
            line = answer(asked, root)
    except CountRefusedError as refusal:
        sys.stderr.write(f"refused: {refusal}\n")
        return 2
    except (Exception, KeyboardInterrupt):
        # an error's own words could hold the size of an array, and so the number of cases
        sys.stderr.write("refused: the count could not be finished\n")
        return 2
    sys.stdout.write(line + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

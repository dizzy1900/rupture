"""Mark K5: an independent recount of the magnitude-dependence null's tables. SYNTHETIC only.

    python experiments/_magnitude-dependence-null/recount.py --work DIR
        --evidence docs/evidence/magnitude_dependence_null.json --out FILE [--write-k5]

Written by an agent that wrote neither the study's program nor its judge. It imports nothing from
rupture. The arithmetic follows plan.md sections 5, 6, 8 and 9, amendment-1.md and amendment-2.md;
the judge's source was read for where a number sits and what its key is called. Its functions were
seen whole in doing so, before this was written: the code is separate, the reading of the plan is
not blind. Conventions that those pages do not fix are in ``READINGS`` below and in the report.

It reads the result files of a run, builds every table again and compares: counts, shares, words
and yes-or-no answers exactly, other numbers within 1e-9 (absolute or relative, the looser).
Nothing here is about a real earthquake.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import re
import sys
from array import array
from collections.abc import Callable, Iterable, Iterator, Sequence
from functools import cache
from pathlib import Path
from typing import Any

from scipy import stats

Row = dict[str, Any]
Values = Sequence[float]
NAN = math.nan
TOLERANCE = 1e-9
FIRST_DEVELOPMENT_INDEX = 900  # formats.md section 6

# ---------------------------------------------------------------- plan.md section 2, typed again
PRIMARY_TARGETS = 9568
# name: gain, printed error, targets, contrast
PRINTED: dict[str, tuple[float, float | None, int | None, float | None]] = {
    "primary": (24.84, 10.46, 9568, 0.389),
    "dynamic threshold": (16.00, 5.77, 9421, 0.374),
    "first hour left out": (14.87, None, 9020, 0.389),
    "rate cap 100 a day": (7.55, 4.48, None, 0.380),
    "rate cap 200 a day": (8.25, 4.82, None, 0.384),
    "without the swarm cell": (8.68, 2.88, 6310, None),
    "forward": (8.82, 4.56, 5986, 0.389),
}
# which stored gain each published one is set against: section 5, "like with like"
AGAINST = {
    "C0": "primary",
    "C1": "dynamic threshold",
    "C2": "first hour left out",
    "C3a": "rate cap 100 a day",
    "C3b": "rate cap 200 a day",
    "forward": "forward",
}
LOSSES = {"down": 14.5, "up": 15.8}
LOSSES_FORWARD = {"down": 5.14, "up": 8.89}
YARDSTICK, YARDSTICK_STATE = 8.12, 6.89
CUTS = ("C0", "C1", "C2", "C3a", "C3b")
CAPS = ("C3a", "C3b")
LAWS = ("SM", "SEP", "S0")

# ---------------------------------------------------------------- plan.md section 3, formats.md 1
NUMBER = {
    "A1": 0, "A2": 1, "A3": 2, "A4": 3, "A6": 4, "A7": 5, "R1": 6, "R2a": 7, "R2b": 8, "R5": 9,
    "PA39": 10, "PA74": 11, "PR39": 12, "PR39a": 13, "PR39b": 14, "PR74b": 15,
}  # fmt: skip
FAMILY_A = ("A1", "A2", "A3", "A4", "A6", "A7", "PA39", "PA74")
DETECTED = ("A2", "R2a", "R2b", "R5", "PR39a", "PR39b", "PR74b")
NULLS = ("A1", "A2", "A3", "A4", "A6", "A7", "R1", "R2a", "R2b", "R5")
MATCHED = {
    "PA39": "A1",
    "PA74": "A1",
    "PR39": "R1",
    "PR39a": "R2a",
    "PR39b": "R2b",
    "PR74b": "R2b",
}
SAME_EVENTS = {"A2": "A1", "A3": "A1", "A6": "A1", "R2a": "R1", "R2b": "R1"}
OTHER_EVENTS = {"A4": "A1", "A7": "A1", "R5": "R1"}
TRUE_LAW = {"K": 0.297, "alpha": 0.871, "c": 2.85e-4, "p": 0.936, "d": 0.005}

READINGS = [
    "standard deviations and variances over catalogues use n - 1",
    "percentiles are interpolated linearly between order statistics, position (n - 1) q",
    "a mean per event is the mean of each catalogue's ratio, not a ratio of means",
    "components for each event are the mean of each catalogue's ratio",
    "the share a cut removes is taken over the C0 targets of the same catalogue",
    "the variance fit of section 6 is plain least squares over the sixteen k, unweighted, with "
    "N_k the mean over catalogues of the targets in the first k quarters",
    "N_sim in the variance is each world's own mean number of targets",
    "'three standard errors' between planted and null uses the total gains, with the two errors "
    "added in squares; 'no number' needs the null's mean per event at or above the planted one and "
    "the total difference below zero by three errors (readings-before-judging.md)",
    "the null mean that grows, or is subtracted from the printed gains, needs its own mean above "
    "three of its own errors, by total in the first case and per event in the second",
    "the printed scatter's row for the swarm cell subtracts the C0 mean, and the row for the cap "
    "takes the primary's 9,568 targets as the most the cap can leave",
    "the share that fails or is on an edge silences a world before an idle cap does, and both "
    "before the number of catalogues; a failed catalogue is left out of its own world only",
    "a share of nothing has no value and the limits 0 and 1",
    "K7 pools the fits of all worlds",
    "the sizes of a paired difference are the catalogues both worlds have",
]


class Text:
    """Stands for a descriptive sentence: it must be there, its wording is not compared."""


TEXT = Text()


def say(line: str, *, wrong: bool = False) -> None:
    (sys.stderr if wrong else sys.stdout).write(line + "\n")


# ---------------------------------------------------------------- statistics
def finite(values: Iterable[float]) -> list[float]:
    return [v for v in values if math.isfinite(v)]


def mean(values: Values) -> float:
    return math.fsum(values) / len(values) if values else NAN


def variance(values: Values) -> float:
    if len(values) < 2:
        return NAN
    m = mean(values)
    return math.fsum((v - m) ** 2 for v in values) / (len(values) - 1)


def percentile(values: Values, q: float) -> float:
    ranked = sorted(values)
    place = (len(ranked) - 1) * q
    low = math.floor(place)
    high = min(low + 1, len(ranked) - 1)
    return ranked[low] + (place - low) * (ranked[high] - ranked[low])


def known(value: float) -> float | None:
    return value if math.isfinite(value) else None


def centre(values: Values) -> tuple[float, float]:
    """Mean over catalogues and its standard error."""
    v = finite(values)
    return mean(v), math.sqrt(variance(v) / len(v)) if len(v) > 1 else NAN


def spread(values: Values) -> Row:
    v = finite(values)
    if not v:
        return {"n": 0, **dict.fromkeys(("mean", "se", "sd", "p5", "p50", "p95", "max"))}
    return {
        "n": len(v),
        "mean": mean(v),
        "se": known(centre(v)[1]),
        "sd": known(math.sqrt(variance(v)) if len(v) > 1 else NAN),
        "p5": percentile(v, 0.05),
        "p50": percentile(v, 0.50),
        "p95": percentile(v, 0.95),
        "max": max(v),
    }


@cache
def exact_limits(count: int, n: int) -> tuple[float, float]:
    """Exact (Clopper-Pearson) 90 % limits, by root finding on the binomial's tails."""
    if n == 0:
        return 0.0, 1.0
    found = stats.binomtest(count, n).proportion_ci(0.9, "exact")
    return float(found.low), float(found.high)


def share(hits: Sequence[bool]) -> Row:
    count, n = sum(hits), len(hits)
    low, high = exact_limits(count, n)
    return {"count": count, "of": n, "share": count / n if n else None, "low": low, "high": high}


def the_word(count: int, n: int) -> str:
    """plan.md section 9; K8 first."""
    if n < 60:
        return "no word: fewer than 60 catalogues"
    low, high = exact_limits(count, n)
    if low >= 0.05:
        return "reached"
    if count == 0:
        return f"not found in {n} tried"
    return "rare" if high < 0.05 else "in between"


def beyond(value: float, error: float) -> bool:
    """Above zero by three standard errors; never with an unknown error."""
    return math.isfinite(error) and value > 3.0 * error


def less(a: Values, b: Values, *, paired: bool) -> Row:
    if paired:
        gap, error = centre([x - y for x, y in zip(a, b, strict=True)])
    else:
        (mean_a, error_a), (mean_b, error_b) = centre(a), centre(b)
        gap, error = mean_a - mean_b, math.sqrt(error_a**2 + error_b**2)
    return {
        "difference": known(gap),
        "se": known(error),
        "paired": paired,
        "n": [len(a), len(b)],
        "above zero by three errors": beyond(gap, error),
    }


# ---------------------------------------------------------------- the result files
def leaves(value: Any, path: str) -> Iterator[tuple[str, float]]:
    """Every stored number of a record under the path that leads to it."""
    if isinstance(value, dict):
        for key, below in value.items():
            yield from leaves(below, f"{path}/{key}" if path else key)
    elif isinstance(value, list):
        for i, below in enumerate(value):
            yield from leaves(below, f"{path}/{i}")
    elif value is None:
        yield path, NAN
    else:
        yield path, float(value)


class World:
    """One world: for each stored number, its values over the catalogues that did not fail."""

    def __init__(self, name: str, listed_failures: list[Row]) -> None:
        self.name, self.failed = name, listed_failures
        self.index: list[int] = []
        self.columns: dict[str, array[float]] = {}

    def add(self, index: int, record: Row) -> None:
        before = len(self.index)
        self.index.append(index)
        stored = {k: record[k] for k in ("counts", "occurrence", "arms")}
        rates = math.fsum(stored["occurrence"]["rates"])
        stored["occurrence"] = stored["occurrence"] | {"rates": rates}
        for path, value in leaves(stored, ""):
            column = self.columns.get(path)
            if column is None:
                column = self.columns[path] = array("d", [NAN]) * before
            column.append(value)
        for column in self.columns.values():
            if len(column) == before:
                column.append(NAN)

    @property
    def n(self) -> int:
        return len(self.index)

    def has(self, place: str) -> bool:
        return f"arms/{place}/N" in self.columns

    def get(self, path: str) -> array[float]:
        return self.columns[path]

    def at(self, place: str, key: str) -> array[float]:
        return self.columns[f"arms/{place}/{key}"]

    def gain(self, place: str, law: str = "SM", *, each: bool = False) -> list[float]:
        g = self.at(place, f"G_{law}")
        if not each:
            return list(g)
        return ratios(g, self.at(place, "N"))

    def contrast(self, place: str) -> array[float]:
        return self.at(place, "fit/2B/2")

    def slope(self, place: str) -> array[float]:
        return self.at(place, "fit/SM/2")

    def removed(self, cut: str) -> list[float]:
        left = ratios(self.at(f"F/{cut}/free", "N"), self.at("F/C0/free", "N"))
        return [1.0 - v for v in left]

    def idle(self, cut: str) -> bool:
        """Amendment 1, section 5."""
        return cut in CAPS and self.n > 0 and percentile(finite(self.removed(cut)), 0.5) < 0.005

    def on_edge(self) -> float:
        return mean(self.get("occurrence/on_edge"))

    def share_failed(self) -> float:
        return len(self.failed) / (self.n + len(self.failed))

    def silence(self) -> str | None:
        """Amendment 1, section 1, and mark K6: a world without any word."""
        if self.share_failed() > 0.02:
            return "no word: more than 2 % of the judged catalogues failed"
        if self.on_edge() > 0.1:
            return "no word: more than one occurrence fit in ten ended on an edge"
        return None


def ratios(above: Values, below: Values) -> list[float]:
    return [a / b if b else NAN for a, b in zip(above, below, strict=True)]


Worlds = dict[str, World]


def find_files(work: Path, listed: list[str]) -> dict[str, dict[int, Path]]:
    there: dict[str, dict[int, Path]] = {w: {} for w in listed}
    for path in sorted(work.glob("w*.json")):
        named = re.fullmatch(r"w(\d\d)-(\d{4})\.json", path.name)
        world = next((w for w in listed if named and NUMBER[w] == int(named[1])), None)
        if named is None or world is None:
            msg = f"{path} is no result file of a listed world"
            raise ValueError(msg)
        there[world][int(named[2])] = path
    return there


def read(work: Path, settings: Row) -> tuple[Worlds, Row]:
    """All result files, and the account of them that the evidence also gives."""
    there = find_files(work, settings["worlds"])
    every = sorted({i for found in there.values() for i in found})
    complete = {i for i in every if all(i in found for found in there.values())}
    if not complete:
        msg = f"{work} holds no catalogue that is complete for every listed world"
        raise ValueError(msg)
    development = max(complete) >= FIRST_DEVELOPMENT_INDEX
    if development and min(every) < FIRST_DEVELOPMENT_INDEX:
        msg = f"{work} mixes judged and development catalogues"
        raise ValueError(msg)
    if not development and max(every) >= settings["catalogues"]:
        msg = f"{work} holds catalogues the settings do not list"
        raise ValueError(msg)
    worlds: Worlds = {}
    stamps, seconds, outside = list[Row](), list[float](), 0
    for world, found in there.items():
        one = worlds[world] = World(world, [])
        for index, path in sorted(found.items()):
            record = json.loads(path.read_text())
            if (record["world"], record["index"]) != (world, index) or not record["synthetic"]:
                msg = f"{path} does not hold what its name says"
                raise ValueError(msg)
            if record["stamp"] not in stamps:
                stamps.append(record["stamp"])
            seconds.append(record["seconds"])
            if index not in complete:
                outside += 1
            elif "failed" in record:
                one.failed.append({"index": index, "why": record["failed"]})
            else:
                one.add(index, record)
    if len(stamps) != 1:
        msg = f"{work} holds files of {len(stamps)} different stamps"
        raise ValueError(msg)
    return worlds, {
        "catalogues listed": len(every) if development else settings["catalogues"],
        "catalogues complete for every world": len(complete),
        "indices judged": sorted(complete),
        "files of incomplete catalogues, not judged": outside,
        "failed, by world": {k: len(w.failed) for k, w in worlds.items()},
        "catalogues with a result, by world": {k: w.n for k, w in worlds.items()},
        "processor_hours": math.fsum(seconds) / 3600.0,
        "development": development,
        "stamp": stamps[0],
        "settings": settings,
    }


# ---------------------------------------------------------------- section 5
def gains(w: World, place: str) -> Row:
    out: Row = {
        law: {
            "total": spread(w.gain(place, law)),
            "per event": spread(w.gain(place, law, each=True)),
        }
        for law in LAWS
    }
    return out | {"targets": mean(w.at(place, "N"))}


def with_parameters(w: World, place: str) -> Row:
    return gains(w, place) | {
        "contrast": spread(w.contrast(place)),
        "slope": spread(w.slope(place)),
    }


def worded(hits: Sequence[bool], silence: str | None) -> Row:
    row = share(hits)
    return row | {"word": silence or the_word(row["count"], row["of"])}


def figure(w: World, key: str, variant: str = "free") -> Row:
    """One published figure: a gain of that size, at most that, and the published result."""
    name = AGAINST[key]
    gain, _, targets, contrast = PRINTED[name]
    cut = "C0" if key == "forward" else key
    place = f"F/{cut}/{variant}"
    window = f"{place}/forward" if key == "forward" else place
    silence = w.silence() or ("no word: cap idle here" if w.idle(cut) else None)
    assert contrast is not None
    alike = [v >= contrast for v in w.contrast(place)]
    if name == "primary" and variant == "free":
        down, up = w.at(place, "shift_loss/0"), w.at(place, "shift_loss/1")
        alike = [
            a and x >= LOSSES["down"] and y >= LOSSES["up"]
            for a, x, y in zip(alike, down, up, strict=True)
        ]
    out: Row = {"figure": name}
    for kind in ("total", "per event"):
        if kind == "per event" and targets is None:
            continue
        published = gain if kind == "total" else gain / (targets or 1)
        g = w.gain(window, each=kind == "per event")
        m, sd = mean(finite(g)), math.sqrt(variance(finite(g)))
        reached = [v >= published for v in g]
        out[kind] = {
            "published": published,
            "deviations above the mean": (published - m) / sd if sd > 0.0 else None,
            "a gain of that size": worded(reached, silence),
            "at most that gain": share([v <= published for v in g]),
        }
        if variant == "free":
            both = [r and a for r, a in zip(reached, alike, strict=True)]
            out[kind]["the published result"] = worded(both, silence)
    return out


def forward(w: World) -> Row:
    corner: Row = {}
    for i, (name, printed) in enumerate(LOSSES_FORWARD.items()):
        lost = w.at("F/C0/free", f"shift_loss_forward/{i}")
        reached = share([v >= printed for v in lost])
        corner[name] = {"published": printed, **spread(lost), "at least that": reached}
    return gains(w, "F/C0/free/forward") | {"moved corner": corner}


def authors_nulls(worlds: Worlds) -> Row:
    out: Row = {"not run": [], "differs": []}
    for name, limit in (("A2", YARDSTICK), ("A6", YARDSTICK_STATE), ("PA39", YARDSTICK)):
        if name not in worlds:
            out["not run"].append(name)
            continue
        w = worlds[name]
        g = w.gain("F/C0/free")
        above = share([v > limit for v in g])
        if name == "PA39":
            differs = above["high"] < 0.95
            authors: Row = {"above": [64, 64]}
        else:
            differs = above["low"] > 0.03
            authors = {"share above": 0.01, "median contrast": {"A2": 0.046, "A6": 0.045}[name]}
        out[name] = {
            "limit": limit,
            "above": above,
            "largest gain": max(g),
            "median contrast": percentile(w.contrast("F/C0/free"), 0.5),
            "authors": authors,
            "differs": differs,
        }
        if differs:
            out["differs"].append(
                f"{above['count']} of {above['of']} catalogues of {name} lie above {limit} nats"
            )
    return out | {"fails": bool(out["differs"])}


def exposure(w: World) -> Row:
    out: Row = {}
    for cut, published in (("C1", 147 / PRIMARY_TARGETS), ("C2", 0.057)):
        row = spread(w.removed(cut))

        def near(value: float, published: float = published) -> bool:
            return published / 2.0 <= value <= published * 2.0

        out[cut] = {
            "removed": row,
            "published": published,
            "within a factor 2": near(row["p50"]),
            "within a factor 2, by the mean": near(row["mean"]),
        }
    for cut in CAPS:
        out[cut] = {
            "removed": spread(w.removed(cut)),
            "published": None,
            "cap idle here": w.idle(cut),
        }
    return out


def where_it_sits(w: World) -> Row:
    place = "F/C0/free"
    total, targets = mean(w.gain(place)), mean(w.at(place, "N"))
    out: Row = {}
    for name in ("near", "hour", "later"):
        g, n = w.at(place, f"classes/{name}/0"), mean(w.at(place, f"classes/{name}/1"))
        out[name] = {
            "gain": spread(g),
            "targets": n,
            "share of targets": n / targets,
            "share of the mean gain": mean(g) / total if total else None,
            "mean gain over mean targets": mean(g) / n if n else None,
        }
    return out


def normal_test(w: World, place: str) -> list[bool]:
    """The gain is more than 1.645 of the printed errors above zero."""
    pairs = zip(w.gain(place), w.at(place, "SE_SM"), strict=True)
    return [se > 0.0 and g > 1.645 * se for g, se in pairs]


def sign_count(w: World, place: str) -> list[bool]:
    quarters = [w.at(place, f"quarters/G_SM/{q}") for q in range(16)]
    return [sum(g > 0.0 for g in one) >= 12 for one in zip(*quarters, strict=True)]


def claimed(worlds: Worlds) -> Row:
    rules: dict[str, Callable[[World, str], list[bool]]] = {
        "above 8.12 nats": lambda w, place: [g > YARDSTICK for g in w.gain(place)],
        "normal test, whole span": normal_test,
        "normal test, forward window": lambda w, place: normal_test(w, f"{place}/forward"),
        "sign count": sign_count,
    }
    out: Row = {}
    for name, w in worlds.items():
        complete = "A1" if name in FAMILY_A else "R1"
        out[name] = {"complete world": complete}
        for cut in CUTS:
            cell: Row = {}
            for rule, fires in rules.items():
                row = share(fires(w, f"F/{cut}/free"))
                if name != complete and complete in worlds:
                    plain = share(fires(worlds[complete], f"F/{cut}/free"))
                    row["complete world"] = plain
                    row["more often, beyond both limits"] = row["low"] > plain["high"]
                cell[rule] = row
            out[name][cut] = cell
    return out


def printed_error(w: World) -> Row:
    out: Row = {}
    for cut in CUTS:
        out[cut] = {}
        for window, tail in (("whole span", ""), ("forward window", "/forward")):
            place = f"F/{cut}/free{tail}"
            row: Row = {
                "components for each target": mean(
                    finite(ratios(w.at(place, "L"), w.at(place, "N")))
                )
            }
            for law in ("SM", "SEP"):
                error = mean(finite(w.at(place, f"SE_{law}")))
                sd = math.sqrt(variance(finite(w.gain(place, law))))
                row[law] = {
                    "mean printed error": known(error),
                    "deviation over catalogues": known(sd),
                    "ratio": known(sd / error) if error else None,
                }
            out[cut][window] = row
    return out


def fault_adds(worlds: Worlds) -> Row:
    out: Row = {}
    for name in ("A2", "A3", "A4", "A6", "A7", "R2a", "R2b", "R5"):
        paired = name in SAME_EVENTS
        complete = SAME_EVENTS[name] if paired else OTHER_EVENTS[name]
        if name not in worlds or complete not in worlds:
            continue
        one, other = worlds[name], worlds[complete]
        pick_a, pick_b = list(range(one.n)), list(range(other.n))
        if paired:
            both = sorted(set(one.index) & set(other.index))
            pick_a = [one.index.index(i) for i in both]
            pick_b = [other.index.index(i) for i in both]
        out[name] = {"less": complete}
        for cut in CUTS:
            out[name][cut] = {}
            for law in LAWS:
                cell = out[name][cut][law] = {}
                for kind, each in (("total", False), ("per event", True)):
                    a = one.gain(f"F/{cut}/free", law, each=each)
                    b = other.gain(f"F/{cut}/free", law, each=each)
                    cell[kind] = less([a[i] for i in pick_a], [b[i] for i in pick_b], paired=paired)
    return out


def planted(worlds: Worlds) -> Row:
    out: Row = {}
    for name, matched in MATCHED.items():
        if name not in worlds:
            continue
        w = worlds[name]
        out[name] = {"matched null": matched, "planted": 0.74 if "74" in name else 0.39}
        first: list[bool] = []
        for cut in CUTS:
            place = f"F/{cut}/free"
            g = w.gain(place)
            cell: Row = {
                "above 8.12 nats": share([v > YARDSTICK for v in g]),
                "normal test": share(normal_test(w, place)),
                "targets": mean(w.at(place, "N")),
                "contrast": spread(w.contrast(place)),
            }
            if cut in CAPS:
                cell["cap idle here"] = w.idle(cut)
            if matched in worlds:
                limit = percentile(worlds[matched].gain(place), 0.95)
                found = [v > limit for v in g]
                cell["95th percentile of the null"] = limit
                cell["found"] = share(found)
                if cut == "C0":
                    first = found
                else:
                    pairs = list(zip(first, found, strict=True))
                    cell["found under C0 and lost"] = share([a and not b for a, b in pairs])
                    cell["of those found under C0, kept"] = share([b for a, b in pairs if a])
            out[name][cut] = cell
    return out


def contrast(w: World) -> Row:
    out: Row = {}
    for cut in CUTS:
        place = f"F/{cut}/free"
        out[cut] = {
            "contrast": spread(w.contrast(place)),
            "published contrast": PRINTED[AGAINST[cut]][3],
            "slope": spread(w.slope(place)),
            "loss, corner moved down": spread(w.at(place, "shift_loss/0")),
            "loss, corner moved up": spread(w.at(place, "shift_loss/1")),
            "fits not converged": sum(v == 0.0 for v in w.at(place, "converged")),
        }
    return out


def arms(w: World) -> Row:
    there = [arm for arm in "TOF" if w.has(f"{arm}/C0/free")]
    out: Row = {arm: with_parameters(w, f"{arm}/C0/free") for arm in there}
    for a, b in (("T", "O"), ("O", "F"), ("T", "F")):
        if a in there and b in there:
            one, other = w.gain(f"{a}/C0/free"), w.gain(f"{b}/C0/free")
            out[f"{a} less {b}"] = less(one, other, paired=True)
    if w.name in DETECTED:
        out["reading"] = TEXT  # section 4: T against F is a mixture there
    return out


def variants(worlds: Worlds) -> Row:
    out: Row = {}
    for variant in ("pos", "fine"):
        out[variant] = {}
        for name, w in worlds.items():
            row = {
                cut: with_parameters(w, f"F/{cut}/{variant}") | {"figure": figure(w, cut, variant)}
                for cut in CUTS
                if w.has(f"F/{cut}/{variant}")
            }
            if row:
                out[variant][name] = row
    return out


def failed_counts(worlds: Worlds) -> Row:
    return {
        name: {
            "judged": w.n + len(w.failed),
            "failed": len(w.failed),
            "share failed": w.share_failed(),
            "share of fits on an edge": w.on_edge() if w.n else None,
            "no words": w.silence(),
            "cap idle here": [cut for cut in CAPS if w.n and w.idle(cut)],
        }
        for name, w in worlds.items()
    }


# ---------------------------------------------------------------- section 6
def variance_law(n: Values, v: Values) -> tuple[float, float]:
    """``a`` and ``b``, neither negative, of the least-squares ``v = a n + b n^2``."""
    top = max(n)
    x = [k / top for k in n]
    s2, s3, s4 = (math.fsum(math.pow(k, power) for k in x) for power in (2, 3, 4))
    t1 = math.fsum(k * y for k, y in zip(x, v, strict=True))
    t2 = math.fsum(k * k * y for k, y in zip(x, v, strict=True))
    whole = s2 * s4 - s3 * s3
    a, b = (t1 * s4 - t2 * s3) / whole, (t2 * s2 - t1 * s3) / whole
    if a < 0.0 or b < 0.0:
        # the best point is then on an edge: one of the two alone, or neither
        alone_a, alone_b = max(t1 / s2, 0.0), max(t2 / s4, 0.0)
        a, b = (alone_a, 0.0) if alone_a * t1 >= alone_b * t2 else (0.0, alone_b)
    return a / top, b / top**2


def growth(w: World) -> Row:
    place = "F/C0/free"
    counts, sums = [0.0] * w.n, [0.0] * w.n
    size, scatter = list[float](), list[float]()
    for q in range(16):
        more_n, more_g = w.at(place, f"quarters/N/{q}"), w.at(place, f"quarters/G_SM/{q}")
        counts = [a + b for a, b in zip(counts, more_n, strict=True)]
        sums = [a + b for a, b in zip(sums, more_g, strict=True)]
        size.append(mean(counts))
        scatter.append(variance(sums))
    a, b = variance_law(size, scatter)
    targets = mean(w.at(place, "N"))
    return {
        "a": a,
        "b": b,
        "mean": mean(w.gain(place)),
        "targets": targets,
        "fitted deviation at the simulated size": math.sqrt(a * targets + b * targets**2),
        "simulated deviation": math.sqrt(variance(w.gain(place))),
    }


def smallest_size(true: Row, null: Row, *, grows: bool) -> int | None:
    """The first whole number of events at which the planted mean clears the null's."""
    slope = true["mean"] / true["targets"] - (null["mean"] / null["targets"] if grows else 0.0)
    level = 0.0 if grows else null["mean"]

    def short(n: float) -> float:
        wide = 1.645 * math.sqrt(null["a"] * n + null["b"] * null["targets"] ** 2)
        wide += 0.842 * math.sqrt(true["a"] * n + true["b"] * true["targets"] ** 2)
        return float(level + wide - slope * n)

    if short(1) <= 0.0:
        return 1
    if slope <= 0.0:
        return None
    # from `short(n) = 0`, each pass puts the needed gain at n back into n; it climbs to the root
    n = 1.0
    for _ in range(100_000):
        following = (short(n) + slope * n) / slope
        if following - n <= 1e-13 * following:
            break
        n = following
    found = max(1, math.floor(n) - 2)
    while short(found) > 0.0:
        found += 1
    return found


def extrapolation(w: World, base: World) -> Row:
    place = "F/C0/free"
    true, null = growth(w), growth(base)
    gap = less(w.gain(place), base.gain(place), paired=False)
    out: Row = {"label": TEXT, "planted": true, "null": null, "planted less null": gap}
    hopeless = (
        mean(finite(base.gain(place, each=True))) >= mean(finite(w.gain(place, each=True)))
        and gap["difference"] is not None
        and gap["se"] is not None
        and gap["difference"] <= -3.0 * gap["se"]
    )
    for key, grows in (("null mean stays", False), ("null mean grows in proportion", True)):
        if grows and not beyond(*centre(base.gain(place))):
            out[key] = TEXT
        elif hopeless:
            out[key] = {"events": None, "answer": "no number"}
        elif not gap["above zero by three errors"]:
            out[key] = {"events": None, "answer": "not resolved here"}
        else:
            events = smallest_size(true, null, grows=grows)
            out[key] = {
                "events": events,
                "times the simulated size": None if events is None else events / true["targets"],
                "answer": "a number" if events is not None else "not reached at any size tried",
            }
    return out


def printed_scatter(worlds: Worlds) -> Row:
    out: Row = {}
    for name, source, place in (
        ("the fitted law's own expectation", "primary", "F/C0/free"),
        ("primary as realised", "primary", "F/C0/free"),
        ("forward", "forward", "F/C0/free/forward"),
        ("dynamic threshold", "dynamic threshold", "F/C1/free"),
        ("without the swarm cell", "without the swarm cell", "F/C0/free"),
        ("rate cap 100 a day", "rate cap 100 a day", "F/C3a/free"),
    ):
        gain, error, targets, _ = PRINTED[source]
        assert error is not None
        if name.startswith("the fitted law"):
            gain = 15.84
        n = targets or PRIMARY_TARGETS
        each, root = gain / n, error / math.sqrt(n)

        def events(per_event: float, root: float = root) -> float:
            return (2.487 * root / per_event) ** 2

        row: Row = {
            "gain per event": each,
            "error per root event": root,
            "events": events(each),
            "set by two swarms": source == "primary",
            "less a null's mean": {},
        }
        if targets is None:
            row["times the events the cap leaves"] = events(each) / n
            row["reading"] = TEXT
        for null in NULLS:
            if null not in worlds:
                continue
            m, se = centre(worlds[null].gain(place, each=True))
            if beyond(m, se):
                row["less a null's mean"][null] = {
                    "null mean per event": m,
                    "events": events(each - m) if each > m else None,
                    "answer": "a number" if each > m else "no number",
                }
        out[name] = row
    return out


# ---------------------------------------------------------------- section 8
def mark(parts: dict[str, bool], missing: list[str], **more: Any) -> Row:
    failed = [k for k, fine in parts.items() if not fine]
    passed = False if failed else None if missing else True
    return {"passed": passed, "failed": failed, "not run": missing, **more}


def k3(worlds: Worlds) -> Row:
    parts: dict[str, bool] = {}
    numbers: Row = {}
    missing: list[str] = []
    for world, arm in (("A1", "T"), ("A1", "O"), ("A1", "F"), ("A3", "F"), ("R1", "F")):
        place = f"{arm}/C0/free"
        if world not in worlds or not worlds[world].has(place):
            missing.append(f"{world} {arm}")
            continue
        w = worlds[world]
        for key, values, either_side in (
            ("contrast", w.contrast(place), True),
            ("slope", w.slope(place), True),
            ("two-branch over separate", w.gain(place, "SEP"), False),
            ("smooth over separate", w.gain(place, "S0"), False),
        ):
            m, se = centre(values)
            label = f"{world} {arm}: {key}"
            numbers[label] = {"mean": known(m), "se": known(se)}
            parts[label] = (abs(m) if either_side else m) <= 3.0 * se
    return mark(parts, missing, numbers=numbers)


def k4(worlds: Worlds) -> Row:
    parts: dict[str, bool] = {}
    numbers: Row = {}
    missing = [w for w in ("PA39", "PA74") if w not in worlds]
    for world, truth, least in (("PA39", 0.39, 0.08), ("PA74", 0.74, 0.10)):
        if world not in worlds:
            continue
        w, label = worlds[world], f"{world} T: median contrast"
        fitted = w.contrast("T/C0/free")
        median, se = percentile(fitted, 0.5), math.sqrt(math.pi / 2.0) * centre(fitted)[1]
        allowed = max(least, 3.0 * se) if math.isfinite(se) else least
        numbers[label] = {"median": median, "se": known(se), "truth": truth, "allowed": allowed}
        parts[label] = abs(median - truth) <= allowed
        if world == "PA39":
            m, error = centre(w.gain("T/C0/free"))
            numbers["PA39 T: gain"] = {"mean": known(m), "se": known(error)}
            parts["PA39 T: gain"] = beyond(m, error)
        else:
            fires = share(normal_test(w, "F/C0/free"))
            numbers["PA74 F: normal test"] = fires
            parts["PA74 F: normal test"] = 5 * fires["count"] >= 4 * fires["of"]
    return mark(parts, missing, numbers=numbers)


def k7_run(worlds: Worlds) -> Row:
    gaps = [
        abs(a - b)
        for w in worlds.values()
        for a, b in zip(
            w.get("occurrence/loglik_reduced"), w.get("occurrence/loglik_all"), strict=True
        )
    ]
    close = share([g < 1.0 for g in gaps])
    return {
        "within_1_nat": close,
        "largest_difference": max(gaps),
        "run part failed": 10 * close["count"] < 9 * close["of"],
    }


def k9(worlds: Worlds, background: float) -> Row:
    if "A1" not in worlds:
        return mark({}, ["A1"])
    truth = TRUE_LAW | {"rates": background}
    found = {k: percentile(worlds["A1"].get(f"occurrence/{k}"), 0.5) for k in truth}
    parts = {
        "K": abs(found["K"] - truth["K"]) <= 0.2 * truth["K"],
        "alpha": abs(found["alpha"] - truth["alpha"]) <= 0.1,
        "p": abs(found["p"] - truth["p"]) <= 0.05,
        "rates": abs(found["rates"] - truth["rates"]) <= 0.1 * truth["rates"],
        "c": truth["c"] / 2.0 <= found["c"] <= 2.0 * truth["c"],
        "d": truth["d"] / 2.0 <= found["d"] <= 2.0 * truth["d"],
    }
    return mark(parts, [], medians=found, truth=truth)


def verdict(own: Row, stored: Row, *, development: bool) -> Row:
    """From the marks: the recounted ones as counted here, the rest as the evidence has them."""
    passed = {k: stored[k]["passed"] for k in ("K1", "K2", "K5", "K6", "K7")}
    passed |= {k: own[k]["passed"] for k in ("K3", "K4", "K9")}
    if own["K7"]["run part failed"]:
        passed["K7"] = False
    failed = sorted(k for k, v in passed.items() if v is False)
    unfinished = sorted(k for k, v in passed.items() if v is None and k != "K5")
    if development:
        answer = "no: development catalogues"
    elif failed:
        answer = "no: a mark failed"
    elif unfinished:
        answer = "no: a mark is not complete"
    else:
        answer = "yes" if passed["K5"] else "only if K5 passes"
    waiting = [] if passed["K5"] else ["K5"]
    return {
        "verdict": answer,
        "failed": failed,
        "not complete": unfinished,
        "waiting for": waiting,
    }


# ---------------------------------------------------------------- the file of every catalogue
def stored_path(name: str) -> str:
    """Where a column of the compact file sits in a result file."""
    if name.startswith(("counts.", "occurrence.")):
        return name.replace(".", "/")
    arm, cut, variant, *rest = name.split(".")
    tail = "/".join(rest)
    tail = {"delta": "fit/2B/2", "g": "fit/SM/2"}.get(tail, tail)
    tail = re.sub(r"^quarter(\d+)/(.+)$", r"quarters/\2/\1", tail)
    tail = re.sub(r"^(near|hour|later)/(G_SM|N)$", r"classes/\1/\2", tail)
    tail = re.sub(r"^(classes/\w+)/G_SM$", r"\1/0", tail)
    tail = re.sub(r"^(classes/\w+)/N$", r"\1/1", tail)
    tail = tail.replace("/down", "/0").replace("/up", "/1")
    return f"arms/{arm}/{cut}/{variant}/{tail}"


def check_catalogues(worlds: Worlds, folder: Path, named: Row, check: Check) -> None:
    """Every number of the compact file against the result files, to its rounding."""
    content = (folder / named["file"]).read_bytes()
    check.same("sha256", hashlib.sha256(content).hexdigest(), named["sha256"])
    check.same("bytes", len(content), named["bytes"])
    table = json.loads(gzip.decompress(content))
    lost = {k: w.failed for k, w in worlds.items() if w.failed}
    check.tree("failed", lost, table["failed"])
    check.same("worlds", sorted(worlds), sorted(table["worlds"]))
    for name, columns in table["worlds"].items():
        w = worlds[name]
        check.same(f"{name}/index", w.index, columns["index"])
        for column, values in columns.items():
            if column == "index":
                continue
            at = f"{name}/{column}"
            if column.endswith(".quarters_positive"):
                place = column.split(".quarters")[0].replace(".", "/")
                quarters = [w.at(place, f"quarters/G_SM/{q}") for q in range(16)]
                mine = [float(sum(g > 0.0 for g in one)) for one in zip(*quarters, strict=True)]
            elif stored_path(column) in w.columns:
                mine = list(w.get(stored_path(column)))
            elif w.n and any(v is not None for v in values):
                check.fail(at, "no such stored number", "a column")
                continue
            else:
                mine = [NAN] * w.n
            places = 9 if column in ("occurrence.c", "occurrence.d") else 6
            check.same(f"{at} length", len(mine), len(values))
            for i, (a, b) in enumerate(zip(mine, values, strict=False)):
                check.close(f"{at}/{i}", known(a), b, 0.500001 * 10.0**-places)


# ---------------------------------------------------------------- comparing
class Check:
    """The comparison of one table."""

    def __init__(self) -> None:
        self.compared, self.largest, self.failures = 0, 0.0, list[Row]()

    def fail(self, at: str, mine: Any, theirs: Any) -> None:
        self.failures.append({"at": at, "recount": mine, "evidence": theirs})

    def same(self, at: str, mine: Any, theirs: Any) -> None:
        self.compared += 1
        if type(mine) is not type(theirs) or mine != theirs:
            self.fail(at, mine, theirs)

    def close(self, at: str, mine: float | None, theirs: Any, allowed: float) -> None:
        self.compared += 1
        number = isinstance(theirs, int | float) and not isinstance(theirs, bool)
        if mine is None or not number:
            if mine is not None or theirs is not None:
                self.fail(at, mine, theirs)
            return
        apart = abs(mine - theirs)
        self.largest = max(self.largest, apart)
        if not apart <= allowed:
            self.fail(at, mine, theirs)

    def tree(self, at: str, mine: Any, theirs: Any) -> None:
        if isinstance(mine, dict) and isinstance(theirs, dict):
            for key in [*mine, *(k for k in theirs if k not in mine)]:
                below = f"{at}/{key}" if at else str(key)
                if key not in mine or key not in theirs:
                    self.fail(below, *("there" if key in x else "absent" for x in (mine, theirs)))
                elif key == "share":  # a count over a count: exactly
                    self.same(below, mine[key], theirs[key])
                else:
                    self.tree(below, mine[key], theirs[key])
        elif isinstance(mine, list) and isinstance(theirs, list) and len(mine) == len(theirs):
            for i, (a, b) in enumerate(zip(mine, theirs, strict=True)):
                self.tree(f"{at}/{i}", a, b)
        elif mine is TEXT:
            if not isinstance(theirs, str) or not theirs:
                self.fail(at, "a sentence", theirs)
        elif isinstance(mine, float):
            size = abs(theirs) if isinstance(theirs, int | float) else 0.0
            self.close(at, mine, theirs, TOLERANCE * max(1.0, abs(mine), size))
        else:
            self.same(at, mine, theirs)

    def report(self) -> Row:
        return {
            "result": "FAIL" if self.failures or not self.compared else "PASS",
            "compared": self.compared,
            "largest difference": self.largest,
            "failures": len(self.failures),
            "first failures": self.failures[:8],
        }


NOT_RECOUNTED = {
    "words": "sentences chosen by the rules of section 9, and copies of cells of the tables; the "
    "word beside each share is recounted in figures and variants",
    "definitions": "text",
    "what, plan, synthetic": "text and a label",
    "run.sha256, run.dev marks made with the same stamp": "hashes of inputs that are not result "
    "files",
    "marks.K1, marks.K2": "made on check cases and development catalogues, not on the run",
    "marks.K5": "this recount",
    "marks.K6: the 18 far starts": "made on development catalogues; the judged part is recounted",
    "marks.K7: the check cases": "made on the check cases; the judged part is recounted",
}


def compare_marks(
    listed: Worlds,
    worlds: Worlds,
    evidence: Row,
    settings: Row,
    table: Callable[[str, Any, Any], None],
    *,
    development: bool,
) -> None:
    """Section 8: the marks that rest on the judged run, and the verdict that rests on them."""
    marks = evidence["marks"]
    own = {"K3": k3(worlds), "K4": k4(worlds), "K7": k7_run(worlds)}
    own["K9"] = k9(worlds, float(settings["background"]["A0"]))
    table("marks.K3", own["K3"], marks["K3"])
    table("marks.K4", own["K4"], marks["K4"])
    edges = {k: w.on_edge() for k, w in worlds.items()}
    judged = {"on_edge": edges, "worlds_without_words": [k for k, v in edges.items() if v > 0.1]}
    table("marks.K6, judged part", judged, {k: marks["K6"][k] for k in judged})
    part = {k: marks["K7"][k] for k in ("within_1_nat", "largest_difference")}
    part["run part failed"] = any("nine" in k for k in marks["K7"]["failed"])
    table("marks.K7, judged part", own["K7"], part)
    few = [k for k, w in listed.items() if w.n < 60]
    table("marks.K8", mark(dict.fromkeys(few, False), [], least=60), marks["K8"])
    table("marks.K9", own["K9"], marks["K9"])
    answer = verdict(own, marks, development=development)
    table("verdict", answer, evidence["verdict"])


def recount(work: Path, evidence: Row, folder: Path, settings: Row) -> Row:
    """Every table by name, compared."""
    listed, account = read(work, settings)
    worlds = {k: w for k, w in listed.items() if w.n}
    lines: dict[str, Check] = {}

    def table(name: str, mine: Any, theirs: Any) -> None:
        lines[name] = Check()
        lines[name].tree("", mine, theirs)

    def each(made: Callable[[World], Any]) -> Row:
        return {k: made(w) for k, w in worlds.items()}

    table("run", account, {k: v for k, v in evidence["run"].items() if k in account})
    published = evidence["published"]
    fields = ("gain", "se", "targets", "contrast")
    table(
        "published",
        {
            "figures": {k: dict(zip(fields, v, strict=True)) for k, v in PRINTED.items()},
            "losses of the moved corner": list(LOSSES.values()),
            "losses of the moved corner, forward": list(LOSSES_FORWARD.values()),
            "the authors' nulls": [YARDSTICK, YARDSTICK_STATE],
        },
        {k: v for k, v in published.items() if k not in ("source", "figures")}
        | {
            "figures": {
                k: {f: x for f, x in v.items() if f != "plan"}
                for k, v in published["figures"].items()
            }
        },
    )
    table("failed_and_without_words", failed_counts(listed), evidence["failed_and_without_words"])
    table("gains", each(lambda w: {c: gains(w, f"F/{c}/free") for c in CUTS}), evidence["gains"])
    table("figures", each(lambda w: {k: figure(w, k) for k in AGAINST}), evidence["figures"])
    table("forward", each(forward), evidence["forward"])
    table("authors_nulls", authors_nulls(worlds), evidence["authors_nulls"])
    table("exposure", each(exposure), evidence["exposure"])
    table("where_the_gain_sits", each(where_it_sits), evidence["where_the_gain_sits"])
    table("claimed", claimed(worlds), evidence["claimed"])
    components = {"published components for each target": 5309 / PRIMARY_TARGETS}
    table("printed_error", components | each(printed_error), evidence["printed_error"])
    table("fault_adds", fault_adds(worlds), evidence["fault_adds"])
    law = planted(worlds)
    table("planted", law, evidence["planted"])
    table("contrast", each(contrast), evidence["contrast"])
    table("arms", each(arms), evidence["arms"])
    table("variants", variants(worlds), evidence["variants"])
    power = evidence["power"]
    found = {
        k: {"matched null": v["matched null"], **v["C0"]["found"]}
        for k, v in law.items()
        if "found" in v["C0"]
    }
    table("power.simulated", found, power["simulated"])
    wider = {
        k: {"matched null": n, **extrapolation(worlds[k], worlds[n])}
        for k, n in MATCHED.items()
        if k in worlds and n in worlds
    }
    table("power.extrapolation", wider, power["extrapolation"])
    table("power.printed scatter", printed_scatter(worlds), power["printed scatter"])

    compare_marks(listed, worlds, evidence, settings, table, development=account["development"])
    lines["per_catalogue"] = Check()
    check_catalogues(listed, folder, evidence["per_catalogue"], lines["per_catalogue"])
    unknown = sorted(
        set(evidence)
        - {k.split(".")[0] for k in lines}
        - {"words", "definitions", "what", "plan", "synthetic", "marks"}
    )
    left = NOT_RECOUNTED | {k: "a table this program does not know" for k in unknown}
    return {
        "tables": {k: v.report() for k, v in lines.items()},
        "not recounted": left,
        "catalogues": account["catalogues complete for every world"],
        "development": account["development"],
    }


def fill(evidence: Row, report: Path, tables: list[str], left: Row) -> None:
    """The K5 slot and what it was holding up. No sentence is chosen or changed."""
    evidence["marks"]["K5"] = {
        "passed": True,
        "failed": [],
        "not run": [],
        "note": "a recount from the result files, by a program of another author; it passes for "
        "the tables named",
        "report": report.name,
        "report_sha256": hashlib.sha256(report.read_bytes()).hexdigest(),
        "recounted": tables,
        "not recounted": left,
    }
    answer = evidence["verdict"]
    answer["waiting for"] = [k for k in answer["waiting for"] if k != "K5"]
    if answer["verdict"] == "only if K5 passes":
        answer["verdict"] = "yes"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    for name in ("--work", "--evidence", "--out"):
        parser.add_argument(name, type=Path, required=True)
    parser.add_argument("--settings", type=Path, default=Path(__file__).with_name("settings.json"))
    parser.add_argument("--write-k5", action="store_true", help="fill the slot if all agrees")
    args = parser.parse_args(argv)
    text = args.evidence.read_text()
    evidence = json.loads(text)
    settings_bytes = args.settings.read_bytes()
    if hashlib.sha256(settings_bytes).hexdigest() != evidence["run"]["stamp"]["settings"]:
        say("the settings file is not the one the evidence was made with", wrong=True)
        return 2
    found = recount(args.work, evidence, args.evidence.parent, json.loads(settings_bytes))
    tables = found["tables"]
    passed = all(v["result"] == "PASS" for v in tables.values())
    report = {
        "synthetic": True,
        "mark": "K5",
        "passed": passed,
        "passes for": "the tables named, and no others",
        "evidence": args.evidence.name,
        "evidence_sha256": hashlib.sha256(text.encode()).hexdigest(),
        "program_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "tolerance": f"{TOLERANCE}, absolute or relative, the looser; counts, shares and words "
        "exactly; per_catalogue to its own rounding",
        "readings the plan does not fix": READINGS,
        **found,
    }
    args.out.write_text(json.dumps(report, indent=1, allow_nan=False) + "\n")
    for name, line in tables.items():
        say(
            f"{line['result']}  {name}: {line['compared']} compared, "
            f"largest difference {line['largest difference']:.2g}, {line['failures']} failed"
        )
        for miss in line["first failures"]:
            say(f"      {miss['at']}: recount {miss['recount']!r}, evidence {miss['evidence']!r}")
    for name, why in found["not recounted"].items():
        say(f"not recounted  {name}: {why}")
    say("K5 passes for the tables named" if passed else "K5 FAILS")
    if not args.write_k5:
        return 0 if passed else 1
    if not passed or evidence["marks"]["K5"]["passed"] is not None:
        say("the K5 slot is left as it was: a table failed, or it is not empty", wrong=True)
        return 1
    fill(evidence, args.out, list(tables), found["not recounted"])
    partial = args.evidence.with_name(args.evidence.name + ".part")
    partial.write_text(json.dumps(evidence, indent=1, allow_nan=False) + "\n")
    partial.replace(args.evidence)
    return 0


if __name__ == "__main__":
    sys.exit(main())

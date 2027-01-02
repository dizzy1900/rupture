"""Judge the catalogues of :mod:`rupture.pipelines.magnitude_dependence_null`. SYNTHETIC only.

The tables, marks, words and sentences are those of ``plan.md`` sections 5, 6, 8 and 9 in
``experiments/_magnitude-dependence-null/``, written before any code, as ``amendment-1.md`` there
corrects them::

    python -m rupture.pipelines.magnitude_dependence_null_judge --work DIR --settings FILE
        --dev-marks FILE --k1 FILE --out FILE [--catalogues-out FILE]

The numbers of each catalogue go to the second file, a gzip that the first names with its sha256.
It reads result files and draws nothing. A file made by other code, another plan or other settings
is refused; only catalogues that are complete for every listed world are judged. It describes what
the plan asks for and adds no sentence of its own. Nothing here is about a real earthquake.
"""

from __future__ import annotations

import argparse
import gzip
import io
import json
import math
import sys
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from scipy import optimize, stats

from rupture.domain.common import sha256_hex
from rupture.pipelines import magnitude_dependence_null as null
from rupture.pipelines.magnitude_dependence_worlds import (
    JUDGED_END,
    PROCESSES,
    WORLDS,
    BoolArray,
    FloatArray,
    IntArray,
    Settings,
)

Row = dict[str, Any]

# ------------------------------------------------------------------------- published constants
# Sornette & Petrillo (2026) [preprint, single-study, contested], as plan.md prints them. `se` is
# the authors' printed standard error; `targets` is null where the paper prints no number.
PUBLISHED: dict[str, Row] = {
    "primary": {"gain": 24.84, "se": 10.46, "targets": 9568, "contrast": 0.389, "plan": "2"},
    "dynamic threshold": {
        "gain": 16.00, "se": 5.77, "targets": 9421, "contrast": 0.374, "plan": "2"},
    "first hour left out": {
        "gain": 14.87, "se": None, "targets": 9020, "contrast": 0.389, "plan": "2"},
    "rate cap 100 a day": {
        "gain": 7.55, "se": 4.48, "targets": None, "contrast": 0.380, "plan": "2"},
    "rate cap 200 a day": {
        "gain": 8.25, "se": 4.82, "targets": None, "contrast": 0.384, "plan": "2"},
    "without the swarm cell": {
        "gain": 8.68, "se": 2.88, "targets": 6310, "contrast": None, "plan": "2"},
    "forward": {"gain": 8.82, "se": 4.56, "targets": 5986, "contrast": 0.389, "plan": "2"},
}  # fmt: skip
SHIFT_LOSS = (14.5, 15.8)  # section 2: the corner moved down and up, primary period
SHIFT_LOSS_FORWARD = (5.14, 8.89)  # section 2
LAW_EXPECTS = 15.84  # section 2: nats the fitted law itself expects over the primary targets
NULL_DETECTION, NULL_STATE = 8.12, 6.89  # section 2: 99th percentiles of the authors' two nulls
NULL_CONTRASTS = (0.046, 0.045)  # section 2: median fitted contrasts of the two
PLANTED_FOUND = (64, 64)  # section 2: planted catalogues above the larger percentile
COMPONENTS = (5309, 9568)  # section 6: components and scored events
SHARE_C1, SHARE_C2 = 147 / 9568, 0.057  # section 5: targets the two cuts remove
SIZE_Z, POWER_Z = 1.645, 0.842  # section 6

# ------------------------------------------------------------------------- the plan's rules
ENOUGH, REACHED = 60, 0.05  # K8; section 9
MOST_ON_EDGE = 0.1  # K6
MOST_FAILED = 0.02  # amendment 1, section 1
CAPS, IDLE = ("C3a", "C3b"), 0.005  # amendment 1, section 5
NO_WORD_FAILED = "no word: more than 2 % of the judged catalogues failed"
NO_WORD_EDGE = "no word: more than one occurrence fit in ten ended on an edge"
NO_WORD_IDLE = "no word: cap idle here"
ERRORS = 3.0  # "by three standard errors"
NULLS = ("A1", "A2", "A3", "A4", "A6", "A7", "R1", "R2a", "R2b", "R5")
MATCHED = {"PA39": "A1", "PA74": "A1", "PR39": "R1", "PR39a": "R2a", "PR39b": "R2b",
           "PR74b": "R2b"}  # fmt: skip
PUBLISHED_SIZE = ("PA39", "PR39", "PR39a", "PR39b")  # planted at the published contrast
FAULTS = {"A2": "A1", "A3": "A1", "A4": "A1", "A6": "A1", "A7": "A1", "R2a": "R1", "R2b": "R1",
          "R5": "R1"}  # fmt: skip
PAIRED = ("A2", "A3", "A6", "R2a", "R2b")  # the same drawn events as the complete world
MISSING = ("A2", "R2a", "R2b")  # worlds whose only fault is missing early aftershocks
AIMED = {w: "C1" for w in (*MISSING, "R5")}  # the cut aimed at the fault: the dynamic threshold
OWN_MAKING = ("R2b", "R5", "A4", "A7")
OWN_CLAUSE = "in a world of our own making, or with a curve used outside the range it was fitted on"
NAMES = {
    "A1": "nothing wrong",
    "A2": "early aftershocks missing (declared curve, few sequences)",
    "A3": "magnitude error and rounding",
    "A4": "a b-value that differs by patch",
    "A6": "a reporting state",
    "A7": "swarms",
    "R1": "nothing wrong, with sequences",
    "R2a": "early aftershocks missing (declared curve)",
    "R2b": "early aftershocks missing (fitted curve)",
    "R5": "missing events, a b-value that differs by patch and magnitude error together",
}
UNREALISTIC = "not tested at a realistic exposure"
JOINT = (
    "The joint result, the primary period together with the frozen forward and backcast periods, "
    "was not tested here; a world that reaches one figure has not been shown to reach them "
    "together."
)
CAP_CLAUSE = (
    "a local rate cap as we had to guess it; the paper prints neither the rule nor the number of "
    "targets left"
)


@dataclass(frozen=True)
class Figure:
    """One published gain and the stored gain it is set against."""

    name: str
    cut: str
    forward: bool = False

    @property
    def total(self) -> float:
        return float(PUBLISHED[self.name]["gain"])

    @property
    def targets(self) -> int | None:
        value = PUBLISHED[self.name]["targets"]
        return None if value is None else int(value)

    @property
    def contrast(self) -> float:
        return float(PUBLISHED[self.name]["contrast"])


FIGURES = {
    "C0": Figure("primary", "C0"),
    "C1": Figure("dynamic threshold", "C1"),
    "C2": Figure("first hour left out", "C2"),
    "C3a": Figure("rate cap 100 a day", "C3a"),
    "C3b": Figure("rate cap 200 a day", "C3b"),
    "forward": Figure("forward", "C0", forward=True),
}


# ------------------------------------------------------------------------- small statistics
def finite(value: float) -> float | None:
    return float(value) if math.isfinite(value) else None


def limits(count: int, n: int) -> tuple[float, float]:
    """Clopper and Pearson, two-sided 90 %: each limit is a one-sided 95 % one."""
    low = 0.0 if count == 0 else float(stats.beta.ppf(0.05, count, n - count + 1))
    high = 1.0 if count == n else float(stats.beta.ppf(0.95, count + 1, n - count))
    return low, high


def share(hits: BoolArray) -> Row:
    count, n = int(np.count_nonzero(hits)), int(hits.size)
    low, high = limits(count, n)
    return {"count": count, "of": n, "share": count / n if n else None, "low": low, "high": high}


def word(count: int, n: int) -> str:
    """The word of plan.md section 9 for ``count`` of ``n`` catalogues."""
    if n < ENOUGH:
        return f"no word: fewer than {ENOUGH} catalogues"
    low, high = limits(count, n)
    if low >= REACHED:
        return "reached"
    if count == 0:
        return f"not found in {n} tried"
    return "rare" if high < REACHED else "in between"


def has_word(text: str) -> bool:
    return not text.startswith("no word")


def spread(values: FloatArray) -> Row:
    """Over catalogues, never over events. Undefined values are left out and ``n`` says so."""
    v = values[np.isfinite(values)]
    if not v.size:
        return {"n": 0} | dict.fromkeys(("mean", "se", "sd", "p5", "p50", "p95", "max"))
    sd = float(v.std(ddof=1)) if v.size > 1 else math.nan
    p5, p50, p95 = np.percentile(v, [5.0, 50.0, 95.0])
    return {
        "n": int(v.size),
        "mean": float(v.mean()),
        "se": finite(sd / math.sqrt(v.size)),
        "sd": finite(sd),
        "p5": float(p5),
        "p50": float(p50),
        "p95": float(p95),
        "max": float(v.max()),
    }


def mean_error(values: FloatArray) -> tuple[float, float]:
    """Mean and its standard error; not a number where they are undefined."""
    row = spread(values)
    return tuple(math.nan if row[k] is None else row[k] for k in ("mean", "se"))  # type: ignore[return-value]


def above_zero(mean: float, error: float) -> bool:
    return mean > ERRORS * error  # false for an undefined error


def differ(a: FloatArray, b: FloatArray, *, paired: bool) -> Row:
    """Mean of ``a`` less mean of ``b``, with its standard error."""
    if paired:
        mean, error = mean_error(a - b)
    else:
        (mean_a, error_a), (mean_b, error_b) = mean_error(a), mean_error(b)
        mean, error = mean_a - mean_b, math.hypot(error_a, error_b)
    return {
        "difference": finite(mean),
        "se": finite(error),
        "paired": paired,
        "n": [int(a.size), int(b.size)],
        "above zero by three errors": above_zero(mean, error),
    }


# ------------------------------------------------------------------------- reading
@dataclass(frozen=True)
class World:
    """One world's catalogues: a column for each stored number, aligned with ``index``."""

    name: str
    index: IntArray
    columns: dict[str, FloatArray]
    failed: list[Row]
    read: set[str] = field(default_factory=set)  # columns some table has used

    def __getitem__(self, column: str) -> FloatArray:
        self.read.add(column)
        return self.columns[column]

    @property
    def n(self) -> int:
        return int(self.index.size)

    def gain(self, law: str, prefix: str, *, per_event: bool = False) -> FloatArray:
        g = self[f"{prefix}G_{law}"]
        if not per_event:
            return g
        n = self[f"{prefix}N"]
        return np.asarray(np.divide(g, n, out=np.full(g.size, math.nan), where=n > 0.0))

    def has(self, prefix: str) -> bool:
        return self.n > 0 and bool(np.isfinite(self[f"{prefix}N"]).any())


Worlds = dict[str, World]


def prefix(cut: str, variant: str = "free", arm: str = "F") -> str:
    return f"{arm}.{cut}.{variant}."


def figure_prefix(figure: Figure, variant: str = "free") -> str:
    return prefix(figure.cut, variant) + ("forward." if figure.forward else "")


COUNTS = ("events", "events_from_day_0", "kept", "train", "test", "share_not_detected", "pairs")
CONSTANTS = ("K", "alpha", "c", "p", "d")
OCCURRENCE = (*CONSTANTS, "loglik_reduced", "loglik_all", "on_edge", "converged")
SCORES = ("N", "G_SM", "G_SEP", "G_S0", "SE_SM", "SE_SEP", "z_SM")


def _variant(stored: Row, start: str, *, whole: bool) -> Row:
    out = {start + k: stored[k] for k in SCORES}
    out[start + "delta"], out[start + "g"] = stored["fit"]["2B"][2], stored["fit"]["SM"][2]
    out[start + "converged"] = stored["converged"]
    if not whole:
        return out
    out[start + "L"], out[start + "n_train"] = stored["L"], stored["n_train"]
    out |= {f"{start}forward.{k}": stored["forward"][k] for k in (*SCORES, "L")}
    quarters = stored["quarters"]
    out[start + "quarters_positive"] = sum(g > 0.0 for g in quarters["G_SM"])
    if start == prefix("C0"):
        for key in ("N", "G_SM"):
            out |= {f"{start}quarter{q}.{key}": v for q, v in enumerate(quarters[key])}
    for key in ("shift_loss", "shift_loss_forward"):
        if key in stored:
            out |= {f"{start}{key}.{s}": v for s, v in zip(null.SHIFTS, stored[key], strict=True)}
    for name, (gain, n) in stored.get("classes", {}).items():
        out |= {f"{start}{name}.G_SM": gain, f"{start}{name}.N": n}
    return out


def flatten(record: Row) -> Row:
    """Every stored number the tables use, under one flat name each."""
    out: Row = {f"counts.{k}": record["counts"][k] for k in COUNTS}
    out |= {f"occurrence.{k}": record["occurrence"][k] for k in OCCURRENCE}
    out["occurrence.rates"] = math.fsum(record["occurrence"]["rates"])
    for arm, cuts in record["arms"].items():
        for cut, variants in cuts.items():
            for variant, stored in variants.items():
                whole = arm == "F" and variant == "free"
                out |= _variant(stored, prefix(cut, variant, arm), whole=whole)
    return out


def load(
    work: Path, settings_file: Path, indices: Iterable[int] | None = None
) -> tuple[Worlds, Settings, Row]:
    """The complete catalogues of a run, and an account of what was there.

    ``indices`` is for development files; without it they are those the settings file lists.
    """
    raw, settings = null.read_settings(settings_file)
    null.check_judged(raw)
    mine, listed = null.stamp(settings_file), list(raw["worlds"])
    wanted = set(range(int(raw["catalogues"])) if indices is None else indices)
    found: dict[str, dict[int, Row]] = {w: {} for w in listed}
    failed: dict[str, dict[int, str]] = {w: {} for w in listed}
    seconds, names = 0.0, set[str]()
    for path in sorted(work.glob("w*.json")):
        record = json.loads(path.read_text())
        if record.get("stamp") != mine:
            msg = f"{path} was made by other code, plan or settings"
            raise ValueError(msg)
        world, index = record["world"], int(record["index"])
        if world not in found or index not in wanted or path.name != null.result_name(index, world):
            msg = f"{path} is no part of the run that {settings_file} describes"
            raise ValueError(msg)
        seconds += float(record["seconds"])
        if "failed" in record:
            failed[world][index] = record["failed"]
            found[world][index] = {}
            continue
        found[world][index] = flatten(record)
        names |= set(found[world][index])
    complete = sorted(set.intersection(*(set(v) for v in found.values())))
    if not complete:
        msg = f"{work} holds no catalogue that is complete for every listed world"
        raise ValueError(msg)
    out: Worlds = {}
    for world in listed:
        good = [i for i in complete if i not in failed[world]]
        rows = [found[world][i] for i in good]
        columns = {
            k: np.array([math.nan if r.get(k) is None else float(r[k]) for r in rows])
            for k in sorted(names)
        }
        lost = [{"index": i, "why": failed[world][i]} for i in complete if i in failed[world]]
        out[world] = World(world, np.array(good, np.int64), columns, lost)
    account = {
        "catalogues listed": len(wanted),
        "catalogues complete for every world": len(complete),
        "indices judged": complete,
        "files of incomplete catalogues, not judged": sum(
            len(set(v) - set(complete)) for v in found.values()
        ),
        "failed, by world": {w: len(v.failed) for w, v in out.items()},
        "catalogues with a result, by world": {w: v.n for w, v in out.items()},
        "processor_hours": seconds / 3600.0,
        "development": max(complete) >= JUDGED_END,
        "stamp": mine,
        "settings": raw,
    }
    return out, settings, account


def table(worlds: Worlds) -> Row:
    """For each world the columns its tables have read, aligned with ``index``.

    Floats to 6 decimals, the small ``c`` and ``d`` to 9.
    """

    def cell(value: float, places: int) -> float | int | None:
        if not math.isfinite(value):
            return None
        return int(value) if value.is_integer() else round(value, places)

    out: Row = {}
    for name, w in worlds.items():
        out[name] = {"index": w.index.tolist()}
        for k in sorted(w.read & set(w.columns)):
            places = 9 if k in ("occurrence.c", "occurrence.d") else 6
            out[name][k] = [cell(v, places) for v in w.columns[k].tolist()]
    return {
        "synthetic": True,
        "worlds": out,
        "failed": {k: w.failed for k, w in worlds.items() if w.failed},
    }


# ------------------------------------------------------------------------- section 5
def gains(w: World, start: str) -> Row:
    out: Row = {
        law: {
            "total": spread(w.gain(law, start)),
            "per event": spread(w.gain(law, start, per_event=True)),
        }
        for law in null.GAINS
    }
    out["targets"] = spread(w[start + "N"])["mean"]
    return out


def on_edge(w: World) -> float:
    return float(w["occurrence.on_edge"].mean()) if w.n else 1.0


def removed(w: World, cut: str) -> Row:
    """Share of the scored targets a cut removes, over catalogues."""
    return spread(1.0 - w[prefix(cut) + "N"] / w[prefix("C0") + "N"])


def cap_idle(w: World, cut: str) -> bool:
    """A cap whose median share removed is under 0.5 %: the gain after it is the uncut one."""
    return cut in CAPS and w.n > 0 and removed(w, cut)["p50"] < IDLE


def share_failed(w: World) -> float:
    return len(w.failed) / (w.n + len(w.failed))


def mute(w: World) -> str | None:
    """Why a world has no words at all, or None."""
    if share_failed(w) > MOST_FAILED:
        return NO_WORD_FAILED
    return NO_WORD_EDGE if on_edge(w) > MOST_ON_EDGE else None


def who_has_words(worlds: Worlds) -> Row:
    """Every listed world: how many of its judged catalogues failed, and why it has no words."""
    return {
        name: {
            "judged": w.n + len(w.failed),
            "failed": len(w.failed),
            "share failed": share_failed(w),
            "share of fits on an edge": on_edge(w) if w.n else None,
            "no words": mute(w),
            "cap idle here": [c for c in CAPS if cap_idle(w, c)],
        }
        for name, w in worlds.items()
    }


def _judged_share(hits: BoolArray, silence: str | None) -> Row:
    out = share(hits)
    out["word"] = word(out["count"], out["of"]) if silence is None else silence
    return out


def compare(w: World, figure: Figure, variant: str = "free") -> Row:
    """A published figure against one world: a gain of that size, and the published result."""
    start = figure_prefix(figure, variant)
    silence = mute(w) or (NO_WORD_IDLE if cap_idle(w, figure.cut) else None)
    alike = w[prefix(figure.cut, variant) + "delta"] >= figure.contrast
    full = variant == "free"  # the losses of a moved corner are stored for this variant only
    if figure.name == "primary" and full:
        for name, loss in zip(null.SHIFTS, SHIFT_LOSS, strict=True):
            alike &= w[f"{start}shift_loss.{name}"] >= loss
    out: Row = {"figure": figure.name}
    for kind, published in (
        ("total", figure.total),
        ("per event", None if figure.targets is None else figure.total / figure.targets),
    ):
        if published is None:
            continue
        g = w.gain("SM", start, per_event=kind == "per event")
        row = spread(g)
        sd = row["sd"]
        out[kind] = {
            "published": published,
            "deviations above the mean": (published - row["mean"]) / sd if sd else None,
            "a gain of that size": _judged_share(g >= published, silence),
            "at most that gain": share(g <= published),
        }
        if full:
            out[kind]["the published result"] = _judged_share((g >= published) & alike, silence)
    return out


def compare_all(worlds: Worlds) -> Row:
    return {name: {k: compare(w, f) for k, f in FIGURES.items()} for name, w in worlds.items()}


def authors_nulls(worlds: Worlds) -> Row:
    """The check of our reading against the authors' own nulls, with its fixed rule."""
    out: Row = {"not run": [], "differs": []}
    for name, limit, contrast in (
        ("A2", NULL_DETECTION, NULL_CONTRASTS[0]),
        ("A6", NULL_STATE, NULL_CONTRASTS[1]),
        ("PA39", NULL_DETECTION, None),
    ):
        w = worlds.get(name)
        if w is None or not w.n:
            out["not run"].append(name)
            continue
        g = w.gain("SM", prefix("C0"))
        row = {
            "limit": limit,
            "above": share(g > limit),
            "largest gain": float(g.max()),
            "median contrast": float(np.median(w[prefix("C0") + "delta"])),
        }
        k, n = row["above"]["count"], row["above"]["of"]  # type: ignore[index]
        if name == "PA39":
            row["authors"] = {"above": list(PLANTED_FOUND)}
            differs = row["above"]["high"] < 0.95  # type: ignore[index]
        else:
            row["authors"] = {"share above": 0.01, "median contrast": contrast}
            differs = row["above"]["low"] > 0.03  # type: ignore[index]
        row["differs"] = differs
        if differs:
            out["differs"].append(f"{k} of {n} catalogues of {name} lie above {limit} nats")
        out[name] = row
    out["fails"] = bool(out["differs"])
    return out


def exposure(w: World) -> Row:
    """Share of scored targets that each cut removes. The factor-2 rule uses the median."""
    out: Row = {}
    for cut, published in (("C1", SHARE_C1), ("C2", SHARE_C2)):
        row = removed(w, cut)
        out[cut] = {"removed": row, "published": published}
        for key, of in (("within a factor 2", "p50"), ("within a factor 2, by the mean", "mean")):
            out[cut][key] = bool(published / 2.0 <= row[of] <= 2.0 * published)
    for cut in CAPS:
        out[cut] = {"removed": removed(w, cut), "published": None}
        out[cut]["cap idle here"] = cap_idle(w, cut)
    return out


def where_it_sits(w: World) -> Row:
    start = prefix("C0")
    total = float(w.gain("SM", start).mean())
    out: Row = {}
    for name in ("near", "hour", "later"):
        g, n = w[f"{start}{name}.G_SM"], w[f"{start}{name}.N"]
        targets = float(n.mean())
        out[name] = {
            "gain": spread(g),
            "targets": targets,
            "share of targets": targets / float(w[start + "N"].mean()),
            "share of the mean gain": float(g.mean()) / total if total else None,
            "mean gain over mean targets": float(g.mean()) / targets if targets else None,
        }
    return out


def claims(w: World, cut: str) -> dict[str, BoolArray]:
    """In which catalogues each rule claims a dependence."""
    start = prefix(cut)
    return {
        "above 8.12 nats": w.gain("SM", start) > NULL_DETECTION,
        "normal test, whole span": w[start + "z_SM"] > SIZE_Z,
        "normal test, forward window": w[start + "forward.z_SM"] > SIZE_Z,
        "sign count": w[start + "quarters_positive"] >= 12.0,
    }


def claimed(worlds: Worlds) -> Row:
    out: Row = {}
    for name, w in worlds.items():
        complete = "A1" if PROCESSES[WORLDS[name].process].family == "A" else "R1"
        beside = worlds.get(complete)
        out[name] = {"complete world": complete}
        for cut in null.CUTS:
            row = {}
            for rule, hits in claims(w, cut).items():
                row[rule] = share(hits)
                if beside is not None and name != complete:
                    other = share(claims(beside, cut)[rule])
                    row[rule]["complete world"] = other
                    row[rule]["more often, beyond both limits"] = row[rule]["low"] > other["high"]
            out[name][cut] = row
    return out


def printed_error(w: World, cut: str) -> Row:
    out: Row = {}
    for window, start in (
        ("whole span", prefix(cut)),
        ("forward window", prefix(cut) + "forward."),
    ):
        parts = w[start + "L"] / np.maximum(w[start + "N"], 1.0)
        row: Row = {"components for each target": spread(parts)["mean"]}
        for law in ("SM", "SEP"):
            error, sd = spread(w[f"{start}SE_{law}"])["mean"], spread(w.gain(law, start))["sd"]
            row[law] = {
                "mean printed error": error,
                "deviation over catalogues": sd,
                "ratio": sd / error if error and sd is not None else None,
            }
        out[window] = row
    return out


def together(a: World, b: World) -> tuple[IntArray, IntArray]:
    """Positions in each of the catalogues both have."""
    _, at_a, at_b = np.intersect1d(a.index, b.index, return_indices=True)
    return at_a, at_b


def fault_adds(worlds: Worlds) -> Row:
    """A world less the complete world of its process, under every cut."""
    out: Row = {}
    for name, complete in FAULTS.items():
        if name not in worlds or complete not in worlds:
            continue
        a, b, paired = worlds[name], worlds[complete], name in PAIRED
        at_a, at_b = together(a, b) if paired else (slice(None), slice(None))
        row: Row = {"less": complete}
        for cut in null.CUTS:
            start = prefix(cut)
            row[cut] = {
                law: {
                    kind: differ(
                        a.gain(law, start, per_event=each)[at_a],
                        b.gain(law, start, per_event=each)[at_b],
                        paired=paired,
                    )
                    for kind, each in (("total", False), ("per event", True))
                }
                for law in null.GAINS
            }
        out[name] = row
    return out


def planted(worlds: Worlds) -> Row:
    """How often a planted dependence is found, and how often each cut loses it."""
    out: Row = {}
    for name, matched in MATCHED.items():
        w, base = worlds.get(name), worlds.get(matched)
        if w is None or not w.n:
            continue
        row: Row = {"matched null": matched, "planted": PROCESSES[WORLDS[name].process].planted}
        found_first: BoolArray | None = None
        for cut in null.CUTS:
            start = prefix(cut)
            g = w.gain("SM", start)
            rules = claims(w, cut)
            cell: Row = {
                "above 8.12 nats": share(rules["above 8.12 nats"]),
                "normal test": share(rules["normal test, whole span"]),
                "targets": float(w[start + "N"].mean()),
                "contrast": spread(w[start + "delta"]),
            }
            if cut in CAPS:
                cell["cap idle here"] = cap_idle(w, cut)
            if base is not None and base.n:
                limit = float(np.percentile(base.gain("SM", start), 95.0))
                found = g > limit
                cell["95th percentile of the null"] = limit
                cell["found"] = share(found)
                if found_first is None:
                    found_first = found
                else:
                    cell["found under C0 and lost"] = share(found_first & ~found)
                    cell["of those found under C0, kept"] = share(found[found_first])
            row[cut] = cell
        out[name] = row
    return out


def arms(worlds: Worlds) -> Row:
    """The true tree (T), the true constants (O) and the fitted ones (F) on the same catalogues."""
    out: Row = {}
    for name, w in worlds.items():
        there = [a for a in ("T", "O", "F") if w.has(prefix("C0", arm=a))]
        row: Row = {}
        for arm in there:
            start = prefix("C0", arm=arm)
            row[arm] = gains(w, start) | {
                "contrast": spread(w[start + "delta"]),
                "slope": spread(w[start + "g"]),
            }
        for one, other in (("T", "O"), ("O", "F"), ("T", "F")):
            if one in there and other in there:
                a, b = (w.gain("SM", prefix("C0", arm=k)) for k in (one, other))
                row[f"{one} less {other}"] = differ(a, b, paired=True)
        if WORLDS[name].detection is not None:
            row["reading"] = "T against F mixes unknown parents with mothers never shown"
        out[name] = row
    return out


def variants(worlds: Worlds) -> Row:
    """Sensitivity only: the contrast not negative (``pos``), exponents by patch (``fine``)."""
    out: Row = {"pos": {}, "fine": {}}
    for variant, by_world in out.items():
        for name, w in worlds.items():
            cuts = [c for c in null.CUTS if f"{prefix(c, variant)}N" in w.columns]
            row = {}
            for cut in cuts:
                start = prefix(cut, variant)
                if w.has(start):
                    row[cut] = gains(w, start) | {
                        "contrast": spread(w[start + "delta"]),
                        "slope": spread(w[start + "g"]),
                        "figure": compare(w, FIGURES[cut], variant),
                    }
            if row:
                by_world[name] = row
    return out


def contrasts(w: World, cut: str) -> Row:
    start = prefix(cut)
    return {
        "contrast": spread(w[start + "delta"]),
        "published contrast": FIGURES[cut].contrast,
        "slope": spread(w[start + "g"]),
        "loss, corner moved down": spread(w[start + "shift_loss.down"]),
        "loss, corner moved up": spread(w[start + "shift_loss.up"]),
        "fits not converged": int(np.count_nonzero(w[start + "converged"] == 0.0)),
    }


def forward_losses(w: World) -> Row:
    return {
        name: {"published": loss, **spread(v), "at least that": share(v >= loss)}
        for name, loss in zip(null.SHIFTS, SHIFT_LOSS_FORWARD, strict=True)
        for v in (w[f"{prefix('C0')}shift_loss_forward.{name}"],)
    }


# ------------------------------------------------------------------------- section 6
def fit_variance(n: FloatArray, variance: FloatArray) -> tuple[float, float]:
    """``a`` and ``b``, not negative, of ``variance = a n + b n^2`` by plain least squares."""
    columns = np.column_stack((n, n**2))
    scale = np.maximum(columns.max(axis=0), 1e-300)
    found, _ = optimize.nnls(columns / scale, variance)
    return float(found[0] / scale[0]), float(found[1] / scale[1])


@dataclass(frozen=True)
class Design:
    """How one world's gain grows with the number of scored events."""

    mean: float  # nats at the simulated size
    size: float  # mean scored events at the simulated size
    a: float
    b: float
    grows: bool = True  # the mean in proportion to the events; if not, it stays

    def mean_at(self, n: float) -> float:
        return self.mean * n / self.size if self.grows else self.mean

    def deviation_at(self, n: float) -> float:
        return math.sqrt(self.a * n + self.b * self.size**2)


def fewest_events(truth: Design, nothing: Design, most: int = 10**15) -> int | None:
    """Smallest number of scored events with 80 % power at a one-sided size of 5 %.

    The margin is convex in ``n`` (a line less square roots), so it crosses zero upward once.
    """

    def margin(n: int) -> float:
        needed = SIZE_Z * nothing.deviation_at(n) + POWER_Z * truth.deviation_at(n)
        return truth.mean_at(n) - nothing.mean_at(n) - needed

    if margin(1) >= 0.0:
        return 1
    low, high = 1, 2
    while margin(high) < 0.0:
        low, high = high, high * 2
        if high > most:
            return None
    while high - low > 1:
        middle = (low + high) // 2
        low, high = (low, middle) if margin(middle) >= 0.0 else (middle, high)
    return high


def quarter_variance(w: World) -> tuple[float, float]:
    start = prefix("C0")
    n, g = (
        np.cumsum([w[f"{start}quarter{q}.{key}"] for q in range(null.QUARTERS)], axis=0)
        for key in ("N", "G_SM")
    )
    return fit_variance(n.mean(axis=1), g.var(axis=1, ddof=1))


def extrapolate(w: World, base: World) -> Row:
    """An extrapolation, labelled as one: training and scored events scaled together."""
    start = prefix("C0")
    out: Row = {"label": "extrapolation: the whole design scaled, training and scored together"}
    designs = {}
    for key, one in (("planted", w), ("null", base)):
        a, b = quarter_variance(one)
        mean, size = float(one.gain("SM", start).mean()), float(one[start + "N"].mean())
        designs[key] = Design(mean, size, a, b)
        out[key] = {
            "a": a, "b": b, "mean": mean, "targets": size,
            "fitted deviation at the simulated size": designs[key].deviation_at(size),
            "simulated deviation": spread(one.gain("SM", start))["sd"],
        }  # fmt: skip
    per_event = [mean_error(x.gain("SM", start, per_event=True))[0] for x in (w, base)]
    gap = differ(w.gain("SM", start), base.gain("SM", start), paired=False)
    out["planted less null"] = gap
    truth, nothing = designs["planted"], designs["null"]
    still = Design(nothing.mean, nothing.size, nothing.a, nothing.b, grows=False)
    both: Row = {"null mean stays": still}
    if above_zero(*mean_error(base.gain("SM", start))):
        both["null mean grows in proportion"] = nothing
    else:
        out["null mean grows in proportion"] = (
            "not given: the null's mean is not above zero by three standard errors"
        )
    # "no number" only where the null is at or above the planted world beyond noise (the reading
    # of readings-before-judging.md); a difference inside three errors is "not resolved here"
    far_below = (
        gap["difference"] is not None
        and gap["se"] is not None
        and gap["difference"] <= -3.0 * gap["se"]
    )
    for key, design in both.items():
        if per_event[1] >= per_event[0] and far_below:
            out[key] = {"events": None, "answer": "no number"}
        elif not gap["above zero by three errors"]:
            out[key] = {"events": None, "answer": "not resolved here"}
        else:
            events = fewest_events(truth, design)
            out[key] = {
                "events": events,
                "times the simulated size": None if events is None else events / truth.size,
                "answer": "not reached at any size tried" if events is None else "a number",
            }
    return out


def events_needed(gain: float, error: float, targets: int) -> float:
    """Section 2: the error grows as the square root of the events, the gain in proportion."""
    return ((SIZE_Z + POWER_Z) * error / gain) ** 2 * targets


SCATTER: dict[str, tuple[float, str, str]] = {  # gain in nats, published row, null figure
    "the fitted law's own expectation": (LAW_EXPECTS, "primary", "C0"),
    "primary as realised": (24.84, "primary", "C0"),
    "forward": (8.82, "forward", "forward"),
    "dynamic threshold": (16.00, "dynamic threshold", "C1"),
    "without the swarm cell": (8.68, "without the swarm cell", "C0"),
    "rate cap 100 a day": (7.55, "rate cap 100 a day", "C3a"),
}


def printed_scatter(worlds: Worlds) -> Row:
    """Arithmetic on the printed errors, less a null's mean per event where it is above zero."""
    out: Row = {}
    for name, (gain, source, key) in SCATTER.items():
        row = PUBLISHED[source]
        capped = row["targets"] is None
        targets = PUBLISHED["primary"]["targets"] if capped else row["targets"]
        needed = events_needed(gain, row["se"], targets)
        cell: Row = {
            "gain per event": gain / targets,
            "error per root event": row["se"] / math.sqrt(targets),
            "events": needed,
            "set by two swarms": source == "primary",
            "less a null's mean": {},
        }
        if capped:
            cell["times the events the cap leaves"] = needed / targets
            cell["reading"] = "the number left is not printed; at most the primary's is assumed"
        for world in NULLS:
            w = worlds.get(world)
            if w is None or not w.n:
                continue
            start = figure_prefix(FIGURES[key])
            mean, error = mean_error(w.gain("SM", start, per_event=True))
            if not above_zero(mean, error):
                continue
            left = gain - mean * targets
            cell["less a null's mean"][world] = {
                "null mean per event": mean,
                "events": events_needed(left, row["se"], targets) if left > 0.0 else None,
                "answer": "a number" if left > 0.0 else "no number",
            }
        out[name] = cell
    return out


# ------------------------------------------------------------------------- section 8
def _mark(parts: dict[str, bool], not_run: list[str], **more: Any) -> Row:
    """A mark passes when every part ran and passed; with a part missing it is not complete."""
    failed = [k for k, v in parts.items() if not v]
    passed = False if failed else (None if not_run or not parts else True)
    return {"passed": passed, "failed": failed, "not run": not_run, **more}


def mark_k3(worlds: Worlds) -> Row:
    parts: dict[str, bool] = {}
    numbers: Row = {}
    missing = []
    for name, arm in (("A1", "T"), ("A1", "O"), ("A1", "F"), ("A3", "F"), ("R1", "F")):
        w, start, label = worlds.get(name), prefix("C0", arm=arm), f"{name} {arm}"
        if w is None or start + "N" not in w.columns or not w.has(start):
            missing.append(label)
            continue
        for key, column, one_sided in (
            ("contrast", "delta", False),
            ("slope", "g", False),
            ("two-branch over separate", "G_SEP", True),
            ("smooth over separate", "G_S0", True),
        ):
            mean, error = mean_error(w[start + column])
            numbers[f"{label}: {key}"] = {"mean": finite(mean), "se": finite(error)}
            size = mean if one_sided else abs(mean)
            parts[f"{label}: {key}"] = size <= ERRORS * error
    return _mark(parts, missing, numbers=numbers)


def median_error(values: FloatArray) -> float:
    """Of a median, by the normal approximation sqrt(pi / 2) times that of the mean."""
    return math.sqrt(math.pi / 2.0) * mean_error(values)[1]


def mark_k4(worlds: Worlds) -> Row:
    parts: dict[str, bool] = {}
    numbers: Row = {}
    missing = []
    for name, truth, least in (("PA39", 0.39, 0.08), ("PA74", 0.74, 0.10)):
        w = worlds.get(name)
        if w is None or not w.n:
            missing.append(name)
            continue
        delta = w[prefix("C0", arm="T") + "delta"]
        median, error = float(np.median(delta)), median_error(delta)
        width = max(least, ERRORS * error) if math.isfinite(error) else least
        numbers[f"{name} T: median contrast"] = {
            "median": median, "se": finite(error), "truth": truth, "allowed": width}  # fmt: skip
        parts[f"{name} T: median contrast"] = abs(median - truth) <= width
        if name == "PA39":
            mean, error = mean_error(w.gain("SM", prefix("C0", arm="T")))
            numbers["PA39 T: gain"] = {"mean": finite(mean), "se": finite(error)}
            parts["PA39 T: gain"] = above_zero(mean, error)
        else:
            fires = share(claims(w, "C0")["normal test, whole span"])
            numbers["PA74 F: normal test"] = fires
            parts["PA74 F: normal test"] = fires["share"] >= 0.8
    return _mark(parts, missing, numbers=numbers)


def mark_k6(dev: Row, worlds: Worlds) -> Row:
    """The development part decides; the judged part takes words away from single worlds."""
    edges = {k: on_edge(w) for k, w in worlds.items() if w.n}
    stored = dev.get("K6")
    whole = stored is not None and stored["of"] == 18
    parts = {"18 far starts": int(stored["within"]) >= 16} if stored is not None and whole else {}
    return _mark(
        parts,
        [] if whole else ["18 far starts"],
        within=None if stored is None else [stored["within"], stored["of"]],
        on_edge=edges,
        worlds_without_words=[k for k, v in edges.items() if v > MOST_ON_EDGE],
    )


def mark_k7(k1: Row, worlds: Worlds) -> Row:
    gaps = np.concatenate(
        [np.abs(w["occurrence.loglik_reduced"] - w["occurrence.loglik_all"])
         for w in worlds.values()]
    )  # fmt: skip
    close = share(gaps < 1.0)
    cases = [x for x in k1.get("lines", []) if x["quantity"].endswith("pruned against not, study")]
    moves = [x["difference"] for x in cases]
    parts = {"nine fits of ten within 1 nat": close["share"] is not None and close["share"] >= 0.9}
    if moves:
        parts["check cases within 0.01 nats"] = all(m is not None and m <= 0.01 for m in moves)
    return _mark(
        parts,
        [] if moves else ["check cases"],
        within_1_nat=close,
        largest_difference=float(gaps.max()),
        check_cases=len(moves),
        largest_move=max((m for m in moves if m is not None), default=None),
    )


def mark_k9(worlds: Worlds, settings: Settings) -> Row:
    w = worlds.get("A1")
    if w is None or not w.n:
        return _mark({}, ["A1"])
    law = settings.occurrence("A0")
    truth = {
        "K": law.k, "alpha": law.alpha, "c": law.c, "p": law.p, "d": law.d,
        "rates": settings.background["A0"],
    }  # fmt: skip
    found = {k: float(np.median(w[f"occurrence.{k}"])) for k in truth}
    rules: dict[str, Callable[[float, float], bool]] = {
        "K": lambda a, b: abs(a / b - 1.0) <= 0.2,
        "alpha": lambda a, b: abs(a - b) <= 0.1,
        "p": lambda a, b: abs(a - b) <= 0.05,
        "rates": lambda a, b: abs(a / b - 1.0) <= 0.1,
        "c": lambda a, b: 0.5 <= a / b <= 2.0,
        "d": lambda a, b: 0.5 <= a / b <= 2.0,
    }
    parts = {k: rule(found[k], truth[k]) for k, rule in rules.items()}
    return _mark(parts, [], medians=found, truth=truth)


def marks(worlds: Worlds, settings: Settings, dev: Row, k1: Row) -> Row:
    k2 = dev.get("K2")
    absent = list(k1.get("cases_not_asked_for", []))
    few = [k for k, w in worlds.items() if w.n < ENOUGH]
    return {
        "K1": _mark({"slow reference": bool(k1["passed"])}, absent, counts=k1.get("counts")),
        "K2": _mark({}, ["generator"])
        if k2 is None
        else _mark({"generator": bool(k2["passed"])}, [], tests=len(k2["tests"]),
                   failed_tests=k2["failed"]),
        "K3": mark_k3(worlds),
        "K4": mark_k4(worlds),
        "K5": {"passed": None, "failed": [], "not run": ["recount"],
               "note": "empty: filled by the recount, a program of another author"},
        "K6": mark_k6(dev, worlds),
        "K7": mark_k7(k1, worlds),
        "K8": {"passed": not few, "failed": few, "not run": [], "least": ENOUGH},
        "K9": mark_k9(worlds, settings),
    }  # fmt: skip


def verdict(found: Row, *, development: bool) -> Row:
    """Section 8: without K1 to K7 and K9 there is no verdict. K5 is still to come."""
    needed = [k for k in found if k != "K8"]
    failed = [k for k in needed if found[k]["passed"] is False]
    open_ = [k for k in needed if found[k]["passed"] is None and k != "K5"]
    if development:
        answer = "no: development catalogues"
    elif failed:
        answer = "no: a mark failed"
    elif open_:
        answer = "no: a mark is not complete"
    else:
        answer = "only if K5 passes"
    return {"verdict": answer, "failed": failed, "not complete": open_, "waiting for": ["K5"]}


# ------------------------------------------------------------------------- section 9
def _of(row: Row) -> str:
    return f"{row['count']} of {row['of']}"


def _limits(row: Row) -> str:
    return f"90 % limits {row['low']:.3f} to {row['high']:.3f}"


@dataclass(frozen=True)
class Speaker:
    """Chooses the sentences of plan.md section 9 from the tables, and from nothing else."""

    figures: Row
    exposures: Row
    adds: Row
    claimed: Row
    planted: Row
    gains: Row
    arms: Row
    check: Row
    mute: dict[str, str | None]  # of every listed world, why it has no words

    @property
    def nulls(self) -> list[str]:
        return [w for w in NULLS if w in self.figures]

    def idle(self, world: str, key: str) -> bool:
        return bool(self.exposures[world].get(key, {}).get("cap idle here", False))

    @property
    def pairs(self) -> list[tuple[str, str]]:
        """Null worlds and figures looked at: not those whose cap is idle."""
        return [(w, k) for w in self.nulls for k in FIGURES if not self.idle(w, k)]

    def silent(self, rule: str, *worlds: str) -> Row | None:
        """Instead of a sentence, if one of the worlds it rests on has no words."""
        for w in worlds:
            why = self.mute.get(w)
            if why is not None:
                text = f"{worlds[0]}: {why}" + (f" in {w}." if w != worlds[0] else ".")
                return self._say(rule, text, {"world": worlds[0], "no words": {w: why}})
        return None

    def size(self, world: str, key: str) -> Row:
        row: Row = self.figures[world][key]["total"]["a gain of that size"]
        return row

    def result(self, world: str, key: str) -> Row:
        row: Row = self.figures[world][key]["total"]["the published result"]
        return row

    def having(self, key: str, text: str) -> list[str]:
        return [w for w in self.nulls if self.size(w, key)["word"] == text]

    def missing_rule(self, world: str, key: str) -> Row:
        """May a sentence about missing aftershocks be said from this world and figure?"""
        if any(w not in self.figures or w not in self.adds for w in ("R2a", "R2b")):
            return {"allowed": False, "instead": "not run", "why": "R2a or R2b was not run"}
        words = [self.size(w, key)["word"] for w in ("R2a", "R2b")]
        cut = FIGURES[key].cut
        signs = [
            float(np.sign(self.adds[w][cut]["SM"]["per event"]["difference"] or 0.0))
            for w in ("R2a", "R2b")
        ]
        # one world may have lost a catalogue: "not found in 95 tried" is the same word as in 96
        alike = len({t.split(" in ")[0] if t.startswith("not found") else t for t in words}) == 1
        real = self.exposures[world]["C2"]["within a factor 2"]
        row = {
            "words": words,
            "signs of what the fault adds": signs,
            "exposure within a factor 2": real,
            "allowed": bool(alike and has_word(words[0]) and signs[0] == signs[1] and real),
        }
        if not row["allowed"]:
            row["instead"] = UNREALISTIC
        return row

    def blocked(self, world: str, key: str) -> Row | None:
        """For a world of missing aftershocks, why its sentence may not be said."""
        if world not in MISSING:
            return None
        rule = self.missing_rule(world, key)
        return None if rule["allowed"] else rule

    def _own(self, worlds: list[str]) -> bool:
        return bool(worlds) and set(worlds) <= set(OWN_MAKING)

    def _say(self, rule: str, text: str, numbers: Row, *, headline: bool = False) -> Row:
        if headline and self.check["fails"]:
            text = f"{self.opening()} {text}"
        return {"rule": rule, "headline": headline, "text": text, "numbers": numbers}

    def opening(self) -> str:
        return (
            "Our version of the procedure or of the worlds is not the authors': "
            f"{'; '.join(self.check['differs'])}."
        )

    def _instead(self, rule: str, world: str, key: str, why: Row) -> Row:
        text = f"Missing aftershocks ({world}, {FIGURES[key].name}): {why['instead']}."
        return self._say(rule, text, {"world": world, "figure": key, **why})

    def caution(self) -> str:
        """What this many catalogues can tell apart (amendment 2 replaces the plan's fixed line)."""
        n = max(self.size(w, "C0")["of"] for w in self.nulls)
        seldom = [k for k in range(n + 1) if word(k, n) in ("rare", f"not found in {n} tried")]
        most = max(seldom) if seldom else -1
        one, four = (float(stats.binom.cdf(most, n, p)) for p in (0.01, 0.04))
        return (
            f' With {n} catalogues a true share of 1 % is called "rare" or "not found" with '
            f"probability {one:.2f} and a true share of 4 % with probability {four:.2f}; the "
            "authors' own nulls put figures near 8 nats at about 1 %."
        )

    # ---- the outcomes, in the plan's order
    def none_reached(self) -> list[Row]:
        def most(pairs: list[tuple[str, str]]) -> tuple[str, str]:
            return max(pairs, key=lambda p: (self.size(*p)["share"], self.size(*p)["high"]))

        pairs = self.pairs
        top = most([p for p in pairs if self.mute.get(p[0]) is None] or pairs)
        row = self.size(*top)
        faults = "; ".join(f"{w}: {NAMES[w]}" for w in self.nulls)
        text = (
            "Independent magnitudes did not give a gain of the published size more than rarely in "
            "any world tried, before or after the authors' cuts. The most was "
            f"{_of(row)} in {top[0]} for the figure {FIGURES[top[1]].name}, upper limit "
            f"{row['high']:.3f}. The worlds, as we built them: {faults}."
        )
        for w, k in pairs:
            if self.size(w, k)["word"] == "rare":
                text += (
                    f" {NAMES[w]} ({w}) gave the figure {FIGURES[k].name} in {_of(self.size(w, k))}"
                    ", no more often than the authors' own nulls suggest."
                )
        for w in NULLS:
            if self.mute.get(w) is None:
                continue
            text += f" {w}: {self.mute[w]}"
            if w in self.figures:
                own = most([p for p in pairs if p[0] == w])
                text += f"; its most was {_of(self.size(*own))} for the figure "
                text += FIGURES[own[1]].name
            text += "."
        idle = [f"{w} {k}" for w in self.nulls for k in CAPS if self.idle(w, k)]
        if idle:
            text += f" Cap idle, so not compared: {', '.join(idle)}."
        silent = [f"{w} {k}" for w, k in pairs if not has_word(self.size(w, k)["word"])]
        numbers = {"world": top[0], "figure": top[1], **row, "pairs looked at": len(pairs),
                   "pairs without a word": silent, "cap idle": idle}  # fmt: skip
        return [self._say("no world reached", text + self.caution(), numbers, headline=True)]

    def primary_reached(self, where: list[str]) -> list[Row]:
        out, own = [], self._own(where)
        for w in where:
            why = self.blocked(w, "C0")
            if why is not None:
                out.append(self._instead("a null world reaches the primary", w, "C0", why))
                continue
            size, result = self.size(w, "C0"), self.result(w, "C0")
            text = (
                f"A catalogue with independent magnitudes and {NAMES[w]} ({w}) gives a gain of the "
                f"published size this often, {_of(size)} ({_limits(size)}), and the published "
                "result, with its contrast and its losses when the corner is moved, this often, "
                f"{_of(result)} ({_limits(result)})"
            )
            text += f", {OWN_CLAUSE}. {JOINT}" if own else f". {JOINT}"
            numbers = {"world": w, "figure": "C0", "size": size, "result": result}
            out.append(
                self._say("a null world reaches the primary", text, numbers, headline=not own)
            )
        return out

    def planted_beside(self, world: str) -> str:
        """The world with the law planted at its published size that goes with a null world."""
        beside = {"R1": "PR39", "R2a": "PR39a", "R2b": "PR39b", "R5": "PR39b"}
        return beside.get(world, "PA39")

    def after_a_cut(self) -> list[Row]:
        out: list[Row] = []
        rule = "a figure after a cut is reached"
        pairs = len(self.pairs)
        for key in ("C1", "C2", "C3a", "C3b"):
            where = self.having(key, "reached")
            cap = key in CAPS
            if cap:  # the word is used only where both caps have it
                where = [w for w in where if w in self.having("C3b", "reached")
                         and w in self.having("C3a", "reached")]  # fmt: skip
            own = self._own(where)
            for w in where:
                why = self.blocked(w, key)
                if why is not None:
                    out.append(self._instead(rule, w, key, why))
                    continue
                size, result, name = self.size(w, key), self.result(w, key), self.planted_beside(w)
                law = self.figures.get(name)
                text = (
                    "The primary gain is larger than what independent magnitudes gave. The "
                    f"{FIGURES[key].total:.2f} nats left after the cut ({FIGURES[key].name}"
                    f"{': ' + CAP_CLAUSE if cap else ''}) is not clearly so: {NAMES[w]} ({w}) gave "
                    f"a gain of that size in {_of(size)} ({_limits(size)}), and the published "
                    f"result, contrast included, in {_of(result)} ({_limits(result)})"
                )
                numbers: Row = {"world": w, "figure": key, "size": size, "result": result,
                                "pairs looked at": pairs}  # fmt: skip
                if law is None:
                    text += f"; {name}, the world with the law planted, was not run"
                elif self.mute.get(name) is not None:
                    text += f"; {name}, the world with the law planted: {self.mute[name]}"
                else:
                    least = law[key]["total"]["a gain of that size"]
                    most = law[key]["total"]["at most that gain"]
                    text += (
                        f"; a world with the law planted at its published size ({name}) gave at "
                        f"least that figure in {_of(least)} and at most in {_of(most)}"
                        f"{' (cap idle there)' if self.idle(name, key) else ''}"
                    )
                    numbers["planted"] = {"world": name, "at least": least, "at most": most}
                text += f", {OWN_CLAUSE}." if own else "."
                text += f" World-and-figure pairs looked at: {pairs}.{self.caution()} {JOINT}"
                out.append(self._say(rule, text, numbers, headline=not own))
        return out

    def no_sentence(self, reached: dict[str, list[str]], outcome: list[Row]) -> list[Row]:
        """A figure reached that no sentence of the plan covers: that is said, with the numbers."""
        out, rule = [], "reached, and the plan has no sentence"
        said = {(s["numbers"]["world"], s["numbers"]["figure"]) for s in outcome}
        for key, where in reached.items():
            for w in where:
                if (w, key) in said:
                    continue
                why = self.blocked(w, key)
                if why is not None:
                    out.append(self._instead(rule, w, key, why))
                    continue
                size, result, figure = self.size(w, key), self.result(w, key), FIGURES[key]
                text = (
                    f"{NAMES[w]} ({w}) gave a gain of the published size for the figure "
                    f"{figure.name} ({figure.total:.2f} nats) in {_of(size)} ({_limits(size)}), "
                    f"and the published result in {_of(result)} ({_limits(result)})"
                )
                numbers = {"world": w, "figure": key, "size": size, "result": result}
                if key in CAPS:
                    other = CAPS[1 - CAPS.index(key)]
                    numbers["the other cap"] = self.size(w, other)
                    text += f"; for the figure {FIGURES[other].name}: {self.size(w, other)['word']}"
                text += f", {OWN_CLAUSE}" if self._own(where) else ""
                out.append(self._say(rule, f"{text}. The plan has no sentence for this. {JOINT}",
                                     numbers))  # fmt: skip
        return out

    def in_between(self) -> list[Row]:
        out = []
        for w in self.nulls:
            for key, figure in FIGURES.items():
                row = self.size(w, key)
                if row["word"] == "in between":
                    text = (
                        f"{w}, {figure.name} ({figure.total:.2f} nats): {_of(row)}, {_limits(row)}."
                    )
                    numbers = {
                        "world": w,
                        "figure": key,
                        "size": row,
                        "result": self.result(w, key),
                    }
                    out.append(self._say("in between", text, numbers))
        return out

    def faults(self) -> list[Row]:
        tests = [(w, c) for w in self.adds for c in ("C0", AIMED.get(w, "C0"))]
        tests = list(dict.fromkeys(tests))
        out = []
        for w, cut in tests:
            row = self.adds[w][cut]["SM"]["per event"]
            if not row["above zero by three errors"]:
                continue
            silent = self.silent("what a fault adds", w, FAULTS[w])
            if silent is not None:
                out.append(silent)
                continue
            why = self.blocked(w, cut)
            if why is not None:
                out.append(self._instead("what a fault adds", w, cut, why))
                continue
            figure = FIGURES[cut]
            part = row["difference"] * figure.targets / figure.total
            text = (
                f"{NAMES[w]} ({w}) adds {row['difference']:.6f} nats an event to the gain "
                f"(standard error {row['se']:.6f}), {part:.3f} of the published one "
                f"({figure.name}); one of {len(tests)} such tests."
            )
            numbers = {"world": w, "cut": cut, **row, "share of the published": part,
                       "tests": len(tests)}  # fmt: skip
            out.append(self._say("what a fault adds", text, numbers))
        return out

    def normal_tests(self) -> list[Row]:
        out = []
        for w, complete in FAULTS.items():
            if w not in self.claimed:
                continue
            for window, key in (("whole span", "C0"), ("forward window", "forward")):
                row = self.claimed[w]["C0"][f"normal test, {window}"]
                if not row.get("more often, beyond both limits"):
                    continue
                silent = self.silent("the normal test", w, complete)
                if silent is not None:
                    out.append(silent)
                    continue
                why = self.blocked(w, key)
                if why is not None:
                    out.append(self._instead("the normal test", w, key, why))
                    continue
                text = (
                    f"The published error, used as a 5 % test over the {window}, fires in "
                    f"{_of(row)} of {w} ({NAMES[w]}), against {_of(row['complete world'])} where "
                    "nothing is wrong."
                )
                out.append(
                    self._say("the normal test", text, {"world": w, "window": window, **row})
                )
        return out

    def planted_worlds(self) -> list[Row]:
        out = []
        for w in PUBLISHED_SIZE:
            if w not in self.planted or "found" not in self.planted[w]["C0"]:
                continue
            silent = self.silent("planted worlds", w, MATCHED[w])
            if silent is not None:
                out.append(silent)
                continue
            row, reached = self.planted[w], self.size(w, "C0")
            mean = self.gains[w]["C0"]["SM"]["total"]["mean"]
            kept = {c: row[c]["of those found under C0, kept"] for c in null.CUTS[1:]}
            ratio = FIGURES["C0"].total / mean if mean > 0.0 else None
            said = "without a ratio to" if ratio is None else f"{ratio:.2f} times"
            text = (
                "Where the law holds at its published size, a study of the published size finds it "
                f"in {_of(row['C0']['found'])} (above 95 % of matched nulls; {w} against "
                f"{row['matched null']}), and of those "
                + ", ".join(
                    f"{FIGURES[c].name} "
                    + ("has a cap idle here" if self.idle(w, c) else f"keeps {_of(v)}")
                    for c, v in kept.items()
                )
                + f". The published gain is reached there in {_of(reached)}; the realised 24.84 is "
                f"{said} what that world gives on average."
            )
            numbers = {"world": w, "found": row["C0"]["found"], "kept": kept, "reached": reached,
                       "mean gain": mean, "ratio": ratio}  # fmt: skip
            out.append(self._say("planted worlds", text, numbers))
        return out

    def parents(self) -> list[Row]:
        out = []
        for w in ("PA39", "PA74"):
            row = self.arms.get(w, {})
            if "T less O" not in row:
                continue
            if self.mute.get(w) == NO_WORD_FAILED:  # no arm here uses a fitted constant
                out.append(self._say("arms", f"{w}: {NO_WORD_FAILED}.", {"world": w}))
                continue
            true, lost = row["T"]["SM"]["total"]["mean"], row["T less O"]
            if not true > 0.0:
                continue
            part = lost["difference"] / true
            text = f"Not knowing the parents costs {part:.3f} of a real gain ({w})."
            out.append(self._say("arms", text, {"world": w, "gain with the true tree": true,
                                                "lost": lost, "share": part}))  # fmt: skip
        return out

    def all(self) -> Row:
        reached = {k: self.having(k, "reached") for k in FIGURES}
        outcome: list[Row] = []
        if not self.nulls:
            name = "no null world was run"
        elif not any(reached.values()):
            name, outcome = "no world reached", self.none_reached()
        elif reached["C0"]:
            name = "a null world reaches the primary"
            outcome = self.primary_reached(reached["C0"])
        else:
            outcome, name = self.after_a_cut(), "a figure after a cut is reached"
            if not outcome:
                name = "reached in a way the plan has no sentence for"
        outcome = [*outcome, *self.no_sentence(reached, outcome)]
        rules = {
            w: {k: self.missing_rule(w, k) for k in FIGURES} for w in MISSING if w in self.figures
        }
        return {
            "outcome": name,
            "reached": reached,
            "opening": self.opening() if self.check["fails"] else None,
            "sentences": [
                *outcome, *self.in_between(), *self.faults(), *self.normal_tests(),
                *self.planted_worlds(), *self.parents(),
            ],
            "missing aftershocks, the rule": rules,
            "not run": [w for w in WORLDS if w not in self.mute],
        }  # fmt: skip


def spoken(sentences: Row, found: Row, answer: Row) -> Row:
    """Section 9: with a failed mark only what failed is said; the rest is kept apart."""
    if not answer["verdict"].startswith("no"):
        return sentences
    said = [
        {"rule": "a mark fails", "headline": True, "text": f"{k} {what}.", "numbers": found[k]}
        for what, keys in (
            ("failed", answer["failed"]),
            ("is not complete", answer["not complete"]),
        )
        for k in keys
    ]  # fmt: skip
    return {"sentences": said, "by rule, before the marks are applied": sentences}


# ------------------------------------------------------------------------- all of it
DEFINITIONS = {
    "spread": "over catalogues; deviation with n - 1; percentiles by linear interpolation",
    "per event": "each catalogue's gain over its own number of eligible scored targets",
    "limits": "Clopper-Pearson, two-sided 90 %",
    "SM, SEP, S0": "two-branch over smooth; two-branch over separate; smooth over separate",
    "a gain of that size": "the gain is at or above the published one",
    "the published result": "and the contrast too, and for the primary both losses too",
    "per_catalogue": "in the second file: the columns the tables of each world read, floats to 6 "
    "decimals, c and d to 9; tables were made before rounding",
    "no word": "a world with more than 2 % of its judged catalogues failed, or with more than one "
    "occurrence fit in ten on an edge; a cap that removes under 0.5 % of targets by the median",
    "missing catalogues": "one that failed in a world is left out of that world alone",
}


def judge(
    work: Path, settings_file: Path, dev: Row, k1: Row, indices: Iterable[int] | None = None
) -> Row:
    worlds, settings, account = load(work, settings_file, indices)
    listed = worlds
    worlds = {k: w for k, w in listed.items() if w.n}
    figures, adds = compare_all(worlds), fault_adds(worlds)
    by_cut = {k: {c: gains(w, prefix(c)) for c in null.CUTS} for k, w in worlds.items()}
    exposures = {k: exposure(w) for k, w in worlds.items()}
    check, rules = authors_nulls(worlds), claimed(worlds)
    law, tree = planted(worlds), arms(worlds)
    found, spoken_for = marks(listed, settings, dev, k1), who_has_words(listed)
    answer = verdict(found, development=account["development"])
    silence = {k: v["no words"] for k, v in spoken_for.items()}
    speaker = Speaker(figures, exposures, adds, rules, law, by_cut, tree, check, silence)
    return {
        "synthetic": True,
        "what": "Synthetic catalogues only. No row of a real catalogue was read, fitted or scored.",
        "plan": "experiments/_magnitude-dependence-null/plan.md",
        "definitions": DEFINITIONS,
        "run": account,
        "failed_and_without_words": spoken_for,
        "published": {
            "source": "Sornette & Petrillo (2026), as plan.md section 2 prints it "
            "[preprint, single-study, contested]",
            "figures": PUBLISHED,
            "losses of the moved corner": SHIFT_LOSS,
            "losses of the moved corner, forward": SHIFT_LOSS_FORWARD,
            "the authors' nulls": [NULL_DETECTION, NULL_STATE],
        },
        "marks": found,
        "verdict": answer,
        "words": spoken(speaker.all(), found, answer),
        "gains": by_cut,
        "figures": figures,
        "forward": {
            k: gains(w, prefix("C0") + "forward.") | {"moved corner": forward_losses(w)}
            for k, w in worlds.items()
        },
        "authors_nulls": check,
        "exposure": exposures,
        "where_the_gain_sits": {k: where_it_sits(w) for k, w in worlds.items()},
        "claimed": rules,
        "printed_error": {
            "published components for each target": COMPONENTS[0] / COMPONENTS[1],
            **{k: {c: printed_error(w, c) for c in null.CUTS} for k, w in worlds.items()},
        },
        "fault_adds": adds,
        "planted": law,
        "contrast": {k: {c: contrasts(w, c) for c in null.CUTS} for k, w in worlds.items()},
        "arms": tree,
        "variants": variants(worlds),
        "power": {
            "simulated": {
                k: {"matched null": v["matched null"], **v["C0"]["found"]}
                for k, v in law.items()
                if "found" in v["C0"]
            },
            "extrapolation": {
                k: {"matched null": n, **extrapolate(worlds[k], worlds[n])}
                for k, n in MATCHED.items()
                if k in worlds and n in worlds
            },
            "printed scatter": printed_scatter(worlds),
        },
        "per_catalogue": table(listed),  # last: it holds what the tables above have read
    }


def write(result: Row, out: Path, catalogues_out: Path) -> None:
    """The tables, and beside them one gzip with the numbers of each catalogue.

    The same numbers always give the same bytes: sorted keys, no time and no file name inside.
    """
    text = json.dumps(
        result["per_catalogue"], allow_nan=False, separators=(",", ":"), sort_keys=True
    )
    buffer = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buffer, compresslevel=9, mtime=0) as packed:
        packed.write(text.encode())
    content = buffer.getvalue()
    named = {
        "file": catalogues_out.name, "sha256": sha256_hex(content), "bytes": len(content)
    }  # fmt: skip
    tables = json.dumps(result | {"per_catalogue": named}, indent=1, allow_nan=False) + "\n"
    for path, data in ((catalogues_out, content), (out, tables.encode())):
        partial = path.with_name(path.name + ".part")
        partial.write_bytes(data)
        partial.replace(path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("--work", "--settings", "--dev-marks", "--k1", "--out"):
        parser.add_argument(name, type=Path, required=True)
    parser.add_argument(
        "--catalogues-out", type=Path, help="default: OUT's name_catalogues.json.gz"
    )
    args = parser.parse_args(argv)
    beside = args.catalogues_out or args.out.with_name(f"{args.out.stem}_catalogues.json.gz")
    dev, k1 = (json.loads(p.read_text()) for p in (args.dev_marks, args.k1))
    result = judge(args.work, args.settings, dev, k1)
    files = {"judge": Path(__file__), "dev_marks": args.dev_marks, "k1": args.k1}
    result["run"]["sha256"] = {k: sha256_hex(p.read_bytes()) for k, p in files.items()}
    result["run"]["dev marks made with the same stamp"] = dev.get("stamp") == result["run"]["stamp"]
    write(result, args.out, beside)
    return 0


if __name__ == "__main__":
    sys.exit(main())

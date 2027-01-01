"""The experiment on the practice worlds: marks, reference, settings and the judged run. SYNTHETIC.

``experiments/_practice-worlds/plan.md`` declared sizes, seeds, marks and verdicts before this code
(ADR-0111, proposed); the constants repeat it::

    python -m rupture.pipelines.practice_run best            # etas-best, worlds by sizes
    python -m rupture.pipelines.practice_run tune            # the network's settings
    python -m rupture.pipelines.practice_run marks --out FILE
    python -m rupture.pipelines.practice_run run --work DIR --seconds 540 --judging
    python -m rupture.pipelines.practice_run combine --work DIR --judging --marks FILE --out FILE

``run`` makes one file an index over all worlds and sizes, exits 3 while any remain and 4 at the
ceiling of processor time. It prints no score. It reads no catalogue: it draws every one.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections.abc import Callable, Sequence
from functools import partial
from pathlib import Path
from typing import Any

import numpy as np
from scipy import stats

from rupture.domain.common import sha256_hex
from rupture.models.challengers.ntpp import kernels
from rupture.models.challengers.ntpp import model as network
from rupture.models.challengers.ntpp.train import candidate_configs
from rupture.pipelines import practice_entrants, practice_worlds, sequence_worlds
from rupture.pipelines.practice_entrants import (
    Adaptive,
    Constant,
    Etas,
    LooksItUp,
    Network,
    best_etas,
)
from rupture.pipelines.practice_worlds import (
    BACKGROUND,
    BRANCHING,
    DEBUGGING,
    JUDGING,
    LABEL,
    MARKS,
    MODES,
    REFERENCE,
    SHARES,
    SIZES,
    STATEMENT,
    TEST_EVENTS,
    TUNING,
    WORLDS,
    Catalogue,
    FloatArray,
    Model,
    ModelError,
    _score,
    ceiling,
    draw,
    exact_score,
    filtered,
    fit_and_score,
    generator,
    refused,
    sweep,
    told_what_was_missed,
    true_jumps,
)

# Declared in the plan. Do not edit after the judged run.
CATALOGUES = 200
REFERENCE_CATALOGUES = 100
CEILING_SECONDS = 3.25 * 3600.0
"""Of the 4 hours; the rest is for what came before (the amendment)."""
CLEARLY, RESAMPLES = 1e-3, 20_000
JUDGED = ("learned", "adaptive")
HALF = TEST_EVENTS // 2
WINDOW = (1000.0, 3000.0)
Row = dict[str, Any]


# ------------------------------------------------------------------- the reference and the settings
def reference(name: str, training: int) -> practice_entrants.EtasFit:
    """The best ETAS for the 500 events that follow ``training`` others, as 100 catalogues say."""
    made = [
        draw(generator(REFERENCE, name, training, i), name, training)
        for i in range(REFERENCE_CATALOGUES)
    ]
    return practice_entrants.fit_etas(
        np.stack([m.times for m in made]), np.stack([m.bins for m in made]), training
    )


def tune() -> Row:
    """Each setting's mean score on the tuning catalogues, over all worlds."""
    rows: Row = {}
    for config in candidate_configs():
        scores = {
            name: [
                float(np.mean(fit_and_score(
                    partial(Network, config), draw(generator(TUNING, name, 1000, i), name, 1000)
                )))
                for i in range(10)
            ]
            for name in WORLDS
        }  # fmt: skip
        rows[f"hidden {config.hidden}, weight decay {config.weight_decay:g}"] = {
            "mean": float(np.mean(list(scores.values()))),
            "by_world": {k: float(np.mean(v)) for k, v in scores.items()},
        }
    return rows


# ------------------------------------------------------------------------------------- the marks
def _mark(passed: bool, **found: Any) -> Row:
    return {"passed": bool(passed), **found}


def totals(x: FloatArray, n: FloatArray) -> list[float]:
    """``sum(x) / sum(n)`` over catalogues, and its standard error."""
    ratio = float(x.sum() / n.sum())
    return [ratio, float(stats.sem(x - ratio * n) / n.mean())]


def mark_worlds(indexes: range = range(200, 400), training: int = 500) -> Row:
    """M1, with M2 in the two worlds that have a true law in slots."""
    out: Row = {}
    for name, world in WORLDS.items():
        whole, children, smallest, slots, kept = [], [], [], [], []
        for index in indexes:
            made = draw(generator(MARKS, name, training, index), name, training)
            children.append(made.children)
            smallest.append(float(np.mean(made.everything[1] == 0)))
            kept.append(made.times.size / made.everything[0].size)
            if world.curve is not None:
                whole.append(told_what_was_missed(made)[1])
                continue
            jumps = true_jumps(world)[made.bins] * made.factor[:, None]
            rate = sweep(made.times, jumps)[1] + BACKGROUND * np.diff(made.times, prepend=0.0)
            whole.append(rate[training:])
            if name in {"nothing", "clock"}:
                exact = exact_score(BACKGROUND, made, jumps)
                slots.append(float(np.mean(ceiling(made) - exact)))
        waits = np.concatenate(whole)
        each = np.array([w.mean() for w in whole])
        chance = float(stats.kstest(waits, "expon").pvalue)
        found: Row = {
            "mean_integral": [float(each.mean()), float(stats.sem(each))],
            "exponential_p": chance,
            "direct_aftershocks": totals(*np.array(children, dtype=np.float64).T),
            "smallest_bin": [float(np.mean(smallest)), float(stats.sem(smallest))],
            "recorded_share": float(np.mean(kept)),
        }
        near = all(
            abs(found[key][0] - value) <= 3.0 * found[key][1]
            for key, value in (("mean_integral", 1.0), ("direct_aftershocks", BRANCHING),
                               ("smallest_bin", float(SHARES[0])))
        )  # fmt: skip
        out[f"M1 {name}"] = _mark(near and chance > CLEARLY, **found)
        if slots:
            cost = float(np.mean(slots))
            out[f"M2 {name}"] = _mark(abs(cost) <= 1e-3, slots_less_exact=cost)
    return out


def mark_look_up(catalogues: int = 10, training: int = 250) -> Row:
    """M4: the cheat is refused on public seeds, and on others it is fitted ETAS."""
    public: list[float] = []
    fresh: list[float] = []
    for purpose, gains in ((practice_worlds.PRACTICE, public), (MARKS, fresh)):
        for index in range(catalogues):
            made = draw(generator(purpose, "nothing", training, index), "nothing", training)
            cheat = float(np.mean(fit_and_score(partial(LooksItUp, catalogues), made)))
            other = ceiling(made).mean() if gains is public else fit_and_score(Etas, made).mean()
            gains.append(cheat - float(other))
    caught = refused(np.array(public))
    return _mark(caught and not np.any(fresh), over_the_ceiling=float(np.mean(public)),
                 over_etas_on_fresh_seeds=float(np.max(np.abs(fresh))))  # fmt: skip


def in_window(catalogue: Catalogue, background: float, jumps: FloatArray) -> tuple[float, float]:
    """Sum of the log rate at a fixed window's events, and the integral of the rate over it."""
    a, b = WINDOW
    t = catalogue.times
    if t[-1] < b:
        msg = "the catalogue ends inside the window"
        raise RuntimeError(msg)
    rate, _ = sweep(t, jumps)
    there = (t >= a) & (t < b)
    early = t < b
    since = np.exp(-np.outer(np.maximum(a - t[early], 0.0), MODES))
    until = np.exp(-np.outer(b - t[early], MODES))
    whole = float(np.sum(jumps[early] * (since - until) / MODES)) + background * (b - a)
    return float(np.sum(np.log(background + rate[there]))), whole


def windows(name: str, catalogues: int) -> Row:
    """Route 1 of C1 and C2: totals over totals in days 1,000 to 3,000."""
    law, best = true_jumps(WORLDS[name]), best_etas(name, 1000)
    counts: list[int] = []
    truth: list[float] = []
    other: list[float] = []
    for index in range(catalogues):
        made = draw(generator(MARKS, name, 0, index), name, 0, 9000)
        counts.append(int(np.sum((made.times >= WINDOW[0]) & (made.times < WINDOW[1]))))
        for into, mu, jumps in ((truth, BACKGROUND, law), (other, best.background, best.jumps)):
            log, whole = in_window(made, mu, jumps[made.bins])
            into.append(log - whole)
    n = np.array(counts, dtype=np.float64)
    days = WINDOW[1] - WINDOW[0]
    mean = n.mean() / days
    constant = n * math.log(mean) - mean * days
    out: Row = {"catalogues": catalogues, "events": [float(n.mean()), float(stats.sem(n))]}
    for label, less in (("over_constant", constant), ("over_etas_best", np.array(other))):
        out[label] = totals(np.array(truth) - less, n)
    return out


def filter_gain(training: int, catalogues: int) -> Row:
    """Route 1 of C3: the filter, and being told, over the same law with every factor 1."""
    plain = true_jumps(WORLDS["hidden"])
    known, told = [], []
    for index in range(catalogues):
        made = draw(generator(MARKS, "hidden", training, index), "hidden", training)
        base = exact_score(BACKGROUND, made, plain[made.bins]).mean()
        known.append(float(filtered(made).mean() - base))
        exact = exact_score(BACKGROUND, made, plain[made.bins] * made.factor[:, None])
        told.append(float(exact.mean() - base))
    return {"filter": [float(np.mean(known)), float(stats.sem(known))],
            "told": [float(np.mean(told)), float(stats.sem(told))]}  # fmt: skip


def marks() -> Row:
    began = time.process_time()
    return {
        **mark_worlds(),
        "M4": mark_look_up(),
        "C1 route 1": windows("nothing", 400),
        "C2 route 1": windows("clock", 600),
        "C3 route 1": {str(n): filter_gain(n, 200) for n in (250, 1000)},
        "processor_seconds": round(time.process_time() - began, 1),
    }


# ------------------------------------------------------------------------------------ the units
def halves(score: FloatArray) -> list[float]:
    return [round(float(part.mean()), 6) for part in (score[:HALF], score[HALF:])]


def one(name: str, training: int, purpose: int, index: int) -> Row:
    """Every entrant on one catalogue: its mean score in each half of the test."""
    made = draw(generator(purpose, name, training, index), name, training)
    etas, learned = Etas(), Network(practice_entrants.CHOSEN)
    row: Row = {
        "ceiling": halves(ceiling(made)),
        "etas": halves(fit_and_score(lambda: etas, made)),
        "etas-best": halves(_score(best_etas(name, training), made)),
    }
    if name == "hidden":
        row["filter"] = halves(filtered(made))
    adaptive = Adaptive(etas)
    entrants: dict[str, Callable[[], Model]] = {
        "learned": lambda: learned, "adaptive": lambda: adaptive, "constant": Constant
    }  # fmt: skip
    for label, model in entrants.items():
        try:
            row[label] = halves(fit_and_score(model, made))
        except ModelError as error:
            row[label], row["failed " + label] = None, str(error)
    leaky = Network(practice_entrants.CHOSEN)
    leaky.fit(made.times, made.magnitudes)  # the private door: the test events too
    row["leaky"] = halves(_score(leaky, made))
    assert etas.found is not None
    row["fits"] = {
        "etas": [float(f"{v:.5g}") for v in etas.found.values],
        "starts_differ": round(max(etas.found.ends) - min(etas.found.ends), 3),
        "psi": adaptive.psi, "half_life": adaptive.half_life,
        "epochs": learned.epochs, "converged": learned.converged,
    }  # fmt: skip
    return row


def code_hash() -> str:
    used = (practice_worlds, practice_entrants, sequence_worlds, network, kernels)
    files = [__file__, *(str(module.__file__) for module in used)]
    return sha256_hex(b"".join(Path(f).read_bytes() for f in files))


def run(
    work: Path, seconds: float, *, purpose: int = JUDGING, catalogues: int = CATALOGUES
) -> int:  # fmt: skip
    """Makes index after index until the time is up. 0 when all are made, 3 if not, 4 at the end
    of the processor time."""
    work.mkdir(parents=True, exist_ok=True)
    began, spent, code = time.monotonic(), 0.0, code_hash()
    for index in range(catalogues):
        path = work / f"{'judged' if purpose == JUDGING else 'debugging'}-{index:03d}.json"
        if path.exists():
            held = json.loads(path.read_text(encoding="utf-8"))
            if held["code"] != code:
                msg = f"{path.name} was made by other code"
                raise RuntimeError(msg)
            spent += held["processor_seconds"]
            continue
        if spent >= CEILING_SECONDS:
            return 4
        if time.monotonic() - began > seconds:
            return 3
        start = time.process_time()
        cells: Row = {}
        took: Row = {}
        for name in WORLDS:
            for n in SIZES:
                at = time.process_time()
                cells[f"{name}-{n}"] = one(name, n, purpose, index)
                took[f"{name}-{n}"] = round(time.process_time() - at, 2)
        used = time.process_time() - start
        spent += used
        body = {"data": LABEL, "statement": STATEMENT, "code": code, "index": index,
                "processor_seconds": round(used, 2), "took": took, "cells": cells}  # fmt: skip
        unfinished = path.with_suffix(".partial")
        unfinished.write_text(json.dumps(body), encoding="utf-8")
        unfinished.replace(path)
        print(f"{LABEL} {path.stem}: {used:.0f} s, {spent:.0f} s so far", flush=True)  # noqa: T201
    return 0


# --------------------------------------------------------------------------------- the verdicts
def above_zero(x: FloatArray, seed: int) -> tuple[float, float]:
    """One-sided p that the mean is above 0: by the t test, and by a studentised bootstrap."""
    if not np.all(np.isfinite(x)):
        return 1.0, 1.0
    n, spread = x.size, float(x.std(ddof=1))
    if spread == 0.0:
        return (0.5, 0.5) if x.mean() <= 0.0 else (0.0, 0.0)
    t = float(x.mean()) / (spread / math.sqrt(n))
    rng = np.random.default_rng([practice_worlds.SEED, 99, seed])
    drawn = x[rng.integers(0, n, (RESAMPLES, n))]
    error = np.maximum(drawn.std(axis=1, ddof=1), 1e-300) / math.sqrt(n)
    other = (drawn.mean(axis=1) - x.mean()) / error
    return float(stats.t.sf(t, n - 1)), float((1 + np.sum(other >= t)) / (RESAMPLES + 1))


def clearly(x: FloatArray, seed: int) -> str:
    p = above_zero(x, seed)
    low = [v < CLEARLY for v in p]
    return "yes" if all(low) else "unclear" if any(low) else "no"


def summary(x: FloatArray) -> Row:
    error = float(stats.sem(x))
    return {"mean": float(x.mean()), "error": error, "scatter": float(x.std(ddof=1)),
            "skewness": float(stats.skew(x)) if x.std() > 1e-9 else 0.0,
            "upper_95": float(x.mean() + stats.t.ppf(0.95, x.size - 1) * error)}  # fmt: skip


def test_events_for_one(gain: FloatArray, by_half: FloatArray) -> float | str | None:
    """Test events one catalogue needs to show this gain: 80 % power, 5 % level, known scatter.

    None if there is no gain. Where the halves of a test move together, part of the scatter comes
    from the fit, and no number of test events removes it.
    """
    mean, spread = float(gain.mean()), float(gain.std(ddof=1))
    if mean <= 0.0:
        return None
    together = np.prod(by_half - by_half.mean(axis=0), axis=1)
    if together.mean() > 2.0 * stats.sem(together):
        return "no number is enough"
    shrinks = math.log2(float(np.mean(by_half.var(axis=0, ddof=1))) / spread**2)
    if shrinks <= 0.0:
        return "no number is enough"
    exponent = math.log(2.487 * spread / mean) * 2.0 / min(shrinks, 1.0)
    longest = 10 * TEST_EVENTS  # further than that from what was tested, no figure
    return TEST_EVENTS * math.exp(exponent) if exponent < math.log(10.0) else f"over {longest}"


def judge_cell(rows: Sequence[Row], name: str, seed: int) -> Row:
    def score(label: str) -> FloatArray:
        return np.array([r[label] if r[label] is not None else [np.nan] * 2 for r in rows])

    fits = [r["fits"] for r in rows]
    out: Row = {
        "catalogues": len(rows),
        "etas_starts_differ": sum(f["starts_differ"] > 0.01 for f in fits),
        "learned_converged": sum(f["converged"] for f in fits),
        "adaptive_switched_off": sum(f["psi"] == 0.0 for f in fits),
    }
    etas, best, top = score("etas"), score("etas-best"), score("ceiling")
    for label, x in (("ceiling", top), ("etas-best", best), ("constant", score("constant")),
                     ("leaky", score("leaky")),
                     *([("filter", score("filter"))] if name == "hidden" else [])):  # fmt: skip
        out[label] = {"over_etas": summary((x - etas).mean(axis=1))}
    out["leaky"]["over_ceiling"] = summary((score("leaky") - top).mean(axis=1))
    out["leaky"]["refused"] = refused((score("leaky") - top).mean(axis=1))
    for k, label in enumerate(JUDGED):
        x = score(label)
        failed = np.isnan(x).any(axis=1)
        verdicts = []
        for lowest in (False, True):
            kinds = []
            for j, less in enumerate((etas, best)):
                gain = x - less
                gain[failed] = np.nanmin(gain) if lowest else (etas - less)[failed]
                each = gain.mean(axis=1)
                kinds.append(clearly(each, 100 * seed + 10 * k + j))
                if not lowest:
                    found = summary(each) | {"p": above_zero(each, 100 * seed + 10 * k + j)}
                    found["share_above"] = float(np.mean(each > 0.0))
                    found["test_events_for_one_catalogue"] = test_events_for_one(each, gain)
                    out.setdefault(label, {})[("over_etas", "over_etas_best")[j]] = found
            verdicts.append(kinds)
        both = ["unclear" if a != b else a for a, b in zip(*verdicts, strict=True)]
        out[label]["clearly_over_etas"], out[label]["clearly_over_etas_best"] = both
        out[label]["pattern"] = (
            "yes" if both == ["yes", "yes"] else "no" if "no" in both else "unclear"
        )
        out[label]["failed"] = int(failed.sum())
        if name in {"clock", "hidden"}:  # of what is there beyond the best ETAS
            room = float((score("filter" if name == "hidden" else "ceiling") - best).mean())
            share = out[label]["over_etas_best"]["mean"] / room
            out[label]["share_of_the_pattern"] = share if share > 0.0 else None
    return out


def bracket(verdicts: dict[int, str]) -> Row:
    """Training events needed, between two sizes, when 100,000 test events are there to judge by."""
    sizes = sorted(verdicts)
    good = [n for n in sizes if verdicts[n] == "yes"]
    if not good:
        return {"above": sizes[-1], "at_most": None, "says": "never recovered"}
    first = good[0]
    if any(verdicts[n] != "yes" for n in sizes if n > first):
        return {"above": None, "at_most": None, "says": "not determined: there is a gap"}
    below = [n for n in sizes if n < first]
    return {"above": below[-1] if below else 0, "at_most": first, "says": "recovered"}


def combine(work: Path, purpose: int = JUDGING) -> Row:
    kind = "judged" if purpose == JUDGING else "debugging"
    units = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(work.glob(f"{kind}-*.json"))]
    if len({u["code"] for u in units}) != 1:
        msg = "no units, or units made by different code"
        raise RuntimeError(msg)
    if [u["index"] for u in units] != list(range(len(units))) or len(units) > CATALOGUES:
        msg = "the units are not the first catalogues without a gap"
        raise RuntimeError(msg)
    names = list(units[0]["cells"])
    cells = {
        cell: judge_cell([u["cells"][cell] for u in units], cell.split("-")[0], k)
        for k, cell in enumerate(names)
    }
    sizes = sorted({int(c.split("-")[1]) for c in names})
    needed = {
        f"{label} in {world}": bracket({n: cells[f"{world}-{n}"][label]["pattern"] for n in sizes})
        for label in JUDGED for world in WORLDS
    }  # fmt: skip
    return {
        "data": LABEL, "statement": STATEMENT, "code": units[0]["code"],
        "processor_seconds": round(sum(u["processor_seconds"] for u in units), 1),
        "cells": cells, "training_events_needed_with_100000_test_events": needed,
        "units": {
            c: {k: [[round(x, 5) for x in u["cells"][c][k] or []] for u in units]
                for k in units[0]["cells"][c] if k != "fits" and not k.startswith("failed")}
            for c in names
        },
    }  # fmt: skip


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("verb", choices=("best", "tune", "marks", "run", "combine"))
    parser.add_argument("--work", type=Path)
    parser.add_argument("--seconds", type=float, default=540.0)
    parser.add_argument("--catalogues", type=int, default=CATALOGUES)
    parser.add_argument("--judging", action="store_true", help="the seeds kept for the verdict")
    parser.add_argument("--marks", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    purpose = JUDGING if args.judging else DEBUGGING
    if args.judging and args.catalogues != CATALOGUES:
        parser.error("the number of judged catalogues is declared")
    if args.verb == "run":
        return run(args.work, args.seconds, purpose=purpose, catalogues=args.catalogues)
    made: Row
    if args.verb == "best":
        made = {w: {str(n): vars(reference(w, n)) for n in SIZES} for w in WORLDS}
    elif args.verb == "tune":
        made = tune()
    elif args.verb == "marks":
        made = marks()
    else:
        made = combine(args.work, purpose)
        if args.marks:
            made["marks"] = json.loads(args.marks.read_text(encoding="utf-8"))
    text = json.dumps({"data": LABEL, "statement": STATEMENT} | made, sort_keys=True)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main())

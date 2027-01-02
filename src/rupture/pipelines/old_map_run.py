"""The experiment on the old map: rehearsal, judged run and verdicts. SYNTHETIC.

``experiments/_old-map-aftershocks/plan.md`` declared sizes, seeds, marks and verdicts before this
code, and ``amendment.md`` beside it the sizes that ran (ADR-0121, proposed)::

    python -m rupture.pipelines.old_map_run forecast --work DIR --seconds 540 --judging
    python -m rupture.pipelines.old_map_run test --work DIR --seconds 540 --judging
    python -m rupture.pipelines.old_map_run combine --work DIR --judging --out FILE

The first two add one line to a file for each catalogue, print no score, and exit 3 while any
catalogue remains. Without ``--judging`` they draw rehearsal seeds. Nothing here reads a catalogue.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy import stats

from rupture.pipelines.old_map_models import (
    MODELS,
    TRUE_MIX,
    Numbers,
    Past,
    fit_all,
    fit_map,
    score,
    score_truth,
)
from rupture.pipelines.old_map_tests import (
    ERRORS,
    FITTED,
    GAIN,
    LEVEL,
    Terms,
    case_terms,
    circle_test,
    find_cases,
    kept_places,
    mirror_test,
    pull_test,
)
from rupture.pipelines.old_map_worlds import (
    GROWTH,
    JUDGING_A,
    JUDGING_B,
    LABEL,
    NULL_WORLDS,
    STATEMENT,
    TAIL,
    TUNING,
    WORLDS,
    ZONE,
    Catalogue,
    World,
    draw,
    generator,
)
from rupture.pipelines.practice_worlds import ALPHA, BRANCHING, DELAY, POWER

FloatArray = npt.NDArray[np.float64]

# Declared in the plan and its amendment. Do not edit after the judged run.
TEST_EVENTS = 400
SIZES = (400, 800, 1600)
FORECAST_CATALOGUES = 25
FORECAST_WORLDS = ("round", "middling", "lot", "stretched", "blurred", "leaning", "nodes",
                   "outdated", "loaded")  # fmt: skip
TEST_SIZES = (1200, 2400)
TEST_CATALOGUES = 200
TEST_WORLDS = (*NULL_WORLDS, "middling", "lot", "middling-leaning")
OTHER_ERRORS = (2.0, 5.0, 10.0)
"""Smallest distances, in stated errors, at which ``circle`` is described."""
TESTS = ("circle", "mirror", "mirror-pull")
CLEARLY, MATTERS, LITTLE_LOSS = 1e-3, 0.05, 0.01
FALSE_YES, POWER_WANTED = 0.05, 0.8
RIVALS = ("round", "map", "stretch")
NO_LOSS_WORLDS = ("stretched", "outdated", "nodes", "round", "blurred", "leaning")
TRAPS = ("round", "blurred", "leaning", "nodes")
AMENDMENT = "experiments/_old-map-aftershocks/amendment.md"
LEAST_FREE = 5e9


def truth_numbers(world: World) -> Numbers:
    return Numbers(world.background, TRUE_MIX, BRANCHING, ALPHA, DELAY, POWER, ZONE, GROWTH, TAIL)


def _rounded(a: FloatArray) -> list[float]:
    return [round(float(v), 5) for v in a]


# ------------------------------------------------------------------------------- one catalogue
def forecast_unit(purpose: int, world: str, size: int, index: int) -> dict[str, Any]:
    """Mean WHEN and WHERE of the test events for every model, and for the true law."""
    made = draw(generator(purpose, world, size, index), world, size + TEST_EVENTS, size)
    past = Past.of(made)
    fits = fit_all(past.first(size))
    out: dict[str, Any] = {
        name: _rounded(rows.mean(axis=0)) for name, rows in score(past, fits, size).items()
    }
    if made.world.exact:
        rows = score_truth(made, truth_numbers(made.world), size)
        out["truth"], out["told-round"] = (
            _rounded(rows[:, :2].mean(0)),
            _rounded(rows[:, 2:3].mean(0)),
        )
    out["follows"] = round(fits.laws["oldmap"].extra, 4)
    line = fits.laws["stretch"]
    out["line"] = [round(line.extra, 4), line.spacing, line.near]
    return out


def _tests(terms: Terms, stated: float, made: Catalogue) -> dict[str, Any]:
    opener, event = terms.cases[:, 0], terms.cases[:, 1]
    parent = made.hidden.parent[event]
    n = max(1, event.size)
    found = {"circle": circle_test(terms), "mirror": mirror_test(terms, stated),
             "mirror-pull": pull_test(terms, stated)}  # fmt: skip
    out: dict[str, Any] = {k: {a: round(b, 5) for a, b in v.items()} for k, v in found.items()}
    out["direct"] = round(float((parent == opener).sum()) / n, 4)
    out["background"] = round(float((parent < 0).sum()) / n, 4)
    return out


def test_unit(purpose: int, world: str, size: int, index: int) -> dict[str, Any]:
    """The three tests on one catalogue, and on the same catalogue stopped earlier."""
    made = draw(generator(purpose, world, size, index), world, size)
    past = Past.of(made, kept_places(made.x, made.y))
    loss, z = fit_map(past.first(FITTED))
    stated = made.world.stated
    cases = [find_cases(past, stated, e) for e in (ERRORS, *OTHER_ERRORS)]
    terms = case_terms(past, loss.numbers(z), np.concatenate(cases))
    edge = np.cumsum([0, *(c.shape[0] for c in cases)])
    main = terms.some(slice(edge[0], edge[1]))
    out = {str(n): _tests(main.some(main.cases[:, 1] < n), stated, made) for n in TEST_SIZES}
    out["circle-at"] = {
        f"{e:g}": {a: round(b, 5) for a, b in
                   circle_test(terms.some(slice(edge[i + 1], edge[i + 2]))).items()}
        for i, e in enumerate(OTHER_ERRORS)
    }  # fmt: skip
    return out


# ------------------------------------------------------------------------------------ the run
def _committed(path: str) -> bool:
    """Whether a file is committed and unchanged, so that it came before the judged seeds."""
    git = shutil.which("git")
    if git is None:
        return False
    known = subprocess.run([git, "ls-files", "--error-unmatch", path], capture_output=True,
                           check=False)  # fmt: skip
    same = subprocess.run([git, "diff", "--quiet", "HEAD", "--", path], check=False)
    return known.returncode == 0 and same.returncode == 0


def _read(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    return {row["key"]: row for row in rows}


Unit = Callable[[int, str, int, int], dict[str, Any]]


def cells(what: str, catalogues: int | None = None) -> tuple[Unit, int, list[tuple[str, int, int]]]:
    """The function, the judging purpose, and every catalogue, index by index over all cells."""
    if what == "forecast":
        many = range(catalogues or FORECAST_CATALOGUES)
        return forecast_unit, JUDGING_B, [(w, n, i) for i in many for w in FORECAST_WORLDS
                                          for n in SIZES]  # fmt: skip
    many = range(catalogues or TEST_CATALOGUES)
    return test_unit, JUDGING_A, [(w, TEST_SIZES[-1], i) for i in many for w in TEST_WORLDS]


def run(what: str, work: Path, seconds: float, *, judging: bool, catalogues: int | None) -> int:
    unit, purpose, every = cells(what, catalogues)
    if judging and not _committed(AMENDMENT):
        sys.stderr.write(f"refused: {AMENDMENT} is not committed\n")
        return 2
    work.mkdir(parents=True, exist_ok=True)
    path = work / f"{what}-{'judged' if judging else 'rehearsal'}.jsonl"
    done, begun = _read(path), time.monotonic()
    for world, size, index in every:
        key = f"{world}/{size}/{index}"
        if key in done:
            continue
        if shutil.disk_usage(work).free < LEAST_FREE:
            sys.stderr.write("stopped: the disk is nearly full\n")
            return 3
        if time.monotonic() - begun > seconds:
            return 3
        start = time.process_time()
        row = {"key": key, **unit(purpose if judging else TUNING, world, size, index)}
        row["seconds"] = round(time.process_time() - start, 2)
        with path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(row) + "\n")
    return 0


# ------------------------------------------------------------------------------- the verdicts
def clearly_above(x: FloatArray, least: float = 0.0) -> bool:
    """One-sided, by a t-test and by a signed-rank test with Pratt's zeros, both."""
    y = x - least
    if y.size < 2 or float(np.ptp(y)) == 0.0:
        return False
    t = stats.ttest_1samp(y, 0.0, alternative="greater").pvalue
    rank = stats.wilcoxon(y, alternative="greater", zero_method="pratt", method="approx").pvalue
    return bool(max(t, rank) < CLEARLY)


def _interval(x: FloatArray) -> list[float]:
    half = stats.t.ppf(0.975, x.size - 1) * stats.sem(x)
    return [float(x.mean() - half), float(x.mean() + half)]


def judge_forecasts(rows: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Gains in WHERE, catalogue by catalogue, and what the plan calls them."""
    out: dict[str, Any] = {}
    for world in FORECAST_WORLDS:
        for size in SIZES:
            some = [r for k, r in rows.items() if k.startswith(f"{world}/{size}/")]
            if not some:
                continue
            where = {m: np.array([r[m][1] for r in some]) for m in MODELS}
            total = {m: np.array([sum(r[m]) for r in some]) for m in MODELS}
            cell: dict[str, Any] = {"catalogues": len(some), "gain": {}, "total": {}}
            for m in RIVALS:
                x = where["oldmap"] - where[m]
                cell["gain"][m] = {"mean": float(x.mean()), "interval": _interval(x),
                                   "ahead": int((x > 0.0).sum()), "above": clearly_above(x),
                                   "matters": clearly_above(x, MATTERS)}  # fmt: skip
                cell["total"][m] = float((total["oldmap"] - total[m]).mean())
            for a, b in (("stretch", "map"), ("stretch", "oldmap"), ("map", "round")):
                x = where[a] - where[b]
                cell[f"{a}-{b}"] = {"mean": float(x.mean()), "interval": _interval(x),
                                    "above": clearly_above(x)}  # fmt: skip
            if "truth" in some[0]:
                best = np.array([r["truth"][1] for r in some])
                flat = np.array([r["told-round"][0] for r in some])
                cell["truth-map"] = {"mean": float((best - where["map"]).mean())}
                cell["truth-told-round"] = {"mean": float((best - flat).mean()),
                                            "interval": _interval(best - flat)}  # fmt: skip
            cell["follows"] = float(np.mean([r["follows"] for r in some]))
            cell["line"] = float(np.mean([r["line"][0] for r in some]))
            gains = cell["gain"].values()
            if all(g["matters"] for g in gains):
                cell["verdict"] = "found"
            elif all(g["above"] for g in gains):
                cell["verdict"] = "there, but small"
            elif any(not g["above"] and g["interval"][1] < MATTERS for g in gains):
                cell["verdict"] = "not found"
            else:
                cell["verdict"] = "not settled"
            cell["loses little"] = cell["gain"]["map"]["interval"][0] > -LITTLE_LOSS
            cell["trap"] = world in TRAPS and cell["gain"]["map"]["above"]
            out[f"{world}/{size}"] = cell
    return out


def said_yes(row: dict[str, Any], test: str) -> bool:
    return bool(row["gain"] > GAIN and row["follows"] > 0.0) if test == TESTS[2] else bool(
        row["p"] <= LEVEL)  # fmt: skip


def cases_wanted(units: list[dict[str, Any]], test: str) -> float | None:
    """Cases at which four catalogues in five would say yes: strength grows with their root.

    From the median strength over the catalogues, in standard errors; none if it is not above 0.
    """
    if test == TESTS[2]:
        strength = np.array([math.sqrt(max(u[test]["gain"], 0.0)) for u in units])
    else:
        strength = stats.norm.isf(np.clip([u[test]["p"] for u in units], 1e-15, 1.0 - 1e-15))
    middle, cases = float(np.median(strength)), float(np.mean([u[test]["cases"] for u in units]))
    if middle <= 0.0:
        return None
    return cases * float((math.sqrt(GAIN) + stats.norm.ppf(POWER_WANTED)) / middle) ** 2


def judge_tests(rows: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Shares of catalogues that said yes, and the verdict on each test at each size."""
    out: dict[str, Any] = {"worlds": {}, "verdicts": {}, "circle-at": {}}
    for world in TEST_WORLDS:
        some = [r for k, r in rows.items() if k.startswith(f"{world}/")]
        for size in TEST_SIZES:
            units = [r[str(size)] for r in some]
            cell: dict[str, Any] = {"catalogues": len(some)}
            for test in TESTS:
                yes = sum(said_yes(u[test], test) for u in units)
                cell[test] = {
                    "yes": yes,
                    "cases": float(np.mean([u[test]["cases"] for u in units])),
                }
                if WORLDS[world].follows:
                    cell[test]["cases wanted"] = cases_wanted(units, test)
            hits = sum(u["circle"]["hits"] for u in units)
            cell["circle"]["share"] = hits / max(1, sum(u["circle"]["cases"] for u in units))
            sides = [(u["mirror"]["hits"], u["mirror"]["expected"], u["mirror"]["cases"])
                     for u in units]  # fmt: skip
            whole = max(1.0, sum(s[2] for s in sides))
            cell["mirror"]["share"] = sum(s[0] for s in sides) / whole
            cell["mirror"]["expected"] = sum(s[1] for s in sides) / whole
            cell["mirror-pull"]["follows"] = float(
                np.mean([u["mirror-pull"]["follows"] for u in units])
            )
            cell["direct"] = float(np.mean([u["direct"] for u in units]))
            cell["background"] = float(np.mean([u["background"] for u in units]))
            out["worlds"][f"{world}/{size}"] = cell
        out["circle-at"][world] = {
            e: {"yes": sum(r["circle-at"][e]["p"] <= LEVEL for r in some),
                "cases": float(np.mean([r["circle-at"][e]["cases"] for r in some]))}
            for e in (f"{v:g}" for v in OTHER_ERRORS)
        }  # fmt: skip
    for test in TESTS:
        null = [w for w in NULL_WORLDS if test != "circle" or not WORLDS[w].stretched]
        for size in TEST_SIZES:
            share = {w: out["worlds"][f"{w}/{size}"][test]["yes"]
                     / out["worlds"][f"{w}/{size}"]["catalogues"] for w in TEST_WORLDS}  # fmt: skip
            fooled = [w for w in null if share[w] > FALSE_YES]
            strong = min(share["middling"], share["middling-leaning"]) >= POWER_WANTED
            verdict = "a fair test exists" if strong else "fair but weak"
            out["verdicts"][f"{test}/{size}"] = {"verdict": "not fair" if fooled else verdict,
                                                 "fooled by": fooled, "yes": share}  # fmt: skip
    return out


def combine(work: Path, *, judging: bool) -> dict[str, Any]:
    kind = "judged" if judging else "rehearsal"
    forecasts = _read(work / f"forecast-{kind}.jsonl")
    tests = _read(work / f"test-{kind}.jsonl")
    spent = sum(r["seconds"] for r in (*forecasts.values(), *tests.values()))
    return {
        "label": LABEL, "statement": STATEMENT, "kind": kind,
        "plan": "experiments/_old-map-aftershocks/plan.md", "amendment": AMENDMENT,
        "processor seconds": round(spent),
        "B": judge_forecasts(forecasts), "A": judge_tests(tests),
        "units": {"forecast": forecasts, "test": tests},
    }  # fmt: skip


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SYNTHETIC: do aftershocks follow the old map?")
    parser.add_argument("what", choices=("forecast", "test", "combine"))
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=540.0)
    parser.add_argument("--judging", action="store_true")
    parser.add_argument("--catalogues", type=int, help="rehearsals only")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if args.what == "combine":
        if args.out is None:
            parser.error("combine needs --out")
        made = combine(args.work, judging=args.judging)
        args.out.write_text(json.dumps(made, separators=(",", ":")) + "\n", encoding="utf-8")
        return 0
    if args.judging and args.catalogues:
        parser.error("--catalogues is for rehearsals")
    return run(args.what, args.work, args.seconds, judging=args.judging, catalogues=args.catalogues)


if __name__ == "__main__":
    raise SystemExit(main())

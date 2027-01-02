"""The experiment on one plain model told beforehand: design, checks, freeze, judged run. SYNTHETIC.

``experiments/_told-beforehand/plan.md`` declared sizes, seeds, checks and verdicts before this
code (ADR-0117, proposed)::

    python -m rupture.pipelines.told_run design --out FILE        # settings, by agreement alone
    python -m rupture.pipelines.told_run penalty --out FILE       # strength of etas-penalised
    python -m rupture.pipelines.told_run thresholds --work DIR --out FILE
    python -m rupture.pipelines.told_run checks --work DIR --out FILE
    python -m rupture.pipelines.told_run freeze --out FILE
    python -m rupture.pipelines.told_run references --out FILE    # etas-best of the sealed worlds
    python -m rupture.pipelines.told_run rehearse --out FILE
    python -m rupture.pipelines.told_run run --work DIR --seconds 540
    python -m rupture.pipelines.told_run combine --work DIR --out FILE

``design`` looks at differences between settings of the one model and at no rival. ``rehearse``
writes processor times only. ``run`` draws the judged seeds, makes one file an index, prints no
score, and exits 3 while any remain. It refuses until the amendment is committed. No earthquake
catalogue is read.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import subprocess
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from functools import cache
from pathlib import Path
from typing import Any

import numpy as np
from scipy import stats

from rupture.pipelines import (
    etas_prior,
    practice_entrants,
    practice_run,
    practice_worlds,
    pretrained_worlds,
    sequence_worlds,
    told_model,
    told_worlds,
)
from rupture.pipelines.practice_entrants import Adaptive, Etas
from rupture.pipelines.practice_run import clearly, halves
from rupture.pipelines.practice_worlds import (
    EDGES,
    LABEL,
    STATEMENT,
    Catalogue,
    Decaying,
    FloatArray,
    Model,
    ModelError,
    filtered,
    refused,
    sweep,
    waits_in_slots,
)
from rupture.pipelines.pretrained_worlds import CENTRE, random_law, simulate
from rupture.pipelines.told_model import (
    CHOSEN,
    DEAREST,
    GAPS,
    EtasPenalised,
    EtasWide,
    Settings,
    ToldModel,
    ToldSoft,
    View,
)
from rupture.pipelines.told_worlds import (
    CHECKS,
    DESIGN,
    FOLDER,
    JUDGING,
    OUTSIDE,
    REFERENCE,
    REHEARSAL,
    RIGHT,
    ROOT,
    SEALED,
    SIZES,
    THRESHOLDS,
    WORLDS,
    generator,
    judged,
)

# Declared in the plan. Do not edit after the freeze.
CATALOGUES = {
    "home": {125: 100, 250: 100, 500: 100, 1000: 30, 2000: 30},
    "practice": {125: 60, 250: 60, 500: 60, 1000: 30, 2000: 30},
    "outside": {125: 50, 250: 50, 500: 50, 1000: 30, 2000: 30},
}
FEWER = {"home": 80, "practice": 50, "outside": 40}
"""Cut 5 of the plan: catalogues at 125, 250 and 500 events."""
FEW = (125, 250, 500)
"""The sizes of answer 1."""
SWITCHED_AT = (125, 500, 2000)
SWITCHED = {"only-BC": "BC", "only-AC": "AC", "only-AB": "AB", "only-A": "A"}
"""A part switched off. Each is run without the second copy of part D, and is compared with the
model without D (``without-D``, which costs nothing more): with D as well, these runs cost more
than the whole judged run had. A part's worth is therefore its worth in the model without D."""
BOTH_OFF_IN = ("home", "clock", "missing")
STILL_AT = (125, 250)
FIRST = {"right": 40, "outside": 30}
"""On how many catalogues of a cell the switched-off runs are made."""
EARLIER = ("etas-prior", "form-prior", "adaptive-prior", "reacting-prior", "fifth")
"""The plain models told beforehand that the repository already had."""
RIVALS = ("etas", "etas-penalised", "etas-wide", "told-wide", *EARLIER, "pretrained", "adaptive")
THRESHOLD_CATALOGUES, FALSE_ALARMS = 300, 0.05
CEILING_SECONDS = 2.4 * 3600.0
CLIP, MATTERS, DEEP, DEEP_SHARE, LEAST, DAMAGED = 0.1, 0.003, 0.1, 0.02, 30, 0.01
STRENGTHS = (1.0, 0.5, 0.25)
STRENGTH = 0.5
"""Of ``etas-penalised``: settled by ``penalty`` before the freeze, in its favour."""
FIFTH = ROOT / "docs" / "evidence" / "pretrained_fifth_model.py"
Row = dict[str, Any]


def group(world: str) -> str:
    return "home" if world == "home" else "practice" if world in RIGHT else "outside"


ALLOWED_CUTS: dict[str, tuple[Any, ...]] = {
    "fifth_at": (list(FEW),), "no_adaptive_prior": (True,), "switched_first": (30, 20),
    "switched_at": ([125, 500],), "fewer_catalogues": (True,), "no_large_outside": (True,),
}  # fmt: skip
"""The plan's list (section 11), in its order. Nothing else can be cut."""


@cache
def _cuts() -> Row:
    """What the amendment cut, by the plan's list."""
    file = FOLDER / "cuts.json"
    held: Row = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    for key, value in held.items():
        if value not in ALLOWED_CUTS.get(key, ()):
            msg = f"{key}: {value!r} is not a cut of the plan's list"
            raise RuntimeError(msg)
    return held


def dropped() -> list[str]:
    """The sealed worlds that failed their check after opening. No other world can be dropped."""
    if not (FOLDER / "sealed" / "opened.json").exists():
        return []
    out = list(told_worlds.opened().get("dropped", []))
    if not set(out) <= set(SEALED):
        msg = "only a sealed world can be dropped"
        raise RuntimeError(msg)
    return out


def catalogues_at(world: str, size: int) -> int:
    cuts = _cuts()
    if world in dropped():
        return 0
    if group(world) == "outside" and size not in FEW and cuts.get("no_large_outside"):
        return 0
    if size in FEW and cuts.get("fewer_catalogues"):
        return FEWER[group(world)]
    return CATALOGUES[group(world)][size]


def switched_first(world: str) -> int:
    return int(_cuts().get("switched_first", FIRST["right" if world in RIGHT else "outside"]))


# ---------------------------------------------------------------------------------- the entrants
@cache
def fifth() -> Any:
    """The reviewer's fifth plain model of ADR-0113: its own file, unchanged."""
    spec = importlib.util.spec_from_file_location("pretrained_fifth_model", FIFTH)
    if spec is None or spec.loader is None:
        raise RuntimeError(FIFTH.name)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def entrants(world: str, size: int, index: int, *, rivals: bool = True) -> dict[str, Model]:
    """New objects for one catalogue, in the order in which they have to be fitted."""
    cuts = _cuts()
    core, wide = ToldSoft("ABCD"), EtasWide()
    out: dict[str, Model] = {
        "etas-wide": wide,
        "told-soft": core,
        "told": ToldModel(core, wide),
        "told-wide": View(core, "wide"),
        "without-D": View(core, "told"),
        "etas-penalised": EtasPenalised(STRENGTH),
    }
    if size in STILL_AT and world in RIGHT and index < min(40, switched_first(world)):
        out["told-still"] = ToldSoft("ABCD", still=True, like=core)
    if size in cuts.get("switched_at", SWITCHED_AT) and index < switched_first(world):
        for label, parts in SWITCHED.items():
            if label != "only-A" or world in BOTH_OFF_IN:
                out[label] = ToldSoft(parts)
    if not rivals:
        return out
    from rupture.pipelines.pretrained_network import Reader, pretrained  # noqa: PLC0415

    etas, form = Etas(), etas_prior.FormPrior()
    out |= {
        "etas": etas,
        "adaptive": Adaptive(etas),
        "centre": Decaying(CENTRE.background, CENTRE.jumps()),
        "etas-prior": etas_prior.EtasPrior(),
        "form-prior": form,
        "reacting-prior": etas_prior.ReactingPrior(fitted=form),
        "pretrained": Reader(pretrained()),
    }
    if not cuts.get("no_adaptive_prior"):
        out["adaptive-prior"] = etas_prior.AdaptivePrior(form)
    return out


def scored(model: Model, made: Catalogue) -> tuple[FloatArray, FloatArray]:
    """The score of each test wait, as the practice ground gives it, and the chance the model gave
    to a wait no longer than the one that came."""
    n, times, sizes = made.training, made.times, made.magnitudes
    spent, slot = waits_in_slots(np.diff(times[n - 1 :]))
    model.fit(times[:n].copy(), sizes[:n].copy())
    out, sooner = np.empty(slot.size), np.empty(slot.size)
    for i in range(slot.size):
        rates = np.asarray(model.rates(times[: n + i].copy(), sizes[: n + i].copy(), EDGES.copy()))
        if rates.shape != (EDGES.size - 1,) or not (rates.min() > 0.0 and rates.max() < 1e15):
            msg = f"no usable rates before test event {i + 1}"
            raise ModelError(msg)
        whole = float(rates @ spent[i])
        out[i], sooner[i] = math.log(float(rates[slot[i]])) - whole, -math.expm1(-whole)
    return out, sooner


def score_all(made: Catalogue, models: dict[str, Model]) -> tuple[Row, Row]:
    """Mean score of every model in each half of the test, and the processor time each took."""
    row: Row = {}
    took: Row = {}
    for label, model in models.items():
        began = time.process_time()
        try:
            row[label] = halves(scored(model, made)[0])
        except Exception as error:  # whatever fails is scored by the plan's rule
            row[label], row["failed " + label] = None, f"{type(error).__name__}: {error}"
        took[label] = round(time.process_time() - began, 3)
    return row, took


def one(world: str, size: int, purpose: int, index: int) -> tuple[Row, Row]:
    """Every entrant on one catalogue of a world."""
    must_be_frozen()
    if purpose == JUDGING:
        may_judge()
    made, truth, law = judged(purpose, world, size, index)
    models = entrants(world, size, index)
    best = told_worlds.reference(world, size)
    row, took = score_all(made, ({"etas-best": best} if best is not None else {}) | models)
    if size in _cuts().get("fifth_at", SIZES):
        began = time.process_time()
        try:
            row["fifth"] = halves(fifth().score(made.times, made.bins, size))
        except Exception as error:  # as any other entrant
            row["fifth"], row["failed fifth"] = None, f"{type(error).__name__}: {error}"
        took["fifth"] = round(time.process_time() - began, 3)
    if truth is not None:
        row["truth"] = halves(truth())
    if world == "hidden":
        row["filter"] = halves(filtered(made))
    core = models["told-soft"]
    assert isinstance(core, ToldSoft)
    # None if the model's fit failed: it then gave no warning, and is counted as silent.
    said = core.warning
    row["warning"] = None if said is None else [float(f"{said.number:.6g}"), said.went_off]
    row["fits"] = [c.fits for c in core.copies]
    row["worth"] = [round(c.worth, 2) for c in core.at_fit]
    if law is not None:
        row["law"] = {
            "slope": law.slope > 0.0, "scatter": law.scatter > 0.0,
            "curve": law.curve is not None, "edge": told_worlds.edge_of_range(law),
        }  # fmt: skip
    return row, took


# ------------------------------------------------------------------------- design, before freeze
AGAIN = 500_000
"""Added to the seeds of every check of the model. The first try of K1 to K5 and K7 was made
before the code was attacked; the model was then mended (what missing events take from the
likelihood, and the curve between edges), so they were run again on new seeds, as the plan asks.
Both tries are committed. K6 and K8 do not touch the model and stand as first run."""


def told_range(purpose: int, size: int, index: int, *, plain: bool = False, test: int = 500) -> Any:
    """A catalogue of a law of the told range, for design and checks."""
    rng = generator(purpose, "home", size, index)
    return simulate(rng, random_law(rng, plain=plain), size, test)


def design(catalogues: int = 40) -> Row:
    """Each setting against the dearest one that could be run: mean differences of one model.

    No rival is scored here, and no gain over anything is printed.
    """
    reference = Settings(draws=32, window=128, gaps=2, renew=0.5, exact=16)
    tried = {
        "16 draws, window 64, exact 8": Settings(16, 64, 1, 1.0 / 3.0, 8),
        "12 draws, window 32, exact 4": Settings(12, 32, 1, 1.0 / 3.0, 4),
    }
    out: Row = {"reference": vars(reference), "dearest_in_plan": vars(DEAREST), "sizes": {}}
    for size in SWITCHED_AT:
        rows: dict[str, list[float]] = {k: [] for k in ("reference", *tried)}
        seconds = dict.fromkeys(rows, 0.0)
        for i in range(catalogues):
            made = told_range(DESIGN, size, i)
            for label, settings in {"reference": reference, **tried}.items():
                began = time.process_time()
                rows[label].append(
                    float(scored(ToldSoft("ABC", settings=settings), made)[0].mean())
                )
                seconds[label] += time.process_time() - began
        base = np.array(rows["reference"])
        out["sizes"][str(size)] = {
            label: {
                "settings": vars(settings),
                "mean_less_reference": round(float((np.array(rows[label]) - base).mean()), 6),
                "largest_difference": round(float(np.abs(np.array(rows[label]) - base).max()), 6),
                "seconds_a_catalogue": round(seconds[label] / catalogues, 2),
            }
            for label, settings in tried.items()
        } | {"reference_seconds_a_catalogue": round(seconds["reference"] / catalogues, 2)}
    return out | {"data": LABEL, "catalogues_a_size": catalogues}


def penalty(catalogues: int = 60) -> Row:
    """The strength of ``etas-penalised``: the one that scores highest on laws of the told range."""
    out: Row = {"data": LABEL, "catalogues_a_size": catalogues, "sizes": {}}
    total = dict.fromkeys(STRENGTHS, 0.0)
    for size in (125, 500):
        found: dict[float, list[float]] = {s: [] for s in STRENGTHS}
        for i in range(catalogues):
            made = told_range(DESIGN, size, 1000 + i)
            for s in STRENGTHS:
                found[s].append(float(scored(EtasPenalised(s), made)[0].mean()))
        out["sizes"][str(size)] = {str(s): round(float(np.mean(v)), 5) for s, v in found.items()}
        for s, v in found.items():
            total[s] += float(np.mean(v))
    out["chosen"] = max(total, key=lambda s: total[s])
    return out


def warning_number(made: Catalogue) -> float:
    """The one number of the warning, from the training events alone."""
    core = ToldSoft("ABCD")
    core.fit(made.times[: made.training].copy(), made.magnitudes[: made.training].copy())
    assert core.warning is not None
    return core.warning.number


def _model_hash() -> str:
    return hashlib.sha256(Path(str(told_model.__file__)).read_bytes()).hexdigest()


def thresholds(work: Path, seconds: float) -> Row | None:
    """For each size, the number that 5 % of 300 catalogues of the told range exceed.

    In pieces: what is done is kept in ``work``. None while any catalogue remains.
    """
    work.mkdir(parents=True, exist_ok=True)
    began, out = time.monotonic(), {}
    for size in SIZES:
        path = work / f"numbers-{size}.json"
        held = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
        while len(held) < THRESHOLD_CATALOGUES:
            if time.monotonic() - began > seconds:
                path.write_text(json.dumps(held), encoding="utf-8")
                return None
            made = told_range(THRESHOLDS, size, len(held), test=1)
            held.append(warning_number(made))
        path.write_text(json.dumps(held), encoding="utf-8")
        ordered = np.sort(np.array(held))[::-1]
        above = round(FALSE_ALARMS * THRESHOLD_CATALOGUES)
        out[str(size)] = float(f"{0.5 * (ordered[above - 1] + ordered[above]):.6g}")
    return {"data": LABEL, "statement": STATEMENT, "catalogues_a_size": THRESHOLD_CATALOGUES,
            "false_alarms": FALSE_ALARMS, "settings": vars(CHOSEN), "thresholds": out,
            "model": _model_hash()}  # fmt: skip


# -------------------------------------------------------------- checks with known answers (§ 9)
def _mark(passed: bool, **found: Any) -> Row:
    return {"passed": bool(passed)} | found


def _exponential(whole: FloatArray) -> Row:
    error = float(whole.std(ddof=1)) / math.sqrt(whole.size)
    return {"waits": int(whole.size), "mean": round(float(whole.mean()), 4),
            "errors_from_1": round(float((whole.mean() - 1.0) / error), 2),
            "p": float(f"{stats.kstest(whole, 'expon').pvalue:.3g}")}  # fmt: skip


def _is_exponential(found: Row) -> bool:
    return bool(found["p"] > 1e-3 and abs(found["errors_from_1"]) < 3.0)


def _reordered(model: etas_prior.Bayes) -> None:
    """The same fit with its draws in reverse order: the same sums, taken another way round."""
    f = model.found
    model.found = etas_prior.Posterior(
        f.top, f.x[::-1], f.log_weight[::-1], f.background[::-1], f.jumps[::-1], f.state[::-1],
        f.worth,
    )  # fmt: skip
    model._begin()


def mark_nesting(catalogues: int = 20) -> Row:
    """K1: with every part off it is ``etas-prior``; with only B on, ``form-prior``.

    Beside the largest difference of any rate stands the rounding of the other program's own
    formula: how far it lies from itself when its draws are summed in reverse order. And the
    largest difference of the score of a wait, which is what the practice ground counts.
    """
    worst, own, score = {"": 0.0, "B": 0.0}, {"": 0.0, "B": 0.0}, {"": 0.0, "B": 0.0}
    for size in SWITCHED_AT:
        for i in range(catalogues):
            made = told_range(CHECKS, size, AGAIN + i)
            n, times, sizes = made.training, made.times, made.magnitudes
            spent, slot = waits_in_slots(np.diff(times[n - 1 :]))
            for parts, kind in (("", etas_prior.EtasPrior), ("B", etas_prior.FormPrior)):
                mine, other, again = ToldSoft(parts), kind(), kind()
                for model in (mine, other, again):
                    model.fit(times[:n].copy(), sizes[:n].copy())
                _reordered(again)
                for j in range(n, times.size):
                    a, b, c = (m.rates(times[:j], sizes[:j], EDGES) for m in (mine, other, again))
                    worst[parts] = max(worst[parts], float(np.abs(a / b - 1.0).max()))
                    own[parts] = max(own[parts], float(np.abs(c / b - 1.0).max()))
                    k = slot[j - n]
                    gap = math.log(a[k] / b[k]) - float((a - b) @ spent[j - n])
                    score[parts] = max(score[parts], abs(gap))
    return _mark(
        max(worst.values()) < 1e-9, catalogues_a_size=catalogues,
        largest_relative_difference_of_a_rate={k or "none": v for k, v in worst.items()},
        the_other_program_from_itself_in_reverse_order={k or "none": v for k, v in own.items()},
        largest_difference_of_a_score={k or "none": v for k, v in score.items()},
    )  # fmt: skip


def mark_intervals(catalogues: int = 100) -> Row:
    """K2: on catalogues of its own prior, its intervals hold the truth as often as they say."""
    points = {"below 2.5 %": 0.025, "above 97.5 %": 0.025, "below 25 %": 0.25, "above 75 %": 0.25}
    allowed = {"below 2.5 %": 0.005, "above 97.5 %": 0.005, "below 25 %": 0.01, "above 75 %": 0.01}
    shares: dict[str, list[float]] = {k: [] for k in points}
    folded: dict[str, list[float]] = {}
    by_size: Row = {}
    for size in SWITCHED_AT:
        here: dict[str, list[float]] = {k: [] for k in points}
        for i in range(catalogues):
            rng = generator(CHECKS, "home", size, AGAIN + 10_000 + i)
            made, x, scatter, gap = told_worlds.drawn_own(rng, size)
            core = ToldSoft("ABC")
            sooner = scored(core, made)[1]
            here["below 2.5 %"].append(float(np.mean(sooner < 0.025)))
            here["above 97.5 %"].append(float(np.mean(sooner > 0.975)))
            here["below 25 %"].append(float(np.mean(sooner < 0.25)))
            here["above 75 %"].append(float(np.mean(sooner > 0.75)))
            # Ranks of the truth in what the model held after the training events alone.
            core.fit(made.times[:size].copy(), made.magnitudes[:size].copy())
            for name, rank in ranks(core, x, scatter, gap, rng).items():
                folded.setdefault(name, []).append(abs(2.0 * rank - 1.0))
        for k, v in here.items():
            shares[k] += v
        by_size[str(size)] = {k: round(float(np.mean(v)), 4) for k, v in here.items()}
    out: Row = {"catalogues_a_size": catalogues, "by_size": by_size, "shares": {}, "ranks": {}}
    good = True
    for k, v in shares.items():
        mean, error = float(np.mean(v)), float(np.std(v, ddof=1)) / math.sqrt(len(v))
        ok = abs(mean - points[k]) <= max(allowed[k], 3.0 * error)
        good &= ok
        out["shares"][k] = {"share": round(mean, 4), "stated": points[k], "error": round(error, 4),
                            "passed": bool(ok)}  # fmt: skip
    for k, v in folded.items():
        mean, error = float(np.mean(v)), float(np.std(v, ddof=1)) / math.sqrt(len(v))
        ok = abs(mean - 0.5) <= 3.0 * error
        good &= ok
        out["ranks"][k] = {"mean_folded_rank": round(mean, 4), "error": round(error, 4),
                           "passed": bool(ok)}  # fmt: skip
    return _mark(good, **out)


def ranks(
    core: ToldSoft, x: FloatArray, scatter: int | None, gap: int | None, rng: np.random.Generator
) -> dict[str, float]:
    """Where the truth lies in the model's belief after fitting: even between 0 and 1 if the
    belief is as wide as it should be. Fifteen equal draws stand for the weighted ones."""
    made = core.copies[0]
    rows = rng.choice(made.x.shape[0], size=15, p=made.by_draw())
    out = {}
    for k, name in enumerate(etas_prior.NAMES[: made.x.shape[1]]):
        out[name] = (float((made.x[rows, k] < x[k]).sum()) + rng.random()) / 16.0
    share = made.by_class()
    place = 0 if scatter is None else 1 + scatter
    out["scatter"] = float(share[:place].sum() + rng.random() * share[place])
    none = made.shares_of_gaps().get(-1, 0.0)
    out["whether events are missed"] = (
        (1.0 - none) * rng.random() if gap is not None else (1.0 - none) + none * rng.random()
    )
    return out


def mark_ranks(catalogues: int = 100, draws: int = 160) -> Row:
    """K2 again, for the ranks alone, after they failed: on new seeds, the belief held as 160
    draws, and the rank taken from the weighted draws themselves.

    Fifteen draws taken from sixteen weighted ones, as :func:`ranks` does, do not give even ranks
    even when the belief is right: with equal weights the folded rank has mean 0.56, not 0.50.
    """
    fine = Settings(draws=draws, window=CHOSEN.window, gaps=CHOSEN.gaps, renew=CHOSEN.renew,
                    exact=CHOSEN.exact)  # fmt: skip
    folded: dict[str, list[float]] = {}
    for size in (125, 500):
        for i in range(catalogues):
            rng = generator(CHECKS, "home", size, AGAIN + 15_000 + i)
            made, x, _, _ = told_worlds.drawn_own(rng, size, test=1)
            core = ToldSoft("ABC", settings=fine)
            core.fit(made.times[:size].copy(), made.magnitudes[:size].copy())
            held = core.copies[0]
            below = held.by_draw() @ (held.x < x)
            for name, rank in zip(etas_prior.NAMES, below.tolist(), strict=True):
                folded.setdefault(name, []).append(abs(2.0 * rank - 1.0))
    out: Row = {"catalogues_a_size": catalogues, "sizes": [125, 500], "draws": draws, "ranks": {}}
    good = True
    for k, v in folded.items():
        mean, error = float(np.mean(v)), float(np.std(v, ddof=1)) / math.sqrt(len(v))
        ok = abs(mean - 0.5) <= 3.0 * error
        good &= ok
        out["ranks"][k] = {"mean_folded_rank": round(mean, 4), "error": round(error, 4),
                           "passed": bool(ok)}  # fmt: skip
    return _mark(good, **out)


def mark_second_calculation(catalogues: int = 20) -> Row:
    """K3: part A on the same draws as the fifth model's own program, which sums over every pair.

    That program gives exact densities; the practice ground scores in slots. So the same
    difference is also given with all belief on "no scatter" in both, where part A does nothing.
    """
    other = fifth()
    still = Settings(draws=other.DRAWS, window=CHOSEN.window, gaps=1, renew=0.0, exact=CHOSEN.exact)
    kept = other.CHANCES.copy(), told_model.CLASSES.copy()
    out: Row = {"catalogues_a_size": catalogues, "sizes": {}}
    try:
        for size in (125, 500):
            found: dict[str, list[float]] = {"as_told": [], "no_scatter": []}
            for i in range(catalogues):
                made = told_range(CHECKS, size, AGAIN + 20_000 + i)
                n = made.training
                for label, chances in (("as_told", kept[0]), ("no_scatter", [1.0] + [1e-300] * 5)):
                    other.CHANCES = np.asarray(chances)
                    told_model.CLASSES = np.log(other.CHANCES)
                    form = etas_prior.FormPrior()
                    form.fit(made.times[:n].copy(), made.magnitudes[:n].copy())
                    mine = scored(ToldSoft("AB", settings=still, given=form), made)[0].mean()
                    found[label].append(float(mine - other.score(made.times, made.bins, n).mean()))
            out["sizes"][str(size)] = {
                "mean_less_fifth": round(float(np.mean(found["as_told"])), 5),
                "the_same_with_no_scatter_in_both": round(float(np.mean(found["no_scatter"])), 5),
                "part_A_alone": round(
                    float(np.mean(found["as_told"]) - np.mean(found["no_scatter"])), 5
                ),
            }
    finally:
        other.CHANCES, told_model.CLASSES = kept
    worst = max(abs(v["mean_less_fifth"]) for v in out["sizes"].values())
    return _mark(worst < 1e-3, **out)


def mark_missing(catalogues: int = 30, events: int = 1000) -> Row:
    """K4: told the true numbers and ``G``, the integrals of its rate over the waits are
    exponential."""
    whole, apart = [], 0.0
    for i in range(catalogues):
        rng = generator(CHECKS, "home", events, AGAIN + 30_000 + i)
        if etas_prior.TOLD is None:
            raise RuntimeError(etas_prior.FILE.name)
        x = etas_prior.TOLD.priors["form"][500].mixture.draw(rng.random((1, 8)))[0]
        gap = int(rng.integers(GAPS.size))
        times, bins, drawn = told_worlds.own(rng, x, None, gap, events, 0)
        branch = told_model.Branch(x[None], np.array([gap]), scatter=False, settings=CHOSEN)
        waits = told_model.Waits()
        mine = np.empty(events)
        for j, (t, k) in enumerate(zip(times.tolist(), bins.tolist(), strict=True)):
            branch.step(t, k, waits.follow(t, k))
            mine[j] = float(branch.spent[0])
        whole.append(mine)
        apart = max(apart, float(np.abs(mine - drawn).mean()))
    found = _exponential(np.concatenate(whole))
    return _mark(_is_exponential(found), catalogues=catalogues, events=events,
                 largest_mean_distance_from_the_simulator=round(apart, 5), **found)  # fmt: skip


def _answers(made: Catalogue, upto: int) -> dict[str, list[FloatArray]]:
    n, times, sizes = made.training, made.times, made.magnitudes
    out = {}
    for label, model in entrants("home", n, 10**6, rivals=False).items():
        model.fit(times[:n].copy(), sizes[:n].copy())
        out[label] = [
            model.rates(times[:j].copy(), sizes[:j].copy(), EDGES) for j in range(n, upto)
        ]
    return out


def fingerprint(answers: dict[str, list[FloatArray]]) -> str:
    return hashlib.sha256(b"".join(a.tobytes() for v in answers.values() for a in v)).hexdigest()


def mark_nothing_carried(size: int = 250, catalogues: int = 5) -> Row:
    """K5: later events change no earlier answer, and nothing is carried between catalogues."""
    made = [told_range(CHECKS, size, AGAIN + 40_000 + i) for i in range(catalogues)]
    upto = size + 60
    forward = [fingerprint(_answers(m, upto)) for m in made]
    backward = [fingerprint(_answers(m, upto)) for m in reversed(made)][::-1]
    fresh = []
    for i in range(catalogues):
        code = (
            "from rupture.pipelines import told_run as r;"
            f"m = r.told_range(r.CHECKS, {size}, {AGAIN + 40_000 + i});"
            f"print(r.fingerprint(r._answers(m, {upto})))"
        )
        fresh.append(subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                                    check=True).stdout.strip())  # fmt: skip
    first = made[0]
    changed = Catalogue(
        world=first.world, training=first.training,
        times=np.concatenate((first.times[:upto], first.times[upto:] + 1.0)),
        bins=np.concatenate((first.bins[:upto], (first.bins[upto:] + 7) % 50)),
        factor=first.factor, everything=first.everything, children=first.children,
    )  # fmt: skip
    later = fingerprint(_answers(changed, upto)) == forward[0]
    return _mark(forward == backward == fresh and later, catalogues=catalogues,
                 same_in_any_order=forward == backward, same_in_a_fresh_program=forward == fresh,
                 later_events_change_nothing=later)  # fmt: skip


def mark_world(world: str, catalogues: int = 100, size: int = 500) -> Row:
    """K6: the integrals of a new world's true rate over the waits are exponential."""
    whole = []
    for i in range(catalogues):
        if world == "near":
            rng = generator(CHECKS, world, size, i)
            made = simulate(rng, told_worlds.NEAR, size, name=world)
            law = told_worlds.NEAR
            swept = sweep(made.times, law.jumps()[made.bins] * made.factor[:, None])[1]
            whole.append((law.background * np.diff(made.times, prepend=0.0) + swept)[size:])
        else:
            whole.append(told_worlds.integrals(CHECKS, world, size, i))
    found = _exponential(np.concatenate(whole))
    return _mark(_is_exponential(found), catalogues=catalogues, training=size, **found)


def wide_catalogue(purpose: int, size: int, index: int, test: int) -> tuple[Catalogue, int]:
    """A catalogue of plain ETAS whose five numbers are drawn from the wide law itself.

    Drawn again while a wait reaches 1,000 days or two events fall on one instant, which the
    practice ground cannot score. The second number says how often.
    """
    rng, again = generator(purpose, "home", size, index), 0
    while True:
        x = told_model.wide_law(5).draw(rng.random((1, 7)))[0]
        times, bins, _ = told_worlds.own(rng, np.pad(x, (0, 1)), None, None, size, test)
        waits = np.diff(times, prepend=0.0)
        if waits.min() > 0.0 and waits.max() < EDGES[-1] and np.isfinite(times).all():
            break
        again += 1
    made = Catalogue(
        world=practice_worlds.World("wide", ""), training=size, times=times, bins=bins,
        factor=np.ones(times.size), everything=(times, bins), children=(0, 0),
    )  # fmt: skip
    return made, again


def mark_warning_alive(catalogues: int = 100) -> Row:
    """K7: on laws of the wide law itself the warning goes off in at least half at 2,000 events."""
    known = told_model.thresholds()
    out: Row = {"catalogues_a_size": catalogues, "warned": {}, "drawn_again": 0}
    for size in (500, 2000):
        warned = 0
        for i in range(catalogues):
            made, again = wide_catalogue(CHECKS, size, AGAIN + 50_000 + i, 1)
            out["drawn_again"] += again
            warned += warning_number(made) > known[size]
        out["warned"][str(size)] = warned
    return _mark(out["warned"]["2000"] >= catalogues / 2, **out)


def mark_generic_rivals(catalogues: int = 100, wide: int = 40) -> Row:
    """K8: the two generic rivals are no straw men.

    On plain ETAS laws of the range, neither is clearly below fitted ETAS at 2,000 events, and
    ``etas-penalised`` is clearly above it at 125 and 250. The same figures on laws of the wide
    law are reported, and judge nothing.
    """
    out: Row = {"catalogues_a_size": catalogues, "range": {}, "wide_law": {}}
    good, helps = True, True
    for place, sizes, count in (
        ("range", (125, 250, 2000), catalogues),
        ("wide_law", (125, 2000), wide),
    ):
        for size in sizes:
            found: dict[str, list[float]] = {"etas": [], "etas-penalised": [], "etas-wide": []}
            for i in range(count):
                if place == "range":
                    made = told_range(CHECKS, size, 60_000 + i, plain=True)
                else:
                    made = wide_catalogue(CHECKS, size, 70_000 + i, 500)[0]
                models: dict[str, Model] = {
                    "etas": Etas(), "etas-penalised": EtasPenalised(STRENGTH),
                    "etas-wide": EtasWide(),
                }  # fmt: skip
                for label, model in models.items():
                    found[label].append(float(scored(model, made)[0].mean()))
            cell: Row = {}
            for label in ("etas-penalised", "etas-wide"):
                d = np.clip(np.array(found[label]) - np.array(found["etas"]), -CLIP, CLIP)
                cell[label] = {
                    "clipped_mean_less_etas": round(float(d.mean()), 5),
                    "ahead_in": int((d > 0).sum()),
                    "clearly_above": clearly(d, 7000 + size),
                    "clearly_below": clearly(-d, 7000 + size),
                }  # fmt: skip
            out[place][str(size)] = cell
            if place == "range" and size == 2000:
                good &= all(v["clearly_below"] != "yes" for v in cell.values())
            if place == "range" and size != 2000:
                helps &= cell["etas-penalised"]["clearly_above"] == "yes"
    return _mark(good, a_useful_generic_penalty_was_found=bool(helps), **out)


MARKS: dict[str, Callable[[], Row]] = {
    "K1 nesting": mark_nesting,
    "K2 its own intervals": mark_intervals,
    "K2b the ranks again": mark_ranks,
    "K3 a second calculation": mark_second_calculation,
    "K4 the missing part": mark_missing,
    "K5 nothing carried over": mark_nothing_carried,
    "K6 near": lambda: mark_world("near"),
    "K7 the warning is not dead": mark_warning_alive,
    "K8 the generic rivals": mark_generic_rivals,
}


def marks(work: Path, only: Sequence[str] = ()) -> Row:
    """Every check before the freeze, one file each in ``work`` so that a run can be taken up."""
    work.mkdir(parents=True, exist_ok=True)
    out: Row = {}
    for name, check in MARKS.items():
        path = work / f"{name.split()[0]}.json"
        if only and name.split()[0] not in only:
            if path.exists():
                out[name] = json.loads(path.read_text(encoding="utf-8"))
            continue
        if not path.exists() or only:
            began = time.process_time()
            found = check() | {"processor_seconds": round(time.process_time() - began)}
            path.write_text(json.dumps(found), encoding="utf-8")
        out[name] = json.loads(path.read_text(encoding="utf-8"))
        print(f"{LABEL} {name}: {'passed' if out[name]['passed'] else 'FAILED'}", flush=True)  # noqa: T201
    return {"data": LABEL, "statement": STATEMENT, "checks": out}


# ------------------------------------------------------------------------ freeze, rehearse, run
def _hashes(files: Sequence[Path]) -> Row:
    each = {
        str(f.resolve().relative_to(ROOT)): hashlib.sha256(f.read_bytes()).hexdigest()
        for f in files
    }
    return {"hash": hashlib.sha256("".join(each.values()).encode()).hexdigest(), "files": each}


def code_hashes() -> Row:
    """A: the model, what it was told and all it stands on. B: what feeds and scores it.

    C, made after the freeze: the opened sealed worlds, their references and the amendment's cuts.
    """
    from rupture.pipelines import pretrained_network, pretrained_run  # noqa: PLC0415

    models = (told_model, told_worlds, etas_prior, practice_worlds, practice_entrants,
              pretrained_worlds, sequence_worlds)  # fmt: skip
    feeding = (practice_run, pretrained_network, pretrained_run)
    later = (*(told_worlds.sealed_file(w) for w in SEALED), FOLDER / "sealed" / "opened.json",
             FOLDER / "references.json", FOLDER / "cuts.json")  # fmt: skip
    return {
        "A": _hashes([*(Path(str(m.__file__)) for m in models), etas_prior.FILE,
                      told_model.THRESHOLDS]),
        "B": _hashes([*(Path(str(m.__file__)) for m in feeding), Path(__file__), FIFTH,
                      told_worlds.BLIND, pretrained_network.WEIGHTS,
                      ROOT / "experiments" / "_pretrained-network" / "references.json",
                      FOLDER / "sealed" / "sha256.txt"]),
        "C": _hashes([f for f in later if f.exists()]),
    }  # fmt: skip


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True
    ).stdout


@cache
def must_be_frozen() -> None:
    """No judged world is run before the freeze is committed, nor with another model."""
    frozen = json.loads(_git("show", "HEAD:experiments/_told-beforehand/freeze.json"))
    code = code_hashes()
    if any(code[k]["hash"] != frozen[k]["hash"] for k in "AB"):
        msg = "this is not the frozen model, or not the frozen code that feeds and scores it"
        raise RuntimeError(msg)


def thresholds_are_this_models() -> None:
    """The thresholds were made by this very model file with these settings, or no freeze."""
    held = json.loads(told_model.THRESHOLDS.read_text(encoding="utf-8"))
    if held["settings"] != vars(CHOSEN) or held.get("model") != _model_hash():
        msg = "the thresholds were made with other settings or another model: make them anew"
        raise RuntimeError(msg)


@cache
def may_judge() -> None:
    """The judged seeds are drawn only from a clean tree that holds the amendment."""
    must_be_frozen()
    if _git("status", "--porcelain", "--", "src", "experiments", "docs/evidence").strip():
        msg = "commit first: the tree is not clean"
        raise RuntimeError(msg)
    amendment = _git("show", "HEAD:experiments/_told-beforehand/amendment.md")
    code = code_hashes()
    if code["B"]["hash"] not in amendment or code["C"]["hash"] not in amendment:
        msg = "the amendment does not name this code and these worlds"
        raise RuntimeError(msg)
    added = _git("log", "--diff-filter=A", "--format=%H", "--",
                 "experiments/_told-beforehand/freeze.json").split()  # fmt: skip
    if told_worlds.opened()["freeze_commit"] not in added:
        msg = "the sealed worlds were not opened with the commit that froze the model"
        raise RuntimeError(msg)
    _cuts()
    dropped()
    told_worlds.JUDGING_ALLOWED = True


def references() -> Row:
    """The best ETAS of each sealed world and size, from 100 catalogues used for nothing else."""
    must_be_frozen()
    out: Row = {"data": LABEL, "statement": STATEMENT}
    for world in SEALED:
        if world in dropped():
            continue
        out[world] = {}
        for n in SIZES:
            made = [judged(REFERENCE, world, n, i)[0] for i in range(100)]
            times, bins = np.stack([m.times for m in made]), np.stack([m.bins for m in made])
            fit = practice_entrants.fit_etas(times, bins, n)
            out[world][str(n)] = [float(f"{v:.6g}") for v in fit.values]
    return out


def rehearse(catalogues: int = 1) -> Row:
    """Processor seconds a catalogue of every entrant, by size. No mean, sign or share."""
    out: Row = {"data": LABEL, "catalogues_a_cell": catalogues, "seconds": {}}
    for n in SIZES:
        took: dict[str, list[float]] = {}
        for world in WORLDS:
            if catalogues_at(world, n) == 0:
                continue
            for i in range(catalogues):
                for k, v in one(world, n, REHEARSAL, i)[1].items():
                    took.setdefault(k, []).append(v)
        out["seconds"][str(n)] = {k: round(float(np.mean(v)), 3) for k, v in took.items()}
    return out


def _short(code: Row) -> Row:
    return {k: v["hash"][:16] for k, v in code.items()}


def run(work: Path, seconds: float) -> int:
    """Index after index: 0 when all are made, 3 when the time is up, 4 at the ceiling."""
    may_judge()
    work.mkdir(parents=True, exist_ok=True)
    began, code, spent = time.monotonic(), code_hashes(), 0.0
    wanted = {(w, n): catalogues_at(w, n) for w in WORLDS for n in SIZES}
    for index in range(max(wanted.values())):
        path = work / f"judged-{index:03d}.json"
        if path.exists():
            held = json.loads(path.read_text(encoding="utf-8"))
            if held["code"] != _short(code):
                msg = f"{path.name} was made by other code"
                raise RuntimeError(msg)
            spent += held["processor_seconds"]
            continue
        if spent >= CEILING_SECONDS:
            return 4
        if time.monotonic() - began > seconds:
            return 3
        start = time.process_time()
        cells = {
            f"{world}-{n}": one(world, n, JUDGING, index)[0]
            for (world, n), count in wanted.items() if index < count
        }  # fmt: skip
        used = round(time.process_time() - start, 1)
        spent += used
        body = {"data": LABEL, "statement": STATEMENT, "code": _short(code), "index": index,
                "processor_seconds": used, "cells": cells}  # fmt: skip
        unfinished = path.with_suffix(".partial")
        unfinished.write_text(json.dumps(body), encoding="utf-8")
        unfinished.replace(path)
        print(f"{LABEL} {path.stem}: {used} s", flush=True)  # noqa: T201
    return 0


# --------------------------------------------------------------------------------- the verdicts
NOT_SCORES = {"warning", "fits", "worth"}


def _scored(row: Row) -> list[str]:
    """The entrants that have a score in a row."""
    return [k for k, v in row.items()
            if isinstance(v, list) and len(v) == 2 and k not in NOT_SCORES]  # fmt: skip


def _mean(row: Row, label: str) -> float:
    value = row.get(label)
    return math.nan if value is None else 0.5 * (value[0] + value[1])


def exact_interval(k: int, n: int) -> list[float]:
    """The exact two-sided 95 % interval of a share, k of n."""
    if n == 0:
        return [0.0, 1.0]
    low = 0.0 if k == 0 else float(stats.beta.ppf(0.025, k, n - k + 1))
    high = 1.0 if k == n else float(stats.beta.ppf(0.975, k + 1, n - k))
    return [round(low, 4), round(high, 4)]


def alarm_band(n: int) -> list[int]:
    """How many of ``n`` catalogues of the range a correct threshold lets warn, 19 times in 20.

    The threshold came from 300 catalogues, so its own rate is known only roughly.
    """
    above = round(FALSE_ALARMS * THRESHOLD_CATALOGUES)
    law = stats.betabinom(n, above + 1, THRESHOLD_CATALOGUES - above)
    return [int(law.ppf(0.025)), int(law.ppf(0.975))]


class Cell:
    """The scores of one cell, with every failed answer filled in by both of the plan's rules."""

    def __init__(self, rows: Sequence[Row], seed: int) -> None:
        self.rows, self.seed, self.n = rows, seed, len(rows)
        self.labels = sorted(
            {k for r in rows for k in _scored(r)}
            | {k[7:] for r in rows for k in r if k.startswith("failed ")}
        )
        self.x = {k: np.array([_mean(r, k) if k in r else math.nan for r in rows])
                  for k in self.labels}  # fmt: skip
        self.ran = {k: np.array([k in r for r in rows]) for k in self.labels}
        self.failed = {k: int((np.isnan(v) & self.ran[k]).sum()) for k, v in self.x.items()}
        self.warned = np.array([bool(r["warning"] and r["warning"][1]) for r in rows])
        self.no_warning = sum(r["warning"] is None for r in rows)
        # ADR-0111's rule against the truth, for every entrant: what it refuses is held back.
        truth = self.ran.get("truth")
        self.refused = [
            k for k in self.labels
            if truth is not None and k not in {"truth", "filter"}
            and (use := truth & self.ran[k] & ~np.isnan(self.x[k])).sum() >= 2
            and refused((self.x[k] - self.x["truth"])[use])
        ]  # fmt: skip

    def both(self, a: str, b: str) -> list[FloatArray]:
        """``a`` less ``b`` on the catalogues where both ran: a failed answer scored as ``etas``,
        and as the worst of its cell."""
        use = self.ran[a] & self.ran[b]
        etas, out = self.x["etas"][use], []
        for lowest in (False, True):
            filled = []
            for k in (a, b):
                v = self.x[k][use]
                gain = v - etas
                worst = float(np.nanmin(gain)) if np.isfinite(gain).any() else 0.0
                filled.append(np.where(np.isnan(v), etas + (min(worst, 0.0) if lowest else 0.0), v))
            out.append(filled[0] - filled[1])
            if not (self.failed[a] or self.failed[b]):
                break
        return out

    def compare(self, a: str, b: str) -> Row:
        """One verdict, the first of the plan's table that applies, which must hold both ways."""
        tables = self.both(a, b)
        found = [_verdict(d, 10_000 * self.seed + 100 * self.labels.index(a) + self.labels.index(b))
                 for d in tables]  # fmt: skip
        out = dict(found[0])
        out["harm_either_way"] = any(f["verdict"] == "harm" for f in found)
        if len(found) > 1 and "lower_95" in out:
            other = found[1]
            out["filled_as_worst"] = {k: other[k] for k in (
                "verdict", "mean", "clipped_mean", "lower_95", "lower_95_gains_capped",
                "deep_losses")}  # fmt: skip
            # A limit, and "level", must hold whichever way the failed answers are filled in.
            out["lower_95"] = min(out["lower_95"], other["lower_95"])
            out["upper_95"] = max(out["upper_95"], other["upper_95"])
            out["lower_95_gains_capped"] = min(
                out["lower_95_gains_capped"], other["lower_95_gains_capped"]
            )
            out["level"] = bool(out["level"] and other["level"])
        if len({f["verdict"] for f in found}) > 1:
            out["verdict"] = "not settled"
            out["why"] = "answers failed, and the two ways of filling them in disagree"
        held = [k for k in (a, b) if k in self.refused]
        if held and out["verdict"] != "not run":
            out["verdict"], out["held_back"] = HELD_BACK, held
        if a == "told" and b == "etas-wide":
            same = int(self.warned[self.ran[a] & self.ran[b]].sum())
            if 2 * same > out["catalogues"]:
                out["verdict"] = f"answered as etas-wide in {same} of {out['catalogues']}"
        return out


HELD_BACK = "held back: above the truth"


def _verdict(d: FloatArray, seed: int) -> Row:
    n = int(d.size)
    out: Row = {"catalogues": n}
    if n == 0:
        return out | {"verdict": "not run"}
    wins, losses = int((d > 0).sum()), int((d < 0).sum())
    deep = int((d < -DEEP).sum())
    out |= {"mean": float(d.mean()), "median": float(np.median(d)), "ahead_in": wins,
            "behind_in": losses, "ties": n - wins - losses, "deep_losses": deep,
            "worst": float(d.min())}  # fmt: skip
    if n < LEAST:
        return out | {"verdict": "no verdict: fewer than 30 catalogues"}
    clipped = np.clip(d, -CLIP, CLIP)
    error = float(stats.sem(clipped))
    t95 = float(stats.t.ppf(0.95, n - 1))
    capped = np.minimum(d, CLIP)
    above, below = clearly(clipped, seed), clearly(-clipped, seed)
    decided = wins + losses
    p_ahead = float(stats.binom.sf(wins - 1, decided, 0.5)) if decided else 1.0
    p_behind = float(stats.binom.sf(losses - 1, decided, 0.5)) if decided else 1.0
    typical = "ahead" if p_ahead < 1e-3 else "behind" if p_behind < 1e-3 else "neither"
    many_deep = deep >= 2 and deep >= DEEP_SHARE * n
    none_deep_up_to = 1.0 - 0.05 ** (1.0 / n)
    out |= {
        "clipped_mean": float(clipped.mean()), "error": error,
        "lower_95": float(clipped.mean() - t95 * error),
        "upper_95": float(clipped.mean() + t95 * error),
        "lower_95_gains_capped": float(capped.mean() - t95 * float(stats.sem(capped))),
        "scatter": float(clipped.std(ddof=1)),
        "smallest_gain_seen": float(
            (stats.t.ppf(0.999, n - 1) + stats.t.ppf(0.8, n - 1)) / math.sqrt(n)
            * clipped.std(ddof=1)
        ),
        "clearly_above": above, "clearly_below": below, "typical": typical,
        "deep_share_not_excluded": None if deep else round(none_deep_up_to, 4),
    }  # fmt: skip
    out["level"] = bool(out["lower_95"] > -MATTERS and out["upper_95"] < MATTERS)
    if many_deep or (below == "yes" and d.mean() < -MATTERS):
        verdict = "harm"
    elif above == "yes" and typical == "ahead" and d.mean() > 0.0:
        verdict = "better"
    elif below == "yes":
        verdict = "a clear small loss"
    elif above == "yes":
        verdict = "better in the mean only"
    elif typical == "ahead":
        verdict = "ahead in the typical catalogue only"
    else:
        verdict = "not settled"
    return out | {"verdict": verdict}


def _matters(found: Row) -> str:
    """Answer 2's outcome for one comparison in one cell."""
    if found["verdict"] == HELD_BACK:
        return "held back"
    if "lower_95" not in found:
        return "no verdict"
    if found["verdict"] == "harm":
        return "a loss that matters"
    if found.get("harm_either_way"):  # harm only if failed answers are scored as the worst
        return "not settled"
    if found["lower_95_gains_capped"] > -MATTERS:
        return "nothing that matters"
    return "not settled"


def judge_cell(rows: Sequence[Row], world: str, size: int, seed: int) -> Row:
    cell = Cell(rows, seed)
    out: Row = {"catalogues": cell.n, "failed": {k: v for k, v in cell.failed.items() if v},
                "warned": int(cell.warned.sum()), "no_warning_number": cell.no_warning,
                "compare": {}}  # fmt: skip
    have = set(cell.labels)
    out["refused"] = cell.refused
    pairs = [("told", b) for b in (*RIVALS, "told-soft", "etas-best", "truth", "centre")]
    pairs += [("told-soft", b) for b in ("etas", "etas-penalised", "etas-wide", "told-still",
                                         "without-D")]  # fmt: skip
    pairs += [("without-D", b) for b in SWITCHED]
    pairs += [("told-wide", "etas-wide"), ("etas-penalised", "etas"), ("etas-wide", "etas"),
              ("etas-wide", "etas-penalised")]  # fmt: skip
    pairs += [(a, "etas") for a in (*EARLIER, "pretrained", "adaptive", "centre")]
    pairs += [(a, "truth") for a in ("etas", "etas-best", "told-soft")]
    for a, b in pairs:
        if a in have and b in have:
            out["compare"][f"{a} less {b}"] = cell.compare(a, b)
    earlier = [k for k in EARLIER if k in have and cell.ran[k].all()]
    if earlier:
        best = max(earlier, key=lambda k: float(np.nanmean(cell.x[k])))
        out["best_earlier"] = best
    soft_etas, soft_wide = (
        np.asarray(cell.x["told-soft"] - cell.x[k]) for k in ("etas", "etas-wide")
    )
    damaged = cell.x["told-soft"] < np.maximum(cell.x["etas"], cell.x["etas-wide"]) - DAMAGED
    out["damaged"] = int(damaged.sum())
    out["damaged_and_silent"] = int((damaged & ~cell.warned).sum())
    out["others_warned"] = int((~damaged & cell.warned).sum())
    out["soft_less_etas_where_silent"] = _where(soft_etas, ~cell.warned)
    out["soft_less_etas_wide_where_silent"] = _where(soft_wide, ~cell.warned)
    out["soft_less_etas_wide_where_warned"] = _where(soft_wide, cell.warned)
    if world == "home":
        laws = [r["law"] for r in rows]
        out["warned_by_law"] = {
            f"{key} {'yes' if flag else 'no'}": [
                int(sum(w and law[key] == flag for w, law in zip(cell.warned, laws, strict=True))),
                int(sum(law[key] == flag for law in laws)),
            ]
            for key in ("slope", "scatter", "curve", "edge") for flag in (True, False)
        }  # fmt: skip
    return out


def _where(x: FloatArray, use: Any) -> Row:
    chosen = x[np.asarray(use) & np.isfinite(x)]
    if chosen.size == 0:
        return {"catalogues": 0}
    return {"catalogues": int(chosen.size), "mean": float(chosen.mean()),
            "median": float(np.median(chosen)), "worst": float(chosen.min())}  # fmt: skip


def _scores(rows: Sequence[Row]) -> Row:
    labels = sorted({k for r in rows for k in _scored(r)})
    out: Row = {k: [None if k not in r or r[k] is None else round(_mean(r, k), 5) for r in rows]
                for k in labels}  # fmt: skip
    out["warning"] = [None if r["warning"] is None else r["warning"][0] for r in rows]
    out["warned"] = [bool(r["warning"] and r["warning"][1]) for r in rows]
    out["worth_at_fit"] = [r["worth"][0] if r.get("worth") else None for r in rows]
    if "law" in rows[0]:
        out["law"] = ["".join(k[0] for k in ("slope", "scatter", "curve", "edge") if r["law"][k])
                      for r in rows]  # fmt: skip
    return out


POOLED = [(a, b) for a in ("told", "told-soft") for b in ("etas", "etas-penalised", "etas-wide")]


def deep_over_sizes(rows: Mapping[str, Sequence[Row]]) -> Row:
    """The plan's rule of deep losses, asked over the five sizes of a world together.

    It is harm if it holds whichever way failed answers are filled in.
    """
    out: Row = {}
    for world in WORLDS:
        cells = [Cell(rows[f"{world}-{n}"], 0) for n in SIZES if f"{world}-{n}" in rows]
        for a, b in POOLED:
            tables = [c.both(a, b) for c in cells if a in c.labels and b in c.labels]
            if not tables:
                continue
            ways = []
            for way in (0, -1):
                d = np.concatenate([t[way] for t in tables])
                deep = int((d < -DEEP).sum())
                ways.append((deep, bool(deep >= 2 and deep >= DEEP_SHARE * d.size), int(d.size)))
            out.setdefault(world, {})[f"{a} less {b}"] = {
                "catalogues": ways[0][2], "deep_losses": ways[0][0],
                "deep_losses_filled_as_worst": ways[1][0],
                "harm": ways[0][1] and ways[1][1], "harm_either_way": ways[0][1] or ways[1][1],
            }  # fmt: skip
    return out


def answers(cells: Row, pooled: Row | None = None) -> Row:  # noqa: PLR0912, PLR0915
    """The three answers of the plan, in its words, from the verdicts of the cells."""
    pooled = pooled or {}

    def over_sizes(world: str, pair: str, key: str = "harm") -> bool:
        return bool(pooled.get(world, {}).get(pair, {}).get(key))

    def at(world: str, size: int, pair: str) -> Row | None:
        cell = cells.get(f"{world}-{size}")
        return None if cell is None else cell["compare"].get(pair)

    def verdict(world: str, size: int, pair: str) -> str:
        found = at(world, size, pair)
        return "not run" if found is None else str(found["verdict"])

    # 1. Stronger than fitted ETAS when events are few, when told right?
    fifteen = [(w, n) for w in RIGHT for n in FEW]
    both = ("told less etas", "told less etas-penalised")
    harmed = sorted(
        {f"{w}-{n}" for w, n in fifteen for p in both if verdict(w, n, p) == "harm"}
        | {f"{w} over its sizes" for w in RIGHT for p in both if over_sizes(w, p)}
    )
    held = sorted({f"{w}-{n}" for w, n in fifteen for p in both if verdict(w, n, p) == HELD_BACK})
    without = sorted({f"{w}-{n}" for w, n in fifteen for p in both
                      if verdict(w, n, p).startswith(("no verdict", "not run"))})  # fmt: skip
    unsure = sorted({f"{w} over its sizes" for w in RIGHT for p in both
                     if over_sizes(w, p, "harm_either_way") and not over_sizes(w, p)})  # fmt: skip
    upto = 0
    for n in FEW:
        if all(verdict("home", n, p) == "better" for p in both):
            upto = n
        else:
            break
    if harmed:
        says_first = "no: harm"
    elif held:
        says_first = f"held back: a score above the truth in {len(held)} of the fifteen cells"
    elif upto and (without or unsure):
        says_first = (
            f"not settled: better in home up to {upto} events, but {len(without)} of the fifteen "
            "cells have no verdict"
            + (", and deep losses if failed answers count as the worst" if unsure else "")
        )
    elif upto:
        says_first = f"yes, up to {upto} events"
    else:
        says_first = "not found in what was tried"
    first: Row = {
        "cells": len(fifteen), "harm_in": harmed, "held_back_in": held,
        "without_a_verdict": without, "better_in_home_up_to": upto, "answer": says_first,
        "smallest_gain_that_would_be_seen_in_home": {
            str(n): {p: None if (found := at("home", n, p)) is None
                     else found.get("smallest_gain_seen") for p in both} for n in FEW},
        "home": {str(n): {p: verdict("home", n, p) for p in both} for n in FEW},
        "nothing": {str(n): {p: verdict("nothing", n, p) for p in both} for n in FEW},
        "sealed": {w: {str(n): {p: verdict(w, n, p) for p in both} for n in FEW} for w in SEALED},
    }  # fmt: skip
    over_earlier = {}
    for n in FEW:
        cell = cells.get(f"home-{n}", {})
        best = cell.get("best_earlier")
        over_earlier[str(n)] = {"best_earlier": best,
                                "verdict": verdict("home", n, f"told less {best}")}  # fmt: skip
    first["over_the_best_earlier_told_model_in_home"] = over_earlier
    if says_first.startswith("yes") and any(
        v["verdict"] != "better" for k, v in over_earlier.items() if int(k) <= upto
    ):
        first["answer"] += ", but models we already had do it"
    first["no_more_than_averaging_and_reading_on"] = all(
        (found := at("home", n, "told less etas-wide")) is not None and found.get("level")
        and found["verdict"] != "better" for n in FEW
    )  # fmt: skip

    # 2. Loses nothing that matters when told wrong?
    planned = [(w, n) for w in OUTSIDE for n in SIZES if catalogues_at(w, n)]
    second: Row = {"cells": {}, "counts": {}, "cells_planned": len(planned), "sealed": {},
                   "deep_losses_over_the_sizes": {}}  # fmt: skip
    for against in ("etas", "etas-wide"):
        tally = {"nothing that matters": 0, "a loss that matters": 0, "not settled": 0,
                 "held back": 0, "no verdict": 0}  # fmt: skip
        for w in OUTSIDE:
            here = [cells[f"{w}-{n}"] for n in SIZES if f"{w}-{n}" in cells]
            mostly = 2 * sum(c["warned"] for c in here) > sum(c["catalogues"] for c in here)
            pair = f"{'told-soft' if mostly else 'told'} less {against}"
            if over_sizes(w, pair, "harm_either_way"):
                second["deep_losses_over_the_sizes"].setdefault(w, {})[against] = (
                    "a loss that matters" if over_sizes(w, pair) else "not settled"
                )
        for w, n in planned:
            cell = cells.get(f"{w}-{n}")
            who, found = "told", None
            if cell is not None:
                switched = 2 * cell["warned"] > cell["catalogues"]
                who = "told-soft" if switched else "told"
                found = cell["compare"].get(f"{who} less {against}")
            outcome = "no verdict" if found is None else _matters(found)
            tally[outcome] += 1
            if w in SEALED:
                second["sealed"].setdefault(w, {}).setdefault(against, {})[str(n)] = outcome
            second["cells"].setdefault(f"{w}-{n}", {})[against] = {
                "judged": who, "outcome": outcome,
                "loss_not_excluded": None if found is None or "lower_95" not in found
                else round(max(-found["lower_95_gains_capped"], 0.0), 5),
            }  # fmt: skip
        second["counts"][against] = tally
    judged_cells = sum(v for k, v in second["counts"]["etas"].items() if k != "no verdict")
    second["cells_judged"] = judged_cells

    def says(against: str) -> str:
        tally = second["counts"][against]
        over = [v.get(against) for v in second["deep_losses_over_the_sizes"].values()]
        if tally["a loss that matters"] or "a loss that matters" in over:
            return "no"
        open_cells = tally["not settled"] + tally["held back"]
        if not (open_cells or tally["no verdict"] or "not settled" in over):
            return "yes"
        parts = [f"not settled in {open_cells} cells"] if open_cells else []
        if tally["no verdict"]:
            parts.append(f"{tally['no verdict']} cells left without a verdict")
        if "not settled" in over:
            parts.append("deep losses over a world's sizes if failed answers count as the worst")
        return ("" if open_cells else "not settled: ") + "; ".join(parts)

    each = {k: says(k) for k in second["counts"]}
    second["against"] = each
    if "no" in each.values():
        second["answer"] = "no"
    elif each["etas"] == each["etas-wide"] == "yes":
        second["answer"] = "yes"
    elif each["etas"] == "yes":
        second["answer"] = ("nothing against a poorly fitted ETAS; against one that was told only "
                            f"the box and reads on, {each['etas-wide']}")  # fmt: skip
    else:
        second["answer"] = (
            f"against fitted ETAS, {each['etas']}; against etas-wide, {each['etas-wide']}"
        )

    # 3. Says so?
    third: Row = {"by_world": {}, "false_alarms": {}}
    home = [cells[f"home-{n}"] for n in SIZES if f"home-{n}" in cells]
    home_warned, home_n = sum(c["warned"] for c in home), sum(c["catalogues"] for c in home)
    band = alarm_band(home_n)
    third["false_alarms"]["home"] = {
        "warned": home_warned,
        "catalogues": home_n,
        "band": band,
        "within_band": bool(band[0] <= home_warned <= band[1]),
    }
    for w in WORLDS:
        here = [(n, cells[f"{w}-{n}"]) for n in SIZES if f"{w}-{n}" in cells]
        if not here:
            continue
        warned, total = sum(c["warned"] for _, c in here), sum(c["catalogues"] for _, c in here)
        p = float(stats.fisher_exact(
            [[warned, total - warned], [home_warned, home_n - home_warned]], alternative="greater"
        )[1])  # fmt: skip
        third["by_world"][w] = {
            "warned": warned,
            "catalogues": total,
            "silent": total - warned,
            "silent_interval": exact_interval(total - warned, total),
            "p_above_home": float(f"{p:.3g}"),
            "shown_to_warn": bool(p < 1e-3) if w != "home" else None,
            "by_size": {str(n): [c["warned"], c["catalogues"]] for n, c in here},
            "damaged": sum(c["damaged"] for _, c in here),
            "damaged_and_silent": sum(c["damaged_and_silent"] for _, c in here),
            "others_warned": sum(c["others_warned"] for _, c in here),
            "no_warning_number": sum(c.get("no_warning_number", 0) for _, c in here),
        }
    for name, worlds in (("told right", RIGHT), ("told wrong", OUTSIDE)):
        damaged = sum(third["by_world"][w]["damaged"] for w in worlds if w in third["by_world"])
        silent = sum(third["by_world"][w]["damaged_and_silent"] for w in worlds
                     if w in third["by_world"])  # fmt: skip
        seen = [third["by_world"][w] for w in worlds if w in third["by_world"]]
        third[f"damaged, {name}"] = {
            "damaged": damaged,
            "silent": silent,
            "interval": exact_interval(silent, damaged),
            "says": "too few to say" if damaged < 20 else f"silent in {silent} of {damaged}",
            "others_warned": sum(v["others_warned"] for v in seen),
            "others": sum(v["catalogues"] - v["damaged"] for v in seen),
        }
    # In each cell where told-soft does harm against etas or etas-wide, or has a mean more than
    # 0.003 below either: the share warned.
    third["where_told_soft_loses"] = {}
    for key, cell in cells.items():
        why = []
        for against in ("etas", "etas-wide"):
            found = cell["compare"].get(f"told-soft less {against}")
            if found is None or "mean" not in found:
                continue
            if found["verdict"] == "harm" or found.get("harm_either_way"):
                why.append(f"harm against {against}")
            elif found["mean"] < -MATTERS:
                why.append(f"mean {found['mean']:.4f} against {against}")
        if why:
            third["where_told_soft_loses"][key] = {
                "warned": cell["warned"], "catalogues": cell["catalogues"], "why": why,
            }  # fmt: skip
    return {"1 stronger when told right": first, "2 nothing lost when told wrong": second,
            "3 says so": third}  # fmt: skip


def tally_rivals(cells: Row) -> Row:
    """For every rival: in how many cells ``told`` was better, was harmed or clearly below, and
    where nothing was settled; and the largest lead of the rival that is not excluded."""
    out: Row = {}
    for rival in (*RIVALS, "told-soft"):
        counts = {"told better": 0, "told harmed or clearly below": 0, "not settled": 0,
                  "held back": 0}  # fmt: skip
        lead, where = 0.0, None
        for key, cell in cells.items():
            found = cell["compare"].get(f"told less {rival}")
            if found is None or "lower_95" not in found:
                continue
            v = found["verdict"]
            counts["held back" if v == HELD_BACK else "told better" if v == "better"
                   else "told harmed or clearly below" if v in {"harm", "a clear small loss"}
                   else "not settled"] += 1  # fmt: skip
            if -found["lower_95"] > lead:
                lead, where = -found["lower_95"], key
        out[rival] = counts | {"largest_lead_not_excluded": round(lead, 5), "in": where}
    return out


def combine(work: Path) -> Row:
    """Every judged file into cells, verdicts and the three answers."""
    files = sorted(work.glob("judged-*.json"))
    held = [json.loads(f.read_text(encoding="utf-8")) for f in files]
    if len({json.dumps(h["code"], sort_keys=True) for h in held}) != 1:
        msg = "the judged files were made by different code"
        raise RuntimeError(msg)
    rows: dict[str, list[Row]] = {}
    for h in held:
        for key, row in h["cells"].items():
            rows.setdefault(key, []).append(row)
    cells, scores = {}, {}
    for seed, (key, found) in enumerate(sorted(rows.items())):
        world, size = key.rsplit("-", 1)
        cells[key] = judge_cell(found, world, int(size), seed)
        scores[key] = _scores(found)
    pooled = deep_over_sizes(rows)
    labels = {
        w: {k: told_worlds.sealed(w)[k] for k in ("SAYS", "KIND", "OUTSIDE")}
        for w in SEALED if w not in dropped()
    }  # fmt: skip
    return {
        "data": LABEL, "statement": STATEMENT, "code": held[0]["code"],
        "indexes": len(files),
        "processor_seconds": round(sum(h["processor_seconds"] for h in held)),
        "cut_short": len(files) < max(catalogues_at(w, n) for w in WORLDS for n in SIZES),
        "catalogues_planned": {f"{w}-{n}": catalogues_at(w, n) for w in WORLDS for n in SIZES},
        "cuts": _cuts(), "dropped": dropped(), "sealed_worlds_own_labels": labels,
        "answers": answers(cells, pooled), "rivals": tally_rivals(cells),
        "deep_losses_over_sizes": pooled, "cells": cells, "scores": scores,
    }  # fmt: skip


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="One plain model told beforehand. SYNTHETIC.")
    parser.add_argument("command", choices=[
        "design", "penalty", "thresholds", "checks", "freeze", "references", "rehearse", "run",
        "combine", "mark-sealed",
    ])  # fmt: skip
    parser.add_argument("--out", type=Path)
    parser.add_argument("--work", type=Path)
    parser.add_argument("--seconds", type=float, default=540.0)
    parser.add_argument("--only", nargs="*", default=[])
    chosen = parser.parse_args(argv)
    found: Row | None
    if chosen.command == "run":
        return run(chosen.work, chosen.seconds)
    if chosen.command == "design":
        found = design()
    elif chosen.command == "penalty":
        found = penalty()
    elif chosen.command == "thresholds":
        found = thresholds(chosen.work, chosen.seconds)
        if found is None:
            return 3
    elif chosen.command == "checks":
        found = marks(chosen.work, chosen.only)
    elif chosen.command == "freeze":
        thresholds_are_this_models()
        found = {"data": LABEL} | {k: v for k, v in code_hashes().items() if k != "C"}
    elif chosen.command == "references":
        found = references()
    elif chosen.command == "rehearse":
        found = rehearse()
    elif chosen.command == "mark-sealed":
        must_be_frozen()
        found = {"data": LABEL, "checks": {f"K6 {w}": mark_world(w) for w in SEALED}}
    else:
        found = combine(chosen.work)
    chosen.out.write_text(json.dumps(found, sort_keys=True, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

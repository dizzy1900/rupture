"""Does a fitted ETAS-I win back what a fitted plain ETAS loses to missing events? **SYNTHETIC.**

``experiments/_fitted-recovery/plan.md`` declared the catalogues, fits, seeds and marks before this
code; the constants repeat it. Nothing here reads a catalogue of earthquakes. One file per
catalogue; one that is there is kept, and one made by other code is refused::

    python -m rupture.pipelines.fitted_recovery run --work DIR            # until done or ceiling
    python -m rupture.pipelines.fitted_recovery combine --work DIR --out FILE

Every fit sees :func:`training` only: an object that holds no row at or after the split and a level
function that ends there. The later span is scored with those parameters frozen.
"""

from __future__ import annotations

import argparse
import dataclasses
import functools
import json
import math
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from rupture.domain.common import sha256_hex
from rupture.domain.completeness import StaiCoefficients
from rupture.domain.recorded_events import BinnedMagnitudeLaw, event_levels, level_steps
from rupture.pipelines.recorded_event_fit import (
    FREE,
    SAME_MAXIMUM,
    Model,
    Scored,
    best_of,
    climb,
    ln_kappa0_for,
    mean_productivity,
    score_of,
)
from rupture.scoring.recorded_event.gradient import (
    ALPHA,
    ETA,
    KAPPA0,
    MU,
    from_unconstrained,
    log_kappa0,
    model_at,
    to_unconstrained,
)
from rupture.scoring.recorded_event.kernels import EtasParameters
from rupture.scoring.recorded_event.model import (
    IntensityModel,
    all_source_intensity,
    plain_etas,
    recorded_event_etas_i,
)
from rupture.scoring.recorded_event.score import (
    EngineOptions,
    RecordedCatalogue,
    ScoreTable,
    _code_digest,
    evaluate,
)
from rupture.scoring.recorded_event.synthetic import (
    TRUE_PARAMETERS,
    SyntheticCatalogue,
    SyntheticSetup,
    default_setup,
    simulate,
    simulate_recorded_event_etas_i,
)

FloatArray = npt.NDArray[np.float64]

# Declared in the plan before the code. Do not edit after a run.
SEED = 20270310
START, SPLIT, END = 100.0, 1300.0, 1900.0
WORLDS = {"A": 1, "P": 2, "C": 3, "H": 4, "L": 5}
"""The number each world adds to the seed. H is P under Helmstetter's curve, L is A with a longer
fitted span: both described and not judged."""
RIGHT, WRONG = 2.0, {"low": 2.3, "high": 1.7}
CATALOGUES, WRONG_CATALOGUES, CONTROLS, CONTROLS_AT_TRUTH = 96, 40, 24, 200
LONG, LONG_DAYS, SMALL_LOSS = 8, 4800.0, 48
CEILING_HOURS = 4.0
RESAMPLES = 10_000
HALF, RELEVANT, Z = 0.5, 0.02, 3.0
AGREE, LEFT_OUT = 0.90, 0.05
ADR_0078 = -0.0039
ORDER = {"E0": "gpm", "E1": "gmp"}
FAST = EngineOptions(method="fast")
FILE = Path(__file__)


# --------------------------------------------------------------------------- the worlds
def published(m_ref: float = 3.0, top: float = 4.45) -> tuple[EtasParameters, BinnedMagnitudeLaw]:
    """World P: row R41 of the gate-chain check, with ADR-0097's generic spatial kernel."""
    beta, d, gamma, rho = 2.32, 0.5, 1.2, 0.6
    law = BinnedMagnitudeLaw.gutenberg_richter(
        beta=beta, m_ref=m_ref, delta_m=0.1, m_top=m_ref + top
    )
    alpha = 0.41 * beta
    x = to_unconstrained(
        EtasParameters(
            log10_mu=-6.0, log10_k0=-3.0, a=alpha + rho * gamma, log10_c=-2.52, omega=-0.02,
            log10_tau=3.57, log10_d=math.log10(d), gamma=gamma, rho=rho,
        )
    )  # fmt: skip
    x[KAPPA0] = ln_kappa0_for(0.95, alpha, law)
    x[MU] = math.log(200.0 / (default_setup("hard").geometry.area_km2() * (SPLIT - START)))
    return from_unconstrained(x)[0], law


def setup_of(world: str) -> SyntheticSetup:
    base = default_setup("hard")
    end = END + (LONG_DAYS - (SPLIT - START) if world == "L" else 0.0)
    if world in "ACL":
        return dataclasses.replace(base, auxiliary_days=START, end_days=end)
    p, law = published() if world == "P" else published(2.0, 6.45)
    curve = base.curve
    if world == "H":
        curve = StaiCoefficients(offset=4.5, decay=0.75, citation="Helmstetter et al. 2006")
    return dataclasses.replace(
        base, parameters=p, law=law, curve=curve, auxiliary_days=START, end_days=end
    )


def draw(world: str, index: int) -> SyntheticCatalogue:
    rng = np.random.default_rng([SEED, WORLDS[world], index])
    setup = setup_of(world)
    return simulate_recorded_event_etas_i(rng, setup) if world == "C" else simulate(rng, setup)


# --------------------------------------------------------------------------- what a model is given
def under(cat: SyntheticCatalogue, offset: float, *, before: float, every: bool = False) -> Scored:
    """The rows before ``before``, levelled by the curve with that offset; with ``every``, the
    events that were missed too, flagged. The curve is raised by recorded rows alone."""
    law, held = cat.setup.law, cat.days < before
    seen = held & cat.recorded
    how: dict[str, Any] = {
        "curve": cat.setup.curve.model_copy(update={"offset": offset}),
        "m_ref": law.m_ref,
        "delta_m": law.delta_m,
        "max_level": law.top_level,
    }
    magnitudes = law.m_ref + law.delta_m * cat.bin_index
    steps = level_steps(cat.days[seen], magnitudes[seen], window=(0.0, before), **how)
    level = np.zeros(len(cat), dtype=np.int64)
    level[seen] = event_levels(cat.days[seen], magnitudes[seen], **how)
    missed = held & ~cat.recorded
    level[missed] = steps.level_before(cat.days[missed])
    keep = held if every else seen
    rows = RecordedCatalogue(
        days=cat.days[keep],
        lon=cat.lon[keep],
        lat=cat.lat[keep],
        bin_index=cat.bin_index[keep],
        level=level[keep],
        dataset="SYNTHETIC-fitted-recovery",
        recorded=cat.recorded[keep] if every else None,
    )
    return Scored(rows, law, steps, cat.setup.geometry, (START, before))


def training(cat: SyntheticCatalogue, offset: float, *, every: bool = False) -> Scored:
    """All a fit is given: nothing at or after the split is in it."""
    return under(cat, offset, before=cat.setup.end_days - (END - SPLIT), every=every)


def later(model: IntensityModel, scored: Scored) -> dict[str, Any]:
    """One model on the later span, one step ahead, its parameters frozen."""
    end = scored.window[1]
    table = evaluate(
        model, scored.catalogue, scored.law, scored.steps, scored.geometry,
        [(end - (END - SPLIT), end)], options=FAST,
    )  # fmt: skip
    return numbers(table)


def numbers(table: ScoreTable) -> dict[str, Any]:
    """The score but for the marks, which no model changes; and its part in raised steps."""
    log_rate = table.log_rate
    spent, raised = table.compensator_by_level()[0], table.target_level > 0
    return {
        "n": table.n_targets,
        "score": float(np.sum(log_rate) - np.sum(spent)),
        "expected": float(np.sum(spent)),
        "n_raised": int(np.sum(raised)),
        "score_raised": float(np.sum(log_rate[raised]) - np.sum(spent[1:])),
    }


# --------------------------------------------------------------------------- the fits
def base_of(model: str) -> IntensityModel:
    make = {"E0": plain_etas, "E1": recorded_event_etas_i, "all": all_source_intensity}
    return make[model](TRUE_PARAMETERS)


def fit_in_order(model: str, scored: Scored) -> dict[str, Any]:
    """ADR-0097's order: two starts, and the third if they do not end at one height."""
    kind: Model = "E0" if model == "E0" else "E1"
    out: dict[str, Any] = {}
    for name in ORDER[model]:
        if len(out) == 2:
            first, second = (score_of(f) for f in out.values())
            if abs(first - second) <= SAME_MAXIMUM:
                break
        out[name] = climb(base_of(model), scored.start(name, kind), scored, FREE[kind])
    return out


def agreed(fits: Mapping[str, Mapping[str, Any]]) -> bool:
    top = sorted((score_of(f) for f in fits.values()), reverse=True)[:2]
    return len(top) > 1 and math.isfinite(top[1]) and top[0] - top[1] <= SAME_MAXIMUM


def kept(fits: Mapping[str, Mapping[str, Any]]) -> dict[str, Any] | None:
    """The best finished start, without the arrays that nobody reads."""
    best = fits[best_of(fits)]
    if best["failure"] is not None:
        return None
    return {
        "x": best["x"],
        "score": best["score"],
        "on_the_box": best["on_the_box"],
        "agreed": agreed(fits),
        "ends": {n: None if f["failure"] else f["score"] for n, f in fits.items()},
        "passes": sum(f["evaluations"] for f in fits.values()),
    }


def one_start(
    model: str, scored: Scored, x0: FloatArray, free: Sequence[int]
) -> dict[str, Any] | None:
    return kept({"one": climb(base_of(model), x0, scored, free)})


def _scored_with(
    fits: Mapping[str, dict[str, Any] | None], on: Scored, onto: dict[str, Any]
) -> None:
    for name, fit in fits.items():
        model = base_of("E0" if name == "E0" else "E1")
        onto[name] = None if fit is None else later(model_at(model, fit["x"]), on)


def fitted_unit(world: str, index: int) -> dict[str, Any]:
    """The right curve: E0, E1, E1 with a free exponent, all-source, and the three at the truth."""
    cat = draw(world, index)
    known, seen = training(cat, RIGHT), under(cat, RIGHT, before=END)
    fits: dict[str, dict[str, Any] | None] = {m: kept(fit_in_order(m, known)) for m in ("E0", "E1")}
    if world != "C" and fits["E1"] is not None:
        top = np.asarray(fits["E1"]["x"])
        fits["E1eta"] = one_start("E1", known, top, range(ETA + 1))
    p = cat.setup.parameters
    out: dict[str, Any] = {
        "E0 at truth": later(plain_etas(p), seen),
        "E1 at truth": later(recorded_event_etas_i(p), seen),
    }
    _scored_with(fits, seen, out)
    if world != "C":
        whole = under(cat, RIGHT, before=END, every=True)
        part = training(cat, RIGHT, every=True)
        out["T"] = later(all_source_intensity(p), whole)
        fits["T fitted"] = one_start("all", part, part.start("g", "E0"), FREE["E0"])
        got = fits["T fitted"]
        out["T fitted"] = None if got is None else later(model_at(base_of("all"), got["x"]), whole)
    return {
        "fitted_targets": known.targets,
        "missed_share": float(np.mean(~cat.recorded)),
        "fits": fits,
        "later": out,
    }


def wrong_unit(world: str, index: int, right: Mapping[str, Any]) -> dict[str, Any]:
    """The two wrong curves, each fit begun from the best under the right one."""
    cat = draw(world, index)
    p, out = cat.setup.parameters, {}
    for name, offset in WRONG.items():
        known, seen = training(cat, offset), under(cat, offset, before=END)
        fits = {
            m: one_start(m, known, np.asarray(right["fits"][m]["x"]), FREE[m])
            for m in ("E0", "E1")
            if right["fits"][m] is not None
        }
        scores: dict[str, Any] = {}
        _scored_with(fits, seen, scores)
        # What is recorded and in the declared domain has the thinning of the higher curve.
        truth = under(cat, min(offset, RIGHT), before=END, every=True)
        scores["T"] = later(all_source_intensity(p), truth)
        out[name] = {"fitted_targets": known.targets, "fits": fits, "later": scores}
    return out


def truth_unit(world: str, index: int) -> dict[str, Any]:
    """No fit: E0, E1 and, where something is missing, the true model, all at the truth."""
    cat = draw(world, index)
    p, offset = cat.setup.parameters, cat.setup.curve.offset
    seen = under(cat, offset, before=END)
    out = {"E0": later(plain_etas(p), seen), "E1": later(recorded_event_etas_i(p), seen)}
    if world != "C":
        whole = under(cat, offset, before=END, every=True)
        out["T"] = later(all_source_intensity(p), whole)
    return {"missed_share": float(np.mean(~cat.recorded)), "later": out}


def long_unit(index: int) -> dict[str, Any]:
    """World A with four times the fitted days: fitted on all of them, and on the last quarter."""
    cat = draw("L", index)
    end = cat.setup.end_days
    whole, seen = training(cat, RIGHT), under(cat, RIGHT, before=end)
    split = whole.window[1]
    out: dict[str, Any] = {}
    for name, first in (("long", START), ("short", split - (SPLIT - START))):
        known = dataclasses.replace(whole, window=(first, split))
        fits = {m: one_start(m, known, known.start("g", "E0"), FREE[m]) for m in ("E0", "E1")}
        scores: dict[str, Any] = {}
        _scored_with(fits, seen, scores)
        out[name] = {"fitted_targets": known.targets, "fits": fits, "later": scores}
    return out


# --------------------------------------------------------------------------- running
@functools.cache
def code() -> str:
    """The engine, the starts and this file: what a unit was made by."""
    texts = [p.read_bytes() for p in (FILE, FILE.with_name("recorded_event_fit.py"))]
    return sha256_hex(_code_digest().encode() + b"".join(texts))


def read(work: Path, name: str) -> dict[str, Any]:
    unit: dict[str, Any] = json.loads((work / f"{name}.json").read_text(encoding="utf-8"))
    if unit["code"] != code():
        msg = f"{name} was made by other code: move it away and run it again"
        raise RuntimeError(msg)
    return unit


def make(name: str, work: Path) -> dict[str, Any]:
    kind, world, number = name.split("-")
    index = int(number)
    if kind == "fitted":
        return fitted_unit(world, index)
    if kind == "wrong":
        return wrong_unit(world, index, read(work, f"fitted-{world}-{number}"))
    return truth_unit(world, index) if kind == "truth" else long_unit(index)


def queue() -> list[str]:
    """Every unit in the declared order."""
    out = [f"truth-C-{i:03d}" for i in range(CONTROLS_AT_TRUTH)]
    out += [f"fitted-{w}-{i:03d}" for i in range(CATALOGUES) for w in "AP"]
    out += [f"fitted-C-{i:03d}" for i in range(CONTROLS)]
    out += [f"wrong-{w}-{i:03d}" for i in range(WRONG_CATALOGUES) for w in "AP"]
    out += [f"truth-H-{i:03d}" for i in range(SMALL_LOSS)]
    return out + [f"long-L-{i:03d}" for i in range(LONG)]


def spent_hours(work: Path) -> float:
    files = work.glob("*-*-*.json")
    return sum(float(json.loads(p.read_text())["processor_seconds"]) for p in files) / 3600.0


def run(names: Sequence[str], work: Path) -> int:
    """What is not there yet, one after the other. 3 if the ceiling stopped it. No result shown."""
    work.mkdir(parents=True, exist_ok=True)
    spent = spent_hours(work)
    for name in names:
        path = work / f"{name}.json"
        if path.exists():
            read(work, name)
            continue
        if spent >= CEILING_HOURS:
            sys.stderr.write(f"the ceiling of {CEILING_HOURS} processor hours is reached\n")
            return 3
        began = time.process_time()
        unit = make(name, work)
        seconds = round(time.process_time() - began, 1)
        unit |= {"label": "SYNTHETIC", "code": code(), "processor_seconds": seconds}
        temporary = path.with_suffix(".part")
        temporary.write_text(json.dumps(unit, allow_nan=False) + "\n", encoding="utf-8")
        temporary.replace(path)
        spent += seconds / 3600.0
        sys.stdout.write(f"{name} {seconds} s\n")
        sys.stdout.flush()
    return 0


# --------------------------------------------------------------------------- judging
Column = Callable[[Mapping[str, Any]], float]


def column(later_of: Sequence[Mapping[str, Any]], name: str, key: str = "score") -> FloatArray:
    return np.asarray([u[name][key] for u in later_of], dtype=np.float64)


def pooled(top: FloatArray, bottom: FloatArray) -> dict[str, Any]:
    """A ratio of sums over catalogues, its bootstrap interval, and how one catalogue moves it."""
    picks = np.random.default_rng(SEED).integers(0, top.size, size=(RESAMPLES, top.size))
    draws = top[picks].sum(axis=1) / bottom[picks].sum(axis=1)
    without = (top.sum() - top) / (bottom.sum() - bottom)
    return {
        "value": float(top.sum() / bottom.sum()),
        "interval_95": [float(v) for v in np.percentile(draws, [2.5, 97.5])],
        "one_left_out": [float(without.min()), float(without.max())],
    }


def over_catalogues(top: FloatArray, n: FloatArray) -> dict[str, Any]:
    each = top / n
    spread = float(np.std(each, ddof=1))
    return {
        "mean": float(np.mean(each)),
        "standard_error": spread / math.sqrt(each.size),
        "standard_deviation": spread,
        "above_zero": int(np.sum(each > 0.0)),
        "of": int(each.size),
    }


def gain(rows: Sequence[Mapping[str, Any]], a: str, b: str) -> dict[str, Any]:
    """``a`` less ``b``, nats an event, whole and by whether the level was raised."""
    n = column(rows, b, "n")
    if not np.array_equal(n, column(rows, a, "n")):
        msg = f"{a} and {b} were not scored on the same targets"
        raise ValueError(msg)
    whole = column(rows, a) - column(rows, b)
    raised = column(rows, a, "score_raised") - column(rows, b, "score_raised")
    return {
        **pooled(whole, n),
        "over_catalogues": over_catalogues(whole, n),
        "part_in_raised_steps": float(raised.sum() / n.sum()),
        "part_in_quiet_steps": float((whole - raised).sum() / n.sum()),
    }


def share(rows: Sequence[Mapping[str, Any]], model: str, truth: str) -> dict[str, Any]:
    won = column(rows, model) - column(rows, "E0")
    return pooled(won, column(rows, truth) - column(rows, "E0"))


def verdicts(g: Mapping[str, Any], shares: Sequence[Mapping[str, Any]]) -> dict[str, str]:
    """G, S and M of the plan. The first share is the gate's own."""
    lo, hi = g["interval_95"]
    if lo > 0.0 and shares[0]["value"] >= HALF:
        gate = "met"
    elif all(s["interval_95"][1] < HALF for s in shares):
        gate = "clearly not met"
    else:
        gate = "open"
    sign = "E1 better" if lo > 0.0 else "E0 better" if hi < 0.0 else "not resolved"
    outside = lo > RELEVANT or hi < -RELEVANT
    matters = "no" if lo > -RELEVANT and hi < RELEVANT else "yes" if outside else "open"
    return {"G": gate, "S": sign, "M": matters}


def comparison(units: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """One world under one declared curve."""
    rows = [u["later"] for u in units if u["later"]["E0"] and u["later"]["E1"]]
    out: dict[str, Any] = {
        "catalogues": len(rows),
        "left_out": len(units) - len(rows),
        "targets": int(column(rows, "E0", "n").sum()),
        "E1 less E0": gain(rows, "E1", "E0"),
        "T less E0": gain(rows, "T", "E0"),
        "share R": share(rows, "E1", "T"),
        "expected over observed": {
            m: float(column(rows, m, "expected").sum() / column(rows, m, "n").sum())
            for m in ("T", "E0", "E1")
        },
    }
    shares = [out["share R"]]
    if "T fitted" in rows[0]:
        full = [r for r in rows if r["T fitted"] and r["E1eta"]]
        out["catalogues with every fit"] = len(full)
        out["share R'"] = share(full, "E1", "T fitted")
        shares.append(out["share R'"])
        for a, b in (
            ("T fitted", "E0"), ("T", "T fitted"), ("E1eta", "E0"), ("E1eta", "E1"),
            ("E1 at truth", "E0 at truth"), ("T", "E0 at truth"),
            ("E0", "E0 at truth"), ("E1", "E1 at truth"),
        ):  # fmt: skip
            out[f"{a} less {b}"] = gain(full, a, b)
        out["E1eta: share R"] = share(full, "E1eta", "T")
        out["E1eta: share R'"] = share(full, "E1eta", "T fitted")
    return out | {"verdicts": verdicts(out["E1 less E0"], shares)}


def parameters_of(units: Sequence[Mapping[str, Any]], world: str) -> dict[str, Any]:
    """Fitted less true, in the fit's own coordinates; and the branching ratio."""
    setup = setup_of(world)
    truth, law = to_unconstrained(setup.parameters), setup.law
    names = ("ln mu", "ln kappa0", "alpha", "ln c", "omega (transformed)", "ln tau", "ln d",
             "gamma", "ln rho", "eta")  # fmt: skip
    out: dict[str, Any] = {
        "true branching ratio": math.exp(log_kappa0(setup.parameters))
        * mean_productivity(setup.parameters.alpha, law)
    }
    for model in [m for m in ("E0", "E1", "E1eta", "T fitted") if m in units[0]["fits"]]:
        found = [u["fits"][model] for u in units if u["fits"].get(model)]
        x = np.asarray([f["x"][: ETA + 1] for f in found])
        ratio = [math.exp(v[KAPPA0]) * mean_productivity(float(v[ALPHA]), law) for v in x]
        out[model] = {
            "median of fitted less true": dict(
                zip(names, np.median(x - truth, axis=0).tolist(), strict=True)
            ),
            "median branching ratio": float(np.median(ratio)),
            "ended on a bound": sum(bool(f["on_the_box"]) for f in found),
            "median eta": float(np.median(x[:, ETA])),
        }
    return out


def soundness(
    units: Mapping[str, Sequence[Mapping[str, Any]]], at_truth: Sequence[Mapping[str, Any]]
) -> dict[str, Any]:
    """Marks V2 to V6. V1 is a program of its own, :func:`hard_cut`."""
    both = [*units["A"], *units["P"]]
    fits = [u["fits"][m] for u in both for m in ("E0", "E1")]
    settled = float(np.mean([bool(f and f["agreed"]) for f in fits]))
    left = float(np.mean([not (u["fits"]["E0"] and u["fits"]["E1"]) for u in both]))
    out: dict[str, Any] = {
        "V2": {
            "settled": settled,
            "left_out": left,
            "passed": settled >= AGREE and left <= LEFT_OUT,
        }
    }
    v3: dict[str, Any] = {}
    for w in "AP":
        rows = [
            u["later"] for u in units[w] if all(u["later"][m] for m in ("E0", "E1", "T fitted"))
        ]
        n, expected = column(rows, "T", "n"), column(rows, "T", "expected")
        ratio = float(expected.sum() / n.sum())
        error = float(np.std(expected - ratio * n, ddof=1) * math.sqrt(n.size) / n.sum())
        ahead = {
            m: float((column(rows, "T") - column(rows, m)).sum()) for m in ("E0", "E1", "T fitted")
        }
        v3[w] = {
            "expected over observed": ratio,
            "standard_error": error,
            "nats ahead": ahead,
            "passed": abs(ratio - 1.0) <= Z * error and min(ahead.values()) > 0.0,
        }
    out["V3"] = v3 | {"passed": v3["A"]["passed"] and v3["P"]["passed"]}
    known = gain([u["later"] for u in at_truth], "E1", "E0")
    out["V4"] = known | {"passed": known["interval_95"][0] > 0.0}
    control = gain(
        [u["later"] for u in units["C"] if u["later"]["E0"] and u["later"]["E1"]], "E1", "E0"
    )
    out["V5"] = control | {"passed": control["interval_95"][0] > 0.0}
    again = gain([u["later"] for u in units["A"]], "E1 at truth", "E0 at truth")
    each = over_catalogues_error(units["A"])
    out["V6"] = again | {
        "pooled_standard_error": each,
        "passed": abs(again["value"] - ADR_0078) <= Z * each,
    }
    return out


def over_catalogues_error(units: Sequence[Mapping[str, Any]]) -> float:
    """The standard error of the pooled gain of E1 over E0 at the truth."""
    rows = [u["later"] for u in units]
    n = column(rows, "E0 at truth", "n")
    won = column(rows, "E1 at truth") - column(rows, "E0 at truth")
    rest = won - won.sum() / n.sum() * n
    return float(np.std(rest, ddof=1) * math.sqrt(n.size) / n.sum())


def hard_cut(catalogues: int = 4) -> dict[str, Any]:
    """Mark V1: rows from the split on are deleted, altered or added, and the fits made again."""
    checked = differing = 0
    for index in range(catalogues):
        cat = draw("AP"[index % 2], index)
        first = _bits(cat)
        for way in ("deleted", "altered", "added"):
            checked += 1
            differing += _bits(_changed(cat, way)) != first
    return {"fits_compared": 2 * checked, "changed": differing, "passed": differing == 0}


def _bits(cat: SyntheticCatalogue) -> tuple[bytes, ...]:
    known = training(cat, RIGHT)
    fits = [climb(base_of(m), known.start("g", "E0"), known, FREE[m]) for m in ("E0", "E1")]
    return tuple(np.asarray(f["x"]).tobytes() for f in fits)


def _changed(cat: SyntheticCatalogue, way: str) -> SyntheticCatalogue:
    """The same catalogue with other rows from the split on."""
    n = int(np.searchsorted(cat.days, SPLIT))
    made: dict[str, Any]
    columns = ("days", "lon", "lat", "bin_index", "recorded", "level", "raw_curve")
    if way == "deleted":
        made = {c: getattr(cat, c)[:n] for c in columns}
        return dataclasses.replace(cat, **made)
    if way == "altered":
        top = np.where(np.arange(len(cat)) >= n, cat.setup.law.top_level, cat.bin_index)
        return dataclasses.replace(
            cat, bin_index=top, lon=np.where(np.arange(len(cat)) >= n, 2.0, cat.lon)
        )
    big = {"days": SPLIT, "lon": 2.0, "lat": 3.0, "bin_index": cat.setup.law.top_level,
           "recorded": True, "level": 0, "raw_curve": 0.0}  # fmt: skip
    made = {c: np.insert(getattr(cat, c), n, big[c]) for c in columns}
    return dataclasses.replace(cat, **made)


def combine(work: Path) -> dict[str, Any]:
    """Every mark and every figure, from the catalogues finished in both worlds."""
    done = {p.stem for p in work.glob("*-*-*.json")}
    names = [n for n in queue() if n in done]
    units = {n: read(work, n) for n in names}

    def of(kind: str, world: str, limit: int) -> list[dict[str, Any]]:
        out = []
        for i in range(limit):
            if f"{kind}-{world}-{i:03d}" not in units:
                break
            out.append(units[f"{kind}-{world}-{i:03d}"])
        return out

    both = min(len(of("fitted", w, CATALOGUES)) for w in "AP")
    some = min(len(of("wrong", w, WRONG_CATALOGUES)) for w in "AP")
    fitted = {w: of("fitted", w, both) for w in "AP"} | {"C": of("fitted", "C", CONTROLS)}
    out: dict[str, Any] = {
        "label": "SYNTHETIC",
        "plan": "experiments/_fitted-recovery/plan.md",
        "code": code(),
        "processor_hours": round(spent_hours(work), 2),
        "marks": soundness(fitted, of("truth", "C", CONTROLS_AT_TRUTH)),
        "answers": {},
        "parameters": {w: parameters_of(fitted[w], w) for w in "APC"},
    }
    for w in "AP":
        out["answers"][f"{w} right"] = comparison(fitted[w])
        for name in WRONG:
            out["answers"][f"{w} {name}"] = comparison([u[name] for u in of("wrong", w, some)])
    small = [u["later"] for u in of("truth", "H", SMALL_LOSS)]
    missed = [u["missed_share"] for u in of("truth", "H", SMALL_LOSS)]
    if small:
        out["described: few events missing, at the truth"] = {
            "missed_share": float(np.mean(missed)),
            "T less E0": gain(small, "T", "E0"),
            "E1 less E0": gain(small, "E1", "E0"),
        }
    long = of("long", "L", LONG)
    if long:
        out["described: size of the fit"] = {
            name: {
                "fitted_targets": [u[name]["fitted_targets"] for u in long],
                "E1 less E0": gain(
                    [u[name]["later"] for u in long if all(u[name]["later"].values())], "E1", "E0"
                ),
            }
            for name in ("long", "short")
        }
    out["units"] = {n: {k: v for k, v in u.items() if k != "code"} for n, u in units.items()}
    return out


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("run", "combine", "hard-cut"))
    parser.add_argument("--only", nargs="*", help="units by name; indices from 900 are debugging")
    parser.add_argument("--work", type=Path, default=Path("data/interim/fitted-recovery"))
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if args.command == "run":
        return run(args.only or queue(), args.work)
    made = hard_cut() if args.command == "hard-cut" else combine(args.work)
    text = json.dumps(made, indent=1, allow_nan=False) + "\n"
    if args.out is None:
        sys.stdout.write(text)
    else:
        args.out.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

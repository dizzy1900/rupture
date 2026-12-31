"""Check the recorded-event score's derivatives, and a fit that uses them. SYNTHETIC only.

The protocol and its limits were declared in ADR-0091 in ``dbd513f``, before the derivatives were
written; the constants below repeat them::

    python -m rupture.pipelines.recorded_event_gradient_check --part differences --out a.json
    python -m rupture.pipelines.recorded_event_gradient_check --part leakage --out b.json
    python -m rupture.pipelines.recorded_event_gradient_check --part fits --arm E1 \\
        --first 0 --count 2 --out fits-E1-0.json
    python -m rupture.pipelines.recorded_event_gradient_check --combine a.json b.json ... --out c

``differences``
    Every derivative of every term against central differences of the *exact* pass, at one base
    point for E0 and E1, at each edge of the parameter ranges, and for wrong derivatives.
``leakage``
    Rows at or after 200 random instants deleted, altered or appended; bits compared.
``fits``
    L-BFGS from three starts on catalogues drawn from the model that is fitted.

:func:`fit` refuses a catalogue that is not labelled SYNTHETIC: no model has been fitted to real
rows, and doing so is another decision (ADR-0091).
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import math
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy.optimize import minimize

from rupture.pipelines.recorded_event_checks import SMALL_BLOCKS, leakage_check
from rupture.scoring.recorded_event.fast import omori_modes
from rupture.scoring.recorded_event.geometry import kernel_mass_in_region
from rupture.scoring.recorded_event.gradient import (
    KAPPA0,
    MAP_SLOPES,
    OMEGA,
    SLOPES,
    C,
    model_at,
    negative_score_per_target,
    omori_slopes,
    score_with_slopes,
    slopes_in_x,
    to_unconstrained,
)
from rupture.scoring.recorded_event.kernels import spatial_scale
from rupture.scoring.recorded_event.model import (
    IntensityModel,
    plain_etas,
    recorded_event_etas_i,
)
from rupture.scoring.recorded_event.score import EngineOptions, ScoreTable, evaluate
from rupture.scoring.recorded_event.synthetic import (
    TRUE_PARAMETERS,
    SyntheticCatalogue,
    SyntheticSetup,
    Thinning,
    default_setup,
    simulate,
    simulate_recorded_event_etas_i,
)

FloatArray = npt.NDArray[np.float64]

# Declared in ADR-0091 before the code. Do not edit after a run.
STEPS = (1e-2, 1e-3, 1e-4, 1e-5)
TOLERANCE = 1e-6
FALL = 30.0
ALREADY_SMALL = 1e-8
WRONG_BY = 1.001
ETA = 0.7
EDGES: tuple[tuple[str, float], ...] = (
    ("omega", -0.85),
    ("omega", 0.0),
    ("omega", 0.95),
    ("c", 1e-5),
    ("c", 1.0),
    ("tau", 10.0),
    ("tau", 1e6),
    ("d", 1e-3),
    ("d", 100.0),
    ("rho", 0.1),
    ("rho", 1.0),
    ("rho", 2.5),
    ("gamma", 0.0),
    ("gamma", 2.0),
    ("alpha", 0.0),
    ("alpha", 1.2 * math.log(10.0)),
    ("eta", 0.0),
    ("eta", 1.5),
)
BASE = TRUE_PARAMETERS.replaced(rho=0.7, a=1.7)
"""The generator's parameters, moved off ``rho = 1``, which is itself an edge here."""
TERMS = ("log_rate", "compensator", "total")

ARMS = ("E0", "E1")
CATALOGUES = 12
STARTS = 3
END_DAYS = 2100.0
MAX_EVALUATIONS = 300
SAME_MAXIMUM = 0.01
SUCCESS_SHARE = 0.9
BIAS_LIMIT = 4.0
SEED = 20261230
DISPLACEMENT = np.array([1.0, 0.7, 0.5, 1.5, 0.5, 1.0, 1.0, 0.5, 0.5, 0.5])
_LN = math.log
BOX: tuple[tuple[float, float], ...] = (
    (_LN(1e-12), _LN(1e3)),
    (_LN(1e-12), _LN(1e3)),
    (-3.0, 8.0),
    (_LN(1e-8), _LN(1e2)),
    (-12.0, 12.0),
    (0.0, _LN(1e8)),
    (_LN(1e-6), _LN(1e4)),
    (-3.0, 5.0),
    (_LN(0.02), _LN(20.0)),
    (-3.0, 4.0),
)
FUNCTION_TOLERANCE = 1e-12
GRADIENT_TOLERANCE = 1e-6

EXACT = EngineOptions(source_block=64, target_block=16, piece_block=16)
FAST = dataclasses.replace(EXACT, method="fast")


# --------------------------------------------------------------------------- differences
def small_catalogue() -> SyntheticCatalogue:
    """The first SYNTHETIC draw of 240 days with ten targets or more at raised completeness."""
    setup = dataclasses.replace(default_setup("hard"), auxiliary_days=40.0, end_days=240.0)
    for index in range(200):
        cat = simulate(np.random.default_rng([SEED, 1, index]), setup)
        inside = cat.recorded & (cat.days >= 40.0) & (cat.bin_index >= cat.level)
        if int(np.sum(inside & (cat.level > 0))) >= 10:
            return cat
    msg = "no SYNTHETIC draw with raised completeness"
    raise RuntimeError(msg)


def edge_point(name: str, value: float) -> FloatArray:
    """``x`` at :data:`BASE` with one parameter moved; ``kappa0`` and ``alpha`` stay put."""
    x = to_unconstrained(BASE, ETA)
    if name == "omega":
        x[OMEGA] = to_unconstrained(BASE.replaced(omega=value))[OMEGA]
    else:
        logarithm = {"c": "ln_c", "tau": "ln_tau", "d": "ln_d", "rho": "ln_rho"}.get(name)
        x[SLOPES.index(logarithm or name)] = value if logarithm is None else math.log(value)
    return x


Slopes = dict[str, FloatArray]


def names_of(model: IntensityModel) -> tuple[str, ...]:
    """What the entries of ``x`` stand for."""
    return SLOPES if model.background is None else SLOPES + MAP_SLOPES


def analytic(
    model: IntensityModel, x: FloatArray, cat: SyntheticCatalogue, options: EngineOptions = FAST
) -> Slopes:
    """The derivatives in ``x`` of the terms compared, parameter last."""
    s, at = cat.setup, model_at(model, x)
    given = (cat.as_recorded(), s.law, cat.steps(), s.geometry, windows_of(cat))
    table, slopes = score_with_slopes(at, *given, options=options, in_sample=True)
    n = table.n_targets
    p, share = at.parameters, None if at.background is None else at.background.share
    return {
        "log_rate": slopes_in_x(slopes.log_rate, p, share),
        "compensator": slopes_in_x(slopes.compensator_by_level(), p, share) / n,
        "total": slopes_in_x(slopes.total(), p, share) / n,
    }


def windows_of(cat: SyntheticCatalogue) -> list[tuple[float, float]]:
    """Two windows with a gap between them."""
    lo, hi = cat.setup.window
    return [(lo, lo + 60.0), (lo + 70.0, hi)]


def differences(
    model: IntensityModel, x: FloatArray, cat: SyntheticCatalogue, parameter: int
) -> list[Slopes]:
    """Central differences of the exact pass in one parameter, one entry per step."""
    s = cat.setup
    given = (cat.as_recorded(), s.law, cat.steps(), s.geometry, windows_of(cat))

    def table(shift: float) -> ScoreTable:
        moved = x.copy()
        moved[parameter] += shift
        return evaluate(model_at(model, moved), *given, options=EXACT, in_sample=True)

    out = []
    for h in STEPS:
        up, down = table(h), table(-h)
        n = up.n_targets
        out.append(
            {
                "log_rate": (up.log_rate - down.log_rate) / (2.0 * h),
                "compensator": (up.compensator_by_level() - down.compensator_by_level())
                / (2.0 * h * n),
                "total": np.asarray((up.total() - down.total()) / (2.0 * h * n)),
            }
        )
    return out


def errors(found: list[Slopes], claimed: Slopes, parameter: int) -> dict[str, list[float]]:
    """Per term, the error at each step: worst target, sum over levels, and the total's own."""
    out: dict[str, list[float]] = {}
    for term, reduce in (("log_rate", np.max), ("compensator", np.sum), ("total", np.sum)):
        gaps = [np.abs(step[term] - claimed[term][..., parameter]) for step in found]
        out[term] = [float(reduce(gap)) for gap in gaps]
    return out


def _close(error: dict[str, list[float]]) -> bool:
    """Every term within the tolerance at its best step, and finite at every step."""
    return all(
        any(e <= TOLERANCE for e in steps) and all(math.isfinite(e) for e in steps)
        for steps in error.values()
    )


def judge(error: dict[str, list[float]]) -> bool:
    """The declared rule for one parameter. A NaN fails it."""
    coarse, finer = error["total"][:2]
    return _close(error) and (coarse < ALREADY_SMALL or finer * FALL <= coarse)


def mass_errors(
    x: FloatArray, cat: SyntheticCatalogue, options: EngineOptions = FAST
) -> dict[str, list[float]]:
    """The kernel mass's derivatives at every source, worst source at each step."""
    s, rec = cat.setup, cat.as_recorded()
    model = model_at(plain_etas(BASE), x[: len(SLOPES)])
    given = (rec, s.law, cat.steps(), s.geometry, windows_of(cat))
    claimed = score_with_slopes(model, *given, options=options)[1].kernel_mass
    p = model.parameters
    delta = spatial_scale(p, rec.bin_index, s.law.delta_m)

    def mass(in_delta: float, in_rho: float) -> FloatArray:
        return kernel_mass_in_region(
            rec.lon, rec.lat, delta * math.exp(in_delta), p.rho + in_rho, s.geometry
        )

    out: dict[str, list[float]] = {"ln_delta": [], "rho": []}
    for h in STEPS:
        for column, (name, shift) in enumerate((("ln_delta", (h, 0.0)), ("rho", (0.0, h)))):
            found = (mass(*shift) - mass(-shift[0], -shift[1])) / (2.0 * h)
            out[name].append(float(np.max(np.abs(found - claimed[:, column]))))
    return out


def check_point(
    model: IntensityModel,
    x: FloatArray,
    cat: SyntheticCatalogue,
    options: EngineOptions = FAST,
    measured: dict[int, list[Slopes]] | None = None,
) -> dict[str, Any]:
    """Every parameter and term at one point; ``options`` chooses whose derivatives are judged.

    ``measured`` keeps the differences, for a second call at the same point with other options."""
    measured = {} if measured is None else measured
    claimed = analytic(model, x, cat, options)
    per: dict[str, dict[str, list[float]]] = {}
    for k, name in enumerate(names_of(model)):
        if name == "eta" and model.name == "E0":
            continue
        if k not in measured:
            measured[k] = differences(model, x, cat, k)
        per[name] = errors(measured[k], claimed, k)
    mass = mass_errors(x, cat, options)
    passed = all(judge(e) for e in per.values()) and _close(mass)
    best = {t: float(np.max([np.min(e[t]) for e in per.values()])) for t in TERMS}
    best["kernel_mass"] = float(np.max([np.min(steps) for steps in mass.values()]))
    return {"largest_best_step_error": best, "passed": passed, "errors_by_step": per | {"P": mass}}


def wrong_derivatives(model: IntensityModel, cat: SyntheticCatalogue) -> dict[str, bool]:
    """Whether each deliberately wrong derivative is refused. All have to be."""
    x = to_unconstrained(BASE, ETA)
    right = analytic(model, x, cat)
    found = {k: differences(model, x, cat, k) for k in range(len(SLOPES))}
    refused = {}
    for k, name in enumerate(SLOPES):
        scaled = {term: values * WRONG_BY for term, values in right.items()}
        refused[f"{name} times {WRONG_BY}"] = not judge(errors(found[k], scaled, k))
    # d ln I / d ln c forgotten: every term keeps that multiple of its triggered part.
    ln_i_c = omori_slopes(BASE, omori_modes(BASE)).ln_i_c
    forgot = {term: values.copy() for term, values in right.items()}
    for values in forgot.values():
        values[..., C] += ln_i_c * values[..., KAPPA0]
    refused["ln_c without the normaliser"] = not judge(errors(found[C], forgot, C))
    return refused


def difference_check(cases: Sequence[str] | None = None) -> dict[str, Any]:
    """The base point for E0 and E1, every edge for E1, and the wrong derivatives."""
    cat = small_catalogue()
    e0, e1 = plain_etas(BASE), recorded_event_etas_i(BASE)
    base = to_unconstrained(BASE, ETA)
    points = {"E0 base": (e0, to_unconstrained(BASE)), "E1 base": (e1, base)}
    for name, value in EDGES:
        points[f"E1 {name}={value:g}"] = (e1, edge_point(name, value))
    done = {
        name: check_point(model, x, cat)
        for name, (model, x) in points.items()
        if cases is None or name in cases
    }
    wrong = wrong_derivatives(e1, cat)
    rec = cat.as_recorded()
    target = rec.in_domain() & (rec.days >= cat.setup.auxiliary_days)
    return {
        "label": "SYNTHETIC",
        "rows": len(rec),
        "targets": int(target.sum()),
        "targets_at_raised_completeness": int(np.sum(target & (rec.level > 0))),
        "steps": list(STEPS),
        "tolerance": TOLERANCE,
        "points": done,
        "wrong_derivatives_refused": wrong,
        "passed": all(p["passed"] for p in done.values()) and all(wrong.values()),
    }


# --------------------------------------------------------------------------- fits
def fit(
    model: IntensityModel,
    x0: FloatArray,
    cat: SyntheticCatalogue,
    free: Sequence[int],
    *,
    window: tuple[float, float] | None = None,
    limits: Sequence[tuple[float, float]] = BOX,
    path: list[FloatArray] | None = None,
) -> dict[str, Any]:
    """One L-BFGS run from ``x0`` over the entries ``free``; the others stay at ``x0``. It is fitted
    on ``window``, by default the catalogue's own, inside the box ``limits``. Every ``x`` evaluated
    is appended to ``path``."""
    rec, s = cat.as_recorded(), cat.setup
    if not rec.synthetic:
        msg = "only SYNTHETIC catalogues are fitted here"
        raise ValueError(msg)
    lo, hi = window or s.window
    given = (model, rec, s.law, cat.steps(), s.geometry, [(lo, hi)])
    index = np.asarray(free, dtype=np.int64)
    evaluations = 0

    def objective(moved: FloatArray) -> tuple[float, FloatArray]:
        nonlocal evaluations
        evaluations += 1
        x = x0.copy()
        x[index] = moved
        if path is not None:
            path.append(x)
        value, slope = negative_score_per_target(x, *given)
        return value, slope[index]

    started = time.process_time()
    box = [limits[k] for k in free]
    result: dict[str, Any] = {"start": x0.tolist()}
    try:
        found = minimize(
            objective,
            x0[index],
            jac=True,
            method="L-BFGS-B",
            bounds=box,
            options={
                "maxfun": MAX_EVALUATIONS,
                "maxiter": MAX_EVALUATIONS,
                "ftol": FUNCTION_TOLERANCE,
                "gtol": GRADIENT_TOLERANCE,
                "maxcor": 20,
            },
        )
    except (ValueError, OverflowError) as error:  # what the engine refuses a point with
        return result | {"failure": f"refused: {error}", "evaluations": evaluations}
    x = x0.copy()
    x[index] = found.x
    names = names_of(model)
    on_box = [names[k] for k, (a, b) in zip(free, box, strict=True) if not a < x[k] < b]
    failure = None
    if not found.success:
        failure = f"not converged: {found.message}"
    elif on_box:
        failure = f"on the box: {on_box}"
    n = int(np.sum(rec.in_domain() & (rec.days >= lo) & (rec.days < hi)))
    return result | {
        "x": x.tolist(),
        "score": -float(found.fun) * n,
        "largest_slope_per_target": float(np.max(np.abs(found.jac))),
        "evaluations": evaluations,
        "processor_seconds": round(time.process_time() - started, 1),
        "failure": failure,
    }


def fit_setup(arm: str) -> SyntheticSetup:
    thinning: Thinning = "none" if arm == "E0" else "hard"
    return dataclasses.replace(default_setup(thinning), end_days=END_DAYS)


def fit_catalogue(arm: str, index: int) -> dict[str, Any]:
    """Every start on one catalogue drawn from the arm's own model."""
    setup = fit_setup(arm)
    rng = np.random.default_rng([SEED, 2, ARMS.index(arm), index])
    if arm == "E0":
        cat, model, eta = simulate(rng, setup), plain_etas(setup.parameters), 1.0
    else:
        cat = simulate_recorded_event_etas_i(rng, setup, weight_exponent=ETA)
        model, eta = recorded_event_etas_i(setup.parameters), ETA
    truth = to_unconstrained(setup.parameters, eta)
    free = range(9 if arm == "E0" else 10)
    rec = cat.as_recorded()
    target = rec.in_domain() & (rec.days >= setup.auxiliary_days)
    at_truth, _ = negative_score_per_target(
        truth, model, rec, setup.law, cat.steps(), setup.geometry, [setup.window]
    )
    shifts = rng.uniform(-1.0, 1.0, (STARTS, len(SLOPES))) * DISPLACEMENT
    if arm == "E0":
        shifts[:, 9] = 0.0
    return {
        "arm": arm,
        "index": index,
        "rows": len(rec),
        "targets": int(target.sum()),
        "targets_at_raised_completeness": int(np.sum(target & (rec.level > 0))),
        "truth": truth.tolist(),
        "score_at_truth": -at_truth * int(target.sum()),
        "fits": [fit(model, truth + shift, cat, free) for shift in shifts],
    }


def summarise(catalogues: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """The declared marks, per arm."""
    out: dict[str, Any] = {"label": "SYNTHETIC"}
    for arm in ARMS:
        mine = sorted((c for c in catalogues if c["arm"] == arm), key=lambda c: int(c["index"]))
        if [c["index"] for c in mine] != list(range(CATALOGUES)):
            msg = f"{arm}: need catalogues 0 to {CATALOGUES - 1}, once each"
            raise ValueError(msg)
        out[arm] = _summary(arm, mine)
    return out | {"passed": all(out[arm]["passed"] for arm in ARMS)}


def _summary(arm: str, mine: Sequence[dict[str, Any]]) -> dict[str, Any]:
    failures, best, above_truth, evaluations = [], [], 0, []
    for c in mine:
        good = [f for f in c["fits"] if f["failure"] is None]
        top = max((f["score"] for f in c["fits"] if "score" in f), default=-math.inf)
        for number, f in enumerate(c["fits"]):
            why = f["failure"]
            if why is None and not f["score"] >= top - SAME_MAXIMUM:
                why = f"ends {top - f['score']:.3g} nats below the best start"
            if why is not None:
                failures.append({"catalogue": c["index"], "start": number, "why": why})
            evaluations.append(f["evaluations"])
        if good:
            winner = max(good, key=lambda f: float(f["score"]))
            best.append(np.asarray(winner["x"]) - np.asarray(c["truth"]))
            above_truth += int(winner["score"] >= c["score_at_truth"])
    error = np.asarray(best)[:, : 9 if arm == "E0" else 10]
    n = len(error)
    scatter = error.std(axis=0, ddof=1)
    in_errors = error.mean(axis=0) / (scatter / math.sqrt(n))
    starts = len(mine) * STARTS
    share = 1.0 - len(failures) / starts
    names = ["logit_omega" if name == "omega" else name for name in SLOPES]
    return {
        "catalogues": len(mine),
        "catalogues_with_a_fit": n,
        "targets": [c["targets"] for c in mine],
        "targets_at_raised_completeness": [c["targets_at_raised_completeness"] for c in mine],
        "starts": starts,
        "failures": failures,
        "share_of_starts_that_succeed": share,
        "best_score_at_least_the_truths": above_truth,
        "median_evaluations": float(np.median(evaluations)),
        "parameters": {
            names[k]: {
                "truth": mine[0]["truth"][k],
                "bias": float(error[:, k].mean()),
                "median_error": float(np.median(error[:, k])),
                "scatter": float(scatter[k]),
                "bias_in_standard_errors": float(in_errors[k]),
            }
            for k in range(error.shape[1])
        },
        "passed": bool(
            share >= SUCCESS_SHARE
            and above_truth == len(mine)
            and np.all(np.abs(in_errors) <= BIAS_LIMIT)
        ),
    }


# --------------------------------------------------------------------------- the command
def combine(paths: Sequence[Path]) -> dict[str, Any]:
    """One evidence file. Fits are pooled and judged; timings are kept as they are."""
    out: dict[str, Any] = {}
    fits: list[dict[str, Any]] = []
    timings: list[dict[str, Any]] = []
    for path in paths:
        given = json.loads(path.read_text())
        if "processor_seconds" in given:
            timings.append(given)
            continue
        fits += given.pop("fits", [])
        if set(given) & set(out):
            msg = f"{path}: {sorted(set(given) & set(out))} already given"
            raise ValueError(msg)
        out |= given
    if fits:
        out |= {"recovery": summarise(fits), "fits": fits}
    return out | ({"timings": timings} if timings else {})


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="recorded_event_gradient_check", description=__doc__)
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("--part", choices=("differences", "leakage", "fits"))
    what.add_argument("--combine", type=Path, nargs="+")
    parser.add_argument("--arm", choices=ARMS, default="E0")
    parser.add_argument("--first", type=int, default=0)
    parser.add_argument("--count", type=int, default=1)
    parser.add_argument("--out", type=Path)
    options = parser.parse_args(argv)
    result: dict[str, Any]
    if options.combine:
        result = combine(options.combine)
    elif options.part == "differences":
        result = {"differences": difference_check()}
    elif options.part == "leakage":
        small = dataclasses.replace(SMALL_BLOCKS, method="fast")
        result = {"leakage": leakage_check(options=small, slopes=True)}
    else:
        chosen = range(options.first, options.first + options.count)
        result = {"fits": [fit_catalogue(options.arm, i) for i in chosen]}
    text = json.dumps(result, indent=1, sort_keys=True) + "\n"
    if options.out is not None:
        options.out.write_text(text)
    else:
        sys.stdout.write(text)
    checks = [v for v in result.values() if isinstance(v, dict)]
    return 0 if all(v.get("passed", True) for v in checks) else 1


if __name__ == "__main__":
    sys.exit(main())

"""Runs the marks of ``experiments/_forecaster-stage-2/comparator-plan.md`` (ADR-0101).

SYNTHETIC only. ``PART FIRST:STOP --work DIR`` does units and leaves one file each, so it can be
stopped and begun again; :mod:`rupture.pipelines.comparator_judge` judges them. A unit is kept only
for the code that made it, and the judge is not part of that code.
"""

from __future__ import annotations

import argparse
import dataclasses
import functools
import hashlib
import json
import math
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy.stats import kstest

from rupture.domain.recorded_events import LevelSteps, event_levels, level_steps
from rupture.pipelines.comparator_fit import (
    HALF_LIFE,
    LENGTH,
    PSI,
    Fitted,
    fit_global,
    fit_regional,
    polish,
)
from rupture.pipelines.comparator_truth import (
    CeilingError,
    Device,
    simulate_adaptive,
    slow_global,
    slow_periodic_refit,
    slow_regional,
)
from rupture.scoring.recorded_event.background import SmoothedBackground
from rupture.scoring.recorded_event.comparators import (
    Adapted,
    GlobalMultiplier,
    GlobalObjective,
    Pass,
    Problem,
    RegionalMultiplier,
    RegionalPass,
    Scales,
    global_multiplier,
    periodic_refit,
    prepare,
)
from rupture.scoring.recorded_event.kernels import EtasParameters, branching_ratio
from rupture.scoring.recorded_event.model import IntensityModel, recorded_event_etas_i
from rupture.scoring.recorded_event.score import (
    EngineOptions,
    RecordedCatalogue,
    ScoreTable,
    _code_digest,
    _source_weights,
    evaluate,
    training_map,
)
from rupture.scoring.recorded_event.synthetic import (
    SyntheticCatalogue,
    SyntheticSetup,
    default_setup,
)

FloatArray = npt.NDArray[np.float64]
SEED = 20270202
ETA, BRANCHING = 0.6, 0.6
TARGETS, START, END, CHANGE, SPLIT = 1000.0, 100.0, 1300.0, 700.0, 940.0
C2 = GlobalMultiplier(psi=0.1, half_life=60.0)
C3 = RegionalMultiplier(psi=0.5, length=40.0, half_life=180.0)
NO_C2, NO_C3 = GlobalMultiplier(0.0, 1.0), RegionalMultiplier(0.0, 1.0, 1.0)
WORLDS = ("nothing changes", "productivity falls", "west is lower", "C2's law", "C3's law")
MANY, OWN = 40, 200
FILE = Path(__file__).resolve()


def parameters(targets: float = TARGETS, days: float = END - START) -> EtasParameters:
    """The plan's true values, scaled to the branching ratio and to the expected number."""
    setup = default_setup("hard")
    p = EtasParameters(
        log10_mu=0.0, log10_k0=0.0, a=1.1 + 0.8 * 1.2, log10_c=math.log10(0.005), omega=0.1,
        log10_tau=math.log10(365.0), log10_d=math.log10(0.5), gamma=1.2, rho=0.8,
    )  # fmt: skip
    ratio = branching_ratio(p, setup.law.probabilities(), setup.law.delta_m)
    # Half the targets are background, as test draws of this setting showed before any mark was run.
    rate = 0.5 * targets / (days * setup.geometry.area_km2())
    return dataclasses.replace(p, log10_k0=math.log10(BRANCHING / ratio), log10_mu=math.log10(rate))


def setting(targets: float = TARGETS, end: float = END) -> SyntheticSetup:
    return dataclasses.replace(
        default_setup("hard"),
        parameters=parameters(targets, end - START), auxiliary_days=START, end_days=end,
    )  # fmt: skip


def base_of(p: EtasParameters, held: SmoothedBackground | None = None) -> IntensityModel:
    model = dataclasses.replace(recorded_event_etas_i(p), name="base", weight_exponent=ETA)
    return dataclasses.replace(model, background=held)


def scaled(p: EtasParameters, a: float, b: float) -> EtasParameters:
    return dataclasses.replace(
        p, log10_mu=p.log10_mu + math.log10(a), log10_k0=p.log10_k0 + math.log10(b)
    )


def own_device(index: int) -> Device:
    return C2 if index % 2 == 0 else C3


def windows(start: float, end: float, step: float = 30.0) -> tuple[tuple[float, float], ...]:
    n = round((end - start) / step)
    return tuple((start + step * k, start + step * (k + 1)) for k in range(n))


def problem_of(
    cat: SyntheticCatalogue,
    scored: tuple[tuple[float, float], ...],
    rows: RecordedCatalogue | None = None,
    steps: LevelSteps | None = None,
) -> Problem:
    s, rows = cat.setup, rows or cat.as_recorded()
    return Problem(rows, s.law, steps or cat.steps(), s.geometry, scored, START)


def draw(  # noqa: PLR0917 - which stream, then what is drawn
    mark: int,
    index: int,
    setup: SyntheticSetup,
    device: Device = None,
    change: Callable[[float, float], float] | None = None,
    between: tuple[int, int] = (30, 100_000),
) -> tuple[SyntheticCatalogue, FloatArray, int]:
    """Catalogue ``index`` of a mark, and how many draws were thrown away before it."""
    rng = np.random.default_rng([SEED, mark, index])
    for thrown in range(200):
        try:
            cat, factor = simulate_adaptive(
                rng, setup, weight_exponent=ETA, device=device, change=change
            )
        except CeilingError:
            continue
        if between[0] <= int(np.sum(cat.days >= START)) <= between[1]:
            return cat, factor, thrown
    msg = f"mark {mark}, catalogue {index}: no draw in 200"
    raise RuntimeError(msg)


def differences(table: ScoreTable, log_rate: FloatArray, spent: FloatArray) -> dict[str, float]:
    return {
        "log_rate": float(np.max(np.abs(table.log_rate - log_rate))),
        "compensator": float(np.max(np.abs(table.compensator() / spent - 1.0))),
    }


def _map(cat: SyntheticCatalogue, end: float) -> SmoothedBackground:
    s = cat.setup
    made = training_map(
        base_of(s.parameters), cat.as_recorded(), s.law, cat.steps(), s.geometry, (START, end)
    )
    return SmoothedBackground(made, 0.4, 30.0)


# --------------------------------------------------------------------------- B1 and B2
def unit_nesting(index: int) -> dict[str, Any]:
    device: Device = (None, C2, C3)[index % 3]
    cat, _, _ = draw(1, index, setting(500.0), device)
    s, out = cat.setup, {}
    for name, held in (("E1", None), ("E2", _map(cat, 130.0))):
        base, problem = base_of(s.parameters, held), problem_of(cat, windows(130.0, END))
        engine = functools.partial(
            evaluate, base, problem.catalogue, s.law, problem.steps, s.geometry, problem.windows,
            options=EngineOptions(),
        )  # fmt: skip
        plain = engine()
        made, run = prepare(base, problem), RegionalPass(base, problem)
        for label, table in (
            ("C1", periodic_refit(made, refit=False).table),
            ("C2", global_multiplier(made, GlobalMultiplier(0.0, 60.0)).table),
            ("C3", run.run(RegionalMultiplier(0.0, 40.0, 180.0)).table),
        ):
            out[f"{name} {label}"] = differences(table, plain.log_rate, plain.compensator())
        on = run.run(C3)
        weight = _source_weights(base, problem.catalogue, s.law, None, None)[1] * on.source_factor
        handed = engine(source_weight_override=weight)
        out[f"{name} C3 on"] = differences(on.table, handed.log_rate, handed.compensator())
        out[f"{name} C3 on"]["furthest M from 1"] = float(np.max(np.abs(on.source_factor - 1.0)))
    return {"targets": int(np.sum(cat.days >= START)), "differences": out}


def unit_slow(index: int) -> dict[str, Any]:
    device = own_device(index)
    cat, _, _ = draw(2, index, setting(110.0, 220.0), device, between=(60, 200))
    held = _map(cat, 130.0) if index >= 3 else None
    base = base_of(cat.setup.parameters, held)
    problem = problem_of(cat, windows(130.0, 220.0))
    made = prepare(base, problem)
    c2, c3 = GlobalMultiplier(0.3, 30.0), RegionalMultiplier(1.0, 40.0, 60.0)
    quick = {
        "C1": periodic_refit(made),
        "C2": global_multiplier(made, c2),
        "C3": RegionalPass(base, problem).run(c3),
    }
    slow = {
        "C1": slow_periodic_refit(base, problem),
        "C2": slow_global(base, problem, c2),
        "C3": slow_regional(base, problem, c3),
    }
    out = {k: differences(quick[k].table, slow[k].log_rate, slow[k].compensator) for k in quick}
    w = np.searchsorted([a for a, _ in problem.windows], cat.days[quick["C1"].table.target_row])
    both = np.stack((quick["C1"].background_factor, quick["C1"].triggered_factor), axis=1)
    out["C1"]["factor"] = float(np.max(np.abs(both / slow["C1"].factors[w - 1] - 1.0)))
    out["C2"]["factor"] = float(np.max(np.abs(quick["C2"].triggered_factor - slow["C2"].factors)))
    out["C3"]["factor"] = float(np.max(np.abs(quick["C3"].source_factor - slow["C3"].factors)))
    return {"targets": int(np.sum(cat.days >= START)), "differences": out}


# --------------------------------------------------------------------------- B3
def _rebuilt(
    cat: SyntheticCatalogue, days: FloatArray, lon: FloatArray, lat: FloatArray, bins: Any
) -> tuple[RecordedCatalogue, LevelSteps]:
    """The catalogue of these rows, with levels and curve worked out from them alone."""
    s, law = cat.setup, cat.setup.law
    magnitudes = law.m_ref + law.delta_m * bins
    given: Callable[[], dict[str, Any]] = functools.partial(
        dict, curve=s.curve, m_ref=law.m_ref, delta_m=law.delta_m, max_level=law.top_level
    )
    level = event_levels(days, magnitudes, **given())
    steps = level_steps(days, magnitudes, window=(0.0, s.end_days), **given())
    return (
        RecordedCatalogue(
            days=days, lon=lon, lat=lat, bin_index=bins, level=level, dataset="SYNTHETIC-altered"
        ),
        steps,
    )  # fmt: skip


def _known(got: Adapted, days: FloatArray, t: float, limit: int) -> tuple[bytes, ...]:
    """Everything that belongs to a time up to ``t``, as bytes. ``limit`` rows lie before ``t``."""
    table = got.table
    early = table.target_row < limit
    ended = table.windows[:, 1] <= t
    begun = days[:limit] < t
    factors = got.source_factor[:limit][begun] if got.source_factor.size else np.empty(0)
    return tuple(
        np.ascontiguousarray(v).tobytes()
        for v in (
            table.log_rate[early], table.log_temporal_rate[early], got.background_factor[early],
            got.triggered_factor[early], table.compensator()[ended], factors,
        )
    )  # fmt: skip


def _peek(got: Adapted, days: FloatArray) -> Adapted:
    """The same comparator, wrongly using the factor in force a day later (C1: a window later)."""
    table, step = got.table, 30.0 if got.at_floor < 0.0 else 1.0
    if got.source_factor.size:
        later = np.minimum(np.searchsorted(days, np.floor(days) + 1.0), days.size - 1)
        return dataclasses.replace(got, source_factor=got.source_factor[later])
    at = days[table.target_row]
    later = np.minimum(np.searchsorted(at, at + step), at.size - 1)
    return dataclasses.replace(got, triggered_factor=got.triggered_factor[later])


def _all_three(base: IntensityModel, problem: Problem) -> dict[str, Adapted]:
    made = prepare(base, problem)
    return {
        # at_floor marks C1 for _peek: it looks a window ahead, not a day.
        "C1": dataclasses.replace(periodic_refit(made), at_floor=-1.0),
        "C2": global_multiplier(made, GlobalMultiplier(0.3, 30.0)),
        "C3": RegionalPass(base, problem).run(RegionalMultiplier(1.0, 40.0, 60.0)),
    }


def unit_ahead(index: int) -> dict[str, Any]:
    cat, _, _ = draw(3, index, setting(250.0, 400.0), own_device(index), between=(150, 500))
    rng = np.random.default_rng([SEED, 33, index])
    whole, steps = _rebuilt(cat, cat.days, cat.lon, cat.lat, cat.bin_index)
    base = base_of(cat.setup.parameters, _map(cat, 130.0) if index % 2 else None)
    scored = windows(130.0, 400.0)
    truth = _all_three(base, problem_of(cat, scored, whole, steps))
    wrong = {k: _peek(v, cat.days) for k, v in truth.items()}
    changed = {k: 0 for k in truth}
    caught = {k: 0 for k in truth}
    compared = 0
    eligible = cat.days[cat.days > 135.0]
    for number in range(50):
        # Half the instants are a row's own, where "strictly before" matters most.
        own = number % 2 == 0
        t = float(rng.choice(eligible)) if own else float(rng.uniform(135.0, 395.0))
        n = int(np.searchsorted(cat.days, t, side="left"))
        later = cat.days.size - n
        kind = number % 3
        if kind == 0:  # deleted
            rows: tuple[Any, ...] = tuple(
                v[:n] for v in (cat.days, cat.lon, cat.lat, cat.bin_index)
            )
        else:
            # Every later row replaced by another, or all of them kept and new ones put among them.
            new = later if kind == 1 else int(rng.integers(1, 60))
            days = t + (400.0 - t) * rng.random(new)
            days[:1] = t  # one of them at the very instant
            place = 0.05 + 3.9 * rng.random((2, new))
            fresh = (days, place[0], 1.0 + place[1], rng.integers(0, 40, new))
            old = (cat.days, cat.lon, cat.lat, cat.bin_index)
            after = [
                np.concatenate((b, a[n:])) if kind == 2 else b
                for a, b in zip(old, fresh, strict=True)
            ]
            order = np.argsort(after[0], kind="stable")
            rows = tuple(np.concatenate((a[:n], b[order])) for a, b in zip(old, after, strict=True))
        altered, new_steps = _rebuilt(cat, rows[0], rows[1], rows[2], rows[3])
        got = _all_three(base, problem_of(cat, scored, altered, new_steps))
        compared += int(np.sum(truth["C2"].table.target_row < n))
        for k in truth:
            changed[k] += _known(got[k], altered.days, t, n) != _known(truth[k], cat.days, t, n)
            peeked = _peek(got[k], altered.days)
            caught[k] += _known(peeked, altered.days, t, n) != _known(wrong[k], cat.days, t, n)
    return {"instants": 50, "rates_compared": compared, "changed": changed, "caught": caught}


# --------------------------------------------------------------------------- B4, B5, B7, B8
@functools.lru_cache(maxsize=100)
def own_catalogue(which: str, index: int) -> tuple[SyntheticCatalogue, int]:
    cat, _, thrown = draw({"C2": 4, "C3": 5}[which], index, setting(), C2 if which == "C2" else C3)
    return cat, thrown


def _rescaled(made: Pass, got: Adapted) -> float:
    """p-value of the uniform law for the rescaled times of the targets, given their number."""
    clock = np.cumsum(got.piece_spent)
    at = clock[np.searchsorted(made.piece_end, made.target_days, side="left")]
    return float(kstest(at / clock[-1], "uniform").pvalue)


def _scorer(which: str, cat: SyntheticCatalogue) -> tuple[Pass, RegionalPass | None, Any]:
    problem = problem_of(cat, windows(START, END))
    base = base_of(cat.setup.parameters)
    made = prepare(base, problem)
    if which == "C2":
        objective = GlobalObjective(made)
        return made, None, lambda at, b: objective(GlobalMultiplier(*at), Scales(1.0, b))
    run = RegionalPass(base, problem)
    return made, run, lambda at, b: run.score(RegionalMultiplier(*at), Scales(1.0, b))


TRUTH = {"C2": [C2.psi, C2.half_life], "C3": [C3.psi, C3.length, C3.half_life]}
BOUNDS = {"C2": (PSI, HALF_LIFE), "C3": (PSI, LENGTH, HALF_LIFE)}


def unit_own(which: str, index: int) -> dict[str, Any]:
    """B7 for every catalogue; the fits of B4 or B5 and B8 for the first forty."""
    cat, thrown = own_catalogue(which, index)
    made, run, score = _scorer(which, cat)
    truth = global_multiplier(made, C2) if run is None else run.run(C3)
    out: dict[str, Any] = {
        "thrown": thrown,
        "targets": int(made.target_row.size),
        "expected": float(np.sum(truth.piece_spent)),
        "p": _rescaled(made, truth),
        "at_limit": truth.at_limit,
        "at_floor": truth.at_floor,
    }
    if index < MANY:
        began = time.process_time()
        fitted = fit_global(made) if run is None else fit_regional(run, made)
        spent = time.process_time() - began
        at, b, best, _ = polish(score, TRUTH[which], 1.0, BOUNDS[which])
        out |= {
            "fit": _plain(fitted), "fit_seconds": spent, "at_truth": score(TRUTH[which], 1.0),
            "from_truth": {"at": at, "b": b, "score": best},
        }  # fmt: skip
    return out


def _plain(f: Fitted) -> dict[str, Any]:
    at = None if f.device is None else list(dataclasses.asdict(f.device).values())
    return {
        "at": at, "b": f.scales.triggered, "score": f.score, "base": f.base_score,
        "evaluations": f.evaluations, "at_edge": f.at_edge,
    }  # fmt: skip


def unit_slopes(which: str, index: int, at: Sequence[float]) -> dict[str, Any]:
    """Score, slope and curvature of one catalogue at ``at`` (logarithms), by differences."""
    cat, _ = own_catalogue(which, index)
    _, _, score = _scorer(which, cat)
    x, h = np.asarray(at, dtype=np.float64), 0.05
    n = x.size

    def f(*moves: tuple[int, float]) -> float:
        y = x.copy()
        for i, by in moves:
            y[i] += by * h
        return float(score(np.exp(y[:-1]).tolist(), math.exp(y[-1])))

    middle = f()
    up, down = [f((i, 1.0)) for i in range(n)], [f((i, -1.0)) for i in range(n)]
    slope = [(u - d) / (2 * h) for u, d in zip(up, down, strict=True)]
    curve = np.zeros((n, n))
    for i in range(n):
        curve[i, i] = (up[i] - 2 * middle + down[i]) / h**2
        for j in range(i):
            both = f((i, 1.0), (j, 1.0)) - up[i] - up[j] + 2 * middle - down[i] - down[j]
            curve[i, j] = curve[j, i] = (both + f((i, -1.0), (j, -1.0))) / (2 * h**2)
    return {"score": middle, "slope": slope, "curve": curve.tolist()}


# --------------------------------------------------------------------------- B6 and the worlds
def world_catalogue(world: int, index: int) -> SyntheticCatalogue:
    if world >= 3:
        return own_catalogue(("C2", "C3")[world - 3], index)[0]
    change: Callable[[float, float], float] | None = None
    if world == 1:
        change = lambda t, _: 0.6 if t >= CHANGE else 1.0  # noqa: E731
    elif world == 2:
        change = lambda _, lon: 0.5 if lon < 2.0 else 1.0  # noqa: E731
    return draw(6 + world, index, setting(), None, change)[0]


def unit_scales(index: int) -> dict[str, Any]:
    cat = world_catalogue(0, index)
    wrong = scaled(cat.setup.parameters, 0.7, 1.3)
    got = periodic_refit(prepare(base_of(wrong), problem_of(cat, windows(130.0, END))))
    return {
        "background": math.log(0.7 * float(got.background_factor[-1])),
        "triggered": math.log(1.3 * float(got.triggered_factor[-1])),
    }


def unit_world(number: int) -> dict[str, Any]:
    world, index = divmod(number, MANY)
    return gains_on(world_catalogue(world, index), WORLDS[world])


def gains_on(cat: SyntheticCatalogue, name: str) -> dict[str, Any]:
    """What each comparator gains over its base after day 940, everything fitted before it."""
    p = cat.setup.parameters
    train, test = windows(START, SPLIT), windows(SPLIT, END)
    first = periodic_refit(prepare(base_of(p), problem_of(cat, (*test,))))
    p = scaled(p, float(first.background_factor[0]), float(first.triggered_factor[0]))
    base = base_of(p)
    trained, tested = problem_of(cat, train), problem_of(cat, test)
    made, before = prepare(base, tested), prepare(base, trained)
    region_before, region = RegionalPass(base, trained), RegionalPass(base, tested)
    plain = periodic_refit(made, refit=False).table

    def gain(table: ScoreTable) -> float:
        rise = np.sum(table.log_rate - plain.log_rate)
        return float((rise - np.sum(table.compensator() - plain.compensator())) / n)

    n = max(plain.log_rate.size, 1)
    two, three = fit_global(before), fit_regional(region_before, before)
    c1 = periodic_refit(made)
    device_2 = two.device if isinstance(two.device, GlobalMultiplier) else NO_C2
    device_3 = three.device if isinstance(three.device, RegionalMultiplier) else NO_C3
    c2 = global_multiplier(made, device_2, scales=two.scales)
    c3 = region.run(device_3, scales=three.scales)
    return {
        "world": name,
        "targets": n,
        "gain": {"C1": gain(c1.table), "C2": gain(c2.table), "C3": gain(c3.table)},
        "fit": {"C2": _plain(two), "C3": _plain(three)},
        "at_limit": {"C1": c1.at_limit, "C2": c2.at_limit, "C3": c3.at_limit},
        "at_floor": {"C3": c3.at_floor},
    }


# --------------------------------------------------------------------------- cost
def unit_cost(_: int) -> dict[str, Any]:
    """Processor seconds on one large SYNTHETIC catalogue over eight years."""
    from rupture.scoring.recorded_event.synthetic import simulate  # noqa: PLC0415

    end = START + 2920.0
    p = parameters(39_000.0, end - START)  # meant for 23,000 targets; gives 13,060
    s = dataclasses.replace(default_setup("hard"), parameters=p, auxiliary_days=START, end_days=end)
    cat = simulate(np.random.default_rng([SEED, 9]), s)
    problem = problem_of(cat, windows(START, end, 40.0))
    base = base_of(p)
    seconds: dict[str, float] = {}

    def timed(name: str, run: Callable[[], Any]) -> Any:
        began = time.process_time()
        got = run()
        seconds[name] = time.process_time() - began
        return got

    timed("engine, fast, base", lambda: evaluate(
        base, problem.catalogue, s.law, problem.steps, s.geometry, problem.windows,
        options=EngineOptions(method="fast"),
    ))  # fmt: skip
    made = timed("pass for C1 and C2", lambda: prepare(base, problem))
    timed("C1", lambda: periodic_refit(made))
    objective = GlobalObjective(made)
    timed("C2, one more evaluation", lambda: objective(C2))
    run = timed("C3, preparation", lambda: RegionalPass(base, problem))
    timed("C3, first evaluation", lambda: run.score(C3))
    timed("C3, one more evaluation", lambda: run.score(C3))
    return {"targets": int(made.target_row.size), "processor_seconds": seconds}


# --------------------------------------------------------------------------- running and judging
PARTS: dict[str, tuple[int, Callable[[int], dict[str, Any]]]] = {
    "nesting": (8, unit_nesting),
    "slow": (5, unit_slow),
    "ahead": (4, unit_ahead),
    "own-C2": (OWN, functools.partial(unit_own, "C2")),
    "own-C3": (OWN, functools.partial(unit_own, "C3")),
    "scales": (MANY, unit_scales),
    "worlds": (len(WORLDS) * MANY, unit_world),
    "cost": (1, unit_cost),
}


@functools.cache
def code() -> str:
    """The engine with the comparators in it, and the three files their checks are made of."""
    digest = hashlib.sha256(_code_digest().encode())
    for name in ("comparator_truth", "comparator_check", "comparator_fit"):
        digest.update((FILE.parent / f"{name}.py").read_bytes())
    return digest.hexdigest()


def unit_file(
    work: Path, part: str, index: int, make: Callable[[], dict[str, Any]]
) -> dict[str, Any]:
    path = work / f"{part}-{index:03d}.json"
    if path.exists():
        kept: dict[str, Any] = json.loads(path.read_text())
        if kept["code"] == code():
            return kept
    began = time.process_time()
    made = make()
    unit = {"code": code(), "seconds": time.process_time() - began, **made}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(unit))
    return unit


def run(part: str, first: int, stop: int, work: Path) -> None:
    count, make = PARTS[part]
    for index in range(first, min(stop, count)):
        unit = unit_file(work, part, index, functools.partial(make, index))
        print(f"{part} {index}: {unit['seconds']:.1f} s", flush=True)  # noqa: T201


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("part", choices=PARTS)
    parser.add_argument("units", help="FIRST:STOP")
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args(argv)
    first, stop = (int(v) for v in args.units.split(":"))
    run(args.part, first, stop, args.work)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

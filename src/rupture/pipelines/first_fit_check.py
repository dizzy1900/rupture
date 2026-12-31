"""Which starts find the maximum, and what the floors stop. SYNTHETIC only.

``experiments/_first-fit/synthetic-plan.md`` declared the catalogues, starts, recipes and marks
before this code; the constants repeat it::

    python -m rupture.pipelines.first_fit_check run --part starts --indices 0:24 --work DIR
    python -m rupture.pipelines.first_fit_check choose --work DIR     # writes chosen-starts.json
    python -m rupture.pipelines.first_fit_check run --part starts --indices 24:48 --work DIR
    python -m rupture.pipelines.first_fit_check run --part size --indices 200:202 --work DIR
    python -m rupture.pipelines.first_fit_check run --part floors --indices 100:108 --work DIR
    python -m rupture.pipelines.first_fit_check combine --work DIR --out FILE

One file per catalogue. A file that is there is not made again, and one made by other code is
refused. The confirmation catalogues are fitted only once the choice is written down.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import math
import sys
import time
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from rupture.domain.common import sha256_hex
from rupture.pipelines.recorded_event_fit import (
    ETA,
    FIT_BOX,
    FREE,
    SAME_MAXIMUM,
    SHARE,
    Model,
    Scored,
    best_of,
    box_with,
    climb,
    ln_kappa0_for,
    score_of,
    start_after_e1,
)
from rupture.scoring.recorded_event.background import BackgroundMap, SmoothedBackground
from rupture.scoring.recorded_event.gradient import (
    SIGMA,
    map_to_unconstrained,
    model_at,
)
from rupture.scoring.recorded_event.gradient import (
    D as DISTANCE,
)
from rupture.scoring.recorded_event.model import (
    IntensityModel,
    plain_etas,
    recorded_event_etas_i,
    strengthened_etas_i,
)
from rupture.scoring.recorded_event.score import (
    EngineOptions,
    RecordedCatalogue,
    _code_digest,
    evaluate,
    training_map,
)
from rupture.scoring.recorded_event.synthetic import (
    TRUE_PARAMETERS,
    SyntheticCatalogue,
    default_setup,
    simulate_recorded_event_etas_i,
    smoothed_places,
)

FloatArray = npt.NDArray[np.float64]

# Declared in the plan before the code. Do not edit after a run.
SEED = 20270101
WINDOW = (100.0, 1300.0)
EXPECTED, SMALLEST, LARGEST = 1000.0, 500, 2500
CENTRES = 12
SELECTION, CONFIRMATION = range(24), range(24, 48)
FLOOR_CATALOGUES, SIZE_CATALOGUES = range(100, 108), range(200, 202)
SIZE = 6.0
MISSES, WORST_MISS = 1, 0.5
RECIPES: dict[str, tuple[str, ...]] = {
    "E0": ("gp", "gm", "pm", "gpm"),
    "E1": ("gp", "gm", "pm", "gpm"),
    "E2": ("ag", "bg", "gp", "gm", "pm", "bp", "bm", "bgp", "gpm", "bpm", "bgpm", "abgpm"),
}
REPORTED: dict[str, tuple[str, ...]] = {"E0": ("g",), "E1": ("g",), "E2": ("a", "b", "g", "ab")}
CEILING_HOURS = 8.0
FAST = EngineOptions(method="fast")
MODELS: tuple[Model, ...] = ("E0", "E1", "E2")

GRID, JITTER = 0.01, 0.0025
SIGMA_LADDER = tuple(10.0**-k for k in range(10))
D_LADDER = tuple(10.0**-k for k in range(1, 17))
RISE_TOLERANCE = 0.01
NO_FLOORS = box_with(1e-6, 1e-12)
SHARE_SHIFT, LOG_SIGMA_SHIFT, FLOOR_PASSES = 0.1, 0.2, 7
CHOICE = Path("experiments/_first-fit/chosen-starts.json")


# --------------------------------------------------------------------------- the catalogues
def truth_of(rng: np.random.Generator, *, clustered: float = 0.0, size: float = 1.0) -> FloatArray:
    """True parameters, all twelve, drawn at random; ``clustered`` is the least share."""
    law, geometry = default_setup("hard").law, default_setup("hard").geometry
    ln10 = math.log(10.0)
    x = np.empty(12)
    ln_c, omega, ln_tau, ln_d = (
        rng.uniform(-3.0, -1.5) * ln10,
        rng.uniform(-0.1, 0.3),
        rng.uniform(2.0, 3.5) * ln10,
        rng.uniform(-0.7, 0.5) * ln10,
    )
    gamma, rho, alpha = rng.uniform(0.5, 1.5), rng.uniform(0.5, 1.2), rng.uniform(0.6, 1.6)
    eta, branching = rng.uniform(0.2, 1.0), rng.uniform(0.35, 0.75)
    share, spread = rng.uniform(clustered, 0.9), math.exp(rng.uniform(math.log(4), math.log(30)))
    days = WINDOW[1] - WINDOW[0]
    mu = EXPECTED * size * (1.0 - branching) / (geometry.area_km2() * days)
    x[:ETA] = (
        math.log(mu),
        ln_kappa0_for(branching, alpha, law),
        alpha,
        ln_c,
        math.log((omega + 0.9) / (0.99 - omega)),
        ln_tau,
        ln_d,
        gamma,
        math.log(rho),
    )
    x[ETA] = eta
    x[SHARE:] = map_to_unconstrained(max(share, 1e-3), spread)
    return x


def draw(index: int) -> tuple[SyntheticCatalogue, FloatArray, int]:
    """Catalogue ``index``, its true parameters, and how many draws were thrown away."""
    size = SIZE if index in SIZE_CATALOGUES else 1.0
    clustered = 0.3 if index in FLOOR_CATALOGUES else 0.0
    rng = np.random.default_rng([SEED, index])
    for thrown in range(200):
        truth = truth_of(rng, clustered=clustered, size=size)
        at = model_at(recorded_event_etas_i(TRUE_PARAMETERS), truth[:SHARE])
        setup = dataclasses.replace(
            default_setup("hard"),
            parameters=at.parameters,
            auxiliary_days=WINDOW[0],
            end_days=WINDOW[1],
        )
        geometry = setup.geometry
        lon, lat = smoothed_places(rng, geometry, CENTRES, *([np.ones(1)] * 3), sigma=1.0, share=0)
        share = 1.0 / (1.0 + math.exp(-truth[SHARE]))
        spread = {"sigma": math.exp(truth[SIGMA]), "share": share}

        def place(
            gen: np.random.Generator,
            n: int,
            lon: FloatArray = lon,
            lat: FloatArray = lat,
            spread: Mapping[str, float] = spread,
        ) -> tuple[FloatArray, FloatArray]:
            return smoothed_places(
                gen, default_setup("hard").geometry, n, lon, lat, np.ones(CENTRES), **spread
            )

        cat = simulate_recorded_event_etas_i(
            rng, setup, weight_exponent=at.weight_exponent, place=place
        )
        if SMALLEST * size <= inputs_of(cat).targets <= LARGEST * size:
            return cat, truth, thrown
    msg = f"catalogue {index}: no draw of the declared size in 200"
    raise RuntimeError(msg)


def inputs_of(cat: SyntheticCatalogue, rows: RecordedCatalogue | None = None) -> Scored:
    s = cat.setup
    return Scored(rows or cat.as_recorded(), s.law, cat.steps(), s.geometry, WINDOW)


# --------------------------------------------------------------------------- part A
def _base(model: Model, held: BackgroundMap | None = None) -> IntensityModel:
    if model == "E0":
        return plain_etas(TRUE_PARAMETERS)
    if model == "E1":
        return recorded_event_etas_i(TRUE_PARAMETERS)
    assert held is not None
    return strengthened_etas_i(TRUE_PARAMETERS, SmoothedBackground(held, 0.5, 15.0))


def map_under(e1: FloatArray, scored: Scored) -> BackgroundMap:
    """E2's map with the background probabilities of E1 at ``e1``."""
    return training_map(
        model_at(_base("E1"), e1),
        scored.catalogue,
        scored.law,
        scored.steps,
        scored.geometry,
        scored.window,
        options=FAST,
    )


def fit_starts(
    scored: Scored, truth: FloatArray, only: Mapping[str, str] | None = None
) -> dict[str, dict[str, Any]]:
    """Every start of every model, or the recipes in ``only``, and always ``o`` from the truth."""
    plain = truth[:SHARE].copy()
    plain[ETA] = 1.0
    out: dict[str, dict[str, Any]] = {}
    held: BackgroundMap | None = None
    for model in MODELS:
        starts = {n: scored.start(n, model) for n in "gpm"} | {
            "o": truth if model == "E2" else plain
        }
        if model == "E2":
            names = [n for n in out["E1"] if n != "o"]
            top = np.asarray(out["E1"][best_of(out["E1"], names)].get("x", scored.start("g", "E1")))
            held = map_under(top, scored)
            starts |= {
                "a": start_after_e1(top, reset_tau=False),
                "b": start_after_e1(top, reset_tau=True),
            }
        if only is not None:
            starts = {n: x for n, x in starts.items() if n in only[model] or n == "o"}
        base = _base(model, held)
        out[model] = {n: climb(base, x, scored, FREE[model]) for n, x in starts.items()}
    return out


def starts_unit(index: int, chosen: Mapping[str, str] | None = None) -> dict[str, Any]:
    cat, truth, thrown = draw(index)
    scored = inputs_of(cat)
    return {
        "targets": scored.targets,
        "rows": len(scored.catalogue),
        "thrown_away": thrown,
        "truth": truth.tolist(),
        "fits": fit_starts(scored, truth, chosen),
    }


def miss_of(fits: Mapping[str, Mapping[str, Any]], recipe: str) -> float:
    """How far the recipe's best start ends below the best of all, in nats."""
    known = max(score_of(f) for f in fits.values())
    return known - score_of(fits[best_of(fits, recipe)])


def agrees(fits: Mapping[str, Mapping[str, Any]], recipe: str) -> bool:
    """Whether the recipe's two best starts end at the same height."""
    first, second = sorted((score_of(fits[n]) for n in recipe), reverse=True)[:2]
    return first - second <= SAME_MAXIMUM


def judge_recipe(
    units: Sequence[Mapping[str, Any]], model: Model, recipe: str, *, judged: bool = True
) -> dict[str, Any]:
    mine = [u["fits"][model] for u in units]
    misses = [miss_of(f, recipe) for f in mine]
    missed = [m for m in misses if m > SAME_MAXIMUM]
    out = {
        "misses": len(missed),
        "largest_miss_nats": max(missed, default=0.0),
        "missed_catalogues": [
            u["index"] for u, m in zip(units, misses, strict=True) if m > SAME_MAXIMUM
        ],
        "mean_passes": float(np.mean([sum(f[n]["evaluations"] for n in recipe) for f in mine])),
    }
    if len(recipe) > 1:
        together = [agrees(f, recipe) for f in mine]
        out["two_best_agree"] = sum(together)
        out["misses_where_they_agree"] = sum(
            t and m > SAME_MAXIMUM for t, m in zip(together, misses, strict=True)
        )
    if judged:
        out["passed"] = bool(len(missed) <= MISSES and max(missed, default=0.0) < WORST_MISS)
    return out


def select(units: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Mark A1: every recipe on the selection catalogues, and the cheapest that passes."""
    out: dict[str, Any] = {}
    for model in MODELS:
        tried = {r: judge_recipe(units, model, r) for r in RECIPES[model]}
        passing = [r for r in RECIPES[model] if tried[r]["passed"]]
        out[model] = {
            "recipes": tried,
            "reported_only": {
                r: judge_recipe(units, model, r, judged=False) for r in REPORTED[model]
            },
            "chosen": min(passing, key=lambda r: tried[r]["mean_passes"]) if passing else None,
            "starts": _by_start(units, model),
        }
    return out


def _by_start(units: Sequence[Mapping[str, Any]], model: Model) -> dict[str, Any]:
    out = {}
    for name in units[0]["fits"][model]:
        mine = [u["fits"][model][name] for u in units]
        passes = [f["evaluations"] for f in mine]
        out[name] = {
            "median_passes": float(np.median(passes)),
            "most_passes": max(passes),
            "failures": dict(Counter(f["failure"].split(":")[0] for f in mine if f["failure"])),
            "ended_on_the_box": dict(Counter(p for f in mine for p in f["on_the_box"])),
        }
    return out


def confirm(units: Sequence[Mapping[str, Any]], chosen: Mapping[str, str]) -> dict[str, Any]:
    """Marks A2 and A3 for the chosen recipes on catalogues the choice did not see."""
    out: dict[str, Any] = {}
    for model in MODELS:
        found = judge_recipe(units, model, chosen[model])
        out[model] = found | {
            "recipe": chosen[model],
            "A2": found["passed"],
            "A3": found["misses_where_they_agree"] <= MISSES,
            "starts": _by_start(units, model),
        }
    return out


# --------------------------------------------------------------------------- part B
def rounded(cat: SyntheticCatalogue, jitter: np.random.Generator | None = None) -> Scored:
    """The recorded rows with places on a grid of 0.01 degrees; coincident ones moved a little
    apart, as EarthquakeNPP does, if ``jitter`` is given."""
    rec, geometry = cat.as_recorded(), cat.setup.geometry
    lon, lat = np.round(rec.lon / GRID) * GRID, np.round(rec.lat / GRID) * GRID
    inside = _well_inside(geometry.vertices, lon, lat)
    lon, lat = np.where(inside, lon, rec.lon), np.where(inside, lat, rec.lat)
    if jitter is not None:
        places = np.stack((lon, lat), axis=1)
        first = np.zeros(len(places), dtype=bool)
        first[np.unique(places, axis=0, return_index=True)[1]] = True
        shift = jitter.uniform(-JITTER, JITTER, places.shape)
        x, y = lon + shift[:, 0], lat + shift[:, 1]
        move = ~first & _well_inside(geometry.vertices, x, y)
        lon, lat = np.where(move, x, lon), np.where(move, y, lat)
    rows = dataclasses.replace(rec, lon=lon, lat=lat)
    return inputs_of(cat, rows)


def _well_inside(v: FloatArray, lon: FloatArray, lat: FloatArray) -> npt.NDArray[np.bool_]:
    """Strictly inside the box of these catalogues."""
    west, south = v.min(axis=0)
    east, north = v.max(axis=0)
    return np.asarray((lon > west) & (lon < east) & (lat > south) & (lat < north))


def coincident(scored: Scored, held: BackgroundMap | None) -> int:
    """Targets that share a place with another event of the map, or, without one, with an earlier
    row."""
    rec = scored.catalogue
    target = rec.in_domain() & (rec.days >= scored.window[0]) & (rec.days < scored.window[1])
    seen: dict[tuple[float, float], list[int]] = {}
    pool = range(len(rec)) if held is None else held.row[held.weight > 0.0].tolist()
    for i in pool:
        seen.setdefault((rec.lon[i], rec.lat[i]), []).append(i)
    many = 0
    for i in np.flatnonzero(target).tolist():
        others = seen.get((rec.lon[i], rec.lat[i]), [])
        if held is None:
            many += any(rec.time_ns[j] < rec.time_ns[i] for j in others)
        else:
            many += any(j != i for j in others)
    return many


def ladder(
    model: IntensityModel, x: FloatArray, entry: int, values: Sequence[float], scored: Scored
) -> list[float]:
    """The whole score with one parameter taken down a ladder."""
    out = []
    for value in values:
        there = x.copy()
        there[entry] = math.log(value)
        table = evaluate(
            model_at(model, there), scored.catalogue, scored.law, scored.steps, scored.geometry,
            [scored.window], options=FAST, in_sample=True,
        )  # fmt: skip
        out.append(table.total())
    return out


def _rises(scores: Sequence[float], per_decade: float) -> dict[str, Any]:
    last = [b - a for a, b in zip(scores[-3:-1], scores[-2:], strict=True)]
    return {
        "scores_from_the_first": [s - scores[0] for s in scores],
        "rise_over_the_last_two_decades": last,
        "expected_rise": per_decade,
        "passed": bool(
            per_decade > 0.0
            and all(abs(r - per_decade) <= RISE_TOLERANCE * per_decade for r in last)
        ),
    }


def floors_unit(index: int) -> dict[str, Any]:
    cat, truth, thrown = draw(index)
    versions = {
        "kept": inputs_of(cat),
        "rounded": rounded(cat),
        "jittered": rounded(cat, np.random.default_rng([SEED, index, 1])),
    }
    out: dict[str, Any] = {"thrown_away": thrown, "truth": truth.tolist(), "versions": {}}
    for name, scored in versions.items():
        held = map_under(truth[:SHARE], scored)
        base = _base("E2", held)
        fits = {n: climb(base, scored.start(n, "E2"), scored, FREE["E2"]) for n in "gpm"}
        sharp = scored.start("g", "E2")
        sharp[SIGMA], sharp[DISTANCE] = math.log(0.05), math.log(1e-4)
        part: dict[str, Any] = {
            "targets": scored.targets,
            "with_floors": fits,
            "without_floors": climb(base, sharp, scored, FREE["E2"], NO_FLOORS),
        }
        if name == "rounded":
            half = truth.copy()
            half[SHARE] = 0.0
            on_map, on_rows = coincident(scored, held), coincident(scored, None)
            plain = truth[:SHARE].copy()
            plain[ETA] = 1.0
            part |= {
                "targets_coincident_in_the_map": on_map,
                "targets_after_a_coincident_row": on_rows,
                "sigma_km": _rises(
                    ladder(base, half, SIGMA, SIGMA_LADDER, scored), 2.0 * math.log(10.0) * on_map
                ),
                "d_km2": _rises(
                    ladder(_base("E0"), plain, DISTANCE, D_LADDER, scored),
                    math.log(10.0) * on_rows,
                ),
            }
        out["versions"][name] = part
    return out


def _share_and_sigma(fit: Mapping[str, Any]) -> tuple[float, float]:
    return 1.0 / (1.0 + math.exp(-fit["x"][SHARE])), float(fit["x"][SIGMA])


def judge_floors(units: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Marks B1 to B4, and what is reported beside them."""
    b1, b2, b3 = [], [], []
    b4: dict[str, list[bool]] = {"rounded": [], "jittered": []}
    shifts: dict[str, list[list[float]]] = {"rounded": [], "jittered": []}
    beats: Counter[str] = Counter()
    on_floor: Counter[str] = Counter()
    for u in units:
        best = {}
        for name, v in u["versions"].items():
            fits = v["with_floors"]
            best[name] = fits[best_of(fits)]
            free = v["without_floors"]
            higher = score_of(free) > score_of(best[name]) + SAME_MAXIMUM
            beats[name] += higher
            for p in best[name]["on_the_box"]:
                on_floor[f"{name}: {p}"] += 1
            if name == "rounded":
                b1.append(v["sigma_km"]["passed"])
                b2.append(v["d_km2"]["passed"])
                x = free.get("x")
                below = x is not None and all(x[k] < FIT_BOX[k][0] for k in (SIGMA, DISTANCE))
                b3.append(bool(higher and below))
        w, s = _share_and_sigma(best["kept"])
        for name, passed in b4.items():
            w1, s1 = _share_and_sigma(best[name])
            passed.append(abs(w1 - w) <= SHARE_SHIFT and abs(s1 - s) <= LOG_SIGMA_SHIFT)
            shifts[name].append(
                [w1 - w, s1 - s, best[name]["x"][DISTANCE] - best["kept"]["x"][DISTANCE]]
            )
    n = len(units)
    return {
        "B1": {"on": sum(b1), "of": n, "passed": all(b1)},
        "B2": {"on": sum(b2), "of": n, "passed": all(b2)},
        "B3": {"on": sum(b3), "of": n, "passed": all(b3)},
        "B4": {
            name: {"on": sum(v), "of": n, "passed": sum(v) >= FLOOR_PASSES}
            for name, v in b4.items()
        },
        "shift_of_w_b_ln_sigma_ln_d_from_kept": shifts,
        "fits_without_floors_that_end_higher": dict(beats),
        "best_fits_with_floors_that_end_on_the_box": dict(on_floor),
    }


# --------------------------------------------------------------------------- the command
def code() -> str:
    """Of the engine, the starts and this file: what a unit was made by."""
    here = Path(__file__)
    texts = [p.read_bytes() for p in (here, here.with_name("recorded_event_fit.py"))]
    return sha256_hex(_code_digest().encode() + b"".join(texts))


def read_units(work: Path, part: str, indices: Sequence[int]) -> list[dict[str, Any]]:
    out = []
    for i in indices:
        path = work / f"{part}-{i}.json"
        if not path.exists():
            msg = f"{path} is missing: run it first"
            raise FileNotFoundError(msg)
        unit = json.loads(path.read_text(encoding="utf-8"))
        if unit["code"] != code():
            msg = f"{path} was made by other code: move it away and run it again"
            raise RuntimeError(msg)
        out.append(unit)
    return out


def spent_hours(work: Path) -> float:
    files = work.glob("*-*.json")
    return sum(float(json.loads(p.read_text())["processor_seconds"]) for p in files) / 3600.0


def run(part: str, indices: Sequence[int], work: Path, choice: Path) -> int:
    """Every unit that is not there yet, one after the other. 3 if the ceiling stopped it."""
    chosen: dict[str, str] | None = None
    if part != "floors" and min(indices) not in SELECTION:
        if not choice.exists():
            msg = f"{choice} is not written yet: these catalogues wait for the choice"
            raise RuntimeError(msg)
        chosen = json.loads(choice.read_text(encoding="utf-8"))["chosen"]
    work.mkdir(parents=True, exist_ok=True)
    for i in indices:
        path = work / f"{part}-{i}.json"
        if path.exists():
            continue
        if spent_hours(work) >= CEILING_HOURS:
            sys.stderr.write(f"the ceiling of {CEILING_HOURS} processor hours is reached\n")
            return 3
        began = time.process_time()
        if part == "floors":
            unit = floors_unit(i)
        else:
            unit = starts_unit(i, chosen if part == "size" else None)
        unit |= {
            "label": "SYNTHETIC",
            "index": i,
            "code": code(),
            "processor_seconds": round(time.process_time() - began, 1),
        }
        temporary = path.with_suffix(".part")
        temporary.write_text(json.dumps(unit, allow_nan=False) + "\n", encoding="utf-8")
        temporary.replace(path)
    return 0


def combine(work: Path, choice: Path) -> dict[str, Any]:
    """The evidence: every mark, and every fit it was judged on."""
    chosen = json.loads(choice.read_text(encoding="utf-8"))["chosen"]
    first = read_units(work, "starts", SELECTION)
    second = read_units(work, "starts", CONFIRMATION)
    large = read_units(work, "size", SIZE_CATALOGUES)
    floors = read_units(work, "floors", FLOOR_CATALOGUES)
    selection = select(first)
    again = {m: selection[m]["chosen"] or RECIPES[m][-1] for m in MODELS}
    if again != chosen:
        msg = f"the choice on file, {chosen}, is not what these catalogues give, {again}"
        raise RuntimeError(msg)
    return {
        "label": "SYNTHETIC",
        "code": code(),
        "selection": selection,
        "confirmation": confirm(second, chosen),
        "size": {
            m: {
                "targets": [u["targets"] for u in large],
                "miss_nats": [miss_of(u["fits"][m], chosen[m]) for u in large],
                "passes": [{n: f["evaluations"] for n, f in u["fits"][m].items()} for u in large],
            }
            for m in MODELS
        },
        "floors": judge_floors(floors),
        "processor_hours": round(spent_hours(work), 2),
        "units": {"starts": first + second, "size": large, "floors": floors},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="first_fit_check", description=__doc__)
    parser.add_argument("what", choices=("run", "choose", "combine"))
    parser.add_argument("--part", choices=("starts", "size", "floors"), default="starts")
    parser.add_argument("--indices", default="0:24", help="first:last+1")
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--choice", type=Path, default=CHOICE)
    parser.add_argument("--out", type=Path)
    options = parser.parse_args(argv)
    if options.what == "run":
        low, high = (int(v) for v in options.indices.split(":"))
        return run(options.part, range(low, high), options.work, options.choice)
    if options.what == "choose":
        found = select(read_units(options.work, "starts", SELECTION))
        # A model none of whose recipes passes is fitted from every start, and says so.
        result: dict[str, Any] = {
            "label": "SYNTHETIC",
            "chosen": {m: found[m]["chosen"] or RECIPES[m][-1] for m in MODELS},
            "passed_A1": {m: found[m]["chosen"] is not None for m in MODELS},
            "selection": found,
        }
        out = options.choice
    else:
        result, out = combine(options.work, options.choice), options.out
    text = json.dumps(result, indent=1, sort_keys=True) + "\n"
    if out is None:
        sys.stdout.write(text)
    else:
        out.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

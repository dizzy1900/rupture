"""How much EEPAS gain appears in worlds that hold only ETAS clustering? SYNTHETIC only.

``experiments/_eepas-null/plan.md`` declared the worlds, models, scores, seeds and marks before
this code::

    python -m rupture.pipelines.eepas_null calibrate --out experiments/_eepas-null/settings.json
    python -m rupture.pipelines.eepas_null check --out DIR/check.json
    python -m rupture.pipelines.eepas_null run --work DIR --seconds 540

``run`` exits 3 while batches remain. A finished batch is not made again, and one made by other
code is refused. :mod:`rupture.pipelines.eepas_null_judge` reads the batches.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

import numpy as np
from scipy import stats

from rupture.domain import magnitude_law
from rupture.domain.common import sha256_hex
from rupture.models.eepas import fit, rates
from rupture.models.eepas.fit import (
    TransientProblem,
    above_target,
    fit_etas,
    fit_magnitudes,
    fit_mixture,
    fit_ppe,
    fit_transient,
)
from rupture.models.eepas.rates import (
    AREA,
    M_INPUT,
    M_TARGET,
    Catalog,
    FloatArray,
    LaggedEtas,
    Ppe,
    Precursors,
    Transient,
    aftershock_weights,
    pairs_all,
    pairs_near,
)
from rupture.pipelines import eepas_worlds as worlds
from rupture.pipelines.eepas_worlds import (
    END,
    FIT_FROM,
    FIT_TO,
    LAWS,
    PAPER_TO,
    TARGETS_A_YEAR,
    YEAR,
    Geography,
    draw_eepas,
    simulate,
    true_transient,
)

SEED = 20270401
INDEX = {"P": 0, "A": 1, "B": 2, "C": 3, "D": 4, "E1": 5, "H1": 6, "H2": 7}
MU = {"E1": 0.26, "H1": 0.26, "H2": 0.63}
WIDTHS, SPREADS = (25.0, 50.0, 100.0, 200.0), (0.0, 1.0, 2.0)
COUNTS = {
    "0": {"P": 200, "A": 200, "B": 200, "C": 200, "H1": 200, "E1": 100, "H2": 100, "D": 60},
    **{str(g): {"P": 100, "C": 100, "H1": 100} for g in (1, 2, 3)},
}
PILOT_WORLDS = 200
PUBLISHED_MAP_FIT, PUBLISHED_MAP_TEST = 1.67, 1.22
REACHES = (10, 19, 40)
BATCH = 10
WEIGHTED_WORLDS, WEIGHTED_LAWS = 50, ("P", "A", "B", "C")
SETTINGS = Path("experiments/_eepas-null/settings.json")


def generator(*key: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([SEED, *key]))


def code_hash() -> str:
    files = (fit.__file__, rates.__file__, worlds.__file__, magnitude_law.__file__, __file__)
    return sha256_hex(b"".join(Path(str(f)).read_bytes() for f in files))[:16]


# --------------------------------------------------------------------------- one world, all models
@dataclass(frozen=True)
class Arm:
    """A fitted model at the targets of a window: log rates, and the expected count to any time."""

    log_rate: FloatArray
    count_to: Any  # Callable[[float], float]; days

    def log_likelihood(self, times: FloatArray, end: float) -> float:
        return float(self.log_rate[times < end].sum()) - float(self.count_to(end))


@dataclass(frozen=True)
class Models:
    beta: float
    beta_eep: float
    uniform: float  # M >= 7.45 a day and km^2
    ppe: Ppe
    ppe_all: Ppe
    static: LaggedEtas
    etas: LaggedEtas
    mixed: tuple[float, float]  # factors of PPE and the lagged ETAS in LETAS-M
    eepas: Transient
    eepas_static: Transient
    eepas_weighted: Transient | None
    converged: dict[str, bool]


def fit_models(catalog: Catalog, *, weighted: bool) -> tuple[Models, FloatArray | None]:
    """Everything the models may learn, from events before ``FIT_TO`` only."""
    start, end = FIT_FROM * YEAR, FIT_TO * YEAR
    known = catalog.window(0.0, end, M_INPUT)
    targets = known.window(start, end, M_TARGET)
    sizes = fit_magnitudes(known, end)
    ppe = fit_ppe(known, start, end, beta=sizes.beta)
    ppe_all = fit_ppe(known, start, end, beta=sizes.beta, m_from=M_INPUT)
    static = fit_etas(known, start, end)
    etas = fit_etas(known, start, end, static=static.model)
    columns = Precursors.of(known, targets, pairs_all(known, targets, m_min=M_INPUT))
    problem = TransientProblem(
        known,
        targets,
        columns,
        _ppe_density(ppe.model, known, targets, sizes.beta),
        ppe.model.count(known, start, end),
        start,
        end,
        sizes.beta_eep,
    )
    share = above_target(sizes.beta_eep)
    mixed = fit_mixture(
        (problem.background, _etas_density(etas.model, known, targets, sizes.beta_eep)),
        (problem.background_count, share * etas.model.count(known, start, end)),
    )
    eepas = fit_transient(problem)
    on_static = fit_transient(
        replace(
            problem,
            background=_etas_density(static.model, known, targets, sizes.beta_eep),
            background_count=share * static.model.count(known, start, end),
        )
    )
    weights, light = None, None
    if weighted:
        weights = aftershock_weights(catalog, ppe.model, beta=sizes.beta, beta_eep=sizes.beta_eep)
        light = fit_transient(replace(problem, weights=weights[: known.t.size]))
    found: dict[str, fit.Fitted[Any]] = {
        "ppe": ppe,
        "ppe_all": ppe_all,
        "static": static,
        "etas": etas,
        "eepas": eepas,
        "eepas_static": on_static,
    }
    if light is not None:
        found["eepas_weighted"] = light
    return (
        Models(
            sizes.beta,
            sizes.beta_eep,
            targets.t.size / (end - start) / AREA,
            ppe.model,
            ppe_all.model,
            static.model,
            etas.model,
            mixed,
            eepas.model,
            on_static.model,
            None if light is None else light.model,
            {k: v.converged for k, v in found.items()},
        ),
        weights,
    )


def _ppe_density(ppe: Ppe, sources: Catalog, targets: Catalog, beta: float) -> FloatArray:
    pairs = pairs_all(sources, targets, m_min=ppe.m_from)
    size = beta * np.exp(-beta * (targets.m - M_TARGET))
    return np.asarray(ppe.place_rate(sources, pairs) * size)


def _etas_density(
    model: LaggedEtas, sources: Catalog, targets: Catalog, beta_eep: float
) -> FloatArray:
    size = beta_eep * np.exp(-beta_eep * (targets.m - M_INPUT))
    return np.asarray(model.place_rate(sources, pairs_near(sources, targets)) * size)


def arms(
    catalog: Catalog, models: Models, weights: FloatArray | None, start: float, end: float
) -> tuple[Catalog, dict[str, Arm]]:
    """Frozen models at the targets in ``[start, end)``; each sees events older than the lag."""
    targets = catalog.window(start, end, M_TARGET)
    every = Precursors.of(catalog, targets, pairs_all(catalog, targets, m_min=M_INPUT))
    share = above_target(models.beta_eep)
    uniform = models.uniform * models.beta * np.exp(-models.beta * (targets.m - M_TARGET))
    ppe = _ppe_density(models.ppe, catalog, targets, models.beta)
    static = _etas_density(models.static, catalog, targets, models.beta_eep)

    def count_ppe(until: float) -> float:
        return models.ppe.count(catalog, start, until)

    def count_static(until: float) -> float:
        return share * models.static.count(catalog, start, until)

    def count_etas(until: float) -> float:
        return share * models.etas.count(catalog, start, until)

    etas = _etas_density(models.etas, catalog, targets, models.beta_eep)
    u, v = models.mixed

    def mixture(model: Transient, background: FloatArray, count: Any) -> Arm:
        rate = model.mu * background + model.density(catalog, targets, every)
        with np.errstate(divide="ignore"):
            log_rate = np.log(rate)
        return Arm(
            log_rate,
            lambda until: model.mu * count(until) + model.count(catalog, start, until),
        )

    out = {
        "SUP": Arm(np.log(uniform), lambda until: models.uniform * AREA * (until - start)),
        "PPE": Arm(np.log(ppe), count_ppe),
        "PPE-all": Arm(
            np.log(_ppe_density(models.ppe_all, catalog, targets, models.beta)),
            lambda until: models.ppe_all.count(catalog, start, until),
        ),
        "SMAP": Arm(np.log(static), count_static),
        "LETAS": Arm(np.log(etas), count_etas),
        "LETAS-M": Arm(
            np.log(u * ppe + v * etas),
            lambda until: u * count_ppe(until) + v * count_etas(until),
        ),
        "EEPAS": mixture(models.eepas, ppe, count_ppe),
        "EEPAS-S": mixture(models.eepas_static, static, count_static),
    }
    if models.eepas_weighted is not None and weights is not None:
        out["EEPAS-W"] = mixture(replace(models.eepas_weighted, weights=weights), ppe, count_ppe)
    return targets, out


def _truth_shortfall(catalog: Catalog, mu: float, models: Models) -> float:
    """Fitted less true shape in the fit window's log likelihood; map and b as fitted in both."""
    start, end = FIT_FROM * YEAR, FIT_TO * YEAR
    known = catalog.window(0.0, end, M_INPUT)
    targets = known.window(start, end, M_TARGET)
    problem = TransientProblem(
        known,
        targets,
        Precursors.of(known, targets, pairs_all(known, targets, m_min=M_INPUT)),
        _ppe_density(models.ppe, known, targets, models.beta),
        models.ppe.count(known, start, end),
        start,
        end,
        models.beta_eep,
    )
    truth = replace(true_transient(mu), beta=models.beta_eep)
    return problem.log_likelihood(models.eepas) - problem.log_likelihood(truth)


def score_world(catalog: Catalog, *, weighted: bool) -> tuple[dict[str, Any], Models]:
    models, weights = fit_models(catalog, weighted=weighted)
    record: dict[str, Any] = {}
    fit_start, split, paper, stop = (YEAR * y for y in (FIT_FROM, FIT_TO, PAPER_TO, END))
    targets, out = arms(catalog, models, weights, fit_start, split)
    record["n_fit"] = int(targets.t.size)
    record["fit"] = {k: a.log_likelihood(targets.t, split) for k, a in out.items()}
    targets, out = arms(catalog, models, weights, split, stop)
    record["n_test"] = int(np.count_nonzero(targets.t < paper))
    record["test"] = {k: a.log_likelihood(targets.t, paper) for k, a in out.items()}
    record["expected"] = {k: float(a.count_to(paper)) for k, a in out.items()}
    worst = {}
    for k, a in out.items():
        each = (a.log_rate - out["PPE"].log_rate)[targets.t < paper]
        worst[k] = float(each.min()) if each.size else 0.0
    record["worst_target_over_ppe"] = worst
    record["reach"] = {}
    for n in REACHES:
        if targets.t.size >= n:
            until = float(np.nextafter(targets.t[n - 1], np.inf))
            record["reach"][str(n)] = {
                k: a.log_likelihood(targets.t, until) for k, a in out.items()
            }
    record["converged"] = models.converged
    record["parameters"] = {
        "PPE": asdict(models.ppe),
        "PPE-all": asdict(models.ppe_all),
        "SMAP": asdict(models.static),
        "LETAS": asdict(models.etas),
    }
    precursory = {"EEPAS": models.eepas, "EEPAS-S": models.eepas_static}
    if models.eepas_weighted is not None:
        precursory["EEPAS-W"] = models.eepas_weighted
    for name, m in precursory.items():
        record["parameters"][name] = {
            "a_m": m.a_m, "a_t": m.a_t, "sigma_a": m.sigma_a, "b_a": m.b_a, "mu": m.mu,
        }  # fmt: skip
    record["mixed"] = list(models.mixed)
    record["b"] = [models.beta / rates.LN10, models.beta_eep / rates.LN10]
    numbers = [*record["fit"].values(), *record["test"].values()]
    numbers += [v for row in record["reach"].values() for v in row.values()]
    if not np.all(np.isfinite(numbers)):
        msg = "a score is not finite"
        raise FloatingPointError(msg)
    return record, models


def make_world(name: str, geography: int, world: int, settings: dict[str, Any]) -> dict[str, Any]:
    began = time.process_time()
    rng = generator(INDEX[name], geography, world)
    width, spread = settings["geographies"][geography]
    base = "C" if name in MU else name
    made = simulate(
        rng,
        LAWS[base],
        Geography(width, spread),
        settings["background_a_year"][base],
        settings["keep_small"][base],
    )
    catalog, extra = made.catalog, {}
    if name in MU:
        draw = draw_eepas(rng, catalog, MU[name], hybrid=name != "E1")
        catalog, extra = draw.catalog, {"drawn": draw.drawn, "drawn_expected": draw.expected}
    record: dict[str, Any] = {"law": name, "geography": geography, "world": world, **extra}
    record["targets_a_year"] = float(np.count_nonzero(catalog.m >= M_TARGET)) / END
    record["inputs_a_year"] = catalog.t.size / END
    try:
        scored, models = score_world(
            catalog, weighted=world < WEIGHTED_WORLDS and name in WEIGHTED_LAWS
        )
        if name == "E1":
            scored["over_truth"] = _truth_shortfall(catalog, MU[name], models)
        record |= scored
    except (ValueError, FloatingPointError, np.linalg.LinAlgError) as error:
        record["failed"] = repr(error)
    record["seconds"] = time.process_time() - began
    return record


# --------------------------------------------------------------------------- calibration
def pilot(laws: tuple[str, ...]) -> tuple[dict[str, float], dict[str, float]]:
    """For each law: background events a year that give ``TARGETS_A_YEAR``, and the share of
    smaller events to keep so that inputs outnumber targets as published."""
    background, keep = {}, {}
    # the count does not depend on where events are, so one pilot serves every geography
    geography, trial = Geography(50.0, 0.0), 100.0
    for name in laws:
        made = [
            simulate(generator(100 + INDEX[name], k), LAWS[name], geography, trial)
            for k in range(PILOT_WORLDS)
        ]
        large = sum(w.expected_targets for w in made)
        small = sum(w.expected_small for w in made)
        background[name] = trial * TARGETS_A_YEAR * PILOT_WORLDS * END / large
        keep[name] = (worlds.INPUTS_PER_TARGET - 1.0) * large / small
    return background, keep


def map_gain(
    geography: Geography, background: float, keep: float, where: int
) -> tuple[float, float]:
    """Mean gain of PPE over SUP, fit window and years 50 to 56, over 20 worlds of law C."""
    start, end, paper = FIT_FROM * YEAR, FIT_TO * YEAR, PAPER_TO * YEAR
    gains = []
    for k in range(20):
        rng = generator(200, where, k)
        catalog = simulate(rng, LAWS["C"], geography, background, keep).catalog
        beta = fit_magnitudes(catalog, end).beta
        ppe = fit_ppe(catalog, start, end, beta=beta).model
        rate = catalog.window(start, end, M_TARGET).t.size / (end - start)
        row = []
        for a, b in ((start, end), (end, paper)):
            targets = catalog.window(a, b, M_TARGET)
            place = ppe.place_rate(catalog, pairs_all(catalog, targets, m_min=M_TARGET))
            log_ratio = float(np.log(place * AREA / rate).sum())
            count = ppe.count(catalog, a, b) - rate * (b - a)
            row.append((log_ratio - count) / max(1, targets.t.size))
        gains.append(row)
    mean = np.mean(gains, axis=0)
    return float(mean[0]), float(mean[1])


def calibrate() -> dict[str, Any]:
    background, keep = pilot(("P", "A", "B", "C", "D"))
    grid, table = [Geography(w, s) for w in WIDTHS for s in SPREADS], []
    for k, geography in enumerate(grid):
        in_fit, in_test = map_gain(geography, background["C"], keep["C"], k)
        distance = ((in_fit - PUBLISHED_MAP_FIT) / 0.2) ** 2
        distance += ((in_test - PUBLISHED_MAP_TEST) / 0.45) ** 2
        table.append([geography.width, geography.spread, in_fit, in_test, distance])
    best = [min((r for r in table if r[0] == w), key=lambda r: r[4]) for w in WIDTHS]
    best.sort(key=lambda r: r[4])
    return {
        "columns": ["width_km", "spread", "ppe_over_sup_fit", "ppe_over_sup_test", "distance"],
        "grid": table,
        "geographies": [r[:2] for r in best],
        "background_a_year": background,
        "keep_small": keep,
        "counts": COUNTS,
        "code": code_hash(),
    }


# --------------------------------------------------------------------------- the simulator's checks
def check_simulator() -> dict[str, Any]:
    """Mark K2: direct offspring against theory, for parents of three magnitudes at one place."""
    out: dict[str, Any] = {}
    for name in ("A", "B", "C", "D"):
        law, rng = LAWS[name], generator(300 + INDEX[name])
        rows = []
        for m, parents in ((law.m0, 400_000), (6.5, 100_000), (8.0, 10_000)):
            place = np.repeat(worlds.uniform_points(rng, 1), parents, axis=0)
            life = 40.0 * YEAR
            family = (np.zeros(parents), np.full(parents, m), place)
            i, t, xyz = worlds.offspring(rng, law, family, life)
            z = law.z0 * math.exp(law.gamma * (m - law.m0))

            def late(x: Any, law: worlds.Law = law) -> Any:
                return 1.0 - (1.0 + np.asarray(x) / law.c) ** (1.0 - law.p)

            def far(x: Any, z: float = z, law: worlds.Law = law) -> Any:
                return 1.0 - (1.0 + np.asarray(x) / z**2) ** (1.0 - law.q)

            last = min(life, law.longest)
            all_late, all_far = late(last), far(min(law.furthest**2, 4.0 * rates.RADIUS**2))
            mean = law.productivity * math.exp(law.alpha * (m - law.m0)) * all_late * all_far
            total = float(mean * parents)
            gap = xyz - place[i]
            r2 = rates.RADIUS**2 * np.einsum("ij,ij->i", gap, gap)
            pick = slice(0, 50_000)
            rows.append(
                {
                    "magnitude": m,
                    "children": int(t.size),
                    "expected": total,
                    "p_count": float(2.0 * stats.norm.sf(abs(t.size - total) / math.sqrt(total))),
                    "p_delay": float(stats.kstest(late(t[pick]) / all_late, "uniform").pvalue),
                    "p_distance": float(stats.kstest(far(r2[pick]) / all_far, "uniform").pvalue),
                }
            )
        out[name] = rows
    return out


# --------------------------------------------------------------------------- the run
def programme(counts: dict[str, dict[str, int]]) -> list[tuple[str, int, int, int]]:
    """(law, geography, first world, number) of every batch, a round of every arm at a time."""
    every = [(name, int(g), n) for g, row in counts.items() for name, n in row.items()]
    top = max(n for *_, n in every)
    return [
        (name, g, first, min(BATCH, n - first))
        for first in range(0, top, BATCH)
        for name, g, n in every
        if first < n
    ]


def stamp(settings: dict[str, Any]) -> dict[str, str]:
    """What a batch must share with every other: the code and the settings, but for the counts."""
    kept = {k: v for k, v in settings.items() if k != "counts"}
    text = json.dumps(kept, sort_keys=True).encode()
    return {"code": code_hash(), "settings": sha256_hex(text)[:16]}


def run(work: Path, seconds: float, settings: dict[str, Any]) -> bool:
    """Make batches until the time is up. True when none is left."""
    work.mkdir(parents=True, exist_ok=True)
    mine, began = stamp(settings), time.monotonic()
    for name, geography, first, number in programme(settings["counts"]):
        path = work / f"{name}-{geography}-{first:04d}.json"
        if path.exists():
            if json.loads(path.read_text())["stamp"] != mine:
                msg = f"{path} was made by other code or settings; use another directory"
                raise RuntimeError(msg)
            continue
        if time.monotonic() - began > seconds:
            return False
        records = [make_world(name, geography, first + k, settings) for k in range(number)]
        partial = path.with_suffix(".part")
        partial.write_text(json.dumps({"stamp": mine, "worlds": records}))
        partial.rename(path)
    return True


# --------------------------------------------------------------------------- command line
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("calibrate", "check", "run"))
    parser.add_argument("--settings", type=Path, default=SETTINGS)
    parser.add_argument("--work", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--seconds", type=float, default=540.0)
    args = parser.parse_args(argv)
    if args.step == "run":
        if args.work is None:
            parser.error("run needs --work")
        return 0 if run(args.work, args.seconds, json.loads(args.settings.read_text())) else 3
    if args.out is None:
        parser.error(f"{args.step} needs --out")
    result = calibrate() if args.step == "calibrate" else check_simulator()
    args.out.write_text(json.dumps(result, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

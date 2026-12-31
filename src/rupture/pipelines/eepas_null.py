"""How much EEPAS gain appears in worlds that hold only ETAS clustering? SYNTHETIC only.

``experiments/_eepas-null/plan.md`` declared the worlds, models, scores, seeds and marks before
this code::

    python -m rupture.pipelines.eepas_null calibrate --out experiments/_eepas-null/settings.json
    python -m rupture.pipelines.eepas_null check --out DIR/check.json
    python -m rupture.pipelines.eepas_null run --work DIR --seconds 540
    python -m rupture.pipelines.eepas_null judge --work DIR --check DIR/check.json --out FILE

``run`` exits 3 while batches remain. A finished batch is not made again, and one made by other
code is refused.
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

from rupture.domain.common import sha256_hex
from rupture.models.eepas import fit, rates
from rupture.models.eepas.fit import (
    TransientProblem,
    above_target,
    fit_etas,
    fit_magnitudes,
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
INDEX = {"P": 0, "A": 1, "B": 2, "C": 3, "D": 4, "E1": 5, "E2": 6}
MU = {"E1": 0.26, "E2": 0.63}
WIDTHS, SPREADS = (25.0, 50.0, 100.0), (0.0, 1.0, 1.5, 2.0)
PUBLISHED_MAP_FIT, PUBLISHED_MAP_TEST = 1.67, 1.22
PUBLISHED_FIT, PUBLISHED_TEST = 0.54, 0.81
REACHES = (10, 19, 40)
BATCH = 10
WEIGHTED_WORLDS = 50
SETTINGS = Path("experiments/_eepas-null/settings.json")


def generator(*key: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([SEED, *key]))


def code_hash() -> str:
    files = (fit.__file__, rates.__file__, worlds.__file__, __file__)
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
    eepas = fit_transient(problem)
    on_static = fit_transient(
        replace(
            problem,
            background=_etas_density(static.model, known, targets, sizes.beta_eep),
            background_count=static.model.count(known, start, end) * above_target(sizes.beta_eep),
        )
    )
    weights, light = None, None
    if weighted:
        weights = aftershock_weights(catalog, ppe.model, beta=sizes.beta, beta_eep=sizes.beta_eep)
        light = fit_transient(replace(problem, weights=weights[: known.t.size]))
    found = {
        "ppe": ppe,
        "ppe_all": ppe_all,
        "static": static,
        "etas": etas,
        "eepas": eepas,
        "eepas_static": on_static,
    }
    return (
        Models(
            sizes.beta,
            sizes.beta_eep,
            targets.t.size / (end - start) / AREA,
            ppe.model,
            ppe_all.model,
            static.model,
            etas.model,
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
        "LETAS": Arm(
            np.log(_etas_density(models.etas, catalog, targets, models.beta_eep)),
            lambda until: share * models.etas.count(catalog, start, until),
        ),
        "EEPAS": mixture(models.eepas, ppe, count_ppe),
        "EEPAS-S": mixture(models.eepas_static, static, count_static),
    }
    if models.eepas_weighted is not None and weights is not None:
        out["EEPAS-W"] = mixture(replace(models.eepas_weighted, weights=weights), ppe, count_ppe)
    return targets, out


def _truth_shortfall(catalog: Catalog, mu: float, models: Models) -> float:
    """Fitted less true log likelihood in the fit window, true map and b-values on both sides."""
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
    record["b"] = [models.beta / rates.LN10, models.beta_eep / rates.LN10]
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
        settings["background_a_year"][str(geography)][base],
    )
    catalog, extra = made.catalog, {}
    if name in MU:
        draw = draw_eepas(rng, catalog, MU[name])
        catalog, extra = draw.catalog, {"drawn": draw.drawn, "drawn_expected": draw.expected}
    record: dict[str, Any] = {"law": name, "geography": geography, "world": world, **extra}
    record["targets_a_year"] = float(np.count_nonzero(catalog.m >= M_TARGET)) / END
    record["inputs_a_year"] = catalog.t.size / END
    try:
        scored, models = score_world(catalog, weighted=world < WEIGHTED_WORLDS and geography == 0)
        if name in MU:
            scored["over_truth"] = _truth_shortfall(catalog, MU[name], models)
        record |= scored
    except (ValueError, FloatingPointError, np.linalg.LinAlgError) as error:
        record["failed"] = repr(error)
    record["seconds"] = time.process_time() - began
    return record


# --------------------------------------------------------------------------- calibration
def background_rates(geography: Geography, laws: tuple[str, ...], where: int) -> dict[str, float]:
    """Background events a year that give ``TARGETS_A_YEAR``, from a pilot of 40 worlds."""
    out = {}
    for name in laws:
        trial = 100.0
        total = sum(
            simulate(
                generator(100 + INDEX[name], where, k), LAWS[name], geography, trial
            ).expected_targets
            for k in range(40)
        )
        out[name] = trial * TARGETS_A_YEAR * 40 * END / total
    return out


def map_gain(geography: Geography, background: float, where: int) -> tuple[float, float]:
    """Mean gain of PPE over SUP, fit window and years 50 to 56, over 20 worlds of law C."""
    start, end, paper = FIT_FROM * YEAR, FIT_TO * YEAR, PAPER_TO * YEAR
    gains = []
    for k in range(20):
        catalog = simulate(generator(200, where, k), LAWS["C"], geography, background).catalog
        sizes = fit_magnitudes(catalog, end)
        ppe = fit_ppe(catalog, start, end, beta=sizes.beta).model
        rate = catalog.window(start, end, M_TARGET).t.size / (end - start)
        row = []
        for a, b in ((start, end), (end, paper)):
            targets = catalog.window(a, b, M_TARGET)
            place = ppe.place_rate(catalog, pairs_all(catalog, targets, m_min=M_TARGET))
            log_ratio = float(np.log(place * AREA / rate).sum())
            count = ppe.count(catalog, a, b) - rate * (b - a)
            row.append((log_ratio - count) / targets.t.size)
        gains.append(row)
    mean = np.mean(gains, axis=0)
    return float(mean[0]), float(mean[1])


def calibrate() -> dict[str, Any]:
    grid, table = [Geography(w, s) for w in WIDTHS for s in SPREADS], []
    # the count does not depend on where events are, so one pilot serves every geography
    background = background_rates(grid[0], ("P", "A", "B", "C", "D"), 0)
    for k, geography in enumerate(grid):
        in_fit, in_test = map_gain(geography, background["C"], k)
        distance = ((in_fit - PUBLISHED_MAP_FIT) / 0.2) ** 2
        distance += ((in_test - PUBLISHED_MAP_TEST) / 0.3) ** 2
        table.append([geography.width, geography.spread, in_fit, in_test, distance])
    width, spread, in_fit, in_test, _ = min(table, key=lambda row: row[4])
    return {
        "columns": ["width_km", "spread", "ppe_over_sup_fit", "ppe_over_sup_test", "distance"],
        "grid": table,
        "geographies": [[width, spread], [width / 2.0, spread], [width * 2.0, spread]],
        "chosen_gains": [in_fit, in_test],
        "background_a_year": {str(k): background for k in range(3)},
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
def programme(counts: dict[str, int]) -> list[tuple[str, int, int]]:
    """(law, geography, first world) of every batch, a round of every arm at a time."""
    arms_ = [(name, 0, counts["main"]) for name in INDEX if name != "D"]
    arms_ += [("D", 0, counts["stress"])]
    arms_ += [(name, g, counts["neighbour"]) for g in (1, 2) for name in ("P", "C")]
    top = max(counts.values())
    return [(name, g, first) for first in range(0, top, BATCH) for name, g, n in arms_ if first < n]


def run(work: Path, seconds: float, settings: dict[str, Any]) -> bool:
    """Make batches until the time is up. True when none is left."""
    work.mkdir(parents=True, exist_ok=True)
    code, began = code_hash(), time.monotonic()
    for name, geography, first in programme(settings["counts"]):
        path = work / f"{name}-{geography}-{first:04d}.json"
        if path.exists():
            if json.loads(path.read_text())["code"] != code:
                msg = f"{path} was made by other code; use another directory"
                raise RuntimeError(msg)
            continue
        if time.monotonic() - began > seconds:
            return False
        records = [make_world(name, geography, first + k, settings) for k in range(BATCH)]
        partial = path.with_suffix(".part")
        partial.write_text(json.dumps({"code": code, "worlds": records}))
        partial.rename(path)
    return True


# --------------------------------------------------------------------------- the verdict
def exact_interval(hits: int, n: int) -> tuple[float, float]:
    low = 0.0 if hits == 0 else float(stats.beta.ppf(0.025, hits, n - hits + 1))
    high = 1.0 if hits == n else float(stats.beta.ppf(0.975, hits + 1, n - hits))
    return low, high


def critical_value(values: FloatArray, level: float = 0.025) -> float:
    """The order statistic whose exceedance rate in a new draw is at most ``level``."""
    ordered = np.sort(values)
    k = math.ceil((1.0 - level) * (values.size + 1)) - 1
    return float(ordered[k]) if k < values.size else math.inf


def _summary(values: FloatArray) -> dict[str, float]:
    low, middle, high = np.percentile(values, [2.5, 50.0, 97.5])
    return {
        "mean": float(values.mean()),
        "se": float(values.std(ddof=1) / math.sqrt(values.size)),
        "p2.5": float(low),
        "median": float(middle),
        "p97.5": float(high),
    }


def load(work: Path) -> dict[tuple[str, int], list[dict[str, Any]]]:
    out: dict[tuple[str, int], list[dict[str, Any]]] = {}
    for path in sorted(work.glob("*-*-*.json")):
        for record in json.loads(path.read_text())["worlds"]:
            out.setdefault((record["law"], record["geography"]), []).append(record)
    return out


def gain(records: list[dict[str, Any]], over: str, of: str, window: str) -> FloatArray:
    size = "n_fit" if window == "fit" else "n_test"
    return np.asarray([(r[window][of] - r[window][over]) / r[size] for r in records])


def reach(records: list[dict[str, Any]], of: str, n: int) -> FloatArray:
    return np.asarray(
        [
            r["reach"][str(n)][of] - r["reach"][str(n)]["LETAS"]
            for r in records
            if str(n) in r["reach"]
        ]
    )


COMPARISONS = (
    ("PPE", "SUP"), ("EEPAS", "PPE"), ("EEPAS", "SUP"), ("PPE-all", "PPE"), ("SMAP", "PPE"),
    ("LETAS", "PPE"), ("LETAS", "SMAP"), ("EEPAS", "SMAP"), ("EEPAS-S", "SMAP"),
    ("EEPAS", "LETAS"), ("EEPAS-S", "LETAS"),
)  # fmt: skip


def judge(work: Path, settings: dict[str, Any], check: dict[str, Any]) -> dict[str, Any]:
    every = load(work)
    failed = {f"{k[0]}-{k[1]}": sum("failed" in r for r in v) for k, v in every.items()}
    good = {k: [r for r in v if "failed" not in r and r["n_test"]] for k, v in every.items()}
    result: dict[str, Any] = {
        "synthetic": True,
        "plan": "experiments/_eepas-null/plan.md",
        "code": code_hash(),
        "settings": settings,
        "worlds": {f"{k[0]}-{k[1]}": len(v) for k, v in good.items()},
        "failed": failed,
        "processor_hours": sum(r["seconds"] for v in every.values() for r in v) / 3600.0,
    }
    gains: dict[str, Any] = {}
    for key, records in good.items():
        rows: dict[str, Any] = {}
        for of, over in COMPARISONS:
            rows[f"{of} over {over}"] = {
                w: _summary(gain(records, over, of, w)) for w in ("fit", "test")
            }
        in_fit, in_test = (gain(records, "PPE", "EEPAS", w) for w in ("fit", "test"))
        n = len(records)
        for label, hit in (
            ("fit", in_fit >= PUBLISHED_FIT),
            ("test", in_test >= PUBLISHED_TEST),
            ("both", (in_fit >= PUBLISHED_FIT) & (in_test >= PUBLISHED_TEST)),
        ):
            count = int(hit.sum())
            rows[f"share reaching published, {label}"] = [count, n, *exact_interval(count, n)]
        light = [r for r in records if "EEPAS-W" in r["fit"]]
        if light:
            rows["first worlds, with and without aftershock weights"] = {
                name: {w: _summary(gain(light, "PPE", name, w)) for w in ("fit", "test")}
                for name in ("EEPAS", "EEPAS-W")
            }
        gains[f"{key[0]}-{key[1]}"] = rows
    result["gains"] = gains
    result["clustering_part"] = _clustering_part(good)
    result["power"] = _power(good)
    result["marks"] = _marks(every, good, settings, check)
    result["verdicts"] = _verdicts(result)
    return result


def _clustering_part(good: dict[tuple[str, int], list[dict[str, Any]]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for (law, geography), records in good.items():
        if law in ("P", *MU) or ("P", geography) not in good:
            continue
        row = {}
        for w in ("fit", "test"):
            a = gain(records, "PPE", "EEPAS", w)
            b = gain(good["P", geography], "PPE", "EEPAS", w)
            error = math.sqrt(a.var(ddof=1) / a.size + b.var(ddof=1) / b.size)
            row[w] = {"difference": float(a.mean() - b.mean()), "se": error}
        out[f"{law}-{geography}"] = row
    return out


def _power(good: dict[tuple[str, int], list[dict[str, Any]]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for of in ("EEPAS", "EEPAS-S"):
        for n in REACHES:
            cuts = {law: critical_value(reach(good[law, 0], of, n)) for law in "ABC"}
            cut = max(cuts.values())
            shares = {}
            for (law, geography), records in good.items():
                values = reach(records, of, n)
                hits = int((values > cut).sum())
                shares[f"{law}-{geography}"] = {
                    "above": [hits, int(values.size), *exact_interval(hits, values.size)],
                    "total": _summary(values),
                }
            out[f"{of}, {n} targets"] = {"critical": cuts, "used": cut, "worlds": shares}
    return out


def _marks(
    every: dict[tuple[str, int], list[dict[str, Any]]],
    good: dict[tuple[str, int], list[dict[str, Any]]],
    settings: dict[str, Any],
    check: dict[str, Any],
) -> dict[str, Any]:
    smallest = min(
        row[k]
        for rows in check.values()
        for row in rows
        for k in ("p_count", "p_delay", "p_distance")
    )
    yearly = {k: float(np.mean([r["targets_a_year"] for r in every[k, 0]])) for k in "PABCD"}
    draws = {}
    for law in MU:
        seen = sum(r["drawn"] for r in every[law, 0])
        expected = sum(r["drawn_expected"] for r in every[law, 0])
        draws[law] = [seen, expected, (seen - expected) / math.sqrt(expected)]
    truth = np.asarray([r["over_truth"] for r in good["E1", 0]])
    found = {k: _recovered(good[k, 0]) for k in MU}
    one, (in_fit, in_test) = found["E1"], settings["chosen_gains"]
    recovery = (
        abs(one["a_m"]["median"] - 1.45) <= 0.10
        and abs(one["a_t"]["median"] - 1.20) <= 0.15
        and abs(one["mu"]["median"] - 0.26) <= 0.10
        and abs(one["log10_sd_at_6.5"]["median"] - TRUE_SD) <= 0.10
    )
    return {
        "K2": {"smallest_p": smallest, "passed": smallest >= 1e-4},
        "K3": {
            "a_year": yearly,
            "passed": all(abs(v / 4.0 - 1.0) <= 0.05 for v in yearly.values()),
        },
        "K4": {"drawn": draws, "passed": all(abs(v[2]) < 4.0 for v in draws.values())},
        "K5": {
            "share_not_below_truth": float((truth >= -0.05).mean()),
            "worst": float(truth.min()),
            "passed": bool((truth >= -0.05).mean() >= 0.98),
        },
        "K6": {
            "gains": [in_fit, in_test],
            "passed": abs(in_fit - 1.67) <= 0.25 and abs(in_test - 1.22) <= 0.35,
        },
        "R": {"estimates": found, "log10_sd_at_6.5_true": TRUE_SD, "passed": recovery},
    }


TRUE_SD = math.log10(4.45) + 0.43 * 6.5 / 2.0


def _recovered(records: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    rows = [r["parameters"]["EEPAS"] for r in records]
    columns = {k: np.asarray([r[k] for r in rows]) for k in ("a_m", "a_t", "mu", "sigma_a", "b_a")}
    columns["log10_sd_at_6.5"] = np.log10(columns["sigma_a"]) + columns["b_a"] * 3.25
    return {k: _summary(v) for k, v in columns.items()}


def _verdicts(result: dict[str, Any]) -> dict[str, str]:
    shares = [result["gains"][f"{law}-0"]["share reaching published, both"] for law in "ABC"]
    if any(low > 0.025 for _, _, low, _ in shares):
        false_gain = "ordinary clustering and a coarse map can produce the published gain"
    elif all(high < 0.025 for *_, high in shares):
        false_gain = "ordinary clustering and a coarse map do not explain it here"
    else:
        false_gain = "undecided"
    out = {"F": false_gain}
    for name, block in result["power"].items():
        _, _, low, high = block["worlds"]["E1-0"]["above"]
        verdict = "could settle it" if low > 0.8 else "could not settle it"
        out[f"W, {name}"] = "undecided" if low <= 0.8 <= high else verdict
    return out


# --------------------------------------------------------------------------- command line
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("calibrate", "check", "run", "judge"))
    parser.add_argument("--settings", type=Path, default=SETTINGS)
    parser.add_argument("--work", type=Path)
    parser.add_argument("--check", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--seconds", type=float, default=540.0)
    args = parser.parse_args(argv)
    if args.step == "run":
        if args.work is None:
            parser.error("run needs --work")
        return 0 if run(args.work, args.seconds, json.loads(args.settings.read_text())) else 3
    if args.out is None:
        parser.error(f"{args.step} needs --out")
    if args.step == "calibrate":
        result = calibrate()
    elif args.step == "check":
        result = check_simulator()
    else:
        if args.work is None or args.check is None:
            parser.error("judge needs --work and --check")
        settings = json.loads(args.settings.read_text())
        result = judge(args.work, settings, json.loads(args.check.read_text()))
    args.out.write_text(json.dumps(result, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

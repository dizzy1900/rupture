"""Is a "positive" fit sounder than ETAS-I when events are missing? **SYNTHETIC.** (ADR-0107)

``experiments/_etas-positive/plan.md`` declared the catalogues, fits, seeds and marks before this
code; the constants repeat it. Nothing here reads a catalogue of earthquakes. One file per
catalogue; one that is there is kept, and one made by other code is refused::

    python -m rupture.pipelines.etas_positive run --work DIR            # until done or ceiling
    python -m rupture.pipelines.etas_positive combine --work DIR --out FILE

The worlds A and P, their seeds and their spans are those of pull request 57
(``fitted_recovery``), written again here because that work is not merged. Every fit sees rows
before the split only.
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
from scipy.optimize import minimize

from rupture.domain.common import sha256_hex
from rupture.domain.positive_events import (
    PositiveDesign,
    beta_from_excess,
    last_recorded_bin,
    next_event,
    next_larger_event,
)
from rupture.domain.recorded_events import (
    BinnedMagnitudeLaw,
    LevelSteps,
    event_levels,
    level_steps,
)
from rupture.pipelines.recorded_event_fit import (
    FIT_BOX,
    FUNCTION_TOLERANCE,
    GRADIENT_TOLERANCE,
    MAX_EVALUATIONS,
    Scored,
    climb,
    ln_kappa0_for,
    mean_productivity,
    names_of,
)
from rupture.scoring.positive_events import positive_score
from rupture.scoring.recorded_event.gradient import (
    ETA,
    KAPPA0,
    MU,
    from_unconstrained,
    log_kappa0,
    to_unconstrained,
)
from rupture.scoring.recorded_event.kernels import EtasParameters, omori_cdf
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
)

FloatArray = npt.NDArray[np.float64]
BoolArray = npt.NDArray[np.bool_]
IntArray = npt.NDArray[np.int64]

# Declared in the plan before the code. Do not edit after a run.
SEED = 20270310
START, SPLIT, END = 100.0, 1300.0, 1900.0
WORLD_NUMBER = {"A": 1, "P": 2}
RIGHT, LOW, HIGH = 2.0, 2.3, 1.7
CATALOGUES, LOCAL_CATALOGUES, TWO_STARTS = 40, 24, 10
LOCAL_KM = 50.0
HUNDRED_DAYS = 100.0
CEILING_HOURS = 4.0
RESAMPLES = 10_000
SAME_MAXIMUM, AGREE, FAILED = 0.01, 0.90, 0.05
RECOVERED, RELEVANT, Z = 0.10, 0.02, 3.0
LOST_LOCALLY = 0.01
JUDGED = ("ln_mu", "alpha", "ln_n100")
RIVALS = ("N", "E0", "E1", "E1 low", "E1 high")
CURVE = {"E0": RIGHT, "E1": RIGHT, "E1 low": LOW, "E1 high": HIGH, "T": RIGHT}
FITS = {
    "A": ("N", "E0", "E1", "E1 low", "E1 high", "P1", "P2", "PW", "P1 true", "T"),
    "A0": ("N", "P1", "P2", "PW"),
    "S": ("N", "E1", "P1", "P2"),
}
FITS |= {"P": FITS["A"], "P0": FITS["A0"]}
TWICE = ("N", "E0", "E1", "P1", "P2")
FAST = EngineOptions(method="fast")
FILE = Path(__file__)


# --------------------------------------------------------------------------- the worlds
def published() -> tuple[EtasParameters, BinnedMagnitudeLaw]:
    """World P: pull request 57's, near published Californian exponents."""
    beta, d, gamma, rho = 2.32, 0.5, 1.2, 0.6
    law = BinnedMagnitudeLaw.gutenberg_richter(beta=beta, m_ref=3.0, delta_m=0.1, m_top=7.45)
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


def setup_of(letter: str) -> SyntheticSetup:
    base = dataclasses.replace(default_setup("hard"), auxiliary_days=START, end_days=END)
    if letter == "A":
        return base
    p, law = published()
    return dataclasses.replace(base, parameters=p, law=law)


def draw(world: str, index: int) -> SyntheticCatalogue:
    """The world's events and which are recorded. A0, P0 and S change only the second."""
    letter = "P" if world.startswith("P") else "A"
    rng = np.random.default_rng([SEED, WORLD_NUMBER[letter], index])
    cat = simulate(rng, setup_of(letter))
    if world.endswith("0"):
        return dataclasses.replace(cat, recorded=np.ones(len(cat), dtype=bool))
    return dataclasses.replace(cat, recorded=seen_locally(cat)) if world == "S" else cat


def seen_locally(cat: SyntheticCatalogue, reach_km: float = LOCAL_KM) -> BoolArray:
    """The hard detection law with the curves of recorded events within ``reach_km`` only."""
    law, radius = cat.setup.law, cat.setup.geometry.earth_radius_km
    if radius is None:
        msg = "distances here are on the sphere"
        raise ValueError(msg)
    lon, lat = np.radians(cat.lon), np.radians(cat.lat)
    xyz = np.stack((np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)), axis=1)
    magnitudes = law.m_ref + law.delta_m * cat.bin_index
    out = np.zeros(len(cat), dtype=bool)
    chord = 2.0 * math.sin(reach_km / radius / 2.0)
    for i, t in enumerate(cat.days):
        near = out[:i] & (cat.days[:i] < t)
        near &= np.linalg.norm(xyz[:i] - xyz[i], axis=1) <= chord
        hidden_below = law.m_ref
        if near.any():
            curves = cat.setup.curve.mc_after(magnitudes[:i][near], t - cat.days[:i][near])
            hidden_below = max(hidden_below, float(curves.max()))
        out[i] = magnitudes[i] >= hidden_below - 1e-9 * law.delta_m
    return out


# --------------------------------------------------------------------------- what a fit is given
@dataclasses.dataclass(frozen=True)
class Seen:
    """A catalogue up to an instant: the rows a network has, or every event with those flagged."""

    cat: SyntheticCatalogue
    window: tuple[float, float]
    every: bool = False

    @property
    def keep(self) -> BoolArray:
        held = self.cat.days < self.window[1]
        return held if self.every else held & self.cat.recorded

    def _rows(self, level: IntArray, steps: LevelSteps) -> Scored:
        cat, keep = self.cat, self.keep
        rows = RecordedCatalogue(
            days=cat.days[keep],
            lon=cat.lon[keep],
            lat=cat.lat[keep],
            bin_index=cat.bin_index[keep],
            level=level[keep],
            dataset="SYNTHETIC-etas-positive",
            recorded=cat.recorded[keep] if self.every else None,
        )
        return Scored(rows, cat.setup.law, steps, cat.setup.geometry, self.window)

    def under(self, offset: float) -> Scored:
        """Levelled by the curve with that offset, raised by the recorded rows alone."""
        cat, law, end = self.cat, self.cat.setup.law, self.window[1]
        seen = (cat.days < end) & cat.recorded
        how: dict[str, Any] = {
            "curve": cat.setup.curve.model_copy(update={"offset": offset}),
            "m_ref": law.m_ref,
            "delta_m": law.delta_m,
            "max_level": law.top_level,
        }
        magnitudes = law.m_ref + law.delta_m * cat.bin_index[seen]
        steps = level_steps(cat.days[seen], magnitudes, window=(0.0, end), **how)
        level = np.zeros(len(cat), dtype=np.int64)
        level[seen] = event_levels(cat.days[seen], magnitudes, **how)
        missed = (cat.days < end) & ~cat.recorded
        level[missed] = steps.level_before(cat.days[missed])
        return self._rows(level, steps)

    def flat(self) -> Scored:
        """No level at all."""
        steps = LevelSteps(np.array([0.0, self.window[1]]), np.zeros(1, dtype=np.int64))
        return self._rows(np.zeros(len(self.cat), dtype=np.int64), steps)

    def above_the_last(self) -> Scored:
        """Levelled at one bin above the last recorded row, for the engine: PW's targets and
        sources. At the top bin the level is the top bin, which admits an equal event; under the
        hard law none is missed there."""
        cat, end = self.cat, self.window[1]
        seen = np.flatnonzero((cat.days < end) & cat.recorded)
        days, bins, top = cat.days[seen], cat.bin_index[seen], cat.setup.law.top_level
        level = np.zeros(len(cat), dtype=np.int64)
        level[seen] = np.minimum(last_recorded_bin(days, bins) + 1, top)
        instants, first = np.unique(days, return_index=True)
        after = np.minimum(np.maximum.reduceat(bins, first) + 1, top)
        edges = np.concatenate(([0.0], instants, [end]))
        levels = np.concatenate(([0], after))
        rises = np.concatenate(([True], np.diff(levels) != 0))
        return self._rows(level, LevelSteps(np.append(edges[:-1][rises], end), levels[rises]))

    def design(self, name: str) -> PositiveDesign:
        seen = (self.cat.days < self.window[1]) & self.cat.recorded
        make = next_larger_event if name == "P2" else next_event
        return make(self.cat.days[seen], self.cat.bin_index[seen], self.cat.setup.law, self.window)


# --------------------------------------------------------------------------- the fits
def climb_positive(
    model: IntensityModel, x0: FloatArray, flat: Scored, design: PositiveDesign
) -> dict[str, Any]:
    """:func:`~.recorded_event_fit.climb` for a positive score: its bounds, stops and answers."""
    n, evaluations = max(int(design.count.sum()), 1), 0

    def objective(moved: FloatArray) -> tuple[float, FloatArray]:
        nonlocal evaluations
        evaluations += 1
        x = np.append(moved, x0[ETA:])
        at = positive_score(x, model, flat.catalogue, flat.law, flat.geometry, design)
        return -at.score / n, -at.slopes[:ETA] / n

    began, box = time.process_time(), FIT_BOX[:ETA]
    out: dict[str, Any] = {"start": x0.tolist(), "on_the_box": []}
    try:
        found = minimize(
            objective,
            x0[:ETA],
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
    except (ValueError, OverflowError, RuntimeError) as error:  # the engine's refusals
        spent = round(time.process_time() - began, 2)
        failure = f"refused: {error}"
        return out | {"failure": failure, "evaluations": evaluations, "processor_seconds": spent}
    return out | {
        "x": [*found.x.tolist(), *x0[ETA:].tolist()],
        "score": -float(found.fun) * n,
        "evaluations": evaluations,
        "processor_seconds": round(time.process_time() - began, 2),
        "on_the_box": [
            name
            for name, v, (a, b) in zip(names_of(ETA), found.x, box, strict=True)
            if not a < v < b
        ],
        "failure": None if found.success else f"not converged: {found.message}",
    }


def base_of(name: str) -> IntensityModel:
    if name in {"T", "P1 true"}:
        return all_source_intensity(TRUE_PARAMETERS)
    weighted = name.startswith("E1") or name == "PW"
    return (recorded_event_etas_i if weighted else plain_etas)(TRUE_PARAMETERS)


def fit(name: str, cat: SyntheticCatalogue, start: str = "g") -> dict[str, Any]:
    seen = Seen(cat, (START, SPLIT), every=name in {"T", "P1 true"})
    if name in CURVE or name in {"N", "PW"}:
        curve = CURVE.get(name)
        scored = seen.above_the_last() if name == "PW" else seen.flat()
        scored = scored if curve is None else seen.under(curve)
        return climb(base_of(name), scored.start(start, "E1"), scored, range(ETA))
    flat = seen.flat()
    return climb_positive(base_of(name), flat.start(start, "E1"), flat, seen.design(name[:2]))


def readable(x: npt.ArrayLike, law: BinnedMagnitudeLaw) -> dict[str, float]:
    """The numbers a fit is judged by, and two described."""
    p, _ = from_unconstrained(x)
    direct = log_kappa0(p) + math.log(mean_productivity(p.alpha, law))
    within = float(omori_cdf(p, np.array([HUNDRED_DAYS]))[0])
    return {
        "ln_mu": math.log(p.mu),
        "alpha": p.alpha,
        "ln_n100": direct + math.log(within),
        "ln_c": math.log(p.c),
        "p": 1.0 + p.omega,
    }


# --------------------------------------------------------------------------- the later span
def source_weights(name: str, p: EtasParameters, seen: Seen) -> FloatArray:
    """What each recorded row counts for as a source, in the form its parameters were fitted in."""
    if name in {"N", "E0", "P1", "P2"}:
        return np.ones(int(seen.keep.sum()))
    rows = (seen.above_the_last() if name == "PW" else seen.under(CURVE[name])).catalogue
    law = seen.cat.setup.law
    return np.where(rows.in_domain(), law.source_weight(p.alpha)[rows.level], 0.0)


def gross(score_table: ScoreTable) -> dict[str, float]:
    spent = float(np.sum(score_table.compensator()))
    return {"score": float(np.sum(score_table.log_rate)) - spent, "expected": spent}


def later(world: str, fits: Mapping[str, Mapping[str, Any]], cat: SyntheticCatalogue) -> Any:
    """Every fit on the later span, one step ahead: on the rows above the right curve, and on
    those larger than the last."""
    seen = Seen(cat, (SPLIT, END))
    complete = world.endswith("0")
    domains = {
        "curve": seen.flat() if complete else seen.under(RIGHT),
        "positive": seen.above_the_last(),
    }
    out: dict[str, Any] = {}
    for domain, rows in domains.items():
        given = (rows.catalogue, rows.law, rows.steps, rows.geometry, [(SPLIT, END)])
        here: dict[str, Any] = {"n": rows.targets}
        for name, one in fits.items():
            if one["failure"] is not None or name in {"T", "P1 true"}:
                continue
            p, _ = from_unconstrained(one["x"])
            weights = source_weights(name, p, seen)
            table = evaluate(
                plain_etas(p), *given, source_weight_override=weights, options=FAST
            )  # fmt: skip
            here[name] = gross(table)
        out[domain] = here
    if not complete:
        every = Seen(cat, (SPLIT, END), every=True).under(RIGHT)
        truth = evaluate(
            all_source_intensity(cat.setup.parameters),
            every.catalogue, every.law, every.steps, every.geometry,
            [(SPLIT, END)], options=FAST,
        )  # fmt: skip
        out["curve"]["truth"] = gross(truth)
    return out


# --------------------------------------------------------------------------- one catalogue
def missing(cat: SyntheticCatalogue) -> dict[str, Any]:
    """What is missing, and what is missing among events the method takes to be complete."""
    at = np.flatnonzero(cat.recorded)
    days, bins = cat.days[at], cat.bin_index[at]
    before = np.searchsorted(days, cat.days, side="left") - 1
    last = np.where(before >= 0, bins[np.maximum(before, 0)], -1)
    inside = cat.days >= START
    above, equal = inside & (cat.bin_index > last), inside & (cat.bin_index == last)
    return {
        "events": int(inside.sum()),
        "missed": int((inside & ~cat.recorded).sum()),
        "above_the_last": int(above.sum()),
        "missed_above_the_last": int((above & ~cat.recorded).sum()),
        "missed_equal_to_the_last": int((equal & ~cat.recorded).sum()),
        "beta": beta_from_excess(days, bins, cat.setup.law.delta_m),
    }


def at_the_truth(cat: SyntheticCatalogue) -> dict[str, float]:
    """V2: P1's targets counted and expected on the fitted span, every event a source."""
    seen = Seen(cat, (START, SPLIT), every=True)
    flat = seen.flat()
    x = to_unconstrained(cat.setup.parameters)
    at = positive_score(
        x, base_of("P1 true"), flat.catalogue, flat.law, flat.geometry, seen.design("P1")
    )
    return {"observed": at.observed, "expected": at.expected}


def unit(world: str, index: int) -> dict[str, Any]:
    cat = draw(world, index)
    law = cat.setup.law
    fits = {name: fit(name, cat) for name in FITS[world]}
    truth = readable(to_unconstrained(cat.setup.parameters), law)
    for one in fits.values():
        if one["failure"] is None:
            got = readable(one["x"], law)
            one["error"] = {k: got[k] - truth[k] for k in truth}
    out: dict[str, Any] = {
        "missing": missing(cat),
        "fits": fits,
        "later": later(world, fits, cat),
    }
    if world in {"A", "P"}:
        out["at_the_truth"] = at_the_truth(cat)
        if index < TWO_STARTS:
            out["second"] = {name: fit(name, cat, "p") for name in TWICE}
    return out


# --------------------------------------------------------------------------- running
@functools.cache
def code() -> str:
    """The engine, the starts, the selection, the score and this file: what made a unit."""
    root = FILE.parents[1]
    parts = [
        FILE,
        FILE.with_name("recorded_event_fit.py"),
        root / "domain" / "positive_events.py",
        root / "scoring" / "positive_events.py",
    ]
    return sha256_hex(_code_digest().encode() + b"".join(p.read_bytes() for p in parts))


def queue() -> list[tuple[str, int]]:
    """Every catalogue in the declared order."""
    out = [(w, i) for i in range(CATALOGUES) for w in ("A", "P")]
    out += [(w, i) for i in range(CATALOGUES) for w in ("A0", "P0")]
    return out + [("S", i) for i in range(LOCAL_CATALOGUES)]


def read(path: Path) -> dict[str, Any]:
    made: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    if made["code"] != code():
        msg = f"{path.name} was made by other code: move it away and run it again"
        raise RuntimeError(msg)
    return made


def run(names: Sequence[tuple[str, int]], work: Path, at_most: int | None = None) -> int:
    """What is not there yet, one after the other. 3 if the ceiling stopped it, 4 if ``at_most``
    did. No result is shown."""
    work.mkdir(parents=True, exist_ok=True)
    spent = sum(read(p)["processor_seconds"] for p in work.glob("*-*.json")) / 3600.0
    made = 0
    for world, index in names:
        path = work / f"{world}-{index:03d}.json"
        if path.exists():
            continue
        if spent >= CEILING_HOURS:
            sys.stderr.write(f"the ceiling of {CEILING_HOURS} processor hours is reached\n")
            return 3
        if at_most is not None and made >= at_most:
            return 4
        began = time.process_time()
        one = unit(world, index)
        seconds = round(time.process_time() - began, 1)
        one |= {"label": "SYNTHETIC", "code": code(), "processor_seconds": seconds}
        temporary = path.with_suffix(".part")
        temporary.write_text(json.dumps(one, allow_nan=False) + "\n", encoding="utf-8")
        temporary.replace(path)
        spent, made = spent + seconds / 3600.0, made + 1
        sys.stdout.write(f"{path.stem} {seconds} s, {spent:.2f} h\n")
        sys.stdout.flush()
    return 0


# --------------------------------------------------------------------------- judging
def _picks(size: int) -> IntArray:
    return np.random.default_rng(SEED).integers(0, size, size=(RESAMPLES, size))


def _interval(draws: FloatArray) -> list[float]:
    return [float(v) for v in np.percentile(draws, [2.5, 97.5])]


def errors(units: Sequence[Mapping[str, Any]], name: str, key: str) -> FloatArray:
    """One error per catalogue; NaN where the fit failed."""
    return np.array(
        [u["fits"][name].get("error", {}).get(key, math.nan) for u in units], dtype=np.float64
    )


def bias(e: FloatArray) -> dict[str, Any]:
    e = e[np.isfinite(e)]
    low, high = _interval(e[_picks(e.size)].mean(axis=1))
    inside = low >= -RECOVERED and high <= RECOVERED
    outside = low > RECOVERED or high < -RECOVERED
    return {
        "mean": float(e.mean()),
        "interval_95": [low, high],
        "standard_deviation": float(e.std(ddof=1)),
        "root_mean_square": float(np.sqrt(np.mean(e**2))),
        "median": float(np.median(e)),
        "catalogues": int(e.size),
        "verdict": "recovered" if inside else "biased" if outside else "open",
    }


def paired(a: FloatArray, b: FloatArray) -> dict[str, Any]:
    """The mean of ``a - b`` over catalogues that have both, in its standard errors."""
    d = (a - b)[np.isfinite(a - b)]
    error = float(d.std(ddof=1) / math.sqrt(d.size))
    return {"mean": float(d.mean()), "standard_error": error, "z": float(d.mean() / error)}


def sounder(units: Sequence[Mapping[str, Any]], mine: str, rival: str) -> dict[str, Any]:
    """Root mean square errors compared, parameter by parameter: mark Q."""
    out: dict[str, Any] = {}
    better = worse = 0
    for key in JUDGED:
        a, b = errors(units, mine, key), errors(units, rival, key)
        both = np.isfinite(a) & np.isfinite(b)
        a2, b2 = a[both] ** 2, b[both] ** 2
        picks = _picks(a2.size)
        draws = np.sqrt(a2[picks].mean(axis=1)) - np.sqrt(b2[picks].mean(axis=1))
        low, high = _interval(draws)
        better, worse = better + (high < 0.0), worse + (low > 0.0)
        out[key] = {
            "difference": float(np.sqrt(a2.mean()) - np.sqrt(b2.mean())),
            "interval_95": [low, high],
        }
    verdict = "mixed or open"
    if better >= 2 and not worse:
        verdict = "sounder"
    elif worse >= 2 and not better:
        verdict = "less sound"
    return out | {"verdict": verdict}


def gain(
    units: Sequence[Mapping[str, Any]], mine: str, rival: str, domain: str = "curve"
) -> dict[str, Any]:
    """Nats an event on the later span, a ratio of sums: mark G."""
    here = [u["later"][domain] for u in units]
    here = [h for h in here if mine in h and rival in h]
    top = np.array([h[mine]["score"] - h[rival]["score"] for h in here])
    n = np.array([h["n"] for h in here], dtype=np.float64)
    picks = _picks(n.size)
    low, high = _interval(top[picks].sum(axis=1) / n[picks].sum(axis=1))
    verdict = "better" if low > 0.0 else "worse" if high < 0.0 else "not resolved"
    beyond = low > RELEVANT or high < -RELEVANT
    within = low > -RELEVANT and high < RELEVANT
    return {
        "nats_per_event": float(top.sum() / n.sum()),
        "interval_95": [low, high],
        "above_zero": int(np.sum(top > 0.0)),
        "of": int(n.size),
        "verdict": verdict,
        "matters": "yes" if beyond else "no" if within else "open",
    }


def of_world(units: Sequence[Mapping[str, Any]], world: str) -> dict[str, Any]:
    names = FITS[world]
    keys = (*JUDGED, "ln_c", "p")
    every = [u["fits"][n] for u in units for n in names]
    positives = [n for n in ("P1", "P2", "PW") if n in names]
    rivals = [n for n in RIVALS if n in names]
    counted = tuple(k for k in units[0]["missing"] if k != "beta")
    beta = np.array([u["missing"]["beta"] for u in units])
    out: dict[str, Any] = {
        "catalogues": len(units),
        "counts": {k: sum(u["missing"][k] for u in units) for k in counted},
        "beta_from_excess": {
            "mean": float(beta.mean()),
            "standard_error": float(beta.std(ddof=1) / math.sqrt(beta.size)),
        },
        "failed_fits": sum(f["failure"] is not None for f in every),
        "fits": len(every),
        "errors": {n: {k: bias(errors(units, n, k)) for k in keys} for n in names},
        "seconds": {n: _mean(units, n, "processor_seconds") for n in names},
        "passes": {n: _mean(units, n, "evaluations") for n in names},
        "on_the_box": {n: sum(bool(u["fits"][n]["on_the_box"]) for u in units) for n in names},
    }
    out["sounder"] = {m: {r: sounder(units, m, r) for r in rivals if r != m} for m in positives}
    out["gain"] = {
        domain: {
            m: {r: gain(units, m, r, domain) for r in rivals if r != m}
            for m in (*positives, *(r for r in rivals if r != "E0"))
        }
        for domain in ("curve", "positive")
    }
    if "truth" in units[0]["later"]["curve"]:
        out["loss_to_the_truth"] = {n: gain(units, n, "truth") for n in (*rivals, *positives)}
    return out


def _mean(units: Sequence[Mapping[str, Any]], name: str, key: str) -> float:
    return float(np.mean([u["fits"][name][key] for u in units]))


def marks(units: Mapping[str, Sequence[Mapping[str, Any]]]) -> dict[str, Any]:
    """V1, V2, V3 and V5. V4 is a test."""
    seeing = {w: units[w] for w in ("A", "P")}
    lost = {
        w: sum(
            u["missing"]["missed_above_the_last"] + u["missing"]["missed_equal_to_the_last"]
            for u in us
        )
        for w, us in seeing.items()
    }
    v2: dict[str, Any] = {}
    for w, us in seeing.items():
        observed = np.array([u["at_the_truth"]["observed"] for u in us], dtype=np.float64)
        expected = np.array([u["at_the_truth"]["expected"] for u in us])
        ratio = float(expected.sum() / observed.sum())
        spread = (expected - ratio * observed) / observed.mean()
        error = float(spread.std(ddof=1) / math.sqrt(observed.size))
        v2[w] = {
            "expected_over_observed": ratio,
            "z": (ratio - 1.0) / error,
            "against_T": {k: paired(errors(us, "P1 true", k), errors(us, "T", k)) for k in JUDGED},
        }
    v3 = {
        w: {
            m: {k: paired(errors(units[w], m, k), errors(units[w], "N", k)) for k in JUDGED}
            for m in ("P1", "P2")
        }
        for w in ("A0", "P0")
    }
    fits = [f for us in units.values() for u in us for f in u["fits"].values()]
    twice = [
        (u["fits"][n], u["second"][n])
        for us in seeing.values()
        for u in us
        if "second" in u
        for n in TWICE
    ]
    agree = sum(
        a["failure"] is None
        and b["failure"] is None
        and abs(a["score"] - b["score"]) <= SAME_MAXIMUM
        for a, b in twice
    )
    failed = sum(f["failure"] is not None for f in fits)

    def small(part: Mapping[str, Mapping[str, float]]) -> bool:
        return all(abs(v["z"]) < Z for v in part.values())

    return {
        "V1": {"missing": lost, "passed": not any(lost.values())},
        "V2": v2 | {"passed": all(abs(w["z"]) < Z and small(w["against_T"]) for w in v2.values())},
        "V3": v3 | {f"passed {m}": all(small(v3[w][m]) for w in v3) for m in ("P1", "P2")},
        "V5": {
            "failed": failed,
            "fits": len(fits),
            "agree": agree,
            "begun_twice": len(twice),
            "passed": failed <= FAILED * len(fits) and agree >= AGREE * len(twice),
        },
    }


def outcome(worlds: Mapping[str, Mapping[str, Any]]) -> dict[str, str]:
    """The plan's table, for each reading."""

    def is_sounder(mine: str, rival: str) -> bool:
        return all(worlds[w]["sounder"][mine][rival]["verdict"] == "sounder" for w in "AP")

    out = {}
    for mine in ("P1", "P2"):
        no_loss = all(
            worlds[w]["gain"]["curve"][mine]["E1"]["interval_95"][0] > -RELEVANT for w in "AP"
        )
        if is_sounder(mine, "E1") and no_loss:
            out[mine] = "could replace E1"
        elif is_sounder(mine, "E1 low") or is_sounder(mine, "E1 high"):
            out[mine] = "could stand beside E1"
        else:
            out[mine] = "dropped in favour of E1"
    return out


def combine(work: Path) -> dict[str, Any]:
    """The evidence: verdicts, and each catalogue's own numbers so that they can be recounted."""
    units = {
        w: [read(p) for i in range(CATALOGUES) if (p := work / f"{w}-{i:03d}.json").exists()]
        for w in FITS
    }
    worlds = {w: of_world(us, w) for w, us in units.items()}
    hours = sum(u["processor_seconds"] for us in units.values() for u in us) / 3600.0
    keep: Callable[[Mapping[str, Any]], dict[str, Any]] = lambda f: {  # noqa: E731
        k: f[k] for k in ("x", "score", "failure", "on_the_box", "error") if k in f
    }
    return {
        "label": "SYNTHETIC",
        "what": "ADR-0107: a positive fit, by this project's own reading, against E0 and E1",
        "code": code(),
        "processor_hours": round(hours, 2),
        "marks": marks(units),
        "outcome": outcome(worlds),
        "worlds": worlds,
        "catalogues": {
            w: [
                {k: u[k] for k in ("missing", "later", "at_the_truth") if k in u}
                | {"fits": {n: keep(f) for n, f in u["fits"].items()}}
                for u in us
            ]
            for w, us in units.items()
        },
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    verbs = parser.add_subparsers(dest="verb", required=True)
    running, combining = verbs.add_parser("run"), verbs.add_parser("combine")
    for verb in (running, combining):
        verb.add_argument("--work", type=Path, required=True)
    running.add_argument("--at-most", type=int)
    combining.add_argument("--out", type=Path, required=True)
    given = parser.parse_args(argv)
    if given.verb == "run":
        return run(queue(), given.work, given.at_most)
    text = json.dumps(combine(given.work), indent=1, allow_nan=False) + "\n"
    given.out.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

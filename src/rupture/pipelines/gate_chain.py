"""How often the gates of stages S2 to S6 let a true gain through. SYNTHETIC numbers only.

``experiments/_forecaster-stage-2/gate-chain-plan.md`` declared the model, the grid, the seeds and
the marks before this code; the constants repeat it::

    python -m rupture.pipelines.gate_chain worlds --row R41 --worlds 0:500 --work DIR
    python -m rupture.pipelines.gate_chain combine --work DIR --out FILE

It reads no catalogue. A finished batch is not made again, and one made by other code is refused.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy.special import gammaln
from scipy.stats import norm

from rupture.domain.common import sha256_hex
from rupture.scoring.blocks import moving_block_bootstrap
from rupture.scoring.recorded_event.kernels import EtasParameters, omori_cdf

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]
BoolArray = npt.NDArray[np.bool_]

# Declared in the plan before the code. Do not edit after a run.
SEED = 20270201
GAINS = (0.0, 0.005, 0.01, 0.015, 0.02, 0.022, 0.03, 0.04, 0.05, 0.075, 0.1, 0.15, 0.2, 0.3)
STANDARD_ERRORS = (0.0065, 0.013, 0.026)
DRAWS = 400_000
RELEVANT = 0.02
ORACLE_HEAD_START = 16.0 / 15_000.0
A2_STANDARD_ERROR = 0.004
VALIDATION_DAYS, TEST_DAYS, SEQUENCE_DAYS = 3287, 4764, 60
TOLERANCE = 0.02
SPREAD_OF_PRODUCTIVITY = 1.05
MAGNITUDE_RANGE = 6.45
LEARNABLE = 5.0
EVENTS_PER_YEAR, BURN_IN_YEARS = 1768.0, 60.0
WINDOWS = {"D": 97, "V": 109, "T": 158}
WINDOW_DAYS = 30.0
LENGTHS = (1, 2, 3, 5, 8)
RESAMPLES = 1000
SEQUENCE_ABOVE = 2.5
WORLDS = 2000
REGISTER = 2.96
EXCLUDES = 1.96


@dataclass(frozen=True, slots=True)
class Row:
    ratio: float
    branching: float
    beta: float
    log10_c: float
    omega: float
    log10_tau: float

    @property
    def alpha(self) -> float:
        return self.ratio * self.beta


ROWS = {
    "R41": Row(0.41, 0.95, 2.32, -2.52, -0.02, 3.57),
    "R44": Row(0.44, 0.94, 2.33, -2.97, -0.05, 4.03),
    "R46": Row(0.46, 0.93, 2.37, -2.85, -0.06, 3.92),
    "R78": Row(0.78, 0.80, math.log(10.0), -2.52, -0.02, 3.57),
}


# --------------------------------------------------------------------------- the ceiling, § 3.1
def kappa0_of(row: Row) -> float:
    """``kappa0`` that gives the row its branching ratio under a capped Gutenberg-Richter law."""
    u, beta, d = row.beta - row.alpha, row.beta, MAGNITUDE_RANGE
    mean = beta * d if abs(u) < 1e-9 else beta / u * -math.expm1(-u * d)
    return row.branching * -math.expm1(-beta * d) / mean


def log_ratio(n: FloatArray, expected: FloatArray, psi: float) -> FloatArray:
    """``ln NB(n) - ln Poisson(n)``: both of mean ``expected``, the first with gamma scatter."""
    a = 1.0 / psi
    return np.asarray(
        gammaln(a + n)
        - gammaln(a)
        - n * np.log(a + expected)
        - a * np.log1p(expected / a)
        + expected,
        dtype=np.float64,
    )


def expected_gain(expected: float, psi: float) -> float:
    """The mean of :func:`log_ratio` when the scatter is there: nats a parent."""
    a = 1.0 / psi
    top = int(expected * 40.0 * max(psi, 0.3) + 60.0 * math.sqrt(expected + 1.0) + 60.0)
    n = np.arange(top + 1, dtype=np.float64)
    log_p = (
        gammaln(a + n) - gammaln(a) - gammaln(n + 1.0)
        - a * math.log1p(expected / a) + n * (math.log(expected) - math.log(a + expected))
    )  # fmt: skip
    p = np.exp(log_p)
    return float(np.sum(p * log_ratio(n, np.full_like(n, expected), psi)))


class GainTable:
    """:func:`expected_gain` between two expectations, by interpolation in logarithms."""

    def __init__(self, largest: float, psi: float, points: int = 400) -> None:
        self.low = 1e-6
        grid = np.geomspace(self.low, largest * 1.01, points)
        self.x = np.log(grid)
        self.y = np.log(np.array([max(expected_gain(float(v), psi), 1e-300) for v in grid]))

    def __call__(self, expected: FloatArray) -> FloatArray:
        safe = np.maximum(expected, self.low)
        value = np.exp(np.interp(np.log(safe), self.x, self.y))
        return np.asarray(np.where(expected > self.low, value, 0.0), dtype=np.float64)


def ceiling(
    ratio: float, branching: float, *, spread: float = SPREAD_OF_PRODUCTIVITY, beta: float
) -> tuple[float, float, float]:
    """Nats an event: from learnable parents, from every parent; and the learnable share."""
    row = Row(ratio, branching, beta, 0.0, 0.0, 0.0)
    k0, psi = kappa0_of(row), spread**2
    m = (np.arange(1200) + 0.5) * MAGNITUDE_RANGE / 1200
    weight = np.exp(-row.beta * m)
    weight /= weight.sum()
    kappa = k0 * np.exp(row.alpha * m)
    gain = GainTable(float(kappa.max()), psi)(kappa)
    able = kappa >= LEARNABLE
    return (
        float(np.sum((weight * gain)[able])),
        float(np.sum(weight * gain)),
        float(np.sum(weight[able])),
    )


# --------------------------------------------------------------------------- part 1
def consistency_draws(
    rng: np.random.Generator, n: int, *, discordant: float, wins: float
) -> tuple[BoolArray, BoolArray]:
    """Whether S5(e) and § 12's condition (2) are met, in ``n`` repeats of the project.

    On a discordant day one of two models passes a test and the other fails. RP-ETAS-I must not
    pass less often than either comparator, on three tests, over the whole test period and in two
    sequence windows; S5(e) allows two points and has one period.
    """

    def lead(days: int) -> FloatArray:
        """Days RP passes alone minus days the comparator does, ``(repeats, test, comparator)``."""
        out = np.zeros((n, 3, 2))
        shared = rng.binomial(days, discordant / 2.0, (n, 3))
        won = 2 * rng.binomial(shared, wins) - shared
        for k in range(2):
            alone = rng.binomial(days, discordant / 2.0, (n, 3))
            out[:, :, k] = won + 2 * rng.binomial(alone, wins) - alone
        return out

    validation = np.all(lead(VALIDATION_DAYS) >= -TOLERANCE * VALIDATION_DAYS, axis=(1, 2))
    first, second = lead(SEQUENCE_DAYS), lead(SEQUENCE_DAYS)
    whole = lead(TEST_DAYS - 2 * SEQUENCE_DAYS) + first + second
    test = np.all((whole >= 0) & (first >= 0) & (second >= 0), axis=(1, 2))
    return validation, test


def normal_chain(
    rng: np.random.Generator,
    gain: float,
    se: float,
    *,
    discordant: float = 0.01,
    wins: float = 0.5,
    draws: int = DRAWS,
) -> dict[str, float]:
    """The chance of a claim after each step of the plan's first table."""
    d, v, t = gain + se * rng.standard_normal((3, draws))
    passed = {"N0": (d >= se) & (v >= REGISTER * se) & (t >= EXCLUDES * se)}
    oracle = d + ORACLE_HEAD_START >= RELEVANT
    passed["N1"] = passed["N0"] & oracle
    a2 = np.ones(draws, dtype=bool)
    if gain > 0.0:
        mean = gain + A2_STANDARD_ERROR * rng.standard_normal(draws)
        a2 = mean + EXCLUDES * A2_STANDARD_ERROR >= RELEVANT
    passed["N2"] = passed["N1"] & a2
    validation, test = consistency_draws(rng, draws, discordant=discordant, wins=wins)
    passed["N3"] = passed["N2"] & validation & test
    lost = np.maximum(0.0, (0.5 * se * rng.standard_normal((3, 3, draws))).max(axis=1))
    d4, v4, t4 = d - lost[0], v - lost[1], t - lost[2]
    passed["N4"] = (
        (d4 >= se) & (v4 >= REGISTER * se) & (t4 >= EXCLUDES * se)
        & (d4 + ORACLE_HEAD_START >= RELEVANT) & a2 & validation & test
    )  # fmt: skip
    out = {name: float(np.mean(p)) for name, p in passed.items()}
    return out | {
        "part C alone": float(np.mean(oracle)),
        "A2 alone": float(np.mean(a2)),
        "consistency alone": float(np.mean(validation & test)),
    }


def g50(gains: Sequence[float], chance: Sequence[float]) -> float | None:
    """The gain at which the chance first reaches one half; None if it never does."""
    for k in range(1, len(gains)):
        a, b = chance[k - 1], chance[k]
        if a < 0.5 <= b:
            return gains[k - 1] + (0.5 - a) / (b - a) * (gains[k] - gains[k - 1])
    return None


def part_one() -> dict[str, Any]:
    out: dict[str, Any] = {"chain": {}, "consistency": {}}
    for i, se in enumerate(STANDARD_ERRORS):
        cells = [
            normal_chain(np.random.default_rng([SEED, 1, i, j]), g, se) for j, g in enumerate(GAINS)
        ]
        by = {name: [c[name] for c in cells] for name in cells[0]}
        out["chain"][str(se)] = {
            "chance": by,
            "g50": {name: g50(GAINS, by[name]) for name in ("N0", "N1", "N2", "N3", "N4")},
        }
    for i, discordant in enumerate((0.002, 0.01, 0.03)):
        for j, wins in enumerate((0.5, 0.6, 0.75)):
            rng = np.random.default_rng([SEED, 2, i, j])
            v, t = consistency_draws(rng, DRAWS // 4, discordant=discordant, wins=wins)
            out["consistency"][f"discordant {discordant}, wins {wins}"] = {
                "S5(e), two points allowed": float(v.mean()),
                "registration, none allowed": float(t.mean()),
            }
    return out


# --------------------------------------------------------------------------- part 2: the worlds
@dataclass(frozen=True)
class World:
    """Per 30-day window of the three periods in a row."""

    surprise: FloatArray
    """``e_w``: the known-parentage gain minus its expectation, nats."""
    learnable: FloatArray
    """``L_w``: expected direct aftershocks of learnable parents."""
    events: FloatArray
    unit: IntArray
    """The resampling unit each window belongs to when whole sequences are resampled."""


def simulate_world(rng: np.random.Generator, row: Row, table: GainTable) -> World:
    edges = BURN_IN_YEARS * 365.25 + WINDOW_DAYS * np.arange(sum(WINDOWS.values()) + 1)
    end = float(edges[-1])
    k0, psi = kappa0_of(row), SPREAD_OF_PRODUCTIVITY**2
    kernel = EtasParameters(
        log10_mu=0.0, log10_k0=0.0, a=1.0, log10_c=row.log10_c, omega=row.omega,
        log10_tau=row.log10_tau, log10_d=0.0, gamma=0.0, rho=1.0,
    )  # fmt: skip
    grid = np.concatenate(([0.0], np.geomspace(1e-7, end, 8000)))
    cdf = omori_cdf(kernel, grid)
    top = -math.expm1(-row.beta * MAGNITUDE_RANGE)

    n = int(rng.poisson(EVENTS_PER_YEAR / 365.25 * (1.0 - row.branching) * end))
    times = rng.random(n) * end
    all_times: list[FloatArray] = []
    all_sizes: list[FloatArray] = []
    parents: list[FloatArray] = []
    offspring: list[FloatArray] = []
    while times.size:
        size = -np.log1p(-rng.random(times.size) * top) / row.beta
        kappa = k0 * np.exp(row.alpha * size)
        many = rng.poisson(kappa * rng.gamma(1.0 / psi, psi, times.size))
        owner = np.repeat(np.arange(times.size), many)
        draw = rng.random(owner.size)
        inside = draw < cdf[-1]
        owner = owner[inside]
        child = times[owner] + np.interp(draw[inside], cdf, grid)
        kept = child < end
        owner, child = owner[kept], child[kept]
        able = kappa >= LEARNABLE
        place = np.cumsum(able) - 1
        base = sum(p.shape[0] for p in parents)
        parents.append(np.stack((times[able], kappa[able]), axis=1))
        mine = able[owner]
        offspring.append(np.stack((place[owner[mine]] + base, child[mine]), axis=1))
        all_times.append(times)
        all_sizes.append(size)
        times = child
    when, sizes = np.concatenate(all_times), np.concatenate(all_sizes)
    born, kids = np.concatenate(parents), np.concatenate(offspring)

    # Expected and observed direct aftershocks of each learnable parent up to every edge.
    age = np.maximum(edges[None, :] - born[:, 0, None], 0.0)
    expected = born[:, 1, None] * np.interp(age, grid, cdf)
    slot = np.searchsorted(edges, kids[:, 1], side="right")
    width = edges.size + 1
    seen = np.bincount(kids[:, 0].astype(np.int64) * width + slot, minlength=len(born) * width)
    counted = np.cumsum(seen.reshape(len(born), width)[:, :-1], axis=1).astype(np.float64)
    gained = log_ratio(counted, expected, psi) - table(expected)
    return World(
        surprise=np.diff(gained.sum(axis=0)),
        learnable=np.diff(expected.sum(axis=0)),
        events=np.histogram(when, edges)[0].astype(np.float64),
        unit=sequence_units(when, sizes, edges),
    )


def sequence_units(when: FloatArray, sizes: FloatArray, edges: npt.NDArray[Any]) -> IntArray:
    """Windows of one sequence share a unit; so do sequences that touch. Others are alone."""
    windows = edges.size - 1
    big = np.flatnonzero((sizes >= SEQUENCE_ABOVE) & (when >= edges[0]) & (when < edges[-1]))
    held: list[float] = []
    joined = np.zeros(windows, dtype=bool)  # joined to the window before
    for i in big[np.argsort(-sizes[big], kind="stable")].tolist():
        t = float(when[i])
        if any(0.0 <= t - s < WINDOW_DAYS for s in held):
            continue
        held.append(t)
        first = int((t - edges[0]) // WINDOW_DAYS)
        last = min(int((t + WINDOW_DAYS - edges[0]) // WINDOW_DAYS), windows - 1)
        joined[first + 1 : last + 1] = True
    return np.cumsum(~joined) - 1


# --------------------------------------------------------------------------- part 2: the intervals
def block_counts(rng: np.random.Generator, windows: int, length: int, resamples: int) -> FloatArray:
    """How often each window is drawn in each resample of circular blocks."""
    many = math.ceil(windows / length)
    starts = rng.integers(0, windows, (resamples, many))
    picked = (starts[:, :, None] + np.arange(length)).reshape(resamples, -1)[:, :windows] % windows
    flat = picked + windows * np.arange(resamples)[:, None]
    return (
        np.bincount(flat.ravel(), minlength=windows * resamples)
        .reshape(resamples, windows)
        .astype(np.float64)
    )


def unit_counts(rng: np.random.Generator, unit: IntArray, resamples: int) -> FloatArray:
    """The same for whole sequences: units are drawn, each with all its windows."""
    place = np.unique(unit, return_inverse=True)[1]
    units = int(place.max()) + 1
    drawn = rng.multinomial(units, np.full(units, 1.0 / units), size=resamples)
    return np.asarray(drawn[:, place], dtype=np.float64)


def resampled(world: World, part: slice, rng: np.random.Generator) -> list[FloatArray]:
    """For each of the six intervals: per resample, the sums of ``e``, ``L`` and events."""
    columns = np.stack((world.surprise[part], world.learnable[part], world.events[part]), axis=1)
    windows = columns.shape[0]
    counts = [block_counts(rng, windows, length, RESAMPLES) for length in LENGTHS]
    counts.append(unit_counts(rng, world.unit[part], RESAMPLES))
    return [np.einsum("bw,wc->bc", c, columns) for c in counts]


def periods() -> dict[str, slice]:
    d, v, t = WINDOWS["D"], WINDOWS["V"], WINDOWS["T"]
    return {
        "D": slice(0, d),
        "V": slice(d, d + v),
        "T": slice(d + v, d + v + t),
        "VT": slice(d, d + v + t),
    }


@dataclass(frozen=True)
class Estimate:
    """For every noise factor and gain: the estimate, its error, and whether it excludes zero."""

    gain: FloatArray
    error: FloatArray
    excludes: BoolArray


def estimate(
    world: World, part: slice, sums: Sequence[FloatArray], noise: Sequence[float], share: float
) -> Estimate:
    """``share`` is the injected gain over ``g`` in this period: 1 where it is fixed per period."""
    e, able, n = (float(c[part].sum()) for c in (world.surprise, world.learnable, world.events))
    m, g = np.asarray(noise)[:, None], np.asarray(GAINS)[None, :] * share
    ends = []
    for s in sums:
        per = s / s[:, 2, None]
        values = m[None] * per[:, 0, None, None] + g[None] * n / able * per[:, 1, None, None]
        ends.append(np.percentile(values, [2.5, 97.5], axis=0))
    low, high = np.array([a[0] for a in ends]), np.array([a[1] for a in ends])
    return Estimate(
        gain=m * e / n + g,
        error=(high - low).max(axis=0) / (2.0 * EXCLUDES),
        excludes=np.all(low > 0.0, axis=0),
    )


def kish(events: FloatArray) -> float:
    return float(events.sum() ** 2 / np.sum(events**2))


def judge_world(
    world: World, index: tuple[int, int], noise: Sequence[float], typical: float
) -> dict[str, Any]:
    """Every rule on one world, for every noise factor and gain. ``typical`` is the population's
    learnable aftershocks an event."""
    cut = periods()
    rng = np.random.default_rng([SEED, 4, *index])
    sums = {p: resampled(world, s, rng) for p, s in cut.items()}
    out: dict[str, Any] = {}
    for kind in ("fixed", "population"):
        found = {}
        for p, s in cut.items():
            share = 1.0
            if kind == "population":
                share = float(world.learnable[s].sum() / world.events[s].sum()) / typical
            found[p] = estimate(world, s, sums[p], noise, share)
        d, v, t = found["D"], found["V"], found["T"]
        futility = d.gain >= d.error
        oracle = d.gain + ORACLE_HEAD_START >= RELEVANT
        register = v.gain >= REGISTER * v.error
        out[kind] = {
            "S0": futility & register & t.excludes,
            "S0 and Part C": futility & oracle & register & t.excludes,
            "without D-score's rules": register & t.excludes,
            "one read of validation": v.excludes,
            "one read of the test period": t.excludes,
            "one read of both": found["VT"].excludes,
            "D-score excludes zero": d.excludes,
        }
    return out


# --------------------------------------------------------------------------- batches
def code_hash() -> str:
    return sha256_hex(Path(__file__).read_bytes())


def table_for(row: Row) -> GainTable:
    largest = kappa0_of(row) * math.exp(row.alpha * MAGNITUDE_RANGE)
    return GainTable(largest, SPREAD_OF_PRODUCTIVITY**2)


def make_worlds(name: str, first: int, stop: int, work: Path, batch: int = 50) -> None:
    row, number = ROWS[name], list(ROWS).index(name)
    table = table_for(row)
    work.mkdir(parents=True, exist_ok=True)
    for begin in range(first, stop, batch):
        path = work / f"{name}-{begin:05d}.npz"
        if path.exists():
            continue
        began = time.process_time()
        worlds = [
            simulate_world(np.random.default_rng([SEED, 3, number, i]), row, table)
            for i in range(begin, min(begin + batch, stop))
        ]
        held = {k: np.stack([getattr(w, k) for w in worlds]) for k in World.__dataclass_fields__}
        spent = time.process_time() - began
        np.savez_compressed(path, code=np.array(code_hash()), seconds=np.array(spent), **held)  # type: ignore[arg-type]
        print(f"{path.name}: {spent:.0f} s", flush=True)  # noqa: T201


def load_worlds(name: str, work: Path) -> tuple[list[World], float]:
    worlds, seconds = [], 0.0
    for path in sorted(work.glob(f"{name}-*.npz")):
        with np.load(path) as held:
            if str(held["code"]) != code_hash():
                msg = f"{path.name} was made by other code"
                raise RuntimeError(msg)
            seconds += float(held["seconds"])
            columns = [held[k] for k in World.__dataclass_fields__]
            worlds += [World(*(c[i] for c in columns)) for i in range(columns[0].shape[0])]
    return worlds, seconds


def part_two(name: str, work: Path) -> dict[str, Any]:
    worlds, seconds = load_worlds(name, work)
    began, number, cut = time.process_time(), list(ROWS).index(name), periods()
    able = sum(float(w.learnable.sum()) for w in worlds)
    typical = able / sum(float(w.events.sum()) for w in worlds)
    # The validation error at m = 1 and no gain, block length 1, which the three other m scale.
    errors = []
    for i, w in enumerate(worlds):
        counts = block_counts(np.random.default_rng([SEED, 5, number, i]), WINDOWS["V"], 1, 400)
        part = cut["V"]
        ratio = np.einsum("bw,w->b", counts, w.surprise[part])
        ratio /= np.einsum("bw,w->b", counts, w.events[part])
        low, high = np.percentile(ratio, [2.5, 97.5])
        errors.append((high - low) / (2.0 * EXCLUDES))
    own = float(np.median(errors))
    noise = (1.0, *(se / own for se in STANDARD_ERRORS))
    judged = [judge_world(w, (number, i), noise, typical) for i, w in enumerate(worlds)]
    out: dict[str, Any] = {
        "worlds": len(worlds),
        "own_standard_error_median": own,
        "own_standard_error_quartiles": np.percentile(errors, [25, 75]).tolist(),
        "noise_factors": list(noise),
        "median_kish_windows": {
            p: float(np.median([kish(w.events[s]) for w in worlds])) for p, s in cut.items()
        },
        "ceiling": ceiling(ROWS[name].ratio, ROWS[name].branching, beta=ROWS[name].beta)[0],
        "claims": {},
    }
    labels = ("own noise", *(f"SE {se}" for se in STANDARD_ERRORS))
    for kind in ("fixed", "population"):
        out["claims"][kind] = {}
        for rule in judged[0][kind]:
            mean = np.mean([j[kind][rule] for j in judged], axis=0)
            out["claims"][kind][rule] = {
                label: {"chance": mean[k].tolist(), "g50": g50(GAINS, mean[k])}
                for k, label in enumerate(labels)
            }
    out["M3"] = _balanced(worlds)
    out["processor_seconds"] = round(seconds + time.process_time() - began, 1)
    return out


def _balanced(worlds: Sequence[World]) -> dict[str, float]:
    out = {}
    for p in ("D", "V", "T"):
        total = np.array([w.surprise[periods()[p]].sum() for w in worlds])
        out[p] = float(total.mean() / (total.std(ddof=1) / math.sqrt(total.size)))
    return out


# --------------------------------------------------------------------------- part 3 and the marks
def recovered_share_gate() -> dict[str, float]:
    """S2(a): the chance that 20 catalogues average one half, for the best forecaster there is."""
    mean, error, catalogues = 0.34376007470003755, 0.014965062710080693, 60
    spread = error * math.sqrt(catalogues / 20.0)
    return {
        "best_forecaster_from_above": mean,
        "standard_error_on_20": spread,
        "chance_of_one_half": float(norm.sf((0.5 - mean) / spread)),
        "E1_at_true_parameters": -0.03689878525903707,
    }


def ceiling_table() -> dict[str, Any]:
    beta, out = math.log(10.0), {}
    ratios = np.arange(0.30, 1.0001, 0.01)
    for spread in (0.8, SPREAD_OF_PRODUCTIVITY, 1.3):
        for branching in (0.80, 0.90, 0.95):
            values = [ceiling(float(r), branching, spread=spread, beta=beta)[0] for r in ratios]
            above = np.flatnonzero(np.array(values) >= RELEVANT)
            out[f"spread {spread}, branching {branching}"] = {
                "ratio_at_which_it_reaches_0.02": float(ratios[above[0]]) if above.size else None,
                "at_0.41": values[11],
                "at_0.46": values[16],
            }
    return out


# Section 8.3's table: standard error, gain, chance; None where it says "< 0.001".
DESIGN_CHAIN = (
    (0.0065, 0.01, 0.02), (0.0065, 0.02, 0.46), (0.0065, 0.05, 1.0), (0.0065, 0.1, 1.0),
    (0.013, 0.02, 0.02), (0.013, 0.05, 0.78), (0.013, 0.1, 1.0),
    (0.026, 0.01, None), (0.026, 0.05, 0.06), (0.026, 0.1, 0.78),
)  # fmt: skip
# Section 3.1's: ratio, branching, learnable ceiling, beta.
DESIGN_CEILING = (
    (0.41, 0.95, 0.014, 2.32), (0.44, 0.94, 0.019, 2.33), (0.46, 0.93, 0.022, 2.37),
    (0.41, 0.80, 0.009, 2.32), (0.46, 0.80, 0.016, 2.37),
    (0.61, 0.80, 0.050, 2.302585), (0.78, 0.80, 0.12, 2.302585), (0.78, 0.968, 0.15, 2.302585),
    (1.00, 0.80, 0.24, 2.302585),
)  # fmt: skip


def marks(one: Mapping[str, Any], two: Mapping[str, Any], work: Path) -> dict[str, Any]:
    m1: list[dict[str, Any]] = []
    for se, gain, want in DESIGN_CHAIN:
        got = one["chain"][str(se)]["chance"]["N0"][GAINS.index(gain)]
        ok = got < 0.0015 if want is None else abs(got - want) <= 0.01
        m1.append({"se": se, "gain": gain, "design": want, "got": got, "passed": bool(ok)})
    m2: list[dict[str, Any]] = []
    for ratio, branching, want, beta in DESIGN_CEILING:
        value = ceiling(ratio, branching, beta=beta)[0]
        limit = 0.002 if want < 0.1 else 0.01
        m2.append({"ratio": ratio, "branching": branching, "design": want, "got": value,
                   "passed": bool(abs(value - want) <= limit)})  # fmt: skip
    m3 = {name: r["M3"] for name, r in two.items()}
    m4 = [_same_intervals(w, i) for i, w in enumerate(load_worlds("R41", work)[0][:5])]
    m5 = max(0.5 / math.sqrt(r["worlds"]) for r in two.values())
    return {
        "M1": {"passed": all(r["passed"] for r in m1), "rows": m1},
        "M2": {"passed": all(r["passed"] for r in m2), "rows": m2},
        "M3": {"passed": all(abs(z) < 3.5 for r in m3.values() for z in r.values()), "z": m3},
        "M4": {"passed": all(max(d) <= 0.05 for d in m4), "ends_apart_over_width": m4},
        "M5": {"passed": m5 <= 0.0115, "largest_standard_error": m5},
    }


def _same_intervals(world: World, index: int) -> list[float]:
    """The largest distance between the ends of the fast and the package's interval."""
    part = periods()["V"]
    e, n = world.surprise[part], world.events[part]
    windows: list[dict[str, Any]] = [
        {"issue_time": i, "pooling": {
            "log_rates": [0.0] * int(b), "benchmark_log_rates": [0.0] * int(b),
            "n_forecast": -float(a), "benchmark_n_forecast": 0.0}}
        for i, (a, b) in enumerate(zip(e, n, strict=True))
    ]  # fmt: skip
    out = []
    for length in (1, 8):
        rng = np.random.default_rng([SEED, 6, index, length])
        counts = block_counts(rng, n.size, length, 20_000)
        ours = np.percentile((counts * e).sum(axis=1) / (counts * n).sum(axis=1), [2.5, 97.5])
        theirs = moving_block_bootstrap(
            windows, block_length=length, n_resamples=20_000,
            rng=np.random.default_rng([SEED, 7, index, length]),
        )  # fmt: skip
        gaps = (abs(ours[0] - theirs.lower), abs(ours[1] - theirs.upper))
        out.append(float(max(gaps) / theirs.width))
    return out


def combine(work: Path) -> dict[str, Any]:
    one = part_one()
    two = {name: part_two(name, work) for name in ROWS if load_worlds(name, work)[0]}
    main = one["chain"]["0.013"]["chance"]["consistency alone"][1]
    a2 = {g: one["chain"]["0.013"]["chance"]["A2 alone"][k] for k, g in enumerate(GAINS)}
    for found in two.values():
        for kind in found["claims"].values():
            kind["S0, Part C, A2 and consistency"] = {}
            for label, cell in kind["S0 and Part C"].items():
                chance = [c * a2[g] * main for c, g in zip(cell["chance"], GAINS, strict=True)]
                kind["S0, Part C, A2 and consistency"][label] = {
                    "chance": chance,
                    "g50": g50(GAINS, chance),
                }
    three: dict[str, dict[str, Any]] = {
        "S2(a)": recovered_share_gate(),
        "S2(b)": {
            "published rows": {n: ceiling(r.ratio, r.branching, beta=r.beta)[0]
                               for n, r in ROWS.items()},
            "table": ceiling_table(),
        },
        "S2(c)": {
            n: {label: {"ceiling": r["ceiling"], "g50": cell["g50"],
                        "passes": cell["g50"] is not None and r["ceiling"] >= cell["g50"]}
                for label, cell in r["claims"]["fixed"]["S0, Part C, A2 and consistency"].items()}
            for n, r in two.items()
        },
    }  # fmt: skip
    at = GAINS.index(0.022)
    chance = one["chain"]["0.013"]["chance"]["N4"][at]
    stopped = three["S2(a)"]["chance_of_one_half"]
    return {
        "label": "SYNTHETIC numbers and published values; no catalogue row was read",
        "plan": "experiments/_forecaster-stage-2/gate-chain-plan.md",
        "seed": SEED,
        "code_sha256": code_hash(),
        "gains": list(GAINS),
        "part_1": one,
        "part_2": two,
        "part_3": three,
        "marks": marks(one, two, work),
        "verdict": {
            "chance_at_0.022_last_step_of_part_1_at_SE_0.013": chance,
            "chance_of_passing_S2(a)": stopped,
            "could_seldom_succeed_as_written": bool(chance < 0.5 or stopped < 0.5),
        },
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0] if __doc__ else "")
    sub = parser.add_subparsers(dest="verb", required=True)
    run = sub.add_parser("worlds")
    run.add_argument("--row", choices=list(ROWS), required=True)
    run.add_argument("--worlds", default=f"0:{WORLDS}")
    run.add_argument("--work", type=Path, required=True)
    join = sub.add_parser("combine")
    join.add_argument("--work", type=Path, required=True)
    join.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.verb == "worlds":
        first, stop = (int(v) for v in args.worlds.split(":"))
        make_worlds(args.row, first, stop, args.work)
        return 0
    args.out.write_text(json.dumps(combine(args.work), indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

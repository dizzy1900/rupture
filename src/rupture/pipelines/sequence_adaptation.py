"""Can whole sequences show that an ETAS-I that adapts beats one that does not? SYNTHETIC only.

``experiments/_forecaster-redesign/plan.md`` declared the models, worlds, seeds, rules and marks
before this code; the constants repeat it::

    python -m rupture.pipelines.sequence_adaptation run --work DIR --seconds 540
    python -m rupture.pipelines.sequence_adaptation marks --work DIR
    python -m rupture.pipelines.sequence_adaptation combine --work DIR --out FILE

``run`` exits 3 while batches remain. It reads no catalogue. A finished batch is not made again, and
one made by other code is refused. Magnitudes are written ``m``: units above ``m_ref``.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from rupture.domain.common import sha256_hex
from rupture.pipelines.gate_chain import ROWS, Row
from rupture.scoring.recorded_event.kernels import EtasParameters, omori_cdf, omori_density

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]

# Declared in the plan before the code. Do not edit after a run.
SEED = 20270301
M_REF, M_TOP = 2.5, 5.5
STATE_FROM, SCORE_FROM, END = 0.01, 0.04, 30.0
AGES = (1.0, 7.0)
BACKGROUND = 0.2
FIT_ONE, TRAINING, VALIDATION, TEST = 47, 89, 24, 35
LARGE_IN_TRAINING, LARGE_IN_VALIDATION = 18, 2
SEQUENCES = TRAINING + VALIDATION + TEST
READS = {
    "S42": slice(FIT_ONE, TRAINING),
    "V24": slice(TRAINING, TRAINING + VALIDATION),
    "X35": slice(TRAINING + VALIDATION, SEQUENCES),
    "VX59": slice(TRAINING, SEQUENCES),
}
SCALES = (0.8, 0.9, 1.0, 1.1, 1.25)
PSIS = (0.0, 0.01, 0.03, 0.1, 0.3, 1.0)
FACTORS = (0.2, 5.0)
SIGMAS = (0.1, 0.2, 0.35, 0.5, 0.8)
SPREAD = 1.05
CLAIM = math.log(40.0)
CLIP = 2.0
STAKES = tuple(round(0.1 * k, 1) for k in range(1, 10))
BATCH = 50
LIMIT = 35
LEVEL_WORLDS = ("N0", "N1", "N3")
MOST_EVENTS = 20_000

COMBOS = np.array([(c, psi) for psi in PSIS for c in SCALES], dtype=np.float64)


@dataclass(frozen=True, slots=True)
class World:
    """How the truth differs from the model both arms start from."""

    name: str
    kappa: float = 1.0
    wrong_shape: bool = False
    sigma: float = 0.0
    turns: float = 0.0
    """Share of sequences whose factor turns over at day 1."""
    curve_shift: float = 0.0
    spread: float = 0.0
    programmes: int = 400


WORLDS = {
    w.name: w
    for w in (
        World("N0", programmes=1000),
        World("N1", kappa=0.8, programmes=1000),
        World("N2", wrong_shape=True),
        World("N3", sigma=0.5, turns=1.0, programmes=1000),
        World("N4", sigma=0.5, turns=0.5),
        World("N5", curve_shift=0.3),
        World("P", spread=SPREAD),
        *(World(f"S{s}", sigma=s) for s in SIGMAS),
    )
}
RUNS = [
    *((row, "P") for row in ROWS),
    *((row, w) for row in ("R44", "R78") for w in WORLDS if w != "P"),
]


# --------------------------------------------------------------------------- the law
class Law:
    """A row's magnitude, productivity and Omori laws under the maximum magnitude."""

    def __init__(self, row: Row) -> None:
        self.row, self.beta, self.alpha = row, row.beta, row.alpha
        u = self.beta - self.alpha
        self.top = -math.expm1(-self.beta * M_TOP)
        self.kappa0 = row.branching * self.top * u / (self.beta * -math.expm1(-u * M_TOP))
        self.kernel = EtasParameters(
            log10_mu=0.0, log10_k0=0.0, a=1.0, log10_c=row.log10_c, omega=row.omega,
            log10_tau=row.log10_tau, log10_d=0.0, gamma=0.0, rho=1.0,
        )  # fmt: skip
        self.wrong = self.kernel.replaced(
            log10_c=row.log10_c + math.log10(5.0), omega=row.omega + 0.1
        )
        self.age = np.concatenate(([0.0], np.geomspace(1e-7, 1.01 * END, 6000)))
        self.mass = omori_cdf(self.kernel, self.age)
        self.wrong_mass = omori_cdf(self.wrong, self.age)

    def kappa(self, m: FloatArray) -> FloatArray:
        return np.asarray(self.kappa0 * np.exp(self.alpha * m), dtype=np.float64)

    def sizes(
        self, rng: np.random.Generator, n: int, low: float = 0.0, high: float = M_TOP
    ) -> FloatArray:
        a, b = math.exp(-self.beta * low), math.exp(-self.beta * high)
        return np.asarray(-np.log(a - rng.random(n) * (a - b)) / self.beta, dtype=np.float64)

    def recorded_share(self, level: FloatArray) -> FloatArray:
        end = math.exp(-self.beta * M_TOP)
        return np.asarray((np.exp(-self.beta * level) - end) / self.top, dtype=np.float64)

    def source_weight(self, level: FloatArray) -> FloatArray:
        u = self.beta - self.alpha
        end = math.exp(-u * M_TOP)
        return np.asarray((1.0 - end) / (np.exp(-u * level) - end), dtype=np.float64)


def curve(main: npt.ArrayLike, age: npt.ArrayLike, shift: float = 0.0) -> FloatArray:
    """The declared completeness after a mainshock of size ``main``, above ``m_ref``."""
    with np.errstate(divide="ignore"):
        raw = np.asarray(main) - 4.5 - 0.75 * np.log10(np.maximum(np.asarray(age), 1e-12)) + shift
    return np.asarray(np.clip(raw, 0.0, M_TOP - 1e-6), dtype=np.float64)


# --------------------------------------------------------------------------- the truth
@dataclass(frozen=True)
class Draw:
    """Many sequences: every event, by sequence and time. The mainshock is at 0."""

    main: FloatArray
    owner: IntArray
    when: FloatArray
    size: FloatArray
    cut_short: int


def mainshocks(rng: np.random.Generator, law: Law, programmes: int) -> FloatArray:
    """``(programmes, 148)`` sizes, with the published counts at M 6 and above."""
    out = np.empty((programmes, SEQUENCES))
    for k in range(programmes):
        first = np.concatenate((
            law.sizes(rng, LARGE_IN_TRAINING, 3.5),
            law.sizes(rng, TRAINING - LARGE_IN_TRAINING, 2.5, 3.5),
        ))  # fmt: skip
        second = np.concatenate((
            law.sizes(rng, LARGE_IN_VALIDATION, 3.5),
            law.sizes(rng, VALIDATION - LARGE_IN_VALIDATION, 2.5, 3.5),
        ))  # fmt: skip
        out[k] = np.concatenate((rng.permutation(first), second, law.sizes(rng, TEST, 2.5)))
    return out


def draw_sequences(rng: np.random.Generator, law: Law, world: World, main: FloatArray) -> Draw:
    n = main.size
    limit = 0.98 / law.row.branching
    s = np.ones(n)
    if world.sigma > 0.0:
        s = np.exp(rng.normal(-0.5 * world.sigma**2, world.sigma, n))
        s = np.clip(s, 0.25, limit)
    turns = rng.random(n) < world.turns
    late = np.where(turns, np.clip(1.0 / s, 0.25, limit), s)
    most = np.maximum(s, late)
    mass = law.wrong_mass if world.wrong_shape else law.mass
    scatter = math.sqrt(math.log1p(world.spread**2))

    others = rng.poisson(BACKGROUND * END, n)
    owner = np.concatenate((np.arange(n), np.repeat(np.arange(n), others)))
    when = np.concatenate((np.zeros(n), rng.random(int(others.sum())) * END))
    size = np.concatenate((main, law.sizes(rng, int(others.sum()))))
    parts = [(owner, when, size)]
    total = np.bincount(owner, minlength=n)
    stopped = np.zeros(n, dtype=bool)
    while owner.size:
        mean = world.kappa * law.kappa(size) * most[owner] * mass[-1]
        if scatter > 0.0:
            mean = mean * np.exp(rng.normal(-0.5 * scatter**2, scatter, owner.size))
        parent = np.repeat(np.arange(owner.size), rng.poisson(mean))
        born = when[parent] + np.interp(rng.random(parent.size) * mass[-1], mass, law.age)
        mine = owner[parent]
        factor = np.where(born < AGES[0], s[mine], late[mine])
        keep = (born < END) & (rng.random(parent.size) * most[mine] < factor)
        owner, when = mine[keep], born[keep]
        total += np.bincount(owner, minlength=n)
        stopped |= total > MOST_EVENTS
        live = ~stopped[owner]
        owner, when = owner[live], when[live]
        size = law.sizes(rng, owner.size)
        parts.append((owner, when, size))
    owner, when, size = (np.concatenate([p[k] for p in parts]) for k in range(3))
    order = np.lexsort((when, owner))
    return Draw(main, owner[order], when[order], size[order], int(stopped.sum()))


# --------------------------------------------------------------------------- what the models see
@dataclass(frozen=True)
class Steps:
    """One sequence as the models see it: a list of instants, each a recorded event or an edge."""

    exposure: FloatArray
    """Recordable triggered events the unscaled law expects since the instant before."""
    rate: FloatArray
    """The unscaled triggered rate at a recorded event; NaN at an edge."""
    age: IntArray
    """Which of the three factors holds in the interval that ends here, and at the event."""
    scored: npt.NDArray[np.bool_]
    ground: float
    """Recordable independent events expected in the scored window."""


def steps_of(
    law: Law, main: float, when: FloatArray, size: FloatArray, *, shift: float = 0.0,
    everything: bool = False,
) -> Steps:  # fmt: skip
    """The recorded events of one sequence, and the base law's rate and integral along them."""
    if everything:
        seen = np.ones(when.size, dtype=bool)
        level = np.zeros(when.size)
    else:
        level = curve(main, when)
        seen = size >= curve(main, when, shift)
    seen[0], level[0] = True, 0.0
    t, strength = when[seen], law.kappa(size[seen]) * law.source_weight(level[seen])
    targets = t[t >= STATE_FROM]
    edges = np.array([SCORE_FROM, *AGES, END])
    at = np.concatenate((targets, edges))
    is_target = np.concatenate((np.ones(targets.size, bool), np.zeros(edges.size, bool)))
    order = np.argsort(at, kind="stable")
    at, is_target = at[order], is_target[order]

    fall = 10.0 ** ((main - 4.5) / 0.75)
    fine = np.empty(0)
    if not everything and fall > STATE_FROM:
        fine = np.geomspace(STATE_FROM, min(fall, END), 160)
    nodes = np.unique(np.concatenate(([STATE_FROM], at, fine)))
    grown = np.zeros(nodes.size)
    rate = np.full(at.size, np.nan)
    where = np.flatnonzero(is_target)
    for a in range(0, t.size, 1024):  # sources in blocks, to bound memory
        src, k = t[a : a + 1024], strength[a : a + 1024]
        for b in range(0, nodes.size, 4096):
            gap = np.maximum(nodes[b : b + 4096, None] - src[None, :], 0.0)
            grown[b : b + 4096] += np.interp(gap, law.age, law.mass) @ k
        for b in range(0, where.size, 4096):
            rows = where[b : b + 4096]
            gap = at[rows, None] - src[None, :]
            value = np.where(gap > 0.0, omori_density(law.kernel, np.where(gap > 0, gap, 1.0)), 0.0)
            part = value @ k
            rate[rows] = np.where(np.isnan(rate[rows]), 0.0, rate[rows]) + part
    middle = np.sqrt(nodes[1:] * nodes[:-1])
    share = np.ones(middle.size) if everything else law.recorded_share(curve(main, middle))
    spent = np.concatenate(([0.0], np.cumsum(share * np.diff(grown))))
    upto = spent[np.searchsorted(nodes, at)]
    late = middle > SCORE_FROM
    return Steps(
        exposure=np.diff(upto, prepend=0.0),
        rate=rate,
        age=np.searchsorted(np.array(AGES), at, side="left").astype(np.int64),
        scored=at > SCORE_FROM,
        ground=BACKGROUND * float(np.sum((share * np.diff(nodes))[late])),
    )


def all_steps(law: Law, draw: Draw, world: World, *, everything: bool = False) -> list[Steps]:
    edge = np.searchsorted(draw.owner, np.arange(draw.main.size + 1))
    return [
        steps_of(
            law, float(draw.main[k]), draw.when[edge[k] : edge[k + 1]],
            draw.size[edge[k] : edge[k + 1]], shift=world.curve_shift, everything=everything,
        )
        for k in range(draw.main.size)
    ]  # fmt: skip


# --------------------------------------------------------------------------- the two arms
def fit_factors(steps: Sequence[Steps]) -> FloatArray:
    """B's three factors: each maximises ``sum ln(mu + f R) - f E`` over its ages."""
    rate = np.concatenate([s.rate for s in steps])
    age = np.concatenate([s.age for s in steps])
    scored = np.concatenate([s.scored for s in steps])
    exposure = np.concatenate([s.exposure for s in steps])
    out = np.ones(3)
    for k in range(3):
        mine = scored & (age == k)
        r, e = rate[mine & ~np.isnan(rate)], float(exposure[mine].sum())
        low, high = FACTORS
        for _ in range(50):
            f = 0.5 * (low + high)
            if float(np.sum(r / (BACKGROUND + f * r))) > e:
                low = f
            else:
                high = f
        out[k] = 0.5 * (low + high)
    return out


def gains(steps: Sequence[Steps], factors: FloatArray, combos: FloatArray = COMBOS) -> FloatArray:
    """``D_s`` for every sequence and every ``(c, psi)``. ``factors`` has a row per sequence."""
    length = np.array([s.rate.size for s in steps])
    order = np.argsort(length)
    out = np.empty((len(steps), combos.shape[0]))
    c, psi = combos[:, 0][None, :], combos[:, 1][None, :]
    safe = np.where(psi > 0.0, psi, 1.0)
    for a in range(0, order.size, 512):
        some = order[a : a + 512]
        width = int(length[some[-1]])
        e, r = np.zeros((some.size, width)), np.full((some.size, width), np.nan)
        age, on = np.zeros((some.size, width), dtype=np.int64), np.zeros((some.size, width))
        for i, k in enumerate(some.tolist()):
            n = length[k]
            e[i, :n], r[i, :n] = steps[k].exposure, steps[k].rate
            age[i, :n], on[i, :n] = steps[k].age, steps[k].scored
        f = np.take_along_axis(factors[some], age, axis=1)
        total = np.zeros((some.size, combos.shape[0]))
        seen, hoped = np.zeros_like(total), np.zeros_like(total)
        shortest = 0
        for j in range(width):
            while length[some[shortest]] <= j:
                shortest += 1
            now = slice(shortest, None)
            base = (f[now, j] * e[now, j])[:, None]
            step = c * base
            below = 1.0 + psi * hoped[now]
            above = 1.0 + psi * seen[now]
            spent = np.where(psi > 0.0, above * np.log1p(psi * step / below) / safe, step)
            hoped[now] += step
            score = -(spent - base)
            isnt = np.isnan(r[now, j])
            triggered = np.where(isnt, 0.0, f[now, j] * r[now, j])[:, None]
            part = above / (1.0 + psi * hoped[now]) * c * triggered
            score = score + np.log((BACKGROUND + part) / (BACKGROUND + triggered))
            seen[now] += part / (BACKGROUND + part)
            total[now] += on[now, j][:, None] * score
        out[some] = total
    return out


# --------------------------------------------------------------------------- the rules
def wealth(votes: FloatArray) -> float:
    """SEQ-BET's wealth after the votes ``D_s``."""
    v = np.clip(votes, -CLIP, CLIP) / CLIP
    return float(np.mean([np.exp(np.sum(np.log1p(stake * v))) for stake in STAKES]))


def judge(d: FloatArray) -> dict[str, bool]:
    total = float(d.sum())
    return {
        "L1": total >= CLAIM,
        "L2": total >= CLAIM and total - float(d.max()) >= CLAIM,
        "SEQ-BET": wealth(d) >= 40.0,
    }


# --------------------------------------------------------------------------- batches
def code_hash() -> str:
    return sha256_hex(Path(__file__).read_bytes())


def make_batch(row: str, world: str, batch: int) -> dict[str, npt.NDArray[Any]]:
    law, truth = Law(ROWS[row]), WORLDS[world]
    rng = np.random.default_rng([SEED, list(ROWS).index(row), list(WORLDS).index(world), batch])
    main = mainshocks(rng, law, BATCH)
    draw = draw_sequences(rng, law, truth, main.ravel())
    steps = all_steps(law, draw, truth)
    rows = np.arange(BATCH * SEQUENCES).reshape(BATCH, SEQUENCES)
    first = np.empty((BATCH, 3))
    second = np.empty((BATCH, 3))
    for k in range(BATCH):
        first[k] = fit_factors([steps[i] for i in rows[k, :FIT_ONE]])
        second[k] = fit_factors([steps[i] for i in rows[k, :TRAINING]])
    early = rows[:, :TRAINING].ravel()
    one = gains([steps[i] for i in early], np.repeat(first, TRAINING, axis=0))
    one = one.reshape(BATCH, TRAINING, -1)
    two = gains(steps, np.repeat(second, SEQUENCES, axis=0)).reshape(BATCH, SEQUENCES, -1)
    chosen_one = one[:, :FIT_ONE].sum(axis=1).argmax(axis=1)
    chosen_two = two[:, :TRAINING].sum(axis=1).argmax(axis=1)
    each = np.arange(BATCH)
    d = np.concatenate(
        (one[each, FIT_ONE:, :][each, :, chosen_one], two[each, TRAINING:, :][each, :, chosen_two]),
        axis=1,
    )
    targets = np.array([int(np.sum(s.scored & ~np.isnan(s.rate))) for s in steps])
    return {
        "gain": d.astype(np.float32),
        "targets": targets.reshape(BATCH, SEQUENCES)[:, FIT_ONE:].astype(np.int32),
        "main": main[:, FIT_ONE:].astype(np.float32),
        "combo": np.stack((chosen_one, chosen_two), axis=1).astype(np.int8),
        "factors": np.stack((first, second), axis=1).astype(np.float32),
        "cut_short": np.array(draw.cut_short),
    }


def pending(work: Path) -> Iterator[tuple[str, str, int, Path]]:
    for row, world in RUNS:
        for batch in range(WORLDS[world].programmes // BATCH):
            path = work / f"{row}-{world}-{batch:02d}.npz"
            if not path.exists():
                yield row, world, batch, path


def run(work: Path, seconds: float, most: int) -> int:
    work.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    for done, (row, world, batch, path) in enumerate(pending(work)):
        if done >= most or time.monotonic() - start > seconds:
            return 3
        clock = time.process_time()
        made = make_batch(row, world, batch)
        spent = time.process_time() - clock
        temporary = path.with_suffix(".tmp.npz")
        np.savez_compressed(temporary, code=code_hash(), seconds=spent, **made)  # type: ignore[arg-type]
        temporary.rename(path)
        print(f"{path.name} {spent:.1f} s", flush=True)  # noqa: T201
    return 0


def load(work: Path, row: str, world: str) -> dict[str, npt.NDArray[Any]]:
    parts = []
    for batch in range(WORLDS[world].programmes // BATCH):
        with np.load(work / f"{row}-{world}-{batch:02d}.npz") as held:
            if str(held["code"]) != code_hash():
                msg = f"{row}-{world}-{batch:02d} was made by other code"
                raise ValueError(msg)
            parts.append({k: held[k] for k in held.files if k != "code"})
    joined = {k: np.concatenate([np.atleast_1d(p[k]) for p in parts]) for k in parts[0]}
    return joined


def summarise(held: Mapping[str, npt.NDArray[Any]]) -> dict[str, Any]:
    gain = held["gain"].astype(np.float64)
    n = gain.shape[0]
    out: dict[str, Any] = {
        "programmes": n,
        "seconds": round(float(held["seconds"].sum()), 1),
        "cut_short": int(held["cut_short"].sum()),
        "psi_chosen": {
            fit: {str(p): int(np.sum(COMBOS[held["combo"][:, k], 1] == p)) for p in PSIS}
            for k, fit in enumerate(("47", "89"))
        },
        "median_factors": np.median(held["factors"][:, 1], axis=0).round(3).tolist(),
        "reads": {},
    }
    for name, part in READS.items():
        here = slice(part.start - FIT_ONE, part.stop - FIT_ONE)
        d, targets = gain[:, here], held["targets"][:, here]
        judged = [judge(x) for x in d]
        total = d.sum(axis=1)
        out["reads"][name] = {
            "claims": {rule: sum(j[rule] for j in judged) for rule in judged[0]},
            "mean_gain_per_sequence": float(d.mean()),
            "its_standard_error": float(total.std(ddof=1) / math.sqrt(n) / d.shape[1]),
            "mean_gain_per_event": float(d.sum() / targets.sum()),
            "median_total": float(np.median(total)),
            "total_quantiles": np.quantile(total, [0.025, 0.1, 0.5, 0.9, 0.975]).round(3).tolist(),
            "mean_targets": float(targets.sum(axis=1).mean()),
            "median_share_of_largest": float(np.median(targets.max(axis=1) / targets.sum(axis=1))),
        }
    return out


# --------------------------------------------------------------------------- marks
def slow_gain(  # noqa: PLR0917 - a sequence, then the arms
    law: Law, main: float, when: FloatArray, size: FloatArray, factors: FloatArray, c: float,
    psi: float,
) -> float:  # fmt: skip
    """``D_s`` again, one number at a time, the compensator by Gauss-Legendre in ``ln t``."""
    row = law.row
    norm = float(omori_density(law.kernel, np.array([1.0]))[0])
    tau, cc = 10.0**row.log10_tau, 10.0**row.log10_c
    norm /= math.exp(-1.0 / tau) * (1.0 + cc) ** (-1.0 - row.omega)

    def level(t: float) -> float:
        return min(max(main - 4.5 - 0.75 * math.log10(t), 0.0), M_TOP - 1e-6) if t > 0 else 0.0

    src = []
    for t, m in zip(when.tolist(), size.tolist(), strict=True):
        if t == 0.0 or m >= level(t):
            u, missed = law.beta - law.alpha, level(t)
            end = math.exp(-u * M_TOP)
            w = (1.0 - end) / (math.exp(-u * missed) - end)
            src.append((t, w * law.kappa0 * math.exp(law.alpha * m)))

    def rate(t: float) -> float:
        return math.fsum(
            k * norm * math.exp(-(t - s) / tau) * (t - s + cc) ** (-1.0 - row.omega)
            for s, k in src
            if s < t
        )

    def share(t: float) -> float:
        end = math.exp(-law.beta * M_TOP)
        return (math.exp(-law.beta * level(t)) - end) / (1.0 - end)

    def factor(t: float) -> float:
        return float(factors[0] if t <= 1.0 else factors[1] if t <= 7.0 else factors[2])

    fall = 10.0 ** ((main - 4.5) / 0.75)
    times = [t for t, _ in src if t >= STATE_FROM]
    extra = [t for t in (SCORE_FROM, *AGES, fall) if STATE_FROM < t < END]
    cuts = sorted({STATE_FROM, END, *times, *extra})
    nodes, weights = np.polynomial.legendre.leggauss(12)
    seen = hoped = total = 0.0
    targets = set(times)
    for a, b in pairwise(cuts):
        if a in targets:
            t = factor(a) * rate(a)
            part = (1.0 + psi * seen) / (1.0 + psi * hoped) * c * t
            if a > SCORE_FROM:
                total += math.log((BACKGROUND + part) / (BACKGROUND + t))
            seen += part / (BACKGROUND + part)
        # ln(t - a + c) spreads the nodes over the spike after a source at a
        lo, hi = math.log(cc), math.log(b - a + cc)
        for p in range(4):
            y0, y1 = lo + (hi - lo) * p / 4, lo + (hi - lo) * (p + 1) / 4
            y = 0.5 * (y0 + y1) + 0.5 * (y1 - y0) * nodes
            points = a + np.exp(y) - cc
            held = 0.0
            for t, z, w in zip(points.tolist(), y.tolist(), weights.tolist(), strict=True):
                held += w * 0.5 * (y1 - y0) * math.exp(z) * share(t) * rate(max(t, a + 1e-15))
            base = factor(b) * held
            step = c * base
            grown = (
                (1.0 + psi * seen) * math.log1p(psi * step / (1.0 + psi * hoped)) / psi
                if psi > 0
                else step
            )
            hoped += step
            if a >= SCORE_FROM:
                total -= grown - base
    return total


def marks() -> dict[str, Any]:
    law = Law(ROWS["R44"])
    rng = np.random.default_rng([SEED, 99, 1])
    main = law.sizes(rng, 20_000, 2.5)
    steps = all_steps(
        law, draw_sequences(rng, law, WORLDS["N0"], main), WORLDS["N0"], everything=True
    )
    seen = np.array([np.sum(s.scored & ~np.isnan(s.rate)) for s in steps], dtype=np.float64)
    hoped = np.array([s.ground + s.exposure[s.scored].sum() for s in steps])
    miss = seen - hoped
    k1 = miss.sum() / math.sqrt(miss.size * miss.var(ddof=1))
    ones = np.ones((len(steps), 3))
    d = gains(steps, ones, np.array([[1.0, 0.1], [1.0, 0.0]]))
    e = np.exp(d[:, 0])
    k2 = (e.mean() - 1.0) / (e.std(ddof=1) / math.sqrt(e.size))

    rng = np.random.default_rng([SEED, 99, 2])
    main = np.concatenate((law.sizes(rng, 12, 2.5), law.sizes(rng, 8, 3.5)))
    draw = draw_sequences(rng, law, WORLDS["P"], main)
    factors = np.array([0.9, 1.1, 1.3])
    fast = gains(
        all_steps(law, draw, WORLDS["P"]), np.tile(factors, (20, 1)), np.array([[1.1, 0.3]])
    )[:, 0]
    edge = np.searchsorted(draw.owner, np.arange(21))
    slow = [
        slow_gain(
            law, float(main[k]), draw.when[edge[k] : edge[k + 1]], draw.size[edge[k] : edge[k + 1]],
            factors, 1.1, 0.3,
        )
        for k in range(20)
    ]  # fmt: skip
    worst = float(np.max(np.abs(fast - np.array(slow))))
    return {
        "K1": {
            "ratio": float(seen.sum() / hoped.sum()),
            "z": float(k1),
            "passed": bool(abs(k1) <= 3.0),
        },
        "K2": {"mean": float(e.mean()), "z": float(k2), "passed": bool(abs(k2) <= 4.0)},
        "K3": {"largest": float(np.abs(d[:, 1]).max()), "passed": bool(np.all(d[:, 1] == 0.0))},
        "K4": {"largest": worst, "gains": fast.round(4).tolist(), "passed": worst <= 1e-4},
    }


def crossing(x: Sequence[float], chance: Sequence[float], level: float = 0.8) -> float | None:
    """Where ``chance`` first reaches ``level``, by a straight line between neighbours."""
    for (x0, y0), (x1, y1) in zip(
        zip(x[:-1], chance[:-1], strict=True), zip(x[1:], chance[1:], strict=True), strict=True
    ):
        if y0 < level <= y1:
            return float(x0 + (x1 - x0) * (level - y0) / (y1 - y0))
    return None


def combine(work: Path) -> dict[str, Any]:
    out: dict[str, Any] = {
        "synthetic": True, "code": code_hash(), "marks": marks(), "worlds": {},
        "plan": sha256_hex(Path("experiments/_forecaster-redesign/plan.md").read_bytes()),
    }  # fmt: skip
    for row, world in RUNS:
        out["worlds"].setdefault(row, {})[world] = summarise(load(work, row, world))
    rules = ("L1", "L2", "SEQ-BET")
    worst = {
        rule: max(
            out["worlds"][row][w]["reads"][read]["claims"][rule]
            for row in ("R44", "R78") for w in LEVEL_WORLDS for read in READS
        )
        for rule in rules
    }  # fmt: skip
    out["level"] = {
        r: {"most_claims": n, "limit": LIMIT, "passed": n <= LIMIT} for r, n in worst.items()
    }
    out["power_P"] = {
        rule: {
            read: {
                row: out["worlds"][row]["P"]["reads"][read]["claims"][rule] / 400 for row in ROWS
            }
            for read in READS
        }
        for rule in rules
    }
    out["smallest"] = {}
    for row in ("R44", "R78"):
        for rule in rules:
            for read in READS:
                line = [
                    out["worlds"][row][w]["reads"][read] for w in ("N0", *(f"S{s}" for s in SIGMAS))
                ]
                n = [1000, *([400] * len(SIGMAS))]
                chance = [x["claims"][rule] / k for x, k in zip(line, n, strict=True)]
                out["smallest"][f"{row} {rule} {read}"] = {
                    "chance": chance,
                    "sigma": crossing((0.0, *SIGMAS), chance),
                    "per_sequence": crossing([x["mean_gain_per_sequence"] for x in line], chance),
                    "per_event": crossing([x["mean_gain_per_event"] for x in line], chance),
                }
    out["can_succeed"] = {
        rule: [
            read for read in READS
            if out["level"][rule]["passed"]
            and all(out["power_P"][rule][read][row] >= 0.8 for row in ("R41", "R44", "R46"))
        ]
        for rule in rules
    }  # fmt: skip
    out["processor_hours"] = round(
        sum(w["seconds"] for r in out["worlds"].values() for w in r.values()) / 3600.0, 2
    )
    return out


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("what", choices=("run", "marks", "combine"))
    parser.add_argument("--work", type=Path, default=Path("data/interim/sequence-adaptation"))
    parser.add_argument("--seconds", type=float, default=540.0)
    parser.add_argument("--batches", type=int, default=10_000)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if args.what == "run":
        return run(args.work, args.seconds, args.batches)
    made = marks() if args.what == "marks" else combine(args.work)
    text = json.dumps(made, indent=1) + "\n"
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    else:
        print(text)  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main())

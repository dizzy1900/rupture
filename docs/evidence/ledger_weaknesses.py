"""How large the rounding fault of ADR-0081 was, and what its repair costs (ADR-0116). SYNTHETIC.

Run: ``uv run python docs/evidence/ledger_weaknesses.py [--judge]``. Only ``--judge`` writes
``ledger_weaknesses.json`` and uses the judging seeds. The plan, with the worlds and the marks, is
``experiments/_ledger-weaknesses/plan.md``. The one input from outside is how many target events
each of 51 committed region-months had. No earthquake is read.

The chance of a supported claim is calculated, not simulated: months are independent, so wins and
evidence over N months follow from one Fourier transform. ``Month`` holds the score of one month
twice, rounded down and rounded up, and the two results bracket the chance.
"""

from __future__ import annotations

import argparse
import inspect
import json
import math
import time
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
from scipy.stats import binom, norm

from rupture.domain import ForecastGrid
from rupture.prospective import verifier as v
from rupture.prospective.ledger import grid_bytes
from rupture.prospective.models import IssueTimes

REPO = Path(__file__).resolve().parents[2]
REGIONS = ("turkiye-eaf", "nepal-himalaya")
MONTHS = (20, 33, 53, 69, 108)
ALPHA = v.cohort_alpha(1, v.TERMS["alpha_total"])
NEED = math.log(1 / ALPHA)
MARGIN = v.TERMS["win_margin"]
FLOOR = 4.6
STEP = 2e-4  # nats of evidence
SIZE = 1 << 20  # steps, so 210 nats; what could wrap around is bounded and given to the worse side
LOWEST = -140.0
TRIALS = 20_000
CEILING = 3600.0  # processor seconds
T0 = datetime(2030, 1, 1, tzinfo=UTC)
WIDTHS = (0.01, 0.02, 0.05, 0.1, 0.2, 0.5)
MIXES = ("mb to 0.1", "Mw to 0.1", "Mw to 0.01", "half mb, half Mw to 0.1")
GAINS = (0.05, 0.1, 0.2, 0.3, 0.5)
GAPS = (0.05, 0.0925, 0.1, 0.15, 0.2, 0.3, 1.0)
CONVERSION_GAP = 0.0925
Draw = Callable[[np.random.Generator, np.ndarray], np.ndarray]


def event_counts() -> dict[int, float]:
    """How often a committed region-month with an earthquake had n of them."""
    seen: Counter[int] = Counter()
    for r in REGIONS:
        path = REPO / f"reports/challenger/{r}/schedule-{r}-challengers.json"
        for w in json.loads(path.read_bytes())["models"]["ensemble-loglinear"]["windows"]:
            seen[int(w["n_target_events"])] += 1
    del seen[0]
    return {n: k / seen.total() for n, k in sorted(seen.items())}


SIZES = event_counts()


# --------------------------------------------------------------- the score of one month
@dataclass(frozen=True)
class Month:
    """Values and probabilities of a month's mean score, never too high and never too low."""

    low: tuple[np.ndarray, np.ndarray]
    high: tuple[np.ndarray, np.ndarray]


def _sum_on_a_grid(x: np.ndarray, p: np.ndarray, n: int, up: bool) -> tuple[np.ndarray, np.ndarray]:
    size = 1 << 20
    h = n * (x.max() - x.min() + 1e-9) / (size - 2 * n - 2)
    k = (np.ceil if up else np.floor)((x - x.min()) / h).astype(int)
    pmf = np.bincount(k, p, minlength=size)
    total = np.clip(np.fft.irfft(np.fft.rfft(pmf) ** n, size), 0.0, None)
    keep = total > 1e-16
    return (n * x.min() + np.flatnonzero(keep) * h) / n, total[keep]


def from_events(x: np.ndarray, p: np.ndarray, *, clustered: bool = False) -> Month:
    """A month of events with scores ``x``. Exact for one or two events and for two values."""
    parts: dict[bool, list[tuple[np.ndarray, np.ndarray]]] = {False: [], True: []}
    for n, w in SIZES.items():
        for up, into in parts.items():
            if n == 1 or clustered:
                got = x, p
            elif len(x) == 2:
                k = np.arange(n + 1)
                got = ((n - k) * x[0] + k * x[1]) / n, binom.pmf(k, n, p[1])
            elif n == 2:
                got = np.add.outer(x, x).ravel() / 2, np.multiply.outer(p, p).ravel()
            else:
                got = _sum_on_a_grid(x, p, n, up)
            into.append((got[0], w * got[1]))
    low, high = (
        (np.concatenate([a for a, _ in q]), np.concatenate([b for _, b in q]))
        for q in parts.values()
    )
    return Month(low, high)


def from_space(gain: float, spread: float, *, clustered: bool) -> Month:
    """Normal scores with mean ``gain`` and variance ``spread * gain`` an event."""
    edges = np.append(np.arange(-12.0, 12.0, STEP), MARGIN)
    edges.sort()
    below = np.zeros(len(edges))
    for n, w in SIZES.items():
        sd = math.sqrt(spread * gain / (1 if clustered else n))
        below += w * norm.cdf(edges, gain, sd)
    p = np.diff(below)
    low = np.append(edges[:-1], edges[0]), np.append(p, 1.0 - below[-1])
    return Month((low[0], low[1] + _first(below[0], len(low[1]))), (edges[1:], _top(p, below)))


def _first(x: float, n: int) -> np.ndarray:
    out = np.zeros(n)
    out[0] = x
    return out


def _top(p: np.ndarray, below: np.ndarray) -> np.ndarray:
    """What lies outside the edges: below counts at the lowest edge, above at the highest."""
    out = p + _first(below[0], len(p))
    out[-1] += 1.0 - below[-1]
    return out


# --------------------------------------------------------------- the chance of a supported claim
def chance(month: Month, n: int) -> tuple[float, float]:
    """P(enough wins and enough evidence in n months), from below and from above."""
    need, out = v.wins_needed(n, ALPHA), []
    for (x, p), up in ((month.low, False), (month.high, True)):
        step = STEP
        while (lost := _outside(x, p, n, step)) > 1e-9 and step < 64 * STEP:
            step *= 2  # a coarser grid reaches further, and the bracket stays a bracket
        won = x > MARGIN
        k = (np.ceil if up else np.floor)(x / step - 1e-9 * (1 if up else -1)).astype(int)
        w, lo = (
            np.fft.rfft(np.bincount(np.mod(k[part], SIZE), p[part], minlength=SIZE))
            for part in (won, ~won)
        )
        total, power = np.ones_like(w), np.ones_like(w)
        for losses in range(1, n - need + 1):  # Horner's scheme for sum of C(n, k) w^k lo^(n - k)
            power *= lo
            total *= w
            total += math.comb(n, losses) * power
        for bit in bin(need)[2:][::-1]:
            if bit == "1":
                total *= w
            w = w * w
        pmf = np.fft.irfft(total, SIZE)
        first = math.ceil(NEED / step - 1e-9)
        last = SIZE + math.floor(LOWEST / step)  # an index beyond it stands for a negative sum
        got = float(pmf[first:last].sum())
        out.append(min(1.0, max(0.0, got) + lost) if up else max(0.0, got - lost))
    return out[0], out[1]


def _outside(x: np.ndarray, p: np.ndarray, n: int, step: float) -> float:
    """Chernoff's bound on the chance that the sum leaves the range of the transform."""
    top = LOWEST + SIZE * step
    best = [1.0, 1.0]
    for t in (0.1, 0.2, 0.5, 1.0, 2.0):
        for i, (sign, far) in enumerate(((1, top), (-1, -LOWEST))):
            log = n * math.log(float(np.sum(p * np.exp(np.clip(sign * t * x, None, 500)))))
            best[i] = min(best[i], math.exp(min(0.0, log - t * far)))
    return sum(best)


def row(month: Month, months: Sequence[int] = MONTHS) -> dict[str, list[float]]:
    return {str(n): [round(c, 5) for c in chance(month, n)] for n in months}


def months_for(month: Month, want: float = 0.8, most: int = 400) -> int | None:
    """The smallest multiple of 5 from which the chance is at least ``want``; None past 400."""
    lo, hi = 1, most // 5
    if chance(month, 5 * hi)[0] < want:
        return None
    while lo < hi:
        mid = (lo + hi) // 2
        lo, hi = (lo, mid) if chance(month, 5 * mid)[0] >= want else (mid + 1, hi)
    return 5 * lo


# --------------------------------------------------------------- magnitudes, as they are reported
def tail(m: float, b: float = 1.0) -> float:
    """Share of the earthquakes above the floor that are above ``m``."""
    return float(10 ** (-b * (m - FLOOR)))


def reported(mix: str) -> dict[float, float]:
    """Reported Mw to probability, given that it reaches the floor."""
    if mix.startswith("half"):
        parts = [reported(m) for m in MIXES[:2]]
        raw = Counter({m: x / 2 for m, x in parts[0].items()})
        raw.update({m: x / 2 for m, x in parts[1].items()})
        return dict(raw)
    got: Counter[float] = Counter()
    if mix == "mb to 0.1":
        for tenth in range(35, 63):
            mw = v.moment_magnitude(tenth / 10, "mb", "strict")
            assert mw is not None
            lo, hi = (0.85 * (tenth / 10 + d) + 1.03 for d in (-0.05, 0.05))
            got[mw] += tail(lo) - tail(hi)
        digits, start = 1, 0.85 * 6.25 + 1.03  # larger ones are given as Mw
    else:
        digits, start = (1 if mix == "Mw to 0.1" else 2), FLOOR - 0.2
    half = 0.5 * 10**-digits
    for k in range(round(4 * 10**digits), round(9.5 * 10**digits)):
        m = k / 10**digits
        lo, hi = max(m - half, start), m + half
        if hi > lo:
            got[m] += tail(lo) - tail(hi)
    got = Counter({m: x for m, x in got.items() if m >= FLOOR - 1e-9})
    return {m: x / got.total() for m, x in sorted(got.items())}


def edges_of(width: float) -> list[float]:
    return [round(FLOOR + j * width, 6) for j in range(math.floor((8.95 - FLOOR) / width) + 1)]


def bins_of(values: dict[float, float], width: float) -> np.ndarray:
    """Probability of each magnitude bin, binned by the verifier itself."""
    edges = edges_of(width)
    spec = {"cell_size_deg": 0.1, "magnitude_edges": edges, "magnitude_width": width}
    slot = v.Slot(0, T0, T0 + timedelta(days=30))
    quakes = [v.Quake(str(k), T0, 30.05, 38.05, m) for k, m in enumerate(values)]
    hits = v.targets(quakes, [(30.0, 38.0)], spec, slot)
    return np.bincount([j for _, _, j in hits], list(values.values()), minlength=len(edges))


def richter(width: float, b: float = 1.0) -> np.ndarray:
    above = np.append([tail(m, b) for m in edges_of(width)], 0.0)
    return above[:-1] - above[1:]


def scores(a: Sequence[float], b: Sequence[float]) -> np.ndarray:
    """The old score of each bin in one cell, from the verifier's own function."""
    ga, gb = (v.Grid({}, ((30.0, 38.0),), (tuple(map(float, x)),)) for x in (a, b))
    got = [v.pair_score(ga, gb, [(0, j)]) for j in range(len(ga.rates[0]))]
    ta, tb = ga.total(), gb.total()
    return np.array([s.joint + (ta - tb) - math.log(ta / tb) for s in got])


def copy_case(mix: str, width: float) -> tuple[np.ndarray, np.ndarray]:
    """Scores and probabilities of the bins for a copy that knows only the rounding."""
    true, plain = bins_of(reported(mix), width), richter(width)
    x = scores(0.99 * true + 0.01 * plain, plain)
    return x[true > 0], true[true > 0]


def halves_case(gap: float) -> tuple[np.ndarray, np.ndarray]:
    """Scores of a copy that knows that one half of the region counts from a lower magnitude."""
    up = 10**gap / (1 + 10**gap)
    return np.log([2 * (1 - up), 2 * up]), np.array([1 - up, up])


# --------------------------------------------------------------- on sealed grids
def sealed(rates: np.ndarray, width: float, name: str) -> v.Grid:
    """A forecast for 25 cells, sealed with six digits as the library does, and read back."""
    end = T0 + timedelta(days=30)
    cells = tuple(
        (round(30 + 0.1 * i, 6), round(38 + 0.1 * j, 6)) for i in range(5) for j in range(5)
    )
    grid = ForecastGrid(
        id=name, region_id="box", model_id=name, model_version="1",
        parameter_snapshot_hash="0" * 64, fit_cutoff=T0, training_catalog_hash="0" * 64,
        issue_time=T0, horizon=timedelta(days=30), cell_size_deg=0.1, cell_origins=cells,
        magnitude_bin_edges=tuple(edges_of(width)), magnitude_bin_width=width,
        expected_counts=tuple(map(tuple, rates.tolist())), created_at=T0,
    )  # fmt: skip
    return v.parse_grid(grid_bytes(grid, IssueTimes(T0, T0, end), v.TERMS["uniform_share"]))


def on_sealed_grids(rng: np.random.Generator) -> dict[str, float]:
    """K1 and K2: the largest score of a copy, and what S changes when magnitudes are equal."""
    plain, apart, moved = richter(0.1), 0.0, 0.0
    knows = 0.99 * bins_of(reported(MIXES[0]), 0.1) + 0.01 * plain
    for _ in range(40):
        space, other = rng.lognormal(0, 1.5, (2, 25, 1))
        old = sealed(space * plain, 0.1, "old")
        two = np.where(np.arange(25)[:, None] % 2, knows, richter(0.1, 0.8))
        hits = [(int(i), int(j)) for i, j in rng.integers(0, (25, 30), (20, 2))]
        for rates in (space * knows, space * two):
            new = sealed(rates, 0.1, "copy")
            apart = max(apart, *(abs(v.pair_score(new, old, [h]).allocation) for h in hits))
        better = sealed(other * plain, 0.1, "better")
        for h in hits:
            s = v.pair_score(better, old, [h])
            ta, tb = better.total(), old.total()
            before = s.joint + (ta - tb) - math.log(ta / tb)
            moved = max(moved, abs(before - s.allocation))
    return {"largest_score_of_a_copy": apart, "largest_change_with_equal_magnitudes": moved}


def places(step: float) -> list[int]:
    """Fewest and most of the places written to ``step`` degrees that one cell of 0.1 holds."""
    cells = [(round(30 + 0.1 * i, 6), round(38 + 0.1 * j, 6)) for i in range(10) for j in range(10)]
    spec = {"cell_size_deg": 0.1, "magnitude_edges": [FLOOR], "magnitude_width": 0.1}
    n = round(1 / step)
    quakes = [
        v.Quake("q", T0, round(30 + i * step, 5), round(38 + j * step, 5), 5.0)
        for i in range(n)
        for j in range(n)
    ]
    hits = Counter(
        i for _, i, _ in v.targets(quakes, cells, spec, v.Slot(0, T0, T0 + timedelta(1)))
    )
    return [min(hits.get(i, 0) for i in range(100)), max(hits.values())]


# --------------------------------------------------------------- simulated
def simulate(rng: np.random.Generator, draw: Draw, n: int) -> np.ndarray:
    """Month scores, one row for each trial. ``draw`` gives the summed score of k events."""
    k = rng.choice(list(SIZES), size=(TRIALS, n), p=list(SIZES.values()))
    return draw(rng, k) / k


def supported(m: np.ndarray) -> np.ndarray:
    m = np.where(np.abs(m) > MARGIN, m, 0.0)
    return ((m > 0).sum(axis=1) >= v.wins_needed(m.shape[1], ALPHA)) & (m.sum(axis=1) >= NEED)


def by_event(x: np.ndarray, p: np.ndarray) -> Draw:
    def draw(rng: np.random.Generator, k: np.ndarray) -> np.ndarray:
        one = x[np.searchsorted(np.cumsum(p)[:-1], rng.random(int(k.sum())), side="right")]
        ends = np.cumsum(k.ravel())
        total = np.append(0.0, np.cumsum(one))
        return (total[ends] - total[ends - k.ravel()]).reshape(k.shape)

    return draw


def normal(gain: float) -> Draw:
    return lambda rng, k: rng.normal(k * gain, np.sqrt(2 * gain * k))


def check(rng: np.random.Generator, draw: Draw, month: Month, n: int) -> dict[str, Any]:
    count, (lo, hi) = int(supported(simulate(rng, draw, n)).sum()), chance(month, n)
    low, high = binom.ppf(5e-5, TRIALS, lo), binom.ppf(1 - 5e-5, TRIALS, hi)
    return {"count": count, "of": TRIALS, "bracket": [lo, hi], "agrees": bool(low <= count <= high)}


def wrong_b(rng: np.random.Generator, gain: float, b: float, n: int) -> dict[str, float]:
    """A forecaster better in space whose b is wrong: S, the old score, and M, which needs both."""
    true = richter(0.1)
    k = rng.choice(list(SIZES), size=(TRIALS, n), p=list(SIZES.values()))
    space = normal(gain)(rng, k)
    joint = space + by_event(scores(richter(0.1, b), true), true)(rng, k)
    s, old = supported(space / k), supported(joint / k)
    return {"S": float(s.mean()), "before": float(old.mean()), "M": float((s & old).mean())}


def secured(rng: np.random.Generator, gain: float, n: int) -> dict[str, Any]:
    """Of the claims that would be supported: how many are safe if the forecasts stop at month s."""
    m = simulate(rng, normal(gain), n)
    win, rest = supported(m), 2.0 * (n - np.arange(1, n + 1))
    safe = ((m > 0).cumsum(axis=1) >= v.wins_needed(n, ALPHA)) & (m.cumsum(axis=1) - rest >= NEED)
    return {
        "supported": float(win.mean()),
        "safe_after": {
            str(s): float((safe[:, s - 1] & win).sum() / win.sum())
            for s in (23, 26, 28, 30, 32, 33)
        },
    }


# --------------------------------------------------------------- the whole
def everything(seeds: tuple[int, int]) -> dict[str, Any]:
    checks, later = (np.random.default_rng(s) for s in seeds)
    kinds = {"independent": False, "clustered": True}
    copies = {(m, w): from_events(*copy_case(m, w)) for m in MIXES for w in WIDTHS}
    space = {
        (g, s, c): from_space(g, s, clustered=x)
        for g in GAINS for s in (2.0, 6.0) for c, x in kinds.items()
    }  # fmt: skip
    halves = {
        (d, c): from_events(*halves_case(d), clustered=x) for d in GAPS for c, x in kinds.items()
    }
    law = richter(0.1, 0.8)
    only_b = scores(law, richter(0.1)), law
    magnitude = from_events(*only_b)
    out: dict[str, Any] = {
        "alpha": ALPHA,
        "evidence_needed": NEED,
        "months_with_events": {str(n): round(w * 51) for n, w in SIZES.items()},
        "wins_needed": {str(n): v.wins_needed(n, ALPHA) for n in MONTHS},
        "copy_that_knows_the_rounding": {
            f"{m} | {w}": {
                "gain_an_event": float(np.dot(*copy_case(m, w))),
                "before": row(x),
                "S": 0.0,
                "M": 0.0,
            }
            for (m, w), x in copies.items()
        },
        "better_in_space": {
            f"{g} | variance {s:g}g | {c}": {**row(x), "for_80_percent": months_for(x)}
            for (g, s, c), x in space.items()
        },
        "better_in_magnitude_only": {
            "gain_an_event": float(np.dot(*only_b)),
            "before": row(magnitude),
            "for_half": months_for(magnitude, 0.5),
        },
        "two_halves": {f"{d} | {c}": row(x) for (d, c), x in halves.items()},
    }
    widest: dict[str, float] = {}
    for n in MONTHS:  # the first gap, in steps of 0.01, at which the copy passes the error budget
        gap = 0.05
        while all(
            chance(from_events(*halves_case(gap + 0.01), clustered=x), n)[1] <= ALPHA
            for x in kinds.values()
        ):
            gap = round(gap + 0.01, 2)
        widest[str(n)] = gap
    out["widest_gap_within_alpha"] = widest
    steps = {"0.1": 0.1, "0.05": 0.05, "0.02": 0.02, "0.01": 0.01, "1 minute": 1 / 60,
             "2.5 minutes": 2.5 / 60, "0.2": 0.2, "0.25": 0.25, "0.5": 0.5}  # fmt: skip
    out["places_in_a_cell"] = {k: places(x) for k, x in steps.items()}
    out["sealed_grids"] = on_sealed_grids(later)
    named = {
        "copy, mb, 0.1": (by_event(*copy_case(MIXES[0], 0.1)), copies[MIXES[0], 0.1]),
        "copy, mb, 0.02": (by_event(*copy_case(MIXES[0], 0.02)), copies[MIXES[0], 0.02]),
        "space, 0.2": (normal(0.2), space[0.2, 2.0, "independent"]),
        "halves, 0.3": (by_event(*halves_case(0.3)), halves[0.3, "independent"]),
    }
    out["checks"] = {
        f"{k}, {n} months": check(checks, d, m, n) for k, (d, m) in named.items() for n in (33, 69)
    }
    out["wrong_b"] = {
        f"{g} | b {b} | {n}": wrong_b(later, g, b, n)
        for g in (0.1, 0.2, 0.3) for b in (0.9, 1.1) for n in (33, 69)
    }  # fmt: skip
    out["safe_if_stopped"] = {str(g): secured(later, g, 33) for g in (0.2, 0.3, 0.5)}
    out["marks"] = marks(out)
    return out


def marks(out: dict[str, Any]) -> dict[str, bool]:
    """K0 to K4 of the plan, as far as numbers settle them; the attack tests are the rest of K1."""
    tables = [x["before"] for x in out["copy_that_knows_the_rounding"].values()]
    tables += [out["better_in_magnitude_only"]["before"], *out["two_halves"].values()]
    tables += [{n: x for n, x in t.items() if n.isdigit()} for t in out["better_in_space"].values()]
    narrow = all(hi - lo < 0.01 for t in tables for lo, hi in t.values())
    even = ("0.1", "0.05", "0.02", "0.01", "1 minute")
    gap = [x for k, x in out["two_halves"].items() if k.startswith(f"{CONVERSION_GAP} ")]
    return {
        "K0": narrow and all(c["agrees"] for c in out["checks"].values()),
        "K1": out["sealed_grids"]["largest_score_of_a_copy"] <= MARGIN,
        "K2": out["sealed_grids"]["largest_change_with_equal_magnitudes"] <= MARGIN,
        "K3": all(len(set(out["places_in_a_cell"][k])) == 1 for k in even),
        "K4": all(hi <= ALPHA for t in gap for _, hi in t.values()),
    }


def scoring_sha256() -> str:
    """Of the parts of the verifier that these figures rest on. The rest of it may still change."""
    parts = (
        v.Grid, v.Quake, v.parse_grid, v.moment_magnitude, v.targets, v.target_bins, v.pair_score,
        v.binomial_tail, v.wins_needed, v.cohort_alpha,
    )  # fmt: skip
    text = "\n".join(inspect.getsource(x) for x in parts) + json.dumps(v.TERMS, sort_keys=True)
    return v.sha256(text.encode())


def after_review() -> dict[str, Any]:
    """Calculated after the judging run, because a reviewer asked: other skill in magnitude only."""
    out: dict[str, Any] = {
        "label": "SYNTHETIC. Calculated after the judging run, at a reviewer's request; no seed",
        "what": "old rule, 0.1 bins: truth and challenger have this b, the reference 1.0",
    }
    for b in (0.8, 1.2, 1.5):
        law = richter(0.1, b)
        x = scores(law, richter(0.1))
        out[str(b)] = {"gain_an_event": float(np.dot(x, law)), "before": row(from_events(x, law))}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--judge", action="store_true")
    ap.add_argument("--after", action="store_true", help="write ledger_weaknesses_after.json")
    args = ap.parse_args()
    if args.after:
        path = Path(__file__).with_name("ledger_weaknesses_after.json")
        path.write_text(json.dumps(after_review(), indent=1) + "\n", encoding="utf-8")
        return
    judge = args.judge
    out = everything((20270102, 20270103) if judge else (11, 12))
    spent = time.process_time()
    assert spent < CEILING
    out["label"] = "SYNTHETIC. Invented magnitudes and forecasts; no earthquake was read"
    out["seeds"] = [20270102, 20270103] if judge else [11, 12]
    out["verifier_sha256"] = v.sha256(Path(v.__file__).read_bytes())
    out["scoring_sha256"] = scoring_sha256()
    out["processor_minutes"] = round(spent / 60, 1)
    text = json.dumps(out, indent=1) + "\n"
    if judge:
        Path(__file__).with_suffix(".json").write_text(text, encoding="utf-8")
    print(text)  # noqa: T201


if __name__ == "__main__":
    main()

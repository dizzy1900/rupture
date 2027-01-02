"""Slow reference for the SYNTHETIC magnitude-dependence null study (mark K1).

Written from plan.md, formats.md and check-format.md alone, apart from the study's program and
without reading it. Every catalogue it touches is SYNTHETIC; no earthquake row is read. It says
whether two programs compute the same numbers, and nothing about earthquakes.

Slow on purpose: one loop over targets, every earlier event looked at for each of them, no pruning
of candidate mothers (the pruned scores are a labelled extra). Only the three-parameter searches
use a flat list of the same pairs, and each fitted value is recomputed with the loop.

    python check_reference.py CHECK_NPZ OUT_DIR [--cases A1 R5 ...]
    python check_reference.py --self-test WORK_DIR
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy.integrate import quad
from scipy.optimize import minimize
from scipy.special import ndtr

Array = NDArray[np.float64]
Ints = NDArray[np.int64]
Bools = NDArray[np.bool_]

CELL_X, CELL_Y = 46.0, 55.6
PATCH_X, PATCH_Y = 9.2, 11.12
CELL_AREA = 46.0 * 55.6
HISTORY = 300.0
MAX_DELAY = 300.0
REACH2 = 2500.0  # 50 km, squared
GAMMA = 0.8
M_STAR_TRUE = 1.495
LOWEST_EXPONENT = 0.05
PRUNE_BELOW = 1e-6
FILLER = 3
FILLER_WORLDS = ("A3", "R5")
ARM_O_WORLDS = ("A1", "R1", "PA39", "PA74", "PR39")
FINE_WORLDS = ("A4", "R5")
CUTS = ("C0", "C1", "C2", "C3a", "C3b")
LAWS = ("2B", "SM", "SEP")
OCC_NAMES = ("K", "alpha", "c", "p", "d")
OCC_BOX = ((0.01, 5.0), (0.0, 3.0), (1e-6, 1.0), (0.5, 1.5), (1e-5, 10.0))
FIT_BOX = {
    "2B": ((-0.5, 0.5), (-0.5, 0.5), (-1.2, 1.2)),
    "SM": ((-0.5, 0.5), (-0.5, 0.5), (-1.0, 1.0)),
    "SEP": ((-0.5, 0.5), (-0.5, 0.5)),
}
# The likelihood can have two maxima (seen for SM in the self-test), so the search starts at zero,
# as formats.md says, and at these points; the highest end is kept.
OTHER_STARTS = {
    "2B": ((0.2, -0.3, 0.3), (-0.2, 0.3, 0.3), (0.2, -0.3, -0.3), (-0.2, 0.3, -0.3)),
    "SM": ((0.2, -0.3, 0.2), (-0.2, 0.3, 0.2), (0.2, -0.3, -0.2), (-0.2, 0.3, -0.2)),
    "SEP": ((0.2, -0.3), (-0.2, 0.3)),
}
OUTSIDE = 1e12


def say(text: str) -> None:
    """Print one line."""
    sys.stdout.write(text + "\n")
    sys.stdout.flush()


# ------------------------------------------------------------------ the catalogue


@dataclass(frozen=True)
class Catalogue:
    """Kept events of one SYNTHETIC catalogue, in order of time."""

    world: str
    t: Array
    x: Array
    y: Array
    k: Ints
    width: float  # the bin, Delta
    t_fit: float
    targets: Ints  # positions among the kept events, t >= 300

    @property
    def k_cut(self) -> int:
        """The threshold 1.5 as an integer number of bins."""
        return round(1.5 / self.width)

    @property
    def mag(self) -> Array:
        """Reported magnitudes."""
        return np.asarray(self.k * self.width, dtype=np.float64)

    @property
    def excess(self) -> Array:
        """M - m*, with m* = 1.5 - Delta/2, from the integers."""
        return np.asarray((self.k - self.k_cut + 0.5) * self.width, dtype=np.float64)

    @property
    def cell(self) -> Ints:
        """Cell number, 0 to 39."""
        c = 8 * np.floor(self.y / CELL_Y) + np.floor(self.x / CELL_X)
        return np.asarray(c, dtype=np.int64)

    @property
    def patch(self) -> Ints:
        """Patch number, 0 to 999."""
        c = 40 * np.floor(self.y / PATCH_Y) + np.floor(self.x / PATCH_X)
        return np.asarray(c, dtype=np.int64)


def make_catalogue(world: str, arrays: dict[str, Any], width: float, t_fit: float) -> Catalogue:
    """Put the kept events together and list the targets."""
    t = np.asarray(arrays["t"], dtype=np.float64)
    if np.any(np.diff(t) < 0):
        raise ValueError(f"{world}: events are not in order of time")
    return Catalogue(
        world=world,
        t=t,
        x=np.asarray(arrays["x"], dtype=np.float64),
        y=np.asarray(arrays["y"], dtype=np.float64),
        k=np.asarray(arrays["k"], dtype=np.int64),
        width=width,
        t_fit=t_fit,
        targets=np.flatnonzero(t >= HISTORY).astype(np.int64),
    )


# ------------------------------------------------------------------ the observation (formats.md 3)


def detect(ev: dict[str, Any], law: list[float] | None) -> Bools:
    """Detected or not, one event after another from day -600."""
    t, x, y, u, mark = ev["t"], ev["x"], ev["y"], ev["u"], ev["det_mark"]
    n = len(t)
    seen = np.ones(n, dtype=bool)
    if law is None:
        return seen
    a, b, sigma = law
    for j in range(n):
        dt = t[j] - t[:j]
        r2 = (x[j] - x[:j]) ** 2 + (y[j] - y[:j]) ** 2
        use = seen[:j] & (dt > 0) & (u[:j] >= M_STAR_TRUE) & (r2 <= REACH2)
        ui, dti = u[:j][use], dt[use]
        curve = ui - a - b * np.log10(dti)
        alive = curve >= 0
        if not alive.any():
            continue
        c = float(np.max(np.minimum(curve[alive], ui[alive])))
        seen[j] = mark[j] < ndtr((u[j] - c + 2 * sigma) / sigma)
    return seen


def observe(ev: dict[str, Any], meta: dict[str, Any]) -> tuple[Bools, Ints, Bools]:
    """Detected flag, reported integer and kept flag of every event of the process."""
    width = float(meta["bin"])
    u = ev["u"]
    seen = detect(ev, meta["detection"])
    reported = u.copy()
    if meta["has_state"]:
        stretch = np.where(ev["state"] == 1, 1.2, 0.8)
        reported = np.where(u > M_STAR_TRUE, M_STAR_TRUE + stretch * (u - M_STAR_TRUE), u)
    reported = reported + float(meta["error_sd"]) * ev["err_mark"]
    k = np.floor(reported / width + 0.5).astype(np.int64)
    kept = seen & (k >= round(1.5 / width)) & (ev["t"] >= 0)
    if meta["world"] not in FILLER_WORLDS:
        kept &= ev["kind"] != FILLER
    return seen, k, kept


# ------------------------------------------------------------------ weights (formats.md 4)


def delay_integral(tau: Array, c: float, p: float) -> Array:
    """H: the share of delays below tau."""
    if abs(1 - p) < 1e-9:
        return np.asarray(np.log((tau + c) / c) / math.log((MAX_DELAY + c) / c))
    e = 1 - p
    return np.asarray(((tau + c) ** e - c**e) / ((MAX_DELAY + c) ** e - c**e))


def delay_density(tau: Array, c: float, p: float) -> Array:
    """h: the density of delays."""
    if abs(1 - p) < 1e-9:
        return np.asarray(1 / ((tau + c) * math.log((MAX_DELAY + c) / c)))
    e = 1 - p
    return np.asarray(e * (tau + c) ** (-p) / ((MAX_DELAY + c) ** e - c**e))


def distance_density(r2: Array, mag: Array, d: float) -> Array:
    """k_i: the density of an offspring per square km, cut off at 50 km."""
    big_d = d * np.exp(GAMMA * (mag - 1.5))
    return np.asarray(big_d / math.pi * (r2 + big_d) ** (-2) * (REACH2 + big_d) / REACH2)


def rates_at(cat: Catalogue, mag: Array, j: int, occ: Array) -> tuple[Ints, Array]:
    """Every source of event j and the rate each gives there; all earlier events are looked at."""
    big_k, alpha, c, p, d = (float(v) for v in occ)
    dt = cat.t[j] - cat.t
    r2 = (cat.x[j] - cat.x) ** 2 + (cat.y[j] - cat.y) ** 2
    src = np.flatnonzero((dt > 0) & (dt <= MAX_DELAY) & (r2 <= REACH2))
    q = (
        big_k
        * np.exp(alpha * (mag[src] - 1.5))
        * delay_density(dt[src], c, p)
        * distance_density(r2[src], mag[src], d)
    )
    return src.astype(np.int64), q


def occurrence_loglik(cat: Catalogue, occ: Array, rates: Array) -> float:
    """The log-likelihood of the occurrence fit, all pairs."""
    big_k, alpha, c, p, _ = (float(v) for v in occ)
    mag, cell = cat.mag, cat.cell
    total = 0.0
    for j in cat.targets:
        if cat.t[j] < cat.t_fit:
            _, q = rates_at(cat, mag, int(j), occ)
            total += math.log(rates[cell[j]] / CELL_AREA + float(q.sum()))
    early = cat.t < cat.t_fit
    ti = cat.t[early]
    upper = delay_integral(np.minimum(cat.t_fit - ti, MAX_DELAY), c, p)
    lower = delay_integral(np.maximum(HISTORY - ti, 0.0), c, p)
    expected = float(np.sum(big_k * np.exp(alpha * (mag[early] - 1.5)) * (upper - lower)))
    return total - (cat.t_fit - HISTORY) * float(rates.sum()) - expected


@dataclass(frozen=True)
class Mixture:
    """For each target: the background weight, and weight, excess and magnitude of each source."""

    w0: Array
    w: list[Array]
    a: list[Array]
    mag: list[Array]


def soft_mixture(cat: Catalogue, occ: Array, rates: Array) -> Mixture:
    """Arms F and O."""
    mag, excess, cell = cat.mag, cat.excess, cat.cell
    w0, ws, as_, ms = [], [], [], []
    for j in cat.targets:
        src, q = rates_at(cat, mag, int(j), occ)
        mu = rates[cell[j]] / CELL_AREA
        total = mu + float(q.sum())
        w0.append(mu / total)
        ws.append(q / total)
        as_.append(excess[src])
        ms.append(mag[src])
    return Mixture(np.array(w0), ws, as_, ms)


def true_mixture(cat: Catalogue, parent: Ints, true_mag: Array) -> Mixture:
    """Arm T: the true mother with her TRUE magnitude, whether the catalogue shows her or not."""
    m_star = 1.5 - cat.width / 2
    w0, ws, as_, ms = [], [], [], []
    for par in parent:
        mother = true_mag[[par]] if par >= 0 else np.empty(0)
        w0.append(0.0 if par >= 0 else 1.0)
        ws.append(np.ones(len(mother)))
        as_.append(mother - m_star)
        ms.append(mother)
    return Mixture(np.array(w0), ws, as_, ms)


def pruned(mix: Mixture) -> Mixture:
    """Sources under 1e-6 dropped, the rest divided by their sum. Used for mark K7 only."""
    w0, ws, as_, ms = [], [], [], []
    for b, w, a, m in zip(mix.w0, mix.w, mix.a, mix.mag, strict=True):
        keep = w >= PRUNE_BELOW
        total = float(b) + float(w[keep].sum())
        w0.append(float(b) / total)
        ws.append(w[keep] / total)
        as_.append(a[keep])
        ms.append(m[keep])
    return Mixture(np.array(w0), ws, as_, ms)


# ------------------------------------------------------------------ magnitude laws (formats.md 5)


def local_exponents(cat: Catalogue, place: Ints, n_places: int) -> Array:
    """The regularised local exponents, from every kept event before T_fit."""
    early = cat.t < cat.t_fit
    excess = cat.excess
    beta_all = early.sum() / excess[early].sum()
    out = np.empty(n_places)
    for c in range(n_places):
        here = early & (place == c)
        out[c] = (here.sum() + 50) / (excess[here].sum() + 50 / beta_all)
    return out


def two_branch_survival(x: Array, a: Array, below: Array, above: Array) -> Array:
    """1 - F of the two-branch law at excess x, corner at excess a."""
    at_corner = np.exp(-below * a)
    z = -np.expm1(-below * a) / below + at_corner / above
    left = (np.exp(-below * x) - at_corner) / below + at_corner / above
    right = np.exp(-below * a - above * (x - a)) / above
    return np.asarray(np.where(x <= a, left, right) / z)


def source_survival(
    law: str, par: Array, local: Array, *, a: Array, mag: Array, x: Array, shift: float = 0.0
) -> Array:
    """1 - F_a at excess x for each source; `local` and `x` broadcast against the sources."""
    if law == "SM":
        return np.asarray(np.exp(-math.exp(par[0]) * local * np.exp(par[2] * (mag - 2.5)) * x))
    delta = float(par[2]) if law == "2B" else 0.0
    beta = math.exp(par[0]) * local
    below, above = beta - delta, beta + delta
    moved = a + shift
    whole = two_branch_survival(x, np.maximum(moved, 0.0), below, above)
    return np.asarray(np.where(moved < 0, np.exp(-above * x), whole))


@dataclass(frozen=True)
class Problem:
    """What a magnitude law is scored on: one row a target."""

    mix: Mixture
    local: Array  # local exponent
    x: Array  # excess at the bin's lower and upper edge, and at the threshold's lower edge


def log_probability(pb: Problem, n: int, law: str, par: Array, shift: float = 0.0) -> float:
    """ln P of target n."""
    mix, local = pb.mix, pb.local[n]
    beta_b = math.exp(par[1]) * local
    tail = []
    for x in pb.x[n]:
        mothers = source_survival(law, par, local, a=mix.a[n], mag=mix.mag[n], x=x, shift=shift)
        tail.append(mix.w0[n] * math.exp(-beta_b * x) + float(np.sum(mix.w[n] * mothers)))
    return math.log((tail[0] - tail[1]) / tail[2])


def edges(cat: Catalogue, c_k: Ints) -> Array:
    """For each target the excess at its bin's lower and upper edge and at the threshold's."""
    k = cat.k[cat.targets]
    lower = k - cat.k_cut
    return np.column_stack([lower, lower + 1, c_k - cat.k_cut]) * cat.width


def log_probabilities(pb: Problem, which: Ints, law: str, par: Array, shift: float = 0.0) -> Array:
    """ln P for the listed targets, one after another."""
    return np.array([log_probability(pb, int(n), law, par, shift) for n in which])


# ------------------------------------------------------------------ fits


@dataclass(frozen=True)
class Fitted:
    """One fitted law, and what its several starts and two ways of adding up gave."""

    par: Array
    loglik: float
    starts_at_best: int  # how many starts ended at the best value
    start_gap: float  # largest difference in a parameter among those
    zero_start_short: float  # nats by which the start at zero ended below the best
    zero_start: list[float]  # where the start at zero ended
    loop_gap: float  # flat sum against the loop over targets


def source_ends(pb: Problem) -> tuple[Array, Array, Array]:
    """For every target with a source, training and test: local exponent, smallest and largest M."""
    has = np.array([len(w) > 0 for w in pb.mix.w])
    low = np.array([m.min() for m in pb.mix.mag if len(m)])
    high = np.array([m.max() for m in pb.mix.mag if len(m)])
    return pb.local[has], low, high


def smallest_exponent(ends: tuple[Array, Array, Array], law: str, par: Array) -> float:
    """The smallest of the sources' exponents over every target, training and test."""
    local, low, high = ends
    if len(local) == 0:
        return math.inf
    base = math.exp(par[0]) * local
    if law != "SM":
        return float(base.min()) - (abs(float(par[2])) if law == "2B" else 0.0)
    slope = np.minimum(np.exp(par[2] * (low - 2.5)), np.exp(par[2] * (high - 2.5)))
    return float(np.min(base * slope))


def fit_law(pb: Problem, train: Ints, law: str) -> Fitted:
    """Maximise the sum of ln P over `train`, all pairs, from several starts, then polish."""
    mix = pb.mix
    owner = np.repeat(np.arange(len(train)), [len(mix.w[n]) for n in train])
    w = np.concatenate([mix.w[n] for n in train])
    a = np.concatenate([mix.a[n] for n in train])
    mag = np.concatenate([mix.mag[n] for n in train])
    w0, loc, at = mix.w0[train], pb.local[train], pb.x[train]
    loc_pair, at_pair = loc[owner], at[owner]
    ends = source_ends(pb)
    columns = 3 if np.any(at[:, 2] > 0) else 2  # a threshold at m* has a survival of one

    def loss(par: Array) -> float:
        if smallest_exponent(ends, law, par) < LOWEST_EXPONENT:
            return OUTSIDE
        beta_b = math.exp(par[1]) * loc
        tails = [np.ones(len(train))] * 3
        for i in range(columns):
            s = source_survival(law, par, loc_pair, a=a, mag=mag, x=at_pair[:, i])
            summed = np.bincount(owner, weights=w * s, minlength=len(train))
            tails[i] = w0 * np.exp(-beta_b * at[:, i]) + summed
        return -float(np.sum(np.log((tails[0] - tails[1]) / tails[2])))

    def search(start: Array, step: float, fine: float) -> Array:
        simplex = np.vstack([start, start + step * np.eye(len(start))])
        found = minimize(
            loss,
            start,
            method="Nelder-Mead",
            bounds=FIT_BOX[law],
            options={"initial_simplex": simplex, "xatol": fine, "fatol": fine / 100},
        )
        return np.asarray(found.x, dtype=np.float64)

    starts = [np.zeros(len(FIT_BOX[law])), *(np.array(start) for start in OTHER_STARTS[law])]
    rough = [search(start, 0.1, 1e-3) for start in starts]
    values = [loss(par) for par in rough]
    near = [i for i, v in enumerate(values) if i == 0 or v < min(values) + 0.1]
    found = [search(rough[i], 0.002, 1e-6) for i in near]  # the start at zero is always polished
    values = [loss(par) for par in found]
    best = found[int(np.argmin(values))]
    top = [par for par, v in zip(found, values, strict=True) if v < min(values) + 1e-6]
    loop = float(log_probabilities(pb, train, law, best).sum())
    return Fitted(
        par=best,
        loglik=loop,
        starts_at_best=len(top),
        start_gap=max(float(np.max(np.abs(par - best))) for par in top),
        zero_start_short=values[0] - min(values),
        zero_start=found[0].tolist(),
        loop_gap=abs(min(values) + loop),
    )


# ------------------------------------------------------------------ cuts


@dataclass(frozen=True)
class Cut:
    """Which targets a cut leaves, and the threshold of each as an integer."""

    eligible: Bools
    c_k: Ints


def earlier_within(cat: Catalogue, j: int, km: float) -> Ints:
    """Kept events before j, at any delay, within `km`."""
    r2 = (cat.x[j] - cat.x) ** 2 + (cat.y[j] - cat.y) ** 2
    return np.flatnonzero((cat.t < cat.t[j]) & (r2 <= km * km)).astype(np.int64)


def make_cuts(cat: Catalogue) -> dict[str, Cut]:
    """Eligibility and thresholds of the five cuts."""
    n = len(cat.targets)
    mag = cat.mag
    k_four = round(4.0 / cat.width)
    plain = np.full(n, cat.k_cut, dtype=np.int64)
    dynamic = plain.copy()
    ok = {name: np.ones(n, dtype=bool) for name in CUTS}
    for i, j in enumerate(cat.targets):
        near = earlier_within(cat, int(j), 20.0)
        if len(near) == 0:
            continue
        dt = cat.t[j] - cat.t[near]
        e = float(np.max(np.minimum(mag[near] - 4.5 - 0.75 * np.log10(dt), mag[near]))) + 0.2
        dynamic[i] = max(cat.k_cut, math.ceil(e / cat.width - 1e-9))
        ok["C1"][i] = cat.k[j] >= dynamic[i]
        ok["C2"][i] = not np.any((cat.k[near] >= k_four) & (dt <= 1 / 24))
        if len(near) >= 10:
            rate = 10 / (cat.t[j] - np.sort(cat.t[near])[-10])
            ok["C3a"][i] = not rate > 100
            ok["C3b"][i] = not rate > 200
    return {name: Cut(ok[name], dynamic if name == "C1" else plain) for name in CUTS}


# ------------------------------------------------------------------ scores


def components(t: Array, x: Array, y: Array) -> Ints:
    """Label of the connected set of each target: linked within 1 km and 1 day."""
    n = len(t)
    label = np.full(n, -1, dtype=np.int64)
    count = 0
    for first in range(n):
        if label[first] >= 0:
            continue
        label[first] = count
        todo = [first]
        while todo:
            i = todo.pop()
            r2 = (x[i] - x) ** 2 + (y[i] - y) ** 2
            linked = np.flatnonzero((label < 0) & (np.abs(t[i] - t) <= 1) & (r2 <= 1))
            label[linked] = count
            todo.extend(int(v) for v in linked)
        count += 1
    return label


def standard_error(d: Array, label: Ints) -> float | None:
    """The printed standard error; null with fewer than two components."""
    n_sets = int(label.max()) + 1 if len(label) else 0
    if n_sets < 2:
        return None
    centred = d - d.sum() / len(d)
    total = sum(float(centred[label == c].sum()) ** 2 for c in range(n_sets))
    return math.sqrt(n_sets / (n_sets - 1) * total)


def where_it_sits(cat: Catalogue, test: Ints, d: Array) -> dict[str, list[float]]:
    """Gain and number of targets near in time to a magnitude 3, within the hour, and later."""
    k_three = round(3.0 / cat.width)
    out: dict[str, list[float]] = {"near": [0.0, 0], "hour": [0.0, 0], "later": [0.0, 0]}
    for n, gain in zip(test, d, strict=True):
        j = int(cat.targets[n])
        before = earlier_within(cat, j, 20.0)
        dt = cat.t[j] - cat.t[before[cat.k[before] >= k_three]]
        name = "near" if np.any(dt <= 2 / 1440) else "hour" if np.any(dt <= 1 / 24) else "later"
        out[name][0] += float(gain)
        out[name][1] += 1
    return out


def gains(pb: Problem, test: Ints, par: dict[str, Array]) -> list[float]:
    """G_SM, G_SEP and G_S0."""
    total = {w: log_probabilities(pb, test, w, par[w]).sum() for w in LAWS}
    return [
        float(total["2B"] - total["SM"]),
        float(total["2B"] - total["SEP"]),
        float(total["SM"] - total["SEP"]),
    ]


def as_fit(par: dict[str, Array], g: list[float]) -> dict[str, Any]:
    """The `fit` entry of an answers file."""
    out: dict[str, Any] = {w: [float(v) for v in par[w]] for w in LAWS}
    return out | {"G_SM": g[0], "G_SEP": g[1], "G_S0": g[2]}


def own_fits(
    pb: Problem, train: Ints, test: Ints, with_pos: bool
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Fits of the three laws for `free` and, if asked, `pos`, and how well they converged."""
    found = {w: fit_law(pb, train, w) for w in LAWS}
    par = {w: f.par for w, f in found.items()}
    out = {"free": as_fit(par, gains(pb, test, par))}
    if with_pos:
        if par["2B"][2] < 0:
            par = par | {"2B": np.append(par["SEP"], 0.0)}
        out["pos"] = as_fit(par, gains(pb, test, par))
    notes = {w: {n: v for n, v in asdict(f).items() if n != "par"} for w, f in found.items()}
    return out, notes


def at_study_fit(cat: Catalogue, pb: Problem, test: Ints, par: dict[str, Array]) -> dict[str, Any]:
    """Scores at the study program's parameters."""
    lnp = {w: log_probabilities(pb, test, w, par[w]) for w in LAWS}
    d_sm, d_sep = lnp["2B"] - lnp["SM"], lnp["2B"] - lnp["SEP"]
    here = cat.targets[test]
    label = components(cat.t[here], cat.x[here], cat.y[here])
    moved = [
        float(lnp["2B"].sum() - log_probabilities(pb, test, "2B", par["2B"], shift=s).sum())
        for s in (-0.25, 0.25)
    ]
    return {
        "d_sm": d_sm.tolist(),
        "d_sep": d_sep.tolist(),
        "G_SM": float(d_sm.sum()),
        "G_SEP": float(d_sep.sum()),
        "G_S0": float((lnp["SM"] - lnp["SEP"]).sum()),
        "SE_SM": standard_error(d_sm, label),
        "L": int(label.max()) + 1 if len(label) else 0,
        "shift_loss": moved,
        "classes": where_it_sits(cat, test, d_sm),
    }


# ------------------------------------------------------------------ one case


def study_parameters(text: str) -> dict[tuple[str, str], dict[str, Array]]:
    """Only the parameter vectors under `fit.free` of the study's answers; the rest is dropped."""
    out = {}
    for arm, body in json.loads(text)["arms"].items():
        for cut, entry in body["cuts"].items():
            free = entry.get("fit", {}).get("free")
            if free is not None:
                out[arm, cut] = {w: np.array(free[w], dtype=np.float64) for w in LAWS}
    return out


def weighted_arm(
    cat: Catalogue,
    mix: Mixture,
    arm: str,
    study: dict[tuple[str, str], dict[str, Array]],
    log: dict[str, Any],
) -> dict[str, Any]:
    """Everything an answers file holds for arm F or O."""
    local = local_exponents(cat, cat.cell, 40)[cat.cell[cat.targets]]
    training = cat.t[cat.targets] < cat.t_fit
    thin = pruned(mix)
    entries: dict[str, Any] = {}
    for name, cut in make_cuts(cat).items():
        if arm == "O" and name != "C0":
            continue
        x = edges(cat, cut.c_k)
        pb = Problem(mix, local, x)
        train = np.flatnonzero(cut.eligible & training).astype(np.int64)
        test = np.flatnonzero(cut.eligible & ~training).astype(np.int64)
        entry: dict[str, Any] = {
            "n_train": len(train),
            "test": test.tolist(),
            "C_k": cut.c_k[test].tolist(),
        }
        if name != "C2":
            entry["fit"], log[f"{arm}_{name}"] = own_fits(pb, train, test, arm == "F")
        if arm == "F" and name == "C0" and cat.world in FINE_WORLDS:
            fine = local_exponents(cat, cat.patch, 1000)[cat.patch[cat.targets]]
            fits, log[f"{arm}_{name}_fine"] = own_fits(Problem(mix, fine, x), train, test, False)
            entry["fit"]["fine"] = fits["free"]
        par = study.get((arm, "C0" if name == "C2" else name))
        if par is not None:
            entry["at_study_fit"] = at_study_fit(cat, pb, test, par)
            if name != "C0":
                del entry["at_study_fit"]["classes"]
            if name != "C2":
                entry["at_study_fit"]["train_loglik"] = {
                    w: float(log_probabilities(pb, train, w, par[w]).sum()) for w in LAWS
                }
            g = gains(Problem(thin, local, x), test, par)
            entry["pruned"] = {"G_SM": g[0], "G_SEP": g[1]}
        entries[name] = entry
    return {
        "w0": mix.w0.tolist(),
        "wmax": [float(w.max()) if len(w) else 0.0 for w in mix.w],
        "wsq": [float(np.sum(w**2)) for w in mix.w],
        "largest_error_of_weight_sum": float(
            max(abs(b + w.sum() - 1) for b, w in zip(mix.w0, mix.w, strict=True))
        ),
        "cuts": entries,
    }


def moved_logliks(cat: Catalogue, occ: Array, rates: Array) -> dict[str, Any]:
    """The occurrence log-likelihood with each constant 1 % up and 1 % down, cell rates held."""
    out: dict[str, Any] = {}
    for i, name in enumerate(OCC_NAMES):
        for way, factor in (("up", 1.01), ("down", 0.99)):
            other = occ.copy()
            other[i] *= factor
            inside = OCC_BOX[i][0] <= other[i] <= OCC_BOX[i][1]
            out[f"{name}_{way}"] = {
                "loglik": occurrence_loglik(cat, other, rates),
                "inside_box": bool(inside),
            }
    return out


def shortened_case(npz: Any, case: str) -> dict[str, Any]:
    """One catalogue on the shortened clock."""
    meta = json.loads(str(npz[f"{case}/meta"]))
    names = ("t", "x", "y", "u", "parent", "kind", "state", "det_mark", "err_mark")
    ev = {name: np.asarray(npz[f"{case}/{name}"]) for name in names}
    stored = {name: np.asarray(npz[f"{case}/{name}"]) for name in ("detected", "k", "kept")}
    seen, k, kept = observe(ev, meta)
    show = stored["kept"].astype(bool)  # the stored flags, so that one fault is counted once
    width = float(meta["bin"])
    arrays = {name: ev[name][show] for name in ("t", "x", "y")} | {"k": stored["k"][show]}
    cat = make_catalogue(str(meta["world"]), arrays, width, float(meta["t_fit"]))
    occ = np.asarray(npz[f"{case}/fit_occ"], dtype=np.float64)
    rates = np.asarray(npz[f"{case}/fit_m"], dtype=np.float64)
    study = study_parameters(str(npz[f"{case}/study"]))
    log: dict[str, Any] = {}
    arms = {"F": weighted_arm(cat, soft_mixture(cat, occ, rates), "F", study, log)}
    if cat.world in ARM_O_WORLDS:
        true_occ = np.array([float(meta[name]) for name in OCC_NAMES])
        true_rates = float(meta["background"]) * np.asarray(meta["cell_shares"])
        mix = soft_mixture(cat, true_occ, true_rates)
        arms["O"] = weighted_arm(cat, mix, "O", study, log)
    place = np.flatnonzero(show)[cat.targets]
    mix = true_mixture(cat, ev["parent"][place], ev["u"])
    local = local_exponents(cat, cat.cell, 40)
    training = cat.t[cat.targets] < cat.t_fit
    x = edges(cat, np.full(len(cat.targets), cat.k_cut, dtype=np.int64))
    fits, log["T_C0"] = own_fits(
        Problem(mix, local[cat.cell[cat.targets]], x),
        np.flatnonzero(training).astype(np.int64),
        np.flatnonzero(~training).astype(np.int64),
        False,
    )
    arms["T"] = {"cuts": {"C0": {"fit": fits}}}
    return {
        "world": cat.world,
        "n_kept": len(cat.t),
        "n_train": int(training.sum()),
        "n_test": int((~training).sum()),
        "beta_tilde": local.tolist(),
        "occ_loglik": occurrence_loglik(cat, occ, rates),
        "occ_loglik_moved": moved_logliks(cat, occ, rates),
        "observation": {
            "detected": int(seen.sum()),
            "kept": int(kept.sum()),
            "differs": {
                "detected": np.flatnonzero(seen != stored["detected"]).tolist(),
                "k": np.flatnonzero(k != stored["k"]).tolist(),
                "kept": np.flatnonzero(kept != stored["kept"]).tolist(),
            },
        },
        "arms": arms,
        "convergence": log,
    }


def full_case(npz: Any, case: str) -> dict[str, Any]:
    """The full-clock catalogue: one log-likelihood and two gains at the stored values."""
    meta = json.loads(str(npz[f"{case}/meta"]))
    text = json.loads(str(npz[f"{case}/study"]))
    par = {w: np.array(text[w], dtype=np.float64) for w in LAWS}
    del text
    arrays = {name: npz[f"{case}/{name}"] for name in ("t", "x", "y", "k")}
    cat = make_catalogue(str(meta["world"]), arrays, float(meta["bin"]), float(meta["t_fit"]))
    occ = np.asarray(npz[f"{case}/fit_occ"], dtype=np.float64)
    rates = np.asarray(npz[f"{case}/fit_m"], dtype=np.float64)
    mix = soft_mixture(cat, occ, rates)
    local = local_exponents(cat, cat.cell, 40)[cat.cell[cat.targets]]
    x = edges(cat, np.full(len(cat.targets), cat.k_cut, dtype=np.int64))
    test = np.flatnonzero(cat.t[cat.targets] >= cat.t_fit).astype(np.int64)
    pb = Problem(mix, local, x)
    g = gains(pb, test, par)
    return {
        "world": cat.world,
        "n_kept": len(cat.t),
        "n_test": len(test),
        "loglik": occurrence_loglik(cat, occ, rates),
        "G_SM": g[0],
        "G_SEP": g[1],
    }


def run(check: Path, out_dir: Path, cases: list[str] | None) -> None:
    """Every case of a check file, one answers file each."""
    out_dir.mkdir(parents=True, exist_ok=True)
    with np.load(check, allow_pickle=False) as npz:
        found = [key.split("/")[0] for key in npz.files if key.endswith("/meta")]
        for case in cases or found:
            if case not in found:
                raise SystemExit(f"{check} has no case {case}; it has {', '.join(found)}")
            began = time.process_time()
            full = f"{case}/u" not in npz.files
            answers = full_case(npz, case) if full else shortened_case(npz, case)
            path = out_dir / f"{case}.json"
            path.write_text(json.dumps(answers, allow_nan=False) + "\n", encoding="utf-8")
            spent = time.process_time() - began
            say(f"{case}: {answers['n_kept']} kept events, {spent:.1f} s of processor time")


# ------------------------------------------------------------------ self-test (SYNTHETIC)

SELF_META = {
    "A1": {"bin": 0.01, "detection": None, "error_sd": 0.0, "has_state": False},
    "A3": {"bin": 0.1, "detection": None, "error_sd": 0.1, "has_state": False},
    "A6": {"bin": 0.01, "detection": None, "error_sd": 0.0, "has_state": True},
    "R5": {"bin": 0.01, "detection": [3.6, 1.25, 0.65], "error_sd": 0.1, "has_state": False},
}
SELF_STUDY = {"2B": [0.05, -0.03, 0.2], "SM": [0.02, 0.04, -0.1], "SEP": [0.03, -0.02]}


def self_made_events(n_back: int = 330, burst: int = 45, spread: float = 25) -> dict[str, Any]:
    """SYNTHETIC and self-made: a few hundred events, not the study's generator and no catalogue."""
    rng = np.random.default_rng(np.random.SeedSequence([20270101, 115, 2, 0]))
    rows = [
        (
            float(rng.uniform(-100, 800)),
            float(rng.normal(70, spread)),
            float(rng.normal(80, spread)),
            -1,
            0,
        )
        for _ in range(n_back)
    ]
    u = [1.495 + float(rng.exponential(1 / 2.2)) for _ in rows]
    for at, size in ((400.0, 5.1), (610.0, 5.4)):  # two large events with a burst after each
        mother = len(rows)
        rows.append((at, 70.0, 80.0, -1, 0))
        u.append(size)
        for _ in range(burst):
            near = (70 + float(rng.normal(0, 2)), 80 + float(rng.normal(0, 2)))
            rows.append((at + 10 ** float(rng.uniform(-3.5, 0.5)), *near, mother, 1))
            u.append(1.495 + float(rng.exponential(1 / 2.2)))
    for mother in range(n_back):
        if rng.random() < 0.3:
            t, x, y = rows[mother][:3]
            near = (x + float(rng.normal(0, 1)), y + float(rng.normal(0, 1)))
            rows.append((t + 10 ** float(rng.uniform(-3, 1.5)), *near, mother, 1))
            u.append(1.495 + float(rng.exponential(1 / 2.2)))
    for _ in range(150):
        where = (float(rng.normal(70, spread)), float(rng.normal(80, spread)))
        rows.append((float(rng.uniform(-100, 800)), *where, -1, FILLER))
        u.append(float(rng.uniform(1.0, 1.495)))
    t = np.array([r[0] for r in rows])
    order = np.argsort(t, kind="stable")
    order = order[t[order] < 800]
    new = np.full(len(rows), -1)
    new[order] = np.arange(len(order))
    parent = np.array([new[r[3]] if r[3] >= 0 else -1 for r in rows])
    n = len(order)
    return {
        "t": t[order],
        "x": np.clip([r[1] for r in rows], 0.1, 367.9)[order],
        "y": np.clip([r[2] for r in rows], 0.1, 277.9)[order],
        "u": np.array(u)[order],
        "parent": parent[order],
        "kind": np.array([r[4] for r in rows], dtype=np.int8)[order],
        "state": rng.integers(0, 2, n).astype(np.int8),
        "det_mark": rng.random(n),
        "err_mark": rng.standard_normal(n),
    }


def self_fitted(ev: dict[str, Any], k: Ints, kept: Bools, width: float, start: Array) -> Array:
    """A maximum in the five constants with the cell rates held, for the 1 % test to pass on."""
    arrays = {name: ev[name][kept] for name in ("t", "x", "y")} | {"k": k[kept]}
    cat = make_catalogue("self-made", arrays, width, 550.0)
    rates = np.full(40, 0.01)
    found = minimize(
        lambda par: -occurrence_loglik(cat, par, rates),
        start,
        method="Nelder-Mead",
        bounds=OCC_BOX,
        options={"xatol": 1e-4, "fatol": 1e-4, "maxiter": 800},
    )
    return np.asarray(found.x, dtype=np.float64)


def self_check_file(path: Path, ev: dict[str, Any], fit: bool = True) -> None:
    """Write the self-made catalogue in the layout of check.npz, seen in five ways."""
    shares = np.full(40, 1 / 40)
    fits = {"fit": {"free": SELF_STUDY}}
    study = {"arms": {"F": {"cuts": dict.fromkeys(CUTS, fits)}, "O": {"cuts": {"C0": fits}}}}
    start = np.array([0.3, 0.9, 1e-3, 1.02, 0.02])
    data: dict[str, Any] = {}
    for world, seen_as in SELF_META.items():
        true = dict(zip(OCC_NAMES, (0.297, 0.871, 2.85e-4, 0.936, 0.005), strict=True))
        meta = seen_as | true | {"world": world, "background": 0.4, "cell_shares": shares.tolist()}
        meta |= {"t_fit": 550.0, "t_end": 800.0, "planted": None}
        detected, k, kept = observe(ev, meta)
        width = float(meta["bin"])
        occ = self_fitted(ev, k, kept, width, start) if fit else start
        arrays = ev | {"detected": detected, "k": k, "kept": kept}
        arrays |= {"fit_occ": occ, "fit_m": np.full(40, 0.01)}
        text = {"meta": json.dumps(meta), "study": json.dumps(study)}
        data |= {f"{world}/{name}": value for name, value in (arrays | text).items()}
        if world == "A1":
            data |= {f"A1full/{name}": ev[name][kept] for name in ("t", "x", "y")}
            data |= {"A1full/k": k[kept], "A1full/fit_occ": occ, "A1full/fit_m": np.full(40, 0.01)}
            data |= {"A1full/meta": text["meta"], "A1full/study": json.dumps(SELF_STUDY)}
    np.savez_compressed(path, **data)


def expect(name: str, error: float, limit: float) -> bool:
    """Say one self-test line."""
    good = error <= limit
    say(f"  {'ok  ' if good else 'FAIL'} {name}: {error:.3g} (at most {limit:g})")
    return good


def printed_two_branch(u: float, a: float, below: float, above: float) -> float:
    """F_a as formats.md prints it, in plain math; u is an excess."""
    z = (1 - math.exp(-below * a)) / below + math.exp(-below * a) / above
    if u <= a:
        return (1 - math.exp(-below * u)) / (below * z)
    return 1 - math.exp(-below * a - above * (u - a)) / (above * z)


def self_test_formulas() -> list[bool]:
    """Checks that need no catalogue."""
    good = []
    c = 0.01
    for p in (0.936, 1.0, 1.2):
        area = quad(lambda s, p=p: float(delay_density(np.float64(s), c, p)), 0, 5, points=[0.1])[0]
        want = float(delay_integral(np.float64(5.0), c, p))
        good.append(expect(f"delay density integrates to H at p = {p}", abs(area - want), 1e-9))
    for mag in (1.5, 5.0):
        one = quad(
            lambda r, m=mag: (
                2 * math.pi * r * float(distance_density(np.float64(r * r), np.float64(m), 0.02))
            ),
            0,
            50,
            points=[0.1, 1, 5],
            limit=200,
        )[0]
        good.append(expect(f"distance kernel over 50 km, magnitude {mag}", abs(one - 1), 1e-8))
    worst, jump = 0.0, 0.0
    for a, below, above in ((0.005, 1.7, 2.5), (1.3, 1.7, 2.5), (3.0, 2.9, 1.1)):
        args = tuple(np.float64(v) for v in (a, below, above))
        for u in (0.0, 0.004, 0.5, 1.3, 2.9, 3.1, 5.0):
            mine = float(two_branch_survival(np.float64(u), *args))
            worst = max(worst, abs(1 - mine - printed_two_branch(u, a, below, above)))
        sides = [
            printed_two_branch(a, a, below, above),
            1 - math.exp(-below * a) / above / args_z(a, below, above),
            1 - float(two_branch_survival(np.float64(a), *args)),
            1 - float(two_branch_survival(np.nextafter(a, 9.0), *args)),
        ]
        jump = max(jump, max(sides) - min(sides))
    good.append(expect("two-branch law against the printed form", worst, 1e-14))
    good.append(expect("two-branch law, jump at the corner", jump, 1e-14))
    # By hand: a magnitude 5 an hour before a 1.5 (plan.md, section 3: 0.97 and 0.31).
    for law, by_hand in (([4.5, 0.75, 0.2], 0.9659), ([3.6, 1.25, 0.65], 0.3081)):
        for side in (-0.002, 0.002):
            ev = {"t": np.array([0.0, 1 / 24]), "x": np.zeros(2), "y": np.zeros(2)}
            ev |= {"u": np.array([5.0, 1.5]), "det_mark": np.array([0.0, by_hand + side])}
            wrong = bool(detect(ev, law)[1]) != (side < 0)
            good.append(expect(f"detection by hand, curve {law}, side {side}", float(wrong), 0))
    # By hand: sets {0, 1, 2} by a chain, {3} too far, {4} too late; d = 1 2 3 4 5, mean 3.
    label = components(
        np.array([0.0, 0.9, 1.8, 1.8, 9.0]), np.array([0, 0.9, 1.8, 9.0, 0]), np.zeros(5)
    )
    good.append(expect("components by hand", float(label.tolist() != [0, 0, 0, 1, 2]), 0))
    se = standard_error(np.arange(1.0, 6.0), label)
    good.append(expect("standard error by hand", abs((se or 0) - math.sqrt(1.5 * 14)), 1e-12))
    return good


def args_z(a: float, below: float, above: float) -> float:
    """Z(a) as printed."""
    return (1 - math.exp(-below * a)) / below + math.exp(-below * a) / above


def self_test_bins(path: Path) -> list[bool]:
    """Bin probabilities above a raised threshold must sum to one, for every law and both shifts."""
    good = []
    with np.load(path, allow_pickle=False) as npz:
        for world in ("A3", "R5"):
            meta = json.loads(str(npz[f"{world}/meta"]))
            kept = npz[f"{world}/kept"]
            arrays = {name: npz[f"{world}/{name}"][kept] for name in ("t", "x", "y", "k")}
            cat = make_catalogue(world, arrays, float(meta["bin"]), 550.0)
            mix = soft_mixture(cat, npz[f"{world}/fit_occ"], npz[f"{world}/fit_m"])
            busy = int(np.argmin(mix.w0))
            one = Mixture(mix.w0[[busy]], [mix.w[busy]], [mix.a[busy]], [mix.mag[busy]])
            c_k = cat.k_cut + 2
            bins = np.arange(c_k, c_k + round(25 / cat.width))
            worst = 0.0
            for law, shift in (("2B", 0.0), ("2B", -0.25), ("2B", 0.25), ("SM", 0.0), ("SEP", 0.0)):
                total = 0.0
                for k in bins:
                    at = np.array([[k, k + 1, c_k]], dtype=np.float64) - cat.k_cut
                    pb = Problem(one, np.array([2.2]), at * cat.width)
                    par = np.array(SELF_STUDY[law])
                    total += math.exp(log_probability(pb, 0, law, par, shift))
                worst = max(worst, abs(total - 1))
            good.append(expect(f"{world}: bins above a cut sum to one", worst, 1e-9))
            good.append(expect(f"{world}: pruned weights sum", sum_error(pruned(mix)), 1e-12))
    return good


def sum_error(mix: Mixture) -> float:
    """Largest distance of a target's weights from a sum of one."""
    return float(max(abs(b + w.sum() - 1) for b, w in zip(mix.w0, mix.w, strict=True)))


def self_test_answers(out_dir: Path) -> list[bool]:
    """Weight sums, convergence from several starts, and what each cut left, from the answers."""
    good = []
    for world in SELF_META:
        answers = json.loads((out_dir / f"{world}.json").read_text(encoding="utf-8"))
        arms = answers["arms"]
        worst = max(a["largest_error_of_weight_sum"] for n, a in arms.items() if n != "T")
        good.append(expect(f"{world}: weights sum to one", worst, 1e-12))
        logs = [
            (f"{k}/{w}", v) for k, per in answers["convergence"].items() for w, v in per.items()
        ]
        alone = [name for name, entry in logs if entry["starts_at_best"] < 2]
        good.append(expect(f"{world}: fits only one start reached {alone}", float(len(alone)), 0))
        short = {
            n: round(e["zero_start_short"], 4) for n, e in logs if e["zero_start_short"] > 1e-6
        }
        say(f"       {world} nats by which the start at zero ended in a lower maximum: {short}")
        for key, limit in (("start_gap", 1e-4), ("loop_gap", 1e-8)):
            name, entry = max(logs, key=lambda item, key=key: item[1][key])
            good.append(expect(f"{world}: {key}, worst at {name}", entry[key], limit))
        left = {c: (e["n_train"], len(e["test"])) for c, e in arms["F"]["cuts"].items()}
        say(f"       {world} (training, test) left by each cut: {left}")
        sits = arms["F"]["cuts"]["C0"]["at_study_fit"]["classes"]
        say(f"       {world} targets in each class: { ({n: v[1] for n, v in sits.items()}) }")
    return good


def self_study_files(check: Path, out_dir: Path, work: Path) -> None:
    """Two more check files: one whose study answers are the reference's own, one spoilt."""
    with np.load(check, allow_pickle=False) as npz:
        data = {key: npz[key] for key in npz.files}
    same, wrong = dict(data), dict(data)
    for case in [*SELF_META, "A1full"]:
        answers = json.loads((out_dir / f"{case}.json").read_text(encoding="utf-8"))
        if case == "A1full":
            answers |= SELF_STUDY
        same[f"{case}/study"] = json.dumps(answers)
        if case == "A1full":
            answers["G_SM"] += 2e-6
        else:
            c0 = answers["arms"]["F"]["cuts"]["C0"]
            c0["at_study_fit"]["d_sm"][3] += 2e-9
            c0["fit"]["free"]["2B"][2] += 0.003
            answers["arms"]["F"]["cuts"]["C1"]["C_k"][0] += 1
        wrong[f"{case}/study"] = json.dumps(answers)
    np.savez_compressed(work / "check_same.npz", **same)
    np.savez_compressed(work / "check_wrong.npz", **wrong)


def self_test(work: Path) -> bool:
    """The whole reference on a SYNTHETIC catalogue made here, and the checks of its parts."""
    work.mkdir(parents=True, exist_ok=True)
    say("self-test on a SYNTHETIC, self-made catalogue (not the study's generator)")
    good = self_test_formulas()
    check = work / "check.npz"
    self_check_file(check, self_made_events())
    good += self_test_bins(check)
    run(check, work / "answers", None)
    good += self_test_answers(work / "answers")
    self_study_files(check, work / "answers", work)
    say(f"self-test: {sum(good)} of {len(good)} checks passed")
    return all(good)


def main() -> int:
    """Command line."""
    parser = argparse.ArgumentParser(description="Slow reference, SYNTHETIC check cases only.")
    parser.add_argument("check", nargs="?", type=Path)
    parser.add_argument("out_dir", nargs="?", type=Path)
    parser.add_argument("--cases", nargs="+")
    parser.add_argument("--self-test", type=Path, metavar="WORK_DIR")
    args = parser.parse_args()
    if args.self_test is not None:
        return 0 if self_test(args.self_test) else 1
    if args.check is None or args.out_dir is None:
        parser.error("CHECK_NPZ and OUT_DIR are needed")
    run(args.check, args.out_dir, args.cases)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""The checks that the old map's program has to pass before any judged seed. SYNTHETIC.

``experiments/_old-map-aftershocks/plan.md`` section 8 declares K1 to K6 (ADR-0121, proposed)::

    python -m rupture.pipelines.old_map_checks K1 --out FILE
    python -m rupture.pipelines.old_map_checks K4 --slow SLOW.py --out FILE

Each adds its result to the file. ``SLOW.py`` is the second program, written from the plan by
somebody who had not seen this one; it is kept as text beside the plan.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy import stats

from rupture.pipelines.old_map_models import (
    LEAST_SHARE,
    MODELS,
    WAYS,
    Between,
    Fits,
    Numbers,
    Past,
    PastMap,
    bracket,
    circle_means,
    clouds_at,
    fit_all,
    make_maps,
    score,
    score_truth,
    spread_shares,
    true_means,
)
from rupture.pipelines.old_map_run import truth_numbers
from rupture.pipelines.old_map_tests import case_terms, find_cases, kept_places
from rupture.pipelines.old_map_worlds import (
    CHECKS,
    CLOUDS,
    SIDE,
    WORLDS,
    Catalogue,
    draw,
    generator,
    share_inside,
)

FloatArray = npt.NDArray[np.float64]
EXACT = ("round", "middling", "lot", "stretched", "loaded")
PASSES = 1e-3
CELL = 1.0
MIDDLES: FloatArray = np.asarray(np.arange(0.5 * CELL, SIDE, CELL), np.float64)
GIVEN = Numbers(0.02, np.array([0.3, 0.3, 0.15, 0.1, 0.1, 0.05]), 0.7, 1.2, 0.012, 1.25, 1.8, 0.65,
                0.7)  # fmt: skip


def _true_grid(c: Catalogue, j: int, law: Numbers) -> FloatArray:
    """The true rate a km² just before event ``j``, at the middles of cells of 1 km."""
    guide, source = c.hidden.guide[0], c.hidden.background[0]
    gx, gy = (a.ravel() for a in np.meshgrid(MIDDLES, MIDDLES, indexing="ij"))
    out = law.mu * source.density(gx, gy)
    k, x, y = c.bins[:j], c.x[:j], c.y[:j]
    amount = law.each[k] * law.rate(c.times[j] - c.times[:j])
    for i in np.flatnonzero(amount > 1e-6 * amount.sum()):
        dx, dy, w = gx - x[i], gy - y[i], law.clouds[k[i]]
        if c.world.stretched:
            way, far = float(guide.nearest(x[i : i + 1], y[i : i + 1])[0]), law.sizes[k[i]]
            for point in (-4.0, -2.0, 0.0, 2.0, 4.0):
                ex, ey = dx - point * far * math.cos(way), dy - point * far * math.sin(way)
                out += amount[i] / 5.0 * (clouds_at(ex * ex + ey * ey) @ w)
            continue
        zone = amount[i] * (clouds_at(dx * dx + dy * dy) @ w)
        if c.world.follows and amount[i] > 1e-3 * amount.sum():
            r = np.hypot(dx, dy)
            radii = np.exp(np.linspace(math.log(0.2), math.log(142.0), 160))
            at = np.full(radii.size, x[i]), np.full(radii.size, y[i])
            means = true_means(guide, *at, radii)
            means[means == 0.0] = 1.0
            lean = guide.density(gx, gy) / np.interp(np.log(r), np.log(radii), means)
            zone = zone * (1.0 - c.world.follows + c.world.follows * lean)
        out += zone
    return np.asarray(out.reshape(MIDDLES.size, MIDDLES.size))


def _ranks(rate: FloatArray, x: float, y: float) -> tuple[float, float]:
    """The chance of a lower column, then of a lower row in that column."""
    out, i = [], min(int(x / CELL), MIDDLES.size - 1)
    for mass, at in ((rate.sum(axis=1), x), (rate[i], y)):
        edge = np.concatenate(([0.0], np.cumsum(mass))) / mass.sum()
        out.append(float(np.interp(at / CELL, np.arange(edge.size), edge)))
    return out[0], out[1]


def k1(catalogues: int = 40, events: int = 800, places: int = 3) -> dict[str, Any]:
    """Waits are exponential under the true law, and places even on 0 to 1."""
    out: dict[str, Any] = {}
    for world in EXACT:
        waits, across, up = [], [], []
        for index in range(catalogues):
            c = draw(generator(CHECKS, world, events, index), world, events)
            law = truth_numbers(c.world)
            waits.append(score_truth(c, law, events - 100)[:, 3])
            for j in range(events - places, events):
                a, b = _ranks(_true_grid(c, j, law), float(c.x[j]), float(c.y[j]))
                across.append(a)
                up.append(b)
        whole = np.concatenate(waits)
        p = [float(stats.kstest(whole, "expon").pvalue),
             float(stats.kstest(across, "uniform").pvalue),
             float(stats.kstest(up, "uniform").pvalue)]  # fmt: skip
        out[world] = {"mean wait": float(whole.mean()), "p": p, "waits": whole.size,
                      "places": len(up)}  # fmt: skip
    out["passes"] = all(min(out[w]["p"]) > PASSES for w in EXACT)
    return out


def k2(parents: int = 200) -> dict[str, Any]:
    """Zones integrate to the round zone's share, and no lean is ``map`` to the bit."""
    c = draw(generator(CHECKS, "lot", 1000, 0), "lot", 1000)
    past, rng = Past.of(c), generator(CHECKS, "lot", 1000, 1)
    law = replace(GIVEN, extra=1.0)
    maps, grown = make_maps(past, GIVEN, ratio=False), PastMap((1.0, 2.0, 4.0, 8.0, 16.0))
    for j in range(600):
        grown.add(float(c.x[j]), float(c.y[j]), float(maps.chances[j]))
    grid = grown.grid(GIVEN.mix)
    x, y = rng.random(parents) * SIDE, rng.random(parents) * SIDE
    x[:4], y[:4] = (0.5, 99.5, 0.5, 99.5), (0.5, 0.5, 99.5, 99.5)
    x[4:60], y[4:60] = c.x[600:656], c.y[600:656]
    k = rng.integers(0, 30, parents)
    at, weight = np.polynomial.legendre.leggauss(8)
    fine = (np.arange(200)[:, None] * 0.5 + 0.25 * (at + 1.0)).ravel()
    heavy = np.tile(0.25 * weight, 200)
    gx, gy = (a.ravel() for a in np.meshgrid(fine, fine, indexing="ij"))
    size, between = np.outer(heavy, heavy).ravel(), Between(gx, gy)
    here, worst = between(grid), {"oldmap": 0.0, "stretch": 0.0}
    for i in range(parents):
        r2 = (gx - x[i]) ** 2 + (gy - y[i]) ** 2
        near = np.sqrt(r2)
        share = float(share_inside(x[i], y[i], CLOUDS) @ law.clouds[k[i]])
        lean = bracket(here, circle_means(grid, float(x[i]), float(y[i])), near)
        zone = clouds_at(r2) @ law.clouds[k[i]]
        worst["oldmap"] = max(worst["oldmap"], abs(float((zone * lean) @ size) - share))
        if i % 10 == 0:
            one = Past(np.zeros(2), np.array([k[i], 0]), np.array([x[i], 50.0]),
                       np.array([y[i], 50.0]), np.ones(2, np.bool_))  # fmt: skip
            way = float(rng.random()) * math.pi
            out = np.zeros(gx.size)
            for point in (-2.0, -1.0, 0.0, 1.0, 2.0):
                far = point * 2.0 * law.sizes[k[i]]
                ex, ey = gx - x[i] - far * math.cos(way), gy - y[i] - far * math.sin(way)
                out += 0.2 * (
                    clouds_at(ex * ex + ey * ey) @ (law.clouds[k[i]] * _scale(one, law, way))
                )
            worst["stretch"] = max(worst["stretch"], abs(float(out @ size) - share))
    fits = Fits({"map": GIVEN, "oldmap": GIVEN, "stretch": GIVEN, "round": GIVEN})
    rows = score(past, fits, 700, ("map", "oldmap", "stretch"))
    same = all(np.array_equal(rows["map"], rows[m]) for m in ("oldmap", "stretch"))
    return {**worst, "same bits": same, "passes": same and max(worst.values()) < 0.002}


def _scale(one: Past, law: Numbers, way: float) -> FloatArray:
    """The factor that gives each stretched cloud the round one's share inside."""
    shares, turn = spread_shares(one, law.sizes, 2.0)[0], way * WAYS / math.pi
    low = int(turn)
    there = (low + 1 - turn) * shares[low] + (turn - low) * shares[low + 1]
    return np.asarray(share_inside(one.x[0], one.y[0], CLOUDS) / there)


def k3(catalogues: int = 20, events: int = 2000, last: int = 500) -> dict[str, Any]:
    """Told the structure, the share that follows it is found."""
    out: dict[str, Any] = {}
    for world in ("little", "middling", "lot"):
        found = []
        for index in range(catalogues):
            c = draw(generator(CHECKS, world, events, index), world, events)
            rows = score_truth(c, truth_numbers(c.world), events - last)
            flat = np.exp(rows[:, 2] - rows[:, 1])  # round over true
            gain = (1.0 - flat) / c.world.follows
            tries = np.linspace(0.0, 1.0, 1001)
            total = np.log(np.maximum(flat + tries[:, None] * gain, 1e-300)).sum(axis=1)
            found.append(total)
        each = [float(np.linspace(0.0, 1.0, 1001)[int(np.argmax(t))]) for t in found]
        mean = float(np.mean(each))
        out[world] = {"mean": mean, "error": float(stats.sem(each))}
    out["passes"] = all(abs(out[w]["mean"] - WORLDS[w].follows) < 0.03 for w in out)
    return out


def _load(path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location("slow", path)
    if spec is None or spec.loader is None:
        msg = f"cannot load {path}"
        raise ImportError(msg)
    made = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(made)
    return made


def as_numbers(law: Numbers) -> dict[str, Any]:
    """A law in the words of the second program."""
    return {"mu": law.mu, "a": law.mix, "n": law.branching, "alpha": law.alpha, "c": law.c,
            "p": law.p, "d0": law.d, "growth": law.growth, "rho": law.tail, "lam": law.extra,
            "sigma": law.extra, "s": law.spacing, "W": law.near}  # fmt: skip


def k4(slow: Path) -> dict[str, Any]:
    """The second program gives the same scores, cases, chances and true law."""
    other, out = _load(slow), {}
    laws = {"map": replace(GIVEN, mu=0.025, tail=0.65), "oldmap": replace(GIVEN, extra=0.45),
            "stretch": replace(GIVEN, extra=0.6, spacing=2.0, near=3.0),
            "round": replace(GIVEN, mix=np.array([0.35, 0.65]))}  # fmt: skip
    for world in ("middling", "leaning", "nodes"):
        c = draw(generator(CHECKS, world, 500, 0), world, 500)
        past, base = Past.of(c), laws["map"]
        mine = score(past, Fits(laws), 440)
        for name in MODELS:
            theirs = other.score(name, c.times, c.bins, c.x, c.y, 440, as_numbers(laws[name]),
                                 as_numbers(base))  # fmt: skip
            out[f"{world} {name}"] = float(np.abs(mine[name] - theirs).max())
        clean = Past.of(c, kept_places(c.x, c.y))
        first, stated = 100, c.world.stated
        cases = find_cases(clean, stated, first=first)
        listed = other.mirror_cases(c.times, c.bins, c.x, c.y, first, stated)
        same = [tuple(a) for a in cases.tolist()] == [tuple(int(v) for v in a) for a in listed]
        out[f"{world} cases differ"] = float(not same)
        if not same:
            continue
        terms = case_terms(clean, base, cases)
        args = (c.times, c.bins, c.x, c.y, as_numbers(base), first, stated)
        theirs = other.mirror_terms(*args)
        for pull, follows in (((1.0, 0.0, 1.0), 0.0), ((3.0, -1.2, 0.4), 0.55)):
            matrix = np.array([[pull[0], pull[1]], [pull[1], pull[2]]])
            there = np.asarray(other.mirror_chance(theirs, matrix, follows))
            gap = np.abs(terms.chance(np.array(pull), follows) - there).max()
            out[f"{world} chance {follows:g}"] = float(gap)
        out[f"{world} circle"] = float(np.abs(terms.above - np.array(other.circle(*args))).max())
        out[f"{world} number of cases"] = float(cases.shape[0])
    for world in ("lot", "stretched", "loaded"):
        c = draw(generator(CHECKS, world, 300, 0), world, 300)
        rows = score_truth(c, truth_numbers(c.world), 270)
        guide, source = c.hidden.guide[0], c.hidden.background[0]
        columns = (guide.x, guide.y, guide.length, guide.way)
        truth = {"mu": c.world.background, "lam": c.world.follows, "stretched": c.world.stretched,
                 "faults": np.column_stack((*columns, guide.weight)),
                 "background faults": np.column_stack((*columns, source.weight))}  # fmt: skip
        if world == "loaded":
            s = other.structure(truth["background faults"], c.x, c.y)
            out["loaded structure"] = float(np.abs(np.log(s / source.density(c.x, c.y))).max())
            continue
        theirs = other.true_where(c.times, c.bins, c.x, c.y, 270, truth)
        out[f"{world} truth"] = float(np.abs(rows[:, :2] - np.asarray(theirs)[:, :2]).max())
    loose = [k for k in out if "truth" in k or "structure" in k]
    tight = [k for k in out if k not in loose and "number" not in k]
    out["passes"] = bool(max(out[k] for k in tight) < 1e-6 and max(out[k] for k in loose) < 1e-3)
    return out


def k5() -> dict[str, Any]:
    """With later events changed, every earlier score keeps its bits."""
    c = draw(generator(CHECKS, "middling", 500, 1), "middling", 500)
    laws = {"map": GIVEN, "oldmap": replace(GIVEN, extra=0.5),
            "stretch": replace(GIVEN, extra=0.6, spacing=2.0, near=3.0),
            "round": replace(GIVEN, mix=np.array([0.35, 0.65]))}  # fmt: skip
    past, rng = Past.of(c), generator(CHECKS, "middling", 500, 2)
    whole, same = score(past, Fits(laws), 300), True
    terms = case_terms(past, GIVEN, find_cases(past, 1.0, first=100))
    for cut in (330, 400, 460):
        t, k, x, y = past.t.copy(), past.k.copy(), past.x.copy(), past.y.copy()
        t[cut:] = t[cut - 1] + np.cumsum(rng.exponential(9.0, t.size - cut))
        k[cut:], x[cut:] = rng.integers(0, 40, k.size - cut), rng.random(k.size - cut) * SIDE
        y[cut:] = rng.random(k.size - cut) * SIDE
        other = Past(t, k, x, y, past.kept)
        rows = score(other, Fits(laws), 300)
        same &= all(np.array_equal(rows[m][: cut - 300], whole[m][: cut - 300]) for m in MODELS)
        then = case_terms(other, GIVEN, find_cases(other, 1.0, first=100))
        a, b = terms.cases[:, 1] < cut, then.cases[:, 1] < cut
        pull = np.array([1.0, 0.2, 2.0])
        same &= np.array_equal(terms.some(a).chance(pull, 0.4), then.some(b).chance(pull, 0.4))
        same &= np.array_equal(terms.above[a], then.above[b])
    return {"same bits": bool(same), "passes": bool(same)}


def k6(catalogues: int = 10) -> dict[str, Any]:
    """What dropping small pairs in the fit changes in WHERE."""
    gaps = []
    for index in range(catalogues):
        c = draw(generator(CHECKS, "middling", 800, index), "middling", 800, 400)
        past = Past.of(c)
        rows = [score(past, fit_all(past.first(400), least=least), 400)
                for least in (LEAST_SHARE, 0.0)]  # fmt: skip
        gaps.append([float((rows[0][m] - rows[1][m])[:, 1].mean()) for m in MODELS])
    mean = np.mean(gaps, axis=0)
    return {**dict(zip(MODELS, mean.tolist(), strict=True)),
            "passes": bool(np.abs(mean).max() < 0.002)}  # fmt: skip


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SYNTHETIC: checks of the old map's program")
    parser.add_argument("check", choices=("K1", "K2", "K3", "K4", "K5", "K6"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--slow", type=Path)
    args = parser.parse_args(argv)
    checks: dict[str, Callable[[], dict[str, Any]]] = {
        "K1": k1, "K2": k2, "K3": k3, "K5": k5, "K6": k6, "K4": lambda: k4(args.slow),
    }  # fmt: skip
    if args.check == "K4" and args.slow is None:
        parser.error("K4 needs --slow")
    found = checks[args.check]()
    held = json.loads(args.out.read_text(encoding="utf-8")) if args.out.exists() else {}
    held[args.check] = found
    args.out.write_text(json.dumps(held, indent=1) + "\n", encoding="utf-8")
    return 0 if found["passes"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

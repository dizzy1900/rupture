"""Do later events fall where earthquakes fell before, beyond distance? Three tests. SYNTHETIC.

``experiments/_old-map-aftershocks/plan.md`` section 6 declares them (ADR-0121, proposed). Cases are
chosen without looking at direction. ``circle`` is the draft, a coin that is not fair. ``mirror``
compares the map at the event with the map straight opposite, through the parent, and allows for the
stated location error. ``mirror-pull`` fits the pull of location errors instead of assuming it.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, fields

import numpy as np
import numpy.typing as npt
from scipy.optimize import minimize
from scipy.stats import binom, norm

from rupture.pipelines.old_map_models import (
    RING,
    WIDTHS,
    Between,
    Numbers,
    Past,
    PastMap,
    bracket,
    circle_means,
    clouds_at,
    fit_map,
    triggered,
)
from rupture.pipelines.old_map_worlds import SIDE, inside

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]

# Declared in the plan. Do not edit after the judged run.
FITTED = 400
"""The first events give round ETAS and the map's weights; cases come later."""
AROUND, QUIET_DAYS, OPEN_DAYS = 30.0, 30.0, 10.0
ERRORS = 3.0
LEVEL = 0.02
GAIN = float(norm.isf(LEVEL) ** 2)
LOOSE = 2.0
"""Standard deviation of each number of the pull about the stated one, in stated variances."""
STEP_KM = 1.0


def kept_places(x: FloatArray, y: FloatArray) -> npt.NDArray[np.bool_]:
    """False for a place recorded twice or more, which is taken for a default place."""
    _, back, count = np.unique(np.stack((x, y)), axis=1, return_inverse=True, return_counts=True)
    return np.asarray(count[back.ravel()] == 1)


def find_cases(past: Past, stated: float, errors: float = ERRORS, first: int = FITTED) -> IntArray:
    """Pairs (opener of a family, its first later event) by the case rule, ``(cases, 2)``."""
    t, x, y, n = past.t, past.x, past.y, past.t.size
    openers = []
    for i in range(n):
        since = int(np.searchsorted(t, t[i] - QUIET_DAYS))
        if past.kept[i] and not np.any(np.hypot(x[since:i] - x[i], y[since:i] - y[i]) < AROUND):
            openers.append(i)
    heads, out = np.array(openers, np.int64), []
    for i in openers:
        until = int(np.searchsorted(t, t[i] + OPEN_DAYS, side="right"))
        r = np.hypot(x[i + 1 : until] - x[i], y[i + 1 : until] - y[i])
        found = np.flatnonzero((r >= errors * stated) & (r <= AROUND) & past.kept[i + 1 : until])
        if not found.size:
            continue
        j = i + 1 + int(found[0])
        ox, oy = 2.0 * x[i] - x[j], 2.0 * y[i] - y[j]
        if j < first or not inside(np.array(ox), np.array(oy)):
            continue
        others = heads[(heads != i) & (heads < j) & (t[heads] + OPEN_DAYS >= t[j])]
        near = np.minimum(np.hypot(x[others] - x[j], y[others] - y[j]),
                          np.hypot(x[others] - ox, y[others] - oy))  # fmt: skip
        if not np.any(near < AROUND):
            out.append((i, j))
    return np.array(out, np.int64).reshape(-1, 2)


@dataclass(frozen=True)
class Terms:
    """What the tests need of each case. Columns: the point hit, the point opposite."""

    cases: IntArray
    above: FloatArray
    """Share of the circle's points inside the square where the map is below its value here."""
    map_there: FloatArray
    """``b_i`` at both points, from before the parent."""
    lean: FloatArray
    """``b_i / B_i(r)`` at both points."""
    rest: FloatArray
    """Background and every other family, as a rate a km² at both points just before the event."""
    step: FloatArray
    """From the parent to the event, km."""
    slope: FloatArray
    """Gradient of ``ln b_i`` at the parent, 1/km."""
    amount: FloatArray
    """Direct aftershocks a day of the parent at the time of the event."""
    clouds: FloatArray
    """Share of each cloud in the parent's zone."""

    def some(self, which: npt.NDArray[np.bool_] | slice) -> Terms:
        """Some of the cases."""
        return Terms(*(getattr(self, f.name)[which] for f in fields(self)))

    def own(self, pull: FloatArray) -> FloatArray:
        """The parent's zone, moved by ``pull @ slope``, at both points: a rate a km²."""
        matrix = np.array([[pull[0], pull[1]], [pull[1], pull[2]]])
        moved = self.slope @ matrix
        size, most = np.hypot(*moved.T), 0.5 * np.hypot(*self.step.T)
        moved *= np.minimum(1.0, most / np.maximum(size, 1e-300))[:, None]
        out = []
        for sign in (1.0, -1.0):
            gap = sign * self.step - moved
            zone = np.einsum("ic,ic->i", clouds_at((gap**2).sum(axis=1)), self.clouds)
            out.append(self.amount * zone)
        return np.stack(out, axis=1)

    def rates(self, pull: FloatArray, follows: float) -> FloatArray:
        return np.asarray(
            self.rest + self.own(pull) * (1.0 - follows + follows * self.lean), np.float64
        )

    def chance(self, pull: FloatArray, follows: float) -> FloatArray:
        """Chance that the point hit was hit, and not the one opposite."""
        rates = self.rates(pull, follows)
        return np.asarray(rates[:, 0] / rates.sum(axis=1))


def case_terms(past: Past, base: Numbers, cases: IntArray) -> Terms:
    """One walk through the catalogue, with the map as it stood before each event."""
    n = past.t.size
    trig, at = triggered(past, base, range(n)), Between(past.x, past.y)
    clouds, each, grown = base.clouds, base.each, PastMap(WIDTHS)
    opens: dict[int, list[int]] = {}
    comes: dict[int, list[int]] = {}
    for c, (i, j) in enumerate(cases):
        opens.setdefault(int(i), []).append(c)
        comes.setdefault(int(j), []).append(c)
    m, opener, j = cases.shape[0], cases[:, 0], cases[:, 1]
    step = np.stack((past.x[j] - past.x[opener], past.y[j] - past.y[opener]), axis=1)
    there = np.stack((past.x[opener, None] + step[:, :1] * [1.0, -1.0],
                      past.y[opener, None] + step[:, 1:] * [1.0, -1.0]), axis=2)  # fmt: skip
    above, map_there, lean = np.empty(m), np.empty((m, 2)), np.empty((m, 2))
    rest, slope = np.empty((m, 2)), np.empty((m, 2))
    for e in range(n):
        if e in opens:
            grid = grown.grid(base.mix)
            means = circle_means(grid, float(past.x[e]), float(past.y[e]))
        for c in opens.get(e, []):
            map_there[c] = Between(there[c, :, 0], there[c, :, 1])(grid)
            r = np.full(2, math.hypot(*step[c]))
            lean[c] = bracket(map_there[c], means, r)
            way = RING[:, 0] / np.hypot(*RING[:, 0])
            px, py = past.x[e] + r[0] * way[0], past.y[e] + r[0] * way[1]
            within = inside(px, py)
            above[c] = np.mean(Between(px[within], py[within])(grid) < map_there[c, 0])
            for axis in range(2):
                ends = np.array([[past.x[e], past.y[e]]] * 2)
                ends[:, axis] = np.clip(ends[:, axis] + [STEP_KM, -STEP_KM], 0.0, SIDE)
                high, low = np.log(Between(ends[:, 0], ends[:, 1])(grid))
                slope[c, axis] = (high - low) / (ends[0, axis] - ends[1, axis])
        for c in comes.get(e, []):
            steady = base.mu * (base.mix @ grown.parts(Between(there[c, :, 0], there[c, :, 1])))
            k, amount = past.k[:e], each[past.k[:e]] * base.rate(past.t[e] - past.t[:e])
            amount[opener[c]] = 0.0
            for side in range(2):
                square = ((there[c, side, 0] - past.x[:e]) ** 2
                          + (there[c, side, 1] - past.y[:e]) ** 2)  # fmt: skip
                zone = np.einsum("ic,ic->i", clouds_at(square), clouds[k])
                rest[c, side] = steady[side] + float(amount @ zone)
        if past.kept[e]:
            steady_here = base.mu * float(base.mix @ grown.parts(at, e))
            grown.add(float(past.x[e]), float(past.y[e]), steady_here / (steady_here + trig[e]))
    amount = each[past.k[opener]] * base.rate(past.t[j] - past.t[opener])
    return Terms(cases, above, map_there, lean, rest, step, slope, amount, clouds[past.k[opener]])


def _stated(stated: float) -> FloatArray:
    return np.array([stated**2, 0.0, stated**2])


def circle_test(terms: Terms) -> dict[str, float]:
    n, hits = terms.above.size, int((terms.above > 0.5).sum())
    return {"cases": n, "hits": hits, "p": float(binom.sf(hits - 1, n, 0.5)) if n else 1.0}


def mirror_test(terms: Terms, stated: float) -> dict[str, float]:
    """Sides counted, against coins bent by the background, older families and the stated error."""
    chance = terms.chance(_stated(stated), 0.0)
    differ = terms.map_there[:, 0] != terms.map_there[:, 1]
    hit = terms.map_there[:, 0] > terms.map_there[:, 1]
    dense = np.where(hit, chance, 1.0 - chance)[differ]
    n, hits = int(differ.sum()), int(hit[differ].sum())
    spread = math.sqrt(float((dense * (1.0 - dense)).sum())) if n else 0.0
    z = (hits - float(dense.sum())) / spread if spread > 0.0 else 0.0
    return {"cases": n, "hits": hits, "expected": float(dense.sum()), "p": float(norm.sf(z))}


def pull_test(terms: Terms, stated: float) -> dict[str, float]:
    """The likelihood ratio of a share that follows the map, with the pull fitted beside it."""
    if not terms.step.shape[0]:
        return {"cases": 0, "gain": 0.0, "follows": 0.0, "p": 1.0}
    told, scale = _stated(stated), LOOSE * stated**2

    def cost(z: FloatArray) -> float:
        chance = terms.chance(told + scale * z[:3], float(z[3]))
        return 0.5 * float(z[:3] @ z[:3]) - float(np.log(chance).sum())

    def best(begin: FloatArray, top: float) -> tuple[float, FloatArray]:
        found = minimize(cost, begin, method="L-BFGS-B",
                         bounds=[(-6.0, 6.0)] * 3 + [(0.0, top)])  # fmt: skip
        return float(found.fun), np.asarray(found.x, np.float64)

    none, at = best(np.zeros(4), 0.0)
    tries = [best(np.append(at[:3], start), 1.0) for start in (0.05, 0.5)]
    some, free = min(tries, key=lambda a: a[0])
    gain = max(2.0 * (none - some), 0.0)
    pull = told + scale * at[:3]
    return {
        "cases": terms.step.shape[0], "gain": gain, "follows": float(free[3]),
        "pull_xx": float(pull[0]), "pull_xy": float(pull[1]), "pull_yy": float(pull[2]),
        "p": float(norm.sf(math.sqrt(gain))) if free[3] > 0.0 else 1.0,
    }  # fmt: skip


def run_tests(past: Past, stated: float, base: Numbers | None = None,
              errors: float = ERRORS) -> tuple[Terms, dict[str, dict[str, float]]]:  # fmt: skip
    """All three tests on one catalogue. ``past.kept`` has to mark default places already."""
    if base is None:
        loss, z = fit_map(past.first(FITTED))
        base = loss.numbers(z)
    terms = case_terms(past, base, find_cases(past, stated, errors))
    return terms, {"circle": circle_test(terms), "mirror": mirror_test(terms, stated),
                   "mirror-pull": pull_test(terms, stated)}  # fmt: skip

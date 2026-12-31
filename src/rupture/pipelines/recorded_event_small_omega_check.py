"""Check the Omori integral where omega is near zero (ADR-0098). SYNTHETIC rows only.

The marks were declared in ADR-0098 in ``7359673``, before the repair; the constants repeat them::

    python -m rupture.pipelines.recorded_event_small_omega_check --part values --out a.json
    python -m rupture.pipelines.recorded_event_small_omega_check --part slopes --out b.json
    python -m rupture.pipelines.recorded_event_small_omega_check --part fits --out c.json

The same commands run on the engine as it stood before the repair give the evidence file's "before".
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import math
import sys
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache, partial
from itertools import product
from pathlib import Path
from typing import Any

import mpmath as mp  # type: ignore[import-untyped]
import numpy as np
import numpy.typing as npt

from rupture.pipelines import recorded_event_gradient_check as slopes_check
from rupture.scoring.recorded_event import fast, gradient, kernels
from rupture.scoring.recorded_event.model import plain_etas, recorded_event_etas_i
from rupture.scoring.recorded_event.synthetic import simulate

FloatArray = npt.NDArray[np.float64]

SWITCH = 1e-4
JUST_BELOW = math.nextafter(SWITCH, 0.0)
TINY = (1e-300, 1e-200, 1e-100, 1e-50, 1e-30, 1e-20, 1e-18, 1e-17, 3e-17, 1e-16, 3e-16)
DECADES = tuple(float(f"1e-{k}") for k in range(15, 4, -1))
REST = (3e-5, 9.9e-5, JUST_BELOW, SWITCH, 1.01e-4, 3e-4, 1e-3, 1e-2, 0.1, 0.5, 0.89)
SIZES = (*TINY, *DECADES, *REST)
OMEGAS = (*(-w for w in reversed(SIZES)), 0.0, *SIZES, 0.98)
CS = (1e-8, 1e-5, 1e-3, 1e-2, 0.1, 1.0, 10.0, 100.0)
TAUS = (1.0, 10.0, 100.0, 1e3, 1e4, 1e6, 1e8)
DELAYS = (0.0, *(float(f"1e{k}") for k in range(-6, 6)))
STARTS_AT = (0.0, 1e-3, 1.0, 100.0, 1e4)
LENGTHS = tuple(float(f"1e{k}") for k in range(-9, 5))
FARTHEST = 100.0
"""An interval of the mass check begins at most this many ``tau`` after ``-c``."""

MARKS = {
    "normaliser": (1e-11, 1e-9, 1e-7),
    "cdf": (1e-11, 1e-9, 1e-7),
    "mass": (1e-9, 1e-7, None),
    "slopes_direct": (1e-9, None, None),
    "slope_mixture": (1e-7, 1e-7, 1e-7),
}
"""Inside the region; outside it where ``c / tau`` (for the mass ``(a + c) / tau``) is at most 1;
outside it elsewhere."""

SCORE_OMEGAS = (-3e-5, -1e-12, 0.0, 1e-16, 1e-12, 1e-9, 3e-5, 1e-4)
FIT_CATALOGUES = 4
FIT_OMEGAS = (-0.3, 0.3, 1e-16, 1e-10)
LINE = 1e-3
LINE_VALUE, LINE_SLOPE = 1e-9, 1e-5


# --------------------------------------------------------------------------- the reference
DIGITS, PANEL_NODES = 40, 30
FIRST, LAST = -78, 12
"""Panels of half a unit in ``y`` run from ``exp(-39)`` = 1e-17 to ``exp(6)`` = 403. Beyond is less
than ``exp(-300)`` of anything measured from ``x`` = 100."""


@lru_cache(maxsize=1)
def _gauss() -> tuple[tuple[Any, Any], ...]:
    """Gauss-Legendre nodes and weights, polished from double precision by Newton's method."""

    def legendre(t: Any) -> tuple[Any, Any]:
        before, now = mp.mpf(1), t
        for k in range(2, PANEL_NODES + 1):
            before, now = now, ((2 * k - 1) * t * now - (k - 1) * before) / k
        return now, PANEL_NODES * (t * now - before) / (t * t - 1)

    out = []
    for start in np.polynomial.legendre.leggauss(PANEL_NODES)[0]:
        t = mp.mpf(float(start))
        for _ in range(5):
            value, slope = legendre(t)
            t -= value / slope
        out.append((t, 2 / ((1 - t * t) * legendre(t)[1] ** 2)))
    return tuple(out)


@lru_cache(maxsize=40_000)
def _nodes(low: Any, high: Any) -> list[tuple[Any, Any]]:
    """``y`` and ``weight * exp(-exp(y))`` for one panel."""
    half = (high - low) / 2
    places = [(low + half * (1 + t), w * half) for t, w in _gauss()]
    return [(y, w * mp.exp(-mp.exp(y))) for y, w in places]


def _panel(omega: float, low: Any, high: Any) -> tuple[Any, Any]:
    terms = [(y, w * mp.exp(-mp.mpf(omega) * y)) for y, w in _nodes(low, high)]
    return mp.fsum(t for _, t in terms), mp.fsum(y * t for y, t in terms)


@lru_cache(maxsize=4)
def _above(omega: float) -> dict[int, tuple[Any, Any]]:
    """The integrals from ``y = k / 2`` up to :data:`LAST`, for every ``k``."""
    out = {LAST: (mp.mpf(0), mp.mpf(0))}
    for k in range(LAST - 1, FIRST - 1, -1):
        value, first = _panel(omega, mp.mpf(k) / 2, mp.mpf(k + 1) / 2)
        out[k] = (out[k + 1][0] + value, out[k + 1][1] + first)
    return out


def reference(omega: float, x: Any, upto: Any = None) -> tuple[Any, Any]:
    """``integral exp(-omega * y - exp(y)) dy`` from ``ln x`` to ``ln upto``, or to where nothing is
    left, and the same with a factor ``y``. The first is then ``Gamma(-omega, x)``. All its terms
    are positive, so nothing cancels however small ``omega`` is."""
    end = mp.mpf(LAST) / 2
    low = min(mp.log(mp.mpf(x)), end)
    high = end if upto is None else min(mp.log(mp.mpf(upto)), end)
    k, stop = int(mp.ceil(2 * low)), int(mp.floor(2 * high))
    if k > stop:
        return _panel(omega, low, high)
    above = _above(omega)
    parts = [_panel(omega, low, mp.mpf(k) / 2), _panel(omega, mp.mpf(stop) / 2, high)]
    parts += [above[k], tuple(-v for v in above[stop])]
    return mp.fsum(v[0] for v in parts), mp.fsum(v[1] for v in parts)


@mp.workdps(DIGITS)  # type: ignore[untyped-decorator]
def reference_check() -> dict[str, float]:
    """The reference against ``E1``, and against ``mpmath``'s own incomplete gamma function."""
    xs = (1e-16, 1e-8, 1e-2, 1.0, 10.0, 100.0)
    against_e1 = max(abs(float(reference(0.0, x)[0] / mp.e1(mp.mpf(x)) - 1)) for x in xs)
    against_gamma = max(
        abs(float(reference(w, x)[0] / mp.gammainc(-mp.mpf(w), mp.mpf(x)) - 1))
        for x in xs
        for w in (-0.5, -0.1, -1e-3, 1e-3, 0.1, 0.5)
    )
    return {"against_e1": against_e1, "against_gammainc": against_gamma}


# --------------------------------------------------------------------------- the values
def _column(omega: float, small_x: bool) -> int:
    if abs(omega) < SWITCH:
        return 0
    return 1 if small_x else 2


def _spread(one: Callable[[Any], Any], items: Sequence[Any], workers: int) -> list[Any]:
    """``one`` of each item, in ``workers`` processes."""
    if workers == 1:
        return [one(item) for item in items]
    with ProcessPoolExecutor(workers) as pool:
        return list(pool.map(one, items))


@mp.workdps(DIGITS)  # type: ignore[untyped-decorator]
def _omega_values(omega: float, cs: Iterable[float], taus: Iterable[float]) -> Any:
    """At one ``omega``: the worst error of each quantity, one per column of :data:`MARKS`, and the
    normaliser and distribution function themselves for the continuity check."""
    worst: dict[str, list[float]] = {name: [0.0, 0.0, 0.0] for name in MARKS}
    kept, refused = [], 0

    def note(name: str, column: int, error: float) -> None:
        worst[name][column] = max(worst[name][column], error if math.isfinite(error) else math.inf)

    for c0 in cs:
        for tau0 in taus:
            p = kernels.EtasParameters(
                -5.7, -3.0, 2.0, math.log10(c0), omega, math.log10(tau0), -1.0, 1.0, 1.0
            )
            c, tau = mp.mpf(p.c), mp.mpf(p.tau)
            x = c / tau
            column = _column(omega, p.c <= p.tau)
            whole, first = reference(omega, x)
            true_i = mp.exp(x) * tau ** (-mp.mpf(omega)) * whole
            got_i = kernels.omori_normaliser(p)
            note("normaliser", column, abs(float(mp.mpf(got_i) / true_i - 1)))

            cdf = kernels.omori_cdf(p, np.array(DELAYS))
            for u, got in zip(DELAYS, cdf, strict=True):
                true = 1 - reference(omega, (mp.mpf(u) + c) / tau)[0] / whole
                note("cdf", column, abs(float(mp.mpf(float(got)) - true)))
            kept.append((got_i, cdf))

            spans = [
                (a, a + step * (a + p.c))
                for a in STARTS_AT
                for step in LENGTHS
                if (a + p.c) / p.tau <= FARTHEST
            ]
            a, b = (np.array(side) for side in zip(*spans, strict=True))
            for lo, hi, got in zip(a, b, kernels.omori_mass(p, a, b), strict=True):
                from_, to = ((mp.mpf(float(v)) + c) / tau for v in (lo, hi))
                true = reference(omega, from_, to)[0] / whole
                where = _column(omega, bool(lo + p.c <= p.tau))
                note("mass", where, abs(float(mp.mpf(float(got)) / true - 1)))

            in_omega = float(-mp.log(tau) - first / whole)
            in_c = float(x - c ** (-mp.mpf(omega)) / true_i)
            in_tau = float(reference(omega - 1, x)[0] / whole - x)
            direct = gradient.normaliser_slopes(p)
            for true, got in (
                (in_omega, direct.ln_i_omega),
                (in_c, direct.ln_i_c),
                (in_tau, direct.ln_i_tau),
            ):
                note("slopes_direct", column, abs(got - true))
            try:
                mixed = gradient.omori_slopes(p, fast.omori_modes(p)).ln_i_omega
            except (ValueError, FloatingPointError):
                refused += 1
            else:
                note("slope_mixture", column, abs(mixed - in_omega))
    return worst, kept, refused


def value_check(
    omegas: Iterable[float] = OMEGAS,
    cs: tuple[float, ...] = CS,
    taus: tuple[float, ...] = TAUS,
    workers: int = 1,
) -> dict[str, Any]:
    """Every quantity on the declared grid, its marks, and the jumps at the switch and at zero."""
    omegas = list(omegas)
    one = partial(_omega_values, cs=cs, taus=taus)
    found = dict(zip(omegas, _spread(one, omegas, workers), strict=True))
    checked = reference_check()
    worst = {name: [max(found[w][0][name][k] for w in found) for k in range(3)] for name in MARKS}
    met = {
        name: [mark is None or worst[name][k] <= mark for k, mark in enumerate(marks)]
        for name, marks in MARKS.items()
    }
    jumps: dict[str, dict[str, float]] = {}
    for name, sides in (
        ("switch", (JUST_BELOW, SWITCH)),
        ("zero from below", (-1e-300, 0.0)),
        ("zero from above", (0.0, 1e-300)),
    ):
        if not all(w in found for w in sides):
            continue
        pairs = list(zip(*(found[w][1] for w in sides), strict=True))
        # Where c <= tau, then everywhere: the marks outside the region differ.
        near = [pair for pair, (c, tau) in zip(pairs, product(cs, taus), strict=True) if c <= tau]
        for place, chosen, outside in ((" (c <= tau)", near, 1e-9), ("", pairs, 1e-7)):
            jumps[name + place] = {
                "normaliser": max(abs(one[0] / other[0] - 1.0) for one, other in chosen),
                "cdf": max(float(np.max(np.abs(one[1] - other[1]))) for one, other in chosen),
                "limit": 1e-11 + (outside if name == "switch" else 1e-11),
            }
    refused = {repr(w): found[w][2] for w in found if found[w][2]}
    at_zero = found[0.0][2] if 0.0 in found else 0
    no_more = all(found[w][2] <= at_zero for w in found if abs(w) < SWITCH)
    return {
        "worst": worst,
        "marks": MARKS,
        "met": met,
        "jumps": jumps,
        "refused_by_the_mixture": refused,
        "reference": checked,
        "by_omega": {repr(w): found[w][0] for w in found},
        "passed": all(all(row) for row in met.values())
        and all(max(j["normaliser"], j["cdf"]) <= j["limit"] for j in jumps.values())
        and max(checked.values()) <= 1e-14
        and no_more,
    }


# --------------------------------------------------------------------------- the score
def score_slopes_at(omega: float) -> dict[str, Any]:
    """ADR-0091's comparison with central differences of the exact pass, at one ``omega``."""
    model = recorded_event_etas_i(slopes_check.BASE)
    x = slopes_check.edge_point("omega", omega)
    evaluated = gradient.from_unconstrained(x)[0].omega
    return slopes_check.check_point(model, x, slopes_check.small_catalogue()) | {
        "omega_evaluated": evaluated
    }


# --------------------------------------------------------------------------- the optimiser
def walk(x: FloatArray, given: tuple[Any, ...]) -> dict[str, Any]:
    """The score per target along ``omega``, the other entries of ``x`` held, against a polynomial
    of degree 5 in ``omega``, and its derivative against that polynomial's. The engine is handed
    each ``omega`` itself: through ``x`` it could only be a multiple of about 1e-16."""
    model, *rest = given
    at = gradient.model_at(model, x)
    log_kappa0 = gradient.log_kappa0(at.parameters)
    inside = [w for w in OMEGAS if abs(w) < LINE]
    omegas = sorted({*np.linspace(-LINE, LINE, 41).tolist(), *inside})
    found, refused = [], []
    for omega in omegas:
        p = at.parameters.replaced(omega=omega)
        p = p.replaced(log10_k0=p.log10_k0 + (log_kappa0 - _log_kappa0(p)) / math.log(10.0))
        try:
            table, slopes = gradient.score_with_slopes(
                dataclasses.replace(at, parameters=p), *rest, in_sample=True
            )
        except ValueError as error:
            refused.append([omega, str(error)[:80]])
            continue
        n = table.n_targets
        found.append((omega, table.total() / n, slopes.total()[gradient.OMEGA] / n))
    place, value, slope = np.array(found).T
    curve = np.polynomial.Polynomial.fit(place, value, 5)
    off = float(np.max(np.abs(value - curve(place))))
    slope_off = float(np.max(np.abs(slope - curve.deriv()(place))))
    return {
        "points": len(omegas),
        "refused": refused,
        "largest_departure": off,
        "largest_departure_of_the_derivative": slope_off,
        "passed": not refused and off <= LINE_VALUE and slope_off <= LINE_SLOPE,
    }


def _log_kappa0(p: kernels.EtasParameters) -> float:
    """NaN where the engine before the repair returns a normaliser that is not positive."""
    return gradient.log_kappa0(p) if kernels.omori_normaliser(p) > 0.0 else math.nan


def fit_check(index: int) -> dict[str, Any]:
    """Four fits of E0 to one SYNTHETIC catalogue whose true ``omega`` is 0, and the walk."""
    setup = slopes_check.fit_setup("E0")
    log_kappa0 = gradient.log_kappa0(setup.parameters)
    p = setup.parameters.replaced(omega=0.0)
    p = p.replaced(log10_k0=p.log10_k0 + (log_kappa0 - gradient.log_kappa0(p)) / math.log(10.0))
    setup = dataclasses.replace(setup, parameters=p)
    rng = np.random.default_rng([slopes_check.SEED, 98, index])
    cat, model = simulate(rng, setup), plain_etas(p)
    rec = cat.as_recorded()
    given = (model, rec, setup.law, cat.steps(), setup.geometry, [setup.window])
    truth = gradient.to_unconstrained(p)
    fits = []
    for omega in FIT_OMEGAS:
        start = truth + rng.uniform(-1.0, 1.0, truth.size) * slopes_check.DISPLACEMENT
        start[gradient.OMEGA] = gradient.to_unconstrained(p.replaced(omega=omega))[gradient.OMEGA]
        start[gradient.ETA] = 1.0
        path: list[FloatArray] = []
        found = slopes_check.fit(model, start, cat, range(9), path=path)
        omegas = [gradient.from_unconstrained(x)[0].omega for x in path]
        fits.append(found | {"omega_start": omega, "omega_path": omegas})
    good = [f for f in fits if f.get("failure", "") is None]
    out: dict[str, Any] = {"index": index, "fits": fits, "targets": int(rec.in_domain().sum())}
    if not good:
        return out | {"passed": False}
    best = max(good, key=lambda f: f["score"])
    same = [best["score"] - f["score"] <= slopes_check.SAME_MAXIMUM for f in good]
    crossed = [min(f["omega_path"]) < 0.0 < max(f["omega_path"]) for f in good]
    out |= {"score_spread": best["score"] - min(f["score"] for f in good)}
    out |= {"crossed_zero": sum(crossed), "walk": walk(np.array(best["x"]), given)}
    passed = len(good) == len(fits) and all(same) and any(crossed) and out["walk"]["passed"]
    return out | {"passed": passed}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", maxsplit=1)[0])
    parser.add_argument("--part", choices=("values", "slopes", "fits"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=1)
    given = parser.parse_args(argv)
    if given.part == "values":
        found = value_check(workers=given.workers)
    elif given.part == "slopes":
        points = _spread(score_slopes_at, SCORE_OMEGAS, given.workers)
        found = {"points": dict(zip(map(repr, SCORE_OMEGAS), points, strict=True))}
        found["passed"] = all(point["passed"] for point in points)
    else:
        catalogues = _spread(fit_check, range(FIT_CATALOGUES), given.workers)
        found = {"catalogues": catalogues, "passed": all(c["passed"] for c in catalogues)}
    given.out.write_text(json.dumps(found, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    sys.stdout.write(f"{given.part}: {'passed' if found['passed'] else 'FAILED'}\n")
    return 0 if found["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())

"""Check E2's background map, its derivatives, and a fit that uses them. SYNTHETIC only.

The protocol and its limits were declared in ADR-0092 in ``61daa67``, before the map was written;
the constants below repeat them::

    python -m rupture.pipelines.recorded_event_map_check --part integral --out a.json
    python -m rupture.pipelines.recorded_event_map_check --part values --out b.json
    python -m rupture.pipelines.recorded_event_map_check --part differences --out c.json
    python -m rupture.pipelines.recorded_event_map_check --part leakage --out d.json
    python -m rupture.pipelines.recorded_event_map_check --part fits --arm own \\
        --first 0 --count 2 --out fits-own-0.json
    python -m rupture.pipelines.recorded_event_map_check --combine a.json b.json ... --out e

``integral``
    The map over a slanted polygon, by a cubature that shares nothing with the engine's.
``values``
    ``ln Lambda`` against a pair-by-pair sum in plain Python, fast against exact, and the limits
    where E2 is E1.
``differences``
    Every derivative against central differences of the exact pass, at a base point and at edges;
    and wrong derivatives.
``leakage``
    The whole recipe redone on altered rows; bits compared. A map that looks ahead has to be found.
``fits``
    L-BFGS on catalogues with a clustered and with a uniform background.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import math
import sys
from collections.abc import Callable, Sequence
from functools import partial
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy.optimize import minimize_scalar

from rupture.domain.recorded_events import LevelSteps
from rupture.pipelines import recorded_event_gradient_check as slopes_check
from rupture.pipelines.recorded_event_checks import (
    CHECK_REGION,
    LEAKAGE_SPAN_DAYS,
    SMALL_BLOCKS,
    SOFT_SIGMA,
    _boundary_distance_km,
    _catalogue_curve,
    _differs,
    leakage_mismatches,
)
from rupture.pipelines.recorded_event_gradient_check import (
    BASE,
    BOX,
    DISPLACEMENT,
    ETA,
    EXACT,
    FAST,
    fit,
    small_catalogue,
)
from rupture.scoring.recorded_event.background import (
    BackgroundMap,
    SmoothedBackground,
    background_factor,
)
from rupture.scoring.recorded_event.geometry import RegionGeometry, haversine_km
from rupture.scoring.recorded_event.gradient import (
    ETA as ETA_ENTRY,
)
from rupture.scoring.recorded_event.gradient import (
    MAP_SLOPES,
    SHARE,
    SIGMA,
    SLOPES,
    TAU,
    map_to_unconstrained,
    model_at,
    score_with_slopes,
    to_unconstrained,
)
from rupture.scoring.recorded_event.kernels import EtasParameters
from rupture.scoring.recorded_event.model import (
    IntensityModel,
    recorded_event_etas_i,
    strengthened_etas_i,
)
from rupture.scoring.recorded_event.score import (
    EngineOptions,
    RecordedCatalogue,
    ScoreTable,
    _positions,
    evaluate,
    training_map,
)
from rupture.scoring.recorded_event.synthetic import (
    Placement,
    SyntheticCatalogue,
    SyntheticSetup,
    default_setup,
    simulate,
    simulate_recorded_event_etas_i,
    smoothed_places,
)

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]

# Declared in ADR-0092 before the code. Do not edit after a run.
INTEGRAL_TOLERANCE = 1e-6
INTEGRAL_SIGMAS = (1.0, 5.0, 20.0, 100.0, 500.0, 3000.0)
BRUTE_TOLERANCE = 1e-10
FAST_TOLERANCE = 1e-9
FAST_SLOPE_TOLERANCE = 1e-7
LINEAR_TOLERANCE = 1e-9
SHARE_0, SIGMA_0 = 0.4, 20.0
MAP_EDGES: tuple[tuple[str, float], ...] = (
    ("w_b", 1e-4),
    ("w_b", 0.999),
    ("sigma", 1.0),
    ("sigma", 200.0),
    ("sigma", 2000.0),
)
WIDE_SIGMAS = (1e4, 1e5, 1e6)
WIDE_FALL = 50.0
WIDE_LIMIT = 1e-6
INSTANTS = 200
CUTOFF_TRIALS = 40

ARMS = ("known", "own", "uniform")
CATALOGUES = 12
STARTS = {"known": 3, "own": 2, "uniform": 2}
AUXILIARY_END = 100.0
KNOWN_CUTOFF, KNOWN_END = 800.0, 2800.0
FIT_END, HELD_OUT_END = 2100.0, 2800.0
TRUE_SHARE, TRUE_SIGMA = 0.6, 15.0
CENTRES, CENTRE_SPREAD = 12, 10.0
MAP_BOX: tuple[tuple[float, float], ...] = (*BOX, (-12.0, 12.0), (math.log(0.1), math.log(1e4)))
MAP_DISPLACEMENT = np.array([1.0, 0.7])
START_SHARE, START_SIGMA = 0.5, 15.0
E1_WITHOUT_TAPER = "on the box: ['ln_tau']"
RESET_TAU_DAYS = 365.0
"""Added after two catalogues were seen and before the run (ADR-0092 § Added before the run)."""
SHARE_BIAS, LOG_SIGMA_BIAS = 0.1, 0.25
SUCCESS_SHARE, BIAS_LIMIT, SAME_MAXIMUM = 0.9, 4.0, 0.01
SEED = 20261231
PASS_SECONDS, SLOPES_RATIO, MEMORY_GB = 120.0, 2.0, 8.0

FAST_LARGE = EngineOptions(method="fast")
NO_ROW = -1
"""A target row that is in no map."""


# --------------------------------------------------------------------------- the integral
def cubature(
    geometry: RegionGeometry, panel_km: float, nodes: int = 12
) -> tuple[FloatArray, FloatArray, FloatArray]:
    """Points inside the region and the area each stands for, in square kilometres.

    The region is cut at its vertices' latitudes. Along a parallel its inside is a set of intervals
    between edges; each gets Gauss-Legendre panels no longer than ``panel_km``. It uses the vertices
    and nothing else of :mod:`rupture.scoring.recorded_event.geometry`."""
    x, w = np.polynomial.legendre.leggauss(nodes)
    v, radius = geometry.vertices, float(geometry.earth_radius_km or 0.0)
    after = np.roll(v, -1, axis=0)
    degree = math.radians(1.0) * radius
    lons, lats, areas = [], [], []
    cuts = np.unique(v[:, 1])
    for low, high in pairwise(cuts):
        panels = math.ceil((high - low) * degree / panel_km)
        half = 0.5 * (high - low) / panels
        for panel in range(panels):
            for node, share in zip(x, w, strict=True):
                lat = low + (2 * panel + 1 + node) * half
                crossed = (v[:, 1] > lat) != (after[:, 1] > lat)
                a, b = v[crossed], after[crossed]
                at = np.sort(a[:, 0] + (lat - a[:, 1]) * (b[:, 0] - a[:, 0]) / (b[:, 1] - a[:, 1]))
                along = degree * math.cos(math.radians(lat))
                for west, east in zip(at[::2], at[1::2], strict=True):
                    many = math.ceil((east - west) * along / panel_km)
                    step = 0.5 * (east - west) / many
                    middle = west + (2 * np.arange(many) + 1) * step
                    lons.append((middle[:, None] + step * x[None, :]).ravel())
                    lats.append(np.full(many * nodes, lat))
                    areas.append(np.tile(w * step * along * share * half * degree, many))
    return np.concatenate(lons), np.concatenate(lats), np.concatenate(areas)


def relative_density(  # noqa: PLR0917 - a map, then points
    held: BackgroundMap,
    sigma: float,
    geometry: RegionGeometry,
    lon: FloatArray,
    lat: FloatArray,
    row: IntArray | None = None,
    *,
    fast: bool = False,
) -> FloatArray:
    """``|A| K`` at any points; one that names its row in the map is left out of it."""
    rows = np.full(lon.size, NO_ROW, dtype=np.int64) if row is None else row
    value, _ = background_factor(
        SmoothedBackground(held, 1.0, sigma),
        rows,
        _positions(lon, lat, geometry),
        _positions(held.lon, held.lat, geometry),
        geometry,
        nodes=EXACT.mass_nodes,
        max_edge=EXACT.max_edge,
        fast=fast,
    )
    return value


def without(held: BackgroundMap, place: int) -> BackgroundMap:
    """The map with one event taken away altogether."""
    kept = {
        name: np.delete(getattr(held, name), place)
        for name in ("row", "days", "lon", "lat", "weight")
    }
    return BackgroundMap(**kept, cutoff_days=held.cutoff_days)


def edge_map(rng: np.random.Generator, near: int = 15, elsewhere: int = 25) -> BackgroundMap:
    """SYNTHETIC events in the five-sided region, ``near`` of them within 5 km of its edge."""
    v = CHECK_REGION.vertices
    points: list[tuple[float, float]] = []
    while len(points) < near + elsewhere:
        if len(points) < near:
            edge = int(rng.integers(len(v)))
            a, b = v[edge], v[(edge + 1) % len(v)]
            x, y = a + rng.random() * (b - a) + rng.normal(0.0, 0.02, 2)
        else:
            x, y = rng.uniform(v.min(axis=0), v.max(axis=0))
        if not CHECK_REGION.contains([x], [y])[0]:
            continue
        if len(points) < near and _boundary_distance_km(x, y, CHECK_REGION) >= 5.0:
            continue
        points.append((float(x), float(y)))
    n = len(points)
    lon, lat = np.asarray(points).T
    days = np.arange(n, dtype=np.float64)
    return BackgroundMap(np.arange(n), days, lon, lat, rng.uniform(0.05, 1.0, n), float(n))


def integral_check(sigmas: Sequence[float] = INTEGRAL_SIGMAS) -> dict[str, Any]:
    """The whole map and a leave-one-out map, integrated over the polygon at each ``sigma``."""
    held = edge_map(np.random.default_rng([SEED, 1]))
    distance = [
        _boundary_distance_km(x, y, CHECK_REGION) for x, y in zip(held.lon, held.lat, strict=True)
    ]
    near = int(np.argmin(distance))
    fewer = without(held, near)
    area = CHECK_REGION.area_km2()
    out: dict[str, Any] = {}
    for sigma in sigmas:
        lon, lat, share = cubature(CHECK_REGION, min(sigma if sigma >= 5.0 else 2.0 * sigma, 40.0))
        found = {
            name: float(np.sum(relative_density(m, sigma, CHECK_REGION, lon, lat) * share)) / area
            for name, m in (("whole", held), ("one_left_out", fewer))
        }
        # The map with an event removed is what the engine gives at that event.
        here = (held.lon[[near]], held.lat[[near]])
        removed = relative_density(fewer, sigma, CHECK_REGION, *here)[0]
        # In units of the uniform density where the map is thinner than that: it can be exactly 0.
        gaps = [
            abs(
                relative_density(held, sigma, CHECK_REGION, *here, held.row[[near]], fast=f)[0]
                - removed
            )
            / max(1.0, removed)
            for f in (False, True)
        ]
        out[f"{sigma:g}"] = found | {
            "points": int(lon.size),
            "area_error": float(share.sum()) / area - 1.0,
            "left_out_against_removed": float(np.max(gaps)),
        }
    worst = float(
        np.max([abs(o[k] - 1.0) for o in out.values() for k in ("whole", "one_left_out")])
    )
    removal = float(np.max([o["left_out_against_removed"] for o in out.values()]))
    return {
        "label": "SYNTHETIC",
        "events": len(held),
        "events_within_5_km_of_the_edge": int(np.sum(np.asarray(distance) < 5.0)),
        "by_sigma_km": out,
        "largest_error": worst,
        "tolerance": INTEGRAL_TOLERANCE,
        "passed": bool(worst <= INTEGRAL_TOLERANCE and removal <= FAST_TOLERANCE),
    }


# --------------------------------------------------------------------------- one E2
def e2_of(
    cat: SyntheticCatalogue,
    cutoff: float,
    *,
    share: float = SHARE_0,
    sigma: float = SIGMA_0,
    parameters: EtasParameters = BASE,
    eta: float = ETA,
) -> IntensityModel:
    """E2 whose map is E1's targets from the auxiliary end to ``cutoff``, by the recipe."""
    s, rec = cat.setup, cat.as_recorded()
    e1 = dataclasses.replace(recorded_event_etas_i(parameters), weight_exponent=eta)
    window = (s.auxiliary_days, cutoff)
    held = training_map(e1, rec, s.law, cat.steps(), s.geometry, window, options=FAST)
    return strengthened_etas_i(parameters, SmoothedBackground(held, share, sigma), eta=eta)


SMALL_CUTOFF = 150.0
"""Of the small catalogue's 40 to 240 days: targets are scored on both sides of it."""


def _given(cat: SyntheticCatalogue) -> tuple[Any, ...]:
    s = cat.setup
    return cat.as_recorded(), s.law, cat.steps(), s.geometry, slopes_check.windows_of(cat)


def brute_log_rates(model: IntensityModel, cat: SyntheticCatalogue, rows: IntArray) -> FloatArray:
    """``ln Lambda`` at ``rows``, one pair at a time, from the formulas and with no engine routine
    but the source weights and the cubature's vertices."""
    rec, s, p = cat.as_recorded(), cat.setup, model.parameters
    background = model.background
    if background is None:
        raise ValueError
    held, sigma, w = background.map, background.sigma, background.share
    radius, step = float(s.geometry.earth_radius_km or 0.0), s.law.delta_m
    lon, lat, share = cubature(s.geometry, min(2.0 * sigma, 40.0))
    mass = [
        math.fsum(np.exp(-0.5 * (haversine_km(x, y, lon, lat) / sigma) ** 2) * share)
        for x, y in zip(held.lon.tolist(), held.lat.tolist(), strict=True)
    ]
    source_weight = s.law.source_weight(p.alpha)

    def apart(i: int, x: float, y: float) -> float:
        p0, p1 = math.radians(rec.lat[i]), math.radians(y)
        half = math.radians(rec.lon[i] - x) / 2.0
        hav = math.sin((p0 - p1) / 2.0) ** 2 + math.cos(p0) * math.cos(p1) * math.sin(half) ** 2
        return 2.0 * radius * math.asin(math.sqrt(hav))

    out = []
    for i in rows.tolist():
        top, bottom = [], []
        for j in range(len(held)):
            if held.row[j] == i:
                continue
            r = apart(i, held.lon[j], held.lat[j])
            top.append(held.weight[j] * math.exp(-0.5 * (r / sigma) ** 2))
            bottom.append(held.weight[j] * mass[j])
        smooth = math.fsum(top) / math.fsum(bottom)
        terms = [p.mu * (1.0 - w + w * s.geometry.area_km2() * smooth)]
        for j in range(i):
            level, k = int(rec.level[j]), int(rec.bin_index[j])
            if k < level or not rec.time_ns[j] < rec.time_ns[i]:
                continue
            u, m = float(rec.time_ns[i] - rec.time_ns[j]) / 86_400e9, (k + 0.5) * step
            r = apart(i, rec.lon[j], rec.lat[j])
            omori = math.exp(-u / p.tau) / (u + p.c) ** (1.0 + p.omega)
            near = (r * r + p.d * math.exp(p.gamma * m)) ** (1.0 + p.rho)
            size = p.k0 * math.exp(p.a * m) * source_weight[level] ** model.weight_exponent
            terms.append(size * omori / near)
        out.append(math.log(math.fsum(terms)))
    return np.asarray(out)


def value_check() -> dict[str, Any]:
    """Brute force, fast against exact, and the limits where E2 is E1."""
    cat = small_catalogue()
    given, e2 = _given(cat), e2_of(cat, SMALL_CUTOFF)
    assert e2.background is not None
    held = e2.background.map

    def scored(share: float, sigma: float, options: EngineOptions = EXACT) -> ScoreTable:
        there = dataclasses.replace(e2, background=SmoothedBackground(held, share, sigma))
        return evaluate(there, *given, options=options, in_sample=True)

    table = scored(SHARE_0, SIGMA_0)
    n = table.n_targets
    brute = float(np.max(np.abs(table.log_rate - brute_log_rates(e2, cat, table.target_row))))
    quick, slopes = score_with_slopes(e2, *given, options=FAST, in_sample=True)
    slow, direct = score_with_slopes(e2, *given, options=EXACT, in_sample=True)
    spent = np.abs(quick.compensator_by_level() - table.compensator_by_level()).sum() / n
    slope_gap = np.max(np.abs(slopes.log_rate - direct.log_rate))
    slope_spent = np.abs(slopes.compensator_by_level() - direct.compensator_by_level())
    slope_gap = max(float(slope_gap), float(slope_spent.sum(axis=(0, 1)).max() / n))

    # The rate is linear in w_b. The two ends are taken without aftershocks, which are the same at
    # both: left in, they swamp the difference and it keeps seven digits or eight.
    alone = dataclasses.replace(e2, parameters=BASE.replaced(log10_k0=-60.0))

    def background_rate(share: float) -> FloatArray:
        there = dataclasses.replace(alone, background=SmoothedBackground(held, share, SIGMA_0))
        return np.exp(evaluate(there, *given, options=EXACT, in_sample=True).log_rate)

    ends = background_rate(1.0) - background_rate(0.0)
    linear = 0.0
    for share in (0.0, SHARE_0, 1.0):
        there = dataclasses.replace(e2, background=SmoothedBackground(held, share, SIGMA_0))
        for options in (EXACT, FAST):
            t, d = score_with_slopes(there, *given, options=options, in_sample=True)
            gap = np.abs(d.log_rate[:, SHARE] * np.exp(t.log_rate) / ends - 1.0)
            linear = float(np.max([linear, gap.max()]))

    # E2 at w_b = 0 is E1, in every bit.
    e1 = dataclasses.replace(e2, background=None)
    none = dataclasses.replace(e2, background=SmoothedBackground(held, 0.0, SIGMA_0))
    differing = 0
    for options in (EXACT, FAST):
        a, da = score_with_slopes(none, *given, options=options, in_sample=True)
        b, db = score_with_slopes(e1, *given, options=options)
        for name in ("log_rate", "log_temporal_rate", "exposure_by_level", "log_mark"):
            differing += _differs(getattr(a, name), getattr(b, name))
        differing += _differs(da.log_rate[:, : len(SLOPES)].copy(), db.log_rate)
        differing += _differs(da.exposure_by_level[..., : len(SLOPES)].copy(), db.exposure_by_level)
        differing += _differs(da.kernel_mass.copy(), db.kernel_mass.copy())
    flat = evaluate(e1, *given, options=EXACT).log_rate
    wide = [float(np.max(np.abs(scored(SHARE_0, s).log_rate - flat))) for s in WIDE_SIGMAS]

    both_sides = [int(np.sum(held.places_of(table.target_row) >= 0)), n]
    return {
        "label": "SYNTHETIC",
        "targets_in_the_map_and_all": both_sides,
        "brute_force": brute,
        "brute_force_tolerance": BRUTE_TOLERANCE,
        "fast_log_rate": float(np.max(np.abs(quick.log_rate - table.log_rate))),
        "fast_compensator_per_target": float(spent),
        "fast_tolerance": FAST_TOLERANCE,
        "fast_slopes": slope_gap,
        "fast_slope_tolerance": FAST_SLOPE_TOLERANCE,
        "linear_in_w_b": linear,
        "linear_tolerance": LINEAR_TOLERANCE,
        "bits_that_differ_from_e1_at_w_b_0": differing,
        "wide_sigma_against_e1": dict(zip(("1e4", "1e5", "1e6"), wide, strict=True)),
        "passed": bool(
            brute <= BRUTE_TOLERANCE
            and _differs(slow.log_rate, table.log_rate) == 0
            and np.max(np.abs(quick.log_rate - table.log_rate)) <= FAST_TOLERANCE
            and spent <= FAST_TOLERANCE
            and slope_gap <= FAST_SLOPE_TOLERANCE
            and linear <= LINEAR_TOLERANCE
            and differing == 0
            and all(b * WIDE_FALL <= a for a, b in pairwise(wide))
            and wide[-1] < WIDE_LIMIT
        ),
    }


# --------------------------------------------------------------------------- derivatives
def base_x() -> FloatArray:
    return np.concatenate((to_unconstrained(BASE, ETA), map_to_unconstrained(SHARE_0, SIGMA_0)))


def edge_x(name: str, value: float) -> FloatArray:
    x = base_x()
    x[SHARE if name == "w_b" else SIGMA] = (
        map_to_unconstrained(value, 1.0)[0] if name == "w_b" else math.log(value)
    )
    return x


def wrong_map_derivatives(model: IntensityModel, cat: SyntheticCatalogue) -> dict[str, bool]:
    """Whether each deliberately wrong derivative is refused, on both methods."""
    x = base_x()
    at = model_at(model, x)
    assert at.background is not None
    held, geometry = at.background.map, cat.setup.geometry
    found = {k: slopes_check.differences(model, x, cat, k) for k in (SHARE, SIGMA)}
    rec = cat.as_recorded()
    table = evaluate(at, *_given(cat), options=EXACT, in_sample=True)
    rate, rows, mu = np.exp(table.log_rate), table.target_row, at.parameters.mu
    here = (rec.lon[rows], rec.lat[rows])
    own = relative_density(held, SIGMA_0, geometry, *here)
    left = relative_density(held, SIGMA_0, geometry, *here, rows)

    def wide(sigma: float) -> float:
        """The map's mass at ``sigma`` over what it would be on the whole plane."""
        lon, lat, area = cubature(geometry, 40.0)
        total = 0.0
        for a, b, weight in zip(held.lon, held.lat, held.weight, strict=True):
            r = haversine_km(a, b, lon, lat)
            total += weight * float(np.sum(np.exp(-0.5 * (r / sigma) ** 2) * area))
        return math.log(total / sigma**2)

    normaliser = (wide(SIGMA_0 * math.exp(1e-3)) - wide(SIGMA_0 * math.exp(-1e-3))) / 2e-3
    refused: dict[str, bool] = {}
    for method, options in (("exact", EXACT), ("fast", FAST)):
        right = slopes_check.analytic(model, x, cat, options)
        for k, name in ((SHARE, "w_b"), (SIGMA, "sigma")):
            scaled = {t: v * slopes_check.WRONG_BY for t, v in right.items()}
            error = slopes_check.errors(found[k], scaled, k)
            refused[f"{method}: {name} times {slopes_check.WRONG_BY}"] = not slopes_check.judge(
                error
            )
        for name, k, added in (
            ("sigma without the normaliser", SIGMA, mu * SHARE_0 * left * normaliser / rate),
            ("w_b with the event's own kernel", SHARE,
             SHARE_0 * (1.0 - SHARE_0) * mu * (own - left) / rate),
        ):  # fmt: skip
            forgot = {t: v.copy() for t, v in right.items()}
            forgot["log_rate"][:, k] += added
            forgot["total"][k] += float(added.sum()) / len(rows)
            error = slopes_check.errors(found[k], forgot, k)
            refused[f"{method}: {name}"] = not slopes_check.judge(error)
    return refused


def difference_check(cases: Sequence[str] | None = None) -> dict[str, Any]:
    """Twelve derivatives at the base point and each edge, by both methods."""
    cat = small_catalogue()
    model = e2_of(cat, SMALL_CUTOFF)
    points = {"base": base_x()} | {f"{n}={v:g}": edge_x(n, v) for n, v in MAP_EDGES}
    done: dict[str, Any] = {}
    for name, x in points.items():
        if cases is None or name in cases:
            measured: dict[int, list[slopes_check.Slopes]] = {}
            for method, options in (("exact", EXACT), ("fast", FAST)):
                done[f"{name}, {method}"] = slopes_check.check_point(
                    model, x, cat, options, measured
                )
    wrong = wrong_map_derivatives(model, cat)
    return {
        "label": "SYNTHETIC",
        "tolerance": slopes_check.TOLERANCE,
        "points": done,
        "wrong_derivatives_refused": wrong,
        "passed": all(p["passed"] for p in done.values()) and all(wrong.values()),
    }


# --------------------------------------------------------------------------- no look-ahead
LEAKAGE_CUTOFF = 190.0


def leakage_setup() -> SyntheticSetup:
    return dataclasses.replace(
        default_setup("soft", sigma=SOFT_SIGMA),
        auxiliary_days=LEAKAGE_SPAN_DAYS[0],
        end_days=LEAKAGE_SPAN_DAYS[1],
    )


def map_leakage(
    catalogues: int = 4, instants: int = INSTANTS // 4, trials: int = CUTOFF_TRIALS // 4
) -> dict[str, Any]:
    """Rows after instants past the cutoff, and all rows from the cutoff on, changed; the recipe
    redone; bits compared. Then the same with a map that runs to the end of the catalogue."""
    setup = leakage_setup()
    relevel, make_steps = _catalogue_curve(setup)
    law, geometry, options = (
        setup.law,
        setup.geometry,
        dataclasses.replace(SMALL_BLOCKS, method="fast"),
    )
    lo, hi = setup.window
    e1 = dataclasses.replace(recorded_event_etas_i(setup.parameters), weight_exponent=ETA)

    def recipe(until: float) -> Callable[..., IntensityModel]:
        def made(_: IntensityModel, rows: RecordedCatalogue, steps: LevelSteps) -> IntensityModel:
            held = training_map(e1, rows, law, steps, geometry, (lo, until), options=options)
            background = SmoothedBackground(held, SHARE_0, SIGMA_0)
            return strengthened_etas_i(setup.parameters, background, eta=ETA)

        return made

    honest: dict[str, int] = {}
    leaky = dict.fromkeys(("rate", "rate_slopes", "compared_rates"), 0)
    trained = dict.fromkeys(("trials", "compared", "differing"), 0)
    for index in range(catalogues):
        rec = simulate(np.random.default_rng([SEED, 4, index]), setup).as_recorded()
        check = partial(
            leakage_mismatches,
            rec,
            relevel,
            make_steps,
            [e1],
            law,
            geometry,
            (LEAKAGE_CUTOFF, hi),
            seed=SEED + index,
            options=options,
            slopes=True,
        )
        counts = check(
            instants=instants,
            rebuild=recipe(LEAKAGE_CUTOFF),
        )
        for key, value in counts.items():
            honest[key] = honest.get(key, 0) + value

        # The same map window for the altered rows as for the unaltered, so that only the rows
        # differ: to the end of the catalogue, past every instant.
        def ahead(m: IntensityModel, rows: RecordedCatalogue, _: LevelSteps) -> IntensityModel:
            return recipe(hi)(m, rows, make_steps(rows.days, rows.bin_index, (0.0, hi)))

        seen = check(
            instants=5,
            rebuild=ahead,
            in_sample=True,
        )
        for key in leaky:
            leaky[key] += seen[key]

        rng = np.random.default_rng([SEED, 5, index])

        def training(rows: RecordedCatalogue) -> list[npt.NDArray[Any]]:
            steps = make_steps(rows.days, rows.bin_index, (0.0, hi))
            model = recipe(LEAKAGE_CUTOFF)(e1, rows, steps)
            table, slopes = score_with_slopes(
                model, rows, law, steps, geometry, [(lo, LEAKAGE_CUTOFF)],
                options=options, in_sample=True,
            )  # fmt: skip
            assert model.background is not None
            return [
                model.background.map.weight,
                table.log_rate,
                table.exposure_by_level,
                slopes.log_rate,
                slopes.exposure_by_level,
            ]

        reference = training(rec)
        kept = int(np.searchsorted(rec.days, LEAKAGE_CUTOFF, side="left"))
        for trial in range(trials):
            many = [0, len(rec) - kept, 40][trial % 3]
            days = np.sort(LEAKAGE_CUTOFF + rng.random(many) * (hi - LEAKAGE_CUTOFF))
            if many:
                days[0] = LEAKAGE_CUTOFF  # a row at the cutoff itself is not a training row
            v = geometry.vertices
            columns = (
                (rec.days, days),
                (rec.lon, rng.uniform(v[:, 0].min(), v[:, 0].max(), many)),
                (rec.lat, rng.uniform(v[:, 1].min(), v[:, 1].max(), many)),
                (rec.bin_index, rng.integers(0, law.top_level + 1, many)),
            )
            t, x, y, k = (np.concatenate((old[:kept], new)) for old, new in columns)
            level, raw = relevel(t, k)
            now = training(RecordedCatalogue(t, x, y, k, level, dataset=rec.dataset, raw_curve=raw))
            trained["trials"] += 1
            for a, b in zip(now, reference, strict=True):
                trained["compared"] += b.size
                trained["differing"] += _differs(np.ascontiguousarray(a), np.ascontiguousarray(b))
    judged = ("level", "thinning", "rate", "temporal_rate", "compensator", "rate_slopes",
              "compensator_slopes", "kernel_mass_slopes")  # fmt: skip
    refused = False
    try:
        BackgroundMap(np.arange(2), np.array([1.0, 2.0]), np.ones(2), np.ones(2), np.ones(2), 2.0)
    except ValueError:
        refused = True
    return {
        "label": "SYNTHETIC",
        "after_the_cutoff": honest,
        "rows_from_the_cutoff_on": trained,
        "leaky_map": leaky,
        "leaky_map_found": leaky["rate"] > 0 and leaky["rate_slopes"] > 0,
        "event_at_the_cutoff_refused": refused,
        "passed": bool(
            sum(honest[k] for k in judged) == 0
            and honest["largest_ulp"] == 0
            and honest["instants"] == catalogues * instants
            and trained["differing"] == 0
            and trained["trials"] == catalogues * trials
            and leaky["rate"] > 0
            and leaky["rate_slopes"] > 0
            and refused
        ),
    }


# --------------------------------------------------------------------------- fits
def _setup(end: float) -> SyntheticSetup:
    return dataclasses.replace(default_setup("hard"), auxiliary_days=AUXILIARY_END, end_days=end)


def clusters(rng: np.random.Generator, geometry: RegionGeometry) -> tuple[Placement, BackgroundMap]:
    """The clustered background: where it puts events, and its centres as a map."""
    lon, lat = smoothed_places(rng, geometry, CENTRES, *([np.ones(1)] * 3), sigma=1.0, share=0.0)
    even = np.ones(CENTRES)

    def place(gen: np.random.Generator, n: int) -> tuple[FloatArray, FloatArray]:
        spread = {"sigma": CENTRE_SPREAD, "share": TRUE_SHARE}
        return smoothed_places(gen, geometry, n, lon, lat, even, **spread)

    rows = np.arange(CENTRES)
    return place, BackgroundMap(rows, rows.astype(np.float64), lon, lat, even, float(CENTRES))


def oracle(held: BackgroundMap, truth: BackgroundMap, geometry: RegionGeometry) -> dict[str, float]:
    """The ``w_b`` and ``sigma`` that bring this map closest to the true background density."""
    lon, lat, area = cubature(geometry, 15.0, nodes=8)
    true = (
        1.0 - TRUE_SHARE + TRUE_SHARE * relative_density(truth, CENTRE_SPREAD, geometry, lon, lat)
    )
    chance = true * area / float(np.sum(true * area))

    def best_share(log_sigma: float) -> tuple[float, float]:
        k = relative_density(held, math.exp(log_sigma), geometry, lon, lat)
        found = minimize_scalar(
            lambda w: -float(np.sum(chance * np.log1p(w * (k - 1.0)))),
            bounds=(1e-6, 1.0 - 1e-6),
            method="bounded",
        )
        return float(found.x), float(found.fun)

    at = minimize_scalar(
        lambda v: best_share(v)[1],
        bounds=(math.log(2.0), math.log(200.0)),
        method="bounded",
        options={"xatol": 0.01},
    )
    return {"w_b": best_share(float(at.x))[0], "ln_sigma": float(at.x)}


def known_catalogue(
    rng: np.random.Generator, e1: IntensityModel, place: Placement
) -> tuple[SyntheticCatalogue, BackgroundMap]:
    """A clustered catalogue to the cutoff, its map, and the same process on from there with its
    background drawn from that map."""
    setup = _setup(KNOWN_END)
    law, geometry = setup.law, setup.geometry
    first = simulate_recorded_event_etas_i(
        rng, _setup(KNOWN_CUTOFF), weight_exponent=ETA, place=place
    )
    window = (AUXILIARY_END, KNOWN_CUTOFF)
    given = (first.as_recorded(), law, first.steps(), geometry)
    held = training_map(e1, *given, window, options=FAST_LARGE)

    def by_map(gen: np.random.Generator, n: int) -> tuple[FloatArray, FloatArray]:
        where = (held.lon, held.lat, held.weight)
        return smoothed_places(gen, geometry, n, *where, sigma=TRUE_SIGMA, share=TRUE_SHARE)

    cat = simulate_recorded_event_etas_i(
        rng, setup, weight_exponent=ETA, place=by_map, history=first
    )
    return cat, held


def fit_catalogue(arm: str, index: int) -> dict[str, Any]:
    """Every start on one catalogue."""
    rng = np.random.default_rng([SEED, 3, ARMS.index(arm), index])  # 2 was the trials
    end = KNOWN_END if arm == "known" else HELD_OUT_END
    setup = _setup(end)
    p, law, geometry = setup.parameters, setup.law, setup.geometry
    truth = to_unconstrained(p, ETA)
    e1 = dataclasses.replace(recorded_event_etas_i(p), weight_exponent=ETA)
    place, centres = clusters(rng, geometry)
    out: dict[str, Any] = {"arm": arm, "index": index}

    if arm == "known":
        cat, held = known_catalogue(rng, e1, place)
        truth = np.concatenate((truth, map_to_unconstrained(TRUE_SHARE, TRUE_SIGMA)))
        fitted = (KNOWN_CUTOFF, KNOWN_END)
        middle, reach = truth, np.concatenate((DISPLACEMENT, MAP_DISPLACEMENT))
    else:
        where = place if arm == "own" else None
        cat = simulate_recorded_event_etas_i(rng, setup, weight_exponent=ETA, place=where)
        fitted = (AUXILIARY_END, FIT_END)
        # E1 as the design defines it: eta is 1, and is freed with the map, for E2.
        plain_e1 = to_unconstrained(p)
        before = fit(e1, plain_e1, cat, range(ETA_ENTRY), window=fitted, limits=MAP_BOX)
        out["e1"] = before
        # On a clustered background E1 is the wrong model and may end on its box, with tau without
        # limit. That is still E1's best fit, and the recipe goes on from it; it is reported. Any
        # other failure of E1 fails every start.
        if before["failure"] not in {None, E1_WITHOUT_TAPER}:
            return out | {"fits": []}
        given = (cat.as_recorded(), law, cat.steps(), geometry)
        held = training_map(model_at(e1, before["x"]), *given, fitted, options=FAST_LARGE)
        start = map_to_unconstrained(START_SHARE, START_SIGMA)
        middle = np.concatenate((np.asarray(before["x"]), start))
        reach = np.concatenate((np.zeros(len(SLOPES)), MAP_DISPLACEMENT))
    e2 = strengthened_etas_i(p, SmoothedBackground(held, TRUE_SHARE, TRUE_SIGMA), eta=ETA)
    rec = cat.as_recorded()
    scored = (rec, law, cat.steps(), geometry)

    def total(model: IntensityModel, window: tuple[float, float]) -> tuple[float, int]:
        table = evaluate(model, *scored, [window], options=FAST_LARGE, in_sample=True)
        return table.total(), table.n_targets

    shifts = rng.uniform(-1.0, 1.0, (STARTS[arm], middle.size)) * reach
    fits = [
        fit(e2, middle + shift, cat, range(middle.size), window=fitted, limits=MAP_BOX)
        for shift in shifts
    ]
    if arm != "known" and middle[TAU] > math.log(fitted[1] - fitted[0]):
        # E1 has no use for the taper here, and from there E2 cannot find it again.
        again = middle + shifts[0]
        again[TAU] = math.log(RESET_TAU_DAYS)
        out["reset"] = fit(e2, again, cat, range(middle.size), window=fitted, limits=MAP_BOX)
    out |= {
        "rows": len(rec),
        "targets": total(e1, fitted)[1],
        "map_events": len(held),
        "map_weight": float(held.weight.sum()),
        "truth": truth.tolist(),
        "fits": fits,
    }
    if arm == "known":
        return out | {"score_at_truth": total(model_at(e2, truth), fitted)[0]}
    if arm == "own":
        out["oracle"] = oracle(held, centres, geometry)
    later = (FIT_END, HELD_OUT_END)
    plain, n = total(model_at(e1, out["e1"]["x"]), later)
    out["held_out"] = {"targets": n}
    for name, pool in (("gain", fits), ("gain_with_reset", [*fits, out.get("reset", {})])):
        done = [f for f in pool if "score" in f]
        if done:
            best = max(done, key=lambda f: float(f["score"]))
            out["held_out"][name] = total(model_at(e2, best["x"]), later)[0] - plain
    return out


def _failures(arm: str, mine: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Starts that failed by the declared rule. A boundary is an answer in ``uniform`` only."""
    out = []
    names = MAP_SLOPES
    for c in mine:
        lost = c.get("e1", {}).get("failure") not in {None, E1_WITHOUT_TAPER}
        if lost or len(c["fits"]) != STARTS[arm]:
            out += [{"catalogue": c["index"], "start": s, "why": "E1's fit failed"}
                    for s in range(STARTS[arm])]  # fmt: skip
            continue
        top = max((f["score"] for f in c["fits"] if "score" in f), default=-math.inf)
        for number, f in enumerate(c["fits"]):
            why = f["failure"]
            if arm == "uniform" and why in {f"on the box: {on}" for on in
                                            ([names[0]], [names[1]], list(names))}:  # fmt: skip
                why = None
            if why is None and not f["score"] >= top - SAME_MAXIMUM:
                why = f"ends {top - f['score']:.3g} nats below the best start"
            if why is not None:
                out.append({"catalogue": c["index"], "start": number, "why": why})
    return out


def _best(c: dict[str, Any], *, reset: bool = False) -> dict[str, Any]:
    pool = [*c["fits"], c["reset"]] if reset and "reset" in c else c["fits"]
    done = [f for f in pool if "score" in f]
    return max(done, key=lambda f: float(f["score"]))


def _spread(values: Sequence[float]) -> dict[str, float]:
    v = np.asarray(values, dtype=np.float64)
    error = float(v.std(ddof=1)) / math.sqrt(v.size)
    return {
        "mean": float(v.mean()),
        "median": float(np.median(v)),
        "scatter": float(v.std(ddof=1)),
        "standard_error": error,
        "smallest": float(v.min()),
        "largest": float(v.max()),
    }


def _share_of(x: Sequence[float]) -> float:
    return 1.0 / (1.0 + math.exp(-x[SHARE]))


def _recipe_numbers(
    mine: Sequence[dict[str, Any]], best: Sequence[dict[str, Any]], gain_key: str
) -> dict[str, Any]:
    """What the design's recipe found, for the ``own`` and ``uniform`` arms."""
    pairs = list(zip(best, mine, strict=True))
    out: dict[str, Any] = {
        "w_b": _spread([_share_of(b["x"]) for b in best]),
        "ln_sigma": _spread([b["x"][SIGMA] for b in best]),
        "gain_over_e1_in_the_fit_nats": _spread([b["score"] - c["e1"]["score"] for b, c in pairs]),
        "gain_over_e1_held_out_per_target": _spread(
            [c["held_out"][gain_key] / c["held_out"]["targets"] for c in mine]
        ),
        "error_of": {
            name: _spread([b["x"][k] - c["truth"][k] for b, c in pairs])
            for k, name in enumerate(SLOPES)
        },
    }
    if "oracle" in mine[0]:
        out |= {
            "oracle_w_b": _spread([c["oracle"]["w_b"] for c in mine]),
            "oracle_ln_sigma": _spread([c["oracle"]["ln_sigma"] for c in mine]),
            "w_b_minus_oracle": _spread([_share_of(b["x"]) - c["oracle"]["w_b"] for b, c in pairs]),
            "ln_sigma_minus_oracle": _spread(
                [b["x"][SIGMA] - c["oracle"]["ln_sigma"] for b, c in pairs]
            ),
        }
    return out


def _known_numbers(
    mine: Sequence[dict[str, Any]], best: Sequence[dict[str, Any]]
) -> tuple[dict[str, Any], bool]:
    error = np.asarray([b["x"] for b in best]) - np.asarray([c["truth"] for c in mine])
    scatter = error.std(axis=0, ddof=1)
    in_errors = error.mean(axis=0) / (scatter / math.sqrt(len(error)))
    above = sum(b["score"] >= c["score_at_truth"] for b, c in zip(best, mine, strict=True))
    names = (
        *("logit_omega" if name == "omega" else name for name in SLOPES),
        "logit_w_b",
        "ln_sigma",
    )
    numbers = {
        "best_score_at_least_the_truths": above,
        "parameters": {
            name: {
                "truth": mine[0]["truth"][k],
                "bias": float(error[:, k].mean()),
                "scatter": float(scatter[k]),
                "bias_in_standard_errors": float(in_errors[k]),
            }
            for k, name in enumerate(names)
        },
    }
    return numbers, bool(above == len(mine) and np.all(np.abs(in_errors) <= BIAS_LIMIT))


def summarise(catalogues: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """The declared marks, per arm, on the declared starts. What the added start finds is beside
    them, under ``with_reset``, and is judged by nothing."""
    out: dict[str, Any] = {"label": "SYNTHETIC"}
    for arm in ARMS:
        mine = sorted((c for c in catalogues if c["arm"] == arm), key=lambda c: int(c["index"]))
        if [c["index"] for c in mine] != list(range(CATALOGUES)):
            msg = f"{arm}: need catalogues 0 to {CATALOGUES - 1}, once each"
            raise ValueError(msg)
        failures = _failures(arm, mine)
        starts = CATALOGUES * STARTS[arm]
        if not all(any("score" in f for f in c["fits"]) for c in mine):
            out[arm] = {"starts": starts, "failures": failures, "passed": False}
            continue
        best = [_best(c) for c in mine]
        share = 1.0 - len(failures) / starts
        part: dict[str, Any] = {
            "starts": starts,
            "failures": failures,
            "share_of_starts_that_succeed": share,
            "targets": [c["targets"] for c in mine],
            "map_events": [c["map_events"] for c in mine],
            "median_evaluations": float(
                np.median([f["evaluations"] for c in mine for f in c["fits"]])
            ),
        }
        if arm == "known":
            numbers, passed = _known_numbers(mine, best)
            out[arm] = part | numbers | {"passed": bool(passed and share >= SUCCESS_SHARE)}
            continue
        numbers = _recipe_numbers(mine, best, "gain")
        better = [_best(c, reset=True) for c in mine]
        part |= numbers | {
            "e1_ended_without_a_taper": sum(c["e1"]["failure"] is not None for c in mine),
            "with_reset": _recipe_numbers(mine, better, "gain_with_reset")
            | {
                "catalogues_with_a_reset_start": sum("reset" in c for c in mine),
                "catalogues_where_it_ends_higher": sum(
                    b["score"] > a["score"] + SAME_MAXIMUM
                    for a, b in zip(best, better, strict=True)
                ),
                "nats_it_adds": _spread(
                    [b["score"] - a["score"] for a, b in zip(best, better, strict=True)]
                ),
            },
        }
        if arm == "uniform":
            passed = numbers["gain_over_e1_in_the_fit_nats"]["smallest"] >= -SAME_MAXIMUM
        else:
            passed = (
                share >= SUCCESS_SHARE
                and abs(numbers["w_b_minus_oracle"]["mean"]) <= SHARE_BIAS
                and abs(numbers["ln_sigma_minus_oracle"]["mean"]) <= LOG_SIGMA_BIAS
            )
        out[arm] = part | {"passed": bool(passed)}
    return out | {"passed": all(out[arm]["passed"] for arm in ARMS)}


# --------------------------------------------------------------------------- the command
def combine(paths: Sequence[Path]) -> dict[str, Any]:
    """One evidence file, judged. Fits are pooled; what is missing is named and fails it."""
    out: dict[str, Any] = {}
    fits: list[dict[str, Any]] = []
    timings: list[dict[str, Any]] = []
    for path in paths:
        given = json.loads(path.read_text())
        if "processor_seconds" in given:
            timings.append(given)
            continue
        fits += given.pop("fits", [])
        if set(given) & set(out):
            msg = f"{path}: {sorted(set(given) & set(out))} already given"
            raise ValueError(msg)
        out |= given
    if fits:
        out |= {"recovery": summarise(fits), "fits": fits}
    out |= {"timings": timings, "cost": judge_cost(timings)}
    missing = sorted({*PARTS, "recovery"} - set(out))
    return out | {"complete": {"missing": missing, "passed": not missing}}


def judge_cost(timings: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """ADR-0092's limits, on every E2 pass over the whole of SCEDC_20's training period."""
    whole = [
        t for t in timings
        if (t["dataset"], t["fold"], t["model"], t["method"])
        == ("SCEDC_20", "training", "E2", "fast")
    ]  # fmt: skip
    plain = [t["processor_seconds"] for t in whole if not t["gradients"]]
    slopes = [t["processor_seconds"] for t in whole if t["gradients"]]
    if not plain or not slopes:
        return {"passes": len(whole), "passed": False}
    ratio = max(slopes) / min(plain)
    memory = max(t["peak_memory_gb"] for t in whole)
    return {
        "passes": len(whole),
        "slowest_pass_seconds": max(plain),
        "largest_ratio_with_derivatives": ratio,
        "peak_memory_gb": memory,
        "passed": bool(max(plain) < PASS_SECONDS and ratio <= SLOPES_RATIO and memory < MEMORY_GB),
    }


PARTS: dict[str, Callable[[], dict[str, Any]]] = {
    "integral": integral_check,
    "values": value_check,
    "differences": difference_check,
    "leakage": map_leakage,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="recorded_event_map_check", description=__doc__)
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("--part", choices=(*PARTS, "fits"))
    what.add_argument("--combine", type=Path, nargs="+")
    parser.add_argument("--arm", choices=ARMS, default="known")
    parser.add_argument("--first", type=int, default=0)
    parser.add_argument("--count", type=int, default=1)
    parser.add_argument("--out", type=Path)
    options = parser.parse_args(argv)
    result: dict[str, Any]
    if options.combine:
        result = combine(options.combine)
    elif options.part == "fits":
        chosen = range(options.first, options.first + options.count)
        result = {"fits": [fit_catalogue(options.arm, i) for i in chosen]}
    else:
        result = {options.part: PARTS[options.part]()}
    text = json.dumps(result, indent=1, sort_keys=True) + "\n"
    if options.out is not None:
        options.out.write_text(text)
    else:
        sys.stdout.write(text)
    checks = [v for v in result.values() if isinstance(v, dict)]
    return 0 if all(v.get("passed", True) for v in checks) else 1


if __name__ == "__main__":
    sys.exit(main())

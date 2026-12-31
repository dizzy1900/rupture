"""The engine's own acceptance checks on SYNTHETIC catalogues. Nothing here reads a real catalogue.

Every number this module produces comes from simulated catalogues with declared parameters, and is
labelled SYNTHETIC wherever it is written. The thresholds below come from the design document
(``docs/FORECASTER_DESIGN.md`` at 2ad30ff, stages S1 and S2) and from the specification of
ADR-0078. They were committed together with the evidence file, so this repository's history does
not show that they preceded the runs. A test pins each one, so moving one later is visible.

Arms, each a set of replicates drawn from :func:`rupture.scoring.recorded_event.synthetic.simulate`:

``hard``
    Events removed by the declared hard law. Scored at the true parameters with the all-source
    intensity (every event a source, available only on synthetic data), E0 and E1. Gives the
    held-out calibration and time-rescaling checks, the two known-answer controls, and the fit of
    ``mu0``, ``k0`` and the weight exponent on the first 80 % of each catalogue.
``soft``
    Events removed by a soft detection law, so that recorded rows lie below the curve as they do
    on real data. Adds E1s, and measures what the score's assumption (every event above the curve
    is recorded) costs when it is slightly false.
``none``
    Nothing removed; the curve still declares the domain. E0 is then the true model.
``bias``
    Compensators only, hard law, many replicates: the plug-in bias quoted in ADR-0078.

Run in resumable chunks, each well inside five minutes::

    python -m rupture.pipelines.recorded_event_checks run --arm hard --first 0 --count 50 --out DIR
    python -m rupture.pipelines.recorded_event_checks summarise --chunks DIR --out FILE
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import math
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy.optimize import minimize_scalar
from scipy.stats import kstest

from rupture.domain.recorded_events import (
    BinnedMagnitudeLaw,
    CompletenessCurve,
    LevelSteps,
    event_levels,
    event_raw_curve,
    level_steps,
)
from rupture.scoring.recorded_event.geometry import (
    RegionGeometry,
    haversine_km,
    kernel_mass_in_region,
)
from rupture.scoring.recorded_event.gradient import ScoreSlopes, score_with_slopes
from rupture.scoring.recorded_event.kernels import EtasParameters, kappa, spatial_scale
from rupture.scoring.recorded_event.model import (
    Detection,
    IntensityModel,
    SourceRule,
    WeightRule,
    all_source_intensity,
    detection_weight,
    hard_detection,
    plain_etas,
    probit_detection,
    recorded_event_etas_i,
    soft_recorded_event_etas_i,
)
from rupture.scoring.recorded_event.score import (
    EngineOptions,
    RecordedCatalogue,
    ScoreTable,
    evaluate,
    source_kernel_mass,
)
from rupture.scoring.recorded_event.synthetic import (
    SyntheticCatalogue,
    SyntheticSetup,
    Thinning,
    default_setup,
    simulate,
)

FloatArray = npt.NDArray[np.float64]

ARMS = ("hard", "soft", "none", "bias")
SEED = 20261227
"""Not the seed of ADR-0073's check (20261225) nor of the specification's pilot (20261226)."""
SOFT_SIGMA = 0.2
FIT_FRACTION = 0.8
KS_LEVEL = 0.05
RAISED_SCALE = 0.5
BOOTSTRAP_RESAMPLES = 10_000
SMALL_BLOCKS = EngineOptions(source_block=512, target_block=64, piece_block=64)

# Thresholds of the design and the specification. Do not edit after a run.
CALIBRATION_TOLERANCE = 0.01  # tests 17 and 18: compensator over count, within this of 1
HELD_OUT_TOLERANCE = 0.005  # design stage S1(e): fitted E1, held-out compensator over count
Z_LIMIT = 3.0
KS_REJECTION_RANGE = (0.02, 0.09)
PLUG_IN_TOLERANCE = 0.02  # test 19: E1 compensator over the all-source compensator
PC1_MINIMUM_GAIN = 0.03  # nats per event, all-source over E0 at true parameters
PC2_RELATIVE_TOLERANCE = 0.15


# --------------------------------------------------------------------------- brute force
def exact_radial_mass(
    radius: npt.ArrayLike, delta: float, rho: float, earth_radius_km: float | None, order: int = 240
) -> FloatArray:
    """Kernel mass within geodesic distance ``radius``, with the sphere's exact area element.

    ``integral_0^L rho * exp(-rho * l) * sinc(x(l) / Re) dl`` with ``l = ln(1 + x**2 / delta)``,
    by Gauss-Legendre. No series in ``x / Re`` is used, so it checks the series in
    :func:`rupture.scoring.recorded_event.kernels.radial_mass` rather than repeating it.
    """
    r = np.atleast_1d(np.asarray(radius, dtype=np.float64))
    upper = np.log1p(r * r / delta)
    x, w = np.polynomial.legendre.leggauss(order)
    nodes = 0.5 * upper[:, None] * (x[None, :] + 1.0)
    distance = np.sqrt(delta * np.expm1(nodes))
    area = 1.0 if earth_radius_km is None else np.sinc(distance / earth_radius_km / math.pi)
    return np.asarray(0.5 * upper * ((rho * np.exp(-rho * nodes) * area) @ w), dtype=np.float64)


def brute_force_kernel_mass(
    lon: float,
    lat: float,
    delta: float,
    rho: float,
    geometry: RegionGeometry,
    *,
    rays: int = 4000,
    samples: int = 500,
) -> float:
    """``P`` for one source by rays: where each ray is inside the region, and the mass along it.

    It shares nothing with the boundary line integral: membership is tested point by point on
    geodesics leaving the source, crossings are located by bisection, and the radial mass uses the
    exact area element. Slow, and only for checking.
    """
    from rupture.scoring.recorded_event.synthetic import _displace  # noqa: PLC0415

    radius = geometry.earth_radius_km
    v = geometry.vertices
    if radius is None:
        reach = float(np.max(np.hypot(v[:, 0] - lon, v[:, 1] - lat))) * 1.05
    else:
        reach = float(np.max(haversine_km(lon, lat, v[:, 0], v[:, 1], radius))) * 1.05
    bearing = 2.0 * math.pi * (np.arange(rays) + 0.5) / rays
    grid = np.concatenate(([0.0], np.geomspace(1e-7, reach, samples)))

    def inside(distance: FloatArray, angle: FloatArray) -> npt.NDArray[np.bool_]:
        x, y = _displace(
            np.full(distance.shape, lon), np.full(distance.shape, lat), distance, angle, radius
        )
        return geometry.contains(x.ravel(), y.ravel()).reshape(distance.shape)

    state = inside(
        np.broadcast_to(grid[None, :], (rays, grid.size)).copy(), bearing[:, None] + 0.0 * grid
    )
    ray, step = np.nonzero(state[:, 1:] != state[:, :-1])
    lo, hi = grid[step].copy(), grid[step + 1].copy()
    lo_state = state[ray, step]
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        same = inside(mid, bearing[ray]) == lo_state
        lo, hi = np.where(same, mid, lo), np.where(same, hi, mid)
    crossing = 0.5 * (lo + hi)
    mass = exact_radial_mass(crossing, delta, rho, radius)
    # Leaving the region adds the mass inside the crossing; entering it takes that mass away.
    signed = np.where(lo_state, mass, -mass)
    total = float(np.sum(signed)) + float(np.sum(state[:, -1])) * float(
        exact_radial_mass(reach, delta, rho, radius)[0]
    )
    return total / rays


# --------------------------------------------------------------------------- leakage
IntArray = npt.NDArray[np.int64]
Relevel = Callable[[FloatArray, IntArray], tuple[IntArray, FloatArray]]
MakeSteps = Callable[[FloatArray, IntArray, tuple[float, float]], LevelSteps]
Rebuild = Callable[[IntensityModel, RecordedCatalogue, LevelSteps], IntensityModel]


def leakage_mismatches(  # noqa: PLR0915, PLR0917 - one recipe; a catalogue and how to level it
    catalogue: RecordedCatalogue,
    relevel: Relevel,
    make_steps: MakeSteps,
    models: Sequence[IntensityModel],
    law: BinnedMagnitudeLaw,
    geometry: RegionGeometry,
    window: tuple[float, float],
    *,
    instants: int,
    seed: int,
    detection: Detection | None = None,
    options: EngineOptions | None = None,
    slopes: bool = False,
    rebuild: Rebuild | None = None,
    in_sample: bool = False,
) -> dict[str, int]:
    """Change the catalogue at or after random instants and count what moves before them.

    Each instant is the time of an in-domain row ``m``. Every row after ``m`` is deleted, or
    altered (time, place and magnitude), or joined by appended rows, one of them sharing ``m``'s
    own timestamp. The level of every row up to ``m``, the rate and the space-integrated rate at
    every target up to ``m``, and the compensator of every interval between consecutive targets up
    to ``m`` are then compared **bit for bit** with the unaltered catalogue's. The returned counts
    are of values that differ, and ``largest_ulp`` is the largest difference in units of the last
    place: a rounding difference is one or two, a look-ahead is millions.

    ``relevel(days, bins)`` returns the level and raw curve of every row, and ``make_steps`` the
    level function, so that the curve stays whatever the caller declared. With ``slopes`` the
    derivatives of :mod:`rupture.scoring.recorded_event.gradient` are compared as well. ``rebuild``
    makes each model anew from the altered rows, for a model that is itself made of rows: E2's map.
    ``in_sample`` is the engine's, and only a check that wants a leak found sets it.
    """
    if not bool(np.all(catalogue.recorded_rows())):
        msg = "the leakage check takes a catalogue of recorded rows only"
        raise ValueError(msg)
    rng = np.random.default_rng(seed)
    opt = options or SMALL_BLOCKS
    lo, hi = window
    first = min(lo, float(catalogue.days[0]))
    targets = np.flatnonzero(catalogue.in_domain() & (catalogue.days > lo) & (catalogue.days < hi))
    instants_t = np.unique(catalogue.days[targets])
    edges = np.concatenate(([lo], instants_t))
    base_windows = list(zip(edges[:-1].tolist(), edges[1:].tolist(), strict=True))
    last_window = (float(edges[-1]), hi)
    base_steps = make_steps(catalogue.days, catalogue.bin_index, (first, hi))

    def scored(
        m: IntensityModel, rows: RecordedCatalogue, steps: LevelSteps, windows: Any
    ) -> tuple[ScoreTable, ScoreSlopes | None]:
        made = m if rebuild is None else rebuild(m, rows, steps)
        given = (made, rows, law, steps, geometry, windows)
        if slopes:
            return score_with_slopes(*given, options=opt, in_sample=in_sample)
        table = evaluate(*given, detection=detection, options=opt, in_sample=in_sample)
        return table, None

    base = {m.name: scored(m, catalogue, base_steps, [*base_windows, last_window]) for m in models}
    out = dict.fromkeys(
        ("instants", "level", "thinning", "rate", "temporal_rate", "compensator"), 0
    )
    out |= {"compared_levels": 0, "compared_rates": 0, "compared_compensators": 0}
    out["largest_ulp"] = 0
    if slopes:
        out |= {"rate_slopes": 0, "compensator_slopes": 0, "kernel_mass_slopes": 0}
    top = law.top_level
    for pick in rng.choice(targets[1:-1], size=min(instants, targets.size - 2), replace=False):
        m = int(pick)
        kind = int(rng.integers(3))
        days, lon, lat, bins = (
            catalogue.days[: m + 1],
            catalogue.lon[: m + 1],
            catalogue.lat[: m + 1],
            catalogue.bin_index[: m + 1],
        )
        if kind >= 1:
            n_after = len(catalogue) - m - 1 if kind == 1 else 5
            later = np.sort(days[-1] + rng.random(n_after) * (hi - days[-1]))
            if kind == 2:
                later[0] = days[-1]  # a row sharing the instant: it must change nothing at it
            later = np.sort(later)
            v = geometry.vertices
            days = np.concatenate((days, later))
            lon = np.concatenate((lon, rng.uniform(v[:, 0].min(), v[:, 0].max(), n_after)))
            lat = np.concatenate((lat, rng.uniform(v[:, 1].min(), v[:, 1].max(), n_after)))
            bins = np.concatenate((bins, rng.integers(0, top + 1, n_after)))
        level, raw = relevel(days, bins)
        altered = RecordedCatalogue(
            days=days,
            lon=lon,
            lat=lat,
            bin_index=bins,
            level=level,
            raw_curve=raw,
            dataset=catalogue.dataset,
            read_before=catalogue.read_before,
            origin=catalogue.origin,
        )
        t_m = float(catalogue.days[m])
        n_before = int(np.searchsorted(instants_t, t_m, side="right"))
        end = min(hi, t_m + 1e-3)
        windows = [*base_windows[:n_before], (t_m, end)]
        steps = make_steps(days, bins, (first, end))
        out["instants"] += 1
        out["level"] += int(np.sum(level[: m + 1] != catalogue.level[: m + 1]))
        out["compared_levels"] += m + 1
        for model in models:
            table, now_slopes = scored(model, altered, steps, windows)
            ref, ref_slopes = base[model.name]
            upto = int(np.searchsorted(ref.target_row, m, side="right"))
            keep = table.target_row <= m
            compared = [
                ("rate", table.log_rate[keep], ref.log_rate[:upto]),
                ("temporal_rate", table.log_temporal_rate[keep], ref.log_temporal_rate[:upto]),
                ("thinning", table.log_thinning()[keep], ref.log_thinning()[:upto]),
                (
                    "compensator",
                    table.exposure_by_level[:n_before],
                    ref.exposure_by_level[:n_before],
                ),
            ]
            if now_slopes is not None and ref_slopes is not None:
                a, b = now_slopes, ref_slopes
                compared += [
                    ("rate_slopes", a.log_rate[keep], b.log_rate[:upto]),
                    (
                        "compensator_slopes",
                        a.exposure_by_level[:n_before],
                        b.exposure_by_level[:n_before],
                    ),
                    ("kernel_mass_slopes", a.kernel_mass[: m + 1], b.kernel_mass[: m + 1]),
                ]
            for name, now, then in compared:
                out[name] += _differs(now, then)
                out["largest_ulp"] = max(out["largest_ulp"], _largest_ulp(now, then))
            out["compared_rates"] += upto
            out["compared_compensators"] += n_before
    return out


def _differs(a: npt.NDArray[Any], b: npt.NDArray[Any]) -> int:
    if a.shape != b.shape:
        return max(a.size, b.size)
    return int(np.sum(a.view(np.int64) != b.view(np.int64)))


def _largest_ulp(a: npt.NDArray[Any], b: npt.NDArray[Any]) -> int:
    """The largest gap in representable numbers; the maximum integer if the shapes differ."""
    if a.shape != b.shape:
        return int(np.iinfo(np.int64).max)
    if not a.size:
        return 0
    x, y = a.astype(np.float64), b.astype(np.float64)
    with np.errstate(invalid="ignore"):
        gap = np.abs(x - y) / np.spacing(np.maximum(np.abs(x), np.abs(y)))
    gap = np.where(x == y, 0.0, gap)
    return int(np.max(np.nan_to_num(gap, nan=1e18, posinf=1e18)))


# --------------------------------------------------------------------------- replicates
def _residual_ks(table: ScoreTable) -> float:
    increments = table.compensator()
    return float(kstest(increments, "expon").pvalue) if increments.size else math.nan


def _intervals(
    catalogue: RecordedCatalogue, window: tuple[float, float]
) -> list[tuple[float, float]]:
    lo, hi = window
    inside = catalogue.in_domain() & (catalogue.days > lo) & (catalogue.days < hi)
    edges = np.concatenate(([lo], np.unique(catalogue.days[inside])))
    return list(zip(edges[:-1].tolist(), edges[1:].tolist(), strict=True))


def _model_numbers(table: ScoreTable) -> dict[str, float]:
    by_level = table.compensator_by_level().sum(axis=0)
    return {
        "compensator": float(by_level.sum()),
        "compensator_raised": float(by_level[1:].sum()),
        "sum_log_rate": float(np.sum(table.log_rate)),
        "sum_log_temporal_rate": float(np.sum(table.log_temporal_rate)),
        "max_weight": table.max_source_weight,
    }


def _fit_scales(
    rate_bg: FloatArray, rate_trig: FloatArray, comp_bg: float, comp_trig: float
) -> tuple[float, float, float]:
    """Maximise ``sum ln(a * bg_i + b * trig_i) - a * comp_bg - b * comp_trig`` over ``a, b >= 0``.

    The objective is concave. The fixed point used is the EM update for a two-component mixture
    of intensities, which rises monotonically.
    """
    a = b = 1.0
    value = -math.inf
    for _ in range(500):
        total = a * rate_bg + b * rate_trig
        share = a * rate_bg / total
        a_new = float(np.sum(share)) / comp_bg
        b_new = float(np.sum(1.0 - share)) / comp_trig if comp_trig > 0.0 else 0.0
        new = float(np.sum(np.log(a_new * rate_bg + b_new * rate_trig))) - (
            a_new * comp_bg + b_new * comp_trig
        )
        a, b = a_new, b_new
        if abs(new - value) < 1e-10:
            value = new
            break
        value = new
    return a, b, value


def _held_out_fit(
    catalogue: RecordedCatalogue,
    setup: SyntheticSetup,
    steps: LevelSteps,
    mass: FloatArray,
) -> dict[str, float]:
    """Design stage S1(e): E1 with ``mu0``, ``k0`` and the weight exponent fitted on the first
    80 % of the window, then judged on the rest by its compensator and by time-rescaling."""
    lo, hi = setup.window
    split = lo + FIT_FRACTION * (hi - lo)
    p, law, geometry = setup.parameters, setup.law, setup.geometry

    def parts(eta: float, windows: list[tuple[float, float]]) -> ScoreTable:
        model = IntensityModel(
            name="E1",
            parameters=p,
            sources=recorded_event_etas_i(p).sources,
            weights=recorded_event_etas_i(p).weights,
            weight_exponent=eta,
        )
        return evaluate(
            model, catalogue, law, steps, geometry, windows, kernel_mass=mass, options=SMALL_BLOCKS
        )

    def negative(eta: float) -> float:
        table = parts(eta, [(lo, split), (split, hi)])
        mine = table.target_window == 0
        rate = np.exp(table.log_rate[mine])
        bg = np.full(rate.size, p.mu)
        _, _, value = _fit_scales(
            bg,
            rate - bg,
            float(table.background_part()[0]),
            float(table.compensator()[0] - table.background_part()[0]),
        )
        return -value

    best = minimize_scalar(negative, bounds=(0.0, 2.0), method="bounded", options={"xatol": 0.02})
    eta = float(best.x)
    table = parts(eta, [(lo, split), (split, hi)])
    mine = table.target_window == 0
    rate = np.exp(table.log_rate[mine])
    bg = np.full(rate.size, p.mu)
    a, b, _ = _fit_scales(
        bg,
        rate - bg,
        float(table.background_part()[0]),
        float(table.compensator()[0] - table.background_part()[0]),
    )
    comp_bg = float(table.background_part()[1])
    comp_trig = float(table.compensator()[1]) - comp_bg
    held_out_n = int(np.sum(table.target_window == 1))
    inside = catalogue.in_domain() & (catalogue.days > split) & (catalogue.days < hi)
    edges = np.concatenate(([split], np.unique(catalogue.days[inside])))
    ks = math.nan
    if edges.size > 1:
        fine = parts(eta, list(zip(edges[:-1].tolist(), edges[1:].tolist(), strict=True)))
        increments = a * fine.background_part() + b * (fine.compensator() - fine.background_part())
        ks = float(kstest(increments, "expon").pvalue)
    return {
        "eta": eta,
        "mu_scale": a,
        "k0_scale": b,
        "held_out_n": held_out_n,
        "held_out_compensator": a * comp_bg + b * comp_trig,
        "held_out_ks_p": ks,
    }


ETA_PROFILE = (0.25, 0.5, 0.75)
"""Exponents of the E1 weight scored beside 0 (unit weights) and 1 (E1 as derived)."""


def _level_weighted(parameters: EtasParameters, name: str, exponent: float) -> IntensityModel:
    return IntensityModel(
        name=name,
        parameters=parameters,
        sources=SourceRule.IN_DOMAIN,
        weights=WeightRule.LEVEL,
        weight_exponent=exponent,
    )


def replicate(arm: str, index: int, seed: int = SEED) -> dict[str, Any]:
    """Every number one SYNTHETIC catalogue contributes to ``arm``."""
    thinning: Thinning = {"hard": "hard", "bias": "hard", "soft": "soft", "none": "none"}[arm]  # type: ignore[assignment]
    setup = default_setup(thinning, sigma=SOFT_SIGMA if thinning == "soft" else 0.0)
    arm_id = ARMS.index(arm)
    cat: SyntheticCatalogue = simulate(np.random.default_rng([seed, arm_id, index]), setup)
    full = cat.complete()
    steps = cat.steps()
    p, law, geometry = setup.parameters, setup.law, setup.geometry
    window = [setup.window]
    mass = source_kernel_mass(p, full, law, geometry, SMALL_BLOCKS)
    in_window = (full.days >= setup.window[0]) & (full.days < setup.window[1])
    targets = full.in_domain() & in_window
    out: dict[str, Any] = {
        "arm": arm,
        "index": index,
        "n_events_in_window": int(np.sum(in_window)),
        "n_recorded_in_window": int(np.sum(in_window & full.recorded_rows())),
        "n_targets": int(np.sum(targets)),
        "n_targets_raised": int(np.sum(targets & (full.level > 0))),
        "n_recorded_below_curve": int(
            np.sum(in_window & full.recorded_rows() & (full.bin_index < full.level))
        ),
    }
    detection = (
        probit_detection(CompletenessCurve(coefficients=setup.curve, sigma=setup.sigma, z=setup.z))
        if thinning == "soft"
        else hard_detection()
    )

    def score(model: IntensityModel, **kwargs: Any) -> ScoreTable:
        return evaluate(
            model,
            full,
            law,
            steps,
            geometry,
            kwargs.pop("windows", window),
            kernel_mass=mass,
            options=SMALL_BLOCKS,
            detection=detection,
            **kwargs,
        )

    models = [all_source_intensity(p), plain_etas(p), recorded_event_etas_i(p)]
    if arm == "bias":
        for model in (models[0], models[2]):
            out[model.name] = {
                "compensator": float(score(model, compensator_only=True).compensator().sum())
            }
        return out
    if arm == "soft":
        models += [soft_recorded_event_etas_i(p), _level_weighted(p, "in-domain-unit", 0.0)]
    if arm == "hard":
        models += [_level_weighted(p, f"E1-eta-{eta}", eta) for eta in ETA_PROFILE]
    for model in models:
        out[model.name] = _model_numbers(score(model))
    if arm == "hard":
        # Negative controls for any criterion meant to show that the weights help:
        # the same weights handed to the wrong sources, and their reciprocals.
        sources = np.flatnonzero(full.in_domain())
        weight = np.ones(len(full), dtype=np.float64)
        weight[sources] = law.source_weight(p.alpha)[full.level[sources]]
        shuffled = weight.copy()
        shuffled[sources] = np.random.default_rng([seed, 99, index]).permutation(weight[sources])
        for name, override in (("E1-shuffled", shuffled), ("E1-inverse", 1.0 / weight)):
            control = _level_weighted(p, name, 1.0)
            out[name] = _model_numbers(score(control, source_weight_override=override))
    intervals = _intervals(full, setup.window)
    if intervals:
        exact = models[1] if arm == "none" else models[0]
        fine = score(exact, windows=intervals, compensator_only=True)
        out[exact.name]["ks_p"] = _residual_ks(fine)
    if arm == "soft":
        weight = detection_weight(full.raw_curve, law, p.alpha, detection)  # type: ignore[arg-type]
        offspring = kappa(p, full.bin_index, law.delta_m)
        out["weighted_recorded_productivity"] = float(
            np.sum((weight * offspring)[full.recorded_rows()])
        )
        out["complete_productivity"] = float(np.sum(offspring))
    if arm == "hard":
        recorded_only = cat.as_recorded()
        out["held_out"] = _held_out_fit(recorded_only, setup, steps, mass[full.recorded_rows()])
    return out


# --------------------------------------------------------------------------- numerical checks
CHECK_REGION = RegionGeometry(
    ((-118.0, 33.0), (-114.5, 32.5), (-115.0, 36.0), (-117.0, 35.2), (-119.5, 36.5))
)
"""A five-sided region of roughly Californian size, for the kernel-mass check. Not a real region."""
NEAR_BOUNDARY_KM = 5.0


def _boundary_distance_km(lon: float, lat: float, geometry: RegionGeometry) -> float:
    starts, _ = geometry.boundary(0.002)
    return float(np.min(haversine_km(lon, lat, starts[:, 0], starts[:, 1])))


def kernel_mass_check(n_sources: int = 200, n_near: int = 50, seed: int = SEED) -> dict[str, Any]:
    """Acceptance test 13 on SYNTHETIC source positions: line integral against brute force."""
    rng = np.random.default_rng([seed, 13])
    geometry, p, law = CHECK_REGION, default_setup().parameters, default_setup().law
    v = geometry.vertices
    lon: list[float] = []
    lat: list[float] = []
    distance: list[float] = []
    while len(lon) < n_sources:
        near = len(lon) < n_near
        if near:
            edge = int(rng.integers(v.shape[0]))
            a, b = v[edge], v[(edge + 1) % v.shape[0]]
            base = a + rng.uniform(0.02, 0.98) * (b - a)
            inward = np.array([-(b - a)[1], (b - a)[0]]) / float(np.hypot(*(b - a)))
            x, y = base + rng.uniform(0.002, 0.04) * inward
        else:
            x = rng.uniform(v[:, 0].min(), v[:, 0].max())
            y = rng.uniform(v[:, 1].min(), v[:, 1].max())
        if not bool(geometry.contains([x], [y])[0]):
            continue
        d = _boundary_distance_km(float(x), float(y), geometry)
        if near != (d < NEAR_BOUNDARY_KM):
            continue
        lon.append(float(x))
        lat.append(float(y))
        distance.append(d)
    xs, ys = np.asarray(lon), np.asarray(lat)
    bins = rng.choice(law.top_level + 1, size=n_sources, p=law.probabilities())
    bins[::7] = rng.integers(10, law.top_level + 1, size=bins[::7].size)  # some large sources too
    delta = spatial_scale(p, bins, law.delta_m)
    mine = kernel_mass_in_region(xs, ys, delta, p.rho, geometry)
    fine = kernel_mass_in_region(xs, ys, delta, p.rho, geometry, nodes=24, max_edge=0.025)
    brute = np.asarray(
        [
            brute_force_kernel_mass(xs[i], ys[i], float(delta[i]), p.rho, geometry)
            for i in range(n_sources)
        ]
    )
    offspring = kappa(p, bins, law.delta_m)
    error = np.abs(mine - brute)
    doubling = abs(float(np.sum(offspring * mine) / np.sum(offspring * fine)) - 1.0)
    return {
        "label": "SYNTHETIC",
        "n_sources": n_sources,
        "n_within_5_km_of_the_boundary": int(np.sum(np.asarray(distance) < NEAR_BOUNDARY_KM)),
        "smallest_boundary_distance_km": float(np.min(distance)),
        "smallest_mass": float(mine.min()),
        "largest_absolute_error": float(error.max()),
        "largest_absolute_error_near_boundary": float(error[:n_near].max()),
        "absolute_error_threshold": 1e-6,
        "relative_move_of_summed_offspring_on_doubling": doubling,
        "doubling_threshold": 1e-8,
        "passed": bool(error.max() <= 1e-6 and doubling < 1e-8),
    }


def _catalogue_curve(setup: SyntheticSetup) -> tuple[Relevel, MakeSteps]:
    law, curve = setup.law, setup.curve

    def relevel(days: FloatArray, bins: IntArray) -> tuple[IntArray, FloatArray]:
        mags = law.m_ref + law.delta_m * bins
        level = event_levels(
            days, mags, curve=curve, m_ref=law.m_ref, delta_m=law.delta_m, max_level=law.top_level
        )
        return level, event_raw_curve(days, mags, curve=curve, m_ref=law.m_ref)

    def make_steps(days: FloatArray, bins: IntArray, window: tuple[float, float]) -> LevelSteps:
        return level_steps(
            days,
            law.m_ref + law.delta_m * bins,
            curve=curve,
            m_ref=law.m_ref,
            delta_m=law.delta_m,
            window=window,
            max_level=law.top_level,
        )

    return relevel, make_steps


LEAKAGE_SPAN_DAYS = (40.0, 340.0)
"""Auxiliary and end day of the catalogues the leakage check alters. Shorter than the default so
that 200 instants, three models and a re-levelled catalogue each fit one command."""


def leakage_check(
    catalogues: int = 4,
    instants: int = 50,
    seed: int = SEED,
    options: EngineOptions = SMALL_BLOCKS,
    slopes: bool = False,
) -> dict[str, Any]:
    """Acceptance test 4: 200 random instants over four SYNTHETIC catalogues with soft thinning."""
    setup = dataclasses.replace(
        default_setup("soft", sigma=SOFT_SIGMA),
        auxiliary_days=LEAKAGE_SPAN_DAYS[0],
        end_days=LEAKAGE_SPAN_DAYS[1],
    )
    relevel, make_steps = _catalogue_curve(setup)
    p = setup.parameters
    models = [plain_etas(p), recorded_event_etas_i(p), soft_recorded_event_etas_i(p)]
    if slopes:
        models = [plain_etas(p), dataclasses.replace(models[1], weight_exponent=0.7)]
    total: dict[str, int] = {}
    rows = 0
    same_levels = True
    for index in range(catalogues):
        rec = simulate(np.random.default_rng([seed, 4, index]), setup).as_recorded()
        level, raw = relevel(rec.days, rec.bin_index)
        same_levels = same_levels and bool(np.array_equal(level, rec.level))
        base = RecordedCatalogue(
            days=rec.days,
            lon=rec.lon,
            lat=rec.lat,
            bin_index=rec.bin_index,
            level=level,
            raw_curve=raw,
            dataset=rec.dataset,
        )
        rows += len(base)
        counts = leakage_mismatches(
            base,
            relevel,
            make_steps,
            models,
            setup.law,
            setup.geometry,
            setup.window,
            instants=instants,
            seed=seed + index,
            detection=probit_detection(
                CompletenessCurve(coefficients=setup.curve, sigma=setup.sigma)
            ),
            options=options,
            slopes=slopes,
        )
        for key, value in counts.items():
            total[key] = total.get(key, 0) + value
    judged = ["level", "thinning", "rate", "temporal_rate", "compensator"]
    if slopes:
        judged += ["rate_slopes", "compensator_slopes", "kernel_mass_slopes"]
    differing = sum(total[k] for k in judged)
    return {
        "label": "SYNTHETIC",
        "catalogues": catalogues,
        "rows": rows,
        "models": [m.name for m in models],
        "generator_levels_equal_domain_levels": same_levels,
        **total,
        # Two equal NaNs do not differ in bits; ``largest_ulp`` is huge for them.
        "passed": bool(
            differing == 0
            and total["largest_ulp"] == 0
            and total["instants"] == catalogues * instants
        ),
    }


def refinement_check(catalogues: int = 5, seed: int = SEED) -> dict[str, Any]:
    """Acceptance test 15: every quadrature order doubled, the densification halved."""
    moves: dict[str, list[float]] = {}
    for index in range(catalogues):
        setup = default_setup("soft", sigma=SOFT_SIGMA)
        cat = simulate(np.random.default_rng([seed, 15, index]), setup)
        rec, steps = cat.as_recorded(), cat.steps()
        detection = probit_detection(CompletenessCurve(coefficients=setup.curve, sigma=setup.sigma))
        for make in (plain_etas, recorded_event_etas_i, soft_recorded_event_etas_i):
            model = make(setup.parameters)
            pair = [
                evaluate(
                    model,
                    rec,
                    setup.law,
                    steps,
                    setup.geometry,
                    [setup.window],
                    detection=detection,
                    options=options,
                )
                for options in (SMALL_BLOCKS, SMALL_BLOCKS.refined())
            ]
            move = abs(pair[1].total() - pair[0].total()) / max(pair[0].n_targets, 1)
            moves.setdefault(model.name, []).append(move)
    # Not the built-in ``max``, which drops a NaN: one has to fail the check.
    worst = {name: float(np.max(values)) for name, values in moves.items()}
    return {
        "label": "SYNTHETIC",
        "catalogues": catalogues,
        "largest_move_nats_per_event": worst,
        "threshold": 1e-6,
        "passed": bool(worst) and all(move < 1e-6 for move in worst.values()),
    }


NUMERICS: dict[str, Callable[[], dict[str, Any]]] = {
    "kernel-mass": kernel_mass_check,
    "leakage": leakage_check,
    "refinement": refinement_check,
}


# --------------------------------------------------------------------------- summary
def _ratio(numerator: FloatArray, denominator: FloatArray) -> dict[str, float]:
    """A ratio of sums over catalogues, with a linearised standard error."""
    n = numerator.size
    value = float(numerator.sum() / denominator.sum())
    resid = numerator - value * denominator
    if n < 2 or not float(np.sum(resid**2)) > 0.0:
        return {"value": value, "standard_error": math.nan, "largest_replicate_share": math.nan}
    se = float(math.sqrt(n / (n - 1) * float(np.sum(resid**2))) / denominator.sum())
    return {
        "value": value,
        "standard_error": se,
        "largest_replicate_share": float(np.max(resid**2) / np.sum(resid**2)),
    }


def _interval(
    numerator: FloatArray, denominator: FloatArray, rng: np.random.Generator
) -> list[float]:
    """95 % percentile interval of a ratio of sums, resampling whole catalogues."""
    n = numerator.size
    picks = rng.integers(0, n, size=(BOOTSTRAP_RESAMPLES, n))
    draws = numerator[picks].sum(axis=1) / denominator[picks].sum(axis=1)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return [float(lo), float(hi)]


def _gain(rows: list[dict[str, Any]], a: str, b: str, key: str = "sum_log_rate") -> FloatArray:
    return np.asarray(
        [(r[a][key] - r[b][key]) - (r[a]["compensator"] - r[b]["compensator"]) for r in rows]
    )


RECOVERY_MINIMUM = 0.5
"""Design stage S2(a): the share of E0's loss against the complete-history model that a working
incompleteness baseline must recover."""


def _recovery(rows: list[dict[str, Any]], model: str, rng: np.random.Generator) -> dict[str, Any]:
    """``(model - E0) / (all-source - E0)`` at the true parameters, with the S2(a) verdict."""
    won = _gain(rows, model, "E0")
    available = _gain(rows, "all-source", "E0")
    n = np.asarray([r["n_targets"] for r in rows], dtype=np.float64)
    ratio = _ratio(won, available)
    share = {**ratio, "interval_95": _interval(won, available, rng)}
    beats = _interval(won, n, rng)[0] > 0.0
    return {
        "share_of_E0_loss_recovered": share,
        "minimum": RECOVERY_MINIMUM,
        "beats_E0_with_interval_excluding_zero": bool(beats),
        "passed": bool(beats and ratio["value"] >= RECOVERY_MINIMUM),
        "scope": (
            "true parameters, SYNTHETIC; the design states this gate for fitted models, "
            "which this module does not fit"
        ),
    }


def _finite(value: Any) -> Any:
    """Non-finite numbers become null, so the evidence file is strict JSON."""
    if isinstance(value, dict):
        return {key: _finite(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_finite(item) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def _near_one(stat: dict[str, float], tolerance: float) -> dict[str, Any]:
    z = (stat["value"] - 1.0) / stat["standard_error"]
    return {
        **stat,
        "z": z,
        "tolerance": tolerance,
        "passed": bool(abs(stat["value"] - 1.0) <= tolerance and abs(z) <= Z_LIMIT),
    }


def _rejections(p_values: FloatArray) -> dict[str, Any]:
    p = p_values[np.isfinite(p_values)]
    share = float(np.mean(p < KS_LEVEL))
    return {
        "catalogues": int(p.size),
        "rejection_share": share,
        "range": list(KS_REJECTION_RANGE),
        "passed": bool(KS_REJECTION_RANGE[0] <= share <= KS_REJECTION_RANGE[1]),
    }


def _gain_summary(
    rows: list[dict[str, Any]], a: str, b: str, rng: np.random.Generator
) -> dict[str, Any]:
    n = np.asarray([r["n_targets"] for r in rows], dtype=np.float64)
    out: dict[str, Any] = {}
    for label, key in (("gain", "sum_log_rate"), ("temporal_gain", "sum_log_temporal_rate")):
        g = _gain(rows, a, b, key)
        out[f"{label}_per_event"] = {**_ratio(g, n), "interval_95": _interval(g, n, rng)}
    out["share_of_catalogues_ahead"] = float(np.mean(_gain(rows, a, b) > 0.0))
    return out


def summarise(  # noqa: PLR0915 - one report
    rows: list[dict[str, Any]], numerics: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Turn the replicates of every arm into the numbers and verdicts of the evidence file."""
    rng = np.random.default_rng(SEED)
    by_arm: dict[str, list[dict[str, Any]]] = {}
    for row in sorted(rows, key=lambda r: (r["arm"], r["index"])):
        by_arm.setdefault(row["arm"], []).append(row)
    out: dict[str, Any] = {
        "label": "SYNTHETIC",
        "note": (
            "Every number here comes from simulated catalogues with declared parameters, scored "
            "at those parameters unless a fit is named. Nothing is an observation."
        ),
        "seed": SEED,
        "generator": "rupture.scoring.recorded_event.synthetic.default_setup",
        "replicates": {arm: len(r) for arm, r in by_arm.items()},
        "numerical_checks": dict(sorted((numerics or {}).items())),
    }

    def column(rows_: list[dict[str, Any]], *path: str) -> FloatArray:
        values = []
        for r in rows_:
            item: Any = r
            for key in path:
                item = item[key]
            values.append(item)
        return np.asarray(values, dtype=np.float64)

    hard = by_arm.get("hard", [])
    if hard:
        n = column(hard, "n_targets")
        events, recorded = column(hard, "n_events_in_window"), column(hard, "n_recorded_in_window")
        section: dict[str, Any] = {
            "targets": int(n.sum()),
            "share_of_events_missed": float(1.0 - recorded.sum() / events.sum()),
            "share_of_targets_in_raised_steps": float(
                column(hard, "n_targets_raised").sum() / n.sum()
            ),
            "largest_weight": float(column(hard, "E1", "max_weight").max()),
        }
        section["test_17_all_source_compensator_over_count"] = _near_one(
            _ratio(column(hard, "all-source", "compensator"), n), CALIBRATION_TOLERANCE
        )
        section["test_17_all_source_time_rescaling"] = _rejections(
            column(hard, "all-source", "ks_p")
        )
        for name in ("E1", "E0"):
            section[f"{name}_compensator_over_count"] = _ratio(column(hard, name, "compensator"), n)
        section["E1_over_E0"] = _gain_summary(hard, "E1", "E0", rng)
        pc1 = _gain_summary(hard, "all-source", "E0", rng)
        gain, temporal = pc1["gain_per_event"], pc1["temporal_gain_per_event"]
        pc1["minimum_gain"] = PC1_MINIMUM_GAIN
        pc1["passed"] = bool(
            gain["value"] >= PC1_MINIMUM_GAIN
            and gain["interval_95"][0] > 0.0
            and temporal["value"] > 0.0
            and temporal["interval_95"][0] > 0.0
        )
        section["pc_1_all_source_over_E0"] = pc1
        section["design_s2a_E1"] = _recovery(hard, "E1", rng)
        c = RAISED_SCALE
        n_raised = column(hard, "n_targets_raised")
        c_raised = column(hard, "all-source", "compensator_raised")
        measured = _ratio(-math.log(c) * n_raised - (1.0 - c) * c_raised, n)
        expected = (c - 1.0 - math.log(c)) * float(c_raised.sum() / n.sum())
        section["pc_2_known_size"] = {
            "scale_in_raised_steps": c,
            "measured_gain_per_event": measured,
            "expected_gain_per_event": expected,
            "z": (measured["value"] - expected) / measured["standard_error"],
            "relative_difference": measured["value"] / expected - 1.0,
            "passed": bool(
                abs(measured["value"] - expected) <= Z_LIMIT * measured["standard_error"]
                and abs(measured["value"] / expected - 1.0) <= PC2_RELATIVE_TOLERANCE
            ),
        }
        section["weight_controls"] = {
            name: {
                "over_E0": _gain_summary(hard, name, "E0", rng),
                "over_E1": _gain_summary(hard, name, "E1", rng),
            }
            for name in [f"E1-eta-{eta}" for eta in ETA_PROFILE] + ["E1-shuffled", "E1-inverse"]
        }
        held_n = column(hard, "held_out", "held_out_n")
        section["stage_s1e_fitted_E1_held_out_compensator_over_count"] = _near_one(
            _ratio(column(hard, "held_out", "held_out_compensator"), held_n), HELD_OUT_TOLERANCE
        )
        section["stage_s1e_fitted_E1_held_out_time_rescaling"] = _rejections(
            column(hard, "held_out", "held_out_ks_p")
        )
        section["stage_s1e_fitted_values"] = {
            key: {
                "mean": float(column(hard, "held_out", key).mean()),
                "standard_deviation": float(column(hard, "held_out", key).std(ddof=1)),
            }
            for key in ("eta", "mu_scale", "k0_scale")
        }
        out["hard_thinning_true_parameters"] = section

    soft = by_arm.get("soft", [])
    if soft:
        n = column(soft, "n_targets")
        events, recorded = column(soft, "n_events_in_window"), column(soft, "n_recorded_in_window")
        section = {
            "sigma": SOFT_SIGMA,
            "targets": int(n.sum()),
            "share_of_events_missed": float(1.0 - recorded.sum() / events.sum()),
            "recorded_rows_below_curve_per_target": float(
                column(soft, "n_recorded_below_curve").sum() / n.sum()
            ),
            "all_source_compensator_over_count": _ratio(
                column(soft, "all-source", "compensator"), n
            ),
            "all_source_time_rescaling": _rejections(column(soft, "all-source", "ks_p")),
            "E1s_weighted_recorded_productivity_over_complete": _ratio(
                column(soft, "weighted_recorded_productivity"),
                column(soft, "complete_productivity"),
            ),
        }
        for name in ("E0", "E1", "E1s"):
            section[f"{name}_compensator_over_count"] = _ratio(column(soft, name, "compensator"), n)
        for a, b in (
            ("all-source", "E0"),
            ("E1", "E0"),
            ("E1s", "E0"),
            ("E1s", "E1"),
            ("in-domain-unit", "E0"),
            ("E1", "in-domain-unit"),
            ("all-source", "E1s"),
        ):
            section[f"{a}_over_{b}"] = _gain_summary(soft, a, b, rng)
        section["design_s2a_E1"] = _recovery(soft, "E1", rng)
        section["design_s2a_E1s"] = _recovery(soft, "E1s", rng)
        out["soft_thinning_true_parameters"] = section

    complete = by_arm.get("none", [])
    if complete:
        n = column(complete, "n_targets")
        gain = _gain_summary(complete, "E1", "E0", rng)
        out["no_thinning_true_parameters"] = {
            "targets": int(n.sum()),
            "test_18_E0_compensator_over_count": _near_one(
                _ratio(column(complete, "E0", "compensator"), n), CALIBRATION_TOLERANCE
            ),
            "E0_time_rescaling": _rejections(column(complete, "E0", "ks_p")),
            "test_18_E1_over_E0": {
                **gain,
                "passed": bool(gain["gain_per_event"]["interval_95"][1] < 0.0),
            },
        }

    bias = by_arm.get("bias", [])
    if bias:
        stat = _ratio(column(bias, "E1", "compensator"), column(bias, "all-source", "compensator"))
        out["test_19_plug_in_bias"] = {
            "E1_compensator_over_all_source_compensator": stat,
            "tolerance": PLUG_IN_TOLERANCE,
            "passed": bool(abs(stat["value"] - 1.0) <= PLUG_IN_TOLERANCE),
            "all_source_compensator_over_count": _ratio(
                column(bias, "all-source", "compensator"), column(bias, "n_targets")
            ),
            "E1_compensator_over_count": _ratio(
                column(bias, "E1", "compensator"), column(bias, "n_targets")
            ),
        }
    return out


# --------------------------------------------------------------------------- command line
def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="simulate and score one chunk of replicates")
    run.add_argument("--arm", choices=ARMS, required=True)
    run.add_argument("--first", type=int, required=True)
    run.add_argument("--count", type=int, required=True)
    run.add_argument("--out", type=Path, required=True, help="directory for chunk files")
    numeric = sub.add_parser("numerics", help="one numerical check on SYNTHETIC inputs")
    numeric.add_argument("--check", choices=sorted(NUMERICS), required=True)
    numeric.add_argument("--out", type=Path, required=True, help="directory for chunk files")
    summary = sub.add_parser("summarise", help="combine chunks into the evidence file")
    summary.add_argument("--chunks", type=Path, required=True)
    summary.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "run":
        path = args.out / f"{args.arm}-{args.first:05d}-{args.count:05d}.json"
        if path.exists():
            sys.stdout.write(f"{path} exists; nothing to do\n")
            return 0
        rows = [replicate(args.arm, index) for index in range(args.first, args.first + args.count)]
        args.out.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(rows))
        sys.stdout.write(f"SYNTHETIC: wrote {len(rows)} replicates of arm {args.arm} to {path}\n")
        return 0
    if args.command == "numerics":
        path = args.out / f"numerics-{args.check}.json"
        if path.exists():
            sys.stdout.write(f"{path} exists; nothing to do\n")
            return 0
        result = NUMERICS[args.check]()
        args.out.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"numerics": args.check, "result": result}))
        sys.stdout.write(f"SYNTHETIC: wrote {path}\n")
        return 0
    rows = []
    numerics: dict[str, Any] = {}
    for path in sorted(args.chunks.glob("*.json")):
        chunk = json.loads(path.read_text())
        if isinstance(chunk, dict):
            numerics[chunk["numerics"]] = chunk["result"]
        else:
            rows.extend(chunk)
    keys = [(r["arm"], r["index"]) for r in rows]
    if len(keys) != len(set(keys)):
        sys.stderr.write("the chunks overlap: a replicate appears twice\n")
        return 2
    report = _finite(summarise(rows, numerics))
    args.out.write_text(json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n")
    sys.stdout.write(f"SYNTHETIC: wrote {args.out}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

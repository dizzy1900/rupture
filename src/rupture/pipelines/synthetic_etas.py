"""A **synthetic** check of the ETAS-I issuance and likelihood against known parameters (ADR-0073).

Nothing here is an observation. Catalogues are drawn from an ETAS process with declared parameters,
then degraded by a declared short-term-incompleteness law, and stay in memory: nothing here writes
a catalogue. The parameters are chosen to make the check sharp, not to resemble a region: the
incompleteness is far stronger than any real network's, so a wrong correction shows.

The generator is deliberately independent of the ``etas`` package — it samples the published
kernels directly in numpy — because a simulator that shares the inversion's code would share its
mistakes.

Everything is measured over many replicates at the *true* parameters, so no fit is involved and
nothing here says how well an ETAS-I fit recovers them.

``issuance``
    A 30-day forecast is issued every 30 days. The direct aftershocks expected from the *recorded*
    history, each source inflated by ``xi + 1``, are compared with those expected from *every*
    event. ``xi + 1 = 1`` is the control. **The test is restricted to sources whose instant had
    ``0 < Mc(t) - MC <= TESTED_ABOVE``.** Sources at ``MC`` agree by construction. Beyond the
    limit the comparison is reported and not judged: the inflated sum's second moment grows as
    ``exp(alpha M) exp(beta (Mc - MC))`` after a trigger of magnitude ``M``, whose average over
    magnitudes diverges for any ``alpha > 0``, so a z-score over all sources has no meaning.
``likelihood``
    The integral of the recorded-event intensity, which must equal the number of recorded events
    on average. Computed three ways: with every event as a source (``exact``, the check that the
    thinning is right), with recorded sources inflated by ``xi + 1`` (``plug_in``, all that a real
    catalogue allows), and with recorded sources alone (``uncorrected``, the control).
``likelihood_curve_from_elsewhere``
    The plug-in again, on catalogues thinned by an unrelated realisation's Mc(t). It isolates why
    the plug-in is biased: here recorded events do not set the completeness they are judged by.

A ratio passes if it is within ``RATIO_TOLERANCE`` of 1 **and** within ``Z_LIMIT`` standard errors
of it. Every ratio is reported with the share of its variance held by the single largest replicate;
a large share means the standard error is not to be trusted. These rules, and the seed, were fixed
and committed before the run that is published (ADR-0073 § Evidence).

Run ``python -m rupture.pipelines.synthetic_etas --replicates 2000 --workers 4 --out <file>``.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy.integrate import quad

from rupture.domain import McSteps, StaiCoefficients, snap_mc_up, stai_mc_steps

FloatArray = npt.NDArray[np.float64]

MC = 3.0
DELTA_M = 0.1
AUXILIARY_DAYS = 100.0
# Low latitude, so degrees are nearly square; off the equator, because the package's equal-area
# projection is undefined for standard parallels that cancel.
WEST, EAST, SOUTH, NORTH = 0.0, 4.0, 1.0, 5.0
EARTH_RADIUS_KM = 6378.1
ISSUE_HORIZON_DAYS = 30.0

SYNTHETIC_STAI = StaiCoefficients(
    offset=2.0,
    decay=0.75,
    citation="synthetic: declared for this check, not measured anywhere",
)

TESTED_ABOVE = 1.0
RATIO_TOLERANCE = 0.02
Z_LIMIT = 3.0
SEED = 20261225

# alpha = a - rho * gamma = 1.0 is under half of beta, which keeps the variance of the complete
# process's productivity finite. It does not do so for the inflated sum over recorded events,
# which has infinite variance at any alpha > 0; hence TESTED_ABOVE.
BETA = math.log(10.0)
TRUE_PARAMETERS: dict[str, float] = {
    "log10_mu": -5.7,
    "log10_k0": -2.98,
    "a": 2.0,
    "log10_c": -2.0,
    "omega": 0.1,
    "log10_tau": 2.5,
    "log10_d": -1.0,
    "gamma": 1.0,
    "rho": 1.0,
    "beta": BETA,
}


@dataclass(frozen=True, slots=True)
class Events:
    """Event times (days from ``START``), binned magnitudes and positions, in time order."""

    days: FloatArray
    magnitudes: FloatArray
    longitudes: FloatArray
    latitudes: FloatArray

    def where(self, keep: npt.NDArray[np.bool_]) -> Events:
        return Events(
            self.days[keep], self.magnitudes[keep], self.longitudes[keep], self.latitudes[keep]
        )


def _omori(days: float | FloatArray) -> Any:
    p = TRUE_PARAMETERS
    return np.exp(-np.asarray(days) / 10.0 ** p["log10_tau"]) / np.power(
        np.asarray(days) + 10.0 ** p["log10_c"], 1.0 + p["omega"]
    )


@cache
def _cumulative_omori() -> tuple[FloatArray, FloatArray]:
    grid = np.concatenate(([0.0], np.logspace(-6, 4, 4001)))
    steps = 0.5 * (_omori(grid[1:]) + _omori(grid[:-1])) * np.diff(grid)
    return grid, np.concatenate(([0.0], np.cumsum(steps)))


def alpha() -> float:
    p = TRUE_PARAMETERS
    return p["a"] - p["rho"] * p["gamma"]


def offspring_between(
    magnitudes: FloatArray, start: float | FloatArray, end: float | FloatArray
) -> FloatArray:
    """Expected direct aftershocks of each source between two elapsed times, by quadrature."""
    p = TRUE_PARAMETERS
    dm = magnitudes - (MC - DELTA_M / 2.0)
    scale = 10.0 ** p["log10_k0"] * math.pi / p["rho"] * 10.0 ** (-p["rho"] * p["log10_d"])
    grid, cumulative = _cumulative_omori()
    between = np.interp(end, grid, cumulative) - np.interp(start, grid, cumulative)
    return np.asarray(scale * np.exp(alpha() * dm) * between, dtype=np.float64)


def true_branching_ratio() -> float:
    p = TRUE_PARAMETERS
    total, _ = quad(lambda u: float(_omori(math.exp(u))) * math.exp(u), -25.0, 10.0, limit=400)
    scale = 10.0 ** p["log10_k0"] * math.pi / p["rho"] * 10.0 ** (-p["rho"] * p["log10_d"])
    return float(scale * total * p["beta"] / (p["beta"] - alpha()))


def area_km2() -> float:
    band = math.sin(math.radians(NORTH)) - math.sin(math.radians(SOUTH))
    return EARTH_RADIUS_KM**2 * math.radians(EAST - WEST) * band


def simulate(rng: np.random.Generator, length_days: float) -> Events:
    """Every event of one ETAS realisation inside the square, recorded or not."""
    if true_branching_ratio() >= 1.0:
        msg = "the declared parameters are supercritical; a realisation need not end"
        raise ValueError(msg)
    p = TRUE_PARAMETERS
    km_per_degree = math.radians(EARTH_RADIUS_KM)
    grid = np.concatenate(([0.0], np.logspace(-6, math.log10(length_days), 4000)))
    steps = 0.5 * (_omori(grid[1:]) + _omori(grid[:-1])) * np.diff(grid)
    cumulative = np.concatenate(([0.0], np.cumsum(steps)))

    n = int(rng.poisson(10.0 ** p["log10_mu"] * area_km2() * length_days))
    time = rng.random(n) * length_days
    lon = WEST + rng.random(n) * (EAST - WEST)
    lat = SOUTH + rng.random(n) * (NORTH - SOUTH)
    floor = MC - DELTA_M / 2.0
    generations: list[tuple[FloatArray, ...]] = []
    while time.size:
        magnitude = floor + rng.exponential(1.0 / p["beta"], time.size)
        binned = np.floor(magnitude / DELTA_M + 0.5) * DELTA_M
        generations.append((time, binned, lon, lat))
        expected = offspring_between(binned, np.zeros(time.size), np.full(time.size, length_days))
        parent = np.repeat(np.arange(time.size), rng.poisson(expected))
        delay = np.interp(rng.random(parent.size) * cumulative[-1], cumulative, grid)
        reach = 10.0 ** p["log10_d"] * np.exp(p["gamma"] * (binned[parent] - floor))
        radius = np.sqrt(reach * (np.power(1.0 - rng.random(parent.size), -1.0 / p["rho"]) - 1.0))
        angle = rng.random(parent.size) * 2.0 * math.pi
        time, lon, lat = (
            time[parent] + delay,
            lon[parent]
            + radius * np.sin(angle) / (km_per_degree * np.cos(np.radians(lat[parent]))),
            lat[parent] + radius * np.cos(angle) / km_per_degree,
        )
        inside = (time < length_days) & (lon > WEST) & (lon < EAST) & (lat > SOUTH) & (lat < NORTH)
        time, lon, lat = time[inside], lon[inside], lat[inside]
    columns = [np.concatenate(c) for c in zip(*generations, strict=True)]
    order = np.argsort(columns[0], kind="stable")
    return Events(*(c[order] for c in columns))


def record(events: Events) -> tuple[npt.NDArray[np.bool_], FloatArray]:
    """Which events the synthetic network catalogues, and Mc(t) - ``MC`` at every event.

    Sequential, because Mc(t) is set by the events the network *recorded* — which is all that
    whoever uses the catalogue will ever have.
    """
    keep = np.zeros(events.days.size, dtype=bool)
    above = np.zeros(events.days.size)
    for i, (t, m) in enumerate(zip(events.days, events.magnitudes, strict=True)):
        kept = np.flatnonzero(keep[:i])
        mc = MC
        if kept.size:
            curve = SYNTHETIC_STAI.mc_after(events.magnitudes[kept], t - events.days[kept])
            mc = max(MC, float(np.max(curve)))
        snapped = float(snap_mc_up(mc, DELTA_M))
        above[i] = snapped - MC
        keep[i] = m >= snapped - 1e-6
    return keep, above


def mc_steps(recorded: Events, length_days: float) -> McSteps:
    return stai_mc_steps(
        recorded.days,
        recorded.magnitudes,
        background_mc=MC,
        delta_m=DELTA_M,
        window=(0.0, length_days),
        coefficients=SYNTHETIC_STAI,
    )


def above_at(steps: McSteps, days: FloatArray) -> FloatArray:
    """How far a step function stands above ``MC`` at given times."""
    if not len(steps):
        return np.zeros(days.size)
    i = np.searchsorted(steps.start, days, side="right") - 1
    inside = (i >= 0) & (days < steps.end[np.maximum(i, 0)])
    return np.where(inside, steps.above_background[np.maximum(i, 0)], 0.0)


def responsibility(above: FloatArray) -> FloatArray:
    """``xi + 1``: all triggering over recorded triggering (ADR-0073)."""
    return np.asarray(np.exp((BETA - alpha()) * above), dtype=np.float64)


def compensator(sources: Events, weights: FloatArray, steps: McSteps, length_days: float) -> float:
    """The integral over the primary window of ``q(t) (mu A + sum_j w_j g_j(t))``."""
    mu = 10.0 ** TRUE_PARAMETERS["log10_mu"] * area_km2()
    days, size = sources.days, sources.magnitudes

    def rate_between(start: float, end: float) -> float:
        direct = offspring_between(size, np.maximum(start - days, 0.0), np.maximum(end - days, 0.0))
        return float(mu * (end - start) + np.sum(weights * direct))

    total = rate_between(AUXILIARY_DAYS, length_days)
    for start, end, above in zip(steps.start, steps.end, steps.above_background, strict=True):
        begin = max(float(start), AUXILIARY_DAYS)
        if end > begin:
            total += math.expm1(-BETA * float(above)) * rate_between(begin, float(end))
    return total


def issued_by_source(events: Events, length_days: float) -> FloatArray:
    """Direct aftershocks of each source, summed over 30-day forecasts issued back to back.

    The forecasts tile the time from the first issue after the source to the end of the last one.
    """
    n_issues = math.floor((length_days - AUXILIARY_DAYS) / ISSUE_HORIZON_DAYS) + 1
    passed = np.maximum(np.ceil((events.days - AUXILIARY_DAYS) / ISSUE_HORIZON_DAYS), 0.0)
    first = AUXILIARY_DAYS + passed * ISSUE_HORIZON_DAYS
    last = AUXILIARY_DAYS + n_issues * ISSUE_HORIZON_DAYS
    return np.where(
        passed < n_issues,
        offspring_between(events.magnitudes, first - events.days, last - events.days),
        0.0,
    )


def replicate(rng: np.random.Generator, length_days: float) -> dict[str, float]:
    complete = simulate(rng, length_days)
    kept, above = record(complete)
    recorded = complete.where(kept)
    steps = mc_steps(recorded, length_days)
    factor = responsibility(above)
    # The same process, thinned by the Mc(t) of a realisation that has nothing to do with it.
    unrelated = simulate(rng, length_days)
    elsewhere = mc_steps(unrelated.where(record(unrelated)[0]), length_days)
    other = complete.where(complete.magnitudes >= MC + above_at(elsewhere, complete.days) - 1e-6)
    other_factor = responsibility(above_at(elsewhere, other.days))

    issued = issued_by_source(complete, length_days)
    tested = (above > 1e-6) & (above <= TESTED_ABOVE + 1e-6)
    beyond = above > TESTED_ABOVE + 1e-6
    out = {
        "n_complete": float(np.sum(complete.days > AUXILIARY_DAYS)),
        "n_recorded": float(np.sum(recorded.days > AUXILIARY_DAYS)),
        "exact": compensator(complete, np.ones(complete.days.size), steps, length_days),
        "plug_in": compensator(recorded, factor[kept], steps, length_days),
        "uncorrected": compensator(recorded, np.ones(recorded.days.size), steps, length_days),
        "other_n_recorded": float(np.sum(other.days > AUXILIARY_DAYS)),
        "other_plug_in": compensator(other, other_factor, elsewhere, length_days),
    }
    for name, stratum in (("tested", tested), ("beyond", beyond)):
        out[f"{name}_truth"] = float(np.sum(issued[stratum]))
        out[f"{name}_factor"] = float(np.sum((issued * factor)[stratum & kept]))
        out[f"{name}_factor_1"] = float(np.sum(issued[stratum & kept]))
    return out


def _ratio(a: FloatArray, b: FloatArray) -> dict[str, float | bool]:
    """``mean(a) / mean(b)`` with the standard error and z of the paired difference."""
    difference = a - b
    centred = np.square(difference - difference.mean())
    standard_error = float(difference.std(ddof=1) / math.sqrt(difference.size))
    ratio = 1.0 + float(difference.mean() / b.mean())
    z = float(difference.mean()) / standard_error
    return {
        "ratio": ratio,
        "standard_error": standard_error / float(b.mean()),
        "z": z,
        "largest_replicate_share_of_variance": float(centred.max() / centred.sum()),
        "passes": abs(ratio - 1.0) <= RATIO_TOLERANCE and abs(z) <= Z_LIMIT,
    }


def _one(args: tuple[int, int, float]) -> dict[str, float]:
    seed, i, length_days = args
    return replicate(np.random.default_rng([seed, i]), length_days)


def run(replicates: int, length_days: float, seed: int, workers: int = 1) -> dict[str, Any]:
    jobs = [(seed, i, length_days) for i in range(replicates)]
    if workers > 1:
        with ProcessPoolExecutor(workers) as pool:
            rows = list(pool.map(_one, jobs, chunksize=10))
    else:
        rows = [_one(job) for job in jobs]
    col = {k: np.asarray([r[k] for r in rows], dtype=np.float64) for k in rows[0]}
    return {
        "label": "SYNTHETIC: simulated catalogues with declared parameters; no observation enters",
        "replicates": replicates,
        "length_days": length_days,
        "seed": seed,
        "true_parameters": TRUE_PARAMETERS,
        "true_branching_ratio": true_branching_ratio(),
        "stai": SYNTHETIC_STAI.model_dump(mode="json"),
        "mean_events_complete": float(col["n_complete"].mean()),
        "mean_events_recorded": float(col["n_recorded"].mean()),
        "fraction_missed": float(1.0 - col["n_recorded"].sum() / col["n_complete"].sum()),
        "rules": {
            "tested_above": TESTED_ABOVE,
            "ratio_tolerance": RATIO_TOLERANCE,
            "z_limit": Z_LIMIT,
        },
        "issuance_over_truth": {
            "with_factor": _ratio(col["tested_factor"], col["tested_truth"]),
            "factor_1_control": _ratio(col["tested_factor_1"], col["tested_truth"]),
        },
        "issuance_beyond_the_tested_range": {
            k: v
            for k, v in _ratio(col["beyond_factor"], col["beyond_truth"]).items()
            if k not in ("z", "passes")
        },
        "likelihood_integral_over_recorded_events": {
            "exact": _ratio(col["exact"], col["n_recorded"]),
            "plug_in": _ratio(col["plug_in"], col["n_recorded"]),
            "uncorrected_control": _ratio(col["uncorrected"], col["n_recorded"]),
        },
        # Paired on the same replicate, which removes the noise in how many events occurred.
        "likelihood_plug_in_over_exact": _ratio(col["plug_in"], col["exact"]),
        "likelihood_curve_from_elsewhere": _ratio(col["other_plug_in"], col["other_n_recorded"]),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0] if __doc__ else None)
    parser.add_argument("--replicates", type=int, default=2000)
    parser.add_argument("--length-days", type=float, default=800.0)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    text = json.dumps(
        run(args.replicates, args.length_days, args.seed, args.workers), indent=2, sort_keys=True
    )
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
    sys.stdout.write(text + "\n")


if __name__ == "__main__":
    main()

"""A **synthetic** check: does the repaired recipe recover an ETAS process whose early years were
under-recorded, where the published recipe does not? (ADR-0084, marks D0 to D7.)

Nothing here is an observation and no real catalogue is read. A catalogue is one realisation of
an ETAS process with declared parameters, of the size and span of one of the two sparse regions.
Its early years are thinned by a declared detection law. Three fits are made of each:

``oracle``
    the complete catalogue, the true Mc and the true start year. What the estimator can do.
``repaired``
    the thinned catalogue through :func:`rupture.pipelines.baseline_recipe.decide`.
``published``
    the thinned catalogue through the published recipe: Mc from all years, every year a target,
    ``mw >= Mc``. The positive control: if it recovers b, the bed cannot tell recipes apart.

The generator is the one in :mod:`rupture.pipelines.synthetic_etas` with its parameters made
arguments; a test asserts the two draw identical catalogues at that module's parameters. Three
things are added: a magnitude cap, continuous magnitudes kept beside the binned ones, and a
burn-in of 20 years so that the record starts in the middle of a process.

The rule needs a histogram that peaks below Mc, so events below Mc are added in declared
proportions. They trigger nothing and enter no fit made at the true Mc.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy.integrate import quad
from scipy.stats import norm

from rupture.adapters.forecasting.etas_repaired import model_for
from rupture.domain import (
    Catalog,
    Event,
    MagnitudeRecord,
    MagnitudeType,
    Provenance,
    Region,
    TectonicSetting,
)
from rupture.domain.baseline_recipe import BaselineRecipe, RecipeSwitches
from rupture.domain.magnitude_grid import bin_index
from rupture.pipelines.baseline_recipe import (
    AS_PUBLISHED,
    decide,
    maximum_curvature_bin,
    rule_inputs,
)
from rupture.pipelines.repaired_baseline import run_pending, say, write_json

FloatArray = npt.NDArray[np.float64]

LABEL = "SYNTHETIC: simulated catalogues with declared parameters; no observation enters"
SEED = 20261226
CALIBRATION_SEED = 99
REPLICATES = 16
MAGNITUDE_CAP = 8.0
BURN_IN_YEARS = 20.0
RECORD_START = datetime(1976, 1, 1, tzinfo=UTC)
WEST, EAST, SOUTH, NORTH = 0.0, 4.0, 1.0, 5.0
EARTH_RADIUS_KM = 6378.1
DETECTION_SIGMA = 0.15
EARLY_DEFICIT = 0.65
# Events per event of the Mc bin, in the bins 0.1, 0.2, ... below it. Not a detection law: the
# rule's estimate of Mc is tested elsewhere (marks A1 to A4), and this only gives it a clear peak.
BELOW_MC = (1.16, 1.66, 0.86, 0.41, 0.18)
KINDS = ("oracle", "repaired", "published")


@dataclass(frozen=True, slots=True)
class Bed:
    """One declared process. ``region_targets`` is the count the real fit it imitates has."""

    name: str
    mc: float
    start: datetime
    cutoff: datetime
    region_targets: int
    log10_mu: float
    log10_k0: float
    a: float
    log10_c: float
    omega: float
    log10_tau: float
    log10_d: float
    gamma: float
    rho: float
    b: float

    @property
    def beta(self) -> float:
        return self.b * math.log(10.0)

    @property
    def alpha(self) -> float:
        return self.a - self.rho * self.gamma

    @property
    def floor(self) -> float:
        return self.mc - 0.05

    def omori(self, days: float | FloatArray) -> FloatArray:
        t = np.asarray(days, dtype=np.float64)
        return np.asarray(
            np.exp(-t / 10.0**self.log10_tau) / np.power(t + 10.0**self.log10_c, 1.0 + self.omega)
        )

    @property
    def productivity(self) -> float:
        spread = math.pi / self.rho * 10.0 ** (-self.rho * self.log10_d)
        return float(10.0**self.log10_k0 * spread)

    @property
    def branching_ratio(self) -> float:
        """The package's definition: an unbounded magnitude law, as the fits report it."""
        total, _ = quad(
            lambda u: float(self.omori(math.exp(u))) * math.exp(u), -25.0, 12.0, limit=400
        )
        return self.productivity * float(total) * self.beta / (self.beta - self.alpha)


# Declared before any fit. The shapes are ordinary ETAS values, not the regions' fits. k0 gives
# branching ratios near 0.65 and 0.85; mu was then set on catalogues drawn with CALIBRATION_SEED
# so that the target count matches the region's.
BEDS: dict[str, Bed] = {
    "nepal-2015-like": Bed(
        name="nepal-2015-like",
        mc=4.5,
        start=datetime(1994, 1, 1, tzinfo=UTC),
        cutoff=datetime(2015, 1, 1, tzinfo=UTC),
        region_targets=215,
        log10_mu=-7.27,
        log10_k0=-1.131,
        a=2.1,
        log10_c=-2.3,
        omega=0.0,
        log10_tau=3.5,
        log10_d=1.0,
        gamma=0.6,
        rho=1.0,
        b=1.2,
    ),
    "turkiye-2022-like": Bed(
        name="turkiye-2022-like",
        mc=4.3,
        start=datetime(1996, 1, 1, tzinfo=UTC),
        cutoff=datetime(2022, 1, 1, tzinfo=UTC),
        region_targets=293,
        log10_mu=-7.54,
        log10_k0=-1.064,
        a=2.1,
        log10_c=-2.3,
        omega=0.0,
        log10_tau=3.5,
        log10_d=1.0,
        gamma=0.6,
        rho=1.0,
        b=1.1,
    ),
}


def area_km2() -> float:
    band = math.sin(math.radians(NORTH)) - math.sin(math.radians(SOUTH))
    return EARTH_RADIUS_KM**2 * math.radians(EAST - WEST) * band


@dataclass(frozen=True, slots=True)
class Realisation:
    """Days since the process began, continuous magnitudes and positions, in time order."""

    days: FloatArray
    magnitudes: FloatArray
    longitudes: FloatArray
    latitudes: FloatArray


Placement = Callable[[np.random.Generator, FloatArray], tuple[FloatArray, FloatArray]]


def simulate(
    rng: np.random.Generator,
    bed: Bed,
    length_days: float,
    cap: float | None = MAGNITUDE_CAP,
    place: Placement | None = None,
) -> Realisation:
    """Every event at or above ``bed.floor`` of one realisation inside the square.

    ``place`` returns the longitude and latitude of background events at the given days. Without it
    they are spread evenly, which is what marks D0 to D7 were judged on.
    """
    if bed.branching_ratio >= 1.0:
        msg = "the declared parameters are supercritical; a realisation need not end"
        raise ValueError(msg)
    km_per_degree = math.radians(EARTH_RADIUS_KM)
    grid = np.concatenate(([0.0], np.logspace(-6, math.log10(length_days), 4000)))
    steps = 0.5 * (bed.omori(grid[1:]) + bed.omori(grid[:-1])) * np.diff(grid)
    cumulative = np.concatenate(([0.0], np.cumsum(steps)))

    n = int(rng.poisson(10.0**bed.log10_mu * area_km2() * length_days))
    time = rng.random(n) * length_days
    if place is None:
        lon = WEST + rng.random(n) * (EAST - WEST)
        lat = SOUTH + rng.random(n) * (NORTH - SOUTH)
    else:
        lon, lat = place(rng, time)
    generations: list[tuple[FloatArray, ...]] = []
    while time.size:
        above = rng.exponential(1.0 / bed.beta, time.size)
        if cap is not None:  # the same draw, mapped onto the law truncated at the cap
            mass = -math.expm1(-bed.beta * (cap - bed.floor))
            above = -np.log1p(np.expm1(-bed.beta * above) * mass) / bed.beta
        magnitude = bed.floor + above
        binned = np.floor(magnitude / 0.1 + 0.5) * 0.1
        generations.append((time, magnitude, lon, lat))
        expected = bed.productivity * np.exp(bed.alpha * (binned - bed.floor)) * cumulative[-1]
        parent = np.repeat(np.arange(time.size), rng.poisson(expected))
        delay = np.interp(rng.random(parent.size) * cumulative[-1], cumulative, grid)
        reach = 10.0**bed.log10_d * np.exp(bed.gamma * (binned[parent] - bed.floor))
        radius = np.sqrt(reach * (np.power(1.0 - rng.random(parent.size), -1.0 / bed.rho) - 1.0))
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
    return Realisation(*(c[order] for c in columns))


# ------------------------------------------------------------------ catalogues
def bed_region(bed: Bed) -> Region:
    return Region(
        id=f"synthetic-{bed.name}",
        name=f"SYNTHETIC square ({bed.name})",
        polygon=((WEST, SOUTH), (EAST, SOUTH), (EAST, NORTH), (WEST, NORTH)),
        depth_max_km=70.0,
        tectonic_setting=TectonicSetting.OTHER,
        target_min_magnitude=bed.mc,
        description=LABEL,
    )


def detection(bed: Bed, magnitudes: FloatArray) -> FloatArray:
    """Chance that an early event was recorded: 0.98 at a completeness 0.65 above the later one."""
    edge = bed.floor + EARLY_DEFICIT
    return np.asarray(norm.cdf((magnitudes - edge) / DETECTION_SIGMA + 2.0), dtype=np.float64)


def low_band_ratio(bed: Bed) -> float:
    """Early over late odds of the lowest three bins, under the declared detection law."""

    def mass(lo: float, hi: float, thinned: bool) -> float:
        def density(m: float) -> float:
            seen = float(detection(bed, np.asarray(m))) if thinned else 1.0
            return bed.beta * math.exp(-bed.beta * (m - bed.floor)) * seen

        return float(quad(density, lo, hi, limit=200)[0])

    top = bed.floor + 0.3
    early = mass(bed.floor, top, True) / mass(top, MAGNITUDE_CAP, True)
    late = mass(bed.floor, top, False) / mass(top, MAGNITUDE_CAP, False)
    return early / late


def _catalog(bed: Bed, name: str, rows: list[tuple[datetime, float, float, float]]) -> Catalog:
    provenance = Provenance(
        source="synthetic",
        retrieved_at=RECORD_START,
        licence="none: simulated",
        adapter_version="rupture.pipelines.repaired_recovery",
        notes=LABEL,
    )
    rows = sorted(rows)
    return Catalog(
        id=f"synthetic/{bed.name}/{name}",
        region_id=bed_region(bed).id,
        events=tuple(
            Event(
                id=f"synthetic-{i:05d}",
                origin_time=when,
                latitude=lat,
                longitude=lon,
                magnitude=MagnitudeRecord(value=m, type=MagnitudeType.MW),
                mw=m,
                mw_conversion="synthetic",
                source_catalog="synthetic",
                source_event_id=str(i),
                provenance=provenance,
            )
            for i, (when, m, lat, lon) in enumerate(rows)
        ),
        built_at=RECORD_START,
        builder_version="synthetic",
        notes=LABEL,
    )


def catalogues(bed: Bed, replicate: int, seed: int = SEED) -> tuple[Catalog, Catalog]:
    """The complete catalogue from 1976 on, and what the declared network recorded of it."""
    rng = np.random.default_rng([seed, list(BEDS).index(bed.name), replicate])
    began = RECORD_START - timedelta(days=365.25 * BURN_IN_YEARS)
    length = (bed.cutoff - began) / timedelta(days=1)
    r = simulate(rng, bed, length)
    use = r.days >= (RECORD_START - began) / timedelta(days=1)
    # two decimals, as catalogues report; the lower edge 4.45 keeps its events above it
    magnitude = np.round(r.magnitudes[use], 2)
    when = [began + timedelta(days=float(d)) for d in r.days[use]]
    complete = [
        (t, float(m), float(y), float(x))
        for t, m, y, x in zip(when, magnitude, r.latitudes[use], r.longitudes[use], strict=True)
    ]
    seen = rng.random(len(complete)) < detection(bed, magnitude)
    recorded = [e for e, s in zip(complete, seen, strict=True) if s or e[0] >= bed.start]

    late = [e for e in complete if e[0] >= bed.start]
    lowest = int(bin_index(bed.mc))
    n_lowest = sum(int(bin_index(e[1])) == lowest for e in late)
    for below, share in enumerate(BELOW_MC, start=1):
        for _ in range(int(rng.poisson(share * n_lowest))):
            recorded.append(
                (
                    bed.start + (bed.cutoff - bed.start) * float(rng.random()),
                    round(bed.mc - 0.1 * below, 2),
                    float(SOUTH + rng.random() * (NORTH - SOUTH)),
                    float(WEST + rng.random() * (EAST - WEST)),
                )
            )
    return _catalog(bed, f"{replicate}/complete", complete), _catalog(
        bed, f"{replicate}/recorded", recorded
    )


def recipe_for(bed: Bed, kind: str, complete: Catalog, recorded: Catalog) -> BaselineRecipe:
    """What each of the three fits is told. Only ``repaired`` runs the rule."""
    region = bed_region(bed)
    if kind == "repaired":
        return decide(recorded, region, bed.cutoff)
    if kind == "published":
        mags = [e.mw for e in rule_inputs(recorded, region, bed.cutoff) if e.mw is not None]
        mc = round(maximum_curvature_bin(bin_index(mags)) * 0.1, 2)
        return decide(recorded, region, bed.cutoff, switches=AS_PUBLISHED, published_mc=mc)
    if kind != "oracle":
        msg = f"unknown fit {kind!r}; one of {KINDS}"
        raise ValueError(msg)
    given = decide(
        complete,
        region,
        bed.cutoff,
        switches=RecipeSwitches(era=False, vintage=False, aligned=True),
        published_mc=bed.mc,
    )
    targets = target_count(bed, complete)
    return BaselineRecipe.model_validate(
        {
            **given.model_dump(),
            "switches": RecipeSwitches(era=True, vintage=True, aligned=True),
            "era_start": bed.start,
            "mc_source": "the declared truth of a SYNTHETIC process",
            "n_in_era_at_mc": targets,
            "n_before_era_at_mc": given.n_in_era_at_mc - targets,
        }
    )


def target_count(bed: Bed, catalog: Catalog) -> int:
    lowest = int(bin_index(bed.mc))
    return sum(
        e.origin_time >= bed.start and e.mw is not None and int(bin_index(e.mw)) >= lowest
        for e in catalog.events
    )


# ------------------------------------------------------------------ fits
def _row_path(work: Path, bed: Bed, replicate: int, kind: str) -> Path:
    return work / "recovery" / bed.name / f"{replicate:02d}-{kind}.json"


def fit_one(bed: Bed, replicate: int, kind: str, work: Path, seconds: float) -> dict[str, Any]:
    complete, recorded = catalogues(bed, replicate)
    recipe = recipe_for(bed, kind, complete, recorded)
    path = _row_path(work, bed, replicate, kind)
    checkpoint = path.with_suffix(".em.json")
    model = model_for(recipe, checkpoint=checkpoint, array_steps=True, max_seconds=seconds)
    fit = model.fit_recipe(complete if kind == "oracle" else recorded, bed_region(bed))
    p = fit.parameters
    alpha = p["a"] - p["rho"] * p["gamma"]
    lift = bed.floor + 0.3 - (fit.mc - 0.05)  # rates are compared 0.3 above the true edge
    row = {
        "bed": bed.name,
        "replicate": replicate,
        "kind": kind,
        "mc": fit.mc,
        "era_start": None if recipe.era_start is None else recipe.era_start.isoformat(),
        "n_targets": fit.diagnostics["n_target_events"],
        "targets_complete": target_count(bed, complete),
        "converged": fit.converged,
        "iterations": fit.diagnostics["iterations"],
        "at_bound": fit.diagnostics["at_bound"],
        "b": p["beta"] / math.log(10.0),
        "branching_ratio": fit.diagnostics["branching_ratio"],
        "productivity_exponent": alpha,
        "background_rate": 10.0 ** p["log10_mu"] * math.exp(-p["beta"] * lift),
        "parameters": p,
    }
    write_json(path, row)
    return row


def pending(work: Path) -> Iterator[Callable[[float], None]]:
    for replicate in range(REPLICATES):
        for bed in BEDS.values():
            for kind in KINDS:
                if _row_path(work, bed, replicate, kind).exists():
                    continue

                def task(
                    left: float, bed: Bed = bed, replicate: int = replicate, kind: str = kind
                ) -> None:
                    row = fit_one(bed, replicate, kind, work, left)
                    say(f"SYNTHETIC {bed.name} {replicate} {kind}: converged={row['converged']}")

                yield task


# ------------------------------------------------------------------ marks D0 to D7
def judge(bed: Bed, rows: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """The marks on one bed. ``rows`` holds the three fits of each replicate, in the same order."""

    def column(kind: str, key: str) -> FloatArray:
        return np.asarray(
            [math.nan if r[key] is None else r[key] for r in rows[kind]], dtype=np.float64
        )

    def median(values: FloatArray) -> float:
        # an undefined branching ratio (alpha >= beta) stays nan and fails its mark
        return float(np.median(values))

    count = median(column("oracle", "targets_complete"))
    b_error = {k: median(column(k, "b") - bed.b) for k in KINDS}
    ratio = median(column("repaired", "branching_ratio") - column("oracle", "branching_ratio"))
    rate = median(column("repaired", "background_rate") / column("oracle", "background_rate"))
    slope = median(
        column("repaired", "productivity_exponent") - column("oracle", "productivity_exponent")
    )
    oracle_ratio = median(column("oracle", "branching_ratio")) - bed.branching_ratio
    sound = sum(bool(r["converged"]) and not r["at_bound"] for r in rows["repaired"])
    need = math.ceil(0.875 * len(rows["repaired"]))
    return {
        "D0 bed": {
            "passed": abs(count / bed.region_targets - 1.0) <= 0.20
            and 0.10 <= low_band_ratio(bed) <= 0.20,
            "median_targets": count,
            "region_targets": bed.region_targets,
            "early_low_band_ratio": low_band_ratio(bed),
        },
        "D1 b": {"passed": abs(b_error["repaired"]) <= 0.03, "median_error": b_error["repaired"]},
        "D2 branching ratio": {"passed": abs(ratio) <= 0.05, "median_repaired_minus_oracle": ratio},
        "D3 background rate": {
            "passed": 0.85 <= rate <= 1.15,
            "median_repaired_over_oracle": rate,
        },
        "D4 productivity exponent": {
            "passed": abs(slope) <= 0.20,
            "median_repaired_minus_oracle": slope,
        },
        "D5 positive control": {
            "passed": abs(b_error["published"]) > 0.03,
            "median_error_of_published_recipe": b_error["published"],
        },
        "D6 oracle": {
            "passed": abs(oracle_ratio) <= 0.10 and abs(b_error["oracle"]) <= 0.03,
            "median_branching_error": oracle_ratio,
            "median_b_error": b_error["oracle"],
        },
        "D7 convergence": {"passed": sound >= need, "sound_fits": sound, "needed": need},
    }


def summarise(work: Path) -> dict[str, Any]:
    out: dict[str, Any] = {"label": LABEL, "seed": SEED, "replicates": REPLICATES, "beds": {}}
    for bed in BEDS.values():
        rows = {
            kind: [
                json.loads(_row_path(work, bed, i, kind).read_text(encoding="utf-8"))
                for i in range(REPLICATES)
            ]
            for kind in KINDS
        }
        out["beds"][bed.name] = {
            "truth": {
                "b": bed.b,
                "branching_ratio": bed.branching_ratio,
                "productivity_exponent": bed.alpha,
                "magnitude_cap": MAGNITUDE_CAP,
            },
            "marks": judge(bed, rows),
            "rows": rows,
        }
    return out


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m rupture.pipelines.repaired_recovery")
    parser.add_argument("command", choices=("fit", "summarise"))
    parser.add_argument("--work", type=Path, default=Path(".scratch/repaired-baseline"))
    parser.add_argument("--budget", type=float, default=240.0)
    parser.add_argument(
        "--out", type=Path, default=Path("reports/repaired-baseline/synthetic-recovery.json")
    )
    args = parser.parse_args()
    if args.command == "fit":
        sys.exit(run_pending(pending(args.work), args.budget))
    write_json(args.out, summarise(args.work))


if __name__ == "__main__":
    main()

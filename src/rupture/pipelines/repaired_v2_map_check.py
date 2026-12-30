"""Does keeping the early years in the background map help, and when does it hurt? (ADR-0090)

SYNTHETIC catalogues only. The beds, the quantity and marks M1 to M3 were committed in
``experiments/_drafts/era-aligned-v2-synthetic-plan.md`` before this module existed.

Background events are placed by a declared density, so a map can be compared with the truth itself
and not with a few later events. No fit is made: the change leaves the fit alone, and the
background probabilities use the true parameters.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
import pandas as pd
from etas import inversion as etas_inversion

from rupture.adapters.forecasting.etas_mizrahi import MizrahiETAS, smoothed_background_mass
from rupture.adapters.forecasting.etas_objective import background_probabilities
from rupture.adapters.forecasting.grid import Lattice, build_lattice
from rupture.domain.magnitude_grid import bin_index
from rupture.pipelines.baseline_recipe import RecipeRefusedError, decide_arrays
from rupture.pipelines.repaired_baseline import run_pending, say, write_json
from rupture.pipelines.repaired_recovery import (
    BEDS,
    BELOW_MC,
    BURN_IN_YEARS,
    EAST,
    NORTH,
    RECORD_START,
    SOUTH,
    WEST,
    Bed,
    bed_region,
    detection,
    simulate,
)

FloatArray = npt.NDArray[np.float64]

LABEL = "SYNTHETIC: simulated catalogues with declared parameters; no observation enters"
SEED = 20261230
CATALOGUES = 100
VARIANTS = ("fault", "clean", "location", "coverage", "moved")
FLOORS = (0.40, 0.01)
SEGMENTS = 12
SEGMENT_POINTS = 41
BLUR_DEG = 0.15
ON_SEGMENTS = 0.80
LOCATION_ERROR_KM = 25.0
WEST_MISSING = 0.90
KM_PER_DEGREE = 111.3188
AUXILIARY_YEARS = 2.0
ORIGIN = RECORD_START - timedelta(days=365.25 * BURN_IN_YEARS)


def _days(when: datetime) -> float:
    return (when - ORIGIN) / timedelta(days=1)


@dataclass(frozen=True, slots=True)
class Density:
    """Where background events happen: points along line segments, blurred, over an even floor."""

    lon: FloatArray
    lat: FloatArray

    @classmethod
    def draw(cls, rng: np.random.Generator) -> Density:
        along = np.linspace(-0.5, 0.5, SEGMENT_POINTS)
        x = WEST + rng.random(SEGMENTS) * (EAST - WEST)
        y = SOUTH + rng.random(SEGMENTS) * (NORTH - SOUTH)
        angle = rng.random(SEGMENTS) * math.pi
        length = rng.uniform(0.5, 1.5, SEGMENTS)
        return cls(
            (x[:, None] + along * (length * np.cos(angle))[:, None]).ravel(),
            (y[:, None] + along * (length * np.sin(angle))[:, None]).ravel(),
        )

    def sample(self, rng: np.random.Generator, n: int) -> tuple[FloatArray, FloatArray]:
        """``n`` places; one that falls outside the square is drawn again."""
        lon, lat = np.empty(n), np.empty(n)
        on = rng.random(n) < ON_SEGMENTS
        even = int((~on).sum())
        lon[~on] = WEST + rng.random(even) * (EAST - WEST)
        lat[~on] = SOUTH + rng.random(even) * (NORTH - SOUTH)
        todo = np.flatnonzero(on)
        while todo.size:
            k = rng.integers(self.lon.size, size=todo.size)
            lon[todo] = self.lon[k] + rng.normal(0.0, BLUR_DEG, todo.size)
            lat[todo] = self.lat[k] + rng.normal(0.0, BLUR_DEG, todo.size)
            todo = todo[~_inside(lon[todo], lat[todo])]
        return lon, lat

    def mass(self, lattice: Lattice) -> FloatArray:
        blurred = smoothed_background_mass(
            lattice, self.lat, self.lon, np.ones(self.lon.size), BLUR_DEG
        )
        return ON_SEGMENTS * blurred + (1.0 - ON_SEGMENTS) / lattice.n_cells


def _inside(lon: FloatArray, lat: FloatArray) -> npt.NDArray[np.bool_]:
    return (lon > WEST) & (lon < EAST) & (lat > SOUTH) & (lat < NORTH)


@dataclass(frozen=True, slots=True)
class Recorded:
    """What the declared network kept, in time order. ``days`` count from the process's start."""

    days: FloatArray
    magnitude: FloatArray
    lon: FloatArray
    lat: FloatArray


def recorded(rng: np.random.Generator, bed: Bed, variant: str) -> tuple[Recorded, Density]:
    """One SYNTHETIC catalogue and the background density of its late years."""
    step, end, began = _days(bed.start), _days(bed.cutoff), _days(RECORD_START)
    density, before = Density.draw(rng), Density.draw(rng)

    def place(rng: np.random.Generator, when: FloatArray) -> tuple[FloatArray, FloatArray]:
        lon, lat = density.sample(rng, when.size)
        if variant == "moved":
            other = before.sample(rng, when.size)
            lon = np.where(when < step, other[0], lon)
            lat = np.where(when < step, other[1], lat)
        return lon, lat

    r = simulate(rng, bed, end, place=place)
    m = np.round(r.magnitudes, 2)
    lon, lat = r.longitudes.copy(), r.latitudes.copy()
    early = r.days < step
    keep = r.days >= began
    if variant != "clean":
        keep &= ~early | (rng.random(m.size) < detection(bed, m))
    if variant == "coverage":
        west = lon < (WEST + EAST) / 2
        keep &= ~(early & west & (rng.random(m.size) < WEST_MISSING))
    if variant == "location":
        n = int(early.sum())
        lat[early] += rng.normal(0.0, LOCATION_ERROR_KM, n) / KM_PER_DEGREE
        lon[early] += rng.normal(0.0, LOCATION_ERROR_KM, n) / (
            KM_PER_DEGREE * np.cos(np.radians(lat[early]))
        )
        keep &= _inside(lon, lat)
    # the peak below Mc that the rule needs (repaired_recovery): over the complete years
    first = began if variant == "clean" else step
    lowest = int(bin_index(bed.mc))
    at_mc = int((keep & (r.days >= first) & (bin_index(m) == lowest)).sum())
    days, mags, lons, lats = [r.days[keep]], [m[keep]], [lon[keep]], [lat[keep]]
    for below, share in enumerate(BELOW_MC, start=1):
        n = int(rng.poisson(share * at_mc))
        days.append(first + (end - first) * rng.random(n))
        mags.append(np.full(n, round(bed.mc - 0.1 * below, 2)))
        lons.append(WEST + rng.random(n) * (EAST - WEST))
        lats.append(SOUTH + rng.random(n) * (NORTH - SOUTH))
    columns = [np.concatenate(c) for c in (days, mags, lons, lats)]
    order = np.argsort(columns[0], kind="stable")
    return Recorded(*(c[order] for c in columns)), density


def true_theta(bed: Bed, law_edge: float) -> dict[str, Any]:
    """The process's parameters, restated for a model that starts at ``law_edge``."""
    lift = law_edge - bed.floor
    return {
        "log10_mu": bed.log10_mu - bed.b * lift,
        "log10_iota": None,
        "log10_k0": bed.log10_k0 + bed.a * lift / math.log(10),
        "a": bed.a,
        "log10_c": bed.log10_c,
        "omega": bed.omega,
        "log10_tau": bed.log10_tau,
        "log10_d": bed.log10_d + bed.gamma * lift / math.log(10),
        "gamma": bed.gamma,
        "rho": bed.rho,
    }


def gains(rng: np.random.Generator, bed: Bed, variant: str, lattice: Lattice) -> dict[str, float]:
    catalog, density = recorded(rng, bed, variant)

    def years_back(k: int) -> float:
        return _days(bed.cutoff.replace(year=bed.cutoff.year - k))

    d = decide_arrays(catalog.days, catalog.magnitude, years_back)
    used = bin_index(catalog.magnitude) >= d.cut
    days = catalog.days[used]
    events = pd.DataFrame(
        {
            "time": pd.Timestamp(ORIGIN.replace(tzinfo=None)) + pd.to_timedelta(days, unit="D"),
            "latitude": catalog.lat[used],
            "longitude": catalog.lon[used],
            "magnitude": np.round(bin_index(catalog.magnitude[used]) * 0.1, 6),
        }
    )
    law_edge = d.cut * 0.1 - 0.05
    weights = background_probabilities(
        events,
        np.ones(len(events), dtype=bool),
        etas_inversion.parameter_dict2array(true_theta(bed, law_edge)),
        law_edge,
        float(MizrahiETAS().coppersmith_multiplier),
    )
    began = _days(RECORD_START) + 365.25 * AUXILIARY_YEARS if d.start is None else d.start
    target = days > began
    sigma = MizrahiETAS().gaussian_scale

    def mass(which: npt.NDArray[np.bool_]) -> FloatArray:
        return smoothed_background_mass(
            lattice, catalog.lat[used][which], catalog.lon[used][which], weights[which], sigma
        )

    old, new = mass(target), mass(np.ones(target.size, dtype=bool))
    truth = density.mass(lattice)
    out = {"targets": float(target.sum()), "events_added": float((~target).sum())}
    for floor in FLOORS:
        even = floor / lattice.n_cells
        ratio = np.log((1 - floor) * new + even) - np.log((1 - floor) * old + even)
        out[f"gain_at_floor_{floor:.2f}"] = float((truth * ratio).sum())
    return out


def run_bed(name: str, variant: str, seed: int, catalogues: int) -> dict[str, Any]:
    bed = BEDS[name]
    lattice = build_lattice(bed_region(bed))
    rng = np.random.default_rng([seed, list(BEDS).index(name), VARIANTS.index(variant)])
    rows: list[dict[str, float]] = []
    refused = 0
    while len(rows) < catalogues:
        try:
            rows.append(gains(rng, bed, variant, lattice))
        except RecipeRefusedError:  # too few recent events: no recipe, so no map to compare
            refused += 1
    out: dict[str, Any] = {
        "process": name,
        "variant": variant,
        "catalogues": catalogues,
        "seed": seed,
        "refused_and_redrawn": refused,
        "median_targets": float(np.median([r["targets"] for r in rows])),
        "median_events_added": float(np.median([r["events_added"] for r in rows])),
    }
    for floor in FLOORS:
        g = np.array([r[f"gain_at_floor_{floor:.2f}"] for r in rows])
        out[f"floor_{floor:.2f}"] = {
            "mean_gain": float(g.mean()),
            "standard_error": float(g.std(ddof=1) / math.sqrt(g.size)),
            "share_positive": float((g > 0).mean()),
            "worst": float(g.min()),
        }
    return out


def judge(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Marks M1 to M3. ``moved`` has none."""

    def lowest(variants: Sequence[str], floor: float, key: str) -> float:
        return float(min(r[f"floor_{floor:.2f}"][key] for r in rows if r["variant"] in variants))

    fault = {f"{f:.2f}": lowest(("fault",), f, "mean_gain") for f in FLOORS}
    share = min(lowest(("fault",), f, "share_positive") for f in FLOORS)
    clean = min(lowest(("clean",), f, "mean_gain") for f in FLOORS)
    adverse = min(lowest(("location", "coverage"), f, "mean_gain") for f in FLOORS)
    return {
        "M1": {
            "passed": fault["0.40"] >= 0.05 and fault["0.01"] > 0 and share >= 0.75,
            "smallest_mean_gain": fault,
            "smallest_share_positive": share,
        },
        "M2": {"passed": clean >= -0.01, "smallest_mean_gain": clean},
        "M3": {"passed": adverse >= -0.02, "smallest_mean_gain": adverse},
    }


# ------------------------------------------------------------------ command line
def _path(work: Path, seed: int, catalogues: int, name: str, variant: str) -> Path:
    return work / "v2-map" / f"{seed}-{catalogues}-{name}-{variant}.json"


def pending(work: Path, seed: int, catalogues: int) -> Iterator[Callable[[float], None]]:
    for name in BEDS:
        for variant in VARIANTS:
            path = _path(work, seed, catalogues, name, variant)
            if path.exists():
                continue

            def task(
                _left: float, path: Path = path, name: str = name, variant: str = variant
            ) -> None:
                write_json(path, run_bed(name, variant, seed, catalogues))
                say(f"SYNTHETIC {name} {variant}")

            yield task


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m rupture.pipelines.repaired_v2_map_check")
    parser.add_argument("command", choices=("run", "judge"))
    parser.add_argument("--work", type=Path, default=Path(".scratch/repaired-v2"))
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--catalogues", type=int, default=CATALOGUES)
    parser.add_argument("--budget", type=float, default=50.0, help="seconds before stopping")
    parser.add_argument(
        "--out", type=Path, default=Path("reports/repaired-baseline-v2/synthetic-map.json")
    )
    args = parser.parse_args()
    if args.command == "run":
        sys.exit(run_pending(pending(args.work, args.seed, args.catalogues), args.budget))
    rows = [
        json.loads(_path(args.work, args.seed, args.catalogues, n, v).read_text(encoding="utf-8"))
        for n in BEDS
        for v in VARIANTS
    ]
    marks = judge(rows)
    say(json.dumps(marks))
    write_json(args.out, {"label": LABEL, "seed": args.seed, "marks": marks, "beds": rows})


if __name__ == "__main__":
    main()

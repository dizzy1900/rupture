"""Audit the published regional magnitudes of completeness. Writes regional-mc-audit.{json,md}.

    uv run python reports/regional_mc_audit.py build-california --raw RAW --out DIR   # network
    uv run python reports/regional_mc_audit.py measure --nepal DIR --turkiye DIR \
        --california DIR --raw RAW          # writes reports/regional-mc-audit.json
    uv run python reports/regional_mc_audit.py render          # writes reports/regional-mc-audit.md

``measure`` reads built catalogues (``data/catalogs/<region>/``, not in git) and changes nothing.
No model is fitted and no forecast is scored. ``published_*`` entries reproduce the published
window, which runs to 2026-08-01; everything else reads only events before a fit cutoff.
Blocks named SYNTHETIC contain simulated magnitudes.

The defect under audit: Scordilis (2006) maps the 0.1 mb lattice to a 0.085 Mw lattice, so a 0.1 Mw
bin receives one or two mb values, and maximum curvature reports the fullest bin. ``spread_maxc`` is
the proposed repair: each recorded magnitude is a rounding cell, not a point, so its count is shared
among the Mw bins its converted cell overlaps. It lives here and is not applied to the pipeline.
"""

# ruff: noqa: E501  (the report template below holds Markdown tables)
from __future__ import annotations

import argparse
import functools
import hashlib
import itertools
import json
import math
import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from rupture.adapters._http import fetch_bytes
from rupture.domain import MagnitudeType
from rupture.pipelines.completeness import (
    MAXC_CORRECTION,
    b_value_aki,
    b_value_stability,
    maximum_curvature,
)
from rupture.pipelines.magnitudes import scordilis_2006

HERE = Path(__file__).resolve().parent
JSON_PATH = HERE / "regional-mc-audit.json"
MD_PATH = HERE / "regional-mc-audit.md"
DM = 0.1
MIN_N = 30
N_BOOT = 1000
SEED = 20220101
START = "1976-01-01"
CUTOFFS = ("2022-01-01", "2023-01-01", "2024-01-01", "2025-01-01", "2026-01-01")
PUBLISHED_END = "2026-08-01"
EPOCHS = ("1976-01-01", "1985-01-01", "1995-01-01", "2005-01-01", "2022-01-01")
REGIONS: dict[str, dict[str, float]] = {
    "nepal-himalaya": {"mc": 4.4, "target": 4.7, "query_floor": 3.2, "stability": 4.7},
    "turkiye-eaf": {"mc": 4.3, "target": 4.6, "query_floor": 3.1, "stability": 4.6},
    "california": {"mc": 2.7, "target": 3.95, "query_floor": 2.45, "stability": 2.6},
}
# The aftershock service fixes b and Mc from the region record for these two (docs/AFTERSHOCK.md).
SEQUENCES = {
    "nepal-himalaya": ("Gorkha 2015", "2015-04-25T06:11:25.95"),
    "turkiye-eaf": ("Kahramanmaras 2023", "2023-02-06T01:17:34.34"),
}
# Published fits (docs/ETAS_BASELINE.md): beta and training-window start, to check the arithmetic.
FITS: dict[str, dict[str, Any]] = {
    "nepal-himalaya": {
        "beta": 2.3549, "a": 2.4577, "rho": 1.5855, "gamma": 0.7240, "branching_ratio": 0.689,
        "targets": 761, "primary_start": "1978-05-11T06:43:53.913",
    },
    "turkiye-eaf": {
        "beta": 2.0895, "a": 2.2663, "rho": 1.3948, "gamma": 0.4475, "branching_ratio": 1.044,
        "targets": 389, "primary_start": "1978-01-07T01:58:59.307",
    },
    "california": {
        "beta": 2.1374, "a": 1.8227, "rho": 0.6419, "gamma": 1.5036, "branching_ratio": 0.953,
        "targets": 54201, "primary_start": "1978-01-01",
    },
}  # fmt: skip
SLOPES = {"mb": (0.85, 1.03), "ms_low": (0.67, 2.07), "ms_high": (0.99, 0.08)}
# One split per region, chosen after seeing the four epochs above.
ERA_SPLIT = {
    "nepal-himalaya": "1995-01-01",
    "turkiye-eaf": "1995-01-01",
    "california": "1985-01-01",
}
CA_WINDOWS = (
    ("1976-01-01", "1981-01-01"),
    ("1981-01-01", "1985-01-01"),
    ("1985-01-01", "1990-01-01"),
    ("1990-01-01", "1995-01-01"),
    ("1995-01-01", "2002-01-01"),
    ("2002-01-01", "2011-01-01"),
    ("2011-01-01", "2022-01-01"),
    ("2022-01-01", "2026-08-01"),
)


def say(text: str) -> None:
    sys.stdout.write(text + "\n")
    sys.stdout.flush()


def ts(text: str) -> pd.Timestamp:
    return pd.Timestamp(text, tz="UTC")


# ------------------------------------------------------------------------------ building, loading
def build_california(raw: Path, out: Path) -> None:
    """The published California build, in time chunks to bound memory (association is local)."""
    from rupture.adapters.sources.regions import load_region  # noqa: PLC0415
    from rupture.adapters.storage.geoparquet import write_catalog  # noqa: PLC0415
    from rupture.pipelines.build_catalog import build_catalog  # noqa: PLC0415

    region = load_region(HERE.parent / "data" / "regions", "california")
    for lo, hi in CA_WINDOWS:
        target = out / f"{lo}_{hi}"
        if (target / "events.parquet").exists():
            continue
        catalog = build_catalog(
            region,
            datetime.fromisoformat(lo).replace(tzinfo=UTC),
            datetime.fromisoformat(hi).replace(tzinfo=UTC),
            ["comcat", "isc", "gcmt"],
            raw_dir=raw,
            min_magnitude=REGIONS["california"]["query_floor"],
            estimate_mc=False,
        )
        write_catalog(catalog, target)
        say(f"{lo}..{hi}: {len(catalog.events)} events; {catalog.notes}")


def comcat_counts(raw: Path) -> list[dict[str, Any]]:
    """ComCat earthquake counts per 0.1 bin in the California box, *below* the published floor."""
    box = "minlongitude=-125.4000&maxlongitude=-113.1000&minlatitude=31.5000&maxlatitude=43.0000"
    base = "https://earthquake.usgs.gov/fdsnws/event/1/count?format=geojson&eventtype=earthquake"
    out = []
    for lo, hi in itertools.pairwise(EPOCHS):
        counts = {}
        for k in range(5, 36):
            url = (
                f"{base}&starttime={lo}T00%3A00%3A00&endtime={hi}T00%3A00%3A00&{box}"
                f"&minmagnitude={k / 10 - 0.05:.2f}&maxmagnitude={k / 10 + 0.0499:.4f}"
            )
            got = fetch_bytes(url, cache_dir=raw / "comcat-counts")
            counts[f"{k / 10:.1f}"] = int(json.loads(got.content)["count"])
        mode = max(counts, key=lambda m: counts[m])
        slopes = {}
        for a in (1.5, 2.0, 2.5, 3.0):
            first = sum(counts[f"{a + i / 10:.1f}"] for i in range(3))
            second = sum(counts[f"{a + 0.3 + i / 10:.1f}"] for i in range(3))
            slope = math.log10(first / second) / 0.3
            se = math.sqrt(1 / first + 1 / second) / math.log(10) / 0.3
            slopes[f"{a:.1f}-{a + 0.5:.1f}"] = [round(slope, 3), round(se, 3)]
        out.append(
            {"from": lo, "to": hi, "mode": float(mode), "local_slope": slopes, "counts": counts}
        )
    return out


def _native(row: Any) -> tuple[str, float, float, float]:
    """(scale, native value, unrounded Mw, native-to-Mw slope)."""
    conversion = str(row.mw_conversion)
    if not conversion.startswith("scordilis2006:"):
        value = float(row.mw)
        kind = "assumed" if conversion.startswith("assumed") else "moment"
        return kind, value, value, 1.0
    kind = conversion.split(":")[1]
    records = [(row.magnitude_type, row.magnitude_value)]
    records += [(m["type"], m["value"]) for m in json.loads(row.other_magnitudes_json)]
    for rtype, value in records:
        if rtype == kind and scordilis_2006(MagnitudeType(kind), value) == row.mw:
            key = kind if kind == "mb" else ("ms_low" if value <= 6.1 else "ms_high")
            slope, intercept = SLOPES[key]
            return kind, float(value), slope * value + intercept, slope
    msg = f"no source record explains {conversion} = {row.mw}"
    raise ValueError(msg)


def half_cells(d: pd.DataFrame) -> pd.Series:
    """Half the step each native value was written with: 0.05 or 0.005.

    4.37 was written to two decimals. 4.30 is ambiguous, so it is read as one decimal only where
    most values of the same scale, agency and year sit on the 0.1 lattice.
    """
    on = (d.native * 10 - (d.native * 10).round()).abs() < 1e-6
    keys = [d.scale, d.magnitude_agency.fillna("?"), d.origin_time.dt.year]
    coarse = on & (on.groupby(keys).transform("mean") > 0.5)
    return pd.Series(np.where(coarse, DM / 2, 0.005), index=d.index)


def load(directory: Path) -> pd.DataFrame:
    columns = [
        "origin_time", "latitude", "longitude", "event_type", "mw", "mw_conversion",
        "magnitude_type", "magnitude_value", "magnitude_agency", "other_magnitudes_json",
    ]  # fmt: skip
    paths = sorted(directory.glob("**/events.parquet"))
    if not paths:
        msg = f"no events.parquet under {directory}"
        raise FileNotFoundError(msg)
    d = pd.concat([pd.read_parquet(p, columns=columns) for p in paths], ignore_index=True)
    d = d[d.event_type == "earthquake"].sort_values("origin_time").reset_index(drop=True)
    d["scale"] = "none"
    for name in ("native", "mw_exact", "slope"):
        d[name] = np.nan
    has = d.mw.notna()
    parts = [_native(r) for r in d[has].itertuples()]
    d.loc[has, ["scale", "native", "mw_exact", "slope"]] = pd.DataFrame(
        parts, index=d.index[has], columns=["scale", "native", "mw_exact", "slope"]
    )
    # mb below 3.5 is outside the conversion's range, so it has no Mw; the native mb estimates
    # need it, or the conversion's own floor would shape the distribution they read
    low = d.mw.isna() & (d.magnitude_type == "mb") & (d.magnitude_value < 3.5)
    d.loc[low, "scale"] = "mb"
    d.loc[low, "native"] = d.magnitude_value[low]
    for name in ("native", "mw_exact", "slope"):
        d[name] = d[name].astype(float)
    d["cell"] = half_cells(d)
    d["half"] = d.cell * d.slope
    return d


# --------------------------------------------------------------------------- estimators on counts
def bin_index(values: np.ndarray) -> np.ndarray:
    return np.floor(np.asarray(values, dtype=float) / DM + 0.5 + 1e-9).astype(int)


class Histogram:
    """Counts per 0.1 bin for many resamples at once: ``counts`` is (resample, bin)."""

    def __init__(self, counts: np.ndarray, first: int) -> None:
        self.counts = np.atleast_2d(np.asarray(counts, dtype=float))
        self.first = first
        self.centres = (first + np.arange(self.counts.shape[1])) * DM

    def maxc(self) -> np.ndarray:
        return self.centres[np.argmax(np.round(self.counts, 9), axis=1)] + MAXC_CORRECTION

    def _tails(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        rev = lambda x: np.cumsum(x[:, ::-1], axis=1)[:, ::-1]  # noqa: E731
        return rev(self.counts), rev(self.counts * self.centres), rev(self.counts * self.centres**2)

    def b(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Aki b with the half-bin edge, Shi & Bolt sigma, and n, at every cut-off."""
        n, s1, s2 = self._tails()
        with np.errstate(divide="ignore", invalid="ignore"):
            mean = s1 / n
            b = math.log10(math.e) / (mean - (self.centres - DM / 2))
            var = np.maximum(s2 - n * mean**2, 0.0)
            sigma = 2.3 * b**2 * np.sqrt(var / (n * (n - 1)))
        bad = n < MIN_N
        return np.where(bad, np.nan, b), np.where(bad, np.nan, sigma), n

    def _first(self, ok: np.ndarray) -> np.ndarray:
        """Lowest cut-off that passes, never below the first occupied bin; NaN when none does."""
        occupied = np.cumsum(self.counts, axis=1) > 0
        ok = ok & occupied
        return np.where(ok.any(axis=1), self.centres[np.argmax(ok, axis=1)], np.nan)

    def stability(self) -> np.ndarray:
        b, sigma, _ = self.b()
        ok = np.zeros(b.shape, dtype=bool)
        for i in range(b.shape[1] - 5):
            window = b[:, i : i + 6]
            ok[:, i] = np.abs(window.mean(axis=1) - b[:, i]) <= sigma[:, i]
        return self._first(ok)

    def goodness(self) -> np.ndarray:
        """Wiemer & Wyss (2000) R at every cut-off, in percent."""
        b, _, n = self.b()
        out = np.full(b.shape, np.nan)
        for i in range(b.shape[1]):
            steps = np.arange(b.shape[1] - i) * DM
            model = n[:, [i]] * 10.0 ** (-b[:, [i]] * steps)
            with np.errstate(divide="ignore", invalid="ignore"):
                out[:, i] = 100 - 100 * np.abs(n[:, i:] - model).sum(axis=1) / n[:, i:].sum(axis=1)
        return out

    def gft(self, level: float) -> np.ndarray:
        with np.errstate(invalid="ignore"):
            return self._first(self.goodness() >= level)

    def agrees_with(self, b_ref: np.ndarray, sigma_ref: np.ndarray) -> np.ndarray:
        b, sigma, _ = self.b()
        with np.errstate(invalid="ignore"):
            near = np.abs(b - b_ref[:, None]) <= 1.96 * np.hypot(sigma, sigma_ref[:, None])
        return self._first(near)


class Sample:
    """Events grouped by identical magnitude record, so that a resample is a vector of weights."""

    def __init__(self, d: pd.DataFrame, value: str) -> None:
        keys = d[[value, "mw", "mw_exact", "half"]].round(6).fillna(-9.0)
        grouped = keys.groupby(list(keys.columns), sort=True)
        self.code = grouped.ngroup().to_numpy()
        self.groups = keys.drop_duplicates().sort_values(list(keys.columns)).to_numpy()
        self.year = d.origin_time.dt.year.to_numpy()
        self.n = len(d)

    def weights(self, rng: np.random.Generator, *, by_year: bool) -> np.ndarray:
        k = len(self.groups)
        if not by_year:
            total = np.bincount(self.code, minlength=k)
            return rng.multinomial(self.n, total / self.n, size=N_BOOT)
        years = np.arange(self.year.min(), self.year.max() + 1)
        table = np.zeros((len(years), k))
        np.add.at(table, (self.year - years[0], self.code), 1)
        draws = rng.multinomial(len(years), np.full(len(years), 1 / len(years)), size=N_BOOT)
        return draws @ table

    def point(self) -> np.ndarray:
        return np.bincount(self.code, minlength=len(self.groups))[None, :]

    def points(self, column: int) -> tuple[np.ndarray, int]:
        """group x bin matrix putting each record in the bin its value rounds to."""
        idx = bin_index(self.groups[:, column])
        first = int(idx.min())
        m = np.zeros((len(idx), int(idx.max()) - first + 1))
        m[np.arange(len(idx)), idx - first] = 1
        return m, first

    def spread(self) -> tuple[np.ndarray, int]:
        """group x bin matrix sharing each record among the bins its converted cell overlaps."""
        return spread_matrix(self.groups[:, 2], self.groups[:, 3])


def spread_matrix(exact: np.ndarray, half: np.ndarray) -> tuple[np.ndarray, int]:
    lo, hi = exact - half, exact + half
    first = int(np.floor(lo.min() / DM + 0.5)) - 1
    last = int(np.floor(hi.max() / DM + 0.5)) + 1
    left = (np.arange(first, last + 1) - 0.5) * DM
    overlap = np.minimum(hi[:, None], left + DM) - np.maximum(lo[:, None], left)
    share = np.clip(overlap, 0, None) / (2 * half[:, None])
    share[share < 1e-6] = 0.0
    return share, first


def summary(point: float, draws: np.ndarray) -> dict[str, Any]:
    good = draws[np.isfinite(draws)]
    return {
        "mc": None if not np.isfinite(point) else round(float(point), 3),
        "low": None if good.size == 0 else round(float(np.quantile(good, 0.025)), 3),
        "high": None if good.size == 0 else round(float(np.quantile(good, 0.975)), 3),
        "resamples_without_estimate": round(1 - good.size / draws.size, 3),
    }


def estimates(
    s: Sample, matrix: tuple[np.ndarray, int], rng: np.random.Generator, to_mw: Any = None
) -> dict[str, Any]:
    """Every count-based estimator with an event and a calendar-year bootstrap interval."""
    m, first = matrix
    sets = {
        "point": Histogram(s.point() @ m, first),
        "events": Histogram(s.weights(rng, by_year=False) @ m, first),
        "years": Histogram(s.weights(rng, by_year=True) @ m, first),
    }
    methods = {
        "maximum_curvature": lambda h: h.maxc(),
        "goodness_of_fit_90": lambda h: h.gft(90.0),
        "goodness_of_fit_95": lambda h: h.gft(95.0),
        "b_stability": lambda h: h.stability(),
    }
    out: dict[str, Any] = {"n": s.n}
    for name, fn in methods.items():
        got = {k: fn(h) for k, h in sets.items()}
        if to_mw is not None:
            got = {k: to_mw(v) for k, v in got.items()}
        out[name] = {
            **summary(got["point"][0], got["events"]),
            "year_bootstrap": summary(got["point"][0], got["years"]),
        }
    return out


# ------------------------------------------------------------------------------------- b-positive
def positive_differences(d: pd.DataFrame, dm_min: float) -> np.ndarray:
    """Positive steps between successive events of one 1-degree cell, in native magnitude."""
    cell = (np.floor(d.longitude) * 1000 + np.floor(d.latitude)).to_numpy()
    order = np.lexsort((np.arange(len(d)), cell))
    value, where = d.native.to_numpy()[order], cell[order]
    steps = np.rint(np.diff(value)[np.diff(where) == 0] / DM)
    return steps[steps >= round(dm_min / DM)] * DM


def b_positive(steps: np.ndarray, dm_min: float) -> tuple[float, float]:
    """van der Elst (2021) as restated in arXiv:2306.09574 eq. 20, in its binned form."""
    b = math.log1p(DM / (float(steps.mean()) - dm_min)) / DM / math.log(10)
    var = float(((steps - steps.mean()) ** 2).sum()) / (steps.size * (steps.size - 1))
    return b, math.log(10) * b * b * math.sqrt(var)


def b_positive_check(d: pd.DataFrame, to_mw: Any, rng: np.random.Generator) -> dict[str, Any]:
    """Lowest cut-off whose ordinary b agrees with b-positive at 95 %. The pairing is ours."""
    out: dict[str, Any] = {}
    s = Sample(d, "native")
    m, first = s.points(0)
    point = Histogram(s.point() @ m, first)
    boot = Histogram(s.weights(rng, by_year=False) @ m, first)
    for dm_min in (0.1, 0.2):
        steps = positive_differences(d, dm_min)
        if steps.size < MIN_N:
            out[f"dm_min_{dm_min}"] = {"n_differences": int(steps.size), "b_native": None}
            continue
        b, sigma = b_positive(steps, dm_min)
        refs = [b_positive(rng.choice(steps, steps.size), dm_min) for _ in range(N_BOOT)]
        rb, rs = np.array(refs).T
        mc = point.agrees_with(np.array([b]), np.array([sigma]))
        out[f"dm_min_{dm_min}"] = {
            "n_differences": int(steps.size),
            "b_native": round(b, 3),
            "sigma": round(sigma, 3),
            **summary(to_mw(mc)[0], to_mw(boot.agrees_with(rb, rs))),
        }
    return out


# -------------------------------------------------------------------------------------- the audit
def shares(d: pd.DataFrame) -> dict[str, float]:
    counts = d.scale.value_counts()
    return {k: round(int(v) / len(d), 4) for k, v in counts.items()}


def composition(d: pd.DataFrame, mc: float) -> dict[str, Any]:
    """What each bin near the mode is made of, and how many native values can land in it."""
    idx = bin_index(d.mw.to_numpy())
    mode = round(float(maximum_curvature(d.mw.to_numpy())) - MAXC_CORRECTION, 1)
    counts = np.bincount(idx)
    k = round(mode / DM)
    rows = []
    for j in range(max(k - 3, 0), k + 7):
        inside = d[idx == j]
        lattice = sorted(inside[inside.scale == "mb"].native.round(1).unique())
        rows.append(
            {
                "bin": round(j * DM, 1),
                "n": len(inside),
                "by_scale": {a: int(b) for a, b in inside.scale.value_counts().items()},
                "mb_values": [float(v) for v in lattice],
            }
        )
    ranked = np.argsort(-counts, kind="stable")[:3]
    in_mode = d[idx == k]
    return {
        "n_with_mw": len(d),
        "mode": mode,
        "top_bins": [{"bin": round(int(j) * DM, 1), "n": int(counts[j])} for j in ranked],
        "shares_all": shares(d),
        "shares_modal_bin": shares(in_mode),
        "shares_at_or_above_mc": shares(d[d.mw >= mc]),
        "mb_agencies_in_modal_bin": {
            str(a): int(b)
            for a, b in in_mode[in_mode.scale == "mb"].magnitude_agency.value_counts().items()
        },
        "bins": rows,
    }


def law_against_record(primary: pd.DataFrame, region: str) -> list[dict[str, Any]]:
    """Events at the target magnitude: what a fit's magnitude law implies against what is there."""
    meta = REGIONS[region]
    split = ERA_SPLIT[region]
    out = []
    for label, lo, slack in (
        ("as published", None, 0.0),
        ("cut aligned", None, DM / 2),
        (f"cut aligned, from {split[:4]}", split, DM / 2),
    ):
        part = primary if lo is None else primary[primary.origin_time >= ts(lo)]
        sel = part[part.mw >= meta["mc"] - slack - 1e-9]
        beta = tinti_beta(sel.mw, meta["mc"])
        seen = int((part.mw >= meta["target"] - 1e-9).sum())
        years = (ts(CUTOFFS[0]) - part.origin_time.min()).days / 365.25
        edge = meta["mc"] - DM / 2
        implied = len(sel) * math.exp(-beta * (meta["target"] - edge))
        out.append(
            {
                "case": label,
                "n": len(sel),
                "b": round(beta / math.log(10), 3),
                "b_se": round(beta / math.log(10) / math.sqrt(len(sel)), 3),
                "implied_at_target": round(implied, 1),
                "recorded_at_target": seen,
                "ratio": round(implied / seen, 3),
                "recorded_at_target_per_year": round(seen / years, 2),
                "implied_at_m6_per_year": round(
                    len(sel) * math.exp(-beta * (6.0 - edge)) / years, 3
                ),
            }
        )
    return out


def share_just_above(d: pd.DataFrame, mc: float, b: float) -> dict[str, Any]:
    """Recorded share of the events a Gutenberg-Richter law expects in [mc, mc + 0.3).

    The number expected follows from the events at mc + 0.3 and above. One is complete; well below
    one is missing small events (or a law that bends). Interval: Jeffreys, on the split.
    """
    from scipy.stats import beta as beta_law  # noqa: PLC0415

    low = int(((d.mw >= mc - DM / 2 - 1e-9) & (d.mw < mc + 0.25 - 1e-9)).sum())
    high = int((d.mw >= mc + 0.25 - 1e-9).sum())
    odds = 10 ** (0.3 * b) - 1
    p = beta_law.ppf([0.025, 0.975], low + 0.5, high + 0.5)
    return {
        "n_just_above": low,
        "n_higher": high,
        "b_assumed": b,
        "recorded_over_expected": None if high == 0 else round(low / high / odds, 3),
        "low": round(float(p[0] / (1 - p[0]) / odds), 3),
        "high": round(float(p[1] / (1 - p[1]) / odds), 3),
    }


class YearSums:
    """Counts and binned-magnitude sums of ``mw >= edge`` per calendar year, for year resampling."""

    def __init__(self, d: pd.DataFrame, years: np.ndarray, lo: float, hi: float = np.inf) -> None:
        part = d[(d.mw >= lo - 1e-9) & (d.mw < hi - 1e-9)]
        year = part.origin_time.dt.year.to_numpy()
        binned = np.floor(part.mw.to_numpy() / DM + 0.5) * DM
        self.n = np.array([(year == y).sum() for y in years], dtype=float)
        self.total = np.array([binned[year == y].sum() for y in years])

    def beta(self, weights: np.ndarray, mc: float) -> tuple[np.ndarray, np.ndarray]:
        """(events, Tinti beta) for each row of year weights; NaN with fewer than 10 events."""
        n = weights @ self.n
        with np.errstate(divide="ignore", invalid="ignore"):
            beta = np.log1p(DM / (weights @ self.total / n - mc)) / DM
        return n, np.where(n < 10, np.nan, beta)


def year_draws(rng: np.random.Generator, k: int) -> np.ndarray:
    return rng.multinomial(k, np.full(k, 1 / k), size=N_BOOT)


def quantiles(values: np.ndarray, digits: int = 2) -> list[float]:
    return [round(float(np.nanquantile(values, q)), digits) for q in (0.025, 0.975)]


def recorded_over_expected(d: pd.DataFrame, mc: float, years: np.ndarray, rng: Any) -> Any:
    """Events in [mc, mc + 0.3) over what the law of the events *above* that band implies.

    b is measured above the band instead of assumed. Interval: calendar years resampled.
    """
    low = YearSums(d, years, mc - DM / 2, mc + 0.25)
    high = YearSums(d, years, mc + 0.25)
    weights = np.vstack([np.ones(len(years)), year_draws(rng, len(years))])
    n_high, beta = high.beta(weights, mc + 0.3)
    ratio = weights @ low.n / n_high / np.expm1(0.3 * beta)
    b_one = weights[0] @ low.n / n_high[0] / (10**0.3 - 1)
    return {
        "n_with_mw": len(d),
        "b_above_the_band": round(float(beta[0]) / math.log(10), 2),
        "recorded_over_expected": round(float(ratio[0]), 2),
        "interval": quantiles(ratio[1:]),
        "with_b_of_one": round(float(b_one), 2),
    }


def largest_year(d: pd.DataFrame, mc: float) -> int:
    return int(d[d.mw >= mc - DM / 2 - 1e-9].origin_time.dt.year.mode().iloc[0])


def support(pre: pd.DataFrame, region: str, rng: np.random.Generator) -> dict[str, Any]:
    """Whether the published Mc holds after the split, with and without the busiest year."""
    mc, split = REGIONS[region]["mc"], int(ERA_SPLIT[region][:4])
    year = pre.origin_time.dt.year
    late = pre[year >= split]
    busiest = largest_year(late, mc)
    windows = {
        f"{START[:4]} to {split - 1}": np.arange(int(START[:4]), split),
        f"{split} to 2021": np.arange(split, 2022),
        f"{split} to 2021 without {busiest}": np.array(
            [y for y in range(split, 2022) if y != busiest]
        ),
        f"{split} to {busiest - 1}": np.arange(split, busiest),
    }
    rows = []
    for label, years in windows.items():
        part = pre[year.isin(years)]
        st = b_value_stability(part.mw.to_numpy())
        rows.append(
            {
                "window": label,
                **recorded_over_expected(part, mc, years, rng),
                "maximum_curvature": maximum_curvature(part.mw.to_numpy()),
                "b_stability": None if st is None else st[0],
            }
        )
    return {
        "busiest_year": busiest,
        "busiest_year_n_with_mw": int((year == busiest).sum()),
        "busiest_year_share_of_late_era": round(
            float((late.origin_time.dt.year == busiest).mean()), 3
        ),
        "windows": rows,
    }


def direction(primary: pd.DataFrame, region: str, rng: np.random.Generator) -> dict[str, Any]:
    """Change in the law-implied target rate from the published window to the cut-aligned late one.

    Calendar years are resampled once per draw and both windows are read from the same draw.
    """
    meta, split = REGIONS[region], int(ERA_SPLIT[region][:4])
    mc, reach = meta["mc"], meta["target"] - (meta["mc"] - DM / 2)
    years = np.arange(primary.origin_time.dt.year.min(), 2022)
    late = (years >= split).astype(float)
    published, aligned = YearSums(primary, years, mc), YearSums(primary, years, mc - DM / 2)

    def rate(sums: YearSums, weights: np.ndarray) -> np.ndarray:
        n, beta = sums.beta(weights, mc)
        return np.asarray(n * np.exp(-beta * reach) / weights.sum(axis=1))

    busiest = largest_year(primary[primary.origin_time.dt.year >= split], mc)
    ones, draws = np.ones((1, len(years))), year_draws(rng, len(years))
    change = rate(aligned, draws * late) - rate(published, draws)
    before, after = float(rate(published, ones)[0]), float(rate(aligned, ones * late)[0])
    without = late * (years != busiest)
    return {
        "published_window_per_year": round(before, 2),
        "aligned_late_window_per_year": round(after, 2),
        "change": round(after - before, 2),
        "change_interval": quantiles(change),
        "share_of_resamples_with_increase": round(float((change > 0).mean()), 2),
        "busiest_year": busiest,
        "aligned_late_window_without_it_per_year": round(float(rate(aligned, without[None])[0]), 2),
    }


def b_against_cut(primary: pd.DataFrame, region: str) -> list[dict[str, Any]]:
    """b as the cut rises, each with its cut on a bin edge, and what that does to the published fit.

    ``branching_ratio`` and ``share_above_8.05`` hold every other published parameter fixed.
    """
    fit, mc = FITS[region], REGIONS[region]["mc"]
    alpha = fit["a"] - fit["rho"] * fit["gamma"]
    factor = lambda beta: beta / (beta - alpha)  # noqa: E731
    split = ERA_SPLIT[region]
    cases: list[tuple[str, pd.DataFrame, float, float]] = [("as published", primary, mc, 0.0)]
    cases += [
        (f"aligned, cut {mc + k * DM:.1f}", primary, round(mc + k * DM, 1), DM / 2)
        for k in range(4)
    ]
    cases.append(
        (
            f"aligned, cut {mc:.1f}, from {split[:4]}",
            primary[primary.origin_time >= ts(split)],
            mc,
            DM / 2,
        )
    )
    out = []
    for label, d, cut, slack in cases:
        sel = d[d.mw >= cut - slack - 1e-9]
        beta = tinti_beta(sel.mw, cut)
        out.append(
            {
                "case": label,
                "n": len(sel),
                "b": round(beta / math.log(10), 3),
                "b_se": round(beta / math.log(10) / math.sqrt(len(sel)), 3),
                "branching_ratio": round(
                    fit["branching_ratio"] * factor(beta) / factor(fit["beta"]), 3
                ),
                "share_above_8.05": round(math.exp(-(beta - alpha) * (8.05 - (mc - DM / 2))), 4),
            }
        )
    return out


def as_of_sequence(known: pd.DataFrame, region: str) -> dict[str, Any] | None:
    """Mc and b from what preceded the sequence the aftershock service was validated on."""
    if region not in SEQUENCES:
        return None
    name, when = SEQUENCES[region]
    pre = known[known.origin_time < ts(when)].mw.to_numpy()
    mc = REGIONS[region]["mc"]
    own = maximum_curvature(pre)
    b_own, s_own, n_own = b_value_aki(pre, own)
    b, sigma, n = b_value_aki(pre, mc)
    late = known[(known.origin_time < ts(when)) & (known.origin_time >= ts(ERA_SPLIT[region]))]
    b_late, s_late, n_late = b_value_aki(late.mw.to_numpy(), mc)
    return {
        "sequence": name,
        "before": when,
        "n_with_mw": len(pre),
        "maximum_curvature": own,
        "b_there": [round(b_own, 3), round(s_own, 3), n_own],
        "b_at_published_mc": [round(b, 3), round(sigma, 3), n],
        "b_at_published_mc_after_split": [round(b_late, 3), round(s_late, 3), n_late],
    }


def aliasing(s: Sample, rng: np.random.Generator) -> dict[str, Any]:
    """Raw against spread maximum curvature on the same data, the same resamples, and new phases."""
    raw_m, raw_first = s.points(1)
    fix_m, fix_first = s.spread()
    raw = lambda w: Histogram(w @ raw_m, raw_first).maxc()  # noqa: E731
    fix = lambda w: Histogram(w @ fix_m, fix_first).maxc()  # noqa: E731
    out: dict[str, Any] = {
        "raw": round(float(raw(s.point())[0]), 2),
        "spread": round(float(fix(s.point())[0]), 2),
    }
    for name, by_year in (("events", False), ("years", True)):
        w = s.weights(rng, by_year=by_year)
        shift = np.round(raw(w) - fix(w), 6)
        out[f"shift_{name}"] = {
            "mean": round(float(shift.mean()), 3),
            "low": round(float(np.quantile(shift, 0.025)), 2),
            "high": round(float(np.quantile(shift, 0.975)), 2),
            "share_moved": round(float((shift != 0).mean()), 3),
        }
    # Where the Mw bin edges fall is arbitrary. Slide them; an honest mode moves with the grid by
    # at most half a bin, so anything beyond +/-0.05 is the lattice.
    phases = np.arange(-0.05, 0.05, 0.01)
    total, exact, half = s.point()[0], s.groups[:, 2], s.groups[:, 3]
    raws, fixes = [], []
    for p in phases:
        idx = bin_index(exact - p)
        first = int(idx.min())
        counts = np.bincount(idx - first, weights=total)
        raws.append(float(Histogram(counts, first).maxc()[0] + p))
        sm, sf = spread_matrix(exact - p, half)
        fixes.append(float(Histogram(total @ sm, sf).maxc()[0] + p))
    out["grid_phase"] = {
        "raw_range": [round(min(raws), 2), round(max(raws), 2)],
        "spread_range": [round(min(fixes), 2), round(max(fixes), 2)],
    }
    return out


def tinti_beta(mw: pd.Series, mc: float) -> float:
    """The etas package's beta, with its own rounding (no guard against 4.55 / 0.1 = 45.4999)."""
    binned = np.floor(mw.to_numpy() / DM + 0.5) * DM
    return math.log1p(DM / (float(binned.mean()) - mc)) / DM


def cut_mismatch(primary: pd.DataFrame, region: str) -> dict[str, Any]:
    """The fit keeps ``mw >= mc``, then assumes its lowest bin starts at ``mc - 0.05``.

    For magnitudes written to two decimals that drops the lower half of the lowest bin. Compared
    here with the same formula on events from ``mc - 0.05`` up. The branching ratio is rescaled
    through beta / (beta - alpha) with every other published parameter held fixed: not a refit.
    """
    fit, mc = FITS[region], REGIONS[region]["mc"]
    alpha = fit["a"] - fit["rho"] * fit["gamma"]
    kept = primary[primary.mw >= mc - 1e-9]
    whole = primary[primary.mw >= mc - DM / 2 - 1e-9]
    beta, beta_whole = tinti_beta(kept.mw, mc), tinti_beta(whole.mw, mc)
    factor = lambda b: b / (b - alpha)  # noqa: E731
    return {
        "published_beta": fit["beta"],
        "published_n_targets": fit["targets"],
        "reproduced_beta": round(beta, 4),
        "n_kept": len(kept),
        "n_from_bin_edge": len(whole),
        "beta_from_bin_edge": round(beta_whole, 4),
        "b_published": round(fit["beta"] / math.log(10), 3),
        "b_from_bin_edge": round(beta_whole / math.log(10), 3),
        "b_se": round(beta_whole / math.sqrt(len(whole)) / math.log(10), 3),
        "alpha": round(alpha, 3),
        "branching_ratio_published": fit["branching_ratio"],
        "branching_ratio_rescaled": round(
            fit["branching_ratio"] * factor(beta_whole) / factor(fit["beta"]), 3
        ),
    }


@functools.cache
def lattice_edge(scale: str, cell: float, cut: float) -> float:
    """Lower edge, in Mw, of the lowest native rounding cell whose recorded Mw reaches ``cut``."""
    slope, intercept = {"mb": SLOPES["mb"], "ms": SLOPES["ms_low"]}.get(scale, (1.0, 0.0))
    step = 2 * cell
    k = math.floor((cut - intercept) / slope / step) - 1
    while round(slope * k * step + intercept, 2) < cut - 1e-9:
        k += 1
    return slope * (k * step - cell) + intercept


def fit_arithmetic(d: pd.DataFrame, region: str, cutoff: str) -> list[dict[str, Any]]:
    """What the magnitude law of a fit would be at other cut-offs. Arithmetic on training events."""
    target = REGIONS[region]["target"]
    primary = d[(d.origin_time < ts(cutoff)) & (d.origin_time >= ts(FITS[region]["primary_start"]))]
    out = []
    mc = REGIONS[region]["mc"]
    for cut in np.round(np.arange(mc - 0.2, mc + 0.75, 0.1), 1):
        sel = primary[primary.mw >= cut - 1e-9]
        if len(sel) < MIN_N:
            continue
        beta = tinti_beta(sel.mw, float(cut))
        # the same slope with each record's cut placed where its own rounding cell really ends
        edges = [lattice_edge(r.scale, r.cell, float(cut)) for r in sel.itertuples()]
        exact = len(sel) / float((sel.mw_exact - np.array(edges)).sum())
        above = int((primary.mw >= target - 1e-9).sum())
        # the forecast draws from mc - 0.05 up, so that is where the law starts
        implied = len(sel) * math.exp(-beta * (target - cut + DM / 2))
        implied_m6 = len(sel) * math.exp(-beta * (6.0 - cut + DM / 2))
        out.append(
            {
                "mc": float(cut),
                "n": len(sel),
                "beta": round(beta, 4),
                "b": round(beta / math.log(10), 3),
                "beta_se": round(beta / math.sqrt(len(sel)), 3),
                "b_native_edge": round(exact / math.log(10), 3),
                "implied_at_target": round(implied, 1),
                "observed_at_target": above,
                "implied_over_observed": round(implied / above, 3),
                "implied_at_m6": round(implied_m6, 2),
            }
        )
    return out


def resolution_and_coverage(
    pre: pd.DataFrame, every: pd.DataFrame, meta: dict[str, float], mode: float
) -> dict[str, Any]:
    """What never got an Mw, and how finely the converted magnitudes were written."""
    out: dict[str, Any] = {}
    out["unconverted_before_cutoff"] = {
        "n": int(every.mw.isna().sum()),
        "by_type": {
            str(k): int(v) for k, v in every[every.mw.isna()].magnitude_type.value_counts().items()
        },
        "mb_below_3.5": int(
            (every.mw.isna() & (every.magnitude_type == "mb") & (every.magnitude_value < 3.5)).sum()
        ),
    }
    coarse = pre[pre.scale.isin(["mb", "ms"])]
    out["resolution"] = {
        "converted": len(coarse),
        "converted_written_to_0.1": int((coarse.cell > 0.01).sum()),
        "converted_written_to_0.1_in_modal_bin": int(
            ((coarse.cell > 0.01) & (bin_index(coarse.mw.to_numpy()) == round(mode / DM))).sum()
        ),
    }
    out["mw_coverage"] = [
        {
            "reported_at_or_above": m,
            "n": len(big),
            "with_mw": round(float(big.mw.notna().mean()), 3),
        }
        for m in np.round(np.arange(meta["mc"] - 0.3, meta["mc"] + 0.55, 0.1), 1)
        for big in [every[every.magnitude_value >= m - 1e-9]]
    ]
    return out


def audit_region(region: str, d: pd.DataFrame, rng: np.random.Generator) -> dict[str, Any]:
    meta = REGIONS[region]
    known = d[d.mw.notna()]
    window = known[(known.origin_time >= ts(START)) & (known.origin_time < ts(PUBLISHED_END))]
    out: dict[str, Any] = {"published": meta}
    stable = b_value_stability(window.mw.to_numpy())
    out["published_window_reproduced"] = {
        "maximum_curvature": maximum_curvature(window.mw.to_numpy()),
        "spread_maxc": round(float(Histogram(*_spread_counts(window)).maxc()[0]), 2),
        "b_stability": None if stable is None else stable[0],
        "n_with_mw": len(window),
        "n_from_bin_edge": int((window.mw >= meta["mc"] - DM / 2 - 1e-9).sum()),
        "n_at_or_after_first_cutoff": int((window.origin_time >= ts(CUTOFFS[0])).sum()),
        "n_all_earthquakes": len(d),
    }
    out["by_cutoff"] = []
    for cutoff in CUTOFFS:
        pre = window[window.origin_time < ts(cutoff)]
        st = b_value_stability(pre.mw.to_numpy())
        h = Histogram(*_spread_counts(pre))
        out["by_cutoff"].append(
            {
                "cutoff": cutoff,
                "n_with_mw": len(pre),
                "maximum_curvature": maximum_curvature(pre.mw.to_numpy()),
                "spread_maxc": round(float(h.maxc()[0]), 2),
                "b_stability": None if st is None else st[0],
            }
        )
    pre = window[window.origin_time < ts(CUTOFFS[0])]
    every = d[d.origin_time < ts(CUTOFFS[0])]
    out["composition"] = composition(pre, meta["mc"])
    out.update(resolution_and_coverage(pre, every, meta, out["composition"]["mode"]))
    s = Sample(pre, "native")
    # the fast count forms must equal the pipeline's own functions before they are trusted
    raw = Histogram(s.point() @ s.points(1)[0], s.points(1)[1])
    assert abs(raw.maxc()[0] - maximum_curvature(pre.mw.to_numpy())) < 1e-6
    st = b_value_stability(pre.mw.to_numpy())
    assert st is None or abs(raw.stability()[0] - st[0]) < 1e-6
    out["aliasing"] = aliasing(s, rng)
    out["as_published"] = estimates(s, s.points(1), rng)
    out["spread"] = estimates(s, s.spread(), rng)
    out["native"] = {}
    native_pool = every[(every.origin_time >= ts(START)) & every.native.notna()]
    for scale, group in native_pool.groupby("scale"):
        if len(group) < 3 * MIN_N:
            out["native"][scale] = {"n": len(group), "skipped": "fewer than 90 events"}
            continue
        to_mw = {"mb": mb_to_mw, "ms": ms_to_mw}.get(str(scale))
        g = Sample(group, "native")
        entry = estimates(g, g.points(0), rng, to_mw)
        entry["b_positive"] = b_positive_check(group, to_mw or (lambda x: x), rng)
        out["native"][scale] = entry
    out["as_of_sequence"] = as_of_sequence(window, region)
    out["epochs"] = by_epoch(pre, meta, rng)
    out["eras"] = by_era(native_pool, region, rng)
    out["fit_arithmetic"] = fit_arithmetic(pre, region, CUTOFFS[0])
    primary = pre[pre.origin_time >= ts(FITS[region]["primary_start"])]
    out["cut_mismatch"] = cut_mismatch(primary, region)
    out["law_against_record"] = law_against_record(primary, region)
    own = np.random.default_rng(SEED + 1)  # its own stream, so the results above do not move
    out["support"] = support(pre, region, own)
    out["direction"] = direction(primary, region, own)
    out["b_against_cut"] = b_against_cut(primary, region)
    return out


def by_epoch(pre: pd.DataFrame, meta: dict[str, float], rng: np.random.Generator) -> list[Any]:
    out = []
    for lo, hi in itertools.pairwise(EPOCHS):
        part = pre[(pre.origin_time >= ts(lo)) & (pre.origin_time < ts(hi))]
        years = (ts(hi) - ts(lo)).days / 365.25
        row: dict[str, Any] = {"from": lo, "to": hi, "n": len(part), "shares": shares(part)}
        row["per_year"] = {
            f"{m:g}": round(float((part.mw >= m - 1e-9).sum()) / years, 2)
            for m in (meta["mc"], meta["target"], 5.0, 5.5)
        }
        row["just_above_mc"] = share_just_above(part, meta["mc"], 1.0)
        if len(part) >= 3 * MIN_N:
            g = Sample(part, "native")
            row["as_published"] = maximum_curvature(part.mw.to_numpy())
            row["spread"] = {k: v for k, v in estimates(g, g.spread(), rng).items() if k != "n"}
        out.append(row)
    return out


def by_era(pool: pd.DataFrame, region: str, rng: np.random.Generator) -> list[dict[str, Any]]:
    """Every estimator on either side of one split. The split was chosen after seeing by_epoch."""
    mc = REGIONS[region]["mc"]
    out = []
    for lo, hi in itertools.pairwise((START, ERA_SPLIT[region], CUTOFFS[0])):
        part = pool[(pool.origin_time >= ts(lo)) & (pool.origin_time < ts(hi))]
        known = part[part.mw.notna()]
        s = Sample(known, "native")
        row: dict[str, Any] = {
            "from": lo,
            "to": hi,
            "spread": estimates(s, s.spread(), rng),
            "just_above": [
                {"mc": float(m), **share_just_above(known, float(m), 1.0)}
                for m in np.round(np.arange(mc, mc + 0.95, 0.1), 1)
            ],
        }
        mb = part[part.scale == "mb"]
        if len(mb) >= 3 * MIN_N and region != "california":
            g = Sample(mb, "native")
            row["native_mb"] = estimates(g, g.points(0), rng, mb_to_mw)
            row["native_mb"]["b_positive"] = b_positive_check(mb, mb_to_mw, rng)
        out.append(row)
    return out


def mb_to_mw(x: Any) -> Any:
    return 0.85 * x + 1.03


def ms_to_mw(x: Any) -> Any:
    return 0.67 * x + 2.07


def _spread_counts(d: pd.DataFrame) -> tuple[np.ndarray, int]:
    s = Sample(d, "native")
    m, first = s.spread()
    return s.point() @ m, first


# -------------------------------------------------------------------------------------- SYNTHETIC
def synthetic(rng: np.random.Generator) -> dict[str, Any]:
    """How far the error of each route swings as the true threshold moves across the lattice.

    Gutenberg-Richter mb (b = 1.1) thinned by a normal detection curve (sigma 0.2), with Mc taken
    two sigma above its midpoint (98 % detected), as in ADR-0074. A share ``coarse`` of the values
    is written to 0.1 and the rest to 0.01, then all are converted.
    """
    for _ in range(100):  # the repair must leave unconverted 0.1 magnitudes alone
        plain = np.round(3.0 + rng.exponential(0.4, size=300), 1)
        share, first = spread_matrix(plain, np.full(300, DM / 2))
        assert abs(Histogram(share.sum(axis=0), first).maxc()[0] - maximum_curvature(plain)) < 1e-6
    rows = []
    for coarse in (1.0, 0.125):
        for n in (300, 1500):
            errors: dict[str, list[float]] = {k: [] for k in ("raw", "spread", "native_scale")}
            scatter: dict[str, list[float]] = {k: [] for k in errors}
            for mc in np.round(np.arange(4.0, 4.75, 0.05), 2):
                truth = 0.85 * mc + 1.03
                got: dict[str, list[float]] = {k: [] for k in errors}
                for _ in range(200):
                    m = np.empty(0)
                    while m.size < n:
                        x = 3.0 + rng.exponential(math.log10(math.e) / 1.1, size=20 * n)
                        m = np.concatenate([m, x[rng.random(x.size) < _phi((x - mc + 0.4) / 0.2)]])
                    is_coarse = rng.random(n) < coarse
                    mb = np.where(is_coarse, np.round(m[:n], 1), np.round(m[:n], 2))
                    half = 0.85 * np.where(is_coarse, 0.05, 0.005)
                    exact = 0.85 * mb + 1.03
                    share, first = spread_matrix(exact, half)
                    fixed = Histogram(share.sum(axis=0), first).maxc()[0]
                    got["raw"].append(maximum_curvature(np.round(exact, 2)) - truth)
                    got["spread"].append(float(fixed) - truth)
                    got["native_scale"].append(0.85 * maximum_curvature(mb) + 1.03 - truth)
                for k, v in got.items():
                    errors[k].append(float(np.mean(v)))
                    scatter[k].append(float(np.std(v)))
            row: dict[str, Any] = {"share_written_to_0.1": coarse, "n_events": n}
            for k, v in errors.items():
                row[k] = {
                    "mean_error_min": round(min(v), 3),
                    "mean_error_max": round(max(v), 3),
                    "swing": round(max(v) - min(v), 3),
                    "typical_scatter": round(float(np.mean(scatter[k])), 3),
                }
            rows.append(row)
    return {
        "label": "SYNTHETIC",
        "true_mc_mb": [4.0, 4.7],
        "catalogues_per_point": 200,
        "rows": rows,
    }


def _phi(z: np.ndarray) -> np.ndarray:
    from scipy.special import ndtr  # noqa: PLC0415

    return np.asarray(ndtr(z))


def measure(paths: dict[str, Path], raw: Path) -> None:
    out: dict[str, Any] = {
        "statement": "Rupture research output, not an operational alert.",
        "settings": {
            "bootstrap": N_BOOT,
            "seed": SEED,
            "cutoffs": CUTOFFS,
            "epochs": EPOCHS,
            "interval": "95 % percentile; events resampled singly, and by calendar year",
        },
        "regions": {},
    }
    for region, path in paths.items():
        rng = np.random.default_rng(SEED)
        out["regions"][region] = audit_region(region, load(path), rng)
        out["regions"][region]["inputs_sha256"] = {
            str(f.relative_to(path)): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted(path.glob("**/events.parquet"))
        }
        say(f"{region}: done")
    out["california_comcat_below_the_floor"] = comcat_counts(raw)
    out["synthetic"] = synthetic(np.random.default_rng(SEED))
    JSON_PATH.write_text(json.dumps(out, indent=1, default=float) + "\n", encoding="utf-8")
    say(f"wrote {JSON_PATH}")


# --------------------------------------------------------------------------------------- the report
NAMES = {
    "maximum_curvature": "maximum curvature",
    "goodness_of_fit_90": "goodness of fit, 90 %",
    "goodness_of_fit_95": "goodness of fit, 95 %",
    "b_stability": "b-value stability",
}
SHORT = {"nepal-himalaya": "Nepal", "turkiye-eaf": "Türkiye", "california": "California"}


def interval(e: dict[str, Any] | None) -> str:
    """``4.4 [4.3, 4.5]``, wider of the two bootstraps; how often there was no answer, if often."""
    if e is None:
        return "not run"
    ends = [e, e.get("year_bootstrap", e)]
    lows = [x["low"] for x in ends if x["low"] is not None]
    highs = [x["high"] for x in ends if x["high"] is not None]
    head = "none" if e["mc"] is None else f"{e['mc']:.2f}"
    text = f"{head} [{min(lows):.2f}, {max(highs):.2f}]" if lows else head
    missing = max(x["resamples_without_estimate"] for x in ends)
    return text + (f" ({missing:.0%} of resamples: none)" if missing >= 0.05 else "")


def table(head: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    return "\n".join(lines + ["| " + " | ".join(r) + " |" for r in rows])


def ratio(e: dict[str, Any]) -> str:
    return f"{e['recorded_over_expected']:.2f} [{e['low']:.2f}, {e['high']:.2f}]"


def render_tables(regions: dict[str, Any]) -> dict[str, str]:
    t: dict[str, str] = {}
    rows = []
    for r, v in regions.items():
        c, q = v["composition"], v["published_window_reproduced"]
        conv = lambda s: s.get("mb", 0) + s.get("ms", 0)  # noqa: E731
        res = v["resolution"]
        rows.append(
            [
                f"{SHORT[r]} {v['published']['mc']:.2f}",
                f"{q['maximum_curvature']:.2f}",
                f"{q['n_at_or_after_first_cutoff']:,} of {q['n_with_mw']:,}",
                f"{conv(c['shares_all']):.1%}",
                f"{conv(c['shares_modal_bin']):.1%}",
                f"{conv(c['shares_at_or_above_mc']):.1%}",
                f"{res['converted_written_to_0.1'] / res['converted']:.0%}",
                f"{v['unconverted_before_cutoff']['n']:,}",
            ]
        )
    t["source"] = table(
        [
            "Published", "Reproduced", "Events used that postdate 2022-01-01", "Converted: all",
            "in the modal bin", "at or above Mc", "Converted values written to 0.1",
            "Earthquakes with no Mw",
        ],
        rows,
    )  # fmt: skip
    rows = []
    for r, v in regions.items():
        a = v["aliasing"]
        s, y, g = a["shift_events"], a["shift_years"], a["grid_phase"]
        rows.append(
            [
                SHORT[r],
                f"{a['raw']:.2f}",
                f"{a['spread']:.2f}",
                f"{s['mean']:+.2f} [{min(s['low'], y['low']):+.1f}, {max(s['high'], y['high']):+.1f}]",
                f"{max(s['share_moved'], y['share_moved']):.0%}",
                f"{g['raw_range'][0]:.2f} to {g['raw_range'][1]:.2f}",
                f"{g['spread_range'][0]:.2f} to {g['spread_range'][1]:.2f}",
            ]
        )
    t["alias"] = table(
        [
            "Before 2022-01-01", "As the pipeline does it", "Repaired", "Defect's shift, resampled",
            "Resamples it moves", "Sliding the bin grid: as is", "repaired",
        ],
        rows,
    )  # fmt: skip
    rows = []
    for name, label in NAMES.items():
        rows.append(
            [label + ", repaired bins"] + [interval(v["spread"][name]) for v in regions.values()]
        )
    for name, label in NAMES.items():
        row = [label + ", native mb only"]
        row += [
            interval(regions[r]["native"]["mb"][name]) for r in ("nepal-himalaya", "turkiye-eaf")
        ]
        rows.append([*row, "no mb near 2.7"])
    row = ["agreement with b-positive, native mb"]
    for r in ("nepal-himalaya", "turkiye-eaf"):
        row.append(interval(regions[r]["native"]["mb"]["b_positive"]["dm_min_0.2"]))
    ml = regions["california"]["native"]["assumed"]["b_positive"]["dm_min_0.2"]
    rows.append([*row, interval(ml) + " (ML and Md)"])
    rows.append(
        ["maximum curvature, native Mw only"]
        + [interval(v["native"]["moment"]["maximum_curvature"]) for v in regions.values()]
    )
    t["compare"] = table(["Estimator, events before 2022-01-01", *SHORT.values()], rows)
    rows = []
    for r, v in regions.items():
        for era in v["eras"]:
            just = {e["mc"]: e for e in era["just_above"]}
            mc = v["published"]["mc"]
            reach = next(
                (
                    m
                    for m, e in just.items()
                    if e["high"] >= 1 and e["recorded_over_expected"] >= 0.95
                ),
                None,
            )
            mb = era.get("native_mb")
            rows.append(
                [
                    f"{SHORT[r]} {era['from'][:4]} to {int(era['to'][:4]) - 1}",
                    f"{era['spread']['n']:,}",
                    ratio(just[mc]),
                    "none" if reach is None else f"{reach:.1f}",
                    interval(era["spread"]["maximum_curvature"]),
                    interval(era["spread"]["b_stability"]),
                    interval(mb["maximum_curvature"]) if mb else "",
                    interval(mb["b_positive"]["dm_min_0.1"]) if mb else "",
                ]
            )
    t["era"] = table(
        [
            "Era", "Events with Mw", "Recorded / expected just above published Mc",
            "Lowest cut where that reaches 1", "Maximum curvature, repaired", "b-value stability",
            "Maximum curvature, native mb",
            "Agreement with b-positive, native mb",
        ],
        rows,
    )  # fmt: skip
    rows = []
    for r, v in regions.items():
        c = v["cut_mismatch"]
        rows.append(
            [
                SHORT[r],
                f"{c['published_beta']:.4f}",
                f"{c['reproduced_beta']:.4f}",
                f"{c['b_published']:.2f}",
                f"{c['b_from_bin_edge']:.2f} ± {c['b_se']:.2f}",
                f"{c['n_kept']:,} → {c['n_from_bin_edge']:,}",
                f"{c['branching_ratio_published']:.2f} → {c['branching_ratio_rescaled']:.2f}",
            ]
        )
    t["cut"] = table(
        [
            "Fit", "Published beta", "Reproduced here", "Published b", "b from the bin edge",
            "Events", "Branching ratio, all else fixed",
        ],
        rows,
    )  # fmt: skip
    rows = []
    for r, v in regions.items():
        for e in v["law_against_record"]:
            rows.append(
                [
                    f"{SHORT[r]}, {e['case']}",
                    f"{e['n']:,}",
                    f"{e['b']:.2f} ± {max(e['b_se'], 0.01):.2f}",
                    f"{e['implied_at_target']:,.0f} / {e['recorded_at_target']:,}",
                    f"{e['ratio']:.2f}",
                    f"{e['recorded_at_target_per_year']:.1f}",
                    f"{e['implied_at_m6_per_year']:.2f}",
                ]
            )
    t["law"] = table(
        [
            "Training window",
            "Events",
            "b",
            "At target: law / recorded",
            "Ratio",
            "Recorded at target per year",
            "M ≥ 6 per year, by the law",
        ],
        rows,
    )
    t["support"] = table(
        ["Window", "Events with Mw", "b above the band", "Recorded / expected, that b",
         "Recorded / expected, b = 1", "Maximum curvature", "b-value stability"],
        [
            [
                f"{SHORT[r]} {w['window']}",
                f"{w['n_with_mw']:,}",
                f"{w['b_above_the_band']:.2f}",
                f"{w['recorded_over_expected']:.2f} [{w['interval'][0]:.2f}, {w['interval'][1]:.2f}]",
                f"{w['with_b_of_one']:.2f}",
                f"{w['maximum_curvature']:.1f}",
                "none" if w["b_stability"] is None else f"{w['b_stability']:.1f}",
            ]
            for r in ("nepal-himalaya", "turkiye-eaf")
            for w in regions[r]["support"]["windows"]
        ],
    )  # fmt: skip
    t["direction"] = table(
        ["Law-implied events at the target, per year", "Published window",
         "Cut aligned, from 1995", "Change", "Resamples with an increase",
         "From 1995 without the busiest year"],
        [
            [
                SHORT[r],
                f"{e['published_window_per_year']:.2f}",
                f"{e['aligned_late_window_per_year']:.2f}",
                f"{e['change']:+.2f} [{e['change_interval'][0]:+.2f}, {e['change_interval'][1]:+.2f}]",
                f"{e['share_of_resamples_with_increase']:.0%}",
                f"{e['aligned_late_window_without_it_per_year']:.2f} ({e['busiest_year']})",
            ]
            for r in ("nepal-himalaya", "turkiye-eaf")
            for e in [regions[r]["direction"]]
        ],
    )  # fmt: skip
    t["bcut"] = table(
        ["Training events", "Events", "b", "Branching ratio, all else fixed",
         "Share of it from parents above M 8.05"],
        [
            [
                f"{SHORT[r]}, {e['case']}",
                f"{e['n']:,}",
                f"{e['b']:.2f} ± {max(e['b_se'], 0.01):.2f}",
                f"{e['branching_ratio']:.2f}",
                f"{e['share_above_8.05']:.1%}",
            ]
            for r, v in regions.items()
            for e in v["b_against_cut"]
        ],
    )  # fmt: skip
    return t


def report_text(d: dict[str, Any]) -> str:
    """The Markdown report, entirely from the JSON."""
    regions = d["regions"]
    t = render_tables(regions)
    nep, tur, cal = (regions[r] for r in SHORT)
    syn = table(
        ["SYNTHETIC: share written to 0.1", "Events", "As is", "Repaired", "Native mb, converted"],
        [
            [f"{x['share_written_to_0.1']:.1%}", f"{x['n_events']:,}"]
            + [
                f"{x[k]['mean_error_min']:+.2f} to {x[k]['mean_error_max']:+.2f}"
                for k in ("raw", "spread", "native_scale")
            ]
            for x in d["synthetic"]["rows"]
        ],
    )
    floor = table(
        ["ComCat, California box", "Fullest bin", "Slope 2.0-2.5", "2.5-3.0", "3.0-3.5"],
        [
            [f"{x['from'][:4]} to {int(x['to'][:4]) - 1}", f"{x['mode']:.1f}"]
            + [
                f"{x['local_slope'][k][0]:.2f} ± {x['local_slope'][k][1]:.2f}"
                for k in ("2.0-2.5", "2.5-3.0", "3.0-3.5")
            ]
            for x in d["california_comcat_below_the_floor"]
        ],
    )
    cuts = table(
        ["Fit or refit cutoff", *SHORT.values()],
        [
            [row["cutoff"]]
            + [
                f"{v['by_cutoff'][i]['maximum_curvature']:.1f} / {v['by_cutoff'][i]['spread_maxc']:.1f}"
                f" / {v['by_cutoff'][i]['b_stability']:.1f}"
                for v in regions.values()
            ]
            for i, row in enumerate(nep["by_cutoff"])
        ],
    )
    missing = {}
    for name, v in (("nep", nep), ("tur", tur)):
        e = v["eras"][0]["just_above"][0]
        missing[name] = e["n_just_above"] / e["recorded_over_expected"] - e["n_just_above"]
    rate = {}
    law = cal["law_against_record"]
    rate["cal"] = [law[i]["ratio"] * law[i]["recorded_at_target_per_year"] for i in (0, 1)]
    seq = {k: v["as_of_sequence"] for k, v in (("nep", nep), ("tur", tur))}
    top = nep["composition"]["top_bins"]
    text = TEMPLATE.format(
        t=t, syn=syn, floor=floor, cuts=cuts, missing=missing, rate=rate, seq=seq, top=top,
        nep=nep, tur=tur, cal=cal, boot=d["settings"]["bootstrap"], seed=d["settings"]["seed"],
    )  # fmt: skip
    return re.sub(r"(?<=\d)%", " %", text)


def render() -> None:
    d = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    MD_PATH.write_text(report_text(d), encoding="utf-8")
    say(f"wrote {MD_PATH}")


TEMPLATE = """\
# Audit of the published regional Mc values

Research output, not an operational alert. No model was refitted, no forecast was rescored and no
published value was changed. Written by `reports/regional_mc_audit.py` from
`reports/regional-mc-audit.json`; the numbers in tables are filled in from that file.

## Answer

| Published value | Moved by the converted-magnitude defect? | Verdict |
|---|---|---|
| Nepal 4.40 | Barely: +0.04 on average, at most +0.2 | **Wrong for 1976 to 1994**, where completeness is about 4.7 to 5.2. **Since 1995 it is supported only by 2015**, the Gorkha year; without that year the same estimators give 4.5 to 4.6 |
| Türkiye 4.30 | No net shift; up to 0.3 either way when resampled | **Wrong for 1976 to 1994**, where completeness is about 4.5 to 5.0. **Not rejected since 1995**, but a shortfall of up to about a third is not excluded |
| California 2.70 | No: nothing near 2.7 is converted | **Not a completeness estimate.** It is the query floor (2.45) plus the +0.2 correction. As a cut it is not rejected from 1985; for 1976 to 1984 it is about 0.2 too low |

The defect is real but is not what is wrong with these numbers. Three other things are:

1. **One number is applied to 1976 onward.** Of the events expected in the 0.3 magnitude units above
   the published Mc, the catalogues for 1976 to 1994 hold {nep[eras][0][just_above][0][recorded_over_expected]:.0%} (Nepal) and {tur[eras][0][just_above][0][recorded_over_expected]:.0%} (Türkiye).
   The published fits train on those years.
2. **The published values were estimated on data up to 2026-08-01**, past every fit cutoff and
   across the scored period. The value happens to survive for California, and for Türkiye with an
   interval of 4.3 to 4.8. For Nepal the
   published method gives 4.5, not 4.4, before 2022-01-01, on a margin of one event
   ({top[0][n]} in bin {top[0][bin]}, {top[1][n]} in bin {top[1][bin]}).
3. **The fits cut at Mc but assume the lowest bin starts at Mc - 0.05**, which biases every published
   beta low. This is separate from Mc and was found while checking it.

## What produced each value

All three are `maximum_curvature` (fullest 0.1 bin of homogenised Mw, plus 0.2) over 1976-01-01 to
2026-08-01. Shares are for events before 2022-01-01. "Converted" means mb or Ms through Scordilis
(2006). California's magnitudes are mostly network ML and Md taken as Mw (ADR-0019), which is an
assumption and not a conversion: {cal[composition][shares_all][assumed]:.0%} of all and 100 % of the modal bin.

{t[source]}

- Most Türkiye earthquakes have no Mw at all (ML or Md only), so its Mw distribution shows where an Mw
  was computed as much as what was detected.
- Below Mw 4.0 no converted value can exist, because the relation starts at mb 3.5. Türkiye's fullest
  bin, 4.1, is just above that step, where converted mb join a population of regional Mw.
- Nepal and Türkiye used the rebuilt catalogues. Above Mc and before the cutoff they are the published
  ones: the training slices hash to the published `training_catalog_hash` values. The published
  catalogues themselves are not recoverable, and below Mc the rebuilt ones may differ. California was
  rebuilt for this audit and gives {cal[published_window_reproduced][n_from_bin_edge]:,} events from
  2.65 against 65,544 published.

## Could the defect have moved them?

The defect needs mb or Ms written to 0.1, which is the case ADR-0074 simulated. In these catalogues most mb
come from the ISC to two decimals, so few values sit on the coarse lattice and the effect is small.
"Repaired" shares each record among the bins its rounding cell overlaps after conversion.

{t[alias]}

A value of 4.30 could have been written to one decimal or two. It is read as one decimal only where
most values from the same scale, agency and year are on the 0.1 lattice.

Mean error of maximum curvature as the true threshold moves from mb 4.0 to 4.7, on SYNTHETIC
catalogues (200 per point):

{syn}

The first two rows are the ADR-0074 case. The last two resemble these catalogues.

## Estimators that do not share the defect

Point estimate and 95 % interval, all in Mw. The interval is the wider of two bootstraps ({boot}
resamples of single events, and of calendar years). It covers sampling only.

{t[compare]}

- The estimators disagree by more than their intervals. That is what a mixture of eras looks like, and
  the next section separates them.
- Goodness of fit at 90 % is lenient, and at 95 % it often finds nothing. An independent comparison
  (Wang and others, 2025) reports that most catalogue methods underestimate Mc when it is high.
- b-positive estimates b, not Mc. The row gives the lowest cut whose ordinary b agrees with it at
  95 %; that pairing is ours. California's row differences a mixture of ML and Md, so it is weak.

## Completeness changed, and the published value did not

"Recorded / expected" compares events in the 0.3 units from the published Mc with what those above
imply. A value well below 1 rejects the cut; a value near 1 does not certify it. The split years were
chosen after seeing four finer epochs, so this is exploratory; the JSON has all four. For Nepal since
1995 b-positive points higher (4.6), but its interval includes 4.4. This first table assumes b = 1:

{t[era]}

An interval wholly above 1, as for Nepal since 1995, says b = 1 is wrong there, not that the cut is
complete. The next table measures b above the band, resamples calendar years, and takes out the year
with the most events:

{t[support]}

- **1976 to 1994 is rejected either way**, in both regions.
- **Nepal since 1995 rests on 2015.** That year holds {nep[support][busiest_year_n_with_mw]:,} of the {nep[support][windows][1][n_with_mw]:,} events with Mw. Without it, or
  before it, the published method gives 4.5, b-value stability 4.5 to 4.6, and about 0.7 of the expected
  events are there just above 4.4. The interval for 1995 to 2014 reaches 1. The b of about 1.7 measured
  in those years is unusually steep, so the law may not hold there and the test is weak.
- **It is also a hindsight problem.** "4.4 since 1995" could not have been derived before the Gorkha
  sequence that the aftershock service was validated on: 1995 to 2014 gives 4.5.
- **Türkiye since 1995 is not rejected**, with or without 2020, but the lower ends of the intervals leave
  room for a shortfall of about a third (1995 to 2021), or 40 % without 2020.

Nepal's target threshold, 4.7, is also incomplete before 1995: {nep[eras][0][just_above][3][recorded_over_expected]:.2f} [{nep[eras][0][just_above][3][low]:.2f}, {nep[eras][0][just_above][3][high]:.2f}] of the
events expected from 4.7 to 5.0. No scored window falls in those years.

**California.** The query stops at 2.45, and the fullest bin is the lowest one. ComCat counts below
that floor, for the enclosing box, show where the distribution really turns over:

{floor}

The fullest bin is far lower than 2.5, but the slope flattens well above it, so 2.7 must not be
lowered on the strength of the mode. The 2.5 to 3.0 slope for 1976 to 1984 is the shortfall behind the
verdict.

## With only the data before each cutoff

Maximum curvature / repaired / b-value stability:

{cuts}

ADR-0019 set the target thresholds equal to the b-value-stability Mc (Nepal 4.7, Türkiye 4.6), also on
the full window. Before 2022-01-01 the same rule gives {nep[by_cutoff][0][b_stability]:.1f} and {tur[by_cutoff][0][b_stability]:.1f}.

## A second defect: the cut and the law disagree

`Catalog.at_least(mc)` keeps `mw >= mc`. The `etas` package then estimates beta, and the forecast
draws magnitudes, as if the lowest bin began at `mc - 0.05`. With magnitudes written to 0.1 the two
agree. With two decimals the lower half of the first bin is missing, and beta comes out low.

{t[cut]}

Nepal and Türkiye are reproduced to every published digit, on the published event counts. California
is not (3 % more events here; the cause was not traced). The last column rescales the published
branching ratio by beta / (beta - alpha) with every other parameter held fixed. **It is arithmetic,
not a refit**, and a refit would move the other parameters too.

Aligning the cut is not the end of it. For Nepal and Türkiye b keeps rising as the cut is raised, so the
aligned value is not a settled b, and the movement in their branching ratios above is the smallest of
their rows below, not an estimate of where it would end:

{t[bcut]}

**This changes how a maximum magnitude should be declared.** The last column is the share of the
branching ratio that comes from parents above M 8.05 under an unbounded law. For Türkiye it is
{tur[b_against_cut][0][share_above_8.05]:.0%} at the published beta, {tur[b_against_cut][1][share_above_8.05]:.0%} with the cut aligned and {tur[b_against_cut][5][share_above_8.05]:.0%} aligned from 1995. So part
of what a cap or taper appears to remove is this bias: a third of that share by alignment alone. The tail law, the cut and the training start should be declared
in one pre-registration and fitted together. The California rows start from this audit's own event set,
so their first branching ratio is not the published 0.95.

## Which published results depend on this, and which way they would move

Directions only. Nothing was rescored. The table applies each magnitude law to its own training
window, starting where the forecast starts it, at Mc - 0.05:

{t[law]}

With the cut aligned and the early years left out, the law and the record agree at the target for Nepal
and Türkiye. That is a consistency check, not independent evidence: the split year was chosen on much
the same counts.

It does not give a direction for the expected counts. Resampling calendar years, and reading both windows
from each resample:

{t[direction]}

Both intervals include zero, and leaving out one year reverses the sign in both regions. These are also
averages over clustered years, not what a forecast for a quiet window would issue.

| Result | Uses | Direction |
|---|---|---|
| ETAS fits (`docs/ETAS_BASELINE.md`) | all three Mc | Aligning the cut: b up, branching ratio down. About {missing[nep]:.0f} (Nepal) and {missing[tur]:.0f} (Türkiye) events are missing just above Mc in 1976 to 1994 (b = 1); what starting in 1995 would do to the background rate is unknown |
| CSEP schedules (`docs/BASELINE_RESULTS.md`) | those fits | Expected counts at the target: **unknown sign** for Nepal and Türkiye. Down for California by aligning the cut alone, {rate[cal][0]:.0f} to {rate[cal][1]:.0f} per year by the law. The effect on pass rates is unknown |
| Challengers and gains over ETAS (`reports/CHALLENGER_EVALUATION.md`, model cards) | the same Mc, the same baseline | **Unknown sign.** Model and baseline both move |
| Aftershock service (`docs/AFTERSHOCK.md`) | Mc, and b fixed at 1.138 and 1.026 | **Unknown sign.** It depends on the window: b is lower from all earlier years and higher from 1995 on (below) |
| Nepal event-based loss (`docs/RISK.md`) | the Nepal fit, and b = 1.138 | **Unknown sign** for the event rate. The b used there already equals the bin-edge value, so its size law would change little |

These follow from the magnitude law and the event counts with the rest of the model held still. A
refit would also move the triggering parameters, and could offset them.

**The aftershock validation used b from the future.** Its b comes from a catalogue that contains the
sequences being forecast. From earlier events only, at the published Mc:

- {seq[nep][sequence]}: b = {seq[nep][b_at_published_mc][0]:.2f} ± {seq[nep][b_at_published_mc][1]:.2f}, against 1.138 used
  ({seq[nep][b_there][0]:.2f} at that date's own Mc of {seq[nep][maximum_curvature]:.1f}).
- {seq[tur][sequence]}: b = {seq[tur][b_at_published_mc][0]:.2f} ± {seq[tur][b_at_published_mc][1]:.2f}, against 1.026 used.

From 1995 to the mainshock only, the same estimate is {seq[nep][b_at_published_mc_after_split][0]:.2f} ± {seq[nep][b_at_published_mc_after_split][1]:.2f} (Gorkha) and {seq[tur][b_at_published_mc_after_split][0]:.2f} ± {seq[tur][b_at_published_mc_after_split][1]:.2f}
(Kahramanmaras), both above the values used. So the input changes, and its direction depends on the
window. A lower b makes large aftershocks more probable, a higher one less.

## Proposed changes, none applied

1. **Repair the estimator.** Give `maximum_curvature` an optional half-width per magnitude and share
   each count among the bins its cell overlaps. `spread_matrix` in the script is that code. It costs a
   few lines, leaves unconverted 0.1 data unchanged, and handles mixed scales, which estimating in
   native mb does not. Record each magnitude's rounding step when it is ingested instead of inferring it.
2. **Refuse to report the query.** Return no estimate, with a reason, when the fullest bin is the
   lowest one the query or the conversion can fill.
3. **Estimate Mc, b and the target threshold on `[start, cutoff)`**, and store the window that was used.
   `_resolve_mc` should refuse a completeness window that ends after the fit cutoff.
4. **Use completeness by era**, or start training in 1995 for Nepal and Türkiye. A start date
   must be fixed before any scoring. This audit saw only data before the cutoff, but it did see it.
   For Nepal a 1995 start does not by itself make 4.4 safe.
5. **Align the cut**: keep `mw >= mc - delta_m / 2` in the training slice and the forecast history.

Items 3 to 5 change published fits, so they need an ADR and a new pre-registered run, together with
any maximum magnitude or taper.

## Limits

- The era result assumes the Gutenberg-Richter law holds just above Mc. A real bend in the size
  distribution would look the same. Two regions changing together in the same years makes a
  recording change the likelier reading, but it is an inference.
- Only {nep[eras][0][spread][n]} Nepal and {tur[eras][0][spread][n]} Türkiye events with Mw fall before 1995, so the early Mc is known only to a
  few tenths.
- Completeness in space, and just after large earthquakes, was not examined.
- The Scordilis relation was taken as given. Its scatter is in no interval.

## Sources opened

- ADR-0074 and its test, branch `feat/completeness-field-estimator`: the defect.
- Wang, Li, Feng and Sornette (2025), <https://arxiv.org/abs/2502.17838>: definitions of the
  goodness-of-fit and stability methods, and their comparison.
- Lippiello and Petrillo, <https://arxiv.org/abs/2306.09574>: b-positive, equations 15 and 20.
- Stallone and Spassiani, <https://arxiv.org/abs/2512.13599> (abstract page): spreading binned magnitudes
  uniformly leaves a detectable residue in exponentiality tests. The repair here spreads uniformly;
  that is adequate for finding a mode, not for such a test.
- Not read: Scordilis (2006), Wiemer and Wyss (2000), Woessner and Wiemer (2005), van der Elst (2021).
  Formulas from them are as restated in the sources above or in this repository.

## Reproduce

```sh
uv run python reports/regional_mc_audit.py build-california --raw RAW --out CALIFORNIA   # network
uv run python reports/regional_mc_audit.py measure --nepal data/catalogs/nepal-himalaya \\
    --turkiye data/catalogs/turkiye-eaf --california CALIFORNIA --raw RAW
uv run python reports/regional_mc_audit.py render
```

Seed {seed}. Input checksums are in the JSON. The catalogues are not in git, so a fresh clone has to
build them first, and live sources may have changed.
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", maxsplit=1)[0])
    sub = parser.add_subparsers(dest="verb", required=True)
    b = sub.add_parser("build-california")
    b.add_argument("--raw", type=Path, required=True)
    b.add_argument("--out", type=Path, required=True)
    m = sub.add_parser("measure")
    for name in ("nepal", "turkiye", "california", "raw"):
        m.add_argument(f"--{name}", type=Path, required=True)
    sub.add_parser("render")
    args = parser.parse_args()
    if args.verb == "build-california":
        build_california(args.raw, args.out)
    elif args.verb == "render":
        render()
    else:
        paths = {
            "nepal-himalaya": args.nepal,
            "turkiye-eaf": args.turkiye,
            "california": args.california,
        }
        measure(paths, args.raw)


if __name__ == "__main__":
    main()

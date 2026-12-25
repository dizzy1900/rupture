"""Is the published Mc a completeness threshold, what set it, and since when does it hold?"""

from __future__ import annotations

import itertools
import math
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import beta as beta_law

from rupture.pipelines.completeness import (
    MAXC_CORRECTION,
    b_value_aki,
    b_value_stability,
    maximum_curvature,
)
from rupture.pipelines.regional_mc_audit.b_positive import b_positive_check
from rupture.pipelines.regional_mc_audit.beta import YearSums, quantiles, year_draws
from rupture.pipelines.regional_mc_audit.counts import (
    FloatArray,
    Sample,
    ToMw,
    bin_index,
    estimates,
    identity,
    spread_matrix,
)
from rupture.pipelines.regional_mc_audit.inputs import (
    BIN_WIDTH,
    CUTOFFS,
    EPOCHS,
    MIN_EVENTS,
    START,
    AuditedRegion,
    utc,
)
from rupture.pipelines.regional_mc_audit.records import NATIVE_TO_MW, mb_to_mw

Table = list[dict[str, Any]]


def stability_mc(mw: pd.Series) -> float | None:
    """The pipeline's b-value-stability Mc, or None when no cut-off is stable."""
    found = b_value_stability(mw.to_numpy())
    return None if found is None else found[0]


def shares(d: pd.DataFrame) -> dict[str, float]:
    counts = d.scale.value_counts()
    return {str(k): round(int(v) / len(d), 4) for k, v in counts.items()}


def composition(d: pd.DataFrame, mc: float) -> dict[str, Any]:
    """What each bin near the mode is made of, and how many native values can land in it."""
    idx = bin_index(d.mw.to_numpy())
    mode = round(maximum_curvature(d.mw.to_numpy()) - MAXC_CORRECTION, 1)
    counts = np.bincount(idx)
    k = round(mode / BIN_WIDTH)
    rows = []
    for j in range(max(k - 3, 0), k + 7):
        inside = d[idx == j]
        lattice = sorted(inside[inside.scale == "mb"].native.round(1).unique())
        rows.append(
            {
                "bin": round(j * BIN_WIDTH, 1),
                "n": len(inside),
                "by_scale": {str(a): int(b) for a, b in inside.scale.value_counts().items()},
                "mb_values": [float(v) for v in lattice],
            }
        )
    ranked = np.argsort(-counts, kind="stable")[:3]
    in_mode = d[idx == k]
    return {
        "n_with_mw": len(d),
        "mode": mode,
        "top_bins": [{"bin": round(int(j) * BIN_WIDTH, 1), "n": int(counts[j])} for j in ranked],
        "shares_all": shares(d),
        "shares_modal_bin": shares(in_mode),
        "shares_at_or_above_mc": shares(d[d.mw >= mc]),
        "mb_agencies_in_modal_bin": {
            str(a): int(b)
            for a, b in in_mode[in_mode.scale == "mb"].magnitude_agency.value_counts().items()
        },
        "bins": rows,
    }


def resolution_and_coverage(
    pre: pd.DataFrame, every: pd.DataFrame, region: AuditedRegion, mode: float
) -> dict[str, Any]:
    """What never got an Mw, and how finely the converted magnitudes were written."""
    none = every[every.mw.isna()]
    coarse = pre[pre.scale.isin(["mb", "ms"])]
    in_mode = bin_index(coarse.mw.to_numpy()) == round(mode / BIN_WIDTH)
    coverage = []
    for m in np.round(np.arange(region.mc - 0.3, region.mc + 0.55, 0.1), 1):
        big = every[every.magnitude_value >= m - 1e-9]
        coverage.append(
            {
                "reported_at_or_above": float(m),
                "n": len(big),
                "with_mw": round(float(big.mw.notna().mean()), 3),
            }
        )
    return {
        "unconverted_before_cutoff": {
            "n": len(none),
            "by_type": {str(k): int(v) for k, v in none.magnitude_type.value_counts().items()},
            "mb_below_3.5": int(
                ((none.magnitude_type == "mb") & (none.magnitude_value < 3.5)).sum()
            ),
        },
        "resolution": {
            "converted": len(coarse),
            "converted_written_to_0.1": int((coarse.cell > 0.01).sum()),
            "converted_written_to_0.1_in_modal_bin": int(((coarse.cell > 0.01) & in_mode).sum()),
        },
        "mw_coverage": coverage,
    }


def aliasing(s: Sample, rng: np.random.Generator) -> dict[str, Any]:
    """Raw against repaired maximum curvature on the same data, resamples and shifted bin grids."""
    raw_shares, repaired_shares = s.rounded(s.mw), s.spread()

    def raw(w: FloatArray) -> FloatArray:
        return s.histogram(w, raw_shares).maxc()

    def repaired(w: FloatArray) -> FloatArray:
        return s.histogram(w, repaired_shares).maxc()

    out: dict[str, Any] = {
        "raw": round(float(raw(s.point())[0]), 2),
        "spread": round(float(repaired(s.point())[0]), 2),
    }
    for name, by_year in (("events", False), ("years", True)):
        w = s.weights(rng, by_year=by_year)
        shift = np.round(raw(w) - repaired(w), 6)
        out[f"shift_{name}"] = {
            "mean": round(float(shift.mean()), 3),
            "low": round(float(np.quantile(shift, 0.025)), 2),
            "high": round(float(np.quantile(shift, 0.975)), 2),
            "share_moved": round(float((shift != 0).mean()), 3),
        }
    # Where the Mw bin edges fall is arbitrary. Slide them; an honest mode moves with the grid by
    # at most half a bin, so anything beyond +/-0.05 is the lattice.
    raws, fixes = [], []
    for p in np.arange(-0.05, 0.05, 0.01):
        slid, slid_and_shared = s.rounded(s.mw_exact - p), spread_matrix(s.mw_exact - p, s.half)
        raws.append(float(s.histogram(s.point(), slid).maxc()[0] + p))
        fixes.append(float(s.histogram(s.point(), slid_and_shared).maxc()[0] + p))
    out["grid_phase"] = {
        "raw_range": [round(min(raws), 2), round(max(raws), 2)],
        "spread_range": [round(min(fixes), 2), round(max(fixes), 2)],
    }
    return out


def by_native_scale(pool: pd.DataFrame, rng: np.random.Generator) -> dict[str, Any]:
    """Every estimator on each magnitude scale alone, in the values as written."""
    out: dict[str, Any] = {}
    for key, group in pool.groupby("scale"):
        scale = str(key)
        if len(group) < 3 * MIN_EVENTS:
            out[scale] = {"n": len(group), "skipped": f"fewer than {3 * MIN_EVENTS} events"}
            continue
        out[scale] = native_estimates(group, rng, NATIVE_TO_MW.get(scale, identity))
    return out


def native_estimates(d: pd.DataFrame, rng: np.random.Generator, to_mw: ToMw) -> dict[str, Any]:
    s = Sample(d)
    entry = estimates(s, s.rounded(s.native), rng, to_mw)
    entry["b_positive"] = b_positive_check(d, rng, to_mw)
    return entry


def share_just_above(d: pd.DataFrame, mc: float, b: float) -> dict[str, Any]:
    """Recorded share of the events a Gutenberg-Richter law expects in [mc, mc + 0.3).

    The number expected follows from the events at mc + 0.3 and above. One is complete; well below
    one is missing small events (or a law that bends). Interval: Jeffreys, on the split.
    """
    low = int(((d.mw >= mc - BIN_WIDTH / 2 - 1e-9) & (d.mw < mc + 0.25 - 1e-9)).sum())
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


def recorded_over_expected(
    d: pd.DataFrame, mc: float, years: np.ndarray[Any, Any], rng: np.random.Generator
) -> dict[str, Any]:
    """Events in [mc, mc + 0.3) over what the law of the events *above* that band implies.

    b is measured above the band instead of assumed. Interval: calendar years resampled.
    """
    low = YearSums(d, years, mc - BIN_WIDTH / 2, mc + 0.25)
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


def largest_year(d: pd.DataFrame, edge: float) -> int:
    """The calendar year with the most events from ``edge`` up."""
    return int(d[d.mw >= edge - 1e-9].origin_time.dt.year.mode().iloc[0])


def support(pre: pd.DataFrame, region: AuditedRegion, rng: np.random.Generator) -> dict[str, Any]:
    """Whether the published Mc holds after the split, with and without the busiest year."""
    first, split, stop = int(START[:4]), region.split_year, int(CUTOFFS[0][:4])
    year = pre.origin_time.dt.year
    late = pre[year >= split]
    busiest = largest_year(late, region.bin_edge)
    after = np.arange(split, stop)
    windows = {
        f"{first} to {split - 1}": np.arange(first, split),
        f"{split} to {stop - 1}": after,
        f"{split} to {stop - 1} without {busiest}": after[after != busiest],
        f"{split} to {busiest - 1}": np.arange(split, busiest),
    }
    rows = []
    for label, years in windows.items():
        part = pre[year.isin(years)]
        rows.append(
            {
                "window": label,
                **recorded_over_expected(part, region.mc, years, rng),
                "maximum_curvature": maximum_curvature(part.mw.to_numpy()),
                "b_stability": stability_mc(part.mw),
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


def by_epoch(pre: pd.DataFrame, region: AuditedRegion, rng: np.random.Generator) -> Table:
    out = []
    for lo, hi in itertools.pairwise(EPOCHS):
        part = pre[(pre.origin_time >= utc(lo)) & (pre.origin_time < utc(hi))]
        years = (utc(hi) - utc(lo)).days / 365.25
        row: dict[str, Any] = {"from": lo, "to": hi, "n": len(part), "shares": shares(part)}
        row["per_year"] = {
            f"{m:g}": round(float((part.mw >= m - 1e-9).sum()) / years, 2)
            for m in (region.mc, region.target, 5.0, 5.5)
        }
        row["just_above_mc"] = share_just_above(part, region.mc, 1.0)
        if len(part) >= 3 * MIN_EVENTS:
            s = Sample(part)
            row["as_published"] = maximum_curvature(part.mw.to_numpy())
            row["spread"] = {k: v for k, v in estimates(s, s.spread(), rng).items() if k != "n"}
        out.append(row)
    return out


def by_era(pool: pd.DataFrame, region: AuditedRegion, rng: np.random.Generator) -> Table:
    """Every estimator on either side of one split. The split was chosen after seeing by_epoch."""
    out = []
    for lo, hi in itertools.pairwise((START, region.era_split, CUTOFFS[0])):
        part = pool[(pool.origin_time >= utc(lo)) & (pool.origin_time < utc(hi))]
        known = part[part.mw.notna()]
        s = Sample(known)
        row: dict[str, Any] = {
            "from": lo,
            "to": hi,
            "spread": estimates(s, s.spread(), rng),
            "just_above": [
                {"mc": float(m), **share_just_above(known, float(m), 1.0)}
                for m in np.round(np.arange(region.mc, region.mc + 0.95, 0.1), 1)
            ],
        }
        mb = part[part.scale == "mb"]
        # California has no mb near its published Mc of 2.7
        if len(mb) >= 3 * MIN_EVENTS and region.id != "california":
            row["native_mb"] = native_estimates(mb, rng, mb_to_mw)
        out.append(row)
    return out


def as_of_sequence(known: pd.DataFrame, region: AuditedRegion) -> dict[str, Any] | None:
    """Mc and b from what preceded the sequence the aftershock service was validated on."""
    if region.sequence is None:
        return None
    name, when = region.sequence
    before = known[known.origin_time < utc(when)]
    late = before[before.origin_time >= utc(region.era_split)]
    own = maximum_curvature(before.mw.to_numpy())

    def b_at(d: pd.DataFrame, mc: float) -> list[float]:
        b, sigma, n = b_value_aki(d.mw.to_numpy(), mc)
        return [round(b, 3), round(sigma, 3), n]

    return {
        "sequence": name,
        "before": when,
        "n_with_mw": len(before),
        "maximum_curvature": own,
        "b_there": b_at(before, own),
        "b_at_published_mc": b_at(before, region.mc),
        "b_at_published_mc_after_split": b_at(late, region.mc),
    }

"""What the published fits make of their Mc: the cut, the slope, and the law they imply.

Arithmetic on training events and stored parameters. Nothing is refitted: a branching ratio "at"
another beta holds every other published parameter fixed.
"""

from __future__ import annotations

import functools
import math
from typing import Any

import numpy as np
import pandas as pd

from rupture.pipelines.regional_mc_audit.beta import (
    YearSums,
    b_with_error,
    quantiles,
    tinti_beta,
    year_draws,
)
from rupture.pipelines.regional_mc_audit.counts import FloatArray
from rupture.pipelines.regional_mc_audit.inputs import (
    BIN_WIDTH,
    CUTOFFS,
    MIN_EVENTS,
    AuditedRegion,
    utc,
)
from rupture.pipelines.regional_mc_audit.published_mc import largest_year
from rupture.pipelines.regional_mc_audit.records import MB_LINE, MS_LINE

Table = list[dict[str, Any]]
FAR_TAIL = 8.05
"""The upper edge of the M 8.0 bin: the cap whose effect ADR-0080 compares with."""


def at_least(d: pd.DataFrame, magnitude: float) -> pd.DataFrame:
    return d[d.mw >= magnitude - 1e-9]


def cut_mismatch(primary: pd.DataFrame, region: AuditedRegion) -> dict[str, Any]:
    """The fit keeps ``mw >= mc``, then assumes its lowest bin starts at ``mc - 0.05``.

    For magnitudes written to two decimals that drops the lower half of the lowest bin. Compared
    here with the same formula on events from ``mc - 0.05`` up.
    """
    fit = region.fit
    kept, whole = at_least(primary, region.mc), at_least(primary, region.bin_edge)
    beta, beta_whole = tinti_beta(kept.mw, region.mc), tinti_beta(whole.mw, region.mc)
    aligned = b_with_error(beta_whole, len(whole))
    return {
        "published_beta": fit.beta,
        "published_n_targets": fit.targets,
        "reproduced_beta": round(beta, 4),
        "n_kept": len(kept),
        "n_from_bin_edge": len(whole),
        "beta_from_bin_edge": round(beta_whole, 4),
        "b_published": round(fit.beta / math.log(10), 3),
        "b_from_bin_edge": aligned["b"],
        "b_se": aligned["b_se"],
        "alpha": round(fit.alpha, 3),
        "branching_ratio_published": fit.branching_ratio,
        "branching_ratio_rescaled": round(fit.branching_ratio_at(beta_whole), 3),
    }


def law_against_record(primary: pd.DataFrame, region: AuditedRegion) -> Table:
    """Events at the target magnitude: what a fit's magnitude law implies against what is there."""
    late = primary[primary.origin_time >= utc(region.era_split)]
    out = []
    for label, part, cut in (
        ("as published", primary, region.mc),
        ("cut aligned", primary, region.bin_edge),
        (f"cut aligned, from {region.split_year}", late, region.bin_edge),
    ):
        n = len(at_least(part, cut))
        beta = tinti_beta(at_least(part, cut).mw, region.mc)
        seen = len(at_least(part, region.target))
        years = (utc(CUTOFFS[0]) - part.origin_time.min()).days / 365.25
        implied = n * math.exp(-beta * (region.target - region.bin_edge))
        implied_m6 = n * math.exp(-beta * (6.0 - region.bin_edge))
        out.append(
            {
                "case": label,
                "n": n,
                **b_with_error(beta, n),
                "implied_at_target": round(implied, 1),
                "recorded_at_target": seen,
                "ratio": round(implied / seen, 3),
                "recorded_at_target_per_year": round(seen / years, 2),
                "implied_at_m6_per_year": round(implied_m6 / years, 3),
            }
        )
    return out


def direction(
    primary: pd.DataFrame, region: AuditedRegion, rng: np.random.Generator
) -> dict[str, Any]:
    """Change in the law-implied target rate from the published window to the cut-aligned late one.

    Calendar years are resampled once per draw and both windows are read from the same draw.
    """
    reach = region.target - region.bin_edge
    years = np.arange(primary.origin_time.dt.year.min(), int(CUTOFFS[0][:4]))
    late = (years >= region.split_year).astype(float)
    published = YearSums(primary, years, region.mc)
    aligned = YearSums(primary, years, region.bin_edge)

    def rate(sums: YearSums, weights: FloatArray) -> FloatArray:
        n, beta = sums.beta(weights, region.mc)
        return np.asarray(n * np.exp(-beta * reach) / weights.sum(axis=1), dtype=np.float64)

    in_late = primary.origin_time.dt.year >= region.split_year
    busiest = largest_year(primary[in_late], region.bin_edge)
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


def b_against_cut(primary: pd.DataFrame, region: AuditedRegion) -> Table:
    """b as the cut rises, each with its cut on a bin edge, and what that does to the fit."""
    late = primary[primary.origin_time >= utc(region.era_split)]
    cases = [("as published", primary, region.mc, region.mc)]
    for k in range(4):
        cut = round(region.mc + k * BIN_WIDTH, 1)
        cases.append((f"aligned, cut {cut:.1f}", primary, cut, cut - BIN_WIDTH / 2))
    cases.append(
        (
            f"aligned, cut {region.mc:.1f}, from {region.split_year}",
            late,
            region.mc,
            region.bin_edge,
        )
    )
    out = []
    for label, d, mc, cut in cases:
        n = len(at_least(d, cut))
        beta = tinti_beta(at_least(d, cut).mw, mc)
        far = math.exp(-(beta - region.fit.alpha) * (FAR_TAIL - region.bin_edge))
        out.append(
            {
                "case": label,
                "n": n,
                **b_with_error(beta, n),
                "branching_ratio": round(region.fit.branching_ratio_at(beta), 3),
                "share_above_8.05": round(far, 4),
            }
        )
    return out


@functools.cache
def lattice_edge(scale: str, cell: float, cut: float) -> float:
    """Lower edge, in Mw, of the lowest native rounding cell whose recorded Mw reaches ``cut``."""
    slope, intercept = {"mb": MB_LINE, "ms": MS_LINE}.get(scale, (1.0, 0.0))
    step = 2 * cell
    k = math.floor((cut - intercept) / slope / step) - 1
    while round(slope * k * step + intercept, 2) < cut - 1e-9:
        k += 1
    return slope * (k * step - cell) + intercept


def fit_arithmetic(primary: pd.DataFrame, region: AuditedRegion) -> Table:
    """What the magnitude law of a fit would be at other cut-offs, cut as the fit cuts."""
    seen = len(at_least(primary, region.target))
    out = []
    for value in np.round(np.arange(region.mc - 0.2, region.mc + 0.75, 0.1), 1):
        cut = float(value)
        kept = at_least(primary, cut)
        if len(kept) < MIN_EVENTS:
            continue
        beta = tinti_beta(kept.mw, cut)
        # the same slope with each record's cut placed where its own rounding cell really ends
        edges = [lattice_edge(r.scale, r.cell, cut) for r in kept.itertuples()]
        exact = len(kept) / float((kept.mw_exact - np.array(edges)).sum())
        # the forecast draws from mc - 0.05 up, so that is where the law starts
        implied = len(kept) * math.exp(-beta * (region.target - cut + BIN_WIDTH / 2))
        implied_m6 = len(kept) * math.exp(-beta * (6.0 - cut + BIN_WIDTH / 2))
        out.append(
            {
                "mc": cut,
                "n": len(kept),
                "beta": round(beta, 4),
                "b": round(beta / math.log(10), 3),
                "beta_se": round(beta / math.sqrt(len(kept)), 3),
                "b_native_edge": round(exact / math.log(10), 3),
                "implied_at_target": round(implied, 1),
                "observed_at_target": seen,
                "implied_over_observed": round(implied / seen, 3),
                "implied_at_m6": round(implied_m6, 2),
            }
        )
    return out

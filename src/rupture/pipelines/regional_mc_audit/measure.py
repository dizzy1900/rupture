"""Every question for every region, and the JSON the report is rendered from."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from rupture.pipelines.completeness import maximum_curvature
from rupture.pipelines.regional_mc_audit.counts import Sample, estimates, spread_maxc
from rupture.pipelines.regional_mc_audit.inputs import (
    CUTOFFS,
    EPOCHS,
    N_BOOT,
    PUBLISHED_END,
    REGIONS,
    SEED,
    START,
    AuditedRegion,
    utc,
)
from rupture.pipelines.regional_mc_audit.published_fits import (
    b_against_cut,
    cut_mismatch,
    direction,
    fit_arithmetic,
    law_against_record,
)
from rupture.pipelines.regional_mc_audit.published_mc import (
    aliasing,
    as_of_sequence,
    by_epoch,
    by_era,
    by_native_scale,
    composition,
    resolution_and_coverage,
    stability_mc,
    support,
)
from rupture.pipelines.regional_mc_audit.records import load
from rupture.pipelines.regional_mc_audit.synthetic import synthetic


def _settings() -> dict[str, Any]:
    return {
        "bootstrap": N_BOOT,
        "seed": SEED,
        "cutoffs": list(CUTOFFS),
        "epochs": list(EPOCHS),
        "interval": "95 % percentile; events resampled singly, and by calendar year",
    }


def _published_window(d: pd.DataFrame, window: pd.DataFrame, region: AuditedRegion) -> Any:
    return {
        "maximum_curvature": maximum_curvature(window.mw.to_numpy()),
        "spread_maxc": spread_maxc(window),
        "b_stability": stability_mc(window.mw),
        "n_with_mw": len(window),
        "n_from_bin_edge": int((window.mw >= region.bin_edge - 1e-9).sum()),
        "n_at_or_after_first_cutoff": int((window.origin_time >= utc(CUTOFFS[0])).sum()),
        "n_all_earthquakes": len(d),
    }


def _at_cutoff(window: pd.DataFrame, cutoff: str) -> dict[str, Any]:
    pre = window[window.origin_time < utc(cutoff)]
    return {
        "cutoff": cutoff,
        "n_with_mw": len(pre),
        "maximum_curvature": maximum_curvature(pre.mw.to_numpy()),
        "spread_maxc": spread_maxc(pre),
        "b_stability": stability_mc(pre.mw),
    }


def _check_fast_estimators(region: AuditedRegion, s: Sample, mw: pd.Series) -> None:
    """The count forms must give what the pipeline's own functions give on this catalogue."""
    fast = s.histogram(s.point(), s.rounded(s.mw))
    theirs = (maximum_curvature(mw.to_numpy()), stability_mc(mw))
    ours = (float(fast.maxc()[0]), float(fast.stability()[0]))
    for name, a, b in zip(("maximum curvature", "b-value stability"), ours, theirs, strict=True):
        if abs(a - (np.nan if b is None else b)) > 1e-6 or np.isnan(a) != (b is None):
            msg = f"{region.id}: {name} is {a} from counts and {b} from the pipeline"
            raise RuntimeError(msg)


def audit_region(region: AuditedRegion, d: pd.DataFrame) -> dict[str, Any]:
    """Every table for one region. Reproducible: both random streams start from ``SEED``."""
    rng = np.random.default_rng(SEED)
    late_rng = np.random.default_rng(SEED + 1)
    known = d[d.mw.notna()]
    window = known[(known.origin_time >= utc(START)) & (known.origin_time < utc(PUBLISHED_END))]
    pre = window[window.origin_time < utc(CUTOFFS[0])]
    primary = pre[pre.origin_time >= utc(region.fit.primary_start)]
    every = d[d.origin_time < utc(CUTOFFS[0])]
    native = every[(every.origin_time >= utc(START)) & every.native.notna()]
    made_of = composition(pre, region.mc)
    s = Sample(pre)
    _check_fast_estimators(region, s, pre.mw)
    return {
        "published": {
            "mc": region.mc,
            "target": region.target,
            "query_floor": region.query_floor,
            "stability": region.stability,
        },
        "published_window_reproduced": _published_window(d, window, region),
        "by_cutoff": [_at_cutoff(window, cutoff) for cutoff in CUTOFFS],
        "composition": made_of,
        **resolution_and_coverage(pre, every, region, made_of["mode"]),
        # the entries below draw from ``rng`` in this order; moving one changes the ones after it
        "aliasing": aliasing(s, rng),
        "as_published": estimates(s, s.rounded(s.mw), rng),
        "spread": estimates(s, s.spread(), rng),
        "native": by_native_scale(native, rng),
        "as_of_sequence": as_of_sequence(window, region),
        "epochs": by_epoch(pre, region, rng),
        "eras": by_era(native, region, rng),
        "fit_arithmetic": fit_arithmetic(primary, region),
        "cut_mismatch": cut_mismatch(primary, region),
        "law_against_record": law_against_record(primary, region),
        "support": support(pre, region, late_rng),
        "direction": direction(primary, region, late_rng),
        "b_against_cut": b_against_cut(primary, region),
    }


def measure(catalogues: dict[str, Path], comcat_below_floor: list[dict[str, Any]]) -> Any:
    """The whole evidence file, from one catalogue directory per region id."""
    regions = {}
    for region_id, directory in catalogues.items():
        regions[region_id] = {
            **audit_region(REGIONS[region_id], load(directory)),
            "inputs_sha256": {
                str(f.relative_to(directory)): hashlib.sha256(f.read_bytes()).hexdigest()
                for f in sorted(directory.glob("**/events.parquet"))
            },
        }
    return {
        "statement": "Rupture research output, not an operational alert.",
        "settings": _settings(),
        "regions": regions,
        "california_comcat_below_the_floor": comcat_below_floor,
        "synthetic": synthetic(np.random.default_rng(SEED)),
    }


def write(evidence: dict[str, Any], path: Path) -> None:
    path.write_text(json.dumps(evidence, indent=1) + "\n", encoding="utf-8")

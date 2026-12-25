"""Render ``reports/regional-mc-audit.md`` from ``reports/regional-mc-audit.json``.

    uv run python -m rupture.reporting.regional_mc_audit

The JSON, written by :mod:`rupture.pipelines.regional_mc_audit`, is the only input. Every measured
number in the text and the tables is filled in from it. The conclusions are written by hand, so
:func:`check_conclusions` refuses to render them over evidence that no longer supports them.
"""

# ruff: noqa: E501  (the report template below holds Markdown tables)
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Final

REPORTS: Final[Path] = Path(__file__).resolve().parents[3] / "reports"
JSON_PATH: Final[Path] = REPORTS / "regional-mc-audit.json"
MD_PATH: Final[Path] = REPORTS / "regional-mc-audit.md"

NEPAL, TURKIYE, CALIFORNIA = "nepal-himalaya", "turkiye-eaf", "california"
SHORT = {NEPAL: "Nepal", TURKIYE: "Türkiye", CALIFORNIA: "California"}
ESTIMATORS = {
    "maximum_curvature": "maximum curvature",
    "goodness_of_fit_90": "goodness of fit, 90 %",
    "goodness_of_fit_95": "goodness of fit, 95 %",
    "b_stability": "b-value stability",
}

Json = dict[str, Any]


class StaleConclusionError(ValueError):
    """The evidence no longer supports a sentence the report states."""


# ------------------------------------------------------------------------------------ formatting
def table(head: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    return "\n".join(lines + ["| " + " | ".join(r) + " |" for r in rows])


def interval(e: Json) -> str:
    """``4.40 [4.30, 4.50]``, the wider of the two bootstraps, and how often there was no answer."""
    ends = [e, e.get("year_bootstrap", e)]
    lows = [x["low"] for x in ends if x["low"] is not None]
    highs = [x["high"] for x in ends if x["high"] is not None]
    head = "none" if e["mc"] is None else f"{e['mc']:.2f}"
    text = f"{head} [{min(lows):.2f}, {max(highs):.2f}]" if lows else head
    missing = max(x["resamples_without_estimate"] for x in ends)
    return text + (f" ({missing:.0%} of resamples: none)" if missing >= 0.05 else "")


def span(values: list[float]) -> str:
    """``4.5 to 4.6``, or ``4.5`` when both ends round to the same value."""
    low, high = f"{min(values):.1f}", f"{max(values):.1f}"
    return low if low == high else f"{low} to {high}"


def era_ratio(e: Json) -> str:
    return f"{e['recorded_over_expected']:.2f} [{e['low']:.2f}, {e['high']:.2f}]"


def b_text(e: Json) -> str:
    return f"{e['b']:.2f} ± {max(e['b_se'], 0.01):.2f}"


def converted(shares: Json) -> float:
    """The share of magnitudes that went through a Scordilis relation."""
    return float(shares.get("mb", 0) + shares.get("ms", 0))


def shift_range(aliasing: Json) -> tuple[float, float]:
    both = (aliasing["shift_events"], aliasing["shift_years"])
    return min(s["low"] for s in both), max(s["high"] for s in both)


def lowest_complete_cut(era: Json) -> float | None:
    """The lowest cut in an era where recorded over expected reaches 1."""
    for e in era["just_above"]:
        if e["high"] >= 1 and e["recorded_over_expected"] >= 0.95:
            return float(e["mc"])
    return None


# ----------------------------------------------------------------------------------- conclusions
def check_conclusions(regions: Json) -> None:
    """Raise :class:`StaleConclusionError` naming every stated conclusion the numbers contradict."""
    nepal, california = regions[NEPAL], regions[CALIFORNIA]
    late_nepal, without, before = nepal["support"]["windows"][1:]
    ca_early, ca_late = (era["just_above"][0] for era in california["eras"])
    holds = {
        "Nepal since 1995 is supported only by its busiest year": (
            late_nepal["maximum_curvature"] <= nepal["published"]["mc"]
            and min(without["maximum_curvature"], before["maximum_curvature"])
            > nepal["published"]["mc"]
        ),
        "nothing near California's Mc is converted": (
            converted(california["composition"]["shares_modal_bin"]) == 0
        ),
        "California's Mc is the query floor plus the correction": (
            abs(california["composition"]["mode"] - 0.05 - california["published"]["query_floor"])
            < 1e-6
        ),
        "California's Mc is rejected before the split and not after": (
            ca_early["high"] < 1 <= ca_late["high"]
        ),
    }
    for region, v in regions.items():
        cut, bcut = v["cut_mismatch"], v["b_against_cut"]
        holds[f"{region}: aligning the cut raises b and lowers the branching ratio"] = (
            cut["b_from_bin_edge"] > cut["b_published"]
            and cut["branching_ratio_rescaled"] < cut["branching_ratio_published"]
        )
        if region == CALIFORNIA:
            continue
        early, late = v["support"]["windows"][:2]
        change = v["direction"]
        aligned = [row["b"] for row in bcut[1:5]]
        holds |= {
            f"{region}: the published Mc is wrong before the split": early["interval"][1] < 1,
            f"{region}: it is not rejected after the split": late["interval"][1] >= 1,
            f"{region}: the direction of the expected counts is unknown": (
                change["change_interval"][0] < 0 < change["change_interval"][1]
            ),
            f"{region}: leaving out one year reverses the sign": (
                change["change"] > 0
                and change["aligned_late_window_without_it_per_year"]
                < change["published_window_per_year"]
            ),
            f"{region}: b keeps rising with the cut": aligned == sorted(aligned),
        }
    shares = [regions[TURKIYE]["b_against_cut"][i]["share_above_8.05"] for i in (0, 1, 5)]
    holds["the far-tail share falls with alignment and again from 1995"] = (
        shares[0] > shares[1] > shares[2]
    )
    stale = [claim for claim, true in holds.items() if not true]
    if stale:
        msg = f"rewrite these conclusions before rendering: {'; '.join(stale)}"
        raise StaleConclusionError(msg)


def figures(regions: Json) -> dict[str, str]:
    """Every number the prose quotes, by name."""
    nep, tur, cal = (regions[r] for r in SHORT)
    f: dict[str, str] = {}
    for name, v in (("nepal", nep), ("turkiye", tur)):
        late, without, before = v["support"]["windows"][1:]
        era = v["eras"][0]
        just = era["just_above"][0]
        cut = lowest_complete_cut(era)
        thresholds = [
            *([] if cut is None else [cut]),
            era["spread"]["maximum_curvature"]["mc"],
            era["native_mb"]["maximum_curvature"]["mc"],
            era["native_mb"]["b_positive"]["dm_min_0.1"]["mc"],
        ]
        apart = [without, before]
        seq = v["as_of_sequence"]
        shares = [v["b_against_cut"][i]["share_above_8.05"] for i in (0, 1, 5)]
        missing = just["n_just_above"] / just["recorded_over_expected"] - just["n_just_above"]
        maxc = v["spread"]["maximum_curvature"]
        both = (maxc, maxc["year_bootstrap"])
        f |= {
            f"{name}_mc": f"{v['published']['mc']:.1f}",
            f"{name}_early_mc": span(thresholds),
            f"{name}_early_recorded": f"{just['recorded_over_expected']:.0%}",
            f"{name}_early_missing": f"{missing:.0f}",
            f"{name}_early_n": f"{era['spread']['n']}",
            f"{name}_busiest": f"{v['support']['busiest_year']}",
            f"{name}_busiest_n": f"{v['support']['busiest_year_n_with_mw']:,}",
            f"{name}_late_n": f"{late['n_with_mw']:,}",
            f"{name}_late_shortfall": f"{1 - late['interval'][0]:.0%}",
            f"{name}_apart_shortfall": f"{1 - without['interval'][0]:.0%}",
            f"{name}_apart_maxc": span([w["maximum_curvature"] for w in apart]),
            f"{name}_apart_stability": span([w["b_stability"] for w in apart]),
            f"{name}_apart_mc": span(
                [w[k] for w in apart for k in ("maximum_curvature", "b_stability")]
            ),
            f"{name}_apart_recorded": span([w["recorded_over_expected"] for w in apart]),
            f"{name}_apart_b": span([w["b_above_the_band"] for w in apart]),
            f"{name}_before_busiest": before["window"],
            f"{name}_before_busiest_maxc": f"{before['maximum_curvature']:.1f}",
            f"{name}_shift_mean": f"{v['aliasing']['shift_events']['mean']:+.2f}",
            f"{name}_shift_high": f"{shift_range(v['aliasing'])[1]:+.1f}",
            f"{name}_shift_reach": f"{max(abs(x) for x in shift_range(v['aliasing'])):.1f}",
            f"{name}_maxc_interval": f"{min(x['low'] for x in both):.1f} to {max(x['high'] for x in both):.1f}",
            f"{name}_maxc_at_cutoff": f"{v['by_cutoff'][0]['maximum_curvature']:.1f}",
            f"{name}_stability_at_cutoff": f"{v['by_cutoff'][0]['b_stability']:.1f}",
            f"{name}_mode": f"{v['composition']['mode']:.1f}",
            f"{name}_tail_published": f"{shares[0]:.0%}",
            f"{name}_tail_aligned": f"{shares[1]:.0%}",
            f"{name}_tail_late": f"{shares[2]:.0%}",
            f"{name}_tail_removed": f"{1 - shares[1] / shares[0]:.0%}",
            f"{name}_sequence": seq["sequence"],
            f"{name}_sequence_mc": f"{seq['maximum_curvature']:.1f}",
            f"{name}_sequence_b_there": f"{seq['b_there'][0]:.2f}",
        }
        for key in ("b_at_published_mc", "b_at_published_mc_after_split"):
            f[f"{name}_sequence_{key}"] = f"{seq[key][0]:.2f} ± {seq[key][1]:.2f}"
    late_nep = nep["eras"][1]["native_mb"]["b_positive"]["dm_min_0.1"]
    top = nep["composition"]["top_bins"]
    law = [e["ratio"] * e["recorded_at_target_per_year"] for e in cal["law_against_record"][:2]]
    cal_cut, cal_lowest = cal["cut_mismatch"], lowest_complete_cut(cal["eras"][0])
    return f | {
        "nepal_b_positive": f"{late_nep['mc']:.1f}",
        "nepal_top_bins": f"{top[0]['n']} in bin {top[0]['bin']}, {top[1]['n']} in bin {top[1]['bin']}",
        "nepal_target_early": era_ratio(nep["eras"][0]["just_above"][3]),
        "california_floor": f"{cal['published']['query_floor']:.2f}",
        "california_too_low": "none"
        if cal_lowest is None
        else f"{cal_lowest - cal['published']['mc']:.1f}",
        "california_assumed": f"{cal['composition']['shares_all']['assumed']:.0%}",
        "california_assumed_mode": f"{cal['composition']['shares_modal_bin']['assumed']:.0%}",
        "california_n": f"{cal['published_window_reproduced']['n_from_bin_edge']:,}",
        "california_more_events": f"{cal_cut['n_kept'] / cal_cut['published_n_targets'] - 1:.0%}",
        "california_rate_published": f"{law[0]:.0f}",
        "california_rate_aligned": f"{law[1]:.0f}",
    }


# ---------------------------------------------------------------------------------------- tables
def source_table(regions: Json) -> str:
    rows = []
    for r, v in regions.items():
        c, q, res = v["composition"], v["published_window_reproduced"], v["resolution"]
        rows.append(
            [
                f"{SHORT[r]} {v['published']['mc']:.2f}",
                f"{q['maximum_curvature']:.2f}",
                f"{q['n_at_or_after_first_cutoff']:,} of {q['n_with_mw']:,}",
                f"{converted(c['shares_all']):.1%}",
                f"{converted(c['shares_modal_bin']):.1%}",
                f"{converted(c['shares_at_or_above_mc']):.1%}",
                f"{res['converted_written_to_0.1'] / res['converted']:.0%}",
                f"{v['unconverted_before_cutoff']['n']:,}",
            ]
        )
    head = [
        "Published",
        "Reproduced",
        "Events used that postdate 2022-01-01",
        "Converted: all",
        "in the modal bin",
        "at or above Mc",
        "Converted values written to 0.1",
        "Earthquakes with no Mw",
    ]
    return table(head, rows)


def alias_table(regions: Json) -> str:
    rows = []
    for r, v in regions.items():
        a = v["aliasing"]
        low, high = shift_range(a)
        moved = max(a["shift_events"]["share_moved"], a["shift_years"]["share_moved"])
        rows.append(
            [
                SHORT[r],
                f"{a['raw']:.2f}",
                f"{a['spread']:.2f}",
                f"{a['shift_events']['mean']:+.2f} [{low:+.1f}, {high:+.1f}]",
                f"{moved:.0%}",
                "{:.2f} to {:.2f}".format(*a["grid_phase"]["raw_range"]),
                "{:.2f} to {:.2f}".format(*a["grid_phase"]["spread_range"]),
            ]
        )
    head = [
        "Before 2022-01-01",
        "As the pipeline does it",
        "Repaired",
        "Defect's shift, resampled",
        "Resamples it moves",
        "Sliding the bin grid: as is",
        "repaired",
    ]
    return table(head, rows)


def synthetic_table(rows: list[Json]) -> str:
    return table(
        ["SYNTHETIC: share written to 0.1", "Events", "As is", "Repaired", "Native mb, converted"],
        [
            [f"{x['share_written_to_0.1']:.1%}", f"{x['n_events']:,}"]
            + [
                f"{x[k]['mean_error_min']:+.2f} to {x[k]['mean_error_max']:+.2f}"
                for k in ("raw", "spread", "native_scale")
            ]
            for x in rows
        ],
    )


def estimator_table(regions: Json) -> str:
    nep, tur, cal = (regions[r]["native"] for r in SHORT)
    rows = [
        [f"{label}, repaired bins"] + [interval(v["spread"][name]) for v in regions.values()]
        for name, label in ESTIMATORS.items()
    ]
    rows += [
        [
            f"{label}, native mb only",
            interval(nep["mb"][name]),
            interval(tur["mb"][name]),
            "no mb near 2.7",
        ]
        for name, label in ESTIMATORS.items()
    ]
    rows.append(
        ["agreement with b-positive, native mb"]
        + [interval(x["mb"]["b_positive"]["dm_min_0.2"]) for x in (nep, tur)]
        + [interval(cal["assumed"]["b_positive"]["dm_min_0.2"]) + " (ML and Md)"]
    )
    rows.append(
        ["maximum curvature, native Mw only"]
        + [interval(x["moment"]["maximum_curvature"]) for x in (nep, tur, cal)]
    )
    return table(["Estimator, events before 2022-01-01", *SHORT.values()], rows)


def era_table(regions: Json) -> str:
    rows = []
    for r, v in regions.items():
        for era in v["eras"]:
            reach = lowest_complete_cut(era)
            mb = era.get("native_mb")
            rows.append(
                [
                    f"{SHORT[r]} {era['from'][:4]} to {int(era['to'][:4]) - 1}",
                    f"{era['spread']['n']:,}",
                    era_ratio(era["just_above"][0]),
                    "none" if reach is None else f"{reach:.1f}",
                    interval(era["spread"]["maximum_curvature"]),
                    interval(era["spread"]["b_stability"]),
                    interval(mb["maximum_curvature"]) if mb else "",
                    interval(mb["b_positive"]["dm_min_0.1"]) if mb else "",
                ]
            )
    head = [
        "Era",
        "Events with Mw",
        "Recorded / expected just above published Mc",
        "Lowest cut where that reaches 1",
        "Maximum curvature, repaired",
        "b-value stability",
        "Maximum curvature, native mb",
        "Agreement with b-positive, native mb",
    ]
    return table(head, rows)


def support_table(regions: Json) -> str:
    rows = [
        [
            f"{SHORT[r]} {w['window']}",
            f"{w['n_with_mw']:,}",
            f"{w['b_above_the_band']:.2f}",
            f"{w['recorded_over_expected']:.2f} [{w['interval'][0]:.2f}, {w['interval'][1]:.2f}]",
            f"{w['with_b_of_one']:.2f}",
            f"{w['maximum_curvature']:.1f}",
            "none" if w["b_stability"] is None else f"{w['b_stability']:.1f}",
        ]
        for r in (NEPAL, TURKIYE)
        for w in regions[r]["support"]["windows"]
    ]
    head = [
        "Window",
        "Events with Mw",
        "b above the band",
        "Recorded / expected, that b",
        "Recorded / expected, b = 1",
        "Maximum curvature",
        "b-value stability",
    ]
    return table(head, rows)


def floor_table(epochs: list[Json]) -> str:
    slopes = ("2.0-2.5", "2.5-3.0", "3.0-3.5")
    return table(
        ["ComCat, California box", "Fullest bin", "Slope 2.0-2.5", "2.5-3.0", "3.0-3.5"],
        [
            [f"{x['from'][:4]} to {int(x['to'][:4]) - 1}", f"{x['mode']:.1f}"]
            + ["{:.2f} ± {:.2f}".format(*x["local_slope"][k]) for k in slopes]
            for x in epochs
        ],
    )


def cutoff_table(regions: Json) -> str:
    keys = ("maximum_curvature", "spread_maxc", "b_stability")
    by_cutoff = zip(*(v["by_cutoff"] for v in regions.values()), strict=True)
    return table(
        ["Fit or refit cutoff", *SHORT.values()],
        [
            [row[0]["cutoff"]] + [" / ".join(f"{e[k]:.1f}" for k in keys) for e in row]
            for row in by_cutoff
        ],
    )


def cut_table(regions: Json) -> str:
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
    head = [
        "Fit",
        "Published beta",
        "Reproduced here",
        "Published b",
        "b from the bin edge",
        "Events",
        "Branching ratio, all else fixed",
    ]
    return table(head, rows)


def b_against_cut_table(regions: Json) -> str:
    rows = [
        [
            f"{SHORT[r]}, {e['case']}",
            f"{e['n']:,}",
            b_text(e),
            f"{e['branching_ratio']:.2f}",
            f"{e['share_above_8.05']:.1%}",
        ]
        for r, v in regions.items()
        for e in v["b_against_cut"]
    ]
    head = [
        "Training events",
        "Events",
        "b",
        "Branching ratio, all else fixed",
        "Share of it from parents above M 8.05",
    ]
    return table(head, rows)


def law_table(regions: Json) -> str:
    rows = [
        [
            f"{SHORT[r]}, {e['case']}",
            f"{e['n']:,}",
            b_text(e),
            f"{e['implied_at_target']:,.0f} / {e['recorded_at_target']:,}",
            f"{e['ratio']:.2f}",
            f"{e['recorded_at_target_per_year']:.1f}",
            f"{e['implied_at_m6_per_year']:.2f}",
        ]
        for r, v in regions.items()
        for e in v["law_against_record"]
    ]
    head = [
        "Training window",
        "Events",
        "b",
        "At target: law / recorded",
        "Ratio",
        "Recorded at target per year",
        "M ≥ 6 per year, by the law",
    ]
    return table(head, rows)


def direction_table(regions: Json) -> str:
    rows = []
    for r in (NEPAL, TURKIYE):
        e = regions[r]["direction"]
        low, high = e["change_interval"]
        rows.append(
            [
                SHORT[r],
                f"{e['published_window_per_year']:.2f}",
                f"{e['aligned_late_window_per_year']:.2f}",
                f"{e['change']:+.2f} [{low:+.2f}, {high:+.2f}]",
                f"{e['share_of_resamples_with_increase']:.0%}",
                f"{e['aligned_late_window_without_it_per_year']:.2f} ({e['busiest_year']})",
            ]
        )
    head = [
        "Law-implied events at the target, per year",
        "Published window",
        "Cut aligned, from 1995",
        "Change",
        "Resamples with an increase",
        "From 1995 without the busiest year",
    ]
    return table(head, rows)


# ------------------------------------------------------------------------------------ the report
def report_text(evidence: Json) -> str:
    """The Markdown report, from the evidence alone."""
    regions = {r: evidence["regions"][r] for r in SHORT}
    check_conclusions(regions)
    text = TEMPLATE.format(
        source=source_table(regions),
        alias=alias_table(regions),
        synthetic=synthetic_table(evidence["synthetic"]["rows"]),
        estimators=estimator_table(regions),
        eras=era_table(regions),
        support=support_table(regions),
        floor=floor_table(evidence["california_comcat_below_the_floor"]),
        cutoffs=cutoff_table(regions),
        cut=cut_table(regions),
        b_against_cut=b_against_cut_table(regions),
        law=law_table(regions),
        direction=direction_table(regions),
        catalogues=evidence["synthetic"]["catalogues_per_point"],
        boot=evidence["settings"]["bootstrap"],
        seed=evidence["settings"]["seed"],
        **figures(regions),
    )
    return re.sub(r"(?<=\d)%", " %", text)


TEMPLATE = """\
# Audit of the published regional Mc values

Research output, not an operational alert. No model was refitted, no forecast was rescored and no
published value was changed. Written by `rupture.reporting.regional_mc_audit` from
`reports/regional-mc-audit.json`: every number measured here is filled in from that file, and the
renderer refuses if a main conclusion no longer follows from it. Published numbers quoted for comparison
come from the pages named beside them.

## Answer

| Published value | Moved by the converted-magnitude defect? | Verdict |
|---|---|---|
| Nepal 4.40 | Barely: {nepal_shift_mean} on average, at most {nepal_shift_high} | **Wrong for 1976 to 1994**, where completeness is about {nepal_early_mc}. **Since 1995 it is supported only by {nepal_busiest}**, the Gorkha year; without that year the same estimators give {nepal_apart_mc} |
| Türkiye 4.30 | No net shift; up to {turkiye_shift_reach} either way when resampled | **Wrong for 1976 to 1994**, where completeness is about {turkiye_early_mc}. **Not rejected since 1995**, but a shortfall of up to about {turkiye_late_shortfall} is not excluded |
| California 2.70 | No: nothing near 2.7 is converted | **Not a completeness estimate.** It is the query floor ({california_floor}) plus the +0.2 correction. As a cut it is not rejected from 1985; for 1976 to 1984 it is about {california_too_low} too low |

The defect is real but is not what is wrong with these numbers. Three other things are:

1. **One number is applied to 1976 onward.** Of the events expected in the 0.3 magnitude units above
   the published Mc, the catalogues for 1976 to 1994 hold {nepal_early_recorded} (Nepal) and {turkiye_early_recorded} (Türkiye).
   The published fits train on those years.
2. **The published values were estimated on data up to 2026-08-01**, past every fit cutoff and
   across the scored period. The value happens to survive for California, and for Türkiye with an
   interval of {turkiye_maxc_interval}. For Nepal the published method gives {nepal_maxc_at_cutoff}, not {nepal_mc}, before
   2022-01-01, on a thin margin ({nepal_top_bins}).
3. **The fits cut at Mc but assume the lowest bin starts at Mc - 0.05**, which biases every published
   beta low. This is separate from Mc and was found while checking it.

## What produced each value

All three are `maximum_curvature` (fullest 0.1 bin of homogenised Mw, plus 0.2) over 1976-01-01 to
2026-08-01. Shares are for events before 2022-01-01. "Converted" means mb or Ms through Scordilis
(2006). California's magnitudes are mostly network ML and Md taken as Mw (ADR-0019), which is an
assumption and not a conversion: {california_assumed} of all and {california_assumed_mode} of the modal bin.

{source}

- Most Türkiye earthquakes have no Mw at all (ML or Md only), so its Mw distribution shows where an Mw
  was computed as much as what was detected.
- Below Mw 4.0 no converted value can exist, because the relation starts at mb 3.5. Türkiye's fullest
  bin, {turkiye_mode}, is just above that step, where converted mb join a population of regional Mw.
- Nepal and Türkiye used the rebuilt catalogues. Above Mc and before the cutoff they are the published
  ones: the training slices hash to the published `training_catalog_hash` values. The published
  catalogues themselves are not recoverable, and below Mc the rebuilt ones may differ. California was
  rebuilt for this audit and gives {california_n} events from 2.65 against 65,544 published.

## Could the defect have moved them?

The defect needs mb or Ms written to 0.1, which is the case ADR-0074 simulated. In these catalogues most mb
come from the ISC to two decimals, so few values sit on the coarse lattice and the effect is small.
"Repaired" shares each record among the bins its rounding cell overlaps after conversion.

{alias}

A value of 4.30 could have been written to one decimal or two. It is read as one decimal only where
most values from the same scale, agency and year are on the 0.1 lattice.

Mean error of maximum curvature as the true threshold moves from mb 4.0 to 4.7, on SYNTHETIC
catalogues ({catalogues} per point):

{synthetic}

The first two rows are the ADR-0074 case. The last two resemble these catalogues.

## Estimators that do not share the defect

Point estimate and 95 % interval, all in Mw. The interval is the wider of two bootstraps ({boot}
resamples of single events, and of calendar years). It covers sampling only.

{estimators}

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
1995 b-positive points higher ({nepal_b_positive}), but its interval includes {nepal_mc}. This first table assumes b = 1:

{eras}

An interval wholly above 1, as for Nepal since 1995, says b = 1 is wrong there, not that the cut is
complete. The next table measures b above the band, resamples calendar years, and takes out the year
with the most events:

{support}

- **1976 to 1994 is rejected either way**, in both regions.
- **Nepal since 1995 rests on {nepal_busiest}.** That year holds {nepal_busiest_n} of the {nepal_late_n} events with Mw. Without it, or
  before it, the published method gives {nepal_apart_maxc}, b-value stability {nepal_apart_stability}, and about {nepal_apart_recorded} of the expected
  events are there just above {nepal_mc}. The interval for {nepal_before_busiest} reaches 1. The b of about {nepal_apart_b} measured
  in those years is unusually steep, so the law may not hold there and the test is weak.
- **It is also a hindsight problem.** "4.4 since 1995" could not have been derived before the Gorkha
  sequence that the aftershock service was validated on: {nepal_before_busiest} gives {nepal_before_busiest_maxc}.
- **Türkiye since 1995 is not rejected**, with or without {turkiye_busiest}, but the lower ends of the intervals
  leave room for a shortfall of {turkiye_late_shortfall}, or {turkiye_apart_shortfall} without {turkiye_busiest}.

Nepal's target threshold, 4.7, is also incomplete before 1995: {nepal_target_early} of the events
expected from 4.7 to 5.0. No scored window falls in those years.

**California.** The query stops at 2.45, and the fullest bin is the lowest one. ComCat counts below
that floor, for the enclosing box, show where the distribution really turns over:

{floor}

The fullest bin is far lower than 2.5, but the slope flattens well above it, so 2.7 must not be
lowered on the strength of the mode. The 2.5 to 3.0 slope for 1976 to 1984 is the shortfall behind the
verdict.

## With only the data before each cutoff

Maximum curvature / repaired / b-value stability:

{cutoffs}

ADR-0019 set the target thresholds equal to the b-value-stability Mc (Nepal 4.7, Türkiye 4.6), also on
the full window. Before 2022-01-01 the same rule gives {nepal_stability_at_cutoff} and {turkiye_stability_at_cutoff}.

## A second defect: the cut and the law disagree

`Catalog.at_least(mc)` keeps `mw >= mc`. The `etas` package then estimates beta, and the forecast
draws magnitudes, as if the lowest bin began at `mc - 0.05`. With magnitudes written to 0.1 the two
agree. With two decimals the lower half of the first bin is missing, and beta comes out low.

{cut}

Nepal and Türkiye are reproduced to every published digit, on the published event counts. California
is not ({california_more_events} more events here; the cause was not traced). The last column rescales the published
branching ratio by beta / (beta - alpha) with every other parameter held fixed. **It is arithmetic,
not a refit**, and a refit would move the other parameters too.

Aligning the cut is not the end of it. For Nepal and Türkiye b keeps rising as the cut is raised, so the
aligned value is not a settled b, and the movement in their branching ratios above is the smallest of
their rows below, not an estimate of where it would end:

{b_against_cut}

**This changes how a maximum magnitude should be declared.** The last column is the share of the
branching ratio that comes from parents above M 8.05 under an unbounded law. For Türkiye it is
{turkiye_tail_published} at the published beta, {turkiye_tail_aligned} with the cut aligned and {turkiye_tail_late} aligned from 1995. So part
of what a cap or taper appears to remove is this bias: {turkiye_tail_removed} of that share by alignment alone. The tail
law, the cut and the training start should be declared in one pre-registration and fitted together. The
California rows start from this audit's own event set, not the published one.

## Which published results depend on this, and which way they would move

Directions only. Nothing was rescored. The table applies each magnitude law to its own training
window, starting where the forecast starts it, at Mc - 0.05:

{law}

With the cut aligned and the early years left out, the law and the record agree at the target for Nepal
and Türkiye. That is a consistency check, not independent evidence: the split year was chosen on much
the same counts.

It does not give a direction for the expected counts. Resampling calendar years, and reading both windows
from each resample:

{direction}

Both intervals include zero, and leaving out one year reverses the sign in both regions. These are also
averages over clustered years, not what a forecast for a quiet window would issue.

| Result | Uses | Direction |
|---|---|---|
| ETAS fits (`docs/ETAS_BASELINE.md`) | all three Mc | Aligning the cut: b up, branching ratio down. About {nepal_early_missing} (Nepal) and {turkiye_early_missing} (Türkiye) events are missing just above Mc in 1976 to 1994 (b = 1); what starting in 1995 would do to the background rate is unknown |
| CSEP schedules (`docs/BASELINE_RESULTS.md`) | those fits | Expected counts at the target: **unknown sign** for Nepal and Türkiye. Down for California by aligning the cut alone, {california_rate_published} to {california_rate_aligned} per year by the law. The effect on pass rates is unknown |
| Challengers and gains over ETAS (`reports/CHALLENGER_EVALUATION.md`, model cards) | the same Mc, the same baseline | **Unknown sign.** Model and baseline both move |
| Aftershock service (`docs/AFTERSHOCK.md`) | Mc, and b fixed at 1.138 and 1.026 | **Unknown sign.** It depends on the window: b is lower from all earlier years and higher from 1995 on (below) |
| Nepal event-based loss (`docs/RISK.md`) | the Nepal fit, and b = 1.138 | **Unknown sign** for the event rate. The b used there already equals the bin-edge value, so its size law would change little |

These follow from the magnitude law and the event counts with the rest of the model held still. A
refit would also move the triggering parameters, and could offset them.

**The aftershock validation used b from the future.** Its b comes from a catalogue that contains the
sequences being forecast. From earlier events only, at the published Mc:

- {nepal_sequence}: b = {nepal_sequence_b_at_published_mc}, against 1.138 used
  ({nepal_sequence_b_there} at that date's own Mc of {nepal_sequence_mc}).
- {turkiye_sequence}: b = {turkiye_sequence_b_at_published_mc}, against 1.026 used.

From 1995 to the mainshock only, the same estimate is {nepal_sequence_b_at_published_mc_after_split} (Gorkha) and {turkiye_sequence_b_at_published_mc_after_split}
(Kahramanmaras), both above the values used. So the input changes, and its direction depends on the
window. A lower b makes large aftershocks more probable, a higher one less.

## Proposed changes, none applied

1. **Repair the estimator.** Give `maximum_curvature` an optional half-width per magnitude and share
   each count among the bins its cell overlaps. `spread_matrix` in
   `src/rupture/pipelines/regional_mc_audit/counts.py` is that code. It costs a few lines, leaves unconverted 0.1 data unchanged, and handles mixed scales, which estimating in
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
- Only {nepal_early_n} Nepal and {turkiye_early_n} Türkiye events with Mw fall before 1995, so the early Mc is known only to a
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
uv run python -m rupture.pipelines.regional_mc_audit build-california --raw RAW --out CALIFORNIA   # network
uv run python -m rupture.pipelines.regional_mc_audit measure --nepal data/catalogs/nepal-himalaya \\
    --turkiye data/catalogs/turkiye-eaf --california CALIFORNIA --raw RAW --out reports/regional-mc-audit.json
uv run python -m rupture.reporting.regional_mc_audit
```

Seed {seed}. Input checksums are in the JSON. The catalogues are not in git, so a fresh clone has to
build them first, and live sources may have changed.
"""


def main() -> int:
    """Entry point for ``python -m rupture.reporting.regional_mc_audit``."""
    evidence = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    MD_PATH.write_text(report_text(evidence), encoding="utf-8")
    sys.stdout.write(f"wrote {MD_PATH}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

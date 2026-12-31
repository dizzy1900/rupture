"""The marks of ``experiments/_predictability-budget/plan.md``, from the units of the runs.

Written before any judged unit was made. Everything is SYNTHETIC. A mark that needs a unit which
was not run is ``None``: not decided, which the plan counts as not passed.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from rupture.pipelines.predictability_budget_check import (
    ACTIVE_BETA,
    BURN_IN,
    CEILING_SECONDS,
    DELTA_M,
    END,
    LAWS,
    QUIET_BETA,
    SEED,
    Unit,
    calculated,
    code_hash,
    gutenberg_richter,
    kept_share,
    load,
    setup_for,
    side_for,
    units,
)
from rupture.scoring.predictability_budget import rank_among
from rupture.scoring.recorded_event.kernels import branching_ratio

FloatArray = npt.NDArray[np.float64]
Units = dict[Unit, dict[str, Any]]
Mark = bool | None
ESTIMATES = ("realised", "own_synthetics", "calculated")
SIZES = (300, 1000, 3000, 10_000)


# ------------------------------------------------------------------------------------ Part A
def ratio_with_error(top: FloatArray, bottom: FloatArray) -> tuple[float, float]:
    """A ratio of two sums over catalogues, and its standard error by linearisation."""
    ratio = float(top.sum() / bottom.sum())
    left = top - ratio * bottom
    return ratio, float(math.sqrt(top.size * np.var(left, ddof=1)) / bottom.sum())


def simulated_gain(rows: FloatArray, area: float) -> tuple[float, float]:
    """Nats an event from (events, sum of ln lambda, integral of lambda), one row a catalogue.

    The integral less the events has mean zero and is added; the Poisson rate is the pooled one."""
    n, logs, whole = rows.T
    pooled = float(n.sum()) / (n.size * area * (END - BURN_IN))
    gain, _ = ratio_with_error(logs + n - whole, n)
    # each catalogue moves the pooled rate too: ln of the mean count moves by n / sum(n)
    left = logs + n - whole - gain * n - (n - n.mean())
    error = math.sqrt(n.size * float(np.var(left, ddof=1))) / float(n.sum())
    return gain - math.log(pooled), error


def simulated_magnitudes(rows: Sequence[Any]) -> tuple[float, float]:
    counts = np.array([[r[3], r[4]] for r in rows], dtype=np.float64)  # catalogue, state, bin
    laws = np.stack([gutenberg_richter(b).probabilities() for b in (ACTIVE_BETA, QUIET_BETA)])
    share = counts.sum(axis=(0, 2)) / counts.sum()
    gain = np.log(laws / (share @ laws))
    return ratio_with_error((counts * gain).sum(axis=(1, 2)), counts.sum(axis=(1, 2)))


def part_a(held: Units, every: Sequence[Unit] | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for part, law in (*(("A1", k) for k in LAWS), ("A2", "N"), ("A2", "C"), ("A3", "M")):
        source = "A1" if part == "A3" else part
        wanted = [u for u in every or units() if u[:2] == (source, law)]
        route2 = held.get(("route2", law, 0, 0))
        if route2 is None or any(u not in held for u in wanted):
            out[f"{part}-{law}"] = {"passed": None}
            continue
        rows = [row for u in wanted for row in held[u]["rows"]]
        if part == "A3":
            gain, error = simulated_magnitudes(rows)
            other = route2["magnitude"]
        else:
            area = LAWS[law].side_km ** 2 if part == "A2" else 1.0
            gain, error = simulated_gain(np.array([r[:3] for r in rows], dtype=np.float64), area)
            other = route2["time" if part == "A1" else "total"]["per_event"]
        out[f"{part}-{law}"] = {
            "simulated": gain, "standard_error": error, "calculated": other,
            "catalogues": len(rows), "events": int(sum(r[0] for r in rows)),
            "difference_in_errors": (gain - other) / error,
            "passed": bool(abs(gain - other) <= 3.0 * error and error <= 0.03 * other),
        }  # fmt: skip
    moved, still = {}, {}
    for law in LAWS:
        r = held.get(("route2", law, 0, 0))
        if r is None:
            continue
        still[law] = r["no_clustering"]
        for key in ("time", "total", "magnitude"):
            if key in r:
                a, b = (x["per_event"] if key != "magnitude" else x
                        for x in (r[key], r[key + "_halved"]))  # fmt: skip
                moved[f"{law}-{key}"] = b / a - 1.0
    whole = len(still) == len(LAWS)
    out["A4"] = {
        "moved": moved,
        "passed": max(map(abs, moved.values())) <= 0.005 if whole else None,
    }
    out["A5"] = {"gain": still, "passed": max(map(abs, still.values())) <= 1e-6 if whole else None}
    return out


# ------------------------------------------------------------------------------------ Part B
def truth_of(law: str, size: int) -> dict[str, float]:
    setup = setup_for(law, size)
    time_only, both, kept = calculated(setup.parameters, setup.law, setup.geometry)
    return {
        "total": both.per_event, "time": time_only.per_event,
        "space": both.per_event - time_only.per_event, "kept": kept,
        "side_degrees": side_for(law, size), "targets": time_only.mean_rate * (END - BURN_IN),
    }  # fmt: skip


def estimate(unit: dict[str, Any], name: str, part: str = "total", model: str = "E0") -> float:
    """NaN is an estimate that is not there: a failed fit, or synthetics that were refused."""
    fit = unit.get(model)
    if name == "truth":
        return float(unit["at_truth"][part])
    if fit is None or fit.get("failure") is not None:
        return math.nan
    if name == "realised":
        return float(fit["gain"][part])
    if name == "own_synthetics":
        own = unit.get("own", {})
        return float(np.mean(own[part])) if part in own else math.nan
    both = fit.get("calculated")
    if both is None:
        return math.nan
    return float(both["total"] - both["time"] if part == "space" else both[part])


def summary(values: Sequence[float], truth: float) -> dict[str, Any]:
    v = np.asarray(values, dtype=np.float64)
    good = v[np.isfinite(v)]
    out: dict[str, Any] = {"catalogues": int(v.size), "missing": int(v.size - good.size)}
    if not good.size:
        return out | {"useful": False}
    low, q05, q50, q95, high = np.percentile(good, [2.5, 5.0, 50.0, 95.0, 97.5]).tolist()
    return out | {
        "median_over_truth": q50 / truth, "mean_over_truth": float(good.mean()) / truth,
        "p05_over_truth": q05 / truth, "p95_over_truth": q95 / truth,
        "sd_over_truth": float(good.std(ddof=1)) / truth if good.size > 1 else None,
        "high_over_low": high / low if low > 0.0 else math.inf,
        "useful": all(_in_range(np.where(np.isfinite(v), v, x), truth) for x in (0.0, 1e300)),
    }  # fmt: skip


def _in_range(values: FloatArray, truth: float) -> bool:
    """B1 for one cell. A missing estimate has been put outside the range, on either side."""
    q05, q50, q95 = (np.percentile(values, [5.0, 50.0, 95.0]) / truth).tolist()
    return bool(abs(q50 - 1.0) <= 0.10 and q05 >= 0.75 and q95 <= 1.25)


def cell(held: Units, part: str, law: str, size: int) -> list[dict[str, Any]] | None:
    wanted = [u for u in units() if u[:3] == (part, law, size)]
    if not wanted or any(u not in held for u in wanted):
        return None
    return [held[u] for u in wanted]


def cells(held: Units) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for law in "NC":
        for size in (*SIZES, 30_000):
            truth = truth_of(law, size)
            here: dict[str, Any] = {"truth": truth}
            fits, true = cell(held, "fit", law, size), cell(held, "true", law, size)
            for part in ("total", "time", "space"):
                for name in ESTIMATES if fits is not None else ():
                    values = [estimate(u, name, part) for u in fits or ()]
                    here[f"{name}-{part}"] = summary(values, truth[part])
                for units_ in (fits, true):
                    if units_ is not None:
                        key = "at_truth" if units_ is fits else "at_truth_only"
                        values = [estimate(u, "truth", part) for u in units_]
                        here[f"{key}-{part}"] = summary(values, truth[part])
            if fits is not None:
                here["thrown"] = [int(u["thrown"]) for u in fits]
                n = [u["E0"].get("branching", math.nan) for u in fits]
                here["fitted_branching"] = {
                    "median": float(np.nanmedian(n)), "at_least_one": int(np.sum(np.array(n) >= 1)),
                    "on_the_box": sum(bool(u["E0"]["on_the_box"]) for u in fits),
                }  # fmt: skip
                other = [(u["from_g"], u["E0"]) for u in fits if "from_g" in u]
                if other:
                    here["start_g_higher_by_nats"] = [
                        None if g["failure"] or e["failure"] else g["score"] - e["score"]
                        for g, e in other
                    ]
            out[f"{law}-{size}"] = here
    return out


def fitting_adds_little(found: dict[str, Any]) -> bool | None:
    """Whether the spread at the true parameters may stand for the spread of a fit."""
    ratios = []
    for law in "NC":
        for size in (300, 1000, 3000):
            here = found[f"{law}-{size}"]
            if "at_truth-total" not in here:
                return None
            ratios.append(here["realised-total"]["sd_over_truth"]
                          / here["at_truth-total"]["sd_over_truth"])  # fmt: skip
    return bool(max(abs(r - 1.0) for r in ratios) < 0.1)


def pooled_truth(held: Units, size: int = 1000) -> dict[str, Any]:
    truths: dict[str, Any] = {}
    for law in "NC":
        here = [h for u, h in held.items() if u[:3] == ("truth", law, size)]
        if len(here) < 100:
            truths[law] = {"passed": None}
            continue
        some = [u["at_truth"] for u in here if u["at_truth"]["targets"]]
        n = np.array([u["targets"] for u in some], dtype=np.float64)
        truth, area = truth_of(law, size), setup_for(law, size).geometry.area_km2()
        # pooled over catalogues, so that a great sequence counts by its events
        logs = np.array([u["total"] * u["targets"] for u in some]) + n * np.log(n) - n
        pooled = float(n.sum()) / len(here)
        gain, error = ratio_with_error(logs + n, n)
        left = logs + n - gain * n - (n - n.mean())
        error = math.sqrt(n.size * float(np.var(left, ddof=1))) / float(n.sum())
        gain -= math.log(pooled)
        off = gain - truth["total"]
        truths[law] = {
            "pooled": gain, "standard_error": error, "calculated": truth["total"],
            "mean_targets": pooled, "area_km2": area,
            "passed": bool(abs(off) <= max(3.0 * error, 0.03 * truth["total"])),
        }  # fmt: skip
    return truths | {"passed": _all([truths[k]["passed"] for k in "NC"])}


def part_b(held: Units, found: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {"B0": pooled_truth(held)}
    out["fitting_adds_less_than_a_tenth"] = stands = fitting_adds_little(found)
    useful: dict[str, dict[int, bool | None]] = {}
    for name in ESTIMATES:
        useful[name] = {}
        for size in SIZES:
            both = []
            for law in "NC":
                here = found[f"{law}-{size}"]
                if size == 10_000:
                    small = (
                        here.get("at_truth_only-total") if name == "realised" and stands else None
                    )
                else:
                    small = here.get(f"{name}-total")
                both.append(None if small is None else bool(small["useful"]))
            useful[name][size] = _all(both)
    first: dict[str, int] = {}
    for name in ESTIMATES:
        for i, size in enumerate(SIZES):
            if name not in first and all(useful[name][s] is True for s in SIZES[i : i + 2]):
                first[name] = size
    out["B1"] = {"useful": useful, "from": first, "passed": bool(first)}

    out["B2"] = spread_over_ten(found, stands is True)
    out |= stability(held)
    return out


def spread_over_ten(found: dict[str, Any], stands: bool) -> dict[str, Any]:
    """B2. At 10,000 it rests on the true parameters, if those may stand for a fit."""
    wide: dict[str, bool] = {}
    for law, size in ((law, size) for law in "NC" for size in (300, 1000, 10_000)):
        here = found[f"{law}-{size}"]
        keys = ["at_truth_only-total"] if size == 10_000 else [f"{e}-total" for e in ESTIMATES]
        if size == 10_000 and not stands:
            continue
        spreads = [here[k]["high_over_low"] for k in keys if "high_over_low" in here.get(k, {})]
        if spreads:
            wide[f"{law}-{size}"] = min(spreads) >= 10.0
    return {"over_ten": wide, "met": any(wide.values()), "decided": len(wide) == 6}


def stability(held: Units) -> dict[str, Any]:
    out: dict[str, Any] = {}
    versions = cell(held, "versions", "C", 1000)
    for mark, key in (("B3", "no_gamma"), ("B4", "version")):
        if versions is None:
            out[mark] = {"passed": None}
            continue
        moved = {
            name: [abs(estimate(u, name, model=key) / estimate(u, name) - 1.0) for u in versions]
            for name in ("realised", "calculated")
        }
        within = {name: int(np.sum(np.array(v) <= 0.10)) for name, v in moved.items()}
        out[mark] = {"moved": moved, "within_a_tenth": within, "passed": within["realised"] >= 18}
    return out


def _all(marks: Sequence[Mark]) -> Mark:
    return None if any(m is None for m in marks) else all(marks)


# ------------------------------------------------------------------------------------ Part C
def flags(rows: Sequence[dict[str, Any]], part: str = "total") -> dict[str, Any]:
    """How often the catalogue scores above all of its model's own synthetics, or below."""
    ranks = []
    for u in rows:
        own, value = u.get("own", {}), estimate(u, "realised", part)
        if part in own and math.isfinite(value):
            ranks.append((rank_among(value, own[part]), len(own[part])))
    return {
        "catalogues": len(rows), "no_diagnostic": len(rows) - len(ranks),
        "flagged": sum(r == 0 for r, _ in ranks), "lowest": sum(r == many for r, many in ranks),
    }  # fmt: skip


def part_c(held: Units) -> dict[str, Any]:
    out: dict[str, Any] = {}
    right = {(law, s): cell(held, "fit", law, s) for law in "NC" for s in (300, 1000)}
    by_cell = {f"{k[0]}-{k[1]}": flags(v) for k, v in right.items() if v is not None}
    flagged = sum(f["flagged"] for f in by_cell.values())
    whole = len(by_cell) == 4
    out["C1"] = {"by_cell": by_cell, "flagged": flagged,
                 "passed": flagged <= 16 if whole else None}  # fmt: skip
    half = cell(held, "half", "C", 1000)
    out["C2"] = {"passed": None}
    if half is not None:
        f = flags(half)
        out["C2"] = f | {"passed": f["flagged"] >= 0.8 * f["catalogues"]}

    richer: dict[str, Any] = {}
    for size in (1000, 3000):
        rows = cell(held, "fit", "H", size)
        if rows is None:
            continue
        good = [u for u in rows if u["E0"]["failure"] is None]
        gap = np.array([u["richer"]["total"] - u["E0"]["gain"]["total"] for u in good])
        plain = np.array([u["richer"]["total"] - u["at_truth"]["total"] for u in rows])
        over = np.array([estimate(u, "realised") - estimate(u, "own_synthetics") for u in rows])
        missing = int(np.sum(~np.isfinite(over)))
        over = over[np.isfinite(over)]
        delta = float(gap.mean())
        richer[str(size)] = {
            "gap": delta, "gap_error": float(gap.std(ddof=1) / math.sqrt(gap.size)),
            "gap_against_true_etas": float(plain.mean()), "richer_wins": int(np.sum(gap > 0)),
            "richer_gain": float(np.mean([u["richer"]["total"] for u in rows])),
            "realised_minus_own": float(over.mean()), "its_sd": float(over.std(ddof=1)),
            "missing": missing,
            "flags": flags(rows),
        }  # fmt: skip
    whole = len(richer) == 2
    enough = {k: r["missing"] <= 0.1 * r["flags"]["catalogues"] for k, r in richer.items()}
    found = any(r["flags"]["flagged"] >= 0.8 * r["flags"]["catalogues"] for r in richer.values())
    small = any(r["its_sd"] <= 0.5 * r["gap"] and enough[k] for k, r in richer.items())
    out["world_H"] = richer
    out["C3"] = {"passed": found if whole or found else None}
    out["C4"] = {"passed": small if whole or small else None}

    pairs: dict[str, Any] = {}
    for world, size in (("I", 1000), ("I", 3000), ("J", 1000)):
        rows = cell(held, "fit", world, size)
        if rows is None:
            continue
        sign = 1.0 if world == "I" else -1.0
        e1, e0 = ([estimate(u, "realised", model=m) for u in rows] for m in ("E1", "E0"))
        true = [sign * (u["at_truth_E1"]["total"] - u["at_truth"]["total"]) for u in rows]
        g = sign * (np.array(e1) - np.array(e0))
        pairs[f"{world}-{size}"] = {
            "right_minus_wrong": float(np.nanmean(g)), "sd": float(np.nanstd(g, ddof=1)),
            "at_true_parameters": float(np.mean(true)), "right_higher": int(np.sum(g > 0)),
            "catalogues": len(rows), "E0_flags": flags(rows) if size == 1000 else None,
        }  # fmt: skip
    ok = [p["right_higher"] >= 0.95 * p["catalogues"] for p in pairs.values()]
    out["worlds_I_J"] = pairs
    out["C5"] = {"passed": all(ok) if len(pairs) == 3 else None}
    return out


# ---------------------------------------------------------------------------------- the verdict
def verdict(a: dict[str, Any], b: dict[str, Any], c: dict[str, Any]) -> str:
    """The plan's table, read from the top. Both laws are needed, so both have to pass Part A."""
    if any(a[f"{part}-{law}"]["passed"] is not True for part in ("A1", "A2") for law in "NC"):
        return "no verdict: the two routes to the true budget were not shown to agree"
    if b["B2"]["met"]:
        return "drop: the estimates spread over a factor of ten"
    if not b["B2"]["decided"]:
        return "no verdict: the roadmap's own criterion was not tested at every size"
    if not b["B1"]["passed"]:
        return "drop: no estimate is useful at any size up to 10,000"
    if c["C3"]["passed"] and c["C4"]["passed"]:
        return "keep"
    return "ETAS's own budget can be measured; what is left beyond ETAS cannot"


def combine(work: Path) -> dict[str, Any]:
    wanted = units()
    return judged(load(work, wanted), wanted)


def judged(held: Units, wanted: Sequence[Unit]) -> dict[str, Any]:
    a, found = part_a(held, wanted), cells(held)
    b, c = part_b(held, found), part_c(held)
    laws = {}
    for name, law in LAWS.items():
        pmf = law.marks().probabilities()
        laws[name] = {"parameters": law.parameters().as_package(),
                      "branching": branching_ratio(law.parameters(), pmf, DELTA_M),
                      "background_per_day": law.background}  # fmt: skip
    return {
        "label": "SYNTHETIC", "plan": "experiments/_predictability-budget/plan.md", "seed": SEED,
        "code": code_hash(), "laws": laws, "part_a": a,
        "route2": {k: held[("route2", k, 0, 0)] for k in LAWS if ("route2", k, 0, 0) in held},
        "cells": found, "part_b": b, "part_c": c, "verdict": verdict(a, b, c),
        "kept_share_of_law_C_at_300": kept_share(
            LAWS["C"].parameters(), LAWS["C"].marks(), setup_for("C", 300).geometry
        ),
        "processor_seconds": round(sum(u["processor_seconds"] for u in held.values()), 1),
        "ceiling_seconds": CEILING_SECONDS,
        "not_run": ["{}-{}-{}-{}".format(*u) for u in wanted if u not in held],
        "per_catalogue": {
            "{}-{}-{}-{:03d}".format(*u): _short(h) for u, h in held.items()
            if u[0] in ("fit", "true", "truth", "half", "versions")
        },
        "simulated_rows": {
            "{}-{}-{}-{:03d}".format(*u): [r[:3] for r in h["rows"]] for u, h in held.items()
            if u[0] in ("A1", "A2")
        },
    }  # fmt: skip


def _short(unit: dict[str, Any]) -> dict[str, Any]:
    """What a unit found, without its climb's bookkeeping."""
    drop = {"unit", "code", "start", "largest_slope_per_target"}

    def slim(x: Any) -> Any:
        if isinstance(x, dict):
            return {k: slim(v) for k, v in x.items() if k not in drop}
        if isinstance(x, list):
            return [slim(v) for v in x]
        return float(f"{x:.9g}") if isinstance(x, float) else x

    return dict(slim(unit))


__all__ = ["combine", "verdict"]

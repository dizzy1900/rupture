"""Judge the worlds that :mod:`rupture.pipelines.eepas_null` made. SYNTHETIC only.

The marks and rules are those of ``experiments/_eepas-null/plan.md``, sections 6 to 6b::

    python -m rupture.pipelines.eepas_null_judge --work DIR --check FILE --reference FILE --out FILE

It refuses a programme that is not finished, so nobody can judge a part of it.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy import stats

from rupture.models.eepas.fit import LOWER, UPPER
from rupture.models.eepas.rates import FloatArray
from rupture.pipelines.eepas_null import (
    PUBLISHED_MAP_FIT,
    REACHES,
    SEED,
    SETTINGS,
    programme,
)

Records = list[dict[str, Any]]
Worlds = dict[tuple[str, int], Records]

PUBLISHED_FIT, PUBLISHED_TEST = 0.54, 0.81
PLAUSIBLE = ("A", "B", "C")
LEVEL, POWER = 0.025, 0.80
RESAMPLES = 2000
RIVAL = "LETAS-M"
COMPARISONS = (
    ("PPE", "SUP"), ("EEPAS", "SUP"), ("EEPAS", "PPE"), ("EEPAS-W", "PPE"), ("PPE-all", "PPE"),
    ("SMAP", "PPE"), ("LETAS", "PPE"), ("LETAS-M", "PPE"), ("LETAS", "SMAP"), ("EEPAS", "SMAP"),
    ("EEPAS-S", "SMAP"), ("EEPAS", "LETAS"), ("EEPAS", "LETAS-M"), ("EEPAS-S", "LETAS-M"),
)  # fmt: skip
SHAPE = ("a_m", "a_t", "sigma_a", "b_a", "mu")
TRUE_SD = math.log10(4.45) + 0.43 * 6.5 / 2.0


# --------------------------------------------------------------------------- small statistics
def exact_interval(hits: int, n: int) -> tuple[float, float]:
    """Clopper and Pearson, 95 %."""
    low = 0.0 if hits == 0 else float(stats.beta.ppf(0.025, hits, n - hits + 1))
    high = 1.0 if hits == n else float(stats.beta.ppf(0.975, hits + 1, n - hits))
    return low, high


def share(hits: npt.NDArray[np.bool_]) -> dict[str, float]:
    count, n = int(np.count_nonzero(hits)), int(hits.size)
    low, high = exact_interval(count, n)
    return {"hits": count, "worlds": n, "share": count / n, "low": low, "high": high}


def critical_value(values: FloatArray, level: float = LEVEL) -> float:
    """The order statistic whose exceedance rate in a new draw is at most ``level``."""
    k = math.ceil((1.0 - level) * (values.size + 1)) - 1
    return float(np.sort(values)[k]) if k < values.size else math.inf


def summary(values: FloatArray) -> dict[str, float]:
    low, middle, high = np.percentile(values, [2.5, 50.0, 97.5])
    return {
        "mean": float(values.mean()),
        "se": float(values.std(ddof=1) / math.sqrt(values.size)),
        "p2.5": float(low),
        "median": float(middle),
        "p97.5": float(high),
    }


# --------------------------------------------------------------------------- reading
def load(work: Path, settings: dict[str, Any]) -> tuple[Worlds, dict[str, Any]]:
    out: Worlds = {}
    stamps = []
    for name, geography, first, number in programme(settings["counts"]):
        path = work / f"{name}-{geography}-{first:04d}.json"
        if not path.exists():
            msg = f"{path} is missing: the programme is not finished"
            raise FileNotFoundError(msg)
        batch = json.loads(path.read_text())
        if len(batch["worlds"]) != number:
            msg = f"{path} holds {len(batch['worlds'])} worlds, not {number}"
            raise ValueError(msg)
        stamps.append(batch["stamp"])
        out.setdefault((name, geography), []).extend(batch["worlds"])
    if any(s != stamps[0] for s in stamps):
        msg = "the batches were not all made by one code and one set of settings"
        raise ValueError(msg)
    return out, stamps[0]


def gain(records: Records, of: str, over: str, window: str) -> FloatArray:
    """Nats a target, by world; worlds without the model or without a target are left out."""
    size = "n_fit" if window == "fit" else "n_test"
    return np.asarray(
        [
            (r[window][of] - r[window][over]) / r[size]
            for r in records
            if of in r[window] and r[size]
        ]
    )


def reach(records: Records, of: str, over: str, n: int) -> FloatArray:
    """Total log ratio up to the n-th target; minus infinity where a world has fewer."""
    key = str(n)
    return np.asarray(
        [r["reach"][key][of] - r["reach"][key][over] if key in r["reach"] else -math.inf
         for r in records]
    )  # fmt: skip


# --------------------------------------------------------------------------- the false gain
def reaching(records: Records, of: str = "EEPAS") -> dict[str, dict[str, float]]:
    in_fit, in_test = (gain(records, of, "PPE", w) for w in ("fit", "test"))
    return {
        "fit": share(in_fit >= PUBLISHED_FIT),
        "test": share(in_test >= PUBLISHED_TEST),
        "both": share((in_fit >= PUBLISHED_FIT) & (in_test >= PUBLISHED_TEST)),
    }


def describe(records: Records) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for of, over in COMPARISONS:
        if of in records[0]["fit"]:
            out[f"{of} over {over}"] = {
                w: summary(gain(records, of, over, w)) for w in ("fit", "test")
            }
    out["reaching"] = reaching(records)
    light = [r for r in records if "EEPAS-W" in r["fit"]]
    if light:
        out["reaching, EEPAS-W"] = reaching(light, "EEPAS-W")
        out["EEPAS over PPE, the same worlds as EEPAS-W"] = {
            w: summary(gain(light, "EEPAS", "PPE", w)) for w in ("fit", "test")
        }
    without = [
        (r["test"]["EEPAS"] - r["test"]["PPE"] - r["worst_target_over_ppe"]["EEPAS"]) / r["n_test"]
        for r in records
    ]
    out["EEPAS over PPE, test, without each world's worst target"] = summary(np.asarray(without))
    low, high = np.asarray(LOWER), np.asarray(UPPER)
    x = np.asarray([[r["parameters"]["EEPAS"][k] for k in SHAPE] for r in records])
    edge = 0.01 * (high - low)
    out["share of EEPAS fits at a limit"] = {
        k: [float((x[:, i] < low[i] + edge[i]).mean()), float((x[:, i] > high[i] - edge[i]).mean())]
        for i, k in enumerate(SHAPE)
    }
    out["EEPAS parameters"] = recovered(records)
    out["unconverged"] = {
        k: sum(not r["converged"].get(k, True) for r in records)
        for k in ("ppe", "ppe_all", "static", "etas", "eepas", "eepas_static", "eepas_weighted")
    }
    out["targets in the test years"] = float(np.mean([r["n_test"] for r in records]))
    out["expected in the test years"] = {
        k: float(np.mean([r["expected"][k] for r in records if k in r["expected"]]))
        for k in records[0]["expected"]
    }
    return out


def clustering_part(good: Worlds) -> dict[str, Any]:
    """Mean gain of EEPAS over PPE under each law, less the mean where nothing is triggered."""
    out: dict[str, Any] = {}
    for (law, geography), records in good.items():
        if law not in (*PLAUSIBLE, "D"):
            continue
        row = {}
        for w in ("fit", "test"):
            a, b = (gain(x, "EEPAS", "PPE", w) for x in (records, good["P", geography]))
            error = math.sqrt(a.var(ddof=1) / a.size + b.var(ddof=1) / b.size)
            row[w] = {"difference": float(a.mean() - b.mean()), "se": error}
        out[f"{law}-{geography}"] = row
    return out


def verdict_false_gain(cells: list[dict[str, float]]) -> str:
    """The rule for F. A cell is a plausible law at an admissible geography."""
    if not cells:
        return "undecided: no geography is admissible"
    reached = [c for c in cells if c["both_low"] > LEVEL]
    if any(c["weighted_low"] > LEVEL and c["p2.5"] <= PUBLISHED_FIT <= c["p97.5"] for c in reached):
        return "ordinary worlds can produce it"
    if reached and all(c["p2.5"] > PUBLISHED_FIT for c in cells):
        return "these worlds give EEPAS more than was published"
    if all(c["both_high"] < 0.05 for c in cells):
        return "they do not explain it"
    return "undecided"


def false_gain_cells(good: Worlds, admissible: list[int]) -> dict[str, dict[str, float]]:
    out = {}
    for (law, geography), records in good.items():
        if law not in PLAUSIBLE or geography not in admissible:
            continue
        both = reaching(records)["both"]
        weighted = reaching([r for r in records if "EEPAS-W" in r["fit"]], "EEPAS-W")["both"]
        spread = summary(gain(records, "EEPAS", "PPE", "fit"))
        out[f"{law}-{geography}"] = {
            "both_low": both["low"],
            "both_high": both["high"],
            "weighted_low": weighted["low"],
            "p2.5": spread["p2.5"],
            "p97.5": spread["p97.5"],
        }
    return out


# --------------------------------------------------------------------------- the power
def power_of(
    nulls: list[FloatArray], truth: FloatArray, rng: np.random.Generator
) -> dict[str, Any]:
    """Share of ``truth`` above the largest critical value, with a joint resampling interval."""
    cut = max(critical_value(v) for v in nulls)
    drawn = np.empty(RESAMPLES)
    for k in range(RESAMPLES):
        again = max(critical_value(rng.choice(v, v.size)) for v in nulls)
        drawn[k] = np.mean(rng.choice(truth, truth.size) > again)
    low, high = np.percentile(drawn, [2.5, 97.5])
    return {
        "critical": cut,
        "power": float(np.mean(truth > cut)),
        "low": float(low),
        "high": float(high),
    }


def power(good: Worlds) -> dict[str, Any]:
    out: dict[str, Any] = {}
    rng = np.random.default_rng(np.random.SeedSequence([SEED, 500]))
    for of, over in (("EEPAS", RIVAL), ("EEPAS-S", RIVAL), ("EEPAS", "LETAS")):
        for n in REACHES:
            block: dict[str, Any] = {}
            for geography in sorted({g for _, g in good}):
                laws = PLAUSIBLE if geography == 0 else ("C",)
                nulls = [reach(good[law, geography], of, over, n) for law in laws]
                truth = reach(good["H1", geography], of, over, n)
                row = power_of(nulls, truth, rng)
                row["above, by world"] = {}
                for (law, g), records in good.items():
                    if g != geography:
                        continue
                    values = reach(records, of, over, n)
                    ended = values[np.isfinite(values)]
                    row["above, by world"][law] = {
                        **share(values > row["critical"]),
                        "too few targets": int(values.size - ended.size),
                        "total": summary(ended),
                    }
                block[str(geography)] = row
            out[f"{of} over {over}, {n} targets"] = block
    return out


def verdict_power(row: dict[str, Any]) -> str:
    if row["low"] > POWER:
        return "could settle it"
    return "could not settle it" if row["high"] < POWER else "undecided"


# --------------------------------------------------------------------------- the marks
def recovered(records: Records) -> dict[str, dict[str, float]]:
    rows = [r["parameters"]["EEPAS"] for r in records]
    columns = {k: np.asarray([r[k] for r in rows]) for k in SHAPE}
    columns["log10_sd_at_6.5"] = np.log10(columns["sigma_a"]) + columns["b_a"] * 3.25
    return {k: summary(v) for k, v in columns.items()}


def marks(
    every: Worlds, good: Worlds, check: dict[str, Any], reference: dict[str, Any]
) -> dict[str, Any]:
    smallest = min(
        row[k]
        for rows in check.values()
        for row in rows
        for k in ("p_count", "p_delay", "p_distance")
    )
    yearly = {
        law: [
            float(np.mean([r[k] for r in every[law, 0]]))
            for k in ("targets_a_year", "inputs_a_year")
        ]
        for law in "PABCD"
    }
    inputs = 4.0 * 10.0 ** (0.93 * 1.5)
    seen = sum(r["drawn"] for r in every["E1", 0])
    expected = sum(r["drawn_expected"] for r in every["E1", 0])
    z = (seen - expected) / math.sqrt(expected)
    truth = np.asarray([r["over_truth"] for r in good["E1", 0]])
    found = recovered(good["E1", 0])
    maps = {
        str(g): summary(gain(records, "PPE", "SUP", "fit"))["mean"]
        for (law, g), records in good.items()
        if law == "C"
    }
    limits = {"a_m": (1.45, 0.10), "a_t": (1.20, 0.15), "mu": (0.26, 0.10)}
    limits["log10_sd_at_6.5"] = (TRUE_SD, 0.10)
    return {
        "K1": {"worst": reference["worst"], "passed": reference["worst"] <= 1e-8},
        "K2": {"smallest_p": smallest, "passed": smallest >= 1e-4},
        "K3": {
            "targets and inputs a year": yearly,
            "passed": all(
                abs(a / 4.0 - 1.0) <= 0.05 and abs(b / inputs - 1.0) <= 0.05
                for a, b in yearly.values()
            ),
        },
        "K4": {"drawn": seen, "expected": expected, "z": z, "passed": abs(z) < 4.0},
        "K5": {
            "share_not_below_truth": float((truth >= -0.05).mean()),
            "worst": float(truth.min()),
            "passed": bool((truth >= -0.05).mean() >= 0.98),
        },
        "K6": {
            "ppe_over_sup_fit": maps,
            "admissible": [int(g) for g, v in maps.items() if abs(v - PUBLISHED_MAP_FIT) <= 0.25],
            "passed": abs(maps["0"] - PUBLISHED_MAP_FIT) <= 0.25,
        },
        "R": {
            "estimates": found,
            "truth": {k: v[0] for k, v in limits.items()},
            "passed": all(
                abs(found[k]["median"] - value) <= width for k, (value, width) in limits.items()
            ),
        },
    }


def judge(
    work: Path, settings: dict[str, Any], check: dict[str, Any], reference: dict[str, Any]
) -> dict[str, Any]:
    every, stamp = load(work, settings)
    good = {k: [r for r in v if "failed" not in r] for k, v in every.items()}
    result: dict[str, Any] = {
        "synthetic": True,
        "plan": "experiments/_eepas-null/plan.md",
        "stamp": stamp,
        "settings": settings,
        "worlds": {f"{k[0]}-{k[1]}": len(v) for k, v in every.items()},
        "failed": {
            f"{k[0]}-{k[1]}": [r["failed"] for r in v if "failed" in r]
            for k, v in every.items()
            if any("failed" in r for r in v)
        },
        "processor_hours": sum(r["seconds"] for v in every.values() for r in v) / 3600.0,
        "gains": {f"{k[0]}-{k[1]}": describe(v) for k, v in good.items()},
        "clustering_part": clustering_part(good),
        "power": power(good),
        "marks": marks(every, good, check, reference),
    }
    cells = false_gain_cells(good, result["marks"]["K6"]["admissible"])
    result["false_gain_cells"] = cells
    broken = [k for k, v in result["marks"].items() if k.startswith("K") and not v["passed"]]
    verdicts = {"F": verdict_false_gain(list(cells.values()))}
    for name, block in result["power"].items():
        if RIVAL in name:
            word = verdict_power(block["0"])
            verdicts[f"W: {name}"] = (
                word if result["marks"]["R"]["passed"] else f"{word} (unreliable: R failed)"
            )
    result["by rule, before the marks are applied"] = verdicts
    result["verdicts"] = (
        {k: f"withheld: {', '.join(broken)} failed" for k in verdicts} if broken else verdicts
    )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("--work", "--check", "--reference", "--out"):
        parser.add_argument(name, type=Path, required=True)
    parser.add_argument("--settings", type=Path, default=SETTINGS)
    args = parser.parse_args(argv)
    settings, check, reference = (
        json.loads(p.read_text()) for p in (args.settings, args.check, args.reference)
    )
    result = judge(args.work, settings, check, reference)
    args.out.write_text(json.dumps(result, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

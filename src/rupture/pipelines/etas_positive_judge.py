"""The marks and verdicts of the ``etas_positive`` check, by its plan's amendment. **SYNTHETIC.**

::

    python -m rupture.pipelines.etas_positive_judge --work DIR --out FILE

It draws and fits nothing. It is apart from :mod:`rupture.pipelines.etas_positive` so that a repair
here does not make the finished catalogues unreadable. A part with too little to go on is null and
"not judged", and no mark is passed by what was not judged.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from rupture.pipelines.etas_positive import CATALOGUES, SEED, TWICE, code, queue, read

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]
Unit = Mapping[str, Any]
Units = Sequence[Unit]

# Declared in the plan and its amendment. Do not edit after a run.
RESAMPLES = 10_000
SAME_MAXIMUM, AGREE, FAILED = 0.01, 0.90, 0.05
RECOVERED, RELEVANT, COUNT_Z, SLOPE_Z = 0.10, 0.02, 3.0, 4.0
JUDGED = ("ln_mu", "alpha", "ln_n100")
WORLDS, WHOLE = ("A", "P", "B"), ("A0", "B0")
READINGS = ("P1", "P2")
NOT_JUDGED = "not judged"
QUESTIONS = (
    *((p, x) for p in READINGS for x in ("N", "E0", "E1", "E1 low", "E1 high")),
    ("P2", "P1"),
    ("P1w", "E1"),
    ("P1w low", "E1 low"),
    ("P1w low", "P1"),
    ("E1", "E0"),
    ("E1 low", "E1"),
    ("E1 high", "E1"),
)


# --------------------------------------------------------------------------- arithmetic
def _picks(size: int) -> IntArray:
    return np.random.default_rng(SEED).integers(0, size, size=(RESAMPLES, size))


def _interval(draws: FloatArray) -> list[float]:
    return [float(v) for v in np.percentile(draws, [2.5, 97.5])]


def errors(units: Units, name: str, key: str) -> FloatArray:
    """One error per catalogue; NaN where the fit failed or was not made."""
    return np.array(
        [u["fits"].get(name, {}).get("error", {}).get(key, math.nan) for u in units],
        dtype=np.float64,
    )


def in_errors(values: FloatArray) -> dict[str, float | None]:
    """A mean, its standard error, and one over the other; null where there is no spread."""
    d = values[np.isfinite(values)]
    if d.size < 2 or not (error := float(d.std(ddof=1) / math.sqrt(d.size))) > 0.0:
        return {"mean": float(d.mean()) if d.size else None, "standard_error": None, "z": None}
    return {"mean": float(d.mean()), "standard_error": error, "z": float(d.mean() / error)}


def within(z: float | None, limit: float) -> bool:
    return z is not None and abs(z) < limit


def bias(e: FloatArray) -> dict[str, Any]:
    """Mark B, and what is described beside it."""
    e = e[np.isfinite(e)]
    if e.size < 2:
        return {"catalogues": int(e.size), "verdict": NOT_JUDGED}
    low, high = _interval(e[_picks(e.size)].mean(axis=1))
    inside = low >= -RECOVERED and high <= RECOVERED
    outside = low > RECOVERED or high < -RECOVERED
    return {
        "mean": float(e.mean()),
        "interval_95": [low, high],
        "standard_deviation": float(e.std(ddof=1)),
        "root_mean_square": float(np.sqrt(np.mean(e**2))),
        "median": float(np.median(e)),
        "catalogues": int(e.size),
        "verdict": "recovered" if inside else "biased" if outside else "open",
    }


def against(units: Units, mine: str, rival: str) -> dict[str, Any]:
    """Mark Q: the difference in the size of the mean error, parameter by parameter."""
    out: dict[str, Any] = {}
    better = worse = 0
    for key in JUDGED:
        a, b = errors(units, mine, key), errors(units, rival, key)
        both = np.isfinite(a) & np.isfinite(b)
        a, b = a[both], b[both]
        if a.size < 2:
            return {"verdict": NOT_JUDGED}
        picks = _picks(a.size)
        draws = np.abs(a[picks].mean(axis=1)) - np.abs(b[picks].mean(axis=1))
        low, high = _interval(draws)
        better, worse = better + (high < 0.0), worse + (low > 0.0)
        out[key] = {
            "difference": float(abs(a.mean()) - abs(b.mean())),
            "interval_95": [low, high],
        }
    verdict = "mixed or open"
    if better >= 2 and not worse:
        verdict = "less biased"
    elif worse >= 2 and not better:
        verdict = "more biased"
    return out | {"verdict": verdict}


def gain(units: Units, mine: str, rival: str, domain: str = "curve") -> dict[str, Any]:
    """Mark G: nats an event on the later span, a ratio of sums over catalogues."""
    here = [u["later"][domain] for u in units]
    here = [h for h in here if mine in h and rival in h]
    if len(here) < 2:
        return {"of": len(here), "verdict": NOT_JUDGED}
    top = np.array([h[mine]["score"] - h[rival]["score"] for h in here])
    n = np.array([h["n"] for h in here], dtype=np.float64)
    picks = _picks(n.size)
    low, high = _interval(top[picks].sum(axis=1) / n[picks].sum(axis=1))
    beyond = low > RELEVANT or high < -RELEVANT
    inside = low > -RELEVANT and high < RELEVANT
    return {
        "nats_per_event": float(top.sum() / n.sum()),
        "interval_95": [low, high],
        "above_zero": int(np.sum(top > 0.0)),
        "of": int(n.size),
        "verdict": "better" if low > 0.0 else "worse" if high < 0.0 else "not resolved",
        "matters": "yes" if beyond else "no" if inside else "open",
    }


# --------------------------------------------------------------------------- one world
def of_world(units: Units) -> dict[str, Any]:
    names = tuple(units[0]["fits"])  # catalogue 0 has the most
    keys = (*JUDGED, "ln_c", "p")
    asked = [(a, b) for a, b in QUESTIONS if a in names and b in names]
    counted = tuple(k for k in units[0]["missing"] if k != "beta")
    out: dict[str, Any] = {
        "catalogues": len(units),
        "counts": {k: sum(u["missing"][k] for u in units) for k in counted},
        "beta_from_excess": in_errors(np.array([u["missing"]["beta"] for u in units])),
        "effective_targets": {
            n: float(np.mean([u["at_the_truth"][n]["effective_targets"] for u in units]))
            for n in READINGS
        },
        "errors": {n: {k: bias(errors(units, n, k)) for k in keys} for n in names},
        "seconds": {n: _mean(units, n, "processor_seconds") for n in names},
        "passes": {n: _mean(units, n, "evaluations") for n in names},
        "on_a_bound": {
            n: sum(bool(u["fits"][n]["on_the_box"]) for u in units if n in u["fits"]) for n in names
        },
        "less_biased": {f"{a} against {b}": against(units, a, b) for a, b in asked},
        "gain": {
            domain: {f"{a} over {b}": gain(units, a, b, domain) for a, b in asked}
            for domain in ("curve", "positive")
        },
    }
    if "truth" in units[0]["later"]["curve"]:
        out["loss_to_the_truth"] = {n: gain(units, n, "truth") for n in names if n != "P1 true"}
    return out


def _mean(units: Units, name: str, key: str) -> float:
    return float(np.mean([u["fits"][name][key] for u in units if name in u["fits"]]))


# --------------------------------------------------------------------------- the marks
def at_the_truth(units: Units, reading: str) -> dict[str, Any]:
    """The slopes and the count at the true parameters, in standard errors."""
    at = [u["at_the_truth"][reading] for u in units]
    if len(at) < 2:
        return {"verdict": NOT_JUDGED, "slopes_pass": False, "count_passes": False}
    observed = np.array([a["observed"] for a in at], dtype=np.float64)
    expected = np.array([a["expected"] for a in at])
    ratio = float(expected.sum() / observed.sum())
    error = float((expected - ratio * observed).std(ddof=1) / observed.mean() / math.sqrt(len(at)))
    count_z = (ratio - 1.0) / error if error > 0.0 else None
    slopes = [in_errors(column)["z"] for column in np.array([a["slopes"] for a in at]).T]
    return {
        "expected_over_observed": ratio,
        "count_z": count_z,
        "slopes_z": slopes,
        "slopes_pass": all(within(z, SLOPE_Z) for z in slopes),
        "count_passes": within(count_z, COUNT_Z),
    }


def marks(units: Mapping[str, Units]) -> dict[str, Any]:
    """V1, V2, V3 and V5. V4 is a test."""
    lost = {
        w: sum(
            u["missing"][k]
            for u in units[w]
            for k in ("missed_above_the_last", "missed_equal_to_the_last")
        )
        for w in WORLDS
    }
    v2 = {w: {r: at_the_truth(units[w], r) for r in READINGS} for w in WORLDS}
    v3 = {w: {r: at_the_truth(units[w], r) for r in READINGS} for w in WHOLE}
    every = [u for us in units.values() for u in us]
    fits = [f for u in every for f in (*u["fits"].values(), *u.get("second", {}).values())]
    failed = sum(f["failure"] is not None for f in fits)
    twice = [(u["fits"][n], u["second"][n]) for u in every if "second" in u for n in TWICE]
    agree = sum(
        a["failure"] is None
        and b["failure"] is None
        and abs(a["score"] - b["score"]) <= SAME_MAXIMUM
        for a, b in twice
    )
    return {
        "V1": {
            "missing": lost,
            "passed": all(units[w] for w in WORLDS) and not any(lost.values()),
        },
        "V2": v2
        | {
            "passed": all(
                v2[w]["P1"]["count_passes"] and v2[w][r]["slopes_pass"]
                for w in WORLDS
                for r in READINGS
            )
        },
        "V3": v3 | {"passed": all(v3[w][r]["slopes_pass"] for w in WHOLE for r in READINGS)},
        "V5": {
            "failed": failed,
            "fits": len(fits),
            "agree": agree,
            "begun_twice": len(twice),
            "passed": bool(fits and twice)
            and failed <= FAILED * len(fits)
            and agree >= AGREE * len(twice),
        },
    }


def moved_by_place(units: Mapping[str, Units]) -> dict[str, Any]:
    """The change of each error from A to S, on the same catalogues."""
    local = units["S"]
    same = [u for u in units["A"] if u["index"] in {v["index"] for v in local}]
    if len(same) != len(local) or len(local) < 2:
        return {"verdict": NOT_JUDGED}
    out: dict[str, Any] = {}
    for name in ("E1", *READINGS):
        change = {k: in_errors(errors(local, name, k) - errors(same, name, k)) for k in JUDGED}
        judged = [c["z"] for c in change.values()]
        harmed = any(z is not None and abs(z) >= COUNT_Z for z in judged)
        out[name] = change | {"verdict": "moved" if harmed else "not shown to move"}
    return out


# --------------------------------------------------------------------------- the outcome
def outcome(worlds: Mapping[str, Any], sound: Mapping[str, Any]) -> dict[str, str]:
    """The amendment's two tables. No verdict if V1 or V2 failed or a world is empty."""
    names = (*READINGS, "P1w low against E1 low")
    if not (sound["V1"]["passed"] and sound["V2"]["passed"]):
        return dict.fromkeys(names, "no verdict: V1 or V2 did not pass")
    if any(worlds[w] is None for w in WORLDS):
        return dict.fromkeys(names, NOT_JUDGED)

    def verdicts(mine: str, rival: str) -> list[str]:
        return [worlds[w]["less_biased"][f"{mine} against {rival}"]["verdict"] for w in WORLDS]

    def helps(mine: str, rival: str) -> bool:
        found = verdicts(mine, rival)
        return found.count("less biased") >= 2 and "more biased" not in found

    out = {}
    for mine in READINGS:
        recovered = all(
            worlds[w]["errors"][mine][k]["verdict"] == "recovered" for w in WORLDS for k in JUDGED
        )
        gains = [worlds[w]["gain"]["curve"][f"{mine} over E1"] for w in WORLDS]
        no_loss = all(g.get("interval_95", [-math.inf])[0] > -RELEVANT for g in gains)
        if recovered and no_loss and "more biased" not in verdicts(mine, "E1"):
            out[mine] = "could replace E1"
        elif helps(mine, "E1 low"):
            out[mine] = "could stand beside E1"
        else:
            out[mine] = "dropped in favour of E1"
    carried = helps("P1w low", "E1 low")
    out[names[-1]] = "worth a check of its own" if carried else "not shown to help"
    return out


def combine(work: Path) -> dict[str, Any]:
    """The evidence: verdicts, what was not run, and each catalogue's own numbers for a recount."""
    units: dict[str, list[dict[str, Any]]] = {w: [] for w in CATALOGUES}
    not_run = []
    for world, index in queue():
        path = work / f"{world}-{index:03d}.json"
        if path.exists():
            units[world].append(read(path) | {"index": index})
        else:
            not_run.append(path.stem)
    worlds = {w: of_world(us) if us else None for w, us in units.items()}
    sound = marks(units)
    hours = sum(u["processor_seconds"] for us in units.values() for u in us) / 3600.0
    kept = ("x", "score", "failure", "on_the_box", "error")
    return {
        "label": "SYNTHETIC",
        "what": "ADR-0107: a positive fit, by this project's own reading, against E0 and E1",
        "code": code(),
        "processor_hours": round(hours, 2),
        "not_run": not_run,
        "marks": sound,
        "outcome": outcome(worlds, sound),
        "detection_by_place": moved_by_place(units),
        "worlds": worlds,
        "catalogues": {
            w: [
                {k: u[k] for k in ("index", "missing", "later", "at_the_truth")}
                | {
                    part: {n: {k: f[k] for k in kept if k in f} for n, f in u[part].items()}
                    for part in ("fits", "second")
                    if part in u
                }
                for u in us
            ]
            for w, us in units.items()
        },
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    given = parser.parse_args(argv)
    text = json.dumps(combine(given.work), indent=1, allow_nan=False) + "\n"
    given.out.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

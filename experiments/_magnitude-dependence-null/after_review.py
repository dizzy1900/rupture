"""After the review, not judged and not in the plan: how firm are the page's main counts?

SYNTHETIC. Reads the committed per-catalogue figures only; draws no catalogue and fits nothing
to one. Three reviewers asked for what this prints:

- which drawn catalogues stand behind the pooled counts (worlds of one process are the same
  draws seen differently, so a pooled count is not that many independent catalogues);
- how far the "found" shares of the planted worlds move when the matched null's 95th
  percentile, itself an estimate from 256 catalogues, is resampled;
- how far the extrapolated numbers of scored earthquakes move when the catalogues of both
  worlds are resampled.

Run from the repository root:
``python experiments/_magnitude-dependence-null/after_review.py``
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any

import numpy as np

from rupture.pipelines.magnitude_dependence_null_judge import Design, fewest_events, fit_variance

ROOT = Path(__file__).resolve().parents[2]
HELD = ROOT / "docs" / "evidence" / "magnitude_dependence_null_catalogues.json.gz"
OUT = Path(__file__).with_name("after_review.json")
GAIN = "F.{cut}.free.G_SM"
QUARTERS = 16
DRAWS = 2000
SEED = [20270101, 115, 9]
SAME_DRAWS = {"A": ["A1", "A2", "A3", "A6"], "R": ["R1", "R2a", "R2b"]}
PAIRS = {"PA39": "A1", "PR39": "R1", "PR39a": "R2a", "PR39b": "R2b"}
PUBLISHED = {"C0": 24.84, "C1": 16.00, "C2": 14.87}


def column(world: dict[str, Any], name: str) -> np.ndarray:
    return np.array([np.nan if x is None else x for x in world[name]], dtype=float)


def reaching(worlds: dict[str, Any]) -> dict[str, Any]:
    """The indices of the catalogues at or above each published figure, and the distinct draws."""
    out: dict[str, Any] = {}
    for cut, figure in PUBLISHED.items():
        by_world = {}
        for name in ("A1", "A2", "A3", "A4", "A6", "A7", "R1", "R2a", "R2b", "R5"):
            gain = column(worlds[name], GAIN.format(cut=cut))
            index = np.array(worlds[name]["index"])
            by_world[name] = sorted(int(i) for i in index[gain >= figure])
        same = sorted(set().union(*(by_world[name] for name in SAME_DRAWS["R"])))
        out[cut] = {
            "figure": figure,
            "indices": by_world,
            "distinct draws of the R process (R1, R2a, R2b)": len(same),
            "catalogues of R5": len(by_world["R5"]),
        }
    return out


def found(worlds: dict[str, Any], rng: np.random.Generator) -> dict[str, Any]:
    """The share above the matched null's 95th percentile, both samples resampled."""
    out: dict[str, Any] = {}
    for cut in ("C0", "C1"):
        out[cut] = {}
        for planted, null in PAIRS.items():
            a = column(worlds[planted], GAIN.format(cut=cut))
            b = column(worlds[null], GAIN.format(cut=cut))
            count = int((a > np.percentile(b, 95)).sum())
            shares = np.empty(DRAWS)
            for k in range(DRAWS):
                limit = np.percentile(rng.choice(b, b.size), 95)
                shares[k] = (rng.choice(a, a.size) > limit).mean()
            low, high = np.percentile(shares, [5, 95])
            out[cut][planted] = {
                "matched null": null,
                "found": count,
                "of": int(a.size),
                "share, 5th to 95th percentile of the resampling": [float(low), float(high)],
            }
    return out


def design(world: dict[str, Any], rows: np.ndarray, *, grows: bool) -> Design:
    start = "F.C0.free."
    n, g = (
        np.cumsum([column(world, f"{start}quarter{q}.{key}")[rows] for q in range(QUARTERS)], 0)
        for key in ("N", "G_SM")
    )
    a, b = fit_variance(n.mean(axis=1), g.var(axis=1, ddof=1))
    mean = float(column(world, start + "G_SM")[rows].mean())
    size = float(column(world, start + "N")[rows].mean())
    return Design(mean, size, a, b, grows=grows)


def events(worlds: dict[str, Any], rng: np.random.Generator) -> dict[str, Any]:
    """The extrapolated scored earthquakes for 80 % power, both samples resampled."""
    out: dict[str, Any] = {}
    for planted, null in PAIRS.items():
        a, b = worlds[planted], worlds[null]
        na, nb = len(a["index"]), len(b["index"])
        whole = fewest_events(
            design(a, np.arange(na), grows=True), design(b, np.arange(nb), grows=False)
        )
        draws = []
        for _ in range(DRAWS // 4):
            one = fewest_events(
                design(a, rng.integers(0, na, na), grows=True),
                design(b, rng.integers(0, nb, nb), grows=False),
                most=10**9,
            )
            draws.append(np.inf if one is None else one)
        low, high = np.percentile(draws, [5, 95])
        out[planted] = {
            "matched null": null,
            "events": whole,
            "5th to 95th percentile of the resampling": [
                None if not np.isfinite(low) else round(float(low)),
                None if not np.isfinite(high) else round(float(high)),
            ],
        }
    return out


def main() -> None:
    with gzip.open(HELD, "rt", encoding="utf-8") as handle:
        worlds = json.load(handle)["worlds"]
    rng = np.random.default_rng(SEED)
    result = {
        "synthetic": True,
        "what": "after the review, not judged, not in the plan: from the per-catalogue figures",
        "resampling": {"draws": DRAWS, "seed": SEED, "of": "whole catalogues, with replacement"},
        "same draws": SAME_DRAWS,
        "reaching a published figure": reaching(worlds),
        "found above the matched null": found(worlds, rng),
        "events for 80 % power, no cut": events(worlds, rng),
    }
    OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

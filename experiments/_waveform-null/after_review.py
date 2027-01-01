"""SYNTHETIC, unjudged, post hoc: figures asked for by the review of the result.

    python experiments/_waveform-null/after_review.py OUT.json

Run from the repository's root. Nothing here was planned; it enters no mark and no verdict.

1. The main stand-in Qs with other noise floors, on fresh cases (batches from 1,100 on, which the
   plan keeps for checks), beside the counts n2 and n3 on the same cases. All five worlds, at the
   largest scatter only. GB, GC and CR78 were added after a second reviewer ran them.
2. From the committed table of cases: what the stand-in with one noise level for every station
   (Qs_abs) and the first earthquake's magnitude alone do when the others are all of magnitude 6.5
   or more; and how many early events a typical other has in each world.
3. The power of 8 and 20 new cases when the count's hit share is taken at its largest simulated
   value, or at its middle value over worlds, and not at the upper limit the plan fixed; and the
   real size of that test.
4. Which number of hits in 8 excludes a hit share of 10 in 11.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
from scipy import stats

from rupture.pipelines import waveform_null as wn
from rupture.pipelines import waveform_null_judge as judge

ROOT = Path(__file__).resolve().parents[2]
FLOORS = (5.5, 5.0, 4.5, 4.0, 3.5, 3.0)
P57, P64 = judge.SPLITS["p57"], judge.SPLITS["p64"]


def floors(name: str, batches: int, others_a_batch: int) -> dict[str, Any]:
    """Qs at six floors, and two counts, on the foreshock cases and some others of fresh batches."""
    cell = next(c for c in wn.CELLS if c.name == name)
    rows: list[list[float]] = []
    for batch in range(1100, 1100 + batches):
        made = wn.first_stage(cell, batch)
        label = made["label"]
        todo = [*np.flatnonzero(label == 1), *np.flatnonzero(label == 0)[:others_a_batch]]
        for i in todo:
            (t, mag, _), m1 = wn.case_events(made, i), float(made["m1"][i])
            small = wn.Small.of(cell.world, m1, float(made["w"][i]), t, mag)
            ts, ms, lower = small.both(wn.small_generator(cell, batch, i))
            early = t <= wn.END
            when, a = np.concatenate([t[early], ts]), np.concatenate([mag[early], ms]) - m1
            best = wn._largest_by_second(when, a)
            for t_low, m_low in lower:
                wn._largest_by_second(t_low, m_low - m1, best)
            second = np.ceil(when).astype(np.int64)
            wide = wn.later_envelope(best, 25.0)
            row = [float(label[i]), *(float(v) for v in wn.counts_of(when, a).values())]
            for floor in FLOORS:
                level, peaks = wn.plateau_and_peaks(wide, 25.0, floor, second, a)
                row += [wn.quotient(level, peaks), float(level <= 1e-12)]
            rows.append(row)
    table = np.array(rows)
    f, o = table[table[:, 0] == 1], table[table[:, 0] == 0]
    out: dict[str, Any] = {"foreshock_cases": len(f), "others": len(o)}
    for j, count in enumerate(("n2", "n3", "nrec"), start=1):
        out[count] = {
            "p57": judge.p_split(f[:, j], o[:, j]),
            "p64": judge.p_split(f[:, j], o[:, j], P64),
        }
    for k, floor in enumerate(FLOORS):
        j = 4 + 2 * k
        out[f"Qs, floor {floor}"] = {
            "p57": judge.p_split(f[:, j], o[:, j]),
            "p64": judge.p_split(f[:, j], o[:, j], P64),
            "share of cases whose plateau is the floor": float(table[:, j + 1].mean()),
            "rank correlation with n2": float(stats.spearmanr(table[:, j], table[:, 1]).statistic),
            "powers of ten spanned by the values above zero": _span(table[:, j]),
        }
    return out


def _span(values: Any) -> float:
    above = values[values > 0]
    return float(np.log10(above.max() / above.min()))


def from_the_cases() -> dict[str, Any]:
    with np.load(ROOT / "experiments/_waveform-null/cases.npz") as file:
        cases = {k: file[k] for k in file.files}
    out: dict[str, Any] = {}
    for cell in wn.CELLS:
        here = cases["cell"] == cell.number
        f = here & (cases["label"] == 1) & cases["has_index"]
        o = here & (cases["label"] == 0) & cases["has_index"]
        large = o & (cases["m1"] >= 6.45)
        row: dict[str, Any] = {
            "median n3 of the others": float(np.median(cases["n3"][o])),
            "share of foreshock cases below 6.5": float(np.mean(cases["m1"][f] < 6.45)),
        }
        for index in ("Qs_abs", "negM1"):
            row[f"{index}, others of 6.5 or more"] = {
                "p57": judge.p_split(cases[index][f], cases[index][large]),
                "p64": judge.p_split(cases[index][f], cases[index][large], P64),
            }
        out[cell.name] = row
    return out


def powers() -> dict[str, Any]:
    held = json.loads((ROOT / "docs/evidence/waveform_null.json").read_text(encoding="utf-8"))
    flat = held["flat"]
    out: dict[str, Any] = {}
    for scatter, worlds in (("0", 5), ("35", 5), ("50", 2), ("71", 5)):
        names = [c.name for c in wn.CELLS if c.s100 == int(scatter)]
        assert len(names) == worlds
        for family in judge.FAMILIES:
            worst = held["power"][family][str(int(scatter) / 100)]["worst_index"]
            shares = [flat[f"{n}|{worst}|plain|h64"] for n in names]
            row: dict[str, Any] = {"index": worst}
            for how, h0 in (
                ("upper limit, as planned", flat[f"h0|{worst}|{scatter}"]),
                ("largest simulated", max(shares)),
                ("middle world", float(np.median(shares))),
            ):
                row[how] = {
                    "hit share": h0,
                    "8 cases": judge.power_two_samples(8, h0, 10 / 11),
                    "20 cases": judge.power_two_samples(20, h0, 10 / 11),
                    "size of the test with 8 cases": judge.power_two_samples(8, h0, h0),
                }
            out[f"{family}, {int(scatter) / 100:g}"] = row
    return out


def eight() -> dict[str, Any]:
    """Exact one-sided limits for hits in 8 (Clopper and Pearson), and tails under 10 in 11."""
    return {
        str(k): {
            "upper 97.5 % limit of the hit share": float(stats.beta.ppf(0.975, k + 1, 8 - k)),
            "chance of so few under 10 in 11": float(stats.binom.cdf(k, 8, 10 / 11)),
        }
        for k in range(6)
    }


def main() -> int:
    result = {
        "label": "SYNTHETIC, unjudged, post hoc: asked for by the review of the result",
        "floors": {
            "PG-71": floors("PG-71", 28, 800),
            "GA-71": floors("GA-71", 40, 150),
            "GB-71": floors("GB-71", 40, 150),
            "GC-71": floors("GC-71", 40, 150),
            "CR78-71": floors("CR78-71", 40, 150),
        },
        "cases": from_the_cases(),
        "power": powers(),
        "hits in 8": eight(),
    }
    Path(sys.argv[1]).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

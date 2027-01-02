"""Why mark K3 failed: a look AFTER the judged run, on development catalogues. SYNTHETIC.

Not part of the plan and not judged. Mark K3 asked the mean fitted slope of the smooth law to be
within three standard errors of 0 in a world with independent magnitudes and the true parents.
It came out at +0.009 to +0.011. The guess tested here: the method's local exponent of a cell is
estimated from the same events that serve as mothers, so a cell that happened to hold large
mothers has a low exponent, and the slope corrects for it. If so, the slope's mean goes to 0
when every cell is given one and the same exponent::

    python experiments/_magnitude-dependence-null/after_k3.py --out FILE [--catalogues 64]

Catalogues are drawn at indices from 900 on, which are never judged.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

from rupture.pipelines import magnitude_dependence_null as study
from rupture.pipelines import magnitude_dependence_worlds as worlds

FIRST = 900
EXPERIMENT = Path(__file__).resolve().parent


def one(index: int, source: study.Catalogues) -> dict[str, dict[str, float]]:
    """Arm T under C0 in world A1: the procedure's local exponents, then one exponent for all."""
    seen = worlds.observe(source.events("A0", index), "A1", source.settings)
    sample = study.sample_of(seen, source.settings)
    cell = worlds.cell_of(sample.x, sample.y)
    local = study.local_exponents(sample, cell, worlds.CELLS)
    before = sample.t < sample.t_fit
    region = float(before.sum() / (sample.m[before] - sample.m_star).sum())
    cuts = {"C0": study.make_cuts(sample)["C0"]}
    mixture = study.true_tree(seen, sample)
    out = {}
    for name, exponents in (("local", local), ("one", np.full(worlds.CELLS, region))):
        table = study.Table(mixture, sample.m_star, cell[sample.first :], exponents)
        scored = study.score_arm(sample, table, cuts, shifts=False)["C0"]
        out[name] = {
            "contrast": float(scored.fits["2B"][2]),
            "slope": float(scored.fits["SM"][2]),
            "G_SM": scored.total("SM"),
        }
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--catalogues", type=int, default=64)
    args = parser.parse_args(argv)
    _, settings = study.read_settings(EXPERIMENT / "settings.json")
    source = study.Catalogues(settings, judged=False)
    rows = [one(FIRST + i, source) for i in range(args.catalogues)]
    summary: dict[str, dict[str, dict[str, float]]] = {}
    for name in ("local", "one", "local less one"):
        summary[name] = {}
        for key in ("contrast", "slope", "G_SM"):
            if name == "local less one":
                values = np.array([row["local"][key] - row["one"][key] for row in rows])
            else:
                values = np.array([row[name][key] for row in rows])
            summary[name][key] = {
                "mean": float(values.mean()),
                "se": float(values.std(ddof=1) / math.sqrt(values.size)),
            }
    report = {
        "synthetic": True,
        "what": "after the judged run, not judged: arm T, world A1, cut C0, development catalogues",
        "indices": [FIRST, FIRST + args.catalogues - 1],
        "local": "the procedure's regularised exponent of each cell",
        "one": "the regional exponent given to every cell",
        "summary": summary,
    }
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    sys.stdout.write(json.dumps(summary, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

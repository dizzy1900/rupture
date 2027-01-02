"""SYNTHETIC. The plain model that was missing from the judged run of ADR-0113. AFTER THE RESULT.

A reviewer of the finished result wrote it: ``form-prior``'s own draws of the law, and a
productivity of its own for each event, which every later wait updates. This file is a tidied copy
of the reviewer's function, unchanged in what it calculates, run on catalogues of the judged run,
so that each difference is from one and the same catalogue. Nothing was tuned on them. Nothing
here was planned beforehand, and it is no verdict.

The productivity of an event is a gamma number of mean 1. How widely it varies has the range of
the network's training: not at all in half of the laws, else with a log scatter of 0.3 to 1.5,
matched by variance. The product of independent gammas is kept after each event, which is the
usual approximation: the share of each possible parent is added to its shape.

    python docs/evidence/pretrained_fifth_model.py OUT.json
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy import stats

from rupture.pipelines import etas_prior, pretrained_worlds
from rupture.pipelines.pretrained_run import BLIND

ROOT = Path(__file__).resolve().parents[2]
DRAWS = 16
SCATTER = np.array([0.42, 0.66, 0.90, 1.14, 1.38])
SHAPES = 1.0 / np.expm1(SCATTER**2)
CHANCES = np.array([0.5] + [0.1] * 5)
"""No scatter, and then each scatter."""
ABOVE = 0.1 * np.arange(50)
SHARES = 10.0**-ABOVE / np.sum(10.0**-ABOVE)
CELLS = {
    ("hidden", 125): 100, ("hidden", 250): 100, ("hidden", 500): 100, ("hidden", 1000): 100,
    ("hidden", 2000): 50, ("nothing", 500): 50, ("clock", 500): 50, ("missing", 500): 50,
    ("far", 500): 50, ("blind", 500): 50,
}  # fmt: skip


def score(times: np.ndarray, bins: np.ndarray, first: int) -> np.ndarray:
    """Exact log density of each wait from event ``first`` on, given only what came before."""
    form = etas_prior.FormPrior()
    form.fit(times[:first], 2.5 + 0.1 * bins[:first])
    chosen, weight = etas_prior.thinned(form.found.log_weight, DRAWS)
    x = form.found.x[chosen]
    steady, less = np.exp(x[:, 0]), np.exp(x[:, 4])[:, None]  # p - 1
    mean = np.exp(x[:, 1:2] + x[:, 2:3] * ABOVE)
    mean /= (np.exp(x[:, 2:3] * ABOVE) @ SHARES)[:, None]
    delay = np.exp(np.minimum(x[:, 3:4] + np.log(10.0) * x[:, 5:6] * ABOVE, np.log(10.0)))
    amount, c = mean[:, bins], delay[:, bins]
    n, draws = times.size, chosen.size
    shape = np.ones((SHAPES.size, draws, n)) * SHAPES[:, None, None]
    rate = shape.copy()
    left = np.ones((draws, n))
    log = np.log(CHANCES)[:, None] + weight + np.zeros((CHANCES.size, draws))
    alone, out, before = np.zeros(draws), [], 0.0
    for i in range(n):
        gap, before = times[i] - before, times[i]
        y = np.log1p((times[i] - times[:i]) / c[:, :i])
        now = np.exp(-less * y)
        due = amount[:, :i] * (left[:, :i] - now)
        density = amount[:, :i] * less / c[:, :i] * now * np.exp(-y)
        left[:, :i] = now
        new = np.empty_like(log)
        new[0] = np.log(steady + density.sum(axis=1)) - steady * gap - due.sum(axis=1)
        a, b = shape[:, :, :i], rate[:, :, :i]
        none_yet = (a * np.log1p(due / b)).sum(axis=2)
        b += due
        from_each = density * a / b
        whole = steady + from_each.sum(axis=2)
        new[1:] = np.log(whole) - steady * gap - none_yet
        a += from_each / whole[:, :, None]
        if i < first:
            alone += new[0]
        else:
            if i == first:
                log -= alone  # the draws already stand for this likelihood
            top = log.max()
            out.append(np.log(np.exp(log - top + new).sum() / np.exp(log - top).sum()))
        log += new
    return np.array(out)


def main(out: Path) -> None:
    held = json.loads((ROOT / "docs/evidence/pretrained_network.json").read_text(encoding="utf-8"))
    blind = pretrained_worlds.blind_law(BLIND)
    started, cells = time.process_time(), {}
    for (world, n), catalogues in CELLS.items():
        mine = []
        for i in range(catalogues):
            made, _ = pretrained_worlds.judged(pretrained_worlds.JUDGING, world, n, i, blind)
            mine.append(float(score(made.times, made.bins, n).mean()))
        cell, judged = {"catalogues": catalogues}, held["scores"][f"{world}-{n}"]
        for other in ("pretrained", "reacting-prior", "etas-prior", "etas", "etas-best", "truth"):
            x = np.array(mine) - np.array(judged[other])[:catalogues].mean(axis=1)
            cell[f"less {other}"] = {
                "mean": round(float(x.mean()), 6), "error": round(float(stats.sem(x)), 6),
                "above_in": int((x > 0).sum()),
                "p_two_sided": float(f"{stats.ttest_1samp(x, 0.0).pvalue:.3g}"),
            }  # fmt: skip
        cells[f"{world}-{n}"] = cell | {"scores": [round(v, 5) for v in mine]}
        print("SYNTHETIC", world, n, cell["less pretrained"], round(time.process_time() - started))
        out.write_text(json.dumps({
            "data": "SYNTHETIC", "when": "after the result; not judged, not planned",
            "statement": held["statement"], "cells": cells,
        }, sort_keys=True) + "\n", encoding="utf-8")  # fmt: skip


if __name__ == "__main__":
    main(Path(sys.argv[1]))

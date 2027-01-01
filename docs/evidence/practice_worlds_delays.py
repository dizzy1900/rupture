"""SYNTHETIC. After the result of ADR-0111, and not judged: the pattern of *clock* at other times.

A reviewer saw that the delays planted in *clock*, 0.001 to 1 day, lie on the fixed time scales of
the repository's network. Here the same law has all its delays multiplied by one factor. Made-up
catalogues: this says how a method behaves, and nothing about real earthquakes::

    python docs/evidence/practice_worlds_delays.py docs/evidence/practice_worlds_delays.json
"""

from __future__ import annotations

import json
import sys
from functools import partial
from pathlib import Path

import numpy as np

from rupture.pipelines import practice_entrants as entrants
from rupture.pipelines.practice_run import summary
from rupture.pipelines.practice_worlds import (
    DEBUGGING,
    LABEL,
    REFERENCE,
    STATEMENT,
    WORLDS,
    Decaying,
    World,
    ceiling,
    draw,
    etas_jumps,
    fit_and_score,
    generator,
)

FACTORS = {"0.1": 0.1, "0.32": 10**-0.5, "3.2": 10**0.5, "10": 10.0}
SIZES, CATALOGUES = (250, 1000), 200


def main() -> None:
    cells = {}
    for label, factor in FACTORS.items():  # first, so that every seed is fixed by the whole list
        name = f"clock, delays times {label}"
        WORLDS[name] = World(name, "", delays=WORLDS["clock"].delays * factor)
    for name in list(WORLDS)[4:]:
        for n in SIZES:
            many = [draw(generator(REFERENCE, name, n, i), name, n) for i in range(100)]
            found = entrants.fit_etas(
                np.stack([m.times for m in many]), np.stack([m.bins for m in many]), n
            ).values
            best = partial(Decaying, found[0], etas_jumps(*found[1:]))
            rows = []
            for index in range(CATALOGUES):
                made = draw(generator(DEBUGGING, name, n, index), name, n)
                network = partial(entrants.Network, entrants.CHOSEN)
                scores = (
                    fit_and_score(network, made),
                    fit_and_score(entrants.Etas, made),
                    fit_and_score(best, made),
                    ceiling(made),
                )
                rows.append([float(s.mean()) for s in scores])
            learned, etas, top_etas, top = np.array(rows).T
            cells[f"{name}, {n}"] = {
                "over_etas": summary(learned - etas),
                "over_etas_best": summary(learned - top_etas),
                "there_to_find": summary(top - top_etas),
                "share": float((learned - top_etas).mean() / (top - top_etas).mean()),
                "etas_best": found,
            }
            print(LABEL, name, n, cells[f"{name}, {n}"]["over_etas_best"]["mean"], flush=True)  # noqa: T201
    body = {
        "data": LABEL,
        "statement": STATEMENT,
        "note": "made after the result; not judged",
        "catalogues": CATALOGUES,
        "cells": cells,
    }
    Path(sys.argv[1]).write_text(json.dumps(body, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

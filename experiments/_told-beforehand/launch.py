"""Starts the frozen judged run, turning numpy flags into plain ones before a row is written.

SYNTHETIC. ``told_run.py`` is frozen (hash B of ``freeze.json``) and is not changed. Its first
start stopped at the first write: a row of *home* holds which parts its law has, and one of those
flags was a numpy truth value, which cannot be written as JSON. The rehearsal had not written rows,
so it did not show. Nothing was stored or printed by that start, and no score was seen.

This file changes no seed, catalogue, entrant, score or verdict. It wraps the one function that
makes a row and converts numpy numbers and flags in it to Python's own::

    python experiments/_told-beforehand/launch.py run --work DIR --seconds 540
"""

import sys

import numpy as np

from rupture.pipelines import told_run

_one = told_run.one


def plain(value):
    if isinstance(value, dict):
        return {key: plain(inner) for key, inner in value.items()}
    if isinstance(value, list | tuple):
        return [plain(inner) for inner in value]
    if isinstance(value, np.generic):
        return value.item()
    return value


def one(world, size, purpose, index):
    row, took = _one(world, size, purpose, index)
    return plain(row), took


told_run.one = one

if __name__ == "__main__":
    raise SystemExit(told_run.main(sys.argv[1:]))

"""One rule for putting a magnitude in a bin, used by everything that must agree on the answer.

A completeness magnitude of 4.4 on a 0.1 grid means *the bin 4.4 and above*, that is
``mw >= 4.35``. Two rules for rounding onto that grid exist in the tree and they disagree on exact
half-bin values: the repository's estimators add a guard of 1e-9 before taking the floor, and the
``etas`` package does not, so floating point sends 4.35 and 4.55 down and 4.45 and 4.65 up there.
A cut made with one rule and a magnitude law that starts at an edge defined by the other are not
the same cut. Everything in the repaired recipe goes through these three functions (ADR-0084).
"""

from __future__ import annotations

import numpy as np
import numpy.typing as npt

IntArray = npt.NDArray[np.int64]
FloatArray = npt.NDArray[np.float64]

GUARD = 1e-9


def bin_index(magnitudes: npt.ArrayLike, width: float = 0.1) -> IntArray:
    """The bin of each magnitude: bin ``k`` holds ``[(k - 1/2) width, (k + 1/2) width)``."""
    m = np.asarray(magnitudes, dtype=np.float64)
    return np.asarray(np.floor(m / width + 0.5 + GUARD), dtype=np.int64)


def bin_centre(index: int, width: float = 0.1) -> float:
    return round(index * width, 6)


def bin_lower_edge(index: int, width: float = 0.1) -> float:
    return round((index - 0.5) * width, 6)

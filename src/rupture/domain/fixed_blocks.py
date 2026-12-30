"""Elementwise arithmetic whose last digit cannot depend on how many rows there are.

A leakage test that compares bits needs more than causal mathematics: the value at a row must come
out of the same machine operations whether or not later rows exist. This is the one helper that
guarantees it for vectorised functions applied to arrays whose length depends on the rows.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np
import numpy.typing as npt

FloatArray = npt.NDArray[np.float64]

FIXED_BLOCK = 512
"""Elements handed at a time to an elementwise function whose input length depends on the rows."""


def in_fixed_blocks(
    function: Callable[..., npt.NDArray[Any]],
    *columns: npt.NDArray[Any],
    block: int = FIXED_BLOCK,
    pad: float = 1.0,
    width: int | None = None,
) -> FloatArray:
    """``function(*columns)`` for an elementwise ``function``, in arrays of exactly ``block``.

    A vectorised function may return a last digit that depends on where a number sits in its array
    and on how long that array is: a processor's vector routine and the scalar one that finishes
    the remainder need not round alike, and a BLAS product handles whole groups of rows and the
    leftover rows differently. Here element ``i`` always sits at place ``i % block`` of an array of
    ``block`` elements, the last one filled up with ``pad``, so what follows it can change its
    value in no digit. ``pad`` must be a legal argument of ``function``. With ``width`` the function
    returns that many rows of values at once, and so does this.
    """
    n = columns[0].size
    out = np.empty(n if width is None else (width, n), dtype=np.float64)
    for first in range(0, n, block):
        last = min(n, first + block)
        padded = []
        for column in columns:
            whole = np.full(block, pad, dtype=np.float64)
            whole[: last - first] = column[first:last]
            padded.append(whole)
        out[..., first:last] = function(*padded)[..., : last - first]
    return out


__all__ = ["FIXED_BLOCK", "in_fixed_blocks"]

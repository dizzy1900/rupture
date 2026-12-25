"""Sequence blocks: the unit of replication of ``docs/INFERENCE_DESIGN.md`` section 6.

An *anchor* is a target earthquake at least two magnitude units above the region's target
threshold. A block is the window holding an anchor and the five windows after it; blocks that share
a window merge. The number of blocks, ``K_seq``, is how many sequences a schedule contains, and it
is what limits any statement about the next one.

The rule reads the target catalogue and nothing else, no score in particular. ``K_seq`` has not
been computed for any real region.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

DEFAULT_BLOCK_WINDOWS = 6
DEFAULT_ANCHOR_EXCESS = 2.0


@dataclass(frozen=True, slots=True)
class SequenceBlocks:
    """Half-open runs of window indices, in order, none sharing a window."""

    n_windows: int
    blocks: tuple[tuple[int, int], ...]

    @property
    def k_seq(self) -> int:
        return len(self.blocks)

    @property
    def background(self) -> tuple[int, ...]:
        """Windows in no block."""
        inside = {w for start, stop in self.blocks for w in range(start, stop)}
        return tuple(w for w in range(self.n_windows) if w not in inside)


def sequence_blocks(
    event_days: Sequence[float],
    magnitudes: Sequence[float],
    *,
    target_threshold: float,
    n_windows: int,
    window_days: float,
    block_windows: int = DEFAULT_BLOCK_WINDOWS,
    anchor_excess: float = DEFAULT_ANCHOR_EXCESS,
) -> SequenceBlocks:
    """Blocks of a schedule of equal, adjacent windows ``[w h, (w + 1) h)``.

    ``event_days`` are days since the first issue time, negative before it. An anchor less than one
    block length *before* the schedule marks the opening windows that its block length in days
    reaches; one inside the schedule marks its own window and the ``block_windows - 1`` after it.
    """
    if len(event_days) != len(magnitudes):
        msg = f"{len(event_days)} times against {len(magnitudes)} magnitudes"
        raise ValueError(msg)
    if n_windows < 1 or window_days <= 0 or block_windows < 1:
        msg = "a schedule needs at least one window of positive length and a block of one or more"
        raise ValueError(msg)
    runs: list[tuple[int, int]] = []
    for day, magnitude in zip(event_days, magnitudes, strict=True):
        if magnitude < target_threshold + anchor_excess:
            continue
        window = math.floor(day / window_days)
        if window >= n_windows:
            continue
        if window >= 0:
            runs.append((window, min(n_windows, window + block_windows)))
            continue
        reached = math.ceil((day + block_windows * window_days) / window_days)
        if reached > 0:
            runs.append((0, min(n_windows, reached)))
    merged: list[tuple[int, int]] = []
    for start, stop in sorted(runs):
        if merged and start < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], stop))
        else:
            merged.append((start, stop))
    return SequenceBlocks(n_windows=n_windows, blocks=tuple(merged))

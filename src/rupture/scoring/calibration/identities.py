"""IMP-ID: the rank counts reproduce pyCSEP's catalogue N-test quantiles, exactly."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import numpy as np

from rupture.scoring import rank
from rupture.scoring.calibration.bed_i import ScheduleLaw, law_of_mean
from rupture.scoring.calibration.frozen import Frozen


class _CountForecast:
    """The three attributes and the iteration ``number_test`` uses, with counts for catalogues."""

    name = "SYNTHETIC counts"
    min_magnitude = None

    def __init__(self, counts: Any) -> None:
        self._counts = counts

    def __iter__(self) -> Any:
        return iter([SimpleNamespace(event_count=int(n)) for n in self._counts])


def pycsep_deltas(counts: Any, observed: int) -> tuple[float, float]:
    """``delta_1`` and ``delta_2`` from the pinned pyCSEP's own ``number_test``."""
    from csep.core.catalog_evaluations import number_test  # noqa: PLC0415 - slow, and only here

    catalogue = SimpleNamespace(event_count=observed, name="SYNTHETIC count")
    delta_1, delta_2 = number_test(_CountForecast(counts), catalogue).quantile
    return float(delta_1), float(delta_2)


def check(frozen: Frozen) -> dict[str, Any]:
    """Every count from zero to two above the largest reference value, at both exponents."""
    cells: list[dict[str, Any]] = []
    for exponents in ("turkiye", "nepal"):
        for bed in ("quiet", "mean6"):
            mean = frozen.window_means(bed, 1)[0]
            law = ScheduleLaw((law_of_mean(frozen.base_yield(exponents), mean),))
            size = frozen.reference_size("J999", 1)
            config = f"{exponents}/{bed}/W1/J999"
            sets = law.reference_histogram(
                size, frozen.generator("IMP-ID", config, 0, "reference:base")
            )
            counts = np.repeat(np.arange(sets.shape[1]), sets[0])
            reference = rank.CountReference(sets)
            compared = range(int(counts.max()) + 3)
            unequal = 0
            for n in compared:
                below, equal = reference.ranks(np.array([n]))
                ours = (size - int(below[0])) / size, int(below[0] + equal[0]) / size
                unequal += ours != pycsep_deltas(counts, n)
            cells.append(
                {
                    "exponents": exponents,
                    "bed": bed,
                    "J": size,
                    "observed_counts_compared": len(compared),
                    "unequal": unequal,
                    "status": "fail" if unequal else "pass",
                }
            )
    failed = any(cell["status"] == "fail" for cell in cells)
    return {"label": "SYNTHETIC", "status": "fail" if failed else "pass", "cells": cells}

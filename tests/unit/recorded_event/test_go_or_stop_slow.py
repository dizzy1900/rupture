"""Mark Q4 of the go-or-stop check (proposed ADR-0114), on small SYNTHETIC catalogues.

The slow program, ``slow_go_or_stop.py``, was written from section 3 of
``experiments/_sequence-go-or-stop/plan.md`` by someone who had not read the fast one. Where they
disagree, neither is edited to follow the other.
"""

from __future__ import annotations

import importlib.util

import numpy as np
import pytest

from rupture.pipelines import sequence_go_or_stop as gs
from rupture.pipelines import sequence_wrong_curve_marks as marks
from rupture.pipelines.sequence_wrong_curve import Spans
from rupture.scoring.recorded_event.gradient import to_unconstrained

SLOW = "tests.unit.recorded_event.slow_go_or_stop"
WHOLE = Spans(0.0, marks.SMALL.end, marks.SMALL.end)
"""The small catalogues have five planted sequences, and all of them are fitted on here."""
CATALOGUES = 3


@pytest.mark.parametrize("index", range(CATALOGUES))
def test_the_slow_profile_agrees(index: int) -> None:
    """Q4. Every fitted sequence at every step of the grid, and ``d``."""
    if importlib.util.find_spec(SLOW) is None:
        pytest.skip("slow_go_or_stop.py is not here yet: mark Q4 is not asked")
    slow = importlib.import_module(SLOW)
    drawn, _, e0 = marks.n3_case(index)
    x = to_unconstrained(e0.parameters)
    along = gs.along_grid(drawn, x, WHOLE)
    quick, d = gs.by_sequence(along), gs.asked(along)["d"]
    assert len(quick) >= 4

    rows, steps = drawn.before(WHOLE.split).seen()
    lines, theirs = slow.slow_profile(
        rows, steps, drawn.law, drawn.geometry, x, WHOLE.split, WHOLE.start, gs.GRID
    )
    by_hand = np.array(lines, dtype=np.float64)
    assert by_hand.shape == quick.shape
    np.testing.assert_allclose(quick, by_hand, rtol=0, atol=1e-5)
    assert d == pytest.approx(theirs, abs=1e-3)


def test_the_catalogues_ask_for_something_inside_the_grid() -> None:
    """Otherwise the comparison of ``d`` would say little."""
    found = []
    for index in range(CATALOGUES):
        drawn, _, e0 = marks.n3_case(index)
        made = gs.asked(gs.along_grid(drawn, to_unconstrained(e0.parameters), WHOLE))
        found.append((made["d"], made["at_an_end"]))
    assert sum(not end and d != 0.0 for d, end in found) >= 2, found

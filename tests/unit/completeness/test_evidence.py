"""The committed code still produces the committed held-out results (ADR-0074).

Only the splits whose slices are in the repository can be rerun offline. They cover every column of
the ADR's held-out table, including the control in which the later window's own field is scored and
the comparison of Mc(x, t) with Mc(x). California 2017 and Ridgecrest need a download.
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from tests.fixtures.completeness import loader
from tests.fixtures.completeness.run_validation import COMPARISONS, compare

EVIDENCE = loader.REPO_ROOT / "reports" / "COMPLETENESS_FIELD.json"
TOLERANCE = 1.5e-4
"""One unit in the last recorded digit, so that another platform may round the other way. Relative
noise of 1e-11 in every detection probability changed no recorded digit."""


def _differences(got: Any, want: Any, at: str = "") -> list[str]:
    if isinstance(got, dict) and isinstance(want, dict) and got.keys() == want.keys():
        return [d for k in want for d in _differences(got[k], want[k], f"{at}/{k}")]
    if isinstance(got, list) and isinstance(want, list) and len(got) == len(want):
        return [d for k, w in enumerate(want) for d in _differences(got[k], w, f"{at}/{k}")]
    if isinstance(got, float) and isinstance(want, float):
        return [] if abs(got - want) <= TOLERANCE else [f"{at}: {got} is not {want}"]
    return [] if got == want else [f"{at}: {got!r} is not {want!r}"]


@pytest.mark.parametrize("name", [n for n in COMPARISONS if n != "california-2017"])
def test_a_rerun_reproduces_the_committed_result(name: str) -> None:
    recorded = json.loads(EVIDENCE.read_text(encoding="utf-8"))["real"][name]
    assert _differences(json.loads(json.dumps(compare(COMPARISONS[name]))), recorded) == []

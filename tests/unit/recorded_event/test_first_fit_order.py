"""The order of the starts and mark A4 (ADR-0097)."""

from __future__ import annotations

from typing import Any

from rupture.pipelines import first_fit_order as order
from rupture.pipelines.first_fit_check import RECIPES


def _fits(**scores: float | None) -> dict[str, dict[str, Any]]:
    return {
        n: {"score": s, "failure": "refused" if s is None else None, "evaluations": 10}
        for n, s in scores.items()
    }


def test_two_failures_do_not_agree() -> None:
    assert not order.two_best_agree(_fits(g=None, p=None))
    assert not order.two_best_agree(_fits(g=1.0, p=None))
    assert not order.two_best_agree(_fits(g=1.0))
    assert order.two_best_agree(_fits(g=1.0, p=1.009, m=-5.0))


def test_the_order_stops_as_soon_as_two_of_the_best_agree() -> None:
    fits = _fits(a=1.0, g=2.0, b=1.0, m=2.0, p=9.0)
    assert "".join(order.run_in_order("agbmp", fits)) == "agbm"  # a and b agree, but lower down
    assert "".join(order.run_in_order("agbmp", _fits(a=1.0, g=1.0, b=9.0))) == "ag"


def test_every_start_of_a_model_is_in_its_order() -> None:
    for model, names in order.ORDER.items():
        assert set(names) == set(RECIPES[model][-1])


def test_mark_a4_counts_misses_and_the_unsettled() -> None:
    good = _fits(g=5.0, p=5.0, m=1.0, a=5.0, b=5.0, o=5.0)
    low = _fits(g=5.0, p=5.0, m=5.0, a=5.0, b=5.0, o=5.3)
    split = _fits(g=1.0, p=2.0, m=3.0, a=4.0, b=5.0, o=5.0)

    def judged(*units: dict[str, dict[str, Any]]) -> dict[str, Any]:
        return order.judge_order([{"fits": dict.fromkeys(order.ORDER, u)} for u in units])["E2"]

    assert judged(good, low)["passed"]
    assert not judged(low, low)["passed"]
    assert judged(good, split)["no_two_agree"] == 1
    assert judged(good, split)["passed"]
    assert not judged(split, split)["passed"]

"""The verdicts of the experiment say what its plan says, on tables made for the purpose."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest

from rupture.pipelines import practice_run
from rupture.pipelines import pretrained_run as own
from rupture.pipelines.pretrained_worlds import SIZES, WORLDS

LABELS = (*own.NETWORKS, *own.TOLD, *own.STILL, "learned", "adaptive", "centre", "etas",
          "etas-best", "truth", "filter")  # fmt: skip


@pytest.fixture(autouse=True)
def _few_resamples(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(practice_run, "RESAMPLES", 2000)


def _rows(
    count: int = 200, fail: tuple[str, ...] = (), failures: int = 1, **above: float
) -> list[own.Row]:
    """Scores around a common level, each entrant so far above fitted ETAS."""
    rng = np.random.default_rng(5)
    level = {"etas-best": 0.01, "truth": 0.05, "filter": 0.03}
    level |= {k.replace("_", "-"): v for k, v in above.items()}
    rows: list[own.Row] = []
    for i in range(count):
        common = rng.normal()
        row: dict[str, Any] = {
            k: [common + level.get(k, 0.0) + 0.02 * v for v in rng.normal(size=2)] for k in LABELS
        }
        for label in fail:
            if i < failures:
                row[label], row["failed " + label] = None, "no answer"
        rows.append(row | {"fits": {"steps": {}}})
    return rows


WON: dict[str, Any] = {"pretrained": 0.03, "pretrained_still": 0.03}


def _judged(world: str = "clock", size: int = 250, **given: Any) -> own.Row:
    return own.judge_cell(_rows(**given), world, size, 3)


def test_found_earlier_and_more_than_told() -> None:
    net = _judged(**WON)["pretrained"]
    assert (net["verdict"], net["more_than_told"], net["earlier"]) == ("found", "yes", True)
    assert net["share"] == pytest.approx(0.5, abs=0.1)
    assert _judged("missing", **WON)["pretrained"]["verdict"] == "learned the gap"
    assert _judged("far", **WON)["pretrained"]["verdict"] == "false pattern"
    assert "earlier" not in _judged("blind", **WON)["pretrained"]
    assert "earlier" not in _judged(size=8000, **WON)["pretrained"]
    assert not _judged(pretrained=0.03)["pretrained"]["earlier"]  # held still it finds nothing
    assert not _judged(adaptive=0.029, **WON)["pretrained"]["earlier"]


def test_a_plain_model_that_was_told_the_same_takes_the_credit() -> None:
    net = _judged(reacting_prior=0.03, **WON)["pretrained"]
    assert (net["verdict"], net["more_than_told"]) == ("found", "no")
    assert net["best_of_the_told"] == "reacting-prior"
    assert net["only_what_it_was_told"]


@pytest.mark.parametrize("failing", ["form-prior", "single", "learned"])
def test_one_failed_opponent_takes_no_verdict_away(failing: str) -> None:
    net = _judged(fail=(failing,), **WON)["pretrained"]
    assert (net["more_than_told"], net["earlier"]) == ("yes", True)


def test_a_failed_reference_stops_the_verdict() -> None:
    with pytest.raises(RuntimeError, match="reference failed"):
        _judged(fail=("etas",))


def test_harm_by_the_mean_and_by_a_few_deep_losses() -> None:
    assert _judged("far", pretrained=-0.02)["pretrained"]["harm"] == "yes"
    assert _judged("far", pretrained=-0.02)["pretrained"]["bad"]
    assert _judged("far", pretrained=0.02)["pretrained"]["harm"] == "no"
    rows = _rows()
    for row in rows[:4]:
        row["pretrained"] = [v - 0.3 for v in row["pretrained"]]
    assert own.judge_cell(rows, "far", 250, 3)["pretrained"]["harm"] == "yes"
    worst = own.judge_cell(rows[:3] + _rows(fail=("pretrained",))[:1] + rows[4:], "far", 250, 3)
    assert worst["pretrained"]["harm"] == "unclear"


def test_above_the_truth_is_refused_and_is_no_opponent() -> None:
    made = _judged(single=0.3, **WON)
    assert made["refused"] == ["single"]
    assert made["single"]["verdict"] == "refused as a leak"
    assert made["pretrained"]["earlier"]


def test_the_answers_are_put_in_the_plans_words() -> None:
    cells = {
        f"{w}-{n}": own.judge_cell(
            _rows(count=60, **(WON if w == "clock" and n >= 250 else {})), w, n, k
        )
        for k, (w, n) in enumerate((w, n) for w in WORLDS for n in SIZES)
    }
    said = own.answers(cells)
    assert said["2 fewer events"]["pretrained in clock"]["says"] == "yes, more than being told"
    assert said["2 fewer events"]["pretrained in hidden"]["says"] == "not shown"
    assert said["1 above fitted and best ETAS at"]["pretrained in clock"] == [*SIZES[1:]]


def test_an_entrant_left_out_by_the_amendment_is_passed_over() -> None:
    rows = _rows(**WON)
    for row in rows:
        del row["learned"], row["pretrained-fit"]
    assert own.judge_cell(rows, "clock", 8000, 3)["pretrained"]["verdict"] == "found"

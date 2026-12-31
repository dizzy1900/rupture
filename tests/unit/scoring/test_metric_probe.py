"""A forecast with no skill must not score well (ADR-0095). Everything here is SYNTHETIC.

The refused metrics are written out in this file because ``src/`` may not hold them.
"""

from __future__ import annotations

from functools import cache

import numpy as np
import pytest
from scipy.stats import rankdata

from rupture.domain.preregistration import PrimaryMetric
from rupture.scoring import metric_probe, molchan
from rupture.scoring.metric_probe import (
    ACCEPTED,
    FloatArray,
    IntArray,
    MetricCase,
    ProbeResult,
    Scores,
    _trajectory,
    judge,
    probe,
    score_beds,
)
from rupture.validation import alarm as alarm_gate


def auc(forecast: FloatArray, counts: IntArray, _: FloatArray) -> float:
    """Mann-Whitney form: does an occupied cell outrank an empty one? Ties count one half."""
    hit = counts > 0
    n_hit, n_empty = int(hit.sum()), int((~hit).sum())
    ranks = rankdata(forecast)
    return float((ranks[hit].sum() - n_hit * (n_hit + 1) / 2) / (n_hit * n_empty))


def accuracy(forecast: FloatArray, counts: IntArray, _: FloatArray) -> float:
    return float(np.mean((forecast > 0.5) == (counts > 0)))


def f1(forecast: FloatArray, counts: IntArray, _: FloatArray) -> float:
    said, hit = forecast > 0.5, counts > 0
    return float(2 * (said & hit).sum() / (said.sum() + hit.sum()))


def negated_rmse(forecast: FloatArray, counts: IntArray, _: FloatArray) -> float:
    return -float(np.sqrt(np.mean((forecast - counts) ** 2)))


def ranking_quality(forecast: FloatArray, counts: IntArray, baseline: FloatArray) -> float:
    """AUC under another name, rescaled so that a coin scores zero (the Gini form)."""
    return 2.0 * auc(forecast, counts, baseline) - 1.0


def map_agreement(forecast: FloatArray, counts: IntArray, baseline: FloatArray) -> float:
    """Accuracy under another name, rescaled so that a coin scores zero."""
    return 2.0 * accuracy(forecast, counts, baseline) - 1.0


REFUSED = {
    "auc": MetricCase(auc, 0.5),
    "accuracy": MetricCase(accuracy, 0.5),
    "f1": MetricCase(f1, 0.0),
    "negated_rmse": MetricCase(negated_rmse, 0.0),
    "ranking_quality": MetricCase(ranking_quality, 0.0),
    "map_agreement": MetricCase(map_agreement, 0.0),
}


def _case(name: str) -> MetricCase:
    return REFUSED[name] if name in REFUSED else ACCEPTED[PrimaryMetric(name)]


@cache
def _scored(name: str) -> dict[str, dict[str, Scores]]:
    return score_beds(_case(name).metric)


def _probed(name: str) -> ProbeResult:
    return judge(_scored(name), _case(name).no_skill_value)


def test_every_metric_that_may_be_registered_has_an_implementation_that_is_probed() -> None:
    assert set(ACCEPTED) == set(PrimaryMetric) - {PrimaryMetric.NO_SKILL_CLAIM}


@pytest.mark.parametrize("name", [m.value for m in ACCEPTED])
def test_a_metric_measured_against_the_baseline_passes(name: str) -> None:
    assert _probed(name).problems == ()


@pytest.mark.parametrize("name", list(REFUSED))
def test_a_metric_that_pays_no_skill_is_refused_whatever_it_is_called(name: str) -> None:
    assert not _probed(name).accepted


def test_one_forecast_without_skill_looks_excellent_and_gains_nothing() -> None:
    """The demonstration: the marks declared in ADR-0095, on the noisy copy of the baseline."""
    seen = {
        name: _probed(name).means["concentrated"]["noisy copy"]
        for name in ("accuracy", "auc", *(m.value for m in ACCEPTED))
    }
    assert seen["accuracy"] >= 0.99
    assert seen["auc"] >= 0.90
    assert abs(seen[PrimaryMetric.INFORMATION_GAIN]) <= 0.02
    assert abs(seen[PrimaryMetric.AREA_SKILL] - 0.5) <= 0.02
    assert abs(seen[PrimaryMetric.PROBABILITY_GAIN] - 1.0) <= 0.1


@pytest.mark.parametrize("name", ["auc", "accuracy", "negated_rmse"])
def test_declaring_the_baselines_own_score_as_no_skill_does_not_help(name: str) -> None:
    tuned = _probed(name).means["concentrated"]["baseline"]
    assert not judge(_scored(name), tuned).accepted


def test_a_metric_that_cannot_tell_skill_apart_is_refused() -> None:
    assert not probe(MetricCase(lambda f, c, b: 0.0, 0.0), n_catalogues=5).accepted


def test_the_quick_trajectory_is_the_scorers_own() -> None:
    rng = np.random.default_rng(3)
    forecast = np.round(rng.random(500), 2)  # rounded, so that there are ties
    counts = rng.poisson(0.3, 500).astype(np.int64)
    baseline = rng.random(500)
    quick = _trajectory(forecast, counts, baseline)
    groups = molchan.group_by_threshold(forecast, baseline / baseline.sum(), counts)
    slow = molchan.trajectory(groups, int(counts.sum()))
    for field in ("thresholds", "tau", "nu", "hits", "alarm_cells"):
        np.testing.assert_allclose(getattr(quick, field), getattr(slow, field), atol=1e-12)


def test_the_declared_beds_and_marks_are_the_ones_in_use() -> None:
    """ADR-0095 fixed these before the code. Changing one is a new decision, not a repair."""
    assert (metric_probe.N_CELLS, metric_probe.N_EXPECTED, metric_probe.N_CATALOGUES) == (
        10_000,
        50.0,
        400,
    )
    assert metric_probe.ALARM_FRACTION == 0.2
    assert metric_probe.MAX_NO_SKILL_SHARE == 0.02
    assert metric_probe.MIN_SKILL_STANDARD_ERRORS == 5.0
    assert metric_probe.BEDS == ("concentrated", "flat")


@pytest.mark.parametrize(
    ("changed", "marks"),
    [
        ({}, set()),
        ({"noisy copy": [0.019, 0.019]}, set()),
        ({"noisy copy": [0.021, 0.021]}, {"P1"}),
        ({"baseline": [-0.021, -0.021]}, {"P2"}),
        ({"skilled": [0.3, 0.1]}, {"P3"}),  # two standard errors above, not five
    ],
)
def test_each_mark_is_applied_on_its_own(changed: dict[str, Scores], marks: set[str]) -> None:
    clean = {"baseline": [0.0, 0.0], "noisy copy": [0.0, 0.0], "perfect": [1.0, 1.0]}
    bed = {**clean, "skilled": [0.5, 0.52], **changed}
    problems = judge({"flat": bed}, 0.0).problems
    assert {problem[:2] for problem in problems} == marks


def test_the_alarm_gate_fails_when_a_listed_metric_pays_no_skill(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A stand-in for the probe, so that this tests the wiring and not the probe again."""
    monkeypatch.setattr(alarm_gate, "probe", lambda case: ProbeResult({}, ("P1, flat: pays",)))
    findings: list[str] = []
    failures: list[str] = []
    alarm_gate._check_refusals(findings, failures)
    assert len(failures) == len(ACCEPTED)
    assert all("metric probe" in failure for failure in failures)

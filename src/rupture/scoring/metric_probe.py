"""Does a metric pay a forecast that knows nothing? Asked of the function, not of its name.

ADR-0095. A name list stops the metric called ``roc_auc`` and not the same function called
``ranking_quality``. :func:`probe` runs the function on SYNTHETIC catalogues whose truth *is* the
baseline, so that no forecast there has any skill, and refuses it if one of them scores well.
Everything here is SYNTHETIC: no number from this module describes an earthquake.

:data:`ACCEPTED` holds the metrics a pre-registration may name as the one it will be judged by. Its
keys are the values of :class:`~rupture.domain.preregistration.PrimaryMetric` that claim skill, and
``validate-alarm`` probes every entry, so a metric joins the list by passing and not by being named.

What the probe cannot see: a metric that is a difference from the baseline's own score has no value
for the baseline by construction, so "accuracy minus the baseline's accuracy" can pass P1 and P2.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from rupture.domain.preregistration import PrimaryMetric
from rupture.scoring import molchan
from rupture.scoring.blocks import pooled_information_gain

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]
Metric = Callable[[FloatArray, IntArray, FloatArray], float]
"""``metric(forecast, counts, baseline)``, one value per cell in each array; larger is better."""
Scores = list[float]

N_CELLS = 10_000
N_EXPECTED = 50.0
N_CATALOGUES = 400
SEED = 20261230
ALARM_FRACTION = 0.2
MAX_NO_SKILL_SHARE = 0.02
"""P1 and P2: how much of the way to a perfect score a forecast without skill may get."""
MIN_SKILL_STANDARD_ERRORS = 5.0
BEDS = ("concentrated", "flat")


@dataclass(frozen=True, slots=True)
class MetricCase:
    """A metric and the score it gives a forecast that adds nothing to the baseline."""

    metric: Metric
    no_skill_value: float


@dataclass(frozen=True, slots=True)
class ProbeResult:
    """Mean score of every forecast on every bed, and each mark that was missed."""

    means: Mapping[str, Mapping[str, float]]
    problems: tuple[str, ...]

    @property
    def accepted(self) -> bool:
        return not self.problems


def bed_baseline(bed: str, rng: np.random.Generator) -> FloatArray:
    """The baseline's expected count per cell, summing to :data:`N_EXPECTED`."""
    if bed == "concentrated":
        rates = rng.random(N_CELLS) ** 8
    elif bed == "flat":
        rates = rng.uniform(0.5, 1.5, N_CELLS)
    else:
        msg = f"unknown bed {bed!r}; expected one of {BEDS}"
        raise ValueError(msg)
    return np.asarray(rates * (N_EXPECTED / rates.sum()), dtype=np.float64)


def no_skill_forecasts(baseline: FloatArray, rng: np.random.Generator) -> dict[str, FloatArray]:
    """Forecasts that hold no information the baseline lacks, when the baseline is the truth."""
    noise = rng.lognormal(-0.5 * 0.1**2, 0.1, baseline.size)
    return {
        "baseline": baseline,
        "noisy copy": baseline * noise,
        "ten times the baseline": 10.0 * baseline,
        "uniform": np.full_like(baseline, baseline.mean()),
        "shuffled": rng.permutation(baseline),
        "empty": np.zeros_like(baseline),
    }


def probe(case: MetricCase, *, n_catalogues: int = N_CATALOGUES) -> ProbeResult:
    """Score every forecast on both beds and apply the marks P1 to P3."""
    return judge(score_beds(case.metric, n_catalogues=n_catalogues), case.no_skill_value)


def score_beds(metric: Metric, *, n_catalogues: int = N_CATALOGUES) -> dict[str, dict[str, Scores]]:
    """One score per catalogue for each forecast without skill, a skilled one and a perfect one."""
    beds: dict[str, dict[str, Scores]] = {}
    for bed in BEDS:
        rng = np.random.default_rng(SEED)
        baseline = bed_baseline(bed, rng)
        forecasts = no_skill_forecasts(baseline, rng)
        truth = baseline * rng.lognormal(0.0, 1.0, baseline.size)
        truth *= baseline.sum() / truth.sum()
        scores: dict[str, Scores] = {name: [] for name in (*forecasts, "perfect", "skilled")}
        for _ in range(n_catalogues):
            counts = rng.poisson(baseline).astype(np.int64)
            for name, forecast in forecasts.items():
                scores[name].append(metric(forecast, counts, baseline))
            scores["perfect"].append(metric(counts.astype(np.float64), counts, baseline))
            skilled_counts = rng.poisson(truth).astype(np.int64)
            scores["skilled"].append(metric(truth, skilled_counts, baseline))
        beds[bed] = scores
    return beds


def judge(beds: Mapping[str, Mapping[str, Scores]], no_skill_value: float) -> ProbeResult:
    """Whether scores from :func:`score_beds` meet the marks under a declared no-skill value."""
    means = {
        bed: {name: float(np.mean(values)) for name, values in scores.items()}
        for bed, scores in beds.items()
    }
    problems = [
        problem
        for bed, scores in beds.items()
        for problem in _missed(bed, no_skill_value, means[bed], scores["skilled"])
    ]
    return ProbeResult(means=means, problems=tuple(problems))


def _missed(
    bed: str,
    declared: float,
    means: Mapping[str, float],
    skilled_scores: Scores,
) -> list[str]:
    span = means["perfect"] - declared
    if not (math.isfinite(span) and span > 0.0):
        return [
            f"{bed}: a perfect forecast scores {means['perfect']:.4g}, not above the declared "
            f"no-skill value {declared:.4g}"
        ]
    problems = [
        f"P1, {bed}: the {name!r} forecast has no skill and gets {share:.0%} of the way from the "
        f"declared no-skill value {declared:.4g} to a perfect score ({means[name]:.4g})"
        for name in means
        if name not in ("perfect", "skilled")
        and not (share := (means[name] - declared) / span) <= MAX_NO_SKILL_SHARE
    ]
    off = abs(means["baseline"] - declared) / span
    if not off <= MAX_NO_SKILL_SHARE:
        problems.append(
            f"P2, {bed}: the baseline scores {means['baseline']:.4g} against itself, and the "
            f"declared no-skill value is {declared:.4g}"
        )
    skilled = np.asarray(skilled_scores, dtype=np.float64)
    error = float(skilled.std(ddof=1)) / math.sqrt(skilled.size)
    if not means["skilled"] - declared > MIN_SKILL_STANDARD_ERRORS * error:
        problems.append(
            f"P3, {bed}: a forecast that knows the truth scores {means['skilled']:.4g}, which is "
            f"not above the declared no-skill value {declared:.4g} by "
            f"{MIN_SKILL_STANDARD_ERRORS:g} standard errors"
        )
    return problems


# ------------------------------------------------------------------ the metrics that are accepted


def information_gain_per_event(
    forecast: FloatArray, counts: IntArray, baseline: FloatArray
) -> float:
    """The published statistic (Rhoades et al. 2011), through the function that publishes it."""
    hit = np.repeat(np.arange(counts.size), counts)
    with np.errstate(divide="ignore"):
        pooling = {
            "log_rates": np.log(forecast[hit]).tolist(),
            "benchmark_log_rates": np.log(baseline[hit]).tolist(),
            "n_forecast": float(forecast.sum()),
            "benchmark_n_forecast": float(baseline.sum()),
        }
    gain = pooled_information_gain([{"pooling": pooling}])
    return math.nan if gain is None else gain


def _trajectory(forecast: FloatArray, counts: IntArray, baseline: FloatArray) -> molchan.Trajectory:
    """What ``group_by_threshold`` and ``trajectory`` build, without a Python object per cell.

    A test holds the two equal. The probe needs thousands of these at 10,000 cells each.
    """
    values, group = np.unique(-forecast, return_inverse=True)
    n_targets = int(counts.sum())
    mass = np.bincount(group, weights=baseline / baseline.sum())
    hits = np.cumsum(np.bincount(group, weights=counts)).astype(np.int64)
    return molchan.Trajectory(
        thresholds=-values,
        tau=np.clip(np.cumsum(mass), 0.0, 1.0),
        nu=1.0 - hits / max(n_targets, 1),
        hits=hits,
        alarm_cells=np.cumsum(np.bincount(group)).astype(np.int64),
        n_targets=n_targets,
    )


def area_skill(forecast: FloatArray, counts: IntArray, baseline: FloatArray) -> float:
    """Area skill score with the baseline as the reference measure."""
    path = _trajectory(forecast, counts, baseline)
    return molchan.area_skill_score(path.tau, path.hit_rate)


def probability_gain(forecast: FloatArray, counts: IntArray, baseline: FloatArray) -> float:
    """Hit rate over alarm fraction at :data:`ALARM_FRACTION`, tied cells credited in proportion.

    The proportional credit is the area skill score's convention. Without it a map with few distinct
    values has no alarm near the fraction: its tied cells enter together or not at all. The scorer
    divides the same two shares, at the footprint its author declared, and does not call this.
    """
    path = _trajectory(forecast, counts, baseline)
    tau = np.concatenate(([0.0], path.tau))
    hit_rate = np.concatenate(([0.0], path.hit_rate))
    return float(np.interp(ALARM_FRACTION, tau, hit_rate)) / ALARM_FRACTION


ACCEPTED: dict[PrimaryMetric, MetricCase] = {
    PrimaryMetric.INFORMATION_GAIN: MetricCase(information_gain_per_event, 0.0),
    PrimaryMetric.PROBABILITY_GAIN: MetricCase(probability_gain, 1.0),
    PrimaryMetric.AREA_SKILL: MetricCase(area_skill, 0.5),
}

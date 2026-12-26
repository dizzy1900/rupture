"""The capped source weight (ADR-0079). Everything here is SYNTHETIC or arithmetic."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest

from rupture.domain.recorded_events import BinnedMagnitudeLaw, CompletenessCurve, event_levels
from rupture.pipelines import synthetic_magnitude_cap as cap
from rupture.scoring.recorded_event.kernels import branching_ratio, kappa, omori_mass
from rupture.scoring.recorded_event.model import (
    detection_weight,
    hard_detection,
    probit_detection,
)
from rupture.scoring.recorded_event.synthetic import simulate
from tests.unit.catalogs.conftest import REPO_ROOT

EVIDENCE = REPO_ROOT / "docs" / "evidence" / "magnitude_cap_synthetic.json"
BETA = math.log(10.0)


def _capped(top: float) -> BinnedMagnitudeLaw:
    return BinnedMagnitudeLaw.gutenberg_richter(beta=BETA, m_ref=3.0, delta_m=0.1, m_top=top)


@pytest.mark.parametrize("alpha", [0.0, 1.0, BETA, 0.85 * BETA, 1.1 * BETA])
def test_weight_is_the_closed_form_for_either_sign_of_beta_minus_alpha(alpha: float) -> None:
    law = _capped(7.45)
    u, span = BETA - alpha, 4.5
    delta = 0.1 * np.arange(len(law.pmf))
    if u == 0.0:
        expected = span / (span - delta)
    else:
        expected = -np.expm1(-u * span) / (np.exp(-u * delta) - math.exp(-u * span))
    np.testing.assert_allclose(law.source_weight(alpha), expected, rtol=1e-10)


@pytest.mark.parametrize("arm", [*cap.ARMS])
def test_recorded_productivity_times_the_weight_is_the_whole(arm: str) -> None:
    """The identity the simulation samples, exact at every level and for every arm."""
    setup = cap.setup_for(arm)
    p = setup.law.probabilities()
    size = kappa(setup.parameters, np.arange(p.size), setup.law.delta_m)
    weight = setup.law.source_weight(setup.parameters.alpha)
    for level in range(p.size):
        recorded = float((p * size)[level:].sum()) * weight[level]
        assert recorded == pytest.approx(float(p @ size), rel=1e-12)


def test_the_soft_weight_does_the_same_and_reduces_to_the_hard_one() -> None:
    setup = cap.setup_for("soft")
    p, alpha = setup.law.probabilities(), setup.parameters.alpha
    size = kappa(setup.parameters, np.arange(p.size), setup.law.delta_m)
    detect = probit_detection(CompletenessCurve(coefficients=setup.curve, sigma=setup.sigma))
    raw = np.asarray([1.5, 3.0, 3.72, 5.1, 6.9])
    weight = detection_weight(raw, setup.law, alpha, detect)
    for c, w in zip(raw, weight, strict=True):
        kept = detect(setup.law.bin_centres() - c)
        assert float((p * kept) @ size) * w == pytest.approx(float(p @ size), rel=1e-12)
    assert weight[0] == pytest.approx(1.0, abs=1e-6)
    levels = np.asarray([0, 4, 11, 30])
    np.testing.assert_allclose(
        detection_weight(3.0 + 0.1 * levels, setup.law, alpha, hard_detection()),
        setup.law.source_weight(alpha)[levels],
        rtol=1e-12,
    )


def test_the_identity_does_not_need_a_hard_cap() -> None:
    """A tapered law (the form ADR-0080 proposes) gives finite weights by the same sum."""
    k = np.arange(60)
    lower, corner = 0.1 * k, 5.0
    survive = np.exp(-BETA * lower - 10 ** (1.5 * (lower - corner)) + 10 ** (-1.5 * corner))
    pmf = survive - np.append(survive[1:], 0.0)
    law = BinnedMagnitudeLaw(
        m_ref=3.0, delta_m=0.1, pmf=tuple(pmf / math.fsum(pmf)), kind="gutenberg-richter"
    )
    for alpha in (1.0, 1.1 * BETA):
        weight = law.source_weight(alpha)
        carried = law.productivity_tail(alpha)
        assert np.all(np.isfinite(weight))
        np.testing.assert_allclose(weight * carried, carried[0], rtol=1e-9)


def test_arms_share_one_branching_ratio() -> None:
    found = [
        branching_ratio(s.parameters, s.law.pmf, s.law.delta_m)
        for s in (cap.setup_for(a) for a in (*cap.ARMS, "soft"))
    ]
    np.testing.assert_allclose(found, found[0], rtol=1e-12)
    assert cap.setup_for("steep").parameters.alpha == pytest.approx(0.85 * BETA)


def test_spread_grows_without_limit_only_when_alpha_reaches_half_of_beta() -> None:
    caps = (3.0, 4.5, 6.0, 7.5)
    tame = [
        r["variance_of_direct_count"]
        for r in cap.offspring_moments(cap.setup_for("declared"), caps)
    ]
    steep = [
        r["variance_of_direct_count"] for r in cap.offspring_moments(cap.setup_for("steep"), caps)
    ]
    # Successive steps shrink by e^{(2 alpha - beta) 1.5} when alpha < beta / 2 and grow otherwise.
    assert np.all(np.diff(tame, 2) < 0.0)
    assert np.all(np.diff(steep, 2) > 0.0)
    assert steep[-1] > 100 * steep[1]


def test_issued_is_the_sum_over_forecasts_made_after_the_event() -> None:
    setup = cap.setup_for("declared")
    p, dm = setup.parameters, setup.law.delta_m
    starts = np.arange(setup.auxiliary_days, setup.end_days + 1e-9, cap.HORIZON_DAYS)
    days, bins = np.asarray([3.0, 100.0, 111.0, 795.0, 799.0]), np.asarray([4.0, 0.0, 20.0, 9.0, 1])
    expected = [
        sum(
            float(kappa(p, b, dm) * omori_mass(p, s - t, s - t + cap.HORIZON_DAYS))
            for s in starts
            if s >= t
        )
        for t, b in zip(days, bins, strict=True)
    ]
    np.testing.assert_allclose(cap.issued(p, setup, days, bins), expected, rtol=1e-9)
    assert expected[3] == 0.0, "the last forecast starts at day 790"


@pytest.mark.parametrize("arm", [*cap.ARMS])
def test_a_replicate_is_the_four_sums_written_out(arm: str) -> None:
    """Truth over every event of a stratum; the other three over its recorded rows alone."""
    setup = cap.setup_for(arm)
    law, alpha = setup.law, setup.parameters.alpha
    for index in range(40):
        cat = simulate(np.random.default_rng([cap.SEED, index]), setup)
        deep = cat.recorded & (cat.level > cap.JUDGED_SPLIT_BINS)
        if (deep & (cat.level < 20)).any() and (~cat.recorded).any():
            break
    else:  # pragma: no cover - the seed is fixed
        pytest.fail("no SYNTHETIC catalogue with a recorded row between one and two units up")
    # Hard thinning is a rule on levels, and the levels come from the recorded rows alone.
    np.testing.assert_array_equal(cat.recorded, cat.bin_index >= cat.level)
    kept = cat.recorded
    again = event_levels(
        cat.days[kept],
        3.0 + 0.1 * cat.bin_index[kept],
        curve=setup.curve,
        m_ref=3.0,
        delta_m=0.1,
        max_level=law.top_level,
    )
    np.testing.assert_array_equal(again, cat.level[kept])
    total = cap.issued(setup.parameters, setup, cat.days, cat.bin_index.astype(np.float64))
    p, k = law.probabilities(), np.arange(len(law.pmf))
    size = p * np.exp(alpha * k * 0.1)
    expected = np.zeros(8)
    for level, seen, value in zip(cat.level.tolist(), kept.tolist(), total.tolist(), strict=True):
        if level == 0:
            continue
        at = 0 if level <= 10 else 4
        expected[at] += value
        if seen:
            expected[at + 1] += value * size.sum() / size[level:].sum()
            expected[at + 2] += value
            expected[at + 3] += value * math.exp((BETA - alpha) * 0.1 * level)
    np.testing.assert_allclose(cap.replicate(arm, index)[:8], expected, rtol=1e-10)


def test_verdict_refuses_to_pass_what_it_cannot_resolve() -> None:
    truth = np.full(400, 100.0)
    noise = np.random.default_rng(0).normal(size=400)
    noise = (noise - noise.mean()) / noise.std(ddof=1)
    assert cap.ratio(truth + 1.0 * noise, truth)["verdict"] == "passes"
    assert cap.ratio(truth + 1.0 + 1.0 * noise, truth)["verdict"] == "fails"
    assert cap.ratio(truth + 100.0 * noise, truth)["verdict"] == "unresolved"
    # A gap both larger than the tolerance and clear of the noise fails, however large the noise.
    assert cap.ratio(truth - 40.0 + 100.0 * noise, truth)["verdict"] == "fails"
    assert cap.verdict(-0.0317, 0.0114) == "unresolved"


def test_chunks_resume_and_do_not_depend_on_where_they_start(tmp_path: Path) -> None:
    whole = np.load(cap.run_chunk("steep", 0, 3, tmp_path))
    np.testing.assert_array_equal(np.load(cap.run_chunk("steep", 2, 1, tmp_path))[0], whole[2])


def test_evidence_is_synthetic_and_its_verdicts_follow_the_rule_it_was_written_by() -> None:
    payload = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    assert payload["label"].startswith("SYNTHETIC")
    for arm in payload["arms"].values():
        for stratum in arm["issuance_over_truth_by_units_above_reference"].values():
            for row in stratum.values():
                resolved = 3.0 * row["standard_error"] <= 0.02
                near = abs(row["ratio"] - 1.0) <= min(0.02, 3.0 * row["standard_error"])
                expected = "unresolved" if not resolved else ("passes" if near else "fails")
                assert row["verdict"] == expected


def test_the_present_rule_changes_three_verdicts_of_the_evidence_and_none_of_the_weight() -> None:
    """The file is not edited. ADR-0079's table quotes the verdicts of the present rule."""
    payload = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    changed = {
        (name, stratum, column): cap.verdict(row["ratio"] - 1.0, row["standard_error"])
        for name, arm in payload["arms"].items()
        for stratum, columns in arm["issuance_over_truth_by_units_above_reference"].items()
        for column, row in columns.items()
        if cap.verdict(row["ratio"] - 1.0, row["standard_error"]) != row["verdict"]
    }
    assert changed == {
        ("steep", "beyond 1", "unweighted"): "fails",
        ("beyond", "beyond 1", "unweighted"): "fails",
        ("beyond", "beyond 1", "uncapped"): "fails",
    }

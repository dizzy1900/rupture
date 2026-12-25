"""The capped source weight (ADR-0079). Everything here is SYNTHETIC or arithmetic."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest

from rupture.domain.recorded_events import CompletenessCurve, MagnitudeLaw
from rupture.pipelines import synthetic_magnitude_cap as cap
from rupture.scoring.recorded_event.kernels import branching_ratio, kappa
from rupture.scoring.recorded_event.model import (
    detection_weight,
    hard_detection,
    probit_detection,
)
from tests.unit.catalogs.conftest import REPO_ROOT

EVIDENCE = REPO_ROOT / "docs" / "evidence" / "magnitude_cap_synthetic.json"
BETA = math.log(10.0)


def _capped(top: float) -> MagnitudeLaw:
    return MagnitudeLaw.gutenberg_richter(beta=BETA, m_ref=3.0, delta_m=0.1, m_top=top)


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
    law = MagnitudeLaw(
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


def test_verdict_refuses_to_pass_what_it_cannot_resolve() -> None:
    truth = np.full(400, 100.0)
    noise = np.random.default_rng(0).normal(size=400)
    noise = (noise - noise.mean()) / noise.std(ddof=1)
    assert cap.ratio(truth + 1.0 * noise, truth)["verdict"] == "passes"
    assert cap.ratio(truth + 1.0 + 1.0 * noise, truth)["verdict"] == "fails"
    assert cap.ratio(truth + 100.0 * noise, truth)["verdict"] == "unresolved"


def test_chunks_resume_and_do_not_depend_on_where_they_start(tmp_path: Path) -> None:
    whole = np.load(cap.run_chunk("steep", 0, 3, tmp_path))
    np.testing.assert_array_equal(np.load(cap.run_chunk("steep", 2, 1, tmp_path))[0], whole[2])


def test_evidence_is_synthetic_and_its_verdicts_follow_its_rule() -> None:
    payload = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    assert payload["label"].startswith("SYNTHETIC")
    for arm in payload["arms"].values():
        for stratum in arm["issuance_over_truth_by_units_above_reference"].values():
            for row in stratum.values():
                resolved = 3.0 * row["standard_error"] <= 0.02
                near = abs(row["ratio"] - 1.0) <= min(0.02, 3.0 * row["standard_error"])
                expected = "unresolved" if not resolved else ("passes" if near else "fails")
                assert row["verdict"] == expected

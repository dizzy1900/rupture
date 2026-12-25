"""The completeness-curve estimator, on SYNTHETIC catalogues and on one real slice (Landers)."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest
from scipy.special import ndtr

from rupture.domain.completeness import HELMSTETTER_2006, StaiCoefficients
from rupture.domain.recorded_events import MagnitudeLaw, event_levels
from rupture.pipelines import completeness_curve_fit as ccf
from rupture.pipelines import completeness_curve_run as ccr
from rupture.pipelines import completeness_curve_synthetic as ccs
from rupture.pipelines import recorded_event_data as red
from tests.unit.catalogs.conftest import FIXTURES, REPO_ROOT

EVIDENCE = REPO_ROOT / "docs" / "evidence" / "completeness_curve_comcat25.json"
SYNTHETIC_EVIDENCE = REPO_ROOT / "docs" / "evidence" / "completeness_curve_synthetic.json"


@pytest.fixture(scope="module")
def landers() -> red.RecordedRows:
    catalog = red.load_before_cut("ComCat_25", offline_fixtures=FIXTURES)
    region = red.benchmark_region("ComCat_25")
    return red.to_rows(catalog, region, "ComCat_25", datetime(1971, 1, 1, tzinfo=UTC))


@pytest.fixture(scope="module")
def law() -> MagnitudeLaw:
    return MagnitudeLaw.gutenberg_richter(beta=2.3, m_ref=2.5, delta_m=0.1, m_top=8.95)


def test_levels_agree_with_the_scoring_domain(landers: red.RecordedRows, law: MagnitudeLaw) -> None:
    for offset, decay in ((4.5, 0.75), (3.6, 1.25), (1.0, 0.5)):
        curve = StaiCoefficients(offset=offset, decay=decay, citation="test")
        ours = ccf.snapped_level(
            ccf.raw_curve(landers, offset, decay, m_ref=2.5), m_ref=2.5, delta_m=0.1, top=64
        )
        theirs = event_levels(
            landers.days, landers.magnitudes, curve=curve, m_ref=2.5, delta_m=0.1, max_level=64
        )
        np.testing.assert_array_equal(ours, theirs)


def test_a_radius_that_holds_everything_changes_nothing(landers: red.RecordedRows) -> None:
    whole = ccf.raw_curve(landers, 3.6, 1.25, m_ref=2.5)
    near = ccf.raw_curve(landers, 3.6, 1.25, m_ref=2.5, radius_km=25_000.0)
    np.testing.assert_allclose(near, whole, atol=1e-12)
    assert np.all(ccf.raw_curve(landers, 3.6, 1.25, m_ref=2.5, radius_km=5.0) <= whole + 1e-12)


def test_likelihood_against_the_formula_written_out(
    landers: red.RecordedRows, law: MagnitudeLaw
) -> None:
    """Tabulated on a 0.01 grid of the curve, so rows agree to the grid's error and no better."""
    sigma, z = 0.4, 2.0
    raw = np.round(ccf.raw_curve(landers, 3.6, 1.25, m_ref=2.5), 2)
    p = law.probabilities()
    expected = 0.0
    for c, k_i in zip(raw, landers.bin_index, strict=True):

        def detect(k: int, c: float = float(c)) -> float:
            x = (2.5 + 0.1 * k - c + z * sigma) / sigma
            return 0.5 * math.erfc(-x / math.sqrt(2.0))

        whole = sum(p[k] * detect(k) for k in range(p.size))
        expected += math.log(detect(int(k_i)) / whole)
    n = len(landers)
    surface = ccf.likelihood_surface(
        landers,
        np.ones(n, dtype=bool),
        ccf.detection_tables(law, np.asarray([sigma])),
        law=law,
        a_values=np.asarray([3.6]),
        b_values=np.asarray([1.25]),
        block=np.arange(n) // 50,
        n_blocks=6,
    )
    assert surface.shape == (1, 1, 1, 6)
    assert float(surface.sum()) == pytest.approx(expected, rel=1e-5)


@pytest.mark.parametrize("shape", ["step", "proportional"])
def test_no_change_of_slope_scores_zero(law: MagnitudeLaw, shape: str) -> None:
    assert np.abs(ccf.tilt_tables(law, np.asarray([0.0]), shape)).max() < 1e-12
    # Certain detection is also the quiet-time law.
    far_below = ccf.detection_tables(law, np.asarray([0.05]))[0, 0]
    assert np.abs(far_below).max() < 1e-12


def test_tilt_tables_are_normalised(law: MagnitudeLaw) -> None:
    p = law.probabilities()
    for shape in ("step", "proportional"):
        table = ccf.tilt_tables(law, np.asarray([-1.5, 0.7]), shape)
        np.testing.assert_allclose(np.exp(table) @ p, 1.0, rtol=1e-10)
    table = ccf.detection_tables(law, np.asarray([0.3, 1.0]), tilt=-0.4)
    np.testing.assert_allclose(np.exp(table) @ p, 1.0, rtol=1e-10)


def test_quiet_time_ignores_the_row_itself_and_the_future() -> None:
    days = np.asarray([0.0, 1.0, 2.9, 3.1, 40.0, 40.0, 60.0, 71.0])
    mags = np.asarray([4.0, 3.0, 3.0, 3.0, 5.5, 3.0, 3.0, 3.0])
    np.testing.assert_array_equal(
        ccf.quiet_rows(days, mags), [True, False, False, True, True, True, False, True]
    )


def test_resamples_keep_the_number_of_blocks() -> None:
    for length in ccf.BLOCK_LENGTHS:
        counts = ccf.circular_block_counts(109, length, 50, np.random.default_rng(1))
        assert np.all(counts.sum(axis=1) == 109)


# --------------------------------------------------------------------------- checks, SYNTHETIC
def _thinned(r: float, seed: int, law: MagnitudeLaw) -> ccf.Judged:
    """SYNTHETIC rows at level 8 whose events below the curve survive with probability ``r``."""
    rng = np.random.default_rng(seed)
    bins = rng.choice(law.top_level + 1, size=20_000, p=law.probabilities())
    keep = (bins >= 8) | (rng.random(bins.size) < r)
    bins = bins[keep]
    return ccf.Judged(
        raw=np.full(bins.size, 3.3),
        level=np.full(bins.size, 8),
        bin_index=bins,
        block=np.sort(rng.integers(0, 40, bins.size)),
        n_blocks=40,
    )


@pytest.mark.parametrize("r", [0.2, 0.5, 0.9])
def test_retention_returns_the_share_that_was_kept(r: float, law: MagnitudeLaw) -> None:
    found = ccf.retention(_thinned(r, 3, law), law, seed=1)
    assert found["value"] == pytest.approx(r, abs=0.04)
    assert found["lower"] - 0.02 <= r <= found["upper"] + 0.02


def test_checks_pass_on_the_law_that_made_the_rows_and_see_a_curve_that_is_too_low(
    law: MagnitudeLaw,
) -> None:
    rng = np.random.default_rng(5)
    sigma, n = 0.4, 60_000
    raw = rng.uniform(2.6, 4.0, n)
    bins = rng.choice(law.top_level + 1, size=n, p=law.probabilities())
    margin = 2.5 + 0.1 * bins - raw
    keep = rng.random(n) < ndtr((margin + 2.0 * sigma) / sigma)
    raw, bins = raw[keep], bins[keep]

    def judged(shift: float) -> ccf.Judged:
        return ccf.Judged(
            raw=raw + shift,
            level=ccf.snapped_level(raw + shift, m_ref=2.5, delta_m=0.1, top=64),
            bin_index=bins,
            block=np.arange(bins.size) * 40 // bins.size,
            n_blocks=40,
        )

    good = judged(0.0)
    assert ccf.first_bin_check(good, law, seed=1)["value"] == pytest.approx(1.0, abs=0.07)
    assert ccf.count_below_check(good, law, sigma, seed=1)["value"] == pytest.approx(1.0, abs=0.1)
    assert abs(ccf.tilt_above(good, law, seed=1)["value"]) < 0.05
    low = judged(-0.9)
    assert ccf.first_bin_check(low, law, seed=1)["value"] < 0.8
    assert ccf.count_below_check(low, law, sigma, seed=1)["value"] < 0.8


def test_a_changed_b_value_above_the_curve_is_seen(law: MagnitudeLaw) -> None:
    rng = np.random.default_rng(6)
    flat = MagnitudeLaw.gutenberg_richter(beta=1.84, m_ref=2.5, delta_m=0.1, m_top=8.95)
    bins = rng.choice(65, size=8000, p=flat.probabilities())
    judged = ccf.Judged(
        raw=np.full(8000, 2.9),
        level=np.full(8000, 4),
        bin_index=bins,
        block=np.arange(8000) // 200,
        n_blocks=40,
    )
    assert ccf.tilt_above(judged, law, seed=1)["value"] == pytest.approx(-0.2, abs=0.06)
    right = ccf.changed_b_above(judged, np.full(8000, -0.46), law, seed=1)
    wrong = ccf.changed_b_above(judged, np.full(8000, 0.46), law, seed=1)
    assert right["lower"] > 0.0 > wrong["upper"]
    assert ccf.changed_b_above(judged, np.zeros(8000), law, seed=1)["value"] == pytest.approx(0.0)


def test_thinning_rule_uses_the_larger_of_the_floor_and_three_errors() -> None:
    entries = [
        {"bins": 1.0, "value": 1.015, "standard_error": 0.001},
        {"bins": 2.0, "value": 1.10, "standard_error": 0.04},
        {"bins": 3.0, "value": 0.85, "standard_error": 0.04},
    ]
    assert ccf.outside_thinning_rule(entries) == [3.0]


def test_reading_a_curve_at_another_z_is_the_same_detection_law() -> None:
    point = ccf.CurvePoint(3.6, 1.25, 0.65)
    for z in (1.0, 3.0):
        moved = point.at_z(z)
        assert moved.height(1.0) - z * 0.65 == pytest.approx(point.height(1.0) - 2.0 * 0.65)
    declared = ccf.CurvePoint(*ccf.HELMSTETTER_POINT, 0.25).coefficients()
    assert (declared.offset, declared.decay) == (HELMSTETTER_2006.offset, HELMSTETTER_2006.decay)


def test_the_changed_b_world_loses_nothing_and_the_other_loses_some() -> None:
    rng = np.random.default_rng(8)
    days = np.concatenate(([1.0], 1.0 + np.sort(rng.random(400)) * 0.2))
    bins = np.concatenate(([45], rng.integers(0, 10, 400))).astype(np.int64)
    kept, same = ccs.observe(np.random.default_rng(1), days, bins, "missed")
    assert kept[0]
    assert 0 < kept.sum() < 401
    np.testing.assert_array_equal(same, bins)
    kept, changed = ccs.observe(np.random.default_rng(1), days, bins, "changed-b")
    assert kept.all()
    assert not np.array_equal(changed, bins)


# --------------------------------------------------------------------------- the committed evidence
def test_evidence_was_read_before_the_cut_and_a_refused_curve_stays_refused(
    tmp_path: Path,
) -> None:
    payload = ccr._read(EVIDENCE)
    assert payload["dataset"]["read_before"] == red.WORKFLOW_READ_END.isoformat()
    assert payload["estimate-fit"]["targets"][1] == red.FIT_END.isoformat()
    rules = payload["check"]["fitted_curve"]["score fold"]["rules"]
    assert rules["accepted"] == all(v for k, v in rules.items() if k != "accepted")
    curve = ccr.read_curve(EVIDENCE, refused=not rules["accepted"])
    assert curve.fitted_before == red.FIT_END
    assert curve.band_low is not None
    assert curve.band_high is not None
    assert curve.band_low.offset > curve.coefficients.offset > curve.band_high.offset
    payload["check"]["fitted_curve"]["score fold"]["rules"]["accepted"] = False
    refused = tmp_path / "refused.json"
    ccr._write(refused, payload)
    with pytest.raises(ValueError, match="failed its acceptance rules"):
        ccr.read_curve(refused)


def test_synthetic_evidence_is_labelled() -> None:
    assert ccr._read(SYNTHETIC_EVIDENCE)["label"].startswith("SYNTHETIC")

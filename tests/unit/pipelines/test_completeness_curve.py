"""The completeness-curve estimator, on SYNTHETIC catalogues. The only real numbers are evidence."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest
from scipy.special import ndtr

from rupture.domain.completeness import HELMSTETTER_2006, StaiCoefficients
from rupture.domain.recorded_events import BinnedMagnitudeLaw, event_levels, snapped_levels
from rupture.pipelines import completeness_curve_fit as ccf
from rupture.pipelines import completeness_curve_run as ccr
from rupture.pipelines import completeness_curve_synthetic as ccs
from rupture.pipelines import recorded_event_data as red
from tests.unit.catalogs.conftest import REPO_ROOT

EVIDENCE = REPO_ROOT / "docs" / "evidence" / "completeness_curve_comcat25.json"
SYNTHETIC_EVIDENCE = REPO_ROOT / "docs" / "evidence" / "completeness_curve_synthetic.json"


@pytest.fixture(scope="module")
def law() -> BinnedMagnitudeLaw:
    return BinnedMagnitudeLaw.gutenberg_richter(beta=2.3, m_ref=2.5, delta_m=0.1, m_top=8.95)


def test_levels_agree_with_the_scoring_domain(
    rows: red.RecordedRows, law: BinnedMagnitudeLaw
) -> None:
    for offset, decay in ((4.5, 0.75), (3.6, 1.25), (1.0, 0.5)):
        curve = StaiCoefficients(offset=offset, decay=decay, citation="test")
        ours = snapped_levels(
            ccf.raw_curve(rows, offset, decay, m_ref=2.5), m_ref=2.5, delta_m=0.1, max_level=64
        )
        theirs = event_levels(
            rows.days, rows.magnitudes, curve=curve, m_ref=2.5, delta_m=0.1, max_level=64
        )
        np.testing.assert_array_equal(ours, theirs)


def test_a_radius_that_holds_everything_changes_nothing(rows: red.RecordedRows) -> None:
    whole = ccf.raw_curve(rows, 3.6, 1.25, m_ref=2.5)
    near = ccf.raw_curve(rows, 3.6, 1.25, m_ref=2.5, radius_km=25_000.0)
    np.testing.assert_allclose(near, whole, atol=1e-12)
    assert np.all(ccf.raw_curve(rows, 3.6, 1.25, m_ref=2.5, radius_km=5.0) <= whole + 1e-12)


def test_likelihood_against_the_formula_written_out(
    rows: red.RecordedRows, law: BinnedMagnitudeLaw
) -> None:
    """Tabulated on a 0.01 grid of the curve, so rows agree to the grid's error and no better."""
    sigma, z = 0.4, 2.0
    raw = np.round(ccf.raw_curve(rows, 3.6, 1.25, m_ref=2.5), 2)
    p = law.probabilities()
    expected = 0.0
    for c, k_i in zip(raw, rows.bin_index, strict=True):

        def detect(k: int, c: float = float(c)) -> float:
            x = (2.5 + 0.1 * k - c + z * sigma) / sigma
            return 0.5 * math.erfc(-x / math.sqrt(2.0))

        whole = sum(p[k] * detect(k) for k in range(p.size))
        expected += math.log(detect(int(k_i)) / whole)
    n = len(rows)
    surface = ccf.likelihood_surface(
        rows,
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
def test_no_change_of_slope_scores_zero(law: BinnedMagnitudeLaw, shape: str) -> None:
    assert np.abs(ccf.tilt_tables(law, np.asarray([0.0]), shape)).max() < 1e-12
    # Certain detection is also the quiet-time law.
    far_below = ccf.detection_tables(law, np.asarray([0.05]))[0, 0]
    assert np.abs(far_below).max() < 1e-12


def test_tilt_tables_are_normalised(law: BinnedMagnitudeLaw) -> None:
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
def _thinned(r: float, seed: int, law: BinnedMagnitudeLaw) -> ccf.Judged:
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
def test_retention_returns_the_share_that_was_kept(r: float, law: BinnedMagnitudeLaw) -> None:
    found = ccf.retention(_thinned(r, 3, law), law, seed=1)
    assert found["value"] == pytest.approx(r, abs=0.04)
    assert found["lower"] - 0.02 <= r <= found["upper"] + 0.02


def test_checks_pass_on_the_law_that_made_the_rows_and_see_a_curve_that_is_too_low(
    law: BinnedMagnitudeLaw,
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
            level=snapped_levels(raw + shift, m_ref=2.5, delta_m=0.1, max_level=64),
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


def test_the_count_below_is_not_pulled_to_one_by_the_rows_it_counts(
    law: BinnedMagnitudeLaw,
) -> None:
    """Under a law that expects nearly every event to be recorded, 60 % of those below are gone.

    Anchored on the events above the curve the check reads about 0.4. The estimator withdrawn from
    ``baseline_discrimination`` spreads the expectation over every recorded row, the depleted ones
    included, and would report 0.8: it cannot fail a curve by much, whatever is missing.
    """
    judged, sigma = _thinned(0.4, 3, law), 2.0
    found = ccf.count_below_check(judged, law, sigma, seed=1)
    p, k = law.probabilities(), np.arange(65)
    kept = ndtr((2.5 + 0.1 * k - 3.3 + 2.0 * sigma) / sigma) * p
    assert found["value"] == pytest.approx(
        0.4 * (p[:8].sum() / p[8:].sum()) / (kept[:8].sum() / kept[8:].sum()), abs=0.03
    )
    assert found["value"] < 0.5
    below = judged.bin_index < 8
    assert below.sum() / (below.size * kept[:8].sum() / kept.sum()) > 0.75


def test_a_changed_b_value_above_the_curve_is_seen(law: BinnedMagnitudeLaw) -> None:
    rng = np.random.default_rng(6)
    flat = BinnedMagnitudeLaw.gutenberg_richter(beta=1.84, m_ref=2.5, delta_m=0.1, m_top=8.95)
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


# --------------------------------------------------------------------------- the machinery, by hand
def _by_hand(level: int, bins: list[int], **changes: object) -> ccf.Judged:
    n = len(bins)
    return ccf.Judged(
        raw=np.full(n, 2.5 + 0.1 * level),
        level=np.full(n, level),
        bin_index=np.asarray(bins),
        block=np.arange(n) % 2,
        n_blocks=2,
        **changes,  # type: ignore[arg-type]
    )


FOUR_BINS = BinnedMagnitudeLaw(
    m_ref=2.5, delta_m=0.1, pmf=(0.4, 0.3, 0.2, 0.1), kind="gutenberg-richter"
)


def test_thinning_gaps_are_the_shares_counted_by_hand() -> None:
    """Ten quiet rows (2, 3, 3, 2 by bin) and eight at or above level 1 (4, 2, 2)."""
    quiet = _by_hand(0, [0, 0, 1, 1, 1, 2, 2, 2, 3, 3], law_is_earlier=True)
    gaps = ccf.thinning_gaps(quiet, np.ones(10, dtype=bool), FOUR_BINS, seed=1)["quiet"]
    assert [g["bins"] for g in gaps] == [1.0, 2.0, 3.0]
    assert [g["value"] for g in gaps] == pytest.approx([0.8 / 0.6, 0.5 / 0.3, 0.2 / 0.1])
    raised = _by_hand(1, [0, 0, 1, 1, 1, 1, 2, 2, 3, 3], law_is_earlier=True)
    gaps = ccf.thinning_gaps(raised, np.ones(10, dtype=bool), FOUR_BINS, seed=1)[
        "raised_above_curve"
    ]
    assert [g["value"] for g in gaps[:2]] == pytest.approx([4 / (8 * 0.5), 2 / (8 / 6)])
    assert gaps[2]["expected"] == 0.0, "no magnitude lies three bins above level 1"
    found = [{"value": 1.1, "lower": 0.7, "upper": 1.2}, {"value": 0.8, "lower": 0.75, "upper": 1}]
    assert ccf.largest_gap(found) == pytest.approx({"point": 0.2, "upper_bound": 0.3})


def test_a_law_is_not_judged_on_the_rows_it_was_fitted_to(rows: red.RecordedRows) -> None:
    point = ccf.CurvePoint(3.6, 1.25, 0.65)
    start = rows.day_of(datetime(1992, 1, 1, tzinfo=UTC))
    quiet = np.ones(len(rows), dtype=bool)
    for year, allowed in ((1992, True), (1993, False)):
        law = BinnedMagnitudeLaw.from_quiet_training(
            rows.bin_index,
            m_ref=2.5,
            delta_m=0.1,
            m_top=8.95,
            min_tail_count=100,
            fitted_before=datetime(year, 1, 1, tzinfo=UTC),
        )
        judged = ccf.judge(rows, law, point, start, start + 365.0)
        assert judged.law_is_earlier is allowed
        if allowed:
            assert ccf.thinning_gaps(judged, quiet, law, seed=1)["quiet"]
        else:
            with pytest.raises(ValueError, match="fitted on the period"):
                ccf.thinning_gaps(judged, quiet, law, seed=1)


def _peaked(at: list[tuple[int, int, int]]) -> np.ndarray:
    """A (4, 5, 6) surface with one block per entry, each largest at its own grid point."""
    surface = np.zeros((4, 5, 6, len(at)), dtype=np.float32)
    for block, (i, j, k) in enumerate(at):
        surface[i, j, k, block] = 1.0
    return surface


A4, B5, S6 = np.arange(1.0, 5.0), np.arange(1.0, 6.0) / 4.0, np.arange(1.0, 7.0) / 10.0


@pytest.mark.parametrize(
    ("peak", "interior"),
    [((1, 2, 3), True)]
    + [((i, 2, 3), False) for i in (0, 3)]
    + [((1, j, 3), False) for j in (0, 4)]
    + [((1, 2, k), False) for k in (0, 5)],
)
def test_a_maximum_on_any_edge_of_the_grid_is_not_interior(
    peak: tuple[int, int, int], interior: bool
) -> None:
    point, value, inside = ccf.maximise(_peaked([peak, peak]), A4, B5, S6)
    assert (point.offset, point.decay, point.sigma) == (A4[peak[0]], B5[peak[1]], S6[peak[2]])
    assert value == 2.0
    assert inside is interior


def test_bootstrap_draws_follow_the_blocks_and_intervals_follow_the_draws() -> None:
    same = ccf.bootstrap_curve(_peaked([(1, 2, 3)] * 9), A4, B5, S6, seed=1, resamples=100)
    assert set(same) == set(ccf.BLOCK_LENGTHS)
    for draws in same.values():
        np.testing.assert_array_equal(draws, np.tile([2.0, 0.75, 0.4], (100, 1)))
    # Two of three blocks prefer one point: with single blocks it wins 20 of 27 resamples.
    split = _peaked([(1, 2, 3), (1, 2, 3), (2, 1, 1)])
    share = np.mean(ccf.bootstrap_curve(split, A4, B5, S6, seed=1, resamples=2000)[1][:, 0] == 2.0)
    assert share == pytest.approx(20 / 27, abs=0.04)
    offsets = np.linspace(3.0, 4.0, 1001)
    draws = np.column_stack((offsets, np.full(1001, 1.0), np.full(1001, 0.5)))
    narrow = np.column_stack((np.full(1001, 3.5), np.full(1001, 1.0), np.full(1001, 0.5)))
    found = ccf.curve_uncertainty({1: narrow, 3: draws})
    assert (found["offset"]["lower"], found["offset"]["upper"]) == pytest.approx((3.025, 3.975))
    assert found["offset"]["block_length"] == 3.0, "the widest block length is the one reported"
    assert found["height at 1 day"]["upper"] == pytest.approx(-3.025)
    assert found["height at 1 hour"]["upper"] == pytest.approx(-3.025 + math.log10(24.0))
    assert found["50 % height at 1 day"]["upper"] == pytest.approx(-4.025)


def test_acceptance_limits_are_the_declared_ones_and_each_can_fail() -> None:
    """A limit moved to let a curve pass must show up as an edit here."""
    assert ccf.FIRST_BIN_LIMITS == (0.90, 1.10)
    assert ccf.COUNT_BELOW_LIMITS == (0.80, 1.25)
    assert ccf.DELTA_B_LIMIT == 0.1
    assert ccf.Z_LIMIT == 3.0
    assert ccf.THINNING_FLOOR == 0.02
    assert ccf.DESIGN_RETENTION_LIMIT == 0.5

    def accepted(
        interior: bool = True, first: float = 1.0, se: float = 1.0, below: float = 1.0, b: float = 0
    ) -> bool:
        return ccf.acceptance(
            interior, {"value": first, "standard_error": se}, {"value": below}, {"value": b}
        )["accepted"]

    assert accepted()
    assert accepted(first=1.09, below=1.24, b=-0.09)
    assert not accepted(interior=False)
    assert not accepted(first=1.09, se=0.02)
    for first in (0.89, 1.11):
        assert not accepted(first=first)
    for below in (0.79, 1.26):
        assert not accepted(below=below)
    for b in (-0.11, 0.11):
        assert not accepted(b=b)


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
    for which in ("fitted_curve", "declared_curve"):
        for period, found in payload["check"][which].items():
            again = ccf.acceptance(
                found["rules"]["grid_maximum_interior"],
                found["first_bin_at_curve"],
                found["count_below_curve_anchored_above"],
                found["delta_b_above_curve"],
            )
            assert again == found["rules"], (which, period)
    assert payload["check"]["fitted_curve"]["score fold"]["rules"]["accepted"]
    curve = ccr.read_curve(EVIDENCE)
    point = payload["estimate-fit"]["point"]
    assert (curve.coefficients.offset, curve.sigma) == (point["offset"], point["sigma"])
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

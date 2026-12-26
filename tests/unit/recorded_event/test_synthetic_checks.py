"""The SYNTHETIC generator and the engine's acceptance checks, on a few seeded replicates.

The acceptance thresholds (200 and 2,000 catalogues) are applied in the committed evidence file,
``docs/evidence/recorded_event_engine_checks.json``. What is asserted here is that the generator
is what it says, that the checks run and are labelled, and that a calibrated intensity passes a
calibration check that a wrong one fails.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from scipy.stats import kstest

from rupture.domain.recorded_events import event_levels, event_raw_curve
from rupture.pipelines import recorded_event_checks as checks
from rupture.scoring.recorded_event.model import all_source_intensity
from rupture.scoring.recorded_event.score import evaluate, time_rescaling_residuals
from rupture.scoring.recorded_event.synthetic import (
    SyntheticCatalogue,
    SyntheticSetup,
    default_setup,
    simulate,
)

from .conftest import SMALL, small_setup


def test_the_generator_keeps_what_its_detection_law_says(
    hard_catalogue: SyntheticCatalogue,
    soft_catalogue: SyntheticCatalogue,
    complete_catalogue: SyntheticCatalogue,
) -> None:
    for cat in (hard_catalogue, soft_catalogue, complete_catalogue):
        setup = cat.setup
        assert np.all(np.diff(cat.days) >= 0.0)
        assert np.all(setup.geometry.contains(cat.lon, cat.lat))
        assert cat.days.max() < setup.end_days
        assert cat.complete().dataset.startswith("SYNTHETIC")
        assert cat.as_recorded().dataset.startswith("SYNTHETIC")
        # The level and raw curve each event was judged by come from recorded rows before it.
        rec = cat.as_recorded()
        mags = setup.law.m_ref + setup.law.delta_m * rec.bin_index
        again = event_levels(
            rec.days,
            mags,
            curve=setup.curve,
            m_ref=setup.law.m_ref,
            delta_m=setup.law.delta_m,
            max_level=setup.law.top_level,
        )
        assert np.array_equal(again, rec.level)
        raw = event_raw_curve(rec.days, mags, curve=setup.curve, m_ref=setup.law.m_ref)
        assert np.allclose(raw, rec.raw_curve, rtol=0.0, atol=1e-12)
    hard, soft, complete = hard_catalogue, soft_catalogue, complete_catalogue
    assert not np.any(hard.recorded & (hard.bin_index < hard.level))
    assert np.array_equal(hard.recorded, hard.bin_index >= hard.level)
    assert np.any(soft.recorded & (soft.bin_index < soft.level))
    assert np.any(~soft.recorded)
    assert np.all(complete.recorded)
    assert np.any(complete.bin_index < complete.level), "the curve still declares a domain"


def test_a_setup_refuses_an_inconsistent_detection_law() -> None:
    base = default_setup()
    with pytest.raises(ValueError, match="sigma must be positive"):
        default_setup("soft")
    with pytest.raises(ValueError, match="sigma must be positive"):
        default_setup("hard", sigma=0.2)
    with pytest.raises(ValueError, match="auxiliary_days"):
        SyntheticSetup(
            parameters=base.parameters,
            law=base.law,
            curve=base.curve,
            geometry=base.geometry,
            auxiliary_days=10.0,
            end_days=5.0,
        )


def test_the_same_seed_gives_the_same_catalogue() -> None:
    setup = small_setup("soft", sigma=0.2)
    a = simulate(np.random.default_rng([1, 2]), setup)
    b = simulate(np.random.default_rng([1, 2]), setup)
    assert a.days.tobytes() == b.days.tobytes()
    assert a.recorded.tobytes() == b.recorded.tobytes()


def test_the_all_source_intensity_is_calibrated_and_a_halved_one_is_not() -> None:
    """Compensator over count and time-rescaling, pooled over 16 small SYNTHETIC catalogues."""
    setup = small_setup("hard")
    model = all_source_intensity(setup.parameters)
    counts, expected, residuals = [], [], []
    for index in range(16):
        cat = simulate(np.random.default_rng([20261230, index]), setup)
        full, steps = cat.complete(), cat.steps()
        table = evaluate(
            model,
            full,
            setup.law,
            steps,
            setup.geometry,
            [setup.window],
            options=SMALL,
            compensator_only=True,
        )
        counts.append(table.n_targets)
        expected.append(float(table.compensator().sum()))
        residuals.append(
            time_rescaling_residuals(
                model, full, setup.law, steps, setup.geometry, setup.window, options=SMALL
            )
        )
    n, c = np.asarray(counts, dtype=np.float64), np.asarray(expected)
    stat = checks._ratio(c, n)
    assert abs(stat["value"] - 1.0) < 4.0 * stat["standard_error"]
    assert stat["standard_error"] < 0.05
    pooled = np.concatenate(residuals)
    assert pooled.size > 1500
    assert kstest(pooled, "expon").pvalue > 0.01
    assert kstest(0.5 * pooled, "expon").pvalue < 1e-12, "the same test must reject half the rate"
    assert pooled.mean() == pytest.approx(1.0, abs=0.06)


def test_replicates_and_their_summary_are_labelled_synthetic(tmp_path: Path) -> None:
    out = tmp_path / "chunks"

    def run(arm: str, first: int, count: int) -> int:
        return checks.main(
            ["run", "--arm", arm, "--first", str(first), "--count", str(count), "--out", str(out)]
        )

    for arm in ("hard", "soft", "none", "bias"):
        assert run(arm, 0, 2) == 0
    assert run("bias", 2, 1) == 0
    assert run("bias", 2, 1) == 0  # a chunk that exists is not recomputed
    evidence = tmp_path / "evidence.json"
    assert checks.main(["summarise", "--chunks", str(out), "--out", str(evidence)]) == 0
    summary = json.loads(evidence.read_text())
    assert summary["label"] == "SYNTHETIC"
    assert summary["replicates"] == {"bias": 3, "hard": 2, "none": 2, "soft": 2}
    assert summary["numerical_checks"] == {}
    assert summary["seed"] == checks.SEED
    hard = summary["hard_thinning_true_parameters"]
    assert hard["share_of_events_missed"] > 0.05
    assert hard["pc_2_known_size"]["expected_gain_per_event"] > 0.0
    assert "passed" in hard["test_17_all_source_compensator_over_count"]
    assert set(hard["weight_controls"]) >= {"E1-shuffled", "E1-inverse", "E1-eta-0.5"}
    soft = summary["soft_thinning_true_parameters"]
    assert soft["recorded_rows_below_curve_per_target"] > 0.0
    assert "E1s_over_E0" in soft
    assert "test_19_plug_in_bias" in summary
    # An overlapping chunk is refused rather than double-counted.
    (out / "duplicate.json").write_text((out / "bias-00002-00001.json").read_text())
    assert checks.main(["summarise", "--chunks", str(out), "--out", str(evidence)]) == 2


def test_thresholds_are_the_specifications() -> None:
    """These constants are acceptance thresholds. Changing one to pass a run is the thing the
    project forbids; this test makes such a change show up in review as a test edit."""
    assert checks.CALIBRATION_TOLERANCE == 0.01
    assert checks.Z_LIMIT == 3.0
    assert checks.KS_REJECTION_RANGE == (0.02, 0.09)
    assert checks.PLUG_IN_TOLERANCE == 0.02
    assert checks.PC1_MINIMUM_GAIN == 0.03
    assert checks.PC2_RELATIVE_TOLERANCE == 0.15
    assert checks.RAISED_SCALE == 0.5
    assert checks.HELD_OUT_TOLERANCE == 0.005
    assert checks.RECOVERY_MINIMUM == 0.5
    assert checks.SEED == 20261227

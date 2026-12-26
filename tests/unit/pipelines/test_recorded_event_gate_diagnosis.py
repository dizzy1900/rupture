"""The diagnosis of ADR-0078's open gates, on SYNTHETIC catalogues: its tools do what they say."""

from __future__ import annotations

import dataclasses
from typing import Any

import numpy as np
import pytest

from rupture.pipelines import recorded_event_checks as checks
from rupture.pipelines import recorded_event_gate_diagnosis as diagnosis
from rupture.scoring.recorded_event.model import all_source_intensity
from rupture.scoring.recorded_event.score import evaluate, source_kernel_mass
from rupture.scoring.recorded_event.synthetic import SyntheticCatalogue, default_setup, simulate


@pytest.fixture(scope="module")
def catalogue() -> SyntheticCatalogue:
    setup = dataclasses.replace(default_setup("hard"), auxiliary_days=40.0, end_days=240.0)
    for index in range(100):
        cat = simulate(np.random.default_rng([7, index]), setup)
        if int(np.sum(~cat.recorded)) >= 30:
            return cat
    msg = "no SYNTHETIC catalogue with 30 missed events"
    raise RuntimeError(msg)


def test_the_filter_given_the_missed_events_is_the_all_source_model(
    catalogue: SyntheticCatalogue, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With the truth in every particle the filter must return the engine's all-source score."""
    cat = catalogue
    particles = 3

    def truth(_rng: Any, tables: Any, _hidden: Any, _rows: Any, **kwargs: Any) -> Any:
        lo, hi = kwargs["span"]
        row = np.flatnonzero(~cat.recorded & (cat.days > lo) & (cat.days <= hi))
        assert np.all(cat.bin_index[row] < kwargs["level"])
        row = np.repeat(row, particles)
        owner = np.arange(row.size) % particles
        bins = cat.bin_index[row]
        carried = tables.kappa[bins] * tables.mass_inside(cat.lon[row], cat.lat[row], bins)
        zero = np.zeros(row.size)
        return diagnosis._Hidden(
            owner, cat.days[row], cat.lon[row], cat.lat[row], bins, carried, zero
        )

    monkeypatch.setattr(diagnosis, "_missed_between", truth)
    mine = diagnosis.filtered_score(np.random.default_rng(1), cat, particles)
    setup = cat.setup
    table = evaluate(
        all_source_intensity(setup.parameters),
        cat.complete(),
        setup.law,
        cat.steps(),
        setup.geometry,
        [setup.window],
        options=checks.SMALL_BLOCKS,
    )
    assert table.n_targets > 50
    assert mine == pytest.approx(float(table.log_rate.sum() - table.compensator().sum()), abs=2e-3)


def test_one_particle_that_keeps_the_truth_is_the_all_source_model(
    catalogue: SyntheticCatalogue,
) -> None:
    """The estimate from above starts at the all-source score and can only be told less."""
    cat, setup = catalogue, catalogue.setup
    table = evaluate(
        all_source_intensity(setup.parameters),
        cat.complete(),
        setup.law,
        cat.steps(),
        setup.geometry,
        [setup.window],
        options=checks.SMALL_BLOCKS,
    )
    alone = diagnosis.filtered_score(np.random.default_rng(1), cat, 1, keep_truth=True)
    assert alone == pytest.approx(float(table.log_rate.sum() - table.compensator().sum()), abs=2e-3)
    many = diagnosis.filtered_score(np.random.default_rng(1), cat, 50, keep_truth=True)
    assert many != pytest.approx(alone, abs=1e-3)


def test_the_filter_makes_as_many_missed_events_as_there_are() -> None:
    """Moved forward without reweighting, the expected number missed equals the number missed."""
    setup = dataclasses.replace(default_setup("hard"), auxiliary_days=20.0, end_days=120.0)
    made, missed = [], []
    for index in range(30):
        rng = np.random.default_rng([8, index])
        cat = simulate(rng, setup)
        tables, steps = diagnosis._Tables.of(setup), cat.steps()
        keep = cat.recorded
        rows = (cat.days[keep], cat.lon[keep], cat.lat[keep], cat.bin_index[keep])
        hidden = diagnosis._Hidden.none()
        edges = np.unique(np.concatenate((steps.edges, rows[0])))
        for s, e, level in zip(edges[:-1], edges[1:], steps.level_before(edges[1:]), strict=True):
            if level > 0:
                hidden = hidden.joined(
                    diagnosis._missed_between(
                        rng,
                        tables,
                        hidden,
                        rows,
                        particles=20,
                        span=(float(s), float(e)),
                        level=int(level),
                    )
                )
            hidden.arrived = tables.share_by(e - hidden.days)
        made.append(hidden.days.size / 20)
        missed.append(int(np.sum(~keep)))
    gap = np.asarray(made) - np.asarray(missed)
    assert np.sum(missed) > 100
    assert abs(gap.mean()) < 4.0 * gap.std(ddof=1) / np.sqrt(gap.size)


def test_resampling_copies_whole_particles() -> None:
    owner = np.array([0, 2, 0, 1, 2, 2])
    value = np.arange(6, dtype=np.float64)
    bins = np.arange(6)
    hidden = diagnosis._Hidden(owner, value, value, value, bins, value, value)
    copied = hidden.picked(np.array([2, 2, 0, 1]))
    assert copied.owner.tolist() == [0, 0, 0, 1, 1, 1, 2, 2, 3]
    assert copied.days.tolist() == [1, 4, 5, 1, 4, 5, 0, 2, 3]
    assert copied.bins.tolist() == [1, 4, 5, 1, 4, 5, 0, 2, 3]


def test_the_quick_fit_is_the_checks_fit() -> None:
    """Same catalogue, same numbers as the fit behind gate S1(e), which goes through the engine."""
    quick = diagnosis.held_out_replicate(3, seed=1)
    setup = default_setup("hard")
    cat = simulate(np.random.default_rng([1, 0, 3]), setup)
    rec = cat.as_recorded()
    mass = source_kernel_mass(setup.parameters, rec, setup.law, setup.geometry, checks.SMALL_BLOCKS)
    slow = checks._held_out_fit(rec, setup, cat.steps(), mass)
    assert quick["held_out_n"] == slow["held_out_n"]
    assert quick["E1-fitted"] == pytest.approx(slow["held_out_compensator"], rel=1e-4)
    assert quick["eta"] == pytest.approx(slow["eta"], abs=1e-3)


def test_the_bands_of_the_alpha_above_beta_check_add_up() -> None:
    """The expected difference is zero in total, and the observed one is what ADR-0079 measures."""
    row = np.asarray([diagnosis.beyond_replicate(i, 1) for i in range(40)])
    n = len(diagnosis.MAGNITUDE_BANDS) - 1
    expected = sum(row[:, 2 + 3 * b] for b in range(n))
    assert row[:, 0].sum() > 0.0
    assert np.all(np.abs(expected) < 1e-9 * (1.0 + row[:, 0]))
    assert np.all(row[:, -1] >= 0.0)


def test_what_was_declared_before_the_runs() -> None:
    """The seeds and rules of the diagnosis. Moving one after a run must show up in review."""
    assert (checks.SEED, diagnosis.FRESH_SEED) == (20261227, 20261231)
    assert (diagnosis.PARTICLES, diagnosis.UPPER_PARTICLES) == (400, 800)
    assert diagnosis.MAGNITUDE_BANDS == (0, 10, 20, 30, 45)
    assert set(diagnosis.DECLARED) == {"ceiling", "ceiling-upper", "held-out", "beyond"}
    assert checks.HELD_OUT_TOLERANCE == 0.005
    assert checks.RECOVERY_MINIMUM == 0.5

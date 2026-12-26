"""The diagnosis of ADR-0078's open gates, on SYNTHETIC catalogues: its tools do what they say."""

from __future__ import annotations

import dataclasses
import itertools
import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from rupture.pipelines import recorded_event_checks as checks
from rupture.pipelines import recorded_event_gate_diagnosis as diagnosis
from rupture.pipelines import synthetic_magnitude_cap as cap
from rupture.scoring.recorded_event.kernels import kappa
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


# --------------------------------------------------------------------- the particles' weights
# A hidden two-state chain with known noise. Its probability is a short exact sum, so the two
# estimates of the filter can be held to it, with many resamplings and no rare events.
STAY, SAID, STEPS, FEW = 0.8, (0.8, 0.3), 8, 6


def _heard_given(state: Any, heard: int) -> Any:
    chance = np.where(np.asarray(state) == 1, SAID[1], SAID[0])
    return chance if heard else 1.0 - chance


def _chain_probability(heard: Any) -> float:
    belief, total = np.array([0.5, 0.5]), 1.0
    move = np.array([[STAY, 1.0 - STAY], [1.0 - STAY, STAY]])
    for h in heard:
        joint = (belief @ move) * _heard_given(np.arange(2), int(h))
        total *= float(joint.sum())
        belief = joint / joint.sum()
    return total


def _estimate(rng: Any, heard: Any, kept: Any) -> tuple[float, int]:
    """The filter's probability of ``heard``; ``kept`` is the true chain, or None."""
    weights = diagnosis._Weights(rng, FEW, reweight=True, keep_first=kept is not None)
    state = rng.integers(0, 2, FEW)
    if kept is not None:
        state[0] = kept[0]
    log_z, resampled = 0.0, 0
    for step, h in enumerate(heard, start=1):
        state = np.where(rng.random(FEW) < STAY, state, 1 - state)
        if kept is not None:
            state[0] = kept[step]
        value, chosen = weights.average(np.log(_heard_given(state, int(h))))
        log_z += value
        if chosen is not None:
            resampled += 1
            state = state[chosen]
    return float(np.exp(log_z)), resampled


def _low_and_high(n: int) -> tuple[Any, Any, int]:
    low, high, resampled = np.empty(n), np.empty(n), 0
    for i in range(n):
        rng = np.random.default_rng([20270101, i])
        truth = [int(rng.integers(0, 2))]
        for _ in range(STEPS):
            truth.append(truth[-1] if rng.random() < STAY else 1 - truth[-1])
        heard = [int(rng.random() < _heard_given(s, 1)) for s in truth[1:]]
        exact = _chain_probability(heard)
        a, k = _estimate(rng, heard, None)
        b, m = _estimate(rng, heard, truth)
        low[i], high[i], resampled = a / exact, exact / b, resampled + k + m
    return low, high, resampled


def test_the_two_estimates_bracket_a_probability_known_exactly() -> None:
    """``E[low] = Z``, ``E[1 / high] = 1 / Z``, hence ``E[exp(log low - log high)] = 1``."""
    low, high, resampled = _low_and_high(6000)
    assert resampled > 6000
    for ratio in (low, high, low * high):
        error = ratio.std(ddof=1) / np.sqrt(ratio.size)
        assert error < 0.02
        assert abs(ratio.mean() - 1.0) < 3.5 * error
    assert np.log(low).mean() < 0.0 < -np.log(high).mean()


def test_copies_follow_the_weights_and_the_first_particle_can_be_pinned() -> None:
    share = np.array([0.02, 0.9, 0.05, 0.03])
    drawn = {True: np.zeros(4), False: np.zeros(4)}
    for i in range(2000):
        for pinned, count in list(drawn.items()):
            weights = diagnosis._Weights(
                np.random.default_rng([3, i]), 4, reweight=True, keep_first=pinned
            )
            value, chosen = weights.average(np.log(share))
            assert value == pytest.approx(np.log(share.mean()))
            assert chosen is not None
            assert np.array_equal(weights.log_w, np.zeros(4))
            if pinned:
                assert chosen[0] == 0
            drawn[pinned] = count + np.bincount(chosen[1:] if pinned else chosen, minlength=4)
    for count in drawn.values():
        assert count / count.sum() == pytest.approx(share, abs=0.02)


@pytest.mark.parametrize("keep_truth", [False, True])
def test_the_filter_makes_the_copies_its_weights_ask_for(
    catalogue: SyntheticCatalogue, monkeypatch: pytest.MonkeyPatch, keep_truth: bool
) -> None:
    asked: list[Any] = []
    made: list[Any] = []
    average, picked = diagnosis._Weights.average, diagnosis._Hidden.picked

    def ask(self: Any, increment: Any) -> Any:
        assert self.keep_first is keep_truth
        value, chosen = average(self, increment)
        if chosen is not None:
            asked.append(chosen)
        return value, chosen

    def make(self: Any, chosen: Any) -> Any:
        made.append(chosen)
        return picked(self, chosen)

    monkeypatch.setattr(diagnosis._Weights, "average", ask)
    monkeypatch.setattr(diagnosis._Hidden, "picked", make)
    diagnosis.filtered_score(np.random.default_rng(2), catalogue, 20, keep_truth=keep_truth)
    assert len(asked) > 3
    assert len(made) == len(asked)
    assert all(np.array_equal(a, m) for a, m in zip(asked, made, strict=True))


def test_low_over_high_averages_one_on_drawn_catalogues() -> None:
    """The same identity through the whole filter, on short SYNTHETIC catalogues.

    Kernels are 30 km wide here. With the check's own narrow ones the average rests on the rare
    particle that puts a missed parent beside its child, and no affordable sample shows it.
    """
    base = default_setup("hard")
    wide = dataclasses.replace(
        base.parameters,
        log10_mu=-5.0,
        log10_k0=1.5,
        a=1.0,
        log10_c=-1.0,
        log10_d=3.0,
        gamma=0.2,
    )
    setup = dataclasses.replace(
        base,
        parameters=wide,
        curve=base.curve.model_copy(update={"offset": 1.0}),
        auxiliary_days=1e-6,
        end_days=6.0,
    )
    gap: list[float] = []
    missed = index = 0
    while len(gap) < 80:
        rng = np.random.default_rng([20270102, index])
        index += 1
        cat = simulate(rng, setup)
        bins = cat.bin_index[cat.recorded]
        # Chosen by recorded rows alone, as the identity requires.
        if not (4 <= bins.size <= 25 and 10 <= bins.max() <= 25):
            continue
        missed += int(np.sum(~cat.recorded))
        low = diagnosis.filtered_score(rng, cat, 40)
        gap.append(low - diagnosis.filtered_score(rng, cat, 40, keep_truth=True))
    ratio = np.exp(np.asarray(gap))
    error = ratio.std(ddof=1) / np.sqrt(ratio.size)
    assert missed > 400
    assert error < 0.1
    assert abs(ratio.mean() - 1.0) < 3.5 * error


# --------------------------------------------------------------------- summaries, by hand
def _upper_rows(shares: list[float]) -> list[dict[str, float]]:
    """Catalogues whose E0 loses 10, 20, 10, ... nats, the given shares of them recovered."""
    return [
        {
            "E0": -100.0,
            "all-source": -100.0 + (lost := 10.0 * (1 + i % 2)),
            "best-from-above": -100.0 + share * lost,
            "n_targets": 50.0,
        }
        for i, share in enumerate(shares)
    ]


def test_the_share_is_of_the_loss_against_the_all_source_model() -> None:
    out = diagnosis.summarise_upper(_upper_rows([0.3] * 10))
    assert out["share_of_E0_loss_recovered"]["value"] == pytest.approx(0.3)
    assert out["share_of_E0_loss_recovered"]["interval_95"] == pytest.approx([0.3, 0.3])
    assert out["gain_per_target_over_E0"]["value"] == pytest.approx(0.3 * 15.0 / 50.0)
    assert out["gate_out_of_reach_of_any_forecaster_on_recorded_rows"] is True
    assert out["catalogues_with_a_share_above_one_half"] == 0


def test_a_catalogue_with_nothing_to_recover_is_not_counted() -> None:
    """Where plain ETAS loses nothing, a share of its loss means nothing."""
    rows = _upper_rows([0.3] * 10)
    rows[0] |= {"all-source": -101.0, "best-from-above": -99.9}
    assert diagnosis.summarise_upper(rows)["catalogues_with_a_share_above_one_half"] == 0


def test_the_adr_quotes_the_committed_upper_bound() -> None:
    root = Path(__file__).parents[3]
    evidence = json.loads((root / "docs/evidence/recorded_event_gate_diagnosis.json").read_text())
    above = evidence["s2a_ceiling_from_above"]
    adr = " ".join((root / "docs/adr/0078-recorded-event-log-score.md").read_text().split())
    count, total = above["catalogues_with_a_share_above_one_half"], above["catalogues"]
    assert f"in {count} of the {total} catalogues the estimate from above exceeds one half" in adr
    share = above["share_of_E0_loss_recovered"]
    low, high = share["interval_95"]
    assert f"{share['value']:.0%}".replace("%", " %") in adr
    assert f"[{low:.0%}, {high:.0%}]".replace("%", " %") in adr


def test_the_verdict_reads_the_upper_end_of_the_interval() -> None:
    """Share 0.4 with an interval that holds 0.5: the question stays open."""
    out = diagnosis.summarise_upper(_upper_rows([0.0, 0.0, 0.8, 0.8] * 3))
    low, high = out["share_of_E0_loss_recovered"]["interval_95"]
    assert out["share_of_E0_loss_recovered"]["value"] == pytest.approx(0.4)
    assert low < 0.4
    assert high > 0.5
    assert out["gate_out_of_reach_of_any_forecaster_on_recorded_rows"] is False
    assert out["catalogues_with_a_share_above_one_half"] == 6


def test_the_exact_standard_error_by_hand() -> None:
    """Two catalogues, variances 9 and 16 and true totals 10 and 15: 5 / 25."""
    blank = [0.0, 0.0, 0.0] * (len(diagnosis.MAGNITUDE_BANDS) - 1)
    table = np.asarray([[10.0, *blank, 9.0], [15.0, *blank, 16.0]])
    table[:, 1], table[:, 2], table[:, 3] = [1.0, 0.0], [0.0, 0.5], [4.0, 0.0]
    out = diagnosis.summarise_beyond(table)
    assert out["total"]["exact_standard_error"] == pytest.approx(5.0 / 25.0)
    assert out["total"]["difference_over_truth"] == pytest.approx(1.0 / 25.0)
    first = out["bands"]["bins 0 to 9"]
    assert first["exact_standard_error"] == pytest.approx(2.0 / 25.0)
    assert first["difference_over_truth"] == pytest.approx(0.5 / 25.0)
    assert out["ratio"] == pytest.approx(1.04)


def test_the_exact_variance_is_the_magnitude_laws_own() -> None:
    """Each column of one catalogue against a sum written out event by event, bin by bin."""
    index = 3
    row = diagnosis.beyond_replicate(index, 1)
    setup = cap.setup_for("beyond")
    law, p = setup.law, setup.parameters
    cat = simulate(np.random.default_rng([1, index]), setup)
    size = kappa(p, np.arange(law.top_level + 1), law.delta_m)
    pmf, weight = law.probabilities(), law.source_weight(p.alpha)
    per_unit = cap.issued(p, setup, cat.days, cat.bin_index.astype(np.float64))
    per_unit = per_unit / size[cat.bin_index]
    edges = diagnosis.MAGNITUDE_BANDS
    mean, variance = np.zeros(len(edges) - 1), np.zeros(len(edges) - 1)
    total, n = 0.0, 0
    for level, unit in zip(cat.level.tolist(), per_unit.tolist(), strict=True):
        if level <= cap.JUDGED_SPLIT_BINS:
            continue
        n += 1
        value = [
            unit * size[k] * ((weight[level] if k >= level else 0.0) - 1.0) for k in range(pmf.size)
        ]
        for b, (lo, hi) in enumerate(itertools.pairwise(edges)):
            inside = [v if lo <= k < hi else 0.0 for k, v in enumerate(value)]
            m = sum(q * v for q, v in zip(pmf, inside, strict=True))
            mean[b] += m
            variance[b] += sum(q * (v - m) ** 2 for q, v in zip(pmf, inside, strict=True))
        m = sum(q * v for q, v in zip(pmf, value, strict=True))
        total += sum(q * (v - m) ** 2 for q, v in zip(pmf, value, strict=True))
    assert n > 10
    assert row[2:-1:3] == pytest.approx(mean, rel=1e-9)
    assert row[3:-1:3] == pytest.approx(variance, rel=1e-9)
    assert row[-1] == pytest.approx(total, rel=1e-9)

"""SYNTHETIC. The batches: seeds, reproducibility, and shortcuts that must not change a count.

Seeds here use an invented blob name, so nothing in this file computes a count of the frozen run.
"""

from __future__ import annotations

import base64
import hashlib
from dataclasses import replace

import numpy as np
import pytest

from rupture.scoring import rank
from rupture.scoring.calibration import candidates as cand
from rupture.scoring.calibration import identities, plan, rows
from rupture.scoring.calibration.frozen import Frozen, factor, git_blob_hash
from rupture.scoring.calibration.rows import Config, LawBatch, Pair, Streams

QUIET = Config("turkiye", "quiet", 55, "J999")
CONCENTRATED = Config("turkiye", "concentrated", 55, "J0")


@pytest.fixture(scope="module")
def invented(frozen: Frozen) -> Frozen:
    return replace(frozen, blob="unit-test")


def _streams(frozen: Frozen, config: Config, row: str = "T", batch: int = 0) -> Streams:
    return Streams(frozen, row, config, batch)


def test_the_blob_hash_is_gits() -> None:
    assert git_blob_hash(b"") == "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391"


def test_a_stream_is_seeded_by_the_frozen_rule(invented: Frozen) -> None:
    text = b"unit-test|CAL-A|turkiye/quiet/W55/J999|3|observe:base"
    seed = int.from_bytes(hashlib.sha256(text).digest(), "big")
    expected = np.random.Generator(np.random.PCG64(np.random.SeedSequence(seed))).random(4)
    drawn = _streams(invented, QUIET, "CAL-A", 3).open("observe:base").random(4)
    np.testing.assert_array_equal(drawn, expected)


def test_reference_sizes_come_from_the_file_and_match_the_rank_module(frozen: Frozen) -> None:
    for n_windows in (55, 110):
        assert frozen.reference_size("J0", n_windows) == rank.base_size(n_windows)
        assert frozen.extended_size(n_windows) == rank.extended_size(n_windows)
    assert frozen.reference_size("J0", 1) == 10_000
    assert frozen.reference_size("J999", 110) == 999


def test_the_plan_has_the_frozen_number_of_cells(frozen: Frozen) -> None:
    works = {row: plan.first_runs(frozen, row) for row in plan.STAGE_ORDER}
    cells = {row: len(found) for row, found in works.items()}
    assert cells == {
        "IMP-1": 16,
        "CAL-A": 36,
        "PC-2": 2,
        "PC-3": 4,
        "PC-4": 4,
        "CAL-B": 18,
        "CAL-E": 16,
        "CAL-CD": 36,
        "CAL-C-e": 12,
    }
    schedules = {row: sum(w.n_batches for w in found) * rows.BATCH for row, found in works.items()}
    assert schedules["CAL-A"] == 144_000
    assert schedules["CAL-B"] == 36_000
    assert schedules["CAL-E"] == 32_000
    assert schedules["PC-2"] + schedules["PC-3"] + schedules["PC-4"] == 20_000
    of_d = [p for w in works["CAL-CD"] for p in w.pairs if p.key.startswith("D|")]
    assert sum(p.truth != "base" for p in of_d) == 1536


def test_pycsep_identities_hold_on_the_count_fixtures(frozen: Frozen) -> None:
    result = identities.check(frozen)
    assert result["status"] == "pass"
    assert all(c["observed_counts_compared"] > 5 and c["unequal"] == 0 for c in result["cells"])


def test_the_batched_test_is_the_single_schedule_test(invented: Frozen) -> None:
    """The calibrated path and the one a real schedule would take are the same test."""
    streams = _streams(invented, CONCENTRATED)
    law = invented.schedule("turkiye", "base", invented.window_means("concentrated", 55))
    truth = invented.schedule("turkiye", "yield_x3", invented.window_means("concentrated", 55))
    observed = truth.draw(6, np.random.default_rng(0))
    batch = LawBatch(streams, "base", law)
    found = batch.consistency(observed)
    for i, row in enumerate(observed):
        alone = rank.consistency_test(
            row, batch.reference, streams.open("pool:base"), extend=lambda: batch._extension
        )
        near = [
            abs(p - 0.05 / 6) <= rank.escalation_band(0.05 / 6, 100_000)
            for p in (
                alone.location_p_low,
                alone.location_p_high,
                alone.dispersion_p_low,
                alone.dispersion_p_high,
            )
        ]
        assert bool(found.single[i]) == bool(alone.named_windows)
        if not any(near):
            assert bool(found.total[i]) == alone.rejected
    assert found.total.any()


def test_a_p_value_near_its_threshold_is_recomputed_on_fresh_draws(invented: Frozen) -> None:
    law = invented.schedule("turkiye", "base", (0.9,) * 55)
    batch = LawBatch(_streams(invented, QUIET), "base", law)
    ordered = np.sort(batch.pool.location)
    at = 0.05
    edge = ordered[np.array([95_000, 95_100, 50_000])]
    decided = batch.rejects_location(edge, high=True, at=at)
    again = batch.pool_extended.location
    expected = [(1 + (again >= x).sum()) / (again.size + 1) <= at for x in edge[:2]]
    assert decided.tolist() == [*expected, False]
    assert again.size == 1_000_000


def test_the_family_shortcuts_change_nothing(invented: Frozen) -> None:
    """Test every clustering at every scale on every schedule, and compare."""
    pairs = [
        Pair("one", "base", 1, factor(-4)),
        Pair("two", "yield_x5", 0, factor(-2)),
    ]
    config = replace(QUIET, level="J0")
    streams = _streams(invented, config)
    counts = rows.family(streams, pairs)
    base = invented.schedule("turkiye", "base", (0.9,) * 55)
    steps = range(-14, 15)
    for pair in pairs:
        truth = invented.schedule("turkiye", pair.truth, (0.9,) * 55)
        observed = truth.draw(rows.BATCH, streams.open(f"observe:{pair.truth}"))
        kept = np.zeros((rows.BATCH, 29), dtype=bool)
        for i, step in enumerate(steps):
            j = pair.b + step
            for name, change in rows.CLUSTERINGS.items():
                law = base.scaled_k(factor(j)).altered(change)
                member = LawBatch(streams, f"{name}@{j}", law, pool_size=rows.FAMILY_POOL)
                pooled = member.pooled_rejects(observed)
                kept[:, i] |= ~(pooled | member.single_window(observed))
        scales = np.array([factor(j) for j in steps])
        outcome = cand.family_preference(kept, scales, pair.ratio)
        assert counts[pair.key] == cand.outcome_counts(outcome)


@pytest.mark.parametrize("bed", ["mean6", "uncapped-quiet"])
def test_an_implementation_batch_ranks_every_window_in_its_own_set(
    invented: Frozen, bed: str
) -> None:
    counts = rows.imp_1(_streams(invented, Config("nepal", bed, 1, "J999")))
    u = np.frombuffer(base64.b64decode(str(counts["u"])), dtype="<f8")
    assert u.size == rows.WINDOWS_PER_IMP1_BATCH
    assert ((u > 0) & (u < 1)).all()
    assert int(counts["conservative_p_two"]) <= int(counts["randomised_two_sided"])
    assert int(counts["randomised_two_sided"]) == int((2 * np.minimum(u, 1 - u) <= 0.05).sum())


@pytest.mark.parametrize(
    ("row", "config"),
    [
        ("CAL-A", CONCENTRATED),
        ("CAL-B", Config("nepal", "concentrated", 55, "Jnone")),
        ("CAL-C-e", QUIET),
        ("PC-2", Config("turkiye", "uncapped-quiet", 55, "Jnone")),
        ("PC-3", Config("turkiye", "mean6", 55, "J999")),
        ("PC-4", Config("turkiye", "mean6", 55, "J999")),
    ],
)
def test_a_batch_reproduces_itself(invented: Frozen, row: str, config: Config) -> None:
    work = plan.Work(row, config, 1)
    first = work.run(invented, 0)
    assert first == work.run(invented, 0)
    assert first != work.run(invented, 1)
    assert all(isinstance(v, int) and v >= 0 for v in first.values())


def test_cal_e_reports_both_gates_and_every_power(invented: Frozen) -> None:
    counts = plan.Work("CAL-E", QUIET, 1).run(invented, 0)
    names = ("base", *invented.wrong_tail_truths)
    assert len(names) == 9
    for name in names:
        assert int(counts[f"{name}|rejected"]) + int(counts[f"{name}|not_rejected"]) <= rows.BATCH
        for alternative in (*rows.GATE, "doubled_yield"):
            assert 0 <= int(counts[f"{name}|power:{alternative}"]) <= rows.POWER_SCHEDULES

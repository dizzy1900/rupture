"""SYNTHETIC. The stage 2 file as the code reads it: seeds, constants, limits. No draw is made."""

from __future__ import annotations

import copy
import hashlib
import math
from dataclasses import replace

import numpy as np
import pytest
from scipy import integrate, stats

from rupture.scoring import rank
from rupture.scoring.calibration.bed_i import count_pmf, law_of_mean
from rupture.scoring.calibration.stage2_frozen import (
    BED_T,
    BED_T_RERUN,
    BED_T_VARIANTS,
    CEIL_I,
    GATE_110,
    INT_I,
    Stage2,
    number,
)

EXPONENTS = ("turkiye", "nepal")


def test_the_file_is_the_one_that_was_committed(stage2: Stage2) -> None:
    """Every seed hangs on this hash. A change here means that the frozen file was edited."""
    assert stage2.blob == "b38ef3a8243a8320bc456c302fb9a914ebc0eda6"


def test_seeds_follow_the_frozen_rule(invented2: Stage2) -> None:
    digest = hashlib.sha256(b"unit-test|S2-BED-T|nepal/bedT-quiet/W55/J0|3|pit:7").digest()
    where = (BED_T, "nepal/bedT-quiet/W55/J0", 3, "pit:7")
    assert invented2.seed(*where) == int.from_bytes(digest, "big")
    assert invented2.simulator_seed(*where) == int.from_bytes(digest[:8], "big") < 2**64
    sequence = np.random.SeedSequence(int.from_bytes(digest, "big"))
    expected = np.random.Generator(np.random.PCG64(sequence)).random(4)
    np.testing.assert_array_equal(invented2.generator(*where).random(4), expected)


def test_a_row_the_file_does_not_name_has_no_seed(invented2: Stage2) -> None:
    rows = invented2.raw["seeds"]["rows"]
    assert rows == [CEIL_I, GATE_110, INT_I, BED_T, BED_T_RERUN]
    for unknown in ("CAL-A", "S2-INT"):
        with pytest.raises(ValueError, match="not a seed row"):
            invented2.seed(unknown, "nepal/quiet/W55/Jnone", 0, "observe:base")


def test_an_edited_sentence_stops_the_program(stage2: Stage2) -> None:
    raw = copy.deepcopy(dict(stage2.raw))
    raw["seeds"]["batch"] = "fifty"
    with pytest.raises(ValueError, match="no longer says"):
        replace(stage2, raw=raw).batch_size(CEIL_I)


@pytest.mark.parametrize("exponents", EXPONENTS)
def test_every_tabulated_count_law_is_reproduced(stage2: Stage2, exponents: str) -> None:
    table = stage2.raw["count_law"]["must_reproduce"][exponents]
    assert len(table) == {"turkiye": 10, "nepal": 8}[exponents]
    for name, row in table.items():
        law = stage2.yield_named(exponents, name)
        assert law.multiplier == pytest.approx(row["K"], abs=6e-11), name
        if row["var_over_mean"] is None:
            assert law.variance_over_mean == math.inf
            continue
        assert law.variance_over_mean == pytest.approx(row["var_over_mean"], abs=6e-5), name
        pmf = count_pmf(law_of_mean(law, 4.4))
        n = np.arange(pmf.size)
        mean = float((n * pmf).sum())
        assert mean == pytest.approx(4.4, abs=1e-7), name
        ratio = float(((n - mean) ** 2 * pmf).sum()) / mean
        assert ratio == pytest.approx(row["var_over_mean"], abs=6e-5), name


@pytest.mark.parametrize("exponents", EXPONENTS)
def test_the_temporal_constants_give_the_tabulated_branching(
    stage2: Stage2, exponents: str
) -> None:
    law = stage2.temporal_law(exponents)
    table = stage2.raw["beds"]["bed_T"]["must_reproduce"][exponents]

    def kernel(log_age: float) -> float:
        t = math.exp(log_age)
        return float((t + law.c) ** (-1 - law.omega) * math.exp(-t / law.tau) * t)

    def offspring(days: float, top: float) -> float:
        gap = law.beta - law.alpha
        share = law.beta / gap * -math.expm1(-gap * top) / -math.expm1(-law.beta * top)
        integral = integrate.quad(kernel, -25.0, math.log(days), limit=400)[0]
        return law.amplitude * share * integral

    reach, top = 60 * law.tau, law.m_max - law.m0
    assert offspring(reach, top) == pytest.approx(table["branching_ratio"], abs=1e-4)
    assert offspring(30.0, top) == pytest.approx(table["offspring_within_30_days"], abs=1e-4)
    uncapped = offspring(reach, 1000.0)
    assert uncapped == pytest.approx(table["uncapped_branching_ratio"], abs=1e-4)


def test_the_bed_t_clock(stage2: Stage2) -> None:
    clock = stage2.clock
    assert (clock.start(1), clock.start(2), clock.end) == (7305.0, 7335.0, 8955.0)
    assert clock.planted_day == pytest.approx(7304.95, abs=1e-12)
    assert clock.planted_gap_days == 1e-9
    slugs = [stage2.bed_t_config("nepal", v).slug for v in BED_T_VARIANTS]
    assert slugs == ["nepal/bedT-quiet/W55/J0", "nepal/bedT-aftershock_1h/W55/J0"]
    first = stage2.raw["beds"]["bed_T"]["known_properties"][
        "mean_targets_in_a_window_at_the_first_issue"
    ]
    assert {e: stage2.pooled_total(e) for e in EXPONENTS} == first
    for exponents in EXPONENTS:
        law = stage2.temporal_law(exponents)
        assert law.planted_magnitude - (law.target_edge + 0.05) == pytest.approx(3.2)


def test_the_cells_are_those_the_file_counts(stage2: Stage2) -> None:
    assert [stage2.batch_size(r) for r in (CEIL_I, GATE_110, INT_I, BED_T)] == [
        10_000,
        50,
        1000,
        50,
    ]
    assert len(stage2.configurations(CEIL_I)) == 2 * 7
    assert [c.slug for c in stage2.configurations(GATE_110)] == [
        "turkiye/active/W110/J0",
        "nepal/active/W110/J0",
    ]
    interval = stage2.configurations(INT_I)
    bed_i = [c for c in interval if not c.bed.startswith("uncapped-")]
    assert len(bed_i) * len(stage2.int_truths) == 32
    assert len(interval) - len(bed_i) == 2
    assert {stage2.n_batches(INT_I, c) for c in interval} == {10}
    assert {stage2.n_batches(GATE_110, c) for c in stage2.configurations(GATE_110)} == {40}
    assert sum(stage2.window_means("concentrated", 55)) == pytest.approx(147.1)
    assert stage2.rerun_replicates == 10_000


def test_reference_sizes_are_the_rank_modules(stage2: Stage2) -> None:
    for n_windows in (55, 110):
        assert stage2.reference_size("J0", n_windows) == rank.base_size(n_windows)
        assert stage2.extended_size(n_windows) == rank.extended_size(n_windows)


def test_the_interval_and_detection_limits_are_the_stated_arithmetic(stage2: Stage2) -> None:
    level = stage2.row("INT")["level"]["pass_if"]
    for n, bed in ((10_000, "bed_I"), (10_000, "bed_IU"), (4_000, "bed_T")):
        assert level[bed]["max_count"] == stats.binom.isf(1e-4, n, 1 - stage2.confidence)

    def lower_bound(count: int, n: int) -> float:
        return float(stats.beta.ppf(0.001, count, n - count + 1))

    marks = stage2.row("INT")["detection"]["informative_if"]
    for n, bed in ((10_000, "bed_I"), (4_000, "bed_T")):
        mark = marks[bed]["min_count"]
        assert lower_bound(mark, n) >= 0.8 > lower_bound(mark - 1, n)
    closed = int(number(stage2.row("CEIL-I")["reading"], r"is at most ([\d ]+), and"))
    assert stats.beta.ppf(0.999, closed + 1, 20_000 - closed) < 0.8
    assert stats.beta.ppf(0.999, closed + 2, 20_000 - closed - 1) >= 0.8


def test_the_constants_that_stand_in_sentences(stage2: Stage2) -> None:
    assert stage2.confidence == 0.975
    assert stage2.betting_fractions == (0.2, 0.5, 0.8)
    assert stage2.betting_threshold == pytest.approx(1 / (1 - stage2.confidence))
    b, a = stage2.tie_multipliers
    assert math.log(a / b) - (a - b) == pytest.approx(0.0, abs=1e-14)

"""SYNTHETIC. The stage 2 rows that read counts, on invented laws, sizes and seeds."""

from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from rupture.scoring.calibration import stage2_counts as rows
from rupture.scoring.calibration.bed_i import ScheduleLaw, count_pmf
from rupture.scoring.calibration.rows import POWER_SCHEDULES, Config
from rupture.scoring.calibration.stage2_bounds import tally, unsafe_side_misses
from rupture.scoring.calibration.stage2_frozen import CEIL_I, GATE_110, INT_I, Stage2
from tests.unit.scoring.calibration.stage2.made_up import N_WINDOWS, Recording

QUIET = Config("turkiye", "quiet", N_WINDOWS, "Jnone")
CONCENTRATED = Config("nepal", "concentrated", N_WINDOWS, "Jnone")
GATED = Config("turkiye", "active", N_WINDOWS, "J0")


def _recording(frozen: Stage2) -> Recording:
    return Recording(raw=frozen.raw, blob=frozen.blob)


def _purposes(frozen: Recording) -> set[str]:
    return {purpose for _, _, _, purpose in frozen.__dict__["opened"]}


# ---------------------------------------------------------------- CEIL-I
def test_the_ratio_is_exact_and_infinite_where_one_law_cannot_reach() -> None:
    table = rows.log_ratio_table(np.array([0.5, 0.25, 0.25]), np.array([0.25, 0.75]))
    unit = 2.0**-rows.RATIO_BITS
    assert table[0] * unit == pytest.approx(math.log(2.0), abs=unit)
    assert table[1] * unit == pytest.approx(-math.log(3.0), abs=unit)
    reverse = rows.log_ratio_table(np.array([0.25, 0.75]), np.array([0.5, 0.25, 0.25]))
    assert table[2] == -reverse[2] > 110 * 2**46


def test_schedules_that_tie_on_paper_tie_exactly(invented2: Stage2) -> None:
    means = invented2.window_means("quiet", 6)
    truth = invented2.schedule("turkiye", "base", means)
    null = truth.scaled_k(1.4)
    counts = np.array([[0, 3, 1, 0, 7, 2], [7, 0, 0, 3, 2, 1], [2, 1, 0, 7, 3, 0]])
    assert np.unique(rows.log_likelihood_ratio(counts, truth, null)).size == 1
    beyond = count_pmf(truth.windows[0]).size
    far = np.array([[beyond, 0, 0, 0, 0, 0], [beyond, beyond, 0, 0, 3, 0]])
    ratio = rows.log_likelihood_ratio(far, truth, null)
    assert ratio[0] == ratio[1] < 0


def test_the_two_forecasts_tie_in_world_0(invented2: Stage2) -> None:
    for j in (-6, 3):
        f = 10 ** (j / 20)
        for clustering in ("base", "yield_x0.5", "yield_x2"):
            null = rows.world_0(invented2, CONCENTRATED, clustering, j)
            means = invented2.window_means("concentrated", N_WINDOWS)
            for law, m in zip(null.windows, means, strict=True):
                assert law.mean * math.log(f) - (f - 1) * m == pytest.approx(0.0, abs=1e-12)


def test_the_ceiling_is_the_exact_neyman_pearson_power(invented2: Stage2) -> None:
    """One window, where the most powerful test can be tabulated instead of drawn."""
    config = replace(QUIET, n_windows=1, bed="active")
    found = rows.ceil_i(invented2, config, 6)
    truth = invented2.schedule("turkiye", "base", invented2.window_means("active", 1))
    for clustering in ("base", "yield_x0.5", "yield_x2"):
        null = rows.world_0(invented2, config, clustering, 6)
        p1, p0 = count_pmf(truth.windows[0]), count_pmf(null.windows[0])
        table = rows.log_ratio_table(p1, p0)
        upper = float(p1[table[: p1.size] >= found[f"{clustering}|c_high"]].sum())
        lower = float(p1[table[: p1.size] > found[f"{clustering}|c_low"]].sum())
        assert float(p0[table[: p0.size] >= found[f"{clustering}|c_high"]].sum()) > 0.025
        for name, exact in (("upper", upper), ("lower", lower)):
            counts = found[f"{clustering}|{name}"]
            assert isinstance(counts, list)
            assert len(counts) == 2
            se = math.sqrt(4000 * exact * (1 - exact)) + 1
            assert abs(sum(counts) - 4000 * exact) < 5 * se


def test_critical_values_are_the_stated_order_statistics(invented2: Stage2) -> None:
    found = rows.ceil_i(invented2, QUIET, -6)
    truth = invented2.schedule("turkiye", "base", invented2.window_means("quiet", N_WINDOWS))
    null = rows.world_0(invented2, QUIET, "yield_x2", -6)
    draws = [
        null.draw(2000, invented2.generator(CEIL_I, QUIET.slug, b, "world0:yield_x2@-6"))
        for b in range(3)
    ]
    ratio = rows.log_likelihood_ratio(np.concatenate(draws), truth, null)
    c_high, c_low = found["yield_x2|c_high"], found["yield_x2|c_low"]
    assert (ratio > c_high).sum() < 186 <= (ratio >= c_high).sum()
    assert (ratio > c_low).sum() < 114 <= (ratio >= c_low).sum()


def test_the_ceiling_opens_the_streams_the_file_names(invented2: Stage2) -> None:
    frozen = _recording(invented2)
    first = rows.ceil_i(frozen, QUIET, 6)
    assert _purposes(frozen) == {
        "world1",
        *(f"world0:{c}@6" for c in ("base", "yield_x0.5", "yield_x2")),
    }
    assert first == rows.ceil_i(invented2, QUIET, 6)
    assert rows.ceil_i_effects(invented2) == (-10, -6, -3, -2, 2, 3, 6, 10)


# ---------------------------------------------------------------- REP-WIN
def test_the_worse_forecasts_chance_by_hand() -> None:
    pmf = np.array([0.1, 0.2, 0.3, 0.4])
    # At f = 2 it wins if N > mean / log 2 = 2.9 for a mean of 2; at f = 1/2 if N < 1.44
    assert rows.probability_worse_scores_higher(pmf, 2.0, 2.0) == pytest.approx(0.4)
    assert rows.probability_worse_scores_higher(pmf, 2.0, 0.5) == pytest.approx(0.3)


def test_the_total_is_the_law_with_all_the_roots(invented2: Stage2) -> None:
    schedule = invented2.schedule("nepal", "base", (1.1, 4.0, 0.3))
    first = schedule.windows[0]
    pooled = count_pmf(replace(first, roots=sum(law.roots for law in schedule.windows)))
    total = rows.total_pmf(schedule)
    np.testing.assert_allclose(total[: pooled.size - 1], pooled[:-1], atol=1e-11)


def test_rep_win_covers_the_files_steps_and_beds(invented2: Stage2, stage2: Stage2) -> None:
    found = rows.rep_win(invented2, CONCENTRATED)
    assert list(found) == [-6, -2, 2, 6]
    assert all(0 < p < 0.5 for p in found.values())
    configs = rows.rep_win_configurations(stage2)
    assert [(c.exponents, c.bed) for c in configs] == [
        (e, bed)
        for e in ("turkiye", "nepal")
        for bed in ("quiet", "mean6", "active", "concentrated")
    ]


# ---------------------------------------------------------------- GATE-110
def test_a_gate_batch_counts_verdicts_and_powers(invented2: Stage2) -> None:
    frozen = _recording(invented2)
    names = ("base", "yield_x3")
    counts = rows.gate_110(frozen, GATED, 0, names)
    for name in names:
        rejected, issued = counts[f"{name}|rejected"], counts[f"{name}|not_rejected"]
        assert isinstance(rejected, int)
        powers = [counts[f"{name}|power:{alternative}"] for alternative in rows.GATE]
        is_open = all(isinstance(p, int) and p >= 0.8 * POWER_SCHEDULES for p in powers)
        assert counts[f"{name}|gate_open"] == int(is_open)
        assert issued == (7 - rejected if is_open else 0)
        assert f"{name}|power:grouped_2" in counts
    allowed = {"observe:base"} | {
        f"{kind}:{name}"
        for kind in ("reference", "extension", "pool", "pool-extended")
        for name in names
    }
    powers_named = {f"power:{n}:{a}" for n in names for a in (*rows.GATE, "grouped_2")}
    opened = _purposes(frozen)
    assert powers_named <= opened <= allowed | powers_named
    assert {row for row, *_ in frozen.__dict__["opened"]} == {GATE_110}


def test_a_forecast_has_the_same_counts_alone_or_in_company(invented2: Stage2) -> None:
    alone = rows.gate_110(invented2, GATED, 1, ("cap_plus_1.5",))
    together = rows.gate_110(invented2, GATED, 1, ("base", "cap_plus_1.5"))
    assert alone == {key: together[key] for key in alone}


def test_step_1_has_three_answers(stage2: Stage2) -> None:
    def answer(open_batches: tuple[int, int], issued: tuple[int, int]) -> str:
        keys = ("turkiye", "nepal")
        return rows.gate_110_step_1(
            stage2,
            dict(zip(keys, open_batches, strict=True)),
            dict(zip(keys, issued, strict=True)),
        )

    assert answer((28, 40), (1000, 1900)) == "REACHABLE"
    assert answer((28, 40), (999, 1900)) == "UNDECIDED"
    assert answer((27, 40), (1200, 1900)) == "UNDECIDED"
    assert answer((13, 13), (0, 0)) == "UNDECIDED"
    assert answer((40, 12), (1900, 500)) == "NOT REACHABLE"


def test_step_2_forecasts_can_all_be_built(stage2: Stage2) -> None:
    for exponents, n_judged in (("turkiye", 6), ("nepal", 3)):
        judged, reported = rows.gate_110_step_2_forecasts(stage2, exponents)
        assert (len(judged), len(reported)) == (n_judged, 2)
        for name in (*judged, *reported):
            assert stage2.truth(exponents, name, 2.2).mean == pytest.approx(2.2)


# ---------------------------------------------------------------- INT on Bed I and Bed IU, PC-5
def test_an_interval_batch_judges_what_the_file_asks(invented2: Stage2) -> None:
    quiet = rows.int_bed_i(invented2, QUIET, 0)
    busy = rows.int_bed_i(invented2, CONCENTRATED, 0)
    uncapped = rows.int_bed_i(invented2, replace(QUIET, bed="uncapped-quiet"), 0)
    truths = invented2.int_truths
    assert len(truths) == 4
    detections = {f"base|INT-{c}|detected@{j}" for c in ("TS", "BET") for j in (-6, -10, -3)}
    ties = {f"{t}|INT-{c}|tie|miss" for t in truths for c in ("TS", "BET")}
    pairs = tuple(invented2.row("INT")["level"]["pairs"])
    assert set(quiet) == ties | detections
    assert set(uncapped) == {"base|INT-TS|tie|miss", "base|INT-BET|tie|miss"}
    assert {k for k in busy if k.endswith("|miss")} == ties | {
        f"{t}|INT-TS|{pair}|miss" for t in truths for pair in pairs
    }
    assert sum("theta_at_k_L" in k for k in busy) == 2 * len(truths)
    for counts in (quiet, busy, uncapped):
        assert all(isinstance(v, int) and 0 <= v <= 40 for v in counts.values())
    assert busy == rows.int_bed_i(invented2, CONCENTRATED, 0)
    assert busy != rows.int_bed_i(invented2, CONCENTRATED, 1)


def test_the_concentrated_bed_is_split_at_its_own_mean(invented2: Stage2) -> None:
    """The batch is the functions Bed T will use, given the bed's means and ``C``."""
    means = np.array(invented2.window_means("concentrated", N_WINDOWS))
    mu = np.broadcast_to(means, (40, N_WINDOWS))
    law = invented2.schedule("nepal", "yield_x2", tuple(means))
    counts = law.draw(40, invented2.generator(INT_I, CONCENTRATED.slug, 2, "observe:yield_x2"))
    found = rows.int_bed_i(invented2, CONCENTRATED, 2)
    direct = tally(rows.miss_flags(invented2, counts, mu, means.sum() / N_WINDOWS))
    assert direct == {k: found[f"yield_x2|{k}"] for k in direct}


def test_pc_5_reads_the_intervals_own_schedules(invented2: Stage2, stage2: Stage2) -> None:
    frozen = _recording(invented2)
    found = rows.pc_5(frozen, QUIET, 3)
    assert frozen.__dict__["opened"] == [(INT_I, QUIET.slug, 3, "observe:base")]
    means = invented2.window_means("quiet", N_WINDOWS)
    law: ScheduleLaw = invented2.schedule("turkiye", "base", means)
    counts = law.draw(40, invented2.generator(INT_I, QUIET.slug, 3, "observe:base"))
    mu = np.broadcast_to(np.array(means), counts.shape)
    assert found == {"misses": int(unsafe_side_misses(invented2, counts, mu).sum())}
    config = rows.pc_5_configuration(stage2)
    assert config.slug == "turkiye/quiet/W55/Jnone"
    assert config in stage2.configurations(INT_I)

"""SYNTHETIC. Judging stage 2 against the frozen limits. Every count here is invented."""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from typing import Any

import pytest

from rupture.scoring.calibration import stage2_plan as plan
from rupture.scoring.calibration.judge import Measured
from rupture.scoring.calibration.stage2_counts import ceil_i_effects
from rupture.scoring.calibration.stage2_frozen import Stage2
from rupture.scoring.calibration.stage2_judge import Judge, lower_bound, ratio_cell, upper_bound
from rupture.scoring.calibration.stage2_plan import Work

Key = tuple[str, str, str]
"""``(part, config slug or "*", metric)``; the count sits in the first unit alone."""

TQ, NQ = "turkiye/bedT-quiet/W55/J0", "nepal/bedT-quiet/W55/J0"
TA, NA = "turkiye/bedT-aftershock_1h/W55/J0", "nepal/bedT-aftershock_1h/W55/J0"
CENTRAL = {
    "randomised|total": 160,
    "randomised|location": 66,
    "randomised|dispersion": 66,
    "randomised|single": 30,
    "randomised|b_law:-6": 200,
    "randomised|b_law:6": 200,
    "randomised|b_law:pooled": 200,
}
MEANS = {
    "imp_mean|windows": 2200,
    "imp_mean|windows_within": 2200,
    "imp_mean|sum_of_set_means": 2000.0,
    "imp_mean|sum_of_mu": 1999.0,
    "imp_mean|sum_of_squared_errors": 0.25,
}


class Unit(dict[str, Any]):
    """A unit in which every count that is not given is 0."""

    def __missing__(self, key: str) -> int:
        return 0


class Units:
    """Everything finished, with benign counts, except what is changed or left out."""

    def __init__(self, frozen: Stage2, changed: Mapping[Key, Any], absent: set[Key]) -> None:
        self.frozen, self.changed, self.absent = frozen, changed, absent

    def __call__(self, work: Work) -> dict[int, Unit]:
        slug = work.config.slug
        if {(work.part, slug, ""), (work.part, "*", "")} & self.absent:
            return {u: self._unit(work, u) for u in range(work.n_units - 1)}
        return {u: self._unit(work, u) for u in range(work.n_units)}

    def _unit(self, work: Work, unit: int) -> Unit:
        out = Unit()
        if work.part == plan.CEILING:
            for name in ("base", "yield_x0.5", "yield_x2"):
                out |= {f"{name}|upper": [9000, 9000], f"{name}|lower": [9100, 9100]}
        if work.part == plan.REP_WIN:
            out |= {"-6": 0.1, "6": 0.4}
        if work.part == plan.RANKS:
            out["kish"] = [5.0, 7.0]
            out["randomised|lag_one_sum"] = 0.0
        if unit == 0 and work.part == plan.RANKS:
            out |= CENTRAL | MEANS
        if unit == 0 and work.part == plan.RERUN:
            out |= {key: round(2.5 * count) for key, count in CENTRAL.items()}
        for (part, slug, metric), value in self.changed.items():
            if part != work.part or slug not in (work.config.slug, "*"):
                continue
            name, _, step = metric.partition("#")
            wanted = 0 if not step else ceil_i_effects(self.frozen).index(int(step))
            if unit == wanted:
                out[name] = value
        return out


def judge(
    frozen: Stage2, changed: Mapping[Key, Any] | None = None, absent: set[Key] | None = None
) -> Judge:
    return Judge(frozen, Units(frozen, changed or {}, absent or set()))


def said(text: str) -> str:
    return " ".join(text.split())


# ---------------------------------------------------------------- the whole
def test_everything_benign_passes_and_is_labelled(stage2: Stage2) -> None:
    made = judge(stage2)
    rows = made.rows()
    states = {name: row["status"] for name, row in rows.items()}
    assert states == {
        "CEIL-I": "reported",
        "GATE-110": "NOT REACHABLE",
        "INT": "reported",
        "IMP-MEAN": "pass",
        "IMP-RANK": "pass",
        "RANK-T": "pass",
        "DOM-T": "not measured",
        "support_rule": "applied, not tested",
    }
    assert all(row["label"] == "SYNTHETIC" for row in (*rows.values(), *made.controls.values()))
    assert "`not_rejected_low_power`" in rows["support_rule"]["applied_here_as"]
    json.dumps([rows, made.controls, made.predictions()], allow_nan=False)


def test_the_judged_cells_are_those_the_file_counts(stage2: Stage2) -> None:
    cells = judge(stage2).int_cells
    assert len(cells["INT-TS"]) == 32 + 40 + 24
    assert len(cells["INT-BET"]) == 32 + 2 + 4
    by_component = judge(stage2).rank_t["by_component"]
    assert sum(len(part["cells"]) for part in by_component.values()) == 36


def test_nothing_finished_is_not_run_and_quotes_no_count(stage2: Stage2) -> None:
    made = Judge(stage2, lambda _: {})
    rows = made.rows()
    rows.pop("support_rule")
    assert {row["status"] for row in rows.values()} == {"not_run"}
    assert {row["status"] for row in made.controls.values()} == {"not_run"}
    assert all(p["as_predicted"] is None for p in made.predictions())
    text = json.dumps([rows, made.controls])
    assert '"count"' not in text
    assert '"rate"' not in text


# ---------------------------------------------------------------- exact limits and standard errors
def test_the_exact_bounds_are_the_files_and_the_closed_forms() -> None:
    """The counts at which the file says a bound crosses 0.8, and the two ends in closed form."""
    for needed, n in ((8124, 10_000), (3278, 4_000), (16_175, 20_000)):
        assert lower_bound(needed, n, 0.999) >= 0.8 > lower_bound(needed - 1, n, 0.999)
    assert upper_bound(15_823, 20_000, 0.999) < 0.8 <= upper_bound(15_824, 20_000, 0.999)
    for n, confidence in ((7, 0.9), (200, 0.999)):
        assert lower_bound(n, n, confidence) == pytest.approx((1 - confidence) ** (1 / n))
        assert upper_bound(0, n, confidence) == pytest.approx(1 - (1 - confidence) ** (1 / n))
        assert (lower_bound(0, n, confidence), upper_bound(n, n, confidence)) == (0.0, 1.0)
    # one of two: P(N >= 1) = 1 - (1 - p)^2 = 0.1 below, P(N <= 1) = 1 - p^2 = 0.1 above
    assert lower_bound(1, 2, 0.9) == pytest.approx(1 - math.sqrt(0.9))
    assert upper_bound(1, 2, 0.9) == pytest.approx(math.sqrt(0.9))


def test_the_error_of_a_ratio_of_totals_by_hand() -> None:
    cell = ratio_cell([1, 3], [4, 4])  # equal batches: the error of a mean of batch rates
    assert cell == {
        "count": 4, "out_of": 8, "rate": 0.5, "binomial_se": 0.176777, "batch_se": 0.25,
    }  # fmt: skip
    assert cell["batch_se"] == Measured.of([1, 3], 4).cell()["batch_se"]
    # rate 1/2, so the batches are 1 above and 1 below what they should hold: sqrt(2 x 2) / 8
    assert ratio_cell([2, 2], [2, 6])["batch_se"] == 0.25
    assert ratio_cell([1, 3], [2, 6])["batch_se"] == 0.0  # both batches at the common rate
    assert ratio_cell([0, 0], [0, 0]) == {"count": 0, "out_of": 0}


# ---------------------------------------------------------------- CEIL-I
def _closed(*rungs: tuple[str, str, int], clusterings: tuple[str, ...]) -> dict[Key, Any]:
    return {
        (plan.CEILING, f"{e}/{bed}/W55/Jnone", f"{c}|upper#{j}"): [7912, 7911]
        for e, bed, j in rungs
        for c in clusterings
    }


def test_a_rung_is_closed_at_its_limit_and_open_above_it(stage2: Stage2) -> None:
    key = (plan.CEILING, "turkiye/quiet/W55/Jnone", "base|upper#6")
    for upper, reading in (([7912, 7911], "CLOSED"), ([7912, 7912], "NOT CLOSED")):
        row = judge(stage2, {key: upper}).ceil_i
        cell = next(
            c
            for c in row["cells"]
            if (c["exponents"], c["bed"], c["W"], c["j"]) == ("turkiye", "quiet", 55, 6)
        )
        assert cell["clustering_known"] == reading
        assert cell["decisive"]
        assert len(row["published"]) == (reading == "CLOSED")
        assert row["bars"] == []  # one exponent set bars nothing


def test_closed_words_and_bars(stage2: Stage2) -> None:
    both = (("turkiye", "quiet", 6), ("nepal", "quiet", 6))
    row = judge(stage2, _closed(*both, clusterings=("base",))).ceil_i
    assert row["published"][0]["words"].endswith(
        "as often as four times in five, even if the clustering were known exactly."
    )
    assert row["published"][0]["direction"] == "too high"
    assert [bar["words"].rpartition(": ")[2] for bar in row["bars"]] == ["none at all"]
    row = judge(stage2, _closed(*both, clusterings=("yield_x2",))).ceil_i
    assert row["published"][1]["words"].endswith(
        "four times in five unless the clustering is known more closely than a factor of two."
    )
    assert row["bars"][0]["words"].endswith("half or twice what was assumed")


def test_other_rungs_are_reported_only(stage2: Stage2) -> None:
    row = judge(stage2, _closed(("turkiye", "quiet", 3), clusterings=("base",))).ceil_i
    assert row["published"] == []
    assert sum(cell["decisive"] for cell in row["cells"]) == 16
    assert row["rep_win"]["range"] == [0.1, 0.4]


def test_an_unfinished_ceiling_is_not_run(stage2: Stage2) -> None:
    absent = {(plan.CEILING, "nepal/active/W110/Jnone", "")}
    assert judge(stage2, absent=absent).ceil_i["status"] == "not_run"


# ---------------------------------------------------------------- GATE-110
GATE_T, GATE_N = "turkiye/active/W110/J0", "nepal/active/W110/J0"


def _gate(opened: tuple[int, int], issued: tuple[int, int]) -> dict[Key, Any]:
    out: dict[Key, Any] = {}
    for slug, n_open, n_issued in zip((GATE_T, GATE_N), opened, issued, strict=True):
        out[(plan.GATE_STEP_1, slug, "base|gate_open")] = n_open
        out[(plan.GATE_STEP_1, slug, "base|not_rejected")] = n_issued
    return out


@pytest.mark.parametrize(
    ("opened", "issued", "verdict", "key"),
    [
        ((28, 40), (1000, 1900), "REACHABLE", None),
        ((28, 40), (999, 1900), "UNDECIDED", "if_undecided"),
        ((27, 13), (1900, 1900), "UNDECIDED", "if_undecided"),
        ((40, 12), (1900, 1900), "NOT REACHABLE", "if_not_reachable"),
    ],
)
def test_step_1_decides_whether_step_2_runs(
    stage2: Stage2, opened: tuple[int, int], issued: tuple[int, int], verdict: str, key: str | None
) -> None:
    made = judge(stage2, _gate(opened, issued))
    row = made.gate_110
    assert row["status"] == verdict
    assert bool(made.follow_up_after_gate()) == (verdict == "REACHABLE") == ("step_2" in row)
    if key is not None:
        assert row["consequence"] == said(stage2.row("GATE-110")[key])


def test_step_2_passes_fails_or_is_unfinished(stage2: Stage2) -> None:
    reachable = _gate((28, 28), (1000, 1000))
    spec = stage2.row("GATE-110")
    judged = (plan.GATE_STEP_2, GATE_N, "yield_x3|not_rejected")
    assert judge(stage2, reachable | {judged: 453}).gate_110["consequence"] == said(
        spec["if_both_pass"]
    )
    failed = judge(stage2, reachable | {judged: 454}).gate_110
    assert failed["step_2"]["verdict"] == "fail"
    assert failed["consequence"] == said(spec["if_step_2_fails"])
    reported = (plan.GATE_STEP_2, GATE_N, "yield_x2|not_rejected")
    assert judge(stage2, reachable | {reported: 2000}).gate_110["step_2"]["verdict"] == "pass"
    unfinished = judge(stage2, reachable, {(plan.GATE_STEP_2, GATE_N, "")}).gate_110
    assert unfinished["step_2"]["verdict"] == "not_run"
    assert "consequence" not in unfinished


def test_every_power_is_printed_as_conditional(stage2: Stage2) -> None:
    row = judge(stage2, _gate((28, 28), (1000, 1000))).gate_110
    words = "conditional; not calibrated against full-schedule power"
    assert f'"{words}"' in said(stage2.raw["not_in_this_file"]["CAL-F"])
    cells = [*row["step_1"]["cells"], *row["step_2"]["cells"]]
    assert len(cells) == 2 + 8 + 5
    for cell in cells:
        assert len(cell["power"]) == 5
        assert cell["power_is"] == words


def test_what_stands_beside_the_verdict_has_its_errors(stage2: Stage2) -> None:
    key = (plan.GATE_STEP_1, GATE_T, "base|rejected")
    cell = judge(stage2, _gate((1, 1), (0, 0)) | {key: 50}).gate_110["step_1"]["cells"][0]
    assert cell["also"]["rejected"] == {
        "replicates": 2000, "count": 50, "rate": 0.025, "binomial_se": 0.003491, "batch_se": 0.025,
    }  # fmt: skip
    assert (cell["also"]["gate_open"]["count"], cell["also"]["gate_open"]["replicates"]) == (1, 40)


# ---------------------------------------------------------------- INT
BED_I = "nepal/quiet/W55/Jnone"
TIE_TS, TIE_BET = "yield_x2|INT-TS|tie|miss", "yield_x2|INT-BET|tie|miss"


def test_an_interval_fails_one_count_above_its_limit(stage2: Stage2) -> None:
    for part, slug, metric, limit in (
        (plan.INT, BED_I, TIE_TS, 310),
        (plan.INT, "turkiye/concentrated/W55/Jnone", "base|INT-TS|flat|miss", 310),
        (plan.PATHS, NA, "INT-TS|ratio_varies|miss", 139),
    ):
        for count, status in ((limit, "pass"), (limit + 1, "fail")):
            row = judge(stage2, {(part, slug, metric): count}).int_row["candidates"]
            assert row["INT-TS"]["status"] == status
            assert row["INT-BET"]["status"] == "pass"
    uncapped = (plan.INT, "nepal/uncapped-quiet/W55/Jnone", "base|INT-BET|tie|miss")
    assert judge(stage2, {uncapped: 311}).int_row["candidates"]["INT-BET"]["status"] == "fail"
    uncapped = (*uncapped[:2], "base|INT-TS|tie|miss")  # reported there, not judged
    assert judge(stage2, {uncapped: 9000}).int_row["candidates"]["INT-TS"]["status"] == "pass"


def test_what_follows_for_the_intervals(stage2: Stage2) -> None:
    outcomes = stage2.row("INT")["outcomes"]
    failing = {(plan.INT, BED_I, TIE_TS): 311}
    row = judge(stage2, failing).int_row
    assert row["candidates"]["INT-TS"]["consequence"] == (
        "The candidate is not adopted at 55 windows."
    )
    assert "consequence" not in row
    row = judge(stage2, failing | {(plan.INT, BED_I, TIE_BET): 311}).int_row
    assert row["consequence"] == "If both fail, design § 5.1 stands: no interval."
    row = judge(stage2).int_row
    held = row["candidates"]["INT-BET"]
    assert held["consequence"] == said(outcomes["level_holds"])
    assert held["wording_if_adopted_later"].startswith('"The true expected count exceeded k_L')
    assert row["consequence"].startswith("If both pass, a pre-registration names the one")


def test_conservative_has_to_be_earned_in_every_cell(stage2: Stage2) -> None:
    def called(changed: dict[Key, Any]) -> str:
        return str(judge(stage2, changed).int_row["candidates"]["INT-TS"]["called"])

    edge = {(plan.INT, BED_I, TIE_TS): 203, (plan.PATHS, TA, "INT-TS|tie|miss"): 70}
    assert called(edge) == "conservative"
    assert called({(plan.INT, BED_I, TIE_TS): 204}) == "nominal 97.5 %"
    assert called({(plan.PATHS, TA, "INT-TS|tie|miss"): 71}) == "nominal 97.5 %"


def test_the_worst_cells_upper_bound_is_printed(stage2: Stage2) -> None:
    changed = {(plan.INT, BED_I, TIE_TS): 310, (plan.PATHS, TA, "INT-TS|tie|miss"): 139}
    rates = judge(stage2, changed).int_row["candidates"]["INT-TS"]["measured_miss_rate"]
    assert (rates["lowest"], rates["highest"]) == (0.0, 0.03475)
    assert rates["highest_upper_99.9"] == pytest.approx(0.045, abs=5e-4)  # the file's own figure
    assert rates["in"] == {"exponents": "turkiye", "bed": "bedT-aftershock_1h", "pair": "tie"}
    assert upper_bound(310, 10_000, 0.999) == pytest.approx(0.037, abs=5e-4)


def test_detection_decides_the_label_and_not_the_admission(stage2: Stage2) -> None:
    key = (plan.INT, BED_I, "base|INT-TS|detected@-6")
    for count, label in ((8123, "uninformative at a factor of two"), (8124, "informative")):
        candidate = judge(stage2, {key: count}).int_row["candidates"]["INT-TS"]
        cell = next(
            c
            for c in candidate["detection"]
            if (c["exponents"], c["bed"], c["j"]) == ("nepal", "quiet", -6)
        )
        assert cell["called"] == label
        assert candidate["status"] == "pass"
    bed_t = (plan.PATHS, NQ, "INT-BET|detected@-6")
    cells = judge(stage2, {bed_t: 3278}).int_row["candidates"]["INT-BET"]["detection"]
    assert [c["bed"] for c in cells if c.get("called") == "informative"] == ["bedT-quiet"]


def test_a_detection_rate_above_the_ceiling_is_published(stage2: Stage2) -> None:
    key = (plan.INT, BED_I, "base|INT-BET|detected@-6")
    # the ceiling is 18 000 of 20 000, so three joint standard errors are 0.0110
    assert judge(stage2, {key: 9100}).int_row["crosscheck"]["above_the_ceiling"] == []
    above = judge(stage2, {key: 9120}).int_row["crosscheck"]["above_the_ceiling"]
    assert [(a["candidate"], a["exponents"], a["bed"]) for a in above] == [
        ("INT-BET", "nepal", "quiet")
    ]


def test_an_unfinished_cell_leaves_a_candidate_not_run_unless_one_failed(stage2: Stage2) -> None:
    absent = {(plan.INT, "turkiye/active/W55/Jnone", "")}
    candidates = judge(stage2, {(plan.INT, BED_I, TIE_TS): 311}, absent).int_row["candidates"]
    assert candidates["INT-TS"]["status"] == "fail"
    assert candidates["INT-BET"]["status"] == "not_run"
    assert "measured_miss_rate" not in candidates["INT-BET"]


def test_misses_among_the_schedules_dom_t_selects(stage2: Stage2) -> None:
    chosen, missed = "selected|schedules", "selected|INT-TS|tie|miss"
    for n, rated in ((99, False), (100, True)):
        changed = {(plan.PATHS, TQ, chosen): n, (plan.PATHS, TQ, missed): 5}
        reported = judge(stage2, changed).int_row["reported_only"]
        cell = reported["misses among the schedules DOM-T selects"][0]
        assert (cell["schedules"], cell["misses"]["INT-TS|tie|miss"]["count"]) == (n, 5)
        assert ({"rate", "binomial_se", "batch_se"} <= set(cell["misses"]["INT-TS|tie|miss"])) == (
            rated
        )


# ---------------------------------------------------------------- IMP-MEAN and IMP-RANK
def test_imp_mean_limits(stage2: Stage2) -> None:
    def status(key: str, value: float) -> str:
        return str(judge(stage2, {(plan.RANKS, NQ, key): value}).rows()["IMP-MEAN"]["status"])

    assert status("imp_mean|sum_of_set_means", 2001.0) == "pass"  # 2.0 = four times 0.5
    assert status("imp_mean|sum_of_set_means", 2001.01) == "fail"
    assert status("imp_mean|windows_within", 2178) == "pass"
    assert status("imp_mean|windows_within", 2177) == "fail"


@pytest.mark.parametrize(
    ("metric", "inside", "outside"),
    [
        ("total", 80, 79),
        ("total", 241, 242),
        ("location", 43, 42),
        ("dispersion", 90, 91),
        ("single", 0, 91),
        ("b_law:pooled", 159, 158),
        ("b_law:-6", 241, 242),
        ("lag_one_sum", 0.00645 * 216_000 - 1e-6, 0.00646 * 216_000),
        ("lag_one_sum", -0.00645 * 216_000 + 1e-6, -0.00646 * 216_000),
    ],
)
def test_imp_rank_limits(stage2: Stage2, metric: str, inside: float, outside: float) -> None:
    key = (plan.RANKS, TA, f"randomised|{metric}")
    assert judge(stage2, {key: inside}).rerun_needed is None
    work = judge(stage2, {key: outside}).rerun_needed
    assert work is not None
    assert (work.config.slug, work.n_units) == (TA, 200)


def test_the_re_run_decides_and_blocks_only_its_own_configuration_while_it_waits(
    stage2: Stage2,
) -> None:
    first = {(plan.RANKS, TA, "randomised|total"): 242}
    waiting = judge(stage2, first, {(plan.RERUN, TA, "")})
    assert waiting.rows()["IMP-RANK"]["status"] == "not_run"
    assert [c.slug for c, reason in waiting.blocks.items() if reason] == [TA]
    passed = judge(stage2, first | {(plan.RERUN, TA, "randomised|total"): 565})
    assert passed.rows()["IMP-RANK"]["status"] == "pass"
    assert set(passed.blocks.values()) == {None}
    failed = judge(stage2, first | {(plan.RERUN, TA, "randomised|total"): 566})
    row = failed.rows()["IMP-RANK"]
    assert (row["status"], row["rerun"]["status"]) == ("fail", "fail")
    assert row["consequence"] == said(stage2.row("IMP-RANK")["if_it_fails"])
    assert None not in failed.blocks.values()


def test_one_failure_is_no_bug_while_another_configuration_is_unfinished(stage2: Stage2) -> None:
    """The budget may end between them. Whether there would have been a re-run is then unknown."""
    absent = {(plan.RANKS, NA, "")}
    made = judge(stage2, {(plan.RANKS, TQ, "randomised|total"): 242}, absent)
    row = made.rows()["IMP-RANK"]
    assert made.follow_up_after_ranks() == []
    assert row["status"] == "not_run"
    assert "consequence" not in row
    assert row["cells"][0]["status"] == "fail"
    assert row["rerun"]["reason"].startswith("re-run not reached")
    assert [c.slug for c, reason in made.blocks.items() if reason] == [TQ, NA]
    two = {(plan.RANKS, slug, "randomised|total"): 242 for slug in (TQ, NQ)}
    made = judge(stage2, two, absent)
    assert made.rows()["IMP-RANK"]["status"] == "fail"
    assert "rerun" not in made.rows()["IMP-RANK"]
    assert None not in made.blocks.values()


def test_two_failing_configurations_get_no_re_run(stage2: Stage2) -> None:
    both = {(plan.RANKS, slug, "randomised|total"): 242 for slug in (TA, NQ)}
    made = judge(stage2, both)
    assert made.follow_up_after_ranks() == []
    assert made.rows()["IMP-RANK"]["status"] == "fail"


def test_a_failed_check_blocks_every_bed_t_row_and_hides_its_counts(stage2: Stage2) -> None:
    made = judge(stage2, {(plan.RANKS, NQ, "imp_mean|windows_within"): 0})
    rows = made.rows()
    assert rows["IMP-MEAN"]["status"] == "fail"
    assert (rows["RANK-T"]["status"], rows["DOM-T"]["status"]) == ("not_run", "not_run")
    assert made.controls["PC-1"]["status"] == "not_run"
    assert made.controls["PC-5"]["status"] == "did_not_fire"
    for candidate in rows["INT"]["candidates"].values():
        assert candidate["status"] == "not_run"
        on_bed_t = [c for c in candidate["cells"] if c["bed"].startswith("bedT-")]
        assert {c["status"] for c in on_bed_t} == {"blocked"}
        assert not any("count" in c for c in on_bed_t)
    text = json.dumps([rows["RANK-T"], rows["DOM-T"], made.controls["PC-1"]])
    assert '"count"' not in text


def test_an_unfinished_configuration_blocks_itself_alone(stage2: Stage2) -> None:
    made = judge(stage2, absent={(plan.RANKS, NA, "")})
    cells = made.int_cells["INT-BET"]
    assert {c["bed"] for c in cells if c["status"] == "blocked"} == {"bedT-aftershock_1h"}
    assert sum(c["status"] == "blocked" for c in cells) == 1
    assert made.rows()["DOM-T"]["status"] == "not measured"  # it reads the quiet ones alone
    # Bed I alone can still fail a candidate
    failed = judge(stage2, {(plan.INT, BED_I, TIE_BET): 311}, {(plan.RANKS, NA, "")})
    assert failed.int_row["candidates"]["INT-BET"]["status"] == "fail"


# ---------------------------------------------------------------- RANK-T
def _rank_t(stage2: Stage2, **counts: int) -> dict[str, Any]:
    names = {"b_law": "b_law:6@0.05", "b_law_025": "b_law:pooled@0.025"}
    changed = {(plan.RANKS, NQ, names.get(name, name)): n for name, n in counts.items()}
    return judge(stage2, changed).rank_t


def test_rank_t_limits(stage2: Stage2) -> None:
    limits = {"total": 241, "location": 90, "dispersion": 90, "b_law": 241, "b_law_025": 129}
    assert _rank_t(stage2, **limits)["status"] == "pass"
    for name, limit in limits.items():
        assert _rank_t(stage2, **{name: limit + 1})["status"] == "fail", name


def test_what_follows_for_the_rank_components(stage2: Stage2) -> None:
    passes = said(stage2.row("RANK-T")["if_it_passes"])
    words = _rank_t(stage2)["consequence"]
    assert words["location"] == words["test_of_B_law"] == passes
    words = _rank_t(stage2, location=91)["consequence"]
    assert words["location"].startswith("The failing component reverts to its randomised form")
    assert words["dispersion"] == passes
    words = _rank_t(stage2, total=242)["consequence"]
    assert words["location"] == words["dispersion"] == words["total"]
    assert words["total"].startswith("If `total` fails while location and dispersion pass")
    assert words["total"].endswith("stays as IMP-RANK judged it.")
    words = _rank_t(stage2, b_law=242)["consequence"]
    assert words["test_of_B_law"].endswith("that test reverts.")
    words = _rank_t(stage2, b_law_025=130)["consequence"]
    assert words["test_of_B_law"] == passes
    assert "two of three regions" in words["test_of_B_law_at_0.025"]


def test_rank_t_reports_sides_extensions_and_kish(stage2: Stage2) -> None:
    changed = {(plan.RANKS, NQ, "location_low"): 11, (plan.RANKS, NQ, "windows_extended"): 77}
    cell = judge(stage2, changed).rank_t["reported"][1]
    assert (cell["sides"]["location_low"]["count"], cell["windows_extended"]) == (11, 77)
    for counted in (cell["single_window"], *cell["sides"].values()):
        assert {"replicates", "rate", "binomial_se", "batch_se"} <= set(counted)
    assert cell["kish_effective_windows"]["mean"] == 6.0


# ---------------------------------------------------------------- DOM-T
def _dom(slug: str, qualify: int, **counts: int) -> dict[Key, Any]:
    prefix = "planted_magnitude|"
    out: dict[Key, Any] = {(plan.RANKS, slug, f"{prefix}schedules"): qualify}
    return out | {(plan.RANKS, slug, f"{prefix}{name}"): n for name, n in counts.items()}


def test_fewer_than_a_hundred_schedules_are_not_measured(stage2: Stage2) -> None:
    row = judge(stage2, _dom(TQ, 99, total=60)).dom_t
    assert row["status"] == "not measured"
    assert row["cells"][0]["qualify"] == 99
    assert "rejections" not in row["cells"][0]
    assert "changes" in row["consequence"]
    assert judge(stage2, _dom(TQ, 100)).dom_t["status"] == "reported"


def test_each_rejection_has_its_own_nominal_rate(stage2: Stage2) -> None:
    # of 200: the 99.9 % lower limit of 10 is 0.0150, below 0.05/3 = 0.0167, and of 11 0.0178
    for count, above in ((10, False), (11, True)):
        row = judge(stage2, _dom(TQ, 200, single=count, total=count)).dom_t
        assert row["by_rejection"]["single_window"]["above_nominal"] == above
        assert not row["by_rejection"]["total"]["above_nominal"]  # its nominal rate is 0.05
    words = row["by_rejection"]["single_window"]["consequence"]
    assert "this law, at these constants, is rejected this often when it is true" in words
    assert len(row["by_rejection"]) == 7


def test_dom_t_has_its_errors_and_says_which_rules_decide_nothing(stage2: Stage2) -> None:
    row = judge(stage2, _dom(TQ, 200, single=20)).dom_t
    found = row["cells"][0]["rejections"]["single_window"]
    assert (found["count"], found["out_of"], found["rate"]) == (20, 200, 0.1)
    assert found["binomial_se"] == 0.021213
    assert found["batch_se"] == 0.0  # all of them in one batch, so there is no spread to see
    assert row["cells"][0]["qualify_se"]["binomial"] == round(math.sqrt(0.05 * 0.95 / 4000), 6)
    others = row["published_without_consequence"]
    assert set(others) == {"rules", "lower_magnitude", "half_in_one_window"}
    assert "is a rule on counts, is printed as such, and overstates the effect" in others["rules"]


def test_the_higher_of_two_measured_rates_is_printed(stage2: Stage2) -> None:
    row = judge(stage2, _dom(TQ, 200, single=60) | _dom(NQ, 100, single=40)).dom_t
    assert row["by_rejection"]["single_window"]["rate"] == 0.4
    row = judge(stage2, _dom(TQ, 200, single=60) | _dom(NQ, 99, single=40)).dom_t
    assert row["by_rejection"]["single_window"]["rate"] == 0.3


# ---------------------------------------------------------------- controls and predictions
def test_the_controls_fire_at_their_marks(stage2: Stage2) -> None:
    fires = {
        (plan.PC_5, "*", "misses"): 500,
        (plan.PATHS, TA, "PC-1|windows"): 1000,
        (plan.PATHS, TA, "PC-1|rejected"): 100,
    }
    controls = judge(stage2, fires).controls
    assert {row["status"] for row in controls.values()} == {"fired"}
    silent = fires | {(plan.PC_5, "*", "misses"): 499, (plan.PATHS, TA, "PC-1|rejected"): 99}
    for row in judge(stage2, silent).controls.values():
        assert row["status"] == "did_not_fire"
        assert row["consequence"] == "the old procedure was not shown to fail on this bed"


def test_pc_1_has_the_error_of_clustered_windows(stage2: Stage2) -> None:
    counts = {(plan.PATHS, TA, "PC-1|windows"): 1000, (plan.PATHS, TA, "PC-1|rejected"): 100}
    cell = next(c for c in judge(stage2, counts).controls["PC-1"]["cells"] if c["decides"])
    assert (cell["windows"], cell["rejected"], cell["rate"]) == (1000, 100, 0.1)
    assert (cell["binomial_se"], cell["batch_se"]) == (0.009487, 0.0)
    none = next(c for c in judge(stage2).controls["PC-1"]["cells"] if c["decides"])
    assert (none["windows"], none["status"]) == (0, "did_not_fire")
    assert "rate" not in none


def test_pc_1_may_reject_more_windows_than_there_are_schedules(stage2: Stage2) -> None:
    """A schedule holds up to 55 windows, so the count is a share of windows, never of schedules."""
    counts = {(plan.PATHS, TA, "PC-1|windows"): 12000, (plan.PATHS, TA, "PC-1|rejected"): 6000}
    cell = next(c for c in judge(stage2, counts).controls["PC-1"]["cells"] if c["decides"])
    assert (cell["windows"], cell["rejected"], cell["rate"]) == (12000, 6000, 0.5)
    assert cell["status"] == "fired"


def test_predictions_stand_beside_what_happened(stage2: Stage2) -> None:
    changed = (
        _closed(
            *((e, "quiet", j) for e in ("turkiye", "nepal") for j in (6, -6)), clusterings=("base",)
        )
        | _gate((40, 40), (999, 999))
        | _dom(TQ, 150, single=40)
    )
    found = judge(stage2, changed).predictions()
    assert [p["as_predicted"] for p in found] == [True] * 5
    assert [p["prediction"] for p in found] == [
        said(text) for text in stage2.raw["provenance_and_scope"]["predictions"]
    ]
    contradicted = (
        _gate((40, 40), (1000, 999))
        | {(plan.RANKS, TA, "total"): 242, (plan.INT, BED_I, "base|INT-TS|detected@-6"): 8124}
        | _dom(TQ, 150, single=0)
    )
    assert [p["as_predicted"] for p in judge(stage2, contradicted).predictions()] == [False] * 5

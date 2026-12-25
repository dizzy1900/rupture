"""SYNTHETIC. Judging: integer limits, the single re-run, and ``not_run``. Counts are invented."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from rupture.scoring.calibration import judge, plan, rows, stage1
from rupture.scoring.calibration.frozen import Frozen
from rupture.scoring.calibration.plan import Work
from rupture.scoring.calibration.rows import Counts

Batches = dict[int, Counts]


def _claims(per_work: Callable[[Work], int]) -> Callable[[Work], Batches]:
    """Three-region batches whose first batch carries the whole count of challenger 6."""

    def load(work: Work) -> Batches:
        if work.row not in ("CAL-C-e", "CAL-C-e:rerun"):
            return {}
        count = per_work(work)
        return {
            b: {"claim:6": count if b == 0 else 0, "claim:-6": 0} for b in range(work.n_batches)
        }

    return load


def _is_first(work: Work) -> bool:
    return work.config.slug == "turkiye/quiet/W55/J999"


def test_the_limit_is_an_integer_and_inclusive(frozen: Frozen) -> None:
    assert judge.cal_c(frozen, _claims(lambda _: 129))["e"].status == judge.PASS
    failed = judge.cal_c(frozen, _claims(lambda _: 130))["e"]
    assert failed.status == judge.FAIL
    assert failed.rerun is None
    assert sum(c["status"] == judge.FAIL for c in failed.cells) == 12


def test_a_single_failing_cell_is_re_run_once_and_the_re_run_decides(frozen: Frozen) -> None:
    def load(count: int) -> Callable[[Work], Batches]:
        return _claims(lambda w: count if w.row.endswith("rerun") else 130 if _is_first(w) else 0)

    for count, status in ((565, judge.PASS), (566, judge.FAIL)):
        result = judge.cal_c(frozen, load(count))["e"]
        assert result.status == status
        assert result.rerun is not None
        assert result.rerun["replicates"] == 10_000
        assert result.rerun["count"] == count


def test_an_unfinished_re_run_or_cell_is_not_run_and_quotes_no_rate(frozen: Frozen) -> None:
    whole = _claims(lambda w: 130 if _is_first(w) else 0)

    def without_rerun(work: Work) -> Batches:
        return {} if work.row.endswith("rerun") else whole(work)

    result = judge.cal_c(frozen, without_rerun)["e"]
    assert result.status == judge.NOT_RUN
    assert result.needs is not None
    assert result.needs.row == "CAL-C-e:rerun"

    def one_batch_short(work: Work) -> Batches:
        batches = whole(work)
        if _is_first(work):
            batches.pop(7, None)
        return batches

    result = judge.cal_c(frozen, one_batch_short)["e"]
    assert result.status == judge.NOT_RUN
    unfinished = [c for c in result.cells if c["status"] == judge.NOT_RUN]
    assert len(unfinished) == 2
    assert not any({"count", "rate"} & set(c) for c in unfinished)


def test_the_limits_are_read_from_the_frozen_file(frozen: Frozen) -> None:
    def nothing(_: Work) -> Batches:
        return {}

    parts = judge.cal_a(frozen, nothing)
    assert {name: parts[name].cells[0]["limit"] for name in parts if name != "reported"} == {
        "total": 241,
        "location": 90,
        "dispersion": 90,
        "test_of_B_law": 241,
    }
    assert len(parts["test_of_B_law"].cells) == 76
    assert len(judge.cal_c(frozen, nothing)["b"].cells) == 460
    assert len(judge.cal_d(frozen, nothing).cells) == 1536
    assert len(judge.cal_e(frozen, nothing).cells) == 104


def test_a_cal_b_method_needs_both_limits_in_every_judged_cell(frozen: Frozen) -> None:
    def load(high: int, low: int) -> Callable[[Work], Batches]:
        def batches(work: Work) -> Batches:
            out: Batches = {}
            for b in range(work.n_batches):
                share = {"high": high if b == 0 else 0, "low": low if b == 0 else 0}
                out[b] = {f"{m}:{s}": n for m in judge.CAL_B_METHODS for s, n in share.items()}
            return out

        return batches

    for (high, low), status in {
        (50, 50): judge.PASS,
        (80, 20): judge.PASS,
        (81, 19): judge.FAIL,
        (35, 35): judge.FAIL,
        (65, 65): judge.FAIL,
    }.items():
        verdicts = judge.cal_b(frozen, load(high, low)).extra["by_method"]
        assert verdicts["t"] == {"W55": status, "W110": status}


def test_a_cal_e_pass_that_never_supports_the_true_law_says_so(frozen: Frozen) -> None:
    def load(true_law: int, wrong_law: int = 0) -> Callable[[Work], Batches]:
        def batches(work: Work) -> Batches:
            one: Counts = {}
            for name in ("base", *frozen.wrong_tail_truths):
                one |= {f"{name}|power:{alt}": 0 for alt in (*rows.GATE, "doubled_yield")}
                one |= {f"{name}|rejected": 0, f"{name}|not_rejected_doubled_gate": 0}
                one[f"{name}|not_rejected"] = true_law if name == "base" else wrong_law
            return dict.fromkeys(range(work.n_batches), one) if work.row == "CAL-E" else {}

        return batches

    empty = judge.cal_e(frozen, load(0))
    assert empty.status == judge.PASS
    assert empty.extra["reading"] == judge.CAL_E_EMPTY_PASS
    supported = judge.cal_e(frozen, load(1))
    assert supported.status == judge.PASS
    assert "reading" not in supported.extra
    failed = judge.cal_e(frozen, load(0, wrong_law=50))
    assert failed.status == judge.FAIL
    assert "reading" not in failed.extra


def test_chunks_are_resumed_and_foreign_ones_ignored(frozen: Frozen, tmp_path: Path) -> None:
    work = plan.first_runs(frozen, "CAL-C-e")[0]
    store = stage1.Store(tmp_path, frozen, "engine-1", "commit")
    store.write(work, 0, [{"claim:6": 1}, {"claim:6": 2}], 0.1)
    again = stage1.Store(tmp_path, frozen, "engine-1", "commit")
    assert again.load(work) == {0: {"claim:6": 1}, 1: {"claim:6": 2}}
    assert next(stage1._missing(work, again))[1] == 2
    assert stage1.Store(tmp_path, frozen, "engine-2", "commit").load(work) == {}


def test_the_rendered_result_is_json(frozen: Frozen) -> None:
    value = {"rows": {"a": {"cells": [{"x": 1}, {"x": 2}], "e": [], "s": "\u2264"}}, "n": None}
    text = stage1.render(value)
    assert json.loads(text) == value
    assert text.count("\n") > 5

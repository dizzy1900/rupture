"""The committed stage 1 evidence: frozen first, never edited, judged by its own limits.

Everything here is SYNTHETIC. Until ``validate-inference`` exists (design section 16, stage 4) these
tests are what re-asserts the limits. A shallow clone fails them, as it fails ``validate-prereg``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from rupture.preregistration import ancestry
from rupture.scoring.calibration import candidates as cand
from rupture.scoring.calibration import judge, plan, rows, stage1
from rupture.scoring.calibration.frozen import FROZEN_PATH, Frozen, git_blob_hash
from rupture.scoring.calibration.rows import Streams

FROZEN_BLOB = "090919db4cc7a9ce7a2551eaf00b8b789e4ad061"
RESULT_PATH = "experiments/_inference-calibration/2026-12-24-stage-1.result.json"
FINAL = {"pass", "fail", "not_run"}

Row = dict[str, Any]


@pytest.fixture(scope="module")
def result(repo_root: Path) -> Row:
    if not (repo_root / RESULT_PATH).is_file():
        pytest.skip(f"stage 1 is unfinished: no {RESULT_PATH} (see the README beside it)")
    loaded: Row = json.loads((repo_root / RESULT_PATH).read_text(encoding="utf-8"))
    return loaded


def _only_add_commit(repo_root: Path, path: str) -> str:
    assert not ancestry.is_shallow_repository(repo_root), ancestry.SHALLOW_REMEDY
    commits = ancestry.add_commits(repo_root, path)
    assert len(commits) == 1, f"{path} was added {len(commits)} times"
    return commits[0]


# ---------------------------------------------------------------- the frozen file
def test_the_frozen_file_has_not_changed(repo_root: Path) -> None:
    """Its blob hash seeds every stream. A change of design is a new dated file."""
    assert git_blob_hash((repo_root / FROZEN_PATH).read_bytes()) == FROZEN_BLOB


def test_the_frozen_file_was_committed_once_and_never_edited(repo_root: Path) -> None:
    added = _only_add_commit(repo_root, FROZEN_PATH)
    assert git_blob_hash(ancestry.blob_at(repo_root, added, FROZEN_PATH)) == FROZEN_BLOB
    assert ancestry.commits_after(repo_root, added, FROZEN_PATH) == ()


def test_the_frozen_file_precedes_the_code_and_the_code_the_result(
    repo_root: Path, result: Row
) -> None:
    frozen_commit = _only_add_commit(repo_root, FROZEN_PATH)
    result_commit = _only_add_commit(repo_root, RESULT_PATH)
    ran = result["code"]["engine_commits"]
    assert ran
    assert result["frozen_file"] == {
        "path": FROZEN_PATH,
        "git_blob": FROZEN_BLOB,
        "commit": frozen_commit,
    }
    written = [ancestry.earliest_add_commit(repo_root, name) for name in stage1.ENGINE]
    for code_commit in written:
        assert code_commit != frozen_commit
        assert ancestry.is_ancestor(repo_root, frozen_commit, code_commit)
    for run_commit in ran:
        assert all(ancestry.is_ancestor(repo_root, c, run_commit) for c in written)
        assert run_commit != result_commit
        assert ancestry.is_ancestor(repo_root, run_commit, result_commit)


def test_the_calibrated_code_is_the_code_in_the_tree(repo_root: Path, result: Row) -> None:
    """If this fails, a statistic changed after it was calibrated: run stage 1 again."""
    assert stage1.engine_hash(repo_root) == result["code"]["engine_sha256"]


# ---------------------------------------------------------------- the result
def test_every_output_says_it_is_synthetic(result: Row) -> None:
    assert result["label"] == "SYNTHETIC"
    everything = {**result["rows"], **result["positive_controls"]}
    assert all(row["label"] == "SYNTHETIC" for row in everything.values())


def _limits(frozen: Frozen) -> dict[str, tuple[int, int]]:
    a, c, d, e = (frozen.row(f"CAL-{x}") for x in "ACDE")
    out = {
        f"CAL-A {name}": (a["pass_if"][name]["max_count"], a["rerun_max_count"][name])
        for name in ("total", "location", "dispersion", "test_of_B_law")
    }
    three = c["e_three_regions"]
    out["CAL-C b"] = (c["b_accept_if"]["max_count"], c["b_rerun_max_count"])
    out["CAL-C e"] = (three["accept_if"]["max_count"], three["rerun_max_count"])
    out["CAL-D"] = (d["accept_if"]["max_count"], d["rerun_max_count"])
    out["CAL-E"] = (e["accept_if"]["max_count"], e["rerun_max_count"])
    return out


def test_rows_judged_on_a_maximum_follow_from_their_counts(frozen: Frozen, result: Row) -> None:
    for name, (limit, rerun_limit) in _limits(frozen).items():
        row = result["rows"][name]
        cells = row["cells"]
        assert all(cell["limit"] == limit for cell in cells), name
        if any(cell["status"] == "not_run" for cell in cells):
            assert row["status"] == "not_run", name
            continue
        failing = [cell for cell in cells if cell["count"] > limit]
        assert [c for c in cells if c["status"] == "fail"] == failing, name
        if len(failing) == 1 and row["status"] != "not_run":
            assert row["rerun"]["replicates"] == 10_000, name
            assert row["status"] == ("pass" if row["rerun"]["count"] <= rerun_limit else "fail")
        elif len(failing) != 1:
            assert row["status"] == ("fail" if failing else "pass"), name


def test_a_failed_row_states_its_frozen_consequence(frozen: Frozen, result: Row) -> None:
    c = frozen.row("CAL-C")
    texts = {f"CAL-A {n}": frozen.row("CAL-A")["if_it_fails"] for n in ("total", "location")}
    texts |= {
        "CAL-C b": c["b_if_it_fails"],
        "CAL-C e": c["e_three_regions"]["if_it_fails"],
        "CAL-D": frozen.row("CAL-D")["if_it_fails"],
        "CAL-E": frozen.row("CAL-E")["if_it_fails"],
    }
    for name, text in texts.items():
        row = result["rows"][name]
        expected = " ".join(text.split()) if row["status"] == "fail" else None
        assert row.get("consequence") == expected, name


def test_an_empty_cal_e_pass_is_reported_in_the_frozen_words(result: Row) -> None:
    row = result["rows"]["CAL-E"]
    true_law = [c for c in row["reported_cells"] if c["forecast"] == "base"]
    assert len(true_law) == 16
    empty = row["status"] == "pass" and all(c.get("count") == 0 for c in true_law)
    assert row.get("reading") == (judge.CAL_E_EMPTY_PASS if empty else None)


def test_implementation_checks_passed_before_anything_is_read(frozen: Frozen, result: Row) -> None:
    assert result["rows"]["IMP-ID"]["status"] == "pass"
    row = result["rows"]["IMP-1"]
    assert row["status"] == "pass"
    limits = frozen.row("IMP-1")["pass_if"]
    band = limits["randomised_two_sided_at_0.05"]
    failing = [
        cell
        for cell in row["cells"]
        if not (
            band["min_count"] <= cell["randomised_two_sided"] <= band["max_count"]
            and cell["conservative_p_two"] <= limits["conservative_p_two_at_0.05"]["max_count"]
            and cell["kolmogorov_distance"] <= limits["kolmogorov_distance_of_u"]["max"]
        )
    ]
    assert len(row["cells"]) == 16
    assert len(failing) <= 1
    assert bool(failing) == ("rerun" in row)


def test_no_unfinished_cell_quotes_a_rate(result: Row) -> None:
    for row in (*result["rows"].values(), *result["positive_controls"].values()):
        assert row["status"] in FINAL | {"reported", "fired", "did_not_fire"}
        for cell in row["cells"]:
            if cell["status"] == "not_run":
                assert not {"count", "rate", "counts"} & set(cell)


def test_an_interval_method_is_admitted_only_by_its_cells(frozen: Frozen, result: Row) -> None:
    row = result["rows"]["CAL-B"]
    accept = frozen.row("CAL-B")["accept_if"]
    low, high = accept["misses"]["min_count"], accept["misses"]["max_count"]
    side = accept["misses_on_either_side"]["max_count"]
    for method, verdicts in row["by_method"].items():
        for length, verdict in verdicts.items():
            cells = [
                c
                for c in row["cells"]
                if c["method"] == method and f"W{c['W']}" == length and c["judged"]
            ]
            assert len(cells) == (6 if length == "W55" else 4)
            if any(c["status"] == "not_run" for c in cells):
                assert verdict == "not_run"
                continue
            met = all(
                low <= c["count"] <= high and max(c["high_side"], c["low_side"]) <= side
                for c in cells
            )
            assert verdict == ("pass" if met else "fail"), (method, length)


# ---------------------------------------------------------------- the code reproduces it
def test_the_code_reproduces_a_committed_control_exactly(frozen: Frozen, result: Row) -> None:
    """All 2 000 schedules of PC-2, from the frozen seeds."""
    work = plan.first_runs(frozen, "PC-2")[0]
    count = 0
    for batch in range(work.n_batches):
        found = work.run(frozen, batch)
        count += int(found["t:high"]) + int(found["t:low"])  # type: ignore[arg-type]
    committed = result["positive_controls"]["PC-2"]["cells"][0]
    assert committed["exponents"] == work.config.exponents
    assert count == committed["count"]


def test_the_code_reproduces_a_committed_interval_cell_exactly(frozen: Frozen, result: Row) -> None:
    """The t-interval of CAL-B on the concentrated bed, all 2 000 schedules."""
    work = next(w for w in plan.first_runs(frozen, "CAL-B") if w.config.bed == "concentrated")
    config = work.config
    means = frozen.window_means(config.bed, config.n_windows)
    law = frozen.schedule(config.exponents, "base", means)
    high = low = 0
    for batch in range(work.n_batches):
        streams = Streams(frozen, "CAL-B", config, batch)
        observed = law.draw(rows.BATCH, streams.open("observe:base"))
        lower, upper = cand.t_interval(rows.tie_pair_differences(streams, observed, means), 0.95)
        high, low = high + int((lower > 0).sum()), low + int((upper < 0).sum())
    cell = next(
        c
        for c in result["rows"]["CAL-B"]["cells"]
        if (c["exponents"], c["bed"], c["method"]) == (config.exponents, "concentrated", "t")
    )
    assert (high, low) == (cell["high_side"], cell["low_side"])

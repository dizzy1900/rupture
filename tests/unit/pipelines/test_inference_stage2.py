"""SYNTHETIC. The stage 2 runner, end to end, on an invented file with other laws, sizes and seeds.

Nothing here touches a frozen cell: the invented file's hash, which seeds every stream, is its own.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import replace
from functools import lru_cache
from pathlib import Path
from typing import Any

import pytest
import yaml

from rupture.pipelines import inference_stage2 as runner
from rupture.pipelines import inference_stage2_units as units
from rupture.scoring.calibration import stage2_plan as plan
from rupture.scoring.calibration.stage2_frozen import (
    BED_T,
    BED_T_RERUN,
    STAGE2_PATH,
    Stage2,
    load_stage2,
)
from tests.unit.scoring.calibration.stage2.made_up import made_up_whole

ROOT = Path(__file__).resolve().parents[3]
RESULT = "experiments/_inference-calibration/2026-12-26-stage-2.result.json"
LINE = re.compile(
    r"(further work|(CEIL-I|REP-WIN|GATE-110-step-1|INT-bed-I|PC-5|BED-T-(paths|ranks)) \S+: "
    r"chunk \d+ of \d+), [\d.]+ s of CPU, [\d.]+ s; [\d.]+ CPU-hours used"
)
OTHER_LINES = (
    r"projected total: [\d.]+ CPU-hours, [\d.]+ if one Bed T configuration has to be run again; "
    r"the budget is [\d.e-]+",
    r"work remains|nothing is left to run|the CPU budget is used up",
)


_modules_used = lru_cache(runner.modules_used)  # so does this, and no file changes meanwhile


def _place(folder: Path, change: Callable[[dict[str, Any]], None] = lambda _: None) -> Path:
    """A root that holds an invented frozen file and nothing else."""
    raw = made_up_whole(load_stage2(ROOT))
    change(raw)
    path = folder / "root" / STAGE2_PATH
    path.parent.mkdir(parents=True)
    path.write_text(yaml.safe_dump(raw, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return folder / "root"


@pytest.fixture(autouse=True)
def _no_git_and_one_engine(monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest) -> None:
    if request.function is not test_a_real_run_needs_a_clean_tree_and_an_unedited_file:
        monkeypatch.setattr(runner, "clean_commit", lambda _: "c" * 40)
        monkeypatch.setattr(runner, "frozen_file_commit", lambda _: "f" * 40)
    if request.function is not test_prose_does_not_change_the_engine_and_code_does:
        monkeypatch.setattr(runner, "engine_hash", lambda: "e" * 64)  # takes 0.4 s each time
        monkeypatch.setattr(runner, "modules_used", _modules_used)


@pytest.fixture(scope="module")
def finished(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path, list[str]]:
    """``(root, chunks, everything said)`` of a whole run that was interrupted once."""
    folder = tmp_path_factory.mktemp("stage2")
    root, chunks, said = _place(folder), folder / "chunks", []
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(runner, "clean_commit", lambda _: "c" * 40)
        patch.setattr(runner, "engine_hash", lambda: "e" * 64)
        patch.setattr(runner, "_say", said.append)
        with pytest.raises(runner.RunError, match="time the first batch"):
            runner.run(root, chunks, 0.0, 1)
        assert runner.time_first_batches(root, chunks) == runner.DONE
        with pytest.raises(runner.RunError, match="missing"):
            runner.assemble(root, chunks)
        assert runner.run(root, chunks, 0.0, 1) == runner.WORK_REMAINS
        assert runner.run(root, chunks, 1e9, 1) == runner.DONE
        n = len(list(chunks.glob("*.json")))
        assert runner.run(root, chunks, 1e9, 1) == runner.DONE
        assert len(list(chunks.glob("*.json"))) == n
    return root, chunks, said


@pytest.fixture
def copied(finished: tuple[Path, Path, list[str]], tmp_path: Path) -> tuple[Path, Path]:
    root, chunks, _ = finished
    shutil.copytree(root, tmp_path / "root")
    shutil.copytree(chunks, tmp_path / "chunks")
    return tmp_path / "root", tmp_path / "chunks"


# ---------------------------------------------------------------- the whole run
def test_a_run_says_times_and_sizes_only(finished: tuple[Path, Path, list[str]]) -> None:
    said = finished[2]
    assert len(said) > 40
    for line in said:
        assert LINE.fullmatch(line) or any(re.fullmatch(p, line) for p in OTHER_LINES), line
    assert not any("step-2" in line or "rerun" in line for line in said)
    assert sum(line.startswith("further work, ") for line in said) == 2  # GATE-110 step 2 ran


def test_the_result_holds_what_the_file_asks_for(copied: tuple[Path, Path]) -> None:
    root, chunks = copied
    path = runner.assemble(root, chunks)
    assert path == root / RESULT
    result = json.loads(path.read_text(encoding="utf-8"))
    frozen = load_stage2(root)
    assert result["label"] == "SYNTHETIC"
    assert result["frozen_file"] == {
        "path": STAGE2_PATH,
        "git_blob": frozen.blob,
        "commit": "f" * 40,
    }
    assert result["code"]["run_commits"] == ["c" * 40]
    hashed = result["code"]["module_sha256"]
    assert {"rupture.scoring.rank", "rupture.adapters.forecasting.etas_batch"} <= set(hashed)
    assert {"numpy", "scipy", "python"} <= set(result["versions_recorded_by_chunks"][0])
    assert result["cpu_hours"]["budget"] == 30
    assert (result["ended_early"], result["not_finished"]) == (False, [])
    rows = result["rows"]
    assert list(rows) == [
        "CEIL-I", "GATE-110", "INT", "IMP-MEAN", "IMP-RANK", "RANK-T", "DOM-T", "support_rule",
    ]  # fmt: skip
    assert "not_run" not in {row["status"] for row in rows.values()}
    assert rows["GATE-110"]["step_2"]["verdict"] in ("pass", "fail")
    cell = rows["RANK-T"]["by_component"]["total"]["cells"][0]
    assert {"exponents", "bed", "W", "replicates", "count", "limit", "binomial_se", "batch_se"} <= (
        set(cell)
    )
    assert len(result["predictions"]) == 5
    with pytest.raises(runner.RunError, match="written once"):
        runner.assemble(root, chunks)


def test_a_missing_chunk_stops_the_judging(copied: tuple[Path, Path]) -> None:
    root, chunks = copied
    next(iter(sorted(chunks.glob("BED-T-ranks*")))).unlink()
    with pytest.raises(runner.RunError, match="chunks are missing"):
        runner.assemble(root, chunks)
    assert not (root / RESULT).exists()


REASON = "a unit test: an invented bug"


def test_chunks_of_other_code_do_not_count_and_need_a_reason(copied: tuple[Path, Path]) -> None:
    root, chunks = copied
    old = next(iter(sorted(chunks.glob("PC-5*"))))
    content = json.loads(old.read_text(encoding="utf-8"))
    content |= {"engine": "0" * 64, "commit": "0" * 40, "cpu_seconds": 3600.0}
    (chunks / "PC-5~old.json").write_text(json.dumps(content), encoding="utf-8")
    for reason in (None, "an invented bug", "RANK-T: it failed", "a unit test: "):
        with pytest.raises(runner.RunError, match="IMP-MEAN, IMP-RANK, a unit test, a disagreemen"):
            runner.assemble(root, chunks, reason)
    with pytest.raises(runner.RunError, match="IMP-RANK did not fail"):
        runner.assemble(root, chunks, "IMP-RANK: it failed")
    result = json.loads(runner.assemble(root, chunks, REASON).read_text("utf-8"))
    assert result["cpu_hours"]["used"] > 1.0  # what superseded chunks used is used
    (old_rows,) = result["superseded"]
    assert (old_rows["shown_by"], old_rows["reason"]) == ("a unit test", "an invented bug")
    assert old_rows["positive_controls"]["PC-5"]["status"] in ("fired", "did_not_fire")
    assert old_rows["rows"]["RANK-T"]["status"] == "not_run"


def _as_run_by(chunks: Path, engine: str) -> None:
    """The same chunks again, as another engine would have left them."""
    for path in list(chunks.glob("*~eeeeeeee.json")):
        content = json.loads(path.read_text(encoding="utf-8")) | {"engine": engine}
        name = path.name.replace("eeeeeeee", engine[:8])
        (chunks / name).write_text(json.dumps(content), encoding="utf-8")


def test_a_bug_found_after_a_result_leaves_its_rows_in_the_next_one(
    copied: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    root, chunks = copied
    first = json.loads(runner.assemble(root, chunks).read_text("utf-8"))
    path = root / RESULT
    held = path.read_bytes()
    for new in "ab":  # two bugs, one after the other
        monkeypatch.setattr(runner, "engine_hash", lambda new=new: new * 64)
        with pytest.raises(runner.RunError, match="time the first batch"):
            runner.run(root, chunks, 1.0, 1)
        with pytest.raises(runner.RunError, match="missing"):
            runner.assemble(root, chunks, REASON)
        _as_run_by(chunks, new * 64)
        with pytest.raises(runner.RunError, match="superseded"):
            runner.assemble(root, chunks)
        assert path.read_bytes() == held
        second = json.loads(runner.assemble(root, chunks, f"a unit test: {new}").read_text("utf-8"))
        held = path.read_bytes()
    assert second["code"]["engine_sha256"] == "b" * 64
    told = second["superseded"]
    assert [(e["engine_sha256"][0], e["reason"]) for e in told] == [("e", "a"), ("a", "b")]
    assert told[0]["rows"] == first["rows"]
    assert told[0]["positive_controls"] == first["positive_controls"]
    with pytest.raises(runner.RunError, match="written once"):
        runner.assemble(root, chunks, REASON)


def test_a_bug_in_the_judging_keeps_the_counts_and_the_rows_it_gave(
    copied: tuple[Path, Path],
) -> None:
    """The engine is the same, so nothing is run again."""
    root, chunks = copied
    path = runner.assemble(root, chunks)
    first = json.loads(path.read_text(encoding="utf-8"))
    first["code"]["module_sha256"]["rupture.scoring.calibration.stage2_judge"] = "0" * 64
    first["rows"]["IMP-MEAN"]["status"] = "fail"  # as the faulty judge might have had it
    path.write_text(json.dumps(first), encoding="utf-8")
    with pytest.raises(runner.RunError, match="superseded"):
        runner.assemble(root, chunks)
    second = json.loads(runner.assemble(root, chunks, "IMP-MEAN: found").read_text("utf-8"))
    (told,) = second["superseded"]
    assert told["rows"] == first["rows"]
    assert told["shown_by"] == "IMP-MEAN"
    assert second["rows"]["IMP-MEAN"]["status"] == "pass"
    assert second["code"]["engine_sha256"] == told["engine_sha256"]


def test_a_new_folder_is_refused_once_there_is_a_result(copied: tuple[Path, Path]) -> None:
    root, chunks = copied
    result = {"code": {"engine_sha256": "0" * 64}, "superseded": []}
    (root / RESULT).write_text(json.dumps(result), encoding="utf-8")
    for action in (
        lambda: runner.time_first_batches(root, chunks),
        lambda: runner.run(root, chunks, 1.0, 1),
        lambda: runner.assemble(root, chunks, REASON),
    ):
        with pytest.raises(runner.RunError, match="use their folder"):
            action()


def _spend(chunks: Path, pattern: str, seconds: float) -> None:
    path = next(iter(sorted(chunks.glob(pattern))))
    content = json.loads(path.read_text(encoding="utf-8")) | {"cpu_seconds": seconds}
    path.write_text(json.dumps(content), encoding="utf-8")


def test_the_owner_is_asked_before_launch_alone(copied: tuple[Path, Path]) -> None:
    root, chunks = copied
    timing = {path for kind in ("paths", "ranks") for path in chunks.glob(f"BED-T-{kind}*~0000~*")}
    for path in set(chunks.glob("*.json")) - timing:
        path.unlink()
    _spend(chunks, "BED-T-ranks*", 10 * 3600.0)  # one of two batches, and a re-run is two more
    assert runner.time_first_batches(root, chunks) == runner.ASK_THE_OWNER
    assert runner.run(root, chunks, 0.0, 1) == runner.ASK_THE_OWNER
    assert runner.run(root, chunks, 0.0, 1, owner_was_asked=True) == runner.WORK_REMAINS
    session = runner.Session.open(root, chunks, "")
    assert not session.launched
    work = plan.rep_win(session.frozen)[0]
    session.store.write(work, 0, runner.Finished([{}], 1.0, 1.0))
    assert session.launched
    assert runner.run(root, chunks, 0.0, 1) == runner.WORK_REMAINS


def test_a_re_run_is_not_allowed_for_twice(copied: tuple[Path, Path]) -> None:
    root, chunks = copied
    _spend(chunks, "BED-T-ranks*", 3600.0)
    session = runner.Session.open(root, chunks, "")
    without, with_one = session.projection()
    allowance = with_one - without
    assert allowance > 3600.0  # two batches at the mean of this configuration's
    work = plan.rerun(session.frozen, plan.bed_t_configurations(session.frozen)[0])
    for chunk, seconds in ((0, 1000.0), (1, 1e5)):
        session.store.write(work, chunk, runner.Finished([{}], seconds, 1.0))
        spent = 1000.0 if chunk == 0 else 101_000.0
        now = session.projection()
        assert now[0] == pytest.approx(without + spent)
        assert now[1] == pytest.approx(max(with_one, now[0]))


def test_the_frozen_budget_ends_the_run_for_good(
    copied: tuple[Path, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    root, chunks = copied
    for path in chunks.glob("BED-T-ranks~nepal_bedT-aftershock_1h*~0001*"):
        path.unlink()
    _spend(chunks, "PC-5*", 30 * 3600.0)
    assert runner.run(root, chunks, 1e9, 1) == runner.BUDGET_USED
    assert not list(chunks.glob("BED-T-ranks~nepal_bedT-aftershock_1h*~0001*"))
    result = json.loads(runner.assemble(root, chunks).read_text("utf-8"))
    assert result["ended_early"]
    assert result["not_finished"] == ["BED-T-ranks nepal/bedT-aftershock_1h/W12/J0"]
    assert result["rows"]["RANK-T"]["status"] == "not_run"
    assert result["rows"]["DOM-T"]["status"] != "not_run"
    assert "budget is used up" in capsys.readouterr().out


def test_status_names_no_follow_up(
    copied: tuple[Path, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    assert runner.main(["status", "--root", str(copied[0]), "--chunks", str(copied[1])]) == 0
    out = capsys.readouterr().out
    assert "BED-T-ranks nepal/bedT-quiet/W12/J0: 2 of 2 chunks" in out
    assert "step-2" not in out
    assert "rerun" not in out


# ---------------------------------------------------------------- units
def test_a_unit_is_reproduced_from_its_seeds_without_the_saved_histories(
    finished: tuple[Path, Path, list[str]],
) -> None:
    root, chunks, _ = finished
    frozen = load_stage2(root)
    work = plan.bed_t(frozen, plan.RANKS)[2]
    path = next(iter(chunks.glob("BED-T-ranks~turkiye_bedT-aftershock_1h*~0001*")))
    held = json.loads(path.read_text(encoding="utf-8"))["counts"][0]
    assert units.compute(frozen, work.part, work.config, 1, paths=None, code="") == held


class _Seeds(Stage2):
    """Remembers every seed row and purpose."""

    def _digest(self, row: str, config: str, batch: int, purpose: str) -> bytes:
        self.__dict__.setdefault("asked", set()).add((row, re.sub(r"\d+", "<n>", purpose)))
        return super()._digest(row, config, batch, purpose)


def test_the_re_run_has_seeds_of_its_own_and_draws_no_pool(
    finished: tuple[Path, Path, list[str]],
) -> None:
    held = load_stage2(finished[0])
    frozen = _Seeds(raw=held.raw, blob=held.blob)
    work = plan.rerun(frozen, plan.bed_t_configurations(frozen)[0])
    assert (work.n_units, work.config.slug) == (2, "turkiye/bedT-quiet/W12/J0")
    out = units.compute(frozen, work.part, work.config, 0, paths=None, code="")
    asked = frozen.__dict__["asked"]
    assert asked - {(BED_T_RERUN, "extension:<n>:<n>")} == {
        (BED_T_RERUN, purpose) for purpose in ("history", "reference:<n>:<n>", "pit:<n>")
    }
    assert all(key.startswith("randomised|") for key in out)
    first = units.compute(frozen, plan.RANKS, work.config, 0, paths=None, code="")
    assert {key for key in out if key != "randomised|lag_one_sum"} < set(first)
    assert out["randomised|lag_one_sum"] != first["randomised|lag_one_sum"]
    named = held.raw["seeds"]["purposes"][BED_T]
    assert {re.sub(r"<n>", "<s>", p, count=1).replace("<n>", "<w>") for _, p in asked} <= set(named)


def test_the_first_batches_check_the_quadrature_and_the_means(
    finished: tuple[Path, Path, list[str]],
) -> None:
    held = {
        path.name.split("~")[2] + path.name.split("~")[0]: json.loads(path.read_text("utf-8"))
        for path in finished[1].glob("BED-T-*~turkiye_bedT-quiet*")
    }
    assert 0 <= held["0000BED-T-paths"]["counts"][0]["step_halving_change"] <= 1e-4
    assert "step_halving_change" not in held["0001BED-T-paths"]["counts"][0]
    windows = [held[f"000{b}BED-T-ranks"]["counts"][0]["imp_mean|windows"] for b in (0, 1)]
    assert windows == [24, 12]  # the first three schedules: two of one batch, one of the next


# ---------------------------------------------------------------- order and size of the real run
def test_the_real_plan_has_the_frozen_order_and_sizes() -> None:
    frozen = load_stage2(ROOT)
    works = plan.first_runs(frozen)
    assert list(dict.fromkeys(work.part for work in works)) == [
        plan.CEILING, plan.REP_WIN, plan.GATE_STEP_1, plan.INT, plan.PC_5, plan.PATHS, plan.RANKS,
    ]  # fmt: skip
    ranks = [work for work in works if work.part == plan.RANKS]
    assert [work.config.slug.split("/W")[0] for work in ranks] == [
        "turkiye/bedT-quiet",
        "nepal/bedT-quiet",
        "turkiye/bedT-aftershock_1h",
        "nepal/bedT-aftershock_1h",
    ]
    assert {work.n_units for work in ranks} == {80}
    assert plan.rerun(frozen, ranks[0].config).n_units == 200
    assert {work.n_units for work in works if work.part in (plan.INT, plan.PC_5)} == {10}
    assert {work.n_units for work in works if work.part == plan.GATE_STEP_1} == {40}
    assert plan.budget_seconds(frozen) == 30 * 3600
    for work in works:
        covered = [unit for chunk in range(work.n_chunks) for unit in work.units(chunk)]
        assert covered == list(range(work.n_units))


def test_rows_that_ask_for_different_schedules_are_refused() -> None:
    frozen = load_stage2(ROOT)
    rows = dict(frozen.raw["rows"])
    rows["RANK-T"] = rows["RANK-T"] | {"replicates": 2000}
    with pytest.raises(ValueError, match="different numbers"):
        plan.bed_t_replicates(replace(frozen, raw={**frozen.raw, "rows": rows}))


# ---------------------------------------------------------------- what code ran
def test_the_engine_is_everything_the_units_import() -> None:
    engine = runner.modules_used(runner.ENGINE_ROOT)
    assert {
        "rupture.scoring.rank",
        "rupture.scoring.calibration.rows",
        "rupture.scoring.calibration.stage2_rank",
        "rupture.scoring.calibration.stage2_plan",
        "rupture.adapters.forecasting.etas_batch",
        "rupture.pipelines.inference_bed_t",
    } <= set(engine)
    assert "rupture.scoring.calibration.stage2_judge" not in engine
    assert "rupture.domain.Catalog" not in engine
    assert "rupture.adapters.forecasting.etas_mizrahi" not in engine  # for type checkers only
    assert set(engine) < set(runner.modules_used(runner.RUNNER_ROOT))


def test_prose_does_not_change_the_engine_and_code_does(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "rupture"
    source.mkdir()
    (source / "__init__.py").write_text("", encoding="utf-8")
    monkeypatch.setattr(runner, "SOURCE", tmp_path)
    monkeypatch.setattr(runner, "ENGINE_ROOT", "rupture.one")
    (source / "one.py").write_text("from rupture.two import X\n", encoding="utf-8")
    hashes = []
    for text in ('"""A."""\nX = 1\n', '"""B."""\nX = 1  # same\n', '"""B."""\nX = 2\n'):
        (source / "two.py").write_text(text, encoding="utf-8")
        hashes.append(runner.engine_hash())
    assert hashes[0] == hashes[1] != hashes[2]


def _git(root: Path, *args: str) -> None:
    who = ("-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false")
    subprocess.run(["git", "-C", str(root), *who, *args], check=True, capture_output=True)


def test_a_real_run_needs_a_clean_tree_and_an_unedited_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / STAGE2_PATH
    path.parent.mkdir(parents=True)
    path.write_text("a: 1\n", encoding="utf-8")
    with pytest.raises(runner.RunError, match="the code that runs"):
        runner.clean_commit(tmp_path)
    monkeypatch.setattr(runner, "SOURCE", (tmp_path / "src").resolve())
    _git(tmp_path, "init", "-q")
    with pytest.raises(runner.RunError, match="clean"):
        runner.clean_commit(tmp_path)
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "one")
    assert re.fullmatch(r"[0-9a-f]{40}", runner.clean_commit(tmp_path))
    (tmp_path / "stray.txt").write_text("", encoding="utf-8")
    with pytest.raises(runner.RunError, match="stray"):
        runner.clean_commit(tmp_path)
    (tmp_path / "stray.txt").unlink()
    path.write_text("a: 2\n", encoding="utf-8")
    _git(tmp_path, "commit", "-qam", "two")
    with pytest.raises(runner.RunError, match="never edited"):
        runner.clean_commit(tmp_path)


def test_chunks_stay_outside_a_repository(tmp_path: Path) -> None:
    root = _place(tmp_path)
    (tmp_path / ".git").mkdir()
    with pytest.raises(runner.RunError, match="inside a git repository"):
        runner.run(root, tmp_path / "chunks", 1.0, 1)


def test_two_programs_do_not_share_a_folder(tmp_path: Path) -> None:
    with runner._alone(tmp_path), pytest.raises(runner.RunError, match="another run"):
        runner.run(_place(tmp_path), tmp_path, 1.0, 1)

"""The baseline-recipe comparison from registration to result, on a SYNTHETIC catalogue.

The marks T1 to T6 are those of ``experiments/_drafts/era-aligned-v2-runner-plan.md``.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, replace
from datetime import timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from typer.testing import CliRunner

from rupture.adapters.forecasting.etas_expected import ToleranceError
from rupture.adapters.forecasting.etas_mizrahi import MizrahiETAS
from rupture.adapters.forecasting.leakage import LeakageError
from rupture.cli import app
from rupture.domain import Catalog, FitResult
from rupture.pipelines import recipe_comparison as rc
from rupture.pipelines import recipe_comparison_run as run
from rupture.pipelines.baseline_recipe import RecipeRefusedError
from rupture.pipelines.calculated_comparison import (
    ComparisonRefusedError,
    exact_log_rates,
    issue,
)
from rupture.pipelines.evaluate import target_slice
from rupture.pipelines.repaired_v2 import EraAlignedV2ETAS
from rupture.validation.prereg import run as prereg_gate
from rupture.validation.result import GateStatus
from tests.unit.pipelines import recipe_recount as recount
from tests.unit.pipelines import synthetic_recipes as world
from tests.unit.preregistration.test_gate import _commit, _run_git

RECOUNT_TOLERANCE = 1e-7  # nats, mark T1
TAILS = {"max-8": 8.0, "unbounded": None}
KEYS = tuple(f"{t}/{a}" for t in TAILS for a in ("published", "v1", "v2", "v1+0.1", "v2+0.1"))


@dataclass(frozen=True)
class Setting:
    root: Path
    catalogs: Path
    work: Path
    catalog: Catalog

    @property
    def result(self) -> Path:
        return self.root / "experiments" / world.EXPERIMENT / "result.json"

    @property
    def stages(self) -> Path:
        return self.work / world.EXPERIMENT

    def invoke(self, *more: str) -> Any:
        options = ["--catalogs", str(self.catalogs), "--work-dir", str(self.work)]
        experiment = ["--experiment", world.EXPERIMENT, "--root", str(self.root)]
        return CliRunner().invoke(app, ["evaluate", "recipes", *experiment, *options, *more])


def build(folder: Path, template: Path, patch: pytest.MonkeyPatch, **changed: Any) -> Setting:
    """A repository of its own with the registration committed, and the catalogue beside it."""
    root = folder / "repo"
    shutil.copytree(template, root)
    events = world.catalog()
    world.configure(patch, events, root)
    record = world.registration(events, root)
    record["recipe_run"].update(changed)
    world.write_registration(root, record)
    _run_git(root, "add", ".")
    _commit(root, "register")
    return Setting(root, world.save_catalog(events, folder / "catalogs"), folder / "work", events)


@pytest.fixture(scope="module")
def finished(tmp_path_factory: pytest.TempPathFactory, recipe_repository: Path) -> Any:
    """One uninterrupted run through the command, with what it printed."""
    with pytest.MonkeyPatch.context() as patch:
        setting = build(tmp_path_factory.mktemp("whole"), recipe_repository, patch)
        ready = run.check_ready(setting.root, world.EXPERIMENT)
        shutil.copytree(setting.root, setting.root.with_name("registered"))
        done = setting.invoke()
        assert done.exit_code == 0, done.output
        yield setting, json.loads(setting.result.read_text(encoding="utf-8")), done.output, ready


@pytest.fixture
def setting(tmp_path: Path, recipe_repository: Path, monkeypatch: pytest.MonkeyPatch) -> Setting:
    return build(tmp_path, recipe_repository, monkeypatch)


@pytest.fixture(scope="module")
def loaded(finished: Any) -> Any:
    """The arms of P1, ready to forecast."""
    setting, _payload, _output, ready = finished
    stages = run.Stages(setting.stages, ready.binding, 1.0)
    part = ready.run.parts[0]
    budget = run.Budget(None, 0.0)
    return ready, part, run.ready_part(ready, part, setting.catalog, stages, budget)[0]


def _forecast(loaded: Any, catalog: Catalog, k: int = 0, **changed: Any) -> rc.WindowForecast:
    ready, part, arms = loaded
    at = rc.issue_times(part, ready.horizon)[k]
    plan = ready.run.model_copy(update=changed)
    return rc.forecast_window(catalog, ready.region, part, arms, plan, at, ready.horizon)


# ------------------------------------------------------------------ the whole run
def test_synthetic_the_result_describes_and_does_not_judge(finished: Any) -> None:
    setting, payload, output, _ready = finished
    assert payload["counts"]["method"] == "calculated"
    assert payload["counts"]["background_parents"] == "uniform"
    assert payload["judging_rule"] == "a description only"
    assert list(payload["parts"]) == ["P1", "P2"]
    for part in payload["parts"].values():
        assert set(part["tails"]) == set(TAILS)
        assert part["tails"]["max-8"]["role"] == "primary"
        for tail in part["tails"].values():
            for pair in tail["pairs"].values():
                assert pair["interval"] is pair["p_value"] is pair["verdict"] is None
                assert set(pair["alarms"]) <= set(part["fits"])
                assert len(pair["alarms"]) == 2
        for fit in part["fits"].values():
            assert {"lowest_bin_alarm", "recent_step_alarm", "reading"} == set(fit["alarms"])
            assert set(fit["laws"]) == set(TAILS)
    first = payload["parts"]["P1"]
    assert list(first["tails"]["max-8"]["pairs"]) == [
        "v2 minus published",
        "v2 minus v1",
        "v2+0.1 minus v1+0.1",
    ]
    assert first["target_events"] == 4
    assert len(first["sequence_blocks"]) == 1  # the SYNTHETIC M 6.3
    assert payload["parts"]["P2"]["target_events"] == 0
    assert output.count("without the largest window") == 10
    assert "not judged (ADR-0082)" in output
    _run_git(setting.root, "add", ".")
    _commit(setting.root, "result")
    assert prereg_gate(setting.root).status is GateStatus.PASSED


def test_synthetic_the_parts_of_every_difference_add_up(finished: Any) -> None:
    payload = finished[1]
    pairs = [
        pair
        for part in payload["parts"].values()
        for tail in part["tails"].values()
        for pair in tail["pairs"].values()
    ]
    for pair in pairs:
        for row in (*pair["windows"], pair["total"]):
            assert row["nats"] == pytest.approx(row["count_term"] + row["conditional_term"])
            assert row["conditional_term"] == pytest.approx(
                row["place_term"] + row["magnitude_term"]
            )
        assert pair["total"]["nats"] == pytest.approx(sum(w["nats"] for w in pair["windows"]))
        window = pair["without_largest_window"]
        largest = max(pair["windows"], key=lambda w: abs(w["nats"]))
        assert window["left_out_windows"] == [largest["issue_time"]]
        assert window["left_out"]["nats"] + window["rest"]["nats"] == pytest.approx(
            pair["total"]["nats"]
        )
    # version 2 moves the map and nothing else, so neither the number nor the sizes can differ
    new = payload["parts"]["P1"]["tails"]["max-8"]["pairs"]["v2 minus v1"]["total"]
    assert abs(new["count_term"]) < 1e-12
    assert abs(new["magnitude_term"]) < 1e-12
    assert abs(new["place_term"]) > 1e-3


def test_synthetic_an_independent_recount_gives_the_same_differences(finished: Any) -> None:
    """Mark T1."""
    setting, payload, _output, ready = finished
    checked = 0
    for part in ready.run.parts:
        fits = payload["parts"][part.name]["fits"]
        for at in rc.issue_times(part, ready.horizon):
            for tail, m_max in TAILS.items():
                scores = {}
                for arm in part.arms:
                    path = rc.committed_fit(
                        setting.root / "baselines",
                        ready.region.id,
                        part.fit_cutoff,
                        arm.recipe,
                        arm.mc_shift,
                    )
                    area = json.loads(path.read_text(encoding="utf-8"))["diagnostics"]["area_km2"]
                    parameters = fits[arm.name]["parameters"]
                    rates = recount.cell_rates(
                        setting.catalog,
                        ready.region,
                        at,
                        30.0,
                        {"parameters": parameters, "mc": arm.mc, "area_km2": area},
                        aligned=arm.recipe != "published-recipe",
                        targets_from=arm.era_start,
                        every_year=arm.recipe == rc.V2,
                        m_max=m_max,
                    )
                    scores[arm.name] = recount.score(
                        rates,
                        setting.catalog,
                        ready.region,
                        at,
                        30.0,
                        parameters["beta"],
                        arm.mc,
                        m_max,
                        world.EDGE,
                    )
                for a, b in part.pairs:
                    (log_a, total_a, n), (log_b, total_b, _) = scores[a], scores[b]
                    pair = payload["parts"][part.name]["tails"][tail]["pairs"][f"{a} minus {b}"]
                    row = next(w for w in pair["windows"] if w["issue_time"] == at.isoformat())
                    count = n * np.log(total_a / total_b) - (total_a - total_b)
                    nats = log_a - log_b - (total_a - total_b)
                    assert row["n_targets"] == n
                    assert row["nats"] == pytest.approx(nats, abs=RECOUNT_TOLERANCE)
                    assert row["count_term"] == pytest.approx(count, abs=RECOUNT_TOLERANCE)
                    assert row["conditional_term"] == pytest.approx(
                        nats - count, abs=RECOUNT_TOLERANCE
                    )
                    checked += 1
    assert checked == 2 * 2 * 3 + 1 * 2 * 2


def test_synthetic_the_recount_agrees_under_the_smoothed_law_too(loaded: Any) -> None:
    """Mark T1 again, on one window and tail, under the law the drafts of the real run name."""
    ready, part, arms = loaded
    at, catalog = rc.issue_times(part, ready.horizon)[0], world.catalog()
    few = part.model_copy(update={"arms": part.arms[:3]})
    plan = {"background_parents": "smoothed", "tails": ready.run.tails[:1]}
    made = _forecast((ready, few, arms), catalog, **plan)
    targets = rc.window_targets(catalog, ready.region, at, ready.horizon)
    scores = {}
    for arm in few.arms:
        fit = arms[arm.name].fit
        held = {"parameters": fit.parameters, "mc": arm.mc}
        rates = recount.cell_rates(
            catalog,
            ready.region,
            at,
            30.0,
            {**held, "area_km2": fit.diagnostics["area_km2"]},
            aligned=arm.recipe != "published-recipe",
            targets_from=arm.era_start,
            every_year=arm.recipe == rc.V2,
            m_max=8.0,
            smoothed=True,
        )
        law = (fit.parameters["beta"], arm.mc, 8.0, world.EDGE)
        scores[arm.name] = recount.score(rates, catalog, ready.region, at, 30.0, *law)
    for a, b in (("v2", "v1"), ("v2", "published")):
        row = rc.score_pair(at, made, targets, f"max-8/{a}", f"max-8/{b}")
        (log_a, total_a, n), (log_b, total_b, _) = scores[a], scores[b]
        nats = log_a - log_b - (total_a - total_b)
        count = n * np.log(total_a / total_b) - (total_a - total_b)
        assert row["n_targets"] == n == 3
        assert abs(row["nats"]) > 1e-3
        assert row["nats"] == pytest.approx(nats, abs=RECOUNT_TOLERANCE)
        assert row["count_term"] == pytest.approx(count, abs=RECOUNT_TOLERANCE)


def test_synthetic_no_catalogue_row_is_in_any_file_the_run_writes(finished: Any) -> None:
    """Mark T6: neither ids nor times nor coordinates, in text or in arrays."""
    setting = finished[0]
    files = [p for p in setting.work.rglob("*") if p.is_file()] + [setting.result]
    text, numbers = "", []
    for path in files:
        if path.suffix != ".npz":
            text += path.read_text(encoding="utf-8")
            continue
        with np.load(path) as held:
            for name in held.files:
                if name == "stated":
                    text += str(held[name])
                else:
                    numbers.append(held[name].ravel())
    assert len(files) > 8
    events = setting.catalog.events
    assert not any(f'"{e.id}"' in text for e in events)
    assert not any(e.origin_time.isoformat()[:16] in text for e in events)
    assert not any(repr(v) in text for e in events for v in (e.latitude, e.longitude))
    places = np.array([v for e in events for v in (e.latitude, e.longitude)])
    assert not np.isin(np.concatenate(numbers), places).any()


# ------------------------------------------------------------------ stages
class Stops:
    """Stands in for the wall-clock budget: a set number of checks pass, then the call stops."""

    def __init__(self, checks: float, seconds: float = float("inf")) -> None:
        self.checks, self.seconds = checks, seconds

    def left(self) -> float:
        return self.seconds

    def check(self, what: str) -> None:
        self.checks -= 1
        if self.checks < 0:
            raise run.StagesRemainError(what)


def test_synthetic_a_resumed_run_writes_the_same_bytes(
    finished: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Mark T2, from one commit: stopped in a fit, after it, among the windows, before scoring."""
    whole = finished[0]
    setting = replace(whole, root=whole.root.with_name("registered"), work=tmp_path / "work")
    world.configure(monkeypatch, setting.catalog, setting.root)

    def call(stops: Stops) -> Any:
        monkeypatch.setattr(run, "Budget", lambda _seconds, _now: stops)
        done = setting.invoke("--budget", "1")
        assert setting.result.exists() == (done.exit_code == 0), done.output
        return done

    for stops, reason, stored in (
        (Stops(1, seconds=0.15), "is paused", 0),
        (Stops(1), "the fits of P2 remain", 0),
        (Stops(3), "window 2 of 2 of P1", 1),
    ):
        out = call(stops)
        assert (out.exit_code, reason in out.output) == (3, True), out.output
        assert len(list(setting.stages.glob("windows/*/*.npz"))) == stored
    with monkeypatch.context() as before_scoring:

        def stop(*_args: Any) -> None:
            raise run.StagesRemainError("nothing is scored yet")

        before_scoring.setattr(run, "scored_part", stop)
        assert call(Stops(9)).exit_code == 3
        assert len(list(setting.stages.glob("windows/*/*.npz"))) == 3
    assert call(Stops(2)).exit_code == 0  # two parts' fits are read back; no window is made
    assert setting.result.read_bytes() == whole.result.read_bytes()


def _spoil(path: Path, **changed: Any) -> None:
    with np.load(path) as held:
        content = {k: held[k] for k in held.files}
    stated = json.loads(str(content.pop("stated")))
    for name, value in changed.items():
        if name in content:
            content[name] = value(content[name])
        else:
            stated["binding"][name] = value(stated["binding"][name])
    with path.open("wb") as file:
        np.savez_compressed(file, stated=np.array(json.dumps(stated)), **content)


def test_synthetic_a_stage_made_from_anything_else_is_refused(
    finished: Any, tmp_path: Path
) -> None:
    setting, _payload, _output, ready = finished
    work = tmp_path / "work"
    shutil.copytree(setting.stages, work)
    name = "windows/P1/000.npz"
    keep = (work / name).read_bytes()
    stages = run.Stages(work, ready.binding, 1.0)
    assert stages.read(name) is not None
    for part in ("code", "plan", "inputs"):
        other = {**ready.binding, part: {"another": "one"}}
        with pytest.raises(ComparisonRefusedError, match=f"under another {part}"):
            run.Stages(work, other, 1.0).read(name)
        _spoil(work / name, **{part: lambda held: {**held, "x": "y"}})
        with pytest.raises(ComparisonRefusedError, match=f"under another {part}"):
            stages.read(name)
        (work / name).write_bytes(keep)
    _spoil(work / name, rates=lambda held: held * 1.0000001)
    with pytest.raises(ComparisonRefusedError, match="moved or altered"):
        stages.read(name)
    # another window's file in this one's place, and the same arrays under other names
    (work / name).write_bytes((work / "windows/P1/001.npz").read_bytes())
    with pytest.raises(ComparisonRefusedError, match="moved or altered"):
        stages.read(name)
    (work / name).write_bytes(keep)
    with np.load(work / name) as held:
        stated = json.loads(str(held["stated"]))
        arrays = {k: held[k] for k in held.files if k != "stated"}
    stated["record"]["keys"].reverse()
    with (work / name).open("wb") as file:
        np.savez_compressed(file, stated=np.array(json.dumps(stated)), **arrays)
    with pytest.raises(ComparisonRefusedError, match="moved or altered"):
        stages.read(name)
    (work / name).write_bytes(keep)
    # a sound file is still held to the plan's issue time, tails and arms
    part = ready.run.parts[0]
    first, second = rc.issue_times(part, ready.horizon)
    made = run.stored_window(stages, part, 0, first, KEYS)
    assert made is not None
    for at, keys in ((second, KEYS), (first, KEYS[::-1])):
        with pytest.raises(ComparisonRefusedError, match="another window, tail or arm"):
            run.stored_window(stages, part, 0, at, keys)
    (work / name).write_bytes(keep[: len(keep) // 2])
    with pytest.raises(ComparisonRefusedError, match="cannot be read"):
        stages.read(name)


def test_synthetic_a_changed_plan_or_code_does_not_resume(
    setting: Setting, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert setting.invoke("--budget", "0").exit_code == 3
    monkeypatch.setattr(run, "package_hash", lambda: "0" * 64)
    out = setting.invoke()
    assert out.exit_code == 1
    assert "under another code" in out.output
    monkeypatch.undo()
    world.configure(monkeypatch, setting.catalog, setting.root)
    # the same experiment registered otherwise, as a new repository would
    _run_git(setting.root, "reset", "--hard", "HEAD~1")
    record = world.registration(setting.catalog, setting.root)
    record["recipe_run"]["background_parents"] = "smoothed"
    world.write_registration(setting.root, record)
    _run_git(setting.root, "add", ".")
    _commit(setting.root, "register otherwise")
    out = setting.invoke()
    assert out.exit_code == 1
    assert "under another plan" in out.output
    assert not setting.result.exists()


def test_synthetic_the_processor_ceiling_stops_the_run(
    tmp_path: Path, recipe_repository: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    setting = build(tmp_path, recipe_repository, monkeypatch, max_processor_hours=1e-7)
    out = setting.invoke()
    assert out.exit_code == 1
    assert "processor hours is reached" in out.output
    assert not setting.result.exists()


# ------------------------------------------------------------------ no look-ahead
def test_synthetic_no_event_from_the_issue_time_on_changes_the_forecast(loaded: Any) -> None:
    """Mark T3, bit for bit, in every arm and tail; under smoothed parents in one of each."""
    ready, part, arms = loaded
    at = rc.issue_times(part, ready.horizon)[0]
    catalog = world.catalog()
    model = max((e for e in catalog.events if e.origin_time < at), key=lambda e: e.origin_time)
    later = [
        model.model_copy(update={"id": f"later-{i}", "origin_time": when, "mw": 7.5})
        for i, when in enumerate((at, at + timedelta(microseconds=1), at + timedelta(days=9)))
    ]
    louder = [
        e if e.origin_time < at else e.model_copy(update={"mw": (e.mw or 0.0) + 1.0})
        for e in catalog.events
    ]
    changed = catalog.model_copy(update={"events": (*louder, *later)})
    uniform, after = (_forecast(loaded, c) for c in (catalog, changed))
    assert len(uniform.keys) == 10
    assert uniform.keys == after.keys
    assert uniform.rates.tobytes() == after.rates.tobytes()
    assert uniform.laws.tobytes() == after.laws.tobytes()
    few = part.model_copy(update={"arms": part.arms[1:3], "pairs": (("v2", "v1"),)})
    smoothed = {"background_parents": "smoothed", "tails": ready.run.tails[:1]}
    before, after = (_forecast((ready, few, arms), c, **smoothed) for c in (catalog, changed))
    assert before.keys == after.keys == ("max-8/v1", "max-8/v2")
    assert before.rates.tobytes() == after.rates.tobytes()
    same = uniform.rates[uniform.keys.index("max-8/v1")]
    assert np.abs(before.rates[0] - same).max() > 1e-9  # the declared law is the one used
    # the control: an event just before the issue time does change it
    early = [e.model_copy(update={"origin_time": at - timedelta(hours=1)}) for e in later[:1]]
    moved = catalog.model_copy(update={"events": (*catalog.events, *early)})
    assert _forecast(loaded, moved).rates.tobytes() != uniform.rates.tobytes()


def test_synthetic_a_history_that_reaches_the_issue_time_is_refused(
    loaded: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ready, part, arms = loaded
    model = arms[part.arms[0].name].models["max-8"]
    monkeypatch.setattr(model, "history_for", lambda catalog, _at: catalog)
    with pytest.raises((ComparisonRefusedError, LeakageError), match="G5"):
        _forecast(loaded, world.catalog())


# ------------------------------------------------------------------ scores
def test_synthetic_the_scores_are_the_evaluators_on_the_issued_grid(loaded: Any) -> None:
    """The runner looks rates up in its stored arrays; pyCSEP does it on the grid itself."""
    ready, part, arms = loaded
    at = rc.issue_times(part, ready.horizon)[0]
    catalog = world.catalog()
    model = arms["published"].models["max-8"]
    rule = rc.count_rule(ready.run, ready.run.tails[0])
    grid = issue(model, model.history_for(catalog, at), at, ready.horizon, rule)
    made = _forecast(loaded, catalog)
    k = made.keys.index("max-8/published")
    targets = rc.window_targets(catalog, ready.region, at, ready.horizon)
    ours = np.log(made.rates[k][targets.cells] * made.laws[k][targets.bins])
    theirs = exact_log_rates(grid, target_slice(catalog, grid, ready.region))
    assert len(ours) == 3
    np.testing.assert_allclose(np.sort(ours), np.sort(theirs), rtol=1e-12)
    assert made.rates[k].sum() * made.laws[k].sum() == pytest.approx(grid.total_expected())


def _toy(rates: list[list[float]], laws: list[list[float]]) -> rc.WindowForecast:
    keys = ("t/a", "t/b")
    return rc.WindowForecast(keys, np.array(rates), np.array(laws), 0.0, 0.0)


def test_a_target_with_zero_rate_is_reported_as_null_and_named() -> None:
    at = world.LATE
    made = _toy([[1.0, 2.0], [1.0, 2.0]], [[0.5, 0.0], [0.5, 0.1]])
    hit = rc.WindowTargets(np.array([0]), np.array([1]), 0)
    miss = rc.WindowTargets(np.array([0]), np.array([0]), 0)
    rows = [
        rc.score_pair(at + timedelta(days=i), made, t, "t/a", "t/b")
        for i, t in enumerate((hit, miss))
    ]
    assert rows[0]["nats"] is None
    assert rows[1]["nats"] is not None
    d = rc.describe_pair(rows, [[0]])
    assert d["total"]["nats"] is None
    assert d["total"]["undefined_windows"] == [at.isoformat()]
    assert d["without_largest_window"] is None
    assert d["without_largest_block"] is None


def test_targets_in_different_cells_and_bins_are_each_looked_up() -> None:
    """By hand: the SYNTHETIC run's targets all lie in one cell, so it cannot show this."""
    made = _toy([[1.0, 4.0], [2.0, 1.0]], [[0.5, 0.25], [0.5, 0.125]])
    targets = rc.WindowTargets(np.array([0, 1, 1]), np.array([0, 1, 0]), 0)
    row = rc.score_pair(world.LATE, made, targets, "t/a", "t/b")
    logs = np.log([1.0 * 0.5, 4.0 * 0.25, 4.0 * 0.5]) - np.log([2.0 * 0.5, 0.125, 0.5])
    total_a, total_b = 5.0 * 0.75, 3.0 * 0.625
    count = 3 * np.log(total_a / total_b) - (total_a - total_b)
    assert row["nats"] == pytest.approx(logs.sum() - (total_a - total_b), abs=1e-12)
    assert row["count_term"] == pytest.approx(count, abs=1e-12)
    place = np.log([1 / 5, 4 / 5, 4 / 5]).sum() - np.log([2 / 3, 1 / 3, 1 / 3]).sum()
    assert row["place_term"] == pytest.approx(place, abs=1e-12)


def test_the_largest_window_and_block_are_the_largest_in_size_not_in_sign() -> None:
    def row(i: int, nats: float) -> dict[str, Any]:
        terms = dict.fromkeys(rc.TERMS, nats)
        return {"issue_time": str(i), "n_targets": 1, **terms}

    rows = [row(i, v) for i, v in enumerate((3.0, -5.0, 1.0, 1.0, 1.0))]
    d = rc.describe_pair(rows, [[0, 1], [2, 3, 4]])
    assert d["total"]["nats"] == 1.0
    assert d["without_largest_window"]["left_out_windows"] == ["1"]
    assert d["without_largest_window"]["rest"]["nats"] == 6.0
    assert d["without_largest_block"]["left_out_windows"] == ["2", "3", "4"]
    assert d["without_largest_block"]["rest"]["nats"] == -2.0
    assert rc.describe_pair(rows, [])["without_largest_block"] is None


def test_synthetic_targets_outside_every_cell_are_counted_and_not_scored(loaded: Any) -> None:
    ready, part, _arms = loaded
    at = rc.issue_times(part, ready.horizon)[0]
    catalog = world.catalog()
    inside = rc.window_targets(catalog, ready.region, at, ready.horizon)
    inwindow = next(
        e for e in catalog.between(at, at + ready.horizon).events if (e.mw or 0) >= world.EDGE
    )
    out = inwindow.model_copy(update={"id": "out", "longitude": 77.0})
    small = inwindow.model_copy(update={"id": "small", "mw": 4.74})
    edge = inwindow.model_copy(update={"id": "edge", "mw": 4.75})
    deep = inwindow.model_copy(update={"id": "deep", "depth_km": 500.0})
    unsized = inwindow.model_copy(update={"id": "unsized", "mw": None})
    more = catalog.model_copy(update={"events": (*catalog.events, out, small, edge, deep, unsized)})
    found = rc.window_targets(more, ready.region, at, ready.horizon)
    assert (inside.outside, found.outside) == (0, 1)
    assert (inside.unsized, found.unsized) == (0, 1)
    assert found.cells.size == inside.cells.size + 1
    assert found.bins.min() == 0


# ------------------------------------------------------------------ the marks fire
def test_synthetic_a_version_2_fit_that_is_not_version_1s_is_refused(loaded: Any) -> None:
    _ready, part, arms = loaded
    arm = part.arms[2]
    fit: FitResult = arms["v2"].fit
    old: FitResult = arms["v1"].fit
    assert rc.refuse_other_fit(arm, fit, old) == 0.0

    def changed(**update: Any) -> FitResult:
        return fit.model_copy(update=update)

    near = {**fit.parameters, "a": fit.parameters["a"] + 9e-7}
    far = {**fit.parameters, "a": fit.parameters["a"] + 1.1e-6}
    assert rc.refuse_other_fit(arm, changed(parameters=near), old) > 0.0
    for bad, reason in (
        (changed(parameters=far), "G2"),
        (changed(parameters={**far, "a": float("nan")}), "G2"),
        (changed(converged=False), "did not converge"),
        (changed(training_catalog_hash="0" * 64), "other events"),
    ):
        with pytest.raises(ComparisonRefusedError, match=reason):
            rc.refuse_other_fit(arm, bad, old)
    other = arms["v2"].recipe.model_copy(update={"era_start": world.EARLY})
    with pytest.raises(ComparisonRefusedError, match="another era_start"):
        rc.refuse_other_decisions(arm, other, arms["v1"].recipe)


def test_synthetic_a_difference_beyond_the_map_is_refused(loaded: Any) -> None:
    """Mark G4, on what the runner compares: background total, triggered counts and sources."""
    ready, part, arms = loaded
    at = rc.issue_times(part, ready.horizon)[0]
    rule = rc.count_rule(ready.run, ready.run.tails[0])
    lattice = rc.build_lattice(ready.region)
    catalog = world.catalog()
    new, old = (
        rc._issue_one(
            arms[a].models["max-8"], catalog, ready.region, lattice, at, ready.horizon, rule
        )
        for a in ("v2", "v1")
    )
    assert max(rc._hold_to_twin("v2", new, old, uniform=True)) < 1e-12
    more = new.background * (1 + 1e-8)
    with pytest.raises(ComparisonRefusedError, match="another number of background"):
        rc._hold_to_twin("v2", replace(new, background=more), old, uniform=True)
    bumped = new.rates.copy()
    bumped[3] += 2e-9 * old.rates.max()
    with pytest.raises(ComparisonRefusedError, match="other triggered counts"):
        rc._hold_to_twin("v2", replace(new, rates=bumped), old, uniform=True)
    for uniform in (True, False):
        with pytest.raises(ComparisonRefusedError, match="other sources"):
            rc._hold_to_twin("v2", replace(new, sources=new.sources[1:]), old, uniform=uniform)


@pytest.mark.parametrize(
    ("ceilings", "reason"),
    [
        ({"max_branching_ratio": 0.1}, "not below the declared ceiling 0.1"),
        ({"max_horizon_branching_ratio": 0.01}, "inside the horizon"),
    ],
)
def test_synthetic_a_refused_law_stops_the_run(
    tmp_path: Path,
    recipe_repository: Path,
    monkeypatch: pytest.MonkeyPatch,
    ceilings: dict[str, float],
    reason: str,
) -> None:
    whole = {"max_branching_ratio": 0.99, "max_horizon_branching_ratio": 0.98}
    tails = [{"maximum_magnitude": 8.0, **whole, **ceilings}]
    setting = build(tmp_path, recipe_repository, monkeypatch, tails=tails)
    out = setting.invoke()
    assert out.exit_code == 1
    assert "G6" in out.output
    assert reason in out.output
    assert not setting.result.exists()
    assert not (setting.stages / "windows").exists(), "no window may be forecast"


def test_synthetic_a_simulated_grid_is_refused(
    loaded: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = MizrahiETAS.forecast

    def simulated(self: Any, *args: Any, **kwargs: Any) -> Any:
        return real(self, *args, **kwargs).model_copy(update={"n_simulations": 100})

    monkeypatch.setattr(MizrahiETAS, "forecast", simulated)
    with pytest.raises(ComparisonRefusedError, match="was simulated"):
        _forecast(loaded, world.catalog())


def test_synthetic_a_window_the_calculation_refuses_stops_the_run(
    tmp_path: Path, recipe_repository: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """In the second window, after the first is stored. No window is dropped to go on."""
    ceilings = {"max_branching_ratio": 0.99, "max_horizon_branching_ratio": 0.98}
    tails = [{"maximum_magnitude": 8.0, **ceilings}]
    setting = build(tmp_path, recipe_repository, monkeypatch, tails=tails)
    real, calls = MizrahiETAS.forecast, []

    def refusing(self: Any, *args: Any, **kwargs: Any) -> Any:
        calls.append(1)
        if len(calls) == 7:
            raise ToleranceError("a test's refusal")
        return real(self, *args, **kwargs)

    monkeypatch.setattr(MizrahiETAS, "forecast", refusing)
    out = setting.invoke()
    assert out.exit_code == 1
    assert "cannot be calculated: a test's refusal" in out.output
    assert not setting.result.exists()
    assert [p.name for p in setting.stages.glob("windows/*/*")] == ["000.npz"]


@pytest.mark.parametrize(
    "step",
    [
        "load_registered",
        "decided_recipe",
        "read_committed",
        "refuse_other_decisions",
        "refuse_other_fit",
        "ready_arm",
        "stored_window",
        "forecast_window",
    ],
)
def test_synthetic_a_refusal_in_any_step_leaves_no_result(
    setting: Setting, monkeypatch: pytest.MonkeyPatch, step: str
) -> None:
    """The refusals tested below on one function reach the command through these steps."""

    def refusing(*_args: Any, **_kwargs: Any) -> Any:
        raise ComparisonRefusedError("a test's refusal")

    monkeypatch.setattr(run, step, refusing)
    out = setting.invoke()
    assert (out.exit_code, "a test's refusal" in out.output) == (1, True)
    assert not setting.result.exists()


def test_synthetic_an_arm_that_is_not_the_registered_one_is_refused(
    loaded: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    ready, part, arms = loaded
    catalog, arm, held = world.catalog(), part.arms[2], arms["v2"]

    def make(fit: Any = held.fit, recipe: Any = held.recipe, plan: Any = ready.run) -> Any:
        return rc.ready_arm(arm, recipe, fit, catalog, ready.region, plan, ready.horizon)

    assert make().laws == held.laws
    smoother = ready.run.numerics.model_copy(update={"map_jitter_deg": 0.2})
    alarmed = held.recipe.model_copy(update={"lowest_bin_alarm": world.EARLY})
    told = {**held.fit.diagnostics, "recipe_hash": alarmed.content_hash()}
    refitted = held.fit.model_copy(update={"diagnostics": told})
    for changed, reason in (
        ({"fit": held.fit.model_copy(update={"model_id": "other"})}, "the fit is other"),
        ({"recipe": held.recipe.model_copy(update={"law_edge": 5.0})}, "above the lowest target"),
        ({"plan": ready.run.model_copy(update={"numerics": smoother})}, "not as registered"),
        ({"recipe": alarmed, "fit": refitted}, "alarms are not the ones"),
    ):
        with pytest.raises(ComparisonRefusedError, match=reason):
            make(**changed)

    def refusing(*_args: Any, **_kwargs: Any) -> Any:
        raise RecipeRefusedError("a query floor")

    monkeypatch.setattr(rc, "decide_v2", refusing)
    with pytest.raises(ComparisonRefusedError, match="the rule refuses this catalogue"):
        rc.decided_recipe(arm, catalog, ready.region, part.fit_cutoff)


def test_synthetic_a_grid_of_another_shape_is_refused(
    loaded: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = rc.issue

    def altered(*args: Any) -> Any:
        grid = real(*args)
        if what == "cells":
            return grid.model_copy(update={"cell_origins": grid.cell_origins[::-1]})
        counts = [list(row) for row in grid.expected_counts]
        counts[0][0] += 1e-3
        return grid.model_copy(update={"expected_counts": tuple(tuple(r) for r in counts)})

    monkeypatch.setattr(rc, "issue", altered)
    for what, reason in (("cells", "not on the region's cells"), ("law", "not a rate per cell")):  # noqa: B007
        with pytest.raises(ComparisonRefusedError, match=reason):
            _forecast(loaded, world.catalog())


def test_synthetic_smoothed_parents_need_version_1s_parameters_exactly(loaded: Any) -> None:
    ready, part, arms = loaded
    fit = arms["v2"].fit
    near = {**fit.parameters, "a": fit.parameters["a"] + 1e-9}
    other = {**arms, "v2": replace(arms["v2"], fit=fit.model_copy(update={"parameters": near}))}
    few = part.model_copy(update={"arms": part.arms[1:3], "pairs": (("v2", "v1"),)})
    plan = {"background_parents": "smoothed", "tails": ready.run.tails[:1]}
    with pytest.raises(ComparisonRefusedError, match="version 1's parameters exactly"):
        _forecast((ready, few, other), world.catalog(), **plan)


def test_synthetic_a_stored_fit_that_does_not_hold_up_is_refused(
    finished: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    setting, _payload, _output, ready = finished
    work = tmp_path / "work"
    shutil.copytree(setting.stages, work)
    part, name = ready.run.parts[1], "fits/P2-v2.npz"
    stages, budget = run.Stages(work, ready.binding, 1.0), run.Budget(None, 0.0)

    def again() -> Any:
        return run.ready_part(ready, part, setting.catalog, stages, budget)

    arms, _gap = again()
    record, _arrays = stages.read(name) or ({}, {})
    moved = {**record["parameters"], "a": record["parameters"]["a"] + 1e-12}
    stages.write(name, {**record, "parameters": moved})
    with pytest.raises(ComparisonRefusedError, match="no longer gives the fit"):
        again()
    (work / name).unlink()
    (work / "fits/P2-v2.started.npz").unlink()
    with pytest.raises(ComparisonRefusedError, match="does not say what it was made from"):
        again()
    (work / "fits/P2-v2.em.json").unlink()

    def refusing(*_args: Any, **_kwargs: Any) -> Any:
        raise ValueError("too few events")

    monkeypatch.setattr(EraAlignedV2ETAS, "fit_recipe", refusing)
    with pytest.raises(ComparisonRefusedError, match="cannot be fitted: too few events"):
        again()
    assert arms["v2"].fit.converged


def test_synthetic_an_alarm_is_shown_beside_the_fit(loaded: Any) -> None:
    """On a SYNTHETIC catalogue whose lowest bin still says 'incomplete' after the rule is done."""
    ready, _part, arms = loaded
    catalog, region = world.catalog(1), world.region()
    recipe = rc.decide_v2(catalog, region, world.LATE)
    assert recipe.lowest_bin_alarm is not None
    plain = rc.alarm_record(arms["v1"])
    assert plain["reading"].startswith("no alarm, which is weak evidence")
    old = rc.decide(catalog, region, world.LATE)
    alarms = rc.alarms_at(catalog, region, world.LATE, old.mc, old.era_start)
    raised = rc.alarm_record(replace(arms["v1"], alarms=alarms))
    assert raised["lowest_bin_alarm"] == recipe.lowest_bin_alarm.isoformat()
    assert raised["reading"] == "possibly still on incomplete years"
    from rupture.commands.recipe_comparison import _lines  # noqa: PLC0415

    total = {"nats": 1.0, "target_events": 2}
    pair = {"total": total, "without_largest_window": None, "alarms": {"v2": raised, "v1": plain}}
    tails = {"max-8": {"role": "primary", "pairs": {"v2 minus v1": pair}}}
    assert "ALARM: v2 possibly still" in _lines({"parts": {"P1": {"tails": tails}}})[0]
    assert ready.region.id == region.id


def test_the_model_that_is_run_is_version_2s(loaded: Any) -> None:
    _ready, _part, arms = loaded
    for name, ready in arms.items():
        for model in ready.models.values():
            assert isinstance(model, EraAlignedV2ETAS) == name.startswith("v2")
            assert model.fit_result is ready.fit
    assert {m.m_max for m in arms["v2"].models.values()} == {8.0, None}

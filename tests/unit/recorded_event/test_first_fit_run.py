"""The runner of the first fit (ADR-0097): the owner's yes, the stages, and what is not said.

SYNTHETIC catalogues only. Nothing here reads a real row.
"""

from __future__ import annotations

import dataclasses
import json
import math
import subprocess
import time
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from rupture.pipelines import first_fit_check as check
from rupture.pipelines import first_fit_run as run
from rupture.pipelines import recorded_event_fit
from rupture.pipelines.recipe_comparison_run import Budget, Stages, StagesRemainError
from rupture.pipelines.recorded_event_fit import Scored
from rupture.scoring.recorded_event.gradient import TAU

RECIPES = {"E0": "gm", "E1": "gm", "E2": "gb"}
CHOSEN = {"E0": "gp", "E1": "gm", "E2": "ag"}


def _git(root: Path, *args: str) -> None:
    who = ("-c", "user.name=test", "-c", "user.email=test@example.org")
    subprocess.run(["git", "-C", str(root), *who, *args], check=True, capture_output=True)


@pytest.fixture
def approved(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A repository with a plan and a committed yes to it, which passes for the running one."""
    monkeypatch.setattr(run, "_runs_from", lambda _: True)
    (tmp_path / run.FOLDER).mkdir(parents=True)
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "code.py").write_text("x = 1\n")
    (tmp_path / "uv.lock").write_text("\n")
    (tmp_path / run.CHOICE).write_text(json.dumps({"chosen": CHOSEN}))
    _write_yes(tmp_path)
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "yes")
    return tmp_path


def _write_yes(root: Path, **changed: Any) -> None:
    yes = {"approved_by": "the owner", "plan_sha256": run.plan_hash(run.plan_of(root))} | changed
    (root / run.APPROVAL).write_text(json.dumps(yes))


def test_a_committed_yes_to_this_plan_is_accepted(approved: Path) -> None:
    binding = run.approved_binding(approved)
    assert set(binding) == {"code", "plan", "inputs"}
    assert binding["plan"]["read_before"] == "1990-01-01T00:00:00+00:00"


@pytest.mark.parametrize(
    "why",
    ["absent", "not in git", "edited", "nobody", "other plan", "code", "hidden edit", "elsewhere"],
)
def test_without_the_owners_yes_no_row_is_read(
    approved: Path, why: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def never(*_: object, **__: object) -> None:
        pytest.fail("a catalogue was read")

    monkeypatch.setattr(run, "load_before_cut", never)
    yes = approved / run.APPROVAL
    if why == "absent":
        yes.unlink()
    elif why == "not in git":
        _git(approved, "rm", "-q", "--cached", run.APPROVAL.as_posix())
    elif why == "edited":
        yes.write_text(yes.read_text() + "\n")
    elif why == "hidden edit":
        _git(approved, "update-index", "--assume-unchanged", run.APPROVAL.as_posix())
        yes.write_text(yes.read_text() + "\n")
    elif why == "elsewhere":
        monkeypatch.setattr(run, "_runs_from", lambda _: False)
    elif why == "code":
        (approved / "src" / "code.py").write_text("x = 2\n")
    else:
        changed = {"approved_by": " "} if why == "nobody" else {"plan_sha256": "0" * 64}
        _write_yes(approved, **changed)
        _git(approved, "commit", "-qam", "another yes")
    with pytest.raises(run.NotApprovedError):
        run.fit(approved, approved)
    assert not (approved / run.WORK).exists()


@pytest.mark.parametrize(
    "name", ["package_hash", "GRADIENT_TOLERANCE", "GENERIC_TAU_DAYS", "RUN_AT_LEAST"]
)
def test_what_decides_the_fit_is_in_the_plan(
    approved: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    other = {"package_hash": lambda: "x", "RUN_AT_LEAST": {"E0": 1}}.get(name, 0.5)
    monkeypatch.setattr(run, name, other)
    with pytest.raises(run.NotApprovedError, match="another plan"):
        run.approved_binding(approved)


def test_other_start_values_make_another_plan(
    approved: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = run.plan_of(approved)["starts_in_x"]
    monkeypatch.setitem(recorded_event_fit.MAP_STARTS, "g", (1.0, 0.3, 31.0))
    assert run.plan_of(approved)["starts_in_x"] != before


def test_a_finished_run_is_written_once_and_whole(
    approved: Path, monkeypatch: pytest.MonkeyPatch, scored: Scored, quick: list[np.ndarray]
) -> None:
    monkeypatch.setattr(run, "load_rows", lambda _: scored)
    whole = run.result_of

    def broken(*a: Any) -> dict[str, Any]:
        return whole(*a) | {"rows": float("nan")}

    monkeypatch.setattr(run, "result_of", broken)
    with pytest.raises(ValueError, match="JSON compliant"):
        run.fit(approved, approved)
    monkeypatch.setattr(run, "result_of", whole)
    path = run.fit(approved, approved)
    first, climbs = path.read_bytes(), len(quick)
    monkeypatch.setattr(run, "load_rows", lambda _: pytest.fail("rows were read again"))
    assert run.fit(approved, approved) == path
    assert (path.read_bytes(), len(quick)) == (first, climbs)


def test_a_stop_has_its_own_exit_code(approved: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def full(*_: object) -> None:
        raise run.StoppedError("the disk is full")

    monkeypatch.setattr(run, "fit", full)
    assert run.main(["fit", "--root", str(approved)]) == 4


@pytest.fixture(scope="module")
def scored() -> Scored:
    cat, _, _ = check.draw(904)
    return check.inputs_of(cat)


def _made(score: float, on: tuple[str, ...] = (), failure: str | None = None) -> dict[str, Any]:
    """A fit at ``x`` = 0. ``ln_tau`` in ``on`` is the upper bound, the only one that is excused."""
    x = [0.0] * 10
    if "ln_tau" in on:
        x[TAU] = run.FIT_BOX[TAU][1]
    return {
        "x": x,
        "score": score,
        "on_the_box": list(on),
        "failure": failure,
        "evaluations": 5,
        "processor_seconds": 1.0,
        "largest_slope_per_target": 0.0,
    }


def _stages(folder: Path, **other: Any) -> Stages:
    return Stages(folder, {"code": 1, "plan": 2, "inputs": 3} | other, 1.0)


def _limits(seconds: float | None = None) -> run.Limits:
    return run.Limits(Budget(seconds, time.monotonic()), least_free_gb=0.0)


@pytest.fixture
def quick(monkeypatch: pytest.MonkeyPatch) -> list[np.ndarray]:
    """Climbs that stay at their start, and a list of the starts."""
    seen: list[np.ndarray] = []

    def climb(_: object, x0: np.ndarray, *__: object) -> dict[str, Any]:
        seen.append(x0)
        return _made(-10.0 * len(seen)) | {"x": x0.tolist()}

    monkeypatch.setattr(run, "climb", climb)
    return seen


def test_every_start_is_one_stage_and_none_is_done_twice(
    scored: Scored, tmp_path: Path, quick: list[np.ndarray]
) -> None:
    first = run.run_fits(scored, RECIPES, _stages(tmp_path), _limits())
    assert len(quick) == 6
    assert run.run_fits(scored, RECIPES, _stages(tmp_path), _limits()) == first
    assert len(quick) == 6
    (tmp_path / "E1-m.npz").unlink()
    run.run_fits(scored, RECIPES, _stages(tmp_path), _limits())
    assert len(quick) == 7


def test_more_starts_are_run_only_while_no_two_agree(
    scored: Scored, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    scores = iter([1.0, 2.0, 2.005, 3.0, 3.0, 5.0, 5.0, 4.5, 5.0, 1.0])

    def climb(_: object, x0: np.ndarray, *__: object) -> dict[str, Any]:
        return _made(next(scores)) | {"x": x0.tolist()}

    monkeypatch.setattr(run, "climb", climb)
    out = run.run_fits(scored, run.ORDER, _stages(tmp_path), _limits())
    assert {m: "".join(f) for m, f in out.items()} == {"E0": "gpm", "E1": "gm", "E2": "agbmp"}


def test_an_order_that_does_not_begin_with_the_choice_is_refused(approved: Path) -> None:
    (approved / run.CHOICE).write_text(json.dumps({"chosen": CHOSEN | {"E0": "pm"}}))
    with pytest.raises(RuntimeError, match="does not begin"):
        run.plan_of(approved)


def test_stages_of_other_code_are_refused(
    scored: Scored, tmp_path: Path, quick: list[np.ndarray]
) -> None:
    run.run_fits(scored, RECIPES, _stages(tmp_path), _limits())
    with pytest.raises(Exception, match="made under another code"):
        run.run_fits(scored, RECIPES, _stages(tmp_path, code=9), _limits())


def test_time_disk_and_ceiling_stop_it_between_starts(
    scored: Scored, tmp_path: Path, quick: list[np.ndarray]
) -> None:
    with pytest.raises(StagesRemainError):
        run.run_fits(scored, RECIPES, _stages(tmp_path), _limits(-1.0))
    full = run.Limits(Budget(None, time.monotonic()), least_free_gb=1e9)
    with pytest.raises(RuntimeError, match="disk"):
        run.run_fits(scored, RECIPES, _stages(tmp_path), full)
    (tmp_path / "processor_seconds.json").write_text('{"seconds": 3601}')
    with pytest.raises(Exception, match="ceiling"):
        run.run_fits(scored, RECIPES, _stages(tmp_path), _limits())
    assert quick == []


def test_e2_waits_for_an_e1_that_can_be_used(
    scored: Scored, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(run, "climb", lambda *_: _made(1.0, on=("ln_c",)))
    assert run.gives_a_map(_made(1.0, on=("ln_d", "ln_tau")))
    assert not run.gives_a_map(_made(1.0, failure="refused"))
    out = run.run_fits(scored, RECIPES, _stages(tmp_path), _limits())
    assert list(out) == ["E0", "E1"]
    result = run.result_of(out, scored, {}, 0.0)
    assert result["not_fitted"] == ["E2"]


def test_what_is_said_of_a_model(scored: Scored) -> None:
    state = lambda **fits: run.describe("E1", fits, scored)  # noqa: E731
    good = state(g=_made(5.0), m=_made(5.001))
    assert "parameters" in good
    assert "parameters" in state(g=_made(5.0, on=("ln_tau",)), m=_made(5.0, on=("ln_tau",)))
    for other in (
        state(g=_made(5.0), m=_made(6.0)),
        state(g=_made(5.0, on=("ln_d",)), m=_made(5.0, on=("ln_d",))),
        state(g=_made(5.0), m=_made(0.0, failure="refused")),
        state(g=_made(0.0, failure="refused"), m=_made(0.0, failure="refused")),
    ):
        assert "parameters" not in other


def test_a_start_as_high_as_the_best_but_on_a_bound_settles_nothing(scored: Scored) -> None:
    said = run.describe("E1", {"g": _made(5.0), "m": _made(4.995, on=("ln_c",))}, scored)
    assert "parameters" not in said
    assert "ended on a bound" in said["state"]


def test_values_the_agreeing_starts_do_not_share_are_named(scored: Scored) -> None:
    far = [0.0] * 5 + [math.log(9e7)] + [0.0] * 4
    one, two = _made(5.0) | {"x": far}, _made(5.0) | {"x": [0.3, *far[1:]]}
    said = run.describe("E1", {"g": one, "m": two, "p": _made(1.0)}, scored)
    assert said["not_to_be_read"] == ["mu_per_day_km2", "tau_days", "kappa0", run.RATIO]
    assert said["breaks_the_design_limit_on_branching"] is None
    assert (said["starts_that_agree"], said["starts_whose_taper_is_too_long_to_read"]) == (2, 2)


def _at(tau_days: float, **other: Any) -> dict[str, Any]:
    x = [0.0] * 10
    x[TAU] = math.log(tau_days)
    return _made(5.0, **other) | {"x": x}


@pytest.mark.parametrize(("spans", "read"), [(4.9, True), (5.1, False), (26.0, False)])
def test_a_taper_much_longer_than_the_rows_hides_the_branching_ratio(
    scored: Scored, spans: float, read: bool
) -> None:
    span = scored.window[1] - float(scored.catalogue.days.min())
    fit = _at(spans * span)
    said = run.describe("E1", {"g": fit, "m": fit}, scored)
    for name in ("tau_days", "kappa0", run.RATIO):
        assert (said["parameters"][name] is not None) is read
        assert (name not in said["not_to_be_read"]) is read


def test_what_is_not_to_be_read_is_not_written(scored: Scored) -> None:
    one, two = _at(30.0), _at(30.0)
    two["x"] = [0.3, *two["x"][1:]]
    said = run.describe("E1", {"g": one, "m": two}, scored)
    assert said["not_to_be_read"] == ["mu_per_day_km2"]
    unwritten = [n for n, v in said["parameters"].items() if v is None]
    assert unwritten == said["not_to_be_read"]


def test_only_the_upper_bound_of_the_taper_is_excused(scored: Scored) -> None:
    low, high = (math.exp(v) for v in run.FIT_BOX[TAU])
    short, endless = _at(low, on=("ln_tau",)), _at(high, on=("ln_tau",))
    assert "parameters" not in run.describe("E1", {"g": short, "m": short}, scored)
    assert "parameters" not in run.describe("E1", {"g": _at(30.0), "m": short}, scored)
    assert "parameters" in run.describe("E1", {"g": endless, "m": endless}, scored)
    assert not run.gives_a_map(short)
    assert run.gives_a_map(endless)


def test_the_design_limit_is_named_where_the_ratio_can_be_read(scored: Scored) -> None:
    said = run.describe("E1", {"g": _made(5.0), "m": _made(5.0)}, scored)
    assert said["not_to_be_read"] == []
    assert said["breaks_the_design_limit_on_branching"]  # kappa0 is 1 at x = 0


def test_the_printed_names_are_in_the_order_of_x(scored: Scored) -> None:
    said = run.in_units(np.zeros(12), scored.law)
    assert tuple(n for n in said if n != run.RATIO) == run.PRINTED


def test_a_refusal_of_e2s_map_stops_the_run(
    scored: Scored, tmp_path: Path, quick: list[np.ndarray], monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*_: object, **__: object) -> None:
        raise ValueError("no weight")

    monkeypatch.setattr(run, "training_map", refuse)
    with pytest.raises(run.StoppedError, match="E2's map"):
        run.run_fits(scored, RECIPES, _stages(tmp_path), _limits())


def test_a_score_that_is_not_a_number_is_a_failure() -> None:
    assert run._finite(_made(float("nan")))["failure"]
    assert run._finite(_made(1.0))["failure"] is None


def test_the_result_holds_no_score(scored: Scored, tmp_path: Path, quick: list[np.ndarray]) -> None:
    out = run.run_fits(scored, RECIPES, _stages(tmp_path), _limits())
    result = run.result_of(out, scored, {}, 0.0)
    text = json.dumps(result, allow_nan=False)
    assert '"score"' not in text
    assert "-10.0" not in text


def test_a_whole_run_on_a_synthetic_catalogue(scored: Scored, tmp_path: Path) -> None:
    scored = dataclasses.replace(scored, window=(100.0, 500.0))
    out = run.run_fits(scored, {"E0": "g", "E1": "gmp", "E2": "b"}, _stages(tmp_path), _limits())
    said = run.result_of(out, scored, {}, 0.0)["models"]
    assert said["E1"]["state"] == "maximum supported by two starts"
    assert set(said) == {"E0", "E1", "E2"}

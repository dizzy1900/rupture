"""The runner of the sequence measurement refuses, and describes (ADR-0106).

SYNTHETIC catalogues only. Nothing here reads a real row.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import yaml

from rupture.domain.common import sha256_hex
from rupture.pipelines import sequence_run as run
from rupture.pipelines.calculated_comparison import ComparisonRefusedError
from rupture.pipelines.recorded_event_data import (
    CalendarCutError,
    RecordedRows,
    benchmark_region,
)
from rupture.pipelines.sequence_worlds import WORLDS, Drawn, Planted, california, draw
from rupture.preregistration.check import RegistrationRefusedError
from rupture.scoring.recorded_event.model import plain_etas, recorded_event_etas_i
from rupture.scoring.recorded_event.sequences import apply
from tests.unit.preregistration.test_gate import _commit, _init_repo, _run_git

NAME = "a-synthetic-measurement"


@pytest.fixture
def repository(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A repository with a registration of this measurement that is not committed yet, and a scorer
    pretended, so that the refusals behind that one can be seen."""

    def never(*_: object, **__: object) -> None:
        pytest.fail("a catalogue was read")

    monkeypatch.setattr(run, "load_before_cut", never)
    monkeypatch.setattr(run, "SCORER", "pretended by a test")
    monkeypatch.setattr(run, "_runs_from", lambda _: True)
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "code.py").write_text("x = 1\n")
    (tmp_path / "uv.lock").write_text("\n")
    (tmp_path / "data.txt").write_text("a pointer to data older than the registration\n")
    _init_repo(tmp_path)
    _run_git(tmp_path, "add", ".")
    _commit(tmp_path, "code")
    _write(tmp_path, run.settings_of("0.98"))
    return tmp_path


def _write(root: Path, settings: dict[str, Any], **changed: Any) -> Path:
    folder = root / "experiments" / NAME
    folder.mkdir(parents=True, exist_ok=True)
    text = run.settings_text(settings)
    (folder / run.SETTINGS).write_text(text)
    region = benchmark_region(run.DATASET)
    record = {
        "experiment_id": NAME,
        "hypothesis": "none: this is a test",
        "arm": "rate_forecast",
        "region_id": region.id,
        "magnitude_min": region.target_min_magnitude,
        "magnitude_max": run.M_TOP,
        "magnitude_scale": "as published",
        "lead_time": "1d",
        "horizon": "30d",
        "primary_metric": "no_skill_claim",
        "scoring_rule": f"A less B, described.\n{run.SETTINGS} sha256 {sha256_hex(text)}\n",
        "reference_baseline": "ETAS-I with three factors",
        "as_of": "1998-01-01T00:00:00Z",
        "data_vintage": "a test",
        "statistical_power": {"alpha": 0.05, "target_power": 0.8, "effect": "none"},
        "failure_criterion": "none: this is a test",
        "test_data_paths": ["data.txt"],
    } | changed
    (folder / "preregistration.yaml").write_text(yaml.safe_dump(record))
    return folder


def _register(root: Path) -> None:
    _run_git(root, "add", ".")
    _commit(root, "register")


def _refused(root: Path, match: str) -> None:
    with pytest.raises((ComparisonRefusedError, RegistrationRefusedError), match=match):
        run.run(root, NAME, root / "nowhere")
    assert not (root / run.WORK).exists(), "nothing may be begun for a refused run"


def test_a_committed_registration_of_these_settings_is_ready(repository: Path) -> None:
    _refused(repository, "add-commit")
    _register(repository)
    ready = run.check_ready(repository, NAME)
    assert ready.settings["limit_on_branching"] == "0.98"
    assert ready.settings["scored_on"][1] == "1998-01-01T00:00:00+00:00"


def test_with_no_scorer_it_refuses_whatever_is_committed(
    repository: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _register(repository)
    monkeypatch.undo()
    assert run.SCORER is None
    with pytest.raises(run.NoScorerError, match="ADR-0055"):
        run.check_ready(repository, NAME)


def _edit_settings(root: Path) -> None:
    path = root / "experiments" / NAME / run.SETTINGS
    path.write_text(path.read_text() + " ")


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (_edit_settings, "not the one committed"),
        (lambda r: (r / "experiments" / NAME / run.SETTINGS).unlink(), "not the one committed"),
        (lambda r: (r / "src" / "code.py").write_text("x = 2\n"), "uncommitted code"),
        (
            lambda r: (r / "experiments" / NAME / "result.json").write_text("{}"),
            "overwritten",
        ),
        (
            lambda r: (r / "experiments" / NAME / "preregistration.yaml").write_text("a: b\n"),
            "does not pass",
        ),
    ],
)
def test_what_changed_after_the_registration_is_refused(
    repository: Path, change: Callable[[Path], object], reason: str
) -> None:
    _register(repository)
    change(repository)
    _refused(repository, reason)


@pytest.mark.parametrize(
    ("settings", "record", "reason"),
    [
        ({"psis": [0.0, 5.0]}, {}, "psis"),
        ({"limit_on_branching": "2"}, {}, "one of none, 0.98"),
        ({"scored_on": ["1990-01-01T00:00:00+00:00", "2007-01-01T00:00:00+00:00"]}, {}, "scored"),
        ({"code": {"rupture": "0"}}, {}, "code"),
        ({"another": 1}, {}, "another"),
        ({}, {"magnitude_min": 3.0}, "magnitude_min"),
        ({}, {"region_id": "california"}, "region_id"),
        ({}, {"scoring_rule": "A less B"}, "does not name the sha256"),
        ({}, {"horizon": "1d"}, "horizon"),
        ({}, {"primary_metric": "information_gain_per_event"}, "primary_metric"),
        ({}, {"as_of": "1985-01-01T00:00:00Z"}, "as_of"),
    ],
)
def test_a_registration_of_something_else_is_refused(
    repository: Path, settings: dict[str, Any], record: dict[str, Any], reason: str
) -> None:
    _write(repository, run.settings_of("0.98") | settings, **record)
    _register(repository)
    _refused(repository, reason)


# ------------------------------------------------------------------ the measurement
def _drawn() -> Drawn:
    planted = (Planted(6.0, 60.0, 90.0), Planted(6.0, 175.0, 200.0))
    return draw(
        np.random.default_rng([20270401, 3, 0, 4, 900]), "R78", WORLDS["M"],
        geometry=california(), background_a_day=0.8, end=300.0, planted=planted,
    )  # fmt: skip


def _rows(d: Drawn, keep: Any = None) -> RecordedRows:
    d = d if keep is None else d.altered(keep)
    return RecordedRows(
        dataset="SYNTHETIC-sequences", origin=None, days=d.days, longitudes=d.lon,
        latitudes=d.lat, magnitudes=d.magnitudes(), bin_index=d.bins,
    )  # fmt: skip


def test_it_describes_a_synthetic_catalogue_and_reads_nothing_after_the_end() -> None:
    d = _drawn()
    models = (plain_etas(d.parameters), recorded_event_etas_i(d.parameters))
    days = (0.0, 150.0, 280.0)
    told = run.measure(_rows(d), d.law, models, days, 0.98)
    assert told["fitted_sequences"] >= 1
    assert told["a_less_b"]["sequences"] >= 1
    assert told["few_sequences"]
    gain = told["a_less_b"]["gain_a_target"]
    assert told["a_less_e0_a_target"] - told["b_less_e0_a_target"] == pytest.approx(gain)
    assert run.measure(_rows(d, d.days < 280.0), d.law, models, days, 0.98) == told
    # What is fitted does not move with the rows that are scored.
    early = run.measure(_rows(d, d.days < 160.0), d.law, models, days, 0.98)
    assert [early[k] for k in ("factors", "scale", "psi")] == [
        told[k] for k in ("factors", "scale", "psi")
    ]


def test_plain_etas_against_itself_is_nought() -> None:
    d = _drawn()
    rows, steps = d.seen()
    base = plain_etas(d.parameters)
    made = run.follow(base, rows, d.law, steps, d.geometry, (0.0, 300.0)).tracks
    a = run.Adaptation()
    for t in made:
        assert run.over_e0(t, t, a) == pytest.approx(0.0, abs=1e-12)
        got = apply(t, run.Adaptation((1.3, 0.8, 1.2), 0.9, 0.1))
        b = run.over_e0(t, t, run.Adaptation((1.3, 0.8, 1.2)))
        assert run.over_e0(t, t, run.Adaptation((1.3, 0.8, 1.2), 0.9, 0.1)) - b == pytest.approx(
            float(got.gain[0]), abs=1e-9
        )


def test_a_result_that_git_has_seen_is_not_made_again(repository: Path) -> None:
    _register(repository)
    result = repository / "experiments" / NAME / "result.json"
    result.write_text("{}")
    _register(repository)
    result.unlink()
    _refused(repository, "overwritten")


def test_what_the_base_is_fitted_on_does_not_see_the_scored_years() -> None:
    """The law, the levels and the targets, with the made-up rows after the split altered."""
    rng = np.random.default_rng(7)
    days = np.sort(rng.random(4000) * 9800.0)
    bins = np.minimum(rng.geometric(0.2, 4000) - 1, 40)
    split = 6940.0  # 1990-01-01 in days from 1971-01-01

    def fitted(keep: Any, more: int) -> Any:
        b = np.where(days >= split, bins + more, bins)[keep]
        rows = RecordedRows(
            dataset="SYNTHETIC-calendar", origin=None, days=days[keep],
            longitudes=np.full(b.size, -120.0), latitudes=np.full(b.size, 36.0),
            magnitudes=2.5 + 0.1 * b, bin_index=b,
        )  # fmt: skip
        # A calendar is given to made-up rows here, so that the split by date can be seen to work.
        object.__setattr__(rows, "origin", datetime(1971, 1, 1, tzinfo=UTC))
        object.__setattr__(rows, "dataset", run.DATASET)
        return run.rows_to_fit(rows)

    whole = fitted(slice(None), 0)
    assert whole.law.fitted_before == run.FIT_END
    for other in (fitted(days < split, 0), fitted(slice(None), 9)):
        assert np.array_equal(whole.law.probabilities(), other.law.probabilities())
        assert np.array_equal(whole.catalogue.days, other.catalogue.days)
        assert np.array_equal(whole.catalogue.level, other.catalogue.level)
        assert np.array_equal(whole.steps.edges, other.steps.edges)
        assert np.array_equal(whole.steps.level, other.steps.level)


def test_a_row_at_the_read_end_is_refused() -> None:
    rows = RecordedRows(
        dataset=run.DATASET, origin=datetime(1971, 1, 1, tzinfo=UTC),
        days=np.array([1.0, 9862.0]), longitudes=np.full(2, -120.0), latitudes=np.full(2, 36.0),
        magnitudes=np.full(2, 3.0), bin_index=np.full(2, 5),
    )  # fmt: skip
    with pytest.raises(CalendarCutError):
        run.rows_to_fit(rows)
    d = _drawn()
    models = (plain_etas(d.parameters), recorded_event_etas_i(d.parameters))
    with pytest.raises(CalendarCutError):
        run.measure(rows, d.law, models, (0.0, 1.0, 2.0), None)


def test_the_settings_are_json_and_name_their_code() -> None:
    settings = run.settings_of("none")
    assert json.loads(run.settings_text(settings)) == settings
    assert len(settings["code"]["rupture"]) == 64
    assert run.main(["measure", "--experiment", NAME]) == 2

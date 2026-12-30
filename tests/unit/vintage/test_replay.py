"""The replay harness measures vintage and nothing else.

The windows here are not those of any registered experiment, so running this scores none of them.
"""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from rupture.adapters.catalogs import history_download
from rupture.adapters.forecasting.etas_mizrahi import MizrahiETAS
from rupture.commands.evaluate import app
from rupture.domain import Catalog, FitResult, VintagePolicy, VintageSummary
from rupture.pipelines import replay_experiments as experiments
from rupture.pipelines.replay import (
    SERIES,
    Outcome,
    ReplayPlan,
    fit_summary,
    outcome,
    run_replay,
    summarise,
    usable_block_lengths,
)
from rupture.pipelines.replay_experiments import (
    CLOSED,
    EXPERIMENTS,
    SEQUENCES,
    input_files,
    inputs_for,
    plan_for,
    refuse_unless_registered,
    region_for,
)
from rupture.preregistration.check import (
    RegistrationRefusedError,
    check_registration,
    require_passing,
)
from rupture.validation.prereg import _replay_problem
from rupture.validation.prereg import run as prereg_gate

ROOT = Path(__file__).resolve().parents[3]


class NothingIsEverRevised:
    """Test double: today's catalogue served as if each event were final a second after it."""

    source_id = "test-double-no-revision"

    def __init__(self, catalog: Catalog) -> None:
        self.asked: list[datetime] = []
        self._catalog = catalog.model_copy(
            update={
                "events": tuple(
                    e.model_copy(update={"available_time": e.origin_time + timedelta(seconds=1)})
                    for e in catalog.events
                )
            }
        )

    def available_as_of(self, instant: datetime, *, policy: VintagePolicy) -> Catalog:
        self.asked.append(instant)
        return self._catalog.as_of(instant, policy)

    def vintage(self, reference_time: datetime | None = None) -> VintageSummary:
        return self._catalog.vintage_summary(reference_time)


PLAN = ReplayPlan(
    fit_cutoff=datetime(2018, 4, 1, tzinfo=UTC),
    # The magnitude 4.3 of 2018-10-10 was published later, so the two arms' inputs differ here.
    first_issue=datetime(2018, 10, 13, tzinfo=UTC),
    horizon=timedelta(days=180),
    n_windows=1,
    mc=4.3,
    auxiliary_years=2.0,
    n_simulations=5,
    seeds=(1, 2),
    evaluation_simulations=20,
)


@pytest.fixture(scope="module")
def replayed() -> dict[str, dict[str, Any]]:
    final, source, region, convert = inputs_for(ROOT, SEQUENCES["turkiye"])
    unrevised = NothingIsEverRevised(final)
    return {
        "unrevised": {
            **run_replay(final, unrevised, region, PLAN, convert),
            "asked": unrevised.asked,
        },
        "restored": run_replay(final, source, region, PLAN, convert),
    }


def test_the_as_of_arm_is_given_no_instant_but_the_cut_the_issue_and_the_window_end(
    replayed: dict[str, dict[str, Any]],
) -> None:
    """The fit is first and gets the cutoff's catalogue. A later one would hold later revisions,
    which the vintage assertion cannot see because it is told the same instant."""
    closes = PLAN.first_issue + PLAN.horizon
    assert replayed["unrevised"]["asked"] == [PLAN.fit_cutoff, PLAN.first_issue, closes]


def test_without_revisions_the_two_arms_are_identical(
    replayed: dict[str, dict[str, Any]],
) -> None:
    """If this were not exactly zero, the harness itself would be producing an effect."""
    result = replayed["unrevised"]
    assert result["fits"]["final"]["parameters"] == result["fits"]["as_of"]["parameters"]
    for window in result["windows"]:
        pooling = window["delta"]["pooling"]
        assert pooling["log_rates"] == pooling["benchmark_log_rates"]
        assert window["expected"]["final"] == window["expected"]["as_of"]
        assert window["inputs"]["magnitude_differs"] == 0


def test_restored_inputs_do_differ_and_both_arms_face_the_same_targets(
    replayed: dict[str, dict[str, Any]],
) -> None:
    windows = replayed["restored"]["windows"]
    assert any(w["inputs"]["magnitude_differs"] or w["inputs"]["only_in_final"] for w in windows)
    for w in windows:
        pooling = w["delta"]["pooling"]
        assert len(pooling["log_rates"]) == len(pooling["benchmark_log_rates"]) == w["n_targets"]


def test_missing_events_and_revised_values_add_up_to_the_delta(
    replayed: dict[str, dict[str, Any]],
) -> None:
    summary = summarise(replayed["restored"], n_resamples=20)
    parts = [summary[k]["nats_per_event"] for k in ("missing_events_delta", "revised_values_delta")]
    assert sum(parts) == pytest.approx(summary["delta"]["nats_per_event"])
    assert len(summary["simulation_noise"]["delta_by_seed"]) == 2


def test_an_event_published_below_mc_is_revised_and_not_missing() -> None:
    """Today it is in the slice; at issue it was public but below Mc, so not in the as-of slice."""
    final, _, region, convert = inputs_for(ROOT, SEQUENCES["turkiye"])
    issue = PLAN.first_issue
    raised = MizrahiETAS.training_slice(final, region, issue, 4.3).events[-1]

    class PublishedLower(NothingIsEverRevised):
        def available_as_of(self, instant: datetime, *, policy: VintagePolicy) -> Catalog:
            held = super().available_as_of(instant, policy=policy)
            lower = raised.magnitude.model_copy(update={"value": 3.6})
            return held.model_copy(
                update={
                    "events": tuple(
                        e.model_copy(update={"magnitude": lower}) if e.id == raised.id else e
                        for e in held.events
                    )
                }
            )

    plan = replace(PLAN, n_simulations=2, seeds=(1,))
    window = run_replay(final, PublishedLower(final), region, plan, convert)["windows"][0]
    assert window["inputs"]["only_in_final"] == 1
    assert window["expected"]["published_only"] == window["expected"]["final"]
    missing = window["missing_events_delta"]["pooling"]
    assert missing["log_rates"] == missing["benchmark_log_rates"]


def test_a_block_as_long_as_the_schedule_is_not_used() -> None:
    """Its interval has zero width, which would read as excluding zero whatever the data say."""
    assert usable_block_lengths(6, (1, 2, 3, 5, 8)) == [1, 2, 3]
    assert usable_block_lengths(30, (1, 2, 3, 5, 8)) == [1, 2, 3, 5, 8]


def _window(day: int, final: list[float], as_of: list[float]) -> dict[str, Any]:
    def terms(a: list[float], b: list[float]) -> dict[str, Any]:
        return {
            "pooling": {
                "log_rates": a,
                "benchmark_log_rates": b,
                "n_forecast": 1.0,
                "benchmark_n_forecast": 1.0,
            }
        }

    gain = sum(final) - sum(as_of)
    return {
        "issue_time": f"2020-02-{day:02d}T00:00:00+00:00",
        "n_targets": len(final),
        "delta_nats_by_seed": [gain - 0.2, gain + 0.2],
        **{name: terms(final, as_of) for name in SERIES},
        "tests": {"final": {"N": True}, "as_of": {"N": day != 1}},
    }


def test_summary_reports_the_outcome_and_the_seed_spread() -> None:
    steady = [_window(d, [-1.0, -1.0], [-1.5, -1.4]) for d in range(1, 9)]
    shown = summarise({"windows": steady}, n_resamples=200, family_size=3)
    assert shown["delta"]["nats_per_event"] == pytest.approx(0.45)
    assert shown["outcome"] == Outcome.EFFECT_SHOWN
    assert shown["consistency_verdicts_flipped"] == ["2020-02-01:N"]
    assert shown["simulation_noise"]["delta_by_seed"] == pytest.approx([0.35, 0.55])
    assert shown["simulation_noise"]["standard_error_of_mean"] == pytest.approx(0.1)


@pytest.mark.parametrize(
    ("intervals", "expected"),
    [
        ([(0.01, 0.4), (0.02, 0.5)], Outcome.EFFECT_SHOWN),
        ([(-0.4, -0.01), (-0.5, -0.02)], Outcome.EFFECT_SHOWN),
        ([(-0.05, 0.04), (-0.09, 0.09)], Outcome.PRACTICALLY_NULL),
        ([(-0.05, 0.04), (-0.05, 0.11)], Outcome.INCONCLUSIVE),
        ([(0.01, 0.4), (-0.4, -0.01)], Outcome.INCONCLUSIVE),
        ([(-3.284, 0.335)], Outcome.INCONCLUSIVE),
        ([(0.02, 0.08)], Outcome.EFFECT_WITHIN_MARGIN),
        ([(-0.08, -0.02), (-0.09, -0.01)], Outcome.EFFECT_WITHIN_MARGIN),
        ([(0.02, 0.08), (0.02, 0.12)], Outcome.EFFECT_SHOWN),
    ],
)
def test_a_wide_interval_around_zero_is_not_a_null(
    intervals: list[tuple[float, float]], expected: Outcome
) -> None:
    assert outcome(intervals, 0.10) is expected


def test_the_unstable_turkiye_fit_is_flagged_and_nepals_is_not() -> None:
    """The parameters are those of the two scored replays."""
    flagged = {}
    for name in ("turkiye", "nepal"):
        path = ROOT / "reports" / "replay" / f"vintage-replay-etas-{name}-30d.json"
        scored = json.loads(path.read_text(encoding="utf-8"))["fits"]["final"]
        fit = FitResult.model_construct(
            parameters=scored["parameters"],
            n_events=scored["n_events"],
            mc=scored["mc"],
            converged=scored["converged"],
            diagnostics={},
        )
        flagged[name] = not fit_summary(fit)["offspring_variance_finite"]
    assert flagged == {"turkiye": True, "nepal": False}


# ------------------------------------------------------------------ the command's refusals
@pytest.mark.parametrize("name", SEQUENCES)
def test_a_closed_registration_does_not_cover_the_replay_that_replaces_it(name: str) -> None:
    """The daily ones open a day earlier than today's plan. On their own first day they pass."""
    sequence = SEQUENCES[name]
    region = region_for(ROOT, sequence)
    plan = plan_for(sequence)
    daily = require_passing(ROOT, f"vintage-replay-etas-{name}-1d")
    with pytest.raises(RegistrationRefusedError, match="first issue time is") as refused:
        refuse_unless_registered(daily, region, plan)
    assert "horizon" not in str(refused.value)
    refuse_unless_registered(
        daily, region, replace(plan, first_issue=plan.first_issue - timedelta(days=1))
    )
    monthly = require_passing(ROOT, f"vintage-replay-etas-{name}-30d")
    with pytest.raises(RegistrationRefusedError, match="horizon is 1 day"):
        refuse_unless_registered(monthly, region, plan)


@pytest.fixture
def reopened(monkeypatch: pytest.MonkeyPatch) -> None:
    """Closed daily registrations stand in for the replacements that do not exist yet."""
    monkeypatch.setattr(experiments, "CLOSED", {})
    monkeypatch.setattr(
        experiments, "EXPERIMENTS", {f"vintage-replay-etas-{n}-1d": n for n in SEQUENCES}
    )
    monkeypatch.setattr(
        experiments,
        "plan_for",
        lambda s, _run=None: replace(
            plan_for(s), first_issue=plan_for(s).first_issue - timedelta(days=1)
        ),
    )
    monkeypatch.setattr(experiments, "git", lambda *_a: "")


def test_a_report_states_the_whole_plan_it_ran(
    reopened: None, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The seeds, windows and cutoff are prose in a registration, so the report has to give them."""
    summary = {"delta": {"nats_per_event": 0.0, "n_events": 0}, "outcome": "inconclusive"}
    monkeypatch.setattr(experiments, "run_replay", lambda *_a, **_k: {})
    monkeypatch.setattr(experiments, "summarise", lambda *_a, **_k: summary)
    name = "vintage-replay-etas-nepal-1d"
    result = CliRunner().invoke(app, ["replay", "--experiment", name, "--out", str(tmp_path)])
    assert result.exit_code == 0, result.output
    report = json.loads((tmp_path / f"{name}.json").read_text(encoding="utf-8"))
    assert report["plan"] == {
        "fit_cutoff": "2015-04-01T00:00:00+00:00",
        "first_issue": "2015-04-25T00:00:00+00:00",
        "horizon": "1d",
        "n_windows": 29,
        "mc": 4.4,
        "auxiliary_years": 2.0,
        "n_simulations": 200,
        "seeds": list(range(23, 33)),
        "evaluation_simulations": 500,
    }
    assert "data/fixtures/comcat_history/nepal-2005-2015.jsonl.gz" in report["inputs_sha256"]
    assert set(report["clocks"]) == {"updated", "indexed"}


def test_every_input_file_is_hashed_and_uncommitted_ones_or_an_old_report_stop_the_run(
    reopened: None, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    names = {n: {f.name for f in input_files(ROOT, s)} for n, s in SEQUENCES.items()}
    assert {"california-2018-2019.jsonl.gz", "loader.py"} < names["california"]
    assert "comcat-california-2018-2019-m3.geojson" in names["california"]
    assert names["nepal"] == {"nepal-2005-2015.jsonl.gz", "region.json", "region.geojson"}

    monkeypatch.setattr(experiments, "run_replay", lambda *_a, **_k: pytest.fail("scored anyway"))
    edited = " M data/regions/nepal-himalaya/region.json"
    monkeypatch.setattr(experiments, "git", lambda *_a: edited)
    args = ["replay", "--experiment", "vintage-replay-etas-nepal-1d", "--out", str(tmp_path)]
    assert "uncommitted inputs" in CliRunner().invoke(app, args).output

    monkeypatch.setattr(experiments, "git", lambda *_a: "")
    (tmp_path / "vintage-replay-etas-nepal-1d.json").write_text("{}", encoding="utf-8")
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 1
    assert "already exists" in result.output


def test_a_replay_whose_history_is_not_downloaded_names_the_command(
    reopened: None, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Only the bundle's location is changed."""
    monkeypatch.setattr(experiments, "run_replay", lambda *_a, **_k: pytest.fail("scored anyway"))
    monkeypatch.setattr(history_download, "DIRECTORY", tmp_path / "nothing-here")
    args = ["replay", "--experiment", "vintage-replay-etas-california-1d", "--out", str(tmp_path)]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 1
    assert "rupture catalog download-history california-2018-2019" in result.output
    assert list(tmp_path.iterdir()) == []


def test_the_gate_holds_replay_reports_to_their_registration(tmp_path: Path) -> None:
    """The committed two name it; a report without one, or naming another commit, does not."""
    named = [f for f in prereg_gate(ROOT).findings if "replay report names" in f]
    assert len(named) == 2

    name = "vintage-replay-etas-nepal-30d"
    check = check_registration(ROOT, ROOT / "experiments" / name / "preregistration.yaml")
    scored = ROOT / "reports" / "replay" / f"{name}.json"
    assert _replay_problem(scored, check) is None
    assert "no pre-registration" in (_replay_problem(scored, None) or "")
    copy = tmp_path / scored.name
    payload = json.loads(scored.read_text(encoding="utf-8"))
    for change in ({"preregistration_commit": "0" * 40}, {"preregistration_sha256": "0" * 64}):
        copy.write_text(json.dumps({**payload, **change}), encoding="utf-8")
        assert "different registration" in (_replay_problem(copy, check) or "")
    copy.write_text("{}", encoding="utf-8")
    assert "does not name" in (_replay_problem(copy, check) or "")


@pytest.mark.parametrize("experiment", [*CLOSED, *EXPERIMENTS])
def test_nothing_can_be_scored_today(experiment: str, tmp_path: Path) -> None:
    """Closed registrations stay closed; the replacements are not registered yet."""
    result = CliRunner().invoke(app, ["replay", "--experiment", experiment, "--out", str(tmp_path)])
    assert result.exit_code == 1
    assert "refusing to score" in result.output
    assert list(tmp_path.iterdir()) == []


def test_replacement_windows_all_open_after_the_first_mainshock() -> None:
    for sequence in SEQUENCES.values():
        plan = plan_for(sequence)
        assert timedelta(0) < plan.first_issue - sequence.first_mainshock <= timedelta(days=1)
        assert len(plan.issues()) == 29

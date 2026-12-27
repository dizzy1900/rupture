"""The audit's machinery, on the committed California fixture and the committed published files.

The fixture's fit and history are real and its window is no part of the audit. The published files
are read only to check that they are read correctly: nothing here rescores a published window.
"""

from __future__ import annotations

import json
import math
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from etas import simulation as etas_sim
from etas.inversion import upper_gamma_ext

from rupture.adapters.evaluation.pycsep import PyCSEPEvaluator
from rupture.adapters.forecasting.etas_expected import NotForecastableError
from rupture.adapters.forecasting.etas_mizrahi import CalculatedCounts, MizrahiETAS
from rupture.domain import Catalog, FitResult, Region, TestName
from rupture.pipelines import simulation_noise as sn
from rupture.pipelines.evaluate import target_slice
from rupture.pipelines.run_forecast import history_for
from rupture.preregistration.check import RegistrationRefusedError
from tests.fixtures.forecasting.loader import FIXTURE_DIR, fixture_region, load_fixture_catalog

ROOT = Path(__file__).resolve().parents[3]
CUTOFF = datetime(2019, 7, 1, tzinfo=UTC)


@pytest.fixture(scope="module")
def catalog() -> Catalog:
    return load_fixture_catalog()


@pytest.fixture(scope="module")
def region() -> Region:
    return fixture_region()


@pytest.fixture(scope="module")
def model(region: Region) -> MizrahiETAS:
    path = FIXTURE_DIR / "fit-2019-07-01" / "fit_result.json"
    m = MizrahiETAS(auxiliary_years=0.5)
    m.load_fit(FitResult.model_validate_json(path.read_text(encoding="utf-8")), region)
    return m


@pytest.fixture(scope="module")
def audited(
    model: MizrahiETAS, catalog: Catalog, region: Region
) -> tuple[sn.PublishedWindow, dict[str, Any]]:
    """A 'published' window made here, then audited: it must reproduce itself."""
    fit = model.fit_result
    assert fit is not None
    history = history_for(catalog, CUTOFF, fit.mc)
    grid = model.forecast(history, CUTOFF, sn.HORIZON, n_simulations=20, seed=3)
    target = target_slice(catalog, grid, region)
    results = PyCSEPEvaluator().evaluate(grid, target, [TestName.L], n_simulations=20, seed=3)
    window = sn.PublishedWindow(
        issue_time=CUTOFF,
        fit_cutoff=fit.fit_cutoff,
        parameter_hash=fit.parameter_snapshot_hash,
        total=grid.total_expected(),
        n_targets=results[0].n_target_events,
        log_likelihood=results[0].statistic,
        passed={"L": results[0].passed},
    )
    record = sn.audit_window(
        model, catalog, region, window, n_simulations=20, seed=3, reseeds=(1, 2), superpose=10
    )
    return window, record


def test_a_rebuilt_window_is_the_published_one_and_the_score_is_the_l_test(
    audited: tuple[sn.PublishedWindow, dict[str, Any]],
) -> None:
    window, record = audited
    assert window.n_targets > 100  # Ridgecrest
    assert record["reproduced"]
    assert record["rebuilt"]["log_likelihood"] == pytest.approx(window.log_likelihood, rel=1e-12)
    assert record["calculated"]["n_targets"] == window.n_targets
    assert record["calculated"]["log_likelihood"] != record["rebuilt"]["log_likelihood"]
    assert len(set(record["reseeded_log_likelihoods"])) == 2
    json.dumps(record)


def test_any_difference_from_the_published_window_is_noticed(
    audited: tuple[sn.PublishedWindow, dict[str, Any]],
) -> None:
    window, record = audited
    arm, key = record["rebuilt"], window.parameter_hash
    assert sn.reproduces(window, key, arm)
    assert not sn.reproduces(window, "another", arm)
    for change in (
        {"total": window.total * (1 + 1e-6)},
        {"n_targets": window.n_targets + 1},
        {"log_likelihood": window.log_likelihood * (1 + 1e-6)},
    ):
        assert not sn.reproduces(replace(window, **change), key, arm)


def test_a_calculated_grid_has_no_draws_and_keeps_its_refusals(
    model: MizrahiETAS, catalog: Catalog
) -> None:
    fit = model.fit_result
    assert fit is not None
    history = history_for(catalog, CUTOFF, fit.mc)
    settings = CalculatedCounts(max_horizon_branching_ratio=1.0)
    first = model.forecast(history, CUTOFF, sn.HORIZON, calculated=settings, seed=1)
    again = model.forecast(history, CUTOFF, sn.HORIZON, calculated=settings, seed=2)
    assert first.expected_counts == again.expected_counts
    assert first.n_simulations is None
    assert "calculated mean (ADR-0077)" in (first.notes or "")
    assert "seed=None" in (first.notes or "")
    simulated = model.forecast(
        history, CUTOFF, sn.HORIZON, n_simulations=40000, seed=5, superpose=1000
    )
    # this fit has alpha < beta / 2, so its simulated mean does converge
    # and is resolved well below the 2 % that a half-bin slip in m_ref moves the total
    assert simulated.total_expected() == pytest.approx(first.total_expected(), rel=0.01)
    with pytest.raises(NotForecastableError):
        model.forecast(history, CUTOFF, sn.HORIZON, calculated=CalculatedCounts(1e-6))


def record(published: float, calculated: float, n: int, seeds: list[float]) -> dict[str, Any]:
    """SYNTHETIC scores."""
    day = 1 + n
    return {
        "issue_time": datetime(2022, 1, day, tzinfo=UTC).isoformat(),
        "published": {"total": 1.0, "log_likelihood": published, "n_targets": n},
        "rebuilt": {"total": 1.0, "log_likelihood": published, "n_targets": n},
        "calculated": {"total": 2.0, "log_likelihood": calculated, "n_targets": n},
        "published_passed": {"N": True, "L": None},
        "calculated_passed": {"N": n == 0, "L": None},
        "reseeded_log_likelihoods": seeds,
        "reproduced": True,
    }


def test_the_figures_are_the_registered_ones() -> None:
    windows = [record(-10.0, -8.0, 3, [-9.0, -11.0]), record(-1.0, -2.0, 0, [-1.0, -1.0])]
    out = sn.shift(windows)
    assert out["per_event"] == pytest.approx((2.0 - 1.0) / 3)  # empty windows count
    assert out["busiest_window"] == windows[0]["issue_time"]
    assert out["per_event_without_busiest_window"] is None
    assert out["reseeded_minus_calculated_per_event"]["values"] == pytest.approx([0.0, -2.0 / 3])
    assert out["windows_where_simulated_total_is_below"] == 2
    scores = {
        datetime.fromisoformat(w["issue_time"]): v
        for w, v in zip(windows, (-9.0, -1.5), strict=True)
    }
    gain = sn.comparison(windows, scores)
    assert gain["against_published"] == pytest.approx(0.5 / 3)
    assert gain["against_calculated"] == pytest.approx(-0.5 / 3)
    assert gain["sign_changes"]
    assert [c["test"] for c in sn.verdict_changes(windows)] == ["N"]


@pytest.mark.parametrize(
    ("value", "reading"),
    [
        (0.05, "material"),
        (-0.2, "material"),
        (0.0499, "not material"),
        (None, "undefined"),
        (-math.inf, "undefined"),
    ],
)
def test_the_verdict_reads_the_primary_figure_only(value: float | None, reading: str) -> None:
    assert sn.verdict({"per_event": value}) == reading


@pytest.mark.parametrize("region_id", list(sn.REGIONS))
def test_the_published_comparisons_are_recovered_from_the_committed_files(region_id: str) -> None:
    """Pooled gains rebuilt from window likelihoods equal the ones the files publish."""
    baseline = sn.baseline_schedule(ROOT, region_id)
    matched = sn.matched_schedule(ROOT, region_id, baseline)
    assert (baseline.n_simulations, matched.n_simulations) == (1000, 100)
    assert len(baseline.windows) == len(matched.windows) == 55
    assert baseline.windows[0].issue_time == sn.REGIONS[region_id].first_issue
    challengers = sn.challenger_log_likelihoods(ROOT, region_id)
    assert set(challengers) == set(sn.BENCHMARK_OF)
    n = sum(w.n_targets for w in baseline.windows)
    raw = json.loads(
        (
            ROOT / "reports/challenger" / region_id / f"schedule-{region_id}-challengers.json"
        ).read_text(encoding="utf-8")
    )
    for model, published in raw["models"].items():
        mine = sum(challengers[model][w.issue_time] - w.log_likelihood for w in baseline.windows)
        assert mine / n == pytest.approx(
            published["pooled_paired_test"]["information_gain_per_event"], abs=1e-9
        )


@pytest.mark.parametrize("region_id", list(sn.REGIONS))
def test_the_ntpp_comparison_is_against_its_own_etas_arm(region_id: str) -> None:
    """Each window's published T statistic comes back only from the matched arm."""
    baseline = sn.baseline_schedule(ROOT, region_id)
    matched = sn.matched_schedule(ROOT, region_id, baseline)
    scores = sn.challenger_log_likelihoods(ROOT, region_id)["ntpp"]
    path = ROOT / f"reports/protocol/{region_id}/eval/schedule-{region_id}-ntpp.json"
    raw = json.loads(path.read_text(encoding="utf-8"))["windows"]
    arms = {"baseline": baseline, "matched": matched}
    own = arms[sn.BENCHMARK_OF["ntpp"]].windows
    checked = 0
    for w, published in zip(own, raw, strict=True):
        assert w.fit_cutoff == datetime(2022, 1, 1, tzinfo=UTC)
        assert w.parameter_hash == baseline.windows[0].parameter_hash
        if w.n_targets:
            gain = (scores[w.issue_time] - w.log_likelihood) / w.n_targets
            assert gain == pytest.approx(published["comparison"]["T"]["statistic"], abs=1e-9)
            checked += 1
    assert checked > 20


def test_only_reproduced_windows_enter_the_primary_figure() -> None:
    kept, revised = record(-10.0, -9.0, 4, [-9.5, -9.7]), record(-10.0, 90.0, 5, [-9.0, -9.0])
    revised["reproduced"] = False
    out = sn.summarise({"baseline": [kept, revised], "matched": [kept]}, {})
    assert out["baseline"]["reproduced"]["per_event"] == pytest.approx(0.25)
    assert out["baseline"]["not_reproduced"]["per_event"] == pytest.approx(20.0)
    assert out["baseline"]["windows_not_reproduced"] == [revised["issue_time"]]
    assert out["verdict"] == "material"


def test_a_window_without_targets_scores_minus_its_total(
    model: MizrahiETAS, catalog: Catalog
) -> None:
    fit = model.fit_result
    assert fit is not None
    history = history_for(catalog, CUTOFF, fit.mc)
    grid = model.forecast(history, CUTOFF, sn.HORIZON, calculated=CalculatedCounts(1.0))
    empty = catalog.model_copy(update={"events": ()})
    assert sn.joint_log_likelihood(grid, empty) == (-grid.total_expected(), 0)


def test_targets_are_filtered_by_the_regions_depth(
    audited: tuple[sn.PublishedWindow, dict[str, Any]],
    model: MizrahiETAS,
    catalog: Catalog,
    region: Region,
) -> None:
    window, whole = audited
    shallow = region.model_copy(update={"depth_max_km": 5.0})
    out = sn.audit_window(
        model, catalog, shallow, window, n_simulations=20, seed=3, reseeds=(), superpose=10
    )
    assert 0 < out["rebuilt"]["n_targets"] < whole["rebuilt"]["n_targets"]
    assert not out["reproduced"]


@pytest.mark.parametrize("omega", [0.0, 0.012, 0.0987])
def test_the_faster_delays_are_the_packages_own(omega: float) -> None:
    """SYNTHETIC draws: one seed, both inverses."""
    original = etas_sim.inverse_upper_gamma_ext
    log10_c, log10_tau = -1.9861, 3.1288
    np.random.seed(4)
    slow = np.asarray(etas_sim.simulate_aftershock_time(log10_c, omega, log10_tau, size=3000))
    np.random.seed(4)
    with sn.fast_delays():
        fast = np.asarray(etas_sim.simulate_aftershock_time(log10_c, omega, log10_tau, size=3000))
    assert etas_sim.inverse_upper_gamma_ext is original
    c, tau = 10.0**log10_c, 10.0**log10_tau
    assert upper_gamma_ext(-omega, (slow + c) / tau) == pytest.approx(
        upper_gamma_ext(-omega, (fast + c) / tau), rel=1e-4
    )
    np.random.seed(4)
    asked = (1.0 - np.random.uniform(size=3000)) * upper_gamma_ext(-omega, c / tau)
    assert upper_gamma_ext(-omega, (fast + c) / tau) == pytest.approx(asked, rel=1e-9)


def test_a_seed_that_misses_a_target_cell_is_counted_not_averaged() -> None:
    out = sn.shift([record(-10.0, -9.0, 4, [-9.5, -math.inf, -9.7])])
    spread = out["reseeded_minus_calculated_per_event"]
    assert (spread["n_seeds"], spread["n_minus_infinity"]) == (3, 1)
    assert spread["mean"] == pytest.approx(-0.15)


def test_an_unregistered_audit_is_refused(tmp_path: Path, region: Region) -> None:
    with pytest.raises(sn.AuditRefusedError, match="no audit is defined"):
        sn.check_ready(tmp_path, "california", region)
    with pytest.raises(RegistrationRefusedError, match="no pre-registration"):
        sn.check_ready(tmp_path, "turkiye-eaf", region)


def test_minus_infinity_is_written_as_unknown() -> None:
    assert sn._finite({"a": [-math.inf, 1.0], "b": (math.nan,)}) == {"a": [None, 1.0], "b": [None]}
    assert timedelta(days=30) == sn.HORIZON

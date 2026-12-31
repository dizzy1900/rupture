"""The budget of a known law, against closed forms, an independent calculation and simulation."""

from __future__ import annotations

import math

import numpy as np
import pytest

from rupture.domain.recorded_events import BinnedMagnitudeLaw, LevelSteps
from rupture.pipelines import predictability_budget_check as check
from rupture.pipelines import predictability_budget_judge as judge
from rupture.pipelines import predictability_budget_repair as repair
from rupture.pipelines.predictability_budget_check import with_branching
from rupture.scoring.predictability_budget import (
    BranchingError,
    Meshes,
    rank_among,
    realised_budget,
    share_with_a_recent_event,
    space_time_budget,
    temporal_budget,
    two_state_magnitude_part,
)
from rupture.scoring.recorded_event.kernels import EtasParameters
from rupture.scoring.recorded_event.model import plain_etas
from rupture.scoring.recorded_event.score import EngineOptions, RecordedCatalogue, evaluate

LATE = (2.0e5, 2.00001e5)
"""Long after the start: the stationary law."""


def independent_law(mu: float) -> tuple[EtasParameters, BinnedMagnitudeLaw]:
    """The parameters of the derivation made without sight of this code (ADR-0105)."""
    law = BinnedMagnitudeLaw.gutenberg_richter(
        beta=math.log(10.0), m_ref=3.0, delta_m=0.05, m_top=7.975
    )
    p = EtasParameters(
        log10_mu=math.log10(mu), log10_k0=0.0, a=1.7 + 0.6 * 1.2, log10_c=-2.0, omega=0.07,
        log10_tau=math.log10(3000.0), log10_d=0.0, gamma=1.2, rho=0.6,
    )  # fmt: skip
    return with_branching(p, 0.8, law), law


@pytest.mark.parametrize(("background", "theirs"), [(1e-3, 3.811), (0.1, 1.160), (10.0, 0.133)])
def test_times_agree_with_an_independent_calculation(background: float, theirs: float) -> None:
    p, law = independent_law(1e-6)
    found = temporal_budget(p, law, background_per_day=background, window=LATE)
    assert found.per_event == pytest.approx(theirs, rel=0.005)
    assert found.mean_rate == pytest.approx(background / 0.2, rel=1e-3)


def test_times_and_places_agree_with_an_independent_calculation() -> None:
    p, law = independent_law(2e-5)
    coarse = Meshes(age=0.3, distance=0.2, transform=0.5, window_nodes=2)
    found = space_time_budget(p, law, window=LATE, meshes=coarse)
    assert found.per_event == pytest.approx(2.063, rel=0.01)


def small_law(branching: float) -> tuple[EtasParameters, BinnedMagnitudeLaw]:
    law = BinnedMagnitudeLaw.gutenberg_richter(beta=2.3, m_ref=3.0, delta_m=0.1, m_top=5.95)
    p = EtasParameters(
        log10_mu=-5.0, log10_k0=0.0, a=1.0, log10_c=-2.0, omega=0.1, log10_tau=2.5, log10_d=0.0,
        gamma=0.0, rho=1.0,
    )  # fmt: skip
    return with_branching(p, branching, law), law


def test_no_clustering_is_worth_nothing() -> None:
    p, law = small_law(1e-12)
    window = (100.0, 200.0)
    assert abs(temporal_budget(p, law, background_per_day=0.1, window=window).per_event) < 1e-6
    assert abs(space_time_budget(p, law, window=window).per_event) < 1e-6


def test_weak_clustering_follows_the_first_order_formula() -> None:
    """``E over m of the integral of (mu + a) ln(1 + a / mu) - a``, ``a = kappa_m h(u)``."""
    from rupture.scoring.recorded_event.kernels import kappa, omori_density  # noqa: PLC0415

    p, law = small_law(1e-3)
    mu = 1.0
    y = np.linspace(math.log(1e-8), math.log(1e5), 20_001)
    u = np.exp(y)
    pmf = law.probabilities()
    a = kappa(p, np.arange(pmf.size), 0.1)[:, None] * omori_density(p, u)
    first = float(pmf @ np.trapezoid(((mu + a) * np.log1p(a / mu) - a) * u, y, axis=1))
    found = temporal_budget(p, law, background_per_day=mu, window=(5e4, 5.1e4))
    assert found.per_event == pytest.approx(first, rel=0.005)


def test_a_process_that_begins_empty_has_a_budget_when_supercritical() -> None:
    p, law = small_law(1.04)
    early = temporal_budget(p, law, background_per_day=0.1, window=(100.0, 200.0))
    late = temporal_budget(p, law, background_per_day=0.1, window=(1000.0, 1100.0))
    assert 0.0 < early.mean_rate < late.mean_rate < math.inf


def test_a_refused_window() -> None:
    p, law = small_law(0.5)
    with pytest.raises(ValueError, match="window"):
        temporal_budget(p, law, background_per_day=0.1, window=(200.0, 100.0))


def test_the_share_of_events_with_a_recent_one() -> None:
    p, _ = small_law(1e-12)
    found = share_with_a_recent_event(
        p, 1e-12, background_per_day=0.3, recent_days=1.0, window=(100.0, 200.0)
    )
    assert found == pytest.approx(-math.expm1(-0.3), rel=1e-6)


def test_the_magnitude_part() -> None:
    a, q = np.array([0.5, 0.5]), np.array([0.9, 0.1])
    assert two_state_magnitude_part(a, a, 0.3) == pytest.approx(0.0, abs=1e-15)
    assert two_state_magnitude_part(np.array([1.0, 1e-300]), np.array([1e-300, 1.0]),
                                    0.5) == pytest.approx(math.log(2.0))  # fmt: skip
    assert two_state_magnitude_part(a, q, 0.3) > 0.0


def test_the_simulated_route_agrees_on_a_small_run() -> None:
    law = check.Law(0.5, 1.0, 2.3, -2.0, 0.1, 2.5, 0.02)
    rng, rows = np.random.default_rng(5), []
    for _ in range(60):
        days, at, bins = check.draw_clusters(rng, law)
        rate, whole = check.direct_rates(law, days, at, bins, 0.0)
        rows.append([rate.size, float(np.sum(np.log(rate))), whole])
    gain, error = judge.simulated_gain(np.array(rows, dtype=np.float64), 1.0)
    truth = temporal_budget(
        law.parameters(), law.marks(), background_per_day=0.02, window=check.WINDOW
    )
    assert abs(gain - truth.per_event) < 4.0 * error
    assert error < 0.1 * truth.per_event


def test_realised_budget_is_the_gain_over_a_poisson_process_counted_by_hand() -> None:
    p, law = small_law(0.5)
    geometry = check.square(2.0)
    days = np.array([1.0, 12.0, 12.5, 30.0])
    rows = RecordedCatalogue(
        days=days, lon=np.array([0.5, 1.0, 1.001, 1.5]), lat=np.zeros(4),
        bin_index=np.array([0, 9, 0, 2]), level=np.zeros(4, dtype=np.int64), dataset="SYNTHETIC-t",
    )  # fmt: skip
    steps = LevelSteps(edges=np.array([0.0, 40.0]), level=np.zeros(1, dtype=np.int64))
    table = evaluate(plain_etas(p), rows, law, steps, geometry, [(10.0, 40.0)],
                     options=EngineOptions(method="fast"))  # fmt: skip
    area = geometry.area_km2()
    found = realised_budget(table, area_km2=area)
    poisson = 3 * math.log(3 / (30.0 * area)) - 3
    assert found.targets == 3
    assert found.total == pytest.approx((table.ground() - poisson) / 3, rel=1e-12)
    assert found.time + found.space == pytest.approx(found.total, rel=1e-12)


def test_rank_among() -> None:
    assert rank_among(2.0, [1.0, 1.5]) == 0
    assert rank_among(1.2, [1.0, 1.5]) == 1


# --------------------------------------------------------------------------- the runs' plumbing
def test_the_side_of_a_square_gives_the_size() -> None:
    truth = judge.truth_of("N", 300)
    assert truth["targets"] == pytest.approx(300, rel=0.01)
    assert 0.8 < truth["kept"] < 1.0


def test_a_richer_law_keeps_the_mean() -> None:
    assert np.mean(check.SIGNS) == pytest.approx(1.0)


def test_units_are_distinct_and_have_their_own_streams() -> None:
    every = check.units()
    assert len(set(every)) == len(every)
    seen = {check.rng_of(u).integers(2**62) for u in every if u[0] != "route2"}
    assert len(seen) == sum(u[0] != "route2" for u in every)


def test_units_of_other_code_are_refused(tmp_path) -> None:
    unit = check.units()[0]
    check.path_of(tmp_path, unit).write_text('{"code": "other"}')
    with pytest.raises(RuntimeError, match="other code"):
        check.load(tmp_path, [unit])


def test_the_verdict_follows_the_plan() -> None:
    def said(met, useful, finds, small, *, decided=True, agree=True) -> str:
        a = {f"{p}-{k}": {"passed": agree} for p in ("A1", "A2") for k in "NC"}
        b = {"B2": {"met": met, "decided": decided}, "B1": {"passed": useful}}
        return judge.verdict(a, b, {"C3": {"passed": finds}, "C4": {"passed": small}})

    assert said(True, True, True, True).startswith("drop")
    assert said(False, False, True, True).startswith("drop")
    assert said(False, True, True, True) == "keep"
    assert "cannot" in said(False, True, None, True)
    assert said(False, True, True, True, decided=False).startswith("no verdict")
    assert said(False, True, True, True, agree=False).startswith("no verdict")


def test_a_branching_ratio_the_mesh_cannot_carry_is_refused() -> None:
    p, law = small_law(1.6)
    with pytest.raises(BranchingError):
        temporal_budget(p, law, background_per_day=0.1, window=(100.0, 200.0))


def test_a_summary_counts_what_is_missing() -> None:
    good = judge.summary([1.0] * 39 + [math.nan], 1.0)
    assert good["useful"]
    assert good["missing"] == 1
    assert not judge.summary([1.0] * 18 + [math.nan] * 2, 1.0)["useful"]
    assert not judge.summary([1.2] * 10, 1.0)["useful"]


def test_a_ratio_and_its_error() -> None:
    top, bottom = np.array([2.0, 4.0, 6.0]), np.array([1.0, 2.0, 3.0])
    assert judge.ratio_with_error(top, bottom) == pytest.approx((2.0, 0.0))


def test_the_repair_draws_only_catalogues_the_first_run_never_drew() -> None:
    first, second = set(check.units()), repair.fresh_units()
    assert not first & {u for u in second if u[0] != "route2"}
    assert all(u[3] >= repair.FRESH for u in second if u[0] in {"A1", "A2", "truth"})
    assert {("fit", *u[1:]) for u in second if u[0] == "again"} == set(repair.refits())

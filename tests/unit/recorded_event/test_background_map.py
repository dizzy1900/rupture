"""E2's background map (ADR-0092). SYNTHETIC catalogues only."""

from __future__ import annotations

import importlib
import json
import math
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from rupture.domain.recorded_events import CompletenessCurve
from rupture.pipelines import recorded_event_gradient_check as slopes_check
from rupture.pipelines import recorded_event_map_check as check
from rupture.scoring.recorded_event import background, fast, gradient, kernels, synthetic
from rupture.scoring.recorded_event.background import BackgroundMap, SmoothedBackground
from rupture.scoring.recorded_event.geometry import RegionGeometry, haversine_km
from rupture.scoring.recorded_event.model import (
    plain_etas,
    probit_detection,
    recorded_event_etas_i,
    soft_recorded_event_etas_i,
    strengthened_etas_i,
)
from rupture.scoring.recorded_event.score import evaluate, training_map
from rupture.scoring.recorded_event.synthetic import SyntheticCatalogue

from .conftest import ELEMENTWISE, SMALL, engine_at, round_by_position, small_setup

REPO = Path(__file__).resolve().parents[3]
BEFORE = "f3f587aa467c8a808bba43cf9ba4ba7252a759b7"
"""The last commit of the engine without a map."""
VALUES = ("log_rate", "log_temporal_rate", "exposure_by_level", "background_exposure_by_level")
SMALL_FAST = replace(SMALL, method="fast")


@pytest.fixture(scope="module")
def small() -> SyntheticCatalogue:
    return check.small_catalogue()


@pytest.fixture(scope="module")
def before(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    with engine_at(BEFORE, "engine_without_map", tmp_path_factory.mktemp("before")) as name:
        yield name


# ----------------------------------------------------------------- E0 and E1 are untouched
@pytest.mark.parametrize("method", ["exact", "fast"])
@pytest.mark.parametrize("make", [plain_etas, recorded_event_etas_i, soft_recorded_event_etas_i])
def test_scores_and_derivatives_have_the_bits_they_had_before_the_map(
    make, method: str, before: str, soft_catalogue: SyntheticCatalogue
) -> None:
    old = {n: importlib.import_module(f"{before}.{n}") for n in ("score", "gradient", "model")}
    old |= {n: importlib.import_module(f"{before}.{n}") for n in ("kernels", "geometry")}
    assert not (Path(old["score"].__file__).parent / "background.py").exists()
    cat, s = soft_catalogue, soft_catalogue.setup
    p = replace(s.parameters, rho=0.7)
    curve = CompletenessCurve(coefficients=s.curve, sigma=0.2)
    rows, law, steps = cat.as_recorded(), s.law, cat.steps()
    windows = slopes_check.windows_of(cat)
    then_model = getattr(old["model"], make.__name__)(
        old["kernels"].EtasParameters(**{n: getattr(p, n) for n in kernels.PACKAGE_KEYS})
    )
    then_region = old["geometry"].RegionGeometry(s.geometry.lon_lat_vertices)
    then_options = old["score"].EngineOptions(
        source_block=SMALL.source_block,
        target_block=SMALL.target_block,
        piece_block=SMALL.piece_block,
        method=method,
    )
    now = evaluate(
        make(p),
        *(rows, law, steps, s.geometry, windows),
        detection=probit_detection(curve),
        options=replace(SMALL, method=method),
    )
    then = old["score"].evaluate(
        then_model,
        *(rows, law, steps, then_region, windows),
        detection=old["model"].probit_detection(curve),
        options=then_options,
    )
    for name in VALUES:
        assert getattr(now, name).tobytes() == getattr(then, name).tobytes(), name

    if method == "exact" or make is soft_recorded_event_etas_i:
        return  # neither had derivatives
    eta = 1.0 if make is plain_etas else 0.7
    _, now_slopes = gradient.score_with_slopes(
        replace(make(p), weight_exponent=eta),
        *(rows, law, steps, s.geometry, windows),
        options=SMALL_FAST,
    )
    _, then_slopes = old["gradient"].score_with_slopes(
        replace(then_model, weight_exponent=eta),
        *(rows, law, steps, then_region, windows),
        options=then_options,
    )
    for name in ("log_rate", "exposure_by_level", "kernel_mass"):
        assert getattr(now_slopes, name).tobytes() == getattr(then_slopes, name).tobytes(), name


def test_the_generator_draws_what_it_drew_before(before: str) -> None:
    old = importlib.import_module(f"{before}.synthetic")
    setup = small_setup("hard")
    region = importlib.import_module(f"{before}.geometry").RegionGeometry(
        setup.geometry.lon_lat_vertices
    )
    now = synthetic.simulate_recorded_event_etas_i(
        np.random.default_rng(5), setup, weight_exponent=0.7
    )
    then = old.simulate_recorded_event_etas_i(
        np.random.default_rng(5), replace(setup, geometry=region), weight_exponent=0.7
    )
    for name in ("days", "lon", "lat", "bin_index", "level", "raw_curve"):
        assert getattr(now, name).tobytes() == getattr(then, name).tobytes(), name


# ----------------------------------------------------------------- the declared protocol
def test_the_declared_protocol() -> None:
    """ADR-0092 at ``61daa67``. Moving one of these after a run has to be visible."""
    assert check.INTEGRAL_TOLERANCE == 1e-6
    assert check.INTEGRAL_SIGMAS == (1.0, 5.0, 20.0, 100.0, 500.0, 3000.0)
    assert (check.BRUTE_TOLERANCE, check.FAST_TOLERANCE) == (1e-10, 1e-9)
    assert (check.FAST_SLOPE_TOLERANCE, check.LINEAR_TOLERANCE) == (1e-7, 1e-9)
    assert (check.SHARE_0, check.SIGMA_0) == (0.4, 20.0)
    assert check.MAP_EDGES == (
        ("w_b", 1e-4),
        ("w_b", 0.999),
        ("sigma", 1.0),
        ("sigma", 200.0),
        ("sigma", 2000.0),
    )
    assert (check.WIDE_SIGMAS, check.WIDE_FALL, check.WIDE_LIMIT) == ((1e4, 1e5, 1e6), 50.0, 1e-6)
    assert (check.INSTANTS, check.CUTOFF_TRIALS) == (200, 40)
    assert (check.CATALOGUES, check.STARTS) == (12, {"known": 3, "own": 2, "uniform": 2})
    assert (check.KNOWN_CUTOFF, check.KNOWN_END) == (800.0, 2800.0)
    assert (check.AUXILIARY_END, check.FIT_END, check.HELD_OUT_END) == (100.0, 2100.0, 2800.0)
    assert (check.TRUE_SHARE, check.TRUE_SIGMA) == (0.6, 15.0)
    assert (check.CENTRES, check.CENTRE_SPREAD) == (12, 10.0)
    assert (check.SHARE_BIAS, check.LOG_SIGMA_BIAS) == (0.1, 0.25)
    assert (check.SUCCESS_SHARE, check.BIAS_LIMIT, check.SAME_MAXIMUM) == (0.9, 4.0, 0.01)
    assert check.MAP_BOX[:10] == slopes_check.BOX
    assert check.MAP_BOX[10:] == ((-12.0, 12.0), (math.log(0.1), math.log(1e4)))
    assert (check.START_SHARE, check.START_SIGMA) == (0.5, 15.0)
    assert (check.PASS_SECONDS, check.SLOPES_RATIO, check.MEMORY_GB) == (120.0, 2.0, 8.0)
    assert check.MAP_DISPLACEMENT.tolist() == [1.0, 0.7]


# ----------------------------------------------------------------- the map itself
@pytest.mark.parametrize("radius", [None, 6378.1])
def test_the_gaussians_radial_mass_and_its_slope(radius: float | None) -> None:
    """Against quadrature of ``g(r) * Re * sin(r / Re)``, no series in ``r / Re``."""
    x, w = np.polynomial.legendre.leggauss(60)
    for sigma in (0.5, 20.0, 700.0, 1e6):
        for r in (1e-9, 0.3, 40.0, 2500.0, 6000.0):
            top = min(r, 12.0 * sigma)
            at = 0.5 * top * (x + 1.0)
            ring = at if radius is None else radius * np.sin(at / radius)

            def mass(s: float, at: Any = at, ring: Any = ring, top: float = top) -> float:
                return float(0.5 * top * np.sum(w * np.exp(-0.5 * (at / s) ** 2) * ring) / s**2)

            r2, variance = np.array([r * r]), np.array([sigma**2])
            found, slope = background.gaussian_mass(r2, variance, earth_radius_km=radius)
            assert found[0] == pytest.approx(mass(sigma), rel=1e-11, abs=1e-30)
            bent = (
                0.5 * top * np.sum(w * np.exp(-0.5 * (at / sigma) ** 2) * ring * (at / sigma) ** 2)
            )
            assert slope[0] == pytest.approx(bent / sigma**2 - 2.0 * found[0], rel=1e-9, abs=1e-12)


def test_the_map_integrates_to_one_with_events_at_the_edge() -> None:
    found = check.integral_check((5.0, 100.0, 3000.0))
    assert found["passed"], found
    assert found["events_within_5_km_of_the_edge"] >= 15
    assert found["largest_error"] < 1e-9


def test_a_map_without_the_edge_correction_would_not_pass() -> None:
    """The kernels put a good part of themselves outside: the check is not empty."""
    held = check.edge_map(np.random.default_rng([check.SEED, 1]))
    region = check.CHECK_REGION
    mass = background.map_masses(
        held.lon, held.lat, 20.0, region, nodes=12, max_edge=0.05, fast=True
    )[0]
    assert np.sum(held.weight * mass) / np.sum(held.weight) < 0.9
    assert mass.min() < 0.6


def test_values_brute_force_methods_and_limits() -> None:
    found = check.value_check()
    assert found["passed"], found
    inside, every = found["targets_in_the_map_and_all"]
    assert 20 < inside < every - 20


@pytest.mark.parametrize("sigma", [2.0, 15.0, 400.0])
def test_the_fast_sum_skips_nothing_that_counts(
    sigma: float, monkeypatch: pytest.MonkeyPatch
) -> None:
    rng = np.random.default_rng(3)
    lon, lat = rng.uniform(0.0, 4.0, 300), rng.uniform(1.0, 5.0, 300)
    lon[150:200], lat[150:200] = lon[:50] + 1e-4, lat[:50]
    weight, days = rng.random(300), np.arange(300.0)
    held = BackgroundMap(np.arange(300), days, lon, lat, weight, 300.0)
    region = RegionGeometry(((-0.1, 0.9), (4.1, 0.9), (4.1, 5.1), (-0.1, 5.1)))
    slow = check.relative_density(held, sigma, region, lon, lat, held.row)
    calls: list[int] = []
    real = background._exponents
    monkeypatch.setattr(background, "MAP_BLOCK", 16)
    monkeypatch.setattr(background, "_exponents", lambda *a: (calls.append(1), real(*a))[1])
    fast = check.relative_density(held, sigma, region, lon, lat, held.row, fast=True)
    assert np.max(np.abs(fast - slow) / np.maximum(slow, 1.0)) < 1e-11
    pairs_of_blocks = 19 * 20 // 2
    assert (len(calls) < pairs_of_blocks) == (sigma < 100.0)


# ----------------------------------------------------------------- the derivatives
def test_every_derivative_by_both_methods_and_wrong_ones(small: SyntheticCatalogue) -> None:
    found = check.difference_check(("base",))
    assert found["passed"], found
    assert set(found["points"]) == {"base, exact", "base, fast"}
    assert len(found["wrong_derivatives_refused"]) == 8


def test_the_exact_derivatives_of_e0_and_e1_agree_with_the_fast_ones(
    small: SyntheticCatalogue,
) -> None:
    given = check._given(small)
    for make in (plain_etas, recorded_event_etas_i):
        model = replace(make(check.BASE), weight_exponent=check.ETA)
        table, slow = gradient.score_with_slopes(model, *given, options=SMALL)
        assert table.log_rate.tobytes() == evaluate(model, *given, options=SMALL).log_rate.tobytes()
        _, fast = gradient.score_with_slopes(model, *given, options=SMALL_FAST)
        assert np.max(np.abs(slow.log_rate - fast.log_rate)) < 1e-10
        assert np.max(np.abs(slow.exposure_by_level - fast.exposure_by_level)) < 1e-8


@pytest.mark.parametrize("omega", [-0.85, 0.3, 0.95])
@pytest.mark.parametrize(("c", "tau"), [(100.0, 1.0), (1e-5, 1e6), (1.0, 1.0), (100.0, 1e8)])
def test_the_direct_quadrature_over_the_whole_box(omega: float, c: float, tau: float) -> None:
    """Against the closed form for ``h`` and the mixture for the rest."""
    p = check.BASE.replaced(omega=omega, log10_c=math.log10(c), log10_tau=math.log10(tau))
    a, b = np.array([0.0, 0.0, 0.5, 3.0, 900.0]), np.array([1e-4, 2000.0, 0.6, 40.0, 1000.0])
    found = gradient.omori_integrals(p, a, b)
    assert found[0] == pytest.approx(kernels.omori_mass(p, a, b), abs=1e-11)
    direct, mixed = gradient.normaliser_slopes(p), gradient.omori_slopes(p, fast.omori_modes(p))
    assert direct.ln_i_omega == pytest.approx(mixed.ln_i_omega, abs=1e-9)


def test_one_event_with_nearly_all_the_weight_costs_no_digits() -> None:
    lon, lat = np.array([1.0, 2.0, 2.2, 3.0]), np.array([2.0, 3.0, 3.1, 4.0])
    region = RegionGeometry(((0.0, 1.0), (4.0, 1.0), (4.0, 5.0), (0.0, 5.0)))
    weight = np.array([1.0, 1e-14, 2e-14, 1e-14])
    held = BackgroundMap(np.arange(4), np.arange(4.0), lon, lat, weight, 4.0)
    left = check.relative_density(held, 90.0, region, lon, lat, held.row)
    alone = check.relative_density(check.without(held, 0), 90.0, region, lon[:1], lat[:1])
    assert left[0] == pytest.approx(alone[0], rel=1e-13)


def test_the_map_moves_no_compensator(small: SyntheticCatalogue) -> None:
    e2 = check.e2_of(small, check.SMALL_CUTOFF)
    given = check._given(small)
    _, slopes = gradient.score_with_slopes(e2, *given, options=SMALL_FAST, in_sample=True)
    assert slopes.exposure_by_level.shape[-1] == 12
    assert not np.any(slopes.exposure_by_level[..., 10:])
    assert np.any(slopes.log_rate[:, 10:] != 0.0)


def test_the_transforms_undo_each_other(small: SyntheticCatalogue) -> None:
    e2 = check.e2_of(small, check.SMALL_CUTOFF)
    back = gradient.model_at(e2, check.base_x())
    assert back.background is not None
    assert back.background.share == pytest.approx(check.SHARE_0, rel=1e-14)
    assert back.background.sigma == pytest.approx(check.SIGMA_0, rel=1e-14)
    with pytest.raises(ValueError, match="12 entries"):
        gradient.model_at(e2, np.zeros(10))
    with pytest.raises(ValueError, match="no logit"):
        gradient.map_to_unconstrained(0.0, 1.0)


# ----------------------------------------------------------------- no look-ahead
@pytest.mark.parametrize("nudged", [False, True])
def test_no_later_row_moves_a_bit_and_a_leaky_map_is_found(
    nudged: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Also with numpy made to round by position, as for the score itself."""
    if nudged:
        for name in ELEMENTWISE:
            monkeypatch.setattr(np, name, round_by_position(getattr(np, name)))
        monkeypatch.setattr(kernels, "gammaincc", round_by_position(kernels.gammaincc))
        monkeypatch.setattr(background, "gammainc", round_by_position(background.gammainc))
    found = check.map_leakage(catalogues=1, instants=9, trials=6)
    assert found["passed"], found
    assert found["after_the_cutoff"]["compared_rates"] > 100
    assert found["leaky_map"]["rate"] > 0


def test_the_exact_derivatives_do_not_look_ahead_either(small: SyntheticCatalogue) -> None:
    """The same rows cut short after a target: every bit of what is before stays."""
    e2 = check.e2_of(small, check.SMALL_CUTOFF)
    rows, law, steps, region, _ = check._given(small)
    middle = 200.0
    window = [(check.SMALL_CUTOFF, middle)]
    whole = gradient.score_with_slopes(e2, rows, law, steps, region, window, options=SMALL)[1]
    keep = rows.days < middle
    fewer = replace(
        rows,
        **{n: getattr(rows, n)[keep] for n in ("days", "lon", "lat", "bin_index", "level")},
        raw_curve=rows.raw_curve[keep],
    )
    short = gradient.score_with_slopes(e2, fewer, law, steps, region, window, options=SMALL)[1]
    assert len(fewer) < len(rows)
    for name in ("log_rate", "exposure_by_level"):
        assert getattr(whole, name).tobytes() == getattr(short, name).tobytes(), name


# ----------------------------------------------------------------- the recipe and its refusals
def test_the_map_is_e1s_targets_weighted_by_their_background_probability(
    small: SyntheticCatalogue,
) -> None:
    rows, law, steps, region, _ = check._given(small)
    e1 = recorded_event_etas_i(check.BASE)
    window = (40.0, check.SMALL_CUTOFF)
    held = training_map(e1, rows, law, steps, region, window, options=SMALL)
    table = evaluate(e1, rows, law, steps, region, [window], options=SMALL)
    assert held.row.tolist() == table.target_row.tolist()
    assert held.weight == pytest.approx(check.BASE.mu / np.exp(table.log_rate), rel=1e-12)
    assert held.days.max() < held.cutoff_days == check.SMALL_CUTOFF
    assert np.all(rows.bin_index[held.row] >= rows.level[held.row])
    # A row at the cutoff's own instant is not a training row.
    at = float(held.days[-1])
    shorter = training_map(e1, rows, law, steps, region, (40.0, at), options=SMALL)
    assert shorter.row.tolist() == held.row[:-1].tolist()


def test_leaving_one_out_is_taking_it_away(small: SyntheticCatalogue) -> None:
    e2 = check.e2_of(small, check.SMALL_CUTOFF, share=1.0)
    assert e2.background is not None
    held, region = e2.background.map, small.setup.geometry
    here = held.lon, held.lat
    for quick in (False, True):
        left = check.relative_density(held, 20.0, region, *here, held.row, fast=quick)
        for place in (0, 7, len(held) - 1):
            removed = check.relative_density(
                check.without(held, place), 20.0, region, here[0][[place]], here[1][[place]]
            )
            assert left[place] == pytest.approx(removed[0], rel=1e-10)


def test_what_a_map_refuses(small: SyntheticCatalogue) -> None:
    good: dict[str, Any] = {
        "row": np.array([3, 5]),
        "days": np.array([1.0, 2.0]),
        "lon": np.ones(2),
        "lat": np.ones(2),
        "weight": np.array([0.5, 1.0]),
        "cutoff_days": 3.0,
    }
    held = BackgroundMap(**good)
    assert held.places_of(np.array([0, 3, 4, 5, 9])).tolist() == [-1, 0, -1, 1, -1]
    for changes, why in (
        ({"cutoff_days": 2.0}, "at or after its cutoff"),
        ({"cutoff_days": math.nan}, "at or after its cutoff"),
        ({"row": np.array([5, 3])}, "distinct"),
        ({"weight": np.array([0.5, 1.1])}, "probabilities"),
        ({"weight": np.array([0.5, 0.0])}, "leave one out"),
        ({"lon": np.array([1.0, math.nan])}, "finite"),
        ({"lon": np.ones(3)}, "equal length"),
    ):
        with pytest.raises(ValueError, match=why):
            BackgroundMap(**(good | changes))
    for share, sigma in ((-0.1, 1.0), (1.1, 1.0), (math.nan, 1.0), (0.5, 0.0), (0.5, math.inf)):
        with pytest.raises(ValueError, match="must"):
            SmoothedBackground(held, share, sigma)

    e2, given = check.e2_of(small, check.SMALL_CUTOFF), check._given(small)
    with pytest.raises(ValueError, match="a fit and no forecast"):
        evaluate(e2, *given, options=SMALL)
    with pytest.raises(ValueError, match="other rows"):
        evaluate(replace(e2, background=SmoothedBackground(held, 0.5, 1.0)), *given, in_sample=True)
    with pytest.raises(ValueError, match="uniform"):
        training_map(e2, *given[:4], (40.0, 150.0))
    with pytest.raises(ValueError, match="no smoothed background"):
        evaluate(e2, *given, mode="package-equivalence", package_area_km2=1.0, in_sample=True)
    # After the cutoff it is a forecast and needs no leave.
    later = [(check.SMALL_CUTOFF, 240.0)]
    assert evaluate(e2, *given[:4], later, options=SMALL).n_targets > 0


# ----------------------------------------------------------------- the generator and the fits
def test_places_follow_the_map_they_are_drawn_from() -> None:
    """The share within 25 km of each event, against the density's own integral there."""
    held = check.edge_map(np.random.default_rng([check.SEED, 1]), near=4, elsewhere=2)
    region, n = check.CHECK_REGION, 40_000
    where = (held.lon, held.lat, held.weight)
    x, y = synthetic.smoothed_places(
        np.random.default_rng(8), region, n, *where, sigma=20.0, share=0.7
    )
    assert x.size == y.size == n
    assert region.contains(x, y).all()
    lon, lat, area = check.cubature(region, 5.0)
    density = 0.3 + 0.7 * check.relative_density(held, 20.0, region, lon, lat)
    for a, b in zip(held.lon, held.lat, strict=True):
        expected = float(np.sum((density * area)[haversine_km(a, b, lon, lat) < 25.0]))
        expected /= region.area_km2()
        seen = float(np.mean(haversine_km(a, b, x, y) < 25.0))
        assert abs(seen - expected) < 4.0 * math.sqrt(expected / n) + 0.02 * expected


def test_a_process_continued_keeps_its_history_and_is_calibrated() -> None:
    expected, seen = 0.0, 0
    first_setup = replace(small_setup("hard"), end_days=200.0)
    setup = replace(small_setup("hard"), end_days=400.0)
    e1 = replace(recorded_event_etas_i(setup.parameters), weight_exponent=check.ETA)
    for index in range(12):
        rng = np.random.default_rng([92, index])
        first = synthetic.simulate_recorded_event_etas_i(rng, first_setup, weight_exponent=0.7)
        cat = synthetic.simulate_recorded_event_etas_i(
            rng, setup, weight_exponent=0.7, history=first
        )
        assert cat.days[: len(first)].tolist() == first.days.tolist()
        assert np.all(cat.days[len(first) :] >= 200.0)
        given = (cat.as_recorded(), setup.law, cat.steps(), setup.geometry)
        table = evaluate(e1, *given, [(200.0, 400.0)], options=SMALL_FAST)
        expected, seen = expected + float(table.compensator().sum()), seen + table.n_targets
    assert abs(expected - seen) < 4.0 * math.sqrt(expected)


def _fake(arm: str, index: int, error: float, **changes: Any) -> dict[str, Any]:
    wobble = np.random.default_rng(index).normal(0.0, 0.1, 12)
    truth = [0.0] * 11 + [2.0]
    x = (np.asarray(truth) + wobble + error).tolist()
    one = {"x": x, "score": 10.0, "failure": None, "evaluations": 20}
    fits = [dict(one) for _ in range(check.STARTS[arm])]
    fits[-1] |= changes
    return {
        "arm": arm,
        "index": index,
        "targets": 5,
        "map_events": 5,
        "truth": truth,
        "score_at_truth": 5.0,
        "fits": fits,
        "e1": {"x": [0.0] * 10, "score": 9.0, "failure": None},
        "held_out": {"targets": 3, "gain": 1.0, "gain_with_reset": 1.0},
        "oracle": {"w_b": 0.5, "ln_sigma": 2.0},
    }


@pytest.mark.parametrize(
    ("error", "changes", "passes"),
    [
        (0.0, {}, (True, True, True)),
        (0.4, {}, (False, False, True)),
        (0.0, {"score": 9.9}, (False, False, True)),
        (0.0, {"failure": "on the box: ['ln_sigma']"}, (False, False, True)),
        (0.0, {"failure": "not converged"}, (False, False, True)),
    ],
)
def test_the_marks_can_fail(
    error: float, changes: dict[str, Any], passes: tuple[bool, ...]
) -> None:
    pool = [_fake(arm, i, error, **changes) for arm in check.ARMS for i in range(12)]
    found = check.summarise(pool)
    assert tuple(found[arm]["passed"] for arm in check.ARMS) == passes
    on_box = "on the box" in str(changes)
    assert bool(found["uniform"]["failures"]) == (bool(changes) and not on_box)
    with pytest.raises(ValueError, match="once each"):
        check.summarise(pool[1:])
    worse = [c | {"e1": c["e1"] | {"score": 11.0}} for c in pool]
    assert check.summarise(worse)["uniform"]["passed"] is False


def test_a_failed_e1_fails_its_starts_and_a_missing_part_the_whole(tmp_path: Path) -> None:
    pool = [_fake(arm, i, 0.0) for arm in check.ARMS for i in range(12)]
    pool[12] |= {"fits": [], "e1": {"failure": "not converged"}}
    found = check.summarise(pool)["own"]
    assert (len(found["failures"]), found["passed"]) == (2, False)
    kept = [_fake(arm, i, 0.0) for arm in check.ARMS for i in range(12)]
    for lost, passes in ((1, True), (2, False)):  # 22 and 20 of 24 starts, against 90 %
        kept[11 + lost]["e1"]["failure"] = "not converged"
        found = check.summarise(kept)["own"]
        assert (len(found["failures"]), found["passed"]) == (2 * lost, passes)

    part = tmp_path / "integral.json"
    part.write_text('{"integral": {"passed": true}}')
    assert check.main(["--combine", str(part), "--out", str(tmp_path / "all.json")]) == 1
    one = {"dataset": "SCEDC_20", "fold": "training", "model": "E2", "method": "fast"}
    one |= {"peak_memory_gb": 1.0}
    plain, slopes = one | {"gradients": False}, one | {"gradients": True}

    def judged(a: float, b: float) -> bool:
        pair = [plain | {"processor_seconds": a}, slopes | {"processor_seconds": b}]
        return bool(check.judge_cost(pair)["passed"])

    assert judged(60.0, 100.0)
    assert not judged(121.0, 130.0)
    assert not judged(50.0, 101.0)
    assert check.judge_cost([plain | {"processor_seconds": 1.0}])["passed"] is False


def test_a_strengthened_model_keeps_e1s_sources() -> None:
    held = check.edge_map(np.random.default_rng(1), near=2, elsewhere=2)
    e2 = strengthened_etas_i(check.BASE, SmoothedBackground(held, 0.2, 5.0), eta=0.7)
    e1 = replace(recorded_event_etas_i(check.BASE), weight_exponent=0.7, name="E2")
    assert replace(e2, background=None) == e1


# ----------------------------------------------------------------- the evidence
def test_the_evidence_is_complete_recounted_and_synthetic_but_for_its_timings() -> None:
    path = REPO / "docs/evidence/recorded_event_background_map.json"
    whole = json.loads(path.read_text())
    assert whole["complete"] == {"missing": [], "passed": True}
    for part in (*check.PARTS, "recovery"):
        assert whole[part]["label"] == "SYNTHETIC"
        assert whole[part]["passed"] is True, part
    assert whole["cost"] == check.judge_cost(whole["timings"])
    assert whole["cost"]["passed"] is True
    recounted = json.loads(json.dumps(check.summarise(whole["fits"])))
    for arm in check.ARMS:
        assert recounted[arm]["failures"] == whole["recovery"][arm]["failures"]
        assert recounted[arm]["passed"] == whole["recovery"][arm]["passed"]
    assert all(t["read_before"] <= "1998-01-01T00:00:00+00:00" for t in whole["timings"])
    for timing in whole["timings"]:
        assert not [k for k in timing if "log" in k or "score" in k or "slope" in k or "nats" in k]

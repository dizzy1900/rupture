"""The Omori integral where omega is near zero (ADR-0098). SYNTHETIC catalogues only."""

from __future__ import annotations

import importlib
import itertools
import math
import warnings
from collections.abc import Iterator
from dataclasses import replace
from typing import Any

import numpy as np
import pytest

from rupture.adapters.forecasting import etas_expected
from rupture.pipelines import recorded_event_gradient_check as slopes_check
from rupture.pipelines import recorded_event_small_omega_check as check
from rupture.scoring.recorded_event import fast, gradient, kernels, model, score, synthetic
from rupture.scoring.recorded_event.synthetic import SyntheticCatalogue

from .conftest import SMALL, engine_at, small_setup

BEFORE = "0a039fbf3cf2f8028aa17ea867f00dfb55f72a87"
"""``main`` before the repair."""
KEPT = [w for w in check.OMEGAS if not 0.0 < w < check.SWITCH]
NOW = {"kernels": kernels, "gradient": gradient, "fast": fast}


@pytest.fixture(scope="module")
def before(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    with engine_at(BEFORE, "engine_before_0098", tmp_path_factory.mktemp("before")) as name:
        yield name


def vars_of(p: kernels.EtasParameters) -> dict[str, float]:
    return {name: getattr(p, name) for name in kernels.PACKAGE_KEYS}


def kernel_values(engine: dict[str, Any], omega: float, c: float, tau: float) -> dict[str, Any]:
    p = engine["kernels"].EtasParameters(
        -5.7, -3.0, 2.0, math.log10(c), omega, math.log10(tau), -1.0, 1.0, 1.0
    )
    a = np.repeat(check.STARTS_AT, len(check.LENGTHS))
    b = a + np.tile(check.LENGTHS, len(check.STARTS_AT)) * (a + c)
    direct = engine["gradient"].normaliser_slopes(p)
    return {
        "gamma": engine["kernels"].upper_gamma(-omega, (np.array(check.DELAYS) + c) / tau),
        "normaliser": np.array(engine["kernels"].omori_normaliser(p)),
        "cdf": engine["kernels"].omori_cdf(p, check.DELAYS),
        "mass": engine["kernels"].omori_mass(p, a, b),
        "slopes": np.array([direct.ln_i_c, direct.ln_i_omega, direct.ln_i_tau]),
    }


@pytest.mark.parametrize("omega", KEPT)
def test_outside_the_region_the_kernels_keep_every_bit(omega: float, before: str) -> None:
    then = {n: importlib.import_module(f"{before}.{n}") for n in NOW}
    assert not hasattr(then["kernels"], "EXTRAPOLATE_BELOW")
    for c, tau in itertools.product(check.CS, check.TAUS):
        x = (np.array(check.DELAYS) + c) / tau
        if -1e-100 < omega < 0.0:
            # The one exception declared: here the old product had lost digits, or everything.
            kept = kernels.gammaincc(-omega, x) >= np.finfo(np.float64).tiny
            now, old = (e.upper_gamma(-omega, x) for e in (kernels, then["kernels"]))
            assert now[kept].tobytes() == old[kept].tobytes()
            if kept[0]:  # the first delay is 0: this is the normaliser's own argument
                p = kernels.EtasParameters(
                    -5.7, -3.0, 2.0, math.log10(c), omega, math.log10(tau), -1.0, 1.0, 1.0
                )
                old_p = then["kernels"].EtasParameters(**vars_of(p))
                assert kernels.omori_normaliser(p) == then["kernels"].omori_normaliser(old_p)
            continue
        now, old = (kernel_values(engine, omega, c, tau) for engine in (NOW, then))
        for name, value in now.items():
            assert value.tobytes() == old[name].tobytes(), (name, c, tau)


def test_inside_the_region_the_old_engine_was_wrong(before: str) -> None:
    """The bits differ where they should, so the comparison above can see a difference."""
    then = importlib.import_module(f"{before}.kernels")
    for omega, off in ((1e-16, 1e-2), (1e-9, 1e-9)):
        old = float(then.upper_gamma(-omega, 1e-8))
        assert abs(old / float(kernels.upper_gamma(-omega, 1e-8)) - 1.0) > off


@pytest.mark.parametrize("omega", [-0.3, 0.0, check.SWITCH, 0.1])
@pytest.mark.parametrize("make", ["plain_etas", "recorded_event_etas_i"])
@pytest.mark.parametrize("method", ["exact", "fast"])
def test_scores_and_derivatives_keep_every_bit(
    omega: float, make: str, method: str, before: str, hard_catalogue: SyntheticCatalogue
) -> None:
    then = {n: importlib.import_module(f"{before}.{n}") for n in ("score", "gradient", "model")}
    then |= {n: importlib.import_module(f"{before}.{n}") for n in ("kernels", "geometry")}
    s = hard_catalogue.setup
    values = vars_of(s.parameters) | {"omega": omega}
    windows = slopes_check.windows_of(hard_catalogue)
    rows, law, steps = hard_catalogue.as_recorded(), s.law, hard_catalogue.steps()
    blocks = {n: getattr(SMALL, n) for n in ("source_block", "target_block", "piece_block")}
    table, slopes = gradient.score_with_slopes(
        getattr(model, make)(kernels.EtasParameters(**values)),
        *(rows, law, steps, s.geometry, windows),
        options=score.EngineOptions(**blocks, method=method),
    )
    old_table, old_slopes = then["gradient"].score_with_slopes(
        getattr(then["model"], make)(then["kernels"].EtasParameters(**values)),
        *(rows, law, steps),
        then["geometry"].RegionGeometry(s.geometry.lon_lat_vertices),
        windows,
        options=then["score"].EngineOptions(**blocks, method=method),
    )
    for name in ("log_rate", "log_temporal_rate", "exposure_by_level"):
        assert getattr(table, name).tobytes() == getattr(old_table, name).tobytes(), name
    for name in ("log_rate", "exposure_by_level", "kernel_mass"):
        assert getattr(slopes, name).tobytes() == getattr(old_slopes, name).tobytes(), name


@pytest.mark.parametrize("omega", [-0.3, 0.0, check.SWITCH, 0.1])
def test_the_generator_keeps_every_bit(omega: float, before: str) -> None:
    old = importlib.import_module(f"{before}.synthetic")
    setup = small_setup("hard")
    setup = replace(setup, parameters=setup.parameters.replaced(omega=omega))
    now, then = (e.simulate(np.random.default_rng(5), setup) for e in (synthetic, old))
    for name in ("days", "lon", "lat", "bin_index", "level", "raw_curve"):
        assert getattr(now, name).tobytes() == getattr(then, name).tobytes(), name


def test_values_against_the_reference() -> None:
    """A part of the declared grid; the whole of it is in the evidence file."""
    omegas = (-1e-300, 0.0, 1e-300, 1e-16, 1e-9, 3e-5, check.JUST_BELOW, check.SWITCH)
    found = check.value_check(omegas, cs=(1e-8, 1e-2, 100.0), taus=(1.0, 1e3, 1e8))
    assert found["passed"], found
    names = {"switch", "zero from below", "zero from above"}
    assert set(found["jumps"]) == names | {f"{name} (c <= tau)" for name in names}


@pytest.mark.parametrize("omega", [5e-324, 1e-310, 1e-308])
def test_subnormal_omega(omega: float) -> None:
    x = np.array([1e-16, 1.0, 100.0])
    warnings.simplefilter("error")  # pytest puts the filters back
    for shape in (-omega, omega):
        np.testing.assert_allclose(kernels.upper_gamma(shape, x), kernels.exp1(x), rtol=1e-12)


def test_the_marks_are_the_declared_ones() -> None:
    """ADR-0098 at ``7359673``. Moving one of these after a run has to be visible."""
    assert (check.SWITCH, kernels.EXTRAPOLATE_BELOW) == (1e-4, 1e-4)
    assert check.MARKS == {
        "normaliser": (1e-11, 1e-9, 1e-7),
        "cdf": (1e-11, 1e-9, 1e-7),
        "mass": (1e-9, 1e-7, None),
        "slopes_direct": (1e-9, None, None),
        "slope_mixture": (1e-7, 1e-7, 1e-7),
    }
    powers = [float(f"1e{k}") for k in range(-15, -4)]
    sizes = [1e-300, 1e-200, 1e-100, 1e-50, 1e-30, 1e-20, 1e-18, 1e-17, 3e-17, 1e-16, 3e-16]
    sizes += [*powers, 3e-5, 9.9e-5, math.nextafter(1e-4, 0.0), 1e-4, 1.01e-4, 3e-4]
    sizes += [1e-3, 1e-2, 0.1, 0.5, 0.89]
    assert sorted(check.OMEGAS) == sorted([0.0, 0.98, *sizes, *(-w for w in sizes)])
    assert check.CS == (1e-8, 1e-5, 1e-3, 1e-2, 0.1, 1.0, 10.0, 100.0)
    assert check.TAUS == (1.0, 10.0, 100.0, 1e3, 1e4, 1e6, 1e8)
    assert (0.0, *(float(f"1e{k}") for k in range(-6, 6))) == check.DELAYS
    assert check.STARTS_AT == (0.0, 1e-3, 1.0, 100.0, 1e4)
    assert tuple(float(f"1e{k}") for k in range(-9, 5)) == check.LENGTHS
    assert check.FARTHEST == 100.0
    assert check.SCORE_OMEGAS == (-3e-5, -1e-12, 0.0, 1e-16, 1e-12, 1e-9, 3e-5, 1e-4)
    assert (check.FIT_CATALOGUES, check.FIT_OMEGAS) == (4, (-0.3, 0.3, 1e-16, 1e-10))
    assert (check.LINE, check.LINE_VALUE, check.LINE_SLOPE) == (1e-3, 1e-9, 1e-5)


@pytest.mark.parametrize("omega", [1e-300, 1e-19, 1e-16, 1e-14, 1e-12, 1e-9, 1e-6, 9.9e-5])
def test_the_calculated_counts_agree_with_the_engine(omega: float) -> None:
    x = np.geomspace(1e-16, 100.0, 60)
    mine, theirs = etas_expected._upper_gamma(-omega, x), kernels.upper_gamma(-omega, x)
    np.testing.assert_allclose(mine, theirs, rtol=1e-12)


@pytest.mark.parametrize("omega", [0.0, 1e-4, 2.5e-4, 0.012, 0.1, 0.6])
def test_the_calculated_counts_keep_their_bits_elsewhere(omega: float) -> None:
    """The recurrence as it stood at :data:`BEFORE`, written out."""
    x = np.geomspace(1e-16, 100.0, 200)
    if omega == 0.0:
        old = etas_expected.exp1(x)
    else:
        lead = math.exp(float(etas_expected.gammaln(1.0 - omega)))
        above = etas_expected.gammaincc(1.0 - omega, x) * lead
        old = (above - np.power(x, -omega) * np.exp(-x)) / -omega
    assert etas_expected._upper_gamma(-omega, x).tobytes() == old.tobytes()

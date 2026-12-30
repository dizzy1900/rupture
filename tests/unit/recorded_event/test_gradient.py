"""The score's derivatives (ADR-0091). SYNTHETIC catalogues only."""

from __future__ import annotations

import importlib
import importlib.util
import json
import math
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pytest

from rupture.domain.recorded_events import CompletenessCurve
from rupture.pipelines import recorded_event_checks as checks
from rupture.pipelines import recorded_event_gradient_check as check
from rupture.scoring.recorded_event import fast, gradient, kernels
from rupture.scoring.recorded_event.model import (
    plain_etas,
    probit_detection,
    recorded_event_etas_i,
    soft_recorded_event_etas_i,
)
from rupture.scoring.recorded_event.score import evaluate
from rupture.scoring.recorded_event.synthetic import (
    TRUE_PARAMETERS,
    SyntheticCatalogue,
    simulate_recorded_event_etas_i,
)

from .conftest import ELEMENTWISE, SMALL, round_by_position, small_setup
from .test_leakage_and_guards import _leakage_counts

REPO = Path(__file__).resolve().parents[3]
SMALL_FAST = replace(SMALL, method="fast")
BEFORE = "6a77ae0be0a6ff08556645f6d5242440c7accf44"
"""The last commit of the fast pass without derivatives."""
VALUES = ("log_rate", "log_temporal_rate", "exposure_by_level", "background_exposure_by_level")


@pytest.fixture(scope="module")
def small() -> SyntheticCatalogue:
    return check.small_catalogue()


def _given(cat: SyntheticCatalogue) -> tuple[Any, ...]:
    s = cat.setup
    return cat.as_recorded(), s.law, cat.steps(), s.geometry, check.windows_of(cat)


# ----------------------------------------------------------------- the scores are untouched
@pytest.fixture(scope="module")
def before(tmp_path_factory: pytest.TempPathFactory) -> ModuleType:
    """``score`` as it stood at :data:`BEFORE`, read from git and imported under another name."""
    root = tmp_path_factory.mktemp("before")
    package = root / "engine_before"
    package.mkdir()
    engine = "src/rupture/scoring/recorded_event"
    files = {f"{engine}/{n}.py": n for n in ("fast", "geometry", "kernels", "model", "score")}
    files["src/rupture/domain/fixed_blocks.py"] = "fixed_blocks"
    (package / "__init__.py").write_text("")
    for path, name in files.items():
        shown = subprocess.run(
            ["git", "show", f"{BEFORE}:{path}"],
            cwd=REPO,
            capture_output=True,
            text=True,
            check=False,
        )
        assert shown.returncode == 0, f"needs the full history (as validate-prereg does): {shown}"
        text = shown.stdout.replace("rupture.scoring.recorded_event", "engine_before")
        text = text.replace("rupture.domain.fixed_blocks", "engine_before.fixed_blocks")
        text = text.replace("from rupture.domain import fixed_blocks", "from . import fixed_blocks")
        (package / f"{name}.py").write_text(text)
    sys.path.insert(0, str(root))
    try:
        yield importlib.import_module("engine_before.score")
    finally:
        sys.path.remove(str(root))
        for name in [n for n in sys.modules if n.startswith("engine_before")]:
            del sys.modules[name]


@pytest.mark.parametrize("method", ["exact", "fast"])
@pytest.mark.parametrize("make", [plain_etas, recorded_event_etas_i, soft_recorded_event_etas_i])
def test_both_scores_have_the_bits_they_had_before_the_derivatives(
    make, method: str, before: ModuleType, soft_catalogue: SyntheticCatalogue
) -> None:
    cat, s = soft_catalogue, soft_catalogue.setup
    old_kernels = sys.modules["engine_before.kernels"]
    old_model = sys.modules["engine_before.model"]
    old_geometry = sys.modules["engine_before.geometry"]
    assert old_kernels is not kernels
    assert not hasattr(old_kernels, "radial_mass_slopes")
    p = replace(s.parameters, rho=0.7)
    law, steps, windows = s.law, cat.steps(), check.windows_of(cat)
    curve = CompletenessCurve(coefficients=s.curve, sigma=0.2)
    now = evaluate(
        make(p),
        cat.as_recorded(),
        law,
        steps,
        s.geometry,
        windows,
        detection=probit_detection(curve),
        options=replace(SMALL, method=method),
    )
    then = before.evaluate(
        getattr(old_model, make.__name__)(old_kernels.EtasParameters(**_fields(p))),
        cat.as_recorded(),
        law,
        steps,
        old_geometry.RegionGeometry(s.geometry.lon_lat_vertices),
        windows,
        detection=old_model.probit_detection(curve),
        options=before.EngineOptions(
            source_block=SMALL.source_block,
            target_block=SMALL.target_block,
            piece_block=SMALL.piece_block,
            method=method,
        ),
    )
    for name in VALUES:
        assert getattr(now, name).tobytes() == getattr(then, name).tobytes(), name


def _fields(p: kernels.EtasParameters) -> dict[str, float]:
    return {name: getattr(p, name) for name in kernels.PACKAGE_KEYS}


@pytest.mark.parametrize("make", [plain_etas, recorded_event_etas_i])
def test_a_pass_with_derivatives_returns_the_fast_passs_own_table(
    make, hard_catalogue: SyntheticCatalogue
) -> None:
    given = _given(hard_catalogue)
    model = replace(make(check.BASE), weight_exponent=0.7)
    table, _ = gradient.score_with_slopes(model, *given, options=SMALL_FAST)
    plain = evaluate(model, *given, options=SMALL_FAST)
    for name in (*VALUES, "target_row", "log_mark"):
        assert getattr(table, name).tobytes() == getattr(plain, name).tobytes(), name


# ----------------------------------------------------------------- against differences
def test_the_declared_protocol() -> None:
    """ADR-0091 at ``dbd513f``. Moving one of these after a run has to be visible."""
    assert (check.STEPS, check.TOLERANCE) == ((1e-2, 1e-3, 1e-4, 1e-5), 1e-6)
    assert (check.FALL, check.ALREADY_SMALL, check.WRONG_BY) == (30.0, 1e-8, 1.001)
    assert (check.CATALOGUES, check.STARTS, check.END_DAYS) == (12, 3, 2100.0)
    assert (check.MAX_EVALUATIONS, check.SAME_MAXIMUM) == (300, 0.01)
    assert (check.SUCCESS_SHARE, check.BIAS_LIMIT, check.ETA) == (0.9, 4.0, 0.7)
    assert check.DISPLACEMENT.tolist() == [1.0, 0.7, 0.5, 1.5, 0.5, 1.0, 1.0, 0.5, 0.5, 0.5]
    edges: dict[str, list[float]] = {}
    for name, value in check.EDGES:
        edges.setdefault(name, []).append(value)
    assert edges == {
        "omega": [-0.85, 0.0, 0.95],
        "c": [1e-5, 1.0],
        "tau": [10.0, 1e6],
        "d": [1e-3, 100.0],
        "rho": [0.1, 1.0, 2.5],
        "gamma": [0.0, 2.0],
        "alpha": [0.0, 1.2 * math.log(10.0)],
        "eta": [0.0, 1.5],
    }
    box = dict(zip(gradient.SLOPES, check.BOX, strict=True))
    assert [box[k] for k in ("alpha", "omega", "gamma", "eta")] == [
        (-3.0, 8.0),
        (-12.0, 12.0),
        (-3.0, 5.0),
        (-3.0, 4.0),
    ]
    for name, low, high in (
        ("ln_mu", 1e-12, 1e3),
        ("ln_kappa0", 1e-12, 1e3),
        ("ln_c", 1e-8, 1e2),
        ("ln_tau", 1.0, 1e8),
        ("ln_d", 1e-6, 1e4),
        ("ln_rho", 0.02, 20.0),
    ):
        assert box[name] == (math.log(low), math.log(high))
    assert gradient.OMEGA_RANGE == (-0.9, 0.99)


@pytest.mark.parametrize("make", [plain_etas, recorded_event_etas_i])
def test_every_derivative_matches_differences_of_the_exact_pass(
    make, small: SyntheticCatalogue
) -> None:
    found = check.check_point(
        make(check.BASE), gradient.to_unconstrained(check.BASE, check.ETA), small
    )
    assert found["passed"], found
    assert found["largest_best_step_error"]["log_rate"] < 1e-8


@pytest.mark.parametrize(("name", "value"), [("omega", 0.95), ("rho", 1.0), ("c", 1e-5)])
def test_derivatives_at_edges(name: str, value: float, small: SyntheticCatalogue) -> None:
    """Three of the edges; the committed evidence has all eighteen."""
    found = check.check_point(
        recorded_event_etas_i(check.BASE), check.edge_point(name, value), small
    )
    assert found["passed"], found


def test_wrong_derivatives_are_refused(small: SyntheticCatalogue) -> None:
    refused = check.wrong_derivatives(recorded_event_etas_i(check.BASE), small)
    assert len(refused) == 11
    assert all(refused.values()), refused


def test_the_rule_refuses_not_a_number_and_an_error_that_does_not_fall() -> None:
    good = {t: [1e-6, 1e-8, 1e-10, 1e-10] for t in check.TERMS}
    assert check.judge(good)
    assert not check.judge(good | {"log_rate": [math.nan, 1e-8, 1e-10, 1e-10]})
    assert not check.judge(good | {"total": [1e-7, 1e-7, 1e-7, 1e-7]})
    assert not check.judge(good | {"compensator": [1e-3, 1e-4, 1e-5, 2e-6]})


def test_the_rows_at_raised_completeness_carry_a_slope(small: SyntheticCatalogue) -> None:
    given = _given(small)
    model = replace(recorded_event_etas_i(check.BASE), weight_exponent=check.ETA)
    table, slopes = gradient.score_with_slopes(model, *given, options=SMALL_FAST)
    assert int(np.sum(table.target_level > 0)) >= 5
    assert np.any(slopes.log_rate[:, gradient.ETA] != 0.0)
    assert np.any(slopes.exposure_by_level[:, 1:, gradient.ETA] != 0.0)
    # Scaling kappa0 and mu together scales the whole score's rate.
    both = slopes.exposure_by_level[..., gradient.MU] + slopes.exposure_by_level[..., 1]
    assert both == pytest.approx(table.exposure_by_level, rel=1e-12, abs=1e-15)
    assert slopes.log_rate[:, 0] + slopes.log_rate[:, 1] == pytest.approx(1.0, rel=1e-12)


@pytest.mark.parametrize("radius", [None, 6378.1])
@pytest.mark.parametrize("rho", [0.1, 0.98, 1.0, 2.5])
def test_the_radial_masss_slopes_and_its_own_bits(radius: float | None, rho: float) -> None:
    r2, delta = (a.ravel() for a in np.meshgrid(np.geomspace(1e-6, 4e6, 40), [1e-3, 1.0, 500.0]))
    mass, in_delta, in_rho = kernels.radial_mass_slopes(r2, delta, rho, earth_radius_km=radius)

    def value(shift: float, more: float) -> np.ndarray:
        return kernels.radial_mass(r2, delta * math.exp(shift), rho + more, earth_radius_km=radius)

    assert mass.tobytes() == value(0.0, 0.0).tobytes()
    h = 1e-5
    assert (value(h, 0.0) - value(-h, 0.0)) / (2 * h) == pytest.approx(in_delta, abs=1e-9)
    h = 1e-6  # the third derivative in rho goes as ln(1 + r**2 / delta) cubed, up to 1e4
    assert (value(0.0, h) - value(0.0, -h)) / (2 * h) == pytest.approx(in_rho, abs=1e-8)


@pytest.mark.parametrize("omega", [-0.85, -0.05, 0.0, 0.4, 0.95])
@pytest.mark.parametrize(("log10_c", "log10_tau"), [(-5.0, 6.0), (-2.5, 3.6), (0.0, 1.0)])
def test_the_normalisers_slopes(omega: float, log10_c: float, log10_tau: float) -> None:
    p = replace(TRUE_PARAMETERS, omega=omega, log10_c=log10_c, log10_tau=log10_tau)
    slopes = gradient.omori_slopes(p, fast.omori_modes(p))
    h, ln10 = 1e-4, math.log(10.0)

    def moved(name: str, by: float) -> float:
        up, down = (p.replaced(**{name: getattr(p, name) + s * by}) for s in (1, -1))
        return math.log(kernels.omori_normaliser(up) / kernels.omori_normaliser(down)) / (2 * h)

    assert slopes.ln_i_omega == pytest.approx(moved("omega", h), rel=1e-6, abs=1e-7)
    assert slopes.ln_i_c == pytest.approx(moved("log10_c", h / ln10), rel=1e-6, abs=1e-7)
    assert slopes.ln_i_tau == pytest.approx(moved("log10_tau", h / ln10), rel=1e-6, abs=1e-7)


# ----------------------------------------------------------------- transforms and refusals
def test_the_transforms_undo_each_other() -> None:
    for eta in (0.0, 0.7):
        x = gradient.to_unconstrained(check.BASE, eta)
        p, back = gradient.from_unconstrained(x)
        assert back == eta
        for name in kernels.PACKAGE_KEYS:
            assert getattr(p, name) == pytest.approx(getattr(check.BASE, name), abs=1e-12)
    law = small_setup().law
    first = kernels.kappa(check.BASE, 0, law.delta_m)
    height = 0.5 * law.delta_m * check.BASE.alpha
    assert math.exp(gradient.log_kappa0(check.BASE) + height) == pytest.approx(float(first))
    with pytest.raises(ValueError, match="range of a fit"):
        gradient.to_unconstrained(check.BASE.replaced(omega=-0.95))
    with pytest.raises(ValueError, match="entries"):
        gradient.from_unconstrained(np.zeros(9))


def test_omega_next_to_zero_is_zero() -> None:
    """The normaliser's recurrence loses its digits there; the mixture's slopes notice."""
    p, _ = gradient.from_unconstrained(check.edge_point("omega", 0.0))
    assert p.omega == 0.0
    gradient.omori_slopes(p, fast.omori_modes(p))
    near = p.replaced(omega=2e-16)
    with pytest.raises(fast.ModeError, match="derivatives are off"):
        gradient.omori_slopes(near, fast.omori_modes(near))


def test_what_is_not_covered_is_refused(small: SyntheticCatalogue) -> None:
    given = _given(small)
    e1 = recorded_event_etas_i(check.BASE)
    for model, options, why in (
        (soft_recorded_event_etas_i(check.BASE), SMALL_FAST, "detection weights"),
        (replace(e1, weight_clip=5.0), SMALL_FAST, "clipped"),
        (e1, SMALL, "fast method only"),
    ):
        with pytest.raises(ValueError, match=why):
            gradient.score_with_slopes(model, *given, options=options)


def test_a_mixture_whose_slopes_are_wrong_is_refused() -> None:
    modes = fast.omori_modes(TRUE_PARAMETERS)
    with pytest.raises(fast.ModeError, match="derivatives are off"):
        gradient.omori_slopes(TRUE_PARAMETERS, replace(modes, log_s=modes.log_s + 1e-5))


# ----------------------------------------------------------------- no look-ahead
@pytest.mark.parametrize("nudged", [False, True])
def test_rows_at_or_after_t_move_no_bit_of_a_derivative_before_t(
    nudged: bool, soft_catalogue: SyntheticCatalogue, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Also with numpy made to round by position, as for the score itself."""
    if nudged:
        for name in ELEMENTWISE:
            monkeypatch.setattr(np, name, round_by_position(getattr(np, name)))
        monkeypatch.setattr(kernels, "gammaincc", round_by_position(kernels.gammaincc))
    counts = _leakage_counts(soft_catalogue, 12, "fast", slopes=True)
    assert counts["compared_rates"] > 500
    for key in ("rate", "compensator", "rate_slopes", "compensator_slopes", "kernel_mass_slopes"):
        assert counts[key] == 0, f"{key}: {counts}"


def test_the_leakage_command_compares_derivatives() -> None:
    small = replace(checks.SMALL_BLOCKS, method="fast")
    found = checks.leakage_check(catalogues=1, instants=2, options=small, slopes=True)
    assert found["passed"] is True
    assert found["models"] == ["E0", "E1"]
    assert found["rate_slopes"] == found["kernel_mass_slopes"] == 0


def test_derivatives_that_are_not_a_number_pass_neither_check(
    small: SyntheticCatalogue, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = checks.score_with_slopes

    def broken(*args: Any, **kwargs: Any) -> Any:
        table, slopes = real(*args, **kwargs)
        return table, replace(slopes, log_rate=slopes.log_rate * math.nan)

    monkeypatch.setattr(checks, "score_with_slopes", broken)
    options = replace(checks.SMALL_BLOCKS, method="fast")
    found = checks.leakage_check(catalogues=1, instants=2, options=options, slopes=True)
    assert found["passed"] is False

    good = {"ln_delta": [1e-7] * 4, "rho": [math.nan, 1e-9, 1e-9, 1e-9]}
    monkeypatch.setattr(check, "mass_errors", lambda *_: good)
    monkeypatch.setattr(check, "SLOPES", ("ln_mu",))
    point = check.check_point(plain_etas(check.BASE), gradient.to_unconstrained(check.BASE), small)
    assert point["passed"] is False
    good["rho"][0] = 1e-9
    again = check.check_point(plain_etas(check.BASE), gradient.to_unconstrained(check.BASE), small)
    assert again["passed"] is True


def test_the_look_ahead_check_sees_a_slope_that_looks_ahead(
    soft_catalogue: SyntheticCatalogue, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = checks.score_with_slopes

    def leaky(*args: Any, **kwargs: Any) -> Any:
        table, slopes = real(*args, **kwargs)
        return table, replace(slopes, log_rate=slopes.log_rate * (1.0 + 1e-15 * len(args[1])))

    monkeypatch.setattr(checks, "score_with_slopes", leaky)
    assert _leakage_counts(soft_catalogue, 5, "fast", slopes=True)["rate_slopes"] > 0


# ----------------------------------------------------------------- fits
def test_e1s_own_process_is_calibrated_under_e1() -> None:
    """Summed over catalogues, the expected number of targets is the number there are."""
    setup = replace(small_setup("hard"), end_days=400.0)
    expected, seen, raised = 0.0, 0, 0
    for index in range(12):
        cat = simulate_recorded_event_etas_i(
            np.random.default_rng([91, index]), setup, weight_exponent=check.ETA
        )
        model = replace(recorded_event_etas_i(setup.parameters), weight_exponent=check.ETA)
        table = evaluate(
            model,
            cat.as_recorded(),
            setup.law,
            cat.steps(),
            setup.geometry,
            [setup.window],
            options=SMALL_FAST,
        )
        expected += float(table.compensator().sum())
        seen += table.n_targets
        raised += int(np.sum(table.target_level > 0))
    assert raised > 50
    assert abs(expected - seen) < 4.0 * math.sqrt(expected)


def test_e1s_own_process_may_record_nothing() -> None:
    quiet = small_setup("hard")
    quiet = replace(quiet, parameters=quiet.parameters.replaced(log10_mu=-15.0))
    assert len(simulate_recorded_event_etas_i(np.random.default_rng(1), quiet)) == 0


def test_a_fit_climbs_and_a_real_catalogue_is_refused(small: SyntheticCatalogue) -> None:
    truth = gradient.to_unconstrained(small.setup.parameters)
    model, start = plain_etas(small.setup.parameters), truth.copy()
    start[[gradient.MU, gradient.KAPPA0]] += [0.8, -0.5]
    s = small.setup
    given = (model, small.as_recorded(), s.law, small.steps(), s.geometry, [s.window])
    found = check.fit(model, start, small, [gradient.MU, gradient.KAPPA0])
    assert found["failure"] is None
    assert found["x"][2:] == start[2:].tolist()
    value, slope = gradient.negative_score_per_target(np.asarray(found["x"]), *given)
    assert value < gradient.negative_score_per_target(truth, *given)[0]
    assert np.max(np.abs(slope[:2])) < 1e-5

    class Real:
        setup = s

        def as_recorded(self) -> Any:
            return type("Rows", (), {"synthetic": False})()

    with pytest.raises(ValueError, match="only SYNTHETIC"):
        check.fit(model, start, Real(), [0])  # type: ignore[arg-type]


def _fake(arm: str, index: int, error: float, **changes: Any) -> dict[str, Any]:
    wobble = np.random.default_rng(index).normal(0.0, 0.1, 10)
    one = {
        "x": (wobble + error).tolist(),
        "score": 10.0,
        "failure": None,
        "evaluations": 20,
    }
    base = {"arm": arm, "index": index, "targets": 5, "targets_at_raised_completeness": 1}
    fits = [dict(one) for _ in range(3)]
    fits[2] |= changes
    return base | {"truth": [0.0] * 10, "score_at_truth": 5.0, "fits": fits}


@pytest.mark.parametrize(
    ("error", "changes", "passes"),
    [
        (0.0, {}, True),
        (0.3, {}, False),
        (0.0, {"score": 9.9}, False),
        (0.0, {"score": math.nan}, False),
        (0.0, {"failure": "on the box: ['eta']"}, False),
    ],
)
def test_the_recovery_marks_can_fail(error: float, changes: dict[str, Any], passes: bool) -> None:
    pool = [_fake(arm, i, error, **changes) for arm in check.ARMS for i in range(12)]
    assert check.summarise(pool)["passed"] is passes
    with pytest.raises(ValueError, match="once each"):
        check.summarise(pool[1:])


# ----------------------------------------------------------------- the older gap
def test_the_refinement_check_does_not_let_a_nan_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    """The built-in ``max`` dropped it: ``max(0.0, nan)`` is 0."""
    real = checks.evaluate
    calls = 0

    def broken(*args: Any, **kwargs: Any) -> Any:
        nonlocal calls
        calls += 1
        table = real(*args, **kwargs)
        return replace(table, log_rate=table.log_rate * math.nan) if calls == 2 else table

    small = replace(checks.default_setup("soft", sigma=0.2), auxiliary_days=20.0, end_days=60.0)
    monkeypatch.setattr(checks, "default_setup", lambda *a, **kw: small)
    assert checks.refinement_check(catalogues=2)["passed"] is True
    assert checks.refinement_check(catalogues=0)["passed"] is False
    monkeypatch.setattr(checks, "evaluate", broken)
    result = checks.refinement_check(catalogues=2)
    assert result["passed"] is False
    assert math.isnan(result["largest_move_nats_per_event"]["E0"])


# ----------------------------------------------------------------- the evidence
def test_the_evidence_is_synthetic_but_for_its_timings() -> None:
    whole = json.loads((REPO / "docs/evidence/recorded_event_gradients.json").read_text())
    assert set(whole) == {"differences", "leakage", "recovery", "fits", "timings"}
    for part in ("differences", "leakage", "recovery"):
        assert whole[part]["label"] == "SYNTHETIC"
    assert len(whole["differences"]["points"]) == 20
    recounted = json.loads(json.dumps(check.summarise(whole["fits"])))
    for arm in check.ARMS:
        assert recounted[arm]["failures"] == whole["recovery"][arm]["failures"]
        assert recounted[arm]["passed"] == whole["recovery"][arm]["passed"]
    assert all(t["read_before"] <= "1998-01-01T00:00:00+00:00" for t in whole["timings"])

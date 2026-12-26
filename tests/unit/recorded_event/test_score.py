"""The recorded-event log score against a pair-by-pair reference, and the algebra it must obey.

Every catalogue here is SYNTHETIC (see ``conftest``). The reference implementation below is
written straight from the equations of ADR-0078, with the pinned package's un-factorised kernel
and scipy quadrature, and shares no pass, block or mass routine with the engine.
"""

from __future__ import annotations

import math
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import numpy as np
import pytest
from scipy.integrate import quad
from scipy.stats import norm

from rupture.domain.recorded_events import BinnedMagnitudeLaw, CompletenessCurve, LevelSteps
from rupture.scoring.blocks import moving_block_bootstrap, pooled_information_gain
from rupture.scoring.recorded_event import score as score_module
from rupture.scoring.recorded_event.geometry import haversine_km
from rupture.scoring.recorded_event.kernels import EtasParameters
from rupture.scoring.recorded_event.model import (
    IntensityModel,
    SourceRule,
    WeightRule,
    all_source_intensity,
    detection_weight,
    hard_detection,
    plain_etas,
    probit_detection,
    recorded_event_etas_i,
    soft_recorded_event_etas_i,
)
from rupture.scoring.recorded_event.score import (
    Checkpoint,
    EngineOptions,
    EvaluationPaused,
    RecordedCatalogue,
    ScoreTable,
    evaluate,
    paired_gain,
    recorded_event_log_score,
    source_kernel_mass,
    time_rescaling_residuals,
)
from rupture.scoring.recorded_event.synthetic import SyntheticCatalogue

from .conftest import SMALL

NS_PER_DAY = 86_400e9


def _detection(cat: SyntheticCatalogue):
    setup = cat.setup
    if setup.thinning != "soft":
        return hard_detection()
    return probit_detection(
        CompletenessCurve(coefficients=setup.curve, sigma=setup.sigma, z=setup.z)
    )


def _score(model: IntensityModel, cat: SyntheticCatalogue, windows=None, **kwargs) -> ScoreTable:
    setup = cat.setup
    kwargs.setdefault("options", SMALL)
    kwargs.setdefault("detection", _detection(cat))
    return evaluate(
        model,
        cat.as_recorded(),
        setup.law,
        cat.steps(),
        setup.geometry,
        windows or [setup.window],
        **kwargs,
    )


# ----------------------------------------------------------------- the reference
def _pieces(cat: SyntheticCatalogue) -> list[tuple[float, float, int]]:
    """``(start, end, level)`` of every level piece inside the scoring window."""
    steps, lo = cat.steps(), cat.setup.window[0]
    every = zip(steps.edges[:-1].tolist(), steps.edges[1:].tolist(), steps.level, strict=True)
    return [(max(a, lo), b, int(level)) for a, b, level in every if b > lo]


def _unnormalised(p: EtasParameters, lo: float, hi: float) -> float:
    c, tau, omega = p.c, p.tau, p.omega
    cuts = [lo]
    k = math.floor(math.log10(lo + c)) + 1
    while 10.0**k - c < hi:
        if 10.0**k - c > lo:
            cuts.append(10.0**k - c)
        k += 1
    cuts.append(hi)
    return math.fsum(
        quad(
            lambda u: math.exp(-u / tau) * (u + c) ** (-1.0 - omega), a, b, epsabs=0.0, epsrel=1e-11
        )[0]
        for a, b in pairwise(cuts)
    )


@pytest.fixture(scope="module")
def omori_by_quadrature(tiny_catalogue: SyntheticCatalogue) -> np.ndarray:
    """``integral of exp(-u/tau) (u+c)^(-1-omega)`` over every (level piece, earlier row) pair."""
    cat = tiny_catalogue
    rec, pieces, p = cat.as_recorded(), _pieces(cat), cat.setup.parameters
    out = np.zeros((len(pieces), len(rec)))
    for s, (a, b, _) in enumerate(pieces):
        for j in np.flatnonzero(rec.days < b):
            out[s, j] = _unnormalised(p, max(a - rec.days[j], 0.0), b - rec.days[j])
    return out


def _reference(
    kind: str, cat: SyntheticCatalogue, mass: np.ndarray, omori: np.ndarray
) -> dict[str, np.ndarray | float]:
    """Rates at every target and the compensator of the window, pair by pair, for one model."""
    setup = cat.setup
    rec = cat.as_recorded()
    p, law, geometry = setup.parameters, setup.law, setup.geometry
    lo, hi = setup.window
    dm, pmf = law.delta_m, np.asarray(law.pmf)
    k = np.arange(pmf.size)
    n = len(rec)
    ns = np.rint(rec.days * NS_PER_DAY).astype(np.int64)
    alpha = p.a - p.rho * p.gamma
    productivity = pmf * np.exp(alpha * k * dm)
    in_domain = rec.bin_index >= rec.level
    if kind == "E0":
        chosen, weight = np.ones(n, dtype=bool), np.ones(n)
    elif kind == "E1":
        chosen = in_domain
        weight = np.array([productivity.sum() / productivity[lv:].sum() for lv in rec.level])
    else:
        chosen = np.ones(n, dtype=bool)
        centres = law.m_ref + dm * k
        weight = np.array(
            [
                productivity.sum()
                / float(
                    np.sum(
                        productivity
                        * norm.cdf((centres - raw + setup.z * setup.sigma) / setup.sigma)
                    )
                )
                for raw in rec.raw_curve
            ]
        )
    whole = _unnormalised(p, 0.0, 60.0 * p.tau)
    excess = (rec.bin_index + 0.5) * dm
    expected = p.k0 * (math.pi / p.rho) * p.d ** (-p.rho) * whole * np.exp(alpha * excess)
    area = geometry.area_km2()
    q = np.cumsum(pmf[::-1])[::-1]

    targets = np.flatnonzero(in_domain & (rec.days >= lo) & (rec.days < hi))
    rate, temporal = np.empty(targets.size), np.empty(targets.size)
    for at, i in enumerate(targets):
        lam, bar = p.mu, p.mu * area
        for j in np.flatnonzero(chosen & (ns < ns[i])):
            u = (ns[i] - ns[j]) / NS_PER_DAY
            r = float(haversine_km(rec.lon[j], rec.lat[j], rec.lon[i], rec.lat[i]))
            in_time = math.exp(-u / p.tau) / (u + p.c) ** (1.0 + p.omega)
            lam += (
                weight[j]
                * p.k0
                * math.exp(p.a * excess[j])
                * in_time
                / (r * r + p.d * math.exp(p.gamma * excess[j])) ** (1.0 + p.rho)
            )
            bar += weight[j] * expected[j] * mass[j] * in_time / whole
        rate[at], temporal[at] = lam, bar

    compensator = 0.0
    for s, (a, b, lv) in enumerate(_pieces(cat)):
        inside = p.mu * area * (b - a)
        for j in np.flatnonzero(chosen & (rec.days < b)):
            inside += weight[j] * expected[j] * mass[j] * omori[s, j] / whole
        compensator += q[lv] * inside
    return {"targets": targets, "rate": rate, "temporal": temporal, "compensator": compensator}


@pytest.mark.parametrize("kind", ["E0", "E1", "E1s"])
def test_engine_matches_the_pair_by_pair_reference(
    tiny_catalogue: SyntheticCatalogue, omori_by_quadrature: np.ndarray, kind: str
) -> None:
    cat = tiny_catalogue
    setup = cat.setup
    rec = cat.as_recorded()
    assert np.any(rec.bin_index < rec.level), "the soft arm must hold recorded rows below the curve"
    model = {"E0": plain_etas, "E1": recorded_event_etas_i, "E1s": soft_recorded_event_etas_i}[
        kind
    ](setup.parameters)
    mass = source_kernel_mass(setup.parameters, rec, setup.law, setup.geometry, SMALL)
    table = _score(model, cat, kernel_mass=mass)
    ref = _reference(kind, cat, mass, omori_by_quadrature)
    assert np.array_equal(table.target_row, ref["targets"])
    assert table.n_targets > 20
    assert np.max(np.abs(np.exp(table.log_rate) / ref["rate"] - 1.0)) < 1e-10
    assert np.max(np.abs(np.exp(table.log_temporal_rate) / ref["temporal"] - 1.0)) < 1e-10
    assert float(table.compensator().sum()) == pytest.approx(ref["compensator"], rel=1e-9)
    total = float(
        np.sum(np.log(ref["rate"]) + np.log(np.asarray(setup.law.pmf)[table.target_bin]))
    ) - float(ref["compensator"])
    assert table.total() == pytest.approx(total, abs=1e-7)


def test_block_sizes_change_nothing_but_rounding(hard_catalogue: SyntheticCatalogue) -> None:
    model = recorded_event_etas_i(hard_catalogue.setup.parameters)
    a = _score(model, hard_catalogue, options=SMALL)
    b = _score(model, hard_catalogue, options=EngineOptions())
    assert np.max(np.abs(a.log_rate - b.log_rate)) < 1e-12
    assert np.allclose(a.exposure_by_level, b.exposure_by_level, rtol=1e-11, atol=1e-11)


# ----------------------------------------------------------------- targets, ties, nesting
def test_targets_are_the_in_domain_rows_of_a_half_open_window(
    soft_catalogue: SyntheticCatalogue,
) -> None:
    cat = soft_catalogue
    rec = cat.as_recorded()
    lo, hi = cat.setup.window
    inside = np.flatnonzero((rec.days >= lo) & (rec.days < hi))
    edge = float(rec.days[inside[len(inside) // 2]])
    table = _score(plain_etas(cat.setup.parameters), cat, [(lo, edge), (edge, hi)])
    expected = inside[rec.bin_index[inside] >= rec.level[inside]]
    assert np.array_equal(table.target_row, expected)
    assert expected.size < inside.size, "some recorded rows lie below the curve and are not targets"
    at_edge = table.target_row == np.flatnonzero(rec.days == edge)[0]
    if at_edge.any():
        assert table.target_window[at_edge][0] == 1  # the window that starts at the edge owns it
    assert np.all(table.target_bin >= table.target_level)


def _hand_catalogue(days, lon, lat, bins, levels, **kwargs) -> RecordedCatalogue:
    return RecordedCatalogue(
        days=np.asarray(days, dtype=np.float64),
        lon=np.asarray(lon, dtype=np.float64),
        lat=np.asarray(lat, dtype=np.float64),
        bin_index=np.asarray(bins, dtype=np.int64),
        level=np.asarray(levels, dtype=np.int64),
        dataset=kwargs.pop("dataset", "SYNTHETIC-by-hand"),
        **kwargs,
    )


def test_rows_sharing_an_instant_are_not_sources_for_each_other(
    hard_catalogue: SyntheticCatalogue,
) -> None:
    """Acceptance test 5: the rate at a tie is the rate without the tied row."""
    setup = hard_catalogue.setup
    flat = LevelSteps(edges=np.array([0.0, 10.0]), level=np.array([0]))
    tied = _hand_catalogue(
        [1.0, 5.0, 5.0], [2.0, 2.1, 2.1], [3.0, 3.0, 3.0], [20, 30, 2], [0, 0, 0]
    )
    alone = _hand_catalogue([1.0, 5.0], [2.0, 2.1], [3.0, 3.0], [20, 2], [0, 0])
    model = plain_etas(setup.parameters)
    both = evaluate(model, tied, setup.law, flat, setup.geometry, [(2.0, 10.0)], options=SMALL)
    one = evaluate(model, alone, setup.law, flat, setup.geometry, [(2.0, 10.0)], options=SMALL)
    assert both.n_targets == 2
    assert both.log_rate[0] == both.log_rate[1] == one.log_rate[0]
    assert both.log_temporal_rate[1] == one.log_temporal_rate[0]


def test_where_no_level_is_raised_e1_is_e0_bit_for_bit(
    complete_catalogue: SyntheticCatalogue,
) -> None:
    """Acceptance test 6."""
    cat = complete_catalogue
    setup = cat.setup
    rec = cat.as_recorded()
    quiet = RecordedCatalogue(
        days=rec.days,
        lon=rec.lon,
        lat=rec.lat,
        bin_index=rec.bin_index,
        level=np.zeros(len(rec), dtype=np.int64),
        raw_curve=np.full(len(rec), setup.law.m_ref - 1.5),
        dataset=rec.dataset,
    )
    flat = LevelSteps(edges=np.array([0.0, setup.window[1]]), level=np.array([0]))
    windows = [(setup.window[0], 120.0), (120.0, setup.window[1])]
    tables = [
        evaluate(
            m(setup.parameters), quiet, setup.law, flat, setup.geometry, windows, options=SMALL
        )
        for m in (plain_etas, recorded_event_etas_i)
    ]
    assert tables[0].log_rate.tobytes() == tables[1].log_rate.tobytes()
    assert tables[0].log_temporal_rate.tobytes() == tables[1].log_temporal_rate.tobytes()
    assert tables[0].exposure_by_level.tobytes() == tables[1].exposure_by_level.tobytes()
    assert paired_gain(tables[1], tables[0]).gain == 0.0
    soft = evaluate(
        soft_recorded_event_etas_i(setup.parameters),
        quiet,
        setup.law,
        flat,
        setup.geometry,
        windows,
        options=SMALL,
        detection=probit_detection(CompletenessCurve(coefficients=setup.curve, sigma=0.2)),
    )
    # Not bit identity: a soft law is never exactly 1, so the weight is 1 only to rounding.
    assert np.max(np.abs(soft.log_rate - tables[0].log_rate)) < 1e-9


def test_all_source_intensity_equals_e0_when_nothing_was_removed(
    complete_catalogue: SyntheticCatalogue,
) -> None:
    cat = complete_catalogue
    setup = cat.setup
    full, steps = cat.complete(), cat.steps()
    a = evaluate(
        all_source_intensity(setup.parameters),
        full,
        setup.law,
        steps,
        setup.geometry,
        [setup.window],
        options=SMALL,
    )
    b = evaluate(
        plain_etas(setup.parameters),
        full,
        setup.law,
        steps,
        setup.geometry,
        [setup.window],
        options=SMALL,
    )
    assert a.log_rate.tobytes() == b.log_rate.tobytes()
    assert a.exposure_by_level.tobytes() == b.exposure_by_level.tobytes()


# ----------------------------------------------------------------- E1s
def test_e1s_is_e1_when_detection_is_the_hard_law(hard_catalogue: SyntheticCatalogue) -> None:
    cat = hard_catalogue
    rec = cat.as_recorded()
    assert not np.any(rec.bin_index < rec.level), (
        "hard thinning leaves no recorded row below the curve"
    )
    e1 = _score(recorded_event_etas_i(cat.setup.parameters), cat)
    e1s = _score(soft_recorded_event_etas_i(cat.setup.parameters), cat)
    assert np.max(np.abs(e1s.log_rate - e1.log_rate)) < 1e-12
    assert np.max(np.abs(e1s.exposure_by_level - e1.exposure_by_level)) < 1e-9
    assert e1s.max_source_weight == pytest.approx(e1.max_source_weight, rel=1e-12)
    assert e1.max_source_weight > 1.5


def test_detection_weight_reduces_to_the_level_weight_and_to_one() -> None:
    from .conftest import small_setup  # noqa: PLC0415

    law = small_setup().law
    alpha = 1.0
    levels = np.arange(0, 30)
    raw = law.m_ref + law.delta_m * levels - 0.03  # anywhere inside the bin below the level
    raw[0] = law.m_ref - 1.5
    hard = detection_weight(raw, law, alpha, hard_detection())
    assert np.max(np.abs(hard / law.source_weight(alpha)[levels] - 1.0)) < 1e-12
    soft = probit_detection(CompletenessCurve(coefficients=small_setup().curve, sigma=0.2))
    assert detection_weight([law.m_ref - 1.5], law, alpha, soft)[0] == pytest.approx(1.0, abs=1e-12)
    assert np.all(np.diff(detection_weight(raw, law, alpha, soft)) > 0.0)


def test_detection_weight_makes_the_recorded_productivity_unbiased() -> None:
    """``sum_k p_k pi_k W kappa_k = sum_k p_k kappa_k`` for any detection law."""
    from .conftest import small_setup  # noqa: PLC0415

    setup = small_setup()
    law, p = setup.law, setup.parameters
    pmf = law.probabilities()
    k = np.arange(pmf.size)
    kappa_k = np.exp(p.alpha * (k + 0.5) * law.delta_m)
    for sigma in (0.05, 0.2, 0.7):
        detect = probit_detection(CompletenessCurve(coefficients=setup.curve, sigma=sigma))
        for raw in (2.0, 3.04, 3.9, 5.37, 6.8):
            pi = detect(law.bin_centres() - raw)
            w = detection_weight([raw], law, p.alpha, detect)[0]
            assert float(np.sum(pmf * pi * w * kappa_k)) == pytest.approx(
                float(np.sum(pmf * kappa_k)), rel=1e-12
            )


def test_weight_rules_refuse_what_they_cannot_mean(soft_catalogue: SyntheticCatalogue) -> None:
    p = soft_catalogue.setup.parameters
    with pytest.raises(ValueError, match="cannot also be sources"):
        IntensityModel(
            name="bad", parameters=p, sources=SourceRule.ALL_ROWS, weights=WeightRule.LEVEL
        )
    with pytest.raises(ValueError, match="detection law"):
        _score(soft_recorded_event_etas_i(p), soft_catalogue, detection=None)
    with pytest.raises(ValueError, match="at least 1"):
        IntensityModel(name="bad", parameters=p, sources=SourceRule.IN_DOMAIN, weight_clip=0.5)


def test_exponent_clip_and_override_are_what_negative_controls_need(
    soft_catalogue: SyntheticCatalogue,
) -> None:
    cat = soft_catalogue
    p = cat.setup.parameters
    rec = cat.as_recorded()
    e1 = _score(recorded_event_etas_i(p), cat)
    unit = IntensityModel(
        name="E1-eta0",
        parameters=p,
        sources=SourceRule.IN_DOMAIN,
        weights=WeightRule.LEVEL,
        weight_exponent=0.0,
    )
    eta0 = _score(unit, cat)
    assert eta0.max_source_weight == 1.0
    ones = _score(recorded_event_etas_i(p), cat, source_weight_override=np.ones(len(rec)))
    assert ones.log_rate.tobytes() == eta0.log_rate.tobytes()
    clipped = _score(
        IntensityModel(
            name="E1-clip",
            parameters=p,
            sources=SourceRule.IN_DOMAIN,
            weights=WeightRule.LEVEL,
            weight_clip=1.5,
        ),
        cat,
    )
    assert clipped.max_source_weight == 1.5 < e1.max_source_weight
    # E0 keeps the rows below the curve as sources; unit-weight in-domain sources do not.
    e0 = _score(plain_etas(p), cat)
    assert e0.n_sources > eta0.n_sources
    assert np.all(e0.log_rate >= eta0.log_rate)
    rng = np.random.default_rng(8)
    weights = law_weights = cat.setup.law.source_weight(p.alpha)[rec.level]
    shuffled = _score(
        recorded_event_etas_i(p), cat, source_weight_override=rng.permutation(weights)
    )
    inverse = _score(recorded_event_etas_i(p), cat, source_weight_override=1.0 / law_weights)
    for control in (shuffled, inverse):
        assert np.isfinite(paired_gain(control, e1).gain)
    with pytest.raises(ValueError, match="non-negative"):
        _score(recorded_event_etas_i(p), cat, source_weight_override=-np.ones(len(rec)))


# ----------------------------------------------------------------- the algebra
def _other(p: EtasParameters) -> EtasParameters:
    return p.replaced(
        log10_k0=p.log10_k0 - 0.07, log10_c=p.log10_c + 0.2, a=p.a + 0.1, rho=p.rho * 0.9
    )


def test_the_score_is_additive_over_windows(hard_catalogue: SyntheticCatalogue) -> None:
    """Acceptance test 10, first part."""
    cat = hard_catalogue
    lo, hi = cat.setup.window
    model = recorded_event_etas_i(cat.setup.parameters)
    whole = _score(model, cat)
    edges = np.linspace(lo, hi, 8)
    parts = _score(model, cat, list(zip(edges[:-1].tolist(), edges[1:].tolist(), strict=True)))
    assert parts.n_windows == 7
    assert parts.total() == pytest.approx(whole.total(), abs=1e-7)
    assert float(parts.compensator().sum()) == pytest.approx(
        float(whole.compensator().sum()), rel=1e-12
    )
    assert parts.n_by_window().sum() == whole.n_targets
    singles = [_score(model, cat, [(float(a), float(b))]) for a, b in pairwise(edges.tolist())]
    assert math.fsum(t.total() for t in singles) == pytest.approx(whole.total(), abs=1e-7)
    assert whole.ground() + whole.mark_term() == whole.total()
    assert whole.temporal() + whole.spatial() == pytest.approx(whole.ground(), rel=1e-13)


@pytest.mark.parametrize("factor", [0.5, 1.7])
def test_scaling_the_rate_moves_the_score_by_the_closed_form(
    hard_catalogue: SyntheticCatalogue, factor: float
) -> None:
    """``S(s Lambda) = S + N ln s - (s - 1) C``, with the scaled model actually evaluated."""
    cat = hard_catalogue
    p = cat.setup.parameters
    shift = math.log10(factor)
    base = _score(recorded_event_etas_i(p), cat)
    scaled = _score(
        recorded_event_etas_i(p.replaced(log10_mu=p.log10_mu + shift, log10_k0=p.log10_k0 + shift)),
        cat,
    )
    n, c = base.n_targets, float(base.compensator().sum())
    expected = base.total() + n * math.log(factor) - (factor - 1.0) * c
    assert scaled.total() == pytest.approx(expected, rel=1e-10)
    assert base.scaled(factor).total() == pytest.approx(expected, rel=1e-12)


def test_gain_identities(soft_catalogue: SyntheticCatalogue) -> None:
    """``G(A, A) = 0`` exactly, the three-way split, and the two parts of a gain."""
    cat = soft_catalogue
    p = cat.setup.parameters
    e0 = _score(plain_etas(p), cat)
    e0r = _score(plain_etas(_other(p), name="E0-R"), cat)
    e1 = _score(recorded_event_etas_i(_other(_other(p))), cat)
    same = paired_gain(e1, e1)
    assert same.gain == 0.0
    assert same.gain_scale_profiled == 0.0
    assert same.gain_level_profiled == 0.0
    assert same.leverage == 0.0
    whole, fit, form = paired_gain(e1, e0), paired_gain(e0r, e0), paired_gain(e1, e0r)
    n = whole.n
    assert abs(whole.gain - (fit.gain + form.gain)) / n < 1e-9
    assert whole.gain == pytest.approx(e1.ground() - e0.ground(), abs=1e-8)
    assert whole.gain == pytest.approx(e1.total() - e0.total(), abs=1e-8)
    assert whole.temporal_gain + whole.spatial_gain == pytest.approx(whole.gain, abs=1e-9)
    assert float(whole.window_gain.sum()) == pytest.approx(whole.gain, abs=1e-9)
    assert whole.per_event() == pytest.approx(whole.gain / n)


def test_the_magnitude_term_is_identical_for_every_model_and_in_no_gain(
    soft_catalogue: SyntheticCatalogue,
) -> None:
    """Acceptance test 9."""
    cat = soft_catalogue
    p = cat.setup.parameters
    tables = [
        _score(plain_etas(p), cat),
        _score(plain_etas(_other(p), name="E0-R"), cat),
        _score(recorded_event_etas_i(p), cat),
        _score(recorded_event_etas_i(_other(p), name="E1-P"), cat),
        _score(soft_recorded_event_etas_i(p), cat),
    ]
    for table in tables[1:]:
        assert table.log_mark.tobytes() == tables[0].log_mark.tobytes()
        assert table.mark_term() == tables[0].mark_term()
    gain = paired_gain(tables[2], tables[0])
    doubled = [t.with_thinning(t.thinning) for t in (tables[2], tables[0])]
    for t in doubled:
        object.__setattr__(t, "log_mark", t.log_mark + 3.0)  # any common magnitude term at all
    assert paired_gain(*doubled).gain == gain.gain
    broken = tables[0].with_thinning(tables[0].thinning)
    object.__setattr__(broken, "log_mark", broken.log_mark + 1e-9)
    with pytest.raises(ValueError, match="magnitude term"):
        paired_gain(tables[2], broken)


def test_thinning_invariance_at_fixed_intensities(hard_catalogue: SyntheticCatalogue) -> None:
    """Acceptance test 11. At fixed intensities only: a refit under another thinning also moves
    the parameters and the E1 weights, which this identity does not see."""
    cat = hard_catalogue
    p = cat.setup.parameters
    a = _score(recorded_event_etas_i(p), cat)
    b = _score(plain_etas(p), cat)
    base = paired_gain(a, b)
    n = base.n
    assert base.gain != 0.0
    assert int(a.n_by_level()[1:].sum()) > 0
    c_a, c_b = float(a.compensator().sum()), float(b.compensator().sum())
    for c in (0.5, 0.891, 2.0):
        moved = paired_gain(a.with_thinning(c * a.thinning), b.with_thinning(c * b.thinning))
        assert abs(moved.gain_scale_profiled - base.gain_scale_profiled) / n < 1e-9
        assert abs(moved.gain_level_profiled - base.gain_level_profiled) / n < 1e-9
        assert abs((moved.gain - base.gain) + (c - 1.0) * (c_a - c_b)) / n < 1e-9
    rng = np.random.default_rng(9)
    for _ in range(5):
        q = a.thinning * np.exp(rng.normal(0.0, 0.7, a.thinning.size))
        moved = paired_gain(a.with_thinning(q), b.with_thinning(q))
        assert abs(moved.gain_level_profiled - base.gain_level_profiled) / n < 1e-9
    # Leverage: the thinning declared (1 + e) times too large in raised steps shifts G / N by -e L.
    e = 0.109
    q = a.thinning.copy()
    q[1:] *= 1.0 + e
    moved = paired_gain(a.with_thinning(q), b.with_thinning(q))
    assert (moved.gain - base.gain) / n == pytest.approx(-e * base.leverage, abs=1e-12)
    with pytest.raises(ValueError, match="one positive value per level"):
        a.with_thinning(np.zeros_like(a.thinning))


def test_gains_are_refused_across_different_targets_or_thinnings(
    hard_catalogue: SyntheticCatalogue, soft_catalogue: SyntheticCatalogue
) -> None:
    a = _score(plain_etas(hard_catalogue.setup.parameters), hard_catalogue)
    b = _score(plain_etas(soft_catalogue.setup.parameters), soft_catalogue)
    with pytest.raises(ValueError, match="never differenced"):
        paired_gain(a, b)
    with pytest.raises(ValueError, match="never differenced"):
        paired_gain(a, a.with_thinning(0.9 * a.thinning))


def test_gain_windows_feed_the_block_bootstrap(hard_catalogue: SyntheticCatalogue) -> None:
    cat = hard_catalogue
    lo, hi = cat.setup.window
    edges = np.arange(lo, hi + 1e-9, 20.0)
    windows = list(zip(edges[:-1].tolist(), edges[1:].tolist(), strict=True))
    p = cat.setup.parameters
    gain = paired_gain(
        _score(recorded_event_etas_i(p), cat, windows), _score(plain_etas(p), cat, windows)
    )
    blocks = gain.to_block_windows()
    assert len(blocks) == len(windows)
    assert pooled_information_gain(blocks) == pytest.approx(gain.per_event(), abs=1e-12)
    result = moving_block_bootstrap(
        blocks, block_length=2, n_resamples=200, rng=np.random.default_rng(1)
    )
    assert result.observed == pytest.approx(gain.per_event(), abs=1e-12)
    assert result.lower <= result.upper
    assert gain.window_n.sum() == gain.n
    summary = gain.summary()
    assert summary["gain_per_event"] == pytest.approx(gain.gain / gain.n)
    assert set(summary["calibration_raised"]) == {"E1", "E0"}


# ----------------------------------------------------------------- residuals, refinement, resume
def test_time_rescaling_residuals_are_the_compensator_between_targets(
    hard_catalogue: SyntheticCatalogue,
) -> None:
    cat = hard_catalogue
    setup = cat.setup
    model = all_source_intensity(setup.parameters)
    full, steps = cat.complete(), cat.steps()
    residuals = time_rescaling_residuals(
        model, full, setup.law, steps, setup.geometry, setup.window, options=SMALL
    )
    inside = full.in_domain() & (full.days > setup.window[0]) & (full.days < setup.window[1])
    last = float(full.days[inside].max())
    upto = evaluate(
        model,
        full,
        setup.law,
        steps,
        setup.geometry,
        [(setup.window[0], last)],
        options=SMALL,
        compensator_only=True,
    )
    assert residuals.size == np.unique(full.days[inside]).size
    assert np.all(residuals > 0.0)
    assert float(residuals.sum()) == pytest.approx(float(upto.compensator().sum()), rel=1e-10)
    assert np.all(np.isnan(upto.log_rate))


def test_refining_every_quadrature_moves_the_score_by_less_than_a_millionth_of_a_nat_per_event(
    soft_catalogue: SyntheticCatalogue,
) -> None:
    """Acceptance test 15."""
    cat = soft_catalogue
    for model in (plain_etas, recorded_event_etas_i, soft_recorded_event_etas_i):
        coarse = _score(model(cat.setup.parameters), cat, options=SMALL)
        fine = _score(model(cat.setup.parameters), cat, options=SMALL.refined())
        assert SMALL.refined().mass_nodes == 2 * SMALL.mass_nodes
        assert abs(fine.total() - coarse.total()) / coarse.n_targets < 1e-6
        assert abs(fine.total() - coarse.total()) / coarse.n_targets < 1e-9, (
            "far inside the threshold"
        )


def test_the_refinement_check_can_fail(soft_catalogue: SyntheticCatalogue) -> None:
    """The quadrature options reach the numbers: deliberately coarse rules move the score by more
    than the threshold of acceptance test 15, so passing it at the default orders says something."""
    cat = soft_catalogue
    crude = EngineOptions(
        source_block=SMALL.source_block,
        target_block=SMALL.target_block,
        piece_block=SMALL.piece_block,
        mass_nodes=1,
        max_edge=4.0,
        omori_rule_scale=1e9,
    )
    model = recorded_event_etas_i(cat.setup.parameters)
    fine = _score(model, cat, options=SMALL)
    rough = _score(model, cat, options=crude)
    assert abs(rough.total() - fine.total()) / fine.n_targets > 1e-6
    assert rough.log_rate.tobytes() == fine.log_rate.tobytes(), "the rates use no quadrature"


def test_a_paused_evaluation_resumes_to_the_same_bits(
    hard_catalogue: SyntheticCatalogue, tmp_path: Path
) -> None:
    cat = hard_catalogue
    model = recorded_event_etas_i(cat.setup.parameters)
    lo, hi = cat.setup.window
    windows = [(lo, 0.5 * (lo + hi)), (0.5 * (lo + hi), hi)]
    straight = _score(model, cat, windows)
    checkpoint = Checkpoint(directory=tmp_path / "partial", budget_seconds=0.0)
    progress: list[tuple[int, int]] = []
    while True:
        try:
            resumed = _score(model, cat, windows, checkpoint=checkpoint)
            break
        except EvaluationPaused as pause:
            progress.append((pause.done, pause.total))
            if len(progress) > 500:
                raise
    assert len(progress) >= 2, "a zero budget must still compute one group per call"
    assert all(0 <= done < total for done, total in progress)
    for name in ("log_rate", "log_temporal_rate", "exposure_by_level"):
        assert getattr(resumed, name).tobytes() == getattr(straight, name).tobytes()
    patient = Checkpoint(directory=tmp_path / "partial", budget_seconds=1e9)
    other = _score(plain_etas(cat.setup.parameters), cat, windows, checkpoint=patient)
    assert other.log_rate.tobytes() != straight.log_rate.tobytes(), (
        "a different model never reuses the sums"
    )


# ----------------------------------------------------------------- refusals
def test_what_the_engine_refuses(hard_catalogue: SyntheticCatalogue) -> None:
    cat = hard_catalogue
    setup = cat.setup
    model = plain_etas(setup.parameters)
    with pytest.raises(NotImplementedError, match="not built"):
        _score(model, cat, mode="fast")
    with pytest.raises(ValueError, match="unknown mode"):
        _score(model, cat, mode="quick")
    with pytest.raises(ValueError, match="needs the area"):
        _score(model, cat, mode="package-equivalence")
    with pytest.raises(ValueError, match="outside the level function"):
        _score(model, cat, [(setup.window[0], setup.window[1] + 1.0)])
    with pytest.raises(ValueError, match="not overlap"):
        _score(model, cat, [(50.0, 100.0), (90.0, 120.0)])
    assert recorded_event_log_score is evaluate


def _refuses(cat: SyntheticCatalogue, match: str, *, steps=None, **columns) -> None:
    setup = cat.setup
    with pytest.raises(ValueError, match=match):
        evaluate(
            plain_etas(setup.parameters),
            replace(cat.as_recorded(), **columns),
            setup.law,
            steps or cat.steps(),
            setup.geometry,
            [setup.window],
            options=SMALL,
        )


def test_a_level_that_the_curve_does_not_give_is_refused_on_any_row(
    hard_catalogue: SyntheticCatalogue,
) -> None:
    """A level wrongly too high removes a target; one on an auxiliary row changes a weight."""
    cat = hard_catalogue
    rec, top = cat.as_recorded(), cat.setup.law.top_level
    message = "disagrees with the step function"
    _refuses(cat, message, level=np.zeros(len(rec), dtype=np.int64), raw_curve=None)
    targets = np.flatnonzero(rec.in_domain() & (rec.days >= cat.setup.window[0]))
    raised = rec.level.copy()
    raised[targets[::2]] = np.minimum(rec.bin_index[targets[::2]] + 1, top)
    _refuses(cat, message, level=raised, raw_curve=None)
    auxiliary = np.flatnonzero((rec.days < cat.setup.window[0]) & (rec.bin_index > 0))
    assert auxiliary.size > 5
    early = rec.level.copy()
    early[auxiliary] = rec.bin_index[auxiliary]
    _refuses(cat, message, level=early, raw_curve=None)
    first = np.zeros(len(rec), dtype=np.int64)
    first[0] = 1
    _refuses(cat, message, level=rec.level + first, raw_curve=None)
    steps = cat.steps()
    late = steps.edges > float(rec.days[0]) + 1e-6
    begun = LevelSteps(edges=steps.edges[late], level=steps.level[late[1:]][1:])
    _refuses(cat, "starts at day", steps=begun)


def test_a_raw_curve_that_does_not_give_the_level_is_refused(
    soft_catalogue: SyntheticCatalogue,
) -> None:
    """E1s takes its weights from the raw curve and its targets from the level."""
    rec = soft_catalogue.as_recorded()
    raw = rec.raw_curve.copy()
    raw[int(np.argmax(rec.level))] += 0.2
    _refuses(soft_catalogue, "not their raw curve", raw_curve=raw)


def test_a_level_may_round_either_way_only_at_a_fall(hard_catalogue: SyntheticCatalogue) -> None:
    setup = hard_catalogue.setup
    steps = LevelSteps(edges=np.array([0.0, 5.0, 10.0]), level=np.array([2, 0]))

    def score(day: float, level: int) -> ScoreTable:
        cat = _hand_catalogue([1.0, day], [2.0, 2.0], [3.0, 3.0], [9, 9], [2, level])
        return evaluate(
            plain_etas(setup.parameters),
            cat,
            setup.law,
            steps,
            setup.geometry,
            [(4.0, 10.0)],
            options=SMALL,
        )

    for day in (5.0 - 1e-10, 5.0 + 1e-10):
        assert score(day, 2).n_targets == score(day, 0).n_targets == 1
    for day, level in ((5.0 + 1e-10, 3), (5.0 + 1e-6, 2), (5.0 - 1e-6, 0)):
        with pytest.raises(ValueError, match="1 of 2 rows"):
            score(day, level)


def test_a_row_outside_the_region_is_refused_and_one_on_its_edge_is_not(
    hard_catalogue: SyntheticCatalogue,
) -> None:
    cat = hard_catalogue
    rec = cat.as_recorded()
    for row in (0, len(rec) // 2):
        lon = rec.lon.copy()
        lon[row] = 60.0
        _refuses(cat, "1 row.s. lie outside the scoring region", lon=lon)
    setup = cat.setup
    corners = _hand_catalogue([1.0, 2.0, 3.0], [0.0, 4.0, 4.0], [1.0, 5.0, 3.0], [0] * 3, [0] * 3)
    flat = LevelSteps(edges=np.array([0.0, 10.0]), level=np.array([0]))
    table = evaluate(
        plain_etas(setup.parameters),
        corners,
        setup.law,
        flat,
        setup.geometry,
        [(0.5, 10.0)],
        options=SMALL,
    )
    assert table.n_targets == 3


def test_the_order_of_rows_comes_from_days_and_from_nothing_else(
    hard_catalogue: SyntheticCatalogue,
) -> None:
    """A second clock could pass the 1998 check on one column and score rows by the other."""
    rec = hard_catalogue.as_recorded()
    with pytest.raises((TypeError, ValueError), match="time_ns"):
        replace(rec, time_ns=rec.time_ns // 2)
    np.testing.assert_array_equal(rec.time_ns, np.rint(rec.days * NS_PER_DAY).astype(np.int64))


def test_partial_sums_are_not_reused_under_another_magnitude_grid_or_other_code(
    complete_catalogue: SyntheticCatalogue, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The same bin shares on a grid twice as wide give other rates, whatever mass is passed in."""
    setup = complete_catalogue.setup
    rec = replace(
        complete_catalogue.as_recorded(),
        level=np.zeros(len(complete_catalogue), dtype=np.int64),
        raw_curve=None,
    )
    flat = LevelSteps(edges=np.array([0.0, setup.window[1]]), level=np.array([0]))
    mass = np.ones(len(rec))
    wide = setup.law.model_copy(update={"delta_m": 2.0 * setup.law.delta_m})

    def score(law: BinnedMagnitudeLaw, checkpoint: Checkpoint | None) -> ScoreTable:
        return evaluate(
            plain_etas(setup.parameters),
            rec,
            law,
            flat,
            setup.geometry,
            [setup.window],
            kernel_mass=mass,
            options=SMALL,
            checkpoint=checkpoint,
        )

    shared = Checkpoint(directory=tmp_path, budget_seconds=1e9)
    narrow = score(setup.law, shared)
    assert score(setup.law, shared).log_rate.tobytes() == narrow.log_rate.tobytes()
    assert score(wide, shared).log_rate.tobytes() == score(wide, None).log_rate.tobytes()
    assert score(wide, None).log_rate.tobytes() != narrow.log_rate.tobytes()
    kept = set(tmp_path.iterdir())
    score(setup.law, shared)
    assert set(tmp_path.iterdir()) == kept
    monkeypatch.setattr(score_module, "_code_digest", lambda: "another version of the engine")
    score(setup.law, shared)
    assert set(tmp_path.iterdir()) > kept

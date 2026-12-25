"""The declared magnitude tail (ADR-0080): dating, refusals, and the arithmetic it rests on.

Random draws in this file are SYNTHETIC: they come from the law under test and are used only to
check that the sampler and the estimator agree with the formulae. No catalogue is read.
"""

from __future__ import annotations

import inspect
import math
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from etas import simulation as etas_simulation
from etas.mc_b_est import simulate_magnitudes_from_zone
from scipy.special import gamma, gammaincc

from rupture.adapters.forecasting.etas_mizrahi import gr_bin_probabilities
from rupture.domain.magnitude_law import MagnitudeLaw, TaperComponent
from rupture.domain.magnitude_tail import (
    CORNER_LOWER,
    CORNER_UPPER,
    EVENT_WEIGHTED,
    LARGEST_CLASS,
    NONE,
    PRIMARY,
    SINGLE_TRANSFORM,
    SMALLEST_CLASS,
    TRUNCATED,
    WITHOUT_ASSAM,
    TailDeclaration,
    TailSourceLeakageError,
    UnknownRegionTectonicsError,
    assert_sources_precede,
    declare_tail,
    polygon_sha256,
)
from rupture.domain.magnitude_tail_registry import (
    CLASS_CORNERS,
    REGION_TECTONICS,
    SOURCES,
    ClassCorner,
    ClassLength,
    TailSource,
    TectonicClass,
    corner_of,
)
from rupture.domain.region import Region

REPO_ROOT = Path(__file__).resolve().parents[2]
REGION_IDS = ("california", "nepal-himalaya", "turkiye-eaf")
CUTOFF_2022 = datetime(2022, 1, 1, tzinfo=UTC)
BEFORE_GORKHA = datetime(2015, 4, 25, tzinfo=UTC)

# Stored fit parameters, copied from baselines/etas/<region>/fit_result.json on the branch that
# rebuilt them (feat/etas-i-baseline). alpha = a - rho * gamma; m_lower = mc - delta_m / 2.
# They are inputs to arithmetic here, not a fixture: nothing is fitted, issued or scored.
TURKIYE = {
    "snapshot": "f0b0865d96031a8530a1ac4c5f2fe83de3b031f9646041783d9e4d3c9349503b",
    "alpha": 2.26632721614591 - 1.3947934971435454 * 0.4474568702726728,
    "beta": 2.0894526202183106,
    "m_lower": 4.25,
    "branching_ratio": 1.0437607723208802,
}
NEPAL = {
    "snapshot": "bcd6f66f8bb373913b1886da0bcb0ecab7e58d16e0ed1a2b5ad645b2aa36de49",
    "alpha": 2.45765749140333 - 1.585489881864048 * 0.7239879815103456,
    "beta": 2.354885308947852,
    "m_lower": 4.35,
    "branching_ratio": 0.6890817149519015,
}

UNBOUNDED = MagnitudeLaw(label="none", kind="unbounded")


def _region(region_id: str) -> Region:
    path = REPO_ROOT / "data" / "regions" / region_id / "region.json"
    return Region.model_validate_json(path.read_text())


def _taper(corner: float) -> MagnitudeLaw:
    return MagnitudeLaw(
        label="t", kind="tapered", components=(TaperComponent(weight=1.0, corner=corner),)
    )


# ---------------------------------------------------------------------- registry and dating
def test_every_value_names_a_dated_source() -> None:
    for corner in CLASS_CORNERS.values():
        assert corner.source in SOURCES
        assert corner.upper is not None
        assert corner.lower < corner.corner < corner.upper
    for tectonics in REGION_TECTONICS.values():
        assert tectonics.sources
        assert all(key in SOURCES for key in tectonics.sources)
    for source in SOURCES.values():
        assert source.published_before.tzinfo is not None
        assert source.read_from
        assert source.retrieved_at > source.published_before


def test_the_corners_are_the_ones_in_the_paper() -> None:
    # Bird & Kagan (2004), Table 5 and abstract. A corner edited later under the same source key
    # passes the date check, so the values themselves are pinned here.
    got = {c.value: (x.corner, x.minus, x.plus, x.upper_is) for c, x in CLASS_CORNERS.items()}
    assert got == {
        "CRB": (7.64, 0.26, 0.76, "likelihood-95"),
        "CTF": (8.01, 0.21, 0.47, "likelihood-95"),
        "CCB": (8.46, 0.39, 0.21, "full-coupling"),
        "OCB": (8.04, 0.22, 0.52, "likelihood-95"),
        "SUB": (9.58, 0.46, 0.48, "full-coupling"),
    }


def test_an_upper_value_says_what_it_is() -> None:
    with pytest.raises(ValueError, match="needs its kind"):
        ClassCorner(
            tectonic_class=TectonicClass.CCB, corner=8.46, minus=0.39, plus=0.21, upper_is=None,
            source="bird-kagan-2004",
        )  # fmt: skip


@pytest.mark.parametrize(
    ("velocity", "corner"), [(20.0, 8.14), (39.0, 8.14), (40.0, 6.55), (55.5, 6.55), (69.0, 6.63)]
)
def test_an_oceanic_transform_takes_the_corner_of_its_velocity(
    velocity: float, corner: float
) -> None:
    step = ClassLength(tectonic_class=TectonicClass.OTF, length_km=1.0, velocity_mm_a=velocity)
    found = corner_of(step)
    assert found is not None
    assert found.corner == corner


def test_no_corner_is_assigned_where_the_step_does_not_determine_one() -> None:
    # Ridges have one corner per mechanism, and a step has none; a transform needs a velocity.
    for tectonic_class in (TectonicClass.OSR, TectonicClass.OTF):
        assert corner_of(ClassLength(tectonic_class=tectonic_class, length_km=1.0)) is None


@pytest.mark.parametrize("region_id", REGION_IDS)
def test_recorded_lengths_belong_to_the_committed_polygon(region_id: str) -> None:
    assert polygon_sha256(_region(region_id)) == REGION_TECTONICS[region_id].polygon_sha256


@pytest.mark.parametrize("region_id", REGION_IDS)
def test_the_declaration_does_not_depend_on_the_cutoff(region_id: str) -> None:
    # True by construction: the tables are constants. It says nothing about how the rule was
    # chosen; it fails if somebody makes a value depend on the cutoff.
    region = _region(region_id)
    then = declare_tail(region, BEFORE_GORKHA)
    now = declare_tail(region, CUTOFF_2022)
    assert then.primary == now.primary
    assert then.alternatives == now.alternatives
    assert all(s.usable_from <= BEFORE_GORKHA for s in then.sources)


def test_a_cutoff_before_the_corner_paper_is_refused() -> None:
    with pytest.raises(TailSourceLeakageError, match="bird-kagan-2004"):
        declare_tail(_region("turkiye-eaf"), datetime(2004, 6, 1, tzinfo=UTC))


def test_a_cutoff_before_the_plate_model_names_every_late_source() -> None:
    with pytest.raises(TailSourceLeakageError) as excinfo:
        declare_tail(_region("nepal-himalaya"), datetime(2003, 1, 1, tzinfo=UTC))
    for key in ("bird-2003-pb2002", "bird-kagan-2004", "werner-2009-tapered-etas"):
        assert key in str(excinfo.value)


def test_the_dating_check_is_half_open_at_the_boundary() -> None:
    latest = max(s.usable_from for s in declare_tail(_region("california"), CUTOFF_2022).sources)
    declare_tail(_region("california"), latest)  # published period ends exactly at the cutoff
    with pytest.raises(TailSourceLeakageError):
        declare_tail(_region("california"), latest - timedelta(microseconds=1))


def test_a_source_published_after_the_cutoff_is_refused_whatever_it_says() -> None:
    late = TailSource(
        key="written-after-the-event",
        citation="any estimate published once the scored earthquake was known",
        published="2023-06",
        published_before=datetime(2023, 7, 1, tzinfo=UTC),
        read_from=("https://example.org/",),
        retrieved_at=datetime(2026, 12, 24, tzinfo=UTC),
    )
    with pytest.raises(TailSourceLeakageError, match="written-after-the-event"):
        assert_sources_precede((SOURCES["bird-kagan-2004"], late), CUTOFF_2022)
    assert_sources_precede((late,), datetime(2023, 7, 1, tzinfo=UTC))


@pytest.mark.parametrize("region_id", REGION_IDS)
def test_a_corner_from_a_late_source_is_refused_by_the_declaration(
    region_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    late = TailSource(
        key="written-after-the-event",
        citation="any estimate published once the scored earthquake was known",
        published="2023-06",
        published_before=datetime(2023, 7, 1, tzinfo=UTC),
        read_from=("https://example.org/",),
        retrieved_at=datetime(2026, 12, 24, tzinfo=UTC),
    )
    monkeypatch.setitem(SOURCES, late.key, late)
    monkeypatch.setitem(
        CLASS_CORNERS,
        TectonicClass.CCB,
        CLASS_CORNERS[TectonicClass.CCB].model_copy(update={"source": late.key}),
    )
    with pytest.raises(TailSourceLeakageError, match="written-after-the-event"):
        declare_tail(_region(region_id), CUTOFF_2022)
    declare_tail(_region(region_id), datetime(2023, 7, 1, tzinfo=UTC))


def test_a_source_read_from_a_later_copy_is_dated_by_the_copy() -> None:
    # The plate model is from 2003, but the copy that was read is a June 2014 mirror said to
    # carry "very minor updates". Until the original is read, the mirror's date is the date.
    plates = SOURCES["bird-2003-pb2002"]
    assert plates.published_before == datetime(2003, 3, 15, tzinfo=UTC)
    assert plates.usable_from == datetime(2014, 7, 1, tzinfo=UTC)
    assert SOURCES["bird-kagan-2004"].usable_from == datetime(2005, 1, 1, tzinfo=UTC)
    with pytest.raises(TailSourceLeakageError, match="read from a copy dated before 2014-07-01"):
        declare_tail(_region("nepal-himalaya"), datetime(2014, 6, 30, tzinfo=UTC))
    declare_tail(_region("nepal-himalaya"), datetime(2014, 7, 1, tzinfo=UTC))
    with pytest.raises(ValueError, match="before the publication"):
        TailSource(
            key="k",
            citation="c",
            published="2010",
            published_before=datetime(2011, 1, 1, tzinfo=UTC),
            copy_dated_before=datetime(2009, 1, 1, tzinfo=UTC),
            read_from=("https://example.org/",),
            retrieved_at=datetime(2026, 12, 24, tzinfo=UTC),
        )


def test_a_naive_cutoff_is_refused() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        assert_sources_precede(tuple(SOURCES.values()), datetime(2022, 1, 1))  # noqa: DTZ001


def test_a_region_with_no_recorded_lengths_is_refused() -> None:
    other = _region("nepal-himalaya").model_copy(update={"id": "somewhere-else"})
    with pytest.raises(UnknownRegionTectonicsError, match="no PB2002 class lengths"):
        declare_tail(other, CUTOFF_2022)


def test_a_redrawn_polygon_is_refused() -> None:
    region = _region("turkiye-eaf")
    moved = region.model_copy(update={"polygon": (*region.polygon[:-1], (35.4, 38.0))})
    with pytest.raises(UnknownRegionTectonicsError, match="polygon"):
        declare_tail(moved, CUTOFF_2022)


# ---------------------------------------------------------------------- the declaration
def test_the_declaration_is_a_corner_not_a_maximum() -> None:
    declaration = declare_tail(_region("turkiye-eaf"), CUTOFF_2022)
    assert declaration.primary.kind == "tapered"
    assert declaration.primary.label == PRIMARY
    assert [law.label for law in declaration.alternatives] == [
        NONE, CORNER_LOWER, CORNER_UPPER, SMALLEST_CLASS, LARGEST_CLASS, EVENT_WEIGHTED,
        WITHOUT_ASSAM, SINGLE_TRANSFORM, TRUNCATED,
    ]  # fmt: skip
    assert declaration.primary.admits(9.5)
    truncated = declaration.alternatives[-1]
    assert truncated.m_max == CLASS_CORNERS[TectonicClass.CCB].corner
    assert truncated.admits(8.46)
    assert not truncated.admits(8.47)


def test_a_larger_event_contradicts_only_the_bounded_alternative() -> None:
    declaration = declare_tail(_region("nepal-himalaya"), CUTOFF_2022)
    assert declaration.largest_corner == CLASS_CORNERS[TectonicClass.CCB].corner
    assert declaration.contradicted_by(7.8) == ()
    assert declaration.contradicted_by(9.1) == (TRUNCATED,)
    # Above every corner the primary law still gives a probability, and it is not zero.
    above = float(declaration.primary.survival(9.1, beta=NEPAL["beta"], m_lower=NEPAL["m_lower"]))
    assert 0.0 < above < 1e-8


def test_class_weights_are_length_shares() -> None:
    weights = dict(declare_tail(_region("turkiye-eaf"), CUTOFF_2022).class_weights)
    assert sum(weights.values()) == pytest.approx(1.0)
    assert weights[TectonicClass.CCB] == pytest.approx(361.9 / 744.1)
    assert weights[TectonicClass.CTF] == pytest.approx(303.0 / 744.1)
    nepal = declare_tail(_region("nepal-himalaya"), CUTOFF_2022)
    assert nepal.class_weights == ((TectonicClass.CCB, 1.0),)
    assert nepal.unassigned_length_share == 0.0


def _law(declaration: TailDeclaration, label: str) -> MagnitudeLaw:
    return next(law for law in declaration.laws() if law.label == label)


def test_california_uses_the_medium_velocity_transform_corner() -> None:
    california = declare_tail(_region("california"), CUTOFF_2022)
    weights = dict(california.class_weights)
    assert weights[TectonicClass.OTF] == pytest.approx(55.9 / 1678.2)
    assert california.unassigned_length_share == pytest.approx(0.0, abs=1e-12)
    assert min(c.corner for c in california.primary.components) == 6.55
    assert sum(weights.values()) == pytest.approx(1.0)


def test_a_class_without_a_corner_is_dropped_and_the_dropped_share_reported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    recorded = REGION_TECTONICS["california"]
    no_velocity = tuple(x.model_copy(update={"velocity_mm_a": None}) for x in recorded.lengths)
    monkeypatch.setitem(
        REGION_TECTONICS, "california", recorded.model_copy(update={"lengths": no_velocity})
    )
    california = declare_tail(_region("california"), CUTOFF_2022)
    assert TectonicClass.OTF not in dict(california.class_weights)
    assert california.unassigned_length_share == pytest.approx(55.9 / 1678.2)
    assert sum(w for _, w in california.class_weights) == pytest.approx(1.0)


def test_the_assam_alternative_lowers_only_the_convergent_corner() -> None:
    nepal = _law(declare_tail(_region("nepal-himalaya"), CUTOFF_2022), WITHOUT_ASSAM)
    assert [c.corner for c in nepal.components] == [pytest.approx(7.96)]
    declaration = declare_tail(_region("turkiye-eaf"), CUTOFF_2022)
    law = _law(declaration, WITHOUT_ASSAM)
    assert [c.corner for c in law.components] == pytest.approx([7.96, 8.01, 7.64])
    assert [c.weight for c in law.components] == [c.weight for c in declaration.primary.components]
    # It reaches below the published lower limit, which is why corner-lower did not cover it.
    assert nepal.components[0].corner < CLASS_CORNERS[TectonicClass.CCB].lower


def test_the_event_weighted_alternative_uses_published_events_per_km() -> None:
    law = _law(declare_tail(_region("turkiye-eaf"), CUTOFF_2022), EVENT_WEIGHTED)
    per_km = (259.4 / 12516, 198.5 / 19375, 285.9 / 18126 * (1.13 / 3.5) ** 0.65)
    shares = np.array([361.9, 303.0, 79.2]) * per_km
    assert [c.weight for c in law.components] == pytest.approx(list(shares / shares.sum()))
    assert [c.weight for c in law.components] == pytest.approx([0.669, 0.277, 0.053], abs=1e-3)


def test_the_single_transform_corner_needs_a_transform() -> None:
    law = _law(declare_tail(_region("turkiye-eaf"), CUTOFF_2022), SINGLE_TRANSFORM)
    assert [(c.weight, c.corner) for c in law.components] == [(1.0, 8.01)]
    nepal = declare_tail(_region("nepal-himalaya"), CUTOFF_2022)
    assert SINGLE_TRANSFORM not in [x.label for x in nepal.laws()]


def test_nepal_has_five_distinct_bounded_laws() -> None:
    laws = declare_tail(_region("nepal-himalaya"), CUTOFF_2022).laws()
    bounded = {(x.kind, x.m_max, x.components) for x in laws if x.kind != "unbounded"}
    assert len([x for x in laws if x.kind != "unbounded"]) == 8
    assert len(bounded) == 5


def test_law_validation() -> None:
    with pytest.raises(ValueError, match="m_max"):
        MagnitudeLaw(label="x", kind="truncated")
    with pytest.raises(ValueError, match="m_max"):
        MagnitudeLaw(label="x", kind="unbounded", m_max=8.0)
    with pytest.raises(ValueError, match="components"):
        MagnitudeLaw(label="x", kind="tapered")
    with pytest.raises(ValueError, match="sum to 1"):
        MagnitudeLaw(
            label="x",
            kind="tapered",
            components=(
                TaperComponent(weight=0.5, corner=8.0),
                TaperComponent(weight=0.4, corner=9.0),
            ),
        )


# ---------------------------------------------------------------------- the arithmetic
def test_unbounded_factor_is_the_textbook_one_and_diverges_at_alpha_equals_beta() -> None:
    assert UNBOUNDED.productivity_factor(1.5, beta=2.0, m_lower=4.0) == pytest.approx(4.0)
    assert math.isinf(UNBOUNDED.productivity_factor(2.0, beta=2.0, m_lower=4.0))
    assert math.isinf(UNBOUNDED.productivity_factor(2.5, beta=2.0, m_lower=4.0))


def test_truncated_factor_matches_a_direct_integral_and_tends_to_the_unbounded_one() -> None:
    alpha, beta, m_lower, m_max = 1.6, 2.1, 4.25, 8.05
    law = MagnitudeLaw(label="c", kind="truncated", m_max=m_max)
    x = np.linspace(0.0, m_max - m_lower, 400_001)
    density = beta * np.exp(-beta * x) / (1.0 - math.exp(-beta * (m_max - m_lower)))
    direct = float(np.sum((np.exp(alpha * x) * density)[:-1]) * (x[1] - x[0]))
    assert law.productivity_factor(alpha, beta=beta, m_lower=m_lower) == pytest.approx(
        direct, rel=1e-4
    )
    far = MagnitudeLaw(label="c", kind="truncated", m_max=40.0)
    assert far.productivity_factor(alpha, beta=beta, m_lower=m_lower) == pytest.approx(
        beta / (beta - alpha), rel=1e-6
    )
    # finite even where the unbounded expectation is not
    assert math.isfinite(law.productivity_factor(2.5, beta=beta, m_lower=m_lower))
    assert law.productivity_factor(beta, beta=beta, m_lower=m_lower) == pytest.approx(
        beta * (m_max - m_lower) / (1.0 - math.exp(-beta * (m_max - m_lower)))
    )


@pytest.mark.parametrize(
    ("alpha", "beta", "m_lower", "corner"),
    [(1.6422, 2.0895, 4.25, 8.46), (1.3098, 2.3549, 4.35, 8.46), (1.0, 2.3, 2.65, 8.01)],
)
def test_tapered_ratio_matches_the_closed_form(
    alpha: float, beta: float, m_lower: float, corner: float
) -> None:
    # n_taper / n_unbounded = 1 - (alpha / beta) e^eps eps^s Gamma(1 - s, eps),
    # s = (beta - alpha) / (1.5 ln 10), eps = 10 ** (1.5 (m_lower - corner)); valid for 0 < s < 1.
    s = (beta - alpha) / (1.5 * math.log(10.0))
    eps = 10.0 ** (1.5 * (m_lower - corner))
    closed = 1.0 - (alpha / beta) * math.exp(eps) * eps**s * gammaincc(1.0 - s, eps) * gamma(
        1.0 - s
    )
    got = _taper(corner).branching_ratio(
        alpha, beta=beta, m_lower=m_lower, unbounded_branching_ratio=1.0
    )
    assert got == pytest.approx(closed, abs=1e-8)


def test_a_distant_corner_changes_nothing_and_a_mixture_is_linear() -> None:
    alpha, beta, m_lower = 1.6, 2.1, 4.25
    # The approach is slow, as eps**s: a corner at M 14 still removes 0.6 % at these values.
    assert _taper(40.0).productivity_factor(alpha, beta=beta, m_lower=m_lower) == pytest.approx(
        beta / (beta - alpha), rel=1e-6
    )
    assert _taper(14.0).productivity_factor(alpha, beta=beta, m_lower=m_lower) == pytest.approx(
        0.9936 * beta / (beta - alpha), rel=1e-4
    )
    mixture = MagnitudeLaw(
        label="m",
        kind="tapered",
        components=(
            TaperComponent(weight=0.3, corner=7.64),
            TaperComponent(weight=0.7, corner=8.46),
        ),
    )
    parts = 0.3 * _taper(7.64).productivity_factor(
        alpha, beta=beta, m_lower=m_lower
    ) + 0.7 * _taper(8.46).productivity_factor(alpha, beta=beta, m_lower=m_lower)
    assert mixture.productivity_factor(alpha, beta=beta, m_lower=m_lower) == pytest.approx(
        parts, rel=1e-9
    )


def test_branching_ratio_needs_a_finite_unbounded_starting_point() -> None:
    with pytest.raises(ValueError, match="alpha >= beta"):
        _taper(8.0).branching_ratio(2.2, beta=2.0, m_lower=4.0, unbounded_branching_ratio=1.0)


def test_survival_at_the_corner_is_the_gr_rate_over_e() -> None:
    beta, m_lower, corner = 2.1, 4.25, 8.01
    eps = 10.0 ** (1.5 * (m_lower - corner))
    at_corner = float(_taper(corner).survival(corner, beta=beta, m_lower=m_lower))
    assert at_corner == pytest.approx(math.exp(-beta * (corner - m_lower)) * math.exp(eps - 1.0))
    assert float(_taper(corner).survival(3.0, beta=beta, m_lower=m_lower)) == 1.0
    assert float(_taper(corner).survival(9.5, beta=beta, m_lower=m_lower)) > 0.0


def test_bin_probabilities_agree_with_the_adapter_for_the_laws_it_already_has() -> None:
    beta, m_lower = 2.0895, 4.25
    edges = tuple(round(4.6 + 0.1 * i, 6) for i in range(44))  # 4.6 ... 8.9, last bin open
    np.testing.assert_allclose(
        UNBOUNDED.bin_probabilities(edges, beta=beta, m_lower=m_lower),
        gr_bin_probabilities(beta, m_lower, edges, None),
        rtol=1e-12,
    )
    capped = MagnitudeLaw(label="c", kind="truncated", m_max=8.05)
    np.testing.assert_allclose(
        capped.bin_probabilities(edges, beta=beta, m_lower=m_lower),
        gr_bin_probabilities(beta, m_lower, edges, 8.05),
        rtol=1e-9,
        atol=1e-18,
    )
    tapered = _taper(8.46).bin_probabilities(edges, beta=beta, m_lower=m_lower)
    assert np.all(tapered > 0.0)
    assert tapered.sum() == pytest.approx(
        float(_taper(8.46).survival(edges[0], beta=beta, m_lower=m_lower))
    )


@pytest.mark.parametrize(
    "law",
    [
        UNBOUNDED,
        MagnitudeLaw(label="c", kind="truncated", m_max=6.0),
        _taper(6.0),
        MagnitudeLaw(
            label="m",
            kind="tapered",
            components=(
                TaperComponent(weight=0.4, corner=5.5),
                TaperComponent(weight=0.6, corner=6.5),
            ),
        ),
    ],
)
def test_synthetic_draws_follow_the_law_and_recover_beta(law: MagnitudeLaw) -> None:
    # SYNTHETIC: corners far below any real one so the tail is populated at this sample size.
    beta, m_lower, n = 2.0, 4.0, 200_000
    draws = law.sample(n, beta=beta, m_lower=m_lower, rng=np.random.default_rng(20261224))
    assert draws.min() >= m_lower
    for m in (4.5, 5.0, 5.5, 5.9):
        expected = float(law.survival(m, beta=beta, m_lower=m_lower))
        tolerance = 5.0 * math.sqrt(expected * (1.0 - expected) / n)
        assert float(np.mean(draws >= m)) == pytest.approx(expected, abs=tolerance)
    assert law.refit_beta(draws, m_lower=m_lower) == pytest.approx(
        beta, abs=5.0 * beta / math.sqrt(n)
    )
    if law.m_max is not None:
        assert draws.max() <= law.m_max


def test_the_sampler_accepts_the_legacy_generator_the_etas_package_uses() -> None:
    draws = _taper(6.0).sample(1000, beta=2.0, m_lower=4.0, rng=np.random.RandomState(7))
    assert draws.shape == (1000,)
    assert np.all(np.isfinite(draws))


def test_refit_beta_survives_a_magnitude_where_the_taper_underflows() -> None:
    # SYNTHETIC. Two units above the corner the taper is 0 in double precision, but its slope over
    # its value is not: one such event must move beta a little, not destroy the estimate.
    beta, m_lower, corner = 2.0, 4.25, 6.55
    law = _taper(corner)
    draws = law.sample(5000, beta=beta, m_lower=m_lower, rng=np.random.default_rng(3))
    for outlier in (8.55, 9.5):
        assert float(law.survival(outlier, beta=beta, m_lower=m_lower)) == 0.0
        with_outlier = law.refit_beta([*draws, outlier], m_lower=m_lower)
        # The outlier adds x - 1/(beta + hazard) < x to a score whose slope is about n / beta**2.
        assert law.refit_beta(draws, m_lower=m_lower) > with_outlier
        assert with_outlier == pytest.approx(
            law.refit_beta(draws, m_lower=m_lower),
            abs=1.2 * beta**2 * (outlier - m_lower) / draws.size,
        )
    mixture = MagnitudeLaw(
        label="m",
        kind="tapered",
        components=(
            TaperComponent(weight=0.5, corner=5.5),
            TaperComponent(weight=0.5, corner=corner),
        ),
    )
    assert mixture.refit_beta([*draws, 8.55], m_lower=m_lower) > 1.0


def test_refit_beta_refuses_what_it_cannot_estimate() -> None:
    assert UNBOUNDED.refit_beta([4.5, 5.0, 5.5], m_lower=4.0) == pytest.approx(1.0)
    with pytest.raises(ValueError, match="above m_max"):
        MagnitudeLaw(label="c", kind="truncated", m_max=6.0).refit_beta([4.5, 6.5], m_lower=4.0)
    with pytest.raises(ValueError, match="at or above m_lower"):
        UNBOUNDED.refit_beta([3.5, 4.5], m_lower=4.0)


# ---------------------------------------------------------------------- stored fits
def test_a_hard_bound_at_m8_reproduces_the_independently_derived_ratio() -> None:
    # Two derivations made before this module existed put the Turkiye branching ratio under a cap
    # at M 8.0 (upper bin edge 8.05) at 0.853, and 18 % of the unbounded ratio above that edge.
    cap = MagnitudeLaw(label="cap", kind="truncated", m_max=8.05)
    ratio = cap.branching_ratio(
        TURKIYE["alpha"],
        beta=TURKIYE["beta"],
        m_lower=TURKIYE["m_lower"],
        unbounded_branching_ratio=TURKIYE["branching_ratio"],
    )
    assert ratio == pytest.approx(0.853, abs=5e-4)
    above = math.exp(-(TURKIYE["beta"] - TURKIYE["alpha"]) * (8.05 - TURKIYE["m_lower"]))
    assert above == pytest.approx(0.18, abs=5e-3)


@pytest.mark.parametrize(
    ("region_id", "fit", "expected"),
    [
        (
            "turkiye-eaf",
            TURKIYE,
            {PRIMARY: 0.8884, NONE: 1.0438, CORNER_LOWER: 0.8665, CORNER_UPPER: 0.9133,
             SMALLEST_CLASS: 0.8468, LARGEST_CLASS: 0.9073, EVENT_WEIGHTED: 0.8956,
             WITHOUT_ASSAM: 0.8718, SINGLE_TRANSFORM: 0.8768, TRUNCATED: 0.8851},
        ),
        (
            "nepal-himalaya",
            NEPAL,
            {PRIMARY: 0.6823, NONE: 0.6891, CORNER_LOWER: 0.6789, CORNER_UPPER: 0.6836,
             SMALLEST_CLASS: 0.6823, LARGEST_CLASS: 0.6823, EVENT_WEIGHTED: 0.6823,
             WITHOUT_ASSAM: 0.6776, TRUNCATED: 0.6797},
        ),
    ],
)  # fmt: skip
def test_branching_ratio_under_every_declared_law(
    region_id: str, fit: dict[str, float], expected: dict[str, float]
) -> None:
    rows = declare_tail(_region(region_id), CUTOFF_2022).sensitivity(
        alpha=fit["alpha"],
        beta=fit["beta"],
        m_lower=fit["m_lower"],
        unbounded_branching_ratio=fit["branching_ratio"],
    )
    assert [row.is_primary for row in rows] == [True] + [False] * (len(expected) - 1)
    got = {row.label: row.branching_ratio for row in rows}
    assert got == pytest.approx(expected, abs=5e-5)
    assert got[NONE] == pytest.approx(fit["branching_ratio"], rel=1e-12)
    assert all(value < got[NONE] for label, value in got.items() if label != NONE)
    by_label = {row.label: dict(row.exceedance) for row in rows}
    assert by_label[TRUNCATED][8.5] == 0.0
    assert 0.0 < by_label[PRIMARY][9.0] < by_label[NONE][9.0]


def test_sensitivity_reports_a_divergent_expectation_as_null() -> None:
    rows = declare_tail(_region("nepal-himalaya"), CUTOFF_2022).sensitivity(
        alpha=2.5, beta=2.3, m_lower=4.35, unbounded_branching_ratio=None
    )
    by_label = {row.label: row for row in rows}
    assert by_label[NONE].productivity_factor is None
    assert by_label[PRIMARY].productivity_factor is not None
    assert all(row.branching_ratio is None for row in rows)


# ---------------------------------------------------------------------- reaching the simulator
def _table(
    law: MagnitudeLaw, *, beta: float, m_lower: float, width: float, top: float
) -> tuple[np.ndarray, np.ndarray]:
    centres = m_lower + width / 2.0 + width * np.arange(round((top - m_lower) / width))
    return centres, law.binned_cdf(centres, beta=beta, m_lower=m_lower, bin_width=width)


def test_binned_cdf_is_the_law_on_bins_and_closes_at_one() -> None:
    beta, m_lower = 2.0895, 4.25
    law = declare_tail(_region("turkiye-eaf"), CUTOFF_2022).primary
    centres, cdf = _table(law, beta=beta, m_lower=m_lower, width=0.1, top=11.05)
    assert cdf[-1] == 1.0
    assert np.all(np.diff(cdf) >= 0.0)
    edges = tuple(float(c) - 0.05 for c in centres)
    np.testing.assert_allclose(
        np.diff(np.append(0.0, cdf)),
        law.bin_probabilities(edges, beta=beta, m_lower=m_lower),
        rtol=0.0,
        atol=1e-12,
    )
    # what is folded into the last bin is nothing a double can see
    assert float(law.survival(centres[-1] - 0.05, beta=beta, m_lower=m_lower)) == 0.0
    with pytest.raises(ValueError, match="start at m_lower"):
        law.binned_cdf(centres + 0.1, beta=beta, m_lower=m_lower, bin_width=0.1)
    with pytest.raises(ValueError, match="one bin width apart"):
        law.binned_cdf(centres[::2], beta=beta, m_lower=m_lower, bin_width=0.1)
    with pytest.raises(ValueError, match="at least two"):
        law.binned_cdf(centres[:1], beta=beta, m_lower=m_lower, bin_width=0.1)


@pytest.mark.parametrize(("width", "tolerance"), [(0.1, 3e-3), (0.01, 3e-5)])
def test_a_fine_table_carries_the_same_productivity_as_the_continuous_law(
    width: float, tolerance: float
) -> None:
    # Magnitudes drawn from a table sit at bin centres, which moves E[exp(alpha (M - m_lower))].
    # At the catalogue's 0.1 the shift is about 0.2 %; at 0.01 it is about 0.002 %.
    alpha, beta, m_lower = TURKIYE["alpha"], TURKIYE["beta"], TURKIYE["m_lower"]
    law = declare_tail(_region("turkiye-eaf"), CUTOFF_2022).primary
    centres, cdf = _table(law, beta=beta, m_lower=m_lower, width=width, top=11.05)
    mass = np.diff(np.append(0.0, cdf))
    binned = float(np.sum(mass * np.exp(alpha * (centres - m_lower))))
    continuous = law.productivity_factor(alpha, beta=beta, m_lower=m_lower)
    assert binned > continuous
    assert binned == pytest.approx(continuous, rel=tolerance)
    if width == 0.1:
        assert binned != pytest.approx(continuous, rel=1e-3)


def test_the_pinned_etas_package_draws_from_a_table_built_from_the_law() -> None:
    # ADR-0080 "What acceptance needs": the package's continuation simulator takes a magnitude law
    # as a table (``mfd_zones`` with ``zones_from_latlon``). SYNTHETIC draws; corners far below
    # any real one so the tail is populated at this sample size.
    parameters = inspect.signature(etas_simulation.simulate_catalog_continuation).parameters
    assert "mfd_zones" in parameters
    assert "zones_from_latlon" in parameters

    beta, m_lower, n = 2.0, 4.0, 100_000
    law = MagnitudeLaw(
        label="m",
        kind="tapered",
        components=(
            TaperComponent(weight=0.4, corner=5.5),
            TaperComponent(weight=0.6, corner=6.5),
        ),
    )
    centres, cdf = _table(law, beta=beta, m_lower=m_lower, width=0.1, top=9.0)
    table = pd.DataFrame([cdf], index=[0], columns=centres)
    state = np.random.get_state()  # the package draws from the legacy global RNG
    try:
        np.random.seed(20261224)
        draws = np.asarray(simulate_magnitudes_from_zone(np.zeros(n, dtype=int), table))
    finally:
        np.random.set_state(state)
    assert draws.shape == (n,)
    assert set(np.round(draws, 6)) <= set(np.round(centres, 6))
    for m in (4.5, 5.0, 5.5, 6.0):
        expected = float(law.survival(m, beta=beta, m_lower=m_lower))
        tolerance = 5.0 * math.sqrt(expected * (1.0 - expected) / n)
        assert float(np.mean(draws >= m)) == pytest.approx(expected, abs=tolerance)

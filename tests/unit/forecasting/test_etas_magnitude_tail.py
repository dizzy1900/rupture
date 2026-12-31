"""The tapered magnitude law as an option in both ETAS programs (ADR-0100, proposed).

Every catalogue here is SYNTHETIC except in the tests of the adapter, which issue from the committed
California fixture and score nothing. The evidence is made by ``rupture.pipelines.etas_tail_check``
at the sizes its plan declares; the tests run its checks where they take seconds.
"""

from __future__ import annotations

import inspect
import json
import math
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import numpy as np
import pytest
from scipy import integrate

from rupture.adapters.forecasting import etas_batch as sim
from rupture.adapters.forecasting import etas_expected as ee
from rupture.adapters.forecasting.etas_bounded import BoundedETAS
from rupture.adapters.forecasting.etas_mizrahi import CalculatedCounts, MizrahiETAS
from rupture.domain import HELMSTETTER_2006, Catalog, FitResult, Region
from rupture.domain.magnitude_law import MagnitudeLaw
from rupture.pipelines import etas_batch_check as base
from rupture.pipelines import etas_tail_check as check
from rupture.pipelines.run_forecast import NEW_FORECASTS, issue_forecast
from tests.unit.forecasting.conftest import FIT_CUTOFF, HORIZON

EVIDENCE = Path("docs/evidence/magnitude_taper_synthetic.json")
LOW = check.taper((0.5, 6.5), (0.5, 7.5))
OTHERS = (
    MagnitudeLaw(label="none", kind="unbounded"),
    MagnitudeLaw(label="cut", kind="truncated", m_max=8.0),
)


def law_of(bed: str) -> ee.TriggeringLaw:
    return check.triggering_law(check.problem_of(bed).law)


# ------------------------------------------------------------------ the law itself
@pytest.mark.parametrize("bed", check.BEDS)
def test_exponent_and_hazard_are_those_of_the_formula(bed: str) -> None:
    law, tail = check.problem_of(bed).law, check.tail_of(bed)
    x = np.linspace(0.0, 3.0, 301)
    pairs = check.pairs_of(tail)
    survival = check.survival_directly(x, pairs, law.beta, law.m0)
    exponent = tail.exponent(x, beta=law.beta, m_lower=law.m0)
    assert np.exp(-exponent) == pytest.approx(survival, rel=1e-11, abs=1e-300)
    assert np.exp(-exponent) == pytest.approx(
        tail.survival(law.m0 + x, beta=law.beta, m_lower=law.m0), rel=1e-11, abs=1e-300
    )
    seen = survival > 1e-200
    density = check.density_directly(x, pairs, law.beta, law.m0)
    hazard = tail.hazard(x, beta=law.beta, m_lower=law.m0)
    assert hazard[seen] == pytest.approx(density[seen] / survival[seen], rel=1e-9)


@pytest.mark.parametrize("bed", check.BEDS)
def test_magnitudes_are_the_inverse_of_the_law(bed: str) -> None:
    result = check.check_d1(bed)
    assert result["passed"], result


def test_the_draw_follows_the_law_and_not_a_near_one() -> None:
    law = check.problem_of("turkiye").law
    edges, want = check.bins_for(law, check.pairs_of(check.tail_of("turkiye")), 2_000_000)
    right = check.chi_square(law, edges, want, check.DRAW_SEED, 2_000_000)
    assert right["p"] >= check.P_LIMIT
    unbounded = replace(law, magnitude_tail=None)
    assert check.chi_square(unbounded, edges, want, check.DRAW_SEED, 2_000_000)["p"] < 1e-8


# ------------------------------------------------------------------ the calculation
@pytest.mark.parametrize("bed", check.BEDS)
def test_branching_ratio_and_its_split_against_quadrature(bed: str) -> None:
    law = law_of(bed)
    pairs = check.pairs_of(check.tail_of(bed))

    def offspring(x: float) -> float:
        density = check.density_directly(np.array([x]), pairs, law.beta, law.m0)[0]
        return float(law.kappa0 * math.exp(law.alpha * x) * density)

    top = max(c for _, c in pairs) - law.m0 + 1.3
    whole = integrate.quad(offspring, 0.0, top, epsabs=0.0, epsrel=1e-12, limit=400)[0]
    assert law.branching_ratio == pytest.approx(whole, rel=1e-10)
    above = integrate.quad(offspring, 2.0, top, epsabs=0.0, epsrel=1e-12, limit=400)[0]
    assert law.branching_share_above(law.m0 + 2.0) == pytest.approx(above / whole, rel=1e-9)
    assert law.branching_share_above(law.m0) == 1.0
    assert law.branching_share_above(12.0) == 0.0
    assert law.productivity_tail_index is None
    assert law.regional_tail_index is None


def test_published_branching_ratios() -> None:
    result = check.check_i1()
    assert result["passed"], result


@pytest.mark.parametrize("bed", check.BEDS)
def test_later_generations_against_a_real_frequency_inversion(bed: str) -> None:
    result = check.check_i2(bed)
    assert result["passed"], result


def test_a_far_corner_is_the_unbounded_law() -> None:
    far = check.far_corner(base.THRUST, 4.4, 60.0).triggered
    assert far == pytest.approx(check.far_corner(base.THRUST, 4.4, None).triggered, rel=1e-9)


def test_alpha_above_beta_is_calculated_only_under_a_taper() -> None:
    law = check.problem_of("above").law
    assert law.alpha > law.beta
    assert law_of("above").branching_ratio == pytest.approx(0.6)
    assert law.variance_finite
    with pytest.raises(ee.InfiniteMeanError):
        replace(law_of("above"), magnitude_tail=None)


def test_the_record_names_the_taper() -> None:
    d = check.expected(check.problem_of("low")).diagnostics
    assert d.magnitude_tail == "synthetic: tapered, corner (weight) 6.5 (0.5000), 7.5 (0.5000)"
    assert d.m_max_upper is None
    assert check.expected(base._sequence()).diagnostics.magnitude_tail is None


# ------------------------------------------------------------------ the simulator
def test_simulated_counts_agree_with_the_calculation() -> None:
    """A thirtieth of the declared size; the unbounded law is far off even here."""
    parts = [check.simulate_part("low", i, scale=1 / 30) for i in range(2)]
    found = check.compare_means("low", parts)
    assert found["passed"], found["right"]
    assert found["controls"]["unbounded law"]["below_limit"] > 0


def test_same_seed_same_bytes_however_it_is_cut() -> None:
    problem = check.problem_of("low")
    whole = check.table_of(problem, 300, 7)
    whole = whole.take(np.lexsort((whole.event_id, whole.catalog)))
    for options in ({"batch_size": 7}, {"max_live_events": 200}):
        other = check.table_of(problem, 300, 7, **options)
        other = other.take(np.lexsort((other.event_id, other.catalog)))
        assert check.digest(other) == check.digest(whole)


def test_the_fingerprint_knows_the_taper_and_is_unchanged_without_one() -> None:
    low = check.problem_of("low")
    higher = replace(low, law=replace(low.law, magnitude_tail=check.taper((1.0, 7.5))))
    plain = replace(low, law=replace(low.law, magnitude_tail=None))
    assert len({p.fingerprint() for p in (low, higher, plain)}) == 3
    # computed on origin/main at 0a38849, before the option existed
    before = "bab35d72113ad209a46a5737021053134a7916c15c055aab6bdceb8a610b4e52"
    assert base._sequence().fingerprint() == before


# ------------------------------------------------------------------ what is refused
@pytest.mark.parametrize("tail", OTHERS)
def test_only_a_taper_is_accepted(tail: MagnitudeLaw) -> None:
    with pytest.raises(ee.UnsupportedTailError, match="not a taper"):
        replace(law_of("low"), magnitude_tail=tail)
    with pytest.raises(ValueError, match="not a taper"):
        replace(check.problem_of("low").law, magnitude_tail=tail)


@pytest.mark.parametrize("corner", [4.0, 4.25])
def test_a_corner_at_or_below_the_smallest_magnitude(corner: float) -> None:
    tail = check.taper((0.9, 7.0), (0.1, corner))
    with pytest.raises(ee.UnsupportedTailError, match=r"above 4\.25"):
        replace(law_of("low"), magnitude_tail=tail)
    with pytest.raises(ValueError, match=r"above 4\.25"):
        replace(check.problem_of("low").law, magnitude_tail=tail)


def test_a_taper_with_a_maximum_magnitude() -> None:
    with pytest.raises(ee.UnsupportedTailError, match="two laws"):
        replace(law_of("low"), x_max=4.0)
    with pytest.raises(ValueError, match="two laws"):
        replace(check.problem_of("low").law, m_upper=8.0)
    with pytest.raises(ValueError, match="two laws"):
        MizrahiETAS(m_max=8.0, magnitude_tail=LOW)
    with pytest.raises(ValueError, match="two laws"):
        BoundedETAS(m_max=8.0, magnitude_tail=LOW)


def test_etas_i_weights() -> None:
    weighted = base._uniform_weight()
    with pytest.raises(ValueError, match="ETAS-I source weights"):
        replace(weighted, law=check.tapered(weighted.law, LOW))
    law = check.problem_of("low").law
    with pytest.raises(ee.UnsupportedTailError, match="ETAS-I source weights"):
        ee.expected_triggered_counts(
            check.parameters_of(law),
            ee.SourceTable.from_columns(
                [base.ISSUE - timedelta(days=1)], [38.0], [37.0], [6.0], [1.2]
            ),
            base._sequence().lattice,
            base.ISSUE,
            timedelta(days=1),
            m_ref=4.3,
            delta_m=0.1,
            magnitude_tail=LOW,
        )
    with pytest.raises(ValueError, match="ETAS-I source weights"):
        MizrahiETAS(incompleteness=HELMSTETTER_2006, magnitude_tail=LOW)


# ------------------------------------------------------------------ the forecast
def test_a_forecast_under_a_taper(
    committed_fit: FitResult, region: Region, fixture_catalog: Catalog, model: MizrahiETAS
) -> None:
    """The fixture's fit at its own cutoff, through the entry point; nothing is scored."""
    tail = check.taper((1.0, 8.01))
    under = MizrahiETAS(auxiliary_years=0.5, magnitude_tail=tail)
    under.load_fit(committed_fit, region)
    grid = issue_forecast(under, fixture_catalog, FIT_CUTOFF, HORIZON, calculated=NEW_FORECASTS)
    plain = issue_forecast(model, fixture_catalog, FIT_CUTOFF, HORIZON, calculated=NEW_FORECASTS)
    tag = f"tapered-{tail.content_hash()[:8]}"
    assert grid.id == f"{plain.id}-{tag}"
    assert grid.model_version == f"{plain.model_version}+{tag}"
    assert "8.01 (1.0000)" in (grid.notes or "")
    assert 0.9 < grid.total_expected() / plain.total_expected() < 1.0
    # the counts are split over magnitudes by the taper: fewer in the highest bin, a fixed law
    counts, others = grid.counts(), plain.counts()
    assert counts[:, -1].sum() / counts.sum() < 0.9 * others[:, -1].sum() / others.sum()
    pmf = tail.bin_probabilities(
        grid.magnitude_bin_edges,
        beta=committed_fit.parameters["beta"],
        m_lower=committed_fit.mc - region.magnitude_bin_width / 2.0,
    )
    assert counts.sum(axis=0) / counts.sum() == pytest.approx(pmf / pmf.sum(), rel=1e-9)

    history = fixture_catalog.earthquakes().before(FIT_CUTOFF).at_least(committed_fit.mc)
    with pytest.raises(ValueError, match="needs calculated counts"):
        under.forecast(history, FIT_CUTOFF, HORIZON, n_simulations=2, seed=1)


def test_nothing_uses_the_taper_unless_asked() -> None:
    for function in (
        MizrahiETAS.__init__,
        ee.expected_triggered_counts,
        ee.TriggeringLaw.from_fit,
        sim.EtasLaw.from_parameters,
        sim.ContinuationProblem.from_issuance,
    ):
        assert inspect.signature(function).parameters["magnitude_tail"].default is None
    assert MizrahiETAS().magnitude_tail is None
    assert "magnitude_tail" not in CalculatedCounts.__dataclass_fields__
    assert "tail" not in Path("src/rupture/commands/forecast.py").read_text(
        encoding="utf-8"
    ).replace("tail index", "").replace("tail_index", "")


# ------------------------------------------------------------------ the evidence
def test_the_committed_evidence_is_the_declared_run() -> None:
    found = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    assert found["seeds"]["simulations"] == check.SEED
    assert {b: r["catalogues"] for b, r in found["S1"].items()} == {
        b: n for b, (n, _) in check.S1_PARTS.items()
    }
    for bed, result in found["S1"].items():
        smallest = min(2.0 * _tail(abs(row["z"])) for row in result["right"]["rows"])
        assert (smallest >= check.P_LIMIT) == result["passed"], bed
    text = Path("docs/adr/0100-tapered-magnitudes-in-the-programs.md").read_text(encoding="utf-8")
    failed = sorted(k for k, passed in found["marks"].items() if not passed)
    for mark in failed:
        assert f"**{mark} failed**" in text


def _tail(z: float) -> float:
    return 0.5 * math.erfc(z / math.sqrt(2.0))

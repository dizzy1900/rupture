"""Attribution, the exploratory comparison's arithmetic and limits, and the SYNTHETIC generator."""

from __future__ import annotations

import inspect
import json
import re
from datetime import UTC, datetime
from itertools import pairwise

import numpy as np
import pytest
from scipy.stats import poisson

from rupture.domain.magnitude_grid import bin_index
from rupture.pipelines import repaired_compare, synthetic_etas
from rupture.pipelines.repaired_baseline import LABELS, SPENT_FROM, attribution, cells
from rupture.pipelines.repaired_compare import (
    THRESHOLDS,
    Targets,
    concentration,
    forecast_sets,
    score,
    sequence_blocks,
    targets,
    windows,
)
from rupture.pipelines.repaired_recovery import (
    BEDS,
    KINDS,
    Bed,
    catalogues,
    low_band_ratio,
    recipe_for,
    simulate,
)
from tests.fixtures.baseline_recipe.loader import load


# ------------------------------------------------------------------ attribution
def test_attribution_closes_on_the_whole_difference() -> None:
    rng = np.random.default_rng(3)
    values = {x: float(v) for x, v in zip(LABELS, rng.normal(size=8), strict=True)}
    a = attribution(values)
    shares = sum(r["mean_over_orders"] for r in a["repairs"].values())
    assert shares == pytest.approx(a["difference"], abs=1e-12)


def test_attribution_of_additive_effects_has_no_interaction() -> None:
    size = {"E": 1.0, "V": -2.0, "A": 0.25}
    values = {x: sum(size[c] for c in x if c != "-") for x in LABELS}
    for name, r in attribution(values)["repairs"].items():
        assert list(r.values()) == pytest.approx([size[name]] * 3)


def test_the_grid_of_fits_is_eight_cells_and_two_arms_per_region_and_cutoff() -> None:
    listed = list(cells())
    assert len(listed) == len(set(listed)) == 40
    assert all(c.cutoff <= SPENT_FROM for c in listed)


# ------------------------------------------------------------------ the spent period
def test_no_window_reaches_the_spent_period() -> None:
    spans = windows()
    assert len(spans) == 85
    assert spans[0][0] == datetime(2015, 1, 1, tzinfo=UTC)
    assert all(a_end == b_start for (_, a_end), (b_start, _) in pairwise(spans))
    assert spans[-1][1] == datetime(2021, 12, 25, tzinfo=UTC) < SPENT_FROM


def test_the_forecast_sets_name_fits_that_exist() -> None:
    known = {(c.region_id, c.cutoff, c.name) for c in cells()}
    for region_id in THRESHOLDS[0].lowest:
        sets = list(forecast_sets(region_id))
        assert len(sets) == len(set(sets))
        assert {(s.region_id, s.cell.cutoff, s.cell.name) for s in sets} <= known
        assert all(s.cell.name == s.label for s in sets)


def test_a_schedule_that_would_reach_it_is_refused(monkeypatch) -> None:
    monkeypatch.setattr(repaired_compare, "N_WINDOWS", 86)
    with pytest.raises(RuntimeError, match="spent"):
        windows()


def test_the_comparison_computes_no_significance_statement() -> None:
    source = inspect.getsource(repaired_compare)
    code = re.sub(r'""".*?"""|#[^\n]*', "", source, flags=re.S)
    banned = (
        r"p_value|pvalue|ttest|t_test|wilcoxon|w_test|bootstrap|confidence|interval|n_test|quantile"
    )
    assert re.findall(banned, code, flags=re.I) == []


# ------------------------------------------------------------------ scoring
def test_the_score_is_the_joint_poisson_log_likelihood_of_the_grid() -> None:
    rng = np.random.default_rng(7)
    rates = rng.gamma(0.5, 0.4, size=(3, 5))
    law = np.array([0.4, 0.2, 0.1])
    t = Targets(
        window=np.array([0, 0, 0, 2]),
        cell=np.array([1, 1, 4, 0]),
        bin=np.array([2, 2, 0, 1]),
        n_outside_cells=0,
    )
    counts = np.zeros((3, 5, 3))
    np.add.at(counts, (t.window, t.cell, t.bin), 1)
    expected = poisson.logpmf(counts, rates[:, :, None] * law).sum(axis=(1, 2))
    np.testing.assert_allclose(score(rates, law, t)["joint"], expected, rtol=1e-12)


def test_an_event_where_the_forecast_said_zero_is_not_hidden() -> None:
    t = Targets(np.array([0]), np.array([0]), np.array([0]), 0)
    assert score(np.array([[0.0, 1.0]]), np.array([1.0]), t)["joint"][0] == -np.inf


def test_concentration_parts_add_up() -> None:
    difference = np.array([5.0, -1.0, 0.5, -7.0, 0.0, 0.25])
    observed = np.array([3.0, 0.0, 1.0, 9.0, 0.0, 0.0])
    blocks = [{"anchors": ["x"], "windows": [3, 4, 5]}]
    c = concentration(difference, observed, blocks)
    assert c["largest_1_window"] == {
        "difference": -7.0,
        "target_events": 9.0,
        "difference_of_the_rest": 4.75,
    }
    assert c["blocks"][0]["difference"] + c["outside_every_block"]["difference"] == c["total"]


def test_targets_and_sequence_blocks_on_the_real_slices() -> None:
    nepal, region = load("nepal-himalaya")
    blocks = sequence_blocks(nepal, region)
    assert any("2015-04-25" in a and "M7" in a for b in blocks for a in b["anchors"])
    used = [w for b in blocks for w in b["windows"]]
    assert len(used) == len(set(used))
    for threshold in THRESHOLDS:
        t = targets(nepal, region, threshold)
        lowest = threshold.lowest[region.id]
        n = sum(
            datetime(2015, 1, 1, tzinfo=UTC) <= e.origin_time < windows()[-1][1]
            and e.event_type == "earthquake"
            and e.mw >= lowest
            for e in nepal.events
        )
        assert len(t.window) + t.n_outside_cells == n
        assert t.bin.min() >= 0
        assert t.window.max() < 85


# ------------------------------------------------------------------ the SYNTHETIC bed
def test_the_generator_is_the_repositorys_own() -> None:
    """At that module's parameters, with no cap, the two draw the same catalogue."""
    p = synthetic_etas.TRUE_PARAMETERS
    fields = ("log10_mu", "log10_k0", "a", "log10_c", "omega", "log10_tau", "log10_d", "gamma")
    bed = Bed(
        name="parity",
        mc=synthetic_etas.MC,
        start=datetime(1977, 1, 1, tzinfo=UTC),
        cutoff=datetime(1978, 1, 1, tzinfo=UTC),
        region_targets=1,
        rho=p["rho"],
        b=1.0,
        **{k: p[k] for k in fields},
    )
    ours = simulate(np.random.default_rng(4), bed, 800.0, cap=None)
    theirs = synthetic_etas.simulate(np.random.default_rng(4), 800.0)
    np.testing.assert_allclose(ours.days, theirs.days)
    np.testing.assert_allclose(ours.latitudes, theirs.latitudes)
    np.testing.assert_allclose(bin_index(ours.magnitudes) * 0.1, theirs.magnitudes)
    assert bed.branching_ratio == pytest.approx(synthetic_etas.true_branching_ratio(), rel=1e-6)


@pytest.mark.parametrize("bed", BEDS.values(), ids=lambda b: b.name)
def test_the_beds_are_what_they_declare(bed) -> None:
    assert 0.10 <= low_band_ratio(bed) <= 0.20
    assert 0.0 < bed.branching_ratio < 1.0
    complete, recorded = catalogues(bed, 0)
    assert all(e.source_catalog == "synthetic" for e in (*complete.events, *recorded.events))
    assert complete.max_origin_time() < bed.cutoff
    recipes = {kind: recipe_for(bed, kind, complete, recorded) for kind in KINDS}
    assert recipes["oracle"].era_start == bed.start
    assert recipes["published"].era_start is None
    assert not recipes["published"].switches.aligned
    json.dumps(recipes["repaired"].model_dump(mode="json"))

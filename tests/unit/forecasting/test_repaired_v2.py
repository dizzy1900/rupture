"""Version 2 of the repaired recipe: version 1's decisions and fit, another map, its own name."""

from __future__ import annotations

import json
import math
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from pydantic import ValidationError

from rupture.adapters.forecasting.etas_expected import (
    BackgroundParents,
    SourceTable,
    ToleranceError,
    expected_triggered_counts,
)
from rupture.adapters.forecasting.etas_mizrahi import (
    CalculatedCounts,
    gr_bin_probabilities,
    smoothed_background_mass,
)
from rupture.adapters.forecasting.etas_repaired import (
    MODEL_ID_REPAIRED,
    AlignedRecipeETAS,
    RecipeETAS,
    model_for,
)
from rupture.adapters.forecasting.grid import build_lattice, region_polygon
from rupture.adapters.forecasting.leakage import LeakageError
from rupture.domain import FitResult
from rupture.domain.baseline_recipe import BaselineRecipe, BaselineRecipeV2
from rupture.domain.magnitude_grid import bin_index
from rupture.pipelines import repaired_v2_map_check as map_check
from rupture.pipelines import repaired_v2_rule_check as rule_check
from rupture.pipelines.baseline_recipe import (
    FULL_REPAIR,
    best_split,
    decide,
    decide_arrays,
    era_start,
)
from rupture.pipelines.io import load_region
from rupture.pipelines.repaired_baseline import M_MAX
from rupture.pipelines.repaired_recovery import BEDS, bed_region, catalogues
from rupture.pipelines.repaired_rule_check import BEDS as RULE_BEDS
from rupture.pipelines.repaired_rule_check import draw
from rupture.pipelines.repaired_v2 import (
    LOWEST_BIN,
    MODEL_ID_V2,
    MODEL_ID_V2_ARM,
    RECENT,
    RECENT_QUIET,
    EraAlignedV2ETAS,
    EraRule,
    alarms,
    decide_v2,
)
from rupture.pipelines.repaired_v2_whole_check import ONLY_V2, same_decision

REPO = Path(__file__).resolve().parents[3]
EVIDENCE = REPO / "reports/repaired-baseline-v2"
CUTOFF = datetime(2019, 7, 1, tzinfo=UTC)
HORIZON = timedelta(days=30)
MC = 3.6


# ------------------------------------------------------------------ the recipe
@pytest.mark.parametrize("bed", BEDS.values(), ids=lambda b: b.name)
def test_synthetic_version_2_decides_what_version_1_decides(bed) -> None:
    assert all(same_decision(bed, i) for i in range(2))
    recorded = catalogues(bed, 0)[1]
    region = bed_region(bed)
    raised = [f(recorded, region, bed.cutoff, mc_shift=0.1) for f in (decide, decide_v2)]
    assert raised[0].model_dump(exclude=ONLY_V2) == raised[1].model_dump(exclude=ONLY_V2)


def test_synthetic_neither_recipe_can_be_read_as_the_other() -> None:
    bed = BEDS["nepal-2015-like"]
    recorded, region = catalogues(bed, 0)[1], bed_region(bed)
    old, new = (f(recorded, region, bed.cutoff) for f in (decide, decide_v2))
    assert old.content_hash() != new.content_hash()
    assert not isinstance(new, BaselineRecipe)
    with pytest.raises(ValidationError):
        BaselineRecipe.model_validate(new.model_dump())
    with pytest.raises(ValidationError):
        BaselineRecipeV2.model_validate(old.model_dump())
    with pytest.raises(TypeError, match="version 2 recipe"):
        EraAlignedV2ETAS(old)
    on = {**new.model_dump(), "switches": FULL_REPAIR}
    with pytest.raises(ValidationError, match="Extra inputs"):
        BaselineRecipeV2.model_validate(on)
    with pytest.raises(ValidationError, match="contradict"):
        BaselineRecipeV2.model_validate({**new.model_dump(), "cut_edge": new.mc})


def test_synthetic_version_1s_classes_refuse_a_version_2_recipe() -> None:
    """The gap ADR-0090 named: this used to issue version 1's map under version 1's id."""
    bed = BEDS["nepal-2015-like"]
    new = decide_v2(catalogues(bed, 0)[1], bed_region(bed), bed.cutoff)
    for build in (model_for, RecipeETAS, AlignedRecipeETAS):
        with pytest.raises(TypeError, match="no version 1 model"):
            build(new)
    model = EraAlignedV2ETAS(new)
    assert model.recipe is new
    assert model.model_id == MODEL_ID_V2


def test_synthetic_nothing_at_or_after_the_cutoff_moves_the_recipe() -> None:
    """The alarms read the catalogue a second time, so they get a leakage test of their own."""
    bed = BEDS["turkiye-2022-like"]
    catalog, region = catalogues(bed, 0)[1], bed_region(bed)
    cutoff = datetime(2015, 1, 1, tzinfo=UTC)
    past = [e for e in catalog.events if e.origin_time < cutoff]
    flood = [
        past[-1].model_copy(
            update={"id": f"later-{i}", "origin_time": cutoff + timedelta(hours=i), "mw": 5.2}
        )
        for i in range(2000)
    ]
    expected = decide_v2(catalog, region, cutoff).canonical_json()
    for events in (past, [*past, *flood]):
        altered = catalog.model_copy(update={"events": tuple(events)})
        assert decide_v2(altered, region, cutoff).canonical_json() == expected


# ------------------------------------------------------------------ the era tests that were dropped
def test_synthetic_the_era_rule_without_changes_is_version_1s() -> None:
    rng = np.random.default_rng(5)
    for i in range(30):
        t, m = draw(rng, RULE_BEDS["17/yr, two steps"], 2022.0, float(1985 + i % 20))
        bins = bin_index(m)
        ours = EraRule()(t, bins, 44, lambda k: 2022.0 - k)
        assert ours == era_start(t, bins, 44, lambda k: 2022.0 - k)


def test_synthetic_each_alarm_is_raised_by_its_own_fault() -> None:
    rng = np.random.default_rng(6)

    def back(k: int) -> float:
        return 2022.0 - k

    raised = {"none": [], "late": []}
    for _ in range(40):
        for name, step in (("none", None), ("late", 2017.0)):
            t, m = draw(rng, RULE_BEDS["17/yr, +0.6"], 2022.0, step)
            bins = bin_index(m)
            start, _ = era_start(t, bins, 44, back)
            raised[name].append(alarms(t, bins, 44, back, start)[1])
    assert sum(a is not None for a in raised["none"]) <= 6
    assert sum(a is not None for a in raised["late"]) >= 32
    # it names a recent step only, never a start that version 1 could have chosen itself
    assert all(2013.0 <= a <= 2019.0 for both in raised.values() for a in both if a is not None)
    # a peak inside the three lowest bins, as in Türkiye 2015: only the lowest bin sees it
    early = np.repeat([46, 47, 48, 49, 50, 51], [9, 22, 25, 21, 16, 13])
    late = np.repeat([46, 47, 48, 49, 50, 51], [37, 14, 16, 18, 14, 11])
    bins = np.concatenate([early, late])
    t = np.concatenate(
        [np.linspace(1976, 1990.9, early.size), np.linspace(1991, 2014.9, late.size)]
    )
    lowest, recent = alarms(t, bins, 46, lambda k: 2015.0 - k, None)
    assert era_start(t, bins, 46, lambda k: 2015.0 - k)[0] is None
    assert lowest == 1991.0
    assert recent is None
    assert best_split(t, bins, 46, lambda k: 2015.0 - k, low_bins=1).start == 1991.0


def test_synthetic_the_recent_alarm_does_not_name_an_old_start() -> None:
    """A reviewer's case: with the quiet days left out, a start 23 years back is accepted."""
    rng = np.random.default_rng([20261231, 9, 2022])
    t, m, _ = rule_check.one_catalogue(rng, rule_check.CASES[9], 2022.0)
    bins = bin_index(m)

    def back(k: int) -> float:
        return 2022.0 - k

    cut = decide_arrays(t, m, back, refuse_query_floor=False).cut
    start, _ = era_start(t, bins, cut, back)
    old = RECENT_QUIET.further(t, bins, cut, back, start)
    assert old is not None
    assert old.start == 1999.0
    assert alarms(t, bins, cut, back, start)[1] is None


def test_the_quiet_days_follow_a_large_event_and_do_not_hold_it() -> None:
    t = np.array([2000.0, 2000.01, 2000.08, 2000.09])
    counted = RECENT_QUIET._counted(t, np.array([60, 45, 45, 45]), 44, lambda k: 2020.0 - k)
    assert counted.tolist() == [True, False, False, True]
    assert RECENT._counted(t, np.array([60, 45, 45, 45]), 44, lambda k: 2020.0 - k) is None


# ------------------------------------------------------------------ the model, on real events
def _recipes(region) -> tuple[BaselineRecipe, BaselineRecipeV2]:
    common = {
        "region_id": region.id,
        "design_cutoff": CUTOFF,
        "mc": MC,
        "mc_source": "set by the test: the slice is too short for the rule",
        "cut_edge": MC - 0.05,
        "law_edge": MC - 0.05,
        "era_start": datetime(2018, 7, 1, tzinfo=UTC),
        "b_value": None,
        "b_uncertainty": None,
        "target_floor": MC,
        "target_source": "test",
        "input_event_digest": "test",
        "input_n_events": 1,
        "input_min_origin_time": datetime(2018, 1, 1, tzinfo=UTC),
        "input_max_origin_time": datetime(2019, 6, 30, tzinfo=UTC),
        "n_in_era_at_mc": 1,
        "n_before_era_at_mc": 1,
        "fullest_bin": 3.4,
        "fullest_bin_margin": None,
        "low_band_ratio": None,
    }
    return BaselineRecipe(**common, switches=FULL_REPAIR), BaselineRecipeV2(
        **common, lowest_bin_alarm=None, recent_step_alarm=None
    )


@pytest.fixture(scope="module")
def both(fixture_catalog, region):
    old, new = _recipes(region)
    first, second = model_for(old, array_steps=True), EraAlignedV2ETAS(new)
    first.fit_recipe(fixture_catalog, region)
    second.fit_recipe(fixture_catalog, region)
    return first, second


def test_the_fit_is_version_1s_and_its_name_is_not(both, region) -> None:
    first, second = both
    assert second.fit_result.parameters == first.fit_result.parameters
    assert second.fit_result.log_likelihood == first.fit_result.log_likelihood
    assert (first.model_id, second.model_id) == (MODEL_ID_REPAIRED, MODEL_ID_V2)
    assert second.fit_result.diagnostics["recipe"]["name"] == "era-aligned-v2"
    for model, other in ((first, second), (second, first)):
        with pytest.raises(ValueError, match="belongs to model"):
            model.load_fit(other.fit_result, region)
    arm = _recipes(region)[1].model_copy(update={"mc_shift": 0.1})
    assert EraAlignedV2ETAS(arm).model_id == MODEL_ID_V2_ARM


def test_only_the_placing_of_the_background_differs(both, fixture_catalog, region) -> None:
    first = both[0]
    history = first.history_for(fixture_catalog, CUTOFF)
    states = [m.issuance_state(m._inside_region(history, region), CUTOFF) for m in both]
    n_old, n_new = (len(s.background_weights) for s in states)
    assert n_new == len(states[1].sources) > n_old
    assert states[0].sources.equals(states[1].sources)
    # sources are in time order and targets are the last of them; their weights have not moved
    np.testing.assert_allclose(
        states[1].background_weights[-n_old:], states[0].background_weights, rtol=1e-12
    )
    assert states[1].sources["time"].max() < CUTOFF.replace(tzinfo=None)

    grids = [m.forecast(history, CUTOFF, HORIZON, calculated=CalculatedCounts(None)) for m in both]
    assert grids[0].id != grids[1].id
    lattice = build_lattice(region)
    moved = np.diff(
        [
            smoothed_background_mass(
                lattice,
                s.background_lats,
                s.background_lons,
                s.background_weights,
                first.gaussian_scale,
            )
            for s in states
        ],
        axis=0,
    )[0]
    p = first.fit_result.parameters
    # the grid holds the magnitudes from the region's lowest target bin up
    law = gr_bin_probabilities(p["beta"], MC - 0.05, grids[0].magnitude_bin_edges, None)
    background = 10 ** p["log10_mu"] * states[0].area_km2 * 30.0 * law.sum()
    difference = (grids[1].counts() - grids[0].counts()).sum(axis=1)
    np.testing.assert_allclose(difference, background * moved, atol=1e-12)
    assert np.abs(difference).max() > 1e-6
    assert grids[1].counts().sum() == pytest.approx(grids[0].counts().sum(), rel=1e-12)


def test_an_event_at_the_issue_time_is_refused(both, fixture_catalog) -> None:
    later = CUTOFF + timedelta(days=20)
    history = both[1].history_for(fixture_catalog, later)
    with pytest.raises(LeakageError):
        both[1].forecast(history, CUTOFF, HORIZON, calculated=CalculatedCounts(None))


@pytest.mark.parametrize(
    ("region_id", "year", "accepted"),
    [
        ("nepal-himalaya", 2015, True),
        ("nepal-himalaya", 2022, True),
        ("turkiye-eaf", 2015, False),
        ("turkiye-eaf", 2022, True),
    ],
)
def test_which_committed_fits_the_calculated_count_accepts(region_id, year, accepted) -> None:
    """The draft real run leaves Türkiye 2015 out because its fit is refused."""
    path = f"baselines/etas-era-aligned-v1/{region_id}/{year}0101T000000Z/fit_result.json"
    fit = FitResult.model_validate_json((REPO / path).read_text(encoding="utf-8"))
    region = load_region(REPO / "data/regions" / region_id)
    lattice = build_lattice(region)
    lon, lat = lattice.origins[lattice.n_cells // 2]
    source = pd.DataFrame(
        {
            "time": [pd.Timestamp("2021-12-01", tz="UTC")],
            "longitude": [lon],
            "latitude": [lat],
            "magnitude": [6.0],
        }
    )

    def calculate():
        return expected_triggered_counts(
            fit.parameters,
            SourceTable.from_frame(source),
            lattice,
            datetime(2022, 1, 1, tzinfo=UTC),
            HORIZON,
            m_ref=fit.mc,
            delta_m=0.1,
            m_max=M_MAX[region_id],
            background=BackgroundParents(region_polygon(region), fit.diagnostics["area_km2"]),
            max_horizon_branching_ratio=1.0,
        )

    if accepted:
        assert np.isfinite(calculate().triggered).all()
    else:
        with pytest.raises(ToleranceError):
            calculate()


# ------------------------------------------------------------------ the synthetic beds
def test_synthetic_places_follow_the_density_they_are_scored_against() -> None:
    rng = np.random.default_rng(1)
    density = map_check.Density.draw(rng)
    lattice = build_lattice(bed_region(BEDS["nepal-2015-like"]))
    n = 100_000
    lon, lat = density.sample(rng, n)
    cells = lattice.cell_indices(lon, lat)
    assert (cells >= 0).all()
    seen = np.bincount(cells, minlength=lattice.n_cells)
    expected = density.mass(lattice) * n
    assert expected.sum() == pytest.approx(n)
    assert ((seen - expected) ** 2 / expected).mean() == pytest.approx(1.0, abs=0.15)


def test_synthetic_restated_parameters_are_the_same_process() -> None:
    """A model that starts at a higher edge: same kernel per parent, background thinned by GR."""
    bed = BEDS["nepal-2015-like"]
    at, above = (map_check.true_theta(bed, edge) for edge in (bed.floor, bed.floor + 0.2))
    for m in (5.0, 6.5):
        rates = [
            10 ** p["log10_k0"]
            * math.exp(p["a"] * (m - edge))
            / (9.0 + 10 ** p["log10_d"] * math.exp(p["gamma"] * (m - edge))) ** (1 + p["rho"])
            for p, edge in ((at, bed.floor), (above, bed.floor + 0.2))
        ]
        assert rates[0] == pytest.approx(rates[1])
    assert 10 ** (at["log10_mu"] - above["log10_mu"]) == pytest.approx(10 ** (0.2 * bed.b))


def test_synthetic_the_early_faults_are_in_the_early_years_only() -> None:
    bed = BEDS["turkiye-2022-like"]
    step, middle = map_check._days(bed.start), (map_check.WEST + map_check.EAST) / 2
    share = {}
    for variant in ("fault", "coverage", "clean"):
        c, _ = map_check.recorded(np.random.default_rng(3), bed, variant)
        used = bin_index(c.magnitude) >= 43
        early = used & (c.days < step)
        share[variant] = (early.sum(), (c.lon[early] < middle).mean())
        assert (np.diff(c.days) >= 0).all()
    assert share["clean"][0] > 2 * share["fault"][0]
    assert share["coverage"][1] < 0.5 * share["fault"][1]


def test_the_random_step_is_never_less_than_ten_years_back() -> None:
    case = next(c for c in rule_check.CASES if c.step == "random")
    rng = np.random.default_rng(2)
    steps = [rule_check.one_catalogue(rng, case, 2022.0)[2] for _ in range(200)]
    assert min(steps) >= 1980
    assert max(steps) <= 2012


# ------------------------------------------------------------------ the committed evidence
def _evidence(name: str) -> dict:
    return json.loads((EVIDENCE / name).read_text(encoding="utf-8"))


def test_the_committed_verdicts_follow_from_the_committed_rows() -> None:
    rules, maps, whole = (_evidence(f"synthetic-{n}.json") for n in ("rules", "map", "whole"))
    verdict = rule_check.verdict(rules["beds"])
    assert json.loads(json.dumps(verdict)) == rules["verdict"]
    assert [r for r, v in verdict.items() if v["passed"]] == []  # every era test was dropped
    assert map_check.judge(maps["beds"]) == maps["marks"]
    assert all(m["passed"] for m in maps["marks"].values())
    assert map_check.judge(whole["maps"]) == whole["map_again"]
    assert all(whole[v]["passed"] for v in ("V1", "V2", "V3"))
    for payload in (rules, maps, whole):
        assert payload["label"].startswith("SYNTHETIC")


def test_the_decision_record_prints_the_committed_numbers() -> None:
    record = (REPO / "docs/adr/0090-era-aligned-v2.md").read_text(encoding="utf-8")
    plain = record.replace("**", "").replace("\n", " ")
    rows = {(r["process"], r["variant"]): r for r in _evidence("synthetic-map.json")["beds"]}
    for variant in map_check.VARIANTS:
        cells = [
            " / ".join(
                f"{rows[p, variant][f'floor_{f:.2f}']['mean_gain']:+.3f}" for f in (0.4, 0.01)
            )
            for p in BEDS
        ]
        assert " | ".join(cells) in plain, variant
    first, whole = _evidence("synthetic-rules.json"), _evidence("synthetic-whole.json")
    assert {k: v["failed"] for k, v in first["verdict"].items() if "+" not in k} == {
        "L": ["L1", "L2", "N1"],
        "R1": ["N1", "N2", "N3", "N4"],
        "R2": ["N2", "N4"],
    }
    assert whole["dropped_changes_again"]["R2"] == []
    assert "R2 is a close call" in plain


def test_synthetic_a_map_bed_is_the_same_twice() -> None:
    first = map_check.run_bed("nepal-2015-like", "fault", 7, 2)
    assert first == map_check.run_bed("nepal-2015-like", "fault", 7, 2)
    assert first["median_events_added"] > 20


def test_the_dropped_rules_are_the_declared_ones() -> None:
    assert EraRule(lowest_bin=True) == LOWEST_BIN
    assert EraRule(first_year=3) == RECENT
    assert EraRule(first_year=3, quiet_days=30.0) == RECENT_QUIET

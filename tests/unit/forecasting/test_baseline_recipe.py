"""The era-aligned-v1 rule: what it decides, and that nothing at or after the cutoff can move it.

Real timestamps throughout, except the tests named ``synthetic``.
"""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from rupture.domain import Catalog, CompletenessEstimate, McMethod
from rupture.domain.baseline_recipe import BaselineRecipe, RecipeSwitches
from rupture.domain.magnitude_grid import bin_centre, bin_index, bin_lower_edge
from rupture.pipelines import completeness
from rupture.pipelines.baseline_recipe import (
    AS_PUBLISHED,
    RecipeRefusedError,
    aki_utsu,
    decide,
    decide_arrays,
    maximum_curvature_bin,
    rule_inputs,
    stability_bin,
)
from tests.fixtures.baseline_recipe.loader import PUBLISHED_MC, load

CUT_2015 = datetime(2015, 1, 1, tzinfo=UTC)
CUT_2022 = datetime(2022, 1, 1, tzinfo=UTC)
REGIONS = tuple(PUBLISHED_MC)
SWITCHES = [
    RecipeSwitches(era=e, vintage=v, aligned=a)
    for e in (True, False)
    for v in (True, False)
    for a in (True, False)
]


# ------------------------------------------------------------------ what it decides
@pytest.mark.parametrize(
    ("region_id", "cutoff", "decided"),
    [
        ("nepal-himalaya", CUT_2015, (1994, 4.5, 1.4928, 4.8, 215, 145)),
        ("nepal-himalaya", CUT_2022, (1995, 4.4, 1.2827, 4.4, 710, 156)),
        ("turkiye-eaf", CUT_2015, (None, 4.6, 1.1703, 4.7, 218, 0)),
        ("turkiye-eaf", CUT_2022, (1996, 4.3, 1.0707, 4.3, 293, 135)),
    ],
)
def test_the_decisions_on_the_real_slices(region_id, cutoff, decided) -> None:
    start, mc, b, target, in_era, before = decided
    r = decide(*load(region_id), cutoff)
    assert r.era_start == (None if start is None else datetime(start, 1, 1, tzinfo=UTC))
    assert (r.mc, r.target_floor) == (mc, target)
    assert r.b_value == pytest.approx(b, abs=5e-5)
    assert (r.n_in_era_at_mc, r.n_before_era_at_mc) == (in_era, before)
    assert r.cut_edge == r.law_edge == pytest.approx(mc - 0.05)


def test_the_estimators_are_the_repositorys_own() -> None:
    catalog, region = load("nepal-himalaya")
    mags = [e.mw for e in rule_inputs(catalog, region, CUT_2022)]
    bins = bin_index(mags)
    mc = maximum_curvature_bin(bins)
    assert bin_centre(mc) == completeness.maximum_curvature(mags)
    binned = completeness.bin_magnitudes(mags)
    assert aki_utsu(bins, mc)[:2] == pytest.approx(
        completeness.b_value_aki(binned, bin_centre(mc))[:2]
    )
    assert bin_centre(stability_bin(bins)) == completeness.b_value_stability(mags)[0]


# ------------------------------------------------------------------ leakage
def _hostile_future(catalog: Catalog, cutoff: datetime) -> dict[str, Catalog]:
    """Four ways to change only what happened at or after the cutoff, on real records."""
    past = [e for e in catalog.events if e.origin_time < cutoff]
    future = [e for e in catalog.events if e.origin_time >= cutoff]
    template = past[-1]

    def with_future(events) -> Catalog:
        return catalog.model_copy(update={"events": (*past, *events)})

    return {
        "deleted": with_future([]),
        "magnitudes edited": with_future(
            [e.model_copy(update={"mw": 4.3 + (i % 3) * 0.1}) for i, e in enumerate(future)]
        ),
        # enough of them, all in one bin, to move every estimate if a single step looked
        "flood from the cutoff instant on": with_future(
            [
                template.model_copy(
                    update={
                        "id": f"later-{i}",
                        "origin_time": cutoff + timedelta(hours=i),
                        "mw": 5.2,
                    }
                )
                for i in range(3000)
            ]
        ),
        "one event exactly at the cutoff": with_future(
            [template.model_copy(update={"id": "at-cutoff", "origin_time": cutoff, "mw": 7.9})]
        ),
    }


@pytest.mark.parametrize("region_id", REGIONS)
@pytest.mark.parametrize("switches", SWITCHES, ids=lambda s: s.label)
def test_no_event_at_or_after_the_cutoff_can_influence_the_recipe(region_id, switches) -> None:
    catalog, region = load(region_id)
    assert sum(e.origin_time >= CUT_2015 for e in catalog.events) > 100  # there is a future to edit
    kwargs = {"switches": switches, "published_mc": PUBLISHED_MC[region_id]}
    expected = decide(catalog, region, CUT_2015, **kwargs).canonical_json()
    for name, altered in _hostile_future(catalog, CUT_2015).items():
        assert decide(altered, region, CUT_2015, **kwargs).canonical_json() == expected, name


@pytest.mark.parametrize("region_id", REGIONS)
def test_the_same_edits_do_move_a_rule_that_looks(region_id) -> None:
    """The control for the test above: hand the rule the future and Mc, b, T0 or target move."""
    catalog, region = load(region_id)

    def leaky(c: Catalog) -> tuple:
        events = rule_inputs(c, region, datetime(2100, 1, 1, tzinfo=UTC))
        epoch = datetime(1970, 1, 1, tzinfo=UTC)
        t = np.array([(e.origin_time - epoch).total_seconds() for e in events])
        d = decide_arrays(
            t,
            [e.mw for e in events],
            lambda k: (CUT_2015.replace(year=2015 - k) - epoch).total_seconds(),
            refuse_query_floor=False,
        )
        return d.cut, d.start, d.b, d.target

    honest = decide(catalog, region, CUT_2015)
    outcomes = {name: leaky(c) for name, c in _hostile_future(catalog, CUT_2015).items()}
    assert outcomes["deleted"][0] == int(bin_index(honest.mc))
    assert outcomes["deleted"][2][0] == honest.b_value
    for name in ("magnitudes edited", "flood from the cutoff instant on"):
        assert outcomes[name] != outcomes["deleted"], name
    assert outcomes["one event exactly at the cutoff"][2] != outcomes["deleted"][2]


def test_a_recipe_that_read_past_its_cutoff_cannot_be_built(monkeypatch) -> None:
    catalog, region = load("nepal-himalaya")
    monkeypatch.setattr(Catalog, "before", lambda self, _cutoff: self)
    with pytest.raises(ValueError, match="leakage"):
        decide(catalog, region, CUT_2015)


def test_the_last_instant_before_the_cutoff_is_read() -> None:
    catalog, region = load("nepal-himalaya")
    last = next(e for e in reversed(catalog.events) if e.origin_time < CUT_2015)
    extra = last.model_copy(
        update={"id": "just-before", "origin_time": CUT_2015 - timedelta(microseconds=1)}
    )
    altered = catalog.model_copy(update={"events": (*catalog.events, extra)})
    recipe = decide(altered, region, CUT_2015)
    assert recipe.input_max_origin_time == extra.origin_time
    assert recipe.input_n_events == decide(catalog, region, CUT_2015).input_n_events + 1


def test_stored_estimates_made_on_later_data_are_not_read() -> None:
    catalog, region = load("nepal-himalaya")
    later = CompletenessEstimate(
        mc=6.0,
        method=McMethod.MAXIMUM_CURVATURE,
        b_value=2.0,
        n_events=1,
        window_start=CUT_2015,
        window_end=datetime(2026, 8, 1, tzinfo=UTC),
        computed_at=datetime(2026, 9, 3, tzinfo=UTC),
    )
    poisoned = catalog.model_copy(update={"completeness": (later,)})
    elsewhere = region.model_copy(
        update={"mc": later, "mc_estimates": (later,), "target_min_magnitude": 6.0}
    )
    assert decide(poisoned, elsewhere, CUT_2015) == decide(catalog, region, CUT_2015)


# ------------------------------------------------------------------ switches, arms, refusals
def test_switching_everything_off_returns_the_published_inputs() -> None:
    catalog, region = load("turkiye-eaf")
    r = decide(catalog, region, CUT_2022, switches=AS_PUBLISHED, published_mc=4.3)
    assert (r.era_start, r.mc, r.cut_edge, r.law_edge) == (None, 4.3, 4.3, 4.25)
    assert r.switches.label == "---"
    with pytest.raises(ValueError, match="published_mc"):
        decide(catalog, region, CUT_2022, switches=AS_PUBLISHED)


def test_an_mc_arm_shifts_the_decided_mc_and_repeats_the_era_test() -> None:
    r = decide(*load("nepal-himalaya"), CUT_2015, mc_shift=0.2)
    assert (r.mc, r.era_start, r.n_in_era_at_mc) == (4.7, datetime(1991, 1, 1, tzinfo=UTC), 143)


def test_too_few_recent_events_is_a_refusal() -> None:
    catalog, region = load("nepal-himalaya")
    early = catalog.model_copy(
        update={"events": tuple(e for e in catalog.events if e.origin_time.year < 2004)}
    )
    with pytest.raises(RecipeRefusedError, match="the rule needs 50"):
        decide(early, region, CUT_2015)


def test_a_query_floor_is_a_refusal() -> None:
    """California's present catalogue stops where its histogram peaks; so does this slice."""
    catalog, region = load("nepal-himalaya")
    with pytest.raises(RecipeRefusedError, match="query floor"):
        decide(catalog.at_least(4.45), region, CUT_2015)


def test_a_recipe_whose_edges_contradict_its_switch_is_refused() -> None:
    r = decide(*load("nepal-himalaya"), CUT_2015)
    with pytest.raises(ValueError, match="contradict"):
        BaselineRecipe.model_validate({**r.model_dump(), "cut_edge": r.mc})


# ------------------------------------------------------------------ the grid
def test_every_two_decimal_magnitude_falls_in_the_bin_its_digits_say() -> None:
    for hundredths in range(1000):
        assert int(bin_index(hundredths / 100)) == (hundredths + 5) // 10
    for k in range(100):
        assert int(bin_index(bin_lower_edge(k))) == k
        assert int(bin_index(bin_centre(k))) == k


# ------------------------------------------------------------------ SYNTHETIC checks of the rule
def _synthetic(rng, *, cutoff: float, step: float | None, rate: float = 17.0, b: float = 1.1):
    """SYNTHETIC: GR magnitudes in Poisson time, completeness edge 0.6 higher before ``step``."""
    edge = 4.35
    beta = b * math.log(10)
    n = rng.poisson(rate * 10**b * (cutoff - 1976.0))
    t = rng.uniform(1976.0, cutoff, n)
    m = edge - 1.0 + rng.exponential(1 / beta, n)
    lowest = np.full(n, edge)
    if step is not None:
        lowest[t < step] += 0.6
    detected = np.array([0.5 * math.erfc(-x / math.sqrt(2)) for x in (m - lowest + 0.3) / 0.15])
    keep = rng.uniform(size=n) < detected
    return t[keep], np.round(m[keep], 2)


def test_synthetic_no_step_rarely_invents_an_era() -> None:
    rng = np.random.default_rng(20261224)
    found = 0
    for _ in range(100):
        t, m = _synthetic(rng, cutoff=2022.0, step=None)
        found += decide_arrays(t, m, lambda k: 2022.0 - k).start is not None
    assert found <= 8


def test_synthetic_step_is_found_and_b_is_recovered() -> None:
    rng = np.random.default_rng(20261224)
    found, errors, unrepaired = 0, [], []
    for _ in range(100):
        step = float(rng.integers(1984, 2008))
        t, m = _synthetic(rng, cutoff=2022.0, step=step)
        d = decide_arrays(t, m, lambda k: 2022.0 - k)
        found += d.start is not None and abs(d.start - step) < 3
        errors.append(d.b[0] - 1.1)
        old = decide_arrays(t, m, lambda k: 2022.0 - k, era=False)
        unrepaired.append(old.b[0] - 1.1)
    assert found >= 90
    assert abs(np.mean(errors)) <= 0.03
    assert np.mean(unrepaired) <= -0.08  # the bed can tell the two apart

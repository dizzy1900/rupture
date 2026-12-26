"""Leakage of the era-aligned-v1 rule, on a SYNTHETIC catalogue, so that it runs in any clone.

The same test on the real Nepal and Türkiye slices is in ``test_baseline_recipe.py``. Those rows may
not be redistributed, so in a fresh clone it skips, and a rule that read past its cutoff would pass
unseen. The catalogue here is simulated by ``repaired_recovery`` from declared parameters, with the
early small events removed; no observation enters it. It ends in 2022 and the rule is run at 2015,
so seven simulated years lie after the cutoff.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from rupture.domain import Catalog, Region
from rupture.domain.baseline_recipe import RecipeSwitches
from rupture.pipelines import baseline_recipe
from rupture.pipelines.baseline_recipe import FULL_REPAIR, decide, rule_inputs
from rupture.pipelines.repaired_recovery import BEDS, bed_region, catalogues

CUTOFF = datetime(2015, 1, 1, tzinfo=UTC)
PUBLISHED_MC = 4.3  # only read when the vintage repair is off
SWITCHES = [
    RecipeSwitches(era=e, vintage=v, aligned=a)
    for e in (True, False)
    for v in (True, False)
    for a in (True, False)
]


@pytest.fixture(scope="module")
def synthetic() -> tuple[Catalog, Region]:
    bed = BEDS["turkiye-2022-like"]
    _complete, recorded = catalogues(bed, 0)
    return recorded, bed_region(bed)


@pytest.fixture(scope="module")
def altered(synthetic) -> dict[str, Catalog]:
    """The same past with four other futures. The first change is at the cutoff instant itself."""
    catalog, _region = synthetic
    past = [e for e in catalog.events if e.origin_time < CUTOFF]
    future = [e for e in catalog.events if e.origin_time >= CUTOFF]
    assert len(past) > 300
    assert len(future) > 50
    template = past[-1]

    def with_future(events) -> Catalog:
        return catalog.model_copy(update={"events": (*past, *events)})

    def added(name: str, when: datetime, mw: float):
        return template.model_copy(update={"id": name, "origin_time": when, "mw": mw})

    return {
        "deleted": with_future([]),
        "magnitudes changed": with_future([e.model_copy(update={"mw": 5.2}) for e in future]),
        "events added": with_future(
            [
                *future,
                *(added(f"later-{i}", CUTOFF + timedelta(hours=i), 5.2) for i in range(1000)),
            ]
        ),
        "one event at the cutoff": with_future([added("at-cutoff", CUTOFF, 7.9), *future]),
    }


def _bytes(catalog: Catalog, region: Region, switches: RecipeSwitches, **arm: float) -> str:
    """Every field of the recipe: Mc, T0, splits, rounds, b, its error, target floor, counts."""
    recipe = decide(catalog, region, CUTOFF, switches=switches, published_mc=PUBLISHED_MC, **arm)
    assert recipe.input_max_origin_time < CUTOFF
    return recipe.canonical_json()


@pytest.mark.parametrize("switches", SWITCHES, ids=lambda s: s.label)
def test_synthetic_nothing_at_or_after_the_cutoff_moves_a_bit_of_the_recipe(
    synthetic, altered, switches
) -> None:
    catalog, region = synthetic
    expected = _bytes(catalog, region, switches)
    raised = _bytes(catalog, region, switches, mc_shift=0.1)
    for name, other in altered.items():
        assert _bytes(other, region, switches) == expected, name
        assert _bytes(other, region, switches, mc_shift=0.1) == raised, name


def test_synthetic_the_case_exercises_the_whole_rule(synthetic) -> None:
    """An era start is found and b is fitted, so there is something for a leak to move."""
    recipe = decide(*synthetic, CUTOFF)
    assert recipe.era_start is not None
    assert recipe.splits
    assert recipe.b_value is not None


@pytest.mark.parametrize("switches", SWITCHES, ids=lambda s: s.label)
def test_synthetic_a_rule_that_reads_one_year_on_is_caught(
    synthetic, altered, monkeypatch, switches
) -> None:
    """The planted leak: the decision sees a year past the cutoff, the recorded inputs do not.

    The recipe's own validator cannot see this one, because the digest, the count and the last
    origin time it stores are all honest. Only a changed future shows it.
    """
    region = synthetic[1]
    honest = baseline_recipe.decide_arrays

    def recipe_of_a_leaky_rule(catalog: Catalog) -> str:
        seen = rule_inputs(catalog, region, CUTOFF.replace(year=CUTOFF.year + 1))

        def leaky(_times, _magnitudes, years_back, **kwargs):
            times = np.array([baseline_recipe._microseconds(e.origin_time) for e in seen])
            return honest(times, [e.mw for e in seen], years_back, **kwargs)

        monkeypatch.setattr(baseline_recipe, "decide_arrays", leaky)
        return _bytes(catalog, region, switches)

    unchanged = recipe_of_a_leaky_rule(synthetic[0])
    for name, other in altered.items():
        assert recipe_of_a_leaky_rule(other) != unchanged, name


def test_synthetic_the_last_instant_before_the_cutoff_is_read(synthetic) -> None:
    catalog, region = synthetic
    last = next(e for e in reversed(catalog.events) if e.origin_time < CUTOFF)
    when = CUTOFF - timedelta(microseconds=1)
    extra = last.model_copy(update={"id": "just-before", "origin_time": when})
    more = catalog.model_copy(update={"events": (*catalog.events, extra)})
    recipe = decide(more, region, CUTOFF, switches=FULL_REPAIR)
    assert recipe.input_max_origin_time == when
    assert recipe.input_n_events == decide(catalog, region, CUTOFF).input_n_events + 1

"""Version 1 of the repaired recipe is byte for byte what it was before version 2 (ADR-0090).

Version 2 added optional arguments to version 1's module. These tests take that module, and the
domain types it returns, as they stood at the last commit before the change, run both on the same
SYNTHETIC catalogues on this machine and compare the serialised recipes as bytes. CI checks out the
whole history, which the pre-registration gate needs too.
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest

from rupture.domain.baseline_recipe import BaselineRecipe, RecipeSwitches
from rupture.domain.magnitude_grid import bin_index
from rupture.pipelines import baseline_recipe
from rupture.pipelines.repaired_recovery import BEDS, bed_region, catalogues
from rupture.pipelines.repaired_rule_check import BEDS as RULE_BEDS
from rupture.pipelines.repaired_rule_check import draw

REPO = Path(__file__).resolve().parents[3]
BEFORE = "beb1eab"  # the merge of pull request 36
DOMAIN = "rupture.domain.baseline_recipe"
GRID = "rupture.domain.magnitude_grid"
SWITCHES = [
    RecipeSwitches(era=e, vintage=v, aligned=a)
    for e in (True, False)
    for v in (True, False)
    for a in (True, False)
]


def _old_source(path: str) -> str:
    found = subprocess.run(
        ["git", "show", f"{BEFORE}:{path}"], cwd=REPO, capture_output=True, text=True, check=False
    )
    assert found.returncode == 0, f"needs the full git history: {found.stderr}"
    return found.stdout


@pytest.fixture(scope="module")
def old() -> Iterator[ModuleType]:
    names = {
        DOMAIN: ("v1_domain_before", "src/rupture/domain/baseline_recipe.py"),
        GRID: ("v1_grid_before", "src/rupture/domain/magnitude_grid.py"),
        "": ("v1_rule_before", "src/rupture/pipelines/baseline_recipe.py"),
    }
    for name, path in names.values():
        module = sys.modules[name] = ModuleType(name)
        source = _old_source(path)
        if name == "v1_rule_before":
            for imported in (DOMAIN, GRID):
                assert imported in source
                source = source.replace(imported, names[imported][0])
        exec(compile(source, f"{name}.py", "exec"), module.__dict__)
    rule = sys.modules["v1_rule_before"]
    yield rule
    for name, _path in names.values():
        del sys.modules[name]


def _answer(module: ModuleType, *args, **kwargs) -> str:
    """The recipe's bytes and its hash, or the words of the refusal."""
    try:
        recipe = module.decide(*args, **kwargs)
    except module.RecipeRefusedError as refusal:
        return f"refused: {refusal}"
    return recipe.canonical_json() + recipe.content_hash()


@pytest.mark.parametrize("bed", BEDS.values(), ids=lambda b: b.name)
def test_synthetic_every_recipe_of_version_1_has_the_same_bytes(old, bed) -> None:
    assert old.decide.__code__.co_filename == "v1_rule_before.py"
    old_switches = sys.modules["v1_domain_before"].RecipeSwitches
    region = bed_region(bed)
    answers = []
    for replicate in range(3):
        kwargs = {"published_mc": 4.4, "mc_shift": 0.1 * replicate, "m_max": 8.0}
        for catalog in catalogues(bed, replicate):
            for switches in SWITCHES:
                theirs = old_switches(**switches.model_dump())
                expected = _answer(old, catalog, region, bed.cutoff, switches=theirs, **kwargs)
                ours = _answer(
                    baseline_recipe, catalog, region, bed.cutoff, switches=switches, **kwargs
                )
                assert ours == expected
                answers.append(ours)
    assert sum(not a.startswith("refused") for a in answers) >= 24  # the recorded catalogues


@pytest.mark.parametrize("name", RULE_BEDS)
def test_synthetic_every_decision_on_arrays_is_the_same(old, name) -> None:
    rng = np.random.default_rng(20261224)
    for i in range(20):
        step = None if i % 2 else float(rng.integers(1984, 2010))
        t, m = draw(rng, RULE_BEDS[name], 2022.0, step)
        for shift in (0, 1):
            ours, theirs = (
                module.decide_arrays(
                    t, m, lambda k: 2022.0 - k, shift_bins=shift, refuse_query_floor=False
                )
                for module in (baseline_recipe, old)
            )
            assert repr(ours) == repr(theirs)
        assert bin_index(m).size == t.size


@pytest.mark.parametrize("before", [9, 10, 11])
@pytest.mark.parametrize("after", [49, 50, 51])
def test_the_smallest_counts_a_split_may_leave_are_the_same(old, before, after) -> None:
    """Few catalogues sit exactly on a limit, so these do."""
    t = np.concatenate([np.linspace(2001.1, 2001.5, before), np.linspace(2012.1, 2021.0, after)])
    bins = np.concatenate([np.full(before, 50), np.arange(after) % 8 + 44])
    ours, theirs = (m.best_split(t, bins, 44, lambda k: 2022.0 - k) for m in (baseline_recipe, old))
    assert repr(ours) == repr(theirs)
    assert (ours is not None) == (before >= 10 and after >= 50)


def test_the_recipes_stored_with_version_1s_real_fits_still_have_their_hashes() -> None:
    paths = sorted((REPO / "baselines/etas-era-aligned-v1").rglob("fit_result.json"))
    assert len(paths) == 4
    for path in paths:
        diagnostics = json.loads(path.read_text(encoding="utf-8"))["diagnostics"]
        assert (
            BaselineRecipe.model_validate(diagnostics["recipe"]).content_hash()
            == (diagnostics["recipe_hash"])
        )

"""Version 1's recipes, fits, grids and blocks are bit-identical to the code before the runner.

Mark T4 of ``experiments/_drafts/era-aligned-v2-runner-plan.md`` (ADR-0094). The package as it stood
at ``BEFORE`` is taken from git into a temporary folder, and the script below runs once on it and
once on today's, each in a process of its own. The inputs are the committed ComCat California slice
and SYNTHETIC catalogues.
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
BEFORE = "763c47d"  # the merge of pull request 41, where this branch began

SCRIPT = """
import json, sys, warnings
from datetime import UTC, datetime, timedelta
warnings.simplefilter("ignore")
import rupture
from rupture.adapters.forecasting.etas_repaired import model_for
from rupture.adapters.forecasting.etas_mizrahi import CalculatedCounts
from rupture.domain import sha256_hex
from rupture.domain.baseline_recipe import BaselineRecipe, RecipeSwitches
from rupture.pipelines.baseline_recipe import AS_PUBLISHED, FULL_REPAIR, decide
from rupture.pipelines.repaired_compare import sequence_blocks
from rupture.pipelines.repaired_recovery import BEDS, bed_region, catalogues
from tests.fixtures.forecasting.loader import fixture_region, load_fixture_catalog

out = {"code": rupture.__file__}

def say(name, recipe, fit, grid):
    out[name] = [recipe.canonical_json(), recipe.content_hash(), json.dumps(fit.parameters),
                 fit.training_catalog_hash, fit.model_id, grid.id, grid.total_expected(),
                 sha256_hex(json.dumps(grid.expected_counts).encode())]

def run(name, catalog, region, recipe, at, *, array_steps):
    model = model_for(recipe, array_steps=array_steps)
    fit = model.fit_recipe(catalog, region)
    held = model.history_for(catalog, at)
    counted = CalculatedCounts(1.0, background_parents="uniform")
    for kind, how in (("calculated", {"calculated": counted}),
                      ("simulated", {"n_simulations": 5, "seed": 1})):
        say(f"{name} {kind}", recipe, fit, model.forecast(held, at, timedelta(days=30), **how))

bed = BEDS["turkiye-2022-like"]
catalog = catalogues(bed, 0)[1]
region = bed_region(bed).model_copy(update={"cell_size_deg": 1.0})
cutoff = datetime(2012, 1, 1, tzinfo=UTC)
for switches in (AS_PUBLISHED, FULL_REPAIR):
    recipe = decide(catalog, region, cutoff, switches=switches, published_mc=4.3)
    run(f"synthetic {switches}", catalog, region, recipe, cutoff + timedelta(days=750),
        array_steps=True)  # as the runner fits
for replicate in range(3):
    for i, drawn in enumerate(catalogues(bed, replicate)):
        blocks = sequence_blocks(drawn, region)
        out[f"blocks {replicate} {i}"] = json.dumps(blocks, default=str)

catalog, region = load_fixture_catalog(), fixture_region()
cutoff = datetime(2019, 7, 1, tzinfo=UTC)
recipe = BaselineRecipe(
    region_id=region.id, design_cutoff=cutoff,
    switches=RecipeSwitches(era=True, vintage=True, aligned=True), mc=3.6, mc_source="test",
    cut_edge=3.55, law_edge=3.55, era_start=datetime(2018, 5, 1, tzinfo=UTC), b_value=None,
    b_uncertainty=None, target_floor=3.6, target_source="test", input_event_digest="test",
    input_n_events=1, input_min_origin_time=datetime(2018, 1, 1, tzinfo=UTC),
    input_max_origin_time=datetime(2019, 6, 30, tzinfo=UTC), n_in_era_at_mc=1,
    n_before_era_at_mc=1, fullest_bin=3.4, fullest_bin_margin=None, low_band_ratio=None)
run("california slice", catalog, region, recipe, cutoff, array_steps=False)
print(json.dumps(out))
"""


def _answers(source: Path) -> dict[str, object]:
    found = subprocess.run(
        [sys.executable, "-c", SCRIPT],
        cwd=REPO,
        env={**os.environ, "PYTHONPATH": f"{source}{os.pathsep}{REPO}"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert found.returncode == 0, found.stderr
    answers: dict[str, object] = json.loads(found.stdout.splitlines()[-1])
    code = Path(str(answers.pop("code"))).resolve()
    assert code == (source / "rupture" / "__init__.py").resolve(), "the other code was run"
    return answers


def test_version_1_answers_as_it_did_before_the_runner(tmp_path: Path) -> None:
    packed = subprocess.run(
        ["git", "archive", BEFORE, "src/rupture"], cwd=REPO, capture_output=True, check=False
    )
    assert packed.returncode == 0, f"needs the full git history: {packed.stderr!r}"
    with tarfile.open(fileobj=io.BytesIO(packed.stdout)) as archive:
        archive.extractall(tmp_path, filter="data")
    assert not (tmp_path / "src/rupture/pipelines/recipe_comparison_run.py").exists()
    before, now = _answers(tmp_path / "src"), _answers(REPO / "src")
    assert before.keys() == now.keys()
    assert sum(not name.startswith("blocks") for name in now) == 6
    assert any(value != "[]" for name, value in now.items() if name.startswith("blocks"))
    for name, value in now.items():
        assert value == before[name], name

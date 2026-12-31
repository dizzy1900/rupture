"""CLI verbs run end to end on the fixture (fit itself is exercised in the integration suite)."""

from __future__ import annotations

import json
import math
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pytest
from typer.testing import CliRunner, Result

from rupture.adapters.forecasting.etas_expected import FROZEN_EAST_WEST_SCALE
from rupture.adapters.forecasting.etas_mizrahi import CalculatedCounts, MizrahiETAS, load_fit
from rupture.adapters.storage.zarr_store import ZarrGridStore
from rupture.cli import app
from rupture.commands.forecast import _describe
from rupture.domain import Catalog, Region
from rupture.pipelines import io

runner = CliRunner()


def _data_dir(tmp_path: Path, catalog: Catalog, region: Region) -> Path:
    data = tmp_path / "data"
    (data / "regions" / region.id).mkdir(parents=True)
    (data / "regions" / region.id / io.REGION_FILE).write_text(
        json.dumps(region.to_geojson()), encoding="utf-8"
    )
    io.save_catalog(catalog, data / "catalogs" / region.id)
    return data


def test_issue_then_evaluate(
    tmp_path: Path, fixture_catalog: Catalog, region: Region, baselines_with_committed_fit: Path
) -> None:
    data = _data_dir(tmp_path, fixture_catalog, region)
    common = ["--data-dir", str(data)]
    res = runner.invoke(
        app,
        [
            "forecast",
            "issue",
            "--region",
            region.id,
            "--issue",
            "2019-07-01T00:00:00Z",
            "--horizon",
            "30d",
            "--counts",
            "simulated",
            "--n-simulations",
            "5",
            "--seed",
            "1",
            "--baselines",
            str(baselines_with_committed_fit),
            *common,
        ],
    )
    assert res.exit_code == 0, res.output
    forecast_id = "etas-mizrahi-california-fixture-20190701T000000Z-30d"
    assert forecast_id in res.output
    assert (data / "forecasts" / region.id / "etas-mizrahi" / f"{forecast_id}.zarr").is_dir()

    out = tmp_path / "report"
    res = runner.invoke(
        app,
        [
            "evaluate",
            "run",
            "--forecast",
            forecast_id,
            "--tests",
            "N,M",
            "--n-simulations",
            "20",
            "--seed",
            "1",
            "--out",
            str(out),
            "--no-plots",
            *common,
        ],
    )
    assert res.exit_code == 0, res.output
    assert " N: statistic=" in res.output
    assert "passed=False" in res.output
    latest = json.loads((out / "latest.json").read_text(encoding="utf-8"))
    results = io.load_results(out / latest["results"])
    assert [r.test_name.value for r in results] == ["N", "M"]
    assert latest["results"] == f"results-{results[0].target_catalog_hash[:12]}.json"
    assert (out / latest["bundle_dir"] / "target.parquet").exists()
    runs = (data / "forecasts" / region.id / "runs.jsonl").read_text(encoding="utf-8")
    assert '"kind":"issue"' in runs
    assert '"kind":"evaluate"' in runs


def test_evaluate_run_without_region_requires_explicit_waiver(
    tmp_path: Path, fixture_catalog: Catalog, region: Region, baselines_with_committed_fit: Path
) -> None:
    data = _data_dir(tmp_path, fixture_catalog, region)
    common = ["--data-dir", str(data)]
    res = runner.invoke(
        app,
        [
            "forecast",
            "issue",
            "--region",
            region.id,
            "--issue",
            "2019-07-01T00:00:00Z",
            "--baselines",
            str(baselines_with_committed_fit),
            *common,
        ],
    )
    assert res.exit_code == 0, res.output
    forecast_id = "etas-mizrahi-california-fixture-20190701T000000Z-30d-smoothed-parents"
    (data / "regions" / region.id / io.REGION_FILE).unlink()
    args = [
        "evaluate",
        "run",
        "--forecast",
        forecast_id,
        "--tests",
        "N",
        "--no-plots",
        "--out",
        str(tmp_path / "r"),
        *common,
    ]
    res = runner.invoke(app, args)
    assert res.exit_code == 1
    assert "depth filter" in res.output
    res = runner.invoke(app, [*args, "--no-depth-filter"])
    assert res.exit_code == 0, res.output
    assert "waived" in res.output


def test_issue_before_cutoff_exits_nonzero(
    tmp_path: Path, fixture_catalog: Catalog, region: Region, baselines_with_committed_fit: Path
) -> None:
    data = _data_dir(tmp_path, fixture_catalog, region)
    res = runner.invoke(
        app,
        [
            "forecast",
            "issue",
            "--region",
            region.id,
            "--issue",
            "2019-06-01T00:00:00Z",
            "--baselines",
            str(baselines_with_committed_fit),
            "--data-dir",
            str(data),
        ],
    )
    assert res.exit_code != 0
    assert isinstance(res.exception, Exception)
    assert "leakage" in str(res.exception)


def test_unknown_model_is_refused(tmp_path: Path) -> None:
    res = runner.invoke(
        app,
        ["forecast", "fit", "--region", "x", "--cutoff", "2022-01-01", "--model", "nope"],
    )
    assert res.exit_code == 2
    assert "not available" in res.output


def test_stubs_are_gone() -> None:
    for verb in (
        ["forecast", "fit"],
        ["forecast", "issue"],
        ["evaluate", "run"],
        ["evaluate", "schedule"],
    ):
        res = runner.invoke(app, [*verb, "--help"])
        assert res.exit_code == 0
        assert "not implemented" not in res.output


def _issue(data: Path, region: Region, baselines: Path, *extra: str) -> Result:
    args = ["forecast", "issue", "--region", region.id, "--issue", "2019-07-01T00:00:00Z"]
    return runner.invoke(
        app, [*args, "--baselines", str(baselines), "--data-dir", str(data), *extra]
    )


def test_a_new_forecast_is_calculated_with_one_background_law(
    tmp_path: Path, fixture_catalog: Catalog, region: Region, baselines_with_committed_fit: Path
) -> None:
    """ADR-0096: what the command issues when nothing is said, and that the old way stays apart."""
    data = _data_dir(tmp_path, fixture_catalog, region)
    new = _issue(data, region, baselines_with_committed_fit)
    assert new.exit_code == 0, new.output
    old = _issue(
        data, region, baselines_with_committed_fit,
        "--counts", "simulated", "--n-simulations", "5", "--seed", "3",
    )  # fmt: skip
    assert old.exit_code == 0, old.output

    store = ZarrGridStore(data / "forecasts")
    usual = "etas-mizrahi-california-fixture-20190701T000000Z-30d"
    issued, simulated = store.load(f"{usual}-smoothed-parents"), store.load(usual)

    model = MizrahiETAS(auxiliary_years=2.0)
    model.load_fit(load_fit(baselines_with_committed_fit, region.id), region)
    issue_time = datetime(2019, 7, 1, tzinfo=UTC)
    history = fixture_catalog.earthquakes().before(issue_time).at_least(model.fit_result.mc)  # type: ignore[union-attr]
    expected = model.forecast(
        history,
        issue_time,
        timedelta(days=30),
        calculated=CalculatedCounts(1.0, background_parents="smoothed"),
    )
    assert issued.expected_counts == expected.expected_counts
    assert issued.n_simulations is None
    published_way = model.forecast(history, issue_time, timedelta(days=30), n_simulations=5, seed=3)
    assert simulated.expected_counts == published_way.expected_counts
    assert simulated.n_simulations == 5

    # ADR-0077 decisions 5 and 6: the calculation is stored with the grid, and the total is not
    # printed alone; a simulated grid has no such record
    assert store.load_calculation(usual) is None
    assert "tail index" not in old.output
    record = store.load_calculation(issued.id)
    assert record is not None
    known = record.diagnostics
    assert known["not_covered_by_rtol"] == FROZEN_EAST_WEST_SCALE
    assert FROZEN_EAST_WEST_SCALE in new.output
    assert known["background_parents"] == "smoothed"
    assert record.cell_error is not None
    cells = np.sum([v for k, v in record.per_cell().items() if k != "cell_error"], axis=0)
    law = model.fit_result.parameters  # type: ignore[union-attr]
    above = float(issued.magnitude_bin_edges[0]) - float(known["magnitude_from"] or 0.0)
    np.testing.assert_allclose(
        issued.counts().sum(axis=1), cells * math.exp(-law["beta"] * above), rtol=1e-12
    )
    for name in ("branching_ratio", "horizon_branching_ratio", "lattice_total_background"):
        assert f"{known[name]:.4g}" in new.output, name
    for line in _describe(record):  # its wording is tested in test_background_law.py
        assert line in new.output

    runs = (data / "forecasts" / region.id / "runs.jsonl").read_text(encoding="utf-8")
    first, second = (json.loads(line)["inputs"] for line in runs.splitlines())
    assert first["calculated"] == {
        "max_horizon_branching_ratio": 1.0,
        "background_parents": "smoothed",
    }
    assert (first["n_simulations"], first["seed"]) == (None, None)
    assert (second.get("calculated"), second["n_simulations"]) == (None, 5)


@pytest.mark.parametrize(
    ("extra", "said"),
    [
        (["--seed", "1"], "--seed does nothing"),
        (["--n-simulations", "5"], "--n-simulations does nothing"),
        (
            ["--counts", "simulated", "--max-horizon-branching-ratio", "1"],
            "--max-horizon-branching-ratio does nothing",
        ),
        (["--max-horizon-branching-ratio", "0.000001"], "refused, nothing issued"),
    ],
)
def test_an_option_that_would_do_nothing_and_a_refused_fit_issue_nothing(  # noqa: PLR0917
    tmp_path: Path,
    fixture_catalog: Catalog,
    region: Region,
    baselines_with_committed_fit: Path,
    extra: list[str],
    said: str,
) -> None:
    data = _data_dir(tmp_path, fixture_catalog, region)
    res = _issue(data, region, baselines_with_committed_fit, *extra)
    assert res.exit_code == 1
    assert said in res.output
    assert not (data / "forecasts").exists()

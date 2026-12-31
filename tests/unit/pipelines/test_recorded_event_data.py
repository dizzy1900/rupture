"""The calendar cuts, the magnitude policy and the region records of recorded-event scoring.

Every row here is SYNTHETIC (see ``conftest``), in the benchmark's file layout. Rows past a cut
carry a date and nothing else that can be read: they test only that they are refused.
"""

from __future__ import annotations

import ast
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pytest

from rupture.adapters.catalogs import earthquakenpp as enpp
from rupture.adapters.forecasting.etas_mizrahi import MizrahiETAS
from rupture.domain import Catalog, MagnitudePolicy
from rupture.domain.recorded_events import BinnedMagnitudeLaw, CompletenessCurve
from rupture.pipelines import completeness_curve_fit as ccf
from rupture.pipelines import completeness_curve_run as ccr
from rupture.pipelines import etas_pin_regression as pin
from rupture.pipelines import recorded_event_data as red
from rupture.pipelines import recorded_event_fast_check as fast_check
from rupture.pipelines import recorded_event_inputs as inputs
from rupture.pipelines import recorded_event_timing as timing
from tests.unit.catalogs.conftest import FIXTURES, REPO_ROOT
from tests.unit.pipelines.conftest import N_INSIDE, ORIGIN, synthetic_lines, write_benchmark

LOADABLE = ("ComCat_25", "SCEDC_20", "SCEDC_25", "SCEDC_30")
LATE = ("WHITE_06", "SanJac_10", "SaltonSea_10")
SRC = REPO_ROOT / "src" / "rupture"


def _doctored(name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Four SYNTHETIC rows, then rows at and after each cut whose magnitude cannot be parsed."""
    when = ("1998-01-01 00:00:00", "2006-12-31 23:59:59", "2007-01-01 00:00:00")
    late = [f"late{i},{t},-117.0,35.0,UNREADABLE" for i, t in enumerate(when)]
    return write_benchmark(name, [*synthetic_lines()[:4], *late], tmp_path, monkeypatch)


@pytest.mark.parametrize("name", LOADABLE)
def test_no_row_past_the_cut_is_read_from_any_californian_dataset(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _doctored(name, tmp_path, monkeypatch)
    catalog = red.load_before_cut(name, local_root=root)
    assert 0 < len(catalog) <= 4
    assert max(e.origin_time for e in catalog.events) < red.WORKFLOW_READ_END
    # The doctored rows would have raised had anything but their timestamp been read.
    with pytest.raises(ValueError, match="UNREADABLE"):
        enpp.EarthquakeNppSource(name, local_root=root).load_development()


def test_the_loader_drops_a_row_outside_the_polygon(catalog: Catalog, raw_catalog: Catalog) -> None:
    west, south, east, north = red.benchmark_region("ComCat_25").bbox()
    stray = [e for e in raw_catalog.events if e.source_event_id == "synthetic-outside"]
    assert len(stray) == 1
    assert west < stray[0].longitude < east
    assert south < stray[0].latitude < north
    assert len(raw_catalog) == N_INSIDE + 1
    assert {e.id for e in raw_catalog.events} - {e.id for e in catalog.events} == {stray[0].id}


def test_the_loader_checks_what_the_adapter_returned(
    raw_catalog: Catalog, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The parser drops late rows. If it ever lets one through, loading still fails."""
    event = raw_catalog.events[0].model_copy(update={"origin_time": red.WORKFLOW_READ_END})
    late = raw_catalog.model_copy(update={"events": (event,)})
    monkeypatch.setattr(enpp.EarthquakeNppSource, "fetch", lambda *_: late)
    with pytest.raises(red.CalendarCutError, match="load ComCat_25"):
        red.load_before_cut("ComCat_25")


def test_the_loader_reads_the_downloaded_file_and_never_the_network(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def no_network(*_: object) -> None:
        pytest.fail("went to the network")

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(enpp, "_fetch_pinned", no_network)
    with pytest.raises(enpp.EarthquakeNppError, match="fetch-earthquakenpp"):
        red.load_before_cut("ComCat_25")
    write_benchmark("ComCat_25", synthetic_lines(), tmp_path / enpp.LOCAL_DIR, monkeypatch)
    assert len(red.load_before_cut("ComCat_25")) == N_INSIDE


@pytest.mark.parametrize("name", LOADABLE)
@pytest.mark.parametrize("base", [red.WORKFLOW_READ_END, red.CALENDAR_CUT])
def test_asking_past_either_cut_raises(name: str, base: datetime) -> None:
    with pytest.raises(red.CalendarCutError):
        red.load_before_cut(name, before=base + timedelta(seconds=1), offline_fixtures=FIXTURES)


@pytest.mark.parametrize("name", LATE)
def test_datasets_that_begin_after_the_cut_have_nothing_to_give(name: str) -> None:
    with pytest.raises(red.NoDataBeforeCutError):
        red.load_before_cut(name, offline_fixtures=FIXTURES)


def test_every_benchmark_dataset_is_classified() -> None:
    assert set(LOADABLE) | set(LATE) == red.CALIFORNIAN_DATASETS
    others = set(enpp.DATASETS) - red.CALIFORNIAN_DATASETS
    assert all(n.startswith("synthetic") or "Japan" in n for n in others), others
    for name in (*others, "ComCat_30"):
        with pytest.raises(ValueError, match="is not one of"):
            red.load_before_cut(name)


# ------------------------------------------------------------------------------ entry points
def _redated(catalog: Catalog, instant: datetime) -> Catalog:
    last = catalog.events[-1].model_copy(update={"origin_time": instant})
    return catalog.model_copy(update={"events": (*catalog.events[:-1], last)})


@pytest.mark.parametrize("instant", [red.WORKFLOW_READ_END, red.CALENDAR_CUT])
def test_every_entry_point_refuses_one_row_at_the_cut(catalog: Catalog, instant: datetime) -> None:
    region = red.benchmark_region("ComCat_25")
    bad = _redated(catalog, instant)
    late = red.to_rows(bad, region, "ComCat_25", ORIGIN)
    law = BinnedMagnitudeLaw.gutenberg_richter(beta=2.3, m_ref=2.5, delta_m=0.1, m_top=8.95)
    point = ccf.CurvePoint(4.5, 0.75, 0.25)
    everything = np.ones(len(late), dtype=bool)
    calls: dict[str, Callable[[], object]] = {
        "raw_curve": lambda: ccf.raw_curve(late, 4.5, 0.75, m_ref=2.5),
        "likelihood_surface": lambda: ccf.likelihood_surface(
            late,
            everything,
            ccf.detection_tables(law, np.asarray([0.25])),
            law=law,
            a_values=np.asarray([4.5]),
            b_values=np.asarray([0.75]),
            block=np.zeros(len(late), dtype=np.int64),
            n_blocks=1,
        ),
        "judge": lambda: ccf.judge(late, law, point, 0.0, 1.0),
        "quiet_law": lambda: ccr.quiet_law(late, red.FIT_START, red.FIT_END),
        "sequences": lambda: ccr.sequences(late, 0.0, 1.0),
        "invert": lambda: pin.invert(bad, region, instant, MizrahiETAS()),
        "scoring_inputs": lambda: inputs.scoring_inputs(
            late,
            region,
            law=law,
            curve=CompletenessCurve(coefficients=point.coefficients(), sigma=0.25),
            window=(0.0, 1.0),
        ),
        "reference_errors": lambda: fast_check.reference_errors(
            late, region, model="E1", window=(0.0, 1.0)
        ),
        "refinement_move": lambda: fast_check.refinement_move(
            late, region, model="E1", window=(0.0, 1.0)
        ),
        "time_one_pass": lambda: timing.time_one_pass(late, region, model="E1", window=(0.0, 1.0)),
    }
    guarded = {
        f.__name__
        for module in (ccf, ccr, pin, inputs, timing, fast_check)
        for f in vars(module).values()
        if getattr(f, "__requires_cut__", False)
    }
    assert set(calls) == guarded
    for name, call in calls.items():
        with pytest.raises(red.CalendarCutError, match=name):
            call()


def test_the_guard_refuses_to_check_nothing_and_knows_a_synthetic_catalogue(
    rows: red.RecordedRows,
) -> None:
    @red.requires_cut
    def count(data: object) -> int:
        return len(data)  # type: ignore[arg-type]

    assert count(rows) == len(rows)
    with pytest.raises(TypeError, match="nothing was checked"):
        count([1, 2])
    synthetic = replace(rows, dataset="SYNTHETIC-x", origin=None)
    assert count(synthetic) == len(rows)
    with pytest.raises(ValueError, match="needs an origin"):
        replace(rows, origin=None)
    with pytest.raises(ValueError, match="SYNTHETIC one has none"):
        replace(rows, dataset="SYNTHETIC-x")


def _scoped_modules() -> list[Path]:
    names = ("recorded_event*", "completeness_curve_*", "synthetic_magnitude_cap*", "etas_pin_*")
    found = [p for n in names for p in (SRC / "pipelines").glob(f"{n}.py")]
    return sorted(found) + sorted((SRC / "scoring").glob("recorded*/**/*.py"))


READS_OWN_FILES = {
    "completeness_curve_run.py": {"read_text", "load"},  # evidence JSON, its own .npy parts
    "completeness_curve_synthetic.py": {"read_text"},  # its own SYNTHETIC chunks
    "etas_pin_regression.py": {"read_text"},  # the result files it compares
    "synthetic_magnitude_cap.py": {"load"},  # its own .npy chunks
    "recorded_event_checks.py": {"read_text"},  # its own SYNTHETIC chunks
    "recorded_event_fast_check.py": {"read_text"},  # the result files it combines
    "recorded_event_gate_diagnosis.py": {"read_text"},  # its own SYNTHETIC chunks
    "recorded_event_gradient_check.py": {"read_text"},  # the result files it combines
    "recorded_event_map_check.py": {"read_text"},  # the result files it combines
    "score.py": {"read_bytes", "load"},  # its own source code, its checkpoints
}
"""What each module may open. Every other way to read a file is refused in every module."""


def test_only_the_guarded_loader_touches_benchmark_files() -> None:
    """No other module of this work may name a loader, the 2018-2019 fixture or a file reader."""
    forbidden = {
        "parse_earthquakenpp_csv",
        "EarthquakeNppSource",
        "load_development",
        "load_split",
        "read_csv",
        "DictReader",
        "load_fixture_dir",
        "reader",
        "genfromtxt",
        "loadtxt",
        "fromfile",
        "fromregex",
        "memmap",
        "read_table",
        "read_parquet",
        "read_text",
        "read_bytes",
        "open",
        "open_text",
        "load",
    }
    modules = _scoped_modules()
    assert len(modules) >= 6
    for path in modules:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        names |= {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
        names |= {
            a.name
            for n in ast.walk(tree)
            if isinstance(n, ast.ImportFrom | ast.Import)
            for a in n.names
        }
        strings = {
            n.value
            for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str)
        }
        if path.name != "recorded_event_data.py":
            assert names & forbidden <= READS_OWN_FILES.get(path.name, set()), path
        assert not any("fixtures/forecasting" in s for s in strings), path


def test_public_functions_that_take_a_catalogue_are_guarded() -> None:
    for path in _scoped_modules():
        if path.name == "recorded_event_data.py" or "pipelines" not in path.parts:
            continue
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            if not isinstance(node, ast.FunctionDef) or node.name.startswith("_"):
                continue
            taken = {
                ast.unparse(a.annotation)
                for a in (*node.args.args, *node.args.kwonlyargs)
                if a.annotation is not None
            }
            if taken & {"RecordedRows", "Catalog"}:
                assert "requires_cut" in {ast.unparse(d) for d in node.decorator_list}, node.name


# ------------------------------------------------------------------------------ magnitudes, regions
def test_magnitude_policy_is_explicit_and_applied_once(
    catalog: Catalog, raw_catalog: Catalog
) -> None:
    main = catalog.events[0]
    assert (main.mw, main.magnitude.value) == (7.3, 7.3)
    assert all(e.mw_conversion == red.ASSUMED_MW_CONVERSION for e in catalog.events)
    second = catalog.events[1]
    assert second.magnitude.value == 5.77
    assert second.mw == 5.8
    assert "ASSUMED" in (catalog.notes or "")
    region = red.benchmark_region("ComCat_25")
    with pytest.raises(ValueError, match="already carry mw"):
        red.apply_magnitude_policy(catalog, region)
    strict = region.model_copy(update={"magnitude_policy": MagnitudePolicy.STRICT})
    with pytest.raises(ValueError, match="publishes no magnitude type"):
        red.apply_magnitude_policy(raw_catalog, strict)


def test_binning_is_half_up_and_keeps_what_the_benchmark_keeps() -> None:
    assert [red.bin_magnitude(v, 0.1) for v in (2.45, 2.449, 2.5, 2.54, 2.55, 3.05)] == [
        2.5,
        2.4,
        2.5,
        2.5,
        2.6,
        3.1,
    ]


def test_the_etas_adapter_sees_nothing_before_the_policy_and_everything_after(
    catalog: Catalog, raw_catalog: Catalog
) -> None:
    region = red.benchmark_region("ComCat_25")
    model = MizrahiETAS()
    end = datetime(1993, 1, 1, tzinfo=UTC)
    assert len(raw_catalog.at_least(2.5)) == 0
    assert len(model.training_slice(catalog, region, end, 2.5)) == len(catalog) == N_INSIDE


@pytest.mark.parametrize("name", LOADABLE)
def test_region_area_reproduces_the_benchmarks_own_run(name: str) -> None:
    """The benchmark's ETAS logs print the area of the polygon they used."""
    from etas.inversion import polygon_surface  # noqa: PLC0415
    from shapely.geometry import Polygon  # noqa: PLC0415

    region = red.benchmark_region(name)
    logged = red.UPSTREAM_AREA_KM2[enpp.DATASETS[name].file_key]
    area = polygon_surface(Polygon([(lat, lon) for lon, lat in region.polygon]))
    assert area == pytest.approx(logged, rel=1e-9)
    assert region.mc is None
    assert region.target_min_magnitude == enpp.DATASETS[name].mc


def test_no_region_record_for_other_datasets() -> None:
    with pytest.raises(ValueError, match="no region record"):
        red.benchmark_region("WHITE_06")


def test_rows_keep_time_to_the_second_over_decades(
    catalog: Catalog, rows: red.RecordedRows
) -> None:
    gap = (catalog.events[1].origin_time - catalog.events[0].origin_time) / timedelta(days=1)
    assert rows.days[1] - rows.days[0] == pytest.approx(gap, abs=1e-11)
    assert rows.day_of(ORIGIN) == 0.0
    assert rows.bin_index[0] == 48

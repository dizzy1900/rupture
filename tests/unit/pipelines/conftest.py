"""A SYNTHETIC file in the benchmark's CSV layout. No earthquake is in it.

No real EarthquakeNPP slice from before 1998 may be published here, so the parser, the calendar
guard and the arithmetic are tested on rows drawn from a declared aftershock sequence. They say
nothing about California. The digest the loader pins is replaced for the length of a test: that is
the only way such a file can be read at all.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pytest

from rupture.adapters.catalogs import earthquakenpp as enpp
from rupture.domain import Catalog, sha256_hex
from rupture.pipelines import recorded_event_data as red

HEADER = "id,time,longitude,latitude,magnitude"
N_INSIDE = 300
ORIGIN = datetime(1971, 1, 1, tzinfo=UTC)
OUTSIDE = "synthetic-outside,1992-06-28 12:00:00,-113.0,43.0,4.0"
"""Inside the bounding box of the California polygon and outside the polygon itself."""


def synthetic_lines() -> list[str]:
    """An M 7.3, an M 5.77 and 298 smaller SYNTHETIC rows over the following three weeks."""
    rng = np.random.default_rng(19920628)
    start = datetime(1992, 6, 28, 11, 57, 34, tzinfo=UTC)
    delays = np.sort(np.geomspace(2e-3, 20.0, N_INSIDE - 1) * rng.uniform(0.9, 1.0, N_INSIDE - 1))
    magnitudes = np.concatenate(([7.3, 5.77], 2.5 + rng.exponential(1 / 2.3, N_INSIDE - 2)))
    lines = []
    for i, magnitude in enumerate(np.minimum(magnitudes, 7.3)):
        when = start + timedelta(days=0.0 if i == 0 else float(delays[i - 1]))
        lon, lat = -116.4 + rng.uniform(-0.4, 0.4), 34.2 + rng.uniform(-0.4, 0.4)
        lines.append(f"synthetic-{i},{when:%Y-%m-%d %H:%M:%S},{lon:.4f},{lat:.4f},{magnitude:.2f}")
    return lines


def write_benchmark(
    name: str, lines: list[str], root: Path, monkeypatch: pytest.MonkeyPatch
) -> Path:
    """Lay ``lines`` out under ``root`` as dataset ``name`` and pin their digest for the test."""
    payload = "\n".join([HEADER, *lines]).encode() + b"\n"
    spec = enpp.DATASETS[name]
    monkeypatch.setitem(enpp.DATASETS, name, replace(spec, sha256=sha256_hex(payload)))
    path = root / spec.path
    path.parent.mkdir(parents=True)
    path.write_bytes(payload)
    return root


@pytest.fixture(scope="session")
def raw_catalog(tmp_path_factory: pytest.TempPathFactory) -> Catalog:
    """The SYNTHETIC rows as the adapter returns them: no polygon, no ``mw``."""
    with pytest.MonkeyPatch.context() as patch:
        lines = [*synthetic_lines(), OUTSIDE]
        root = write_benchmark("ComCat_25", lines, tmp_path_factory.mktemp("raw"), patch)
        return enpp.EarthquakeNppSource("ComCat_25", local_root=root).load_development()


@pytest.fixture(scope="session")
def catalog(tmp_path_factory: pytest.TempPathFactory) -> Catalog:
    """The SYNTHETIC rows through the guarded loader."""
    with pytest.MonkeyPatch.context() as patch:
        lines = [*synthetic_lines(), OUTSIDE]
        root = write_benchmark("ComCat_25", lines, tmp_path_factory.mktemp("cut"), patch)
        return red.load_before_cut("ComCat_25", local_root=root)


@pytest.fixture(scope="session")
def rows(catalog: Catalog) -> red.RecordedRows:
    """The same rows as arrays. They carry the dataset's name so that the calendar guard acts."""
    return red.to_rows(catalog, red.benchmark_region("ComCat_25"), "ComCat_25", ORIGIN)


@pytest.fixture(scope="session")
def recipe_repository(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A committed repository of the SYNTHETIC recipe comparison, without its registration."""
    from tests.unit.pipelines import synthetic_recipes  # noqa: PLC0415
    from tests.unit.preregistration.test_gate import _commit, _init_repo, _run_git  # noqa: PLC0415

    root = tmp_path_factory.mktemp("recipes") / "repo"
    root.mkdir()
    synthetic_recipes.write_repository(root, synthetic_recipes.catalog())
    _init_repo(root)
    _run_git(root, "add", ".")
    _commit(root, "synthetic region and fits")
    return root

"""The frozen stage 1 file, as the calibration reads it."""

from __future__ import annotations

from pathlib import Path

import pytest

from rupture.scoring.calibration.frozen import Frozen, load_frozen

ROOT = Path(__file__).resolve().parents[4]


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return ROOT


@pytest.fixture(scope="session")
def frozen(repo_root: Path) -> Frozen:
    return load_frozen(repo_root)

"""The frozen stage 2 file, and an invented one with the same wording."""

from __future__ import annotations

from pathlib import Path

import pytest

from rupture.scoring.calibration.stage2_frozen import Stage2, load_stage2
from tests.unit.scoring.calibration.stage2.made_up import made_up


@pytest.fixture(scope="session")
def stage2(repo_root: Path) -> Stage2:
    """The frozen file. No test draws from its streams."""
    return load_stage2(repo_root)


@pytest.fixture(scope="session")
def invented2(stage2: Stage2) -> Stage2:
    return made_up(stage2)

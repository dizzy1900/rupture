"""SYNTHETIC catalogues for the recorded-event engine's tests. Nothing here is data.

This directory deliberately has its own ``conftest``: the one under ``tests/unit/scoring`` imports
the Californian 2018-2019 fixture loader, and no test of the recorded-event score may read a
Californian event at or after 1998-01-01 (ADR-0078).
"""

from __future__ import annotations

import contextlib
import math
import subprocess
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from rupture.domain.recorded_events import BinnedMagnitudeLaw
from rupture.scoring.recorded_event.geometry import RegionGeometry
from rupture.scoring.recorded_event.score import EngineOptions
from rupture.scoring.recorded_event.synthetic import (
    SYNTHETIC_CURVE,
    TRUE_PARAMETERS,
    SyntheticCatalogue,
    SyntheticSetup,
    Thinning,
    simulate,
)

SMALL = EngineOptions(source_block=64, target_block=16, piece_block=16)
"""Blocks far smaller than any catalogue here, so every test crosses block boundaries."""


def small_setup(
    thinning: Thinning = "hard",
    *,
    sigma: float = 0.0,
    auxiliary_days: float = 40.0,
    end_days: float = 240.0,
) -> SyntheticSetup:
    """The engine's default SYNTHETIC process on a shorter span, so one score takes ~0.1 s."""
    return SyntheticSetup(
        parameters=TRUE_PARAMETERS,
        law=BinnedMagnitudeLaw.gutenberg_richter(
            beta=math.log(10.0), m_ref=3.0, delta_m=0.1, m_top=7.45
        ),
        curve=SYNTHETIC_CURVE,
        geometry=RegionGeometry(((0.0, 1.0), (4.0, 1.0), (4.0, 5.0), (0.0, 5.0))),
        auxiliary_days=auxiliary_days,
        end_days=end_days,
        thinning=thinning,
        sigma=sigma,
    )


def draw(
    setup: SyntheticSetup, seed: int, *, min_raised_targets: int = 5, min_below_curve: int = 0
) -> SyntheticCatalogue:
    """The first realisation from ``seed`` onwards that has raised steps worth testing."""
    for offset in range(200):
        cat = simulate(np.random.default_rng([20261229, seed, offset]), setup)
        lo, hi = setup.window
        inside = (cat.days >= lo) & (cat.days < hi) & cat.recorded
        raised = inside & (cat.level > 0) & (cat.bin_index >= cat.level)
        below = cat.recorded & (cat.bin_index < cat.level)
        if int(raised.sum()) >= min_raised_targets and int(below.sum()) >= min_below_curve:
            return cat
    msg = "no SYNTHETIC realisation with raised steps in 200 draws"
    raise RuntimeError(msg)


@pytest.fixture(scope="session")
def hard_catalogue() -> SyntheticCatalogue:
    return draw(small_setup("hard"), 1)


@pytest.fixture(scope="session")
def soft_catalogue() -> SyntheticCatalogue:
    return draw(small_setup("soft", sigma=0.2), 2, min_below_curve=5)


@pytest.fixture(scope="session")
def complete_catalogue() -> SyntheticCatalogue:
    return draw(small_setup("none"), 3)


@pytest.fixture(scope="session")
def tiny_catalogue() -> SyntheticCatalogue:
    """About a hundred events: small enough for a pair-by-pair quadrature of the compensator."""
    setup = small_setup("soft", sigma=0.2, auxiliary_days=20.0, end_days=90.0)
    return draw(setup, 4, min_raised_targets=3, min_below_curve=2)


ELEMENTWISE = [
    "exp",
    "expm1",
    "log",
    "log10",
    "log1p",
    "power",
    "sin",
    "cos",
    "arcsin",
    "sinh",
    "cosh",
    "arcsinh",
    "arctan2",
    "hypot",
]


def round_by_position(real: Callable[..., Any]) -> Callable[..., Any]:
    """``real``, its last digit moved by an amount set by the array's shape and the place in it."""

    def nudged(*args: Any, **kwargs: Any) -> Any:
        out = real(*args, **kwargs)
        if not isinstance(out, np.ndarray) or out.size < 2:
            return out
        steps = np.random.default_rng([out.size, *out.shape]).integers(-1, 2, out.shape)
        return np.where(steps == 0, out, np.nextafter(out, np.where(steps > 0, np.inf, -np.inf)))

    return nudged


@contextlib.contextmanager
def engine_at(commit: str, name: str, root: Path) -> Iterator[str]:
    """The engine as it stood at ``commit``, read from git, importable as the package ``name``."""
    repo, engine = Path(__file__).resolve().parents[3], "src/rupture/scoring/recorded_event"

    def git(*what: str) -> str:
        command = ["git", "-C", repo, *what]
        shown = subprocess.run(command, capture_output=True, text=True, check=False)
        assert shown.returncode == 0, f"needs the full history (as validate-prereg does): {shown}"
        return shown.stdout

    package = root / name
    package.mkdir()
    paths = [p for p in git("ls-tree", "--name-only", commit, f"{engine}/").split() if ".py" in p]
    for path in [*paths, "src/rupture/domain/fixed_blocks.py"]:
        text = git("show", f"{commit}:{path}")
        text = text.replace("rupture.scoring.recorded_event", name)
        text = text.replace("rupture.domain.fixed_blocks", f"{name}.fixed_blocks")
        text = text.replace("from rupture.domain import fixed_blocks", "from . import fixed_blocks")
        (package / Path(path).name).write_text(text)
    sys.path.insert(0, str(root))
    try:
        yield name
    finally:
        sys.path.remove(str(root))
        for module in [n for n in sys.modules if n.split(".")[0] == name]:
            del sys.modules[module]

"""The SYNTHETIC example sent with docs/expert-questions/1-statistician-interval.md stays true."""

import importlib.util
from pathlib import Path

import numpy as np
import pytest

from rupture.scoring.calibration.frozen import load_frozen

ROOT = Path(__file__).resolve().parents[3]
EXAMPLE = ROOT / "docs" / "expert-questions" / "example"


@pytest.fixture(scope="module")
def example():
    spec = importlib.util.spec_from_file_location("try_a_method", EXAMPLE / "try_a_method.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def committed():
    return np.loadtxt(EXAMPLE / "counts-heavy-quiet-55.csv", delimiter=",", dtype=int)


def test_the_t_interval_fails_on_the_committed_counts_as_the_page_says(example, committed):
    means = example.SETTINGS[0][2]
    above, below = example.judge(example.t_interval, committed, means)
    assert (above, below) == (5, 217)
    assert "| t | **222** |" in (EXAMPLE / "README.md").read_text(encoding="utf-8")


def test_the_textbook_bounds_hold_on_the_committed_counts_and_seldom_show_anything(
    example, committed
):
    means = example.SETTINGS[0][2]
    above, below = example.judge(example.textbook_bounds, committed, means)
    assert (above, below) == (1, 0)
    assert max(example.finds(example.textbook_bounds, committed, means)) < 200


def test_the_two_forecasts_tie_exactly(example):
    means = np.array(example.UNEVEN)
    difference = example.score_difference(means, example.A_TIE * means, example.B_TIE * means)
    assert np.abs(difference).max() < 1e-12


def test_the_set_up_is_the_frozen_one(example):
    frozen = load_frozen(ROOT)
    row = frozen.row("CAL-B")
    assert f"A = {example.A_TIE} times" in row["pair"]
    assert row["accept_if"]["misses"]["max_count"] == example.MAX_MISSES
    assert row["accept_if"]["misses_on_either_side"]["max_count"] == example.MAX_ONE_SIDE
    for law, name in (("heavy", "turkiye"), ("lighter", "nepal")):
        published = frozen.raw["exponents"][name]
        assert example.LAWS[law] == (published["alpha"], published["beta"])


@pytest.mark.parametrize(("law", "expected"), [("heavy", 3.2467), ("lighter", 1.8129)])
def test_the_counts_have_the_stated_mean_and_spread(example, law, expected):
    draws = example.draw_counts(np.random.default_rng(7), np.full(110, 0.9), example.LAWS[law])
    assert draws.mean() == pytest.approx(0.9, rel=0.02)
    assert draws.var() / draws.mean() == pytest.approx(expected, rel=0.06)

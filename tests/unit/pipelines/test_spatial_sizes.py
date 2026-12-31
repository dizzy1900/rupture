"""The size program behind the spatial calibration plan. Everything here is SYNTHETIC."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from rupture.pipelines import spatial_sizes as sizes

ROOT = Path(__file__).resolve().parents[3]


def events(times: list[float], parents: list[int]) -> sizes.Schedule:
    n = len(times)
    return sizes.Schedule(
        np.array(times), np.full(n, 28.0), np.full(n, 84.0), np.full(n, 5.0), np.array(parents)
    )


def test_a_window_root_is_the_first_ancestor_born_in_the_same_window() -> None:
    issue = sizes.BURN_IN_DAYS
    # before the issue; its child in window 0; that one's child in window 0; its child in window 1
    held = events([issue - 1, issue + 1, issue + 2, issue + 31, issue + 32], [-1, 0, 1, 2, 3])
    assert sizes.window_roots(held).tolist() == [0, 1, 1, 3, 3]


def test_the_nearest_tie_has_no_gain_and_is_a_quarter_of_the_gain_away_when_small() -> None:
    p = np.array([0.5, 0.5])
    q = np.array([0.49, 0.51])
    r = np.log(p / q)
    gain = float(p @ r)
    assert sizes.tie_divergence(p, r) == pytest.approx(gain / 4.0, rel=1e-2)


def test_lineage_survives_the_merge_of_a_planted_sequence() -> None:
    where = sizes.setting(ROOT, "nepal_etas")
    for held in sizes.schedules(where, "aftershock_1h", 3, seed=5):
        assert np.all(np.diff(held.time) >= 0.0)
        child = np.flatnonzero(held.parent >= 0)
        assert np.all(held.time[held.parent[child]] < held.time[child])
        planted = int(np.argmin(np.abs(held.magnitude - 7.9)))
        assert held.magnitude[planted] == pytest.approx(7.9)
        assert np.sum(held.parent == planted) > 10
        targets, clusters = sizes.cluster_table(where, held)
        assert np.all(clusters <= targets)
        assert np.all((clusters > 0) == (targets > 0))


def test_forecasts_read_nothing_at_or_after_the_issue() -> None:
    where = sizes.setting(ROOT, "nepal_etas")
    held = sizes.schedules(where, "quiet", 1, seed=5)[0]
    before = held.time < sizes.BURN_IN_DAYS
    cut = sizes.Schedule(
        *(getattr(held, n)[before] for n in ("time", "latitude", "longitude", "magnitude")),
        parent=held.parent[before],
    )
    assert np.array_equal(sizes.cell_rates(where, held, 0), sizes.cell_rates(where, cut, 0))

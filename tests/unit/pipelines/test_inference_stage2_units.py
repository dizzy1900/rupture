"""SYNTHETIC. What a Bed T unit hands to which row, on an invented bed with invented seeds.

Each count is put together here a second time from the batch's own arrays: which ``C``, which
schedules and which side a unit used cannot be seen in a finished run.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from rupture.pipelines import inference_stage2_units as units
from rupture.pipelines.inference_bed_t import BedT, History
from rupture.scoring.calibration.stage2_bounds import detection_flags, miss_flags, pc_1
from rupture.scoring.calibration.stage2_frozen import BED_T, Stage2, load_stage2
from tests.unit.scoring.calibration.stage2.made_up import made_up_whole

ROOT = Path(__file__).resolve().parents[3]


def _invented(centre: float, schedules: int) -> Stage2:
    """The invented file with another ``C`` and another number of schedules in a batch."""
    raw = made_up_whole(load_stage2(ROOT))
    row, seeds = raw["rows"]["RANK-T"], raw["seeds"]
    key = "challengers_for_test_of_B_law"
    assert "C = 0.950 (Türkiye)" in row[key]
    assert "Bed T: 2 schedules" in seeds["batch"]
    row[key] = row[key].replace("C = 0.950 (Türkiye)", f"C = {centre} (Türkiye)")
    seeds["batch"] = seeds["batch"].replace("Bed T: 2 sch", f"Bed T: {schedules} sch")
    return Stage2(raw=raw, blob="unit-test")


def _add_to_every_window(monkeypatch: pytest.MonkeyPatch, extra: int) -> None:
    """Too many events for the law, so that the bounds miss and the tests reject often."""
    held = BedT.window_counts
    monkeypatch.setattr(BedT, "window_counts", lambda bed, history: held(bed, history) + extra)


def _count(flags: dict[str, np.ndarray], where: np.ndarray | None = None) -> dict[str, int]:
    kept = slice(None) if where is None else where
    return {name: int(np.count_nonzero(flag[kept])) for name, flag in flags.items()}


def _under(prefix: str, counts: dict[str, int]) -> dict[str, int]:
    return {f"{prefix}|{name}": n for name, n in counts.items()}


def test_the_intervals_get_the_files_c_and_the_selected_schedules(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _add_to_every_window(monkeypatch, 1)
    centre, planted = 2.0, 4.4
    frozen = _invented(centre, 60)
    config = frozen.bed_t_config("turkiye", "quiet")
    made = units.Batch(frozen, BED_T, config, 1)
    largest = np.array([made.bed.largest_magnitudes(h).max() for h in made.histories])
    chosen = largest >= planted
    misses = miss_flags(frozen, made.counts, made.mu, centre)
    expected = _count(misses | detection_flags(frozen, made.counts, made.mu))
    expected |= _under("PC-1", pc_1(frozen, made.counts, made.mu))
    expected |= _under("selected", _count(misses, chosen) | {"schedules": int(chosen.sum())})
    assert units.bed_t_paths(frozen, config, 1) == expected
    # and neither the schedules' own mean nor the unselected schedules would have gone unseen
    assert 0 < chosen.sum() < chosen.size
    assert _count(misses, chosen) != _count(misses)
    assert _count(miss_flags(frozen, made.counts, made.mu, float(made.mu.mean()))) != _count(misses)


def test_only_quiet_schedules_are_selected_from() -> None:
    frozen = _invented(2.0, 2)
    out = units.bed_t_paths(frozen, frozen.bed_t_config("turkiye", "aftershock_1h"), 1)
    assert not any(name.startswith("selected|") for name in out)


def test_the_rank_rows_get_the_files_c_and_the_selected_schedules(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Every window holds six events too many, so a test of the high side rejects everywhere.

    ``C`` lies above every ``mu_w``, so the pooled challenger is on that side in every window.
    """
    _add_to_every_window(monkeypatch, 6)
    frozen = _invented(50.0, 2)
    config = frozen.bed_t_config("turkiye", "quiet")
    made = units.Batch(frozen, BED_T, config, 1)
    assert made.mu.max() < 50.0

    def largest(history: History) -> float:
        inside = history.times >= frozen.clock.burn_in_days
        return float(history.magnitudes[inside].max())

    rules = {
        "planted_magnitude": np.array([largest(h) >= 4.4 for h in made.histories]),
        "lower_magnitude": np.array([largest(h) >= 3.9 for h in made.histories]),
        "half_in_one_window": np.array([False, False]),
    }
    assert rules["planted_magnitude"].tolist() == [False, True]
    for s in (0, 1):
        assert made.tests(s)[0].signs["pooled"].tolist() == [1] * frozen.clock.n_windows
    seen = [made.tests(s)[0].seed_free((-6, 6), (0.05, 0.025)) for s in (0, 1)]
    flags = {name: np.concatenate([one[name] for one in seen]) for name in seen[0]}
    out = units.bed_t_ranks(frozen, config, 1)
    assert {name: out[name] for name in flags} == _count(flags)
    for rule, chosen in rules.items():
        held = {k: n for k, n in out.items() if k.startswith(f"{rule}|")}
        assert held == _under(rule, _count(flags, chosen) | {"schedules": int(chosen.sum())})
    for name in ("total", "location_high", "b_law:6@0.05", "b_law:pooled@0.025"):
        assert (out[name], out[f"planted_magnitude|{name}"]) == (2, 1), name
    for name in ("location_low", "b_law:-6@0.05"):
        assert out[name] == 0, name
    assert out["randomised|b_law:pooled"] == 2

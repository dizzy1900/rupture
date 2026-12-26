"""Sequence blocks on invented (SYNTHETIC) catalogues: 30-day windows, threshold 4.5."""

from __future__ import annotations

import pytest

from rupture.scoring.sequence_blocks import SequenceBlocks, sequence_blocks


def _blocks(*events: tuple[float, float], n_windows: int = 20) -> SequenceBlocks:
    return sequence_blocks(
        [day for day, _ in events],
        [magnitude for _, magnitude in events],
        target_threshold=4.5,
        n_windows=n_windows,
        window_days=30.0,
    )


def test_a_block_is_the_anchor_window_and_the_five_after_it() -> None:
    found = _blocks((95.0, 6.5), (100.0, 6.4))
    assert found.blocks == ((3, 9),)
    assert found.k_seq == 1
    assert found.background == (0, 1, 2, *range(9, 20))


def test_window_edges_are_half_open() -> None:
    assert _blocks((90.0, 6.5)).blocks == ((3, 9),)
    assert _blocks((89.999, 6.5)).blocks == ((2, 8),)


def test_blocks_merge_when_they_share_a_window_and_not_when_they_touch() -> None:
    assert _blocks((0.0, 7.0), (150.0, 7.0)).blocks == ((0, 11),)
    assert _blocks((0.0, 7.0), (180.0, 7.0)).blocks == ((0, 6), (6, 12))


def test_a_block_is_truncated_at_the_end_and_later_anchors_are_outside() -> None:
    assert _blocks((580.0, 7.0), (600.0, 9.0)).blocks == ((19, 20),)


def test_an_anchor_before_the_schedule_marks_the_windows_it_reaches() -> None:
    assert _blocks((-170.0, 7.0)).blocks == ((0, 1),)
    assert _blocks((-30.0, 7.0)).blocks == ((0, 5),)
    assert _blocks((-180.0, 7.0)).blocks == ()


def test_a_schedule_without_anchors_has_no_block() -> None:
    assert _blocks((10.0, 6.4)).k_seq == 0


def test_mismatched_input_is_refused() -> None:
    with pytest.raises(ValueError, match="magnitudes"):
        sequence_blocks([1.0], [], target_threshold=4.5, n_windows=3, window_days=30.0)

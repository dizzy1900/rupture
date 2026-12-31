"""``--shard K/N``: run one of N disjoint parts of the tests, which together are all of them.

CI runs the offline suite in parts because it had grown to most of its job's 30 minutes. A test's
part depends on its own id alone, so a new test lands in one part without anyone listing it.
"""

from __future__ import annotations

from zlib import crc32

import pytest


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--shard", metavar="K/N", help="run part K of N, K from 1 to N")


def parse_shard(text: str) -> tuple[int, int]:
    """``K/N`` as two numbers, refused unless 1 <= K <= N."""
    part, slash, parts = text.partition("/")
    if not (slash and part.isdecimal() and parts.isdecimal() and 1 <= int(part) <= int(parts)):
        msg = f"--shard wants K/N with 1 <= K <= N, got {text!r}"
        raise pytest.UsageError(msg)
    return int(part), int(parts)


def shard_of(nodeid: str, parts: int) -> int:
    """The one part, from 1 to ``parts``, that holds this test."""
    return crc32(nodeid.encode()) % parts + 1


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if (text := config.getoption("--shard")) is None:
        return
    part, parts = parse_shard(text)
    kept = [item for item in items if shard_of(item.nodeid, parts) == part]
    config.hook.pytest_deselected(items=[i for i in items if shard_of(i.nodeid, parts) != part])
    items[:] = kept

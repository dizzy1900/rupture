"""Writing files whole, shared by the adapter families (ADR-0071).

Shared infrastructure, not a family: it imports nothing from rupture.
"""

from __future__ import annotations

from pathlib import Path


def write_whole(path: Path, content: bytes) -> None:
    """Write ``path``, creating its folder, so that it never exists half-written.

    A run killed part-way leaves ``<name>.partial`` behind, which the next write replaces.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(f"{path.name}.partial")
    partial.write_bytes(content)
    partial.replace(path)

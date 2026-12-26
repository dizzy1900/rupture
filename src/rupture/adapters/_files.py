"""Writing files whole, and never where git tracks them; shared by the families (ADR-0071).

Shared infrastructure, not a family: it imports nothing from rupture.
"""

from __future__ import annotations

import subprocess
from pathlib import Path


def _partial(path: Path) -> Path:
    return path.with_name(f"{path.name}.partial")


def write_whole(path: Path, content: bytes) -> None:
    """Write ``path``, creating its folder, so that it never exists half-written.

    A run killed part-way leaves ``<name>.partial`` behind, which the next write replaces.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = _partial(path)
    partial.write_bytes(content)
    partial.replace(path)


class TrackedDestinationError(RuntimeError):
    """The destination is in a git repository that would track what is written there."""


def require_untracked(*paths: Path) -> None:
    """Refuse a file that a git repository would track.

    For records that may not be published: in a repository that does not ignore them, one
    ``git add`` publishes them. A path outside any repository passes. A file already tracked, and
    one git cannot answer for, are refused, and so is a file whose name while :func:`write_whole`
    is writing it would be tracked.
    """
    for given in paths:
        for path in (given.resolve(), _partial(given.resolve())):
            repo = next((d for d in path.parents if (d / ".git").exists()), None)
            if repo is None:
                continue
            command = ["git", "-C", str(repo), "check-ignore", "--quiet", "--", str(path)]
            try:
                done = subprocess.run(
                    command, capture_output=True, text=True, check=False, timeout=60
                )
                ignored, said = done.returncode == 0, done.stderr.strip()
            except (OSError, subprocess.TimeoutExpired) as exc:
                ignored, said = False, str(exc)
            if not ignored:
                msg = (
                    f"{path} is not ignored by git in {repo}. It may hold records that must not "
                    f"be published. Nothing was fetched. Use an ignored folder. {said}"
                )
                raise TrackedDestinationError(msg.strip())

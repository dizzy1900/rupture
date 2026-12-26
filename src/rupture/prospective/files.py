"""Files that are created whole and on the disk, or not at all."""

from __future__ import annotations

import os
from pathlib import Path


def sync(directory: Path) -> None:
    """Put a directory's list of names on the disk; a new file can otherwise vanish in a crash."""
    handle = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(handle)
    finally:
        os.close(handle)


def write_new(path: Path, data: bytes, made: list[Path] | None = None) -> None:
    """Create ``path`` and never replace a file. ``made`` is told of it before anything can fail.

    The flush is inside the ``try`` because a full disk is often reported only then.
    """
    with path.open("xb") as f:
        try:
            if made is not None:
                made.append(path)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
            sync(path.parent)
        except BaseException:
            path.unlink()
            raise


def real_directory(path: Path) -> Path:
    """``path``, made if it is absent. Refused when it is a link, which could lead anywhere."""
    if path.is_symlink():
        msg = f"{path} is a symbolic link; a ledger holds its own files"
        raise NotADirectoryError(msg)
    if not path.exists():
        path.mkdir(parents=True)
        sync(path.parent)
    return path

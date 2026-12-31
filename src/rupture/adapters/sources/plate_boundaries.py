"""The step table of plate-boundary model PB2002 (Bird 2003), read from the author's own site.

``PB2002_steps.dat`` has one row for each digitised step of every plate boundary: its two ends, its
length, the relative plate velocity across it and one of seven classes. ADR-0080 needs the length of
each class inside a region.

**The file may not be committed.** The author's site offers it for download and states no licence,
and the publisher's record of the paper links to its general terms only. :func:`download` therefore
puts it in the git-ignored ``data/raw/pb2002``, and nothing but derived lengths and counts leaves it.
A copy whose sha256 is not the recorded one is refused, and so is a malformed row.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from rupture.adapters._files import require_untracked, write_whole
from rupture.adapters._http import FetchError, fetch_bytes
from rupture.domain import sha256_hex
from rupture.domain.magnitude_tail_registry import TectonicClass

URL = "http://peterbird.name/oldFTP/PB2002/PB2002_steps.dat.txt"
README_URL = "http://peterbird.name/oldFTP/PB2002/2001GC000252_readme.txt"
SHA256 = "bb3f7222787448c6aed731ef15791d1b88be9c1c520cad31fa35e7a81a049180"
SIZE_BYTES = 570_262
N_STEPS = 5_819
"""Rows in the file, and the number of steps the author's readme gives."""

LOCAL_PATH = Path("data") / "raw" / "pb2002" / "PB2002_steps.dat.txt"
"""Where :func:`download` writes, under the repository root. Git-ignored."""

LICENCE = (
    "no-explicit-grant: offered for download on the author's site with no licence stated there or "
    "in its readme; the publisher's record links to its general terms; do not commit bytes"
)
FETCH_COMMAND = "python -m rupture.pipelines.plate_boundary_lengths fetch"

_ROW_WIDTH = 96
_MAX_STEP_KM = 111.0  # the author's readme: no arc between adjacent points is longer


class PlateBoundaryError(RuntimeError):
    """The step file is absent, is not the recorded one, or holds a row that cannot be read."""


@dataclass(frozen=True, slots=True)
class PlateStep:
    """One digitised step: the great-circle arc between two adjacent boundary points."""

    number: int
    boundary: str
    start: tuple[float, float]  # (longitude, latitude), degrees
    end: tuple[float, float]
    length_km: float
    velocity_mm_a: float
    tectonic_class: TectonicClass
    in_orogen: bool


def _verified(content: bytes, where: str) -> bytes:
    digest = sha256_hex(content)
    if digest != SHA256:
        msg = (
            f"{where} has sha256 {digest} ({len(content)} bytes), expected {SHA256} "
            f"({SIZE_BYTES} bytes); refusing to read it as PB2002_steps.dat"
        )
        raise PlateBoundaryError(msg)
    return content


def parse_steps(payload: bytes) -> tuple[PlateStep, ...]:
    """Pure parser of the fixed-width table. A row it cannot read raises; none is skipped."""
    steps: list[PlateStep] = []
    for i, row in enumerate(payload.decode("ascii").splitlines(), start=1):
        try:
            if len(row) != _ROW_WIDTH:
                msg = f"{len(row)} characters, expected {_ROW_WIDTH}"
                raise ValueError(msg)
            flag = row[95]
            step = PlateStep(
                number=int(row[0:4]),
                boundary=row[6:11],
                start=(float(row[12:20]), float(row[21:28])),
                end=(float(row[29:37]), float(row[38:45])),
                length_km=float(row[46:51]),
                velocity_mm_a=float(row[56:61]),
                tectonic_class=TectonicClass(row[92:95]),
                in_orogen=flag == "*",
            )
            if flag not in " *" or step.number != i or not 0.0 < step.length_km <= _MAX_STEP_KM:
                msg = "orogen flag, sequence number or length out of range"
                raise ValueError(msg)
        except ValueError as exc:
            msg = f"PB2002 step row {i} cannot be read: {exc}"
            raise PlateBoundaryError(msg) from exc
        steps.append(step)
    return tuple(steps)


def load_steps(root: Path) -> tuple[PlateStep, ...]:
    """The steps of the downloaded file under ``root``, or a failure that says how to get it."""
    path = root / LOCAL_PATH
    if not path.is_file():
        msg = f"{path} is not there; run `{FETCH_COMMAND}` (network, 0.6 MB)"
        raise PlateBoundaryError(msg)
    steps = parse_steps(_verified(path.read_bytes(), str(path)))
    if len(steps) != N_STEPS:  # pragma: no cover - the digest already fixes it
        msg = f"{path} holds {len(steps)} steps, expected {N_STEPS}"
        raise PlateBoundaryError(msg)
    return steps


def download(root: Path, *, say: Callable[[str], None]) -> Path:
    """Put the author's file under ``root / LOCAL_PATH`` and return its path.

    ``say`` receives the source, size, terms and destination first. Nothing is fetched when git
    would track the destination. A file already there is verified and not fetched again.
    """
    path = root / LOCAL_PATH
    require_untracked(path)
    say(f"PB2002 steps: {URL} ({SIZE_BYTES / 1e6:.1f} MB)")
    say(f"  terms: {LICENCE}")
    say(f"  destination: {path} (not under version control; keep it that way)")
    if path.is_file():
        _verified(path.read_bytes(), str(path))
        say("  already there, sha256 as recorded; nothing downloaded")
        return path
    try:
        raw = fetch_bytes(URL, ok_statuses=frozenset({200}))
    except FetchError as exc:
        msg = f"PB2002 steps: fetch failed: {exc}"
        raise PlateBoundaryError(msg) from exc
    write_whole(path, _verified(raw.content, URL))
    say(f"  downloaded, sha256 as recorded: {SHA256}")
    return path

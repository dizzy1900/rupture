"""EarthquakeNPP benchmark catalogues, with the benchmark's published splits (ADR-0075).

Stockman, Lawson & Werner (arXiv:2410.08226v3; TMLR 2026) publish processed earthquake
catalogues at ``github.com/ss15859/EarthquakeNPP``. This adapter reads the processed CSV files at
one pinned commit, refuses a payload whose sha256 is not the recorded one, and maps rows to the
domain :class:`~rupture.domain.Catalog`. It never synthesises a row. Two of the upstream datasets
are themselves simulated; they are named ``synthetic_*`` here and say so in every catalogue note.

**What the files do not carry, and this module therefore does not invent.**

* *Magnitude type.* The CSVs have a bare ``magnitude`` column. The benchmark's prose calls some
  of these "Mw", but the SCEDC catalogue they come from mixes several types, and upstream's WHITE
  notebook shows that origin file labelling its magnitudes ``Ml``. Every event is
  :attr:`MagnitudeType.OTHER` with ``raw_type=None`` and ``mw=None``. Consumers that filter on
  ``mw`` (``Catalog.at_least``, the ETAS adapter) will therefore see **nothing** until a
  magnitude policy is applied explicitly, which is a decision this adapter does not take.
* *Depth, event type, agency, vintage.* Not published: ``depth_km`` and ``available_time`` are
  null. :attr:`EventType.EARTHQUAKE` is the benchmark's treatment of every row, not a verified
  fact; the SCEDC files include quarry blasts (docs/DENSE_BENCHMARK.md).

**Coordinates are jittered upstream.** The preprocessing notebooks add seeded uniform noise of
up to 0.0025 degrees to events sharing an epicentre.

**Splits** are half-open ``[start, end)`` on origin time, as everywhere in rupture:
auxiliary, training, validation, testing. :meth:`EarthquakeNppSource.load_development` never
constructs an event at or after ``testing_start``.

**Most files may not be committed**, because no redistribution grant was found for them.
:func:`download` (``rupture catalog fetch-earthquakenpp <dataset>``) puts the pinned file in the
git-ignored ``data/raw/earthquakenpp``, laid out as upstream so that it serves as ``local_root``.
The tracked ``manifest.json`` there records the digest, count and query of a slice that was once
cut for tests; the slice itself is not in the repository.
"""

from __future__ import annotations

import csv
import io
import json
import math
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

from rupture.adapters._http import FetchError, fetch_bytes
from rupture.adapters.catalogs._common import filter_events
from rupture.adapters.fixtures import load_fixture_dir, write_fixture_provenance
from rupture.domain import (
    Catalog,
    Event,
    EventType,
    MagnitudeRecord,
    MagnitudeType,
    Provenance,
    Region,
    sha256_hex,
    utc_now,
)

SOURCE_ID = "earthquakenpp"
ADAPTER_VERSION = "0.1.0"
REPO_URL = "https://github.com/ss15859/EarthquakeNPP"
PINNED_COMMIT = "26d18048e1ca8ff2b02c7016b993de48ed0760f5"
RAW_BASE = f"https://raw.githubusercontent.com/ss15859/EarthquakeNPP/{PINNED_COMMIT}"

LOCAL_DIR = Path("data") / "raw" / "earthquakenpp"
"""Where :func:`download` writes, under the repository root. Git-ignored but for the manifest."""

LICENCE_COMCAT = (
    "no-explicit-grant for contributed solutions: the U.S. public-domain statement covers "
    "USGS-authored or produced data (usgs.gov copyrights-and-credits) and does not separately "
    "cover solutions contributing networks supply to ComCat (in California largely SCSN's), for "
    "which no redistribution grant was found; processing by EarthquakeNPP (MIT repository); "
    "do not commit bytes"
)
LICENCE_WHITE = (
    "CC-BY-4.0: White et al., Mendeley Data doi:10.17632/7ywkdx7c62.1 (DataCite record); "
    "cut, jittered and projected by EarthquakeNPP (MIT repository)"
)
LICENCE_SCEDC = (
    "LicenseRef-SCEDC-SCSN: non-exclusive, non-transferable right to use, reproduce and publicly "
    "display SCSN public data (registry.opendata.aws/southern-california-earthquakes); no "
    "redistribution or derivative grant stated; do not commit bytes"
)
LICENCE_QTM = (
    "no-explicit-grant: the SCEDC QTM catalogue page asks for citation and states no licence; "
    "do not commit bytes"
)
LICENCE_SYNTHETIC = (
    "no-explicit-grant: no data licence stated (the MIT notice cited upstream is the generator "
    "code's); do not commit bytes"
)


class Split(StrEnum):
    """The four periods of every benchmark dataset."""

    AUXILIARY = "auxiliary"
    TRAINING = "training"
    VALIDATION = "validation"
    TESTING = "testing"


class EarthquakeNppError(RuntimeError):
    """A dataset could not be fetched, or what arrived is not the pinned file."""


@dataclass(frozen=True, slots=True)
class EarthquakeNppDataset:
    """One benchmark dataset: a pinned file, a magnitude cut and the published periods."""

    name: str
    path: str
    sha256: str
    file_key: str
    size_bytes: int
    n_rows: int
    mc: float
    auxiliary_start: datetime
    training_start: datetime
    validation_start: datetime
    testing_start: datetime
    testing_end: datetime
    licence: str
    published_train_events: int
    published_test_events: int
    magnitude_resolution: float = 0.01
    delta_m: float = 0.1
    synthetic: bool = False
    redistributable: bool = False

    @property
    def url(self) -> str:
        return f"{RAW_BASE}/{self.path}"

    @property
    def fetch_command(self) -> str:
        return f"rupture catalog fetch-earthquakenpp {self.name}"

    def window(self, split: Split) -> tuple[datetime, datetime]:
        """The half-open ``[start, end)`` of one published period."""
        edges = (
            self.auxiliary_start,
            self.training_start,
            self.validation_start,
            self.testing_start,
            self.testing_end,
        )
        i = list(Split).index(split)
        return edges[i], edges[i + 1]


def _d(year: int, month: int = 1, day: int = 1) -> datetime:
    return datetime(year, month, day, tzinfo=UTC)


def _build() -> dict[str, EarthquakeNppDataset]:
    comcat_sha = "5380f71c826e0026634f4e044e18fcbc3e755dd041a031fbc72853e29a748c98"
    scedc_sha = "6893ee79594672caf5a0629e59804b01e29177cd0f369a0aeb007a44962bb2b8"
    out: list[EarthquakeNppDataset] = [
        EarthquakeNppDataset(
            name="ComCat_25",
            path="Datasets/ComCat/ComCat_catalog.csv",
            sha256=comcat_sha,
            file_key="ComCat",
            size_bytes=8_840_893,
            n_rows=92_263,
            mc=2.5,
            auxiliary_start=_d(1971),
            training_start=_d(1981),
            validation_start=_d(1998),
            testing_start=_d(2007),
            testing_end=_d(2020, 1, 17),
            licence=LICENCE_COMCAT,
            published_train_events=79_037,
            published_test_events=23_059,
        )
    ]
    for mc, train, test in ((2.0, 128_265, 14_351), (2.5, 43_221, 5_466), (3.0, 12_426, 2_065)):
        out.append(
            EarthquakeNppDataset(
                name=f"SCEDC_{int(mc * 10)}",
                path="Datasets/SCEDC/SCEDC_catalog.csv",
                sha256=scedc_sha,
                file_key="SCEDC",
                size_bytes=12_268_138,
                n_rows=130_424,
                mc=mc,
                auxiliary_start=_d(1981),
                training_start=_d(1985),
                validation_start=_d(2005),
                testing_start=_d(2014),
                testing_end=_d(2020),
                licence=LICENCE_SCEDC,
                published_train_events=train,
                published_test_events=test,
            )
        )
    for name, stem, sha, size, rows, train, test in (
        (
            "SanJac_10",
            "SanJac",
            "611c18758e2e3b5f7dd703d86ccbbd8b49eff06fe1a2fede2943c807475c877f",
            2_023_558,
            21_291,
            18_664,
            4_837,
        ),
        (
            "SaltonSea_10",
            "SaltonSea",
            "4430d653d163f1eea85767a3258f5b71ee3e6496a875810ca0ea3f113421b072",
            4_447_121,
            45_570,
            44_042,
            4_393,
        ),
    ):
        out.append(
            EarthquakeNppDataset(
                name=name,
                path=f"Datasets/QTM/{stem}_catalog.csv",
                sha256=sha,
                file_key=f"QTM-{stem}",
                size_bytes=size,
                n_rows=rows,
                mc=1.0,
                auxiliary_start=_d(2008),
                training_start=_d(2009),
                validation_start=_d(2014),
                testing_start=_d(2016),
                testing_end=_d(2018),
                licence=LICENCE_QTM,
                published_train_events=train,
                published_test_events=test,
            )
        )
    out.append(
        EarthquakeNppDataset(
            name="WHITE_06",
            path="Datasets/WHITE/WHITE_catalog.csv",
            sha256="b5cbd405e9678f0b9cfd3091923460a23633d1b2888f3f297227f0ddaa86666c",
            file_key="WHITE",
            size_bytes=5_544_954,
            n_rows=58_636,
            mc=0.6,
            auxiliary_start=_d(2008),
            training_start=_d(2009),
            validation_start=_d(2014),
            testing_start=_d(2017),
            testing_end=_d(2021),
            licence=LICENCE_WHITE,
            published_train_events=38_556,
            published_test_events=26_914,
            redistributable=True,
        )
    )
    for name, stem, sha, size, rows, train, test in (
        (
            "synthetic_California_25",
            "ETAS_California_catalog",
            "98e9064563f8bb504e55b774bf1b6918c59297574e6652ce0c6a0fc30354dd19",
            10_501_877,
            90_862,
            117_550,
            43_327,
        ),
        (
            "synthetic_incomplete_California_25",
            "ETAS_California_incomplete_catalog",
            "2d8206067afcf1f14b53f96577e6b83f78acb155ecbba430587a1b86215de433",
            10_372_463,
            89_744,
            115_115,
            42_932,
        ),
    ):
        out.append(
            EarthquakeNppDataset(
                name=name,
                path=f"Datasets/ETAS/{stem}.csv",
                sha256=sha,
                file_key=name,
                size_bytes=size,
                n_rows=rows,
                mc=2.5,
                auxiliary_start=_d(1971),
                training_start=_d(1981),
                validation_start=_d(1998),
                testing_start=_d(2007),
                testing_end=_d(2020, 1, 17),
                licence=LICENCE_SYNTHETIC,
                published_train_events=train,
                published_test_events=test,
                magnitude_resolution=0.1,
                synthetic=True,
            )
        )
    out.append(
        EarthquakeNppDataset(
            name="Japan_Deprecated",
            path="Datasets/Japan_Deprecated/Japan_catalog.csv",
            sha256="7845bbe2d4de930bc80e2f1d6a9797d4f4a63abdcc0e630246654774c22c71c9",
            file_key="Japan",
            size_bytes=3_245_051,
            n_rows=37_581,
            mc=2.5,
            auxiliary_start=_d(1990),
            training_start=_d(1992),
            validation_start=_d(2007),
            testing_start=_d(2011),
            testing_end=_d(2020),
            licence=LICENCE_COMCAT,
            published_train_events=22_213,
            published_test_events=15_368,
            magnitude_resolution=0.1,
        )
    )
    return {d.name: d for d in out}


DATASETS: dict[str, EarthquakeNppDataset] = _build()


def dataset(name: str) -> EarthquakeNppDataset:
    try:
        return DATASETS[name]
    except KeyError:
        msg = f"unknown EarthquakeNPP dataset {name!r}; known: {', '.join(DATASETS)}"
        raise ValueError(msg) from None


def passes_cut(magnitude: float, spec: EarthquakeNppDataset) -> bool:
    """The benchmark ETAS magnitude cut: bin to ``delta_m`` (half up), then keep ``>= mc``.

    This is what ``etas.inversion`` does with the benchmark's configs, so SCEDC_25 includes
    events recorded as 2.45 to 2.49. It only matters where ``mc`` is above the file's own floor.
    """
    binned = math.floor(magnitude / spec.delta_m + 0.5 + 1e-9) * spec.delta_m
    return binned >= spec.mc - 1e-9


def _parse_time(text: str) -> datetime:
    """The files write naive UTC, with three or nine fractional digits."""
    t = datetime.fromisoformat(text.strip())
    if t.tzinfo is not None:
        msg = f"expected a naive UTC time, got {text!r}"
        raise ValueError(msg)
    return t.replace(tzinfo=UTC)


def parse_earthquakenpp_csv(
    payload: bytes | str,
    *,
    spec: EarthquakeNppDataset,
    provenance: Provenance,
    before: datetime | None = None,
) -> list[Event]:
    """Pure parser: benchmark CSV -> events passing the dataset's magnitude cut.

    Columns are found by header name (the synthetic files order them differently). Rows at or
    after ``before`` are dropped on their timestamp, before their magnitude or position is read.
    Any malformed row raises: a benchmark file with a hole in it is not the benchmark.
    """
    text = payload.decode("utf-8") if isinstance(payload, bytes) else payload
    reader = csv.DictReader(io.StringIO(text))
    header = reader.fieldnames or []
    id_column = next((c for c in ("id", "index") if c in header), None)
    missing = [c for c in ("time", "longitude", "latitude", "magnitude") if c not in header]
    if id_column is None or missing:
        msg = f"{spec.name}: not an EarthquakeNPP catalogue, header {header}"
        raise ValueError(msg)
    events: list[Event] = []
    for row in reader:
        origin = _parse_time(row["time"])
        if before is not None and origin >= before:
            continue
        value = float(row["magnitude"])
        if not passes_cut(value, spec):
            continue
        row_id = row[id_column]
        event_id = f"{SOURCE_ID}:{spec.file_key}:{row_id}"
        events.append(
            Event(
                id=event_id,
                origin_time=origin,
                latitude=float(row["latitude"]),
                longitude=float(row["longitude"]),
                magnitude=MagnitudeRecord(value=value, type=MagnitudeType.OTHER),
                event_type=EventType.EARTHQUAKE,
                source_catalog=SOURCE_ID,
                source_event_id=row_id,
                contributing_ids=(event_id,),
                provenance=provenance,
            )
        )
    return events


def _verified(spec: EarthquakeNppDataset, content: bytes, where: str) -> str:
    """The digest of ``content``, or a loud refusal if it is not the pinned file."""
    digest = sha256_hex(content)
    if digest != spec.sha256:
        n_rows = max(len(content.splitlines()) - 1, 0)
        msg = (
            f"{spec.name}: {where} has sha256 {digest} ({n_rows} rows), expected {spec.sha256} "
            f"({spec.n_rows} rows, commit {PINNED_COMMIT[:8]}); "
            "refusing to read it as the benchmark"
        )
        raise EarthquakeNppError(msg)
    return digest


def _fetch_pinned(
    spec: EarthquakeNppDataset, cache_dir: Path | None = None
) -> tuple[bytes, datetime, str]:
    """Bytes, retrieval time and digest of the file at the pinned commit."""
    try:
        raw = fetch_bytes(spec.url, cache_dir=cache_dir, ok_statuses=frozenset({200}))
    except FetchError as exc:
        msg = f"{spec.name}: fetch failed: {exc}"
        raise EarthquakeNppError(msg) from exc
    return raw.content, raw.retrieved_at, _verified(spec, raw.content, spec.url)


def _row_times(content: bytes) -> list[datetime]:
    header, *rows = content.splitlines()
    column = header.decode("utf-8").split(",").index("time")
    return [_parse_time(row.decode("utf-8").split(",")[column]) for row in rows]


def cut_rows(spec: EarthquakeNppDataset, content: bytes, *, first: int, n_rows: int) -> bytes:
    """The header and ``n_rows`` verbatim rows from the 1-based data row ``first``.

    Refuses a payload that is not the pinned file and a slice reaching the test period.
    """
    _verified(spec, content, "payload")
    header, *rows = content.splitlines(keepends=True)
    body = header + b"".join(rows[first - 1 : first - 1 + n_rows])
    times = _row_times(body)
    if n_rows < 1 or len(times) != n_rows or max(times) >= spec.testing_start:
        msg = f"{spec.name}: slice is short or reaches the test period"
        raise EarthquakeNppError(msg)
    return body


def _refuse_unignored(path: Path) -> None:
    """Raise unless ``path`` is git-ignored or outside every git work tree.

    A file already tracked counts as not ignored, and so does one git cannot answer for.
    """
    path = path.resolve()
    repo = next((p for p in path.parents if (p / ".git").exists()), None)
    if repo is None:
        return
    command = ["git", "-C", str(repo), "check-ignore", "-q", "--", str(path)]
    try:
        ignored = subprocess.run(command, check=False, capture_output=True).returncode == 0
    except OSError:
        ignored = False
    if not ignored:
        msg = f"refusing to download to {path}: git does not report it as ignored in {repo}"
        raise EarthquakeNppError(msg)


def recorded_slices(root: Path, spec: EarthquakeNppDataset) -> dict[str, dict[str, Any]]:
    """Slices of this dataset's file recorded in the tracked manifest, by file name."""
    path = root / LOCAL_DIR / "manifest.json"
    if not path.is_file():
        msg = f"{path} is missing; it is tracked in git and records the slices cut from these files"
        raise EarthquakeNppError(msg)
    files: dict[str, dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))["files"]
    return {name: info for name, info in files.items() if info["source_url"] == spec.url}


def download(spec: EarthquakeNppDataset, root: Path, *, say: Callable[[str], None]) -> Path:
    """Put the pinned file under ``root / LOCAL_DIR`` and re-cut any slice the manifest records.

    ``say`` receives the source, size, terms and destination before anything is fetched. Nothing is
    fetched or written if a file it would write lies in a git work tree and is not ignored there.
    A file already there is verified, not fetched again.
    """
    directory = root / LOCAL_DIR
    path = directory / spec.path
    slices = recorded_slices(root, spec)
    for target in (path, *(directory / name for name in slices)):
        _refuse_unignored(target)
    say(f"{spec.name}: {spec.url}")
    say(f"  download size: about {spec.size_bytes / 1e6:.1f} MB, {spec.n_rows} rows")
    say(f"  terms: {spec.licence}")
    say(f"  destination: {path} (not under version control; keep it that way)")
    if path.is_file():
        content = path.read_bytes()
        _verified(spec, content, str(path))
        say("  already there, sha256 as pinned; nothing downloaded")
    else:
        content, _, _ = _fetch_pinned(spec)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        say(f"  downloaded, sha256 as pinned: {spec.sha256}")
    for name, info in slices.items():
        query = info["query"]
        body = cut_rows(spec, content, first=query["first_data_row"], n_rows=query["n_rows"])
        digest = sha256_hex(body)
        if digest != info["sha256"]:
            msg = (
                f"{name}: the new cut is not the original. New: sha256 {digest}, "
                f"{query['n_rows']} rows. Recorded: sha256 {info['sha256']}, "
                f"{info['n_events']} rows. Nothing written for it."
            )
            raise EarthquakeNppError(msg)
        (directory / name).write_bytes(body)
        say(f"  slice {name}: {info['n_events']} rows, sha256 equal to the recorded original")
    return path


def write_fixture(
    spec: EarthquakeNppDataset,
    content: bytes,
    directory: Path,
    *,
    start: datetime,
    n_rows: int,
    retrieved_at: datetime,
    notes: str,
) -> Path:
    """Cut a verbatim run of rows (header plus ``n_rows`` from ``start``) from the pinned file.

    Refuses a dataset whose bytes may not be redistributed, a payload that is not the pinned
    file, and a slice reaching the test period.
    """
    if not spec.redistributable:
        msg = f"{spec.name}: bytes may not be committed. Licence: {spec.licence}"
        raise EarthquakeNppError(msg)
    _verified(spec, content, "payload")
    first = next(
        (i for i, t in enumerate(_row_times(content), start=1) if t >= start), len(content)
    )
    body = cut_rows(spec, content, first=first, n_rows=n_rows)
    directory.mkdir(parents=True, exist_ok=True)
    filename = f"{spec.file_key.lower()}-{start:%Y%m%dT%H%M}-{n_rows}rows.csv"
    (directory / filename).write_bytes(body)
    return write_fixture_provenance(
        directory,
        source=SOURCE_ID,
        licence=spec.licence,
        adapter_version=ADAPTER_VERSION,
        files={
            filename: {
                "source_url": spec.url,
                "retrieved_at": retrieved_at.isoformat(),
                "sha256": sha256_hex(body),
                "size": len(body),
                "n_events": n_rows,
                "query": {
                    "commit": PINNED_COMMIT,
                    "upstream_sha256": spec.sha256,
                    "first_data_row": first,
                    "n_rows": n_rows,
                },
                "notes": notes,
            }
        },
    )


class EarthquakeNppSource:
    """``CatalogSource`` over one benchmark dataset.

    Bytes come from, in order of preference: a committed fixture directory
    (``offline_fixtures/earthquakenpp_<dataset>``), a local clone of the repository
    (``local_root``; :func:`download` lays its files out the same way), or the pinned URL. The
    last two are checked against the recorded sha256; a fixture is checked against its own
    ``provenance.json``.
    """

    source_id = SOURCE_ID
    adapter_version = ADAPTER_VERSION

    def __init__(
        self,
        name: str,
        *,
        local_root: Path | None = None,
        cache_dir: Path | None = None,
        offline_fixtures: Path | None = None,
    ) -> None:
        self.spec = dataset(name)
        if cache_dir is not None:
            _refuse_unignored(cache_dir / f"{sha256_hex(self.spec.url.encode())}.bin")
        self.local_root = local_root
        self.cache_dir = cache_dir
        self.offline_fixtures = offline_fixtures

    def _payloads(self) -> list[tuple[bytes, Provenance]]:
        if self.offline_fixtures is not None:
            directory = self.offline_fixtures / f"earthquakenpp_{self.spec.file_key.lower()}"
            if not (directory / "provenance.json").exists():
                msg = (
                    f"{self.spec.name}: no fixture at {directory}. Licence: {self.spec.licence}. "
                    f"Download it with `{self.spec.fetch_command}` and read it with "
                    f"local_root={LOCAL_DIR}."
                )
                raise EarthquakeNppError(msg)
            files = load_fixture_dir(directory, adapter_version=ADAPTER_VERSION)
            return [(f.content, f.provenance) for f in files]
        if self.local_root is not None:
            path = self.local_root / self.spec.path
            if not path.is_file():
                msg = (
                    f"{self.spec.name}: {path} does not exist. `{self.spec.fetch_command}` "
                    f"downloads it to {LOCAL_DIR}"
                )
                raise EarthquakeNppError(msg)
            content = path.read_bytes()
            retrieved_at = datetime.fromtimestamp(path.stat().st_mtime, tz=UTC)
            digest = _verified(self.spec, content, str(path))
        else:
            content, retrieved_at, digest = _fetch_pinned(self.spec, self.cache_dir)
        provenance = Provenance(
            source=SOURCE_ID,
            source_url=self.spec.url,
            retrieved_at=retrieved_at,
            sha256=digest,
            licence=self.spec.licence,
            adapter_version=ADAPTER_VERSION,
            notes="coordinates jittered upstream; magnitude type not published",
        )
        return [(content, provenance)]

    def _events(self, before: datetime | None) -> list[Event]:
        events: list[Event] = []
        for content, provenance in self._payloads():
            events.extend(
                parse_earthquakenpp_csv(
                    content, spec=self.spec, provenance=provenance, before=before
                )
            )
        events.sort(key=lambda e: (e.origin_time, e.source_event_id))
        return events

    def _catalog(self, events: list[Event], *, suffix: str, region_id: str | None) -> Catalog:
        kind = "SYNTHETIC (simulated by ETAS upstream); " if self.spec.synthetic else ""
        source = "fixture slice; " if self.offline_fixtures is not None else ""
        return Catalog(
            id=f"{SOURCE_ID}/{self.spec.name}/{suffix}",
            region_id=region_id,
            events=tuple(events),
            sources=(SOURCE_ID,),
            built_at=utc_now(),
            builder_version=ADAPTER_VERSION,
            notes=(
                f"{kind}{source}EarthquakeNPP {self.spec.name} at commit {PINNED_COMMIT[:8]}; "
                "magnitude type unpublished, mw null; event type unpublished; "
                "no vintage (available_time null)"
            ),
        )

    def load_development(self) -> Catalog:
        """Auxiliary, training and validation periods only. No test-period event is built."""
        start, end = self.spec.auxiliary_start, self.spec.testing_start
        events = [e for e in self._events(end) if e.origin_time >= start]
        return self._catalog(events, suffix="development", region_id=None)

    def load_split(self, split: Split) -> Catalog:
        """One published period. Asking for ``TESTING`` reads test data: that is a scoring act."""
        start, end = self.spec.window(split)
        events = [e for e in self._events(end) if e.origin_time >= start]
        return self._catalog(events, suffix=split.value, region_id=None)

    def fetch(
        self,
        region: Region,
        start: datetime,
        end: datetime,
        *,
        min_magnitude: float | None = None,
    ) -> Catalog:
        if end <= start:
            msg = "end must be after start"
            raise ValueError(msg)
        events = filter_events(self._events(end), region, start, end, min_magnitude=min_magnitude)
        return self._catalog(
            events,
            suffix=f"{region.id}/{start.isoformat()}/{end.isoformat()}",
            region_id=region.id,
        )

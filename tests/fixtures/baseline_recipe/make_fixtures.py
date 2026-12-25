"""Cut the baseline-recipe slices from built catalogues. Real events, never synthesised.

``python -m tests.fixtures.baseline_recipe.make_fixtures <catalogs-dir>``, where ``<catalogs-dir>``
holds the output of ``rupture catalog build`` for the two regions. Every event with a homogenised
Mw before 2022-01-01 is kept; the published test period is not written. The rows go to the
git-ignored ``data/raw/baseline_recipe/`` and stay there; ``provenance.json`` here records what was cut.
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from rupture.pipelines.io import load_catalog

HERE = Path(__file__).resolve().parent
RAW = HERE.parents[2] / "data" / "raw" / "baseline_recipe"
REGIONS = ("nepal-himalaya", "turkiye-eaf")
END = datetime(2022, 1, 1, tzinfo=UTC)
COLUMNS = (
    "id", "origin_time", "latitude", "longitude", "depth_km", "mw", "mw_conversion",
    "event_type", "source_catalog",
)  # fmt: skip


def main(catalogs: Path) -> None:
    files = {}
    RAW.mkdir(parents=True, exist_ok=True)
    for region in REGIONS:
        source = catalogs / region
        catalog = load_catalog(source)
        events = [e for e in catalog.before(END).events if e.mw is not None]
        events.sort(key=lambda e: (e.origin_time, e.id))
        path = RAW / f"{region}-1976-2021.csv"
        with path.open("w", encoding="utf-8", newline="") as handle:
            out = csv.writer(handle, lineterminator="\n")
            out.writerow(COLUMNS)
            for e in events:
                row = e.model_dump(mode="json")
                out.writerow(["" if row[c] is None else row[c] for c in COLUMNS])
        files[path.name] = {
            "n_events": len(events),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "size": path.stat().st_size,
            "cut_from": f"{region}/events.parquet",
            "cut_from_sha256": hashlib.sha256((source / "events.parquet").read_bytes()).hexdigest(),
            "catalogue_event_hash": catalog.event_hash(),
            "catalogue_built_at": catalog.built_at.isoformat(),
            "catalogue_sources": list(catalog.sources),
        }
    record = {
        "source": "isc, usgs-comcat, gcmt (merged by `rupture catalog build`)",
        "source_url": None,
        "retrieved_at": min(f["catalogue_built_at"] for f in files.values()),
        "licence": "ISC data policy: free for research with attribution to the ISC "
        "(www.isc.ac.uk); ComCat public domain (USGS); GCMT free with citation",
        "adapter_version": "0.1.0",
        "command": "python -m tests.fixtures.baseline_recipe.make_fixtures <catalogs-dir>",
        "rule": "never edited by hand; regenerate with the script and re-record provenance",
        "notes": "Every event with a homogenised Mw and origin_time < 2022-01-01T00:00:00Z. "
        "Today's vintage: available_time is null upstream, so later revisions are in. Per-event "
        "source URLs are in the DVC-tracked catalogue, not here.",
        "files": files,
    }
    (HERE / "provenance.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))

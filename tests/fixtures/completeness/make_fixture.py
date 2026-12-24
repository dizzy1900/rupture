"""Re-cut the ComCat slices behind the completeness-field checks (network). From the repo root::

    uv run python -m tests.fixtures.completeness.make_fixture

**California 2017, M >= 0.5.** The other committed California slice is cut at M 3.0, above the
network's completeness almost everywhere, so it cannot say where completeness is. 2017 was chosen
before any estimate was made on it, because it is a full year ahead of both the 2019 Ridgecrest
sequence and the 2018-2019 slice, and because one year is about what fits under a 2 MB file.

**Ridgecrest, 14 days from 2019-07-04, M >= 1.5.** 2017 has no large earthquake in the box, so it
cannot test the time argument of Mc(x, t). This slice can: it is cut low enough that the threshold
after the M 6.4 and M 7.1 is far above the cut.

ComCat revises records, so a re-cut will not reproduce the committed digests.
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any
from urllib.parse import urlencode
from urllib.request import urlopen

from rupture.domain import sha256_hex, utc_now

BASE_URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"
FIXTURE_DIR = Path(__file__).resolve().parent
QUERIES: dict[str, dict[str, Any]] = {
    "comcat-california-2017-m0.5.geojson.gz": {
        "format": "geojson",
        "starttime": "2017-01-01T00:00:00",
        "endtime": "2018-01-01T00:00:00",
        "minmagnitude": 0.5,
        "minlongitude": -122,
        "maxlongitude": -114,
        "minlatitude": 32,
        "maxlatitude": 37.5,
        "eventtype": "earthquake",
        "orderby": "time-asc",
    },
    "comcat-ridgecrest-2019-14d-m1.5.geojson.gz": {
        "format": "geojson",
        "starttime": "2019-07-04T00:00:00",
        "endtime": "2019-07-18T00:00:00",
        "minmagnitude": 1.5,
        "minlongitude": -118.5,
        "maxlongitude": -117,
        "minlatitude": 35,
        "maxlatitude": 36.5,
        "eventtype": "earthquake",
        "orderby": "time-asc",
    },
}


def url(name: str) -> str:
    return f"{BASE_URL}?{urlencode(QUERIES[name])}"


def file_record(name: str, payload: bytes, packed: bytes, retrieved_at: str) -> dict[str, Any]:
    return {
        "source_url": url(name),
        "retrieved_at": retrieved_at,
        "sha256": sha256_hex(packed),
        "sha256_uncompressed": sha256_hex(payload),
        "size_bytes": len(packed),
        "event_count": len(json.loads(payload)["features"]),
        "query": QUERIES[name],
    }


def provenance(files: dict[str, dict[str, Any]]) -> dict[str, Any]:
    return {
        "source": "usgs-comcat",
        "licence": "public-domain (USGS)",
        "adapter_version": "tests.fixtures.completeness.make_fixture",
        "rule": "never edited by hand; regenerate with this script and re-record",
        "files": files,
        "notes": (
            "Each file is the gzip (level 9, no name or time stamp) of a byte-exact ComCat FDSN "
            "GeoJSON response. Magnitudes are the reported preferred ones (mostly ml and md); the "
            "loader takes them as Mw-equivalent under the NETWORK_PREFERRED_AS_MW policy of "
            "ADR-0019."
        ),
    }


def main() -> None:
    files: dict[str, dict[str, Any]] = {}
    for name in QUERIES:
        with urlopen(url(name), timeout=300) as response:  # fixed https host
            payload: bytes = response.read()
        packed = gzip.compress(payload, compresslevel=9, mtime=0)
        (FIXTURE_DIR / name).write_bytes(packed)
        files[name] = file_record(name, payload, packed, utc_now().isoformat())
    (FIXTURE_DIR / "provenance.json").write_text(
        json.dumps(provenance(files), indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()

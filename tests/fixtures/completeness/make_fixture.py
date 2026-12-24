"""Re-cut the ComCat slice behind the completeness-field check (network). Run from the repo root::

    uv run python -m tests.fixtures.completeness.make_fixture

The other committed California slice is cut at M 3.0, above the network's completeness almost
everywhere, so it cannot say where completeness is. This one is cut at M 0.5. 2017 was chosen before
any estimate was made on it, because it is a full year ahead of both the 2019 Ridgecrest sequence
and the 2018-2019 slice, and because one year is about what fits under a 2 MB file.

ComCat revises records, so a re-cut will not reproduce the committed digest.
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
FILE = "comcat-california-2017-m0.5.geojson.gz"
QUERY: dict[str, Any] = {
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
}


def provenance(payload: bytes, packed: bytes, retrieved_at: str) -> dict[str, Any]:
    return {
        "source": "usgs-comcat",
        "source_url": f"{BASE_URL}?{urlencode(QUERY)}",
        "retrieved_at": retrieved_at,
        "licence": "public-domain (USGS)",
        "adapter_version": "tests.fixtures.completeness.make_fixture",
        "rule": "never edited by hand; regenerate with this script and re-record",
        "file": FILE,
        "sha256": sha256_hex(packed),
        "sha256_uncompressed": sha256_hex(payload),
        "size_bytes": len(packed),
        "event_count": len(json.loads(payload)["features"]),
        "query": QUERY,
        "notes": (
            "The gzip (level 9, no name or time stamp) of a byte-exact ComCat FDSN GeoJSON "
            "response. Magnitudes are the reported preferred ones (mostly ml and md); the loader "
            "takes them as Mw-equivalent under the NETWORK_PREFERRED_AS_MW policy of ADR-0019."
        ),
    }


def main() -> None:
    with urlopen(f"{BASE_URL}?{urlencode(QUERY)}", timeout=300) as response:  # fixed https host
        payload: bytes = response.read()
    packed = gzip.compress(payload, compresslevel=9, mtime=0)
    (FIXTURE_DIR / FILE).write_bytes(packed)
    record = provenance(payload, packed, utc_now().isoformat())
    (FIXTURE_DIR / "provenance.json").write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()

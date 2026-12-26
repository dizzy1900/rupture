"""Storage and time behind the cost table in ADR-0081.

Run: ``uv run python docs/evidence/ledger_sizes.py [LEDGER_DIR]``. Uses committed real catalogues.
With a ledger directory it also times the standalone verifier on it.
"""

from __future__ import annotations

import gzip
import json
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from rupture.adapters.forecasting.smoothed_poisson import SmoothedPoisson
from rupture.domain import Region
from rupture.prospective import verifier as v
from rupture.prospective.ledger import grid_bytes
from rupture.prospective.models import IssueTimes
from rupture.prospective.snapshot import Snapshot, history

REPO = Path(__file__).resolve().parents[2]
CASES = (
    ("california", "forecasting/comcat-california-2018-2019-m3", 3.0, (2019, 12, 1)),
    ("nepal-himalaya", "aftershock/comcat-nepal-2005-2015-m3.8", 4.7, (2015, 6, 1)),
    ("turkiye-eaf", "aftershock/comcat-turkiye-2013-2023-m3.8", 4.6, (2023, 3, 1)),
)


def say(text: str) -> None:
    print(text)  # noqa: T201


def main() -> None:
    month = timedelta(days=30)
    for name, fixture, mc, day in CASES:
        at = datetime(*day, tzinfo=UTC)
        region = Region.model_validate_json(
            (REPO / f"data/regions/{name}/region.json").read_bytes()
        )
        raw = (REPO / f"tests/fixtures/{fixture}.geojson").read_bytes()
        began = time.process_time()
        model = SmoothedPoisson(region, training_start=datetime(2005, 1, 1, tzinfo=UTC), mc=mc)
        shot = Snapshot(raw, at, "committed fixture; the read time is the simulated one")
        grid = model.forecast(history([shot], region, at), at, month)
        data = grid_bytes(grid, IssueTimes(at, at, at + month), 0.001)
        cpu = time.process_time() - began
        rows = (",".join(f"{x:.6g}" for x in row) for row in grid.expected_counts)
        n = len(json.loads(raw)["features"])
        say(
            f"{name}: {len(grid.cell_origins)} cells; sealed grid {len(gzip.compress(data, 9))} B; "
            f"written out in full {len(gzip.compress(chr(10).join(rows).encode(), 9))} B; "
            f"{cpu:.2f} s processor; input {len(gzip.compress(raw, 9)) / n:.0f} B per event"
        )
    if len(sys.argv) > 1:
        began = time.perf_counter()
        cmd = [sys.executable, "-I", "-S", v.__file__, sys.argv[1]]
        done = subprocess.run(cmd, capture_output=True, check=False)
        took = time.perf_counter() - began
        say(f"verifier on {sys.argv[1]}: {took:.1f} s, exit {done.returncode}")


if __name__ == "__main__":
    main()

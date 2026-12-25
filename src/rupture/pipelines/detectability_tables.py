"""Render the detectability demonstration's evidence as the tables in ``docs/DETECTABILITY.md``.

    python -m rupture.pipelines.detectability_tables reports/detectability/demo-wasatch-daily.json

No threshold is printed without the false-positive rate it was measured at (ADR-0076) and the slip
it means on the declared patch. A unit test holds the document to this output.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

LARGE_SLIP_M = 1.0
"""Cells needing more slip than this are marked. A reading aid chosen here, not a physical limit."""

LARGE_SLIP_MARK = "†"
STATION_COUNT = "station count: "
MISMATCH = "all stations; "


def cell(row: dict[str, Any]) -> str:
    """Magnitude, interval, realised false-positive rate and slip of one configuration."""
    if row["mdm_mw"] is None:
        return f"not reached<br>{_rate(row)}"
    low, high = (_mw(v) for v in row["mdm_interval_mw"])
    mark = f" {LARGE_SLIP_MARK}" if row["mdm_slip_m"] > LARGE_SLIP_M else ""
    return f"{_mw(row['mdm_mw'])} [{low}, {high}]<br>{_rate(row)}, {_slip(row)}{mark}"


def lead_table(report: dict[str, Any], ramp_days: float) -> str:
    """One ramp duration: networks down, lead times across."""
    rows = [
        r
        for r in report["rows"]
        if r["ramp_days"] == ramp_days and not r["network"].startswith((STATION_COUNT, MISMATCH))
    ]
    hourly = report["step_days"] < 1.0
    leads = sorted({r["lead_days"] for r in rows})
    heads = [f"lead {lead * 24.0 if hourly else lead:.0f}" for lead in leads]
    cells: dict[str, dict[float, str]] = {}
    for r in rows:
        cells.setdefault(r["network"], {})[r["lead_days"]] = cell(r)
    return _markdown(
        ["Network and filter", *heads],
        [[name, *(by_lead[lead] for lead in leads)] for name, by_lead in cells.items()],
    )


def zero_lead_table(report: dict[str, Any]) -> str:
    """Station counts and wrong templates, with the matched-rate diagnostic beside each."""
    rows = [r for r in report["rows"] if r["network"].startswith((STATION_COUNT, MISMATCH))]
    return _markdown(
        ["Zero lead", "Mw, realised rate, slip", "Mw if this row's rate were 5 % (not held out)"],
        [
            [
                r["network"].removeprefix(STATION_COUNT),
                cell(r),
                _mw(r["matched_rate_mdm_mw"]),
            ]
            for r in rows
        ],
    )


def tables(report: dict[str, Any]) -> list[str]:
    durations = sorted({r["ramp_days"] for r in report["rows"]})
    leads = [
        lead_table(report, d)
        for d in durations
        if any(r["ramp_days"] == d and r["lead_days"] > 0.0 for r in report["rows"])
    ]
    return [*leads, zero_lead_table(report)]


def _markdown(head: list[str], body: list[list[str]]) -> str:
    lines = [head, ["---"] * len(head), *body]
    return "\n".join(f"| {' | '.join(line)} |" for line in lines)


def _mw(value: float | None) -> str:
    return "unbounded" if value is None else f"{value:.2f}"


def _rate(row: dict[str, Any]) -> str:
    return f"{100.0 * row['realised_fpr']:.1f} %"


def _slip(row: dict[str, Any]) -> str:
    slip = row["mdm_slip_m"]
    return f"{slip:.1f} m" if slip >= LARGE_SLIP_M else f"{slip:.2f} m"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("evidence", type=Path)
    args = parser.parse_args(argv)
    report = json.loads(args.evidence.read_text(encoding="utf-8"))
    sys.stdout.write(f"{report['label']}\n\n" + "\n\n".join(tables(report)) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""A built catalogue as one row per earthquake, with the magnitude its Mw was made from."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from rupture.domain import MagnitudeType
from rupture.pipelines.magnitudes import SCORDILIS_2006, SCORDILIS_TABLE, scordilis_2006
from rupture.pipelines.regional_mc_audit.counts import FloatArray
from rupture.pipelines.regional_mc_audit.inputs import BIN_WIDTH

NATIVE_COLUMNS = ["scale", "native", "mw_exact", "slope"]
SOURCE_COLUMNS = [
    "origin_time",
    "latitude",
    "longitude",
    "event_type",
    "mw",
    "mw_conversion",
    "magnitude_type",
    "magnitude_value",
    "magnitude_agency",
    "other_magnitudes_json",
]
MB_FLOOR = min(row[1] for row in SCORDILIS_TABLE if row[0] is MagnitudeType.MB)


def scordilis_line(scale: MagnitudeType, value: float) -> tuple[float, float]:
    """(slope, intercept) of the pipeline's conversion at ``value``, before it rounds the Mw."""
    for from_type, lo, hi, slope, intercept in SCORDILIS_TABLE:
        if from_type is scale and lo <= value <= hi:
            return slope, intercept
    msg = f"{scale.value} {value} is outside the range of every Scordilis relation"
    raise ValueError(msg)


MB_LINE = scordilis_line(MagnitudeType.MB, 4.5)
MS_LINE = scordilis_line(MagnitudeType.MS, 4.5)
"""The relation for Ms up to 6.1: the only one near any cut-off in the audit."""


def mb_to_mw(x: FloatArray) -> FloatArray:
    return MB_LINE[0] * x + MB_LINE[1]


def ms_to_mw(x: FloatArray) -> FloatArray:
    return MS_LINE[0] * x + MS_LINE[1]


NATIVE_TO_MW = {"mb": mb_to_mw, "ms": ms_to_mw}


def _native(row: Any) -> tuple[str, float, float, float]:
    """(scale, native value, unrounded Mw, native-to-Mw slope)."""
    conversion = str(row.mw_conversion)
    if not conversion.startswith(f"{SCORDILIS_2006}:"):
        value = float(row.mw)
        kind = "assumed" if conversion.startswith("assumed") else "moment"
        return kind, value, value, 1.0
    scale = MagnitudeType(conversion.split(":")[1])
    records = [(row.magnitude_type, row.magnitude_value)]
    records += [(m["type"], m["value"]) for m in json.loads(row.other_magnitudes_json)]
    for rtype, value in records:
        if rtype == scale.value and scordilis_2006(scale, value) == row.mw:
            slope, intercept = scordilis_line(scale, value)
            return scale.value, float(value), slope * value + intercept, slope
    msg = f"no source record explains {conversion} = {row.mw}"
    raise ValueError(msg)


def half_cells(d: pd.DataFrame) -> pd.Series:
    """Half the step each native value was written with: 0.05 or 0.005.

    4.37 was written to two decimals. 4.30 is ambiguous, so it is read as one decimal only where
    most values of the same scale, agency and year sit on the 0.1 lattice.
    """
    on = (d.native * 10 - (d.native * 10).round()).abs() < 1e-6
    keys = [d.scale, d.magnitude_agency.fillna("?"), d.origin_time.dt.year]
    coarse = on & (on.groupby(keys).transform("mean") > 0.5)
    return pd.Series(np.where(coarse, BIN_WIDTH / 2, 0.005), index=d.index)


def load(directory: Path) -> pd.DataFrame:
    """Every earthquake under ``directory``, by origin time.

    Added columns: ``scale``, ``native`` (as written), ``mw_exact`` (converted, unrounded),
    ``slope``, ``cell`` (half the native rounding step) and ``half`` (the same in Mw).
    """
    paths = sorted(directory.glob("**/events.parquet"))
    if not paths:
        msg = f"no events.parquet under {directory}; build the catalogue first"
        raise FileNotFoundError(msg)
    d = pd.concat([pd.read_parquet(p, columns=SOURCE_COLUMNS) for p in paths], ignore_index=True)
    d = d[d.event_type == "earthquake"].sort_values("origin_time").reset_index(drop=True)
    has = d.mw.notna()
    d["scale"] = "none"
    for name in NATIVE_COLUMNS[1:]:
        d[name] = np.nan
    parts = [_native(r) for r in d[has].itertuples()]
    d.loc[has, NATIVE_COLUMNS] = pd.DataFrame(parts, index=d.index[has], columns=NATIVE_COLUMNS)
    # mb below the conversion's floor has no Mw; the native mb estimates need it, or that floor
    # would shape the distribution they read
    low = d.mw.isna() & (d.magnitude_type == "mb") & (d.magnitude_value < MB_FLOOR)
    d.loc[low, "scale"] = "mb"
    d.loc[low, "native"] = d.magnitude_value[low]
    for name in NATIVE_COLUMNS[1:]:
        d[name] = d[name].astype(float)
    d["cell"] = half_cells(d)
    d["half"] = d.cell * d.slope
    return d

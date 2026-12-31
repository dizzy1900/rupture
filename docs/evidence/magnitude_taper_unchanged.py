"""Marks U1 and U2 of ADR-0100: what must not change when the tapered law is added.

Prints one hash for each case. Run it on two versions of the code, from the root of each, and compare the
files; a hash holds on one machine and one set of libraries only. ``half`` splits the work::

    PYTHONPATH=src:. python docs/evidence/magnitude_taper_unchanged.py OUT.json forecasts 0
    PYTHONPATH=src:. python docs/evidence/magnitude_taper_unchanged.py OUT.json forecasts 1
    PYTHONPATH=src:. python docs/evidence/magnitude_taper_unchanged.py OUT.json simulator 0

U1 issues forecasts from the committed California fixture and scores nothing. U2 is SYNTHETIC.
"""

import dataclasses
import hashlib
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np

from rupture.adapters.forecasting import etas_batch as sim
from rupture.adapters.forecasting.etas_mizrahi import (
    CalculatedCounts,
    MizrahiETAS,
    incompleteness_for,
)
from rupture.domain import FitResult
from rupture.pipelines import background_law_check as bg
from rupture.pipelines import etas_batch_check as base
from rupture.pipelines.run_forecast import NEW_FORECASTS, issue_forecast
from tests.fixtures.forecasting.loader import FIXTURE_DIR, fixture_region, load_fixture_catalog


def sha(*parts):
    out = hashlib.sha256()
    for part in parts:
        out.update(part if isinstance(part, bytes) else np.ascontiguousarray(part).tobytes())
    return out.hexdigest()


def forecasts(half):
    path = FIXTURE_DIR / "fit-2019-07-01" / "fit_result.json"
    fit = FitResult.model_validate_json(path.read_text(encoding="utf-8"))
    catalog, region = load_fixture_catalog(), fixture_region()
    counts = {
        "simulated": None,
        "uniform": CalculatedCounts(max_horizon_branching_ratio=1.0),
        "smoothed": NEW_FORECASTS,
    }
    issue = (datetime(2019, 7, 1, tzinfo=UTC), datetime(2019, 7, 5, tzinfo=UTC))[half]
    out = {}
    for name, m_max in (("etas", None), ("etas", 7.95), ("etas-i", None)):
        for kind, calculated in counts.items():
            for days in (30,) if calculated is None else (1, 30, 365):
                model = MizrahiETAS(
                    auxiliary_years=0.5, m_max=m_max, incompleteness=incompleteness_for(name)
                )
                model.load_fit(fit.model_copy(update={"model_id": model.model_id}), region)
                grid = issue_forecast(
                    model, catalog, issue, timedelta(days=days),
                    n_simulations=5, seed=3, calculated=calculated,
                )  # fmt: skip
                fields = grid.model_dump(mode="json", exclude={"created_at", "expected_counts"})
                key = f"{name}, m_max {m_max}, {kind}, {issue:%Y-%m-%d}, {days} days"
                out[key] = sha(json.dumps(fields, sort_keys=True).encode(), grid.counts())
    return out


def simulator(_):
    sequence = base._sequence()
    unbounded = dataclasses.replace(sequence.law, m_upper=None)
    cases = {
        "sequence": (sequence, 20_000, "uniform_degrees"),
        "quiet month": (base._quiet(), 100_000, "uniform_degrees"),
        "smoothed background": (
            bg.background_only(base.STRIKE_SLIP, 7.0, "sloping"), 4_000, "smoothed"),
        "sequence, unbounded": (
            dataclasses.replace(sequence, law=unbounded), 20_000, "uniform_degrees"),
    }  # fmt: skip
    out = {}
    for name, (problem, n, background) in cases.items():
        run = sim.simulate_continuations(
            problem, n_catalogs=n, seed=1, max_events_per_catalog=None, background=background,
            keep_events=True, acknowledge_infinite_variance=True,
        )  # fmt: skip
        table = run.table
        placement = "smoothed" if background == "smoothed" else "uniform"
        calculated = bg.calculate(problem, bg.parents_of(problem, placement))
        out[f"{name}: fingerprint"] = problem.fingerprint()
        out[f"{name}: {len(table)} events"] = sha(
            *(getattr(table, field) for field in table.__dataclass_fields__)
        )
        out[f"{name}: calculated"] = sha(calculated.triggered, calculated.cell_error)
    return out


if __name__ == "__main__":
    target, part, which = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])
    found = {"forecasts": forecasts, "simulator": simulator}[part](which)
    target.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8")

"""What the events say about the taper time, for the published and the repaired fits (ADR-0084).

Added after the fits, on an independent reviewer's finding. For the eight corner fits it reports
the likelihood at the stored parameters, the free maximum, and the maximum at each of a grid of
taper times, with the direct offspring within one year, ten years and for ever. No fit is changed.

``python -m rupture.pipelines.repaired_taper --catalogs DIR``
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from rupture.adapters.forecasting.etas_taper import WindowLikelihood
from rupture.pipelines.repaired_baseline import (
    CUTOFFS,
    PUBLISHED_MC,
    Cell,
    common_arguments,
    load_inputs,
    load_model,
    say,
    write_json,
)

GRID = (3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 8.0, 12.0)


def taper(catalogs: Path, regions: Path, baselines: Path) -> dict[str, Any]:
    out: dict[str, Any] = {
        "label": "likelihood of each fit's own window, on events before its cutoff; no score",
        "note": "log-likelihoods are comparable down one profile, never between fits",
        "log10_tau_grid": GRID,
        "fits": {},
    }
    for region_id in PUBLISHED_MC:
        catalog, region = load_inputs(catalogs, regions, region_id)
        for cutoff in CUTOFFS:
            for label in ("---", "EVA"):
                cell = Cell(region_id, cutoff, label)
                model = load_model(cell, catalog, region, baselines, None)
                fit = model.fit_result
                if fit is None:  # pragma: no cover - load_model loaded it
                    raise RuntimeError(cell.name)
                found = WindowLikelihood(model, catalog, region).profile(GRID)
                found["log_likelihood_in_the_fit_file"] = fit.log_likelihood
                key = f"{region_id}/{cutoff:%Y-%m-%d}/{label}"
                out["fits"][key] = found
                say(f"{key}: stored {found['stored']} maximum {found['maximum']}")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m rupture.pipelines.repaired_taper")
    common_arguments(parser)
    args = parser.parse_args()
    write_json(
        args.out or Path("reports/repaired-baseline/taper-profile.json"),
        taper(args.catalogs, args.regions, args.baselines),
    )


if __name__ == "__main__":
    main()

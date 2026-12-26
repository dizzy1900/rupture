# DRAFT, uncommitted, never run on a scored window. It simulates, so it must not be used as it is:
# replace the forecasts with the deterministic expected rates, score the two estimands in the draft
# registrations, and drop the null pair, whose single seed is scored on windows where the primary
# pair is identical and so does not measure the primary pair's noise.
"""ETAS-I against plain ETAS over the protocol schedule, on identical windows and targets.

Pre-registered in ``experiments/etas-i-vs-etas-*/preregistration.yaml``; nothing here chooses
anything those files left open. For every protocol window three grids are issued from the same
history:

- ``etas-i-mizrahi`` — the model under test;
- ``etas-mizrahi`` — the reference;
- ``etas-mizrahi`` again under a different seed — the **null pair**. Its true information gain is
  exactly zero, so whatever it shows is simulation noise, and a difference between the two models
  that is not clearly larger is not a difference.

Refits are yearly, at the protocol's boundaries, and use only earlier events. The output is one
JSON per region holding the per-event log rates of every window, so any interval can be recomputed
from committed evidence without a model.
"""

from __future__ import annotations

import argparse
import json
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np

from rupture.adapters.evaluation.pycsep import PyCSEPEvaluator
from rupture.adapters.forecasting.etas_mizrahi import (
    FIT_RESULT_FILE,
    MizrahiETAS,
    archive_dir,
)
from rupture.adapters.forecasting.leakage import assert_within_window
from rupture.domain import HELMSTETTER_2006, Catalog, FitResult, Region, utc_now
from rupture.models.promotion import pooled_paired_test, pooling_terms
from rupture.pipelines import io
from rupture.pipelines.evaluate import target_slice
from rupture.pipelines.fit_etas import fit_etas
from rupture.pipelines.run_forecast import history_for
from rupture.pipelines.schedule import check_fit_training, issue_times, refit_boundaries
from rupture.scoring.blocks import (
    block_length_sensitivity,
    conclusion_holds_across_lengths,
    effective_blocks,
)
from rupture.scoring.evidence import ClusteringCheck, power_for_result

log = logging.getLogger(__name__)

START = datetime(2022, 1, 1, tzinfo=UTC)
END = datetime(2026, 8, 1, tzinfo=UTC)
STEP = HORIZON = timedelta(days=30)
SEED = 20220101
NULL_SEED = 20220102
N_SIMULATIONS = 5000
SUPERPOSE = 500
BOOTSTRAP_SEED = 0


def fit_at(
    model: MizrahiETAS, catalog: Catalog, region: Region, cutoff: datetime, baselines: Path
) -> FitResult:
    """The archived fit at ``cutoff`` if it was trained on this very slice; otherwise fit now."""
    path = archive_dir(baselines, region.id, cutoff, model.model_id) / FIT_RESULT_FILE
    if path.exists():
        fit = FitResult.model_validate_json(path.read_text(encoding="utf-8"))
        in_hand = MizrahiETAS.training_slice(catalog, region, cutoff, fit.mc)
        if fit.converged and in_hand.event_hash() == fit.training_catalog_hash:
            model.load_fit(fit, region)
            check_fit_training(fit)
            return fit
    fit = fit_etas(
        catalog,
        region,
        cutoff,
        baselines_dir=baselines,
        model=model,
        kind="fit" if cutoff == START else "refit",
    )
    check_fit_training(fit)
    return fit


def models() -> dict[str, MizrahiETAS]:
    return {
        "etas": MizrahiETAS(max_seconds=21600.0),
        "etas_i": MizrahiETAS(max_seconds=21600.0, incompleteness=HELMSTETTER_2006),
    }


def boundaries() -> list[datetime]:
    return [START, *refit_boundaries("yearly", START, issue_times(START, END, STEP, HORIZON)[-1])]


def run_windows(
    catalog: Catalog, region: Region, baselines: Path, *, n_simulations: int = N_SIMULATIONS
) -> dict[str, Any]:
    pair = models()
    evaluator = PyCSEPEvaluator()
    pending = boundaries()
    fits: list[dict[str, Any]] = []
    windows: list[dict[str, Any]] = []
    for issue in issue_times(START, END, STEP, HORIZON):
        while pending and pending[0] <= issue:
            cutoff = pending.pop(0)
            for name, model in pair.items():
                fit = fit_at(model, catalog, region, cutoff, baselines)
                if not fit.converged:
                    msg = f"{name} did not converge at {cutoff.isoformat()} for {region.id}"
                    raise RuntimeError(msg)
                fits.append(_fit_row(fit))
        fit_now = pair["etas"].fit_result
        if fit_now is None:  # pragma: no cover - the first boundary is the first issue time
            raise RuntimeError("no fit loaded")
        history = history_for(catalog, issue, fit_now.mc)
        grids = {
            label: pair[model].forecast(
                history,
                issue,
                HORIZON,
                n_simulations=n_simulations,
                seed=seed,
                superpose=min(SUPERPOSE, n_simulations),
            )
            for label, model, seed in (
                ("etas", "etas", SEED),
                ("etas_i", "etas_i", SEED),
                ("null", "etas", NULL_SEED),
            )
        }
        target = target_slice(catalog, grids["etas"], region)
        assert_within_window(target, issue, issue + HORIZON, what="comparison target")
        terms = {
            label: pooling_terms(evaluator, grids[label], grids["etas"], target)
            for label in ("etas_i", "null")
        }
        windows.append(
            {
                "issue_time": issue.isoformat(),
                "window_end": (issue + HORIZON).isoformat(),
                "target_catalog_hash": target.event_hash(),
                "n_target_events": len(terms["etas_i"]["log_rates"]),
                "identical_grids": bool(
                    np.array_equal(grids["etas"].counts(), grids["etas_i"].counts())
                ),
                "pooling": terms["etas_i"],
                "null_pooling": terms["null"],
            }
        )
        log.info("%s %s scored", region.id, issue.date())
    return {"fits": fits, "windows": windows}


def _fit_row(fit: FitResult) -> dict[str, Any]:
    incompleteness = fit.diagnostics.get("incompleteness") or {}
    return {
        "model_id": fit.model_id,
        "fit_cutoff": fit.fit_cutoff.isoformat(),
        "parameter_snapshot_hash": fit.parameter_snapshot_hash,
        "training_catalog_hash": fit.training_catalog_hash,
        "n_events": fit.n_events,
        "parameters": fit.parameters,
        "branching_ratio": fit.diagnostics["branching_ratio"],
        "iterations": fit.diagnostics["iterations"],
        "at_bound": fit.diagnostics["at_bound"],
        "log_likelihood": fit.log_likelihood,
        "n_target_events": fit.diagnostics["n_target_events"],
        "n_events_above_background_mc": incompleteness.get("n_events_above_background_mc"),
        "n_events_below_their_mc_current": incompleteness.get("n_events_below_their_mc_current"),
    }


def summarise(windows: list[dict[str, Any]], region_id: str, key: str) -> dict[str, Any]:
    """Pooled information gain with block-bootstrap intervals and the effect it could have found."""
    rows = [{"issue_time": w["issue_time"], "pooling": w[key]} for w in windows]
    paired = pooled_paired_test(rows)
    if not paired["decided"]:
        return {"paired_test": paired, "decided": False}
    sensitivity = block_length_sensitivity(
        rows,
        seed=BOOTSTRAP_SEED,
        normal_lower=paired["ig_lower"],
        normal_upper=paired["ig_upper"],
    )
    powered = power_for_result(
        region_id=region_id,
        model_id=key,
        benchmark_model_id="etas-mizrahi",
        n_target_events=paired["target_events"],
        information_gain_per_event=paired["information_gain_per_event"],
        ig_lower=paired["ig_lower"],
        ig_upper=paired["ig_upper"],
        p_value=paired["p_value"],
    )
    return {
        "decided": True,
        "paired_test": paired,
        "effective_windows": effective_blocks(rows),
        "block_bootstrap": [
            {
                "block_length": r.block_length,
                "lower": r.lower,
                "upper": r.upper,
                "level": r.level,
                "skew": r.skew,
                "crosses_zero": r.crosses_zero,
            }
            for r in sensitivity
        ],
        "same_verdict_at_every_block_length": conclusion_holds_across_lengths(sensitivity),
        "minimum_detectable_gain": ClusteringCheck(
            powered=powered, sensitivity=sensitivity
        ).block_mde,
        "minimum_detectable_gain_if_independent": powered.minimum_detectable_gain,
    }


def report(
    region: Region, catalog: Catalog, run: dict[str, Any], n_simulations: int
) -> dict[str, Any]:
    windows = run["windows"]
    differing = [w for w in windows if not w["identical_grids"]]
    return {
        "region_id": region.id,
        "preregistration": f"experiments/etas-i-vs-etas-{region.id}/preregistration.yaml",
        "model_id": "etas-i-mizrahi",
        "benchmark_model_id": "etas-mizrahi",
        "stai": HELMSTETTER_2006.model_dump(mode="json"),
        "catalog_event_hash": catalog.event_hash(),
        "schedule": {
            "start": START.isoformat(),
            "end": END.isoformat(),
            "step_days": STEP.days,
            "horizon_days": HORIZON.days,
            "refit_policy": "yearly",
            "n_simulations": n_simulations,
            "superpose": min(SUPERPOSE, n_simulations),
            "seed": SEED,
            "null_seed": NULL_SEED,
            "bootstrap_seed": BOOTSTRAP_SEED,
        },
        "windows_with_identical_grids": len(windows) - len(differing),
        "targets_in_windows_with_identical_grids": sum(
            w["n_target_events"] for w in windows if w["identical_grids"]
        ),
        "primary": summarise(windows, region.id, "pooling"),
        "null_pair": summarise(windows, region.id, "null_pooling"),
        "fits": run["fits"],
        "windows": windows,
        "generated_at": utc_now().isoformat(),
        "note": "Rupture research output, not an operational alert.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="ETAS-I vs ETAS on the protocol schedule")
    parser.add_argument("--region", required=True)
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--baselines", type=Path, default=Path("baselines"))
    parser.add_argument("--reports", type=Path, default=Path("reports"))
    parser.add_argument("--n-simulations", type=int, default=N_SIMULATIONS)
    parser.add_argument(
        "--fits-only", action="store_true", help="fit every boundary for both models and stop"
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING)
    log.setLevel(logging.INFO)
    region = io.load_region(args.data_dir / "regions" / args.region)
    catalog = io.load_catalog(args.data_dir / "catalogs" / args.region)
    if args.fits_only:
        for cutoff in boundaries():
            for model in models().values():
                fit = fit_at(model, catalog, region, cutoff, args.baselines)
                log.info("%s %s converged=%s", fit.model_id, cutoff.date(), fit.converged)
        return
    out = (
        args.reports / "protocol" / region.id / "eval" / f"schedule-{region.id}-etas-i-vs-etas.json"
    )
    run = run_windows(catalog, region, args.baselines, n_simulations=args.n_simulations)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(report(region, catalog, run, args.n_simulations), indent=2, sort_keys=True)
        + "\n",
        encoding="utf-8",
    )
    log.info("wrote %s", out)


if __name__ == "__main__":
    main()

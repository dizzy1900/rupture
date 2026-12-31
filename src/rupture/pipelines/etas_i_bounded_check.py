"""The **SYNTHETIC** checks of ETAS-I with a declared maximum magnitude (ADR-0093).

Nothing here is an observation and no real catalogue is read. The beds, statistics and marks were
committed before this file existed, in
``experiments/_drafts/etas-i-bounded-synthetic-plan.md``; its names (W1, R2, ...) are used here.
Catalogues come from :mod:`rupture.scoring.recorded_event.synthetic`, which shares no code with the
``etas`` package.

Run the parts in any order, one process at a time. ``shards``, ``fits``, ``wrong`` and ``limits``
keep one file per step in ``--work`` and go on where they stopped::

    python -m rupture.pipelines.etas_i_bounded_check weights --work DIR
    python -m rupture.pipelines.etas_i_bounded_check weights-more --work DIR
    python -m rupture.pipelines.etas_i_bounded_check process --work DIR
    python -m rupture.pipelines.etas_i_bounded_check issue --work DIR
    python -m rupture.pipelines.etas_i_bounded_check shards --work DIR --bed below --count 4
    python -m rupture.pipelines.etas_i_bounded_check limits --work DIR
    python -m rupture.pipelines.etas_i_bounded_check fits --work DIR --bed below --count 24
    python -m rupture.pipelines.etas_i_bounded_check wrong --work DIR --bed below
    python -m rupture.pipelines.etas_i_bounded_check batched --work DIR
    (issue, batched, shards, fits and wrong also with --bed above)
    python -m rupture.pipelines.etas_i_bounded_check summarise --work DIR --out FILE
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import sys
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from rupture.adapters.forecasting.etas_batch import ContinuationProblem, iter_batches
from rupture.adapters.forecasting.etas_bounded import (
    BoundedETAS,
    bounded_beta,
    completeness_factor,
)
from rupture.adapters.forecasting.etas_expected import TriggeringLaw
from rupture.adapters.forecasting.etas_mizrahi import CalculatedCounts, MizrahiETAS
from rupture.domain import (
    Catalog,
    Event,
    FitResult,
    MagnitudeRecord,
    MagnitudeType,
    Provenance,
    Region,
    StaiCoefficients,
    TectonicSetting,
    snapshot_hash,
)
from rupture.domain.recorded_events import BinnedMagnitudeLaw
from rupture.scoring.recorded_event.geometry import RegionGeometry
from rupture.scoring.recorded_event.kernels import EtasParameters, branching_ratio
from rupture.scoring.recorded_event.synthetic import (
    TRUE_PARAMETERS,
    SyntheticCatalogue,
    SyntheticSetup,
    simulate,
)

FloatArray = npt.NDArray[np.float64]

LABEL = "SYNTHETIC: simulated catalogues with declared parameters; no observation enters"
PLAN = "experiments/_drafts/etas-i-bounded-synthetic-plan.md"
SEED = 20270101
ORIGIN = datetime(2000, 1, 1, tzinfo=UTC)
MC, WIDTH, BETA = 3.0, 0.1, math.log(10.0)
AUXILIARY_DAYS, END_DAYS = 100.0, 1500.0
BRANCHING = 0.6
HORIZON = timedelta(days=30)
CURVE = StaiCoefficients(
    offset=2.0, decay=0.75, citation="synthetic: declared for this check, not measured anywhere"
)
BEDS: dict[str, tuple[float, float]] = {"below": (0.79, 6.5), "above": (1.10, 6.0)}
"""``alpha / beta`` and the true maximum magnitude."""

DRAWS, DRAW_CHUNK = 4_000_000, 500_000
PROCESS_CATALOGUES = 2000
RECOVERY_CATALOGUES, WRONG_CATALOGUES = 24, 6
ISSUE_SHARDS = 4
WRONG_BY = (-0.5, 0.5, 1.0, 2.0)
LIMIT_MAXIMA = (7.0, 8.0, 10.0, 12.0, 16.0, 25.0)
BATCHES, SUPERPOSE = 60, 100
BATCHED_CONTINUATIONS, BATCHED_SIZE = 1_000_000, 10_000
LOGS = ("log10_mu", "log10_k0", "log10_c", "log10_tau", "log10_d")


# ---------------------------------------------------------------------------- beds
def setup_for(bed: str) -> SyntheticSetup:
    ratio, maximum = BEDS[bed]
    law = BinnedMagnitudeLaw.gutenberg_richter(
        beta=BETA, m_ref=MC, delta_m=WIDTH, m_top=maximum + WIDTH / 2
    )
    bent = TRUE_PARAMETERS.replaced(
        log10_mu=-5.8, a=ratio * BETA + TRUE_PARAMETERS.rho * TRUE_PARAMETERS.gamma
    )
    scale = BRANCHING / branching_ratio(bent, law.pmf, law.delta_m)
    return SyntheticSetup(
        parameters=bent.replaced(log10_k0=bent.log10_k0 + math.log10(scale)),
        law=law,
        curve=CURVE,
        geometry=RegionGeometry(((0.0, 1.0), (4.0, 1.0), (4.0, 5.0), (0.0, 5.0))),
        auxiliary_days=AUXILIARY_DAYS,
        end_days=END_DAYS,
    )


def draw(bed: str, index: int) -> SyntheticCatalogue:
    rng = np.random.default_rng([SEED, list(BEDS).index(bed), index])
    return simulate(rng, setup_for(bed))


def region() -> Region:
    return Region(
        id="synthetic-square",
        name="SYNTHETIC square (not a place under study)",
        polygon=((0.0, 1.0), (4.0, 1.0), (4.0, 5.0), (0.0, 5.0)),
        depth_max_km=50.0,
        tectonic_setting=TectonicSetting.OTHER,
        cell_size_deg=0.5,
        target_min_magnitude=MC,
        description=LABEL,
    )


def as_catalog(drawn: SyntheticCatalogue, *, complete: bool) -> Catalog:
    """The recorded events, or every event, as the adapter reads a catalogue. Kept in memory."""
    provenance = Provenance(
        source="synthetic",
        retrieved_at=ORIGIN,
        licence="Apache-2.0",
        adapter_version="synthetic-etas-1",
        notes=LABEL,
    )
    events = []
    for i in range(len(drawn)):
        if not (complete or drawn.recorded[i]):
            continue
        mw = round(MC + WIDTH * int(drawn.bin_index[i]), 1)
        events.append(
            Event(
                id=f"synthetic-{i}",
                origin_time=ORIGIN + timedelta(days=float(drawn.days[i])),
                latitude=float(drawn.lat[i]),
                longitude=float(drawn.lon[i]),
                depth_km=10.0,
                magnitude=MagnitudeRecord(value=mw, type=MagnitudeType.MWW, agency="synthetic"),
                mw=mw,
                mw_conversion="synthetic",
                source_catalog="synthetic",
                source_event_id=str(i),
                provenance=provenance,
            )
        )
    return Catalog(
        id="synthetic", built_at=ORIGIN, builder_version="synthetic-etas-1", events=tuple(events)
    )


def true_parameters(p: EtasParameters) -> dict[str, float]:
    names = ("log10_mu", "log10_k0", "a", "log10_c", "omega", "log10_tau", "log10_d", "gamma")
    return {**{k: float(getattr(p, k)) for k in names}, "rho": float(p.rho), "beta": BETA}


def ratio(parts: FloatArray, wholes: FloatArray) -> dict[str, float]:
    """``sum(parts) / sum(wholes)`` with its delta-method standard error over catalogues."""
    value = float(parts.sum() / wholes.sum())
    residual = parts - value * wholes
    error = float(residual.std(ddof=1) * math.sqrt(residual.size) / wholes.sum())
    return {"ratio": value, "standard_error": error, "z": (value - 1.0) / error}


def ratio_verdict(row: dict[str, float]) -> str:
    off, error = abs(row["ratio"] - 1.0), row["standard_error"]
    outside = (off > 0.02, off > 3.0 * error)
    if error > 0.0067:
        return "fail" if all(outside) else "unresolved"
    return "fail" if any(outside) else "pass"


# ---------------------------------------------------------------------------- W1 and W2
def weights(draws: int = DRAWS, stream: int = 10) -> dict[str, Any]:
    """W1: the weight against magnitudes drawn from the law itself.

    As declared it fails: four million draws leave a standard error above 0.005 in some cases.
    ``weights-more`` was added after that was seen: a fresh stream and four times the draws.
    """
    rows = []
    cases = [
        (a, x, d) for a in (0.0, 0.43, 0.79, 1.0, 1.1) for x in (2.55, 3.75) for d in (0.3, 1, 2)
    ]
    for number, (share, span, above) in enumerate(cases):
        rng = np.random.default_rng([SEED, stream, number])
        alpha = share * BETA
        factor = float(completeness_factor(BETA - alpha, above, span))
        sums = np.zeros(5)  # of y, yr, y^2, (yr)^2 = y * yr, where r marks a recorded event
        for _ in range(draws // DRAW_CHUNK):
            x = -np.log1p(rng.random(DRAW_CHUNK) * math.expm1(-BETA * span)) / BETA
            y = np.exp(alpha * x)
            seen = factor * np.where(x >= above, y, 0.0)
            sums += (y.sum(), seen.sum(), (y * y).sum(), (seen * seen).sum(), (y * seen).sum())
        value = sums[1] / sums[0]
        spread = sums[3] - 2 * value * sums[4] + value**2 * sums[2]
        error = math.sqrt(spread) / sums[0]
        rows.append(
            {
                "alpha_over_beta": share,
                "span": span,
                "above": float(above),
                "weight": factor,
                "unbounded_weight": math.exp((BETA - alpha) * above),
                "ratio": value,
                "standard_error": error,
                "z": (value - 1.0) / error,
            }
        )
    off = [abs(r["z"]) > 3.5 for r in rows]
    wide = [r["standard_error"] > 0.005 for r in rows]
    return {
        "draws": draws,
        "cases": rows,
        "cases_too_far_from_1": int(sum(off)),
        "cases_with_too_large_an_error": int(sum(wide)),
        "verdict": "fail" if any(off) or any(wide) else "pass",
    }


def process() -> dict[str, Any]:
    """W2: the weights in catalogues whose recorded events set the threshold for the next."""
    out: dict[str, Any] = {}
    for bed, (share, maximum) in BEDS.items():
        span, alpha = maximum + WIDTH - MC, share * BETA
        table: dict[str, list[list[float]]] = {}
        for index in range(PROCESS_CATALOGUES):
            c = draw(bed, index)
            above = WIDTH * c.level
            carried = np.exp(alpha * WIDTH * c.bin_index)
            source = completeness_factor(BETA - alpha, above, span)
            target = completeness_factor(BETA, above, span)
            package = np.exp((BETA - alpha) * above)
            primary = c.days > AUXILIARY_DAYS
            for name, inside in (("up to 1", c.level <= 10), ("beyond 1", c.level > 10)):
                every = primary & inside & (c.level > 0)
                kept = every & c.recorded
                for what, parts, wholes in (
                    ("source", source * carried, carried),
                    ("source, unbounded weight", package * carried, carried),
                    ("target", target, np.ones(len(c))),
                ):
                    pair = [float(parts[kept].sum()), float(wholes[every].sum())]
                    table.setdefault(f"{what}, {name}", []).append(pair)
        rows = {}
        for key, pairs in table.items():
            columns = np.asarray(pairs)
            row: dict[str, Any] = ratio(columns[:, 0], columns[:, 1])
            if "up to 1" in key:
                row["verdict"] = ratio_verdict(row)
            rows[key] = row
        out[bed] = {"catalogues": PROCESS_CATALOGUES, "rows": rows}
    return out


# ---------------------------------------------------------------------------- fits
def fit(catalog: Catalog, *, maximum: float | None, incomplete: bool) -> FitResult:
    settings: dict[str, Any] = {
        "auxiliary_years": AUXILIARY_DAYS / 365.25,
        "incompleteness": CURVE if incomplete else None,
    }
    model = MizrahiETAS(**settings) if maximum is None else BoundedETAS(m_max=maximum, **settings)
    return model.fit(catalog, region(), ORIGIN + timedelta(days=END_DAYS), mc=MC)


def fit_row(result: FitResult) -> dict[str, Any]:
    d = result.diagnostics
    return {
        "converged": result.converged,
        "reason": d["converged_reason"],
        "at_bound": d["at_bound"],
        "iterations": d["iterations"],
        "n_events": result.n_events,
        "parameters": result.parameters,
        "branching_ratio": d["branching_ratio"],
        "maximum_magnitude": d.get("maximum_magnitude"),
        "largest_source_weight": d.get("largest_source_weight"),
        "largest_target_weight": d.get("largest_target_weight"),
    }


def kept(path: Path, make: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    """The row in ``path``, made and written first if it is not there."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(make(), indent=1, sort_keys=True)
        path.with_suffix(".tmp").write_text(text, encoding="utf-8")
        path.with_suffix(".tmp").replace(path)
    out: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return out


def recovery(bed: str, index: int) -> dict[str, Any]:
    drawn, maximum = draw(bed, index), BEDS[bed][1]
    recorded = as_catalog(drawn, complete=False)
    primary = drawn.days > AUXILIARY_DAYS
    return {
        "events": int(primary.sum()),
        "recorded": int((primary & drawn.recorded).sum()),
        "largest": MC + WIDTH * int(drawn.bin_index.max()),
        "fits": {
            "oracle": fit_row(
                fit(as_catalog(drawn, complete=True), maximum=maximum, incomplete=False)
            ),
            "bounded": fit_row(fit(recorded, maximum=maximum, incomplete=True)),
            "unbounded": fit_row(fit(recorded, maximum=None, incomplete=True)),
            "plain": fit_row(fit(recorded, maximum=maximum, incomplete=False)),
        },
    }


def _held(parameters: dict[str, float], start: float, end: float, maximum: float) -> FitResult:
    """Parameters as a bounded ETAS-I fit, so that a forecast needs no inversion."""
    model = BoundedETAS(m_max=maximum, incompleteness=CURVE)
    return FitResult(
        model_id=model.model_id,
        model_version=model.model_version,
        region_id=region().id,
        fit_cutoff=ORIGIN + timedelta(days=end),
        training_start=ORIGIN,
        training_catalog_hash="synthetic",
        n_events=0,
        mc=MC,
        parameters=parameters,
        parameter_snapshot_hash=snapshot_hash(parameters),
        diagnostics={
            "auxiliary_start": ORIGIN.isoformat(),
            "timewindow_start": (ORIGIN + timedelta(days=start)).isoformat(),
            "delta_m": WIDTH,
            "coppersmith_multiplier": 100.0,
            "maximum_magnitude": maximum,
        },
        converged=True,
        fitted_at=ORIGIN,
    )


def issued_total(
    catalog: Catalog, parameters: dict[str, float], maximum: float | None, *, incomplete: bool
) -> float:
    """Expected events in the 30 days after the last day, calculated."""
    settings: dict[str, Any] = {"incompleteness": CURVE if incomplete else None}
    model = MizrahiETAS(**settings) if maximum is None else BoundedETAS(m_max=maximum, **settings)
    held = _held(parameters, AUXILIARY_DAYS, END_DAYS, maximum or 9.0).model_copy(
        update={"model_id": model.model_id, "model_version": model.model_version}
    )
    model.load_fit(held, region())
    counts = CalculatedCounts(max_horizon_branching_ratio=None)
    end = ORIGIN + timedelta(days=END_DAYS)
    return model.forecast(catalog, end, HORIZON, calculated=counts).total_expected()


def wrong_maximum(bed: str, index: int) -> dict[str, Any]:
    """ETAS-I and plain ETAS with the maximum set wrong, on one catalogue."""
    drawn, true = draw(bed, index), BEDS[bed][1]
    recorded = as_catalog(drawn, complete=False)
    largest = max(e.mw or 0.0 for e in recorded.events)
    base = fit(recorded, maximum=true, incomplete=False)
    # the fit's own window: it opens 100 days after the first recorded event
    opens = float(drawn.days[drawn.recorded][0]) + AUXILIARY_DAYS
    primary = drawn.recorded & (drawn.days > opens)
    steps = drawn.bin_index[primary]
    rows = []
    for shift in (0.0, *WRONG_BY):
        maximum = round(true + shift, 1)
        if maximum < largest - 1e-9:
            rows.append({"shift": shift, "refused": "an event lies above it"})
            continue
        candidate = fit(recorded, maximum=maximum, incomplete=True)
        # the maximum moves only beta in plain ETAS (a unit test holds the fit to this)
        beta = bounded_beta(steps, np.full(steps.size, round((maximum - MC) / WIDTH) + 1), WIDTH)
        plain = {**base.parameters, "beta": beta}
        rows.append(
            {
                "shift": shift,
                "etas_i": fit_row(candidate),
                "etas_i_total": issued_total(
                    recorded, candidate.parameters, maximum, incomplete=True
                ),
                "plain_beta": beta,
                "plain_total": issued_total(recorded, plain, maximum, incomplete=False),
            }
        )
    return {"largest_recorded": largest, "rows": rows}


# ---------------------------------------------------------------------------- C1 to C3
def _issue_case(bed: str) -> tuple[Any, ...]:
    drawn, maximum = draw(bed, 0), BEDS[bed][1]
    inside = drawn.recorded & (drawn.days > 300.0) & (drawn.days < 1400.0)
    first = np.flatnonzero(inside)[np.argmax(drawn.bin_index[inside])]
    day = float(drawn.days[first]) + 1.0
    at = ORIGIN + timedelta(days=day)
    model = BoundedETAS(m_max=maximum, incompleteness=CURVE)
    parameters = true_parameters(setup_for(bed).parameters)
    model.load_fit(_held(parameters, AUXILIARY_DAYS, day, maximum), region())
    state = model.issuance_state(as_catalog(drawn, complete=False).before(at), at)
    settings = CalculatedCounts(max_horizon_branching_ratio=None)
    calculated, how = model._calculated_triggered(state, at, HORIZON, settings)
    magnitude = MC + WIDTH * int(drawn.bin_index[first])
    return model, state, at, settings, calculated, how, magnitude


def issue(bed: str) -> dict[str, Any]:
    model, state, at, settings, calculated, how, magnitude = _issue_case(bed)
    batches = np.asarray(
        [
            model._simulated_triggered(
                state, at, HORIZON, n_simulations=SUPERPOSE, seed=SEED + k, superpose=SUPERPOSE
            )[0]
            for k in range(BATCHES)
        ]
    )
    totals = batches.sum(axis=1)
    mean, error = float(totals.mean()), float(totals.std(ddof=1) / math.sqrt(BATCHES))
    enough = batches.sum(axis=0) * SUPERPOSE >= 20
    cell_error = batches[:, enough].std(axis=0, ddof=1) / math.sqrt(BATCHES)
    t = (batches[:, enough].mean(axis=0) - calculated[enough]) / cell_error
    above = state.sources["source_completeness_above_ref"].to_numpy(dtype=np.float64)
    alpha = BEDS[bed][0] * BETA
    state.sources["xi_plus_1"] = np.exp((BETA - alpha) * above)
    control = float(model._calculated_triggered(state, at, HORIZON, settings)[0].sum())
    return {
        "trigger_magnitude": magnitude,
        "sources": len(state.sources),
        "sources_with_a_raised_threshold": int((above > 1e-6).sum()),
        "calculation": how,
        "calculated": float(calculated.sum()),
        "simulated": mean,
        "standard_error": error,
        "z": (mean - float(calculated.sum())) / error,
        "continuations": BATCHES * SUPERPOSE,
        "cells_judged": int(enough.sum()),
        "mean_squared_t": float(np.mean(t**2)),
        "control_unbounded_weights": control,
        "control_z": (mean - control) / error,
    }


def issue_shard(bed: str, shard: int) -> dict[str, Any]:
    """More continuations of the same case, on seeds ``issue`` did not use."""
    model, state, at, _, calculated, _, _ = _issue_case(bed)
    first = SEED + BATCHES * (shard + 1)
    batches = np.asarray(
        [
            model._simulated_triggered(
                state, at, HORIZON, n_simulations=SUPERPOSE, seed=first + k, superpose=SUPERPOSE
            )[0]
            for k in range(BATCHES)
        ]
    )
    return {
        "batch_totals": batches.sum(axis=1).tolist(),
        "cell_mean": batches.mean(axis=0).ravel().tolist(),
        "cell_mean_square": (batches**2).mean(axis=0).ravel().tolist(),
        "calculated": calculated.ravel().tolist(),
    }


def issue_batched(bed: str) -> dict[str, Any]:
    """The same case against a million continuations of the batched simulator (ADR-0083).

    Added after the shards: in `above` their mean squared t (1.79) hardly passed and one nearly
    empty cell was 4.7 standard errors low. Such cells depend on rare large clusters, so a small
    sample is usually low *and* understates its error; a wrong calculation would look the same.
    The two part here, where errors are about 6.5 times smaller and better known.
    **Declared before the first run:** the calculation holds if the
    total is within 3 standard errors, the mean squared t is at most 1.3 and no cell is off by
    more than 4.5. The simulator is separate code from both the package and the calculation.
    """
    model, state, at, _, calculated, _, _ = _issue_case(bed)
    _, where, lattice = model._require_fit()
    problem = ContinuationProblem.from_issuance(
        state, where, lattice, at, HORIZON, m_max=BEDS[bed][1]
    )
    means = []
    for part in iter_batches(
        problem,
        n_catalogs=BATCHED_CONTINUATIONS,
        seed=SEED,
        max_events_per_catalog=None,
        batch_size=BATCHED_SIZE,
        keep_events=True,
        acknowledge_infinite_variance=True,  # with a maximum it is finite; harmless otherwise
    ):
        table = part.table
        if table is None or part.n_censored:
            msg = "the batched simulator returned no events or a censored catalogue"
            raise RuntimeError(msg)
        cells = table.cell[(~table.is_background) & (table.cell >= 0)]
        means.append(np.bincount(cells, minlength=lattice.n_cells) / part.n_catalogs)
    batches = np.asarray(means)
    n = len(batches)
    error = batches.std(axis=0, ddof=1) / math.sqrt(n)
    t = (batches.mean(axis=0) - calculated) / error
    totals = batches.sum(axis=1)
    total_error = float(totals.std(ddof=1) / math.sqrt(n))
    z = (float(totals.mean()) - float(calculated.sum())) / total_error
    squared, largest = float(np.mean(t**2)), float(np.abs(t).max())
    return {
        "added": "after the follow-up on fresh seeds; its rule was committed before it ran",
        "continuations": BATCHED_CONTINUATIONS,
        "batches": n,
        "calculated": float(calculated.sum()),
        "simulated": float(totals.mean()),
        "standard_error": total_error,
        "z": z,
        "cells_judged": int(t.size),
        "mean_squared_t": squared,
        "largest_t": largest,
        "largest_cell_error": float((error / calculated).max()),
        "verdict": "pass" if abs(z) <= 3.0 and squared <= 1.3 and largest <= 4.5 else "fail",
    }


def pooled_shards(shards: list[dict[str, Any]]) -> dict[str, Any]:
    """C1 and C2 again on the fresh shards, added after C2 failed and C1 was unresolved in `above`.

    An error in the calculation makes the mean squared t grow with the number of continuations;
    chance does not. ``cross_product`` says the same without the noise: the product of the
    deviations of two independent halves, in standard errors of the whole, has mean zero if the
    calculation is exact. It is descriptive: it has no standard error and no mark. The declared
    verdicts stay those of :func:`issue`.
    """
    calculated = np.asarray(shards[0]["calculated"])
    means = np.asarray([r["cell_mean"] for r in shards])
    squares = np.asarray([r["cell_mean_square"] for r in shards])
    totals = np.concatenate([r["batch_totals"] for r in shards])
    n = totals.size
    mean = means.mean(axis=0)
    error = np.sqrt((squares.mean(axis=0) - mean**2) / (n - 1))
    enough = mean * n * SUPERPOSE >= 20
    t = (mean[enough] - calculated[enough]) / error[enough]
    half = len(shards) // 2
    a, b = means[:half].mean(axis=0) - calculated, means[half:].mean(axis=0) - calculated
    total, total_error = float(totals.mean()), float(totals.std(ddof=1) / math.sqrt(n))
    z = (total - float(calculated.sum())) / total_error
    return {
        "added": "after C2 failed and C1 was unresolved in `above`; fresh seeds, both beds",
        "continuations": n * SUPERPOSE,
        "calculated": float(calculated.sum()),
        "simulated": total,
        "standard_error": total_error,
        "z": z,
        "cells_judged": int(enough.sum()),
        "mean_squared_t": float(np.mean(t**2)),
        "mean_squared_t_by_shard": [_shard_t(r, calculated) for r in shards],
        "largest_t": float(np.abs(t).max()),
        "cross_product": float(np.mean(a[enough] * b[enough] / error[enough] ** 2)),
        "C1_follow_up": ("pass" if abs(z) <= 3.0 else "fail")
        if total_error <= 0.015 * total
        else "unresolved",
        "C2_follow_up": "pass" if float(np.mean(t**2)) <= 1.8 else "fail",
    }


def _shard_t(shard: dict[str, Any], calculated: FloatArray) -> float:
    mean, square = np.asarray(shard["cell_mean"]), np.asarray(shard["cell_mean_square"])
    enough = mean * BATCHES * SUPERPOSE >= 20
    error = np.sqrt((square - mean**2)[enough] / (BATCHES - 1))
    return float(np.mean(((mean[enough] - calculated[enough]) / error) ** 2))


# ---------------------------------------------------------------------------- L1 and L2
def limits(work: Path) -> dict[str, Any]:
    recorded = as_catalog(draw("below", 0), complete=False)
    truth = true_parameters(setup_for("below").parameters)
    fits: dict[str, Any] = {}
    for maximum in (None, *LIMIT_MAXIMA):
        name = "unbounded" if maximum is None else f"{maximum:g}"

        def make(at: float | None = maximum) -> dict[str, Any]:
            return fit_row(fit(recorded, maximum=at, incomplete=True))

        fits[name] = kept(work / "limits" / f"{name}.json", make)
    totals = {
        "unbounded" if m is None else f"{m:g}": issued_total(recorded, truth, m, incomplete=True)
        for m in (None, *LIMIT_MAXIMA, 40.0)
    }
    return {"fits": fits, "totals_at_true_parameters": totals}


# ---------------------------------------------------------------------------- stored fits
def bounded_reading(stored: FitResult, maximum: float, horizon_days: float = 30.0) -> Any:
    """A stored fit made without a maximum and without a raised ``Mc(t)``, refitted with one.

    Arithmetic, not a fit, and not SYNTHETIC: it takes a committed ``fit_result.json``. With every
    training event at one completeness both weights are 1, the maximum moves only ``beta``, and the
    stored ``beta`` gives back the mean magnitude the new one needs. That no training event lies
    above ``maximum`` is assumed, because a stored fit does not say.
    """
    incomplete = stored.diagnostics.get("incompleteness") or {}
    if incomplete.get("n_events_above_background_mc", 0) or stored.diagnostics["beta_fixed"]:
        msg = "events were recorded under a raised Mc(t), or beta was fixed: this needs a refit"
        raise ValueError(msg)
    width = float(stored.diagnostics["delta_m"])
    mean = 1.0 / math.expm1(width * stored.parameters["beta"])
    beta = bounded_beta([mean], [round((maximum - stored.mc) / width) + 1], width)
    law = TriggeringLaw.from_fit(
        {**stored.parameters, "beta": beta}, m_ref=stored.mc, delta_m=width, m_max=maximum
    )
    within = float(1.0 - law.survival(horizon_days))
    return {
        "beta": beta,
        "alpha": law.alpha,
        "branching_ratio": law.branching_ratio,
        "horizon_branching_ratio": law.branching_ratio * within,
    }


# ---------------------------------------------------------------------------- summary
def equivalence(values: list[float], tolerance: float) -> dict[str, Any]:
    d = np.asarray(values, dtype=np.float64)
    mean, error = float(d.mean()), float(d.std(ddof=1) / math.sqrt(d.size))
    if abs(mean) + 2.0 * error <= tolerance:
        verdict = "pass"
    elif abs(mean) - 2.0 * error > tolerance:
        verdict = "fail"
    else:
        verdict = "unresolved"
    return {
        "mean": mean,
        "standard_error": error,
        "catalogues": d.size,
        "tolerance": tolerance,
        "verdict": verdict,
    }


def quantities(row: dict[str, Any], maximum: float) -> dict[str, float]:
    p = row["parameters"]
    law = TriggeringLaw.from_fit(p, m_ref=MC, delta_m=WIDTH, m_max=maximum)
    return {
        "beta": p["beta"] / BETA - 1.0,
        "ln_n": math.log(law.branching_ratio),
        "ln_mu": p["log10_mu"] * math.log(10.0),
        "alpha": law.alpha,
    }


def _usable(row: dict[str, Any]) -> bool:
    return bool(row["converged"]) and not row["at_bound"]


def summarise_bed(rows: list[dict[str, Any]], bed: str) -> dict[str, Any]:
    maximum = BEDS[bed][1]
    truth = quantities({"parameters": true_parameters(setup_for(bed).parameters)}, maximum)
    usable = {k: [_usable(r["fits"][k]) for r in rows] for k in rows[0]["fits"]}
    table = [{k: quantities(f, maximum) for k, f in r["fits"].items()} for r in rows]

    def differences(name: str, what: str, against: str = "oracle") -> list[float]:
        return [
            t[name][what] - (truth[what] if against == "truth" else t[against][what])
            for i, t in enumerate(table)
            if usable[name][i] and (against == "truth" or usable[against][i])
        ]

    reported = {
        f"{name} minus {against}": {
            what: {
                "mean": float(np.mean(v)),
                "standard_error": float(np.std(v, ddof=1) / math.sqrt(len(v))),
                "catalogues": len(v),
            }
            for what in truth
            if len(v := differences(name, what, against)) > 2
        }
        for name in usable
        for against in ("oracle", "truth")
        if name != against
    }
    both = [
        (t["bounded"]["ln_n"] - t["oracle"]["ln_n"], t["unbounded"]["ln_n"] - t["oracle"]["ln_n"])
        for i, t in enumerate(table)
        if usable["bounded"][i] and usable["unbounded"][i] and usable["oracle"][i]
    ]
    rms = [float(np.sqrt(np.mean(np.square(c)))) for c in zip(*both, strict=True)] if both else []
    n_usable = sum(usable["bounded"])
    return {
        "catalogues": len(rows),
        "events": sum(r["events"] for r in rows),
        "missed": 1.0 - sum(r["recorded"] for r in rows) / sum(r["events"] for r in rows),
        "R1": equivalence(differences("bounded", "beta", "truth"), 0.02),
        "R2": equivalence(differences("bounded", "ln_n"), 0.10),
        "R3": equivalence(differences("bounded", "ln_mu"), 0.10),
        "R4": {"usable": n_usable, "verdict": "pass" if n_usable >= 22 else "fail"},
        "R5": {
            "catalogues": len(both),
            "rms_bounded": rms[0] if rms else None,
            "rms_unbounded": rms[1] if rms else None,
            "verdict": ("pass" if rms[0] <= 1.10 * rms[1] else "fail") if rms else "unresolved",
        },
        "usable_fits": {k: sum(v) for k, v in usable.items()},
        "reported": reported,
    }


def _limit_marks(found: dict[str, Any]) -> dict[str, Any]:
    fits, totals = found["fits"], found["totals_at_true_parameters"]
    free = fits["unbounded"]["parameters"]
    gaps = {
        k: max(abs(f["parameters"][p] - free[p]) for p in free)
        for k, f in fits.items()
        if k != "unbounded"
    }
    away = {k: abs(v / totals["unbounded"] - 1.0) for k, v in totals.items() if k != "unbounded"}
    steps = [away[k] for k in sorted(away, key=float)]  # the file sorts its keys as text
    falling = all(b < a for a, b in pairwise(steps))
    return {
        "largest_parameter_gap": gaps,
        "relative_total_gap": away,
        "L1": "pass" if gaps["25"] <= 1e-3 else "fail",
        "L2": "pass" if falling and steps[-1] <= 1e-4 else "fail",
    }


def _wrong_table(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for k, shift in enumerate((0.0, *WRONG_BY)):
        fitted = [r["rows"] for r in rows if "refused" not in r["rows"][k]]
        # averages need a usable ETAS-I fit at this maximum and at the true one
        kept_rows = [r for r in fitted if _usable(r[k]["etas_i"]) and _usable(r[0]["etas_i"])]
        held = [r[k] for r in kept_rows]
        line: dict[str, Any] = {
            "shift": shift,
            "refused": len(rows) - len(fitted),
            "usable": sum(_usable(r[k]["etas_i"]) for r in fitted),
            "averaged_over": len(held),
        }
        if held:
            same = [r[0] for r in kept_rows]
            pairs = list(zip(held, same, strict=True))

            def mean(of: Callable[[dict[str, Any]], float], pairs: Any = pairs) -> float:
                return float(np.mean([of(a) - of(b) for a, b in pairs]))

            ratios = [r["etas_i"]["branching_ratio"] for r in held]
            line |= {
                "etas_i_branching_ratio": float(np.mean(ratios)),
                "etas_i_branching_ratios_of_1_or_more": sum(x >= 1.0 for x in ratios),
                "etas_i_total_times": sorted(
                    a["etas_i_total"] / b["etas_i_total"] for a, b in pairs
                ),
                "plain_total_times": sorted(a["plain_total"] / b["plain_total"] for a, b in pairs),
                "change_in_ln_etas_i_total": mean(lambda r: math.log(r["etas_i_total"])),
                "change_in_ln_plain_total": mean(lambda r: math.log(r["plain_total"])),
                "ln_etas_i_over_plain": float(
                    np.mean([math.log(r["etas_i_total"] / r["plain_total"]) for r in held])
                ),
                "change_in_alpha": mean(
                    lambda r: (
                        r["etas_i"]["parameters"]["a"]
                        - r["etas_i"]["parameters"]["rho"] * r["etas_i"]["parameters"]["gamma"]
                    )
                ),
                "change_in_beta": mean(lambda r: r["etas_i"]["parameters"]["beta"]),
            }
        out.append(line)
    return out


def summarise(work: Path) -> dict[str, Any]:
    def read(name: str) -> Any:
        return json.loads((work / name).read_text(encoding="utf-8"))

    def rows(kind: str, bed: str, n: int) -> list[dict[str, Any]]:
        return [read(f"{kind}/{bed}-{i:02d}.json") for i in range(n)]

    issued = {bed: read(f"issue-{bed}.json") for bed in BEDS}
    for r in issued.values():
        tight = r["standard_error"] <= 0.015 * r["simulated"]
        r["C1"] = ("pass" if abs(r["z"]) <= 3.0 else "fail") if tight else "unresolved"
        r["C2"] = "pass" if r["mean_squared_t"] <= 1.8 else "fail"
        r["C3"] = "pass" if abs(r["control_z"]) > 3.0 else "fail"
    found = read("limits.json")
    return {
        "label": LABEL,
        "plan": PLAN,
        "seed": SEED,
        "beds": {
            bed: {
                "alpha_over_beta": BEDS[bed][0],
                "maximum_magnitude": BEDS[bed][1],
                "parameters": true_parameters(setup_for(bed).parameters),
            }
            for bed in BEDS
        },
        "W1": read("weights.json"),
        "W1_with_more_draws": {
            "added": "after W1 failed on its standard error; a fresh stream, 16,000,000 draws",
            **read("weights-more.json"),
        },
        "W2": read("process.json"),
        "recovery": {b: summarise_bed(rows("fits", b, RECOVERY_CATALOGUES), b) for b in BEDS},
        "issue": issued,
        "issue_with_more_continuations": {
            b: pooled_shards(rows("shards", b, ISSUE_SHARDS)) for b in BEDS
        },
        "issue_batched": {b: read(f"batched-{b}.json") for b in BEDS},
        "limits": {**_limit_marks(found), **found},
        "wrong_maximum": {b: _wrong_table(rows("wrong", b, WRONG_CATALOGUES)) for b in BEDS},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0] if __doc__ else None)
    parts = (
        "weights",
        "weights-more",
        "process",
        "issue",
        "batched",
        "limits",
        "shards",
        "fits",
        "wrong",
        "summarise",
    )
    parser.add_argument("part", choices=parts)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--bed", choices=tuple(BEDS), default="below")
    parser.add_argument("--first", type=int, default=0)
    parser.add_argument("--count", type=int, default=1)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    logging.disable(logging.WARNING)
    work, bed = args.work, args.bed
    chosen = range(args.first, args.first + args.count)
    if args.part == "summarise":
        text = json.dumps(summarise(work), indent=1, sort_keys=True, allow_nan=False) + "\n"
        (args.out or work / "summary.json").write_text(text, encoding="utf-8")
    elif args.part in ("fits", "wrong", "shards"):
        make = {"fits": recovery, "wrong": wrong_maximum, "shards": issue_shard}[args.part]
        for i in chosen:
            kept(work / args.part / f"{bed}-{i:02d}.json", lambda i=i: make(bed, i))  # type: ignore[misc]
            sys.stdout.write(f"{args.part} {bed} {i}\n")
            sys.stdout.flush()
    elif args.part == "batched":
        kept(work / f"batched-{bed}.json", lambda: issue_batched(bed))
    elif args.part == "issue":
        kept(work / f"issue-{bed}.json", lambda: issue(bed))
    else:
        whole: dict[str, Callable[[], dict[str, Any]]] = {
            "weights": weights,
            "weights-more": lambda: weights(4 * DRAWS, stream=11),
            "process": process,
            "limits": lambda: limits(work),
        }
        kept(work / f"{args.part}.json", whole[args.part])


if __name__ == "__main__":
    main()

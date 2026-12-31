"""EXPLORATORY: the published and the repaired ETAS recipe on 2015-2021 (ADR-0084).

Every fit is made on events before 2015-01-01 and issues 85 consecutive 30-day forecasts, the last
ending 2021-12-25. Both recipes are scored on the same target events in the same cells. The span
holds the 2015 Gorkha sequence in Nepal and the January 2020 sequence in Türkiye, so the output is
a description of those windows: per-window differences, their concentration in single sequences and
the scatter between simulation seeds. It contains no significance statement of any kind, because
none is valid here (ADR-0082).

The comparison is not registered, was planned by people who had seen this catalogue, and the
published recipe's Mc was estimated on data that include these windows.

A forecast is a rate per cell above the fit's own magnitude edge, times a Gutenberg-Richter law, so
one simulation per window serves every target threshold. ``issue`` stores those cell rates;
``score`` reads them.
"""

from __future__ import annotations

import argparse
import math
import sys
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from etas import inversion as etas_inversion
from scipy.special import gammaln

from rupture.adapters.forecasting.etas_mizrahi import (
    gr_bin_probabilities,
    smoothed_background_mass,
)
from rupture.adapters.forecasting.etas_objective import background_probabilities
from rupture.adapters.forecasting.etas_repaired import RecipeETAS
from rupture.adapters.forecasting.grid import build_lattice, magnitude_bin_indices
from rupture.domain import Catalog, FitResult, Region
from rupture.pipelines.baseline_recipe import rule_inputs
from rupture.pipelines.repaired_baseline import (
    CUTOFFS,
    EXIT_UNFINISHED,
    LABELS,
    M_MAX,
    PUBLISHED_MC,
    SPENT_FROM,
    Cell,
    attribution,
    common_arguments,
    load_inputs,
    load_model,
    read_fit,
    run_pending,
    say,
    write_json,
)

FloatArray = npt.NDArray[np.float64]

FIT_CUTOFF = CUTOFFS[0]
HORIZON = timedelta(days=30)
N_WINDOWS = 85
N_SIMULATIONS = 500  # per seed, drawn in one call; five seeds make 2,500 per corner
SEEDS = (11, 12, 13, 14, 15)
ATTRIBUTION_SEED = SEEDS[0]
CORNERS = ("---", "EVA")
TAILS = ("none", "bounded")
# Mark C5: where resampled years give another Mc too often, the raised arms go beside the result.
# At the 2015 cutoff that is Türkiye. Its +0.2 arm has no completeness at the lowest target
# magnitude (its law starts at 4.75, the targets at 4.65), so only the +0.1 arm can be scored.
ARM_SHIFT = 0.1
ARMS: dict[str, tuple[str, ...]] = {"nepal-himalaya": (), "turkiye-eaf": (f"EVA+{ARM_SHIFT:.1f}",)}
BLOCK_LENGTH = 6  # an anchor event's window and the five after it (ADR-0082)
ANCHOR_MAGNITUDE = 6.0

LABEL = (
    "EXPLORATORY and unregistered. Fits before 2015-01-01, scores on 2015-2021 only. The "
    "published corner's Mc was estimated on data to 2026-08-01, which includes these windows."
)


@dataclass(frozen=True, slots=True)
class Threshold:
    """Which events are targets. ``aligned`` counts whole bins, ``published`` counts mw >= m."""

    name: str
    lowest: dict[str, float]

    def selects(self, region_id: str, mw: float) -> bool:
        return round(mw, 6) >= self.lowest[region_id] - 1e-9


# The larger of the published threshold and the rule's floor at the 2015 cutoff, as a bin edge;
# and the published thresholds as they were used.
THRESHOLDS = (
    Threshold("bin-edge", {"nepal-himalaya": 4.75, "turkiye-eaf": 4.65}),
    Threshold("published", {"nepal-himalaya": 4.7, "turkiye-eaf": 4.6}),
)


def windows() -> tuple[tuple[datetime, datetime], ...]:
    out = tuple(
        (FIT_CUTOFF + i * HORIZON, FIT_CUTOFF + (i + 1) * HORIZON) for i in range(N_WINDOWS)
    )
    if out[-1][1] > SPENT_FROM:
        msg = "a comparison window reaches the spent test period"
        raise RuntimeError(msg)
    return out


@dataclass(frozen=True, slots=True)
class ForecastSet:
    region_id: str
    label: str
    tail: str
    seed: int

    @property
    def cell(self) -> Cell:
        return cell_of(self.region_id, self.label)


def cell_of(region_id: str, label: str) -> Cell:
    """The 2015 fit called ``label``, which may name an arm."""
    base, _, shift = label.partition("+")
    return Cell(region_id, FIT_CUTOFF, base, float(shift or 0.0))


def forecast_sets(region_id: str) -> Iterator[ForecastSet]:
    for seed in SEEDS:
        for tail in reversed(TAILS):
            for label in CORNERS:
                yield ForecastSet(region_id, label, tail, seed)
    for label in (*LABELS, *ARMS[region_id]):
        if label not in CORNERS:
            yield ForecastSet(region_id, label, "bounded", ATTRIBUTION_SEED)


# ------------------------------------------------------------------ issuing
def cell_rates(model: RecipeETAS, catalog: Catalog, issue: datetime, seed: int) -> FloatArray:
    """Expected events per cell above the fit's own edge, for one 30-day window."""
    grid = model.forecast(
        model.history_for(catalog, issue),
        issue,
        HORIZON,
        n_simulations=N_SIMULATIONS,
        seed=seed,
        superpose=N_SIMULATIONS,
    )
    share = float(magnitude_law(model.fit_result, model.m_max, grid.magnitude_bin_edges).sum())
    return np.asarray(grid.counts().sum(axis=1) / share, dtype=np.float64)


def magnitude_law(
    fit: FitResult | None, m_max: float | None, edges: tuple[float, ...]
) -> FloatArray:
    if fit is None:
        msg = "the model has no fit loaded"
        raise RuntimeError(msg)
    return gr_bin_probabilities(
        fit.parameters["beta"], fit.mc - 0.05, edges, None if m_max is None else m_max + 0.05
    )


def pending_windows(args: argparse.Namespace, region_id: str) -> Iterator[Callable[[float], None]]:
    """One task per window: every missing forecast set of that window, sharing its state."""
    catalog, region = load_inputs(args.catalogs, args.regions, region_id)
    sets = list(forecast_sets(region_id))
    fits = {s.label: read_fit(s.cell, args.baselines) for s in sets}
    models: dict[tuple[str, str], RecipeETAS] = {}
    n_cells = build_lattice(region).n_cells
    for label in dict.fromkeys(s.label for s in sets):
        mine = [s for s in sets if s.label == label]
        for i, (issue, _end) in enumerate(windows()):
            part = args.work / "windows" / region_id / fits[label].parameter_snapshot_hash[:12]
            path = part / f"{label}_{i:02d}.npz"
            if path.exists():
                continue

            def task(
                _left: float,
                mine: Sequence[ForecastSet] = mine,
                issue: datetime = issue,
                path: Path = path,
                label: str = label,
            ) -> None:
                rates = np.empty((len(mine), n_cells))
                for j, s in enumerate(mine):
                    if (label, s.tail) not in models:
                        bound = M_MAX[region_id] if s.tail == "bounded" else None
                        models[label, s.tail] = load_model(
                            s.cell, catalog, region, args.baselines, bound
                        )
                    rates[j] = cell_rates(models[label, s.tail], catalog, issue, s.seed)
                path.parent.mkdir(parents=True, exist_ok=True)
                temporary = path.with_name(f".{path.name}")
                np.savez_compressed(
                    temporary, rates=rates, sets=[f"{s.tail}/{s.seed}" for s in mine]
                )
                temporary.replace(path)

            yield task


def read_rates(args: argparse.Namespace, s: ForecastSet) -> FloatArray:
    """Windows by cells."""
    fit = read_fit(s.cell, args.baselines)
    part = args.work / "windows" / s.region_id / fit.parameter_snapshot_hash[:12]
    rows = []
    for i in range(N_WINDOWS):
        with np.load(part / f"{s.label}_{i:02d}.npz") as stored:
            rows.append(stored["rates"][list(stored["sets"]).index(f"{s.tail}/{s.seed}")])
    return np.asarray(rows)


# ------------------------------------------------------------------ scoring
@dataclass(frozen=True, slots=True)
class Targets:
    window: npt.NDArray[np.int64]
    cell: npt.NDArray[np.int64]
    bin: npt.NDArray[np.int64]
    n_outside_cells: int


def targets(catalog: Catalog, region: Region, threshold: Threshold) -> Targets:
    spans = windows()
    lattice = build_lattice(region)
    edges = scoring_edges(region, threshold)
    rows = []
    outside = 0
    for e in rule_inputs(catalog, region, spans[-1][1]):
        if e.mw is None or e.origin_time < FIT_CUTOFF:
            continue
        if not threshold.selects(region.id, e.mw):
            continue
        cell = int(lattice.cell_indices([e.longitude], [e.latitude])[0])
        if cell < 0:
            outside += 1
            continue
        j = int(magnitude_bin_indices([e.mw], edges, region.magnitude_bin_width)[0])
        rows.append(((e.origin_time - FIT_CUTOFF) // HORIZON, cell, j))
    table = np.asarray(rows, dtype=np.int64).reshape(-1, 3)
    return Targets(table[:, 0], table[:, 1], table[:, 2], outside)


def scoring_edges(region: Region, threshold: Threshold) -> tuple[float, ...]:
    lowest = threshold.lowest[region.id]
    return region.model_copy(update={"target_min_magnitude": lowest}).magnitude_bin_edges()


def score(rates: FloatArray, law: FloatArray, t: Targets) -> dict[str, FloatArray]:
    """The joint Poisson log-likelihood per window, and its three parts.

    ``joint = count + space + magnitude - log(n_ij!)``: how many, where, how large. An event in a
    cell with rate zero makes ``space`` and ``joint`` minus infinity, which is what the forecast
    said; such events are counted in the report.
    """
    n = len(rates)
    total = rates.sum(axis=1) * law.sum()
    observed = np.bincount(t.window, minlength=n).astype(np.float64)
    with np.errstate(divide="ignore"):
        where = np.log(rates[t.window, t.cell] / rates.sum(axis=1)[t.window])
        size = np.log(law[t.bin] / law.sum())
    space = np.zeros(n)
    magnitude = np.zeros(n)
    np.add.at(space, t.window, where)
    np.add.at(magnitude, t.window, size)
    count = observed * np.log(total) - total
    repeats = np.zeros(n)
    keys, multiplicity = np.unique(np.stack([t.window, t.cell, t.bin]), axis=1, return_counts=True)
    np.add.at(repeats, keys[0], gammaln(multiplicity + 1.0))
    return {
        "forecast": total,
        "observed": observed,
        "count": count,
        "space": space,
        "magnitude": magnitude,
        "joint": count + space + magnitude - repeats,
    }


def sequence_blocks(
    catalog: Catalog,
    region: Region,
    spans: Sequence[tuple[datetime, datetime]] | None = None,
) -> list[dict[str, Any]]:
    """Runs of windows opened by an M >= 6 event: its window and the five after it.

    An anchor inside a running block starts no new one, so no window belongs to two blocks.
    ``spans`` are other equal back-to-back windows; left out, they are this module's.
    """
    spans = windows() if spans is None else spans
    first, length = spans[0][0], spans[0][1] - spans[0][0]
    blocks: list[dict[str, Any]] = []
    for e in rule_inputs(catalog, region, spans[-1][1]):
        if e.mw is None or e.origin_time < first or e.mw < ANCHOR_MAGNITUDE - 0.05:
            continue
        w = (e.origin_time - first) // length
        anchor = f"{e.origin_time:%Y-%m-%d} M{e.mw:.2f}"
        if blocks and w <= blocks[-1]["windows"][-1]:
            blocks[-1]["anchors"].append(anchor)
        else:
            stop = min(w + BLOCK_LENGTH, len(spans))
            blocks.append({"anchors": [anchor], "windows": list(range(w, stop))})
    return blocks


def concentration(
    difference: FloatArray, observed: FloatArray, blocks: list[dict[str, Any]]
) -> dict[str, Any]:
    """Where a total difference comes from: single windows, single sequences, everything else."""
    total, n = float(difference.sum()), float(observed.sum())
    order = np.argsort(-np.abs(difference), kind="stable")
    in_blocks = sorted({w for b in blocks for w in b["windows"]})
    outside = np.setdiff1d(np.arange(difference.size), in_blocks)

    def part(index: Sequence[int] | npt.NDArray[np.intp]) -> dict[str, float]:
        chosen = np.asarray(index, dtype=np.intp)
        return {
            "difference": float(difference[chosen].sum()),
            "target_events": float(observed[chosen].sum()),
            "difference_of_the_rest": total - float(difference[chosen].sum()),
        }

    return {
        "total": total,
        "target_events": n,
        "per_window": total / difference.size,
        "per_target_event": total / n if n else None,
        "windows_where_repaired_is_higher": int((difference > 0).sum()),
        "largest_1_window": part(order[:1]),
        "largest_3_windows": part(order[:3]),
        "blocks": [{"anchors": b["anchors"], **part(b["windows"])} for b in blocks],
        "outside_every_block": part(outside),
    }


def compare(args: argparse.Namespace, region_id: str) -> dict[str, Any]:
    catalog, region = load_inputs(args.catalogs, args.regions, region_id)
    blocks = sequence_blocks(catalog, region)
    rates = {s: read_rates(args, s) for s in forecast_sets(region_id)}
    fits = {s.label: read_fit(s.cell, args.baselines) for s in rates}
    out: dict[str, Any] = {
        "label": LABEL,
        "region_id": region_id,
        "windows": [f"{a:%Y-%m-%d}" for a, _ in windows()],
        "last_window_ends": windows()[-1][1].isoformat(),
        "n_simulations": N_SIMULATIONS,
        "seeds": SEEDS,
        "m_max_of_the_bounded_tail": M_MAX[region_id],
        "sequence_blocks": blocks,
        "statement": f"on these {N_WINDOWS} windows, {len(blocks)} sequence blocks",
        "tables": {},
    }
    for threshold in THRESHOLDS:
        t = targets(catalog, region, threshold)
        edges = scoring_edges(region, threshold)

        def scored(s: ForecastSet, t: Targets = t, edges: tuple[float, ...] = edges) -> Any:
            bound = M_MAX[region_id] if s.tail == "bounded" else None
            return score(rates[s], magnitude_law(fits[s.label], bound, edges), t)

        table: dict[str, Any] = {
            "lowest_target_magnitude": threshold.lowest[region_id],
            "target_events": len(t.window),
            "events_outside_every_cell": t.n_outside_cells,
            "tails": {},
        }
        for tail in TAILS:
            by_seed = [
                [scored(ForecastSet(region_id, label, tail, seed)) for label in CORNERS]
                for seed in SEEDS
            ]
            mean = [
                {k: np.mean([pair[c][k] for pair in by_seed], axis=0) for k in by_seed[0][c]}
                for c in range(2)
            ]
            parts: dict[str, Any] = {}
            for part in ("joint", "count", "space", "magnitude"):
                seeds = np.asarray([new[part].sum() - old[part].sum() for old, new in by_seed])
                difference = np.asarray(mean[1][part] - mean[0][part])
                if not np.all(np.isfinite(difference)):
                    parts[part] = {
                        "not_finite": True,
                        "windows": np.flatnonzero(~np.isfinite(difference)).tolist(),
                    }
                    continue
                scatter = float(seeds.std(ddof=1))
                parts[part] = {
                    **concentration(difference, mean[0]["observed"], blocks),
                    "total_by_seed": seeds.tolist(),
                    "seed_standard_deviation": scatter,
                    "resolved_above_simulation_noise": bool(
                        abs(float(difference.sum())) >= 2.0 * scatter
                    ),
                }
            pooled = [
                score(
                    np.mean([rates[ForecastSet(region_id, x, tail, s)] for s in SEEDS], axis=0),
                    magnitude_law(fits[x], M_MAX[region_id] if tail == "bounded" else None, edges),
                    t,
                )
                for x in CORNERS
            ]
            table["tails"][tail] = {
                "repaired_minus_published": parts,
                # Added after the first scoring. The logarithm of a noisy rate is low on average, so
                # averaging five scores penalises the noisier forecast; one score of the averaged
                # rates does so less.
                "repaired_minus_published_from_averaged_rates": {
                    part: concentration(
                        pooled[1][part] - pooled[0][part], pooled[0]["observed"], blocks
                    )
                    for part in ("joint", "count", "space", "magnitude")
                },
                "per_window": {
                    "observed": mean[0]["observed"].tolist(),
                    **{
                        f"{name}_{k}": mean[c][k].tolist()
                        for c, name in enumerate(("published", "repaired"))
                        for k in ("forecast", "joint")
                    },
                },
                "forecast_total": {
                    "published": float(mean[0]["forecast"].sum()),
                    "repaired": float(mean[1]["forecast"].sum()),
                    "observed": float(mean[0]["observed"].sum()),
                },
            }
        eight = {
            label: scored(ForecastSet(region_id, label, "bounded", ATTRIBUTION_SEED))
            for label in LABELS
        }
        table["attribution_bounded_tail_one_seed"] = {
            part: attribution({x: float(eight[x][part].sum()) for x in LABELS})
            for part in ("joint", "count", "space", "magnitude", "forecast")
            if all(math.isfinite(eight[x][part].sum()) for x in LABELS)
        }
        if threshold.name == "bin-edge":
            table["arms_bounded_tail_one_seed"] = {
                label: {
                    part: float((arm[part] - eight["---"][part]).sum())
                    for part in ("joint", "count", "space", "magnitude", "forecast")
                }
                for label in ARMS[region_id]
                for arm in [scored(ForecastSet(region_id, label, "bounded", ATTRIBUTION_SEED))]
            }
        out["tables"][threshold.name] = table
    return out


def every_year_weights(events: Any, theta: dict[str, Any], fit: FitResult) -> FloatArray:
    """The background probability of every event in ``events``, early years included."""
    return background_probabilities(
        events,
        np.ones(len(events), dtype=bool),
        etas_inversion.parameter_dict2array(theta),
        fit.mc - 0.05,
        float(fit.diagnostics["coppersmith_multiplier"]),
    )


def background_maps(args: argparse.Namespace) -> dict[str, Any]:
    """Added after the scores: where each fit's *background map* put the first Gorkha window.

    That window was issued on 2015-04-01, before the mainshock, so its space score rests on the
    long-term map. The adapter builds the map from target events only, and the era repair removes
    the years before T0 from the targets. The second map puts them back, with each event's
    background probability under the same fit. It changes nothing else and is not a forecast.
    """
    region_id = "nepal-himalaya"
    catalog, region = load_inputs(args.catalogs, args.regions, region_id)
    window = next(b["windows"][0] for b in sequence_blocks(catalog, region))
    issue = windows()[window][0]
    t = targets(catalog, region, THRESHOLDS[0])
    cells = t.cell[t.window == window]
    lattice = build_lattice(region)
    out: dict[str, Any] = {"label": LABEL, "issued": issue.isoformat(), "events": int(cells.size)}
    for label in LABELS:
        model = load_model(cell_of(region_id, label), catalog, region, args.baselines, None)
        fit = model.fit_result
        if fit is None:  # pragma: no cover - load_model loaded it
            raise RuntimeError(label)
        history = model.history_for(catalog, issue)
        state = model.issuance_state(model._inside_region(history, region), issue)
        events = state.sources
        every = every_year_weights(events, state.calc.theta, fit)
        found: dict[str, Any] = {}
        for name, lats, lons, weights in (
            (
                "targets_only",
                state.background_lats,
                state.background_lons,
                state.background_weights,
            ),
            (
                "every_year",
                events["latitude"].to_numpy(dtype=np.float64),
                events["longitude"].to_numpy(dtype=np.float64),
                every,
            ),
        ):
            mass = smoothed_background_mass(lattice, lats, lons, weights, model.gaussian_scale)
            found[name] = {
                "events_in_map": len(weights),
                "space_score": float(np.log(mass[cells] / mass.sum()).sum()),
            }
        out[label] = found
    return out


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m rupture.pipelines.repaired_compare")
    parser.add_argument("command", choices=("issue", "score", "background"))
    parser.add_argument("--region", choices=tuple(PUBLISHED_MC), required=True)
    common_arguments(parser)
    args = parser.parse_args()
    if args.command == "issue":
        code = run_pending(pending_windows(args, args.region), args.budget)
        say("windows remain" if code == EXIT_UNFINISHED else "every window is issued")
        sys.exit(code)
    if args.command == "background":
        path = args.out or Path("reports/repaired-baseline/gorkha-window-background.json")
        write_json(path, background_maps(args))
        return
    out = args.out or Path(f"reports/repaired-baseline/exploratory-2015-2021-{args.region}.json")
    write_json(out, compare(args, args.region))


if __name__ == "__main__":
    main()

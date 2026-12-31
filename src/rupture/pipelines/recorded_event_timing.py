"""Time one pass of the recorded-event score. Prints counts and costs, never a score.

Gate S1(f) of docs/FORECASTER_DESIGN.md asks what one pass costs. The figure in ADR-0078 § Cost came
from a script that was not kept; this is its recipe, with the same declared settings::

    rupture catalog fetch-earthquakenpp SCEDC_20
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \\
        python -m rupture.pipelines.recorded_event_timing --dataset SCEDC_20 --method fast

``--gradients`` times the fast pass with every derivative of ADR-0091, and prints none of them.
``--model E2`` (ADR-0092) first makes the background map from one pass of E1 at the same declared
parameters, which a fit does once, and gives that pass's cost apart.
``--method exact``, the default, times the reference; ``fast`` times the path of ADR-0088. Compare
the two on one machine in one sitting: the exact pass has taken 196 s and 515 s on two Apple M4s.

The parameters, the magnitude law and the curve below are declared for timing. None is a fit, so a
score under them would mean nothing and is not computed into the output. Rows come through
:func:`~rupture.pipelines.recorded_event_data.load_before_cut` and stop at 1998-01-01.
"""

from __future__ import annotations

import argparse
import cProfile
import json
import os
import platform
import pstats
import resource
import sys
import time
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import Any

import numpy as np

from rupture.adapters.catalogs.earthquakenpp import DATASETS, LOCAL_DIR
from rupture.domain import HELMSTETTER_2006, Region
from rupture.domain.recorded_events import (
    WORKFLOW_READ_END,
    BinnedMagnitudeLaw,
    CompletenessCurve,
)
from rupture.pipelines.recorded_event_data import (
    FIT_END,
    RecordedRows,
    benchmark_region,
    load_before_cut,
    requires_cut,
    to_rows,
)
from rupture.pipelines.recorded_event_inputs import scoring_inputs
from rupture.scoring.recorded_event.background import SmoothedBackground
from rupture.scoring.recorded_event.gradient import score_with_slopes
from rupture.scoring.recorded_event.kernels import EtasParameters
from rupture.scoring.recorded_event.model import (
    IntensityModel,
    SourceRule,
    plain_etas,
    recorded_event_etas_i,
    strengthened_etas_i,
)
from rupture.scoring.recorded_event.score import EngineOptions, Method, evaluate, training_map

PARAMETERS = EtasParameters(
    log10_mu=-6.9,
    log10_k0=-2.6,
    a=1.8,
    log10_c=-2.5,
    omega=-0.05,
    log10_tau=3.6,
    log10_d=-0.5,
    gamma=1.2,
    rho=0.6,
)
BETA = 2.2
M_TOP = 8.95
FIRST_BIN_FRACTION = 0.5
CURVE = CompletenessCurve(coefficients=HELMSTETTER_2006, sigma=0.0)
MODELS: dict[str, Callable[[EtasParameters], IntensityModel]] = {
    "E0": plain_etas,
    "E1": recorded_event_etas_i,
}
MAP_SHARE, MAP_SIGMA_KM = 0.5, 20.0
"""E2's ``w_b`` and ``sigma``, declared in ADR-0092. ``eta`` stays 1."""
PARTS = ("_pair_pass", "_mass_pass", "source_kernel_mass")
"""The exact pass's functions that hold nearly all of the work, by their names in ``score.py``."""
FAST_PARTS = ("pair_rates", "swept_rates", "swept_masses", "source_kernel_mass")
"""The fast pass's."""
GRADIENT_PARTS = ("pair_sums", "swept_rates", "swept_masses", "_swept_slopes", "kernel_masses")
"""Those of a pass with derivatives."""
MAP_PARTS = {
    "exact": ("_sums_at", "map_masses"),
    "fast": ("_sums_within", "map_masses"),
    "gradients": ("_sums_within",),
}
"""What E2 adds. With derivatives the map's kernel masses are counted in ``kernel_masses``."""


@requires_cut
def time_one_pass(
    rows: RecordedRows,
    region: Region,
    *,
    model: str,
    window: tuple[float, float],
    method: Method = "exact",
    gradients: bool = False,
) -> dict[str, Any]:
    """Processor and wall seconds of one pass over ``window``, split by engine function."""
    if gradients and method != "fast":
        msg = "derivatives are computed by the fast method only"
        raise ValueError(msg)
    law = BinnedMagnitudeLaw.gutenberg_richter(
        beta=BETA,
        m_ref=region.target_min_magnitude,
        delta_m=region.magnitude_bin_width,
        m_top=M_TOP,
        first_bin_fraction=FIRST_BIN_FRACTION,
    )
    parts: tuple[str, ...]
    parts, pair_part = (FAST_PARTS, "pair_rates") if method == "fast" else (PARTS, "_pair_pass")
    if gradients:
        parts, pair_part = GRADIENT_PARTS, "pair_sums"
    given = scoring_inputs(rows, region, law=law, curve=CURVE, window=window)
    how = EngineOptions(method=method)
    e1 = MODELS["E1" if model == "E2" else model](PARAMETERS)
    rows_of, steps, geometry = given.catalogue, given.steps, given.geometry
    made = e1
    extra: dict[str, Any] = {}
    if model == "E2":
        parts = (*parts, *MAP_PARTS["gradients" if gradients else method])
        spent_on_map = time.process_time()
        held = training_map(e1, rows_of, law, steps, geometry, window, options=how)
        made = strengthened_etas_i(
            PARAMETERS, SmoothedBackground(held, MAP_SHARE, MAP_SIGMA_KM), name="E2"
        )
        extra = {
            "map_events": len(held),
            "map_pairs": len(held) * (len(held) - 1) // 2,
            "processor_seconds_to_make_the_map": round(time.process_time() - spent_on_map, 2),
        }
    profile = cProfile.Profile(time.process_time)
    load_before = os.getloadavg()[0]
    wall, processor = time.perf_counter(), time.process_time()
    if gradients:
        with_slopes = partial(score_with_slopes, options=how, in_sample=True)
        table, _ = profile.runcall(
            lambda: with_slopes(made, rows_of, law, steps, geometry, [window])
        )
    else:
        plain = partial(evaluate, detection=given.detection, options=how, in_sample=True)
        table = profile.runcall(lambda: plain(made, rows_of, law, steps, geometry, [window]))
    processor, wall = time.process_time() - processor, time.perf_counter() - wall
    spent = {
        name: cumulative
        for (_, _, name), (_, _, _, cumulative, _) in pstats.Stats(profile).stats.items()  # type: ignore[attr-defined]
        if name in parts
    }
    if set(spent) != set(parts):
        msg = f"the engine no longer calls {sorted(set(parts) - set(spent))}; update the list"
        raise RuntimeError(msg)
    edges = given.steps.edges  # from the first row on; only the pieces inside the window are scored
    in_domain = given.catalogue.in_domain()
    only_in_domain = made.sources is SourceRule.IN_DOMAIN
    source = in_domain if only_in_domain else given.catalogue.recorded_rows()
    days = given.catalogue.days
    target = in_domain & (days >= window[0]) & (days < window[1])
    pairs = int(np.searchsorted(days[source], days[target], side="left").sum())
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return {
        "dataset": rows.dataset,
        "model": model,
        "method": method,
        "gradients": gradients,
        "rows": len(rows),
        "sources": table.n_sources,
        "targets": table.n_targets,
        "pairs": pairs,
        "level_pieces": int(np.sum((edges[1:] > window[0]) & (edges[:-1] < window[1]))),
        "processor_seconds": round(processor, 2),
        "wall_seconds": round(wall, 2),
        "processor_seconds_by_part": {n: round(spent[n], 2) for n in parts},
        "nanoseconds_per_pair": round(1e9 * spent[pair_part] / max(pairs, 1), 2),
        "machine": f"{platform.system()} {platform.machine()}, {os.cpu_count()} cores",
        "load_average": [round(load_before, 1), round(os.getloadavg()[0], 1)],
        "threads_per_library_call": os.environ.get("OMP_NUM_THREADS"),
        "peak_memory_gb": round(peak / (1e9 if sys.platform == "darwin" else 1e6), 3),
        **extra,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="recorded_event_timing", description=__doc__)
    parser.add_argument("--dataset", required=True, choices=("ComCat_25", "SCEDC_20", "SCEDC_25"))
    parser.add_argument("--model", default="E1", choices=(*MODELS, "E2"))
    parser.add_argument("--method", default="exact", choices=("exact", "fast"))
    parser.add_argument("--gradients", action="store_true", help="with derivatives; fast only")
    parser.add_argument(
        "--fold",
        default="training",
        choices=("training", "fit", "score"),
        help="all of training, or its part before or from 1990-01-01 (design section 8.1)",
    )
    parser.add_argument(
        "--benchmark", type=Path, default=LOCAL_DIR, help="where fetch-earthquakenpp put the file"
    )
    parser.add_argument("--out", type=Path, help="write the result here as well")
    options = parser.parse_args(argv)
    spec, region = DATASETS[options.dataset], benchmark_region(options.dataset)
    start = FIT_END if options.fold == "score" else spec.training_start
    end = FIT_END if options.fold == "fit" else WORKFLOW_READ_END
    catalog = load_before_cut(options.dataset, before=end, local_root=options.benchmark)
    rows = to_rows(catalog, region, options.dataset, spec.auxiliary_start)
    window = (rows.day_of(start), rows.day_of(end))
    result = time_one_pass(
        rows,
        region,
        model=options.model,
        window=window,
        method=options.method,
        gradients=options.gradients,
    )
    result["fold"] = options.fold
    result["read_before"] = end.isoformat()
    text = json.dumps(result, indent=1) + "\n"
    if options.out is not None:
        options.out.write_text(text)
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())

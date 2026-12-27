"""Does the pinned ``etas`` commit invert variable completeness as the released version does?

The repository pins a commit of ``etas`` older than its 4.x releases (ADR-0009, ADR-0066). Every
ETAS-I fit here goes through that commit's variable-completeness path, which upstream has since
rewritten. This runs one inversion under whichever ``etas`` is importable, writes what it found,
and compares two such files.

**The fixture.** ADR-0066's fixture is California in 2018-2019 and lies past the calendar cut of
:mod:`rupture.pipelines.recorded_event_data`, so it is not read. Three cases stand in for it:

``comcat-declared``
    ComCat_25 rows of 1988-1989 at Mc 3.0 under the declared southern Californian curve. The
    window holds the 1989 Loma Prieta sequence, as ADR-0066's holds Ridgecrest.
``comcat-stress``
    the same rows under a curve far harsher than any measured one, so that the raised path carries
    more of the fit. A software test and nothing else.
``synthetic``
    a SYNTHETIC catalogue thinned by ADR-0073's declared curve.

**Rule** (design stage S0): no fitted parameter differs by more than 1 % relative, and b by no more
than 0.01. The quantities at the fixed starting parameters are compared too, since two optimisers
can agree at a point where the objectives differ.

Run ``fit`` once per version, with the other version first on ``PYTHONPATH`` in a scratch
directory, never in the project's environment. Then ``compare``.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import UTC, datetime, timedelta
from importlib.metadata import version
from pathlib import Path
from typing import Any

import numpy as np

from rupture.adapters.catalogs.earthquakenpp import LOCAL_DIR
from rupture.adapters.forecasting.etas_mizrahi import ETAS_COMMIT, MizrahiETAS
from rupture.domain import (
    HELMSTETTER_2006,
    Catalog,
    Event,
    EventType,
    MagnitudeRecord,
    MagnitudeType,
    Provenance,
    Region,
    StaiCoefficients,
    TectonicSetting,
)
from rupture.pipelines import synthetic_etas
from rupture.pipelines.recorded_event_data import (
    assert_before_cut,
    benchmark_region,
    load_before_cut,
    requires_cut,
)

CASES = ("comcat-declared", "comcat-stress", "synthetic")
STRESS_CURVE = StaiCoefficients(
    offset=3.5, decay=1.0, citation="stress curve for a software test; measured nowhere"
)
START, END = datetime(1988, 1, 1, tzinfo=UTC), datetime(1990, 1, 1, tzinfo=UTC)
AUXILIARY_YEARS = 0.5
MC = 3.0
RELATIVE_LIMIT = 0.01
B_LIMIT = 0.01
SYNTHETIC_SEED = (20261224, 7)
SYNTHETIC_ORIGIN = datetime(1901, 1, 1, tzinfo=UTC)
SYNTHETIC_DAYS = 2000.0


def _synthetic() -> tuple[Catalog, Region, datetime]:
    events = synthetic_etas.simulate(np.random.default_rng(SYNTHETIC_SEED), SYNTHETIC_DAYS)
    kept, _ = synthetic_etas.record(events)
    seen = events.where(kept)
    provenance = Provenance(
        source="SYNTHETIC",
        source_url=None,
        retrieved_at=datetime(2026, 12, 24, tzinfo=UTC),
        sha256=None,
        licence=None,
        adapter_version="synthetic_etas",
    )
    rows = tuple(
        Event(
            id=f"SYNTHETIC:{i}",
            origin_time=SYNTHETIC_ORIGIN + timedelta(days=float(seen.days[i])),
            latitude=float(seen.latitudes[i]),
            longitude=float(seen.longitudes[i]),
            magnitude=MagnitudeRecord(value=float(seen.magnitudes[i]), type=MagnitudeType.OTHER),
            mw=float(seen.magnitudes[i]),
            mw_conversion="SYNTHETIC",
            event_type=EventType.EARTHQUAKE,
            source_catalog="SYNTHETIC",
            source_event_id=str(i),
            contributing_ids=(f"SYNTHETIC:{i}",),
            provenance=provenance,
        )
        for i in range(seen.days.size)
    )
    catalog = Catalog(
        id="SYNTHETIC",
        events=rows,
        sources=("SYNTHETIC",),
        built_at=provenance.retrieved_at,
        builder_version="synthetic_etas",
    )
    region = Region(
        id="synthetic-square",
        name="SYNTHETIC",
        polygon=((0.0, 1.0), (4.0, 1.0), (4.0, 5.0), (0.0, 5.0)),
        depth_max_km=700.0,
        tectonic_setting=TectonicSetting.OTHER,
        target_min_magnitude=MC,
    )
    return catalog, region, SYNTHETIC_ORIGIN + timedelta(days=SYNTHETIC_DAYS)


@requires_cut
def invert(catalog: Catalog, region: Region, end: datetime, model: MizrahiETAS) -> dict[str, Any]:
    """Quantities at the starting parameters, then the fit through the repository's adapter."""
    from etas import inversion  # noqa: PLC0415  (whichever version is on the path)

    train = model.training_slice(catalog, region, end, MC)
    first = train.min_origin_time()
    if first is None:
        msg = "nothing to fit"
        raise ValueError(msg)
    metadata = model._metadata(  # the adapter's own configuration, not a copy of it
        train,
        region,
        MC,
        auxiliary_start=first,
        timewindow_start=first + timedelta(days=365.25 * model.auxiliary_years),
        timewindow_end=end,
        name="etas-pin-regression",
    )
    metadata["theta_0"] = dict(model.theta_0)
    calc = inversion.ETASParameterCalculation(metadata)
    calc.prepare()
    reference = calc.m_ref - calc.delta_m / 2
    theta = inversion.parameter_dict2array(calc.theta_0)
    pairs, targets, sources, n_hat, _ = calc.expectation_step(theta, reference)
    completeness = np.asarray(calc.catalog["mc_current"], dtype=np.float64)
    fit = model.fit(catalog, region, end, mc=MC)
    return {
        "counts": {
            "training_rows": len(train),
            "rows_at_or_above_mc_current": len(calc.catalog),
            "rows_under_raised_mc": int((completeness > MC + 1e-9).sum()),
            "largest_mc_current": float(completeness.max()),
            "targets": len(targets),
            "pairs": len(pairs),
        },
        "at_starting_parameters": {
            "beta": float(calc.beta),
            "area": float(calc.area),
            "background_events": float(n_hat),
            "sum_of_rates": float(pairs["tot_rates"].groupby(level=1).first().sum()),
            "sum_of_triggered": float(sources["l_hat"].sum()),
            "sum_xi_plus_1": float(pairs["xi_plus_1"].sum()),
            "sum_zeta_plus_1": float(targets["zeta_plus_1"].sum()),
            "objective": float(
                inversion.neg_log_likelihood(theta[2:].astype(float), pairs, sources, reference)
            ),
        },
        "fit": {
            "parameters": {k: float(v) for k, v in fit.parameters.items()},
            "converged": fit.converged,
            "iterations": fit.diagnostics["iterations"],
            "branching_ratio": fit.diagnostics["branching_ratio"],
        },
    }


def run(case: str, benchmark: Path = LOCAL_DIR) -> dict[str, Any]:
    if case == "synthetic":
        catalog, region, end = _synthetic()
        curve, auxiliary = synthetic_etas.SYNTHETIC_STAI, 100.0 / 365.25
    else:
        region, end = benchmark_region("ComCat_25"), END
        catalog = load_before_cut("ComCat_25", before=END, local_root=benchmark)
        catalog = catalog.between(START, END)
        assert_before_cut(catalog, what=case, before=END)
        curve = HELMSTETTER_2006 if case == "comcat-declared" else STRESS_CURVE
        auxiliary = AUXILIARY_YEARS
    model = MizrahiETAS(auxiliary_years=auxiliary, incompleteness=curve)
    return {
        "case": case,
        "etas_version": version("etas"),
        "curve": [curve.offset, curve.decay],
        "mc": MC,
        **invert(catalog, region, end, model),
    }


def _linear(name: str, value: float) -> float:
    return 10.0**value if name.startswith("log10_") else value


def compare(pinned: dict[str, Any], released: dict[str, Any]) -> dict[str, Any]:
    """Relative differences of ``released`` from ``pinned``. ``log10_*`` compared as values."""
    a, b = pinned["fit"]["parameters"], released["fit"]["parameters"]
    differences = {
        k: abs(_linear(k, b[k]) / _linear(k, a[k]) - 1.0) for k in a if _linear(k, a[k]) != 0.0
    }
    x, y = pinned["at_starting_parameters"], released["at_starting_parameters"]
    b_gap = abs(b["beta"] - a["beta"]) / math.log(10.0)
    return {
        "same_counts": pinned["counts"] == released["counts"],
        "largest_relative_difference_at_starting_parameters": max(
            abs(y[k] / x[k] - 1.0) for k in x
        ),
        "relative_difference_of_fitted_parameters": differences,
        "difference_of_b": b_gap,
        "passes": max(differences.values()) <= RELATIVE_LIMIT and b_gap <= B_LIMIT,
    }


def summarise(pinned: Path, released: Path) -> dict[str, Any]:
    out: dict[str, Any] = {
        "what": "Variable-completeness inversion under the pinned etas commit and a release",
        "pinned_commit": ETAS_COMMIT,
        "rule": {"relative": RELATIVE_LIMIT, "b": B_LIMIT},
        "cases": {},
    }
    for case in CASES:
        one = json.loads((pinned / f"{case}.json").read_text(encoding="utf-8"))
        two = json.loads((released / f"{case}.json").read_text(encoding="utf-8"))
        out["cases"][case] = {"pinned": one, "released": two, "comparison": compare(one, two)}
    out["passes"] = all(c["comparison"]["passes"] for c in out["cases"].values())
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n", 1)[0])
    parser.add_argument("stage", choices=("fit", "compare"))
    parser.add_argument("--case", choices=CASES, default="synthetic")
    parser.add_argument("--benchmark", type=Path, default=LOCAL_DIR)
    parser.add_argument("--pinned", type=Path, help="directory of the pinned version's results")
    parser.add_argument("--released", type=Path, help="directory of the release's results")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    payload = (
        run(args.case, args.benchmark)
        if args.stage == "fit"
        else summarise(args.pinned, args.released)
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    sys.stdout.write(f"{args.stage} done\n")


if __name__ == "__main__":
    main()

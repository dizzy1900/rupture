"""A **SYNTHETIC** check of the source weight under a magnitude cap (ADR-0079).

Nothing here is an observation. Catalogues are drawn by
:mod:`rupture.scoring.recorded_event.synthetic` from a declared ETAS process whose magnitudes stop
at a cap, then degraded by a declared detection law.

**What is checked.** A recorded event stands in for the unrecorded ones around it with weight
``w_l = A_0(alpha) / A_l(alpha)``. ADR-0073 used the limit of that weight without a cap,
``exp((beta - alpha) * Delta)``, and had to leave sources with ``Delta > 1`` unjudged because the
inflated sum had infinite variance. With a cap every moment is finite, so both strata are judged.
The statistic is ADR-0073's: 30-day forecasts issued back to back, and the direct aftershocks
expected from the recorded history, weighted, over those expected from every event.

**Arms.** ``declared`` repeats ADR-0073's parameters (``alpha / beta`` = 0.43). ``steep`` (0.85)
is where a simulation without a cap has infinite variance (``alpha >= beta / 2``). ``beyond``
(1.10) is where the uncapped weight does not exist at all. ``k0`` is reset in the last two to keep
the branching ratio of the first, so that the process stays subcritical. ``soft`` repeats
``declared`` with gradual detection and the per-instant weight
``A_0 / sum_k p_k pi_k e^{alpha k dm}``.

**Rule** (:func:`verdict`). A ratio passes if it is within 0.02 of 1 and within 3 standard errors,
and fails if it is outside either. If three standard errors exceed 0.02 the run could miss a bias
of 0.02, so a ratio that is not both further than 0.02 and further than 3 standard errors from 1
is ``unresolved``. The committed evidence was written by an earlier form of the rule that called
such a row unresolved whatever its value; the tests list the three rows this changes.

**Controls**: weight 1, and ADR-0073's uncapped factor applied to a capped process.

Run in chunks: ``python -m rupture.pipelines.synthetic_magnitude_cap run --arm declared --first 0
--count 2000 --work DIR``, then ``summarise --work DIR --out FILE``.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from rupture.domain.recorded_events import BinnedMagnitudeLaw, CompletenessCurve
from rupture.scoring.recorded_event.kernels import (
    EtasParameters,
    branching_ratio,
    kappa,
    omori_mass,
)
from rupture.scoring.recorded_event.model import detection_weight, probit_detection
from rupture.scoring.recorded_event.synthetic import (
    SYNTHETIC_CURVE,
    TRUE_PARAMETERS,
    SyntheticSetup,
    default_setup,
    simulate,
)

FloatArray = npt.NDArray[np.float64]

SEED = 20261227
HORIZON_DAYS = 30.0
JUDGED_SPLIT_BINS = 10
RATIO_TOLERANCE = 0.02
Z_LIMIT = 3.0
SOFT_SIGMA = 0.3
ARMS: dict[str, float] = {"declared": 1.0 / math.log(10.0), "steep": 0.85, "beyond": 1.10}
STRATA = ("up to 1", "beyond 1")
COLUMNS = ("truth", "weighted", "unweighted", "uncapped")


def setup_for(arm: str) -> SyntheticSetup:
    """The declared process of one arm. ``soft`` shares the parameters of ``declared``."""
    base = default_setup("soft", sigma=SOFT_SIGMA) if arm == "soft" else default_setup("hard")
    if arm in ("declared", "soft"):
        return base
    law = base.law
    alpha = ARMS[arm] * _beta(law)
    bent = TRUE_PARAMETERS.replaced(a=alpha + TRUE_PARAMETERS.rho * TRUE_PARAMETERS.gamma)
    target = branching_ratio(TRUE_PARAMETERS, law.pmf, law.delta_m)
    scale = target / branching_ratio(bent, law.pmf, law.delta_m)
    parameters = bent.replaced(log10_k0=bent.log10_k0 + math.log10(scale))
    return SyntheticSetup(
        parameters=parameters,
        law=law,
        curve=base.curve,
        geometry=base.geometry,
        auxiliary_days=base.auxiliary_days,
        end_days=base.end_days,
        thinning="hard",
    )


def _beta(law: BinnedMagnitudeLaw) -> float:
    if law.beta_tail is None:  # pragma: no cover - a Gutenberg-Richter law always has one
        msg = "the synthetic magnitude law has no slope"
        raise ValueError(msg)
    return law.beta_tail


def issued(
    parameters: EtasParameters, setup: SyntheticSetup, days: FloatArray, bins: FloatArray
) -> FloatArray:
    """Direct aftershocks of each source summed over 30-day forecasts issued back to back."""
    n = math.floor((setup.end_days - setup.auxiliary_days) / HORIZON_DAYS) + 1
    passed = np.maximum(np.ceil((days - setup.auxiliary_days) / HORIZON_DAYS), 0.0)
    first = setup.auxiliary_days + passed * HORIZON_DAYS
    last = setup.auxiliary_days + n * HORIZON_DAYS
    counted = passed < n
    out = np.zeros(days.size)
    out[counted] = kappa(parameters, bins[counted], setup.law.delta_m) * omori_mass(
        parameters, first[counted] - days[counted], last - days[counted]
    )
    return out


def replicate(arm: str, index: int) -> list[float]:
    """The four totals in each stratum, for one catalogue."""
    setup = setup_for(arm)
    law, parameters = setup.law, setup.parameters
    catalogue = simulate(np.random.default_rng([SEED, index]), setup)
    alpha = parameters.alpha
    if arm == "soft":
        curve = CompletenessCurve(coefficients=SYNTHETIC_CURVE, sigma=setup.sigma, z=setup.z)
        weight = detection_weight(catalogue.raw_curve, law, alpha, probit_detection(curve))
    else:
        weight = law.source_weight(alpha)[catalogue.level]
    uncapped = np.exp((_beta(law) - alpha) * catalogue.level * law.delta_m)
    total = issued(parameters, setup, catalogue.days, catalogue.bin_index.astype(np.float64))
    kept = catalogue.recorded
    row: list[float] = []
    for stratum in (
        (catalogue.level > 0) & (catalogue.level <= JUDGED_SPLIT_BINS),
        catalogue.level > JUDGED_SPLIT_BINS,
    ):
        seen = stratum & kept
        row += [
            float(total[stratum].sum()),
            float((total * weight)[seen].sum()),
            float(total[seen].sum()),
            float((total * uncapped)[seen].sum()),
        ]
    largest = float(weight[kept].max()) if kept.any() else 1.0
    return [*row, float(len(catalogue)), float(kept.sum()), largest]


def verdict(gap: float, standard_error: float) -> str:
    """``passes``, ``fails`` or ``unresolved`` for a ratio of ``1 + gap``."""
    far, clear = abs(gap) > RATIO_TOLERANCE, abs(gap) > Z_LIMIT * standard_error
    if far and clear:
        return "fails"
    if Z_LIMIT * standard_error > RATIO_TOLERANCE:
        return "unresolved"
    return "fails" if far or clear else "passes"


def ratio(a: FloatArray, b: FloatArray) -> dict[str, float | str]:
    """``mean(a) / mean(b)``, the standard error of the paired difference, and the verdict."""
    difference = a - b
    se = float(difference.std(ddof=1) / math.sqrt(difference.size) / b.mean())
    gap = float(difference.mean() / b.mean())
    centred = np.square(difference - difference.mean())
    return {
        "ratio": 1.0 + gap,
        "standard_error": se,
        "z": gap / se,
        "largest_replicate_share_of_variance": float(centred.max() / centred.sum()),
        "verdict": verdict(gap, se),
    }


def offspring_moments(setup: SyntheticSetup, caps: tuple[float, ...]) -> list[dict[str, float]]:
    """Exact spread of direct-aftershock counts per event as the cap is raised, all else fixed.

    With mean ``n = E[kappa]`` and Poisson counts given magnitude, the number of direct aftershocks
    of a random event has variance ``n + Var(kappa)``, and the whole progeny (the event included)
    of a subcritical process has variance ``(n + Var(kappa)) / (1 - n)^3``.
    """
    law, parameters = setup.law, setup.parameters
    out = []
    for cap in caps:
        capped = BinnedMagnitudeLaw.gutenberg_richter(
            beta=_beta(law), m_ref=law.m_ref, delta_m=law.delta_m, m_top=law.m_ref - 0.05 + cap
        )
        p = capped.probabilities()
        size = kappa(parameters, np.arange(p.size), law.delta_m)
        mean = float(p @ size)
        variance = mean + float(p @ np.square(size)) - mean**2
        weights = capped.source_weight(parameters.alpha)
        out.append(
            {
                "cap_above_reference": cap,
                "branching_ratio": mean,
                "variance_of_direct_count": variance,
                "variance_of_progeny": variance / (1.0 - mean) ** 3 if mean < 1.0 else math.inf,
                "weight_at_1_unit": float(weights[10]),
                "weight_at_2_units": float(weights[20]),
            }
        )
    return out


def run_chunk(arm: str, first: int, count: int, work: Path) -> Path:
    out = work / f"{arm}-{first:06d}-{count}.npy"
    if not out.exists():
        work.mkdir(parents=True, exist_ok=True)
        np.save(out, np.asarray([replicate(arm, first + i) for i in range(count)]))
    return out


def summarise(work: Path) -> dict[str, Any]:
    arms: dict[str, Any] = {}
    for arm in (*ARMS, "soft"):
        files = sorted(work.glob(f"{arm}-*.npy"))
        if not files:
            continue
        table = np.concatenate([np.load(f) for f in files])
        setup = setup_for(arm)
        rows: dict[str, Any] = {}
        for s, stratum in enumerate(STRATA):
            truth = table[:, 4 * s]
            rows[stratum] = {
                name: ratio(table[:, 4 * s + c], truth)
                for c, name in enumerate(COLUMNS)
                if name != "truth" and not (arm == "soft" and name == "uncapped")
            }
        arms[arm] = {
            "parameters": setup.parameters.as_package(),
            "alpha_over_beta": setup.parameters.alpha / _beta(setup.law),
            "branching_ratio_with_cap": branching_ratio(
                setup.parameters, setup.law.pmf, setup.law.delta_m
            ),
            "replicates": int(table.shape[0]),
            "fraction_missed": float(1.0 - table[:, 9].sum() / table[:, 8].sum()),
            "largest_weight": float(table[:, 10].max()),
            "issuance_over_truth_by_units_above_reference": rows,
            "moments_as_the_cap_is_raised": offspring_moments(setup, (3.0, 4.5, 6.0, 7.5)),
        }
    law = default_setup().law
    return {
        "label": "SYNTHETIC: simulated catalogues with declared parameters; no observation enters",
        "seed": SEED,
        "cap_upper_edge": law.m_ref - 0.05 + law.delta_m * len(law.pmf),
        "curve": SYNTHETIC_CURVE.model_dump(mode="json"),
        "soft_sigma": SOFT_SIGMA,
        "rule": {"ratio_tolerance": RATIO_TOLERANCE, "z_limit": Z_LIMIT},
        "arms": arms,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n", 1)[0])
    parser.add_argument("stage", choices=("run", "summarise"))
    parser.add_argument("--arm", choices=(*ARMS, "soft"), default="declared")
    parser.add_argument("--first", type=int, default=0)
    parser.add_argument("--count", type=int, default=1000)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.stage == "run":
        run_chunk(args.arm, args.first, args.count, args.work)
        return
    text = json.dumps(summarise(args.work), indent=1, sort_keys=True) + "\n"
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    sys.stdout.write(text)


if __name__ == "__main__":
    main()

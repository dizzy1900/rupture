"""``era-aligned-v1``: decide the start year, Mc, b and target floor from events before a cutoff.

The rule (ADR-0084). Magnitudes are binned at 0.1 by
:func:`rupture.domain.magnitude_grid.bin_index`; "Mc 4.4" is the bin 4.4 and above.

1. Mc is maximum curvature + 0.2 on the last ten years before the cutoff.
2. Era test at that Mc. Among the events at or above Mc, one in the lowest three bins is *low*.
   For each anniversary of the cutoff ten or more years back, compare the share of low events
   before and after it. Keep the anniversary with the largest likelihood ratio among those where
   low events are rarer before; accept it if the ratio is at least 7.0 and the odds ratio is below
   0.75. Repeat on what follows. T0 is the last accepted split.
3. Mc is re-estimated on ``[T0, cutoff)``, and step 2 repeated until it stops moving.
4. b is Aki-Utsu from the bin edge on ``[T0, cutoff)``. The target floor is the larger of Mc and
   the b-value-stability Mc there, or Mc + 0.3 when there is none.

The first thing :func:`decide` does is drop every event at or after the cutoff, and nothing it
returns depends on ``region.mc``, ``region.target_min_magnitude`` or ``catalog.completeness``,
which were estimated on data to 2026-08-01. The constants were fixed on SYNTHETIC catalogues
before the rule was run on a real one; ADR-0084 says what had been seen by then.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import numpy as np
import numpy.typing as npt
from shapely.geometry import Point

from rupture.adapters.forecasting.grid import region_polygon
from rupture.domain import Catalog, Event, Region
from rupture.domain.baseline_recipe import (
    BaselineRecipe,
    EraSplit,
    RecipeRound,
    RecipeSwitches,
    RuleConstants,
)
from rupture.domain.common import sha256_hex
from rupture.domain.magnitude_grid import IntArray, bin_centre, bin_index, bin_lower_edge

RULE = RuleConstants()
FULL_REPAIR = RecipeSwitches(era=True, vintage=True, aligned=True)
AS_PUBLISHED = RecipeSwitches(era=False, vintage=False, aligned=False)
_LOG10_E = math.log10(math.e)
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)

Times = npt.NDArray[np.float64]


class RecipeRefusedError(ValueError):
    """The rule does not give an answer on this catalogue, and says why."""


# ------------------------------------------------------------------ estimators on bin indices
def _fullest(bins: IntArray) -> tuple[int, int, int | None]:
    """Fullest bin (lowest on a tie), lowest populated bin, and the lead over the runner-up."""
    lowest = int(bins.min())
    counts = np.bincount(bins - lowest)
    top = np.sort(counts)[::-1]
    margin = int(top[0] - top[1]) if top.size > 1 else None
    return lowest + int(np.argmax(counts)), lowest, margin


def maximum_curvature_bin(bins: IntArray) -> int:
    return _fullest(bins)[0] + round(RULE.maxc_correction / RULE.bin_width)


def aki_utsu(bins: IntArray, cut: int) -> tuple[float, float, int] | None:
    """b from the lower edge of bin ``cut``, its Shi-Bolt error and the number of events."""
    m = bins[bins >= cut].astype(np.float64) * RULE.bin_width
    n = int(m.size)
    if n < 2:
        return None
    mean = float(m.mean())
    excess = mean - (cut * RULE.bin_width - RULE.bin_width / 2)
    if excess <= 0:
        return None
    b = _LOG10_E / excess
    return b, 2.3 * b * b * math.sqrt(float(((m - mean) ** 2).sum()) / (n * (n - 1))), n


def stability_bin(bins: IntArray) -> int | None:
    """b-value-stability Mc (Cao & Gao 2002), as ``pipelines.completeness`` computes it."""
    if bins.size < RULE.min_events_b:
        return None
    cuts = range(int(bins.min()), int(bins.max()) + 1)
    fits = {}
    for cut in cuts:
        fit = aki_utsu(bins, cut)
        if fit is not None and fit[2] >= RULE.min_events_b:
            fits[cut] = fit
    for cut in cuts:
        window = [cut + i for i in range(RULE.stability_bins)]
        if all(c in fits for c in window):
            b, sigma, _ = fits[cut]
            if abs(float(np.mean([fits[c][0] for c in window])) - b) <= sigma:
                return cut
    return None


# ------------------------------------------------------------------ the era test
@dataclass(frozen=True, slots=True)
class Split:
    start: float
    likelihood_ratio: float
    odds_ratio: float
    n_before: int
    n_before_low: int
    n_after: int
    n_after_low: int


def _binomial_log_likelihood(low: int, n: int) -> float:
    if n == 0 or low in (0, n):
        return 0.0
    p = low / n
    return low * math.log(p) + (n - low) * math.log(1 - p)


def best_split(
    times: Times,
    bins: IntArray,
    cut: int,
    years_back: Callable[[int], float],
    start: float | None = None,
    *,
    low_bins: int | None = None,
    first_year: int | None = None,
    last_year: int | None = None,
    counted: npt.NDArray[np.bool_] | None = None,
) -> Split | None:
    """The best supported start of a more complete era, or None when there is no candidate.

    The keywords belong to later versions of the rule (ADR-0090); left out, this is version 1's.
    """
    use = bins >= cut
    if counted is not None:
        use = use & counted
    if start is not None:
        use = use & (times >= start)
    t, low = times[use], bins[use] < cut + (RULE.low_bins if low_bins is None else low_bins)
    if t.size == 0:
        return None
    order = np.argsort(t, kind="stable")
    t = t[order]
    cumulative = np.concatenate(([0], np.cumsum(low[order])))
    n, total = int(t.size), int(cumulative[-1])
    best: Split | None = None
    k = RULE.reference_years if first_year is None else first_year
    while (last_year is None or k <= last_year) and (tau := years_back(k)) > t[0]:
        k += 1
        n1 = int(np.searchsorted(t, tau, side="left"))
        l1 = int(cumulative[n1])
        n2, l2 = n - n1, total - l1
        if n1 < RULE.min_before or n2 < RULE.min_after:
            continue
        odds = ((l1 + 0.5) / (n1 - l1 + 0.5)) / ((l2 + 0.5) / (n2 - l2 + 0.5))
        if odds >= 1.0:
            continue
        ratio = 2.0 * (
            _binomial_log_likelihood(l1, n1)
            + _binomial_log_likelihood(l2, n2)
            - _binomial_log_likelihood(total, n)
        )
        if best is None or ratio > best.likelihood_ratio:
            best = Split(tau, ratio, odds, n1, l1, n2, l2)
    return best


def accepted(split: Split | None) -> bool:
    return (
        split is not None
        and split.likelihood_ratio >= RULE.likelihood_ratio_limit
        and split.odds_ratio < RULE.odds_ratio_limit
    )


def era_start(
    times: Times, bins: IntArray, cut: int, years_back: Callable[[int], float]
) -> tuple[float | None, tuple[Split, ...]]:
    start: float | None = None
    splits: list[Split] = []
    while True:
        split = best_split(times, bins, cut, years_back, start)
        if split is None or not accepted(split):
            return start, tuple(splits)
        splits.append(split)
        start = split.start


EraTest = Callable[
    [Times, IntArray, int, Callable[[int], float]], tuple[float | None, tuple[Split, ...]]
]


# ------------------------------------------------------------------ the rule on arrays
@dataclass(frozen=True, slots=True)
class Decision:
    """The rule's answer in bin indices and in whatever unit ``times`` came in."""

    cut: int
    start: float | None
    splits: tuple[Split, ...]
    rounds: tuple[tuple[int, float | None], ...]
    b: tuple[float, float, int] | None
    target: int
    target_source: str
    fullest: int
    fullest_margin: int | None
    low_band_ratio: float | None
    n_in_era: int
    n_before_era: int


def _in_era(times: Times, start: float | None) -> npt.NDArray[np.bool_]:
    return np.ones(times.size, dtype=bool) if start is None else times >= start


def _refuse_query_floor(bins: IntArray, where: str) -> None:
    fullest, lowest, _ = _fullest(bins)
    if fullest == lowest:
        msg = (
            f"the fullest magnitude bin {where} is the lowest one present "
            f"({bin_centre(lowest, RULE.bin_width)}): that is a query floor, not a completeness "
            "magnitude. Rebuild the catalogue with a lower floor."
        )
        raise RecipeRefusedError(msg)


def _fixed_point(
    times: Times,
    bins: IntArray,
    cut: int,
    years_back: Callable[[int], float],
    era_test: EraTest,
) -> tuple[int, list[tuple[int, float | None]]]:
    """Alternate the era test and Mc until Mc is the one its own era gives."""
    rounds: list[tuple[int, float | None]] = []
    for _ in range(RULE.max_rounds):
        start, _splits = era_test(times, bins, cut, years_back)
        again = maximum_curvature_bin(bins[_in_era(times, start)])
        rounds.append((cut, start))
        if again == cut:
            break
        if any(again == seen for seen, _ in rounds):  # a cycle: the highest Mc in it
            cut = max(again, *(seen for seen, _ in rounds))
            break
        cut = again
    return cut, rounds


def decide_arrays(
    times: Times,
    magnitudes: npt.ArrayLike,
    years_back: Callable[[int], float],
    *,
    era: bool = True,
    fixed_cut: int | None = None,
    shift_bins: int = 0,
    refuse_query_floor: bool = True,
    era_test: EraTest = era_start,
) -> Decision:
    """The rule on events that are *already* all before the cutoff.

    ``years_back(k)`` is the instant ``k`` years before the cutoff, in the unit of ``times``.
    ``fixed_cut`` replaces the rule's Mc by a given bin (the vintage repair switched off).
    ``shift_bins`` raises the decided Mc and runs the era test again there.
    ``era_test`` is version 1's unless a later version passes its own.
    """
    bins = bin_index(magnitudes, RULE.bin_width)
    rounds: list[tuple[int, float | None]] = []
    recent = times >= years_back(RULE.reference_years)
    if (era or fixed_cut is None) and int(recent.sum()) < RULE.min_after:
        msg = (
            f"only {int(recent.sum())} events in the {RULE.reference_years} years before the "
            f"cutoff; the rule needs {RULE.min_after}"
        )
        raise RecipeRefusedError(msg)

    if fixed_cut is not None:
        cut = fixed_cut
    elif not era:
        if refuse_query_floor:
            _refuse_query_floor(bins, "in all years")
        cut = maximum_curvature_bin(bins)
    else:
        if refuse_query_floor:
            _refuse_query_floor(bins[recent], "in the last ten years")
        cut, rounds = _fixed_point(
            times, bins, maximum_curvature_bin(bins[recent]), years_back, era_test
        )

    cut += shift_bins
    start, splits = era_test(times, bins, cut, years_back) if era else (None, ())
    inside = _in_era(times, start)
    kept = bins[inside]
    if refuse_query_floor and fixed_cut is None:
        _refuse_query_floor(kept, "in the chosen era")
    fullest, _, margin = _fullest(kept)
    stable = stability_bin(kept)
    if stable is None:
        target, source = (
            cut + round(RULE.target_fallback / RULE.bin_width),
            "mc + 0.3 (no plateau)",
        )
    else:
        target, source = max(cut, stable), "larger of mc and b-value stability"

    above = aki_utsu(kept, cut + RULE.low_bins)
    n_high = int((kept >= cut + RULE.low_bins).sum())
    n_low = int((kept >= cut).sum()) - n_high
    ratio = None
    if above is not None and n_high > 0:
        expected = 10 ** (RULE.low_bins * RULE.bin_width * above[0]) - 1
        ratio = (n_low / n_high) / expected
    return Decision(
        cut=cut,
        start=start,
        splits=splits,
        rounds=tuple(rounds),
        b=aki_utsu(kept, cut),
        target=target,
        target_source=source,
        fullest=fullest,
        fullest_margin=margin,
        low_band_ratio=ratio,
        n_in_era=int((kept >= cut).sum()),
        n_before_era=int((bins[~inside] >= cut).sum()),
    )


# ------------------------------------------------------------------ the rule on a catalogue
def _years_before(cutoff: datetime, k: int) -> datetime:
    year = cutoff.year - k
    try:
        return cutoff.replace(year=year)
    except ValueError:  # 29 February
        return cutoff.replace(year=year, day=28)


def _microseconds(instant: datetime) -> float:
    delta = instant - _EPOCH
    # whole microseconds since 1970 stay exact in float64 until the year 2255
    return float((delta.days * 86_400 + delta.seconds) * 1_000_000 + delta.microseconds)


def _instant(microseconds: float) -> datetime:
    seconds, rest = divmod(round(microseconds), 1_000_000)
    return datetime.fromtimestamp(seconds, tz=UTC).replace(microsecond=int(rest))


def rule_inputs(catalog: Catalog, region: Region, cutoff: datetime) -> tuple[Event, ...]:
    """The events the rule may read: earthquakes with Mw, in the region, strictly before cutoff."""
    polygon = region_polygon(region)
    return tuple(
        sorted(
            (
                e
                for e in catalog.earthquakes().before(cutoff).events
                if e.mw is not None
                and polygon.covers(Point(e.longitude, e.latitude))
                and (e.depth_km is None or region.depth_min_km <= e.depth_km <= region.depth_max_km)
            ),
            key=lambda e: (e.origin_time, e.id),
        )
    )


def decide(
    catalog: Catalog,
    region: Region,
    cutoff: datetime,
    *,
    switches: RecipeSwitches = FULL_REPAIR,
    published_mc: float | None = None,
    mc_shift: float = 0.0,
    m_max: float | None = None,
) -> BaselineRecipe:
    """Apply the rule at ``cutoff``. ``published_mc`` is required when ``vintage`` is off."""
    return BaselineRecipe(
        **decided_fields(
            catalog,
            region,
            cutoff,
            switches=switches,
            published_mc=published_mc,
            mc_shift=mc_shift,
            m_max=m_max,
        )
    )


def decided_fields(
    catalog: Catalog,
    region: Region,
    cutoff: datetime,
    *,
    switches: RecipeSwitches,
    published_mc: float | None,
    mc_shift: float,
    m_max: float | None,
    era_test: EraTest = era_start,
) -> dict[str, Any]:
    """Everything a recipe states except its name, which is the caller's."""
    if abs(region.magnitude_bin_width - RULE.bin_width) > 1e-9:
        msg = f"the rule is defined on {RULE.bin_width} bins, not {region.magnitude_bin_width}"
        raise RecipeRefusedError(msg)
    if not switches.vintage and published_mc is None:
        msg = "vintage=False needs published_mc: the Mc the unrepaired recipe used"
        raise ValueError(msg)
    events = rule_inputs(catalog, region, cutoff)
    if not events:
        msg = f"no earthquake with Mw in {region.id} before {cutoff.isoformat()}"
        raise RecipeRefusedError(msg)
    times = np.asarray([_microseconds(e.origin_time) for e in events], dtype=np.float64)
    magnitudes = [e.mw for e in events if e.mw is not None]
    fixed = None if switches.vintage else int(bin_index(published_mc or 0.0, RULE.bin_width))
    d = decide_arrays(
        times,
        magnitudes,
        lambda k: _microseconds(_years_before(cutoff, k)),
        era=switches.era,
        fixed_cut=fixed,
        shift_bins=round(mc_shift / RULE.bin_width),
        era_test=era_test,
    )
    mc, law_edge = bin_centre(d.cut), bin_lower_edge(d.cut)
    digest = sha256_hex(
        "\n".join(
            f"{e.id}|{e.origin_time.isoformat()}|{e.mw!r}|{e.latitude!r}|{e.longitude!r}"
            for e in events
        )
    )
    return dict(
        region_id=region.id,
        design_cutoff=cutoff,
        switches=switches,
        constants=RULE,
        mc=mc,
        mc_shift=mc_shift,
        mc_source=(
            "maximum curvature + 0.2 on events before the design cutoff"
            if switches.vintage
            else "published value, estimated on data after the design cutoff"
        ),
        cut_edge=law_edge if switches.aligned else mc,
        law_edge=law_edge,
        era_start=None if d.start is None else _instant(d.start),
        b_value=None if d.b is None else d.b[0],
        b_uncertainty=None if d.b is None else d.b[1],
        target_floor=bin_centre(d.target),
        target_source=d.target_source,
        m_max=m_max,
        splits=tuple(
            EraSplit(
                start=_instant(s.start),
                likelihood_ratio=s.likelihood_ratio,
                odds_ratio=s.odds_ratio,
                n_before=s.n_before,
                n_before_low=s.n_before_low,
                n_after=s.n_after,
                n_after_low=s.n_after_low,
            )
            for s in d.splits
        ),
        rounds=tuple(
            RecipeRound(mc=bin_centre(c), era_start=None if s is None else _instant(s))
            for c, s in d.rounds
        ),
        input_event_digest=digest,
        input_n_events=len(events),
        input_min_origin_time=events[0].origin_time,
        input_max_origin_time=events[-1].origin_time,
        n_in_era_at_mc=d.n_in_era,
        n_before_era_at_mc=d.n_before_era,
        fullest_bin=bin_centre(d.fullest),
        fullest_bin_margin=d.fullest_margin,
        low_band_ratio=d.low_band_ratio,
    )

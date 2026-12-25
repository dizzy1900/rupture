"""Two checks the completeness field can fail. ADR-0074 reports what they returned.

**1. Known answer.** :func:`synthetic_step_catalog` draws a SYNTHETIC catalogue whose true Mc jumps
across a meridian; :func:`step_recovery` reports bias and interval coverage, separately for cells
whose neighbourhood stays on one side of the jump and for those astride it on either side.

**2. Held out in time.** Does a field estimated on an earlier window describe a *later* one better
than one number for the whole region does? Two readings, both on cells the earlier field resolved:

* :func:`heldout_magnitude_score`, the primary one. A completeness threshold is a statement about
  which magnitudes get recorded, so it is scored on recorded magnitudes. Given that an event was
  recorded at a place with threshold Mc, its magnitude m has probability proportional to
  ``10**(-b m) * Phi((m - (Mc - d)) / s)`` over the bins the catalogue fully samples: a
  Gutenberg-Richter law thinned by a normal-ogive detection function. ``b``, ``d`` and ``s`` are
  fitted by maximum likelihood **on the earlier window only**, separately for the field and for the
  scalar. With Mc constant, ``Mc - d`` is a free number, so the scalar is not held to whatever
  maximum curvature returned: it is the best single threshold the earlier window supports. The
  score is the mean difference in log probability per later event, with an interval that resamples
  blocks of time. The later magnitudes are read once, to be scored.
* :func:`heldout_cell_error`: the mean absolute difference between the earlier value and the later
  window's own estimate for the cell. Easier to read and weaker, because the later estimate is
  noisy and neighbouring cells share events.

Two controls accompany the primary score. The *later* window's own field is what the comparison
could show if thresholds were known in advance; if even that does not beat the scalar, the test has
no power and a null result says nothing. The earlier field with its values shuffled among the
resolved cells has the right distribution of thresholds in the wrong places, and should lose.

None of this scores a forecast.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import minimize
from scipy.special import log_ndtr

from rupture.domain import (
    Catalog,
    Event,
    EventType,
    MagnitudeRecord,
    MagnitudeType,
    Provenance,
)
from rupture.domain.completeness_field import CompletenessField
from rupture.domain.completeness_xt import CompletenessXT
from rupture.pipelines.completeness import bin_magnitudes

FloatArray = NDArray[np.float64]
Origin = tuple[float, float]
"""``(lon, lat)`` of a cell's south-west corner, which identifies it within its field."""
MAX_MAGNITUDE = 9.0
SYNTHETIC_START = datetime(2000, 1, 1, tzinfo=UTC)


# ---------------------------------------------------------------------- 1. known answer
@dataclass(frozen=True, slots=True)
class StepTruth:
    """The SYNTHETIC catalogue's truth: Mc west and east of ``boundary_lon``."""

    boundary_lon: float
    mc_west: float
    mc_east: float

    def mc(self, lon: float) -> float:
        return self.mc_west if lon < self.boundary_lon else self.mc_east


def synthetic_step_catalog(
    truth: StepTruth,
    *,
    bbox: tuple[float, float, float, float],
    n_west: int,
    n_east: int,
    detection_sigma: float,
    seed: int,
    b: float = 1.0,
    days: float = 365.0,
) -> Catalog:
    """A SYNTHETIC catalogue, uniform in space and time, thinned at a stepped threshold.

    ``detection_sigma = 0`` loses everything below Mc and nothing above. Otherwise detection is a
    normal ogive that reaches 97.7 % (two sigma) at Mc, so "true Mc" means the magnitude at which
    2.3 % of events are still missed. ``n_west`` and ``n_east`` count *recorded* events.
    """
    rng = np.random.default_rng(seed)
    west, south, east, north = bbox
    provenance = Provenance(
        source="SYNTHETIC",
        retrieved_at=SYNTHETIC_START,
        adapter_version="rupture.pipelines.completeness_validation",
        notes="simulated magnitudes; not observations of any earthquake",
    )
    rows: list[tuple[float, float, float, float]] = []
    for lo, hi, mc, n in (
        (west, truth.boundary_lon, truth.mc_west, n_west),
        (truth.boundary_lon, east, truth.mc_east, n_east),
    ):
        mags = recorded_magnitudes(rng, n, mc=mc, sigma=detection_sigma, b=b)
        for m in mags:
            rows.append((rng.uniform(0, days), rng.uniform(lo, hi), rng.uniform(south, north), m))
    rows.sort()
    events = tuple(
        Event(
            id=f"synthetic:{k}",
            origin_time=SYNTHETIC_START + timedelta(days=t),
            latitude=lat,
            longitude=lon,
            depth_km=10.0,
            magnitude=MagnitudeRecord(value=m, type=MagnitudeType.MW, agency="SYNTHETIC"),
            mw=m,
            mw_conversion="identity:synthetic",
            event_type=EventType.EARTHQUAKE,
            source_catalog="SYNTHETIC",
            source_event_id=str(k),
            provenance=provenance,
        )
        for k, (t, lon, lat, m) in enumerate(rows)
    )
    return Catalog(
        id=f"SYNTHETIC-mc-step-seed{seed}",
        events=events,
        sources=("SYNTHETIC",),
        built_at=SYNTHETIC_START,
        builder_version="rupture.pipelines.completeness_validation",
        notes="SYNTHETIC: Gutenberg-Richter magnitudes thinned at a known spatial Mc step",
    )


def recorded_magnitudes(
    rng: np.random.Generator, n: int, *, mc: float, sigma: float, b: float
) -> FloatArray:
    """``n`` recorded magnitudes on the 0.1 grid from GR thinned by the detection function."""
    # 5 sigma below the 50 % point nothing is recorded, so starting there truncates nothing real
    start = mc - 0.05 if sigma == 0.0 else mc - 7.0 * sigma
    out: list[FloatArray] = []
    have = 0
    while have < n:
        m = start + rng.exponential(1.0 / (b * math.log(10.0)), size=20 * n)
        if sigma > 0.0:
            m = m[rng.random(m.size) < np.exp(log_ndtr((m - (mc - 2.0 * sigma)) / sigma))]
        out.append(m)
        have += m.size
    return np.round(bin_magnitudes(np.concatenate(out)[:n]), 1)


@dataclass(frozen=True, slots=True)
class Recovery:
    """Bias (estimate minus truth) and interval coverage over a set of cells."""

    n_cells: int
    n_known: int
    mean_error: float | None
    mean_abs_error: float | None
    coverage: float | None
    high_below_truth: float | None
    """Share of known cells whose upper bound is still below the true Mc: the unsafe direction."""


def step_recovery(field: CompletenessField, truth: StepTruth) -> dict[str, Recovery]:
    """Recovery by where the cell and its neighbourhood sit relative to the step.

    ``one_side``: the neighbourhood does not reach the step. ``astride_low_mc`` and
    ``astride_high_mc``: it does, and the cell centre is on the better or the worse monitored side.
    Pooling those two hides a one-sided error, since the better monitored side supplies most events.
    """
    groups: dict[str, list[tuple[float | None, float | None, float | None, float]]] = {
        "one_side": [],
        "astride_low_mc": [],
        "astride_high_mc": [],
    }
    for c in field.cells:
        lon = c.lon + field.cell_size_deg / 2
        lat = c.lat + field.cell_size_deg / 2
        km = abs(lon - truth.boundary_lon) * 111.195 * math.cos(math.radians(lat))
        here = truth.mc(lon)
        if km > (c.neighbourhood_radius_km or 0.0):
            side = "one_side"
        elif here <= min(truth.mc_west, truth.mc_east):
            side = "astride_low_mc"
        else:
            side = "astride_high_mc"
        groups[side].append((c.mc, c.mc_low, c.mc_high, here))
    return {k: _recovery(v) for k, v in groups.items()}


def _recovery(rows: Sequence[tuple[float | None, float | None, float | None, float]]) -> Recovery:
    known = [(m, lo, hi, t) for m, lo, hi, t in rows if m is not None]
    if not known:
        return Recovery(len(rows), 0, None, None, None, None)
    err = np.array([m - t for m, _, _, t in known])
    covered = [
        lo is not None and hi is not None and lo - 1e-9 <= t <= hi + 1e-9 for _, lo, hi, t in known
    ]
    return Recovery(
        n_cells=len(rows),
        n_known=len(known),
        mean_error=float(err.mean()),
        mean_abs_error=float(np.abs(err).mean()),
        coverage=float(np.mean(covered)),
        high_below_truth=float(
            np.mean([hi is not None and hi < t - 1e-9 for _, _, hi, t in known])
        ),
    )


# ---------------------------------------------------------------------- 2. held out in time
@dataclass(frozen=True, slots=True)
class MagnitudeModel:
    """GR thinned by detection: ``offset`` is Mc minus the magnitude recorded half the time."""

    b: float
    offset: float
    sigma: float
    lowest_bin: float
    delta_m: float = 0.1
    at_bound: tuple[str, ...] = ()
    """Parameters the fit left on an optimiser bound. Not empty: not a maximum-likelihood fit."""

    def log_prob(self, mags: FloatArray, mc: FloatArray) -> FloatArray:
        """Log probability of each recorded, binned magnitude given the local threshold."""
        bins = self._bins()

        def unnormalised(m: FloatArray, at: FloatArray) -> FloatArray:
            detect = log_ndtr((m - (at - self.offset)) / self.sigma)
            return np.asarray(-self.b * math.log(10.0) * (m - self.lowest_bin) + detect)

        # thresholds repeat (a grid of 0.1 steps), so each normalising sum is computed once
        levels, where = np.unique(mc, return_inverse=True)
        table = unnormalised(bins[None, :], levels[:, None])
        peak = table.max(axis=1)
        norm = peak + np.log(np.exp(table - peak[:, None]).sum(axis=1))
        return np.asarray(unnormalised(mags, mc) - norm[where], dtype=np.float64)

    def fraction_below(self, mc: FloatArray) -> FloatArray:
        """The share of *recorded* events expected in bins below each threshold, were it correct.

        This is not small: detection is gradual and small earthquakes are many. It was over half in
        each case tried in ADR-0074. A count of recorded events below a threshold is evidence
        against that threshold only where it exceeds this.
        """
        bins = self._bins()
        levels, where = np.unique(mc, return_inverse=True)
        logp = self.log_prob(np.tile(bins, levels.size), np.repeat(levels, bins.size))
        below = bins[None, :] < levels[:, None] - self.delta_m / 2
        share = (np.exp(logp).reshape(levels.size, bins.size) * below).sum(axis=1)
        return np.asarray(share[where], dtype=np.float64)

    def _bins(self) -> FloatArray:
        return np.arange(self.lowest_bin, MAX_MAGNITUDE + self.delta_m / 2, self.delta_m)


# Search box for (log b, offset, log sigma).
FIT_LOWER = (-2.0, -3.0, -4.0)
FIT_UPPER = (1.5, 3.0, 1.0)


def fit_magnitude_model(mags: FloatArray, mc: FloatArray, *, lowest_bin: float) -> MagnitudeModel:
    """Maximum likelihood for ``(b, offset, sigma)`` with each event's threshold given.

    The search is inside a box. A parameter that ends on its edge is named in ``at_bound``: the
    likelihood was still rising there, and the result is an artefact of the box.
    """

    def model(p: FloatArray) -> MagnitudeModel:
        return MagnitudeModel(math.exp(p[0]), float(p[1]), math.exp(p[2]), lowest_bin)

    def loss(p: FloatArray) -> float:
        if not all(lo < x < hi for lo, x, hi in zip(FIT_LOWER, p, FIT_UPPER, strict=True)):
            return 1e12
        return -float(model(p).log_prob(mags, mc).sum())

    fits = [
        minimize(
            loss,
            np.array([0.0, d0, math.log(s0)]),
            method="Nelder-Mead",
            options={"xatol": 1e-4, "fatol": 1e-4, "maxiter": 2000},
        )
        for d0 in (0.2, 0.6)
        for s0 in (0.1, 0.3)
    ]
    best = min(fits, key=lambda r: float(r.fun))
    if not math.isfinite(best.fun) or best.fun >= 1e12:
        msg = "the magnitude model did not fit"
        raise RuntimeError(msg)
    at_bound = tuple(
        name
        for name, lo, x, hi in zip(
            ("b", "offset", "sigma"), FIT_LOWER, best.x, FIT_UPPER, strict=True
        )
        if min(x - lo, hi - x) < 1e-2
    )
    return replace(model(best.x), at_bound=at_bound)


@dataclass(frozen=True, slots=True)
class PairedScore:
    """Mean difference in log probability per event (nats), with a block-bootstrap interval."""

    n_events: int
    n_blocks: int
    mean: float
    low: float
    high: float


@dataclass(frozen=True, slots=True)
class HeldoutScore:
    """The primary reading. Every score is *candidate minus scalar* except ``xt_minus_field``."""

    n_later: int
    n_later_in_known_cells: int
    scalar_model: MagnitudeModel
    field_model: MagnitudeModel
    field_minus_scalar: PairedScore
    later_field_minus_scalar: PairedScore | None
    shuffled_minus_scalar: PairedScore
    xt_minus_field: PairedScore | None


def heldout_magnitude_score(
    catalog: Catalog,
    field: CompletenessField,
    *,
    scalar_mc: float,
    later_end: datetime,
    lowest_bin: float,
    block_days: float,
    later_field: CompletenessField | None = None,
    composed: CompletenessXT | None = None,
    n_bootstrap: int = 2000,
    seed: int = 0,
) -> HeldoutScore:
    """Score ``field`` on ``[field.window_end, later_end)`` against the best single threshold.

    ``composed``, when given, must be built on ``field``. It is scored against the plain field on
    the same events with the field's own fitted parameters: it asks whether raising the threshold
    after large events helps.
    ``shuffled_minus_scalar`` averages 20 permutations per event before the interval is taken.
    """
    if composed is not None and composed.field != field:
        msg = "composed was built on another field; pass compose_completeness(field, ...)"
        raise ValueError(msg)
    rng = np.random.default_rng(seed)
    early = _usable(catalog.between(field.window_start, field.window_end), lowest_bin)
    late = _usable(catalog.between(field.window_end, later_end), lowest_bin)

    def known(events: Sequence[Event]) -> tuple[list[Event], list[Origin], FloatArray]:
        """The events in resolved cells, with the origin and the Mc of the cell each fell in."""
        hit = [(e, field.cell_at(e.longitude, e.latitude)) for e in events]
        kept = [(e, (c.lon, c.lat), c.mc) for e, c in hit if c is not None and c.mc is not None]
        return (
            [e for e, _, _ in kept],
            [at for _, at, _ in kept],
            np.array([mc for _, _, mc in kept], dtype=np.float64),
        )

    early_events, _, early_mc = known(early)
    late_events, late_origins, late_mc = known(late)
    early_mags, late_mags = _binned(early_events), _binned(late_events)
    if early_mags.size < 50 or late_mags.size < 20:
        msg = (
            f"too few events in resolved cells to compare: {early_mags.size} earlier (need 50), "
            f"{late_mags.size} later (need 20)"
        )
        raise ValueError(msg)
    flat = np.full_like
    scalar_model = fit_magnitude_model(
        early_mags, flat(early_mags, scalar_mc), lowest_bin=lowest_bin
    )
    field_model = fit_magnitude_model(early_mags, early_mc, lowest_bin=lowest_bin)
    base = scalar_model.log_prob(late_mags, flat(late_mags, scalar_mc))
    with_field = field_model.log_prob(late_mags, late_mc)
    blocks = np.array(
        [
            math.floor((e.origin_time - field.window_end).total_seconds() / 86400.0 / block_days)
            for e in late_events
        ]
    )

    def paired(diff: FloatArray, at: NDArray[np.int64] = blocks) -> PairedScore:
        return block_bootstrap(diff, at, n_bootstrap, rng)

    values = _known_mc(field)
    order = sorted(values)
    pool = np.array([values[k] for k in order])
    shuffled = np.zeros_like(base)
    for _ in range(20):
        moved = dict(zip(order, rng.permutation(pool), strict=True))
        moved_mc = np.array([moved[at] for at in late_origins])
        shuffled += field_model.log_prob(late_mags, moved_mc) / 20.0

    oracle: PairedScore | None = None
    if later_field is not None:
        cells = [later_field.cell_at(e.longitude, e.latitude) for e in late_events]
        at = [None if c is None else c.mc for c in cells]
        have = np.array([v is not None for v in at])
        if have.sum() >= 20:
            mc = np.array([v for v in at if v is not None], dtype=np.float64)
            oracle = paired(field_model.log_prob(late_mags[have], mc) - base[have], blocks[have])
    xt: PairedScore | None = None
    if composed is not None:
        # never None: every late event is in a cell whose background is known
        raised = [composed.at(e.longitude, e.latitude, e.origin_time).mc for e in late_events]
        mc_xt = np.array(raised, dtype=np.float64)
        xt = paired(field_model.log_prob(late_mags, np.round(mc_xt, 2)) - with_field)
    return HeldoutScore(
        n_later=len(late),
        n_later_in_known_cells=len(late_events),
        scalar_model=scalar_model,
        field_model=field_model,
        field_minus_scalar=paired(with_field - base),
        later_field_minus_scalar=oracle,
        shuffled_minus_scalar=paired(shuffled - base),
        xt_minus_field=xt,
    )


@dataclass(frozen=True, slots=True)
class CellError:
    """Mean absolute error against the later window's own cell estimates.

    ``scalar`` is the pooled regional estimate, which the densest cells dominate. This error weighs
    every cell alike, so the constant to beat is ``earlier_cell_median``, the median of the earlier
    field's own values; ``scalar_cell_median`` is its error.
    """

    n_cells: int
    field: float
    scalar: float
    earlier_cell_median: float
    scalar_cell_median: float


def heldout_cell_error(
    earlier: CompletenessField, later: CompletenessField, *, scalar_mc: float
) -> CellError | None:
    """The secondary reading, on cells known in both windows; None when there are none."""
    a, b = _known_mc(earlier), _known_mc(later)
    shared = sorted(set(a) & set(b))
    if not shared:
        return None
    median = float(np.median(list(a.values())))
    return CellError(
        n_cells=len(shared),
        field=float(np.mean([abs(a[k] - b[k]) for k in shared])),
        scalar=float(np.mean([abs(scalar_mc - b[k]) for k in shared])),
        earlier_cell_median=median,
        scalar_cell_median=float(np.mean([abs(median - b[k]) for k in shared])),
    )


# ---------------------------------------------------------------------- helpers
def _usable(catalog: Catalog, lowest_bin: float) -> list[Event]:
    return [
        e
        for e in catalog.events
        if e.event_type is EventType.EARTHQUAKE
        and e.mw is not None
        and e.mw >= lowest_bin - 0.05 - 1e-9
    ]


def _binned(events: Sequence[Event]) -> FloatArray:
    mags = np.array([e.mw for e in events], dtype=np.float64)
    return np.asarray(bin_magnitudes(mags), dtype=np.float64)


def _known_mc(field: CompletenessField) -> dict[Origin, float]:
    return {(c.lon, c.lat): c.mc for c in field.cells if c.mc is not None}


def block_bootstrap(
    diff: FloatArray, blocks: NDArray[np.int64], n_bootstrap: int, rng: np.random.Generator
) -> PairedScore:
    """Resample whole blocks of time; the statistic is the mean over events."""
    _, where = np.unique(blocks, return_inverse=True)
    total = np.bincount(where, weights=diff)
    count = np.bincount(where)
    pick = rng.integers(0, total.size, size=(n_bootstrap, total.size))
    reps = total[pick].sum(axis=1) / count[pick].sum(axis=1)
    low, high = np.quantile(reps, [0.025, 0.975])
    return PairedScore(
        n_events=int(diff.size),
        n_blocks=int(total.size),
        mean=float(diff.mean()),
        low=float(low),
        high=float(high),
    )

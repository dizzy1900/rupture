"""Many independent ETAS continuations of one history at once (ADR-0083, proposed).

``etas.simulation.simulate_catalog_continuation`` simulates one catalogue per call through pandas.
Testing a forecast against its own simulated count distribution needs about 10,000 catalogues per
forecast, and the CSEP Italy experiment asks for 100,000 per day. This module draws from **the same
probability law** as that function *as* ``MizrahiETAS.forecast`` *calls it*, for all catalogues
together, one array pass per generation. Every catalogue it returns is SYNTHETIC.

The law
-------
An event of magnitude ``m`` triggers offspring after a delay ``t`` at the rate::

    w A(m) (t + c)^(-1 - omega) exp(-t / tau),   A(m) = k0 pi d^(-rho) / rho * exp(alpha (m - m0))

with ``alpha = a - rho gamma``. ``w`` is a per-source weight: ETAS-I's ``xi + 1`` for a recorded
event (ADR-0073) and 1 for a simulated one. The package writes this as a branching number times a
normalised tapered Omori density; the incomplete gamma functions cancel in the product, so no
special function is evaluated here. Offspring take distances from the magnitude-dependent power
law, converted to degrees at *their own parent's* latitude, may leave the region, and trigger from
outside it. Magnitudes are exponential above ``m0``, truncated at ``m_upper`` or, if the caller
asks for it, tapered (``magnitude_tail``, ADR-0100; not the package's law). Background events are
uniform in degrees over the polygon and have descendants like any other event.

Three facts make it fast without changing the law:

- **Only offspring inside the window are drawn.** The package draws every offspring of every source
  for all time and deletes the rest. Here the untapered rate restricted to the window, which
  dominates the true one, gives a Poisson number of proposals, and each is kept with probability
  ``exp(-elapsed / tau)`` (Lewis-Shedler thinning).
- **All observed sources are pooled.** Independent Poisson processes add, so one Poisson total per
  catalogue is drawn and each event is then attributed to a source in proportion to its mass. No
  source is dropped for being old.
- **Draws are keyed, not sequential.** Every uniform is a function of (seed, catalogue, event,
  slot) through Threefry-2x64-20, a counter-based generator. The result therefore cannot depend on
  batch size, on processing order or on which other catalogues were simulated.

What can go wrong, and what is done about it
--------------------------------------------
Catalogue sizes are heavy-tailed when ``alpha >= beta / 2``, which holds for this repository's
published fits: a few catalogues can hold most of the events. ``m_max`` is therefore a required
argument. The simulator refuses where the mean count does not exist, and where the variance does
not unless told otherwise. ``max_events_per_catalog`` is the only thing that ever removes an event;
it has no default, and a catalogue that reaches it is flagged ``censored`` with a certified lower
bound on its size, never silently shortened.
"""

from __future__ import annotations

import hashlib
import math
import platform
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import TYPE_CHECKING, Any, Literal

import numpy as np
import numpy.typing as npt
import scipy
import shapely
from scipy.special import ndtri, pdtr, pdtrik
from shapely.geometry import Polygon

from rupture.adapters.forecasting.grid import Lattice, magnitude_bin_indices, shape_coords_lat_lon
from rupture.adapters.forecasting.leakage import LeakageError
from rupture.domain import Region
from rupture.domain.magnitude_law import MagnitudeLaw

if TYPE_CHECKING:
    from rupture.adapters.forecasting.etas_mizrahi import IssuanceState

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]
WordArray = npt.NDArray[np.uint64]
BoolArray = npt.NDArray[np.bool_]

BackgroundMode = Literal["uniform_degrees", "smoothed"]
Scope = Literal["window", "lattice"]

STREAM_VERSION = 1  # raise whenever the layout of draws changes, so an old seed cannot mislead
EARTH_RADIUS_KM = 6.3781e3  # the package's value
DEFAULT_BATCH = 10_000
DEFAULT_LIVE_EVENTS = 1_000_000

# ---- the random stream: tag in the top four bits of the counter's second word, index below
_TAG_CHILD, _TAG_ATTRIBUTE, _TAG_LOCATION, _TAG_COUNT = 1, 2, 3, 4
_ROOT_OBSERVED, _ROOT_BACKGROUND = 1, 2
_DELAY, _PLACE, _MARK = 0, 1, 2
_MASK = 2**64 - 1
_KEY_DOMAIN = 0x5255505442415443  # "RUPTBATC"
_ROTATIONS = (16, 42, 12, 31, 16, 32, 24, 21)
_PARITY = 0x1BD11BDAA9FC1A22
_CHUNK = 16_384  # keep the generator's temporaries inside the cache

_SMALL_MEAN = 50.0
_NEGLIGIBLE = 2.0**-54
_MAX_ATTEMPTS = 10_000
_NODES, _NODE_WEIGHTS = np.polynomial.legendre.leggauss(96)


# The inverse of a tapered magnitude law, tabulated in E = -ln(1 - u). Uniforms stop at 1 - 2^-53,
# so E stops at 36.74.
_EXPONENT_TOP = 37.0
_EXPONENT_STEPS = 2**15


class InfiniteMeanError(ValueError):
    """The expected number of events does not exist under these parameters."""


class InfiniteVarianceError(ValueError):
    """The variance of the number of events does not exist under these parameters."""


class SupercriticalWindowError(ValueError):
    """Each event triggers one or more others inside the window on average, and no cap was given."""


class EventBudgetError(RuntimeError):
    """The run passed ``max_total_events``. No partial result is returned."""


class CensoredCatalogError(ValueError):
    """Something that needs whole catalogues was asked of a run that censored some."""


# --------------------------------------------------------------------------- inputs
@dataclass(frozen=True)
class EtasLaw:
    """ETAS parameters in natural units.

    ``m_upper=None`` without a ``magnitude_tail`` means an unbounded magnitude law. A
    ``magnitude_tail`` is a taper, with which no magnitude is impossible (ADR-0100).
    """

    k0: float
    a: float
    c: float  # days
    omega: float
    tau: float  # days
    d: float  # km^2
    gamma: float
    rho: float
    beta: float
    mu: float  # background events per km^2 per day
    m0: float
    m_upper: float | None
    magnitude_tail: MagnitudeLaw | None = None

    def __post_init__(self) -> None:
        for name in ("k0", "a", "c", "omega", "tau", "d", "gamma", "rho", "beta", "mu", "m0"):
            if not math.isfinite(getattr(self, name)):
                msg = f"{name} must be finite, got {getattr(self, name)}"
                raise ValueError(msg)
        for name in ("c", "tau", "d", "rho", "beta"):
            if getattr(self, name) <= 0.0:
                msg = f"{name} must be positive, got {getattr(self, name)}"
                raise ValueError(msg)
        if self.k0 < 0.0 or self.mu < 0.0:
            msg = "k0 and mu must not be negative"
            raise ValueError(msg)
        if not -0.99 < self.omega < 1.0:
            msg = f"omega must lie in (-0.99, 1), got {self.omega}"
            raise ValueError(msg)
        if self.m_upper is not None and not (
            math.isfinite(self.m_upper) and self.m_upper > self.m0
        ):
            msg = f"m_upper={self.m_upper} must be finite and above m0={self.m0}"
            raise ValueError(msg)
        if self.magnitude_tail is not None:
            if self.m_upper is not None:
                msg = "a tapered magnitude law and a maximum magnitude are two laws; give one"
                raise ValueError(msg)
            self.magnitude_tail.require_taper_above(self.m0)

    @classmethod
    def from_parameters(
        cls,
        parameters: Mapping[str, Any],
        *,
        m_ref: float,
        delta_m: float,
        m_max: float | None,
        magnitude_tail: MagnitudeLaw | None = None,
    ) -> EtasLaw:
        """From a ``FitResult.parameters`` mapping, with ``MizrahiETAS.forecast``'s conventions.

        That method hands the package ``mc = m_ref - delta_m / 2`` and ``m_max + delta_m / 2`` and
        leaves the package's own ``delta_m`` at 0, so productivity and kernel width are referred to
        the lower edge of the first magnitude bin. ``m_max`` has no default on purpose.
        """
        half = delta_m / 2.0
        return cls(
            k0=10.0 ** float(parameters["log10_k0"]),
            a=float(parameters["a"]),
            c=10.0 ** float(parameters["log10_c"]),
            omega=float(parameters["omega"]),
            tau=10.0 ** float(parameters["log10_tau"]),
            d=10.0 ** float(parameters["log10_d"]),
            gamma=float(parameters["gamma"]),
            rho=float(parameters["rho"]),
            beta=float(parameters["beta"]),
            mu=10.0 ** float(parameters["log10_mu"]),
            m0=m_ref - half,
            m_upper=None if m_max is None else m_max + half,
            magnitude_tail=magnitude_tail,
        )

    @property
    def alpha(self) -> float:
        """Expected offspring grow as ``exp(alpha m)``."""
        return self.a - self.rho * self.gamma

    @property
    def amplitude(self) -> float:
        """``A(m0)``: the space-integrated productivity of an event at ``m0``."""
        return self.k0 * math.pi / self.rho * math.pow(self.d, -self.rho)

    @property
    def magnitude_norm(self) -> float:
        if self.m_upper is None:
            return 1.0
        return -math.expm1(-self.beta * (self.m_upper - self.m0))

    @property
    def variance_finite(self) -> bool:
        """Of a catalogue's size, on the whole plane."""
        bounded = self.m_upper is not None or self.magnitude_tail is not None
        return bounded or 2.0 * self.alpha < self.beta

    def mean_productivity_factor(self) -> float:
        """``E[exp(alpha (m - m0))]`` over the magnitude law."""
        if self.magnitude_tail is not None:
            return self.magnitude_tail.productivity_factor(
                self.alpha, beta=self.beta, m_lower=self.m0
            )
        gap = self.alpha - self.beta
        if self.m_upper is None:
            if gap >= 0.0:
                msg = (
                    f"alpha = {self.alpha:.4f} is not below beta = {self.beta:.4f} and no maximum "
                    "magnitude is set, so the expected number of offspring is infinite"
                )
                raise InfiniteMeanError(msg)
            return -self.beta / gap
        span = self.m_upper - self.m0
        integral = span if gap == 0.0 else math.expm1(gap * span) / gap
        return self.beta * integral / self.magnitude_norm

    def branching_in_window(self, horizon_days: float) -> float:
        """Expected direct offspring of a simulated event within ``horizon_days`` of it."""
        kernel = float(_tapered_integral(self, np.zeros(1), np.full(1, horizon_days))[0])
        return self.amplitude * kernel * self.mean_productivity_factor()


@dataclass(frozen=True)
class ObservedSources:
    """The history: ``age_days`` before the issue instant, and what each event triggers with."""

    age_days: FloatArray
    latitude: FloatArray
    longitude: FloatArray
    magnitude: FloatArray
    weight: FloatArray

    def __post_init__(self) -> None:
        names = ("age_days", "latitude", "longitude", "magnitude", "weight")
        for name in names:
            object.__setattr__(self, name, np.array(getattr(self, name), dtype=np.float64))
        if len({getattr(self, name).shape for name in names}) != 1 or self.age_days.ndim != 1:
            msg = "source columns must be one-dimensional and of equal length"
            raise ValueError(msg)
        if np.any(self.age_days <= 0.0):
            msg = f"leakage: {int(np.sum(self.age_days <= 0.0))} source(s) at or after the issue"
            raise LeakageError(msg)
        if not all(np.isfinite(getattr(self, name)).all() for name in names):
            msg = "source columns must be finite"
            raise ValueError(msg)
        if np.any(self.weight < 0.0):
            msg = "source weights must not be negative"
            raise ValueError(msg)

    def __len__(self) -> int:
        return int(self.age_days.size)


@dataclass(frozen=True)
class SmoothedBackground:
    """Past background events whose Gaussian mixture places new ones (not the package's call).

    The same law as ``etas_expected.SmoothedParents``, which says it in full (ADR-0087).
    """

    latitude: FloatArray
    longitude: FloatArray
    weight: FloatArray
    sigma_deg: float


@dataclass(frozen=True)
class ContinuationProblem:
    """One issue instant: what to simulate, and the cells and bins to count it in."""

    law: EtasLaw
    sources: ObservedSources
    issue_time: datetime
    horizon_days: float
    polygon_lat_lon: Polygon  # (lat, lon) order, as the package has it
    area_km2: float
    lattice: Lattice
    magnitude_edges: tuple[float, ...]
    magnitude_width: float
    smoothed_background: SmoothedBackground | None = None

    def __post_init__(self) -> None:
        if not (math.isfinite(self.horizon_days) and self.horizon_days > 0.0):
            msg = "horizon must be positive"
            raise ValueError(msg)
        if not (math.isfinite(self.area_km2) and self.area_km2 > 0.0):
            msg = "area_km2 must be positive"
            raise ValueError(msg)
        if self.issue_time.tzinfo is None:
            msg = "issue_time must be timezone-aware"
            raise ValueError(msg)
        if self.law.magnitude_tail is not None and np.any(self.sources.weight != 1.0):
            msg = (
                "ETAS-I source weights are not derived under a tapered magnitude law: every source "
                "weight must be 1 (ADR-0100)"
            )
            raise ValueError(msg)

    @classmethod
    def from_issuance(
        cls,
        state: IssuanceState,
        region: Region,
        lattice: Lattice,
        issue_time: datetime,
        horizon: timedelta,
        *,
        m_max: float | None,
        magnitude_tail: MagnitudeLaw | None = None,
        gaussian_scale: float = 0.1,
    ) -> ContinuationProblem:
        """The problem ``MizrahiETAS.forecast`` hands the package, from its ``issuance_state``."""
        delta_m = region.magnitude_bin_width
        frame, calc = state.sources, state.calc
        issue = np.datetime64(issue_time.astimezone(UTC).replace(tzinfo=None), "ns")
        times = frame["time"].to_numpy(dtype="datetime64[ns]")
        if len(times) and times.min() < np.datetime64(calc.auxiliary_start, "ns"):
            # The package gives such a source a shorter reach than the window; none can exist here.
            msg = "a source precedes the auxiliary start"
            raise ValueError(msg)
        return cls(
            law=EtasLaw.from_parameters(
                {**calc.theta, "beta": calc.beta},
                m_ref=float(calc.m_ref),
                delta_m=delta_m,
                m_max=m_max,
                magnitude_tail=magnitude_tail,
            ),
            sources=ObservedSources(
                age_days=(issue - times).astype(np.int64) / 86_400e9,
                latitude=frame["latitude"].to_numpy(dtype=np.float64),
                longitude=frame["longitude"].to_numpy(dtype=np.float64),
                magnitude=frame["magnitude"].to_numpy(dtype=np.float64),
                weight=frame["xi_plus_1"].to_numpy(dtype=np.float64),
            ),
            issue_time=issue_time,
            horizon_days=horizon.total_seconds() / 86_400.0,
            polygon_lat_lon=Polygon(shape_coords_lat_lon(region)),
            area_km2=state.area_km2,
            lattice=lattice,
            magnitude_edges=region.magnitude_bin_edges(),
            magnitude_width=delta_m,
            smoothed_background=SmoothedBackground(
                state.background_lats,
                state.background_lons,
                state.background_weights,
                gaussian_scale,
            ),
        )

    @property
    def background_mean(self) -> float:
        """Expected background events in the window."""
        return self.law.mu * self.area_km2 * self.horizon_days

    def first_generation_means(self) -> FloatArray:
        """Expected direct offspring of each source inside the window, by quadrature."""
        src, law = self.sources, self.law
        kernel = _tapered_integral(law, src.age_days, np.full(len(src), self.horizon_days))
        scale = np.exp(law.alpha * (src.magnitude - law.m0))
        return np.asarray(src.weight * law.amplitude * scale * kernel, dtype=np.float64)

    def fingerprint(self) -> str:
        """sha256 of every field: what decides the events, and the cells and bins they fall in."""
        digest = hashlib.sha256()
        grid = self.lattice
        tail = self.law.magnitude_tail
        law = (
            getattr(self.law, name)
            for name in self.law.__dataclass_fields__
            if name != "magnitude_tail"
        )
        scalars = (
            tuple(None if value is None else float(value) for value in law),
            float(self.horizon_days),
            float(self.area_km2),
            self.issue_time.astimezone(UTC).isoformat(),
            (float(grid.lon0), float(grid.lat0), float(grid.cell_size_deg)),
            tuple((float(lon), float(lat)) for lon, lat in grid.origins),
            sorted((int(x), int(y), int(cell)) for (x, y), cell in grid.index_of.items()),
            tuple(float(edge) for edge in self.magnitude_edges),
            float(self.magnitude_width),
        )
        digest.update(repr(scalars).encode())
        if tail is not None:  # added only then, so that every other problem keeps its fingerprint
            digest.update(repr(tail.taper_key()).encode())
        digest.update(self.polygon_lat_lon.wkb)
        columns = [getattr(self.sources, n) for n in self.sources.__dataclass_fields__]
        bg = self.smoothed_background
        if bg is not None:
            columns += [bg.latitude, bg.longitude, bg.weight, np.array([bg.sigma_deg])]
        digest.update(repr([len(column) for column in columns]).encode())
        for column in columns:
            digest.update(np.asarray(column, dtype="<f8").tobytes())
        return digest.hexdigest()


# --------------------------------------------------------------------------- outputs
@dataclass(frozen=True)
class EventTable:
    """Simulated events ordered by (catalogue, time, event id). SYNTHETIC."""

    catalog: IntArray
    time_days: FloatArray  # since the issue instant, strictly inside (0, horizon)
    latitude: FloatArray
    longitude: FloatArray
    magnitude: FloatArray  # continuous
    generation: IntArray  # 0 background, 1 direct offspring of an observed or background event
    event_id: WordArray
    parent_event_id: WordArray  # 0 where the parent is not a simulated event
    parent_source: IntArray  # index into ObservedSources, or -1
    cell: IntArray  # -1 outside the lattice
    magnitude_bin: IntArray  # -1 below the first edge

    def __len__(self) -> int:
        return int(self.catalog.size)

    @property
    def is_background(self) -> BoolArray:
        return np.asarray(self.generation == 0)

    @classmethod
    def concatenate(cls, tables: list[EventTable]) -> EventTable:
        return cls(
            *(np.concatenate([getattr(t, n) for t in tables]) for n in cls.__dataclass_fields__)
        )

    def take(self, index: npt.NDArray[Any] | slice) -> EventTable:
        return EventTable(*(getattr(self, n)[index] for n in self.__dataclass_fields__))


@dataclass(frozen=True)
class SparseCounts:
    """Events per (catalogue, cell, magnitude bin), zero entries absent, sorted by that key."""

    catalog: IntArray
    cell: IntArray
    magnitude_bin: IntArray
    count: IntArray

    def __len__(self) -> int:
        return int(self.catalog.size)


@dataclass(frozen=True)
class Estimate:
    """A number from a finite sample. ``is_lower_bound`` when censored catalogues entered it."""

    value: float
    standard_error: float | None
    is_lower_bound: bool


@dataclass(frozen=True)
class SimulationResult:
    """Per-catalogue counts, sparse counts and, if asked for, events. All SYNTHETIC.

    ``events`` counts what was stored. For a catalogue that is not ``censored`` that is all of its
    events and equals ``lower_bound``. For one that is, ``lower_bound`` is the certified minimum of
    its true size, strictly above the cap, and ``events`` is the smaller number kept: the
    generations completed before the one that would have passed the cap, so never more than the cap.
    """

    problem: ContinuationProblem
    first_catalog: int
    events: IntArray
    events_in_lattice: IntArray
    events_scored: IntArray  # in the lattice and at or above the first magnitude edge
    background_events: IntArray
    later_generation_events: IntArray
    generations: IntArray
    censored: BoolArray
    lower_bound: IntArray
    sparse: SparseCounts
    table: EventTable | None
    max_events_per_catalog: int | None
    proposals: int
    proposals_kept: int
    non_finite_coordinates: int
    record: dict[str, Any] = field(default_factory=dict)

    @property
    def n_catalogs(self) -> int:
        return int(self.events.size)

    @property
    def n_censored(self) -> int:
        return int(self.censored.sum())

    @property
    def catalog_ids(self) -> IntArray:
        return np.arange(self.first_catalog, self.first_catalog + self.n_catalogs, dtype=np.int64)

    def counts(self, scope: Scope = "window") -> IntArray:
        """Per-catalogue size; for a censored catalogue, the most that is certain."""
        if scope == "window":
            return self.lower_bound
        return self.events_scored

    def mean(self, scope: Scope = "window") -> Estimate:
        """Mean events per catalogue. No standard error where the variance does not exist."""
        x = self.counts(scope)
        usable = self.n_censored == 0 and self.problem.law.variance_finite and x.size > 1
        se = float(x.std(ddof=1) / math.sqrt(x.size)) if usable else None
        return Estimate(float(x.mean()), se, self.n_censored > 0)

    def cdf_bounds(self, x: int, scope: Scope = "window") -> tuple[float, float]:
        """The sample's P(N <= x), as an interval that censoring may widen.

        For the whole window the two ends agree at every ``x`` up to the cap, because a censored
        catalogue is certainly larger. Inside the lattice they need not: how many of its missing
        events fell inside is unknown.
        """
        size = self.counts(scope)
        certain = float(np.mean((size <= x) & ~self.censored))
        possible = float(np.mean(size <= x))
        return certain, possible

    def quantile(self, q: float, scope: Scope = "window") -> Estimate:
        """Smallest ``x`` with P(N <= x) >= q in the sample."""
        if not 0.0 < q <= 1.0:
            msg = "q must lie in (0, 1]"
            raise ValueError(msg)
        value = float(np.quantile(self.counts(scope), q, method="inverted_cdf"))
        certain, _ = self.cdf_bounds(int(value), scope)
        return Estimate(value, None, certain < q)

    def expected_counts(self) -> FloatArray:
        """Mean events per cell and magnitude bin; refuses a run with censored catalogues."""
        if self.n_censored:
            msg = f"{self.n_censored} censored catalogue(s): cell means would be too small"
            raise CensoredCatalogError(msg)
        shape = (self.problem.lattice.n_cells, len(self.problem.magnitude_edges))
        out = np.zeros(shape, dtype=np.float64)
        np.add.at(out, (self.sparse.cell, self.sparse.magnitude_bin), self.sparse.count)
        return out / self.n_catalogs

    def share_in_largest(self, fraction: float = 0.01) -> float:
        """Share of all events held by the largest ``fraction`` of catalogues."""
        size = np.sort(self.counts())[::-1]
        total = int(size.sum())
        top = max(1, math.ceil(fraction * size.size))
        return float(size[:top].sum() / total) if total else 0.0

    def diagnostics(self) -> dict[str, Any]:
        """What a reader needs to judge the sample. Runs a quadrature over the sources."""
        problem, law = self.problem, self.problem.law
        first = float(problem.first_generation_means().sum())
        branching = law.branching_in_window(problem.horizon_days)
        start = first + problem.background_mean
        return {
            **self.record,
            "synthetic": True,
            "first_generation_mean": first,
            "background_mean": problem.background_mean,
            "branching_in_window": branching,
            "mean_lower_bound": start,
            "mean_upper_bound": start / (1.0 - branching) if branching < 1.0 else None,
            "variance_finite": law.variance_finite,
            "events_total": int(self.events.sum()),
            "events_outside_lattice": int((self.events - self.events_in_lattice).sum()),
            "largest_catalog": int(self.lower_bound.max()),
            "share_in_largest_1_percent": self.share_in_largest(),
            "max_generation": int(self.generations.max()),
            "proposals": self.proposals,
            "proposals_kept": self.proposals_kept,
            "non_finite_coordinates": self.non_finite_coordinates,
            "max_events_per_catalog": self.max_events_per_catalog,
            "n_censored": self.n_censored,
            "censored_catalogs": self.catalog_ids[self.censored].tolist(),
            "censored_lower_bounds": self.lower_bound[self.censored].tolist(),
        }


# --------------------------------------------------------------------------- random stream
def _threefry(
    k0: int, k1: WordArray | int, c0: WordArray | int, c1: WordArray | int, size: int
) -> tuple[WordArray, WordArray]:
    """Threefry-2x64 with 20 rounds (Salmon et al. 2011, Random123), for ``size`` counters."""
    out0 = np.empty(size, dtype=np.uint64)
    out1 = np.empty(size, dtype=np.uint64)
    spare = np.empty(min(size, _CHUNK), dtype=np.uint64)
    key0 = np.array([k0 & _MASK], dtype=np.uint64)

    def part(x: WordArray | int, lo: int, hi: int) -> WordArray:
        return np.array([x], dtype=np.uint64) if isinstance(x, int) else x[lo:hi]

    for lo in range(0, size, _CHUNK):
        hi = min(lo + _CHUNK, size)
        key1 = part(k1, lo, hi)
        schedule = (key0, key1, key0 ^ key1 ^ np.uint64(_PARITY))
        x0, x1, tmp = out0[lo:hi], out1[lo:hi], spare[: hi - lo]
        np.add(part(c0, lo, hi), schedule[0], out=x0)
        np.add(part(c1, lo, hi), schedule[1], out=x1)
        for r in range(20):
            x0 += x1
            rotation = _ROTATIONS[r % 8]
            np.right_shift(x1, np.uint64(64 - rotation), out=tmp)
            np.left_shift(x1, np.uint64(rotation), out=x1)
            x1 |= tmp
            x1 ^= x0
            if r % 4 == 3:
                s = (r + 1) // 4
                x0 += schedule[s % 3]
                x1 += schedule[(s + 1) % 3]
                x1 += np.uint64(s)
    return out0, out1


def _unit(words: WordArray) -> FloatArray:
    """Uniforms strictly inside (0, 1).

    Fifty-two bits plus a half, not fifty-three: ``2^53 - 1 + 0.5`` is not a float64 and rounds to
    ``2^53``, which would return exactly 1 and make the logarithms below infinite.
    """
    out = np.right_shift(words, np.uint64(12)).astype(np.float64)
    out += 0.5
    out *= 2.0**-52
    return out


@dataclass(frozen=True)
class _Stream:
    """The keyed draws of one run."""

    key: int

    @classmethod
    def from_seed(cls, seed: int, version: int = STREAM_VERSION) -> _Stream:
        if not 0 <= seed <= _MASK:
            msg = "seed must be an integer in [0, 2**64)"
            raise ValueError(msg)
        word, _ = _threefry(seed, _KEY_DOMAIN, version, 0, 1)
        return cls(int(word[0]))

    def words(
        self, catalog: WordArray, event: WordArray | int, tag: int, index: WordArray | int = 0
    ) -> tuple[WordArray, WordArray]:
        slot = (tag << 60) | index if isinstance(index, int) else index | np.uint64(tag << 60)
        return _threefry(self.key, catalog, event, slot, catalog.size)

    def uniforms(
        self, catalog: WordArray, event: WordArray | int, tag: int, index: WordArray | int = 0
    ) -> tuple[FloatArray, FloatArray]:
        first, second = self.words(catalog, event, tag, index)
        return _unit(first), _unit(second)


def derive_seed(run_seed: int, issue_time: datetime, label: str) -> int:
    """A seed for one forecast of a run, so that two issue days do not share their uniforms.

    ``label`` separates models or fits. Pass the same seed to two models on purpose when the
    comparison should be paired.
    """
    digest = hashlib.sha256(label.encode()).digest()
    seconds = int(issue_time.timestamp())
    word, _ = _threefry(run_seed, seconds & _MASK, int.from_bytes(digest[:8], "big"), 0, 1)
    return int(word[0])


# --------------------------------------------------------------------------- the law's pieces
def _phi(x: FloatArray, omega: float) -> FloatArray:
    """``(1 - exp(-omega x)) / omega``, the integral of the untapered kernel in log time."""
    return x if omega == 0.0 else np.asarray(-np.expm1(-omega * x) / omega)


def _phi_inverse(y: FloatArray, omega: float) -> FloatArray:
    return y if omega == 0.0 else np.asarray(-np.log1p(-omega * y) / omega)


def _log_reach(law: EtasLaw, age: FloatArray | float, span: FloatArray | float) -> FloatArray:
    """Log of the window's length in units of the kernel's scale at that age."""
    return np.asarray(np.log1p(span / (age + law.c)), dtype=np.float64)


def _tapered_integral(law: EtasLaw, age: FloatArray, span: FloatArray) -> FloatArray:
    """Integral of ``(t + c)^(-1 - omega) exp(-t / tau)`` over ``(age, age + span)``.

    Gauss-Legendre in log time, where the integrand is analytic and its range is short.
    """
    out = np.empty(age.size, dtype=np.float64)
    for lo in range(0, age.size, 4096):
        a, s = age[lo : lo + 4096], span[lo : lo + 4096]
        reach = _log_reach(law, a, s)
        psi = 0.5 * reach[:, None] * (_NODES + 1.0)
        elapsed = (a + law.c)[:, None] * np.expm1(psi)
        value = np.exp(-law.omega * psi - elapsed / law.tau) @ _NODE_WEIGHTS
        front = np.exp(-a / law.tau - law.omega * np.log(a + law.c))
        out[lo : lo + 4096] = 0.5 * reach * value * front
    return out


def _dominating_mass(law: EtasLaw, src: ObservedSources, horizon: float) -> FloatArray:
    """Proposals expected from each observed source: its rate with the taper frozen at the issue."""
    reach = _log_reach(law, src.age_days, horizon)
    exponent = (
        law.alpha * (src.magnitude - law.m0)
        - src.age_days / law.tau
        - law.omega * np.log(src.age_days + law.c)
    )
    return np.asarray(src.weight * law.amplitude * np.exp(exponent) * _phi(reach, law.omega))


def _offspring_mean(law: EtasLaw, magnitude: FloatArray, remaining: FloatArray) -> FloatArray:
    """Proposals expected from a simulated event with ``remaining`` days of window left."""
    front = law.amplitude * math.pow(law.c, -law.omega)
    kernel = _phi(_log_reach(law, 0.0, remaining), law.omega)
    return np.asarray(front * np.exp(law.alpha * (magnitude - law.m0)) * kernel)


def _delay(
    law: EtasLaw, u: FloatArray, age: FloatArray | float, span: FloatArray | float
) -> FloatArray:
    """Days after ``age`` of an untapered offspring of a parent that old, inside the span."""
    reach = _log_reach(law, age, span)
    psi = _phi_inverse(u * _phi(reach, law.omega), law.omega)
    return np.asarray((age + law.c) * np.expm1(psi))


def _keep_probability(law: EtasLaw, elapsed: FloatArray) -> FloatArray:
    """The taper, relative to where the proposal froze it."""
    return np.asarray(np.exp(-elapsed / law.tau))


def _radius(law: EtasLaw, u: FloatArray, parent_magnitude: FloatArray) -> FloatArray:
    """Distance from the parent, km."""
    scale = law.d * np.exp(law.gamma * (parent_magnitude - law.m0))
    with np.errstate(over="ignore"):
        return np.asarray(np.sqrt(scale * np.expm1(-np.log1p(-u) / law.rho)))


_SIN_HALF_DEGREE = math.sin(math.radians(0.5))
_KM_PER_DEGREE_LAT = 2.0 * EARTH_RADIUS_KM * math.asin(_SIN_HALF_DEGREE)


def _km_per_degree_lon(latitude: FloatArray) -> FloatArray:
    """The package's great-circle length of one degree of longitude at ``latitude``."""
    chord = np.abs(np.cos(np.radians(latitude))) * _SIN_HALF_DEGREE
    return np.asarray(2.0 * EARTH_RADIUS_KM * np.arcsin(chord))


def _displace(
    law: EtasLaw,
    u_radius: FloatArray,
    u_angle: FloatArray,
    parent: tuple[FloatArray, FloatArray, FloatArray],
) -> tuple[FloatArray, FloatArray]:
    """Latitude and longitude of offspring from their parents' (latitude, longitude, magnitude)."""
    latitude, longitude, magnitude = parent
    r = _radius(law, u_radius, magnitude)
    angle = 2.0 * math.pi * u_angle
    lat = latitude + r * np.cos(angle) / _KM_PER_DEGREE_LAT
    lon = longitude + r * np.sin(angle) / _km_per_degree_lon(latitude)
    return np.asarray(lat), np.asarray(lon)


@lru_cache(maxsize=16)
def _tail_table(tail: MagnitudeLaw, beta: float, m0: float) -> tuple[FloatArray, FloatArray]:
    """The excess magnitude and its derivative at equal steps of ``E = -ln(survival)``."""
    exponent = np.linspace(0.0, _EXPONENT_TOP, _EXPONENT_STEPS + 1)
    excess = tail.excess_at(exponent, beta=beta, m_lower=m0)
    slope = 1.0 / tail.hazard(excess, beta=beta, m_lower=m0)
    for array in (excess, slope):
        array.setflags(write=False)
    return excess, slope


def _tapered_excess(tail: MagnitudeLaw, beta: float, m0: float, u: FloatArray) -> FloatArray:
    """The inverse of the tapered law at ``u``: one uniform per event, as for the other laws.

    A cubic through the values and slopes of :func:`_tail_table`. What it returns depends on ``u``
    and the law alone, so the keyed stream stays reproducible.
    """
    excess, slope = _tail_table(tail, beta, m0)
    step = _EXPONENT_TOP / _EXPONENT_STEPS
    at = -np.log1p(-u) / step
    i = at.astype(np.int64)
    t = at - i
    x0, x1, s0, s1 = excess[i], excess[i + 1], step * slope[i], step * slope[i + 1]
    rise = x1 - x0
    out = x0 + t * (s0 + t * (3.0 * rise - 2.0 * s0 - s1 + t * (s0 + s1 - 2.0 * rise)))
    return np.asarray(out, dtype=np.float64)


def _magnitude(law: EtasLaw, u: FloatArray) -> FloatArray:
    if law.magnitude_tail is not None:
        return np.asarray(law.m0 + _tapered_excess(law.magnitude_tail, law.beta, law.m0, u))
    m = law.m0 - np.log1p(-u * law.magnitude_norm) / law.beta
    if law.m_upper is not None:
        np.minimum(m, np.nextafter(law.m_upper, law.m0), out=m)
    return np.asarray(m)


def _poisson_inverse(u: FloatArray, mean: FloatArray | float) -> IntArray:
    """Smallest ``k`` with ``P(Poisson(mean) <= k) >= u``."""
    lam = np.broadcast_to(np.asarray(mean, dtype=np.float64), u.shape)
    out = np.zeros(u.shape, dtype=np.int64)
    p_zero = np.exp(-lam)
    todo = np.flatnonzero(u > p_zero)
    large = lam[todo] >= _SMALL_MEAN
    if large.any():
        out[todo[large]] = _poisson_inverse_large(u[todo[large]], lam[todo[large]])
        todo = todo[~large]
    uu, ll, term = u[todo], lam[todo], p_zero[todo]
    total = term.copy()
    k = 0
    while todo.size:
        k += 1
        term = term * ll / k
        total = total + term
        # Rounding can leave the summed probabilities just short of a u next to 1.
        done = (uu <= total) | ((term <= _NEGLIGIBLE) & (k > ll))
        out[todo[done]] = k
        left = ~done
        todo, uu, ll, term, total = todo[left], uu[left], ll[left], term[left], total[left]
    return out


def _poisson_inverse_large(u: FloatArray, lam: FloatArray) -> IntArray:
    k = np.ceil(pdtrik(u, lam))
    if not np.isfinite(k).all():
        msg = "the Poisson inverse failed"
        raise FloatingPointError(msg)
    k = np.maximum(k, 0.0)
    below = np.maximum(k - 1.0, 0.0)
    k = np.where(pdtr(below, lam) >= u, below, k)
    return np.asarray(np.where(pdtr(k, lam) < u, k + 1.0, k), dtype=np.int64)


# --------------------------------------------------------------------------- the simulation
@dataclass(frozen=True)
class _Tables:
    """What is computed once per issue instant."""

    sources: ObservedSources
    cumulative: FloatArray
    raster: IntArray  # (ny, nx) of cell index or -1

    @classmethod
    def build(cls, problem: ContinuationProblem) -> _Tables:
        mass = _dominating_mass(problem.law, problem.sources, problem.horizon_days)
        index = problem.lattice.index_of
        nx = 1 + max(ix for ix, _ in index)
        ny = 1 + max(iy for _, iy in index)
        raster = np.full((ny, nx), -1, dtype=np.int64)
        for (ix, iy), cell in index.items():
            raster[iy, ix] = cell
        return cls(problem.sources, np.cumsum(mass), raster)

    @property
    def total(self) -> float:
        return float(self.cumulative[-1]) if self.cumulative.size else 0.0


def _cells(
    lattice: Lattice, raster: IntArray, longitude: FloatArray, latitude: FloatArray
) -> IntArray:
    """``Lattice.cell_indices``, vectorised, with the same arithmetic."""
    ny, nx = raster.shape
    x = np.floor((longitude - lattice.lon0) / lattice.cell_size_deg + 1e-9)
    y = np.floor((latitude - lattice.lat0) / lattice.cell_size_deg + 1e-9)
    inside = (x >= 0.0) & (x < nx) & (y >= 0.0) & (y < ny)  # False for NaN and infinity
    out = np.full(longitude.shape, -1, dtype=np.int64)
    out[inside] = raster[y[inside].astype(np.int64), x[inside].astype(np.int64)]
    return out


def _slices(counts: IntArray, limit: int) -> Iterator[tuple[IntArray, WordArray]]:
    """Expand each row ``i`` into ``counts[i]`` children, at most ``limit`` at a time.

    Yields the row of every child and its ordinal among that row's children.
    """
    cumulative = np.cumsum(counts)
    total = int(cumulative[-1]) if counts.size else 0
    for start in range(0, total, limit):
        stop = min(start + limit, total)
        lo = int(np.searchsorted(cumulative, start, side="right"))
        hi = int(np.searchsorted(cumulative, stop - 1, side="right")) + 1
        first = cumulative[lo:hi] - counts[lo:hi]
        taken = np.minimum(cumulative[lo:hi], stop) - np.maximum(first, start)
        row = np.repeat(np.arange(hi - lo), taken)
        ordinal = np.arange(start, stop) - first[row]
        yield row + lo, ordinal.astype(np.uint64)


@dataclass(frozen=True)
class _Rows:
    """Events that will have children: one array per column, one row per event."""

    batch: IntArray  # catalogue, relative to the batch
    event: WordArray
    time: FloatArray
    latitude: FloatArray
    longitude: FloatArray
    magnitude: FloatArray
    proposals: IntArray
    generation: IntArray

    def take(self, index: npt.NDArray[Any]) -> _Rows:
        return _Rows(*(getattr(self, n)[index] for n in self.__dataclass_fields__))

    @classmethod
    def concatenate(cls, parts: list[_Rows]) -> _Rows:
        return cls(
            *(np.concatenate([getattr(p, n) for p in parts]) for n in cls.__dataclass_fields__)
        )


@dataclass(frozen=True)
class _Newborn:
    """Events whose time and place are settled and whose magnitude is not yet drawn."""

    batch: IntArray
    event: WordArray
    time: FloatArray
    latitude: FloatArray
    longitude: FloatArray
    generation: IntArray
    parent_event: WordArray
    parent_source: IntArray


@dataclass
class _Limits:
    cap: int | None
    live: int
    total: int | None


class _BatchRun:
    """One batch of catalogues, advanced together one generation per array pass."""

    def __init__(
        self,
        problem: ContinuationProblem,
        tables: _Tables,
        stream: _Stream,
        first: int,
        size: int,
        *,
        limits: _Limits,
        background: BackgroundMode,
        keep_events: bool,
    ) -> None:
        self.problem, self.law, self.tables, self.stream = problem, problem.law, tables, stream
        self.first, self.size, self.limits = first, size, limits
        self.background, self.keep_events = background, keep_events
        self.ids = np.arange(first, first + size, dtype=np.uint64)
        self.n_bins = len(problem.magnitude_edges)
        self.events = np.zeros(size, dtype=np.int64)
        self.in_lattice = np.zeros(size, dtype=np.int64)
        self.scored = np.zeros(size, dtype=np.int64)
        self.n_background = np.zeros(size, dtype=np.int64)
        self.later = np.zeros(size, dtype=np.int64)
        self.generations = np.zeros(size, dtype=np.int64)
        self.censored = np.zeros(size, dtype=np.bool_)
        self.lower_bound = np.zeros(size, dtype=np.int64)
        self.proposals = self.kept = self.non_finite = 0
        self._keys: list[IntArray] = []
        self._key_counts: list[IntArray] = []
        self._pending = 0
        self._tables: list[EventTable] = []

    def run(self) -> None:
        parts = [*self._background_pass(), *self._observed_pass()]
        rows = _Rows.concatenate(parts) if parts else None
        while rows is not None and rows.batch.size:
            rows = self._next_generation(rows)
        self._compact()
        self.lower_bound = np.where(self.censored, self.lower_bound, self.events)

    # ---- the cap
    def _censor(self, arriving: IntArray) -> None:
        """Flag catalogues that ``arriving`` real events would take past the cap."""
        if self.limits.cap is None:
            return
        reached = self.events + arriving
        over = (reached > self.limits.cap) & ~self.censored
        self.lower_bound[over] = reached[over]
        self.censored |= over

    def _at_risk(self, proposed: IntArray) -> BoolArray:
        cap = self.limits.cap
        if cap is None:
            return np.zeros(self.size, dtype=np.bool_)
        return np.asarray((self.events + proposed > cap) & ~self.censored)

    # ---- generation 0: background
    def _background_pass(self) -> Iterator[_Rows]:
        u, _ = self.stream.uniforms(self.ids, _ROOT_BACKGROUND, _TAG_COUNT)
        counts = _poisson_inverse(u, self.problem.background_mean)
        self._censor(counts)
        counts[self.censored] = 0
        for batch, ordinal in _slices(counts, self.limits.live):
            ids = self.ids[batch]
            event, word = self.stream.words(ids, _ROOT_BACKGROUND, _TAG_CHILD, ordinal)
            latitude, longitude = self._background_places(ids, event)
            zeros = np.zeros(batch.size, dtype=np.int64)
            yield self._settle(
                _Newborn(
                    batch,
                    event,
                    _unit(word) * self.problem.horizon_days,
                    latitude,
                    longitude,
                    zeros,
                    zeros.astype(np.uint64),
                    zeros - 1,
                )
            )

    def _background_places(self, ids: WordArray, event: WordArray) -> tuple[FloatArray, FloatArray]:
        draw = self._uniform_place if self.background == "uniform_degrees" else self._smoothed_place
        latitude = np.empty(ids.size, dtype=np.float64)
        longitude = np.empty(ids.size, dtype=np.float64)
        todo = np.arange(ids.size)
        for attempt in range(_MAX_ATTEMPTS):
            if not todo.size:
                return latitude, longitude
            lat, lon, accepted = draw(ids[todo], event[todo], attempt)
            latitude[todo[accepted]] = lat[accepted]
            longitude[todo[accepted]] = lon[accepted]
            todo = todo[~accepted]
        msg = f"no background location accepted in {_MAX_ATTEMPTS} attempts"
        raise RuntimeError(msg)

    def _uniform_place(
        self, ids: WordArray, event: WordArray, attempt: int
    ) -> tuple[FloatArray, FloatArray, BoolArray]:
        polygon = self.problem.polygon_lat_lon
        lat0, lon0, lat1, lon1 = polygon.bounds
        u, v = self.stream.uniforms(ids, event, _TAG_LOCATION, attempt)
        lat, lon = lat0 + u * (lat1 - lat0), lon0 + v * (lon1 - lon0)
        return lat, lon, np.asarray(shapely.contains_xy(polygon, lat, lon), dtype=np.bool_)

    def _smoothed_place(
        self, ids: WordArray, event: WordArray, attempt: int
    ) -> tuple[FloatArray, FloatArray, BoolArray]:
        past = self.problem.smoothed_background
        if past is None:  # pragma: no cover - checked before the run
            raise ValueError("no smoothed background")
        cumulative = np.cumsum(past.weight)
        pick, _ = self.stream.uniforms(ids, event, _TAG_LOCATION, 2 * attempt)
        u, v = self.stream.uniforms(ids, event, _TAG_LOCATION, 2 * attempt + 1)
        j = np.searchsorted(cumulative, pick * cumulative[-1], side="right")
        j = np.minimum(j, cumulative.size - 1)
        lat = past.latitude[j] + past.sigma_deg * ndtri(u)
        lon = past.longitude[j] + past.sigma_deg * ndtri(v)
        return lat, lon, _cells(self.problem.lattice, self.tables.raster, lon, lat) >= 0

    # ---- generation 1: direct offspring of the observed sources
    def _observed_pass(self) -> Iterator[_Rows]:
        if self.tables.total <= 0.0:
            return
        u, _ = self.stream.uniforms(self.ids, _ROOT_OBSERVED, _TAG_COUNT)
        counts = _poisson_inverse(u, self.tables.total)
        counts[self.censored] = 0
        risky = self._at_risk(counts)
        if risky.any():
            arriving = np.zeros(self.size, dtype=np.int64)
            for batch, ordinal in _slices(np.where(risky, counts, 0), self.limits.live):
                *_, keep = self._observed_proposals(batch, ordinal)
                arriving += np.bincount(batch[keep], minlength=self.size)
            self._censor(arriving)
            counts[self.censored] = 0
        src = self.tables.sources
        for batch, ordinal in _slices(counts, self.limits.live):
            event, j, time, keep = self._observed_proposals(batch, ordinal)
            self._tally(keep)
            rows, event, j, time = batch[keep], event[keep], j[keep], time[keep]
            place = self.stream.uniforms(self.ids[rows], event, _TAG_ATTRIBUTE, _PLACE)
            latitude, longitude = _displace(
                self.law, *place, (src.latitude[j], src.longitude[j], src.magnitude[j])
            )
            one = np.ones(rows.size, dtype=np.int64)
            none = np.zeros(rows.size, dtype=np.uint64)
            yield self._settle(_Newborn(rows, event, time, latitude, longitude, one, none, j))

    def _observed_proposals(
        self, batch: IntArray, ordinal: WordArray
    ) -> tuple[WordArray, IntArray, FloatArray, BoolArray]:
        ids, src = self.ids[batch], self.tables.sources
        event, word = self.stream.words(ids, _ROOT_OBSERVED, _TAG_CHILD, ordinal)
        cumulative = self.tables.cumulative
        j = np.searchsorted(cumulative, _unit(word) * cumulative[-1], side="right")
        j = np.minimum(j, cumulative.size - 1)
        u, v = self.stream.uniforms(ids, event, _TAG_ATTRIBUTE, _DELAY)
        horizon = self.problem.horizon_days
        time = np.minimum(_delay(self.law, u, src.age_days[j], horizon), np.nextafter(horizon, 0.0))
        return event, j, time, np.asarray(v < _keep_probability(self.law, time))

    # ---- later generations
    def _next_generation(self, rows: _Rows) -> _Rows | None:
        if self.limits.cap is not None:
            proposed = np.zeros(self.size, dtype=np.int64)
            np.add.at(proposed, rows.batch, rows.proposals)
            risky = self._at_risk(proposed)
            if risky.any():
                subset = rows.take(risky[rows.batch])
                arriving = np.zeros(self.size, dtype=np.int64)
                for row, ordinal in _slices(subset.proposals, self.limits.live):
                    _, _, keep = self._child_proposals(subset, row, ordinal)
                    arriving += np.bincount(subset.batch[row[keep]], minlength=self.size)
                self._censor(arriving)
            # Whether or not another catalogue was at risk: a catalogue censored earlier, by its
            # direct offspring say, must stop here in every batch, or the cap bounds nothing.
            rows = rows.take(~self.censored[rows.batch])
        parts = []
        for row, ordinal in _slices(rows.proposals, self.limits.live):
            event, time, keep = self._child_proposals(rows, row, ordinal)
            self._tally(keep)
            parent, event, time = row[keep], event[keep], time[keep]
            batch = rows.batch[parent]
            place = self.stream.uniforms(self.ids[batch], event, _TAG_ATTRIBUTE, _PLACE)
            origin = (rows.latitude[parent], rows.longitude[parent], rows.magnitude[parent])
            latitude, longitude = _displace(self.law, *place, origin)
            parts.append(
                self._settle(
                    _Newborn(
                        batch,
                        event,
                        time,
                        latitude,
                        longitude,
                        rows.generation[parent] + 1,
                        rows.event[parent],
                        np.full(parent.size, -1, dtype=np.int64),
                    )
                )
            )
        return _Rows.concatenate(parts) if parts else None

    def _child_proposals(
        self, rows: _Rows, row: IntArray, ordinal: WordArray
    ) -> tuple[WordArray, FloatArray, BoolArray]:
        ids, start = self.ids[rows.batch[row]], rows.time[row]
        event, _ = self.stream.words(ids, rows.event[row], _TAG_CHILD, ordinal)
        u, v = self.stream.uniforms(ids, event, _TAG_ATTRIBUTE, _DELAY)
        horizon = self.problem.horizon_days
        delay = _delay(self.law, u, 0.0, horizon - start)
        keep = np.asarray(v < _keep_probability(self.law, delay))
        return event, np.minimum(start + delay, np.nextafter(horizon, 0.0)), keep

    # ---- marks, counters and output
    def _settle(self, new: _Newborn) -> _Rows:
        """Draw magnitudes and offspring numbers, count the events, return those with offspring."""
        law, problem = self.law, self.problem
        u, v = self.stream.uniforms(self.ids[new.batch], new.event, _TAG_ATTRIBUTE, _MARK)
        magnitude = _magnitude(law, u)
        remaining = problem.horizon_days - new.time
        proposals = _poisson_inverse(v, _offspring_mean(law, magnitude, remaining))
        cell = _cells(problem.lattice, self.tables.raster, new.longitude, new.latitude)
        bins = magnitude_bin_indices(magnitude, problem.magnitude_edges, problem.magnitude_width)
        self._count(new, cell, bins)
        if self.keep_events:
            self._tables.append(
                EventTable(
                    new.batch,
                    new.time,
                    new.latitude,
                    new.longitude,
                    magnitude,
                    new.generation,
                    new.event,
                    new.parent_event,
                    new.parent_source,
                    cell,
                    bins,
                )
            )
        finite = np.isfinite(new.latitude) & np.isfinite(new.longitude)
        self.non_finite += int(new.batch.size - np.count_nonzero(finite))
        has = np.flatnonzero((proposals > 0) & finite)
        return _Rows(
            new.batch[has],
            new.event[has],
            new.time[has],
            new.latitude[has],
            new.longitude[has],
            magnitude[has],
            proposals[has],
            new.generation[has],
        )

    def _tally(self, keep: BoolArray) -> None:
        self.proposals += int(keep.size)
        self.kept += int(np.count_nonzero(keep))

    def _count(self, new: _Newborn, cell: IntArray, bins: IntArray) -> None:
        inside = cell >= 0
        scored = inside & (bins >= 0)
        self.events += np.bincount(new.batch, minlength=self.size)
        self.in_lattice += np.bincount(new.batch[inside], minlength=self.size)
        self.scored += np.bincount(new.batch[scored], minlength=self.size)
        self.n_background += np.bincount(new.batch[new.generation == 0], minlength=self.size)
        self.later += np.bincount(new.batch[new.generation > 1], minlength=self.size)
        np.maximum.at(self.generations, new.batch, new.generation)
        budget = self.limits.total
        if budget is not None and int(self.events.sum()) > budget:
            msg = (
                f"more than max_total_events={budget} events in catalogues {self.first} to "
                f"{self.first + self.size - 1}; the largest holds {int(self.events.max())}"
            )
            raise EventBudgetError(msg)
        n_cells = self.problem.lattice.n_cells
        self._keys.append((new.batch[scored] * n_cells + cell[scored]) * self.n_bins + bins[scored])
        self._key_counts.append(np.ones(self._keys[-1].size, dtype=np.int64))
        self._pending += self._keys[-1].size
        if self._pending > 4 * self.limits.live:
            self._compact()

    def _compact(self) -> None:
        """Merge equal (catalogue, cell, bin) keys."""
        if not self._keys:
            return
        keys, inverse = np.unique(np.concatenate(self._keys), return_inverse=True)
        counts = np.zeros(keys.size, dtype=np.int64)
        np.add.at(counts, inverse, np.concatenate(self._key_counts))
        self._keys, self._key_counts, self._pending = [keys], [counts], 0

    def sparse(self) -> SparseCounts:
        n_cells = self.problem.lattice.n_cells
        empty = np.zeros(0, dtype=np.int64)
        keys, counts = (self._keys[0], self._key_counts[0]) if self._keys else (empty, empty.copy())
        rest, bins = np.divmod(keys, self.n_bins)
        batch, cell = np.divmod(rest, n_cells)
        return SparseCounts(batch + self.first, cell, bins, counts)

    def table(self) -> EventTable | None:
        if not self.keep_events:
            return None
        if not self._tables:
            return _empty_table()
        whole = EventTable.concatenate(self._tables)
        self._tables = []
        order = np.lexsort((whole.event_id, whole.time_days, whole.catalog))
        whole = whole.take(order)
        whole.catalog[:] += self.first
        return whole


def _empty_table() -> EventTable:
    i = np.zeros(0, dtype=np.int64)
    f = np.zeros(0, dtype=np.float64)
    w = np.zeros(0, dtype=np.uint64)
    return EventTable(i, f, f, f, f, i, w, w, i, i, i)


# --------------------------------------------------------------------------- public entry points
def check_moments(
    problem: ContinuationProblem,
    *,
    max_events_per_catalog: int | None,
    acknowledge_infinite_variance: bool,
) -> float:
    """Refuse what cannot be simulated honestly; return the branching number inside the window."""
    law = problem.law
    branching = law.branching_in_window(problem.horizon_days)  # raises if the mean is infinite
    if not law.variance_finite and not acknowledge_infinite_variance:
        msg = (
            f"alpha = {law.alpha:.4f} is at least half of beta = {law.beta:.4f} and no maximum "
            "magnitude is set: catalogue sizes have infinite variance and no mean of them has a "
            "standard error. Set m_max, or pass acknowledge_infinite_variance=True"
        )
        raise InfiniteVarianceError(msg)
    if branching >= 1.0 and max_events_per_catalog is None:
        msg = (
            f"an event triggers up to {branching:.3f} others within {problem.horizon_days:g} days, "
            "so catalogues can grow without a practical limit; give max_events_per_catalog"
        )
        raise SupercriticalWindowError(msg)
    return branching


def iter_batches(
    problem: ContinuationProblem,
    *,
    n_catalogs: int,
    seed: int,
    max_events_per_catalog: int | None,
    first_catalog: int = 0,
    batch_size: int = DEFAULT_BATCH,
    max_live_events: int = DEFAULT_LIVE_EVENTS,
    max_total_events: int | None = None,
    background: BackgroundMode = "uniform_degrees",
    keep_events: bool = False,
    acknowledge_infinite_variance: bool = False,
) -> Iterator[SimulationResult]:
    """Simulate catalogues ``first_catalog`` onwards, yielding one result per batch.

    ``max_events_per_catalog`` has no default: ``None`` means no catalogue is ever cut short.
    ``batch_size`` and ``max_live_events`` trade memory for speed and cannot change a result.
    ``max_total_events`` limits each batch and raises rather than returning part of a sample.
    """
    if n_catalogs < 1 or batch_size < 1 or max_live_events < 1 or first_catalog < 0:
        msg = "n_catalogs, batch_size and max_live_events must be >= 1 and first_catalog >= 0"
        raise ValueError(msg)
    if max_events_per_catalog is not None and max_events_per_catalog < 0:
        msg = "max_events_per_catalog must be >= 0 or None"
        raise ValueError(msg)
    if background == "smoothed":
        past = problem.smoothed_background
        if past is None or past.weight.size == 0 or not past.weight.sum() > 0.0:
            msg = "background='smoothed' needs past background events with positive weight"
            raise ValueError(msg)
    check_moments(
        problem,
        max_events_per_catalog=max_events_per_catalog,
        acknowledge_infinite_variance=acknowledge_infinite_variance,
    )
    stream = _Stream.from_seed(seed)
    tables = _Tables.build(problem)
    limits = _Limits(max_events_per_catalog, max_live_events, max_total_events)
    record = {
        "seed": seed,
        "stream_version": STREAM_VERSION,
        "problem_sha256": problem.fingerprint(),
        "background": background,
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "platform": platform.platform(),
    }
    stop = first_catalog + n_catalogs
    for first in range(first_catalog, stop, batch_size):
        run = _BatchRun(
            problem,
            tables,
            stream,
            first,
            min(batch_size, stop - first),
            limits=limits,
            background=background,
            keep_events=keep_events,
        )
        run.run()
        yield SimulationResult(
            problem=problem,
            first_catalog=first,
            events=run.events,
            events_in_lattice=run.in_lattice,
            events_scored=run.scored,
            background_events=run.n_background,
            later_generation_events=run.later,
            generations=run.generations,
            censored=run.censored,
            lower_bound=run.lower_bound,
            sparse=run.sparse(),
            table=run.table(),
            max_events_per_catalog=max_events_per_catalog,
            proposals=run.proposals,
            proposals_kept=run.kept,
            non_finite_coordinates=run.non_finite,
            record=record,
        )


def simulate_continuations(
    problem: ContinuationProblem,
    *,
    n_catalogs: int,
    seed: int,
    max_events_per_catalog: int | None,
    **options: Any,
) -> SimulationResult:
    """All batches of :func:`iter_batches` (which documents ``options``) as one result."""
    parts = list(
        iter_batches(
            problem,
            n_catalogs=n_catalogs,
            seed=seed,
            max_events_per_catalog=max_events_per_catalog,
            **options,
        )
    )
    if len(parts) == 1:
        return parts[0]

    def joined(name: str) -> npt.NDArray[Any]:
        return np.concatenate([getattr(p, name) for p in parts])

    tables = [p.table for p in parts if p.table is not None]
    return SimulationResult(
        problem=problem,
        first_catalog=parts[0].first_catalog,
        events=joined("events"),
        events_in_lattice=joined("events_in_lattice"),
        events_scored=joined("events_scored"),
        background_events=joined("background_events"),
        later_generation_events=joined("later_generation_events"),
        generations=joined("generations"),
        censored=joined("censored"),
        lower_bound=joined("lower_bound"),
        sparse=SparseCounts(
            *(
                np.concatenate([getattr(p.sparse, n) for p in parts])
                for n in SparseCounts.__dataclass_fields__
            )
        ),
        table=EventTable.concatenate(tables) if tables else None,
        max_events_per_catalog=max_events_per_catalog,
        proposals=sum(p.proposals for p in parts),
        proposals_kept=sum(p.proposals_kept for p in parts),
        non_finite_coordinates=sum(p.non_finite_coordinates for p in parts),
        record=parts[0].record,
    )

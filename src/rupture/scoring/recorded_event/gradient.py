"""The recorded-event score with its derivatives in every parameter of a fit (ADR-0091, ADR-0092).

The score is the chosen method's, bit for bit. The derivatives are analytic: each is a sum over the
same (target, earlier source) pairs or the same modes, with one more factor per term. With ``v`` a
source's contribution to the rate at a target, ``u`` its age and ``r`` its distance::

    Lambda = mu + sum_j v_j,    v_j = w_j**eta * kappa0 * exp(alpha * m_j) * h(u_j) * s_j(r_j)

``h`` and ``s`` are densities, ``m_j = (k_j + 1/2) * delta_m``, ``delta_j = d * exp(gamma * m_j)``,
and with ``I`` the Omori normaliser::

    d ln v / d ln c     = -(1 + omega) * c / (u + c)  - d ln I / d ln c
    d ln v / d omega    = -ln(u + c)                  - d ln I / d omega
    d ln v / d ln tau   = u / tau                     - d ln I / d ln tau
    d ln v / d ln delta = rho - (1 + rho) * delta / (r**2 + delta)
    d ln v / d rho      = 1 / rho + ln delta - ln(r**2 + delta)
    d ln v / d alpha    = m_j + eta * d ln w_j / d alpha
    d ln v / d eta      = ln w_j

The compensator's derivatives need the derivative of the kernel mass ``P_j`` in ``ln delta`` and
``rho``, which is the same boundary integral of another radial function, and time integrals of the
derivatives of ``h``. The fast method takes those from its mixture of exponentials. The exact one
integrates them directly, interval by interval and source by source, and is there to check it.

With a smoothed background ``mu`` is multiplied by ``B(x) = 1 - w_b + w_b |A| K(x)``, and there are
two more derivatives, in ``w_b`` and ``ln sigma`` (:mod:`.background`). They enter the rates only:
the map integrates to one over the region whatever they are.

**Covered**: E0, E1 and E2, in the nine parameters, ``eta``, ``w_b`` and ``sigma``.
**Refused**: detection weights (E1s), a clipped weight, package equivalence.
**Not here at all**: the coefficients of E2's curve, which the score is not fitted by; C1 to C3 and
RP-ETAS-I; and derivatives of the space-integrated rate.

A row at or after ``t`` changes no bit of a derivative at ``t``, for :mod:`.fast`'s reasons, except
through a background map whose cutoff lies beyond ``t``, which only a fit may use.
"""

from __future__ import annotations

import dataclasses
import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt
from scipy.special import digamma, expit

from rupture.domain.fixed_blocks import in_fixed_blocks
from rupture.domain.recorded_events import BinnedMagnitudeLaw, LevelSteps
from rupture.scoring.recorded_event.fast import (
    MASS_AND_SLOPES,
    MODE_TOLERANCE,
    SMALLEST_DENSITY,
    ModeError,
    OmoriModes,
    _instants,
    kernel_masses,
    omori_modes,
    pair_sums,
    swept_rates,
)
from rupture.scoring.recorded_event.geometry import RegionGeometry, exact_kernel_masses
from rupture.scoring.recorded_event.kernels import (
    EtasParameters,
    kappa,
    omori_density,
    omori_log_density,
    omori_normaliser,
    spatial_scale,
    upper_gamma,
)
from rupture.scoring.recorded_event.model import IntensityModel, WeightRule
from rupture.scoring.recorded_event.score import (
    EngineOptions,
    RecordedCatalogue,
    ScoreTable,
    _background_at,
    _build_sources,
    _by_bin,
    _pieces,
    _positions,
    _source_weights,
    evaluate,
)

FloatArray = npt.NDArray[np.float64]

SLOPES: tuple[str, ...] = (
    "ln_mu",
    "ln_kappa0",
    "alpha",
    "ln_c",
    "omega",
    "ln_tau",
    "ln_d",
    "gamma",
    "ln_rho",
    "eta",
)
"""What the derivatives are taken in. ``x`` of a fit is the same but for ``omega``'s logistic."""
MAP_SLOPES: tuple[str, ...] = ("w_b", "ln_sigma")
"""Two more for a model with a smoothed background. ``x`` has ``w_b``'s logit."""
MU, KAPPA0, ALPHA, C, OMEGA, TAU, D, GAMMA, RHO, ETA, SHARE, SIGMA = range(12)
OMEGA_RANGE = (-0.9, 0.99)
"""``omega`` in a fit is a logistic function of ``x`` onto this interval."""
OMEGA_IS_ZERO = 1e-9
"""Closer to zero than this ``omega`` is taken as exactly 0 in a fit. For a tiny positive ``omega``
:func:`~.kernels.omori_normaliser` divides a rounding error by it: off by 2e-8 at 1e-9 and by a
tenth at 1e-16. At 0 it has its own branch and is right. The scores are not touched by this."""


# --------------------------------------------------------------------------- the transforms
def log_kappa0(p: EtasParameters) -> float:
    """``ln kappa0``: ``kappa_k = kappa0 * exp(alpha * (k + 1/2) * delta_m)``."""
    return (
        math.log(math.pi / p.rho * omori_normaliser(p))
        + math.log(10.0) * p.log10_k0
        - p.rho * math.log(p.d)
    )


def to_unconstrained(p: EtasParameters, eta: float = 1.0) -> FloatArray:
    """The ten numbers a fit moves, each free on the whole line."""
    low, high = OMEGA_RANGE
    if not low < p.omega < high:
        msg = f"omega={p.omega} lies outside the range of a fit, {OMEGA_RANGE}"
        raise ValueError(msg)
    ln10 = math.log(10.0)
    return np.array(
        [
            ln10 * p.log10_mu,
            log_kappa0(p),
            p.alpha,
            ln10 * p.log10_c,
            math.log((p.omega - low) / (high - p.omega)),
            ln10 * p.log10_tau,
            ln10 * p.log10_d,
            p.gamma,
            math.log(p.rho),
            eta,
        ]
    )


def from_unconstrained(x: npt.ArrayLike) -> tuple[EtasParameters, float]:
    """The parameters and the weight exponent at ``x``."""
    v = np.asarray(x, dtype=np.float64)
    if v.shape != (len(SLOPES),):
        msg = f"x has {len(SLOPES)} entries: {SLOPES}"
        raise ValueError(msg)
    ln10, (low, high) = math.log(10.0), OMEGA_RANGE
    rho = math.exp(v[RHO])
    omega = low + (high - low) / (1.0 + math.exp(-v[OMEGA]))
    p = EtasParameters(
        log10_mu=float(v[MU]) / ln10,
        log10_k0=0.0,
        a=float(v[ALPHA]) + rho * float(v[GAMMA]),
        log10_c=float(v[C]) / ln10,
        omega=0.0 if abs(omega) < OMEGA_IS_ZERO else omega,
        log10_tau=float(v[TAU]) / ln10,
        log10_d=float(v[D]) / ln10,
        gamma=float(v[GAMMA]),
        rho=rho,
    )
    return p.replaced(log10_k0=(float(v[KAPPA0]) - log_kappa0(p)) / ln10), float(v[ETA])


def map_to_unconstrained(share: float, sigma: float) -> FloatArray:
    """The two numbers more that a fit of E2 moves: ``logit w_b`` and ``ln sigma``."""
    if not 0.0 < share < 1.0:
        msg = f"w_b={share} has no logit"
        raise ValueError(msg)
    return np.array([math.log(share / (1.0 - share)), math.log(sigma)])


def model_at(model: IntensityModel, x: npt.ArrayLike) -> IntensityModel:
    """``model`` with the parameters at ``x``: ten entries, or twelve if it has a smoothed map."""
    v = np.asarray(x, dtype=np.float64)
    background = model.background
    if background is not None:
        if v.shape != (len(SLOPES) + len(MAP_SLOPES),):
            msg = f"x has {len(SLOPES) + len(MAP_SLOPES)} entries: {SLOPES + MAP_SLOPES}"
            raise ValueError(msg)
        background = dataclasses.replace(
            background, share=float(expit(v[SHARE])), sigma=math.exp(v[SIGMA])
        )
        v = v[: len(SLOPES)]
    p, eta = from_unconstrained(v)
    return dataclasses.replace(model, parameters=p, weight_exponent=eta, background=background)


def slopes_in_x(slopes: FloatArray, p: EtasParameters, share: float | None = None) -> FloatArray:
    """Derivatives in :data:`SLOPES` (and :data:`MAP_SLOPES`, given ``share``), last axis, turned
    into derivatives in ``x``."""
    low, high = OMEGA_RANGE
    out = slopes.copy()
    out[..., OMEGA] *= (p.omega - low) * (high - p.omega) / (high - low)
    if share is not None:
        out[..., SHARE] *= share * (1.0 - share)
    return out


# --------------------------------------------------------------------------- the Omori kernel
@dataclass(frozen=True, slots=True)
class NormaliserSlopes:
    """``d ln I`` in ``ln c``, ``omega`` and ``ln tau``."""

    ln_i_c: float
    ln_i_omega: float
    ln_i_tau: float


@dataclass(frozen=True, slots=True)
class OmoriSlopes:
    """``d ln I`` in ``ln c``, ``omega`` and ``ln tau``, and the mixture's derivatives.

    ``in_c`` and ``in_omega`` are the derivatives of ``modes.weight``; the rates do not move. In
    ``tau`` the rates move, and ``dh / d ln tau = (u / tau - ln_i_tau) * h`` is used instead.
    """

    modes: OmoriModes
    ln_i_c: float
    ln_i_omega: float
    ln_i_tau: float
    in_c: FloatArray
    in_omega: FloatArray


def _normaliser_in_c_and_tau(p: EtasParameters) -> tuple[float, float]:
    whole, c, tau = omori_normaliser(p), p.c, p.tau
    ln_i_c = c / tau - c ** (-p.omega) / whole
    # The mean delay under h, over tau.
    first = math.exp(c / tau) * tau ** (1.0 - p.omega) * float(upper_gamma(1.0 - p.omega, c / tau))
    return ln_i_c, (first / whole - c) / tau


def omori_slopes(p: EtasParameters, modes: OmoriModes) -> OmoriSlopes:
    """The derivatives, with the mixture's checked against the density's own at 256 delays."""
    c = p.c
    share = modes.weight / modes.rate  # each mode's part of the integral of h, which is 1
    centred = modes.log_s - float(digamma(1.0 + p.omega))
    ln_i_omega = float(np.sum(share * centred))
    ln_i_c, ln_i_tau = _normaliser_in_c_and_tau(p)
    in_omega = modes.weight * (centred - ln_i_omega)
    in_c = modes.weight * (-np.exp(modes.log_s) * c - ln_i_c)

    u = np.concatenate(([0.0], np.geomspace(1e-3 * c, 1e5, 255)))
    h = omori_density(p, u)
    decay = np.exp(-modes.rate[None, :] * u[:, None])
    usable = h > SMALLEST_DENSITY
    errors = [abs(float(np.sum(share)) - 1.0)]
    for weights, truth in (
        (in_omega, -np.log(u + c) - ln_i_omega),
        (in_c, -(1.0 + p.omega) * c / (u + c) - ln_i_c),
    ):
        mixed = (decay * weights[None, :]).sum(axis=1)
        errors.append(float(np.max(np.abs(mixed[usable] / h[usable] - truth[usable]))))
    if not all(error <= MODE_TOLERANCE for error in errors):
        msg = f"the mixture's derivatives are off by {errors} (limit {MODE_TOLERANCE:.0e})"
        raise ModeError(msg)
    return OmoriSlopes(modes, ln_i_c, ln_i_omega, ln_i_tau, in_c, in_omega)


_SERIES_BELOW = 0.03
_SERIES = (1 / 5760, -1 / 840, 1 / 144, -1 / 30, 1 / 8, -1 / 3, 1 / 2)


def _swept_slopes(  # noqa: PLR0917 - the arguments of swept_masses, then two more
    start: FloatArray,
    end: FloatArray,
    source_days: FloatArray,
    amplitudes: FloatArray,
    omori: OmoriSlopes,
    tau: float,
) -> FloatArray:
    """Integrals over each interval, one row each: ``sum_j A_j h`` for every row ``A`` of
    ``amplitudes``, then for the first of them with ``dh`` in ``ln c``, ``omega``, ``ln tau``.

    The sweep of :func:`~.fast.swept_masses` with one state per row, and one more, ``moment``, the
    sum of ``A_j * (t - t_j) * exp(-r * (t - t_j))``. With ``z = r * dt`` its integral is
    ``moment * (1 - exp(-z)) / r + state * dt**2 * (1 - (1 + z) * exp(-z)) / z**2``.
    """
    n = amplitudes.shape[0]
    out = np.zeros((n + 3, start.size), dtype=np.float64)
    if start.size == 0 or source_days.size == 0:
        return out
    gaps, owners, first_row, stop_row = _instants(start, end, source_days)
    modes = omori.modes
    rate, weight = modes.rate, modes.weight
    integrated, in_c, in_omega = weight / rate, omori.in_c / rate, omori.in_omega / rate
    state = np.zeros((n, len(modes)), dtype=np.float64)
    moment = np.zeros(len(modes), dtype=np.float64)
    columns = amplitudes.T[:, :, None]
    bend = np.empty(len(modes), dtype=np.float64)
    for i, gap in enumerate(gaps):
        for j in range(first_row[i], stop_row[i]):
            state += columns[j]
        z = rate * gap
        lost = np.expm1(-z)
        change = lost * state
        owner = owners[i]
        if owner >= 0:
            out[:n, owner] -= np.add.reduce(change * integrated, axis=1)
            out[n, owner] -= float(np.add.reduce(change[0] * in_c))
            out[n + 1, owner] -= float(np.add.reduce(change[0] * in_omega))
            # The rates rise with the mode, so the short arguments come first.
            cut = int(np.searchsorted(z, _SERIES_BELOW))
            near, far = z[:cut], z[cut:]
            series = np.full(cut, _SERIES[0], dtype=np.float64)
            for coefficient in _SERIES[1:]:
                series = series * near + coefficient
            bend[:cut] = series
            bend[cut:] = (-lost[cut:] - far * (1.0 + lost[cut:])) / (far * far)
            aged = state[0] * (gap * gap) * bend * weight - lost * moment * integrated
            out[n + 2, owner] += float(np.add.reduce(aged))
        moment = (moment + gap * state[0]) * (1.0 + lost)
        state += change
    out[n + 2] = out[n + 2] / tau - omori.ln_i_tau * out[0]
    return out


# --------------------------------------------------------------------------- the same, directly
PANEL = 0.5
"""Width in ``ln(u + c)`` of a panel of the direct quadrature, twelve Gauss-Legendre nodes each."""
PANEL_IN_TAU = 4.0
"""The most a panel may average in units of ``tau``."""
TAPERED_AWAY = 60.0
"""An interval is cut this many ``tau`` after it begins: what follows is below 1e-26 of it."""


def omori_integrals(p: EtasParameters, a: FloatArray, b: FloatArray) -> FloatArray:
    """``integral_a^b h(u) f(u) du`` for ``f`` of 1, ``c / (u + c)``, ``ln(u + c)`` and ``u / tau``,
    one row each, for ``0 <= a <= b``. No mixture; the incomplete gamma function only in ``I``."""
    x, w = np.polynomial.legendre.leggauss(12)
    log_i, c, tau = math.log(omori_normaliser(p)), p.c, p.tau

    def panels(lo: FloatArray, hi: FloatArray) -> FloatArray:
        hi = np.maximum(np.minimum(hi, lo + TAPERED_AWAY * tau), lo)
        begin, length = np.log(lo + c), np.log1p((hi - lo) / (lo + c))
        # Even steps in y are too long for the taper where c is many times tau.
        tapers = float(((hi - lo) / tau).max()) / PANEL_IN_TAU
        count = max(1, math.ceil(float(length.max()) / PANEL), math.ceil(tapers))
        half = 0.5 * length / count
        out = np.zeros((4, lo.size), dtype=np.float64)
        for panel in range(count):
            for node, share in zip(x, w, strict=True):
                past = (2 * panel + 1 + node) * half  # y - ln(a + c), y = ln(u + c)
                y = begin + past
                reach = np.exp(y)
                u = np.maximum(lo + (lo + c) * np.expm1(past), 0.0)
                part = share * half * reach * np.exp(omori_log_density(p, u, log_i))
                out[0] += part
                for row, factor in enumerate((c / reach, y, u / tau), start=1):
                    out[row] += part * factor
        return out

    return in_fixed_blocks(panels, a, b, width=4)


def normaliser_slopes(p: EtasParameters) -> NormaliserSlopes:
    """``d ln I`` without the mixture."""
    ln_i_c, ln_i_tau = _normaliser_in_c_and_tau(p)
    mean_log = omori_integrals(p, np.zeros(1), np.full(1, math.inf))[2, 0]
    return NormaliserSlopes(ln_i_c=ln_i_c, ln_i_omega=-float(mean_log), ln_i_tau=ln_i_tau)


def _direct_slopes(  # noqa: PLR0917 - the arguments of _swept_slopes
    start: FloatArray,
    end: FloatArray,
    source_days: FloatArray,
    amplitudes: FloatArray,
    omori: NormaliserSlopes,
    p: EtasParameters,
) -> FloatArray:
    """:func:`_swept_slopes` by one integral per interval and earlier source. For small catalogues:
    it costs intervals times sources. An interval's arrays hold its own earlier sources only."""
    n = amplitudes.shape[0]
    out = np.zeros((n + 3, start.size), dtype=np.float64)
    for i in range(start.size):
        many = int(np.searchsorted(source_days, end[i], side="left"))
        if not many:
            continue
        days = source_days[:many]
        whole, near, log_age, age = omori_integrals(
            p, np.maximum(start[i] - days, 0.0), end[i] - days
        )
        for row in range(n):
            out[row, i] = np.sum(amplitudes[row, :many] * whole)
        first = amplitudes[0, :many]
        out[n, i] = np.sum(first * (-(1.0 + p.omega) * near - omori.ln_i_c * whole))
        out[n + 1, i] = np.sum(first * (-log_age - omori.ln_i_omega * whole))
        out[n + 2, i] = np.sum(first * (age - omori.ln_i_tau * whole))
    return out


# --------------------------------------------------------------------------- the score
@dataclass(frozen=True)
class ScoreSlopes:
    """The derivatives of a :class:`~.score.ScoreTable`, in :data:`SLOPES` along the last axis,
    followed by :data:`MAP_SLOPES` for a model with a smoothed background: ``k`` is 10 or 12."""

    log_rate: FloatArray
    """``d ln Lambda`` at each target, shape ``(targets, k)``."""
    exposure_by_level: FloatArray
    """``(windows, levels, k)``; the compensator's is this times the thinning."""
    kernel_mass: FloatArray
    """``dP`` in ``ln delta`` and in ``rho``, ``(rows, 2)``."""
    thinning: FloatArray

    def compensator_by_level(self) -> FloatArray:
        return np.asarray(self.exposure_by_level * self.thinning[None, :, None], dtype=np.float64)

    def total(self) -> FloatArray:
        """The derivative of ``ScoreTable.total()``. The magnitude term has none."""
        spent = self.compensator_by_level().sum(axis=(0, 1))
        return np.asarray(self.log_rate.sum(axis=0) - spent, dtype=np.float64)


def _weight_slopes(law: BinnedMagnitudeLaw, alpha: float) -> tuple[FloatArray, FloatArray]:
    """``ln w_l`` and its derivative in ``alpha``, per level; zero where no source can sit."""
    distance = law.delta_m * np.arange(law.top_level + 1, dtype=np.float64)
    carried = law.probabilities() * np.exp(alpha * distance)
    tail = law.productivity_tail(alpha)
    moment = np.cumsum((carried * distance)[::-1])[::-1]
    reached = tail > 0.0
    mean = moment / np.where(reached, tail, 1.0)
    log_weight = np.log(np.where(reached, law.source_weight(alpha), 1.0))
    return log_weight, np.where(reached, mean[0] - mean, 0.0)


def _check_covered(model: IntensityModel) -> None:
    if model.weights is WeightRule.DETECTION:
        msg = f"{model.name}: no derivatives for detection weights"
        raise ValueError(msg)
    if model.weight_clip is not None:
        msg = f"{model.name}: a clipped weight has no derivative where the clip begins"
        raise ValueError(msg)


def score_with_slopes(  # noqa: PLR0917 - mirrors :func:`~.score.evaluate`
    model: IntensityModel,
    catalogue: RecordedCatalogue,
    law: BinnedMagnitudeLaw,
    steps: LevelSteps,
    geometry: RegionGeometry,
    windows: Sequence[tuple[float, float]],
    *,
    options: EngineOptions | None = None,
    in_sample: bool = False,
) -> tuple[ScoreTable, ScoreSlopes]:
    """:func:`~.score.evaluate`, by the fast method unless ``options`` says otherwise, and the
    derivatives of all it returns but the space-integrated rate. There is no checkpoint: a pass is
    done in one call. The exact method is for small catalogues; its rates' derivatives use the fast
    one's pair sum, which leaves no pair out, and its compensator's share nothing with the sweep."""
    opt = options or EngineOptions(method="fast")
    fast = opt.method == "fast"
    _check_covered(model)
    p, eta = model.parameters, model.weight_exponent
    delta = _by_bin(lambda k: spatial_scale(p, k, law.delta_m), law)
    masses = (kernel_masses if fast else exact_kernel_masses)(
        catalogue.lon,
        catalogue.lat,
        delta[catalogue.bin_index],
        p.rho,
        geometry,
        nodes=opt.mass_nodes,
        max_edge=opt.max_edge,
        radial=MASS_AND_SLOPES,
    )
    table = evaluate(
        model,
        catalogue,
        law,
        steps,
        geometry,
        windows,
        kernel_mass=masses[0],
        compensator_only=fast,
        options=opt,
        in_sample=in_sample,
    )
    w = table.windows
    chosen, omega_j = _source_weights(model, catalogue, law, None, None)
    rows = np.flatnonzero(chosen & (catalogue.days < float(w[-1, 1])))
    src = _build_sources(
        model,
        catalogue,
        law,
        geometry,
        omega=omega_j,
        rows=rows,
        mass=masses[0],
        cut_multiplier=None,
    )
    bins, level = catalogue.bin_index[rows], catalogue.level[rows]
    height = (bins + 0.5) * law.delta_m
    in_alpha, in_eta = np.zeros(rows.size), np.zeros(rows.size)
    if model.weights is WeightRule.LEVEL:
        log_weight, weight_slope = _weight_slopes(law, p.alpha)
        in_alpha, in_eta = eta * weight_slope[level], log_weight[level]

    # ---- the rates
    targets = table.target_row
    tgt_ns = catalogue.time_ns[targets]
    sums = pair_sums(
        tgt_ns,
        _positions(catalogue.lon[targets], catalogue.lat[targets], geometry),
        src.ns,
        src.xyz,
        src.delta,
        src.spatial_amplitude,
        parameters=p,
        earth_radius_km=geometry.earth_radius_km,
        target_block=opt.target_block,
        source_block=opt.source_block,
        blocks=range(math.ceil(targets.size / opt.target_block)),
        src_slopes=np.stack((height, in_alpha, in_eta)),
    )
    smoothed = _background_at(model, catalogue, targets, geometry, opt)
    background = np.full(targets.size, p.mu) if smoothed is None else p.mu * smoothed[0]
    rate = background + sums[0]

    # ---- the compensator
    start, end, piece_level, window = _pieces(steps, w)
    offspring = omega_j[rows] * _by_bin(lambda k: kappa(p, k, law.delta_m), law)[bins]
    whole, by_delta, by_rho = (offspring * mass[rows] for mass in masses)
    amplitudes = np.stack(
        (whole, whole * (height + in_alpha), whole * in_eta, by_delta, by_delta * height, by_rho)
    )
    omori: OmoriSlopes | NormaliserSlopes
    if fast:
        modes = omori_modes(p, step=opt.omori_step)
        omori = omori_slopes(p, modes)
        swept = _swept_slopes(start, end, src.days, amplitudes, omori, p.tau)
        in_time = swept_rates(tgt_ns, src.ns, src.temporal_amplitude * omori_normaliser(p), modes)
        table = dataclasses.replace(
            table,
            log_rate=in_fixed_blocks(np.log, rate),
            log_temporal_rate=in_fixed_blocks(np.log, p.mu * geometry.area_km2() + in_time),
        )
    else:
        omori = normaliser_slopes(p)
        swept = _direct_slopes(start, end, src.days, amplitudes, omori, p)
    # The columns of a smoothed background stay zero: its map integrates to one.
    width = len(SLOPES) + (0 if smoothed is None else len(MAP_SLOPES))
    exposure = np.zeros((*table.exposure_by_level.shape, width), dtype=np.float64)
    exposure[:, :, MU] = table.background_exposure_by_level
    for column, values in zip(
        (KAPPA0, ALPHA, ETA, D, GAMMA, RHO, C, OMEGA, TAU), swept, strict=True
    ):
        by_level = np.zeros(table.exposure_by_level.shape, dtype=np.float64)
        np.add.at(by_level, (window, piece_level), values)
        exposure[:, :, column] = by_level * (p.rho if column == RHO else 1.0)

    in_rate = _rate_slopes(p, omori, sums)
    if smoothed is not None:
        in_rate[:, MU] = background
        in_rate = np.concatenate((in_rate, p.mu * smoothed[1].T), axis=1)
    return table, ScoreSlopes(
        log_rate=in_rate / rate[:, None],
        exposure_by_level=exposure,
        kernel_mass=masses[1:].T,
        thinning=table.thinning,
    )


def _rate_slopes(
    p: EtasParameters, omori: OmoriSlopes | NormaliserSlopes, sums: FloatArray
) -> FloatArray:
    """``d Lambda`` at each target from the sums of :func:`~.fast.pair_sums`."""
    total, height, by_age, log_age, age, near, near_height, log_reach, in_alpha, in_eta = sums
    out = np.empty((total.size, len(SLOPES)), dtype=np.float64)
    out[:, MU] = p.mu
    out[:, KAPPA0] = total
    out[:, ALPHA] = height + in_alpha
    out[:, C] = -(1.0 + p.omega) * p.c * by_age - omori.ln_i_c * total
    out[:, OMEGA] = -log_age - omori.ln_i_omega * total
    out[:, TAU] = (age - p.c * total) / p.tau - omori.ln_i_tau * total
    out[:, D] = p.rho * total - (1.0 + p.rho) * near
    out[:, GAMMA] = p.rho * height - (1.0 + p.rho) * near_height
    log_d = math.log(10.0) * p.log10_d
    out[:, RHO] = total + p.rho * (log_d * total + p.gamma * height - log_reach)
    out[:, ETA] = in_eta
    return out


def negative_score_per_target(  # noqa: PLR0917 - x, then what the score is taken of
    x: FloatArray,
    model: IntensityModel,
    catalogue: RecordedCatalogue,
    law: BinnedMagnitudeLaw,
    steps: LevelSteps,
    geometry: RegionGeometry,
    windows: Sequence[tuple[float, float]],
    *,
    options: EngineOptions | None = None,
) -> tuple[float, FloatArray]:
    """What a minimiser is given: minus the score at ``x`` over the number of targets, and its
    derivative in ``x``. ``model`` says which sources and weights, and which map; its parameters are
    not used. A minimiser is fitting, so the map may cover the windows: leave-one-out then."""
    at_x = model_at(model, x)
    table, slopes = score_with_slopes(
        at_x, catalogue, law, steps, geometry, windows, options=options, in_sample=True
    )
    n = max(table.n_targets, 1)
    share = None if at_x.background is None else at_x.background.share
    return -table.total() / n, -slopes_in_x(slopes.total(), at_x.parameters, share) / n


__all__ = [
    "MAP_SLOPES",
    "OMEGA_RANGE",
    "SLOPES",
    "ScoreSlopes",
    "from_unconstrained",
    "log_kappa0",
    "map_to_unconstrained",
    "model_at",
    "negative_score_per_target",
    "score_with_slopes",
    "slopes_in_x",
    "to_unconstrained",
]

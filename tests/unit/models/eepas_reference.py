"""A slow, literal reference for the EEPAS experiment's forecasting models.

Written separately from the fast code, from the experiment's plan alone (sections 1 to 4), by an
author who had not seen the fast code. It must not import the fast code, and the fast code must
not import it: agreement between the two is evidence only while neither knows the other.

Every sum is a plain loop over sources. Integrals over time, magnitude and the sphere are done by
``scipy.integrate.quad``, not by the closed forms that the plan states. Two kernels count as one
over the sphere by the plan's own rule and are not integrated here: EEPAS's normal and the cut one.

Conventions. Times are days from 1964, so the elapsed time is ``t`` itself. An event is "past" at
``t`` when ``t_i < t - 50``, strictly. A window ``[ts, te)`` is half open. Distances are chords.
Rates are per day, per square kilometre and, where a magnitude is given, per unit of magnitude.
The input arrays ``t``, ``m`` and ``xyz`` are sorted by time and hold events of t >= 0 only.
"""

# The capital letters are the plan's own symbols, and t, m, xyz and the target come by position.
# ruff: noqa: N803, PLR0917

from __future__ import annotations

import math
from collections.abc import Callable

import numpy as np
from numpy.typing import NDArray
from scipy.integrate import quad

Floats = NDArray[np.float64]

EARTH_RADIUS_KM = 6371.0
LAG_DAYS = 50.0
M_TARGET = 7.45  # "mc" in the plan
M_MIN = 5.95  # "min" in the plan

# EEPAS numbers that are held fixed.
B_M = 1.0
SIGMA_M = 0.32
B_T = 0.40
SIGMA_T = 0.23

# Lagged ETAS and the sharp map: fixed numbers.
ETAS_C_DAYS = 0.03
ETAS_GAMMA = 0.5
ETAS_Q = 1.5
KERNEL_CUT_KM = 500.0

# Rhoades and Evison's aftershock weights, the Italian values.
W_NU = 0.61
W_KAPPA = 0.13
W_P = 1.2
W_C_DAYS = 0.03
W_DELTA = 0.7
W_SIGMA_U = 0.006


# --------------------------------------------------------------------------- small pieces


def chord_km(x: Floats, y: Floats) -> float:
    """Straight-line distance through the sphere, from the difference of the unit vectors."""
    dx = float(x[0]) - float(y[0])
    dy = float(x[1]) - float(y[1])
    dz = float(x[2]) - float(y[2])
    return EARTH_RADIUS_KM * math.sqrt(dx * dx + dy * dy + dz * dz)


def normal_cdf(z: float) -> float:
    """Standard normal distribution function."""
    return 0.5 * math.erfc(-z / math.sqrt(2.0))


def integrate(function: Callable[[float], float], low: float, high: float) -> float:
    """Integrate numerically with a relative tolerance only, so that small values stay accurate."""
    if high <= low:
        return 0.0
    result = quad(function, low, high, epsabs=0.0, epsrel=1e-12, limit=500)
    return float(result[0])


def integrate_over_sphere(kernel: Callable[[float], float], scale_km: float) -> float:
    """Integrate a function of chord distance over the sphere, where ``dA = 2 pi r dr``.

    The range 0 to 2R is cut at growing multiples of ``scale_km`` so that no peak is missed.
    """
    total = 0.0
    low = 0.0
    high = min(scale_km, 2.0 * EARTH_RADIUS_KM)
    while low < 2.0 * EARTH_RADIUS_KM:
        total += integrate(lambda r: kernel(r) * 2.0 * math.pi * r, low, high)
        low = high
        high = min(3.0 * high, 2.0 * EARTH_RADIUS_KM)
    return total


# --------------------------------------------------------------------------- PPE and PPE-all


def ppe_spatial_kernel(r: float, d: float) -> float:
    """``1 / (pi (d^2 + r^2))``, which does not integrate to one."""
    return 1.0 / (math.pi * (d * d + r * r))


def ppe_rate(
    t: Floats,
    m: Floats,
    xyz: Floats,
    tt: float,
    mt: float,
    xt: Floats,
    *,
    a: float,
    d: float,
    s: float,
    beta: float,
    m_from: float,
) -> float:
    """PPE's rate density at one time, magnitude and place; zero before any past event."""
    total = 0.0
    for i in range(len(t)):
        if t[i] < tt - LAG_DAYS and m[i] >= m_from:
            r = chord_km(xt, xyz[i])
            total += a * (float(m[i]) - m_from) * ppe_spatial_kernel(r, d) + s
    if total == 0.0:
        return 0.0
    magnitude_density = beta * math.exp(-beta * (mt - M_TARGET))
    return magnitude_density * total / tt


def log_rate_ppe(
    t: Floats,
    m: Floats,
    xyz: Floats,
    tt: float,
    mt: float,
    xt: Floats,
    *,
    a: float,
    d: float,
    s: float,
    beta: float,
    m_from: float,
) -> float:
    """Natural log of PPE's rate density at one target.

    ``m_from`` is 7.45 for PPE and 5.95 for PPE-all: it chooses the events and is subtracted in
    their weight. The magnitude density always refers to 7.45.
    """
    rate = ppe_rate(t, m, xyz, tt, mt, xt, a=a, d=d, s=s, beta=beta, m_from=m_from)
    return math.log(rate) if rate > 0.0 else -math.inf


def integral_ppe(
    t: Floats,
    m: Floats,
    ts: float,
    te: float,
    *,
    a: float,
    d: float,
    s: float,
    m_from: float,
) -> float:
    """Expected number of M >= 7.45 on the whole sphere in ``[ts, te)``."""
    kernel_total = integrate_over_sphere(lambda r: ppe_spatial_kernel(r, d), d)
    floor_total = integrate_over_sphere(lambda r: s, EARTH_RADIUS_KM)
    total = 0.0
    for i in range(len(t)):
        if m[i] >= m_from:
            start = max(ts, float(t[i]) + LAG_DAYS)
            over_time = integrate(lambda time: 1.0 / time, start, te)
            total += (a * (float(m[i]) - m_from) * kernel_total + floor_total) * over_time
    return total


# --------------------------------------------------------------------------- EEPAS, transient part


def eepas_time_density(tau: float, m_i: float, aT: float) -> float:
    """Lognormal density of the delay, per day, with base-10 logs."""
    z = (math.log10(tau) - aT - B_T * m_i) / SIGMA_T
    return math.exp(-0.5 * z * z) / (tau * SIGMA_T * math.log(10.0) * math.sqrt(2.0 * math.pi))


def eepas_magnitude_density(magnitude: float, m_i: float, aM: float) -> float:
    """Normal density of the target's magnitude."""
    z = (magnitude - aM - B_M * m_i) / SIGMA_M
    return math.exp(-0.5 * z * z) / (SIGMA_M * math.sqrt(2.0 * math.pi))


def eepas_space_density(r: float, m_i: float, sigA: float, bA: float) -> float:
    """Two-dimensional normal density, per square kilometre."""
    variance = sigA * sigA * math.pow(10.0, bA * m_i)
    return math.exp(-r * r / (2.0 * variance)) / (2.0 * math.pi * variance)


def eepas_eta(m_i: float, aM: float, mu: float, beta_eep: float, mean_weight: float) -> float:
    """The factor that makes the sum return the Gutenberg-Richter law it was fed."""
    exponent = aM + (B_M - 1.0) * m_i + SIGMA_M * SIGMA_M * beta_eep / 2.0
    return B_M * (1.0 - mu) / mean_weight * math.exp(-beta_eep * exponent)


def eepas_delta(magnitude: float, aM: float, beta_eep: float) -> float:
    """Share of the precursors of ``magnitude`` that lie above the lower limit 5.95."""
    z = (magnitude - aM - B_M * M_MIN - SIGMA_M * SIGMA_M * beta_eep) / SIGMA_M
    return normal_cdf(z)


def rate_transient(
    t: Floats,
    m: Floats,
    xyz: Floats,
    tt: float,
    mt: float,
    xt: Floats,
    *,
    aM: float,
    aT: float,
    sigA: float,
    bA: float,
    mu: float,
    beta_eep: float,
    weights: Floats | None = None,
    mean_weight: float = 1.0,
) -> float:
    """EEPAS's transient rate density. The whole model is ``mu * background + this``."""
    total = 0.0
    for i in range(len(t)):
        if t[i] < tt - LAG_DAYS and m[i] >= M_MIN:
            m_i = float(m[i])
            weight = 1.0 if weights is None else float(weights[i])
            total += (
                weight
                * eepas_eta(m_i, aM, mu, beta_eep, mean_weight)
                * eepas_time_density(tt - float(t[i]), m_i, aT)
                * eepas_magnitude_density(mt, m_i, aM)
                * eepas_space_density(chord_km(xt, xyz[i]), m_i, sigA, bA)
            )
    return total / eepas_delta(mt, aM, beta_eep)


def integral_transient(
    t: Floats,
    m: Floats,
    ts: float,
    te: float,
    *,
    aM: float,
    aT: float,
    mu: float,
    beta_eep: float,
    weights: Floats | None = None,
    mean_weight: float = 1.0,
) -> float:
    """Expected number of M >= 7.45 in ``[ts, te)`` from the transient part.

    Space counts as one for every source, as the plan says. ``g / Delta`` has no closed form.
    """
    total = 0.0
    for i in range(len(t)):
        start = max(ts, float(t[i]) + LAG_DAYS)
        if m[i] < M_MIN or start >= te:
            continue
        m_i = float(m[i])

        # Over log10 of the delay, so that the peak is as wide for every source: dtau = tau ln10 du.
        def per_log_delay(u: float, m_i: float = m_i) -> float:
            tau = math.pow(10.0, u)
            return eepas_time_density(tau, m_i, aT) * tau * math.log(10.0)

        over_time = integrate(
            per_log_delay, math.log10(start - float(t[i])), math.log10(te - float(t[i]))
        )

        def per_magnitude(x: float, m_i: float = m_i) -> float:
            return eepas_magnitude_density(x, m_i, aM) / eepas_delta(x, aM, beta_eep)

        # No upper limit in the model; 12 standard deviations above the mean leave under 1e-32.
        middle = max(M_TARGET, aM + B_M * m_i)
        over_magnitude = integrate(per_magnitude, M_TARGET, middle)
        over_magnitude += integrate(per_magnitude, middle, middle + 12.0 * SIGMA_M)

        weight = 1.0 if weights is None else float(weights[i])
        total += weight * eepas_eta(m_i, aM, mu, beta_eep, mean_weight) * over_time * over_magnitude
    return total


# --------------------------------------------------------------------------- SMAP and LETAS


def truncated_kernel(r: float, z: float) -> float:
    """Power-law kernel, cut at 500 km of chord and renormalised to one."""
    if r >= KERNEL_CUT_KM:
        return 0.0
    q = ETAS_Q
    uncut = (q - 1.0) / (math.pi * z * z) * math.pow(1.0 + r * r / (z * z), -q)
    inside = 1.0 - math.pow(1.0 + KERNEL_CUT_KM**2 / (z * z), 1.0 - q)
    return uncut / inside


def omori_density(tau: float, p: float) -> float:
    """Normalised Omori density, per day; ``p`` must be above one."""
    c = ETAS_C_DAYS
    return float((p - 1.0) * c ** (p - 1.0) * (tau + c) ** (-p))


def etas_rate_595(
    t: Floats,
    m: Floats,
    xyz: Floats,
    tt: float,
    xt: Floats,
    *,
    A: float,
    D: float,
    S: float,
    kappa: float,
    alpha: float,
    p: float,
    z0: float,
) -> float:
    """Rate of all M >= 5.95 at one time and place, per day and square kilometre."""
    map_sum = 0.0
    trigger_sum = 0.0
    for i in range(len(t)):
        if t[i] < tt - LAG_DAYS and m[i] >= M_MIN:
            r = chord_km(xt, xyz[i])
            map_sum += A * truncated_kernel(r, D) + S
            if kappa != 0.0 and r < KERNEL_CUT_KM:
                above = float(m[i]) - M_MIN
                trigger_sum += (
                    kappa
                    * math.exp(alpha * above)
                    * omori_density(tt - float(t[i]), p)
                    * truncated_kernel(r, z0 * math.exp(ETAS_GAMMA * above))
                )
    if map_sum == 0.0:
        return trigger_sum
    return map_sum / tt + trigger_sum


def rate_etas(
    t: Floats,
    m: Floats,
    xyz: Floats,
    tt: float,
    mt: float,
    xt: Floats,
    *,
    A: float,
    D: float,
    S: float,
    kappa: float,
    alpha: float,
    p: float,
    z0: float,
    beta_eep: float,
) -> float:
    """LETAS's rate density at magnitude ``mt``; ``kappa = 0`` gives SMAP."""
    ground = etas_rate_595(t, m, xyz, tt, xt, A=A, D=D, S=S, kappa=kappa, alpha=alpha, p=p, z0=z0)
    return ground * beta_eep * math.exp(-beta_eep * (mt - M_MIN))


def etas_integral_595(
    t: Floats,
    m: Floats,
    ts: float,
    te: float,
    *,
    A: float,
    S: float,
    kappa: float,
    alpha: float,
    p: float,
) -> float:
    """Expected number of M >= 5.95 on the sphere in ``[ts, te)``.

    The kernels are normalised to one whatever their scale, so no scale is needed.
    """
    floor_total = integrate_over_sphere(lambda r: S, EARTH_RADIUS_KM)
    total = 0.0
    for i in range(len(t)):
        start = max(ts, float(t[i]) + LAG_DAYS)
        if m[i] < M_MIN or start >= te:
            continue
        total += (A + floor_total) * integrate(lambda time: 1.0 / time, start, te)
        if kappa != 0.0:
            productivity = kappa * math.exp(alpha * (float(m[i]) - M_MIN))
            total += productivity * integrate(
                lambda tau: omori_density(tau, p), start - float(t[i]), te - float(t[i])
            )
    return total


def integral_etas(
    t: Floats,
    m: Floats,
    ts: float,
    te: float,
    *,
    A: float,
    S: float,
    kappa: float,
    alpha: float,
    p: float,
    beta_eep: float,
) -> float:
    """Expected number of M >= 7.45 on the sphere in ``[ts, te)``."""
    everything = etas_integral_595(t, m, ts, te, A=A, S=S, kappa=kappa, alpha=alpha, p=p)
    return everything * math.exp(-beta_eep * (M_TARGET - M_MIN))


def etas_loglik_595(
    t: Floats,
    m: Floats,
    xyz: Floats,
    ts: float,
    te: float,
    *,
    A: float,
    D: float,
    S: float,
    kappa: float,
    alpha: float,
    p: float,
    z0: float,
) -> float:
    """Log likelihood of the places and times of all M >= 5.95 in ``[ts, te)``.

    The magnitude density is left out. A target outside every kernel, with ``S = 0``, gives
    minus infinity.
    """
    log_sum = 0.0
    for j in range(len(t)):
        if ts <= t[j] < te and m[j] >= M_MIN:
            rate = etas_rate_595(
                t, m, xyz, float(t[j]), xyz[j], A=A, D=D, S=S, kappa=kappa, alpha=alpha, p=p, z0=z0
            )
            if rate <= 0.0:
                return -math.inf
            log_sum += math.log(rate)
    return log_sum - etas_integral_595(t, m, ts, te, A=A, S=S, kappa=kappa, alpha=alpha, p=p)


# --------------------------------------------------------------------------- weights of EEPAS-W


def weights_w(
    t: Floats,
    m: Floats,
    xyz: Floats,
    *,
    a: float,
    d: float,
    s: float,
    beta: float,
    beta_eep: float,
) -> Floats:
    """Weight of every event: near one for an independent event, near zero for an aftershock.

    ``lambda0`` is the PPE density at the event, with the 50-day lag and with its magnitude law
    continued below 7.45. The sum over possible parents has no lag: it runs over every earlier
    event in the arrays. The time density is ``(p-1)/(tau+c)^p``, exactly as printed.

    Where ``lambda0`` is zero the weight is 0 if any earlier event is larger by 0.7 or more, at
    whatever distance, and 1 if none is.
    """
    weights = np.ones(len(t), dtype=np.float64)
    for i in range(len(t)):
        t_i = float(t[i])
        m_i = float(m[i])
        parents = 0
        aftershock_sum = 0.0
        for j in range(i):
            m_j = float(m[j])
            if m_i <= m_j - W_DELTA:
                parents += 1
                f2 = (W_P - 1.0) / (t_i - float(t[j]) + W_C_DAYS) ** W_P
                g2 = beta_eep * math.exp(-beta_eep * (m_i - m_j))
                variance = W_SIGMA_U**2 * math.pow(10.0, m_j)
                r = chord_km(xyz[i], xyz[j])
                h2 = math.exp(-r * r / (2.0 * variance)) / (2.0 * math.pi * variance)
                aftershock_sum += f2 * g2 * h2
        lambda0 = ppe_rate(t, m, xyz, t_i, m_i, xyz[i], a=a, d=d, s=s, beta=beta, m_from=M_TARGET)
        if lambda0 == 0.0:
            weights[i] = 0.0 if parents > 0 else 1.0
        else:
            weights[i] = W_NU * lambda0 / (W_NU * lambda0 + W_KAPPA * aftershock_sum)
    return weights

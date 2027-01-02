"""SYNTHETIC catalogues from a made-up law. It says nothing about real earthquakes.

Events come from a steady background and from aftershocks of earlier events, which follow the
usual Omori decay ``((p-1)/c)(1 + u/c)**-p``. Magnitudes are Gutenberg-Richter with b = 1 and do
not depend on the past. What is unusual is how the mean number of direct aftershocks depends on
the magnitude of the parent: see ``SAYS`` and ``mean_children``.
"""

import math

import numpy as np

BINS, SMALLEST, STEP = 50, 2.5, 0.1
BACKGROUND = 0.2
"""Background events a day."""
BRANCHING = 0.6
"""Direct aftershocks an event, averaged over all magnitudes."""
THRESHOLD = 10
"""The first magnitude bin (M 3.5) whose events have aftershocks at all."""
ALPHA = 1.3
"""Growth of the number of aftershocks with magnitude above the threshold, natural log a unit."""
DELAY, POWER = 0.01, 1.2
"""Omori c in days and p, the same for every event."""

SAYS = (
    "Events smaller than magnitude 3.5 have no aftershocks at all; from 3.5 up the number of "
    "aftershocks grows with magnitude as in ETAS, and everything else is plain ETAS."
)

ABOVE = STEP * np.arange(BINS, dtype=np.float64)
SHARES = np.exp(-math.log(10.0) * ABOVE)
SHARES /= SHARES.sum()


def mean_children():
    """Mean number of direct aftershocks for each magnitude bin."""
    size = np.where(np.arange(BINS) >= THRESHOLD, np.exp(ALPHA * ABOVE), 0.0)
    return BRANCHING * size / (SHARES @ size)


def draw(rng, wanted):
    """The first ``wanted`` events of a catalogue that begins empty on day 0."""
    mean = mean_children()
    days = 5.0 * wanted * (1.0 - BRANCHING) / BACKGROUND + 2000.0
    while True:
        t = rng.random(rng.poisson(BACKGROUND * days)) * days
        rows = []
        while t.size:
            k = rng.choice(BINS, size=t.size, p=SHARES).astype(np.int64)
            rows.append((t, k))
            source = np.repeat(np.arange(t.size), rng.poisson(mean[k]))
            share = 1.0 - rng.random(source.size)
            t = t[source] + DELAY * np.expm1(-np.log(share) / (POWER - 1.0))
            t = t[t < days]
        t = np.concatenate([r[0] for r in rows])
        k = np.concatenate([r[1] for r in rows])
        order = np.argsort(t, kind="stable")[:wanted]
        t, k = t[order], k[order]
        if t.size == wanted and np.all(np.diff(t) > 0.0) and t[0] > 0.0:
            return t.astype(np.float64), k.astype(np.int64), None
        days *= 2.0


def _both(times, bins, first):
    """Rate just before each event from ``first`` on, and its integral over the wait before it."""
    times = np.asarray(times, dtype=np.float64)
    bins = np.asarray(bins, dtype=np.int64)
    mean = mean_children()[bins]
    ends = times[first:]
    starts = times[first - 1 : -1] if first else np.concatenate(([0.0], times[:-1]))
    rate = np.full(ends.size, BACKGROUND)
    whole = BACKGROUND * (ends - starts)
    parents = np.flatnonzero(mean > 0.0)
    tp, kp = times[parents], mean[parents]
    step = 400
    for a in range(0, ends.size, step):
        e, s = ends[a : a + step, None], starts[a : a + step, None]
        live = tp[: np.searchsorted(tp, e[-1, 0], side="left")]
        weight = kp[: live.size]
        late = np.log1p(np.maximum(e - live, 0.0) / DELAY)
        early = np.log1p(np.maximum(s - live, 0.0) / DELAY)
        before_end = live < e
        before_start = live <= s
        kept_late = np.exp(-(POWER - 1.0) * late)
        kept_early = np.exp(-(POWER - 1.0) * early)
        density = (POWER - 1.0) / DELAY * np.exp(-POWER * late)
        rate[a : a + step] += (before_end * density) @ weight
        whole[a : a + step] += (before_start * (kept_early - kept_late)) @ weight
    return rate, whole


def log_density(times, bins, hidden, first):
    """Exact log density of the waits of events ``first``, ``first + 1``, ... given all before."""
    rate, whole = _both(times, bins, first)
    return np.log(rate) - whole


def integrals(times, bins, hidden, first):
    """The integral of the true rate over each of those waits."""
    return _both(times, bins, first)[1]

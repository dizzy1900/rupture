import math

import numpy as np

BACKGROUND_FACTOR = globals().get("BACKGROUND_FACTOR", 1.0)

SAYS = (
    "ETAS in time, in which a few events have enormous numbers of aftershocks and most have almost "
    "none, and aftershocks come after a day or more and are soon over."
)
KIND = "lot"
OUTSIDE = (
    "The logarithm of each event's own factor has standard deviation 2.5 (range 0.3 to 1.5), c is "
    "2 days (range 0.001 to 0.1) and p is 2.5 (range 1.05 to 1.45)."
)

BINS = 50
ABOVE = 0.1 * np.arange(BINS)
BACKGROUND = 0.3 * BACKGROUND_FACTOR
BRANCHING, ALPHA, DELAY, POWER, SPREAD = 0.6, 0.9, 2.0, 2.5, 2.5


def _shares():
    s = 10.0 ** -ABOVE
    return s / s.sum()


SHARES = _shares()
_size = np.exp(ALPHA * ABOVE)
MEAN = BRANCHING * _size / (SHARES @ _size)  # mean number of direct aftershocks, each bin


def _triggered(times, amount, first):
    """Triggered rate at each event from ``first`` on, and its integral over the wait before it.

    Exact: a sum over all earlier events. ``amount`` is each event's mean number of aftershocks.
    """
    n = times.size
    rate, whole = np.zeros(n - first), np.zeros(n - first)
    for lo in range(max(first, 1), n, 128):
        hi = min(lo + 128, n)
        age = times[lo - 1 : hi, None] - times[None, : hi - 1]
        past = age >= 0.0  # row r is event lo-1+r; its own column has age 0 and survival 1
        since = 1.0 + np.where(past, age, 0.0) / DELAY
        left = np.exp((1.0 - POWER) * np.log(since))
        rows = np.arange(lo, hi)
        before = np.arange(hi - 1)[None, :] < rows[:, None]
        here = np.where(before, amount[: hi - 1], 0.0)
        rate[lo - first : hi - first] = (
            (here * left[1:] / since[1:]).sum(axis=1) * (POWER - 1.0) / DELAY
        )
        whole[lo - first : hi - first] = (here * (left[:-1] - left[1:])).sum(axis=1)
    return rate, whole


def _factors(rng, size):
    return np.exp(SPREAD * rng.standard_normal(size) - 0.5 * SPREAD**2)


def _told(factors):
    return factors


def _amount(bins, hidden):
    return MEAN[bins] * hidden


def draw(rng, wanted):
    # Whole families of the background events of one stretch of days after another. Every event up
    # to the end of the last stretch is then known, so the first ``wanted`` of them are exact.
    days = max(0.6 * wanted * (1.0 - BRANCHING) / BACKGROUND, 10.0)
    rows, end = [], 0.0
    while True:
        t = end + days * (1.0 - rng.random(rng.poisson(BACKGROUND * days)))
        end += days
        while t.size:
            k = rng.choice(BINS, size=t.size, p=SHARES).astype(np.int64)
            f = _factors(rng, t.size)
            rows.append((t, k, f))
            source = np.repeat(np.arange(t.size), rng.poisson(f * MEAN[k]))
            share = 1.0 - rng.random(source.size)
            t = t[source] + DELAY * np.expm1(-np.log(share) / (POWER - 1.0))
        if rows and sum(int((r[0] <= end).sum()) for r in rows) >= wanted:
            break
    t, k, f = (np.concatenate(c) for c in zip(*rows))
    order = np.argsort(t, kind="stable")[:wanted]
    t, k, f = t[order], k[order], f[order]
    for i in np.flatnonzero(np.diff(t) <= 0.0) + 1:  # ties of rounding, if ever
        t[i] = np.nextafter(t[i - 1], np.inf)
    return t, k, _told(f)


def _parts(times, bins, hidden, first):
    times = np.asarray(times, dtype=np.float64)
    rate, whole = _triggered(times, _amount(bins, hidden), first)
    gap = np.diff(times, prepend=0.0)[first:]
    return BACKGROUND + rate, BACKGROUND * gap + whole


def integrals(times, bins, hidden, first):
    return _parts(times, bins, hidden, first)[1]


def log_density(times, bins, hidden, first):
    rate, whole = _parts(times, bins, hidden, first)
    return np.log(rate) - whole

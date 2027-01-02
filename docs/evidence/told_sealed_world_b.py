import heapq
import math

import numpy as np

BACKGROUND_FACTOR = globals().get("BACKGROUND_FACTOR", 1.0)

SAYS = (
    "Events use up a store that fills steadily: every event, and a large one far more, lowers the "
    "background rate, which then climbs back exponentially as the store refills. Ordinary "
    "aftershocks come on top."
)
KIND = "kind"
OUTSIDE = (
    "The background is not constant: it is held back by past events (a stress-release law), and "
    "nothing in the table lets an event make later events less likely."
)

BINS = 50
ABOVE = 0.1 * np.arange(BINS)
BACKGROUND = 0.4 * BACKGROUND_FACTOR  # long-run mean of the background rate, events a day
BRANCHING, ALPHA, DELAY, POWER = 0.4, 1.3, 0.01, 1.2
STRENGTH = 0.3  # mean fall of the logarithm of the background rate at an event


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


_drop = 10.0 ** (0.5 * ABOVE)
DROP = STRENGTH * _drop / (SHARES @ _drop)
# The logarithm climbs at the speed that balances the falls when the background averages BACKGROUND.
CLIMB = BACKGROUND * STRENGTH / (1.0 - BRANCHING)


def draw(rng, wanted):
    times, bins = np.empty(wanted), np.empty(wanted, dtype=np.int64)
    kinds = rng.choice(BINS, size=wanted, p=SHARES).astype(np.int64)
    now, level, waiting = 0.0, 0.0, []
    for i in range(wanted):
        # Background wait by inverting its integral. Redrawing after every event is exact.
        need = rng.standard_exponential() * CLIMB / BACKGROUND
        at = now + np.logaddexp(0.0, math.log(need) - level) / CLIMB
        if waiting and waiting[0] < at:
            at = heapq.heappop(waiting)
        at = float(at) if at > now else math.nextafter(now, math.inf)
        k = int(kinds[i])
        level += CLIMB * (at - now) - DROP[k]
        now = at
        times[i], bins[i] = at, k
        share = 1.0 - rng.random(rng.poisson(MEAN[k]))
        for child in at + DELAY * np.expm1(-np.log(share) / (POWER - 1.0)):
            heapq.heappush(waiting, float(child))
    return times, bins, None


def _parts(times, bins, hidden, first):
    times = np.asarray(times, dtype=np.float64)
    rate, whole = _triggered(times, MEAN[bins], first)
    used = np.concatenate(([0.0], np.cumsum(DROP[bins])[:-1]))
    start = np.concatenate(([0.0], times[:-1]))
    before = BACKGROUND * np.exp(CLIMB * start - used)
    at = BACKGROUND * np.exp(CLIMB * times - used)
    return at[first:] + rate, ((at - before) / CLIMB)[first:] + whole


def integrals(times, bins, hidden, first):
    return _parts(times, bins, hidden, first)[1]


def log_density(times, bins, hidden, first):
    rate, whole = _parts(times, bins, hidden, first)
    return np.log(rate) - whole

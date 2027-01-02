"""Arithmetic behind docs/WHERE_IT_CAN_BE_SEEN.md: what an exact test on independent cases sees.

Run: ``uv run python docs/evidence/where_it_can_be_seen_power.py``. It rewrites
where_it_can_be_seen_power.json beside it. Plan, changes C1 to C6, formulas G1 to G5 and marks
W1 to W5: experiments/_where-it-can-be-seen/plan.md, committed before this file. F1 to F6 are
imported from programme_power.py and not copied. Inputs are published values, each named in
INPUTS with its source. No earthquake row is read.
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

from scipy import optimize, stats

HERE = Path(__file__).resolve().parent
ALPHA = 0.025
POWER = 0.80


def _review() -> ModuleType:
    spec = importlib.util.spec_from_file_location("programme_power", HERE / "programme_power.py")
    if spec is None or spec.loader is None:
        raise ImportError("programme_power.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


REVIEW = _review()


# ---- the formulas --------------------------------------------------------------------------------
def critical_count(n: int, p0: float, alpha: float = ALPHA) -> int:
    """Smallest k with P(X >= k) <= alpha for X ~ Binomial(n, p0); n + 1 if there is none."""
    for k in range(n + 2):
        if stats.binom.sf(k - 1, n, p0) <= alpha:
            return k
    return n + 1


def share_power(n: int, p1: float, p0: float, alpha: float = ALPHA) -> float:
    """G2: exact power of the one-sided binomial test, n cases, true share p1, reference p0."""
    k = critical_count(n, p0, alpha)
    return float(stats.binom.sf(k - 1, n, p1)) if k <= n else 0.0


def share_size(n: int, p0: float, alpha: float = ALPHA) -> float:
    """True chance of a false yes of the same test (at most alpha)."""
    return share_power(n, p0, p0, alpha)


def smallest_share(n: int, p0: float, alpha: float = ALPHA, power: float = POWER) -> float | None:
    """G2 turned round: smallest true share the test finds with the stated power."""
    if share_power(n, 1.0, p0, alpha) < power:
        return None
    return float(optimize.brentq(lambda p: share_power(n, p, p0, alpha) - power, p0, 1.0))


def sign_power(n: int, p: float, alpha: float = ALPHA) -> float:
    """G1: the sign test on n independent cases, each won with probability p (one half if not)."""
    return share_power(n, p, 0.5, alpha)


def cases_for_share(
    p1: float, p0: float, alpha: float = ALPHA, power: float = POWER, limit: int = 200_000
) -> int | None:
    """Smallest n from which G2 keeps the stated power for every larger n up to n + 50."""
    if p1 <= p0:
        return None
    guess = ((stats.norm.isf(alpha) + stats.norm.ppf(power)) ** 2) / (2 * (p1 - p0) ** 2)
    n = max(1, int(guess / 8))
    while n < limit:
        if all(share_power(m, p1, p0, alpha) >= power for m in range(n, n + 50)):
            return n
        n += 1
    return None


def upper_limit(x: int, n: int, alpha: float = ALPHA) -> float:
    """Clopper-Pearson one-sided upper limit on a share after x hits in n."""
    return 1.0 if x >= n else float(stats.beta.ppf(1 - alpha, x + 1, n - x))


def limit_below(n: int, truth: float, value: float, alpha: float = ALPHA) -> float:
    """G3: chance that the upper limit lies below ``value`` when the true share is ``truth``."""
    good = [x for x in range(n + 1) if upper_limit(x, n, alpha) < value]
    return float(sum(stats.binom.pmf(x, n, truth) for x in good))


def cases_for_limit(
    truth: float, value: float, alpha: float = ALPHA, power: float = POWER, limit: int = 200_000
) -> int | None:
    """Smallest n from which G3 keeps the stated chance for every larger n up to n + 50."""
    if value <= truth:
        return None
    n = 1
    while n < limit:
        if all(limit_below(m, truth, value, alpha) >= power for m in range(n, n + 50)):
            return n
        n += 1
    return None


def effective_cases(n: float, group: float, rho: float) -> float:
    """G4: n cases in groups of ``group`` with correlation rho inside a group."""
    return n / (1 + (group - 1) * rho)


def cases_for_mean(gain: float, sd: float, alpha: float = ALPHA, power: float = POWER) -> float:
    """G5: cases needed for a paired mean gain with standard deviation sd (not exact)."""
    return float(((stats.norm.isf(alpha) + stats.norm.ppf(power)) * sd / gain) ** 2)


def shrunk(excess: float, lower: float | None = None) -> float:
    """C2: the smaller of half the published excess and a printed lower end."""
    return min(excess / 2, lower) if lower is not None else excess / 2


# ---- the marks -----------------------------------------------------------------------------------
def _direct_power(n: int, p: float, k: int) -> float:
    return sum(math.comb(n, x) * p**x * (1 - p) ** (n - x) for x in range(k, n + 1))


def marks() -> dict[str, Any]:
    tau = 0.20352685
    found = smallest_share(150, tau)
    gain = None if found is None else found / tau
    w2_error, w2_size = 0.0, 0.0
    for n in (5, 20, 60):
        k = critical_count(n, 0.5)
        for p in (0.5, 0.65, 0.8):
            w2_error = max(w2_error, abs(sign_power(n, p) - _direct_power(n, p, k)))
        w2_size = max(w2_size, _direct_power(n, 0.5, k))
    w3_error = 0.0
    for n, truth, value in ((8, 0.1, 0.6), (30, 0.2, 0.45), (100, 0.5, 0.65)):
        # direct search: the largest x whose exact lower-tail probability at ``value`` is <= alpha
        best = -1
        for x in range(n + 1):
            if stats.binom.cdf(x, n, value) <= ALPHA:
                best = x
        direct = float(stats.binom.cdf(best, n, truth)) if best >= 0 else 0.0
        w3_error = max(w3_error, abs(limit_below(n, truth, value) - direct))
    fisher = REVIEW.fisher_power(8, 80, 0.5, 0.07)
    return {
        "W1": {"gain": gain, "pass": bool(gain is not None and abs(gain - 1.482) <= 0.005)},
        "W2": {
            "largest_error": w2_error,
            "largest_size": w2_size,
            "pass": bool(w2_error < 1e-12 and w2_size <= ALPHA),
        },
        "W3": {"largest_error": w3_error, "pass": bool(w3_error < 1e-9)},
        "W4": {
            "at_0": effective_cases(120, 6, 0.0),
            "at_1": effective_cases(120, 6, 1.0),
            "pass": bool(
                effective_cases(120, 6, 0.0) == 120 and effective_cases(120, 6, 1.0) == 20
            ),
        },
        "W5": {"power": fisher, "pass": bool(abs(fisher - 0.74) <= 0.01)},
    }


# ---- what goes in --------------------------------------------------------------------------------
# Every number is published; the comment says where. "assumed" marks what is not in print.
INPUTS: dict[str, Any] = {
    # K1, GEAR1 against smoothed seismicity (KJSS): Bayona et al. 2021, GJI 224, Table 3:
    # 0.14 nats an event, interval 0.09 to 0.22, on 651 events of 2014 to 2019. "kept" is assumed:
    # the share of the gain that a two-way split of the map keeps; nobody has printed it.
    "K1": {"gain": 0.14, "lower": 0.09, "events": 651, "kept": [1.0, 0.5, 0.25, 0.1]},
    # K2, the rest of the world after a large earthquake. Zhang et al. 2024 (arXiv 2310.02560):
    # 0.194 of M >= 7.5 sources are followed by a remote count below the 10 % quantile.
    # Yearly numbers: the USGS long-term averages (M 5 to 5.9, 6 to 6.9, 7 to 7.9, 8 and above).
    # "scatter" is assumed: how much more the count in a window varies than a Poisson count.
    "K2": {
        "share": 0.194,
        "reference": 0.10,
        "per_year": [1319, 134, 15, 1],
        "window_days": 3,
        "ratio": 1.15,
        "scatter": [1.0, 3.0, 10.0],
    },
    # K3, escalation in a recognised cluster. Nishikawa 2017 (thesis): 453 swarms, 332 of them
    # clustered in time, 206 and 94 at stricter detection levels. Thresholds: the searcher's,
    # a factor of 1.5 to 2 in the odds.
    "K3": {"clusters": [94, 206, 332], "shares": [0.60, 0.65, 0.67]},
    # K4, the chance of an equal or larger earthquake. Reasenberg 1999: worldwide rates exceed
    # the generic Californian model "by a factor of approximately 2". The forecast chance itself,
    # 3 to 7 %, is a searcher's arithmetic from the 2016 table: assumed.
    "K4": {"chance": [0.03, 0.05, 0.07], "factor": 2.0},
    # K4b, productivity by region. Page et al. 2016 as copied in this repository: oceanic classes
    # lie 0.55 to 0.75 in log10 below subduction and continental ones, about one spread between
    # sequences (0.60 to 0.68).
    "K4b": {"contrast_in_spreads": 1.0},
    # K5, the largest earthquake still to come in an injection sequence. Verdon & Eisner 2024
    # call a miss of 0.5 magnitude units significant; Li et al. 2026 kept 38 sequences, 19 of
    # them with more than 600 events. b = 1 is assumed.
    "K5": {"units": [0.5, 0.25], "sequences": [19, 38], "b": 1.0},
    # K6, aftershocks toward past seismicity. The share on the test's scale is the searcher's
    # guess (0.70 to 0.75, shrunk 0.60 to 0.63): assumed, nothing in print.
    "K6": {"shares": [0.60, 0.625, 0.70]},
}


def _kl_half(p: float) -> float:
    """Nats an event that a two-way split with share p holds over an even split."""
    return p * math.log(2 * p) + (1 - p) * math.log(2 * (1 - p))


def share_for_nats(nats: float) -> float:
    """The share above one half whose split holds ``nats`` an event over an even split."""
    return float(optimize.brentq(lambda p: _kl_half(p) - nats, 0.5, 1 - 1e-12))


def below_median(units: float, b: float) -> float:
    """Chance that the largest of many falls below the plain law's median, if the law
    overestimates it by ``units`` magnitude units."""
    return float(0.5 ** (10 ** (-b * units)))


def units_for_share(p: float, b: float) -> float:
    return float(-math.log10(math.log(p) / math.log(0.5)) / b)


def windows_for_ratio(ratio: float, mean: float, scatter: float) -> float:
    """G5 for a count: windows needed to see a rate ratio, the count varying ``scatter`` times
    as much as a Poisson count of the same mean."""
    return cases_for_mean(math.log(ratio), math.sqrt(scatter / mean))


def results() -> dict[str, Any]:
    i = INPUTS
    out: dict[str, Any] = {"total_nats": REVIEW.total_nats()}

    k1 = i["K1"]
    low = shrunk(k1["gain"], k1["lower"])
    out["K1"] = {
        "shrunk_gain": low,
        "best_case_events": {
            str(g): REVIEW.total_nats() / g for g in (k1["gain"], k1["lower"], low)
        },
        "split": {
            str(kept): {
                str(g): {
                    "share": share_for_nats(kept * g),
                    "cases": cases_for_share(share_for_nats(kept * g), 0.5),
                }
                for g in (k1["gain"], low)
            }
            for kept in k1["kept"]
        },
    }

    k2 = i["K2"]
    half = k2["reference"] + (k2["share"] - k2["reference"]) / 2
    mean = sum(k2["per_year"]) / 365.25 * k2["window_days"]
    out["K2"] = {
        "shrunk_share": half,
        "cases_published": cases_for_share(k2["share"], k2["reference"]),
        "cases_shrunk": cases_for_share(half, k2["reference"]),
        "cases_for_a_no": cases_for_limit(k2["reference"], k2["share"]),
        "power_at": {
            str(n): share_power(n, k2["share"], k2["reference"]) for n in (15, 20, 100, 150)
        },
        "mean_count_in_window": mean,
        "windows_for_ratio": {
            str(f): windows_for_ratio(k2["ratio"], mean, f) for f in k2["scatter"]
        },
    }

    k3 = i["K3"]
    out["K3"] = {
        "smallest_share": {str(n): smallest_share(n, 0.5) for n in k3["clusters"]},
        "cases": {str(p): cases_for_share(p, 0.5) for p in k3["shares"]},
        "cases_for_a_no": {str(p): cases_for_limit(0.5, p) for p in k3["shares"]},
    }

    k4 = i["K4"]
    root = math.sqrt(k4["factor"])
    out["K4"] = {
        "shrunk_factor": root,
        "cases_published": {str(c): cases_for_share(k4["factor"] * c, c) for c in k4["chance"]},
        "cases_shrunk": {str(c): cases_for_share(root * c, c) for c in k4["chance"]},
        "cases_for_a_no": {str(c): cases_for_limit(c, k4["factor"] * c) for c in k4["chance"]},
    }
    d = i["K4b"]["contrast_in_spreads"]
    out["K4b"] = {
        "each_group_published": 2 * cases_for_mean(d, 1.0),
        "each_group_shrunk": 2 * cases_for_mean(d / 2, 1.0),
    }

    k5 = i["K5"]
    out["K5"] = {
        "share_below_median": {str(u): below_median(u, k5["b"]) for u in k5["units"]},
        "cases": {str(u): cases_for_share(below_median(u, k5["b"]), 0.5) for u in k5["units"]},
        "units_seen": {
            str(n): units_for_share(found, k5["b"])
            for n in k5["sequences"]
            if (found := smallest_share(n, 0.5)) is not None
        },
        "cases_for_a_no": cases_for_limit(0.5, below_median(k5["units"][0], k5["b"])),
    }

    out["K6"] = {"cases": {str(p): cases_for_share(p, 0.5) for p in i["K6"]["shares"]}}
    out["G4_example"] = {
        "events": i["K1"]["events"],
        "groups_of_2_rho_0.5": effective_cases(i["K1"]["events"], 2, 0.5),
        "one_per_group_of_2": effective_cases(i["K1"]["events"], 2, 1.0),
    }
    return out


def main() -> None:
    record = {"marks": marks(), "inputs": INPUTS, "results": results()}
    text = json.dumps(record, indent=1, default=float)
    (HERE / "where_it_can_be_seen_power.json").write_text(text + "\n", encoding="utf-8")
    sys.stdout.write(text + "\n")


if __name__ == "__main__":
    main()

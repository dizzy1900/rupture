"""Arithmetic behind docs/PROGRAMME_REVIEW.md: what a track could find and what a test needs.

Run: ``uv run python docs/evidence/programme_power.py``. It rewrites programme_power.json beside it.
Plan, formulas F1 to F6 and marks M1 to M4: experiments/_programme-review/plan.md, committed first.
Inputs are published values and committed counts, each named in INPUTS. No earthquake row is read.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from scipy import integrate, optimize, special, stats

HERE = Path(__file__).resolve().parent
ALPHA = 0.025
POWER = 0.80


# ---- the formulas --------------------------------------------------------------------------------
def total_nats(alpha: float = ALPHA, power: float = POWER) -> float:
    """F1: evidence in nats the best possible test needs, (z_a + z_b)^2 / 2."""
    return float((stats.norm.isf(alpha) + stats.norm.ppf(power)) ** 2 / 2)


def best_case_power(nats: float, alpha: float = ALPHA) -> float:
    """F1 turned round: chance that the best possible test finds a gain worth ``nats`` in all."""
    return float(stats.norm.cdf(math.sqrt(2 * nats) - stats.norm.isf(alpha)))


def smallest_gain(n: int, tau: float, alpha: float = ALPHA, power: float = POWER) -> float | None:
    """F2: smallest probability gain G an exact binomial test finds, or None if none can be."""
    k = int(stats.binom.isf(alpha, n, tau)) + 1  # P(X >= k) <= alpha
    if k > n:
        return None
    p1 = float(special.betaincinv(k, n - k + 1, power))  # P(X >= k | p1) = power
    return p1 / tau


def fisher_power(n1: int, n0: int, p1: float, p0: float, alpha: float = ALPHA) -> float:
    """F3: exact power of the one-sided Fisher test, n1 cases against n0 controls."""
    x1, x0 = np.arange(n1 + 1), np.arange(n0 + 1)
    hits = x1[:, None] + x0[None, :]
    p_value = stats.hypergeom.sf(x1[:, None] - 1, n1 + n0, hits, n1)
    weight = stats.binom.pmf(x1, n1, p1)[:, None] * stats.binom.pmf(x0, n0, p0)[None, :]
    return float(weight[p_value <= alpha].sum())


def auc_se(auc: float, n1: int, n0: int) -> float:
    q1, q2 = auc / (2 - auc), 2 * auc**2 / (1 + auc)
    var = auc * (1 - auc) + (n1 - 1) * (q1 - auc**2) + (n0 - 1) * (q2 - auc**2)
    return math.sqrt(var / (n1 * n0))


def smallest_auc(n1: int, n0: int, alpha: float = ALPHA, power: float = POWER) -> float:
    """F4: smallest AUC told from 0.5 (Hanley and McNeil 1982)."""
    za, zb = stats.norm.isf(alpha), stats.norm.ppf(power)
    return float(
        optimize.brentq(
            lambda a: a - 0.5 - za * auc_se(0.5, n1, n0) - zb * auc_se(a, n1, n0), 0.5, 0.9999
        )
    )


def units_needed(units: float, detects: float, wanted: float) -> float:
    """F5: units needed to detect ``wanted`` when ``units`` detect ``detects``."""
    return units * (detects / wanted) ** 2


def clock_information(cv: float, law: str) -> float:
    """F6: nats per event a renewal law of coefficient of variation cv holds over Poisson."""
    if law == "gamma":
        k = 1 / cv**2
        dist = stats.gamma(k, scale=1 / k)
    else:
        s = math.sqrt(math.log(1 + cv**2))
        dist = stats.lognorm(s, scale=math.exp(-(s**2) / 2))
    lo, hi = dist.ppf(1e-13), dist.isf(1e-13)
    value, _ = integrate.quad(
        lambda t: dist.pdf(t) * (dist.logpdf(t) + t), lo, hi, limit=400, epsabs=1e-10
    )
    return float(value)


def gamma_closed_form(cv: float) -> float:
    k = 1 / cv**2
    return float(math.log(k) - special.gammaln(k) + (k - 1) * special.digamma(k) - k + 1)


def moment_to_mw(moment_nm: float) -> float:
    return (math.log10(moment_nm) - 9.1) / 1.5


def mw_to_moment(mw: float) -> float:
    return float(10 ** (1.5 * mw + 9.1))


# ---- the marks -----------------------------------------------------------------------------------
def marks() -> dict[str, Any]:
    g1, g2 = smallest_gain(65, 0.210), smallest_gain(150, 0.204)
    g3 = smallest_gain(150, 0.20352685)  # the experiment's own fraction; added after M1 failed
    if g1 is None or g2 is None or g3 is None:
        raise ArithmeticError
    clock_error = max(
        abs(clock_information(c, "gamma") - gamma_closed_form(c)) for c in (0.3, 0.5, 1.0)
    )
    at_one = abs(clock_information(1.0, "gamma"))
    worst = 0.0
    for n in (10, 100, 1000):  # unit normals d apart: gain d^2 / 2, z-test on n units
        d = (stats.norm.isf(ALPHA) + stats.norm.ppf(POWER)) / math.sqrt(n)
        crit = stats.norm.isf(ALPHA) / math.sqrt(n)
        found = float(stats.norm.sf(crit, loc=d, scale=1 / math.sqrt(n)))
        worst = max(worst, abs(n * d**2 / 2 / total_nats() - 1), abs(found / POWER - 1))
    years = [w * 30 / 365.25 for w in (7400, 8700)]
    mw = moment_to_mw(3.9e18)
    return {
        "M1": {
            "gains": [g1, g2],
            "second_gain_at_unrounded_fraction_added_later": g3,
            "pass": bool(abs(g1 - 1.75) <= 0.02 and abs(g2 - 1.48) <= 0.02),
        },
        "M2": {
            "largest_error": clock_error,
            "at_cv_1": at_one,
            "pass": bool(clock_error < 1e-6 and at_one < 1e-6),
        },
        "M3": {"largest_relative_error": worst, "pass": bool(worst < 0.01)},
        "M4": {
            "years": years,
            "mw": mw,
            "pass": bool(
                abs(years[0] / 600 - 1) < 0.02
                and abs(years[1] / 710 - 1) < 0.02
                and abs(mw - 6.3) <= 0.05
            ),
        },
    }


# ---- what goes in --------------------------------------------------------------------------------
# Every number is published or committed; the comment says where. "judgement" marks a guess.
INPUTS: dict[str, Any] = {
    # RELEASE_STATUS, Past vintages from ComCat: smallest delta one replay could see; T1's margin
    "T1": {"detects": {"nepal": 0.82, "turkiye": 2.59}, "margin": 0.10},
    # Mizrahi et al. 2021 (arXiv:2105.00888): 0.97 nats a window, 244 windows; 49,246 nats at 5.62
    "T2": {"nats_per_window": 0.97, "windows": 244, "events": 49246 / 5.62},
    # GNSS_PRECURSOR_PROTOCOL section 3: five events; Mw found at the 1 % level, best and worst case
    "T4": {
        "events": 5,
        "eligible": 7,
        "years": 2.9,
        "mw_1pc": [6.48, 6.54],
        "claimed_nm": 3.9e18,
        "floor_nm": 3.2e17,
    },
    # FORECASTER_DESIGN_2 sections 4 and 5: sequences, scored events each, gain an event
    "T5_adapt": {"sequences": 42, "events_each": [22, 29], "gain": [0.009, 0.018]},
    # ADR-0101 part A: gain passed half the time at the middle standard error; published ceilings
    "T5_filter": {"needs": 0.042, "ceiling": [0.014, 0.022]},
    # Koyama & Nishikawa 2025 preprint: counts; it prints 2.08 % where 144/7200 is 2.00 %
    "T6": {"large": [9, 240], "ordinary": [144, 7200], "years": 25},
    # SLOW_SLIP_FEASIBILITY sections 1 and 3: episodes needed, that clock's cycle in days; in hand
    "T7": {"needs": [[29, 441], [46, 409]], "have": [3, 6]},
    # ROADMAP T9: held-out sequences; background windows are cheap (judgement: 1,000)
    "T9": {"sequences": [20, 40], "background": 1000},
    # Lippiello et al. 2025 abstract: 10 of 11 foreshocks and 4 of 57 others flagged
    "Q": {"hit": [10, 11], "false": [4, 57], "share_foreshocks": [0.05, 0.10]},
    # The same paper also prints 7 of 64, the count of an earlier conference version
    "Q_other_false": [7, 64],
    # Added after the orderings were judged, from the open full text on HAL (hal-05773262):
    # 11 foreshocks kept from a worldwide search of 2011 to 2024
    "Q_yield": {"foreshocks": 11, "years": 14},
    # RESEARCH_LANDSCAPE 3.10, Nakatani 2020: probability gain mostly about 2, p near 0.05
    "non_seismic": {"gain": 2.0, "alarm_share": 0.05},
    # Okada, Uchida & Aoki 2012 table: nats over Poisson, forecasts, mean CV; Rubinstein CV
    "repeaters": {"nats": 34.5, "forecasts": 365, "cv": [0.30, 0.47]},
    # McGuire 2008: CV and pairs; repeats since 2008 are a judgement, not a count
    "transform": {"cv": 0.2, "pairs": 16, "since_2008": [15, 24]},
    # Sornette & Petrillo 2026 preprint: nats over GR; over a smooth law, before and after cuts
    "magnitude": {"over_gr": [84.73, 9568], "over_smooth": [24.84, 9568], "after_cuts": 7.55},
    # Rastin & Rhoades 2026: gain an earthquake over seismicity plus strain; test targets
    "eepas": {"gain": [0.37, 0.43], "targets": 19},
}


def rate_nats(cases: tuple[int, int], base: float) -> float:
    """Best evidence in nats that a share cases[0]/cases[1] holds against a known base share."""
    k, n = cases
    p = k / n
    return k * math.log(p / base) + (n - k) * math.log((1 - p) / (1 - base))


def events_for_ratio(base: float, ratio: float) -> int:
    """Events from which an exact test of share ratio*base against base keeps 80 % power."""
    last_bad = 0
    for n in range(20, 20000, 10):
        k = int(stats.binom.isf(ALPHA, n, base)) + 1
        if stats.binom.sf(k - 1, n, ratio * base) < POWER:
            last_bad = n
        elif n - last_bad > 1000:
            break
    return last_bad + 10


def smallest_ratio_fisher(n1: int, n0: int, base: float) -> float:
    """Smallest ratio of shares the two-group test finds with POWER, the control share estimated."""
    x0 = np.arange(int(stats.binom.ppf(1e-7, n0, base)), int(stats.binom.isf(1e-7, n0, base)) + 1)
    x1 = np.arange(n1 // 4 + 1)  # shares near a quarter are far above any ratio asked for here
    rejects = stats.hypergeom.sf(x1[:, None] - 1, n1 + n0, x1[:, None] + x0, n1) <= ALPHA
    chance = rejects @ stats.binom.pmf(x0, n0, base)
    low, high = 1.0, 5.0
    while high - low > 1e-4:
        mid = (low + high) / 2
        found = float(stats.binom.pmf(x1, n1, mid * base) @ chance)
        low, high = (low, mid) if found >= POWER else (mid, high)
    return high


def cases_for_fisher(p1: float, p0: float, share: float) -> int:
    """Fewest foreshocks from which the Fisher test keeps 80 % power, others in proportion."""
    good = 0
    for n1 in range(1, 200):
        enough = fisher_power(n1, round(n1 * (1 - share) / share), p1, p0) >= POWER
        good = (good or n1) if enough else 0
        if good and n1 - good >= 5:
            return good
    return -1


def results() -> dict[str, Any]:
    need = total_nats()
    i = INPUTS
    out: dict[str, Any] = {"total_nats_needed": need, "total_nats_needed_5pc": total_nats(0.05)}
    out["T1_sequences_like_it_for_margin"] = {
        k: units_needed(1, d, i["T1"]["margin"]) for k, d in i["T1"]["detects"].items()
    }
    t2 = i["T2"]
    out["T2_ETAS_I_gain_per_event"] = t2["nats_per_window"] * t2["windows"] / t2["events"]
    t4 = i["T4"]
    out["T4_events_needed"] = {
        name: [units_needed(t4["events"], mw_to_moment(m), t4[name]) for m in t4["mw_1pc"]]
        for name in ("claimed_nm", "floor_nm")
    }
    # Counted from the start of 2024, at the 7 events of that time that pass the draft rules
    out["T4_years_from_2024"] = [
        n / t4["eligible"] * t4["years"] for n in out["T4_events_needed"]["claimed_nm"]
    ]
    a = i["T5_adapt"]
    events = [a["sequences"] * e for e in a["events_each"]]
    out["T5_adapt"] = {
        "events": events,
        "total_nats": [events[0] * a["gain"][0], events[1] * a["gain"][1]],
        "best_case_if_events_independent": [need / e for e in events],
        "best_case_per_sequence": need / a["sequences"],
        "expected_per_sequence": [
            a["events_each"][0] * a["gain"][0],
            a["events_each"][1] * a["gain"][1],
        ],
    }
    t6 = i["T6"]
    base = t6["ordinary"][0] / t6["ordinary"][1]
    ratio = t6["large"][0] / t6["large"][1] / base
    wanted = events_for_ratio(base, ratio)
    out["T6"] = {
        "base_share": base,
        "ratio": ratio,
        "nats_in_hand": rate_nats(tuple(t6["large"]), base),
        "earthquakes_needed_for_this_ratio": wanted,
        "years_of_earthquakes": wanted / (t6["large"][1] / t6["years"]),
        "smallest_ratio_found_with_240": smallest_ratio_fisher(240, 7200, base),
        "smallest_ratio_if_the_control_share_were_known": smallest_gain(240, base),
        "survivors": t6["large"][0],
        "transient_share_survivors_must_show": 0.05 * (smallest_gain(9, 0.05) or math.nan),
    }
    t7 = i["T7"]
    out["T7_years"] = [n * days / 365.25 for n, days in t7["needs"]]
    out["T9_smallest_auc"] = {
        n: smallest_auc(n, i["T9"]["background"]) for n in i["T9"]["sequences"]
    }
    q = i["Q"]
    hit, false = q["hit"][0] / q["hit"][1], q["false"][0] / q["false"][1]
    out["Q"] = {"hit": hit, "false": false, "likelihood_ratio": hit / false}
    for share in q["share_foreshocks"]:
        out["Q"][f"foreshocks_needed_if_{share:.0%}_are"] = {
            f"hit rate {h:.2f}": cases_for_fisher(h, false, share) for h in (hit, 0.5, 0.3)
        }
    other = i["Q_other_false"][0] / i["Q_other_false"][1]
    out["Q_if_7_of_64"] = {
        "likelihood_ratio": hit / other,
        "foreshocks_needed_ten_controls": {
            f"hit rate {h:.2f}": cases_for_fisher(h, other, 1 / 11) for h in (hit, 0.5, 0.3)
        },
    }
    out["Q_power_of_8_with_80_others"] = {
        f"hit {h:.2f}, false {f:.2f}": fisher_power(8, 80, h, f)
        for h in (hit, 0.5, 0.3)
        for f in (false, other)
    }
    y = i["Q_yield"]
    per_year = y["foreshocks"] / y["years"]
    out["Q_yield"] = {
        "foreshocks_a_year": per_year,
        "years_for": {str(n): n / per_year for n in (3, 8, 10, 20, 26)},
        "hit_rate_95pc": [
            float(stats.beta.ppf(0.025, 10, 2)),
            float(stats.beta.ppf(0.975, 11, 1)),
        ],
        "false_alarms_95pc": [
            float(stats.beta.ppf(0.025, 4, 54)),
            float(stats.beta.ppf(0.975, 5, 53)),
        ],
        "upper_hit_rate_if_1_of_8": float(stats.beta.ppf(0.975, 2, 7)),
    }
    ns = i["non_seismic"]
    out["non_seismic_targets_needed"] = events_for_ratio(ns["alarm_share"], ns["gain"])
    r = i["repeaters"]
    out["repeaters"] = {
        "nats_per_forecast": r["nats"] / r["forecasts"],
        "smallest_if_all_independent": need / r["forecasts"],
        "smallest_if_one_in_ten_is": 10 * need / r["forecasts"],
        "clock_information": {c: clock_information(c, "lognormal") for c in r["cv"]},
    }
    clock = clock_information(i["transform"]["cv"], "lognormal")
    out["transform"] = {
        "over_poisson": clock,
        "over_dead_time_of_half_a_cycle": clock + math.log(0.5),
        "over_dead_time_of_0.6_and_0.7": [clock + math.log(0.4), clock + math.log(0.3)],
        "repeats_needed": [need / clock, need / (clock + math.log(0.5))],
    }
    m = i["magnitude"]
    per = {
        "over_gr": m["over_gr"][0] / m["over_gr"][1],
        "over_smooth": m["over_smooth"][0] / m["over_smooth"][1],
        "over_smooth_after_cuts": m["after_cuts"] / m["over_smooth"][1],
    }
    out["magnitude"] = {k: {"per_event": v, "events_needed": need / v} for k, v in per.items()}
    out["eepas_targets_needed"] = [need / g for g in i["eepas"]["gain"]]
    return out


def main() -> None:
    record = {"marks": marks(), "inputs": INPUTS, "results": results()}
    text = json.dumps(record, indent=1, default=float)
    (HERE / "programme_power.json").write_text(text + "\n", encoding="utf-8")
    print(text)  # noqa: T201


if __name__ == "__main__":
    main()

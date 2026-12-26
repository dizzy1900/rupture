"""Numbers behind the decision rule in ADR-0081. Run: ``uv run python docs/evidence/ledger_rule.py``

Parts 1 and 5 re-read the committed pseudo-prospective months. Parts 2 and 6 are SYNTHETIC. Parts 3
and 4 resample the committed months. All of them measure the rule, not earthquakes.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from rupture.prospective import verifier as v

REPO = Path(__file__).resolve().parents[2]
REGIONS = ("turkiye-eaf", "nepal-himalaya")
TRIALS = 20_000
CHARGES = (0.0, 1.0, 2.0)  # evidence charged for a region-month whose slot failed, in nats


def months(model: str) -> list[tuple[int, float]]:
    """(events, allocation score against ETAS) for each committed month with an earthquake."""
    out = []
    for r in REGIONS:
        path = REPO / f"reports/challenger/{r}/schedule-{r}-challengers.json"
        for w in json.loads(path.read_bytes())["models"][model]["windows"]:
            if n := w["n_target_events"]:
                p = w["pooling"]
                ratio = sum(p["log_rates"]) - sum(p["benchmark_log_rates"])
                total = math.log(p["n_forecast"] / p["benchmark_n_forecast"])
                out.append((n, ratio - n * total))
    return out


def occupied(region: str) -> list[int]:
    """1 for each committed window with a target event, 0 for each without, in order."""
    path = REPO / f"reports/challenger/{region}/schedule-{region}-challengers.json"
    windows = json.loads(path.read_bytes())["models"]["ensemble-loglinear"]["windows"]
    return [int(w["n_target_events"] > 0) for w in windows]


def share(p: float, power: float) -> float:
    """The reference's share of the rarer kind of cell after its forecast is sharpened."""
    return p**power / (p**power + (1 - p) ** power)


def say(text: str) -> None:
    print(text)  # noqa: T201


def rule(rng: np.random.Generator, ensemble: list[tuple[int, float]], alpha: float) -> None:
    say(f"1. committed months, one claim, alpha {alpha:.4f}, evidence {math.log(1 / alpha):.2f}")
    for model in ("ensemble-loglinear", "gridded-convlstm"):
        m = months(model)
        wins, need = sum(s > 0 for _, s in m), v.wins_needed(len(m), alpha)
        evidence = sum(s / n for n, s in m)
        say(f"   {model}: {wins}/{len(m)} won, needs {need}; evidence {evidence:+.2f}")

    say("2. false claims when the reference is exactly right (53 months, one-sided 0.025)")
    sizes = np.array([n for n, _ in ensemble])
    need, limit = v.wins_needed(53, 0.025), math.log(40)
    for mass in (0.05, 0.1, 0.2):
        for tilt in (0.001, 0.01, 0.05, 0.2):
            if tilt * (1 - mass) / mass >= 1:
                continue
            up, down = math.log1p(tilt), math.log1p(-tilt * (1 - mass) / mass)
            n = rng.choice(sizes, size=(TRIALS, 53))
            lost = rng.binomial(n, mass)
            clumped = n * (rng.random(n.shape) < mass)
            for name, k in (("independent", lost), ("clustered", clumped)):
                s = (n - k) * up + k * down
                won = (s > 0).sum(axis=1) >= need
                total, mean = s.sum(axis=1) >= limit, (s / n).sum(axis=1) >= limit
                say(
                    f"   mass {mass} tilt {tilt} {name}: wins {won.mean():.4f}, and sum "
                    f"{(won & total).mean():.4f}, and mean {(won & mean).mean():.4f}"
                )
    for stay in (0.5, 0.6, 0.7, 0.8):
        flips = np.where(rng.random((TRIALS, 53)) < stay, 1, -1)
        flips[:, 0] = rng.choice([-1, 1], TRIALS)
        say(
            f"   runs, repeat probability {stay}: wins alone "
            f"{((np.cumprod(flips, axis=1) > 0).sum(axis=1) >= need).mean():.3f}"
        )


def power_table(rng: np.random.Generator, ensemble: list[tuple[int, float]], alpha: float) -> None:
    say("3. chance of a supported claim once the registered count is reached; committed ensemble")
    say("   months resampled independently; the charge is per region-month whose slot failed")
    pool = np.array([s / n for n, s in ensemble])

    def power(n: int, a: float, missed: float = 0.0, charge: float = 0.0) -> float:
        gone = rng.random((TRIALS, n)) < missed
        x = np.where(gone, -charge, rng.choice(pool, size=(TRIALS, n)))
        won = ((x > 0) & ~gone).sum(axis=1) >= v.wins_needed(n, a)
        return float((won & (x.sum(axis=1) >= math.log(1 / a))).mean())

    for claims in (1, 2):
        for n in (20, 30, 33, 53, 69):
            say(f"   {claims} claim(s), {n} months, none missed: {power(n, alpha / claims):.2f}")
    for missed in (0.05, 0.1):
        for charge in CHARGES:
            got = [f"{n}: {power(n, alpha, missed, charge):.2f}" for n in (30, 53, 69)]
            say(f"   {missed:.0%} missed, charge {charge:g}: " + ", ".join(got))

    say("4. the same for Nepal and Turkiye INCLUDING the chance of reaching the count in 36 slots")
    seen = {r: occupied(r) for r in REGIONS}
    drawn = sum(rng.binomial(36, sum(x) / len(x), TRIALS) for x in seen.values())
    starts = range(min(len(x) for x in seen.values()) - 35)
    blocks = np.array([sum(sum(x[i : i + 36]) for x in seen.values()) for i in starts])
    say(f"   units in a term: mean {drawn.mean():.1f}, 5 % to 95 % {np.percentile(drawn, [5, 95])}")
    for n in (20, 26, 28, 30, 33, 36):
        got, one, two = power(n, alpha), (drawn >= n).mean(), (blocks >= n).mean()
        say(
            f"   registered {n}: reached {one:.2f} (independent months) or {two:.2f} (committed "
            f"runs of 36); supported claim {got * one:.2f} or {got * two:.2f}"
        )

    say("5. hindsight: evidence if the k worst committed ensemble months had been skipped")
    say(f"   worst five: {np.round(np.sort(pool)[:5], 2)}")
    for charge in CHARGES:
        got = [f"{k}: {np.sort(pool)[k:].sum() - k * charge:+.2f}" for k in (0, 1, 2, 3, 5)]
        say(f"   charge {charge:g}: " + ", ".join(got))


def wrong_reference(rng: np.random.Generator, sizes: np.ndarray, alpha: float) -> None:
    say("6. the reference is WRONG and the challenger is WORSE ON AVERAGE (alpha as in cohort 1)")
    say("   two kinds of cell; shares of the rarer kind; control = the reference sharpened")
    for b, a, q in ((0.2, 0.01, 0.073), (0.1, 0.005, 0.0357), (0.2, 0.01, 0.2)):
        gain = (1 - q) * math.log((1 - a) / (1 - b)) + q * math.log(a / b)
        for units in (33, 53):
            need = v.wins_needed(units, alpha)
            n = rng.choice(sizes, size=(TRIALS, units))
            for name, k in (
                ("independent", rng.binomial(n, q)),
                ("clustered", n * (rng.random(n.shape) < q)),
            ):
                beats = {}
                for sharp in (1.0, 1.25, 1.5, 2.0):
                    c = share(b, sharp)
                    m = ((n - k) * math.log((1 - a) / (1 - c)) + k * math.log(a / c)) / n
                    beats[sharp] = ((m > 0).sum(axis=1) >= need) & (
                        m.sum(axis=1) >= math.log(1 / alpha)
                    )
                got = [f"{p:g}: {(beats[1.0] & x).mean():.3f}" for p, x in beats.items()]
                say(
                    f"   reference {b}, challenger {a}, truth {q}, gain {gain:+.3f} per event, "
                    f"{units} units, {name}: supported, by power of control, " + ", ".join(got)
                )


def main() -> None:
    rng = np.random.default_rng(3)
    ensemble = months("ensemble-loglinear")
    alpha = v.cohort_alpha(1, 0.05)
    rule(rng, ensemble, alpha)
    power_table(rng, ensemble, alpha)
    wrong_reference(rng, np.array([n for n, _ in ensemble]), alpha)


if __name__ == "__main__":
    main()

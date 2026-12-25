"""Numbers behind the decision rule in ADR-0081. Run: ``uv run python docs/evidence/ledger_rule.py``

Part 1 re-reads the committed pseudo-prospective months. Parts 2 and 3 are SYNTHETIC simulations:
they measure the rule, not earthquakes.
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


def say(text: str) -> None:
    print(text)  # noqa: T201


def main() -> None:
    rng = np.random.default_rng(3)
    ensemble = months("ensemble-loglinear")
    alpha = v.cohort_alpha(1, 0.05)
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

    say("3. chance of a supported claim, resampling the committed ensemble months independently")
    pool = np.array([s / n for n, s in ensemble])
    for claims in (1, 2):
        a = alpha / claims
        for n in (20, 33, 53, 69):
            for missed in (0.0, 0.1):
                x = rng.choice(pool, size=(TRIALS, n)) * (rng.random((TRIALS, n)) >= missed)
                ok = (x > 0).sum(axis=1) >= v.wins_needed(n, a)
                ok &= x.sum(axis=1) >= math.log(1 / a)
                say(f"   {claims} claim(s), {n} months, {missed:.0%} missed: {ok.mean():.2f}")


if __name__ == "__main__":
    main()

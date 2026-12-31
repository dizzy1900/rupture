# ADR-0096 — New ETAS forecasts are calculated, with one smoothed background law

- **Status:** accepted
- **Date:** 2026-12-31 (UTC)
- **Decided by:** the owner, who was asked "Use the smoothed background and calculated counts for new
  forecasts?" and answered "Yes to both"
- **Puts into use:** [ADR-0077](0077-etas-expected-counts.md) (the calculated count) and
  [ADR-0087](0087-one-background-law.md) (one background law), for the scope below and no further
- **Amends:** [ADR-0018](0018-etas-issuance-without-refit.md), for new forecasts
- **Code:** `NEW_FORECASTS` in `rupture.pipelines.run_forecast`; `rupture forecast issue --counts`

## Context

An issued ETAS forecast had two known faults. Its triggered part was the mean of a limited number of simulations, and
that mean can be far off: the audit of [ADR-0085](0085-simulation-noise-audit.md) found it material in both regions. And it
placed background events by a map of past ones but the parents of their aftershocks evenly, which is the mean of no single model
(ADR-0087). Both repairs were built and off.

## Decision

1. **`rupture forecast issue` calculates by default**, for `etas` and `etas-i`, and places the background and the parents of
   its descendants by the same smoothed law.
2. **`--counts simulated` issues as before**, bit for bit for the same seed. It is there to reproduce a published forecast.
3. **Published forecasts and scores do not change**, and are not re-issued.
4. **`rupture evaluate schedule` still simulates.** It re-scores past windows, and it is how the published schedules
   are reproduced. A score of calculated forecasts on real windows needs a committed registration that names the background
   law, and the owner's yes; `rupture evaluate etas-i` and `rupture evaluate replay` enforce the first (ADR-0089).
   **`rupture evaluate run` does not**: it scores any stored grid it is given, as it always has. For it this is a rule and not a lock.
5. **An option that would do nothing is refused**: `--seed` or `--n-simulations` with calculated counts, and the ceiling with
   simulated ones.

The owner decided points 1 and 3: the two methods, and new forecasts only. The rest is how it was carried out, and can be changed
without reopening the decision:

- **Which commands change.** Points 2, 4 and 5, and leaving the services below as they are.
- **The ceiling is 1.0**, ADR-0077's recommendation: if an event has more than one direct offspring on average inside the
  horizon, the forecast is refused and nothing is issued. `--max-horizon-branching-ratio` sets another.
- **A refusal is not replaced by a simulation.** The command says why and exits 1.

## Not covered

- **The aftershock service** (`rupture aftershock`), the neural and gridded challengers and the ensemble still simulate their ETAS
  part. The service's committed checks were made that way and would have to be run again.
- ADR-0077 and ADR-0087 keep the status *proposed* for everything else, among it the inference design's use of them. No
  seismologist or statistician has reviewed either.
- No maximum magnitude is set. Türkiye's mean still leans on earthquakes larger than any recorded (ADR-0077).
- *(Note, 2026-12-31.)* The command first kept four of the diagnostics ADR-0077 asks for. It now stores all of them with the forecast and
  prints the main ones. The median, quantiles, `P(N = 0)` and the mean under declared caps are still **not built**, and the command says
  so (ADR-0077, amendment of 2026-12-31). No forecast rate changed.

## Consequences

- **Nothing shows that new forecasts are better.** The change was made for consistency. ADR-0087 says the smoothed law may
  score worse in one known Türkiye window.
- A new forecast's `id` ends in `-smoothed-parents`, so it cannot overwrite an old one. An alarm built from it now carries the
  same ending. An ensemble still does not, and must not be fed one until it does.
- New and published forecasts are not comparable as they stand: a difference mixes the model with the way it was issued.
- `n_simulations` is null in a new forecast, and there is no seed: the same inputs give the same counts.
- The annual-loss figures of [RISK](../RISK.md) § 6b were priced on a simulated grid. Reproducing them needs `--counts simulated`; they were
  not priced again.
- Commands that pass `--seed` or `--n-simulations` to `forecast issue` now fail until they drop them or add
  `--counts simulated`.

## Check on real catalogues

On 2026-12-31 (UTC) the persisted Nepal and Türkiye fits (cutoff 2022-01-01) issued forecasts for 2026-08-01 at 1, 30 and
365 days, both ways. **Nothing was scored** and the grids were not kept. No fit was refused.

| Expected events, whole region | Nepal, M ≥ 4.7: calculated / simulated | Türkiye, M ≥ 4.6: calculated / simulated |
|---|---|---|
| 1 day | 0.0166 / 0.0071 | 0.0300 / 0.0428 |
| 30 days | 0.6298 / 0.4773 | 1.2225 / 0.9367 |
| 365 days | 8.7354 / 8.4387 | 20.3366 / 15.0981 |

The simulated column is one run of 100 continuations with seed 1, the command's old default. Its gap to the calculated one is
almost all simulation noise: calculated totals under the old mixed law are within 1.1 % of the new ones, while four seeds gave
0.48 to 1.06 for Nepal at 30 days and 15.1 to 64.2 for Türkiye at 365. Inside the regions the new law puts 1.7 % to 10.0 % of the
expected events in a different place.
Each command took 21 to 23 s calculated and 14 to 17 s simulated, most of it start-up and loading. California was not run.

## Alternatives considered

- **Change the default inside `MizrahiETAS.forecast`.** Rejected: it would move the schedule, the gates and every caller at once,
  published reproductions included.
- **Switch the schedule too.** Rejected: one command would then make unregistered new scores on test windows.
- **Calculated counts with the old mixed law.** Rejected by the owner's answer.

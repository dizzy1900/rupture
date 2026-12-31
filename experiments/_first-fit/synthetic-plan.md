# How the starts and the floors of the first fit are tested, on SYNTHETIC catalogues

Committed before any code for it and before any run. Nothing was tried first. What was known: the evidence of
[ADR-0091](../../docs/adr/0091-recorded-event-gradients.md) and [ADR-0092](../../docs/adr/0092-background-map-of-e2.md), pass timings, and counts of
near-coincident epicentres in SCEDC_20 before 1990. No mark is loosened after a run. The protocol this serves is ADR-0097.

## Why

- Every fit so far began near the true parameters. On real rows nobody knows them, so a start has to be declared or come from the data.
- E2 begun from E1's optimum stopped 1.3 to 12.9 nats too low on 11 of 12 clustered catalogues (ADR-0092).
- The score has no upper limit if two events share an epicentre: E2's as `σ` goes to 0, and, by the same argument, that of E0, E1 and E2 as `d` goes to 0.

## Bounds used in every fit below, unless said

ADR-0092's box, but `σ` at least **2 km** and `d` at least **0.1 km²**.

- *2 km* is the horizontal error the Southern California Earthquake Data Center gives its quality B locations (A is 1 km, C is 5 km), and it calls qualities before 1990 suspect.
- *0.1 km²* is a kernel 0.32 km wide. EarthquakeNPP moves coincident epicentres apart by up to 0.0025°, 0.28 km, so nothing narrower is information.

## Part A: the starts

**Catalogues.** Drawn from E2's form of intensity (`simulate_recorded_event_etas_i`), 4° box, 100 auxiliary days, fitted on days 100 to 1,300, seed 20270101. Each catalogue has its own true
parameters, uniform in: `log10 c` −3 to −1.5; `ω` −0.1 to 0.3; `log10 τ` 2 to 3.5; `log10 d` −0.7 to 0.5; `γ` 0.5 to 1.5; `ρ` 0.5 to 1.2; `α` 0.6 to 1.6; `η` 0.2 to 1; branching ratio 0.35
to 0.75 (fixes `κ0`); share of clustered background 0 to 0.9, about 12 centres, Gaussian spread 4 to 30 km (uniform in the logarithm). `μ` is set for 1,000 expected events in the fitted window.
A draw with fewer than 500 or more than 2,500 targets is thrown away and drawn again; how many is reported.

**Starts.** `N` is the number of targets, `T` the window, `|A|` the area. No start uses the truth but `o`, which no recipe may use.

| Start | Models | Parameters |
|---|---|---|
| `g` | all | `μ` = `N`/(2`T`\|`A`\|); `κ0` for a branching ratio of 0.5; `α` 1.1; `c` 0.003 d; `ω` 0; `τ` 365 d; `d` 0.5 km²; `γ` 1.2; `ρ` 0.6; `η` 1; `w_b` 0.3; `σ` 30 km |
| `p` | all | `g` plus `s` times ADR-0091's displacement; `η` 0.5; `w_b` 0.15; `σ` 60 km |
| `m` | all | `g` minus `s` times it; `η` 0.8; `w_b` 0.8; `σ` 5 km |
| `a` | E2 | E1's best, `η` 1, `w_b` 0.5, `σ` 15 km: the recipe that failed |
| `b` | E2 | `a` with `τ` 365 d |
| `o` | all | the true parameters; `w_b` and `σ` at their true values |

`s` = + − + − + − + − + for `ln μ`, `ln κ0`, `α`, `ln c`, `logit ω`, `ln τ`, `ln d`, `γ`, `ln ρ`. E0 and E1 hold `η` at 1. E2's map comes from E1's best over `g`, `p`, `m`.

**The best known score** of a model on a catalogue is the highest that any start reached, `o` included. A recipe **misses** a catalogue if its best start ends more than 0.01 nats (whole score) below that.
A start that fails to converge in 300 passes, or is refused, counts as having no score. Ending on a bound does not.

**Recipes.** E0 and E1: `g`; `gp`; `gm`; `pm`; `gpm`. E2: `ag`, `bg`, `gp`, `gm`, `pm`, `bp`, `bm`, `bgp`, `gpm`, `bpm`, `bgpm`, `abgpm`. Only a recipe of **two starts or more that differ in every
free parameter** can be adopted, because on real rows agreement between starts is the only sign of a maximum. So `g` alone, and for E2 `a`, `b` and `ab`, are reported only.

| Mark | Threshold |
|---|---|
| A1, selection, catalogues 0 to 23 | a recipe misses at most 1 of 24, by less than 0.5 nats. The cheapest that passes, by mean passes per catalogue, is chosen for each model |
| A2, confirmation, catalogues 24 to 47, fitted after the choice is written down | the chosen recipe meets the same threshold |
| A3, agreement, catalogues 24 to 47 | where the recipe's two best starts end within 0.01 nats of each other, it misses at most 1 |

If a chosen recipe fails A2 or A3, all starts of that model are used, and the protocol says that the starts are not settled. 0 or 1 miss in 24 leaves a miss rate of 12 or 20 % possible (95 %, one-sided).

**Size, reported without a mark.** Two catalogues of about 6,000 targets, chosen recipe and `o`: misses, and passes per start against the small ones.

## Part B: the floors

Eight catalogues of Part A's kind (indices 100 to 107), with a clustered share of at least 0.3. Each in three versions: *kept*, as drawn; *rounded*, places to 0.01°; *jittered*, rounded, and every row that shares its place
with an earlier one moved by up to 0.0025° in each coordinate. A row that would leave the region is kept where it was. True parameters; the map from E1 at them.

| Mark | Threshold, on *rounded* unless said |
|---|---|
| B1 `σ` unbounded | `w_b` 0.5, `σ` from 1 km to 1e-6 km: over each of the last two decades the score rises by `2 ln 10` for every target with a coincident event in the map, within 1 % of that, on all 8 |
| B2 `d` unbounded | E0, `d` from 0.1 to 1e-10 km²: over each of the last two decades the score rises by `ln 10` for every target with an earlier coincident source, within 1 %, on all 8 |
| B3 the fit follows it | E2 with bounds of 1e-6 km and 1e-12 km², from `g` but `σ` 0.05 km and `d` 1e-4 km²: ends below both floors or on its bounds, and higher than the fit with floors, on all 8 |
| B4 the floors stop it | with the floors, best of `g`, `p`, `m`: `w_b` within 0.1 and `ln σ` within 0.2 of the same fit to *kept*, on at least 7 of 8 for *rounded* and 7 of 8 for *jittered* |

Reported without a mark: how often the free fit beats the floors on *jittered* and on *kept*, where nothing coincides exactly; how often a fit ends on a floor; what rounding does to `d`.

## Cost

At most two processes, one thread each. Ceiling **8 processor hours** for both parts, in one file per catalogue so that a stopped run resumes. Reaching it stops the run and is reported.

## Changed before the judged runs, after a trial

One trial of part B ran on catalogue 901, which no mark uses. The last two decades of both ladders rose by 0.96 to 0.999 of the expected amount: targets whose coincident partner has a small weight join later.
On that catalogue the rise is exact to four digits from 1e-6 km and from 1e-11 km² down. So the ladders of B1 and B2 now end at **1e-9 km** and **1e-16 km²** instead of 1e-6 and 1e-10. The threshold of 1 % and the rest stand.
The trial also showed that, as `d` falls from 0.1 km², the score first drops by about 700 nats and passes its starting value only near 1e-13 km².
One fit of E0 was tried, on catalogue 900, to time it. No start was compared with another.

## Added after the selection and before the first confirmation catalogue

`chosen-starts.json` holds the choice by the rule above: E0 `gp`, E1 `gm`, E2 `ag`. The rule looks at cost and misses only. E2's two starts agreed on just 18 of the 24 catalogues, so on real rows
one fit in four would end "not settled". So **more starts are run when the two best disagree**, one at a time, until two agree within 0.01 nats or none is left:

| Model | Order |
|---|---|
| E0 | `g` `p`, then `m` |
| E1 | `g` `m`, then `p` |
| E2 | `a` `g`, then `b`, `m`, `p` |

**A4, catalogues 24 to 47:** with this order, for each model, the best start run misses at most 1 of 24, by less than 0.5 nats, and at most 1 ends with no two in agreement. Marks A2 and A3 still judge the chosen
recipes alone. If A4 fails for a model, all its starts are run. The order was written after seeing catalogues 0 to 23, so its numbers there are no evidence.

## Added on 2026-12-31, when `main` changed the engine

The runs stopped at 54 of 58 because the disk was nearly full. Meanwhile `main` took ADR-0098, which repairs the Omori integral for `ω` between 0 and 1e-4 and no longer sets `|ω|` below 1e-9 to 0 in a fit. Start `g` has
`ω` = 0, so its path can change. The units are bound to the code and are refused under the new engine. That stays so.

The four missing units are made with the engine of the other 54, and the marks are judged on that one version, at `9b4c70c`'s code. Then `main` is merged, and this is checked with the new engine:

| Mark | Threshold |
|---|---|
| R1, every final point of every fit in all 58 units is scored again | each score within 1e-6 nats of the stored one |
| R2, catalogues 0 to 3, 24 to 27, and 100 to 101 are run again whole | every start ends within 0.001 nats of its stored score with the same bounds and failures, fits without floors aside; `misses`, agreement and starts run in order are the same |

If either fails, every unit is run again with the new engine and the marks are judged on those, with the old verdicts reported beside them. How many final points have `ω` between 0 and 1e-4 is reported. The rerun has its own
ceiling of 2 processor hours. No verdict on A2 to A4 had been computed when this was written.

# Plan: would ordinary aftershock clustering give "10 of 11 against 4 of 57"?

Written 2027-01-01, before any code of this experiment, and rewritten the same day, still before any code, after two agents that had not written it attacked it ([plan-review.md](plan-review.md); the first version is in the history, commit `4930352`). **SYNTHETIC throughout.**
Inputs: published parameter values as recorded in [literature.md](../_eepas-null/literature.md) § 4 and in the gate-chain plan, and the paper's printed totals. No earthquake row is read, no waveform is opened, nothing is registered. The supplement of the paper has not been read. What its main text gives is in [reading/comparison.md](reading/comparison.md).

## 1. The question, and what can be asked of it

Lippiello, Petrillo, Godano & Dal Zilio (2025) [`single-study`] report that an index Q, from the first 45 minutes of ground motion after an earthquake of magnitude 6 or more, was at or above 0.18 for 10 of 11 that were followed by a larger one within 10 days and 50 km ("foreshocks"), and for 4 of 57 others (elsewhere: 7 of 64). The paper compares Q with no aftershock model.

In an ordinary ETAS world nothing announces a larger earthquake. But a sequence that happens to be active has more early aftershocks and more chance of a larger one. **How often does an index computed from the first 45 minutes of such a world split 11 foreshocks from 57 others as well as the published one?** And the other way: **if a real discriminator of the published size existed, would 8 new cases show it against that background?**

**The index itself cannot be computed**, for a real or a synthetic earthquake: its constant, the rule for its plateau level and the hand count are not in what we read. So every index below is a **stand-in**, built from the printed form of the formula and the envelope model of the same group's earlier papers, with our own choices where the paper is silent. Nothing here is a statement about Q.

**One thing is known before any run.** If every first earthquake of a given size is equally productive, an early count says little about what follows, and the answer for plain counts is "almost never". If sequences differ in productivity as much as the one published figure says, it is "a few times in a hundred". A reviewer worked both out from the formulas of world PG below. So **how much sequences differ is the quantity that decides**, and the study is built to show the answer as a function of it, not to return one verdict.

## 2. The worlds

A **case** is one first earthquake of magnitude `M1` at time 0, and everything it triggers in the next 10 days. Nothing happened before it. `M1` is 6.0, 6.1, …, 7.4 with probabilities proportional to `exp(−β M1)`, drawn for each case.

**ETAS worlds.** Events of magnitude at least `m0` trigger. A parent of magnitude `m` has on average `G0 · exp(α (m − m0))` direct offspring of magnitude at least `m0` over all time (times `w` for the first earthquake; see scatter). Offspring magnitudes are continuous, with density proportional to `exp(−β m)` between `m0` and `m_top`. Places follow `(r² + d · exp(γ (m − m0)))^(−(1+ρ))` around the parent.

| World | m0 | G0 | α | c (days) | p | τ (days) | d (km²) | γ | ρ | β | m_top | Source |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| GA | 5.0 | 0.3632 | 0.942 | 0.0408 | 1.25 | none | 141 | 0.942 | 0.95 | 2.69 | 8.5 | Chu et al. 2011, trench zone. `G0` from its branching ratio 0.559 as `0.559 (β − α)/β` |
| GB | 5.1 | 0.1909 | 1.70 | 0.0083 | 1.06 | none | 84.64 | 1.00 | 1.03 | ln 10 | 8.5 | arXiv 2310.02560, one global fit. `G0 = A c/(p − 1)` with A = 1.38 |
| GC | 5.5 | 0.14902 | 1.2652 | 0.14099 | 1.2062 | none | 368.1 | 0 | 0.6021 | ln 10 | 8.5 | arXiv 2611.12890, eight subduction margins, without its cuts at 3,650 days and 400 km |
| CR78 | 2.5 | from 0.80 | 0.78 β | 10^−2.52 | 0.98 | 10^3.57 | 0.5 | 1.2 | 0.6 | ln 10 | 8.95 | Row R78 of the gate-chain plan: a design row, **not a published fit**; places are ADR-0097's generic ones |

- **Delays.** In GA, GB and GC the delay law is the pure power law, normalised over all time: the share before `u` is `Ω(u) = 1 − (1 + u/c)^(1−p)`. In the simulator `τ` is set to 10^9 days, which changes nothing inside 10 days, and the constant is set from the pure law. In CR78 the density is proportional to `(t + c)^(−p) exp(−t/τ)` and `Ω` is its share.
- **In the simulator's terms** (`EtasLaw`): `omega = p − 1`, `a = α + ρ γ`, `m_upper = m_top`, no background, and `k0 = G0 · ρ d^ρ / (π I)`, with `I = c^(1−p)/(p − 1)` for GA, GB, GC and `I` the integral of `(t + c)^(−p) exp(−t/τ)` over all time for CR78. For CR78 `G0` is what gives a branching ratio of 0.80 under magnitudes capped at `m0 + 6.45`, as `gate_chain.kappa0_of` computes it.
- Mizrahi et al.'s own Californian row (R41) was in the first version and is dropped: a reviewer's trial found it gives a foreshock share of about 0.1 %, far outside mark K3.

**Small events.** The envelope needs events far below `m0`. They are added as events that trigger nothing: every event of magnitude at least `m0` (the first earthquake included) that occurs before 2,700 s gets a Poisson number of small offspring with mean

    w · G0 · exp(α (m − m0)) · (exp(β (m0 − M_low)) − 1) / (1 − exp(−β (m_top − m0))) · Ω(2700 s − t)

where `w` is 1 except for the first earthquake and `M_low = M1 − 6.0`. Their delays follow the delay law cut off at 2,700 s after time 0; their magnitudes have density proportional to `exp(−β m)` between `M_low` and `m0`. They have no place.
This continues each law below its own threshold with the same exponents. It is an extrapolation by 3 to 5.5 magnitude units, it gives small events no aftershocks of their own, and no published fit supports it.

**World PG, no cascade.** Page et al. (2016), generic subduction zones, fitted to whole sequences of 10 days after earthquakes of magnitude 6 or more: events of magnitude at least `M` arrive at a rate `10^(a + b (M1 − M)) · (t + c)^(−p)` a day, with a = −2.09, b = 1, c = 0.018 days, p = 0.88. No event triggers another; the fit already holds the cascade.
Drawn: events of magnitude at least `M_low` in (0, 2,700 s], and events of magnitude at least 5.0 in (2,700 s, 10 days]; magnitudes with density proportional to `10^(−M)` from the lower limit to 8.5, so that the expected number is the printed rate at the lower limit. It has no places: every event counts as within 50 km.

**Scatter between sequences**, the quantity that decides. The first earthquake's own offspring, small ones included, are multiplied by `w = 10^(s Z)`, `Z` standard normal, **drawn for each case**: as it stands in PG, where the published `a` is a mean of logarithms, and divided by its mean `exp((s ln 10)²/2)` in the ETAS worlds, where the published constant is a mean. Later events keep `w = 1`.
Page et al. report s = 0.71 for the spread of `a` between sequences. Part of that is fitting noise, so 0.71 is an upper end; we have no published figure for the part that is real.

| `s` | Worlds |
|---|---|
| 0 | GA, GB, GC, PG, CR78 |
| 0.35 | GA, GB, GC, PG, CR78 |
| 0.5 | GB, PG |
| 0.71 | GA, GB, GC, PG, CR78 |

That is 17 **cells**.

**Labels**, from events of magnitude at least `m0` (PG: all drawn events).
- *Early follower*: an event of magnitude at least `M1 + 0.05` inside (0, 2,700 s], at any distance. The paper does not say what it did with these. Not a foreshock case and not an other, except in arm K.
- *Foreshock case*: no early follower, and an event of magnitude at least `M1 + 0.05` in (2,700 s, 10 days] within 50 km of the first earthquake's epicentre.
- *Other*: the rest.
- The **share** of a cell is foreshock cases over all cases. Reported beside it: the share under "at least as large" (`M1 − 0.05`).

**The simulator** is the batched one of ADR-0083 (`rupture.adapters.forecasting.etas_batch`). Several first earthquakes may share one problem as separate sources at the same place, each with its own magnitude and weight; every event is then given to its first earthquake through its chain of parents. The small events, world PG, the labels and the indices are new code.

## 3. The stand-in indices

Conventions, so that two programs can agree. Times in seconds from the first earthquake: `t = 86400 × days` in float64. **For the envelope and the peak rule every arrival time is rounded up to a whole second**, `T_i = ceil(t_i)`; the counts use `t_i` itself. Every event in (0, 2,700 s] enters, small or distant, with relative size `a_i = M_i − M1`. The first earthquake is never a candidate peak. Distance plays no part: every event is taken to be as far from the station as the first earthquake.

- **Envelope of one event**, from Lippiello et al. (2019, *Nature Communications*), equation 4: `F(x) = log10(x) − 3.5 log10(x + 0.43)` for `x > 0`. Its maximum `F_max` (about 0.007) is at `x = 0.172`.
  `h_0(T) = F(T/τ_M)` for the first earthquake; `h_i(T) = a_i + F((T − T_i)/τ_M)` for `T > T_i`, and minus infinity at or before `T_i`.
- **Noise floor** `−m`, measured from the first earthquake's peak level 0. REL: `m = 5.5` for every case. ABS: `m = min(M1 − 1.0, 6.0)`, the same station noise for every case up to `M1 = 7.0`.
- **Envelope**: `e(T) = max(−m, h_0(T), max_i h_i(T))` at `T = 1, 2, …, 2700`. (Of the events that arrive in one second only the largest can matter.)
- **Plateau above noise** `L`. MIN: the smallest `e(T)` for `T` from `ceil(10 τ_M)` to 2,700, plus `m`. MED: the median of `e(T)` for `T` from 1,351 to 2,700, plus `m`.
- **Peaks.** A candidate is an event with `a_i > −2`. VIS: it counts if `a_i + F_max` is at least 0.3 above the level when it arrives, `max(−m, g_0(T_i), max over j with T_j < T_i of h_j(T_i))`, where `g_0(T) = F_max` for `T ≤ 0.172 τ_M` and `h_0(T)` after (Peng et al. 2007 ask for 0.3). ALL: every candidate counts.
- **Stand-in**: `Qs = n × 10^(−2 L)`, `n` the number of counted peaks. It is 0 when there is none.

| Family | Index | Floor | τ_M (s) | Plateau | Peaks |
|---|---|---|---|---|---|
| Q-form | **Qs**, the main one | REL | 25 | MIN | VIS |
| Q-form | Qs-abs | ABS | 25 | MIN | VIS |
| Q-form | Qs-11, Qs-58 | REL | 11, 58 | MIN | VIS |
| Q-form | Qs-med | REL | 25 | MED | VIS |
| Q-form | Qs-all | REL | 25 | MIN | ALL |
| Counts | n2 | events with `a_i > −2` | | | |
| Counts | n3 | events with `a_i > −3` | | | |
| Counts | nrec | events with `a_i ≥ −4.5 − 0.75 log10(t_i / 86,400)`: above a level that falls with time (Helmstetter et al. 2006) | | | |
| beside them | −M1 | what the first earthquake's magnitude alone gives | | | |

A case is **flagged** when its index is at or above a threshold. The range of `τ_M` is the one the 2019 paper reports (11 to 58 s). The paper's 0.18 is not used: it belongs to a constant we do not have.
Under ABS the index is mostly a measure of `M1` (the plateau rises one unit for each unit of magnitude), which is why REL is the main one; −M1 shows what magnitude alone does.

## 4. What is measured

In each cell there is a pool of foreshock cases and a pool of others. Selections are drawn **without replacement**.

1. **Hits at a false-alarm share.** For `f` = 4/57 and 7/64: `v*` is the largest value in the others' pool whose at-or-above share exceeds `f`; flagged means above `v*`. `h(f)` is the flagged share of foreshock cases, printed with the false-alarm share actually reached. The area under the curve is `P(F > O) + ½ P(F = O)`.
2. **`P_split`**: 11 foreshock cases and 57 others are drawn. The split is *reached* if some threshold flags at least 10 of the 11 and at most 4 of the 57: that is, if at most 4 of the 57 are at or above the second smallest of the 11. Exactly, with `N` foreshock cases and `K_v` of them at or below `v`:
   `P = Σ_v [C(K_v) − C(K_v⁻)] · Hyp(≤ 4; others, g_v, 57)`, `C(K) = 1 − [binom(N−K, 11) + K · binom(N−K, 10)] / binom(N, 11)`, `g_v` the number of others at or above `v`, the sum over distinct foreshock values, `K_v⁻` the count below `v`.
   The same for 11 and 64 with at most 7.
3. **A wider event.** Any table at least as extreme by Fisher's test as the published one: at least 8 hits with no false alarm, 9 with at most 1, 10 with at most 4, or 11 with at most 7 (for 64 others: the tables with a one-sided p at or below that of 10 and 7). Its probability lies between the largest and the sum of the four exact probabilities, each by the formula of item 2 with another order statistic. Both ends are reported.
4. **Fewer independent cases.** One sequence supplies more than one of the paper's 11. So also: 10 cases with at least 9 flagged, and 9 with at least 8, against the same 57 or 64.
5. **Limits.** 2,000 resamples of the cases of both pools, with replacement. Every limit is a percentile of the same statistic recomputed in each resample, a largest-over-worlds included.

**Arms that could make the null stronger.**

| | Arm | How |
|---|---|---|
| P | scatter between sequences | the cells with `s` above 0: the main axis of the result |
| M | magnitude mix | others only with `M1 ≥ 6.5`; others only with `M1 < 6.5`. Beside them, others reweighted to the foreshocks' distribution of `M1`, which removes the mix |
| R | regions | foreshock cases from the usable published worlds of the same `s` in equal parts, others from one of them; the largest over that one |
| K | early followers kept | cases with an early follower count as foreshock cases, that follower in the envelope and the counts |
| E | a catalogue in place of the record | `Qs-cat`: Qs with the envelope built only from events that `nrec` would count, as a repeat from a catalogue would have to |
| H | one free choice made knowing the outcome | the noise floor may be 5.0, 5.5 or 6.0: foreshock cases get the largest of the three Qs, others the smallest. **Nothing suggests this was done.** It shows how much room one unblinded choice leaves, and enters no verdict |

Shown as decompositions, not arms: `P_split` against the same with a threshold fixed beforehand at the false-alarm share 4/57, and against the best fixed threshold; `nrec` against `n3`; Qs against Qs-all.

**The other direction.** A test on `n` new foreshock cases and `10 n` comparisons with a threshold fixed beforehand, for `n` = 8, 11 and 20. `h0` is the upper 95 % limit of `h(7/64)`, largest over usable worlds, for one index and one `s`.
- *Known false-alarm share*: `k*` is the smallest number of hits with `P(Binomial(n, h0) ≥ k*) ≤ 0.025`; if there is none, the power is 0.
- *Two samples*: the exact conditional test that the odds ratio is at most `ψ0 = [h0/(1 − h0)] / [f/(1 − f)]`, `f` = 7/64, at 0.025.
- Power for a true hit share of 10/11, 0.587 (the lower two-sided 95 % limit of 10 of 11), 0.5 and 0.3, with a false-alarm share of 7/64.
This is arithmetic on simulated shares. It is not the comparison the later test would make, which is with a count from the same records.

## 5. Sizes, seeds, cost

- **Each cell is simulated in batches of 2,000 cases until it has 800 foreshock cases and at least 6,000 cases, or 60,000 cases.** The rule looks at labels only.
- The envelope is computed for every foreshock case, every case with an early follower, and 4,000 others chosen by a seeded draw (all, if fewer).
- Seeds: `SeedSequence([20270101, cell, stream, batch])`, cells numbered by world (GA, GB, GC, PG, CR78) then `s`. The simulator gets one integer from it for each batch, and the batch number as catalogue number, so no two problems share random numbers. Batches from 900 on are for timing and checks and are never judged.
- One process, `nice -n 10`, one thread, batches that resume, each naming its code and this plan.
- **Ceiling: 2 processor hours of judged runs.** Time one batch of each world first. If the whole would take more: drop Qs-11 and Qs-58; then 2,000 others instead of 4,000; then world GA. Say which.
- **Stopping rule.** The programme is fixed by the timing and runs once. No cell is extended because of what it shows.

**Power of this study.** With 800 foreshock cases `P_split` near 0.001 is known to a factor of about 1.8 either way (a reviewer's simulation; 3.0 with 300 cases). It is set by the lowest sixth of the foreshock pool, not by the hit share at one threshold. So an upper limit below 0.001 needs an estimate below about 0.0005, and the study cannot tell 0.001 from 0.0005.

## 6. Marks, fixed now

| Mark | Passes if |
|---|---|
| K1 slow reference | a second program, written by another agent from this file alone, gets the same labels and counts exactly, and the same `L` and Q-form values within 10^−9, on 20 foreshock cases, 20 others and up to 10 early-follower cases stored from each cell, by the direct form of § 3 with no shortcut |
| K2 constants | in every cell: the first earthquake's direct offspring of magnitude at least `m0` within 10 days and the share of them within 50 km, the number of second-generation events, and the number of small events, each against its expected value from the formulas of § 2 (absolute z below 4; second generation within 5 %). Magnitudes and delays of small events, and the drawn `M1` and `w`, against their laws: p at least 10^−4 |
| K3 usable cell | its share is between 1 % and 15 %. A cell outside is shown and enters no verdict. The review took 5 to 10 % as the real share, so the lower end admits worlds at a fifth of that; results are shown with each cell's share |
| K4 enough cases | a usable cell has at least 300 foreshock cases. Otherwise it is shown and enters no verdict |
| K5 formula | `P_split` from the formula equals an exhaustive count over every selection on a small pool with ties and zeros; for values that do not depend on the label it equals the hypergeometric tail (3.55 × 10^−8 for 11 and 57); and in the three cells with the largest `P_split` for n3 it agrees with 200,000 drawn selections within 4 standard errors |
| K6 recount | the second program recomputes every figure of the result tables from the stored table of cases: exactly for shares, `h`, areas and `P_split`; within resampling error for limits; exactly for the powers |
| K7 closed form | in PG, for n2 and n3 at each `s`: the share, `h(4/57)` and `P_split` from the second program's own numerical integration of § 2 lie inside the simulated 95 % limits, or within 15 % |

If K1, K2, K5, K6 or K7 fails there is **no verdict**, only description. A failed mark is not repaired in this plan.

## 7. What will be said, written now

**The main result is a table and one sentence**: for each family (Q-form, counts) and each `s`, the largest `P_split` (11 and 57) over usable cells of published worlds (GA, GB, GC, PG), with its limits and the cell named; and the `s` at which the counts in PG and GB cross 0.001, 0.01 and 0.05, read off the four values of `s` by straight lines in `log P` against `s`.

For one family and one `s`, the words are fixed:

- **"reached"**: in some usable cell of a published world, the lower 95 % limit of `P_split` (11, 57) is at least 0.05.
- **"not found in what was tried"**: in every usable cell, CR78 included, the upper 95 % limit is below 0.001 for `P_split` (both selections), for the upper end of the wider event and for the 10-case form; and below 0.01 in arms M, R, K and E.
- **"in between"** otherwise, with the cells named.

The headline may say "ordinary clustering gives such a result" only for a family that is "reached" at `s` = 0. Where it is reached only with scatter, the headline says so and gives the `s`.
"Not found" does not cover first earthquakes that are themselves aftershocks: every case here starts from silence.

**Eight cases.** For each family and `s`: "enough for the published size" if the two-sample power at a hit share of 10/11 is at least 0.80 for the family's worst index; "not enough" otherwise.

Whatever is said, it is about these stand-ins in these worlds.

## 8. What this cannot say

- Whether Q works. A world without precursors cannot show a precursor.
- What Q would be in these worlds. The stand-ins share its printed form and differ from it by a constant, by the plateau rule, by a real station's noise and path, and by a person counting peaks.
- Whether real sequences look like these worlds in their first 45 minutes. No world was fitted to early aftershocks; all continue a law far below the magnitudes it was fitted on; relative size is taken to be the difference of magnitudes, though high-frequency amplitude grows more slowly for large earthquakes.
- How much sequences really differ in productivity. That is the number the answer turns on, and it is not measured here.
- Anything about a first earthquake inside an active sequence, or about two cases that share one.
- The selection of the 68. We copy its sizes, not its regions, years or rejected cases, which we do not know.

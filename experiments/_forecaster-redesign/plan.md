# Plan: can an experiment on whole sequences show that an adapting ETAS-I beats one that does not?

Committed 2026-12-31 (UTC), before any code for it. **SYNTHETIC catalogues, published parameters and committed counts only.** No
earthquake row is read, no model fitted to one, no threshold of an existing design changed. A planning calculation, so not registered.

## Question and contrast

On sequences that start with an earthquake of M ≥ 5.0 (2.5 above `m_ref` = 2.5), from 1 hour to 30 days after it:

- **B, does not adapt**: E1 (recorded-event ETAS-I) whose triggered rate has three factors, for ages under 1 day, 1 to 7 days and over 7 days,
  fitted on earlier sequences and then frozen. This is what a refit can do.
- **A, adapts**: the same law and the same three factors, times one number `c`, times C2's multiplier started afresh for each sequence:
  `G(t) = (1 + ψN)/(1 + ψL)`. `N` counts the events so far credited to triggering, `L` those expected. No fading inside 30 days. `(c, ψ)` fitted on the same earlier sequences.

`D_s` is A's score minus B's over sequence `s`, compensators included. The unit is the sequence. Only times are simulated, not places.

## Sequences

From `docs/evidence/dense_benchmark_discrimination.json` (ComCat_25, rule 100 km / 30 days), no row read:

| Period | Sequences, M ≥ 5 | of which M ≥ 6 | Use here |
|---|---|---|---|
| 1981 to 1998 (training) | 113 − 24 = 89 | 20 − 2 = 18 | first 47 fit (`89 × 9/17`: 1981 to 1990; assumed even, the split is not known); other 42 scored: **S42** |
| 1998 to 2007 (validation) | 24 | 2 | fitted on the 89, scored: **V24** |
| 2007 to 2020 (test) | not looked up | | the validation period's rate × 13.04 years = 35; magnitudes by Gutenberg-Richter; fitted on the 89: **X35**. Its real number is not used |
| V24 and X35 together | | | **VX59** |

A *programme* is one draw of all 148 sequences, both fits, and the four scores. Which of the 89 are M ≥ 6 is random.

## Truth

A branching process from a mainshock at time 0, plus independent events at 0.2 a day in the zone, all of them sources. Rows R41, R44, R46, R78 of
[the gate-chain plan](../_forecaster-stage-2/gate-chain-plan.md), with a maximum magnitude of 8.0 and `κ0` set from the row's branching ratio under it.
An event is recorded if its magnitude is at or above `M_main − 4.5 − 0.75 log10(days)`. Both arms know this curve and the row's
parameters; the fits must find the factors, `c` and `ψ`. Both use E1's source weight. State from day 0.01, score from day 0.04.

| World | Truth | What a claim there would mean |
|---|---|---|
| N0 | B's own ETAS, thinned | false |
| N1 | `κ0` × 0.8 in every sequence | false: a refit absorbs it |
| N2 | Omori shape wrong everywhere (`c` × 5, `ω` + 0.1) | sequences do not differ; described |
| N3 | sequences differ, and each turns over: factor `S` before day 1, `1/S` after, σ 0.5 | false: adapting misleads |
| N4 | half the sequences persist with `S`, half turn over, σ 0.5 | described, with its measured mean gain |
| N5 | sequences do not differ, true detection curve 0.3 higher than declared | described: the confound of missing events |
| P | every event has its own lognormal productivity, mean 1, coefficient of variation 1.05 (Marsan & Helmstetter 2017) | true. **The published effect** |
| S(σ) | one factor `S` for all productivity of a sequence: lognormal, mean 1, σ of ln S in 0.1, 0.2, 0.35, 0.5, 0.8, then clipped to [1/4, 0.98/branching ratio] | true |

In N3 and N4 `S` is clipped the same way, and so is `1/S`. P: all four rows. N0 to N5 and S(σ): R44 and R78.
1,000 programmes for N0, N1 and N3, 400 for the rest.

## Fits

B's three factors each maximise the score of their age range (concave), between 0.2 and 5. Then `c` in 0.8, 0.9, 1, 1.1, 1.25 and `ψ` in 0, 0.01, 0.03, 0.1, 0.3, 1 by grid. `c = 1, ψ = 0` is B, so A is never worse in training.

## Rules tried

- **L1**: `Σ D_s ≥ ln 40 = 3.69`. If B's fitted law were exactly true, `exp(Σ D_s)` would be a test martingale and this would happen with probability at most 0.025, under any tail
  (Ville). A rejection says *B's law is rejected in the direction of A on these sequences*. It does not say that the mean gain is positive.
- **L2**: L1, and still at least ln 40 without the sequence that contributes most.
- **SEQ-BET**: votes `v_s = D_s` clipped at ±2 nats, over 2; wealth is the average over λ = 0.1, ..., 0.9 of `Π(1 + λ v_s)`; claim at 40. It tests that the mean *clipped* gain is
  not above zero, valid by Markov's inequality if sequences are independent. Clipping can move the sign of a mean, which is why N0 is run.

No interval is computed. Nothing here adopts a rule (ADR-0082).

## Marks

| Mark | Passes if |
|---|---|
| K1 | 20,000 sequences of N0 (R44) with every event recorded, factors 1: targets over compensator is within 3 standard errors of 1 (by sequence) |
| K2 | On the same, `ψ` = 0.1: the mean of `exp(D_s)` is within 4 standard errors of 1 |
| K3 | `c = 1, ψ = 0` gives `D_s = 0` exactly |
| K4 | On 20 sequences of P, with thinning, `D_s` agrees to 1e-4 with a separate slow calculation in plain loops and numerical integration |
| LEVEL | For each rule, each of N0, N1, N3, each row and each of the four reads: at most 35 claims in 1,000 (the 97.5 % point of a binomial at 0.025). A rule that fails any is out |

**"A version of T5 can succeed"** is said if L2 passes LEVEL and claims world P at least 80 % of the time in **all of** R41, R44 and R46 at one of the four reads. If only R78 does, or only S(σ), it is said that
success depends on an unmeasured property, and which. The same is reported for L1 and SEQ-BET.

**Smallest effect**: the σ, and the mean gain per sequence and per scored event, at which a rule reaches 80 % on the S(σ) line, read by straight lines. "No claim" then means: an effect of that size would have been
found four times in five, *under these laws*. It is not a confidence bound.

**What I expect**: L1 holds its level in N0 and N1; N5 and N2 give claims; P reaches 80 % in R78 and is doubtful in the three published rows; SEQ-BET is much weaker.

## Cost

Seed 20270301 with row, world and programme batch appended. Ceiling 3 processor hours, one process, resumable batches of 50 programmes, one timed first; if it does not fit, programmes are cut before a result is read, and said.
A bug found by a mark is fixed and everything run again from the same seeds, and said. No mark is moved.

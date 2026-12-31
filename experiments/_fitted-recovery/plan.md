# Plan: does a fitted ETAS-I win back what a fitted plain ETAS loses to missing events?

Committed 2026-12-31 (UTC), before the code it judges. **SYNTHETIC catalogues only.** No earthquake row is read, fitted or scored, no threshold of
[the design](../../docs/FORECASTER_DESIGN.md) is changed, nothing is registered. Results go to proposed ADR-0103.

## The question

Gate S2(a) of the design asks that **fitted** E1 (ETAS-I in the recorded-event score) beat **fitted** E0 (plain ETAS), with an interval that excludes zero, and recover at least half of
what E0 loses against the true model, on synthetic catalogues with at least 10 % of events removed. ADR-0078 and ADR-0101 answered it at **true** parameters: E1 recovers −4 %, and the best
forecaster that sees only recorded events at most about 34 %. A fit of E0 to a catalogue with missing events is biased, so the fitted answer may differ.

**It cannot be read from stored results.** ADR-0097's 58 catalogues were drawn from E1's or E2's own law: no event is missing from them, and none has a later span. ADR-0078 refitted two scales and an exponent of E1 and never E0.

**Known before this plan.** The two ADRs. From ADR-0097's stored fits, read tonight: fitted E1 ends 0.0022 ± 0.0011 nats a target *below* fitted E0 on the rows both were fitted to (catalogues with a clustered background that neither has).
And, from 40 throwaway draws per world, counts of events and of missing events. No model was scored in them.

## Catalogues

Drawn by `synthetic.simulate`: an ETAS process, then a hard detection law. The 4° box, bins of 0.1 from 3.0 to 7.4, curve `m − 2.0 − 0.75 log10(days)`. Rows from day 0 to 1,900.

- **Fitted on** days 100 to 1,300, from a catalogue object that holds no row at or after day 1,300 and a level function that ends there. **Scored on** days 1,300 to 1,900, one step ahead, parameters frozen.

| World | Parameters | Targets fitted, scored (median) | Events missing |
|---|---|---|---|
| **A** | ADR-0078's: `α` 1.0, `β` ln 10 (ratio 0.43), branching ratio 0.57, `c` 0.01 d, `ω` 0.1, `τ` 316 d, `d` 0.1 km², `γ` 1, `ρ` 1 | 940, 470 | 16 % |
| **P** | Mizrahi et al. (2021), California, time-varying Mc, as in `gate_chain.py` row R41: `α/β` 0.41, `β` 2.32, branching ratio 0.95, `c` 0.003 d, `ω` −0.02, `τ` 3,715 d. The spatial kernel is not from that paper: `d` 0.5 km², `γ` 1.2, `ρ` 0.6, ADR-0097's generic start. Background 200 expected events in the fitted days | 850, 580 | 15 % |
| **C** (control) | A's parameters, drawn from **E1's own law** (`simulate_recorded_event_etas_i`, full weight), where E1 is exactly right and nothing is missing | | |

The curve is far harsher than a real network's: the gate asks for 10 % missing, and Helmstetter's curve on a catalogue of this size loses about 0.5 %.

**Declared curves.** *Right*: offset 2.0. *Too low*: offset 2.3, so the declared level lies 0.3 below the truth and missing events are counted as if none were. *Too high*: offset 1.7, so 0.3 above,
and recorded rows below it are thrown away by E1 and kept as sources by E0. The true curve makes the data in every case; the declared one gives both models their targets, thinning and weights, in fit and score.

## Models and fits

`recorded_event_fit.climb` with ADR-0097's bounds, the fast engine, the true magnitude law.

- **E0**: starts `g` `p`, then `m` if they differ by more than 0.01 nats. **E1**: `g` `m`, then `p`. ADR-0097's order.
- **E1η**: E1 with the weight's exponent free, one start from E1's best. **It stands for E2**, whose map has nothing to find on an even background. E2 itself is not run.
- **All-source**: every event a source, missed ones too. At the truth (`T`) and fitted from start `g` (`T̂`). No real forecaster can be either.
- **E0 and E1 at the truth**, for comparison with ADR-0078.
- Under a wrong curve: one start each for E0 and E1, from the best fit under the right one.

A fit that is refused or does not converge counts as failed. A catalogue where E0 or E1 has no finished fit is left out of that comparison for both, and counted.

## What is measured

On the later span, `S` the score, `N` the targets, sums over catalogues:

- **Gain** `g = Σ(S_E1 − S_E0)/ΣN`, nats an event. **This is the main figure.**
- **Loss** `L = Σ(S_T − S_E0)/ΣN`: fitted E0 against the true model, the gate's words. **Share** `R = g/L`.
- **Loss from missing events alone** `L' = Σ(S_T̂ − S_E0)/ΣN`, both fitted alike, so that the cost of estimating nine numbers is in neither. **Share** `R' = g/L'`. It is the kinder one to E1 as far as `L'` is smaller.
- Under a wrong curve `T` keeps the right law of what is recorded: its level is the higher of the two curves. `R'` is not computed there.

Intervals: 95 % percentile, 10,000 resamples of whole catalogues. Also reported: the mean over catalogues with its standard error, the standard deviation over catalogues, how many catalogues E1 wins,
`g` with each catalogue left out in turn, the parts of `g` in raised and in quiet steps, and the fitted parameters against the truth.

## How many catalogues

At true parameters the gain varies by 0.007 nats an event between catalogues and the loss by 0.09. Fitted, the gain may vary by 0.02 (a guess).

| To settle | Needed, at 3 standard errors | Afforded |
|---|---|---|
| share 0 against one half, loss 0.09 | about 2 | 48 |
| share 0.34 against one half | about 17 | 48 |
| a gain of 0.02, the design's threshold of relevance, against zero | about 9 | 48 |
| the sign of a gain of 0.004 | **about 225** | 48: **not affordable** |

**48 catalogues in each of A and P** with the right curve; the first **24** of each with the two wrong ones; **16** in C. Seed 20270310 with the world's letter and the index. Indices from 900 are for debugging and timing, and are not counted.
Ceiling **4 processor hours**, expected 3.3. A and P are run by turns, then C, then the wrong curves. If the ceiling stops it, the catalogues finished in both worlds are what is judged, and no result is looked at before.
**No catalogue is added after a result is seen.**

*Described, not judged, if time is left:* 8 catalogues of A with 4,800 fitted days, fitted on all of them and on the last 1,200, one start, the same later span: does the gain change with the size of the fit?
And, with no fit, 48 catalogues with P's parameters, `m_ref` 2.0 and Helmstetter's curve: how large E0's loss is at the truth where few events are missing.

## Marks

**Is the measurement sound?**

| Mark | Passes if |
|---|---|
| V1 hard cut | On 4 catalogues, rows from day 1,300 on are deleted, altered or added: no bit of any fitted parameter changes |
| V2 starts | E0 and E1 end with two starts within 0.01 nats on at least 90 % of the right-curve fits, and at most 5 % of catalogues are left out |
| V3 the truth is the truth | In A and in P, `T`'s expected count over the observed count on the later span is within 3 standard errors of 1, and `T` beats fitted E0, E1 and `T̂` on the sum |
| V4 it can find ETAS-I where ETAS-I is right | In C, at true parameters on 200 catalogues with no fit, E1 beats E0 with an interval that excludes zero |
| V5 the same, fitted | In C, fitted E1 beats fitted E0 with an interval that excludes zero |
| V6 it repeats ADR-0078 | In A, E1 less E0 at the truth is within 3 standard errors of −0.0039 |

If V1, V3 or V4 fails, no verdict is given until the cause is found, and the failure is reported. **If V4 passes and V5 fails**, fitting plain ETAS already absorbs what the weight does (or 16 are too few): no gate that asks fitted E1 to beat fitted E0 could then be relied on to pass, even where E1 is right.

**What is the answer?** For A and for P, with the right curve and with each wrong one:

- **G, the gate:** *met* if the interval of `g` lies above 0 and `R` ≥ 0.5. *Clearly not met* if the upper ends of the intervals of `R` and, where computed, `R'` lie below 0.5. Otherwise *open*.
- **S, the sign:** *E1 better*, *E0 better* or *not resolved*, by the interval of `g` against 0.
- **M, does it matter:** *no* if the interval of `g` lies inside ±0.02; *yes* if it lies outside; otherwise *open*.

| Outcome | What it would mean |
|---|---|
| G met in A and P | Fitting changes the answer. The gate can stay, and ADR-0078's inference was wrong |
| G clearly not met in both | ADR-0078's inference holds for fitted models on these worlds. The gate cannot be expected to pass and needs another yardstick |
| G differs between A and P, or is open | The answer depends on the parameters. The gate should wait for the real parameters |
| S is *E1 better* in A and P with the right curve, and *E0 better* nowhere | E1 is the better base, by the amount of `g`. A gate "E1 beats E0" could replace the share |
| S is *E0 better* in both, or in either with a wrong curve | E1 is not a base to rely on: E0 has to stand beside it in every comparison |
| M is *no* in both | Which of the two is the base hardly matters for the score. E1's worth would have to be shown elsewhere: in its parameters, or in simulated counts |
| anything else | Said as it is, with no verdict on the base |

**Expected**, so that a surprise shows: G clearly not met in both, S not resolved, M *no* in A.

## What this cannot show

Two parameter sets, an even background, one hard detection law with the right decay, the true magnitude law, no location error, catalogues 25 times smaller than the first real fit. E0 and E1 are fitted by the score they are judged on.
Nothing here says which is better on real earthquakes.

## Amendment 1, 2026-12-31, before any counted catalogue was drawn

Eight debugging units (index 900) were timed. Their targets, passes, agreement and bounds were read; **no score, gain or parameter was printed**. The fits are about twice as fast as guessed, so the sample sizes go up, under the same ceiling. Nothing else changes.

| | Was | Now |
|---|---|---|
| A and P, right curve | 48 each | **96** each |
| A and P, wrong curves | first 24 | first **40** |
| C, fitted | 16 | **24** |

Expected: 3.6 processor hours. The sign of a gain of 0.004 still cannot be settled (about 225 needed under the guess above). V1's fits count towards the hours.

# Plan: the comparators C1, C2 and C3 in the recorded-event score

Committed 2026-12-31 (UTC), before any code for them. **SYNTHETIC catalogues only.** No real row is read, no model fitted to one, no
threshold of [the design](../../docs/FORECASTER_DESIGN.md) changed. This checks code; it is not an experiment on a hypothesis.

## Why build them if the gates cannot be passed as written

Gate S2(a) asks for more than recorded events hold (ADR-0078), so the chain stops there whatever the gain is
([gate-chain plan](gate-chain-plan.md)). The comparators are still worth having, for three reasons:

- They are needed whatever replaces the chain. A new model that beats a frozen ETAS-I and not a refitted one has shown nothing.
- **They can be the claim themselves.** "ETAS-I that adapts beats ETAS-I that does not" needs no filter, no ceiling gate and one primary contrast. They pool
  over many small parents, which is where section 3.1 puts most of the information (0.15 nats an event, against 0.014 to 0.022 for parents learned one at a time).
- They cost little beside the filter.

## Definitions, and what the design left open

`v_j(i)` is source `j`'s rate at target `i` under the base model (E1 or E2), `q` the thinning, `n_br` the base's branching ratio.
The design's section 4.3 defines the three. Choices made here, each to keep the comparator as strong as the design allows:

1. **Start.** The state (`N`, `L`, C1's history) starts at zero at the first day of the training targets. Sources before it have multiplier 1. Exposure counts from the same day as attribution.
2. **C1.** At each boundary the two factors on `μ0` and `κ0` maximise the score of everything from that first day to the boundary. The factor on `κ0` is held to `n_br · b ≤ 0.98`; the other is then refitted.
3. **C2 inside the day.** `G` moves at every event and between events, as section 4.3 says (section 13 item 12 leaves this open). At each 00:00 the sums are multiplied by `2^(-1/H_G)`. If `n_br · G` is then above 0.98, the whole day's `G` is
   multiplied by the one factor that brings it to 0.98: the limit holds at the issue instant and nowhere else, as written.
4. **C2's responsibilities** use the `G` in force just before the event.
5. **C3.** `M_j` is read at the source's own place from the field of the last 00:00 at or before it, clipped to `[1/4, min(4, 0.98/n_br)]`. Age in `2^(-(T - t_k)/H)` counts from the source's birth.
6. Rows at the same instant do not see each other. A base with `n_br` of 0.98 or more is refused.
7. **Fits.** Section 6 item 4: `(ψ_G, H_G)` on 5 × 4 points (`ψ_G` 0, 0.003, 0.03, 0.3, 3; `H_G` 10, 30, 100, 365 days), then a polish by Nelder-Mead. C3: `ψ_U` 0.03, 0.3, 3, `ℓ` 10, 30, 100 km and `H` 30, 365 days, then the same.
   `κ0` moves in both; every other parameter of the base stays. A fit is never below the base with its own best `κ0`, because `ψ = 0` is one of the points.

## Marks

Setting: the 4° box, law and curve of `default_setup("hard")`; targets from day 100 to 1,300; expected 1,000. Base for B4 to B8: E1's form with `η` 0.6, branching ratio 0.6, `α` 1.1, `c` 0.005 days, `ω` 0.1, `τ` 365 days, `d` 0.5 km², `γ` 1.2, `ρ` 0.8.
True values: C2 `ψ_G` 0.1, `H_G` 60 days. C3 `ψ_U` 0.5, `ℓ` 40 km, `H` 180 days. Seed 20270202 with the mark and catalogue number appended.

| Mark | Passes if |
|---|---|
| B1 nesting | On 8 catalogues, for a base of E1's form and one of E2's with a map: C1 with no refit, C2 at `ψ_G = 0` and C3 at `ψ_U = 0` give log rates within 1e-10 of the engine's and window compensators within 1e-7 relative of its exact method. C3 at `ψ_U = 0.5` agrees as closely with the engine when it is handed C3's multipliers as source weights |
| B2 slow check | On 5 small catalogues (60 to 200 targets), with the multipliers on: log rates within 1e-8, window compensators within 1e-6 relative, C1's factors within 1e-6, of a separate calculation in plain loops, with numerical integration of C2's compensator. It shares the kernel mass, the level steps and the kernel formulas' constants with the engine, and nothing with the comparators' code |
| B3 no look-ahead | On 4 catalogues, 50 instants each: rows at or after `t` deleted, altered or appended change **no bit** of any rate, factor, multiplier or window compensator that belongs to a time up to `t`. The same test finds a difference in a version of each comparator that is made to look one day (C1: one window) ahead |
| B4 C2 finds itself | 40 catalogues drawn from C2's own law. The pooled best `ln ψ_G`, `ln H_G`, `ln κ0` are each within 3 standard errors of the truth, `ψ_G` and `H_G` within a factor of 2. Twice the score's shortfall at the truth is below 7.81 on at least 34 of 40 |
| B5 C3 finds itself | The same for C3: `ψ_U`, `H` within a factor of 2, `ℓ` within 1.5; limit 9.49 on at least 34 of 40 |
| B6 C1 finds the scales | 40 catalogues from the base's law, C1 given a base with `μ0` × 0.7 and `κ0` × 1.3. At the last boundary the mean of the logarithm of each corrected factor is within 3 standard errors of 0 and within 0.05 |
| B7 own law | 200 catalogues each from C2's and C3's laws, at the truth: time-rescaling rejections at 0.05 in 2 to 9 %, and the mean compensator over the mean count within 3 standard errors of 1 |
| B8 the search | On B4's and B5's catalogues the declared search ends at most 0.1 nats below a polish begun at the truth, on at least 36 of 40, for C2 and for C3 |

**Described, not judged.** Gains of C1, C2 and C3 over the base on the last 360 days, everything fitted on the days before (base: only `μ0` and `κ0` fitted, the rest at the truth), 40 catalogues each in five worlds: nothing changes; `κ0` falls to 0.6 of
itself everywhere on day 700; `κ0` is half as large in the west; C2's own law; C3's own law. And how often each side of a limit binds.

**Cost.** Processor time of one evaluation of each on a SYNTHETIC catalogue of about 23,000 targets, beside E2's pass, and the passes a fit takes. Sections 9 and 11 of the design get a dated note.

Ceiling 4 processor hours for all of it, in batches that can be resumed. One batch of each part is timed first. If a part does not fit, its number of catalogues is cut before a result is read, and said.
A failed mark is reported as failed. A bug that a mark finds is fixed, the part run again in full with the same seeds, and both said.

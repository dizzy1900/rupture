# ADR-0092 — The background map of E2 in the recorded-event score

- **Status:** proposed
- **Date:** 2026-12-30 (UTC)
- **Extends:** [ADR-0091](0091-recorded-event-gradients.md), [ADR-0088](0088-fast-recorded-event-score.md) and [ADR-0078](0078-recorded-event-log-score.md). E0 and E1 are unchanged
- **Implements:** `docs/FORECASTER_DESIGN.md` § 4.3, the background of E2

## Context

E2 is E1 with a background that follows a map of past events, `μ(x) = μ0 [(1 − w_b)/|A| + w_b K_σ(x)]`, and with the exponent `η` on the
source weight, which ADR-0091 covers. The engine has a uniform background only. Track T5 judges every new model against E2.

## The readings chosen

The design defines `K_σ` in one sentence: "a Gaussian kernel density over **training-period** events weighted by their background probability
under E1, normalised on `A`, leave-one-out during fitting". Where that leaves a choice, this is the reading, and why.

1. **Normalised on `A` as a whole.** `K_σ(x) = Σ_j π_j g_σ(x, x_j) / Σ_j π_j P_j(σ)`, with `P_j(σ)` the mass of kernel `j` inside the polygon.
   The words describe the density, not each kernel. It is also ADR-0087's law, "the part outside is shared over the whole law in
   proportion", and it treats an event near the edge as the triggering kernel does. The other reading divides each kernel by its own `P_j`.
2. **Training-period events are E1's targets in the training window**: recorded, at or above the curve, from its start up to the cutoff, strictly. These are
   the events that have a background probability under E1. § 4.2 excludes rows below the curve as targets and as sources; § 8.1 lists
   the auxiliary period apart from training.
3. **The probabilities are fixed numbers**, `π_j = μ_E1 / Λ_E1(t_j, x_j)` at E1's fitted parameters. The words are "under E1", so they do not
   move while E2 is fitted and have no derivative.
4. **Leave-one-out removes the event from both sums**, so each `K_σ^(−i)` integrates to one over `A` too. It applies to a target that is
   itself in the map, whichever call scores it. A target after the cutoff sees the whole map.
5. **The Gaussian is one in distance on the sphere**, `exp(−r²/2σ²)`, `r` the great-circle distance the engine uses everywhere. `σ` is in kilometres.
6. **Inside training the map sees later training events**, because the design smooths over the whole training period. A
   score of training rows is therefore a fit and no forecast. The engine refuses such a window unless the caller says it is a fit.

Since every map integrates to one, `w_b` and `σ` move no compensator. Their derivatives there are zero by construction.

## Declared before the code

Constants in `rupture.pipelines.recorded_event_map_check` repeat these. None is to be loosened after a run.

**The map integrates to one.** Integral over a slanted five-sided polygon, by a cubature that shares nothing with the engine's boundary integral;
`σ` of 1, 5, 20, 100, 500 and 3,000 km; events within 5 km of the edge included; the whole map and leave-one-out maps: **within 1e-6 of 1**.

**Brute force.** Pair by pair in plain Python, `ln Λ` at every target **within 1e-10**. Fast against exact: `ln Λ` at every target within
1e-9, compensator within 1e-9 per target, every derivative within 1e-7.

**Finite differences**, by ADR-0091's rule: central differences of the exact pass at steps 1e-2 to 1e-5, 1e-6 at the best step, and a 30-fold fall of
the total's error from 1e-2 to 1e-3 unless it is under 1e-8 already. Both the exact and the fast derivatives are judged. A fit moves
`logit w_b` and `ln σ` besides ADR-0091's ten numbers. Base `w_b` = 0.4 and `σ` = 20 km; edges `w_b` 1e-4 and 0.999, `σ` 1, 200 and 2,000 km.
`Λ` is linear in `w_b`, so its derivative has to equal `Λ(1) − Λ(0)` within 1e-9 relative at `w_b` = 0, 0.4 and 1.

**Refused.** Each of the two derivatives times 1.001; the one in `σ` without the normaliser's part; the one in `w_b` with the event's own kernel left in. A map
holding an event at or after its cutoff is refused when it is built, and the look-ahead check has to find one that got past.

**Limits.** At `w_b` = 0 every rate, compensator and derivative of ADR-0091's ten has E1's bits. At `σ` of 1e4, 1e5 and 1e6 km the largest
`|ln Λ_E2 − ln Λ_E1|` falls at least 50-fold a decade and is below 1e-6 at the last.

**No look-ahead, bit for bit.** The whole recipe (E1's pass, the map, E2's pass) is redone each time. (a) 200 instants after the cutoff: rows after them deleted, altered or
appended. (b) 40 times: every row from the cutoff on deleted, altered or joined by others. No value before the change may move, derivatives included.

**E0 and E1** scores, by both methods, and their derivatives keep the bits they had at `f3f587a`.

**Recovery (SYNTHETIC).** 12 catalogues an arm, in the 4° box of `synthetic.default_setup`, hard thinning, drawn from the model's own
intensity with `η` = 0.7. The clustered background is 60 % Gaussian of 10 km about 12 random centres and 40 % uniform.

| Arm | Background | Fit | Marks |
|---|---|---|---|
| `known` | days 0 to 800 clustered; map from days 100 to 800, E1 at the truth; days 800 to 2,800 drawn from E2 with that map, `w_b` 0.6, `σ` 15 km | all 12 on days 800 to 2,800, 3 starts displaced as in ADR-0091 and ±1 in `logit w_b`, ±0.7 in `ln σ` | ADR-0091's: 90 % of starts succeed; best score at least the truth's; every mean error within 4 standard errors |
| `own` | clustered throughout | the design's recipe: E1 on days 100 to 2,100, map, then E2 on the same days with leave-one-out, from E1's optimum, 2 starts | mean `w_b` error within 0.1 and mean `ln σ` error within 0.25 of the oracle's; 90 % of starts succeed |
| `uniform` | uniform throughout | as `own` | E2's best is not more than 0.01 nats below E1's. The rest is reported without a mark |

- *Oracle*: no `σ` is "true" where a map is smoothed from the events themselves. The oracle is the `(w_b, σ)` whose map is closest to the true background density, by
  the integral of `f ln[(1 − w_b)/|A| + w_b K_σ]` over the region, `f` the truth.
- The box is ADR-0091's, with `logit w_b` in [−12, 12] and `σ` in [0.1, 1e4] km. Ending on it is a failure in `known` and `own`. In `uniform` it is an answer.
- `own` and `uniform` also report E2's gain over E1 per target on days 2,100 to 2,800, not used in the fit.

**Cost**, SCEDC_20 before 1998-01-01, E2 at declared parameters, `w_b` 0.5 and `σ` 20 km, fast: **under 120 s** of processor time and 8 GB for a pass, and
**at most twice that pass** with all twelve derivatives. No score or derivative of real rows is printed.

### Changed before the judged run, after trial fits and a review

No mark or tolerance above changed. An earlier version had fitted seven catalogues, of which three were looked at: two of `own` and one of `known`. The judged run draws **new
catalogues** from another random stream, so none of them had been seen.

1. **A failure rule of the code was relaxed.** As first committed (`7d0f12a`) the code failed every start of a catalogue whose E1 ended on its box; the text above did
   not say what happens then. On a clustered background E1 is the wrong model, and its `τ` ran to the edge, 1e8 days. That is still E1's maximum, so the
   recipe now goes on from it. Only that one ending is let through; how often it happens is reported.
2. **A start was added and is judged by nothing.** From such an E1, E2 keeps the endless `τ` and ended 11 and 4 nats below its best score. The two declared starts
   differ in `w_b` and `σ` only, so they agree with each other and the 90 % mark cannot see it. Where E1's `τ` exceeds the length of the fitting
   window, the first declared start is repeated with `τ` at 365 days and reported beside the others.
3. **A departure from the design was corrected.** The first version fitted E1 with `η` free. The design's E1 has `η` = 1 and frees it with the map, for E2. The
   run was stopped, and all three arms start again.

Two choices the text above left out: E1 is started once, from the true parameters; and E2's starts are displaced about `w_b` 0.5 and `σ` 15 km, which is not far from the
answer. The linearity check takes `Λ(1) − Λ(0)` with aftershocks switched off, since they are the same at both ends and swamp the difference; with them in, its rounding
was 1.6e-9.

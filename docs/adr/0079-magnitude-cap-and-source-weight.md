# ADR-0079 — Source weights come from a bounded magnitude law, and α ≥ β is admitted under one

- **Status:** proposed
- **Date:** 2026-12-24 (UTC)
- **Scope:** the recorded-event score of ADR-0078 and nothing else. The `etas` adapter is unchanged.
- **Differs from, for that scope:** [ADR-0073](0073-etas-i-issuance-and-likelihood.md) decisions 3
  (α ≥ β refused) and 4 (a maximum magnitude refused)
- **Related:** ADR-0080 (proposed on another branch: which magnitude tail each region gets),
  [ADR-0066](0066-etas-i.md)

## In short

- The source weight is computed from one declared, bounded magnitude law, and `α ≥ β` is then
  admitted.
- **Up to one unit above the reference magnitude the weight is confirmed by simulation** (SYNTHETIC),
  to 0.2 % in all four arms.
- **Beyond one unit it rests on an identity alone.** No arm is resolved there, and the one arm with
  `α > β` came out about 3 % low. That run's standard error was too small: with the exact one it is
  1.7 standard errors from 1, and 20,000 fresh catalogues give 0.996 ± 0.018. No bias was found.

## Context

Where a catalogue is incomplete, a recorded event stands in for the ones missed around it. ADR-0073
weights it by `exp((β − α)Δ)`, with `Δ` the height of the completeness threshold above the
reference magnitude. That factor assumes magnitudes without an upper bound, and three things follow.

- It exists only for `α < β`. Beyond that the expected number of aftershocks is infinite, although
  the formula still returns a number.
- The number of direct aftershocks has infinite variance whenever `α ≥ β/2`. The published Türkiye
  and Nepal fits are both there, so a seed can decide a simulated comparison.
- ADR-0073 could not judge its own check for `Δ > 1`.

This ADR fixes the mechanism. The values, meaning where the tail bends or stops in a given region,
belong to ADR-0080.

## Decision

1. **Every model in a recorded-event comparison shares one declared magnitude law**, a probability
   `p_k` for each magnitude bin (`rupture.domain.recorded_events.BinnedMagnitudeLaw`). It is frozen before
   anything is scored. The requirement is that `Σ p_k e^{2αk·dm}` stays bounded as the table is
   extended. A hard cap does that; so does the tapered law ADR-0080 proposes.
2. **The weight of record** for a source judged at level `l` is

   ```
   w_l = A_0(α) / A_l(α),     A_l(α) = Σ_{k ≥ l} p_k e^{αk·dm}
   ```

   the aftershocks expected from an event of any magnitude, over those carried by magnitudes that
   reach the threshold. For a capped Gutenberg-Richter law with range `D` and `u = β − α` it is
   `(1 − e^{−uD}) / (e^{−uΔ} − e^{−uD})`, which for `α < β` tends to
   ADR-0073's factor as `D` grows. For `α > β` it tends to 1 instead: the largest events carry nearly
   all the triggering, and they are recorded.
3. **`α ≥ β` is admitted** in the recorded-event score. The weight is then finite and still above 1.
   For sources more than one unit above the reference this rests on the identity below and not on a
   simulation that passed. A result that depends on such sources should say so.
4. **No clip.** The largest weight, and the share of expected triggering carried by weights above 10,
   are reported with every score. The engine's `weight_clip` is for sensitivity runs.
5. **The gradual form**, for the secondary model that keeps every recorded row as a source, is
   `W(t) = A_0(α) / Σ_k p_k π_k(t) e^{αk·dm}`, where `π_k(t)` is the probability that an event in bin
   `k` at `t` is recorded. A yes-or-no detection law turns it into `w_l`.
6. **A branching ratio is quoted with its magnitude law.** The fitted `k0` and `α` imply different
   ratios under different tails.
7. **An event above the top bin is an error, not a rounding problem.** The engine refuses to score a
   catalogue that holds one, and `BinnedMagnitudeLaw.from_quiet_training` refuses to be fitted on one. A
   hard cap can be contradicted by the next earthquake; a taper tabulated far enough cannot. That
   is a reason to prefer ADR-0080's form when a value is declared.
8. **ADR-0073 stands for the adapter.** `etas_mizrahi.py` still refuses `α ≥ β` and `m_max` where a
   source has `Δ > 0`. Lifting that is a separate change with its own check.

## Why the weight is right

The threshold at `t` is set by rows recorded before `t`, and magnitudes are independent of the past.
So for an event at `t` of unknown magnitude,

```
E[ 1{k ≥ l} · w_l · κ_k ] = w_l Σ_{k ≥ l} p_k κ_k = Σ_k p_k κ_k
```

with `κ_k ∝ e^{αk·dm}` the expected aftershocks. This is exact at every level for any law with a
finite `A_0`. The tests hold it to 1e-12 for each arm below and to 1e-9 for a tapered law. Simulation
is there to check something else: that catalogues in which each recorded event raises the threshold
for the next behave as the argument says. It has done so only up to one unit.

## Evidence

[`evidence/magnitude_cap_synthetic.json`](../evidence/magnitude_cap_synthetic.json). All of it is
SYNTHETIC: magnitudes stop at 7.45, the process and the completeness curve are declared. The table
gives the direct aftershocks expected from recorded events over 30-day forecasts, divided by those
expected from every event.

**Rule** (`verdict` in `rupture.pipelines.synthetic_magnitude_cap`). A ratio passes within 0.02 of 1
and within three standard errors. It fails outside either. Where three standard errors exceed 0.02,
a ratio that is not outside both is unresolved. The file was written by an earlier form of the rule,
which called every such row unresolved whatever its value. The present rule changes three of its
rows, none of them the weight of record: no weight in `steep` (0.39 ± 0.01) and in `beyond` (0.62 ±
0.01), and ADR-0073's factor in `beyond` (0.40 ± 0.02), all for Δ > 1, now fail. The file is not
edited; a test lists the three.

| Arm | α/β | Catalogues | Missed | Weighted, Δ ≤ 1 | Weighted, Δ > 1 | No weight, Δ ≤ 1 | ADR-0073 factor, Δ ≤ 1 |
|---|---|---|---|---|---|---|---|
| declared | 0.43 | 40,000 | 15 % | 0.9988 ± 0.0007, passes | 1.008 ± 0.016, **unresolved** | 0.61 | 0.996 |
| steep | 0.85 | 20,000 | 30 % | 0.9993 ± 0.0018, passes | 1.012 ± 0.022, **unresolved** | 0.81 | 0.948 |
| beyond | 1.10 | 20,000 | 43 % | 0.9996 ± 0.0018, passes | 0.968 ± 0.011, **unresolved** | 0.92 | 0.819 |
| soft detection | 0.43 | 20,000 | 6 % | 0.9999 ± 0.0002, passes | 0.994 ± 0.010, **unresolved** | 0.91 | not applicable |

- **Up to one unit above the reference magnitude the weight passes in every arm**, `α > β` included.
  ADR-0073's factor fails in all three arms where it was applied, by 0.4 % at `α/β` = 0.43 and by
  18 % at 1.10. It was derived for magnitudes without a cap, so this shows what it costs on a capped
  process, a use ADR-0073 itself refuses.
- **Beyond one unit the simulation confirms the weight in no arm**, as in ADR-0073. A cap makes the
  variance finite but not small: a single catalogue can hold 23 % of it.
- **`beyond` is about 3 % low in that range**: 0.968 ± 0.011, bootstrap interval 0.947 to 0.991, and
  below 1 in eight of ten equal parts of the run. The specification's own test asks for a ratio within
  0.02 of 1 there, and this arm does not meet it. The identity leaves no room for such a bias in the
  mean. The difference was examined afterwards; see below.
- The run was meant to reach 320,000 catalogues in `declared`. It was stopped at 40,000 for lack of
  machine time. More catalogues for `beyond` were queued after its result was seen; none ran.

**The 3 % in `beyond`, examined.** SYNTHETIC,
[`evidence/recorded_event_gate_diagnosis.json`](../evidence/recorded_event_gate_diagnosis.json), rule
committed before the runs (`9595bae`). Given the past, one event's contribution to the difference has
mean zero and a variance known exactly from the magnitude law.

| Catalogues | Ratio, Δ > 1 | Sample standard error | Exact standard error | Distance from 1 |
|---|---|---|---|---|
| the 20,000 above, same seed | 0.968 | 0.011 | 0.018 | 1.7 |
| 20,000 fresh | 0.996 | 0.016 | 0.018 | 0.2 |
| both, pooled (not declared) | 0.983 | 0.010 | 0.013 | 1.4 |

- *Established:* the sample standard error was too small, by a factor of 1.6. Almost all of the variance
  comes from rare events more than 3 units above the reference, which a sample may hold too few of,
  and then it understates both the sum and its spread.
- *No bias was found.* No magnitude band lies more than 3 standard errors out in either set (largest: 2.8,
  bins 20 to 29, first set; 0.4 for the same bins in the fresh one). Of the 0.032 shortfall, 0.028
  is in the top band.
- *Still **unresolved** by the rule above*, which needs three standard errors within 0.02: a bias of
  a few per cent is not excluded by simulation. The table above keeps its sample errors, as run.

**How far the cap sets the spread.** Variance of the number of direct aftershocks per event, exact,
all other parameters fixed (branching ratio in brackets):

| Cap above the reference | declared | steep | beyond |
|---|---|---|---|
| 3.0 | 0.7 (0.56) | 2.4 (0.47) | 3.5 (0.31) |
| 4.5 | 0.8 (0.57) | 24 (0.57) | 206 (0.57) |
| 6.0 | 0.9 (0.57) | 267 (0.63) | 12,974 (0.94) |
| 7.5 | 1.0 (0.57) | 2,992 (0.67) | 818,579 (1.45) |

With `α ≥ β` the declared top magnitude decides whether the process is stable at all.

## What is approximate

- **The mean is right, not each case.** The largest weight in these runs was 191.
- **Finite is not small.** `beyond` has a finite variance only because of the cap, and the cap sets its
  size.
- **Numbers only.** The missed events are placed with the spatial spread of the larger recorded
  events that stand in for them, as ADR-0073 notes.
- **A weight that is unbiased for expected aftershocks need not improve a score.** ADR-0078 reports
  what it does there.

## Alternatives considered

- **Keep the uncapped factor and refuse `α ≥ β`.** Rejected here: a fit may land there, and the
  comparison would then have no ETAS-I in it.
- **Clip the weight.** Rejected as the form of record: a clip is biased by construction and its value
  would be a tuning knob. Kept for sensitivity runs.
- **Weight each event by one over its own detection probability.** Rejected: with a yes-or-no
  detection law every recorded event would get weight 1 and nothing would be corrected.

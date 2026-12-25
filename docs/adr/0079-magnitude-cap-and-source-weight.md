# ADR-0079 — Source weights come from a bounded magnitude law, and α ≥ β is admitted under one

- **Status:** proposed
- **Date:** 2026-12-24 (UTC)
- **Scope:** the recorded-event score of ADR-0078 and nothing else. The `etas` adapter is unchanged.
- **Differs from, for that scope:** [ADR-0073](0073-etas-i-issuance-and-likelihood.md) decisions 3
  (α ≥ β refused) and 4 (a maximum magnitude refused)
- **Related:** ADR-0080 (proposed on another branch: which magnitude tail each region gets),
  [ADR-0066](0066-etas-i.md)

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
   `p_k` for each magnitude bin (`rupture.domain.recorded_events.MagnitudeLaw`). It is frozen before
   anything is scored. The requirement is that `Σ p_k e^{2αk·dm}` stays bounded as the table is
   extended. A hard cap does that; so does the tapered law ADR-0080 proposes.
2. **The weight of record** for a source judged at level `l` is

   ```
   w_l = A_0(α) / A_l(α),     A_l(α) = Σ_{k ≥ l} p_k e^{αk·dm}
   ```

   the aftershocks expected from an event of any magnitude, over those carried by magnitudes that
   reach the threshold. For a capped Gutenberg-Richter law with range `D` and `u = β − α` it is
   `(1 − e^{−uD}) / (e^{−uΔ} − e^{−uD})`, which tends to ADR-0073's factor as `D` grows.
3. **`α ≥ β` is admitted** in the recorded-event score. The weight is then finite and still above 1.
4. **No clip.** The largest weight, and the share of expected triggering carried by weights above 10,
   are reported with every score. The engine's `weight_clip` is for sensitivity runs.
5. **The gradual form**, for the secondary model that keeps every recorded row as a source, is
   `W(t) = A_0(α) / Σ_k p_k π_k(t) e^{αk·dm}`, where `π_k(t)` is the probability that an event in bin
   `k` at `t` is recorded. A yes-or-no detection law turns it into `w_l`.
6. **A branching ratio is quoted with its magnitude law.** The fitted `k0` and `α` imply different
   ratios under different tails.
7. **An event above the top bin is an error, not a rounding problem.** `MagnitudeLaw` refuses it. A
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
adds one thing: that catalogues in which each recorded event raises the threshold for the next do
behave as the argument says.

## Evidence

[`evidence/magnitude_cap_synthetic.json`](../evidence/magnitude_cap_synthetic.json). All of it is
SYNTHETIC: magnitudes stop at 7.45, the process and the completeness curve are declared. The table
gives the direct aftershocks expected from recorded events over 30-day forecasts, divided by those
expected from every event. A ratio passes within 0.02 of 1 and within three standard errors; where
three standard errors exceed 0.02 the row is unresolved, whatever its value.

| Arm | α/β | Catalogues | Missed | Weighted, Δ ≤ 1 | Weighted, Δ > 1 | No weight, Δ ≤ 1 | ADR-0073 factor, Δ ≤ 1 |
|---|---|---|---|---|---|---|---|
| declared | 0.43 | 40,000 | 15 % | 0.9988 ± 0.0007, passes | 1.008 ± 0.016, **unresolved** | 0.61 | 0.996 |
| steep | 0.85 | 20,000 | 30 % | 0.9993 ± 0.0018, passes | 1.012 ± 0.022, **unresolved** | 0.81 | 0.948 |
| beyond | 1.10 | 20,000 | 43 % | 0.9996 ± 0.0018, passes | 0.968 ± 0.011, **unresolved** | 0.92 | 0.819 |
| soft detection | 0.43 | 20,000 | 6 % | 0.9999 ± 0.0002, passes | 0.994 ± 0.010, **unresolved** | 0.91 | not applicable |

- **Up to one unit above the reference magnitude the weight passes in every arm**, `α > β` included.
  ADR-0073's factor fails in all three arms where it applies, by 0.4 % at `α/β` = 0.43 and by 18 %
  at 1.10.
- **Beyond one unit nothing is settled by simulation**, as in ADR-0073. A cap makes the variance
  finite but not small: a single catalogue can hold 23 % of it. What supports the weight there is
  the identity above, not these runs.
- **`beyond` sits 2.8 standard errors below 1 in that range.** The identity says that is chance, and
  the runs cannot confirm it.
- The run was meant to reach 320,000 catalogues in `declared`. It was stopped at 40,000 for lack of
  machine time. More catalogues for `beyond` were queued after its result was seen; none ran.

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

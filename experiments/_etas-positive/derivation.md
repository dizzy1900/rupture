# What a "positive" ETAS fit keeps and loses

**Our derivation, not the authors'.** Their paper could not be opened ([sources](sources.md)). Two agents derived this separately from the stated principle; the second did not see the first's. Where they differed is at the end.

## Notation

Magnitudes in bins `k` of width `δ` with tail `q_k = P(bin ≥ k)`. `Λ` is the rate given everything that happened, `Λ_R` its mean given the recorded rows. `k_prev` is the bin of the last recorded row before `t`.
`A_k(α)` is the expected productivity carried by bins from `k` up, and `n = κ0 A_0(α)` the branching ratio.

## 1. The targets are repaired exactly

**If** the detection threshold set by each recorded event never rises afterwards and never exceeds that event's own magnitude, and detection is sharp and the same everywhere, **then no event at or above `k_prev` is missed**:
the last recorded event was itself above every older threshold, those only fall, and its own cannot exceed it.

So the events with `k > k_prev` are chosen by a rule fixed before each instant, and

`S₊ = Σ_{k_i > k_prev} [ln Λ_R(t_i, x_i) + ln p_{k_i}] − Σ_gaps q_{k_prev + 1} ∫ Λ_R`

is a proper partial likelihood. **It is the recorded-event score of ADR-0078 with the declared level replaced by "last recorded magnitude plus one bin".** The rows that are not targets still set the level. It needs no completeness curve, and a wrong one cannot touch it.

The same holds for each interval from an event to the next larger one. Their sum counts a target once for every interval it ends. It is unbiased where one interval is, but it is no longer a likelihood: its curvature gives no standard error.

It breaks if a small recorded event hides a larger later one, if detection is soft, or if it **differs from place to place**: after a M6 in the south, a M3 recorded in the north says nothing about a M3.2 in the south.

## 2. The history is not

`Λ_R` holds a term for aftershocks of events nobody recorded, and that term depends on the detection law. Leaving it out is a choice, and each choice is wrong in its own way:

| Sources | What is lost |
|---|---|
| all recorded, weight 1 | The rate is always too low. Orphaned aftershocks follow large events, so they are given to those: `α` and `n` too high, or `p` too low |
| positive only, weight `A_0/A_{k_prev+1}` | Right on average and wrong each time. Noise in the rate is not harmless: it lowers `n` and raises `μ`, **even where nothing is missing** |

An intensity that is right in the mean is not enough: the fit is unbiased only if it is right given its own value.

## 3. What can be recovered

- **`β`**: yes, from `k − k_prev` alone.
- **`μ`, `κ0`, `α`, `p`**: identifiable if `Λ_R` is right. It is not when parents are missing.
- **`c`**: poorly. Straight after a large event almost no event is larger still, so there is hardly any information there.
- **The threshold itself**: no.

## 4. The price

With nothing missing the share of targets kept is `1/(1 + e^{βδ})`: 0.443 for b = 1 and `δ` = 0.1. Standard errors grow by about 1.5.

## 5. A forecast

The fit gives parameters, and those give a forecast like any other's. `S₊` itself scores only the next event larger than the last, one step ahead. It gives **a yardstick that needs no curve**, the same for every model. It cannot score a multi-day forecast.

## 6. Differences between the two derivations, and how they were settled

- **The top bin.** One capped the level at the law's top bin; the other called that an error, since it admits an equal event. Both hold: under the condition of section 1 an equal event is always recorded, so the cap is harmless there. The code does not cap.
- **Direction of the bias.** The first expected `n` too low and `μ` too high everywhere. The second showed by a small simulation in time only that with missing events `α` and `n` come out too **high**. The second is adopted as the expectation.
- **Next larger or next.** Both derived the next event. The authors' abstracts say next *larger*. Both are tested.

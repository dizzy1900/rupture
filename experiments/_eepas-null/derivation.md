# Must ordinary clustering give EEPAS a gain over a smoothed map?

Written 2026-12-31. The lead's note was written before the [independent derivation](derivation-independent.md) was read. Nothing here is simulated evidence.

## The lead's note, as written first

Let the true rate, given only events older than the lag L, be `Λ(x)(1 + δ)` with `E δ = 0`. Over a **perfect** long-term map the best lagged model gains
`E[(1+δ) ln(1+δ)] ≥ 0` a target (Jensen), about `Var(δ)/2` when small. So the direction is positive. In the clumpy regime the gain is about `F ln(rate contrast)`, where
`F` is the share of targets descended from events already older than L. The Omori share left after L is `(1 + L/c)^(1-p)`: 0.43 for c = 0.01 d, p = 1.1; 0.18 for p = 1.2.
It rises with the branching ratio and falls with the lag. With independent magnitudes it does not depend on the target magnitude, and **no build-up before the target is needed**.
A broad lognormal looks like 1/t over its body, so EEPAS should catch most of the time decay. My guess was 0.1 to 1 nats a target.

## What the independent derivation adds, and how the two are settled

| Point | Lead | Independent | Settled |
|---|---|---|---|
| Direction | positive | cannot be negative at the best parameters, since `μ = 1` returns the map; positive under ETAS | agreed. Out of sample a fit costs about `k/2N`, 0.03 for five parameters and 85 targets |
| Is clustering needed? | assumed a perfect map, so yes | **no**: the published map sums only M ≥ 7.45 with a very wide kernel, and EEPAS sums M ≥ 5.95 with a compact one | **the independent answer is right; the lead's note missed it.** The worlds need one without clustering, and a sharp static map as a rival |
| Size of the clustering part | 0.1 to 1 | 0.00 to 0.07 for n ≤ 0.5, 0.1 to 0.2 for n = 0.8; `≈ 2.5 φ*²`, `φ* = n q/(1 - n G(L))` | left to the simulation. The lead's survival share ignored that the catalogue is finite: `q` is 0.12 to 0.18, not 0.18 to 0.43 |
| Branching ratio | rises | about n², steeper near 1 | agreed |
| Lag | falls | a year instead of 50 days cuts it 3 to 5 times | agreed |
| Target magnitude | no effect | none at first order; the **input** threshold matters through `10^(-(b - α)Δm)` | agreed; so simulate from the published lower magnitude and then discard |
| Share EEPAS catches | most of the decay | about all at n = 0.8, unmeasurable below | open |

**Prediction before any code: most of a false gain should come from the map and not from clustering.** The size of that part depends on how earthquakes are spread along plate
boundaries, which no derivation gives. The plan ties it to the published gain of the smoothed map over a uniform one.

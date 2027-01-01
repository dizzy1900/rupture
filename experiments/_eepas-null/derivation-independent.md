*Written by an agent that had not seen the lead's derivation. Its toy scripts were scratch and are not kept: its simulated figures are indications, not evidence.*

# TASK C: independent derivation, EEPAS versus PPE versus lagged ETAS in an ETAS world

I did not read `experiments/_programme-review`, `docs/PROGRAMME_REVIEW.md` or other notes in the scratch directory. A file-name search showed that `docs/evidence/programme_power.*` mentions EEPAS; I did not open it.

Labels:
- **[D]** derived here.
- **[S]** my toy simulation, about 45 s CPU in total. Scripts are in `(scratch, not kept) ` (`sim.py`; variants `simv.py`, `simw.py`).
- **[P]** published number, with source.

## Bottom line

1. **The best-parameter EEPAS gain over PPE cannot be negative, and in an ETAS world it is positive.** It is also positive in a pure Poisson world (n = 0). "EEPAS beats PPE" is therefore not evidence of precursory scale increase.
2. **In my toy world almost all of that gain is map sharpening, not time dependence.** EEPAS over PPE is +0.46 to +0.67 nats/target for n = 0.2 to 0.8, and **+0.64 to +0.68 at n = 0** [S]. Replacing PPE by a better static map earns +0.48 to +0.71 on its own.
3. **The time-dependent part is small.** With a sharp map, lagged ETAS earns about 0.00 to 0.02 (n = 0.2, or n = 0.5 with p = 1.05 or 1.3, or alpha = beta), 0.04 to 0.07 (n = 0.5, p = 1.2, alpha/beta = 0.8), and 0.10 to 0.22 (n = 0.8).
4. **EEPAS beats lagged ETAS in the ETAS world if that ETAS uses PPE as its background**, by +0.14 to +0.54 per target. With the same sharp background on both sides the difference is about 0 to +0.07. The test means nothing unless both arms share an equally sharp background.
5. **Power is poor.** For a true EEPAS advantage of 0.4 / 0.6 / 0.8 per target and sd 1.0, power at 2.5 % one-sided is 0.20 / 0.40 / 0.62 on 10 targets and 0.38 / 0.70 / 0.91 on 19.

## (a) Sign

**Set-up.** Write P for the PPE density and S for the EEPAS transient density, both normalised to the target count N. Let λ = (1−ε)P + εS with ε = 1−μ. Gain per target:

I(ε) = E_target[ln(1 + ε(S/P − 1))] − (N̂_λ − N̂_P)/N

**Nesting [D].** μ = 1 returns PPE exactly, so max I ≥ 0 for any true process. The *fitted* model scored out of sample has expected gain I_max − k/(2N_train), which can be negative if I_max is small. With k = 7 and N_train = 85 the penalty is 0.041.

**Small-gain expansion [D].** I ≈ εA − ½ε²B, where
- A = E_target[S/P] − 1,
- B = E_target[(S/P − 1)²],
- I_max ≈ A²/(2B) if the optimum is interior.

**Second-order intensity [D].** For the conditional mean of past inputs given a target at (t, x):

E[S/P] = ∫∫ η f(τ) h(r) · [Λ(x′)Λ(x) + C(τ, r)] / [P(x)Λ(x)]

- C(τ, r) is the ETAS covariance density at lag τ > L. It is ≥ 0 at every lag because the triggering kernel is non-negative (Hawkes-process result; from memory, unverified).
- If PPE equals the true long-run map, the Λ·Λ term cancels, up to smoothing by h, and A = ∫∫ f h C/(PΛ) > 0. EEPAS then gains whenever its lag and distance windows overlap C.
- If PPE is blurred or noisy, the Λ·Λ term does not cancel. It adds a positive static contribution even when C = 0.

**Do "foreshocks" have to exist as such? No [D].**
- With iid magnitudes, any input's descendant is M ≥ 7.45 with probability 10^(−b(7.45−5.95)) ≈ 0.032, whatever the parent's size. A target larger than its parent is ordinary in ETAS.
- C factorises in magnitude: parent weight 10^(αm), child weight Gutenberg-Richter (GR). There is no preferred magnitude step.
- EEPAS's g(m|m_i) is therefore misspecified. That lowers its share but does not change the sign.
- If targets larger than their parent were forbidden, only inputs above the target size could contribute. The magnitude coupling with a_M > 0 would then earn nothing and the time-dependent part would shrink towards zero.

## (b) Scaling

**Triggered mass beyond the lag [D]**

- Omori fraction between L and catalogue length T: q(L,T) = (1+L/c)^(1−p) − (1+T/c)^(1−p)
- Fraction of targets directly triggered by observed inputs older than L: φ = n q v
- v = 10^(−(b−α₁₀)(m_in − m_0,true)) is the share of triggering from parents above the input threshold (α₁₀ = α/ln 10; v = 1 in the stated world). For α = β, v falls only linearly with the threshold.
- Unobserved intermediate generations inside the lag multiply this: **φ\* ≈ n q v / (1 − n G(L))**, with G(L) = 1 − (1+L/c)^(1−p)

Check [S]:
- Simulated φ matches n·q: 0.060 vs 0.060 (n 0.5, p 1.2); 0.078 vs 0.077 (0.5, 1.05); 0.138 vs 0.142 (0.8, 1.1); 0.033 vs 0.031 (0.5, 1.3).
- Fitted productivity multiplier versus predicted 1/(1−nG): 1.5 to 2 vs 1.7 (n 0.5, p 1.2) and 3.0 vs 2.9 (n 0.8, p 1.2). Poorer elsewhere: 1.0 vs 1.9 at p 1.3; 1.5 vs 1.8 at n 0.8, p 1.1.

**Gain [D, constant from S].** With a sharp map,

**I_ETAS,lag ≈ ½ V φ\*²,** V = ∫S²/P − 1 ≈ 1/(effective number of magnitude-weighted inputs per kernel volume)

The simulations give ½V ≈ 1.4 to 5.5. I use 2.5, good to a factor of about 2.5. The quadratic form saturates towards φ\*·(ln(local gain) − 1) when φ\* is large.

q at c = 0.01 d, T = 30 yr:

| p | q, L = 50 d | q, L = 365 d | φ\* (I), n = 0.3 | φ\* (I), n = 0.6 | φ\* (I), n = 0.9 |
|---|---|---|---|---|---|
| 1.05 | 0.154 | 0.093 | 0.05 (0.007) | 0.12 (0.03) | 0.20 (0.10) |
| 1.10 | 0.178 | 0.101 | 0.06 (0.010) | 0.16 (0.07) | 0.33 (0.27) |
| 1.20 | 0.120 | 0.060 | 0.05 (0.006) | 0.14 (0.05) | 0.41 (0.4) |
| 1.30 | 0.062 | 0.027 | 0.03 (0.002) | 0.08 (0.02) | 0.33 (0.3) |

(I in nats/target at L = 50 d. The n = 0.9 column, especially p ≥ 1.2, is extrapolated beyond where I trust the quadratic.)

**Dependence, parameter by parameter**

| Quantity | Effect |
|---|---|
| n | roughly n² at small n, steeper near 1 through 1/(1−nG)² |
| p | peaks near 1.1 to 1.2. Small p spreads triggering over centuries; large p puts it all inside the lag |
| c | enters as (L/c)^(1−p), so smaller c lowers q. Weak |
| L | 50 to 365 d cuts q by 1.7 to 2.3, so I by about 2.7 to 5 |
| α/β | φ unchanged if all parents are observed. Larger α concentrates triggering in few big parents, giving higher V but rarer events. For α < β, v < 1 |
| target threshold | none to first order (iid magnitudes). Only N changes, by 10^(−b) per unit |
| input threshold | through v only: 10^(−(b−α₁₀)) per unit |
| years T | q grows only like −T^(1−p) (p 1.1: 0.160, 0.178, 0.188 at 15, 30, 45 yr). A longer record sharpens the PPE map and *reduces* the EEPAS static advantage |
| map sharpness | dominant. The static term is of order 0.5 nats, about ten times the time-dependent one |

**Why PPE is a blurred map [D].**
- The kernel 1/(π(d²+r²)) has log-divergent mass.
- Over the sphere its integral is ln(1 + 4R²/r²), about 12 for r = 30 km. Only about 1/6 to 1/3 of its mass lies within 100 km for r = 30 to 10 km, and half lies beyond roughly 600 km.
- The EEPAS normal kernel is compact, so EEPAS wins on space alone.

**A worked local gain [D].** M8 parent, n = 0.5, p = 1.2, α/β = 0.8.
- It produces about 0.18 direct offspring of M ≥ 7.45 over all time.
- Rate at 50 d: about 0.05/yr, half within about 40 km.
- Background there: about 0.0025/yr (4/yr spread over 8×10⁶ km²).
- Ratio: about 9 at 50 d, 0.9 at 1 yr, 0.1 at 5 yr. The useful window is about one year after an M8.

**Global parameter values**
- [P] ETAS with spatially varying background, global M ≥ 5: n = 0.45, a = 1.39 (ln units, so α/β ≈ 0.60 for b = 1), 1+ω = 1.06, log₁₀c = −2.08 d, exponential taper log₁₀τ = 3.41 d, ρ = 1.03, γ = 0.99, log₁₀d = 1.93, 1013 background events/yr. With a *uniform* background the same data give n = 1.15. Nandan et al., "Is seismicity operating at a critical point?", Table 1, https://arxiv.org/pdf/2012.06013. PDF opened; table and parameter text read, not every page.
- [D] Raising the threshold from 5.0 to 5.95 gives v ≈ 0.42, so effective n ≈ 0.19. My "Nandan-like" case uses 0.2. On these values the honest time-dependent gain is about zero.
- [P] Subduction zones: α ≈ 2.3, c ≈ 0.03 ± 0.01, p ≈ 1.21 ± 0.08. Zhang, Werner & Goda 2020, doi 10.1785/0120190121. **Search summary only.**

## (c) Lagged ETAS, EEPAS share, parameter drift

**Toy world [S]**
- 40 plate-boundary arcs of 1250 km on a sphere, 40 km across-strike sd, lognormal rate variation along strike.
- Aim 125 events/yr M ≥ 5.95 (realised 66 to 124), 45-yr catalogue, targets in the last 30 yr, 5 catalogues pooled, 323 to 631 targets per case.
- True ETAS kernels, 2 free numbers (triggering multiplier, mixing share).
- PPE sums over all inputs with weight (m − 5.95).
- EEPAS b_M = 1 and b_A = 0.35 fixed, 7 parameters fitted. "Published" bounds follow the Italy study.

Nats per target:

| Case (n, p, α/β) | static map over PPE | EEPAS over PPE (published / wide bounds) | ETAS over PPE, PPE background | ETAS over sharp map | EEPAS over sharp map |
|---|---|---|---|---|---|
| 0 (Poisson) | 0.71 | 0.64 / 0.68 | none | none | 0.043 |
| 0.2, 1.06, 0.6, tapered | 0.68 | 0.56 / 0.56 | 0.10 | 0.003 | 0.024 |
| 0.5, 1.05, 0.8 | 0.64 | 0.56 / 0.56 | 0.16 | 0.014 | 0.044 |
| 0.5, 1.2, 0.8 | 0.60 | 0.46 / 0.47 | 0.16 | 0.044 | 0.060 |
| 0.5, 1.2, 1.0 | 0.68 | 0.67 / 0.67 | 0.13 | 0.021 | 0.080 |
| 0.5, 1.3, 0.8 | 0.64 | 0.57 / 0.57 | 0.07 | 0.007 | 0.050 |
| 0.8, 1.1, 1.0 | 0.58 | 0.54 / 0.54 | 0.26 | 0.10 | 0.15 |
| 0.8, 1.2, 0.8 | 0.48 | 0.53 / 0.57 | 0.39 | 0.22 | 0.25 |

- Standard errors: about 0.03 to 0.05 for EEPAS over PPE, 0.01 to 0.04 for EEPAS over the sharp map.
- The ETAS multiplier sat at its cap of 4 in most PPE-background cases. Raising the cap for (0.5, 1.2, 0.8), on a different three-catalogue run, gave 0.22 with an optimum of 6. That is triggering kernels being misused to repair the map.
- **Subtract the n = 0 row.** EEPAS "earns" 0.043 over my sharp map with nothing to find (residual map repair plus about 0.006 of overfit). Net time-dependent EEPAS gain is then about −0.02 to +0.04 for n ≤ 0.5, and about +0.11 and +0.21 for n = 0.8.
- **Share of the ETAS gain captured:** roughly all of it at n = 0.8; not measurable at n ≤ 0.5, where both numbers are within noise. I expected a clear loss from the normal/lognormal kernel. I did not see one, because a wide lognormal mimics 1/τ and normal versus power-law space matters little at these distances.

**Where the EEPAS fit drifts on ETAS data [S]**

| Parameter | ETAS world | Poisson world | Published |
|---|---|---|---|
| μ | 0.03 to 0.21 | 0.00 to 0.01 | 0.14 to 0.20 (California 0.20, Kanto 0.14) [P1]; 0.50 Japan, at its bound [P2] |
| a_M (b_M = 1) | 1.0 to 1.3 (0.84 with wide bounds) | 0.85 to 1.0 | 1.00 to 1.48 [P1, P2] |
| σ_M | 0.24 to 0.46 | 0.39 to 0.47 | 0.32 (fixed) |
| σ_T | 0.5 to 0.6, often at the 0.6 bound; 0.86 when freed at n = 0.8 (0.32 in the tapered case) | 0.6 bound / 0.30 | 0.23 |
| a_T, b_T | strongly traded off; a_T often at the lower bound 1.0 | very long memory (about 10^3.6 d) | 1.3 to 2.1, b_T 0.4 (fixed) |
| σ_A (b_A = 0.35) | 3 to 5.5 km | 2.9 km | 0.84 to 2.19 |

- **Low μ and a_M near 1 to 1.3 arise in a Poisson world**, so finding them on real data shows nothing. They come from replacing a blurred map and from the GR normalisation.
- **The discriminating symptom is σ_T.** ETAS data push it to its upper bound (power-law-like time). A genuine scale-increase signal should give a well-determined small σ_T and a well-determined b_T > 0.

[P1] GNS report 2009/342, Table 2, https://www.naturalhazards.govt.nz/assets/Publications-Resources/3759-EQ-forecasting-tool-by-computer-modelling-of-seismicity.pdf (Tables 1 to 3 and adjacent text read).
[P2] GNS report 2009/153, Table 1, https://www.naturalhazards.govt.nz/assets/Publications-Resources/1389-Enhancement-of-EEPAS-model-long-range-eq-forecasting.pdf (Table 1 read).

**Published gains of EEPAS over PPE**
- Independent test: 0.71 California, 0.23 Kanto, 0.34 simulator network B ([P1] Table 3 and text).
- Fitted: 0.16 and 0.13 Japan ([P2] Table 1).
- Simulator network A gave a *worse* score than PPE: 1.15 vs 1.36 ([P1] Table 1).
- These have the same size as my Poisson/ETAS artefact. That does not prove they are the artefact: regional maps are less blurred than a global one.

**Definition warning [P].**
- In the published PPE the sum runs over m_i ≥ m_T, the **target** threshold, with weight a(m_i − m_T). arXiv 2512.13064, PPE fitting section, eq. (5) and the λ₀ expression after it, https://arxiv.org/pdf/2512.13064 (relevant sections read).
- With m_T = 7.45 that map rests on about 4 events a year. In my toy it scores a further **1.0 to 1.25 nats/target worse** than PPE on M ≥ 5.95 inputs (0.67 to 0.77 for broader arcs). EEPAS would then look better by roughly 1 to 2 nats for purely static reasons. Check which definition is in use before interpreting any gain.

**Published EEPAS versus ETAS [P].** The review reports EEPAS becoming more informative than ETAS beyond a time horizon of six months (New Zealand) and two years (California), and concludes that the two contributions are "largely independent". Rhoades, Rastin & Christophersen 2022, Geosciences 12, 349, section 4.3, https://www.mdpi.com/2076-3263/12/9/349 (that section read). By my result the same ordering can arise from background maps alone. I did not check which backgrounds were used.

## (d) EEPAS minus lagged ETAS on 10 or 19 targets

**ETAS world [S]**

| Comparator background | mean/target | sd/target | sd from blocks of 19, ×√19 | total on 10 | total on 19 |
|---|---|---|---|---|---|
| PPE | +0.14 to +0.54 | 0.85 to 1.1 | 0.8 to 1.5 | +1.4 to +5.4, ± about 3 | +2.7 to +10, ± about 4.5 |
| Same sharp map | 0.00 to +0.07 | 0.2 to 0.6 | 0.2 to 1.1 | 0 to +0.7, ± 0.7 to 2 | 0 to +1.3, ± 1 to 5 |

- **False-positive rate at nominal 2.5 % when ETAS carries a PPE background:** about 10 % at mean 0.14 to 0.2, 24 % at 0.3 and 60 % at 0.54 on 19 targets (interpolated from the t-test power table).
- With matched backgrounds it is about 3 to 8 %.
- The small positive means under matched backgrounds are in-sample for EEPAS. Out of sample, after a fit on 85, subtract about 0.04 to 0.05. The expected difference is then about −0.05 to +0.03.

**EEPAS-true world [D, not simulated].** Assume the stated gain is over the lagged ETAS.
- Lower limit for a Gaussian log ratio: sd = √(2G), which is 0.9 to 1.26 for G = 0.4 to 0.8.
- Simulated comparisons with gains of 0.46 to 0.67 had sd 0.8 to 1.1. I use 1.0, and 1.3 with clustering.
- Expected totals: +4 to +8 (± 3.2) on 10 targets; +7.6 to +15.2 (± 4.4) on 19.

Power, one-sided 2.5 %, noncentral t, independent targets:

| mean gain | sd | N = 10 | N = 19 |
|---|---|---|---|
| 0.05 | 0.4 | 0.05 | 0.07 |
| 0.2 | 1.0 | 0.08 | 0.13 |
| 0.4 | 1.0 / 1.3 | 0.20 / 0.14 | 0.38 / 0.25 |
| 0.6 | 1.0 / 1.3 | 0.40 / 0.26 | 0.70 / 0.48 |
| 0.8 | 1.0 / 1.3 | 0.62 / 0.41 | 0.91 / 0.72 |

- If 0.4 to 0.8 is the gain over **PPE**, the gain over a properly mapped lagged ETAS is smaller by the static part and by whatever ETAS captures. Power then falls towards the 0.05 to 0.2 rows.
- About 80 % power needs N ≈ (2.8·sd/G)² ≈ 49, 22 and 12 targets for G = 0.4, 0.6 and 0.8 at sd 1 (normal approximation; slightly more with t). At 3 to 4.5 targets a year, 49 targets is 11 to 16 years.

## (e) What moves the apparent gain

| Effect | Direction for EEPAS over PPE | Size |
|---|---|---|
| Blurred PPE kernel; EEPAS compact | up | +0.5 to +0.7 [S] |
| PPE summed only over M ≥ m_T | up | a further +0.7 to +1.25 [S] |
| Magnitude weighting in PPE (discards small inputs) | up | +0.04 to +0.06 [S] |
| Division by elapsed time | mixed. PPE already absorbs part of past clustering, which lowers the true time-dependent gain. A short start-up period makes PPE noisy, which raises it | not isolated |
| In-sample fit on 85 targets | up in sample, down out of sample | theory ±0.041. Fits to single catalogues (94 to 124 targets): in-sample excess 0.01 to 0.14, mean 0.06; out-of-sample deficit 0.01 to 0.07, mean 0.05 [S] |
| Best of several starts, bounds or variants | up | not computed; comes on top of the above |
| EEPAS under-predicts the count (lag and finite history lose precursors) | down | EEPAS total was 0.67 to 0.88 of observed with the PPE background. Cost ρ − 1 − ln ρ ≈ 0.03 at ρ = 0.76. A count-conditional score removes it |
| One or two sequences | either | At n = 0.8 the sd from blocks of 19 is 1.1 to 1.3 times the independent value against PPE backgrounds, and up to 1.8 to 1.95 times against sharp ones. Report leave-one-sequence-out |
| Region edges | up if PPE is normalised with its long tail outside the region while EEPAS is compact; down for both near edges with unseen inputs | not simulated |
| Heterogeneous background learned from the same data | up; looks like predictability at n = 0. For ETAS it also inflates n (0.45 to 1.15 in Nandan Table 1) | large |
| Broader arcs (120 km sd) | static gain falls to 0.48 to 0.56, EEPAS over PPE to 0.46 to 0.51 | [S] |

**Controls that follow**
1. A static competitor with a compact normalised kernel over the same inputs. EEPAS must beat *this*, not PPE.
2. The same background map in the EEPAS and lagged-ETAS arms.
3. The full EEPAS fit repeated on n = 0 and ETAS synthetic catalogues in the real geometry. That gives the null distribution of the gain, of μ and of a_M.
4. Report σ_T at its bound as a warning sign.

## Confidence and weakest steps

- Best-parameter gain ≥ 0, and > 0 under ETAS: **very high** (nesting plus non-negative covariance).
- Most of the gain over PPE is static: **high** on sign, **moderate** on size. The 0.5 to 0.7 depends on my synthetic plate-boundary geometry. **This is the weakest step.** Real seismicity has depth, broad continental zones and location error; tripling the arc width lowered it by about 0.15.
- φ\* formula: **high** for direct triggering (within 7 % of simulation), **moderate** for the chain factor, which assumes intermediates complete within the lag and so overstates it, most at large p.
- ½Vφ\*² with constant 2.5: **low to moderate**, a factor of about 2.5; unreliable for n ≥ 0.9.
- EEPAS share of the lagged-ETAS gain: **low** for n ≤ 0.5.
- Power table: **moderate**. The EEPAS-true sd is assumed, not simulated.
- Other simulation limits: 60-yr burn-in truncates memory for p ≤ 1.1; 350 optimiser steps from one start, so small EEPAS gains may be understated; events below M5.95 were not simulated; magnitudes had a soft corner at 8.9.

## Not opened
- Rhoades & Evison 2004 (original EEPAS paper): not opened; model form taken from the task text and arXiv 2512.13064
- PMC7712439 (Entropy 2020, EEPAS): blocked by a browser-verification page
- Biondini et al. 2023 (EEPAS Italy): not opened; bounds and fitted values read second-hand in arXiv 2512.13064 Table 1
- Zhang, Werner & Goda 2020 (ETAS in subduction zones): PDF download failed; parameter values from a search summary only
- Chu et al. 2011 (ETAS by tectonic zone): PDF download failed; no values used
- Kagan et al. 2010 (s00024-010-0075-3): PDF download failed; no values used
- Nandan et al. global models working paper (ETH): downloaded and keyword-searched only; its supplementary parameter figures S2/S3 were not seen and no numbers are used
- Nandan 2017 thesis and arXiv 2404.16374: downloaded, not read, no numbers used
- Hawkes 1971 (non-negative covariance of self-exciting processes): from memory, unverified
- The study behind the EEPAS-versus-ETAS horizon comparison (reference 58 of the 2022 Geosciences review): not opened, quoted from the review only

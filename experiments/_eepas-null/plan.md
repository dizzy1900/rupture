# Plan: how much EEPAS gain appears when only ETAS clustering is there?

Written 2026-12-31, before any code of this experiment. **SYNTHETIC throughout.** Inputs: published parameters and totals ([literature.md](literature.md)). No earthquake row is
read. Outcomes of reserved windows (California from 2007, Nepal, Türkiye) enter only inside published global totals; no choice below rests on which earthquakes those totals contain.
[derivation.md](derivation.md) predicts that most of a false gain comes from the map.

## 1. The world

- A sphere of radius 6371 km. Every distance `r` is the **chord**, so `dA = π d(r²)` and every kernel integral is exact. The paper uses the arc; at 500 km they differ by 0.03 %.
- **Clock** (days, 365.25 a year): simulation starts 100 years before 1964 and that part is discarded. Catalogue from 1964 (t0 = 0); fit window years 30 to 50 (1994-2013); test from year 50; end at year 66. The paper's test is years 50 to 56.
- **Zones** (Kagan et al. 2010, Tables 1 and 2: shares of 7,720 events, corners): trench 0.650, 8.75; continent and interior 0.166, 7.59; slow ridge 0.076, 7.38; fast ridge 0.108, 6.79. One `β = 0.671 × 1.5 × ln 10` (b = 1.0065).
  Magnitudes: `MagnitudeLaw` tapered with the zone's corner. Offspring inherit the zone.
- **Background places.** Trench: 40 great-circle arcs of 1,280 km (Bird 2003: 51,310 km in all). Continent: 40 arcs of 1,500 km, but a fifth of its events uniform on the sphere. Slow and fast ridges: 40 and 30 arcs of 1,500 km. Arc centres and directions are uniform.
  Each arc is cut into 20 km pieces; blocks of 5 pieces have rates `exp(s Z)`, `Z` normal. A place is the piece's centre plus a normal scatter with sd `w` on each axis (in chord: `r² = -2w² ln U`). Arcs are drawn afresh for each world.
- **Geography** is `(w, s)`, chosen from `w` in 25, 50, 100 km and `s` in 0, 1, 1.5, 2 **by the smoothed map alone, before any EEPAS code sees a world**: 20 worlds of law C each; the pair with the smallest
  `((G_fit - 1.67)/0.2)² + ((G_test - 1.22)/0.3)²`, where `G` is the mean gain of PPE over SUP, published as 1.67 and 1.22. Two neighbours, for sensitivity: the same `s` with `w` halved and doubled.
- **Rates.** Simulated from the law's own reference magnitude `m0`, then events below 5.95 are thrown away. The background rate is scaled so that 4.0 events a year of M ≥ 7.45 are expected (published: 104 in 26 years), from a pilot of 40 worlds.

## 2. The laws

Rate of direct offspring of a parent `m`: `A e^{α(m-m0)} · g(t) · k(r)`, with `g` an Omori density `(p-1) c^{p-1} (t+c)^{-p}` and `k = (q-1)/(π z²) (1+r²/z²)^{-q}`, `z = z0 e^{γ(m-m0)}`. `n` is the mean number of direct offspring with trench magnitudes.

| Law | m0 | α | c (days) | p | z0 (km) | γ | q | A | Source, and what is changed |
|---|---|---|---|---|---|---|---|---|---|
| P | 5.95 | | | | | | | 0 | no triggering at all |
| A | 5.0 | 0.942 | 0.0408 | 1.25 | 11.87 | 0.471 | 1.95 | n = 0.559 | Chu et al. 2011, trench |
| B | 5.1 | 1.70 | 0.0083 | 1.06 | 9.2 | 0.50 | 2.03 | n = 0.73 | arXiv 2310.02560, global; long memory |
| C | 5.5 | 1.2652 | 0.141 | 1.2062 | 19.187 | 0 | 1.6021 | 0.14902 | arXiv 2611.12890, eight margins; cut at 3,650 days and 400 km (A then counts the uncut kernel) |
| D | 5.5 | 2.3 | 0.03 | 1.21 | 4.85 | 0.805 | 1.68 | n = 0.80 | stress test after Zhang et al. 2020: α almost β. Not called plausible |

A, B and C are the **plausible** laws. `A` is set so that `n` is as given under the trench's taper.

**EEPAS-true worlds.** History from law C to year 30. From then on events of M < 7.45 stay law C's, and all events of M ≥ 7.45 are removed and drawn from the EEPAS rate of section 3 with the published global parameters
(a 0.45, d 45.5, s 5.61e-13, aM 1.45, bM 1, σM 0.32, aT 1.20, bT 0.40, σT 0.23, σA 4.45, bA 0.43, b 1.13, bEEP 0.93), the published sum over past events, and the lag. Drawn in steps of 50 days, inside which the rate depends only on
earlier steps, so the draw is exact. **E1**: μ = 0.26, as published. **E2**: μ = 0.63, half the precursory share. The drawn events have no aftershocks, which is a limit.

## 3. The models, all with a 50-day lag

- **SUP**: uniform, constant rate: the count of M ≥ 7.45 in the fit window over 20 years (the paper's 25.5 test events are 85/20 × 6). b by maximum likelihood (`β = 1/mean(m - 7.45)`) on M ≥ 7.45 of years 0 to 50; PPE, PPE-all and SUP use it.
- **PPE** as published: past events of M ≥ 7.45, weight `a(m - 7.45)`, kernel `1/(π(d²+r²))`, floor `s` for each event, divided by elapsed time; `a, d, s` by maximum likelihood on the fit window's targets.
- **EEPAS**: `μ PPE + Σ η f g h / Δ` over M ≥ 5.95, equal weights (the paper down-weights aftershocks by parameters it does not print). bM, σM, bT, σT fixed as published; aM in [1, 1.5], aT in [1, 2], σA in [0.1, 10], bA in [0.2, 0.6], μ in [0, 1] fitted together with PPE held, by downhill simplex from two starts.
  bEEP from the ratio of counts at 7.45 and 5.95 in years 0 to 50. Δ by the printed formula.
- **EEPAS-W**, on the first 50 worlds of each law: the same with aftershocks down-weighted by Rhoades and Evison's rule and the Italian values (ν 0.61, κ 0.13, p 1.2, c 0.03, δ 0.7, σU 0.006).
- **PPE-all**: PPE's form summed over M ≥ 5.95 with weight `a(m - 5.95)`.
- **SMAP**, a sharp static map: every past M ≥ 5.95 counts the same, kernel `k` with q = 1.5 and fitted scale, cut at 500 km and renormalised, plus a uniform floor, over elapsed time; fitted to all M ≥ 5.95 of the fit window.
- **LETAS**, the lagged ETAS: SMAP's form plus `Σ κ e^{α(m-5.95)} g(t) k(r)` over events older than the lag, `c` = 0.03 days, γ = 0.5, q = 1.5 fixed (cut at 500 km); the map's three numbers, κ, α, p and z0 fitted together to the same events. Magnitudes by bEEP. It does not integrate over events hidden by the lag: κ takes up their average.
- **EEPAS-S**: EEPAS with SMAP in place of PPE, its five numbers fitted again. It isolates the transient part.

Fits see years 0 to 50 only; parameters are then frozen. Models see events older than the lag at each instant, as the paper's do.

### Conventions, so that two programs can agree

Times `t` in days from 1964, `t0 = 0`, `mc` = 7.45, `min` = 5.95, `L` = 50, `R` = 6371. "Past" means `t_i < t - L`. Logs in the kernels are base 10 unless `ln`. Rates are per day, km² and unit of magnitude.
- PPE: `β e^{-β(m-mc)}/t · Σ_past,m_i≥mc [a (m_i-mc)/(π(d²+r²)) + s]`. Its integral over the sphere, m ≥ mc and `ts..te`: `Σ_{t_i<te-L} [a (m_i-mc) ln(1+4R²/d²) + 4πR² s] · ln(te/max(ts, t_i+L))`. PPE-all: the same with `min` for `mc` inside the sum only.
- EEPAS transient: `Σ_past w_i η_i f g h/Δ`; `f = exp(-½((log τ - aT - bT m_i)/σT)²)/(τ σT ln10 √(2π))`, `τ = t - t_i`; `g` normal, mean `aM + bM m_i`, sd `σM`; `h = exp(-r²/(2v))/(2πv)`, `v = σA² 10^{bA m_i}`;
  `η_i = bM (1-μ)/E(w) · exp(-βE(aM + (bM-1) m_i + σM² βE/2))`; `Δ(m) = Φ((m - aM - bM min - σM² βE)/σM)`; `βE = bEEP ln 10`. No upper magnitude limit. `h` integrates to `1 - exp(-4R²/(2v))`, taken as 1.
- EEPAS = `μ · background + transient`.
- Truncated kernel, q = 1.5, `Rc` = 500 km: `k_z(r) = (q-1)/(πz²) (1+r²/z²)^{-q} / (1-(1+Rc²/z²)^{1-q})` for `r < Rc`, else 0.
- SMAP and LETAS for M ≥ 5.95: `(1/t) Σ_past [A k_D(r) + S] + Σ_past κ e^{α(m_i-min)} g(τ) k_z(r)`, `z = z0 e^{0.5(m_i-min)}`; times `βE e^{-βE(m-min)}` for a magnitude; so the rate above `mc` is multiplied by `e^{-βE(mc-min)}`.
- Weights of EEPAS-W: `w_i = ν λ0/(ν λ0 + κ Σ_{j<i} f2 g2 h2)` at event i, `λ0` the fitted PPE there (its law continued below `mc`); `f2 = (p-1)/(τ+c)^p` exactly as printed, although it is not normalised for c ≠ 1; `g2 = βE e^{-βE(m_i-m_j)}` for `m_i ≤ m_j - δ`; `h2` normal, variance `σU² 10^{m_j}`.
  Where `λ0 = 0`, w is 1 without such a parent and 0 with one. `E(w)` is the mean over events of years 0 to 50.

## 4. Scores

`G(X, Y) = [ln L_X - ln L_Y] / N`, with the integral term, for targets M ≥ 7.45: on the fit window, and on years 50 to 56 (published: 0.54 and 0.81 for EEPAS over PPE).
For comparisons with LETAS, `T_n = ln L_X - ln L_LETAS` from year 50 to the time of the n-th target, n = 10, 19 and 40. The stopping rule uses nothing but the count.

## 5. Runs

Seeds: `SeedSequence([20270401, law, geography, world])`, laws P A B C D E1 E2 = 0 to 6. 200 worlds for each at the chosen geography; 100 each for P and C at the two neighbours. All worlds are kept; a failed fit is counted and reported.
**Ceiling: 4 processor hours for judged runs.** After timing 5 worlds, if more would be needed, every count is multiplied by one common factor, not below 0.5; if that is still too much, D and the neighbours go to 50.

## 6. Marks, fixed now

| Mark | Passes if |
|---|---|
| K1 slow reference, written by another agent from this file | log rates at targets and integrals of all models agree within 1e-8 relative on 3 worlds |
| K2 simulator | for A to D: mean direct offspring, delays and distances against theory, each p ≥ 1e-4 |
| K3 rates | M ≥ 7.45 a year within 5 % of 4.0 for each law |
| K4 EEPAS draws | total drawn against total expected in E1 and E2: absolute z < 4 |
| K5 optimiser | in at least 98 % of E1 worlds the fitted likelihood is not below that at the true parameters by more than 0.05 |
| K6 geography | the chosen pair's mean PPE gain within 0.25 of 1.67 and 0.35 of 1.22 |
| **R recovery** | on E1, medians within 0.10 of aM, 0.15 of aT, 0.10 of μ, and log10 of the spatial sd at M 6.5 within 0.10 |

**F, the false gain.** For each law: mean, 2.5 and 97.5 % points of `G(EEPAS, PPE)` in the fit and the test, and the share of worlds reaching 0.54, 0.81, and both.
- If the share reaching **both** is above 2.5 % (95 % exact lower limit) under any of A, B, C: *the published gain is not evidence of anything beyond ordinary clustering and a coarse map.*
- If its 95 % exact upper limit is below 2.5 % under all three: *they do not explain it here.* Otherwise: *undecided*.
- **The part due to clustering** is mean `G` under the law less mean `G` under P. It is reported with its standard error, whatever its size, as is `G(EEPAS, SMAP)`.

**W, power of the comparison with ETAS**, for EEPAS and EEPAS-S, n = 10, 19, 40. Critical value: the largest over A, B, C of the 97.5 % point of `T_n` (the order statistic that keeps the level at or below 2.5 %). Power: share of E1, and of E2, above it.
- *Could settle it* if the 95 % exact lower limit of power in E1 is above 80 %; *could not* if the upper limit is below 80 %; else *undecided*.
- Reported beside it: the level under D, and under C and P at the neighbouring geographies.

**A draft of a real test** is written only if F does not close the idea or W says 19 could settle it, and only if R passes. If R fails, W is reported and called unreliable.

## 6a. Amendments, before any calibration, check or judged run

Made after the author of the slow reference read the plan. By then the lead had tried the code on two throwaway worlds (laws P and C, geography 50 km and 1.0, a seed not used here) and had seen that EEPAS beat PPE in both.
1. **EEPAS-true worlds.** With the published `a` and bEEP they would hold 7 to 10 large events a year, because this input has a ratio of counts of 42.9 (b = 1.088), not that of b = 0.93, and because each past event adds 1.9/t and not 1/t to the map.
   That would flatter the power. So the truth there uses bEEP = the input's own ratio, and `a` = 0.2302, which makes each past event add 1/t. Shape parameters stay as published. K3 is for laws P, A, B, C and D.
2. **K5** compares with the five true shape numbers, everything else as fitted.
3. **Weights**: "such a parent" is any earlier event at least δ larger, at any distance. `λ0` keeps the lag, the sum over parents has none.
4. **Fit limits**: PPE: ln a in (-14, 5), ln d in (0, 7), ln s in (-45, -14). Map: ln A in [-12, 3], D in [3, 400] km, ln S in [-60, -14]. LETAS: ln κ in [-12, 3], α in [0, 3], p - 1 in [0.005, 2], z0 in [2, 200] km; gradient method from two starts.
5. Taking `h`'s integral as 1 is wrong by up to 4 % at the corner of the allowed ranges for M 9, slightly against EEPAS; 1 to machine precision at the published values.
6. The numbers of worlds are written to `settings.json`, with the calibration, before the judged run.

## 6b. Amendments after a hostile review, before any calibration, check or judged run

The reviewer ran 1 to 12 throwaway worlds of a kind, with other seeds. **So these changes were made knowing some outcomes**: EEPAS gained 0.9 to 1.8 over PPE in the fit window, without clustering too, against 0.54 published;
and EEPAS beat LETAS by 14 to 22 in a world with **no** precursors, because its background there was drawn from PPE's very wide kernel. Where this section differs from sections 1 to 6a, this section holds.

1. **Inputs.** Events of 5.95 ≤ M < 7.45 are kept at random with one probability for all, so that inputs outnumber targets by the published `10^(0.93 × 1.5)` = 24.8 (before: 42.9). K3 also asks for inputs within 5 % of 99.2 a year. The truth in E1 then has bEEP 0.93, as published.
2. **Precursors in an otherwise ordinary world.** E1, drawn wholly from EEPAS, now serves K4, K5 and R only. Power is measured in **H1** and **H2**: law C's world, where each event of M ≥ 7.45 after year 30 is kept with probability μ (0.26; 0.63) and the published transient with `1 - μ` is added.
   Law C itself is the same world without precursors. Index 6 is H1, 7 is H2.
3. **A stronger rival.** `LETAS-M = u PPE + v LETAS`, `u, v ≥ 0` fitted to the same targets as EEPAS. It, not LETAS, is the rival in W; LETAS is reported beside it.
4. **Geographies.** `w` in 25, 50, 100, 200 km and `s` in 0, 1, 2. The distance is `((G_fit - 1.67)/0.2)² + ((G_test - 1.22)/0.45)²`, since the test figure rests on 19 events. For each `w` the best `s` is kept: four geographies. The best of all is the main one.
   All laws run there; P, C and H1 also run at the other three. A geography is **admissible** if the mean fit gain of PPE over SUP in its judged law C worlds is within 0.25 of 1.67. K6: the main one is admissible. The pilot for rates has 200 worlds.
5. **F again.** For law A, B or C at an admissible geography, let `r` be the share of worlds reaching both published gains. In order:
   - *can produce it*: somewhere `r` is above 2.5 % (lower limit), so is `r` for EEPAS-W in the first 50 worlds there, and 0.54 lies between the 2.5 and 97.5 % points of the fit gain;
   - *these worlds give EEPAS more than was published*: `r` is above 2.5 % somewhere, but 0.54 is always below the 2.5 % point. Then a gain of that sign and at least that size needs no precursors, but the worlds are sharper than the Earth and do not reproduce the result;
   - *do not explain it*: `r` is below 5 % (upper limit) everywhere; else *undecided*. The share under P, without any clustering, is given beside each.
6. **W again**, against LETAS-M, critical value from A, B, C at the main geography, power in H1. The interval comes from 2,000 joint resamplings of null and H1 worlds. *Could settle* needs its lower end above 80 %, and is an upper bound on what a real test has, because the fitted family is the truth.
   At each other geography the critical value comes from its own law C worlds. Worlds with too few targets count as not above, and are reported.
7. **Consequences.** A failed K1 to K6 withholds F and W. A failed R marks W unreliable.
8. **Reported besides**: share of EEPAS fits with aM, aT, σA, bA or μ within 1 % of a limit; medians; the gain without each world's worst target; unconverged fits. A score that is not finite is a failure, and is counted.
9. **Counts**: P, A, B, C, H1 200; E1 and H2 100; D 60; P, C, H1 100 at each other geography; EEPAS-W on the first 50 of P, A, B, C at every geography. If 4 hours will not do, D, H2 and the other geographies' H1 are cut first, to half; then all others by one factor, never below 150 for P, A, B, C and H1.

## 7. What this cannot say

It cannot show that EEPAS is wrong, only what its published comparison could not exclude. The strain-rate models are not simulated, so 0.37 to 0.43 is discussed and not tested. One target count, one threshold, no location or magnitude error, no missing events, no depth.
Law D and the geography are choices; nobody outside the project has reviewed them.

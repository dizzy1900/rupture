# EEPAS: what is published, read 2026-12-31

Two agents read the literature, each without seeing the other. Their reports follow, unedited apart from this heading. Numbers marked CALC or DIG are theirs, not
the papers'. "From memory" is unverified. Tags follow docs/RESEARCH_LANDSCAPE.md section 1.1. Only published aggregate numbers were used; no earthquake row was read.

**One difference, settled.** Report A says 0.10 of the 0.81 is a difference in expected counts; report B says 0.31. B counts the integral term alone, (31.5 - 25.7)/19 = 0.305.
Rescaling a model also moves its log term, by ln(31.5/25.7) = 0.203. The net is 0.10, so A's figure is the one to quote.

# TASK A: the EEPAS model, equations, fitting and parameters

**Access tags.** [FT] = I read the full text (PDF). [HTML] = article page read through a text extractor. [ABS] = abstract only. [2nd] = number taken from a later paper or report that quotes the original. [DIG] = I measured it off a published figure. [CALC] = my own arithmetic.

**Main results**
- Tables 1-4 of Rastin & Rhoades 2026 are recovered in full (section 3).
- About 0.10 of the 0.81 test gain is only a difference in expected counts (section 3.7) [CALC].
- Published Delta(m) (their Fig. 7) does not match the printed parameters (section 3.8).
- EEPAS HAS been compared with ETAS at medium horizons, in New Zealand/California (2013) and Italy (2023). The repo's review says no such comparison was found; that needs correcting (section 6).

**Sources**
- **G26** Rastin & Rhoades 2026, Geosciences 16(7):267 [FT], https://www.mdpi.com/2076-3263/16/7/267/pdf
- **R22** Rhoades, Rastin, Christophersen 2022, "A 20-Year Journey", Geosciences 12:349 [FT], https://www.mdpi.com/2076-3263/12/9/349/pdf
- **ST21** Rastin, Rhoades, Christophersen 2021, Appl. Sci. 11:10215 [FT], https://www.mdpi.com/2076-3417/11/21/10215/pdf
- **LT20** 2020 fixed-lead-time paper, Entropy 22:1264 [FT], https://www.mdpi.com/1099-4300/22/11/1264/pdf
- **CH25** Chung, Cho, Wen 2025, arXiv:2512.13064v2 [FT], https://arxiv.org/pdf/2512.13064. The most code-ready derivation. A second group's work, not Rhoades's.
- **BT** Biondini PhD thesis, Bologna, ch. 4 [FT of ch. 4 sections used], https://amsdottorato.unibo.it/id/eprint/10926/1/PhD_thesis_Emanuele_Biondini.pdf. The journal version is Biondini, Rhoades, Gasperini 2023, GJI 234:1681 [HTML], https://academic.oup.com/gji/article/234/3/1681/7079137
- **EQC09** GNS report 2009/153 (Japan by tectonic class; appendix with all equations) [relevant sections read], https://www.naturalhazards.govt.nz/assets/Publications-Resources/1389-Enhancement-of-EEPAS-model-long-range-eq-forecasting.pdf
- **EQC09b** GNS report 2009/342 (quotes Rhoades 2009 for California and Kanto) [relevant sections read], https://www.naturalhazards.govt.nz/assets/Publications-Resources/3759-EQ-forecasting-tool-by-computer-modelling-of-seismicity.pdf
- **EQC10** GNS report 2010/253 (NZ PPE, EAS, ERDEEP) [relevant sections read], https://www.naturalhazards.govt.nz/assets/Publications-Resources/3763-testing-new-models-eq-forecast-centre.pdf
- **RH09** Rhoades 2009, GJI 178:244 [HTML; its tables are images], https://academic.oup.com/gji/article/178/1/244/593556

---

## 1. Equations

Notation: log = log10, times in days, distances in km. m0 = input threshold; mc (or m_T) = target threshold; t0 = catalogue start; l = delay (lag); beta = b ln10. **Older papers and the thesis use mc for the input threshold**, so check which is meant.

### 1.1 PPE background (G26 eq 10; EQC09 A2; CH25 A.8-A.11)
```
lam0(t,m,x,y) = [beta exp(-beta(m-mc)) / (t-t0)] * SUM_{mi>=mc, t0<=ti<t-l} [ a (mi-mc) * (1/pi) * 1/(d^2+ri^2) + s ]
```
- The sum is over past events at or above the **target** threshold mc, not m0. An event exactly at mc has zero kernel weight.
- s sits **inside** the sum as printed, so it accumulates once per event. EQC10 Table 1 gives its unit as d^-1 km^-2.
- G26 eq 10 prints `ti<t` with no lag. Its text says l = 50 d was set "for optimization of the PPE and EEPTV models". CH25 and BT write the PPE sum to t-delay explicitly. Use t-l.
- Normalisation: `a` is a free fitted parameter. CH25 A.12 states a rate-matching condition, but in practice maximum likelihood sets it.
- BT eq 4.14 prints f0 = 1/(ti-t0) and eq 4.15 uses mc. Both look like index slips against the other sources.

### 1.2 EEPAS rate (G26 eqs 5, 6, 8; CH25 eq 2)
```
lam = mu*lam0 + SUM_{ti>=t0, mi>=m0, ti<t-l} eta(mi) * wi * f(t|ti,mi) * g(m|mi) * h(x,y|xi,yi,mi) / Delta(m)
```
With several backgrounds: SUM_j mu_j lam_Bj + EEPTV, mu = SUM mu_j, and the EEPTV share is 1-mu. That share is already inside eta.

### 1.3 Kernels (G26 eqs 2-4; same in R22, ST21, EQC09, CH25)
```
f = H(t-ti-l) / [(t-ti) sigT ln10 sqrt(2pi)] * exp{-0.5[(log(t-ti) - aT - bT mi)/sigT]^2}
g = 1/(sigM sqrt(2pi)) * exp{-0.5[(m - aM - bM mi)/sigM]^2}
h = 1/(2pi sigA^2 10^(bA mi)) * exp{-[(x-xi)^2+(y-yi)^2]/(2 sigA^2 10^(bA mi))}
```
The per-axis standard deviation is sigA*10^(bA mi/2) km. f is **truncated, not renormalised**, by the lag.

### 1.4 Normalisation and missing small events (G26 eqs 7, 9)
```
eta(v)   = [bM(1-mu)/E(w)] * exp{-beta[aM + (bM-1)v + sigM^2 beta/2]}
Delta(m) = Phi[(m - aM - bM m0 - sigM^2 beta)/sigM]
```
- G26 uses beta = **bEEP** ln10 here and a different b in PPE, GSR and SUP.
- E(w) is the mean weight of events >= m0. CH25 computes it as a running mean up to event i; G26 does not say which.
- Check I made [CALC]: with bM = 1, summing eta*g/Delta over a Gutenberg-Richter input returns exactly (1-mu)*beta*exp(-beta(m-m0)) per input event. This is a good unit test.
- Consequence [CALC]: the EEPTV magnitude tail follows bEEP = 0.93 while PPE follows b = 1.13. EEPAS therefore differs from PPE in magnitude shape as well as in time and space.
- BT eq 4.10 (the erf form of Delta) has a misplaced bracket. Use the Phi form.

### 1.5 Weights wi (EQC09 A3.6-A3.11; CH25 A.13-A.18; BT 4.17-4.22)
- Equal weights ("0" models, "NW"): wi = 1.
- Aftershocks down-weighted ("1" models, "W"):
```
wi    = nu*lam0(ti,mi,xi,yi) / lam'(ti,mi,xi,yi)
lam'  = nu*lam0 + kappa * SUM_i f2i g2i h2i
f2i   = H(t-ti)(p-1)/(t-ti+c)^p
g2i   = H(mi-delta-m) beta exp[-beta(m-mi)]
h2i   = 1/(2pi sigU^2 10^mi) exp{-r^2/(2 sigU^2 10^mi)}
```
- g2 only allows aftershocks at least delta below the parent, so near-equal **doublets are not down-weighted by each other**.
- Values used for Italy: p = 1.2, c = 0.03, delta = 0.7, sigU = 0.006 fixed; nu = 0.61, kappa = 0.13 fitted (BT Table 4.4). CH25 refit gives nu = 0.58, kappa = 0.21 (its Table 1).
- BT says delta = 0.7 is carried over from the NZ, California and Japan papers.

### 1.6 Compensation for time lag T and lead time L (R22 eqs 12-17; LT20 eqs 10-17)
```
c(T,L,m) = INT_{m0}^{mu} {Phi[(log(T+L)-aT-bT v)/sigT] - Phi[(log T-aT-bT v)/sigT]} eta(v) g(m|v) 10^(-b v) dv
p = c(T,L,m)/c(0,inf,m)
A: lam_A = [mu+(1-mu)(1-p)] lam0 + EEPTV ;  B: lam_B = mu lam0 + EEPTV/p ;  mixture omega A + (1-omega) B
```
G26 does **not** apply this. It says no compensation is made for limited lead time.

---

## 2. Fitting

**Objective.** ln L = SUM_targets ln lam - INT lam dt dm dA over target time, magnitude and region R (G26 eq 15). ST21 eq 6 and R22 eq 8 print a **plus** before the integral, and LT20 eq 18 omits the ln; these are misprints. Input events come from a larger search region than R (not relevant globally).

**Optimiser.** Downhill simplex / Nelder-Mead (G26; BT; CH25).

**Closed-form integrals** (CH25 eqs 7-13)
- PPE time: INT dt/(t-t0) = ln(te-t0) - ln(max(ts, ti+l)-t0), one term per source event.
- EEPAS time: Phi[(log(te-ti)-aT-bT mi)/sigT] - Phi[(log(max(ts,ti+l)-ti)-aT-bT mi)/sigT].
- Magnitude: INT g/Delta dm is numerical. Space: erf products on rectangles.
- Global (G26 section 4.6): h integrates to 1 over the Earth. The PPE kernel integral is I = INT_0^pi 2pi r^2 sin(alpha)/(d^2+alpha^2 r^2) d alpha, done by the trapezoidal rule.

**Stages**

| Study | Order |
|---|---|
| G26 | (1) PPE a, d, s. (2) PPE fixed; fit aM, aT, sigA, bA, mu_PPE together. (3) Other mixtures: only the mu's. (4) EEPTV2: refit aT, sigA, mu_GSR, mu_PPE. |
| BT / Biondini 2023 | PPE; then nu, kappa; then (i) aM, aT, sigA, mu; (ii) bT, bA, sigM, sigT, mu; (iii) all eight. bM = 1. |
| EQC09 Japan | Only aM, aT, sigA, mu |
| NZ "R" versions | 4 fitted: aM, aT, sigA, mu |
| NZ "F" versions | 8 fitted: those plus sigM, bT, sigT, bA |

**Usual fixed values:** bM = 1, sigM = 0.32, bT = 0.40, sigT = 0.23, bA = 0.35, from the psi regressions (BT section 4.6; EQC09b Table 2).

**mu** is a fitted mixing weight, read as the share of targets with no precursors. Bounds vary: 0-1 (BT), 0-0.5 (EQC09 and R22), 0-0.2 (EQC10). Values on a bound are common.

**Other bounds**

| | aM | sigM | aT | bT | sigT | bA | sigA |
|---|---|---|---|---|---|---|---|
| BT Table 4.2 | 1-2 | 0.2-0.65 | 1-3 | 0.3-0.65 | 0.15-0.6 | 0.2-0.6 | 1-30 |
| R22 Table 4 | 1-2 | 0.2-0.5 | 1-2 | 0.3-0.7 | 0.2-0.5 | 0.3-0.7 | 0.5-10 |

---

## 3. Rastin & Rhoades 2026 (all G26 [FT] unless tagged)

### 3.1 Set-up
- ISC-GEM v10.0. Input M >= 5.95 and depth <= 40 km, 1964-2019. Target M >= 7.45.
- Warm-up 1964-1993; fit 1994-2013 (85 targets); test 2014-2019 (19 targets).
- Region: the globe within latitudes 87.5S-87.5N. (The paper prints "longitudes" by mistake.)
- An upper magnitude limit appears as mu in eq 19, but no value is given.

### 3.2 The 50-day lag
- An event contributes nothing until 50 days after it occurs. The sum updates continuously, not on a grid of issue dates.
- For EEPTV the lag has almost no effect at M >= 5.95: the share of f before 50 days is below 1e-15 [CALC]. It matters only for PPE, and for any clustering baseline such as ETAS.

### 3.3 Table 1: b-values and PPE

| b | bEEP | a | d | s |
|---|---|---|---|---|
| 1.13 | 0.93 | 0.45 | 45.5 km | 5.61e-13 |

b: maximum likelihood on M >= 7.45, 1964-2013; used in PPE, GSR and SUP. bEEP: from the ratio N(>=7.45)/N(>=5.95), 1964-2013; used in eta. PPE a, d, s fitted 1994-2013.

### 3.4 Table 2: EEPTV (* = fixed)

| | EEPTV1 | EEPTV2 | Fitting range |
|---|---|---|---|
| aM | 1.45 | 1.45* | 1.0-1.5 |
| bM | 1.00* | 1.00* | |
| sigM | 0.32* | 0.32* | |
| aT | 1.20 | 1.36 | 1.0-2.0 |
| bT | 0.40* | 0.40* | |
| sigT | 0.23* | 0.23* | |
| sigA (km) | 4.45 | 2.95 | 0.1-10 |
| bA | 0.43 | 0.43* | 0.2-0.6 |

What they imply [CALC]:

| Input M | Median delay, EEPTV1 / EEPTV2 (yr) | Spatial sd, EEPTV1 / EEPTV2 (km) |
|---|---|---|
| 5.95 | 10.4 / 15.0 | 85 / 56 |
| 7.0 | 27.4 / 39.6 | 142 / 94 |

### 3.5 Tables 3 and 4: mixing weights and gains
Gain = (lnL_A - lnL_B)/N, natural log, per target, **over SUP** (a spatially uniform, stationary Poisson model). No correction for number of parameters.

| Model | mu_GSR | mu_PPE | mu_EEPTV | Fit gain | Test N-hat (obs 19) | Test gain |
|---|---|---|---|---|---|---|
| SUP | | | | 0 | 25.5 | 0.00 |
| PPE | | 1.0 | | 1.67 | 31.5 (fails) | 1.22 |
| PPE-EEPAS | | 0.26 | 0.74 | 2.21 | 25.7 | 2.03 |
| GSR | 1.0 | | | 1.77 | 25.4 | 1.77 |
| GSR-PPE | 0.58 | 0.42 | | 2.12 | 28.6 | 1.86 |
| GSR-EEPAS | 0.35 | | 0.65 | 2.37 | 24.7 | 2.27 |
| GSR-PPE-EEPAS1 | 0.32 | 0.10 | 0.58 | 2.38 | 25.4 | 2.23 |
| GSR-PPE-EEPAS2 | 0.32 | 0.14 | 0.54 | 2.41 | 24.8 | 2.29 |

- EEPAS over PPE: 0.54 (fit), 0.81 (test).
- GSR-PPE-EEPAS over GSR-PPE: 0.26-0.29 (fit), 0.37-0.43 (test).
- N-test (Poisson, 0.05): only PPE fails. The paper says 31.5 is acceptable under a negative binomial with variance above 1.35 times Poisson.

### 3.6 95% limits over GSR-PPE, test period
The paper gives these only in Fig. 5. I measured them at 400 dpi [DIG, about +/-0.01].

| Model | Lower | Upper |
|---|---|---|
| SUP | -2.69 | -1.02 |
| PPE | -1.03 | -0.25 |
| PPE-EEPAS | -0.42 | 0.76 |
| GSR | -0.86 | 0.69 |
| GSR-EEPAS | 0.11 | 0.72 |
| GSR-PPE-EEPAS1 | 0.14 | 0.61 |
| GSR-PPE-EEPAS2 | 0.24 | 0.62 |

**No interval is published for EEPAS over PPE (the 0.81).** PPE-EEPAS does not significantly beat GSR-PPE.

### 3.7 Part of the gain is count, not skill [CALC]
Rescaling each model to N-hat = 19 changes the test gains:
- EEPAS over PPE: 0.81 falls to 0.71.
- GSR-PPE-EEPAS2 over GSR-PPE: 0.43 falls to 0.37.
- GSR-PPE-EEPAS1: 0.37 falls to 0.32.

### 3.8 Internal inconsistency to resolve before coding
Fig. 7 shows Delta(7.45) of about 0.245 and Delta(8.0) of about 0.85 [DIG]. The printed Tables 1-2 give 0.298 and 0.883 [CALC]. The figure is matched by using b = 1.13 in place of 0.93 (0.250, 0.851), or by aM = 1.50 with 0.93 (0.247, 0.849). I cannot tell which. Test both against the published N-hat and gains.

### 3.9 Weights and clustering
- Aftershocks were down-weighted "as described in [12]" (Rhoades & Evison 2004). **nu, kappa, p, c, delta, sigU are not given** for the global fit.
- Targets are not described as declustered. ETAS appears only in the introduction and was not scored. There is no discussion of doublets or aftershock targets.
- GSRM strain data cover 1990-2013, so they do not overlap the test period.
- The authors' compiled software (eepas_dev43g) is by request only. I did not request it.

---

## 4. Earlier fitted parameters

aT in log10 days, sigA in km. * = fixed. W = aftershocks down-weighted, E = equal weights, "?" = not stated in the source I read.

| Fit (target period) | m0 / mc | Wt | aM | sigM | aT | bT | sigT | bA | sigA | mu | Source |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Global EEPTV1 | 5.95/7.45 | W | 1.45 | .32* | 1.20 | .40* | .23* | .43 | 4.45 | .26 | G26 T2-3 |
| Global EEPTV2 | 5.95/7.45 | W | 1.45* | .32* | 1.36 | .40* | .23* | .43* | 2.95 | .46 (.32+.14) | G26 T2-3 |
| NZ 1F (1987-2006) | 2.95/4.95 | W | 1.10 | .35 | 1.44 | .43 | .53 | .37 | 1.16 | .18 | ST21 T1 |
| NZ 1R (1987-2006) | 2.95/4.95 | W | 1.00 | .32* | 1.40 | .40* | .23* | .35* | 1.74 | .24 | ST21 T4 |
| NZ 0F | 2.95/4.95 | E | 1.10 | .39 | 1.71 | .39 | .60 | .36 | 1.63 | 2.2e-4 | R22 T3 |
| NZ 0F refit | 2.95/4.95 | E | 1.10 | .39 | 1.73 | .39 | .60 | .36 | 1.53 | 3.6e-5 | LT20 T1 |
| NZ AMC 1F (2006-2020) | 2.95/4.95 | W | 1.00 | .20 | 1.97 | .35 | .20 | .59 | .51 | .36 | R22 T4 |
| NZ EAS_0f (1987-2006) | 2.95/4.95 | E | 1.38 | .25 | 1.69 | .41 | .56 | .30 | 1.62 | .0003 | EQC10 T2 |
| NZ ERDEEP_0f (c_rho .50) | 2.95/4.95 | E | 1.00 | .41 | 1.65 | .40 | .60 | .33 | 1.62 | .0003 | EQC10 T3 |
| California 1F (1986-2005) | 2.95/4.95 | W | 1.74 | .60 | 2.11 | .40 | .43 | .35 | .88 | .27 | ST21 T1 |
| California (Rhoades 2009) | ?/4.95 | ? | 1.00 | .32* | 2.11 | .40* | .23* | .35* | .84 | .20 | EQC09b T2 [2nd] |
| Kanto (Rhoades 2009) | ?/4.75 | ? | 1.37 | .32* | 1.31 | .40* | .23* | .35* | 2.19 | .14 | EQC09b T2 [2nd] |
| Japan, h<=120 (1965-95) | 3.95/5.95 | E | 1.47 | .32* | 1.43 | .40* | .23* | .35* | 1.06 | .50 (bound) | EQC09 T1 |
| Japan, h<=45 | 3.95/5.95 | E | 1.48 | .32* | 1.42 | .40* | .23* | .35* | 1.07 | .50 (bound) | EQC09 T1 |
| Japan slab (best) | 3.95/5.95 | E | 1.52 | .32* | 1.15 | .40* | .23* | .35* | .96 | .34 | EQC09 T2 |
| Japan interface | 3.95/5.95 | E | 1.60 | .32* | 1.21 | .40* | .23* | .35* | 2.03 | .12 | EQC09 T3 |
| Japan crust (best) | 3.95/5.95 | W | 1.31 | .32* | 1.45 | .40* | .23* | .35* | 1.41 | .50 (bound) | EQC09 T6 |
| Italy, all targets (1990-2011) | 2.45/4.95 | E | 1.22 | .25 | 2.55 | .35 | .15 | .52 | 1.00 | .18 | BT T4.4 |
| Italy, all targets | 2.45/4.95 | W | 1.23 | .24 | 2.72 | .32 | .15 | .51 | 1.00 | .16 | BT T4.4 |
| Italy, first shocks only | 2.45/4.95 | E | 1.33 | .20 | 1.35 | .60 | .15 | .45 | 1.63 | .34 | BT T4.5 |
| Italy, first shocks only | 2.45/4.95 | W | 1.23 (journal 1.34) | .20 | 1.36 | .60 | .15 | .48 | 1.00 (journal 1.45) | .36 | BT T4.5 / GJI HTML |
| Italy refit | 2.45/4.95 | W | 1.23 | .24 | 2.59 | .35 | .15 | .50 | 1.00 | .17 | CH25 T1 |

- bM = 1 throughout. CH25 Table 2 also has a free-initialised Italian fit (bM = 0.764, aM = 3.474, aT = -1.604, bT = 1.200, sigA = 0.010) that looks degenerate; I would not use it.
- The thesis and journal disagree on the last Italian W fit. The journal value came through a text extractor.
- Rhoades 2009 ranges across model versions: California aT 2.05-2.11, sigA 0.72-0.85; Kanto aT 1.18-1.31, sigA 1.76-2.25; bA = 0.35 fixed (RH09 text).

**PPE parameters**

| Fit | b | a | d (km) | s | Source |
|---|---|---|---|---|---|
| Global | 1.13 | 0.45 | 45.5 | 5.61e-13 | G26 T1 |
| NZ test region | 1.16 (bEEPAS 1.10) | 0.35 | 3.02 | 8.09e-12 | EQC10 T1 |
| NZ AMC | not stated in the table | 0.55 | 5.26 | 2.4e-12 | R22 T4 |
| Italy, all targets | 1.084 | 0.62 | 30 | 9.0e-13 | BT T4.4 |
| Italy, first shocks | 1.176 | 0.39 | 32 | unclear in print | BT T4.5 |

b for the ST21 fits: NZ 1.16, California 1.0.

**Gains of EEPAS over PPE in earlier work**

| Region | Fit | Test | Source |
|---|---|---|---|
| California (Rhoades & Evison 2004, mc 5.75) | 0.72 (fit or test not stated) | | EQC09 [2nd] |
| Southern California (Rhoades 2007, mc 4.95) | 0.82 (same) | | EQC09 [2nd] |
| Japan JMA (Rhoades & Evison 2005, mc 6.25, mu = 0) | 0.13 | | EQC09 [2nd] |
| California (2009) | 0.32 from table; text says 0.34 | 0.71 | EQC09b T1, T3 [2nd] |
| Kanto (2009) | 0.42 | 0.23 | EQC09b T1, T3 [2nd] |
| Japan (2009 report) | 0.16 | 0.22 | EQC09 T1, T8 |
| SE Australia (22 targets) | 0.64 | none | Somerville et al. 2006 [FT] |

**Space-time trade-off (ST21).** Moving aT or sigA by a factor of 10 costs at most about 34 log-likelihood units, or about 0.2 per event (158 NZ targets). The trade-off keeps sigA^2 * 10^aT constant. **So aT and sigA are weakly determined together**, and with only 85 global targets this should be worse [my inference].

**Lead time (LT20).** Cutting lead time from 35 to 3 years costs about 0.2 when refitted and nearly 0.7 when not. Fitted aT falls and sigA rises as the lead time shortens. G26 has lead times of 30-55 years.

---

## 5. Psi scaling (Evison & Rhoades 2004, 47 cases)

Form: Mm = aM + bM MP; log TP = aT + bT MP; log AP = aA + bA MP. MP is the mean of the three largest precursors. R^2 = 71%, 65%, 48% (ST21 Fig. 2 caption). TP against AP: 34%; TP*AP against Mm: 75% (ST21 Fig. 3 caption).

I could not open the original and found **no printed coefficients anywhere**. I measured the regression lines in ST21 Fig. 2:

| Relation | Coefficients [DIG] | Residual sd |
|---|---|---|
| Mm | 3.15 + 0.66 MP | 0.32 |
| TP (days) | log TP = 1.36 + 0.40 MP | 0.23 |
| AP (km^2) | log AP = 1.88 + 0.35 MP | not found |

- My slopes 0.399 and 0.350 match the published fixed values bT = 0.40 and bA = 0.35, which supports the reading. The sd values are the published fixed sigM and sigT (G26; BT).
- **The regression slope for magnitude is about 0.66, not 1.** bM = 1 is a modelling choice for scale invariance, as G26 says.

---

## 6. EEPAS against ETAS already exists

- **Rhoades 2013**, BSSA, doi 10.1785/0120120233 [ABS]. M >= 5, NZ and California, horizons 0-3000 days. ETAS is best at a few days. EEPAS becomes the best single model beyond **six months in NZ and two years in California**. The best mixture beats the best single model by 0.2-0.5 per event at 10-3000 days, and by about 0.1 at zero horizon. R22 adds that EEPAS was refitted with the delay set equal to each horizon.
- **Italy 2012-2021**, 27 targets, gain per active bin over SUP (BT Table 4.12) [FT]:

| Forecast length | PPE | EEPAS-NW | EEPAS-W | ETAS-SUP | ETAS-SVP |
|---|---|---|---|---|---|
| 3 months | 0.54 | 0.81 | 0.73 | 1.13 | 1.08 |
| 6 months | 0.52 | 0.82 | 0.74 | 0.35 | 0.49 |
| 1 year | 0.54 | 0.84 | 0.76 | 0.22 | 0.37 |
| 10 years | 0.46 | 0.90 | 0.81 | -0.38 | -0.15 |

  The thesis calls the EEPAS lead significant only at 5 and 10 years, and at no length for first shocks only. The ETAS N-hat falls from 8.0-8.4 to 4.7-6.1 as the length grows (27 observed; BT Table 4.8). That pattern suggests future triggering was not simulated, which would handicap ETAS [my inference].
- **Greece**, Console et al. 2006 [ABS], M >= 6, 1981-2002: short-range ETAS-type models did "substantially better again" than EEPAS.

I found no comparison with ETAS on global M >= 7.45 targets.

---

## 7. What still blocks an exact reproduction
1. nu, kappa, p, c, delta, sigU for the global fit are unpublished. Equal weights is the clean fallback; the size of the difference globally is unknown.
2. The Delta(m) mismatch (section 3.8).
3. The upper magnitude limit, and how E(w) is averaged.
4. GSR parameters a, b, c (eqs 11-12) are not printed. GSRM v2.2 would also be needed. PPE-EEPAS alone avoids this.

Suggested acceptance checks: PPE gain over SUP of 1.67 (fit) and 1.22 (test); PPE-EEPAS 2.21 and 2.03; test N-hat 31.5, 25.7 and 25.5 (SUP); target counts 85 and 19.

## Not opened
- Rhoades & Evison 2004, PAGEOPH 161:47-72 (original EEPAS paper; NZ and California fitted parameters): Springer page not reachable, no abstract obtained. Its parameter table is NOT in this report
- Evison & Rhoades 2004, PAGEOPH 161:21-45 (psi scaling regressions): not reachable; coefficients in section 5 are measured from a later figure
- Rhoades & Evison 2005, PAGEOPH 162:1271 (Japan JMA): not reachable; only one gain quoted second-hand
- Rhoades & Evison 2005/2006, Tectonophysics 417:119 (central Japan / Kanto): not opened, no abstract; parameters missing
- Rhoades 2007, SRL 78:110 (southern California): paywalled, opening lines only; gain quoted second-hand, parameters missing
- Console, Rhoades et al. 2006, JGR 111:B09304 (Greece): abstract only; the Earth-prints PDF link led to a login page; parameters missing
- Rhoades 2011, EPS 63:197 (Japan mainland, three magnitude classes): abstract only; parameters missing
- Rhoades 2009, GJI 178:244: page text only, its Tables 1-5 are images; California and Kanto values come from GNS report 2009/342
- Rhoades 2013, BSSA (Janus mixture of EEPAS and ETAS): abstract only; parameters by horizon missing
- Rhoades et al. 2012, Research in Geophysics 2:e3 (tectonic setting): abstract only (404); the 2009 GNS report covers the same Japan work
- Christophersen, Rhoades, Hainzl 2024, SRL (algorithmic psi identification): abstract only; GFZ copy did not download
- Rhoades & Christophersen 2019, GJI (time-lag compensation): abstract only; method taken from the 2022 review
- Imoto & Rhoades 2010, PAGEOPH (Kanto): not opened, no abstract
- Biondini et al. 2023, GJI: PDF blocked (403); read via page text and the author's thesis. Supplement not opened
- Iranian EEPAS fit: none found in one web search and two OpenAlex searches; I cannot confirm that one exists
- CH25 Appendix E (cited in its text): not present in arXiv v1 or v2
- EEPAS software eepas_dev43g: available on request only; not requested

---

# TASK B: evidence about EEPAS, and the null world to simulate

Access codes: **[FT]** full text read. **[FT-part]** machine extraction of the publisher page, about the first 100,000 characters; figures and image tables not seen. **[ABS]** abstract or Crossref only. **[2nd]** quoted by another paper I read. **[SS]** search summary only. **[CALC]** my own arithmetic from published numbers, not a published figure.
Tags are claim type, then status, using the key in docs/RESEARCH_LANDSCAPE.md section 1.1.

## 0. Bottom line
1. **EEPAS has been compared with ETAS at least four times** (Greece 2006, New Zealand and California 2013, Italy 2023 twice), and entered beside it in hybrid tests (Canterbury). The repo's "EEPAS against ETAS: searched for, not found" (docs/PROGRAMME_REVIEW.md:191; also experiments/_programme-review/orderings.md) is **out of date**. The narrower statement holds: I found no such comparison at global scale or at M>=7.45.
2. The pattern: ETAS wins at short horizons. EEPAS wins at long ones, with crossover at about 6 months (NZ and Italy) or 2 years (California). In Italy the long-horizon ETAS looks handicapped (1.1), and the same group's alarm-based test found EEPAS **worse** than ETAS.
3. **I found no published fit or test of EEPAS on ETAS-simulated catalogues.** The synthetic work found uses the physics simulators ARTS and RSQSim, scored against SUP and PPE, with no ETAS or randomised control mentioned in the parts read. The planned null test therefore appears new. Absence is from searches, not proof.
4. The closest precedent is Hardebeck et al. 2008 on accelerating moment release (AMR): clustered synthetic catalogues with no AMR gave similar apparent AMR to real data.
5. Full global ETAS tables were obtained: Chu et al. 2011 (author preprint), Kagan et al. 2010, one global M>=5.1 fit, and one pooled eight-margin GCMT fit.
6. **A 50-day lag does not remove ETAS clustering.** Under the published kernels, 17-38 % of direct offspring come later than 50 days (Chu zones), 30 % (pooled fit) and 59 % (global M5.1 fit) [CALC, infinite-time kernel].

## 1. EEPAS against ETAS

### 1.1 Biondini, Rhoades & Gasperini 2023, GJI 234:1681, Italy [FT]
claim; `single-study`. https://doi.org/10.1093/gji/ggad123 (read at earth-prints.org)
- Targets M>=5.0, depth <40 km. Learning 1990-2011; pseudo-prospective test 2012-2021 with 27 targets (9 mainshocks). EEPAS delay is usually 50 days (Appendix A).

**Learning period, information gain per event (IGPE) over uniform Poisson (SUP), Tables 5 and 6**

| Model | all 27 events | mainshocks |
|---|---|---|
| SVP (smoothed) | 2.19 | 0.75 |
| PPE | 0.39 | 0.22 |
| EEPAS-NW / EEPAS-W | 0.90 / 1.06 | 0.52 / 0.54 |
| ETAS-SVP / ETAS-SUP | **5.95 / 5.97** | **3.03 / 3.16** |

So ETAS beats EEPAS by about 4.9-5.1 per event in learning [CALC], with ETAS updating continuously and no matched lag.

**Test period, information gain per *active bin* (IGPA) over SUP.** Read by eye from Figs 8 and 13, about +/-0.1; exact values are in Tables S4 and S8, not opened.

| Horizon | EEPAS-NW / W (all) | ETAS-SUP / SVP (all) | EEPAS (main) | ETAS (main) |
|---|---|---|---|---|
| 3 mo | 0.8 / 0.75 | 1.1 / 1.05 | 0.4 / 0.35 | 0.5 / 0.35 |
| 6 mo | 0.8 / 0.75 | 0.35 / 0.5 | 0.4 / 0.35 | 0.25 / 0.1 |
| 1 y | 0.85 / 0.75 | 0.2 / 0.35 | 0.45 / 0.4 | ~0 / ~0 |
| 5 y | 0.9 / 0.8 | ~0 / 0.1 | 0.45 / 0.4 | -0.1 / -0.1 |
| 10 y | 0.9 / 0.8 | -0.4 / -0.1 | 0.4 / 0.4 | -0.2 / -0.1 |

- Text: EEPAS superiority "appears to be statistically significant only for time intervals of 5 and 10 yr" (all shocks), and is not significant at any interval for mainshocks. The authors urge caution because targets are few.
- **Why the ETAS arm looks weak.** ETAS expected counts *fall* with horizon: 8.36, 7.43, 6.94, 5.90, 4.66 (ETAS-SUP) against 27 observed; EEPAS-NW gives 14.41 to 13.86 (Table 7). I saw no description of simulating events inside the forecast window. My inference, not the paper's statement: triggering by future events was omitted, which penalises ETAS most at 5-10 y.
- ETAS parameters (Table 3, all shocks, SUP / SVP background): K 0.029 / 0.0207; c 0.004 / 0.0021; p 1.042 / 1.084; D 1.04 / 0.895; gamma 0.45 / 0.53; alpha 1.12 / 1.22 (natural-log units); q fixed 1.5; background fraction 0.264 / 0.416; b 1.08.

### 1.2 Biondini & Gasperini 2023, GJI 235:1541, alarm-based, same Italian data [FT]
claim; `single-study`; it qualifies 1.1. https://cris.unibo.it/bitstream/11585/941637/3/ggad312.pdf
- Abstract: "the EEPAS model exhibits lower forecasting performance than ETAS and FORE models". ETAS area skill 0.92 +/- 0.06 (unweighted), 0.90 +/- 0.06 (weighted). FORE (strong foreshocks) 0.91 and 0.89. With ETAS as reference, EEPAS has miss rate 1.000 until the ETAS alarm fraction passes about 0.74 (Table 2).
- Rates were re-evaluated at each M>=2.5 event, which favours short-term models.

### 1.3 Rhoades 2013, BSSA 103:2203, "Janus" mixture of ETAS and EEPAS, with PPE [SS + 2nd]
claim; `single-study`. doi 10.1785/0120120233. Publisher returned 403. Numbers are from the 2022 EEPAS review section 4.3 [FT, https://www.mdpi.com/2076-3263/12/9/349] and GNS report 2013/141 [FT-part].
- NZ and California, targets M>=5.0, horizons 0-3000 days, EEPAS refitted with delay equal to the horizon.
- A few days: ETAS "much more informative". Zero horizon: mixture beats ETAS by about **0.1** IGPE.
- 10-3000 days: mixture beats its best component by **0.2 to 0.5** IGPE.
- EEPAS becomes the best single model beyond **6 months (NZ)** and **2 years (California)**. The stand-alone EEPAS-minus-ETAS gain at each horizon is not in anything I could open.
- Within the mixture, ETAS dominates below 10 days and EEPAS0F after that in NZ, but ETAS keeps "a significant minor contribution out to time-lags of 3000 days".
- Author's conclusion: cascades and precursory scale increase both contribute and are "largely independent". I found no independent replication.

### 1.4 Console, Rhoades et al. 2006, JGR 111:B09304, Greece [ABS]
claim; `single-study`. doi 10.1029/2005JB004113
- Input M>=4.0, targets M>=6.0, fitted 1966-1980, applied to 1981-2002. "The long-range forecasting model performed substantially better than the time-invariant models, and the short-range forecasting models performed substantially better again." No numbers in the abstract.

### 1.5 Rhoades et al. 2016, GJI 204:440, Canterbury hybrids [FT-part], and GNS 2013/141 [FT-part]
claim; `single-study`; **retrospective**. https://doi.org/10.1093/gji/ggv447
- Targets M>4.95, annual forecasts from 1986, lags 0-25 y; 303 targets at zero lag, 19 at 25 y.
- The best time-varying mix is dominated by EEPAS_0F up to 12 y; STEP and ETAS get almost no weight. The report calls this "surprising" and blames one-year time steps.
- Gain of the EE hybrid at 25-y lag: 1.33 over ETAS, 1.81 over EEPAS_1F, 2.99 over EEPAS_0F, i.e. ETAS (which carries 0.32 PPE background) beats both EEPAS versions there. Time-varying information lasts to about 12 y.

### 1.6 Synthetic catalogues (none is ETAS)

| Work | Simulator | EEPAS minus PPE | Control | Access |
|---|---|---|---|---|
| Rhoades, Robinson & Gerstenberger 2011, GJI 185:1037 | ARTS, simple network A | **-0.28** (1.68 v 1.96) with mu capped at 0.4 | SUP, PPE only | FT-part |
| same | ARTS, Wellington network B | **+0.54** fit (1.35 v 0.81); **+0.34** independent test; scale increase found for 14 of 14 majors | same; catalogue has *no* strong aftershock clustering | FT-part |
| Christophersen, Rhoades & Colella 2017, GJI 209:1513 (authors from memory, unverified) | RSQSim, input M4.95, targets M>=6.75 | **0.91, 0.78, 0.65, 0.89, 0.78, 0.71** for slip-rate factors 1 to 1/1024 (Table 4) | same; no ETAS or random control | FT-part |
| Christophersen et al. 2024, SRL 95:3464, automatic detection | real and simulated | several scale-increase identifications for most majors | whether a null was used: **not established** | SS |

- claim; `single-study` each, same group. Network B matters: EEPAS can gain about 0.5 in a world *without* aftershocks, so a gain there is not proof of ETAS clustering either.
- Real-catalogue EEPAS minus PPE in the 2017 Table 4: California 0.32, Kanto 0.42, NZ 0.46.

### 1.7 The result under test: Rastin & Rhoades 2026, Geosciences 16:267 [FT]
claim; `single-study`. https://www.mdpi.com/2076-3263/16/7/267
- ISC-GEM, input M>=5.95, targets M>=7.45, depth <=40 km; warm-up from 1964; fit 1994-2013 (85 targets); test 2014-2019 (19); lag 50 days; aftershocks down-weighted.

| Model | IG over SUP, fit (Table 3) | IG over SUP, test (Table 4) | expected N (19 seen) |
|---|---|---|---|
| SUP | 0 | 0 | 25.5 |
| PPE | 1.67 | 1.22 | 31.5 (fails Poisson N-test) |
| PPE-EEPAS | 2.21 | 2.03 | 25.7 |
| GSR | 1.77 | 1.77 | 25.4 |
| GSR-PPE | 2.12 | 1.86 | 28.6 |
| GSR-EEPAS | 2.37 | 2.27 | 24.7 |
| GSR-PPE-EEPAS1 / 2 | 2.38 / 2.41 | 2.23 / 2.29 | 25.4 / 24.8 |

- **The 0.81 is partly a PPE collapse**: PPE falls 1.67 to 1.22 while PPE-EEPAS falls only 2.21 to 2.03. PPE smooths M>=7.45 epicentres only; EEPAS uses M>=5.95. **The simulation should carry a third arm, PPE smoothed on M>=5.95**, because the gain may come from spatial information in smaller events rather than time.
- PPE over-predicts by 12.5 events. In the IG formula (eq. 17) the count term alone is worth (31.5-25.7)/19 = **0.31 of the 0.81** [CALC].
- **The tables have now been read, so the "Wait for its parameter tables" condition can be lifted.** Table 1: b 1.13 (M>=7.45), bEEP 0.93, a 0.45, d 45.5 km, s 5.61e-13. Table 2, EEPTV1 (EEPTV2): aM 1.45, bM 1.00, sigmaM 0.32, aT 1.20 (1.36), bT 0.40, sigmaT 0.23, sigmaA 4.45 (2.95), bA 0.43. Mixing for PPE-EEPAS: 0.26 PPE, 0.74 EEPTV.

## 2. Prospective CSEP results and hybrids

| Test | Prospective? | Targets | Result | Access and tag |
|---|---|---|---|---|
| NZ centre, Rhoades et al. 2018, SRL 89:1229. 3-month class, 2009-07 to 2017-09 | Yes, scored with the Dec 2017 catalogue | M>=4.95 | Best model EEPAS-0F: **about 0.5** over PPE. To end 2012: **no EEPAS version beat PPE significantly**. From 2013: all did, about **0.6**. All models under-predicted | [FT, accepted manuscript] claim, `single-study` |
| same, one-day class | Same centre; two sequences | M>=3.95 | ETAS over PPE_1d about 4.5 (Darfield) and 4 (Kaikoura); over PPE_5y almost 7 and about 6. **EEPAS not scored against ETAS** | same |
| California, Schneider et al. 2014, GJI 198:1307 | **Yes**, 14 quarters, 2009-06 to 2012-09 | M>=4.95, **23 events, 8 in the El Mayor quarter** | All EEPAS versions significantly beat both PPE models; values only in Fig. 6 (not seen). "Not conclusive enough to label a true evaluation winner". No ETAS | [FT-part] claim, `single-study` |
| Japan, Tsuruoka et al. 2012, EPS | Yes | 15 observed (class and period not confirmed) | EEPAS expected 30.98, PPE 30.79: both over-predict by about 2x. No gain found | [SS] claim, `unverified` |
| STEP-EEPAS, Rhoades & Gerstenberger 2009, BSSA 99:636 | **No** | California M>=5, 1984-2004, 24 h | Weights 0.42 EEPAS, 0.58 STEP; probability gain >2 (IG >0.7) over each alone | [2nd + SS] claim, `single-study` |
| EEPAS with aftershocks (EAS), GJI 178:244 | No (independent 10-y test) | California, Kanto | about +0.1 over EEPAS | [2nd] |
| Janus 2013; Canterbury 2016 | No | see 1.3, 1.5 | | |

Darfield 2010 had **no** precursory scale increase in the instrumental catalogue (NZ 2018 paper). NZ manuscript: https://research-information.bris.ac.uk/ws/files/156110825/NZ_testing_paper_SRL_final.pdf

**Reading:** EEPAS over smoothed seismicity (0.5-0.6) has prospective support in two centres, run with the model's authors. EEPAS over ETAS has **no prospective support that I found**.

## 3. Criticism and the ordinary-clustering alternative
- **No direct published rebuttal of precursory scale increase found**, and no independent null-model test. That is a gap, not support.
- **Hardebeck, Felzer & Michael 2008, JGR** [ABS], doi 10.1029/2007JB005410. rebuttal / negative; `negative-result`; it concerns AMR, *not* EEPAS. "When spatiotemporal clustering is included in the simulations, similar AMR signals are found by data fitting in both the real and synthetic data sets". Previously proposed scaling relations between AMR duration, extent and mainshock magnitude are "statistical artifacts caused by the use of a minimum magnitude... that scales with the main shock magnitude". It asks that future work "include complete tests against synthetic catalogs that include spatiotemporal clustering". EEPAS also rests on precursor-mainshock scaling relations; carrying the criticism over is my inference.
- **Identification is not unique.** The 2022 review (section 6.3) says several scale-increase identifications, with very different area and time, are possible for one mainshock, and reads this as a space-time trade-off. It equally allows selection freedom (my comment).
- **Helmstetter & Sornette 2003, JGR 108:2457** [FT, arXiv physics/0210130]. claim; `single-study` as tagged here (wider replication not checked). ETAS with alpha 0.8, b 1, theta 0.2 models the stacked foreshock patterns: inverse Omori rise; number of foreshocks independent of mainshock magnitude; an added magnitude term with slope b' = b - alpha (theory 0.2 +/- 0.2, fitted 0.6 +/- 0.1); migration toward the mainshock. Stacked acceleration is seen **up to 10 years before** and to about 200 km. For alpha < b, mainshocks are more likely triggered by small events.
- **Helmstetter, Sornette & Grasso 2003** [FT-part, arXiv cond-mat/0205499]. claim/method; `single-study`. The inverse Omori law and apparent b-value drop follow from conditioning on a mainshock. **Counter-evidence to use fairly:** they say this acts over weeks to months, while claimed years-to-decades precursors are longer, and offer ETAS as "a null-hypothesis".
- **Helmstetter & Sornette 2003, predictability in ETAS** [FT-part, arXiv cond-mat/0208597]. method; `single-study`. Prediction gain 21 at 1 % alarm time for M>=6 with updates every 0.5 day; forecasts must include still-unobserved cascades. This is what the Italian long-horizon ETAS appears to lack.
- Quiescence and swarms: I found **no** opened source stating that plain ETAS with alpha<beta yields precursory *quiescence*. Do not cite it. Low alpha as a swarm signature is stated by Chu et al. for ridges.

## 4. Global parameters for the null world

### 4.1 Chu, Schoenberg, Bird, Jackson & Kagan 2011, BSSA 101:2323 [FT, **author preprint**, not the journal version]
method/claim; `single-study`. http://www.stat.ucla.edu/~frederic/papers/annieetas1.pdf
- PDE, 1973-2006, depth 0-70 km, **reference magnitude 5.0**, each zone fitted alone, **uniform background within a zone**.
- Kernel (eq. 3): g = K0 (t+c)^-p [ r^2 / exp(a(m-5.0)) + d ]^-q. a is in natural-log units.
- Direct offspring (eq. 6): G(m) = pi K0 c^(1-p) d^(1-q) exp(a(m-5.0)) / [(p-1)(q-1)].

| | 1 Active continent | 2 Slow ridge | 3 Fast ridge | 4 Trench | 0 Plate interior |
|---|---|---|---|---|---|
| a (1/mag) | 0.980 | 0.180 | 0.324 | 0.942 | 0.439 |
| c (days) | 0.0781 | 0.0319 | 0.0307 | 0.0408 | 0.497 |
| p | 1.19 | 1.16 | 1.15 | 1.25 | 1.21 |
| d (km2) | 69.3 | 227 | 327 | 141 | 69.0 |
| q | 1.91 | 2.33 | 2.49 | 1.95 | 1.54 |
| K0 (as printed, events/day/km2) | 0.539 | 23.3 | 77.6 | 1.33 | 0.169 |
| mu (1e-9 events/day/km2) | 7.63 | 8.43 | 15.6 | 61.7 | 0.131 |
| beta; b | 2.73; 1.18 | 3.15; 1.37 | 2.42; 1.05 | 2.69; 1.17 | 3.07; 1.33 |
| **Branching ratio** | **0.521** | **0.481** | **0.386** | **0.559** | **0.690** |
| Info gain over uniform Poisson | 2.62 | 1.79 | 1.20 | 2.24 | 4.20 |
| Events; area (1e7 km2) | 6728; 3.36 | 3028; 1.58 | 2574; 0.844 | 26125; 1.52 | 2049; 43.8 |
| Background share [CALC] | 0.47 | 0.55 | 0.64 | 0.45 | 0.35 |
| Direct offspring later than 50 d [CALC] | 0.29 | 0.31 | 0.33 | 0.17 | 0.38 |

- [CALC] Check: eq. 6 with the printed values gives branching 0.524, 0.466, 0.381, 0.547, 0.643, agreeing with the paper to rounding except zone 0. All-zone background share is about 0.46.
- Biases to carry: the uniform background inflates triggering (the authors say so for zone 0), and the isotropic kernel depresses a. **a = 0.94-0.98 is low**; global fits below give 1.27-1.70, so M7+ events trigger far less here.

### 4.2 Kagan, Bird & Jackson 2010, PAGEOPH 167:721, critical branching model [FT]
method/claim; `single-study` (the branching model goes back to Kagan & Knopoff 1987). https://escholarship.org/uc/item/1hs2g11z
- Kernel: time density theta tM^theta dt^(-1-theta) for dt >= tM, with tM = 0.0035 day x (M/1e15 N m)^(1/3) (0.0035 d at m4). Offspring mu (M/Mt)^delta, a = 1.5 delta (**base-10 units**). Space: Rayleigh, variance eps^2 + s^2 (M/Mr)^(2/3). Omori p = 1 + theta.

**Table 2, GCMT 1982-2007/03, m>=5.55, shallow**

| | All | Trench | Act. cont. | Interior | Slow | Fast |
|---|---|---|---|---|---|---|
| N | 7720 | 5022 | 1004 | 279 | 584 | 831 |
| Independent share | 0.745 | 0.690 | 0.819 | 0.866 | 0.935 | 0.941 |
| mu | 0.131 | 0.169 | 0.093 | 0.099 | 0.042 | 0.035 |
| b | 1.02 | 0.98 | 0.96 | 1.05 | 1.28 | 1.23 |
| a (base 10) | 0.64 | 0.59 | 0.56 | 0.45 | 0.52 | 0.59 |
| theta | 0.12 | 0.11 | 0.27 | 0.1* | 0.27 | 1.0* |
| s (km, for m4) | 0.30 | 0.29 | 0.15* | 0.47 | 0.17 | 0.27 |
| eps (km) | 21.8 | 22.1 | 21.6 | 18.0 | 19.5 | 17.7 |

(* at a bound)

**PDE 1968-2006, "All" and "Trench" columns (Tables 3-5)**

| Threshold | N all | Indep. share | mu | b | a | theta | s | eps |
|---|---|---|---|---|---|---|---|---|
| m>=5.3 | 22515 | 0.733 / 0.714 | 0.102 / 0.102 | 1.07 / 1.07 | 0.69 / 0.71 | 0.39 / 0.47 | 0.37 / 0.36 | 8.9 / 8.9 |
| m>=5.0 | 45942 | 0.680 / 0.661 | 0.141 / 0.140 | 1.05 / 1.04 | 0.63 / 0.65 | 0.28 / 0.33 | 0.38 / 0.37 | 9.5 / 9.7 |
| m>=4.7 | 88920 | 0.637 / 0.614 | 0.177 / 0.184 | 1.00 / 0.97 | 0.58 / 0.57 | 0.22 / 0.23 | 0.36 / 0.40 | 14.0 / 14.3 |

- mu is offspring of a *threshold-size* parent, although the paper labels it "branching ratio". Do not compare it directly with 0.52 in 4.1.
- The independent share **rises with threshold** (0.64, 0.68, 0.73, 0.745), so expect about 0.75 or more at M>=5.95 (my extrapolation).
- The GCMT theta of 0.11-0.12 gives a very long tail: about 42 % of an M6 parent's direct offspring, and 51 % of an M7.5's, come after 50 days [CALC]. This is the published "strong long-lived aftershock" set.

### 4.3 Global single-set ETAS, "Reduced seismic activity after mega earthquakes", arXiv 2310.02560, Table 2 [FT]
method; `single-study`, `preprint` version read. USGS catalogue 1979-2023, **M0 = 5.1**, spatially varying background, b = 1.
- Rate = A exp(alpha(M-5.1)) (1+t/c)^-p x (q-1)/(pi z^2) (1+r^2/z^2)^-q, z = D exp(gamma(M-5.1)).
- mu0 2.8/day; A 1.38; alpha 1.70; p 1.06; c 0.0083 d; q 2.03; D 9.2 km; gamma 0.50.
- [CALC] Branching about 0.73 over infinite time. About 59 % of direct offspring come after 50 days and only 58 % arrive within 44 years, so the effective in-catalogue branching is about 0.42. **Specify the time truncation in the simulation; results will depend on it.**

### 4.4 Pooled eight subduction margins, arXiv 2611.12890, Table 6 [FT-part]
method; `single-study`, `preprint`, new. **Reference Mw 5.5**, GCMT, 3,210 scored training events.
- K 0.14902 (offspring of an Mc parent), alpha 1.2652, c 0.14099 d, p 1.2062, d 19.187 km, q 1.6021; interactions cut at 3,650 days and 400 km. Spatial kernel is a power law in (1+r^2/d^2) with **no magnitude scaling**.
- [CALC] Branching 0.33 at b = 1; 30 % of direct offspring after 50 days.
- Its own bootstrap finds the estimator biased: against true K 0.149, c 0.141, p 1.206 the median refit is 0.112, 0.205, 1.337. This is the closest published magnitude threshold to 5.95.

### 4.5 Zhang, Werner & Goda 2020, BSSA 110:191, M9-class sequences [FT-part, accepted manuscript, Zenodo 4270128]
claim; `single-study`. NEIC, Mcut 4.5, depth <100 km. Table 6 medians +/- SE: K0 0.04 +/- 0.02, alpha 2.3 (fixed), c 0.03 +/- 0.01 d, p 1.21 +/- 0.08, d 23.48 +/- 18.17 km2, gamma 1.61 +/- 0.29, q 1.68 +/- 0.55. alpha is about equal to beta, so this is a high-productivity stress test. It needs a maximum magnitude to stay subcritical.

### 4.6 Page et al. 2016, BSSA 106:2290 [FT, early edition]
method; `single-study`; USGS authors. Rate = 10^(a + b(Mmain - Mc)) (t+c)^-p in days, with alpha = b = 1 assumed, c = 0.018 d, M>=6 mainshocks 1990-2015, Mcat 4.5, **10-day fits of whole sequences, not ETAS**. NEIC b = 1.03.

| Region | a | p | | Region | a | p |
|---|---|---|---|---|---|---|
| ANSR-ABSLDEC | -2.04 | 1.01 | | SOR-GENERIC | -2.98 | 0.97 |
| ANSR-ABSLOCB | -2.00 | 0.64 | | SCR-GENERIC | -2.28 | 0.73 |
| ANSR-ABSLSHC | -2.44 | 1.06 | | **SZ-GENERIC (935 seq.)** | **-2.09** | **0.88** |
| ANSR-DEEPCON | -2.01 | 0.98 | | SZ-INLBACK | -2.09 | 0.86 |
| ANSR-HOTSPOT | -2.84 | 1.12 | | SZ-ONSHORE | -2.02 | 0.81 |
| ANSR-OCEANBD | -2.69 | 1.08 | | SZ-OUTERTR | -1.97 | 0.92 |
| ANSR-SHALCON | -2.16 | 0.98 | | | | |

Productivity varies by up to about an order of magnitude between regions, and strongly between sequences (sigma of a about 0.71 for all). Constant-productivity ETAS understates that spread.

### 4.7 Long-term clustering beyond ETAS (a rival null worth simulating)
- **Lombardi & Marzocchi 2007, JGR** [ABS] doi 10.1029/2006JB004568. claim; `single-study`. World Ms>=7.0 since 1900: events cluster "with features similar to smaller events", and some regions show long-term rate changes. Parameters are in Table 3, **not opened**.
- **Marzocchi & Lombardi 2008, JGR** [ABS] doi 10.1029/2007JB005472. claim; `single-study`. A second, slower branching step on two world catalogues beats ETAS and Poisson. Table not opened. Their later Japan paper says the global and regional time constants are "**all close to 30 years**" [FT-part, 2nd].
- Lombardi & Marzocchi 2011, Japan, M>=5.0, depth <=100 km, Table 1: nu 61/y; K 7.8e-3 y^(p-1); p 1.17; c 7.0e-5 y; alpha1 1.40; d 4.6 km; q 1.5 fixed; gamma 0.53; second step K2 0.013, **tau 30 +/- 6 y**, alpha2 ~0, d2 82 +/- 7 km, q2 1.5.
- **Why it matters:** decades-scale, ~80 km clustering is close to what EEPAS claims, without precursory scaling. If EEPAS beats pure ETAS worlds, this is the next explanation to exclude.

### 4.8 Nandan et al. 2021, EPJ ST 230 (global, M>=5) [FT of the main text]
claim; `single-study`. https://doi.org/10.1140/epjst/e2020-000259-3
- **Gives no parameter table.** Values are time series in supplementary Figs S2-S3, not opened. Kernel: K exp(a(M-Mc)) exp(-t/tau) (t+c)^-(1+omega) (r^2 + d exp(gamma(M-Mc)))^-(1+rho). GR slope 1.05 (M>=5) and 1.02 (M>=6). Parameters drift, settling after about 2011. 362 windows of 30 days: magnitude-dependent omega wins; no EEPAS arm.

### 4.9 Corner magnitude, tapered Gutenberg-Richter (95 % ranges)

| Source | Set | beta | corner m |
|---|---|---|---|
| Kagan et al. 2010 Table 1, m>=5.6 [FT] | Global shallow, N 6538 | 0.671 (+/-0.021) | **8.73** (+unbounded / -0.34) |
| same | Trenches | 0.639 (+/-0.024) | 8.75 (+unbounded / -0.35) |
| same | Active continent | 0.647 | 7.59 (+0.72 / -0.25) |
| same | Interior; slow ridge; fast ridge | 0.639; 0.812; 0.767 | 8.15; 7.38; 6.79 |
| Bird & Kagan 2004 Table 5 [FT] | Subduction, 20th century | 0.64 +/- 0.04 | **9.58** (-0.46) |
| same | CRB; CTF; CCB; OCB | 0.65; 0.65; 0.62; 0.53 | 7.64; 8.01; 8.46; 8.04 |
| Kagan 2010, "beta = 1/2?", arXiv 0908.1207 [FT-part] | Global 1977-2008, m>=5.8 | 0.682 | 8.9 in one figure; only a lower limit ~8.3 |
| Kagan & Jackson, Tohoku paper, arXiv 1112.5217 Table 1 [FT-part] | Subduction, 1977-2010, moment balance | 0.65 +/- 0.01 | 9.36 +/- 0.27 |

established: a taper is needed. The global upper limit is **not** constrained by the catalogue: run about 8.7 and 9.4. (I tag this from several papers of one group.)

### 4.10 Annual global counts

| Threshold | Per year | Source |
|---|---|---|
| M>=5.767 | 175.0 | GEAR1 Table 1, GCMT 1977-2013, shallow [FT-part] |
| M>=5.8 | 177.2 | Kagan arXiv 1609.08217 Table 2, GCMT 1977-2015 [FT-part] |
| M>=6.0 | 111.8 | same |
| M>=6.5 | 34.4 | same |
| M>=7.0 | 10.7 | same; GEAR1 gives 9.5 |
| M>=8 | 0.65 to 0.80 | GEAR1 Table 1 |
| **M>=5.95** | **about 113-125** | **No published statement found.** [CALC]: 113 from Michael 2014 (b 1.05, a 8.3, depth <60 km [SS]); 115-117 from tapered GR anchored on GEAR1; about 125 by interpolating the Kagan counts |
| **M>=7.45** | **4.25 (1994-2013); 3.17 (2014-2019)** | Rastin & Rhoades: 85 in 20 y, 19 in 6 y, depth <=40 km. Tapered GR gives 3.5-4.2, Michael's line 3.0 [CALC] |

- For the paper's own <=40 km window, the M>=5.95 count will be **lower** than these <=60-70 km figures. From its bEEP 0.93 as a pure ratio, 4.25 x 10^(0.93 x 1.5) is about 105/y [CALC]. The warm-up rate of targets may differ.
- Annual counts are over-dispersed: for M>=5.8, variance 742 against mean 177; for M>=7.0 they are near Poisson (10.2 v 10.7). Use this as an acceptance check for simulated worlds.

## 5. Zhuang 2026, SRL, doi 10.1785/0220260326 [ABS via Crossref]
method; `single-study` (opinion/method). Listed as CC-BY, but the publisher returned 403, so I do not know if EEPAS is mentioned.
- Defines "under-implemented ETAS": "unnecessarily restricted, weakly optimized, or otherwise disadvantaged". POGA = **P**arity of information, **O**ptimization, **G**enerality, **A**ssessment.
- It bears directly. Rastin & Rhoades has no ETAS benchmark at all, and the Italian study fails parity in the learning table (ETAS unlagged, EEPAS lagged) and probably implementation at long horizons. A fair arm is ETAS with the same M>=5.95 input, the same 50-day lag, cascades simulated through the window, and a smoothed background.

## 6. Suggested null worlds, to be fixed before any run
| World | Set | Role |
|---|---|---|
| A | Chu 2011 by zone (4.1) | low alpha, moderate branching |
| B | Global M5.1 fit (4.3), truncation stated | high alpha, very long tail |
| C | Pooled margins (4.4) | nearest threshold |
| D | Kagan 2010 GCMT "All", theta 0.12 (4.2) | long-lived memory, low triggering |
| E | alpha 2.3, M9-class (4.5) | stress test only |
| F | C plus a 30-y, 80-km second branching (4.7) | rival explanation, not pure ETAS |

**Threshold transfer is a trap.** Published sets refer to M 5.0-5.5, the study to M 5.95. Dropping parents below 5.95 while keeping alpha multiplies branching by exp((alpha-beta) x dM). For Chu that leaves only about 0.03-0.10 [CALC], far below what a refit at 5.95 would show, because it loses chains through smaller events. **Simulate from the published reference magnitude and then discard events below 5.95.** Check that the thinned worlds keep an independent share near 0.75 and the over-dispersion in 4.10.

**Reserved-data note:** the 2014-2019 test period covers Nepal 2015. Only published totals were used here; no catalogue was opened.

## Not opened
- Rhoades 2013 BSSA 103:2203 (ETAS/EEPAS/PPE mixture): publisher 403. Numbers come from the 2022 EEPAS review, a GNS report and search summaries. The stand-alone EEPAS-minus-ETAS gain per horizon was not obtained
- Biondini et al. 2023 supplementary Tables S1-S8 (exact IGPA values): not opened; test-period values were read by eye from Figs 8 and 13
- Console et al. 2006 JGR (Greece): abstract only, no numbers
- Rhoades & Gerstenberger 2009 BSSA (STEP-EEPAS): not opened; review and search summary only
- Zhuang 2026 SRL 10.1785/0220260326: publisher 403 although listed CC-BY; abstract only
- Lombardi & Marzocchi 2007 JGR: 403; abstract only, parameter Table 3 not seen
- Marzocchi & Lombardi 2008 JGR (global double branching): 403; abstract only, parameter tables not seen
- Hardebeck, Felzer & Michael 2008 JGR: abstract only
- Christophersen et al. 2024 SRL (automatic identification of the precursory scale increase): publisher 403 and GFZ copy timed out; whether an ETAS or random null was used is not established
- Tsuruoka et al. 2012 EPS (CSEP Japan): login redirect; search summary only
- EPS 2014 66:37 (combining forecasts by differential probability gains, uses EEPAS): login redirect; not used in the report
- Chu et al. 2011 BSSA journal version: not opened; the author preprint on the UCLA server was read, so final values may differ
- Nandan et al. 2021 supplement (Figs S2-S3, the only place its parameter values appear): not opened
- Schneider et al. 2014, Rhoades et al. 2016, Rhoades et al. 2011 and the 2017 RSQSim paper (GJI): only the first ~100,000 characters via machine extraction; figures, image tables and page ends not seen
- NZ CSEP 2018 electronic supplement (Tables S6-S8 with exact T-test values): not opened
- Michael 2014 BSSA (ISC-GEM completeness, a and b values): search summary only
- Rhoades & Evison 2004-2006 originals, Steacy et al., Iwata, Ebrahimian, Zhuang/Ogata global fits: no usable global parameter table found and originals not opened
- No earthquake catalogue was opened or downloaded

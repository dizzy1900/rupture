# SYNTHETIC toy simulations behind INFERENCE_DESIGN.md

Written by `docs/evidence/inference_toys.py`; do not edit. The laws are invented. Nothing here is evidence about any model, region or published result. A share p from n schedules has a standard error of sqrt(p (1 - p) / n). Seed 20261224, numpy 2.5.2, scipy 1.18.1.

## 1. The Poisson N-test on the true model

Share of windows in which a two-sided 5 % Poisson N-test rejects the law that produced the count. Exact, not simulated.

| Toy | Mean | Variance / mean | Rejected |
|---|---|---|---|
| quiet | 0.900 | 3.246 | 0.049 |
| active | 30.000 | 8.488 | 0.417 |

## 2. 95 % intervals for a mean score difference that is exactly zero

Two forecasts at 0.5 and 1.756 times the true mean tie on expected score. Share of 4 000 schedules whose interval misses zero, with the larger one-sided share in brackets; bootstrap 1 000 schedules of 1 000 window resamples.

| Toy | t, 55 windows | t, 110 windows | Window bootstrap, 55 |
|---|---|---|---|
| quiet, mean 0.9 | 0.106 (0.102) | 0.081 (0.077) | 0.123 |
| active, mean 30, variance 3.25 x mean | 0.054 (0.037) | 0.056 (0.037) | 0.074 |
| active, mean 30, variance 8.5 x mean | 0.060 (0.052) | 0.060 (0.045) | 0.064 |
| quiet, uncapped | 0.311 (0.311) | 0.337 (0.337) | not run |
| active, uncapped | 0.385 (0.385) | 0.393 (0.393) | not run |

## 3. The three-component rank test: size, and power by component

Law under test: the base law at mean 0.9, 55 windows, 10,000 schedules. Nominal: any component 0.05; one side of one component 0.0083.

| Truth | Randomised: any | Seed-free: any | Seed-free location low / high | Seed-free dispersion low / high |
|---|---|---|---|---|
| the law itself | 0.033 | 0.034 | 0.006 / 0.010 | 0.001 / 0.019 |
| rate x 2 | 0.943 | 0.973 | 0.000 / 0.973 | 0.000 / 0.625 |
| rate x 0.5 | 0.554 | 0.698 | 0.697 / 0.000 | 0.000 / 0.001 |
| rate x 1.25 | 0.121 | 0.169 | 0.000 / 0.140 | 0.000 / 0.065 |
| same mean, yield x 2 | 0.109 | 0.128 | 0.033 / 0.003 | 0.000 / 0.079 |
| same mean, yield x 3 | 0.179 | 0.228 | 0.082 / 0.001 | 0.000 / 0.132 |
| same mean, yield x 0.5 | 0.037 | 0.032 | 0.002 / 0.026 | 0.001 / 0.004 |
| same mean, Poisson | 0.129 | 0.159 | 0.000 / 0.114 | 0.048 / 0.000 |

## 4. What the dispersion gate asks for

Power of the seed-free test of the base law (variance 3.25 x mean) against same-mean alternatives, 4,000 schedules. `grouped_2` and `half_clustered` are the gate of design section 7; `yield x 2` is shown because it is what 'clustering doubled' suggests and is not what the gate uses. The gate needs 0.8.

| Mean | Windows | `grouped_2` | `grouped_3` | yield x 2 | `half_clustered` |
|---|---|---|---|---|---|
| 0.900 | 55 | 0.053 | 0.091 | 0.129 | 0.050 |
| 0.900 | 110 | 0.070 | 0.152 | 0.163 | 0.107 |
| 0.900 | 400 | 0.141 | 0.442 | 0.410 | 0.619 |
| 0.900 | 1600 | 0.481 | 0.996 | 0.972 | 1.000 |
| 3.000 | 55 | 0.074 | 0.184 | 0.283 | 0.140 |
| 3.000 | 110 | 0.111 | 0.316 | 0.401 | 0.377 |
| 3.000 | 400 | 0.284 | 0.836 | 0.886 | 0.978 |
| 3.000 | 1600 | 0.845 | 1.000 | 1.000 | 1.000 |
| 6.000 | 55 | 0.089 | 0.201 | 0.380 | 0.144 |
| 6.000 | 110 | 0.104 | 0.319 | 0.558 | 0.461 |
| 6.000 | 400 | 0.293 | 0.836 | 0.976 | 0.995 |
| 6.000 | 1600 | 0.855 | 1.000 | 1.000 | 1.000 |
| 30.000 | 55 | 0.084 | 0.188 | 0.618 | 0.210 |
| 30.000 | 110 | 0.102 | 0.260 | 0.867 | 0.630 |
| 30.000 | 400 | 0.243 | 0.715 | 1.000 | 1.000 |
| 30.000 | 1600 | 0.716 | 0.999 | 1.000 | 1.000 |

Variance over mean: base 3.25, grouped_2 3.55, grouped_3 3.85, yield x 2 5.49, half_clustered 2.12.

## 5. A forecast law with the right mean and the wrong spread

The truth is the base law; 55 windows, 10,000 schedules; seed-free, randomised in brackets. The power columns are the forecast law's own.

| Mean | Forecast law | Variance / mean | Rejected | Power, rate x 2 | Power, rate x 0.5 | Power, Poisson truth |
|---|---|---|---|---|---|---|
| 6.000 | the truth | 3.246 | 0.030 (0.032) | 1.000 (1.000) | 1.000 (1.000) | 0.846 |
| 6.000 | yield x 2 | 5.493 | 0.076 (0.127) | 1.000 (1.000) | 1.000 (1.000) | 0.982 |
| 6.000 | yield x 3 | 7.739 | 0.244 (0.331) | 1.000 (1.000) | 1.000 (1.000) | 0.998 |
| 6.000 | yield x 0.5 | 2.123 | 0.332 (0.272) | 1.000 (1.000) | 1.000 (1.000) | 0.476 |
| 6.000 | Poisson | 1.000 | 0.993 (0.988) | 1.000 (1.000) | 1.000 (1.000) | 0.034 |
| 0.900 | the truth | 3.246 | 0.034 (0.035) | 0.975 (0.936) | 0.708 (0.564) | 0.157 |
| 0.900 | yield x 2 | 5.493 | 0.044 (0.043) | 0.944 (0.877) | 0.591 (0.441) | 0.368 |
| 0.900 | yield x 3 | 7.739 | 0.091 (0.070) | 0.917 (0.815) | 0.496 (0.363) | 0.572 |
| 0.900 | yield x 0.5 | 2.123 | 0.140 (0.111) | 0.989 (0.972) | 0.786 (0.652) | 0.080 |
| 0.900 | Poisson | 1.000 | 0.798 (0.696) | 1.000 (1.000) | 0.944 (0.876) | 0.034 |

## 6. Preferring a strictly worse challenger: right mean, wrong clustering

B's mean is exact, A is at 0.79 times it. Share of 2,000 schedules preferring A: the withdrawn rule / the candidate / the candidate with yield x 2 and x 3 added to its family. 29 scales from 0.20 to 5.01, centred on 1; reaching either end is not decidable.

| Truth | mean 0.9, W = 55 | mean 6.0, W = 55 | mean 3.0, W = 110 |
|---|---|---|---|
| B's own law | 0.038 / 0.001 / 0.001 | 0.042 / 0.001 / 0.000 | 0.036 / 0.002 / 0.001 |
| half the roots, yield x 2 | 0.145 / 0.006 / 0.000 | 0.159 / 0.023 / 0.003 | 0.146 / 0.018 / 0.002 |
| a third of the roots, yield x 3 | 0.242 / 0.011 / 0.001 | 0.229 / 0.083 / 0.012 | 0.249 / 0.098 / 0.006 |
| a fifth of the roots, yield x 5 | 0.406 / 0.052 / 0.009 | 0.288 / 0.192 / 0.117 | 0.312 / 0.229 / 0.117 |
| productivity exponent 1.95 | 0.127 / 0.003 / 0.000 | 0.174 / 0.032 / 0.001 | 0.189 / 0.023 / 0.002 |
| cap 1.5 units higher | 0.110 / 0.001 / 0.000 | 0.192 / 0.022 / 0.002 | 0.172 / 0.018 / 0.007 |
| twice the roots, yield x 0.5 | 0.012 / 0.000 / 0.000 | 0.007 / 0.000 / 0.000 | 0.003 / 0.002 / 0.002 |

## 7. Preferring the worse forecast: right clustering, both means wrong

B at 1.12 to 1.58 and A at 0.50 to 0.79 times the truth, every cell in which A is worse. Largest share over cells.

| Mean | Windows | Rule | Largest share | Cell |
|---|---|---|---|---|
| 0.900 | 55 | withdrawn | 0.189 | B 1.26, A 0.71 |
| 0.900 | 55 | candidate | 0.001 | B 1.58, A 0.50 |
| 6.000 | 55 | withdrawn | 0.043 | B 1.12, A 0.79 |
| 6.000 | 55 | candidate | 0.002 | B 1.12, A 0.79 |

## 8. Power of the candidate: the challenger is exactly right

Share preferring A, by B's total over the truth; smaller family / wider family. 'At end' is the share the end-of-grid rule makes undecidable (smaller family).

| Mean | Windows | B / truth | Prefers A | At end |
|---|---|---|---|---|
| 0.900 | 55 | 2.00 | 0.294 / 0.099 | 0.001 |
| 0.900 | 55 | 1.41 | 0.025 / 0.005 | 0.000 |
| 0.900 | 55 | 0.63 | 0.128 / 0.124 | 0.000 |
| 0.900 | 55 | 0.50 | 0.244 / 0.244 | 0.001 |
| 6.000 | 55 | 2.00 | 0.997 / 0.948 | 0.000 |
| 6.000 | 55 | 1.41 | 0.448 / 0.084 | 0.000 |
| 6.000 | 55 | 0.63 | 0.490 / 0.490 | 0.000 |
| 6.000 | 55 | 0.50 | 0.882 / 0.885 | 0.000 |

## 9. Size under sequential dependence

The mean number of roots in a window is n0 + eta x (the previous window's count, at most 60). 55 windows, 4,000 schedules, law-product reference of 1,000 draws a schedule. Nominal: 0.0167 per two-sided component, 0.05 for any; the normal reference column is the dispersion component on its high side, nominal 0.0083.

| Toy | Mean | Location | Dispersion | Any | Dispersion high, normal ref. |
|---|---|---|---|---|---|
| quiet | 0.887 | 0.015 | 0.018 | 0.032 | 0.015 |
| stronger | 0.906 | 0.015 | 0.018 | 0.029 | 0.015 |
| active | 5.998 | 0.014 | 0.019 | 0.036 | 0.015 |


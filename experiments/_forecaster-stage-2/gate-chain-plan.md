# Plan: how often the gates of stages S2 to S6 let a true gain through

Committed 2026-12-31 (UTC), before any code for it. SYNTHETIC numbers and published values only. No catalogue
row is read, no model fitted, no threshold of [the design](../../docs/FORECASTER_DESIGN.md) changed.
**This is a planning calculation, not an experiment on a hypothesis**, so it is not registered.

## What existed before

Section 8.3 has a normal table for three gates in a row (D-score, validation, test), with an assumed spread `s`. It says that it
leaves out the ceiling gate, Part A, the oracle test and the consistency tests, and asks for a simulation by whole sequences.
ADR-0078 has evidence on gate S2(a). ADR-0082 and calibration stage 1 have evidence on the intervals. No simulation
of the chain exists on any pushed branch. This builds on all three.

## Questions

1. How often does a true gain `g` (nats per event, over the best comparator) reach a registered claim?
2. How often does no gain reach one?
3. `G50`: the smallest `g` that reaches a claim more often than not.

`g` is on the grid 0, 0.005, 0.01, 0.015, 0.02, 0.022, 0.03, 0.04, 0.05, 0.075, 0.1, 0.15, 0.2, 0.3. `G50` is read by a straight line
between neighbours. If the chance is below one half at 0.3 it is reported as "above 0.3".

## Part 1: the normal chain, gate by gate

400,000 draws a cell. Each period's estimate is `N(g, SE)`, independent, `SE` in {0.0065, 0.013, 0.026} as in section 8.3.
Gates are added one at a time, each by the rule the design writes:

| Step | Rule | Source |
|---|---|---|
| N0 | D: `ĝ ≥ SE`. V: `ĝ ≥ 2.96 SE`. T: `ĝ ≥ 1.96 SE` | § 8.3, S3, S4(a), S6 |
| N1 | N0, and Part C: the oracle's gain on D-score is at least 0.02. The oracle's estimate is `ĝ_D` plus 16 nats over 15,000 events (about half a nat for each fitted parameter of both models: arithmetic) | § 11 |
| N2 | N1, and arm A2: the upper 95 % bound of the mean gain on 16 synthetic catalogues is at least 0.02, with a standard error of 0.004 and a true value of `g`. For `g = 0` this gate is passed, because A2 has scatter put in | § 11 |
| N3 | N2, and consistency: S5(e) with its 2 points, then § 12's condition (2) with no tolerance | § 10, § 12 |
| N4 | N3, and the comparator is the best of four: three more comparators as good as E2, each with an independent error of half `SE` | § 5.5 |

**Consistency.** 3,287 validation days and 4,764 test days; El Mayor-Cucapah and Ridgecrest take 60 days each (the design leaves them open).
On a share `δ` of days one model passes a test and the other fails; given that, RP-ETAS-I is the one that passes with chance `w`.
Three tests are independent. The two comparators share each discordant day with chance one half. The main arm is `δ = 0.01`, `w = 0.5`
(equally well calibrated). Also reported: `δ` in {0.002, 0.03}, `w` in {0.6, 0.75}. **All of these are assumptions, nobody has measured them.**

Gates with no computable chance are **taken as passed**: A1, A2's time-rescaling rule, the profile at `ψ = 0`, both shuffles, S4(b), S5(a) to (d).
So every figure is an upper limit.

## Part 2: the chain on simulated sequences

2,000 worlds for each of the four rows below. A world is one run of events in time: a branching process with the published exponents, with gamma productivity
(coefficient of variation 1.05, the design's), 1,768 events a year (23,059 over ComCat_25's test period), 60 years of burn-in, then 97, 109 and 158
windows of 30 days for D-score, validation and test. Places are not simulated.

| Row | α/β | Branching ratio | β | Omori: log10 c, ω, log10 τ |
|---|---|---|---|---|
| R41 | 0.41 | 0.95 | 2.32 | -2.52, -0.02, 3.57 |
| R44 | 0.44 | 0.94 | 2.33 | -2.97, -0.05, 4.03 |
| R46 | 0.46 | 0.93 | 2.37 | -2.85, -0.06, 3.92 |
| R78 | 0.78 | 0.80 | ln 10 | as R41 |

The first three are Mizrahi et al. (2021) as section 1.2 quotes them. Magnitudes are capped at `m_ref + 6.45`.

**The gain series.** Parents expected to have at least five direct aftershocks are the learnable ones. For each, the filter with known parentage gains
`ln NB(n; κH) - ln Poisson(n; κH)` as its aftershocks arrive. `e_w` is that gain in window `w` minus its exact expectation, so it has mean zero and the
heavy tail the mechanism gives it. The injected mean follows each window's expected learnable aftershocks `L_w`, as section 8.3 asks:

    G_w = m e_w + g N_p L_w / (sum of L_w over the period)

`m` has four values: 1 (the mechanism's own noise), and the three that make the median over worlds of the validation period's standard error (block length 1)
equal to 0.0065, 0.013 and 0.026.

**Intervals.** Percentile bootstrap, 1,000 resamples, circular blocks of 1, 2, 3, 5 and 8 windows, and whole sequences: an event at least 2.5 above `m_ref`, largest first,
none within 30 days after a larger one; its windows for 30 days are one unit, units that touch are joined, every other window is a unit. `SE` is the widest of the six
widths over 3.92. A test claim needs all six to exclude zero.

**Steps.** S0: D futility, V rule, test claim. S1: S0 and Part C as in N1. S2: S1, and A2 and consistency as independent chances from Part 1's main arm.
Reported beside them: the miss rate of the six-interval rule at `g = 0` in each period, Kish's number of windows, and S0 with the gain injected at its population rate, so that a period
with few large parents has less to find.

## Part 3: the gates of stage S2

- **S2(a)** from ADR-0078's published shares. The mean over 20 catalogues of the best forecaster *estimated from above* (0.344, standard error 0.0150 on 60 catalogues) against 0.5.
- **S2(b)**: the ceiling of section 3.1 computed again, over α/β, branching ratio and coefficients of variation 0.8, 1.05 and 1.3. The α/β at which it reaches 0.02.
- **S2(c)**: whether the ceiling is at least `G50`.

## What would have to change

Described only, with the same worlds. No threshold is moved. The chance of a claim, and `G50`, for: one read of validation; one read of the test period; validation and test pooled
in one read; the chain without D-score's futility rule and Part C.

## The verdict, fixed now

"**The programme could seldom succeed as written**" is said if the chance of a claim at `g = 0.022`, the largest published ceiling, is below one half at the last step of
Part 1 for `SE` = 0.013, *or* gate S2(a) stops it whatever `g` is. Both are reported either way.

ADR-0082 suspends the interval behind three of the gates. While it does, no claim can be made at all, and nothing here may be read as calibrating an interval.

## Marks on the code

| Mark | Passes if |
|---|---|
| M1 | N0 gives every entry of section 8.3's table that has two decimals to within 0.01, and those written "< 0.001" below 0.0015 |
| M2 | The ceiling for learnable parents is within 0.002 of section 3.1 for its seven numbered single-value rows (below 0.1) and within 0.01 for those above |
| M3 | In each row, the mean over worlds of the period sum of `e_w`, over its standard error, is below 3.5 in absolute value, for all three periods |
| M4 | The fast bootstrap and `rupture.scoring.blocks.moving_block_bootstrap` agree on five worlds at lengths 1 and 8 with 20,000 resamples: both ends within 5 % of the interval's width |
| M5 | Every probability of Part 2 has a binomial standard error of at most 0.0115 |

Seed 20270201, with the part, row and world number appended. Ceiling: 1.5 processor hours. One batch of 50 worlds is timed first; if 2,000 worlds a row do not fit, the number is cut to what fits, before any result is
read, and said. A failed mark is reported as failed. A bug found by a mark is fixed and the run made again in full, and said.

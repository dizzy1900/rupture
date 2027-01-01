# Plan: would the sequence measurement mislead?

Written 2026-12-31 (UTC) and committed before the code it judges. **SYNTHETIC catalogues only.** No earthquake row is read, fitted or scored and nothing is registered.
It carries out steps 2 and 3 of [FORECASTER_DESIGN_2](../../docs/FORECASTER_DESIGN_2.md) § 7. Results go to proposed ADR-0106.

## The question

The proposed measurement compares **B**, an ETAS-I (E1) whose triggered rate has three age factors fitted on earlier sequences, with **A**, the same times a productivity that follows each sequence. At published parameters the expected gain is
0.009 to 0.018 nats an event. **How large a gain appears when no sequence differs from another?** If it is comparable, the measurement must not be made.

**Known before this plan.** ADR-0102's simulation, times only and the law known: false gain 0.0002 nats an event on S42 with a spread of 0.003 between programmes (R44 and R78 alike), and 0.014 with a spread of 0.009 where the published scatter is real (R44).
Nobody has looked at places, elongated ruptures or a base that was fitted.

## 1. The device, exactly

*Rows* are recorded events in time order; *targets* are rows at or above the completeness level. `R(t,x)` is E1's triggered rate, `mu` its even background, `q(t)` the recorded share at the level of `t`. "Earlier" is strict, in whole nanoseconds.

1. **Opening.** Rows are taken in time order. A recorded row of M 5.0 or larger opens a sequence unless it lies within 100 km (great circle) of the first event of a sequence that is still open. A sequence is open for ages `0 < t - t_s <= 30` days. A later, larger event inside it opens nothing. Nothing after a row can change whether it opens one.
2. **Zone.** The region cut by a regular 24-corner polygon at 100 km round the first event (corners on the circle, one of them due north, edges straight in longitude and latitude). While another sequence is open whose first event is under 200 km away, the zone is also cut by the straight line, in longitude and latitude, through the two points
   that lie 150 km from the great-circle midpoint, at right angles to the line joining the two first events; each keeps its own side. So a zone changes only when a neighbour opens or closes, for times strictly after that instant, and the event and its expected count always use the same polygon. An event in no zone, or outside every polygon, counts for no sequence.
3. **B.** In the zone of `s`, at age `u`: `mu + f(u) R`, with `f` one of three numbers for ages up to 1 day, 1 to 7, over 7. `f_1` acts from age 0.01 day. Outside zones, and before that age, A and B are E1 and equal.
4. **A.** `mu + m(t) R`, `G(t) = (1 + psi N)/(1 + psi L)`, `m = c f(u) G(t)` held by item 5. `N(t)` is the sum over targets `i` with `t_s + 0.01 <= t_i < t` **that lay in the zone of `s` as it stood at `t_i`** of `m(t_i) R_i / (mu + m(t_i) R_i)`. `L(t)` is the integral from
   `t_s + 0.01` to `t` of `q c f Rzone`, with `Rzone(t')` the integral of `R` over the zone as it stood at `t'`. Neither fades, and nothing is taken out or put back when the zone changes. `m` inside `N` has the limit applied; `L` has not.
5. **Upper limit, an explicit choice.** `none`; or `0.98`: `m = min(c f G, max(f, 0.98/n))`, at every instant, so that adapting never carries a branching ratio past 0.98 and never lowers B's own. `n` is the mean number of direct aftershocks an event has **within the length of the rows the base was fitted on**, sources included,
   because a fit cannot see further (ADR-0097); so this limit is looser than C2's and C3's, which count over all time. If `n >= 0.98` the limit is `f`. No lower limit. Both choices are run and judged.
6. **Gain of a sequence** `D_s`: over ages above 0.04 to 30 days, the sum over its targets of `ln (mu + m R)/(mu + f R)`, less the integral of `q (m - f) Rzone`. `psi = 0, c = 1` gives exactly 0.
7. **Fits**, on sequences that open at or after the start of the fitted span and close by its end. `f_k` maximises, over 0.2 to 5, the sum over their targets with ages in range `k`, (0.04, 1], (1, 7] or (7, 30], of `ln(mu + f R)` less the integral of `q f Rzone` over the same ages. Then `(c, psi)` maximises the sum of `D_s`,
   for each limit by itself, over `c` in 0.8, 0.9, 1, 1.1, 1.25 and `psi` in 0, 0.01, 0.03, 0.1, 0.3, 1 (ADR-0102's grid). Ties go to the smaller `psi`, then the `c` nearest 1, then the smaller `c`. Scored: sequences that open after that span and close by the end of the rows. Others hold their zones and count for nothing.
8. **Description.** Total gain, per sequence, per target; the largest sequence's share; the range with each sequence left out; times and places apart (times: the same with `mu` times the zone's area and `Rzone` in the logarithm); first events under M 6 alone; the part gathered while the level is at `m_ref`; the fitted `f`, `c`, `psi`; how often the limit held.

## 2. SYNTHETIC catalogues

California's benchmark polygon (its corners only). Bins of 0.1 from 2.5 to 7.9. Parameters of rows **R44** and **R78** of `gate_chain.py` (`alpha/beta` 0.44 and 0.78, branching ratio 0.94 and 0.80), with ADR-0097's generic places: `d` 0.5 km², `gamma` 1.2, `rho` 0.6. R44 stands for the published fits. R78 is an outlier, kept because true productivity may be steeper
than fits with round kernels say, which is the trap this check looks for.

Rows from day 0; fitted span days 1,000 to 4,287 (9 years), scored span to day 7,209 (8 years). The background rate is set, on *counts* from debugging draws alone, so that a mean of 89 sequences open in the 17 years.
**An M 6.9 is planted in the fitted span and an M 7.3 in the scored one**, each at a random time and place, at least 60 days from the span's end, because the real periods are publicly known to hold such events. They are background events of the same law in every other way.

| World | Truth | Judged as |
|---|---|---|
| **M** | ETAS, all sequences alike; events under `M - 4.5 - 0.75 log10(days)` after recorded events are missing, and that curve is the declared one. ETAS-I's assumptions hold | nothing to find |
| **E** | ETAS, nothing missing; aftershocks of M ≥ 5 parents lie along a rupture | nothing to find |
| **B** | E and M together, as in a real catalogue. The design's rule does not name it. It runs after the others and, if finished, is judged by the same numbers | nothing to find |
| **C** | E1's own law, exactly (`simulate_recorded_event_etas_i`), nothing planted | control |
| **P** | M, and every event has its own productivity: lognormal, mean 1, coefficient of variation 1.05 | the published effect |
| **W** | M, with the true curve 0.3 above the declared one | described |

*Rupture*: length `10^(-2.57 + 0.62 M)` km (Wells & Coppersmith 1994, strike-slip, subsurface), strike uniform, the epicentre at a uniform point of it. An aftershock starts from a uniform point of the rupture and is moved by the kernel of an M 5.0 parent.

**The base is fitted, because that is where a wrong shape does its harm.** For each of M, E, B, P and each row, E1's nine parameters are fitted by `recorded_event_fit.climb` (its bounds) on **8 separate catalogues** of the same law: 1,000 days of sources, then 1,600 days fitted, an M 6.9 planted in them. Counted catalogue `i` uses fit `i mod 8`, so a base never saw the rows it is judged on.
A fit that is refused or does not converge is replaced by the next index and counted; one that ends on a bound is kept and named. `n`, `tau` and `alpha` of every base are printed.
W uses M's fits. C uses the true parameters. The start is the truth.

**These fits see about half of the real nine years, so their errors are larger than the real one's**, and an error in `alpha` alone can make a gain. A *mean base*, the average of the 8 fits in the coordinates of the climb, keeps what the fits get wrong in common and loses most of their noise. It is run only where § 5 asks for it.

## 3. Sizes, seeds, cost

Seed `[20270401, row, world, purpose, index]`. **24 counted catalogues** in each of M and E in R44 and R78, and of P in R44; 8 of C in R44. Then B in R78 and R44, 24 each. Described, if hours are left, in this order: P in R78 (8), W in R78 (8). Index 900 and up is for debugging, calibrating counts and timing. A catalogue of over 150,000 events is drawn again with the next hundred added to the index, and counted.

One process, `nice -n 10`, one thread, files that resume. Ceiling **4 processor hours** for everything counted, fits included. M, E, P and C go together by index, 0 of each cell first, so that a stop leaves equal cells; then B likewise. Under 16 in a cell gives no verdict for it. 0.5 hours are kept back for mean bases. **Nothing is added after a result is seen.** One amendment to the sizes is allowed after timing on debugging draws and before any counted one, with no gain read.

## 4. Marks on the code

| Mark | Passes if |
|---|---|
| K1 nesting | `psi = 0, c = 1` gives `D_s = 0` in every bit, with and without the limit |
| K2 second calculation | A slow program written from § 1 by someone who has not read the device agrees, with and without the limit, on 4 small catalogues with at least 12 sequences, one raised level, and one pair where a zone opens and closes while its neighbour is open, with targets in the shared part before, during and after: log rates within 1e-6, expected counts of each sequence within 1e-6 relative, `D_s` within 1e-5 |
| K3 no look-ahead | At 200 instants, rows at or after the instant are deleted, or altered in magnitude and place. No bit changes in any rate before it, in any expected count of an interval that ends by it, in a zone or opening before it, or, where the instant is after the fitted span, in `f`, `c`, `psi`. With the declared values below, and again with fitted values, with and without the limit |
| K4 a wrong version is caught **both ways** | Three versions made to look ahead: (a) at `t` it uses `N(t + 1 day)` and `L(t + 1 day)`; (b) a sequence's zone acts from 10 days before it opens, with `f_1`; (c) the committed rule that takes the largest event first. **Declared values `f` = (1.3, 0.8, 1.2), `c` = 0.9, `psi` = 0.1, no limit**, since with `psi` = 0 nothing could be seen. Each at up to 100 instants, at least 30, from at most 60 small catalogues, **chosen so that it can be seen**: (a) a target that has another in the same zone within the day before it, both over age 0.01; (b) an opening with a target in its future zone, and in no other, in the 10 days before; (c) the largest event of a sequence that is not its first, over age 0.01, with a target of the zone over age 0.01 before it. The rows from the instant on are deleted. Expected counts are kept for every interval between neighbouring targets, day marks and zone changes, so one always ends at the instant. Each version must be caught at **90 % of its instants in its rates and at 90 % in its expected counts**, counted apart |
| K5 one owner | Every target lies in at most one zone, and the zones open at one time do not overlap (areas add to that of their union within 1e-6 relative) |
| K6 it is right where E1 is right | World C, true parameters, `f = 1`: expected over observed targets in all zones within 3 standard errors of 1 over catalogues; with `c = 1, psi = 0.1`, the mean of `exp(D_s)` within 4 standard errors of 1, and mean `D_s` not above 0 by 3 standard errors |

A bug found by a mark is fixed, everything is run again from the same seeds, and it is said. If K1, K2, K3, K5 or K6 still fails there is no verdict. If K4 fails it is reported as failed.

## 5. The stopping rule, in numbers

The *gain* of a cell is `sum D_s / sum of scored targets` over its catalogues. Intervals: 95 % percentile, 10,000 resamples in two stages: bases first, then catalogues within each base drawn. The gain of each base's group is printed. For each choice of limit:

**T, what "comparable" means: half of the smallest expected gain, 0.0045 nats an event, or half of P's own gain in R44 under the same limit if that is smaller.** Above that, a published gain could be half artefact and nobody could tell.

| A cell with nothing to find is | if |
|---|---|
| **comparable** | its gain is at or above T, **or** more than 1 catalogue in 5 shows 2T or more by itself |
| **clearly smaller** | the upper end of its interval is below T, at most 1 of the 8 bases has a gain at or above T, **and** at most 1 catalogue in 10 shows 2T or more |
| **not settled** | otherwise |

The last condition is there because the real measurement is made once. If the lower end of P's interval in R44 is not above 0, T is not defined and the outcome is *not settled*: the device does not find the published effect.

**Was it only a poor fit?** A comparable cell is run again with its mean base, same catalogues. If it is then clearly smaller, the cell is *not settled (precision of the base)*, not comparable.

| Outcome, for a choice of limit | Then |
|---|---|
| any cell of M, E or B is comparable | **The measurement must not be made in this form.** The owner is not asked to make it |
| all of M, E and B clearly smaller, and P's lower end above the upper end of each of them in R44 | **It may be put to the owner** |
| anything else | **Not settled: not put to the owner as ready.** What would settle it is said |

If the two choices of limit differ, the one that passes is the one to propose. If both pass, the owner chooses. The verdict uses fitted bases only.

**Expected, so that a surprise shows:** M clearly smaller in both rows. E and B clearly smaller in R44; in R78 a round kernel fitted to long ruptures should make large mainshocks look too weak, and adapting should then gain, perhaps more than T.

## 6. What this cannot show

Two parameter sets; an even background; the true magnitude law; one shape of rupture; the declared curve right except in W; no location error. 24 catalogues can miss a rare catalogue with a very large false gain, and a percentile interval then ends too low. E0, C1, C2 and C3 are not run here.
It says how large a false gain is on these worlds, not on real earthquakes.

## 7. Before this was committed

An agent that did not write it attacked the draft. All its findings were taken in: shared bases need a two-stage interval; a short fit must not veto by itself; the branching ratio over all time cannot be read from such fits; the first cost was several times too low; two marks could not have been passed or failed; the memory of a changing zone, the fits' objective and ties were not defined.
**It also ran ADR-0102's times-only simulator with a base whose `alpha` is 0.3 too high: the false gain was 0.005 (R44) and 0.008 (R78) nats an event**, against 0.0000 and 0.0002 with the right one. So the author knew, before the marks were set, that a wrong `alpha` can do this. No catalogue with places had been drawn.

# Can the predictability budget be measured? Plan, seeds and marks, on SYNTHETIC catalogues

Committed before any code for it. No budget had been calculated when this was written: only processor times of the existing engine were
looked at. No mark moves after a result; a failed mark is reported as failed. It serves `docs/ROADMAP.md` T3, deliverable 3, and proposed ADR-0105.

## What is measured

A law has conditional intensity `λ(t, x, m | past) = Λ(t) · f(x | t) · p(m | t, x)`. The reference is the **homogeneous Poisson process of the
same mean rate** `Λ̄` on area `|A|`, with one magnitude law `p̄` (the long-run share of each magnitude).

| | Definition |
|---|---|
| Rate | `R = E[ Σ ln(λ / λ_ref) ] / days`, nats a day (the compensators cancel in the mean) |
| Per event | `G = R / Λ̄`, nats an event |
| Time, then space, then magnitude | `E ln(Λ/Λ̄)`, `E ln(f · \|A\|)`, `E ln(p/p̄)`, each a mean over events. The order is part of the definition |

The catalogue before the window is known from a declared start, so a supercritical law has a budget too, for a finite window.
**What it is not:** a budget calculated under ETAS is the predictability of ETAS. It bounds nothing about physics that ETAS leaves out.

## Laws

Magnitudes are Gutenberg-Richter in bins of 0.1 over 5 units above the reference. Time in days, distance in km.

| Law | n | α | β | log10 c | ω | log10 τ | log10 d | γ | ρ | log10 μ |
|---|---|---|---|---|---|---|---|---|---|---|
| **N**, like the published Nepal fit | 0.689 | 1.310 | 2.355 | −2.490 | −0.003 | 3.573 | 2.178 | 0.724 | 1.585 | −7.143 |
| **C**, like California's | 0.953 | 0.8575 | 2.137 | −2.808 | −0.048 | 3.732 | −0.453 | 1.504 | 0.642 | −6.460 |
| **T**, like Türkiye's, times only | 1.044 | 1.642 | 2.090 | −2.352 | −0.069 | 3.744 | | | | |
| **M**, times and magnitudes: every event equally productive; β is 2.6 if no event came in the day before, else 2.0 | 0.70 | 0 | | −2.490 | −0.003 | 3.573 | | | | |

Every process starts empty, runs 15 years (5,479 days), and is then watched for 30 (10,957 days).

## Part A: two routes to the true budget

**Route 1, by simulation.** Independent catalogues drawn by a generator written for this, whole plane or a large torus; the score at the true parameters,
summed directly over pairs. The mean over catalogues with its standard error. **Route 2, without simulation.** The Laplace transform of the rate solves a non-linear
integral equation over one cluster, and `E[λ ln λ] = ∫ (E[λ] e^{−s} − E[λ e^{−sλ}]) ds/s`. No random numbers. The two share the kernel definitions and nothing else.

| Mark | Threshold |
|---|---|
| A1 time, laws N, C, T, M at a total background of 0.0114 (N), 0.0043 (C), 0.005 (T), 0.03 (M) a day | routes within 3 standard errors, and the standard error at most 3 % of the value |
| A2 time and space together, laws N and C | the same |
| A3 magnitude part of law M | the same |
| A4 Route 2 with every mesh halved, all of the above | moves by at most 0.5 % |
| A5 no clustering (n = 0) | Route 2 gives 0 within 1e-6 |

If A1 or A2 fails for a law, Part B does not use that law.

## Part B: the budget estimated by fitting

Catalogues in a square of side `L` degrees at the equator, drawn by the recorded-event engine's own generator, fitted with ADR-0097's box and climb. `L` is set so that the
expected number of targets, by Route 2's mean rate, is the nominal size. **A catalogue counts only if it has between half and twice that number**; how many are thrown away is reported.
Fits start at the true parameters, which is a shortcut (it favours the estimate). It is checked with start `g` on the first 8 catalogues of sizes 300 and 1,000.

**The truth** for a cell is Route 2 with the branching ratio times the mean share of a kernel that lies inside the square.

**Two estimates.** *Realised*: the fitted model's score minus that of the Poisson process with the catalogue's own rate, over the number of targets. *Own synthetics*: the mean of the same number over 19 catalogues drawn from the fitted model, scored without fitting again.

| Cell | Laws | Catalogues |
|---|---|---|
| 300, fitted | N, C | 40 each |
| 1,000, fitted | N, C | 40 each |
| 3,000, fitted | N, C | 15 each |
| 10,000, at the true parameters / fitted | N, C / C | 12 each / 2 |
| 30,000, at the true parameters | C | 6 |

At true parameters the spread leaves out what fitting adds. It is used for a mark only if at 300 to 3,000 fitting changes the spread by less than a tenth.

| Mark | Threshold |
|---|---|
| B0 truth | the mean at the true parameters over at least 100 catalogues of size 1,000, none thrown away, within 3 standard errors or 3 % of Route 2 |
| **B1 useful** at a size | median within 10 % of the truth, and 5th to 95th percentile within ± 25 %, for both laws and at least one estimate. Two sizes in a row must pass, or the largest |
| **B2 the roadmap's own failure** | at 300 or 1,000 (Nepal and Türkiye have 772 and 405 events) or at 10,000 (California has 55,828): the 97.5th percentile is 10 times the 2.5th or more |
| B3 parametrisation | on 20 catalogues of 1,000 (law C), holding γ at 0 moves the realised total by at most 10 % in at least 18 |
| B4 catalogue version | on the same 20, magnitudes redrawn with an error of 0.1 and 3 % of rows lost: at most 10 % in at least 18 |

## Part C: is anything beyond the fitted model visible?

**World H, a richer law.** Law C, but each event carries a sign the richer forecaster sees and ETAS does not: its aftershocks are 1.6 or 0.4 times as many, half and half.
The true gap `Δ` is the richer law's score at the truth minus ETAS's at its own best fit.
**World I, missing early events.** Law C seen through `Mc = M − 4.5 − 0.75 log10 t` (reference 2.7) and drawn from ETAS-I's own form, so E1 is exactly right. **World J** has the same curve, but everything is recorded and E0 is right.

**The over-performance diagnostic** (Zhuang and Sornette give a direction and no test; this test is ours): the realised gain is ranked among the 19 own synthetics. *Flagged* if it is above all 19: 5 % by chance.

| Mark | Threshold |
|---|---|
| C1 false flags | right model, N and C, 300 and 1,000, 160 catalogues: at most 10 % flagged |
| C2 the diagnostic works at all | law C, 20 catalogues of 1,000, scored with half the branching ratio and the same mean rate: at least 80 % flagged |
| C3 it finds a richer law | world H, 40 catalogues of 1,000 or 12 of 3,000: at least 80 % flagged |
| **C4 the remaining gap can be measured** | world H: the standard deviation over catalogues of (realised minus own synthetics) is at most `Δ/2` at 1,000 or 3,000 |
| C5 ETAS against ETAS-I | both fitted: the better one scores higher in at least 95 % of catalogues, in world I (20 of 1,000, 8 of 3,000) and in world J (20 of 1,000) |

Reported without a mark: the diagnostic of E0 in world I; low ranks; how often the fitted branching ratio reaches 1; time and space parts under every heading.

## The verdict, fixed now

| If | Then the published answer is |
|---|---|
| B2 is met at any of its sizes for either law | **Not measurable at our data volumes: drop it**, as the roadmap says, and report paired gains alone |
| B2 is not met, but B1 passes at no size up to 10,000 | The same: **drop it** |
| B1 passes, C4 or C3 fails | **ETAS's own budget can be measured from that size on. What is left beyond ETAS cannot.** It may be reported as a description, never as the denominator the roadmap wants |
| B1, C3 and C4 pass | Keep it, from that size on |

B3, B4, C1 and C5 qualify the answer and cannot rescue it.

## Runs

Seed `[20270501, part, law or world, size, index]`. One process, one thread, `nice -n 10`, batches of one catalogue kept in a file each, bound to a hash of the code. A ceiling of **4 processor hours** over Parts A to C.
Order: A, B0, 300, 1,000, C1, C2, world H at 1,000, worlds I and J at 1,000, B3 and B4, 3,000 (B, H, I), true-parameter sizes, 10,000 fitted. What the ceiling cuts off is reported as not run, and a mark that needs it as **not decided**, which counts as not passed.
A fitted model whose expected number of rows, by the mean-rate equation, is over 5 times the catalogue's gets no synthetics; the catalogue counts as *no diagnostic*, and as not flagged. A failed fit counts as an estimate outside the range.
Trials for bugs and timing use index 900 and up, which no mark uses.
**What no result here can show:** anything about real earthquakes; a background that varies in place, which real regions have; any error in ADR-0082's suspended intervals. Percentiles over catalogues of a known law are not a confidence interval for one catalogue.

## Added before any judged run

An independent derivation, made by an agent that saw neither this plan's code nor its formulas, arrived at the same transform for Route 2 and pointed out two things. Nothing had been estimated yet: Route 2 had run only
on trial parameters and on that agent's own (five values, all within 0.1 % of its results).

- **A third estimate, *calculated*:** Route 2 at the fitted parameters, with the square's kept share. It joins the other two in B1, B2, B3 and B4. C1 to C4 are unchanged. If it is the only one to pass B1, the text says so, since three estimates have three chances.
  It is taken as the estimate for B2 only together with the others: **B2 is met if every estimate that converged spreads over a factor of 10.** B3 and B4 are judged on *realised*, as first written; the others are reported.
- **The realised gain of a typical catalogue lies below the law's**, because the mean is made by rare great sequences. So the median and the mean of every estimate are both reported. B1 stays on the median.
- `Δ` uses ETAS as fitted to the same catalogue, whose score is flattered by about `k/2` nats. The gap against ETAS at the parameters the events were drawn with is reported beside it.
- In world I the diagnostic of E0 draws its synthetics as world J: everything recorded, the same curve.

## Changed after a reader compared the code with this plan, before any result was read

The first run was stopped after 316 processor seconds of Part A and its units are thrown away unread; they count against the ceiling. No threshold moves.

- **Route 2 failed for fitted branching ratios well above 1**: its mean rate came out negative and the guard on runaway synthetics let that through. Route 2 now refuses such a fit, and the estimate counts as missing. The guard uses the expected rows of the whole 45 years.
- Missing estimates are put outside B1's range on both sides in turn. More than one in ten missing fails C4. B2 is also looked at for law N at 10,000. If Part A fails for N or C, or B2 is not decided at every size, there is **no verdict**.
- Own synthetics are now drawn at 3,000 and 10,000 too, as the first table said. For B3 and B4 they are not made: the text says so.
- B4: a row whose new magnitude falls below the smallest bin stays in it. Otherwise 10 % of rows would be lost and not 3 %.
- Known and left: the kept share is one mean number for a whole square, so the squares of law C hold more targets than declared (12 % at size 300, 7 % at 1,000 in the reader's draws) and their truth is about 0.8 % off at 300. Part A's torus counts the nearest image only (under 0.5 %).
- B2 needs all three estimates to spread, so it is hard to meet; the spread of each is reported beside it.
- Catalogues in Part A, not stated above: 600 (A1: N, T), 400 (A1: C, M), 80 (A2: N), 60 (A2: C).

## Repair, declared after the first judged run was read

**The first run's answer stands in the record: "no verdict".** A2 failed for law C (Route 2 4.486, simulation 4.431 ± 0.014, 4.0 standard errors) and A4 failed (halving the mesh moved law C by 0.77 %, limit 0.5 %). A1 failed for law T, whose two routes agree within one standard error, because that error was 3.5 % and the limit is 3 %. Evidence: `docs/evidence/predictability_budget.json`, commit of the run `3700bc4`.

**Cause**, found by refining one step at a time with no simulation: the step in distance alone. Law C gives 4.4856, 4.4511, 4.4483 at steps 0.2, 0.1, 0.05; law N 2.9025, 2.8878, 2.8868. The steps in age and in the transform move nothing in the fourth decimal.

**The repair:** the step in distance becomes 0.1. No mark, threshold, law, fit or verdict rule changes. This is a second look, so it uses new simulations wherever a simulation is compared with Route 2, with indices from 1,000 on, never drawn before:

| What | Fresh |
|---|---|
| A2 | 300 catalogues of law C, 200 of law N |
| A1 for law T | 1,800 catalogues, so that the error can meet its limit |
| B0 | 400 catalogues each of N and C at size 1,000, and as a description at 300 (400 each) and 3,000 (100 each) |
| A4 | the new steps against all of them halved |

The fits, own synthetics and Part C never used Route 2 and are kept as they are. The *calculated* estimate is made again from each fit's stored parameters (N and C), and the truth of each square with the new step.

**Known before the repair is run:** A4 will pass for the distance step. Of the first run's results I have seen all. **B0 will probably fail for law C**: the first run's catalogues gave 4.595 ± 0.018, which is 3.3 % above the repaired truth. The cause would be the one mean kept share of a square (above), not the mesh. B0 has no line in the verdict table, so a second rule is added that can only make the answer stricter: **B1 must hold against Route 2's truth for the square and also against the mean of the fresh catalogues at true parameters**, at 300, 1,000 and 3,000.

Ceiling: what is left of the 4 hours, 5,000 processor seconds. If A2 fails again, the answer is "no verdict" and there is no third look.

## Notes after review (nothing above is changed)

- Three agents who did not write this read it after the repaired run. **"Realised less own synthetics" (C4) is not an estimate of the gap `Δ`.** C4 stands as declared, and as failed; its design was wrong. `docs/PREDICTABILITY_BUDGET.md` § 4 has the numbers.
- The error 0.014 quoted above for the first run of law C is 0.013.

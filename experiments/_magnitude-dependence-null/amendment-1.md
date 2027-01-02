# Amendment 1: faults in the plan found while building, corrected before any judged catalogue

2027-01-01. Written after the study's program, the slow reference and the judge were written and run on **development catalogues only** (indices from 900 on), and before any judged catalogue was drawn. [plan.md](plan.md) § 7 said its first amendment would fix three numbers "and nothing else". That was too narrow: building showed faults in the plan itself. They are corrected here, openly, and the three numbers move to [amendment 2](amendment-2.md), which follows the corrected code. A reader who holds that a plan may not be corrected at all should read every result of this study as coming from a plan fixed on this date, not earlier. Git holds the order. SYNTHETIC throughout.

Nothing here was chosen by looking at a gain of one law over another on any catalogue. What was looked at: whether draws end, counts of events, the share of targets in the first hour after larger events, and whether two programs agree.

## 1. Family R could not be drawn as planned, and missed its own target

**Found.** (a) With a productivity exponent of 1.5 to 1.8 and magnitudes up to 7.5, worlds with the law planted, and worlds with patches, can trigger more than one event for each event: of 24 development draws at 1.8, 20 of PR74b and 3 of R5 passed 200,000 events and were given up. Under the planted law offspring below a large mother follow an exponent of 2.09 less the contrast, which is under the productivity exponent. (b) The share of scored targets in the first hour after an event of 4 or more, which family R exists to match to the published 5.7 %, had medians of 1.3 to 1.8 % in R2a. Most of the first-hour events of such a world come from the few largest earthquakes, so the mean is near the target and the median far below it.

**Corrected.** Family R is redefined. Nothing in family A changes.

- **Magnitudes in family R stop at 6.5**, not 7.5 (`m_top` of formats.md § 2, for every event of processes R0, R5, R39, R74, and in the planted law's cut-off). One sequence can then not hold a third of a catalogue, and the first-hour share is spread over more events.
- **`α_R` is one of 1.6, 1.7, 1.8, 1.9, 2.0**, chosen by the plan's rule (amendment 2).
- **`K_R` holds the branching ratio of the plain process at 0.49 with the cut-off counted**: `K_R = 0.49 (2.2 − α_R) / 2.2 × (1 − exp(−2.2 L)) / (1 − exp(−(2.2 − α_R) L))`, `L = 6.5 − 1.495`. This replaces `0.4895 (2.2 − α_R) / 2.2`.
- **Planted worlds of family R** (processes R39, R74) take the `K` at which the mean number of offspring, followed through the generations, grows by 0.49 a generation: `K = 0.49 / λ`, `λ` the largest eigenvalue of the matrix `A[i, j] = exp(α_R (m_i − 1.5)) × P(an offspring of a mother of magnitude m_i falls in bin j)`, bins of 0.005 from 1.495 to 6.5, `m_i` the bin centres, probabilities from the planted law cut off at 6.5. Printed in amendment 2.
- **Patches in R5** have exponents `2.2 exp(0.1 Z)` with `Z` limited to ±1.5 (a draw outside is set to the limit). A4 is unchanged.
- **A draw that passes 200,000 triggering events, or an analysis that passes 300 million candidate pairs or 20 million pairs in the occurrence search, is given up** and stored as failed. These limits were the program's own and are adopted. **A world in which more than 2 % of the judged catalogues failed has no words**: what is left would be a selection of the calmer ones. The number failed is printed for every world.

The rule of plan § 9 stands as written: a sentence about missing aftershocks is allowed only for worlds whose share of targets removed by C2 is within a factor 2 of 5.7 %, **by the median over catalogues**. If the new family still misses it, the sentence is "not tested at a realistic exposure".

## 2. One expected value in mark K2 was wrong

**Found.** K2 expects the kept events of A3 to number 1.0245 times those of A1. That counts the error and forgets that A3, in bins of 0.1, keeps from 1.45 where A1 keeps from 1.495. **Corrected:** the expected ratio is `1.0245 × exp(2.2 × 0.045)` = 1.1311. (Measured on development catalogues: 1.1325.)

## 3. One sentence of formats.md § 3 could be read two ways

**Found.** "Reported excess `= f (u − 1.495)` above 1.495": the study's program stretched events below 1.495 (fillers) too, the reference did not, and mark K1 failed on that one stored integer, in a world that uses no fillers. No gain, weight or kept flag differed. **Settled:** the factor applies to events of true magnitude above 1.495 only. The study's program is changed.

## 4. The check cases did not exercise the rate caps

**Found.** No check case loses a target to C3a or C3b, so K1 passed the caps without testing them. **Corrected:** on the shortened clock the three bursts of A7 start at uniform times in `[320, 520)`, `[560, 660)` and `[680, 780)`, so the A7 case holds bursts in its training and its scored days. K1 is run again on the rebuilt file. On the full clock nothing changes.

## 5. Where a cap does nothing, it is not compared

**Found.** In a development catalogue of A1 no local rate reached 100 a day: the cap removed no target, and "the gain after the cap" would be the uncut gain under another name. **Added to plan § 5 and § 9:** the share of targets each cap removes is printed for every world. Where the median share removed by a cap is under 0.5 % of a world's scored targets, 7.55 or 8.25 gets **no word** in that world; the table says "cap idle here".

## 6. How many catalogues

The program takes about one processor second for a catalogue and world, a tenth of what the plan feared. Plan § 7 fixed 96 catalogues and allowed only cuts. **Changed:** amendment 2 sets one number of catalogues for all worlds, the largest multiple of 32 up to 256 whose timed cost on development indices is under 2.5 processor hours. More catalogues narrow every limit; the plan's words are defined for any number. The stopping rule is unchanged: the list is fixed before the first judged catalogue and runs once.

## 7. Readings the judge needed, fixed now

- "Within a factor 2" of an exposure: by the median over catalogues.
- "Any published figure": the five totals under their cuts and the forward 8.82, in each null world.
- "The cut aimed at the fault": C1 for A2, R2a, R2b and R5; none for A3, A4, A6, A7.
- The standard error of a median (K4): `sqrt(π/2)` times the standard error of the mean.
- "The published result" for the forward window: the gain and a contrast of at least 0.389; the losses when the corner is moved are tabled beside 5.14 and 8.89 and do not enter the word.
- Where the plan has no sentence (only the forward figure reached, or one cap and not the other), the judge says so with the numbers.
- Tolerances formats.md § 7 did not print, for K1: local exponents 10⁻⁹; at the study's parameters, sums of `d_j`, the printed error, shift losses and class gains 10⁻⁶; the shortened-clock log-likelihood 10⁻⁶ relative; a move of 1 % in an occurrence constant may raise the log-likelihood by at most 0.02.
- A magnitude law's training likelihood can have two maxima (seen by the reference's writer on a catalogue of 127 targets). formats.md says both "maximises" and "start at 0". The study's program starts at 0; the reference searches from several starts. On the real check cases the start at 0 was never more than 10⁻⁴ nats short. In the judged run this is not checked fit by fit, and is a stated limit.
- The stamp of a result file also covers `rupture/domain/completeness.py`, whose curve the detection and C1 use.

## 8. Evidence files

The compact table of one row for each catalogue and world goes to `docs/evidence/magnitude_dependence_null_catalogues.json.gz`, with only the columns the tables need; the tables, marks and sentences to `docs/evidence/magnitude_dependence_null.json`. Mark K5 recounts the tables from the result files.

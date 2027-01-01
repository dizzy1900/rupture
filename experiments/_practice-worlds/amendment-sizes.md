# The one amendment

Committed 2027-01-01, before any judged seed (purpose 3) was drawn. The plan allows one; `plan.md` is not edited.

**What was seen before this was written.** 50 debugging catalogues a cell, used for timing, for scatter and to check the code. Their averages were read too, and they already point to an outcome. No rule, size, threshold or setting below was chosen because of them. Change 1 was made before they were drawn.

**Sizes: all as planned.** One index over all 28 cells takes about 27 processor seconds, so 200 take about 1.5 hours. Nothing is left out. The ceiling of 4 hours includes what came before (debugging 21 minutes, marks, reference fits and tuning together under 15), so the judged run stops at 3.25 hours.

**Setting of `learned`:** 16 hidden units, no weight decay. It was the best of the four on the 40 tuning catalogues, by 0.0002 nats; the four lie within 0.0012.

## What changed

1. **`etas-best` is now one ETAS for each world and each size**, fitted to the 500 test events of 100 other catalogues (purpose 4). The plan had one a world, fitted to 200,000 events. A catalogue here begins empty, and that fit expected 13 % too few events in *clock* in days 1,000 to 3,000; on two practice catalogues fitted `etas` scored above it. The new reference is stronger, so "recovered" is harder to reach. C2 uses the one for 1,000 training events.
2. **"Clearly" is wrong more often than the plan says.** With true mean 0 and the long lower tails seen here (skewness −3 to −4), a reviewer's simulation gave 0.2 % a test for the two tests together, and 0.6 % at skewness −9, not 0.1 %. Of 56 verdicts 0.1 to 0.3 may be wrong by chance, not 0.06. The rule stays. The skewness is printed beside each result.
3. **The share of the gain reached** is taken over `etas-best`, in *clock* and *hidden* only: over fitted `etas` it paid a model for the baseline's fitting error. In *hidden* it is a share of what the filter gets. The number of test events one catalogue needs is given against both references.
4. **M5 goes through the program itself.** As first written it could not fail. It now fails, for every entrant that is fitted, when the program is changed to train on the test events.
5. **M1 failed once, in *nothing*, by its count of direct aftershocks:** 0.6953 ± 0.0015 an event against 0.7. The fault was in the check, which averaged one ratio a catalogue; that favours small catalogues and comes out low. It now divides totals, and is judged on 200 catalogues a world not used before (indexes 200 to 399). All four worlds pass. On the first catalogues the corrected figure is 0.6964 ± 0.0015, within 3 errors; 1,500 larger draws with 55 million events give 0.70014 ± 0.00022.
6. The command always finishes two catalogues a world, and reads its clock before each later one. It takes only the sizes of § 6. The plan said that the public functions take a world and an index, never rows. **The command has no option for data**, but the Python functions behind it can be handed rows by somebody who sets out to do so.
7. The entrants are in `src/rupture/pipelines/practice_entrants.py`. The judged seeds need the option `--judging`.

## The marks

All pass: M1 as corrected, M2 to M5, and both ceilings that are judged ([`marks.json`](marks.json), [second route](../../docs/evidence/practice_worlds_ceiling.json)). Nats an event, ± one standard error.

| | Route 1 | Route 2 | Apart, in errors |
|---|---|---|---|
| C1 *nothing*, truth over a constant rate | 0.787 ± 0.009 | 0.7790 | 0.9 |
| C2 *clock*, truth over `etas-best` | 0.0322 ± 0.0004 | 0.0327 | 1.3 |
| C3 *hidden*, filter over the same law with every factor 1, 250 / 1,000 training events | 0.0235 ± 0.0013 / 0.0222 ± 0.0010 | 0.0215 ± 0.0008 / 0.0217 ± 0.0007; the sampler over all factors adds less than 0.0003 | 1.3 / 0.4 |
| C4 ADR-0105's world with a map | | told every factor 0.098 ± 0.002; **from the catalogue 0.0085 ± 0.0006, about a tenth** | |

## Power

Largest scatter between catalogues of the two differences a verdict needs, and the mean gain that 200 catalogues show "clearly" in 80 % of runs (0.28 × scatter). Nats an event. Smaller gains would be missed.

| World | Entrant | 125 | 250 | 500 | 1,000 | 2,000 | 4,000 | 8,000 |
|---|---|---|---|---|---|---|---|---|
| *nothing* | `learned` | 0.030 → 0.0086 | 0.016 → 0.0046 | 0.018 → 0.0050 | 0.004 → 0.0012 | 0.004 → 0.0011 | 0.004 → 0.0011 | 0.003 → 0.0009 |
| *nothing* | `adaptive` | 0.024 → 0.0066 | 0.012 → 0.0033 | 0.016 → 0.0044 | 0.004 → 0.0012 | 0.003 → 0.0008 | 0.002 → 0.0006 | 0.001 → 0.0004 |
| *clock* | `learned` | 0.038 → 0.0108 | 0.018 → 0.0051 | 0.016 → 0.0045 | 0.016 → 0.0044 | 0.010 → 0.0029 | 0.014 → 0.0038 | 0.012 → 0.0033 |
| *clock* | `adaptive` | 0.041 → 0.0116 | 0.013 → 0.0037 | 0.008 → 0.0023 | 0.005 → 0.0013 | 0.003 → 0.0009 | 0.003 → 0.0008 | 0.002 → 0.0007 |
| *hidden* | `learned` | 0.054 → 0.0151 | 0.035 → 0.0098 | 0.019 → 0.0053 | 0.015 → 0.0041 | 0.016 → 0.0044 | 0.004 → 0.0012 | 0.006 → 0.0017 |
| *hidden* | `adaptive` | 0.035 → 0.0099 | 0.021 → 0.0059 | 0.016 → 0.0045 | 0.013 → 0.0037 | 0.025 → 0.0071 | 0.007 → 0.0020 | 0.009 → 0.0024 |
| *missing* | `learned` | 0.036 → 0.0101 | 0.013 → 0.0037 | 0.010 → 0.0027 | 0.010 → 0.0027 | 0.014 → 0.0038 | 0.005 → 0.0013 | 0.008 → 0.0022 |
| *missing* | `adaptive` | 0.049 → 0.0139 | 0.014 → 0.0040 | 0.008 → 0.0023 | 0.010 → 0.0027 | 0.011 → 0.0030 | 0.005 → 0.0013 | 0.006 → 0.0016 |

## Before this was committed

An agent that had not written the code attacked it and made 12 findings. Changes 2, 3, 4 and 6 are four of them; the others are mended in the code. It compared `learned` with the repository's own fitting routine (same number of epochs, same kernel within 10⁻⁵), and looked for a stronger ETAS than `etas-best` in *clock*: freeing its limits gained 0.00004 at most.

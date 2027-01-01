# ADR-0110: The waveform index cannot be repeated from what is published; a later test first repeats the authors' values and is judged against a plain count

- **Status:** proposed
- **Date:** 2027-01-01 (UTC)
- **Related:** [ADR-0104](0104-programme-order-by-power.md) (the order of the programme; its experiment 2, step A, is the reading done here); [ADR-0083](0083-batched-etas-simulator.md) (the simulator used); [ADR-0082](0082-inference-under-clustering.md) (intervals suspended); [ADR-0108](0108-eepas-null.md) (the same kind of null, for EEPAS)
- **Results:** [WAVEFORM_INDEX](../WAVEFORM_INDEX.md), whose first page is for the owner
- **Plan and evidence:** [plan](../../experiments/_waveform-null/plan.md), committed before the code and attacked before the code; [the two blind recipes and their comparison](../../experiments/_waveform-null/reading/comparison.md); [evidence](../evidence/waveform_null.json)
- **What has run:** a reading of one paper's main text, its earlier papers and its public code by two agents apart; and 580,000 SYNTHETIC sequences. One mark of seven failed, so the SYNTHETIC part has **no verdict**. The supplement was not opened, no earthquake row or list was read, no index value of a named earthquake is written down, and nothing was registered

## Context

Lippiello, Petrillo, Godano & Dal Zilio (2025, GRL, doi 10.1029/2025GL115466) [`single-study`] report an index Q, from the first 45 minutes of ground motion after an earthquake of magnitude 6 or more, at or above 0.18 for 10 of 11 that were followed by a larger one and for 4 of 57 others. ADR-0104 put a reading of it next, and asked that the work stop and say so if a second person could not repeat the index.

## Finding

1. **A second person cannot repeat the index from what is published outside the supplement.** Two readers, apart, arrived at the same working formula and both called it a guess. Missing: the constant of the formula, how the plateau and the background are read, the band and the smoothing, the station, the quality rules and the rules of the hand count. Their guesses move Q by a factor of 10 to 100 for one earthquake. One paper the formula rests on (2016) is not open.
2. **The paper disagrees with itself in places.** Its curve of hits against false alarms fits about 66 other earthquakes and reaches 10 of 11 near a false-alarm share of 0.12; the headline says 57 and 0.07. Both readers measured this separately. The threshold is given with the result on the same earthquakes; the peaks were counted by hand with nothing said about blinding.
3. **One later paper by other authors says it computes Q** (doi 10.1016/j.eqrea.2026.100457). It has not been read. "No replication found" in our earlier pages is no longer safe.
4. **SYNTHETIC, description only** (mark K7 failed on 2 of 24 comparisons, so the fixed words are withheld):
   - With every sequence equally productive, a plain count of early aftershocks reached the published split at most 2.2 × 10^−6 of the time (upper 95 % limit 6 × 10^−6), over four worlds with published values.
   - With a scatter between sequences of 0.71 in the logarithm of productivity, the largest published figure, the counts `n3` and `nrec` reached it 0.020 to 0.039 of the time; at 0.35, 8 × 10^−5 to 5 × 10^−4. The chance passes 0.001 at a scatter of 0.43 to 0.47 and 0.01 at 0.61 to 0.62.
   - Six stand-ins with the printed form of Q reached it at most 0.002 of the time, in one world at a scatter of 0.71, and below 10^−4 in every setting but two.
   - Selection alone can do as much: others drawn from the quietest world against foreshock cases from all four gave a count 0.021 without scatter and 0.29 at 0.71; others all of magnitude 6.5 or more gave 0.32 to 0.37 in one world without scatter.
   - A test on 8 new cases and 80 comparisons would show a hit share of 10 in 11 to be above what a count reaches through clustering with a power of 0.98 without scatter, 0.65 at 0.35, 0.44 at 0.5 and 0.03 at 0.71.

## Decision proposed

1. **Nothing in Rupture is called Q, and nothing is scored as Q, until the authors' own values have been repeated** from the supplement's recipe, on their own earthquakes, by someone who afterwards chooses no rule for that index. Until then an index of ours is a named stand-in. This is step 0 of the drafted test.
2. **A later test is judged against a plain count of early aftershocks from the same records**, matched on size and on distance to the station, and not against chance alone. In our invented worlds a count alone caught 31 to 37 % of foreshock cases at a scatter of 0.35 and 59 to 65 % at 0.71, at a false-alarm share of 7 in 64.
3. **The review's marks for the count stay** (8 or more usable cases: offer a locked test; 3 to 7: publish the count; fewer than 3: close the line). The sentence after them changes: 8 cases are enough to refute the published size and not enough to establish it against a plain count, unless sequences differ little.
4. **Peaks are counted by a program, or by two people who do not know what followed.** The threshold 0.18 is used only with the authors' exact recipe.
5. **The two drafts stay drafts** ([count rule](../../experiments/_drafts/waveform-index-count-rule.md), [locked test](../../experiments/_drafts/waveform-index-locked-test.md)). Nothing is registered, listed or counted without the owner's yes.
6. **The code stays** as a description tool. No command calls it.

## Consequences

- The programme review, the research landscape, the roadmap, the ledger and the handover get dated notes: step A is done and stops at the supplement; one later paper applies the index and is unread; the order of authors is corrected.
- The owner is asked two things beyond decision 19: whether the later paper may be read and by whom, and whether to accept this ADR.
- The failed mark is not repaired. A repeat on new seeds with a mark that allows for 24 comparisons and for chances too small to estimate would take under 10 processor minutes. It is not advised: the description would not change, and a verdict on stand-ins would still say nothing about Q.

## Not covered

Whether Q works. What Q would be in any of these worlds: the stand-ins share its printed form only. How much real sequences differ in productivity in their first 45 minutes, on which the answer turns; 0.71 is one published figure and includes fitting noise. First earthquakes inside an active sequence. The real selection of the 68 earthquakes. The paired comparison of an index with a count from the same records, which cannot be simulated while the index cannot be computed. No seismologist has read this.

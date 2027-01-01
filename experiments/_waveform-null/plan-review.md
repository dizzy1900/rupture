# The plan under attack, before any code

2027-01-01. Two agents that had not written the plan read its first version (commit `4930352`) with the instruction to break it: one on design and feasibility (D), one on the statistics (S). Both could read the repository and run a few seconds of arithmetic; neither opened the supplement or any earthquake list. Their 24 findings and what was done are below. The plan was then rewritten, still before any code.

**The finding that changed the study (S1).** The statistics reviewer worked world PG out from its formulas. With no difference in productivity between sequences, an early count is independent of what follows and the published split is reached about 7 times in a thousand million. With the one published figure for that difference (0.71) a plain count reaches it about 2.5 times in a hundred, and about 6 in a hundred against 64 others.
So the first plan's verdict was settled before any run, by a number the plan itself called an upper end. The study now reports the answer as a function of that number.

| | Severity | Finding | What was done |
|---|---|---|---|
| D1 | blocks | Two readings of the delay law differ by 29 % in world GB (pure power law, or cut at 10^9 days) | The pure law is stated, with the simulator's constants written out |
| D2 | blocks | "The first 6,000 others in order of drawing" would all have the smallest magnitude if cases are simulated one magnitude at a time | Magnitude and scatter are drawn for each case; the others are chosen by a seeded draw |
| D3 | blocks | The seed had no index for the problem, so problems would have shared random numbers | One integer and one catalogue number for each batch |
| D4, S2 | serious | With the same station noise for every case the main index is mostly a measure of the first earthquake's magnitude, and only the smallest could be flagged | The main index now has the same noise floor relative to the first earthquake for every case. The other is kept as a variant, and `−M1` is reported beside the indices |
| D5 | serious | Two of the five "additions" added nothing: the threshold chosen on the same events is already in `P_split`, and the "missing events" pair were indices already in the list | Both are now shown as decompositions. A real arm E was added: the index from the events a catalogue would hold |
| D6, S6 | serious | Missing routes: a larger earthquake inside the window kept; two cases from one sequence; a first earthquake that is itself an aftershock | Arm K keeps the early followers. `P_split` is also given for 10 and 9 independent cases. The third is not built, and the plan says "not found" does not cover it |
| D7, S1 | blocks | Scatter worlds could never support "clustering gives it", and one assumed value decided the verdict | Scatter is the main axis: 0, 0.35, 0.5 and 0.71, with the value at which the counts cross each level |
| D8 | serious | The envelope as written would take about 10 processor hours | Arrival times are rounded up to whole seconds for the envelope, after which only the largest event of each second matters. The order of cuts was changed |
| D9 | serious | An error in most of the analysis would pass all five marks | K1 stores 20 foreshock cases, 20 others and up to 10 early followers for every cell; K2 also checks distances, the second generation and the drawn magnitudes and scatter; K6 has the second program recount every figure; K7 checks PG against a closed form |
| D10, S3 | serious | The eight-case rule had no answer where no number of hits suffices, mixed all indices, and took the false-alarm share as known | Power 0 where none suffices; given for each family and each scatter; a two-sample test beside the binomial one; 8, 11 and 20 cases |
| D11, S12 | minor | Conventions open to two readings: candidates, ties, the first seconds, time units, the threshold at a false-alarm share, the area under the curve, the cap in PG | Each is stated |
| D12 | minor | The Mizrahi row gives a foreshock share near 0.1 % and cannot enter a verdict | Dropped, and said |
| S4 | serious | Twenty slice medians cut the tail of the scatter that supplies half the foreshock cases | Scatter is drawn for each case |
| S5 | serious | "At least 10 of 11 and at most 4 of 57" is the narrowest event; an author free to choose would also have reported 11 and 7, 9 and 1, 8 and 0 | The wider event is reported by exact lower and upper ends, and "not found" needs its upper end under the limit |
| S7 | serious | With or without replacement was not said; with replacement is biased upward by 6 to 15 % | Without replacement, with the exact formula; K5 adds an exhaustive check and the label-free value |
| S8 | serious | Which worlds entered depended on the machine's speed, through the common factor | A fixed number of foreshock cases for each cell; the share's denominator is stated |
| S9 | serious | One verdict over nine indices would be set by a count and read as a statement about an index like Q | Two families, each with its own line; "reached" needs a published world |
| S10 | minor | Limits of a largest value were undefined; 400 resamples are loose | 2,000, and every limit is a percentile of the statistic itself |
| S11 | minor | The paragraph on the study's own power was wrong in its last clause | Rewritten with the reviewer's figures |

**Not taken up.**
- A noise floor drawn at random for each case (D4). It would need small events a further magnitude unit down, where the extrapolation is least defensible. Arm H moves the floor by half a unit instead.
- First earthquakes inside an active sequence (D6c). It needs another simulation design. It is the main gap of the study, and is named in the plan's § 7 and § 8.
- A choice of the "defensible" scatter (S1). We have no published figure for the real part of 0.71, so none is chosen.

**What the reviewers confirmed.** The published values and each derived `G0` are copied correctly. The simulator can express every world. The rule "at most 4 of the 57 at or above the second smallest of the 11" is exactly the event "some threshold flags at least 10 and at most 4", ties and zeros included (checked by full enumeration on a small example). Percentile limits covered adequately in a trial.

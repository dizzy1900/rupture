# The one amendment: fewer catalogues, and what else was cut (SYNTHETIC)

Written after the freeze (`fa00207`) and the rehearsal, **before any judged seed was drawn**. The program refuses judged seeds until this file is committed. Nobody has seen a mean, a sign or a share from any judged world.

**Why.** 3.77 of the 7 processor hours are spent: 1.3 on training, 0.3 on remaking a fifth of it, the rest on designs, plain models, attacks, marks and the rehearsal. The full list would take about 7 more. About 2.9 can be used, with 0.4 left for the reviewers.

**What is cut**

| Cut | In the plan's list? |
|---|---|
| 8,000 events: 50 catalogues instead of 100 | yes |
| 8,000 events: no `learned` and no (c) | yes |
| 125 to 2,000 events: 100 catalogues instead of 200 | yes, and that is its floor |
| **(c), the light fit, runs at 125 and 500 events only** | **no.** The plan's cuts still came to 3.5 hours. (c) was optional from the start, and costs more than any entrant but (a). 500 is where its setting was chosen |
| **The plain models held still (`etas-prior-still`, `form-prior-still`) do not run** | **no.** They take part in no verdict |
| **The rehearsal had 4 catalogues a cell (*hidden* 2 more for a first timing), not 20** | **no.** 20 would have cost 0.8 hours |

(a) stays at every size, 8,000 included: whether a network that can adapt finds *hidden* with much data is the first question. No rule, size, world or reference is changed. The run stops by itself after 3.0 hours and would then be reported as cut short, at the same number of catalogues in every cell.

**One more model to beat.** `reacting-prior` was added before the freeze ([design.md](design.md)), so "more than being told" now means clearly above **four** plain models, and not three.

**The code** that feeds and scores (hash B) is `fddac41c6a40b417232fff8efa2e003b330a4ad6c635173dcba6b1b1b587d0c7`. It differs from the freeze in one line: the rehearsal stopped with an error when an entrant was left out. The scores are made by the same lines as before. Hash A is unchanged. No answer failed in the rehearsal.

**What would be missed.** The smallest mean gain that would be called "clearly" in 80 % of runs, 0.40 of the scatter between catalogues (0.57 at 8,000). The scatter is from **4 catalogues a cell, so each figure may be wrong by a factor of two**; the judged run prints its own.

(b) less the best ETAS, nats an event:

| World | 125 | 250 | 500 | 1000 | 2000 | 8000 |
|---|---|---|---|---|---|---|
| *nothing* | 0.003 | 0.002 | 0.001 | 0.001 | 0.003 | 0.001 |
| *missing* | 0.004 | 0.001 | 0.001 | 0.004 | 0.001 | 0.002 |
| *clock* | 0.002 | 0.002 | 0.002 | 0.002 | 0.008 | 0.004 |
| *hidden* | 0.003 | 0.003 | 0.002 | 0.002 | 0.013 | 0.007 |
| *far* | 0.002 | 0.002 | 0.002 | 0.002 | 0.003 | 0.003 |
| *blind* | 0.003 | 0.009 | 0.003 | 0.002 | 0.003 | 0.005 |

(b) less `reacting-prior`, nats an event:

| World | 125 | 250 | 500 | 1000 | 2000 | 8000 |
|---|---|---|---|---|---|---|
| *nothing* | 0.001 | 0.001 | 0.000 | 0.000 | 0.001 | 0.001 |
| *missing* | 0.001 | 0.001 | 0.001 | 0.002 | 0.003 | 0.002 |
| *clock* | 0.002 | 0.004 | 0.002 | 0.001 | 0.003 | 0.001 |
| *hidden* | 0.001 | 0.003 | 0.001 | 0.001 | 0.004 | 0.003 |
| *far* | 0.001 | 0.002 | 0.000 | 0.001 | 0.002 | 0.003 |
| *blind* | 0.001 | 0.003 | 0.001 | 0.001 | 0.002 | 0.004 |

With half the catalogues, each of these is 1.4 times what the plan had. A gain over `reacting-prior` of the size seen on the training range (0.003 to 0.004) is at the edge of what some cells can show. "Not clearly more" is therefore not "no more".

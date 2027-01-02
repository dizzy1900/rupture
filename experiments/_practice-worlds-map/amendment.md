# The one amendment: what was cut and changed (SYNTHETIC)

Written after the code, its reviews, a rehearsal and the marks, **before any judged seed was drawn**. The program refuses judged seeds until this file is committed and names the code that runs: `97d3d5b7a936401fffe3ad26f2149639c478e58d075bb8a0df1d6fbdafb038db`.

## Cut, for time, in the plan's order

About 90 processor seconds go into one catalogue in every remaining cell. 2.25 hours allow about 90.

| Cut | In the plan's list? |
|---|---|
| The weaker strength of *stretched* | yes, first |
| `leaky` and `smoothed`. Whether a leak is refused now rests on mark M7 alone | yes, second |
| Size 500 | yes, third |
| **80 catalogues a cell instead of 100**, 800 in all | yes, its floor is 60. `learned+map` at 250 stays, though the plan would cut it first: it is the headline network, and 20 catalogues cost little power |

If the time runs out first, the run stops by itself and is judged at the same number of catalogues in every cell. Otherwise the program judges nothing until all 80 are made.

## Changed

1. **M1, the edge.** The plan tests the ranks of events in the two outer rows alone. That picks events by where they fell, so the true law fails too; it did, on 6 catalogues of *stretched*. Now: the share of events there less the share expected, within 3 errors, and ranks among the outer cells only.
2. ***Blurred*, two things the plan left open.** 0.2 background events a day are *recorded*; and a background cloud is widened by the error, then cut off at the edge and made whole.
3. **`recent`** makes 8 rounds, not 3, and starts twice: from fitted `etas`, and with most of its map on recent events. The better fit to the training events is kept. A reviewer found it stuck in 10 of 24 small catalogues of *moving*; its gain over `etas-best` there rose from 0.014 to 0.036. **`line` and `error`** search 3 times, not 2.
4. **Verdicts, made stricter or clearer:** a refused model is "refused" whatever else it is; harm on which the two tests disagree is "unclear"; the upper end of a gain is that of the two-sided 95 % interval; where neither is clearly ahead, two models show "no clear difference", not "level". The refusal uses the t test alone, which is harder on the model.
5. **Setting of the network**, from 5 tuning catalogues a world: 16 hidden units, weight decay 0.001. All four settings lay within 0.0005 of each other.
6. **The trap.** In *blurred* any model that merely fits better than `etas` is also above it: `etas-best` itself was, by 0.002 to 0.017 in two catalogues a cell. The rule stays; the page shows the same model's gain in *nothing* beside it.

## Marks

**All passed, at the first try; none was repeated.** 70 pieces, 200 catalogues a world for M1 and M2.

- **M1, M2:** the true law's mean integral lies between 0.9885 and 1.0116 in the five worlds, errors 0.0041 to 0.0046. Forgetting the edge gives 1.085 to 1.101, 17 errors or more away.
- **Three figures came close to the limit of 3 errors, and the limit was not moved:** the integral in *stretched* (0.9885, 2.7 errors), in *moving* (1.0116, 2.5) and the share of events in the outer rows in *blurred* (0.0051 too many, 2.98). New catalogues, from debugging seeds, took each back to where it belongs: *stretched* 0.9975 ± 0.0020 (1,000), then 1.0009 ± 0.0010 (4,000); *moving* 1.0008 ± 0.0014 (2,000); *blurred* −0.0002 ± 0.0009 (900). Also 2,000 each: *blurred* 0.9977, *steps* 1.0016, *nothing* 1.0010, all ± 0.0014. A fault of the size first seen in *stretched* would have shown at 11 errors. **So: chance, as far as this can tell.**
- **M3:** known answers met within 1.5 errors. Every wrong law tried, 22 to 26 a world, was clearly below the true one. Slots cost at most 0.0006.
- **M4:** a second program agrees within 3 × 10⁻⁸ an event on two catalogues a world. On 60 catalogues a world that it drew itself, days, waits, distances and our scores agree within 1.5 errors; *blurred* was left out there, because its author read the plan differently.
- **M5** 2 × 10⁻¹⁵, no look ahead. **M6** the cheap fit loses 0.0001 at most. **M7** a look-up is refused. **M9** 5 × 10⁻⁹.
- **M8, no bar:** in a larger square of which only the middle is shown, 74 % of events lie outside, and the true law that is not told of them loses **0.123 ± 0.010** nats an event. That is as much as the patterns are worth, and our worlds leave it out.

## What would be missed

The smallest mean gain over `etas-best` called "clearly" in 80 % of runs, 0.45 of the scatter between catalogues. The scatter is from **3 rehearsal catalogues a cell**, so a figure may be wrong by a factor of three. Nats an event:

| World | Events | `line` | `classes` | `recent` | `spot` | `error` | `learned+map` |
|---|---|---|---|---|---|---|---|
| *nothing* | 250 | 0.004 | 0.003 | 0.004 | 0.014 | 0.002 | 0.001 |
| *nothing* | 1,000 | 0.001 | 0.000 | 0.001 | 0.008 | 0.001 | 0.001 |
| *stretched* | 250 | 0.007 | 0.002 | 0.004 | 0.007 | 0.008 | 0.002 |
| *stretched* | 1,000 | 0.005 | 0.005 | 0.003 | 0.007 | 0.006 | 0.007 |
| *steps* | 250 | 0.006 | 0.005 | 0.005 | 0.020 | 0.005 | 0.014 |
| *steps* | 1,000 | 0.002 | 0.005 | 0.002 | 0.006 | 0.001 | 0.007 |
| *moving* | 250 | 0.006 | 0.001 | 0.003 | 0.015 | 0.006 | 0.004 |
| *moving* | 1,000 | 0.005 | 0.004 | 0.007 | 0.009 | 0.005 | 0.003 |
| *blurred* | 250 | 0.005 | 0.004 | 0.002 | 0.004 | 0.003 | 0.011 |
| *blurred* | 1,000 | 0.002 | 0.004 | 0.001 | 0.005 | 0.004 | 0.002 |

**The record.** The work paused three times for some minutes under 5 GB of free disk and stopped once under 4 GB, on 2027-01-02; each time it went on by the coordinating session's rule. No judged seed had been drawn. 1.4 of the 5 processor hours were used.

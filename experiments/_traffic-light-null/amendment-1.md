# Amendment 1: every window position, and what the text left open

2027-01-01, committed **before any judged batch was drawn**. The plan, [formats.md](formats.md) and [formats-k1.md](formats-k1.md) are not edited; where this page differs from them, this page holds. Nothing here was chosen after seeing a result: the only numbers seen are from batches 900 and above and from made-up magnitudes.

## 1. The study's program takes a window at every event position

formats.md § 2 let the study's program take full windows only every `N/10` events once a sample holds `3 N` or more, with mark K8 to show the shortcut was harmless. The author of the slow reference tried the shortcut on made-up magnitudes with b = 1 before any real comparison and found it is not:

- the `program` reference averages about 200 early short windows with the full ones; thinning only the full ones 25-fold shifts the mean by 0.04 to 0.07, and after rounding to 0.1 it lands on another tenth in 20 to 52 % of samples;
- the largest value of a series (`max`, `maxg`) comes out 0.02 to 0.03 lower, which would have understated how often the peak alone turns a row green.

So the shortcut is dropped. **Both programs take a full window at every position from 0 to `n − N`**, in the background and in the period. The `stepped_*` flags stay in the stored file and are all false. Mark K8 has nothing left to test and is reported as "not needed: no window is stepped"; no word is withheld on its account. K1's tolerance of 10^−6 applies to every ratio.

Cost: the timing on batch 900 with the shortcut was 0.26 processor hours for the whole programme. The timing is taken again after this change, before any judged batch, and the cuts of plan § 7 apply to it.

## 2. Readings the three programs' authors had to choose

Each was left open by the text. All three authors were asked to list them; where two chose differently the choice below holds.

1. **Several reasons for no value**: the first that applies in the order −1, −2, −3, −4; −9 before all.
2. **Linearity check and windows**: if every window fails, the code is −3; −4 is for `all` only. An own-box reference that loses all its windows is −1, with no fallback to the pool.
3. **Chain**: an event larger than `M2` within 100 days after `t2` at any distance. "Within 100 days" and "50 km" include the limit.
4. **The quiet-network curve `q`** keeps its width 0.2 in W2b and W5. Only W3 has the listing floor at 1.5.
5. **The careful cut** uses every skeleton event of 5.0 and more before the end of the blind time, kept by `φ` or not, the follower included for a B row. **The rule for the blind time** uses 4.5 and 0.75 in every world.
6. **K2's direct followers** are counted over all simulated cases, not the judged ones, which are selected for having a larger follower. **K3** draws from stream 6, key 900.
7. **Keys**: `rt|<S>|ratio|<time>` takes the index of the reading time (0, 1, 2), like the `<R>` strings. `cases|<kind>` takes 0 to 3. `usable` of a gap class is over the judged rows of that gap class.
8. **The evidence file** holds the figures a reader needs (the named settings, the table probabilities with their limits and words, the ranges, the sizes for a test) and stays under about 1.5 MB. The complete set of keys, over a million for each skeleton world, stays in the work directory and is compared there under K5; it is reproducible from the seeds.
9. **A rehearsal** of the whole chain (run, stored cases, reference, recount, judge) is made on batches 900 and above at small size, and marked as development in every file it writes, so that the judging code is committed before a judged batch is looked at. Its figures are reported nowhere.
10. **Stored F cases for K1** are in order of (batch, case), an added pool case last.

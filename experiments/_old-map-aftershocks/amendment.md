# Amendment to the plan, before any judged seed. SYNTHETIC

2027-01-02. The [plan](plan.md) is unchanged. This page was committed before a seed of purpose 3 or 4 was drawn. No mark, world, model or test was changed.

## 1. Repairs, each found by a check

| What | Why | Now |
|---|---|---|
| `B_i(r)` was held at 64 distances | K2 failed: 0.0032 against 0.002. The author of the second program found the same | 128 distances; the largest error in 200 parents is 0.0007 |
| The share of a stretched zone inside the square was held at 12 directions | The second program measured errors up to 0.011 between them. My own K2 had looked only at the 12 directions themselves and so missed it. It now draws any direction | 48 directions; the largest error in 200 parents at any direction is 0.0016 |
| The true law left parents that gave under 10⁻⁴ of the rate round, and used coarse circles | K4 failed in *lot*: 0.0093 in one event against 0.001 (0.0006 on average) | no parent is left round: exact circles of 2,880 directions for parents above 10⁻³ of the rate, a table on the 0.5 km grid for the rest. The largest difference is 0.0003 |
| The true law divided by zero where only a sliver of a circle is inside | found by a warning in K1 | such circles are looked at more finely |
| A first event at a default place ended its family's search | the second program read the plan the other way (the next event in range can be the case), and the plan's words, "such events are no case", fit that | the next event is taken |
| The slope of `ln b` beside an edge was divided by 2 km | found by the second program: the points held inside are closer | divided by their real distance |

The second program's constants (128 distances, 48 directions) were changed to match. Nothing else in it was touched, and one call in our check was mended to fit its interface. Its text is [slow_program.py.txt](slow_program.py.txt).

## 2. Where the plan could be read two ways

The second program's author listed 19 such places. Both programs now take the same reading, so **agreement does not prove that the reading is the best one**. Those that matter:

- the second moments in `stretch` are plain weighted sums, so a direction grows clearer with more events;
- default places are looked for in the whole catalogue of 2,400, also for the answer at 1,200. That uses later events to clean earlier ones; it is a matter of recording, blind to direction;
- a default place still counts as "an event came" and still sets off aftershocks in the rate;
- a family whose first case fails (its opposite point outside, or another family near) has no case;
- twice the gain that is held against 4.218 includes the prior, on both sides;
- the bound on the pull (half the distance) shortens it and keeps its direction, in `mirror` too.

## 3. What the checks found

| | Result | |
|---|---|---|
| K1 | the smallest of 15 p-values is 0.079 (mark: 0.001); mean waits 0.988 to 1.015. Places: the last 3 events of each of 40 catalogues a world, on a grid of 1 km | passes |
| K2 | 0.0007 for `oldmap` and 0.0016 for `stretch`, the largest of 200 parents each (mark: 0.002); no lean gives `map` to the bit | passes |
| K3 | 0.2, 0.4, 0.9 come out as 0.221, 0.391, 0.897 (standard errors 0.013 to 0.017), from the last 500 events of each catalogue. With errors of this size the mark of 0.03 is a loose one | passes |
| K4 | scores, chances and `circle` within 9e-13, the same cases in three worlds (43, 27 and 36); the true law within 0.0003 | passes, after the repairs |
| K5 | the same bits | passes |
| K6 | largest change of a mean WHERE 0.0002 | passes |

## 4. Sizes, and the cuts in the plan's order

Measured on tuning seeds, alone on one thread: B about 234 seconds for one catalogue in each of its 27 cells, A about 24.5 for one in each of its 12. That makes about 3.0 hours; about 1.8 are spent, the second program and the reviewers' trials included. The plan allows 3.5 hours for the judged run and 5 in all.

1. 4,800 events in A: dropped.
2. *little*: dropped.
3. 2,400 events in B: now 1,600. **So nothing here speaks for a catalogue as large as California's.**
4. B: 25 catalogues a cell. A: 200, as planned.

B: *round, middling, lot, stretched, blurred, leaning, nodes, outdated, loaded* at 400, 800 and 1,600 training events, and 400 test events. A: the nine null worlds, *middling, lot, middling-leaning*, 2,400 events, of which the first 1,200 are judged alone.

## 5. What the reader is also told

- The true law is scored only where recorded places are true. In *blurred, leaning* and *nodes* no ceiling is printed.
- Beside it stands round ETAS told the same true numbers and the same true structure for its background. **The pattern's own worth is the true law minus this one.** The true law minus a fitted model also holds what fitting costs.
- **Results on throwaway seeds were looked at, for all three tests**, before the last repairs of § 1. On 12 debugging seeds a world, at 2,400 events, `mirror-pull` said yes in 2 (*blurred*), 3 (*misstated*), 1 (*busy*), 1 (*stretched*), 1 (*stretched-blurred*) and 0 (*leaning, nodes, worst*) catalogues, and in 6 of 12 in *middling-leaning*. On 22 tuning seeds in *blurred* it said yes in none. So it may well prove not fair, or weak. `circle` said yes in all 12 of *stretched* and 1 to 8 of 12 in the others. Nothing was changed on that account. The timed rehearsal drew one or two tuning catalogues a cell; their scores were used to test the judging step and decided nothing.

## 6. After this page

The held-back seeds are run once, index by index over all cells. The run stops itself at 3.5 processor hours. If the time runs out, the catalogues done are judged and their number is printed.

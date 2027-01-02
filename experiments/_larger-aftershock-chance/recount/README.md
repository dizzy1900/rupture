# The second program, and how the two agree

**SYNTHETIC worlds only; no earthquake was read.** This folder is the record for step 2 of § 8 of the [plan](../plan.md): a second, plain program written from the plan alone by an agent that had not seen the first, and the comparison of the two.

| File | What it is |
|---|---|
| `second.py.txt` | The second program, as its author left it (renamed so that the linters skip it, as the earlier recount of this repository is). It imports only the committed table, `GENERIC_RJ` |
| `second_fixed.json` | Its reference chance `p` and corrected chance for 30 rows, and the two exact tail probabilities of test T1 for five fixed lists |
| `first_fixed.json` | The same from the first program: `python -m rupture.pipelines.larger_aftershock_chance fixed` |
| `second_rates.json` | Its "too low" and "too high" counts for the four tests in worlds A, B50, F2 and G2, 500 cases, 400 repetitions, its own seeds |
| `first_rates_400.json` | The same four cells from the first program on rehearsal seeds: `run --seeds rehearsal --world A B50 F2 G2 --size 500 --repetitions 400` |

**The plan's three marks, all met** (the test `tests/unit/pipelines/test_larger_aftershock_chance_evidence.py` recomputes them from these files):

- the reference `p` for 30 rows agrees to 1e-9: the largest difference is 3 parts in 10^17;
- T1's two tail probabilities for 5 fixed lists agree to 1e-9: the largest difference is 2 parts in 10^16;
- each of the sixteen "too low" rates lies within three combined standard errors: the widest is 1.9, for T3 in G2 (85.3 % in the first program, 80.3 % in the second).

Neither program drew a judged seed for this. The second program's author reported one fragile point, which is on the results page (§ 7): where a region's mean lies on the grid of productivity, the way the grid is computed decides which of two equal weights is dropped.

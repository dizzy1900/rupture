# Amendment 2: the three numbers, fixed before any judged catalogue

2027-01-01. Follows [amendment 1](amendment-1.md) and the code that carries it out. Everything here comes from development catalogues (indices 900 to 923 for tuning, 900 to 903 for timing; [tune.json](tune.json), [timing.json](timing.json)); no judged catalogue has been drawn. The machine-readable form is [settings.json](settings.json), which every result file is stamped with. SYNTHETIC.

## 1. Family R's productivity: `α_R` = 2.0

Median share of scored targets that C2 removes in world R2a, 24 catalogues each:

| `α_R` | 1.6 | 1.7 | 1.8 | 1.9 | 2.0 |
|---|---|---|---|---|---|
| Median share | 1.55 % | 1.74 % | 2.05 % | 2.40 % | **2.77 %** |

The published share is 5.7 %. The rule takes the nearest, 2.0, the top of the list. `K_R` = 0.07043; planted worlds of family R: `K` = 0.03856 at contrast 0.39 (`λ` = 12.709) and 0.01540 at 0.74 (`λ` = 31.811).

**This misses the target, and it is said now, before the run.** 2.77 % is just under the 2.85 % that "within a factor 2" asks. R2b, whose detector removes most of the first hour, showed about 1 % on four catalogues. A sentence about missing aftershocks needs both worlds inside the factor. **So the plan's rule will almost certainly give "not tested at a realistic exposure", whatever the gains are**, and the worlds with missing aftershocks will be described, not judged. A stationary triggering process with the published delays and a branching ratio of one half does not put one target in eighteen into the first hour after larger events; the published catalogue, with its swarms, does. We do not redesign a third time to reach it. The results page must say what a world with that exposure would need.

Two small facts about the constants, recorded as built: `K_R` counts magnitudes from 1.495 and the eigenvalue's productivity from 1.5, so the plain branching ratio at 2.0 is about 0.485 and not 0.49; and the planted law's chance of falling below the mother is taken from the law without an upper end, as formats.md § 5 writes it.

## 2. Background rates, events a day

| Process | A0 | A4 | A7 | R0 | R5 | A39 | A74 | R39 | R74 |
|---|---|---|---|---|---|---|---|---|---|
| Rate | 3.32 | 3.29 | 2.82 | 3.47 | 3.07 | 3.37 | 3.37 | 4.71 | 5.79 |

By the plan's rule: 3.40 × 9,568 over the median number of scored targets at 3.40 a day in the process's reference world. No draw failed in tuning or timing.

## 3. The list: 256 catalogues of all sixteen worlds

One index of all sixteen worlds took 21.4 processor seconds on average over indices 900 to 903 (from 0.8 a world in the planted family-A worlds to 3.4 in R1). 256 catalogues are then about 1.5 processor hours, under the 2.5 of amendment 1 § 6. Nothing is cut: all sixteen worlds, arm O in A1, R1, PA39, PA74 and PR39, variant `fine` in A4 and R5. The run is given at most 3 processor hours; if that stops it, the complete indices are judged and the number is said.

## 4. Two consequences, fixed now

- **The words at 256.** "Not found" is 0 of 256 (upper limit 1.2 %); "rare" is 1 to 6; "reached" is 20 or more; 7 to 19 is "in between". The plan's line that the catalogues "cannot tell a share of 1 % from one of 4 %" was written for 96 and would be false here. The judge prints instead what the number run can tell: a true share of 1 % is called "rare" or "not found" with probability 0.98, and a true share of 4 % with probability 0.11.
- **The rate caps are idle in most worlds.** On the four timed catalogues neither cap removed a target in A1, A2, A3, A4, A6, and next to none in R2b; only A7, R1, R2a and R5 lose targets to them. By amendment 1 § 5 the figures 7.55 and 8.25 get a word only where the cap removes at least 0.5 % of the targets in the median. The published number of targets after the caps is not printed, so we cannot say which of our worlds, if any, the caps act on as they did in the published catalogue.
- The check against the authors' own nulls at 256: "our version is not the authors'" if 13 or more catalogues of A2 exceed 8.12 nats or of A6 exceed 6.89, or if 236 or fewer of PA39 exceed 8.12. (The plan's limits, at this number.)

# The one amendment: the threshold, whether G2 is alive, the ranks, and one mark's reading

Committed 2027-01-01 (UTC) **before any fresh catalogue with an index under 900 was drawn**. [plan.md](plan.md) § 4 allows one amendment and is not edited.

**What was read:** the guard and G1 on the *earlier* check's catalogues and bases (tuning, as the plan orders); processor seconds and counts of debugging draws 900 to 902 with the fresh seed. No gain, factor, `c`, `ψ`, profile or parameter of a fresh-seed draw was printed or kept.

## 1. Tuning: `t` = 0.20, and G2 is alive, for an error of 0.3 alone

| Earlier catalogues, honest plain-ETAS bases | F, sequences alike | FP, sequences differ |
|---|---|---|
| Spread of `d` between 21 catalogues | 0.040 | **0.098** |
| Mean `d` | +0.008 | −0.028 |
| Its error, one sequence left out, range | 0.022 to 0.062 | 0.048 to 0.147 |
| Stopped of 21 at `t` = 0.05 / 0.10 / 0.15 / 0.20 / 0.25 | 2 / 0 / 0 / 0 / 0 | 7 / 4 / 3 / 2 / 0 |
| Let through at `t` = 0.20, `α` 0.1 / 0.2 / 0.3 above the truth | 21 / 11 / 0 | 9 / 2 / 0 |

- By the rule `t` = **0.20**, the smallest at which at most 2 of 21 are stopped in both.
- Chance that G2 works: 0 for `E*` = 0.1 and 0.2, because `t ≥ E*`; **0.88** for `E*` = 0.3 (an upper limit: no off-path base was tuned on). So G2 is alive and is judged. **If 0.2 already misleads, G2 has failed by the plan's table.**

**G1**, 14 stored fits. Stated error 0.023 to 0.028 in F against an actual root mean square of 0.016: ratio 1.6 (seven fits allow 0.8 to 2.4). In FP stated 0.024 to 0.032 against an actual 0.096: ratio **0.29** (0.14 to 0.43). An `α` held 0.3 off costs 44 to 85 nats. At one fit of F, whose taper `τ` is on its bound, the curvature is not positive and G1 states nothing.

## 2. Ranks: 1 to 7 run, 8 is left out

Means of three draws of each kind; projected at 1.1 times the larger of that and the stored mean.

| Rank | | Timed, hours | Projected | Running total |
|---|---|---|---|---|
| 1 | F, R44 | 0.72 | 0.88 | 0.88 |
| 2 | FP, R44 | 0.63 | 0.69 | 1.57 |
| 3 | F, R44, off-path | 0.50 | 0.66 | 2.23 |
| 4 | F, R78 | 0.84 | 1.10 | 3.33 |
| 5 | H, R44 | 0.33 | 0.44 | 3.77 |
| 6 | FP, R78 | 0.70 | 0.77 | 4.54 |
| 7 | HP, R44 | 0.38 | 0.44 | **4.98** |
| 8 | FP, own nine years | 0.77 | 0.84 | 5.82 |

Every rank that a GO needs fits under 5 hours, by a hair at the projected figures and with 0.9 hours to spare at the timed ones. Rank 8 does not and is left out. So how the guard behaves when the fit and the sequences share their rows, as in a real run, will not be known from here.

## 3. Mark Q1 is read with all digits of the bases

Q1 as worded **fails**: with the committed bases, which are stored to seven digits, the fitted totals of FP 1 and FP 8 differ from the committed ones by 2.6e-5 and 4.9e-5 nats, where 1e-5 is allowed. Rows, counts, `c` and `ψ` agree in all six twins, factors within 6e-7 and sequence gains within 1e-5.
With the same bases in full, as the earlier run left them on this machine, both agree within the rounding of the committed file. So the difference is the rounding of a stored input and not the program. The mark is read on the full bases; the answer as worded is kept in the evidence and is reported.

## 4. Readings of the plan, fixed now

1. The off-path bases are fitted on the earlier base catalogues of F (seed 20270401), because F in R44 takes the bases fitted there. Its judged catalogues are those of rank 1.
2. Order of G2's rules: dead after tuning; then a comparable downward error gives *not settled*; then `t ≥ E*` fails; then the counts. "Cannot tell" counts as a false stop and never as a miss.
3. A comparison of `d` with `t` or `E*` has a tolerance of 1e-9, so an exact tie does not stop.
4. A catalogue missing because its slot is empty counts against "works" and "met", and not for "fails".
5. Row 5 is printed beside row 1 when the simulations would not have given GO either.
6. A failed mark blocks GO and removes no other word.
7. T is undefined if FP's gain is not above 0.
8. Judging uses the units as stored in the evidence file, to 7 significant digits.

Tuning and G1 took 0.56 processor hours, outside the ceiling as the plan says; the plan had expected 0.4.

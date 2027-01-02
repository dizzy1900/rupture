# Names, conventions and files shared by the two programs

Written 2027-01-01 with the plan, before any code, and rewritten with it after the two attacks. The study's program and the slow reference are written apart; this page and [plan.md](plan.md) are all they share. SYNTHETIC. Where this page and the plan differ, this page is the more exact and the difference is a fault to report, not to resolve silently.

## 1. Box, time, names

- **Box.** A plane, `x` from 0 to 368 km, `y` from 0 to 278 km. **Cells**: 8 columns by 5 rows, 46 by 55.6 km; cell `= 8 floor(y / 55.6) + floor(x / 46)`, 0 to 39. **Patches**: each cell in 5 by 5, 9.2 by 11.12 km; patch `= 40 floor(y / 11.12) + floor(x / 9.2)`, 0 to 999.
- **Time** in days, float64. The process is drawn on `[−600, T_end)`; a catalogue is what falls in `[0, T_end)`. **History only**: `[0, 300)`. **Training targets**: `[300, T_fit)`. **Test targets**: `[T_fit, T_end)`. `T_fit` = 908, `T_end` = 2369, so training lasts 608 days and the test 1,461. **Quarters**: the test span in 16 equal parts; a target is in part `floor(16 (t − T_fit) / (T_end − T_fit))`. **The forward window** is quarters 0 to 9.
- **Families** of occurrence constants: `A`, the preprint's printed values; `R`, "rich", with `α_R` and `K_R` (§ 2).
- **Processes**, numbered: 0 `A0`; 1 `A4` (patches); 2 `A7` (swarms); 3 `R0`; 4 `R5` (patches, fillers); 5 `A39`; 6 `A74`; 7 `R39`; 8 `R74`. `A0` also has fillers.
- **Worlds**, numbered, with their process: 0 `A1` (A0); 1 `A2` (A0); 2 `A3` (A0); 3 `A4` (A4); 4 `A6` (A0); 5 `A7` (A7); 6 `R1` (R0); 7 `R2a` (R0); 8 `R2b` (R0); 9 `R5` (R5); 10 `PA39` (A39); 11 `PA74` (A74); 12 `PR39` (R39); 13 `PR39a` (R39); 14 `PR39b` (R39); 15 `PR74b` (R74).
- **Parent arms**: `T` true tree; `O` weights from the true occurrence law; `F` weights from the fitted one.
- **Cuts**: `C0` none; `C1` dynamic threshold; `C2` one hour after 4 and more; `C3a` local rate cap, 100 a day; `C3b` local rate cap, 200 a day.
- **Laws**: `2B` two-branch; `SM` smooth; `SEP` separate exponents (the two-branch law with `δ` = 0).
- **Gains**: `G_SM` = 2B over SM; `G_SEP` = 2B over SEP; `G_S0` = SM over SEP.
- **Variants**: `free` (the one every headline uses); `pos` (`δ ≥ 0`); `fine` (local exponents by patch).

## 2. The occurrence law of the generator

Family `A`, as printed in the preprint: `K` = 0.297, `α` = 0.871. Family `R`: `α_R` one of 1.5, 1.6, 1.7, 1.8, fixed in amendment 1 (plan § 7), and `K_R = 0.4895 (2.2 − α_R) / 2.2`. Both families: `c` = 2.85 × 10⁻⁴ days, `p` = 0.936, `d` = 0.005 km², `γ` = 0.8, `ρ` = 1, delays up to `T_h` = 300 days, distances up to `R` = 50 km. `m*` = 1.495. `m_top` = 7.5.

- **Background**: a Poisson process on the box and `[−600, T_end)`, `B` events a day in all; `B` is one number for each process, fixed in amendment 1 (plan § 7; 3.40 before tuning). Cell `c` has the share `π_c = exp(Z_c) / Σ exp(Z)`, with `Z` forty standard normal draws from `default_rng(SeedSequence([20270101, 115, 0]))`, the same in every catalogue and world. Uniform inside a cell.
- **Direct offspring** of an event of true magnitude `u` at `(t, x, y)`: a Poisson number with mean `K exp(α (u − 1.5))`.
- **Delay** `τ` from a uniform mark `v`: `τ = (c^(1−p) + v ((T_h + c)^(1−p) − c^(1−p)))^(1/(1−p)) − c`.
- **Distance** `r` from a uniform mark `v`, with `D = d exp(γ (u − 1.5))`: `r = sqrt(D q / (1 − q))`, `q = v R² / (R² + D)`. Bearing uniform.
- An offspring outside the box or at `t ≥ T_end` does not exist and has no offspring.
- **Generations** are drawn one after another from the background until none is left. Every event keeps the index of its parent (−1 for background) and its generation.

**Magnitudes, true, float64.** From a uniform mark `v`, for a density proportional to `exp(−β u)` on `[lo, hi)`: `u = lo − ln(1 − v (1 − exp(−β (hi − lo)))) / β`.

- `A0`, `R0`, and the background and ordinary events of `A7`: every event on `[m*, m_top)` with `β` = 2.2.
- `A4`, `R5`: the event's patch `k` has `β_k = 2.2 exp(0.1 Z_k)`; `Z` a thousand standard normal draws, new for each catalogue. The magnitude is drawn after the place.
- `A39`, `A74`, `R39`, `R74`: background events with `β` = 2.25. An offspring of a mother of true magnitude `M`: the two-branch law of § 5 with `β_a` = 2.09 and the planted `δ` (0.39 or 0.74), cut off at `m_top`: with probability `(1 − exp(−β₋ a)) / (β₋ Z(a))` it is drawn on `[m*, M)` with exponent `β₋`, otherwise on `[M, m_top)` with exponent `β₊`.
- **Swarms** (`A7`): three bursts, all centred at one point drawn uniformly in cell 7 at least 5 km from every edge of the box; burst 0 starts at a uniform time in `[350, 850)`, bursts 1 and 2 in `[1000, 1600)` and `[1650, 2250)`. Each has a Poisson number of events with mean 425, at the start plus an exponential delay of mean 3 days, displaced from the centre by independent normal `x` and `y` of standard deviation 1.5 km. They are background events (parent −1, kind "swarm") and trigger like any other, so that a burst with its descendants holds about 830 events. Their magnitudes: `β = 2.2 exp(−0.2)`.
- **Fillers** (`A0` and `R5`): events of true magnitude in `[1.0, m*)` that trigger nothing. Each event of magnitude at least `m*` has a Poisson number with mean `K exp(α (u − 1.5)) (exp(0.495 β') − 1)`, placed by the delay and distance laws above with that event's `D`; the background adds a Poisson process of rate `B π_c (exp(0.495 β') − 1)`. `β'` is 2.2 in `A0`; in `R5` it is the patch's `β_k`, of the parent's patch for the mean number and of the **filler's own place** for its magnitude and for the background fillers. Magnitude on `[1.0, m*)` with exponent `β'`. A filler outside the box or at `t ≥ T_end` does not exist.

## 3. What the catalogue shows

Order for every event: true magnitude; detected or not, on the true magnitude; reporting state (`A6`); error; rounding; kept or dropped.

- **Detected or not** (the worlds with a detection law in the table below). In order of time over the whole process, from day −600, an event of true magnitude `u` at `(t, x, y)` is detected if its detection mark (uniform) is below `Φ((u − c + 2σ) / σ)`, where `c` is the largest of `min(u_i − A − B log10(t − t_i), u_i)` over **detected** events `i` with `t_i < t`, true magnitude `u_i ≥ m*` and distance at most 50 km. An event `i` counts only while `u_i − A − B log10(t − t_i) ≥ 0`. No such event: detected. Events before day 0 are judged and blind later ones like any other. Fillers are judged the same way and blind nothing. The `min` is the cap of `rupture.domain.completeness.StaiCoefficients.mc_after`, with which the curve of COMPLETENESS_CURVE was fitted.
- **Reporting state** (`A6`): each cell is in state 0 or 1, starting at −600 in a state drawn with equal chances and changing after exponential stays of mean 7 days. Reported excess `= f (u − 1.495)` above 1.495, `f` = 0.8 in state 0 and 1.2 in state 1, by the state of the event's cell at its time.
- **Error**: reported `= u + 0.1 Z`, `Z` the event's error mark.
- **Rounding**: to `Δ`, as the integer `k = floor(x / Δ + 0.5)`; the reported magnitude is `k Δ`. Kept if `k ≥ round(1.5 / Δ)`.

| World | Detection `(A, B, σ)` | State | Error | `Δ` | Fillers used |
|---|---|---|---|---|---|
| `A1`, `R1`, `A4`, `A7`, `PA39`, `PA74`, `PR39` | none | | | 0.01 | no |
| `A2`, `R2a`, `PR39a` | 4.5, 0.75, 0.2 | | | 0.01 | no |
| `R2b`, `PR39b`, `PR74b` | 3.6, 1.25, 0.65 | | | 0.01 | no |
| `A3` | none | | 0.1 | 0.1 | yes |
| `A6` | none | yes | | 0.01 | no |
| `R5` | 3.6, 1.25, 0.65 | | 0.1 | 0.01 | yes |

The method sees, for each kept event with `t ≥ 0`: `t`, `x`, `y`, the reported magnitude. `m*` for the method is `1.5 − Δ/2`.

## 4. The method: weights

Sources of target `j`: kept events `i` with `0 < t_j − t_i ≤ 300` and distance at most 50 km.

    q_ij = K exp(α (M_i − 1.5)) · h(t_j − t_i) · k_i(r_ij)
    h(τ) = (1 − p) (τ + c)^(−p) / ((300 + c)^(1−p) − c^(1−p))
    k_i(r) = (D_i / π) (r² + D_i)^(−2) · (2500 + D_i) / 2500,   D_i = d exp(0.8 (M_i − 1.5))

`M_i` is the reported magnitude. `μ_j = m_c / (46 · 55.6)` with `m_c` the background rate of the target's cell, in events a day. `w_ij = q_ij / (μ_j + Σ_i q_ij)`, `w_0j = μ_j / (μ_j + Σ_i q_ij)`.

- **Arm O** (worlds `A1`, `R1`, `PA39`, `PA74`, `PR39` only): the constants of § 2 for the world's family and `m_c = B π_c`.
- **Arm F**: the maximiser, over `K, α, c, p, d` and the forty `m_c`, of

      Σ_j ln(μ_j + Σ_i q_ij)  −  (T_fit − 300) Σ_c m_c  −  Σ_i K exp(α (M_i − 1.5)) [H(min(T_fit − t_i, 300)) − H(max(300 − t_i, 0))]

  the first sum over training targets, the last over kept events with `0 ≤ t_i < T_fit` (the share of a source's offspring that falls outside the box is taken as zero), `H(τ) = ((τ + c)^(1−p) − c^(1−p)) / ((300 + c)^(1−p) − c^(1−p))`. Box: `K` 0.01 to 5; `α` 0 to 3; `c` 10⁻⁶ to 1; `p` 0.5 to 1.5 (at `|1 − p| < 10⁻⁹` the logarithmic forms); `d` 10⁻⁵ to 10; `m_c` at least 10⁻⁹. The search starts from the constants of the world's family and `m_c = B π_c`. The fitted values are used for every target, training and test, **with all pairs**; nothing is refitted after `T_fit`. The search itself may run on a reduced set of pairs: those with `q⁰_ij ≥ 10⁻⁴ μ⁰_j`, where `q⁰` is the larger of `q_ij` at the starting constants and at the starting constants with `d` ten times larger, and `μ⁰` the starting background. The log-likelihood at the fitted values is stored for both sets. A fit "ends on an edge" if one of the five constants is within 10⁻⁶ (relative) of a limit of its box.
- **Arm T** (every world): `w_ij = 1` for the true parent, with `M_i` its **true** magnitude, whether it was kept or not; `w_0j = 1` for a target whose parent is −1. (A filler that error lifts to 1.5 is a target like any other.)
- **Pruning** (arms O and F, in every magnitude fit and score): sources with `w_ij < 10⁻⁶` are dropped and the remaining weights of the target, `w_0j` included, are divided by their sum. The slow reference computes both ways (mark K7).

## 5. The method: magnitude laws, fits, scores

`β̃_c`, the local exponent of cell `c`: over kept events with `0 ≤ t < T_fit` (history included), `n_c` their number in the cell and `S_c` the sum of `M − m*`; `β_reg = N / S` over the whole box; `β̃_c = (n_c + 50) / (S_c + 50 / β_reg)`. It is computed once, before any cut. **Variant `fine`**: the same by patch instead of cell.

For a target in cell `c` (patch, in `fine`), with `a = M_i − m*`:

- **Background** distribution function: `F_b(u) = 1 − exp(−β_b (u − m*))`, `β_b = exp(η_b) β̃_c`.
- **2B**: `β_a = exp(η_a) β̃_c`, `β₋ = β_a − δ`, `β₊ = β_a + δ`, `Z = (1 − exp(−β₋ a)) / β₋ + exp(−β₋ a) / β₊`.
  `F_a(u | M_i) = (1 − exp(−β₋ (u − m*))) / (β₋ Z)` for `u ≤ M_i`, and `1 − exp(−β₋ a − β₊ (u − M_i)) / (β₊ Z)` above.
- **SM**: `F_a(u | M_i) = 1 − exp(−β_s (u − m*))`, `β_s = exp(η_a) β̃_c exp(g (M_i − 2.5))`.
- **SEP**: 2B with `δ` = 0.
- **The forecast** for target `j` with reported magnitude `m_j` and threshold `C_j`: `F_j = w_0j F_b + Σ_i w_ij F_a(· | M_i)`, and

      P_j = (F_j(m_j + Δ/2) − F_j(m_j − Δ/2)) / (1 − F_j(C_j − Δ/2))

- **Fits.** Each law has its own parameters: 2B `(η_a, η_b, δ)`, SM `(η_a, η_b, g)`, SEP `(η_a, η_b)`. Each maximises `Σ ln P_j` over the **eligible training targets** of the cut. Box: `η` −0.5 to 0.5; `δ` −1.2 to 1.2; `g` −1 to 1; a point at which `β₋`, `β₊` or `β_s` is under 0.05 for any source of any target, training or test, is outside. Start at 0. **Variant `pos`**: `δ ≥ 0`; where the free fit has `δ < 0` it is the SEP fit.
- **Scores.** `d_j = ln P_j(A) − ln P_j(B)` for a pair of laws, over the eligible test targets; `G = Σ d_j`; `N` their number.
- **The printed standard error**: eligible test targets within 1 km **and** 1 day of each other are linked; components are the connected sets, `L` their number; `V = L / (L − 1) · Σ_k (Σ_{j in k} (d_j − G / N))²`; `SE = sqrt(V)`; `z = G / SE`.
- **The normal test** fires if `z > 1.645` for `G_SM`. **The forward window**: `G`, `SE` (components and `L` of that window's targets alone) and `z` over the eligible test targets of quarters 0 to 9. **The sign rule** fires if `G_SM` is positive in at least 12 of the 16 quarters.
- **The shift placebo** (arm F, variant `free`): the fitted 2B law with every `M_i` replaced by `M_i + s`, `s` = −0.25 and +0.25, parameters unchanged; a source with `M_i + s < m*` gives `F_a(u) = 1 − exp(−β₊ (u − m*))`. The **loss** of a shift is `Σ ln P_j(2B) − Σ ln P_j(shifted)` over the eligible test targets; under `C0` it is also stored over quarters 0 to 9.
- **Where the gain sits** (arm F, `C0`, variant `free`): `G_SM` and the number of targets in three classes of test target: *near*, a kept event of reported magnitude 3.0 or more within 20 km and `0 < t_j − t_i ≤ 2/1440`; *hour*, not near, and one with `0 < t_j − t_i ≤ 1/24`; *later*, the rest.

**Cuts.** A cut says which targets are eligible and what `C_j` is. Sources are never cut.

- `C0`: all targets, `C_j` = 1.5.
- `C1`, refitted: `e_j` = the largest of `min(M_i − 4.5 − 0.75 log10(t_j − t_i), M_i)` over kept events `i` with `t_i < t_j` within 20 km, plus 0.2; `C_j = max(1.5, Δ ceil(e_j / Δ − 10⁻⁹))`; eligible if `m_j ≥ C_j` (on integers). The `min` is ours.
- `C2`, **not refitted**: the `C0` fits, scored on the test targets for which no kept event of reported magnitude 4.0 or more lies within 20 km with `0 < t_j − t_i ≤ 1/24`. `C_j` = 1.5.
- `C3a`, `C3b`, refitted: let `t'` be the time of the tenth kept event before `j` among those within 20 km of `j`. Not eligible if there is one and `10 / (t_j − t') >` 100 (`C3a`) or 200 (`C3b`). `C_j` = 1.5.

What is computed where: arm F in every world, for `C0`, `C1`, `C2`, `C3a`, `C3b`, variants `free` and `pos`, the shift placebo for each cut; variant `fine` in `A4` and `R5` under `C0`. Arm T in every world and arm O in its five worlds, `C0`, variant `free` only.

## 6. Seeds, files, and which catalogues are judged

`rng(process, stream, index) = default_rng(SeedSequence([20270101, 115, 1, process, stream, index]))`. Streams: 0 the process (background, offspring, magnitudes, in the order of § 2, generation by generation); 1 patches; 2 swarms; 3 fillers; 4 detection marks; 5 error marks; 6 reporting states. Marks of streams 4 and 5 are drawn once for all events of the process in order of time (fillers after them, in their own order of time), so that worlds of one process share them.

**Catalogue indices 0 to 899 are judged. Indices from 900 on are for timing, tuning, tests and development and are never judged.** Two programs need not agree on a drawn catalogue: the check cases of § 7 are stored.

One result file for each (index, world), JSON, named `w{world:02d}-{index:04d}.json`: the sha256 of the program and of the plan with its amendments; counts (events, kept, training and test targets, share not detected, targets each cut leaves); the fitted occurrence values, their log-likelihood and whether the fit ended on an edge; and for each arm, cut and variant: `N`, `L`, the fitted magnitude parameters, `G`, `SE`, `z` for the three gains, the same over the forward window, the two shift losses, and for `G_SM` and `G_SEP` the sixteen quarter sums with their target counts; and the three classes of "where the gain sits". A file that is there is kept; one made by other code or another plan is refused.

## 7. The stored check cases (mark K1)

`check.npz` holds, for each of eight worlds (`A1`, `A3`, `A6`, `A7`, `R2b`, `R5`, `PA39`, `PR39b`), one small catalogue drawn by the study's program at index 900 on a **shortened clock** (`T_fit` = 550, `T_end` = 800): for every event of the process from day −600, fillers included, its time, place, true magnitude, parent, kind, patch exponent or state where the world has one, detection mark, error mark, detected flag, reported integer `k` and kept flag; and the occurrence values of arm F as the study's program fitted them. The slow reference takes the kept events and those occurrence values and computes on its own, by direct loops over all pairs with no pruning: every weight of arms O (where the world has it) and F; `β̃_c`; the three fits for every cut and variant; every `d_j`, `G`, `SE`, `L`; the shift losses; the three classes; the eligible sets and `C_j` of every cut. It also redoes the observation of § 3 from the true magnitudes and marks, and checks the stored occurrence values by moving each of the five constants by 1 % up and down with the `m_c` fixed (the log-likelihood must not rise).

It also holds **one catalogue of world `A1` on the full clock**, index 900, with the study program's fitted occurrence and magnitude values: the reference recomputes the arm-F log-likelihood and `G_SM`, `G_SEP` under `C0` at those values, which exercises the constants of the real run.

Agreement asked: flags and integers exactly; weights within 10⁻⁹; `d_j` at the study program's fitted parameters within 10⁻⁹ (unpruned against unpruned); with each program's own fit, `δ` and `g` within 0.002 and `G` within 0.05 nats; pruned against unpruned `G` within 0.01 nats; the full-clock log-likelihood within 10⁻⁶ relative and its gains within 10⁻⁶ nats.

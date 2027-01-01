# Files and names shared by the two programs

Written 2027-01-01 with the plan, before any code. The study's program and the slow reference are written apart; this page is all they share besides [plan.md](plan.md). SYNTHETIC.

## Names

- **Cells**: `GA-0`, `GA-35`, `GA-71`, `GB-0`, `GB-35`, `GB-50`, `GB-71`, `GC-0`, `GC-35`, `GC-71`, `PG-0`, `PG-35`, `PG-50`, `PG-71`, `CR78-0`, `CR78-35`, `CR78-71`, numbered 0 to 16 in that order. The number after the dash is 100 `s`.
- **Indices**: `Qs`, `Qs_abs`, `Qs_11`, `Qs_58`, `Qs_med`, `Qs_all` (the Q-form family); `n2`, `n3`, `nrec` (the counts); `negM1`; `Qs_cat` (arm E); `Qs_H` (arm H: for a foreshock case the largest of Qs with `m` = 5.0, 5.5, 6.0, for any other case the smallest).
  `Qs_cat` is Qs with only the events that `nrec` counts entering the envelope, the peak rule and the candidates.
- **Labels**: 0 other, 1 foreshock case, 2 early follower.
- **Arms**: `plain`; `Mge` (others with `M1 ≥ 6.45` only); `Mlt` (others with `M1 < 6.45` only); `Mmatch`; `K` (label 2 joins the foreshock pool).
  `Mmatch`: with `F_k` and `O_k` the numbers of foreshock cases and others at each value of `M1`, and `r` the smallest `O_k / F_k` over values with `F_k > 0`, keep the first `floor(r F_k)` others of each value in order of case number.
- **Arm R**, for one `s` and one index: the foreshock pool is the first `n` foreshock cases, in order of case number, of each usable cell of GA, GB, GC and PG at that `s`, with `n` the smallest of their counts; the others are those of one of these cells.

## `k1_cases.npz` (work directory, not committed)

Cases stored for mark K1, all events included. Arrays over cases: `cell` (number), `case` (number within the cell), `m1`, `w`, `label`, `start` (length cases + 1: offsets into the event arrays), and one array for each index above except `Qs_H`, plus `Qs_m50` and `Qs_m60` (Qs with `m` = 5.0 and 6.0) and `L` (the plateau above noise of `Qs`).
Arrays over events: `t` (seconds, float64, every event in (0, 864,000]), `mag`, `dist_km` (NaN for small events and in PG).
The reference recomputes `label` and every index from the events and `m1`, and compares.

## `cases.npz` (committed with the evidence)

One row for every simulated case: `cell`, `case`, `m1`, `w`, `label`, `label_atleast` (the label under "at least as large"), `has_index` (whether the envelope was computed), then one array for each index above, `Qs_H` included, with NaN where `has_index` is false. `n2`, `n3`, `nrec` and `negM1` are filled for every case, but the pools use only rows with `has_index`.

## Flat keys

Both programs write a flat table of figures, `{"key": value}`, so that they can be compared without knowing each other's layout. The study's evidence file holds it under `"flat"`; the reference writes `recount.json`.

- `<cell>|cases`, `<cell>|foreshock`, `<cell>|early`, `<cell>|share`, `<cell>|share_atleast`
- `<cell>|<index>|<arm>|<stat>` with `<stat>` one of
  - `auc`, `h57`, `fa57`, `h64`, `fa64` (`fa` is the false-alarm share actually reached);
  - `p57`, `p64`: `P_split`;
  - `w57lo`, `w57hi`, `w64lo`, `w64hi`: the wider event's lower end (largest of its parts) and upper end (their sum, at most 1). Its parts: for each number of hits `k` from 1 to 11, the largest number of false alarms `c` whose table has a one-sided Fisher p, `hypergeom.sf(k − 1, 11 + n0, k + c, 11)`, at or below the published table's (10 and 4 of 57; 10 and 7 of 64), where there is one;
  - `p57_10`, `p57_9`, `p64_10`, `p64_9`: 10 cases with at least 9 flagged, 9 with at least 8;
  - `fixed57`: the chance of at least 10 of 11 and at most 4 of 57 flagged with the threshold "above `v*`" of the plan's § 4 item 1; `best57`: the largest such chance over all thresholds.
  All arms for `Qs`, `n2`, `n3`, `nrec`; the `plain` arm only for the other indices.
- `R-<100 s>|<index>|<world of the others>|p57` and `|p64`, for `Qs`, `n2`, `n3`, `nrec`.
- `h0|<index>|<100 s>`: the upper 95 % limit of the largest `h64` over usable cells at that `s` (the study's program only).
- `power|<index>|<100 s>|<n>|<binom or two>|<h1>` with `<h1>` one of `0.909`, `0.587`, `0.5`, `0.3` (0.909 stands for 10/11), computed from `h0`. The reference reads `h0` from the evidence file.
  `two`: reject when `nchypergeom_fisher(11 n, n, x + y, ψ0).sf(x − 1) ≤ 0.025`, for `x` hits of `n` and `y` flagged of `10 n`; the power sums `Binomial(x; n, h1) · Binomial(y; 10 n, 7/64)` over the rejected tables. `h0 ≥ 1` gives power 0.

Limits from resampling are not in the flat table; the evidence file holds them beside each figure under `"limits"`.

## Mark K7, the closed form

The reference also writes, into `recount.json`, keys `closed|<cell>|<index>|<stat>` for the four PG cells, `<index>` `n2` and `n3`, `<stat>` `share`, `h57` and `p57`, from its own numerical integration of the plan's § 2 over `M1` and `w`: an infinite pool, so `P_split` there is `Σ_v [C(F(v)) − C(F(v⁻))] · P(Binomial(57, G(v)) ≤ 4)` with `C(q) = 1 − (1 − q)^11 − 11 q (1 − q)^10`, `F` the share of foreshock cases at or below `v` and `G` the share of others at or above it.

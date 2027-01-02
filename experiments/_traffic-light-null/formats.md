# Names, conventions and files shared by the two programs

Written 2027-01-01 with the plan, before any code. The study's program and the slow reference are written apart; this page and [plan.md](plan.md) are all they share. SYNTHETIC. Where this page and the plan differ, this page is the more exact and the difference is a fault to report, not to resolve silently.

## 1. Names

- **Skeleton worlds** `GA`, `GB`, `GC`, numbered 0, 1, 2. **Catalogue worlds**, numbered 0 to 10: `W1`, `W2a`, `W2b`, `W3`, `W4a`, `W4b`, `W5`, `W6a`, `W6b`, `PC`, `PC2`.
- **Kinds of case**: 0 A, 1 F (no chain), 2 F that is a chain, 3 far. **Rows**: `F` (kinds 1 and 2), `B` (kind 1), `A` (kind 0), `P` (an A case over its partner's gap).
- **Gap classes** of an F row, and of a P row by its partner: 0 under 0.5 days; 1 from 0.5 to under 3; 2 from 3 to under 10; 3 from 10 to 100.
- **Codes**: colour 0 red, 1 yellow, 2 green. No value: −1 no reference; −2 the blind time ends at or after the end of the period; −3 too few events; −4 not linear (check variants only); −9 no such row.
- **Axes**, each in this order:
  - blind after a first event (F, P): 0 `1/24` d; 1 `0.5` d; 2 `3` d; 3 the rule. Blind after a mainshock (A, B): 0 `1` d; 1 `2` d; 2 `5` d; 3 the rule.
  - margin: 0 two tenths; 1 four tenths. windows: 0 (250, 400); 1 (150, 250). pre-cut: 0 `plus`; 1 `same`. reference: 0 `text`; 1 `program`. period (A, B only): 0 60 d; 1 30 d. value: 0 `all`; 1 `mean`; 2 `median`; 3 `first`; 4 `max`; 5 `maxg`.
  - The **grid** of an F or P row is blind × margin × windows × pre-cut × reference × value = 384, flat index in C order; of an A or B row blind × margin × windows × pre-cut × reference × period × value = 768.
- **Named settings**: `K` first-event blind 0, mainshock blind 1; `R` 1 and 1; `A` 2 and 0; all at index 0 of margin, windows, pre-cut and period. **Readings**: `program` = reference 1, value 0 for F and P rows, value 5 for A and B rows; `text` = reference 0, value 0 for F and P, value 1 for A and B.
- **Variants** (at index 0 of margin, windows, pre-cut, period; all four blinds, both references, all six values): 0 plain; 1 check; 2 careful; 3 careful and check.
- **Real-time combinations**: blind (0 `1/24` d; 1 `0.5` d) × reading time (1, 3, 10 d) × margin (0, 1) × value (0 `all`; 1 `last`) = 24, C order; windows 0, `plus`, reference `text`.
- **Size classes** of a row in a combination, by `n_kept`, the number of events its period keeps after the pre-cut (after the careful cut in variants 2 and 3): `small` under `Npost`; `mid` from `Npost` to 1,999; `big` 2,000 and more; `full` = `mid` or `big`.

## 2. Conventions

**Time** is in days from the first earthquake, float64. The horizon is 200.

**The magnitude grid.** A reported magnitude `x` becomes the integer `k = floor(10 x + 0.5)`; everything after that works on `k`. Events with `k < 10` are dropped in every world; in `W3` also those with `k < 15`.

**From a uniform mark `u` to a magnitude**, for a law of density proportional to `exp(−β' m)` on `[lo, hi)`: `m = lo − ln(1 − u (1 − exp(−β' (hi − lo)))) / β'`. Small events: `lo = 0.95`, `hi = m0`. Background and pool events: `lo = 0.95`, `hi = m_top` (8.5). `β'` is the world's `β`, times the factors below.

**Patches** (`W4a` s = 0.1, `W4b` s = 0.2, `W5` s = 0.1). For each box (0 the first earthquake's, 1 the follower's) the marks hold `Z_1..Z_4`, `Z_r`, weights `u` and `v`. An event's patch is the first `k` whose cumulative weight exceeds its patch mark. Small events use `v` of box 0 if their time is before `t2` or the case has no follower, else `v` of box 1; their factor is `exp(s Z_k)` of that box. A background sample uses `u` and `Z` of its own box. The pool of a box has the factor `exp(s Z_r)` for all its events.

**Planted changes** (`PC`, `PC2`): factor 0.85 for small events of an F case (kinds 1, 2) with time before `t2`; 1.20 for small events of an F case from `t2` on and for all small events of an A case. Background and pool unchanged.

**Recorded or not** (`W2a`, `W6b`, `PC2` with offset 4.5, decay 0.75, σ 0.2; `W2b`, `W5` with 3.6, 1.25, 0.65). A small event of true magnitude `m` at time `t` is recorded if its detection mark is below `min(q(m), min_j s_j(m, t))`, over skeleton events `j` (the first earthquake included, whether kept by `φ` or not) with magnitude at least 5.0 and `t_j < t`; `q` and `s_j` as in the plan, Φ the standard normal distribution function. Background and pool events: below `q(m)`. **Skeleton events are recorded in every world**, with their drawn magnitude, no bend and no error.

**Bend** (`W6a`, `W6b`): reported `= m` if `m ≥ 2.0`, else `2.0 − 1.5 (2.0 − m)`; small, background and pool events. **Error** (`W3`, `W5`): reported = true + 0.1 × the error mark. **Order**: true magnitude; recorded or not, on the true magnitude; bend; error; rounding; dropping.

**Which events a row can hold.** Small events of its case that are recorded, and skeleton events of its case whose keep mark is below `φ`, except the first earthquake and the follower, which no row holds. F: those with `blind < t < t2`. P: `blind < t < gap` of the partner. B: `t2 + blind < t ≤ t2 + P`. A: `blind < t ≤ P`. Real time: `blind < t ≤ t_read`. Order of time; ties keep the stored order (skeleton events in order of time, then small events in the order drawn).

**The rule for the blind time**: `10^((m_event − 4.5 − (m*_bg + add)/10)/0.75)` days, with `m_event` the judged event's magnitude (`M2` for a B row), `m*_bg` the fullest bin of the row's whole recorded background sample in that world, in tenths, and `add` 2 for `plus`, 0 for `same`.

**A sample's b** (plan § 4 step 3), on integers: `m*` the fullest bin (lowest if tied); `Mc = m* + 2` or `+ 4`; `n` the number with `k ≥ Mc`; if `n ≥ 50`, `b = log10(e) / (mean(k)/10 − Mc/10 + 0.05)` over those. `m*` is found again inside every sample and window.

**Pre-cut.** Background: keep `k ≥ m*` of the whole recorded background sample. Period: `m*` of the row's events; keep `k ≥ m*` (`same`) or `k ≥ m* + 2` (`plus`). Pool: keep `k ≥ m*` of the recorded pool. `n_kept` is the number the period keeps. A period with no event has reason −3.

**The careful cut** (variants 2, 3; worlds with missing events only, elsewhere it changes nothing). `L = max(1.5, max_j c_j(t_end))` over skeleton events of 5.0 and more with `t_j < t_end`, `t_end` the end of the blind time, `c_j` the world's curve; in `W6b` the bend is applied to `L`. `k_L = ceil(10 L − 10^−9)`. The period keeps `k ≥ max(its pre-cut, k_L)`.

**Windows** over the kept events of a sample of `n`, width `N` (`Npre` for the background, `Npost` for the period).
- *Full windows*: `[i, i + N)`. The slow reference takes every `i` from 0 to `n − N`. The study's program takes every `i` if `n < 3 N`, and otherwise `i = 0, N/10, 2 N/10, …` and also `n − N` (mark K8).
- *Growing windows* (`program` reference, `maxg`): `[0, n')` for every `n'` from 50 to `min(N − 1, n)`.
- `first` is window 0; `last` is `[n − N, n)`; `mean`, `median` (two middle values averaged) and `max` run over the full windows that gave a b; `maxg` over the growing and the full windows that gave a b.
- No window gave a b, or `n < N` for a value that needs full windows: reason −3.

**Reference.** If the kept background has at least `Npre` events: `text` the median over its full windows; `program` the mean over its growing and full windows, then `floor(10 x + 0.5)/10`. None gave a b: reason −1. Otherwise the first `Npre` kept events of the pool as one sample (`program`: rounded the same way); fewer than `Npre`, or no b: reason −1.

**Linearity** (variants 1, 3), for a sample or window with `Mc` and a b: b values at cut-offs `Mc, Mc + 1, …` (tenths) as long as at least 50 events remain. Fewer than five such values: it passes. Otherwise it passes if their standard deviation (`ddof = 0`) is at most the largest of their errors `2.30 b² sqrt(Σ (x − mean)² / (n (n − 1)))`, `x = k/10` over the events at or above that cut-off. A window that fails gives no b. An `all` sample that fails has reason −4; a pool sample that fails, reason −1.

**Ratio and colour.** `text`: `ratio = b_value / b_reference` in float64; green if `ratio ≥ 1.1`, red if `ratio ≤ 0.9`. `program`: `v = floor(100 b_value + 0.5)`, `r = floor(10 b_reference + 0.5)` (already a whole number of tenths); green if `v > 11 r`, red if `v < 9 r`; the stored ratio is `v / (10 r)`. Ratios are stored as float32, colours as int8.

## 3. Seeds, cases and which are judged

`rng(world, stream, …) = default_rng(SeedSequence([20270101, 112, world, stream, …]))`, `world` the skeleton world's number.

| Stream | Key after the stream | Used for |
|---|---|---|
| 0 | batch | `M1` of the 2,000 cases of a batch: `choice` over 6.0, 6.1, …, 7.4 with probabilities proportional to `exp(−β M1)` |
| 1 | batch | `integers(0, 2**63)` once, as the simulator's seed; the batch number is the catalogue number. The problem is built as `rupture.pipelines.waveform_null.simulate` builds it, with scatter 0 and a horizon of 200 days |
| 3 | batch, case | `φ = 0.01 · 100^U`, `U = random()`; then for each skeleton event in order of time the count of its small events (`poisson`); then for all of them together the delay marks (`random`), then the magnitude marks (`random`). Delay from mark `u` and parent at `t_j`: `c ((1 − u Ω(200 − t_j))^(−1/ω) − 1)`, `Ω(T) = 1 − (1 + T/c)^(−ω)`, `ω = p − 1` |
| 4 | batch, case, box | `n_bg = floor(150 · exp(U ln(5000/150)))`, `U = random()`; then `n_bg` magnitude marks; then 2,000 pool magnitude marks |
| 5 | batch, case | in this order: keep marks of the skeleton events (`random`); detection (`random`), error (`standard_normal`) and patch (`random`) marks for skeleton-plus-small events in stored order; then for box 0 and box 1 in turn: `Z_1..Z_4` and `Z_r` (`standard_normal`), `u` and `v` (each 4 draws of `standard_gamma(1)`, normalised), then detection, error and patch marks of the background (`n_bg` each), then detection and error marks of the pool (2,000 each) |

A case is the events whose first ancestor is one of the 2,000 first earthquakes; distance is from that earthquake, in km, as `waveform_null` computes it. Labels follow plan § 3.1.

A world takes batches 0, 1, 2, … until the F cases (kinds 1 and 2) number at least 2,000 or 120 batches are done. **Judged F cases**: the first 2,000 in order of (batch, case). **Judged A cases**: for the `j`-th judged F case, `j` from 0, with `j mod 5` equal to 0 or 1: the first A case in order of (batch, case) among the simulated batches with the same `M1` that no earlier F case took. It is that F case's partner and its P row uses that F case's `t2` as the gap. An F case that finds none has no partner; the number is reported. Batches 900 and above are never judged.

**Stored cases for K1 and K8**, from batches 900, 901, … of each skeleton world, cases with at most 60,000 events: the first 3 kind-1 F cases of each gap class; further, the first kind-1 F case whose box-0 `n_bg` is under 250 (if none of the 12 is); the first 8 A cases, the `i`-th with the gap of stored F case `i mod 12`; the labels of the first 4 chains and the first 4 far cases. They are stored with every event (time, true magnitude, skeleton flag, parent's index, all marks), `φ`, both backgrounds and pools with their marks and patch draws. The reference reads them and draws nothing.
K1 compares: labels; for every world the recorded `k` of every event; and for every stored row the whole variant arrays (4 blinds × 2 references × 6 values × 4 variants), grid combinations `(7 i + 3) mod 384` (F, P) and `(19 i + 5) mod 768` (A, B) for `i` = 0 … 39, and real-time combinations `3 i mod 24` for `i` = 0 … 7. Codes must be equal. Ratios must agree within 10^−6 where the value and the reference use no stepped windows in the study's program, and otherwise within K8's tolerance.

## 4. Files

**Work directory** (not committed): one file a skeleton world and stage, each with a stamp (hash of the code, hash of the plan, seconds of processor time).

- `labels-<skeleton>.npz`: for all simulated cases `batch`, `case`, `kind`, `m1`, `t2`, `m2` (NaN without a follower).
- `rows-<skeleton>.npz`, for judged cases in order: `batch`, `case`, `kind`, `m1`, `t2`, `m2`, `phi`, `n_events`, `partner` (index of the F case, for A cases);
  - `grid_F[case, world, 384]`, `grid_B[case, world, 768]` over the F cases (`grid_B` is −9 for a chain); `grid_A[case, world, 768]`, `grid_P[case, world, 384]` over the A cases: int8 codes;
  - `nk_F[case, world, blind, precut]`, `nk_P[…]`, `nk_A[case, world, blind, precut, period]`, `nk_B[…]`: int32 `n_kept`; `pool[case, world, box, windows]`: whether the reference came from the pool;
  - `var_F`, `var_P`, `var_A`, `var_B` `[case, world, blind, reference, value, variant]`: int8 codes, and `rat_*` of the same shape: float32 ratios (NaN without a value); `nkc_*[case, world, blind]`: `n_kept` after the careful cut;
  - `rt_F[case, world, 24]`, `rt_A[case, world, 24]`: int8 codes (−9 for an F case whose follower comes at or before the reading time); `rtk_*[case, world, blind, time]`: `n_kept`;
  - `fn_F[case, world, blind]`, `fn_A[…]`: the number at or above `Mc` of the `all` sample (margin 0, windows 0, `plus`, period 0); `refn[case, world, box]`: the same for the pool sample when the pool was used, else 0.
- `k1-<skeleton>.npz`: the stored cases of § 3 and the study's values for them.

**Committed**: the evidence file `docs/evidence/traffic_light_null.json`, and beside the plan `counts.npz` (counts of codes by skeleton, world, row, gap class, size class and combination) and `named.npz` (for every judged case the codes, size classes, gap class and pool flags of the named settings in both readings and all variants: enough to recompute every headline number and its limits). If `named.npz` would exceed 10 MB it is left out and said.

The evidence file has `"synthetic": true`, the stamp, processor hours, `"marks"`, `"words"`, `"flat"` and `"limits"`.

## 5. Flat keys

Both programs write `{"key": value}`; the reference writes `recount.json` from `rows-*.npz`. `<S>` a skeleton world, `<W>` a catalogue world, `<set>` one of `K`, `R`, `A`, `<rv>` a reference and value as `text:mean`, `<var>` one of `plain`, `check`, `careful`, `careful+check`, `<cls>` one of `full`, `small`, `mid`, `big`, `all`, `box`, `pool` (the last two among `full`).

- `<S>|cases|<kind>`; `<S>|judged|F`, `|A`, `|B`, `|P`; `<S>|unpaired`.
- **Shares**: `<S>|<W>|<set>|<rv>|<var>|<row>|<cls>|<stat>`. `<row>` is `F`, `F0` … `F3`, `P`, `P0` … `P3`, `A`, `B` or `M`; an F or P row uses the setting's first-event blind, an A or B row its mainshock blind. `<stat>`: `red`, `yellow`, `green` (shares among rows of the class with a value), `n` (their number), `usable` (that number over the judged rows of that kind). `M` pools A and B: `share_M = (25 share_A + 2 share_B)/27`, `n` that of A.
- **Differences**: `d|W1|` + a share key (the share minus the same in `W1`); `d|FP|<S>|<W>|<set>|<rv>|<var>|<g>|red` for gap class `g` and `all` (red share of F minus red share of P, class `full`); `d|PA|<S>|<W>|<set>|<rv>|<var>|red` (P, all gaps, minus A at the setting's mainshock blind, value `all`, class `full`).
- **Table**, class `full`, `<rd>` a reading (`program` or `text`, which fixes the values of F and of M rows): `<S>|<W>|<set>|<rd>|<var>|acc` `= (2 r_F + 27 g_M) / (2 (r_F + g_F) + 27 (g_M + r_M))`; `|bacc` `= ½ (r_F/(r_F + g_F) + g_M/(g_M + r_M))`; `|acc_strict` `= (2 r_F + 27 g_M)/29`; `|bacc_strict` `= ½ (r_F + g_M)`. A zero denominator gives null. `published|acc` and the like hold the figures of plan § 2, and `knownothing|acc` 19/21.
- `PF|<S>|<W>|<rd>|<var>` = (red share of `F1` under `K`) × (red share of `F3` under `A`), class `full`. `PFany|<S>|<W>|<set>|<rd>|<var>` = (red share of `F`)².
- `PM|<S>|<W>|<blind>|<rv>|<var>`, `<blind>` `1d` or `2d` (mainshock blind 0 or 1): the probability that 25 independent rows with the A shares and 2 with the B shares (class `full`) hold at least 18 green and at most 1 red; by exact enumeration.
- `Ptable|<S>|<W>|<rd>|<var>` = `PF` × `PM` at `2d` with the reading's reference and M value.
- `dep|<S>|<W>|<rd>`: over kind-1 cases with a value (class `full`, plain) in both the F row under `K` and the B row at `2d`: share (F red and B green) minus the product of the two shares.
- `range|<S>|<W>|F|red|min`, `|median`, `|max`, `|count`, and the same for `M|green` and `M|red`: over the grid combinations that have at least 100 rows with a value in class `full` (for M: 100 A rows and 30 B rows); `|count` is how many.
- **Arm X**, class `all`, plain: `X|kind|<S>|<W>|<rd>|F|red`: share of F rows, among those with a value under any of the four blinds, that are red under any. `X|kind|…|M|green`: likewise green under any (A and B pooled as above). `X|unkind|…|F|red`: red under every blind that gives a value. `X|unkind|…|M|green`: green under every one. `X|unkind|…|M|red`: red under any.
- **Real time**, class `full`: `rt|<S>|<W>|<R>|F|red`, `|F|n`, `|M|red`, `|M|n`; `|psi` `= ((x_F + ½)(n_M − x_M + ½)) / ((n_F − x_F + ½)(x_M + ½))` with `x` the red and `n` the rows with a value; `|coloured|F`, `|coloured|M` (share not yellow). `rt|<S>|ratio|<time>`: A cases over F cases whose follower comes after the reading time, among all simulated cases. `<R>` as `b<blind>t<time>m<margin>v<value>` with the indices of § 1.
- **Power**: `power|<k>|<psi>|<h>|<f>|<n>` with `<k>` 19 or 30, `<psi>` in 1, 2, 3, 5, 10, `<h>` in 0.9, 0.75, 0.5, `<f>` in 0.04, 0.1, 0.2, `n` in 1 to 20, 25, 30, 40, 50, 75, 100, 150, 200. A table of `x` red among `n` and `y` red among `k n` rejects when the upper tail from `x` of Fisher's noncentral hypergeometric distribution (population `(k + 1) n`, `n` marked, `x + y` drawn, odds `psi`) is at most 0.025; it may be computed directly from logarithms of binomial coefficients. The power sums `Binomial(x; n, h) · Binomial(y; k n, f)` over rejecting tables, `y` between the 10^−10 and 1 − 10^−10 quantiles. `need|<k>|<psi>|<h>|<f>`: the smallest listed `n` with power at least 0.80, or 0.
- `needM|<g1>|<g0>`, `<g1>` in 0.46, 18/27 (written `0.667`), 0.8 and `<g0>` in 0.1, 0.2, 0.3, 0.4, 0.5: the smallest `n` up to 500 for which the exact one-sided binomial test of "green share at most `g0`" at 0.025 has power at least 0.80 at `g1`, or 0.
- `fdist|<S>|<set>|red`, `|green`: over `W1` rows of class `pool` with a value (F rows, `text:all`, plain), the mean probability that an F variable with `2 refn` and `2 fn` degrees of freedom is at most 0.9, and at least 1.1; beside the shares themselves.
- `linearity|<S>|<W>|removed`: share of rows with a value under plain (`K`, `text:all`, F and A pooled, class `full`) that have none under check.

**Limits.** 1,000 resamples for each skeleton world, `default_rng(SeedSequence([20270101, 112, 99, world]))`: one multinomial draw of weights over its judged F cases (total: their number), then one over its judged A cases; the same weights for every catalogue world, setting, variant and row (a B row moves with its F case, a P row with its A case). Every keyed statistic above except `range`, `power`, `need`, `needM`, `fdist` and `rt|…|ratio` is recomputed with the weights; the limits are the 2.5 and 97.5 percentiles (linear interpolation). `"limits"` holds `[low, high]` under the same key. The reference checks them with its own seed, within resampling error.

**Words** (plan § 9), for `PF`, `PM` and `Ptable`: from the limits; "too few rows" if any share behind the number has under 100 rows with a value (for B rows 30).

**Tolerances of K5**: counts equal; shares, probabilities and powers within 10^−9 relative or 10^−12 absolute.

**Made-up shares for K6** (A green, A red, B green, B red): (0.70, 0.02, 0.50, 0.10); (0.55, 0.05, 0.90, 0.00); (0.80, 0.01, 0.20, 0.30). Full enumeration over the 3^27 outcomes by counts must equal the formula within 10^−12.

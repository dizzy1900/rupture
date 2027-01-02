# The file of stored cases that both programs read

Written 2027-01-01, before any code, as an addition to [formats.md](formats.md) § 3 and § 4, which it does not change. It fixes the names inside `k1-<skeleton>.npz`, so that the slow reference can be written without seeing the study's program. SYNTHETIC.

The study's program writes one file for each skeleton world, from batches 900 and above. The reference reads it, draws nothing, and writes `check.json`.

## Cases

`C` cases in this order: the stored F cases (12 or 13), then the 8 A cases, then 4 chains and 4 far cases (fewer if the batches hold fewer). The last eight are **label-only**: they carry skeleton events and no small events, backgrounds or values.

| Name | Shape | Meaning |
|---|---|---|
| `batch`, `case` | `[C]` | where the case was drawn |
| `kind` | `[C]` | the study's label: 0 A, 1 F, 2 chain, 3 far |
| `label_only` | `[C]` bool | |
| `m1`, `phi` | `[C]` | |
| `t2`, `m2` | `[C]` | the study's follower (NaN without one) |
| `gap` | `[C]` | for an F case its `t2`; for a stored A case the gap its P row uses; NaN for label-only cases |

## Events

All events of all cases in one run of arrays, case after case; `ev_off[C + 1]` gives where each case starts. Within a case: skeleton events in order of time (the first earthquake is the first, at time 0), then small events in the order drawn.

| Name | Meaning |
|---|---|
| `ev_t` | time in days |
| `ev_skel` | bool: a skeleton event |
| `ev_m` | skeleton events: the drawn magnitude. Small events: NaN |
| `ev_dist` | skeleton events: km from the first earthquake. Small events: NaN |
| `ev_u` | small events: the magnitude mark. Skeleton events: NaN |
| `ev_keep` | skeleton events: the keep mark (kept in samples if below `phi`). Small events: 0 |
| `ev_det`, `ev_err`, `ev_patch` | the detection, error and patch marks |

## Backgrounds, pools and patches

For every case that is not label-only and for box 0 and box 1:

| Name | Shape | Meaning |
|---|---|---|
| `bg_n` | `[C, 2]` | `n_bg` (0 for label-only cases) |
| `bg_u`, `bg_det`, `bg_err`, `bg_patch` | one run, in order of (case, box) | the magnitude, detection, error and patch marks of the background events, in the order drawn |
| `pool_u`, `pool_det`, `pool_err` | `[C, 2, 2000]` | the same for the pool (it has no patch mark) |
| `Z` | `[C, 2, 4]` | the patches' normal draws |
| `Zr` | `[C, 2]` | the pool's normal draw |
| `wu`, `wv` | `[C, 2, 4]` | the weights `u` (background) and `v` (after), each summing to 1 |

## The study's own values, to be compared

`W` = 11 catalogue worlds in the order of formats.md § 1.

| Name | Shape | Meaning |
|---|---|---|
| `k_ev` | `[W, number of events]` int16 | the reported magnitude in tenths of every event in each world; −1 if not recorded or dropped. Skeleton events always have their value |
| `k_bg` | `[W, number of background events]` int16 | the same for the background events |
| `k_pool` | `[W, C, 2, 2000]` int16 | the same for the pools |
| `var_F`, `var_B`, `var_A`, `var_P` | `[C, W, 4, 2, 6, 4]` int8 | codes over blind × reference × value × variant; −9 where the case has no such row |
| `rat_F`, `rat_B`, `rat_A`, `rat_P` | the same, float32 | ratios, NaN without a value |
| `grid_F`, `grid_P` | `[C, W, 40]` int8 | codes at grid indices `(7 i + 3) mod 384` |
| `grid_A`, `grid_B` | `[C, W, 40]` int8 | codes at grid indices `(19 i + 5) mod 768` |
| `rt` | `[C, W, 8]` int8 | codes at real-time indices `3 i mod 24`, every stored case read as a first event; −9 for an F case whose follower comes at or before the reading time |
| `stepped_*` | same shapes as `var_*`, `grid_*`, `rt`, bool | true where the study's value or its reference used stepped windows, so that K8's tolerance applies and not 10^−6 |

`check.json`, written by the reference: for each skeleton world the number of labels, recorded magnitudes, codes and ratios compared and the number that differ, by world and by row kind; the largest difference of a ratio among exact rows; for stepped rows the share within 0.01 (mark K8) and the share of equal codes; the number of compared rows with a value in each world; and `"passed"` for K1 and for K8.

A row whose colour differs only because a stepped ratio lies within 0.01 of a limit is counted under K8, not K1.

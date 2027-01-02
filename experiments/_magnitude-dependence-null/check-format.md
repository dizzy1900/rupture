# The stored check cases: file layout

Written 2027-01-01 after the plan and before any code, so that the study's program and the slow reference can be written apart. It adds nothing to [formats.md](formats.md) § 7 but names: which arrays `check.npz` holds and what an "answers" file looks like. SYNTHETIC; every catalogue here is at index 900, which is never judged.

## `check.npz`

Nine cases. Eight on the shortened clock (`T_fit` = 550, `T_end` = 800), drawn with a background of **1.0** a day and, for family R, `α_R` = **1.6**: `A1`, `A3`, `A6`, `A7`, `R2b`, `R5`, `PA39`, `PR39b`. One on the full clock with a background of 3.40: `A1full`.

For a shortened case `w`, arrays over **every event of the process** from day −600, in order of time (fillers included, in that one order):

| Key | Type | Meaning |
|---|---|---|
| `w/t`, `w/x`, `w/y` | float64 | time in days, place in km |
| `w/u` | float64 | true magnitude |
| `w/parent` | int64 | position of the parent in these arrays, −1 for none |
| `w/kind` | int8 | 0 background, 1 offspring, 2 swarm, 3 filler |
| `w/state` | int8 | reporting state of the event's cell at its time; −1 where the world has none |
| `w/det_mark`, `w/err_mark` | float64 | the event's uniform detection mark and standard normal error mark |
| `w/detected` | bool | |
| `w/k` | int64 | reported magnitude as an integer number of `Δ` |
| `w/kept` | bool | detected, `k` at or above the cut, and `t ≥ 0` |
| `w/fit_occ` | float64[5] | arm F's fitted `K, α, c, p, d` |
| `w/fit_m` | float64[40] | arm F's fitted cell rates, events a day |
| `w/meta` | str | JSON: `world`, `K`, `alpha`, `c`, `p`, `d`, `background`, `cell_shares` (40), `t_fit`, `t_end`, `bin` (`Δ`), `detection` (`[A, B, σ]` or null), `error_sd` (0 or 0.1), `has_state`, `planted` (`[β_a, δ, β_background]` or null) |
| `w/study` | str | JSON: the study program's answers, as below |

For `A1full`: `t`, `x`, `y`, `k` of the **kept** events only, `fit_occ`, `fit_m`, `meta`, and `study` = `{"loglik": …, "2B": [η_a, η_b, δ], "SM": [η_a, η_b, g], "SEP": [η_a, η_b], "G_SM": …, "G_SEP": …}` for arm F under `C0`, all pairs, unpruned.

## An answers file

JSON. **Targets** are the kept events with `t ≥ 300`, in order of time; a target's *position* is its place in that list. All numbers unpruned unless a key says `pruned`.

    {
      "world": "R2b",
      "n_kept": 0, "n_train": 0, "n_test": 0,
      "beta_tilde": [40 numbers],
      "occ_loglik": 0.0,                       // arm F, all pairs, at fit_occ and fit_m
      "observation": {"detected": n_true, "kept": n_true},
      "arms": {
        "F": {
          "w0":   [one per target],            // background weight
          "wmax": [one per target],            // largest source weight, 0 if none
          "wsq":  [one per target],            // sum of squared source weights
          "cuts": {
            "C0": {
              "n_train": 0,                    // eligible training targets
              "test": [positions],             // eligible test targets
              "C_k":  [one per eligible test target],   // threshold, in units of Δ
              "fit": {
                "free": {"2B": [η_a, η_b, δ], "SM": [η_a, η_b, g], "SEP": [η_a, η_b],
                         "G_SM": 0.0, "G_SEP": 0.0, "G_S0": 0.0},
                "pos":  {same keys},
                "fine": {same keys}            // A4 and R5 only, C0 only
              },
              "at_study_fit": {                // at the study program's `fit.free` parameters
                "d_sm":  [one per eligible test target],
                "d_sep": [one per eligible test target],
                "G_SM": 0.0, "G_SEP": 0.0, "G_S0": 0.0,
                "SE_SM": 0.0, "L": 0,
                "shift_loss": [down, up],
                "classes": {"near": [G_SM, n], "hour": [G_SM, n], "later": [G_SM, n]}   // C0 only
              },
              "pruned": {"G_SM": 0.0, "G_SEP": 0.0}    // study program only
            },
            "C1": {…}, "C2": {…}, "C3a": {…}, "C3b": {…}
          }
        },
        "O": {…},                              // A1 and PA39 only; cut C0 only
        "T": {"cuts": {"C0": {"fit": {"free": {…}}}}}
      }
    }

`C2` has no `fit` of its own: its `at_study_fit` uses the study's `C0` parameters. In the study program's own answers, `at_study_fit` is at its own parameters. The reference reads the study's parameters from `w/study` and nothing else from it until it compares.

## The comparison

A third, short program reads `check.npz` and the reference's answers and prints, for each case and each quantity of formats.md § 7, the largest difference and whether it is inside the tolerance. It also checks that the reference reproduces `detected`, `k` and `kept` from `u`, the marks and the state, and that moving each of the five fitted constants by 1 % up or down, cell rates held, does not raise `occ_loglik` by more than 0.02.

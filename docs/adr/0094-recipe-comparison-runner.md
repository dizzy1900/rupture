# ADR-0094 — A runner that compares baseline recipes on calculated counts, and refuses what was not registered

- **Status:** proposed
- **Date:** 2026-12-30 (UTC)
- **For:** the draft run of [ADR-0090](0090-era-aligned-v2.md) (`era-aligned-v2` against version 1 and the published recipe)
- **Uses:** [ADR-0077](0077-etas-expected-counts.md) (calculated counts), [ADR-0089](0089-calculated-comparison-runs.md) (declared field by field, described and not judged),
  [ADR-0087](0087-one-background-law.md) (the background law), [ADR-0082](0082-inference-under-clustering.md) (no intervals), [ADR-0056](0056-preregistration-by-git-ancestry.md) (registration)
- **Code:** `src/rupture/pipelines/recipe_comparison.py`, `recipe_comparison_run.py`, `src/rupture/commands/recipe_comparison.py`; `rupture evaluate recipes` and `rupture evaluate recipe-inputs`
- **Evidence:** the tests, whose marks were committed in `cd32467` before the code ([plan](../../experiments/_drafts/era-aligned-v2-runner-plan.md)), and `reports/repaired-baseline-v2/synthetic-runner-cost.json`. **All SYNTHETIC**
- **What has run:** SYNTHETIC catalogues only. Nothing is registered, and no real catalogue was opened, fitted or scored.

## Decision (proposed)

1. **A registration declares the run in a block, `recipe_run`**: catalogue hashes; for each part its cutoff, windows and pairs; for each arm its recipe, recipe hash, Mc, T0 and committed fit;
   for each magnitude tail the largest magnitude and both branching ceilings; the background law; every numerical setting; a processor ceiling; the judging rule. **No field has a default.** The
   runner compares each with what it would run, and refuses any other value. **The tails, the ceilings, the background law, the processor ceiling and the prose are the owner's choices:** a legal value there is run or copied as
   declared, so a wrong one is not caught. A tail's largest magnitude has to be the centre of a 0.1 bin above the lowest target.
2. **A refusal stops the whole run and writes no result.** This covers a law at or above its ceiling, a window the calculation refuses, and any failed mark G1 to G6. No window is dropped and nothing falls back to
   simulation. Only one thing is reported as null: a target where a forecast's rate is zero. That window is named, and every total that holds it is null.
3. **No target is read until every forecast of the run is stored.** Each difference is split into a count and a conditional term, and the latter into place and magnitude. Each total is given again without its largest
   window and without its largest sequence block, by absolute size. There is no interval, p-value or verdict: these fields are null. The judging rule is copied and not applied.
4. **The checks of [ADR-0095](0095-refuse-metrics-that-reward-no-skill.md) apply to this block as to the others.** The block fixes the scorer, so `primary_metric` is refused beside it. Its judging rule is read for refused metrics like the other prose, a missing
   baseline is refused, and so is a refused metric in the result. No name was added to `FROZEN_WITHOUT_A_METRIC`.
5. **Both alarms of ADR-0090 stand with every fit and every pair.** An absent alarm is worded as weak evidence.
6. **Stages carry hashes** of the code (the whole package and its numerical libraries), the plan and the inputs, and of their own name, record and arrays. A stage from another code, plan or input is refused. So is one that was altered, or put in another's place. The result is written once.
7. **Version 1's classes refuse a version 2 recipe**, which closes the gap ADR-0090 names. `switches` moved from the shared base class to version 1's recipe, and reading it from a version 2 recipe raises an error.
   This changes the hash of a version 2 recipe. None was stored anywhere.

## What was checked

| Mark | Result (SYNTHETIC unless said) |
|---|---|
| T1 recount by another route, within 1e-7 nats | holds for all 16 pair, tail and window differences under uniform parents, and for 2 under smoothed ones. It first failed by 0.0012 nats because of an error in the recount; the plan has the account |
| T2 a resumed run | the same bytes, after stops inside a fit, after it, among the windows and before scoring |
| T3 no look-ahead | bit-identical in all five arms and both tails under uniform parents, and in one tail of versions 1 and 2 under smoothed ones |
| T4 version 1 | recipes, fits, calculated and simulated grids and sequence blocks bit-identical to `763c47d`, also on the committed California slice |
| T5 refusals | each refusal of the two runner modules fires in a test, except one that cannot be reached. Some are fired on the function that holds them; a test then shows for each step of a run that a refusal there ends the command and leaves no result |
| T6 no rows | no event id, origin time or coordinate in any file written |

In these runs version 2's parameters equalled version 1's exactly, and the background totals and triggered counts agreed to 5e-16.

## Cost of the real run

Estimated from one window, the last of each part, with the real regions and committed parameters but **invented** histories: 1,000 events for Nepal and 1,500 for Türkiye. The 2022 fits had at most 866 and 428. Türkiye's
history grows a lot in 2023; by how much was not looked up. Its cost rose from 13.8 s to 22.2 s a window between 500 and 1,500 events.

| | windows | uniform parents | smoothed parents |
|---|---|---|---|
| Nepal P1 | 55 | 19.0 s each, 0.29 h | 96.4 s each, 1.47 h |
| Nepal P2 | 85 | 12.1 s each, 0.29 h | 57.9 s each, 1.37 h |
| Türkiye P1 | 55 | 22.2 s each, 0.34 h | 70.6 s each, 1.08 h |
| **All** | | **0.9 processor hours** | **3.9 processor hours** |

Version 2's five fits add about two minutes: the same fits of version 1 took 99 s together (`runtime_s` in their committed `fit_result.json`). Memory peaked at 0.3 to 0.4 GB. Wall time was 1.1 to 1.4 times processor time on this busy machine. One window was timed once in each cell, so allow for a factor of about 1.5.

## For the owner to decide

- **The unbounded tail refuses the Türkiye run at a ceiling of 1.0**: the published 2022 fit has a branching ratio of 1.044 there, and 0.853 at a largest magnitude of 8.0. Leave the tail out for Türkiye, or declare a higher ceiling for it.
- The other open fields of [the two drafts](../../experiments/_drafts/era-aligned-v2/README.md). The drafts name the smoothed background law, after ADR-0096, and are not approved.

## Not covered

- Real data. The registered hashes, the committed fits against the real catalogue (G1 to G3) and the real cost are met for the first time in the real run.
- **G2 and G4 are not equally strict, and G4 can stop a run that G2 passed.** G2 allows the refitted parameters to differ from version 1's by 1e-6. G4 allows 1e-9 in the background total, which a difference of about 4e-10 in `log10_mu`
  exceeds, and **under smoothed parents, which the drafts name, it asks for equal parameters**. On SYNTHETIC catalogues, fitted twice on one machine, the difference was exactly 0. The committed fits used the same form of the EM steps (`optimisation_step` in each file), but may come from another machine or library version. If the run stops there and the
  gap is of the size G2 allows, it is probably a numerical difference between two fits. The owner judges that, as the design draft says. The marks were not changed.
- The recount shares `expected_triggered_counts`, the region's lattice and its polygon with the runner. The first has its own checks (ADR-0077).
- The processor ceiling is checked before each fit and window, so the last one can overrun it. Its counter is a plain file in the work directory, and deleting that resets it.
- Earthquakes without an Mw are counted in the result and not scored.
- The recount ran on every window under uniform parents, and on one window and tail under smoothed ones. The resume check ran under uniform ones. Under smoothed ones, triggered counts may differ between versions 1 and 2 by design, so the runner holds only sources, parameters and the background total equal.
- The runner does not know whether a declared ceiling, law or judging rule is wise.
- Moving a half-finished run. Hashes bind it to one machine type and one set of library versions.

## Alternatives rejected

- **Extend `repaired_compare`.** It simulates, and its windows end in 2021 on purpose. Its published results rest on it as it is.
- **Report a refused arm as null and go on.** Which arm is refused depends on its parameters, and the table would then compare what is left. ADR-0089 stops for the same reason.
- **Default to a background law.** The choice changes every arm. The owner adopted the smoothed law for new forecasts only ([ADR-0096](0096-new-forecasts-calculated-one-law.md)), and says there that a score on real windows names its law in its registration.

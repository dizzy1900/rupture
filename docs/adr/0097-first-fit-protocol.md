# ADR-0097: The protocol for the first fit of E0, E1 and E2 to real rows

- **Status:** proposed
- **Date:** 2026-12-31 (UTC)
- **For:** [the forecaster design](../FORECASTER_DESIGN.md) § 6, and what [ADR-0092](0092-background-map-of-e2.md) left open: the starts and a floor for `σ`
- **Uses:** [ADR-0078](0078-recorded-event-log-score.md) and [ADR-0079](0079-magnitude-cap-and-source-weight.md) (the score and its source weight), [ADR-0088](0088-fast-recorded-event-score.md) (the fast pass), [ADR-0091](0091-recorded-event-gradients.md) (derivatives)
- **Code:** `src/rupture/pipelines/recorded_event_fit.py` (starts, bounds, climb), `first_fit_check.py` and `first_fit_order.py` (the synthetic check), `first_fit_run.py` (the runner)
- **Evidence:** [`first_fit_synthetic.json`](../evidence/first_fit_synthetic.json), made by the plan and marks of [`synthetic-plan.md`](../../experiments/_first-fit/synthetic-plan.md). **All SYNTHETIC**
- **What has run:** SYNTHETIC catalogues only. **No model has been fitted to real rows.** Real rows were read to time single passes and to count rows and near-coincident epicentres. No score, derivative or fitted value of them was printed.

E0 is plain ETAS. E1 adds the weight for events a catalogue misses. E2 adds the weight's exponent and a background map. All three are fitted to the recorded-event score.

## What the first fit is for

It answers one question: **do these fits work on real rows?** That is: do they converge, do different starts end at the same place, does anything end on a bound, and what does it cost?

**No result of it may be used to claim any of these:**

- **Forecast skill.** The fit is scored on the rows it was fitted to. That is not a forecast.
- **That one model is better than another.** E2 has three more parameters than E1, and its map is made from the targets themselves. The result file holds no score, so that nobody compares them by accident.
- **Physical values.** On synthetic catalogues E2's fits were biased by up to 5 standard errors (ADR-0092). No uncertainty is computed here.
- **That the settings are right** for another period, region or catalogue.

It is not an experiment on a hypothesis, so it is not registered. A comparison of the models needs a registration of its own.

## Decision (proposed)

1. **Rows.** EarthquakeNPP SCEDC_20, sources from 1981-01-01, targets from 1985-01-01 to 1990-01-01: 23,170 targets. This is the design's D-fit. Rows are read only through `load_before_cut`, cut at 1990-01-01.
   So 1990 to 1998, which the design keeps for choices, stays unread by this fit. A fit of 1985 to 1998 is a later step with its own yes.
2. **Declared, not fitted.** The completeness curve is Helmstetter's. The magnitude law comes from quiet rows of the fitted window, with a largest magnitude of 8.95. Quarry blasts were not looked for and are not removed.
3. **Floors.** `σ` is at least **2 km** and `d` at least **0.1 km²**. The other bounds are those of ADR-0092.
4. **Starts.** They are run in the order below until the two best scores of a model agree within 0.01 nats, or none is left. No start uses a value fitted by another package.
   This departs from design § 6, where E1 starts from the package's ETAS-I fit.
5. **Order of models.** E0, E1, E2. E2's map comes from E1's best fit. E2 is not run if E1's best start failed or ended on a bound other than `d`'s or `τ`'s.
6. **What is reported,** per model: the state below; per start, how far it ended under that model's best, passes, processor time, failure, and parameters on a bound. Parameters only for a settled fit, with the branching ratio under this magnitude law.
7. **What stops it:** no approval; free disk under 4 GB; the processor ceiling; a refusal by the engine. Disk and ceiling are checked between starts. Every finished start is kept.

| State | When | What may be said |
|---|---|---|
| maximum supported by two starts | the two best agree, off every bound but `τ`'s | the parameters, as fitted values with no uncertainty |
| ended on a bound | the best start is on a bound other than `τ`'s | which bound. No parameter value is read |
| not settled | all starts were run and the two best disagree | that, and by how much |
| no fit | every start failed | the reasons |

- **`τ` on its upper bound** means that no taper was found. It is allowed and reported.
- **`σ` or `d` on its floor** means that the fit wanted something sharper than the locations support.
- **A failed or unsettled fit is a result.** It is not repeated with other starts, wider bounds or another window. That needs a new version of this protocol.
- **A branching ratio above 1** is reported as it is. No limit is imposed.

## Why two floors

E2's score has no upper limit when a target shares its epicentre with an event in the map: as `σ` shrinks, it rises by `2 ln 10` per tenfold step for each such target. The same holds for **`d` in all three models**:
`ln 10` per tenfold step for each target with an earlier event at its place. ADR-0092 named the first and not the second.

| Mark, on 8 catalogues with places rounded to 0.01° | Result |
|---|---|
| B1: the score rises without limit as `σ` goes to 0 | **passed**, 8 of 8, within 0.01 % of the expected rise |
| B2: the same for `d` | **passed**, 8 of 8, within 0.01 % |
| B3: a fit without floors ends below both floors, and higher | **failed**, 4 of 8 |
| B4: with floors, `w_b` and `σ` stay close to the fit of unrounded places | **passed**, 8 of 8 rounded and 8 of 8 jittered |

**About B3.** On all 8 the fit without floors ran to the smallest `σ` it was allowed, 1e-6 km, and ended 1,867 to 5,668 nats higher. On only 4 did `d` collapse too. The mark asked for both, so it failed. The danger from `σ` was shown in a fit on all 8, that from `d` on 4.

**Where the values come from.**
- **2 km** is the horizontal error that the [Southern California Earthquake Data Center](https://service.scedc.caltech.edu/ftp/catalogs/SCSN/README) gives its quality B locations. An [older note](https://joffre.gps.caltech.edu/ftp/catalogs/SCEC_DC/README.old) calls qualities before 1990 highly suspect.
- **0.1 km²** is a kernel 0.32 km wide. EarthquakeNPP moves coincident epicentres apart by up to 0.0025°, 0.28 km, so nothing narrower is information.

SCEDC_20 has no exactly coincident rows from 1985 to 1989, because of that step. But 26 % of its rows lie within 0.1 km of another and 84 % within 1 km. The score there has a limit, and it can still reward a map far sharper than the locations.

**What the floors do not repair.** With rounded places the best fit ended on the floor of `d` in 5 of 8 catalogues, and `d` moved by a factor of 0.1 to 1.6. With jittered places, which is what SCEDC_20 has, none ended on it, and `d` moved by a factor of 0.3 to 2.4. **So `d` is not to be read as a distance.**

## The starts

`g`, `p` and `m` use only the number of targets and the magnitude law. `p` and `m` move every parameter of `g`, in opposite directions. `a` is E1's best fit with a map added. `b` is `a` with `τ` set back to 365 days.

**Marks**, judged on 24 catalogues that the choice did not see (24 to 47). A start "misses" if it ends more than 0.01 nats below the best score known, a start from the truth included.

| Model | Chosen (A1) | A2: misses | A3: misses where the two agree | Two agree | Order run | A4: misses | A4: no two agree |
|---|---|---|---|---|---|---|---|
| E0 | `g` `p` | 0 of 24, **passed** | 0, **passed** | 24 | `g` `p` `m` | 0, **passed** | 0 |
| E1 | `g` `m` | 0 of 24, **passed** | 0, **passed** | 24 | `g` `m` `p` | 0, **passed** | 0 |
| E2 | `a` `g` | 0 of 24, **passed** | 0, **passed** | **18** | `a` `g` `b` `m` `p` | 0, **passed** | 0 |

- **For E0 and E1 the start hardly matters here.** All four starts ended together on all 48 catalogues.
- **For E2 it does.** `a`, the design's recipe, stopped too low on 10 of 48, by up to 4.2 nats. Setting `τ` back (`b`) missed 1 of 48.
- **Agreement is not proof.** On catalogue 42 three starts, the one from the truth among them, agreed 0.45 nats below the best. The declared order was not caught there, but the recipe `g` `m` would have been.
- The order was declared after the selection and before the confirmation, because two starts of E2 often disagree. The plan has the account.
- **Many fits have no taper.** `τ` ended on its upper bound in about half the fits of E0 and E1 and a third of E2's. The true `τ` was 100 to 3,000 days, in a window of 1,200.

**Larger catalogues, no mark.** On two, of 3,850 and 3,315 targets, every start of every model ended within 0.01 nats of the others, in 25 to 61 passes. The plan said about 6,000 targets; the draws gave fewer.
Real rows have 23,170, so the passes needed there are a guess.

## Cost

One pass with derivatives on the 23,170 targets takes 23.0 s (E0), 29.2 s (E1) and 32.6 s (E2) of processor time on this busy Mac mini, one thread, at most 0.34 GB.

| Model | Mean passes in the declared order | Most on one catalogue | Processor hours, mean | Processor hours, most |
|---|---|---|---|---|
| E0 | 104 | 209 | 0.7 | 1.3 |
| E1 | 102 | 163 | 0.8 | 1.3 |
| E2 | 122 | 182 | 1.1 | 1.6 |
| **All** | | | **2.6** | **4.3** |

Making E2's map adds 16 s per session that needs it. **The ceiling is 8 processor hours.** If it is reached, what is finished is kept and nothing is read as a result; a higher ceiling is a new plan and needs a new yes.
The synthetic check itself took 4.1 of its 8 processor hours.

## The runner

`python -m rupture.pipelines.first_fit_run plan` prints the plan and its sha256. `fit` reads no row unless `experiments/_first-fit/owner-approval.json` is in git, unchanged, names a person and holds that sha256:

```json
{"approved_by": "<name>", "plan_sha256": "<from the plan command>"}
```

- **No agent writes this file.** It is the owner's yes. The runner can check that it is committed, and not who wrote it.
- **Each start is one stage**, bound to the code, the plan, the data's checksum and the approval. A stopped run goes on from the last finished start. Stages of other code are refused.
- **No file holds a row, a coordinate or the map.** The map is made again from E1's fit when it is needed. The work directory does hold the scores, and is ignored by git.
- **It is not a command of `rupture`,** and no real fit has been made with it. Its tests use synthetic catalogues. Its loader was tried on the real rows once, and only the counts were printed.

## Not covered

- The synthetic catalogues come from E2's own form, with about 1,000 targets and the true curve and magnitude law. Real rows follow none of these forms. **Agreement between starts there is weaker evidence than here.**
- 0 or 1 miss in 24 leaves a miss rate of 12 or 20 % possible.
- Two starts can agree on a lower maximum.
- The floors are judged from published location quality, not estimated. No seismologist has reviewed them.
- Nothing stops a fit inside a start. The largest run past the ceiling is one start of 300 passes, about 3 processor hours for E2. Memory is not watched; it peaked at 0.34 GB in the timings.

## For the owner to decide

1. Whether to accept this protocol and its two floors.
2. Whether to run the fit. That is the approval file above.
3. Whether the fitted parameters are committed afterwards. SCEDC_20 has no grant to share its rows; the result holds none.

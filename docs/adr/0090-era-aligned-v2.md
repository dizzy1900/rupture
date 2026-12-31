# ADR-0090 — `era-aligned-v2`: the early years leave the rate and stay in the map, and nothing else changes

- **Status:** proposed
- **Date:** 2026-12-30 (UTC)
- **Follows:** [ADR-0084](0084-era-aligned-baseline-recipe.md) (version 1, proposed, not for adoption as designed)
- **Relates to:** [ADR-0018](0018-etas-issuance-without-refit.md) (issuance), [ADR-0077](0077-etas-expected-counts.md) (calculated counts),
  [ADR-0080](0080-magnitude-tail-declared-corner.md) (magnitude tail), [ADR-0082](0082-inference-under-clustering.md) (no intervals),
  [ADR-0085](0085-simulation-noise-audit.md) (simulation noise), and ADR-0087 (the background law, proposed in pull request 38)
- **Code:** `src/rupture/pipelines/repaired_v2.py`; the checks are `repaired_v2_rule_check.py`, `repaired_v2_map_check.py` and `repaired_v2_whole_check.py` beside it
- **Evidence:** `reports/repaired-baseline-v2/*.json`, **all SYNTHETIC**. They were added to git after this record: `.gitignore` had hidden them, so the history shows that the marks came before the code, but not when each result was known. Marks: [the plan](../../experiments/_drafts/era-aligned-v2-synthetic-plan.md), committed in `d077711` before any
  of the code
- **Draft of a first real run:** [era-aligned-v2-exploratory](../../experiments/_drafts/era-aligned-v2-exploratory.md)

Nothing real was fitted or scored for this record. No published number, default or version 1 result changes.

## What version 1 got wrong or left open

| | Fault | Committed evidence | Version 2 |
|---|---|---|---|
| 1 | Moving T0 took the early epicentres out of the background map as well as out of the rate | Nepal 2015-2021: -94.4 nats. In the deciding window the map alone costs 56 of 81, and putting the early years back gains 60.7 (`gorkha-window-background.json`) | **repaired** |
| 2 | An early histogram that peaks inside the three lowest bins passes the era test | Türkiye 2015: no T0, though 1976-1995 lacks events at 4.6 and 4.7 (`rule-sensitivity.json`) | tried, **dropped**; an alarm names it |
| 3 | T0 cannot be less than ten years before the cutoff | SYNTHETIC, step five years back: b low by 0.18, against 0.10 for the published recipe (`synthetic-rule.json`) | tried, **dropped**; an alarm names it |
| 4 | A second, milder step is missed in about two thirds of cases | mark A4 (SYNTHETIC) | open |
| 5 | Mc is fragile: adopted in 39 % to 51 % of resampled years in three of four cases | mark C5 | open; the raised arms stay obligatory |
| 6 | Large early sequences no longer inform productivity | Nepal 2015 keeps 2 of 5 events of M 5.95 and above as targets; `a` = 4.68 | open: the price of repair E |
| 7 | The taper time, and so the branching ratio, is not fixed by the events | `taper-profile.json` | open: a property of the package, in the published fits too |
| 8 | The comparison was simulated, with a scatter of 13 nats between seeds in Nepal | mark E2; ADR-0085 | the draft run uses calculated counts |

## Decision (proposed)

1. **`era-aligned-v2` is version 1 with one change.** The long-term map of where background events happen uses **every event at or above Mc in the record before the issue time**, not the targets alone.
   Each is weighted, as before, by its background probability under the fit. Mc, T0, the cut, b, the target floor, the fitted parameters, the
   expected number of background events and every triggered count are version 1's.
2. **Two alarms are written into the recipe and change no number.** `lowest_bin_alarm` is a later T0 the era test accepts on the lowest bin alone. `recent_step_alarm` is a T0
   three to nine years before the cutoff, where version 1 cannot place one, that it accepts when the 30 days after large events are left out. A fit with an alarm set has to be shown with it.
3. **It has a name of its own everywhere, with one gap.** It has its own recipe type, recipe name, recipe hash and model id (`etas-mizrahi-era-aligned-v2`, which is also in every grid's id).
   Neither version loads the other's fit or reads the other's recipe. The parameter hash *is* the same, because the parameters are. The gap: version 1's
   `model_for`, handed a version 2 recipe at run time, would build a version 1 model and issue version 1's map under version 1's id (see Consequences).
4. **Version 1 stays as it was.** Its module gained optional arguments. A test runs the module as it stood at `beb1eab` beside the present one on 12 SYNTHETIC catalogues under all eight switch settings, and
   requires equal bytes and hashes. Its four committed real recipes still give their stored hashes.
5. **It is opt-in.** No command or schedule uses it. Adoption needs the owner and a registered test on unseen windows.

## Evidence (all SYNTHETIC)

### The map

100 catalogues a bed. The background follows a declared density (80 % on random line segments, 20 % even), so a map is compared with the truth and not with a few later events.
The gain is version 2's map over version 1's, in nats per background event, averaged over the true density. Every map is mixed with an even floor, because an issued forecast has one. The larger floor stands for
today's law for descendants; the small one for a law that leaves almost no floor, like the one ADR-0087 proposes.

| Bed | Nepal-like, floor 0.40 / 0.01 | Türkiye-like, floor 0.40 / 0.01 | Mark |
|---|---|---|---|
| early years incomplete (the fault) | +0.058 / +0.225 | +0.081 / +0.331 | at least +0.05 / above 0: **pass** |
| no incomplete years | +0.015 / +0.060 | +0.009 / +0.030 | at least -0.01: **pass** |
| early epicentres 25 km wrong on each axis | +0.026 / +0.217 | +0.044 / +0.298 | at least -0.02: **pass** |
| 90 % of early events missing in one half | +0.029 / +0.114 | +0.035 / +0.151 | at least -0.02: **pass** |
| early background somewhere else entirely | **-0.066** / +0.041 | **-0.054** / +0.086 | none; a stated limit |

The standard error of a mean is at most 0.006 at the larger floor and 0.027 at the smaller. In the fault beds the gain is positive in at least 97 of 100 catalogues. In the clean ones it is positive in at least 78 of 100 at the larger floor, and the worst loses 0.012 there and 0.018 at the smaller. A second seed gives +0.053 and +0.072 at the larger floor, so the Nepal-like bed passes its first mark narrowly.
**If activity really moved between the eras, version 2 is worse than version 1 today.** A map of the past always assumes that it did not.

On the real Gorkha window the gain was 60.7 nats on 66 events, about 0.9 an event, **for the map alone, with no floor and no triggered events**. An issued
forecast has both, so its gain is unknown and probably smaller. Those are aftershocks of one sequence, and the case the idea came from. It should not be expected elsewhere.

### The era tests that were dropped

400 catalogues a bed, two cutoffs. Marks were judged on the first seed. The second seed was run for the whole of version 2 and shows how firm each verdict is.

| Change | Helps? | Harm | First seed | Second seed |
|---|---|---|---|---|
| **L** lowest bin alone | barely: incomplete eras admitted in 47 % instead of 51 % (at most 38 % asked); b and rate errors a little larger | false splits in 10.25 % of one clean bed (limit 10 %) | fails L1, L2, N1 | fails L1, L2 |
| **R1** T0 up to 3 years before the cutoff | yes: mean b error from -0.139 to -0.004 | loses a large sequence in up to 10 % of catalogues; RMS b error up to 1.46 times on clean beds and 1.53 on old faults | fails N1 to N4 | fails N1 to N3 |
| **R2** the same, 30 days after large events left out | yes: -0.139 to -0.003 | RMS b error up to 1.51 times on a clean bed and 1.48 on an old fault (limit 1.10) | fails N2, N4 | **passes** all its rule marks |

The pairs of L with R1 and with R2 were computed too, though the plan asked for a pair only if both parts passed. On the first seed they fail N1 to N4, and N1, N2 and N4. Mark N1 was applied to the beds with a
sequence as well as to the plain ones; that decides only R1's N1, and no verdict.

**R2 is a close call and not a clear failure.** Its harm comes from the rare catalogue where chance picks an era of about 50 events, and b is then far off. Such catalogues turned up on the first seed and hardly on the second. Over
both seeds together the worst ratios are 1.32 and 1.29, still over the limit. It stays dropped, because the plan judged on the first seed and taking the kinder one would be choosing the result. The fit marks the plan set for it (F1 to F3) were not run.
It is the first candidate for a later version, with a larger minimum of events after the split. That idea came from these results and would need new marks and a new seed.

The same test on real data at Mc 4.4 in Nepal might have cut the 2015 Gorkha sequence from the 2022 fit. That is the harm the sequence beds look for.

### The two alarms

Added after those results, so no mark applies. Measured on the second seed, raised after version 1's rule has finished:

| Bed | Lowest-bin alarm | Recent-step alarm |
|---|---|---|
| no step, with or without a sequence (false alarms) | 0.3 % to 4.8 % | 0 % to 1.3 % |
| step 0.2 to 0.3 above, more than ten years back | 5 % to 10 % | 0 % to 0.5 % |
| step 5 to 7 years back | 0.5 % to 2.5 % | 55 % to 78 % |

So the recent-step alarm sees most late steps. **The lowest-bin alarm misses nine small steps in ten**: silence from it means nothing. It is kept because it is
raised on Türkiye 2015 and Nepal 2022, which is known from version 1's evidence.

### The whole

With the second seed version 1's rule keeps marks N1 to N4, A1, A2 and A3, and on all 32 recovery catalogues the two versions decide the same inputs. So
version 1's recovery of b, branching ratio and background rate (D1 to D4, D7) stands for both. This is close to a formality: with the era tests dropped, version 2's rule *is* version 1's. Mark A4 (late and double steps) fails again, as it did for version 1.

### What changed after the marks were set

- A catalogue that the rule refuses is counted and redrawn in the map check. The first run had none and the second had one; before the change the run stopped there. The first run's numbers do not depend on it.
- The alarms, as above. The recent-step alarm first searched older years too, so it could name a start that is no recent step. A reviewer found this. It was corrected and the second-seed check run again from the start; every other number in it came out the same.
- The map marks were also run on the second seed, which the plan did not ask for.

## How it depends on the background law

Which law places the *parents* of background descendants is the owner's open decision (ADR-0087). This record does not settle it. Version 2 works under either, without a change to its code: ADR-0087's smoothed option
places parents by the same weights that version 2 widens. The dependence is this:

- **Under today's law** (even parents) the descendants give every cell a floor. It hides part of version 1's fault and part of version 2's gain.
- **Under the smoothed law** the floor nearly goes, and the map decides more. On these beds the gain of version 2 is then about four times larger in the fault beds, and version 1's narrow map would cost more in places where only early events are known. The floor of 0.01 is a stand-in: the option was
  not run here, and it would move the descendants by the same map, which this check leaves out.
- **So the two should be decided in order: the law first.** A real run under one law does not carry over to the other. The draft fixed today's law. For any other it has to be changed, committed and approved again before the run. *Note, 2026-12-31: it was changed to the smoothed law after [ADR-0096](0096-new-forecasts-calculated-one-law.md), and nobody has approved it yet.*
- If the owner chose an even background *throughout*, there would be no map and version 2 would be identical to version 1.

## Options

| Option | For | Against |
|---|---|---|
| **A. Approve one exploratory run of version 2** (recommended) | one change, whose effect is isolated; the map passed every mark; the fit is known | faults 2 to 7 stay; the windows are old, so it can stop version 2 but not adopt it |
| B. Accept the design and wait for unseen windows | the only route to a claim | 30-day windows are few and quiet, so it takes years |
| C. Also take R2 | repairs the late step | it failed its marks |
| D. Stop, and keep the published baselines | no cost | their three faults are established (ADR-0084), and every model here is judged against them |

**Recommendation: A, after the background law is decided.** Reject it if a result that cannot adopt anything is not worth another look at these windows. That is a fair reason.

## What a real run needs from the owner

1. **A yes to the draft**, or changes to it. It is one run: 55 windows from 2022-01-01 in both regions, and 85 from 2015 in Nepal.
2. **The two private catalogues**, on the original machine, with the event hashes in the draft. They have no backup. They must not be rebuilt, and their rows stay out of git.
3. **The background law** (ADR-0087), or a yes to running under today's. *Note, 2026-12-31: the smoothed law was adopted for new forecasts only ([ADR-0096](0096-new-forecasts-calculated-one-law.md)); the draft now names it too, and still needs the owner's yes.*
4. **A yes to calculated counts** for it (ADR-0077, proposed).
5. **Agreement that the result is a description.** No interval has passed calibration (ADR-0082).
6. A runner, which is not written. It needs no permission, but has to be committed and tested on synthetic catalogues first. *Note, 2026-12-30: written and tested on synthetic catalogues, [ADR-0094](0094-recipe-comparison-runner.md).*

## Not tested

- Whether version 2 forecasts better on anything real.
- The two versions as complete forecasts on clustered SYNTHETIC futures: the check scores where background events fall, not aftershocks.
- Background probabilities under fitted parameters. The map check uses the true ones.
- Early years complete in one place and not in another at the same time, beyond the one bed above; location errors other than 25 km.
- Weighting an early event more, because small ones around it are missing. Early background probabilities are also somewhat too high for the same reason.
- The jitter of 0.1°, which is the package's default and narrower than the 25 km location error tried here.
- A tapered magnitude law (ADR-0080).
- The recent-step alarm on real data.
- California.
- **Türkiye at 2015 is not repaired by version 2 either.** The calculated count refuses that fit, so it cannot be scored that way.

## Consequences

- The model class sits in `pipelines` and not beside version 1's in `adapters/forecasting`, because that package was being changed on another branch. It can move later without changing a result.
- mypy refuses a version 2 recipe in version 1's classes. At run time `model_for` would still accept one and label the fit as version 1; the recipe name and hash stored in the fit would then give it away. Closing that needs an edit to the adapter, which was off limits here. *Note, 2026-12-30: closed by [ADR-0094](0094-recipe-comparison-runner.md) in the domain types; version 1's classes now refuse such a recipe.*
- A grid's id holds the model, region, time and horizon only. Forecasts of one model with different largest magnitudes, or with Mc raised by different amounts, share an id and have to be stored apart. This was so before.
- `repaired_rule_check.run_bed` and `repaired_recovery.simulate` gained an optional argument each. Their defaults are what version 1 used.

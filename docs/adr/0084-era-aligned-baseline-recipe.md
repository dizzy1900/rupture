# ADR-0084 — A regional ETAS recipe that decides its own inputs before the cutoff

- **Status:** proposed; **not for adoption as designed** (Decision 4)
- **Date:** 2026-12-24 (UTC)
- **Relates to:** [ADR-0018](0018-etas-issuance-without-refit.md) (issuance), [ADR-0059](0059-reference-baseline-set.md) (baselines);
  [ADR-0080](0080-magnitude-tail-declared-corner.md) (magnitude tail) and
  [ADR-0082](0082-inference-under-clustering.md) (inference under clustering), both proposed
- **Evidence:** [`docs/ETAS_BASELINE_REPAIRED.md`](../ETAS_BASELINE_REPAIRED.md), `reports/repaired-baseline/*.json`

## Context

An audit found three faults in how the Nepal and Türkiye baselines are configured. Reading the
adapter and the `etas` package confirms each.

1. **Early years are fitted as if they were complete.** Both catalogues start in 1976 and their
   small events appear only from the mid-1990s. The fit takes every event since 1978 as a target.
2. **Mc was estimated on the whole catalogue**, to 2026, and then used for fits "at" 2022. That is
   information from after the cutoff, which principle 2 forbids.
3. **The cut and the magnitude law disagree by half a bin.** The adapter keeps `mw >= Mc`; the
   package's law starts at `Mc - 0.05`. Events between the two are missing from the data and
   present in the model, which lowers b.

## Decision

**1. A named recipe, `era-aligned-v1`, beside the published one.** `decide()` in
`pipelines/baseline_recipe.py` returns a frozen `BaselineRecipe` computed only from events before the
cutoff. Its validator refuses a recipe that saw anything at or after it.

| Input | Rule |
|---|---|
| Mc | maximum curvature + 0.2 on the last ten years, then on the chosen era until the two agree (six rounds at most; on a cycle, the highest) |
| T0, first year of targets | the 1 January that best splits the years by the share of events in the lowest three bins. Accepted if the likelihood ratio is at least 7.0 and the early odds are below 0.75 of the late. At least 10 events before, 50 after, and ten years before the cutoff |
| events before T0 | sources, never targets |
| cut | `Mc - 0.05`, on the bin index: the law's own lower edge |
| b | Aki-Utsu from that edge, on the era |
| target threshold | the larger of Mc and the b-stability magnitude; Mc + 0.3 if there is no plateau |
| refusal | fewer than 50 events in the last ten years, or a fullest bin that is also the lowest (a query floor) |

One recipe is frozen per schedule. A maximum magnitude is an argument of issuance and is not part
of the recipe's identity.

**2. The published recipe stays the default and is untouched.** `MizrahiETAS`, `baselines/etas/` and
every published number are as they were. The new classes subclass it in `etas_repaired.py` under
new model ids. With all three repairs off they reproduce the published 2022 parameter hashes.

**3. Nothing published is re-scored.** The windows from 2022-01-01 are spent. This record supports
no claim that the repaired baseline forecasts better. It says the old one is misconfigured.

**4. The recipe is a diagnosis, not yet a replacement.** It should not become the default as it
stands, and it needs a second version before anyone adopts it. Its era test missed an incomplete era
in at least one of four real cases (Türkiye 2015; a later check also flags Nepal 2022). What it does to
the background map is untested beyond one sequence. And with a completeness step five years
before the cutoff it makes b worse than the published recipe does, on synthetic catalogues.

## Consequences

- **It scores worse in Nepal on 2015-2021.** The difference is -94.4 nats on 135 events, exploratory,
  with -91.4 in the six-window Gorkha block. The adapter builds its background map from target
  events only, so moving T0 to 1994 also removed the early epicentres from the map. In the one window
  that decides the total, the map accounts for 56 of 81 nats. This is one sequence and says nothing
  about others. That early years should leave the rate and stay in the map is a hypothesis for a
  second version. It was suggested by the score, so it needs a new name and its own declaration.
- **With a step five years before the cutoff the repair makes b worse.** On SYNTHETIC catalogues with a step five years before the
  cutoff the repaired mean b error is -0.179 (2015) and -0.176 (2022), against -0.104 and -0.105 for the
  published recipe. Within 0.020 holds only with no step or a reachable one, and no burst.
- **The repairs lower Türkiye's productivity; whether either fit is subcritical is not established.** At
  2022 direct offspring within ten years fall from 0.99 to 0.76 per event, or from 0.81 to 0.75 with a
  hard upper magnitude of 8.0. The branching ratio goes from 1.044 to 0.827 (0.853 to 0.816 with the
  bound), but it counts offspring for ever, and its value is set by a taper time that comes from the
  package's optimisation step. The events disfavour that value and set no upper limit: with tau held at
  10^4.5 days the fits are 2.1 and 2.2 nats below their maximum (ratio 1.23 published, 0.94 repaired),
  while the stored ones are 12.5 and 7.5 below. At the maximum both exceed 1, and so do all four Nepal
  fits, so no fit here is shown to be subcritical. On SYNTHETIC catalogues with a true ratio of 0.850, a
  short taper and the same defects, the published recipe gives a median of 1.021 and the repaired one
  0.837. Statements that lean on the 1.044 need a note; `ETAS_BASELINE.md`, `CHALLENGER_NTPP.md` and
  ADR-0029 carry one.
- **The stored `log_likelihood` is not maximised by the stored parameters**, by 6 to 22 nats in the
  eight corner fits. This comes from the package, predates this record and applies to the published fits.
- **Nepal's offspring per event hardly move** (0.68 within ten years at 2022, both recipes). Its b does:
  1.02 to 1.29.
- **Fewer targets, and large sequences lost to the productivity law.** Nepal 2022 has 710 targets instead
  of 761, Türkiye 293 instead of 389. Early events still trigger. But of the events of M 5.95 and
  above, 3 of 5 (Nepal 2015), 3 of 11 (Nepal 2022) and 1 of 6 (Türkiye 2022) are now sources
  only, so their aftershocks no longer inform the fit. In the scored Nepal 2015 fit `a`, `log10_k0` and `rho`
  are then not identified one by one: `a` = 4.68 and `log10_k0` = 5.13 lie far outside their bands. A
  reviewer's separate optimiser is reported to have moved them by up to 0.05 and left the productivity
  exponent alone; that run is not committed, so the reading cannot be checked here.
- **For Türkiye at 2015 the rule failed to exclude an incomplete era.** It returned no T0 at Mc 4.6, while
  1976-1995 holds 16, 21, 25 and 21 events in bins 4.6 to 4.9. A complete catalogue thins out upwards.
  The peak sits inside the three bins the test pools, so the test cannot see it. The first of the
  three faults is still in that fit, which is the one scored. Its Mc also wins the fullest-bin vote by
  one event and appears in 39 % of year resamples, and every fit there at Mc 4.6 or above puts `a` at
  its lower bound with a negative gamma. It should not be trusted.
- **In Türkiye the 2015-2021 difference is not resolved** above simulation noise (+0.7 nats on 29
  events, seed SD 5.4).
- **Three of the four repaired fits need their Mc + 0.1 and + 0.2 arms shown** (mark C5): Mc is
  adopted in 47 % of resamples for Nepal 2022, 39 % for Türkiye 2015, 51 % for Türkiye 2022.
- **Nepal fails the plausibility bands of `validation/etas.py` under every recipe**, the published
  one included. `log10_d` exceeds 2 in all twenty, and `a` exceeds 3.5 in five of the six 2015 fits with
  the era repair on.
- A baseline change moves every comparison made against it. Adopting this recipe means a new
  registration, not a re-scoring.

## What it does not fix

- The catalogue is today's. Magnitudes and locations revised after the cutoff are still in it
  (ADR-0064). The rule avoids later *events*, not later *revisions*.
- Region polygons and the audit itself were made with hindsight. The people who wrote the rule had
  seen these magnitude counts. The form of the test, a step in the share of small events, was chosen
  after seeing them in five-year tables. The designer's first look at the Nepal file also covered its rows
  after 2022: how many events have an Mw, the latest origin time and the counts by conversion type.
  None of that enters the rule.
- The commit order does not show that the rule preceded its real answers. It was run on the real
  catalogues about two hours before `8817415`. The sweep below is the better evidence.
- Completeness still varies inside an era, most of all in the hours after a large event. ETAS-I
  (ADR-0066, ADR-0073) is the tool for that.
- One T0 per region. On SYNTHETIC catalogues with a second, milder step the rule stopped at the
  first one in two thirds of cases. A step less than ten years before the cutoff cannot be
  found. With one five years before it, the rule admits incomplete years in 86 % to 89 % of catalogues,
  and its b is further from the truth than the published recipe's. Other late steps are untested here.
- b estimated above a rising cut is not stable in either region.

## Could the constants have steered the answer?

Each constant was changed alone and the rule run again on the four real cases
(`reports/repaired-baseline/rule-sensitivity.json`, added after the fits).

| Constant, declared | Tried | Mc | T0 |
|---|---|---|---|
| reference years, 10 | 8, 12, 15 | never moves | never moves |
| likelihood-ratio limit, 7.0 | 4, 9, 20, 50 | never moves | never moves |
| odds limit, 0.75 | 0.3, 0.5, 0.9 | never moves | never moves |
| events after, 50 / before, 10 | 30, 100 / 5, 30 | never moves | never moves |
| low bins, 3 | 2, 4, 5 | never moves | one year in Nepal 2015 (2 bins) and Nepal 2022 (5 bins) |
| low bins, 3 | **1** | never moves | Nepal 1993 and 1997, Türkiye 2022 1998, **Türkiye 2015 1991 instead of none** |
| Mc correction, + 0.2 | + 0.1, + 0.3 | moves by 0.1 | up to one year; + 0.1 gives Türkiye 2015 Mc 4.5 from 1996 |

So the likelihood-ratio limit, moved once from 9.0 to 7.0, could not have mattered. Two constants could:
each of them decides whether Türkiye 2015 has a T0. A low band of one bin gives 1991 at Mc 4.6, and a
correction of 0.1 gives 1996 at Mc 4.5. The correction of 0.2 is the published estimator's own; the
width of the low band was this rule's choice.

**For the next version**, commit the rule before its first real run, and add a check that a peak inside
the low band cannot pass. Testing whether the early years' fullest bin lies above Mc - 0.2 will not do: on
SYNTHETIC catalogues with no step it raises a false alarm in 64 % to 72 %. Repeating the era test on the
lowest bin alone does so in 2.8 % to 4.8 %, and catches Türkiye 2015 (ratio 13.7, from 1991). It was
picked knowing that case. It is also raised for Nepal 2022 (ratio 10.8, from 1997), whose era starts in
1995, so either that era is incomplete too or this is one of its false alarms. Which is not known.

## Alternatives considered

- **Raise Mc for all years.** Cheap and safe, but it discards recent small events, which are most of
  the sample, to match the worst years. Not tried here.
- **A completeness curve Mc(t).** Better in principle. It needs ETAS-I with a declared curve and its own
  validation, and the likelihood there is still refused (ADR-0073).
- **Choose T0 by hand from the network's history.** Not reproducible at an arbitrary cutoff, and
  chosen by people who know what came next.
- **Fix the cut inside `MizrahiETAS`.** It would move every published fit without a name for the change.

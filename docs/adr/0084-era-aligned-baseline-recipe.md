# ADR-0084 — A regional ETAS recipe that decides its own inputs before the cutoff

- **Status:** proposed
- **Date:** 2026-12-24 (UTC)
- **Relates to:** [ADR-0018](0018-etas-issuance-without-refit.md) (issuance), [ADR-0059](0059-reference-baseline-set.md) (baselines);
  ADR-0080 (magnitude tail) and ADR-0082 (inference under clustering), both proposed on other branches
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
stands: it drops early years from the background map, and it is unusable for Türkiye at 2015.

## Consequences

- **It scores worse in Nepal on 2015-2021, and one cause is a fault in this recipe.** The difference is
  -94.5 nats on 135 events, exploratory, with -91.3 in the six-window Gorkha block. The adapter
  builds its background map from target events only, so moving T0 to 1994 also removed the early
  epicentres from the map. In the window that decides the result the map alone costs 56.3 nats, and
  putting the early years back gains 60.7. Early years should leave the rate and stay in the map. That
  change was suggested by the score, so it needs a new name and its own declaration.
- **The Türkiye branching ratio above 1 comes from the recipe, on this evidence.** At 2022 it falls
  from 1.044 to 0.827. On SYNTHETIC catalogues with a true value of 0.850 and the same defects,
  the published recipe gives a median of 1.021, and 1 or more in 8 of 16; the repaired one
  gives 0.837. Statements that lean on the 1.044 need a note. With a hard upper magnitude of 8.0
  the change is small: 0.853 to 0.816.
- **Nepal's ratio hardly moves** (0.689 to 0.700 at 2022). Its b does: 1.02 to 1.29.
- **Fewer targets.** Nepal 2022 has 710 instead of 761, Türkiye 293 instead of 389. That is the cost
  of not treating unrecorded events as absent.
- **Türkiye at 2015 has too few events for this rule.** Its Mc of 4.6 wins the fullest-bin vote by one
  event and appears in 39 % of year resamples. Every fit there at Mc 4.6 or above puts `a` at its
  lower bound with a negative gamma. The recipe converges there and should not be trusted.
- **In Türkiye the 2015-2021 difference is not resolved** above simulation noise (+0.7 nats on 29
  events, seed SD 5.4).
- **Three of the four repaired fits need their Mc + 0.1 and + 0.2 arms shown** (mark C5): Mc is
  adopted in 47 % of resamples for Nepal 2022, 39 % for Türkiye 2015, 51 % for Türkiye 2022.
- **Nepal fails the plausibility bands of `validation/etas.py` under every recipe**, the published
  one included, mostly because `log10_d` exceeds 2.
- A baseline change moves every comparison made against it. Adopting this recipe means a new
  registration, not a re-scoring.

## What it does not fix

- The catalogue is today's. Magnitudes and locations revised after the cutoff are still in it
  (ADR-0064). The rule avoids later *events*, not later *revisions*.
- Region polygons and the audit itself were made with hindsight. The people who wrote the rule had
  seen these magnitude counts.
- Completeness still varies inside an era, most of all in the hours after a large event. ETAS-I
  (ADR-0066, ADR-0073) is the tool for that.
- One T0 per region. On SYNTHETIC catalogues with a second, milder step the rule stopped at the
  first one in two thirds of cases. A step less than ten years before the cutoff cannot be
  found: the rule then admits incomplete years in 86 % to 89 % of catalogues.
- b estimated above a rising cut is not stable in either region.

## Alternatives considered

- **Raise Mc for all years.** Cheap and safe, but it discards recent small events, which are most of
  the sample, to match the worst years. Not tried here.
- **A completeness curve Mc(t).** Better in principle. It needs ETAS-I with a declared curve and its own
  validation, and the likelihood there is still refused (ADR-0073).
- **Choose T0 by hand from the network's history.** Not reproducible at an arbitrary cutoff, and
  chosen by people who know what came next.
- **Fix the cut inside `MizrahiETAS`.** It would move every published fit without a name for the change.

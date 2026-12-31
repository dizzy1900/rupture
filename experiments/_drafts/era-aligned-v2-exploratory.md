# DRAFT, UNREGISTERED: the first real run of `era-aligned-v2`

**Not approved, not registered, not run.** It needs the owner's yes. `validate-prereg` ignores this folder.
Design and evidence: [ADR-0090](../../docs/adr/0090-era-aligned-v2.md) (proposed).

**This run can only be exploratory.** Its windows are old: the published ETAS and challenger scores were read on them, and the
idea behind version 2 came from a score on the earlier ones. Whatever comes out describes these windows. It cannot show that
version 2 forecasts better. **No interval, p-value or test is given**, because all are suspended (ADR-0082).

## The question

Does putting the early years back into the background map, and changing nothing else, remove the loss that
version 1 of the repaired baseline showed, on windows where neither repaired version has been scored?

## Data

| | Nepal | Türkiye |
|---|---|---|
| Region | `nepal-himalaya` | `turkiye-eaf` |
| Catalogue (private, on the original machine; built 2026-12-24, 1976-01-01 to 2026-08-01) | event hash `42fc3718…aad5dc` | event hash `04b720fb…12bce2` |

The full hashes are `catalogue_event_hash` in `tests/fixtures/baseline_recipe/provenance.json`. Any other hash stops the run. Rebuilding the
catalogues is not a substitute: providers have revised records since. It is today's vintage, so later revisions of early
events are in it (ADR-0064).

## Parts

| Part | Fit cutoff | Windows (30 days, no refit) | Regions | Role |
|---|---|---|---|---|
| **P1** | 2022-01-01 | 55, from 2022-01-01 to 2026-07-09 | both | the question |
| **P2** | 2015-01-01 | 85, from 2015-01-01 to 2021-12-25 | Nepal only | a consistency check whose answer is mostly known |

**Türkiye at 2015 is left out**, for two reasons known before any run. Version 1 found no T0 there, so version 2 adds only 1976 and 1977 to the
map and tests almost nothing. And the calculated count refuses that fit (`ToleranceError`; a test holds this), whose parameters
ADR-0084 already calls untrustworthy.

## Arms

| Arm | Recipe | Fit |
|---|---|---|
| published | `---` | the committed `published-recipe` fits |
| v1 | `era-aligned-v1` | the committed fits |
| **v2** | `era-aligned-v2` | made again by `EraAlignedV2ETAS`; must equal v1's parameters |
| v1 with Mc + 0.1 (P1 only) | an arm, not a competitor | the committed `EVA+0.1` fits |
| v2 with Mc + 0.1 (P1 only) | an arm, not a competitor | made again; must equal the committed `EVA+0.1` parameters |

The raised arms are required because both 2022 fits adopt their Mc in only 47 % and 51 % of resampled years (mark C5). They are shown beside the result and
change no word below. If v2 minus v1 has the other sign at the raised Mc, the result is reported as *dependent on Mc*.

v2 minus v1 is the effect of the map alone. v2 minus published is the effect of the whole recipe.

## Settings

Every setting not listed is version 1's.

| Setting | Value |
|---|---|
| Mc, T0 (decided already, by version 1) | Nepal 2015: 4.5, 1994. Nepal 2022: 4.4, 1995. Türkiye 2022: 4.3, 1996 |
| Constants of the rule | version 1's, unchanged (`RuleConstants`) |
| Map | every event at or above Mc from the start of the record to the issue time, weighted by its background probability under the fit; jitter 0.1° |
| Expected counts | calculated (ADR-0077), `CalculatedCounts(1.0)`. No simulation, so no seeds and no simulation noise |
| Parents of background descendants | **smoothed**: the same map as the background itself, for every arm. *Changed on 2026-12-31 from uniform, after the owner adopted this law for new forecasts ([ADR-0096](../../docs/adr/0096-new-forecasts-calculated-one-law.md)). Nothing had been run. It is approved with the rest of this draft or not at all.* The published scores used the uniform law, so the published arm here does not reproduce them. The executor does not choose |
| Largest magnitude | 8.5 Nepal, 8.0 Türkiye is primary; no bound is shown beside it |
| Targets | M 4.75 and above (Nepal), 4.65 and above (Türkiye), as bin edges, for every arm |
| Score | joint Poisson log-likelihood on the cell-by-magnitude grid, in nats, with its count, space and magnitude parts |
| Events outside every cell | counted and reported, not scored |
| Sequence block | the window of an M 6 or larger event and the five after it, as `repaired_compare.sequence_blocks` builds it: an event inside a block adds no new one, so blocks do not overlap. The function is extended to these windows and otherwise unchanged |
| Largest window, largest block | the one with the largest **absolute** difference between the two arms compared. A region without a block uses the window only |
| Storage | one file for each window, its arrays named by tail and arm. Grid ids do not tell tails or raised arms apart |

Reported for each part, region, tail and pair of arms: total; per target event; every window; the largest window and the largest block, and
what is left without each; forecast and observed totals; both alarms.

## Marks to pass before any score is computed

| Mark | Threshold |
|---|---|
| G1 | the catalogue hashes are the ones above |
| G2 | v2 decides v1's Mc and T0, and its fits equal the committed v1 and `EVA+0.1` parameters to 1e-6 |
| G3 | the published-recipe, v1 and `EVA+0.1` fits load, and their training slices hash to the stored values |
| G4 | every forecast has the same background total in v1 and v2, and in the two raised arms, to 1e-9, with identical sources and identical fitted parameters. The triggered counts are not compared, because under the smoothed law the descendants of background events move with the map. (Under the uniform law they would have to agree to 1e-9 too) |
| G5 | the latest event in each history precedes its issue time |
| G6 | no calculated count is refused |

A failure stops the run. It is reported, and no score is made by another route.

## What counts as better or worse

Fixed now. "Material" is 0.05 nats per target event, the size ADR-0085 used. These words describe windows and do not carry over to others.

| Word | P1, one region, primary tail and law |
|---|---|
| **better** | the difference is at least +0.05, and is above 0 without its largest sequence block and without its largest window |
| **worse** | the difference is at most -0.05, and is below 0 without its largest sequence block and without its largest window |
| **gain from one sequence** | at least +0.05 in total, but not *better* |
| **loss from one sequence** | at most -0.05 in total, but not *worse* |
| **no material difference** | between -0.05 and +0.05 |

What follows, from the two regions together. Nothing else follows from any other figure. Where the two tables differ, *abandoned* prevails, then *not a candidate*.

| v2 minus v1 (the map) | Consequence |
|---|---|
| *worse* or *loss from one sequence* in either region | version 2 is **not** a candidate; if *worse*, it is abandoned |
| otherwise *better* in at least one region | the map does what it is meant to do on these windows |
| otherwise | **undecided**: the map is kept as a design, and nothing is adopted |

| v2 minus published (the whole recipe) | Consequence |
|---|---|
| *worse* or *loss from one sequence* in either region | version 2 is **not** a candidate for the default |
| otherwise, and the map does what it is meant to do | a **candidate** for a registered test on windows nobody has seen |
| otherwise | **undecided** |

- This run cannot make version 2 the default, whatever it shows.
- P2 changes no consequence. It is reported beside them.

## What would make version 2 be abandoned

1. v2 minus v1 is *worse* in either region. The early years then mislead the map there, as in the "moved" bed.
2. v2 minus published is *worse* in both regions.
3. G2 or G4 fails for a reason that is not a bug: the two versions would then differ in more than the map. The owner decides whether it is a bug,
   from a written account, before anything is run again.

In case 2 the fault is in the shared part, the era rule and the cut, and another map will not repair it. **A third version must not be built from
these windows**: they would have been used twice.

If the recent-step alarm is set at a cutoff, or the lowest-bin alarm, that fit is reported as *possibly still on incomplete years* beside
every number. It is scored all the same.

## What has been seen already

- **P2's answer is mostly known.** On these 85 windows v1 scored -94.4 nats against the published recipe on 135 events (bounded, simulated counts), -91.4 of it in the
  Gorkha block. In the window that decides it, the map with every year scores -458.6 against -519.2 for targets only, a gain of 60.7. That is version 2's map.
  **Those scores are for the map alone, without any floor or triggered events.** The issued forecast has both, so v2 should gain there, by an amount that is unknown and
  probably smaller. The sign of P2 is close to known, and seeing it would confirm little.
  *Note, 2026-12-31: this was written for the uniform law, and v1's -94.4 was scored under it. Under the smoothed law, which this draft now names, the floor nearly goes (ADR-0090), so the map decides more and the gain is
  probably less reduced. No such score has been made.*
- Türkiye on 2015-2021: +0.7 nats on 29 events, unresolved.
- **P1's windows have been scored** with the published ETAS fits, refitted yearly, by simulation and by the calculated count (ADR-0085), and with three challengers. It is
  known that one Türkiye window (issued 2023-01-26, 160 events) dominates, and that about 140 nats of its score come from the descendants of uniformly placed parents.
  No repaired recipe has been scored on them.
- The Mc, T0, targets and parameters of version 1 at both cutoffs are committed. So are the lowest-bin alarms: set for Türkiye 2015 (from 1991) and **Nepal 2022 (from 1997)**, not set for
  the other two. The recent-step alarm has never been run on real data.
- The people who designed both versions had seen these catalogues.

## Cost, and the runner

P1 is 1,100 forecasts (2 regions, 55 windows, 5 arms, 2 tails) and P2 is 510 (85 windows, 3 arms, 2 tails). Measured on **invented** histories with the real regions and committed parameters,
the whole run takes about 3.9 processor hours under the smoothed law (0.9 under the uniform one), with 0.4 GB of memory ([ADR-0094](../../docs/adr/0094-recipe-comparison-runner.md)). Ceiling: 6 hours of
processor time for both regions together, in resumable stages. The ceiling is registered for each region.

The runner is `rupture evaluate recipes`. It carries these marks as code and has run on SYNTHETIC catalogues only. The two registrations, with the fields still open, are in [era-aligned-v2](era-aligned-v2/README.md).

**G4 is strict under the smoothed law:** version 2's refitted parameters have to equal the committed ones exactly, where G2 allows 1e-6. They did on SYNTHETIC catalogues, and the committed fits used the same form of the EM steps. On another
machine or library version they may not, and the run then stops with no result ([ADR-0094](../../docs/adr/0094-recipe-comparison-runner.md), "Not covered").

**One mark cannot be met as this draft stands.** With no largest magnitude, the published Türkiye 2022 fit has a branching ratio of 1.044. A ceiling of 1.0 refuses it, G6 fails, and the Türkiye run stops. The owner has
to leave that tail out for Türkiye or declare a higher ceiling.

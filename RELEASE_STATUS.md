# RELEASE_STATUS

This ledger says what actually ran, and under-claims by
design. Last updated 2026-09-10.

**Phase:** Prompt 1 (foundations) and Prompt 2 (challengers, loss, cascades) both complete. The
project was re-aimed at earthquake prediction on 2026-09-04; **that re-aim changed documents and
one gate, and changed no scientific result.** See § The re-aim.

Maturity: `not started` · `scaffold` (structure, no behaviour) · `stub` (runs, exits
"not implemented") · `working` (offline tests pass) · `validated` (ran on real data; the result is
recorded, whatever it was).

## The re-aim (2026-09-04)

Rupture was built over two phases as a probabilistic seismic forecasting and cascade-loss system,
under a rule set whose first non-negotiable was "no prediction claims" and which enforced a
banned-word gate on `predict`. The owner removed that positioning on 2026-09-04. Rupture is now an
open research project on earthquake prediction. This section records what that did and — more
importantly for a ledger — what it did not.

### What actually changed in the tree

| Change | Commit | State |
|---|---|---|
| The `language` gate and its creed removed | `b641034` | done. `src/rupture/validation/language.py`, its allowlist, its tests, the `validate-language` target, its CI step and its entry in `registry.GATES` and the CI gate-drift check are gone. The creed sentence was stripped from 38 source files; where it was a data value in artefact metadata it was replaced by a scope statement about the artefact. `make validate-rupture` green with **nine** gates; 945 offline tests pass |
| CLAUDE.md rewritten: seven non-negotiables → nine principles | `c2fdd49` | done. Pre-registration, adversarial baselines generalised beyond ETAS, and negative-results-as-deliverables are new; the banned-word list is replaced by the substance rule "quantify or qualify" |
| `docs/RESEARCH_LANDSCAPE.md` written | working tree | new, 1,393 lines. The evidence base: fourteen research lines, the closed doors, an evidence-status vocabulary that adds the `negative-result` category, and the citation rules |
| `docs/ARCHITECTURE.md` rewritten as Part I (design) / Part II (what exists) | working tree | done. **Part I is not built.** Every module in it is labelled "not built" in prose, in the container table and in the C4 diagrams |
| ADRs 0053–0062 added; 0009, 0010, 0015, 0019, 0022, 0034 and 0040 amended | working tree | done. Numbering starts at 0053 because 0051 and 0052 already existed |
| `CONTRIBUTING.md` and `README.md` rewritten | working tree | done |

### What did not change

**Every maturity row in the two tables below is unchanged, and no result was re-run.** The
catalogues, the ETAS fits, the 116 scored windows, the challenger schedules, the leaky ablations,
the GSIM verification, the Gorkha reproduction and the aftershock fits are the same artefacts, at
the same commits, with the same numbers. The re-aim was a change of target and of vocabulary. It
was not a change of evidence, and nothing in this ledger got better because the project became more
ambitious.

Deliberately kept and re-argued rather than relaxed: the leakage controls, the fitted-baseline
requirement, no fabricated data, and provenance on every record. Those are the machinery by which a
prediction claim earns belief. The repository's own leaky ablation — +0.31 to +2.16 nats/event of
manufactured skill — is the argument for keeping them, and it is stronger for a prediction project
than for a forecasting one.

### What the new architecture means for what is built

`docs/ARCHITECTURE.md` Part I proposes a spine built on latency-aware observation sources, a
hypothesis sum type and a scorer registry. **None of it exists.** Checked against `src/` on
2026-09-04:

| Proposed | Present in `src/`? |
|---|---|
| `ObservationSource[T].available_as_of(t)` | **2026-12-24: `catalogs.comcat_history` restores ComCat's past states from March 2013 on** (ADR-0072, § Past vintages from ComCat). Nothing does so for ISC or GCMT, so the merged protocol catalogues still cannot be rebuilt. What follows is the 2026-09-27 text: **two catalogue-shaped feeds implement it; nothing reconstructs a past state.** `catalogs.usgs_feed` and `catalogs.fdsn_events` implement the port by filtering the current payload with `Catalog.as_of`; NGL GNSS has the same method returning positions, not a `Catalog` (ADR-0067; see § Observation feeds). What follows is the 2026-09-10 text: **the port exists, nothing implements it** (ADR-0064 decision 5). `src/rupture/ports/observation_source.py` declares it; the catalogue adapters fetch the present and stamp the reported vintage, which measures exposure and cannot reconstruct a past state. Declared without an adapter on purpose, so the next person does not encode a vintage query as a `retrieved_at` filter |
| `available_time` distinct from `valid_time` on every observation | **yes, 2026-09-10** (ADR-0064). `Event.available_time`, populated from ComCat's `updated`; `Catalog.as_of(t, policy)`; `assert_available_before` as rule 4. The sentence to the left was true and is now measured: **69 of the 217 events a 2019-07-01 fit trains on carry a record last modified after that cutoff, and 130 of 130 scored targets were last modified after the window they were scored in.** The new assertion is **not wired into the pipelines** — see below |
| `Vintage` / a vintaged data store / `catalog.as_of(t)` | **partly.** `catalog.as_of(t, policy)` and `VintageSummary` exist; **there is no vintaged store.** Past values are reconstructible for ComCat events since March 2013 (ADR-0072) and for nothing else. A daily snapshot command is drafted and not scheduled |
| `CompletenessField`, Mc(x, t) as a field | **the type only, 2026-09-27.** `rupture.domain.CompletenessField` is Mc(x) on a declared `[start, end)` window — a grid of cells, each with a named estimator and either an Mc (optionally with an interval that must contain it) or `mc = None` when unknown — and `Catalog.completeness_field` carries it, published in `contracts/catalog.v0.json`. **Nothing produces one**: no estimator bins space, every catalogue in the tree has `completeness_field = null`, `Catalog.labelled_scalar_only()` is therefore true everywhere, and `validate-catalog` does not yet require the field (ADR-0060 decision 2). It has no time argument, so it is Mc(x), not Mc(x, t). The time filters (`before`, `between`, `as_of`) carry the field over unchanged, as they already do the scalar estimates, so nothing yet checks a field's window against a forecast cutoff. Mc remains a scalar per region, estimated from the catalogue itself |
| `Hypothesis` sum type (`RateForecast` \| `SimulatedCatalogues` \| `AlarmSet` \| `HazardFunction` \| `StateEstimate`) | **partly, 2026-09-10.** `HypothesisArm` names all five (`src/rupture/domain/hypothesis.py`) and `AlarmSet` is a real domain type with a real scorer. The other four arms have no type of their own; `ForecastGrid` is still the only other output shape |
| `Scorer` registry with mandatory baselines, power and minimum detectable effect | **partly, 2026-09-10.** `rupture.scoring.registry` exists, keyed by arm, and refuses an unregistered arm by name. One arm of five is registered. Exact power and minimum detectable gain are computed for every alarm score; **the pyCSEP N/M/S/L/CL path is not in the registry and still reports no power**, so the 116 scored windows are unchanged |
| Alarm scoring (Molchan, area skill score, probability gain against a clustering-aware reference) | **yes, 2026-09-10** (ADR-0063). `rupture.scoring.molchan` / `.alarm` / `.schedule` / `.power`, gated by `validate-alarm`, 83 unit tests. Not upstreamed to pyCSEP |
| ETAS-I as a fitted baseline | no. The pinned `lmizrahi/etas@097f08b6` ships the incompleteness machinery and the adapter calls one of its factors, but `baselines/` holds plain ETAS only and nothing in the tree fits ETAS-I |
| Pre-registration enforced by `git merge-base --is-ancestor` (ADR-0056) | **the gate, yes, 2026-09-27; the scoring link, no.** `make validate-prereg` (`src/rupture/validation/prereg.py`, `rupture.preregistration`) validates every `experiments/<id>/preregistration.yaml` against the ADR-0056 schema, requires exactly one add-commit, fails an in-place amendment, classifies each declared test-data path as strong or weak, and **fails** rather than skips on a shallow clone; CI now checks out with `fetch-depth: 0` so it can run. **No experiment is registered**, so on this tree it passes on an empty directory and has adjudicated nothing. No scoring path refuses to run without a passing registration |
| floatCSEP containerisation / registration in a live CSEP experiment | no |
| The `asof`, `prereg` and evidence/licence gates named in ADRs 0054, 0056, 0058 and 0062 | **`asof` and `prereg` yes; evidence/licence no.** `validate-asof` (ADR-0064) and `validate-prereg` (ADR-0056) each have a module, an `mk/<name>.mk`, a CI step and an entry in `covered`. The evidence-status and licence gates of ADRs 0058 and 0062 have none of those |

### What the roadmap has not started

`docs/ROADMAP.md` landed in the working tree on 2026-09-04 and is 1,284 lines: nine research tracks
(T1–T9), each with a failure criterion, plus the tracks Rupture is explicitly not running and a
programme scorecard at 12, 24 and 60 months. **Nothing in it has an owner, a schedule or a costing**
— § 13 item 1 of that document says so in those words — and the scorecard has no mechanism that
causes its questions to be asked.

Of the ten ranked openings the review produced — the as-of layer, the geodetic adjudication and its
detectability harness, Mc as a field, the predictability budget, beating ETAS-I, prospective slow-slip
timing, the non-cascading foreshock census, the global pick reanalysis, fault-state assimilation and
a below-catalogue multimodal model — **none has been started.** No line of code, no fixture, no
pre-registration file. The re-aim produced a target, a map and a design. It has not yet produced an
experiment.

Two claims that underwrite the whole programme are hypotheses and are recorded as such rather than
as findings. First, that latency leakage is material: nobody has measured (final-data skill − as-of
skill) for a set of published models, and if that difference sits inside bootstrap noise everywhere
then the as-of layer should be demoted from an evaluation requirement to a data-engineering
convenience. Second, that an external contributor exists at all: ADR-0053 records the review's
objection that "predict earthquakes" as a public framing may repel the community whose adjudication
confers legitimacy, and makes it falsifiable — if after twelve months no external group has
submitted a hypothesis and no testing centre has adopted the as-of API, the objection was right.

## The alarm arm (2026-09-10)

ADR-0055 declared five hypothesis arms and registered a scorer for none of them; the README's
scoring table listed **Layer 3, alarm scoring, as not built**. It is built now (ADR-0063) and this
section says what that did and did not buy.

| Component | Maturity | What actually ran |
|---|---|---|
| `rupture.scoring` (molchan, alarm, schedule, power, reference, registry, refusals) | validated | 83 unit tests; `mypy --strict` clean; an import-linter contract holds it to `rupture.domain` only, so it can be offered to pyCSEP |
| `validate-alarm` gate | validated | tenth gate, ~40 s, green, wired into CI and into the CI gate-drift ratchet |
| Alarm models (`recent-large-alarm`, any forecast read as an alarm) | validated | six 30-day windows on the committed California fixture, from 2019-07-01 |
| `rupture alarm arms / score / power` | working | exercised by hand and by the gate; `score` has never been run on a stored alarm outside a test, because no alarm set is committed to `data/` |

**The one measured result.** The reference effect that ADR-0055 cites from Zhang et al. (2024) is
now measured in this repository, on its own committed data, with the same alarm and the same
targets in both columns:

| | area skill | p | probability gain *G* | p(G) | minimum detectable *G* |
|---|---|---|---|---|---|
| trivial rule vs **uniform** reference, aftershock window | 0.996 | 0.0004 | 4.91 | 0.042 | 4.39 |
| trivial rule vs **fitted ETAS** reference, same window | 0.354 | 0.75 | 1.09 | 0.85 | none detectable |
| trivial rule vs uniform, **pooled over six windows** | 0.341 | 1 | 0.22 | 0.999 | 1.99 |
| trivial rule vs fitted ETAS, **pooled over six windows** | 0.338 | 1 | 0.049 | 1 | 1.34 |
| ETAS read as its own alarm, pooled | 0.029 | 1 | — | — | — |

Three things in that table are worth more than the headline.

**The single window flatters the rule and the schedule does not.** Pooled over all six windows the
trivial rule scores *worse than the reference it is being compared to* — G = 0.049 — because the
first window is issued on 2019-07-01, three days before the Ridgecrest M6.4, and holds 123 of the
schedule's 130 targets. A rule that can only react to what has already broken has nothing to say
there. Reporting only the aftershock window would have been the exact failure this arm exists to
catch, so both are in the gate's output and both are here.

**The pooled null is a powered null, not a blind one.** At 130 targets and a pooled alarm fraction
of 0.31 the smallest gain the schedule could have rejected the reference for at 80 % power is
G = 1.34. On the single aftershock window, with two targets, the answer is that **no gain whatever
was detectable** — not even a perfect alarm — and the score says so rather than reporting a pass.
That distinction is ADR-0055 decision 5, and it is the first place in this repository where a null
comes with the effect it could have seen.

**ETAS scored against itself pools to 0.029, not 0.5.** The one-half identity holds when the
targets are drawn *from* the reference, which is what the unit tests assert. On real targets the
number measures whether the model put its expected events in the right month as well as the right
place, and ETAS put its mass in the month *after* the mainshock. That is a property of ETAS and it
is not new information about ETAS; what is new is that the alarm arm can express it as one number.

### What the alarm arm did not do

- **It is not upstreamed.** ADR-0061 says the point of writing it is to offer it to pyCSEP, which
  has no alarm-forecast class. Nothing has been offered. The import-linter contract that keeps
  `rupture.scoring` free of everything but `rupture.domain` is the preparation, not the delivery.
- **It scores no external claim.** The whole argument for this arm is that it is where somebody
  else's precursor claim can be adjudicated. No external claim has been submitted or scored, and
  ADR-0053's falsification condition — that no external group submits a hypothesis within twelve
  months — is untouched by this work.
- **It did not give the consistency tests their power figures.** `power.minimum_detectable_information_gain`
  exists and is tested, and nothing calls it from the pyCSEP path. Every one of the 116 scored
  windows and every challenger information gain still ships without power, exactly as before.
- **It did not build ETAS-I**, the reference ADR-0059 requires whenever sub-completeness events
  enter a score. The alarm arm inherits plain ETAS.
- **It does not enforce vintage.** ADR-0054 is unbuilt, so every alarm score carries a note saying
  a revised magnitude is indistinguishable from a timely one. The scorer refuses a reference fitted
  *after* the issue time — the leakage class detectable without a vintage store — and states the
  one it cannot detect rather than implying it checked.
- **The result rests on a 1,433-event test fixture**, not on the three built regions. It is a
  demonstration that the machinery works and that the reference choice is worth a factor of about
  4.5 in *G* here. It is not a regional result and nothing has been promoted.

## Data vintage (2026-09-10)

ADR-0054 proposed an as-of layer; ADR-0064 built enough of it to **measure the thing the layer
would exist for**, and deliberately enforces nothing yet. The § above records this ledger's own
statement that the claim underwriting the layer had never been tested. Here is the first test.

### The exposure, measured on the committed California fixture

| | |
|---|---|
| records carrying a vintage | 1,433 of 1,433 (ComCat `updated`) |
| median `updated − origin` | **191.6 days** (p90 1,069 d, max 2,759 d) |
| events a 2019-07-01 fit would train on | 217 |
| …last modified **after** that cutoff | **69 (32 %)** |
| targets scored across six 30-day windows | 130 |
| …last modified **after** the window they were scored in | **130 (100 %)** |

**Every one of those events passes `assert_all_before`.** The existing leakage assertions are not
weak; they answer a different question. This one had no way to be asked before.

### What moved, and what did not

Restricting the 2019-07-01 ETAS fit to provably-available records:

| | all records | provable vintage only |
|---|---|---|
| training events | 214 | 145 |
| `gamma` | 1.544 | 1.069 |
| total expected in the window | 1.089 | 0.653 |
| N / M / S / L / CL verdicts | fail / pass / fail / fail / fail | fail / pass / fail / fail / fail |

A 40 % change in the headline rate and **no consistency-test verdict flipped.** On this window,
revision cannot reach the result through the training path.

That is **one window, one region, one fixture**, and it is evidence for demoting the as-of layer
from an evaluation requirement to a data-engineering convenience *only if it holds across many*.
It is a first data point, recorded as one.

### The as-of boundary, corrected (2026-09-27)

`Catalog.as_of`, `Catalog.vintage_summary(...).n_available_by` and the gate's own as-of slice
kept a record with `available_time <= t`. ADR-0054 fixes the rule as `available_time < t`,
strictly, and `assert_available_before` already refused `>= t` — so the filter kept exactly the
boundary record the assertion rejects, and a record at `t` was counted both as available and as
revised. All three are now strict, and a unit test fails if a record available exactly at the cut
is kept (it fails against the old `<=`). **No number moved:** `make validate-asof` printed the
same findings before and after, and `reports/validate-asof/vintage.json` is byte-identical,
because no record in the committed California fixture has an `available_time` equal to the fit
cut or to any window edge (the nearest is 3.8 days from 2019-07-01). The correction changes the
rule, not this fixture's results.

### What this did not do, and cannot

*The first and fourth points below were true on 2026-09-10 and have since changed for ComCat; see
§ Past vintages from ComCat.*

- **The skill difference is not computed and cannot be from a single vintage.** ComCat's
  `updated` proves a record is *not* the one that existed at *t*; it does not say what that record
  said. The events were in the catalogue at the time with values nobody kept.
- **The ablation bounds one direction.** Dropping unproven records fits a smaller, different
  catalogue. No movement is conclusive; movement is not.
- **100 % target exposure is partly an artefact of fetch date** — a 2026 fetch of 2019 events,
  and ComCat re-touches records for reasons unrelated to magnitude. It bounds what is *provable*,
  not what *changed*.
- **`assert_available_before` is not wired into any pipeline.** Turning it on would move every
  number in the ledger in a single commit with cause and effect entangled. Measure, decide,
  enforce — in that order, and only the first is done.
- **There is no vintaged store and `ObservationSource` has no adapter.** Archived vintages
  (periodic snapshots forward from now, or a provider serving as-of queries) are the next step,
  with a lead time in months.
- **ISC and GCMT carry no vintage**, so their events are `None` and any strict-policy filter
  empties them. That is reported as 0 % coverage, not hidden.

## Past vintages from ComCat (2026-12-24)

ComCat keeps the earlier versions of its own records, from March 2013. ADR-0072 establishes what
that history covers, and `catalogs.comcat_history` turns it into the catalogue as it stood before
any instant, with revised events restored and not dropped. That made it possible to ask T1's
question: how much of ETAS's skill comes from values nobody had yet?

### There is no answer yet

Two replays were scored. **Both are inconclusive.** Delta is the information gain of plain ETAS on
today's catalogue minus that of the same ETAS on the catalogue of the day, in nats per target event,
over six 30-day windows. Intervals are 95 % moving-block bootstrap, the widest of three block
lengths. Registrations at `23dde09` (weak: the data predates them), reports in `reports/replay/`.

| Replay | Targets | Delta | Widest interval | Smallest delta it could detect | Same arm, other seed |
|---|---|---|---|---|---|
| Türkiye, from 2023-02-01 | 391 | −0.054 | [−3.284, +0.335] | 2.59 | **+32.0** |
| Nepal, from 2015-04-01 | 147 | +0.327 | [−0.370, +0.773] | 0.82 | −0.15 |
| California, 30-day | | not scored | | | |
| All three, daily windows | | not scored | | | |

The design aimed at 0.10. Neither replay could see an effect several times that size.

**Türkiye's number is not usable, because its forecasts did not converge.** The fit (147 ComCat
events since 2013) has a branching ratio of 3.9. Its productivity exponent is 1.92 against a beta
of 2.01, with no maximum magnitude, and from beta/2 upwards the number of offspring has infinite
variance. A mean over 200 simulations is then ruled by rare runaway cascades. In the window issued
2023-05-02 the final arm expects 71.6 events, and the same arm at the other seed expects
**12,495.9**. More simulations would not reliably fix this. The published Türkiye baseline is a
different fit (405 events, merged catalogue, branching ratio 1.04) and this says nothing about it
beyond the warning already recorded under § Known gaps.

**Nepal does not have that problem** (exponent 0.87, beta 2.01, branching ratio 0.81). It is
inconclusive for want of information. The first window has identical inputs in both arms, so its
delta is zero by construction, and it holds 81 of the 147 targets. Of the other 66, 54 are in the
second.

**T1's failure criterion is not met.** As it was worded when these were registered, both deltas
would have counted towards abandoning the track, since both lie inside their intervals. A review
pointed out that a test too weak to see anything passes that wording every time. The criterion now
needs the whole interval within ±0.10 nats/event (`docs/ROADMAP.md` § T1). **The change was made
after these two results were seen.** On the new wording neither counts for either side.

### What was stopped, and what replaces it

The other four registrations (California 30-day, and daily windows for all three regions) were
withdrawn unscored. The daily Türkiye and Nepal runs had started and were stopped before writing
any result. All six files stay in the tree unedited; `experiments/README.md` lists their state.

Replacements are drafted and **not registered**. They pool only windows issued after the first
mainshock, distinguish "no effect" from "could not tell", and need ETAS expected rates computed
without simulation, which does not exist in this tree yet.

### What limits any replay on this history

- It covers plain ETAS with a constant Mc. Plain ETAS reads an unpublished event as one that never
  happened, so a delta mixes missing events with revised values. The harness now reports the split.
- For Nepal and Türkiye the Mc was fitted on data up to August 2026. Both arms share it.
- The availability stamp can run early, and ComCat may have dropped versions. The two errors push
  the delta in opposite directions, and ADR-0072 gives the size of each where it can be measured.
- These are ComCat-only catalogues. The deltas must not be read against the protocol scores.

The two scored reports were written by harness version 1.0.0 and are reproduced by checking out
`23dde09`. Later versions of the command refuse to run them again.

## Clustering (2026-09-10)

Every interval in the challenger evidence is Student-t on per-event log-likelihood differences,
which counts an aftershock sequence as that many independent observations. This ledger has flagged
that as the weak point of the only result the project has. ADR-0065 replaces it with a moving-block
bootstrap over scored windows, reported at block lengths 1, 2, 3, 5 and 8 so that no single choice
carries a conclusion.

**How bad the assumption was.** 160 of Türkiye's 217 pooled target events are the single
2023-01-26 window. By Kish's measure those 55 windows are worth about **1.8 independent windows**.
Nepal's 66 events are worth 6.8.

| region / model | published IG | published 95 % CI | block bootstrap (b = 1) | verdict |
|---|---|---|---|---|
| türkiye / ensemble-loglinear | **+0.3354** | [+0.267, +0.404] | **[+0.266, +0.825]** | **survives** at every block length |
| türkiye / gridded-convlstm | +0.0587 | [−0.301, +0.419] | [−2.01, +0.53] | null, and blinder than it looked |
| nepal / ensemble-loglinear | −0.0789 | [−0.346, +0.188] | [−0.42, +0.36] | null, unchanged |
| nepal / gridded-convlstm | −0.6215 | [−1.105, −0.138] | **[−1.39, +0.16]** | **verdict withdrawn** |

- **The only positive result in this repository survives.** The Türkiye ensemble's interval widens
  2.5–4x and stays clear of zero. It is strongly right-skewed (≈ +2.0), which the symmetric
  bracket could not express even where it had the sign right.
- **One published verdict is withdrawn.** Nepal's gridded model was published as significantly
  *worse* than ETAS (p = 0.0125). Every block interval crosses zero: it is not shown to be worse,
  only not shown to be better. `docs/CHALLENGER_GRIDDED.md`, `reports/CHALLENGER_EVALUATION.md`
  and `reports/MODEL_CARD_gridded.md` are corrected.
- **Both nulls were blinder than reported.** Under the widest block interval Türkiye's gridded
  model could only have found 1.61 nats/event rather than 0.456, and Nepal's ensemble 0.54 rather
  than 0.339.
- **No promotion decision moves.** Nothing was promoted before and nothing is now.

**A defect in the power retrofit, found and fixed here.** `scoring/evidence.py` read
`target_events` from `pooled_information_gain` (198 on Türkiye) while taking the interval from
`pooled_paired_test` (217). They are different published quantities. The minimum detectable effect
was unaffected — the event count cancels out of `(z_alpha + z_power) x standard error` — but that
was luck, not design; `sd_per_event` was wrong by sqrt(198/217) and is now right.

**What this does not fix.** It re-intervals what was already scored. It rescores nothing, and it
cannot repair a schedule in which three quarters of the evidence is one sequence — the remedy is
more independent sequences, meaning more regions or a longer schedule, and California's is 6
windows of 55. The N/M/S/L/CL consistency tests still report no power.

## ETAS-I, consistency power, generic aftershock parameters (2026-09-10)

Three changes landed together, each adversarially reviewed by a second pass that was told to
refute rather than agree. **Every figure below is stated as the review left it, not as the change
proposed it** — several claims were withdrawn, and they are recorded here rather than quietly
dropped.

### ETAS-I is fittable (ADR-0066)

`rupture.domain.completeness` supplies short-term aftershock incompleteness as a declared, cited
Mc(t): `StaiCoefficients` carries a **required** `citation` field and defaults to `HELMSTETTER_2006`
(Mc(t) = Mm − 4.5 − 0.75·log10 t, t in days). It reduces a catalogue to the per-event `mc_current`
array the pinned `lmizrahi/etas@097f08b6` consumes under `mc="var"`, bounded by each trigger's
expiry and truncated where a later larger event dominates — 0.03 s on 110 k events, checked against
a brute-force quadratic reference.

`MizrahiETAS` gains an opt-in `incompleteness=` flag; **plain ETAS remains the exact default** and
its metadata and diagnostics are unchanged, so no committed fit and no published number moves.

A fit was run during development on the committed California fixture at a 2020-01-01 cutoff — one
chosen so Ridgecrest sits *inside* the window — and **b rose from 0.869 to 1.012 with the branching
ratio crossing from 1.044 to 0.968**, the direction the mechanism predicts. Read that as a
development measurement and nothing more: **nothing in the repository reproduces it.** No ETAS-I
fit is committed, the only committed test that runs an ETAS-I inversion is the degenerate case
where ETAS-I and plain ETAS coincide, and the two log-likelihoods are on different target sets and
are not comparable. The claim "the first ETAS-I fit in the repository exists" was withdrawn in
review.

**ETAS-I cannot issue a forecast or be scored.** `forecast()`, `issuance_state()` and
`log_likelihood()` all refuse under it, because the issuance path fixes every source's
responsibility factor at 1 — the exact correction ETAS-I exists to apply — and the likelihood
expression assumes a constant completeness equal to `m_ref`. Review found the last two reachable
and they are now guarded. **ADR-0059's requirement is runnable, not run**: nothing has been
re-scored against ETAS-I, no baseline layout exists (`save_fit` refuses the collision rather than
inventing one), and there is no CLI flag, DVC stage or gate.

**Citation caveat, flagged by the change's own author.** The HKJ06 coefficients were confirmed from
a secondary source quoting the equation, not from the BSSA paper. For Mizrahi et al. (2021) only
the abstract was readable, and it describes a rate- and magnitude-dependent *detection probability*
— which is **not** what is implemented here. **No claim is made to reproduce the Mc(t) Mizrahi et
al. used for their own California results.**

### Power for the consistency tests

`rupture.scoring.consistency_power` simulates the rejection threshold from the forecast and the
rejection rate from a named alternative, with three parameterised alternative families (rate
multiplier, spatial concentration, b-value tilt), their inverses, and `events_needed` — the general
form of Khawaja et al.'s roughly 32,000 events.

**It does not power the published tests, and the docstring now says so in a section of its own.**
N and L match pycsep. M, S and CL do not: pycsep conditions those on the observed count
(`use_observed_counts=True`) and this module draws a Poisson-varying total, with CL additionally
rescaling the rates. The figures are correct for the tests as defined in the module and are **not**
a statement about the M, S or CL results in `reports/protocol/`. An earlier docstring claimed the
equivalence outright; it was wrong and was corrected in review. Nothing calls this module yet.

### Generic Reasenberg–Jones parameters for the aftershock service

`rupture.services.aftershock.generic` carries the Page et al. (2016) generic table for the 15
Garcia et al. (2012) tectonic regimes, transcribed from the USGS/SCEC `opensha-oaf` distribution
(CC0 1.0), with a Bayesian update of the regime prior over productivity `a` by the Poisson
likelihood of the aftershocks observed so far. There is no tuned weight: with no elapsed window the
posterior is the prior, with many events it is the sequence's own maximum likelihood.

Measured on the committed Gorkha and Kahramanmaraş evidence, refitting nothing: **day-1
observed/expected improves from 2.8–12.8× under-forecast to 1.4–6.4×.** Two honest qualifications
from review: the generic prior *alone* is worse than ETAS in one of the four windows
(Kahramanmaraş +1d, obs/ETAS 2.83 against obs/generic 5.29), and **no entry point selects the new
path** — `service.py`, `refit.py`, `evaluation.py`, `commands/aftershock.py` and
`validation/aftershock.py` all construct a bare forecaster, so the running system is unchanged. The
capability exists; the service does not use it. The ledger claim that "the service now has" it was
corrected to this.

A rescaled grid now also carries honest provenance: review found `rescaled_to_total` returning
Reasenberg–Jones counts under ETAS's `model_id` and ETAS's `parameter_snapshot_hash` — the hash the
schedule's leakage check compares — via a `model_copy` that skipped validation. It now rebuilds a
validated grid as `etas-mizrahi+rj-generic` with its own snapshot hash.

### Prompt 2 import boundaries

Four import-linter contracts now govern the Prompt 2 packages relative to each other, closing the
Known-gaps entry below. They are a ratchet, not a refactor: the six pre-existing
`models -> pipelines` edges are grandfathered by name, so a seventh cannot arrive silently.
Inverting the six is a separate change. The justifying prose was cut back in review after three of
its factual claims failed checking (`risk` does not import `cascade`; `run_ntpp_schedule` has three
callers, not two; the dependency-graph figures were stale).

### What was tried and thrown away

Four further changes were implemented in the same batch and **reverted rather than shipped**,
because review found them unsound. Recorded because a discarded attempt is evidence too:

- **A `SourceRef` de-duplication** turned `validate-ingest` — a suite `promote` requires — red on
  the committed tree, by rewriting a data file whose bytes are hashed in the ledger. It also opened
  a Liskov hole letting `claims_supported=[]` into a `list[SourceRef]`.
- **Mounting the real CAP generator in the replay and stream lanes** emitted messages asserting a
  modelled hazard forecast, a fabricated `source_refs` provenance slug, and `transects_reached = 0`
  when no model had run. `status=Test` mitigates that; it does not excuse fabricated model output.
- **An M3 measurability sweep** had a dead guard that let an all-zero sweep be committed as a
  measurement, wrote partial artefacts on failure despite a docstring promising it would not, and
  served stale results with no freshness check.
- **A prescriptive refactor of the `models -> pipelines` edges** wrote a repair instruction into
  `pyproject.toml` that would have created a fresh violating edge.

## Observation feeds (2026-09-27)

ADR-0067. The first adapters that read below the catalogue, and the first implementations of the
`ObservationSource` port.

| Component | Maturity | What actually ran |
|---|---|---|
| `adapters.observations.ngl` — NGL GNSS daily tenv3 | working | parses a committed 21-line byte-exact prefix of station P595's IGS14 series (`data/fixtures/ngl_gnss/`); `available_as_of` is half-open on `available_time` = `valid_time` + a **documented** 14-day final-orbit lag (1 day for rapid). The lags are the provider's, **not measured here** |
| `adapters.catalogs.usgs_feed` — USGS real-time GeoJSON | working | parses a one-day cut of the committed ComCat Ridgecrest GeoJSON (245 events), **not a live `all_day` snapshot**: that feed is a moving window and nothing in the tree has recorded one |
| `adapters.catalogs.fdsn_events` — FDSN event text | working, **endpoint dead** | the parser is tested; the documented IRIS `fdsnws/event/1/query` returned HTTP 410 Gone on 2026-09-13 and the adapter fails loudly rather than rerouting |
| `rupture observe` and `make validate-observe` | working | 15 offline unit tests; the gate checks the fixtures parse with matching provenance and that a position available exactly at the as-of instant is not served. Runs in CI |

What it did not do:

- **Nothing reads these feeds.** No forecast, fit, feature or score uses a GNSS position or a
  real-time feed record. They are a data port, not an experiment, and not an adjudication of any
  GNSS precursor claim.
- **No archived vintage exists.** NGL availability is reconstructed from a documented lag;
  USGS and FDSN availability is the `updated` stamp on the current record. A record revised after
  an as-of instant is dropped, never restored to what it said then — the limit ADR-0064 records.
- **The adapter layout changed to keep the contracts honest.** Adding `observations` to the
  independence contract exposed eight imports into `catalogs`. The two catalogue-shaped feeds
  moved into `catalogs`, and HTTP fetch and fixture loading moved to shared leaves
  (`rupture.adapters._http`, `rupture.adapters.fixtures`) that a new contract forbids from
  importing any family. The by-name exceptions stayed at six (ADR-0071 amendment).

## The one-neuron comparator (2026-09-27)

ADR-0059 names the two-parameter logistic of Mignan & Broccardo (2019, `contested`) and
distance-plus-slip as the mandatory comparator for any spatial aftershock claim. It is
**implemented and unscored**.

| Component | Maturity | What actually ran |
|---|---|---|
| `rupture.models.comparators` — `OneNeuronAftershockModel` (`one-neuron-logistic`), `DistanceSlipAftershockModel` (`distance-slip-logistic`), `alarm_from_logistic` | working | 19 unit tests, offline, fitting on the committed ComCat California fixture (Ridgecrest box) and the Gorkha 30-day slice with the USGS NEIC finite-fault table; `assert_all_before` / `assert_issue_after_fit` fire on real timestamps. The fits are test fixtures, not results |

What it did not do:

- **It has not been scored.** No protocol window, no region, no Molchan trajectory, no area
  skill, no information gain. `reports/MODEL_CARD_one_neuron.md` says "not scored" and is not
  machine-read by `validate-challengers`.
- **Its single feature is not Mignan & Broccardo's.** Their two-parameter fit was on a scalar
  stress metric, which rupture does not compute; this one uses log distance to the nearest
  `mw >= m_main` training event. The functional form matches; the input does not.
- **Nothing requires it.** No scoring path refuses a spatial claim that was not scored against
  it, and no gate checks for it. ADR-0059's requirement for spatial claims is available, not
  enforced.

## Prompt 1 — foundations

| Component | Maturity | What actually ran |
|---|---|---|
| Repository, CI, tooling | validated | `uv`, ruff, `mypy --strict`, import-linter. The **offline job** — lint, typecheck, the offline suite and the language, contract, catalogue, ETAS and evaluation gates — has been green on every push. The **bootstrap commit's overall check was red**: `d67a25d` wired the Docker `hazard-integration` job to run on pushes to `main` before any hazard adapter existed, so `validate-hazard` failed once; `42dcd28` narrowed the trigger and every push from `a6a4dce` onward is green. Two further runs show as cancelled by the concurrency group. The claim is "the offline job green on every push", not "CI green on every push" |
| Governance docs, 37 ADRs at this commit | validated | the evaluation protocol was committed **before** any model in this repository was fitted (protocol 02:43, first ETAS adapter 03:26) |
| Language gate | **removed 2026-09-04** | it did pass tree-wide while it existed, and a seeded violation failed it. It was deleted with the positioning it enforced (`b641034`); ADR-0034 is superseded by ADR-0053. Nine gates remain |
| Domain + 19 contracts | validated | drift-checked in CI; `avoided-loss.v1` reconciles with the sibling `serac` and is proven by tests that parse serac-shaped payloads |
| Catalogues (ComCat, ISC, GCMT) | validated | three built 1976→2026: California 110,766 events, Türkiye 7,038, Nepal 2,728 |
| ISC-GEM adapter | working | parser only; the download is form-gated and was never fetched, so no ISC-GEM data is in any build |
| ETAS baseline | validated | converged fits for all three regions at cutoff 2022-01-01; parameters published in `docs/ETAS_BASELINE.md` |
| CSEP harness + pseudo-prospective schedule | validated | 116 scored windows; every leakage assertion held; four injected violations correctly refused |
| OpenQuake adapter | validated (CI only) | the bundled demo runs in the pinned container in CI with `RUPTURE_HAZARD_REQUIRE=1` so a skip fails the job. **Never completed on this machine** — see gaps |
| Docker image, job manifests | scaffold | manifests schema-validated; **the image has never been built or run anywhere** |

Baseline scores (`docs/BASELINE_RESULTS.md`): Nepal N 0.93 / M 0.95 / S 0.73 / L 0.77 / CL 0.86 over
55 windows; Türkiye 0.91 / 0.93 / 0.69 / 0.90 / 0.86 over 55; California 6 windows, all passed.
A pass means a test did not reject at α = 0.05. It is not a skill claim.

## Prompt 2 — challengers, loss, cascades

| Component | Maturity | What actually ran |
|---|---|---|
| C1a neural temporal point process | validated | full 55-window schedule, both regions. **Not promotable** |
| C1b gridded ConvLSTM | validated | same schedule, same targets. **Not promotable** |
| Log-linear ensemble | validated | beats ETAS on information gain in Türkiye only (+0.335/event); the rule needs 2 of 3 regions. **Not promoted** |
| Leaky ablation | validated | Leaked variants were run for two of the three models (NTPP and gridded; **none for the ensemble**). The fit leak is worth +0.31 to +2.16 nats/event. **As a fraction of apparent skill: the leakage controls removed 9 %, 63 %, 97 % and 181 % in the four cases where a leaked model had any advantage over ETAS to lose.** On Nepal the NTPP leak (+0.77 nats/event, 181 %) flips the sign of the result. `reports/CHALLENGER_EVALUATION.md` § "What fraction of the apparent skill was leakage" has the table and its sources |
| C2 ground motion (native GSIMs) | validated | BC Hydro reproduces OpenQuake's 22,400 reference values to 5e-7 %, stddev exact; BSSA14 to 0.00067 % at tabulated periods. **These are measured, not ratcheted**: the tests assert the looser registry tolerances (0.01 % / 2 %), so a regression to 0.009 % would pass silently |
| C2 exposure, vulnerability, loss, avoided loss | validated | the serac Trishuli corridor priced end to end; `make underwriting-check` prints USD 675.2M [361.6–996.5M] expected, retrofit avoiding USD 45.0M [32.2–54.5M] |
| C2 FastAPI service | working | tested with `TestClient`; **never served outside tests** |
| C3 ground failure (Nowicki Jessee 2018, Zhu 2017) | validated | against the real USGS product for Gorkha: liquefaction r = 0.45, landslide r = 0.16, both biased low |
| C3 cascade exposure + discriminator client | working | serac has published no slope-unit export yet, so terrain screens report **not applied** |
| C4 aftershock service | validated | Gorkha and Kahramanmaraş at +1 h, +1 d, +7 d. **Under-forecasts the first day 3–12×** |
| Gates | validated | **11 gates** (`registry.GATES`): nine after the `language` gate was removed on 2026-09-04, plus `alarm` (ADR-0063) and `asof` (ADR-0064) on 2026-09-10, both in the CI offline job; the timings below were measured when there were ten and have not been re-measured. `make validate-rupture` is green in 1 min 38 s to 2 min 51 s on an arm64 laptop, with `validate-hazard` **SKIPPED** for the printed reason (amd64-only image on an arm64 host) and the rest PASSED; `promote` refuses without a named approver. Eight run in the CI offline job on every push and pull request, alongside `make underwriting-check`; `validate-hazard` runs in the Docker job on `main`. A CI step compares the workflow's gate list against `GATES` and fails if a gate is registered without one. **`validate-risk` does not start OpenQuake** — it checks rupture's native GSIMs against OpenQuake's own committed expected values instead (ADR-0020), because the container is amd64-only and gates must run offline from a fresh clone. A reader of the brief expecting "OpenQuake runs" inside the risk gate should read that as satisfied only by `validate-hazard`, in CI |
| Evidence and figures | validated | `reports/CHALLENGER_EVALUATION.md` carries six figures — per-window information gain, cumulative pass rates, and honest-against-leaked — rendered from the committed schedule JSON by `python -m rupture.reporting.challenger_plots`, which loads no model and issues no forecast |

## Known gaps

Documentation drift found while re-aiming the project, recorded rather than silently fixed, because
each of these belongs to a file another owner is editing:

- ~~**CLAUDE.md § Make targets is stale.**~~ **Closed 2026-09-10.** It named `language` in the
  `GATES` list and disagreed with its own CI paragraph on the count. Both now say ten and neither
  names `language`; the tuple is still the single source of truth.
- **CLAUDE.md § CLI verbs is wrong about the challenger pipeline.** It says the noun is "**Not
  mounted on `rupture`**" and must be reached through `python -m`. `src/rupture/cli.py:70` does
  `app.add_typer(challenger.app, name="challenger")`, and `rupture challenger --help` works.
- **ADR-0057 accepts operating a prospective board and `docs/ROADMAP.md` has no track for it.**
  The ADR is `accepted` and carries a twelve-month failure criterion; the roadmap's § 8 explains
  the decision and its § 13 item 11 records that nothing schedules, staffs or costs it. Until a
  track exists, ADR-0053's third falsification condition and ADR-0057's own failure criterion are
  stated against something nobody plans to switch on, so neither can fire in either direction.
- **`mk/risk.mk` invokes `python -m rupture.validation.risk` directly**, with a comment saying the
  gate is not registered. It is: `risk` is in `GATES` and `rupture validate risk` runs it. The
  fragment and its comment are stale, though the gate does run.
- **The citation rules are enforced by prose, not by CI.** ADR-0058 fixes an evidence-status
  vocabulary and forbids citing a `rebutted` or `contested` work without its rebuttal in the same
  sentence; nothing checks it. A machine-readable bibliography with status tags would make that
  mechanical and does not exist.
- ~~**No consistency-test or challenger result reports its statistical power.**~~ **Closed for
  the challenger comparisons, still open for the consistency tests (2026-09-10).** Every
  comparison in the committed schedules now carries its minimum detectable effect, derived from
  the interval it already published — arithmetic on committed numbers, nothing re-run
  (`rupture alarm evidence-power`, and `validate-challengers` prints it):

  | region / model | IG (nats/event) | verdict | min detectable at 80 % power |
  |---|---|---|---|
  | türkiye / ensemble-loglinear | **+0.3354** | significant | **0.0866** — 3.9x the detectable effect |
  | türkiye / gridded-convlstm | +0.0587 | null | 0.4564 |
  | nepal / ensemble-loglinear | −0.0789 | null | 0.3390 |
  | nepal / gridded-convlstm | −0.6215 | significant, and **worse** than ETAS | 0.6132 |

  Three things follow. **The one metric ever beaten here is comfortably powered** — the Türkiye
  ensemble's gain is nearly four times the smallest effect its own test could have found, which
  it was not previously possible to say. **Two of the four nulls are near-blind**: Türkiye's
  gridded model saw +0.059 where only +0.456 was findable, so "no skill" says very little about
  it. And Nepal's gridded result is significant *in the wrong direction*, which the sign-aware
  rendering now states rather than reporting a magnitude that reads as skill.

  **Still open:** the N/M/S/L/CL consistency tests. The 116 scored windows report no power, the
  pyCSEP path does not call the power module, and simulation-based power for those tests is not
  built. Khawaja et al.'s point stands unanswered for them.

  **The assumption travels with the figures.** They are derived from intervals that assume
  independent events, which a clustered catalogue violates, so the true detectable effects are
  larger than the table says. A block bootstrap would fix the intervals and these together and is
  not built.

The scientific gaps, unchanged by the re-aim:

- **No challenger was promoted.** The one metric beaten (Türkiye ensemble information gain)
  corrects a baseline over-forecast rather than adding information.
  `reports/CHALLENGER_EVALUATION.md` has the evidence. **The independence assumption in its
  interval was tested on 2026-09-10 and the result survived** — see § Clustering.
- **The loss numbers are not underwriting-grade.** 27 % of the loss rests on fragility functions
  with no published source; all component value shares are assumed; the replacement-value interval
  is judgement. The central cost figure is sourced (IRENA 2024).
- **The aftershock service under-forecasts the first day by 3–12×** because it has no generic
  multi-sequence parameters.
- **Ground failure runs on shaking alone.** Slope, lithology, land cover and topographic index were
  not sourced. The Gorkha correlations above are what that costs.
- **No PSHA has been run for any region.** Türkiye's ESHM20 is fetched and unused; California and
  Nepal have no openly licensed model in OpenQuake's format that could be verified (ADR-0008).
- **OpenQuake has never completed a run on this machine.** The image is amd64-only and this host is
  arm64; the gate skips with the reason printed and CI proves the path (ADR-0011 addendum).
- **California's schedule is 6 of 55 windows.** Stopped deliberately: issuance cost scales with a
  55,828-event history, leaving an estimated 35–60 core-hours. Resumable and idempotent.
- **The `models/data` seam did not dissolve on merge** (ADR-0035). Two implementations of the same
  guarantees exist; every gridded fit records which produced it.
- **Türkiye's fitted branching ratio is 1.04**, at criticality, on 405 training events.
- **California magnitudes are an approximation** (ADR-0019): 102,940 events take Mw from the
  network-preferred local or duration magnitude, following CSEP RELM practice.
- **Nepal is sparse, and it is sparse because the catalogue runs out.** 33 of 55 windows held no
  target event, so M, S, L and CL were undecidable in them. The completeness limit is the reason:
  Nepal's published Mc is **4.40** by maximum curvature (+0.2) and **4.70** by b-value stability,
  against a 4.7 target — the target sits *at* the completeness limit, not above it, so the
  threshold cannot be lowered to gather more events without scoring an incomplete catalogue. A
  further **596 Nepal events (about a fifth of the 2,728 built) are reported only as ML or Md**,
  carry `mw = None` under the `strict` policy, and enter neither the Mc estimate nor any fit.
  Türkiye's figures for comparison: Mc 4.30 / 4.60 against a 4.6 target, 4,675 ML/Md-only events.
  The gate's own fixture build reports Mc 4.60 / 4.50 — a smaller slice, a different estimate;
  neither is the published value. See `docs/CATALOG_BUILD.md`.
- **ISC-GEM absent** from every build; **the DVC remote is a local placeholder**; **`log_likelihood`
  is null** on every ETAS fit because upstream does not expose it.
- **`baselines/ntpp/` is committed while `baselines/etas/` and `baselines/gridded/` are not.** The
  neural weights are the only reproducible evidence for a negative result and are small; the
  asymmetry is deliberate and noted here rather than tidied away. **The gridded and ensemble
  *fits* are therefore not retained** — their *scores* are, in
  `reports/challenger/<region>/schedule-<region>-challengers.json`, which is committed.
- ~~**No import-linter contract governs the four Prompt 2 packages relative to each other.**~~ **Closed 2026-09-10** — four contracts added; the six pre-existing `models -> pipelines` edges are grandfathered by name so a seventh cannot arrive silently, and inverting them remains open. The original text follows.
- **(original entry)** **No import-linter contract governs the four Prompt 2 packages relative to each other.** `domain`
  and `ports` are protected from all of them, but nothing stops `cascade` importing `models`, and
  `models` already imports `pipelines` — six import statements across three modules
  (`models/ensemble/protocol_runner.py`, `models/challengers/ntpp/schedule.py`,
  `models/challengers/gridded/challenger.py`) — an inward-facing model reaching into the
  orchestration layer. Unforbidden, and it should not be. The adapter-independence contract is
  likewise still written for the five original families and does not mention `groundmotion`,
  `exposure`, `vulnerability`, `cascade` or `storage`.
- ~~**The adapter-independence contract names five of ten families; `reporting` has no contract.**~~
  **Closed 2026-09-27** (ADR-0071): the independence contract lists every `adapters.*` package on
  disk, a unit test fails if a new family arrives unlisted, and `rupture.reporting` may import
  only `domain`. Code shared across families lives in two declared leaves, `rupture.adapters._http`
  and `rupture.adapters.fixtures`, which a contract forbids from importing any family, and a test
  fails if another top-level adapter module appears undeclared (ADR-0071 amendment). **Six cross-family adapter imports are grandfathered by name** —
  `groundmotion.openquake_scenario` and `groundmotion.openquake_event_based` into
  `hazard.job_builder` and `hazard.openquake_docker`, and `cascade.chamoli` into
  `groundmotion.distances` and `groundmotion.native` — so a seventh fails the build. Inverting the
  six is open. The two entries this closes follow unchanged.
- **`src/rupture/reporting/` is a new top-level package with no import-linter contract of its own**
  and no CLI mounting: the challenger figures are redrawn with
  `uv run python -m rupture.reporting.challenger_plots`. It reads committed JSON and writes PNGs,
  and nothing else imports it, so the exposure is small — but it is one more package the layering
  rules do not mention.

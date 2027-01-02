# RELEASE_STATUS

This ledger says what actually ran, and under-claims by
design. Last updated 2027-01-01; notes on suspended intervals, p-values and power figures added
2026-12-24 (every one is listed in `reports/inference/ANNOTATIONS.md`).

**Phase:** Prompt 1 (foundations) and Prompt 2 (challengers, loss, cascades) both complete. The
project was re-aimed at earthquake prediction on 2026-09-04; **that re-aim changed documents and
one gate, and changed no scientific result.** See § The re-aim.

Maturity: `not started` · `scaffold` (structure, no behaviour) · `stub` (runs, exits
"not implemented") · `working` (offline tests pass) · `validated` (ran on real data; the result is
recorded, whatever it was).

**Finished 2026-12-26: the simulation-noise audit** (ADR-0085, proposed). The published Türkiye and Nepal ETAS
forecasts average 1,000 simulated catalogues. Replacing that average with the calculated forecast of the same
fitted model raises the score by **+1.124 nats per target event in Türkiye** (35 windows that rebuild exactly, 207
events; +0.259 without the window issued 2023-01-26) and **+0.060 in Nepal** (32 windows, 26 events; −0.057 without
the busiest). Both exceed the registered 0.05. Nepal's published run was a favourable draw: fresh runs of the same size
average +0.31 on these windows (post hoc). The registrations are **weak**: the scores were public first. Against
the calculated forecast the three challengers' pooled Türkiye gains turn negative, and one window decides that sign
for two of them. The ensemble's own ETAS part is still simulated there; with both sides calculated its gain is about
+0.05 (post hoc, approximate). No published number was replaced, nothing was promoted, and this is not evidence that ETAS has
skill. A later, unregistered check found the gap to be simulation noise.

**Landed by 2026-12-26.** None of these changes a published forecast result:
the prospective ledger (ADR-0081, proposed), built and **not operating** (below); the repaired Nepal and
Türkiye baselines, not adopted (ADR-0084, below); calculated ETAS counts
(ADR-0077) and a batched ETAS simulator (ADR-0083), both proposed; only the audit above
calls the first, and only its later check calls the second; the recorded-event score, checked on synthetic catalogues only (below); and
stage 1 of the inference calibration (below).
The simulator's checks use synthetic catalogues; it needs a maximum magnitude that no ADR supplies.
**2026-12-30: one background law, as an opt-in** (ADR-0087, proposed). The calculated ETAS forecast can place the
parents of background aftershocks by the same smoothed law as the background itself. It is off by default, the
default is unchanged, and it agrees with the batched simulator on SYNTHETIC catalogues. **No forecast beyond the
committed test fixture was made with it and nothing was scored**, so whether it forecasts better is untested.
**2026-12-31: new forecasts are calculated, with that one law** (ADR-0096, the owner's decision). It covers `rupture forecast
issue` only. Published forecasts and scores are unchanged, `rupture evaluate schedule` and the aftershock service still simulate, and
nothing new was scored.
**2026-12-31: such a forecast now carries its diagnostics** (ADR-0077, amended), stored with the grid and printed in short. No rate changed. The
median, quantiles, chance of no event and the mean under a cap are not built. ADR-0077's statement that the count has no variance was
corrected: inside a region that holds, of the ten published refits, for Türkiye 2022 and 2023 only.
**2026-12-31: both ETAS programs can use tapered magnitudes, as an option** (ADR-0100, proposed). Nothing uses it: ADR-0080, which proposes the law, is
not accepted. Checked on SYNTHETIC catalogues only; nothing was fitted or scored. ETAS-I is refused with it.
**Also landed by 2026-12-31, all proposed and none run on real data for a result:** derivatives and E2's map for the recorded-event score (ADR-0091,
ADR-0092); comparison runners on calculated counts (ADR-0089, ADR-0094); a second repaired baseline (ADR-0090); a declared maximum magnitude for
ETAS and ETAS-I (ADR-0093); and refused metrics (ADR-0095). So the calculated counts now have more callers than the paragraph above
says: those runners and new forecasts. The batched simulator is also called by stage 2 of the calibration and by two synthetic checks, and by no forecast. [docs/HANDOVER.md](docs/HANDOVER.md) has the state of
each and what to do next.

**2027-01-01: a SYNTHETIC null of magnitudes that depend on the parent, with no verdict** (ADR-0115, proposed; [docs/MAGNITUDE_DEPENDENCE_NULL.md](docs/MAGNITUDE_DEPENDENCE_NULL.md)). Ran: two readings of the published procedure, apart; a plan committed before its code and corrected twice before any judged catalogue; 256 invented catalogues of each of sixteen worlds, ten with independent magnitudes and six with the dependence planted, in 1.28 processor hours; a second program agreed on fixed cases and a third recounted the tables. **One of nine marks fixed beforehand failed (K3)**, so by the plan the figures are description and there is no verdict. The worlds with large sequences and missing aftershocks miss the published share of early aftershocks, the rule of the authors' rate cap was guessed, and our version of the procedure or of the worlds is not the authors': it finds a planted dependence less often than they report of theirs. Three reviewers that wrote none of it found the first wording of the results wrong or one-sided in many places; it is corrected, and git history keeps the earlier text. Did not run: anything on a real earthquake or catalogue; the authors' code; the published result in its three periods together. It does not show whether magnitudes depend on their parents. Nothing was registered, scored or promoted.

**2027-01-01: a reading and a SYNTHETIC null of the foreshock traffic light** (ADR-0112, accepted 2027-01-02; [docs/TRAFFIC_LIGHT_NULL.md](docs/TRAFFIC_LIGHT_NULL.md)). Ran: two readings of the published procedure, apart, and 170,000 invented sequences with a constant b, of which 6,000 foreshock cases and 2,400 mainshock cases were judged in eleven kinds of catalogue; a second program recomputed every figure; all marks fixed beforehand were met, one of them (K1) under a reading settled after a rehearsal. Three reviewers found the first wording of the result wrong in several places, and results for reserved-period earthquakes in the reading records; both are corrected, and git history keeps the earlier text. Did not run: anything on a real earthquake or catalogue; the authors' program; the 2024 version of the method. It does not show whether the method works. Nothing was registered, scored or promoted.

**2027-01-01: a reading and a SYNTHETIC study of the 45-minute waveform index** (ADR-0110, accepted 2027-01-02; [docs/WAVEFORM_INDEX.md](docs/WAVEFORM_INDEX.md)). Ran: two readings, by AI agents apart,
of a published paper's main text, its earlier papers and its code, and 580,000 invented sequences. Did not run: anything on a real earthquake, a waveform, the paper's supplement or a list of earthquakes. The index was not
computed for any earthquake: no complete recipe could be written from what is published outside the supplement, which was not read. One of the study's seven marks failed, so it has **no verdict**; its figures are description. Nothing was registered, scored or promoted.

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
| `CompletenessField`, Mc(x, t) as a field | **estimated from a catalogue, read by nothing, 2026-12-24** (ADR-0074). `rupture.pipelines.completeness_field` fills the type: Mc(x) per grid cell from the nearest earthquakes, with a bootstrap interval, or `mc = None` with a stated reason. `rupture.domain.completeness_xt` composes it with the Mc(t) curve into Mc(x, t) and refuses a time before the field's window ends. **Only the validation code and the tests use either.** No forecast, gate or `Region.mc` does; every catalogue in the tree still has `completeness_field = null`, so `Catalog.labelled_scalar_only()` is true everywhere and `validate-catalog` does not require the field (ADR-0060 decision 2). Mc in use remains a scalar per region. The method is circular (it infers what a catalogue is missing from that catalogue); the station-based form is unbuilt. Held out in time against one regional Mc, 95 % block-bootstrap intervals: **better in California 2017** (+0.089 nats/event [+0.078, +0.101], 8,583 events, one quiet year split in half); **no gain in Nepal or Türkiye, and worse in the Gorkha split** (−0.146 [−0.203, −0.009]), where the slices lack the power to decide, so neither region has a usable field. **Mc(x, t) with the default curve did not beat Mc(x) at Ridgecrest** (−0.138 [−0.407, +0.207]; worse on days 3 to 14, and on day 0 to 1 by an interval that rests on only 4 blocks). On the poorly monitored side of a SYNTHETIC step the interval's upper end is below the true Mc in 47 % of cells, so it is not a safe threshold near a boundary. The California 2017 and Ridgecrest slices are downloaded, not committed: the offline suite skips its checks on them when they are absent, and the two full downloads have not been run since the command was written. `Catalog`'s time filters (`before`, `between`, `as_of`) still carry a field over unchanged and do not check its window against a cutoff |
| `Hypothesis` sum type (`RateForecast` \| `SimulatedCatalogues` \| `AlarmSet` \| `HazardFunction` \| `StateEstimate`) | **partly, 2026-09-10.** `HypothesisArm` names all five (`src/rupture/domain/hypothesis.py`) and `AlarmSet` is a real domain type with a real scorer. The other four arms have no type of their own; `ForecastGrid` is still the only other output shape |
| `Scorer` registry with mandatory baselines, power and minimum detectable effect | **partly, 2026-09-10.** `rupture.scoring.registry` exists, keyed by arm, and refuses an unregistered arm by name. One arm of five is registered. Exact power and minimum detectable gain are computed for every alarm score; **the pyCSEP N/M/S/L/CL path is not in the registry.** Power for the published N- and M-tests is reported separately (2026-12-24, `reports/protocol/consistency-power.md`); S, L and CL have none |
| Alarm scoring (Molchan, area skill score, probability gain against a clustering-aware reference) | **yes, 2026-09-10** (ADR-0063). `rupture.scoring.molchan` / `.alarm` / `.schedule` / `.power`, gated by `validate-alarm`, 83 unit tests. Not upstreamed to pyCSEP |
| ETAS-I as a fitted baseline | **fits and issues, not scored, 2026-12-24** (ADR-0066, ADR-0073 proposed). It has its own `baselines/etas-i/` layout, CLI choice and DVC stage. It has no log-likelihood, its fitted parameters are not validated, and it has not been compared with plain ETAS. Its `Mc(t)` is declared from outside; it is not Mizrahi et al.'s (2021) detection model |
| Pre-registration enforced by `git merge-base --is-ancestor` (ADR-0056) | **the gate, yes, 2026-09-27; the scoring link for experiments, yes, 2026-12-24.** `make validate-prereg` (`src/rupture/validation/prereg.py`, `rupture.preregistration`) validates every `experiments/<id>/preregistration.yaml` against the ADR-0056 schema, requires exactly one add-commit, fails an in-place amendment, classifies each declared test-data path, and the catalogue the experiment is scored on, as strong or weak (or the experiment as unverified, when that catalogue is not in git), and **fails** rather than skips on a shallow clone; CI now checks out with `fetch-depth: 0` so it can run. The gate now also refuses an uncommitted edit to a registration, and an `experiments/<id>/result.json` that does not name the registration beside it. `rupture.pipelines.experiment` runs the same check before it scores and refuses an alarm whose region, horizon, magnitude threshold, alarm fraction, model, issue time or reference model is not the registered one; `rupture alarm score` and `rupture alarm one-neuron` go through it. The catalogue, simulation count and seed are read from the registration, and an existing `result.json` is never overwritten. **Not covered:** the alarm's model id is its own label, so an alarm built from the targets and labelled with the registered model would be scored; test data edited after registration does not fail the registration; the scorers in `rupture.scoring` can still be called directly (`validate-alarm` does, to check machinery), and the rate-forecast schedules and challenger runs do not require a registration. The vintage replays (`rupture evaluate replay`) and the simulation-noise audit (`rupture evaluate simulation-noise`) do, through the same check, and the gate holds `reports/replay/` to it. **Ten experiments are registered, all weak:** two one-neuron (scored, both null), six vintage replays (two scored and inconclusive, four withdrawn unscored) and two simulation-noise audits (both run, ADR-0085) |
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
pre-registration file. (True on 2026-09-04; the dated sections below record what has started since,
the detectability harness included.) The re-aim produced a target, a map and a design. It has not
yet produced an experiment.

> **Note, 2026-12-24.** Prospective slow-slip timing (T7) has been assessed on paper and is not
> recommended as written ([study](docs/SLOW_SLIP_FEASIBILITY.md)). Its criteria cannot decide the
> question. For energy added to clock plus tremor, a strong precursor has power 0.13 to 0.22 at six
> episodes on a regular clock (SYNTHETIC). An audit of the published result on data to 2017 is
> proposed. No seismic feature was computed, nothing was fitted to data and nothing is registered.

> **Note, 2026-12-24.** A draft protocol exists for the two-hour GNSS precursor claim (T4,
> [protocol](docs/GNSS_PRECURSOR_PROTOCOL.md)). It recommends not running the test on the earthquakes
> that exist now: at a 1 % false-alarm rate, a precursor of the published size is detected in 3 to 22 %
> of runs, depending on how the threshold is set (SYNTHETIC precursors, real noise). No real earthquake
> was stacked, nothing is registered and no geodesist has reviewed it.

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

> **Note, 2026-12-24 ([ADR-0082](docs/adr/0082-inference-under-clustering.md), proposed).**
>
> - *p-values*: `interval-suspended`. Interval and p-value suspended: not shown to hold their
>   nominal level on a schedule of this length and concentration. The point value describes this
>   schedule. See ADR-0082; calibration test CAL-B decides.
> - *The contrast in* G *and in area skill between the two references*: `stands-as-description`.
>   Describes this schedule. No inferential reading is attached (ADR-0082).
> - *Minimum detectable G, the whole column, and "a powered null" with G = 1.34 below*:
>   `power-withdrawn`. Power figure withdrawn: it treats target events as independent, and events in
>   a sequence are not (ADR-0082). The null itself stands. "Powered" is withdrawn: the calculation
>   treats targets as independent.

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

- **It is not upstreamed.** ADR-0061 says the point of writing it is to offer it to pyCSEP, whose
  0.8.0 release plots a Molchan diagram and an area skill score for a rate grid but has no alarm
  type, no choice of reference (its alarmed fraction is a share of cells), no probability gain and
  no power, and floors the score at 0.5. An earlier version of this ledger and several documents
  said it could not score alarms at all; corrected 2026-12-24. Nothing has been offered. The
  import-linter contract that keeps
  `rupture.scoring` free of everything but `rupture.domain` is the preparation, not the delivery.
- **It scores no external claim.** The whole argument for this arm is that it is where somebody
  else's precursor claim can be adjudicated. No external claim has been submitted or scored, and
  ADR-0053's falsification condition — that no external group submits a hypothesis within twelve
  months — is untouched by this work.
- **It did not give the consistency tests their power figures.** `power.minimum_detectable_information_gain`
  exists and is tested, and nothing calls it from the pyCSEP path. (Since closed for the challenger
  comparisons, and for N and M on the 116 windows; see "Power for the consistency tests".)
- **It did not build ETAS-I** (since built: ADR-0066, ADR-0073), the reference ADR-0059 requires whenever sub-completeness events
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

A 40 % change in the headline rate and **no consistency-test verdict flipped** when the
unproven records were dropped.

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
- **`assert_available_before` is not wired into any pipeline.** (Since 2026-12-24 the vintage replay
  calls it on the catalogue it restores; no fit, issue or schedule does.) Turning it on would move every
  number in the ledger in a single commit with cause and effect entangled. Measure, decide,
  enforce — in that order, and only the first is done.
- **There is no vintaged store and `ObservationSource` has no adapter.** (Since then three
  catalogue adapters implement it, and one restores ComCat's past values; there is still no store.) Archived vintages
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
inconclusive for want of information. It is not free of simulation noise either: changing only the
seed of one arm moved the pooled figure by −0.15, more than the 0.10 the design aimed at, and all three
of that shift's intervals exclude zero. 200 simulations at one seed were too few here too. The first
window has identical inputs in both arms, so its delta is zero by construction, and it holds 81 of the
147 targets. Of the other 66, 54 are in the second.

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
without simulation, which does not exist in this tree yet. (Correction, 2026-12-27: it does now.
ADR-0077 calculates them and `MizrahiETAS.forecast` takes `calculated=CalculatedCounts(...)`. The
replacements are still not registered.)

The command compares a registration's arm, region, horizon, minimum magnitude and first issue time
with what it runs. **It does not compare the fit cutoff, the number of windows, Mc, the auxiliary
years, the simulation count or the seeds**, which a registration states in prose only. The report
records them all.

### What the repository does not hold

ADR-0072's figures for California and for the random sample were measured on two files that are **not
in the repository**. Regional networks contributed most of what they hold, and no grant to redistribute
those solutions was found. `rupture catalog download-history` fetches them (about 520 MB in all), and
`data/raw/comcat_history/manifest.json` records the original query, counts and digests.

- **The full downloads have not been run through the new command.** Its path is tested offline on
  committed Nepal records and online on one event. The original files, copied into place, pass every
  check. Whether ComCat still returns the same 4,009 and 421 records is unknown.
- **CI no longer checks** the California and sample figures, or the preference rule on events with
  several contributing networks. Those tests skip, naming the command, unless the files are present.
- The two scored replays used the Nepal and Türkiye bundles, which are still committed.
- **The committed bundles restate other catalogues' solutions, and whether they may stay is open.** USGS
  or NOAA issued every product in them, but some repeat values from ISC-GEM (CC BY-SA 3.0), GCMT, HRV,
  KOERI, DMN, Duputel or NDI. Records that do so are labelled with the catalogue they restate.
- **The drafted daily snapshots may not go to a public store**, because ComCat's responses hold
  contributed solutions (`docs/SCHEDULER.md`). The command refuses a store that git would track.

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

> **Note, 2026-12-27 ([ADR-0085](docs/adr/0085-simulation-noise-audit.md)).** The published gains
> in this table are against a simulated ETAS forecast. On the windows that rebuild exactly, the
> Türkiye ensemble gains +0.332 against it and −0.792 against the calculated one, or +0.555 and
> +0.296 without the window issued 2023-01-26 (post hoc). The ensemble's own ETAS part is still
> simulated there; with both sides calculated its gain is about +0.05 (post hoc, approximate).
> "Survives" says nothing about that.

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

> **Note, 2026-12-24 (ADR-0082).**
>
> - *Türkiye ensemble, point gain*: `stands-as-description`, `pending-reference`. To be examined
>   against simulated reference sets (ADR-0082). This figure stays; a new result will be printed
>   beside it.
> - *Its Student-t interval and block-bootstrap figures, and those of the other three rows*:
>   `interval-suspended`. The block-bootstrap figures are a resampling range, not a confidence
>   interval. Whether any interval holds its level on a schedule in which one window carries most of
>   the targets is not yet tested.
> - *"Survives" at every block length*: `verdict-suspended`. Verdict suspended, not reversed: it
>   rested on a statistic whose error rate is not established here. Nothing in this note says the
>   opposite holds (ADR-0082).
> - *Withdrawal of "significantly worse" for Nepal's gridded model*: `stands`. No interval now
>   relied on supports the original claim.
> - *Nepal ensemble null, Türkiye gridded null*: `stands-as-description`. A null is not evidence
>   that the two forecasts are equal. Its power is not established.
> - *Detectable effects, 0.456 to 1.61 and 0.339 to 0.54*: `power-suspended`. Detectable-effect
>   figure suspended with the interval it was derived from (ADR-0082). More likely too small than
>   too large, since the blocks resample a tail seen once. The direction of the finding — that the
>   nulls were weak — stands.
> - *No promotion decision moves*: `stands`. This rests on the point estimates and on a missing
>   region. It does not depend on any suspended interval.

**A defect in the power retrofit, found and fixed here.** `scoring/evidence.py` read
`target_events` from `pooled_information_gain` (198 on Türkiye) while taking the interval from
`pooled_paired_test` (217). They are different published quantities. The minimum detectable effect
was unaffected — the event count cancels out of `(z_alpha + z_power) x standard error` — but that
was luck, not design; `sd_per_event` was wrong by sqrt(198/217) and is now right.

**What this does not fix.** It re-intervals what was already scored. It rescores nothing, and it
cannot repair a schedule in which three quarters of the evidence is one sequence — the remedy is
more independent sequences, meaning more regions or a longer schedule, and California's is 6
windows of 55.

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

*Superseded 2026-12-24 (ADR-0073): issuance now works, and only the likelihood is still refused. The
paragraph below is the state as of 2026-09-10.*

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

As first written, M, S and CL were not pycsep's tests: pycsep conditions those on the observed
count (`use_observed_counts=True`) and the module drew a Poisson-varying total, with CL also
rescaling the rates. **2026-12-24: passing `n_observed` now gives the conditioned tests**, checked
against `csep.core.poisson_evaluations` itself: the same statistic on the same arrays, the same
null distribution, and the same rejection rate under a named alternative within Monte Carlo error
(`tests/unit/scoring/test_consistency_power_pycsep.py`). Without `n_observed` the old planning
figure is still returned, and still says nothing about a published M, S or CL result.

**Power of the published tests** (`rupture evaluate power`, alpha = 0.05, nothing refitted;
`reports/protocol/consistency-power.md`). Two of the five tests can be powered from what is in git:

| | N-test | M-test |
|---|---|---|
| windows with a figure | 116 of 116 (exact) | 57 of 116 (the other 59 had no target event, so no test) |
| median events | 0.81 expected | 1 observed |
| alternative | true rate 2x the forecast | true b lower by 0.3 |
| median power | 0.106 | 0.127 |
| windows with power of at least 0.8 | 2 of 116 | 1 of 57 |
| opposite alternative | true rate 0.5x the forecast | true b higher by 0.3 |
| median power | 0.001 | 0.014 |
| windows with power of at least 0.8 | 0 of 116 | 0 of 57 |

**A pass from either test in these windows is close to uninformative.** In 100 of the 116 windows
the forecast expects so few events that even an empty window passes the N-test, so it cannot
reject an over-forecast there at all. The median rate error the N-test would find at 80 % power is
6.8x. The windows ETAS failed are still failures of the test as published, but these figures and the
tests assume independent events. Clustering makes counts more variable than that, which at these counts
mostly raises the rejection rate, so some failures may be false alarms above the nominal 5 %. How many
is not known.

At these counts the M-test has almost no ability to detect a forecast that predicts too many large
events: it rejects one less often than its own 5 % false-alarm rate.

The M-test needs the forecast's magnitude marginal, which was not published for the yearly refits.
It has one unknown, the ETAS `beta`, which was solved from the recorded M statistics; one value per
fit reproduces all 57 to 1e-6, and the 2022 values match `docs/ETAS_BASELINE.md`.

**S, L and CL are blocked, not computed.** They need the forecast's spatial density per cell. The
grids are in `data/forecasts/`, which is not in git, and no committed file determines them.
Regenerating them means refitting, which was not done.

### Generic Reasenberg–Jones parameters for the aftershock service

`rupture.services.aftershock.generic` carries the Page et al. (2016) generic table for the 15
Garcia et al. (2012) tectonic regimes, transcribed from the USGS/SCEC `opensha-oaf` distribution
(CC0 1.0), with a Bayesian update of the regime prior over productivity `a` by the Poisson
likelihood of the aftershocks observed so far. There is no tuned weight: with no elapsed window the
posterior is the prior, with many events it is the sequence's own maximum likelihood.

Measured on the committed Gorkha and Kahramanmaraş evidence, refitting nothing: **day-1
observed/expected improves from 2.8–12.8× under-forecast to 1.4–6.4×.** Two honest qualifications
from review: the generic prior *alone* is worse than ETAS in one of the four windows
(Kahramanmaraş +1d, obs/ETAS 2.83 against obs/generic 5.29), and at the time no entry point
selected the new path.

**2026-12-24: the path is selectable, and plain ETAS is still the default.** The HTTP service, the
`forecast` / `validate` / `refit` / `serve` verbs and `RUPTURE_AFTERSHOCK_RATE_MODEL` take a rate
model, and a generic-path forecast is labelled `etas-mizrahi+rj-generic` with the composite's
snapshot hash (it previously carried the ETAS fit's). Run through the service's own evaluation at
the published settings, against the same observations at alpha = 0.05 over 18 windows: N-test
passes go from 5 to 6 and consistent magnitude rungs from 53 to 60 of 72. **All of that gain is
Gorkha** (2 to 3 of 9 passes, 24 to 32 of 36 rungs); Kahramanmaraş goes from 3 to 3 and from 29 to
28. The day-one count ratio improves in both. The level rests on an Mc estimated from a 1976 to
August 2026 window that includes both sequences, and it is sensitive to it: post hoc, an Mc 0.3
higher gives a day-one range of 1.0–3.5 instead of 1.4–6.4. The threshold was not switched. At the
published threshold it is still too low in
every day-one window, and it **breaks** three things ETAS got right: the Gorkha +7 d / 7 d N-test
(8.0 expected, 2 observed) and the Kahramanmaraş M ≥ 4.8 rung at +1 d for 7 d and 30 d. The
windows nest inside two sequences, so these are not 18 independent results. The ETAS column was
rerun and matched the committed counts exactly. `docs/AFTERSHOCK.md` § 8 proposes making it the
default for the first day only after a pre-registered test on unseen sequences; no such test
exists.

> **Note, 2026-12-24 (ADR-0082).**
>
> - *Observed/expected ratios*: `stands-as-description`. As above.
> - *N-test passes and "consistent" rungs, under either rate model*: `verdict-suspended`. Read
>   "consistent" as "not rejected by a Poisson test". The horizons overlap and contain the same
>   events; they are one family, not independent confirmations.

A rescaled grid now also carries honest provenance: review found `rescaled_to_total` returning
Reasenberg–Jones counts under ETAS's `model_id` and ETAS's `parameter_snapshot_hash` — the hash the
schedule's leakage check compares — via a `model_copy` that skipped validation. It now rebuilds a
validated grid as `etas-mizrahi+rj-generic` with its own snapshot hash.

### Prompt 2 import boundaries

Four import-linter contracts now govern the Prompt 2 packages relative to each other, closing the
Known-gaps entry below. They began as a ratchet: the six existing
`models -> pipelines` imports were excepted by name, so a seventh could not arrive silently.
The six were removed on 2026-12-26 by moving the schedule runners into `pipelines` (ADR-0086); no
model imports a pipeline now. The justifying prose was cut back in review after three of
its factual claims failed checking (`risk` does not import `cascade`; `run_ntpp_schedule` has three
callers, not two; the dependency-graph figures were stale).

### What was tried and thrown away

One further change was implemented in the same batch and **reverted rather than shipped**,
because review found it unsound. Recorded because a discarded attempt is evidence too. (Corrected
2026-12-27: three more entries stood here. They named code and data that have never been in this
repository, so they were removed.)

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

- **No forecast, fit, feature or score uses a GNSS position or a real-time feed record.** They are
  a data port, not an experiment, and not an adjudication of any GNSS precursor claim. (Since
  2026-12-24 the detectability demonstration below reads NGL positions, as noise.)
- **No archived vintage exists.** NGL availability is reconstructed from a documented lag;
  USGS and FDSN availability is the `updated` stamp on the current record. A record revised after
  an as-of instant is dropped, never restored to what it said then — the limit ADR-0064 records.
- **The adapter layout changed to keep the contracts honest.** Adding `observations` to the
  independence contract exposed eight imports into `catalogs`. The two catalogue-shaped feeds
  moved into `catalogs`, and HTTP fetch and fixture loading moved to shared leaves
  (`rupture.adapters._http`, `rupture.adapters.fixtures`) that a new contract forbids from
  importing any family. The by-name exceptions stayed at six (ADR-0071 amendment).

## Geodetic detectability (2026-12-24)

ADR-0076, proposed. `docs/DETECTABILITY.md` holds the method, every number and its limits.

| Component | Maturity | What actually ran |
|---|---|---|
| `rupture.geodesy` — how small a slow slip a declared detector would have found | working | surface displacements match Okada (1985) Table 2 to the last printed digit. On SYNTHETIC noise, 200 networks a row, the realised false-positive rate is 5.3 % at a declared 5 % with 40 independent calibration windows and 5.6 % with 24: slightly high, and not corrected |
| `rupture.pipelines.detectability_demo` — real NGL noise, Wasatch Front | working, **demonstration only** | 60 daily and 49 five-minute configurations for **one hypothetical fault patch**. With all stations, no filter and a 10-day ramp, 80 % power at zero lead needs Mw 5.72 [5.68, 5.75] (realised rate 3.9 %, 0.04 m of slip on this patch); stopping 7 days early needs Mw 6.47 [6.44, 6.49] (4.9 %, 0.47 m) |

What it did not do:

- **It is not a result about any earthquake or any published precursor**, Bletery & Nocquet's
  included. No earthquake origin time enters it. The numbers belong to one patch, one network and a
  detector that is told the right fault and the right ramp, which is the best case.
- **It is not pre-registered and no geodesist has reviewed it.** `docs/DETECTABILITY.md` lists 16
  choices that need one before any claim is made with it.
- **The declared rate is not exactly met on real noise.** At a declared 5 %, realised rates ran from 1.2 to
  8.4 %, so no threshold is quoted without its own.
- **The demonstration needs about 90 MB of downloads and does not run in CI.** CI tests the harness
  on synthetic noise and on a committed two-year, five-station cut, and holds the document's tables to
  the committed evidence.

## The one-neuron comparator (2026-09-27)

ADR-0059 names the two-parameter logistic of Mignan & Broccardo (2019, `contested`) and
distance-plus-slip as the mandatory comparator for any spatial aftershock claim. The distance
logistic is **implemented, and scored on two sequences only as a nearest-epicentre ranking**, which
does not depend on the fitted coefficients; distance-plus-slip is implemented and unscored.

| Component | Maturity | What actually ran |
|---|---|---|
| `rupture.models.comparators` — `OneNeuronAftershockModel` (`one-neuron-logistic`), `DistanceSlipAftershockModel` (`distance-slip-logistic`), `alarm_from_logistic` | working | 19 unit tests, offline, fitting on the committed ComCat California fixture (Ridgecrest box) and the Gorkha 30-day slice with the USGS NEIC finite-fault table; `assert_all_before` / `assert_issue_after_fit` fire on real timestamps. The fits are test fixtures, not results |

**Two pre-registered experiments, 2026-12-24, both null.** One alarm per sequence, issued a day
after the mainshock for the next 30 days, against the plain ETAS forecast already published for that
window (`experiments/one-neuron-*/`). Both registrations are weak: the data was already in the tree.

| | Gorkha 2015 | Kahramanmaraş 2023 |
|---|---|---|
| targets | 65 (M ≥ 4.7) | 150 (M ≥ 4.6) |
| alarm fraction of the ETAS measure | 0.210 | 0.204 |
| targets inside the alarm | 5 | 39 |
| **probability gain G** | **0.37** | **1.28** |
| p(G), one-sided, registered alpha 0.025 | 0.999 | 0.056 |
| power against G = 2, if targets were independent | 0.957 | > 0.99 |
| smallest gain detectable at 80 % power, if independent | 1.75 | 1.48 |
| area skill score (ETAS itself is 0.5) | 0.353 | 0.495 |
| p against random alarms on the same number of cells | 0.12 | 0.0005 |

**Nearest-epicentre ranking did not beat ETAS on either sequence.** With one feature the fitted
coefficients do not affect the ranking, so the logistic itself was not tested. **The power and
detectable gain are not bounds**: they assume independent targets, and 48 of Gorkha's 65 fall at or
after the 12 May M7.3. That weakens the nulls as much as it would a pass, so neither should be read as
ruling out G = 2.

> **Note, 2026-12-24 (ADR-0082).**
>
> - *The two power rows*: `power-withdrawn`. The nulls themselves stand.
> - *p(G) and the p-value against random alarms*: `interval-suspended`. As above.

- **Possible leakage.** One Gorkha anchor, `us20002bi4`, is nearest to 13 of the 30 alarmed cells, and
  the earliest version ComCat retains is dated 18 days after issue
  (`data/fixtures/comcat_history/nepal-2005-2015.jsonl.gz`). Not rescored without it.
- **Not evidence of skill:** against a uniform reference the same Gorkha alarm scores G = 3.49
  (p = 0.014) beside its registered G = 0.37.
- **Withdrawn:** the registrations' remark that the ETAS S-test failure "favours the hypothesis". The
  quantiles at 1, 7 and 30 days are 0.131, 0.883 and 0.003 (Gorkha) and 0.075, 0.006 and 0.037
  (Kahramanmaraş); the registrations quote only the last of each.
- Mc and b come from a 1976 to August 2026 window that includes both sequences, and the catalogue is
  the revised one.

`docs/COMPARATOR_ONE_NEURON.md` § Results lists the anchors. Corrected after review, 2026-12-24; no
score changed.

What it did not do:

- **It has not been scored on the protocol.** No CSEP window, no information gain, and two
  sequences are two. `reports/MODEL_CARD_one_neuron.md` is not machine-read by
  `validate-challengers`.
- **Its single feature is not Mignan & Broccardo's**, so these nulls are not about their model.
  Their two-parameter fit was on a scalar
  stress metric, which rupture does not compute; this one uses log distance to the nearest
  `mw >= m_main` training event. The functional form matches; the input does not.
- **Nothing requires it.** No scoring path refuses a spatial claim that was not scored against
  it, and no gate checks for it. ADR-0059's requirement for spatial claims is available, not
  enforced.

## Prospective forecast ledger (2026-12-24, revised 2026-12-26 and 2027-01-01)

**NOT operating (ADR-0081, proposed).** `src/rupture/prospective/` can issue, seal, verify and score
30-day forecasts, and one standard-library file lets an outsider check a ledger. It has been built and
rehearsed offline. No prospective forecast has been issued, no job is scheduled, no account exists,
nothing was published, and nobody has agreed to operate it. The numbers behind each line are in the ADR.

- **Rule file:** `src/rupture/prospective/verifier.py`, sha256
  `683f2fd732bbdeb0d3848c3edc8f1adc3d06f1c6aa993b592e3972ecb445c38c`. Checkers run this copy, never
  the one inside a ledger. No release has been tagged with it yet.
- **Rehearsed on past data only:** the California fixture box (6 slots, an ETAS test fit at 100
  simulations) and Türkiye (36 slots, two smoothed models), on catalogues downloaded in 2026. Neither is
  a result about a model. `docs/evidence/ledger_dry_run.json` names the commit and the rule that made it.
- **Decision rule tested directly:** each condition for a supported claim has its own test, on SYNTHETIC
  forecasts. The tests check the rule, not any model. Two independent
  reviews then found ways to make the page say "supported" for a copy of the reference, or forge the
  words. Every way they found is refused now and has its own test; others may exist.
- **Two known faults closed on 2027-01-01, as far as was tried** (ADR-0116, proposed; SYNTHETIC): a
  shortened page can no longer hide a second version, and a claim is judged on place only. Agents who then
  attacked it found other ways to cheat, most of them closed in turn. **Not shown to be safe:** a threshold, a
  depth range or a magnitude scale that works differently from place to place can still be exploited, and no
  claim about magnitudes can be tested any more (`docs/LEDGER_WEAKNESSES.md` §§ 2 and 5).
- **An operator can avoid a printed defeat** by stopping before the look, unless the registration says that
  this counts as not supported, or by spoiling the ledger, which the page reads as failed.
- **Never run:** the live ComCat fetch, a real timestamp request and the example scheduled job. ETAS at
  1,000 simulations was not timed.
- **Blocks any launch:** nobody has produced the independent, complete public-log listing that an on-time
  slot requires; models are not refitted on ComCat-only history; an ETAS that refits on a registered date
  is not built; there is no operator.
- **Slow by nature:** a challenger without a California fit, which is all of them, has a 23 to 38 % chance
  of a supported claim in a term of about three years if it registers 20 to 33 region-months (12 to
  26 % at 36), with no missed slot and if the future resembles the
  ensemble's committed months. Missed slots lower it sharply. Worked out with the former score, magnitude bins
  included, like the next point but one; not worked out again.
- **Limit of the error budget:** it covers only a reference that is exactly right, or wins that come no
  more often than half. In SYNTHETIC trials with a wrong reference, a challenger that was worse on average
  was supported up to 30 % of the time. A sharpened reference as a control stopped that case; it is
  recommended, not enforced.
- **Disclosed:** applied afterwards to the committed pseudo-prospective months, the rule would pass the
  log-linear ensemble against ETAS (34 of 51 won, 33 needed). It was settled with those numbers in view
  and no control was applied. That is not a finding, and no challenger is promoted.

## The dense benchmark, read and audited (2026-12-24)

ADR-0075 (`proposed`) and `docs/DENSE_BENCHMARK.md`. The EarthquakeNPP catalogues (Stockman, Lawson
& Werner, arXiv:2410.08226v3) can be read, and how much they could tell ETAS-I from ETAS has been
counted. **No model has been fitted or scored on them.**

| Component | Maturity | What actually ran |
|---|---|---|
| `adapters.catalogs.earthquakenpp`: ten datasets in eight files at one pinned commit, sha256-checked, with the published split dates | working | offline tests on a committed 400-row slice of WHITE_06 (CC BY 4.0). The other nine datasets are parsed only outside the offline suite |
| `rupture catalog fetch-earthquakenpp`: downloads a pinned file into the git-ignored `data/raw/earthquakenpp/` | working | one real download (SanJac_10, 2.0 MB) matched its pinned digest; ComCat_25 was verified from a local copy |
| `rupture.pipelines.baseline_discrimination`: counts and intervals under a declared Mc(t) law | working | development periods only; output committed as `docs/evidence/dense_benchmark_discrimination.json` |

What it found, on training plus validation, with the Helmstetter et al. (2006) law declared rather
than fitted: ComCat_25 holds 134 effective independent 30-day windows of 317 and SCEDC_25 54 of 354,
against 1.8 of 55 for the Türkiye schedule (Kish count, all target events).

What it did not do:

- **It is not a forecast comparison.** Whether ETAS-I beats ETAS on these catalogues is untested.
  Scoring needs a magnitude policy, a fitted Mc(t) and a declared evaluation measure first. The protocol in `docs/DENSE_BENCHMARK.md` is a draft and is not registered.
- **The published counts are not reproduced.** Seven of the ten datasets do not give their published
  training count at the pinned commit. The cause is unknown and has not been raised with the authors.
- **Most of the data is not here.** No redistribution grant was found for any file but WHITE, so
  the evidence cannot be regenerated from a fresh clone without downloading about 57 MB. That
  ComCat_25's own file parses is checked only by an opt-in integration test.
- **Counts and scores from these files may be published; their rows may not.** The owner accepted this
  reading of ADR-0062 on 2026-12-25 (ADR-0075 item 10). No rights holder has been asked.

## Regional inputs: the published Mc and the magnitude tail (2026-12-24)

An audit of three published inputs, and a proposed replacement for a fourth. **Nothing was refitted,
rescored or changed.**

| Component | Maturity | What actually ran |
|---|---|---|
| `rupture.pipelines.regional_mc_audit` and `rupture.reporting.regional_mc_audit` | validated | measured the Nepal, Türkiye and California catalogues; `reports/regional-mc-audit.md` is rendered from the committed JSON, and a test holds the two equal. The catalogues are not in git, so CI tests the estimators on synthetic magnitudes and does not repeat the measurement |
| `rupture.domain.magnitude_tail` (ADR-0080, **proposed**) | working | declares a tapered magnitude law for each region from published, dated corners. Offline tests only. **No forecast, fit or service uses it**, and its effect on any score is untested |
| `rupture.pipelines.plate_boundary_lengths` and `rupture.adapters.sources.plate_boundaries` (2026-12-31) | working | read the author's PB2002 step file and repeated every regional length, weight and polygon shift in ADR-0080 within tolerances committed first. **One declared check failed:** four of eight whole-Earth class lengths missed the 2004 paper's table by more than 0.1 %; a correction made afterwards explains two, and no region holds the others. Two labels in the registry are slightly wrong and change no weight. **The file has no licence and is not in git**, so CI checks the committed numbers and does not recompute them. The loader's own download failed (the server reset the connection); the file was fetched with `curl` and passed the loader's check. ADR-0080 is still **proposed** |

What the audit found in published work, all still open:

- **The published Mc is wrong for 1976 to 1994 in Nepal and Türkiye**, years the published fits train on.
  Of the events expected just above it, the catalogues hold 13 % and 11 %.
- **The published ETAS fits bias beta low.** They keep events from Mc but assume a bin edge at Mc − 0.05.
  Aligning the two would lower the Türkiye branching ratio from 1.04 to 0.88 with every other parameter held
  fixed, which is arithmetic and not a refit.
- **The Mc values and the aftershock service's b were estimated on data up to 2026-08-01**, past the fit
  cutoffs. That b comes from a catalogue containing the two sequences the service was validated on.

The effect on expected counts at the target magnitude has an unknown sign for Nepal and Türkiye. The fixes
need an ADR and a pre-registered run.

## ETAS-I issuance and the rebuilt baselines (2026-12-24)

**Plain ETAS reproduces.** The Türkiye and Nepal catalogues were rebuilt from the live providers and
refitted at 2022-01-01. Both fits match the published ones exactly: training-slice hash, parameter
snapshot hash, iterations and log-likelihood. The catalogues as a whole did change; nothing these
fits train on did. **California was not rebuilt.** Its published fit is still not backed by any
artefact.

**The artefacts are still not recoverable from a fresh clone.** They exist in one working tree.
`docs/DEPLOYMENT.md` lists remote options with sizes and costs. None has been chosen or provisioned.

**ETAS-I can issue a forecast (ADR-0073, proposed).** This is the package's variable-completeness inversion with an externally declared
Helmstetter et al. (2006) `Mc(t)`, not the rate- and magnitude-dependent
detection model that Mizrahi et al. (2021) also publish, which is not implemented; nor does it claim to
reproduce their `Mc(t)`. ADR-0059's reference is therefore only partly delivered. Each recorded source is weighted by
`exp((β − α)ΔMc)`, which issuance had fixed at 1. On 2,000 synthetic catalogues with known
parameters, the direct aftershocks issued from sources with `Mc` raised by up to one unit come to
0.998 ± 0.003 of the truth, against 0.604 ± 0.007 with the factor left at 1. Above one unit the
comparison has infinite variance and is listed without a verdict (0.954 ± 0.036). The statistic,
tolerance and seed were changed after three earlier runs at another seed had been seen, and then
committed before this run. The earlier issuance statistic had infinite variance; its likelihood
column already showed the bias (ADR-0073). The check is at true parameters: **whether an ETAS-I fit recovers them is untested.**

**ETAS-I still has no likelihood.** The obvious one is biased low, by 0.61 % ± 0.03 % on the same
catalogues, because a recorded event raises `Mc(t)` for its own aftershocks and a missed one does
not. `log_likelihood()` refuses, and ETAS-I fits persist `null` with the reason.

**Two ETAS-I fits exist at 2022-01-01.** Türkiye's is identical to plain ETAS, to the same snapshot
hash. Nepal's differs (branching 0.642 against 0.689, `a` 3.53 against 2.46), and three of its parameters
are outside the plausibility bands of `validate-etas`, which checks no regional fit
(`docs/ETAS_BASELINE.md` § ETAS-I). That is a difference between two fits, not
evidence that either is better.

**No comparison with plain ETAS has been scored, and no experiment comparing them is registered.** Two draft
registrations were revised after review and are not committed. The reason to wait is the baseline
itself: both published fits have `α ≥ β/2` (Türkiye 1.64 against 2.09, Nepal 1.31 against 2.35)
with no maximum magnitude, so the productivity of simulated events has infinite variance and the
seed can move a simulated rate. **How much this affects the published schedules has not been
measured.**

> **Correction, 2026-12-27.** Both drafts are now committed, still unregistered, in
> `experiments/_drafts/needs-expected-counts/`. The effect on the published 30-day schedules has been
> measured (ADR-0085): on the windows that rebuild exactly, the calculated forecast scores +1.12 nats
> per target event above the published one in Türkiye (35 windows) and +0.06 in Nepal (32 windows).

> **Note, 2026-12-30.** A runner for this comparison exists, `rupture evaluate etas-i`, and the vintage
> replays can use calculated counts too (ADR-0089, proposed). Both have run on SYNTHETIC catalogues
> only. **Nothing is registered and nothing real has been scored.** The ETAS-I of ADR-0073 can be calculated without a
> maximum magnitude only. The Türkiye fits at 2022-01-01 are then supercritical (branching ratio 1.044),
> so that comparison is refused unless the owner declares a ceiling above it. The runners report a
> paired difference and no interval, p-value or verdict (ADR-0082).
>
> **Later the same day (ADR-0093, proposed).** ETAS and ETAS-I can be fitted and issued with one declared maximum magnitude, as
> models of their own, and the runner can use them for both arms. SYNTHETIC checks only, against marks declared first. Recovery of the branching ratio and the background rate passes in both test beds.
> **Not everything passed:** `beta` recovery is unresolved in both beds, the brute-force weight check fails on its own standard error, and in the
> bed with `alpha` above `beta` one per-cell check fails (1.82 against 1.8) and one total is unresolved.
> A million continuations of a separate simulator, run afterwards, agree with the calculation in both beds. No real catalogue was fitted. By arithmetic on the committed fit, Türkiye's branching ratio at 2022-01-01 becomes
> 0.842 to 0.947 for maxima from 7.8 to 9.5. No maximum has been chosen, and later ETAS-I fits do not exist.

**What a comparison here could show is limited in advance.** No Türkiye training event before 2022
was recorded under a raised `Mc(t)`, so the two models should be identical until February 2023
enters the history. That leaves at most 49 of 217 targets able to carry a difference, all from one
sequence. In Nepal the raised events fall within one hour of the 2015 Gorkha mainshock (33 of 772).
A real test needs catalogues complete to lower magnitudes; `docs/DENSE_BENCHMARK.md` audits the
EarthquakeNPP ones, on which nothing has been fitted or scored.

## The repaired regional baseline: not adopted (2026-12-26)

`era-aligned-v1` (ADR-0084, **proposed, not for adoption as designed**) is a second, named configuration of
the Nepal and Türkiye ETAS fits. **The published fits, their numbers and the defaults are unchanged.**

- **What ran:** 40 refits on data before the 2015 and 2022 cutoffs, a check of the rule on synthetic
  catalogues, and an exploratory, unregistered comparison on 2015 to 2021 (validated).
- **Nepal scores worse:** -94.4 nats on 135 events, almost all in the windows around Gorkha. No interval is
  valid for it. Türkiye is unresolved.
- **The rule has known faults.** It missed an incomplete era in Türkiye at 2015, and on synthetic catalogues
  with a completeness step five years before the cutoff it makes b worse than the published recipe does.
- **A second version is designed and has not run on real data** (2026-12-30, ADR-0090, proposed). It keeps the early years in the
  background map and changes nothing else. That passed its marks on SYNTHETIC catalogues; two other repairs failed theirs and
  were dropped, so both faults above remain. Its comparison runner (ADR-0094, proposed) has run on SYNTHETIC catalogues only. Details of version 1: [ETAS_BASELINE_REPAIRED.md](docs/ETAS_BASELINE_REPAIRED.md).

## Inference calibration, stage 1 (2026-12-25)

**SYNTHETIC. Stage 1 of the calibration behind ADR-0082 (still proposed) has run to completion.
Nothing is adopted by it, no published figure changes, and every suspended interval, p-value and power
figure stays suspended.** The limits were frozen in `a108d0c` before any calibration code existed. It
reads no real catalogue and no real score. Evidence:
`experiments/_inference-calibration/2026-12-24-stage-1.result.json`.

- **The rank-test components and the test of the baseline's law held their level in every cell**
  (CAL-A, 4,000 schedules a cell). On this bed that is an implementation check. One dispersion cell
  sits exactly at its limit, 90 of 90.
- **None of the eight interval methods met the frozen miss-rate limits, at 55 or at 110 windows**
  (CAL-B). Design § 5.1 stands: no interval. The nominal 95 % t-interval missed in 10.2 % of quiet
  55-window schedules at the Türkiye exponents and 6.7 % at the Nepal ones.
- **The preference candidate failed CAL-D, as the frozen file expected.** With the baseline's mean
  right and its clustering wrong, it named the strictly worse forecast in more than 6.45 % of schedules
  in 47 of 1,536 cells, at worst 34.7 %. **No preference rule is adopted, for any model.** It passed
  where the clustering was right (CAL-C b, at worst 1.35 %), which does not rescue it.
- **"Two of three regions", for the test of the baseline's law, held its level** (CAL-C e, at worst
  5.75 % against a limit of 6.45 %).
- **CAL-E passed only because `not_rejected` is almost never issued.** The true law also never earned
  support, in any of 16 cells. This is not protection.
- **The three old procedures were shown to fail on this bed**: the t-interval on uncapped clusters
  (31.0 % missed), the withdrawn preference rule (23.8 % wrong) and the first revision's support
  verdict (64.8 % of forecasts with three times the clustering).

What it cannot show: Bed I has independent windows, one generation of offspring, no space and no fitted
parameter, so a pass means "not ruled out by Bed I". Stage 2 (Bed T) ran later: next section. CAL-G was not run, as
the frozen file provides. An independent agent recomputed every judged count and status and re-ran
20 of 6,880 batches exactly; no statistician has reviewed it.

## Inference calibration, stage 2 (2026-12-27, SYNTHETIC)

**Nothing is adopted, and no real score was read.** The plan was frozen before any code for it existed
(`experiments/_inference-calibration/2026-12-26-stage-2.yaml`); the result is beside it. It took 7.7 CPU-hours.

- **On a quiet 55-window schedule a factor of two is out of reach** (`CEIL-I`; 0.9 expected events a window). No
  procedure that reads only window counts can show, at 97.5 % confidence, that a right total beats one wrong by a
  factor of two as often as four times in five, even with the clustering known. The best possible is 38 to 62 %, by
  exponent set and direction. By the frozen rule a later file proposes no interval or preference method that
  reads window counts alone, for forecasts that differ in total on such schedules. A larger error can be seen: one about
  3.2 times too high is not excluded. Nor is a factor of two at six events a window or more, which is no evidence that a
  valid method exists.
- **Support is not available at 110 windows either, even at 30 events a window** (`GATE-110`, independent windows). The true
  law never earned it: the gate opened in 0 of 40 batches, 2,000 schedules, at each exponent set. The law is seldom rejected;
  the verdict is withheld for low power. The gate asks for 0.8. Against halved clustering the test has 0.73 (Türkiye
  exponents) and 0.26 (Nepal). Against doubled clustering it has 0.84 and 0.63.
- **The one-sided t bound fails** (`INT-TS`). It missed in up to 4.84 % of schedules, against a nominal 2.5 % and a limit of
  3.1 %. Four of 96 cells fail, all on the concentrated bed, where the ratio between the forecasts varies. It is not adopted.
- **The betting bound is not ruled out** (`INT-BET`). It missed in at most 0.28 % of schedules, so it is called
  conservative. It is *uninformative at a factor of two* in 9 of 12 settings: every quiet, concentrated and Bed T one,
  where it would show such a difference in 5 to 21 % of cases, and Türkiye at six events a window. It bounds the largest
  ratio of true to baseline counts in any window. Read as a bound on the gain it was wrong in up to 32 % of schedules
  when the baseline was too high in busy windows. It applies only where the challenger is one factor times the
  baseline in each window, declared in advance, and it can never support a challenger that forecasts less.
- **The rank tests held their level where windows depend on each other** (`RANK-T`, Bed T, 4,000 schedules a cell, 55
  windows). They may go on to design stage 3. This is for schedules fixed in advance.
- **A true law is rejected far too often on a schedule that holds a very large earthquake** (`DOM-T`: Türkiye exponents
  only, the 178 of 4,000 schedules with an event 3.2 units above the target threshold). The total rejects in 23 %
  against a nominal 5 % (99.8 % interval 14 to 34 %); the single-window component in 17 % and dispersion in 8 %, against 1.7 %;
  the test of the baseline's law in 17 % for a higher challenger and 13 % pooled, against 5 %. By the frozen rule those five are
  no condition in any comparison or promotion rule, unless the schedule was fixed before its period began. Location, and
  the test against a lower challenger, keep their standing. Too few Nepal schedules (56) qualified to measure.
- **Both positive controls fired.** The Poisson N-test rejected the true model in 19 % of busy windows.

What it cannot show: parameters are known, not fitted, which is the largest known gap. No bed has space, missed small
events or magnitude error. The maximum magnitude, 8.46, is a stand-in taken from ADR-0080.

How it was checked: an error in the judging code stopped the first assembly before any result was written; the fix
(`3680079`) changed no limit and no count. An independent agent then rebuilt the file byte for byte, recounted and
re-judged every row without the judging code, and simulated seven of its Bed I cells with its own program. It did not write its
own Bed T simulator. One INT-TS cell, 321 against 310, was partly unlucky; the other three fail clearly. The comparison of
detection rates with `CEIL-I`'s ceiling uses three standard errors, our choice, because the file names none; no rate was
above its ceiling. No statistician has reviewed any of it.

## Judging comparisons of places (2026-12-31, SYNTHETIC)

**Nothing is adopted, and no real score was read.** The plan was frozen before the code it judges
(`experiments/_inference-calibration/2026-12-31-spatial-v2.yaml`; [ADR-0099](docs/adr/0099-judging-spatial-comparisons.md), proposed).

- **Where ETAS-I and ETAS, as fitted for Nepal, put events could not reliably be told apart on simulated quiet schedules** (`CEIL-S`; a test that reads only the places of target events; each cluster is one place drawn from the map). At 0.9 target events a window, the best possible test at 97.5 %
  confidence finds a correct ETAS-I in 4 to 10 % of 55-window schedules and 5 to 14 % of 110-window ones. With the size
  measured in an ordinary period it needs about 600 to 710 years to reach 80 %. It is also out of reach at 6 events a window and on concentrated
  schedules, and at the drafted experiment's 66 events even if every event is counted as independent evidence (6 to 14 %). At 30 a window the larger size measured is within reach.
- **`CLUSTER-BET` (one vote per new cluster) fails**: in 320 of 4,000 simulated schedules it claimed one of two forecasts that tie over all
  events, against a limit of 139.
- **`WINDOW-BET` (one vote per window) is not ruled out at 55 windows, and is weak.** At most 62 such claims in 4,000. It never found a correct ETAS-I. Its claim
  is not about information gain, and it leans the same way as `CLUSTER-BET` in the setting that broke that one.
- **The first run failed its accuracy check.** The code was repaired as the plan allows, with the first counts in view, and every row was run again. The verdicts on
  the methods' error counts were the same both times.

Limits: places only, not how many events occur; known parameters, one flat background for both forecasts, ETAS-I without its weights on past events, five schedules behind each size. An
independent agent recounted every row and simulated the main ones again with its own program. No statistician has reviewed it.

## The recorded-event score (2026-12-26)

A score for catalogues that miss small events after large ones (ADR-0078 and ADR-0079, both proposed).
**Checked on SYNTHETIC catalogues only. No forecasting model was fitted, and no real catalogue was scored.** It is not
a likelihood, and nothing in the forecasting pipeline calls it.

- At true parameters ETAS-I scores **0.0039 ± 0.0005 nats per target below plain ETAS** (200 catalogues made
  from ETAS-I's own assumptions).
- **Gate S2(a) is not met.** It asks ETAS-I to recover half of what plain ETAS loses by not seeing the missed
  events. At true parameters no forecaster on recorded events could recover more than about 34 %
  [31 %, 37 %] on average (60 catalogues). What the gate should ask is the owner's decision.
- **Gates S1(c) and S1(f) are met on rows before 1998** by a fast pass added on 2026-12-30 (ADR-0088, proposed): 62 to
  72 s of processor time and 0.40 GB on SCEDC_20, on a shared, busy Mac mini M4, against limits of 120 s and 8 GB. Wall time
  was 81 to 147 s. The exact pass takes 196 to 318 s there and took 515 s on a laptop. The fast pass agrees with it to 2e-14 nats per target in the compensator, at
  declared parameters, not fitted ones. No score was printed. It had no derivatives; the next point adds them.
- **Derivatives of the score exist since 2026-12-30** (ADR-0091, proposed), for E0 and E1 in their nine parameters and the weight's exponent. A pass
  with them costs 1.41 to 1.44 times one without for E1 on SCEDC_20 before 1998, and 1.70 for E0. On SYNTHETIC catalogues they match
  finite differences to 1e-8, 72 of 72 fits converged, each to its catalogue's best score, and over 12 catalogues an arm no parameter's mean error passed
  the declared 4 standard errors (3.1 at worst). **No model has been fitted to real
  rows with them.** The adaptive models have none.
- **E2's background map exists since 2026-12-30** (ADR-0092, proposed), with derivatives in its two parameters. On SCEDC_20 before 1998 an E2 pass takes 86 to
  90 s of processor time, and 100 to 127 s with all twelve derivatives. On 12 SYNTHETIC catalogues with a clustered background the fits recover the map
  as closely as declared, but **the design's recipe, E2 started from E1's optimum, stopped 1 to 13 nats below a better score on 11 of the 12**.
  A better start leaves biases in the aftershock parameters (the kernel's `d`, an area, 18 % low, which is 9 % in distance; 5 standard errors).
  Where the background is truly uniform, E2 does not find that out: `w_b` averages 0.21, and it gains nothing held out. No real row has been fitted.
- **A numerical flaw near `ω` = 0 is repaired since 2026-12-31** (ADR-0098, proposed). For a tiny positive `ω` the Omori integral divided a rounding error by `ω`. It is now right to about
  1e-12 across the box of a fit, and nothing at `ω` ≤ -1e-100, 0 or ≥ 1e-4 moved a bit. No published fit, score or forecast had such an `ω`; one published accuracy check did, and gets better.
  One declared mark failed, in code left as it was: the relative accuracy of a tiny early share of aftershocks for `ω` near -0.9. The pinned `etas` package keeps the flaw.
- **The first fit to real rows has a protocol and a runner since 2026-12-31, and has not been made** (ADR-0097, proposed). On 24 SYNTHETIC catalogues that the choice of
  starts did not see, the declared starts of E0, E1 and E2 missed the best known score on none. **With places rounded to 0.01°, on more clustered catalogues, two starts of E2 agreed up to 39 nats too low**, so E2 runs all five.
  The 24 have 600 to 1,000 targets and E2's own form; the real rows hold 23,170 and follow no such form. The score has no upper limit as the kernel's `d` goes to 0 where epicentres coincide, so `d` gets a floor of 0.1 km² and
  E2's `σ` one of 2 km. Three of the four marks on the floors passed. **B3 failed**: without floors `σ` collapsed on 8 of 8 catalogues, but `d` on only 4.
- **The gates of the T5 forecaster could seldom be passed as written** (ADR-0101, proposed, 2026-12-31; SYNTHETIC numbers and published values, no row read). Gate S2(a) is very unlikely to pass whatever the
  gain is (one parameter set, true parameters; fitted later in two worlds, and not met there either: ADR-0103, below), S2(b) stops two of the three published exponents and S2(c) all three. How much the rule of no tolerance over 18 consistency comparisons adds is not known. Behind them, a gain has to be 0.042 nats an
  event to pass half the time at a standard error of 0.013; the published exponents allow 0.014 to 0.022. No threshold was changed, and nobody has decided what to do about it.
- **The comparators C1, C2 and C3 are built, with their fits** (ADR-0101, proposed, 2026-12-31). On SYNTHETIC catalogues all eight declared marks passed: exact nesting, agreement with a slow second calculation, no look-ahead in any bit, and
  recovery of their own parameters. A mark of the follow-up, F2, failed: the check catches a C3 that looks a day ahead in its rates (50 of 100 instants) but in its window totals only 3 times, where 10 were declared. The comparators themselves looked ahead at none. Where aftershock productivity was made to fall to 0.6, C2 gained 0.018 ± 0.003 nats an event over a base that does not adapt. They have run on no real row. A C3 fit costs hundreds of passes, more than the design assumed. With a branching ratio near 1, as published, C3 can lower productivity but hardly raise it; the test setting (0.6) hides that.
- **Whether ordinary clustering can produce the published EEPAS gain: no verdict, one mark failed** (ADR-0108, 2026-12-31, accepted 2027-01-02; SYNTHETIC, no row read). Of seven marks on 2,160 invented catalogues K6 failed: the main geography gives PPE 1.37 nats over an even map, where the paper has 1.67 and 0.25 was allowed. Both verdicts are withheld.
  As description: in the two geographies that match, worlds without precursors gave EEPAS 0.67 and 1.25 nats a target over PPE in the fit and 0.59 and 1.06 in the test (published 0.54 and 0.81). Worlds without clustering did the same, so in these worlds the cause is a sharper map; neither geography copies the paper's pattern in its test years. With precursors planted, a comparison with ETAS found them in 36 to 47 % of worlds at 19 targets, or 41 to 59 % with a sharper background. The plan called such figures an upper bound; that was wrong.
  The published gain over strain-rate models was not simulated. No real test is proposed. The code (`rupture.models.eepas`) is called by no command. See [EEPAS_NULL](docs/EEPAS_NULL.md).
- **Counting only events larger than the last one was tried as a fit that needs no completeness curve, and is left out of the first fit** (ADR-0107, 2026-12-31, accepted 2027-01-02; SYNTHETIC, no row read). It is our construction from the abstracts of ETAS-positive (van der Elst & Hainzl 2026), whose paper we could not open.
  The events it counts are complete by construction when detection is sharp and the same everywhere; undetected parents still made it read about a tenth too many direct aftershocks, about as plain ETAS told the curve does. Three worlds, 30 catalogues each, two forms: against ETAS-I told a curve 0.3 too low the simpler form (P1) was less biased in one world and more biased in one, and the form closest to the abstracts (P2) less biased in one and more in none, where the plan asked for two and none.
  P1 forecasts worse than plain ETAS that is told the right curve, by 0.007 to 0.015 nats an event (below the relevant 0.02 in two worlds, open in one), and better than plain ETAS that takes the catalogue as complete, by 0.014 to 0.058; P2 is behind P1 on both. One sharp law of detection, 1,200 days a fit. Against plain ETAS told a *wrong* curve it was compared after the run, in two of the three worlds. See [ETAS_POSITIVE](docs/ETAS_POSITIVE.md).
- **The predictability budget was tried, and no way was found to measure what is left beyond ETAS** (ADR-0105, 2026-12-31, accepted 2027-01-02; SYNTHETIC, no row read). Two routes to the true budget agree, for four laws in time and two of them in space too, **at the second run**: the first ended in "no verdict", because the
  calculation's step in distance was too coarse, and is published. When ETAS is the true law, two of three estimates of its own budget came within 25 % nine times in ten from 300 events, and the simplest from 1,000. Three of the marks failed: the over-performance diagnostic flagged a richer law, worth 0.09 nats an event, in 1 of 40 and 0 of 12 catalogues;
  the statistic meant to measure the gap scattered too much, and a reviewer showed that it does not measure the gap at all; and ETAS and ETAS-I could not be told apart in the worlds tried. One richer law, up to 3,000 events. A budget made this way describes ETAS and not the Earth, and no run on real rows is proposed.
- **Telling the fit about missing events helps; ETAS-I's source weight does not, in the two worlds tried** (ADR-0103, proposed, 2026-12-31; SYNTHETIC, no row read). Models were fitted on 1,200 days and scored on the next 600, about 15 % of events missing, in two worlds (ADR-0078's parameters; near published Californian ones).
  ETAS-I beats plain ETAS that takes the catalogue as complete by 0.017 [0.013, 0.022] and 0.022 [0.015, 0.030] nats an event (32 catalogues each) and recovers 13 % and 11 % of its loss, where gate S2(a) asks for half. Plain ETAS whose fit is told the completeness curve beats ETAS-I by 0.0045 [0.0030, 0.0060] and 0.0097 [0.0072, 0.0126]
  (96 each), and by 0.15 and 0.17 with the declared curve 0.3 too high (25 each, of 40 declared: the compute ceiling came first). An independent program agrees in sign and size. No fit reads `α/β` right. E2 and the pinned package were not run, fits were small, and nothing here is about real earthquakes.
- **No rule tried supports a "beats" claim for a T5 that adapts to each sequence** (ADR-0102, proposed, 2026-12-31; SYNTHETIC, times only, no row read). Of three rules, two failed the limit on false claims and the third
  finds the published effect in 4 to 18 % of runs on 59 sequences. What is proposed instead is one measured gain on 1990 to 1998, described and not judged; at published parameters it is expected to be 0.009 to 0.018 nats an event. Nothing is registered, and the device is not built in the recorded-event engine. *(Built since: next entry.)*
- **The device that adapts to each sequence is built, and shows almost no false gain on SYNTHETIC catalogues** (ADR-0106, proposed, 2026-12-31; no row read, nothing registered). Six cells of 21 catalogues where no sequence differs from another (missing events, long ruptures, both; two published sets of exponents; fitted bases) give a mean of
  −0.0002 to +0.0007 nats an event, highest upper limit 0.0024, against a bar of 0.0045 declared before the code; adapting switched itself off in 90 of 126, and of the other 36 four show 0.0045 or more and one 0.009 or more. Where sequences differ as published the gain is 0.0176 [0.0102, 0.0283], one set of exponents. All six marks on the code pass. **Not settled:** a wrong completeness curve (2 catalogues; the ceiling came first), a base whose `α` is too high, and the gain over plain ETAS (not run).
  The runner for real rows refuses whatever is committed, because no scorer is registered for this score; it has run on no real row. See [SEQUENCE_CHECK](docs/SEQUENCE_CHECK.md).
- **Told a badly wrong completeness curve, that device was not found to mislead, by 0.0001 in one condition; given an `α` that is 0.3 too high, it does mislead** (ADR-0109, proposed, 2027-01-01; SYNTHETIC, no row read, nothing registered; exponents of R44 only; the same 21 simulated processes as the entry above, so not a second independent test). The model was told the published curve while the truth was the curve that passed this project's checks, 1.6 magnitude units higher after an hour. With nothing to find: +0.0003 [−0.0002, +0.0009] nats a target under the fitted gradual law and +0.0001 [−0.0003, +0.0005] under a hard threshold, bar 0.0045, 21 catalogues each; with the published differences 0.0172 [0.0094, 0.0279], against 0.0176 with the right curve.
  **The verdict hangs on one reading**: under the hard threshold with a limit of 0.98, what the wrong curve adds at a fixed `ψ` of 0.1 is +0.0022 [−0.0003, +0.0044], 0.0001 under the bar, and a basic, normal or 99 % interval, or one of five bases left out, would make the outcome "not settled". A false gain of 0.003 would have passed the verdict. **A base whose `α` is 0.3 too high shows 0.0060 to 0.0078 where there is nothing to find.** ETAS-I told this curve is 0.012 to 0.015 behind plain ETAS told the same, so the adapted ETAS-I less plain ETAS is +0.0024 [−0.0043, +0.0102], not settled; about a fifth of the gain found is repair of ETAS-I on one sequence of 12 targets. **Did not run:** plain ETAS on the right-curve catalogues (stopped at the ceiling of 4 processor hours with 18 of 42 catalogues; judges nothing), the exponents of R78, the opposite direction, the effect under the hard law, `α` too low or too high by less than 0.3. The runner is unchanged. See [SEQUENCE_WRONG_CURVE](docs/SEQUENCE_WRONG_CURVE.md).
- **The go-or-stop check of that device ends in the advice to stop** (ADR-0114, proposed, 2027-01-01; SYNTHETIC, no row read, nothing registered). Plain ETAS as the model corrected, new histories, 21 catalogues a cell, 4.486 processor hours. With nothing to find: −0.0003 [−0.0008, +0.0001] nats a target with R44, −0.0001 [−0.0004, 0.0000] with R78, 0.0000 under the harsher law. With the published differences: 0.0110 [0.0058, 0.0164] with R44, 0.0386 [0.0290, 0.0528] with R78, and 0.0061 [0.0022, 0.0098] under the harsher law, **not settled** against the bar of 0.0045.
  An `α` 0.3 too high shows 0.0058 with nothing to find; 0.1 and 0.2 either way stay under the bar on average (at +0.2, 2 of 21 single catalogues do not). A guard that reads only the fitted years let 2 of 21 such errors through and stopped 2 of 42 honest runs, **exactly at two of its limits, by the same two catalogues.** **The advice rests on the value question, not on a fault of the tool:** no action was found that depends on the number, and 15 of 21 single catalogues with the effect reach 0.0045 where 17 were asked.
  One mark failed as worded (a stored input rounded to seven digits) and was read on the full input by an amendment made before the first counted catalogue. **Did not run:** models fitted on a catalogue's own nine years, an error of 0.3 with R78. The runner for real rows is unchanged and refuses. See [SEQUENCE_GO_OR_STOP](docs/SEQUENCE_GO_OR_STOP.md).
- **Practice worlds: one command scores anybody's model on made-up catalogues, and on them the repository's network found one planted pattern of two** (ADR-0111, 2027-01-01, accepted 2027-01-02; SYNTHETIC, in time only, no row read, nothing registered). 200 catalogues in each of 28 cells, 125 to 8,000 training events, 500 test events each. Where ETAS is right the network shows no false gain (−0.0013 to −0.0034 nats an event against fitted ETAS). It found the first planted pattern (aftershocks made to start later after larger events) from 250 training events on, 66 % of what could be found at 1,000;
  it did not find the second at any size (productivity made to differ between events of one size), which its form cannot express. The first success depends on where the pattern lies: with all delays ten times shorter it was not found at 250 or 1,000 events (200 catalogues each, after the result, not judged). The simple comparator C2 did, 25 to 31 % of it from 2,000 events. **Not a blind test:** trial runs had shown the first pattern being found before the plan was written. One pattern of each kind, one strength each, one network. A mark failed once by a fault in the check, and the reference ETAS was made stronger before judging. Not run: a map, weaker patterns (a network that can adapt: next entry). `uv run rupture practice score FILE.py:CLASS` takes no data and is not a gate. [First page](docs/PRACTICE_WORLDS.md).
- **A network trained beforehand on made-up catalogues finds both planted patterns from 125 events on, no better than plain models told the same** (ADR-0113, proposed, 2027-01-01; SYNTHETIC, in time only, no row read, nothing registered). 100 catalogues a cell (50 at 8,000 events), six worlds, judged after a pushed freeze. *Hidden*: 0.005 to 0.006 nats an event above the best of four plain models with the same prior, at every size; **a fifth, which gives each event its own productivity and was added by a reviewer after the result, is level with it at 125 events and 0.003 above it at 1,000.**
  *Clock*: 0.002 to 0.006 below the best of the four. *Missing*: 0.003 to 0.005 above every plain model, by learning the catalogue's gaps, which none of them can express. Where ETAS is right: 0.001 to 0.002 lost against fitted ETAS from 1,000 events on. **ETAS with numbers outside the training range: 0.004 to 0.006 lost from 500 events on. A world sealed before training: no better than the best of the four, and 0.018 to 0.040 behind the present network with 250 to 2,000 events.** The same network fitted to one catalogue only never found *hidden* and was a poor fit. Not run: a map, the fifth model at 8,000 events. A plain model that knows of missing events and a check for a catalogue outside the range: next entry. [First page](docs/PRETRAINED_NETWORK.md).
- **One plain model told beforehand beats fitted ETAS with few events, as the told models before it do; told wrong it loses to a generic rival, and its warning is silent where it loses** (ADR-0117, proposed, 2027-01-02; SYNTHETIC, in time only, no row read, nothing registered, no range set for any region). 1,860 catalogues in 43 cells, eleven worlds, three sealed until a pushed freeze, judged once. Laws from the told range: +0.030, +0.021, +0.014 nats an event over fitted ETAS at 125, 250, 500 events (each catalogue limited to ±0.1; ahead in 70, 71, 61 of 80) and +0.020, +0.017, +0.014 over ETAS with a mild generic penalty.
  **ETAS told no range, which averages over what fits and reads on, gets most of it with 125 and 250 events** (0.024 of 0.030, 0.013 of 0.021) **and two fifths at 500** (0.006 of 0.014): the model is level with it where ETAS is right and 0.008 to 0.013 above it where its own three parts are there. Where laws come from its range it is not clearly above the best earlier told model at any size and level with the network of ADR-0113; with 125 to 500 events it is better than every earlier plain model where events go missing. Told wrong (six laws, eighteen cells, 125 to 500 events): no loss that matters against fitted ETAS in 17, not settled in 1; **against the generic rival a loss of 0.003 to 0.005 in 8 (four of the six laws), not settled in 2, and a lead in the other two laws (0.002 to 0.005 and 0.041 to 0.049).** **The warning was silent in 41 of the 44 catalogues told wrong on which the model was more than 0.01 below the better ETAS**; false alarms 15 of 300; it went off clearly more often in two laws where the model was not losing, and handing over there cost 0.004 to 0.017.
  After the result a reviewer's ETAS, told nothing and fitted again after every 50 events, got 0.018 of the model's 0.029 at 125 events (40 catalogues, no verdict). Two checks failed by the letter (equality with `etas-prior` to 4.5 × 10⁻⁹ where 10⁻⁹ was asked; the ranks of one interval test as the plan wrote it). **Did not run:** 1,000 and 2,000 events outside the range, `adaptive-prior`, the switched-off runs beyond 20 catalogues, a law far outside the generic rival's own wide law, a map, any real region. No built-in name in `rupture practice score`. [First page](docs/TOLD_BEFOREHAND.md).
- **One test of the aftershock table's chance of an equal or larger earthquake passed the marks on made-up worlds, and fails in others where zones are not independent; nothing was counted and the advice is not to count** (ADR-0120, proposed, 2027-01-02; SYNTHETIC, no row read, no earthquake counted, nothing registered, the service unchanged). Four tests named beforehand, 20 kinds of world, 102,000 worlds drawn once from held-back seeds. A zone-robust test calibrated on the table's own weights says "too low" in at most 2.6 % of the six worlds the plan calls right (mark: 3.4 %) and in up to 4.8 % of the plan's other worlds where the table is also right (mark: 10 %); it finds a table low by 2 in 88.5 % at 1,000 cases in 50 zones with a tie of one half; 79.6 % at 500, under the mark of 80 %; 55.4 % at 1,000 under a full tie. The exact test for independent cases says "too low" in up to 17.4 % where the table is right.
  **After the result, a reviewer's worlds broke the passing test:** with every case's chance exactly the table's, but zones alike in groups of five, or by region, or sharing a tenth worldwide, it says "too low" in 8 to 16 % (the author's own check: 10 to 13 %, against 1.5 % with independent zones; an attacker's script run once, and a check of three worlds at one size). **What else the pass does not carry:** against the printed chance the test says "too low" in 34.0 % of worlds where only the table's own selection is at work (a factor of 1.22), so a "too low" would not say by how much; with 10 zones, 1,000 cases found a factor of 2 in about a third of worlds; the worlds are the table's own model, with place as a cell and zones made up; the test was chosen after the plan's attacker had simulated it on other seeds. **Did not run:** anything on real earthquakes; a table that is too high; a world with the draft rule's own blocking distances; more than 1,000 cases. A draft counting rule with seven open fields and a program that prints one word exist; the program refuses every real list and no approval exists. [First page](docs/LARGER_AFTERSHOCK_CHANCE.md).
- **A power-first review finds no experiment on real earthquakes that is a go today** (ADR-0104, proposed, 2026-12-31; arithmetic on committed counts and published values, no row read, nothing run or registered).
  It is a judgement about what could be detected, not a finding about earthquakes. Two of its five marks failed: 1.512 against 1.48, a rounded input; and two figures that a second program did not confirm within 2 %, since corrected. No expert has read it. See [PROGRAMME_REVIEW](docs/PROGRAMME_REVIEW.md).
- Gate S1(e) is met in two halves from two runs: the held-out ratio on 4,000 catalogues (0.9978 ± 0.0017
  [0.9944, 1.0013], tolerance 0.005), not on the 200 the gate names; time-rescaling on the original 200.
- The source weight for `α > β` stays unresolved by simulation where completeness is more than one unit
  up: 0.996 ± 0.018 on 20,000 fresh catalogues.
- A completeness curve was fitted on ComCat_25 rows before 1998 and fails one of the design's criteria
  ([COMPLETENESS_CURVE](docs/COMPLETENESS_CURVE.md)). The code refuses Californian rows from
  1998-01-01 on.

## Metrics that reward no skill (2026-12-30)

`validate-prereg` refuses AUC, accuracy, F1, RMSE, MAE, the parimutuel score and random splits by name in registrations, results and
reports, and a new registration must fix its metric ([ADR-0095](docs/adr/0095-refuse-metrics-that-reward-no-skill.md), proposed).
SYNTHETIC: a forecast with no skill scores 0.995 accuracy and 0.90 AUC, and −0.006 nats per event against the baseline. All 668
committed files pass unedited. A renamed metric in a report still gets through; the record lists the rest.

## Prompt 1 — foundations

| Component | Maturity | What actually ran |
|---|---|---|
| Repository, CI, tooling | validated | `uv`, ruff, `mypy --strict`, import-linter. The **offline job** — lint, typecheck, the offline suite and the language, contract, catalogue, ETAS and evaluation gates — has been green on every push. The **bootstrap commit's overall check was red**: `d67a25d` wired the Docker `hazard-integration` job to run on pushes to `main` before any hazard adapter existed, so `validate-hazard` failed once; `42dcd28` narrowed the trigger and every push from `a6a4dce` onward is green. Two further runs show as cancelled by the concurrency group. The claim is "the offline job green on every push", not "CI green on every push". **Note, 2026-12-31:** that claim describes the early history. Later branch pushes have failed, and three runs were cut off at the 30-minute limit. The offline suite is now a job of its own, in three parts, beside the gates (pull request 47); OpenQuake still runs on `main` only |
| Governance docs, 37 ADRs at this commit | validated | the evaluation protocol was committed **before** any model in this repository was fitted (protocol 02:43, first ETAS adapter 03:26) |
| Language gate | **removed 2026-09-04** | it did pass tree-wide while it existed, and a seeded violation failed it. It was deleted with the positioning it enforced (`b641034`); ADR-0034 is superseded by ADR-0053. Nine gates remain |
| Domain + 19 contracts | validated | drift-checked in CI; `avoided-loss.v1` reconciles with the sibling `serac` and is proven by tests that parse serac-shaped payloads |
| Catalogues (ComCat, ISC, GCMT) | validated | three built 1976→2026: California 110,766 events, Türkiye 7,038, Nepal 2,728 |
| ISC-GEM adapter | working | parser only; the download is form-gated and was never fetched, so no ISC-GEM data is in any build |
| ETAS baseline | validated | converged fits for all three regions at cutoff 2022-01-01; parameters published in `docs/ETAS_BASELINE.md` |
| CSEP harness + pseudo-prospective schedule | validated | 116 scored windows; every leakage assertion held; four injected violations correctly refused |
| OpenQuake adapter | validated (CI only) | the bundled demo runs in the pinned container in CI with `RUPTURE_HAZARD_REQUIRE=1` so a skip fails the job. **Never completed on this machine** — see gaps |
| Docker image, job manifests | image working (CI only, amd64); manifests scaffold | manifests schema-validated, none run in the image. **The image was first built and run on 2026-12-31**, in GitHub Actions ([run 53038493882](https://github.com/dizzy1900/rupture/actions/runs/53038493882), commit `cadbc5b`): 331 s, 6.8 GB unpacked; `rupture region list`, the schema and risk gates without a network, and the API's `/health` passed. Until then no `rupture` command could start in it. Never deployed, never built on arm64, no forecast or loss request made in it |

Baseline scores (`docs/BASELINE_RESULTS.md`): Nepal N 0.93 / M 0.95 / S 0.73 / L 0.77 / CL 0.86 over
55 windows; Türkiye 0.91 / 0.93 / 0.69 / 0.90 / 0.86 over 55; California 6 windows, all passed.
A pass means a test did not reject at α = 0.05. It is not a skill claim.

> **Note, 2026-12-24 (ADR-0082).** *Pass rates*: `stands-as-description`, `pending-reference`.
> Poisson consistency tests (legacy; not a verdict). For a clustered model a Poisson test can reject
> a correct forecast and can pass a wrong one, so a pass rate is a description of this schedule.

## Prompt 2 — challengers, loss, cascades

| Component | Maturity | What actually ran |
|---|---|---|
| C1a neural temporal point process | validated | full 55-window schedule, both regions. **Not promotable** |
| C1b gridded ConvLSTM | validated | same schedule, same targets. **Not promotable** |
| Log-linear ensemble | validated | beats ETAS on information gain in Türkiye only (+0.335/event, against a simulated ETAS forecast; −0.79 against the calculated one with the ensemble's own ETAS still simulated, about +0.05 with both calculated, post hoc: ADR-0085); the rule needs 2 of 3 regions. **Not promoted** |
| Leaky ablation | validated | Leaked variants were run for two of the three models (NTPP and gridded; **none for the ensemble**). The fit leak is worth +0.31 to +2.16 nats/event. **As a fraction of apparent skill: the leakage controls removed 9 %, 63 %, 97 % and 181 % in the four cases where a leaked model had any advantage over ETAS to lose.** On Nepal the NTPP leak (+0.77 nats/event, 181 %) flips the sign of the result. `reports/CHALLENGER_EVALUATION.md` § "What fraction of the apparent skill was leakage" has the table and its sources |
| C2 ground motion (native GSIMs) | validated | BC Hydro reproduces OpenQuake's 22,400 reference values to 5e-7 %, stddev exact; BSSA14 to 0.00067 % at tabulated periods. **These are measured, not ratcheted**: the tests assert the looser registry tolerances (0.01 % / 2 %), so a regression to 0.009 % would pass silently |
| C2 exposure, vulnerability, loss, avoided loss | validated | the serac Trishuli corridor priced end to end; `make underwriting-check` prints USD 675.2M [361.6–996.5M] expected, retrofit avoiding USD 45.0M [32.2–54.5M] |
| C2 FastAPI service | working | tested with `TestClient`; **never served outside tests** |
| C3 ground failure (Nowicki Jessee 2018, Zhu 2017) | validated | against the real USGS product for Gorkha: liquefaction r = 0.45, landslide r = 0.16, both biased low |
| C3 cascade exposure + discriminator client | working | serac has published no slope-unit export yet, so terrain screens report **not applied** |
| C4 aftershock service | validated | Gorkha and Kahramanmaraş at +1 h, +1 d, +7 d. **Under-forecasts the first day 3–12×** |
| Gates | validated | **13 gates** (`registry.GATES`): nine after the `language` gate was removed on 2026-09-04, plus `alarm` (ADR-0063), `asof` (ADR-0064), `prereg` (ADR-0056) and `observe` (ADR-0067), all in the CI offline job; the timings below were measured when there were ten and have not been re-measured. `make validate-rupture` was green in 1 min 38 s to 2 min 51 s on an arm64 laptop, with `validate-hazard` **SKIPPED** for the printed reason (amd64-only image on an arm64 host) and the rest PASSED; `promote` refuses without a named approver. Twelve run in the CI offline job on every push and pull request, alongside `make underwriting-check`; `validate-hazard` runs in the Docker job on `main`. A CI step compares the workflow's gate list against `GATES` and fails if a gate is registered without one. **`validate-risk` does not start OpenQuake** — it checks rupture's native GSIMs against OpenQuake's own committed expected values instead (ADR-0020), because the container is amd64-only and gates must run offline from a fresh clone. A reader of the brief expecting "OpenQuake runs" inside the risk gate should read that as satisfied only by `validate-hazard`, in CI |
| Evidence and figures | validated | `reports/CHALLENGER_EVALUATION.md` carries six figures — per-window information gain, cumulative pass rates, and honest-against-leaked — rendered from the committed schedule JSON by `python -m rupture.reporting.challenger_plots`, which loads no model and issues no forecast |

> **Note, 2026-12-24 (ADR-0082).**
>
> - *Türkiye ensemble gain, +0.335*: `stands-as-description`. One 30-day window holds 160 of the 217
>   target events. See the note in § Clustering.
> - *No challenger was promoted*: `stands`. As above.
> - *Leakage figures, here and in § What did not change*: `stands-as-description`. Specific to this
>   schedule. The size of the leakage effect on another schedule is not estimated.
> - *Aftershock under-forecast, 3–12×*: `stands-as-description`. As above.

## Known gaps

Documentation drift found while re-aiming the project, recorded rather than silently fixed, because
each of these belongs to a file another owner is editing:

- ~~**CLAUDE.md § Make targets is stale.**~~ **Closed 2026-09-10.** It named `language` in the
  `GATES` list and disagreed with its own CI paragraph on the count. The count drifted again when
  `prereg` and `observe` arrived; on 2026-12-24 README, CLAUDE.md, CONTRIBUTING.md and
  `docs/ARCHITECTURE.md` were set to the tuple's thirteen, and a unit test now fails when one of
  them leaves a registered gate out.
- ~~**CLAUDE.md § CLI verbs is wrong about the challenger pipeline.**~~ **Closed 2026-12-24.** It
  said the noun was not mounted on `rupture`; it is.
- **ADR-0057 proposes operating a prospective board and `docs/ROADMAP.md` has no track for it.**
  The ADR has been `proposed` since 2026-09-05 (this entry said `accepted` until 2026-12-27) and
  carries a twelve-month failure criterion; the roadmap's § 8 explains
  the decision and its § 13 item 11 records that nothing schedules, staffs or costs it. Until a
  track exists, ADR-0053's third falsification condition and ADR-0057's own failure criterion are
  stated against something nobody plans to switch on, so neither can fire in either direction.
- ~~**`mk/risk.mk` invokes `python -m rupture.validation.risk` directly**, with a comment saying the
  gate is not registered.~~ **Closed 2026-12-27.** The fragment runs `rupture validate risk`.
- **The citation rules are enforced by prose, not by CI.** ADR-0058 fixes an evidence-status
  vocabulary and forbids citing a `rebutted` or `contested` work without its rebuttal in the same
  sentence; nothing checks it. A machine-readable bibliography with status tags would make that
  mechanical and does not exist.
- ~~**No consistency-test or challenger result reports its statistical power.**~~ **Closed for
  the challenger comparisons (2026-09-10), partly for the consistency tests (2026-12-24).** Every
  comparison in the committed schedules now carries its minimum detectable effect, derived from
  the interval it already published — arithmetic on committed numbers, nothing re-run
  (`rupture alarm evidence-power`, and `validate-challengers` prints it):

  | region / model | IG (nats/event) | verdict | min detectable at 80 % power |
  |---|---|---|---|
  | türkiye / ensemble-loglinear | **+0.3354** | significant | **0.0866** — 3.9x the detectable effect |
  | türkiye / gridded-convlstm | +0.0587 | null | 0.4564 |
  | nepal / ensemble-loglinear | −0.0789 | null | 0.3390 |
  | nepal / gridded-convlstm | −0.6215 | ~~significant, and **worse** than ETAS~~ the point estimate is lower; no significance is claimed | 0.6132 |

  Three things follow. **The one metric ever beaten here is comfortably powered** — the Türkiye
  ensemble's gain is nearly four times the smallest effect its own test could have found, which
  it was not previously possible to say. **Two of the four nulls are near-blind**: Türkiye's
  gridded model saw +0.059 where only +0.456 was findable, so "no skill" says very little about
  it. And Nepal's gridded result is ~~significant~~ negative at the point estimate, *in the wrong
  direction*, which the sign-aware rendering now states rather than reporting a magnitude that
  reads as skill.

  > **Note, 2026-12-27 ([ADR-0085](docs/adr/0085-simulation-noise-audit.md)).** "The one metric
  > ever beaten here" was beaten against a simulated ETAS forecast. Against the calculated one the
  > gain is −0.79. The ensemble's own ETAS part is still simulated there; with both sides
  > calculated its gain is about +0.05 (post hoc, approximate).

  **Partly closed for the consistency tests (2026-12-24):** N and M have power figures on the 116
  windows, and they are low (median 0.11 against a doubled rate, 0.13 against b lower by 0.3).
  **Still open:** S, L and CL, whose forecast grids are not in git, so Khawaja et al.'s point about
  the S-test stands unanswered here. The pyCSEP path still does not emit power with each result.

  **The assumption travels with the figures.** They are derived from intervals that assume
  independent events, which a clustered catalogue violates, so the true detectable effects are
  larger than the table says. A block bootstrap would fix the intervals and these together and is
  not built.

  > **Note, 2026-12-24 (ADR-0082).**
  >
  > - *Nepal gridded row, and "significant" in the paragraph under it*: `wording-correction`. The
  >   struck-through wording was withdrawn on 2026-09-10 (§ Clustering) and had been left here. The
  >   point estimate is lower; no significance is claimed.
  > - *"Significant" for the Türkiye ensemble*: `interval-suspended`. As above.
  > - *Every detectable effect in the table, and "3.9x"*: `power-suspended`. "Comfortably powered"
  >   is suspended with the figure. Whether the comparison had power is not known until
  >   history-conditional power is computed (INFERENCE_DESIGN § 7).
  > - *"A block bootstrap would fix the intervals ... is not built"*: `wording-correction`. It was
  >   built on 2026-09-10 (ADR-0065). It gives a resampling range, and has not been shown to fix
  >   either the intervals or these figures.

The scientific gaps, unchanged by the re-aim:

- **No challenger was promoted.** The one metric beaten (Türkiye ensemble information gain)
  corrects a baseline over-forecast rather than adding information.
  `reports/CHALLENGER_EVALUATION.md` has the evidence. **The independence assumption in its
  interval was tested on 2026-09-10 and the result survived** — see § Clustering.

  > **Note, 2026-12-24 (ADR-0082).**
  >
  > - *No challenger was promoted*: `stands`. As above.
  > - *"The result survived"*: `verdict-suspended`. See the note in § Clustering.
  > - *"The one metric beaten"* (added 2026-12-31): beaten against a simulated ETAS forecast only. See the ADR-0085 note above.

- **The loss numbers are not underwriting-grade.** 27 % of the loss rests on fragility functions
  with no published source; all component value shares are assumed; the replacement-value interval
  is judgement. The central cost figure is sourced (IRENA 2024).
- **By default the aftershock service under-forecasts the first day by 3–12×**, because the default
  rate model uses no generic multi-sequence parameters. The selectable generic-prior model reduces
  that to 1.4–6.4× on the two committed sequences (§ Generic Reasenberg–Jones parameters).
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
- **Türkiye's fitted branching ratio is 1.04**, at criticality, on 405 training events. Whether the region
  is at or above criticality is not established (ADR-0084).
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
  is null** on every ETAS-I fit, with the reason stored beside it (ADR-0073). Plain ETAS fits carry one
  since ADR-0046; no refit of California has been made since, so any stored copy of its fit is still null.
- **`baselines/ntpp/` is committed while `baselines/etas/` and `baselines/gridded/` are not.** The
  neural weights are the only reproducible evidence for a negative result and are small; the
  asymmetry is deliberate and noted here rather than tidied away. **The gridded and ensemble
  *fits* are therefore not retained** — their *scores* are, in
  `reports/challenger/<region>/schedule-<region>-challengers.json`, which is committed.
- ~~**No import-linter contract governs the four Prompt 2 packages relative to each other.**~~ **Closed 2026-09-10** — four contracts added, with the six existing `models -> pipelines` imports listed as exceptions. **The six were removed on 2026-12-26** (ADR-0086) and the exceptions with them. The original text follows.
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
  only `domain`. Code shared across families lives in three declared leaves, `rupture.adapters._http`,
  `rupture.adapters._files` and `rupture.adapters.fixtures`, which a contract forbids from importing any family, and a test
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

# Handover, 2026-12-31

Start here. This page says where the project is, what to do next and what not to break. Nothing is scheduled
and no money is being spent. [RELEASE_STATUS.md](../RELEASE_STATUS.md) is the authority on what has run; it is
a dated ledger, so an older paragraph in it describes the day it was written.

## In one minute

- `main` holds everything finished.
- **Since 2026-12-31 new ETAS forecasts are calculated, not simulated** ([ADR-0096](adr/0096-new-forecasts-calculated-one-law.md)). Published
  ones are unchanged. Each carries its diagnostics; its median, quantiles and chance of no event are not built
  ([ADR-0077](adr/0077-etas-expected-counts.md), amended). **Nothing real has been scored since the audit below.** Comparisons on real data are drafted and have
  runners, and wait for the owner (items 4 and 16).
- **The simulation-noise audit is finished** ([ADR-0085](adr/0085-simulation-noise-audit.md)). The published ETAS
  forecasts averaged too few simulations, so ETAS usually scored too low. Measured against the calculated
  forecast, the challengers' Türkiye gains turn negative, and one window decides that sign for two of them. The
  ensemble's own ETAS part is still simulated there; with both sides calculated its gain is about +0.05 (post hoc).
  Published numbers were kept, with dated notes.
- What each other piece still needs is under "What to do next".
- No model has been shown to beat ETAS here.
- **A review of every track by what it could detect (2026-12-31, proposed)** finds no experiment on real earthquakes that is a go today: [PROGRAMME_REVIEW](PROGRAMME_REVIEW.md), first page. It would change the order below; the owner decides (item 19).
- The significance tests stay suspended. Both calibration stages have run, on synthetic catalogues. No preference
  rule passed. One cautious bound is not ruled out. The new rank tests hold for schedules fixed in advance, but they reject a
  correct model far too often on a schedule known to hold a very large earthquake.

## Set up

```bash
git clone https://github.com/dizzy1900/rupture && cd rupture
```

```bash
uv sync
```

```bash
make validate-rupture
```

`make help` lists the targets. Allow half an hour for the last command: as one CI job the same checks took 11 to 30 minutes, and three
runs were cut off at 30. Some checks need
earthquake rows this repository may not publish. They skip and name the command that downloads the data.
The OpenQuake check skips where Docker is absent, and on Apple Silicon.

**A clone has no catalogues and no fitted ETAS models**, and `dvc pull` fails, because no shared store has been
set up (`dvc.yaml`, top). The checks do not need them. New scoring does: build them with the `build_catalog` and
`fit_etas` commands in `dvc.yaml`. Providers revise their records, so the result may differ from the catalogues
that the published figures and the registrations used.

## What landed

| Pull request | What it gives | What it found |
|---|---|---|
| 11 | Scoring refuses to run without a pre-registration; ETAS-I can issue forecasts | |
| 12 | A harness for how small a slow slip GNSS could see (ADR-0076) | |
| 13, 15 | A design for testing forecasts when earthquakes cluster (ADR-0082) | Published intervals, p-values and power figures are suspended until a method passes calibration |
| 14 | A design for a catalogue forecaster against ETAS-I (track T5) | The possible gain is close to the smallest that would matter |
| 16 | An audit of the regional completeness values (ADR-0080) | The published values are too low for 1976 to 1994 in Nepal and Türkiye |
| 17 | A feasibility study for track T7, Cascadia slow slip | Not recommended as written: it needs 35 to 52 years of episodes |
| 18 | A draft protocol for the two-hour GNSS precursor | It can be tested only as a bound; most runs would be inconclusive |
| 19 | A map of where and when a catalogue is complete (ADR-0074) | It helps clearly only on California 2017 |
| 20 | A reader for the EarthquakeNPP benchmark (ADR-0075) | Few independent windows separate ETAS-I from ETAS |
| 21 | ComCat's past states since March 2013 (ADR-0072) | Both replays are inconclusive |
| 22 | A sealed record of forecasts made in advance (ADR-0081) | Built and rehearsed on past data. **NOT operating. Do not switch it on**; see below |
| 23 | A score for incomplete catalogues (ADR-0078, ADR-0079) | On synthetic catalogues ETAS-I scores below plain ETAS. Gate S2(a) is not met; S1(c) and S1(f) were met later by the fast pass (ADR-0088). No model fitted, nothing real scored |
| 24 | ETAS expected counts, calculated not simulated (ADR-0077) | Used by the audit (30), the comparison runners (39) and, since 2026-12-31, new forecasts (ADR-0096). 30 also extended it to fits with 0 ≤ ω < 1 |
| 25 | A batched ETAS simulator: 10,000 one-day catalogues in under a second (ADR-0083) | It agrees with the package and with the calculated counts. Only checks and stage 2 of the calibration call it, no forecast. It needs a hard maximum magnitude or, since ADR-0100, the taper that ADR-0080 proposes |
| 26 | A repaired recipe for the Nepal and Türkiye baselines (ADR-0084) | Not for adoption as designed: worse in Nepal on 2015 to 2021, and it makes b worse when completeness improves five years before the cutoff. A second version needs its own name and declaration before its first real run |
| 27 | Stage 1 of the inference calibration, on synthetic catalogues | All eight interval methods and the preference rule fail. Nothing is adopted |
| 29 | Models no longer import pipelines, and eleven unused functions are gone (ADR-0086) | No behaviour changed |
| 30 | The simulation-noise audit of the published ETAS scores (ADR-0085) | Material in both regions: +1.12 nats per event in Türkiye, mostly one window, and +0.06 in Nepal, where the published run was a favourable draw (fresh runs average +0.31, post hoc) |
| 32 | Stage 2 of the inference calibration, on synthetic catalogues | The rank tests hold where windows depend on each other, but not on schedules known to hold a very large earthquake. One bound fails and one is not ruled out. On quiet 55-window schedules window counts alone cannot reliably show a factor of two between totals. No support at 110 windows either. Nothing is adopted |
| 33, 36 | Fixes from two reads of the repository by someone new to it | 36 timed the exact recorded-event score: 515 s on SCEDC_20 before 1998, against a limit of 120 s |
| 37, 41, 46 | A fast pass for the recorded-event score, its derivatives, and E2's background map (ADR-0088, 0091, 0092) | One pass on SCEDC_20 before 1998 takes 62 to 72 s for E1 and 86 to 90 s for E2. On synthetic catalogues E2 started from E1's best fit stops too early on 11 of 12. No model fitted to real rows |
| 38, 44 | One background law, and new forecasts calculated with it (ADR-0087, ADR-0096) | The owner's decision of 2026-12-31. `rupture forecast issue` only; whether it forecasts better is untested |
| 39 | ETAS comparisons on calculated counts, declared field by field and described, never judged (ADR-0089) | SYNTHETIC runs only |
| 40, 43 | `era-aligned-v2`, a second repaired baseline, and the runner that compares it (ADR-0090, ADR-0094) | SYNTHETIC runs only. Two other repairs failed their marks and were dropped |
| 42 | The pre-registration gate refuses metrics that pay a forecast with no skill, such as accuracy and AUC (ADR-0095) | It works by name, so a renamed metric still gets through |
| 45 | ETAS and ETAS-I with one declared maximum magnitude (ADR-0093) | Two declared SYNTHETIC checks failed and three are unresolved; larger follow-ups support the calculation. A maximum set too high moves ETAS-I more than ETAS |
| 47 | CI runs the offline tests in three parts beside the gates | The single job had reached its 30-minute limit |
| 49 | A repair for `ω` just above 0, in the recorded-event engine and in the calculated counts (ADR-0098) | Both were off by up to about 20 % near 1e-16. No committed fit is in that range. One declared accuracy mark failed elsewhere, at `ω` = -0.89 |
| 50 | A calculated forecast keeps its diagnostics (ADR-0077, amended) | No rate changed. "The count has no variance" holds on the whole plane; inside a region, of the ten published fits, for Türkiye 2022 and 2023 only. The median, quantiles and chance of no event are not built |
| 51 | Tapered magnitudes in the calculated counts and the batched simulator, as an option (ADR-0100) | Nothing uses it, and ADR-0080, which proposes the law, is not accepted. SYNTHETIC checks only: all 15 marks pass, one after its check was corrected |
| 52 | The protocol for the first fit of E0, E1 and E2 to real rows, and a runner that refuses to start without the owner's committed yes (ADR-0097) | SYNTHETIC catalogues only; **no real fit has been made**. The declared starts passed their marks, but on clustered catalogues with rounded places two starts of E2 agreed up to 39 nats too low, so E2 runs five. The score has no upper limit as the kernel's `d` goes to 0, in all three models, so `d` needs a floor as well as E2's `σ`. One of the marks on the floors, B3, failed |
| 54 | **The T5 gates cannot be passed as written**, shown by simulation; and the comparators C1, C2 and C3 with their fits (ADR-0101) | SYNTHETIC and published numbers only. Gate S2(a) stops the chain whatever the gain is, on synthetic catalogues; the three reads behind it need 0.042 nats an event at the middle standard error, where the published exponents allow 0.014 to 0.022 |
| 55 | Whether forecasts that differ in where they put events can be judged (ADR-0099) | SYNTHETIC. On quiet, six-a-window and concentrated schedules no test can reliably show that ETAS-I has the larger gain in place over ETAS, as fitted for Nepal. One method failed; one is not ruled out, is weak and is not adopted. See item 14 |
| 57 | **Telling the fit about missing events helps; ETAS-I's source weight does not** (ADR-0103) | SYNTHETIC. Fitted, ETAS-I beats plain ETAS that takes the catalogue as complete by 0.017 and 0.022 nats an event in the two worlds tried. Plain ETAS whose fit is told the completeness curve beats ETAS-I by 0.005 and 0.010, and by 0.15 to 0.17 when the curve is 0.3 too high, where ETAS-I also loses to the first plain ETAS. Gate S2(a) is clearly not met against either |
| branch `claude/programme-review` | A power-first review of the whole programme (ADR-0104) | Arithmetic on committed counts and published values. Proposes verdicts, three next steps and a stop list. Two of five marks on its arithmetic failed: a rounded input, and two figures a second program did not confirm (corrected). No expert has read it |
| branch `claude/predictability-budget` | **Whether the predictability budget can be measured** (ADR-0105) | SYNTHETIC. How predictable ETAS's own events are: yes, if ETAS is right, from about 300 events with two of three methods. What is left beyond ETAS: no way was found; a richer law worth 0.09 nats an event was flagged in 1 of 40 catalogues of 1,000. The first run ended in "no verdict" and a declared repair followed |
| branch `claude/sequence-measurement` | **Would measuring "adapting to each sequence" mislead?** (ADR-0106) | SYNTHETIC. Not in the worlds tried: with nothing to find the tool shows −0.0002 to +0.0007 nats an event, with the published differences 0.018. A wrong completeness curve was tried on 2 catalogues only. The device and a runner that refuses are built; nothing is registered |
| 59 | **Whether ETAS-positive is a sounder fit than ETAS-I when events are missing** (ADR-0107) | SYNTHETIC, and our own reading: the paper could not be opened. Counting only events larger than the last needs no curve if detection is sharp and the same everywhere, by construction. Undetected parents still bias the fit, about as much as plain ETAS told the curve. Two forms were tried; the simpler one (P1), against ETAS-I with a curve 0.3 too low, was less biased in one world of three and more biased in one; the other (P2) less biased in one, more in none. The plan asked for two and none, so both are dropped. P1 forecasts a little worse than plain ETAS that is told the right curve (0.007 to 0.015 nats an event, mostly below what the design calls relevant) and better than plain ETAS that takes the catalogue as complete (0.014 to 0.058) |
| 62 | **Does the published EEPAS gain need precursors?** (ADR-0108) | SYNTHETIC. One mark failed (the main geography does not match the paper), so **both verdicts are withheld**. As description: worlds without precursors gave EEPAS 0.59 and 1.06 nats a target over PPE in the test, in the two geographies that match PPE's published fit gain, against 0.81 published. In these worlds the reason is a sharper map and not clustering. At 19 targets a comparison with ETAS found planted precursors in 36 to 47 % of worlds, or 41 to 59 % with a sharper background. The paper's strain-rate models were not simulated |

Every ADR in rows 37 to 57 is proposed, except ADR-0096, which is accepted. So are ADR-0104 to ADR-0108. Open branches already use numbers above 0102: look at the open pull requests before taking one.

## What to do next

Items 1 and 2 have nothing left that is free to start, so item 3 is what is.

**Proposed 2026-12-31, not decided** ([ADR-0104](adr/0104-programme-order-by-power.md)): first the check of T5's device on SYNTHETIC catalogues ([FORECASTER_DESIGN_2](FORECASTER_DESIGN_2.md) § 7 step 3), which needs nobody's yes.
**Done 2026-12-31, except the wrong completeness curve** ([SEQUENCE_CHECK](SEQUENCE_CHECK.md), [ADR-0106](adr/0106-sequence-measurement-check.md), proposed): the check does not stop the measurement, and we still advise against asking for it now, and so against approving the first fit for its sake (item 18). Free to start: a new plan for the same check with a wrong completeness curve, plain ETAS beside it and the two gaps of SEQUENCE_CHECK § 5.
Then whether the 45-minute waveform index can be checked at all. The review advises against item 4 below, and against approving the first fit (item 18) until the synthetic check is done.

**Needs nobody's yes** (engineering, synthetic data or design; no new score on test data):

1. **The first fit of E0, E1 and E2 to real rows (23, 52): nothing left that needs nobody's yes.** The protocol is written
   ([ADR-0097](adr/0097-first-fit-protocol.md), proposed) and its runner is built. Running it needs the owner's yes (item 18). It shows whether
   the fits work on real rows, and nothing about skill or which model is better.
   - Get the rows with `uv run rupture catalog fetch-earthquakenpp SCEDC_20` (12 MB). Never commit them.
   - **Read rows only through `rupture.pipelines.recorded_event_data.load_before_cut`, which stops at 1998-01-01.**
     The years 1998 to 2006 are the validation period, read once and later. Compare no models.
   - The engine may import only `rupture.domain`, numpy, scipy and pydantic; a test checks it. Another dependency is a decision
     for an ADR.
2. **The second version of the repaired baselines (26): nothing left that needs nobody's yes.** The design is done
   ([ADR-0090](adr/0090-era-aligned-v2.md), proposed): the early years stay in the background map, and nothing else changes. The code is
   `src/rupture/pipelines/repaired_v2.py`. Two other repairs failed their marks on synthetic catalogues. The runner
   exists (`rupture evaluate recipes`, [ADR-0094](adr/0094-recipe-comparison-runner.md), proposed) and has run on SYNTHETIC catalogues only. The real run needs the private catalogues and the owner's yes (item 16).
3. **Smaller tasks in [CONTRIBUTING](../CONTRIBUTING.md) that score nothing new**, by their names there: "Write a null, not an opinion" (a null *model* for a published claim). The Docker image
   builds and runs in CI since 2026-12-31; on arm64 it is untried. Adding sequences to the
   one-neuron comparator, scheduling snapshots and registering with CSEP need the owner's yes.

**Needs the owner's yes first:**

4. **Best experiment on real data: ETAS-I against ETAS**, and the vintage replays after a mainshock. Drafts and the
   two ETAS-I fits are in [experiments/_drafts/needs-expected-counts](../experiments/_drafts/needs-expected-counts/README.md).
   Before one can be registered:
   - the runners use the calculated counts (`rupture evaluate etas-i` and `rupture evaluate replay`,
     [ADR-0089](adr/0089-calculated-comparison-runs.md), proposed). They have run on SYNTHETIC catalogues only. The owner has
     to fill the open fields the drafts' README lists. At a ceiling of 1.0 on the branching ratio both Türkiye drafts are refused as
     they stand. ETAS-I can now be fitted and run with a declared maximum magnitude ([ADR-0093](adr/0093-etas-i-declared-maximum.md), proposed),
     which brings its Türkiye fit at 2022-01-01 below 1 (item 17 below);
   - the owner has to choose how the result is judged (item 14 below). The bootstrap interval the drafts once named
     is suspended, and **nothing has been adopted to replace it**. Until then a result can only be described;
   - the ETAS-I ones need the private catalogues.
5. **Calculated counts in the aftershock service and the challengers' ETAS part.** `rupture forecast issue` has them since
   2026-12-31 ([ADR-0096](adr/0096-new-forecasts-calculated-one-law.md)). The service's committed checks would have to be run again, and an
   ensemble has to carry the background law in its `id` first.
6. **Connect the batched simulator (25) to a forecast**, once its magnitude tail is settled (item 11).
7. **Design stage 3 of the inference work (32)**: check the rank tests with the real simulator. It waits for item 12
   ([INFERENCE_DESIGN](INFERENCE_DESIGN.md) § 16). Its first step is to settle whether the simulator and the issued grid place
   background events by the same density. They do not by default; [ADR-0087](adr/0087-one-background-law.md) built the
   choice that makes them, and new forecasts use it since 2026-12-31 (item 15).

- **The forecast ledger (22) is off on purpose. Do not switch it on.** A launch would need the owner's
  agreement, somebody to run it for about three years, an independent observer with a complete listing of
  the public log, models refitted on ComCat-only history, and a live trial: no real fetch or timestamp has
  ever been made ([infra/ledger/README.md](../infra/ledger/README.md)). It would also need two known
  weaknesses fixed (ADR-0081 § What is still weak): a shortened reading that can hide a
  second version of a forecast, and claims that can be won on magnitude rounding alone.

## How work gets onto `main`

1. Branch from `main` and open a pull request. One at a time.
2. Have a person or agent who did not write it try to break it. Give them the diff and the claim, not your reasons
   for believing it. A new result is recounted without the code that judged it. Fix or answer every finding.
3. Merge `main` into the branch and wait for CI on that exact commit. The offline tests run in three parts beside
   the gates. A branch with an open pull request gets two runs of everything.
4. Merge with a merge commit, only as the owner or with the owner's yes. Then delete the branch on GitHub.
5. Look at CI on `main` too: it adds the OpenQuake job, which pull requests skip, and takes about 20 minutes.
   It serves as the full check after each merge that [CLAUDE.md](../CLAUDE.md) and
   [CONTRIBUTING](../CONTRIBUTING.md) ask for.

**Long calculations.** Commit the plan and its pass marks before the code that will be judged by them. Time one batch
first and set a ceiling on processor time. Work in batches that can be resumed, each recording its code and plan.
Commit the batches with the result when they hold no restricted rows.
[experiments/_inference-calibration](../experiments/_inference-calibration/README.md) is the example to copy.

## Rules that are easy to break

- **Merge commits only.** Never squash, rebase or force-push. Registrations and tests rely on commit
  ids and their order (ADR-0056). Since 2026-12-27 GitHub offers merge commits only, and refuses a force push to
  `main` or its deletion, for administrators too. It does **not** require green checks or a review: that is still on you.
- **Never edit a registration or a frozen file** after it is committed. Write a new dated one.
- **No California earthquake from 2007-01-01 on** may be read for T5 before its one registered test. Nothing
  from 1998-01-01 on may be read before that without a new ADR (ADR-0078 decision 6).
- **Rows without a clear sharing grant stay out of git, history included.** That covers regional
  network records in ComCat (ids starting `ci`, `nc`, `nn`, `uu`, `uw`, `ak`), all EarthquakeNPP files but
  WHITE, and bulk ISC rows. Counts, fitted values and scores from them may be published (ADR-0075 item
  10, accepted by the owner). A later deletion does not remove a row from history.
- `rupture.adapters._files.require_untracked` guards downloads. Use it for any new one.
- Ask before a download over 5 GB, a paid service, or any new experiment on real test data.
- **`rupture evaluate run` does not ask for a registration.** It scores any stored forecast whose window has closed, and so does
  `rupture evaluate schedule`. Do not score a new forecast on real data with them before it is registered.

## Waiting for the owner

1. **Decided 2026-12-31: new forecasts use the calculated count** instead of simulations
   ([ADR-0096](adr/0096-new-forecasts-calculated-one-law.md)). Published ones are simulated: no gain over one of those should be
   believed without a check of its simulation error. Any new experiment on real test data still needs a yes.
2. **T5's success criterion.** "5 of the 7 datasets" cannot be met honestly
   ([ROADMAP](ROADMAP.md) § 5, T5).
3. **Which design governs the word "beats"**: ADR-0082 or the forecaster design
   ([INFERENCE_DESIGN](INFERENCE_DESIGN.md) § 15.1).
4. **Whether plain ETAS joins the T5 comparators** ([FORECASTER_DESIGN](FORECASTER_DESIGN.md) § 13 item
   11). ETAS-I scored below it on synthetic data (ADR-0078). When both are fitted it does so again,
   if plain ETAS is told the completeness curve ([ADR-0103](adr/0103-fitted-etas-i-and-missing-events.md), which advises yes for that one).
5. **T7**: accept the narrower audit proposed in [SLOW_SLIP_FEASIBILITY](SLOW_SLIP_FEASIBILITY.md), and
   settle proposition 3's slow-slip clause.
6. **T4**: the two conditions proposed in [ROADMAP](ROADMAP.md) § 5.
7. **The ledger**: who would run it for about three years, and the questions in ADR-0081. Two
   points of its rule need a decision first. Quitting is cheaper than losing: an operator who stops before
   the look gets "undecided", not "not supported". And 9 region-months need 8 wins, so a short claim has
   almost no room for a loss.
8. **Three older California fixtures** were public before the sharing rule was settled. Keep or replace
   them? The same goes for other agencies' solutions repeated in ComCat rows (ADR-0072).
   The dates and magnitudes of 11 large earthquakes in the evidence for ADR-0084, read from ISC rows, may
   stay: the owner decided so on 2026-12-26. That covers those entries only.
9. **Where private catalogue snapshots should be stored** (ADR-0072).
10. **Acceptance of the proposed ADRs**: 0073, 0075 to 0095, 0097 to 0108. ADR-0095 decides which metrics a claim may rest on; one open point is whether RMSE and MAE
   stay refused everywhere, since track T7 may want MAE for a duration. Several need a seismologist, a geodesist or a
   statistician. There is no record that one has read any of
   them, and no rights holder has been asked anything.
11. **The magnitude tail a simulator should use** ([ADR-0083](adr/0083-batched-etas-simulator.md)): it and
    the calculated counts can draw the taper of ADR-0080 since 2026-12-31 ([ADR-0100](adr/0100-tapered-magnitudes-in-the-programs.md), an option that nothing uses). What is
    left is whether to accept ADR-0080. Until then it cannot serve a forecast.
12. **What doubled clustering means for a full ETAS law** ([INFERENCE_DESIGN](INFERENCE_DESIGN.md) §§ 7 and 19,
    item 1, which proposes an answer). It also needs ADR-0077 and ADR-0080 accepted. The other questions of that
    list were decided on 2026-12-26 and stage 2 has run on them.
    *Note on items 10 and 11, 2026-12-31:* **ADR-0080 is ready for a decision** ([its amendment](adr/0080-magnitude-tail-declared-corner.md#amendment-2026-12-31-what-the-owner-needs-to-decide)).
    The plate-boundary lengths repeat from the author's file, which has no licence and so stays out of git (the loader's own download failed; `curl` worked). What is left is the owner's: accept or refuse, and
    length (recommended) or event rate as the weight. One question goes to a seismologist. The adapter change, the registration and the place of
    storage are proposed as conditions for a first real forecast, not for the decision.
13. **What gate S2(a) should ask for** ([ADR-0078](adr/0078-recorded-event-log-score.md)). Recovering half of
    plain ETAS's loss is out of reach on its synthetic catalogues: at most about 34 % at true
    parameters. ADR-0078 asks that fitted comparisons wait for this. **Simulated 2026-12-31: with this gate T5 cannot be expected to succeed whatever the gain is**, and the gates behind it
    ask for more than published exponents allow. § 12's condition (2), which allows no tolerance over up to 18 comparisons, may stop a good model too; how often is not known (0.1 to 91 % pass,
    by assumption). [ADR-0101](adr/0101-gate-chain-and-adaptive-comparators.md) lists four changes to choose from.
    **Added 2026-12-31** (branch `claude/forecaster-redesign`, [ADR-0102](adr/0102-t5-on-whole-sequences.md), proposed, SYNTHETIC): the fourth, asking first whether adapting pays, is still the one to take first,
    because it is cheap and not because the gain is large: expect 0.009 to 0.018 nats an event. It cannot support a "beats" claim: no rule tried passed its marks.
    The other three can wait unless the per-parent filter is taken up again, but a yes has to say that this description may go ahead while S2(a) is undecided.
    [FORECASTER_DESIGN_2](FORECASTER_DESIGN_2.md) § 1 is a five-minute page on what is left, a measurement on 1990 to 1998, and what to decide.
    **Added 2026-12-31** ([ADR-0103](adr/0103-fitted-etas-i-and-missing-events.md), proposed, SYNTHETIC): the fitted comparison has been made and the gate is clearly not met. The ADR proposes to drop "half of the loss" and to ask instead that the base beat plain ETAS that
    ignores missing events, and be no worse than plain ETAS that is told the curve, by a tolerance you set, also when the curve is wrong. ETAS-I would fail that, so the base would be the second plain ETAS.
14. **How an experiment on real data is judged while every interval is suspended** ([INFERENCE_DESIGN](INFERENCE_DESIGN.md)
    §§ 5 and 15). All eight interval methods and the preference rule failed. The one bound not ruled out, `INT-BET`,
    cannot be used for a model that moves forecast rate from place to place, which is what ETAS-I does here. The
    choice is to report the experiment as a description only, or to wait for a method that passes.
    **Added 2026-12-31** ([ADR-0099](adr/0099-judging-spatial-comparisons.md), proposed, SYNTHETIC): waiting is not likely to help a comparison of *where* ETAS-I and ETAS put events
    in Nepal. On the drafted schedule's 66 events even the best possible test would find a correct ETAS-I in at most about 14 % of cases. That is for known parameters, the 2022-01-01 fits and
    ETAS-I without its weights on past events, and it says nothing about totals. We recommend a description; that is our judgement, not the frozen rule's. Also to decide: whether `WINDOW-BET`, which was not
    ruled out for larger differences and does not measure gain, may be named in a registration. We recommend asking a statistician first.
15. **Decided 2026-12-31: the smoothed background law, for the background and for the parents of its aftershocks**, in new forecasts
    only ([ADR-0096](adr/0096-new-forecasts-calculated-one-law.md), [ADR-0087](adr/0087-one-background-law.md)). An experiment still names its
    law in its registration.
16. **Whether to make one exploratory run of `era-aligned-v2`** ([ADR-0090](adr/0090-era-aligned-v2.md); the draft is
    `experiments/_drafts/era-aligned-v2-exploratory.md`). It can stop version 2 but cannot adopt it. The draft now names
    the smoothed background law (item 15). The open fields are in
    `experiments/_drafts/era-aligned-v2/README.md`. At a ceiling of 1.0 the Türkiye run is refused in its unbounded tail.
    Estimated cost: 3.9 processor hours. Run it where the committed fits were made: under the smoothed law version 2 must repeat version 1's fit exactly, or the run
    stops with no result (ADR-0094 § Not covered).
17. **Whether the Türkiye ETAS-I comparison declares a maximum magnitude, and which** ([ADR-0093](adr/0093-etas-i-declared-maximum.md)
    § For the owner gives the trade-offs). The ceilings on the branching ratio are chosen with it.
18. **Whether to make the first fit of E0, E1 and E2 to real rows** ([ADR-0097](adr/0097-first-fit-protocol.md)): 23,170 targets of SCEDC_20, 1985 to
    1989. Estimated cost 4 to 7 processor hours, ceiling 10. The yes is a file, `experiments/_first-fit/owner-approval.json`, that the owner commits.
    ADR-0097 § The runner says what goes in it. No agent writes it. **The review of 2026-12-31 advises waiting** (item 19). ADR-0103 adds: do not expect ETAS-I to be the better base there, and do not read gate S2(b)'s ceiling from the fit as it stands. **Take the plan's hash last**: it covers every file of the package, so any merge changes it.
19. **Whether to accept [ADR-0104](adr/0104-programme-order-by-power.md)**, the order and stop list of [PROGRAMME_REVIEW](PROGRAMME_REVIEW.md). Its § 8 has five questions. The most useful small thing is
    to fetch, in a browser, the supplement of Lippiello et al. (2025, doi 10.1029/2025GL115466): the publisher's site refused us. It lists 68 earthquakes with their outcomes, some in reserved periods.
20. **Whether to look for outside experts, and whom.** *Added 2026-12-31:* [expert-questions](expert-questions/README.md) holds six short briefs that need no knowledge of this repository, the questions that turned
    out to need no expert, and [a page for you](expert-questions/for-the-owner.md) with whom to look for, in what order, and a message to adapt. Nobody has been contacted. If you send one, send brief 1.
21. **Whether to stop asking what share of the remaining predictability a gain takes** ([ADR-0105](adr/0105-predictability-budget.md), added 2026-12-31, SYNTHETIC). We advise yes: we found no way to measure what is left beyond ETAS, so gains would be
    reported in pairs alone, and the table of budgets for 5 to 10 regions would go. [The first page](PREDICTABILITY_BUDGET.md) is written for you. No run on real earthquakes is proposed.
22. **Whether to leave ETAS-positive out of the first fit** ([ADR-0107](adr/0107-positive-targets.md), added 2026-12-31, SYNTHETIC). We advise yes. [The first page](ETAS_POSITIVE.md) is written for you. The most useful small thing is to open
    the paper in a browser (doi 10.1785/0120260082; its site refused us) and answer the four questions of § 7: if our reading is not theirs, the test has to be repeated.
23. **Whether T5's one measurement on 1990 to 1998 should be made** ([ADR-0106](adr/0106-sequence-measurement-check.md), added 2026-12-31, SYNTHETIC). The check that could have ruled it out did not. We advise waiting; [the first page](SEQUENCE_CHECK.md) says why, what it costs and what a yes would have to settle.
24. **Whether to accept that EEPAS gets no test on the 19 published earthquakes** ([ADR-0108](adr/0108-eepas-null.md), added 2026-12-31, SYNTHETIC). We advise yes. [The first page](EEPAS_NULL.md) is written for you. There is no formal verdict, because one mark failed; a repeat would
    cost 2 to 3 processor hours and we advise against it.

## Loose ends

- `dvc status` lists the Nepal and Türkiye catalogues and ETAS-I fits as changed, because code they depend on has
  moved. `dvc.yaml` says why they are left so. Do not refit to make it quiet.
- `rupture.domain.geodesy` (a module) and `rupture.geodesy` (a package) have confusingly similar names.
- Commits carry git's placeholder author, "Your Name". Set `user.name` before the next one.

## Only on the original machine

**Data that cannot be recovered if it is lost.** In the main checkout, `data/catalogs/` holds the exact Türkiye and
Nepal catalogues, and `baselines/etas/` and `baselines/etas-i/` the fits. They are not in git and have no backup.
**Do not delete or rebuild them**: the simulation-noise audit accepts only these catalogues. The raw provider
files they were built from are in `data/interim/kept-2026-12-27/`. None of the earthquake rows may be published. Everything
else of use there is in git: the fits (plain ETAS under `reports/simulation-noise/work/`, ETAS-I under
`experiments/_drafts/needs-expected-counts/etas-i-fits/`) and all 264 batch files of calibration stage 1.

**Branches.** These branches hold rows that may not be published, or early copies of work that has since been cleaned.
**Never push them, and never use `git push --all` or `--mirror` there:** `integrate/2026-12-local`,
`feat/completeness-field-estimator`, `feat/dense-catalogue-benchmark`, `feat/comcat-vintage`,
`feat/recorded-event-scoring`, `feat/gnss-precursor-protocol`, `feat/slow-slip-feasibility`, everything under
`local/` and everything under `wip/`. Everything of value in them is in a pull request above, apart from
the restricted rows.

# Handover, 2027-01-01

Start here. This page says where the project is, what to do next and what not to break. Nothing is scheduled
and no money is being spent. [RELEASE_STATUS.md](../RELEASE_STATUS.md) is the authority on what has run; it is
a dated ledger, so an older paragraph in it describes the day it was written.

## In one minute

- `main` holds everything finished.
- **Since 2026-12-31 new ETAS forecasts are calculated, not simulated** ([ADR-0096](adr/0096-new-forecasts-calculated-one-law.md)). Published
  ones are unchanged. Each carries its diagnostics; its median, quantiles and chance of no event are not built
  ([ADR-0077](adr/0077-etas-expected-counts.md), amended). **Nothing real has been scored since the audit below.** Comparisons on real data are drafted and have
  runners, and wait for the owner (decisions 14 and 16).
- **The simulation-noise audit is finished** ([ADR-0085](adr/0085-simulation-noise-audit.md)). The published ETAS
  forecasts averaged too few simulations, so ETAS usually scored too low. Measured against the calculated
  forecast, the challengers' Türkiye gains turn negative, and one window decides that sign for two of them. The
  ensemble's own ETAS part is still simulated there; with both sides calculated its gain is about +0.05 (post hoc).
  Published numbers were kept, with dated notes.
- What each other piece still needs is under "What to do next".
- No model has been shown to beat ETAS here.
- **A review of every track by what it could detect (2026-12-31, proposed)** finds no experiment on real earthquakes that is a go today: [PROGRAMME_REVIEW](PROGRAMME_REVIEW.md), first page. The order of work below follows it; the owner decides (decision 19).
- **A second search, built the other way (2027-01-02, proposed)**, asked where there are enough independent cases and a test that can be trusted, whoever's idea it is. It found no go either: all six on its short list lack a printed count of independent cases, among other things, and the search was not allowed to count. [WHERE_IT_CAN_BE_SEEN](WHERE_IT_CAN_BE_SEEN.md), first page; decision 31.
- The significance tests stay suspended. Both calibration stages have run, on synthetic catalogues. No preference
  rule passed. One cautious bound is not ruled out. The new rank tests hold for schedules fixed in advance, but several of them reject a
  correct model far too often on a schedule known to hold a very large earthquake (Türkiye exponents; Nepal had too few cases).

## Words used here

- **T1 to T9** are the tracks of the [ROADMAP](ROADMAP.md). T4 is the two-hour GNSS precursor, T5 a catalogue forecaster that beats ETAS-I, T7 Cascadia slow slip.
- **ETAS** is the standard aftershock model and the baseline; **ETAS-I** allows for small events a catalogue misses after large ones. **E0, E1 and E2** are plain ETAS, ETAS-I and ETAS-I with
  a background map. There are two plain ETAS, and which one is meant can decide a result: one takes the catalogue as complete, the other's fit is told the completeness curve; **C1 to C3** are simple models that adapt ([FORECASTER_DESIGN](FORECASTER_DESIGN.md) § 4). A **completeness curve** says how large an event had to be to be recorded.
- **S0 to S7** are T5's stages, each with gates named like S2(a) (the same page, § 10).
- **Branching ratio:** how many aftershocks an average earthquake triggers directly. At 1 or above a sequence need not die out, so the runners ask for a ceiling.
- **SYNTHETIC** means made-up catalogues: a statement about a method, never about the Earth. Other terms are in the [GLOSSARY](GLOSSARY.md).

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
| 32 | Stage 2 of the inference calibration, on synthetic catalogues | The rank tests hold where windows depend on each other, but several reject too often on schedules known to hold a very large earthquake. One bound fails and one is not ruled out. On quiet 55-window schedules window counts alone cannot reliably show a factor of two between totals. No support at 110 windows either. Nothing is adopted |
| 33, 36 | Fixes from two reads of the repository by someone new to it | 36 timed the exact recorded-event score: 515 s on SCEDC_20 before 1998, against a limit of 120 s |
| 37, 41, 46 | A fast pass for the recorded-event score, its derivatives, and E2's background map (ADR-0088, 0091, 0092) | One pass on SCEDC_20 before 1998 takes 62 to 63 s for E1, 72 s for E0 and 86 to 90 s for E2. On synthetic catalogues E2 started from E1's best fit stops too early on 11 of 12. No model fitted to real rows |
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
| 53 | Evidence for deciding ADR-0080, the magnitude tail | The plate-boundary lengths behind it repeat from the author's file, which states no licence: never commit it. The loader's own download failed; `curl` worked. See decision 11 |
| 54 | **The T5 gates could seldom be passed as written**, in simulation; and the comparators C1, C2 and C3 with their fits (ADR-0101) | SYNTHETIC and published numbers only. Gate S2(a) very probably stops the chain whatever the gain is (one parameter set; the two fitted worlds of row 57 agree); the three reads behind it need 0.042 nats an event at the middle standard error, where the published exponents allow 0.014 to 0.022 |
| 55 | Whether forecasts that differ in where they put events can be judged (ADR-0099) | SYNTHETIC, parameters known, as fitted for Nepal. On quiet, six-a-window and concentrated schedules even the best test that reads the places of target events would show that a correct ETAS-I has the larger gain in place less often than four times in five. A test that also reads smaller events is not ruled out at six a window. One method failed; one is not ruled out, is weak and is not adopted. See decision 14 |
| 56 | A second T5 design, on whole sequences (ADR-0102) | SYNTHETIC. None of three rules tried supports "beats"; a measurement is possible. See decision 23 |
| 57 | **Telling the fit about missing events helps; ETAS-I's source weight does not, in the two worlds tried** (ADR-0103) | SYNTHETIC. Fitted, ETAS-I beats plain ETAS that takes the catalogue as complete by 0.017 and 0.022 nats an event in the two worlds tried. Plain ETAS whose fit is told the completeness curve beats ETAS-I by 0.005 and 0.010, and by 0.15 to 0.17 when the curve is 0.3 too high, where ETAS-I also loses to the first plain ETAS. Gate S2(a) is clearly not met against either |
| 58 | A power-first review of the whole programme (ADR-0104) | Arithmetic on committed counts and published values. Proposes verdicts, three next steps and a stop list. Two of five marks on its arithmetic failed: a rounded input, and two figures a second program did not confirm (corrected). No expert has read it |
| 59 | **Whether ETAS-positive is a sounder fit than ETAS-I when events are missing** (ADR-0107) | SYNTHETIC, and our own reading: the paper could not be opened. Counting only events larger than the last needs no curve if detection is sharp and the same everywhere, by construction. Undetected parents still bias the fit, about as much as plain ETAS told the curve. Two forms were tried; the simpler one (P1), against ETAS-I with a curve 0.3 too low, was less biased in one world of three and more biased in one; the other (P2) less biased in one, more in none. The plan asked for two and none, so both are dropped. P1 forecasts a little worse than plain ETAS that is told the right curve (0.007 to 0.015 nats an event, mostly below what the design calls relevant) and better than plain ETAS that takes the catalogue as complete (0.014 to 0.058) |
| 60, 61 | Six briefs for outside experts; the Docker image builds and runs in CI | Nobody has been contacted. The image is untried on arm64 |
| 62 | **Does the published EEPAS gain need precursors?** (ADR-0108) | SYNTHETIC. One mark failed (the main geography does not match the paper), so **both verdicts are withheld**. As description: worlds without precursors gave EEPAS 0.59 and 1.06 nats a target over PPE in the test, in the two geographies that match PPE's published fit gain, against 0.81 published. In these worlds the reason is a sharper map and not clustering. At 19 targets a comparison with ETAS found planted precursors in 36 to 47 % of worlds, or 41 to 59 % with a sharper background. The paper's strain-rate models were not simulated |
| 64 | **Whether the predictability budget can be measured** (ADR-0105) | SYNTHETIC. How predictable ETAS's own events are: yes, if ETAS is right, from about 300 events with two of three methods. What is left beyond ETAS: no way was found; a richer law worth 0.09 nats an event was flagged in 1 of 40 catalogues of 1,000. The first run ended in "no verdict" and a declared repair followed |
| 65 | **Would measuring "adapting to each sequence" mislead?** (ADR-0106) | SYNTHETIC. Not in the worlds tried: with nothing to find the tool shows −0.0002 to +0.0007 nats an event, with the published differences 0.018. Not settled: a wrong completeness curve (2 catalogues only) and a base whose `α` is too high, which gave a false gain in a simpler check. The device and a runner that refuses are built; nothing is registered |
| 67 | **Does that measurement mislead when told a badly wrong completeness curve?** (ADR-0109) | SYNTHETIC, one set of exponents, the same 21 simulated histories as row 65. Not found in what was tried: with nothing to find the tool shows +0.0003 (fitted law) and +0.0001 (hard law) nats an event against a bar of 0.0045, and it finds the published differences at 0.0172 where the right curve gave 0.0176. **One condition for that answer was met by 0.0001**, under the hard law with the limit on; other ways of making the interval give "not settled". **A base whose `α` is 0.3 too high does mislead: 0.006 to 0.008 with nothing to find.** ETAS-I told this curve is 0.012 to 0.015 behind plain ETAS, and about a fifth of the gain found is repair of ETAS-I on one sequence. The fifth part (plain ETAS on the right-curve catalogues) was cut off by the ceiling and judges nothing. The runner is unchanged |
| 68 | **Can the 45-minute waveform index be repeated, and would clustering alone give its result?** (ADR-0110) | A reading, and a SYNTHETIC study with **no verdict** (one mark failed). Two AI agents apart could not write a recipe that gives the authors' number from what is published outside the supplement. As description: with both groups picked alike and equally productive sequences, a plain count of early aftershocks reached "10 of 11 against 4 of 57" about 2 times in a million; with the one published scatter (0.71), 2 to 4 times in 100. Stand-ins of the printed formula do not settle it: in most invented worlds their answer turns on where the station's noise is put. Picking the others from quieter regions or larger magnitudes can do as much as clustering. At that scatter 8 new cases show the published hit rate above a plain count's 3 to 17 times in 100, in an unpaired test |
| 69 | One command scores anybody's model on made-up catalogues. **Could a learned model find something beyond ETAS if it were there?** (ADR-0111) | SYNTHETIC. In time only, 100,000 test events a size: our network found one of two planted patterns (from 250 training events), the one its form can hold, and no false gain |
| 71 | **What does the foreshock traffic light say when b never changes?** (ADR-0112) | A reading, and a SYNTHETIC study with all marks met. The published "95 %" is 20 of 21, one row ahead of "every sequence is a mainshock". With a constant b a first earthquake is red for 6 to 7 in 100 in a perfect catalogue, and for 41 to 55 in 100 when early aftershocks are missing and the light is read after an hour, whether or not a larger one followed. Green after a mainshock turns on a value rule and on the length of the sequence, and the sources print neither: with the largest window of the authors' program 50 to 58 in 100 for sequences of 400 to 1,999 earthquakes and 79 to 87 in 100 for longer ones, with the mean 8 to 9. Nothing on real data; nothing registered |
| 72 | **Go or stop: should T5 measure "adapting to each sequence" on 1990 to 1998?** ([ADR-0114](adr/0114-sequence-go-or-stop.md), [first page](SEQUENCE_GO_OR_STOP.md)) | SYNTHETIC. **Stop.** On plain ETAS the tool shows −0.0003 nats an event with nothing to find and 0.0110 with the published differences. An `α` 0.3 too high misleads and a guard catches it, at its limit; 0.2 does not mislead on average. But no use for the number was found, and 15 of 21 single catalogues with the effect reach the line where 17 were asked |
| 73 | **Does training a network beforehand on made-up catalogues cut the events it needs, beyond telling an ordinary model the same?** ([ADR-0113](adr/0113-pretrained-network.md), [first page](PRETRAINED_NETWORK.md)) | SYNTHETIC, time only. It finds both patterns of row 69 from 125 events, **but plain models told the same beforehand do as well or better**: for the one that row 69's network missed, only the model a reviewer added after the judged run. Its lead where small events are missing is closed by row 77. Outside what it practised it loses 0.004 to 0.006, and in a world sealed beforehand it was far behind our present network |
| 74 | **Do independent magnitudes show a "dependence on the parent"?** (ADR-0115) | SYNTHETIC, **no verdict**: one of nine marks failed (a fitted slope of +0.01 where the plan asked for 0), and our version of the procedure or of the worlds is not the authors' (with a dependence planted and few sequences, 235 of 256 catalogues pass their yardstick where they report 64 of 64). As description, in invented worlds: the published 24.84 nats came out in 0 of 256 catalogues in each of six worlds with few aftershock sequences (12 of 256 with the dependence planted), and in 3, 4, 0 and 1 of about 256 with large ones, as seldom as with it planted; no catalogue without a dependence gave the published contrast. After the dynamic cut 16.00 came out in 0 of 256 and in 2 to 6 of about 256 (planted: 111 of 256 and 10 of 255); the 7.55 and 8.25 nats published after the rate caps in up to 11 of 256 where the cap acts, against 125 and 110 of 255 planted. The printed error is too small by 1.5 to 3.8 times when nothing is there. By extrapolation and without a cut, a fair test needs about 3,400 scored earthquakes in a world with few sequences and from about 29,000 to about 210,000 in ours with large ones. Missing early aftershocks: not tested at a realistic exposure. Nothing on real data; nothing registered |
| 75 | **The two known faults of the forecast ledger** (ADR-0116) | SYNTHETIC; the ledger stays off. Both closed as far as was tried: a second version can no longer hide behind a shortened page, and a claim is judged on place only. A copy that knew only how magnitudes are rounded used to win practically always with fine steps and, where magnitudes are mb, 3.6 % of the time with the usual ones. Still open: a threshold, a depth range or a scale that works differently from place to place. Claims about magnitudes can no longer be tested ([LEDGER_WEAKNESSES](LEDGER_WEAKNESSES.md)) |
| 77 | **Can one plain model, told beforehand, be a stronger opponent than fitted ETAS when events are few, lose nothing when told wrong, and say so?** ([ADR-0117](adr/0117-told-beforehand.md), [first page](TOLD_BEFOREHAND.md)) | SYNTHETIC, time only, 1,860 catalogues judged once, three worlds sealed beforehand. **Yes to the first, as the models of row 73 do; no to the other two.** Told right it gains 0.030, 0.021 and 0.014 nats an event over fitted ETAS with 125, 250 and 500 events, but ETAS that is told no range and averages and reads on gets most of that at 125 and 250 events and two fifths at 500, and ETAS simply fitted again as it reads got 0.018 of 0.029 at 125 events (40 catalogues, after the result). Told wrong it loses nothing that matters against fitted ETAS in 17 of 18 cells (not settled in one); against that generic rival it loses 0.003 to 0.005 in 8, in four of six laws, and leads in the other two. Its warning was silent in 41 of the 44 catalogues where it lost most. No built-in name; no range set for any region |
| 78 | **Where could a clear yes or no about predictability be seen?** A search by cases and not by ideas ([ADR-0118](adr/0118-search-by-cases.md), [first page](WHERE_IT_CAN_BE_SEEN.md)) | A reading, and arithmetic on published values; no earthquake read or counted. **None found.** Of 29 candidates from six searches, six were argued over; none meets the seven conditions fixed beforehand and none is one change away. The same thing is missing in all six: a printed count of independent cases. Nearest by the judge's scores: whether the standard aftershock table gives the right chance of an equal or larger earthquake after a first M ≥ 6; after the attack four of its seven conditions are open, and the table is probably low by its own selection rule, by an amount that is not known (1.16 to 1.49 by arithmetic on its model, which depends on where its range is cut off). One mark failed: a second program found three wrong figures in ours, since corrected |
| 80 | **Is there a trustworthy test of the aftershock table's chance of an equal or larger earthquake?** The list of what could end the nearest candidate of row 78 before anybody counts ([ADR-0120](adr/0120-larger-aftershock-chance.md), [first page](LARGER_AFTERSHOCK_CHANCE.md)) | SYNTHETIC, 102,000 made-up worlds judged once; no earthquake read or counted. **One of four passed the marks fixed beforehand, and it is not enough to trust; the advice is not to count.** The chance the USGS software computes is the average over the table's spread: 6.04 % for a subduction M 6.0 in ten days, against 1.96 % and 4.64 % by the other two readings of the same table. A test that compares zones and takes its yardstick from the table says "too low" in at most 2.6 % of the six worlds the plan calls right (up to 4.8 % where the case rule is applied to a made-up catalogue), and finds a table low by 2 in 88.5 % at 1,000 cases in 50 zones when half of productivity goes with the zone (79.6 % at 500; 55.4 % at 1,000 under a full tie). **A reviewer then built worlds in which the table is right and zones are not independent of each other; there the test says "too low" in 8 to 16 %.** The exact test for independent cases says "too low" in up to 17.4 % where the table is right. At most about 900 sequences may exist; nobody has counted. A published count stood at about 0.7 of the table for two days, and no use for the answer was found. A draft rule and a program that prints one word exist; the program refuses every real list |

Every ADR in rows 37 to 80 is proposed, except ADR-0096 and, since 2027-01-02, ADR-0105, 0107, 0108, 0110, 0111 and 0112, which are accepted.

## What to do next

**First see what is under way**, so as not to do it twice: `gh pr list` and `git branch -r --no-merged origin/main`. On 2027-01-02 the next free ADR number was 0122 (0119 to 0121 were taken by work under way), and the next free decision number was 35 (32 to 34 were taken by work under way).

**Two searches have found no experiment on real earthquakes that is a go**: one from this project's own lines of work ([PROGRAMME_REVIEW](PROGRAMME_REVIEW.md), 2026-12-31) and one from where independent cases are many ([WHERE_IT_CAN_BE_SEEN](WHERE_IT_CAN_BE_SEEN.md), 2027-01-02). What was closed before the second, and what would reopen each row, is in [closed.md](../experiments/_where-it-can-be-seen/closed.md); what the second set aside, and what would bring each back, is in § 5 of its page. Do not bring a closed row back under a new name.

**Needs nobody's yes** (SYNTHETIC data, reading or design; no earthquake read or counted):

- **Would the check of the standard aftershock table mislead?** ([WHERE_IT_CAN_BE_SEEN](WHERE_IT_CAN_BE_SEEN.md) § 4, steps 1 and 2.) Fix which reading of the table is the reference, read Page et al. (2016) and Felzer et al. (2004) in full, then build the null on SYNTHETIC catalogues with productivity tied to zone and the table's own selection rule. It may end the candidate. *Done 2027-01-02: row 80 above and decision 33. One test passed the marks and fails where zones are not independent; the advice is not to count.* **Count no earthquake**: the count is step 4 and needs decision 31.
- **Do aftershocks fall where earthquakes fell before, and would that forecast *where* better?** (K6 of the same search; SYNTHETIC only.) *Under way since 2027-01-02 (branch `claude/old-map-aftershocks`).*
- **Smaller tasks in [CONTRIBUTING](../CONTRIBUTING.md) that score nothing new**, by their names there: "Write a null, not an opinion" (a null *model* for a published claim).

**Needs the owner's yes first.** "Decision" means the number under "Waiting for the owner":

- **A blind count for the nearest candidate (decision 31)**, as [ADR-0118](adr/0118-search-by-cases.md) describes it, and only after the null above has passed and a use is written down. *Since 2027-01-02 the advice is not to ask for it (decision 33).*
- **The sources that were left closed (decisions 19, 25 and 27)**: the supplement of the 45-minute waveform index, one later paper that computes it, and the two sources of the traffic light. Do not open any of them without a yes.
- **The first fit of E0, E1 and E2 to real rows (decision 18)**, by the protocol of [ADR-0097](adr/0097-first-fit-protocol.md) (proposed). It shows whether the fits work on real rows, and nothing about skill.
  - Get the rows with `uv run rupture catalog fetch-earthquakenpp SCEDC_20` (12 MB). Never commit them.
  - **Read rows only through `rupture.pipelines.recorded_event_data.load_before_cut`, which stops at 1998-01-01.** This fit cuts at 1990-01-01, and 1990 to 1998 stays unread (decision 23). Compare no models.
  - The engine may import only `rupture.domain`, numpy, scipy and pydantic; a test checks it.
- **The second version of the repaired baselines (decision 16)**: `era-aligned-v2` ([ADR-0090](adr/0090-era-aligned-v2.md)) and its runner `rupture evaluate recipes` ([ADR-0094](adr/0094-recipe-comparison-runner.md)) have run on SYNTHETIC catalogues only. The real run needs the private catalogues.
- **ETAS-I against ETAS on real data, and the vintage replays (decisions 14 and 17).** The review advises waiting with the first and stopping the replays as evidence (decision 19). Drafts are in [experiments/_drafts/needs-expected-counts](../experiments/_drafts/needs-expected-counts/README.md), whose README lists the open fields, among them the ceiling on the branching ratio that refuses both Türkiye drafts as they stand.
- **Calculated counts in the aftershock service and the challengers' ETAS part** ([ADR-0096](adr/0096-new-forecasts-calculated-one-law.md)): the service's committed checks would have to be run again, and an ensemble has to carry the background law in its `id` first.
- **Connect the batched simulator to a forecast** (decision 11), and **stage 3 of the inference work** (decision 12; [INFERENCE_DESIGN](INFERENCE_DESIGN.md) § 16).
- **Adding sequences to the one-neuron comparator, scheduling snapshots, registering with CSEP.**
- **The forecast ledger is off on purpose. Do not switch it on.** A launch needs the owner's agreement, somebody to run it for about three years, an independent observer with a complete listing of the public log, models refitted on ComCat-only history, and a live trial: no real fetch or timestamp has ever been made ([infra/ledger/README.md](../infra/ledger/README.md)). What is still weak is in [LEDGER_WEAKNESSES](LEDGER_WEAKNESSES.md) § 5.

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
- Never switch on the ledger, write the owner's approval file (decision 18), or delete, rebuild or push what the last section lists.
- Ask before a download over 5 GB, a paid service, or any new experiment on real test data. The Nepal and Türkiye windows from 2022 on are test data too.
- **`rupture evaluate run` does not ask for a registration.** It scores any stored forecast whose window has closed, and so does
  `rupture evaluate schedule`. Do not score a new forecast on real data with them before it is registered.

## Waiting for the owner

The owner holds the GitHub account `dizzy1900`. Other pages cite these numbers, so keep them. *Advised* repeats the linked page, and "no advice" means that none is recorded.
**Only decision 9 puts something that exists at risk by waiting.** (Under 7 and 9, months that nobody records are lost too.) For the rest, no answer means that nothing new runs on real earthquakes.

1. **Decided 2026-12-31: new forecasts use the calculated count** instead of simulations
   ([ADR-0096](adr/0096-new-forecasts-calculated-one-law.md)). Published ones are simulated: no gain over one of those should be
   believed without a check of its simulation error. Any new experiment on real test data still needs a yes.
2. **What counts as success for T5?** "5 of the 7 datasets" cannot be met honestly, and it asks for an interval that is suspended ([ROADMAP](ROADMAP.md) § 5, T5; § 1.3 repeats both and § 10.3 the interval).
   - *Advised:* let T5 end in one measured gain without a verdict, because none of three rules tried could support "beats" ([ADR-0102](adr/0102-t5-on-whole-sequences.md)). If you refuse that, close T5's claim on Californian catalogues. *Since 2027-01-01 we advise against that one measurement (decision 23); if you agree, the second way is what is left.* An older proposal is [FORECASTER_DESIGN](FORECASTER_DESIGN.md) § 13 item 4.
   - *If nothing is decided:* T5 has a goal and no usable success criterion.
3. **Which design governs the word "beats"**: ADR-0082 or the forecaster design ([INFERENCE_DESIGN](INFERENCE_DESIGN.md) § 15.1)?
   - *Advised:* ADR-0082 governs what may be said and T5 keeps its own score and data rules, because no interval has passed calibration. The rule for promoting a model then needs a successor; § 15 gives three options and chooses none.
   - *If nothing is decided:* the tests stay suspended, and nobody may write that one model beats another.
4. **Does plain ETAS join the T5 comparators** ([FORECASTER_DESIGN](FORECASTER_DESIGN.md) § 13 item 11)?
   - *Advised:* yes, the plain ETAS whose fit is told the completeness curve, because it scored above ETAS-I in both synthetic worlds tried ([ADR-0103](adr/0103-fitted-etas-i-and-missing-events.md)).
   - *If nothing is decided:* a model could beat ETAS-I and still lose to plain ETAS. Until then every claim has to state both gains.
5. **What becomes of T7, the Cascadia slow-slip forecast?**
   - *Advised:* replace it by the narrower audit of the published result in [SLOW_SLIP_FEASIBILITY](SLOW_SLIP_FEASIBILITY.md) § 5 and remove proposition 3's slow-slip clause, because a forecast test needs 35 to 52 years of episodes. The later review calls the audit optional.
   - *If nothing is decided:* the roadmap keeps a test that should not be started. Nothing runs.
6. **Does T4 get the two conditions proposed in [ROADMAP](ROADMAP.md) § 4?** They are a false-alarm rate shown to hold on quiet years, and a second position solution that uses nothing from after the origin time.
   - *Advised:* add both, because a nominal 1 % test really ran at 0.2 % or 6.7 %. Do not run the test on the events in hand ([GNSS_PRECURSOR_PROTOCOL](GNSS_PRECURSOR_PROTOCOL.md) § 5).
   - *If nothing is decided:* the criterion stays as written. The track does not start without a geodesist anyway.
7. **Does anybody run the forecast ledger, for about three years?** The seven questions are at the top of [ADR-0081](adr/0081-prospective-forecast-ledger.md). Two points of its rule come first. Quitting is cheaper than losing: an operator who stops before
   the look gets "undecided". Since [ADR-0116](adr/0116-ledger-weaknesses.md) a registration can say "not supported" instead. And 9 region-months need 8 wins, so a short claim has almost no room for a loss.
   - *Advised:* leave it off until the conditions under "What to do next" are met. Count a stop as "not supported", for everybody and not by choice, and keep the 8 wins, which the error budget forces ([expert-questions](expert-questions/README.md)).
   - *Also open, no advice:* the public board of ADR-0057 has no track, so two of the project's own failure tests cannot fire. Write a track or reword them ([ROADMAP](ROADMAP.md) § 13 item 11).
   - *If nothing is decided:* it stays off and costs nothing. Months not recorded cannot be recovered later.
8. **Keep or replace rows that were public before the sharing rule was settled?** They are three older California fixtures, and other agencies' solutions repeated in ComCat rows (ADR-0072).
   - *No advice.* Decided on 2026-12-26 for one case only: the dates and magnitudes of 11 large earthquakes in the evidence for ADR-0084, read from ISC rows, may stay.
   - *If nothing is decided:* they stay public as they are.
9. **Where are the private catalogues, the fits and future snapshots stored** (ADR-0072, [DEPLOYMENT](DEPLOYMENT.md), "A real DVC remote")?
   - *Advised for catalogues and fits:* Cloudflare R2, because it is free at this size, though it needs an account with a payment method. Keep it private until somebody confirms that ISC and GCMT rows may be passed on.
   - *Snapshots* need a private store of their own. Of two options, [SCHEDULER](SCHEDULER.md) calls a private S3 bucket the more dependable.
   - *If nothing is decided:* the exact catalogues exist only on the original machine and in one private copy made on 2027-01-01, which nothing keeps up to date (last section); a clone cannot fetch any, and no snapshots are taken.
10. **Acceptance of the proposed ADRs**: 0057, 0073, 0075 to 0095, 0097 to 0104, 0106, 0109, 0113 to 0118. Many have a question of their own in this list. One open point in ADR-0095 is whether RMSE and MAE
    stay refused everywhere, since track T7 may want MAE for a duration.
    - *No general advice.* Several need a seismologist, a geodesist or a statistician. There is no record that one has read any of them, and no rights holder has been asked anything.
    - *If nothing is decided:* they stay proposals. New forecasts already use ADR-0077 and ADR-0087, through ADR-0096.
11. **Accept ADR-0080, the magnitude tail a simulator should use, and weight it by plate-boundary length or by event rate?** It is ready for a decision ([its amendment](adr/0080-magnitude-tail-declared-corner.md#amendment-2026-12-31-what-the-owner-needs-to-decide)).
    - *Advised:* length. For Nepal the choice changes nothing; for Türkiye it changes expected counts by about 1 % and the number of magnitude 7.8 or more by 11 to 13 %. A seismologist ([brief 6](expert-questions/6-seismologist-corner-magnitude.md)) could change values, not the rule. The adapter change, the registration and the place of
      storage are proposed as conditions for a first real forecast, not for this decision.
    - *If nothing is decided:* both ETAS programs can draw this tail since [ADR-0100](adr/0100-tapered-magnitudes-in-the-programs.md), but nothing uses it and the batched simulator cannot serve a forecast.
12. **What does doubled clustering mean for a full ETAS law** ([INFERENCE_DESIGN](INFERENCE_DESIGN.md) §§ 7 and 19 item 1)? The other questions of that list were decided on 2026-12-26.
    - *Advised:* the definition by effect in § 7, because doubling every event's productivity would be a change of 16 to 22 times.
    - *If nothing is decided:* design stage 3 of the inference work waits. It also needs ADR-0077 and ADR-0080 accepted.
13. **What should gate S2(a) ask for** ([ADR-0078](adr/0078-recorded-event-log-score.md))? It wants ETAS-I to recover half of what plain ETAS loses to missing events. On synthetic catalogues the best forecaster restricted to recorded events recovers about 34 % at most, on average
    (one parameter set, true parameters, against plain ETAS told the curve). Fitted ETAS-I recovered none of that loss in two worlds, and 13 % and 11 % of the larger loss of plain ETAS that takes the catalogue as complete.
    - *Advised* ([ADR-0103](adr/0103-fitted-etas-i-and-missing-events.md)): drop "half of the loss". Ask that the base beat plain ETAS that ignores missing events, and be no worse than plain ETAS that is told the curve, by a tolerance you set, also when the curve is wrong. ETAS-I would fail that, so the base would be the second plain ETAS.
    - [ADR-0101](adr/0101-gate-chain-and-adaptive-comparators.md) lists four changes to the chain of gates: another question for S2(a); a tolerance in the rule that a model may be no worse on any of 18 comparisons, which may stop a good model (0.1 to 91 % pass, by assumption); one read of the data instead of three; and asking first whether adapting pays.
      The fourth comes before the others, because it is cheap and not because the gain is large, but we advise against it (decision 23). The other three, this question among them, can wait unless the filter for each earthquake is taken up again (ADR-0102).
    - *If nothing is decided:* ADR-0078 asks fitted comparisons to wait, and with this gate T5 is very unlikely to succeed whatever the gain is, as far as the synthetic cases show. If decision 23 is ever reopened, it has to say that it may go ahead all the same.
14. **Does ETAS-I against ETAS go ahead on real data, and how is it judged while every interval is suspended** ([INFERENCE_DESIGN](INFERENCE_DESIGN.md) §§ 5 and 15)? All eight interval methods and the preference rule failed. The one not ruled out later, `INT-BET`, a cautious limit on how far counts can exceed the baseline's,
    cannot be used for a model that moves forecast rate from place to place, which is what ETAS-I does here.
    - *Two records differ.* [ADR-0099](adr/0099-judging-spatial-comparisons.md) recommends going ahead, as a description only and without waiting for a method; that is our judgement and not the frozen rule's. The later review advises not to make it now (decision 19). The reason for both: in simulations like the Nepal draft the best possible test of target places finds a correct ETAS-I in 6 to 19 % of cases, depending on the size
      of the difference and how clustering is counted. That is for known parameters, the 2022-01-01 fits and ETAS-I without its weights on past events, and it says nothing about totals.
    - *Also:* may `WINDOW-BET`, a test that gives each window one vote, be named in a registration? It was not ruled out for larger differences and does not measure gain. We recommend asking a statistician first.
    - *If nothing is decided:* nothing is registered, and any result could only be described.
15. **Decided 2026-12-31: the smoothed background law, for the background and for the parents of its aftershocks**, in new forecasts
    only ([ADR-0096](adr/0096-new-forecasts-calculated-one-law.md), [ADR-0087](adr/0087-one-background-law.md)). An experiment still names its
    law in its registration.
16. **Is one exploratory run of `era-aligned-v2` made** ([the draft](../experiments/_drafts/era-aligned-v2-exploratory.md) and [its open fields](../experiments/_drafts/era-aligned-v2/README.md))? About 3.9 processor hours.
    - *Advised* ([ADR-0090](adr/0090-era-aligned-v2.md), option A): yes, as a description, because one change is isolated and its map passed every mark. It can stop version 2 but cannot adopt it. The later review finds nothing on real earthquakes that is a go (decision 19).
    - *A yes has to settle* the open fields: ceilings on the branching ratio and on processor hours, how the result is read, and when it counts as failed. For Türkiye, leave out the version without a maximum magnitude or set its ceiling above 1.044. The yes also approves the smoothed background law for this run, which decision 15 does not cover. Run it where the committed fits were made: version 2 must repeat version 1's fit exactly, or the run
      stops with no result (ADR-0094 § Not covered).
    - *If nothing is decided:* the published baselines stay, with the faults ADR-0084 found.
17. **Does the Türkiye ETAS-I comparison declare a maximum magnitude, which, and with what ceilings on the branching ratio** ([ADR-0093](adr/0093-etas-i-declared-maximum.md) § For the owner)? And may the later ETAS-I fits be made before registering?
    - *No maximum is advised;* the trade-offs are there. The reason for the choice may use nothing later than 2021. For the ceiling, 1.0 admits both models at 2022 under every maximum listed.
    - *If nothing is decided:* the Türkiye comparison is refused at a ceiling of 1.0. It matters only if decision 14 is a yes.
18. **Is the first fit of E0, E1 and E2 to real rows made** ([ADR-0097](adr/0097-first-fit-protocol.md))? 23,170 targets of SCEDC_20, 1985 to 1989; 4 to 7 processor hours, ceiling 10.
    - *Advised:* wait. Nothing that needs it is a go ([PROGRAMME_REVIEW](PROGRAMME_REVIEW.md) § 8), and the check it was to wait for ended in the advice to stop (decision 23). ADR-0103 adds: do not expect ETAS-I to be the better base there, and do not read gate S2(b)'s ceiling from the fit as it stands.
    - *A yes* is a file, `experiments/_first-fit/owner-approval.json`, that the owner commits; ADR-0097 § The runner says what goes in it. No agent writes it. **Take the plan's hash last**: it covers every file of the package, so any merge that changes the package changes it. Say also whether the fitted parameters may be committed.
    - *If nothing is decided:* the runner refuses to start.
19. **Accept [ADR-0104](adr/0104-programme-order-by-power.md)**, the order and stop list of [PROGRAMME_REVIEW](PROGRAMME_REVIEW.md)? Its § 8 has five questions; three of them are decisions 18, 20 and 23.
    - *Advised:* its authors, who are AI agents, propose it; no expert has read it. It stops the replays as evidence, T6 and T7 as forecasts and T5's filter for each earthquake, lets most other tracks wait for a named thing, and approves no reading of earthquakes. Its § 6 gives the best argument against: that it is timid.
    - *Also advised:* fetch, in a browser, the supplement of Lippiello et al. (2025, doi 10.1029/2025GL115466). The reading has stopped there ([WAVEFORM_INDEX](WAVEFORM_INDEX.md) § 2). It lists 68 earthquakes with their outcomes, some in reserved periods, so whoever reads it should not later choose rules for that index. A later, second yes would let us read a list of earthquakes once, to count the unused ones.
    - *If nothing is decided:* the roadmap's order stands on paper, no track is stopped, and the waveform question stays closed to us.
20. **Look for outside experts, and whom?** [A page for you](expert-questions/for-the-owner.md) says whom to look for, in what order, and has a message to adapt; [six briefs](expert-questions/README.md) need no knowledge of this repository. Nobody has been contacted.
    - *Advised:* if you send one, send brief 1, to a statistician.
    - *If nothing is decided:* the tracks that wait for a statistician (T3) or a geodesist (T4) go on waiting.
21. **Decided 2027-01-02: gains are reported in pairs, never as a share of what is left to predict** ([ADR-0105](adr/0105-predictability-budget.md), SYNTHETIC; [first page](PREDICTABILITY_BUDGET.md)).
    The table of budgets for 5 to 10 regions is dropped, and no run on real earthquakes follows.
22. **Decided 2027-01-02: ETAS-positive is left out of the first fit** ([ADR-0107](adr/0107-positive-targets.md), SYNTHETIC; [first page](ETAS_POSITIVE.md)). *Still open:* would you open the paper in a browser (doi 10.1785/0120260082; its site refused us) and answer the four questions of § 7?
    - *Advised:* yes. If our reading is not theirs, the test has to be repeated.
    - *If nothing is decided:* our reading stays unchecked.
23. **Is T5's one measurement on 1990 to 1998 given up** ([ADR-0114](adr/0114-sequence-go-or-stop.md), SYNTHETIC; [first page](SEQUENCE_GO_OR_STOP.md))?
    - *Advised (2027-01-01, in place of two earlier "wait"s):* **yes, stop, and leave those years unread.** The tool did not mislead in what was tried, and a guard catches an `α` that is 0.3 too high, barely within its limits. But no document here names an action that depends on the expected 0.009 to 0.018 nats an event, and 6 of 21 single readings missed a gain that was there.
    - *What would reopen it:* you name, before any reading, who does what at which gain. Wanting the number for its own sake is your right too; we do not advise it. Either way it spends those years for good, needs decision 18 first and a change of the runner.
    - *If nothing is decided:* those years stay unread, and nothing breaks.
24. **Decided 2027-01-02: no test of EEPAS on the 19 published earthquakes**, and any later claim for it must beat a sharp fixed map and ETAS with the same lag, not the smooth map PPE alone ([ADR-0108](adr/0108-eepas-null.md), SYNTHETIC; [first page](EEPAS_NULL.md)). The study gave no verdict, since one mark failed; we advise against a repeat.
25. **Decided 2027-01-02: nothing here is called Q until the authors' own values have been repeated** ([ADR-0110](adr/0110-waveform-index-reading-and-null.md); [first page](WAVEFORM_INDEX.md)). *Still open:* may one later paper that says it computes the waveform index (doi 10.1016/j.eqrea.2026.100457) be read, and by whom? One reader, and through its report the session that wrote the drafts, saw a few fragments of its preprint; they are out of the tree.
    - *Advised:* only by whoever reads the supplement (decision 19), because it may repeat it. Writing to the authors for their code and counting rules is a separate choice; nobody has been contacted.
    - *If nothing is decided:* the paper stays unread, and the drafts stay drafts.
26. **Decided 2027-01-02: as a habit, somebody who proposes a learned model for real data first shows on made-up catalogues that it finds a planted pattern of the kind it claims, and shows nothing where there is nothing** ([ADR-0111](adr/0111-practice-worlds.md), SYNTHETIC; [first page](PRACTICE_WORLDS.md)). It is not a gate; the ten-minute run shows strong patterns only.
27. **Decided 2027-01-02: "95 %" is never quoted for the traffic light without "20 of 21, one row ahead of knowing nothing", and a later test fixes its rule beforehand** ([ADR-0112](adr/0112-traffic-light-null.md), SYNTHETIC; [first page](TRAFFIC_LIGHT_NULL.md)). *Still open:* may the authors be asked how the values of their 25 single mainshocks were computed and how many earthquakes each sequence has? And who may open the unread sources (the 2018 supplement, the 2019 source data), which show earthquakes of the reserved periods?
    - *Advised:* ask the one question when the owner is ready to write (nobody has been contacted); the sources only by someone who will not choose rules for a real test. The agents of that session have already seen the method's results for six reserved earthquakes and may not choose them either.
    - *If nothing is decided:* the row stays "wait", and nothing is drafted for real data.
28. **Accept [ADR-0113](adr/0113-pretrained-network.md)** (SYNTHETIC; [first page](PRETRAINED_NETWORK.md)): no network trained beforehand goes to real earthquakes until its conditions are met, and it is always compared with the best plain model told the same?
    - *Advised:* yes, and not to develop this network further. *If nothing is decided:* the same in practice; nothing is drafted for real data.
29. **Accept [ADR-0115](adr/0115-magnitude-dependence-null.md)** (SYNTHETIC, no verdict; [first page](MAGNITUDE_DEPENDENCE_NULL.md)), and is the study run again so that it has one (a new plan with the failed mark restated beforehand, new catalogues, about 1.5 processor hours), with or without a new world that loses as many early aftershocks as the published catalogue?
    - *Advised:* accept; run it again only if a verdict is wanted to quote outside the repository, and build the new world only together with that.
    - *If nothing is decided:* the row stays "wait", the published gain is quoted with what independent magnitudes gave and with "no verdict", and nothing is drafted for real data.
30. **Accept [ADR-0117](adr/0117-told-beforehand.md)** (SYNTHETIC; [first page](TOLD_BEFOREHAND.md)): no model told beforehand becomes a comparator for a real region until its conditions are met; a told model's gain over fitted ETAS is always shown beside the gain of an ETAS that is told no range but averages and reads on; and a model's own doubt is not taken as a safeguard until it is shown to go off where the model loses?
    - *Advised:* yes, and not to develop this model further. Worth a plan of its own, still on made-up catalogues: whether that generic ETAS, or ETAS fitted again as it reads, is a fairer opponent than ETAS fitted once when events are few.
    - *If nothing is decided:* the same in practice; no range is set for any region and nothing is drafted for real data.
31. **Accept [ADR-0118](adr/0118-search-by-cases.md)** (a reading; [first page](WHERE_IT_CAN_BE_SEEN.md)): a review counts independent cases first, and a *blind count*, which prints only "enough" or "not enough", becomes a defined step that needs a yes each time? And later, for the nearest candidate: one such count?
    - *Advised:* accept. Let the null on invented catalogues be built first; it needs no yes and may end the candidate. Say yes to the count only after that null has passed, and only with one sentence: "if the standard aftershock table is low by a factor of 2 we change ..., and if not we ...". Without such a sentence, do not count.
    - *If nothing is decided:* nothing runs on real earthquakes; the sequences keep accumulating and none is spent.
33. **May the blind count for the aftershock table's chance run** ([ADR-0120](adr/0120-larger-aftershock-chance.md), SYNTHETIC; [first page](LARGER_AFTERSHOCK_CHANCE.md))? It would read a list of real earthquakes and print one word, "enough" or "not enough". The null that decision 31 asked for first passed the marks fixed beforehand, and a review of the result then found where it fails: the one test of four that holds needs more than 500 sequences in about 50 zones, and zones that are independent of each other, which nobody can show.
    - *Advised:* no. No use is named; a published count stood at about 0.7 of the table for two days; the likely answer, a table off by 1.0 to 1.3 either way, could not be read; and the test's own condition cannot be checked without looking at what followed. A yes needs, in this order: the sentence of decision 31; the seven open fields of the [draft](../experiments/_drafts/larger-aftershock-count-rule.md) closed, three of them with a seismologist; the rule frozen and your approval on `main`.
    - *Asked separately:* accept ADR-0120? *Advised:* yes. It names which reading of the table is meant; it asks a later candidate whose cases are sequences to name the unit it takes to be independent; and it notes that this program's "enough" is weaker than the blind count of ADR-0118 (decision 31), without settling which is right.
    - *If nothing is decided:* nothing runs on real earthquakes; the draft stays a draft and its program goes on refusing.

**Not ripe yet; each will need a yes when somebody proposes it:** another default for the aftershock service's first day ([AFTERSHOCK](AFTERSHOCK.md) § 8), corrected completeness and `b` values for Nepal and Türkiye (RELEASE_STATUS § Regional inputs), money for T8's second stage,
and the other decisions of [FORECASTER_DESIGN](FORECASTER_DESIGN.md) § 13, before that design is built.

## Loose ends

- `dvc status` lists the Nepal and Türkiye catalogues and ETAS-I fits as changed, because code they depend on has
  moved. `dvc.yaml` says why they are left so. Do not refit to make it quiet.
- `rupture.domain.geodesy` (a module) and `rupture.geodesy` (a package) have confusingly similar names.
- Commits carry git's placeholder author, "Your Name". Set `user.name` before the next one.

## Only on the original machine

The original machine is the owner's main computer. **Checked there on 2026-12-31:** the main checkout holds both catalogues, the fits and the branches below, and the rows of both catalogues give the
event hashes that the registrations of the simulation-noise audit name. **A new clone holds none of this.**

**Data that cannot be recovered if it is lost.** In the main checkout there, `data/catalogs/` holds the exact Türkiye and
Nepal catalogues, and `baselines/etas/` and `baselines/etas-i/` the fits. They are not in git. Since 2027-01-01 the owner
holds one private copy of them, of the raw files named below and of the private branches, on a second computer, checked by checksum. It is a single copy, not kept up to date (decision 9).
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

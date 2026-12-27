# Handover, 2026-12-27

Start here. This page says where the project is, what to do next and what not to break. Nothing is scheduled
and no money is being spent. [RELEASE_STATUS.md](../RELEASE_STATUS.md) is the authority on what has run; it is
a dated ledger, so an older paragraph in it describes the day it was written.

## In one minute

- `main` holds everything finished.
- **The simulation-noise audit is finished** ([ADR-0085](adr/0085-simulation-noise-audit.md)). The published ETAS
  forecasts averaged too few simulations, so ETAS usually scored too low. Measured against the calculated
  forecast, the challengers' Türkiye gains turn negative, and one window decides that sign for two of them. The
  ensemble's own ETAS part is still simulated there; with both sides calculated its gain is about +0.05 (post hoc).
  Published numbers were kept, with dated notes.
- What each other piece still needs is under "What to do next".
- No model has been shown to beat ETAS here.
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

`make help` lists the targets. The last command took 11 to 19 minutes in recent CI runs. Some checks need
earthquake rows this repository may not publish. They skip and name the command that downloads the data.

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
| 23 | A score for incomplete catalogues (ADR-0078, ADR-0079) | On synthetic catalogues ETAS-I scores below plain ETAS. One of its gates, S2(a), is not met and two were not run. No model fitted, nothing real scored |
| 24 | ETAS expected counts, calculated not simulated (ADR-0077) | Only the audit (30) calls it. 30 also extended it to fits with 0 ≤ ω < 1 |
| 25 | A batched ETAS simulator: 10,000 one-day catalogues in under a second (ADR-0083) | It agrees with the package and with the calculated counts. Only the audit's later check calls it. It needs a hard maximum magnitude, and ADR-0080 proposes a taper instead |
| 26 | A repaired recipe for the Nepal and Türkiye baselines (ADR-0084) | Not for adoption as designed: worse in Nepal on 2015 to 2021, and it makes b worse when completeness improves five years before the cutoff. A second version needs its own name and declaration before its first real run |
| 27 | Stage 1 of the inference calibration, on synthetic catalogues | All eight interval methods and the preference rule fail. Nothing is adopted |
| 29 | Models no longer import pipelines, and eleven unused functions are gone (ADR-0086) | No behaviour changed |
| 30 | The simulation-noise audit of the published ETAS scores (ADR-0085) | Material in both regions: +1.12 nats per event in Türkiye, mostly one window, and +0.06 in Nepal, where the published run was a favourable draw (fresh runs average +0.31, post hoc) |
| 32 | Stage 2 of the inference calibration, on synthetic catalogues | The rank tests hold where windows depend on each other, but not on schedules known to hold a very large earthquake. One bound fails and one is not ruled out. On quiet 55-window schedules window counts alone cannot reliably show a factor of two between totals. No support at 110 windows either. Nothing is adopted |
| 33 | Fixes from a read of the repository by someone new to it | `make help` works, `.env` is read, suspended figures are labelled when printed |

## What to do next

None of these is started.

**Needs nobody's yes** (engineering, synthetic data or design; no new score on test data):

1. **Best first task: the two open engineering gates of the recorded-event score (23).** Track T5 can fit nothing
   until its score is fast enough and checked.
   - S1(f) asks for one pass over SCEDC_20 in under 120 s and 8 GB, with the cost per retained pair written down.
     Today the smaller ComCat_25 takes 277 s.
   - S1(c) checks the shortcut for distant events that such a speed-up would need. That shortcut does not exist yet.
   - Start with [ADR-0078](adr/0078-recorded-event-log-score.md) § Cost and its gate table, then
     `src/rupture/scoring/recorded_event/`. Get the rows with `rupture catalog fetch-earthquakenpp SCEDC_20` and
     never commit them.
   - **Read them only through `rupture.pipelines.recorded_event_data.load_before_cut`, which stops at 1998-01-01.**
     The years 1998 to 2006 are the validation period, read once and later. The design words this gate for rows before
     2007; running it on those needs an ADR of its own, so report the timing as "before 1998". Compare no models.
2. **A second version of the repaired baselines (26)**, on paper: its own name, and a declaration before its first
   real run ([ADR-0084](adr/0084-era-aligned-baseline-recipe.md) says what was wrong with the first).
3. **The smaller tasks in [CONTRIBUTING](../CONTRIBUTING.md) that score nothing new**: the test that refuses bad
   metrics, a written null result, the rebuttal ledger, building the Docker image. Adding sequences to the one-neuron
   comparator, scheduling snapshots and registering with CSEP need the owner's yes.

**Needs the owner's yes first:**

4. **Best experiment on real data: ETAS-I against ETAS**, and the vintage replays after a mainshock. Drafts are in
   [experiments/_drafts/needs-expected-counts](../experiments/_drafts/needs-expected-counts/README.md). The
   calculated counts they waited for are connected (30), so what is left is to fill in the open fields and register.
   All five drafts still name a bootstrap interval that is suspended; replace it before registering. The ETAS-I ones
   need the private catalogues, and the draft script there must not be used as it is.
5. **Issue forecasts from the calculated count** (item 1 of the owner's list).
6. **Connect the batched simulator (25) to a forecast**, once its magnitude tail is settled (item 11).
7. **Design stage 3 of the inference work (32)**: check the rank tests with the real simulator. It waits for item 12
   ([INFERENCE_DESIGN](INFERENCE_DESIGN.md) § 16).

- **The forecast ledger (22) is off on purpose. Do not switch it on.** A launch would need the owner's
  agreement, somebody to run it for about three years, an independent observer with a complete listing of
  the public log, models refitted on ComCat-only history, and a live trial: no real fetch or timestamp has
  ever been made ([infra/ledger/README.md](../infra/ledger/README.md)). It would also need two known
  weaknesses fixed (ADR-0081 § What is still weak): a shortened reading that can hide a
  second version of a forecast, and claims that can be won on magnitude rounding alone.

For any new branch: have someone who did not write it check it, merge `main` in, and merge when CI is green
on that exact commit. One at a time. Delete the branch on GitHub afterwards.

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

## Waiting for the owner

1. **Whether issued forecasts should use the calculated count** instead of simulations (ADR-0077, ADR-0085).
   Until then, no gain over a simulated forecast should be believed without a check of its simulation error.
   Any new experiment on real test data still needs a yes.
2. **T5's success criterion.** "5 of the 7 datasets" cannot be met honestly
   ([ROADMAP](ROADMAP.md) § 5, T5).
3. **Which design governs the word "beats"**: ADR-0082 or the forecaster design
   ([INFERENCE_DESIGN](INFERENCE_DESIGN.md) § 15.1).
4. **Whether plain ETAS joins the T5 comparators** ([FORECASTER_DESIGN](FORECASTER_DESIGN.md) § 13 item
   11). ETAS-I scored below it on synthetic data (ADR-0078).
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
10. **Acceptance of the proposed ADRs**, 0073 and 0075 to 0086. Several need a seismologist, a geodesist or a
   statistician. There is no record that one has read any of
   them, and no rights holder has been asked anything.
11. **The magnitude tail a simulator should use** ([ADR-0083](adr/0083-batched-etas-simulator.md)): teach it
    the taper of ADR-0080, or declare a hard maximum. Until then it cannot serve a forecast.
12. **What doubled clustering means for a full ETAS law** ([INFERENCE_DESIGN](INFERENCE_DESIGN.md) §§ 7 and 19,
    item 1, which proposes an answer). It also needs ADR-0077 and ADR-0080 accepted. The other questions of that
    list were decided on 2026-12-26 and stage 2 has run on them.
13. **What gate S2(a) should ask for** ([ADR-0078](adr/0078-recorded-event-log-score.md)). Recovering half of
    plain ETAS's loss is out of reach on its synthetic catalogues: at most about 34 % at true
    parameters. ADR-0078 asks that fitted comparisons wait for this.

## Loose ends

- `dvc status` lists the Nepal and Türkiye catalogues and ETAS-I fits as changed, because code they depend on has
  moved. `dvc.yaml` says why they are left so. Do not refit to make it quiet.
- `rupture.domain.geodesy` (a module) and `rupture.geodesy` (a package) have confusingly similar names.
- Commits carry git's placeholder author, "Your Name". Set `user.name` before the next one.

## Only on the original machine

**Data that cannot be recovered if it is lost.** In the main checkout, `data/catalogs/` holds the exact Türkiye and
Nepal catalogues, and `baselines/etas/` and `baselines/etas-i/` the fits. They are not in git and have no backup.
**Do not delete or rebuild them**: the simulation-noise audit accepts only these catalogues. The raw provider
files they were built from are in `data/interim/kept-2026-12-27/`, with all 264 batch files of calibration stage 1
(82 of them are not in git). None of this may be published.

**Branches.** These branches hold rows that may not be published, or early copies of work that has since been cleaned.
**Never push them, and never use `git push --all` or `--mirror` there:** `integrate/2026-12-local`,
`feat/completeness-field-estimator`, `feat/dense-catalogue-benchmark`, `feat/comcat-vintage`,
`feat/recorded-event-scoring`, `feat/gnss-precursor-protocol`, `feat/slow-slip-feasibility`, everything under
`local/` and everything under `wip/`. Everything of value in them is in a pull request above, apart from
the restricted rows.

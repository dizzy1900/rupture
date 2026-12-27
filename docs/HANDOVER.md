# Handover, 2026-12-26

Work paused here on purpose, at the owner's request. Nothing is running, nothing is scheduled and no money
is being spent.
[RELEASE_STATUS.md](../RELEASE_STATUS.md) remains the authority on what has run.

## In one minute

- `main` holds everything finished: pull requests 11 to 29. Its checks passed after 29, OpenQuake included.
- **One thing is half done: the simulation-noise audit** (draft 30, branch `feat/simulation-noise-audit`).
  It is paused with 114 of 220 windows saved and no score read. Start there:
  [reports/simulation-noise](https://github.com/dizzy1900/rupture/blob/feat/simulation-noise-audit/reports/simulation-noise/README.md) has the commands and the steps after them.
- What each other piece still needs is under "What to do next".
- **No forecasting result has changed.** No model has beaten ETAS here, and this period produced no
  claim that one does.
- The significance tests stay suspended. Stage 1 of the calibration has run on synthetic catalogues,
  and no interval method and no preference rule passed.

## Set up

```
git clone https://github.com/dizzy1900/rupture && cd rupture
uv sync
make validate-rupture
```

Some checks need earthquake rows this repository may not publish. They skip and name the command that
downloads the data.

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
| 24 | ETAS expected counts, calculated not simulated (ADR-0077) | Only the audit calls it, in draft 30, which also extends it to fits with 0 ≤ ω < 1 |
| 25 | A batched ETAS simulator: 10,000 one-day catalogues in under a second (ADR-0083) | It agrees with the package and with the calculated counts. Nothing calls it. It needs a hard maximum magnitude, and ADR-0080 proposes a taper instead |
| 26 | A repaired recipe for the Nepal and Türkiye baselines (ADR-0084) | Not for adoption as designed: worse in Nepal on 2015 to 2021, and it makes b worse when completeness improves five years before the cutoff. A second version needs its own name and declaration before its first real run |
| 27 | Stage 1 of the inference calibration, on synthetic catalogues | All eight interval methods and the preference rule fail. Nothing is adopted; stage 2 has not run |
| 29 | Models no longer import pipelines, and eleven unused functions are gone (ADR-0086) | No behaviour changed |
| 30 (draft) | The simulation-noise audit of the published ETAS scores (ADR-0085) | **Paused, no result** |

## What to do next

**First, finish the audit (30).** The owner approved it, so it needs no new decision. It must run on the
original machine: it needs the exact catalogues in `data/catalogs/`, which are not in git and may not be
published. Do not delete or rebuild them.

None of the rest is started. Most wait for a decision in the owner's list below.

- **Draft registrations that waited for calculated counts** (ETAS-I against ETAS, and vintage replays after
  a mainshock) can now move: draft 30 connects the counts, so merge it first. They are in
  [experiments/_drafts/needs-expected-counts](../experiments/_drafts/needs-expected-counts/README.md).
  Registering one needs the owner's yes.
- **Recorded-event score (23):** settle what gate S2(a) should ask, run gates S1(c) and S1(f), then fit a
  model. Score nothing real before that.
- **Repaired baselines (26):** design a second version of the recipe, with its own name and a declaration
  before its first real run.
- **Batched simulator (25):** settle its magnitude tail, then connect it to a forecast.
- **Inference calibration (27):** stage 2 is specified and has not run. Its frozen file is
  `experiments/_inference-calibration/2026-12-26-stage-2.yaml`; commit it before writing any code for it.
  About 10 CPU-hours, near 23 at worst, all synthetic.
- **The forecast ledger (22) is off on purpose. Do not switch it on.** A launch would need the owner's
  agreement, somebody to run it for about three years, an independent observer with a complete listing of
  the public log, models refitted on ComCat-only history, and a live trial: no real fetch or timestamp has
  ever been made ([infra/ledger/README.md](../infra/ledger/README.md)). It would also need two known
  weaknesses fixed (ADR-0081 § What is still weak): a shortened reading that can hide a
  second version of a forecast, and claims that can be won on magnitude rounding alone.

For any new branch: have someone who did not write it check it, merge `main` in, and merge when CI is green
on that exact commit. One at a time.

## Rules that are easy to break

- **Merge commits only.** Never squash, rebase or force-push. Registrations and tests rely on commit
  ids and their order (ADR-0056).
- **Never edit a registration or a frozen file** after it is committed. Write a new dated one.
- **No California earthquake from 2007-01-01 on** may be read for T5 before its one registered test.
- **Rows without a clear sharing grant stay out of git, history included.** That covers regional
  network records in ComCat (ids starting `ci`, `nc`, `nn`, `uu`, `uw`, `ak`), all EarthquakeNPP files but
  WHITE, and bulk ISC rows. Counts, fitted values and scores from them may be published (ADR-0075 item
  10, accepted by the owner). A later deletion does not remove a row from history.
- `rupture.adapters._files.require_untracked` guards downloads. Use it for any new one.
- Ask before a download over 5 GB, a paid service, or any new experiment on real test data.

## Waiting for the owner

1. Decided 2026-12-26: the simulation-noise audit may run. It is paused (draft 30). Any other experiment on
   real test data still needs a yes.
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
10. **Acceptance of the proposed ADRs**, 0072 to 0086. Several need a seismologist, a geodesist or a
   statistician. There is no record that one has read any of
   them, and no rights holder has been asked anything.
11. **The magnitude tail a simulator should use** ([ADR-0083](adr/0083-batched-etas-simulator.md)): teach it
    the taper of ADR-0080, or declare a hard maximum. Until then it cannot serve a forecast.
12. Decided 2026-12-26: the first two open questions of the inference design. The support gate is tested
    against doubled clustering and 55 windows cannot earn support; an interval may be too wide if it is
    labelled conservative. **Still open:** what doubled clustering means for a full ETAS law
    ([INFERENCE_DESIGN](INFERENCE_DESIGN.md) §§ 7 and 19, item 1). Stage 2 does not need the answer;
    design stage 3 does.
13. **What gate S2(a) should ask for** ([ADR-0078](adr/0078-recorded-event-log-score.md)). Recovering half of
    plain ETAS's loss is out of reach on its synthetic catalogues: at most about 34 % at true
    parameters. ADR-0078 asks that fitted comparisons wait for this.

## Loose ends

- The four rebuilt Nepal and Türkiye fits are not recorded in `dvc.lock`. Run `dvc commit` for them only
  after confirming the fits are unchanged.
- `rupture.domain.geodesy` (a module) and `rupture.geodesy` (a package) have confusingly similar names.
- Commits carry git's placeholder author, "Your Name". Set `user.name` before the next one.

## Only on the original machine

These branches hold rows that may not be published, or early copies of work that has since been cleaned.
**Never push them, and never use `git push --all` or `--mirror` there:** `integrate/2026-12-local`,
`feat/completeness-field-estimator`, `feat/dense-catalogue-benchmark`, `feat/comcat-vintage`,
`feat/recorded-event-scoring`, `feat/gnss-precursor-protocol`, `feat/slow-slip-feasibility`, everything under
`local/` and everything under `wip/`. Everything of value in them is in a pull request above, apart from
the restricted rows.

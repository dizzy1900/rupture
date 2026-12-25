# ADR-0081 — A small ledger of forecasts sealed before the earthquakes

- **Status:** proposed. Built and rehearsed offline; **not operating, and nobody has agreed to
  operate it.** No job is scheduled, no account was made and nothing was published.
- **Date:** 2026-12-24 (UTC)
- **Smaller alternative to:** [ADR-0057](0057-prospective-open-benchmark.md) (the public board)
- **Related:** [ADR-0054](0054-latency-aware-observation-sources.md),
  [ADR-0056](0056-preregistration-by-git-ancestry.md),
  [ADR-0059](0059-reference-baseline-set.md),
  [ADR-0061](0061-interoperate-with-csep-do-not-fork.md),
  [ADR-0064](0064-data-vintage-and-the-second-clock.md)

## Context

A forecast issued before the earthquakes happen cannot leak. It is the strongest evidence Rupture
could produce, and months not recorded cannot be recovered. ADR-0057 designed a public board for
this and was set back to `proposed` because nobody owned the running of it. This record proposes
something one person could run: no board, no outside submissions, no review panel. Frozen models
issue one forecast per region every 30 days, each is sealed, and each is scored after its window
closes by a rule fixed in advance.

## Decision

If the owner agrees, Rupture runs the ledger in `src/rupture/prospective/` under these rules.

1. **One chain of files.** Each entry (registration, forecast, gap, score, closure) holds the hash
   of the one before it. Payloads are stored compressed and named by hash in the chain.
2. **The rule book is one file.** `verifier.py` uses only the Python standard library. A copy goes
   into every ledger and its hash into the registration. An outsider runs
   `python3 verify-c01.py LEDGER`; timestamps also need `openssl`.
3. **Late input, not early.** The ComCat snapshot is read at most 6.5 hours before the window
   opens. Each entry states when the snapshot was read and when the window opens, as separate
   times, and the registration states how each model treats the hours between.
4. **On time means three things, all before the window opens:** an RFC 3161 timestamp on the entry,
   the entry in a public append-only log, and no undisclosed entry in that log under the same
   identity. The registration must pass the same test 14 days ahead.
5. **The checker brings the log listing.** A listing supplied by the operator would prove nothing,
   so without an independent one every slot reads `unconfirmed` and no claim can succeed.
6. **Gaps come from the calendar.** A slot with no forecast is `missing` whether or not any job
   ran. A slot that is not on time, or whose forecast cannot be reproduced from its sealed inputs,
   counts as a loss for every claim and can never add evidence.
7. **One look.** Each claim states in advance how many region-months with an earthquake it needs.
   It is judged once, on the first that many. There is no interim decision.
8. **A claim needs two things, against the reference and against every control:** enough
   region-months won, and enough evidence (both defined below).
9. **One error budget for the life of the ledger.** Cohort *k* may spend 0.05 x 6 / (pi^2 k^2),
   split over its claims, so stopping and restarting never refreshes the budget. Every cohort stays
   in the chain and on the status page.
10. **Scoring vintage.** ComCat as read at least 90 days after the window closes (ADR-0064), with
    the lateness recorded. Slots are scored in order, the first score stands, and nothing after an
    unscored slot is looked at.
11. **Any model that returns a `ForecastGrid` can enter.** Nothing depends on the deterministic
    ETAS calculation still being built. The same registered 0.1 % of each forecast's total is
    spread evenly over the cells, because the current ETAS grids are exactly zero in some cells and
    one earthquake there would make the score infinite.
12. **Every entry, grid and status page says it is research and not an alert.** The verifier
    treats a missing notice as damage.

### The score

For models A and B on one grid, with n target events in a region-month, take the average over the
events of ln(a/b), where a and b are the two forecasts divided by their own totals. A wins the
month if this is above zero. The *evidence* is the sum of these averages over the months.

- **Wins.** If A wins a month with probability at most one half, whatever happened earlier, the
  exact binomial tail bounds the chance of a false claim.
- **Evidence.** If B's allocation is right for each event, given n and the past, the expected
  average of a/b is 1. The exponential of an average log is never larger than the average, so
  evidence above ln(1/alpha) has probability at most alpha. Events in the same month need not be
  independent.

**What a supported claim means:** A placed probability better than B in more than half of the
region-months with an earthquake, and by a margin that chance would rarely give. It says nothing
about the total number of events, and it is not an average information gain. If wins come in runs,
a model that wins half the time over many years can still pass: with each result repeating the last
with probability 0.7, the win count alone passed in 7.5 % of SYNTHETIC trials against a nominal 2.5 %.
The number of runs is printed beside every decision.

## How the review's objections were settled

| Objection | Settled by |
|---|---|
| **L1** A timely token does not show the forecast was public or the only one | Accepted. Rules 4 and 5. The suggestion to copy GitHub's activity record into the ledger was not adopted: a copy in our own files is our word. See "What is still weak" |
| **L2** Counting wins rewards tiny, worthless edges | Accepted, with a different repair. The suggested threshold on the summed log ratio fails when aftershocks cluster (below), so evidence is averaged within each month. Tempered copies of the reference, or a second simulation seed, can be registered as controls that a claim must also beat |
| **L3** A 72-hour blind gap | Accepted. Rule 3 |
| **L4** Time to decision overstated | Accepted. Restated below for the regions a claim really has |
| **L5** Error not controlled across restarts | Accepted. Rule 9, and the null is stated in full above |
| **L6** ComCat-only magnitudes change the targets | Accepted and **not finished**. The ledger uses ComCat alone for input and scoring, so the committed win rates do not carry over. Models must be refitted before launch |
| **L7** Models to be frozen are not public | Accepted. Parameters are stored in the ledger and every forecast is re-run from the files before scoring. The smoothed model refits itself mechanically. **An ETAS that refits on a registered date is not built**, so a frozen ETAS would weaken with age |
| **L8** Too elaborate | Accepted. One look, one scoring vintage, one timestamp plus one public log. OpenTimestamps and the +365 day rescore were left out |
| **L9** Operator discretion | Accepted. Rule 10; the time-log checkpoint was dropped; no change of environment is allowed within a cohort. Reading ComCat's stored history at exactly +90 days waits for the unmerged work on `feat/comcat-vintage` |

**Why the evidence is averaged within a month.** SYNTHETIC: the reference is exactly right, the
rival is slightly worse by construction, 53 months, one-sided 0.025, unit sizes from the committed
schedules (`docs/evidence/ledger_rule.py`). "Clustered" puts all of a month's events in one place.

| Rule | False claims, independent events | False claims, clustered events |
|---|---|---|
| Win count alone | 0.57 to 1.00 | 0.99 to 1.00 |
| Win count and summed log ratio at ln 40 (the suggested repair) | up to 0.002 | up to **0.49** |
| Win count and per-month average at ln 40 (adopted) | up to 0.001 | up to 0.004 |

## What it would cost

**Money: USD 0 a month** as designed. GitHub's standard runners are free for public repositories
(<https://docs.github.com/en/actions/reference/runners/github-hosted-runners>). freeTSA's page names
no charge, and USGS data are free. That GitHub's terms allow this use is our reading, not a ruling.
A paid runner or paid storage is not included.

| Per issue | California | Nepal | Türkiye |
|---|---|---|---|
| Cells | 7,682 | 2,079 | 1,409 |
| One sealed grid, compressed (measured, smoothed model) | 37 KB | 14 KB | 10 KB |
| The same rates written out in full (measured) | 811 KB | 340 KB | 243 KB |
| Processor time, smoothed model (measured) | 1.1 s | 0.1 s | 0.1 s |

The small size holds for models with one magnitude distribution everywhere, which includes the
current ETAS and the smoothed model. Input snapshots measured 71 to 78 bytes per event.

- **Storage:** two models in three regions come to 0.12 MB of grids per issue. With inputs, the
  estimate is under 20 MB for a 36-slot term.
- **Computing time:** ETAS on the California fixture box took 11 to 23 s of wall time per issue at
  100 simulations, on a busy laptop. At 1,000 simulations on the full history, `RELEASE_STATUS.md`
  estimates 35 to 60 core-hours for 49 windows, or about 0.7 to 1.2 per issue, and the re-run before
  scoring doubles it. That was not measured here.
- **Checking:** the standalone verifier took 1.1 s on the six-slot rehearsal.
- **Attention:** not measured, so no figure is given. The duties are noticing a missed slot,
  re-enabling the schedule if GitHub disables it after 60 days without repository activity
  (<https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows>),
  and reacting when ComCat or the timestamp authority changes.

## How long until it can say anything

Cohort 1, one claim (alpha 0.0304, evidence of 3.49 needed). Power is the chance of a supported
claim if the future looks like the log-linear ensemble's committed region-months against ETAS,
drawn independently. That is optimistic, and those months use the merged catalogue rather than
ComCat alone (L6).

| Region-months judged | Roughly | Wins needed | Win rate for 80 % power (wins only) | Power |
|---|---|---|---|---|
| 20 | Nepal and Türkiye, a quiet 36-slot term | 15 | 0.80 | 0.24 |
| 33 | Nepal and Türkiye, an active term | 23 | 0.75 | 0.39 |
| 53 | All three regions, a quiet term | 34 | 0.69 | 0.65 |
| 69 | All three regions, an active term | 43 | 0.67 | 0.78 |

A term is 36 slots, 2.96 years, plus 90 days. **A challenger with no California fit therefore has
about a one in four to two in five chance of a decision in three years**, and none of the current
challengers has one. Two claims lower the 33-month figure from 0.39 to 0.27. Missing 10 % of slots cuts the
53-month figure from 0.65 to 0.31. An undecided claim is not a null result.

**Disclosure.** Applied afterwards to the committed pseudo-prospective months, this rule would pass
the ensemble against ETAS (34 of 51 won, 33 needed; evidence +7.2). It would fail the gridded model
(22 of 51; -20.6). That is not a finding. The rule was settled with those numbers in view, no
control was applied, and the published position that no challenger is promoted stands.

## Rehearsal

Both runs are offline replays on committed real catalogues, labelled `dry-run` in every entry. The
catalogue files were downloaded in 2026, so their values were revised long after the windows. Slot 3
was skipped on purpose. Evidence: `docs/evidence/ledger_dry_run.json`.

| | California box, 6 slots from 2019-07-01 | Türkiye, 36 slots from 2020-03-01 |
|---|---|---|
| Models | ETAS (test fit, 100 simulations) against smoothed | narrow against broad smoothing |
| Whole ledger on disk | 0.78 MB | 1.03 MB |
| Added per issue | 57 to 146 KB | 22 to 29 KB |
| Time per issue | 11 to 23 s | 0.2 to 1.0 s |
| Months with an earthquake used | 6 | 15, reached at slot 24 |
| Outcome of the machinery | not supported (2 of 6 won) | supported (13 of 15 won) |
| Gap | shown, and counted as a loss | shown, and counted as a loss |

Neither outcome is a finding about a model. The California fit was made for tests, on one year of
target data, and beating a deliberately broad smoothing proves little.

Two things the rehearsal and tests exposed, both fixed: the current ETAS grids contain exact zeros
(rule 11), and an edited scoring file stopped the verifier instead of being reported.

## What is still weak

- **Nobody has produced the public-log listing that rule 5 needs.** GitHub says attestations from
  public repositories go to a public, immutable log
  (<https://docs.github.com/en/actions/concepts/security/artifact-attestations>). But Rekor v2 has
  no search (<https://github.com/sigstore/rekor-tiles/blob/main/CLIENTS.md>), and the monitoring
  tool starts from the latest checkpoint and matches only certificate subject names
  (<https://github.com/sigstore/rekor-monitor>). A checker must start watching before the first
  window or read the whole log. This has to be tried before launch.
- **A second identity cannot be ruled out.** The most the ledger can claim is that this is the only
  forecast under this identity.
- **The timestamp rests on one authority's honesty.** freeTSA publishes its certificates and their
  hashes (<https://www.freetsa.org/index_en.php>). No request was sent to it.
- **Reproduction failures are found by the operator's own re-run**, unless a checker repeats it
  with `reproduce` in the registered container.
- **The live paths have never run:** fetching ComCat, requesting a real token, and the example job.
- **The ledger does not check that a snapshot is what ComCat served.** It could be compared with
  ComCat's product history later.

## CSEP

Joining CSEP is not a substitute. The feasibility study for this record found one open call, for
Italy, which wants simulators rather than grids; Rupture has no Italian fit. The ledger exports any
sealed grid in pyCSEP's ASCII format (tested by loading one with pyCSEP 0.8.0), so a third party can
rescore it. It does not run under floatCSEP, which **departs from ADR-0061 decision 1** and needs
the owner's agreement.

## What the owner has to agree to

1. To be the named operator for 36 slots, or to name one, and to let gaps stand in public.
2. The narrow meaning of a supported claim stated above.
3. The first cohort: models, controls, regions, and the number of region-months for each claim. A
   California fit for any challenger that is meant to be decided within a term.
4. Refitting on ComCat-only history first, and whether ETAS waits for a mechanical refit.
5. A failed slot counting as a loss, despite its cost in power.
6. A separate public repository, a scheduled job in it, and an outside timestamp authority.
7. Publishing each grid when it is sealed. The inputs, code and parameters are public anyway.
8. Not using floatCSEP as the runner.

ADR-0057 asks for an owner, a costed estimate and a roadmap track. This record supplies only the
second, and the operator's hours remain unmeasured.

## Consequences

- If accepted, each month produces a result that no leak could have manufactured, and a sealed
  ComCat snapshot, which begins the forward vintage archive that ADR-0064 lacks.
- If it stops, it says so. That is a public cost the owner takes on.
- If it is not accepted, nothing needs undoing: no other module imports this package.

## Alternatives considered

- **The full board (ADR-0057).** Rejected for now for its own reason: nobody to run it.
- **Continuous monitoring with a betting statistic.** Rejected. Issuing continues to the end of the
  term whatever it shows, so it buys no decision and costs power on scarce data (L8).
- **Voiding a failed slot instead of losing it.** Rejected. After a large earthquake an operator can
  foresee which way the next month will go, and could skip it.
- **Commit by hash and reveal later.** Rejected. Anybody could compute the forecast from public
  inputs, so it would hide nothing and add a way to lose a slot.
- **Waiting for a deterministic ETAS.** Not needed to build. Whether to wait before launching is
  the owner's decision 4.

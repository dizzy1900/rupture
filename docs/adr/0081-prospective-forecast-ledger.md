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
2. **The rule book is one file,** `src/rupture/prospective/verifier.py`, using only the Python
   standard library (3.9 or later; timestamps also need OpenSSL, not the LibreSSL that macOS
   ships). Its hash goes into the registration. **An outsider runs the copy from the Rupture
   repository at the registered commit, never the copy in the ledger**, which is the operator's
   file and is kept only as a record. A cohort registered with any other rule gets no verdict. The
   rule at this commit has sha256
   `d79ee1c7509ab69d26eef128c9983c620bca7aa0fe2b23fb114504f54e9a4f2d`.
3. **Late input, not early.** The ComCat snapshot is read at most 6.5 hours before the window
   opens. Each entry states when the snapshot was read and when the window opens, as separate
   times, and the registration states how each model treats the hours between.
4. **On time means three things, all before the window opens:** an RFC 3161 timestamp on the entry,
   the entry in a public append-only log, and no undisclosed entry in that log under the same
   identity. The registration must pass the same test 14 days ahead. **The time of publication is
   the inclusion time signed by the log**, `integratedTime` in Rekor v1. Rekor v2 signs none; there
   it is the time at which an independent observer first held a checkpoint covering the entry.
5. **The checker brings the evidence:** the authority's certificate, fetched from the authority;
   a listing of the log; and, for the earthquakes, a ComCat download. The same things supplied by
   the operator would prove nothing. Without the first two every slot reads `unconfirmed` and no
   claim can succeed. Without the third the page says the earthquakes are the operator's word.
6. **Gaps come from the calendar.** A slot with no forecast is `missing` whether or not any job
   ran. A slot that is not on time, was scored without re-running its forecasts, or could not be
   reproduced, counts as a loss for every claim **and costs 2 nats of evidence**, or its own score
   if that is worse. The charge is registered. See "The price of a missed slot".
7. **One look.** Each claim states in advance how many region-months with an earthquake it needs.
   It is judged once, on the first that many. There is no interim decision. A claim that does not
   get that far says why: too few earthquakes, stopped, abandoned for a later cohort, or scoring
   more than 30 days overdue. It never just stays "running".
8. **A claim needs two things, against the reference and against every control:** enough
   region-months won, and enough evidence (both defined below).
9. **One error budget for the life of the ledger.** Cohort *k* may spend 0.05 x 6 / (pi^2 k^2),
   split over its claims, so stopping and restarting never refreshes the budget. Every cohort stays
   in the chain and on the status page. **The budget covers one null only:** the reference is
   exactly right, or wins come no more often than half. It does not cover a wrong reference; see
   "What the error budget does not cover".
10. **Scoring vintage.** ComCat as read at least 90 days after the window closes (ADR-0064). Score,
    gap and closure entries are timestamped and logged like forecasts. A score sealed or published
    more than 30 days after it was due forfeits the slot, so the operator cannot wait for a
    revision that suits. The sealed query must cover the window, the region and every magnitude
    that can become a target. Slots are scored in order, the first score stands, and nothing after
    an unscored slot is looked at.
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
The number of runs is printed beside every decision, and so is the gain per event, pooled over the
counted months with a rough interval. That figure is descriptive and decides nothing.

### What the error budget does not cover

A real reference is never exactly right. When it is wrong, a challenger that is **worse on average**
can still win most months by a little, and lose the rest by a lot. SYNTHETIC, 20,000 trials, unit
sizes from the committed schedules, alpha 0.0304: the reference puts 20 % on a rarer kind of cell,
the challenger 1 %, and the truth is 7.3 %, so the challenger loses 0.021 nats per event.

| Region-months | Events | Supported, no control | Control: reference sharpened, power 1.5 | Power 2 |
|---|---|---|---|---|
| 33 | independent | 0.15 | 0.002 | 0.000 |
| 33 | clustered | **0.30** | 0.085 | 0.000 |
| 53 | independent | 0.20 | 0.018 | 0.000 |
| 53 | clustered | 0.25 | 0.017 | 0.000 |

A sharpened copy of the reference (`{"type": "tempered", "power": 2}`) would have stopped this
case. **We recommend registering one as a control in every claim.** It is not enforced, because its
cost to a genuine improvement cannot be measured here: the committed schedules hold rates at the
events only, not whole grids. It is also no general cure; this is one simulated case.

### The price of a missed slot

If a skipped slot cost only the win, an operator who foresaw a bad month from public information
could skip it and lose little. Hindsight on the committed ensemble months, whose worst scored
-1.73, gives an upper bound on what that is worth (evidence, 3.49 needed):

| Worst months skipped | Charge 0 | Charge 1 | Charge 2 (adopted) |
|---|---|---|---|
| 0 | +7.20 | +7.20 | +7.20 |
| 1 | +8.93 | +7.93 | +6.93 |
| 3 | +11.25 | +8.25 | +5.25 |

At 2 nats skipping never pays on this record. The price is that honest outages hurt more: at 53
region-months, missing 5 % of slots lowers the chance of a supported claim from 0.66 to 0.32, and
missing 10 % lowers it to 0.11 (0.44 and 0.23 at a charge of 1). A charge cannot create a false
claim, because it only ever lowers the evidence. A worse month than any on this record could still
be worth skipping.

## How the review's objections were settled

| Objection | Settled by |
|---|---|
| **L1** A timely token does not show the forecast was public or the only one | Accepted. Rules 4 and 5. The suggestion to copy GitHub's activity record into the ledger was not adopted: a copy in our own files is our word. See "What is still weak" |
| **L2** Counting wins rewards tiny, worthless edges | Accepted, with a different repair. The suggested threshold on the summed log ratio fails when aftershocks cluster (below), so evidence is averaged within each month. Tempered or sharpened copies of the reference, or a second simulation seed, can be registered as controls that a claim must also beat |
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
- **Computing time:** ETAS on the California fixture box took 6 to 15 s of wall time per issue at
  100 simulations in the latest rehearsal, and 11 to 23 s in an earlier one on a busier laptop. At 1,000 simulations on the full history, `RELEASE_STATUS.md`
  estimates 35 to 60 core-hours for 49 windows, or about 0.7 to 1.2 per issue, and the re-run before
  scoring doubles it. That was not measured here.
- **Checking:** the standalone verifier took 1.0 s on the six-slot rehearsal. These sizes and
  times come from `docs/evidence/ledger_sizes.py`.
- **Attention:** not measured, so no figure is given. The duties are noticing a missed slot,
  re-enabling the schedule if GitHub disables it after 60 days without repository activity
  (<https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows>),
  and reacting when ComCat or the timestamp authority changes. One duty is unforgiving: an entry
  that reaches the public log but not the repository voids every verdict of the ledger for good,
  because nobody can tell it from a hidden second version. The example job therefore logs an entry
  only after its push succeeded.

## How long until it can say anything

Cohort 1, one claim (alpha 0.0304, evidence of 3.49 needed). Power is the chance of a supported
claim if the future looks like the log-linear ensemble's committed region-months against ETAS,
drawn independently. That is optimistic, and those months use the merged catalogue rather than
ComCat alone (L6).

| Region-months registered | Wins needed | Win rate for 80 % power (wins only) | Chance of a supported claim, once that many are reached |
|---|---|---|---|
| 20 | 15 | 0.80 | 0.24 |
| 30 | 21 | 0.75 | 0.38 |
| 33 | 23 | 0.75 | 0.39 |
| 53 | 34 | 0.69 | 0.66 |
| 69 | 43 | 0.67 | 0.77 |

The count is registered in advance and may not be reached. Nepal and Türkiye together would give 33
in an average 36-slot term, and 27 to 40 in nine terms out of ten, at their 2022 to 2026 rates.
Registering 33 is therefore reached only 58 % of the time (80 % if busy months cluster as they did
in the record), and the chance of a supported claim is **0.23 to 0.31**. The best count tried was
about 30: 0.31 to 0.38. The two larger counts need all three regions.

A term is 36 slots, 2.96 years, plus 90 days. **A challenger with no California fit therefore has
between a one in four and a two in five chance of a supported claim in three years, with no missed
slot**, and none of the current challengers has one. Two claims lower the 33-month figure from 0.39
to 0.27. An undecided claim is not a null result.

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
| Whole ledger on disk | 0.80 MB | 1.05 MB |
| Added per issue | 57 to 146 KB | 22 to 29 KB |
| Time per issue | 6 to 15 s | 0.2 to 0.3 s |
| Months with an earthquake used | 6 | 15, reached at slot 24 |
| Outcome of the machinery | not supported (2 of 6 won) | supported (13 of 15 won) |
| Gap | shown, a loss, charged 2 nats | shown, a loss, charged 2 nats |

Neither outcome is a finding about a model. The California fit was made for tests, on one year of
target data, and beating a deliberately broad smoothing proves little.

Two things the rehearsal and tests exposed, both fixed: the current ETAS grids contain exact zeros
(rule 11), and an edited scoring file stopped the verifier instead of being reported. A second
review then broke the first version in several ways. The commit that fixed them lists each one.

## What is still weak

- **No slot can be on time until somebody shows that the log can be listed.** Nobody has. The time
  is not the obstacle: Sigstore says its public instance keeps Rekor v1 as the default log
  (<https://blog.sigstore.dev/rekor-evolution/>, June 2026), and v1 signs the time an entry was
  added (<https://raw.githubusercontent.com/sigstore/rekor/main/openapi.yaml>). We read the
  attestations of one public release made on GitHub (`cli/cli` v2.108.0, 16 December 2026), and its
  three log entries were in v1 with that time. We did not check the log's signature on them. The obstacle is completeness.
  v1's search is deprecated, "best effort only" and may be incomplete; the entries we read were
  numbered above 4.4 billion, so nobody will read the whole log; and the monitoring tool starts
  from the latest checkpoint (<https://github.com/sigstore/rekor-monitor>). **An independent observer
  must therefore be watching before the registration is logged.** This has to be tried first.
- **If the log moves to Rekor v2** it will sign no time and offer no search
  (<https://github.com/sigstore/rekor-tiles/blob/main/CLIENTS.md>), and publication time will rest
  on the observer alone. The timestamp inside a Sigstore bundle does not help: it dates the
  signature, which can be made early and logged late. The verifier refuses a listing whose time is 0.
- **The operator chooses the timestamp authority, and a private one yields valid backdated tokens.**
  That is why the checker must fetch the certificate. For freeTSA the page lists sha256
  `2151b61137ffa86bf664691ba67e7da0b19f98c758e3d228d5d8ebf27e044438` for `cacert.pem`
  (<https://www.freetsa.org/index_en.php>, read 2026-12-24). Compare the hash; anyone can choose the
  name in a certificate. After that the time rests on that authority's honesty. No request was
  sent to it.
- **Tokens are checked as of their own time**, because an authority's certificate expires (freeTSA's
  earlier one did in March 2026) and its old tokens would otherwise stop verifying. The price: whoever
  obtained an expired signing key could backdate. Registration refuses a term that outlasts the
  certificate.
- **The scoring catalogue is the operator's word until somebody downloads it again.** The verifier
  compares a checker's own download event by event and judges the claim on both. ComCat goes on
  changing after 90 days, so a difference is a question, not a proof. The verifier cannot tell
  whether the checker's file covers every window; missing coverage looks like events found only in
  the ledger.
- **A cut-off chain cannot be told from one that stopped** without the listing. Both read "scoring
  stopped" once the 30 days are over, and "running" until then.
- **The age of a snapshot is declared by the operator.** The verifier rejects a token older
  than the declared read, but a snapshot read days earlier and declared fresh would pass.
- **Nothing ties the rule to Rupture except the repository's history.** If the operator is also a
  maintainer, a reader should read `verifier.py`, not only compare its hash. No release has been
  tagged with this rule yet.
- **A second identity cannot be ruled out.** The most the ledger can claim is that this is the only
  forecast under this identity.
- **Reproduction failures are found by the operator's own re-run**, unless a checker repeats it
  with `reproduce` in the registered container.
- **The live paths have never run:** fetching ComCat, requesting a real token, and the example job.

## CSEP

Joining CSEP is not a substitute. The feasibility study for this record found one open call, for
Italy, which wants simulators rather than grids; Rupture has no Italian fit. The ledger exports any
sealed grid in pyCSEP's ASCII format (tested by loading one with pyCSEP 0.8.0), so a third party can
rescore it. That format has no place for a notice, so the export writes one in a file beside it. It does not run under floatCSEP, which **departs from ADR-0061 decision 1** and needs
the owner's agreement.

## What the owner has to agree to

1. To be the named operator for 36 slots, or to name one, and to let gaps stand in public.
2. The narrow meaning of a supported claim stated above.
3. The first cohort: models, controls (including whether to add the sharpened reference), regions, and the number of region-months for each claim. A
   California fit for any challenger that is meant to be decided within a term.
4. Refitting on ComCat-only history first, and whether ETAS waits for a mechanical refit.
5. A failed slot counting as a loss and costing 2 nats, despite its cost in power.
6. A separate public repository, a scheduled job in it, and an outside timestamp authority.
7. Publishing each grid when it is sealed. The inputs, code and parameters are public anyway.
8. Not using floatCSEP as the runner.

ADR-0057 asks for an owner, a costed estimate and a roadmap track. This record supplies only the
second, and the operator's hours remain unmeasured. Before any of it, an independent observer has
to exist; without one the ledger can publish forecasts but can never support a claim.

## Consequences

- If accepted, each month produces a result that no leak could have manufactured, and a sealed
  ComCat snapshot, which begins the forward vintage archive that ADR-0064 lacks.
- If it stops, it says so: a missing slot, "scoring stopped" or "abandoned" appears whenever anybody
  runs the verifier. That is a public cost the owner takes on.
- If it is not accepted, nothing needs undoing: no other module imports this package.

## Alternatives considered

- **The full board (ADR-0057).** Rejected for now for its own reason: nobody to run it.
- **Continuous monitoring with a betting statistic.** Rejected. Issuing continues to the end of the
  term whatever it shows, so it buys no decision and costs power on scarce data (L8).
- **Voiding a failed slot instead of losing it.** Rejected. After a large earthquake an operator can
  foresee which way the next month will go, and could skip it. Counting the loss alone was not enough
  either, hence the charge.
- **Commit by hash and reveal later.** Rejected. Anybody could compute the forecast from public
  inputs, so it would hide nothing and add a way to lose a slot.
- **Waiting for a deterministic ETAS.** Not needed to build. Whether to wait before launching is
  the owner's decision 4.

# ADR-0081 — A small ledger of forecasts sealed before the earthquakes

- **Status:** proposed. **Not operating, and nobody has agreed to operate it.** Built and rehearsed
  offline on past data. No job is scheduled, no account exists, nothing was published, and the live
  paths (fetching ComCat, requesting a real token, the example job) have never run.
- **Date:** 2026-12-24 (UTC), shortened and corrected 2026-12-26
- **Amended by:** [ADR-0116](0116-ledger-weaknesses.md) (proposed, 2027-01-01), which closes the first two points
  of "What is still weak", scores space only and changes the hash of the rule. Its items
  amend decision items 2, 3, 7, 8, 11 and 13; notes dated 2027-01-01 stand where a figure or the hash changed
- **Smaller alternative to:** [ADR-0057](0057-prospective-open-benchmark.md) (the public board)
- **Related:** [ADR-0054](0054-latency-aware-observation-sources.md),
  [ADR-0056](0056-preregistration-by-git-ancestry.md),
  [ADR-0059](0059-reference-baseline-set.md),
  [ADR-0061](0061-interoperate-with-csep-do-not-fork.md),
  [ADR-0064](0064-data-vintage-and-the-second-clock.md),
  [ADR-0072](0072-comcat-stored-history-as-a-vintage.md)

## What the owner has to decide

1. **Who operates it** for a whole term (about three years), and lets gaps stand in public. The
   operator's hours are unmeasured. ADR-0057 also asked for a roadmap track, and there is none.
2. **Who watches the public log.** An independent observer must be listing it before the registration
   is logged. Nobody has shown that this can be done, and without it no claim can ever be supported.
3. **Whether to accept the narrow meaning of a supported claim** given below, and the price of a
   missed slot.
4. **The first cohort:** models, controls (including the sharpened reference recommended below),
   regions, and the number of region-months for each claim. No challenger has a California fit, and
   without one a claim is unlikely to be decided within a term.
5. **What must be refitted first.** The ledger uses ComCat alone for input and scoring. The committed
   fits and win rates come from a merged catalogue with other magnitudes and do not carry over. An
   ETAS that refits itself on a registered date is not built, so a frozen one would weaken with age.
6. **A separate public repository** with a scheduled job, an outside timestamp authority, and each
   grid published when it is sealed.
7. **Not using floatCSEP as the runner,** which departs from ADR-0061 decision 1. Any sealed grid can
   still be exported in pyCSEP's ASCII format for a third party to rescore. Joining CSEP is not a
   substitute: the one open call found, for Italy, wants simulators, and Rupture has no Italian fit.

If the answer is no, nothing needs undoing: no other module imports this package.

## Context

A forecast issued before the earthquakes happen cannot leak. It is the strongest evidence Rupture
could produce, and months not recorded cannot be recovered. If the ledger stops, that shows in public
whenever anybody runs the verifier. ADR-0057 designed a public board for this
and went back to `proposed` because nobody owned the running of it. This record proposes something
one person could run: frozen models issue one forecast per region and slot, each is sealed, and each
is scored after its window closes by a rule fixed in advance.

## Decision

If the owner agrees, Rupture runs the ledger in `src/rupture/prospective/` under these rules.

1. **One chain of files.** Each entry (registration, forecast, gap, score, closure) holds the hash of
   the one before it. Payloads are stored compressed and named by hash in the chain. They include
   the parameters of every frozen model, so each forecast can be re-run from the files. The container
   is registered and may not change within a cohort; nothing in the files can enforce that.
2. **The rule book is one file,** `src/rupture/prospective/verifier.py`, using only the Python
   standard library (3.9 or later; timestamps also need OpenSSL, not the LibreSSL that macOS ships).
   **An outsider runs the copy from the Rupture repository at the registered commit, never the copy
   in the ledger**, which is the operator's file. A cohort registered with any other rule gets no
   verdict. The rule at this commit has sha256
   `6da7dd8df214704189ab565eb9ca2c6b466dc04db41434f222b2f39b4dc68835`
   (2027-01-01, with ADR-0116; before that `b69034cc…`).
3. **The terms are constants of that file.** A registration repeats them and cannot change them.

   | Term | Value |
   |---|---|
   | Slot length; slots in a term | 30 days; 36 unless registered otherwise |
   | Registration before the first window | 14 days |
   | Oldest input snapshot when a window opens | 6.5 hours |
   | Score after a window closes, and the grace after that | 90 days, 30 days |
   | Chance of a false claim, shared by every cohort ever | 0.05 |
   | Evidence charged for a lost region-month | 2 nats |
   | Share of each forecast spread evenly over the cells | 0.1 % |

4. **Late input, not early.** Each entry states when its snapshot was read and when its window opens,
   and the registration states how each model treats the hours between.
5. **On time means three things, all before the window opens:** an RFC 3161 timestamp on the entry,
   the entry in a public append-only log, and no undisclosed entry in that log under the same
   identity. The registration must pass the same test, with its notice. The time of publication is
   the one signed by the log (`integratedTime` in Rekor v1), or else the time at which an independent
   observer first held a checkpoint covering the entry.
6. **The checker brings the evidence:** the authority's certificate, a listing of the log, and a
   ComCat download. From the operator they would prove nothing. Without the first two every slot
   reads `unconfirmed` and no claim can succeed. Without the third the page says the earthquakes are
   the operator's word.
7. **Gaps come from the calendar.** A slot with no forecast is `missing` whether or not any job ran.
   A slot that is not on time, was scored without re-running its forecasts, or could not be
   reproduced is a loss for every claim **and is charged evidence**, or its own score if that is
   worse.
8. **One look.** Each claim states in advance how many region-months with an earthquake it needs, and
   is judged once, on the first that many. A claim that does not get that far says why: too few
   earthquakes, stopped, abandoned for a later cohort, or scoring overdue.
9. **A claim needs two things, against the reference and against every control:** enough
   region-months won, and enough evidence.
10. **One error budget for the life of the ledger.** Cohort *k* may spend the total x 6 / (pi^2 k^2),
    split over its claims, so restarting never refreshes it. A claim may not count one earthquake
    twice: its regions must not overlap.
11. **Scoring vintage.** Scores, gaps and closures are timestamped and logged like forecasts. A score
    that is late, or was sealed before its catalogue was read, forfeits the slot. **This narrows the
    choice of a ComCat revision and does not remove it:** within the 30 days of grace the operator may
    pick the day, and could read the catalogue every day first. The sealed query must cover the window,
    every cell of the region to its outer edge, and every magnitude that can become a target, for every
    registered region, and may not list an event twice. Slots are scored in order, the first score
    stands, and nothing after an unscored slot is looked at.
12. **Any model that returns a `ForecastGrid` can enter.** The even share exists because the simulated
    ETAS grids are exactly zero in some cells, where one earthquake would make the score infinite.
    Nothing here depends on the calculated ETAS counts of ADR-0077.
    The grid must be the one the registered region defines: every cell whose centre is in the polygon,
    once and nothing else, and magnitude bins of one width up to the region's maximum. A cell counts
    whole, even where it reaches past the polygon. The polygon must outline one piece of ground once,
    within longitude -180 to 180 and latitude -90 to 90. Where cells name ground twice, or ground whose
    earthquakes nobody asks for, a copy of the reference that leaves them out can win. Two reviews found
    five senseless grids. The verifier gives no verdict on any of the five, and registration refuses what the
    verifier would void. That is not proof that no other way exists.
13. **A voided ledger counts as failed, not as untested.** Any fault in the files voids every claim, and
    the operator can cause one at will: a single bad entry, appended after a claim is lost, is enough. The
    rule cannot prevent that. So the page says to read it as a failure, prints no neutral progress lines,
    and names the first entry at fault. `--before N` shows how the ledger stood before entry N.
14. **Every entry, grid and status page says it is research and not an alert.** The verifier treats a
    missing notice as damage.

### The score

*(2027-01-01: since ADR-0116 a and b are summed over all magnitudes of a cell, so only place counts.)*

For models A and B on one grid, take the average over the target events of a region-month of ln(a/b),
where a and b are the two forecasts divided by their own totals. A wins the month if this is above
zero. The *evidence* is the sum of these averages over the months.

Two regions that share a slot are two region-months, taken in alphabetical order. "Whatever happened
earlier" below therefore includes the result of the other region in the same slot. If good months for A
come in both regions together, the condition can fail even though each region alone meets it.

- **Wins.** If A wins a month with probability at most one half, whatever happened earlier, the exact
  binomial tail bounds the chance of a false claim.
- **Evidence.** If B's allocation is right for each event, given their number and what happened
  earlier, the expected average of a/b is 1. The exponential of an average log is never larger than the
  average, so evidence above ln(1/alpha) has probability at most alpha. Events of one month need not be
  independent. This is why the evidence is averaged within a month: in SYNTHETIC trials with a rival
  worse by construction, the win count with a threshold on the *summed* log ratio passed it up to 49 %
  of the time when aftershocks clustered, and with the average up to 0.4 %.

**What a supported claim means:** A placed probability better than B in more than half of the
region-months with an earthquake, and by a margin that chance would rarely give. **It says nothing
about the total number of events, and it is not an average information gain.** The page also prints
the gain per event with a rough interval; that figure is descriptive and decides nothing.

### What the error budget does not cover

It covers one null only: the reference is exactly right, or wins come no more often than half.

- **Runs.** If wins come in runs, a model that wins half the time over many years can still pass.
  With each result repeating the last with probability 0.7, the win count alone passed in 7.5 % of
  SYNTHETIC trials against a nominal 2.5 %. The number of runs is printed beside every decision.
- **A wrong reference.** A real reference is never exactly right. A challenger that is **worse on
  average** can then win most months by a little and lose the rest by a lot. SYNTHETIC, 20,000
  trials, cohort 1: the reference puts 20 % on a rarer kind of cell, the challenger 1 %, and the
  truth is 7.3 %, so the challenger loses 0.021 nats per event.

| Region-months | Events | Supported, no control | Control: reference sharpened, power 1.5 | Power 2 |
|---|---|---|---|---|
| 33 | independent | 0.15 | 0.002 | 0.000 |
| 33 | clustered | **0.30** | 0.085 | 0.000 |
| 53 | independent | 0.20 | 0.018 | 0.000 |
| 53 | clustered | 0.25 | 0.017 | 0.000 |

A sharpened copy of the reference (`{"type": "tempered", "power": 2}`) would have stopped this case.
**We recommend registering one as a control in every claim.** It is not enforced, because its cost to
a genuine improvement cannot be measured here: the committed schedules hold rates at the events only.
It is no general cure; this is one simulated case.

### The price of a missed slot

If a skipped slot cost only the win, an operator who foresaw a bad month could skip it and lose
little. Hindsight on the log-linear ensemble's committed months gives an upper bound on what that is
worth (evidence):

| Worst months skipped | Charge 0 | Charge 1 | Charge 2 (adopted) |
|---|---|---|---|
| 0 | +7.20 | +7.20 | +7.20 |
| 1 | +8.93 | +7.93 | +6.93 |
| 3 | +11.25 | +8.25 | +5.25 |

At the adopted charge skipping never pays on this record. A worse month than any on it, which scored
-1.73, could still be worth skipping. Honest outages hurt more in return: at 53 region-months, missing
5 % of slots halves the chance of a supported claim (next table) to 0.32, and missing 10 % leaves 0.11.
A charge cannot create a false claim, because it only ever lowers the evidence.

## How long until it can say anything

Cohort 1, one claim: alpha is 0.0304 and the evidence needed 3.49. The chance of a supported claim
assumes that the future looks like the ensemble's committed months against ETAS, drawn independently,
with no missed slot. That is optimistic, and those months are not ComCat alone. *(2027-01-01: this section and its
disclosure used the score with magnitude bins. They were not worked out again for the space-only score.)*

| Region-months registered | Wins needed | Win rate for 80 % power (wins only) | Supported, once that many are reached |
|---|---|---|---|
| 20 | 15 | 0.80 | 0.24 |
| 30 | 21 | 0.75 | 0.38 |
| 33 | 23 | 0.75 | 0.39 |
| 53 | 34 | 0.69 | 0.66 |
| 69 | 43 | 0.67 | 0.77 |

The count may not be reached. Nepal and Türkiye together give about 33 in an average term and 27 to 40
in nine terms out of ten, at their 2022 to 2026 rates; 33 is reached 58 % of the time, or 80 % if busy
months cluster as they did. **Counting that, a challenger without a California fit has a 23 to 38 %
chance of a supported claim in a term** if it registers 20 to 33 region-months; about 30 was the best
tried. Registering 36 gives 12 to 26 %, because the count is then often not reached. The two larger
counts need all three regions. Two claims lower the 33-month figure to 0.27. An undecided claim is not
a null result.

**Disclosure.** Applied afterwards to the committed pseudo-prospective months, this rule would pass the
ensemble against ETAS (34 of 51 won, 33 needed) and fail the gridded model (22 of 51; evidence -20.6).
That is not a finding. The rule was settled with those numbers in view, no control was applied, and the
published position that no challenger is promoted stands.

## Rehearsal

Both runs are offline replays on committed real catalogues, labelled `dry-run` in every entry. The
files were downloaded in 2026, so their values were revised long after the windows. Slot 3 was skipped
on purpose, and shows as a loss. `python -m rupture.prospective evidence` writes the whole of
`docs/evidence/ledger_dry_run.json`, with the commit and the hash of the rule that made it.

| | California box, 6 slots from 2019-07-01 | Türkiye, 36 slots from 2020-03-01 |
|---|---|---|
| Models | ETAS (test fit, 100 simulations) against smoothed | narrow against broad smoothing |
| Whole ledger on disk | 0.83 MB | 1.08 MB |
| Added per issue | 57 to 146 KB | 22 to 29 KB |
| Wall time per issue, on a busy laptop | 9 to 19 s | 0.1 to 0.4 s |
| Months with an earthquake used | 6 | 15, reached at slot 24 |
| Outcome of the machinery | not supported (2 of 6 won) | supported (13 of 15 won) |

*(2027-01-01: run again with the rule of ADR-0116. Same outcomes, 2 of 6 and 13 of 15 won. The California evidence
against the reference went from -6.79 to -7.12 nats, and Türkiye's stayed at 16.01. The ledgers take 0.86 and 1.10 MB,
because the stored rule is longer. The table above keeps the earlier figures.)*

**Neither outcome is a finding about a model.** The California fit was made for tests, on one year of
target data, and beating a deliberately broad smoothing proves little.

## What it would cost

- **Money: USD 0 a month** as designed. GitHub's standard runners are free for public repositories
  (<https://docs.github.com/en/actions/reference/runners/github-hosted-runners>), freeTSA's page names
  no charge, and USGS data are free. That GitHub's terms allow this use is our reading, not a ruling.
- **Storage:** one compressed grid measured 37 KB for California, 14 KB for Nepal and 10 KB for
  Türkiye, for models with one magnitude distribution everywhere. With inputs, the estimate is under
  20 MB for a term of two models in three regions (`docs/evidence/ledger_sizes.py`).
- **Computing:** ETAS at 1,000 simulations on the full history was not timed here. `RELEASE_STATUS.md`
  estimates 35 to 60 core-hours for 49 windows, and the re-run before scoring doubles that.
- **Attention:** noticing a missed slot, re-enabling the schedule if GitHub disables it after 60 days
  without activity
  (<https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows>),
  and reacting when ComCat or the authority changes. One duty is unforgiving: an entry that reaches the
  public log but not the repository voids every verdict of the ledger for good, because nobody can tell
  it from a hidden second version.

## What is still weak

The first two must be settled before any launch. *(2027-01-01: ADR-0116 settles them as far as its attacks went, and
offers a choice on quitting. The text below is as it was written.)*

- **A shortened reading can hide a second version of a forecast.** The verifier counts every file in
  `chain/` as disclosed, valid or not. An operator who logged two versions and hid one can drop the hidden
  one in as a stray last file. The whole ledger is still void, but `--before N` then prints an ordinary
  verdict without naming the second version. So read a `--before` page only next to the full one. The fix is
  to count only entries that follow validly in the chain.
- **A claim can be won on magnitude rounding alone,** and owe nothing to where earthquakes happen. The
  score covers magnitude bins, and any bin width may be registered. A copy of the reference, identical in
  space, that knew only how catalogue magnitudes are rounded and converted passed the test: just, at the
  usual 0.1 bins, and by a wide margin at 0.02 and 0.01. That was a reviewer's single exploratory look at
  real Türkiye events of 2013 to 2023. It was not registered and its script is not committed, so it shows
  that the weakness exists and not its size. Either score space only, or fix the bin width and require a
  control with the same magnitude distribution.
- **The log may not be listable.** Sigstore keeps Rekor v1 as the default
  (<https://blog.sigstore.dev/rekor-evolution/>, June 2026), and v1 signs the time an entry was added
  (<https://raw.githubusercontent.com/sigstore/rekor/main/openapi.yaml>). The three log entries of one
  public release (`cli/cli` v2.108.0) carried that time; we did not check the log's signature on them.
  Completeness is the obstacle: v1's search is deprecated and "best effort only", the log is far too
  long to read, and the monitoring tool starts from the latest checkpoint
  (<https://github.com/sigstore/rekor-monitor>).
- **Rekor v2 signs no time and offers no search**
  (<https://github.com/sigstore/rekor-tiles/blob/main/CLIENTS.md>), so publication time would rest on
  the observer alone. The timestamp inside a Sigstore bundle does not help: it dates the signature,
  which can be made early and logged late. The verifier refuses a listing whose time is 0.
- **The operator chooses the timestamp authority, and a private one yields valid backdated tokens.**
  So the checker must fetch the certificate and compare its hash. For freeTSA the page lists sha256
  `2151b61137ffa86bf664691ba67e7da0b19f98c758e3d228d5d8ebf27e044438` for `cacert.pem`
  (<https://www.freetsa.org/index_en.php>, read 2026-12-24). After that the time rests on that
  authority's honesty.
- **Tokens are checked as of their own time,** so that they outlive the authority's certificate.
  Whoever obtained an expired signing key could therefore backdate. Registration refuses a term that
  outlasts the certificate.
- **The scoring catalogue is the operator's word until somebody downloads it again.** The verifier
  compares a checker's own download event by event and judges the claim on both. ComCat goes on
  changing, so a difference is a question, not a proof. The verifier cannot tell whether the checker's
  file covers every window; missing coverage looks like events found only in the ledger. Reading
  ComCat's stored history as of the due date (ADR-0072) is not built into the ledger.
- **The operator can always avoid a printed defeat:** by voiding the ledger (rule 13), or more cheaply by
  stopping before the look, which reads `undecided: the operator stopped the cohort`. Quitting costs the
  cohort's share of the error budget and nothing else. Whether it should count as a loss is open.
- **A cut-off chain cannot be told from one that stopped** without the listing.
- **The age of a snapshot is declared by the operator.** The verifier rejects a token older than the
  declared read, but a snapshot read days earlier and declared fresh would pass.
- **Nothing ties the rule to Rupture except the repository's history.** If the operator is also a
  maintainer, a reader should read `verifier.py`, not only compare its hash. No release has been tagged
  with this rule yet.
- **A second identity cannot be ruled out.** The most the ledger can claim is that this is the only
  forecast under this identity.
- **Reproduction failures are found by the operator's own re-run**, unless a checker repeats it with
  `reproduce` in the registered container. The same holds for which model made a grid: if the operator
  seals one model's grid under another's name, only a re-run shows it.
- **One writer is assumed.** A lock stops two processes on one machine, not two copies of the ledger.

## Alternatives considered

- **The full board (ADR-0057).** Rejected for now for its own reason: nobody to run it.
- **Continuous monitoring with a betting statistic.** Rejected. Issuing continues to the end of the
  term whatever it shows, so it buys no decision and costs power on scarce data.
- **Voiding a failed slot instead of losing it.** Rejected. After a large earthquake an operator can
  foresee which way the next month will go, and could skip it.
- **Commit by hash and reveal later.** Rejected. Anybody could compute the forecast from public inputs,
  so it would hide nothing and add a way to lose a slot.

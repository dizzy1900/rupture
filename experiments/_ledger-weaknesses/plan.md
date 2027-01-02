# Plan: closing two faults in the forecast ledger's rule

Written 2027-01-01, before any fix, and rewritten the same day after two agents attacked the first draft ([plan-review.md](plan-review.md)).
**SYNTHETIC throughout**, apart from the number of target events in each of 51 committed region-months, which are counts already
published. No earthquake row is read. The ledger is off ([ADR-0081](../../docs/adr/0081-prospective-forecast-ledger.md)), no ledger was
ever registered, and nothing here switches it on.

The attacks are committed as tests that succeed against the rule as it stands (`tests/unit/prospective/test_weaknesses.py`, commits
`b9147a4` and the one after it). The third of them, the same trick in space, was found while writing this plan.

**Not blind.** The two reviewers calculated some figures of § 2 themselves. They are in the review page, and this text was written with
them in view. My own programs have not been run on § 2.

## 1. Hiding a second version behind a shortened page

**The fault.** An operator logs two versions of a forecast, chains one, and drops the other into `chain/` as a stray file. The whole
ledger is void, but `--before N`, which the page itself suggests, counts the stray file as disclosed and prints an ordinary verdict.

1. **Disclosed** means: an entry of the unbroken run from entry 1, where entry i is the file named i, holds the hash of entry i-1, and
   has no fault of form. A version made earlier for the same place cannot be fitted in later. Any other file in `chain/` is not
   disclosed, wherever it sorts. An exact copy of a disclosed entry is harmless and is only mentioned.
2. Entries after N that follow stay disclosed in a shortened reading. Otherwise every honest ledger would fail it.
3. A logged entry that is not disclosed voids **every** reading, and the page names its file if there is one. The check also runs when
   the chain is broken, where today it is skipped.
4. **A shortened page must say:** what the whole ledger reads, with each claim's verdict there; which valid entries it leaves out, by
   kind; each file that does not follow, by name; and each entry left out that gives a second forecast for a slot it shows. Such a
   slot is "not unique" in the shortened page too. Where a missing score is among the entries left out, the page says so, and does not
   say that scoring stopped.
5. **A void must not erase a loss.** A claim that had been lost before the fault says so on the void page. A claim that had been won
   says nothing of the kind, because that would bring the fault back.
6. An entry may hold only the fields of its kind, and forecasts only of registered models and regions. Otherwise a second version can
   lie in a "gap" entry that no page mentions. A hash hidden in free text cannot be stopped.

**Passes if** the attack gets no verdict in any reading, every earlier attack test passes unchanged, and an honest ledger has the same
problems, slots and decided verdicts as before at every N. A test may change only if its expectation was the fault.

## 2. Winning on rounding alone

**The fault.** The score covers magnitude bins, and any width may be registered. A copy of the reference, the same in space, that knows
only how magnitudes are rounded and converted can win.

- **S, space only.** The score uses each cell's total over the magnitude bins. The bin width then decides nothing.
- **M, fixed width and a required control.** Bins of 0.1. For the reference **and every registered control** the verifier builds "that
  rival in space, with the challenger's magnitudes in each cell", and the challenger must beat each of them too.

**The choice is made by argument, before any number: S.** Against M's added controls the magnitude parts cancel, so they are S's
scores. M therefore asks for all that S asks, and for the joint score as well. It can only refuse more forecasters, and every claim it
adds to the refused ones had passed on space. Neither rewards skill in magnitude. So no number can favour M, and the
calculations below measure the size of the fault and the price, and try to break S.

**What would still change it.** *Neither* is chosen if S fails K1 or K4, or if today's rule would support a forecaster who is better in
magnitude only (b = 0.8, where the reference has 1.0) at least half the time within 108 region-months. The reviewers' figures say that
it will not.

### What S needs beside it

Found by the reviewers or while planning. Each is the same kind of win without skill, by a term that may be registered freely.

| Term | The trick | The rule |
|---|---|---|
| Cell size | Places rounded to 0.1 degrees leave smaller cells empty | 0.1 degrees, fixed |
| Magnitude floor | Under `strict`, mb and Ms below Mw 4.08 have no conversion, so the floor differs by scale and by place | Under `strict` at least 4.08. Under the other policy the page says it |
| Region-months in a claim | With thousands, any tiny difference wins | At most 108, three regions for a term |
| Even share | The verifier never checked it, so a reference may hold empty cells | Every cell holds its share, or the grid is refused |
| A win by rounding of the sealed digits | An exact copy "wins" half its months, without evidence | A month is won above 0.00001 nats |

### Worlds

- *Months.* The number of events is drawn from the 51 committed counts. Months are independent. In a month events are independent, or
  for forecasts in space all in one place ("clustered").
- *Magnitudes.* True Mw follows Gutenberg-Richter with b = 1 from well below the floor of 4.6. Reported as: mb to 0.1, converted by the
  verifier's own rule; Mw to 0.1; Mw to 0.01; half the first and half the second. These mixes are invented.
- *The copy* has the reference's places and the exact shares of the reported bins, mixed with 1 % of the reference's so that none
  is zero. Widths 0.01, 0.02, 0.05, 0.1, 0.2, 0.5.
- *Better in space.* The log ratio at an event is normal with mean g and variance 2g, as it must be when the challenger is right and
  the ratio is log-normal; also with variance 6g, for one that is better but not right. g = 0.05, 0.1, 0.2, 0.3, 0.5.
- *With a wrong b.* The same, with b = 0.9 or 1.1 where the truth and the reference have 1.0.
- *Better in magnitude only.* The truth and the challenger have b = 0.8, the reference 1.0; bins of 0.1, no rounding.
- *Two halves.* Two halves of a region with equal seismicity, and an effective threshold lower in one by 0.05, 0.0925, 0.1, 0.15, 0.2, 0.3
  or 1.0. The copy knows it and nothing else. 0.0925 is the most that conversion and rounding of mb can open.
- *Region-months:* 20, 33, 53, 69, 108. Cohort 1, one claim: alpha 0.0304.

### How

The chance of a supported claim is calculated wherever one score decides. Whether a month is won is taken from its exact score; only the
evidence is rounded, once down and once up, and mass cut off goes to the worse side of each bound. Simulated, because two scores decide
together: M with a wrong b. As a check, named cases are simulated as well, with the score of each bin taken from the verifier's own
functions: the copy with mb at widths 0.1 and 0.02, better in space at g = 0.2, both halves at 0.3, at 33 and 69 months, 20,000 trials each.

| Mark | Passes if |
|---|---|
| K0 | Every bracket is narrower than 0.01, and each checked count lies in the 99.99 % binomial interval of its bracket |
| K1 | On grids sealed and read back, a copy the same in space wins no month under S, with one magnitude law or with two by place. The attack tests read "not supported" or are refused |
| K2 | With equal magnitudes S costs a forecaster better in space nothing: an identity, checked on sealed grids to 0.00001 nats a month |
| K3 | Places rounded to 0.1, 0.05, 0.02, 0.01 degrees or one minute reach every cell of 0.1 degrees equally often |
| K4 | The copy that knows a threshold 0.0925 lower in one half is supported with probability at most alpha at every number of months. The upper bound counts |

K0 failing means no verdict on the numbers until the cause is written down. Reported, not judged: wider gaps, for which
the largest tolerable gap is given for each number of months; places rounded to 2.5 minutes, 0.2, 0.25 and 0.5 degrees, which a cell of
0.1 does **not** stop; the cost of a wrong b; the smallest number of months for 80 %.

**Left open whatever comes out:** S closes the magnitude channel only. A wrong reference (ADR-0081's own case), a weak one, and a
catalogue that reports differently from place to place are still there, with S as with M.

**Seeds, sizes, stopping.** Development seeds 11 to 19. Judging seeds 20270102 and 20270103, used once, after the code is committed.
One process, at most one processor hour in all. What is unfinished then is called not done, and has no K0 result.

## 3. Quitting before the look

Today a stop reads "undecided". There are three ways to stop: a closure, a new cohort, or silence until scoring is overdue, which
includes taking away the proof of time of a score.

| Option | For a reader | For an honest operator who has to stop |
|---|---|---|
| A. As today: "undecided" | A likely loss can be hidden at no cost but the error budget | Nothing |
| B. Each stop reads "not supported: stopped" until the registered number of months is scored | Quitting reads like losing | A public "not supported" without having lost. Scoring may go on after the last forecast; the empty slots are losses |
| C. Void the ledger | As B, but harsher | Every claim, finished ones too |
| D. Judge at the stop on the months so far | Invites stopping while ahead | Spends the one look early |

**B keeps the error bound.** A stop replaces later months by losses charged 2 nats. Wins can only be fewer, and the exponential of the
evidence is multiplied by less than 1. "Too few region-months" stays "undecided" under B: whether a month has an earthquake does not
depend on the operator.

**Recommended: B, as a constant of the rule for everybody,** because an operator who means to quit will not choose it. The owner decides. It
is built as a term that a registration may state, with A as the default, and the page prints what was registered and what it means. Reported with
it: how often a good forecaster that stops after a given month has already secured its claim.

## 4. Afterwards

An agent that has seen neither this plan nor the reasoning attacks the finished verifier on rehearsal ledgers. What it finds is fixed
or written down. The page will say what was tried, and not that the ledger is safe.

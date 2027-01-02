# Two faults of the forecast ledger, and what was done about them

**The ledger is still OFF, and this does not switch it on.** Everything here was tried on SYNTHETIC ledgers, or on the
small real catalogues that the repository's own rehearsals and tests already used. No other real earthquake row was read, no figure on this page rests on one except the published counts
of § 7, and nothing was registered, fetched, stamped or logged.

## For the owner, in one page

The ledger ([ADR-0081](adr/0081-prospective-forecast-ledger.md)) is meant to seal forecasts in public before the
earthquakes, and to let a stranger check with one program whether a claim came true. Two faults had to be settled
before anybody could launch it.

| Fault | Settled? | How |
|---|---|---|
| **1. A second version could be hidden.** An operator seals two forecasts for a month and keeps quiet about one. A shortened page (`--before N`) then showed an ordinary success | **Closed against everything that was tried** | Only files that follow properly in the chain count as disclosed. A shortened page also says what it leaves out and how the whole ledger reads |
| **2. A claim could be won by knowing how magnitudes are rounded.** A copy of the old forecast, with nothing new to say about where earthquakes happen, could "beat" it | **Closed for magnitudes.** Cousins of the trick, by place, are **not** all closed (§ 5) | A claim is now decided on **where** earthquakes happen and on nothing else |

**How bad was the second fault?** With magnitudes given to one decimal and very fine steps, the copy won practically always. With the usual steps of 0.1
it won 3.6 % of the time over 33 region-months and 7.6 % over 108 in the worst of four invented ways of reporting (all converted from body-wave magnitude, mb), where at most 3.0 % is allowed. In the other three it stayed under 0.1 % over 33.

**What does the repair cost an honest forecaster?** Nothing, if the skill is in saying where. But **the ledger can no longer test any claim
about how large earthquakes will be.** Under the old rule a forecaster who was better only at that won at most 0.4 % of the time in one
case, but up to 92 % in the most favourable of three. One who is better at both keeps only the credit for place; that case was not calculated.

**What the owner has to decide**

1. **What quitting means.** An operator who sees a loss coming can stop and get "undecided". The program can now print "not
   supported: stopped" instead, if the registration says so. *Our advice: make that the rule for everybody,* since an operator who
   means to quit would not choose it. Until you decide, the old reading is the default, and the page says what it can hide.
   The prices: an honest operator who falls ill is also printed as "not supported: stopped". Scoring on rescues a good claim only if the stop
   came within about the last three region-months (§ 4). And a repair of the rule during a term means a new registration, so under this reading it costs every running claim, or has to wait for the end of the term.
2. **Whether to accept [ADR-0116](adr/0116-ledger-weaknesses.md)**, which records the changed rule.
3. **Nothing about a launch.** The open questions of ADR-0081 (who runs it, who watches the public log) are as they were.

**We do not say that the ledger is safe.** Agents who did not write the repair attacked it and found further ways
to cheat, most of which were closed in turn. That is a reason to expect more of them. § 5 lists what is still weak.

## 1. The hidden second version

The program used to count every file in the ledger's `chain/` folder as disclosed. An operator could drop the hidden version
in as a stray file. The full page then said "failed" and pointed the reader to a shortened page, which said "supported".

Now an entry is disclosed only if it stands in the unbroken run from entry 1, each holding the fingerprint of the one before it.
A version made earlier for the same place cannot be put in later without changing every entry after it, which the listing of the public log would show.

- An entry that the checker's listing holds and the chain does not voids **every** reading, shortened ones too.
- A shortened page names the entries it leaves out, the files that do not belong, and the verdicts of the whole ledger. A
  month for which a left-out entry holds a second forecast is lost there as well.
- A void page names the claims that had already been lost before the fault. Of all others it always says the same: that this cannot be told. It never says that one had been won.
- Entries have a closed list of fields, so a second forecast cannot lie inside a "gap" entry.

**It still takes the checker's own complete listing of the public log.** Without it, no page can show that there is no second version.

## 2. The win by rounding

A catalogue writes magnitudes to one decimal, and some are converted from another scale. So certain values never occur. A copy that
knows which ones puts nothing there, and gains a little at every earthquake.

Chance that such a copy was "supported" under the old rule, 33 region-months, by width of the magnitude steps and by how magnitudes are reported:

| Width | mb to 0.1, converted | Half mb, half Mw to 0.1 | Mw to 0.1 | Mw to 0.01 |
|---|---|---|---|---|
| 0.01 | over 99.9 % | over 99.9 % | over 99.9 % | under 0.01 % |
| 0.02 | over 99.9 % | over 99.9 % | over 99.9 % | under 0.01 % |
| 0.05 | over 99.9 % | 49 % | over 99.9 % | under 0.01 % |
| 0.1 | 3.6 % | 0.035 % | under 0.01 % | under 0.01 % |
| 0.2 | 0.15 % | under 0.01 % | under 0.01 % | under 0.01 % |
| 0.5 | under 0.01 % | under 0.01 % | under 0.01 % | under 0.01 % |

The mixes are invented, so this gives the size of the fault in cases like these and not in a real catalogue. With mb and steps of 0.1 it rises to
7.6 % at 108 region-months, and with steps of 0.2 to 25 %. The error budget is 3.0 %. Which side of a step a converted value falls on depends on how ties are
rounded; the [independent recalculation](../experiments/_ledger-weaknesses/recalculation.md) found 5.2 % in place of 3.6 % with the other convention.

**Two repairs were compared**, and the choice was made by argument, in the plan, before any number.

- **S, space only** (chosen). The score adds up each cell over all magnitudes. Nothing said about magnitudes changes it.
- **M, steps of 0.1 and required controls** that carry the challenger's own magnitudes. M asks for everything that S asks and for more, so it can only refuse more forecasters. It rewards skill in magnitude no more than S does.

A forecaster who is better in space, by a gain *g* in nats an earthquake, but whose law of magnitudes is slightly wrong
(b = 0.9 or 1.1 where 1.0 is true), is supported (simulated, 20,000 trials in the friendly case of § 3; the sampling error is up to 0.7 points, so small differences mean nothing):

| *g* | b | 33 months: old rule | S | M | 69 months: old rule | S | M |
|---|---|---|---|---|---|---|---|
| 0.1 | 0.9 | 20 % | 23 % | 16 % | 51 % | 57 % | 46 % |
| 0.1 | 1.1 | 20 % | 23 % | 17 % | 52 % | 57 % | 47 % |
| 0.2 | 0.9 | 42 % | 45 % | 38 % | 81 % | 83 % | 78 % |
| 0.2 | 1.1 | 44 % | 46 % | 38 % | 81 % | 83 % | 78 % |
| 0.3 | 0.9 | 59 % | 61 % | 55 % | 93 % | 94 % | 92 % |
| 0.3 | 1.1 | 59 % | 60 % | 55 % | 93 % | 94 % | 92 % |

**Skill in magnitude only,** which no longer counts. The reference has b = 1.0; the truth and the forecaster have another b. Supported under the old rule with steps of 0.1, and now never:

| True b | 20 | 33 | 53 | 69 | 108 |
|---|---|---|---|---|---|
| 0.8 | 0.079 % | 0.18 % | 0.34 % | 0.29 % | 0.12 % |
| 1.2 | under 0.01 % | under 0.01 % | 0.18 % | 1.4 % | 11 % |
| 1.5 | 3.6 % | 25 % | 58 % | 74 % | 92 % |

Only the first was in the plan. The others were calculated after the judging run, because a reviewer asked. M would not reward this skill either.

**Terms that had to be fixed beside it.** Each would have been the same trick by another door.

| Term | Why |
|---|---|
| Cells of 0.1 degrees | Places are rounded too. With smaller cells some are never hit, and a copy that knows which wins |
| Lowest magnitude of at least 4.08 where only converted magnitudes count | Below it mb and Ms have no conversion, so the threshold differs from place to place. Under the other policy the page warns |
| At most 108 region-months in a claim | With thousands, any tiny difference wins |
| Every cell holds its even share | The program had never checked it, so a reference could be given empty cells |
| A month is won only above 0.00001 nats | Less than that is the rounding of the sealed digits |

## 3. What an honest forecaster can expect

Chance of a supported claim, in a friendly case (the forecaster is exactly right) and a hard one (better, but far from right, and the
month's earthquakes come in one cluster). S does not change these figures: with equal magnitudes it gives the old score.

| Gain *g* | Friendly: 33 | 69 | 108 | Hard: 33 | 69 | 108 |
|---|---|---|---|---|---|---|
| 0.05 | 7.3 % | 30 % | 45 % | 4.3 % | 9.1 % | 10 % |
| 0.1 | 23 % | 57 % | 74 % | 6.4 % | 14 % | 17 % |
| 0.2 | 45 % | 84 % | 95 % | 10 % | 23 % | 30 % |
| 0.3 | 61 % | 94 % | 99 % | 14 % | 32 % | 43 % |
| 0.5 | 81 % | 99 % | over 99.9 % | 21 % | 49 % | 64 % |

These hold once that many region-months with an earthquake are reached, with no month missed. ADR-0081 has the chance of reaching them, worked out with the old score and not again: a guide only.

## 4. Quitting before the look

| Option | A reader sees | An honest operator who must stop |
|---|---|---|
| A. As until now, and still the default: "undecided" | A likely loss can hide | Pays nothing |
| **B. "Not supported: stopped …" (advised)** | Quitting reads like losing | Is printed as not supported without having lost. Scoring may go on without new forecasts, and the empty months count as losses |
| C. Void the whole ledger | As B, but harsher | Loses finished claims too |
| D. Judge the months so far | Invites stopping while ahead | Spends the one look early |

B adds no false success: a stop can only lower the score. Too few earthquakes stays "undecided", since no operator decides that.
A and B are built, as `stop_before_look` in the registration. B applies to closing, to replacing the cohort, and to falling silent: whenever the last two months or more have no forecast sealed in time, or the scoring stops. Nobody can
tell an honest outage of two months at the end from a departure. One missed month at the end is a loss like any other.

How often would a good forecaster that stops early be safe already, because its claim could be scored to the end and still be supported? Of the claims that would have been supported over 33 region-months (simulated, 20,000 trials, friendly case):

| *g* | Stops after 26 | 28 | 30 | 32 |
|---|---|---|---|---|
| 0.2 | 0 % | 1 % | 17 % | 73 % |
| 0.3 | 0 % | 7 % | 40 % | 83 % |
| 0.5 | 6 % | 29 % | 62 % | 90 % |

So stopping more than about three region-months early mostly costs the claim. With three regions that can be a single calendar month.

## 5. What is still weak

- **Thresholds that differ by place.** If a catalogue is complete from a lower magnitude in one half of a region than in the other, more
  earthquakes count there. A copy that knows only that can win **in space**, and space-only scoring does not stop it. Worst chance that it is supported, by gap between two equal halves:

  | Gap in magnitude | 20 | 33 | 53 | 69 | 108 |
  |---|---|---|---|---|---|
  | 0.0925 | under 0.01 % | under 0.01 % | under 0.01 % | 0.017 % | 0.35 % |
  | 0.15 | under 0.01 % | 0.027 % | 1.7 % | 4.0 % | 15 % |
  | 0.2 | 0.077 % | 2.7 % | 7.7 % | 15 % | 40 % |
  | 0.3 | 6.0 % | 18 % | 39 % | 55 % | 78 % |
  | 1.0 | 94 % | 99 % | over 99.9 % | over 99.9 % | over 99.9 % |
  | Largest gap within the error budget | 0.27 | 0.2 | 0.16 | 0.14 | 0.11 |

  0.0925 is the most that converting and rounding mb can open. Larger gaps come from real differences between networks. A
  floor well above completeness everywhere would prevent it, and the verifier cannot check that.
- **Any other rule of the catalogue that works differently from place to place.** Earthquakes deeper than the region's limit do not count, nor do those on
  a magnitude scale without a conversion. A copy that knew only that one half of a region reports deeper events, or another scale, was "supported" in 20 of 20 months in our SYNTHETIC test. No floor prevents
  that. How often real networks differ like this was not measured. Before a registration, somebody should count by place what these two rules leave out.
- **Claims about magnitudes cannot be tested at all** (§ 2).
- **Places rounded more coarsely than the cells, or not evenly into them.** Number of reported places in a cell of 0.1 degrees, fewest and most:

  | Places rounded to | Fewest | Most |
  |---|---|---|
  | 0.1 | 1 | 1 |
  | 0.05 | 4 | 4 |
  | 0.02 | 25 | 25 |
  | 0.01 | 100 | 100 |
  | 1 minute | 36 | 36 |
  | 2.5 minutes | 4 | 9 |
  | 0.2 | 0 | 1 |
  | 0.25 | 0 | 1 |
  | 0.5 | 0 | 1 |

  Where the two figures differ, knowing the rounding is worth something again.
- **A wrong or weak reference** can still be beaten by a forecast that is no better. ADR-0081 shows one; its advice to register a sharpened control stands.
- **An operator can still void the ledger** at any time. The page reads that as failed and now names a loss that came before it, when the files still show it.
- **A hash in a free text** (the reason for a gap, a model's description) can still point to something elsewhere.
- **The rest of ADR-0081's list** is untouched: the listing of the log, the authority, the operator's catalogue, the declared age of a snapshot, second identities, one writer.

## 6. What was tried against the repair

Three agents that did not write the repair attacked it one after the other, after the two that attacked the plan, and a fourth checked the last changes. What it found was fixed as well; nobody but the author has looked at those last few lines. All of it was on SYNTHETIC ledgers
or committed fixtures, with stand-ins for the time tokens. Each finding has its own test in `tests/unit/prospective/test_weaknesses.py` unless it says otherwise.

**Tried for a win without skill in place, and not found:** an exact copy; a copy that knows the rounding, with one law of magnitudes or
another in each cell and month; a copy with a total 100,000 times larger; sharpened and flattened copies of the reference; changing
the claim afterwards; taking away the proof of one's own forecast; placing earthquakes in the operator's own scoring catalogue, which the checker's
catalogue then contradicts on the page. **A second version** kept as a stray file, under another name or in a hidden file was exposed on every page tried.

**Found, and closed:**

| Found | What it did | Now |
|---|---|---|
| Taking away the time token of one score | A printed loss became "undecided" | The month is lost |
| Scoring the empty months after a stop, or after just falling silent | "Undecided: too few" in place of "not supported: stopped" | It stays a stop |
| One damaged file | A good claim was said to have been lost before the fault | The page says that it cannot be told |
| Damaging a payload or an entry, or cutting off the last score, after a loss | The loss was not mentioned | The same sentence |
| A late or unproven forecast for the last month | A cohort that had stopped looked as if it had gone on | It does not count |
| A second version inside a date or an input field of an entry | The page did not show it | Values are checked, not only names |
| The shortened page ignored the checker's own catalogue | "Supported" without its contradiction | Both verdicts are printed |
| Dead links, folders, pipes and huge numbers in the ledger | No page at all, or an endless run | A page. The sizes in a registration are limited one by one; together they can still ask for days of work, and one large payload for a lot of memory |
| Files left by macOS, by folder synchronisation or by git on Windows | An honest ledger was void | Harmless |
| An outage in the last month; closing after the last forecast; a token some hours late | An honest operator was called stopped or lost for a while | No longer |

Two old tests expected the first of these, and were changed for that reason: one said that a score without its token is no score and the claim "undecided", the
other used the same to leave a gap in the scoring. In a third, a forecast that the checker brought no proof for now reads "not checked" and not "not supported".

**Found, and left:** a claim may ask for more months than its term holds, and the page says that it can never be decided; a forecast that no claim needs is
not opened, so an odd one in it goes unnoticed; an operator whose clock runs more than 5 minutes fast loses every slot, which the
[README](../infra/ledger/README.md) warns of.

## 7. How the figures were made

The [plan](../experiments/_ledger-weaknesses/plan.md) was attacked by two agents and committed before the fixes and before any of our
programs had calculated a number ([what they found](../experiments/_ledger-weaknesses/plan-review.md), with their own figures). The chances
are calculated, not simulated, and come with a lower and an upper bound, of which the tables print the upper one; only the two tables marked as simulated have no bounds. How many earthquakes
a month holds is drawn from 51 committed region-months. Months are taken as independent, which real ones are not.

| Mark fixed beforehand | Met? |
|---|---|
| K0. Bounds closer than 0.01, and eight simulated checks agree | yes |
| K1. On sealed grids a copy the same in space wins no month | yes |
| K2. With equal magnitudes the repair changes no score | yes |
| K3. Places rounded to 0.1, 0.05, 0.02, 0.01 degrees or one minute reach all cells alike | yes |
| K4. A threshold 0.0925 lower in one half stays within the error budget | yes |

What was built otherwise than planned is in the [amendment](../experiments/_ledger-weaknesses/amendment-2027-01-01.md). An agent that saw neither the program nor the results
[recalculated 13 chances](../experiments/_ledger-weaknesses/recalculation.md) from a written description: the largest
difference was under 0.1 percentage points. The judging seeds were used once. Program:
[ledger_weaknesses.py](evidence/ledger_weaknesses.py); figures: [ledger_weaknesses.json](evidence/ledger_weaknesses.json) and, for b = 1.2 and 1.5, [ledger_weaknesses_after.json](evidence/ledger_weaknesses_after.json). The judging run used the rule whose sha256 was
`8bfbf4b80f066854930678a4f358bf376151cc36ee4898b4c18446e79016844a`. Later changes did not touch its scoring parts, which a test compares; the present hash is in
[ADR-0116](adr/0116-ledger-weaknesses.md).

# The judging: three cases, a ruling, an attack, and the author's decision

2027-01-02. This is step 5 of the [plan](plan.md) (§ 8). The advocates, the judge and the attacker were given [shortlist.md](shortlist.md), [checks.md](checks.md), [candidates.md](candidates.md), the plan and [closed.md](closed.md). Sections 3 to 5 are their texts as written. Sections 1 and 2 are the author's.
Figures marked † are printed by `docs/evidence/where_it_can_be_seen_power.py`.

**All of these agents are the same kind of model as the author. Their agreement is weak evidence.**

## 1. The decision

**None found.** No candidate meets all seven conditions of the plan's § 5. The rule of § 8 was applied as written and gives "none found".

**By the letter of § 5 none of the six is a WAIT either.** A WAIT needs exactly one condition open and one named thing to mend it. Each candidate has at least two open, with different mends. The judge read the nearest one as a WAIT because one step would settle two of its conditions; the author does not follow that (finding 5 of the attack).

**Nearest: K4(a)**, the chance of an equal or larger earthquake in the standard aftershock table, by the judge's ruling: two conditions not shown, as for K1 and K2, and the highest total (60.5 of 100 against 48 and 44).

**The author holds K4(a) further from a go than the judge ruled**, after the attack and after four things the author then checked:

| Condition | Judge | Author, after the attack | Why |
|---|---|---|---|
| 1 Effect, or a bound with a threshold | met | met, if the owner accepts a factor of 2 | The reference must first be fixed: the same row of the table gives 2.0 %, 4.6 % or 6.4 % † by three readings (below) |
| 2 Trusted test | met | **not shown** | Productivity goes with the tectonic zone, so sequences of one zone do not toss independent coins (attack, finding 1) |
| 3 Enough cases | not shown | not shown | The count is missing |
| 4 Data | not shown | **met** | The table that assigns places to regions is in the USGS code, under CC0 (found by the author after the ruling; below) |
| 5 Use | met | **not settled** | The use on the short list does not match the code; the one the judge put in its place was written after the power was known. By § 6 this waits for the owner's word |
| 6 Not done before | met | **not shown** | It is a repeat of a published global result (Felzer et al. 2004). Whether that result counts as `single-study` was not established here |
| 7 Control | met | met | The control can be written now, and has to carry more than the judge thought (below) |

That is four open conditions where the judge counted two. **The attack was made on K4 only.** K1 and K2 were not attacked, so the author does not re-rank them on uneven scrutiny. What can be said is weaker than the ruling: **no candidate is one change away, and which one is nearest is not firm.**

**What the author checked after the ruling** (2027-01-02):

- **The region table exists and is open.** `TectonicRegimeTable.dat` in the USGS forecasting code (`opensha/opensha-oaf`, CC0-1.0, 658 kB) gives one of the table's 15 regions for any point on a grid of 0.05 degrees. Read: the licence, the file's name and size, and the description in `TectonicRegimeTable.java`. The file itself was not opened.
- **Which reading the USGS code uses.** `RJ_AftershockModel_Generic.java` says that productivity is "assumed to be Gaussian distributed", with the table's mean and spread, "renormalized" over the table's range. That is the spread-averaged reading: 6.0 % † for a subduction M 6 over ten days within the table's range, 6.4 % † without the cut. At the mean productivity alone the same row gives 2.0 % †, and at the most likely productivity 4.6 % †. Which figure the public product prints was not traced.
- **Felzer, Abercrombie & Ekström (2004)**, abstract, read at its index page: in two global catalogues "the average ratios between foreshock, aftershock, and multiplet rates are consistent with what would be predicted by the Gutenberg–Richter relationship with b = 1", and the Solomon Islands multiplets "may be explained simply by a high regional aftershock rate and earthquake density". Page et al. (2016) cite it for the sentence that "the probability of a larger earthquake follows from the probabilities of smaller ones".
- **How low the table is by its own selection.** Page et al. kept only mainshocks with no larger earthquake in the ten days after (read in the paper). If the table's spread of productivity describes the sequences that were kept, the chance before that selection is higher by a factor of 1.44 in subduction zones, 1.49 in shallow continental crust and 1.16 at oceanic boundaries †. This is arithmetic on the table's own model and not a simulation. It means that **a yes against the table as printed is partly expected with nothing unusual in nature**, and that a threshold of 2 against the printed table is a threshold of about 1.4 against a corrected one.
- **The need where the chance is low.** At the 1.5 % the table gives for oceanic boundaries, a factor of 2 needs 822 sequences for a yes and 903 for a no †. The author ran the second agent's own functions on these two and they agree; they are not among the 52 figures that agent recalculated.
- **Page & van der Elst (2022) could not be read in full**: the publisher's site refused twice. K6 stays where the judge left it.

## 2. The attack's ten findings, each answered

| # | Finding | Answer |
|---|---|---|
| 1 | Cases are not independent: productivity goes with the zone | **Accepted.** Condition 2 is not shown. Any sizing has to answer for one case per zone as well, and the SYNTHETIC null has to tie productivity to zone |
| 2 | There is no one "printed number": three readings span a factor of 3.2 | **Accepted in part.** The three readings are now printed †. The USGS code's own description points to the spread-averaged one. The page calls the reference "this repository's reading of the table", and any rule has to fix the reading before anything is counted |
| 3 | Both answers are largely foreseeable, and it is a repeat | **Accepted.** The abstract of Felzer et al. (2004) was read, and the selection arithmetic above puts a number on the expected yes. Condition 6 is not shown |
| 4 | The use was mended after the power was known | **Accepted.** The use is not settled and waits for the owner's word |
| 5 | Calling it WAIT departs from § 5 | **Accepted.** Said in § 1 |
| 6 | The comfort about oceanic cases has no power figure | **Accepted.** The figure now exists: 822 and 903 †. About 900 oceanic cases would not be enough |
| 7 | The sizing step cannot "not read" what follows a case, and its power figure is a new one | **Accepted.** The step may not *print* it; and a figure for cases with unequal chances needs the second program |
| 8 | Refusing to count is what made every count "missing" | **Accepted, and it is the page's main message.** Proposed ADR-0118 describes a count that prints only "enough" or "not enough" |
| 9 | The count is the wrong first step | **Accepted.** The order is: fix the reading of the reference; read the two papers in full; the SYNTHETIC null with productivity tied to zone and the table's own selection; the owner's word on the use; the count last |
| 10 | K6 is one reading short | **Tried and refused** (above). Not read |

**Where the author departs from the judge**: conditions 2, 4, 5 and 6 for K4(a), and the word WAIT, as in § 1. The result, "none found", is the judge's.

**How the advocates were assigned.** The plan says the author assigns the two candidates that look strongest. After the checks K4 looked strongest to the author, and no second one stood out. So the first advocate was given K4, and the second was asked to choose the strongest of the other five and say why; it chose K1. Each was free to argue for another candidate and neither did.

## 3. The three cases, as written

None of the three saw the others. Model: opus. Paths on the author's machine are shortened to paths in the repository; nothing else is changed.

### 3.1 The case for K4

**CASE FOR K4: the nearest candidate, not a GO today**

I found no candidate on the short list clearly stronger. K4's claim is narrow: it checks a printed chance. It cannot show that doublets need new physics.

**Question to keep.** Take the first M ≥ 6 earthquake of a cluster. Does one as large or larger follow within 10 days as often as the frozen 2016 table says, or about twice as often? I would drop the regional split from the go. A yes there is expected, its sizing is approximate (G5, which alone cannot support a go), and its group sizes are missing. It can be a description.

**The seven conditions**

| # | Ruling | Evidence |
|---|---|---|
| 1. Effect or bound route | **Met by the bound route, if the threshold below is accepted** | No published size exists. Reasenberg's "factor of 2" is about another question (checks.md). Grimm et al. report that ETAS underestimates doublets, size unread |
| 2. Trusted test | **Met in form** | Exact sum of unequal coin tosses, each chance fixed beforehand. It assumes independent sequences and a correct reference. The reference has a known flaw (below) |
| 3. Power | **Not met: count missing** | For a factor of 2: 392, 234 or 159 sequences at a mean chance of 3, 5 or 7 %. For a useful no: 428, 255 or 172. A factor of 1.41 needs 1,859, 1,084 or 763, so small errors stay invisible |
| 4. Data | **Mostly met; one item not shown** | ComCat is public and small, and no reserved earthquake is needed. The polygons that assign a region are not in our repository. I found no such file by name in the USGS code listing (names only) |
| 5. Use | **Met on my reading, modest** | See the use table |
| 6. Not done before | **Met: not found in what was tried** | USGS forecasts "have only been evaluated for key sequences" |
| 7. Control | **Met** | It can be written now (below) |

**Why the count may suffice.** Page et al. print 2,100 sequences for 1990 to 2014, or 84 a year. From April 2016, after the table's file date, that suggests roughly 900 before exclusions. This is arithmetic, not a count, and the case rule differs. The largest need above is 428, under half of that.

Two cautions:
- The table gives 6.4 % (subduction), 7.4 % (shallow continental) and 1.5 % (oceanic) for M 6 over 10 days. Many oceanic cases could pull the mean below 3 %, where no power figure exists.
- One case per plate-boundary segment, the strictest reading, might leave only dozens. K4 would then fail.

**Threshold: a factor of 2.** The reason comes from the frozen table, not from the data to be tested. The table exists to separate regions, and its subduction and oceanic chances differ by about 4.3. An overall error of 2 is half that distinction on a log scale. An error that large matters as much as half of what the regions add. This is a judgement the owner must accept, not a law. A yes from the test means "higher than the table". "At least twice" needs the lower limit to say so.

**Use**

| Outcome | What is done differently |
|---|---|
| **Yes** | The service's optional generic model stops showing the "equal or larger" figure uncorrected. AFTERSHOCK.md § 8 may not propose that model as default with this figure included. USGS is told |
| **No** | The figure stays, with a printed bound: not low by a factor of 2. One objection to § 8's proposal is removed. Later foreshock detectors get a prior with a known limit |
| **Not settled** | A few processor hours are lost and these sequences are spent for this question. The figure is labelled "untested". Later years can be added only by a rule fixed beforehand |

Weakness: plain ETAS is the service's default, and the optional model updates the table with the sequence's own events. K4 therefore tests the starting prior, not the service's final number. A full test of § 8's proposal would need more.

**How it could fool us**

1. **The table's own selection, which the brief does not mention.** I read this in Page et al. Their mainshocks had no larger earthquake within three fault lengths for 90 days before **and 10 days after**. Sequences followed by something larger were left out of the fit, and these are disproportionately the productive ones. The table may therefore run low by construction, and a yes could appear with nothing unusual in nature. I have no checked figure for the size.
   *Control:* refit by the same rule on made-up catalogues, measure the shortfall, and fix the corrected reference before any real data. A yes against the uncorrected table means "the printed number is low", nothing more.
2. **Productivity merely low.** Compare the forecast and observed numbers of smaller aftershocks. An equal shortfall means productivity, not size.
3. **Magnitude rounding.** Use one magnitude type and repeat at M + 0.2.
4. **Chance neighbours.** Add the long-run local rate to the opponent.
5. **One busy region.** Repeat with one case per segment.

**The null on SYNTHETIC catalogues.** The plain magnitude law is the truth. Productivity varies between sequences as in the table, with secondary aftershocks, neighbouring clusters, rounding and early missing events. The made-up table is refitted with Page's hindsight rule. The whole procedure, first-event rule included, must:
- say yes in at most 2.5 % of worlds, allowing for simulation error;
- find a planted factor of 2 in at least 80 %;
- with nothing planted, give an upper limit below 2 in at least 80 %.

If the false yes is too frequent even with the corrected reference, K4 stops.

**The ONE change: a count under a frozen rule.** The owner would be asked for:

> Permission for a script to count eligible M ≥ 6 sequences from April 2016 to a fixed end date, under a rule committed beforehand. No forecast is scored.

*Fixed first:* magnitude type, depth of 50 km or less, distance (three fault lengths), the 90-day look back, region polygons and their licence, segments, and exclusion of California and the Nepal and Türkiye windows.

*The script may read:* time, place, depth and magnitude of M ≥ 6 earthquakes, looking **backwards only** to decide whether each opens a case.

*It may print:* whether the cases reach the number the exact test needs at their own forecast chances, and the same for one case per segment.

*It must not read or print:* whether anything followed a case, any aftershock count, any event row, yearly totals, or how many earthquakes were dropped. Dropped events include the successes, so that number would leak the answer. A raw case total beside public yearly totals leaks part of it too, hence "enough / not enough".

*Stopping rule:* if it says "not enough", K4 stops with no second rule. If the polygons cannot be had openly, the count does not start.

The synthetic null should run **before** the count: it needs no earthquakes and could end K4 cheaply.

**Why K4 is nearest.** It has an exact test, a frozen public opponent, both outcomes informative at a stated size, no reserved earthquakes, and printed evidence that cases may be numerous. Its main gap is one number; the polygon file must be settled with it. Against it: the use is modest, the threshold is a judgement, and the table's selection may explain a yes.

**Ruling I ask for: WAIT, nearest candidate. Not GO.**

### 3.2 The case for a winner other than K4 (the advocate chose K1)

**ADVOCATE'S CHOICE: K1, the frozen world map GEAR1. It is the NEAREST candidate, not a GO. Condition 3 is not shown.**

**Claim.** From 2020 to 2026, independent shallow earthquakes of Mw ≥ 5.95 fell more often where GEAR1 (strain plus past earthquakes, nothing used after 2013) puts more than an equally old, sharper map of past earthquakes alone. This is about *where over years*, not *when*.

**Why not the others**
- **K2**: no fitted opponent, and a useful no. But the count is tight: 233 to 333 windows needed (scatter 7 to 10), against roughly 270 sources in ten years. That is my pro-rata guess from 707 in 2000-2025, a preprint the searcher distrusts, before merging overlaps. Its sizing formula (G5) cannot carry a go.
- **K3**: the cleanest test, but 210 clusters are needed for a share of 0.60, swarms average 7.5 events, and its searcher calls the use arguable.
- **K5**: needs only 23 sequences, but licences are unchecked, selection is hard to keep blind, and the threshold is borrowed from the opposite error.
- **K6**: the runner-up. But exactness depends on a fitted background share and on location errors that do not align.

**Why K1**
- It has a published size with an interval: 0.14 nats an event (0.09 to 0.22).
- It has the widest visible margin between events and need. Printed yearly totals for 2020-2026 sum to about 936 earthquakes of M ≥ 6 (my addition; all depths, not declustered, source unnamed).
- The author's informal yearly scores did not fade: converted to nats, the unweighted lead averages 0.116 for 2014-2019 and 0.147 for 2020-2023. This is description only, against an older map.

**The seven conditions**

| | Ruling | Evidence |
|---|---|---|
| 1 Effect or bound route | **Met, by the bound route** | Over the stronger opponent the effect is unknown. The 0.14 is over a weaker one, and neither checker nor author could read it in the source |
| 2 Trusted test | **Met in form, with a real weakness** | Exact binomial, one case per sequence, against the opponent's own share p0. It leans on independent sequences and on p0 being right, and *any* misfit of the opponent can give a yes (see below) |
| 3 Power, and a no that speaks | **Not shown** | Independent count missing. The split's efficiency is unknown. The JSON file has no K1 figure for the limit after a no, and none at 0.10 nats |
| 4 Data | **Met, one check open** | Forecast files CC BY 4.0, 69 MB. Global CMT is free without login, but its terms were not read. The map vintage is unconfirmed |
| 5 Use | **Met, in my view** | Table below |
| 6 Not done | **Met as a repeat** | Single-study size. No test against a same-date map using smaller earthquakes was found. 2020-2023 is already seen against the weaker map |
| 7 Control | **Met** | Swap-layer control below |

**Power, from the JSON file, at the shrunk 0.07 nats**

| Share of the gain the two-way split keeps | Cases needed | Survives if independent cases are at least |
|---|---|---|
| half | 121 | 1 in 7 of the 936 |
| a quarter | 240 | 1 in 3 (312) |
| a tenth | 585 | 2 in 3: probably fails |

Removing deep earthquakes and the reserved regions shrinks the 936. On 2024-2026 alone, the years no printed score covers (about 384 events), only the first row looks reachable.

**Threshold of interest: 0.10 nats an event.** The roadmap already uses ±0.10 as the margin below which a difference is not material (proposition 1, on latency). It was fixed for another question, before this search, so it does not come from these earthquakes. Borrowing it is a choice the owner should confirm. The cases at 0.07 are more than 0.10 would need.

**Use (plan § 6)**

| Outcome | What changes |
|---|---|
| **Yes** | ROADMAP and ARCHITECTURE now name smoothed seismicity as the mandatory baseline for time-independent claims. A strain-blended map replaces it, and every later long-term claim must beat that. A strain layer for the background gets its own draft |
| **No** | Smoothed seismicity stays. Strain is refused as a long-term input at 0.10 nats or more. The landscape records that the published advantage was not confirmed against a fairer opponent |
| **Not settled** | Some hours (searcher's guess: 10 to 50) and the 2020-2026 locations are spent on this question. Baseline unchanged; repeat in about five years |

The yes differs from what happens anyway, and the project can act on it alone. Weak point: today's work is mostly regional and short-term, so the change matters only for long-term claims.

**How it could fool us**
1. *The opponent is merely blurred or out of date.* This is the main danger, because no map is exactly true. **Control:** build a second blend by GEAR1's own recipe, with a second smoothed-seismicity layer in place of strain. Strain is credited only if GEAR1 beats the opponent **and** the swapped blend does not do as well. Otherwise the result reads "better map, reason unknown". This costs power, and no figure exists for it.
2. *A few long-active zones supply the cases.* **Control:** repeat with one case per zone.
3. *We have seen hints.* The lead over the older map is visible to 2023, so a yes is partly expected. **Control:** report 2024-2026 separately, labelled in advance as descriptive.

**The null on SYNTHETIC catalogues** must draw clustered world catalogues from the opponent map, with productive sequences, rates drifting by zone, and CMT-like location error. The whole procedure, including the one-per-sequence rule, must say yes in at most 2.5 % of them. A second set, where truth is a *sharper seismicity-only* map, must not lead to "strain helps" more often than that. If the second set fails, the claim must be dropped or reworded.

**The ONE change: a blind sizing step.** The owner would be asked for one yes, to this and nothing more:
1. Freeze in a committed file the opponent's recipe (earthquakes to the end of 2013 only), the sequence rule, the split, the 0.10 threshold and the exclusion of California, Nepal and Türkiye.
2. Open the forecast maps, build the opponent, and compute p0 and the share of the gain kept. No earthquake after 2013 is needed.
3. Count independent sequences for 2020-2026, **printing only the total**, never where they fall relative to the maps.

**Stop rule, fixed beforehand:** if the count is below what the exact test needs at 0.07 nats, for a yes *or* for a no, K1 stops and no location is compared. If it passes, K1 becomes a draft for a separate yes.

This is one permission but it settles two unknowns, the count and the split. A strict judge may call that two failures, and K1's own searcher said so.

**Summary.** K1 offers a published size, an exact test and probably enough earthquakes. It does not offer short-term prediction, a verified source for its key figure, or proof today that the count suffices.

### 3.3 The case for "nothing yet"

**ADVOCATE FOR "NOTHING YET"**

**Claim.** None of K1 to K6 is a go today. Condition 3 fails for all six: the pessimistic count is "missing" in every case, as the recount agent found from the quotations alone (checks.md § 4). Plan § 3 then allows WAIT at best.

**This is partly our own doing.** The search was forbidden to count, so "missing" does not mean "few". The stronger argument is that, for most of the six, a count alone would not be enough.

**Condition by condition** ("open" = not shown, or disputed)

| | Fails | Open | One change enough? | Verdict |
|---|---|---|---|---|
| **K1** strain map | 3; 1 (effect over the strong opponent unknown, no threshold with an outside reason) | 2 (any misfit of the opponent map gives a yes), 4 (Global CMT terms and map vintage unchecked), 5, 6 | No. It needs a count, a threshold and a fitted opponent. Cases needed run from 121 to 585, depending on a split nobody has read. Against the weaker map, 2020 to 2023 are largely visible already | STOP as framed |
| **K2** rest of the world | 3 | 2 (exact only if the remote rate is stationary), 5 | Not shown. Zhang's share needs 120 new sources at published size, 405 shrunk; about 16 exist (a guess), power 0.15 to 0.18. The bound route needs 233 windows at the two-day scatter, against 133 printed M ≥ 7 events, not yet declustered. Lower remote scatter (100 windows at 3) or M ≥ 6.5 sources might rescue it; neither number is in print | STOP as sized; WAIT if the judge accepts M ≥ 6.5 sources |
| **K3** growing clusters | 3; 5 (its searcher: "a 'no' leaves practice as it is") | 6 (the finished-swarm form was apparently done, null; search summary only) | No. It needs 97 clusters even for a share of 0.65. Print has 94 strict swarms, chosen by looking back; the whole set averages 7.5 events, and the test needs about ten after recognition | STOP |
| **K4** aftershock table | 3 | 1, 2, 5, 7 (below) | Perhaps | WAIT |
| **K5** induced maximum | 3; 1 (the 0.5-unit threshold was borrowed from the opposite error) | 4 (scattered supplements, licences unchecked), 5 (this project has no induced arm) | No, though only 23 sequences are needed. It needs unseen sequences, licences and a new threshold | STOP as framed |
| **K6** aftershock places | 3; 1 (size on the test's scale is a guess, no threshold) | 2 and 7 (shared location errors can imitate the effect; the null has not been run), 4 (bulletin notice unread) | No. It needs a count and a size. Its use is real | STOP as framed |

A lenient judge could call K1, K5 and K6 WAIT, as their searchers did. That would not make any of them a go.

**Nearest: K4, question (a)**, whether the table's chance of an equal or larger earthquake is right. Question (b) expects a yes, so it teaches less.

**The one change:** the owner permits one blind count of sequences after 2014, by region, under a rule frozen beforehand. It would count only the M ≥ 6 earthquakes that open a case, not what followed, and leave out the reserved areas.

**Would it end in "too few"?** Probably not, and I concede that. At the earlier 84 a year there would be about 1,000 sequences (arithmetic, not a count). A factor of 2 needs 234 at a 5 % chance, and a no needs 255. Two cautions:
- Oceanic boundaries have a chance of only 1.5 %. The JSON has no power figure for that, nor for the real mix of regions.
- A factor of 1.41 needs 1,084 at 5 %, so the count could settle only a large error.

**Would it end in an answer nobody uses?** As written, I think that is the larger risk.

1. **The stated use does not match the code.** The short list says the service "prints this chance". It does print a rung at the mainshock's magnitude, but by default from plain ETAS. The table is opt-in, supplies only the *level*, and is updated on the sequence so far. docs/AFTERSHOCK.md § 8 says of the prior alone: "no rate model issues it". A verdict on the frozen table is therefore not a verdict on any number the service issues.
2. **The factor of 2 has lost its source.** The checks found that the "factor of about 2" concerns foreshocks against a Californian model. What is left is the searcher's view that a factor of 1.5 to 2 would visibly change the public number. No document says who acts differently at 10 % than at 5 %.
3. **The table and the test define cases differently.** Page et al. kept only mainshocks with no larger earthquake within three fault lengths, from 90 days before to **10 days after**. The test opens a case at the first M ≥ 6 whatever follows, and the power figures use a 10-day chance. The table was thus fitted after removing some of the outcomes now being tested, which could push towards a yes. I have no size for this. A control can be written: apply the same selection in the SYNTHETIC null. The record does not have it.
4. **A yes is ambiguous.** The table's productivity may be low, or large followers may be special. The planned comparison with smaller aftershocks helps, but it is a second analysis without a power figure.

This resembles ADR-0114, which stopped a measurement because no action depended on its value, and reopens it only for a use named beforehand.

**The best reply to me.** The USGS table is a public reference, its authors say their forecasts "have only been evaluated for key sequences", and no test of this kind was found. Correcting a claim others build on counts as a use under plan § 6. If the judge accepts that, condition 5 holds and only the count is missing. But no named USGS reader has been asked, and I saw no evidence of who uses the un-updated chance.

**Is it worth asking the owner?** Not for the bare count. Ask first for one sentence: *"If the table's chance is wrong by a factor of __, we will change __; if it is not, we will __."*
- If the owner can fill it in, the count is cheap, probably sufficient, and worth a yes. K4 could then become a **draft** go, still subject to the SYNTHETIC null with matched selection.
- If not, the count would be one more preparatory step towards a number without a reader.

So by the plan's mechanics K4 is one change away. On my reading it is two, and the use should come first.

**What doing nothing would lose**
- A public-safety probability stays unchecked, as far as we found.
- The project returns "nothing" on real earthquakes a second time. Its earlier review already called itself timid; here the no-counting rule makes that charge fairer.
- Habit: a project can prepare for ever.

**What it would not lose.** No earthquakes are spent, sequences keep accumulating, and I found no deadline. Waiting is reversible; spending the sequences on a badly matched question is not.

**Weak points in my case.** Several STOPs rest on thresholds that could be written in an afternoon, if an honest outside reason exists. I ran no calculation on points 3 and 4. "None found" means not found in six searches by one kind of model, with key papers unopened (K1's two deciding figures among them). It does not mean that no such experiment exists.

**Ruling asked for:** none found; nearest K4(a), WAIT; obtain the use before the count.

## 4. The judge's ruling, as written

Model: opus. It saw the three cases and the records.

| Candidate | Clear answer (30) | Trust in test (20) | Use (20) | Opponent (10) | Cost, data (10) | Used up (5) | Not done (5) | Total of 100 |
|---|---|---|---|---|---|---|---|---|
| K4(a) | 5 | 7 | 5 | 6 | 8 | 7 | 8 | **60.5** |
| K1 | 4 | 5 | 5 | 4 | 7 | 6 | 4 | **48** |
| K2 | 2 | 5 | 4 | 7 | 8 | 6 | 4 | **44** |
| K6 | 3 | 5 | 7 | 6 | 6 | 6 | 6 | **51** |

### K4(a): does the frozen 2016 aftershock table give the right chance of an equal or larger earthquake within 10 days of a first M >= 6?

**Verdict:** WAIT, for one frozen blind sizing step: settle the region assignment, then count. Strictly, two conditions are not shown; I read WAIT because that single step would settle both. If the region file cannot be had openly, or the count is too small, it becomes STOP.

| Condition | Ruling | Reason |
|---|---|---|
| 1 | met | By the bound route only. No published size exists: the 'factor of 2' in the record concerns another question. The searcher named a factor of 1.5 to 2 before seeing the power. Case A's reason (half the contrast between regions, on a log scale) comes from the frozen table and not from the test data. It is a judgement the owner must accept. A yes from the test means 'above the table'; 'at least twice' needs the lower limit to say so. |
| 2 | met | It is an exact sum of unequal coin tosses, with each chance fixed in 2016, and the case rule looks only backwards. It leans on sequences being independent. The claim is about the printed number itself, so a misfit of the table is the finding and not a confounder. The synthetic null must still pass. |
| 3 | not shown | The count of sequences after the table is missing. At a factor of 2 a yes needs 392, 234 or 159 cases at a chance of 3, 5 or 7 %, and a no needs 428, 255 or 172. My multiplication: each is about 11 to 13 expected hits. The printed 84 a year suggests enough, but that is not a count. A factor of 1.41 (1,859, 1,084 or 763) looks out of reach except perhaps at the highest chance. |
| 4 | not shown | The earthquakes are public, small and not reserved. The regions that decide which row of the table applies are not in the repository (generic.py says so). Case A found no such file by name, and one web search of mine found none. The Garcia et al. (2012) supplement is a lead, not opened. |
| 5 | met | Modest, and not for the reason on the short list. The service does not print the table's chance: it takes only an updated level, as an option, and keeps the ETAS magnitude shape. But ROADMAP names Reasenberg-Jones as the reference for aftershock forecasts. After a yes, its chance of a larger earthquake needs a correction before any later claim is scored against it; after a no, it stands with a printed bound. USGS is a named outside reader but has not been asked. |
| 6 | met | Not found in what was tried. USGS authors say their forecasts 'have only been evaluated for key sequences'. QuakeGen used these priors on 80 mainshocks, and no score of this chance was seen there. |
| 7 | met | The likeliest trap is one the record missed. Page et al. kept only mainshocks with nothing larger for 10 days afterwards, which may make the table low by construction. The control can be written now: refit by the same rule on SYNTHETIC catalogues, fix the corrected reference beforehand, and compare the numbers of smaller aftershocks. |

### K1: does GEAR1's strain layer tell where M >= 6 falls, beyond an equally old smoothed-seismicity map?

**Verdict:** STOP as framed: a count alone would not mend it. It also needs a built opponent, a known split, and a valid test that credits strain and not merely a better map. It could return if rewritten with those.

| Condition | Ruling | Reason |
|---|---|---|
| 1 | met | By the bound route, weakly. The effect over the strong opponent is unknown, and the 0.14 over the weaker one could not be read in its source. The 0.10 threshold is the project's own margin, borrowed from the latency question. The searcher had earlier named 0.14 or half of it. |
| 2 | not shown | The binomial is exact only for 'the opponent map is wrong here'. No map is exactly right, so with enough cases any misfit gives a yes. The claim that strain helps rests on a second comparison, the swapped layer, which has no exact test or error rate yet. The opponent, and so its share p0, has not been built. |
| 3 | not shown | The independent count is missing and the share of the gain the split keeps is unknown. The need runs from 121 to 585 cases at 0.07 nats. The JSON has no figure for a no, none at 0.10, and none for the swapped-layer control. |
| 4 | met | The forecast files are CC BY 4.0, 69 MB. This repository already uses Global CMT and records it as free for research with citation, which answers the doubt in cases B and C. The vintage of the archived map still has to be confirmed. |
| 5 | met | Modest. The ROADMAP reference for time-independent claims would change after a yes and stay after a no. The project has little long-term work that would feel it. |
| 6 | met | As a repeat of a single-study result on later earthquakes, against a stronger opponent. The author's informal yearly scores already show 2020 to 2023 against the weaker map, so much of a yes is expected. |
| 7 | met | The swapped-layer control and one case per zone can be written now. Their cost in power is unknown. |

### K2: is the rest of the world busier, quieter or unchanged after a large earthquake?

**Verdict:** STOP as sized: the count, a power figure not resting on G5, and an error rate are all missing, and no single thing mends them.

| Condition | Ruling | Reason |
|---|---|---|
| 1 | met | By the bound route: a rate ratio of 1.15, tied by the searcher to the smallest gain the review treats as worth having. The published effects contradict each other. |
| 2 | not shown | The random shift is exact only if the remote catalogue is stationary and the sources are unrelated to it. My own argument, not computed: sources come from the same catalogue, and keeping one per cluster or merging overlaps leaves real windows with fewer other large sequences than shifted ones. That could imitate 'quieter'. It needs an error rate shown on SYNTHETIC catalogues. |
| 3 | not shown | The count of sources is missing. It needs 233 windows at the two-day scatter and 333 at a scatter of 10, sized by G5, which cannot carry a go. Repeating Zhang's share needs 120 new sources, or 405 shrunk, where about 16 are guessed to exist. |
| 4 | met | Public catalogue, a few MB, nothing reserved after exclusion by place. |
| 5 | met | Arguable. A yes means a remote term or warning in regional models; a no means a stated bound, and a correction to claims that O'Malley et al. (2022) build on. The searcher leaves it to the owner. |
| 6 | met | A repeat of single-study claims, on sources since 2017 for the increase and since May 2023 for the decrease. |
| 7 | met | Leave out the first 12 to 24 hours, repeat at M >= 5.5, and run the same test on the days before each source. |

### K6: do aftershocks fall where earthquakes fell before, at the same distance?

**Verdict:** STOP as framed: four conditions unmet and no single mend. It deserves a better record, because its use is real: read Page & van der Elst in full and name a threshold.

| Condition | Ruling | Reason |
|---|---|---|
| 1 | not met | The Californian effect is published, but its size on this test's scale is the searcher's guess (0.70 to 0.75). No threshold of interest is named, so the bound route is not open either. |
| 2 | not shown | The sign test is exact only if the fitted background share is right and location errors do not point the same way in the old map and the new event. The record says the second is not guaranteed. |
| 3 | not shown | It needs 54 families at a share of 0.70, 134 at 0.625 and 210 at 0.60. The number with a well separated first aftershock is missing; 296 is only an upper limit for mainshocks of M >= 4. |
| 4 | not shown | The Japanese site terms are compatible with CC BY 4.0, but the notice for the bulletin itself was not read. |
| 5 | met | The best use on the list. A yes changes the required opponent for every claim about place; a no drops a planned extension in FORECASTER_DESIGN. |
| 6 | met | A repeat of a single-study claim on earthquakes that study did not use. |
| 7 | met | A minimum offset, maps swapped between families, and a SYNTHETIC null with realistic location errors can be written now. |

**Result:** none found

**Nearest:** K4(a), the chance of an equal or larger earthquake in the frozen 2016 aftershock table. K4, K1 and K2 each have two conditions not met or not shown; K4 has the highest total (60.5, against 48 and 44). K4(b), the split by region, should be left out of any go: a yes is expected and its sizing rests on G5.

**The one change:** The owner allows one blind sizing step under a rule committed beforehand. First, the rule fixes an openly available assignment of places to the table's regions; if none can be had, the step does not start and K4 stops. Then a script reads only the time, place, depth and magnitude of M >= 6 earthquakes after the table's data and file date, looking backwards only, with California and the Nepal and Türkiye windows left out. It prints only 'enough' or 'not enough' for the exact test, at the cases' own forecast chances, for both a yes and a no at a factor of 2. It neither reads out nor prints what followed any case, nor how many earthquakes were dropped. 'Not enough' stops K4, with no second rule. 'Enough' would meet conditions 3 and 4 and make K4 a draft go, still subject to its SYNTHETIC null.

**Is it worth asking the owner?** Yes, modestly, and in this order. Two things need no yes and could end K4 cheaply: find an open region assignment, and run the SYNTHETIC null with Page's 10-day selection rule. If both pass, ask for the blind sizing step together with one sentence on use: "If the table's chance is low by a factor of 2 or more, we correct it wherever Reasenberg-Jones serves as our reference; if not, we keep it with that bound." The step is cheap, does not look at outcomes, and so spends no answer. The count will probably be enough. What the owner should know first: the experiment could settle only a large error of about a factor of 2, it checks a published number and would not show that earthquakes are more predictable, and a yes may reflect how the table was built. If the owner does not care about that sentence, the count should not be made.

**Reasons**

No candidate meets all seven conditions. Condition 3 is not shown for any of the six, because the search was forbidden to count. So the rule gives "none found". That means the cases are uncounted, not that they are few.

**Case A (K4)** was the most careful. It found that Page et al. left out mainshocks followed by something larger within 10 days, so the table may be low by construction. It designed a count that does not leak the answer, and it asked only for WAIT. Two weak points:
- Its use leans on the service's optional model. That model takes only an updated level from the table and keeps the ETAS magnitude shape, so the table's own chance is never printed.
- It calls the data "mostly met", but without the region file the test cannot assign a chance. I rule condition 4 not shown.

Its worry about oceanic cases looks smaller than stated. The printed needs all equal about 11 to 13 expected hits. About 900 cases, even all at the oceanic 1.5 %, would give about 13. This is my rough arithmetic, not a power figure.

**Case B (K1)** was honest about the unread source and right that margin and use are respectable. Its doubt about Global CMT terms is answered in DATA_SOURCES. The deeper problem is the meaning of a yes. The exact test shows only that the opponent map is wrong somewhere, and every map is. Crediting strain needs a second comparison with no exact test and no power figure. A count does not mend that.

**Case C (nothing yet)** was right on the main ruling and on the mismatch between the stated use and the code. It found the same selection problem as Case A independently. I differ on two points:
- It treats K4's use as the larger failure. ROADMAP names Reasenberg-Jones as the reference for aftershock forecasts, so a correction or a bound changes what later claims must beat. That meets plan § 6, modestly. K1's use is accepted on the same footing.
- It is lenient to K2's test. Sources and targets come from one catalogue, and separating the sources may itself create a false "quieter".

**How firm is "nearest"?** K4, K1 and K2 tie at two unmet conditions, and the total decides. If K4's use were ruled not shown, it would have three, and K1 would be nearest on total. So the order hangs on a judgement about use, which the owner can settle. If the region file turned up, K4 would have one unmet and lead outright.

**Others.** K6 has the best use but no size or threshold. K3 has the cleanest test, but printed swarms are too short and its searcher doubts the use. K5 needs only 23 sequences, but a borrowed threshold, unchecked licences and no induced arm here leave several gaps. I did not score K3 or K5, since no advocate argued for them and I do not think they were wrongly set aside.

**Limits.** I quoted power from the JSON file and computed nothing beyond multiplication. I made one web search, for the region file. The scores are one agent's judgement, and all agents are the same kind of model.

## 5. The attack on the result, as written

Model: fable. It saw the ruling, the three cases and the records.

**ATTACK ON THE RULING** (result: none found; nearest K4(a), WAIT)

Checked first: the four totals (60.5, 48, 44, 51) are right under the § 8 weights, and the tie-break is applied as written. "None found" stands. My case is that K4(a) is further from a go than the ruling says, and that the one change is the wrong first step.

**Against K4(a), most serious first**

1. **Condition 2 should be "not shown": by the table's own terms the cases are not independent.** The test's chance is an average over the table's spread of productivity between sequences. My arithmetic on the committed row (subduction, M 6, 10 days; a = -2.47, p = 0.88, c = 0.018) gives about 2.0 % at the table's mean productivity, against 6.4 % in the JSON once the spread is averaged in. So most expected hits come from sequences well above the mean. The sum of coin tosses is exact only if each sequence draws its productivity afresh. The records point the other way: Dascher-Cousineau et al. (productivity follows boundary type, plate age and depth), and Felzer et al. 2004 (BSSA 94:88): "the Solomon Islands multiplets may be explained simply by a high regional aftershock rate". Hits would cluster in a few zones, and that produces too many yeses. *Change:* rule condition 2 not shown. The pessimistic count of § 3 is one case per zone, which Case A put at "dozens". The sizing step must answer for that count too; the ruling's step dropped it.

2. **There is no "printed number".** The ruling says the claim "is about the printed number itself". The short list calls the chance "our arithmetic on the committed table". Three defensible readings of the same row give about 2.0 % (mean a), 4.7 % (maximum-likelihood a, -2.09) and 6.4 % (spread averaged). That is a range of 3.2, wider than the factor of 2 under test. The M 7 figure (3.8 %) differs from M 6 only through the spread formula. *Change:* the page says the reference is this repository's reading of the table, names the reading that USGS software issues, and shows the threshold exceeds the latitude of that reading. Until then condition 1 is not shown.

3. **Both answers are largely foreseeable, and it is a repeat.** A yes is expected because Page's fit left out sequences followed by something larger, so the table is low by construction. The ruling drops K4(b) because "a yes is expected" and keeps (a). With the corrected reference, the opponent is a simulation of ours and no longer the frozen 2016 table. A no is expected because Felzer et al. 2004 report, on global catalogues, foreshock and multiplet rates "consistent with what would be predicted by the Gutenberg-Richter relationship with b = 1" from aftershock rates. *Change:* condition 6 reads "repeat of a published global result against a newer table". The paper is read in full before anything is asked.

4. **Condition 5 was mended after the power was known.** § 6 requires the use to be written before. The searcher's use ("the service prints this chance") fails against the code, as the ruling accepts. The replacement, ROADMAP's reference set, is the judge's own and was written last. No claim in the programme is scored against this chance; the foreshock detectors are parked rows 17 and 18. By § 6 a disputed use is "not settled", a WAIT for the owner's word. *Change:* rule condition 5 not shown. K4 then has three or four open conditions. By the ruling's own remark the mechanical "nearest" passes to K1, which the judge stops. The page should say that no candidate is one change away.

5. **WAIT departs from § 5.** Two conditions fail, and the mend is two named things: a file with its licence, and a count. Under § 5 that is STOP. § 8 step 5 requires the departure to be stated.

6. **The comfort about oceanic cases is thinner than written.** 900 × 1.5 % is 13.5 expected hits. The JSON needs rise as the chance falls: for a yes 11.1, 11.7 and 11.8 expected hits at 7, 5 and 3 %; for a no 12.0, 12.8 and 12.8. About 13 at 1.5 % leaves no margin, before depth, reserved regions and clusters are removed. The threshold of 2 is also the only value whose figures pass: the searcher's lower end (1.5) has none, and 1.41 is out of reach. *Change:* drop the sentence, or label it as having no power figure.

7. **The sizing step cannot run as written.** Followers are themselves M ≥ 6 events, so the script reads them; "neither reads" should be "does not print". "Enough at the cases' own chances" is a new power figure and needs the second program (W6).

**Against "none found" and the one change**

8. **The best case for going further.** Condition 3 fails for all six only because this search forbade counting. The count is cheap and blind to outcomes. A project that returns "nothing" twice while refusing to count invites the review's own charge of timidity.

9. **But the count is the wrong first step.** Three things need no owner and can end K4:
   - fix the reading of the reference (finding 2);
   - read Felzer 2004 and Page 2016 in full;
   - settle the region file.

   The SYNTHETIC null, with productivity tied to zone, comes next. The count comes last.

10. **K6 is left one reading short.** The judge gives it the best use and says its record needs Page & van der Elst read in full and a threshold named. Reading is allowed in this search. *Change:* do it before the page closes, or say why not.

**Limits.** Arithmetic only; no new power figure. Felzer et al. 2004 was seen as abstract excerpts on one index page (https://central.scec.org/node/3533), not read in full. I found it in two web searches, and a third for Christophersen & Smith 2008 did not reach its abstract. One agent, the same kind of model as the rest.

Files read: experiments/_where-it-can-be-seen/{plan,closed,shortlist,checks,candidates}.md, docs/evidence/where_it_can_be_seen_power.json and .py (`table_chance`), src/rupture/services/aftershock/generic.py, docs/AFTERSHOCK.md § 8, docs/ROADMAP.md line 1283. Nothing was written in the repository.

# The short list, as it went to the advocates

Written by the author on 2027-01-02, after the searches and the checks and **before any advocate, the judge or the attacker had worked**. It is the brief they were given, with [candidates.md](candidates.md), [checks.md](checks.md), the [plan](plan.md) and [closed.md](closed.md). Figures marked † are printed by `docs/evidence/where_it_can_be_seen_power.py`.
"Needs" means the smallest number of independent cases from which the exact test keeps four in five, for every larger number up to 49 more.

## How the list was drawn

Twenty-nine records came back. By the searchers' own reading none is a go: eleven are stop and eighteen wait, three of those as tool checks. Six are on the list because each waits for one or two things, has a test that is exact if its cases are independent, and needs no reserved earthquake.
Left off: what a searcher marked stop; what is a closed row of [closed.md](closed.md) whose reopening condition is not shown (repeaters S3-1, row 20; the learned map S1-D, row 28); what waits for a paper to be read in full before it has a size (S1-B, S2-4, S6-3); and the two tool checks (Kīlauea, laboratory slip), which wait for a second system and for a list of runs and are kept apart as the plan says.

**The same thing is missing in all six: a count of independent cases, in print.** The checks confirmed that (all six "missing", by an agent that saw only the quotations). This search was not allowed to count earthquakes, so by the plan's § 3 none of the six can be better than WAIT today. What the judging has to settle is which is *nearest*, what one change would make it a go, and whether that is worth asking the owner for.

## K1. A frozen world map: does ground strain tell where the next M ≥ 6 falls? (S5-1)

- **What it is.** GEAR1 (Bird et al. 2015) blends a map of past earthquakes with a map of strain from GPS. It used nothing after 2013 and has been in public testing since 2015. Every later earthquake is a fair target.
- **Published effect.** 0.14 nats an event over smoothed seismicity alone (0.09 to 0.22), 651 earthquakes of 2014 to 2019 (Bayona et al. 2021) [`single-study`]. **Neither figure could be read in its source** (the site refused). Shrunk by the plan's C2: 0.07.
- **New from the checks.** The first author's page prints yearly scores for 2014 to 2023: GEAR1 ahead of a smoothed-seismicity map of mid-2014 in each of ten years, by 0.01 to 0.27 bits. Informal, no counts, nothing on clustering. So 2020 to 2023 have been looked at, and a yes against *that* opponent is largely visible already.
- **The open part** is against a stronger plain opponent: a smooth map built to the same date from smaller earthquakes. Its effect is unknown, so the bound route; no threshold has an outside reason yet.
- **Test.** One earthquake per sequence; count those that fall where GEAR1 puts more than the opponent; exact binomial against the opponent's own share. Best case 57 events for 0.07 †. A two-way split that keeps half of the gain needs 121 cases, a quarter 240, a tenth 585 †; which it is cannot be known without reading both maps.
- **Cases.** Missing. About 110 to 150 earthquakes of M ≥ 6 a year are printed for 2017 to 2026 (events, in a table whose source is not named).
- **Data.** Forecast files CC BY 4.0, 69 MB. **Use:** whether strain earns a place in a background map; the project's own example of a question in CLAUDE.md is of this kind. It answers where over years, not when.
- **Fools us by:** an opponent that is merely out of date.

## K2. Is the rest of the world busier, quieter or unchanged in the days after a large earthquake? (S6-1)

- **Published effects contradict each other**: more (O'Malley et al. 2018: "between 1x and 2x over baseline" in ten-degree bins), none (Parsons & Velasco 2011), fewer (Zhang et al. 2024: 0.194 of 193 sources of M ≥ 7.5 are followed by a remote count in the lowest tenth, where 0.10 is expected; after M ≥ 8 also more) [each `single-study`, together `contested`].
- **Test.** Shift the fixed pattern of source times at random through the catalogue and recount; exact if the remote catalogue is stationary. Clustering elsewhere is carried along unchanged.
- **Needs.** To repeat Zhang's share: 120 new sources of M ≥ 7.5 at the published size, 405 at the shrunk one †. About 16 have happened since May 2023 (a guess from a printed yearly average), which gives a power of 0.15 to 0.18 †. By the bound route, a rate ratio of 1.15: 34 windows if counts were Poisson, 233 at the scatter printed for two-day worldwide counts (variance 7 times the mean), 333 at 10 †.
- **Cases.** Missing. A table prints 133 earthquakes of M ≥ 7 for 2017 to 2026 (events; source not named).
- **Data.** Public, a few MB. **Use:** the record of three published claims; a remote term in regional models, or a stated bound for leaving it out.
- **Fools us by:** waves of a great earthquake hiding M 5 events worldwide for hours.

## K3. Once a cluster is recognised, do the next earthquakes grow? (S2-3)

- **No published effect** over the opponent; hints conflict. Bound route, threshold a share of wins of 0.60 to 0.67 (the searcher's, a factor of 1.5 to 2 in the odds).
- **Test.** The largest of the next *k* earthquakes against the largest of the *k* after them. If magnitudes are drawn without regard to the past, as ETAS and every plain model say, each cluster is a fair coin, whatever the rates: an exact sign test that needs no fitted model.
- **Needs.** 210 clusters for 0.60, 97 for 0.65, 77 for 0.67; a no says as much from 210, 94 and 73 †.
- **Cases.** Missing. Print has 453 subduction swarms (94 at the strictest level), with 7.5 earthquakes each on average and 26 at most, found by a rule that looks back; few could have ten more earthquakes after being recognised.
- **New from the checks.** A study of 266 subduction swarms reports no late largest event (search summary only). Neighbour of closed row 22 (magnitudes that depend on the parent), whose size is tiny.
- **Use:** weak by its searcher's own word: a no leaves practice as it is.
- **Fools us by:** small earthquakes missed after large ones.

## K4. Does the standard aftershock table still hold on later sequences? (S2-1 and S2-2)

- **What it is.** The USGS generic table (Page et al. 2016) was fitted to 2,100 sequences with a mainshock of M ≥ 6 from 1990 to 2014. This repository's aftershock service uses it. Two questions on sequences after 2014, one reading: (a) **is its chance of an equal or larger earthquake right?** (b) does its split by tectonic region still tell how productive a sequence is?
- **The table's own chance** of an equal or larger earthquake within 10 days of an M 6 mainshock: 6.4 % in subduction zones, 7.4 % in shallow continental crust, 1.5 % at oceanic boundaries † (our arithmetic on the committed table).
- **Published effect.** None for (a): the "factor of about 2" quoted by the searcher is about another question. ETAS "significantly underestimates doublet frequencies" in two regions (Grimm et al. 2022, abstract; no size). So the bound route, threshold a factor of 2. For (b) the contrast between regions is about one spread between sequences, and a yes is expected.
- **Test.** Each sequence has a chance fixed by the frozen table; the number of hits follows an exact sum of unequal coin tosses. The first M ≥ 6 earthquake of a cluster opens the case, so nothing is called a mainshock with hindsight.
- **Needs** for a factor of 2: 392, 234 or 159 sequences if the chance is 3, 5 or 7 %; a no says as much from 428, 255 or 172. For a factor of 1.41: 1,859, 1,084 or 763 †.
- **Cases.** Missing for the years after 2014. At the printed 84 a year there would be about 1,000 from 2015 to 2026 (arithmetic on a printed count, not a count).
- **Data.** Public, small. **Use:** the service prints this chance; a yes means it may not extend the plain magnitude law to "equal or larger" without a correction; a no gives the chance a stated bound and any later foreshock detector a fair prior.
- **Done before:** not found. USGS authors say their forecasts "have only been evaluated for key sequences".
- **Fools us by:** magnitudes that flip "as large" on a tenth of a unit; a table whose productivity is merely low.

## K5. Does the plain magnitude law overestimate the largest earthquake still to come in an injection sequence? (S4-C1)

- **Published effect.** In-sample only: the plain law rejected for a tapered one in 18 of 38 sequences (Li, Im & Avouac 2026) [`single-study`]; an earlier study of 13 cases found the plain law adequate (search summary). `contested`. Bound route, threshold 0.5 magnitude units; the source of that threshold uses it for the opposite error.
- **Test.** Fit the plain law on the first part of a sequence, then ask whether the largest of the next part falls below its median: a sign test over sequences, exact if magnitudes are independent and complete.
- **Needs.** 23 sequences for 0.5 units, 70 for 0.25; a no says as much from 21 †.
- **Cases.** Missing: sequences *outside* the 38, with at least 100 events above completeness, chosen without looking at their largest. The paper kept 38 "out of over 100"; 29 of the 38 are field sequences.
- **Data.** Scattered in supplements; licences unchecked. **Use:** a safety-relevant published conclusion; a taper for an induced arm this project does not have.
- **Fools us by:** two magnitude scales; early small events missed.

## K6. Do aftershocks fall where earthquakes fell before, at the same distance? (S1-A)

- **Published effect.** Against the round kernel that ETAS assumes, for southern California only (Page & van der Elst 2022, abstract) **R** in part. On the test's own scale the size is unknown; the searcher guesses a share of 0.70 to 0.75.
- **Test.** One first aftershock per family, ranked against the past-seismicity map round its own circle: a sign test.
- **Needs.** 54 families at a share of 0.70, 134 at 0.625, 210 at 0.60 †.
- **Cases.** Missing: families whose first aftershock lies several location errors from the mainshock. Printed: 17,700 families in Japan, at most 296 with a mainshock of M ≥ 4.
- **Use:** this repository's ETAS and its challenger use round kernels. **Fools us by:** location errors that point the same way in the old map and the new event.

## The tool checks, kept apart

Kīlauea's 2018 collapses (one volcano, 62 collapses, every study on the same ones) and laboratory slip (published R² of 0.89 against 0.3 for a clock, but few freshly loaded runs in print) could show whether our tools see a real effect. Neither says anything about tectonic earthquakes. Both wait.

# DRAFT: the rule for a blind count of sequences for the aftershock table's chance of an equal or larger earthquake

Status: DRAFT

**A draft with open fields. Not a registration, not accepted, nothing counted, no earthquake read.** Written 2027-01-02 because the [plan](../_larger-aftershock-chance/plan.md) said that a draft follows if a test passes on SYNTHETIC worlds, and one did ([LARGER_AFTERSHOCK_CHANCE](../../docs/LARGER_AFTERSHOCK_CHANCE.md)). A first version was written while the judged run was still going and before its outcome was known; it would have been deleted on any other outcome.
**The advice on that page is not to run this.** The draft exists so that the owner can see exactly what a yes would start, and so that a later use, if one is named, does not begin from nothing.

The count reads a list of real earthquakes, so it needs the owner's yes. Before that it needs, in this order: the owner's sentence on the use, committed (who does what, at which factor); the open fields closed; and this rule frozen in a commit. It is step one of two. It settles only whether there are enough cases; it scores nothing. A test on what followed the cases would be a separate registration and a separate yes.

Fields marked **OPEN** must be closed before that commit, by somebody who has not looked at what followed any earthquake on the list. Whoever knows earthquakes knows the well-known sequences of these years without looking. So the first day and the zones are to be closed by a rule written down before a seismologist is asked, such as a published regionalisation taken whole; otherwise the choice is not blind, and the frozen rule must say so.

## 1. What the count answers

One word: **"enough"** or **"not enough"**. ADR-0118 (proposed) asks a blind count for four words: for a yes and for a no, with all cases and with the most pessimistic reading of independence. This program gives one word for two readings, independent sequences and a tie of one half, and is "not enough" if either would be. It leaves out the most pessimistic reading, which the search's page spells out as one case a zone: that test found a factor of 2 about one time in four at every size tried, and if all of the difference between sequences goes with the zone no test that holds found it in more than 65.0 % of made-up worlds at up to 1,000 cases. So that word was "not enough" at every size tried, and by ADR-0118 any "not enough" stops the candidate. **So this program's "enough" is weaker than that record's.** "Enough" means: with the cases that exist, as they lie in zones, regions and magnitudes, the zone-robust test T3 of the plan would say "too low" in at least four of five made-up outcomes if the table's chance were low by a factor of 2, both when sequences are independent and when half of their productivity goes with the zone. **It also takes for granted that zones are independent of each other.** Where they are not, the test says "too low" in 8 to 16 % of made-up worlds in which the table is right, and no number of cases mends that (the results page, § 8).
It is worked out from the cases alone. **The program never records, for a case, whether anything followed it, or how large that was.**

## 2. The list

- One catalogue, retrieved once, with its retrieval time and sha256 recorded in the approval. **OPEN:** which. Proposed: ComCat, as it stands on the day.
- Earthquakes of magnitude 6.0 or more with a moment magnitude (types `mww`, `mwc`, `mwb`, `mwr`, `mw`, in either case of letters), rounded to a tenth with halves upwards (5.95 reads 6.0). An earthquake of 6.0 or more of another type, or with no type, is **off the list**: it opens no case and blocks nothing. **OPEN:** whether it should block. Proposed: it should, since it is a real earthquake; the program as drafted does not do that.
- The kind of event is not read. **OPEN:** whether a row that is not an earthquake can carry a moment magnitude of 6 in the catalogue chosen; if so the rule must leave it out.
- The file begins at least three years before the first day on which a case may open, and is refused otherwise. Any row counts for that, listed or not, so it must be retrieved from some days earlier than three years before.
- Depth: a case is 50 km deep or less. Earthquakes down to 70 km block. Deeper ones are not on the list. Exactly 50 and exactly 70 are in.
- A row with a time, place, depth or magnitude that cannot be read refuses the whole file, and no row is named.

## 3. A case

Length of a rupture, in km: `L(M) = 10^(−2.44 + 0.59 M)` (Wells & Coppersmith 1994, subsurface rupture length, all slip types). Distance is between epicentres on the sphere.

A listed earthquake **opens a case** if all of these hold:

1. It is 50 km deep or less and its origin time is on or after the first day and more than ten days before the retrieval. **OPEN:** the first day. Proposed: 2016-03-22, the day after the date in the name of the table's file; the table's data end on 2015-01-01.
2. No listed earthquake lies before it within **three fault lengths of the larger of the two**, at least 5 km, and within the blocking time of that earlier earthquake: 90 days if it is under M 7, 365 days from M 7, 1,095 days from M 8. Exactly that many days still blocks.
3. It does not lie in a reserved area, and no listed earthquake within its own three fault lengths in the 90 days before or the ten days after lies in one. Reserved here: California, Nepal and Türkiye in all years of the list, by the project's region polygons (`data/regions/`). The ten days after are looked at for this one purpose, place only. The 90 days before add nothing, since such an earthquake already blocks the case under item 2.
4. No other listed earthquake has the same origin time to the second within three fault lengths of the larger of the two. Neither opens a case; both still block.

**Its region** is that of its epicentre in `TectonicRegimeTable.dat` of `opensha/opensha-oaf` (CC0-1.0, commit `287978f775f757f43da83e3bc6b7e4b621189c74`, sha256 `0d000db92492359dc77767020103e4f0e7f0f067f660ce79f1df68ff8dc30de6`), nearest grid point. The table's two "above slab" stable regions read as their generic rows, whose numbers are the same. **Its chance** is the plan's `p(region, printed magnitude)`, with a magnitude above 9.4 read as 9.4.

**Its zone. OPEN.** The worlds had 50 zones worth about 31 equal ones, and the test's pass holds only if zones are independent of each other. The number matters as much as the number of cases: with 10 zones and 1,000 cases the test found a factor of 2 in about a third of made-up worlds. Zones drawn twice too fine did little harm and four times too fine began to. Proposed: the 50 seismic regions of Flinn and Engdahl, from an openly licensed file that has still to be found and checked. Until then the program uses squares of 15 degrees, **a stand-in that nobody should count with**: a sequence near an edge has its neighbours in another square.

## 4. What the program may and may not do

It may read: origin time, latitude, longitude, depth, magnitude and magnitude type of every listed earthquake.

It prints one line, `enough` or `not enough`, and for a made-up catalogue the word `SYNTHETIC` before it. Nothing else goes to the screen or to a file: no number of cases, no number set aside or left out, no yearly totals, no list. The plan's rule spoke of earthquakes "set aside and counted"; here nothing is counted. An error prints a fixed sentence and never its own words, which could hold the size of a list. A number of cases beside public yearly totals would say how many earthquakes were blocked, and blocked earthquakes include the followers.

It refuses a file unless an approval is **committed** at `experiments/_larger-aftershock-chance/approval.json`, naming the approver, the date, the sha256 of this rule as committed, the sha256 of the file it is given and the sha256 of the program, and unless all three match. The approval also gives the retrieval time, which the program does not check against the rows.

**The approval and the frozen rule must reach `main` through a pull request of the owner's before any run.** The program cannot check that: it sees only the head of whatever is checked out, and the approver's name is free text. Its locks guard against an accident, not against intent. They are on the command line only, and the functions behind it can be imported and called. **This work creates no such file.** A made-up catalogue needs no approval and is drawn by the program itself from a seed.

**The program reads a real list only if the third line of this file says FROZEN in place of DRAFT, and no other line of the file names a status.** Any other spelling counts as a draft. It also refuses while the zones in its code are the stand-in of § 3, whatever is approved.

**What still leaks.** The one word bounds the number of cases roughly: on made-up catalogues it turned somewhere between about 370 and 870 cases. How long the program runs grows with the number of cases, so whoever runs it on a real list must not time it, or the program must first be changed to run for a fixed time. A case is dropped if an earthquake in a reserved area followed it within ten days, and that reaches the word. A follower blocks whatever comes after it in its reach, so followers lower the number of cases and reach the word that way too. And nothing but the need for a committed approval each time stops somebody from running variants of a list and comparing the words.

## 5. How "enough" is worked out

With the cases' zones, regions and magnitudes fixed, 1,000 tables of made-up outcomes are drawn from the table moved up by a factor of 2, as worlds F2 (independent) and G2 (tie one half) of the plan, each judged by T3 with its 999 draws at five ties. The seed is fixed in the program, with a stream for each of the two. "Enough" needs "too low" in at least 838 of 1,000 in both, which is 80 % and three standard errors. On three made-up catalogues the program took one to two processor minutes.

## 6. What happens next

| The word | Then |
|---|---|
| `not enough` | K4(a) stops. No second rule, no other threshold, no other first day |
| `enough` | Nothing is scored. A registration would have to be drafted for the test itself, with its own yes |

## 7. What the draft does not settle

- **The use.** The page advises against the count because nothing anybody does depends on the answer, and because a published count has largely given it. This rule does not change that.
- The rule selects earthquakes in places that were quiet at M 6 for 90 days or more, which is not the population the table was fitted to.
- Great earthquakes, location errors and a second shock measured worse than the first were not in the worlds the test passed on.
- The window is ten days from the origin, which no public forecast uses.
- Whether zones are independent of each other. No rule here can show it, and the test fails without it.

## 8. Open fields, in one place

| Field | Proposed | Who can close it |
|---|---|---|
| Catalogue | ComCat, as retrieved | the owner |
| First day | 2016-03-22 | the owner |
| Zones | Flinn–Engdahl seismic regions, file and licence to be found | a seismologist, then the owner |
| Whether an earthquake without a moment magnitude blocks | yes | a seismologist |
| Whether a row that is not an earthquake can be on the list | to be looked up for the catalogue chosen | a seismologist |
| The window | ten days from the origin, as the plan; or a week from thirty minutes, as issued | the owner, with the use |
| How the program is kept from being timed | run for a fixed time, or run unobserved | the owner |

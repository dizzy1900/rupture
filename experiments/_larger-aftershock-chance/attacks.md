# The two attacks on the plan, and what was changed

2027-01-02, before the [plan](plan.md) was committed. Two agents (model: opus) were given the first draft, the table module, the USGS source files, Page et al. (2016) and the record of the earlier search. Neither saw the other. Neither could write in the repository. **Both are the same kind of model as the author; their agreement is weak evidence.** The author recalculated every figure adopted below.

## A. The probability

What it ran: its own program for § 2, § 4 and § 5 of the draft, on seeds of its own. 4,000 repetitions a cell for the draft's T2 and T3, 180 to 1,150 for T1, T4 and the replacement. It did not simulate C, K, Z, E or the 1.41 and 3 worlds.

| # | Said to be | Finding | Answer |
|---|---|---|---|
| A1 | fatal | The draft's T3 (the zone statistic against Student's t) is skewed: "too high" in about 10 % of B100 and "too low" in 0.1 %; it fails its size mark on the side nobody asks about. T1 says "wrong" in 21 % of B50 and 39 % of B100 at 1,000 cases. T2 finds a factor of 2 in 23 to 26 %. T4 holds and finds G2 in 66 % at 500 and 75 % at 1,000. So the draft could only end in "not settled", through the choice of test. The same statistic calibrated by simulation from the table, with the largest p over ties of 0 to 1, held in its runs and found G2 in 83 % at 500 and 93 % at 1,000 | **Accepted.** T3 is replaced by that test. The plan says that the replacement was chosen knowing roughly how it would do |
| A2 | serious | World D counted rounding twice: the table was fitted to magnitudes printed in tenths, so the factor of 1.12 cancels. With D as drafted, a good test would break the 10 % cap at 1,000 cases for being powerful | **Accepted.** The 1.12 is withdrawn. D is now the table right in printed magnitudes, with each magnitude then moved by a tenth at random |
| A3 | serious | The selection correction used "equal or larger" where Page's rule says "larger", and hangs on the cut of the Gaussian at −0.5: 1.15, 1.23 and 1.44 for a subduction M 6.0 with the cut at −1.0, −0.8 and −0.5 | **Accepted.** Recalculated with strictly larger: 1.22 on average, 1.32 for a subduction M 6.0, 1.10 to 1.22 over the cut. "About 1.5" is no longer a line in § 7 |
| A4 | serious | The forecast that T4's power does not grow with the cases is wrong: what levels off is the total it must exceed, near 1.7 times the expected number. T4 reaches all of F2, about 80 % of G2 at best, under 70 % under a full tie. Under a full tie neither T4 nor the replacement found a factor of 2 in more than about 60 % | **Accepted.** The forecast is rewritten, G2full is added, and a pass is printed as holding for ties up to one half |
| A5 | serious | K was called right and holds the same chance neighbours that made K50 a nuisance world: about 4 % of the mean chance | **Accepted.** K is a nuisance world |
| A6 | serious | C was never tied to zones, and which weights T4 draws from in C was not said | **Accepted.** C50 is added as a right world; a test that draws uses the weights that go with its reference |
| A7 | serious | Six sentences could not be coded from the plan alone (D's lowest magnitude, K's rate, how the F and G shifts are made, fixed or random zone counts, how Z splits, the p-value's form) | **Accepted**, each as proposed |
| A8 | minor | The marks capped "too low" and not "too high"; the pooled mark lets a cautious cell pay for a loose one; two standard errors over about 36 looks fail an exact test too often; T2 can never say "too high" | **Accepted.** Marks are on "too low", "too high" is reported and named; three standard errors; the pooled mark is dropped |
| A9 | minor | Misdrawn zones are the real threat to every zone test and were only reported, on B50 alone, and first to be cut | **Accepted.** Z50 and Z100, as nuisance worlds, never cut |

Tried to break and held, by its report: the reference chances; that each case in B keeps the table's chance; that a full tie is the worst case for T4's tail in what it ran (numerical, not proved); the form of C; T2's exactness; the number of draws.

## B. The forecaster

What it read: the plan, Page et al. in full, the source files; on the web, Felzer et al. (2004) in full, a poster and part of a report by Christophersen & Smith, slides by Hardebeck, and summaries of USGS pages. Reasenberg (1999) and van der Elst et al. (2022) were refused to it. It opened no list of earthquakes.

| # | Said to be | Finding | Answer |
|---|---|---|---|
| B1 | fatal | A free full text of Felzer et al. (2004) exists, and it measured almost this: 0.0238 of potential mainshocks of M 5.6 or more, worldwide 1976 to 2001, were preceded within two days by a smaller one, against 0.0271 ± 0.0104 expected. The table gives 0.029 to 0.033 for that window. A factor of 2 would need about 6 % | **Accepted.** The author read pages 88 to 97 and recalculated 0.029 and 0.033. It heads § 2, and is one of the two reasons for the advice of § 7. The attacker's advice to stop before coding is **not followed**, for the reason given at the head of the plan |
| B2 | serious | More is published: Christophersen & Smith report foreshock probabilities below what aftershock models give; USGS says "about 5 %" in a week, and the table averages 4.8 % | **Accepted as the attacker's report.** The author did not read these; § 1 says so |
| B3 | serious | "Low by 1.3 to 1.5" is wrong in both parts (as A2 and A3), and the paper's own stack points the other way: a mean number of 0.047 for a subduction M 6.0, which a chance cannot exceed, against a printed 0.060 | **Accepted.** § 2 now says about 1.0 to 1.3 in either direction |
| B4 | fatal | No decision hangs on any of the three answers, at USGS or here | **Accepted.** § 7 fixes the advice, do not count, before any run |
| B5 | serious | The reading of the averaging is right, and the number tested is one nobody issues: the public forecast is for M 5 or more in the United States, from thirty minutes, for a day, a week, a month and a year | **Accepted.** § 2 calls it the software's prior and prints the issued windows beside it. The ten days stay, as the window of the question and of the table's selection |
| B6 | serious | With the success distance taken from the larger of the two, an unrelated M 8 570 km away is a success for an M 6: by rough arithmetic 18 to 28 % more successes, all towards "too low" | **Accepted.** A success lies within the case's own three fault lengths; the larger one's length is used for blocking only |
| B7 | serious | The rule selects another population than the table's: "any size" blocking; great earthquakes whose zones open cases for years; a follower 51 km deep; magnitudes of two kinds | **Accepted in part.** Longer blocking after M 7 and M 8, followers to 70 km, one magnitude family. "Any size" stays and is named as a limit. No world with great earthquakes or with a worse second magnitude is added; § 9 says so |
| B8 | serious | The mark at a factor of 2 does not match what is left to ask, 1.2 against 1.5, which 1,000 cases cannot tell apart | **Accepted.** § 7 says it. The mark stays at 2 because that was the question put |
| B9 | minor | A yes would be a fact about one table's tail, not about triggering; smaller magnitudes test the mechanism far better (Felzer et al., 101,680 Californian earthquakes, no kink) | **Accepted**, in § 7 |

Its three reasons to stop: the quantity has in effect been measured; no answer changes a decision; what is left cannot be resolved with 1,000 cases. Its one reason not to: no published check of this row of the 2016 table was found, and its M 6 value leans on the Gaussian's upper tail.

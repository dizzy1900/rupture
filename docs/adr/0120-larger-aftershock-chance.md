# ADR-0120: The aftershock table's chance of an equal or larger earthquake is read as the USGS software averages it; one zone-robust test of it passed on made-up worlds; the blind count is not asked for

- **Status:** proposed. It registers nothing, approves no reading of earthquakes and changes nothing in the aftershock service
- **Date:** 2027-01-02 (UTC)
- **Related:** [ADR-0118](0118-search-by-cases.md), whose nearest candidate K4(a) this follows through the first two steps of its decision item 9, and whose finding 4 it recalculates; [ADR-0114](0114-sequence-go-or-stop.md), whose rule about a named use decides the advice; [ADR-0104](0104-programme-order-by-power.md); [ADR-0111](0111-practice-worlds.md)
- **Results:** [LARGER_AFTERSHOCK_CHANCE](../LARGER_AFTERSHOCK_CHANCE.md), whose first page is for the owner
- **Plan and evidence:** [plan](../../experiments/_larger-aftershock-chance/plan.md), committed before the code and before any result; [the attacks on it](../../experiments/_larger-aftershock-chance/attacks.md); [evidence](../evidence/larger_aftershock_chance.json), [the reference figures](../evidence/larger_aftershock_reference.json); [the attacks on the result](../../experiments/_larger-aftershock-chance/result-attacks.md); [the draft of a counting rule](../../experiments/_drafts/larger-aftershock-count-rule.md)
- **Code:** `src/rupture/pipelines/larger_aftershock_chance.py` and `larger_aftershock_chance_judge.py`; `larger_aftershock_count.py`, which refuses every real list today
- **What has run:** SYNTHETIC worlds, and arithmetic on the committed table and on published values. **No earthquake row was read and no earthquake was counted**

## Context

The second search for an experiment that can be seen (ADR-0118) found none. Its nearest candidate, K4(a), was a check of the generic aftershock table of Page et al. (2016): is a first earthquake of M 6 or more followed within ten days by one as large or larger as often as the table implies? Its attacker listed what could end the candidate before anybody counts an earthquake: the reading of the table, the two papers in full, and a null on made-up worlds with productivity tied to zone and with the table's own selection. This record is that list, worked through.

## Finding

1. **The chance the USGS software computes is the one averaged over the spread between sequences**, read from its source (`opensha-oaf`, CC0-1.0) and not run. For a subduction M 6.0 and ten days from the origin it is 6.04 %, against 1.96 % at the table's mean productivity and 4.64 % at its most likely one. The readings lie further apart than the factor of 2 under test. Nobody issues the ten-day figure: the software issues a day, a week, a month and a year from the time of the forecast.
2. **A published count has largely answered the question.** Felzer et al. (2004) counted 0.0238 for two days on 1976 to 2001, where the table gives 0.029 to 0.033: about 0.7 to 0.8 of the table. A table low by 2 is contradicted there. The years after 2014, the days from two to ten and the split by region are not covered.
3. **The table's own selection makes its printed chance low by 1.22 on average** (1.32 for a subduction M 6.0), if its model is right: 1.14 or 1.10 with the Gaussian cut at −0.8 or −1.0. ADR-0118's finding 4 gave 1.44 for subduction; it had counted an equal earthquake as excluded, where the paper's rule excludes only a larger one. The paper's stacked fit bounds the chance from the other side. Together: about 1.0 to 1.3, model-dependent.
4. **Of four tests named beforehand, one passes on made-up worlds, judged once on held-back seeds:** a zone-robust statistic whose yardstick is drawn from the table's own weights at the least favourable of five ties (T3). It says "too low" in at most 2.6 % of any world where the table is right, and finds a table low by 2 in 88.5 % of worlds at 1,000 cases when half of the difference in productivity goes with the zone. At 500 cases that is 79.6 %, under the mark of 80 % by less than the simulation error.
5. **The test on the short list does not hold.** The exact test for a sum of independent coin tosses says "too low" in up to 17.4 % of worlds where the table is right and sequences of a zone are alike. One case a zone holds and finds a factor of 2 one time in four. The table's own worst case holds and reaches 68.8 %.
6. **The pass is narrow in three ways.** Under a full tie T3 finds a factor of 2 in 55.4 % at 1,000 cases. Against the printed chance it says "too low" in 34.0 % of worlds where only the selection of finding 3 is at work, so a "too low" would mean "low by more than about 1.2". And about 1,000 cases are needed where the paper's own rate suggests about 900 may exist; nobody has counted.
7. **No use for the answer was found.** Nothing this repository issues uses the chance, and no action was found that anybody takes at a factor of 2 and not below.

## Decision (proposed)

1. **The reading is named wherever the chance is quoted.** "The table's chance" of one or more aftershocks at or above a magnitude means the average over the table's spread, as the USGS software computes it, with its window and its start. A figure at the mean or the most likely productivity is called that.
2. **The blind count for K4(a) is not asked for**, by the rule of ADR-0114. The draft of its rule stays a draft and its program refuses every real list. What reopens it is a use named by the owner and committed first; the factor that use needs then sets the pass mark.
3. **A test that is exact only if cases are independent is not the test of a claim about sequences.** It is run beside a test that is robust to zones, and the robust one decides. This adds to ADR-0118's decision item 1.
4. **If a count of this kind is ever made**, it uses T3 or a test shown to do as well on the same worlds, for ties up to one half and said so; it states whether its reference is the printed or the corrected chance; and a "too low" is reported as "low by more than about 1.2" unless a world shows more.
5. **The counting program prints one word where ADR-0118's item 7 asks for four.** It says "enough" only if the test would find a factor of 2 four times in five both with independent sequences and with a tie of one half. Under the most pessimistic reading of independence, a full tie, no number of cases tried was enough, so that word is known without counting: "not enough".
6. **The USGS map of tectonic regions is kept here** (`data/reference/oaf_tectonic_regime/`, CC0-1.0, no earthquake in it) with its provenance. That it puts central Nepal in another region than the service chooses by judgement is recorded in AFTERSHOCK and not acted on.

## Consequences

- K4(a) joins the candidates that wait for a use. The search of ADR-0118 has no candidate under way. K4(b), the split between regions, was not looked at.
- AFTERSHOCK § 8 gains the three readings and the note on Nepal. The service is unchanged.
- A later candidate whose cases are sequences can start from these worlds and this test.

## Alternatives

- **Ask for the blind count now.** The test passed, and the count is cheap and blind. Not advised: no use is named, a published count has largely answered, and the likely answer, between 1.0 and 1.3, could not be read from 1,000 cases. It remains the owner's to ask for.
- **Call it a stop.** By the plan's marks it is a pass, and it is reported as one. The advice not to count was fixed in the plan before any run and does not rest on the simulations.
- **Judge a pass under a full tie.** Then nothing passes at any size tried, and the answer is "not enough" without counting. The plan fixed one half beforehand; the page gives both.

## Limits

The worlds are the table's own model: no cascades, no swarms, place as a cell, zones made up. T3 was chosen after the plan's attacker had simulated it on seeds of its own. The reading of the software rests on its source, which was not run. Page's electronic supplement and the last page of Felzer's reference list were not read. All agents are the same kind of model as the author, and no seismologist or statistician has read this.

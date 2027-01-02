# ADR-0118: A review counts independent cases first; what this adds to the rule of ADR-0104, and what a blind count is

- **Status:** proposed. It registers nothing, approves no reading of earthquakes and accepts no experiment
- **Date:** 2027-01-02 (UTC)
- **Related:** [ADR-0104](0104-programme-order-by-power.md), which this adds to and does not rewrite; [ADR-0114](0114-sequence-go-or-stop.md), whose rule about a named use it carries into the search for experiments
- **Results:** [WHERE_IT_CAN_BE_SEEN](../WHERE_IT_CAN_BE_SEEN.md), whose first page is for the owner
- **Plan and records:** [plan](../../experiments/_where-it-can-be-seen/plan.md) and [what was closed](../../experiments/_where-it-can-be-seen/closed.md), committed before any search; the [search](../../experiments/_where-it-can-be-seen/search.md), the [candidates](../../experiments/_where-it-can-be-seen/candidates.md), the [checks](../../experiments/_where-it-can-be-seen/checks.md), the [short list](../../experiments/_where-it-can-be-seen/shortlist.md) and the [judging](../../experiments/_where-it-can-be-seen/judging.md)
- **Code:** `docs/evidence/where_it_can_be_seen_power.py`, its [output](../evidence/where_it_can_be_seen_power.json), and a second agent's own [program and output](../../experiments/_where-it-can-be-seen/recount/)
- **What has run:** arithmetic on published values and on the committed aftershock table. **No earthquake row was read and no earthquake was counted**

## Context

ADR-0104 ordered the programme by power and found that none of its own lines could give a clear answer on real earthquakes. Its review said of itself that it was timid, and it started from the project's ideas. A second search was made from the other end: where are there many independent cases and a test that can be trusted, whoever's idea it is?

## Finding

1. **No experiment that could be a go was found**, among 29 candidates from six searches that did not see each other. Six were argued over; none meets the seven conditions fixed beforehand, and none is one change away.
2. **The same thing is missing in all six: a count of independent cases in print.** The search was forbidden to count earthquakes, so every count came back "missing" and none was counted as "too few", though what is printed for K2 and K3 points that way. For K1 and K4, printed figures of events or of earlier years suggest the cases may be enough.
3. **The nearest by the judge's scores** is a check of the standard generic aftershock table on sequences after its fitting period: does an equal or larger earthquake follow a first M ≥ 6 within ten days as often as the table implies? After the attack four of its seven conditions are open: the cases are not independent within a tectonic zone, the count is missing, the use is not settled, and it repeats a published global result. The order is not firm, because only this candidate was attacked.
4. **The table is probably low by its own construction; by how much is not known.** It was fitted to mainshocks with no larger earthquake in the ten days after. If its spread of productivity describes the sequences that were kept, the chance before that selection is higher by a factor of 1.44 (subduction), 1.49 (shallow continental) and 1.16 (oceanic boundary). Not a simulation, and it depends strongly on where the table's range of productivity is cut off: 0.3 lower or higher gives 1.23 or 1.89 in subduction zones.
5. **A second program is worth its cost.** Written without sight of the first, it found three wrong figures in it (545, 3,176 and 1,143 for 392, 1,859 and 1,084). The mark that asked for agreement failed and is reported so.

## Decision (proposed)

These add to ADR-0104's rule for any later review or search. Its formulas, its threshold and its list of what to stop are unchanged.

1. **Cases first.** A candidate's record gives the number of independent cases with its source before any power figure. All earthquakes of one sequence, swarm or injection episode are one case; calendar windows are not cases. A count that is not in print is written "missing", and the candidate is then at best a wait.
2. **The effect is shrunk before sizing**: to the lower end of its printed interval or to half its excess over the opponent, whichever is smaller. The best case can rule a candidate out and cannot make it a go.
3. **A no must say something.** The size must let a no rule out the published effect, or the named threshold, four times in five.
4. **A bound can be the aim**, where nothing is published over the strongest plain opponent, if a use names the size worth knowing about and the reason for that size does not come from the data to be tested.
5. **The use is written before the size is known** to whoever writes it. A use supplied afterwards is "not settled" and waits for the owner's word.
6. **A second program recalculates every figure that decides a verdict**, written by someone who has not seen the first. Disagreement is a failed mark and is reported as one, also after it is mended.
7. **A blind count is a defined step, and each one needs the owner's yes**, because it reads real earthquake rows:
   - the rule is committed first: region, magnitude type and threshold, depth, what opens a case, the reference and its reading, the reserved regions left out, and the power figures it will be held against, recalculated by a second program;
   - it is preceded by whatever can end the candidate without touching an earthquake, above all its null on SYNTHETIC catalogues;
   - it prints one word, "enough" or "not enough", for each of four questions: for a yes and for a no, with all cases and with the most pessimistic reading of independence;
   - it prints no count, no row, and nothing about what followed any case;
   - any "not enough" stops the candidate, with no second rule.
8. **A review does not end on "count missing" twice for the same candidate.** Either a blind count is asked for, or the candidate is closed until a count is printed.
9. **For the nearest candidate of this search** the order is: fix the reading of the reference and read the two papers in full; the null on SYNTHETIC catalogues with productivity tied to zone and the table's own selection; the owner's sentence on the use; the blind count last. Nothing of this is approved by this record.

## Consequences

- No experiment on real earthquakes is proposed today. The answer of ADR-0104 stands, now for a search built the other way as well.
- A later search may ask for a blind count and need not return "missing" for want of permission to count.
- The six candidates and what would bring each back are recorded, so that a later search need not find them again.

## Alternatives

- **Call the nearest candidate a go.** Not supported: four of its seven conditions are open after the attack.
- **Let the search count.** It would have answered condition 3 for several candidates. It was outside this task's limits, and a count made while candidates are still being chosen can steer the choice; the blind count is the form of it that cannot.
- **Stop searching.** Nothing found in two searches is not nothing to find. Both were made by one kind of model reading abstracts and open copies.

## Limits

Sixty-four sources could not be opened in the search; two figures among them, which decide the second-nearest candidate, were read later in review and are as quoted. The scores are one agent's judgement, and all agents are the same kind of model as the author. The arithmetic of finding 4 assumes that the table's own model is right; it was recalculated in review and not by the second program. No seismologist or statistician has read this.

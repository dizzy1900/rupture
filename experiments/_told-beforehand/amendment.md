# The one amendment: cuts for the time, before the first judged seed

**SYNTHETIC catalogues only.** Committed after the freeze (`d61a391`), after the sealed worlds were opened and checked, and after the rehearsal, which wrote processor times and nothing else ([rehearsal.json](rehearsal.json)). **No judged seed has been drawn and no score of any entrant on a judged or rehearsed catalogue has been looked at.** It cuts by the list of [the plan](plan.md) § 11, in that list's order, and changes nothing else. There will be no second amendment.

## Why

The ceiling is 4 processor hours in all. Design, the attack on the code, both tries of the checks, the sealed worlds and the rehearsal have used 1.62 ([design.md](design.md) § 5 says why that is more than planned). Kept back: about a quarter of an hour for the agents who attack the result, and the time to combine and test. **About 2.0 hours are left for the judged run**, where the plan had 2.3.

Rehearsed processor seconds a catalogue (one catalogue in each of the 55 cells): the model 1.5 to 1.8; all rivals together 1.3 at 125 events, 1.6 at 500, 2.5 at 1,000 and 5.1 at 2,000, most of it the fifth model at the large sizes; the four switched-off runs 2.2 to 2.7; `told-still` 1.0 to 1.1.

| | processor hours |
|---|---|
| the plan as it stands | 3.3 |
| after cuts 1 and 2 | 3.0 |
| after cut 3 | 2.7 |
| after cut 4 | 2.5 |
| after cut 5 | 2.2 |
| **after cut 6** | **1.9** |

## The cuts, all six

1. The fifth model runs at 125, 250 and 500 events only.
2. `adaptive-prior` is dropped.
3. The switched-off runs and `told-still` run on the first 20 catalogues of a cell.
4. The switched-off runs are made at 125 and 500 events only.
5. At 125, 250 and 500 events: 80 catalogues in *home*, 50 in each practice world, 40 in each world outside the range. (30 at 1,000 and 2,000 events, as planned.)
6. 1,000 and 2,000 events are left out in the six worlds outside the range. **Answer 2 therefore speaks of eighteen cells, not thirty**, and nothing is said about being told wrong with 1,000 events or more.

That leaves **1860 catalogues in 43 cells** where the plan had 2,580 in 55. With 20 catalogues the switched-off runs get no verdict by the plan's own rule (under 30): a part's worth is given as description only.

## The stopping rule

The run goes index by index over all cells, so that whatever is stopped leaves every cell with the same first catalogues. It stops at the plan's 2.4 hours, **or when the ledger of this whole study reaches 3.7 hours, whichever is first**; what is then missing is the last catalogues of *home* first, and the result says "cut short".

## What this amendment is tied to

- Hash B, the code that feeds and scores, as frozen: `332c9f27fec22c051a395784f9cba2fac87e147779fe386f47b5ab9cd15163ec`
- Hash C, the opened sealed worlds, their references and these cuts: `4b234d189cbf4331c901c0dc3f5d638e1af1da66ede31d2c5510171ba31b7997`
- Hash A, the model, unchanged since the freeze: `35f3dd6193ab61f5156aedf73f2b85c86b80550a05ae239d2593cc2240d95777`

The run refuses to start unless this file, at the commit it runs from, names the hashes B and C of the files it finds.

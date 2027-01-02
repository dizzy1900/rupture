# ADR-0115: With independent magnitudes the published gain for a parent-dependent law did not come out in plain invented catalogues and came out seldom in sequence-rich ones, with or without the law planted; the study carries no verdict, and a real test sets its threshold from its own null

- **Status:** proposed. It registers nothing and approves no reading of earthquakes
- **Date:** 2027-01-01 (UTC)
- **Related:** [ADR-0082](0082-inference-under-clustering.md) (spreads over invented catalogues are not intervals for real data), [ADR-0064](0064-data-vintage-and-the-second-clock.md) (record vintage), [ADR-0056](0056-preregistration-by-git-ancestry.md) (untouched), [ADR-0112](0112-traffic-light-null.md) (a sibling null study)
- **Results:** [MAGNITUDE_DEPENDENCE_NULL](../MAGNITUDE_DEPENDENCE_NULL.md), whose first page is for the owner
- **Plan and evidence:** [plan](../../experiments/_magnitude-dependence-null/plan.md), committed before the code after two attacks on it; [amendment 1](../../experiments/_magnitude-dependence-null/amendment-1.md) and [amendment 2](../../experiments/_magnitude-dependence-null/amendment-2.md), both before any judged catalogue; [`magnitude_dependence_null.json`](../evidence/magnitude_dependence_null.json); [the recount](../../experiments/_magnitude-dependence-null/recount.json)
- **Code:** `src/rupture/pipelines/magnitude_dependence_{worlds,null,null_judge}.py`. No command, gate, dependency or CI job
- **What has run:** SYNTHETIC catalogues, 256 of each of sixteen worlds, 1.28 processor hours. **No earthquake row was read**

## Context

Sornette & Petrillo (2026) [`contested`, `preprint`] report that an aftershock's magnitude depends on its mother's, with a corner at the mother's magnitude: 24.84 ± 10.46 nats over a smooth rival on 9,568 Southern Californian earthquakes, a contrast of 0.389, and smaller gains after stricter cuts. A talk abstract (Zhuang and others [`unverified`]) reports none once missing events are controlled, and gives no size. The programme review put the claim on "wait" and asked what missing early aftershocks, magnitude error and a patchy b-value would give without any dependence. Nobody had measured that in one design, as far as we could read.

## Finding

**Our version of the procedure or of the worlds is not the authors'**: in our plain world with the dependence planted, 235 of 256 catalogues passed their yardstick of 8.12 nats, where they report 64 of 64 of theirs. The shares found here may understate what their procedure would give.

The plan's marks were not all met: **K3 failed, so by the plan there is no verdict** and what follows is description of invented worlds. In worlds with no dependence by construction the mean fitted slope of the smooth law was +0.011 ± 0.002 where the mark asked for 0. A look afterwards, at one of the five failing places and on other catalogues, traced about two thirds of it to the local b-values as we estimate them, a step the source does not print in full; a slope of +0.003 is left unexplained. Both offsets are under a tenth of the published values and of the opposite sign.

With fitted parents, as published, over 256 invented catalogues of each world (several worlds are the same drawn catalogues seen differently, so the counts below are not all independent):

1. **Independent magnitudes gave a mean gain within 1.5 nats of zero** in nine of ten null worlds (−5.7 in the harshest), with a spread over catalogues of 2 to 3 nats in the plain worlds and about 5 to 19 in the sequence-rich ones.
2. **The published primary gain, 24.84 nats, came out in 0 of 256 catalogues in each of six plain null worlds** (so up to 1.2 % in any one is not excluded) and in 12 of 256 with the law planted. **In four sequence-rich null worlds it came out in 3, 4, 0 and 1 of about 256, and as seldom with the law planted (4, 1 and 3).** No null catalogue had a contrast at or above the published 0.389; 109 of 256 and 69 of 255 planted ones did.
3. **After the dynamic cut, 16.00 nats came out in 0 of 256 in each plain null world and in 2 to 6 of about 256 sequence-rich ones** (111 of 256 and 10 of 255 with the law planted); together with the contrast in no null catalogue, against 60 of 256 and 6 to 13 of about 256 planted ones. After the rate caps, whose rule we guessed, and in the forward period, 7.55 to 8.82 nats came out in up to 11 of 256 sequence-rich null catalogues where the cap acts, the largest of 47 pairs looked at; with the law planted, 7.55 and 8.25 came out in 125 and 110 of 255 and 8.82 in 34 of 255. The authors print no null after a cut.
4. **The printed error understates the scatter of a null gain by a factor of 1.5 to 3.8.** Used as a 5 % test over the whole scored span, which is our use of it, it fired in 13 of 256 catalogues where nothing was wrong and sequences were few, in 32 of 256 with a b-value in patches, and in 35 of 256 with large sequences and nothing wrong.
5. **Missing early aftershocks: not tested at a realistic exposure.** At the lower exposure reached, and where sequences are large, they moved the smooth law up to about level with plain laws and took from the corner law's gain.
6. **A planted dependence of the published size was found** (above 95 in 100 of matched nulls) in 251 of 256 plain catalogues, and in 76 of 255, 41 of 256 and 130 of 256 sequence-rich ones, counts that run from 2 to 70 in 100 on resampling. The authors' cuts lost almost none and found more. By extrapolation, for a test with no cut, four chances in five need about 3,400 scored earthquakes in the plain world (2,900 to 4,200 on resampling) and about 28,700, 35,700 and 210,200 in the three sequence-rich ones (20,000 to 650,000 over their ranges).

## Decision proposed

1. The claim stays **contested** and the programme review's row stays **wait**. Rupture does not say the published result is an artefact of missing events, and does not say it is established.
2. If Rupture quotes figures of this study beside the published gain, it quotes the null and the planted shares together, names the worlds as invented and ours, and says that the study carries no verdict and that its version of the procedure or of the worlds is not the authors'.
3. A later plan to test this law on real data **must take its threshold from invented catalogues of its own**, with independent magnitudes, built before the real ones are scored, and must justify there how they are matched to the region; it does not use the printed error as its test. This study did not reach the published first-hour share with aftershocks missing, so such a plan says what it does if the match fails.
4. Such a plan **considers judging the gain together with the contrast under the dynamic threshold**, which separated planted from null worlds most clearly here, and simulates the power of whatever it judges before registration. That power was not measured here.
5. Nobody who has read the published Californian totals, which includes every agent of this study and every reader of its page, chooses the rules of a test on Californian events from 1998 on.
6. A mark that fails is reported as failed. This study's K3 is not restated after the fact; a repeat, if the owner wants one, is a new plan in a new folder with new catalogues, and comes before any plan for real data that would lean on this program.

## Consequences

- No gate, dependency, CI job, registration, command or real-data runner changes. Three pipeline modules and four test files are added; they read no catalogue.
- The programme review's row keeps its older "1,500 to about 5,000 independent events", marked as a rule of 4 nats with no scatter, and points to this study's extrapolated figures beside it. If this ADR is not accepted that pointer and the dated notes can be removed; nothing else depends on it.
- The question about missing early aftershocks at the published exposure stays open. Answering it needs a new design of the sequence-rich worlds.

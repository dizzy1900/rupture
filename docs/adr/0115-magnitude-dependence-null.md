# ADR-0115: With independent magnitudes the published gain for a parent-dependent law was not found in plain invented catalogues and was rare in sequence-rich ones; the study carries no verdict, and a real test sets its threshold from its own null

- **Status:** proposed. It registers nothing and approves no reading of earthquakes
- **Date:** 2027-01-01 (UTC)
- **Related:** [ADR-0082](0082-inference-under-clustering.md) (spreads over invented catalogues are not intervals for real data), [ADR-0064](0064-record-vintage.md) (record vintage), [ADR-0056](0056-preregistration-by-git-ancestry.md) (untouched), [ADR-0112](0112-traffic-light-null.md) (a sibling null study)
- **Results:** [MAGNITUDE_DEPENDENCE_NULL](../MAGNITUDE_DEPENDENCE_NULL.md), whose first page is for the owner
- **Plan and evidence:** [plan](../../experiments/_magnitude-dependence-null/plan.md), committed before the code after two attacks on it; [amendment 1](../../experiments/_magnitude-dependence-null/amendment-1.md) and [amendment 2](../../experiments/_magnitude-dependence-null/amendment-2.md), both before any judged catalogue; [`magnitude_dependence_null.json`](../evidence/magnitude_dependence_null.json); [the recount](../../experiments/_magnitude-dependence-null/recount.json)
- **Code:** `src/rupture/pipelines/magnitude_dependence_{worlds,null,null_judge}.py`. No command, gate, dependency or CI job
- **What has run:** SYNTHETIC catalogues, 256 of each of sixteen worlds, 1.28 processor hours. **No earthquake row was read**

## Context

Sornette & Petrillo (2026) [`contested`, `preprint`] report that an aftershock's magnitude depends on its mother's, with a corner at the mother's magnitude: 24.84 ± 10.46 nats over a smooth rival on 9,568 Southern Californian earthquakes, a contrast of 0.389, and smaller gains after stricter cuts. A talk abstract (Zhuang and others [`unverified`]) reports none once missing events are controlled, and gives no size. The programme review put the claim on "wait" and asked what missing early aftershocks, magnitude error and a patchy b-value would give without any dependence. Nobody had measured that in one design, as far as we could read.

## Finding

The plan's marks were not all met: **K3 failed, so by the plan there is no verdict** and what follows is description. In worlds with no dependence by construction the mean fitted slope of the smooth law was +0.011 ± 0.002 where the mark asked for 0. A look afterwards, on other catalogues, traced about two thirds of it to the procedure's local b-values; it is under a tenth of the published slope and of the opposite sign.

With fitted parents, as published, over 256 invented catalogues of each world:

1. **Independent magnitudes gave a mean gain within 1.5 nats of zero** in nine of ten null worlds (−5.7 in the harshest), with a spread over catalogues of 2 to 3 nats where large sequences are few and 5 to 19 where they are many.
2. **The published primary gain was not found in 1,536 catalogues of six plain null worlds and was reached in 8 of 1,019 of four sequence-rich ones.** With its contrast and the losses of the moved corner as well, in none, for any published figure.
3. **The figures published after the rate caps and in the forward period (7.5 to 8.8 nats) were reached in up to 11 of 256** null catalogues with large sequences, where the authors' nulls suggest 1 in 100.
4. **The printed error understates the scatter of a null gain by a factor of 1.5 to 3.8.** Used as a 5 % test it fired in 13 of 256 catalogues where nothing was wrong and sequences were few, in 32 of 256 with a b-value in patches, and in 35 of 256 with large sequences and nothing wrong.
5. **Missing early aftershocks favoured the smooth law, not the corner**, at an exposure below the published one: not tested at a realistic exposure.
6. **A planted dependence of the published size was found** in 251 of 256 plain catalogues and in 76 of 255 sequence-rich ones; the authors' cuts lost almost none and found more. By extrapolation, four chances in five need about 3,400 scored earthquakes in a plain catalogue and about 28,700 to 35,700 in a sequence-rich one without a cut.
7. Our program found fewer planted catalogues above the authors' yardstick than theirs did (235 of 256 against 64 of 64): it is not their program.

## Decision proposed

1. The claim stays **contested** and the programme review's row stays **wait**. Rupture does not say the published result is an artefact of missing events, and does not say it is established.
2. When Rupture quotes the published gain it quotes beside it what independent magnitudes gave here, and that this study carries no verdict.
3. A later test of this law on real data **takes its threshold from invented catalogues of its own**, with independent magnitudes, matched to the region on the count of scored earthquakes and on the share in the first hour after larger events, and built before the real ones are scored. It does not use the printed error as its test.
4. Such a test judges **the gain, the contrast and the losses of the moved corner together**, under the dynamic threshold, and states how many large sequences its catalogue holds.
5. Nobody who has read the published Californian totals, which includes every agent of this study and every reader of its page, chooses the rules of a test on Californian events from 1998 on.
6. A mark that fails is reported as failed. This study's K3 is not restated after the fact; a repeat, if the owner wants one, is a new plan in a new folder with new catalogues.

## Consequences

- No gate, dependency, CI job, registration, command or real-data runner changes. Three pipeline modules and three test files are added; they read no catalogue.
- The programme review's "1,500 to about 5,000 independent events" is replaced by the figures of finding 6, with the condition they depend on.
- The question about missing early aftershocks at the published exposure stays open. Answering it needs a new design of the sequence-rich worlds.
- If this ADR is not accepted, nothing in the repository depends on it: the page and the evidence stand as a record of what ran.

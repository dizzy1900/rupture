# Questions for outside experts

**Written 2026-12-31. Nobody has been contacted. No expert has read any of this.** Each brief stands alone: one to two pages, no knowledge of this repository needed.
Start with [for the owner](for-the-owner.md): whom to look for, in what order, and a message to adapt.

| Brief | For | Question | What an answer unlocks |
|---|---|---|---|
| [1](1-statistician-interval.md) | statistician | Is there a useful interval for a mean when counts come in heavy-tailed clusters and there are 55 of them, and which assumption can be defended? | One of several obstacles to judging comparisons, or the end of the search. With a [synthetic example](example/README.md) to try |
| [2](2-statistician-what-to-claim.md) | statistician | If not, is a claim about a bounded score worth making? | Whether to propose `WINDOW-BET` (ADR-0099) to the owner, or drop it |
| [3](3-seismologist-waveform-index.md) | seismologist | Can the 45-minute waveform index be repeated, and is it more than an aftershock count? | The one line in seismology that could lead to a test on real earthquakes |
| [4](4-geodesist-second-gnss-solution.md) | geodesist | Which GNSS solution can an earthquake not leak into? | Which second solution to build, one step towards any verdict in track T4 |
| [5](5-geodesist-tilt-or-strain.md) | geodesist | Would tilt, strain or pressure settle it sooner? | Possibly the wait of 6 to 8 years |
| [6](6-seismologist-corner-magnitude.md) | seismologist | Which corner magnitude for the East Anatolian Fault and the Himalaya? | Two values in ADR-0080 |

Tags such as [`single-study`] are those of [RESEARCH_LANDSCAPE](../RESEARCH_LANDSCAPE.md) § 1.1: `established` (reproduced or in use for years), `widely-used`, `single-study` (one group, not repeated), `contested` (challenged in print), `negative-result`, `preprint`.
They are our tags, given after a short search for each brief on one day.

## Questions that need no expert

We went through HANDOVER, ROADMAP, PROGRAMME_REVIEW, INFERENCE_DESIGN, both forecaster designs, GNSS_PRECURSOR_PROTOCOL, DETECTABILITY, SLOW_SLIP_FEASIBILITY and the proposed ADRs. Three agents did it, one a field, mostly by searching and then reading what matched, so a question worded differently may be missing.
**These answers are proposals. They change no ADR and no rule.**

### Settled, or mostly so, by the evidence or by simple reasoning

| Question | Answer |
|---|---|
| Does the receiver filter of the Nevada positions carry an earthquake backwards? (T4, G7) | Probably not through the position itself (our arithmetic: 17 m of freedom between epochs against 1 cm of precision). Ambiguities are open, and brief 4 asks. **The satellite clocks can**: about 2 mm before Tohoku (Freymueller et al. 2026, abstract) |
| Are T4's event rules, gap rule and looks right? (G3, G9 to G11) | Keep the no-gap rule for now: 10 % gaps without screening gave up to 12 % false alarms at a nominal 5 % (one quiet year). Whether screening single epochs repairs that is a computation on quiet data, not done. The 90 days and 500 km are conventions, so report how the result depends on them. The rest is for a statistician or the owner |
| Must a geodesist check all 16 limits before ADR-0076 is accepted? | No verdict rests on it, and its one use is an invented fault. The points that matter are in brief 4. It could be accepted as a tool with stated limits. The owner decides |
| Can 3 to 5 slow-slip cycles decide T7? | By no rule. 29 to 46 episodes are needed |
| May condition (2) of the T5 design ask a model to be no worse on up to 18 comparisons with no tolerance? | No. Equally good models would often fail (0.1 to 91 % pass, by assumption). The usual form declares a margin beforehand and makes one pooled comparison |
| Are floors of 2 km and 0.1 km² right for the first fit? (ADR-0097) | They stop a score from growing without limit; they are not measurements. Run the fit at other values too. Ask somebody only if `d` is ever read as a distance |
| Is 1976 to 1994 incomplete at the published thresholds in Nepal and Türkiye? | Yes, by our own counts. *Why* the mid-1990s changed is a real question, but the answer would change little now |

### Answered in the literature

| Question | Answer |
|---|---|
| Is there an interval for a mean with no assumption on the tail? | Not a two-sided one, nor an upper limit (Bahadur & Savage 1956; Romano 2004) [`established`]. A lower limit for a mean of counts, yes. Brief 1 asks what to assume for the rest |
| Why is a correct model rejected 23 % of the time on schedules known to hold a very large earthquake? (stage 2, `DOM-T`) | It is what conditioning on the outcome does, not a fault of the test. If a schedule was chosen because of the event, the reference must be chosen by the same rule: simulate whole schedules and keep those that meet it. Climate attribution has the same problem (Miralles & Davison 2023 [`single-study`; abstract only]). The hard part is to write down honestly how each period was chosen |
| Does fitting the parameters distort the tests? | For "the forecast as issued is right", no. For "the model is right", yes, and the usual remedy is to simulate and refit. How much is a computation, not an opinion |
| Does a round aftershock kernel bias the exponent alpha? | Yes, downwards (Hainzl et al. 2008), and missing events disturb it too. Do not read alpha as physics |
| Is foreshock acceleration a warning sign? | One study suggests hardly: 9 of 240 large earthquakes against 144 of 7,200 ordinary ones (Koyama & Nishikawa 2025 [`single-study`, `preprint`]). It counts only magnitude 4.5 and above, so smaller foreshocks stay open |

### For the owner, not for an expert

| Question | Our suggestion |
|---|---|
| What does "doubled clustering" mean for a full ETAS law? (HANDOVER item 12) | It names an alternative for a test, so no fact about the Earth decides it. Take the definition by effect that INFERENCE_DESIGN § 7 proposes, call it "doubled excess dispersion", and print the factor (1.24 and 1.29) |
| Does a forecaster who quits the ledger early count as having lost? Are 8 wins of 9 too strict? (ADR-0081) | Quitting cannot create a false claim, but "undecided" hides a likely loss. Print "stopped by the operator before the look; counts as not supported"; built as a choice in ADR-0116. At even odds 8 or more of 9 has a chance of 2.0 % and 7 or more 9.0 %, so with a budget of 3.04 % eight is forced |
| Which background law? | Decided on 2026-12-31 |

### Real questions, but too early

| Question | Why not now |
|---|---|
| How far from the hypocentre, and with what growth in time, should slow slip still count as a precursor? May a station 25 km away be used, and may positions in an older reference frame be mixed with newer ones? (T4: G2, G4, G5, G8) | They matter for what a "no precursor" would mean, but only once a second solution exists. A willing reader of brief 4 could be asked next |
| Which model of missing events should be the reference for T5? (ADR-0073, 0078) | Pull requests 57 and 59 are testing two answers on synthetic catalogues. Ask when they are done. Do not call ETAS-I the stronger reference until then |
| How should T4's false-alarm rate be built from quiet years? | The years of noise it needs have not been downloaded. Ask with brief 4's answer in hand |
| What is one slow-slip patch in Cascadia? (T7); do foreshocks go with slow slip? (T6) | Both tracks are proposed for stopping as forecasts |
| Which network changes explain the mid-1990s? | See above; useful before a new baseline is adopted |

## Corrections this search brought

Each now has a dated note in the document it concerns.

- [PROGRAMME_REVIEW](../PROGRAMME_REVIEW.md) § 7 said no peer-reviewed new test of the two-hour GNSS signal was found. There are at least two: Wang et al. (2026), one earthquake, and Zhang et al. (2026, doi 10.1016/j.eqs.2025.11.004), 15 in China [both `single-study`, `negative-result`; the second from its abstract].
- [ADR-0080](../adr/0080-magnitude-tail-declared-corner.md) did not say that its "convergent" label comes from a 20-degree rule, nor that the same authors later assigned classes by strain rate. Brief 6 does.
- [GNSS_PRECURSOR_PROTOCOL](../GNSS_PRECURSOR_PROTOCOL.md) § 4.4 asked only for a solution that stops at the origin. The papers in brief 4 suggest it should also ask for continuous processing across midnight and for a list of displaced reference stations.

## How the briefs were tested

**By AI agents, never by an expert. None of this is a review of the science.**

- *Six cold reads.* One agent a brief, given only the brief and no access to the repository, had to say what is asked, what it would need, and begin an answer. All six could. They listed what they could not follow, and the briefs were changed.
- *Two hostile readings* by agents that wrote nothing: one checked the numbers against their sources, one tried to break the arguments. Every finding was accepted, in whole or in part.
- *A last check* of the corrected text by another agent, which derived the two bounds of brief 1 itself and found them right. It found eight smaller errors, all fixed; nobody has read the text since.

What changed most:

| Finding | Change |
|---|---|
| A lower limit for a mean of counts needs no assumption about the tail, so "impossible" was half wrong | Brief 1 now gives that limit, and an upper one under a declared variance. **We found the pair late, outside any plan. It passes our synthetic test and is weak when events are few. It is not adopted, and changes no rule** |
| "A correct forecast is not punished" was false for votes averaged by window | Brief 2 withdraws it and shows an example in which the method picks the wrong forecast almost every time |
| Briefs 1, 2, 3 and 4 promised more than an answer could bring | They now say what would still be missing |
| Brief 3 can be answered only with the paper, and the supplement may answer part of it | The [owner page](for-the-owner.md) says to read the supplement first |
| Some papers were cited too simply (the largest Himalayan earthquake, a 1989 strain record, satellite clocks before Tohoku) | Corrected in briefs 4, 5 and 6 |

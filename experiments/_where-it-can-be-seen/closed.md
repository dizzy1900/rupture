# What is closed or parked, and why

Written 2027-01-02 with the [plan](plan.md), before any search, from the committed documents only: [PROGRAMME_REVIEW](../../docs/PROGRAMME_REVIEW.md) with its dated notes, [ADR-0104](../../docs/adr/0104-programme-order-by-power.md), [HANDOVER](../../docs/HANDOVER.md), [ROADMAP](../../docs/ROADMAP.md) §§ 1, 8, 10 and 12, [RESEARCH_LANDSCAPE](../../docs/RESEARCH_LANDSCAPE.md) § 4,
and the first pages of the follow-up studies. Its purpose: **nothing in this list comes back under a new name.** A candidate that is one of these rows is recorded as "closed, see row n", unless it names the row's reopening condition and shows from print that it is met.

"Closed" below means stopped or decided against; "parked" means waiting for one named thing. Most records behind the rows are proposals, and the owner has accepted only those marked *accepted*. The figures are quoted from the pages named, not recalculated here.

## A. Lines of this programme

| # | Line | State | Why | Reopens if |
|---|---|---|---|---|
| 1 | Vintage replays as evidence of what latency costs (T1) | closed (ADR-0104, proposed) | Two replayed sequences; to see a loss of 0.10 nats an event takes about 67 such sequences **R** | Never as evidence within ten years. The as-of layer stays as a guard against leaks |
| 2 | A completeness field as its own work (T2) | parked | Engineering. The published gain is 0.027 nats an event at M ≥ 3.1 and none from M 3.5 up **R**; nothing waiting for it is a go | An experiment that is a go needs it |
| 3 | New interval methods, or "model A beats model B" on rate forecasts (T3) | closed until a statistician brings a method | All eight interval methods and the preference rule failed on synthetic catalogues; two later ones are weak or narrow. Every interval is suspended (ADR-0082) | A method passes calibration under clustering |
| 4 | The two-hour GNSS precursor (T4) | parked; its Mw 5.6 half closed | 7 events pass the draft rules; the claimed size needs 15 to 22, the floor 2,100 to 3,200. Two later studies found no signal | 15 usable events, a geodesist, and a second position solution |
| 5 | Adapting to each sequence, measured on California 1990 to 1998 (T5) | closed (ADR-0114, proposed) | The tool did not mislead, but no use for the number was found and one reading cannot tell well enough | The owner names who does what at which gain, before any reading |
| 6 | A filter for each earthquake; any claim that a neural model beats ETAS-I (T5) | closed | Needs 0.042 nats an event where the published values allow 0.014 to 0.022 **R**; no published neural model was compared with ETAS-I | A published gain over ETAS-I on unseen sequences above the detectable size |
| 7 | ETAS-I against ETAS on the Nepal and Türkiye windows | parked | The best test of places finds a correct ETAS-I in 6 to 19 % of cases on 66 events **R**; no valid method for totals | A valid method for total counts |
| 8 | Foreshock acceleration as a warning, and its geodetic follow-up (T6) | closed as a forecast | 9 of 240 large against 144 of 7,200 ordinary earthquakes; a ratio of 1.9 needs about 750 large ones | Not within ten years. The physics question stays open |
| 9 | Cascadia slow-slip timing from seismic noise (T7) | closed as a forecast | A clock alone reaches 0.93 on the published measure (SYNTHETIC); needs 29 to 46 episodes, 3 to 6 listed to 2022-09 | Not within ten years. A small audit of the published result stays optional |
| 10 | Regional reanalysis; the multimodal fault-state model (T8, T9) | parked | No effect to detect for T8; for T9 the nearest field test caught 3 of 20 events | A go that needs T8; a published result on unseen sequences for T9 |
| 11 | "What is left beyond ETAS": the predictability budget as a yardstick | closed (ADR-0105, *accepted*) | No way was found to measure what is left; the warning sign fired in 1 of 40 catalogues of 1,000 events for a gap of 0.09 nats an event (SYNTHETIC) | A method that measures the remainder |
| 12 | ETAS-positive in the first fit | closed (ADR-0107, *accepted*) | Undetected parents still bias it about as much as plain ETAS told the curve (SYNTHETIC, our reading of an abstract) | The paper is read and our reading was wrong |
| 13 | A network trained beforehand on made-up catalogues | closed for real data (ADR-0113, proposed) | Plain models told the same did as well or better (SYNTHETIC) | Its conditions there are met |
| 14 | The forecast ledger | off on purpose | Needs an operator for about three years, an observer and a live trial | The owner's yes to all of that (decision 7) |
| 15 | The first fit of E0, E1 and E2 to real rows | parked (decision 18) | Nothing that needs it is a go | Something that needs it becomes a go |
| 16 | The repaired baselines, `era-aligned-v2` | parked (decision 16) | A description that can stop version 2 and cannot adopt it | The owner's yes |

## B. Published ideas that were judged

| # | Idea | State | Why | Reopens if |
|---|---|---|---|---|
| 17 | **The 45-minute waveform index** (Lippiello et al. 2025): is a larger one coming? | parked at the supplement (ADR-0110, *accepted*) | Could not be repeated from what is published outside the supplement; unused foreshocks not counted; against a plain count of early aftershocks 8 cases are enough only if sequences differ little (SYNTHETIC) | The owner fetches the supplement (decision 19), then a count under a frozen rule |
| 18 | **The b-value traffic light** (Gulia & Wiemer 2019) | parked (ADR-0112, *accepted*) | "95 %" is 20 of 21, one row ahead of knowing nothing; with a constant b the colours turn on an unprinted rule, the length of the sequence and missing early aftershocks (SYNTHETIC). Its unread sources show reserved earthquakes | Real-time catalogues, a rule fixed beforehand, the authors' answers (decision 27) |
| 19 | **Oceanic transform faults** as clocks (McGuire 2008) | parked | 1.22 nats a repeat over chance, 0.53 to 0.02 over a quiet-time rule; 4 to 8 repeats needed at best; the count since 2008 is a guess | A real count, and somebody willing to score for ten years |
| 20 | **Small repeating earthquakes**: clock plus creep (Okada et al. 2012) | parked | That a clock beats chance is already measured (34.5 nats in 365 forecasts). The size of what creep adds is unknown | A published size for what creep adds over the clock |
| 21 | **EEPAS** before M ≥ 7.45 (Rastin & Rhoades 2026) | closed for the 19 targets (ADR-0108, *accepted*) | Worlds without precursors gave a like gain over the smooth map PPE (SYNTHETIC, no verdict); at 19 targets a comparison with ETAS finds planted precursors in 36 to 59 % of worlds | More targets; any claim must beat a sharp fixed map and lagged ETAS |
| 22 | **Magnitudes that depend on the parent** (Sornette & Petrillo 2026) | parked (ADR-0115, proposed; no verdict) | 0.0026 nats an event or less **R**; a fair test needs about 3,400 to 210,000 scored earthquakes depending on sequences (SYNTHETIC, by extrapolation) | A result outside California; a null at realistic incompleteness |
| 23 | **Aftershock decay that depends on magnitude** (Nandan et al. 2021) | parked | No size read | A published size |
| 24 | **Background that changes in swarms** | parked | No published size; no count of swarms; no swarm rule that uses only the past | Such a rule, then a count |
| 25 | **Fault state from physics** (data assimilation) | parked | Real cases are row 9's 3 to 6 | A specialist |
| 26 | **Tides** | closed | 0.0004 to 0.003 nats an event; a null would teach nothing | No |
| 27 | **Electric, magnetic, ionospheric, thermal, radon, animals** | closed for claims of our own | Probability gain about 2, rebutted wherever tested; about 230 independent targets needed | Dated alarms from others, scored if they ask |
| 28 | **Generated rate maps** (QuakeGen) | parked | 0.17 nats over a tuned ETAS, on reserved Californian windows **R**; code was not available | The code, and windows that are not reserved |
| 29 | **Deep learning on static stress** for aftershock places | closed | Matched by a two-parameter model | No |
| 30 | **Kīlauea collapses, induced earthquakes** | parked as a *tool check* | Large known effects, dozens of repeats in one place; not judged as science | Somebody sizes it. **This search may take it up (S3, S4); the row's question was never worked out** |

## C. Doors the landscape already lists as closed

[RESEARCH_LANDSCAPE](../../docs/RESEARCH_LANDSCAPE.md) § 4, with its own reopening conditions, which stand: random splits; accuracy, F1, AUC, RMSE and MAE as measures; final data called out-of-sample; windows chosen afterwards; best of N; accelerating moment release; VAN; Corralitos and other single-sensor magnetic claims; thermal infrared; immediate ionospheric enhancement; single-site radon and animals; "72 % of mainshocks have foreshocks" as a predictor; the universal two-hour GNSS stack; slow slip as a precursor of earthquakes; retrospective "predictions"; the Parkfield paradigm; reading final magnitude from the onset; neural next-large-event forecasts on small regional samples; generic time-series foundation models; off-the-shelf neural point processes; one-off competitions with a static test set.

## D. Rules that a new candidate inherits

1. **Exact test, or description** (ADR-0104, rule 2). No claim rests on a suspended interval.
2. **Power comes first** (ADR-0104, rule 3): effect with a source, independent cases, detectable effect, before any code.
3. **Gains are reported in pairs**, never as a share of what is left (ADR-0105, *accepted*).
4. **The fair comparison is a clock or clustering**, not chance, wherever one of them applies (PROGRAMME_REVIEW § 5 item 9).
5. **A measurement needs a use** (ADR-0114, proposed).
6. **A learned model first shows on made-up catalogues** that it finds a planted pattern and shows nothing where there is nothing (ADR-0111, *accepted*; a habit, not a gate).
7. **Reserved**: California from 2007, and the Nepal and Türkiye windows. Sources not to be opened: the supplement of Lippiello et al. (2025), doi 10.1016/j.eqrea.2026.100457, the traffic light's 2018 supplement and 2019 source data.

## E. What this list does not close

The review judged *published effects on the cases in hand*. It did not ask, for any of the following, where cases are many and what an exact test could see, and so none of them is closed by a row above:
a question about place, duration or order in place of rate; collections of many sequences or swarms taken as cases; repeaters and other clocks where a published size for the added signal exists; induced, mining, volcanic and glacial earthquakes; laboratory slip as a check of tools;
forecasts made public before the events; tests borrowed from other fields. Row 30 says so for two of them.

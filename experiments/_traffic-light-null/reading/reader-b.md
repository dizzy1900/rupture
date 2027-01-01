# Reader B: the published procedure of the foreshock traffic light system (FTLS)

> Committed copy, 2027-01-01. Written by a second reader (an AI agent on another model run) who had not seen reader A's record. The lead changed nothing except this note and two places marked "removed from the committed copy", which held results for earthquakes of the project's reserved periods. Sizes and analyst choices from those cases, marked [R] by the reader, are kept.

Gulia & Wiemer (2019), Nature 574, 193-199, doi 10.1038/s41586-019-1606-4.
Read on 2027-01-01. I computed nothing. I opened no catalogue file and read no rows of earthquakes.
Everything is paraphrased. Numbers carry the tag of the source I read them in.

**Tags for sources**

| Tag | Source |
|---|---|
| GW19 | the 2019 Nature paper (main text, Figs 1-5 captions, Table 1, Methods) |
| CODE | the authors' Matlab code in the archive doi 10.3929/ethz-b-000357449 |
| G18 | Gulia et al. (2018), GRL 45, 13277-13287 |
| GWV20 | Gulia, Wiemer & Vannucci (2020), SRL 91, 2828-2842, author manuscript |
| DC20 | Dascher-Cousineau, Lay & Brodsky (2020), SRL 91, 2843-2850 |
| GW21 | Gulia & Wiemer (2021), Comment, SRL 92, 3251-3258, accepted manuscript |
| DC21 | Dascher-Cousineau, Lay & Brodsky (2021), Reply, SRL 92, 3259-3264 |
| G24 | Gulia et al. (2024), SRL 95, 3579-3592: abstract only |

**Tags for status:** PRINTED = stated in a source I opened. INFERRED = my deduction, reasoning given. SILENT = no source I opened says.

**How I read:** PDFs were streamed to a text extractor and read directly, except where I write "via summariser": those pages were read through a fetch tool that answers with a small model, so their numbers need a second check.

---

## A. What I could open

| # | Source | Part read | How | Status |
|---|---|---|---|---|
| 1 | GW19 | Whole published PDF: abstract, main text, captions of Figs 1-5, Table 1 (31 rows), reference list, the one-page Methods, data and code statement | https://www.research-collection.ethz.ch/server/api/core/bitstreams/be1426dc-e94b-4677-89d6-985a0fc211d3/content (ETH Research Collection, non-commercial use) | Opened, read in full. The PDF has **no Extended Data figures and no supplementary table**. Figure panels themselves are not readable as text; I read axis labels and printed b-values only |
| 2 | Nature page of GW19 | Nothing | https://www.nature.com/articles/s41586-019-1606-4 | Refused: redirects to an identity/cookie step. Not followed. The "Source Data" spreadsheets named in the reading list were not opened (data files) |
| 3 | CODE | `Run_TLS_Gulia_Wiemer.m`, `src/Mc_bulk2.m`, `src/abwithtime_pre.m`, `src/abwithtime_post.m`, `src/breg_NLI.m`, `src/NLIndex_version1_sigma.m`, `src/plot_summary_figure.m`, three `Readme.rtf`, and `dataset_Figure5.../Table_Figure5_Gulia_Wiemer.docx` (the published table) | Zip at https://www.research-collection.ethz.ch/server/api/core/bitstreams/c7e6db4c-116f-4ae8-9131-adfce848e514/content , read by partial (range) requests for those members only | Opened. **The catalogue members of the zip (`*.txt`, `*.mat`) were not fetched.** The archive holds no code that builds the box and no code for the many-sequence table |
| 4 | G18 | Whole article text | https://www.osti.gov/pages/servlets/purl/1510760 | Opened, read in full |
| 5 | G18 supplement (Text S1, Figs S1-S4) | Nothing | https://agupubs.onlinelibrary.wiley.com/doi/full/10.1029/2018GL080619 | Refused (HTTP 403). **So I have no printed list of the 58 sequences** |
| 6 | GWV20 | Author manuscript: abstract, method, results, sensitivity, discussion (figures and Tables 1-2 not in the text layer) | https://www.earth-prints.org/bitstream/2122/13679/5/Gulia_Wiemer_Vannucci_text_final.pdf | Opened. This is the authors' final text, not the typeset article; wording may differ from the printed SRL version |
| 7 | GWV20, Zenodo deposit | Nothing | https://zenodo.org/records/5076000 | Refused (HTTP 500) |
| 8 | DC20 | Whole article with Appendix | https://par.nsf.gov/servlets/purl/10197709 | Opened, read in full |
| 9 | GW21 | Whole accepted manuscript | https://cris.unibo.it/bitstream/11585/854900/4/Text_Gulia_WIemer_final_draft_with_figures.pdf | Opened, read in full |
| 10 | DC21 | Article text (the code listing at its end not read) | https://par.nsf.gov/servlets/purl/10323501 | Opened |
| 11 | DC21 code | File list, `README`, `DC2020/FIGURE_4/sensitivity_bval_timeseries.m` | https://github.com/keliankaz/DC2020_reply | Opened, code only. Its data files were not fetched |
| 12 | G24 | Abstract only | https://research-collection.ethz.ch/handle/20.500.11850/706424 (metadata only, via summariser) | Full text NOT open to me. Publisher page https://pubs.geoscienceworld.org/srl/article/95/6/3579/648732/ refused (403). INGV repository page https://www.earth-prints.org/entities/publication/527790e3-7ecb-49cc-b529-0e5427a4a8a8 refused (405, script challenge) |
| 13 | GNGTS 2024 abstract, "The new version of the Foreshock Traffic Light System" | Abstract | https://gngts.ogs.it/atti/GNGTS2024/495/ (via summariser) | Opened; no parameters in it |
| 14 | EGU2020-7590 slides (Gulia & Wiemer) | All slide text | https://presentations.copernicus.org/EGU2020/EGU2020-7590_presentation.pdf | Opened |
| 15 | EGU24-6097, FTLS performance 2016-2024 | Nothing | https://meetingorganizer.copernicus.org/EGU24/EGU24-6097.html | Refused (redirects to the Copernicus front page) |
| 16 | INGV press release on GWV20 | Whole | https://ingv.it/en/urp-press/Press-office/Press-releases/The-first-earthquake-traffic-light-test-was-successfully-carried-out (via summariser) | Opened |
| 17 | EGU blog, "The earthquake traffic light" | Whole | https://blogs.egu.eu/divisions/nh/2020/11/09/the-earthquake-traffic-light/ (via summariser) | Opened |
| 18 | Temblor news piece (second-hand account of Brodsky's News & Views) | Whole | https://temblor.net/earthquake-insights/can-science-tell-when-a-large-earthquake-will-be-followed-by-an-even-larger-one-10056/ (via summariser) | Opened |
| 19 | Brodsky (2019) News & Views, Nature 574, 185-186 | Nothing | https://www.nature.com/articles/d41586-019-02972-z | Refused (identity redirect). Known to me only through item 18 |
| 20 | Nanjo et al. (2022), Kumamoto revisit | Preprint, passages on the FTLS | https://arxiv.org/pdf/2104.01598 | Opened |
| 21 | Lombardi (2022/2023), GJI 232, 1545-1555 | Introduction, the passage comparing with the GW19 procedure, conclusions | https://www.earth-prints.org/bitstream/2122/15782/1/ggac403.pdf | Opened (selected passages) |
| 22 | Herrmann, Piegari & Marzocchi (2022), Nat. Commun. 13, 5087 | Abstract and passages on GW19 | Europe PMC open full text, PMC9424211 | Opened (selected passages) |
| 23 | Li & Luo (2024), GJI 237, 1554 | Most of the article | https://academic.oup.com/gji/article/237/3/1554/7638213 (via summariser; the last fifth not read) | Opened. It did serve me, though the reading list marks it refused |
| 24 | Optimised traffic light, Yangbi 2021, Entropy 25, 759 | Most of the article | https://www.mdpi.com/1099-4300/25/5/759/htm (via summariser) | Opened |
| 25 | Biondini et al. (2025), GJI 240, 1755-1772 | Summary and passages naming the FTLS | https://cris.unibo.it/bitstream/11585/1006255/2/ggaf005.pdf | Opened (selected passages) |
| 26 | Marzocchi et al. (2020), GJI 220, 1845-1856 | Summary only | https://www.earth-prints.org/server/api/core/bitstreams/f55bb850-a1e8-45d3-b985-8e333525994e/content | Opened (summary) |
| 27 | van der Elst (2021), b-positive, JGR 126, e2020JB021027 | Nothing of the article. A search-result snippet and the Eos editor's highlight (https://eos.org/editor-highlights/a-new-robust-estimator-of-earthquake-magnitude-distribution, via summariser) | Wiley 403; USGS record 403 | Refused |
| 28 | Rudolph & DeSalvio (2021), SRL 93, 364-375, retrospective test of b changes | Nothing of the article; one search-result snippet | library record refused (access denied) | Refused |
| 29 | Zenodo record 24015352 (Kumamoto 2026 dataset) | Nothing | https://zenodo.org/records/24015352 | Refused (HTTP 500) |

Not opened by choice (off the main line or data): the Source Data spreadsheets of GW19; items 17, 20, 23-31 of the reading list other than those above.

---

## B. The procedure as steps

### B.0 The recipe in one list

Each step says where it comes from. Steps marked **(code differs)** are the places where the Methods text and the released code disagree; both are given in the numbered items below.

1. **Trigger.** An earthquake of magnitude 6 or larger occurs in a region with a dense network (GW19 Methods step 1). PRINTED.
2. **Source model.** Take the two nodal planes of the Global CMT focal mechanism. Give each plane a length and a width from the Wells & Coppersmith (1994) relations for the magnitude and faulting style (GW19 Methods 1; G18 section 2). PRINTED.
3. **Anchor.** Place the planes at the hypocentre reported by the local network, not at the CMT centroid (GW19 Methods 2; G18). PRINTED.
4. **Pick the plane.** Count the early events of the sequence lying within 3 km of each plane; keep the plane with more. That volume is "the box" (GW19 Methods 3). PRINTED. How many hours of events: see B.2 (sources differ: 1 h, a few hours, 24 h).
5. **Split in time.** Pre-event catalogue = events in the box from a chosen start date up to the last event before the trigger. Post-event catalogue = events in the box after the trigger (GW19 Methods 4). PRINTED. The start date is chosen by the analyst.
6. **Pre-cut.** Cut both sub-catalogues at magnitude 1, then find an overall completeness level by maximum curvature, used as a floor (GW19 Methods 5). PRINTED **(code differs)**.
7. **Reference b.** If the box holds at least Npre = 250 pre-event events: slide a 250-event window forward one event at a time; in each window re-estimate Mc by maximum curvature + 0.2, require at least 50 events above it, require the linearity test to pass, estimate b by maximum likelihood; the reference is the **median** of that series (GW19 Methods 6a). PRINTED **(code differs: mean, rounded to 0.1)**.
8. **Fallback reference.** If fewer than 250: take the 250 events nearest the epicentre and compute one b from them, the same way (GW19 Methods 6b). PRINTED.
9. **Blind time.** Drop the post-event events of an initial period. Its length is chosen by the analyst for each event (GW19 Methods 7). PRINTED as a free choice.
10. **Post series.** Slide a window of Npost = 400 events, one event at a time, with the same Mc, minimum-number and linearity rules (GW19 Methods 7). PRINTED.
11. **Percent change.** Express post-event b as a percentage of the reference (GW19 Methods 7). PRINTED. Which post-event value is used (a single b over a period, the peak of the series, a mean) is SILENT in the text; the code uses a single b for the whole in-between period and the **maximum** of the series after the second event (B.4).
12. **Colour.** More than +10 % = green; more than -10 % down = red; otherwise yellow/orange (GW19 main text and Methods 7). PRINTED.
13. **Restart.** If a second, larger event follows, repeat on a new box around it, with a new reference for that box (GW19 Methods 8; GW21). PRINTED.
14. **Scoring.** Treat red as an alarm, green as no alarm, yellow as neutral and left out; count true and false positives and negatives; accuracy = (TP + TN) / (TP + FP + FN + TN) (GW19 main text). PRINTED as counts; the formula is INFERRED from the counts (B.10).

### B.1 Catalogues, regions, years; how the 58 were chosen

(i) What the sources say.
- Regions and catalogues: California (ANSS), Japan (JMA), Italy (the moment-magnitude-homogenised catalogue of Gasperini et al. 2013), Alaska (AEIC). G18 section 2; GW19 Table 1 footnote.
- Count: 58 sequences = 20 California + 35 Japan + 2 Italy + 1 Alaska. G18 section 2.
- Choice rule: every magnitude 6.0 or larger event that is **independent**, meaning not itself an aftershock under Gardner & Knopoff (1974), in those catalogues "available to us". G18 section 2.
- Usable in G18: 31 of 58 (15 California, 14 Japan, 1 Italy, 1 Alaska). G18 section 2.1. Of the 31, 20 had mainshock M < 7 and 11 had M >= 7 (G18 Fig. 4 caption).
- Usable in GW19: a "robust value" for 25, plus the values for the Amatrice-Norcia and Kumamoto pairs, making 29 in all. GW19 main text, section "Towards real-time risk mitigation". Table 1 has 29 rows plus 2 Tohoku rows.
- Years: Table 1 runs from May 1983 to November 2016. GW19 Table 1. For California the background starts in 1981 (GW21, GWV20). For Italy and Japan case studies the background starts 1 January 2012 (GW19 Methods 4).
- Tohoku 2011 (an M 7.3 foreshock and the M 9): shown but left out of the statistics because the selection radius had to be widened to 12 km (GW19 main text).
- Left out in general: offshore sequences and magnitudes below 6 (GW21, which says this was explicit in GW19; in GW19 itself I find it only for Tohoku and as the M >= 6 scope).
- Depth: no depth limit on the triggering events is printed. The only depth rule is the 3 km distance from the plane "in all the 3-D directions" (G18 section 2; GW21 deviation 2.2).
- Fault type: all styles kept; style sets only the plane dimensions (G18 Fig. 1 caption, via the Frohlich 1992 triangle diagram).
- Why 27 (G18) or 29-33 (GW19) were unusable: too few events in the box to get a value (G18 section 2.1 says only that the parameters could be obtained for 31). No per-sequence reasons printed in what I could open.

(ii) Status. PRINTED for the numbers above. SILENT on: the list of the 58; the Gardner-Knopoff window parameters; the years covered per catalogue; whether "2 in Italy" are L'Aquila 2009 and Amatrice 2016; why each unusable sequence failed.

INFERRED: the 25 of GW19 are 13 California + 10 Japan + L'Aquila + Denali (Table 1 rows other than Amatrice, Norcia, Kumamoto foreshock, Kumamoto). So the fixed 3 km box of 2019 kept fewer sequences than the adaptive 3-10 km box of 2018 (31).

(iii) Range for a null study. Declustering window for "independent": Gardner-Knopoff original or the Uhrhammer or Gruenthal variants. Usability rule: at least 50 events above Mc in at least one post-event window AND a reference (own box or fallback).

### B.2 Selecting events in space

(i) What the sources say.
- A box around a modelled fault plane, not around the epicentre. Distance to the plane: **3 km** in GW19 (main text and Methods 3). In G18 the distance was chosen per sequence between **3 and 10 km**, as the distance that maximises early-aftershock count divided by fault length; 3 and 10 km were tied there to fault-size uncertainty for M 6 and M 7 (G18 section 2).
- Implementation hint: the plane is sampled as a 1 km grid and events within a 3 km radius of any grid point are kept (GWV20 method). The archive readme lists a column "distance from the closest grid point" (CODE readme).
- Which plane: the nodal plane with more early aftershocks within 3 km (GW19 Methods 3; G18).
- How much early data for that choice: an hour or a few hours (GW19 Methods 3); "within the first hour" (GWV20 author manuscript, for the 2019 California case); "first 24 hours" for all 31 + 3 sequences, with the admission that GW19 did not say so (GW21); 24 h again in the INGV press release. **The sources differ.**
- Plane size: Wells & Coppersmith length and width from magnitude and rake (GW19 Methods 1). For strike-slip, DC21 prints the resulting subsurface lengths and widths for two magnitudes, which match log10(L) = 0.62 M - 2.57 (DC20 Appendix prints this one) and log10(W) = 0.27 M - 0.76 (INFERRED by me from DC21's printed widths). Other styles: from memory, unconfirmed: all styles L: 0.59 M - 2.44, W: 0.32 M - 1.01; normal L: 0.50 M - 1.88, W: 0.35 M - 1.14; reverse L: 0.58 M - 2.42, W: 0.41 M - 1.61.
- Where the hypocentre sits on the plane: "centred" on the local hypocentre (GWV20). DC21 notes that the method does not say whether the hypocentre is at the centre, top or bottom, and that early depths moved by several km.
- Who draws it and when: meant to be automatic and in near-real time, before any larger event is known (GW19 Methods 3; GWV20). In practice the retrospective boxes were built by one of the G18 authors' method (CODE header) with all aftershocks known.
- After a larger event: a new box on the new event's plane (GW19 Methods 8; GW21 section 3; GWV20).
- Exception printed: for the first Kumamoto event the reference came from events up to 17 km from the epicentre (GW19 Methods 6b); for Tohoku 12 km (GW19 main text).
- For smaller triggers the authors suggest a tighter distance, about 1 km for M 5 (GW21).

(ii) Status. PRINTED, but with three documented disagreements: 3 km fixed (2019) against 3-10 km adaptive (2018); 1 h against several hours against 24 h; depth extent (GW21 says 3 km either side in depth; DC20 used the whole seismogenic layer).

(iii) Range. Half-width 2, 3, 5, 10 km. Plane chosen from the first 1, 6, 24 h. Either nodal plane. Hypocentre at centre or at the base of the plane. For a synthetic catalogue without geometry this collapses to: which fraction of the sequence is sampled.

### B.3 The reference ("background") b-value

(i) What the sources say.
- Events: those inside the same box, before the triggering event (GW19 Methods 4, 6; GW21 section 1).
- Time window: from a start date chosen by the analyst to the last event before the trigger. Chosen by network quality and to avoid earlier sequences. 1 January 2012 for Italy and Japan (GW19 Methods 4), giving about 4.3 to 4.6 years. 1981 for California (GW21; GWV20). Ideally a few years at least (GW19 Methods 4). G18 stacked five years before each mainshock (G18 Fig. 2 caption).
- Number of events: a sliding window of Npre = 250 events, step one event (GW19 Methods 6a; CODE `Npre=250`). G18 used 150 (G18 section 2.1).
- Single value or series: the **median** of all windowed b-values (GW19 Methods 6a and Fig. 4 caption; G18; GWV20; EGU slides).
- In the code the reference is `round(nanmean(bpre),1)`: the **mean**, rounded to one decimal (CODE `Run_TLS_Gulia_Wiemer.m`). The EGU blog also says mean (via summariser).
- Fallback when the box has fewer than 250 events (counted after the first completeness cut: DC21; CODE tests the length after the pre-cut): the 250 events nearest the epicentre (by epicentral distance in CODE, drawn from a regional subset) give **one** b, with the same Mc, minimum-number and linearity rules (GW19 Methods 6b; CODE `breg_NLI.m`, `Nreg=250`). G18 used the nearest 300.
- After a second, larger event: a new reference for the new box, from the background before the **first** event only (GWV20; CODE uses the same pre-period for both boxes).
- Early windows: in CODE the series starts as soon as 50 events are available, with a growing window until 250 are reached (CODE `abwithtime_pre.m`). Not in the text.

(ii) Status. PRINTED. Text and code differ on median versus rounded mean. Start date is an expert choice.

(iii) Range. Median; mean; mean rounded to 0.1. Npre 150, 250, 300 (the authors' own tested range is 150-300, GW19 Methods). Background length 4, 10, 20, 40 years, or equivalently 250 to about 1300 events in the box (B, D). Fallback on and off.

### B.4 The windows after the event and how "after" is summarised

(i) What the sources say.
- Moving windows by **number of events**, not by time: Npost = 400, step one event, value stamped at the time of the last event in the window (GW19 Methods 7; G18 section 2.1; CODE). G18 also used 400.
- Early windows: CODE starts at 50 events and grows to 400 (CODE `abwithtime_post.m`). Not in the text.
- Length of the post-event record: two years of aftershocks in GW19 (Methods 4); CODE ends at decimal year 2018.2.
- The summary used for the colour:
  - Text: the series is plotted and a percentage change from the reference is computed (GW19 Methods 7). It does not say which point of the series. SILENT.
  - CODE, after the first event: **one b for the whole period** between the end of the blind time and the last event before the second event, cut at the overall maximum-curvature level + 0.4, needing at least 50 events, rounded to two decimals (CODE `plot_summary_figure.m`, variable `TLS_post`). The time series is not used for the colour.
  - CODE, after the second event: the **maximum** of the whole post-event b series, rounded to two decimals (CODE `bpostmax2=max(bpost2)`, `TLS_post1`).
  - GWV20 describes the same pair in words: an average figure for the in-between interval from the frequency-magnitude distribution of all in-between events, and the peak reached within the first week after the larger event.
  - G18 (for the stack, not for a colour): daily interpolation of each series, then the mean across sequences; the plotted example marks the **first** post-mainshock value.
  - DC20's Monte Carlo used the **median** of the relative-b series in each period (DC21 code).
- For the 25 single-mainshock sequences of Table 1: SILENT. No code, no statement.

INFERRED: the tabulated value for single mainshocks is probably the peak or a later-period value, not the first estimate. Reason: for the one California example sequence plotted in G18, the first-value change quoted there is far smaller than the Table 1 entry for the same sequence; and the code takes the maximum after a mainshock.

(ii) Status. Window type and size PRINTED. Summary statistic SILENT in the text, different for the two periods in the code.

(iii) Range. First valid window; median of series; mean; maximum (for green); minimum (for red); one b over all events in a fixed period (1, 7, 30 days, whole sequence). Read at a fixed time (1 d, 7 d, 30 d) or at the end. Npost 250, 400, 500 (authors' tested range 250-500, GW19 Methods).

### B.5 Blind time after the large event

(i) What the sources say.
- The first hours to days are removed; the length is "an expert's choice" that depends on the network (GW19 Methods 7). Called "no-alert time" in GWV20 and GW21.
- Values used:
  - Amatrice M 6.2: 3 days (GW19 main text; CODE `days=3`).
  - Norcia M 6.6: 1 day (CODE `days_post2=1`; not in the text).
  - Kumamoto M 6.5: 1 hour in the text (GW19 main text); 0.05 day = 1.2 h in CODE.
  - Kumamoto M 7.3: one day in the text (GW19 main text); 2 days in CODE. Text and code differ.
  - 2019 California case [reserved-period case, see E]: 12 h after the first event and 48 h after the larger one with the routine catalogue; 1 h and 24 h with a template-matching catalogue (GWV20).
- G18 used a different, formula-based rule: drop events until the magnitude-dependent completeness of Helmstetter et al. (2006) falls to the pre-cut level (G18 section 2.1). GW19 does not use it.
- G24: the duration of short-term incompleteness no longer needs an expert; assessment possible from one hour after an M >= 6 (abstract).
- DC20 sampled 0.01-0.5 day after a foreshock and 0.5-5 days after a mainshock.
- Temblor, reporting Brodsky: the different exclusion lengths matter; with three days excluded the Kumamoto in-between period would have read yellow (second-hand, via summariser; with 28 h between the two events a three-day exclusion would leave no in-between events at all, so I may be misreading the report).

(ii) Status. PRINTED as free, per event. Not fixed, not a function of magnitude in GW19. No stated rule distinguishes "after the foreshock" from "after the mainshock", but in every worked case the blind time after the larger event is longer than, or differs from, the one after the first.

(iii) Range. 0.01, 0.05, 0.5, 1, 2, 3, 5 days, crossed for first and second event; plus the Helmstetter formula as a magnitude-dependent rule. From memory, unconfirmed: that formula is Mc(t) = M - 4.5 - 0.75 log10(t in days).

### B.6 Completeness magnitude and binning

(i) What the sources say.
- Method: maximum curvature (the mode of the non-cumulative magnitude histogram) plus a correction of **+0.2** (GW19 Methods 6a; G18; CODE `Mc_bulk2.m`).
- Recomputed **in every window** (GW19 Methods 6a, 7; G18 calls it a four-level approach; CODE).
- Pre-cut before the windows:
  - Text: both sub-catalogues cut at M 1, then an overall maximum-curvature level as a floor (GW19 Methods 5).
  - CODE: background cut at (overall mode + 0.2 - 0.2) = the raw mode; in-between period cut at overall mode + 0.2; the period after the second event cut at a fixed **M 1.8** written into the script. The Reply lists these (DC21) and GW21 confirms the first two as intended. So the total correction is +0.2 for the background and +0.4 for the in-between period.
  - G18: pre-cut = the larger of the overall Mc before the mainshock and the overall Mc of the second half of the Gardner-Knopoff aftershock window.
  - 2019 California case [reserved-period case]: fixed pre-cuts chosen by eye from an Mc-versus-time plot (GWV20).
- Extra margin after large events: +0.4 instead of +0.2 for the **maps** after the event (GW19 Methods, mapping II); Lombardi (2022) describes the GW19 procedure as 0.2 for background and 0.4 for sequences.
- The linearity step can only reject a window in the mode the code runs; it does not raise Mc (CODE, mode `PreDefinedMc`).
- Binning: 0.1 magnitude units (CODE `mbin=0.1`; histogram edges from the smallest to the largest magnitude in steps of 0.1).

(ii) Status. PRINTED. Text and code differ on the pre-cut, and that difference is the "double counting" dispute of DC20/GW21/DC21.

(iii) Range. Correction +0.1, +0.2, +0.3, +0.4 (DC20 used 0.1-0.3 per step). Pre-cut at overall mode, mode + 0.2, or a fixed value. Per-window re-estimation on or off.

### B.7 The b-value estimator and its uncertainty

(i) What the sources say.
- Maximum likelihood with the half-bin correction: b = log10(e) / (mean(M) - (Mc - 0.05)) for events with M >= Mc (CODE, all routines; DC20 eq. 1 gives the same Aki/Utsu form; GW19 Methods 6a says maximum likelihood and cites Shi & Bolt).
- Uncertainty of one b: Shi & Bolt (1982), sigma = 2.30 b^2 sqrt( sum (Mi - mean)^2 / (n (n - 1)) ) (CODE). Printed b uncertainties in GW19 Figs 1c-d, 2c-d, 3 are of this kind (captions).
- The grey band on the time-series plots is said to come from bootstrapping, one standard deviation (GW19 Figs 1, 2 captions). The released code contains no bootstrap; its band is b plus or minus the Shi & Bolt sigma. Text and code differ.
- G18 used a bootstrap only for the uncertainty of the **stack** (310 resamples = 10 times 31).
- Linearity test (nonlinearity index of Tormann et al. 2014), as coded: compute b for every cut-off from Mc upward in 0.1 steps for which at least 50 events remain; if fewer than 5 such cut-offs exist, accept the window without a test; otherwise the index is the standard deviation of those b-values divided by the largest single Shi & Bolt sigma; index <= 1 means linear, accept; index > 1 means reject and store no value (CODE `NLIndex_version1_sigma.m`). G18's text states the inequality the other way round (>= 1 linear); the code comment and logic say <= 1. I take the code.
- The uncertainty plays **no part** in the colour (GW19: thresholds might later be refined using the uncertainty).
- G24: b-positive estimator of van der Elst (2021) replaces this (abstract). From memory, unconfirmed: b-positive uses only the positive differences between successive magnitudes above a difference threshold, with the same exponential form.

(ii) Status. PRINTED (text for the estimator, code for the formulae).

(iii) Range. Aki-Utsu (published); b-positive with difference threshold 0.1 to 0.5; linearity test on or off.

### B.8 Minimum numbers of events

(i) What the sources say.
- Per window, above the window's Mc: **at least 50** (GW19 Methods 6a; G18; CODE `Nmin=50`). Note the window is 250 or 400 events **before** the Mc cut (CODE comment), so the number actually used ranges from 50 up to the window size.
- For the time-series reference: at least Npre = 250 events in the box after the pre-cut (GW19 Methods 6a-b; DC21).
- For the fallback reference: 250 nearest events (GW19), 300 in G18; at least 50 above Mc.
- For the single in-between b in the code: at least 50 events. If fewer, the script silently keeps the previous variable, which is the background b (CODE `plot_summary_figure.m`; my reading of the control flow, a latent bug rather than a rule).
- For a sequence to count: it must yield a value the authors judge stable (GW19). No number printed.
- At least 5 cut-off magnitudes with 50 or more events each before the linearity test is applied (CODE).

(ii) Status. PRINTED for 50, 250, 400. SILENT on what makes a sequence's value stable enough.

(iii) Range. Nmin 50, 100, 200. Sequence counts if at least 1, or at least 100, valid post-event windows exist.

### B.9 The thresholds

(i) What the sources say.
- Quantity: post-event b divided by the reference b, in per cent (GW19 Methods 7; CODE `TLS = b*100/breference`). Relative, not absolute.
- GREEN: increase of 10 % or more (main text); beyond +10 % (Methods 7); ratio > 110 (CODE, strict).
- RED: decrease of 10 % or more (main text); exceeds -10 % (Methods 7); ratio < 90 (CODE, strict).
- YELLOW (main text, Fig. 4, Table 1) or ORANGE (Methods 7 and all later papers): in between, or b hard to determine (main text; Fig. 4 caption).
- Fig. 4 caption describes green as an increase of about 20 %; the rule itself is 10 %. The value of 10 % is called arbitrary by the authors themselves (main text).
- The code header comment lists the three classes but its line for red is garbled (it reads as "less than 10 % change").
- One window or most windows: SILENT. The colour is computed from one summary number per period (B.4), not from a count of windows.
- When the colour is read: SILENT as a rule. In the worked cases: for the in-between period, over the whole interval up to the larger event, which is only known afterwards (DC20 makes this point); after the larger event, the peak of the series (CODE), reached within about a week in the one case described in words (GWV20). G18 reports that the stacked increase peaks one to two months after the mainshock.
- Check against Table 1: all 8 yellow rows lie between 92 % and 107 %; the lowest green is 112 %; the highest red is 88 % (GW19 Table 1). Consistent with plus or minus 10 %; no row sits on a boundary.
- Rounding in CODE: reference to 0.1, post-event b to 0.01. With a reference near 1 this moves the ratio by up to about 5 points. INFERRED by me.

(ii) Status. Thresholds PRINTED. Boundary case (exactly 10 %), number of windows and reading time SILENT.

(iii) Range. Strict or non-strict inequality. Reading time 1 d, 7 d, 30 d, end of sequence, or "at the moment the next larger event occurs". Rounded or unrounded reference.

### B.10 What counts as right, and how "95 %" is computed

(i) What the sources say (GW19 main text, section "Towards real-time risk mitigation", and Table 1).
- 58 sequences were re-analysed with the 3 km box. A value was obtained for 25, plus the Amatrice-Norcia and Kumamoto values: 29 entries.
- Colours of the 29: **18 green, 8 yellow, 3 red**.
- Foreshock cases, meaning a larger event followed: **2** (Amatrice before Norcia; the Kumamoto M 6.5 before the M 7.3). The paper says only these two of the scored mainshocks were followed by larger ones.
- Mainshock cases: the other 27 entries, which include the two second events themselves (Norcia and Kumamoto M 7.3), each scored after it occurred on its own box.
- Yellow is "neutral" and is left out.
- Counts: 2 successful alerts (true positives), 1 false alert (false positive), 0 missed events (false negatives), 18 correct negatives (true negatives). Accuracy 0.95.
- The false alert is the 1984 Morgan Hill M 6.2, red with no larger event; the authors suggest older data quality.
- Chance statement: with a 5 % base rate, getting both foreshock cases right with one false alert and no miss has probability below 1 % (their figure; no calculation shown).
- Tohoku's two values (red, then green) are shown but not counted.

INFERRED arithmetic: accuracy = (2 + 18) / (2 + 1 + 0 + 18) = 20 / 21 = 0.952. Numerator 20, denominator 21. The denominator is 29 minus 8 yellow. The unusable sequences (58 minus the evaluated ones) are **not** in the denominator, and neither is yellow.

**Table of counts** (GW19 Table 1, cross-checked against the table file in the authors' archive; counts only).

| Catalogue | Rows | Green | Yellow | Red |
|---|---|---|---|---|
| ANSS (California) | 13 | 8 | 4 | 1 |
| JMA (Japan) | 12 | 7 | 4 | 1 |
| Italy (Gasperini et al.) | 3 | 2 | 0 | 1 |
| AEIC (Alaska) | 1 | 1 | 0 | 0 |
| **Total scored table** | **29** | **18** | **8** | **3** |
| Tohoku rows, not scored | 2 | 1 | 0 | 1 |

| Truth | Red | Yellow (dropped) | Green | Total |
|---|---|---|---|---|
| Larger event followed (foreshock case) | 2 (TP) | 0 | 0 (FN) | 2 |
| No larger event followed | 1 (FP) | 8 | 18 (TN) | 27 |
| Total | 3 | 8 | 18 | 29 |

By name, outside the project's reserved periods: red = Morgan Hill 1984, Kumamoto foreshock 2016, Amatrice 2016. Yellow = Eureka Valley 1993, Northridge 1994, Tottori 2000, Fukuoka 2005, Iwate 2008, Nagano 2014. Green = Coalinga 1983, Round Valley 1984, Chalfant Valley 1986, Loma Prieta 1989, Joshua Tree 1992, Landers 1992, Ryukyu 2001, Chuetsu 2004, Southern Rumoi 2004, Chuetsu offshore 2007, Awaji Island 2013, Kumamoto 2016, Fukushima 2016, L'Aquila 2009, Norcia 2016, Denali 2002. The four California rows dated 1999-2010 make up the rest [result for a reserved-period earthquake, removed from the committed copy]; see E, where I do not attribute them.

Range of delta-b in the 29 rows: 83 % to 191 % (Table 1).

Inconsistencies I found between and within sources.
- Fig. 5 caption speaks of 27 sequences as circles plus squares for the two pairs; the text says 25 plus the pairs; the table has 29 rows. 25 + 4 = 29 fits the table. "27" fits neither cleanly.
- DC20 describes the result as 27 sequences without and 2 with a second mainshock, and gives 10 neutral, not 8. DC21 says 29 sequences, two with foreshocks.
- The printed Table 1 marks the 2014 Nagano row "(for)"; the table file in the authors' archive does not. No larger event is claimed for it anywhere. I treat the mark as a typesetting slip.
- The text adds that on the second events' boxes, b before the mainshock fell by 55 % (Norcia) and 68 % (Kumamoto M 7.3), which it counts as two further reds; these are not in Table 1 and do not match the -37 % and -11 % that the b-values printed in Figs 1d and 2d imply (my arithmetic: 0.82/1.3 and 0.72/0.81). They may be minima of the time series.
- GWV20 says GW19 was over 95 % accurate and that adding one correct red and one correct green lifts it past 96 %. INFERRED: 22/23 = 0.957.
- Temblor (Stein) speaks of 31 events of which four were foreshocks (second-hand, via summariser); that does not match the paper's two.
- How long and how far "followed by a larger event" reaches is not defined. See C and G.

(ii) Status. Counts PRINTED. Formula INFERRED. The 58-to-29 attrition is PRINTED only as totals.

(iii) Range for a null study: accuracy with yellow dropped (published); with yellow counted as wrong; with unusable counted as wrong; plus the rate of each colour under constant b, which the paper cannot give.

### B.11 What changed from 2018 to 2019 to 2020 to 2024

| Choice | G18 (2018) | GW19 (2019) | GWV20 (2020) | G24 (2024) |
|---|---|---|---|---|
| Purpose | Stack of b change after mainshocks | Colour per sequence | One pseudo-prospective case | Automated colour |
| Box half-width | 3 to 10 km, by aftershock density | 3 km fixed | 3 km | not visible to me |
| Plane choice data | immediate aftershocks, for instance the first days | one to several hours (24 h per GW21) | first hour (author manuscript); 24 h per GW21 and press release | not visible |
| Pre window | 150 events | 250 | 250 | not visible |
| Post window | 400 | 400 | 400 | not visible |
| Fallback reference | nearest 300 | nearest 250 | not needed | not visible |
| Reference | median of pre series | median (code: rounded mean) | median | not visible |
| Blind time | Helmstetter et al. (2006) formula | expert choice per event | expert choice from an Mc-time plot, then a grid scan | none needed by expert (abstract); from 1 h after the event |
| Mc | max curvature + 0.2 per window; pre-cut from two overall estimates | same; pre-cut differs in text and code | same; fixed pre-cuts by eye | expert Mc no longer needed (abstract) |
| Estimator | Aki maximum likelihood | same | same | b-positive |
| Thresholds | none | plus or minus 10 % | same | not visible (the 2026 review snippet I saw still states 10 %) |
| Robustness check | three distance shells; M < 7 versus M >= 7 | says results hold for Npre 150-300, Npost 250-500 | grid scan over pre-cut Mc and blind time | says the hypothesis is robust; six additional sequences agree (abstract) |
| Code | none found | released, for two sequences | same code "unchanged" | none found |

New in GWV20 besides the case: the statement that the only free parameter is the background start date; the refocusing rule written out; a smaller M 5.8 event of 1995 analysed but not scored.

SILENT to me for G24: window sizes, minimum numbers, difference threshold of b-positive, how the reference is built, which six sequences, their colours, any change to the 10 % rule.

### B.12 What the critics say, and what the authors answer

**Dascher-Cousineau, Lay & Brodsky (DC20, DC21).**
- Sensitivity to expert choices. They list: background start date; which of two planes; Mc correction; blind times. Over 1000 random draws of these for the 2019 California sequence they report how often the pattern red-then-green came out and how often the result did not contradict the outcome [result for a reserved-period earthquake, removed from the committed copy]; the spread from the choices exceeded the Shi & Bolt uncertainty (DC20 Discussion and Fig. 4).
- Reference instability where background seismicity is sparse; the nearest-250 fallback can pull in unrelated clusters (DC20).
- No single representative b for the in-between period in real time: 400-event windows are erratic, and the aggregate over the whole interval is only defined once the larger event has happened (DC20).
- Hypothesis built and tested on the same data; risk of confirmation bias and overfitting (DC20 Introduction).
- A low b before a large event is partly self-fulfilling (DC20, citing Helmstetter et al.).
- Text and code disagree on Mc corrections; the fixed 1.8 cut is unexplained (DC21).
- No rule for ruptures on two planes at once, or for uncertain depth (DC21).
- Asked for: explicit criteria for the background, a sturdier completeness method, a rule for multi-fault ruptures, uncertainty carried into the colour (DC21 Conclusion).

**Gulia & Wiemer answer (GW21).**
- DC20 departed from the method in at least six ways: background from 2000 instead of 1981; Mc correction applied twice to the background; reference from a circle instead of the box (twice); plane chosen from 1 h instead of 24 h; depth not limited to 3 km from the plane. Together these cut the reference data to about 1 % of what the method would use for the larger event.
- They concede: the 24 h choice was not documented in GW19; the start date is subjective and not automated; Mc and blind time create potential arbitrariness; a full scan of the choices would need a logic tree.
- They maintain: the Mc scheme in the code is intended, not an error; sampling close to the plane is physically required; a fair test must first run the unmodified method; the second (Puerto Rico) case is outside scope (offshore, below M 6, and a magnitude scale that fails their own linearity check), though run their way it would read green after the M 6.4.
- They call for prospective testing with evaluators separate from modellers.

**DC21 rejoinder.** Four of the six "deviations" follow GW19 as written (start date is left to the expert; the fallback is GW19's own rule once the box has too few events; no 24 h rule was printed). Two are real (double Mc correction, adopted to reconcile code and text; full-depth box, adopted because early depths were uncertain). With a single correction their result for the period after the larger event changes colour again. Their conclusion stands: the outcome depends on expert judgement.

**Others.**
- Brodsky's News & Views, as reported by Temblor (second-hand, via summariser): analyst choices, especially unequal exclusion windows, drive the result. Temblor's own points: few cases; hand-picked rather than automated; the signal should be shown to add to the known selection effect (M. Page); fixed criteria are essential.
- Nanjo et al. (2022): for Kumamoto, splitting the in-between seismicity by fault zone gives yellow for one and green for the other, where GW19 had red; they used 80-event windows and a different Mc method. Spatial choice matters.
- Lombardi (2022): with a calibrated significance test the Italian b changes are not established; the reference b from small samples with a narrow magnitude range is biased high (her example: the median reference falls from 1.3 to 1.1 once narrow-range samples are dropped, and the in-between anomaly appears only against 1.3); b correlates with Mc; a fixed percentage threshold "performs poorly". She ran the authors' released code.
- Herrmann et al. (2022): in the 2016-17 central Italy sequence the magnitude distribution differs between nearby clusters and evolves differently in each; b rose in the cluster where the largest event later occurred; box choice and subjective steps need to be fixed and reproducible.
- Li & Luo (2024) (via summariser): with small samples the 95 % interval of b is about plus or minus 20 % at n = 100, so a 10 % change is often not meaningful; see F.
- Entropy (2023) Yangbi paper (via summariser): the 10 % threshold ignores uncertainty; it adds a bootstrap and an AIC difference of 2.
- van der Elst (2021), snippet only: with b-positive some foreshock b drops remain but are smaller, perhaps too subtle for a real-time alarm.
- Rudolph & DeSalvio (2021), snippet only: a retrospective test on 25 M >= 6 and 88 M 5-6 events; argues the scheme lacks the precise definition that IASPEI precursor criteria require. I could not read its results.

**Authors' later position.** GWV20 already says it is too early for routine civil-protection use and that independent and prospective tests are needed. G24 presents b-positive as removing the two expert steps (abstract).

---

## C. OPEN choices

| # | Choice | What the sources give | Status | Range a null study should run |
|---|---|---|---|---|
| 1 | Trigger magnitude | M >= 6; local or moment magnitude by catalogue | PRINTED | 6.0 (published); 5.0, 5.5 as extensions |
| 2 | "Independent" trigger | Gardner-Knopoff, parameters not given | SILENT on parameters | 2-3 window variants |
| 3 | Box half-width | 3 km (2019); 3-10 km adaptive (2018); 12 and 17 km exceptions | DIFFER | 2, 3, 5, 10 km, or sampled fraction of the sequence |
| 4 | Hours of data to pick the plane | 1 h; 1 to several h; 24 h | DIFFER | 1, 6, 24 h |
| 5 | Depth extent and hypocentre position on the plane | 3 km either side; centred | partly SILENT | centred; top; bottom; full seismogenic depth |
| 6 | Background start | analyst: 2012 (Italy, Japan), 1981 (California) | EXPERT | background of 250, 500, 1000, 1300 events; 4 to 40 years |
| 7 | Npre | 250 (2019); 150 (2018); tested 150-300 | DIFFER | 150, 250, 300 |
| 8 | Npost | 400; tested 250-500 | PRINTED | 250, 400, 500 |
| 9 | Growing early windows (from 50 events) | code only | code only | on; off (wait for a full window) |
| 10 | Reference statistic | median (text); mean rounded to 0.1 (code) | DIFFER | median; mean; rounded mean |
| 11 | Fallback reference | nearest 250 (2019) or 300 (2018) to the epicentre, single b | PRINTED | on; off (sequence unusable) |
| 12 | Blind time after first event | 0.05 d to 3 d by expert | EXPERT | 0.01, 0.05, 0.5, 1, 3 d; Helmstetter rule |
| 13 | Blind time after second event | 1 to 2 d by expert | EXPERT | 0.5, 1, 2, 5 d; Helmstetter rule |
| 14 | Pre-cut magnitude | M 1 then overall mode (text); mode, mode + 0.2, fixed 1.8 (code) | DIFFER | mode; mode + 0.2; fixed |
| 15 | Mc correction per window | + 0.2 (maps after events: + 0.4) | PRINTED | 0.1, 0.2, 0.3, 0.4 |
| 16 | Minimum events above Mc | 50 | PRINTED | 50, 100, 200 |
| 17 | Linearity test | index <= 1 (code); >= 1 (2018 text) | DIFFER (text likely a slip) | on (<= 1); off |
| 18 | Estimator | Aki-Utsu, bin 0.1 | PRINTED | Aki-Utsu; b-positive |
| 19 | Summary of the post-event series | none stated; code: one b over the in-between period, maximum after the second event | SILENT in text | first; median; mean; max; min; single b over a period |
| 20 | Time at which the colour is read | none stated | SILENT | 1 d, 7 d, 30 d, end; or continuously with "any window" and "most windows" rules |
| 21 | Inequality at exactly 10 % | at least 10 % (text) against strict (code) | DIFFER | strict; non-strict |
| 22 | Rounding of b before the ratio | code only | code only | on; off |
| 23 | What "a larger event followed" means | not defined; the two positives came 28 h and about two months later, up to about 20 km away | SILENT | larger event within 5 d, 30 d, 90 d, 1 yr; within the box, 10 km, 20 km, 50 km |
| 24 | Restart rule | on a second, larger event | PRINTED | restart only on a larger event; on any M >= 6 |
| 25 | Yellow in the score | left out | PRINTED | left out; counted as wrong; reported separately |
| 26 | Unusable sequences in the score | left out | PRINTED (by the arithmetic) | left out; counted as "no call" |
| 27 | What makes a sequence usable | a value judged stable, no criterion | SILENT | at least 1 valid window; at least 100 valid windows; reference from own box required |
| 28 | Uncertainty band | bootstrap (captions); Shi & Bolt (code) | DIFFER | not used in the colour either way |

---

## D. Sizes a simulation needs

Numbers from sources outside the reserved periods unless marked. Where a number comes from a reserved-period case it is marked [R] so that it can be stripped.

**Windows and counts**
- Npre 250; Npost 400; minimum 50 above Mc (GW19 Methods; CODE). 2018: 150 and 400; fallback 300 (G18).
- Fallback sample for the first Kumamoto event reached 17 km from the epicentre (GW19 Methods 6b).
- b-value maps: nearest 250 events per node before, 400 after, grid 2 km, radius up to 15 km (GW19 Methods).
- Kumamoto: more than 27,000 aftershocks of M >= 1 after the M 7.3 (Nanjo et al.).
- Background counts in a box: [R] of order 1150 to 1300 events above M 1 over 39 years in one California box, about 22 per year above completeness; with a later start date and a double correction, fewer than 100 (GW21, GWV20).
- Aftershock rate jump: a factor of about 1000 in the a-value after a mainshock (G18 section 3; GW19 main text speaks of resolutions 1000 to 10,000 times higher).
- Records analysed: five years before and five (extended to 15) years after in the stack (G18); two years after in GW19.

**Completeness**
- Pre-cut at M 1.0 (GW19 Methods 5 and mapping I).
- Kyushu: Mc about 0.5 to 1 in normal times, rising to about 3 right after the first Kumamoto event (Nanjo et al.).
- Code's fixed cut after a second event: 1.8 (CODE).
- Central Italy: detection worsening from about ML 1.5 to 2.5 during bursts (Lombardi 2022).
- [R] One California case: background Mc near 1.2; up to about 1.8 for about 12 h after an M 6.4; up to 3.3-3.5 after an M 7.1, recovering in about three days; a template-matching catalogue reached about 0.7 (GWV20).
- Correction +0.2; +0.4 for post-event maps (GW19 Methods).

**Durations**
- Blind times: 3 d (Amatrice), 1 d (Norcia, code), 1 h or 0.05 d (Kumamoto M 6.5), 1 d text or 2 d code (Kumamoto M 7.3). [R] 12 h and 48 h; 1 h and 24 h with a better catalogue (GWV20).
- Time between foreshock and mainshock: 28 h (Kumamoto, GW19); two months (Amatrice to Norcia, GW19; 24 August to 30 October 2016 is 67 days); two days (Tohoku, GW19). [R] about a day and a half in the 2019 California case (GWV20).
- Distance between the paired events: about 20 km (Amatrice to Norcia, GW19).
- Peak of the stacked b increase: one to two months after the mainshock; b stays high for years (G18 section 3).
- Base rate quoted: about 5 % chance of a larger event within five days and 10 km (GW19 Introduction).

**Sizes of b and of its changes**
- Stack: about +20 % after a mainshock (G18 abstract says 20-30 %); about +40 % for M >= 7 and +20 % for M < 7; +30 % within 2 km, +20 % from 2 to 15 km, +5 % from 15 to 25 km (G18 sections 3-4).
- Stack: about -10 % in the months to days before mainshocks, from only 8 sequences with a pre-mainshock series (G18 section 3).
- Amatrice box: 1.2 before, 0.98 between, 1.9 after, with Shi & Bolt sigma 0.05, 0.03, 0.23 (GW19 Fig. 1c).
- Norcia box: 1.3, 0.82, 1.5; sigma 0.04, 0.02, 0.07 (GW19 Fig. 1d).
- Kumamoto M 6.5 box: 0.83 (text says 0.8), 0.71, 1.0; sigma 0.05, 0.03, 0.09 (GW19 Fig. 2c).
- Kumamoto M 7.3 box: 0.81, 0.72, 1.1; sigma 0.07, 0.04, 0.06 (GW19 Fig. 2d).
- Tohoku, 12 km: 0.62, 0.44, 0.9; sigma 0.03, 0.05, 0.09 (GW19 Fig. 3a).
- Changes as the authors state them: Amatrice -18 % then +59 %; Norcia box -37 % then +15 %; Kumamoto M 6.5 box -14 % then +20 %; Kumamoto M 7.3 box -11 % then +36 % (EGU2020 slides). Table 1 gives 83 %, 116 %, 88 %, 138 % for the four scored entries.
- Table 1 spread across 29 entries: 83 % to 191 %; yellow entries 92 % to 107 %.
- INFERRED scale of pure sampling noise: for Aki's estimator the relative standard error is about 1/sqrt(n): 14 % at n = 50, 10 % at n = 100, 7 % at n = 200, 5 % at n = 400. Li & Luo state 10 % at n = 100 and a 95 % interval near plus or minus 20 % (via summariser). The published sigmas above (0.02 to 0.23) correspond to roughly 2 % to 12 % of b.
- [R] Values for the 2019 California case exist in the abstract of GWV20 and in GW21; not copied here.

**Fault dimensions** (for a geometric simulation): strike-slip length about 25 km at M 6.4 and 68 km at M 7.1, width about 9 and 14 km (DC21, from Wells & Coppersmith); about 6 km long at M 5.5 (GWV20).

**Synthetic set-up used by others** (Li & Luo, via summariser): an M 7 mainshock, true b = 1.0, ten days, about 7000 aftershocks of M >= 2 generated and about 2500 left after short-term incompleteness; for the traffic-light test about 1600 events after removing the first day; magnitude noise of 0.05 (0.25 for the smallest events).

---

## E. Earthquakes of reserved years that I saw

California from 1998-01-01 (strictly from 2007-01-01); Nepal and Türkiye from 2022-01-01.

| Earthquake | Year | Strict period? | Where | Kind of result shown |
|---|---|---|---|---|
| Hector Mine, California | 1999 | no | GW19 Table 1 and the archive table | a delta-b percentage and a colour |
| San Simeon, California | 2003 | no | GW19 Table 1 and the archive table | a delta-b percentage and a colour |
| Parkfield, California | 2004 | no | GW19 Table 1; G18 Fig. 1 caption and text | a delta-b percentage and a colour; in G18 the worked example, with before and after b-values and a percentage change |
| El Mayor-Cucapah (Baja California; in the authors' California set) | 2010 | yes | GW19 Table 1 and the archive table | a delta-b percentage and a colour |
| Ridgecrest M 6.4, California | 2019 | yes | GWV20; DC20; GW21; DC21; EGU2020 slides; INGV press release; EGU blog; Temblor; reading list | b-values and percentage changes in the in-between period, colours from two groups, time series described, Mc and blind-time choices, a parameter scan, a Monte Carlo over choices, an aftershock probability |
| Ridgecrest M 7.1, California | 2019 | yes | same sources; also named in the Eos highlight on b-positive | b-values and percentage changes after the event, conflicting colours from two groups, reference b-values from two groups, Mc history, blind-time choices |
| Kahramanmaraş doublet, Türkiye | 2023 | yes | Li & Luo (2024), via summariser | b-values from three estimators for the early aftershocks and a statement about a windowed time series; no traffic-light colour |

Also seen, inside the G18 stack without names: the 15 usable California sequences of G18 must include the 1999-2010 events above; only the stacked curves are described.

Not in a reserved region or period, listed for completeness: Ridgecrest M 5.8 of 1995 (GWV20, colour and percentage); Puerto Rico 2019-2020 (DC20, GW21, DC21); all Japanese, Italian and Alaskan rows; Costa Marchigiana, Italy 2022 (Li & Luo); Yangbi, China 2021.

Nepal: no earthquake seen in any source.

Named in the reading list but not opened by me: the Marmara 2025 preprint and the two Kahramanmaraş b-value papers.

---

## F. Does any published synthetic null exist?

**I found none.** No source I opened runs the FTLS procedure (reference from a background, blind time, 400-event windows, per-window Mc, plus or minus 10 %) on catalogues simulated with constant b and reports how often each colour appears.

What comes nearest:

1. **Li & Luo (2024), GJI 237, 1554** (read via summariser; numbers need a second check). 1000 synthetic aftershock catalogues of an M 7 with true b = 1, short-term incompleteness and magnitude noise, first day removed, about 1600 events each. They ask whether the estimate falls within plus or minus 10 % of the **true** b, citing the GW19 rule. Correct in 58.3 % of catalogues for maximum likelihood, 83 % for b-positive, 44.9 % for the K-M slope; all three correct together in 35.6 %, none in 10 %. With an AIC test instead: 75.4 %, 87.4 %, 62.8 %. This is a one-estimate-per-catalogue test against the known truth. It has no estimated reference, no windows, no box, no foreshock label, and does not split the misses into "red" and "green".
2. **DC20 Monte Carlo.** 1000 draws over expert choices on one real sequence. It measures sensitivity to choices, not behaviour under a null.
3. **GWV20 parameter scan.** A grid over pre-cut Mc and blind time on one real sequence.
4. **Lombardi (2021, 2022, 2024).** Significance of b differences calibrated on many simulated samples; applied to Italian sequences; concludes a fixed percentage threshold is unreliable. Not the FTLS rule end to end.
5. **Marzocchi et al. (2020).** Analytic and simulated biases of Aki's estimator (finite sample, binning, truncation, incompleteness). Summary only read.
6. **GW19's own chance statement** (below 1 %). It assumes a 5 % base rate and treats colours as if a wrong call had no chance of arising from noise; it is arithmetic, not a simulation.
7. **Biondini et al. (2025).** A b-based alarm (b-positive below 0.9) scored against ETAS and a foreshock model on Italian data with Molchan diagrams. A real-data comparison with a proper reference model, not the FTLS and not a constant-b simulation.

Not readable by me, and possibly relevant: the full text of G24 (may contain synthetic checks of b-positive); van der Elst (2021); Rudolph & DeSalvio (2021); EGU24-6097.

---

## G. My own doubts

1. **No Extended Data, no list of the 58.** The open PDF of GW19 has none, and the G18 supplement was refused. Everything I say about which sequences are in the 58, and why 29 or more dropped out, rests on totals.
2. **Counting "29".** I read 29 as 25 + Amatrice + Norcia + Kumamoto foreshock + Kumamoto mainshock. The paper's wording about adding the foreshock values could also be read as 27 + 2. The table supports my reading; the Fig. 5 caption's "27" does not fit either.
3. **Whether Norcia and Kumamoto M 7.3 are among the 58.** Under a Gardner-Knopoff filter they would not be independent events. They are nonetheless scored as two of the 18 correct negatives. So the 21 scored entries are not 21 independent sequences.
4. **The summary statistic.** My claim that the in-between colour uses one b over the whole interval and the after colour uses the maximum of the series comes from the code for two sequences, supported by the wording of GWV20. For the 25 single-mainshock rows nothing is stated. If they used the maximum, green is favoured by construction, since the maximum of a long noisy series exceeds its typical value.
5. **Code against text.** I read the Matlab without running it. Points I am least sure of: that the in-between b uses the overall mode + 0.4 (I trace `Mc_bulk2(...,0.2)` then `+corr_post`); that fewer than 50 in-between events would silently reuse the background b; the effect of rounding.
6. **Linearity inequality.** G18's text says an index of 1 or more is linear; the code says 1 or less. I followed the code.
7. **What "followed by a larger event" means.** Table 1 lists Joshua Tree (23 April 1992, M 6.1) as green and Landers (28 June 1992, M 7.3) as a separate green; both dates and magnitudes are printed. From memory, unconfirmed: these two are commonly treated as a foreshock-mainshock pair a few tens of km apart, about as far apart in time as Amatrice and Norcia. If so, the scoring counts as a correct negative a case that another definition would count as a miss. Similar questions may apply to other nearby pairs in the table (Round Valley 1984 and Chalfant Valley 1986; Chuetsu 2004 and Chuetsu offshore 2007). I may be wrong about the distances; the paper gives no rule.
8. **"Nagano (for)".** I treat it as a slip because the archive table omits it. If it is not a slip there would be a third foreshock case, yellow and dropped.
9. **The 55 % and 68 % drops** quoted for the second events' boxes conflict with the b-values printed on the figures. I do not know which window they refer to.
10. **GWV20 is an author manuscript.** The "first hour" for plane selection and the pairing of blind times with pre-cut magnitudes (12 h with 1.7; 48 h with 1.2) are as that file prints them; the second pairing looks reversed relative to the Mc history it describes, and the typeset article may differ.
11. **Items read through a summariser** (Li & Luo, the Entropy paper, the blog, press release and news piece, the G24 and GNGTS abstracts): I did not see the page text myself. Their numbers are flagged where used.
12. **Temblor's account of Brodsky.** The claim about a three-day exclusion for Kumamoto cannot be literally right with 28 h between events; either the summary or the article has it garbled.
13. **Wells & Coppersmith coefficients** other than the strike-slip pair are from memory, unconfirmed.
14. **Reserved-period exposure.** I read values for the earthquakes listed in E, including the full Ridgecrest debate. I have kept those values out of B and D except for blind-time and Mc choices, which are marked [R]. Whoever chooses rules for a real test in California should not rely on my judgement of what is "reasonable" there.
15. **A caution for the null design, not a finding.** With constant b and independent magnitudes, the colour after an event and the later occurrence of a larger event are not automatically independent: a sample that happens to be rich in large events has a low estimated b and also triggers more. I did not see this quantified for the FTLS anywhere.

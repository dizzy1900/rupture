# Reader A: the foreshock traffic light as a procedure

> Changed on 2027-01-01 after the review of the result: one result for a 2019 California sequence was removed from step 12 and marked, and one quotation was turned into a paraphrase. The earlier text is in commit `1042881`.


Written 2027-01-01 by the session that leads this work, before it had seen reader B's record. Nothing was computed. No earthquake row, catalogue or data file was opened. Papers are paraphrased; at most 15 words are quoted from any one source.

Short names: **GW2019** is Gulia & Wiemer (2019, *Nature* 574:193, doi 10.1038/s41586-019-1606-4) [`contested`]. **G2018** is Gulia, Rinaldi, Tormann, Vannucci, Enescu & Wiemer (2018, *GRL* 45:13,277, doi 10.1029/2018GL080619) [`single-study`]. **DC2020** is Dascher-Cousineau, Lay & Brodsky (2020, *SRL* 91:2843, doi 10.1785/0220200082) [`single-study`]. **Comment** and **Reply** are the 2021 exchange in *SRL* 92(5) (doi 10.1785/0220200428 and the authors' answer). **GWV2020** is Gulia, Wiemer & Vannucci (2020, *SRL* 91:2828, doi 10.1785/0220190307) [`single-study`].

## A. What I could open

| Source | What | Where |
|---|---|---|
| GW2019 | the published article with its Methods, whole | ETH Research Collection, handle 20.500.11850/371470, marked open access |
| GW2019 | Extended Data, Supplementary Information, peer-review file | **not found open**; the article text refers to them |
| GW2019 | code and data | **not opened.** The record doi 10.3929/ethz-b-000357449 is one ZIP of 3.7 MB called "Data", which holds the catalogues with the MATLAB code. A dataset of real earthquakes is outside what this task may open. What the code does is known to me only through DC2020, the Comment and the Reply |
| G2018 | the published article, whole; not its supplement | OSTI, purl 1510760 (the eScholarship and Earth-prints copies are the same text or its preprint) |
| DC2020 | the published article, whole | NSF public access, purl 10197709 |
| Comment | the accepted manuscript, whole | University of Bologna, handle 11585/854900 |
| Reply | the published article, whole | NSF public access, purl 10323501 |
| GWV2020 | the accepted manuscript: all of the method and results, the discussion skimmed | Earth-prints, handle 2122/13679 |
| Gulia et al. (2024, *SRL* 95(6), doi 10.1785/0220240163) | **not opened**: the repository page refused; a search summary says it uses the b-positive estimator and adds six sequences | |
| EGU24-6097, the record for 2016 to 2024 | **not opened**: the publisher's site was down (a notice of a security incident) | |
| van der Elst (2021), Lombardi (2022), Herrmann et al. (2022), Marzocchi et al. (2020), Li & Luo (2024) | not read by me; known from search summaries and the project's landscape only | |

## B. The procedure as steps

*Printed* means the source says it. *Inferred* is my reading. *Silent* means I found nothing.

1. **Which earthquakes.** *Printed* (G2018): every magnitude 6 or larger event that is not itself an aftershock by Gardner & Knopoff's windows, in four local catalogues (California, Japan, Italy, Alaska): 58 sequences (20, 35, 2, 1). *Printed* (G2018): the quantities could be defined for 31 of them (15, 14, 1, 1). *Printed* (GW2019): a "robust value" for 25, plus the first events of two sequences that were followed by a larger one, plus (by the table) the two larger ones: 29 rows in the statistics. Two more rows for one offshore sequence are shown and left out of the statistics, because the selection radius was widened to 12 km for it. *Printed* (Comment): offshore sequences are excluded. *Silent*: the years covered (the table runs from 1983 to 2016); depth limits; what "robust" means; why 29 of 58 fail (G2018 gives sparse background as the usual reason); how many of the 58 were followed by a larger event.
2. **The box.** *Printed* (GW2019 Methods 1 to 3): two rectangles from the global moment-tensor solution, with length and width from Wells & Coppersmith by magnitude and rake, placed on the local network's hypocentre. Events within 3 km of each plane are counted, and the plane with more early aftershocks is the box. How much aftershock time decides the plane: one to several hours in GW2019 (paraphrase); the first hour in GWV2020; the first 24 hours in the Comment, which admits this was not documented. G2018 instead picks, for each sequence, the distance between 3 and 10 km with the highest density of early aftershocks. *Printed* (Comment): depth is limited to 3 km above and below the plane. When a larger event comes, everything restarts on its plane, with a new reference from the new box.
3. **The reference b.** *Printed* (GW2019 Methods 4 to 6): the catalogue before the event, from a start date that is an expert's choice (2012 for both case studies; 1981 for California in the Comment and GWV2020). Cut at magnitude 1, then at an overall completeness from maximum curvature. If the box holds at least `Npre` events (250; 150 in G2018): a series of windows of `Npre` events moved one event at a time, each with its own completeness (maximum curvature plus 0.2), at least 50 events above it, a linearity check, and b by maximum likelihood; **the reference is the median of the series**. If not: the `Npre` events nearest the epicentre give one value (out to 17 km in one case study; G2018 says the closest 300). *Printed* (Reply, on the code): in the authors' program the background is pre-cut at the overall maximum-curvature value, the period between the two events at that value plus 0.2, and the period after the second event at a number written into the program; each window then adds 0.2. The Comment describes the same as "overall minus 0.2" for the background against "overall" for aftershocks.
4. **After the event.** *Printed*: windows of `Npost` = 400 events, moved one event at a time, plotted at the time of the window's last event; the same completeness step, minimum of 50 and linearity check. The per cent difference from the reference is computed. *Silent*: **which number of the series becomes the one value of the table.** The text and the figures give, for the period between two large events, the b of all its events taken together. For the other 25 rows nothing says whether it is a mean, a median, the first value, the largest, or the b of all events, nor over what length of time (the paper analyses two years of aftershocks; its maps use two weeks; G2018 finds the peak at one to two months).
5. **The blind time.** *Printed* (GW2019 Methods 7): the first part of the sequence is removed; its length "is an expert's choice". Used: 3 days after a magnitude 6.2; 1 hour after a 6.5 and 1 day after the 7.3 that followed it; in GWV2020, 12 hours after the first event with a pre-cut at 1.7, and 48 hours after the second with a pre-cut at 1.2, later 1 hour with a denser catalogue. DC2020 used 0.05 days and 2 days and sampled 0.01 to 0.5 days and 0.5 to 5 days. *Printed* (G2018), a rule instead of a choice: remove events until the completeness curve of Helmstetter et al. (2006), which depends on the magnitude of the event, has fallen to the pre-cut level.
6. **Completeness.** Maximum curvature on the window plus 0.2 (GW2019, G2018). For the maps only: plus 0.4 after the event. DC2020 applied 0.4 in total; the Comment calls that an error, the Reply says it follows the program's treatment of the period that matters most. Magnitude bin: *silent*; 0.1 is what the figures suggest.
7. **The estimator.** Maximum likelihood (Aki; with Utsu's half-bin term in DC2020's formula), uncertainty after Shi & Bolt, and a bootstrap band in the figures. No test of significance enters the colour.
8. **Minimum numbers.** 50 events above completeness in a window (both papers). `Npre` events in the box for a series. GW2019 says the result does not depend critically on `Npre` between 150 and 300 or `Npost` between 250 and 500. The linearity check is that of Tormann et al. (2014); G2018 prints its pass condition with the inequality the other way round from how I remember that paper, so its direction is **open**.
9. **The colours.** *Printed*: green if the difference is +10 % or more, red if −10 % or less, yellow (orange in the Methods) between. The paper calls the 10 % "somewhat arbitrarily" chosen, and it is chosen in the paper that shows the two cases. *Silent*: whether the colour is read once, at a stated time, or from the whole period once the outcome is known. For a foreshock case the period ends at the larger event, which is known only afterwards; DC2020 makes the same point.
10. **What counts as right.** *Printed* (GW2019): yellow is neutral. Red before a larger event is a success, red with none following is a false alert, green with none following is a correct negative, green before a larger one would be a miss. The table's 29 rows: 18 green, 8 yellow, 3 red. Two red rows are the first events of the two case studies; the third red row is a false alert. So **accuracy = (2 + 18) / (2 + 18 + 1 + 0) = 20 of 21**. The 58 are the candidates, not the denominator. The rows after the two larger events count among the 18 correct negatives. One yellow row carries the mark "(for)" although the text says only two were followed by a larger event; I cannot resolve it. The paper expects more than 80 % of all sequences to be green; its table has 18 of 27.
11. **What changed later.** GWV2020 keeps the method, calls the start date the only free parameter in one place and names completeness, no-alert time and sample size as expert choices in another, and adds a scan over pre-cut and no-alert time. It states that below completeness b is lower, "an expected bias due to incompleteness". The Comment says the same: with the completeness of the aftershocks set too low, an "erroneous red alert" results. The 2024 version (unread) is said to replace the estimator by b-positive and to automate the choices.
12. **The critics.** DC2020: the result turns on the reference b, on completeness that changes with time, and on choices left to the analyst; over 1,000 draws of those choices for one sequence [result for a reserved-period earthquake, removed from the committed copy on 2027-01-01 after the review of the result]. A low b before a large event is partly self-fulfilling. The hypothesis was formed and tested on the same data. The Comment answers with six deviations (start date, a doubled completeness margin, a circle instead of the box, one hour instead of 24 for the plane, no depth limit) and says a fair test must run the unchanged method; the Reply accepts two as deviations and shows the other four to be choices the paper leaves open. Both sides end by asking for a prospective test under agreed rules.

## C. Open choices

| Choice | What the sources give | Range for a null |
|---|---|---|
| The one value of a row | silent (4) | b of all events of the period; mean of the series; median; first window |
| Length of the period after a mainshock | 2 weeks, 1 to 2 months, 2 years | 14 days, 30 days, longer if affordable |
| Blind time after the first event | 1 hour, 12 hours, 3 days; or the 2006 curve | 1 hour, 12 hours, 3 days, the rule |
| Blind time after a mainshock | 1 day, 2 days; 0.5 to 5 days; or the rule | 1 day, 2 days, 5 days, the rule |
| Completeness margin | 0.2; 0.4 in the maps and in DC2020 | 0.2 and 0.4 |
| Pre-cut | overall maximum curvature, lower by 0.2 for the background, or a hand-set number | with and without the 0.2 difference |
| `Npre`, `Npost` | 250 (150), 400; 150 to 300, 250 to 500 | 150 and 250; 250 and 400 |
| Reference | median of a series, or one value from the nearest events | both, by the printed rule; start date as a length of background |
| Linearity check | applied; direction unclear | on and off |
| Plane and box | 1 to 24 hours; 3 km, or 3 to 10 km | not simulated unless the world has places |
| When the colour is read | silent | at the end of the period (as published); at fixed times after the event (as a real-time user must) |
| Follow window for "a larger one came" | none stated; 28 hours and 67 days in the two cases | 30 days; shorter and longer beside it |

## D. Sizes a simulation needs

Background: from fewer than 250 events in the box to about 1,300 above magnitude 1 over 39 years; reference periods of 4 years (both case studies) to 39 years. Background completeness near 1.0 to 1.5 in the best networks; after a magnitude 6 to 7 event it rises by 0.5 to 2 units for 12 hours to 3 days (GWV2020). Gaps between the first and the larger event: 28 hours, about 34 hours, 2 days, 67 days. Published changes: about −10 to −20 % between the two events in the first event's box (the table's two rows: −17 % and −12 %), +20 % on average after a mainshock (G2018: 20 to 30 %, peak at 1 to 2 months, 40 % for magnitude 7 and more). Standard errors printed beside single b values: 0.02 to 0.09, so 3 to 10 %.

## E. Earthquakes of reserved periods that I saw

California from 1998 on is reserved here (strictly from 2007), and Nepal and Türkiye from 2022. I saw results for these, and so should choose no rule for a real test of this method:

- Hector Mine 1999, San Simeon 2003, Parkfield 2004, El Mayor-Cucapah 2010: each one's difference and colour in GW2019's table; Parkfield's b before and after in G2018's figure text.
- Ridgecrest 2019, both events: b values, differences, colours, blind times, pre-cuts and event counts, in DC2020, the Comment, the Reply and GWV2020.
- Nothing for Nepal or Türkiye.

No value of these is written in this file or used to set a rule.

## F. A published null?

I found none that runs the traffic light on catalogues with a constant b. A search summary says van der Elst (2021) [`single-study`] shows on synthetic aftershock catalogues that incompleteness and windowing bias b in the direction of the proposed signal; I have not read it.

## G. My doubts

- I did not see the authors' program. Where the Reply and the Comment describe it differently, I cannot tell which is right.
- The Extended Data may answer step 4 and the "(for)" mark.
- I read G2018 in its published form but not its supplement.

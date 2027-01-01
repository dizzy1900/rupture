# Reading list: Foreshock Traffic Light System (Gulia & Wiemer 2019)

> Committed copy, 2027-01-01. Compiled by a search agent for the second reader. The lead changed nothing except this note and one place marked "removed from the committed copy". A second place was removed and marked after the review of the result (the earlier text is in commit `126da29`). Evidence tags: Gulia & Wiemer (2019) [`contested`], with Dascher-Cousineau, Lay & Brodsky (2020) [`single-study`] as the published rebuttal. "Code read" in item 3 means: the program files were read out of the public archive by partial requests; the catalogue files beside them were not fetched.

Compiled 2027-01-01. Status key:

- **FULL**: fetched and full text confirmed (read, or text-extracted and searched; "skimmed" = keyword search only).
- **ABSTRACT**: abstract or metadata only.
- **REFUSED**: the server refused; no other route tried.
- **PAYWALLED**: paywalled, no open copy found.

No earthquake catalogue or data file was downloaded. Only code, readme files and the file tree were read from the authors' code archive.

## Synthetic null test: none found

I found no study that runs the traffic light on constant-b synthetic or ETAS catalogues and reports how often green, orange and red come out. This is the result of about 30 web searches plus Crossref, Zenodo and GitHub lookups, not proof of absence. Three closed items could hold something partial (van der Elst 2021; Gulia et al. 2024; Li & Luo 2024). EGU abstract pages were down (Copernicus security incident). Nearest relatives: items 22, 23, 26 and 31.

## A. The method: primary sources

### 1. Gulia & Wiemer 2019, Nature paper. FULL
Gulia, L. & Wiemer, S. (2019). Real-time discrimination of earthquake foreshocks and aftershocks. Nature 574, 193-199. doi:10.1038/s41586-019-1606-4
- Open copy (ETH Research Collection, published PDF, non-commercial use): https://www.research-collection.ethz.ch/server/api/core/bitstreams/be1426dc-e94b-4677-89d6-985a0fc211d3/content (record handle 20.500.11850/371470)
- Methods: Wells & Coppersmith planes from GCMT; events within 3 km; plane with most aftershocks; Mc by maximum curvature +0.2; at least 50 events above Mc; linearity test; Npre 250 (else nearest 250), Npost 400; blind time is expert choice; reference is the median of the pre-event b series; green above +10 %, red below -10 %, else orange; restart after a second mainshock.
- Scoring: 29 sequences with a value in Table 1 (18 green, 8 yellow, 3 red), yellow dropped, 2 TP, 1 FP, 0 FN, 18 TN, accuracy 0.95. Tohoku excluded. The text's "25 plus two foreshock values" and Fig. 5 caption's "27" do not plainly reconcile with 29.

### 2. Publisher page, Extended Data, supplements. PAYWALLED article; source-data files are open
- https://www.nature.com/articles/s41586-019-1606-4 (preview only).
- The page links "Source Data" for Figs 1, 2, 3 and 5, not opened because they are data files (existence checked by HTTP HEAD):
  - https://static-content.springer.com/esm/art%3A10.1038%2Fs41586-019-1606-4/MediaObjects/41586_2019_1606_MOESM1_ESM.xls (also MOESM2, MOESM3 `.xls`, MOESM4 `.xlsx`)
- I saw no Extended Data figures or supplementary PDF linked.

### 3. Authors' code and data archive. FULL (code read)
Wiemer, S. & Gulia, L. (2019). Data related to "Real-time discrimination of earthquake foreshocks and aftershocks". doi:10.3929/ethz-b-000357449
- https://www.research-collection.ethz.ch/entities/researchdata/919b5331-2e0d-4659-a1f8-aafe34a1312b
- Zip: https://www.research-collection.ethz.ch/server/api/core/bitstreams/c7e6db4c-116f-4ae8-9131-adfce848e514/content . It holds catalogues as well as `code/Run_TLS_Gulia_Wiemer.m` and `code/src/*.m`.
- Covers only Amatrice, Norcia and the two Kumamoto boxes; no code for the many-sequence table.
- Code versus Methods (my reading of the code, not run; check before relying):
  - Reference is `round(nanmean(bpre),1)`, a mean rounded to 0.1, whereas Methods says median.
  - Background pre-cut is Mc-0.2, post-event pre-cut is Mc, then each window adds +0.2.
  - First-event colour uses one b over the whole in-between period, not the time series.
  - Second-event colour uses the **maximum** of the post-event b series (`bpostmax2=max(bpost2)`).
  - The catalogue after the second event is cut at a fixed M 1.8.
  - Strict limits: red if ratio < 90, green if > 110. The header comment's description of red is garbled.
  - Blind times (days): Amatrice 3 and 1; Kumamoto 0.05 and 2. Background starts 2012.

### 4. News & Views. PAYWALLED
Brodsky, E. E. (2019). Determining whether the worst earthquake has passed. Nature 574, 185-186. doi:10.1038/d41586-019-02972-z
- https://www.nature.com/articles/d41586-019-02972-z (preview only). Second-hand account (Temblor, open): https://temblor.net/earthquake-insights/can-science-tell-when-a-large-earthquake-will-be-followed-by-an-even-larger-one-10056/
- Bears on blind time: per Temblor, it points to subjective choices, including very different exclusion windows between sequences.

### 5. Gulia et al. 2018, GRL (the 58-sequence stack). FULL
Gulia, L., Rinaldi, A. P., Tormann, T., Vannucci, G., Enescu, B. & Wiemer, S. (2018). The effect of a mainshock on the size distribution of the aftershocks. GRL 45, 13277-13287. doi:10.1029/2018GL080619
- https://www.osti.gov/pages/servlets/purl/1510760 ; also ETH: https://www.research-collection.ethz.ch/server/api/core/bitstreams/61efc592-f5b4-4671-87c6-08b4e46e7dfd/content
- 58 independent (Gardner-Knopoff) M>=6 sequences, 31 usable; box distance chosen from 3-10 km by aftershock density (the 2019 paper says 3 km); pre window 150 (2019: 250), post 400; regional reference from 300 events (2019: 250); extra STAI removal after Helmstetter et al. (2006). Its stated linearity criterion (NLI >= 1 is linear) is the reverse of the code's (<= 1).
- **Supplement** (Text S1, Figs S1-S4): REFUSED (Wiley returned 403); not in either open PDF.

## B. The authors' later work

### 6. Gulia, Wiemer & Vannucci 2020, Ridgecrest. ABSTRACT (open deposit would not serve the file)
Pseudoprospective evaluation of the foreshock traffic-light system in Ridgecrest and implications for aftershock hazard assessment. SRL 91(5), 2828-2842. doi:10.1785/0220190307
- Record: https://zenodo.org/records/5076000 (lists the text PDF and figures). The PDF returned HTTP 500 and 429 on repeated tries. **Worth retrying later**: it is a legitimate open deposit.
- Colours and percentage changes for both events [result for a reserved-period earthquake, removed from the committed copy]. Details of its choices are visible in items 7 and 9 (background from 1981; 3 km box; 24 h to pick the plane).

### 7. INGV press release on item 6. FULL (news)
https://ingv.it/en/urp-press/Press-office/Press-releases/The-first-earthquake-traffic-light-test-was-successfully-carried-out
- Fault plane built after the first 24 h; sensitivity to Mc and the no-alert time; preliminary versus later high-resolution catalogue.

### 8. Gulia et al. 2024, automated b-positive version. PAYWALLED
Gulia, L., Wiemer, S., Biondini, E., Enescu, B. & Vannucci, G. (2024). Improving the foreshock traffic light systems for real-time discrimination between foreshocks and aftershocks. SRL 95(6), 3579-3592. doi:10.1785/0220240163
- Abstract only: https://www.research-collection.ethz.ch/handle/20.500.11850/706424 ("metadata only").
- b-positive, automated from one hour after an M>=6, six more sequences said to agree. Windows and minimum numbers not visible.

### 9. Gulia & Wiemer 2021, Comment. FULL
Comment on "Two foreshock sequences post Gulia and Wiemer (2019)". SRL 92(5), 3251-3258. doi:10.1785/0220200428
- Accepted manuscript: https://cris.unibo.it/bitstream/11585/854900/4/Text_Gulia_WIemer_final_draft_with_figures.pdf (record: https://zenodo.org/records/5233161)
- The most explicit statement of the intended procedure: plane from the first **24 h** (not stated in 2019); depth limited to 3 km from the plane; background Mc not double-corrected; process restarts at a larger event; offshore and M<6 excluded; magnitude homogeneity check (b versus cut-off) before accepting a case.

### 10. Conference items on the authors' record
- EGU2020-7590 slides: FULL, https://presentations.copernicus.org/EGU2020/EGU2020-7590_presentation.pdf (skimmed).
- EGU24-6097, "The performance of the Foreshock Traffic Light System for the period 2016-2024": not readable, https://meetingorganizer.copernicus.org/EGU24/EGU24-6097.html shows only an outage notice. Retry after 2027-01-06.
- EGU21-8220 (Ridgecrest application): doi:10.5194/egusphere-egu21-8220, not opened.
- EGU blog summary by the authors' side: FULL, https://blogs.egu.eu/divisions/nh/2020/11/09/the-earthquake-traffic-light/

### 11. Gulia, Wiemer, Biondini, Schorlemmer & Enescu 2026, Kumamoto 2026. ABSTRACT (metadata only)
The 2026 Kumamoto sequence: the first real-time test for the Foreshock Traffic Light System. Zenodo dataset, doi:10.5281/zenodo.24015352 (CC BY 4.0)
- https://zenodo.org/records/24015352
- Two CSV b-value time series, not opened (data). No description, method or outcome on the record.

## C. Independent tests and criticisms

### 12. Dascher-Cousineau, Lay & Brodsky 2020. FULL
Two foreshock sequences post Gulia and Wiemer (2019). SRL 91(5), 2843-2850. doi:10.1785/0220200082
- https://par.nsf.gov/servlets/purl/10197709
- Ridgecrest and Puerto Rico; Monte Carlo over background start (2000-2012), plane choice, Mc correction (0.1-0.3), blind times (0.01-0.5 d foreshock, 0.5-5 d mainshock). Expert choices move the colour by more than the b uncertainty; [result for a reserved-period earthquake, removed from the committed copy on 2027-01-01 after the review of the result]. Varies choices on real data, not a null test.

### 13. Dascher-Cousineau et al. 2021, Reply. FULL
SRL 92(5), 3259-3264 (DOI not confirmed by me).
- https://par.nsf.gov/servlets/purl/10323501
- Defends four of six alleged deviations; documents that code and text differ on Mc corrections; notes no guidance for simultaneous orthogonal ruptures; gives their modified code listing.

### 14. van der Elst 2021, b-positive. PAYWALLED / REFUSED
B-positive: a robust estimator of aftershock magnitude distribution in transiently incomplete catalogs. JGR Solid Earth 126, e2020JB021027. doi:10.1029/2020JB021027
- Wiley 403; abstract-level record at https://pubs.usgs.gov/publication/70222946 . OpenAlex and Semantic Scholar list no open copy.
- Foreshock b drops partly survive but are smaller; possibly too subtle for real-time alarms.

### 15. Nanjo et al. 2022, Kumamoto revisit. FULL (preprint)
Nanjo, K. Z., Izutsu, J., Orihara, Y. & Kamogawa, M. Changes in seismicity pattern due to the 2016 Kumamoto earthquake sequence and implications for improving the foreshock traffic-light system. Tectonophysics, doi:10.1016/j.tecto.2021.229175
- https://arxiv.org/pdf/2104.01598
- Splitting the in-between activity by fault area gives yellow and green where the paper had red: box choice matters.

### 16. Lombardi 2022/2023, Italian sequences. FULL
Lombardi, A. M. Anomalies and transient variations of b-value in Italy during the major earthquake sequences: what truth is there to this? GJI 232, 1545-1555. doi:10.1093/gji/ggac403
- https://www.earth-prints.org/bitstream/2122/15782/1/ggac403.pdf (skimmed)
- Argues the b changes may reflect chance, data inhomogeneity and estimator inefficiency; test of b against a reference median.

### 17. Lombardi 2021 (JGR) and 2024 (GJI), the statistical framework. FULL
- JGR 2020JB021242: https://www.earth-prints.org/bitstream/2122/14689/1/2020JB021242.pdf (skimmed)
- A statistical framework for detection of b-value anomalies in Italy, GJI 237, 729-740, doi:10.1093/gji/ggae068: https://www.earth-prints.org/bitstream/2122/16852/1/ggae068.pdf (skimmed)
- Normalized-distance test with synthetic calibration of significance; useful for deciding when a b change exceeds noise. Not an FTLS null test.

### 18. Herrmann, Piegari & Marzocchi 2022. FULL
Revealing the spatiotemporal complexity of the magnitude distribution and b-value during an earthquake sequence. Nat. Commun. 13, 5087. doi:10.1038/s41467-022-32755-6
- https://pmc.ncbi.nlm.nih.gov/articles/PMC9424211/
- Central Italy 2016-17: density clustering instead of fault boxes, Lilliefors completeness, N >= 50. Shows how the choice of volume drives b changes.

### 19. Marzocchi, Spassiani, Stallone & Taroni 2020. FULL
How to be fooled searching for significant variations of the b-value. GJI 220, 1845-1856. doi:10.1093/gji/ggz541
- https://www.earth-prints.org/server/api/core/bitstreams/f55bb850-a1e8-45d3-b985-8e333525994e/content (skimmed)
- Finite-sample, binning and maximum-magnitude biases that produce spurious b changes; bears on minimum numbers and significance.

### 20. Godano, Tramelli, Petrillo & Convertito 2024. FULL
Testing the predictive power of b value for Italian seismicity. Seismica 3(1). doi:10.26443/seismica.v3i1.1084
- https://seismica.library.mcgill.ca/article/download/1084/1270/7904 (skimmed)
- Alternative completeness method applied to foreshock/aftershock discrimination; search summary says it agrees for Amatrice-Norcia (not verified in text).

### 21. Biondini et al. 2025, alarm test in Italy. FULL
Pseudo-prospective earthquake forecasting experiment in Italy based on temporal variation of the b-value. GJI 240, 1755-1772. doi:10.1093/gji/ggaf005
- https://cris.unibo.it/bitstream/11585/1006255/2/ggaf005.pdf (skimmed)
- Low-b alarm compared with ETAS and other references by area skill score; a related hypothesis, not the FTLS rule.

## D. Estimator and incompleteness work with synthetics

### 22. Li & Luo 2024. REFUSED
Can we obtain reliable seismic b-values for real-time catalogues? GJI 237(3), 1554. doi:10.1093/gji/ggae124
- https://academic.oup.com/gji/article/237/3/1554/7638213 (403). Indexes list it as CC BY open access, so a person with a browser may well be able to read it.
- From search snippets only: random synthetic aftershock catalogues with STAI and magnitude error; questions b from small samples that the 10 % rule relies on. **Priority to obtain.**

### 23. Lippiello & Petrillo, b-more-positive. FULL (preprints)
- https://arxiv.org/pdf/2306.09574 and https://arxiv.org/pdf/2504.04663 ; published version: https://seismica.library.mcgill.ca/article/download/1689/4019/38684 (Seismica 5(2), doi:10.26443/seismica.v5i2.1689) (skimmed)
- Estimator behaviour on incomplete ETAS-type synthetics; no traffic-light colour counts.

### 24. Prabowo & Petrillo 2026; Prabowo et al. 2026. FULL (preprints)
- https://arxiv.org/pdf/2610.13380 (replenishment and b estimators on incomplete synthetics)
- https://arxiv.org/pdf/2610.13147 (declustering and foreshock counts on ETAS)
- Useful for building a null generator; neither mentions the traffic light (skimmed).

### 25. Mizrahi, Nandan & Wiemer, declustering and size distribution. FULL (preprint)
- https://arxiv.org/pdf/2012.09053
- Selection effects on b in real and synthetic catalogues; no traffic light.

### 26. Geffers, Main & Naylor. ABSTRACT for the article; FULL for the related thesis
Biases in estimating b-values from small earthquake catalogues: how high are high b-values? GJI (2022), doi:10.1093/gji/ggac028
- Edinburgh thesis: https://era.ed.ac.uk/bitstreams/5e43c54d-e848-4b80-83e8-263323f8e5ce/download (skimmed)
- Small-sample bias from synthetics; relevant to minimum numbers.

## E. Other applications and variants

### 27. Optimized traffic light with AIC, Yangbi 2021. FULL
Entropy 25(5), 759 (2023). doi:10.3390/e25050759
- https://pmc.ncbi.nlm.nih.gov/articles/PMC10217739/
- 300-event windows, bootstrap, delta-AIC > 2, +/-10 % on median background; one sequence; no synthetics.

### 28. Alhan & Khabat, Marmara ML versus ETAS. FULL (preprint, unreviewed)
- https://eartharxiv.org/repository/object/13850/download/24711/ (skimmed)
- Uses an FTLS overlay as context on 2025 sequences; two cases only.

### 29. Eastern Tibet b-value study. FULL
Frontiers in Earth Science (2024), doi:10.3389/feart.2024.1335938
- https://www.frontiersin.org/journals/earth-science/articles/10.3389/feart.2024.1335938/pdf (large file; skimmed)
- b before large events; cites the FTLS, does not test its rule as far as the search showed.

### 30. Volcano traffic light borrowing the 10 % rule. FULL (preprint)
- https://assets-eu.researchsquare.com/files/rs-7431942/v1/270cbe998e27abb80ce6118b.html
- Real volcano catalogues only; marginal.

### 31. Kahramanmaras 2023 b-value studies. FULL (no FTLS test seen)
- https://www.nature.com/articles/s41598-023-45073-8.pdf ; https://www.nature.com/articles/s41598-023-50837-3.pdf
- Context only.

## Not found

- A traffic-light test on Kaikoura 2016, Noto 2024, Iceland or Greece.
- A public repository for the 2024 automated code (GitHub search: none; Zenodo search: none).
- An open copy of items 4, 8, 14, or of the 2018 GRL supplement.
- A Spassiani et al. (2023) paper that tests the traffic light (only a conference poster on real-time b for the 2022 Marche sequence surfaced in search; not opened).

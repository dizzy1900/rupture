# Literature record: four searches, 2026-12-31

What four agents reported, each blind to the others. **These are their words, not checked line by line.** The review quotes only what it says it checked.
`OPENED` in each entry says whether the full text, the abstract or only a search summary was read. "My arithmetic" is the agent's. Status tags follow `docs/RESEARCH_LANDSCAPE.md` § 1.1.
Entries name results on California after 2007 and on the Nepal and Türkiye windows; `RESERVED` marks them. Some shaped a recommendation; `docs/PROGRAMME_REVIEW.md` § 7 lists them.

# By method

## Sornette D., Petrillo G., 30 Nov 2026, 'Earthquake magnitude dependence: Scale invariance through local broken scaling', arXiv:2611.41350v1
https://arxiv.org/abs/2611.41350 · claim · single-study, preprint (one month old; no independent reproduction found) · full-text
- EFFECT: Magnitude score only, conditional on the observed time and place. 2019-2022: +94.50 nats over local GR, +84.73 over separate background/offspring GR, +24.84 over a smooth mother-dependent GR ('2.60 x 10^-3 nats per event', sequence-clustered SE 10.46). Untouched 2023-2025: +8.82 +/- 4.56 nats over the smooth law (one-sided p = 0.0265). 2008-2015 backcast: +22.75 +/- 7.70. Rate-based completeness cuts reduce 24.84 to 7.55 and 8.25 nats (SE 4.48, 4.82). Implied probability that a direct offspring exceeds its mother: 1.54x GR at 2 units above threshold, 2.25x at 3 units. At scored M>=2.5: -1.3 to 1.8 nats (N=1110), i.e. no power. My arithmetic: 84.73/9568 = 0.009 nats/event over GR.
- SAMPLE: 9,568 scored events ML>=1.5 in 5,309 linked components (1 km / 1 day), 2019-2022; 5,986 events 2023-2025; 15,841 events 2008-2015; one rectangle in Southern California. Two swarms (Westmorland, Calipatria) hold 17.4% of targets and 59.8% of the gain; removing their cell leaves 8.68 nats over 6,310 targets.
- RESERVED: YES, entirely: fitted on 2016-2018 and scored on 2008-2015, 2019-2022 and 2023-2025 in Southern California. Any Rupture test must use another region.
- BEARING: T5, and it changes the 'neural magnitude prediction beyond GR' closed door from closed to contested. It is the only new method found whose total evidence exceeds 4 nats out of sample with sequence-clustered errors and a fixed, three-parameter functional form. It is testable cheaply elsewhere. The main threat is residual incompleteness (T2): stricter cuts remove two thirds of the gain.

## Berman N., Zlydenko O., Gilon O., Matias Y., Bar-Sinai Y., 2026, 'Earthquake magnitudes depend on seismic history, as revealed by a neural network analysis', Scientific Reports 16, 21076, doi 10.1038/s41598-026-48563-7 (was arXiv:2408.02129)
https://www.nature.com/articles/s41598-026-48563-7 · claim · contested (now peer-reviewed; the repository still cites the preprint) · full-text
- EFFECT: 'approximately 0.07 bit per earthquake on average over the GR benchmark' (about 0.05 nats, my conversion); about 0.15 bits per earthquake in one Japan sub-region; 3.7 bits for the Ridgecrest mainshock. The baseline is GR and quasi-stationary GR variants, not ETAS; the authors name an ETAS-type benchmark as future work.
- SAMPLE: Southern California, Japan and New Zealand catalogues; I skimmed rather than read the text and did not extract a test-event or independent-sequence count.
- RESERVED: Yes in part: the highlighted Southern California test event is Ridgecrest 2019. Japan and New Zealand do not touch the reserved data.
- BEARING: T5. Update the citation and tag. The per-event gain is about 5 times the two-branch law's gain over GR (0.009 nats) at different thresholds and catalogues, which suggests that some of it is catalogue state or incompleteness rather than triggering memory. That is my inference and is untested.

## Zhuang J., Petrillo G., Zhan C., Wu S., 2025, talk abstract 'On magnitude dependence in earthquake clustering' (Academia Sinica); the paper is cited by Zhuang & Sornette 2026 as Zhan et al. 2026, 'Negligible magnitude dependence in real seismicity', submitted
https://www.earth.sinica.edu.tw/storage/talks/on-magnitude-dependence-in-earthquake-clustering-1760490011RcSto.pdf · rebuttal · negative-result, unverified (talk abstract only; the paper is listed as submitted and I could not find it) · abstract
- EFFECT: 'we find no statistically significant evidence of magnitude dependence in clustered seismicity once catalog incompleteness is controlled'; no number or upper bound is given
- SAMPLE: unknown in the abstract; the Zhuang & Sornette review text, as returned by search, says several high-quality California catalogues
- RESERVED: Probably (California catalogues); the period was not seen
- BEARING: T5. Directly opposes Berman 2026 and Mikami & Hatano 2026. The null comes without a stated detectable gain, so it cannot exclude 0.0026 nats/event. Petrillo is an author on both this null and the positive two-branch claim, so the disagreement is about functional form and power as much as about data.

## Mikami S., Hatano T., 10 Dec 2026, 'Earthquake magnitude clustering revealed by information gain', arXiv:2612.16266v1
https://arxiv.org/abs/2612.16266 · claim · single-study, preprint · full-text
- EFFECT: 'up to approximately 0.1 bit (about 7%) per event' relative to GR, reached in the group following the largest preceding magnitudes; relative gain 'of order 10^-3-10^-2'; in the Hakone swarms 'approximately 2% higher likelihood' on average. In-sample Kullback-Leibler divergence against shuffled catalogues, with no train/test split described.
- SAMPLE: Four catalogues: Southern California (M>=2.0), Hakone (0.5), Wakayama (1.0, within 2 sigma of the shuffled benchmark), Campi Flegrei (0.5). Event counts are in a supplement I did not open.
- RESERVED: Southern California is one of four; its period was not seen. Hakone, Wakayama and Campi Flegrei do not touch the reserved data.
- BEARING: T5. Not a forecast result, and the headline 0.1 bit is a maximum rather than an average. The authors say 'we cannot completely rule out' residual incompleteness. It is useful mainly because three of its catalogues are outside California.

## Tian W., Stockman S., Zhan C., Zhang Y., Werner M.J., 21 Dec 2026, 'Flexible Seismology-Informed Neural Point Processes Improve Earthquake Forecasting' (Seis-DeepSTPP), Research Square, doi 10.21203/rs.3.rs-12093596/v1
https://www.researchsquare.com/article/rs-12093596/v1 · claim · single-study, preprint (ten days old) · full-text
- EFFECT: Temporal gain over full-history plain ETAS: 0.037 (ComCat), 0.077 (SCEDC), 0.023 (SanJac), 0.026 (WHITE) nats/event; SaltonSea not significant. Outside the major aftershock sequences these become -0.011, 0.036, -0.009, 0.012. Spatial: no significant difference in 4 of 5, significantly worse on WHITE. Next-day: 0.192 nats/day over ETAS-SMOOTHING-V0, but -0.036 to -0.020 nats/day relative to the leading CSEP models (ETAS-ADAPTIVE and ETAS-HW-KERNEL variants).
- SAMPLE: Five EarthquakeNPP California catalogues. In four, one post-mainshock interval holding 5-25% of test events supplies 55-136% of the net gain (Ridgecrest: 25% of events, 65% of gain, in SCEDC). Next-day test: 579 M>=3.95 events, 3,987 days. Confidence intervals resample events, not sequences.
- RESERVED: YES: all test periods are California 2014-2021 and the next-day test is August 2007 to June 2018
- BEARING: T5. It supersedes 'no neural point process beats ETAS' for the temporal score and partly closes the gap the repository named (a neural model run through CSEP-style next-day tests). It does not test ETAS-I; I searched its text for the term and found none. The authors themselves offer incompleteness as an explanation. The effective sample is about one sequence per catalogue. The decisive ETAS-I comparison remains open, but its prize is at most a few hundredths of a nat per event.

## Bayona J.A., Serafini F., Silva F., Iturrieta P., Savran W.H., Herrmann M., Marzocchi W., Maechling P.J., Werner M.J., 2026, 'Select earthquake forecasting models demonstrate consistency with prospective decadal observations in California', Nature Communications 17, 9444, doi 10.1038/s41467-026-76243-7
https://www.nature.com/articles/s41467-026-76243-7 · replication · established (fully prospective, multi-institution evaluation) · full-text
- EFFECT: Binary information gain per activated cell over the time-invariant HKJ-ADAPTIVE-M2: about 1.25 for STEP (Aug 2007-Jan 2009), nearly 5.85 for STEP and ETAS (Jan 2009-Sep 2010, El Mayor-Cucapah), 2.12, 0.81 (Brawley swarm), 4.16 and 4.05 for the ETAS/kernel ensembles (Jan 2013-Jul 2016), about 1.9 (Oct 2016-Aug 2018). Newer ensembles beat their parents 'although not always statistically significantly'; Bayesian-weighted ensembles did not beat their components.
- SAMPLE: 51,625 next-day forecasts, 27 models, 597 Mw>=3.95 earthquakes, August 2007 - August 2018. Later windows hold 24 to 108 events in 12 to 65 activated cells.
- RESERVED: YES: the whole evaluation is California 2007-2018
- BEARING: T3 and T5. This is the largest truly prospective gain found, and it is clustering against a static map, not a new method against ETAS. The leader changes from window to window, which shows how few independent sequences decide a ranking. ETAS-SMOOTHING-V0 is a weak ETAS; the kernel and adaptive variants are the baseline to beat. The baseline list for T5 should include them.

## Mansilla Sanchez R., Mansilla Corona R., 16 Sep 2026, 'Pooling ETAS triggering parameters across subduction margins: forecast transfer, estimator stability and sequence-limited skill in Mexico', arXiv:2611.12890v1
https://arxiv.org/abs/2611.12890 · method · single-study, preprint · full-text
- EFFECT: ETAS over spatial Poisson: 1.45 bits per earthquake, cluster-resampled interval [-0.03, +2.75], against an independent-event interval of [+0.535, +1.510] nats. Removing the top clusters one by one gives 1.003, 0.484, 0.127, 0.013 nats/event. Pooled foreign parameters against local fits: +0.0334 [+0.0002, +0.0670] nats/event. Local annual refitting minus a frozen pooled law: -2.07 nats/year [-6.92, +1.15].
- SAMPLE: Mexico holdout: 101 M>=5 events, two clusters carrying 90% of the signed gain. Pooling: 3,210 training earthquakes on eight subduction margins; 909 events in 686 clusters in the leave-one-margin-out comparison.
- RESERVED: No (Mexico and subduction margins)
- BEARING: T3 and T5. The clearest published demonstration of the project's own lesson: even ETAS against Poisson is not significant on 101 events once whole clusters are resampled. Event-level bootstraps, as in the neural paper above, cannot be trusted. It also shows that sequence- or region-specific refitting is worth hundredths of a nat, not tenths.

## Nandan S., Kamer Y., Ouillon G., Hiemer S., Sornette D., 2020/2021, 'Global models for short-term earthquake forecasting and predictive skill assessment', Eur. Phys. J. Special Topics, doi 10.1140/epjst/e2020-000259-3
https://www.research-collection.ethz.ch/server/api/core/bitstreams/cd10ee62-bead-4b0e-abde-c2e10a296dad/content · claim · single-study (same group behind the related California result; no independent replication found) · full-text
- EFFECT: ETAS with an Omori exponent that grows with magnitude beats ETAS with a constant kernel 'almost always ... statistically significantly' for M>=5 and M>=6. Sizes appear only in figures, so the number is unknown to me. The significance test is a paired t-test over windows.
- SAMPLE: 362 consecutive 30-day pseudo-prospective windows worldwide; the average is about 137 M>=5 and 13 M>=6 earthquakes per month since 1990; period January 1981 - October 2019
- RESERVED: Partly: a global test ending in 2019 includes California from 2007 and Nepal 2015
- BEARING: T5, and an idea outside the present tracks. A one-parameter change to ETAS with the widest event base found, in M>=5 targets rather than M2 aftershocks. The companion California paper (Nandan et al. 2022, arXiv:2104.04592, 368 windows) says the kernel beat the null in nearly all 25 settings and that the combined kernel plus two-branch model beat the other three models in 24 of 25; the two-branch law on its own underperformed at low target magnitudes.

## Mizrahi L., Nandan S., Wiemer S., 2021, 'Embracing Data Incompleteness for Better Earthquake Forecasting', JGR Solid Earth, arXiv:2105.00888
https://arxiv.org/abs/2105.00888 · claim · single-study (already recorded; reopened only for its effect size) · full-text
- EFFECT: At target M>=3.1, mean gain over plain ETAS of 0.97 nats per 30-day window (0.94 for the variant that only adds triggering by small events). Plain ETAS itself gains 49,246 nats, or 5.62 per earthquake, over smoothed Poisson. By my arithmetic: 0.97 x 243 windows is about 236 nats over about 8,760 events, or roughly 0.03 nats/event. For targets M>=3.5 to 5.0, 'almost no model significantly outperforms any other'.
- SAMPLE: about 243-244 consecutive 30-day windows, January 2000 - January 2020, California; the gain falls during El Mayor-Cucapah and Ridgecrest
- RESERVED: YES: 13 of the 20 test years are California from 2007
- BEARING: T5 and T2. The incompleteness gain (about 0.03 nats/event) is the same size as the neural gain over plain ETAS (0.023-0.077). That is what one would expect if both repair the same defect, though the settings differ and this is not a test. The gain vanishes for targets of M>=3.5.

## van der Elst N.J., Hainzl S., 14 Sep 2026, 'ETAS-positive: Extracting unbiased epidemic-type aftershock models from incomplete earthquake catalogs', BSSA, doi 10.1785/0120260082
https://www.usgs.gov/publications/etas-positive-extracting-unbiased-epidemic-type-aftershock-models-incomplete · method · single-study · abstract
- EFFECT: No forecast score in the abstract. Synthetic tests: nearly unbiased parameters from highly incomplete catalogues, where classical estimates are strongly biased. In Southern California the productivity exponent approaches the b value.
- SAMPLE: synthetic catalogues plus Southern California; counts unknown
- RESERVED: Probably (Southern California); the period was not seen
- BEARING: T2 and T5. A second incompleteness-robust baseline alongside ETAS-I that needs no detection model. If alpha approaches b, plain ETAS fits under-predict productivity after large events. I found no pseudo-prospective test of it; that is an opening, but the expected gain is of the order of the ETAS-I gain.

## Han M., Mizrahi L., Wiemer S., 2025, 'Towards a harmonized operational earthquake forecasting model for Europe', NHESS 25, 991-1012, doi 10.5194/nhess-25-991-2025
https://nhess.copernicus.org/articles/25/991/2025/nhess-25-991-2025.pdf · claim · single-study · full-text
- EFFECT: All ETAS variants beat a time-independent model, significantly for most. The three best were basic ETAS, b-positive ETAS, and b-positive ETAS with a fault/hazard-informed background; basic ETAS was among the highest scores, so the hazard-model background gave no clear gain. The mean-gain values are in a figure and were not read.
- SAMPLE: 7 years of consecutive 1-day windows (2015 on), Europe. The largest jump comes from one sequence, the M6.8 Ionian Sea earthquake of late 2018.
- RESERVED: Possibly: the European region and post-2015 window may include western Turkiye events (the 2020 Aegean M7.0 is discussed); not Nepal or California
- BEARING: T5, and the idea of adding faults or strain to the background. The best available evidence outside California that hazard-model backgrounds do not measurably improve 1-day forecasts, and again a ranking driven by one sequence.

## Serafini F., Bayona J.A., Silva F., Milner K., Field E.H., Werner M.J., 2026, UCERF3-ETAS next-day evaluation, EGU26-21656; and Serafini et al., SCEC 2025 poster 189, 'Evaluation of 10 Years of UCERF3-ETAS Next-day Forecasts'
https://central.scec.org/node/59750 · claim · single-study, unverified (conference abstracts only) · abstract
- EFFECT: SCEC abstract: outperforms all models in the CSEP database 'in most periods'. The EGU abstract, seen only through a search summary, says positive gains in most periods, zero or negative during swarms against models with a non-parametric part. No numbers given.
- SAMPLE: Daily forecasts August 2008 - August 2018, 100,000 simulated catalogues each; 15,227 M>=2.5 earthquakes (SCEC) or 17,655 (EGU, search summary)
- RESERVED: YES: all California 2008-2018. The SCEC abstract calls it retrospective; the EGU title material calls it pseudo-prospective.
- BEARING: T5. The best evidence that a faults-plus-ETAS hybrid can lead, but unquantified and not prospective. Swarms are the consistent failure regime of triggering models, here and in the neural paper.

## D'Alessandro A., 3 Sep 2026, 'PISAS v1.0: A Physics-Informed Neural Surrogate for Earthquake Productivity and Aftershock-Sequence Modeling', EGUsphere, doi 10.5194/egusphere-2026-4241
https://egusphere.copernicus.org/preprints/2026/egusphere-2026-4241/egusphere-2026-4241.pdf · negative · single-study, preprint · abstract
- EFFECT: Predicting 30-day productivity at origin time: R^2 0.454 out of fold, 0.534 on the 2020-2025 test, but only 3.9%, 5.0% and 4.3% lower error than a magnitude-only linear model. The decay exponent has near-zero or negative explained variance.
- SAMPLE: 175 independent global sequences, 2000-2025
- RESERVED: Possibly: global sequences 2000-2025 are likely to include California, Nepal and Turkiye mainshocks; the list was not checked
- BEARING: Sequence-specific forecasting. One of the few studies that counts independent sequences. Almost everything predictable about productivity before aftershocks arrive is mainshock magnitude. This argues against a track on pre-sequence neural productivity from catalogue features.

## Alim I., v2 22 Oct 2026, 'Evaluating Neural Probabilistic Forecasts of Sparse Earthquake Counts: What Survives a Careful Evaluation', arXiv:2605.21437v2
https://arxiv.org/abs/2605.21437 · negative · negative-result, single-study, preprint · full-text
- EFFECT: The network's gain over a linear model with cell intercepts is 3.4% of deviance (p = 0.57 over five test years) and comes from one cell-week of 4,420; without it the network is 0.7% worse. Network against ETAS: 0.11% (p = 0.95). Poisson-count ETAS expects 0.72 busy cell-weeks where six occurred (factor 8.3, p = 0.00009); one dispersion parameter, or simulating within-week chains, repairs it.
- SAMPLE: Tian Shan and Pamir, M>=4.5, 144 weeks, 2,448 cell-weeks; six busy cell-weeks in five distinct weeks; blind test 2024 - September 2026
- RESERVED: No
- BEARING: T3 and T5. A clean non-California negative for a neural count model. The tail failure is a flaw of Poisson counts and not of simulated ETAS, so it matters for calculated-count grids and Poisson scoring and is not a predictability gain.

## Candidate questions
{
"question": "Does the magnitude of the triggering earthquake inform the size of the next one? Score the two-branch magnitude law of Sornette & Petrillo, with the kink fixed at the mother's magnitude, against GR and against their smooth mother-dependent law, in catalogues outside California.",
"plausible_effect": "Published, California only: 0.009 nats/event over GR (derived from 84.73 nats / 9,568 events), and 0.0015-0.0026 nats/event over the smooth law. On the last figure, 4 nats needs roughly 1,500 to 2,700 events; stricter completeness cuts would raise that by about three times. If real, the chance that an event triggers a larger one is 1.54x to 2.25x the GR value, which is the quantity foreshock warnings use. Per event this is smaller than T5's gains; the total evidence and the decision value are what could be larger.",
"units_available": "Tens of thousands of M>=1.5-2 events in thousands of clusters should exist in Japan, New Zealand and Italy; this is an expectation, not counted here. The California test had 5,309 components for 9,568 events. For large targets (M>=5) the units are few and the paper has no power even at M>=2.5.",
"data_and_cost": "Public national catalogues, well under 5 GB, and the existing ETAS weights; a magnitude-only score needs no simulation, so CPU hours. Requires a pre-registered completeness rule and a null simulation with short-term incompleteness.",
"strongest_objection": "The gain falls from 24.84 to about 8 nats under rate-based completeness cuts, 60% of it comes from two Brawley-area swarms, and a neural test by Zhan et al. reports no dependence. A positive result at small magnitudes may be catalogue state, and says nothing measured about large earthquakes."
}
{
"question": "Does an Omori decay that slows or steepens with mainshock magnitude, p(M), improve global M>=5 forecasts over constant-kernel ETAS, tested by an independent group on windows after October 2019 with the reserved regions removed?",
"plausible_effect": "Unknown in nats: the 2020 paper reports significance in nearly every setting but gives sizes only in figures. A gain of 0.01 nats/event over the available events would give well over 4 nats.",
"units_available": "About 137 M>=5 earthquakes per month worldwide, so about 85 monthly windows and roughly 11,000 events from November 2019 to December 2026 before exclusions; the number of independent sequences is much smaller and must be counted first.",
"data_and_cost": "Global ComCat M>=4, under 1 GB; a global ETAS fit with an added kernel parameter plus simulation or calculated counts; CPU days to a few weeks.",
"strongest_objection": "A paired t-test over windows does not handle domination by a few great earthquakes (Tohoku-type windows). The kernel also alters early-time decay, where incompleteness after large events mimics a magnitude-dependent p. No one outside the proposing group has replicated it."
}
{
"question": "How much of every published gain over ETAS survives when whole sequences, not events, are resampled? Rescore released neural, ETAS-I and CSEP per-event scores with a sequence bootstrap and report the number of sequences that carry the gain.",
"plausible_effect": "No forecasting gain; it bounds everyone else's. In Mexico, sequence resampling turned a [+0.535, +1.510] nats interval into [-0.019, +1.908], and removing three clusters took the gain from 1.003 to 0.013 nats/event. In the newest neural paper, one interval per catalogue supplies 55-136% of the net gain.",
"units_available": "Whatever the papers release: five EarthquakeNPP catalogues and 27 CSEP models with 597 events. Effective sequences probably number in the tens or fewer.",
"data_and_cost": "Already public (Zenodo and CSEP archives); CPU hours.",
"strongest_objection": "Almost all of it is California from 2007, which the project has reserved, so it could only be done as a methods audit under a separate decision. The result is likely to be 'not enough sequences' and adds no predictability."
}
{
"question": "Can a time-varying background rate beat ETAS during swarms, across many swarms rather than one?",
"plausible_effect": "Unknown. Swarms are the one regime where strong models consistently lose: UCERF3-ETAS gains are zero or negative there, and the neural model loses on the 2016-17 Brawley swarm. USGS work found ensembles beat individual models, on single-swarm case studies.",
"units_available": "No multi-swarm pseudo-prospective study was found, so there is no published count. Japan, Italy and Iceland catalogues would have to be searched for swarms above completeness.",
"data_and_cost": "Public catalogues; CPU days; needs a rule for declaring a swarm in real time that does not use its later history.",
"strongest_objection": "Retrospective swarm definition is itself leakage, targets are mostly small, and a background rate updated on recent counts may only be repackaged clustering. It overlaps T6."
}
## Searches that found nothing
Diffusion, transformer-Hawkes or large-language-model catalogue forecasters scored against ETAS: nothing beyond QuakeGen (already recorded), QuakeGPT (trained on simulated ETAS-type catalogues, no score over ETAS seen) and Seis-DeepSTPP
A pretrained global earthquake-catalogue foundation model with information gain over ETAS: none found
Any neural or hybrid model scored against ETAS-I or ETAS-positive, 2025-2026: none found; the gap in T5 is still open
A 2024-2026 study of Bayesian or sequence-specific ETAS updating scored by information gain over many sequences: none found; only an EGU 2023 abstract on one sequence (Turkiye-Syria 2023), older Greek and Italian case studies, and the Mexico pooling preprint
Independent replication of the magnitude-dependent Omori kernel or the two-branch magnitude law outside California: none found
A 2025-2026 comparison of Coulomb rate-and-state or other physics hybrids with ETAS over many sequences: none found; only 2010s-2020 single-sequence studies
A 2025-2026 prospective result for strain-rate or fault hybrids: none found. Older results, from search summaries only: multiplicative hybrids gained up to more than 0.5 per earthquake retrospectively in California, then none was significantly better than the HKJ baseline prospectively (EGU 2021 abstract); GEAR1 gained about 0.5 over strain-only forecasts in a roughly six-month global test
New CSEP Italy or New Zealand prospective results for forecasts issued 2024-2026: none found
Numerical entropy or predictability-limit estimate for a real region: none found. Zhuang & Sornette (arXiv:2607.26918) gives the framework; I searched its text and saw no regional values
A multi-swarm pseudo-prospective test of time-varying background ETAS with information gain: none found
EEPAS or EEPAS-ETAS hybrid prospective results from 2024-2026: none found
## Could not be opened
Zhan et al. 2026, 'Negligible magnitude dependence in real seismicity' (listed as submitted; no public copy found)
EGU26-21656 page (redirected to the Copernicus home page; content seen only in a search summary)
Stockman PhD thesis 'Enhancing earthquake forecasting', University of Bristol (HTTP 403)
Dervisi et al. 2025, Earth, Planets and Space 77, 185, doi 10.1186/s40623-025-02241-6 (paper not opened; press releases say the machine-learning models perform similarly to ETAS on 24-hour forecasts after M4+ events, with no numbers)
van der Elst & Hainzl 2026 full text (only the USGS abstract page was opened)
Sornette & Zhuang 2026 comment on positive magnitude-difference correlations (cited as a preprint, not looked for)
Figure-only numbers were not read: mean gains in Nandan et al. 2020/2021 and 2022, and in Han et al. 2025
Supplementary tables of Seis-DeepSTPP (test-event counts and exact confidence intervals) and of Mikami & Hatano (event counts)

# By observable

## Okada M., Uchida N., Aoki S. (2012). Statistical forecasts and tests for small interplate repeating earthquakes along the Japan Trench. Earth Planets Space 64, 703-715, doi 10.5047/eps.2011.02.008
https://www.aob.gp.tohoku.ac.jp/~uchida/paper/2012OkadaEPS.pdf · claim · single-study; 2008 and 2009 forecasts posted on a web site before or early in the target year (page says posted July 2008, April 2009, March 2010); no independent-group replication found · full-text
- EFFECT: 12-month yes/no forecasts, lognormal-Bayes renewal vs exponential (Poisson) with the sequence's own mean interval. Log-likelihood difference R = 13.9 (2006-07), 13.5 (2008), 7.09 (2009), total 34.5. Mean log-likelihood -0.574 vs -0.669; Brier 0.197 vs 0.238. My division: about 0.095 nats per forecast, about 0.19 nats per sequence that had an event.
- SAMPLE: 93 + 127 + 145 = 365 scored sequence-years (177 with an event), Japan Trench M about 2.75+, July 2006 to Dec 2009; 163 more forecasts for 2010 unscored in this paper. Mean CV of intervals 0.47. Sequences recur across years, so there are far fewer than 365 independent units.
- RESERVED: no (Japan)
- BEARING: Changes the premise that evidence is always short: about 34 nats, well above the 4-nat bar, on a near-prospective test. But the null is not clustering-aware. The 2009 forecasts were rejected by the consistency tests, 'mainly due to a large slow slip event on the plate boundary triggered by two events with M 7.0 and M 6.9': shared aseismic loading correlates the sequences. Not found in ROADMAP or RESEARCH_LANDSCAPE by keyword search.

## Tanaka M., Okada M., Uchida N. (2017/2018), Zisin: dependence of forecast performance on number of recurrences, small repeating earthquakes along the Japan Trench (in Japanese, English abstract; issue and DOI not checked)
https://www.aob.gp.tohoku.ac.jp/~uchida/paper/2018TanakaZisin.pdf · replication · same-group re-analysis, retrospective · full-text
- EFFECT: Lognormal models 'better than that of the Exp-pin model for almost all cases'; tendency to underestimate probabilities; 2009 and 2010 forecasts rejected in most cases. Score table values did not extract, so per-forecast gains unknown.
- SAMPLE: 524 forecasts from 166 sequences, 2006-2010, 2 to 5 prior events used per forecast
- RESERVED: no
- BEARING: Repeater renewal gain survives with only 2 to 5 past intervals, but degrades in years with large afterslip or slow slip. That failure is where a creep-rate covariate could add skill.

## Zechar J.D., Nadeau R.M. (2012). Predictability of repeating earthquakes near Parkfield, California. Geophys. J. Int. 190(1), 457
https://academic.oup.com/gji/article/190/1/457/599472 · claim · single-study, retrospective by the authors' own statement · full-text
- EFFECT: Alarm-based area skill scores; random alarms rejected for all cases except the static approach on Set 2 (attributed to shortened intervals after the 2004 M6). Numeric scores only in Fig. 3, not read; no nats value. Authors say predictability is 'not simply a result of periodicity, or a result of clustering' but a mixture.
- SAMPLE: Set 1: 160 sequences 1987-1998.5, 524 target events. Set 2: 34 sequences 1987 to early 2010, 743 target events. Read through a page-reading tool, not line by line.
- RESERVED: yes, partly: Set 2 runs to early 2010, so its last about 3 years are California >=2007
- BEARING: Second region showing timing skill. The null is random alarms, not a clustered model. Any Rupture extension at Parkfield after 2007 would spend reserved data; use Japan, Chile or Taiwan instead.

## Rubinstein J.L., Ellsworth W.L., Chen K.H., Uchida N. (2012). Fixed recurrence and slip models better predict earthquake behavior than the time- and slip-predictable models: 1. Repeating earthquakes. JGR 117, B02306, doi 10.1029/2011JB008724
https://www.aob.gp.tohoku.ac.jp/~uchida/paper/2012RubinsteinJGR.pdf · claim · widely-used · full-text
- EFFECT: Median coefficient of variation of recurrence 0.30, of moment 0.10. Time-predictable and slip-predictable models do worse than a fixed interval.
- SAMPLE: 334 earthquakes in 45 sequences: Parkfield 25 (214 events), Japan 14 (88), Taiwan 6 (32). Aftershock-affected sequences and sequences with 'holes' were removed.
- RESERVED: possibly for Parkfield sequence ends (end date not checked)
- BEARING: CV 0.30 is selected for regularity; the unselected Japan Trench set averages 0.47 (Okada et al.). Plan with 0.47, not 0.30. Knowing the size of the last event does not help.

## McGuire J.J. (2008). Seismic Cycles and Earthquake Predictability on East Pacific Rise Transform Faults. BSSA 98(3), 1067-1084, doi 10.1785/0120070154
https://www.whoi.edu/cms/files/McGuire_BSSA_2008_48643.pdf · claim · single-study for the CV; quasi-periodicity since supported by Gong et al. 2026 · full-text
- EFFECT: Mw>=5.5 repeat times 'tightly clustered around 5 yr (with a coefficient of variation ~0:2)'; no overlapping pair closer than 4 yr; uniform-random times rejected at 99%. Separately, foreshock alarms after every hydroacoustic event beat ETAS synthetics, mostly for windows of about 30 min to 12 hr.
- SAMPLE: 16 overlapping pairs on Gofar, Discovery and Siqueiros, about 1990-2007; short-term test 46 Mw>=5.0 mainshocks 1996-2002 on six faults
- RESERVED: no
- BEARING: Largest timing gain found for M5.5-6 tectonic earthquakes. Ideal arithmetic of mine: CV 0.2 with known parameters gives about 1.2 nats per event over Poisson, so 4 nats needs only a few repeats. It also gives a frozen 2008 hypothesis with about 18 years of later data. The ETAS comparison used a branching ratio of 0.1, a weak clustering baseline.

## Gong J., Fan W., McGuire J.J., Behn M.D., Warren J.M., Roland E., Boettcher M.S., Collins J.A., Liu Y., German C.R. (2026). Predictable seismic cycles result from structural rupture barriers on oceanic transform faults. Science 392, 718-723, doi 10.1126/science.ady6190
https://www.usgs.gov/publications/predictable-seismic-cycles-result-structural-rupture-barriers-oceanic-transform-faults · claim · single-study, peer reviewed · abstract
- EFFECT: No forecast score seen in the abstract. Two barriers arrested about 15 M6 earthquakes over three decades. Press coverage (search summary only) says six main locked patches, five of them quasiperiodic. CV in the full paper unknown.
- SAMPLE: one fault (Gofar), about 15 M6 events in about 30 years
- RESERVED: no
- BEARING: New physical reason to expect the pattern to persist, but no scored forecast located. The gap a pre-registered renewal test could fill. The authors have already looked at the post-2008 events, so a test on them is pseudo-prospective at best.

## McGuire J.J., Collins J.A., Gouedard P., et al. (2012; full author list unverified). Variations in earthquake rupture properties along the Gofar transform fault, East Pacific Rise. Nature Geoscience 5, 336, ngeo1454; and Eos 'Observing a Seismic Cycle at Sea'
https://hilst.mit.edu/wp-content/uploads/2017/05/2012_nature_5-336.pdf · claim · established as events; forecasts informal and never scored · full-text
- EFFECT: Ocean-bottom instruments were deployed 'based on the regularity of EPR seismic cycles' and captured the 18 September 2008 Mw 6.0. Eos: a second deployment, with an expected window of '~1 year', captured the 22 March 2020 M6.1. Two hits out of two known, denominator of attempts unknown.
- SAMPLE: eastern asperity ruptured 1997, 2002, 2007; western asperity 1992, 1997, 2003, 2008; about 20,000 foreshocks in the week before 2008
- RESERVED: no
- BEARING: The closest thing found to successful advance timing of M6 earthquakes. At one year in five or six, two hits carry only about 3 nats (my arithmetic), with no committed registration.

## Fan W., Ingale V.V., Parnell-Turner R. (2026). Tidal Modulation of Microseismicity Increases With Seismic Coupling on Oceanic Transform Faults. Geophys. Res. Lett. 53(23), doi 10.1029/2026GL125341
https://escholarship.org/content/qt1244j1zt/qt1244j1zt.pdf · claim · single-study, published 2026-12-16 · full-text
- EFFECT: '4%-11% semidiurnal modulation' peaking at Coulomb stress maximum, with a declustering-free test. Paper cites about 2% (not significant) in California and 0.5%-1% in global stacks. Modulation ceased after the 2008 G3 M6 (D +0.044 to -0.011) but did not change around the 2020 G1 M6 (D +0.058 and +0.060).
- SAMPLE: nearly 150,000 microearthquakes, four fault segments, three transform systems; two M6 mainshocks with opposite outcomes
- RESERVED: no
- BEARING: Tides are real but almost worthless as a forecaster: a sinusoid of amplitude A yields about A squared over 4 nats per event, so about 0.0004 to 0.003 (my arithmetic). No consistent precursory change before M6. Do not open a tidal track.

## Tidal-correlation forecast for the Tonga-Kermadec trench (2022), Earth Planets Space, doi 10.1186/s40623-021-01564-4 (authors not checked)
https://link.springer.com/article/10.1186/s40623-021-01564-4 · negative · negative-result, single-study, unverified against full text · search-summary-only
- EFFECT: 'even the best forecast only had a probability gain of about 1.7'; tidal correlation changes judged not reliable indicators of large earthquakes
- SAMPLE: unknown (page redirected to a login service)
- RESERVED: no
- BEARING: Closes changing tidal sensitivity as a precursor at plate-boundary scale, at least on current evidence.

## McBrearty I.W., Segall P. (2024). Deep Learning Forecasts Caldera Collapse Events at Kilauea Volcano. JGR Solid Earth, arXiv:2404.19351
https://arxiv.org/html/2404.19351v2 · claim · single-study · full-text
- EFFECT: With the first 0.5 day of each cycle: 'the RMS residual of the null model on the validation data is 14.1 hours, compared to 3.9 hours with the GNN'. Null = mean of prior intervals. A random split lowers residuals by about 40%, so the split matters. If both errors were calibrated Gaussians that is roughly 1.3 nats per event (my arithmetic).
- SAMPLE: one volcano, one eruption; 39 cycles, first 29 train, last 10 validate; intervals 0.84 to 2.23 days
- RESERVED: no
- BEARING: T9 and T4: a real, time-ordered case where geodetic and seismic state beats a renewal clock. It is 10 test cycles of a single system and says nothing about transfer. Useful as a positive control for the scoring harness, not as evidence for tectonic faults.

## Winberry J.P. et al. (2014). Tidal pacing, skipped slips and the slowdown of Whillans Ice Stream, Antarctica. J. Glaciology
https://www.cambridge.org/core/journals/journal-of-glaciology/article/tidal-pacing-skipped-slips-and-the-slowdown-of-whillans-ice-stream-antarctica/47AAF9235736C20857C98620A9147262 · claim · established behaviour; no scored forecast found · full-text
- EFFECT: No forecast score. Inter-event 14-19 hours before high-tide events, under 9 hours before low-tide events; over 20 hours on about 40% of days in 2010/11 against about 1% in 2003/04
- SAMPLE: one ice stream; '~ 150 slip events per year' in 2010/11 for days with single slips; campaigns about 130, 40, 60 and 21 days. Page tool read 100,000 of 138,039 characters.
- RESERVED: no
- BEARING: Best natural testbed by event count with known forcing, but one patch, tidally clocked, and it drifts. Public archive of the GPS slip times not confirmed. Good harness positive control only.

## Mancini S., Werner M.J., Segou M., Baptie B. (2021; author list partly unverified). Probabilistic forecasting of hydraulic fracturing induced seismicity using an injection-rate driven ETAS model. Seismol. Res. Lett.
https://nora.nerc.ac.uk/id/eprint/530399/1/Mancini_et-al_2021_SRL_accepted.pdf · claim · single-study · full-text
- EFFECT: Injection-rate ETAS 'considerably outperform' standard ETAS in cumulative log-likelihood; values only in Fig. 5, not read. The model calibrated on well 1 and applied to well 2 'scores better than all ETAS1 models'. The best model is in-sample: 'may be difficult to attain out-of-sample'. The cross-well model 'persistently underpredicts' high rates.
- SAMPLE: two wells at Preston New Road, UK; more than 38,000 events detected at the first; one genuine cross-well transfer
- RESERVED: no
- BEARING: T5 and T6: a known external driver beats a clustering-aware baseline, the only such case found with ETAS as the null. Independent units are wells, not events: here one out-of-sample unit.

## Schultz et al. (2026; co-authors unverified). Forecasting the Rate of Induced Seismicity as a Neural Temporal Point Process. JGR Machine Learning and Computation, doi 10.1029/2025JH001052
https://agupubs.onlinelibrary.wiley.com/doi/10.1029/2025JH001052?af=R · negative · single-study, unverified against full text · search-summary-only
- EFFECT: Performance 'on par' with prior statistical models; against a modified ETAS a clear winner 'cannot be unanimously declared'. Scores not seen.
- SAMPLE: Utah FORGE and EGS Collab; number of stimulations unknown
- RESERVED: no (Utah, South Dakota)
- BEARING: T5: even with injection known, a neural point process does not beat an injection-aware ETAS. The gain is in the covariate, not in the network.

## Uchida N., Iinuma T., Nadeau R.M., Burgmann R., Hino R. (2016; author list from memory, unverified). Periodic slow slip triggers megathrust zone earthquakes in northeastern Japan. Science
https://www.aob.gp.tohoku.ac.jp/~uchida/paper/2016Science.pdf · claim · single-study, retrospective, phase fitted on the same period; not scored as a forecast · full-text
- EFFECT: '6.2 and 3.3 times as many 1984-2011 M >= 5 earthquakes occurred during the positive period' of the fitted slip-rate sinusoid (offshore and near-shore Sanriku). Extrapolated back to 1956-1983: 'about twice as high'. No comparison with ETAS seen; the periodicity check used a declustered catalogue.
- SAMPLE: 162 and 91 repeater sequences in the two Sanriku areas; up to 1515 sequences overall; best-fit periods 3.09 and 2.72 years, so only about 9 cycles in the fit
- RESERVED: no
- BEARING: T6: the largest claimed effect of aseismic transients on M5+ rates, and repeaters rather than GNSS are the sensor. It shrinks from 6.2 to about 2 outside the fitted period, the right size to plan with. Needs an ETAS null.

## arXiv:2612.23277 (December 2026; authors not retrieved). Isolating Predictable Subduction Dynamics from Noise using Physics-Based Filtering
https://arxiv.org/html/2612.23277 · claim · preprint, single-study, retrospective with refits at each start · full-text
- EFFECT: Near-station earthquakes '1.33 times more frequent inside release windows' at Hikurangi (p = 0.004), 1.20 at Boso (p=0.032), 1.23 Bungo; none at deep margins: Cascadia 0.88, Yaeyama 0.98, Cook Inlet 0.86. Slow-slip release timing better than a smoothing filter in 51% of series, worse in 31% (p = 0.02); authors say timing is not improved overall. No information gain reported.
- SAMPLE: 69 GNSS series, eleven subduction margins; 72 Hikurangi transitions
- RESERVED: no (Cascadia included: check whether any northern California stations are used)
- BEARING: T6 and T7: about 1.2 to 1.3 times the rate, on some shallow margins, not Cascadia. My arithmetic puts a 1.33 rate ratio in the order of 0.01 nats per earthquake or less, before allowing for swarms. Weakens slow slip as an earthquake forecaster.

## Petrillo G., Lippiello E., Dal Zilio L., Godano C. (2025). Q index of foreshock waveforms; GRL doi 10.1029/2025GL115466 (already in the landscape) and EGU25-14111
https://meetingorganizer.copernicus.org/EGU25/EGU25-14111.html · claim · single-study; no replication, comment or prospective test found by December 2026 · search-summary-only
- EFFECT: 10 of 11 foreshocks anomalous; 4 of 57 other events anomalous. Within this sample alarms are right 10 of 14 times.
- SAMPLE: 68 M6+ in selected regions since 2011, 11 foreshocks; the EGU abstract instead says 75 Mw6+ globally since 2010, so the sample definition is inconsistent between sources
- RESERVED: unknown and important: a 2011-on M6+ sample could include Nepal 2015, Turkiye 2023 and Ridgecrest 2019. The event list must be checked before any use
- BEARING: T6: potentially the largest gain per sequence of any waveform index, but 11 positives, and a threshold apparently chosen on them. The verdict in the landscape does not change.

## Candidate questions
{
"question": "Does a renewal model frozen on data to 2007 forecast the timing of Mw>=5.5 repeats on fast oceanic transform patches (Gofar, Discovery, Siqueiros, then slower faults such as Blanco) better than Poisson and better than a Poisson-plus-dead-time or ETAS null, in 2008-2026 and then prospectively?",
"plausible_effect": "With CV about 0.2 (McGuire 2008, 16 pairs) the ideal gain over Poisson is about 1.2 nats per repeat; with CV 0.47 it is about 0.34 (both my arithmetic, known parameters, no missed events). Parameter uncertainty and patch assignment will cut this. The gain over a dead-time null is smaller and unknown.",
"units_available": "McGuire's 16 pairs to 2007 for fitting. After that, at about 5 to 6 years per repeat, perhaps 3 repeats on each of 5 to 8 patches, so roughly 15 to 24 (my estimate, not counted). On one fault neighbouring patches may interact, so effective units are fewer. Prospectively only about 1 per year.",
"data_and_cost": "Global CMT catalogue, open. Patch assignment needs relative centroid locations from surface waves at open global stations; a few GB or less and no fee. The main cost is analyst time on relocation and a rule fixed before scoring.",
"strongest_objection": "Patches were recognised because they repeat, and the 2008-2026 outcomes are already described in Gong et al. 2026, so the test is pseudo-prospective with a known answer. Beating Poisson here confirms elastic rebound on simple faults; it does not transfer to continental faults, where Ghazoui et al. (2026, Science Advances, doi 10.1126/sciadv.adx7747; 50 lake turbidites, Lake Rara, Nepal) report near-Poisson timing, 0.90 +/- 0.091."
}
{
"question": "For small interplate repeaters outside California (Japan Trench, Chile, Taiwan), does adding the current local creep rate, measured from neighbouring repeaters or GNSS up to the forecast date, improve on a renewal model that knows only elapsed time?",
"plausible_effect": "Renewal over Poisson is measured: 34.5 nats in 365 forecasts, about 0.095 per sequence-year. The extra gain from creep rate is unknown; it is plausible because the 2009 forecasts failed through a slow slip event, and the gain fell to 7.09 nats over 145 forecasts that year. If it recovered even 0.03 nats per sequence-year, 4 nats would need about 130 effectively independent sequence-years.",
"units_available": "166 sequences and 524 forecasts for 2006-2010 in Tanaka et al.; up to 1515 sequences in Uchida et al. 2016. A 2026 global compilation (Wang, Wu, Zhou) is reported, in a search summary only, as over 4,800 sequences and about 27,000 events. Independence is limited by shared slow slip, so block by region and transient.",
"data_and_cost": "The Wang et al. compilation is on Zenodo (10.5281/zenodo.18976074), 6.0 MB, CC BY 4.0. It was not downloaded, so dates and completeness are unchecked. Catalogue-only work, days of compute at most. It contains San Andreas sequences, which must be cut at 2007.",
"strongest_objection": "Targets are M2 to M4 events of little direct value, and repeater lists are built after the fact by waveform similarity over the whole period: a sequence is in the list because it kept repeating. That selection leaks unless sequences are defined only from events before each forecast date. Missed events also mimic long intervals."
}
{
"question": "Given the known injection schedule, does an injection-driven ETAS fitted on earlier wells beat ETAS and an incompleteness-aware ETAS on wells it has never seen?",
"plausible_effect": "Reported as considerable at Preston New Road, including a cross-well transfer, but the nats value is only in a figure and was not read. During injection the rate changes by large factors, so gain per window should be far above any tectonic covariate.",
"units_available": "Independent units are wells or stimulations. Confirmed here: 2 wells at Preston New Road, one of them out of sample. Utah FORGE, EGS Collab, Basel and Soultz appear in the literature as further cases, so perhaps 5 to 10 in total (estimate). Event counts in the tens of thousands are not the sample size.",
"data_and_cost": "Catalogues and pumping records are held by operators, regulators and national data centres; access and licences not checked in this search. Small files.",
"strongest_objection": "It shows that a known driver is informative, which is accepted, and tests nothing about tectonic prediction where the driver is unseen. Its value to Rupture is as a positive control proving that the harness can detect a real covariate gain against a clustered null."
}
{
"question": "Do M>=5 interplate earthquakes off north-east Japan occur more often than ETAS expects when the repeater-derived slip rate, computed only from past data, is high?",
"plausible_effect": "Claimed rate ratios of 6.2 and 3.3 in the fitted period, about 2 in the extrapolated 1956-1983 period; 1.2 to 1.33 for slow-slip windows elsewhere. A ratio of 2 with half the time flagged is worth about 0.057 nats per earthquake (my arithmetic), so about 70 declustered earthquakes for 4 nats; at 1.33 it is about 0.010 and about 400 are needed. The effect left after ETAS is unknown.",
"units_available": "Count of M>=5 earthquakes not taken from the paper. About 9 cycles of a 3-year period in 1984-2011, which is the real limit on independence.",
"data_and_cost": "Japanese catalogue and a repeater list; free but with registration or licence terms to check. Small.",
"strongest_objection": "Repeaters speed up as afterslip of M5+ earthquakes, so cause and effect are mixed, and the period was fitted on the scored data. With about 9 cycles, dominated by the 2011 sequence at the end, a clean out-of-sample test may lack power."
}
## Searches that found nothing
Scored prospective repeater forecasts after 2010 (Japan, San Andreas, creep-rate or slow-slip covariate): only a conference abstract mentioning a 2011 test of 183 sequences; no later results found.
Formal, scored forecast for oceanic transform M6 events (Gofar, Discovery, Blanco) 2024-2026: none; only quasi-periodicity descriptions, the two OBS deployments and a claim of forecast potential in a 2026 JGR paper (Fan, 10.1029/2025JB033439).
Global count of repeating oceanic transform patches with coefficients of variation, 2023-2026: nothing found.
Forecast of Whillans Ice Stream or icequake event times, by machine learning or by tide: none found, only detection, clustering and tidal description.
Tidal phase as a covariate inside ETAS with information gain, 2024-2026: none found.
Global test of tidal correlation before large earthquakes, 2025-2026: none found.
GEAR1, WHEEL or quadtree global prospective results from 2024-2026: none found. Older results only (Strader et al. 2018; Bayona et al. 2023, about 0.5 information gain per earthquake over the 2002 New Zealand hazard model, search summary only).
GNSS strain rate as an ETAS spatial background tested pseudo-prospectively, 2024-2026: none found; older Japanese and Californian time-independent work only.
Systematic multi-earthquake search for velocity change (dv/v) before large earthquakes, 2024-2026: none found; Schaff's null for Parkfield 2004 is the main item (press release summary).
Gravity, GRACE or InSAR precursors with a global false-positive test, 2024-2026: none found.
Slow slip raising large-earthquake probability, tested on a catalogue across margins: no peer-reviewed test found; model estimates for Cascadia conflict (Mazzotti and Adams 2004, 30 to 100 times; Beeler et al. 2013, negligible, <10%, for effective normal stresses of 10 MPa or more; both search summary only).
Foreshock Traffic Light System: hit and false-alarm counts for the 2016-2024 tests or probability gain: not found. The 2024 SRL paper (95(6), 3579) reports an automated b-positive version and six additional sequences, search summary only.
Replication, comment or prospective test of the Q index: none found.
Groundwater chemistry false-alarm rate or probability gain (Skelton et al. 2024): not found; the abstract says one of three M>5 earthquakes in 2014-2023 could have been forecast.
## Could not be opened
https://core.ac.uk/download/85224488.pdf (Zechar and Nadeau PDF, 403); the journal page opened instead but its Fig. 3 scores were not readable
https://www.science.org/doi/10.1126/science.ady6190 (Gong et al. 2026 full text, 403); USGS abstract page read instead
https://agupubs.onlinelibrary.wiley.com/doi/10.1029/2025JB033433 (Wang et al. 2026 global repeaters, 403); Zenodo record page read instead
https://agupubs.onlinelibrary.wiley.com/doi/10.1029/2025JB033439 (Fan et al. 2026, westernmost Gofar, 403)
https://agupubs.onlinelibrary.wiley.com/doi/full/10.1029/2023JB026457 (Nishikawa and Nishimura 2023, ETAS with slow slip, 403); its AIC gains remain unknown
https://pubs.geoscienceworld.org/ssa/srl/article/95/6/3579/648732 (improved Foreshock Traffic Light System, 403)
https://pubs.geoscienceworld.org/ssa/bssa/article/116/4/1595/730942 (Groningen rate-model comparison 2026, 403)
https://research-information.bris.ac.uk (Strader et al. 2018 and Bayona et al. 2023 records, 403); GFZ copy timed out
https://meetingorganizer.copernicus.org (EGU24-6097, EGU26-7854: redirected to the home page)
https://www.nature.com/articles/s43247-024-01852-3 (Skelton et al. 2024, redirected to a login service)
https://link.springer.com/article/10.1186/s40623-021-01564-4 and https://link.springer.com/article/10.1186/s40623-016-0448-7 (Tonga tidal test; Kamaishi repeater forecast experiment: the first redirected to login, the second redirect not followed)
https://arxiv.org/pdf/2410.05049 (Geysers induced-seismicity model, file over the tool's size limit)
https://arxiv.org/html/2610.39393 (Nanjo et al. October 2026, b-value location claim for a 2026 M7.1 Kumamoto earthquake, 404 for the full text; abstract page only: one event, flagged in a 2019 paper I did not check, no chance probability seen)
https://earthobservatory.sg blog on the Q index (certificate error)

# By group and programme

## Bayona, Serafini, Silva, Iturrieta, Savran, Herrmann, Marzocchi, Maechling, Werner et al. (2026), Select earthquake forecasting models demonstrate consistency with prospective decadal observations in California, Nature Communications 17, doi 10.1038/s41467-026-76243-7
https://www.nature.com/articles/s41467-026-76243-7 · claim · single-study (peer-reviewed; fully prospective, multi-institution) · full-text
- EFFECT: Cumulative binary information gain per activated spatial cell (IGPA) over the time-invariant HKJ-ADAPTIVE-M2 model, by period: STEP about 1.25 (2007-09); STEP and ETAS-SMOOTHING-V0 nearly 5.85 (2009-10, El Mayor-Cucapah); STEPJAVA nearly 2.12 (2010-12); STEP 0.81 and ETAS 0.58, both NOT significant (2012, Brawley swarm); ETAS-HW-KERNEL-M2/M3 about 4.16/4.05 (2013-16); ETAS-PPE-M2 1.91, GSF-ANISOTROPIC 1.90 and ETAS-PPE-M2.95 1.67 (2016-18). KJ-SMOOTHING-V0 lost about -3.96 in the swarm period. The baseline is time-invariant, so these are gains FROM clustering, not beyond it. Differences among the leading clustering models are much smaller. All models underestimated counts on the days the Ferndale, El Mayor, Brawley and Mendocino events occurred.
- SAMPLE: 27 models, 51,625 next-day forecasts, 597 Mw>=3.95 targets, Aug 2007-Aug 2018. Per period: 69 quakes/47 cells; 214/89; 81/58; 27/15; 131/81; 38/33. The authors analyse only 5 named sequences or swarms, so independent sequences are far fewer than 597.
- RESERVED: Yes, entirely: California 2007-2018 is all the test data.
- BEARING: T3 and T5. Peer-reviewed prospective yardstick for California, published after the archive paper the project already cites. The gain changes about tenfold between periods and is set by one or two sequences. Models using smaller events were only 'slightly' better. In the pages read I found no discussion of real-time versus final catalogue input (keyword search of the page), so T1's question is still open. The authors recommend sequence-specific productivity, incompleteness handling and updating as soon as a moderate event occurs.

## Koyama & Nishikawa (posted 15 Dec 2025), Global investigation of foreshock acceleration prior to large earthquakes, Research Square, doi 10.21203/rs.3.rs-8343941/v1 (cited in the repository as Nishikawa & Koyama 2025)
https://www.researchsquare.com/article/rs-8343941/v1 · negative · single-study, negative-result, preprint · full-text
- EFFECT: Significant acceleration (>=10 foreshocks, half-duration <=5 days) before 9 of 240 large earthquakes = 3.75% (95% CI 1.73-7.00%); before randomly selected earthquakes 144 of 7,200 cases (2.08%); in ETAS synthetics 9 of 7,200 (0.13%). JMA 2/63 (3.17%) vs random 0.85%; Taiwan 2/51 (3.92%) vs random 2.22%; combined 4/114 (3.51%, CI 0.96-8.74%) vs random 1.46%, synthetic 0.09%. The authors conclude it is not explained by cascades but is also NOT more frequent before large earthquakes than before random ones. My rough arithmetic: 3.75% vs 2.08% is a ratio of about 1.8 and only about 1.3 nats in total over 240 events.
- SAMPLE: 240 M>=6.5 earthquakes worldwide 2000-2024 (ANSS, input M>=4.5) after excluding those affected by other aftershock activity; 63 JMA and 51 Taiwan M>=6.0 (input M>=2.5).
- RESERVED: Partly likely: global M>=6.5 2000-2024 spans California after 2007, Nepal 2015 and Turkiye. The text read does not say which survived the exclusion.
- BEARING: T6, and it changes the recorded verdict. ROADMAP T6 and landscape 3.6 quote only the first half (3-4%, not cascades, therefore 'live target'). The omitted half is that random earthquakes show the same thing at a statistically indistinguishable rate, so the surviving foreshock population marks aseismic transients, not impending large events. At about 9 survivors per 240, T6 is far short of 4 nats as a forecasting claim; only the physical-coincidence question remains.

## Rastin & Rhoades (2026), Global Medium-Term Earthquake Forecasting with Every Earthquake a Precursor According to Scale, Geosciences 16(7):267, doi 10.3390/geosciences16070267
https://www.mdpi.com/2076-3263/16/7/267 · claim · single-study (peer-reviewed, retrospective with a held-out period) · full-text
- EFFECT: Information gain per earthquake: PPE-EEPAS over PPE (smoothed seismicity) 0.54 in fitting and 0.81 in testing; GSR-PPE-EEPAS over GSR-PPE (smoothed seismicity plus strain rate) 0.26-0.29 fitting and 0.37-0.43 testing. ETAS was NOT compared. The PPE model fails the N-test. A 50-day lag excludes short-term clustering from the inputs. 95% limits exist only relative to GSR-PPE and only in a figure.
- SAMPLE: 85 target earthquakes 1994-2013 (fit), 19 targets 2014-2019 (test), M>=7.45, input M>=5.95, ISC-GEM. Whether targets were declustered is not stated in the part read.
- RESERVED: Partly: the global 2014-2019 test period and magnitude range cover the Nepal 2015 mainshock. California events would need M>=7.45.
- BEARING: Not on any current track. It is the largest per-event gain found here on large earthquakes with long lead, but the baseline is not clustering-aware. The gain could be ordinary long-lived aftershock and doublet clustering. Scoring against ETAS with the same 50-day lag would settle that.

## Serafini, Bayona, Silva, Milner, Field, Werner (EGU 2026), A decade-long pseudo-prospective evaluation of UCERF3-ETAS next-day seismicity forecasts, doi 10.5194/egusphere-egu26-21656
https://meetingorganizer.copernicus.org/EGU26/EGU26-21656.html · claim · single-study, unverified (conference abstract, read through Crossref) · abstract
- EFFECT: No number given. 'Positive information gains in most periods' over older prospective CSEP models; gain 'tends to be zero or negative during swarms' against models with a non-parametric component.
- SAMPLE: 17,655 Mw>=2.5 earthquakes in California; daily forecasts 1 Aug 2008-31 Aug 2018, each of 100,000 synthetic catalogues; compared with 27 CSEP models. Number of independent sequences not given.
- RESERVED: Yes, entirely California after 2007.
- BEARING: T5. Finite faults and elastic rebound add something over older ETAS and STEP. Swarms are where the ETAS family has no advantage, which agrees with the non-significant gains during Brawley in Bayona et al. (2026).

## Zhuang (2026), Evaluating New Earthquake Forecasting Models: Against a Strong ETAS Benchmark, Not an Underimplemented One, Seismological Research Letters, doi 10.1785/0220260326
https://doi.org/10.1785/0220260326 · method · single-study (opinion/method paper) · abstract
- EFFECT: No effect size. Proposes the POGA test for model comparisons: Parity of information, Optimization, Generality, Assessment. Defines 'under-implemented ETAS' as a benchmark 'unnecessarily restricted, weakly optimized, or otherwise disadvantaged'.
- SAMPLE: none (conceptual)
- RESERVED: no
- BEARING: T5 and T3. The field's ETAS authority now publishes the rule Rupture already follows (principle 3). Future T5 registrations could declare POGA compliance item by item, and referees may ask for it.

## Han, Mizrahi, Wiemer (2026), Improving Earthquake Forecasting for Europe Using Elliptic ETAS Aftershock Distribution Kernels, JGR Solid Earth 131, doi 10.1029/2026jb033834
https://doi.org/10.1029/2026jb033834 · claim · single-study (peer-reviewed; upgrades the EGU 2026 abstract cited in FORECASTER_DESIGN.md) · abstract
- EFFECT: The abstract says elliptic kernels 'can significantly improve model performance' in retrospective and pseudo-prospective tests and reduce productivity bias. No number in the abstract: unknown.
- SAMPLE: European catalogues; number of target events and sequences unknown (paper not opened).
- RESERVED: Unknown. The authors' earlier European model tested on 2015-2022, and the European hazard region includes Turkiye, so probably yes.
- BEARING: T5. The circular-kernel ETAS baseline is now beatable by a published ETAS variant, so a challenger's spatial gain must be measured against an anisotropic ETAS. The authors also warn that direction information arrives late in real time (T1).

## Han, Mizrahi, Wiemer (2025), Towards a harmonized operational earthquake forecasting model for Europe, NHESS 25, 991-1012, doi 10.5194/nhess-25-991-2025
https://nhess.copernicus.org/articles/25/991/2025/ · claim · single-study · full-text
- EFFECT: Mean information gain values are only in a figure. All ETAS variants had positive gain over time-independent Poisson; two (ETASbg,alpha and ETASUSGS) were not significant at p<0.05. Ranking changes with spatial binning. The largest gain jump comes from one sequence.
- SAMPLE: 2,558 one-day windows over 7 years (2015-2022), M>=4.6. Total targets not stated in the text read. Two sequences are named as driving results: Ionian Sea M6.8 2018 (14 events next day, over 30 in the week) and Aegean M7.0 2020 (10 events in the first week, 4 of them on the mainshock day and outside the forecast windows because of the midnight cutoff).
- RESERVED: Probably yes: the ESHM20 region over 2015-2022 includes Turkiye and the 2020 Aegean event off its coast.
- BEARING: T1 and T3. Even against Poisson, seven years of a continent could not make every ETAS variant significant, so differences between ETAS variants need more sequences. A midnight issue time lost 4 of 10 first-week events.

## Hsu, Chan, Hsieh (2026), Systematic evaluation of ETAS forecasting skill across 69 ML>=6 earthquakes in Taiwan (1999-2024), Terrestrial, Atmospheric and Oceanic Sciences 37, doi 10.1007/s44195-026-00153-w
https://doi.org/10.1007/s44195-026-00153-w · claim · single-study (retrospective) · abstract
- EFFECT: No number in the abstract. Pre-event skill 'remains limited unless preceding activity has already concentrated the seismicity rate around the impending epicenter' (example: ML 6.6 then ML 6.8 in 2022). After a mainshock, skill improves within the first hour. Scored with Molchan diagrams.
- SAMPLE: 69 ML>=6 earthquakes in Taiwan, 1999-2024 (not declustered as far as the abstract shows); targets ML>=2, 3 and 4.
- RESERVED: no
- BEARING: T3 and T5. A published count of non-reserved large events with forecasts at three issue times (before, immediately after, one hour after). A ready-made replication region outside California.

## Petrillo, Lippiello, Dal Zilio, Godano (EGU 2025), Quantifying Foreshock Anomalies: Insights from Envelope Waveforms, doi 10.5194/egusphere-egu25-14111 (companion to Lippiello et al. 2025 GRL, already recorded)
https://meetingorganizer.copernicus.org/EGU25/EGU25-14111.html · claim · single-study, unverified (conference abstract, read through Crossref) · abstract
- EFFECT: Q index from the first 45 minutes: 10 of 11 foreshock sequences identified (larger event within 10 days); 7 of 64 others misclassified. The journal version, as recorded in the repository, has 4 of 57. No clustering-aware baseline in the abstract.
- SAMPLE: 75 Mw6+ earthquakes globally since 2010, 11 of them foreshocks. The GRL version uses 68 selected events.
- RESERVED: Possibly: global events since 2010 may include California, Nepal or Turkiye. The list was not seen.
- BEARING: T6 or a new line. The same 10/11 hits come with two different sample sizes and false-alarm counts, which shows that event selection moved after the hits were fixed. If the rates held, one foreshock hit would carry about 2 nats, far more than any catalogue refinement. I found no independent test.

## van der Elst & Hainzl (2026), ETAS-Positive: Extracting Unbiased Epidemic-Type Aftershock Models from Incomplete Earthquake Catalogs, BSSA, doi 10.1785/0120260082; and Bountzis, Petrillo, Lippiello (2026), A Likelihood-Free Framework for Seismic Forecasting Models: Application to Incomplete ETAS Model via Simulation-Based Inference, JGR Solid Earth, doi 10.1029/2026jb034110
https://doi.org/10.1785/0120260082 · method · single-study each · abstract
- EFFECT: Both report parameter recovery on synthetic catalogues, not forecast skill. ETAS+ gives nearly unbiased parameters from highly incomplete catalogues, with alpha approaching b in southern California. The second recovers parameters under time-dependent detection thresholds with sub-quadratic scaling. Information gain: unknown, none reported in either abstract.
- SAMPLE: Synthetics plus southern California (ETAS+). No held-out sequences reported in either abstract.
- RESERVED: Southern California is used for fitting in the first; the period is unknown.
- BEARING: T2 and T5. Two independent groups now solve incompleteness bias in ETAS fitting without a separate Mc(x,t) field. This lowers the scientific value of T2 as a fitting aid; its remaining value is for scoring and detection statements. Neither has shown a forecast gain, so that comparison is open.

## Li, Zhang, Sornette (2026), Design and Implementation of a ~25-Yr Pseudoprospective Earthquake Forecasting Experiment in China (AoyuX), Seismological Research Letters, doi 10.1785/0220260090, arXiv:2510.14407
https://arxiv.org/abs/2510.14407 · method · single-study (now peer-reviewed; the repository already lists it) · abstract
- EFFECT: Heterogeneous-background ETAS beats homogeneous-background ETAS in data-rich settings; in data-poor settings 'stochastic fluctuations dominate'. Model ranking is sensitive to how the tail of the count distribution is treated. Count tails P(n)~n^-(1+a), a = 1.02 +/- 0.23. Productivity exponent alpha = 0.83 +/- 0.19, b = 0.85 +/- 0.002.
- SAMPLE: 288 monthly windows, 2000-2023, China Seismic Experimental Site, five magnitude thresholds, 100,000 simulations per window. Number of independent sequences not found in the parts read.
- RESERVED: no
- BEARING: T3. A choice of tail rule can reverse a ranking, and tails near a=1 mean mean log-scores converge slowly, so more windows do not substitute for more sequences. It compares two ETAS variants only: no precursor and no consultation score.

## Prabowo, Lippiello, Hainzl, Petrillo (9 Oct 2026), Is the Number of Foreshocks Underestimated? The Role of Declustering Symmetry, arXiv:2610.13147
https://arxiv.org/abs/2610.13147 · method · single-study, preprint · abstract
- EFFECT: Nearest-neighbour declustering undercounts foreshocks of small mainshocks. A time-reversed metric finds more in several magnitude classes; for larger classes the two agree. No forecast gain is claimed in the part read (abstract and introduction).
- SAMPLE: Synthetic ETAS and ETAFS catalogues plus the southern California catalogue. Counts of mainshocks not read.
- RESERVED: Southern California catalogue; period not read.
- BEARING: T6. The foreshock count depends on the declustering rule, chiefly at small magnitudes. A T6 census must fix the rule in advance and use a simulated ETAS null rather than declustered counts.

## Dong, Xia, Kato, Obara, Z. Peng, J. Peng (published 14 Nov 2026), Geophysical conditions favoring precursory slip before major earthquakes, Nature Communications, doi 10.1038/s41467-026-79533-2
https://www.nature.com/articles/s41467-026-79533-2 · claim · single-study (laboratory) · abstract
- EFFECT: Laboratory result, no field probability. Pronounced precursory acceleration prevails on smooth faults at low stress and diminishes as stress increases. Rougher faults show multiple slow slips with moderate to pronounced acceleration depending on stress.
- SAMPLE: Laboratory experiments (count unknown). No field sample in the abstract.
- RESERVED: no
- BEARING: T4 and T6. Gives a prior, stated before any test, for which earthquakes should show preslip (smooth, fluid-rich megathrusts). Stratifying cuts an already small sample, so it raises effect per event at the cost of units.

## Itoh, Twardzik, Vergnolle, Maubant (EGU 2026; preprint 9 Dec 2026, On the observability of afterslip acceleration phase following large earthquakes, doi 10.31223/x5kn7w)
https://doi.org/10.31223/x5kn7w · rebuttal · single-study, preprint · abstract
- EFFECT: The only reported afterslip acceleration (2003 Tokachi-oki, M 8.0) was not reproduced with modern kinematic GNSS processing. The companion EGU abstract finds the position random-walk setting the most influential parameter, tested from 1 to 1e-5 m/sqrt(s).
- SAMPLE: 1 earthquake (Tokachi-oki 2003).
- RESERVED: no
- BEARING: T4. A published sub-daily GNSS acceleration was not reproduced on reprocessing, and one processing constant was the most influential setting. T4 should treat the random-walk setting as a declared nuisance parameter.

## Schneider, Barall, Hardebeck, Michael, Page, van der Elst (2025), User-Centered Evaluation of the Performance of U.S. Geological Survey Aftershock Forecasts (Natural Hazards Workshop poster); Hardebeck et al., Evaluating the Forecasting Performance of USGS Aftershock Forecasts, SSA 2025 poster 136
https://hazards.colorado.edu/uploads/poster_session/Schneider_2025NHWPoster.pdf · method · unverified (two conference posters, preliminary) · full-text
- EFFECT: Forecast accuracy and precision both improve when parameters are fitted to the ongoing sequence. A separate mainshock-productivity parameter changes CRPS only slightly (plot axis spans about 0.03 to 0.06). No log-score gain.
- SAMPLE: Number of sequences not legible in the extracted poster text: unknown. The SSA abstract reports only first findings from simulated forecasts.
- RESERVED: Probably: USGS forecasts cover US earthquakes, including California after 2007.
- BEARING: T1 and T5. The USGS says its forecasts had been evaluated only for key sequences. I found no published multi-sequence score of what was actually issued, so that gap is open.

## Candidate questions
{
"question": "Does the waveform Q index (first 45 minutes after an Mw>=6 event), frozen as published, separate events followed by a larger one within 10 days on events it has never seen, beyond what ETAS and the early aftershock count already say?",
"plausible_effect": "Published rates: 10/11 hits against 7/64 (or 4/57) false alarms, a likelihood ratio of about 8, so roughly 2 nats per foreshock hit. True effect is probably much smaller because the sample was selected. No clustering-aware baseline has been reported.",
"units_available": "The original used 75 events, 11 of them foreshocks. New units are Mw>=6 events after the authors' sample plus those they excluded. If about 5% are followed by a larger event within a week (USGS statement, seen in a search summary), 100 new events give about 5 foreshocks, enough for 4 nats only if the published rates roughly hold.",
"data_and_cost": "Broadband waveforms for a few stations per event from open archives, likely a few GB, plus the authors' exact Q definition and event list. No GNSS or new catalogue needed.",
"strongest_objection": "Two versions of the study give different sample sizes and false-alarm counts with identical hits, which suggests selection. Q may only measure low aftershock productivity, which a sequence-specific ETAS already captures. California, Nepal and Turkiye events must be left out of the test."
}
{
"question": "Does the global medium-term model EEPAS still gain on M>=7.45 earthquakes when the baseline is ETAS with the same 50-day information lag, rather than smoothed seismicity?",
"plausible_effect": "0.81 per earthquake over smoothed seismicity, and 0.37-0.43 over smoothed seismicity plus strain rate, on 19 test events. Against lagged ETAS it is unknown and could be near zero.",
"units_available": "85 fitting and 19 test targets to 2019. At the 2014-2019 rate (19 in 6 years) about 20 more exist for 2020-2026. At 0.4 nats each that is about 8 nats, about twice the 4 needed; at 0.2 it is borderline.",
"data_and_cost": "ISC-GEM or ComCat M>=5.95, free and a few MB. Needs an EEPAS implementation and a global ETAS fit; days of compute at most.",
"strongest_objection": "The baseline is not clustering-aware, the published smoothed model fails the N-test, and long-lived aftershocks or doublets may supply the whole gain. The new window includes Turkiye 2023 and the published test period covers Nepal 2015, so both must be excluded or released."
}
{
"question": "How much forecast skill is lost by waiting: ETAS issued once a day at midnight against ETAS reissued immediately and one hour after each M>=6 event, on the catalogue as it stood at that time?",
"plausible_effect": "Potentially large per sequence, not measured. The prospective models gained up to 5.85 per active cell over a static model but all underestimated the counts on the event days. In Europe 4 of 10 first-week Aegean targets fell outside the midnight windows.",
"units_available": "69 ML>=6 events in Taiwan 1999-2024 (not declustered) and 63 M>=6 JMA events used by Koyama and Nishikawa; none is in a reserved region.",
"data_and_cost": "Regional catalogues are free, but as-of versions exist mainly for ComCat. Taiwan and Japan would test issue delay, not catalogue revision, unless early versions can be obtained.",
"strongest_objection": "It measures the operational value of speed, not new predictability: the baseline is the project's own model issued late. Early incompleteness may cancel much of the gain."
}
{
"question": "Outside California, does a time-varying non-parametric background beat ETAS during swarms, where the prospective record shows ETAS-type models have no advantage?",
"plausible_effect": "No number published against ETAS. Evidence is directional: UCERF3-ETAS gain is zero or negative in swarms against non-parametric models, and STEP and ETAS gains of 0.81 and 0.58 over a static model during Brawley were not significant.",
"units_available": "Unknown count of swarms. Swarms are frequent in Japan, New Zealand, Italy and Iceland, but no published independent count was found.",
"data_and_cost": "Free regional catalogues; days of compute with existing ETAS code plus a kernel background.",
"strongest_objection": "Swarm windows chosen after the fact leak the answer: the model must decide in real time that a swarm is under way. Any gain is on small events, not on large earthquakes."
}
## Searches that found nothing
Real-time versus revised catalogue effect on operational forecast scores, 2025-2026: nothing newer than Mancini et al. (2022), Central Italy, 1 sequence. No multi-sequence real-time versus final comparison was found from any group.
Published multi-sequence score of issued USGS aftershock forecasts, 2018-2024: only two 2025 posters, no paper.
China annual consultation scoring, 2024-2025: no R-score results found. Only the old 1990-1998 evaluation surfaced in a search summary (average R about 0.184 against 0.123 for a background-proportional guess).
CSES satellite ionospheric precursors with a Molchan score or declustering, 2025-2026: only case-rate and random-catalogue comparisons, none against a clustering-aware reference. Papers not opened.
AEF scored forecasts and STAR-E scored prospective results: AEF returned nothing; STAR-E was not searched by name, only through its investigators.
Independent replication of the Bletery and Nocquet GNSS stack in 2026: none found. A single-event kinematic GNSS study of Kahramanmaras 2023 (Wang et al., Earthquake Research Advances) claims several hours of accelerating slip; it is a reserved event and was seen only in a search summary.
GNSS, tilt or strain upper bounds on preslip over many M6 earthquakes in Japan, 2025-2026: none found.
Dascher-Cousineau, Burgmann or Bloemendaal joint GNSS and seismicity neural forecaster with information gain: none found.
Foreshock Traffic Light System 2016-2024 performance: the EGU 2024 abstract contains no success rate; no 2025-2026 evaluation was found.
Global foreshock or velocity-change search before M6+ with an ETAS baseline by Avouac, Ross or Trugman, 2025-2026: none found.
OEF-Italy scored results after the 2023 ten-year validation (Spassiani et al.): none found.
Ogata or Omi foreshock probability forecasts, 2024-2026: none found through Crossref.
Published count or hit rate for Japan's subsequent-earthquake advisory (M7 followed by larger): none found.
LANL or Rouet-Leduc forecasts of future slip in nature, 2025-2026: only contemporaneous displacement at Kilauea, with future-slip prediction described as not robust (search summary).
## Could not be opened
Copernicus meeting abstracts (EGU24-6097, EGU25-14111, EGU26-21656, EGU26-2471): the site redirected to a security-incident notice; abstracts were read through the Crossref record instead.
JpGU 2025 and 2026 abstract pages (confit.atlas.jp): redirected to an event landing page; not read.
Hsu et al. (2026), Springer full text: blocked by a JavaScript challenge; abstract only, truncated near its end.
PMC12775103 (Banales et al. 2025, ETAS with slow-slip-driven background, Guerrero and Boso): browser check; only the Crossref abstract was read, which gives no information gain.
Spassiani et al. (2023), OEF-Italy ten-year validation: the PDF redirected to a signed link that was not followed.
Full text not attempted, so effect sizes unknown: Zhuang (2026), van der Elst & Hainzl (2026), Han et al. (2026) elliptic kernels, Bountzis et al. (2026), Dong et al. (2026) beyond the abstract page.
Rastin & Rhoades (2026): Tables 2-4 and Figure 5 (confidence limits, gains over the uniform model) did not render, and the last 7,555 characters were not read.
Bayona et al. (2026): the Methods section and the Supplementary Information were not read; the statement on real-time input rests on a keyword search of the page.
Gentili et al. (2025), NESTORE for Japan (doi 10.1016/j.gsf.2025.102016): no abstract in Crossref, not opened.

# By rebuttal and negative result

## Koyama K., Nishikawa T. (2026), 'Global investigation of foreshock acceleration prior to large earthquakes', DPRI Kyoto annual meeting abstract A210; earlier version Koyama, Nishikawa, Nishimura (2025), DPRI abstract P49. No journal version found by this search.
https://www.dpri.kyoto-u.ac.jp/hapyo/26/pdf/A210.pdf · negative · single-study, negative-result for predictive use; conference abstract, not peer-reviewed as read · full-text
- EFFECT: ETAS plus an acceleration term. Significant acceleration 'occurring before only 3-4% of large earthquakes'; synthetic catalogues say cascades alone do not explain it, BUT 'it also occurs at similar rates during periods not followed by large earthquakes'. Implied probability gain near 1 (my reading; no ratio or interval is given). The 2025 version says 'approximately only 2%'.
- SAMPLE: 2025 version: 366 M>=6.5 earthquakes, 2000-2024, ANSS catalogue. The 2026 abstract uses global M>=6.5 with M>=4.5 activity within 100 km over 10 years, plus JMA and Taiwan catalogues for M>=6.0; its event count is not stated in the text read. 3-4% of 366 would be roughly 11-15 sequences (my arithmetic, mixing the two versions).
- RESERVED: Global catalogue 2000-2024, so it contains California >=2007 and Nepal/Turkiye 2015-2024 events, not separated.
- BEARING: T6, most decision-relevant item here. ROADMAP T6 and LANDSCAPE 3.6 quote only the 'not explained by cascades' half and omit the control result. Non-cascading acceleration may be real aseismic slip and still carry no information about a coming large event. T6 needs a specificity arm (random windows), and its positive population is about a dozen events.

## Cui X., Li Z., Ampuero J.-P., De Barros L. (2025), 'Does foreshock identification depend on seismic monitoring capability?', GRL 52(11), e2025GL115394
https://www.documentation.ird.fr/hor/fdi:010094171 · claim · single-study · search-summary-only
- EFFECT: No numbers seen. As summarised: better monitoring 'does not significantly increase' foreshock probability but is 'crucial for distinguishing processes driving foreshocks'; at low Mc a greater share of foreshocks looks aseismic under ETAS, at high Mc the two mechanisms cannot be told apart.
- SAMPLE: California; number of mainshocks unknown
- RESERVED: California; dates not seen, probably includes >=2007 (unverified)
- BEARING: T2 and T6. Supports T6's dependence on completeness for mechanism, but argues that a lower Mc will not raise the number of usable foreshock sequences. That weakens 'completeness is the lever' as a forecasting premise.

## Prabowo H.H., Lippiello E., Hainzl S., Petrillo G. (2026), 'Is the Number of Foreshocks Underestimated? The Role of Declustering Symmetry', arXiv:2610.13147
https://arxiv.org/abs/2610.13147 · method · single-study, preprint · full-text
- EFFECT: Reversing time in the nearest-neighbour metric identifies 'almost 30-40% more foreshocks' in small and intermediate magnitude bins; for the largest magnitude classes the two metrics agree.
- SAMPLE: Synthetic ETAS and ETAFS catalogues, plus one real catalogue (Southern California, Hauksson et al. 2012, 1981 to June 2011). No count of independent mainshocks extracted (abstract, introduction and searched passages read).
- RESERVED: Yes in part: the Southern California catalogue includes 2007-2011
- BEARING: T6. Foreshock census counts move by a third on a declustering choice alone, larger than most claimed excesses over ETAS. Any census must be method-conditioned on simulated catalogues. The choice does not matter for the large classes that count for prediction.

## Search result, two-hour GNSS precursor: nothing after Bletery & Nocquet (2025), Seismica 3(2), 10.26443/seismica.v3i2.1383. Counter-evidence stays Hirose, Kato & Kimura (2024), GRL, 10.1029/2024GL109384
https://seismica.library.mcgill.ca/article/view/1383 · negative · contested; no independent replication and no peer-reviewed rebuttal of the stack found to 2026-12-31 · search-summary-only
- EFFECT: No new effect size. The standing bound is Tohoku preslip below 5.0 x 10^18 N m from stacked tilt. An informal comment thread argues the tilt curve is dominated by one station (SZGH); not peer-reviewed and not checked.
- SAMPLE: No publication found that tests any event after 2024-01-01. The draft protocol's seven eligible unseen events already include Aomori 2025-12-08 (M7.6) and off Miyako 2026-04-20 (M7.4).
- RESERVED: The authors' extended stack includes Kahramanmaras 2023 (per the repo's own notes); no reserved data in the Tohoku tilt null
- BEARING: T4. The field has not moved in two years, so the detectability harness is still unoccupied ground, but nothing new raises power. The repo's advice not to run the verdict test now stands.

## Earthquake Research Committee, Japan (2026), evaluations of the 20 April 2026 off-Sanriku M7.7 (JMA, provisional), 25 June 2026 off-Iwate M7.2 (JMA, provisional) and 28 July 2026 Kumamoto M7.1 (JMA) earthquakes
https://jishin.go.jp/main/chousa/26apr_off_sanriku/index-e.htm · claim · official evaluation, single-source; retrospective, no significance test · full-text
- EFFECT: Before the April mainshock: 'tremor activity has continued intermittently around the focal area' since an M5.3 on 4 November 2025, and 'An increase in aseismic slip, as estimated from repeated earthquakes, has also been observed.' No moment or probability gain. The Kumamoto page describes no foreshocks or pre-event deformation.
- SAMPLE: Three M7-class earthquakes; the first two belong to one offshore sequence that also includes M6.9 (9 November 2025), so at most two independent sequences
- RESERVED: no
- BEARING: T6 and T4. This is weeks-to-months slow slip before one subduction event, the type already accepted, not the two-hour type. It is one more independent case for a slow-slip-loading test, and the control (tremor and repeater bursts with no M7) is what is missing. For T4, June and July 2026 count only if ComCat gives M>=7.0 (not checked; the repo's list omits both).

## Nanjo K.Z., Rundle J.B., Iwata D., Izutsu J., Kamogawa M. (2026), 'Advance identification of where the 2026 Kumamoto earthquake would begin', arXiv:2610.39393
https://arxiv.org/abs/2610.39393 · claim · single-study, preprint; authors' own evaluation · full-text
- EFFECT: A low-b zone (b 0.6-0.7) named in a 2019 paper and press conference. The M7.1 epicentre lies 'just outside the northern edge' of the published rectangle, 2.9 km away, with the hypocentre inside the low-b volume at 16 km depth. The depth section was drawn after the event. No chance probability or false-alarm rate found in a term search. Authors: 'One earthquake cannot show how well a method works.'
- SAMPLE: n = 1 earthquake (28 July 2026); one zone singled out on two fault zones already assessed as hazardous
- RESERVED: no
- BEARING: Nearest thing found to reopening a closed door (b-value as a precursor), and it is location only, with seven years' lead and no time window. Worth at most a small fraction of the 4 nats needed. Useful as a template: collect all published low-b zones and score them together.

## Kohler J., Li W., Faber J., Rumpker G., Srivastava N. (2026), 'Probabilistic and Alarm-Based Evaluation of a b-Value-Driven Deep Learning Earthquake Forecast', arXiv:2603.03079
https://arxiv.org/html/2603.03079 · negative · single-study, preprint; a near-null presented as weakly positive · full-text
- EFFECT: Mean Brier skill score 0.000682 over all valid cells and 0.000197 over cells with events, against a static spatial base rate and not against ETAS. Captures 5.88% of events at 1% alarm fraction and 15.29% at 5%.
- SAMPLE: 125 Mw>=5 earthquakes, Japan, test 2020-2023; not declustered as far as reported, so fewer independent sequences
- RESERVED: no
- BEARING: T5 and T9. b-value maps plus deep learning give almost nothing even against a baseline without clustering. Rules out b-field forecasting as a larger-effect track.

## Gulia L., Wiemer S., Biondini E., Enescu B., Vannucci G. (2024), automated b-positive Foreshock Traffic Light System, SRL 95(6), 10.1785/0220240163; with the EGU24-6097 abstract on 2016-2024 performance
https://research-collection.ethz.ch/handle/20.500.11850/706424 · claim · contested (Dascher-Cousineau, Lay & Brodsky 2020 found key decisions change the Ridgecrest outcome and give ambiguous results; Gulia & Wiemer 2021 replied) · abstract
- EFFECT: No error rates. 'the results align with the FTLS hypothesis' on six additional sequences; claims full automation as early as one hour after an M>=6 event. The original claim of 95% accuracy on 58 sequences has no published prospective counterpart that I found.
- SAMPLE: One main case plus 6 additional sequences, tested retrospectively
- RESERVED: Sequence names not given in what was opened. The original debate rests on Ridgecrest 2019, which is California >=2007.
- BEARING: Foreshock discriminators. Ten years of possible prospective scoring (2016-2026) and still no published hit and false-alarm table. The large claimed effect remains untested, not refuted.

## Mizrahi L., Nandan S., Wiemer S. (2021), 'Embracing Data Incompleteness for Better Earthquake Forecasting', JGR Solid Earth, 10.1029/2021JB022379, arXiv:2105.00888 (re-read for its negative content)
https://arxiv.org/abs/2105.00888 · negative · single-study; no independent replication found · full-text
- EFFECT: Mean information gain 0.97 (PETAI) and 0.94 (trig_only) per 30-day window over ETAS at M>=3.1, about 0.027 nats per event by the repo's own arithmetic. Better parameters alone (par_only) and a constant lower Mc (low_mc) give no significant gain. For targets M>=3.5 to 5.0 'almost no model significantly outperforms any other' and 'the beneficial effect vanishes when forecasting large events'. Gain falls during El Mayor-Cucapah 2010 and Ridgecrest 2019, where a spatially uniform completeness is wrong.
- SAMPLE: California, 244 consecutive 30-day windows, 2000 to January 2020; target events 3601, 1111, 307 and 85 at M>=3.5, 4.0, 4.5 and 5.0; far fewer independent sequences
- RESERVED: Yes: test period includes California 2007-2020
- BEARING: T2, T5. Rebuts the premise that completeness modelling helps forecasts that matter: the gain is small and confined to small targets. It also shows the one opening left: the model loses in exactly the two large sequences where Mc varies in space, which is the case for Mc(x,t), tested on about two sequences.

## Han M., Mizrahi L., Wiemer S. (2025), 'Towards a harmonized operational earthquake forecasting model for Europe', NHESS 25, 991-1012, 10.5194/nhess-25-991-2025
https://nhess.copernicus.org/articles/25/991/2025/ · negative · single-study, peer-reviewed; one-region out-of-sample test · full-text
- EFFECT: Plain ETAS0 and its b-positive version 'have the highest MIG values'. Background-informed variants 'do not outperform their counterparts' pseudo-prospectively. The size of information gain is shown only in figures (not read). Significance against the time-independent model depends on the chosen floor probability.
- SAMPLE: Europe, M>=4.6 targets, 2,558 one-day windows over 7 years from 2015; clustering gain dominated by single sequences (the largest jump is the late-2018 M6.8 Ionian Sea earthquake)
- RESERVED: European catalogue to 2022; may include western Turkiye events after 2015 (region mask not checked)
- BEARING: T5, T2. Outside California the elaborations of ETAS, including the b-positive correction for incompleteness, do not separate from basic ETAS. Few sequences carry the score. ETAS-I as such was not tested here, so 'ETAS-I is the right baseline' still rests on one group's California result.

## Nandan S., Ouillon G., Sornette D. (2021), 'Triggering of large earthquakes is driven by their twins', arXiv:2104.04592
https://arxiv.org/abs/2104.04592 · claim · single-study, contested (Corrado, Herrmann & Marzocchi 2024 attribute observed magnitude correlations to short-term incompleteness); preprint page lists no journal · full-text
- EFFECT: A model with magnitude-dependent Omori decay and a kinked magnitude law conditional on the trigger 'outperforms all the other three models in 24 out of 25 test settings', including standard ETAS. Mean information gains are only in figures and were not read: effect size unknown. The null here is ETAS at constant Mc = 3, not ETAS-I.
- SAMPLE: California, 368 thirty-day testing periods; the five target thresholds include M>=3 and M>=5; the 25 settings are nested, not independent
- RESERVED: Yes: California, testing through years after 2007
- BEARING: T5. Strongest rebuttal found of 'ETAS-I is the right baseline': another ETAS extension claims wins at larger targets, where ETAS-I's gain vanishes. The two have not been scored against each other in anything found, and incompleteness is the obvious confound.

## Mikami S., Hatano T. (2026), 'Earthquake magnitude clustering revealed by information gain', arXiv:2612.16266
https://arxiv.org/html/2612.16266 · claim · contested topic, single-study, preprint (December 2026) · full-text
- EFFECT: Relative information gain about the next magnitude 'of order 10^-3 to 10^-2'; up to about 0.1 bit (about 7%) per event at Hakone; Wakayama within 2 sigma of the shuffled benchmark. In-sample against shuffled magnitudes, not a forecast.
- SAMPLE: 4 catalogues: Southern California 1981-2018, Hakone 1995-2015, Wakayama 2003-2020, Campi Flegrei 2020-2025; the largest effect is a volcanic swarm area
- RESERVED: Yes: Southern California 2007-2018
- BEARING: Magnitude correlations (closed door 4.2). Does not reopen it: tectonic effect about 0.1 to 1% relative, no train/test split, incompleteness not fully excluded by the authors. Comparable in order to MAGNET's 0.07 bits and still not a replication of it.

## Community comment CC1 and referee comment RC1 (Nov-Dec 2026) on Xiong et al. (2026), Fusion neural point process, EGUsphere-2026-6898 / arXiv:2608.18791
https://egusphere.copernicus.org/preprints/2026/egusphere-2026-6898/ · rebuttal · contested, preprint under open review at NHESS; the comment says its first two points are 'mathematical consistency questions', not shown defects · full-text
- EFFECT: At a matched cutoff Mcut = 3.0, 'Fusion has a higher mean score than ETAS in three of the six datasets'. The headline win compares Fusion fed smaller events with ETAS held at Mcut = 3.0. Also unproven: that the cumulative hazard is zero at zero elapsed time, that the magnitude density is normalised, and that the evaluation windows end at the same time.
- SAMPLE: 6 datasets (Amatrice sequence plus five benchmark catalogues); sign-test p-values described as descriptive because events are dependent
- RESERVED: Benchmark catalogues are Californian (EarthquakeNPP) and extend past 2007
- BEARING: T5. The leading 2026 'neural beats ETAS' claim reduces to a coin toss at equal information. The gain comes from giving one model more data, so matched inputs and an ETAS-I comparator are mandatory. No machine-learning paper using ETAS-I as comparator was found.

## Gualandi A., Darcy M., Corbi F. (2026), 'Prospective Real-Time Slow Slip Events Forecasting', Research Square, 10.21203/rs.3.rs-9510758/v1, supplementary tables S1-S5
https://assets-eu.researchsquare.com/files/rs-9510758/v1/5c350fd94acde98c36b4841d.pdf · claim · single-study, preprint · full-text
- EFFECT: Northern segment, Brier skill against a recurrence clock (BPT), best analogue model (NOA seg sg): at Mw 6.1 threshold +34% (7 d) to +46% (28 d); at Mw 6.3, +18%, +0.75%, +13%, +17%, -9.4% for 7, 14, 21, 28, 35 days. Plain persistence scores +14% to +31% at Mw 6.1 but -17% to -42% at Mw 6.3. During active times nearly every model loses to the climatological expectation on absolute error (-14% to -57% for most).
- SAMPLE: Two northern episodes in the prospective period (per the repo's own note); episode count not restated in the supplement passages read. Main text not opened.
- RESERVED: no (Cascadia; Washington and Vancouver Island for the northern segment)
- BEARING: T7. Much of the skill against a clock is persistence of current slip, and it shrinks or changes sign with threshold. With about two episodes this is not evidence of timing skill. T7 must beat persistence as well as the clock. No re-examination of Hulbert et al. (2020) was found.

## Laurenti L., Liu D., Kulis B., Meier M.-A., Johnson C. (2026), 'Are Seismic Foundation Models More Than Glorified Feature Extractors?', NeurIPS 2026 workshop poster; companion poster 'Does the Foundation-Model Paradigm Transfer to Earthquake Data?'
https://neurips.cc/virtual/2026/170252 · negative · single-study, negative-result, workshop poster · abstract
- EFFECT: Nine model designs on about 3 million windows: changing the self-supervised target moves skill between tasks and does not raise it overall; pretrained models win few-shot and lose to task-specific baselines with full data. Conclusion: 'the binding constraint is the target'. No future-state or forecasting score.
- SAMPLE: Three perception tasks; number of independent earthquakes unknown; no mainshock sequences tested
- RESERVED: unknown
- BEARING: T9. Authors who work on this say window-level pretraining cannot learn occurrence and that a target defined across events is needed. Argues against probing existing frozen models for future state as a high-value step. No probe of future state on natural faults newer than Johnson et al. (2025, 3 of 20) was found.

## Koyama K., Kaneko Y. (2026; authorship inferred from their 2024 and 2025 JpGU posters), 'Re-examination of TEC anomalies in the ionosphere before large earthquakes', Earth Planets and Space, 10.1186/s40623-026-02446-3
https://link.springer.com/article/10.1186/s40623-026-02446-3 · rebuttal · negative-result, peer-reviewed venue, single-study · search-summary-only
- EFFECT: No number seen. As summarised: 'no compelling evidence' for robust preseismic TEC anomalies; station-to-station variability overlaps that of non-earthquake days; the pre-Tohoku signal appeared first in Hokkaido and later in Kyushu, consistent with a travelling ionospheric disturbance.
- SAMPLE: Tohoku 2011 and several other large earthquakes; count unknown
- RESERVED: unknown
- BEARING: Closed door 4.3 (ionospheric TEC) closes further, with a physical alternative for the Tohoku case. No action for any track.

## Candidate questions
{
"question": "Does a fixed rule applied to the first 45 to 60 minutes after an M>=6 earthquake (the published Q index, with the automated b-positive traffic light as second arm) separate events that will be followed by a larger one from those that will not, on events its authors did not use?",
"plausible_effect": "Claimed effect is by far the largest per unit in this literature. Lippiello et al. (2025), as recorded in the repo: 10 of 11 foreshocks flagged against 4 of 57 non-foreshocks, a likelihood ratio near 13, about 2.6 nats per correctly flagged foreshock (my arithmetic). Two to three flagged foreshocks with few false alarms would reach about 4 nats. A shrunken true effect (ratio 3) gives about 1.1 nats per flagged foreshock.",
"units_available": "The scarce unit is M>=6 events followed by a larger one. A review opened here gives 5-10% of (small) earthquakes followed by a larger one within a week, so 100 new well-recorded M>=6 events would hold roughly 5-10 positives. Must exclude the 68 original events, California >=2007 and Nepal/Turkiye 2015-2026. The eligible count with near stations has not been made and decides feasibility.",
"data_and_cost": "Open broadband or strong-motion envelopes, about an hour per event at a few near stations; small download, no catalogue completeness needed. Weeks of work. Japan's NIED data cannot be redistributed. Count eligible events and positives before registering.",
"strongest_objection": "The original sample was region-selected and no replication or comment was found, so expect heavy shrinkage. Positives cluster in a few swarms (for example Sanriku 2025-2026), so independent units are fewer than events. The baseline must give each event its ETAS chance of a larger follower and account for station distance and noise. The traffic light has had since 2016 to publish a hit and false-alarm table and has not."
}
{
"question": "Given that a sequence shows acceleration beyond ETAS, how much more likely is a large earthquake than after identical acceleration at random times and places? (specificity first, geodesy second)",
"plausible_effect": "Best case is modest: a rate ratio of 2 over 11-15 flagged mainshocks would be about 8-10 nats gross before subtracting false-alarm cost. The only published control says acceleration occurs 'at similar rates' without a large event, that is ratio near 1 and close to zero nats. The likely product is a bound that closes or redirects T6.",
"units_available": "366 M>=6.5 earthquakes (2000-2024) in the published global set, about 3-4% flagged, so about 11-15 independent positives; control windows are plentiful. Reserved regions must be removed, which lowers this slightly.",
"data_and_cost": "Global catalogue at M>=4.5 only; catalogue-only computation, no waveform or geodetic data, no completeness field. Days to weeks.",
"strongest_objection": "Already done in outline by Koyama and Nishikawa with a discouraging answer, on a catalogue too coarse (M>=4.5) by Mignan's completeness criterion. A null at M>=4.5 would not exclude a signal at small magnitudes, where the sample is far smaller. It is a stopping test for T6 more than a route to a large gain."
}
{
"question": "For larger targets (M>=4.5 or 5), do magnitude-dependent triggering models (kinked magnitude law, magnitude-dependent decay) beat ETAS-I once both see the same incompleteness correction?",
"plausible_effect": "Unknown in nats: the claim is a ranking (24 of 25 settings) with gains only in figures. It targets the magnitude range where ETAS-I's own gain vanishes. Mechanism is doublets, so any gain is concentrated in a few pairs. Related in-sample magnitude information is only of order 0.1 to 1% relative.",
"units_available": "85 California M>=5 targets in 2000-2020 in one published test, in perhaps 15-25 independent sequences (my estimate, unverified), most of them in the reserved period. A clean test needs Japan, Italy, New Zealand or a global catalogue.",
"data_and_cost": "Catalogue-only; needs a new model fit and a completeness correction shared by both arms. Weeks to months.",
"strongest_objection": "Corrado, Herrmann and Marzocchi (2024) attribute magnitude correlations to undetected short-term incompleteness, and a 2026 review (arXiv:2607.26918) says several independent approaches find little or no robust evidence once it is treated conservatively. Probably another small gain resting on few sequences; ranks below the first two."
}
## Searches that found nothing
Two-hour GNSS precursor: peer-reviewed replication, rebuttal or injection test 2025-2026 (three queries, one extended). Nothing after Bletery & Nocquet's Seismica reply; no new-event test of Hyuga-nada, Aomori, Sanriku, Myanmar or Kamchatka.
Preslip upper bounds from strain, tilt or high-rate GNSS for 2024-2026 earthquakes, or pooled over many events (three queries). None found; only older bounds (Roeloffs 2006 review, Hirose 2011) and Hirose et al. 2024.
Pre-event deformation before the 28 July 2026 Kumamoto M7.1, the 8 December 2025 Aomori M7.5-7.6 and the April 2026 Sanriku M7.7: no hours-scale analysis found. Agency summary for Aomori says seafloor GNSS showed no significant deformation before or after.
Foreshock traffic light 2016-2024 or 2025-2026 performance table with hits and false alarms (three queries): only the EGU24-6097 abstract title and the 2024 SRL paper.
Lippiello Q index: comment, replication or independent test (one query): nothing found.
Girona & Drymoni 2024: formal Matters Arising or reply in Nature Communications: none found. The non-peer-reviewed Earthquake Insights analysis remains the only rebuttal located.
Hulbert et al. 2020 seismic-energy result: any 2024-2026 re-examination or failed replication: none found.
Peer-reviewed measurement of forecast skill on as-issued versus revised catalogues, 2024-2026 (two queries): none found. Closest is a 2016 SCEC poster on Canterbury (search summary only): 6 M>=5 events in the initial catalogue against 20 in the final one for the first 24 hours after Darfield; its effect on scores was not seen. So nothing found supports or rebuts the premise that latency matters.
A machine-learning forecaster scored against ETAS-I or any incompleteness-aware ETAS, 2024-2026: none found.
Independent replication or failure of MAGNET's roughly 0.07 bits per event: none found.
Lab-to-field transfer tests on natural faults in 2026 (one query): none found; only lab-to-lab transfer (Commun. Earth Environ. 2025).
Tidal or lunar forecasting value 2024-2026 (one query): nothing new of quality; standing results are Ide et al. 2016 (positive) and Hough 2018 (null).
Satellite gravity precursors: only an AGU25 abstract via a news page (Wang, Weerasinghe, Burgmann, Alojaiman), finding no solid evidence before Maule 2010 or Tohoku 2011. Not listed as a finding.
## Could not be opened
EGU abstract pages EGU24-6097 (traffic light 2016-2024 performance), EGU26-11169 and EGU26-21656 (UCERF3-ETAS gain by period): each redirected to the Copernicus home page.
Cui et al. 2025 GRL full text and record: redirected to a VPN login; not pursued.
Earth Planets and Space 2026 TEC paper (10.1186/s40623-026-02446-3): redirected to a Springer login; seen only through search summaries, author list inferred.
Gualandi, Darcy & Corbi main text: page returned only its title; the supplement PDF was read instead.
JpGU 2025 abstract SCG45-23 (Koyama et al.): redirect chain ended at the conference front page; the DPRI abstracts were read instead.
Earth-prints record of the 2024 traffic light SRL paper: HTTP 405; the ETH abstract page was read, not the paper.
Figure-only values: information gains in Nandan et al. 2021 (Figs S3, S4) and Han et al. 2025 (Fig 6) were not read, so those effect sizes are unknown.
Corrado, Herrmann & Marzocchi 2024 (SRL) and the Zhuang & Sornette review (arXiv:2607.26918) were seen only through search summaries.

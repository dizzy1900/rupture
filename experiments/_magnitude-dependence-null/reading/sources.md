# Reading list, compiled by a search agent on 2027-01-01

What a third AI agent (a smaller model) reported after about 25 searches, before either reader had finished. **These are its words, not checked line by line**; the comparison of the two readers quotes only what a reader says it read. Where it says a source could not be opened, nobody went round the refusal.


**How to read the evidence tags.** [T] = from the full text, [A] = abstract, [S] = search summary only. Most [T] and [A] readings came through a fetch tool that summarises pages with a small model, so verify any number against the source before using it. I read directly only the Sinica abstract PDF and the Petrillo and Zhuang 2023 preprint.

### Read first

**MUST 1. Sornette D., Petrillo G. (30 Nov 2026). "Earthquake magnitude dependence: Scale invariance through local broken scaling." arXiv:2611.41350.**
- URL: https://arxiv.org/html/2611.41350 (abstract page: https://arxiv.org/abs/2611.41350)
- Full text open. KIND: claim. Only v1 is listed. HTML exists.
- Data: relocated Southern California (Hauksson et al.), M ≥ 1.5. A two-branch (Vere-Jones) law with a kink at the parent magnitude is compared with a smooth parent-dependent law, not with independence in this headline number.
- Sizes [T]:
  - +24.84 nats on 9,568 targets for 2019–2022 (about 0.0026 nats/event, clustered SE 10.46).
  - +8.82 ± 4.56 nats for 2023–2025; backcast 22.75 ± 7.70.
  - Fitted half-contrast 0.389. Moving the kink by 0.25 units costs about 15 nats.
- Nulls [T]: 384 synthetic catalogues (blind-time loss and a two-state reporting regime). The 99th percentiles of spurious gain are 8.12 and 6.89 nats. The 2023–2025 gain is about the size of that threshold, though the periods differ in length, so the comparison is not like for like.
- Magnitude error is not modelled explicitly [T].
- No code or data-availability statement found. The fetch mentioned only a "build-log link", which I did not follow or verify.

**MUST 2. Zhan C., Petrillo G., Zhuang J., Wu S. (2026). "Negligible magnitude dependence in real seismicity."**
- Not found as a preprint or published copy. The review (item 4) lists it as a submitted manuscript [T].
- KIND: rebuttal, with null simulation.
- The review says a history-dependent neural model found no significant intrinsic dependence in California catalogues with conservative incompleteness treatment, and that synthetic tests separated real dependence from short-term aftershock incompleteness (STAI) [T, secondhand]. An ISM seminar listing says the apparent gains are attributable to STAI and missing small events [S]: https://www.ism.ac.jp/~ogata/Ssg/ssg_statsei_seminarsE.html

**MUST 3. Zhuang J., Petrillo G., Zhan C., Wu S. (2025). "On magnitude dependence in earthquake clustering." Talk abstract, Academia Sinica.**
- URL: https://www.earth.sinica.edu.tw/storage/talks/on-magnitude-dependence-in-earthquake-clustering-1760490011RcSto.pdf
- Full text open (abstract only exists). KIND: rebuttal.
- Stochastic declustering above completeness plus a neural information-gain test find no significant dependence once incompleteness is controlled. No numbers [T].

**MUST 4. Zhuang J., Sornette D. (2026). "How to quantify earthquake predictability?..." arXiv:2607.26918.**
- URL: https://arxiv.org/html/2607.26918v1
- Full text open. KIND: review.
- Concludes that robust, operationally useful magnitude correlation is not established, that subtle effects cannot be excluded, and that the two authors disagree on whether Taroni's incompleteness treatment is rigorous enough [T].

**MUST 5. Corrado P., Herrmann M., Marzocchi W. (2025). "Earthquake magnitude correlations expose short-term catalog incompleteness." Seismol. Res. Lett. 96(2A), 909–919, doi:10.1785/0220240277.**
- URL: https://pubs.geoscienceworld.org/ssa/srl/article-abstract/96/2A/909/649369/Earthquake-Magnitude-Correlations-Expose-Short
- Could not open (403). The institutional copy at https://iris.unina.it/handle/11588/993798 is reported as restricted [S].
- KIND: rebuttal and null simulation.
- Imposing short-term incompleteness on synthetics produces significant magnitude correlation and biased b values; correlation is a more sensitive completeness test than standard methods [S]. No effect size seen.
- Conference version (EGU24-4379): https://meetingorganizer.copernicus.org/EGU24/EGU24-4379.html (direct fetch redirected away; content [S] only).

**MUST 6. Lippiello E., de Arcangelis L., Godano C. (2024). "Positive answer on the existence of correlations between positive earthquake magnitude differences." PRL 133, 244101; arXiv:2404.15706.**
- URL: https://arxiv.org/html/2404.15706
- Full text open (preprint). KIND: claim.
- Successive positive magnitude differences in relocated California catalogues are correlated beyond an incomplete-but-independent null. The signal is barely above 2 sigma at zero threshold and grows for thresholds of 0.5 and above; values are only in figures [T].
- **Check this:** my fetch says the null was derived analytically with a detection function, while the Zhuang–Sornette review says incomplete ETAS simulations.

**MUST 7. Taroni M. (2024). "Are the magnitudes of earthquakes in Southern California, with incompleteness removed, correlated?" GJI 236, 1596–1600.**
- URL: https://academic.oup.com/gji/article/236/3/1596/7513185
- Full text open (CC BY). KIND: rebuttal.
- Runs and Pearson tests on 1985–2022. Correlation appears with STAI periods kept and vanishes when 24 h after each M ≥ 6 is removed (completeness 3.3 and 3.5). Code and catalogues are reported on GitHub [T]. No synthetics seen.

**MUST 8. Xiong Q., Brudzinski M. R., Gossett D., Lin Q., Hampton J. C. (2023). "Seismic magnitude clustering is prevalent in field and laboratory catalogs." Nat. Commun. 14.**
- URL: https://pmc.ncbi.nlm.nih.gov/articles/PMC10097663/
- Full text open. KIND: claim, with null simulation. (I did not check the author list against the page.)
- Up to +26% ECDF difference in the largest magnitude bin (Southern California). Synthetics with removed small events, ETAS and random draws showed no significant clustering; magnitude smearing was also simulated [T].
- Data: Zenodo 10.5281/zenodo.7328585 (the reference list gives ...586). Code on request.

**MUST 9. Petrillo G., Zhuang J. (2023). "Verifying the magnitude dependence in earthquake occurrence." PRL; arXiv:2307.01432.**
- URL: https://arxiv.org/pdf/2307.01432
- Full text open (preprint v1). KIND: rebuttal.
- Uses a physics-based OFC synthetic and an Amatrice–Norcia machine-learning catalogue with declustering. Independence is not rejected for M ≥ 3; concentration appears below 3 and is attributed to missing events [T].

### Other claims

- **Nandan S., Ouillon G., Sornette D. (2019).** "Magnitude of earthquakes controls the size distribution of their triggered events." JGR 124, 2762–2780. https://arxiv.org/abs/1901.03901. Full text open. Claim. Three magnitude exponents in California (background; triggered smaller than parent; triggered larger) [A].
- **Nandan, Ouillon, Sornette (2022).** "Are large earthquakes preferentially triggered by other large events?" JGR 127, e2022JB024380. Preprint under a different title, "Triggering of large earthquakes is driven by their twins": https://arxiv.org/abs/2104.04592 (v2). Full text open. Claim. Above M 6.3, triggering is mainly by similar-sized events [A]. Repository: https://www.research-collection.ethz.ch/handle/20.500.11850/568713
- **Lippiello, de Arcangelis, Godano (2008).** "Influence of time and space correlations on earthquake magnitude." PRL 100, 038501. https://arxiv.org/abs/0709.1792 (preprint title differs slightly). Full text open. Claim. The next event tends to be similar to but smaller than the previous one [A].
- **Lippiello, Godano, de Arcangelis (2012).** "The earthquake magnitude is influenced by previous seismicity." GRL 39, L05309, doi:10.1029/2012GL051083. https://iris.unicampania.it/handle/11591/190869. Could not open (403). Claim. ETAS synthetics with independent magnitudes used as a counter-test [S].
- **Spassiani I., Sebastiani G. (2016).** "Exploring the relationship between the magnitudes of seismic events." JGR 121, 903–916. https://arxiv.org/abs/1508.04152. Full text open. Claim. Mean triggered magnitude rises linearly with parent magnitude [A].
- **Spassiani I., Sebastiani G. (2016).** "Magnitude-dependent epidemic-type aftershock sequences model for earthquakes." Phys. Rev. E 93, 042134. https://arxiv.org/pdf/1504.05868. Full text open (preprint, title differs; not opened). Claim and method [S].
- **Gossett D., Brudzinski M. R., Xiong Q., Hampton J. C. (2024).** Magnitude clustering versus inter-event distance and time. Seismica 3(2). https://seismica.library.mcgill.ca/article/view/1094 (doi:10.26443/seismica.v3i2.1094). Full text open. Claim. Clustering decays with distance and logarithmically with time, persists beyond 50 km and several days, and is absent in ETAS synthetics [A].
- **Mikami S., Hatano T. (2026).** "Earthquake magnitude clustering revealed by information gain." arXiv:2612.16266; listed as Phys. Rev. E 114, L062301. https://arxiv.org/html/2612.16266. Full text open. Claim.
  - Relative information gain about 0.001–0.01; Hakone about 0.1 bit/event; one swarm is only marginal [T].
  - Nulls are shuffles and an OFC model, not an incompleteness simulation [T].
- **Berman N., Zlydenko O., Gilon O., Matias Y., Bar-Sinai Y. (2026).** "Earthquake magnitudes depend on seismic history, as revealed by a neural network analysis." Sci. Rep. 16, 21076. https://arxiv.org/html/2408.02129 (publisher: https://www.nature.com/articles/s41598-026-48563-7, not opened). Full text open (preprint). Claim. About 0.07 bit/event over Gutenberg–Richter (Southern California, Japan, New Zealand) [A]. No synthetic null seen [T]. Code: https://github.com/Ner-Ber/MAGNET ; Zenodo record 14066185.
- **Lennartz S., Livina V. N., Bunde A., Havlin S. (2008).** "Long-term memory in earthquakes and the distribution of interoccurrence times." EPL 81, 69001. https://ueaeprints.uea.ac.uk/24854/ (not opened). Claim. Long-term correlation exponent about 0.4 in California [S].

### Other rebuttals and reviews

- **Davidsen J., Green A. (2011).** "Are earthquake magnitudes clustered?" PRL 106, 108502. https://journals.aps.org/prl/abstract/10.1103/PhysRevLett.106.108502. Abstract only. Rebuttal. Correlation is largely or wholly from incompleteness plus Omori decay [A]. No open copy found.
- **Davidsen J., Kwiatek G., Dresen G. (2012).** "No evidence of magnitude clustering in an aftershock sequence of nano- and picoseismicity." PRL 108, 038501. https://journals.aps.org/prl/abstract/10.1103/PhysRevLett.108.038501. Abstract only. Rebuttal. Null result in mine data [A].
- **Stallone A., Marzocchi W. (2019).** "Empirical evaluation of the magnitude-independence assumption." GJI 216, 820–839. https://academic.oup.com/gji/article/216/2/820/5151335. Full text open (first 100k characters read). Rebuttal. Independence holds reasonably well; larger triggered events sit farther from the sequence; one ETAS synthetic as sanity check [T].
- **Petrillo G., Zhuang J. (2022).** "The debate on the earthquake magnitude correlations: a meta-analysis." Sci. Rep. 12, 20683. https://www.nature.com/articles/s41598-022-25276-1. Full text open. Review. Of 29 studies, 49% report correlation and 51% reject it [T].

### Method: incompleteness and b value

- **van der Elst N. J. (2021).** "B-positive..." JGR 126, e2020JB021027. No open URL confirmed; abstract-level content only [S]. Method.
- **Hainzl S. (2016).** "Apparent triggering function of aftershocks resulting from rate-dependent incompleteness of earthquake catalogs." JGR 121, 6499–6509. https://gfzpublic.gfz.de/rest/items/item_1820895_3/component/file_1828891/content (open per search; not opened). Method.
- **Hainzl S. (2016).** "Rate-dependent incompleteness of earthquake catalogs." SRL 87(2A), 337–344. https://gfzpublic.gfz-potsdam.de/pubman/item/item_1541903_6/component/file_1882890/1541903.pdf (not opened). Method.
- **Hainzl S. (2022).** ETAS approach accounting for short-term incompleteness. https://gfzpublic.gfz.de/rest/items/item_5011405_3/component/file_5011654/content?download=true. Could not open (timed out). Method; blind-time model usable as a null generator [S].
- **Helmstetter A., Kagan Y. Y., Jackson D. D. (2006).** "Comparison of short-term and time-independent earthquake forecast models for southern California." BSSA 96, doi:10.1785/0120050067. https://central.scec.org/node/3700 (not opened). Method; usual source of Mc(t) = M − 4.5 − 0.75 log10 t. Their 2005 JGR paper gives 0.76: https://arxiv.org/pdf/physics/0407018 [S].
- **Lippiello E., Petrillo G. (2024).** "b-more-incomplete and b-more-positive." JGR. https://arxiv.org/pdf/2306.09574 (not opened). Method [S].
- **Prabowo H. H., Petrillo G. (2026).** "Is earthquake replenishment sufficient for unbiased b-value estimation?" https://arxiv.org/abs/2610.13380. Full text open. Method and simulation; concerns b bias, not magnitude dependence [A].
- **Herrmann M., Marzocchi W. (2021).** "Inconsistencies and lurking pitfalls in the magnitude-frequency distribution of high-resolution earthquake catalogs." SRL 92(2A), 909–922. https://zenodo.org/records/4428319. Open per search; not opened. Method. Mixed magnitude types, uneven completeness and processing bias distort the distribution [S].

### Citations of and code for Sornette & Petrillo 2026

- **GitHub issue:** https://github.com/OpenRSI-Foundation/physics-commons/issues/861. Open. A third-party problem proposal, not a rebuttal or replication. It links an independent pilot (yzshi5/Triggered-Earthquake-Magnitudes) that the proposal says does not replicate the paper.
- **Automated machine review** on pith.science: not peer review; seen only in search summaries, which report the authors' code as unreleased.

### Searched for and not found
- Preprint or published copy of Zhan et al. 2026.
- v2, code repository or data-availability statement for arXiv:2611.41350.
- Any independent reply, comment or replication of it.
- **Sornette & Zhuang (2026) comment on Lippiello's positive-difference result.** A search summary says arXiv:2611.41350 cites it as a preprint with that purpose. I found no copy, and my fetch of the paper did not confirm the citation.
- A reply by Lippiello and co-authors to Corrado et al.
- **A systematic study measuring how much apparent dependence each catalogue fault creates when true magnitudes are independent.** The nearest are Corrado et al., the nulls inside Sornette & Petrillo, Xiong et al., and Zhan et al. (unavailable).
- Any test isolating the effect of magnitude rounding, magnitude error, or space/time variation in b on apparent magnitude dependence.
- Taroni work on magnitude independence beyond the 2024 GJI note.
- Open full text for either Davidsen paper.
- PMC copies of the meta-analysis and Berman et al. showed a browser check; I did not try to pass it and used the other copies above.

# ETAS-positive: what could be read, and what could not

Read 2026-12-31 by two agents. Tags follow [RESEARCH_LANDSCAPE](../../docs/RESEARCH_LANDSCAPE.md). They are ours.

**The method's paper could not be opened.** Van der Elst & Hainzl, "ETAS-Positive: Extracting Unbiased Epidemic-Type Aftershock Models from Incomplete Earthquake Catalogs", BSSA, online 2026-09-14,
[doi 10.1785/0120260082](https://doi.org/10.1785/0120260082) [`single-study`]. It is marked open access, but the publisher answered automated requests with 403 and the GFZ copy timed out (twice, on two tries).
No preprint and no code by the authors was found; the search for code was partial. **A person can open it in a browser. Nobody here has seen its equations, tables or parameter values.**

## What the authors say in open abstracts

| Point | Words, or what we take from them | Where |
|---|---|---|
| Events kept | "every earthquake defines the start of a 'complete' interval terminated by the next larger earthquake. In situations where there is no next larger earthquake, the open interval is used. The ETAS+ likelihood is then maximized only over these complete intervals." | [SSA 2024 abstract](https://seismosoc.secure-platform.com/a/solicitations/35/sessiongallery/867/application/11499) |
| Margin | "a small positive magnitude adjustment". Its value is not given | the same |
| Assumption | completeness "either consistently improves or remains stable during the intervals between seismic events" | StatSei13 abstract book, p. 37 |
| Claim | "nearly unbiased parameter estimates even from highly incomplete catalogs"; in southern California α approaches b | [USGS record of the paper's abstract](https://pubs.usgs.gov/publication/70283297) |
| Forecasts | catalogues are simulated from the fitted parameters as usual; "ETAS+ improves the forecast relative to a uniform completeness model". No number given | [SCEC 2024 poster abstract](https://central.scec.org/publication/13953) [`single-study`, `preprint`] |

**Undetected parents.** None of these abstracts mentions them. A search engine's paraphrase of the paper says that it "does not attempt to correct for bias due to missing parents". We did not see that sentence in the text, so it is weak evidence.

**Not known to us:** whether an event that ends several intervals counts several times; whether recorded events outside the pairs stay as sources; the margin; how b is treated; whether space is modelled; how well background and branching ratio were recovered; any score of a forecast.
No replication, rebuttal or independent test was found.

## A different estimator with the same name

The `etas` package this project pins has `mc="positive"` (read, not run). It is **not** what the abstracts describe:

- it compares each event with the one *just before* it, not with the next larger one;
- it drops the other events as **sources** too, and multiplies each kept source by `exp((β − α)(m_previous + δ − m_ref))`;
- it cites b-positive (2021), not ETAS-positive, and we found no test of it in the package.

## Where it comes from, and criticism

| Work | Read | What matters here |
|---|---|---|
| b-positive, van der Elst 2021, [doi](https://doi.org/10.1029/2020JB021027) [`replicated` for transient incompleteness] | abstract | Positive differences between successive magnitudes keep the b-value |
| a-positive, van der Elst & Page 2023, [doi](https://doi.org/10.1029/2023JB027089) [`single-study`] | abstract | Rates from the time to the next larger event. No parentage, so undetected parents do not arise |
| Lippiello & Petrillo, [arXiv 2306.09574](https://arxiv.org/abs/2306.09574) [`single-study`] | text | Exact only for a sharp threshold and events close in space. With detection that varies in space, unrestricted b-positive did worse than ordinary maximum likelihood |
| Lippiello, Godano & Petrillo, [arXiv 2504.04663](https://arxiv.org/abs/2504.04663) [`single-study`] | text | Plain b-positive too low at essentially every margin, with both kinds of incompleteness |
| Biondini et al. 2026, [doi](https://doi.org/10.1038/s41598-026-80286-7) [`single-study`] | discussion | A slowly varying network needed a margin of 0.5 |
| Li & Luo 2024, [doi](https://doi.org/10.1093/gji/ggae124) [`single-study`] | abstract | On real-time catalogues accurate b-values are hard to get with any of three methods, b-positive among them |
| Sornette & Werner 2005, [arXiv physics/0501049](https://arxiv.org/abs/physics/0501049) [`single-study`, theory] | text | Undetected parents lower the apparent branching ratio and raise the apparent background |
| Mizrahi et al. 2021, [arXiv 2105.00888](https://arxiv.org/abs/2105.00888) [`single-study`] | text | The one ETAS method read here that corrects for undetected parents. It needs a completeness function |

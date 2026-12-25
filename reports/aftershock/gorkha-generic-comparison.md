## gorkha - generic Reasenberg-Jones against the committed ETAS run

- mainshock `us20002926` M7.8; target threshold M4.7
- regime `ANSR-SHALCON` (ACR (shallow) - active crustal region, shallow continental): a_mean -2.42, sigma_a 0.495, b 1.000, p 0.98, c 0.018 d
- likelihood counts events at or above M4.4
- generic parameters: Page, van der Elst, Hardebeck, Felzer & Michael (2016), BSSA 106(5), 2290-2301, doi:10.1785/0120160073, as distributed in PageEtAlGenericParams_032116.csv / GenericRJ_ParametersFetch.json by opensha-oaf (CC0 1.0), retrieved 2026-09-10

| issue | horizon | observed | ETAS lambda | generic lambda | Bayesian lambda | obs/ETAS | obs/generic | obs/Bayes | n in likelihood |
|---|---|---|---|---|---|---|---|---|---|
| +1h | 1d | 43 | 3.37 | 25.6 | 24.5 | 12.75 | 1.68 | 1.75 | 20 |
| +1h | 7d | 57 | 3.77 | 43.3 | 41.5 | 15.12 | 1.32 | 1.38 | 20 |
| +1h | 30d | 107 | 4.01 | 57.3 | 54.8 | 26.67 | 1.87 | 1.95 | 20 |
| +1d | 1d | 11 | 2.78 | 6.3 | 7.69 | 3.96 | 1.75 | 1.43 | 87 |
| +1d | 7d | 15 | 4.3 | 19.3 | 23.5 | 3.49 | 0.78 | 0.64 | 87 |
| +1d | 30d | 65 | 5.28 | 32.3 | 39.5 | 12.31 | 2.01 | 1.65 | 87 |
| +7d | 1d | 0 | 1.27 | 1.27 | 1.54 | n/a | n/a | n/a | 130 |
| +7d | 7d | 2 | 3.44 | 6.62 | 8.03 | 0.58 | 0.30 | 0.25 | 130 |
| +7d | 30d | 53 | 4.92 | 16.1 | 19.5 | 10.77 | 3.30 | 2.72 | 130 |

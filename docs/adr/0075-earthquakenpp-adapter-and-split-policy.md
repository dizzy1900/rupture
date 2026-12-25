# ADR-0075 — EarthquakeNPP is read at a pinned commit; its split dates are kept, its counts are not

- **Status:** proposed
- **Date:** 2026-12-24 (UTC)
- **Implements:** [ADR-0061](0061-interoperate-with-csep-do-not-fork.md) (consume benchmarks, do
  not fork them), [ADR-0062](0062-third-party-licence-quarantine.md) (licence quarantine; item 10
  asks for a clarification of its decision 1)
- **Related:** [ADR-0019](0019-target-thresholds-and-california-magnitude-policy.md) (magnitude
  policy), [ADR-0059](0059-reference-baseline-set.md) (the reference set),
  [ADR-0066](0066-etas-i.md) (ETAS-I)

## Context

Rupture's scored windows are too few to separate ETAS-I from ETAS: Türkiye's 55 are worth about
1.8 independent ones ([ADR-0065](0065-block-bootstrap-intervals.md)). EarthquakeNPP (Stockman,
Lawson & Werner, arXiv:2410.08226v3) publishes denser Californian catalogues with chronological
splits. Reading its files and their origins turned up facts that fix how they may be used; the
tables are in [`../DENSE_BENCHMARK.md`](../DENSE_BENCHMARK.md).

## Decision

1. **Pinned commit and pinned digests.** `rupture.adapters.catalogs.earthquakenpp` reads the
   processed CSVs at commit `26d18048` and refuses a payload whose sha256 differs. Upstream
   regenerated five of the catalogue files on 2026-01-30; a moving reference would change a benchmark
   silently.
2. **The published split dates are the splits.** Auxiliary, training, validation and testing,
   half-open `[start, end)`. `load_development` never builds a test-period event. Loading the
   testing split is a scoring act and belongs behind a registration (ADR-0056).
3. **Published event counts are reference values, not assertions.** At the pinned commit only
   SCEDC_25, SCEDC_30 and Japan_Deprecated reproduce their published training count (as the rows
   before testing start that pass the magnitude cut). The other seven datasets (ComCat_25,
   SCEDC_20, SanJac_10, SaltonSea_10, WHITE_06 and both synthetic sets) do not, and for each of
   them published training plus testing also exceeds the number of rows in the whole file.
4. **No magnitude is relabelled.** The files carry no magnitude type (upstream's WHITE notebook
   shows that origin file heading its magnitudes `Ml`, which a magnitude policy has to take into
   account). Events are `MagnitudeType.OTHER` with `mw` null. A scoring run must apply a magnitude
   policy (as ADR-0019 did for California) as an explicit, recorded step named in its registration.
   The adapter does not take that step.
5. **The magnitude cut is the benchmark ETAS cut**: bin to 0.1 (half up), keep `>= Mc`.
6. **Published rows are preserved as published**, including upstream coordinate jitter and, in the
   SCEDC files, quarry blasts. A cleaned catalogue is a different dataset and gets a different
   name; it is not substituted under the benchmark's.
7. **Bytes are committed only where a grant allows it**: one verbatim training-period slice of
   WHITE_06 (CC BY 4.0). None for ComCat, Japan, SCEDC, QTM or the synthetic files. ComCat's
   USGS-authored data are U.S. public domain, but that statement does not separately cover solutions
   contributed by regional networks, no redistribution grant for them was found, and the files do not
   say which rows those are. In a 300-row ComCat_25 slice cut for tests (data rows 40,945 to 41,244,
   sha256 `f8226799f2dedf05dd344d739e41de5d44e30a231b98ac7f4dfeaea8ef755197`), 288 rows have the same
   origin time and magnitude as rows of the SCEDC file. That slice is not published.
   `rupture catalog fetch-earthquakenpp <dataset>` downloads a pinned file into the git-ignored
   `data/raw/earthquakenpp/` of the checkout it runs from, and has no option for another destination.
   The adapter refuses to download to, or cache in, a path inside a git work tree unless
   `git check-ignore` reports it as ignored; a path outside every work tree is allowed. The fixture
   writer refuses every dataset but WHITE_06.
8. **Simulated datasets are named `synthetic_*`** and every catalogue built from them says so.
9. **Dataset names are not independent samples.** SCEDC_20/25/30 are nested thresholds of one
   file, 85 % of SCEDC_25's 1985–2006 events have a counterpart in ComCat_25, and WHITE_06 and
   SanJac_10 cover overlapping ground. A claim counts catalogues with disjoint earthquakes, or says
   that it does not.
10. **Publishing results computed from a file with no grant needs the owner's decision.** ADR-0062
    decision 1 says a `no-explicit-grant` asset may not be "vendored, redistributed, or used in
    anything rupture publishes". Read literally, that covers scores and counts as well as rows, for
    ComCat_25, Japan_Deprecated, both QTM sets and both synthetic sets. The SCEDC files are not in
    this class: their grant covers use and public display. The proposed clarification, to be accepted
    or refused with this ADR, is that aggregates from which no row can be recovered (counts, fitted
    parameters, scores) may be published, and rows may not. The counts in `DENSE_BENCHMARK.md` already
    rest on that reading. No score from these files is published before the decision; if the
    clarification is refused, their counts come out too. ADR-0062 decision 2 asks for the rights
    holder to be asked and the asking recorded: no such request is recorded in this repository.

## Consequences

- The benchmark cannot yet be scored: the ETAS adapter filters on `mw`, so it sees no event until
  item 4's step exists. ETAS-I can issue a forecast (ADR-0073, proposed) but has no likelihood.
  Scored: untested.
- A comparison on these catalogues also needs a declared evaluation measure for targets under
  Mc(t): ETAS-I forecasts the complete rate and the recorded targets are thinned. It is not chosen
  here (DENSE_BENCHMARK.md sections 5 and 7).
- Comparisons against EarthquakeNPP's published ETAS numbers are not like-for-like until the
  count discrepancies in item 3 are explained. They have not been raised with the authors.
- A contributor without the licence to redistribute can still fetch every file for their own use;
  offline tests exercise the shared logic on the committed WHITE_06 slice and on the repository's
  Kahramanmaraş ComCat bundle, whose solutions are USGS's own. That ComCat_25's own file parses is
  checked only by the opt-in integration test.

## Alternatives considered

- **Depend on a clone or a git submodule of EarthquakeNPP.** Rejected: it vendors data with no
  redistribution grant and pulls in submodules under CC BY-NC 4.0.
- **Rebuild the catalogues from their origins.** Deferred. It would give magnitude types and event
  types back, and would no longer be the benchmark.
- **Set `mw = magnitude` in the adapter.** Rejected: SCSN mixes magnitude types, and a silent
  relabel at ingestion cannot be seen downstream.

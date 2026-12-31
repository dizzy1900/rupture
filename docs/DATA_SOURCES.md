# Data sources

Everything it does starts from public catalogues, fault
databases and source models listed here. Every record ingested from any of them carries a
provenance record (`source`, `source_url`, `retrieved_at`, `sha256`, `licence`,
`adapter_version`); unknown values are `null`. Adapters fetch or fail loudly; none synthesises
rows.

Licence statements below are as understood on 2026-09-03; the authoritative text is at each
provider's URL, and the `licence` field on each record repeats what the adapter recorded at
retrieval time. If a statement here is found to be wrong, correct the adapter's recorded licence
and this table together.

## Sources

| Source | Access / URL | Format | Licence | Size (approx.) | Refresh | What rupture stores | Provenance captured |
|---|---|---|---|---|---|---|---|
| **USGS ComCat** (ANSS Comprehensive Earthquake Catalog) | FDSN event web service, `https://earthquake.usgs.gov/fdsnws/event/1/query` with `format=geojson` (paged by time); GeoJSON is used because it carries the `type` field (`earthquake`, `landslide`, `explosion`, ...) and per-event `net`, `magType`, `updated` | GeoJSON | US Government work, public domain (USGS) | tens of MB per region for the full period; a few hundred kB per month | daily | `data/raw/comcat/<region>/<from>_<to>.geojson`; parsed to `data/interim/comcat/<region>.parquet` with `event_type` mapped and retained (landslide-type entries **kept and tagged**, never dropped) | `source=usgs-comcat`, query URL, `retrieved_at`, `sha256` of the GeoJSON page, `licence`, adapter version; per event: `updated` timestamp and `net` |
| **USGS ComCat stored versions** (ADR-0072) | the same service, one event per request: `eventid=<id>&format=geojson&includesuperseded=true`. Refuses more than 500 requests in 5 minutes. Past versions exist from March 2013 only | GeoJSON | public domain (USGS) for USGS-authored data; that statement does not separately address solutions contributed by regional networks (`ci`, `nc`, `nn`, `uu`, `uw`, `ak` and others), and no redistribution grant was found for them | 45 KB (Nepal, Türkiye) to 116 KB (California) per event as served; 2.5 to 4.5 origin versions each on average | when a fixture is re-cut or a bundle downloaded | origin versions (time, place, magnitude, status, `updateTime`, `indexTime`); every other product dropped. Committed for Türkiye and Nepal under `data/fixtures/comcat_history/`; California and the coverage sample only as `data/raw/comcat_history/manifest.json` (digests and counts) | per event: `source_url`, `retrieved_at`, sha256 of the full response |
| **ComCat detail products** (ShakeMap, PAGER, ground failure) | `usgs-libcomcat` (PyPI), optional extra `rupture[comcat-products]`; used by F3 | product JSON / GeoTIFF | public domain (USGS) | per event, MB scale | on demand | committed slices for Gorkha under `tests/fixtures/cascade/gorkha-2015/` (see the Prompt 2 table below); nothing else is stored | as above, plus product `code`/version |
| **ISC Bulletin** | ISC FDSN event service, `https://www.isc.ac.uk/fdsnws/event/1/query`, text output, paged one calendar year per request (HTTP 413 bisects the window); reviewed bulletin lags real time by roughly two years, so recent windows fall back to ComCat/GCMT. The text format carries one (preferred) magnitude per event | FDSN text | ISC data policy: free for research with attribution to the ISC (see `https://www.isc.ac.uk`) | MB scale per region | monthly (reviewed bulletin) | raw pages cached under `data/raw/isc/` keyed by query URL; merged directly into `data/catalogs/<region>/` | `source=isc`, query URL, `retrieved_at`, `sha256`, `licence`, adapter version; per event: ISC `eventid` and magnitude author |
| **ISC-GEM** Global Instrumental Earthquake Catalogue | download page `https://www.isc.ac.uk/iscgem/download.php` (form-gated: `request_catalogue.php` is an HTTP POST form; the user downloads the CSV manually and sets `RUPTURE_ISC_GEM_CSV`). Version 12.1 dated 2025-11-27 as of 2026-09-03 | CSV | CC-BY-SA 3.0 (unported), (C) International Seismological Centre and GEM Foundation, as stated on the download page on 2026-09-03; cite Storchak et al. 2013/2015, Di Giacomo et al. 2015 | a few MB | with each ISC-GEM release (roughly yearly) | read from the path in `RUPTURE_ISC_GEM_CSV` at build time (not copied); clipped per region at merge time. **No fixture is committed**: the CSV was not obtainable without the form | `source=isc-gem`, download page URL and local path, `retrieved_at` (file mtime), `sha256` of the CSV, `licence`, adapter version |
| **GCMT** Global Centroid-Moment-Tensor catalogue | `https://www.globalcmt.org/`; NDK files from LDEO: `jan76_dec20.ndk` (23.0 MB, 1976–2020, 56 832 events), monthly final files `NEW_MONTHLY/<yyyy>/<mon><yy>.ndk` (60–85 kB each; available through apr26 on 2026-09-03) and the quick-CMT file `NEW_QUICK/qcmt.ndk` for months without a final file yet | NDK (fixed-format text, 5 lines per event) | free for research with citation of Ekström, Nettles & Dziewoński 2012 (see site) | ~23 MB + monthly files (kB) | monthly | `data/raw/gcmt/` (cache keyed by URL); events carry Mw from the scalar moment, centroid location/time, and the reference hypocentre in `provenance.notes` | `source=gcmt`, file URL, `retrieved_at`, `sha256` per file, `licence`, adapter version; per event: GCMT event name, quick/standard flag in `raw_type` |
| **GEM Global Active Faults Database** | `https://github.com/GEMScienceTools/gem-global-active-faults` (harmonised GeoJSON, ~10.6 MB) | GeoJSON | **CC-BY-SA-4.0** (attribution: Styron & Pagani 2020; derived GeoParquet inherits share-alike, see ADR-0007) | ~10.6 MB | with each database release | `data/interim/gem_active_faults.parquet` (GeoParquet, all fields kept, per-region clips at use time) | `source=gem-gaf`, file URL and commit, `retrieved_at`, `sha256`, `licence=CC-BY-SA-4.0`, adapter version |
| **OpenQuake source models** | `turkiye-eaf`: ESHM20 (Danciu et al. 2021/2024) from the EFEHR GitLab project `efehr/eshm20`, directory `oq_computational/oq_configuration_eshm20_v12e_region_main` (source-model logic tree `source_model_logic_tree_eshm20_model_v12e.xml`, GSIM logic tree `gmpe_complete_logic_tree_5br.xml`, 55 files, 40.2 MB at commit `fbd334de`), OpenQuake NRML 0.4. `california`: none openly licensed in NRML verified (USGS NSHM is public domain but in nshmp format). `nepal-himalaya`: none openly licensed found. See ADR-0008 | NRML XML + logic-tree XML | ESHM20: **CC-BY-4.0** per the repository `LICENSE` and `oq_computational/README.md` (verified 2026-09-03), with the citation Danciu et al. 2021, doi:10.12686/ESHM20-OQ-INPUT required | 40.2 MB for the whole mainland-model directory (all of it is fetched; no clip is needed) | with each model release | `data/raw/eshm20/` with `manifest.json` (paths, sizes, sha256, blob ids, commit, licence text) | `source=eshm20`, repository URL and commit, `retrieved_at`, `sha256` per file, `licence`, adapter version |
| **OpenQuake demos** | bundled with the engine source in the pinned image `openquake/engine:3.26.2` (`demos/hazard/AreaSourceClassicalPSHA` and siblings) | job.ini + NRML | as the OpenQuake engine (AGPL-3.0 for the engine; demo inputs distributed with it) | kB | with the image tag | nothing persistent; run as the `validate-hazard` integration test | image tag and digest recorded in the gate output |
| **NGL GNSS** (Nevada Geodetic Laboratory daily tenv3) | HTTPS `https://geodesy.unr.edu/gps_timeseries/IGS14/tenv3/IGS14/<SITE>.tenv3` (the older documented path under `/gps_timeseries/tenv3/IGS14/` 404'd on 2026-09-13). No API key. | tenv3 text | **CC-BY-4.0**: NGL's [disclaimer](https://geodesy.unr.edu/Disclaimer.php) applies the [NBMG data products policy](https://nbmg.unr.edu/Copyright.html), which grants it (both read 2026-12-24; ADR-0067, amended). NGL asks for citation of Blewitt, Hammond & Kreemer 2018, doi:10.1029/2018EO104623 | parent series MB-scale; committed fixture is a 21-line prefix | daily final (IGS orbits ~14 d lag); rapid ~1 d (documented, not measured here) | `data/fixtures/ngl_gnss/` cut of station P595; live fetch is not cached in git | `source=ngl-gnss`, source URL, `retrieved_at`, sha256 of the cut, parent sha256, licence/citation as published |
| **NGL GNSS, IGS20 series** used by the detectability demonstration (ADR-0076): daily tenv3, five-minute kenv, and NGL's table of potential steps | `https://geodesy.unr.edu/gps_timeseries/IGS20/tenv3/IGS20/<SITE>.tenv3`; `https://geodesy.unr.edu/gps_timeseries/IGS20/kenv/<SITE>/<SITE>.<YEAR>.kenv.zip`; `https://geodesy.unr.edu/NGLStationPages/steps.txt`. No API key | tenv3 text; zip of one gzipped `.kenv` text file per day; text | **CC-BY-4.0**, as above; the DOIs of the original observations are listed per station in the evidence files | ~90 MB for 18 daily series, 12 five-minute station-years and the 7 MB step table | NGL reprocesses its series, so a later download will not match the recorded checksums | nothing but the cut in `tests/fixtures/geodesy/ngl_wasatch/`; raw files go to the `--cache` directory the user names | per file in `reports/detectability/demo-wasatch-*.json`: source URL, `retrieved_at`, sha256, size, station DOIs |
| **USGS real-time earthquake GeoJSON feeds** | `https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_day.geojson` and siblings (live). Offline tests parse a one-day cut of the committed ComCat Ridgecrest GeoJSON, not a live poll. | GeoJSON | US Government work, public domain (USGS) | tens of kB per day | minutes | `data/fixtures/usgs_feed/`; live fetch is not cached in git | `source=usgs-realtime-feed`, feed or parent URL, `retrieved_at`, sha256, licence |
| **EarthquakeNPP** benchmark catalogues (Stockman, Lawson & Werner, arXiv:2410.08226v3) | `https://github.com/ss15859/EarthquakeNPP` at commit `26d18048`; `rupture catalog fetch-earthquakenpp <dataset>` | CSV | code MIT; data per file: WHITE CC BY 4.0; SCEDC use and display, no redistribution; ComCat, Japan, QTM and the simulated sets `no-explicit-grant` (`docs/DENSE_BENCHMARK.md` § 2) | eight files, 57 MB | none: pinned commit and sha256 | one WHITE slice, `data/fixtures/earthquakenpp_white/`; every other file goes to the git-ignored `data/raw/earthquakenpp/` and is never committed (ADR-0075) | `source=earthquakenpp`, file URL at the commit, sha256, per-file licence |
| **PB2002 plate-boundary steps** (Bird 2003, doi:10.1029/2001GC000252; ADR-0080) | `http://peterbird.name/oldFTP/PB2002/PB2002_steps.dat.txt`; `python -m rupture.pipelines.plate_boundary_lengths fetch` | fixed-width text, 5,819 rows | **none stated** by the author; the publisher's record links to its general terms. **Never commit the file** | 0.6 MB | fixed file, sha256 in the loader | the file in git-ignored `data/raw/pb2002/`; lengths and counts in `docs/evidence/plate_boundary_lengths.json` | URL, sha256, licence in the evidence |

### Prompt 2 sources (loss, cascade, aftershock)

The table above is the catalogue-and-hazard lane. Prompt 2 added these; they are listed here so
that every input rupture uses can be found in one place with its licence.

| Source | Access / URL | Format | Licence | Size | What rupture stores | Used by |
|---|---|---|---|---|---|---|
| **USGS ground-failure models** (Nowicki Jessee et al. 2018; Zhu et al. 2017) | `https://code.usgs.gov/ghsc/esi/groundfailure/groundfailure`, `main` branch (the repository does not tag releases) | `.ini` configuration + `.py` reference implementation | **CC0-1.0** (US public domain; `LICENSE.md` carried alongside) | ~18 kB | `tests/fixtures/cascade/usgs_groundfailure/`, the `.py` files renamed `.py.txt` so ruff and mypy skip them. They are the machine-readable source of every coefficient in `src/rupture/cascade/coefficients.py` and are re-parsed at gate time so drift fails the build | F3 |
| **USGS ComCat detail products** (ShakeMap, ground failure) for Gorkha `us20002926` | the event's `detail_url`, product grids | CSV slices + product JSON | public domain (USGS) | ~1.5 MB | `tests/fixtures/cascade/gorkha-2015/` — real ShakeMap and real USGS ground-failure coverages over 84–86.5 E / 26.3–28 N, cell values verbatim | F3 reproduction, `validate-cascade` |
| **OpenQuake GSIM expected-value tables** | `gem/oq-engine`, ref `engine-3.26`, the committed verification tables for BSSA14 and BC Hydro | CSV | **AGPL-3.0-or-later**, carried unmodified | ~1 MB | `tests/fixtures/risk/gsim/` — the reference values rupture's native GSIMs are checked against at gate time (ADR-0020, ADR-0033) | F2, `validate-risk` |
| **FEMA HAZUS 5.1 Earthquake Model Technical Manual** (July 2022) | `https://www.fema.gov/sites/default/files/documents/fema_hazus-earthquake-model-technical-manual-5-1.pdf` (sha256 recorded) | table blocks sliced with `pdftotext -layout`, committed unedited | US Government work (FEMA); freely reproducible | tens of kB | `tests/fixtures/risk/vulnerability/hazus51/` — the fragility and consequence parameters coded in `adapters/vulnerability/hazus.py` are tested against them | F2 |
| **USGS NEIC finite-fault inversion**, Gorkha 2015 | `https://earthquake.usgs.gov/product/finite-fault/us20002926/us/1539809906375/complete_inversion.fsp` | SRCMOD FSP | US Government work (USGS); public domain | kB | `tests/fixtures/risk/scenarios/gorkha2015/` — the Gorkha-repeat scenario's rupture plane is built from it | F2 |
| **IRENA (2024), *Renewable power generation costs in 2023*** | ISBN 978-92-9260-621-3 | published figure, not a file | IRENA publication; cited, not redistributed | — | nothing; the number (USD 2 806/kW, global weighted-average total installed cost of new hydropower) is quoted in `adapters/exposure/valuation.py` with its reference | F2 replacement value |
| **`serac` AOI files** | `https://github.com/dizzy1900/serac`, commit `8eee940` | GeoJSON + `aoi.json` | **Apache-2.0**, copied verbatim with serac's attribution | ~1 MB | `tests/fixtures/cascade/serac/` and `tests/fixtures/risk/exposure/lhende-khola-trishuli/`. These are serac's files, not rupture's: rupture does not present them as its own, does not edit them and does not re-derive them | F2 exposure, F3 slope units |

Two honesty notes on that table. The **HAZUS and IRENA figures are published sources**; the
hydropower-component fragility functions that sit beside them in the loss layer are **not** —
no published source was found for intake and penstock components, so they are parameterised and
flagged `assumption: true`, and 27 % of the Trishuli loss rests on them (`docs/RISK.md`,
`RELEASE_STATUS.md`). And serac has **not** published a `slope-unit.v0` export, so the terrain
attributes rupture would need are null and the terrain screens report *not applied* (ADR-0027).

Source precedence at merge time (location and time): ISC-GEM > ISC > ComCat > GCMT centroid
(GCMT supplies Mw and wins location only when it is the sole source); duplicates identified by a
time window of ±16 s and a distance of ≤ 100 km following Weatherill, Pagani & Garcia (2016),
with GCMT matched on its reference hypocentre; every merge decision is written to the per-event
homogenisation log. The full rules are ADR-0017 and `docs/CATALOG_BUILD.md`; magnitude
conversions and their citations are also summarised in `GLOSSARY.md` § Magnitude types.

## Fixtures

Small, **real** slices are committed under `data/fixtures/` (the catalogue lane, 1.9 MB in total;
the largest file is 329 kB) and under `tests/fixtures/` (the Prompt 2 lanes: `cascade` 1.6 MB,
`risk` 1.1 MB, `forecasting` 1.1 MB, `aftershock` 920 kB, `geodesy` 0.8 MB, `models` and `hazard`
68 kB and 64 kB).
Each is a byte-exact service response or a verbatim subset, cut by the adapter, with the query
recorded. Every fixture directory carries a `provenance.json`; the Prompt 2 ones are listed with
their sources and licences in the Prompt 2 table above.

| Fixture | Content | Sources in the slice |
|---|---|---|
| `comcat/gorkha-2015-30d-m4.geojson`, `isc/gorkha-2015-7d-m4.txt`, `gcmt/apr15.ndk` + `may15.ndk` | 2015-04-25T00:00:00Z to +30 d (ISC: +7 d), M ≥ 4, bbox 80–89E / 26–31N; includes the M7.8 mainshock and the 2015-05-12 M7.3 aftershock, which appear in all three sources so the merge is exercised | ComCat GeoJSON page, ISC FDSN text page, whole GCMT monthly NDK files |
| `comcat/kahramanmaras-2023-30d-m4.geojson`, `isc/kahramanmaras-2023-7d-m4.txt`, `gcmt/feb23.ndk` + `mar23.ndk` | 2023-02-06T00:00:00Z to +30 d (ISC: +7 d), M ≥ 4, bbox 35–42E / 35.5–40N; the doublet and its aftershocks | ComCat, ISC, GCMT |
| `comcat/ridgecrest-2019-30d-m3.5.geojson`, `isc/ridgecrest-2019-7d-m3.5.txt`, `gcmt/jul19.ndk` + `aug19.ndk` | 2019-07-04T00:00:00Z to +30 d (ISC: +7 d), M ≥ 3.5, bbox −122–−114E / 32–37.5N | ComCat, ISC, GCMT |
| `comcat/nepal-2026-landslide-us7000tbwb.geojson` | ComCat GeoJSON, 2026-08-20 to 2026-09-01, M ≥ 4, bbox 80–89E / 26–31N, `eventtype` unrestricted; contains `us7000tbwb` (`type=landslide`, M5.2 `ms_vx`, 2026-08-26) and `us7000tc90` (landslide, M4.2) | ComCat |
| `gem_faults/gem_active_faults_harmonized.nepal-bbox.geojson` | the 59 GAF features intersecting 80–89E / 26–31N, copied verbatim from the 13 696-feature file (parent sha256 recorded) | GEM GAF (CC-BY-SA-4.0) |
| `eshm20/source_model_logic_tree_eshm20_model_v12e.head2048.xml` | byte-exact first 2048 bytes of the ESHM20 source-model logic tree at commit `fbd334de` | ESHM20 (CC-BY-4.0) |
| `comcat_history/{turkiye-2013-2023,nepal-2005-2015}.jsonl.gz` | every stored origin version of each event in the box and period, deleted events included, one event per line; cut from real responses with the non-origin products removed. Re-cut with `rupture catalog refresh-history-fixtures` (about 20 minutes), not with `refresh-fixtures` | ComCat; every origin product was issued by USGS or, for one, NOAA. Some restate another catalogue's solution, and each such record's licence label says so: ISC-GEM (CC BY-SA 3.0; cite as above), GCMT (free for research with citation), HRV, KOERI (`isk`), DMN, Duputel, NDI |
| `ngl_gnss/P595.tenv3.head` | header plus first 21 data lines of NGL IGS14 daily tenv3 for PBO station P595 (Ridgecrest area); byte-exact prefix of the 2026-09-13 parent file | NGL GNSS |
| `earthquakenpp_white/white-20100707T2300-400rows.csv` | 400 consecutive rows of the EarthquakeNPP WHITE file from 2010-07-07 23:00 UTC (training period), verbatim; cut with `write_fixture` in `src/rupture/adapters/catalogs/earthquakenpp.py` | EarthquakeNPP WHITE (CC BY 4.0) |
| `tests/fixtures/geodesy/ngl_wasatch/` | five Wasatch Front stations (COON, P088, P116, P117, RBUT), IGS20 daily tenv3, every line of 2010-2011, byte-exact; and two five-minute days of P117, 1 and 2 January 2018 (parent sha256 recorded for each) | NGL GNSS (CC-BY-4.0) |
| `usgs_feed/all_day.ridgecrest-2019-07-06.geojson` | one UTC day cut of the committed ComCat Ridgecrest GeoJSON (parent sha256 recorded), used to exercise the real-time feed parser offline without a live poll | USGS ComCat (same licence) |

**Downloaded, not committed.** The California history (4,009 events) and the coverage sample (421
events) behind ADR-0072 hold regional networks' solutions. Fetch them when needed:

    uv run rupture catalog download-history california-2018-2019   # about 466 MB, 50 minutes or more
    uv run rupture catalog download-history coverage-sample        # about 55 MB, 6 minutes or more

They go to `data/raw/comcat_history/`, which git ignores apart from `manifest.json`. ComCat revises its
records, so each command compares what it got with the recorded cut and prints both digests and counts.
Do not commit or republish the files.

Two ComCat slices are **downloaded when needed and not committed**. Almost all of their records were
contributed by regional networks (net codes `ci`, `nc`, `nn`, `uu`). The USGS public-domain statement
does not separately cover those, and no redistribution grant was found.

| Slice | Content | Command | Download |
|---|---|---|---|
| `california-2017` | 2017, M ≥ 0.5, bbox −122–−114E / 32–37.5N; 18 203 events in the original cut | `uv run python -m tests.fixtures.completeness.download california-2017` | 13.3 MB |
| `ridgecrest-2019` | 14 days from 2019-07-04, M ≥ 1.5, bbox −118.5–−117E / 35–36.5N; 10 490 events in the original cut | `uv run python -m tests.fixtures.completeness.download ridgecrest-2019` | 7.6 MB |

They are written to `data/raw/completeness/`, which git ignores. The query, digests and counts of the
original cuts are in `tests/fixtures/completeness/recorded_cuts.json`, and the command says how a new
download differs from them. They are the input to part of `reports/COMPLETENESS_FIELD.json`
(ADR-0074).

`rupture catalog refresh-fixtures` re-cuts the ComCat, ISC and GCMT files with the queries in
`src/rupture/adapters/catalogs/refresh.py` and rewrites each `provenance.json`. There is no
ISC-GEM fixture (form-gated download; ADR-0005).

Rules:

1. Every fixture directory contains a `provenance.json` with the same six provenance fields as a
   catalogue record, plus the exact query used to cut it and the `sha256` of the raw payload it
   was cut from.
2. Fixtures are **never edited by hand**. To change one, re-run the adapter with the recorded
   query, re-record provenance, and commit both. A fixture whose contents cannot be reproduced
   from its provenance is removed. Some fixtures are third-party *source or documents* rather than
   data — the USGS ground-failure reference implementation, the HAZUS table blocks, OpenQuake's
   GSIM verification tables, serac's AOI files. The same rule applies with more force: they are
   carried verbatim under their own licences, and rupture's conventions about the contents of
   rupture's own files (the no-`TODO` rule, ruff, mypy) do not reach into them.
3. Fixtures are what they say they are. ETAS fits run on them in unit tests are smoke fits with
   fixed seeds and reduced iterations; they are never reported as baselines.
4. `make validate-catalog` checks that `us7000tbwb` is present in the built offline catalogue
   with `event_type=landslide` and that no duplicates survive the merge.

## EarthquakeNPP: where the assessment went

The benchmark's catalogues can be read (`rupture catalog fetch-earthquakenpp`). Their licences, their
counts and what they could tell ETAS-I from ETAS are in [`DENSE_BENCHMARK.md`](DENSE_BENCHMARK.md),
which replaces an earlier scoping assessment kept here. That assessment called ComCat_25 US public
domain. That holds only for data USGS authored, and no redistribution grant was found for the solutions
regional networks contributed.

For comparison, on rupture's own regions before each test period, the share of events recorded while
the Helmstetter et al. (2006) `Mc(t)` stood above the catalogue's Mc is 4.3 % in `nepal-himalaya` (Mc
4.4) and 0 % in `turkiye-eaf` (Mc 4.3).

## The > 5 GB and paid-API rule

Non-negotiable 7: **ask before downloads > 5 GB or paid API calls.**

- Nothing in this table is paid. All sources are free public services or downloads; no API key
  purchases anything.
- Nothing in this table approaches 5 GB. The largest single pulls are the GCMT NDK (~23 MB), the
  GEM faults GeoJSON (~10.6 MB), the ESHM20 files needed for the EAF clip, and the OpenQuake
  engine image (a Docker pull of order 1 GB, well below the threshold). Full-period ComCat pulls
  for a region are tens of MB.
- If a future source (for example a global ShakeMap archive, a DEM for F3, or a full GEM
  hazard mosaic) would exceed 5 GB, the adapter must stop and the request must be raised with
  the user before any bytes are fetched. Sizes are recorded in the provenance so the ledger can
  show how much was pulled.

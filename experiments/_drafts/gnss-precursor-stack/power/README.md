# Power calculation behind the GNSS precursor draft

This folder holds the scripts and outputs behind the numbers in
[`docs/GNSS_PRECURSOR_PROTOCOL.md`](../../../../docs/GNSS_PRECURSOR_PROTOCOL.md). Nothing here is
registered and no earthquake was stacked. The noise is real: NGL five-minute positions from quiet
years. Every precursor is **SYNTHETIC**.

The scripts are one-off and are kept as a record. The repository's lint, type and test gates do not
cover them.

## Which output holds which figure

| On the page | File in `out/` | Where in it |
|---|---|---|
| Earthquake list, sections 2 and 4.6 | `event_counts.csv` | `in_bn2024_window` = 0 for the unseen ones |
| Station counts, share of signal, moment that 1 mm of shared motion looks like, 25 km cut | `geom_extra.json` | one row per `usgs_id` |
| Main power table; raw and far-mean-removed stacks; upper bounds | `recheck.json` | `pooled/<windows>/<arm>/<all or noHyuga>` |
| Does a threshold hold in another year | `recheck.json` | `cross_year` |
| Shares of the weight | `recheck.json` | `shares` |
| Spans needed for a 1 % threshold | `recheck.json` | `spans_needed` |
| Slip away from the hypocentre, factor *F* | `recheck.json` (from `displace.json`) | `displaced`, `displaced_worst_direction` |
| Odds of each outcome | `recheck.json` | `outcomes` |
| Quiet windows per event and year, offset flags | `recheck.json` | `windows`, `windows_total`, `offset_flag_rate` |
| Every listed station (noise model), fraction of complete windows, years to wait | `network_annual.json`, `network_season.json` | `stacks`, `table`, `check`, `waiting_years` |
| First quiet year: lead time, r, partial precursors, shared noise | `power_strict.json` | `runs` |
| First quiet year: 90 % of epochs accepted | `power_gaps.json` | `runs` |
| Stations with a file eight years before the event | `noise_plan.json` | `first_listed_year` |

In the JSON files `annual`, `season` and `season+tod` are the page's whole year, own season, and own
season and time of day.

**Do not quote the 1 % results in `power_strict.json` and `power_gaps.json`.** Their thresholds came
from half a year and really ran at about 2 %. The 1 % figures are in `recheck.json`.

## What can be rerun

**From a clone:** nothing but arithmetic on the outputs. For example, the powers in
`network_*.json` follow from the standard deviations beside them. No script runs without downloads.

**With downloads** (sources, dates, checksums and licences are in [`provenance.json`](provenance.json)):

| Needed | Size | Licence |
|---|---|---|
| NGL five-minute archives for the station-years in `noise_plan.json` and `noise_plan2.json` | 508 MB | CC BY 4.0 |
| NGL holdings table and one file listing per station | 16 MB | CC BY 4.0 |
| ComCat detail record of each earthquake after 2024-01-01 | 3 MB | public domain, except `nc75095651` |
| ComCat list of M ≥ 6.95 from 2018-12 to 2023-01 | under 1 MB | as above |
| The authors' two SCARDEC lists and their station lists (Zenodo 8064086 and 11198744) | 61 MB (`data_byEQ.zip` and `data_byEQ_2021_2022.zip`; only the `station_list.txt` members are used) | CC BY 4.0 |

**Not exactly, even then.** NGL reprocesses its series and ComCat revises its records, so new downloads
will not match the checksums, and the figures will move. The window arrays (about 120 MB) and
`geometry.json` are not committed.

**`nc75095651` (Cape Mendocino, December 2024).** Its network grants no redistribution, so its time,
position and magnitude appear nowhere here, and no output that holds them may be committed. To rerun,
add its row from ComCat to a private copy of `event_counts.csv`; `geometry.py` stops if it is missing.

## Order of the scripts

Each takes its paths as arguments; the docstring gives the command. Run them with this repository's
environment, because three of them import `rupture.geodesy.okada`. `<access_dir>` holds
`event_counts.csv` and `dl/`, with NGL's table in `dl/ngl/`, its listings in `dl/listings/<SITE>.html`,
the Zenodo files in `dl/zen/` and `dl/zen2/`, and the authors' station lists in `dl/stl_bn23/` and
`dl/stl_bn24new/`, one `<event>.txt` each. `dl/data_byEQ.lst` is a listing of `data_byEQ.zip`, member name first.

| Step | Script | Writes |
|---|---|---|
| 1. Displacement per unit moment at every listed station | `geometry.py` | `geometry.json` (keep private) |
| 2. Quiet-year positions, per event and year | `noise_extract.py` | `noise_LABEL.npz` |
| 3. Properties of each network | `geom_extra.py` | `geom_extra.json` |
| 4. First quiet year: 48-hour windows, then power | `windows.py`, `stack.py` | `power_strict.json`, `power_gaps.json` |
| 5. Noise model for every listed station | `network.py` | `network_annual.json`, `network_season.json` |
| 6. Recovery when slip is off the hypocentre | `displace.py` | `displace.json` |
| 7. Both quiet years: one estimate per hourly window, then all rates | `recheck_windows.py`, `recheck_power.py` | `rw_LABEL.npz`, `recheck.json` |

**Station choice.** The two plans are inputs, not outputs. For each event, the near stations are those
with the largest predicted displacement, and the far ones (beyond 200 km) are evenly spaced through the
list sorted by name. `noise_plan2.json` holds the same stations where a second-year file existed. Four
have none: G243 in Japan, and NGSW, NGNE and ANDC near Sand Point.

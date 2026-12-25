"""Read quiet-year NGL five-minute positions for one event's selected stations onto a grid.

Days that fall within [-3 d, +30 d] of a listed M >= 7 earthquake within 1000 km of the station are
SKIPPED WITHOUT BEING DECOMPRESSED, and so is every day after 30 November. Days before a more distant
M >= 7 earthquake are read. The lists are the ComCat list (2023-01-01 to 2026-12-24), the authors'
SCARDEC list (2000 to 2024-01-01) and, for the second quiet year, a ComCat list of M >= 6.95 from
2018-12 to 2023-01: SCARDEC lacks the Fukushima earthquake of 2022-03-16.

Run: python -I noise_extract.py <noise_plan.json> <geometry.json> <label> <kenv_dir> \
        <event_counts.csv> <scardec.txt> <out.npz> [<comcat_2018_2023.csv>]
"""

import csv
import datetime as dt
import gzip
import io
import json
import math
import sys
import zipfile

import numpy as np

PLAN, GEOM, LABEL, KENV, COMCAT, SCARDEC, OUT = sys.argv[1:8]
EXTRA = sys.argv[8] if len(sys.argv) > 8 else None
LAST_DOY = 334
GUARD_KM, BEFORE_D, AFTER_D = 1000.0, 3, 30
STEP = 300
PER_DAY = 288


def km(lat1, lon1, lat2, lon2):
    a, b, c, d = map(math.radians, (lat1, lon1, lat2, lon2))
    h = math.sin((c - a) / 2) ** 2 + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


big = []
for r in csv.DictReader(open(COMCAT)):
    big.append((dt.datetime.strptime(r["origin_utc"], "%Y-%m-%dT%H:%M:%SZ"), float(r["lat"]), float(r["lon"])))
for line in open(SCARDEC).read().splitlines():
    p = line.split()
    if len(p) < 10 or not p[0][0].isdigit():
        continue
    y, mo, d, h, mi, s = (int(float(x)) for x in p[1:7])
    big.append((dt.datetime(y, mo, d, h, mi, min(s, 59)), float(p[7]), float(p[8])))

if EXTRA:  # a ComCat CSV as the event service returns it
    for r in csv.DictReader(open(EXTRA)):
        big.append((dt.datetime.strptime(r["time"][:19], "%Y-%m-%dT%H:%M:%S"), float(r["latitude"]), float(r["longitude"])))

plan = next(p for p in json.load(open(PLAN)) if p["label"] == LABEL)
event = next(e for e in json.load(open(GEOM)) if e["usgs_id"] == plan["usgs_id"])
coords = {s["id"]: s for s in event["stations"]}
year = plan["noise_year"]
ids = plan["near"] + plan["far"]
year0 = dt.datetime(year, 1, 1)
sec0 = int((year0 - dt.datetime(2000, 1, 1, 12)).total_seconds())
n_epoch = LAST_DOY * PER_DAY
east = np.full((len(ids), n_epoch), np.nan)
north = np.full((len(ids), n_epoch), np.nan)
report = []
for k, code in enumerate(ids):
    st = coords[code]
    forbidden = set()
    for t, la, lo in big:
        if km(st["lat"], st["lon"], la, lo) <= GUARD_KM:
            for off in range(-BEFORE_D, AFTER_D + 1):
                day = (t + dt.timedelta(days=off)).date()
                if day.year == year:
                    forbidden.add(day.timetuple().tm_yday)
    read = skipped = offgrid = 0
    with zipfile.ZipFile(f"{KENV}/{code}.{year}.kenv.zip") as z:
        for name in sorted(z.namelist()):
            parts = name.split("/")[-1].split(".")
            if len(parts) != 5 or parts[3] != "kenv" or parts[4] != "gz" or int(parts[1]) != year:
                raise SystemExit(f"unexpected member {name!r}")
            doy = int(parts[2])
            if doy > LAST_DOY or doy in forbidden:
                skipped += 1
                continue
            info = z.getinfo(name)
            if info.file_size > 5_000_000:
                raise SystemExit(f"{name} too large")
            text = gzip.open(io.BytesIO(z.read(name))).read(5_000_001).decode("ascii")
            head, _, body = text.partition("\n")
            cols = head.split()
            i_s, i_e, i_n = cols.index("sec-J2000"), cols.index("___e-ref(m)"), cols.index("___n-ref(m)")
            if cols[0] != "site" or not body.startswith(code + " "):
                raise SystemExit(f"{name}: unexpected header or station")
            # drop the station column, then the rest is numeric
            numeric = ("\n" + body).replace("\n" + code + " ", "\n")
            v = np.fromstring(numeric, sep=" ")
            if v.size % (len(cols) - 1):
                raise SystemExit(f"{name}: {v.size} numbers do not fill {len(cols) - 1} columns")
            v = v.reshape(-1, len(cols) - 1)
            off = v[:, i_s - 1].astype(np.int64) - sec0
            on = off % STEP == 0
            offgrid += int((~on).sum())
            j = off[on] // STEP
            keep = (j >= 0) & (j < n_epoch)
            east[k, j[keep]] = v[on, i_e - 1][keep]
            north[k, j[keep]] = v[on, i_n - 1][keep]
            read += 1
    present = float(np.mean(np.isfinite(east[k])))
    report.append((code, read, skipped, sorted(forbidden)[:4], len(forbidden), offgrid, round(present, 4)))
    print(code, "days read", read, "skipped", skipped, "forbidden days", len(forbidden), "off-grid", offgrid, "epochs present", round(present, 4))

np.savez_compressed(
    OUT,
    ids=np.array(ids),
    is_far=np.array([c in plan["far"] for c in ids]),
    east=east.astype(np.float32),
    north=north.astype(np.float32),
    g_e=np.array([coords[c]["g_e"] for c in ids]),
    g_n=np.array([coords[c]["g_n"] for c in ids]),
    epi_km=np.array([coords[c]["epi_km"] for c in ids]),
    year=year,
    sec0=sec0,
)

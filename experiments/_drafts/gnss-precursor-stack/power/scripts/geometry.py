"""Geometry of the unseen event set. No GNSS time series is read here.

Inputs, all downloaded and none executed (see the README for the layout of <access_dir>): the ComCat
event list, the NGL holdings table and per-station file listings, and the ComCat detail records that
hold the nodal planes. Output: one JSON with, per event, the upper-bound station list and the
displacement per N m of a 1 km x 1 km patch at the hypocentre (rupture's Okada half-space code), east
and north.

The committed event list has no row for nc75095651, because that network grants no redistribution.
Add its row from ComCat to a private copy of the list first; the output then holds that record too and
must not be committed.

Run: python -I geometry.py <access_dir> <comcat_detail_dir> <out.json>
"""

import csv
import datetime as dt
import json
import math
import os
import re
import sys

import numpy as np

from rupture.geodesy.okada import RectangularFault, local_east_north_km

ACCESS, DETAIL, OUT = sys.argv[1:4]

R_EARTH = 6371.0
RADIUS_KM = 500.0


def holdings(path):
    out = []
    for line in open(path, errors="replace").read().splitlines()[1:]:
        p = line.split()
        if len(p) < 11:
            continue
        lon = ((float(p[2]) + 180) % 360) - 180
        out.append((p[0], float(p[1]), lon, dt.date.fromisoformat(p[7]), dt.date.fromisoformat(p[8])))
    return out


def xyz(lat, lon, depth_km):
    r = R_EARTH - depth_km
    la, lo = math.radians(lat), math.radians(lon)
    return r * math.cos(la) * math.cos(lo), r * math.cos(la) * math.sin(lo), r * math.sin(la)


def nodal_plane(detail):
    """Preferred moment tensor's first nodal plane; None when the record has none."""
    prods = detail["properties"].get("products", {})
    for key in ("moment-tensor", "focal-mechanism"):
        for prod in prods.get(key, []):
            p = prod["properties"]
            try:
                return (
                    float(p["nodal-plane-1-strike"]),
                    float(p["nodal-plane-1-dip"]),
                    float(p["nodal-plane-1-rake"]),
                    prod.get("source"),
                    p.get("derived-magnitude-type") or p.get("beachball-type"),
                    key,
                )
            except (KeyError, ValueError):
                continue
    return None


final = holdings(os.path.join(ACCESS, "dl/ngl/geodesy.unr.edu_NGLStationPages_DataHoldings.txt"))
years_have = {}
for s in final:
    p = os.path.join(ACCESS, "dl/listings", s[0] + ".html")
    if os.path.exists(p):
        t = open(p, errors="replace").read()
        years_have[s[0]] = {int(y) for y in re.findall(r'href="%s\.(\d{4})\.kenv\.zip"' % re.escape(s[0]), t)}

listed = list(csv.DictReader(open(os.path.join(ACCESS, "event_counts.csv"))))
if "nc75095651" not in {r["usgs_id"] for r in listed}:
    raise SystemExit("event_counts.csv has no row for nc75095651: add it from ComCat to a private copy (see the README)")
events = []
for r in listed:
    if int(r["in_bn2024_window"]):
        continue
    t = dt.datetime.strptime(r["origin_utc"], "%Y-%m-%dT%H:%M:%SZ")
    lat, lon, dep = float(r["lat"]), float(r["lon"]), float(r["depth_km"])
    detail = json.load(open(os.path.join(DETAIL, r["usgs_id"] + ".json")))
    plane = nodal_plane(detail)
    first, day = (t - dt.timedelta(hours=48)).date(), t.date()
    need = {first.year, day.year}
    ex, ey, ez = xyz(lat, lon, dep)
    sta = []
    for code, sla, slo, beg, end in final:
        if not (beg <= first and end >= day):
            continue
        if not need <= years_have.get(code, set()):
            continue
        sx, sy, sz = xyz(sla, slo, 0.0)
        d3 = math.sqrt((sx - ex) ** 2 + (sy - ey) ** 2 + (sz - ez) ** 2)
        if d3 <= RADIUS_KM:
            sta.append((code, sla, slo, d3))
    row = {
        "usgs_id": r["usgs_id"],
        "origin_utc": r["origin_utc"],
        "mag": float(r["mag"]),
        "magtype": r["magtype"],
        "lat": lat,
        "lon": lon,
        "depth_km": dep,
        "place": r["place"],
        "plane": plane,
        "stations": [],
    }
    if plane and sta and dep < 60.0:
        strike, dip, rake = plane[:3]
        fault = RectangularFault(
            east_km=0.0,
            north_km=0.0,
            centre_depth_km=max(dep, 1.0),
            strike_deg=strike,
            dip_deg=min(max(dip, 0.5), 90.0),
            rake_deg=rake,
            length_km=1.0,
            width_km=1.0,
        )
        la = np.array([s[1] for s in sta])
        lo = np.array([s[2] for s in sta])
        e, n = local_east_north_km(la, lo, origin=(lat, lon))
        g = fault.unit_displacement(e, n)
        for (code, sla, slo, d3), ei, ni, gi in zip(sta, e, n, g, strict=True):
            row["stations"].append(
                {
                    "id": code,
                    "lat": sla,
                    "lon": slo,
                    "hyp_km": round(d3, 2),
                    "epi_km": round(float(math.hypot(ei, ni)), 2),
                    "g_e": float(gi[0]),
                    "g_n": float(gi[1]),
                }
            )
    else:
        row["skipped"] = "no plane" if not plane else ("depth >= 60 km" if dep >= 60 else "no stations")
        row["n_upper_bound"] = len(sta)
    events.append(row)

json.dump(events, open(OUT, "w"), indent=0)

tot = {}
for ev in events:
    if ev["stations"]:
        tot[ev["usgs_id"]] = sum(s["g_e"] ** 2 + s["g_n"] ** 2 for s in ev["stations"])
T = sum(tot.values())
print("events with a plane, depth < 60 km and stations:", len(tot))
print("equal-noise information share (sum |g|^2), unseen set, UPPER-BOUND station lists")
for k, v in sorted(tot.items(), key=lambda kv: -kv[1]):
    ev = next(e for e in events if e["usgs_id"] == k)
    g2 = sorted((s["g_e"] ** 2 + s["g_n"] ** 2 for s in ev["stations"]), reverse=True)
    c = np.cumsum(g2) / sum(g2)
    n_eff = sum(g2) ** 2 / sum(x * x for x in g2)
    print(
        f"{k:10s} {ev['place'][:28]:28s} n={len(g2):4d} share={v / T:6.3f} "
        f"top1={c[0]:.2f} top5={c[min(4, len(c) - 1)]:.2f} top10={c[min(9, len(c) - 1)]:.2f} "
        f"top20={c[min(19, len(c) - 1)]:.2f} n_eff_sta={n_eff:.1f} plane={ev['plane'][:3]} "
        f"nearest_hyp={min(s['hyp_km'] for s in ev['stations']):.0f}km"
    )
print("effective events:", round(T**2 / sum(v * v for v in tot.values()), 2))
for ev in events:
    if "skipped" in ev:
        print("skipped", ev["usgs_id"], ev["place"][:30], ev["skipped"], ev.get("n_upper_bound"))

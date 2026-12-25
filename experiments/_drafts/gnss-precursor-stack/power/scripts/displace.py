"""How much of the moment the joint and raw fits recover when slip is not at the hypocentre.

Geometry only, rupture's Okada code, same mechanism and depth. Every listed station at least 25 km from
the hypocentre (the protocol's near-station cut) counts, at equal noise.
Also a Green's function averaged over a disc of radius 20 km round the hypocentre, as the remedy.
Run: python -I displace.py <geometry.json> <noise_plan.json> <out.json>
"""
import json
import math
import sys

import numpy as np

from rupture.geodesy.okada import RectangularFault, local_east_north_km

GEOM, PLAN, OUT = sys.argv[1:4]
# Catia La Mar is left out of every five-event figure: one station holds 99 % of its weight
PICK = {p["usgs_id"]: p["label"] for p in json.load(open(PLAN)) if p["label"] != "catialamar2026"}
AZ = np.arange(0, 360, 15)
res = {}
for ev in json.load(open(GEOM)):
    lab = PICK.get(ev["usgs_id"])
    if not lab:
        continue
    la, lo = np.array([s["lat"] for s in ev["stations"]]), np.array([s["lon"] for s in ev["stations"]])
    e, n = local_east_north_km(la, lo, origin=(ev["lat"], ev["lon"]))
    st, di, ra = ev["plane"][:3]

    def g_at(dx, dy):
        q = RectangularFault(east_km=float(dx), north_km=float(dy), centre_depth_km=max(ev["depth_km"], 1.0), strike_deg=st, dip_deg=min(max(di, 0.5), 90.0), rake_deg=ra, length_km=1.0, width_km=1.0)
        return np.asarray(q.unit_displacement(e, n))[:, :2]

    kept = np.array([s["hyp_km"] for s in ev["stations"]]) >= 25
    g0 = g_at(0, 0)[kept]
    pts = [(0, 0)] + [(r * math.sin(a), r * math.cos(a)) for r, k in ((7, 6), (14, 12), (20, 16)) for a in np.arange(k) * 2 * math.pi / k]
    gd = np.mean([g_at(*p)[kept] for p in pts], axis=0)

    def rec(g, u, joint):
        gc = g - g.mean(0) if joint else g
        return float((gc * u).sum() / (gc * g).sum())

    out = {}
    for km in (0, 10, 20, 30, 40):
        U = [g_at(km * math.sin(math.radians(a)), km * math.cos(math.radians(a)))[kept] for a in AZ]
        out[km] = {k: [rec(g, u, j) for u in U] for k, g, j in (("joint_point", g0, True), ("raw_point", g0, False), ("joint_disc20", gd, True))}
    res[lab] = out
    print(lab, "stations", int(kept.sum()), {km: {k: (round(min(v), 2), round(float(np.mean(v)), 2), round(max(v), 2)) for k, v in d.items()} for km, d in out.items()})
json.dump(res, open(OUT, "w"))

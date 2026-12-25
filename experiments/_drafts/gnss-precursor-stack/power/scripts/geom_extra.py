"""Geometry-only properties of the far-field common-mode filter for the unseen events.

For each event, with every upper-bound station at equal noise: the number of stations beyond
200 km of the epicentre, the preservation ratio rho = 1 - sum_j g_j . gbar_far / sum_j |g_j|^2
(the critics' definition: the share of a common-moment signal that survives subtracting the mean
of the far stations), and the common-mode leak L = |sum_j g_j| / sum_j |g_j|^2, which is the
moment (N m) that one metre of perfectly common displacement along the mean Green's-function
direction adds to the unfiltered stack. Also what the protocol's 25 km near-station cut removes. No
time series is read.

Run: python -I geom_extra.py <geometry.json> <noise_plan.json> <out.json>
"""

import json
import math
import sys

import numpy as np

GEOM, PLAN, OUT = sys.argv[1:4]
events = json.load(open(GEOM))
plan = {p["usgs_id"]: p for p in json.load(open(PLAN))}
rows = []
tot_all = sum(sum(s["g_e"] ** 2 + s["g_n"] ** 2 for s in e["stations"]) for e in events)
for e in events:
    st = e["stations"]
    if not st:
        continue
    g = np.array([[s["g_e"], s["g_n"]] for s in st])
    epi = np.array([s["epi_km"] for s in st])
    far = epi > 200.0
    near25 = np.array([s["hyp_km"] for s in st]) < 25.0
    sg = float(np.sum(g**2))
    row = {
        "usgs_id": e["usgs_id"],
        "n": len(st),
        "n_far_200km": int(far.sum()),
        "n_within_200km": int((~far).sum()),
        "n_within_25km_of_hypocentre": int(near25.sum()),
        "share_of_event_g2_within_25km_of_hypocentre": float(np.sum(g[near25] ** 2) / sg),
        "share_of_sum_g2": sg / tot_all,
        "leak_n_m_per_mm": float(np.linalg.norm(g.sum(axis=0)) / sg) * 1e-3,
        "coherence": float(np.linalg.norm(g.sum(axis=0)) / np.sum(np.linalg.norm(g, axis=1))),
        "mm_at_nearest_for_3.9e18": float(np.max(np.linalg.norm(g, axis=1)) * 3.9e18 * 1e3),
    }
    for need in (3, 10):
        key = f"rho_far_mean_min{need}"
        row[key] = float(1.0 - np.sum(g @ g[far].mean(axis=0)) / sg) if far.sum() >= need else None
    p = plan.get(e["usgs_id"])
    if p:
        ids = [s["id"] for s in st]
        sub = np.array([i in set(p["near"]) | set(p["far"]) for i in ids])
        gs = g[sub]
        row["subsample_leak_n_m_per_mm"] = float(np.linalg.norm(gs.sum(axis=0)) / np.sum(gs**2)) * 1e-3
        row["subsample_share_of_event_g2"] = float(np.sum(gs**2) / sg)
    rows.append(row)
rows.sort(key=lambda r: -r["share_of_sum_g2"])
json.dump(rows, open(OUT, "w"), indent=1)
cm10 = [r for r in rows if r["n_far_200km"] >= 10 and r["n_within_200km"] >= 1]
cm3 = [r for r in rows if r["n_far_200km"] >= 3 and r["n_within_200km"] >= 1]
print("events:", len(rows), "| >=10 far and >=1 near:", len(cm10), "share", round(sum(r["share_of_sum_g2"] for r in cm10), 3), "| >=3 far and >=1 near:", len(cm3), "share", round(sum(r["share_of_sum_g2"] for r in cm3), 3))
for r in rows[:14]:
    print(
        f"{r['usgs_id']:10s} n={r['n']:4d} far={r['n_far_200km']:4d} share={r['share_of_sum_g2']:.3f} "
        f"rho3={r['rho_far_mean_min3']} rho10={r['rho_far_mean_min10']} leak={r['leak_n_m_per_mm']:.2e} N m/mm coh={r['coherence']:.2f} "
        f"nearest_mm@3.9e18={r['mm_at_nearest_for_3.9e18']:.1f} sub_leak={r.get('subsample_leak_n_m_per_mm')} sub_share={r.get('subsample_share_of_event_g2')}"
    )
w = [r["share_of_sum_g2"] for r in rows]
print("effective events (sum|g|^2):", round(sum(w) ** 2 / sum(x * x for x in w), 2), " log10 total sum|g|^2:", round(math.log10(tot_all), 3))

"""Size, power, weights, coverage and outcome odds on two quiet years. SYNTHETIC signal, real noise.

Nothing here reads a time series: inputs are the per-window noise estimates of recheck_windows.py and
the geometry-only recovery factors of displace.py. The geometry file gives only each event's day of the
year and time of day.

Run: python -I recheck_power.py <dir> <noise_plan.json> <geometry.json> <displace.json> <out.json>
"""
import datetime as dt
import json
import math
import sys

import numpy as np

D, PLAN, GEOM, DISP, OUT = sys.argv[1:6]
LAB = ["hyuganada2024", "hualien2024", "mendocino2024", "aomori2025", "sandpoint2025"]
ID = {p["label"]: p["usgs_id"] for p in json.load(open(PLAN))}
ORIGIN = {e["usgs_id"]: dt.datetime.strptime(e["origin_utc"], "%Y-%m-%dT%H:%M:%SZ") for e in json.load(open(GEOM))}
# label, day of the year, UTC hour of the origin
EV = [(lab, t.timetuple().tm_yday, t.hour + t.minute / 60 + t.second / 3600) for lab in LAB for t in [ORIGIN[ID[lab]]]]
M, HALF, FLOOR = 3.9e18, 1.95e18, 10 ** (1.5 * 5.6 + 9.1)
B = 40000
rng = np.random.default_rng(20261224)
COL = {k: i for i, k in enumerate("origin raw raw_den cm cm_den joint off off_s n n_near jfrozen".split())}
mw = lambda m: round((math.log10(m) - 9.1) / 1.5, 2) if m > 0 else None  # noqa: E731
rob = lambda v: 1.4826 * np.median(np.abs(v - np.median(v)))  # noqa: E731
Z = {lab: np.load(f"{D}/rw_{lab}.npz") for lab in LAB}
res = {"label": "SYNTHETIC signal in real quiet-year noise; no earthquake stacked; not geodesist-reviewed"}


def pool(lab, doy, tod, years, kind, drop_offsets=True):
    parts = []
    for y in years:
        r = Z[lab][f"y{y}"]
        o = r[:, 0]
        d = np.abs(o / 288 - doy)
        s = np.minimum(d, 365 - d) <= 45
        h = np.abs((o / 12) % 24 - tod % 24)
        k = np.minimum(h, 24 - h) <= 1
        ok = {"annual": s | True, "season": s, "tod": k, "season+tod": s & k}[kind]
        if drop_offsets:
            ok = ok & (r[:, COL["off"]] <= 10)
        q = r[ok].copy()
        parts.append(np.c_[q, q[:, 0] // 576 + 1000 * y])
    return np.concatenate(parts)


def pools(years, kind, **k):
    return [pool(*e, years, kind, **k) for e in EV]


def spans(p):
    return [len(np.unique(x[:, -1])) for x in p]


def jweights(p, arm="joint", sel=None):
    w = np.array([1 / rob(x[:, COL[arm]]) ** 2 if (sel is None or i in sel) else 0.0 for i, x in enumerate(p)])
    return w / w.sum()


def draw(p, w, arm="joint", n=B, pick=None):
    if arm in ("joint", "jfrozen"):
        return sum(wi * x[rng.integers(len(x), size=n) if pick is None else pick[i], COL[arm]] for i, (x, wi) in enumerate(zip(p, w)) if wi > 0)
    num = den = 0
    for i, x in enumerate(p):
        k = rng.integers(len(x), size=n) if pick is None else pick[i]
        d = x[k, COL[arm + "_den"]]
        num, den = num + d * x[k, COL[arm]], den + d
    return num / den


def boot(p):
    out = []
    for x in p:
        u = np.unique(x[:, -1])
        out.append(np.concatenate([x[x[:, -1] == b] for b in rng.choice(u, len(u))]))
    return out


# year-1 and year-2 windows: how many, how many the offset rule flags, stations in the median window
res["windows"] = {
    lab: {
        y: {"n": len(r), "flagged": int((r[:, COL["off"]] > 10).sum()), "flagged_with_signal": int((r[:, COL["off_s"]] > 10).sum()), "median_stations": float(np.median(r[:, COL["n"]]))}
        for y in ("y1", "y2")
        for r in [Z[lab][y]]
    }
    for lab in LAB
}
res["windows_total"] = sum(v["n"] for w in res["windows"].values() for v in w.values())

print("offset rule: windows kept without / with a SYNTHETIC full-size signal")
for e in EV:
    a = np.concatenate([Z[e[0]][y] for y in ("y1", "y2")])
    print("  ", e[0], len(a), "flagged", round(float(np.mean(a[:, COL["off"]] > 10)), 3), "flagged with signal", round(float(np.mean(a[:, COL["off_s"]] > 10)), 3))
    res.setdefault("offset_flag_rate", {})[e[0]] = [float(np.mean(a[:, COL["off"]] > 10)), float(np.mean(a[:, COL["off_s"]] > 10))]

print("\nA. threshold and weights from one year, realised rate in the other")
res["cross_year"] = {}
for kind in ("annual", "season", "season+tod"):
    for arm in ("joint", "jfrozen", "raw", "cm"):
        for c, t in ((1, 2), (2, 1)):
            P, Q = pools([c], kind), pools([t], kind)
            if min(map(len, P)) < 10 or min(map(len, Q)) < 10:
                print(kind, arm, c, "->", t, "too few", list(map(len, P)), list(map(len, Q)))
                continue
            w = jweights(P)
            a, b = draw(P, w, arm), draw(Q, w, arm)
            r = {f"fpr{al}": float(np.mean(b >= np.quantile(a, 1 - al))) for al in (0.05, 0.01)}
            r |= {f"power{al}": float(np.mean(b + M >= np.quantile(a, 1 - al))) for al in (0.05, 0.01)}
            r["spans_cal"], r["spans_test"], r["weights"] = spans(P), spans(Q), [round(float(x), 3) for x in w]
            res["cross_year"][f"{kind}/{arm}/{c}->{t}"] = r
            print(f"{kind:11s}{arm:8s}{c}->{t} FPR .05 {r['fpr0.05']:.3f} .01 {r['fpr0.01']:.3f} pw .05 {r['power0.05']:.2f} .01 {r['power0.01']:.2f} spans {r['spans_cal']} w {np.round(w, 2)}")

print("\nB. two years pooled: exact in-sample size, span-bootstrap ranges, conservative threshold")
res["pooled"] = {}
for kind in ("annual", "season", "season+tod"):
    for arm in ("joint", "raw", "cm", "jfrozen"):
        for tag, sel in (("all", None), ("noHyuga", (1, 2, 3, 4))):
            if sel and arm in ("raw", "cm"):
                continue
            P = pools([1, 2], kind)
            w = jweights(P, arm if arm == "jfrozen" else "joint", sel)
            x = draw(P, w, arm)
            r = {"weights": w.tolist(), "spans": spans(P), "sd": float(x.std())}
            bq = {0.05: [], 0.01: []}
            sz = {0.05: [], 0.01: []}
            pw_c = {}
            for _ in range(200):
                y = draw(boot(P), w, arm, 15000)
                for al in bq:
                    q = np.quantile(y, 1 - al)
                    bq[al].append(q)
                    sz[al].append(float(np.mean(x >= q)))
            for al in (0.05, 0.01):
                th = np.quantile(x, 1 - al)
                hi = np.quantile(bq[al], 0.975)
                r[str(al)] = {
                    "mdm80_mw": mw(th - np.quantile(x, 0.2)),
                    "power_full": float(np.mean(x + M >= th)),
                    "power_half": float(np.mean(x + HALF >= th)),
                    "power_floor": float(np.mean(x + FLOOR >= th)),
                    "true_size_95": [float(v) for v in np.quantile(sz[al], (0.025, 0.975))],
                    "conservative_power_full": float(np.mean(x + M >= hi)),
                    "conservative_size": float(np.mean(x >= hi)),
                    "conservative_mdm80_mw": mw(hi - np.quantile(x, 0.2)),
                    "upper_if_none_median_mw": mw(float(np.median(x) - np.quantile(x, al))),
                    "p_exclude_full_if_none": float(np.mean(x - np.quantile(x, al) < M)),
                }
            res["pooled"][f"{kind}/{arm}/{tag}"] = r
            a, b = r["0.05"], r["0.01"]
            print(f"{kind:11s}{arm:8s}{tag:8s} w {np.round(w, 2)} spans {r['spans']} | 5%: Mw {a['mdm80_mw']} pw {a['power_full']:.2f} half {a['power_half']:.2f} 5.6 {a['power_floor']:.2f} size {np.round(a['true_size_95'], 3)} cons pw {a['conservative_power_full']:.2f} UB0 {a['upper_if_none_median_mw']} excl0 {a['p_exclude_full_if_none']:.2f} | 1%: Mw {b['mdm80_mw']} pw {b['power_full']:.2f} half {b['power_half']:.2f} size {np.round(b['true_size_95'], 3)} cons pw {b['conservative_power_full']:.2f} (size {b['conservative_size']:.3f}, Mw {b['conservative_mdm80_mw']}) excl0 {b['p_exclude_full_if_none']:.2f}")

print("\nC. shares of the weight, span bootstrap")
res["shares"] = {}
for years in ([1], [2], [1, 2]):
    for kind in ("annual", "season", "season+tod"):
        P = pools(years, kind)
        w = jweights(P)
        bw = np.array([jweights(boot(P)) for _ in range(500)])
        r = {"weights": w.tolist(), "hyuga95": np.quantile(bw[:, 0], (0.025, 0.975)).tolist(), "p_none_above_third": float(np.mean(bw.max(1) < 1 / 3)), "p_hyuga_heaviest": float(np.mean(bw.argmax(1) == 0))}
        res["shares"][f"{years}/{kind}"] = r
        print(years, kind, "w", np.round(w, 2), "Hyuga 95%", np.round(r["hyuga95"], 2), "P(no event>1/3)", round(r["p_none_above_third"], 2), "P(Hyuga heaviest)", round(r["p_hyuga_heaviest"], 2))

print("\nD. how many independent spans per event a 1 % threshold needs (heavy-tailed draws, five events)")
res["spans_needed"] = {}
w5 = np.array([0.35, 0.05, 0.3, 0.1, 0.2])
big = rng.standard_t(5, size=(400000, 5)) @ w5
srt = np.sort(big)
for K in (25, 50, 100, 200, 400):
    s = {0.05: [], 0.01: []}
    for _ in range(300):
        pts = rng.standard_t(5, size=(K, 5))
        y = pts[rng.integers(K, size=(20000, 5)), np.arange(5)] @ w5
        for al in s:
            s[al].append(1 - np.searchsorted(srt, np.quantile(y, 1 - al)) / len(srt))
    res["spans_needed"][K] = {str(al): np.quantile(v, (0.025, 0.5, 0.975)).tolist() for al, v in s.items()}
    print("  spans", K, {al: np.round(np.quantile(v, (0.025, 0.5, 0.975)), 4).tolist() for al, v in s.items()})

print("\nE. false exclusion of a true 3.9e18 N m when slip is displaced (season noise, two years)")
rec = json.load(open(DISP))
res["displaced"] = {}
P = pools([1, 2], "season")
w = jweights(P)
x = draw(P, w)
for g in ("joint_point", "joint_disc20"):
    for km in ("0", "10", "20", "30", "40"):
        k = sum(wi * np.array(rec[lab][km][g])[rng.integers(24, size=B)] for wi, lab in zip(w, LAB))
        r = {"mean_recovery": float(k.mean()), "p05_recovery": float(np.quantile(k, 0.05))}
        for al in (0.05, 0.01):
            q = np.quantile(x, al)
            r[f"false_exclusion_{al}"] = float(np.mean(x + k * M - q < M))
            # smallest factor F such that excluding only when F * bound < M keeps the rate at al
            lo, hi = 1.0, 6.0
            for _ in range(40):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if np.mean(mid * (x + k * M - q) < M) > al else (lo, mid)
            r[f"factor_{al}"] = hi
            r[f"p_exclude_if_none_with_factor_{al}"] = float(np.mean(hi * (x - q) < M))
        res["displaced"][f"{g}/{km}"] = r
        print(f"  {g:13s}{km:>3s} km recovery mean {r['mean_recovery']:.2f} p05 {r['p05_recovery']:.2f} | false exclusion 95%: {r['false_exclusion_0.05']:.3f} 99%: {r['false_exclusion_0.01']:.3f} | factor {r['factor_0.05']:.2f} / {r['factor_0.01']:.2f} | exclude|none {r['p_exclude_if_none_with_factor_0.05']:.2f} / {r['p_exclude_if_none_with_factor_0.01']:.2f}")

print("\nF. odds of every outcome row (before the second solution), same windows for all arms")
res["outcomes"] = {}
FAC = {al: res["displaced"]["joint_point/20"][f"factor_{al}"] for al in (0.05, 0.01)}
for kind in ("annual", "season", "season+tod"):
    P = pools([1, 2], kind)
    w = jweights(P)
    top = int(np.argmax(w))
    w_no = jweights(P, "joint", [i for i in range(5) if i != top])
    pk = [rng.integers(len(q), size=B) for q in P]
    X = {a: draw(P, w, a, pick=pk) for a in ("joint", "raw", "cm")}
    X["no"] = draw(P, w_no, pick=pk)
    Q = {a: np.quantile(v, (0.01, 0.05, 0.95, 0.99)) for a, v in X.items()}
    for sig, m in (("none", 0.0), ("half", HALF), ("full", M)):
        ge = {a: {0.05: X[a] + m >= Q[a][2], 0.01: X[a] + m >= Q[a][3]} for a in X}
        ub = {("joint", 0.01): X["joint"] + m - Q["joint"][0], ("no", 0.05): X["no"] + m - Q["no"][1]}
        dis = (ge["joint"][0.01] & ~(ge["raw"][0.05] & ge["cm"][0.05])) | (~ge["joint"][0.05] & (ge["raw"][0.01] | ge["cm"][0.01]))
        sig_ok = ge["joint"][0.01] & ~dis
        exc = (FAC[0.01] * ub["joint", 0.01] < M) & ~dis & ~sig_ok
        exc_h = (ub["joint", 0.01] < M) & ~dis & ~sig_ok
        rob_s, rob_e, rob_h = ge["no"][0.05], FAC[0.05] * ub["no", 0.05] < M, ub["no", 0.05] < M
        r = {
            "arms_disagree": float(dis.mean()),
            "apparent_signal": float((sig_ok & rob_s).mean()),
            "apparent_exclusion": float((exc & rob_e).mean()),
            "one_event_signal": float((sig_ok & ~rob_s).mean()),
            "one_event_exclusion": float((exc & ~rob_e).mean()),
        }
        r["inconclusive"] = 1 - sum(r.values())
        r["exclusion_at_hypocentre_only_all_and_without_top"] = float((exc_h & rob_h).mean())
        r["exclusion_at_hypocentre_only_all"] = float(exc_h.mean())
        res["outcomes"][f"{kind}/{sig}"] = r
        print(f"  {kind:11s}{sig:5s} heaviest {LAB[top][:6]}", {k: round(v, 3) for k, v in r.items()})

print("\nG. the same as E when every event's slip lies in its own worst direction")
res["displaced_worst_direction"] = {}
rng_w = np.random.default_rng(5)
P = pools([1, 2], "season")
w = jweights(P)
x = sum(wi * q[rng_w.integers(len(q), size=B), COL["joint"]] for wi, q in zip(w, P))
for g in ("joint_point", "joint_disc20"):
    for km in ("10", "20", "30"):
        k = sum(wi * min(rec[lab][km][g]) for wi, lab in zip(w, LAB))
        r = {"recovery": float(k)} | {f"false_exclusion_{al}": float(np.mean(x + k * M - np.quantile(x, al) < M)) for al in (0.05, 0.01)}
        res["displaced_worst_direction"][f"{g}/{km}"] = r
        print(f"  {g:13s}{km:>3s} km", {a: round(b, 3) for a, b in r.items()})
json.dump(res, open(OUT, "w"), indent=1)

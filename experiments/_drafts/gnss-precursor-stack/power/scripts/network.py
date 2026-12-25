"""Power for the FULL station networks, from a covariance model fitted to quiet-year noise.

The windows/stack scripts use a few tens of stations. This script asks what every station the
holdings list would add, given that nearby stations share noise. Per station the noise statistic is
the T1 one: mean of the last 22 usable samples before a shifted origin minus the median of the
first 24 h of the 48 h window, metres. Its covariance between stations is fitted per region as
C(d) = c0 + c1 exp(-d / L) + nugget (d = 0), east and north alike and independent, and applied to
the geometry. Gaussian and stationary by assumption. No earthquake window is read: the inputs are
the quiet-year noise files, station coordinates, event parameters.

Two noise seasons are fitted: "annual" uses every shifted origin of the quiet year, "season" only
those within 45 days of the event's own day of the year (Japan and Taiwan are noisier in summer).

Every power, detectable moment and bound is given at both levels, 5 % and 1 %. The published events are
named by the authors' folder names, which come from the SCARDEC catalogue; the unseen ones by ComCat id.

Run: python -I network.py <noise_dir> <geometry.json> <access_dir> <out.json> <annual|season>
<noise_dir> holds noise_plan.json, noise_LABEL.npz and the two outputs of stack.py, power_strict.json
and power_gaps.json, which are only used to check the model against what was measured.
"""

import datetime as dt
import json
import math
import os
import sys
import warnings

import numpy as np

from rupture.geodesy.okada import RectangularFault, local_east_north_km

NOISE, GEOM, ACC, OUT, SEASON = sys.argv[1:6]

warnings.simplefilter("ignore", RuntimeWarning)
MIN_PAIR = 40
rng = np.random.default_rng(20261224)
N, STRIDE, WD = 576, 36, 22
TAU = 1.27
t_h = np.array([-48 * (N - 1 - i) / N - 2.5 / 60 for i in range(N)])
f = np.exp(t_h / TAU)
C3 = float(f[-WD - 1 : -1].mean() - np.median(f[:288]))
Z_ALPHA = {0.05: 1.6448536, 0.01: 2.3263479}  # one-sided
Z_POWER = 0.8416212  # 80 % power
LABELS = ["hyuganada2024", "hualien2024", "mendocino2024", "aomori2025", "sandpoint2025"]
geom = json.load(open(GEOM))
plan = {p["label"]: p for p in json.load(open(os.path.join(NOISE, "noise_plan.json")))}


def mw(m):
    return round(2 / 3 * (math.log10(m) - 9.1), 2)


def dist(la, lo):
    a, b = np.radians(la), np.radians(lo)
    h = np.sin((a[:, None] - a) / 2) ** 2 + np.cos(a)[:, None] * np.cos(a) * np.sin((b[:, None] - b) / 2) ** 2
    return 2 * 6371.0 * np.arcsin(np.sqrt(np.clip(h, 0, 1)))


def station_stat(x):
    """(origins,) T1 noise statistic of one component; NaN where under 90 % of either span is there."""
    out = []
    for o in range(N, len(x) + 1, STRIDE):
        w = x[o - N : o]
        a, b = w[-WD - 1 : -1], w[:288]
        ok = np.isfinite(a).mean() >= 0.9 and np.isfinite(b).mean() >= 0.9
        out.append(np.nanmean(a) - np.nanmedian(b) if ok else np.nan)
    return np.array(out)


def ev_t(e):
    return dt.datetime.strptime(e["origin_utc"], "%Y-%m-%dT%H:%M:%SZ")


fits, table, complete = {}, {}, {}
for lab in LABELS:
    z = np.load(f"{NOISE}/noise_{lab}.npz")
    ev = next(e for e in geom if e["usgs_id"] == plan[lab]["usgs_id"])
    co = {s["id"]: s for s in ev["stations"]}
    ids = z["ids"].tolist()
    D = dist(np.array([co[i]["lat"] for i in ids]), np.array([co[i]["lon"] for i in ids]))
    S = [np.array([station_stat(q) for q in z[c].astype(float)]) for c in ("east", "north")]
    origins = np.arange(N, z["east"].shape[1] + 1, STRIDE)
    fin = np.isfinite(z["east"]) & np.isfinite(z["north"])
    gaps = np.cumsum(np.c_[np.zeros(len(ids)), ~fin], axis=1)
    complete[lab] = float(np.mean(gaps[:, origins] - gaps[:, origins - N] == 0))
    if SEASON == "season":
        doy = ev_t(ev).timetuple().tm_yday
        off = np.abs(origins / 288 - doy)
        S = [np.where(np.minimum(off, 365 - off) <= 45, s, np.nan) for s in S]
    k = len(ids)
    V = np.zeros((k, k))
    for s in S:
        for i in range(k):
            for j in range(k):
                ok = np.isfinite(s[i]) & np.isfinite(s[j])
                if ok.sum() < MIN_PAIR:
                    V[i, j] = np.nan
                    continue
                a, b = s[i][ok], s[j][ok]
                V[i, j] += np.mean((a - a.mean()) * (b - b.mean())) / 2
    ok = np.isfinite(S[0]) & np.isfinite(S[1])
    cross = np.nanmean([np.corrcoef(S[0][i][ok[i]], S[1][i][ok[i]])[0, 1] if ok[i].sum() >= MIN_PAIR else np.nan for i in range(k)])
    iu = np.triu_indices(k, 1)
    d, v = D[iu], V[iu]
    d, v = d[np.isfinite(v)], v[np.isfinite(v)]
    best = None
    for L in (15, 30, 60, 100, 150, 250, 400):
        A = np.c_[np.ones_like(d), np.exp(-d / L)]
        for cols in ((0, 1), (0,), (1,)):
            p = np.zeros(2)
            p[list(cols)] = np.linalg.lstsq(A[:, cols], v, rcond=None)[0]
            if (p < 0).any():
                continue
            e = float(np.sum((A @ p - v) ** 2))
            if best is None or e < best[0]:
                best = (e, L, float(p[0]), float(p[1]))
    diag = float(np.nanmedian(np.diag(V)))
    nug = max(diag - best[2] - best[3], 0.05 * diag)
    fits[lab] = {"L_km": best[1], "c0": best[2], "c1": best[3], "nugget": nug}
    R = V / np.sqrt(np.outer(np.diag(V), np.diag(V)))
    r = R[iu]
    r = r[np.isfinite(r)]
    table[lab] = {
        "stations": k,
        "pairs_used": int(len(d)),
        "complete_48h_window_fraction": complete[lab],
        "sd_mm_median": 1e3 * math.sqrt(diag),
        "common_sd_mm": 1e3 * math.sqrt(best[2]),
        "local_correlated_sd_mm": 1e3 * math.sqrt(best[3]),
        "L_km": best[1],
        "independent_sd_mm": 1e3 * math.sqrt(nug),
        "corr_under_100km": float(np.mean(r[d < 100])) if (d < 100).any() else None,
        "corr_200_to_500km": float(np.mean(r[(d > 200) & (d < 500)])) if ((d > 200) & (d < 500)).any() else None,
        "east_north_corr": float(cross),
    }
    print(lab, {a: (round(b, 3) if isinstance(b, float) else b) for a, b in table[lab].items()})
jp = [fits["hyuganada2024"], fits["aomori2025"]]
pooled = {k: float(np.mean([v[k] for v in fits.values()])) for k in ("L_km", "c0", "c1", "nugget")}


def region(lat, lon):
    if 21 < lat < 26.5 and 119 < lon < 124:
        return [fits["hualien2024"]]
    if 24 < lat < 46 and 126 < lon < 148:
        return jp
    if 22 < lat < 50 and -130 < lon < -105:
        return [fits["mendocino2024"]]
    if lat >= 50 and (lon < -130 or lon > 165):
        return [fits["sandpoint2025"]]
    return [pooled]


COMPLETE = {"hualien2024": complete["hualien2024"], "mendocino2024": complete["mendocino2024"], "sandpoint2025": complete["sandpoint2025"], "jp": (complete["hyuganada2024"] + complete["aomori2025"]) / 2}


def keep_of(lat, lon):
    f0 = region(lat, lon)
    for k, v in fits.items():
        if f0[0] is v:
            return COMPLETE["jp"] if len(f0) == 2 else COMPLETE[k]
    return 0.44


def cov(la, lo, ev_lat, ev_lon):
    D = dist(la, lo)
    return np.mean([p["c0"] + p["c1"] * np.exp(-D / p["L_km"]) + p["nugget"] * np.eye(len(la)) for p in region(ev_lat, ev_lon)], axis=0)


def est_sd(g, C, far):
    """sd (N m, T1 units) of the event moment under four estimators; equal station noise assumed."""
    sg = np.sum(g**2)
    q = lambda a: float(math.sqrt(sum(a[:, c] @ C @ a[:, c] for c in (0, 1))))  # noqa: E731
    out = {"raw": q(g / sg), "white": math.sqrt(np.mean(np.diag(C)) / sg)}
    if far.sum() >= 3:
        P = np.eye(len(g)) - np.outer(np.ones(len(g)), far / far.sum())
        a = P.T @ g
        out["cm"] = q(a / sg) / float(np.sum(a * g) / sg)
    if len(g) >= 3:
        gc = g - g.mean(axis=0)
        out["joint"] = q(gc / np.sum(gc**2))
        Ci = np.linalg.inv(C)
        one = np.ones(len(g))
        CiP = Ci - np.outer(Ci @ one, one @ Ci) / (one @ Ci @ one)
        out["gls"] = 1 / math.sqrt(sum(g[:, c] @ Ci @ g[:, c] for c in (0, 1)))
        out["gls_joint"] = 1 / math.sqrt(sum(g[:, c] @ CiP @ g[:, c] for c in (0, 1)))
    return out


# --- check: the model on the noise stations' own geometry, against the sd measured in stack.py
print("check on the noise stations (model sd / measured sd of the event's T1):")
power = {}
for rule in ("strict", "gaps"):
    power[rule] = json.load(open(f"{NOISE}/power_{rule}.json"))
check = {}
for lab in LABELS:
    ev = next(e for e in geom if e["usgs_id"] == plan[lab]["usgs_id"])
    use = set(plan[lab]["near"]) | set(plan[lab]["far"])
    st = [s for s in ev["stations"] if s["id"] in use]
    g = np.array([[s["g_e"], s["g_n"]] for s in st])
    C = cov(np.array([s["lat"] for s in st]), np.array([s["lon"] for s in st]), ev["lat"], ev["lon"])
    m = est_sd(g, C, np.array([s["epi_km"] > 200 for s in st]))
    check[lab] = {"model": m, "measured": {r: power[r]["event_alone_sd_T1_n_m"][lab] for r in power}}
    print(" ", lab, {a: f"{b:.2e}" for a, b in m.items()}, {r: {a: f"{b:.2e}" for a, b in v.items()} for r, v in check[lab]["measured"].items()})

# --- event sets
unseen = []
for e in geom:
    if not e["stations"]:
        continue
    unseen.append(
        {
            "t": dt.datetime.strptime(e["origin_utc"], "%Y-%m-%dT%H:%M:%SZ"), "lat": e["lat"], "lon": e["lon"], "id": e["usgs_id"],
            "la": np.array([s["lat"] for s in e["stations"]]), "lo": np.array([s["lon"] for s in e["stations"]]),
            "g": np.array([[s["g_e"], s["g_n"]] for s in e["stations"]]), "far": np.array([s["epi_km"] > 200 for s in e["stations"]]),
        }
    )
allbig = [(dt.datetime.strptime(e["origin_utc"], "%Y-%m-%dT%H:%M:%SZ"), e["lat"], e["lon"]) for e in geom]


def km(a, b, c, d):
    return float(dist(np.array([a, c]), np.array([b, d]))[0, 1])


for e in unseen:
    e["after"] = any(0 < (e["t"] - t).total_seconds() < 90 * 86400 and km(e["lat"], e["lon"], la, lo) < 500 for t, la, lo in allbig)
    e["ok"] = bool((~e["far"]).sum() >= 3 and e["far"].sum() >= 10 and not e["after"])

cat = {}
for l in open(ACC + "/dl/zen2/scardec_2000_2024.txt").read().splitlines():
    p = l.split()
    if len(p) >= 13 and p[0][0].isdigit():
        y, mo, d, h, mi, s = (int(float(x)) for x in p[1:7])
        cat["%04d%02d%02dT%02d:%02d:%02d_MW_%.1f" % (y, mo, d, h, mi, s, float(p[0]))] = (dt.datetime(y, mo, d, h, mi, min(s, 59)), *map(float, p[7:13]), float(p[0]))
for l in open(ACC + "/dl/zen/scardec_M7_full.txt").read().splitlines():
    p = l.split()
    if len(p) >= 13 and p[0][0].isdigit():
        y, mo, d, h, mi, s = (int(float(x)) for x in p[1:7])
        cat.setdefault("%04d%02d%02dT%02d:%02d:%02d_MW_%.1f" % (y, mo, d, h, mi, s, float(p[0])), (dt.datetime(y, mo, d, h, mi, min(s, 59)), *map(float, p[7:13]), float(p[0])))
stacked = {l.split()[0].split("/")[1] for l in open(ACC + "/dl/data_byEQ.lst") if l.split()[0].endswith("/dot_product_stack.txt") and not l.startswith("__MAC")}


def published(folder, keep=None):
    out = []
    for name in sorted(os.listdir(folder)):
        key = name[:-4]
        if keep is not None and key not in keep:
            continue
        if key not in cat:
            print("no catalogue row for", key)
            continue
        t, lat, lon, dep, strike, dip, rake, _ = cat[key]
        rows = [l.split() for l in open(os.path.join(folder, name)) if len(l.split()) >= 3]
        la, lo = np.array([float(r[2]) for r in rows]), np.array([float(r[1]) for r in rows])
        fault = RectangularFault(east_km=0.0, north_km=0.0, centre_depth_km=max(dep, 1.0), strike_deg=strike, dip_deg=min(max(dip, 0.5), 90.0), rake_deg=rake, length_km=1.0, width_km=1.0)
        e, n = local_east_north_km(la, lo, origin=(lat, lon))
        out.append({"t": t, "lat": lat, "lon": lon, "id": key, "la": la, "lo": lo, "g": np.asarray(fault.unit_displacement(e, n))[:, :2], "far": np.hypot(e, n) > 200})
    return out


orig = published(ACC + "/dl/stl_bn23", stacked)
ext = published(ACC + "/dl/stl_bn24new")
print("published events:", len(orig), "+", len(ext))


def sds(events, keep=1.0):
    out = []
    for e in events:
        p = keep_of(e["lat"], e["lon"]) if keep == "measured" else keep
        idx = np.arange(len(e["g"])) if p == 1.0 else np.where(rng.random(len(e["g"])) < p)[0]
        if len(idx) == 0:
            continue
        g, far = e["g"][idx], e["far"][idx]
        r = est_sd(g, cov(e["la"][idx], e["lo"][idx], e["lat"], e["lon"]), far)
        r["sumg2"], r["id"], r["n"] = float(np.sum(g**2)), e["id"], len(idx)
        out.append(r)
    return out


def stack_sd(rows, est):
    """Authors' weights (sum of squared Green's functions) for raw and cm, inverse variance otherwise."""
    rows = [r for r in rows if est in r]
    if est in ("raw", "cm", "white"):
        w = np.array([r["sumg2"] for r in rows])
    else:
        w = np.array([1 / r[est] ** 2 for r in rows])
    w = w / w.sum()
    s = float(math.sqrt(np.sum((w * np.array([r[est] for r in rows])) ** 2)))
    return s, w, rows


res = {"covariance": fits, "table": table, "check": check, "c3": C3, "stacks": {}}
sets = {"unseen_all31": unseen, "unseen_eligible": [e for e in unseen if e["ok"]], "original90": orig}
res["eligible"] = [e["id"] for e in sets["unseen_eligible"]]
print("eligible (>=3 within 200 km, >=10 beyond, no M7 within 500 km in the 90 days before):", len(res["eligible"]), res["eligible"])
for name, evs in sets.items():
    for keep in (1.0, "measured"):
        reps = 1 if keep == 1.0 else 12
        acc = {}
        for _ in range(reps):
            rows = sds(evs, keep)
            for est in ("white", "raw", "cm", "joint", "gls", "gls_joint"):
                s, w, rr = stack_sd(rows, est)
                j = int(np.argmax(w))
                no = [r for i, r in enumerate(rr) if i != j]
                acc.setdefault(est, []).append((s, float(w[j]), 1 / float(np.sum(w**2)), stack_sd(no, est)[0] if no else np.nan, rr[j]["id"]))
        for est, v in acc.items():
            s, top, neff, sno = (float(np.median([x[i] for x in v])) for i in range(4))
            rec = {"sd_end_moment_n_m": s / C3, "top_share": top, "top_event": v[0][4], "effective_events": neff}
            for alpha, z_a in Z_ALPHA.items():
                need = z_a + Z_POWER
                rec[str(alpha)] = {
                    "mdm80_mw": mw(need * s / C3),
                    "mdm80_n_m": need * s / C3,
                    "mdm80_without_top_mw": mw(need * sno / C3),
                    "power_at_3.9e18": float(0.5 * (1 + math.erf((3.9e18 / (s / C3) - z_a) / math.sqrt(2)))),
                    "upper_bound_expected_mw": mw(z_a * s / C3),
                }
            res["stacks"][f"{name}/keep{keep}/{est}"] = rec
            print(f"{name:16s} keep {keep!s:8s} {est:9s} sd {s / C3:.2e} top {top:.2f} {v[0][4]} neff {neff:.1f}", {a: rec[str(a)] for a in Z_ALPHA})
    if name == "unseen_eligible":
        res["event_sds_all_stations"] = sds(evs, 1.0)
        for r in res["event_sds_all_stations"]:
            print("   event", r["id"], "n", r["n"], {k: f"{r[k] / C3:.2e}" for k in ("raw", "cm", "joint", "gls_joint") if k in r})

# --- how long until the stack is strong and no single event rules it
recent = [e for e in orig + ext if e["t"].year >= 2011]
for e in recent:
    e["ok"] = bool((~e["far"]).sum() >= 3 and e["far"].sum() >= 10)
rate_years = 2026.98 - 2011.0
recent_sds = sds([e for e in recent if e["ok"]], 1.0)  # every station: draws nothing


def waiting_years(alpha):
    """10/50/90 % of the years until 80 % power AND no event above 1/3 of the weight."""
    out = {}
    for est in ("joint", "gls_joint"):
        base = [r[est] for r in sds([e for e in unseen if e["ok"]], "measured") if est in r]
        bank = [r[est] for r in recent_sds if est in r] + base
        lam = len(bank) / rate_years
        out[est] = {"eligible_events_per_year": lam}
        for tag, target in (("mw6.3_3.9e18", 3.9e18), ("half_1.95e18", 1.95e18), ("mw5.6", 10 ** (1.5 * 5.6 + 9.1))):
            need = target * C3 / (Z_ALPHA[alpha] + Z_POWER)
            for start, lab in ((base, "from_unseen_set"), ([], "from_zero")):
                yrs = []
                for _ in range(2000):
                    info = [1 / s**2 for s in start]
                    t = 0.0
                    while t < 200:
                        if info and 1 / math.sqrt(sum(info)) <= need and max(info) / sum(info) < 1 / 3:
                            break
                        t += rng.exponential(1 / lam)
                        info.append(1 / bank[rng.integers(len(bank))] ** 2)
                    yrs.append(t)
                out[est][f"{tag}/{lab}"] = [float(x) for x in np.quantile(yrs, (0.1, 0.5, 0.9))]
    return out


res["waiting_years"] = {}
state = rng.bit_generator.state
for alpha in Z_ALPHA:
    rng.bit_generator.state = state  # the same draws at both levels
    res["waiting_years"][str(alpha)] = waiting_years(alpha)
    print("years to wait at level", alpha, json.dumps(res["waiting_years"][str(alpha)]))
json.dump(res, open(OUT, "w"), indent=1)

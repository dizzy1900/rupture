"""Noise-only event stacks at shifted origins, for one event's selected stations in a quiet year.

Reproduces, from the authors' description and scripts as read (not run), the per-station
treatment of Bletery & Nocquet: 576 five-minute samples before the (fake) origin, median of the
first 24 h removed, weight = Green's function over the noise power of the first 24 h, and their
offset test (threshold 10, 12-sample window).

Station availability is whatever the quiet year gives at each origin, which emulates the attrition
the real event would suffer. Two availability rules, each with and without the critics' filter:

  strict : a station enters only with all 576 samples present (the authors' rule).
  gaps   : a station enters with at least 90 % of the samples in each half; missing epochs stay
           missing and the stack is normalised epoch by epoch (not the authors' rule).
  *_cm   : the critics' treatment as read from common_mode_denoise.sh: subtract, epoch by epoch, the
           unweighted mean of the stations farther than 200 km from the epicentre (at least 3)
           from every station, then the same treatment.
  *_joint: moment and one network translation (east, north) fitted together, epoch by epoch, by
           weighted least squares over the same stations. The far-field part of the signal is
           modelled, not subtracted, so the gain on a common-moment signal is exactly one.

A window is kept when at least one station within 200 km enters. num and den are stored per
epoch in per-sample-variance units, so that under white independent noise Var(num/den) = 1/den.

No earthquake origin enters. The origins are a fixed 3-hour grid in the quiet year.

Run: python -I windows.py <noise_LABEL.npz> <out_windows_LABEL.npz>
"""

import sys
import warnings

import numpy as np

SRC, OUT = sys.argv[1:3]
N, ND, W, THRESH = 576, 288, 12, 10.0
STRIDE = 36  # 3 hours
MIN_FAR = 3
GAP_MIN = 0.90
warnings.simplefilter("ignore", RuntimeWarning)

d = np.load(SRC)
east, north = d["east"].astype(np.float64), d["north"].astype(np.float64)
g_e, g_n, is_far = d["g_e"], d["g_n"], d["is_far"]
g2 = g_e**2 + g_n**2
n_sta, n_epoch = east.shape
origins = np.arange(N, n_epoch + 1, STRIDE)
full_den_unit = float(np.sum(g2))  # every selected station at unit noise


def treat(x, y, use):
    """x, y: (k, N) with NaN gaps; use: station index. Per-epoch num, den, weights, raw stack."""
    x = x - np.nanmedian(x[:, :ND], axis=1, keepdims=True)
    y = y - np.nanmedian(y[:, :ND], axis=1, keepdims=True)
    s2 = np.nanmean(x[:, :ND] ** 2 + y[:, :ND] ** 2, axis=1) / 2.0
    avail = np.isfinite(x) & np.isfinite(y)
    dp = np.where(avail, x * g_e[use, None] + y * g_n[use, None], 0.0)
    num = (dp / s2[:, None]).sum(axis=0)
    den = (avail * (g2[use] / s2)[:, None]).sum(axis=0)
    # the authors run their offset test on the stack BEFORE dividing by the noise power; with a
    # constant denominator this is that stack up to a scale, and the test is scale-free
    pre = dp.sum(axis=0) / (avail * g2[use][:, None]).sum(axis=0)
    return num, den, s2, avail, pre


def joint(x, y, use):
    x = x - np.nanmedian(x[:, :ND], axis=1, keepdims=True)
    y = y - np.nanmedian(y[:, :ND], axis=1, keepdims=True)
    s2 = np.nanmean(x[:, :ND] ** 2 + y[:, :ND] ** 2, axis=1) / 2.0
    avail = np.isfinite(x) & np.isfinite(y)
    w = avail / s2[:, None]
    x, y = np.where(avail, x, 0.0), np.where(avail, y, 0.0)
    ge, gn = g_e[use, None], g_n[use, None]
    big = w.sum(axis=0)
    xb, yb, geb, gnb = ((w * q).sum(axis=0) / big for q in (x, y, ge, gn))
    num = (w * (ge * x + gn * y)).sum(axis=0) - big * (geb * xb + gnb * yb)
    den = (w * (ge**2 + gn**2)).sum(axis=0) - big * (geb**2 + gnb**2)
    return num, den


def offset_score(m):
    if not np.all(np.isfinite(m)):
        return 0.0
    dd = np.abs(np.diff(m))
    i = int(np.where(dd == np.max(dd[W - 1 : -W - 1]))[0][0])
    if i - W + 1 < 0 or i + W + 1 > len(m):
        return np.inf
    ref = m[i - W + 1 : i + 1]
    s = np.std(ref)
    return np.inf if s == 0 else abs(np.mean(m[i + 1 : i + W + 1]) - np.mean(ref)) / s


ARMS = ("strict", "strict_cm", "strict_joint", "gaps", "gaps_cm", "gaps_joint")
rows = {a: {"origin": [], "num": [], "den": [], "rho": [], "n_near": [], "n_far": []} for a in ARMS}
stats = {a: {"kept": 0, "offset": 0, "no_near": 0, "no_cm": 0} for a in ARMS}
complete = np.zeros(n_sta)
for o in origins:
    xe, yn = east[:, o - N : o], north[:, o - N : o]
    ok = np.isfinite(xe) & np.isfinite(yn)
    full = ok.all(axis=1)
    complete += full
    most = (ok[:, :ND].mean(axis=1) >= GAP_MIN) & (ok[:, ND:].mean(axis=1) >= GAP_MIN)
    for rule, enter in (("strict", full), ("gaps", most)):
        use = np.where(enter)[0]
        near = use[~is_far[use]]
        if len(near) == 0:
            stats[rule]["no_near"] += 1
            stats[rule + "_cm"]["no_near"] += 1
            stats[rule + "_joint"]["no_near"] += 1
            continue
        x, y = xe[use], yn[use]
        num, den, _, _, pre = treat(x, y, use)
        if offset_score(pre) > THRESH:
            # the raw stack decides offsets for the joint arm too, so the two share windows
            stats[rule]["offset"] += 1
            stats[rule + "_joint"]["offset"] += 1
        else:
            stats[rule]["kept"] += 1
            r = rows[rule]
            r["origin"].append(o)
            r["num"].append(num)
            r["den"].append(den)
            r["rho"].append(1.0)
            r["n_near"].append(len(near))
            r["n_far"].append(len(use) - len(near))
        far = is_far[use]
        if far.sum() < MIN_FAR:
            stats[rule + "_joint"]["no_cm"] += 1
        elif offset_score(pre) <= THRESH:
            num_j, den_j = joint(x, y, use)
            if np.all(den_j > 0):
                stats[rule + "_joint"]["kept"] += 1
                r = rows[rule + "_joint"]
                r["origin"].append(o)
                r["num"].append(num_j)
                r["den"].append(den_j)
                r["rho"].append(1.0)
                r["n_near"].append(len(near))
                r["n_far"].append(int(far.sum()))
        if far.sum() < MIN_FAR:
            stats[rule + "_cm"]["no_cm"] += 1
            continue
        cnt = np.isfinite(x[far]).sum(axis=0)
        cx = np.where(cnt >= MIN_FAR, np.nanmean(x[far], axis=0), np.nan)
        cy = np.where(cnt >= MIN_FAR, np.nanmean(y[far], axis=0), np.nan)
        cm_there = np.isfinite(cx)
        if (rule == "strict" and not cm_there.all()) or cm_there[:ND].mean() < GAP_MIN or cm_there[ND:].mean() < GAP_MIN:
            stats[rule + "_cm"]["no_cm"] += 1
            continue
        num_c, den_c, s2c, avail, pre_c = treat(x - cx, y - cy, use)
        if offset_score(pre_c) > THRESH:
            stats[rule + "_cm"]["offset"] += 1
            continue
        gbe, gbn = g_e[use][far].mean(), g_n[use][far].mean()
        kept = (avail * ((g_e[use] * (g_e[use] - gbe) + g_n[use] * (g_n[use] - gbn)) / s2c)[:, None]).sum(axis=0)
        with np.errstate(invalid="ignore", divide="ignore"):
            rho = float(np.nanmean((kept / den_c)[-24:]))
        stats[rule + "_cm"]["kept"] += 1
        r = rows[rule + "_cm"]
        r["origin"].append(o)
        r["num"].append(num_c)
        r["den"].append(den_c)
        r["rho"].append(rho)
        r["n_near"].append(len(near))
        r["n_far"].append(int(far.sum()))

out = {"ids": d["ids"], "is_far": is_far, "complete_fraction": complete / len(origins), "full_den_unit": full_den_unit}
for a in ARMS:
    for k, v in rows[a].items():
        arr = np.array(v)
        out[f"{a}__{k}"] = arr.astype(np.float32) if k in ("num", "den") else arr
np.savez_compressed(OUT, **out)
print(SRC.split("/")[-1], "origins", len(origins))
print("  complete-window fraction per station:", dict(zip(d["ids"].tolist(), np.round(complete / len(origins), 2).tolist(), strict=True)))
for a in ARMS:
    r = rows[a]
    line = f"  {a:9s} {stats[a]}"
    if r["den"]:
        num, den = np.array(r["num"]), np.array(r["den"])
        with np.errstate(invalid="ignore", divide="ignore"):
            m = num / den
        end = np.nanmean(m[:, -23:-1], axis=1)
        white = np.sqrt(1.0 / np.nanmean(den[:, -23:-1], axis=1) / 22)
        local = end - np.nanmean(m[:, -96:-24], axis=1)
        line += (
            f" | near stations mean {np.mean(r['n_near']):.1f} far {np.mean(r['n_far']):.1f} | last-1h50 mean sd {np.nanstd(end):.3e} N m,"
            f" white-independent {np.nanmedian(white):.3e}, ratio {np.nanstd(end) / np.nanmedian(white):.2f};"
            f" local-baseline sd {np.nanstd(local):.3e}; rho median {np.nanmedian(r['rho']):.3f}"
        )
    print(line)

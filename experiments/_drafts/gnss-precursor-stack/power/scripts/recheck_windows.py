"""Per-window end-moment estimates in two quiet years, three arms.

Noise only: origins are an hourly grid in 2023/2022 (first year) and 2022/2019 (second year). For
each origin and arm it stores the T1 estimate already divided by the response to the 1.27 h
exponential, so its unit is the end moment in N m and a SYNTHETIC signal of moment M adds M (times
the arm's gain, which is already divided out).

Station weights, two versions of the joint arm:
  joint   : g_j over the noise power of the first 24 h of the SAME window (the authors' practice)
  jfrozen : g_j over that power's median across all windows of the first year (fixed beforehand)
off  : the authors' offset score on the raw stack (threshold 10); every window is stored, flagged.
off_s: the same score after a SYNTHETIC 3.9e18 N m signal is added, to see if the rule eats signal.

Run: python -I recheck_windows.py <label> <noise_year1.npz> <noise_year2.npz> <out.npz>
"""
import sys

import numpy as np

LAB, F1, F2, OUT = sys.argv[1:5]
N, H, W = 576, 288, 12
t = (-(N - 1 - np.arange(N)) * 5 - 2.5) / 60
f = np.exp(t / 1.27)
c = f[-23:-1].mean() - np.median(f[:H])


def offset(m):
    dd = np.abs(np.diff(m))
    k = np.arange(len(dd))
    i = int(np.argmax(np.where((k >= W - 1) & (k < len(dd) - W - 1), dd, -1)))
    r = m[i - W + 1 : i + 1]
    return abs(m[i + 1 : i + 1 + W].mean() - r.mean()) / max(r.std(), 1e-30)


def fit_joint(a, b, ex, ny, w):
    big = w.sum()
    am, bm = (w * a).sum() / big, (w * b).sum() / big
    return (w * ((a - am) * ex + (b - bm) * ny)).sum() / (w * ((a - am) ** 2 + (b - bm) ** 2)).sum()


z1 = np.load(F1)
frozen = {}
out = {}
for yr, fn in ((1, F1), (2, F2)):
    z = np.load(fn)
    E, NN, ge, gn, far, ids = z["east"].astype(float), z["north"].astype(float), z["g_e"], z["g_n"], z["is_far"], z["ids"].tolist()
    bad = ~(np.isfinite(E) & np.isfinite(NN))
    cs = np.c_[np.zeros(len(E)), np.cumsum(bad, 1)]
    rows, s2s = [], {i: [] for i in ids}
    keep = []
    for o in range(N, E.shape[1] + 1, 12):
        u = np.where(cs[:, o] - cs[:, o - N] == 0)[0]
        if (~far[u]).sum() == 0 or far[u].sum() < 3:
            continue
        x, y = E[u, o - N : o], NN[u, o - N : o]
        x = x - np.median(x[:, :H], 1, keepdims=True)
        y = y - np.median(y[:, :H], 1, keepdims=True)
        s2 = (x[:, :H] ** 2 + y[:, :H] ** 2).mean(1) / 2
        for q, v in zip(u, s2):
            s2s[ids[q]].append(v)
        a, b, fu = ge[u], gn[u], far[u]
        ex, ny = x[:, -23:-1].mean(1), y[:, -23:-1].mean(1)
        w = 1 / s2
        den = (w * (a * a + b * b)).sum()
        raw = (w * (a * ex + b * ny)).sum() / den
        # far mean removed, then the authors' treatment (medians, noise power) again
        xc, yc = x - x[fu].mean(0), y - y[fu].mean(0)
        xc = xc - np.median(xc[:, :H], 1, keepdims=True)
        yc = yc - np.median(yc[:, :H], 1, keepdims=True)
        wc = 2 / (xc[:, :H] ** 2 + yc[:, :H] ** 2).mean(1)
        denc = (wc * (a * a + b * b)).sum()
        kept = (wc * (a * (a - a[fu].mean()) + b * (b - b[fu].mean()))).sum()
        cm = (wc * (a * xc[:, -23:-1].mean(1) + b * yc[:, -23:-1].mean(1))).sum() / kept
        j = fit_joint(a, b, ex, ny, w)
        st = a @ x + b @ y
        off, offs = offset(st), offset(st + ((a * a + b * b).sum() * 3.9e18) * f)
        rows.append((o, raw / c, den, cm / c, denc, j / c, off, offs, len(u), (~fu).sum()))
        keep.append((u, ex, ny))
    if yr == 1:
        frozen = {i: float(np.median(v)) for i, v in s2s.items() if v}
        fallback = float(np.median(list(frozen.values())))
    jf = []
    for u, ex, ny in keep:
        w = np.array([1 / frozen.get(ids[q], fallback) for q in u])
        jf.append(fit_joint(ge[u], gn[u], ex, ny, w) / c)
    out[f"y{yr}"] = np.c_[np.array(rows), jf]
    print(LAB, "year", int(z["year"]), "windows", len(rows), "offset>10:", int((out[f"y{yr}"][:, 6] > 10).sum()), "with signal:", int((out[f"y{yr}"][:, 7] > 10).sum()), "median stations", np.median(out[f"y{yr}"][:, 8]))
np.savez_compressed(OUT, columns=np.array("origin raw raw_den cm cm_den joint off off_s n n_near jfrozen".split()), **out)

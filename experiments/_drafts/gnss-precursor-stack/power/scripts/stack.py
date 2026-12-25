"""Power of a multi-event stack on NOISE-ONLY windows from a quiet year. No earthquake is stacked.

Each null stack draws one shifted-origin window per event at random and sums them as the authors'
global stack does: m(t) = sum_e num_e(t) / sum_e den_e(t), in N m. A common moment M(t) at every
event adds exactly M(t) to m(t) in the raw and joint arms and gain * M(t) with the critics' filter.
Statistics linear in the data therefore have an exact response, and the minimum detectable moment
needs no literal injection. The authors' ratio r is not linear and is evaluated by adding the
signal to the null stacks.

Arms: raw (authors), cm (critics' far mean subtracted), joint (moment and network translation
fitted together). raw and cm weight events by den; joint weights them by the inverse variance of
T1 on the calibration half (robust: from the median absolute deviation).

T1 is the mean of the last 1 h 50 min against the median of the first 24 h: the numerator of the
authors' r. T3 is the same against the mean from 8 h to 2 h before.

Thresholds come from the first half of each event's quiet-year windows; false-positive rates and
power are measured on the second half (the ADR-0076 discipline).

Signal: M(t) = M_end * exp(t / tau), tau = 1.27 h, the authors' printed exponential fit of the
2000-2020 stack; they print M_end = 3.9e18 N m (Mw 6.3).

Run: python -I stack.py <windows_dir> <noise_plan.json> <geometry.json> <out.json> <seed> <strict|gaps>
"""

import datetime as dt
import json
import math
import sys

import numpy as np

WDIR, PLAN, GEOM, OUT, SEED, RULE = *sys.argv[1:5], int(sys.argv[5]), sys.argv[6]
ALL6 = ["hyuganada2024", "hualien2024", "catialamar2026", "mendocino2024", "aomori2025", "sandpoint2025"]
SET5 = [x for x in ALL6 if x != "catialamar2026"]  # one station holds 99 % of that event
N, WD = 576, 22
TAU_H = 1.27
M_AUTHORS = 3.9e18
M_FLOOR = 10 ** (1.5 * 5.6 + 9.1)  # the authors' stated floor, Mw 5.6
B, N_BOOT, B_BOOT = 8000, 40, 2000
ALPHAS = (0.05, 0.01)
POWER = 0.80
rng = np.random.default_rng(SEED)
t_h = np.array([-48 * (N - 1 - i) / N - 2.5 / 60 for i in range(N)])
f = np.exp(t_h / TAU_H)


def mw(m0):
    return round((2.0 / 3.0) * (math.log10(m0) - 9.1), 3) if m0 and m0 > 0 and math.isfinite(m0) else None


def sma(x):
    c = np.cumsum(np.concatenate([np.zeros((x.shape[0], 1)), x], axis=1), axis=1)
    return ((c[:, WD:] - c[:, :-WD]) / WD)[:, : N - WD]


SF = sma(f[None, :])[0]


def t3_of(m, k=0):
    hi = -1 - k
    return m[:, hi - WD : hi].mean(axis=1) - m[:, -96 - k : -24 - k].mean(axis=1)


def t1_of(m, k=0):
    hi = -1 - k
    return m[:, hi - WD : hi].mean(axis=1)


def c1_of(k):
    return float(f[-WD - 1 - k : -1 - k].mean())


def c3_of(k):
    return float(t3_of(f[None, :], k)[0])


ORIGIN = {e["usgs_id"]: dt.datetime.strptime(e["origin_utc"], "%Y-%m-%dT%H:%M:%SZ") for e in json.load(open(GEOM))}
DOY = {p["label"]: ORIGIN[p["usgs_id"]].timetuple().tm_yday for p in json.load(open(PLAN))}
ev = {}
for lab in ALL6:
    z = np.load(f"{WDIR}/windows_{lab}.npz")
    ev[lab] = {}
    for mode, arm in (("raw", RULE), ("cm", RULE + "_cm"), ("joint", RULE + "_joint")):
        o = z[f"{arm}__origin"]
        if len(o) < 40:
            continue
        num, den, rho = z[f"{arm}__num"], z[f"{arm}__den"], z[f"{arm}__rho"]
        good = np.all(den > 0, axis=1)
        o, num, den, rho = o[good], num[good].astype(float), den[good].astype(float), rho[good]
        cal = o < np.median(o)
        if mode == "joint":
            v = t1_of(num[cal] / den[cal])
            w = 1.0 / (1.4826 * np.median(np.abs(v - np.median(v)))) ** 2
            num, den = w * num / den, np.full_like(den, w)
        off = np.abs(o / 288 - DOY[lab])
        ev[lab][mode] = {"origin": o, "num": num, "den": den, "rho": rho, "cal": cal, "season": np.minimum(off, 365 - off) <= 45}


def pool_of(e, part, resample, season):
    if season:  # within 45 days of the event's day of the year, split in the middle
        o = e["origin"][e["season"]]
        half = e["origin"] < np.median(o)
        idx = np.where(e["season"] & (half if part == "cal" else ~half))[0]
    else:
        idx = np.where(e["cal"] if part == "cal" else ~e["cal"])[0]
    if not resample:
        return idx
    block = e["origin"][idx] // N  # non-overlapping 48 h spans
    ids = np.unique(block)
    return np.concatenate([idx[block == b] for b in rng.choice(ids, size=len(ids))])


def draw(labels, mode, part, *, n=B, resample=False, season=False):
    num, den, kept = np.zeros((n, N)), np.zeros((n, N)), np.zeros(n)
    share = {}
    for lab in labels:
        e = ev[lab][mode]
        pick = rng.choice(pool_of(e, part, resample, season), size=n)
        num += e["num"][pick]
        d = e["den"][pick]
        den += d
        end = d[:, -23:-1].mean(axis=1)
        kept += end * e["rho"][pick]
        share[lab] = end
    tot = den[:, -23:-1].mean(axis=1)
    return num / den, kept / tot, {k: float(np.mean(v / tot)) for k, v in share.items()}, tot


def linear(null_cal, null_ev, gain, c, f_lead=None):
    out = {}
    for a in ALPHAS:
        thr = float(np.quantile(null_cal, 1 - a))
        same = float(np.quantile((np.quantile(null_ev, 1 - a) - null_ev) / (c * gain), POWER))
        need = (thr - null_ev) / (c * gain)  # the end moment each evaluation draw would need
        m80 = float(np.quantile(need, POWER))
        d = {
            "threshold_n_m": thr,
            "realised_fpr": float(np.mean(null_ev >= thr)),
            "mdm_end_n_m": m80,
            "mdm_end_mw": mw(m80),
            "mdm_end_mw_if_the_rate_were_exact_not_held_out": mw(same),
            "power_at_3.9e18_if_the_rate_were_exact_not_held_out": float(np.mean(null_ev + c * gain * M_AUTHORS >= np.quantile(null_ev, 1 - a))),
            "power_at_3.9e18": float(np.mean(need <= M_AUTHORS)),
            "power_at_half_3.9e18": float(np.mean(need <= M_AUTHORS / 2)),
            "power_at_mw5.6": float(np.mean(need <= M_FLOOR)),
        }
        if f_lead is not None:
            d["mdm_released_by_the_lead_n_m"] = m80 * f_lead
            d["mdm_released_by_the_lead_mw"] = mw(m80 * f_lead)
        out[str(a)] = d
    return out


def analyse(labels, mode, *, boot=False, season=False):
    m_cal, _, _, _ = draw(labels, mode, "cal", season=season)
    m_ev, g, shares, tot = draw(labels, mode, "ev", season=season)
    s_cal, s_ev = sma(m_cal), sma(m_ev)
    t1c, t1e, t3c, t3e = s_cal[:, -1], s_ev[:, -1], t3_of(m_cal), t3_of(m_ev)
    res = {
        "events": labels,
        "mode": mode,
        "information_share_realised": shares,
        "signal_gain_mean": float(g.mean()),
        "sd_T1_n_m": float(t1e.std()),
        "sd_T3_n_m": float(t3e.std()),
        "sd_estimate_of_end_moment_from_T3_n_m": float((t3e / (c3_of(0) * g)).std()),
        "sd_white_independent_n_m": float(np.sqrt(np.mean(1.0 / tot) / WD)) if mode != "joint" else None,
        "T1": linear(t1c, t1e, g, c1_of(0)),
        "T3": linear(t3c, t3e, g, c3_of(0)),
    }
    # the 95 % upper bound that a zero signal would give, and its spread
    est = t1e / (c1_of(0) * g)
    ub = est - np.quantile(t1c, 0.05) / c1_of(0) / g
    res["upper95_if_no_signal_n_m"] = {"median": float(np.median(ub)), "p90": float(np.quantile(ub, 0.9))}
    res["upper95_if_no_signal_mw"] = {k: mw(v) for k, v in res["upper95_if_no_signal_n_m"].items()}
    res["prob_upper95_below_3.9e18_if_no_signal"] = float(np.mean(ub < M_AUTHORS))
    res["prob_upper95_below_half_3.9e18_if_no_signal"] = float(np.mean(ub < M_AUTHORS / 2))
    # the same mean moment, but carried by only some of the events (each with probability q, at
    # 3.9e18 / q): one draw of carriers per null stack
    for q_ in (0.5, 0.25):
        w = np.array([shares[x] for x in labels])
        on = rng.random((len(t1e), len(labels))) < q_
        res[f"power_at_3.9e18_mean_if_each_event_carries_it_with_probability_{q_}"] = float(np.mean(t1e + c1_of(0) * g * M_AUTHORS / q_ * (on @ w) >= np.quantile(t1c, 0.95)))
    res["at_lead_hours"] = {
        str(h): linear(t1_of(m_cal, k), t1_of(m_ev, k), g, c1_of(k), float(math.exp(-h / TAU_H)))
        for h, k in ((0.5, 6), (1.0, 12), (2.0, 24))
    }
    q = s_ev.shape[1] - 24
    rc = s_cal[:, -1] / np.max(s_cal[:, :q], axis=1)

    def ratio(m0):
        a = (g * m0)[:, None]
        return (s_ev[:, -1] + a[:, 0] * SF[-1]) / np.max(s_ev[:, :q] + a * SF[None, :q], axis=1)

    grid = 10 ** (17.0 + 0.1 * np.arange(31))
    r_all = [ratio(m0) for m0 in grid]
    ra, r0 = ratio(M_AUTHORS), ratio(0.0)
    res["r"] = {"null_fraction_r_ge_1.82": float(np.mean(r0 >= 1.82)), "signal_fraction_r_ge_1.82_at_3.9e18": float(np.mean(ra >= 1.82))}
    for a in ALPHAS:
        thr = float(np.quantile(rc, 1 - a))
        pw = np.array([float(np.mean(x >= thr)) for x in r_all])
        i = np.where(pw >= POWER)[0]
        res["r"][str(a)] = {"r_threshold": thr, "realised_fpr": float(np.mean(r0 >= thr)), "mdm_end_mw": mw(float(grid[i[0]])) if len(i) else None, "power_at_3.9e18": float(np.mean(ra >= thr))}
    if boot:
        v = []
        for _ in range(N_BOOT):
            mc, _, _, _ = draw(labels, mode, "cal", n=B_BOOT, resample=True, season=season)
            me, ge, _, _ = draw(labels, mode, "ev", n=B_BOOT, resample=True, season=season)
            v.append(np.quantile((np.quantile(t1_of(mc), 0.95) - t1_of(me)) / (c1_of(0) * ge), POWER))
        res["block_bootstrap_95_of_T1_mdm_mw_alpha_0.05"] = [mw(float(np.quantile(v, 0.025))), mw(float(np.quantile(v, 0.975)))]
    return res


out = {
    "label": "SYNTHETIC signal added to real quiet-year NGL five-minute noise; no earthquake stacked; not geodesist-reviewed",
    "availability_rule": RULE,
    "seed": SEED,
    "draws": B,
    "tau_h": TAU_H,
    "response_c1_c3": [c1_of(0), c3_of(0)],
    "windows": {lab: {m: {"kept": len(e["origin"]), "spans_48h": len(np.unique(e["origin"] // N))} for m, e in ev[lab].items()} for lab in ALL6},
    "event_alone_sd_T1_n_m": {lab: {m: float(np.std(t1_of(e["num"] / e["den"]))) for m, e in ev[lab].items()} for lab in ALL6},
    "runs": {},
}
print("windows", out["windows"])
print("event sd T1", {k: {m: f"{x:.2e}" for m, x in v.items()} for k, v in out["event_alone_sd_T1_n_m"].items()})
plan = [("raw/all6", ALL6, "raw", False)]
for mode in ("raw", "cm", "joint"):
    plan += [(f"{mode}/set5", SET5, mode, True), (f"{mode}/set5_minus_top", SET5[1:], mode, False), (f"{mode}/set5_minus_top_two", SET5[2:], mode, False), (f"{mode}/top_only", SET5[:1], mode, False)]
plan += [(f"{m}/set5/season", SET5, m, True) for m in ("raw", "cm", "joint")] + [("joint/set5_minus_top/season", SET5[1:], "joint", False)]
for name, labels, mode, boot in plan:
    labels = [x for x in labels if mode in ev[x]]
    r = analyse(labels, mode, boot=boot, season=name.endswith("/season"))
    out["runs"][name] = r
    a, a1, b, rr = r["T1"]["0.05"], r["T1"]["0.01"], r["T3"]["0.05"], r["r"]
    x = "mdm_end_mw_if_the_rate_were_exact_not_held_out"
    y = "power_at_3.9e18_if_the_rate_were_exact_not_held_out"
    print(
        f"{name:28s} gain {r['signal_gain_mean']:.3f} sdT1 {r['sd_T1_n_m']:.2e} | T1 a.05 Mw {a['mdm_end_mw']} (exact {a[x]}) fpr {a['realised_fpr']:.3f} pw {a['power_at_3.9e18']:.2f} ({a[y]:.2f}) half {a['power_at_half_3.9e18']:.2f} 5.6 {a['power_at_mw5.6']:.2f}; "
        f"a.01 Mw {a1['mdm_end_mw']} (exact {a1[x]}) fpr {a1['realised_fpr']:.3f} pw {a1['power_at_3.9e18']:.2f} ({a1[y]:.2f}) | T3 Mw {b['mdm_end_mw']} fpr {b['realised_fpr']:.3f} pw {b['power_at_3.9e18']:.2f} | "
        f"r fpr {rr['0.05']['realised_fpr']:.3f} pw {rr['0.05']['power_at_3.9e18']:.2f} Mw {rr['0.05']['mdm_end_mw']} P0(1.82) {rr['null_fraction_r_ge_1.82']:.4f} P1(1.82) {rr['signal_fraction_r_ge_1.82_at_3.9e18']:.2f}"
    )
    ld = {h: (v["0.05"]["mdm_end_mw"], v["0.05"]["mdm_released_by_the_lead_mw"], round(v["0.05"]["power_at_3.9e18"], 2)) for h, v in r["at_lead_hours"].items()}
    het = [round(r[f"power_at_3.9e18_mean_if_each_event_carries_it_with_probability_{q_}"], 2) for q_ in (0.5, 0.25)]
    print(f"     share {({k[:6]: round(v, 2) for k, v in r['information_share_realised'].items()})} lead {ld} UB95 {r['upper95_if_no_signal_mw']} P(UB<3.9e18) {r['prob_upper95_below_3.9e18_if_no_signal']:.2f} P(UB<half) {r['prob_upper95_below_half_3.9e18_if_no_signal']:.2f} mix {het} boot {r.get('block_bootstrap_95_of_T1_mdm_mw_alpha_0.05')}")
json.dump(out, open(OUT, "w"), indent=1)

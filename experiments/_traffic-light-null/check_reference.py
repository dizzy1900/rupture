"""SYNTHETIC study "_traffic-light-null": the slow, independent reference program.

Written from plan.md, formats.md and formats-k1.md alone, without sight of the study's program.
Plain and slow on purpose. numpy and scipy only; nothing is drawn except resampling weights, and
no earthquake row is read.

    check_reference.py k1 --file k1-GA.npz k1-GB.npz k1-GC.npz --out check.json   marks K1 and K8
    check_reference.py recount --work DIR --out recount.json [--keys FILE]        mark K5
    check_reference.py selftest

`recount --keys FILE ...` recomputes the flat keys NAMED in each FILE; no value in it is read. A
JSON file holds a list of keys (or has them under "flat") and its keys go to recount.json. An .npz
file holds them as its member `key` (the judge's judged-<skeleton>.npz, over a million each); its
values go, in the same order, to recount-<name of FILE>.npz beside recount.json. Without --keys a
default list of keys is made (see `default_keys`).

amendment-1.md (2027-01-01) changed in this program only: the key `rt|<S>|ratio|<index>`, the
kinds 0 to 3 in `cases|`, the files the stamp covers, and that the study's stamp is read and kept.

Lines in quotation marks inside comments are the plan's, formats.md's or formats-k1.md's words.
"""

import argparse
import hashlib
import json
import math
import os
import sys
import time
import warnings
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
from scipy.special import gammaln, ndtr
from scipy.stats import binom
from scipy.stats import f as f_distribution

# ----------------------------------------------------------------------------------------
# Names (formats.md section 1)
# ----------------------------------------------------------------------------------------
SKELETONS = ["GA", "GB", "GC"]
WORLDS = ["W1", "W2a", "W2b", "W3", "W4a", "W4b", "W5", "W6a", "W6b", "PC", "PC2"]
NW = len(WORLDS)
KIND_A, KIND_F, KIND_CHAIN, KIND_FAR = 0, 1, 2, 3
RED, YELLOW, GREEN = 0, 1, 2
NO_REFERENCE, BLIND_TOO_LONG, TOO_FEW, NOT_LINEAR, NO_ROW = -1, -2, -3, -4, -9
VALUES = ["all", "mean", "median", "first", "max", "maxg"]
REFS = ["text", "program"]
VARIANTS = ["plain", "check", "careful", "careful+check"]
MARGINS = [2, 4]                       # tenths
WINDOWS = [(250, 400), (150, 250)]     # (Npre, Npost)
PRECUTS = ["plus", "same"]
PERIODS = [60.0, 30.0]
BLIND_FIRST = [1.0 / 24.0, 0.5, 3.0, None]   # F, P rows; None is the rule
BLIND_MAIN = [1.0, 2.0, 5.0, None]           # A, B rows
RT_BLINDS = [1.0 / 24.0, 0.5]
RT_TIMES = [1.0, 3.0, 10.0]
RT_VALUES = ["all", "last"]
GRID_FIRST = (4, 2, 2, 2, 2, 6)              # 384
GRID_MAIN = (4, 2, 2, 2, 2, 2, 6)            # 768

# beta and m0 of the skeleton worlds (waveform-null plan, section 2)
BETA = {"GA": 2.69, "GB": math.log(10.0), "GC": math.log(10.0)}
M0 = {"GA": 5.0, "GB": 5.1, "GC": 5.5}
M_TOP = 8.5
LOW = 0.95

CURVE = {"W2a": (4.5, 0.75, 0.2), "W6b": (4.5, 0.75, 0.2), "PC2": (4.5, 0.75, 0.2),
         "W2b": (3.6, 1.25, 0.65), "W5": (3.6, 1.25, 0.65)}   # offset, decay, sigma
PATCH_S = {"W4a": 0.1, "W4b": 0.2, "W5": 0.1}
BENT = ("W6a", "W6b")
WITH_ERROR = ("W3", "W5")
PLANTED = ("PC", "PC2")

LOG10E = math.log10(math.e)
NB = 110          # bins of k: magnitudes in tenths, 0 to 109


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest() if Path(path).is_file() else None


def stamp(start, plan):
    here = Path(__file__).resolve()
    folder = Path(plan).parent if plan else here.parent
    # "plan.md, formats.md, formats-k1.md and every amendment", these by name: one hash of all
    pages = [folder / name for name in ("plan.md", "formats.md", "formats-k1.md")]
    pages += sorted(folder.glob("amendment-*.md"), key=lambda page: page.name)
    joined = b"".join(page.read_bytes() for page in pages)
    return {"program": "check_reference.py", "code_sha256": sha(here),
            "plan": hashlib.sha256(joined).hexdigest()[:16],
            "plan_files_sha256": {page.name: sha(page) for page in pages},
            "processor_seconds": round(time.process_time() - start, 2)}


def study_stamp(paths):
    """What the study's files say of their making: one and the same for all, or an error."""
    found = []
    for path in paths:
        with np.load(path, allow_pickle=False) as z:
            found.append(json.loads(str(z["meta"]))["stamp"])
    if any(one != found[0] for one in found):
        raise ValueError("the study's files were made by different code, plan or sizes")
    return found[0]


# ========================================================================================
# PART 1. MARKS K1 AND K8
# ========================================================================================

# ---- labels: plan section 3.1, from the skeleton alone ---------------------------------

def label_of(t, m, dist, m1):
    """(kind, t2, m2). `t`, `m`, `dist`: skeleton events in order of time, the first included."""
    kind, t2, m2 = KIND_A, math.nan, math.nan
    larger_anywhere = False
    for j in range(1, len(t)):
        if m[j] >= m1 + 0.05 and t[j] <= 100.0:       # '"Larger" means ... at least 0.05 above'
            larger_anywhere = True
            if dist[j] <= 50.0:                       # "within 100 days and 50 km"
                kind, t2, m2 = KIND_F, float(t[j]), float(m[j])
                break
    if kind != KIND_F:
        return (KIND_FAR if larger_anywhere else KIND_A), t2, m2
    for j in range(1, len(t)):
        # "an event larger than M2 within 100 days after t2": no distance is named, so any
        if t[j] > t2 and t[j] <= t2 + 100.0 and m[j] >= m2 + 0.05:
            return KIND_CHAIN, t2, m2
    return KIND_F, t2, m2


# ---- magnitudes: formats.md section 2 --------------------------------------------------

def magnitude(u, beta, hi):
    """"m = lo - ln(1 - u (1 - exp(-beta' (hi - lo)))) / beta'"."""
    return LOW - np.log(1.0 - u * (1.0 - np.exp(-beta * (hi - LOW)))) / beta


def patch_of(mark, weights):
    """"the first k whose cumulative weight exceeds its patch mark"."""
    edge = np.cumsum(weights)
    out = np.full(len(mark), len(weights) - 1)
    for k in range(len(weights) - 1, -1, -1):
        out[mark < edge[k]] = k
    return out


def quiet(m):
    """q(m): what the quiet network records."""
    return ndtr((m - 1.5 + 0.4) / 0.2)


def level(t, trig_t, trig_m, offset, decay):
    """The highest c_j(t) over the skeleton events of 5.0 and more before t (-inf if none)."""
    top = np.full(len(t), -np.inf)
    for tj, mj in zip(trig_t, trig_m, strict=True):
        after = t > tj
        top[after] = np.maximum(top[after], mj - offset - decay * np.log10(t[after] - tj))
    return top


def bend(m):
    return np.where(m >= 2.0, m, 2.0 - 1.5 * (2.0 - m))


def report(m, recorded, err, world):
    """"Order: true magnitude; recorded or not; bend; error; rounding; dropping." -> k or -1."""
    x = m
    if world in BENT:
        x = bend(x)
    if world in WITH_ERROR:
        x = x + 0.1 * err
    k = np.floor(10.0 * x + 0.5).astype(np.int64)
    gone = ~recorded | (k < 10)
    if world == "W3":
        gone = gone | (k < 15)
    k[gone] = -1
    return k


# ---- one sample: formats.md section 2, "A sample's b" and "Linearity" -------------------

def sample_b(k, margin, check):
    """b of one sample straight from its list of k. Returns (b or None, reason if None)."""
    if len(k) == 0:
        return None, TOO_FEW
    count = np.bincount(k)
    mstar = int(np.flatnonzero(count == count.max())[0])       # fullest bin, lowest if tied
    mc = mstar + margin

    def b_at(cut):
        x = k[k >= cut] / 10.0
        n = len(x)
        if n < 50:
            return None
        b = LOG10E / (x.mean() - cut / 10.0 + 0.05)
        err = 2.30 * b * b * math.sqrt(((x - x.mean()) ** 2).sum() / (n * (n - 1)))
        return b, err

    first = b_at(mc)
    if first is None:
        return None, TOO_FEW
    if check:
        bs, errs, cut = [], [], mc
        while True:
            got = b_at(cut)
            if got is None:
                break
            bs.append(got[0])
            errs.append(got[1])
            cut += 1
        if len(bs) >= 5 and not np.std(bs) <= max(errs):
            return None, NOT_LINEAR
    return first[0], 0


def slices_b(k, slices, margin, check):
    """b of every slice [s, e) of k, NaN where it gives none.

    Each slice is counted afresh from its own events; nothing is carried from one to the next.
    The arithmetic on the counts is then done for many slices at once.
    """
    out = np.full(len(slices), np.nan)
    if len(slices) == 0:
        return out
    width = int(k.max()) + 2
    bins = np.arange(width)
    for lo in range(0, len(slices), 4096):
        part = slices[lo:lo + 4096]
        h = np.empty((len(part), width))
        for row, (s, e) in enumerate(part):
            h[row] = np.bincount(k[s:e], minlength=width)
        mc = h.argmax(axis=1) + margin                     # argmax takes the lowest if tied

        def b_at(h, cut, want_error):
            above = h * (bins[None, :] >= cut[:, None])
            n = above.sum(axis=1)
            some = np.maximum(n, 1)
            mean = (above @ bins) / some / 10.0
            b = LOG10E / (mean - cut / 10.0 + 0.05)
            b[n < 50] = np.nan
            if not want_error:
                return b, None
            square = (above * (bins[None, :] / 10.0 - mean[:, None]) ** 2).sum(axis=1)
            err = 2.30 * b * b * np.sqrt(square / (some * np.maximum(some - 1, 1)))
            return b, err

        first, _ = b_at(h, mc, False)
        if check:
            bs, errs, step = [], [], 0
            while True:
                b, err = b_at(h, mc + step, True)
                if np.all(np.isnan(b)):
                    break
                bs.append(b)
                errs.append(err)
                step += 1
            if len(bs) >= 5:
                bs, errs = np.array(bs), np.array(errs)
                many = (~np.isnan(bs)).sum(axis=0) >= 5
                cols = np.flatnonzero(many)
                if len(cols):
                    spread = np.nanstd(bs[:, cols], axis=0)
                    first[cols[~(spread <= np.nanmax(errs[:, cols], axis=0))]] = np.nan
        out[lo:lo + len(part)] = first
    return out


class Series:
    """A list of magnitudes in order; keeps every window's b so no slice is computed twice."""

    def __init__(self, k):
        self.k = np.asarray(k, dtype=np.int64)
        self.full = {}
        self.grow = {}
        self.whole = {}

    @staticmethod
    def starts(n, width):
        """"The slow reference takes every i from 0 to n - N"."""
        return np.arange(0, n - width + 1)

    def full_windows(self, i0, n, width, margin, check):
        """b of the full windows of the sample k[i0 : i0 + n]; empty if n < width."""
        if n < width:
            return np.empty(0)
        key = (width, margin, check)
        if key not in self.full:
            size = len(self.k) - width + 1
            self.full[key] = (np.full(size, np.nan), np.zeros(size, dtype=bool))
        b, known = self.full[key]
        where = i0 + self.starts(n, width)
        new = where[~known[where]]
        b[new] = slices_b(self.k, [(s, s + width) for s in new.tolist()], margin, check)
        known[new] = True
        return b[where]

    def growing_windows(self, i0, n, width, margin, check):
        """"[0, n') for every n' from 50 to min(N - 1, n)"."""
        last = min(width - 1, n)
        key = (i0, last, margin, check)
        if key not in self.grow:
            self.grow[key] = slices_b(self.k, [(i0, i0 + e) for e in range(50, last + 1)],
                                      margin, check)
        return self.grow[key]

    def one(self, i0, i1, margin, check):
        key = (i0, i1, margin, check)
        if key not in self.whole:
            self.whole[key] = sample_b(self.k[i0:i1], margin, check)
        return self.whole[key]

    def value(self, i0, n, name, width, margin, check):
        """The value of a period that keeps k[i0 : i0 + n]: (b or None, reason if None)."""
        if n == 0:
            return None, TOO_FEW
        if name == "all":
            return self.one(i0, i0 + n, margin, check)
        if name in ("first", "last"):
            if n < width:
                return None, TOO_FEW
            s = i0 if name == "first" else i0 + n - width
            b, _ = self.one(s, s + width, margin, check)
            return b, TOO_FEW          # "a window that fails gives no b"; "reason -3"
        b = self.full_windows(i0, n, width, margin, check)
        if name == "maxg":
            b = np.concatenate([self.growing_windows(i0, n, width, margin, check), b])
        b = b[~np.isnan(b)]            # "the full windows that gave a b"
        if len(b) == 0:
            return None, TOO_FEW
        return float({"mean": np.mean, "median": np.median, "max": np.max,
                      "maxg": np.max}[name](b)), 0


def fullest(k):
    """The fullest bin of a sample, lowest if tied; None for an empty sample."""
    if len(k) == 0:
        return None
    count = np.bincount(k)
    return int(np.flatnonzero(count == count.max())[0])


def half_up(x):
    return math.floor(x + 0.5)


def colour(b_value, b_ref, ref):
    """(code, ratio): formats.md, "Ratio and colour"."""
    if ref == "text":
        ratio = b_value / b_ref
        return (GREEN if ratio >= 1.1 else RED if ratio <= 0.9 else YELLOW), ratio
    v, r = half_up(100.0 * b_value), half_up(10.0 * b_ref)
    return (GREEN if v > 11 * r else RED if v < 9 * r else YELLOW), v / (10.0 * r)


class Background:
    """One judged event's own background sample and its regional pool, in one world."""

    series_class = Series

    def __init__(self, k_bg, k_pool):
        k_bg, k_pool = k_bg[k_bg >= 0], k_pool[k_pool >= 0]
        self.mstar = fullest(k_bg)
        kept = k_bg[k_bg >= self.mstar] if len(k_bg) else k_bg
        self.n = len(kept)
        self.series = self.series_class(kept)
        pool_star = fullest(k_pool)
        self.pool = k_pool[k_pool >= pool_star] if len(k_pool) else k_pool
        self.memo = {}

    def reference(self, ref, n_pre, margin, check):
        """The reference b, or None."""
        key = (ref, n_pre, margin, check)
        if key not in self.memo:
            self.memo[key] = self._reference(*key)
        return self.memo[key]

    def _reference(self, ref, n_pre, margin, check):
        if self.n >= n_pre:
            b = self.series.full_windows(0, self.n, n_pre, margin, check)
            if ref == "program":
                b = np.concatenate([self.series.growing_windows(0, self.n, n_pre, margin, check), b])
            b = b[~np.isnan(b)]
            if len(b) == 0:
                return None
            got = float(np.median(b)) if ref == "text" else float(np.mean(b))
        else:
            if len(self.pool) < n_pre:
                return None
            got, _ = sample_b(self.pool[:n_pre], margin, check)
            if got is None:
                return None
        return half_up(10.0 * got) / 10.0 if ref == "program" else got


class CaseWorld:
    """The events a row of one case can hold in one world, and how a row is judged."""

    series_class = Series

    def __init__(self, world, t, k, trig_t, trig_m, backgrounds):
        self.world, self.t, self.k = world, t, k          # recorded, in order of time
        self.trig_t, self.trig_m = trig_t, trig_m         # all skeleton events of 5.0 and more
        self.bg = backgrounds
        self.cuts = {}

    def series(self, cut):
        if cut not in self.cuts:
            keep = self.k >= cut
            self.cuts[cut] = (self.t[keep], self.series_class(self.k[keep]))
        return self.cuts[cut]

    def careful_cut(self, t_end):
        """k_L at the end of the blind time."""
        offset, decay, _ = CURVE[self.world]
        top = 1.5
        for tj, mj in zip(self.trig_t, self.trig_m, strict=True):
            if tj < t_end:
                top = max(top, mj - offset - decay * math.log10(t_end - tj))
        if self.world == "W6b":
            top = float(bend(np.float64(top)))
        return math.ceil(10.0 * top - 1e-9)

    def judge(self, box, m_event, origin, end, end_included, blind, margin, windows, precut, ref,
              value, careful, check):
        """(code, ratio or NaN, could the study have stepped here, n_kept)."""
        bg = self.bg[box]
        n_pre, n_post = windows
        b_ref = bg.reference(ref, n_pre, margin, check)
        stepped_ref = bg.n >= 3 * n_pre
        if b_ref is None:
            return NO_REFERENCE, math.nan, False, 0
        if blind is None:
            add = 2 if precut == "plus" else 0
            blind = 10.0 ** ((m_event - 4.5 - (bg.mstar + add) / 10.0) / 0.75)
        start = origin + blind
        if start >= end:
            return BLIND_TOO_LONG, math.nan, False, 0
        held = (self.t > start) & ((self.t <= end) if end_included else (self.t < end))
        k = self.k[held]
        if len(k) == 0:
            return TOO_FEW, math.nan, False, 0
        cut = fullest(k) + (2 if precut == "plus" else 0)
        if careful and self.world in CURVE:
            cut = max(cut, self.careful_cut(start))
        kept = k[k >= cut]
        t_cut, series = self.series(cut)
        i0 = int((t_cut <= start).sum())
        if not np.array_equal(series.k[i0:i0 + len(kept)], kept):
            raise AssertionError("a period is not one run of its case's events")
        b, reason = series.value(i0, len(kept), value, n_post, margin, check)
        if b is None:
            return reason, math.nan, False, len(kept)
        stepped = stepped_ref or (value in ("mean", "median", "max", "maxg")
                                  and len(kept) >= 3 * n_post)
        code, ratio = colour(b, b_ref, ref)
        return code, ratio, stepped, len(kept)


class StoredCase:
    """One stored case of k1-<skeleton>.npz, with everything recomputed from events and marks."""

    background_class = Background
    world_class = CaseWorld

    def __init__(self, data, c, skeleton):
        self.c, self.skeleton = c, skeleton
        a, z = int(data["ev_off"][c]), int(data["ev_off"][c + 1])
        self.slice = (a, z)
        self.ev = {name: data["ev_" + name][a:z] for name in
                   ("t", "skel", "m", "dist", "u", "keep", "det", "err", "patch")}
        self.label_only = bool(data["label_only"][c])
        self.m1, self.phi = float(data["m1"][c]), float(data["phi"][c])
        s = self.ev["skel"].astype(bool)
        self.skel = s
        self.kind, self.t2, self.m2 = label_of(self.ev["t"][s], self.ev["m"][s],
                                               self.ev["dist"][s], self.m1)
        self.gap = float(data["gap"][c])
        self.data = data
        per_box = np.asarray(data["bg_n"], dtype=np.int64)
        self.bg_slice = []
        for box in (0, 1):
            first = int(per_box.ravel()[:2 * c + box].sum())
            self.bg_slice.append((first, first + int(per_box[c, box])))

    def events_k(self, world):
        """k of every event of the case, -1 if not recorded or dropped."""
        ev, s = self.ev, self.skel
        k = np.full(len(s), -1, dtype=np.int64)
        # "Skeleton events are recorded in every world, with their drawn magnitude, no bend, no error"
        k[s] = np.floor(10.0 * ev["m"][s] + 0.5).astype(np.int64)
        small = ~s
        if not small.any():
            return k
        t = ev["t"][small]
        followed = self.kind in (KIND_F, KIND_CHAIN)
        before = t < self.t2 if followed else np.ones(len(t), dtype=bool)
        beta = np.full(len(t), BETA[self.skeleton])
        if world in PATCH_S:
            for box, here in ((0, before), (1, ~before)):
                patch = patch_of(ev["patch"][small][here], self.data["wv"][self.c, box])
                beta[here] *= np.exp(PATCH_S[world] * self.data["Z"][self.c, box][patch])
        if world in PLANTED:
            if followed:
                beta[before] *= 0.85
                beta[~before] *= 1.20
            elif self.kind == KIND_A:
                beta *= 1.20
        m = magnitude(ev["u"][small], beta, M0[self.skeleton])
        recorded = np.ones(len(t), dtype=bool)
        if world in CURVE:
            offset, decay, sigma = CURVE[world]
            top = self.levels(t, offset, decay)
            # the smallest s_j is the one with the highest c_j
            chance = np.minimum(quiet(m), ndtr((m - top + 2.0 * sigma) / sigma))
            recorded = ev["det"][small] < chance
        k[small] = report(m, recorded, ev["err"][small], world)
        return k

    def triggers(self):
        big = self.skel & (np.nan_to_num(self.ev["m"], nan=-9.0) >= 5.0)
        return self.ev["t"][big], self.ev["m"][big]

    def levels(self, t, offset, decay):
        if not hasattr(self, "_levels"):
            self._levels = {}
        if offset not in self._levels:
            self._levels[offset] = level(t, *self.triggers(), offset, decay)
        return self._levels[offset]

    def background_k(self, world, box):
        a, z = self.bg_slice[box]
        d = self.data
        beta = np.full(z - a, BETA[self.skeleton])
        if world in PATCH_S:
            patch = patch_of(d["bg_patch"][a:z], d["wu"][self.c, box])
            beta = beta * np.exp(PATCH_S[world] * d["Z"][self.c, box][patch])
        m = magnitude(d["bg_u"][a:z], beta, M_TOP)
        recorded = d["bg_det"][a:z] < quiet(m) if world in CURVE else np.ones(z - a, dtype=bool)
        return report(m, recorded, d["bg_err"][a:z], world)

    def pool_k(self, world, box):
        d, c = self.data, self.c
        beta = BETA[self.skeleton]
        if world in PATCH_S:
            beta = beta * math.exp(PATCH_S[world] * float(d["Zr"][c, box]))
        m = magnitude(d["pool_u"][c, box], beta, M_TOP)
        recorded = (d["pool_det"][c, box] < quiet(m) if world in CURVE
                    else np.ones(len(m), dtype=bool))
        return report(m, recorded, d["pool_err"][c, box], world)

    def in_world(self, world, k):
        """Hold the events rows can have, and both backgrounds, ready to be judged."""
        ev = self.ev
        can = np.where(self.skel, ev["keep"] < self.phi, k >= 0)
        can[0] = False                                                 # the first earthquake
        if self.kind in (KIND_F, KIND_CHAIN):
            can[self.skel & (ev["t"] == self.t2) & (ev["m"] == self.m2)] = False  # the follower
        which = np.flatnonzero(can)
        which = which[np.argsort(ev["t"][which], kind="stable")]       # "ties keep the stored order"
        self.backgrounds_k = [self.background_k(world, box) for box in (0, 1)]
        self.pools_k = [self.pool_k(world, box) for box in (0, 1)]
        bgs = [self.background_class(self.backgrounds_k[box], self.pools_k[box]) for box in (0, 1)]
        return self.world_class(world, ev["t"][which], k[which], *self.triggers(), bgs)

    # ---- the rows ----------------------------------------------------------------------

    def rows(self):
        if self.label_only:
            return []
        if self.kind == KIND_F:
            return ["F", "B"]
        if self.kind == KIND_CHAIN:
            return ["F"]
        return ["A", "P"] if self.kind == KIND_A else []

    def judge_row(self, cw, row, blind, margin, windows, precut, ref, period, value, careful, check):
        """All arguments are indices of formats.md section 1, `careful` and `check` booleans."""
        common = (MARGINS[margin], WINDOWS[windows], PRECUTS[precut], REFS[ref], VALUES[value],
                  careful, check)
        if row == "F":        # "those with blind < t < t2"
            return cw.judge(0, self.m1, 0.0, self.t2, False, BLIND_FIRST[blind], *common)
        if row == "P":        # "blind < t < gap of the partner"
            return cw.judge(0, self.m1, 0.0, self.gap, False, BLIND_FIRST[blind], *common)
        if row == "A":        # "blind < t <= P"
            return cw.judge(0, self.m1, 0.0, PERIODS[period], True, BLIND_MAIN[blind], *common)
        return cw.judge(1, self.m2, self.t2, self.t2 + PERIODS[period], True, BLIND_MAIN[blind],
                        *common)

    def variants(self, cw, row):
        code = np.empty((4, 2, 6, 4), dtype=np.int8)
        ratio = np.empty((4, 2, 6, 4))
        stepped = np.zeros((4, 2, 6, 4), dtype=bool)
        for blind in range(4):
            for ref in range(2):
                for value in range(6):
                    for var in range(4):
                        at = (blind, ref, value, var)
                        code[at], ratio[at], stepped[at], _ = self.judge_row(
                            cw, row, blind, 0, 0, 0, ref, 0, value, var in (2, 3), var in (1, 3))
        return code, ratio, stepped

    def grid(self, cw, row):
        code = np.empty(40, dtype=np.int8)
        ratio, stepped = np.empty(40), np.zeros(40, dtype=bool)
        for i in range(40):
            if row in ("F", "P"):
                blind, margin, win, pre, ref, value = np.unravel_index((7 * i + 3) % 384, GRID_FIRST)
                period = 0
            else:
                blind, margin, win, pre, ref, period, value = np.unravel_index(
                    (19 * i + 5) % 768, GRID_MAIN)
            code[i], ratio[i], stepped[i], _ = self.judge_row(
                cw, row, blind, margin, win, pre, ref, period, value, False, False)
        return code, ratio, stepped

    def real_time(self, cw):
        code = np.empty(8, dtype=np.int8)
        ratio, stepped = np.full(8, np.nan), np.zeros(8, dtype=bool)
        for i in range(8):
            blind, when, margin, value = np.unravel_index((3 * i) % 24, (2, 3, 2, 2))
            if self.kind in (KIND_F, KIND_CHAIN) and self.t2 <= RT_TIMES[when]:
                code[i] = NO_ROW
                continue
            code[i], ratio[i], stepped[i], _ = cw.judge(
                0, self.m1, 0.0, RT_TIMES[when], True, RT_BLINDS[blind], MARGINS[margin], WINDOWS[0],
                "plus", "text", RT_VALUES[value], False, False)
        return code, ratio, stepped


# ---- comparison with the study's values --------------------------------------------------

class Tally:
    """What formats-k1.md asks check.json to hold, for one skeleton world."""

    def __init__(self, skeleton):
        self.skeleton = skeleton
        self.groups = {}
        self.examples = {}
        self.largest_exact = 0.0
        self.stepped_both = self.stepped_within = self.stepped_same_code = 0
        self.flag_without_step = self.flag_without_step_beyond = self.step_without_flag = 0
        self.by_choice = {}        # stepped ratios by reference and value: [both, within 0.01]
        self.entries = dict.fromkeys(WORLDS, 0)
        self.rows = {w: set() for w in WORLDS}

    def group(self, *name):
        zero = {"compared": 0, "differ": 0, "differ_reason_only": 0, "differ_value_or_none": 0,
                "differ_colour_exact": 0, "differ_colour_stepped_beyond_0.01": 0,
                "colour_under_K8": 0, "ratios_compared": 0, "ratios_differ": 0}
        return self.groups.setdefault("|".join(name), zero)

    def example(self, what, **detail):
        kept = self.examples.setdefault(what, [])
        if len(kept) < 20:
            kept.append({k: (None if isinstance(v, float) and math.isnan(v) else v)
                         for k, v in detail.items()})

    def integers(self, name, world, case, study, mine):
        g = self.group(name, world)
        study, mine = np.asarray(study).astype(np.int64), np.asarray(mine).astype(np.int64)
        if study.shape != mine.shape:
            raise ValueError(f"{name}: shape {study.shape} against {mine.shape}")
        bad = np.flatnonzero(study != mine)
        g["compared"] += len(mine)
        g["differ"] += len(bad)
        for i in bad[:3]:
            self.example(name, case=case, world=world, index=int(i), study=int(study[i]),
                         reference=int(mine[i]))

    def codes(self, name, row, world, case, study, study_ratio, flag, mine, ratio, can_step):
        """Codes, and ratios where the file holds them (`study_ratio` None for grid and rt)."""
        g = self.group(name, row, world)
        if study.shape != mine.shape or flag.shape != mine.shape:
            raise ValueError(f"{name}_{row}: shapes {study.shape}, {flag.shape}, {mine.shape}")
        for at in np.ndindex(mine.shape):
            s, m, step = int(study[at]), int(mine[at]), bool(flag[at])
            r = float(ratio[at])
            q = math.nan if study_ratio is None else float(study_ratio[at])
            detail = {"case": case, "world": world, "row": row, "index": [int(i) for i in at],
                      "study_code": s, "reference_code": m, "study_ratio": q,
                      "reference_ratio": r, "stepped": step}
            g["compared"] += 1
            if study_ratio is not None and math.isnan(q) != (s < 0):
                g["ratios_differ"] += 1
                self.example(f"{name}: ratio present without a value, or absent with one", **detail)
            if s < 0 or m < 0:
                if s != m:
                    g["differ"] += 1
                    what = "differ_reason_only" if s < 0 and m < 0 else "differ_value_or_none"
                    g[what] += 1
                    self.example(f"{name}: {what}", **detail)
                continue
            self.entries[world] += 1
            self.rows[world].add((case, "F or A read in real time" if name == "rt" else row))
            self.flag_without_step += step and not bool(can_step[at])
            self.step_without_flag += bool(can_step[at]) and not step
            gap = abs(q - r)                                          # NaN for grid and rt
            if study_ratio is not None:
                g["ratios_compared"] += 1
                if step:
                    self.stepped_both += 1
                    self.stepped_within += gap <= 0.01
                    self.stepped_same_code += s == m
                    of = self.by_choice.setdefault(f"{REFS[at[1]]}:{VALUES[at[2]]}", [0, 0])
                    of[0] += 1
                    of[1] += gap <= 0.01
                    self.flag_without_step_beyond += not bool(can_step[at]) and not gap <= 1e-6
                    if not gap <= 0.01:
                        self.example(f"{name}: stepped ratio beyond 0.01", **detail)
                else:
                    self.largest_exact = max(self.largest_exact, gap)
                    if not gap <= 1e-6:
                        g["ratios_differ"] += 1
                        self.example(f"{name}: exact ratio beyond 1e-6", **detail)
            if s != m:
                if not step:
                    g["differ"] += 1
                    g["differ_colour_exact"] += 1
                    self.example(f"{name}: colour of an exact row", **detail)
                elif (gap <= 0.01 if study_ratio is not None
                      else min(abs(r - 0.9), abs(r - 1.1)) <= 0.01 + 1e-12):
                    # "differs only because a stepped ratio lies within 0.01 of a limit"
                    g["colour_under_K8"] += 1
                else:
                    g["differ"] += 1
                    g["differ_colour_stepped_beyond_0.01"] += 1
                    self.example(f"{name}: colour of a stepped row, ratio beyond 0.01", **detail)

    def result(self):
        # a group is named "what|world" or "what|row|world"
        by_world = {}
        total = {"compared": 0, "differ": 0, "ratios_compared": 0, "ratios_differ": 0}
        soft = 0
        for name, g in self.groups.items():
            world = name.split("|")[-1]
            sums = by_world.setdefault(world, dict.fromkeys(total, 0))
            for key in total:
                sums[key] += g[key]
                total[key] += g[key]
            soft += g["differ_colour_stepped_beyond_0.01"]
        share = self.stepped_within / self.stepped_both if self.stepped_both else None
        return {
            "by_kind_and_world": {k: {a: b for a, b in g.items() if b or a in ("compared", "differ")}
                                  for k, g in self.groups.items()},
            "by_world": by_world,
            "total": total,
            "largest_exact_ratio_difference": self.largest_exact,
            "stepped": {"entries_with_both_values": self.stepped_both,
                        "share_within_0.01": share,
                        "share_equal_codes": (self.stepped_same_code / self.stepped_both
                                              if self.stepped_both else None),
                        "by_reference_and_value": {
                            k: {"entries": n, "share_within_0.01": inside / n}
                            for k, (n, inside) in sorted(self.by_choice.items())},
                        "flagged_where_no_step_is_possible": self.flag_without_step,
                        "of_these_beyond_1e-6": self.flag_without_step_beyond,
                        "stepping_possible_but_not_flagged": self.step_without_flag},
            "entries_with_a_value": self.entries,
            "distinct_rows_with_a_value": {w: len(s) for w, s in self.rows.items()},
            "no_difference": {"K1": total["differ"] == 0 and total["ratios_differ"] == 0,
                              "K1_if_every_stepped_colour_goes_to_K8":
                                  total["differ"] - soft == 0 and total["ratios_differ"] == 0,
                              "K8": None if share is None else share >= 0.95},
            "examples": self.examples,
        }


def same_number(a, b):
    return (math.isnan(a) and math.isnan(b)) or a == b


def flags_of(data, name, short):
    """"stepped_*: same shapes as var_*, grid_*, rt"."""
    for key in (f"stepped_{name}", f"stepped_{short}" if short else ""):
        if key in data:
            return data[key]
    raise KeyError(f"stepped_{name} is not in the file")


def check_file(path, skeleton):
    with np.load(path, allow_pickle=False) as z:
        data = {name: z[name] for name in z.files}
    tally = Tally(skeleton)
    n_cases = len(data["kind"])
    bg_total = int(np.asarray(data["bg_n"], dtype=np.int64).sum())
    if len(data["bg_u"]) != bg_total or int(data["ev_off"][-1]) != len(data["ev_t"]):
        raise ValueError("bg_n or ev_off does not fit the length of the events")
    for c in range(n_cases):
        started = time.process_time()
        case = StoredCase(data, c, skeleton)
        g = tally.group("label", "every world")
        g["compared"] += 1
        study = (int(data["kind"][c]), float(data["t2"][c]), float(data["m2"][c]))
        mine = (case.kind, case.t2, case.m2)
        good = study[0] == mine[0] and all(same_number(a, b) for a, b in zip(study[1:], mine[1:],
                                                                             strict=True))
        if not (case.ev["skel"][0] and case.ev["t"][0] == 0.0
                and abs(float(case.ev["m"][0]) - case.m1) < 1e-9):
            good = False
        if case.kind in (KIND_F, KIND_CHAIN) and not case.label_only:
            good = good and same_number(case.gap, case.t2)
        if not good:
            g["differ"] += 1
            tally.example("label", case=c, study=[str(x) for x in study],
                          reference=[str(x) for x in mine], m1=case.m1, gap=case.gap)
        a, z = case.slice
        for w, world in enumerate(WORLDS):
            k = case.events_k(world)
            tally.integers("k_ev", world, c, data["k_ev"][w, a:z], k)
            if case.label_only:
                continue
            cw = case.in_world(world, k)
            for box in (0, 1):
                lo, hi = case.bg_slice[box]
                tally.integers("k_bg", world, c, data["k_bg"][w, lo:hi], case.backgrounds_k[box])
                tally.integers("k_pool", world, c, data["k_pool"][w, c, box], case.pools_k[box])
            for row in "FBAP":
                if row in case.rows():
                    mine_var, mine_grid = case.variants(cw, row), case.grid(cw, row)
                else:                                        # "-9 where the case has no such row"
                    mine_var = (np.full((4, 2, 6, 4), NO_ROW), np.full((4, 2, 6, 4), np.nan),
                                np.zeros((4, 2, 6, 4), dtype=bool))
                    mine_grid = (np.full(40, NO_ROW), np.full(40, np.nan), np.zeros(40, dtype=bool))
                tally.codes("var", row, world, c, data[f"var_{row}"][c, w], data[f"rat_{row}"][c, w],
                            flags_of(data, f"var_{row}", row)[c, w], *mine_var)
                tally.codes("grid", row, world, c, data[f"grid_{row}"][c, w], None,
                            flags_of(data, f"grid_{row}", None)[c, w], *mine_grid)
            tally.codes("rt", "F" if case.kind != KIND_A else "A", world, c, data["rt"][c, w], None,
                        flags_of(data, "rt", None)[c, w], *case.real_time(cw))
        print(f"{skeleton} case {c + 1}/{n_cases}: {z - a} events, "
              f"{time.process_time() - started:.1f} s", flush=True)
    return tally


def skeleton_of(path):
    for name in SKELETONS:
        if Path(path).stem.split("-")[-1] == name:
            return name
    raise ValueError(f"{path}: the name does not end in -GA, -GB or -GC")


def run_k1(args):
    start = time.process_time()
    tallies = [check_file(path, skeleton_of(path)) for path in args.file]
    results = {t.skeleton: t.result() for t in tallies}
    # "At least 30 compared rows with a value in each world": a row is a case's F, B, A or P row
    # (plan section 4: "One row has a background sample and the events of its period"), a world
    # is a catalogue world, and all files given count together. The other readings stand beside.
    pooled = {w: sum(len({r for r in t.rows[w] if len(r[1]) == 1}) for t in tallies) for w in WORLDS}
    each = {t.skeleton: {w: len({r for r in t.rows[w] if len(r[1]) == 1}) for w in WORLDS}
            for t in tallies}
    both = sum(t.stepped_both for t in tallies)
    within = sum(t.stepped_within for t in tallies)
    k8 = [r["no_difference"]["K8"] for r in results.values() if r["no_difference"]["K8"] is not None]
    enough = min(pooled.values()) >= 30
    out = {
        "synthetic": True,
        "stamp": stamp(start, args.plan),
        "study": study_stamp(args.file),
        "files": {str(path): sha(path) for path in args.file},
        "skeletons": results,
        "rows_with_a_value": {"all_files": pooled, "by_skeleton": each,
                              "at_least_30_in_each_world": enough,
                              "at_least_30_in_each_world_of_each_skeleton":
                                  min(min(v.values()) for v in each.values()) >= 30},
        "stepped_all_files": {"entries_with_both_values": both,
                              "share_within_0.01": within / both if both else None},
        "passed": {"K1": all(r["no_difference"]["K1"] for r in results.values()) and enough,
                   "K8": all(k8) if k8 else None},
    }
    write_json(args.out, out)
    print(json.dumps({"passed": out["passed"], "rows": pooled, "stepped": out["stepped_all_files"],
                      "totals": {s: r["total"] for s, r in results.items()}}, indent=1))


# ========================================================================================
# PART 2. MARK K5
# ========================================================================================
SETS = {"K": (0, 1), "R": (1, 1), "A": (2, 0)}     # first-event blind, mainshock blind
READINGS = {"program": (1, "all", "maxg"), "text": (0, "all", "mean")}   # ref, F and P value, M value
CLASSES = ["full", "small", "mid", "big", "all", "box", "pool"]
ROWS = ["F", "F0", "F1", "F2", "F3", "P", "P0", "P1", "P2", "P3", "A", "B", "M"]
PSI0 = [1, 2, 3, 5, 10]
POWER_H = ["0.9", "0.75", "0.5"]
POWER_F = ["0.04", "0.1", "0.2"]
POWER_N = [*range(1, 21), 25, 30, 40, 50, 75, 100, 150, 200]
NEED_G1 = {"0.46": 0.46, "0.667": 18.0 / 27.0, "0.8": 0.8}
NEED_G0 = ["0.1", "0.2", "0.3", "0.4", "0.5"]


class UnknownKeyError(KeyError):
    pass


def ratio_or_nan(a, b):
    """a / b for numbers or for one number a resample; NaN where b is 0."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        out = np.where(b != 0, a / np.where(b != 0, b, 1.0), np.nan)
    return out if out.ndim else float(out)


def pm_probability(a, b):
    """"25 independent rows with the A shares and 2 with the B shares ... hold at least 18 green
    and at most 1 red; by exact enumeration". a, b: (red, yellow, green) shares."""
    ra, ya, ga = (np.asarray(x, dtype=float) for x in a)
    rb, yb, gb = (np.asarray(x, dtype=float) for x in b)
    total = np.zeros(np.broadcast(ra, rb).shape)
    for red_b in range(3):
        for green_b in range(3 - red_b):
            yellow_b = 2 - red_b - green_b
            ways_b = math.factorial(2) / (math.factorial(red_b) * math.factorial(green_b)
                                          * math.factorial(yellow_b))
            part_b = ways_b * rb**red_b * gb**green_b * yb**yellow_b
            for red_a in range(26):
                if red_a + red_b > 1:
                    break
                for green_a in range(26 - red_a):
                    if green_a + green_b < 18:
                        continue
                    yellow_a = 25 - red_a - green_a
                    ways_a = math.comb(25, red_a) * math.comb(25 - red_a, green_a)
                    total = total + part_b * ways_a * ra**red_a * ga**green_a * ya**yellow_a
    return total if total.ndim else float(total)


class Judged:
    """rows-<skeleton>.npz and labels-<skeleton>.npz of one skeleton world."""

    def __init__(self, work, skeleton):
        with np.load(Path(work) / f"rows-{skeleton}.npz", allow_pickle=False) as z:
            self.z = {name: z[name] for name in z.files}
        # "the first 2,000": a rehearsal says in its stamp how many it takes instead
        made = json.loads(str(self.z.pop("meta")))["stamp"]
        self.most = made["sizes"]["foreshocks"] if made.get("development") else 2000
        with np.load(Path(work) / f"labels-{skeleton}.npz", allow_pickle=False) as z:
            self.labels = {name: z[name] for name in z.files}
        kind = self.z["kind"]
        self.f = np.flatnonzero((kind == KIND_F) | (kind == KIND_CHAIN))
        self.a = np.flatnonzero(kind == KIND_A)
        self.nf, self.na = len(self.f), len(self.a)
        if len(self.z["var_F"]) != self.nf or len(self.z["var_A"]) != self.na:
            raise ValueError(f"{skeleton}: var_F and var_A do not have one line a judged case")
        t2 = self.z["t2"][self.f]
        self.t2 = t2
        self.gap = np.select([t2 < 0.5, t2 < 3.0, t2 < 10.0], [0, 1, 2], default=3)
        partner = self.z["partner"][self.a].astype(int)
        place = np.full(len(kind), -1)
        place[self.f] = np.arange(self.nf)
        self.partner = place[partner]
        if np.any(self.partner < 0):
            raise ValueError(f"{skeleton}: a judged A case has no F case as partner")
        self.gap_p = self.gap[self.partner]
        self.no_chain = kind[self.f] == KIND_F
        self.weights = None        # (weights of F cases, weights of A cases), one line a resample
        self.memo = {}

    def per_case(self, name, row):
        """`pool` and `refn` run over all judged cases; take the F or the A cases."""
        suffix = "F" if row in ("F", "B") else "A"
        if f"{name}_{suffix}" in self.z:
            return self.z[f"{name}_{suffix}"]
        return self.z[name][self.f if suffix == "F" else self.a]

    def total(self, row, mask):
        """The number of rows in the mask, or its weight in every resample."""
        if self.weights is None:
            return int(np.count_nonzero(mask))
        w = self.weights[0 if row in ("F", "B") else 1]
        return w @ mask.astype(float)

    def codes(self, row, w, blind, ref, value, var):
        return self.z[f"var_{row}"][:, w, blind, ref, value, var]

    def kept(self, row, w, blind, var):
        if var in (2, 3):
            return self.z[f"nkc_{row}"][:, w, blind]
        nk = self.z[f"nk_{row}"]
        return nk[:, w, blind, 0] if row in ("F", "P") else nk[:, w, blind, 0, 0]

    def in_class(self, row, w, blind, var, cls, n_post=400):
        n = self.kept(row, w, blind, var)
        if cls == "all":
            return np.ones(len(n), dtype=bool)
        if cls == "small":
            return n < n_post
        if cls == "mid":
            return (n >= n_post) & (n < 2000)
        if cls == "big":
            return n >= 2000
        full = n >= n_post
        if cls == "full":
            return full
        if cls not in ("box", "pool"):
            raise UnknownKeyError(cls)
        from_pool = self.per_case("pool", row)[:, w, 1 if row == "B" else 0, 0].astype(bool)
        return full & (from_pool if cls == "pool" else ~from_pool)

    def shares(self, w, first, main, ref, value, var, row, cls):
        """{"red", "yellow", "green", "n", "usable"}; first and main are the two blind indices."""
        blind = first if row[0] in "FP" else main
        key = (w, blind, ref, value, var, row, cls)
        if key in self.memo:
            return self.memo[key]
        if row == "M":
            a = self.shares(w, first, main, ref, value, var, "A", cls)
            b = self.shares(w, first, main, ref, value, var, "B", cls)
            out = {s: (25.0 * a[s] + 2.0 * b[s]) / 27.0 for s in ("red", "yellow", "green", "usable")}
            out["n"] = a["n"]
        else:
            kind = row[0]
            judged = np.ones(self.nf if kind in "FB" else self.na, dtype=bool)
            if kind == "B":
                judged = self.no_chain.copy()
            if len(row) == 2:
                judged = judged & ((self.gap if kind == "F" else self.gap_p) == int(row[1]))
            code = self.codes(kind, w, blind, ref, value, var)
            mine = judged & self.in_class(kind, w, blind, var, cls)
            n = self.total(kind, mine & (code >= 0))
            out = {name: ratio_or_nan(self.total(kind, mine & (code == c)), n)
                   for name, c in (("red", RED), ("yellow", YELLOW), ("green", GREEN))}
            out["n"] = n
            out["usable"] = ratio_or_nan(n, self.total(kind, judged))
        self.memo[key] = out
        return out


class Recount:
    """The value of any flat key of formats.md section 5."""

    def __init__(self, worlds):
        self.worlds = worlds                 # skeleton name -> Judged
        self.power_memo = {}

    # ---- helpers that turn words of a key into indices ---------------------------------

    def sk(self, name):
        if name not in self.worlds:
            raise UnknownKeyError(name)
        return self.worlds[name]

    @staticmethod
    def pick(names, name):
        if name not in names:
            raise UnknownKeyError(name)
        return list(names).index(name)

    def rv(self, text):
        ref, _, value = text.partition(":")
        return self.pick(REFS, ref), self.pick(VALUES, value)

    def setting(self, name):
        if name not in SETS:
            raise UnknownKeyError(name)
        return SETS[name]

    @staticmethod
    def reading(name):
        if name not in READINGS:
            raise UnknownKeyError(name)
        ref, first, main = READINGS[name]
        return ref, VALUES.index(first), VALUES.index(main)

    # ---- dispatch ----------------------------------------------------------------------

    def value(self, key):
        p = key.split("|")
        try:
            if p[0] in SKELETONS:
                if p[1] == "cases":
                    return self.cases(p[0], p[2])
                if p[1] == "judged":
                    return self.judged(p[0], p[2])
                if p[1] == "unpaired" and len(p) == 2:
                    return selection(self.sk(p[0]))["unpaired"]
                if len(p) == 8:
                    return self.share(*p)
                if len(p) == 6:
                    return self.table(*p)
                raise UnknownKeyError(key)
            if p[0] == "d":
                return self.difference(p[1:])
            if p[0] in ("published", "knownothing"):
                return self.published(p[0], p[1])
            found = {"PF": self.pf, "PFany": self.pf_any, "PM": self.pm, "Ptable": self.p_table,
                     "dep": self.dep, "range": self.range_, "X": self.arm_x, "rt": self.rt,
                     "power": self.power, "need": self.need, "needM": self.need_m,
                     "fdist": self.fdist, "linearity": self.linearity}
            if p[0] not in found:
                raise UnknownKeyError(key)
            return found[p[0]](*p[1:])
        except (IndexError, TypeError) as error:
            raise UnknownKeyError(key) from error

    # ---- counts ------------------------------------------------------------------------

    def cases(self, s, kind):
        number = self.pick(["0", "1", "2", "3"], kind)
        return int(sum(1 for k in self.sk(s).labels["kind"].tolist() if k == number))

    def judged(self, s, row):
        j = self.sk(s)
        counts = {"F": j.nf, "A": j.na, "B": int(j.no_chain.sum()), "P": j.na}
        if row not in counts:
            raise UnknownKeyError(row)
        return counts[row]

    # ---- shares, differences, table ----------------------------------------------------

    def share(self, s, world, setting, rv, var, row, cls, stat):
        first, main = self.setting(setting)
        ref, value = self.rv(rv)
        if row not in ROWS or cls not in CLASSES or stat not in ("red", "yellow", "green", "n",
                                                                "usable"):
            raise UnknownKeyError(row)
        return self.sk(s).shares(self.pick(WORLDS, world), first, main, ref, value,
                                 self.pick(VARIANTS, var), row, cls)[stat]

    def difference(self, p):
        if p[0] == "W1":
            _, *rest = p
            return self.value("|".join(rest)) - self.value("|".join([rest[0], "W1", *rest[2:]]))
        if p[0] == "FP":
            _, s, world, setting, rv, var, g, stat = p
            g = "" if g == "all" else str(self.pick("0123", g))
            return (self.share(s, world, setting, rv, var, "F" + g, "full", stat)
                    - self.share(s, world, setting, rv, var, "P" + g, "full", stat))
        if p[0] == "PA":
            _, s, world, setting, rv, var, stat = p
            plain_all = rv.partition(":")[0] + ":all"      # "minus A at ..., value `all`"
            return (self.share(s, world, setting, rv, var, "P", "full", stat)
                    - self.share(s, world, setting, plain_all, var, "A", "full", stat))
        raise UnknownKeyError(p[0])

    @staticmethod
    def table_statistic(name, r_f, g_f, g_m, r_m):
        if name == "acc":
            return ratio_or_nan(2 * r_f + 27 * g_m, 2 * (r_f + g_f) + 27 * (g_m + r_m))
        if name == "bacc":
            return 0.5 * (ratio_or_nan(r_f, r_f + g_f) + ratio_or_nan(g_m, g_m + r_m))
        if name == "acc_strict":
            return (2 * r_f + 27 * g_m) / 29
        if name == "bacc_strict":
            return 0.5 * (r_f + g_m)
        raise UnknownKeyError(name)

    def table(self, s, world, setting, rd, var, name):
        first, main = self.setting(setting)
        ref, value_f, value_m = self.reading(rd)
        w, v = self.pick(WORLDS, world), self.pick(VARIANTS, var)
        f = self.sk(s).shares(w, first, main, ref, value_f, v, "F", "full")
        m = self.sk(s).shares(w, first, main, ref, value_m, v, "M", "full")
        return self.table_statistic(name, f["red"], f["green"], m["green"], m["red"])

    def published(self, who, name):
        if who == "published":                 # 2 red of 2; 1 red, 8 yellow, 18 green of 27
            return self.table_statistic(name, 1.0, 0.0, 18.0 / 27.0, 1.0 / 27.0)
        if name == "acc":
            return 19.0 / 21.0                 # "`knownothing|acc` 19/21"
        raise UnknownKeyError(name)

    # ---- probabilities -----------------------------------------------------------------

    def pf(self, s, world, rd, var):
        ref, value, _ = self.reading(rd)
        w, v = self.pick(WORLDS, world), self.pick(VARIANTS, var)
        one = self.sk(s).shares(w, *SETS["K"], ref, value, v, "F1", "full")["red"]
        two = self.sk(s).shares(w, *SETS["A"], ref, value, v, "F3", "full")["red"]
        return one * two

    def pf_any(self, s, world, setting, rd, var):
        ref, value, _ = self.reading(rd)
        return self.sk(s).shares(self.pick(WORLDS, world), *self.setting(setting), ref, value,
                                 self.pick(VARIANTS, var), "F", "full")["red"] ** 2

    def pm(self, s, world, blind, rv, var):
        main = self.pick(["1d", "2d"], blind)
        ref, value = self.rv(rv)
        w, v = self.pick(WORLDS, world), self.pick(VARIANTS, var)
        a, b = (self.sk(s).shares(w, 0, main, ref, value, v, row, "full") for row in "AB")
        return pm_probability(*[[x[c] for c in ("red", "yellow", "green")] for x in (a, b)])

    def p_table(self, s, world, rd, var):
        ref, _, value_m = self.reading(rd)
        return (self.pf(s, world, rd, var)
                * self.pm(s, world, "2d", f"{REFS[ref]}:{VALUES[value_m]}", var))

    def dep(self, s, world, rd):
        j, w = self.sk(s), self.pick(WORLDS, world)
        ref, value_f, value_m = self.reading(rd)
        f, b = j.codes("F", w, 0, ref, value_f, 0), j.codes("B", w, 1, ref, value_m, 0)
        both = (j.no_chain & (f >= 0) & (b >= 0) & j.in_class("F", w, 0, 0, "full")
                & j.in_class("B", w, 1, 0, "full"))
        n = j.total("F", both)
        return (ratio_or_nan(j.total("F", both & (f == RED) & (b == GREEN)), n)
                - ratio_or_nan(j.total("F", both & (f == RED)), n)
                * ratio_or_nan(j.total("F", both & (b == GREEN)), n))

    # ---- ranges over the grid ----------------------------------------------------------

    def range_(self, s, world, row, name, stat):
        if (row, name) not in (("F", "red"), ("M", "green"), ("M", "red")):
            raise UnknownKeyError(row)
        found = self.grid_shares(self.sk(s), self.pick(WORLDS, world), row)[name]
        if stat == "count":
            return len(found)
        return float({"min": np.min, "median": np.median, "max": np.max}[stat](found)) if found \
            else math.nan

    @staticmethod
    def grid_shares(j, w, row):
        key = ("grid", w, row)
        if key in j.memo:
            return j.memo[key]
        out = {"red": [], "green": []}

        def one(kind, flat, kept):
            code = j.z[f"grid_{kind}"][:, w, flat]
            good = (code >= 0) & kept
            n = int(good.sum())
            return n, *(ratio_or_nan(int((good & (code == c)).sum()), n) for c in (RED, GREEN))

        for flat in range(384 if row == "F" else 768):
            if row == "F":
                blind, _, win, pre, _, _ = np.unravel_index(flat, GRID_FIRST)
                full = j.z["nk_F"][:, w, blind, pre] >= WINDOWS[win][1]
                n, red, green = one("F", flat, full)
                if n < 100:
                    continue
            else:
                blind, _, win, pre, _, period, _ = np.unravel_index(flat, GRID_MAIN)
                n_post = WINDOWS[win][1]
                n_a, r_a, g_a = one("A", flat, j.z["nk_A"][:, w, blind, pre, period] >= n_post)
                n_b, r_b, g_b = one("B", flat, j.z["nk_B"][:, w, blind, pre, period] >= n_post)
                if n_a < 100 or n_b < 30:
                    continue
                red, green = (25 * r_a + 2 * r_b) / 27, (25 * g_a + 2 * g_b) / 27
            out["red"].append(red)
            out["green"].append(green)
        j.memo[key] = out
        return out

    # ---- arm X -------------------------------------------------------------------------

    def arm_x(self, way, s, world, rd, row, name):
        j, w = self.sk(s), self.pick(WORLDS, world)
        ref, value_f, value_m = self.reading(rd)
        wanted = {("kind", "F", "red"): (RED, "any"), ("kind", "M", "green"): (GREEN, "any"),
                  ("unkind", "F", "red"): (RED, "every"), ("unkind", "M", "green"): (GREEN, "every"),
                  ("unkind", "M", "red"): (RED, "any")}
        if (way, row, name) not in wanted:
            raise UnknownKeyError(name)
        code, how = wanted[(way, row, name)]

        def one(kind, value):
            c = j.z[f"var_{kind}"][:, w, :, ref, value, 0]          # case x four blinds
            has = (c >= 0).any(axis=1)
            hit = (c == code).any(axis=1) if how == "any" else ((c == code) | (c < 0)).all(axis=1)
            return ratio_or_nan(j.total(kind, has & hit), j.total(kind, has))

        if row == "F":
            return one("F", value_f)
        return (25 * one("A", value_m) + 2 * one("B", value_m)) / 27

    # ---- real time ---------------------------------------------------------------------

    def rt(self, s, rule_or_world, *rest):
        j = self.sk(s)
        if rule_or_world == "ratio":
            days = RT_TIMES[self.pick(["0", "1", "2"], rest[0])]     # amendment 1, item 7
            kind, t2 = j.labels["kind"], j.labels["t2"]
            later = np.isin(kind, (KIND_F, KIND_CHAIN)) & (np.nan_to_num(t2, nan=-1.0) > days)
            return ratio_or_nan(int((kind == KIND_A).sum()), int(later.sum()))
        w = self.pick(WORLDS, rule_or_world)
        rule = rest[0]
        if len(rule) != 8 or rule[0] + rule[2] + rule[4] + rule[6] != "btmv":
            raise UnknownKeyError(rule)
        blind, when, margin, value = (int(rule[i]) for i in (1, 3, 5, 7))
        flat = int(np.ravel_multi_index((blind, when, margin, value), (2, 3, 2, 2)))

        def count(kind):
            code = j.z[f"rt_{kind}"][:, w, flat]
            good = (code >= 0) & (j.z[f"rtk_{kind}"][:, w, blind, when] >= 400)
            return tuple(j.total(kind, good & c) for c in
                         (np.ones(len(code), dtype=bool), code == RED, code == YELLOW))

        (n_f, x_f, y_f), (n_m, x_m, y_m) = count("F"), count("A")
        what = tuple(rest[1:])
        table = {("F", "red"): lambda: ratio_or_nan(x_f, n_f), ("F", "n"): lambda: n_f,
                 ("M", "red"): lambda: ratio_or_nan(x_m, n_m), ("M", "n"): lambda: n_m,
                 ("psi",): lambda: ((x_f + 0.5) * (n_m - x_m + 0.5)
                                    / ((n_f - x_f + 0.5) * (x_m + 0.5))),
                 ("coloured", "F"): lambda: ratio_or_nan(n_f - y_f, n_f),
                 ("coloured", "M"): lambda: ratio_or_nan(n_m - y_m, n_m)}
        if what not in table:
            raise UnknownKeyError(str(what))
        return table[what]()

    # ---- sizes of a future test ----------------------------------------------------------

    def rejects_from(self, k, psi, n, t_max):
        """For every total t: the smallest x whose upper tail is at most 0.025 (n + 1 if none)."""
        key = ("reject", k, psi, n)
        if key in self.power_memo and len(self.power_memo[key]) > t_max:
            return self.power_memo[key]
        big = k * n
        x = np.arange(n + 1)
        left = gammaln(n + 1) - gammaln(x + 1) - gammaln(n - x + 1) + x * math.log(psi)
        out = np.full(t_max + 1, n + 1)
        for t in range(t_max + 1):
            can = x[(x <= t) & (t - x <= big)]
            y = t - can
            logs = left[can] + gammaln(big + 1) - gammaln(y + 1) - gammaln(big - y + 1)
            weight = np.exp(logs - logs.max())
            tail = np.cumsum(weight[::-1])[::-1] / weight.sum()
            small = np.flatnonzero(tail <= 0.025)
            if len(small):
                out[t] = can[small[0]]
        self.power_memo[key] = out
        return out

    def power(self, k, psi, h, f, n):
        kk, nn = int(k), int(n)
        if (k not in ("19", "30") or psi not in [str(x) for x in PSI0] or h not in POWER_H
                or f not in POWER_F or nn not in POWER_N):
            raise UnknownKeyError(f"power {k} {psi} {h} {f} {n}")
        key = (k, psi, h, f, n)
        if key in self.power_memo:
            return self.power_memo[key]
        false_alarm, true_red = float(f), float(h)
        low = int(binom.ppf(1e-10, kk * nn, false_alarm))
        high = int(binom.ppf(1.0 - 1e-10, kk * nn, false_alarm))
        y = np.arange(low, high + 1)
        least = self.rejects_from(kk, float(psi), nn,
                                  nn + int(binom.ppf(1.0 - 1e-10, kk * nn, 0.2)))
        p_y = binom.pmf(y, kk * nn, false_alarm)
        total = 0.0
        for x in range(nn + 1):
            total += float(binom.pmf(x, nn, true_red)) * float(p_y[x >= least[x + y]].sum())
        self.power_memo[key] = total
        return total

    def need(self, k, psi, h, f):
        for n in POWER_N:
            if self.power(k, psi, h, f, str(n)) >= 0.80:
                return n
        return 0

    def need_m(self, g1, g0):
        if g1 not in NEED_G1 or g0 not in NEED_G0:
            raise UnknownKeyError(g1)
        for n in range(1, 501):
            x = np.arange(n + 1)
            tail = binom.sf(x - 1, n, float(g0))           # P(X >= x)
            ok = np.flatnonzero(tail <= 0.025)
            if len(ok) and binom.sf(ok[0] - 1, n, NEED_G1[g1]) >= 0.80:
                return n
        return 0

    # ---- noise alone, and the linearity check ---------------------------------------------

    def fdist(self, s, setting, name):
        j = self.sk(s)
        blind = self.setting(setting)[0]
        code = j.codes("F", 0, blind, 0, 0, 0)
        rows = np.flatnonzero((code >= 0) & j.in_class("F", 0, blind, 0, "pool"))
        if name not in ("red", "green"):
            raise UnknownKeyError(name)
        if len(rows) == 0:
            return math.nan
        total = 0.0
        for i in rows:
            d1 = 2 * int(j.per_case("refn", "F")[i, 0, 0])
            d2 = 2 * int(j.z["fn_F"][i, 0, blind])
            total += (f_distribution.cdf(0.9, d1, d2) if name == "red"
                      else f_distribution.sf(1.1, d1, d2))
        return float(total / len(rows))

    def linearity(self, s, world, name):
        j, w = self.sk(s), self.pick(WORLDS, world)
        if name != "removed":
            raise UnknownKeyError(name)
        having = gone = 0
        for row, blind in (("F", 0), ("A", 1)):
            had = (j.codes(row, w, blind, 0, 0, 0) >= 0) & j.in_class(row, w, blind, 0, "full")
            having = having + j.total(row, had)
            gone = gone + j.total(row, had & (j.codes(row, w, blind, 0, 0, 1) < 0))
        return ratio_or_nan(gone, having)


def selection(j):
    """Which cases are judged, found again from the labels (formats.md section 3)."""
    lab = j.labels
    order = np.lexsort((lab["case"], lab["batch"]))
    kind, m1 = lab["kind"][order], lab["m1"][order]
    f_cases = [i for i in range(len(kind)) if kind[i] in (KIND_F, KIND_CHAIN)][:j.most]
    waiting = {}
    for i in range(len(kind)):
        if kind[i] == KIND_A:
            waiting.setdefault(round(10 * float(m1[i])), []).append(i)
    a_cases, partner, unpaired = [], [], 0
    for place, i in enumerate(f_cases):
        if place % 5 in (0, 1):
            line = waiting.get(round(10 * float(m1[i])), [])
            if line:
                a_cases.append(line.pop(0))
                partner.append(place)
            else:
                unpaired += 1
    at = order[np.array(f_cases + a_cases, dtype=int)]
    where = np.concatenate([j.f, j.a])
    same = len(at) == len(where) and all(
        np.array_equal(lab[name][at], j.z[name][where], equal_nan=name in ("m1", "t2", "m2"))
        for name in ("batch", "case", "kind", "m1", "t2", "m2")) and partner == j.partner.tolist()
    return {"unpaired": unpaired, "judged_cases_follow_the_rule": bool(same)}


def default_keys(skeletons, every_rv):
    """The keys written when no list is given.

    formats.md section 5 taken whole is over three million keys (12 reference-and-value pairs x 13
    rows x 7 classes x ...). By default the shares, and their differences from W1, are limited to
    the pairs plan section 4 names: `all` under both references for F and P rows; those, `mean`,
    `median` and `max` under `text` and `maxg` under `program` for A, B and M rows. --all-rv writes
    all twelve for every row.
    """
    twelve = [f"{ref}:{value}" for ref in REFS for value in VALUES]
    of_first = twelve if every_rv else ["text:all", "program:all"]
    of_main = twelve if every_rv else ["text:all", "text:mean", "text:median", "text:max",
                                       "program:all", "program:maxg"]
    alls = ["text:all", "program:all"]
    for s in skeletons:
        for kind in ("0", "1", "2", "3"):
            yield f"{s}|cases|{kind}"
        for row in "FABP":
            yield f"{s}|judged|{row}"
        yield f"{s}|unpaired"
        for when in ("0", "1", "2"):
            yield f"rt|{s}|ratio|{when}"
        for setting in SETS:
            for name in ("red", "green"):
                yield f"fdist|{s}|{setting}|{name}"
        for w in WORLDS:
            for setting in SETS:
                for var in VARIANTS:
                    for row in ROWS:
                        for rv in of_first if row[0] in "FP" else of_main:
                            for cls in CLASSES:
                                head = f"{s}|{w}|{setting}|{rv}|{var}|{row}|{cls}"
                                for stat in ("red", "yellow", "green", "n", "usable"):
                                    yield f"{head}|{stat}"
                                if w != "W1":
                                    for stat in ("red", "yellow", "green"):
                                        yield f"d|W1|{head}|{stat}"
                    for rv in of_first:
                        for g in ("0", "1", "2", "3", "all"):
                            yield f"d|FP|{s}|{w}|{setting}|{rv}|{var}|{g}|red"
                    for rv in alls:
                        yield f"d|PA|{s}|{w}|{setting}|{rv}|{var}|red"
                    for rd in READINGS:
                        for name in ("acc", "bacc", "acc_strict", "bacc_strict"):
                            yield f"{s}|{w}|{setting}|{rd}|{var}|{name}"
                        yield f"PFany|{s}|{w}|{setting}|{rd}|{var}"
            for row, name in (("F", "red"), ("M", "green"), ("M", "red")):
                for stat in ("min", "median", "max", "count"):
                    yield f"range|{s}|{w}|{row}|{name}|{stat}"
            for rd in READINGS:
                yield f"dep|{s}|{w}|{rd}"
                for tail in ("kind|F|red", "kind|M|green", "unkind|F|red", "unkind|M|green",
                             "unkind|M|red"):
                    way, row, name = tail.split("|")
                    yield f"X|{way}|{s}|{w}|{rd}|{row}|{name}"
            yield f"linearity|{s}|{w}|removed"
            for flat in range(24):
                b, t, m, v = np.unravel_index(flat, (2, 3, 2, 2))
                for tail in ("F|red", "F|n", "M|red", "M|n", "psi", "coloured|F", "coloured|M"):
                    yield f"rt|{s}|{w}|b{b}t{t}m{m}v{v}|{tail}"
    yield from limit_keys(skeletons)
    for name in ("acc", "bacc", "acc_strict", "bacc_strict"):
        yield f"published|{name}"
    yield "knownothing|acc"
    for k in ("19", "30"):
        for psi in PSI0:
            for h in POWER_H:
                for f in POWER_F:
                    for n in POWER_N:
                        yield f"power|{k}|{psi}|{h}|{f}|{n}"
                    yield f"need|{k}|{psi}|{h}|{f}"
    for g1 in NEED_G1:
        for g0 in NEED_G0:
            yield f"needM|{g1}|{g0}"


def limit_keys(skeletons):
    """"a sample of keys": every PF, PM and Ptable."""
    for s in skeletons:
        for w in WORLDS:
            for var in VARIANTS:
                for rd in READINGS:
                    yield f"PF|{s}|{w}|{rd}|{var}"
                    yield f"Ptable|{s}|{w}|{rd}|{var}"
                for blind in ("1d", "2d"):
                    for ref in REFS:
                        for value in VALUES:
                            yield f"PM|{s}|{w}|{blind}|{ref}:{value}|{var}"


def plain(x):
    """A number JSON can hold; null for a share of nothing."""
    if isinstance(x, (int, np.integer)):
        return int(x)
    x = float(x)
    return x if math.isfinite(x) else None


def write_json(path, content):
    temporary = Path(str(path) + ".part")
    temporary.write_text(json.dumps(content, indent=1, allow_nan=False, default=plain) + "\n",
                         encoding="utf-8")
    temporary.replace(path)


def run_recount(args):
    start = time.process_time()
    names = [s for s in SKELETONS if (Path(args.work) / f"rows-{s}.npz").is_file()]
    if not names:
        raise FileNotFoundError(f"no rows-<skeleton>.npz in {args.work}")
    worlds = {s: Judged(args.work, s) for s in names}
    recount = Recount(worlds)
    wanted, large, unknown = None, {}, []
    for name in args.keys or []:
        if Path(name).suffix != ".npz":
            listed = json.loads(Path(name).read_text(encoding="utf-8"))
            listed = listed.get("flat", listed) if isinstance(listed, dict) else listed
            wanted = [*(wanted or []), *listed]                 # the names only
            continue
        with np.load(name, allow_pickle=False) as z:
            keys = z["key"]                                     # the names only
        values = np.full(len(keys), np.nan)
        for i, key in enumerate(keys.tolist()):
            try:
                values[i] = recount.value(key.decode("ascii"))
            except UnknownKeyError:
                unknown.append(key.decode("ascii"))
        target = Path(args.out).parent / f"recount-{Path(name).stem}.npz"
        np.savez_compressed(target, key=keys, value=values)
        large[target.name] = {"keys": len(keys), "sha256": sha(target)}
        print(f"{target.name}: {len(keys)} keys, {time.process_time() - start:.1f} s", flush=True)
    flat = {}
    for key in wanted if wanted is not None else default_keys(names, args.all_rv):
        try:
            flat[key] = plain(recount.value(key))
        except UnknownKeyError:
            unknown.append(key)
    print(f"{len(flat)} keys, {len(unknown)} not understood, "
          f"{time.process_time() - start:.1f} s", flush=True)

    # Limits with this program's own seed: "one multinomial draw of weights over its judged F
    # cases (total: their number), then one over its judged A cases"
    limits = {}
    undefined = {}
    for number, s in enumerate(names):
        j = worlds[s]
        rng = np.random.default_rng(np.random.SeedSequence([20270101, 112, 77001, number]))
        j.weights = (rng.multinomial(j.nf, np.full(j.nf, 1.0 / j.nf), size=1000).astype(float),
                     rng.multinomial(j.na, np.full(j.na, 1.0 / j.na), size=1000).astype(float))
        j.memo = {}
        for key in limit_keys([s]):
            draws = np.asarray(recount.value(key), dtype=float)
            good = draws[np.isfinite(draws)]
            if len(good) < len(draws):
                undefined[key] = int(len(draws) - len(good))
            limits[key] = ([float(x) for x in np.percentile(good, [2.5, 97.5])] if len(good)
                           else [None, None])
        j.weights, j.memo = None, {}
    paths = [Path(args.work) / f"{kind}-{s}.npz" for s in names for kind in ("rows", "labels")]
    out = {"synthetic": True, "stamp": stamp(start, args.plan), "study": study_stamp(paths),
           "large_lists": large, "selection": {s: selection(worlds[s]) for s in names},
           "keys_not_understood": unknown, "limits_seed": [20270101, 112, 77001, "world"],
           "resamples_without_a_value": undefined, "flat": flat, "limits": limits}
    write_json(args.out, out)
    print(f"{len(limits)} limits, {time.process_time() - start:.1f} s; selection "
          f"{out['selection']}", flush=True)


# ========================================================================================
# SELF-TEST
# ========================================================================================

def selftest():
    """The two forms of a sample's b against each other, and a few values known by hand."""
    rng = np.random.default_rng(1)
    k = np.floor(10 * (0.95 + rng.exponential(1 / math.log(10), 3000)) + 0.5).astype(np.int64)
    k[1000:2000:3] += 12                                      # a stretch that is not linear
    tried = refused = 0
    for width in (50, 90, 250, 400):
        slices = [(s, s + width) for s in range(0, len(k) - width, 37)]
        for margin in MARGINS:
            for check in (False, True):
                many = slices_b(k, slices, margin, check)
                for (s, e), b in zip(slices, many, strict=True):
                    one, reason = sample_b(k[s:e], margin, check)
                    refused += reason == NOT_LINEAR
                    tried += 1
                    if (one is None) != math.isnan(b) or (one is not None and abs(one - b) > 1e-12):
                        raise AssertionError((width, margin, check, s, one, b))
    if refused == 0:
        raise AssertionError("the linearity check refused nothing, so it was not tried")
    print(f"{tried} samples by both forms agree; {refused} were not linear")
    whole, _ = sample_b(k[:1000], 2, False)
    print(f"b of 1,000 magnitudes of b = 1: {whole:.3f}")
    # enumeration of P_M against drawn tables
    a, b = (0.02, 0.28, 0.70), (0.10, 0.40, 0.50)
    exact = pm_probability(a, b)
    ra, rb = rng.multinomial(25, a, 400000), rng.multinomial(2, b, 400000)
    got = np.mean((ra[:, 2] + rb[:, 2] >= 18) & (ra[:, 0] + rb[:, 0] <= 1))
    z = (got - exact) / math.sqrt(exact * (1 - exact) / 400000)
    print(f"P_M {exact:.6f}, drawn {got:.6f}, z {z:.2f}")
    if abs(z) > 4:
        raise AssertionError("P_M")
    # the noncentral tail against scipy's own distribution
    from scipy.stats import nchypergeom_fisher
    r = Recount({})
    for n, psi in ((7, 3.0), (20, 1.0)):
        least = r.rejects_from(19, psi, n, 60)
        for t in range(1, 61):
            for x in range(max(0, t - 19 * n), min(n, t) + 1):
                tail = nchypergeom_fisher.sf(x - 1, 20 * n, n, t, psi)
                if (tail <= 0.025) != (x >= least[t]) and abs(tail - 0.025) > 1e-9:
                    raise AssertionError((n, psi, t, x, tail, least[t]))
    print("critical values agree with scipy's noncentral hypergeometric distribution")


def main():
    parser = argparse.ArgumentParser(description="Slow reference of the SYNTHETIC study "
                                                 "_traffic-light-null (marks K1, K5, K8).")
    sub = parser.add_subparsers(dest="command", required=True)
    k1 = sub.add_parser("k1", help="marks K1 and K8 on stored cases")
    k1.add_argument("--file", nargs="+", required=True)
    k1.add_argument("--out", required=True)
    k1.add_argument("--plan", help="plan.md, for the stamp (default: beside this file)")
    re = sub.add_parser("recount", help="mark K5 from the rows files")
    re.add_argument("--work", required=True)
    re.add_argument("--out", required=True)
    re.add_argument("--keys", nargs="+", help="files whose flat key NAMES are to be recomputed")
    re.add_argument("--all-rv", action="store_true", help="all twelve reference-and-value pairs")
    re.add_argument("--plan", help="plan.md, for the stamp (default: beside this file)")
    sub.add_parser("selftest")
    args = parser.parse_args()
    warnings.simplefilter("error", RuntimeWarning)
    warnings.filterwarnings("ignore", message="All-NaN slice")
    if args.command == "k1":
        run_k1(args)
    elif args.command == "recount":
        run_recount(args)
    else:
        selftest()
    return 0


if __name__ == "__main__":
    sys.exit(main())

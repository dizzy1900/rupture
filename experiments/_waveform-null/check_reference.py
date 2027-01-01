"""SYNTHETIC study "_waveform-null": the slow, independent reference program.

Written from plan.md and formats.md alone. Plain and slow on purpose. numpy and scipy only.

    check_reference.py k1 K1_CASES.npz OUT.json                  mark K1
    check_reference.py recount CASES.npz EVIDENCE.json OUT.json  marks K6 and K7
    check_reference.py selftest

Lines in quotation marks inside comments are the plan's (or formats.md's) own words.
"""

import itertools
import json
import math
import os
import sys
import tempfile
import zipfile
from fractions import Fraction

os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
from scipy.special import gammaln
from scipy.stats import binom, hypergeom, nchypergeom_fisher

# ----------------------------------------------------------------------------------------
# Names (formats.md, "Names")
# ----------------------------------------------------------------------------------------
CELLS = ["GA-0", "GA-35", "GA-71", "GB-0", "GB-35", "GB-50", "GB-71", "GC-0", "GC-35", "GC-71",
         "PG-0", "PG-35", "PG-50", "PG-71", "CR78-0", "CR78-35", "CR78-71"]  # numbered 0 to 16
OTHER, FORESHOCK, EARLY = 0, 1, 2
ARMED_INDICES = ["Qs", "n2", "n3", "nrec"]  # "All arms for Qs, n2, n3, nrec"
PLAIN_INDICES = ["Qs_abs", "Qs_11", "Qs_58", "Qs_med", "Qs_all", "negM1", "Qs_cat", "Qs_H"]
ARMS = ["plain", "Mge", "Mlt", "Mmatch", "K"]

WINDOW = 2700            # seconds: "every event in (0, 2,700 s] enters"
TEN_DAYS = 864000.0      # seconds


# ========================================================================================
# PART 1. MARK K1: labels and indices of one case, by the direct form of plan section 3
# ========================================================================================

def F(x):
    """"F(x) = log10(x) - 3.5 log10(x + 0.43) for x > 0"."""
    return np.log10(x) - 3.5 * np.log10(x + 0.43)


# "Its maximum F_max (about 0.007) is at x = 0.172." Setting F' = 0 gives x + 0.43 = 3.5 x,
# so x = 0.172 exactly.
F_MAX = float(F(0.172))


def label_of(t, mag, dist, m1, world_has_no_places):
    """Plan section 2, "Labels"."""
    follower = mag >= m1 + 0.05                       # "magnitude at least M1 + 0.05"
    # "inside (0, 2,700 s], at any distance"
    if np.any(follower & (t > 0) & (t <= WINDOW)):
        return EARLY
    late = follower & (t > WINDOW) & (t <= TEN_DAYS)  # "in (2,700 s, 10 days]"
    if world_has_no_places:                           # PG: "every event counts as within 50 km"
        near = np.ones(len(t), dtype=bool)
    else:
        if np.any(late & np.isnan(dist)):
            raise ValueError("an event as large as the first earthquake has no distance")
        near = dist <= 50.0                           # "within 50 km" (a NaN compares false)
    return FORESHOCK if np.any(late & near) else OTHER


class Envelope:
    """The envelope of one case for one tau, WITHOUT the noise floor, at T = 1, 2, ..., 2700.

    Arrays are indexed by T - 1. `a` and `T_arrive` are the events that enter.
    """

    def __init__(self, a, T_arrive, tau):
        # F at every whole-second lag 1..2700. h_i(T) needs F((T - T_i)/tau) at whole lags only,
        # so this table holds exactly the numbers the formula asks for.
        lag = np.arange(1, WINDOW + 1, dtype=np.float64)
        f = F(lag / tau)
        self.h0 = f.copy()                            # "h_0(T) = F(T/tau_M)"
        # "g_0(T) = F_max for T <= 0.172 tau_M and h_0(T) after"
        self.g0 = np.where(lag <= 0.172 * tau, F_MAX, self.h0)
        # max_i h_i(T): EVERY event, at EVERY later second, one event after another.
        # "h_i(T) = a_i + F((T - T_i)/tau_M) for T > T_i, and minus infinity at or before T_i"
        others = np.full(WINDOW, -np.inf)
        for a_i, T_i in zip(a.tolist(), T_arrive.tolist()):
            if T_i < WINDOW:                          # T = T_i + 1 sits at array place T_i
                np.maximum(others[T_i:], a_i + f[:WINDOW - T_i], out=others[T_i:])
        self.others = others
        self.a, self.T_arrive, self.tau = a, T_arrive, tau

    def level_above_noise(self, m, rule):
        """L. "MIN: the smallest e(T) for T from ceil(10 tau_M) to 2,700, plus m.
        MED: the median of e(T) for T from 1,351 to 2,700, plus m." """
        e = np.maximum(-m, np.maximum(self.h0, self.others))
        if rule == "MIN":
            first = math.ceil(10 * self.tau)
            return float(np.min(e[first - 1:])) + m
        return float(np.median(e[1351 - 1:])) + m

    def count_peaks(self, m, rule):
        """"A candidate is an event with a_i > -2." ALL: every candidate counts. VIS: "it counts
        if a_i + F_max is at least 0.3 above the level when it arrives, max(-m, g_0(T_i), max
        over j with T_j < T_i of h_j(T_i))". """
        n = 0
        for a_i, T_i in zip(self.a.tolist(), self.T_arrive.tolist()):
            if not a_i > -2:
                continue
            # self.others at T_i holds only events with T_j < T_i: the rest are minus infinity.
            level = max(-m, float(self.g0[T_i - 1]), float(self.others[T_i - 1]))
            if rule == "ALL" or a_i + F_MAX - level >= 0.3:
                n += 1
        return n

    def stand_in(self, m, plateau, peaks):
        """"Qs = n x 10^(-2 L) ... It is 0 when there is none." """
        n = self.count_peaks(m, peaks)
        return 0.0 if n == 0 else n * 10.0 ** (-2.0 * self.level_above_noise(m, plateau))


def indices_of(t_all, mag_all, m1):
    """Every index that k1_cases.npz holds, for one case."""
    early = (t_all > 0) & (t_all <= WINDOW)           # "Every event in (0, 2,700 s] enters"
    t = t_all[early]
    a = mag_all[early] - m1                           # "relative size a_i = M_i - M1"
    T_arrive = np.ceil(t).astype(np.int64)            # "T_i = ceil(t_i)"; the counts use t

    # nrec: "a_i >= -4.5 - 0.75 log10(t_i / 86,400)"
    recorded = a >= -4.5 - 0.75 * np.log10(t / 86400.0)

    e25 = Envelope(a, T_arrive, 25.0)
    e11 = Envelope(a, T_arrive, 11.0)
    e58 = Envelope(a, T_arrive, 58.0)
    # formats.md: "Qs with only the events that nrec counts entering the envelope, the peak rule
    # and the candidates" (the first earthquake itself stays).
    ecat = Envelope(a[recorded], T_arrive[recorded], 25.0)

    rel = 5.5                                         # "REL: m = 5.5 for every case"
    absolute = min(m1 - 1.0, 6.0)                     # "ABS: m = min(M1 - 1.0, 6.0)"
    return {
        "Qs": e25.stand_in(rel, "MIN", "VIS"),
        "Qs_abs": e25.stand_in(absolute, "MIN", "VIS"),
        "Qs_11": e11.stand_in(rel, "MIN", "VIS"),
        "Qs_58": e58.stand_in(rel, "MIN", "VIS"),
        "Qs_med": e25.stand_in(rel, "MED", "VIS"),
        "Qs_all": e25.stand_in(rel, "MIN", "ALL"),
        "Qs_cat": ecat.stand_in(rel, "MIN", "VIS"),
        "Qs_m50": e25.stand_in(5.0, "MIN", "VIS"),
        "Qs_m60": e25.stand_in(6.0, "MIN", "VIS"),
        "L": e25.level_above_noise(rel, "MIN"),
        "n2": int(np.sum(a > -2)),
        "n3": int(np.sum(a > -3)),
        "nrec": int(np.sum(recorded)),
        "negM1": -m1,
    }


EXACT = ["label", "n2", "n3", "nrec"]
CLOSE = ["Qs", "Qs_abs", "Qs_11", "Qs_58", "Qs_med", "Qs_all", "Qs_cat", "Qs_m50", "Qs_m60",
         "L", "negM1"]


def compare(name, stored, mine):
    """(difference, same?). Labels and counts exactly; the rest within 1e-9, relative.

    A Q-form value is 0 only when no peak counts, so a 0 must meet a 0: an allowance of 1e-12
    would hide a wrong count, because one peak at L = 6 gives Qs = 1e-12. L may be a rounding
    error away from 0 (a level at the floor), so L, and only L, also passes within 1e-12.
    """
    stored, mine = float(stored), float(mine)
    if math.isnan(stored):
        return math.inf, False
    if name in EXACT:
        return abs(stored - mine), stored == mine
    gap = abs(stored - mine)
    if gap == 0:
        return 0.0, True
    if name == "L" and gap <= 1e-12:
        return gap, True
    size = max(abs(stored), abs(mine))
    if stored == 0 or mine == 0:
        return math.inf, False
    return gap / size, gap / size <= 1e-9


class EventStream:
    """Reads one array of an .npz piece by piece, so that the whole file is never in memory."""

    def __init__(self, archive, name):
        self.file = archive.open(name + ".npy")
        version = np.lib.format.read_magic(self.file)
        read = (np.lib.format.read_array_header_1_0 if version == (1, 0)
                else np.lib.format.read_array_header_2_0)
        shape, fortran, self.dtype = read(self.file)
        if len(shape) != 1 or self.dtype.hasobject:
            raise ValueError(f"{name}: expected a plain one-dimensional array")
        self.length = shape[0]

    def take(self, n):
        want = n * self.dtype.itemsize
        raw = b""
        while len(raw) < want:
            piece = self.file.read(want - len(raw))
            if not piece:
                raise ValueError("the event arrays end too early")
            raw += piece
        return np.frombuffer(raw, dtype=self.dtype).astype(np.float64)


def run_k1(path, out_path):
    with np.load(path, allow_pickle=False) as z:
        per_case = {k: z[k] for k in ["cell", "case", "m1", "start", *EXACT, *CLOSE]}
    n_cases = len(per_case["m1"])
    start = per_case["start"].astype(np.int64)
    if len(start) != n_cases + 1 or start[0] != 0 or np.any(np.diff(start) < 0):
        raise ValueError("start must run from 0, one longer than the cases")

    worst = {name: 0.0 for name in EXACT + CLOSE}
    by_cell, mismatches, n_mismatch = {}, [], 0
    with zipfile.ZipFile(path) as archive:
        t_s, mag_s, dist_s = (EventStream(archive, k) for k in ("t", "mag", "dist_km"))
        if not t_s.length == mag_s.length == dist_s.length == start[-1]:
            raise ValueError("the event arrays and start disagree")
        for i in range(n_cases):
            n = int(start[i + 1] - start[i])
            t, mag, dist = t_s.take(n), mag_s.take(n), dist_s.take(n)
            if np.any(~(t > 0)) or np.any(t > TEN_DAYS) or np.any(np.isnan(mag)):
                raise ValueError(f"case row {i}: an event outside (0, 864,000] or without size")
            cell = CELLS[int(per_case["cell"][i])]
            m1 = float(per_case["m1"][i])
            mine = indices_of(t, mag, m1)
            mine["label"] = label_of(t, mag, dist, m1, cell.startswith("PG"))
            row = by_cell.setdefault(cell, {"cases": 0, "other": 0, "foreshock": 0, "early": 0,
                                            "mismatches": 0})
            row["cases"] += 1
            row[["other", "foreshock", "early"][mine["label"]]] += 1
            for name in EXACT + CLOSE:
                stored = float(per_case[name][i])
                difference, same = compare(name, stored, mine[name])
                worst[name] = max(worst[name], difference)
                if not same:
                    n_mismatch += 1
                    row["mismatches"] += 1
                    if len(mismatches) < 20:
                        mismatches.append({"cell": cell, "case": int(per_case["case"][i]),
                                           "index": name, "stored": stored,
                                           "recomputed": float(mine[name])})
    result = {
        "cases": n_cases, "by_cell": by_cell,
        "worst": worst,  # relative for L, negM1 and the Q-form; plain for labels and counts
        "mismatch_count": n_mismatch, "mismatches": mismatches,
        # Mark K1 asks for 20 foreshock cases and 20 others from each cell. Said, not judged.
        "cells_short_of_20_and_20": [c for c in CELLS if c not in by_cell
                                     or by_cell[c]["foreshock"] < 20 or by_cell[c]["other"] < 20],
        "passed": n_cases > 0 and n_mismatch == 0}
    write_json(out_path, result)
    return result


# ========================================================================================
# PART 2. MARK K6: the recount
# ========================================================================================

def chance_exactly(i, n, K, N):
    """Chance that exactly i of n drawn WITHOUT replacement from N are among K marked ones.

    The n draws can be ordered in binom(n, i) patterns of marked and unmarked. Each pattern has
    the same chance: marked draws K/N, (K-1)/(N-1), ..., then unmarked draws (N-K)/(N-i), ....
    So it is binom(n, i) times n simple ratios: no large numbers, nothing subtracted.
    A count that runs out passes through a factor 0. K may be an array.
    """
    K = np.asarray(K, dtype=np.float64)
    p = np.full(K.shape, float(math.comb(n, i)))
    for r in range(i):
        p = p * ((K - r) / (N - r))
    for r in range(n - i):
        p = p * ((N - K - r) / (N - i - r))
    return p


def chance_range(lo, hi, n, K, N):
    """Chance that between lo and hi (both included) of the n drawn are marked."""
    return sum((chance_exactly(i, n, K, N) for i in range(lo, hi + 1)),
               np.zeros(np.shape(K)))


def count_at_or_above(pool, v):
    s = np.sort(pool)
    return len(s) - np.searchsorted(s, v, side="left")


def count_at_or_below(pool, v):
    return np.searchsorted(np.sort(pool), v, side="right")


def split_chance(fore, others, n_f, hits, n_o, false_alarms):
    """Plan section 4, item 2 (and 3 and 4: the same with other numbers).

    n_f foreshock cases and n_o others are drawn without replacement. "The split is reached if
    some threshold flags at least `hits` of the n_f and at most `false_alarms` of the n_o."

    Derivation. Flagged is "at or above a threshold". To flag at least `hits`, the threshold may
    be no higher than the hits-th largest drawn foreshock value X, which is the j-th smallest
    with j = n_f - hits + 1 (second smallest for 10 of 11). A higher threshold flags fewer
    others, so X itself is the best one: reached <=> at most `false_alarms` of the n_o are >= X.
      P = sum over distinct foreshock values v of P(X = v) P(at most `false_alarms` are >= v).
      P(X <= v) = P(at least j of the n_f drawn are among the K_v at or below v) = C(K_v).
      P(X = v)  = C(K_v) - C(K_v-).
    For j = 2 and n_f = 11, C(K) is 1 minus the chances of 0 and of 1, which are
    binom(N-K, 11)/binom(N, 11) and K binom(N-K, 10)/binom(N, 11): the plan's formula.
    To lose no digits the difference is taken between whichever tails (C or 1 - C) are small.
    """
    N, M = len(fore), len(others)
    if N < n_f or M < n_o:
        return None
    j = n_f - hits + 1
    v = np.unique(fore)
    K = count_at_or_below(fore, v)
    K_before = np.concatenate([[0], K[:-1]])
    C, C_before = (chance_range(j, n_f, n_f, k, N) for k in (K, K_before))
    D, D_before = (chance_range(0, j - 1, n_f, k, N) for k in (K, K_before))  # D = 1 - C
    p_x = np.where(C <= 0.5, C - C_before, D_before - D)
    g = count_at_or_above(others, v)
    return float(np.sum(p_x * chance_range(0, false_alarms, n_o, g, M)))


def threshold_at(others, num, den):
    """"v* is the largest value in the others' pool whose at-or-above share exceeds f", with
    f = num/den, in whole numbers so that no rounding enters: count/M > num/den."""
    v = np.unique(others)
    exceeds = count_at_or_above(others, v) * den > num * len(others)
    return v[exceeds][-1]  # the smallest value has share 1, so there is always one


def fisher_parts(n_o, published_false_alarms):
    """formats.md: "for each number of hits k from 1 to 11, the largest number of false alarms c
    whose table has a one-sided Fisher p, hypergeom.sf(k - 1, 11 + n0, k + c, 11), at or below
    the published table's ... where there is one"."""
    limit = Fraction(0)

    def p(k, c):  # exact, in whole numbers: no rounding at the published table itself
        top = sum(math.comb(11, i) * math.comb(n_o, k + c - i)
                  for i in range(k, min(11, k + c) + 1))
        return Fraction(top, math.comb(11 + n_o, k + c))

    limit = p(10, published_false_alarms)
    parts = []
    for k in range(1, 12):
        good = [c for c in range(n_o + 1) if p(k, c) <= limit]
        if good:
            parts.append((k, max(good)))
    return parts


PARTS = {57: fisher_parts(57, 4), 64: fisher_parts(64, 7)}


def statistics(fore, others):
    """Every <stat> of formats.md for one cell, index and arm. None where it is not defined."""
    names = ["auc", "h57", "fa57", "h64", "fa64", "p57", "p64", "w57lo", "w57hi", "w64lo",
             "w64hi", "p57_10", "p57_9", "p64_10", "p64_9", "fixed57", "best57"]
    out = dict.fromkeys(names)
    if len(fore) == 0 or len(others) == 0:
        return out
    N, M = len(fore), len(others)

    # "P(F > O) + 1/2 P(F = O)": for each foreshock value, others below plus half the equal ones.
    below = M - count_at_or_above(others, fore)
    equal = count_at_or_below(others, fore) - below
    out["auc"] = float((np.sum(below) + 0.5 * np.sum(equal)) / (N * M))

    # Item 1: "flagged means above v*".
    for tag, num, den in (("57", 4, 57), ("64", 7, 64)):
        v_star = threshold_at(others, num, den)
        out["h" + tag] = float(np.sum(fore > v_star) / N)
        out["fa" + tag] = float(np.sum(others > v_star) / M)

    for n_o, c in ((57, 4), (64, 7)):
        tag = str(n_o)
        out["p" + tag] = split_chance(fore, others, 11, 10, n_o, c)          # item 2
        # Item 4: "10 cases with at least 9 flagged, and 9 with at least 8".
        out["p" + tag + "_10"] = split_chance(fore, others, 10, 9, n_o, c)
        out["p" + tag + "_9"] = split_chance(fore, others, 9, 8, n_o, c)
        # Item 3: the wider event happens if any part does, so its chance lies between the
        # largest part and the sum of the parts.
        parts = [split_chance(fore, others, 11, k, n_o, most) for k, most in PARTS[n_o]]
        if all(p is not None for p in parts):
            out["w" + tag + "lo"] = max(parts)
            out["w" + tag + "hi"] = min(1.0, sum(parts))

    # A threshold fixed beforehand flags K of N and g of M; the two draws are independent:
    # P = P(at least 10 of 11 among the K) P(at most 4 of 57 among the g).
    if N >= 11 and M >= 57:
        def both(K, g):
            return chance_range(10, 11, 11, K, N) * chance_range(0, 4, 57, g, M)
        v_star = threshold_at(others, 4, 57)
        out["fixed57"] = float(both(np.sum(fore > v_star), np.sum(others > v_star)))
        # Over all thresholds: between two foreshock values the upper end flags the same
        # foreshock cases and fewest others, so "at or above v", v a foreshock value, is enough.
        v = np.unique(fore)
        out["best57"] = float(np.max(both(count_at_or_above(fore, v),
                                          count_at_or_above(others, v))))
    return out


def arm_rows(arm, m1, case, label):
    """Row masks (foreshock pool, others' pool) for one arm, within one cell's indexed rows."""
    fore, others = label == FORESHOCK, label == OTHER
    if arm == "Mge":
        others = others & (m1 >= 6.45)   # formats.md: "others with M1 >= 6.45 only"
    elif arm == "Mlt":
        others = others & (m1 < 6.45)
    elif arm == "K":
        fore = fore | (label == EARLY)   # "label 2 joins the foreshock pool"
    elif arm == "Mmatch":
        # "r the smallest O_k / F_k over values with F_k > 0, keep the first floor(r F_k) others
        # of each value in order of case number". With r = O_r/F_r, floor(r F_k) is a whole
        # number division, free of rounding.
        magnitude = np.round(m1 * 10).astype(int)
        F_k = {k: int(np.sum(fore & (magnitude == k))) for k in np.unique(magnitude)}
        O_k = {k: int(np.sum(others & (magnitude == k))) for k in np.unique(magnitude)}
        ratios = [Fraction(O_k[k], F_k[k]) for k in F_k if F_k[k] > 0]
        r = min(ratios) if ratios else Fraction(0)
        kept = np.zeros(len(m1), dtype=bool)
        for k in F_k:
            places = np.flatnonzero(others & (magnitude == k))
            places = places[np.argsort(case[places], kind="stable")]
            kept[places[:math.floor(r * F_k[k])]] = True
        others = kept
    return fore, others


def power_known(n, h0, h1):
    """"k* is the smallest number of hits with P(Binomial(n, h0) >= k*) <= 0.025; if there is
    none, the power is 0." The power is then P(Binomial(n, h1) >= k*)."""
    if h0 >= 1:
        return 0.0
    for k in range(n + 1):
        if binom.sf(k - 1, n, h0) <= 0.025:
            return float(binom.sf(k - 1, n, h1))
    return 0.0


def rejected_tables(n, h0):
    """reject[x, y] for x hits of n and y flagged of 10 n: the conditional test that the odds
    ratio is at most psi0.

    Given t = x + y, and odds ratio psi, P(x | t) is proportional to
    binom(n, x) binom(10 n, t - x) psi^x. The p value is P(X >= x | t) at psi0."""
    n_o = 10 * n
    f = 7 / 64
    psi0 = (h0 / (1 - h0)) / (f / (1 - f))    # "psi0 = [h0/(1 - h0)] / [f/(1 - f)]"
    log_choose = lambda a, b: gammaln(a + 1) - gammaln(b + 1) - gammaln(a - b + 1)
    reject = np.zeros((n + 1, n_o + 1), dtype=bool)
    for t in range(n + n_o + 1):
        x = np.arange(max(0, t - n_o), min(n, t) + 1)
        logs = log_choose(n, x) + log_choose(n_o, t - x)
        if psi0 > 0:
            logs = logs + x * math.log(psi0)
        else:  # odds ratio 0: all the weight on the smallest x
            logs = np.where(x == x[0], 0.0, -np.inf)
        weight = np.exp(logs - np.max(logs))
        p_value = np.cumsum(weight[::-1])[::-1] / np.sum(weight)
        reject[x, t - x] = p_value <= 0.025
    return reject


def power_two(n, h0, h1, reject=None):
    """"Binomial(x; n, h1) Binomial(y; 10 n, 7/64) over the rejected tables"."""
    if h0 >= 1:
        return 0.0
    reject = rejected_tables(n, h0) if reject is None else reject
    chance = np.outer(binom.pmf(np.arange(n + 1), n, h1),
                      binom.pmf(np.arange(10 * n + 1), 10 * n, 7 / 64))
    return float(np.sum(chance[reject]))


TRUE_SHARES = {"0.909": 10 / 11, "0.587": 0.587, "0.5": 0.5, "0.3": 0.3}


def index_values(z, name, rows):
    """One index in the given rows; None if the whole index was dropped; never a part of it."""
    if name not in z:
        return None
    values = z[name][rows].astype(np.float64)
    if len(values) and np.all(np.isnan(values)):
        return None
    if np.any(np.isnan(values)):
        raise ValueError(f"{name}: NaN in a row with has_index")
    return values


def recount(z, evidence_flat):
    """The flat table from cases.npz (a mapping of arrays) and the evidence's h0."""
    flat = {}
    cell_of = z["cell"].astype(int)
    usable, rows_of = {}, {}
    for number, cell in enumerate(CELLS):
        in_cell = np.flatnonzero(cell_of == number)
        if len(in_cell) == 0:
            continue
        in_cell = in_cell[np.argsort(z["case"][in_cell], kind="stable")]  # case-number order
        if len(np.unique(z["case"][in_cell])) != len(in_cell):
            raise ValueError(f"{cell}: a case number occurs twice")
        label = z["label"][in_cell].astype(int)
        n, n_fore = len(in_cell), int(np.sum(label == FORESHOCK))
        flat[f"{cell}|cases"] = n
        flat[f"{cell}|foreshock"] = n_fore
        flat[f"{cell}|early"] = int(np.sum(label == EARLY))
        # "The share of a cell is foreshock cases over all cases."
        flat[f"{cell}|share"] = n_fore / n
        flat[f"{cell}|share_atleast"] = (
            int(np.sum(z["label_atleast"][in_cell].astype(int) == FORESHOCK)) / n)
        # K3: "its share is between 1 % and 15 %"; K4: "at least 300 foreshock cases".
        usable[cell] = 100 * n_fore >= n and 100 * n_fore <= 15 * n and n_fore >= 300

        # "the pools use only rows with has_index"
        rows = in_cell[z["has_index"][in_cell].astype(bool)]
        rows_of[cell] = rows
        m1, case, label = z["m1"][rows], z["case"][rows], z["label"][rows].astype(int)
        for name in ARMED_INDICES + PLAIN_INDICES:
            values = index_values(z, name, rows)
            if values is None:
                continue
            for arm in (ARMS if name in ARMED_INDICES else ["plain"]):
                fore, others = arm_rows(arm, m1, case, label)
                for stat, value in statistics(values[fore], values[others]).items():
                    flat[f"{cell}|{name}|{arm}|{stat}"] = value

    # Arm R. "the foreshock pool is the first n foreshock cases, in order of case number, of each
    # usable cell of GA, GB, GC and PG at that s, with n the smallest of their counts; the others
    # are those of one of these cells."
    for s in ("0", "35", "50", "71"):
        members = [w for w in ("GA", "GB", "GC", "PG") if usable.get(f"{w}-{s}", False)]
        for name in ARMED_INDICES:
            fore, others = {}, {}
            for world in members:
                rows = rows_of[f"{world}-{s}"]
                label = z["label"][rows].astype(int)
                values = index_values(z, name, rows)
                if values is not None:
                    fore[world], others[world] = values[label == FORESHOCK], values[label == OTHER]
            if not fore:
                continue
            n = min(len(v) for v in fore.values())
            pool = np.concatenate([v[:n] for v in fore.values()])
            for world in fore:
                flat[f"R-{s}|{name}|{world}|p57"] = split_chance(pool, others[world], 11, 10, 57, 4)
                flat[f"R-{s}|{name}|{world}|p64"] = split_chance(pool, others[world], 11, 10, 64, 7)

    # Powers, from the evidence file's h0.
    for key, h0 in evidence_flat.items():
        if not key.startswith("h0|"):
            continue
        _, name, s = key.split("|")
        for n in (8, 11, 20):
            reject = None if h0 is None or h0 >= 1 else rejected_tables(n, h0)
            for h1_name, h1 in TRUE_SHARES.items():
                base = f"power|{name}|{s}|{n}"
                flat[f"{base}|binom|{h1_name}"] = None if h0 is None else power_known(n, h0, h1)
                flat[f"{base}|two|{h1_name}"] = None if h0 is None else power_two(n, h0, h1, reject)
    return flat


# ========================================================================================
# PART 3. MARK K7: world PG in closed form
# ========================================================================================

PG_A, PG_B, PG_C, PG_P, PG_TOP = -2.09, 1.0, 0.018, 0.88, 8.5   # plan section 2, World PG
M1_GRID = np.round(np.arange(60, 75) / 10, 1)                   # "6.0, 6.1, ..., 7.4"


def pg_expected(m1):
    """Expected numbers at w = 1 for first earthquakes of magnitude m1, as
    {early: M >= M1 + 0.05 before 2,700 s; late: the same after; n2, n3: -2 (-3) < a < 0.05}.

    "events of magnitude at least M arrive at a rate 10^(a + b (M1 - M)) (t + c)^(-p) a day";
    "magnitudes with density proportional to 10^(-M) from the lower limit to 8.5, so that the
    expected number is the printed rate at the lower limit". So with lower limit M_low the number
    between x and y is  10^(a + b (M1 - M_low)) I (10^-x - 10^-y) / (10^-M_low - 10^-8.5),
    I the integral of (t + c)^(-p) over the time window in days.
    """
    def time_integral(u, v):
        q = 1 - PG_P
        return ((v + PG_C) ** q - (u + PG_C) ** q) / q

    def number(low, x, y, integral):
        share = (10.0 ** -x - 10.0 ** -y) / (10.0 ** -low - 10.0 ** -PG_TOP)
        return 10.0 ** (PG_A + PG_B * (m1 - low)) * integral * share

    first = time_integral(0.0, WINDOW / 86400.0)
    later = time_integral(WINDOW / 86400.0, 10.0)
    low = m1 - 6.0                                    # "M_low = M1 - 6.0"
    return {"early": number(low, m1 + 0.05, PG_TOP, first),
            "late": number(5.0, m1 + 0.05, PG_TOP, later),  # "at least 5.0 in (2,700 s, 10 days]"
            "n2": number(low, m1 - 2.0, m1 + 0.05, first),
            "n3": number(low, m1 - 3.0, m1 + 0.05, first)}


def split_infinite(at_or_below_f, at_or_above_g):
    """formats.md: "Sum_v [C(F(v)) - C(F(v-))] P(Binomial(57, G(v)) <= 4) with
    C(q) = 1 - (1 - q)^11 - 11 q (1 - q)^10". 1 - C is used where C is above one half."""
    def C(q):
        return sum(math.comb(11, i) * q ** i * (1 - q) ** (11 - i) for i in range(2, 12))

    def D(q):
        return (1 - q) ** 11 + 11 * q * (1 - q) ** 10

    q = np.clip(at_or_below_f, 0, 1)
    q0 = np.concatenate([[0.0], q[:-1]])
    p_x = np.where(C(q) <= 0.5, C(q) - C(q0), D(q0) - D(q))
    return float(np.sum(p_x * binom.cdf(4, 57, np.clip(at_or_above_g, 0, 1))))


def closed_form(s, name, top=4000):
    """Share, h57 and p57 in PG with scatter s, for n2 or n3, in an infinite pool.

    Given M1 and w the early and the late events are independent Poisson numbers, and a Poisson
    number splits into independent Poisson numbers by magnitude. So, given M1 and w:
      P(no early follower) = exp(-w early); P(no late follower) = exp(-w late);
      a case with no early follower has n ~ Poisson(w mu), mu counting only a < 0.05,
      whatever comes later.
    Hence, with E the average over M1 and w,
      share            = E[ exp(-w early) (1 - exp(-w late)) ]
      P(fore, n = v)   = E[ exp(-w early) (1 - exp(-w late)) Poisson(v; w mu) ]
      P(other, n = v)  = E[ exp(-w early) exp(-w late)       Poisson(v; w mu) ].
    "w = 10^(s Z) ... as it stands in PG". Z by the trapezium rule from -8 to 8, step 0.01.
    Counts above `top` are put at `top`.
    """
    prob_m1 = np.exp(-math.log(10) * M1_GRID)         # "proportional to exp(-beta M1)", b = 1
    prob_m1 /= prob_m1.sum()
    if s == 0:
        z, prob_z = np.array([0.0]), np.array([1.0])
    else:
        z = np.linspace(-8, 8, 1601)
        prob_z = np.exp(-z ** 2 / 2)
        prob_z /= prob_z.sum()
    w = 10.0 ** (s * z)
    counts = np.arange(top + 1, dtype=np.float64)
    log_factorial = gammaln(counts + 1)
    share = 0.0
    fore, other = np.zeros(top + 1), np.zeros(top + 1)
    for m1, p_m in zip(M1_GRID, prob_m1):
        e = pg_expected(float(m1))
        for w_j, p_z in zip(w, prob_z):
            quiet = p_m * p_z * math.exp(-w_j * e["early"])
            in_f = quiet * -math.expm1(-w_j * e["late"])
            in_o = quiet * math.exp(-w_j * e["late"])
            share += in_f
            lam = w_j * e[name]
            pmf = np.exp(counts * math.log(lam) - lam - log_factorial)
            pmf[top] += max(0.0, 1.0 - pmf.sum())     # everything above `top`
            fore += in_f * pmf
            other += in_o * pmf
    fore /= fore.sum()
    other /= other.sum()
    at_or_above = np.cumsum(other[::-1])[::-1]
    v_star = np.flatnonzero(at_or_above > 4 / 57)[-1]  # the same rule as in a finite pool
    return {"share": share, "h57": float(fore[v_star + 1:].sum()),
            "p57": split_infinite(np.cumsum(fore), at_or_above)}


def closed_keys():
    return {f"closed|PG-{s}|{name}|{stat}": value
            for s in ("0", "35", "50", "71") for name in ("n2", "n3")
            for stat, value in closed_form(int(s) / 100, name).items()}


# ========================================================================================
# Commands
# ========================================================================================

def write_json(path, value):
    with open(path, "w") as handle:
        json.dump(value, handle, indent=1, allow_nan=True)
        handle.write("\n")


def run_recount(cases_path, evidence_path, out_path):
    with open(evidence_path) as handle:
        evidence_flat = json.load(handle)["flat"]
    with np.load(cases_path, allow_pickle=False) as archive:
        z = {name: archive[name] for name in archive.files}
    flat = recount(z, evidence_flat)
    flat.update(closed_keys())
    write_json(out_path, flat)
    return flat


# ----------------------------------------------------------------------------------------
# selftest
# ----------------------------------------------------------------------------------------

def near(a, b, tolerance=1e-12):
    return abs(a - b) <= tolerance * max(1e-300, abs(a), abs(b))


def check(text, condition):
    if not condition:
        raise AssertionError("FAILED: " + text)
    print("ok  " + text)


def brute_indices(t, mag, m1, tau, m, plateau, peaks, only_recorded):
    """The plan's words once more, event by event and second by second, in plain Python."""
    def f(x):
        return math.log10(x) - 3.5 * math.log10(x + 0.43)
    ev = [(M - m1, math.ceil(x)) for x, M in zip(t, mag) if 0 < x <= 2700 and
          (not only_recorded or M - m1 >= -4.5 - 0.75 * math.log10(x / 86400))]
    def quake(a_i, T_i, T):
        return a_i + f((T - T_i) / tau) if T > T_i else -math.inf
    e = {T: max([-m, f(T / tau)] + [quake(a_i, T_i, T) for a_i, T_i in ev])
         for T in range(1, 2701)}
    if plateau == "MIN":
        L = min(e[T] for T in range(math.ceil(10 * tau), 2701)) + m
    else:
        s = sorted(e[T] for T in range(1351, 2701))
        L = (s[674] + s[675]) / 2 + m                 # 1,350 values: mean of the middle two
    n = 0
    for a_i, T_i in ev:
        if a_i > -2:
            g0 = f(0.172) if T_i <= 0.172 * tau else f(T_i / tau)
            level = max([-m, g0] + [quake(b, S, T_i) for b, S in ev if S < T_i])
            n += peaks == "ALL" or a_i + f(0.172) - level >= 0.3
    return (n * 10 ** (-2 * L) if n else 0.0), L


def selftest_k1():
    print("-- K1: labels and indices by hand")
    arr = lambda *v: np.array(v, dtype=np.float64)
    nan = math.nan
    L = lambda *a, pg=False: label_of(arr(*a[0]), arr(*a[1]), arr(*a[2]), a[3], pg)
    check("F_max = F(0.172) is about 0.007 and a maximum",
          0.0065 < F_MAX < 0.0075 and F_MAX > F(0.1719) and F_MAX > F(0.1721))
    check("no events: other", L([], [], [], 6.0) == OTHER)
    check("6.1 after M1 = 6.0 at 3,000 s and 49 km: foreshock case; at 51 km: other",
          L([3000], [6.1], [49], 6.0) == FORESHOCK and L([3000], [6.1], [51], 6.0) == OTHER)
    check("6.04 is not larger by 0.05: other", L([3000], [6.04], [1], 6.0) == OTHER)
    check("6.1 at exactly 2,700 s and 300 km: early; just after 2,700 s at 1 km: foreshock case",
          L([2700], [6.1], [300], 6.0) == EARLY and L([2700.001], [6.1], [1], 6.0) == FORESHOCK)
    check("early wins over a later follower", L([10, 9000], [6.2, 6.4], [1, 1], 6.0) == EARLY)
    check("PG: no distance counts as near; exactly 10 days is inside",
          L([864000], [6.1], [nan], 6.0, pg=True) == FORESHOCK)
    check("a small event without distance is no follower", L([50], [2.0], [nan], 6.0) == OTHER)

    # By hand, M1 = 6.0, tau = 25. The first earthquake alone falls all the time after 250 s, so
    # MIN is F(2700/25) = log10(108) - 3.5 log10(108.43) = -5.0897...; L = 5.5 - 5.0897 = 0.410.
    quiet = math.log10(108) - 3.5 * math.log10(108.43)
    x = indices_of(arr(), arr(), 6.0)
    check("empty case: L = 5.5 + F(108) = %.4f, every Q-form 0, every count 0" % (5.5 + quiet),
          near(x["L"], 5.5 + quiet) and abs(x["L"] - 0.410) < 0.001 and x["Qs"] == x["Qs_all"] == 0
          and x["n2"] == x["n3"] == x["nrec"] == 0 and x["negM1"] == -6.0)

    # One 5.0 (a = -1) at 100.3 s, T = 101: the level there is F(4.04) = -1.67, so it is seen.
    # At 2,700 s it is at -1 + F(103.96) = -6.05, below the first earthquake: L is unchanged.
    x = indices_of(arr(100.3), arr(5.0), 6.0)
    check("one visible peak: Qs = Qs_all = Qs_cat = 10^(-2 L), counts 1",
          near(x["Qs"], 10 ** (-2 * (5.5 + quiet)), 1e-10) and x["Qs"] == x["Qs_all"] == x["Qs_cat"]
          and x["n2"] == x["n3"] == x["nrec"] == 1)
    check("M1 = 6.0: ABS floor is 5.0, F(108) is below it, L = 0 and Qs_abs = Qs_m50 = 1",
          x["Qs_abs"] == x["Qs_m50"] == 1.0)
    check("floor 6.0: L is 0.5 more, Qs_m60 = Qs / 10", near(x["Qs_m60"], x["Qs"] / 10, 1e-10))

    # a = -1.9 at 5.2 s: level F(6/25) = about 0; hidden. It still counts for ALL, n2, n3.
    # nrec there asks for -4.5 - 0.75 log10(5.2/86400) = -1.33: not recorded.
    x = indices_of(arr(5.2), arr(4.1), 6.0)
    check("one hidden peak: Qs = 0, Qs_all > 0, n2 = n3 = 1, nrec = 0",
          x["Qs"] == 0 and x["Qs_all"] > 0 and (x["n2"], x["n3"], x["nrec"]) == (1, 1, 0))

    # Two events in second 501: neither hides the other (both arrive at T = 501). In the next
    # second F(1/25) = -0.25 puts the first at -0.75, and a = -1.5 at T = 502 is hidden.
    both = indices_of(arr(500.2, 500.9), arr(5.5, 4.5), 6.0)
    apart = indices_of(arr(500.2, 501.1), arr(5.5, 4.5), 6.0)
    check("same second: 2 peaks; one second apart: 1 peak",
          near(both["Qs"] / both["Qs_all"], 1.0) and near(apart["Qs"] / apart["Qs_all"], 0.5))

    # a = -3.4 at 2,649.5 s, T = 2,650: level asked by nrec is -3.37, so it is not recorded. It
    # lifts the record after 2,650, so the smallest e lies near 2,650 and L rises a little.
    # A peak a = -1 at 100.3 s makes Qs positive. Qs_cat does not see the small event.
    x = indices_of(arr(100.3, 2649.5), arr(5.0, 2.6), 6.0)
    alone = indices_of(arr(100.3), arr(5.0), 6.0)
    low = 5.5 + float(F(2650 / 25))
    check("an unrecorded late event lifts L to 5.5 + F(106) but not Qs_cat",
          near(x["L"], low, 1e-10) and x["Qs_cat"] == alone["Qs"] and x["Qs"] < x["Qs_cat"]
          and x["nrec"] == 1)
    x = indices_of(arr(100.0, 200.0, 2700.5), arr(4.0, 3.0, 5.9), 6.0)
    check("a = -2 is not > -2, a = -3 is not > -3, and 2,700.5 s is outside",
          (x["n2"], x["n3"]) == (0, 1))

    rng = np.random.default_rng(1)
    for trial in range(3):
        n = 25
        t = np.sort(rng.uniform(0, 3000, n))
        mag = 6.3 + rng.uniform(-4.5, 0.0, n)
        x = indices_of(t, mag, 6.3)
        for name, args in {"Qs": (25, 5.5, "MIN", "VIS", False), "Qs_abs": (25, 5.3, "MIN", "VIS", False),
                           "Qs_11": (11, 5.5, "MIN", "VIS", False), "Qs_58": (58, 5.5, "MIN", "VIS", False),
                           "Qs_med": (25, 5.5, "MED", "VIS", False), "Qs_all": (25, 5.5, "MIN", "ALL", False),
                           "Qs_cat": (25, 5.5, "MIN", "VIS", True)}.items():
            q, plateau = brute_indices(t, mag, 6.3, *args)
            assert near(x[name], q, 1e-11), (name, x[name], q)
            assert name != "Qs" or near(x["L"], plateau, 1e-11)
    print("ok  3 random cases of 25 events: every Q-form equals a plain triple loop")

    # The command itself, on a small file, then with one stored value spoiled.
    with tempfile.TemporaryDirectory() as folder:
        cases = [(10, 6.3, arr(50, 400, 5000), arr(4.9, 5.2, 6.5), arr(nan, nan, nan)),
                 (0, 6.0, arr(), arr(), arr()),
                 (3, 6.1, arr(90.5, 2000), arr(6.2, 5.0), arr(80, 2))]
        store = {k: [] for k in ["cell", "case", "m1", "w", *EXACT, *CLOSE]}
        for i, (cell, m1, t, mag, dist) in enumerate(cases):
            row = indices_of(t, mag, m1)
            row.update(cell=cell, case=i, m1=m1, w=1.0,
                       label=label_of(t, mag, dist, m1, cell in (10, 11, 12, 13)))
            for k in store:
                store[k].append(row[k])
        arrays = {k: np.array(v) for k, v in store.items()}
        arrays["start"] = np.cumsum([0] + [len(c[2]) for c in cases])
        for k, j in (("t", 2), ("mag", 3), ("dist_km", 4)):
            arrays[k] = np.concatenate([c[j] for c in cases])
        for save in (np.savez, np.savez_compressed):
            save(folder + "/k.npz", **arrays)
            r = run_k1(folder + "/k.npz", folder + "/o.json")
            check("k1 command passes its own file (%s): labels %s"
                  % (save.__name__, arrays["label"].tolist()),
                  r["passed"] and arrays["label"].tolist() == [1, 0, 2])
        arrays["Qs"] = arrays["Qs"] * np.array([1 + 1e-8, 1, 1])
        arrays["nrec"] = arrays["nrec"] + np.array([0, 1, 0])
        np.savez(folder + "/k.npz", **arrays)
        r = run_k1(folder + "/k.npz", folder + "/o.json")
        check("k1 command finds a Qs off by 1e-8 and an nrec off by 1",
              not r["passed"] and [m["index"] for m in r["mismatches"]] == ["Qs", "nrec"])


def brute_split(fore, others, n_f, hits, n_o, false_alarms):
    """Every selection, every threshold: "if some threshold flags at least ... and at most"."""
    thresholds = np.unique(np.concatenate([fore, others]))
    def flagged(pool, n):
        picks = np.array(list(itertools.combinations(range(len(pool)), n)))
        return np.stack([np.sum(pool[picks] >= v, axis=1) for v in thresholds], axis=1)
    f = flagged(fore, n_f) >= hits
    o = flagged(others, n_o) <= false_alarms
    good = sum(int(np.sum(np.any(row & o, axis=1))) for row in f)
    return good / (len(f) * len(o))


def selftest_recount():
    print("-- K6: the formulas")
    check("Fisher parts for 57: %s" % PARTS[57], PARTS[57] == [(8, 0), (9, 1), (10, 4), (11, 7)])
    check("Fisher parts for 64: %s, as hypergeom.sf gives them" % PARTS[64],
          PARTS[64] == [(k, max(c)) for k in range(1, 12) for c in
                        [[c for c in range(65) if hypergeom.sf(k - 1, 75, k + c, 11)
                          <= hypergeom.sf(9, 75, 17, 11) * (1 + 1e-9)]] if c])
    check("chance_exactly equals scipy's hypergeometric law",
          all(near(float(chance_exactly(i, 57, 300, 4000)), hypergeom.pmf(i, 4000, 300, 57), 1e-9)
              for i in range(0, 12)))
    fore = np.array([0, 0, 1, 1, 2, 2, 3, 5], dtype=float)
    others = np.array([0, 0, 0, 1, 1, 2, 2, 3, 4], dtype=float)
    for n_f, hits, n_o, c in [(4, 3, 5, 1), (5, 4, 4, 0), (4, 4, 5, 2), (5, 2, 3, 0)]:
        a, b = split_chance(fore, others, n_f, hits, n_o, c), brute_split(fore, others, n_f, hits, n_o, c)
        check("every selection, ties and zeros, %d of %d and %d of %d: %.6f" % (hits, n_f, c, n_o, a),
              0 < a < 1 and near(a, b, 1e-12))
    fore = np.array([0, 2, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8], dtype=float)           # 13 choose 11
    others = np.array([0] * 30 + [1] * 22 + [2, 2, 3, 3, 4, 5, 6], dtype=float)    # 59 choose 57
    for hits, c in [(10, 4), (9, 1), (11, 7)]:
        a, b = split_chance(fore, others, 11, hits, 57, c), brute_split(fore, others, 11, hits, 57, c)
        check("every selection of 11 of 13 and 57 of 59, ties and zeros, %d and %d: %.6f" % (hits, c, a),
              0 < a < 1 and near(a, b, 1e-12))
    s = statistics(fore, others)
    auc = np.mean([(f > o) + 0.5 * (f == o) for f in fore for o in others])
    # 59 others: f = 4/57 asks for more than 4.14, so 5 or more at or above: that is v* = 3
    # (5 of them: 3, 3, 4, 5, 6). Above 3: 10 of 13 foreshock cases and 3 of 59 others.
    check("auc by pairs; v* = 3 by hand: h57 = 10/13, fa57 = 3/59",
          near(s["auc"], auc) and near(s["h57"], 10 / 13) and near(s["fa57"], 3 / 59))
    by_threshold = []
    for v in np.unique(np.concatenate([fore, others])):
        h = [sum(fore[list(p)] >= v) >= 10 for p in itertools.combinations(range(13), 11)]
        o = [sum(others[list(p)] >= v) <= 4 for p in itertools.combinations(range(59), 57)]
        by_threshold.append(np.mean(h) * np.mean(o))
    check("best57 by every selection at every threshold: %.6f; at most p57 %.6f"
          % (s["best57"], s["p57"]), near(s["best57"], max(by_threshold)) and s["best57"] <= s["p57"])

    # Values that do not depend on the label. Exactly: averaged over all ways of giving labels to
    # a pool of distinct values, the drawn cases are a random labelling of n_f + n_o values, and
    # the split is reached when the hits + c largest hold at least `hits` foreshock cases.
    values = np.arange(10, dtype=float)
    total = [split_chance(values[list(p)], np.delete(values, p), 4, 3, 3, 1)
             for p in itertools.combinations(range(10), 5)]
    check("label-free, average over all 252 labellings of 10 values = hypergeometric tail %.6f"
          % hypergeom.sf(2, 7, 4, 4), near(np.mean(total), hypergeom.sf(2, 7, 4, 4), 1e-12))
    tail = hypergeom.sf(9, 68, 14, 11)
    check("the tail for 11 and 57 is %.3e" % tail, abs(tail - 3.55e-8) < 0.005e-8)
    # A single finite pool, even one spread evenly, is off by an amount that falls as 1/N.
    gaps = []
    for N in (800, 2000, 20000):
        got = split_chance((np.arange(N) + 0.5) / N, (np.arange(2 * N) + 0.25) / (2 * N), 11, 10, 57, 4)
        print("    two evenly spread pools of %d and %d: P_split %.4e" % (N, 2 * N, got))
        gaps.append(got / tail - 1)
    check("the gap falls in proportion to 1/N (times 10: %.2f) and is below 2 %% at 20,000"
          % (gaps[1] / gaps[2]), 9 < gaps[1] / gaps[2] < 10.5 and abs(gaps[2]) < 0.02)
    q = np.linspace(0, 1, 200001)
    check("infinite continuous pool: %.4e" % split_infinite(q[1:], 1 - (q[1:] + q[:-1]) / 2),
          near(split_infinite(q[1:], 1 - (q[1:] + q[:-1]) / 2), tail, 1e-6))

    print("-- K6: powers")
    n, h0, h1 = 3, 0.3, 0.9
    psi = Fraction(3, 10) / Fraction(7, 10) / (Fraction(7, 64) / Fraction(57, 64))
    power = Fraction(0)
    a, f = Fraction(9, 10), Fraction(7, 64)
    for x in range(4):
        for y in range(31):
            w = {i: math.comb(3, i) * math.comb(30, x + y - i) * psi ** i
                 for i in range(4) if 0 <= x + y - i <= 30}
            if sum(v for i, v in w.items() if i >= x) <= Fraction(25, 1000) * sum(w.values()):
                power += (math.comb(3, x) * a ** x * (1 - a) ** (3 - x)
                          * math.comb(30, y) * f ** y * (1 - f) ** (30 - y))
    check("two-sample power, 3 and 30 cases, h0 0.3, h1 0.9, in fractions: %.6f" % float(power),
          power > 0 and near(power_two(n, h0, h1), float(power), 1e-11))
    ps = rejected_tables(8, 0.4)
    psi0 = (0.4 / 0.6) / ((7 / 64) / (57 / 64))
    check("its rejected tables for 8 and 80 are those of scipy's nchypergeom_fisher",
          all(ps[x, y] == (nchypergeom_fisher(88, 8, x + y, psi0).sf(x - 1) <= 0.025)
              for x in range(9) for y in range(0, 81, 4) if x + y > 0))
    # n = 8, h0 = 0.5: P(8) = 0.0039, P(at least 7) = 0.0352, so k* = 8.
    check("known share: n = 8, h0 = 0.5 gives k* = 8 and power h1^8", near(power_known(8, 0.5, 0.9), 0.9 ** 8, 1e-10))
    check("none suffices: 0.7^8 = 0.058, power 0; h0 = 1, power 0",
          power_known(8, 0.7, 0.9) == 0 and power_known(8, 1.0, 0.9) == 0 and power_two(8, 1.0, 0.9) == 0)

    print("-- K6: arms and the whole table on a small made-up file")
    m1 = np.array([6.0, 6.0, 6.5, 6.0, 6.0, 6.0, 6.5, 6.5, 6.5, 7.0, 6.1])
    lab = np.array([1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 2])
    # F: two at 6.0, one at 6.5. O: three at 6.0, three at 6.5, one at 7.0. r = min(3/2, 3) = 3/2:
    # keep 3 at 6.0, floor(1.5) = 1 at 6.5 (the lowest case number), none at 7.0.
    case = np.array([0, 1, 2, 3, 4, 5, 9, 7, 8, 6, 10])
    f, o = arm_rows("Mmatch", m1, case, lab)
    check("Mmatch by hand", np.flatnonzero(o).tolist() == [3, 4, 5, 7] and f.sum() == 3)
    check("Mge, Mlt and K by hand", arm_rows("Mge", m1, case, lab)[1].sum() == 4
          and arm_rows("Mlt", m1, case, lab)[1].sum() == 3 and arm_rows("K", m1, case, lab)[0].sum() == 4)
    z = made_up_cases(np.random.default_rng(2), cells=(3, 10, 7), n=6000)
    flat = recount(z, {"h0|Qs|0": 0.3, "h0|n3|0": None, "GB-0|cases": 1})
    fa = z["cell"] == 3
    rows = {c: np.flatnonzero((z["cell"] == c) & (z["label"] == 1)) for c in (3, 10)}
    n = min(len(v) for v in rows.values())
    pool = np.concatenate([z["n2"][rows[c][:n]] for c in (3, 10)])
    ok_others = z["n2"][(z["cell"] == 10) & (z["label"] == 0) & z["has_index"]]
    check("arm R joins GB-0 and PG-0 (%d each) and leaves out GC-0 (share %.3f)" % (n, flat["GC-0|share"]),
          flat["R-0|n2|PG|p57"] == split_chance(pool, ok_others, 11, 10, 57, 4) and "R-0|n2|GC|p57" not in flat)
    check("number of keys: 3 cells x (5 + 17 x (4 x 5 + 8)) + 16 of arm R + 48 of power",
          len(flat) == 3 * (5 + 17 * 28) + 16 + 48 and flat["GB-0|cases"] == int(fa.sum()))
    json.dumps(flat, allow_nan=False)


def made_up_cases(rng, cells, n, others=4000):
    """Numbers without meaning, only to run `recount` end to end. Cell 7 gets a share of 20 %."""
    parts = []
    for c in cells:
        label = rng.choice([0, 1, 2], size=n, p=[0.79, 0.2, 0.01] if c == 7 else [0.92, 0.07, 0.01])
        has = label > 0
        has[np.flatnonzero(label == 0)[:others]] = True
        size = np.exp(rng.normal(size=n) + 0.8 * (label == 1))
        d = {"cell": np.full(n, c), "case": np.arange(n), "label": label, "label_atleast": label,
             "m1": 6 + np.minimum(rng.geometric(0.2, n) - 1, 14) / 10, "w": np.ones(n), "has_index": has}
        for name in ARMED_INDICES + PLAIN_INDICES:
            counts = name in ("n2", "n3", "nrec")
            value = np.floor(3 * size) if counts else np.where(size > 0.5, size, 0.0)
            d[name] = value if counts else np.where(has, value, np.nan)
        d["negM1"] = -d["m1"]
        parts.append(d)
    return {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}


def selftest_closed():
    print("-- K7: closed form of PG")
    flat = closed_keys()
    for key, value in flat.items():
        print("    %-26s %.6g" % (key, value))
    check("s = 0.71: P_split for a plain count is near the review's 2.5 in a hundred",
          0.015 < flat["closed|PG-71|n3|p57"] < 0.035)
    check("s = 0: P_split for a plain count is below 1e-7", flat["closed|PG-0|n3|p57"] < 1e-7)
    # Against drawn cases, every event number drawn separately and labels given by the rule.
    rng = np.random.default_rng(3)
    size = 400000
    p = 10.0 ** -M1_GRID
    k = rng.choice(15, size=size, p=p / p.sum())
    w = 10.0 ** (0.71 * rng.standard_normal(size))
    e = [pg_expected(float(m)) for m in M1_GRID]
    draw = lambda name: rng.poisson(w * np.array([x[name] for x in e])[k])
    early, late, n3 = draw("early") > 0, draw("late") > 0, draw("n3")
    f, o = n3[~early & late], n3[~early & ~late]
    share, v = len(f) / size, threshold_at(o, 4, 57)
    h, want = np.mean(f > v), flat["closed|PG-71|n3|h57"]
    se = math.sqrt(0.066 * 0.934 / size)
    check("400,000 drawn cases, s = 0.71: share %.5f (4 standard errors %.5f)" % (share, 4 * se),
          abs(share - flat["closed|PG-71|n3|share"]) < 4 * se)
    check("the same: h57 %.4f, P_split %.5f" % (h, split_chance(f, o, 11, 10, 57, 4)),
          abs(h - want) < 0.02 and near(split_chance(f, o, 11, 10, 57, 4), flat["closed|PG-71|n3|p57"], 0.15))


def main(argv):
    if argv[:1] == ["k1"] and len(argv) == 3:
        r = run_k1(argv[1], argv[2])
        print("K1: %d cases, %d mismatches, passed %s" % (r["cases"], r["mismatch_count"], r["passed"]))
        return 0 if r["passed"] else 1
    if argv[:1] == ["recount"] and len(argv) == 4:
        print("recount: %d keys" % len(run_recount(*argv[1:])))
        return 0
    if argv == ["selftest"]:
        selftest_k1()
        selftest_recount()
        selftest_closed()
        print("selftest passed")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

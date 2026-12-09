#!/usr/bin/env python3
# ruff: noqa: B905, E501
# Layout normalised with `ruff format` by the orchestrator; no statement was changed.
"""Gate-0 independent recount.

Written from PREREGISTRATION-gate-0.md and gate-0/PROOF.md only. Python 3.13
standard library only. No code from the main program or the arci package is
read or imported.

    recount.py DATA_DIR MANIFEST OUT_DIR [--workers N]

Writes counts.jsonl, runs.jsonl, shuffles.jsonl and reports.jsonl into OUT_DIR.

All decisions are made in exact integer arithmetic, except the `wilson` gate,
which the registration defines in 64-bit floating point. Floating point is
also used to *guess* where an interval endpoint lies; every endpoint is then
confirmed with exact integers at the endpoint and at its neighbour (wealth is
monotone in the margin, PROOF.md Lemma 3), so the guess cannot change a result.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import multiprocessing as mp
import os
import sys
import time
from bisect import bisect_left

# --------------------------------------------------------------------------
# Constants from the registration
# --------------------------------------------------------------------------

BUDGETS = (1, 2, 3, 5)
LOSSES = (2, 5, 10)
N_SPLITS = 200
N_REPLAY_VERSIONS = 20  # shuffled versions 0-19 replayed in class A
N_SPREAD_VERSIONS = 199  # shuffled versions 0-198 in shuffles.jsonl
BAR = 40
J_MAX = 199  # margins j/200, j = -199 ... 199

# Stakes written as denominators s (stake q = 1/s), with the largest first.
# Each entry: (stakes, largest denominator's log2).
SHIPPED = (2, 4)
WIDE = (2, 4, 8, 16)

GATES = (
    "arci_2_5",
    "arci_2_10",
    "arci_2_5_wide",
    "arci_shipped",
    "drop_any",
    "drop_2pt",
    "drop_5pt",
    "wilson",
    "fisher",
    "sign",
    "sign_peek",
    "tost",
    "tost_peek",
    "tost_bonf",
    "run_t",
)
(
    G_25,
    G_210,
    G_25W,
    G_SH,
    G_DANY,
    G_D2,
    G_D5,
    G_WIL,
    G_FIS,
    G_SIGN,
    G_SIGNP,
    G_TOST,
    G_TOSTP,
    G_TOSTB,
    G_RUNT,
) = range(15)

WILSON_Z = 1.959963984540054
# Student t percentiles, as exact rationals numerator / 10**6 ("written to six
# decimals and used as those decimal fractions").
# tost and tost_peek: 97.5th percentile, n - 1 degrees of freedom.
T_NUM = {50: 2009575, 500: 1964729}
# tost_bonf: 1 - 0.025/k percentile, n - 1 degrees of freedom; [n][k].
T_BONF = {
    50: {1: 2009575, 2: 2312375, 3: 2478953, 5: 2679952},
    500: {1: 1964729, 2: 2248187, 3: 2402079, 5: 2585718},
}
# run_t: 97.5th percentile, 2k - 2 degrees of freedom; [k]. k = 1 has none.
T_RUN = {2: 4302653, 3: 2776445, 5: 2306004}
T_DEN = 1000000

# The 12 setups and their factors, from the registration's table.
SETUP_TABLE = {
    "nano-agent-Qwen_Qwen3-32B": ("nano-agent", "qwen3-32b", "default"),
    "nano-agent-Qwen_Qwen3-32B-temp0": ("nano-agent", "qwen3-32b", "temp0"),
    "nano-agent-agentica-org_DeepSWE-Preview": ("nano-agent", "deepswe", "default"),
    "nano-agent-agentica-org_DeepSWE-Preview__temp0": ("nano-agent", "deepswe", "temp0"),
    "nano-agent-mistral_devstral-2512": ("nano-agent", "devstral", "default"),
    "nano-agent-mistral_devstral-2512__temp0": ("nano-agent", "devstral", "temp0"),
    "r2e-gym-Qwen_Qwen3-32B": ("r2e-gym", "qwen3-32b", "default"),
    "r2e-gym-Qwen_Qwen3-32B__temp0": ("r2e-gym", "qwen3-32b", "temp0"),
    "r2e-gym-agentica-org__DeepSWE-preview": ("r2e-gym", "deepswe", "default"),
    "r2e-gym-agentica-org__DeepSWE-preview__temp0": ("r2e-gym", "deepswe", "temp0"),
    "r2e-gym-mistral_devstral-2512": ("r2e-gym", "devstral", "default"),
    "r2e-gym-mistral_devstral-2512__temp0": ("r2e-gym", "devstral", "temp0"),
}

DIGITS = tuple(str(i) for i in range(10))


def H(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def dump(obj) -> str:
    """One output line: sorted keys, separators "," and ":", ASCII with \\u escapes."""
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    )


# --------------------------------------------------------------------------
# Loading and checking the records
# --------------------------------------------------------------------------


def parse_setup(name: str) -> tuple[str, str, str]:
    """Scaffold, model and temperature setting of a setup, from the registration's table."""
    try:
        return SETUP_TABLE[name]
    except KeyError:
        raise SystemExit(f"setup {name!r} is not one of the 12 registered names") from None


def load(data_dir: str, manifest: str) -> dict:
    entries: dict[str, dict[int, str]] = {}
    count = 0
    with open(manifest, encoding="utf-8") as fh:
        lines = fh.read().split("\n")
    for line in lines:
        if not line.strip():
            continue
        parts = line.split("  ")
        if len(parts) < 4:
            raise SystemExit(f"bad manifest line: {line!r}")
        sha, name, size = parts[0], parts[1], int(parts[2])
        setup, _, fname = name.partition("/")
        if not (fname.startswith("run-") and fname.endswith(".json")) or "/" in fname:
            raise SystemExit(f"bad local name in manifest: {name!r}")
        run_txt = fname[4:-5]
        run = int(run_txt)
        if str(run) != run_txt:
            raise SystemExit(f"bad run number in manifest: {name!r}")
        path = os.path.join(data_dir, setup, fname)
        with open(path, "rb") as fb:
            raw = fb.read()
        if len(raw) != size:
            raise SystemExit(f"size mismatch for {name}: {len(raw)} != {size}")
        got = hashlib.sha256(raw).hexdigest()
        if got != sha:
            raise SystemExit(f"SHA-256 mismatch for {name}: {got} != {sha}")
        if run in entries.setdefault(setup, {}):
            raise SystemExit(f"duplicate manifest entry {name}")
        entries[setup][run] = raw.decode("utf-8")
        count += 1
    if count != 120 or len(entries) != 12:
        raise SystemExit(f"expected 120 files in 12 setups, got {count} in {len(entries)}")
    for setup, runs in entries.items():
        if sorted(runs) != list(range(10)):
            raise SystemExit(f"setup {setup} does not have runs 0-9")

    setups = sorted(entries)
    if set(setups) != set(SETUP_TABLE):
        raise SystemExit("the manifest's setups are not the 12 registered names")
    task_set: set[str] = set()
    resolved: dict[str, list[set[str]]] = {}
    report_rows: list[str] = []
    for setup in setups:
        resolved[setup] = []
        for run in range(10):
            doc = json.loads(entries[setup][run])
            if not isinstance(doc, dict) or not isinstance(doc.get("resolved_ids"), list):
                raise SystemExit(f"{setup}/run-{run}.json is not a report with resolved_ids")
            ids: dict[str, int] = {}
            for key, val in doc.items():
                if key.endswith("_ids") and isinstance(val, list):
                    task_set.update(val)
                    ids[key] = len(val)
            report_rows.append(dump({"setup": setup, "run": run, "ids": ids}))
            resolved[setup].append(set(doc["resolved_ids"]))
    tasks = sorted(task_set)
    if len(tasks) != 500:
        raise SystemExit(f"expected 500 task ids, got {len(tasks)}")
    index = {t: i for i, t in enumerate(tasks)}

    runs: dict[str, list[int]] = {}
    for setup in setups:
        masks = []
        for run in range(10):
            m = 0
            for tid in resolved[setup][run]:
                m |= 1 << index[tid]
            masks.append(m)
        runs[setup] = masks

    # Task sets: (name, mask or None for all, n)
    sets: list[tuple[str, int | None, int]] = [("all", None, 500)]
    for s in range(10):
        pre = "gate-0|subset|" + str(s) + "|"
        ranked = sorted(range(500), key=lambda i: H(pre + tasks[i]))
        m = 0
        for i in ranked[:50]:
            m |= 1 << i
        sets.append(("s" + str(s), m, 50))

    factors = {s: parse_setup(s) for s in setups}
    if len(set(factors.values())) != 12:
        raise SystemExit("setup names do not give 12 distinct (scaffold, model, temperature)")
    return {
        "setups": setups,
        "tasks": tasks,
        "runs": runs,
        "sets": sets,
        "factors": factors,
        "report_rows": report_rows,
    }


G: dict = {}

# --------------------------------------------------------------------------
# Wealth and interval endpoints (PROOF.md), exact
# --------------------------------------------------------------------------
#
# Margin m = j/200, u = 200 + j, v = 200 - j, stake q = 1/s. BLOCK-side factors:
#   D = -1: (s*u + v) / (s*u)
#   D =  0: (s*u - j) / (s*u)
#   D = +1: (s - 1) / s
# With a minus, z zero and p plus pairs (N = a + z + p), the product for one
# stake is  (s*u+v)^a (s*u-j)^z (s-1)^p / (s^N u^(a+z)).
# The PASS-side wealth at margin j with counts (a, z, p) equals the BLOCK-side
# wealth at margin -j with counts (p, z, a), so hi(a, z, p) = -lo(p, z, a).

LOG_BAR = math.log(BAR)
_LA: dict[int, list[float]] = {}
_LZ: dict[int, list[float]] = {}
_LP: dict[int, float] = {}
for _s in WIDE:
    _LA[_s] = [math.log1p((200 - j) / (_s * (200 + j))) for j in range(-J_MAX, J_MAX + 1)]
    _LZ[_s] = [math.log1p(-j / (_s * (200 + j))) for j in range(-J_MAX, J_MAX + 1)]
    _LP[_s] = math.log((_s - 1) / _s)

# (stakes, shift of each stake to the common power-of-two denominator, log2 of
#  the largest denominator, BAR * number of stakes)
_CFG = (
    (SHIPPED, (1, 0), 2, BAR * 2),
    (WIDE, (3, 2, 1, 0), 4, BAR * 4),
)


def _float_guess(a: int, z: int, p: int, stakes: tuple[int, ...]) -> int:
    """Approximate largest j with BLOCK-side wealth >= 40 (-200 if none)."""
    lo, hi = -200, 200
    nst = len(stakes)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        k = mid + J_MAX
        ts = [a * _LA[s][k] + z * _LZ[s][k] + p * _LP[s] for s in stakes]
        mx = max(ts)
        acc = 0.0
        for t in ts:
            acc += math.exp(t - mx)
        if mx + math.log(acc / nst) >= LOG_BAR:
            lo = mid
        else:
            hi = mid
    return lo


def compute_ends(a: int, z: int, p: int) -> tuple[int, int]:
    """(lo for the shipped stakes, lo for the wide stakes) for counts (a, z, p).

    lo = the largest j in -199 ... 199 at which the BLOCK-side wealth is at
    least 40, or -200 if there is none. Exact.
    """
    n_pairs = a + z + p
    az = a + z
    terms: dict[tuple[int, int], int] = {}

    def crosses(j: int, cfg: tuple) -> bool:
        stakes, shifts, top, bar = cfg
        u = 200 + j
        lhs = 0
        for s, sh in zip(stakes, shifts):
            t = terms.get((s, j))
            if t is None:
                su = s * u
                t = (su + 200 - j) ** a * (su - j) ** z * (s - 1) ** p
                terms[(s, j)] = t
            lhs += t << (n_pairs * sh)
        return lhs >= (bar * u**az) << (n_pairs * top)

    out = []
    for cfg in _CFG:
        j = _float_guess(a, z, p, cfg[0])
        while j > -200 and not crosses(j, cfg):
            j -= 1
        while j < J_MAX and crosses(j + 1, cfg):
            j += 1
        out.append(j)
    return out[0], out[1]


def wealth_block_exact(a: int, z: int, p: int, j: int, stakes: tuple[int, ...]):
    """BLOCK-side wealth as an exact Fraction (used only by the self-check)."""
    from fractions import Fraction

    m = Fraction(j, 200)
    total = Fraction(0)
    for s in stakes:
        q = Fraction(1, s)
        fa = 1 - q * (-1 + m) / (1 + m)
        fz = 1 - q * (0 + m) / (1 + m)
        fp = 1 - q * (1 + m) / (1 + m)
        total += fa**a * fz**z * fp**p
    return total / len(stakes)


def wealth_pass_exact(a: int, z: int, p: int, j: int, stakes: tuple[int, ...]):
    from fractions import Fraction

    m = Fraction(j, 200)
    total = Fraction(0)
    for s in stakes:
        q = Fraction(1, s)
        fa = 1 + q * (-1 + m) / (1 - m)
        fz = 1 + q * (0 + m) / (1 - m)
        fp = 1 + q * (1 + m) / (1 - m)
        total += fa**a * fz**z * fp**p
    return total / len(stakes)


_ENDS: dict[tuple[int, int, int], tuple[int, int]] = {}

# --------------------------------------------------------------------------
# The other gates
# --------------------------------------------------------------------------

_SIGN_CRIT: dict[int, int] = {}


def sign_crit(m: int) -> int:
    """Smallest x with sum_{y=x..m} comb(m, y) / 2^m < 1/40 (m + 1 if none)."""
    c = _SIGN_CRIT.get(m)
    if c is None:
        total = 1 << m
        tail = 0
        term = 1  # comb(m, m)
        x = m
        while True:
            tail += term
            if BAR * tail >= total:
                c = x + 1
                break
            # comb(m, x - 1) = comb(m, x) * x / (m - x + 1)
            term = term * x // (m - x + 1)
            x -= 1
        _SIGN_CRIT[m] = c
    return c


def sign_rule(minus: int, plus: int) -> bool:
    return minus > plus and minus >= sign_crit(minus + plus)


_FISHER_CRIT: dict[tuple[int, int], int] = {}


def fisher_crit(ksum: int, n: int) -> int:
    """Largest c with sum_{x=x0..c} comb(K,x) comb(2N-K,N-x) / comb(2N,N) < 1/40.

    x0 = max(0, K - N). Returns x0 - 1 if there is none. The p-value is the
    sum up to C, which grows with C, so p < 1/40 exactly when C <= this value.
    """
    key = (ksum, n)
    c = _FISHER_CRIT.get(key)
    if c is None:
        total = math.comb(2 * n, n)
        x = max(0, ksum - n)
        term = math.comb(ksum, x) * math.comb(2 * n - ksum, n - x)
        cum = 0
        top = min(ksum, n)
        while True:
            cum += term
            if BAR * cum >= total:
                c = x - 1
                break
            if x >= top:  # cannot happen: the full sum equals total
                c = x
                break
            # term(x+1) = term(x) * (K-x)(N-x) / ((x+1)(N-K+x+1))
            term = term * (ksum - x) * (n - x) // ((x + 1) * (n - ksum + x + 1))
            x += 1
        _FISHER_CRIT[key] = c
    return c


_WILSON: dict[tuple[int, int], tuple[float, float]] = {}


def wilson_limits(x: int, n: int) -> tuple[float, float]:
    key = (x, n)
    r = _WILSON.get(key)
    if r is None:
        z = WILSON_Z
        z2 = z * z
        p = x / n
        den = 1 + z2 / n
        centre = (p + z2 / (2 * n)) / den
        half = z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / den
        r = _WILSON[key] = (centre - half, centre + half)
    return r


def tost_rule(s1: int, s2: int, n: int, r: int, t_num: int) -> int:
    """0 BLOCK, 1 PASS, 2 INCONCLUSIVE.

    s1 = sum over tasks of (new passes - old passes), s2 = sum of its squares,
    over r rounds. d = that / r; loss = -mean(d); s^2 = sample variance of d.
    tau = 2/100, delta = 5/100. T = t_num / 10^6.
    """
    nr = n * r
    var_num = n * s2 - s1 * s1  # s^2 = var_num / (n r^2 (n-1))
    tn2 = t_num * t_num
    td2n1 = T_DEN * T_DEN * (n - 1)
    # loss > tau  <=>  -50 s1 > n r ; (loss - tau)^2 > T^2 s^2 / n
    e = 50 * s1 + nr
    if e < 0 and e * e * td2n1 > 2500 * tn2 * var_num:
        return 0
    # loss < delta  <=>  -20 s1 < n r ; (delta - loss)^2 > T^2 s^2 / n
    f = nr + 20 * s1
    if f > 0 and f * f * td2n1 > 400 * tn2 * var_num:
        return 1
    return 2


def run_t_rule(bs: list[int], cs: list[int], n: int) -> int:
    """0 BLOCK, 1 PASS, 2 INCONCLUSIVE.

    bs / cs: passes of each old / new run on the task set (k of each).
    loss = (sum B - sum C) / (n k).
    v = (sum (B_r - mean B)^2 + sum (C_r - mean C)^2) / ((2k - 2) n^2).
    W = T^2 v 2 / k. Always INCONCLUSIVE for k = 1.
    """
    k = len(bs)
    if k == 1:
        return 2
    sb = sum(bs)
    sc = sum(cs)
    # sum (B_r - mean B)^2 = (k sum B^2 - (sum B)^2) / k
    ss = k * sum(b * b for b in bs) - sb * sb + k * sum(c * c for c in cs) - sc * sc
    # W = T^2 * 2 * ss / (k^2 (2k - 2) n^2)
    tn2 = T_RUN[k] * T_RUN[k]
    lhs_scale = T_DEN * T_DEN * (2 * k - 2)
    nk = n * k
    d = sb - sc
    # loss - tau = (50 d - n k) / (50 n k)
    e = 50 * d - nk
    if e > 0 and e * e * lhs_scale > 2500 * tn2 * 2 * ss:
        return 0
    # delta - loss = (n k - 20 d) / (20 n k)
    f = nk - 20 * d
    if f > 0 and f * f * lhs_scale > 400 * tn2 * 2 * ss:
        return 1
    return 2


# --------------------------------------------------------------------------
# One comparison
# --------------------------------------------------------------------------


def new_acc() -> list:
    # [splits, gates(15 x 3), shipped stats, wide stats, drop_sum]
    return [
        0,
        [[0, 0, 0] for _ in GATES],
        [0, 0, 0, 0, {}],
        [0, 0, 0, 0, {}],
        0,
    ]


def compare(ms: list[int], ps: list[int], n: int, bs: list[int], truth: int, acc: list) -> None:
    """Count one comparison. ms[r] / ps[r]: bitmasks of the minus / plus tasks
    of round r, already limited to the task set. bs[r]: the passes of round
    r's old run on the task set."""
    k = len(ms)
    ends = _ENDS
    t_tost = T_NUM[n]
    t_bonf = T_BONF[n][k]
    cs = []
    a = p = 0
    s2 = 0
    lo_s = lo_w = -200
    hi_s = hi_w = 200
    g25 = g210 = g25w = gsh = 2
    sign_peek = False
    sign_now = False
    tost_peek = 2
    tost_now = 2
    tost_bonf = 2
    for r in range(k):
        m_r = ms[r]
        p_r = ps[r]
        cm = m_r.bit_count()
        cp = p_r.bit_count()
        a += cm
        p += cp
        cs.append(bs[r] - cm + cp)
        x = 0
        for q in range(r):
            m_q = ms[q]
            p_q = ps[q]
            x += (
                (p_r & p_q).bit_count()
                + (m_r & m_q).bit_count()
                - (p_r & m_q).bit_count()
                - (m_r & p_q).bit_count()
            )
        s2 += cm + cp + 2 * x
        z = n * (r + 1) - a - p

        key = (a, z, p)
        e = ends.get(key)
        if e is None:
            e = ends[key] = compute_ends(a, z, p)
        key = (p, z, a)
        f = ends.get(key)
        if f is None:
            f = ends[key] = compute_ends(p, z, a)
        ls = e[0]
        lw = e[1]
        hs = -f[0]
        hw = -f[1]
        if ls > lo_s:
            lo_s = ls
        if lw > lo_w:
            lo_w = lw
        if hs < hi_s:
            hi_s = hs
        if hw < hi_w:
            hi_w = hw

        if g25 == 2:
            if ls >= 4:
                g25 = 0
            elif hs <= 10:
                g25 = 1
        if g210 == 2:
            if ls >= 4:
                g210 = 0
            elif hs <= 20:
                g210 = 1
        if g25w == 2:
            if lw >= 4:
                g25w = 0
            elif hw <= 10:
                g25w = 1
        if gsh == 2:
            if ls >= 20:
                gsh = 0
            elif hs <= 20:
                gsh = 1

        sign_now = a > p and a >= sign_crit(a + p)
        if sign_now:
            sign_peek = True
        tost_now = tost_rule(p - a, s2, n, r + 1, t_tost)
        if tost_peek == 2:
            tost_peek = tost_now
        if tost_bonf == 2:
            tost_bonf = tost_now if t_bonf == t_tost else tost_rule(p - a, s2, n, r + 1, t_bonf)

    big_n = n * k
    b = sum(bs)
    c = b - a + p
    gates = acc[1]
    acc[0] += 1
    gates[G_25][g25] += 1
    gates[G_210][g210] += 1
    gates[G_25W][g25w] += 1
    gates[G_SH][gsh] += 1
    gates[G_DANY][0 if c < b else 1] += 1
    gates[G_D2][0 if 50 * (b - c) >= big_n else 1] += 1
    gates[G_D5][0 if 20 * (b - c) >= big_n else 1] += 1
    gates[G_WIL][0 if wilson_limits(c, big_n)[1] < wilson_limits(b, big_n)[0] else 1] += 1
    gates[G_FIS][0 if (c < b and c <= fisher_crit(b + c, big_n)) else 1] += 1
    gates[G_SIGN][0 if sign_now else 1] += 1
    gates[G_SIGNP][0 if sign_peek else 1] += 1
    gates[G_TOST][tost_now] += 1
    gates[G_TOSTP][tost_peek] += 1
    gates[G_TOSTB][tost_bonf] += 1
    gates[G_RUNT][run_t_rule(bs, cs, n)] += 1
    acc[4] += b - c

    st = acc[2]
    if lo_s >= truth:
        st[0] += 1
    if hi_s <= truth:
        st[1] += 1
    st[2] += lo_s
    st[3] += hi_s
    w = hi_s - lo_s
    st[4][w] = st[4].get(w, 0) + 1
    st = acc[3]
    if lo_w >= truth:
        st[0] += 1
    if hi_w <= truth:
        st[1] += 1
    st[2] += lo_w
    st[3] += hi_w
    w = hi_w - lo_w
    st[4][w] = st[4].get(w, 0) + 1


def make_row(
    cls: str, version: str, old: str, new: str, loss, set_name: str, n: int, k: int, acc: list
) -> str:
    def stats(st: list) -> dict:
        return {
            "claims_more": st[0],
            "claims_less": st[1],
            "lo_sum": st[2],
            "hi_sum": st[3],
            "width": [[w, st[4][w]] for w in sorted(st[4])],
        }

    return dump(
        {
            "class": cls,
            "version": version,
            "old": old,
            "new": new,
            "loss": loss,
            "set": set_name,
            "n": n,
            "k": k,
            "splits": acc[0],
            "drop_sum": acc[4],
            "gates": {name: list(acc[1][i]) for i, name in enumerate(GATES)},
            "interval": {"shipped": stats(acc[2]), "wide": stats(acc[3])},
        }
    )


# --------------------------------------------------------------------------
# Splits and shuffles
# --------------------------------------------------------------------------

_SPLITS_A: dict[tuple[str, int], list] = {}


def splits_a(setup: str, k: int) -> list[tuple[tuple[int, ...], tuple[int, ...]]]:
    key = (setup, k)
    out = _SPLITS_A.get(key)
    if out is None:
        if k == 1:
            out = [((b,), (c,)) for b in range(10) for c in range(10) if b != c]
        else:
            out = []
            for i in range(N_SPLITS):
                pre = "gate-0|A|" + setup + "|k=" + str(k) + "|i=" + str(i) + "|run="
                hs = [H(pre + d) for d in DIGITS]
                order = sorted(range(10), key=hs.__getitem__)
                out.append((tuple(order[:k]), tuple(order[k : 2 * k])))
        _SPLITS_A[key] = out
    return out


def splits_c(old: str, new: str, k: int) -> list[tuple[tuple[int, ...], tuple[int, ...]]]:
    if k == 1:
        return [((b,), (c,)) for b in range(10) for c in range(10)]
    out = []
    for i in range(N_SPLITS):
        label = "gate-0|C|" + old + "|" + new + "|k=" + str(k) + "|i=" + str(i)
        ho = [H(label + "|old|run=" + d) for d in DIGITS]
        hn = [H(label + "|new|run=" + d) for d in DIGITS]
        o = sorted(range(10), key=ho.__getitem__)[:k]
        c = sorted(range(10), key=hn.__getitem__)[:k]
        out.append((tuple(o), tuple(c)))
    return out


def task_outcomes(setup: str) -> list[tuple[int, ...]]:
    """For each task, its ten real outcomes (0/1) in run order."""
    runs = G["runs"][setup]
    return [tuple((runs[r] >> t) & 1 for r in range(10)) for t in range(500)]


def shuffled_runs(setup: str, v: int, outcomes: list[tuple[int, ...]]) -> list[int]:
    """Bitmasks of the ten shuffled runs of version v."""
    tasks = G["tasks"]
    masks = [0] * 10
    head = "gate-0|shuffle|" + str(v) + "|" + setup + "|"
    for t in range(500):
        oc = outcomes[t]
        cnt = sum(oc)
        if cnt == 0:
            continue
        bit = 1 << t
        if cnt == 10:  # every order gives the same result
            for j in range(10):
                masks[j] |= bit
            continue
        pre = head + tasks[t] + "|run="
        hs = [H(pre + d) for d in DIGITS]
        order = sorted(range(10), key=hs.__getitem__)
        for j in range(10):
            if oc[order[j]]:
                masks[j] |= bit
    return masks


def set_totals(runs: list[int]) -> list[list[int]]:
    """For each task set, the ten run totals."""
    out = []
    for _name, mask, _n in G["sets"]:
        if mask is None:
            out.append([r.bit_count() for r in runs])
        else:
            out.append([(r & mask).bit_count() for r in runs])
    return out


# --------------------------------------------------------------------------
# Jobs
# --------------------------------------------------------------------------


def job_a(setup: str, version: int) -> list[str]:
    """Class A for one setup on the real data (version -1) or a shuffled version."""
    sets = G["sets"]
    if version < 0:
        runs = G["runs"][setup]
        vname = "real"
    else:
        runs = shuffled_runs(setup, version, task_outcomes(setup))
        vname = "shuffle-" + str(version)
    totals = set_totals(runs)
    rows = []
    for k in BUDGETS:
        accs = [new_acc() for _ in sets]
        for olds, news in splits_a(setup, k):
            ms = []
            ps = []
            for b, c in zip(olds, news):
                ob = runs[b]
                nc = runs[c]
                both = ob & nc
                ms.append(ob ^ both)
                ps.append(nc ^ both)
            for si, (_name, mask, n) in enumerate(sets):
                tot = totals[si]
                bs = [tot[b] for b in olds]
                if mask is None:
                    compare(ms, ps, n, bs, 0, accs[si])
                else:
                    compare([m & mask for m in ms], [q & mask for q in ps], n, bs, 0, accs[si])
        for si, (name, _mask, n) in enumerate(sets):
            rows.append(make_row("A", vname, setup, setup, 0, name, n, k, accs[si]))
    return rows


def job_b(setup: str) -> list[str]:
    """Class B (planted losses) for one setup, real data."""
    sets = G["sets"]
    tasks = G["tasks"]
    runs = G["runs"][setup]
    totals = set_totals(runs)
    full = (1 << 500) - 1
    # Which (loss, set) combinations are counted, and their flip thresholds:
    # flip when u * 100 * P < L * 10 * n * 2^64, i.e. u < ceil(L*10*n*2^64 / (100*P)).
    combos = []  # (loss, set index, threshold)
    for loss in LOSSES:
        for si, (_name, _mask, n) in enumerate(sets):
            p_total = sum(totals[si])
            if 100 * p_total < 2 * loss * 10 * n:
                continue
            thr = -((-(loss * 10 * n) << 64) // (100 * p_total))
            combos.append((loss, si, thr))
    run_tasks = [[t for t in range(500) if (runs[r] >> t) & 1] for r in range(10)]
    rows = []
    for k in BUDGETS:
        accs = {(loss, si): new_acc() for loss, si, _thr in combos}
        for i, (olds, news) in enumerate(splits_a(setup, k)):
            head = "gate-0|flip|" + setup + "|k=" + str(k) + "|i=" + str(i) + "|"
            draws = []  # per new-side run: (sorted u values, prefix masks)
            for c in news:
                tail = "|run=" + str(c)
                pairs = sorted((int(H(head + tasks[t] + tail)[:16], 16), t) for t in run_tasks[c])
                us = [u for u, _t in pairs]
                prefix = [0]
                m = 0
                for _u, t in pairs:
                    m |= 1 << t
                    prefix.append(m)
                draws.append((us, prefix))
            for loss, si, thr in combos:
                _name, mask, n = sets[si]
                if mask is None:
                    mask = full
                tot = totals[si]
                ms = []
                ps = []
                bs = []
                for b, c, (us, prefix) in zip(olds, news, draws):
                    flip = prefix[bisect_left(us, thr)]
                    ob = runs[b]
                    nc = runs[c] & ~flip
                    both = ob & nc
                    ms.append((ob ^ both) & mask)
                    ps.append((nc ^ both) & mask)
                    bs.append(tot[b])
                compare(ms, ps, n, bs, 2 * loss, accs[(loss, si)])
        for loss, si, _thr in combos:
            name, _mask, n = sets[si]
            rows.append(make_row("B", "real", setup, setup, loss, name, n, k, accs[(loss, si)]))
    return rows


def job_c(old: str, new: str) -> list[str]:
    """Class C (real changes) for one ordered pair of setups."""
    sets = G["sets"]
    runs_o = G["runs"][old]
    runs_n = G["runs"][new]
    totals = set_totals(runs_o)
    rows = []
    for k in BUDGETS:
        accs = [new_acc() for _ in sets]
        for olds, news in splits_c(old, new, k):
            ms = []
            ps = []
            for b, c in zip(olds, news):
                ob = runs_o[b]
                nc = runs_n[c]
                both = ob & nc
                ms.append(ob ^ both)
                ps.append(nc ^ both)
            for si, (_name, mask, n) in enumerate(sets):
                tot = totals[si]
                bs = [tot[b] for b in olds]
                if mask is None:
                    compare(ms, ps, n, bs, 0, accs[si])
                else:
                    compare([m & mask for m in ms], [q & mask for q in ps], n, bs, 0, accs[si])
        for si, (name, _mask, n) in enumerate(sets):
            rows.append(make_row("C", "real", old, new, None, name, n, k, accs[si]))
    return rows


def spread_of(totals: list[int]) -> int:
    return 10 * sum(t * t for t in totals) - sum(totals) ** 2


def job_s(setup: str, n_versions: int) -> list[str]:
    """shuffles.jsonl row for one setup."""
    tasks = G["tasks"]
    outcomes = task_outcomes(setup)
    real = spread_of([r.bit_count() for r in G["runs"][setup]])
    always = sum(1 for oc in outcomes if sum(oc) == 10)
    mixed = [(tasks[t], outcomes[t]) for t in range(500) if 0 < sum(outcomes[t]) < 10]
    spreads = []
    for v in range(n_versions):
        tot = [always] * 10
        head = "gate-0|shuffle|" + str(v) + "|" + setup + "|"
        for tid, oc in mixed:
            pre = head + tid + "|run="
            hs = [H(pre + d) for d in DIGITS]
            order = sorted(range(10), key=hs.__getitem__)
            for j in range(10):
                if oc[order[j]]:
                    tot[j] += 1
        spreads.append(spread_of(tot))
    return [dump({"class": "S", "setup": setup, "spread": real, "shuffled_spread": spreads})]


def run_job(job: tuple) -> tuple[str, list[str]]:
    kind = job[0]
    if kind == "A":
        return kind, job_a(job[1], job[2])
    if kind == "B":
        return kind, job_b(job[1])
    if kind == "C":
        return kind, job_c(job[1], job[2])
    if kind == "S":
        return kind, job_s(job[1], job[2])
    raise ValueError(kind)


# --------------------------------------------------------------------------
# Self-check of the exact arithmetic (small cases against Fractions)
# --------------------------------------------------------------------------


def self_check() -> None:
    import random

    rnd = random.Random(12345)
    cases = [(0, 50, 0), (50, 0, 0), (0, 0, 50), (3, 45, 2), (10, 35, 5), (5, 35, 10), (20, 70, 10)]
    for _ in range(12):
        n = rnd.choice((50, 100, 150))
        a = rnd.randrange(0, n // 2)
        p = rnd.randrange(0, n // 2)
        cases.append((a, n - a - p, p))
    for a, z, p in cases:
        got = compute_ends(a, z, p)
        got_hi = compute_ends(p, z, a)
        for idx, stakes in enumerate((SHIPPED, WIDE)):
            lo = -200
            hi = 200
            for j in range(-J_MAX, J_MAX + 1):
                if wealth_block_exact(a, z, p, j, stakes) >= BAR:
                    lo = j
            for j in range(J_MAX, -J_MAX - 1, -1):
                if wealth_pass_exact(a, z, p, j, stakes) >= BAR:
                    hi = j
            if got[idx] != lo or -got_hi[idx] != hi:
                raise SystemExit(
                    f"self-check failed at {(a, z, p)} stakes {stakes}: {got}, {got_hi} vs {lo}, {hi}"
                )
    # sign and fisher against direct sums
    from fractions import Fraction

    for m in (0, 1, 5, 6, 12, 37):
        for minus in range(m + 1):
            pv = Fraction(sum(math.comb(m, x) for x in range(minus, m + 1)), 2**m)
            want = minus > m - minus and pv < Fraction(1, 40)
            if sign_rule(minus, m - minus) != want:
                raise SystemExit(f"sign self-check failed at {(minus, m)}")
    for n in (5, 20, 50):
        for b in range(n + 1):
            for c in range(n + 1):
                tot = math.comb(2 * n, n)
                pv = Fraction(
                    sum(
                        math.comb(b + c, x) * math.comb(2 * n - b - c, n - x)
                        for x in range(max(0, b + c - n), c + 1)
                    ),
                    tot,
                )
                want = c < b and pv < Fraction(1, 40)
                got_f = c < b and c <= fisher_crit(b + c, n)
                if want != got_f:
                    raise SystemExit(f"fisher self-check failed at {(b, c, n)}")
    # tost against Fractions
    for _ in range(300):
        n = rnd.choice((50, 500))
        r = rnd.choice((1, 2, 3, 5))
        ds = [
            sum(rnd.choice((-1, 0, 0, 0, 0, 0, 1, rnd.choice((-1, 0)))) for _ in range(r))
            for _ in range(n)
        ]
        s1 = sum(ds)
        s2 = sum(d * d for d in ds)
        dd = [Fraction(d, r) for d in ds]
        mean = sum(dd) / n
        loss = -mean
        var = sum((d - mean) ** 2 for d in dd) / (n - 1)
        tau = Fraction(2, 100)
        delta = Fraction(5, 100)
        for t_num in (T_NUM[n], T_BONF[n][r]):
            t = Fraction(t_num, T_DEN)
            if loss > tau and (loss - tau) ** 2 > t * t * var / n:
                want_t = 0
            elif loss < delta and (delta - loss) ** 2 > t * t * var / n:
                want_t = 1
            else:
                want_t = 2
            if tost_rule(s1, s2, n, r, t_num) != want_t:
                raise SystemExit("tost self-check failed")
    # run_t against Fractions
    for _ in range(600):
        n = rnd.choice((50, 500))
        k = rnd.choice((1, 2, 3, 5))
        base = rnd.randrange(0, n + 1)
        sd = rnd.choice((0, 1, 3, 10))
        shift = rnd.choice((0, 0, n // 50, n // 20, n // 10))
        bs = [min(n, max(0, base + rnd.randint(-sd, sd))) for _ in range(k)]
        cs = [min(n, max(0, base - shift + rnd.randint(-sd, sd))) for _ in range(k)]
        if k == 1:
            want_t = 2
        else:
            mb = Fraction(sum(bs), k)
            mc = Fraction(sum(cs), k)
            loss = Fraction(sum(bs) - sum(cs), n * k)
            v = (sum((b - mb) ** 2 for b in bs) + sum((c - mc) ** 2 for c in cs)) / (
                (2 * k - 2) * n * n
            )
            t = Fraction(T_RUN[k], T_DEN)
            w = t * t * v * 2 / k
            tau = Fraction(2, 100)
            delta = Fraction(5, 100)
            if loss > tau and (loss - tau) ** 2 > w:
                want_t = 0
            elif loss < delta and (delta - loss) ** 2 > w:
                want_t = 1
            else:
                want_t = 2
        if run_t_rule(bs, cs, n) != want_t:
            raise SystemExit(f"run_t self-check failed at {(bs, cs, n)}")


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------


def write_lines(path: str, lines: list[str]) -> None:
    # Lines sorted in byte order; every line ends with a newline.
    data = sorted(line.encode("ascii") for line in lines)
    with open(path, "wb") as fh:
        for line in data:
            fh.write(line)
            fh.write(b"\n")


def main() -> None:
    ap = argparse.ArgumentParser(description="Gate-0 independent recount")
    ap.add_argument("data_dir")
    ap.add_argument("manifest")
    ap.add_argument("out_dir")
    ap.add_argument("--workers", type=int, default=4)
    # Reduced slices, for testing only. The defaults give the registered count.
    ap.add_argument("--only-setups", type=int, default=12, help="testing: first N setups only")
    ap.add_argument("--replay-versions", type=int, default=N_REPLAY_VERSIONS, help="testing")
    ap.add_argument("--spread-versions", type=int, default=N_SPREAD_VERSIONS, help="testing")
    ap.add_argument("--skip-self-check", action="store_true")
    args = ap.parse_args()

    t0 = time.time()
    G.update(load(args.data_dir, args.manifest))
    if not args.skip_self_check:
        self_check()
        _ENDS.clear()
    os.makedirs(args.out_dir, exist_ok=True)
    setups = G["setups"][: args.only_setups]
    sets = G["sets"]

    # runs.jsonl
    run_rows = []
    for setup in setups:
        runs = G["runs"][setup]
        for name, mask, n in sets:
            masked = runs if mask is None else [r & mask for r in runs]
            task_passes = [0] * 11
            members = range(500) if mask is None else [t for t in range(500) if (mask >> t) & 1]
            for t in members:
                task_passes[sum((r >> t) & 1 for r in masked)] += 1
            run_rows.append(
                dump(
                    {
                        "setup": setup,
                        "set": name,
                        "n": n,
                        "run_totals": [r.bit_count() for r in masked],
                        "task_passes": task_passes,
                    }
                )
            )
    write_lines(os.path.join(args.out_dir, "runs.jsonl"), run_rows)

    # reports.jsonl
    keep = set(setups)
    report_rows = [r for r in G["report_rows"] if json.loads(r)["setup"] in keep]
    write_lines(os.path.join(args.out_dir, "reports.jsonl"), report_rows)

    # Class C pairs: ordered pairs that differ in exactly one factor.
    factors = G["factors"]
    pairs = []
    for old in setups:
        for new in setups:
            if old == new:
                continue
            diff = sum(1 for x, y in zip(factors[old], factors[new]) if x != y)
            if diff == 1:
                pairs.append((old, new))
    if args.only_setups == 12 and len(pairs) != 48:
        raise SystemExit(f"expected 48 class C pairs, got {len(pairs)}")

    jobs: list[tuple] = []
    for setup in setups:
        jobs.append(("B", setup))
    for old, new in pairs:
        jobs.append(("C", old, new))
    for setup in setups:
        for v in range(-1, args.replay_versions):
            jobs.append(("A", setup, v))
    for setup in setups:
        jobs.append(("S", setup, args.spread_versions))

    count_rows: list[str] = []
    shuffle_rows: list[str] = []
    done = 0
    ctx = mp.get_context("fork")
    with ctx.Pool(args.workers) as pool:
        for kind, rows in pool.imap_unordered(run_job, jobs, chunksize=1):
            if kind == "S":
                shuffle_rows.extend(rows)
            else:
                count_rows.extend(rows)
            done += 1
            if done % 20 == 0 or done == len(jobs):
                print(
                    f"[{time.time() - t0:7.1f}s] {done}/{len(jobs)} jobs",
                    file=sys.stderr,
                    flush=True,
                )

    write_lines(os.path.join(args.out_dir, "counts.jsonl"), count_rows)
    write_lines(os.path.join(args.out_dir, "shuffles.jsonl"), shuffle_rows)
    comparisons = sum(json.loads(r)["splits"] for r in count_rows)
    print(
        f"done in {time.time() - t0:.1f}s: {len(count_rows)} count rows, {comparisons} comparisons, "
        f"{len(run_rows)} run rows, {len(shuffle_rows)} shuffle rows, {len(report_rows)} report rows",
        file=sys.stderr,
    )
    for name in ("counts.jsonl", "runs.jsonl", "shuffles.jsonl", "reports.jsonl"):
        with open(os.path.join(args.out_dir, name), "rb") as fb:
            print(hashlib.sha256(fb.read()).hexdigest() + "  " + name)


if __name__ == "__main__":
    main()

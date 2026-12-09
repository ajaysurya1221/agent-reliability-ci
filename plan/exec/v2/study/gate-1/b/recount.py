#!/usr/bin/env python3
"""Gate-1 independent recount.

Written from PREREGISTRATION-gate-1.md, PREREGISTRATION-gate-0.md, gate-0/PROOF.md and
gate-1/PROOF-addendum.md only, reusing parts of the earlier independent recount
(gate-0/b/recount.py). Python standard library only. No code of the main program or of
the arci package is read or imported.

    recount.py KTH_DATA KTH_MANIFEST TAU_DATA TAU_MANIFEST OUT [--workers N]

Writes counts.jsonl and runs.jsonl into OUT and prints "<sha256>  <name>" for each.

Every wealth comparison is made with exact integers. Floating point only guesses where
an interval endpoint lies; the endpoint is then confirmed exactly at itself and at its
neighbour (wealth is monotone in the margin, PROOF.md Lemma 3).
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
from decimal import Decimal
from fractions import Fraction

# --------------------------------------------------------------------------
# Constants from the registrations
# --------------------------------------------------------------------------

K_BUDGETS = (1, 2, 3, 5)
LOSSES = (2, 5, 10)
N_SPLITS = 200
BAR = 40
J_MAX = 199  # margins j/200, j = -199 ... 199
STAKE_DEN = 64  # a stake is a/64, a = 1 ... 32
A_MAX = 32
HORIZON_NUM = 37 * 4096  # a^2 * n * K * num <= 37 * 4096 * den

STAKE_NAMES = ("shipped", "wide", "scaled_1", "scaled_2", "scaled_3")
CLASSICAL = ("tost", "tost_bonf", "run_t")

# Student t percentiles as exact rationals numerator / 10**6.
T_NUM = {50: 2009575, 500: 1964729}
T_BONF = {
    50: {1: 2009575, 2: 2312375, 3: 2478953, 5: 2679952},
    500: {1: 1964729, 2: 2248187, 3: 2402079, 5: 2585718},
}
T_RUN = {2: 4302653, 3: 2776445, 5: 2306004}
T_DEN = 1000000

KTH_SETUPS = (
    "nano-agent-Qwen_Qwen3-32B",
    "nano-agent-Qwen_Qwen3-32B-temp0",
    "nano-agent-agentica-org_DeepSWE-Preview",
    "nano-agent-agentica-org_DeepSWE-Preview__temp0",
    "nano-agent-mistral_devstral-2512",
    "nano-agent-mistral_devstral-2512__temp0",
    "r2e-gym-Qwen_Qwen3-32B",
    "r2e-gym-Qwen_Qwen3-32B__temp0",
    "r2e-gym-agentica-org__DeepSWE-preview",
    "r2e-gym-agentica-org__DeepSWE-preview__temp0",
    "r2e-gym-mistral_devstral-2512",
    "r2e-gym-mistral_devstral-2512__temp0",
)

# Part T setups: name -> (tasks, trials).
TAU_SETUPS = {
    "gpt-4o-airline": (50, 4),
    "gpt-4o-retail": (115, 4),
    "sonnet-35-new-airline": (50, 8),
    "sonnet-35-new-retail": (115, 8),
}
TAU_BUDGETS = {4: (1, 2), 8: (1, 2, 3, 4)}


def H(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def dump(obj: object) -> str:
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    )


# --------------------------------------------------------------------------
# Stakes
# --------------------------------------------------------------------------


def scaled_a(n: int, k: int, num: int, den: int) -> int:
    """Largest a in 1 ... 32 with a^2 * n * K * num <= 37 * 4096 * den; 1 if none."""
    best = 1
    for a in range(1, A_MAX + 1):
        if a * a * n * k * num <= HORIZON_NUM * den:
            best = a
    return best


def stake_sets(n: int, k: int) -> dict[str, tuple[int, ...]]:
    half = scaled_a(n, k, 1, 2)
    one = scaled_a(n, k, 1, 1)
    two = scaled_a(n, k, 2, 1)
    return {
        "shipped": (16, 32),
        "wide": (4, 8, 16, 32),
        "scaled_1": (one,),
        "scaled_2": tuple(sorted({half, one})),
        "scaled_3": tuple(sorted({half, one, two})),
    }


# --------------------------------------------------------------------------
# Wealth and interval endpoints, exact
# --------------------------------------------------------------------------
#
# Margin m = j/200, u = 200 + j, v = 200 - j, stake q = a/64. BLOCK-side factors
# b(D, m, q) = 1 - q (D + m) / (1 + m):
#   D = -1: (64 u + a v) / (64 u)
#   D =  0: (64 u - a j) / (64 u)
#   D = +1: (64 - a) / 64
# With x minus, z zero and y plus pairs (N = x + z + y), the product for one stake is
#   (64u + av)^x (64u - aj)^z (64 - a)^y / (64^N u^(x+z)).
# The PASS side is the mirror image, p(D, m, q) = b(-D, -m, q), so the PASS-side wealth
# at margin j with counts (x, z, y) is the BLOCK-side wealth at -j with counts (y, z, x):
# hi(x, z, y) = -lo(y, z, x).

LOG_BAR = math.log(BAR)
_LX = {
    a: [math.log1p(a * (200 - j) / (64 * (200 + j))) for j in range(-J_MAX, J_MAX + 1)]
    for a in range(1, A_MAX + 1)
}
_LZ = {
    a: [math.log1p(-a * j / (64 * (200 + j))) for j in range(-J_MAX, J_MAX + 1)]
    for a in range(1, A_MAX + 1)
}
_LY = {a: math.log((64 - a) / 64) for a in range(1, A_MAX + 1)}


def _float_guess(x: int, z: int, y: int, stakes: tuple[int, ...]) -> int:
    """Approximate largest j with BLOCK-side wealth >= 40. Only a starting point."""
    lo, hi = -200, 200
    nst = len(stakes)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        i = mid + J_MAX
        ts = [x * _LX[a][i] + z * _LZ[a][i] + y * _LY[a] for a in stakes]
        mx = max(ts)
        acc = 0.0
        for t in ts:
            acc += math.exp(t - mx)
        if mx + math.log(acc / nst) >= LOG_BAR:
            lo = mid
        else:
            hi = mid
    return lo


def crosses(x: int, z: int, y: int, j: int, stakes: tuple[int, ...]) -> bool:
    """BLOCK-side wealth at margin j/200 is at least 40. Exact integers."""
    u = 200 + j
    v = 200 - j
    su = STAKE_DEN * u
    lhs = 0
    for a in stakes:
        lhs += (su + a * v) ** x * (su - a * j) ** z * (STAKE_DEN - a) ** y
    return lhs >= (BAR * len(stakes) * u ** (x + z)) << (6 * (x + z + y))


def block_end(x: int, z: int, y: int, stakes: tuple[int, ...]) -> int:
    """Largest j in -199 ... 199 with BLOCK-side wealth >= 40, or -200. Exact."""
    j = _float_guess(x, z, y, stakes)
    while j > -200 and not crosses(x, z, y, j, stakes):
        j -= 1
    while j < J_MAX and crosses(x, z, y, j + 1, stakes):
        j += 1
    return j


def wealth_exact(x: int, z: int, y: int, j: int, stakes: tuple[int, ...], side: str) -> Fraction:
    """Wealth straight from PROOF.md's definitions (self-check only)."""
    m = Fraction(j, 200)
    total = Fraction(0)
    for a in stakes:
        q = Fraction(a, STAKE_DEN)
        prod = Fraction(1)
        for d, cnt in ((-1, x), (0, z), (1, y)):
            sign = 1 if side == "block" else -1
            f = 1 - sign * q * (d + m) / (1 + sign * m)
            prod *= f**cnt
        total += prod
    return total / len(stakes)


_ENDS: dict[tuple[int, ...], dict[tuple[int, int, int], int]] = {}


# --------------------------------------------------------------------------
# The classical gates of part K (as registered in Gate-0)
# --------------------------------------------------------------------------


def tost_rule(s1: int, s2: int, n: int, r: int, t_num: int) -> int:
    """0 BLOCK, 1 PASS, 2 INCONCLUSIVE.

    s1 = sum over tasks of (new passes - old passes) over r rounds, s2 = sum of squares.
    d = that / r; loss = -mean(d); s^2 = sample variance of d; W = T^2 s^2 / n.
    """
    nr = n * r
    var_num = n * s2 - s1 * s1  # s^2 = var_num / (n r^2 (n - 1))
    tn2 = t_num * t_num
    td2n1 = T_DEN * T_DEN * (n - 1)
    e = 50 * s1 + nr  # loss > 2/100  <=>  e < 0
    if e < 0 and e * e * td2n1 > 2500 * tn2 * var_num:
        return 0
    f = nr + 20 * s1  # loss < 5/100  <=>  f > 0
    if f > 0 and f * f * td2n1 > 400 * tn2 * var_num:
        return 1
    return 2


def run_t_rule(bs: list[int], cs: list[int], n: int) -> int:
    """0 BLOCK, 1 PASS, 2 INCONCLUSIVE. Whole runs as the unit; k = 1 is INCONCLUSIVE."""
    k = len(bs)
    if k == 1:
        return 2
    sb = sum(bs)
    sc = sum(cs)
    ss = k * sum(b * b for b in bs) - sb * sb + k * sum(c * c for c in cs) - sc * sc
    tn2 = T_RUN[k] * T_RUN[k]
    scale = T_DEN * T_DEN * (2 * k - 2)
    nk = n * k
    d = sb - sc
    e = 50 * d - nk
    if e > 0 and e * e * scale > 2500 * tn2 * 2 * ss:
        return 0
    f = nk - 20 * d
    if f > 0 and f * f * scale > 400 * tn2 * 2 * ss:
        return 1
    return 2


# --------------------------------------------------------------------------
# One comparison
# --------------------------------------------------------------------------


class Cell:
    """Counters of one output row."""

    def __init__(self, n: int, k: int, classical: bool) -> None:
        self.n = n
        self.k = k
        self.named = stake_sets(n, k)
        self.distinct = sorted(set(self.named.values()))
        self.caches = [_ENDS.setdefault(st, {}) for st in self.distinct]
        self.splits = 0
        self.gates = [[0, 0, 0] for _ in self.distinct]
        self.stats = [[0, 0, 0, 0] for _ in self.distinct]
        self.classical = classical
        self.cgates = [[0, 0, 0] for _ in CLASSICAL]

    def row(self, part: str, setup: str, loss: int, set_name: str) -> str:
        idx = {st: i for i, st in enumerate(self.distinct)}
        gates: dict[str, list[int]] = {}
        interval: dict[str, dict[str, int]] = {}
        for name in STAKE_NAMES:
            i = idx[self.named[name]]
            gates[name] = list(self.gates[i])
            st = self.stats[i]
            interval[name] = {
                "claims_more": st[0],
                "claims_less": st[1],
                "lo_sum": st[2],
                "hi_sum": st[3],
            }
        if self.classical:
            for name, g in zip(CLASSICAL, self.cgates, strict=True):
                gates[name] = list(g)
        return dump(
            {
                "part": part,
                "setup": setup,
                "loss": loss,
                "set": set_name,
                "n": self.n,
                "k": self.k,
                "splits": self.splits,
                "stakes": {name: list(self.named[name]) for name in STAKE_NAMES},
                "gates": gates,
                "interval": interval,
            }
        )


def compare(ms: list[int], ps: list[int], bs: list[int], truth: int, cell: Cell) -> None:
    """Count one comparison.

    ms[r] / ps[r]: bitmasks of the minus / plus tasks of round r, limited to the task
    set. bs[r]: passes of round r's old run on the task set (used by run_t only).
    """
    n = cell.n
    k = cell.k
    distinct = cell.distinct
    caches = cell.caches
    nd = len(distinct)
    los = [-200] * nd
    his = [200] * nd
    verdict = [2] * nd
    classical = cell.classical
    x = y = 0
    s2 = 0
    tost_now = tost_bonf = 2
    if classical:
        t_tost = T_NUM[n]
        t_bonf = T_BONF[n][k]
    cs = []
    for r in range(k):
        m_r = ms[r]
        p_r = ps[r]
        cm = m_r.bit_count()
        cp = p_r.bit_count()
        x += cm
        y += cp
        z = n * (r + 1) - x - y
        key = (x, z, y)
        rkey = (y, z, x)
        for i in range(nd):
            cache = caches[i]
            lo_r = cache.get(key)
            if lo_r is None:
                lo_r = cache[key] = block_end(x, z, y, distinct[i])
            hi_r = cache.get(rkey)
            if hi_r is None:
                hi_r = cache[rkey] = block_end(y, z, x, distinct[i])
            hi_r = -hi_r
            if lo_r > los[i]:
                los[i] = lo_r
            if hi_r < his[i]:
                his[i] = hi_r
            if verdict[i] == 2:
                if lo_r >= 4:
                    verdict[i] = 0
                elif hi_r <= 10:
                    verdict[i] = 1
        if classical:
            cs.append(bs[r] - cm + cp)
            cross = 0
            for q in range(r):
                m_q = ms[q]
                p_q = ps[q]
                cross += (
                    (p_r & p_q).bit_count()
                    + (m_r & m_q).bit_count()
                    - (p_r & m_q).bit_count()
                    - (m_r & p_q).bit_count()
                )
            s2 += cm + cp + 2 * cross
            tost_now = tost_rule(y - x, s2, n, r + 1, t_tost)
            if tost_bonf == 2:
                tost_bonf = tost_rule(y - x, s2, n, r + 1, t_bonf)

    cell.splits += 1
    for i in range(nd):
        cell.gates[i][verdict[i]] += 1
        st = cell.stats[i]
        if los[i] >= truth:
            st[0] += 1
        if his[i] <= truth:
            st[1] += 1
        st[2] += los[i]
        st[3] += his[i]
    if classical:
        cell.cgates[0][tost_now] += 1
        cell.cgates[1][tost_bonf] += 1
        cell.cgates[2][run_t_rule(bs, cs, n)] += 1


# --------------------------------------------------------------------------
# Loading
# --------------------------------------------------------------------------


def read_manifest(manifest: str) -> list[tuple[str, str, int]]:
    out = []
    with open(manifest, encoding="utf-8") as fh:
        lines = fh.read().split("\n")
    for line in lines:
        if not line.strip():
            continue
        parts = line.split("  ")
        if len(parts) < 4:
            raise SystemExit(f"bad manifest line: {line!r}")
        out.append((parts[0], parts[1], int(parts[2])))
    return out


def read_checked(path: str, name: str, sha: str, size: int) -> str:
    with open(path, "rb") as fb:
        raw = fb.read()
    if len(raw) != size:
        raise SystemExit(f"size mismatch for {name}: {len(raw)} != {size}")
    got = hashlib.sha256(raw).hexdigest()
    if got != sha:
        raise SystemExit(f"SHA-256 mismatch for {name}: {got} != {sha}")
    return raw.decode("utf-8")


def load_kth(data_dir: str, manifest: str) -> dict:
    entries: dict[str, dict[int, str]] = {}
    count = 0
    for sha, name, size in read_manifest(manifest):
        setup, _, fname = name.partition("/")
        if not (fname.startswith("run-") and fname.endswith(".json")) or "/" in fname:
            raise SystemExit(f"bad local name in manifest: {name!r}")
        run_txt = fname[4:-5]
        run = int(run_txt)
        if str(run) != run_txt:
            raise SystemExit(f"bad run number in manifest: {name!r}")
        if run in entries.setdefault(setup, {}):
            raise SystemExit(f"duplicate manifest entry {name}")
        entries[setup][run] = read_checked(os.path.join(data_dir, setup, fname), name, sha, size)
        count += 1
    if count != 120 or set(entries) != set(KTH_SETUPS):
        raise SystemExit(f"expected 120 files in the 12 registered setups, got {count}")
    for setup, runs in entries.items():
        if sorted(runs) != list(range(10)):
            raise SystemExit(f"setup {setup} does not have runs 0-9")

    setups = sorted(entries)
    task_set: set[str] = set()
    resolved: dict[str, list[set[str]]] = {}
    for setup in setups:
        resolved[setup] = []
        for run in range(10):
            doc = json.loads(entries[setup][run])
            if not isinstance(doc, dict) or not isinstance(doc.get("resolved_ids"), list):
                raise SystemExit(f"{setup}/run-{run}.json is not a report with resolved_ids")
            for key, val in doc.items():
                if key.endswith("_ids") and isinstance(val, list):
                    task_set.update(val)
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

    full = (1 << 500) - 1
    sets: list[tuple[str, int, int]] = [("all", full, 500)]
    for s in range(10):
        pre = "gate-0|subset|" + str(s) + "|"
        ranked = sorted(range(500), key=lambda i, pre=pre: H(pre + tasks[i]))
        m = 0
        for i in ranked[:50]:
            m |= 1 << i
        sets.append(("s" + str(s), m, 50))
    return {"setups": setups, "tasks": tasks, "runs": runs, "sets": sets}


def is_int(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def load_tau(data_dir: str, manifest: str) -> dict:
    out: dict[str, dict] = {}
    for sha, name, size in read_manifest(manifest):
        if not name.endswith(".json") or "/" in name:
            raise SystemExit(f"bad local name in manifest: {name!r}")
        setup = name[: -len(".json")]
        if setup not in TAU_SETUPS or setup in out:
            raise SystemExit(f"unexpected or repeated setup in manifest: {name!r}")
        # Decimals keep every non-integer number exact, so "equal to 1" is not rounded.
        text = read_checked(os.path.join(data_dir, name), name, sha, size)
        doc = json.loads(text, parse_float=Decimal)
        if not isinstance(doc, list):
            raise SystemExit(f"{name} is not a JSON list")
        seen: dict[tuple[int, int], bool] = {}
        for rec in doc:
            if not isinstance(rec, dict) or not is_int(rec.get("task_id")):
                raise SystemExit(f"{name}: a record without an integer task_id")
            if not is_int(rec.get("trial")):
                raise SystemExit(f"{name}: a record without an integer trial")
            key = (rec["task_id"], rec["trial"])
            if key in seen:
                raise SystemExit(f"{name}: task and trial {key} appear twice")
            reward = rec.get("reward")
            # A pass is a JSON number equal to 1. true, NaN and Infinity are not numbers here.
            seen[key] = (
                isinstance(reward, (int, Decimal)) and not isinstance(reward, bool) and reward == 1
            )
        task_ids = sorted({t for t, _ in seen})
        trials = sorted({r for _, r in seen})
        n_want, r_want = TAU_SETUPS[setup]
        if len(task_ids) != n_want or len(trials) != r_want:
            raise SystemExit(
                f"{name}: {len(task_ids)} tasks and {len(trials)} trials, "
                f"registered {n_want} and {r_want}"
            )
        if len(seen) != len(task_ids) * len(trials):
            raise SystemExit(f"{name}: not every pair of task and trial appears exactly once")
        masks = []
        for trial in trials:
            m = 0
            for i, tid in enumerate(task_ids):
                if seen[(tid, trial)]:
                    m |= 1 << i
            masks.append(m)
        out[setup] = {"tasks": [str(t) for t in task_ids], "runs": masks}
    if set(out) != set(TAU_SETUPS):
        raise SystemExit("the tau-bench manifest does not hold the four registered setups")
    return out


G: dict = {}

# --------------------------------------------------------------------------
# Splits and planted losses
# --------------------------------------------------------------------------

Split = tuple[tuple[int, ...], tuple[int, ...]]


def splits_a(prefix: str, setup: str, k: int, n_runs: int) -> list[Split]:
    if k == 1:
        return [((b,), (c,)) for b in range(n_runs) for c in range(n_runs) if b != c]
    out = []
    for i in range(N_SPLITS):
        pre = prefix + setup + "|k=" + str(k) + "|i=" + str(i) + "|run="
        hs = [H(pre + str(run)) for run in range(n_runs)]
        order = sorted(range(n_runs), key=hs.__getitem__)
        out.append((tuple(order[:k]), tuple(order[k : 2 * k])))
    return out


def count_setup(
    part: str,
    setup: str,
    tasks: list[str],
    runs: list[int],
    sets: list[tuple[str, int, int]],
    budgets: tuple[int, ...],
    a_prefix: str,
    flip_prefix: str,
) -> list[str]:
    """Class A and class B rows of one setup."""
    n_runs = len(runs)
    n_tasks = len(tasks)
    classical = part == "K"
    totals = [[(r & mask).bit_count() for r in runs] for _name, mask, _n in sets]
    # Counted (loss, set) combinations and flip thresholds:
    # flip when u * 100 * P < L * R * n * 2^64, i.e. u < ceil(L R n 2^64 / (100 P)).
    combos = []
    for loss in LOSSES:
        for si, (_name, _mask, n) in enumerate(sets):
            p_total = sum(totals[si])
            if 100 * p_total < 2 * loss * n_runs * n:
                continue
            thr = -((-(loss * n_runs * n) << 64) // (100 * p_total))
            combos.append((loss, si, thr))
    run_tasks = [[t for t in range(n_tasks) if (r >> t) & 1] for r in runs]
    rows = []
    for k in budgets:
        cells_a = [Cell(n, k, classical) for _name, _mask, n in sets]
        cells_b = {(loss, si): Cell(sets[si][2], k, classical) for loss, si, _thr in combos}
        for i, (olds, news) in enumerate(splits_a(a_prefix, setup, k, n_runs)):
            # Class A
            ms = []
            ps = []
            for b, c in zip(olds, news, strict=True):
                both = runs[b] & runs[c]
                ms.append(runs[b] ^ both)
                ps.append(runs[c] ^ both)
            for si, (_name, mask, _n) in enumerate(sets):
                bs = [totals[si][b] for b in olds]
                compare([m & mask for m in ms], [q & mask for q in ps], bs, 0, cells_a[si])
            if not combos:
                continue
            # Class B: one draw per passing task of each new-side run.
            head = flip_prefix + setup + "|k=" + str(k) + "|i=" + str(i) + "|"
            draws = []
            for c in news:
                tail = "|run=" + str(c)
                pairs = sorted((int(H(head + tasks[t] + tail)[:16], 16), t) for t in run_tasks[c])
                us = [u for u, _t in pairs]
                prefix_masks = [0]
                m = 0
                for _u, t in pairs:
                    m |= 1 << t
                    prefix_masks.append(m)
                draws.append((us, prefix_masks))
            for loss, si, thr in combos:
                mask = sets[si][1]
                ms = []
                ps = []
                for b, c, (us, prefix_masks) in zip(olds, news, draws, strict=True):
                    new = runs[c] & ~prefix_masks[bisect_left(us, thr)]
                    both = runs[b] & new
                    ms.append((runs[b] ^ both) & mask)
                    ps.append((new ^ both) & mask)
                bs = [totals[si][b] for b in olds]
                compare(ms, ps, bs, 2 * loss, cells_b[(loss, si)])
        for si, (name, _mask, _n) in enumerate(sets):
            rows.append(cells_a[si].row(part, setup, 0, name))
        for loss, si, _thr in combos:
            rows.append(cells_b[(loss, si)].row(part, setup, loss, sets[si][0]))
    return rows


def run_job(job: tuple[str, str]) -> list[str]:
    part, setup = job
    if part == "K":
        kth = G["kth"]
        return count_setup(
            "K",
            setup,
            kth["tasks"],
            kth["runs"][setup],
            kth["sets"],
            K_BUDGETS,
            "gate-0|A|",
            "gate-0|flip|",
        )
    tau = G["tau"][setup]
    n = len(tau["tasks"])
    return count_setup(
        "T",
        setup,
        tau["tasks"],
        tau["runs"],
        [("all", (1 << n) - 1, n)],
        TAU_BUDGETS[len(tau["runs"])],
        "gate-1|T|A|",
        "gate-1|T|flip|",
    )


# --------------------------------------------------------------------------
# Self-check of the exact arithmetic against PROOF.md's definitions
# --------------------------------------------------------------------------


def self_check() -> None:
    import random

    examples = {(500, 5): 7, (50, 5): 24, (500, 1): 17}
    for (n, k), want in examples.items():
        if scaled_a(n, k, 1, 1) != want:
            raise SystemExit(f"scaled stake self-check failed at {(n, k)}")
    rnd = random.Random(20261209)
    cases = [(0, 50, 0), (50, 0, 0), (0, 0, 50), (3, 45, 2), (10, 35, 5), (20, 70, 10)]
    for _ in range(8):
        n = rnd.choice((50, 115, 150))
        x = rnd.randrange(0, n // 2)
        y = rnd.randrange(0, n // 2)
        cases.append((x, n - x - y, y))
    stake_cases = [(16, 32), (4, 8, 16, 32), (1,), (32,), (7,), (5, 7, 10), (17, 24)]
    for x, z, y in cases:
        for stakes in stake_cases:
            lo = -200
            hi = 200
            for j in range(-J_MAX, J_MAX + 1):
                if wealth_exact(x, z, y, j, stakes, "block") >= BAR:
                    lo = j
            for j in range(J_MAX, -J_MAX - 1, -1):
                if wealth_exact(x, z, y, j, stakes, "pass") >= BAR:
                    hi = j
            got = (block_end(x, z, y, stakes), -block_end(y, z, x, stakes))
            if got != (lo, hi):
                raise SystemExit(f"self-check failed at {(x, z, y)} stakes {stakes}")


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------


def write_lines(path: str, lines: list[str]) -> None:
    data = sorted(line.encode("ascii") for line in lines)
    with open(path, "wb") as fh:
        for line in data:
            fh.write(line)
            fh.write(b"\n")


def main() -> None:
    ap = argparse.ArgumentParser(description="Gate-1 independent recount")
    ap.add_argument("kth_data")
    ap.add_argument("kth_manifest")
    ap.add_argument("tau_data")
    ap.add_argument("tau_manifest")
    ap.add_argument("out")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--skip-self-check", action="store_true")
    args = ap.parse_args()

    t0 = time.time()
    if not args.skip_self_check:
        self_check()
        _ENDS.clear()
    G["kth"] = load_kth(args.kth_data, args.kth_manifest)
    G["tau"] = load_tau(args.tau_data, args.tau_manifest)
    os.makedirs(args.out, exist_ok=True)

    run_rows = []
    for setup in sorted(G["tau"]):
        tau = G["tau"][setup]
        run_rows.append(
            dump(
                {
                    "setup": setup,
                    "n": len(tau["tasks"]),
                    "run_totals": [r.bit_count() for r in tau["runs"]],
                }
            )
        )
    write_lines(os.path.join(args.out, "runs.jsonl"), run_rows)

    jobs = [("K", s) for s in G["kth"]["setups"]] + [("T", s) for s in sorted(G["tau"])]
    count_rows: list[str] = []
    done = 0
    ctx = mp.get_context("fork")
    with ctx.Pool(args.workers) as pool:
        for rows in pool.imap_unordered(run_job, jobs, chunksize=1):
            count_rows.extend(rows)
            done += 1
            print(
                f"[{time.time() - t0:7.1f}s] {done}/{len(jobs)} jobs", file=sys.stderr, flush=True
            )
    write_lines(os.path.join(args.out, "counts.jsonl"), count_rows)
    print(
        f"done in {time.time() - t0:.1f}s: {len(count_rows)} count rows, {len(run_rows)} run rows",
        file=sys.stderr,
    )
    for name in ("counts.jsonl", "runs.jsonl"):
        with open(os.path.join(args.out, name), "rb") as fb:
            print(hashlib.sha256(fb.read()).hexdigest() + "  " + name)


if __name__ == "__main__":
    main()

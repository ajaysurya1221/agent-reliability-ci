"""U1 on made-up collections: null behaviour with unequal tasks, dependence between comparisons, power.
Reduced scale: REFS reference studies and FC forecast campaigns (the plan uses 199 and 1000)."""

import sys, random, math, time, json, bisect
from simlib import *

M = 48
PVALS = [0.0, 0.1, 0.3, 0.5, 0.7, 0.9, 1.0]
PILOT = {"an-agent": 0.215, "oa-agent": 0.123, "an-tool": 0.047, "oa-tool": 0.153}
# cell: n, other configs (name, loss points)
CELLS = {
    "an-agent": (96, [("bare", 0.0), ("effort", 1.0), ("old", 4.0)]),
    "an-tool": (500, [("effort", 1.0)]),
    "oa-agent": (96, [("swap", 7.0), ("effort", 1.0)]),
    "oa-tool": (500, [("swap", 7.0)]),
}
CLASSC = {
    "an-agent": [
        ("bare", "bare", 0),
        ("effort", "effort", 0),
        ("downgrade", "old", 0),
        ("upgrade", "old", 1),
    ],
    "an-tool": [("effort", "effort", 0)],
    "oa-agent": [("swap", "swap", 0), ("unswap", "swap", 1), ("effort", "effort", 0)],
    "oa-tool": [("swap", "swap", 0), ("unswap", "swap", 1)],
}
FIRST = list(range(24))
SECOND = list(range(24, 48))
LATE = {c: draws(c, 5, "late", SECOND) for c in CELLS}


def classes(n, flaky_share):
    nf = round(n * flaky_share)
    per = [nf // 5 + (1 if i < nf % 5 else 0) for i in range(5)]
    zeros = round(n * 0.16)
    return [zeros] + per + [n - zeros - nf]


def make_study(rng, sigma, hetero=True):
    """per cell: dict comparison -> list of (minus, plus) per round."""
    out = {}
    rnd = rng.random
    for cell, (n, others) in CELLS.items():
        cnt = classes(n, PILOT[cell])
        pbar = sum(c * p for c, p in zip(cnt, PVALS)) / n
        ptask = [p for c, p in zip(cnt, PVALS) for _ in range(c)]
        if not hetero:
            ptask = None
        names = ["base-1", "base-2"] + [o for o, _ in others]
        loss = {"base-1": 0.0, "base-2": 0.0, **dict(others)}
        comp = {"same": [], "planted-2": [], "planted-5": [], "planted-10": []}
        for name, _, _ in CLASSC[cell]:
            comp[name] = []
        rows = []  # per round: (b1 list, b2 list, u list, others dict)
        P = 0
        for r in range(M):
            res = {}
            for name in names:
                d = rng.gauss(0, sigma) if sigma else 0.0
                qs = {}
                for p in PVALS:
                    p2 = p * (1 - loss[name] / 100 / pbar)
                    q = p2 * (1 + d / pbar) if d < 0 else p2 + (1 - p2) * d / (1 - pbar)
                    qs[p] = min(1.0, max(0.0, q))
                res[name] = [rnd() < qs[p] for p in ptask]
            u = [rnd() for _ in range(n)]
            P += sum(res["base-2"])
            rows.append((res, u))
        f = {L: L * M * n / (100 * P) for L in (2, 5, 10)}
        for res, u in rows:
            b1, b2 = res["base-1"], res["base-2"]
            mi = sum(1 for x, y in zip(b1, b2) if x and not y)
            pl = sum(1 for x, y in zip(b1, b2) if y and not x)
            comp["same"].append((mi, pl))
            for L in (2, 5, 10):
                fl = f[L]
                new = [y and uu >= fl for y, uu in zip(b2, u)]
                comp[f"planted-{L}"].append(
                    (
                        sum(1 for x, y in zip(b1, new) if x and not y),
                        sum(1 for x, y in zip(b1, new) if y and not x),
                    )
                )
            for name, cfg, mirror in CLASSC[cell]:
                o = res[cfg]
                mi = sum(1 for x, y in zip(b1, o) if x and not y)
                pl = sum(1 for x, y in zip(b1, o) if y and not x)
                comp[name].append((pl, mi) if mirror else (mi, pl))
        out[cell] = comp
    return out


_CDF = {}


def binom_cdf(n, p):
    key = (n, p)
    t = _CDF.get(key)
    if t is None:
        if p <= 0:
            t = [1.0]
        elif p >= 1:
            t = [0.0] * n + [1.0]
        else:
            q = 1 - p
            pm = q**n
            acc = pm
            t = [acc]
            if pm == 0.0:  # underflow guard: fall back to logs
                import math as m

                t = []
                acc = 0.0
                for x in range(n + 1):
                    acc += m.exp(
                        m.lgamma(n + 1)
                        - m.lgamma(x + 1)
                        - m.lgamma(n - x + 1)
                        + x * m.log(p)
                        + (n - x) * m.log(q)
                    )
                    t.append(acc)
                    if acc > 1 - 1e-13:
                        break
            else:
                x = 0
                while acc < 1 - 1e-13 and x < n:
                    pm *= (n - x) / (x + 1) * p / q
                    x += 1
                    acc += pm
                    t.append(acc)
        if len(_CDF) > 200000:
            _CDF.clear()
        _CDF[key] = t
    return t


def sampler(rng, n, l, g):
    """Returns a function drawing (minus, plus) of one round of n iid pairs."""
    tot = l + g
    if tot <= 0:
        return lambda: (0, 0)
    cd = binom_cdf(n, tot)
    share = l / tot
    rnd = rng.random
    bl = bisect.bisect_left
    sub = {}

    def draw():
        d = bl(cd, rnd())
        if d >= len(cd):
            d = len(cd) - 1
        if d == 0:
            return (0, 0)
        t = sub.get(d)
        if t is None:
            t = binom_cdf(d, share)
            sub[d] = t
        m = bl(t, rnd())
        if m > d:
            m = d
        return (m, d - m)

    return draw


def verdict(xb, xp, n, rounds):
    minus = plus = tot = 0
    bx, by, bz = xb
    px, py, pz = xp
    for dm, dp in rounds:
        minus += dm
        plus += dp
        tot += n
        z = tot - minus - plus
        if minus * bx + z * by + plus * bz >= LOG40:
            return 0
        if minus * px + z * py + plus * pz >= LOG40:
            return 1
    return 2


def forecast(draw, xb, xp, n, fc):
    tally = [0, 0, 0]
    for _ in range(fc):
        tally[verdict(xb, xp, n, [draw() for _ in range(5)])] += 1
    return tally


def observed(xb, xp, n, per_round, sets):
    tally = [0, 0, 0]
    for ch in sets:
        tally[verdict(xb, xp, n, [per_round[r] for r in ch])] += 1
    return tally


def err(F, O, fc):
    return max(abs(F[i] / fc - O[i] / 200) for i in range(3))


def check(rng, cell, n, per_round, refs, fc, stop=20):
    a = stake_unit(n, 5)
    blk, pas = tables(a)
    xb, xp = blk[4], pas[10]
    h = len(FIRST)
    l = sum(per_round[r][0] for r in FIRST) / (n * h)
    g = sum(per_round[r][1] for r in FIRST) / (n * h)
    F = forecast(sampler(rng, n, l, g), xb, xp, n, fc)
    O = observed(xb, xp, n, per_round, LATE[cell])
    e = err(F, O, fc)
    if e == 0.0:
        return dict(F=F, O=O, e=0.0, ge=refs, done=refs, p=1.0)
    ge = 0
    done = 0
    dr = sampler(rng, n, l, g)
    for q in range(refs):
        st = [dr() for _ in range(M)]
        lq = sum(st[r][0] for r in FIRST) / (n * h)
        gq = sum(st[r][1] for r in FIRST) / (n * h)
        Fq = forecast(sampler(rng, n, lq, gq), xb, xp, n, fc)
        Oq = observed(xb, xp, n, st, LATE[cell])
        ge += err(Fq, Oq, fc) >= e - 1e-12
        done += 1
        if ge >= stop:
            break
    p = (1 + ge) / (refs + 1) if done == refs else None  # None: p above (1+stop)/(refs+1), censored
    return dict(F=F, O=O, e=round(e, 4), ge=ge, done=done, p=p)


if __name__ == "__main__":
    R = int(sys.argv[1])
    sigma = float(sys.argv[2]) / 100
    refs = int(sys.argv[3])
    fc = int(sys.argv[4])
    seed = int(sys.argv[5])
    budget = float(sys.argv[6]) if len(sys.argv) > 6 else 1e9
    rng = random.Random(seed)
    t0 = time.time()
    for i in range(R):
        if time.time() - t0 > budget:
            break
        st = make_study(rng, sigma)
        rec = {"sigma": sigma * 100, "refs": refs, "fc": fc, "cmp": {}}
        for cell, (n, _) in CELLS.items():
            for name, per_round in st[cell].items():
                rec["cmp"][cell + "|" + name] = check(rng, cell, n, per_round, refs, fc)
        rec["sec"] = round(time.time() - t0, 1)
        print(json.dumps(rec), flush=True)

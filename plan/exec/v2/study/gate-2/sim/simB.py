"""V2 / D1 / D2 detection and the shift-size statement, on made-up per-task records."""

import sys, random, math, time, json
from simlib import *

CELLS = [
    ("an-agent", 96, 5),
    ("an-tool", 500, 3),
    ("oa-agent", 96, 4),
    ("oa-tool", 500, 3),
]  # name, n, configs (first two are base-1, base-2)
PVALS = [0.0, 0.1, 0.3, 0.5, 0.7, 0.9, 1.0]
M = 48
RANGE = list(range(M))
PILOT = {"an-agent": 0.215, "oa-agent": 0.123, "an-tool": 0.047, "oa-tool": 0.153}
Q10 = 35.081498  # chi-square 10th percentile, 47 df
DRAWS = {c: draws(c, 5) for c, _, _ in CELLS}


def classes(n, flaky_share):
    nf = round(n * flaky_share)
    per = [nf // 5 + (1 if i < nf % 5 else 0) for i in range(5)]
    zeros = round(n * 0.16)
    return [zeros] + per + [n - zeros - nf]


def var(xs):
    m = len(xs)
    s1 = sum(xs)
    s2 = sum(x * x for x in xs)
    return (m * s2 - s1 * s1) / (m * (m - 1))


def tstat(cell, n, minus, plus):
    a = stake_unit(n, 5)
    t = 0
    for ch in DRAWS[cell]:
        _, lo, hi = campaign(a, n, [(minus[r], plus[r]) for r in ch])
        t += lo if lo > -hi else -hi
    return t


def one(rng, flaky, sigma, round_sigma, versions, only_an=False):
    rec = {"series": []}
    cellsdata = []
    real = {"D1": 0.0, "D2": 0.0, "V2": 0}
    tcell = {}
    for cell, n, nc in CELLS:
        sg = sigma if (not only_an or cell.startswith("an-")) else 0.0
        cnt = classes(n, PILOT[cell] if flaky < 0 else flaky)
        pbar = sum(c * p for c, p in zip(cnt, PVALS)) / n
        ptask = [p for c, p in zip(cnt, PVALS) for _ in range(c)]
        # q[c][r][class]
        out = [[None] * nc for _ in range(n)]  # out[t][c] = list over rounds
        tot = [[0] * M for _ in range(nc)]
        shared = [rng.gauss(0, round_sigma) if round_sigma else 0.0 for _ in range(M)]
        for c in range(nc):
            qs = []
            for r in range(M):
                d = (rng.gauss(0, sg) if sg else 0.0) + shared[r]
                row = {}
                for p in PVALS:
                    q = p * (1 + d / pbar) if d < 0 else p + (1 - p) * d / (1 - pbar)
                    row[p] = min(1.0, max(0.0, q))
                qs.append(row)
            rnd = rng.random
            for t in range(n):
                p = ptask[t]
                o = [1 if rnd() < qs[r][p] else 0 for r in range(M)]
                out[t][c] = o
        # series
        E = [0.0] * nc
        devs = [[] for _ in range(n)]
        dl = [[] for _ in range(n)]
        Ed = 0.0
        minus = [0] * M
        plus = [0] * M
        for t in range(n):
            for c in range(nc):
                o = out[t][c]
                s = sum(o)
                if 0 < s < M:
                    E[c] += s * (M - s) / (M * (M - 1))
                    maj = 1 if 2 * s > M else 0
                    dv = 1 - 2 * maj
                    for r in range(M):
                        if o[r] != maj:
                            devs[t].append((c, r, dv))
                            tot[c][r] += dv
            o1, o2 = out[t][0], out[t][1]
            dd = [o2[r] - o1[r] for r in range(M)]
            if any(dd):
                Ed += var(dd)
                for r in range(M):
                    if dd[r] < 0:
                        minus[r] += 1
                        dl[t].append((r, -1))
                    elif dd[r] > 0:
                        plus[r] += 1
                        dl[t].append((r, 1))
        for c in range(nc):
            s2 = var(tot[c])
            if E[c] > 0:
                real["D1"] += s2 / E[c]
            upper = s2 * (M - 1) / Q10 - E[c]
            rec["series"].append(
                (
                    "D1",
                    cell,
                    c,
                    s2,
                    E[c],
                    upper * 1e4 > n * n,
                    100 * math.sqrt(max(0, upper)) / n,
                    100 * math.sqrt(max(0, s2 - E[c])) / n,
                    100 * math.sqrt(max(0, s2 * (M - 1) / Q10)) / n,
                )
            )
        dser = [plus[r] - minus[r] for r in range(M)]
        s2 = var(dser)
        if Ed > 0:
            real["D2"] += s2 / Ed
        upper = s2 * (M - 1) / Q10 - Ed
        rec["series"].append(
            (
                "D2",
                cell,
                0,
                s2,
                Ed,
                upper * 1e4 > n * n,
                100 * math.sqrt(max(0, upper)) / n,
                100 * math.sqrt(max(0, s2 - Ed)) / n,
                0,
            )
        )
        tcell[cell] = tstat(cell, n, minus, plus)
        cellsdata.append((cell, n, nc, E, Ed, devs, dl))
    real["V2"] = sum(tcell.values())
    if versions == 0:
        return rec
    ge = {"D1": 0, "D2": 0, "V2": 0}
    gecell = {c: 0 for c, _, _ in CELLS}
    ge500 = 0
    ge96 = 0
    for v in range(versions):
        got = {"D1": 0.0, "D2": 0.0}
        tv = {}
        for cell, n, nc, E, Ed, devs, dl in cellsdata:
            tot = [[0] * M for _ in range(nc)]
            minus = [0] * M
            plus = [0] * M
            for t in range(n):
                if devs[t] or dl[t]:
                    perm = rng.sample(RANGE, M)
                    for c, r, dv in devs[t]:
                        tot[c][perm[r]] += dv
                    for r, sgn in dl[t]:
                        if sgn < 0:
                            minus[perm[r]] += 1
                        else:
                            plus[perm[r]] += 1
            for c in range(nc):
                if E[c] > 0:
                    got["D1"] += var(tot[c]) / E[c]
            if Ed > 0:
                got["D2"] += var([plus[r] - minus[r] for r in range(M)]) / Ed
            tv[cell] = tstat(cell, n, minus, plus)
            gecell[cell] += tv[cell] >= tcell[cell]
        ge["D1"] += got["D1"] >= real["D1"]
        ge["D2"] += got["D2"] >= real["D2"]
        ge["V2"] += sum(tv.values()) >= real["V2"]
        ge500 += tv["an-tool"] + tv["oa-tool"] >= tcell["an-tool"] + tcell["oa-tool"]
        ge96 += tv["an-agent"] + tv["oa-agent"] >= tcell["an-agent"] + tcell["oa-agent"]
    rec["p"] = {k: (1 + x) / (versions + 1) for k, x in ge.items()}
    rec["pcell"] = {k: (1 + x) / (versions + 1) for k, x in gecell.items()}
    rec["p500"] = (1 + ge500) / (versions + 1)
    rec["p96"] = (1 + ge96) / (versions + 1)
    return rec


if __name__ == "__main__":
    flaky = float(sys.argv[1])
    R = int(sys.argv[2])
    versions = int(sys.argv[3])
    sigma = float(sys.argv[4]) / 100
    rs = float(sys.argv[5]) / 100
    only_an = len(sys.argv) > 6 and sys.argv[6] == "an"
    rng = random.Random(77 + int(sigma * 1e4) + 13 * int(rs * 1e4) + versions)
    t0 = time.time()
    recs = [one(rng, flaky, sigma, rs, versions, only_an) for _ in range(R)]
    out = {
        "flaky": flaky,
        "R": R,
        "versions": versions,
        "run_shift_pts": sigma * 100,
        "round_shift_pts": rs * 100,
        "only_an": only_an,
        "seconds": round(time.time() - t0),
    }
    if versions:
        for k in ("D1", "D2", "V2"):
            out[k + "_flag_rate"] = sum(r["p"][k] <= 0.05 for r in recs) / R
        out["V2_cell_p<=.05"] = {
            c: sum(r["pcell"][c] <= 0.05 for r in recs) / R for c, _, _ in CELLS
        }
        out["V2_500only_flag"] = sum(r["p500"] <= 0.05 for r in recs) / R
        out["V2_96only_flag"] = sum(r["p96"] <= 0.05 for r in recs) / R
        out["V2_p_median"] = sorted(r["p"]["V2"] for r in recs)[R // 2]
    # shift statement
    for test in ("D1", "D2"):
        for n, _, _ in CELLS:
            ser = [
                s
                for r in recs
                for s in r["series"]
                if s[0] == test and s[1] == n and (test == "D2" or s[2] < 2)
            ]
            ne = sum(s[5] for s in ser) / len(ser)
            ups = sorted(s[6] for s in ser)
            est = sorted(s[7] for s in ser)
            true = (
                sigma**2 * (2 if test == "D2" else 1) + (rs**2 if test == "D1" else 0)
            ) ** 0.5 * 100
            cover = sum(s[6] >= true for s in ser) / len(ser)
            out[f"{test}_{n}"] = dict(
                series=len(ser),
                mean_E=round(sum(s[4] for s in ser) / len(ser), 2),
                not_excluded=round(ne, 3),
                upper_q10_50_90=[round(ups[int(len(ups) * q)], 2) for q in (0.1, 0.5, 0.9)],
                est_q50_90=[round(est[int(len(est) * q)], 2) for q in (0.5, 0.9)],
                est_zero=round(sum(e == 0 for e in est) / len(est), 3),
                true_shift_pts=round(true, 2),
                upper_covers_true=round(cover, 3),
            )
    print(json.dumps(out), flush=True)

"""V1 / V1-blocks / V3 operating characteristics on made-up collections (48 rounds, 4 cells)."""

import sys, random, math, time, json
from simlib import *

CELLS = [("an-agent", 96), ("oa-agent", 96), ("an-tool", 500), ("oa-tool", 500)]
PVALS = [0.0, 0.1, 0.3, 0.5, 0.7, 0.9, 1.0]


def classes(n, flaky_share):
    nf = round(n * flaky_share)
    per = [nf // 5 + (1 if i < nf % 5 else 0) for i in range(5)]
    zeros = round(n * 0.16)
    return [zeros] + per + [n - zeros - nf]


def multinomial(rng, n, probs):
    out = []
    rest = n
    left = 1.0
    for p in probs[:-1]:
        if rest == 0 or p <= 0:
            out.append(0)
        else:
            q = min(1.0, p / left)
            x = rng.binomialvariate(rest, q) if q < 1.0 else rest
            out.append(x)
            rest -= x
        left -= p
        if left <= 1e-15:
            left = 1e-15
    out.append(rest)
    return out


DRAWS = {c: draws(c, 5) for c, _ in CELLS}
BLOCKS = blocks(48, 5)
LOSSES = (0, 2, 5, 10)


def study(rng, flaky, sigma, M=48):
    """Returns per cell, per loss L: list of per-round (minus, plus)."""
    out = {}
    for cell, n in CELLS:
        cnt = classes(n, flaky)
        pbar = sum(c * p for c, p in zip(cnt, PVALS)) / n
        f = [L / 100 / pbar for L in (2, 5, 10)]
        bins = [f[0], f[1] - f[0], f[2] - f[1], 1 - f[2]]
        rounds = {L: [] for L in LOSSES}
        for _ in range(M):
            d1 = rng.gauss(0, sigma) if sigma else 0.0
            d2 = rng.gauss(0, sigma) if sigma else 0.0
            mi = {L: 0 for L in LOSSES}
            pl = {L: 0 for L in LOSSES}
            for c, p in zip(cnt, PVALS):
                q1 = p * (1 + d1 / pbar) if d1 < 0 else p + (1 - p) * d1 / (1 - pbar)
                q2 = p * (1 + d2 / pbar) if d2 < 0 else p + (1 - p) * d2 / (1 - pbar)
                q1 = min(1.0, max(0.0, q1))
                q2 = min(1.0, max(0.0, q2))
                if q1 == 0.0 and q2 == 0.0:
                    continue
                # categories: oldP newF | oldP newP bin0..3 | oldF newF | oldF newP bin0..3
                probs = (
                    [q1 * (1 - q2)]
                    + [q1 * q2 * b for b in bins]
                    + [(1 - q1) * q2 * b for b in bins]
                    + [(1 - q1) * (1 - q2)]
                )
                x = multinomial(rng, c, probs)
                pf = x[0]
                pp = x[1:5]
                fp = x[5:9]
                for idx, L in enumerate(LOSSES):
                    mi[L] += pf + sum(pp[:idx])
                    pl[L] += sum(fp[idx:])
            for L in LOSSES:
                rounds[L].append((mi[L], pl[L]))
        out[cell] = rounds
    return out


def run(flaky, sigma, R, seed):
    rng = random.Random(seed)
    # tallies
    keys = [(n, L) for n in (96, 500) for L in LOSSES]
    S = {k: dict(more=0, less=0, more_ge=0, less_le=0, block=0, passv=0, draws=0) for k in keys}
    pooled_counts = {k: [] for k in keys}  # (more, less) strict per study
    pooled_ge = {k: [] for k in keys}
    cellmax = []  # max over cells of per-cell same count (max of more, less)
    blk = []  # (more, less) over 36 blocks, class A
    blk_ge = []
    for _ in range(R):
        st = study(rng, flaky, sigma)
        pc = {k: [0, 0] for k in keys}
        pg = {k: [0, 0] for k in keys}
        bm = bl = bmg = blg = 0
        cm = {}
        for cell, n in CELLS:
            a = stake_unit(n, 5)
            for L in LOSSES:
                rr = st[cell][L]
                more = less = mg = lg = 0
                for ch in DRAWS[cell]:
                    v, lo, hi = campaign(a, n, [rr[r] for r in ch])
                    more += lo > 2 * L
                    less += hi < 2 * L
                    mg += lo >= 2 * L
                    lg += hi <= 2 * L
                    S[(n, L)]["block"] += v == "B"
                    S[(n, L)]["passv"] += v == "P"
                S[(n, L)]["more"] += more
                S[(n, L)]["less"] += less
                S[(n, L)]["more_ge"] += mg
                S[(n, L)]["less_le"] += lg
                S[(n, L)]["draws"] += 200
                pc[(n, L)][0] += more
                pc[(n, L)][1] += less
                pg[(n, L)][0] += mg
                pg[(n, L)][1] += lg
                if L == 0:
                    cm[cell] = (more, less)
                    for ch in BLOCKS:
                        v, lo, hi = campaign(a, n, [rr[r] for r in ch])
                        bm += lo > 0
                        bl += hi < 0
                        bmg += lo >= 0
                        blg += hi <= 0
        for k in keys:
            pooled_counts[k].append(tuple(pc[k]))
            pooled_ge[k].append(tuple(pg[k]))
        cellmax.append(cm)
        blk.append((bm, bl))
        blk_ge.append((bmg, blg))
    res = {"flaky": flaky, "sigma_points": sigma * 100, "R": R}
    for k in keys:
        s = S[k]
        d = s["draws"]
        cnts = pooled_counts[k]
        mets = [40 * m <= 400 and 40 * l <= 400 for m, l in cnts]
        mets_ge = [40 * m <= 400 and 40 * l <= 400 for m, l in pooled_ge[k]]
        mm = [m for m, l in cnts]
        mean = sum(mm) / R
        var = sum((x - mean) ** 2 for x in mm) / (R - 1)
        p = s["more"] / d
        res[f"n{k[0]}_L{k[1]}"] = dict(
            more=round(100 * s["more"] / d, 3),
            less=round(100 * s["less"] / d, 3),
            more_ge=round(100 * s["more_ge"] / d, 3),
            less_le=round(100 * s["less_le"] / d, 3),
            block=round(100 * s["block"] / d, 2),
            passv=round(100 * s["passv"] / d, 2),
            met=round(sum(mets) / R, 3),
            met_ge=round(sum(mets_ge) / R, 3),
            more_count_sd=round(var**0.5, 2),
            binom_sd=round((400 * p * (1 - p)) ** 0.5, 2),
            more_zero=round(sum(x == 0 for x in mm) / R, 3),
            more_q=[sorted(mm)[int(R * q)] for q in (0.05, 0.5, 0.95)],
        )
    v1 = [all(40 * c <= 400 for c in pooled_counts[(n, 0)][i]) for i in range(R) for n in (96,)]
    head = []
    for i in range(R):
        head.append(all(40 * c <= 400 for k in keys for c in pooled_counts[k][i]))
    res["headline_stayed"] = round(sum(head) / R, 3)
    res["headline_stayed_ge"] = round(
        sum(all(40 * c <= 400 for k in keys for c in pooled_ge[k][i]) for i in range(R)) / R, 3
    )
    res["V1_both_ge"] = round(
        sum(all(40 * c <= 400 for n in (96, 500) for c in pooled_ge[(n, 0)][i]) for i in range(R))
        / R,
        3,
    )
    res["lines_failed_ge"] = {
        str(k): sum(not all(40 * c <= 400 for c in pooled_ge[k][i]) for i in range(R)) for k in keys
    }
    res["V1_both"] = round(
        sum(
            all(40 * c <= 400 for n in (96, 500) for c in pooled_counts[(n, 0)][i])
            for i in range(R)
        )
        / R,
        3,
    )
    res["V1blocks_met"] = round(sum(m < 4 and l < 4 for m, l in blk) / R, 3)
    res["V1blocks_met_ge"] = round(sum(m < 4 and l < 4 for m, l in blk_ge) / R, 3)
    res["block_rate_more"] = round(100 * sum(m for m, l in blk) / (36 * R), 3)
    # pooling hides a cell: V1 met at a size while one cell of that size has > 5 of 200 on a side
    hid = 0
    anycell = 0
    for i in range(R):
        cm = cellmax[i]
        for pair in ((("an-agent", "oa-agent"), 96), (("an-tool", "oa-tool"), 500)):
            over = any(max(cm[c]) > 5 for c in pair[0])
            met = all(40 * c <= 400 for c in pooled_counts[(pair[1], 0)][i])
            anycell += over
            hid += over and met
    res["cell_over_2.5pct_but_size_met"] = [hid, anycell]
    return res


if __name__ == "__main__":
    flaky = float(sys.argv[1])
    R = int(sys.argv[2])
    sigmas = [float(x) for x in sys.argv[3:]]
    for s in sigmas:
        t0 = time.time()
        res = run(flaky, s / 100, R, seed=1000 + int(s * 10))
        res["seconds"] = round(time.time() - t0)
        print(json.dumps(res), flush=True)

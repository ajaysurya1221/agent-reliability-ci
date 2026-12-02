"""Independent Forward 1 recount. Run from any directory with Python and NumPy."""

import hashlib
import json
import math
import time
from fractions import Fraction
from functools import cache
from pathlib import Path
from statistics import NormalDist

import numpy as np


OUT = Path(__file__).resolve().parent / "recount.json"
BLOCK_SIZE = 10_000
MAX_R = 150
TASKS = 12
DESIGNS = ("F", "P4", "O4")
GUESSES = (5, 20, 50)
MUS = (-300, -200, -110, -100, -90, 0, 100)
SHARES = (0, 5, 20, 50, 100)
PASS, BLOCK, INCONCLUSIVE = 1, -1, 0
BOUNDARY = -0.1
LOG_THRESHOLD = math.log(40)
CRITICAL = NormalDist().inv_cdf(1 - 0.05 / 36)


def truths(mus):
    return ((mu, s, layout) for mu in mus for s in SHARES for layout in ("same", "split"))


def label(truth):
    mu, share, layout = truth
    return f"mu={mu}|s={share}|{layout}"


def task_cutpoints(truth):
    mu_int, share, layout = truth
    mu = mu_int / 1000
    untied = abs(mu) + (1 - abs(mu)) * share / 100
    mass = np.array([(untied - mu) / 2, 1 - untied, (untied + mu) / 2])
    if layout == "same":
        lower = upper = mass
    else:
        minus = min(mass[0], 0.5)
        tie = min(mass[1], 0.5 - minus)
        lower = np.array([2 * minus, 2 * tie, 1 - 2 * minus - 2 * tie])
        upper = 2 * mass - lower
    minus, plus = np.repeat(np.stack([lower, upper], axis=1)[[0, 2]], 6, axis=1)
    return np.rint(100000 * minus).astype(np.int32), 100000 - np.rint(100000 * plus).astype(np.int32)


def counts(phase, truth, block, cap):
    payload = f"forward-1|{phase}|{label(truth)}|{block}".encode()
    seed = int.from_bytes(hashlib.sha256(payload).digest()[:16], "big")
    rng = np.random.Generator(np.random.PCG64(seed))
    draws = rng.integers(0, 100000, size=(BLOCK_SIZE, MAX_R, TASKS), dtype=np.int32)
    u = draws[:, :cap, :]
    minus_at, plus_at = task_cutpoints(truth)

    def cumulative(mask):
        by_round = mask.sum(axis=2, dtype=np.int16)
        return np.ascontiguousarray(by_round.cumsum(axis=1, dtype=np.int16).T)

    return cumulative(u < minus_at), cumulative(u >= plus_at)


def tango(minus, plus):
    n = (TASKS * np.arange(1, len(minus) + 1, dtype=np.float64))[:, None]
    d = (plus - minus) / n
    q = (plus + minus) / n
    b = BOUNDARY
    linear = q + d * b
    constant = d * b - (1 - q) * b**2
    restricted = np.clip((linear + np.sqrt(np.maximum(0, linear**2 - 4 * constant))) / 2, 0.1, 1)
    z = np.sqrt(n) * (d - b) / np.sqrt(restricted - b**2)
    return np.round(z, 9)


@cache
def schedule(design, size):
    rounds = (size,) if design == "F" else sorted({(j * size + 3) // 4 for j in range(1, 5)})
    return tuple((r, 1 / math.sqrt(r / size) if design == "O4" else 1.0) for r in rounds)


def calibrate():
    cutoffs = {(d, r): [-math.inf, -math.inf] for d in DESIGNS for r in range(1, MAX_R + 1)}
    streams = 100_000
    rank = streams - 2301
    for truth in truths((-100,)):
        scores = np.empty((MAX_R, streams))
        for block in range(streams // BLOCK_SIZE):
            start = block * BLOCK_SIZE
            scores[:, start : start + BLOCK_SIZE] = tango(*counts("calibrate", truth, block, MAX_R))
        for (design, size), cut in cutoffs.items():
            looks = schedule(design, size)
            r, h = looks[0]
            high = scores[r - 1] / h
            low = -high
            for r, h in looks[1:]:
                scaled = scores[r - 1] / h
                np.maximum(high, scaled, out=high)
                np.maximum(low, -scaled, out=low)
            for side, maxima in enumerate((high, low)):
                maxima.partition(rank)
                cut[side] = max(cut[side], float(maxima[rank]))
    return cutoffs


def rival(scores, design, size, cut):
    verdict = np.zeros(scores.shape[1], dtype=np.int8)
    stop = np.full(scores.shape[1], size, dtype=np.int16)
    for r, h in schedule(design, size):
        scaled = scores[r - 1] / h
        active = verdict == INCONCLUSIVE
        passed = active & (scaled > cut[0])
        blocked = active & ~passed & (-scaled > cut[1])
        verdict[passed] = PASS
        verdict[blocked] = BLOCK
        stop[passed | blocked] = r
    return verdict, stop


def choose_plans(cutoffs):
    plans = {}
    for guess in GUESSES:
        samples = {}
        sufficient = np.ones(MAX_R, dtype=bool)
        for mu, target in ((0, PASS), (-200, BLOCK)):
            score_blocks = []
            right_at_round = np.zeros(MAX_R + 1, dtype=np.int64)
            for j in range(2):
                m, p = counts("plan", (mu, guess, "same"), j, MAX_R)
                score_blocks.append(tango(m, p))
                verdict, first, _ = arci(m, p)
                right_at_round += np.bincount(first[verdict == target], minlength=MAX_R + 1)
            samples[mu] = np.concatenate(score_blocks, axis=1)
            sufficient &= right_at_round[1:].cumsum() >= 16_000
        caps = np.flatnonzero(sufficient) + 1
        plans[f"ARCI|s={guess}"] = dict(
            cap=int(caps[0]) if caps.size else MAX_R, marked=not bool(caps.size)
        )
        for design in DESIGNS:
            for size in range(1, MAX_R + 1):
                cut = cutoffs[design, size]
                meets = all(
                    np.count_nonzero(rival(samples[mu], design, size, cut)[0] == target) >= 16_000
                    for mu, target in ((0, PASS), (-200, BLOCK))
                )
                if meets:
                    break
            plans[f"{design}|s={guess}"] = dict(
                design=design, guess=guess, R=size, c_plus=cut[0], c_minus=cut[1], marked=not meets
            )
    return plans


def factors(direction, stake):
    delta = Fraction(1, 10)
    multiplier = stake / (1 - delta) if direction == PASS else -stake / (1 + delta)
    return tuple(1 + multiplier * (d + delta) for d in (-1, 0, 1))


STAKES = (Fraction(1, 4), Fraction(1, 2))
FACTORS = {side: [factors(side, q) for q in STAKES] for side in (PASS, BLOCK)}
LOGS = {side: np.log(np.array(rows, dtype=np.float64)) for side, rows in FACTORS.items()}


def crossed(side, m, z, p):
    a, b = [u * m + v * z + w * p for u, v, w in LOGS[side]]
    wealth = np.logaddexp(a, b) - math.log(2)
    hit = wealth >= LOG_THRESHOLD
    near = np.abs(wealth - LOG_THRESHOLD) <= 1e-9
    for i in np.flatnonzero(near):
        total = sum(
            u ** int(m[i]) * v ** int(z[i]) * w ** int(p[i]) for u, v, w in FACTORS[side]
        )
        hit[i] = total >= 80
    return hit, near


def arci(minus, plus):
    cap, streams = minus.shape
    stop = np.full(streams, cap + 1, dtype=np.int16)
    verdict = np.zeros(streams, dtype=np.int8)
    active = np.arange(streams)
    near_by_round = np.zeros(cap, dtype=np.int64)
    for r in range(1, cap + 1):
        if not active.size:
            break
        m, p = minus[r - 1, active], plus[r - 1, active]
        z = TASKS * r - m - p
        passed, near_pass = crossed(PASS, m, z, p)
        blocked, near_block = crossed(BLOCK, m, z, p)
        near_by_round[r - 1] = np.count_nonzero(near_pass | near_block)
        ended = passed | blocked
        stop[active[ended]] = r
        verdict[active[blocked]] = BLOCK
        verdict[active[passed]] = PASS
        active = active[~ended]
    return verdict, stop, near_by_round.cumsum()


@cache
def upper_cp(x, n=200_000):
    """Invert the lower binomial tail, summing masses downwards from x."""
    alpha = 0.05 / 240
    if x == n:
        return 1.0
    if x == 0:
        return -math.expm1(math.log(alpha) / n)
    log_choose = math.lgamma(n + 1) - math.lgamma(x + 1) - math.lgamma(n - x + 1)
    k = np.arange(x, 0, -1, dtype=np.float64)
    adjacent = k / (n - k + 1)
    lo, hi = x / n, 1.0
    for _ in range(54):
        p = (lo + hi) / 2
        if p == lo or p == hi:
            break
        log_mass = log_choose + x * math.log(p) + (n - x) * math.log1p(-p)
        log_tail = log_mass + math.log1p(np.cumprod(adjacent * ((1 - p) / p)).sum())
        if log_tail < math.log(alpha):
            hi = p
        else:
            lo = p
    return (lo + hi) / 2


def tally(verdict, stop, phase):
    passed = int(np.count_nonzero(verdict == PASS))
    blocked = int(np.count_nonzero(verdict == BLOCK))
    measures = dict(PASS=passed, BLOCK=blocked)
    if phase == "evaluate":
        measures.update(INCONCLUSIVE=verdict.size - passed - blocked, sum_rounds=int(stop.sum()))
    return measures


def add_to(target, additions):
    for key, value in additions.items():
        target[key] = target.get(key, 0) + value


def sample_moments(va, sa, vv, sv, mu):
    # Integer tenths preserve the paired round differences through accumulation.
    values = {"X1": 10 * sa - 9 * sv, "X2": 10 * sv - 9 * sa}
    if mu != -100:
        correct = PASS if mu > -100 else BLOCK
        values["G"] = (va == correct).astype(np.int8) - (vv == correct).astype(np.int8)
    result = {}
    for key, vector in values.items():
        result[key] = (int(vector.sum()), int(np.square(vector, dtype=np.int64).sum()))
    return result


def outcome(moments):
    n = 20_000
    limits = {}
    for metric in ("X1", "X2", "G"):
        scale = 1 if metric == "G" else 10
        means, variances = [], []
        for entry in moments.values():
            if metric in entry:
                total, squares = entry[metric]
                means.append(total / (n * scale))
                variances.append((n * squares - total**2) / (n**2 * (n - 1) * scale**2))
        center = math.fsum(means) / len(means)
        width = CRITICAL * math.sqrt(math.fsum(variances)) / len(means)
        limits[metric] = (center - width, center + width)
    if limits["X1"][1] <= 0 and limits["G"][0] >= -0.02:
        return "arci_wins"
    if limits["X2"][1] <= 0 and limits["G"][1] <= 0.02:
        return "arci_loses"
    return "trade_off"


def measure(phase, plans):
    audit = phase == "audit"
    blocks = 20 if audit else 2
    rivals = {key: plan for key, plan in plans.items() if "R" in plan}
    arci_plans = {key: plan for key, plan in plans.items() if "cap" in plan}
    max_rival = max(plan["R"] for plan in rivals.values())
    max_arci = max(plan["cap"] for plan in arci_plans.values())
    records = {key: {} for key in (plans if audit else rivals)}
    moments = {key: {} for key in rivals}
    for truth in truths((-100,) if audit else MUS):
        t = label(truth)
        for j in range(blocks):
            m, p = counts(phase, truth, j, max(max_rival, max_arci))
            scores = tango(m[:max_rival], p[:max_rival])
            av, first, near = arci(m[:max_arci], p[:max_arci])
            arci_results = {}
            for key, plan in arci_plans.items():
                cap = plan["cap"]
                va = np.where(first <= cap, av, INCONCLUSIVE)
                sa = np.minimum(first, cap)
                a_counts = tally(va, sa, phase)
                if audit:
                    add_to(records[key].setdefault(t, {}), a_counts)
                else:
                    a_counts["near_threshold"] = int(near[cap - 1])
                    arci_results[key] = va, sa, a_counts

            for key, plan in rivals.items():
                vv, sv = rival(scores, plan["design"], plan["R"], (plan["c_plus"], plan["c_minus"]))
                v_counts = tally(vv, sv, phase)
                if audit:
                    add_to(records[key].setdefault(t, {}), v_counts)
                    continue
                va, sa, a_counts = arci_results[f"ARCI|s={plan['guess']}"]
                row = records[key].setdefault(t, {"arci": {}, "rival": {}})
                add_to(row["arci"], a_counts)
                add_to(row["rival"], v_counts)
                stats = moments[key].setdefault(t, {})
                for metric, (total, squares) in sample_moments(va, sa, vv, sv, truth[0]).items():
                    old_total, old_squares = stats.get(metric, (0, 0))
                    stats[metric] = old_total + total, old_squares + squares
    if audit:
        qualifies = {}
        for key, table in records.items():
            bounds = [upper_cp(count) for row in table.values() for count in row.values()]
            qualifies[key] = max(bounds) <= 0.025
        return records, qualifies
    return records, {key: outcome(table) for key, table in moments.items()}


def main():
    start = time.monotonic()
    cutoffs = calibrate()
    print("Calibration complete", flush=True)
    plans = choose_plans(cutoffs)
    print("Planning complete", flush=True)
    audit, qualifies = measure("audit", plans)
    print("Audit complete", flush=True)
    evaluate, outcomes = measure("evaluate", plans)
    qualified = [outcomes[key] for key in outcomes if qualifies[key]]
    overall = "trade_off"
    if "arci_loses" in qualified:
        overall = "arci_loses"
    elif qualified and all(result == "arci_wins" for result in qualified):
        overall = "arci_wins"
    result = dict(
        plans=plans,
        audit=audit, qualifies=qualifies, evaluate=evaluate, outcomes=outcomes, overall=overall,
    )
    temporary = OUT.with_suffix(".tmp")
    temporary.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    temporary.replace(OUT)
    print(f"Recount saved in {time.monotonic() - start:.2f} seconds", flush=True)


if __name__ == "__main__":
    main()

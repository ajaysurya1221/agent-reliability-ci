"""Independent Forward 3 recount. Run from any directory with Python and NumPy."""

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
VARIANTS = ("A0", "A1", "A2")
BARS = {"A0": 40, "A1": 40, "A2": 80}
RIVALS = (*DESIGNS, "B4")
CRITICAL = NormalDist().inv_cdf(1 - 0.05 / 144)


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


def generator(phase, truth, block, prefix=""):
    payload = f"forward-3|{prefix}{phase}|{label(truth)}|{block}".encode()
    seed = int.from_bytes(hashlib.sha256(payload).digest()[:16], "big")
    return np.random.Generator(np.random.PCG64(seed))


def counts(phase, truth, block):
    rng = generator(phase, truth, block)
    draws = rng.integers(0, 100000, size=(BLOCK_SIZE, MAX_R, TASKS), dtype=np.int32)
    minus_at, plus_at = task_cutpoints(truth)

    def cumulative(mask):
        by_round = mask.sum(axis=2, dtype=np.int16)
        return np.ascontiguousarray(by_round.cumsum(axis=1, dtype=np.int16).T)

    return cumulative(draws < minus_at), cumulative(draws >= plus_at)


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
            scores[:, start : start + BLOCK_SIZE] = tango(*counts("calibrate", truth, block))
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
    for size in range(1, MAX_R + 1):
        blind = NormalDist().inv_cdf(1 - 0.025 / len(schedule("B4", size)))
        cutoffs["B4", size] = (blind, blind)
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
    plan_near = {}
    for guess in GUESSES:
        samples = {}
        sufficient = {v: np.ones(MAX_R, dtype=bool) for v in VARIANTS}
        for mu, target in ((0, PASS), (-200, BLOCK)):
            truth = (mu, guess, "same")
            score_blocks = []
            right = {v: np.zeros(MAX_R, dtype=np.int64) for v in VARIANTS}
            for j in range(2):
                m, p = counts("plan", truth, j)
                score_blocks.append(tango(m, p))
                paths = VariantPaths(m, p, "plan", truth, j, MAX_R)
                close = plan_near.setdefault(label(truth), {})
                for variant in VARIANTS:
                    _, _, near = paths.at(variant, MAX_R)
                    close[variant] = close.get(variant, 0) + near
                for cap in range(1, MAX_R + 1):
                    for variant in VARIANTS:
                        verdict, _, _ = paths.at(variant, cap)
                        right[variant][cap - 1] += np.count_nonzero(verdict == target)
            samples[mu] = np.concatenate(score_blocks, axis=1)
            for variant in VARIANTS:
                sufficient[variant] &= right[variant] >= 16_000
        for variant in VARIANTS:
            caps = np.flatnonzero(sufficient[variant]) + 1
            cap = int(caps[0]) if caps.size else MAX_R
            plan = dict(cap=cap, bar=BARS[variant], marked=not bool(caps.size))
            if variant == "A2":
                plan["k_plus"], plan["k_minus"] = critical_counts(cap)
            plans[f"{variant}|s={guess}"] = plan
        for design in RIVALS:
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
    return plans, plan_near


def factors(direction, stake):
    delta = Fraction(1, 10)
    multiplier = stake / (1 - delta) if direction == PASS else -stake / (1 + delta)
    return tuple(1 + multiplier * (d + delta) for d in (-1, 0, 1))


STAKES = (Fraction(1, 4), Fraction(1, 2))
FACTORS = {side: [factors(side, q) for q in STAKES] for side in (PASS, BLOCK)}
LOGS = {side: np.log(np.array(rows, dtype=np.float64)) for side, rows in FACTORS.items()}


@cache
def critical_counts(cap):
    """Accumulate exact integer binomial weights from each endpoint."""
    n = TASKS * cap
    denominator = 20**n
    weight = 11**n
    tail = 0
    lower = None
    for k in range(n + 1):
        tail += weight
        if 80 * tail > denominator or 20 * k > 9 * n - 20:
            break
        lower = k
        weight = weight * (n - k) * 9 // ((k + 1) * 11)
    weight = 9**n
    tail = 0
    upper = None
    for k in range(n, -1, -1):
        tail += weight
        if 80 * tail > denominator or 20 * k < 9 * n + 20:
            break
        upper = k
        weight = weight * k * 11 // ((n - k + 1) * 9)
    return upper, lower


def log_evidence(side, m, z, p):
    a, b = [u * m + v * z + w * p for u, v, w in LOGS[side]]
    return np.logaddexp(a, b) - math.log(2)


def crossing(side, logs, bar, minus, plus):
    log_bar = math.log(bar)
    hit = logs >= log_bar
    near = np.abs(logs - log_bar) <= 1e-9
    for r, i in zip(*np.nonzero(near)):
        m, p = int(minus[r, i]), int(plus[r, i])
        z = TASKS * (int(r) + 1) - m - p
        wealth_twice = sum(u**m * v**z * w**p for u, v, w in FACTORS[side])
        hit[r, i] = wealth_twice >= 2 * bar
    return hit, near


class VariantPaths:
    """Shared first crossings, with terminal checks applied only at the queried cap."""

    def __init__(self, minus, plus, phase, truth, block, cap):
        ties = TASKS * np.arange(1, MAX_R + 1, dtype=np.int16)[:, None] - minus - plus
        by_round = np.ascontiguousarray(np.diff(ties.T, axis=1, prepend=np.int64(0)), dtype=np.int64)
        coins = generator(phase, truth, block, "tie|").binomial(by_round, 0.5)
        self.yes = plus[:cap] + coins[:, :cap].cumsum(axis=1, dtype=np.int16).T
        self.uniform = generator(phase, truth, block, "u|").random(BLOCK_SIZE)
        m, z, p = minus[:cap], ties[:cap], plus[:cap]
        pos = log_evidence(PASS, m, z, p)
        neg = log_evidence(BLOCK, m, z, p)
        self.wealth = np.exp(np.maximum(pos, neg))
        self.cap_direction = np.where(np.exp(pos) >= np.exp(neg), PASS, BLOCK)
        self.bars = {}
        indices = np.arange(BLOCK_SIZE)
        rounds = np.arange(1, cap + 1)[:, None]
        for bar in (40, 80):
            up, near_up = crossing(PASS, pos, bar, m, p)
            down, near_down = crossing(BLOCK, neg, bar, m, p)
            hit = up | down
            first_index = np.argmax(hit, axis=0)
            first = np.where(hit.any(axis=0), first_index + 1, cap + 1).astype(np.int16)
            direction = np.where(up[first_index, indices], PASS, BLOCK)
            near = ((near_up | near_down) & (rounds <= first)).sum(axis=1).cumsum()
            self.bars[bar] = first, direction, near

    def at(self, variant, cap):
        first, direction, near = self.bars[BARS[variant]]
        last = INCONCLUSIVE
        if variant == "A1":
            last = np.where(self.wealth[cap - 1] >= 40 * self.uniform,
                            self.cap_direction[cap - 1], INCONCLUSIVE)
        elif variant == "A2":
            high, low = critical_counts(cap)
            yes = self.yes[cap - 1]
            last = np.where(yes >= (high if high is not None else TASKS * cap + 1), PASS,
                            np.where(yes <= (low if low is not None else -1), BLOCK, INCONCLUSIVE))
        return np.where(first <= cap, direction, last), np.minimum(first, cap), int(near[cap - 1])


@cache
def upper_cp(x, n=200_000):
    """Invert the lower binomial tail, summing masses downwards from x."""
    alpha = 0.05 / 420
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
    estimates = {}
    for metric in ("X1", "X2", "G"):
        scale = 1 if metric == "G" else 10
        means, variances = [], []
        for entry in moments.values():
            if metric in entry:
                total, squares = entry[metric]
                means.append(total / (n * scale))
                variances.append((n * squares - total**2) / (n**2 * (n - 1) * scale**2))
        center = math.fsum(means) / len(means)
        variance = math.fsum(variances) / len(means)**2
        width = CRITICAL * math.sqrt(variance)
        estimates[metric] = dict(mean=center, variance=variance, lower=center-width, upper=center+width)
        limits[metric] = (center - width, center + width)
    if limits["X1"][1] <= 0 and limits["G"][0] >= -0.02:
        return "arci_wins", estimates
    if limits["X2"][1] <= 0 and limits["G"][1] <= 0.02:
        return "arci_loses", estimates
    return "trade_off", estimates


def measure(phase, plans):
    audit = phase == "audit"
    blocks = 20 if audit else 2
    cap = max(plan["cap"] for plan in plans.values() if "cap" in plan)
    size = max(plan["R"] for plan in plans.values() if "R" in plan)
    records = {key: {} for key in plans}
    near = {key: {} for key in plans if "cap" in plans[key]}
    moments = {}
    for truth in truths((-100,) if audit else MUS):
        t = label(truth)
        for block in range(blocks):
            minus, plus = counts(phase, truth, block)
            scores = tango(minus[:size], plus[:size])
            paths = VariantPaths(minus, plus, phase, truth, block, cap)
            results = {}
            for key, plan in plans.items():
                if "cap" in plan:
                    variant = key.split("|")[0]
                    v, r, close = paths.at(variant, plan["cap"])
                    near[key][t] = near[key].get(t, 0) + close
                else:
                    v, r = rival(scores, plan["design"], plan["R"],
                                 (plan["c_plus"], plan["c_minus"]))
                add_to(records[key].setdefault(t, {}), tally(v, r, phase))
                results[key] = v, r
            if audit:
                continue
            for guess in GUESSES:
                for variant in VARIANTS:
                    a = f"{variant}|s={guess}"
                    for design in RIVALS:
                        b = f"{design}|s={guess}"
                        pair = f"{a} vs {b}"
                        stats = moments.setdefault(pair, {}).setdefault(t, {})
                        for metric, (total, squares) in sample_moments(
                            *results[a], *results[b], truth[0]
                        ).items():
                            prev_sum, prev_sq = stats.get(metric, (0, 0))
                            stats[metric] = prev_sum + total, prev_sq + squares
    return records, near, moments


def reading_rule(plans, passes, outcomes, variant):
    improved = worsened = changed = qualified = 0
    caps = []
    for guess in GUESSES:
        baseline = f"A0|s={guess}"
        other = f"{variant}|s={guess}"
        caps.append((plans[baseline]["cap"], plans[other]["cap"]))
        for design in DESIGNS:
            rival_key = f"{design}|s={guess}"
            if passes[rival_key]:
                qualified += 1
                old = outcomes[f"{baseline} vs {rival_key}"]
                new = outcomes[f"{other} vs {rival_key}"]
                improved += old == "arci_loses" and new != "arci_loses"
                worsened += old != "arci_loses" and new == "arci_loses"
                changed += old != new
    cond1 = all(passes[f"{variant}|s={guess}"] for guess in GUESSES)
    cond2 = all(100 * v <= 85 * a for a, v in caps)
    cond3 = improved >= 3 and worsened == 0
    insufficient = any(100 * v > 90 * a for a, v in caps)
    if insufficient or changed == 0:
        classification = "does_not_help"
    elif cond1 and cond2 and cond3:
        classification = "helps"
    else:
        classification = "unclear"
    return dict(cond1=cond1, cond2=cond2, cond3=cond3, improved=improved, worsened=worsened,
                changed=changed, insufficient_reduction=insufficient, classification=classification,
                qualified_comparisons=qualified)


def main():
    start = time.monotonic()
    cutoffs = calibrate()
    print("Calibration complete", flush=True)
    plans, plan_near = choose_plans(cutoffs)
    print("Planning complete", flush=True)
    audit, audit_near, _ = measure("audit", plans)
    bounds = {key: {t: {side: upper_cp(count) for side, count in row.items()}
                    for t, row in table.items()} for key, table in audit.items()}
    passes = {key: all(value <= 0.025 for row in table.values() for value in row.values())
              for key, table in bounds.items()}
    print("Audit complete", flush=True)
    evaluate, near, moments = measure("evaluate", plans)
    outcomes, estimates = {}, {}
    for key, table in moments.items():
        outcomes[key], estimates[key] = outcome(table)
    reading = {v: reading_rule(plans, passes, outcomes, v) for v in ("A1", "A2")}
    result = dict(plans=plans, audit=audit, audit_bounds=bounds, passes_audit=passes,
                  evaluate=evaluate, near_threshold_looks=near, audit_near_threshold_looks=audit_near,
                  plan_near_threshold_looks=plan_near, outcomes=outcomes, estimates=estimates, reading_rule=reading)
    temporary = OUT.with_suffix(".tmp")
    temporary.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    temporary.replace(OUT)
    print(f"Recount saved in {time.monotonic() - start:.2f} seconds", flush=True)


if __name__ == "__main__":
    main()

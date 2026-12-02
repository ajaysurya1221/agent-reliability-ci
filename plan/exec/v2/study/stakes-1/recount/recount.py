"""Independent stakes-1 recount. Run with /opt/homebrew/bin/python3.14 -I -B."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from functools import lru_cache
import hashlib
import json
import math
import os
from pathlib import Path
from random import Random
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
RULES = ("A", "G", "I", "J", "M1", "M2", "L1", "L2", "H")
ALL = (1 << len(RULES)) - 1
LIMIT = math.log(40)
LOG_TWO = math.log(2)
BAND = 1e-9
F = Fraction
FIXED = (
    (F(1, 4), F(1, 2)),
    (F(1, 4), F(1, 2), F(3, 4)),
    tuple(F(k, 8) for k in range(1, 8)) + (F(19, 20),),
    tuple(map(F, ("1/100", "1/12", "2/9", "2/5", "3/5", "7/9", "11/12", "99/100"))),
)
GRID = [(g + 0.5) / 200 for g in range(200)]
DENSITIES = (
    [1 / math.sqrt(q * (1 - q)) for q in GRID],
    [1 / math.sqrt(1 - q) for q in GRID],
)
WEIGHTS = tuple(tuple(w / math.fsum(ws) for w in ws) for ws in DENSITIES)
NEITHER = "INCONCLUSIVE"
OUTCOMES = (NEITHER, "PASS", "BLOCK", "ERROR")

# Integer cutoffs in thousandths. A tuple always follows physical task order.
def tasks(*active):
    return ((0, 0),) * (12 - len(active)) + active


SCENARIOS = {
    name: (rates,) * 12
    for name, rates in zip(
        ("T1", "T2", "T3", "T4", "T5", "T6", "N1", "N2", "N3", "K1", "K2", "K3"),
        ((0, 0), (20, 10), (70, 70), (100, 180), (150, 150), (80, 30),
         (100, 0), (200, 100), (300, 200), (125, 0), (250, 50), (625, 0)),
        strict=True,
    )
}
SCENARIOS.update({
    "H1": tasks((150, 50), (200, 250)),
    "H2": tasks(*[(300, 300)] * 4),
    "H3": tasks((600, 0)),
    "HN1": tasks((600, 0), (600, 0)),
    "HN2": tasks((1000, 0), (200, 0)),
    "HK": tasks((1000, 0), (1000, 0)),
})
BOUNDARY = {"N1", "N2", "N3", "HN1", "HN2"}


def logmean_two(a, b):
    high, low = max(a, b), min(a, b)
    return high + math.log1p(math.exp(low - high)) - LOG_TWO


class Direction:
    """One direction at one margin. Counts are always in minus, tie, plus order."""

    def __init__(self, margin, sign):
        n, d = margin.numerator, margin.denominator
        self.base = d - sign * n
        self.slopes = tuple(sign * v for v in (n - d, n, n + d))
        self.set_logs = [[self.logs(float(q)) for q in qs] for qs in FIXED]
        self.grid_logs = [self.logs(q) for q in GRID]
        self.learn_logs = [self.logs(j / 1000) for j in range(901)]
        # At each half-step, clearing the positive denominators leaves a
        # linear form in the three counts. Its coefficients are exact integers.
        self.halves = []
        a, b, c = self.slopes
        for j in range(901):
            u, v, w = (2000 * self.base + (2 * j - 1) * s for s in self.slopes)
            self.halves.append((a * v * w, b * u * w, c * u * v))
        self.fixed = lru_cache(maxsize=100_000)(self.fixed_at)
        self.learned = lru_cache(maxsize=100_000)(self.learned_at)

    def logs(self, q):
        return tuple(math.log1p(q * s / self.base) for s in self.slopes)

    def exact_crossing(self, qs, counts):
        wealth = F(0)
        for q in qs:
            wealth += math.prod(
                (1 + q * s / self.base) ** count
                for s, count in zip(self.slopes, counts, strict=True)
            )
        return wealth >= 40 * len(qs)

    def fixed_at(self, m, z, p):
        cross = near = 0
        for idx, rows in enumerate(self.set_logs):
            terms = [a*m + b*z + c*p for a, b, c in rows]
            peak = max(terms)
            value = peak + math.log(math.fsum(math.exp(t - peak) for t in terms) / len(terms))
            if idx == 0:
                log_a = value
            if abs(value - LIMIT) <= BAND:
                near |= 1 << idx
                passed = self.exact_crossing(FIXED[idx], (m, z, p))
            else:
                passed = value >= LIMIT
            if passed:
                cross |= 1 << idx

        terms = [a*m + b*z + c*p for a, b, c in self.grid_logs]
        peak = max(terms)
        # A convex combination is no larger than the largest component.
        if peak >= LIMIT - BAND:
            shifted = [math.exp(t - peak) for t in terms]
            for idx, ws in enumerate(WEIGHTS, 4):
                value = peak + math.log(math.sumprod(ws, shifted))
                if abs(value - LIMIT) <= BAND:
                    near |= 1 << idx
                if value >= LIMIT:
                    cross |= 1 << idx
        return cross, near, log_a

    def learned_at(self, m, z, p):
        def choose(prior_twice):
            cm, cz, cp = (2 * k + prior_twice for k in (m, z, p))
            lo, hi = 0, 900
            # Strict concavity: the rounded optimum is >= j exactly when
            # the derivative at (j - 1/2)/1000 is nonnegative. Includes
            # endpoint optima and rounds an exact half upward.
            while lo < hi:
                j = (lo + hi + 1) // 2
                a, b, c = self.halves[j]
                if cm*a + cz*b + cp*c >= 0:
                    lo = j
                else:
                    hi = j - 1
            return self.learn_logs[lo]
        return choose(1), choose(2)


class Ledger:
    def __init__(self, direction):
        self.direction = direction
        self.m = self.z = self.p = 0
        self.l1 = self.l2 = 0.0

    def add(self, m, z, p):
        first, second = self.direction.learned(self.m, self.z, self.p)
        self.l1 += first[0]*m + first[1]*z + first[2]*p
        self.l2 += second[0]*m + second[1]*z + second[2]*p
        self.m += m
        self.z += z
        self.p += p
        cross, near, log_a = self.direction.fixed(self.m, self.z, self.p)
        for idx, value in enumerate((self.l1, self.l2, logmean_two(log_a, self.l1)), 6):
            if value >= LIMIT:
                cross |= 1 << idx
            if abs(value - LIMIT) <= BAND:
                near |= 1 << idx
        return cross, near


def directions(margin):
    return Direction(margin, 1), Direction(margin, -1)


def decisions(passed, blocked, active):
    stopped = (passed | blocked) & active
    while stopped:
        bit = stopped & -stopped
        verdict = OUTCOMES[int(bool(passed & bit)) + 2 * bool(blocked & bit)]
        yield bit.bit_length() - 1, verdict
        stopped ^= bit


def part1():
    output = {}
    for size, margin in ((12, "1/10"), (16, "1/10"), (16, "1/20"), (6, "1/10"), (1, "1/10")):
        kernels = directions(F(margin))
        paths = ["all_ties"]
        if (size, margin) == (12, "1/10"):
            paths += ["one_loss", "all_losses"]
        for path in paths:
            pro, con = map(Ledger, kernels)
            result = {}
            active = ALL
            r = 0
            while active:
                r += 1
                minus = size if path == "all_losses" else int(path == "one_loss" and r == 1)
                a, _ = pro.add(minus, size - minus, 0)
                b, _ = con.add(minus, size - minus, 0)
                for idx, verdict in decisions(a, b, active):
                    if verdict != ("BLOCK" if path == "all_losses" else "PASS"):
                        raise ValueError((size, margin, path, r, verdict))
                    result[RULES[idx]] = r
                active &= ~(a | b)
            output[f"{size}x{margin}/{path}"] = result
    return output


def part2_scenario(name):
    kernels = directions(F(1, 10))
    cutoffs = [(m, 1000-p) for m, p in SCENARIOS[name]]
    stats = [{k: 0 for k in (*OUTCOMES, "sum_rounds")} for _ in RULES]
    near = [0] * len(RULES)
    for i in range(100_000 if name in BOUNDARY else 20_000):
        digest = hashlib.sha256(f"stakes-1|{name}|{i}".encode()).digest()
        draw = Random(int.from_bytes(digest, "big")).randrange
        pro, con = map(Ledger, kernels)
        active = ALL
        for r in range(1, 31):
            m = p = 0
            for lower, upper in cutoffs:
                u = draw(1000)
                if u < lower:
                    m += 1
                elif u >= upper:
                    p += 1
            a, near_a = pro.add(m, 12-m-p, p)
            b, near_b = con.add(m, 12-m-p, p)
            close = active & (near_a | near_b)
            while close:
                bit = close & -close
                near[bit.bit_length() - 1] += 1
                close ^= bit
            for idx, verdict in decisions(a, b, active):
                stats[idx][verdict] += 1
                stats[idx]["sum_rounds"] += r
            active &= ~(a | b)
            if not active:
                break
        for idx, row in enumerate(stats):
            if active & (1 << idx):
                row[NEITHER] += 1
                row["sum_rounds"] += 30
    return dict(zip(RULES, stats)), dict(zip(RULES, near))


def part3():
    source = ROOT.parents[1] / "sidebyside-0/output/results.json"
    campaigns = json.loads(source.read_text())["campaigns"]
    output = {}
    checked = 0
    for campaign in campaigns:
        pro, con = map(Ledger, directions(F(campaign["margin"])))
        active = ALL
        result = {rule: {"round": None, "verdict": NEITHER} for rule in RULES}
        previous = (0,) * 4
        for r, row in enumerate(campaign["rounds"], 1):
            current = tuple(row[k] for k in ("minus", "zero", "plus", "errored"))
            m, z, p, e = (x-y for x, y in zip(current, previous))
            if min(m, z, p, e) < 0 or m+z+p+e != campaign["tasks"] or r != row["round"]:
                raise ValueError((campaign["label"], r, "invalid round"))
            previous = current
            a, _ = pro.add(m+e, z, p)
            b, _ = con.add(m, z, p+e)
            if OUTCOMES[(a & 1) + 2*(b & 1)] != row["arci"]:
                raise ValueError((campaign["label"], r, "ARCI replay mismatch"))
            checked += 1
            for idx, verdict in decisions(a, b, active):
                result[RULES[idx]] = {"round": r, "verdict": verdict}
            active &= ~(a | b)
        output[campaign["label"]] = result
    if (len(output), checked) != (14, 205):
        raise ValueError((len(output), checked))
    return output


def worker(name):
    completed = subprocess.run(
        [sys.executable, "-I", "-B", __file__, "--scenario", name],
        check=True, capture_output=True, text=True,
    )
    return name, json.loads(completed.stdout)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", choices=SCENARIOS, help=argparse.SUPPRESS)
    parser.add_argument("--jobs", type=int, default=min(os.process_cpu_count() or 1, 10))
    args = parser.parse_args()
    if args.scenario:
        print(json.dumps(part2_scenario(args.scenario)))
        return
    start = time.monotonic()
    arithmetic = part1()
    replay = part3()
    scenarios = {}
    close = {}
    order = ["N3", "N2", "N1", "HN1", "HN2"] + [s for s in SCENARIOS if s not in BOUNDARY]
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for name, (counts, near) in pool.map(worker, order):
            scenarios[name] = counts
            close[name] = near
    output = {"part1": arithmetic, "part2": scenarios, "part3": replay, "near_threshold_looks": close}
    temp = ROOT / "recount.json.tmp"
    temp.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")
    temp.replace(ROOT / "recount.json")
    print(f"Recount saved. Wall time {time.monotonic()-start:.2f} s.")


if __name__ == "__main__":
    main()

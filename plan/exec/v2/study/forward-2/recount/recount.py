"""Independently regenerate the nine Forward 2 plans and their margin audits."""

import hashlib
import json
import math
from pathlib import Path
from time import monotonic

import numpy as np


HERE = Path(__file__).resolve().parent
MAX_ROUNDS = 150
BLOCK_SIZE = 10_000
AUDIT_BLOCKS = 20
GUESSES = (5, 20, 50)
CUTOFFS = {
    "F": (1.959964,),
    "P4": (1.959964, 2.178, 2.289, 2.361),
    "O4": (1.959964, 1.977, 2.004, 2.024),
}


def looks(design, size):
    if design == "F":
        return (size,)
    return tuple(sorted({(j * size + 3) // 4 for j in range(1, 5)}))


def thresholds(mu, s, layout):
    # Work in 100,000 equally likely cells. All halves are integral on this grid.
    mean = mu * 100
    untied = abs(mean) + (1000 - abs(mu)) * s
    minus, plus = (untied - mean) // 2, (untied + mean) // 2
    # Each side occupies an end of the ordered interval. Intersect each
    # side with the lower half, then double both half-interval masses.
    if layout == "same":
        return minus, 100_000 - plus
    lower_minus = min(minus, 50_000)
    lower_plus = max(0, plus - 50_000)
    minus_tasks = np.repeat((2 * lower_minus, 2 * (minus - lower_minus)), 6)
    plus_tasks = np.repeat((2 * lower_plus, 2 * (plus - lower_plus)), 6)
    return minus_tasks.astype(np.int32), (100_000 - plus_tasks).astype(np.int32)


def truth_id(mu, s, layout):
    return f"mu={mu}|s={s}|{layout}"


def scores(phase, mu, s, layout, block, rounds):
    truth = truth_id(mu, s, layout)
    key = f"forward-2|{phase}|{truth}|{block}".encode("ascii")
    seed = int.from_bytes(hashlib.sha256(key).digest()[:16], "big")
    rng = np.random.Generator(np.random.PCG64(seed))
    draws = rng.integers(0, 100_000, (BLOCK_SIZE, MAX_ROUNDS, 12), dtype=np.int32)
    low, high = thresholds(mu, s, layout)
    # Only prefixes ending at a requested look enter the score. Every stream
    # still consumes its full registered row of draws, including unused rounds.
    minus = np.zeros(BLOCK_SIZE, dtype=np.int32)
    plus = np.zeros_like(minus)
    previous = 0
    result = {}
    b = -0.1
    for r in rounds:
        segment = draws[:, previous:r, :]
        minus += (segment < low).sum(axis=(1, 2), dtype=np.int32)
        plus += (segment >= high).sum(axis=(1, 2), dtype=np.int32)
        n = 12 * r
        d, q = (plus - minus) / n, (plus + minus) / n
        linear = q + d * b
        constant = d * b - (1 - q) * b**2
        root = np.sqrt(np.maximum(0, linear**2 - 4 * constant))
        constrained = np.clip((linear + root) / 2, 0.1, 1.0)
        z = math.sqrt(n) * (d - b) / np.sqrt(constrained - b**2)
        result[r] = np.round(z, 9)
        previous = r
    return result


def decision_counts(design, size, by_round):
    schedule = looks(design, size)
    cutoff = CUTOFFS[design][len(schedule) - 1]
    verdict = np.zeros_like(by_round[size], dtype=np.int8)
    for r in schedule:
        h = 1 / math.sqrt(r / size) if design == "O4" else 1.0
        score = by_round[r] / h
        undecided = verdict == 0
        verdict[undecided & (score > cutoff)] = 1
        verdict[undecided & (-score > cutoff)] = -1
    return int(np.count_nonzero(verdict == 1)), int(np.count_nonzero(verdict == -1))


def plan():
    sizes = range(1, MAX_ROUNDS + 1)
    chosen = {}
    for guess in GUESSES:
        eligible = {design: np.ones(MAX_ROUNDS, dtype=bool) for design in CUTOFFS}
        for mu, direction in ((0, 0), (-200, 1)):
            counts = {design: np.zeros(MAX_ROUNDS, dtype=int) for design in CUTOFFS}
            for block in range(2):
                by_round = scores("plan", mu, guess, "same", block, sizes)
                for design in CUTOFFS:
                    for size in sizes:
                        counts[design][size - 1] += decision_counts(design, size, by_round)[direction]
            for design in CUTOFFS:
                eligible[design] &= counts[design] >= 16_000
        for design in CUTOFFS:
            hits = np.flatnonzero(eligible[design])
            size = int(hits[0]) + 1 if hits.size else MAX_ROUNDS
            k = len(looks(design, size))
            chosen[f"{design}|s={guess}"] = {
                "R": size, "K": k, "cutoff": CUTOFFS[design][k - 1], "marked": hits.size == 0
            }
    return chosen


def binomial_tails(n, p):
    # Normalize relative masses starting from the mode. Sum each tail from
    # its own endpoint to avoid subtraction loss near the audit boundary.
    mode = math.floor((n + 1) * p)
    mass = np.zeros(n + 1)
    mass[mode] = 1.0
    odds = p / (1 - p)
    for k in range(mode, 0, -1):
        mass[k - 1] = mass[k] * (k / (n - k + 1)) / odds
    for k in range(mode, n):
        mass[k + 1] = mass[k] * ((n - k) / (k + 1)) * odds
    mass /= math.fsum(mass)
    return np.cumsum(mass), np.cumsum(mass[::-1])[::-1]


def classify(counts, cdf, survival):
    # Exact binomial test inversion at p=0.025. Lower(x) > p iff SF(x-1) < a.
    # Upper(x) <= p iff CDF(x) <= a. Both arrays include mass at x.
    alpha = 0.05 / 180
    if any(survival[x] < alpha for x in counts):
        return "breaks_limit"
    if all(cdf[x] <= alpha for x in counts):
        return "keeps_limit"
    return "unclear"


def audit(plans):
    schedules = {key: (key.split("|")[0], row["R"]) for key, row in plans.items()}
    rounds = sorted({r for design, size in schedules.values() for r in looks(design, size)})
    counts = {key: {} for key in plans}
    for s in (0, 5, 20, 50, 100):
        for layout in ("same", "split"):
            truth = truth_id(-100, s, layout)
            totals = {key: {"PASS": 0, "BLOCK": 0} for key in plans}
            for block in range(AUDIT_BLOCKS):
                by_round = scores("audit", -100, s, layout, block, rounds)
                for key, (design, size) in schedules.items():
                    passed, blocked = decision_counts(design, size, by_round)
                    totals[key]["PASS"] += passed
                    totals[key]["BLOCK"] += blocked
            for key in plans:
                counts[key][truth] = totals[key]
    cdf, survival = binomial_tails(BLOCK_SIZE * AUDIT_BLOCKS, 0.025)
    labels = {
        key: classify([x for row in per_truth.values() for x in row.values()], cdf, survival)
        for key, per_truth in counts.items()
    }
    return counts, labels


def main():
    start = monotonic()
    plans = plan()
    counts, labels = audit(plans)
    result = {"plans": plans, "audit": counts, "classification": labels}
    path = HERE / "recount.json"
    staged = path.with_suffix(".tmp")
    staged.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    staged.replace(path)
    print(f"Saved {path.name} in {monotonic() - start:.2f} seconds.")


if __name__ == "__main__":
    main()

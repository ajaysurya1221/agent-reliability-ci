"""Rank diagnostics with fixed task slots, exact comparisons and finite-MC p-values."""

from __future__ import annotations

from collections.abc import Sequence
from itertools import permutations
from math import lcm
from random import Random
from typing import Any

from .records import K, N, Submission

DRAWS = 9999
SEED = "tb2-slot-audit-v1"
FAMILIES = ("round", "graded", "lag", "timeout")
ORDERS = tuple(permutations(range(K)))
# Seven bits hold a round count without carries across rounds (89 tasks).
BITS = 7
MASK = (1 << BITS) - 1


def dispersion(packed: int, scales: tuple[int, ...]) -> int:
    """K times sum of squares minus squared sum, after equalizing denominators."""
    total = squares = 0
    for factor in scales:
        n = (packed & MASK) * factor
        total += n
        squares += n * n
        packed >>= BITS
    return K * squares - total * total


def lag_order(bits: int, correction: int) -> int:
    """Integer equivalent of ordering by lag-1 correlation of task residuals.

    For ordered binary y_i and fixed task total k_i, the leave-one-out residual
    is (5 y_i - k_i)/4. Its sum is zero and squared norm fixed. Expand adjacent
    products, drop the fixed k_i k_{i+1} term and divide by a positive constant.
    correction is the sum of adjacent k values at slots where y_i is one.
    """
    return K * (bits & (bits >> 1)).bit_count() - correction


def _weights(values: list[int]) -> list[int]:
    sizes = [sum(values[i : i + K]) for i in range(0, len(values), K)]
    return [n for n in sizes for _ in range(K)]


def _neighbours(weights: list[int], slots: list[int]) -> list[int]:
    ordered = [0, *(weights[i] for i in slots), 0]
    out = [0] * len(slots)
    for j, i in enumerate(slots):
        out[i] = ordered[j] + ordered[j + 2]
    return out


# Packed raw and graded round counts, then pass and timeout slot bitsets and corrections.
Choice = tuple[int, int, int, int, int, int]


def _choices(s: Submission) -> list[list[Choice]]:
    trials = s.trials
    slots = sorted(
        range(len(trials)), key=lambda i: (trials[i].start, trials[i].trial, trials[i].job)
    )
    positions = [0] * len(trials)
    for i, slot in enumerate(slots):
        positions[slot] = 1 << i
    wp = _neighbours(_weights([int(t.passed) for t in trials]), slots)
    wt = _neighbours(_weights([int(t.timeout) for t in trials]), slots)
    choices: list[list[Choice]] = []
    for task, row in enumerate(s.rows):
        good = [i for i, t in enumerate(row) if not t.error]
        items: list[Choice] = []
        for order in ORDERS:
            passes = [j for j, i in enumerate(order) if row[i].passed]
            timeouts = [j for j, i in enumerate(order) if row[i].timeout]
            # The order restricted to nonmissing cells is itself uniform.
            subset = [i for i in order if not row[i].error]
            graded = [j for j, i in zip(good, subset, strict=True) if row[i].passed]
            a = [task * K + j for j in passes]
            b = [task * K + j for j in timeouts]
            items.append(
                (
                    sum(1 << (BITS * j) for j in passes),
                    sum(1 << (BITS * j) for j in graded),
                    sum(positions[j] for j in a),
                    sum(wp[j] for j in a),
                    sum(positions[j] for j in b),
                    sum(wt[j] for j in b),
                )
            )
        choices.append(items)
    return choices


def diagnostics(s: Submission, draws: int = DRAWS) -> dict[str, int | None]:
    """First permutation is the identity. Ties count in the upper tail."""
    if N > MASK or K != 5 or draws < 1:
        raise ValueError("Unsupported shape or permutation count")
    raw = (1,) * K
    sizes = [sum(not t.error for t in group) for group in zip(*s.rows, strict=True)]
    if min(sizes) <= 0:
        raise ValueError("No grades in a round")
    scales = tuple(lcm(*sizes) // n for n in sizes)
    choices = _choices(s)
    fixed: list[Choice] = []
    varying: list[list[Choice]] = []
    for options in choices:
        if len(set(options)) == 1:
            fixed.append(options[0])
        else:
            varying.append(options)
    initial = tuple(map(sum, zip(*fixed, strict=True))) if fixed else (0,) * 6
    rng = Random(SEED + ":" + s.name)
    n_raw = n_graded = n_lag = n_timeout = 0
    observed = (0, 0, 0, 0)
    for rep in range(draws + 1):
        a, b, c, d, e, f = initial
        for options in varying:
            a1, b1, c1, d1, e1, f1 = rng.choice(options) if rep else options[0]
            a += a1
            b += b1
            c |= c1
            d += d1
            e |= e1
            f += f1
        r, g, p, t = dispersion(a, raw), dispersion(b, scales), lag_order(c, d), lag_order(e, f)
        if not rep:
            observed = (r, g, p, t)
        else:
            n_raw += r >= observed[0]
            n_graded += g >= observed[1]
            n_lag += p >= observed[2]
            n_timeout += t >= observed[3]
    has_pass = any(0 < k < K for k in s.n_pass)
    has_timeout = any(0 < sum(t.timeout for t in row) < K for row in s.rows)
    return {
        "round": n_raw,
        "graded": n_graded,
        "lag": n_lag if has_pass else None,
        "timeout": n_timeout if has_timeout else None,
    }


def holm(p: Sequence[int], denominator: int) -> list[int]:
    """Adjusted numerators for a common denominator, including equal p-values."""
    order = sorted(range(len(p)), key=p.__getitem__)
    out = [0] * len(order)
    previous = 0
    for rank, j in enumerate(order):
        previous = min(denominator, max(previous, p[j] * (len(order) - rank)))
        out[j] = previous
    return out


def adjust(counts: dict[str, dict[str, int | None]]) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {code: dict.fromkeys(FAMILIES) for code in counts}
    denominator = DRAWS + 1
    valid = {
        (code, k): v + 1 for code, row in counts.items() for k, v in row.items() if v is not None
    }
    pooled = dict(zip(valid, holm(list(valid.values()), denominator), strict=True))
    for family in FAMILIES:
        group = {k: v for k, v in valid.items() if k[1] == family}
        for key, corrected in zip(group, holm(list(group.values()), denominator), strict=True):
            result[key[0]][family] = {
                "exceedances": group[key] - 1,
                "p": group[key] / denominator,
                "holm": corrected / denominator,
                "global_holm": pooled[key] / denominator,
            }
    return result

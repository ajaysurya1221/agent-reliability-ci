"""Reviewer's simulation helpers. Made-up data only. Never reads study data."""

import sys, math, hashlib, random, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[5] / "src"))
from arci.change_interval import limits as k_limits, stake_unit, crossed

LOG40 = math.log(40.0)
_TAB = {}


def tables(a):
    if a not in _TAB:
        blk, pas = {}, {}
        for j in range(-199, 200):
            s = 64 * (200 + j)
            blk[j] = (
                math.log((s + a * (200 - j)) / s),
                math.log((s - a * j) / s),
                math.log((s - a * (200 + j)) / s),
            )
            s = 64 * (200 - j)
            pas[j] = (
                math.log((s - a * (200 - j)) / s),
                math.log((s + a * j) / s),
                math.log((s + a * (200 + j)) / s),
            )
        _TAB[a] = (blk, pas)
    return _TAB[a]


_LIM = {}


def flimits(a, minus, zero, plus):
    """Float version of kernel limits (no errored pairs), memoised."""
    key = (a, minus, zero, plus)
    got = _LIM.get(key)
    if got is not None:
        return got
    blk, pas = tables(a)
    low, high = -200, 199
    while low < high:
        mid = (low + high + 1) // 2
        x, y, z = blk[mid]
        if minus * x + zero * y + plus * z >= LOG40:
            low = mid
        else:
            high = mid - 1
    lo = low
    low, high = -199, 200
    while low < high:
        mid = (low + high) // 2
        x, y, z = pas[mid]
        if minus * x + zero * y + plus * z >= LOG40:
            high = mid
        else:
            low = mid + 1
    _LIM[key] = (lo, low)
    return lo, low


def H(text):
    return hashlib.sha256(text.encode()).hexdigest()


LABELS = [f"round-{r:02d}" for r in range(1, 49)]


def draws(cell, k, prefix="draw", among=None, labels=LABELS, n_draws=200):
    among = list(range(len(labels))) if among is None else among
    out = []
    for i in range(n_draws):
        ranked = sorted(among, key=lambda r: H(f"gate-2|{prefix}|{cell}|k={k}|i={i}|{labels[r]}"))
        out.append(sorted(ranked[:k]))
    return out


def blocks(m, k):
    return [list(range(b * k, (b + 1) * k)) for b in range(m // k)]


def campaign(a, n, rounds):
    """rounds: list of (minus, plus). Returns (verdict, lo, hi)."""
    minus = plus = 0
    lo, hi = -200, 200
    verdict = "I"
    tot = 0
    for dm, dp in rounds:
        minus += dm
        plus += dp
        tot += n
        l, h = flimits(a, minus, tot - minus - plus, plus)
        if verdict == "I":
            if l >= 4:
                verdict = "B"
            elif h <= 10:
                verdict = "P"
        if l > lo:
            lo = l
        if h < hi:
            hi = h
    return verdict, lo, hi


def binom_tail(n, p, c):
    return sum(math.comb(n, x) * p**x * (1 - p) ** (n - x) for x in range(c, n + 1))


if __name__ == "__main__":
    rng = random.Random(1)
    t0 = time.time()
    bad = 0
    N = 3000
    cases = []
    for _ in range(N):
        n = rng.choice([96, 500])
        k = 5
        a = stake_unit(n, k)
        r = rng.randint(1, 5)
        tot = n * r
        minus = rng.binomialvariate(tot, rng.choice([0.01, 0.04, 0.1]))
        plus = rng.binomialvariate(tot - minus, rng.choice([0.01, 0.04, 0.1]))
        cases.append((a, minus, tot - minus - plus, plus))
    t0 = time.time()
    ex = [k_limits(*c) for c in cases]
    t1 = time.time()
    fl = [flimits(*c) for c in cases]
    t2 = time.time()
    print(
        "kernel s per call",
        (t1 - t0) / N,
        "float s per call",
        (t2 - t1) / N,
        "mismatch",
        sum(e != f for e, f in zip(ex, fl)),
    )
    print(
        "stakes", [stake_unit(96, k) for k in (3, 5, 10)], [stake_unit(500, k) for k in (3, 5, 10)]
    )
    for B in (16, 18, 24, 25, 27, 30, 33, 36):
        from fractions import Fraction

        c = next(c for c in range(B + 2) if binom_tail(B, 1 / 40, c) <= 1 / 50)
        print(
            "B",
            B,
            "bar",
            c,
            "size",
            round(binom_tail(B, 1 / 40, c), 4),
            "P(>=bar) at 1%",
            round(binom_tail(B, 0.01, c), 4),
            "at 5%",
            round(binom_tail(B, 0.05, c), 3),
            "at 10%",
            round(binom_tail(B, 0.10, c), 3),
            "at 20%",
            round(binom_tail(B, 0.20, c), 3),
        )

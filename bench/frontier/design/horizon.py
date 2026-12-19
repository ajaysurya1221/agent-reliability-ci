"""Analytical, single-direction opportunity from a cold start. No enrollment.

This value iteration uses rounded log-wealth grids to estimate power ONLY.
No estimate, float threshold or action here is used for actual decisions.
"""

from __future__ import annotations

from bisect import bisect_right
from importlib import import_module
from math import exp2, fsum, log2
from typing import Any

from bench import low_train
from bench.frontier import payoff
from bench.frontier.design import two_rounds as two

# Distance from the threshold in bits. Model values beyond this cutoff as zero.
BITS = 15


def product_kernel(side: str, loss: Any, gain: Any, mass: Any, rate: int) -> tuple[int, Any]:
    """Interpolate log shifts and prepare a linear convolution on padded values."""
    np = import_module("numpy")
    fft = import_module("scipy.fft")
    n = BITS * rate + 1
    s = 1 if side == "pass" else -1
    stakes = np.arange(1, 64)[:, None] * s / (64 * (100 - s * two.M))
    shift = rate * (
        loss * np.log2(1 + stakes * (two.M - 100))
        + gain * np.log2(1 + stakes * (two.M + 100))
        + (two.N - loss - gain) * np.log2(1 + stakes * two.M)
    )
    shift = shift.clip(-n, n - 1e-8)
    lo = np.floor(shift).astype(int)
    frac = shift - lo
    keys = (lo + n + (2 * n + 1) * np.arange(63)[:, None]).ravel()
    size = 63 * (2 * n + 1)
    kernel = np.bincount(keys, ((1 - frac) * mass).ravel(), minlength=size)
    kernel += np.bincount(keys + 1, (frac * mass).ravel(), minlength=size)
    if not np.allclose(kernel.reshape(63, -1).sum(1), 1, rtol=0, atol=1e-12):
        raise ArithmeticError("incomplete transition mass")
    length = fft.next_fast_len(3 * n)
    return length, fft.rfft(kernel.reshape(63, -1), n=length)


def reserve_kernel(
    tables: list[payoff.Payoff], support: list[two.Point], mass: Any, rate: int
) -> tuple[Any, Any]:
    """Sparse interpolation of each affordable post-round wealth distribution."""
    np = import_module("numpy")
    sparse = import_module("scipy.sparse")
    n = BITS * rate + 1
    groups = []
    entries = []
    for table in tables:
        cost = float(table.normalizer)
        if not 0 < cost < 1 or any(max(row) > table.scale for row in table.rows):
            raise ValueError("requires a bounded purchase priced strictly between zero and one")
        w = np.exp2(-np.arange(n) / rate)
        active = np.nonzero(w >= cost)[0]
        groups.append(active)
        paid = np.array([table.rows[g][loss] / table.scale for loss, g in support])
        t = ((w[active] - cost) / (1 - cost))[:, None]
        after = t + (1 - t) * paid
        dist = -rate * np.log2(after.clip(2.0 ** (-n / rate), 1))
        lo = np.floor(dist).astype(int).clip(0, n - 1)
        frac = (dist - lo).clip(0, 1)
        rows = np.repeat(np.arange(len(active)), len(mass))
        kernel = sparse.coo_matrix(
            (
                np.concatenate((((1 - frac) * mass).ravel(), (frac * mass).ravel())),
                (np.tile(rows, 2), np.concatenate((lo.ravel(), lo.ravel() + 1))),
            ),
            shape=(len(active), n + 1),
        ).tocsr()
        kernel.eliminate_zeros()
        entries.append(kernel)
    return np.concatenate(groups), sparse.vstack(entries, format="csr")


def estimate(
    side: str, noisy: int, tables: list[payoff.Payoff], rate: int
) -> dict[int, list[float]]:
    np = import_module("numpy")
    fft = import_module("scipy.fft")
    law = low_train.law(two.N, two.M, noisy, 3 if side == "pass" else 5)
    loss, gain = np.nonzero(law > 1e-17)
    support = [(int(a), int(b)) for a, b in zip(loss, gain, strict=True)]
    mass = law[loss, gain]
    if abs(fsum(mass) - 1) > 1e-12:
        raise ArithmeticError("lost mass")
    # Identical final actions and crossover checks for both models.
    events = two.terminal_events(side, support)
    products = [[two.product(side, k, a, b) for a, b in support] for k in range(64)]
    keys, probs = two.terminal_curve(products, events, tuple(mass))
    n = BITS * rate + 1
    length, spec = product_kernel(side, loss, gain, mass, rate)
    locations, buy = reserve_kernel(tables, support, mass, rate)
    values = np.zeros((2, length))
    values[:, :n] = 1
    values[:, n : 2 * n] = [
        probs[bisect_right(keys, int(two.GRID * exp2(-i / rate))) - 1] for i in range(n)
    ]
    cold = log2(72 if side == "pass" else 50) * rate
    result: dict[int, list[float]] = {}
    for h in range(2, 21):
        # For a shift s and current index d, read the continuation at d-s.
        scores = fft.irfft(fft.rfft(values)[:, None, :] * spec, n=length)
        best = np.maximum(values[:, n : 2 * n], scores[:, :, 2 * n : 3 * n].max(axis=1))
        np.maximum.at(best[1], locations, buy @ values[1, n : 2 * n + 1])
        values[:, n : 2 * n] = best.clip(0, 1)
        if h in (2, 9, 10, 20):
            result[h] = [float(np.interp(cold, np.arange(n), row)) for row in values[:, n : 2 * n]]
    return result


def main() -> None:
    print("side model bins_per_bit rounds product_pct plus_majorant_pct gain_pp")
    for side in ("pass", "block"):
        tables = [
            payoff.terminal(two.N, two.M, side, b) for b, _ in payoff.levels(two.N, two.M, side)
        ]
        for noisy in range(2):
            for rate in (32, 128, 256):
                for h, (base, improved) in estimate(side, noisy, tables, rate).items():
                    print(
                        side,
                        ("quiet", "noisy")[noisy],
                        rate,
                        h,
                        *(f"{100 * x:.6f}" for x in (base, improved, improved - base)),
                        flush=True,
                    )


if __name__ == "__main__":
    main()

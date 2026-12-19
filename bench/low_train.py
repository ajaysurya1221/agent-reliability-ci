"""Solve a finite working model, without importing any panel or evaluation results.

These value approximations only choose bets. They are never used for crossing.
"""

from __future__ import annotations

import zlib
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

TABLE = Path(__file__).with_name("low_tables.bin")
DESIGNS = ((100, 2), (100, 3), (200, 2), (200, 3))
# Zero followed by prices in ten-thousandths of a correct decision per pair.
FEES = (
    0,
    40,
    80,
    120,
    150,
    180,
    210,
    240,
    270,
    300,
    340,
    380,
    430,
    480,
    540,
    610,
    700,
    820,
    1000,
    1250,
    1600,
    2200,
    3200,
    4800,
    7000,
    10000,
)
BINS = 320


def law(n: int, m: int, noisy: int, q: int) -> Any:
    """Approximate round counts. Discarded tails affect efficiency only."""
    np = import_module("numpy")
    base = [(4 * n // 5, 1.0), (n // 25, 0.5)] if noisy else [(4 * n // 5, 0.9969)]
    shrink = 1 - q * m * n / (400 * sum(k * p for k, p in base))
    x = np.zeros((56, 32))
    x[0, 0] = 1.0
    for count, p in base:
        lose = p * (1 - p * shrink)
        gain = (1 - p) * p * shrink
        for _ in range(count):
            y = x * (1 - lose - gain)
            y[1:] += lose * x[:-1]
            y[:, 1:] += gain * x[:, :-1]
            x = y
    return x / x.sum()


def solve(n: int, m: int, noisy: int, q: int) -> Any:
    """Maximize expected threshold hits less a charge per remaining round."""
    np = import_module("numpy")
    fft = import_module("scipy.fft")
    sign = 1 if q < 4 else -1
    law_xy = law(n, m, noisy, q)
    loss, gain = np.nonzero(law_xy > 1e-16)
    mass = law_xy[loss, gain]
    stakes = np.arange(1, 64)[:, None]

    def step(delta: int) -> Any:
        return 32 * np.log2(1 + sign * stakes * (100 * delta + m) / (64 * (100 - sign * m)))

    shift = np.clip(
        n * step(0) + (step(-1) - step(0)) * loss + (step(1) - step(0)) * gain, -BINS, BINS - 1e-8
    )
    down = np.floor(shift).astype(int)
    frac = shift - down
    width = 2 * BINS + 1
    keys = (np.arange(63)[:, None] * width + BINS + down).ravel()
    k = np.bincount(keys, ((1 - frac) * mass).ravel(), minlength=63 * width)
    k += np.bincount(keys + 1, (frac * mass).ravel(), minlength=63 * width)
    # Circular convolution on a padded domain, of which only the middle is used.
    length = fft.next_fast_len(3 * BINS + 1)
    spec = fft.rfft(k.reshape(63, width), n=length)
    fees = np.array(FEES)[:, None] / 10000
    values = np.zeros((len(fees), length))
    values[:, : BINS + 1] = 1
    table = np.zeros((21, 2, BINS + 1), np.uint8)
    for h in range(1, 21):
        dist = fft.rfft(values)
        scores = fft.irfft(dist[:, None, :] * spec, n=length)[:, :, 2 * BINS : 3 * BINS + 1]
        best = scores.max(axis=1) - fees
        # Mid-price policy, reverting to zero-price hitting when continuation
        # cannot pay the fee. Favor the smaller stake on numerical ties.
        choice = np.where(best[6] > 0, scores[6], scores[0])
        table[h, 0] = 1 + np.argmax(np.round(choice, 11), axis=0)
        table[h, 1] = (best > 1e-10).sum(axis=0)
        values[:, BINS + 1 : 2 * BINS + 1] = np.maximum(0, best[:, 1:])
        values[:, 2 * BINS + 1 :] = values[:, 2 * BINS, None]
    return table


def generate() -> bytes:
    rows = bytearray()
    for n, m in DESIGNS:
        for noisy in (0, 1):
            for q in (2, 3, 5):
                rows.extend(solve(n, m, noisy, q).tobytes())
    return bytes(rows)


def main() -> None:
    body = generate()
    if TABLE.exists():
        if zlib.decompress(TABLE.read_bytes()) != body:
            raise ValueError("different fitted tables")
    else:
        with TABLE.open("xb") as output:
            output.write(zlib.compress(body, 9))
    print(sha256(body).hexdigest())


if __name__ == "__main__":
    main()

"""Deterministic development controls. Use only information available before the next pair."""

from __future__ import annotations

from functools import cache
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from struct import unpack_from
from typing import Any, NamedTuple

from bench import low_policy, low_train
from bench.frontier import control, tables
from bench.frontier.online import CANDIDATE as BASE


class Variant(NamedTuple):
    noisy_scale: int = 100
    include_100: bool = False
    optimize: bool = False
    waive: bool = True


OPTIONS = {
    "reference": Variant(waive=False),
    "waive": Variant(),
    "gentle": Variant(90),
    "both": Variant(90, True),
    "bellman": Variant(100, True, True),
}
BLOCK = Path(__file__).with_name("block.bin")
DIGEST = "c95b2fd0c8afeb9c3900c6a3c03bc2a7f276b3ad4139540e0969193803088107"


def affected(n: int, m: int, v: Variant) -> bool:
    return v.waive and m == 2 and (n == 200 or (n == 100 and v.include_100))


def fit(n: int) -> bytes:
    """Noisy q5. Include the price of a paid pair in the option to continue.

    Distance in 1/32 bits. Linear interpolation is only a fitting approximation.
    A zero-value BLOCK state may still continue for PASS, so preserve its
    historical stake when the best net continuation is nonpositive.
    """
    np = import_module("numpy")
    law = low_train.law(n, 2, 1, 5)
    lost, g = np.nonzero(law > 1e-16)
    mass = law[lost, g]
    t = np.arange(1, 64)[:, None]

    def step(delta: int) -> Any:
        return 32 * np.log2(1 - t * (delta * 100 + 2) / (64 * 102))

    shifts = n * step(0) + (step(-1) - step(0)) * lost + (step(1) - step(0)) * g
    bins = np.arange(321)
    # Aggregate shifts before convolution. Distances above 320 retain the
    # fitted tail value. All threshold checks in the scalar path are exact.
    shifts = shifts.clip(-320, 320)
    lo = np.floor(shifts).astype(int)
    frac = shifts - lo
    ix = (np.arange(63)[:, None] * 642 + 320 + lo).ravel()
    k = np.bincount(ix, ((1 - frac) * mass).ravel(), minlength=642 * 63)
    k += np.bincount(ix + 1, (frac * mass).ravel(), minlength=642 * 63)
    kernel = k.reshape(63, 642)[:, :641]
    tab = low_policy.tables(n, 2)[0][1, 2].copy()
    value = (bins == 0).astype(float)
    for h in range(1, 21):
        lifted = np.pad(value, 320, mode="edge")
        scores = np.stack([np.convolve(lifted, row, mode="valid") for row in kernel])
        best = np.max(scores, axis=0) - BASE.price / 10000
        tab[h] = np.where(best > 1e-10, 1 + np.argmax(scores.round(11), axis=0), tab[h])
        value = np.maximum(best, 0)
        value[0] = 1
    return bytes(tab)


@cache
def packed() -> bytes:
    raw = BLOCK.read_bytes()
    if len(raw) != 2 * 21 * 321 or sha256(raw).hexdigest() != DIGEST:
        raise ValueError("invalid BLOCK fit")
    return raw


def choose(
    n: int, m: int, t: int, loss: int, gain: int, dp: int, db: int, v: Variant, cap: int
) -> tuple[int, int, int]:
    """Exact action selection, including terminal identifiers and integer score."""
    a, b, score = tables.choose(n, m, t, loss, gain, dp, db, BASE, cap)
    if not affected(n, m, v) or gain * 1000 <= BASE.noise * n * t:
        return a, b, score
    h = cap - t
    raw = tables.arrays()
    base = low_train.DESIGNS.index((n, m)) * tables.STRIDE
    w = unpack_from("<3H", raw, base + 3 * tables.STAKE + 6 * ((20 + t - 1) * 321 + min(loss, 320)))

    def term(j: int, d: int) -> int:
        index = ((3 + j) * 21 + h) * 321 + d
        return int(unpack_from("<H", raw, base + tables.STAKE + 2 * index)[0]) * w[j]

    if term(2, db) > term(0, dp) + term(1, dp):
        score += control.prices(BASE)[cap] - BASE.price
    if h > 1 or cap < 9:
        b = (
            packed()[((n // 100 - 1) * 21 + h) * 321 + db]
            if v.optimize
            else max(1, min(63, (b * v.noisy_scale + 50) // 100))
        )
    return a, b, score


def decide(
    n: int, m: int, t: int, loss: Any, gain: Any, dp: Any, db: Any, v: Variant, cap: int
) -> tuple[Any, Any, Any]:
    np = import_module("numpy")
    a, b, score = control.decide(n, m, t, loss, gain, dp, db, BASE, cap)
    if not affected(n, m, v):
        return a, b, score
    _, value, posterior = low_policy.tables(n, m)
    noisy = gain * 1000 > BASE.noise * n * t
    p = posterior[1, t - 1, np.minimum(loss, 320)]
    h = cap - t
    vp = value[1, 0, h, dp] * p[..., 0] + value[1, 1, h, dp] * p[..., 1]
    vb = value[1, 2, h, db] * p[..., 2]
    score = score + (noisy & (vb > vp)) * (control.prices(BASE)[cap] - BASE.price)
    if v.optimize:
        bets = np.frombuffer(packed(), np.uint8).reshape(2, 21, 321)[n // 100 - 1, h, db]
    else:
        bets = np.clip((b.astype(np.int32) * v.noisy_scale + 50) // 100, 1, 63)
    return a, np.where(noisy, bets, b), score

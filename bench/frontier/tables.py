"""Pack the training-only arrays for an integer reference requiring no numerical stack."""

from __future__ import annotations

import argparse
import zlib
from functools import cache
from hashlib import sha256
from pathlib import Path
from struct import unpack_from

from bench import low_policy, low_train
from bench.frontier import control

TABLE = Path(__file__).with_name("actions.bin")
DIGEST = "aeb502d9569090be1312954e2a805acb39d1d6ed2fcaa4646f93d6a8cfca59b1"
N = 321
STAKE = 2 * 3 * 21 * N
WEIGHT = 2 * 20 * N * 3
FINAL = 2 * 2 * 2 * N
STRIDE = STAKE * 3 + 2 * (WEIGHT + FINAL)


def generate() -> bytes:
    parts: list[bytes] = []
    for n, m in low_train.DESIGNS:
        stakes, values, weights = low_policy.tables(n, m)
        parts.extend(
            (stakes.tobytes(), values.astype("<u2").tobytes(), weights.astype("<u2").tobytes())
        )
        for extended in (False, True):
            for side in (0, 1):
                last = control.final_table(n, m, side, extended)
                parts.append(last.astype("<i2").tobytes())
    return b"".join(parts)


def validate(raw: bytes) -> bytes:
    if len(raw) != 4 * STRIDE or sha256(raw).hexdigest() != DIGEST:
        raise ValueError("corrupt policy arrays")
    return raw


@cache
def arrays() -> bytes:
    return validate(zlib.decompress(TABLE.read_bytes()))


def choose(
    n: int, m: int, t: int, loss: int, gain: int, dp: int, db: int, policy: control.Policy, cap: int
) -> tuple[int, int, int]:
    """Pure integer equivalent of control.decide and the terminal dispatch."""
    if not 2 <= t < cap <= 20 or not (0 <= dp < N and 0 <= db < N) or min(loss, gain) < 0:
        raise ValueError("bad prefix state")
    raw = arrays()
    base = low_train.DESIGNS.index((n, m)) * STRIDE
    noisy = int(1000 * gain > policy.noise * n * t)
    h = 20 - t - (20 - cap) * policy.horizon // 100
    if not 1 <= h <= 20:
        raise ValueError("unsupported horizon")

    def index(side: int, d: int) -> int:
        return ((noisy * 3 + side) * 21 + h) * N + d

    a, b, c = index(0, dp), index(1, dp), index(2, db)
    address = ((noisy * 20 + t - 1) * N + min(loss, 320)) * 6
    w0, w1, w2 = unpack_from("<3H", raw, base + 3 * STAKE + address)

    def value(i: int) -> int:
        return int(unpack_from("<H", raw, base + STAKE + 2 * i)[0])

    vp = value(a) * w0 + value(b) * w1
    vb = value(c) * w2
    score = (vp + vb) // 1000
    if noisy:
        score += policy.bonus
        if n * m == 400:
            score += policy.recovery + policy.block_bonus * int(vb > vp)
    if t + 1 == cap and cap >= 9:
        end = base + 3 * STAKE + 2 * WEIGHT

        def last(j: int, d: int) -> int:
            i = ((int(policy.terminal) * 2 + j) * 2 + noisy) * N + d
            return int(unpack_from("<h", raw, end + 2 * i)[0])

        return last(0, dp), last(1, db), score
    share = policy.volatile if noisy and policy.volatile >= 0 else policy.mix
    if n * m == 200 and not noisy and policy.small_mix >= 0:
        share = policy.small_mix
    scale = (
        policy.volatile_scale
        if n * m == 400 and noisy and policy.volatile_scale >= 0
        else policy.scale
    )
    stake = ((100 - share) * raw[base + a] + share * raw[base + b] + 50) // 100
    return max(1, min(63, (stake * scale + 50) // 100)), raw[base + c], score


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    raw = generate()
    if args.out:
        with args.out.open("xb") as handle:
            handle.write(zlib.compress(raw, 9))
    elif validate(raw) != arrays():
        raise ValueError("different packed training arrays")
    print(sha256(raw).hexdigest())


if __name__ == "__main__":
    main()

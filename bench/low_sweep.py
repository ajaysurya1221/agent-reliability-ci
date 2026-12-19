"""Count-model design screen. No archived draws or study runner required."""

from __future__ import annotations

from importlib import import_module
from typing import Any

from bench import low_paths as paths
from bench import low_policy as lp
from bench import low_replay, low_train


def explore(n: int, m: int, reps: int, mode: int, scale: int, fee: int) -> Any:
    np = import_module("numpy")
    cells = 6
    rng = np.random.default_rng([20261217, 7621, n, m])
    size = cells * reps
    counts = np.stack(
        [
            rng.choice(56 * 32, (reps, 20), p=low_train.law(n, m, noisy, q).ravel())
            for noisy in range(2)
            for q in (2, 3, 5)
        ],
        axis=1,
    ).reshape(-1, 20)
    losses, gains = counts // 32, counts % 32
    distance = np.full((2, size), 32 * np.log2(40))
    if n == 200:
        distance -= 32 * np.log2([[5 / 9], [4 / 5]])
    stops = np.full((size, 21), 10001, np.int32)
    ordinary = np.ones((size, 21), np.uint8)
    final = np.ones((size, 21), np.uint8)
    steps = paths.increments(n, m)
    levels = np.asarray([32 * np.log2(float(v)) for v in lp.terminal(n, m)])
    loss = np.zeros(size, np.int32)
    gain = loss.copy()
    for t in range(20):
        dp, db = np.ceil(distance).clip(0, 320).astype(int)
        if t >= 2:
            a, b, value = lp.routed(n, m, t, loss, gain, dp, db)
            stops[:, t] = np.minimum(stops[:, t], value)
        else:
            opening = lp.opening(n, m) - 3
            a = np.full(size, opening + mode)
            b = np.full(size, opening + scale)
        before = distance[0].copy()
        down, g = losses[:, t], gains[:, t]
        for j, stake in enumerate((a, b)):
            inc = steps[j, stake]
            distance[j] -= inc[:, 0] * down + inc[:, 1] * (n - down - g) + inc[:, 2] * g
        u = t + 1
        passed, blocked = distance <= 0
        ordinary[:, u] = np.where(passed, 2, np.where(blocked, 0, 1))
        if u >= 9:
            cut = (levels[:, None] >= before).sum(0) - 1
            final[:, u] = np.where(
                np.where(cut >= 0, down <= cut, passed), 2, np.where(blocked, 0, 1)
            )
        stops[passed | blocked, u] = -1
        loss += down
        gain += g
    return paths.pack((stops, ordinary, final, None), None, lp.Rule(fee, 700)).reshape(
        -1, cells, 12
    )


def main() -> None:
    np = import_module("numpy")
    reps = 18 * 260
    for mode, scale in [(i, 0) for i in (-6, -4, -2, 0, 2, 4, 6)] + [
        (0, j) for j in (-6, -4, -2, 2, 4, 6)
    ]:
        for fee in (190,):
            packed = np.stack(
                [explore(n, m, reps, mode, scale, fee) for n, m in low_train.DESIGNS], axis=1
            ).reshape(-1, 432, 12)
            order = np.random.default_rng(6121987).permuted(
                np.broadcast_to(np.arange(432), packed.shape[:2]), axis=1
            )
            cost, code, _ = low_replay.project(packed, order)
            hit = (code == np.tile([2, 2, 0], 144)).reshape(-1, 4, 2, 3)
            print(
                mode,
                scale,
                fee,
                round(float(hit.mean()) * 100, 3),
                round(float(cost.mean()), 2),
                (hit.mean(axis=(0, 2, 3)) * 100).round(2),
                (hit.mean(axis=(0, 1, 2)) * 100).round(2),
                flush=True,
            )


if __name__ == "__main__":
    main()

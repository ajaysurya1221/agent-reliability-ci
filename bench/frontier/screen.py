"""Fast training screen. No access to scored campaigns or validation seeds."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
from typing import Any

from bench import low_replay, low_train
from bench.frontier.control import Policy
from bench.frontier.paths import deadlines


def counts(n: int, m: int, reps: int, seed: int) -> tuple[Any, Any]:
    np = import_module("numpy")
    rng = np.random.default_rng([347731, seed, n, m])
    draws = (
        np.stack(
            [
                rng.choice(56 * 32, (reps, 20), p=low_train.law(n, m, noisy, q).ravel())
                for noisy in (0, 1)
                for q in (2, 3, 5)
            ],
            axis=1,
        )
        .reshape(-1, 20)
        .astype(np.int32)
    )
    return draws // 32, draws % 32


def evaluate(job: tuple[str, Policy, int, int]) -> str:
    name, policy, streams, seed = job
    np = import_module("numpy")
    cells = []
    for n, m in low_train.DESIGNS:
        loss_count, gain_count = counts(n, m, 18 * streams, seed)
        codes, _ = deadlines(n, m, loss_count, gain_count, policy)
        cells.append(codes.reshape(-1, 6, 12))
    tape = np.stack(cells, axis=1).reshape(streams, 432, 12)
    rng = np.random.default_rng([7384, seed])
    order = rng.permuted(np.broadcast_to(np.arange(432), tape.shape[:2]), axis=1)
    cost, code, _ = low_replay.project(tape, order)
    hit = (code == np.tile([2, 2, 0], 144)).reshape(-1, 4, 2, 3)
    rates = hit.mean(axis=0) * 100
    overall = " ".join(f"{v:6.2f}" for v in rates.mean(axis=(0, 1)))
    focus = " ".join(f"{v:6.2f}" for v in rates[2].flatten())
    return f"{name:16} {rates.mean():6.2f} {cost.mean():5.2f} | {overall} | {focus}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--streams", type=int, default=180)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--terminal", action="store_true")
    args = parser.parse_args()
    p = Policy(terminal=args.terminal)
    specs = {"base": p}
    for k, values in dict(
        mix=(10, 40, 90, 100),
        price=(90, 130, 180, 210, 260),
        bonus=(30, 60, 100),
        premium=(100, 300, 800),
        scale=(80, 90, 110, 120),
        opening=(-8, -4, 4, 8),
        block=(-8, -4, 4, 8),
        noise=(3, 8, 11),
        horizon=(50, 100),
    ).items():
        specs.update({f"{k}={v}": p._replace(**{k: v}) for v in values})
    print(
        "development       mean   cost |   0.5   0.75   1.25 | D/200/2               B/200/2",
        flush=True,
    )
    with ProcessPoolExecutor(args.workers) as pool:
        for line in pool.map(evaluate, [(k, v, args.streams, args.seed) for k, v in specs.items()]):
            print(line, flush=True)


if __name__ == "__main__":
    main()

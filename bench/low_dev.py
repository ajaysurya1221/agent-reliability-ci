"""Fresh development draws only. This driver has no selection or confirmation input."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
from typing import Any

from bench import ledger_study as ls
from bench import low_draw, low_replay, low_study
from bench import low_policy as lp
from bench.night_eval_stats import Row


def grid(section: str = "low") -> dict[str, lp.Rule]:
    if section != "low":
        return {k: lp.RULES[k] for k in ("prior", "steady")}
    return {
        **lp.RULES,
        "no_reserve": lp.Rule(180, 0, width=40, history=True),
    }


def draw(job: tuple[int, Row, int, str]) -> bytes:
    i, spec, count, section = job
    seed = ls.digest(["low-disagreement/1/development", section, i])
    rules = grid(section)
    lp.RULES.update(rules)
    return low_draw.generate(spec, seed, count, tuple(rules))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--section", choices=("low", "stress", "historical", "other", "outside"), default="low"
    )
    parser.add_argument("--streams", type=int, default=128)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    np = import_module("numpy")
    section = args.section
    cells = low_study.roster()[section]
    names = tuple(grid(section))
    width = len(cells)
    seed = ls.digest(["low-disagreement/1/development/order", section])
    rng = np.random.Generator(np.random.PCG64(int(seed, 16)))
    count = args.streams
    reps = 18 if section == "low" else 1
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        draws = pool.map(
            draw, [(i, c, count * reps, section) for i, c in enumerate(cells[: width // reps])]
        )
        tape = np.stack(
            [np.frombuffer(x, np.uint8).reshape(count, reps, -1) for x in draws], axis=2
        ).reshape(count, width, -1)
    order = rng.permuted(np.broadcast_to(np.arange(width), (count, width)), axis=1)
    target = np.array([1 + c["target"] if c["target"] else -1 for c in cells])
    valid = target >= 0
    k10 = tape[:, :, 2] == target
    if section != "low":
        prior = low_replay.project(tape[:, :, 9:21], order)[0].mean(0)
        table = tape[:, :, 21:33].copy()
        bits = table[:, :, 0] >= 128
        table[:, :, 0] &= 127
        test = low_replay.project(table, order, bits, tape[:, :, :2])[0].mean(0)
        for i in np.argsort(test - prior)[-3:]:
            print(
                cells[i].get("source"),
                cells[i].get("shape"),
                cells[i]["n"],
                cells[i]["m"],
                round(prior[i], 2),
                round(test[i], 2),
            )
    print("K10", k10[:, valid].mean(), flush=True)
    for j, name in enumerate(names):
        start = 9 + j * 12
        packed = tape[:, :, start : start + 12].copy()
        bit = packed[:, :, 0] >= 128
        packed[:, :, 0] &= 127
        if grid(section)[name].history:
            cost, code, cut = low_replay.project(packed, order, bit, tape[:, :, :2])
            active = 100 * low_replay.eligible(bit, order).mean()
        else:
            cost, code, cut = low_replay.project(packed, order)
            active = 100
        hit = code == target
        power = hit[:, valid].mean()
        groups = (
            [hit[:, [c.get("quarters") == q for c in cells]].mean() for q in (2, 3, 5)]
            if section == "low"
            else []
        )

        def stat(n: int, m: int, hit: Any = hit, cost: Any = cost) -> str:
            idx = np.array([c["n"] == n and c["m"] == m for c in cells])
            means = cost[:, idx].mean(0)
            if section == "low":
                means = means.reshape(18, -1).mean(0)
            rate = hit[:, idx].mean() * 100
            return f"{rate:.2f}/{means.mean():.2f}/{means.max():.2f}"

        print(
            *[stat(n, m) for n in (100, 200) for m in (2, 3)],
            f"{name:12} {100 * power:6.3f} {cost.mean():6.3f}"
            f" {active:6.3f} {100 * cut.mean():5.2f}",
            *[round(100 * v, 2) for v in groups],
            flush=True,
        )


if __name__ == "__main__":
    main()

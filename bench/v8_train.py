"""Fit and select empirical finite-horizon policies using development draws only."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
from itertools import product
from pathlib import Path
from typing import Any, NamedTuple

from arci.sparse import PRICES
from bench.centered_compare import transfer
from bench.centered_dev import SETS, panels
from bench.centered_worlds import POWER, draw, panel_array, seed
from bench.sparse_arrays import Design
from bench.tuned.archive import write
from bench.v8_paths import Frames, frames, increments, run

NP = import_module("numpy")
PRICES_GRID = (0.5, 1.0, 2.0, 4.0, 8.0)
STAKES = tuple(range(2, 33, 2))
MODES = (0, 1, 2)


class Data(NamedTuple):
    design: Design
    rows: Frames
    rewards: Any
    shifts: tuple[Any, Any]
    names: list[str]
    reps: int


def sample(n: int, m: int, stage: str, reps: int) -> Data:
    np = NP
    sources = panels()
    if stage != "fit":
        sources.update(transfer())
    all_rows: list[Frames] = []
    names: list[str] = []
    targets: list[int] = []
    for cell, panel in sources.items():
        if len(panel.tasks) < n:
            continue
        d = Design(cell, n, m)
        raw = panel_array(panel.subset(n))
        for shape, target in POWER.items():
            rng = np.random.default_rng(seed(d, shape, "v8-development-" + stage))
            a, b = draw(d, shape, raw, rng, reps)
            all_rows.append(frames(d, a, b, split=stage.startswith("split")))
            names.append(cell + "/" + shape)
            targets.append(target)
    # Compact transitions retain task identity through the sufficient counts.
    rows = Frames(*(np.concatenate([r[j] for r in all_rows], axis=-1) for j in range(4)))
    code = np.zeros(rows.gaps.shape, np.uint64)
    for col in range(8):
        code = (code << 8) + rows.counts[:, col].astype(np.uint64)
    # Separate the second round for the smaller warmup forecast.
    values, idx = np.unique(code, return_inverse=True)
    ids = idx.reshape(code.shape)
    second, ids[1] = np.unique(code[1], return_inverse=True)
    ids[1] += len(values)
    encoded = np.concatenate((values, second))
    c = np.stack([(encoded >> (8 * (7 - j))) & 255 for j in range(8)]).astype(np.int32)

    def effects(sign: int) -> Any:
        return increments(
            n,
            m,
            sign,
            c[:, :, None],
            np.arange(97)[None, :],
            (np.arange(len(encoded)) >= len(values))[:, None],
        )

    return Data(
        Design("dev", n, m),
        rows._replace(counts=ids.astype(np.int32)),
        np.repeat(targets, reps),
        (effects(1), effects(-1)),
        names,
        reps,
    )


def histogram(dataset: Data, side: int, options: Any) -> tuple[Any, Any]:
    """Estimate before-stopping transition laws; pool after two warmup looks."""
    np = NP
    rows = dataset.rows
    use = dataset.rewards == 1 - 2 * side
    labels = rows.buckets[:, side, use]
    effects = dataset.shifts[side]
    trans = rows.counts[:, use]
    current = np.concatenate((labels[:2] + 9 * np.arange(1, 3)[:, None], labels[2:]), axis=0)
    joint = (current * len(effects) + trans).reshape(-1)
    freq = np.bincount(joint, minlength=27 * len(effects)).reshape(27, -1)
    prob = np.zeros((27, len(options), 1024))
    for k in range(27):
        weights = freq[k]
        if weights.sum() < 25:
            weights = freq[k % 3 :: 3].sum(0)
        if not weights.sum():
            weights = freq.sum(0)
        valid = weights > 0
        w = weights[valid] / weights.sum()
        changes = np.clip(effects[valid][:, options], -320, 320)
        left = np.floor(changes).astype(np.int32)
        frac = changes - left
        for j in range(len(options)):
            prob[k, j] = np.bincount(
                left[:, j] % 1024, weights=w * (1 - frac[:, j]), minlength=1024
            )
            prob[k, j] += np.bincount(
                (left[:, j] + 1) % 1024, weights=w * frac[:, j], minlength=1024
            )
    mixing = np.zeros((2, 9, 9))
    for t in (0, 1):
        for k in range(9):
            weights = np.bincount(labels[t + 1, labels[t] == k], minlength=9)
            mixing[t, k] = weights / weights.sum() if weights.sum() else np.eye(9)[k]
    return np.fft.rfft(prob), mixing


def train(data: Data, mode: str = "project") -> Any:
    """One policy for each fee, horizon and direction. Retire on zero value."""
    np = NP
    n, m = data.design.tasks, data.design.points
    prices = PRICES[n, m]
    options = np.array([32 * v + a for v in MODES for a in STAKES])
    output = np.zeros((5, 5, 20, 2, 9, 321), np.uint8)
    for i in (0, 1):
        fft, mix = histogram(data, i, options)
        normal, rare = prices[i], prices[2 + i]
        grid = PRICES_GRID
        if mode == "fine":
            grid = {
                (100, 2): (0.94, 1.04, 1.1, 1.18, 1.3),
                (100, 3): (1.05, 1.15, 1.25, 1.35, 1.45),
                (200, 2): (2.0, 2.5, 3.0, 3.5, 4.0),
                (200, 3): (6.0, 8.0, 12.0, 16.0, 24.0),
            }[n, m]
        factors = np.asarray(grid)[:, None, None]
        fees = np.array([rare, (normal + rare) / 2, normal] * 3) * 0.0001
        costs = factors * fees[None, :, None]
        allowed = np.ones((9, len(options)), bool)
        if mode == "delayed":
            allowed[:3] = options <= 32
        if mode == "plain":
            allowed[:] = options <= 32

        def step(
            values: Any, zone: int, fft: Any = fft, allowed: Any = allowed, costs: Any = costs
        ) -> tuple[Any, Any]:
            padded = np.zeros((5, 9, 1024))
            padded[:, :, :321] = values
            padded[:, :, -320:] = 1.0
            expected = np.fft.irfft(
                np.fft.rfft(padded)[:, :, None, :] * fft[zone * 9 : (zone + 1) * 9], axis=-1
            )[..., :321]
            feasible = allowed if zone == 0 or mode != "delayed" else options[None, :] <= 32
            expected = np.where(feasible[None, :, :, None], expected, -1.0)
            # Prefer the simpler action on numerical ties.
            expected = np.round(expected, 11)
            best = expected.max(2) - costs
            actions = options[expected.argmax(2)]
            best[:, :, 0] = 1.0
            actions[best <= 0] = 0
            actions[:, :, 0] = 0
            return np.maximum(best, 0.0), actions

        v = np.zeros((5, 9, 321))
        v[:, :, 0] = 1.0
        policy = []
        for left in range(1, 19):
            v, a = step(v, 0)
            policy.append(a)
            limit = left + 2
            if limit < 16:
                continue
            dest = output[limit - 16, :, :, i]
            dest[:, 2:limit] = np.stack(policy[::-1], axis=1)
            second, action = step(mix[1] @ v, 2)
            dest[:, 1] = action
            _, action = step(mix[0] @ second, 1)
            dest[:, 0] = action
    return output


def evaluate(data: Data, table: Any, band: int) -> tuple[Any, Any]:
    np = NP
    r, _ = run(data.design, data.rows, table, band, data.shifts)
    rates = (r.verdict == data.rewards).reshape(-1, data.reps).mean(1)
    cost = r.launches.reshape(-1, data.reps).mean(1)
    return np.round(rates[:8].reshape(2, 4).mean(0), 7), cost


def describe(data: Data, table: Any, band: int) -> dict[str, Any]:
    rates, cost = evaluate(data, table, band)
    return dict(
        accuracy=rates.tolist(),
        max_mean=float(cost.max()),
        overall=float(rates.mean()),
        worst=data.names[int(cost.argmax())],
        mean=float(cost[:8].mean()),
        costs=cost.tolist(),
    )


def solve(job: tuple[int, int, str, str, int, int]) -> None:
    n, m, folder, mode, fit_reps, dev_reps = job
    np = NP
    ref = sample(n, m, "fit", fit_reps)
    tables = train(ref, mode)
    path = Path(folder) / f"{n}-{m}-{mode}"
    np.save(path.with_suffix(".npy"), tables, allow_pickle=False)
    data = sample(n, m, "select", dev_reps)
    summary = {}
    for k, fee, band in product(range(5), range(5), (0, 100)):
        limit = k + 16
        table = tables[k, fee, :limit]
        stats = describe(data, table, band)
        key = f"{limit}-{fee}-{band}"
        summary[key] = stats
    write(path.with_suffix(".json"), dict(rows=summary, names=data.names))
    for limit in (19.35, 19.65, 21.0, 41.0):
        best = max(
            ((v["overall"], k) for k, v in summary.items() if v["max_mean"] <= limit),
            default=(0, ""),
        )
        if best[1]:
            v = summary[best[1]]
            print(
                n, m, limit, best[1], round(v["max_mean"], 2), v["worst"], v["accuracy"], flush=True
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--mode", choices=("project", "delayed", "plain", "fine"), default="project"
    )
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--fit", type=int, default=1300)
    parser.add_argument("--dev", type=int, default=500)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=False)
    todo = [(n, m, str(args.out), args.mode, args.fit, args.dev) for n, m in SETS]
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        list(pool.map(solve, todo))

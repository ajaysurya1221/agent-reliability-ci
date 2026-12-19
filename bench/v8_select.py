"""Deterministic policy search over directional fee schedules on development data."""

from __future__ import annotations

import argparse
from base64 import b85encode
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
from random import Random
from typing import Any
from zlib import compress

from arci import centered_v2
from bench.centered_dev import SETS
from bench.tuned.archive import read, write
from bench.v8_train import NP, Data, describe, evaluate, sample

BANKS = (("a", "project"), ("b", "fine"), ("c", "plain"), ("d", "delayed"))
# Entries are 0..19, first the project grid, then fine, plain and delayed.
MODES = (*range(13), 15, 16, 17)
Gene = tuple[int, ...]


def banks(n: int, m: int) -> Any:
    return NP.concatenate(
        [
            NP.load(Path("runs") / f"v8-dev-{folder}" / f"{n}-{m}-{name}.npy", allow_pickle=False)
            for folder, name in BANKS
        ],
        axis=1,
    )


def realize(bank: Any, gene: Gene) -> Any:
    """Select action rows by *past* regime and direction. No current labels."""
    limit = gene[0]
    book = bank[limit - 16]
    table = book[gene[2], :limit].copy()
    for side in (0, 1):
        table[:2, side] = book[gene[2 + side], :2, side]
        for k in range(9):
            category = k // 3
            high = k % 3 == 2
            j = 4 + side * 6 + category * 2 + int(high)
            table[2:, side, k] = book[gene[j], 2:limit, side, k]
            # Optional distance retirement for residual and persistent regimes.
            cutoff = gene[16 + side * 3 + category]
            if cutoff < 320:
                table[3:, side, k, cutoff:] = 0
    if len(gene) > 22:
        table = NP.concatenate([table, table[:, :, [2, 5, 8]]], axis=2)
        for i in (0, 1):
            for k in range(3):
                index = 22 + i * 3 + k
                table[2:, i, 9 + k] = book[gene[index], 2:limit, i, k * 3 + 2]
                table[3:, i, 9 + k, gene[16 + i * 3 + k] :] = 0
            if gene[28 + i]:
                table[0, i, :] = gene[28 + i]
    if len(gene) > 30:
        # Cost control at moderate disagreement need not retire a side at high noise.
        for i in (0, 1):
            for j, indices in enumerate(((0, 1, 3, 4, 6, 7), (9, 10, 11), (2, 5, 8))):
                ix = 30 + 3 * i + j
                table[4:, i, indices, gene[ix] :] = 0
                bump = gene[ix + 6]
                if bump:
                    values = table[2:, i, indices].astype(NP.int32)
                    a = (values - 1) % 32 + 1
                    table[2:, i, indices] = NP.where(
                        values, values - a + NP.clip(a + bump, 2, 32), 0
                    )
            if gene[42 + i]:
                table[1, i, :] = gene[42 + i]
    return table


def quality(rates: Any, cost: Any, n: int, m: int, budget: float) -> float:
    np = NP
    # Marginal weight for closing the two biggest gaps against raw Tango.
    loss = float(np.mean(1 - rates) + 0.08 * (2 - rates[0] - rates[2]))
    excess = np.maximum(cost - budget, 0)
    return -(
        loss
        + 0.003 * float(cost[:8].mean())
        + 0.065 * float(excess.max())
        + 0.010 * float(excess.sum())
    )


def search(data: Data, bank: Any, steps: int, baseline: Gene = ()) -> list[Gene]:
    n, m = data.design.tasks, data.design.points
    rng = Random(f"v8-dev-search/{n}/{m}")
    best: dict[Gene, float] = {}

    def consider(gene: Gene) -> None:
        if gene in best:
            return
        table = realize(bank, gene)
        rates, cost = evaluate(data, table, gene[1])
        best[gene] = quality(rates, cost, n, m, 19.40 if baseline else 19.30)

    if baseline:
        consider(baseline + baseline[5:16:2] + (0, 0))
    for horizon, fee, band in product((16, 18, 20), MODES, (0, 100)):
        trial = (horizon, band) + 14 * (fee,) + 6 * (320,)
        consider(trial + 6 * (fee,) + (0, 0) if baseline else trial)
    for _ in range(steps):
        rank = sorted(best, key=lambda g: -best[g])[:24]
        parent = rng.choice(rank[: rng.choice((3, 12, 24))])
        child = list(parent)
        for _ in range(rng.choice((1, 1, 2, 3, 5))):
            place = rng.randrange(len(child))
            if place == 0:
                child[0] = rng.randrange(16, 21)
            elif place == 1:
                child[1] = rng.choice((0, 0, 50, 100, 150, 200))
            elif place >= 28:
                child[place] = rng.randrange(8, 33, 2)
            elif place < 16 or place >= 22:
                child[place] = rng.choice(MODES)
            else:
                child[place] = rng.choice((140, 150, 160, 170, 180, 190, 200, 220, 250, 320, 320))
        consider(tuple(child))
    return sorted(best, key=lambda g: -best[g])[:16]


def select(job: tuple[int, int, int, int, int, str, Path | None]) -> None:
    n, m, reps, steps, review, folder, source = job
    bank = banks(n, m)
    baseline = tuple(read(source / f"{n}-{m}.json")["rows"][0]["gene"]) if source else ()
    data = sample(n, m, "split-search" if source else "search", reps)
    choices = search(data, bank, steps, baseline)
    if baseline:
        choices.append(baseline + baseline[5:16:2] + (0, 0))
    # Keep the entire panel and all outcomes. A development screen is never confirmation.
    large = sample(n, m, "split-review" if source else "review", review)
    rows: list[dict[str, Any]] = []
    for gene in choices:
        table = realize(bank, gene)
        rates, cost = evaluate(large, table, gene[1])
        entry = describe(large, table, gene[1])
        entry.update(gene=gene, objective=quality(rates, cost, n, m, 19.47))
        rows.append(entry)
    rows.sort(key=lambda r: -r["objective"])
    out = Path(folder) / f"{n}-{m}.json"
    write(out, dict(rows=rows, panels=data.names, reps=reps, review=review, steps=steps))
    top = rows[0]
    print(
        n, m, top["gene"], top["accuracy"], top["mean"], top["max_mean"], top["worst"], flush=True
    )


def encode(n: int, m: int, gene: Gene) -> tuple[dict[str, Any], str]:
    table = realize(banks(n, m), gene)
    encoded = b85encode(compress(table.tobytes(), level=9)).decode("ascii")
    rule = centered_v2.decode(n, m, gene[0], gene[1], encoded)
    return dict(limit=rule.limit, band=rule.band, gene=gene, digest=rule.digest), encoded


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--reps", type=int, default=300)
    p.add_argument("--steps", type=int, default=750)
    p.add_argument("--review", type=int, default=2400)
    p.add_argument("--initial", type=Path)
    args = p.parse_args()
    args.out.mkdir(exist_ok=False)
    jobs = [
        (n, m, args.reps, args.steps, args.review, str(args.out), args.initial) for n, m in SETS
    ]
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        list(pool.map(select, jobs))

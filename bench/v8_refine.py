"""Last development stage. Separate moderate-noise retirement and stake adjustments."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from random import Random
from typing import Any

from bench.v8_select import (
    MODES,
    SETS,
    Gene,
    banks,
    describe,
    evaluate,
    quality,
    read,
    realize,
    sample,
    write,
)


def refine(job: tuple[int, int, Path, int, int, int]) -> None:
    n, m, path, reps, review, steps = job
    original = read(Path("runs/v8-search-b") / f"{n}-{m}.json")["rows"]
    bank = banks(n, m)
    rng = Random(f"v8-refinement/{n}/{m}")
    data = sample(n, m, "split-refine", reps)
    best: dict[Gene, float] = {}

    def test(g: Gene) -> None:
        if g in best:
            return
        table = realize(bank, g)
        rates, cost = evaluate(data, table, g[1])
        best[g] = quality(rates, cost, n, m, 19.48) + 0.0025 * float(cost[:8].mean())

    seeds = [
        tuple(row["gene"]) + (321,) * 6 + (0,) * 8
        for row in (original[0], original[-1], original[1])
    ]
    for base in seeds:
        test(base)
        for limit in (18, 19, 20):
            for k in (165, 180, 195, 215, 321):
                test((limit,) + base[1:30] + (k, k, 321) * 2 + base[36:])
    for _ in range(steps if (n, m) == (100, 2) else steps // 3):
        rank = sorted(best, key=lambda g: -best[g])
        g = list(rng.choice(rank[: rng.choice((3, 10, 25))]))
        for _ in range(rng.choice((1, 1, 2, 3, 4))):
            j = rng.randrange(44) if rng.random() < 0.57 else rng.randrange(28, 44)
            if j == 0:
                g[j] = rng.randrange(17, 21)
            elif j == 1:
                g[j] = rng.choice((0, 0, 50, 100, 150))
            elif j < 16 or 22 <= j < 28:
                g[j] = rng.choice(MODES)
            elif j in (28, 29, 42, 43):
                g[j] = rng.choice((0, 0, *range(8, 33, 2)))
            elif 36 <= j <= 41:
                g[j] = rng.randrange(-5, 8)
            else:
                g[j] = rng.choice((*range(140, 231, 5), 260, 320))
        test(tuple(g))
    choices = list(dict.fromkeys(seeds + sorted(best, key=lambda g: -best[g])[:14]))
    large = sample(n, m, "split-final", review)
    rows: list[dict[str, Any]] = []
    for g in choices:
        t = realize(bank, g)
        rates, cost = evaluate(large, t, g[1])
        row = describe(large, t, g[1])
        row.update(
            gene=g, objective=quality(rates, cost, n, m, 19.49) + 0.0025 * float(cost[:8].mean())
        )
        rows.append(row)
    rows.sort(key=lambda r: -r["objective"])
    write(
        path / f"{n}-{m}.json",
        dict(rows=rows, panels=data.names, reps=reps, review=review, steps=steps),
    )
    top = rows[0]
    print(
        n, m, top["gene"], top["accuracy"], top["mean"], top["max_mean"], top["worst"], flush=True
    )


def assemble(source: Path, dest: Path) -> None:
    """Lock in the last development change. Retain the better side of each finalist."""
    dest.mkdir(exist_ok=False)
    for n, m in SETS:
        name = f"{n}-{m}.json"
        result = read(source / name)
        if (n, m) == (100, 2):
            block, passing = (result["rows"][i]["gene"] for i in (0, 2))
            left = (2, 4, 5, 6, 7, 8, 9, 16, 17, 18, 22, 23, 24, 28, 30, 31, 32, 36, 37, 38, 42)
            gene = [passing[i] if i in left else v for i, v in enumerate(block)]
            gene[31] = gene[34] = 177
            gene[32] = 220
            data = sample(n, m, "split-final", result["review"])
            row = describe(data, realize(banks(n, m), tuple(gene)), gene[1])
            row.update(
                gene=gene, selection="development crossover with moderate and high-noise cutoffs"
            )
            result["rows"].insert(0, row)
        write(dest / name, result)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--assemble", type=Path)
    p.add_argument("--steps", type=int, default=1850)
    p.add_argument("--reps", type=int, default=365)
    p.add_argument("--review", type=int, default=5500)
    args = p.parse_args()
    if args.assemble:
        assemble(args.assemble, args.out)
        raise SystemExit(0)
    args.out.mkdir(exist_ok=False)
    with ProcessPoolExecutor(max_workers=4) as pool:
        list(
            pool.map(
                refine, [(n, m, args.out, args.reps, args.review, args.steps) for n, m in SETS]
            )
        )

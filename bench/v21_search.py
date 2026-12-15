"""Development-only screen. Search a finite family of continuation policies."""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
from itertools import pairwise, product
from typing import Any

from bench.centered_compare import panels, transfer
from bench.centered_dev import SETS
from bench.centered_worlds import POWER, panel_array, seed
from bench.sparse_arrays import Design
from bench.v21_paths import REGIMES, Frames, policy, prepare, run
from bench.v21_worlds import SHAPES, generate, grid


def fit(design: tuple[int, int]) -> dict[str, Any]:
    np = import_module("numpy")
    n, m = design
    p = policy(n, m)
    sources = panels() | transfer()
    cells: list[tuple[Design, str, int | None]] = [
        (Design(src, n, m), s, y)
        for src, h in sources.items()
        if len(h.tasks) >= n
        for s, y in (SHAPES if src == "oa-tool" else POWER).items()
    ]
    cells.extend(
        (d, s, None) for d, s, _ in grid(n, m) if d.cell in ("noise10", "noise40", "noise80")
    )
    reps = 600
    data = []
    for d, shape, _ in cells:
        panel = None if d.cell.startswith("noise") else panel_array(sources[d.cell].subset(n))
        rng = np.random.default_rng(seed(d, shape, "v21-screen"))
        data.append(prepare(d, *generate(d, shape, panel, rng, reps)))
    f = Frames(*(np.concatenate([r[j] for r in data], axis=-1) for j in range(4)))
    tab = np.frombuffer(p.data, dtype=np.uint8).reshape(p.limit, 2, REGIMES, 321)
    r, _ = run(Design("screen", n, m), f, tab, 0)
    chosen = None
    best = None
    N = sum(y is not None for _, _, y in cells)
    outcomes = (
        r.verdict[: N * reps].reshape(N, reps) == np.asarray([y for _, _, y in cells[:N]])[:, None]
    )
    times = np.arange(6, p.limit, dtype=np.int32)[:, None]
    cuts = {}
    for i in range(4):
        t = times[np.minimum((times[:, 0] - 6) // 2, 3) == i]
        for k in range(5, 81, 5):
            cuts[i, k] = (
                np.where(100 * f.gaps[t[:, 0]] <= k * n * m * t, 1 + 2 * t, 41)
                .min(0)
                .astype(np.int16)
            )
    tried = 0
    for band in product(range(5, 46, 5), range(10, 61, 10), range(20, 81, 10), range(20, 81, 10)):
        if any(left > right for left, right in pairwise(band)):
            continue
        tried += 1
        stop = np.minimum.reduce([r.launches, *(cuts[i, k] for i, k in enumerate(band))])
        cost = stop.reshape(-1, reps).mean(1)
        correct = outcomes & (stop[: N * reps] == r.launches[: N * reps]).reshape(N, reps)
        rates = correct.mean(1)
        objective = (
            round(max(0.0, float(cost.max() - 19.35)), 4),
            -float(rates.min()),
            -float(rates.mean()),
            float(cost.mean()),
        )
        if best is None or objective < best:
            best = objective
            worst = cells[int(cost.argmax())]
            chosen = dict(
                design=design,
                band=band,
                objective=objective,
                peak=float(cost.max()),
                worst=worst[0].name + "/" + worst[1],
                rates=rates[:10].tolist(),
            )
    if chosen is None:
        raise ValueError("no candidate")
    return dict(chosen=chosen, tried=tried)


if __name__ == "__main__":
    with ProcessPoolExecutor(max_workers=4) as pool:
        for item in pool.map(fit, SETS):
            print(item, flush=True)

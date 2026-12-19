"""Additional sweep of gap bands conditioned on historical task uncertainty."""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
from itertools import product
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
    cells = [
        (Design(src, n, m), s, y)
        for src, h in sources.items()
        if len(h.tasks) >= n
        for s, y in (SHAPES if src == "oa-tool" else POWER).items()
    ]
    count = len(cells)
    cells.extend(
        (d, s, 0)
        for d, s, _ in grid(n, m)
        if d.cell in ("noise10", "noise40", "noise60", "noise80")
    )
    reps = 700
    data = []
    varying = []
    for d, shape, _ in cells:
        panel = None if d.cell.startswith("noise") else panel_array(sources[d.cell].subset(n))
        rng = np.random.default_rng(seed(d, shape, "v21-refine"))
        a, b = generate(d, shape, panel, rng, reps)
        data.append(prepare(d, a, b))
        hist = (b.astype(np.int16) - a).cumsum(1, dtype=np.int16)
        fixed = (hist == np.arange(1, 21)[None, :, None]).sum(2)
        varying.append(((b & ~a).sum(2).cumsum(1) - fixed * np.arange(1, 21)).T)
    f = Frames(*(np.concatenate([r[j] for r in data], axis=-1) for j in range(4)))
    tab = np.frombuffer(p.data, dtype=np.uint8).reshape(p.limit, 2, REGIMES, 321)
    r, _ = run(Design("screen", n, m), f, tab, 0)
    target = np.asarray([y for _, _, y in cells])[:, None]
    correct = r.verdict.reshape(-1, reps) == target
    times = np.arange(6, p.limit, dtype=np.int32)[:, None]
    gain = np.concatenate(varying, axis=-1)[5 : p.limit - 1]
    margin = n * m * times
    gaps = f.gaps[6 : p.limit]
    active = []
    for high in (
        (15, 25, 35, 45),
        (30, 40, 50, 60),
        (40, 50, 60, 70),
        (50, 60, 65, 70),
        (55, 65, 70, 75),
    ):
        cuts = []
        for band in product(
            (5, 10, 15, 20, 25, 30), (15, 20, 25, 30, 35, 40), (25, 35, 45, 55, 65)
        ):
            if not band[0] <= band[1] <= band[2]:
                continue
            pct = np.asarray(band)[np.minimum((times - 6) // 2, 2)]
            cuts.append(
                (band, np.where(100 * gaps <= pct * margin, 2 * times + 1, 41).astype(np.int8))
            )
        strong = np.asarray(high)[np.minimum((times - 6) // 2, 3)]
        tail = np.where(100 * gaps <= strong * margin, 2 * times + 1, 41).astype(np.int8)
        for trigger in (4, 5, 6, 7, 8, 9):
            mask = 200 * gain >= trigger * n * times
            for band, weak in cuts:
                stop = np.minimum(r.launches, np.where(mask, tail, weak).min(0))
                cost = stop.reshape(-1, reps).mean(1)
                win = (correct & (stop == r.launches).reshape(-1, reps))[:count].mean(1)
                objective = (
                    round(max(0.0, float(cost.max() - 19.45)), 3),
                    -float(win.mean() + 0.05 * win.min()),
                    float(cost.mean()),
                )
                active.append(
                    (objective, band, high, trigger, float(cost.max()), win[:10].tolist())
                )
    return dict(design=design, tried=len(active), best=min(active))


if __name__ == "__main__":
    with ProcessPoolExecutor(max_workers=4) as pool:
        for item in pool.map(fit, SETS):
            print(item, flush=True)

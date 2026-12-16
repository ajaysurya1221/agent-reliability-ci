"""Extra development cells around the weaknesses identified in the first review."""

from __future__ import annotations

from importlib import import_module
from itertools import product
from typing import Any

from bench.centered_worlds import POWER, draw
from bench.sparse_arrays import Design

SHAPES = {**POWER, "mixed1": -1, "mixed2": -1, **{f"swap{p}": 1 for p in (50, 75, 90, 95)}}
NOISE = (10, 20, 30, 35, 40, 50, 55, 60, 70, 80)


def grid(tasks: int, points: int) -> list[tuple[Design, str, int | None]]:
    return [
        (Design(f"noise{noise}", tasks, points), f"loss{j}", 1 if j < 4 else -1 if j > 4 else None)
        for noise, j in product(NOISE, range(9))
    ]


def generate(d: Design, shape: str, panel: Any, rng: Any, reps: int) -> tuple[Any, Any]:
    np = import_module("numpy")
    if d.cell.startswith("noise"):
        noise = int(d.cell[5:])
        j = int(shape[4:])
        # Joint multinomial law in 1/2000 units. Baseline pass rate 80%.
        # No-change disagreement noise/1000. Mean loss j*m/4.
        if noise not in NOISE or j not in range(9):
            raise ValueError("invalid independent cell")
        x = rng.integers(0, 2000, (reps, 20, d.tasks), dtype=np.int16)
        return x < 1600, (x >= noise + 5 * j * d.points) & (x < 1600 + noise)
    if shape not in SHAPES or shape in POWER:
        return draw(d, shape, panel, rng, reps)
    a, b = draw(d, "identical", panel, rng, reps)
    k = 2 * d.tasks * d.points // 100
    if shape.startswith("mixed"):
        gains = int(shape[5:])
        losses = k + gains
        prob = 1.0
    else:
        losses = gains = k
        prob = int(shape[4:]) / 100
    # All altered tasks are stable across the original panel. Fix their
    # identities before drawing corruption masks. Flip each independently.
    for pool, count, bit in (
        (panel.all(axis=(0, 1)), losses, False),
        (~panel.any(axis=(0, 1)), gains, True),
    ):
        ids = np.flatnonzero(pool)
        if len(ids) < count:
            raise ValueError("not enough stable tasks")
        cols = ids[np.argpartition(rng.random((reps, len(ids))), count - 1, axis=1)[:, :count]]
        rows = np.arange(reps)[:, None]
        b[rows, :, cols] = np.where(rng.random((reps, count, 20)) < prob, bit, b[rows, :, cols])
    return a, b

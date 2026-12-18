"""Paired development draws, with each action fixed before its outcome is read."""

from __future__ import annotations

from importlib import import_module
from typing import Any

from bench import apex_eval_paths, apex_oof, night_stress, v21
from bench.frontier import online, paths
from bench.frontier.control import Policy
from bench.night_eval_stats import Row
from bench.sparse_arrays import Design

# 0..8 inherited Apex and K10 columns. Four records of 12 possible deadlines
# follow: PR 95 (compatibility in high bit), direct, local, released. Final
# record is the matched-capital released rule. Column 69 carries the routing bit
# and the new error-first veto on the Apex fallback (bit 1). Bit 2 records
# that a compatible paid prefix had identical baseline answers.
WIDTH = 70


def _rows(
    old: Any, new: Any, masks: tuple[Any, Any] | None, i: int
) -> list[list[tuple[int | None, int | None]]]:
    rows: list[list[tuple[int | None, int | None]]] = []
    for t, (a, b) in enumerate(zip(old[i].tolist(), new[i].tolist(), strict=True)):
        if masks is None:
            rows.append(list(zip(map(int, a), map(int, b), strict=True)))
        else:
            rows.append(
                [
                    (None if x else int(u), None if y else int(v))
                    for u, v, x, y in zip(
                        a, b, masks[0][i, t].tolist(), masks[1][i, t].tolist(), strict=True
                    )
                ]
            )
    return rows


def _audit(
    d: Design,
    old: Any,
    new: Any,
    masks: tuple[Any, Any] | None,
    data: Any,
    edge: Any,
    path: online.Route,
    policy: Policy,
    offset: int,
) -> None:
    np = import_module("numpy")
    for i in set(map(int, np.flatnonzero(edge))) | {len(old) - 1}:
        rows = _rows(old, new, masks, i)
        for c in range(12) if edge[i] else (offset,):
            result = online.run(d, rows, c + 9, path, policy)
            exact = 5 * (result.launches // 2) + result.code
            if not edge[i] and data[i, c] != exact:
                raise ArithmeticError(
                    f"exact replay divergence {d} {i} {path} {c + 9} {data[i, c]} vs {exact}"
                )
            data[i, c] = exact


def build(
    d: Design,
    old: Any,
    new: Any,
    base: Any,
    policy: Policy,
    offset: int,
    masks: tuple[Any, Any] | None = None,
) -> tuple[Any, Any, Any]:
    """The early-stop guard on either branch makes the bit observable."""
    np = import_module("numpy")
    n, m = d.tasks, d.points
    prev = import_module("bench.low_paths")
    x, y = old[:, :2], new[:, :2]
    flip = (x[:, 0] != x[:, 1]).sum(1)
    total = (x != y).sum((1, 2))
    repeats = ((x[:, 0] != y[:, 0]) & (x[:, 1] != y[:, 1]) & (x[:, 0] == x[:, 1])).sum(1)
    ok = (100 * flip <= 4 * n) & (100 * total <= 16 * n) & (100 * repeats <= n)
    if masks is not None:
        ok &= ~(masks[0][:, :2] | masks[1][:, :2]).any((1, 2))
    loss = (old & ~new).sum(2, dtype=np.int32)
    gain = (new & ~old).sum(2, dtype=np.int32)
    baseline = old.sum(2, dtype=np.int32).cumsum(1, dtype=np.int32)
    direct, edge = paths.deadlines(n, m, loss, gain, policy, baseline=baseline)
    if masks is not None:
        edge |= (masks[0] | masks[1]).any((1, 2))
    _audit(d, old, new, masks, direct, edge, "direct", policy, offset)
    # The current switch only needs two observed rounds on the actual Apex path.
    # Its separate history bit is more conservative, common to both opening paths.
    reached = (base[:, 0] >= 5) & ok
    bit = reached & (direct[:, 0] >= 10)
    fallback = prev._clip(base[:, 0], base[:, 1])
    local = np.where(fallback % 5 == 4, fallback - 3, fallback).astype(np.uint8)
    local_edge = np.zeros(len(old), bool)
    ids = np.flatnonzero(reached)
    if len(ids):
        initial = prev._opening(n, m, x[ids], y[ids])
        local[ids], local_edge[ids] = paths.deadlines(
            n, m, loss[ids], gain[ids], policy, initial, baseline[ids]
        )
        if masks is not None:
            local_edge |= reached & (masks[0] | masks[1]).any((1, 2))
    _audit(d, old, new, masks, local, local_edge, "local", policy, offset)
    for i in (0, len(old) - 1):
        if online.observable(d, _rows(old, new, masks, i)[:2], policy) != bit[i]:
            raise ArithmeticError("unobservable history bit")
    return direct, local, bit


def sample(spec: Row, d: Design, rng: Any, size: int) -> tuple[Any, Any, tuple[Any, Any] | None]:
    np = import_module("numpy")
    if spec.get("family") == "transport":
        # Prospective selection only. A different distribution per task. The
        # shared uniform used within a pair leaves both marginals unchanged.
        n = d.tasks
        v = n // 50 if spec["variant"] == "sparse" else 3 * n // 50
        x = (np.arange(n) + 0.5) / n
        base = np.where(x < 0.68, 1 - x**3 / 38, x**2 / 150)
        base[-v:] = np.linspace(0.2, 0.77, v)
        shrink = 1 - spec["ratio"] * float(d.margin) / base.mean()
        old = rng.random((size, 20, n))
        same = rng.random(old.shape) < (0.25 + 0.5 * x)
        return old < base, np.where(same, old, rng.random(old.shape)) < base * shrink, None
    if spec.get("family") == "transfer":
        # Heterogeneous, off-grid, with varying coupling within pairs.
        rate = np.linspace(0.973, 0.999, 4 * d.tasks // 5)
        rest = np.linspace(0.001, 0.026, d.tasks - len(rate))
        base = np.concatenate((rate, rest))
        shrink = 1 - spec["ratio"] * float(d.margin) / base.mean()
        old_draw = rng.random((size, 20, d.tasks))
        independent = rng.random(old_draw.shape)
        coin = rng.random(old_draw.shape) < spec["coupling"]
        return old_draw < base, np.where(coin, old_draw, independent) < (base * shrink), None
    if spec.get("family") == "concentrated_boundary":
        a, b = import_module("bench.low_draw")._concentrated(d, rng, size)
        return a, b, None
    if "family" in spec:
        a, b, x, y = apex_oof.draw(spec, rng, size)
        return a, b, None if x is None else (x, y)
    hist = None if spec["layout"] == "independent" else night_stress.panel(d.cell, d.tasks)
    a, b = apex_eval_paths.draw(spec, d, hist, rng, size)
    return a, b, None


def generate(job: tuple[Row, int, int, Policy]) -> Any:
    spec, seed, count, policy = job
    np = import_module("numpy")
    previous = import_module("bench.low_draw")
    released = import_module("bench.frontier.released")
    name = "oof-" + spec["population"] if "family" in spec else spec["source"]
    d = Design(name, spec["n"], spec["m"])
    rng = np.random.default_rng(seed)
    result = np.empty((count, WIDTH), np.uint8)
    for start in range(0, count, 2000):
        data = result[start : start + 2000]
        old, new, masks = sample(spec, d, rng, len(data))
        offset = (seed + start // 2000) % 12
        for arm in (old, new):
            arm.setflags(write=False)
        if masks is not None:
            previous._missing(d, old, new, *masks, ("steady",), data[:, :21])
        else:
            previous._complete(spec, d, old, new, ("steady",), data[:, :21], offset, False)
        fallback = data[:, :2].copy()
        failed = np.zeros(len(data), dtype=bool)
        if masks is not None:
            # Legacy checks a simultaneous BLOCK first. Each conflict stops on
            # the very same round, so only the fallback verdict needs correction.
            missing = (masks[0].sum(2) + masks[1].sum(2)).cumsum(1)
            t = fallback[:, 0].astype(np.int64) // 2
            failed = missing[np.arange(len(t)), t - 1] * v21.ERROR_DENOMINATOR > 2 * d.tasks * t
            fallback[failed, 1] = 3
        data[:, 21:33], data[:, 33:45], data[:, 69] = build(
            d, old, new, fallback, policy, offset, masks
        )
        stable = (data[:, 69] == 1) & (old[:, 0] == old[:, 1]).all(axis=1)
        data[:, 69] |= stable.astype(np.uint8) * 4
        data[:, 69] |= failed.astype(np.uint8) * 2
        for j in (45, 57):
            data[:, j : j + 12] = released.pack(d.tasks, d.points, old, new, masks, matched=j == 57)
    return result

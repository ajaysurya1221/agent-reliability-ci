"""Batched counterfactual deadlines checked against the exact online rule."""

from __future__ import annotations

from functools import cache
from importlib import import_module
from math import log2
from typing import Any

from arci.schema import Verdict
from bench import apex_stop, v21
from bench import low_policy as lp
from bench.ledger_policy import CODES, INC, selected
from bench.sparse_arrays import Design

EPS = 1e-7


@cache
def initial(n: int, m: int, down: int, g: int) -> tuple[Any, Any]:
    """Exact first wealth and second bets, grouped by first difference.

    At t=1 the two tied cells have identical Apex forecasts. First distances,
    mode and both predicted shifts depend only on the first two counts.
    """
    np = import_module("numpy")
    d = Design("prefix", n, m)
    s = apex_stop.state(n, m, selected(d))
    s.step_pairs([(1, 0)] * down + [(0, 1)] * g + [(0, 0)] * (n - down - g))
    start = np.array([32 * log2(40 * y / x) for x, y in s.wealth_ratios()])
    step = np.zeros((2, 9))
    if not any(s.crossings):
        for side, sign in enumerate((1, -1)):
            vec, den, a = s.forecast(side)
            for j, num in enumerate((down, n - down - g, g)):
                if not num:
                    continue
                z = vec[(0, down + g, down)[j]]
                for delta in (-1, 0, 1):
                    y = 100 * (n * den * delta - n * z + sum(vec)) + m * n * den
                    step[side, 3 * j + 1 + delta] = 32 * log2(
                        1 + sign * a * y / (64 * (100 - sign * m) * n * den)
                    )
    return start, step


@cache
def increments(n: int, m: int) -> Any:
    np = import_module("numpy")
    sign = np.asarray([1, -1])[:, None, None]
    stake = np.arange(64)[None, :, None]
    delta = np.arange(-1, 2)
    return 32 * np.log2(1 + sign * stake * (100 * delta + m) / (64 * (100 - sign * m)))


def _opening(n: int, m: int, x: Any, y: Any) -> tuple[Any, Any]:
    np = import_module("numpy")
    a, b = (y.astype(np.int32) - x).transpose(1, 0, 2)
    keys = (a < 0).sum(1) * (n + 1) + (a > 0).sum(1)
    row = np.arange(len(x), dtype=np.int32)[:, None]
    matrix = np.bincount((9 * row + 3 * a + b + 4).ravel(), minlength=9 * len(x)).reshape(-1, 9)
    unique, ind = np.unique(keys, return_inverse=True)
    tables = [initial(n, m, *divmod(int(k), n + 1)) for k in unique]
    seed = np.stack([u for u, _ in tables])[ind].T
    mult = np.stack([v for _, v in tables])[ind]
    return seed - np.einsum("ijk,ik->ji", mult, matrix), np.min(seed, axis=0) <= EPS


def _clip(natural: Any, code: Any) -> Any:
    np = import_module("numpy")
    rounds = natural[:, None] // 2
    cap = np.arange(9, 21)
    return np.where(rounds > cap, 5 * cap + lp.CENSOR, 5 * rounds + code[:, None]).astype(np.uint8)


def _trace(
    d: Design,
    old: Any,
    new: Any,
    flips: Any,
    *,
    direct: bool = False,
    masks: tuple[Any, Any] | None = None,
) -> tuple[Any, Any, Any, Any]:
    """One common stake path. Freeze separately at each cap and early stop."""
    np = import_module("numpy")
    n, m = d.tasks, d.points
    size = len(old)
    if direct:
        start = (1, 1) if n == 100 else (5 / 9, 4 / 5)
        distance = np.array([np.full(size, 32 * log2(40 / x)) for x in start])
        edge = np.zeros(size, bool)
    else:
        distance, edge = _opening(n, m, old[:, :2], new[:, :2])
    delta = new.astype(np.int8) - old
    missing = None
    bounds = None
    if masks is not None:
        if not direct:
            raise ValueError("masked vector path requires the direct model")
        x, y = masks
        missing = x.sum(2, dtype=np.int32) + y.sum(2, dtype=np.int32)
        lo = (new & ~y).astype(np.int8) - (old | x)
        hi = (new | y).astype(np.int8) - (old & ~x)
        bounds = [
            ((z < 0).sum(2, dtype=np.int32), (z > 0).sum(2, dtype=np.int32)) for z in (lo, hi)
        ]
        delta[x | y] = 0
        old = old & ~x
    losses = (delta < 0).sum(2, dtype=np.int32)
    gains = (delta > 0).sum(2, dtype=np.int32)
    baseline = old.sum(2, dtype=np.int32).cumsum(1, dtype=np.int32)
    loss = losses[:, 0] + losses[:, 1]
    gain = gains[:, 0] + gains[:, 1]
    if direct:
        loss.fill(0)
        gain.fill(0)
    # First two crossings, including vetoes, are resolved by exact replay.
    edge |= np.min(distance, axis=0) <= EPS
    stop = np.full((size, 21), 10001, np.int32)
    ordinary = np.full((size, 21), INC, np.uint8)
    final = np.full((size, 21), INC, np.uint8)
    veto = np.zeros(size, bool)
    steps = increments(n, m)
    levels = np.asarray([32 * log2(float(v)) for v in lp.terminal(n, m)])
    active = np.ones(size, bool)

    def answer(p: Any, blocked: Any, veto: Any, error: Any) -> Any:
        return np.where(blocked, np.where(p, 1, 0), np.where(error, 3, np.where(p & ~veto, 2, 1)))

    for t in range(0 if direct else 2, 20):
        edge |= active & np.any(
            (distance < 321) & (abs(distance - np.rint(distance)) < EPS), axis=0
        )
        dp, db = np.ceil(distance).clip(0, 320).astype(np.int32)
        if t < 2:
            a = b = np.full(size, lp.opening(n, m))
        else:
            a, b, score = (
                lp.routed(n, m, t, loss, gain, dp, db)
                if direct
                else lp.actions(n, m, t, flips, loss, gain, dp, db)
            )
            stop[active, t] = score[active]
        before = distance[0].copy()
        down, g = losses[:, t], gains[:, t]
        for j, stake in enumerate((a, b)):
            if bounds is not None:
                down, g = bounds[j][0][:, t], bounds[j][1][:, t]
            inc = steps[j, stake]
            distance[j] -= inc[:, 0] * down + inc[:, 1] * (n - down - g) + inc[:, 2] * g
        u = t + 1
        if u >= 4:
            k = u // 2
            veto |= 5 * abs(u * baseline[:, k - 1] - k * baseline[:, t]) >= n * k * (u - k)
        error = np.zeros(size, bool)
        if missing is not None:
            veto |= missing[:, t] * v21.ERROR_DENOMINATOR > 2 * n
            error = missing[:, :u].sum(1) * v21.ERROR_DENOMINATOR > 2 * n * u
        passed, blocked = distance <= 0
        edge |= active & np.any(abs(distance) < EPS, axis=0)

        ordinary[:, u] = answer(passed, blocked, veto, error)
        if u >= 9:
            diff = levels[:, None] - before
            edge |= active & (abs(diff) < EPS).any(0)
            cut = (diff >= 0).sum(0) - 1
            worst = down if bounds is None else bounds[0][0][:, t]
            terminal_pass = np.where(cut >= 0, worst <= cut, passed)
            final[:, u] = np.where(
                (cut >= 0) & ~terminal_pass & ~blocked & ~error & (u < 20),
                lp.CENSOR,
                answer(terminal_pass, blocked, veto, error),
            )
            final[(terminal_pass | blocked) & (final[:, u] == INC), u] = 5
        hit = active & (passed | blocked | error)
        stop[hit, u] = -1
        active &= ~hit
        loss += losses[:, t]
        gain += gains[:, t]
    return stop, ordinary, final, edge


def pack(trace: tuple[Any, Any, Any, Any], natural: Any, rule: lp.Rule) -> Any:
    np = import_module("numpy")
    stop, ordinary, final, _ = trace
    index = np.arange(len(stop))
    answer = np.empty((len(stop), 12), np.uint8)
    ordinary_hit = np.where(stop < 0, np.arange(21), 20).min(axis=1)
    previous = -1
    ended = ordinary_hit
    for cap in range(9, 21):
        price = lp.price(rule, cap)
        if rule.stops == "shadow":
            ended = np.minimum(ordinary_hit, natural // 2)
        elif price != previous:
            ended = np.where(stop < price, np.arange(21), 20).min(axis=1)
            previous = price
        r = np.minimum(cap, ended)
        raw = ordinary[index, r]
        if rule.terminal:
            raw = np.where(r == cap, final[:, cap], raw)
        # A final PASS bet replaces the ordinary one. A simultaneous crossing
        # or veto is inconclusive. Neither can change the launch debit.
        clipped = (ended > cap) & (raw == INC) & (stop[:, cap] >= 0)
        answer[:, cap - 9] = 5 * r + np.where(clipped, lp.CENSOR, np.where(raw == 5, INC, raw))
    return answer


def _pairs(a: Any, b: Any) -> list[tuple[int | None, int | None]]:
    return list(zip(a.astype(int).tolist(), b.astype(int).tolist(), strict=True))


def _ablations(
    d: Design,
    old: Any,
    new: Any,
    apex_launches: Any,
    apex_code: Any,
    finalists: tuple[str, ...],
    offset: int,
) -> Any:
    np = import_module("numpy")
    rules = [lp.RULES[name] for name in finalists]
    x, y = old[:, :2], new[:, :2]
    flips = (x[:, 0] != x[:, 1]).sum(1, dtype=np.int32)
    disagreements = (x != y).sum((1, 2), dtype=np.int32)
    repeats = ((x[:, 0] != y[:, 0]) & (x[:, 1] != y[:, 1]) & (x[:, 0] == x[:, 1])).sum(1)
    switch = [lp.activate(d.tasks, r.width, flips, disagreements, repeats) for r in rules]
    ids = np.flatnonzero(np.any(switch, axis=0))
    base = _clip(apex_launches, apex_code)
    batch = np.tile(base, (1, len(rules)))
    if len(ids):
        trace = _trace(d, old[ids], new[ids], flips[ids])
        for j, rule in enumerate(rules):
            active = switch[j][ids]
            packed = pack(trace, apex_launches[ids], rule)
            batch[ids[active], 12 * j : 12 * (j + 1)] = packed[active]
        for flag, i in [(True, i) for i in ids[trace[-1]]] + [(False, ids[-1])]:
            rows = [_pairs(a, b) for a, b in zip(old[i], new[i], strict=True)]
            for j, rule in enumerate(rules):
                for c in range(12) if flag else (offset,):
                    exact = lp.run(d, rows, rule, c + 9)
                    if not flag and batch[i, j * 12 + c] != exact:
                        raise ArithmeticError(
                            f"policy replay mismatch {d} {i} cap {c + 9} {rule}: "
                            f"{batch[i, j * 12 + c]} vs {exact}"
                        )
                    batch[i, j * 12 + c] = exact
    return batch


def _direct(
    d: Design,
    old: Any,
    new: Any,
    natural: Any,
    keys: tuple[str, ...],
    offset: int,
    masks: tuple[Any, Any] | None = None,
) -> Any:
    np = import_module("numpy")
    trace = _trace(d, old, new, None, direct=True, masks=masks)
    batch = np.column_stack([pack(trace, natural, lp.RULES[key]) for key in keys])
    for flag, i in [(True, i) for i in np.flatnonzero(trace[-1])] + [(False, len(old) - 1)]:
        rows = [_pairs(a, b) for a, b in zip(old[i], new[i], strict=True)]
        if masks is not None:
            for t, row in enumerate(rows):
                for r, (a, b) in enumerate(row):
                    row[r] = (None if masks[0][i, t, r] else a, None if masks[1][i, t, r] else b)
        for j, key in enumerate(keys):
            for c in range(12) if flag else (offset,):
                exact = lp.run(d, rows, lp.RULES[key], c + 9)
                if not flag and batch[i, j * 12 + c] != exact:
                    raise ArithmeticError(
                        f"direct replay mismatch {d} {c} {key} {batch[i, j * 12 + c]} vs {exact}"
                    )
                batch[i, j * 12 + c] = exact
    x, y = old[:, :2], new[:, :2]
    flips = (x[:, 0] != x[:, 1]).sum(1)
    disagreements = (x != y).sum((1, 2))
    repeats = ((x[:, 0] != y[:, 0]) & (x[:, 1] != y[:, 1]) & (x[:, 0] == x[:, 1])).sum(1)
    observed = natural >= 5
    if masks is not None:
        observed &= ~(masks[0][:, :2] | masks[1][:, :2]).any((1, 2))
    for j, key in enumerate(keys):
        ok = lp.activate(d.tasks, lp.RULES[key].width, flips, disagreements, repeats)
        batch[:, 12 * j] |= (observed & ok & (batch[:, 12 * j] >= 10)).astype(np.uint8) * 128
    return batch


def complete(
    d: Design,
    old: Any,
    new: Any,
    apex_launches: Any,
    apex_code: Any,
    finalists: tuple[str, ...],
    offset: int,
) -> Any:
    np = import_module("numpy")
    direct = tuple(k for k in finalists if lp.RULES[k].history)
    legacy = tuple(k for k in finalists if k not in direct)
    arms = {}
    if direct:
        result = _direct(d, old, new, apex_launches, direct, offset)
        arms.update(zip(direct, np.split(result, len(direct), axis=1), strict=True))
    if legacy:
        result = _ablations(d, old, new, apex_launches, apex_code, legacy, offset)
        arms.update(zip(legacy, np.split(result, len(legacy), axis=1), strict=True))
    return np.column_stack([arms[k] for k in finalists])


def missing(
    d: Design, old: Any, new: Any, lost_old: Any, lost_new: Any, finalists: tuple[str, ...]
) -> Any:
    """Missing first or second round always selects the exact frozen path."""
    np = import_module("numpy")
    natural = np.zeros((len(old), 2), np.uint8)
    revisit = []
    name = selected(d)
    for i in range(len(old)):
        s = apex_stop.state(d.tasks, d.points, name)
        for t in range(20):
            pairs = [
                (None if x else int(a), None if y else int(b))
                for a, b, x, y in zip(
                    old[i, t].tolist(),
                    new[i, t].tolist(),
                    lost_old[i, t].tolist(),
                    lost_new[i, t].tolist(),
                    strict=True,
                )
            ]
            s.step_pairs(pairs)
            if t == 1 and not s.errored_arms:
                revisit.append(i)
            if s.held or s.verdict != Verdict.INCONCLUSIVE:
                natural[i] = (2 * s.round + 1, CODES[s.verdict])
                break
    batch = np.tile(_clip(natural[:, 0], natural[:, 1]), (1, len(finalists)))
    for i in revisit:
        rows = [
            [
                (None if x else int(a), None if y else int(b))
                for a, b, x, y in zip(
                    old[i, t].tolist(),
                    new[i, t].tolist(),
                    lost_old[i, t].tolist(),
                    lost_new[i, t].tolist(),
                    strict=True,
                )
            ]
            for t in range(20)
        ]
        for j, name in enumerate(finalists):
            if lp.RULES[name].history:
                continue
            batch[i, 12 * j : 12 * (j + 1)] = [
                lp.run(d, rows, lp.RULES[name], cap) for cap in range(9, 21)
            ]
    direct = tuple(k for k in finalists if lp.RULES[k].history)
    if direct:
        extra = _direct(d, old, new, natural[:, 0], direct, 0, (lost_old, lost_new))
        for j, key in enumerate(direct):
            start = 12 * finalists.index(key)
            batch[:, start : start + 12] = extra[:, 12 * j : 12 * (j + 1)]
    return np.column_stack((natural, batch))

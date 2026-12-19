"""Checks of the kernel oracle: round laws, the recursion, the price search and the receipt."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from fractions import Fraction as F
from hashlib import sha256
from itertools import pairwise, product
from math import comb, isclose, log2
from pathlib import Path
from typing import Any

import pytest

from arci import centered
from bench import apex_kernel as oracle
from bench.next_predict import UNIT, project
from bench.tuned.archive import read

RECEIPT = Path(oracle.__file__).with_suffix(".json")
Types = list[tuple[int, F, F]]
# 60 tasks with a mean loss of one point: PASS is correct at a three-point margin.
CELL: Types = [
    (40, F(1, 100), F(0)),
    (12, F(0), F(0)),
    (6, F(1, 10), F(1, 10)),
    (2, F(3, 10), F(1, 5)),
]
PLAIN = [(100, a, 0) for a in oracle.STAKES]


def stream(name: str) -> int:
    return int.from_bytes(sha256(f"apex-limits/1/kernel-test/{name}".encode()).digest(), "big")


def small(step: float = 1.0, rounding: int = 0) -> oracle.Kernel:
    atoms, _ = oracle.exact_atoms(CELL, 3, 1, oracle.STAKES)
    return oracle.build(atoms, PLAIN, step, oracle.TOP, rounding)


def test_count_law_matches_enumeration() -> None:
    pytest.importorskip("numpy")
    types: Types = [
        (2, F(1, 5), F(1, 10)),
        (1, F(1, 3), F(0)),
        (2, F(0), F(0)),
        (1, F(1, 4), F(1, 2)),
    ]
    tasks = [(lose, win) for count, lose, win in types for _ in range(count)]
    exact: defaultdict[tuple[int, int], F] = defaultdict(F)
    for labels in product((-1, 0, 1), repeat=len(tasks)):
        mass = F(1)
        for (lose, win), d in zip(tasks, labels, strict=True):
            mass *= lose if d < 0 else win if d > 0 else 1 - lose - win
        exact[labels.count(-1), labels.count(1)] += mass
    losses, gains, mass, dropped = oracle.count_law(types)
    found = dict(zip(zip(losses.tolist(), gains.tolist(), strict=True), mass.tolist(), strict=True))
    support = {k: v for k, v in exact.items() if v}
    assert dropped == 0 and set(found) == set(support)
    assert max(abs(found[k] - float(v)) for k, v in support.items()) < 1e-15


def test_count_law_drops_only_a_bounded_tail() -> None:
    pytest.importorskip("numpy")
    n, lose, win = 40, F(1, 50), F(1, 100)
    losses, gains, mass, dropped = oracle.count_law([(n, lose, win)])
    kept = 0.0
    for a, b, p in zip(losses.tolist(), gains.tolist(), mass.tolist(), strict=True):
        exact = comb(n, a) * comb(n - a, b) * lose**a * win**b * (1 - lose - win) ** (n - a - b)
        kept += float(exact)
        assert isclose(p, float(exact) / (1 - dropped), rel_tol=1e-11)
    assert 0 < dropped <= oracle.TAIL and isclose(kept + dropped, 1, abs_tol=1e-14)
    assert len(mass) < (n + 1) * (n + 2) // 2 and isclose(float(mass.sum()), 1, abs_tol=1e-15)


@pytest.mark.parametrize(("sign", "points"), [(1, 2), (-1, 2), (1, 3), (-1, 3)])
def test_factors_are_the_production_factors(sign: int, points: int) -> None:
    """Zero shifts, then projected shifts, against the exact product of arci.centered."""
    np = pytest.importorskip("numpy")
    rng = np.random.Generator(np.random.PCG64(stream(f"factors/{sign}/{points}")))
    n = 16
    for stake in (1, 17, 40, 63):
        logs = oracle.factors(points, sign, [stake])[0]
        diffs = [int(d) for d in rng.integers(-1, 2, size=n)]
        num, den = centered.factor([0] * n, 1, points, stake, sign, diffs)
        assert isclose(32 * log2(num / den), sum(logs[d + 1] for d in diffs), abs_tol=1e-9)
    for stake in (5, 40, 62):
        scores = [round((win - lose) * UNIT) for count, lose, win in CELL for _ in range(count)]
        values, scale = project(scores, points, sign, stake, 1)
        zeros = [0] * len(scores)
        whole, unit = centered.factor(values, scale, points, stake, sign, zeros)
        mean = 32 * log2(whole / unit)
        at = 0
        for count, lose, win in CELL:
            for d, p in ((-1, lose), (1, win)):
                moved = [*zeros[:at], d, *zeros[at + 1 :]]
                top, bottom = centered.factor(values, scale, points, stake, sign, moved)
                mean += count * float(p) * 32 * log2(F(top, bottom) / F(whole, unit))
            at += count
        shifts = oracle.offsets(CELL, points, sign, stake)
        x, p, error = oracle.shifted_atoms(CELL, points, sign, stake, shifts)
        assert error < 1e-9 and isclose(float(p @ x), mean, abs_tol=1e-8)


def test_offsets_are_centered_capped_and_keep_the_floor() -> None:
    types: Types = [*CELL, (2, F(0), F(1))]
    n = sum(count for count, _, _ in types)
    means = [win - lose for _, lose, win in types]
    center = sum(count * mu for (count, _, _), mu in zip(types, means, strict=True)) / n
    for sign in (1, -1):
        plain = oracle.offsets(types, 3, sign, 2)
        assert max(abs(u - float(mu - center)) for u, mu in zip(plain, means, strict=True)) < 1e-6
        assert oracle.offsets(types, 3, sign, 63) == [0.0] * len(types)
        for stake in (30, 50, 62):
            shifts = oracle.offsets(types, 3, sign, stake)
            total = sum(c * u for (c, _, _), u in zip(types, shifts, strict=True))
            assert abs(total) < 1e-12
            cap = (1 - sign * 0.03) * (63 / stake - 1)
            assert max(sign * u for u in shifts) <= cap + 1e-12
            bet = sign * stake / (64 * (1 - sign * 0.03))
            assert min(1 + bet * (-sign + 0.03 - u) for u in shifts) >= 1 / 64 - 1e-12
        assert max(sign * u for u in oracle.offsets(types, 3, sign, 62)) > 0.015


def test_mixture_is_a_convex_combination_with_one() -> None:
    np = pytest.importorskip("numpy")
    atoms, _ = oracle.exact_atoms(CELL, 3, 1, oracle.STAKES)
    extra, names = oracle.mixed(atoms, PLAIN)
    assert names == [(pi, a, 0) for pi in oracle.MIX for a in oracle.MIX_STAKES]
    for (y, p), (percent, stake, _) in zip(extra, names, strict=True):
        x, mass = atoms[stake - 1]
        factor = 1 - percent / 100 + percent / 100 * 2.0 ** (x / 32)
        assert p is mass and np.allclose(2.0 ** (y / 32), factor, rtol=1e-12, atol=0)
        assert y.min() >= 32 * log2(1 - percent / 100)


def test_last_round_stake_is_the_smallest_sufficient_one() -> None:
    """One task that gains with probability 1/4 and ties otherwise, one round left."""
    pytest.importorskip("numpy")
    types: Types = [(1, F(0), F(1, 4))]
    atoms, dropped = oracle.exact_atoms(types, 2, 1, oracle.STAKES)
    assert dropped == 0 and all(len(x) == 2 for x, _ in atoms)
    k = oracle.build(atoms, PLAIN, 0.125, 64.0)
    logs = oracle.factors(2, 1, oracle.STAKES)
    rule = oracle.solve(k, 20.0, 0.0, horizon=1)
    seen = set()
    for j in range(1, k.cross.shape[1] - 1):
        d = j * k.step
        sure = [a for a, row in zip(oracle.STAKES, logs, strict=True) if row[1] >= d]
        lucky = [a for a, row in zip(oracle.STAKES, logs, strict=True) if row[2] >= d]
        chance = 1.0 if sure else 0.25 if lucky else 0.0
        assert bool(rule.stop[0][j]) is (chance == 0)
        assert isclose(float(k.cross[:, j].max()), chance, abs_tol=1e-15)
        if chance:
            assert oracle.STAKES[int(rule.act[0][j])] == min(sure or lucky)
            seen.add(chance)
        out = oracle.follow(k, oracle.solve(k, d, 0.0, horizon=1), d)
        assert isclose(out.power, chance, abs_tol=1e-15) and out.rounds == (chance > 0)
    assert seen == {1.0, 0.25}


def exact_value(
    actions: Sequence[Sequence[tuple[int, float]]],
    size: int,
    horizon: int,
    price: float,
    rest: Sequence[float],
) -> dict[tuple[int, int], float]:
    """Plain recursion on integer distances, written without the kernel tables."""
    value = {(horizon, j): rest[j] for j in range(size + 1)}
    for t in range(horizon - 1, -1, -1):
        for j in range(1, size + 1):
            best = max(
                sum(p * (1.0 if x >= j else value[t + 1, min(j - x, size)]) for x, p in law)
                for law in actions
            )
            value[t, j] = max(rest[j], best - price)
        value[t, 0] = rest[0]
    return value


@pytest.mark.parametrize("coin", [False, True])
def test_grid_recursion_matches_plain_enumeration(coin: bool) -> None:
    np = pytest.importorskip("numpy")
    actions = [
        [(3, 0.5), (-2, 0.5)],
        [(7, 0.3), (-4, 0.7)],
        [(12, 0.15), (1, 0.25), (-6, 0.6)],
        [(30, 0.05), (-25, 0.95)],
    ]
    atoms = [
        (np.array([float(x) for x, _ in law]), np.array([p for _, p in law])) for law in actions
    ]
    k = oracle.build(atoms, [(100, a, 0) for a in range(1, 5)], 1.0, 32.0)
    paid = oracle.credit(k)
    reward = paid if coin else None
    rest = paid.tolist() if coin else [0.0] * 33
    for horizon, price in ((1, 0.0), (4, 0.0), (5, 0.03), (7, 0.01), (6, 0.2)):
        table = exact_value(actions, 32, horizon, price, rest)
        for begin in (1, 5, 9, 20, 31):
            rule = oracle.solve(k, float(begin), price, horizon=horizon, reward=reward)
            out = oracle.follow(k, rule, float(begin), reward)
            assert isclose(rule.value, table[0, begin], abs_tol=1e-11)
            assert isclose(out.credit - price * out.rounds, rule.value, abs_tol=1e-11)
            assert 0 <= out.power <= out.credit <= 1 + 1e-12 and 0 <= out.rounds <= horizon
        forced = oracle.solve(k, 9.0, 0.0, horizon=horizon, reward=reward, futility=False)
        assert not forced.stop.any()


def test_interpolated_recursion_matches_a_direct_evaluation() -> None:
    """The same recursion with numpy.interp on every atom, without the kernel tables."""
    np = pytest.importorskip("numpy")
    stakes = (5, 20, 40, 63)
    atoms, _ = oracle.exact_atoms(CELL, 3, 1, stakes)
    step, top, horizon = 1.0, 64.0, 5
    k = oracle.build(atoms, [(100, a, 0) for a in stakes], step, top)
    grid = step * np.arange(k.cross.shape[1])
    for price, coin in ((0.0, False), (0.02, False), (0.02, True)):
        reward = oracle.credit(k) if coin else None
        rest = oracle.credit(k) if coin else np.zeros(len(grid))
        value = rest.copy()
        for _ in range(horizon):
            best = np.full(len(grid), -1.0)
            for x, p in atoms:
                after = grid[:, None] - x[None, :]
                reached = np.floor(x[None, :] / step) >= np.arange(len(grid))[:, None]
                best = np.maximum(best, np.where(reached, 1.0, np.interp(after, grid, value)) @ p)
            value = np.maximum(rest, best - price)
        for begin in (3.0, 17.4, 40.75, 63.5):
            rule = oracle.solve(k, begin, price, horizon=horizon, reward=reward)
            assert isclose(rule.value, float(np.interp(begin, grid, value)), abs_tol=1e-10)
        assert float(value[20]) > float(rest[20]) + 0.01


def test_forward_pass_is_the_adjoint_of_the_backward_pass() -> None:
    pytest.importorskip("numpy")
    atoms, _ = oracle.exact_atoms(CELL, 3, 1, oracle.STAKES)
    extra, names = oracle.mixed(atoms, PLAIN)
    k = oracle.join(small(), oracle.build(extra, names, 1.0))
    assert k.labels == (*PLAIN, *names) and k.cross.shape == (len(PLAIN) + len(names), 513)
    for reward in (None, oracle.credit(k)):
        for begin in (oracle.start(100, 1), oracle.start(200, 1), 37.25):
            for price in (0.0, 0.004, 0.03):
                rule = oracle.solve(k, begin, price, reward=reward)
                out = oracle.follow(k, rule, begin, reward)
                assert isclose(out.credit - price * out.rounds, rule.value, abs_tol=1e-10)
                assert (reward is None) == (out.credit == out.power)


def test_power_is_monotone_and_concave_in_the_budget() -> None:
    pytest.importorskip("numpy")
    k = small()
    begin = oracle.start(100, 1)
    free = oracle.follow(k, oracle.solve(k, begin, 0.0), begin)
    budgets = (2.0, 3.5, 5.0, 7.0, 9.5, 12.0)
    found = [oracle.budgeted(k, begin, budget=b) for b in budgets]
    assert free.rounds > budgets[-1]
    for b, f in zip(budgets, found, strict=True):
        assert f.rule.rounds <= b and f.price > 0
        assert isclose(f.level, f.rule.power + f.price * (b - f.rule.rounds), abs_tol=1e-12)
        assert f.rule.power <= f.level <= free.power
        again = oracle.follow(k, oracle.solve(k, begin, f.price * (1 + 1e-7)), begin)
        assert abs(again.power - f.rule.power) < 1e-4 and again.rounds <= b
        # No price gives a smaller dual value: the level is the minimum of a convex function.
        for scale in (0.5, 0.9, 1.1, 2.0):
            other = oracle.solve(k, begin, scale * f.price).value + scale * f.price * b
            assert other >= f.level - 1e-10
    levels = [f.level for f in found]
    prices = [f.price for f in found]
    slopes = [
        (levels[i + 1] - levels[i]) / (budgets[i + 1] - budgets[i]) for i in range(len(budgets) - 1)
    ]
    assert all(x < y for x, y in pairwise(levels))
    assert all(x > y for x, y in pairwise(prices))
    assert all(x > y > 0 for x, y in pairwise(slopes))
    # The price is the slope of the level in the budget.
    assert all(prices[i] >= slopes[i] >= prices[i + 1] for i in range(len(slopes)))
    whole = oracle.budgeted(k, begin, budget=oracle.HORIZON)
    assert whole.price == 0 and whole.level == free.power and whole.evaluations == 1
    hinted = oracle.budgeted(k, begin, guess=found[4].price)
    assert isclose(hinted.level, found[4].level, abs_tol=1e-9)
    assert isclose(hinted.price, found[4].price, rel_tol=1e-6)


def test_stopping_for_futility_and_the_coin_can_only_help() -> None:
    pytest.importorskip("numpy")
    k = small()
    begin = oracle.start(100, 1)
    plain = oracle.budgeted(k, begin)
    fixed = oracle.forced(k, begin)
    first, second = fixed["horizons"]
    assert 9 <= first == second - 1 < oracle.HORIZON
    assert fixed["rounds_9"]["rounds"] <= 9 and fixed["rounds_10"]["rounds"] <= 10
    assert fixed["rounds_9"]["power"] < fixed["rounds_10"]["power"] < fixed["level"] < plain.level
    # A hard case needs no more than ten rounds to spend the mean budget.
    hard = oracle.forced(k, begin + 200)
    assert hard["horizons"] == [9, 10] and hard["rounds_9"]["rounds"] <= 9 < 9.5
    assert hard["rounds_9"]["power"] < hard["level"] < hard["rounds_10"]["power"]
    assert hard["level"] < oracle.budgeted(k, begin + 200).level
    coin = oracle.budgeted(k, begin, reward=oracle.credit(k), guess=plain.price)
    assert coin.level > plain.level and coin.rule.power < coin.rule.credit <= coin.level
    richer = oracle.budgeted(k, begin - 20)
    assert richer.level > plain.level
    timed = oracle.budgeted(k, begin, looks=oracle.LOOKS, guess=plain.price)
    assert fixed["level"] < timed.level < plain.level and timed.rule.rounds <= oracle.BUDGET
    stops = [t for t, row in enumerate(timed.tables.stop) if row.any()]
    assert stops and set(stops) <= set(oracle.LOOKS)
    assert plain.tables.stop[0][-1] and not plain.tables.stop[0][round(begin)]
    trace: list[tuple[float, float]] = []
    again = oracle.follow(k, plain.tables, begin, trace=trace)
    assert again == plain.rule and trace[0][0] == 1 and len(trace) <= oracle.HORIZON
    assert isclose(sum(x for x, _ in trace), again.rounds, abs_tol=1e-12)
    assert isclose(sum(y for _, y in trace), again.power, abs_tol=1e-12)
    assert all(x >= y + z for (x, z), (y, _) in pairwise(trace))


def test_convolution_reproduces_the_exact_round_law() -> None:
    np = pytest.importorskip("numpy")
    none = [0.0] * len(CELL)
    exact, _ = oracle.exact_atoms(CELL, 3, 1, oracle.STAKES)
    events = float(sum(count * (lose + win) for count, lose, win in CELL))
    lattice = []
    for stake, (x, p) in zip(oracle.STAKES, exact, strict=True):
        y, q, error = oracle.shifted_atoms(CELL, 3, 1, stake, none)
        lattice.append(oracle.convolved(CELL, 3, 1, stake, none))
        mean = float(p @ x)
        var, spread = float(p @ (x - mean) ** 2), float(q @ (y - mean) ** 2)
        step = float(np.diff(y).min())
        # The exact law has lost a tail of 1e-12 that lies hundreds of units out.
        assert error < 1e-9 and abs(float(q @ y) - mean) < 1e-7
        assert -1e-4 <= spread - var <= events * step**2 / 4 + 1e-4
        assert isclose(float(q @ 2.0 ** (y / 32)), float(p @ 2.0 ** (x / 32)), rel_tol=2e-5)
    begin = oracle.start(100, 1)
    a = oracle.budgeted(small(), begin)
    b = oracle.budgeted(oracle.build(lattice, PLAIN, 1.0), begin, guess=a.price)
    assert abs(a.level - b.level) < 2e-4


def test_rounded_grids_bracket_the_interpolated_level() -> None:
    pytest.importorskip("numpy")
    atoms, _ = oracle.exact_atoms(CELL, 3, 1, oracle.STAKES)
    begin = oracle.start(100, 1)
    found = oracle.budgeted(oracle.build(atoms, PLAIN, 0.5), begin)
    widths = []
    for step in (0.5, 0.25, 0.125):
        low, high = oracle.bracket(atoms, PLAIN, begin, found.price, step)
        assert low < found.level < high
        widths.append(high - low)
    assert widths[0] > 1.6 * widths[1] > 2.56 * widths[2] > 0
    for price in (0.5 * found.price, 2 * found.price):
        low, high = oracle.bracket(atoms, PLAIN, begin, price, 0.25)
        assert low < found.level < high


def test_rule_on_the_rounded_grid_is_what_simulation_finds() -> None:
    """Follow the rule with real distances, rounding up to the grid after every round."""
    np = pytest.importorskip("numpy")
    rng = np.random.Generator(np.random.PCG64(stream("simulation")))
    step, reps = 0.5, 400_000
    k = small(step, -1)
    size = k.cross.shape[1] - 1
    begin = float(np.ceil(oracle.start(100, 1) / step) * step)
    rule = oracle.solve(k, begin, 0.01)
    expected = oracle.follow(k, rule, begin)
    losses, gains, mass, _ = oracle.count_law(CELL)
    logs = oracle.factors(3, 1, oracle.STAKES)
    ties = sum(count for count, _, _ in CELL) - losses - gains
    at = np.full(reps, round(begin / step))
    alive = np.ones(reps, dtype=bool)
    crossed = np.zeros(reps, dtype=bool)
    rounds = np.zeros(reps)
    for act, stop in zip(rule.act, rule.stop, strict=True):
        alive &= ~stop[at]
        draw = rng.choice(len(mass), size=reps, p=mass)
        stake = act[at]
        x = (
            losses[draw] * logs[stake, 0]
            + ties[draw] * logs[stake, 1]
            + gains[draw] * logs[stake, 2]
        )
        after = at * step - x
        rounds += alive
        crossed |= alive & (after <= 0)
        alive &= (after > 0) & (after <= size * step)
        at = np.where(alive, np.ceil(after / step).astype(np.int64), at)
    for seen, want in ((crossed, expected.power), (rounds, expected.rounds)):
        assert abs(float(seen.mean()) - want) < 4.5 * float(seen.std()) / reps**0.5
    assert 0.05 < expected.power < 0.95 and 3 < expected.rounds < 19


def test_limits_cover_the_estimate_at_the_stated_level() -> None:
    stats = pytest.importorskip("scipy.stats")
    level = F(1, 1440)
    low, high = oracle.limits(11272, 60000, level)
    assert low < 11272 / 60000 < high and high - low < 0.011
    assert float(stats.binom.sf(11271, 60000, low)) <= float(level)
    assert float(stats.binom.cdf(11272, 60000, high)) <= float(level)
    assert oracle.limits(0, 50, level)[0] == 0 and oracle.limits(50, 50, level)[1] == 1
    with pytest.raises(ValueError, match="counts"):
        oracle.limits(3, 2, level)


def same(a: Any, b: Any, tolerance: float = 2e-6) -> bool:
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k], tolerance) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y, tolerance) for x, y in zip(a, b, strict=True))
    if isinstance(a, float) and isinstance(b, float):
        return abs(a - b) <= tolerance
    return a == b


def test_receipt_is_consistent_and_one_cell_reproduces() -> None:
    pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    doc = read(RECEIPT)
    rows = doc["rows"]
    assert doc["version"] == oracle.VERSION and doc["eligible_for_ci"] is False
    assert len(rows) == 72 and len({(r["source"], r["n"], r["m"], r["shape"]) for r in rows}) == 72
    assert doc["summary"] == oracle.groups(rows) and doc["sensitivity"] == oracle.sensitivity(rows)
    assert doc["summary"]["all"]["variants"]["initial_one"]["cells"] == 30
    slack = 1e-6
    for r in rows:
        a = r["a"]["level"]
        assert 0 < r["dropped"] <= oracle.TAIL
        assert r["direction"] == ("BLOCK" if r["shape"] == "near_above" else "PASS")
        for name in ("a", "b", "c", "all", "coin", "looks", "equal_cost"):
            part = r[name]
            budget = part.get("budget", oracle.BUDGET)
            assert part["rounds"] <= budget + slack and part["price"] > 0
            assert part["level"] >= part.get("credit", part["power"]) - slack
            assert part["opening"][0] in (100, *oracle.MIX) and 1 <= part["opening"][1] <= 63
        assert r["c"]["level"] >= a - slack and r["coin"]["level"] > a
        assert r["all"]["level"] >= max(a, r["b"]["level"], r["c"]["level"]) - slack
        assert r["forced"]["level"] <= r["looks"]["level"] + slack <= a + 2 * slack
        assert r["free"]["power"] >= a - slack
        playing, reached = r["a"]["playing"], r["a"]["reached"]
        assert len(playing) == len(reached) == len(r["slack"]["playing"]) == oracle.HORIZON
        assert playing[0] == 1 and all(x >= y for x, y in pairwise(playing))
        assert abs(sum(playing) - r["a"]["rounds"]) < 2e-5
        assert abs(sum(reached) - r["a"]["power"]) < 2e-5
        assert abs(1 + 2 * sum(r["slack"]["playing"]) - r["slack"]["launches"]) < 5e-5
        assert r["forced"]["rounds_9"]["power"] <= r["forced"]["rounds_10"]["power"]
        assert (r["equal_cost"]["level"] <= a + slack) == (r["equal_cost"]["budget"] <= 9.5)
        assert ("initial_one" in r) == (r["n"] == 200)
        assert r["n"] == 100 or r["initial_one"]["level"] > a
        assert r["k10"]["low"] <= r["k10"]["correct"] <= r["k10"]["high"]
        if "bracket" in r:
            assert r["bracket"]["low"] <= a <= r["bracket"]["high"]
            assert r["bracket"]["high"] - r["bracket"]["low"] < 0.002
        assert all(abs(v - a) < 5e-4 for v in r["checks"].values())
    assert sum("bracket" in r for r in rows) == 12 == doc["sensitivity"]["bracket"]["inside"]
    key = ("an-tool-from201", 100, 3, "near_above")
    stored = next(r for r in rows if (r["source"], r["n"], r["m"], r["shape"]) == key)
    assert same(oracle.report(only=[key])["rows"][0], stored)

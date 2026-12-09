"""Development tests for core.py. Every input here is made by hand or by a seeded
generator; none of it comes from the registered data.

    .venv/bin/python -m pytest plan/exec/v2/study/gate-1/tests -q
"""

from __future__ import annotations

import itertools
import random
import sys
from fractions import Fraction
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import core
import gate0
from core import BLOCK, CAP, GRID, HORIZON, OPEN, PASS, SHIPPED, UNIT, WIDE, Tally

SIDES = ("block", "pass")
RULES = tuple(core.CANDIDATES)
FIELDS = ("claims_more", "claims_less", "lo_sum", "hi_sum")


def wealth(
    stakes: tuple[int, ...], side: str, j: int, minus: int, zero: int, plus: int
) -> Fraction:
    """The definition, written with fractions: mean over stakes of the product of factors."""
    m = Fraction(j, GRID)
    total = Fraction(0)
    for a in stakes:
        q = Fraction(a, 64)
        if side == "block":
            factors = [1 - q * (d + m) / (1 + m) for d in (-1, 0, 1)]
        else:
            factors = [1 + q * (d + m) / (1 - m) for d in (-1, 0, 1)]
        assert all(f > 0 for f in factors)
        total += factors[0] ** minus * factors[1] ** zero * factors[2] ** plus
    return total / len(stakes)


def random_stakes(rng: random.Random) -> tuple[int, ...]:
    """One to four different stakes a in 1..32, ascending."""
    return tuple(sorted(rng.sample(range(1, CAP + 1), rng.randrange(1, 5))))


def scan(stakes: tuple[int, ...], minus: int, zero: int, plus: int) -> tuple[int, int]:
    """The endpoints by trying every margin on the grid."""
    grid = range(-GRID + 1, GRID)
    block = [j for j in grid if core.crossed(stakes, "block", j, minus, zero, plus)]
    passed = [j for j in grid if core.crossed(stakes, "pass", j, minus, zero, plus)]
    return max(block, default=-GRID), min(passed, default=GRID)


def runs(seed: int, n: int, rounds: int, drop: float) -> tuple[list[int], list[int], int]:
    """Seeded Bernoulli pass bitmasks for both sides, and a mask that hides a few tasks."""
    rng = random.Random(seed)
    rates = [rng.choice([0, 0, 1, 1, 0.1, 0.3, 0.5, 0.7, 0.9]) for _ in range(n)]
    sides = [
        [sum((rng.random() < rate) << i for i, rate in enumerate(rates)) for _ in range(rounds)]
        for _ in range(2)
    ]
    old = sides[0]
    new = [run & ~sum((rng.random() < drop) << i for i in range(n)) for run in sides[1]]
    return old, new, (1 << n) - 1


def all_stake_sets(n: int, planned: int) -> dict[str, tuple[int, ...]]:
    """The gate-0 stake sets and every candidate rule's set."""
    sets = {"shipped": SHIPPED, "wide": WIDE}
    sets.update({rule: core.stake_set(rule, n, planned) for rule in RULES})
    return sets


# --- (1) exact wealth -----------------------------------------------------------------


def test_constants_are_the_gate0_stakes() -> None:
    assert (UNIT, CAP, HORIZON) == (64, 32, 37)
    assert tuple(sorted(UNIT >> e for e in gate0.SHIPPED)) == SHIPPED
    assert tuple(sorted(UNIT >> e for e in gate0.WIDE)) == WIDE


def test_crossed_matches_the_definition() -> None:
    rng = random.Random(1)
    seen = set()
    for _ in range(400):
        stakes = random_stakes(rng)
        j = rng.randrange(-GRID + 1, GRID)
        counts = (rng.randrange(0, 40), rng.randrange(0, 200), rng.randrange(0, 40))
        for side in SIDES:
            expected = wealth(stakes, side, j, *counts) >= core.BAR
            assert core.crossed(stakes, side, j, *counts) == expected, (stakes, side, j, counts)
            seen.add((side, expected))
    assert len(seen) == 4  # both answers on both sides


def test_crossed_matches_the_definition_near_the_bar() -> None:
    """Margins right at each endpoint, where the wealth is closest to the bar."""
    rng = random.Random(2)
    for _ in range(60):
        stakes = random_stakes(rng)
        counts = (rng.randrange(0, 40), rng.randrange(0, 200), rng.randrange(0, 40))
        lo, hi = core.endpoints(stakes, *counts)
        for side, edge in (("block", lo), ("pass", hi)):
            for j in (edge - 1, edge, edge + 1):
                if -GRID < j < GRID:
                    expected = wealth(stakes, side, j, *counts) >= core.BAR
                    assert core.crossed(stakes, side, j, *counts) == expected


def test_crossed_equals_gate0_for_its_stakes() -> None:
    rng = random.Random(3)
    for _ in range(300):
        j = rng.randrange(-GRID + 1, GRID)
        counts = (rng.randrange(0, 60), rng.randrange(0, 300), rng.randrange(0, 60))
        for side in SIDES:
            for ours, theirs in ((SHIPPED, gate0.SHIPPED), (WIDE, gate0.WIDE)):
                assert core.crossed(ours, side, j, *counts) == gate0.crossed(
                    theirs, side, j, *counts
                )


def test_no_evidence_never_crosses() -> None:
    rng = random.Random(4)
    for _ in range(50):
        stakes = random_stakes(rng)
        for side in SIDES:
            assert not any(core.crossed(stakes, side, j, 0, 0, 0) for j in range(-GRID + 1, GRID))
        assert core.endpoints(stakes, 0, 0, 0) == (-GRID, GRID)


def test_log_wealth_is_close_to_the_exact_wealth() -> None:
    import math

    rng = random.Random(5)
    for _ in range(200):
        stakes = random_stakes(rng)
        j = rng.randrange(-GRID + 1, GRID)
        counts = (rng.randrange(0, 20), rng.randrange(0, 60), rng.randrange(0, 20))
        for side in SIDES:
            exact = wealth(stakes, side, j, *counts)
            estimate = core.log_wealth(stakes, side, j, *counts)
            assert math.exp(estimate) == pytest.approx(float(exact), rel=1e-9)


# --- (2) endpoints --------------------------------------------------------------------


def test_endpoints_equal_gate0_for_its_stakes() -> None:
    rng = random.Random(6)
    cases = [(0, 0, 0), (0, 50, 0), (50, 0, 0), (0, 0, 50), (2500, 0, 0), (0, 0, 2500)]
    cases += [(1, 0, 0), (0, 0, 1), (0, 2500, 0), (30, 2440, 30), (125, 2300, 75)]
    cases += [
        (rng.randrange(0, 80), rng.randrange(0, 600), rng.randrange(0, 80)) for _ in range(500)
    ]
    cases += [
        (rng.randrange(0, 400), rng.randrange(0, 2500), rng.randrange(0, 400)) for _ in range(150)
    ]
    for counts in cases:
        assert core.endpoints(SHIPPED, *counts) == gate0.endpoints(gate0.SHIPPED, *counts), counts
        assert core.endpoints(WIDE, *counts) == gate0.endpoints(gate0.WIDE, *counts), counts


def test_endpoints_equal_a_full_scan() -> None:
    rng = random.Random(7)
    cases: list[tuple[tuple[int, ...], tuple[int, int, int]]] = []
    for counts in ((0, 0, 0), (0, 50, 0), (50, 0, 0), (0, 0, 50), (300, 0, 0), (0, 0, 300)):
        cases += [(stakes, counts) for stakes in ((1,), (CAP,), (1, CAP), SHIPPED, WIDE)]
    for _ in range(120):
        counts = (rng.randrange(0, 60), rng.randrange(0, 300), rng.randrange(0, 60))
        cases.append((random_stakes(rng), counts))
    for rule in RULES:
        for n, planned in ((50, 1), (50, 5), (200, 3), (500, 5), (500, 10)):
            counts = (rng.randrange(0, 60), rng.randrange(0, 300), rng.randrange(0, 60))
            cases.append((core.stake_set(rule, n, planned), counts))
    for stakes, counts in cases:
        lo, hi = core.endpoints(stakes, *counts)
        assert (lo, hi) == scan(stakes, *counts), (stakes, counts)
        assert -GRID <= lo < hi <= GRID


def test_endpoints_mirror_when_wins_and_losses_swap() -> None:
    rng = random.Random(8)
    for _ in range(100):
        stakes = random_stakes(rng)
        minus, zero, plus = rng.randrange(0, 60), rng.randrange(0, 300), rng.randrange(0, 60)
        lo, hi = core.endpoints(stakes, minus, zero, plus)
        assert core.endpoints(stakes, plus, zero, minus) == (-hi, -lo)


# --- (3) monotonicity -----------------------------------------------------------------


def test_crossed_is_monotone_in_the_margin() -> None:
    """Block: crossed up to some margin and never after. Pass: the other way round."""
    rng = random.Random(9)
    grid = range(-GRID + 1, GRID)
    for _ in range(80):
        stakes = random_stakes(rng)
        counts = (rng.randrange(0, 40), rng.randrange(0, 150), rng.randrange(0, 40))
        block = [core.crossed(stakes, "block", j, *counts) for j in grid]
        passed = [core.crossed(stakes, "pass", j, *counts) for j in grid]
        assert all(a >= b for a, b in itertools.pairwise(block)), (stakes, counts)
        assert all(a <= b for a, b in itertools.pairwise(passed)), (stakes, counts)


def test_wealth_is_monotone_in_the_margin() -> None:
    rng = random.Random(10)
    grid = range(-GRID + 1, GRID, 3)
    for _ in range(25):
        stakes = random_stakes(rng)
        counts = (rng.randrange(0, 30), rng.randrange(0, 100), rng.randrange(0, 30))
        block = [wealth(stakes, "block", j, *counts) for j in grid]
        passed = [wealth(stakes, "pass", j, *counts) for j in grid]
        assert all(a >= b for a, b in itertools.pairwise(block))
        assert all(a <= b for a, b in itertools.pairwise(passed))


# --- (4) the stake rule ---------------------------------------------------------------


def test_stake_unit_is_the_largest_allowed() -> None:
    rng = random.Random(11)
    cases = [
        (n, planned, num, den)
        for n in (1, 2, 50, 200, 500, 100_000)
        for planned in range(1, 11)
        for num, den in ((1, 2), (1, 1), (2, 1))
    ]
    cases += [
        (rng.randrange(1, 5000), rng.randrange(1, 40), rng.randrange(1, 9), rng.randrange(1, 9))
        for _ in range(3000)
    ]
    cases += [(n, 1, 1, 1) for n in range(1, 160_000, 7)]  # reaches every a from 32 to 1
    seen = set()
    for n, planned, num, den in cases:
        a = core.stake_unit(n, planned, num, den)
        limit = HORIZON * UNIT * UNIT * den
        assert 1 <= a <= CAP
        assert a == 1 or a * a * n * planned * num <= limit, (n, planned, num, den)
        assert a == CAP or (a + 1) ** 2 * n * planned * num > limit, (n, planned, num, den)
        seen.add(a)
    assert seen == set(range(1, CAP + 1))


def test_stake_unit_matches_the_real_number_rule() -> None:
    for n in (50, 200, 500):
        for planned in range(1, 11):
            for num, den in ((1, 2), (1, 1), (2, 1)):
                c = Fraction(num, den)
                fits = [
                    a for a in range(1, CAP + 1) if Fraction(a, 64) ** 2 * n * planned * c <= 37
                ]
                assert core.stake_unit(n, planned, num, den) == max(fits, default=1)


def test_stake_set_is_sorted_and_within_range() -> None:
    assert RULES == ("scaled_1", "scaled_2", "scaled_3")
    for rule in RULES:
        for n in (1, 10, 50, 200, 500, 5000, 1_000_000):
            for planned in range(1, 11):
                stakes = core.stake_set(rule, n, planned)
                assert isinstance(stakes, tuple) and stakes
                assert list(stakes) == sorted(set(stakes))
                assert all(isinstance(a, int) and 1 <= a <= CAP for a in stakes)
                assert len(stakes) <= len(core.CANDIDATES[rule])
                assert set(stakes) == {
                    core.stake_unit(n, planned, num, den) for num, den in core.CANDIDATES[rule]
                }
                assert set(core.stake_set("scaled_1", n, planned)) <= set(stakes)


def test_stake_set_spot_values() -> None:
    assert core.stake_set("scaled_1", 500, 5) == (7,)
    assert core.stake_set("scaled_2", 500, 5) == (7, 11)
    assert core.stake_set("scaled_3", 500, 5) == (5, 7, 11)
    assert core.stake_set("scaled_1", 50, 1) == (32,)
    assert core.stake_set("scaled_3", 50, 1) == (32,)  # all three stakes hit the cap
    assert core.stake_set("scaled_3", 10**9, 10) == (1,)  # and all three hit the floor
    with pytest.raises(KeyError):
        core.stake_set("no_such_rule", 500, 5)


def test_stakes_shrink_as_the_horizon_grows() -> None:
    for num, den in ((1, 2), (1, 1), (2, 1)):
        for n in (50, 200, 500):
            units = [core.stake_unit(n, planned, num, den) for planned in range(1, 11)]
            assert all(a >= b for a, b in itertools.pairwise(units))
        for planned in (1, 5, 10):
            units = [core.stake_unit(n, planned, num, den) for n in (50, 200, 500)]
            assert all(a >= b for a, b in itertools.pairwise(units))


# --- (5) evaluate against gate-0 ------------------------------------------------------


@pytest.mark.parametrize("n", [50, 500])
@pytest.mark.parametrize("rounds", [1, 2, 3, 5])
def test_evaluate_reproduces_gate0(n: int, rounds: int) -> None:
    sets = {"shipped": SHIPPED, "wide": WIDE}
    outcomes = set()
    for trial, drop in enumerate((0.0, 0.0, 0.02, 0.04, 0.06, 0.1, 0.2, 0.5)):
        old, new, mask = runs(1000 * n + 10 * rounds + trial, n, rounds, drop)
        if trial == 1:
            old, new = new, old
        if trial == 2:
            mask &= ~0b1011  # the mask can hide tasks; n stays the divisor, as in gate-0
        verdict, interval = core.evaluate(old, new, mask, n, sets)
        theirs, their_interval, _ = gate0.evaluate(old, new, mask, n)
        assert set(verdict) == {"shipped", "wide", "tost", "tost_bonf", "run_t"}
        assert verdict["shipped"] == theirs["arci_2_5"]
        assert verdict["wide"] == theirs["arci_2_5_wide"]
        for gate in ("tost", "tost_bonf", "run_t"):
            assert verdict[gate] == theirs[gate], (gate, trial)
        assert interval == their_interval
        assert set(interval) == {"shipped", "wide"}
        outcomes.add(verdict["shipped"])
    if n == 500:
        assert outcomes >= {BLOCK, PASS} if rounds > 1 else BLOCK in outcomes


def test_evaluate_without_classical_gates() -> None:
    """classical=False gives the same sequential answers and needs no t constants."""
    n, rounds = 500, 5
    sets = all_stake_sets(n, rounds)
    for trial, drop in enumerate((0.0, 0.05, 0.3)):
        old, new, mask = runs(77 + trial, n, rounds, drop)
        full, full_interval = core.evaluate(old, new, mask, n, sets)
        bare, bare_interval = core.evaluate(old, new, mask, n, sets, classical=False)
        assert set(bare) == set(sets) and bare_interval == full_interval
        assert all(full[name] == code for name, code in bare.items())
    old, new, mask = runs(5, 73, 4, 0.1)  # gate-0 has no t constants for 73 tasks, 4 rounds
    verdict, interval = core.evaluate(old, new, mask, 73, all_stake_sets(73, 4), classical=False)
    assert set(verdict) == set(interval) == set(all_stake_sets(73, 4))
    with pytest.raises(KeyError):
        core.evaluate(old, new, mask, 73, {"shipped": SHIPPED})


def test_evaluate_is_the_running_intersection_of_the_looks() -> None:
    """The interval is the intersection over rounds; the verdict is the first to decide."""
    n, rounds = 200, 6
    sets = all_stake_sets(n, rounds)
    for trial, drop in enumerate((0.0, 0.03, 0.08, 0.25)):
        old, new, mask = runs(300 + trial, n, rounds, drop)
        verdict, interval = core.evaluate(old, new, mask, n, sets, classical=False)
        for name, stakes in sets.items():
            minus = plus = 0
            lo, hi, expected = -GRID, GRID, OPEN
            for r in range(rounds):
                minus += (old[r] & ~new[r]).bit_count()
                plus += (new[r] & ~old[r]).bit_count()
                look = scan(stakes, minus, n * (r + 1) - minus - plus, plus)
                if expected == OPEN:
                    expected = (
                        BLOCK
                        if look[0] >= core.TAU_J
                        else PASS
                        if look[1] <= core.DELTA_J
                        else OPEN
                    )
                lo, hi = max(lo, look[0]), min(hi, look[1])
            assert interval[name] == (lo, hi)
            assert verdict[name] == expected
            assert lo < hi


def test_evaluate_with_no_rounds_is_open() -> None:
    verdict, interval = core.evaluate([], [], 1, 50, {"shipped": SHIPPED}, classical=False)
    assert verdict == {"shipped": OPEN} and interval == {"shipped": (-GRID, GRID)}


# --- (6) Tally ------------------------------------------------------------------------


def random_entry(
    rng: random.Random, names: tuple[str, ...]
) -> tuple[dict[str, int], dict[str, tuple[int, int]], int]:
    """A made-up verdict dict, interval dict and true margin."""
    verdict = {name: rng.choice((BLOCK, PASS, OPEN)) for name in (*names, "tost")}
    interval = {}
    for name in names:
        lo = rng.randrange(-GRID, GRID)
        interval[name] = (lo, rng.randrange(lo + 1, GRID + 1))
    return verdict, interval, rng.choice((0, 4, 10, 20))


def test_tally_add_counts_by_hand() -> None:
    tally = Tally()
    assert tally.row() == {"splits": 0, "gates": {}, "interval": {}}
    tally.add({"g": BLOCK, "h": OPEN}, {"g": (10, 30)}, 10)  # lo == truth: claims more
    tally.add({"g": BLOCK, "h": PASS}, {"g": (-5, 10)}, 10)  # hi == truth: claims less
    tally.add({"g": PASS, "h": PASS}, {"g": (9, 11)}, 10)  # truth strictly inside: no claim
    tally.add({"g": OPEN}, {"g": (11, 12)}, 10)  # lo above truth: claims more
    tally.add({"g": OPEN}, {"g": (-GRID, 9)}, 10)  # hi below truth: claims less
    assert tally.splits == 5
    counts = [0, 0, 0]
    counts[BLOCK], counts[PASS], counts[OPEN] = 2, 1, 2
    assert tally.gates["g"] == counts
    counts[BLOCK], counts[PASS], counts[OPEN] = 0, 2, 1
    assert tally.gates["h"] == counts
    assert tally.interval == {
        "g": {
            "claims_more": 2,
            "claims_less": 2,
            "lo_sum": 10 - 5 + 9 + 11 - GRID,
            "hi_sum": 30 + 10 + 11 + 12 + 9,
        }
    }
    assert all(type(v) is int for v in tally.interval["g"].values())
    assert tuple(tally.interval["g"]) == FIELDS


def test_tally_row_carries_the_key_and_the_counts() -> None:
    tally = Tally()
    tally.add({"g": PASS}, {"g": (-3, 7)}, 0)
    row = tally.row(pattern="low", n=50, planned=5)
    assert list(row) == ["pattern", "n", "planned", "splits", "gates", "interval"]
    assert (row["pattern"], row["n"], row["planned"], row["splits"]) == ("low", 50, 5, 1)
    assert row["gates"] == tally.gates and row["interval"] == tally.interval
    assert sum(tally.gates["g"]) == tally.splits


def test_tally_merge_equals_one_tally_fed_both() -> None:
    rng = random.Random(12)
    for trial in range(30):
        first_names = ("shipped", "wide")
        second_names = ("shipped", "wide") if trial % 3 else ("wide", "scaled_1")
        first = [random_entry(rng, first_names) for _ in range(rng.randrange(0, 12))]
        second = [random_entry(rng, second_names) for _ in range(rng.randrange(0, 12))]
        left, right, both = Tally(), Tally(), Tally()
        for entry in first:
            left.add(*entry)
            both.add(*entry)
        for entry in second:
            right.add(*entry)
            both.add(*entry)
        before = (right.splits, {k: list(v) for k, v in right.gates.items()})
        before_interval = {k: dict(v) for k, v in right.interval.items()}
        left.merge(right)
        assert left.row(cell=trial) == both.row(cell=trial)
        assert left.splits == len(first) + len(second)
        assert (right.splits, right.gates) == before  # the merged-in tally is unchanged
        assert right.interval == before_interval
        left.add({"wide": BLOCK}, {"wide": (0, 1)}, 0)  # and shares no lists with the result
        assert (right.splits, right.gates) == before and right.interval == before_interval


def test_tally_merge_into_empty_and_of_empty() -> None:
    rng = random.Random(13)
    full, empty = Tally(), Tally()
    for _ in range(9):
        full.add(*random_entry(rng, ("a", "b")))
    expected = full.row()
    empty.merge(full)
    assert empty.row() == expected
    full.merge(Tally())
    assert full.row() == expected


# --- (7) identical and ruined candidates ----------------------------------------------


@pytest.mark.parametrize("n", [50, 500])
@pytest.mark.parametrize("rounds", [1, 2, 3, 5])
def test_identical_and_ruined_candidates(n: int, rounds: int) -> None:
    sets = all_stake_sets(n, rounds)
    old, _, mask = runs(40 + n + rounds, n, rounds, 0.0)
    same, interval = core.evaluate(old, old, mask, n, sets)
    assert all(code != BLOCK for code in same.values()), same
    for name in sets:
        lo, hi = interval[name]
        assert lo < 0 < hi and lo == -hi
    ruined, interval = core.evaluate(old, [0] * rounds, mask, n, sets)
    assert all(ruined[name] == BLOCK for name in sets), ruined
    assert ruined["tost"] == ruined["tost_bonf"] == BLOCK
    assert ruined["run_t"] == (BLOCK if rounds > 1 else OPEN)  # one run has no spread
    for name in sets:
        assert interval[name][0] >= core.TAU_J
    better, _ = core.evaluate([0] * rounds, old, mask, n, sets)
    assert all(better[name] == PASS for name in sets), better


def test_identical_sides_pass_with_enough_rounds() -> None:
    """With the planned rounds all run, no change at all is a PASS for every stake set."""
    for n, rounds in ((500, 5), (500, 3), (200, 10)):
        sets = all_stake_sets(n, rounds)
        old, _, mask = runs(60 + n + rounds, n, rounds, 0.0)
        same, _ = core.evaluate(old, old, mask, n, sets, classical=False)
        assert all(code == PASS for code in same.values()), (n, rounds, same)


# --- (8) positivity on the whole grid (PROOF-addendum.md) ------------------------------


def test_every_factor_is_positive_on_the_whole_grid() -> None:
    """Every stake a/64, every margin j/200 and both sides: the whole-number numerators
    and the common denominator in core.crossed are above 0, and the smallest factors are
    the ones the addendum lists."""
    smallest: dict[tuple[str, int], tuple[Fraction, int, int]] = {}
    checked = 0
    for side in SIDES:
        for a in range(1, CAP + 1):
            for j in range(-GRID + 1, GRID):
                scale = UNIT * (GRID + j if side == "block" else GRID - j)
                if side == "block":
                    tops = (scale + a * (GRID - j), scale - a * j, scale - a * (GRID + j))
                else:
                    tops = (scale - a * (GRID - j), scale + a * j, scale + a * (GRID + j))
                assert scale > 0 and all(top > 0 for top in tops), (side, a, j)
                q, m = Fraction(a, UNIT), Fraction(j, GRID)
                for d, top in zip((-1, 0, 1), tops, strict=True):
                    factor = Fraction(top, scale)
                    sign, room = (-1, 1 + m) if side == "block" else (1, 1 - m)
                    assert factor == 1 + sign * q * (d + m) / room  # the definition
                    smallest[side, d] = min(smallest.get((side, d), (factor, a, j)), (factor, a, j))
                    checked += 1
    assert checked == 2 * CAP * (2 * GRID - 1) * 3 == 76_608
    # (smallest factor, a, j); for the factor 1 - q the margin does not matter
    assert smallest["block", -1] == (Fraction(25537, 25536), 1, GRID - 1)
    assert smallest["block", 0] == (Fraction(599, 798), CAP, GRID - 1)
    assert smallest["block", 1] == (Fraction(1, 2), CAP, -GRID + 1)
    assert smallest["pass", 1] == (Fraction(25537, 25536), 1, -GRID + 1)
    assert smallest["pass", 0] == (Fraction(599, 798), CAP, -GRID + 1)
    assert smallest["pass", -1] == (Fraction(1, 2), CAP, -GRID + 1)
    assert Fraction(599, 798) > Fraction(3, 4)


def test_crossed_rejects_margins_outside_the_grid() -> None:
    for side in SIDES:
        for j in (-GRID - 1, -GRID, GRID, GRID + 1, 10 * GRID):
            for stakes in ((1,), SHIPPED, (CAP,)):
                with pytest.raises(ValueError, match="margin outside the grid"):
                    core.crossed(stakes, side, j, 3, 10, 3)
        for j in (-GRID + 1, GRID - 1):  # the two outermost margins are allowed
            assert core.crossed((CAP,), side, j, 0, 0, 0) is False

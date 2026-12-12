"""Record 0030: the interval kernel, the rule model, the round state and the text output."""

from __future__ import annotations

import json
import time
from fractions import Fraction
from itertools import pairwise, product
from pathlib import Path
from random import Random
from typing import Any

import pytest
from pydantic import ValidationError

import arci.change_interval as ci
from arci.change_interval import (
    GRID,
    NO_LOWER,
    NO_UPPER,
    THRESHOLD,
    IntervalDecision,
    IntervalLook,
    IntervalRule,
    IntervalState,
    InvalidIntervalRule,
    Side,
    all_ties_pass_round,
    build_rule,
    check_plan,
    check_previous,
    crossed,
    earliest_block_round,
    earliest_pass_round,
    errored_headroom,
    limits,
    points,
    render_interval,
    render_replay,
    smallest_rounds,
    stake_unit,
)
from arci.change_rule import scope_line
from arci.importers import OutcomeError
from arci.schema import EXIT_CODES, Verdict
from arci.suite_stats import SuitePlanError

F = Fraction
SIDES: tuple[Side, Side] = ("block", "pass")


def wealth(side: Side, j: int, a: int, losses: int, ties: int, gains: int) -> Fraction:
    """The wealth from the table of the record, in exact fractions."""
    q, m = F(a, 64), F(j, GRID)
    result = F(1)
    for d, count in ((-1, losses), (0, ties), (1, gains)):
        factor = 1 - q * (d + m) / (1 + m) if side == "block" else 1 + q * (d + m) / (1 - m)
        result *= factor**count
    return result


def scan(a: int, losses: int, ties: int, gains: int, errored: int = 0) -> tuple[int, int]:
    block = [j for j in range(-199, 200) if crossed("block", j, a, losses, ties, gains + errored)]
    passing = [j for j in range(-199, 200) if crossed("pass", j, a, losses + errored, ties, gains)]
    return max(block, default=NO_LOWER), min(passing, default=NO_UPPER)


def rule_for(tasks: int, rounds: int, **options: Any) -> IntervalRule:
    return build_rule("suite", [f"t{i:04d}" for i in range(tasks)], rounds, **options)


def constants() -> None:
    assert (GRID, THRESHOLD, NO_LOWER, NO_UPPER) == (200, 40, -200, 200)


def test_constants() -> None:
    constants()


# --- item 2 ----------------------------------------------------------------------


def test_every_numerator_and_denominator_is_positive_and_exact() -> None:
    for side, a, j in product(SIDES, range(1, 33), range(-199, 200)):
        s, *numerators = ci._numerators(side, j, a)  # pyright: ignore[reportPrivateUsage]
        assert s > 0 and min(numerators) > 0
        for d, numerator in zip((-1, 0, 1), numerators, strict=True):
            counts = [int(d == -1), int(d == 0), int(d == 1)]
            assert F(numerator, s) == wealth(side, j, a, *counts)


# --- item 3 ----------------------------------------------------------------------


def cases() -> list[tuple[Side, int, int, int, int, int]]:
    rng = Random(30)
    result: list[tuple[Side, int, int, int, int, int]] = []
    for side in SIDES:
        for j in (-199, -1, 0, 1, 4, 10, 199):
            for a in (1, 7, 32):
                for c in ((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1), (40, 0, 0), (0, 0, 40)):
                    result.append((side, j, a, *c))
                result.append((side, j, a, 0, 300, 0))
    for _ in range(1500):
        size = rng.choice((5, 30, 200, 900))
        result.append(
            (
                rng.choice(SIDES),
                rng.randint(-199, 199),
                rng.randint(1, 32),
                rng.randint(0, size),
                rng.randint(0, size),
                rng.randint(0, size),
            )
        )
    # Near the boundary: counts whose limits sit on the grid next to the tested margin.
    for _ in range(150):
        a = rng.randint(1, 32)
        counts = (rng.randint(0, 400), rng.randint(0, 400), rng.randint(0, 400))
        lo, hi = limits(a, *counts)
        for j in (lo, lo + 1):
            if -GRID < j < GRID:
                result.append(("block", j, a, *counts))
        for j in (hi - 1, hi):
            if -GRID < j < GRID:
                result.append(("pass", j, a, *counts))
    return result


def test_crossed_equals_exact_fractions_at_any_precision(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    all_cases = cases()
    exact = [wealth(*case) >= THRESHOLD for case in all_cases]
    assert any(exact) and not all(exact)
    assert [crossed(*case) for case in all_cases] == exact
    for bits in (1, 2, 7, 24, 0, -5):
        monkeypatch.setattr(ci, "_BOUND_BITS", bits)
        assert [crossed(*case) for case in all_cases] == exact


def test_power_bounds_enclose_the_power() -> None:
    rng = Random(31)
    for _ in range(400):
        base, exponent, bits = rng.randint(1, 100_000), rng.randint(0, 600), rng.randint(1, 80)
        lo, lo_shift, hi, hi_shift = ci._power_bounds(  # pyright: ignore[reportPrivateUsage]
            base, exponent, bits
        )
        assert 0 < lo << lo_shift <= base**exponent <= hi << hi_shift
        assert lo.bit_length() <= bits and hi.bit_length() <= bits + 1
        if base**exponent < 2**bits:
            assert lo << lo_shift == hi << hi_shift


def test_full_integer_comparison_decides_when_bounds_cannot(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # One-bit bounds of 3**50 are a factor of far more than 40 apart, so neither test
    # separates and only the full integers can answer.
    monkeypatch.setattr(ci, "_BOUND_BITS", 1)
    calls: list[int] = []
    original = ci._at_least  # pyright: ignore[reportPrivateUsage]

    def spy(x: int, x_shift: int, y: int, y_shift: int) -> bool:
        calls.append(1)
        return original(x, x_shift, y, y_shift)

    monkeypatch.setattr(ci, "_at_least", spy)
    case = ("block", 0, 32, 50, 50, 50)
    assert crossed(*case) == (wealth(*case) >= THRESHOLD)
    assert len(calls) == 2


def test_exact_comparison_of_scaled_integers() -> None:
    rng = Random(32)
    at_least = ci._at_least  # pyright: ignore[reportPrivateUsage]
    for _ in range(2000):
        x, y = rng.randint(1, 2**40), rng.randint(1, 2**40)
        xs, ys = rng.randint(0, 50), rng.randint(0, 50)
        assert at_least(x, xs, y, ys) == (x << xs >= y << ys)
    assert at_least(1, 5, 32, 0) and at_least(32, 0, 1, 5) and not at_least(31, 0, 1, 5)


@pytest.mark.parametrize(
    "arguments",
    [
        ("block", 200, 1, 0, 0, 0),
        ("block", -200, 1, 0, 0, 0),
        ("pass", 0, 0, 0, 0, 0),
        ("pass", 0, 33, 0, 0, 0),
        ("pass", 0, 1, -1, 0, 0),
        ("pass", 0, 1, 0, -1, 0),
        ("pass", 0, 1, 0, 0, -1),
        ("other", 0, 1, 0, 0, 0),
        ("pass", 0.0, 1, 0, 0, 0),
        ("pass", 0, True, 0, 0, 0),
    ],
)
def test_crossed_refuses_arguments_outside_the_rule(arguments: tuple[Any, ...]) -> None:
    with pytest.raises(ValueError):
        crossed(*arguments)
    with pytest.raises(ValueError):
        limits(0, 1, 1, 1)
    with pytest.raises(ValueError):
        limits(1, 1, 1, 1, -1)


# --- item 4 ----------------------------------------------------------------------


def test_limits_equal_a_scan_of_all_margins() -> None:
    rng = Random(33)
    samples = [(a, 0, 0, 0, 0) for a in (1, 16, 32)]
    samples += [(32, 300, 0, 0, 0), (32, 0, 0, 300, 0), (32, 0, 0, 0, 300), (1, 0, 5000, 0, 0)]
    for _ in range(60):
        size = rng.choice((10, 100, 1000))
        samples.append(
            (
                rng.randint(1, 32),
                rng.randint(0, size),
                rng.randint(0, 3 * size),
                rng.randint(0, size),
                rng.choice((0, 0, rng.randint(0, size // 5))),
            )
        )
    seen: set[tuple[bool, bool]] = set()
    for a, losses, ties, gains, errored in samples:
        found = limits(a, losses, ties, gains, errored)
        assert found == scan(a, losses, ties, gains, errored)
        seen.add((found[0] == NO_LOWER, found[1] == NO_UPPER))
    assert seen == set(product((False, True), repeat=2))
    assert limits(32, 0, 0, 0) == (NO_LOWER, NO_UPPER)
    assert limits(32, 300, 0, 0)[1] == NO_UPPER
    assert limits(32, 0, 0, 300)[0] == NO_LOWER


def test_limits_reach_both_ends_of_the_grid() -> None:
    assert limits(32, 5000, 0, 0) == (199, NO_UPPER)
    assert limits(32, 0, 0, 5000) == (NO_LOWER, -199)
    assert limits(1, 100_000, 0, 0) == (199, NO_UPPER)
    assert limits(1, 0, 0, 100_000) == (NO_LOWER, -199)
    assert scan(32, 5000, 0, 0) == (199, NO_UPPER) and scan(32, 0, 0, 5000) == (NO_LOWER, -199)


def test_a_wealth_exactly_at_the_threshold_has_crossed(monkeypatch: pytest.MonkeyPatch) -> None:
    # No counts give a wealth of exactly 40, so the threshold is moved to 4 for this test.
    # PASS side, margin 120/200, stake 16/64: one gain multiplies the wealth by exactly 2.
    monkeypatch.setattr(ci, "THRESHOLD", 4)
    assert wealth("pass", 120, 16, 0, 0, 2) == 4 and wealth("pass", 120, 16, 0, 0, 1) == 2
    assert wealth("pass", 119, 16, 0, 0, 2) < 4
    for bits in (128, 1, 2):
        monkeypatch.setattr(ci, "_BOUND_BITS", bits)
        assert crossed("pass", 120, 16, 0, 0, 2) is True
        assert crossed("pass", 120, 16, 0, 0, 1) is False
        assert crossed("pass", 119, 16, 0, 0, 2) is False


def test_each_wealth_is_monotone_in_the_margin() -> None:
    rng = Random(34)
    for _ in range(25):
        a = rng.randint(1, 32)
        counts = (rng.randint(0, 60), rng.randint(0, 60), rng.randint(0, 60))
        block = [wealth("block", j, a, *counts) for j in range(-199, 200)]
        passing = [wealth("pass", j, a, *counts) for j in range(-199, 200)]
        assert all(x >= y for x, y in pairwise(block))
        assert all(x <= y for x, y in pairwise(passing))
        crossings = [crossed("block", j, a, *counts) for j in range(-199, 200)]
        assert crossings == sorted(crossings, reverse=True)
        crossings = [crossed("pass", j, a, *counts) for j in range(-199, 200)]
        assert crossings == sorted(crossings)


# --- item 5 ----------------------------------------------------------------------


def test_stake_table() -> None:
    assert stake_unit(500, 5) == 7
    assert stake_unit(50, 5) == 24
    assert stake_unit(500, 1) == 17
    assert stake_unit(1, 1) == 32 and stake_unit(148, 1) == 32 and stake_unit(149, 1) == 31
    assert stake_unit(100, 1000) == 1 and stake_unit(37889, 1) == 1 and stake_unit(37888, 1) == 2
    for tasks, rounds in ((1, 1), (3, 7), (50, 5), (115, 4), (500, 5), (999, 100)):
        a = stake_unit(tasks, rounds)
        fits = [b for b in range(1, 33) if b * b * tasks * rounds <= 37 * 4096]
        assert a == max(fits, default=1)
    for bad in ((0, 1), (1, 0), (-1, 5), (1.0, 5)):
        with pytest.raises(ValueError):
            stake_unit(*bad)  # pyright: ignore[reportArgumentType]


def test_plan_check_table_at_the_default_margins() -> None:
    assert all_ties_pass_round(20, 7, 10) is None
    assert smallest_rounds(20, 10) == 8
    with pytest.raises(SuitePlanError, match="smallest --max-rounds that can is 8"):
        check_plan(20, 7, 10)
    assert all_ties_pass_round(20, 8, 10) == 8
    check_plan(20, 8, 10)
    assert all_ties_pass_round(50, 2, 10) is None and errored_headroom(50, 2, 10) is None
    with pytest.raises(SuitePlanError, match="smallest --max-rounds that can is 3"):
        check_plan(50, 2, 10)
    assert (all_ties_pass_round(50, 5, 10), errored_headroom(50, 5, 10)) == (4, 2)
    assert (all_ties_pass_round(500, 5, 10), errored_headroom(500, 5, 10)) == (2, 87)
    assert [smallest_rounds(n, 10) for n in (12, 20, 50, 115, 142, 143, 150)] == [
        12,
        8,
        3,
        2,
        2,
        1,
        1,
    ]


def test_all_ties_needs_the_stated_number_of_pairs() -> None:
    # 143 pairs at 5 points, then 404, 892, 3,898 and 15,663 at 3, 2, 1 and half a point.
    assert [smallest_rounds(1, j) for j in (10, 6, 4, 2, 1)] == [143, 404, 892, 3898, 15663]
    for tasks in (1, 2, 3, 7, 11, 13, 50):
        k = smallest_rounds(tasks, 10)
        assert k == -(-143 // tasks)
    for pairs in range(1, 400):
        a = stake_unit(1, pairs)
        assert crossed("pass", 10, a, 0, pairs, 0) == (pairs >= 143)
        assert (all_ties_pass_round(1, pairs, 10) is not None) == (pairs >= 143)
    assert smallest_rounds(100_000, 1) == 1 and smallest_rounds(99_999, 1) == 1
    assert smallest_rounds(1, 0) is None and smallest_rounds(1, -3) is None
    with pytest.raises(SuitePlanError, match="no --max-rounds within 100000 pairs can"):
        check_plan(5, 3, 0)


def test_plan_check_is_not_monotone_below_the_default_margin() -> None:
    # 3 tasks, pass below 2 points: 298 rounds pass at stake 13/64, 299 rounds have stake
    # 12/64 and fail. More rounds help again only once the pairs make up for the stake.
    assert (stake_unit(3, 298), stake_unit(3, 299)) == (13, 12)
    check_plan(3, 298, 4)
    assert smallest_rounds(3, 4) == 298
    with pytest.raises(SuitePlanError) as caught:
        check_plan(3, 299, 4)
    direct = [k for k in range(1, 400) if crossed("pass", 4, stake_unit(3, k), 0, 3 * k, 0)]
    assert direct[0] == 298 and 299 not in direct
    larger = min(k for k in direct if k > 299)
    assert smallest_rounds(3, 4, 300) == larger and smallest_rounds(3, 4, larger) == larger
    assert str(caught.value) == (
        "--max-rounds 299 cannot establish PASS below 2.0 points when every pair ties on "
        "3 tasks; the smallest --max-rounds that can is 298; more rounds lower the stake "
        f"(12/64 here), and the next larger value that can is {larger}"
    )
    refused = [k for k in range(299, 400) if k not in direct]
    assert len(refused) == 24 and (refused[0], refused[-1]) == (299, 351)
    for k in refused:
        with pytest.raises(SuitePlanError, match="smallest --max-rounds that can is 298; more"):
            check_plan(3, k, 4)
    # Below the smallest K the plain message stays.
    with pytest.raises(SuitePlanError, match=r"smallest --max-rounds that can is 298$"):
        check_plan(3, 297, 4)
    # No such gap at the default margin.
    for tasks in (1, 3, 20, 50):
        first = smallest_rounds(tasks, 10)
        assert first is not None
        for k in range(first, first + 200):
            check_plan(tasks, k, 10)
    for bad in (0, -1, True, 1.0):
        with pytest.raises(ValueError):
            smallest_rounds(3, 4, bad)  # pyright: ignore[reportArgumentType]


def test_plan_helpers_equal_a_direct_search() -> None:
    for tasks, rounds, j in ((20, 12, 10), (50, 5, 10), (7, 40, 6), (115, 4, 10), (30, 9, 4)):
        a = stake_unit(tasks, rounds)
        ties = [r for r in range(1, rounds + 1) if crossed("pass", j, a, 0, tasks * r, 0)]
        assert all_ties_pass_round(tasks, rounds, j) == (ties[0] if ties else None)
        pairs = tasks * rounds
        errored = [e for e in range(pairs + 1) if crossed("pass", j, a, e, pairs - e, 0)]
        assert errored == list(range(len(errored)))
        assert errored_headroom(tasks, rounds, j) == (errored[-1] if errored else None)
        gains = [r for r in range(1, rounds + 1) if crossed("pass", j, a, 0, 0, tasks * r)]
        assert earliest_pass_round(tasks, rounds, j) == (gains[0] if gains else None)
        losses = [r for r in range(1, rounds + 1) if crossed("block", 4, a, tasks * r, 0, 0)]
        assert earliest_block_round(tasks, rounds, 4) == (losses[0] if losses else None)
        direct = [
            k
            for k in range(1, 100_000 // tasks + 1)
            if crossed("pass", j, stake_unit(tasks, k), 0, tasks * k, 0)
        ]
        assert smallest_rounds(tasks, j) == direct[0]
    assert earliest_block_round(1, 3, 4) is None and earliest_block_round(1, 12, 4) == 10
    assert earliest_pass_round(1, 3, 10) is None


# --- rule model ------------------------------------------------------------------


def test_rule_fields_and_defaults() -> None:
    rule = rule_for(50, 5)
    assert rule.model_dump(mode="json") == {
        "schema_version": "arci-change/3",
        "suite_id": "suite",
        "tasks": [f"t{i:04d}" for i in range(50)],
        "alpha": "1/20",
        "block_above": "1/50",
        "pass_below": "1/20",
        "grid": 200,
        "stake_64ths": 24,
        "max_rounds": 5,
        "max_errored_pairs": 3,
        "score": None,
        "pass_at_least": None,
        "cluster": "none",
        "fixed_before_runs": True,
    }
    assert "margin" not in IntervalRule.model_fields and "stakes" not in IntervalRule.model_fields
    assert (rule.block_above_j, rule.pass_below_j) == (4, 10)
    assert rule_for(500, 5).max_errored_pairs == 25 and rule_for(7, 3).max_errored_pairs == 1
    assert rule.floors() == {
        "earliest_block_round": 1,
        "earliest_pass_round": 1,
        "never_differs_pass_round": 4,
        "errored_headroom": 2,
    }
    rule.check_plan()
    with pytest.raises(SuitePlanError, match="is 8"):
        rule_for(20, 7).check_plan()


def test_margins_as_fractions_or_decimals() -> None:
    rule = rule_for(50, 5, block_above="0", pass_below="0.005")
    assert (rule.block_above, rule.pass_below) == ("0", "1/200")
    rule = rule_for(50, 5, block_above="0.02", pass_below="199/200")
    assert (rule.block_above_j, rule.pass_below_j) == (4, 199)
    assert rule_for(50, 5, block_above="4/200", pass_below=".05") == rule_for(50, 5)
    for tau, delta in (
        ("1/20", "1/20"),
        ("1/10", "1/20"),
        ("1/300", "1/20"),
        ("1/50", "0.0501"),
        ("-1/200", "1/20"),
        ("1/50", "1"),
        ("1/50", "201/200"),
        ("x", "1/20"),
    ):
        with pytest.raises(ValueError):
            rule_for(50, 5, block_above=tau, pass_below=delta)


def test_build_refuses_bad_budgets() -> None:
    for tasks, rounds in ((50, 0), (50, 100_001), (50, 2001), (0, 5)):
        with pytest.raises(ValueError):
            rule_for(tasks, rounds)
    assert rule_for(50, 2000).stake_64ths == 1
    with pytest.raises(ValueError, match="unique"):
        build_rule("suite", ["a", "a"], 5)
    assert build_rule("suite", ["b", "a"], 5).tasks == ("a", "b")
    with pytest.raises(ValueError, match="tasks must be a sequence of task ids"):
        build_rule("s", "abc", 5)
    # A refusal of the model names the field.
    with pytest.raises(ValueError, match=r"^suite_id: "):
        build_rule("bad id", ["a"], 5)
    with pytest.raises(ValueError, match=r"^tasks: .*unique"):
        build_rule("suite", ["a", "a"], 5)
    with pytest.raises(ValueError, match=r"^pass_at_least: .*lowest terms"):
        build_rule("suite", ["a"], 5, pass_at_least="2/4")


def test_from_mapping_round_trip_and_digest() -> None:
    rule = rule_for(50, 5, pass_below="3/100")
    raw = json.loads(json.dumps(rule.rule_fields()))
    assert IntervalRule.from_mapping(raw) == rule
    assert ci.from_mapping(raw).digest() == rule.digest() == ci.digest(rule)
    assert len(rule.digest()) == 64
    assert "score" not in raw and "pass_at_least" not in raw
    assert raw == {k: v for k, v in rule.model_dump(mode="json").items() if v is not None}
    # An explicit null is refused, as for rule 2.
    for name in ("score", "pass_at_least"):
        with pytest.raises(InvalidIntervalRule, match=f"^{name} must not be null$"):
            IntervalRule.from_mapping({**raw, name: None})
    assert rule_for(50, 5).digest() != rule.digest()
    assert rule_for(50, 6).digest() != rule_for(50, 5).digest()
    scored = build_rule("suite", ["a"], 5, score="acc", pass_at_least="1/2")
    assert scored.rule_fields()["pass_at_least"] == "1/2"
    assert IntervalRule.from_mapping(scored.model_dump(mode="json")) == scored
    reordered = dict(reversed(list(raw.items())))
    reordered["tasks"] = list(reversed(raw["tasks"]))
    assert IntervalRule.from_mapping(reordered).digest() == rule.digest()


@pytest.mark.parametrize(
    "change,message",
    [
        ({"stake_64ths": 23}, "stake_64ths must be 24"),
        ({"stake_64ths": "24"}, "stake_64ths"),
        ({"max_rounds": 4}, "stake_64ths must be 27"),
        ({"extra": 1}, "unknown rule fields: extra"),
        ({"margin": "1/10"}, "unknown rule fields: margin"),
        ({"stakes": ["1/4", "1/2"]}, "unknown rule fields: stakes"),
        ({"floor": None}, "unknown rule fields: floor"),
        ({"schema_version": "arci-change/2"}, "expected arci-change/3"),
        ({"alpha": "1/40"}, "alpha"),
        ({"grid": 100}, "grid"),
        ({"grid": 200.0}, "grid"),
        ({"cluster": "round"}, "cluster"),
        ({"fixed_before_runs": False}, "fixed_before_runs"),
        ({"fixed_before_runs": 1}, "fixed_before_runs"),
        ({"block_above": "1/20"}, "block_above must be below pass_below"),
        ({"block_above": "2/100"}, "lowest terms"),
        ({"block_above": "0/1"}, "block_above"),
        ({"block_above": 0}, "block_above must be a rational string"),
        ({"pass_below": "1/3"}, "whole multiple of 1/200"),
        ({"pass_below": "1/1"}, "lowest terms"),
        ({"pass_below": "201/200"}, r"pass_below must be in \[0, 1\)"),
        ({"pass_below": "0.05"}, "pass_below"),
        ({"max_errored_pairs": 251}, "max_errored_pairs must be 3 for 50 tasks and 5 rounds"),
        ({"max_errored_pairs": 250}, "max_errored_pairs must be 3"),
        ({"max_errored_pairs": 4}, "max_errored_pairs must be 3"),
        ({"max_errored_pairs": 2}, "max_errored_pairs must be 3"),
        ({"max_errored_pairs": 0}, "max_errored_pairs must be 3"),
        ({"max_errored_pairs": -1}, "max_errored_pairs"),
        ({"max_errored_pairs": 3.0}, "max_errored_pairs"),
        ({"max_errored_pairs": None}, "max_errored_pairs must not be null"),
        ({"max_rounds": 7, "stake_64ths": 20}, "max_errored_pairs must be 4 for 50 tasks and 7"),
        ({"score": None}, "score must not be null"),
        ({"pass_at_least": None}, "pass_at_least must not be null"),
        ({"block_above": None}, "block_above must not be null"),
        ({"pass_below": "1/" + "9" * 5000}, "pass_below must be 0 or a rational n/d"),
        ({"block_above": "9" * 5000 + "/7"}, "block_above must be 0 or a rational n/d"),
        ({"pass_below": "1/20000000"}, "pass_below must be 0 or a rational n/d"),
        ({"max_rounds": 0}, "max_rounds"),
        ({"max_rounds": True}, "max_rounds"),
        ({"max_rounds": 2001, "stake_64ths": 1}, "registered pairs exceed 100000"),
        ({"tasks": []}, "tasks"),
        ({"tasks": ["a", "a"], "stake_64ths": 32}, "unique"),
        ({"tasks": ["a", 3]}, "tasks"),
        ({"suite_id": "bad id"}, "suite_id"),
        ({"pass_at_least": "2/4"}, "lowest terms"),
        ({"score": ""}, "score"),
    ],
)
def test_from_mapping_refusals(change: dict[str, Any], message: str) -> None:
    raw = {**rule_for(50, 5).rule_fields(), **change}
    with pytest.raises(InvalidIntervalRule, match=message) as caught:
        IntervalRule.from_mapping(raw)
    assert isinstance(caught.value, ValueError) and isinstance(caught.value, OutcomeError)


def test_from_mapping_refuses_missing_fields_and_other_shapes() -> None:
    raw = rule_for(50, 5).rule_fields()
    for name in raw:
        expected = "expected arci-change/3" if name == "schema_version" else f"fields: {name}$"
        with pytest.raises(InvalidIntervalRule, match=expected):
            IntervalRule.from_mapping({k: v for k, v in raw.items() if k != name})
    for bad in ([], "arci-change/3", None, 3):
        with pytest.raises(InvalidIntervalRule):
            IntervalRule.from_mapping(bad)  # pyright: ignore[reportArgumentType]


def test_model_refuses_directly_too() -> None:
    raw = rule_for(50, 5).model_dump(mode="json")
    for change in (
        {"stake_64ths": 7},
        {"extra": 1},
        {"block_above": "1/10"},
        {"max_errored_pairs": 2},
        {"max_errored_pairs": 250},
    ):
        with pytest.raises(ValidationError):
            IntervalRule.model_validate({**raw, **change})
    with pytest.raises(ValidationError):
        rule_for(50, 5).model_copy(update={"stake_64ths": 1}).model_validate(
            {**raw, "stake_64ths": 1}
        )


# --- state -----------------------------------------------------------------------


def test_state_reports_running_limits() -> None:
    rule = rule_for(50, 5)
    state = IntervalState(rule)
    rounds = [(12, 30, 8, 0), (0, 40, 10, 0), (10, 40, 0, 0), (2, 46, 2, 0), (0, 50, 0, 0)]
    losses = ties = gains = 0
    lo, hi = NO_LOWER, NO_UPPER
    nows: list[tuple[int, int]] = []
    for number, (lost, tied, won, errored) in enumerate(rounds, 1):
        look = state.advance(lost, tied, won, errored)
        losses, ties, gains = losses + lost, ties + tied, gains + won
        now = scan(24, losses, ties, gains)
        nows.append(now)
        lo, hi = max(lo, now[0]), min(hi, now[1])
        assert look == IntervalLook(
            round=number,
            errored_pairs=0,
            losses=losses,
            ties=ties,
            gains=gains,
            lo_now=now[0],
            hi_now=now[1],
            lo=lo,
            hi=hi,
            verdict=look.verdict,
        )
    # The data make a limit of one round end looser than an earlier one.
    assert any(b[0] < a[0] for a, b in pairwise(nows))
    assert any(b[1] > a[1] for a, b in pairwise(nows))
    with pytest.raises(ValueError, match="more rounds"):
        state.advance(0, 50, 0, 0)


def test_state_refuses_incomplete_rounds() -> None:
    state = IntervalState(rule_for(50, 5))
    for counts in ((0, 49, 0, 0), (0, 51, 0, 0), (-1, 51, 0, 0), (0, 50, 1, -1)):
        with pytest.raises(ValueError):
            state.advance(*counts)
    assert state.round == 0 and state.advance(0, 50, 0, 0).round == 1


def test_block_pass_and_inconclusive() -> None:
    blocked = IntervalState(rule_for(50, 5)).advance(50, 0, 0, 0)
    assert blocked.verdict is Verdict.BLOCK and blocked.lo >= 4 and blocked.hi == NO_UPPER
    passed = IntervalState(rule_for(50, 5)).advance(0, 0, 50, 0)
    assert passed.verdict is Verdict.PASS and passed.hi <= 10 and passed.lo == NO_LOWER
    state = IntervalState(rule_for(50, 5))
    verdicts = [state.advance(0, 50, 0, 0).verdict for _ in range(5)]
    assert verdicts == [Verdict.INCONCLUSIVE] * 3 + [Verdict.PASS] * 2
    state = IntervalState(rule_for(20, 7))
    looks = [state.advance(0, 20, 0, 0) for _ in range(7)]
    assert {look.verdict for look in looks} == {Verdict.INCONCLUSIVE}
    assert looks[-1].hi > 10


def test_verdict_uses_the_margins_inclusively() -> None:
    # BLOCK exactly when lo >= tau and PASS exactly when hi <= delta, on the same data.
    counts = (25, 25, 0, 0)
    lo, hi = scan(24, 25, 25, 0)
    assert 0 < lo < hi - 2 < 197
    for tau_j, expected in ((lo, Verdict.BLOCK), (lo + 1, Verdict.INCONCLUSIVE)):
        rule = rule_for(50, 5, block_above=str(F(tau_j, 200)), pass_below=str(F(hi - 1, 200)))
        assert IntervalState(rule).advance(*counts).verdict is expected
    counts = (0, 50, 0, 0)
    lo, hi = scan(24, 0, 50, 0)
    assert lo < 0 < hi - 1
    for delta_j, expected in ((hi, Verdict.PASS), (hi - 1, Verdict.INCONCLUSIVE)):
        rule = rule_for(50, 5, block_above="0", pass_below=str(F(delta_j, 200)))
        assert IntervalState(rule).advance(*counts).verdict is expected


def test_block_is_checked_before_pass() -> None:
    rule = rule_for(50, 5, block_above="0", pass_below="199/200")
    first = IntervalState(rule).advance(0, 50, 0, 0)
    assert first.lo < 0 and first.hi <= 199 and first.verdict is Verdict.PASS
    # At a round end where both conditions hold for the first time, BLOCK wins.
    look = IntervalState(rule).advance(25, 25, 0, 0)
    assert look.lo >= 0 and look.hi <= 199
    assert look.verdict is Verdict.BLOCK


def test_no_limit_yet_when_the_only_pair_errored() -> None:
    state = IntervalState(rule_for(1, 5))
    look = state.advance(0, 0, 0, 1)
    assert (look.lo_now, look.hi_now, look.lo, look.hi) == (NO_LOWER, NO_UPPER, NO_LOWER, NO_UPPER)
    assert look.verdict is Verdict.INCONCLUSIVE and not look.limits_crossed


def test_a_look_refuses_limits_no_kernel_produces() -> None:
    def look(lo_now: int, hi_now: int, lo: int, hi: int) -> IntervalLook:
        return IntervalLook(
            round=1,
            errored_pairs=0,
            losses=0,
            ties=0,
            gains=0,
            lo_now=lo_now,
            hi_now=hi_now,
            lo=lo,
            hi=hi,
            verdict=Verdict.INCONCLUSIVE,
        )

    for good in (
        (NO_LOWER, NO_UPPER, NO_LOWER, NO_UPPER),
        (199, NO_UPPER, 199, NO_UPPER),
        (NO_LOWER, -199, NO_LOWER, -199),
        (NO_LOWER, NO_UPPER, 199, -199),
        (3, 12, 5, 9),
        (12, 3, 12, 3),
    ):
        assert look(*good).lo == good[2]
    for bad in (
        (200, NO_UPPER, 200, NO_UPPER),  # the upper sentinel is not a lower limit
        (NO_LOWER, NO_UPPER, 200, NO_UPPER),
        (NO_LOWER, -200, NO_LOWER, -200),  # the lower sentinel is not an upper limit
        (NO_LOWER, NO_UPPER, NO_LOWER, -200),
        (200, -200, 200, -200),
        (5, 12, 4, 12),  # a running lower limit below the limit of its own round end
        (3, 9, 3, 10),  # a running upper limit above the limit of its own round end
        (-201, 12, 3, 12),
        (3, 201, 3, 12),
    ):
        with pytest.raises(ValidationError):
            look(*bad)


def test_state_only_produces_valid_looks() -> None:
    # Every look the state returns passes the model's own check again after a round trip,
    # at the sentinels, at both ends of the grid and with limits that loosen and cross.
    rng = Random(38)
    plans: list[tuple[IntervalRule, list[tuple[int, int, int, int]]]] = [
        (rule_for(1, 5), [(0, 0, 0, 1)] * 5),
        (rule_for(50, 5), [(0, 0, 0, 50)] * 5),
        (rule_for(1000, 100), [(1000, 0, 0, 0)] * 100),
        (rule_for(1000, 100), [(0, 0, 1000, 0)] * 100),
        (rule_for(100, 50), [(100, 0, 0, 0)] * 25 + [(0, 0, 100, 0)] * 25),
        (rule_for(100, 50), [(0, 0, 100, 0)] * 25 + [(100, 0, 0, 0)] * 25),
    ]
    for _ in range(40):
        tasks, rounds = rng.randint(1, 60), rng.randint(1, 12)
        drawn: list[tuple[int, int, int, int]] = []
        for _ in range(rounds):
            draws = rng.choices(range(4), weights=rng.choice(((3, 5, 2, 1), (1, 1, 1, 0))), k=tasks)
            drawn.append((draws.count(0), draws.count(1), draws.count(2), draws.count(3)))
        plans.append((rule_for(tasks, rounds), drawn))
    ends: set[tuple[int, int]] = set()
    for rule, rounds_ in plans:
        state = IntervalState(rule)
        lo, hi = NO_LOWER, NO_UPPER
        for counts in rounds_:
            look = state.advance(*counts)
            assert IntervalLook.model_validate(look.model_dump(mode="json")) == look
            lo, hi = max(lo, look.lo_now), min(hi, look.hi_now)
            assert (look.lo, look.hi) == (lo, hi)
            assert NO_LOWER <= look.lo_now <= look.lo <= 199
            assert -199 <= look.hi <= look.hi_now <= NO_UPPER
            ends.add((look.lo, look.hi))
    assert {(NO_LOWER, NO_UPPER), (199, NO_UPPER), (NO_LOWER, -199)} <= ends
    assert any(lo >= hi for lo, hi in ends) and any(
        NO_LOWER < lo < hi < NO_UPPER for lo, hi in ends
    )


def test_first_decision_stands() -> None:
    rule = rule_for(50, 5, block_above="0", pass_below="199/200")
    state = IntervalState(rule)
    assert state.advance(0, 50, 0, 0).verdict is Verdict.PASS
    later = state.advance(50, 0, 0, 0)
    assert later.lo >= 0 and later.verdict is Verdict.PASS
    state = IntervalState(rule_for(50, 5))
    assert state.advance(50, 0, 0, 0).verdict is Verdict.BLOCK
    later_looks = [state.advance(0, 0, 0, 50) for _ in range(4)]
    assert {look.verdict for look in later_looks} == {Verdict.BLOCK}
    assert later_looks[-1].errored_pairs == 200


def test_error_before_block_before_pass_at_one_round_end() -> None:
    rule = rule_for(50, 5)
    assert rule.max_errored_pairs == 3
    look = IntervalState(rule).advance(46, 0, 0, 4)
    assert look.lo >= 4 and look.verdict is Verdict.ERROR
    assert IntervalState(rule).advance(47, 0, 0, 3).verdict is Verdict.BLOCK
    look = IntervalState(rule).advance(0, 0, 46, 4)
    assert look.hi <= 10 and look.verdict is Verdict.ERROR
    assert IntervalState(rule).advance(0, 0, 47, 3).verdict is Verdict.PASS
    wide = rule_for(50, 5, block_above="0", pass_below="199/200")
    look = IntervalState(wide).advance(23, 23, 0, 4)
    assert look.lo >= 0 and look.hi <= 199 and look.verdict is Verdict.ERROR
    # Errors accumulate over rounds, and ERROR then stands.
    state = IntervalState(rule)
    verdicts = [state.advance(0, 48, 0, 2).verdict for _ in range(3)]
    assert verdicts == [Verdict.INCONCLUSIVE, Verdict.ERROR, Verdict.ERROR]


# --- item 8 ----------------------------------------------------------------------


def test_errored_pairs_never_narrow_the_interval() -> None:
    rng = Random(35)
    for _ in range(120):
        a = rng.randint(1, 32)
        counts = [rng.randint(0, 150), rng.randint(0, 300), rng.randint(0, 150)]
        errored = rng.randint(1, 30)
        lo, hi = limits(a, counts[0], counts[1], counts[2], errored)
        assert (lo, hi) == limits(a, counts[0], counts[1], counts[2] + errored)[:1] + limits(
            a, counts[0] + errored, counts[1], counts[2]
        )[1:]
        # Whatever the errored pairs would have been, the interval with them is no wider.
        for _ in range(6):
            filled = list(counts)
            for _ in range(errored):
                filled[rng.randrange(3)] += 1
            true_lo, true_hi = limits(a, filled[0], filled[1], filled[2])
            assert lo <= true_lo and hi >= true_hi
        fewer_lo, fewer_hi = limits(a, counts[0], counts[1], counts[2], errored - 1)
        assert lo <= fewer_lo and hi >= fewer_hi


def test_errored_rounds_only_widen_the_running_interval() -> None:
    rng = Random(36)
    rule = rule_for(40, 6)
    for _ in range(40):
        clean, errored = IntervalState(rule), IntervalState(rule)
        for _ in range(6):
            draws = rng.choices((-1, 0, 1), weights=(3, 5, 2), k=40)
            hidden = set(rng.sample(range(40), rng.randint(0, 3)))
            seen = [d for i, d in enumerate(draws) if i not in hidden]
            full = clean.advance(draws.count(-1), draws.count(0), draws.count(1), 0)
            part = errored.advance(seen.count(-1), seen.count(0), seen.count(1), len(hidden))
            assert part.lo_now <= full.lo_now and part.hi_now >= full.hi_now
            assert part.lo <= full.lo and part.hi >= full.hi


# --- decision and text -----------------------------------------------------------


def decide(
    rule: IntervalRule, rounds: list[tuple[int, int, int, int]], *, stop: bool = True
) -> IntervalDecision:
    state = IntervalState(rule)
    history: list[IntervalLook] = []
    for counts in rounds:
        history.append(state.advance(*counts))
        if stop and history[-1].verdict is not Verdict.INCONCLUSIVE:
            break
    last = history[-1]
    return IntervalDecision.create(
        rule=rule,
        rule_sha256=rule.digest(),
        rounds_registered=rule.max_rounds,
        rounds_supplied=len(rounds),
        last_round_evaluated=last.round,
        stopped_at_round=0 if last.verdict is Verdict.ERROR else last.round,
        history=tuple(history),
        verdict=last.verdict,
        exit_code=EXIT_CODES[last.verdict],
        reasons=last.reasons(rule),
    )


def test_decision_record_round_trip() -> None:
    decision = decide(rule_for(50, 5), [(3, 45, 2, 0), (1, 47, 2, 0)])
    assert decision.schema_version == "arci-change-decision/3" and decision.validate_seal()
    raw = json.loads(decision.model_dump_json())
    assert IntervalDecision.model_validate(raw) == decision
    assert set(raw["history"][0]) == {
        "round",
        "errored_pairs",
        "losses",
        "ties",
        "gains",
        "lo_now",
        "hi_now",
        "lo",
        "hi",
        "verdict",
    }
    for name, value in (("lo", -201), ("lo", 200), ("hi", -200), ("hi_now", 201)):
        edited = json.loads(decision.model_dump_json())
        edited["history"][0][name] = value
        with pytest.raises(ValidationError):
            IntervalDecision.model_validate(edited)
    tampered = decision.model_copy(update={"verdict": Verdict.PASS})
    assert not tampered.validate_seal()


def test_points_are_exact() -> None:
    assert [points(j) for j in (-199, -3, -2, -1, 0, 1, 3, 12, 199)] == [
        "-99.5",
        "-1.5",
        "-1.0",
        "-0.5",
        "0.0",
        "0.5",
        "1.5",
        "6.0",
        "99.5",
    ]


def look_with(lo: int, hi: int, verdict: Verdict = Verdict.INCONCLUSIVE) -> IntervalLook:
    return IntervalLook(
        round=1,
        errored_pairs=0,
        losses=0,
        ties=50,
        gains=0,
        lo_now=lo,
        hi_now=hi,
        lo=lo,
        hi=hi,
        verdict=verdict,
    )


def test_interval_text() -> None:
    assert look_with(3, 12).interval() == "1.5 to 6.0 points"
    assert look_with(NO_LOWER, 12).interval() == "no lower limit yet, at most 6.0 points"
    assert look_with(3, NO_UPPER).interval() == "at least 1.5 points, no upper limit yet"
    assert look_with(NO_LOWER, NO_UPPER).interval() == "no lower limit yet, no upper limit yet"
    assert look_with(-5, -1).interval() == "-2.5 to -0.5 points"
    assert not look_with(3, 12).limits_crossed
    assert look_with(12, 12).limits_crossed and look_with(13, 12).limits_crossed


def test_render_names_the_interval_then_the_rule() -> None:
    rule = rule_for(50, 5)
    decision = decide(rule, [(0, 50, 0, 0)] * 4)
    last = decision.history[-1]
    assert decision.verdict is Verdict.PASS and (last.lo, last.hi) == (-10, 10)
    lines = render_interval(decision).split("\n")
    assert lines[0] == "VERDICT: PASS (exit 0)"
    assert lines[1] == scope_line(50)
    assert lines[2] == (
        "95% interval for the mean pass-rate loss (old minus new): -5.0 to 5.0 points."
    )
    assert lines[3] == (
        "Interval rule (arci-change/3): block above 2.0 points, pass below "
        "5.0 points, stake 24/64, 50 tasks, 5 planned rounds."
    )
    assert lines[4] == (
        f"Mean loss is below the registered pass margin of 5.0 points: the upper limit reached "
        f"{points(last.hi)} points."
    )
    assert lines[5] == f"Rule SHA-256: {rule.digest()}"
    assert lines[6] == "Evaluated through round 4 of 5. Limits include earlier complete round ends."
    assert len(lines) == 7
    assert render_interval(decision, markdown=True) == render_interval(decision)
    replay = render_replay(decision)
    assert replay == render_interval(decision) + "\n" + ci.assumptions()
    assert "2.5%" in replay and chr(0x2014) not in replay


def test_render_both_limits_block_and_inconclusive() -> None:
    rule = rule_for(50, 5)
    decision = decide(rule, [(50, 0, 0, 0)])
    last = decision.history[-1]
    assert decision.verdict is Verdict.BLOCK and decision.exit_code == 1
    text = render_interval(decision)
    assert f"(old minus new): at least {points(last.lo)} points, no upper limit yet." in text
    gains = decide(rule, [(0, 0, 50, 0)])
    assert gains.verdict is Verdict.PASS
    assert (
        f"(old minus new): no lower limit yet, at most {points(gains.history[-1].hi)} points."
        in render_interval(gains)
    )
    few = decide(rule_for(1, 5), [(0, 0, 0, 1)])
    assert "(old minus new): no lower limit yet, no upper limit yet." in render_interval(few)
    assert (
        "above the registered block margin of 2.0 points: the lower limit reached "
        f"{points(last.lo)} points."
    ) in text
    decision = decide(rule, [(3, 44, 3, 0)] * 5)
    assert decision.verdict is Verdict.INCONCLUSIVE and decision.exit_code == 2
    text = render_interval(decision)
    assert "No decision: the lower limit has not reached 2.0 points" in text
    assert "Evaluated through round 5 of 5." in text
    both = decide(rule_for(500, 5), [(60, 400, 40, 0)] * 5)
    last = both.history[-1]
    assert last.lo != NO_LOWER and last.hi != NO_UPPER
    assert (
        f"(old minus new): {points(last.lo)} to {points(last.hi)} points."
        in render_interval(both).split("\n")[2]
    )


def test_render_says_when_the_limits_have_crossed() -> None:
    rule = rule_for(50, 5, block_above="99/100", pass_below="199/200")
    state = IntervalState(rule)
    history = [state.advance(50, 0, 0, 0), state.advance(0, 0, 50, 0), state.advance(0, 0, 50, 0)]
    last = history[-1]
    assert last.limits_crossed and last.lo >= last.hi
    decision = IntervalDecision.create(
        rule=rule,
        rule_sha256=rule.digest(),
        rounds_registered=5,
        rounds_supplied=3,
        last_round_evaluated=3,
        stopped_at_round=3,
        history=tuple(history),
        verdict=last.verdict,
        exit_code=EXIT_CODES[last.verdict],
        reasons=last.reasons(rule),
    )
    text = render_interval(decision)
    assert (
        f"The two limits have crossed (lower {points(last.lo)}, upper {points(last.hi)} points). "
        "The conditions for the bound probably do not hold."
    ) in text
    assert "have crossed" not in render_interval(decide(rule_for(50, 5), [(0, 50, 0, 0)]))


def decision_with(rule: IntervalRule, look: IntervalLook, **changes: Any) -> IntervalDecision:
    fields: dict[str, Any] = dict(
        rule=rule,
        rule_sha256=rule.digest(),
        rounds_registered=rule.max_rounds,
        rounds_supplied=1,
        last_round_evaluated=1,
        stopped_at_round=1,
        history=(look,),
        verdict=look.verdict,
        exit_code=EXIT_CODES[look.verdict],
        reasons=look.reasons(rule),
    )
    return IntervalDecision.create(**{**fields, **changes})


def test_render_says_crossed_when_the_limits_are_equal() -> None:
    rule = rule_for(50, 5)
    text = render_interval(decision_with(rule, look_with(12, 12, Verdict.BLOCK)))
    assert "(old minus new): 6.0 to 6.0 points." in text
    assert (
        "The two limits have crossed (lower 6.0, upper 6.0 points). "
        "The conditions for the bound probably do not hold."
    ) in text.split("\n")
    assert "have crossed" not in render_interval(decision_with(rule, look_with(11, 12)))
    assert "have crossed" in render_interval(decision_with(rule, look_with(13, 12, Verdict.BLOCK)))


def test_render_prints_the_sealed_reasons() -> None:
    rule = rule_for(50, 5)
    look = look_with(12, NO_UPPER, Verdict.BLOCK)
    block_sentence = look.reasons(rule)[0]
    assert block_sentence.startswith(
        "Mean loss is above the registered block margin of 2.0 points: "
    )
    agreed = decision_with(rule, look)
    for markdown in (False, True):
        assert block_sentence in render_interval(agreed, markdown=markdown).split("\n")
    # A record whose verdict and reasons differ from its last look shows its own reasons.
    sealed = decision_with(
        rule, look, verdict=Verdict.ERROR, exit_code=3, reasons=("round 2 is incomplete",)
    )
    for markdown in (False, True):
        lines = render_interval(sealed, markdown=markdown).split("\n")
        assert lines[0] == "VERDICT: ERROR (exit 3)"
        assert lines[3] == "round 2 is incomplete" and lines[4].startswith("Rule SHA-256: ")
        assert not any("Mean loss is" in line for line in lines)
    for verdict in (Verdict.PASS, Verdict.INCONCLUSIVE):
        other = decision_with(
            rule, look_with(NO_LOWER, 9, verdict), verdict=Verdict.ERROR, reasons=("why",)
        )
        text = render_interval(other)
        assert "\nwhy\n" in text and "Mean loss" not in text and "No decision" not in text
    # Reasons this module did not write are escaped for the output they go to.
    odd = decision_with(rule, look, reasons=("bad\x1b[31m | <b>", "second"))
    lines = render_interval(odd).split("\n")
    assert lines[4:6] == ["bad\\x1b[31m | <b>", "second"]
    marked = render_interval(odd, markdown=True).split("\n")
    assert "<" not in marked[4] and "|" not in marked[4] and marked[5] == "second"
    assert "second" in render_replay(odd) and block_sentence not in render_replay(odd)


def test_render_error_decisions_and_errored_round_flags() -> None:
    failed = IntervalDecision.create(
        rounds_registered=0, verdict=Verdict.ERROR, exit_code=3, reasons=("bad\x1b[31m | <b>",)
    )
    assert render_interval(failed) == "VERDICT: ERROR (exit 3)\nbad\\x1b[31m | <b>"
    assert "<" not in render_interval(failed, markdown=True)
    assert "|" not in render_interval(failed, markdown=True)
    assert render_replay(failed) == render_interval(failed)
    rule = rule_for(50, 5)
    early = IntervalDecision.create(
        rule=rule,
        rule_sha256=rule.digest(),
        rounds_registered=5,
        verdict=Verdict.ERROR,
        exit_code=3,
        reasons=("no rounds",),
    )
    lines = render_interval(early).split("\n")
    assert lines[0] == "VERDICT: ERROR (exit 3)" and lines[1].startswith("Interval rule (")
    assert lines[2:] == ["no rounds", f"Rule SHA-256: {rule.digest()}"]
    big = rule_for(500, 5)
    rounds = [(5, 494, 0, 1), (5, 494, 0, 1), (5, 485, 0, 10), (5, 494, 0, 1)]
    decision = decide(big, rounds, stop=False)
    assert [look.errored_pairs for look in decision.history] == [1, 2, 12, 13]
    flags = [line for line in render_interval(decision).split("\n") if "errored pairs" in line]
    assert len(flags) == 1 and flags[0].startswith("Round 3 had 10 errored pairs, more than")
    over = decide(rule, [(0, 46, 0, 4)])
    assert over.verdict is Verdict.ERROR and over.stopped_at_round == 0
    assert "errored pairs exceed max_errored_pairs" in render_interval(over).split("\n")


def test_predecessor_chain(tmp_path: Path) -> None:
    from arci.outcome_schema import OutcomeInput, OutcomeRoundDigest

    rule = rule_for(50, 5)
    rounds = [(3, 44, 3, 0), (2, 46, 2, 0), (0, 50, 0, 0)]

    def record(k: int, **changes: Any) -> IntervalDecision:
        base = decide(rule, rounds[:k])
        fields = base.model_dump(exclude={"record_sha256"})
        fields.update(
            rule=rule,
            history=base.history,
            inputs=tuple(
                OutcomeInput(
                    path=f"{arm}.csv",
                    sha256="0" * 64,
                    arm=arm,
                    format="csv",
                    rounds=tuple(range(1, k + 1)),
                )
                for arm in ("baseline", "candidate")
            ),
            round_digests=tuple(
                OutcomeRoundDigest(round=r, outcomes_sha256=f"{r:064d}") for r in range(1, k + 1)
            ),
        )
        fields.update(changes)
        return IntervalDecision.create(**fields)

    def write(decision: IntervalDecision) -> Path:
        path = tmp_path / f"{decision.record_sha256}.json"
        path.write_text(decision.model_dump_json())
        return path

    current = record(3)
    previous = record(2)
    assert check_previous(write(previous), current, lambda _: ()) == previous.record_sha256
    assert check_previous(write(current), current, lambda _: ()) == current.record_sha256

    other_rule = rule_for(50, 5, pass_below="3/50")
    refused = [
        previous.model_copy(update={"verdict": Verdict.PASS}),  # broken seal
        record(2, rule=other_rule),
        record(2, rule_sha256=other_rule.digest()),
        record(2, history=decide(rule, [(3, 44, 3, 0), (2, 45, 3, 0)]).history),
        record(2, reasons=("other",)),
        record(2, verdict=Verdict.PASS, exit_code=0),
        record(2, exit_code=0),
        record(2, stopped_at_round=1),
        record(2, rounds_registered=6),
        record(2, round_digests=()),
        record(2, inputs=()),
        record(2, rounds_supplied=4),
        record(2, rounds_supplied=0),
        decide(rule, [(0, 46, 0, 4)]),  # an ERROR decision
    ]
    for bad in refused:
        with pytest.raises(OutcomeError, match="invalid v3 predecessor"):
            check_previous(write(bad), current, lambda _: ())
    with pytest.raises(OutcomeError):
        check_previous(tmp_path / "absent.json", current, lambda _: ())

    # An ERROR predecessor that agrees with the recomputed prefix in everything: only its
    # verdict refuses it.
    rounds = [(0, 46, 0, 4), (0, 50, 0, 0)]
    state = IntervalState(rule)
    looks = tuple(state.advance(*counts) for counts in rounds)
    assert [look.verdict for look in looks] == [Verdict.ERROR, Verdict.ERROR]

    def errored(k: int) -> IntervalDecision:
        return record(
            k,
            history=looks[:k],
            last_round_evaluated=k,
            stopped_at_round=k,
            verdict=Verdict.ERROR,
            exit_code=EXIT_CODES[Verdict.ERROR],
            reasons=looks[k - 1].reasons(rule),
        )

    after_error, error = errored(2), errored(1)
    assert error.validate_seal() and error.rule == after_error.rule
    assert error.history == after_error.history[:1]
    assert error.round_digests == after_error.round_digests[:1]
    with pytest.raises(OutcomeError, match="invalid v3 predecessor") as caught:
        check_previous(write(error), after_error, lambda _: ())
    assert "predecessor verdict" in str(caught.value.__cause__)
    with pytest.raises(OutcomeError):
        check_previous(write(previous), current, lambda _: (object(),))  # pyright: ignore[reportArgumentType]
    with pytest.raises(OutcomeError):
        check_previous(write(previous), current.model_copy(update={"rule": None}), lambda _: ())


# --- item 11, kernel part --------------------------------------------------------


def test_limits_at_the_pair_budget_are_fast() -> None:
    start = time.perf_counter()
    for losses, gains, errored in ((30_000, 30_000, 0), (1000, 1000, 300), (0, 0, 0)):
        ties = 100_000 - losses - gains - errored
        lo, hi = limits(1, losses, ties, gains, errored)
        assert NO_LOWER <= lo < hi <= NO_UPPER
    # Three calls of 18 crossing tests each. Plain integer products would need seconds.
    assert time.perf_counter() - start < 1.5


def test_hundred_tasks_thousand_rounds_within_the_time_bound() -> None:
    rule = rule_for(100, 1000)
    assert rule.stake_64ths == 1 and rule.max_errored_pairs == 1000
    rng = Random(37)
    rounds: list[tuple[int, int, int, int]] = []
    for _ in range(1000):
        draws = rng.choices((-1, 0, 1, 2), weights=(100, 795, 100, 5), k=100)
        rounds.append((draws.count(-1), draws.count(0), draws.count(1), draws.count(2)))
    start = time.perf_counter()
    state, replay = IntervalState(rule), IntervalState(rule)
    looks = [state.advance(*counts) for counts in rounds]
    again = [replay.advance(*counts) for counts in rounds]
    elapsed = time.perf_counter() - start
    assert looks == again and looks[-1].round == 1000
    assert looks[-1].losses + looks[-1].ties + looks[-1].gains + looks[-1].errored_pairs == 100_000
    for look in (looks[0], looks[499], looks[-1]):
        now = scan(1, look.losses, look.ties, look.gains, look.errored_pairs)
        assert (look.lo_now, look.hi_now) == now
    # A campaign prefix of every length and its replay: 2,000 round ends within 30 seconds.
    assert elapsed < 30


def test_rule_text_is_the_rule_line_and_counts_one_round_in_the_singular() -> None:
    for tasks, rounds, options in (
        (50, 5, {}),
        (150, 1, {}),
        (7, 2, {"block_above": "0", "pass_below": "199/200"}),
    ):
        rule = rule_for(tasks, rounds, **options)
        assert ci.rule_line(rule) == ci.rule_text(
            rule.block_above_j, rule.pass_below_j, rule.stake_64ths, tasks, rounds
        )
    assert ci.rule_line(rule_for(150, 1)) == (
        "Interval rule (arci-change/3): block above 2.0 points, pass below "
        "5.0 points, stake 31/64, 150 tasks, 1 planned round."
    )
    assert ci.rule_line(rule_for(150, 2)).endswith("150 tasks, 2 planned rounds.")
    assert ci.rule_text(0, 1, 1, 1, 1).endswith("stake 1/64, 1 tasks, 1 planned round.")


def test_reasons_write_both_margins_in_points() -> None:
    rule = rule_for(50, 5, block_above="0", pass_below="0.125")
    assert look_with(0, NO_UPPER, Verdict.BLOCK).reasons(rule) == (
        "Mean loss is above the registered block margin of 0.0 points: "
        "the lower limit reached 0.0 points.",
    )
    assert look_with(NO_LOWER, 25, Verdict.PASS).reasons(rule) == (
        "Mean loss is below the registered pass margin of 12.5 points: "
        "the upper limit reached 12.5 points.",
    )
    rule = rule_for(50, 5, block_above="3/200", pass_below="1/20")
    assert look_with(7, NO_UPPER, Verdict.BLOCK).reasons(rule) == (
        "Mean loss is above the registered block margin of 1.5 points: "
        "the lower limit reached 3.5 points.",
    )
    assert look_with(-3, 9, Verdict.PASS).reasons(rule) == (
        "Mean loss is below the registered pass margin of 5.0 points: "
        "the upper limit reached 4.5 points.",
    )
    assert look_with(1, 12).reasons(rule) == (
        "No decision: the lower limit has not reached 1.5 points and the upper limit has "
        "not reached 5.0 points.",
    )

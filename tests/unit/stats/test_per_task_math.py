"""Record 0038: the exact per-task e-value, e-BH and the losses a task needs to be flagged."""

from __future__ import annotations

import itertools
import time
from collections.abc import Callable
from decimal import Decimal, localcontext
from fractions import Fraction
from math import comb
from random import Random

import pytest

from arci.per_task import Q, flagged, losses_to_flag, task_evalue

F = Fraction


def literal(losses: int, gains: int) -> Fraction:
    """The record's integral, by expanding the polynomial in theta and integrating each term.

    2 (2 theta)^L (2 (1 - theta))^W = 2^(L + W + 1) theta^L (1 - theta)^W on [1/2, 1].
    """
    coefficients = [0] * (losses + gains + 1)
    for j in range(gains + 1):
        coefficients[losses + j] += (-1) ** j * comb(gains, j)
    total = F(0)
    for power, c in enumerate(coefficients):
        if c:
            total += F(c, power + 1) * (1 - F(1, 2 ** (power + 1)))
    return 2 ** (losses + gains + 1) * total


def romberg(f: Callable[[Decimal], Decimal], a: Decimal, b: Decimal, levels: int) -> Decimal:
    """Romberg integration; level m is exact for polynomials of degree up to 2m + 1."""
    rows = [[(b - a) / 2 * (f(a) + f(b))]]
    for n in range(1, levels + 1):
        h = (b - a) / 2**n
        middle = sum((f(a + (2 * k - 1) * h) for k in range(1, 2 ** (n - 1) + 1)), Decimal(0))
        row = [rows[-1][0] / 2 + h * middle]
        for m in range(1, n + 1):
            row.append(row[m - 1] + (row[m - 1] - rows[-1][m - 1]) / (4**m - 1))
        rows.append(row)
    return rows[-1][-1]


def test_exact_values_match_high_precision_numerical_integration() -> None:
    with localcontext() as context:
        context.prec = 50
        half, one, two = Decimal(1) / 2, Decimal(1), Decimal(2)
        for losses, gains in itertools.product(range(9), range(9)):

            def integrand(theta: Decimal, ell: int = losses, w: int = gains) -> Decimal:
                # Decimal refuses 0 ** 0, which is 1 here.
                lost = (two * theta) ** ell if ell else one
                won = (two * (one - theta)) ** w if w else one
                return two * lost * won

            levels = (losses + gains) // 2 + 1
            numeric = romberg(integrand, half, one, levels)
            exact = task_evalue(losses, gains)
            exact_decimal = Decimal(exact.numerator) / Decimal(exact.denominator)
            assert abs(numeric - exact_decimal) <= Decimal(10) ** -40 * exact_decimal, (
                losses,
                gains,
            )


def test_exact_values_match_the_expanded_polynomial() -> None:
    for losses, gains in itertools.product(range(41), range(41)):
        assert task_evalue(losses, gains) == literal(losses, gains), (losses, gains)
    for losses, gains in ((200, 3), (3, 200), (150, 150), (400, 0), (0, 400)):
        assert task_evalue(losses, gains) == literal(losses, gains)


def test_closed_form_with_no_win() -> None:
    for losses in range(80):
        assert task_evalue(losses, 0) == F(2 ** (losses + 1) - 1, losses + 1)
    for gains in range(80):
        assert task_evalue(0, gains) == F(1, gains + 1)


def test_one_with_no_discordant_round() -> None:
    assert task_evalue(0, 0) == 1
    assert task_evalue(1, 0) == F(3, 2) and task_evalue(0, 1) == F(1, 2)
    assert task_evalue(15, 0) == F(65535, 16)
    with pytest.raises(ValueError):
        task_evalue(-1, 0)


def test_monotone_more_losses_up_more_wins_down() -> None:
    for losses, gains in itertools.product(range(30), range(30)):
        e = task_evalue(losses, gains)
        assert task_evalue(losses + 1, gains) > e > task_evalue(losses, gains + 1)


def test_each_factor_has_expectation_at_most_one_under_the_null() -> None:
    # One round: a loss with probability p_loss, a win with p_win, otherwise a tie or an
    # error. The factor at stake b = 2 theta - 1 is 1 + b on a loss and 1 - b on a win.
    probabilities = [F(i, 20) for i in range(21)]
    thetas = [F(1, 2) + F(i, 64) for i in range(33)]
    for theta in thetas:
        b = 2 * theta - 1
        assert 0 <= b <= 1
        for p_loss, p_win in itertools.product(probabilities, probabilities):
            if p_loss > p_win or p_loss + p_win > 1:
                continue
            expected = p_loss * (1 + b) + p_win * (1 - b) + (1 - p_loss - p_win)
            assert expected <= 1
            assert (expected == 1) == (b == 0 or p_loss == p_win)


def test_the_mixture_is_a_supermartingale_under_the_null() -> None:
    probabilities = [F(i, 12) for i in range(13)]
    for losses, gains in itertools.product(range(16), range(16)):
        e = task_evalue(losses, gains)
        up, down = task_evalue(losses + 1, gains), task_evalue(losses, gains + 1)
        # A loss and a win from the same state average back to it exactly.
        assert up + down == 2 * e
        for p_loss, p_win in itertools.product(probabilities, probabilities):
            if p_loss <= p_win and p_loss + p_win <= 1:
                assert p_loss * up + p_win * down + (1 - p_loss - p_win) * e <= e


def test_expectation_is_one_when_every_round_is_a_fair_coin() -> None:
    # With P(loss) = P(win) = 1/2 the e-value is a martingale: its mean is exactly 1, so
    # P(e >= c) <= 1/c at any fixed round.
    for rounds in range(1, 25):
        total = sum(
            comb(rounds, losses) * task_evalue(losses, rounds - losses)
            for losses in range(rounds + 1)
        )
        assert total == 2**rounds


def brute_force(evalues: dict[int, Fraction], q: Fraction) -> frozenset[int]:
    """The largest self-consistent set: every member has e >= K / (q |S|)."""
    tasks = len(evalues)
    best: frozenset[int] = frozenset()
    for size in range(1, tasks + 1):
        for subset in itertools.combinations(evalues, size):
            if all(evalues[i] * q * size >= tasks for i in subset):
                best = best | frozenset(subset)
    return best


def test_ebh_matches_a_brute_force_definition() -> None:
    rng = Random(38)
    levels = [F(1, 40), F(1, 10), F(1, 4), F(1, 2), F(1)]
    for _ in range(1500):
        tasks = rng.randint(1, 8)
        q = rng.choice(levels)
        pool = [task_evalue(rng.randint(0, 16), rng.randint(0, 4)) for _ in range(4)]
        evalues = {
            i: rng.choice(pool)
            if rng.random() < 0.3
            else F(rng.randint(0, 4000), rng.randint(1, 9))
            for i in range(tasks)
        }
        assert flagged(evalues, q) == brute_force(evalues, q), (evalues, q)


def test_ebh_counts_every_registered_task() -> None:
    # Two tasks at 11 losses each flag together among 6 tasks (bar 6 * 40 / 2 = 120)
    # and alone among 6 (bar 240); among 96 tasks the same two are not enough.
    strong = task_evalue(11, 0)
    six = {"a": strong, "b": strong, **{f"t{i}": F(1) for i in range(4)}}
    assert flagged(six) == {"a", "b"}
    ninety_six = {"a": strong, "b": strong, **{f"t{i}": F(1) for i in range(94)}}
    assert flagged(ninety_six) == frozenset()
    assert flagged({}) == frozenset()
    assert flagged({"a": F(40)}) == {"a"} and flagged({"a": F(39)}) == frozenset()
    with pytest.raises(ValueError):
        flagged({"a": F(1)}, F(0))


def test_losses_needed_to_flag_one_task_alone() -> None:
    table = {1: 8, 6: 11, 20: 13, 50: 14, 96: 15, 200: 17, 500: 18}
    for tasks, needed in table.items():
        assert losses_to_flag(tasks) == needed
        assert task_evalue(needed, 0) * Q >= tasks > task_evalue(needed - 1, 0) * Q
    # No valid paired test gains more than a factor of 2 per loss.
    for tasks in (6, 20, 96, 500):
        assert 2 ** losses_to_flag(tasks) >= tasks / Q
    with pytest.raises(ValueError):
        losses_to_flag(0)


def _null_campaign(
    rng: Random,
    tasks: int,
    p: float,
    cap: int,
    stop: Callable[[int, list[int], list[int]], bool],
    table: dict[tuple[int, int], Fraction],
    q: Fraction,
) -> Fraction:
    """One campaign under the null; the false discovery proportion of e-BH at its stop."""
    losses, gains = [0] * tasks, [0] * tasks
    for r in range(1, cap + 1):
        for i in range(tasks):
            u = rng.random()
            if u < p:
                losses[i] += 1
            elif u < 2 * p:
                gains[i] += 1
        if stop(r, losses, gains) or r == cap:
            break
    chosen = flagged({i: table[losses[i], gains[i]] for i in range(tasks)}, q)
    # Every task is null here, so any flag is a false discovery.
    return F(1) if chosen else F(0)


def test_false_discovery_rate_under_the_null_with_a_data_dependent_stop() -> None:
    started = time.perf_counter()
    cap = 30
    table = {(a, b): task_evalue(a, b) for a in range(cap + 1) for b in range(cap + 1 - a)}
    rng = Random(20261212)

    # 96 independent tasks, P(loss) = P(win) = 0.1. Stop at the first round from 5 on where
    # some task's e-value exceeds 20, otherwise at a cap drawn between 5 and 30.
    def eager(r: int, losses: list[int], gains: list[int]) -> bool:
        return r >= 5 and any(table[a, b] > 20 for a, b in zip(losses, gains, strict=True))

    reps = 300
    fdp = sum(
        (_null_campaign(rng, 96, 0.1, rng.randint(5, cap), eager, table, Q) for _ in range(reps)),
        F(0),
    )
    assert fdp / reps < Q / 4

    # A harsher case: two tasks, every round discordant, q = 1/4, and the campaign stops the
    # first time either task alone reaches the e-BH bar K / q = 8. The bound still holds.
    def at_bar(r: int, losses: list[int], gains: list[int]) -> bool:
        return any(table[a, b] >= 8 for a, b in zip(losses, gains, strict=True))

    q = F(1, 4)
    reps = 4000
    fdp = sum((_null_campaign(rng, 2, 0.5, cap, at_bar, table, q) for _ in range(reps)), F(0))
    # Ville and a union bound give at most 2 / 8 = q; the mixture is conservative.
    assert fdp / reps <= q
    assert time.perf_counter() - started < 5


def test_long_campaigns_stay_quick() -> None:
    # 100000 registered pairs at most: two tasks can each have 50000 rounds.
    started = time.perf_counter()
    for losses, gains in ((25000, 25000), (40000, 10000), (10000, 40000), (50000, 0)):
        e = task_evalue(losses, gains)
        assert e > 0 and e.denominator > 0
    assert time.perf_counter() - started < 5

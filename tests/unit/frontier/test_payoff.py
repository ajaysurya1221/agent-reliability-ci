"""Independent small-n enumeration for the gain-sensitive payoff certificate."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
from itertools import combinations_with_replacement, product
from math import prod

import pytest

from bench.frontier.payoff import Payoff, check_levels, levels, soft_pass, terminal


def test_all_task_laws_on_sixth_grid() -> None:
    """Four tasks, mean loss two. All extremizers fall on this grid.

    Each joint loss/gain/tie law is arbitrary on the grid. Permuting tasks
    leaves counts unchanged. Enumerate the 81 possible outcomes for each law
    directly, with no binomial or lattice optimization.
    """
    bets = (
        soft_pass(4, 50, 0, 45),
        soft_pass(4, 50, 1, 45),
        soft_pass(4, 50, 2, 64),
        terminal(4, 50, "pass", 1),
        terminal(4, 50, "block", -7),
    )
    laws = [(loss, gain, 6 - loss - gain) for loss in range(7) for gain in range(7 - loss)]
    paths = tuple(product(range(3), repeat=4))
    values = tuple(tuple(bet.rows[p.count(1)][p.count(0)] for p in paths) for bet in bets)
    largest = [0] * len(bets)
    for tasks in combinations_with_replacement(laws, 4):
        net = sum(loss - gain for loss, gain, _ in tasks)
        mass = [prod(row[k] for row, k in zip(tasks, p, strict=True)) for p in paths]
        for i, bet in enumerate(bets):
            under_null = net >= 12 if bet.direction == "pass" else net <= 12
            if under_null:
                total = sum(x * y for x, y in zip(mass, values[i], strict=True))
                largest[i] = max(largest[i], total)
    assert all(
        Fraction(value, 6**4 * bet.scale) == bet.normalizer
        for value, bet in zip(largest, bets, strict=True)
    )


def test_exact_product_and_plateau_boundaries() -> None:
    n = 100
    q = Fraction(23, 64)
    bet = soft_pass(n, 2, 0, 23)
    assert bet.normalizer == (1 - q / 50) ** n
    for loss, gain in ((0, 0), (1, 1), (2, 12), (0, 100), (100, 0)):
        assert bet.factor(loss, gain) == (1 - q) ** loss * (1 + q) ** gain / bet.normalizer
    plateau = soft_pass(n, 2, 1, 64)
    assert plateau.factor(2, 0) == 0
    assert plateau.normalizer == (49**n + n * 49 ** (n - 1)) / Fraction(50**n)
    assert soft_pass(n, 2, n).factor(n, 0) == 1


def test_terminal_tables_are_tight_majorants() -> None:
    """Independent rational construction using total count as the induction variable."""
    n = 10
    for side, a, b, cut in (("pass", 3, -2, 1), ("block", -3, 4, -8)):
        bet = terminal(n, 20, side, cut)
        costs: dict[tuple[int, int], Fraction] = {}
        for total in range(n, -1, -1):
            for loss in range(total + 1):
                gain = total - loss
                cost = Fraction(int(a * loss + b * gain <= cut))
                if total < n:
                    cost = max(cost, (costs[loss + 1, gain] + costs[loss, gain + 1]) / 2)
                if total + 2 <= n:
                    cost = max(cost, costs[loss + 1, gain + 1])
                costs[loss, gain] = cost
                assert bet.factor(loss, gain) * bet.normalizer == cost


def test_full_action_menu() -> None:
    check_levels()
    count = 0
    for side in ("pass", "block"):
        for n, m in product((100, 200), (2, 3)):
            cuts, factors = zip(*levels(n, m, side), strict=True)
            count += len(cuts)
            assert tuple(sorted(set(cuts))) == cuts
            assert tuple(sorted(factors, reverse=True)) == factors
            assert min(factors) > 1
    assert count == 301


def test_local_constraints_reject_adversaries() -> None:
    with pytest.raises(ValueError, match="within a task"):
        Payoff(((1, 1, 0), (3, 1), (3,)), 1, "pass")
    with pytest.raises(ValueError, match="across tasks"):
        Payoff(((10, 9, 0), (11, 11), (11,)), 1, "pass")
    with pytest.raises(ValueError, match="monotone"):
        Payoff(((1, 2, 3), (1, 2), (1,)), 1, "pass")


def test_normalization_and_digest_bind_the_wager() -> None:
    bet = soft_pass(4, 50, 1)
    assert bet.digest != replace(bet, mean=1).digest
    assert bet.digest != replace(bet, scale=3).digest
    assert bet.digest == replace(bet).digest
    assert bet.normalizer != replace(bet, mean=1).normalizer
    for row in (((1, 1), (1, 1), (1,)), ((1, True, 1), (1, 1), (1,)), ((0, 0, 0), (0, 0), (0,))):
        with pytest.raises(ValueError):
            Payoff(row, 1, "pass")
    for counts in ((1, 4), (False, 1), (-1, 0)):
        with pytest.raises(ValueError):
            bet.factor(*counts)
    with pytest.raises(ValueError):
        replace(bet, scale=0)
    with pytest.raises(ValueError):
        replace(bet, direction="unknown")
    with pytest.raises(ValueError):
        levels(100, 1, "pass")
    with pytest.raises(ValueError):
        soft_pass(10, 3, 0)
    with pytest.raises(ValueError):
        soft_pass(4, 50, True)
    with pytest.raises(ValueError):
        terminal(4, 50, "block", False)


def test_predictable_two_round_adversary() -> None:
    """A valid conditional law where pooling independent Bernoulli rounds fails."""
    first = (Fraction(1, 4), Fraction(1, 2), Fraction(1, 4))
    fixed = (Fraction(0), Fraction(1), Fraction(0))
    pooled = Fraction()
    expected = Fraction()
    initial = soft_pass(2, 50, 0)
    for i, p in enumerate(first):
        # Each next-round mean still equals one, even after observing i.
        conditional = first if i else fixed
        action = terminal(2, 50, "pass", 0) if i else soft_pass(2, 50, 1)
        for j, q in enumerate(conditional):
            expected += p * q * initial.factor(i, 0) * action.factor(j, 0)
            if i + j <= 1:
                pooled += p * q
    assert expected <= 1
    assert pooled == Fraction(3, 8) > Fraction(5, 16)

"""The launch ledger's pure, integer contract. No storage or statistical rule imports.

One discovery and pairs thereafter. An interrupted pair can cost an even number
of attempts. A bill may conservatively overcount an attempt, never undercount it.
With opening balance a and closing balance b, charged <= 20 + a - b. Summing
over a contiguous window leaves only the two endpoint balances, both in [0, 60].
"""

from collections.abc import Iterable

POLICY = "arci-launch-ledger/1"
CAPACITY = 60
ALLOWANCE = 20
HORIZON = 41


def limit(balance: int, user_limit: int | None = None) -> int:
    """Freeze the outer launch ceiling before discovery, preserving stricter local caps."""
    if type(balance) is not int or not 0 <= balance <= CAPACITY:
        raise ValueError("invalid opening launch credit")
    rounds = min((HORIZON - 1) // 2, (ALLOWANCE + balance - 1) // 2)
    budget = 1 + 2 * rounds
    if user_limit is None:
        return budget
    if type(user_limit) is not int or user_limit < 1:
        raise ValueError("max-launches must allow discovery")
    return min(budget, user_limit)


def advance(balance: int, charged: int, *, earn: bool) -> int:
    """Settle once. Only verified, evaluated campaigns can earn credit."""
    ceiling = limit(balance)
    if type(charged) is not int or not 0 <= charged <= ceiling or type(earn) is not bool:
        raise ValueError("invalid launch settlement")
    if earn and (charged < 3 or charged % 2 == 0):
        raise ValueError("earning credit requires a completed pair")
    return min(CAPACITY if earn else balance, balance + ALLOWANCE - charged)


def check_windows(charges: Iterable[int]) -> int:
    """Independently audit every window in O(n) time. Return worst positive excess.

    This tests the window contract only. The receipt verifier separately checks
    empty initialization, admission and each balance transition.
    """
    prefix = trough = worst = 0
    for i, charge in enumerate(charges, 1):
        if type(charge) is not int or not 0 <= charge <= HORIZON:
            raise ValueError(f"invalid charge at campaign {i}")
        prefix += charge - ALLOWANCE
        trough = min(trough, prefix)
        worst = max(worst, prefix - trough)
        if worst > CAPACITY:
            raise ValueError(f"launch window exceeded at campaign {i}")
    return worst

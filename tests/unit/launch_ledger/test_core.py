"""Exhaust the transition relation and test the window proof independently."""

import itertools
from collections.abc import Iterable

import pytest

from arci.launch_ledger import advance, check_windows, limit


def test_all_transitions() -> None:
    for a in range(61):
        expected = max(n for n in range(1, 42, 2) if n <= a + 20)
        assert limit(a) == expected
        for local in range(1, 50):
            assert limit(a, local) == min(expected, local)
        for n, earned in itertools.product(range(43), (False, True)):
            if n > expected or (earned and (n < 3 or n % 2 == 0)):
                with pytest.raises(ValueError):
                    advance(a, n, earn=earned)
                continue
            b = advance(a, n, earn=earned)
            assert 0 <= b <= 60 and n + b <= 20 + a
            assert b == min(60, a + 20 - n) if earned else b == a - max(n - 20, 0)


def test_reject_bad_inputs() -> None:
    for amount in (True, -1, 61):
        with pytest.raises(ValueError):
            limit(amount)
    for invalid in (False, 0, -1):
        with pytest.raises(ValueError):
            limit(0, invalid)
    for charge in (False, -1, 42):
        with pytest.raises(ValueError):
            check_windows([charge])


def brute(charges: tuple[int, ...]) -> int:
    return max(
        sum(charges[i:j]) - 20 * (j - i)
        for i in range(len(charges) + 1)
        for j in range(i, len(charges) + 1)
    )


def test_all_short_windows() -> None:
    assert check_windows([]) == 0
    for trace in itertools.product((0, 1, 7, 19, 20, 21, 38, 41), repeat=5):
        excess = brute(trace)
        if excess > 60:
            with pytest.raises(ValueError, match="launch window"):
                check_windows(trace)
        else:
            assert check_windows(iter(trace)) == excess
    # A prefix-only check misses this overspend after a period of overflow.
    with pytest.raises(ValueError, match="campaign 103"):
        check_windows([3] * 100 + [41] * 3)


def drive(demand: Iterable[int]) -> list[int]:
    a = 0
    spent = 0
    bills: list[int] = []
    for i, n in enumerate(demand, 1):
        used = min(limit(a), n)
        a = advance(a, used, earn=True)
        bills.append(used)
        spent += used
        assert spent <= 20 * i
    assert check_windows(bills) <= 60
    return bills


def test_adversarial_streams() -> None:
    assert drive([41] * 50000) == [19, 21] * 25000
    assert drive([7] * 5 + [41] * 3)[-3:] == [41, 41, 37]
    drive([3, 41] * 10000)
    # A capped bank can lose a decision on every cycle even when demand averages 19.75.
    cycle = [41, 41, 41, 7, 7, 7, 7, 7]
    assert sum(cycle) < 20 * len(cycle)
    assert drive([7] * 5 + cycle * 1000)[5:] == [41, 41, 37, 7, 7, 7, 7, 7] * 1000

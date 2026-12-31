"""The worked examples in docs/STATISTICS_RANDOM_CASES.md are what the program does."""

from __future__ import annotations

import re
from fractions import Fraction
from pathlib import Path

import pytest

from arci.case_accounts import SCALE, UNIT, Accounts, Draws, Plan, Tickets
from arci.case_bets import Strategy

PAGE = (Path(__file__).parents[3] / "docs/STATISTICS_RANDOM_CASES.md").read_text(encoding="utf-8")
FLAT = " ".join(PAGE.split())
ROWS = {  # the row of the table: the case, a ticket of it, and the two results, old and new
    "case 1, both passed": (0, 0, (1, 1)),
    "case 3, the old version passed and the new one failed": (2, 7, (1, 0)),
    "case 2, the new version passed and the old one failed": (1, 4, (0, 1)),
    "case 2, lost": (1, 4, None),
}


@pytest.mark.parametrize("name", ROWS)
def test_the_table_of_payments(name: str) -> None:
    case, ticket, result = ROWS[name]
    found = re.search(
        rf"^\| {re.escape(name)} \| ([\d,]+) \(([\d.]+) times\) \| ([\d,]+) \(([\d.]+) times\) \|$",
        PAGE,
        re.MULTILINE,
    )
    assert found is not None
    accounts = Accounts(3, Fraction(1, 10), (Plan((5_000_000,), (1,)), Plan((2_000_000,), (1,))))
    accounts.offer(Tickets((0, 1, 1), (4, 3), ((3, 1), (1, 1))))
    assert accounts.pick(ticket) == case
    accounts.pay([result])
    for side, whole, times in (
        (accounts.passing, found[1], found[2]),
        (accounts.blocking, found[3], found[4]),
    ):
        assert f"{side.values[0]:,}" == whole
        assert f"{float(side.wealth):.4f}" == times


def test_the_constants_and_the_draws() -> None:
    assert UNIT == 2**56
    assert f"Both balances start at {UNIT:,}." in FLAT
    assert f"| `S` | {SCALE:,} |" in PAGE
    draws = Draws("0" * 64)
    assert "With 10 tickets, pair 1 draws ticket 0." in FLAT
    assert "Pair 2 draws ticket 1. With 1,000 tickets, pair 3 draws ticket 109." in FLAT
    assert [draws.point(1, 10), draws.point(2, 10), draws.point(3, 1000)] == [0, 1, 109]
    assert "The new version runs first in pairs 1 to 6, and the old one in pairs 7 and 8." in FLAT
    assert [draws.old_first(pair) for pair in range(1, 9)] == [False] * 6 + [True] * 2


def test_the_order_of_the_tickets() -> None:
    """Groups count, also if two of them have equal numbers of tickets."""
    assert "Then tickets 0 and 1 belong to case 1, tickets 2 and 3 to case 3, and tickets 4" in FLAT
    accounts = Accounts(3, Fraction(1, 10), (Plan((1,), (1,)), Plan((1,), (1,))))
    accounts.offer(Tickets((0, 1, 0), (2, 2), ((1, 1), (1, 1))))
    assert [accounts.pick(ticket) + 1 for ticket in range(6)] == [1, 1, 3, 3, 2, 2]
    # The groups come in the order of their first case, and each new result makes groups.
    strategy = Strategy(Fraction(1, 10), [(2, 2), (1, 2), (2, 2), (20, 20), (10, 10)])
    assert strategy.propose().group == (0, 1, 0, 2, 2)
    strategy.observe(2, None)
    assert strategy.propose().group == (0, 1, 0, 2, 2)
    strategy.observe(0, (1, 1))
    assert strategy.propose().group == (0, 1, 2, 3, 3)


def test_the_example_against_changing_stakes() -> None:
    """Fair as it looks, a rule whose stakes change can gain although PASS is wrong on average."""
    assert "`(1 - 1/90) (1 + 1/10) = 979/900` times its start" in FLAT
    margin, balance = Fraction(1, 10), Fraction(1)
    for stake, loss in ((Fraction(1, 10), Fraction(1, 5)), (Fraction(9, 10), Fraction(0))):
        balance *= 1 + stake / (1 - margin) * (margin - loss)
    assert balance == Fraction(979, 900)

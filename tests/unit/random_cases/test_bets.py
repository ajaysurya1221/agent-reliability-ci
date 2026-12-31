"""The betting part of the random-cases rule: the same bets everywhere, and nothing it must not see.

The digests are part of the format arci-change/11, like those of test_numbers.py.
"""

from __future__ import annotations

import inspect
from collections.abc import Callable
from fractions import Fraction
from hashlib import sha256
from random import Random

import pytest

import arci.case_bets
from arci.case_accounts import SCALE, Accounts, Draws, Pair
from arci.case_bets import Strategy
from arci.change_random_cases import CaseCampaign, Drawn, RandomCasesRule, build_rule

Old = list[tuple[int, int]]

# Tasks, one in how many the margin is, old results for each task, pairs, and the digest.
CAMPAIGNS = [
    (7, 20, 1, 300, "7d1d90a071ad9122f26c425ad8b3158f81683031cbda8664029a4a2ad8db98f5"),
    (60, 20, 1, 500, "ffd021155c169c06ee1824f0ba2f92a4daad034cf20b312967bc9110eba091e4"),
    (400, 50, 1, 300, "9f5f297227eafb545f6b40791327c375edb16a69a04c56f6aa6b3964795c3812"),
    (300, 10, 25, 200, "6d612a83be19a79a939b23c4a31645078ef0117624d3338072bead1b29f8ee41"),
    (1000, 100, 3, 200, "49bafc0a1e93ea2e4a457ee4b80ef3fcdb8f2bf0f0d58520def33c8aa19db4ce"),
    (5000, 200, 1, 120, "6965488030415f6ccf261f6b9dd89547839aea3c8056cb8905674079d89d471d"),
    (5000, 200, 10, 60, "d6cf427226a2a399535e8f4dbe2a9b4a4f44cbd01eaca9199b4ecdef7ed9b01a"),
]


COURSES = {  # how each one ends, and its digest
    "one at a time": (
        "BLOCK after 460 pairs, 9 lost",
        "704e20a6615900ca617bc0f5dfd35f5a42453fc71cf157c377f3931f801916f8",
    ),
    "eight at once": (
        "BLOCK after 169 pairs, 3 lost",
        "080aaf993b2e87e509dc14cc225a38c819faed66f5c864f7e3d0234474f3501f",
    ),
    "nothing changed": (
        "PASS after 97 pairs, 0 lost",
        "22997590773b89de99f3564cd0a8db8e4141ec0634a3af358d2f62bac820a125",
    ),
    "three lost in a row, and a good pair after them in the group": (
        "ERROR after 17 pairs, 3 lost",
        "d3af3a302e290bc792152120939baa8008f10e2e14dfe1c43cbeb955fcb867a3",
    ),
    "an outage": (
        "ERROR after 17 pairs, 0 lost",
        "6014769094016db60f5d1fe48519167cdadca2b6c688004535a5fe995786e55a",
    ),
    "over the line inside a group alone": (
        "PASS after 121 pairs, 0 lost",
        "98e695db3c12094d88a5b5490ffaebf4e3c04ac6a4b49768adf2155bd4bf4bcf",
    ),
}
LATE = (96, 97)


def suite(rng: Random, tasks: int, old_runs: int) -> tuple[list[float], Old]:
    chances = [(0.0, 1.0, 1.0, 1.0, 1.0, 0.5, 0.9)[int(rng.random() * 7)] for _ in range(tasks)]
    old = [(sum(rng.random() < p for _ in range(old_runs)), old_runs) for p in chances]
    return chances, old


def play(tasks: int, one_in: int, old_runs: int, pairs: int) -> str:
    """The digest of all stakes and tickets of a made-up campaign, and of its balances."""
    rng = Random(tasks + old_runs)
    chances, old = suite(rng, tasks, old_runs)
    margin = Fraction(1, one_in)
    strategy = Strategy(margin, old)
    accounts = Accounts(tasks, margin, strategy.plans)
    draws = Draws(sha256(b"golden").hexdigest())
    found = sha256(repr(strategy.plans).encode())
    after = 0
    for pair in range(1, pairs + 1):
        if pair > after:
            tickets = strategy.propose()
            found.update(repr(tickets).encode())
            accounts.offer(tickets)
            after = pair - 1 + (3 if pair <= 21 else 8)
        case = accounts.pick(draws.point(pair, accounts.chances))
        # Every ninth pair or so gets lost, and the new version is a little worse.
        lost = rng.random() < 0.1
        old_result = int(rng.random() < chances[case])
        new_result = int(rng.random() < chances[case] * 0.98)
        result: Pair = None if lost else (old_result, new_result)
        accounts.pay([result])
        strategy.observe(case, result)
    found.update(repr((accounts.passing.values, accounts.blocking.values)).encode())
    return found.hexdigest()


@pytest.mark.parametrize(("tasks", "one_in", "old_runs", "pairs", "digest"), CAMPAIGNS)
def test_the_bets_are_the_same_on_every_computer(
    tasks: int, one_in: int, old_runs: int, pairs: int, digest: str
) -> None:
    assert play(tasks, one_in, old_runs, pairs) == digest


def course(state: CaseCampaign, result: Callable[[Drawn], Pair]) -> tuple[str, str]:
    """How a campaign ends, and the digest of its draws, balances, counts and decision."""
    found = sha256(state.rule.digest().encode())
    while group := state.draw():
        state.settle([result(drawn) for drawn in group])
        balances = (state.accounts.passing.values, state.accounts.blocking.values)
        found.update(repr((group, balances, state.waiting, state.verdict.value)).encode())
    found.update(state.decision("0" * 64).model_dump_json().encode())
    end = f"{state.verdict} after {state.pairs} pairs, {state.errored} lost"
    return end, found.hexdigest()


def a_change_that_breaks_tasks(rng: Random) -> Callable[[Drawn], Pair]:
    """Every fifth task is broken, every fourth one fails now and then, and some pairs get lost."""

    def result(drawn: Drawn) -> Pair:
        old = int(drawn.case % 4 > 0 or rng.random() < 0.7)
        new = int(drawn.case % 5 > 0 and (drawn.case % 4 > 0 or rng.random() < 0.7))
        return None if rng.random() < 0.02 else (old, new)

    return result


def test_whole_campaigns_are_the_same_on_every_computer() -> None:
    """Also what the tests above leave out: the schedule, the order of verdicts and the stops."""

    def rule(old: Old, **options: int) -> RandomCasesRule:
        names = {f"t{i:03d}": results for i, results in enumerate(old)}
        return build_rule("golden", names, margin="1/10", draw_seed="4d" * 32, **options)

    few, many = [(1, 1)] * 40, [(12 - i % 4, 12) for i in range(40)]
    one = rule(few)
    group = rule(many, pairs_at_once=8)
    found = {
        "one at a time": course(CaseCampaign(one), a_change_that_breaks_tasks(Random(1))),
        "eight at once": course(CaseCampaign(group), a_change_that_breaks_tasks(Random(2))),
        "nothing changed": course(CaseCampaign(group), lambda _: (1, 1)),
        "three lost in a row, and a good pair after them in the group": course(
            CaseCampaign(group), lambda drawn: None if drawn.pair in (11, 12, 13) else (1, 1)
        ),
        "an outage": course(CaseCampaign(one), lambda drawn: (1, 1) if drawn.pair < 9 else (0, 0)),
        # The PASS side is over 40 in the middle of a group and below it at the end.
        "over the line inside a group alone": course(
            CaseCampaign(group), lambda drawn: (1, int(drawn.pair not in LATE))
        ),
    }
    assert found == COURSES


def test_the_strategy_never_sees_the_seed_or_the_rule() -> None:
    """Else the bets could follow the draws, and the proof needs draws that nobody knows."""
    source = inspect.getsource(arci.case_bets)
    imported = [line for line in source.splitlines() if line.startswith(("from arci", "import"))]
    assert imported == [
        "from arci.case_accounts import SCALE, Pair, Plan, Tickets",
        "from arci.case_numbers import exp, log, log1p, power",
    ]
    assert list(inspect.signature(Strategy).parameters) == ["margin", "old"]
    assert list(inspect.signature(Strategy.observe).parameters) == ["self", "case", "pair"]


def test_the_plans_stay_the_same_whatever_happens() -> None:
    rng = Random(3)
    strategy = Strategy(Fraction(1, 10), suite(rng, 30, 2)[1])
    before = strategy.plans
    for _ in range(50):
        strategy.observe(rng.randrange(30), (rng.randrange(2), rng.randrange(2)))
        strategy.propose()
    assert strategy.plans is before


def test_a_lost_pair_teaches_nothing() -> None:
    strategy = Strategy(Fraction(1, 10), [(1, 1), (0, 1), (2, 3)])
    before = strategy.propose()
    strategy.observe(1, None)
    assert strategy.propose() == before
    strategy.observe(1, (1, 1))
    assert strategy.propose() != before


@pytest.mark.parametrize(
    "old",
    [
        [(1, 1)],
        [(0, 1)],
        [(0, 0), (1, 1)],
        [(1, 1)] * 200,
        [(0, 1)] * 200,
        [(500, 1000)] * 3,
        [(10**6, 10**6), (0, 10**6)],
        [(i % 4, 3) for i in range(4) for _ in range(5)],
    ],
)
@pytest.mark.parametrize("margin", [Fraction(1, 10**4), Fraction(1, 20), Fraction(99, 100)])
def test_every_proposal_is_legal(old: Old, margin: Fraction) -> None:
    """Also for odd suites and margins, and for results that fit none of the guesses."""
    rng = Random(len(old))
    strategy = Strategy(margin, old)
    accounts = Accounts(len(old), margin, strategy.plans)
    assert all(1 <= b < SCALE for side in strategy.plans for b in side.stakes)
    for step in range(60):
        accounts.offer(strategy.propose())
        case = accounts.pick(rng.randrange(accounts.chances))
        worst: tuple[Pair, ...] = ((0, 1), (1, 0), (0, 0), (1, 1), None)
        pair = worst[step % 5] if step < 40 else (1, 0)
        accounts.pay([pair])
        strategy.observe(case, pair)
        assert accounts.chance(case) > 0


def test_no_old_results_at_all_is_refused() -> None:
    with pytest.raises(ValueError, match="old result"):
        Strategy(Fraction(1, 10), [(0, 0), (0, 0)])


def test_a_forecast_law_fits_the_old_results() -> None:
    strategy = Strategy(Fraction(1, 10), [(10, 10), (0, 10), (5, 10)] * 10)
    steps = [(i + 0.5) / 200 for i in range(200)]
    rates: list[float] = []
    for case in range(3):
        laws = [strategy.likely_law(case, point) for point in steps]
        assert all(abs(sum(law) - 1) < 1e-9 for law in laws)
        assert all(abs(law[1] - law[2]) < 1e-9 for law in laws)  # nothing changed
        rates.append(sum(law[2] + law[3] for law in laws) / len(laws))
    assert rates[0] > 0.97
    assert rates[1] < 0.03
    assert 0.4 < rates[2] < 0.6
    assert sum(strategy.likely_law(0, 1.0)) == pytest.approx(1)

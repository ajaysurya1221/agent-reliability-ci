"""What the 2.5% limit of the random-order rule covers, and what it does not.

Each campaign is counted exactly, over every order that the draw can give.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable, Iterator, Sequence
from copy import deepcopy
from fractions import Fraction

import pytest

from arci.change_case_history import CaseHistoryState
from arci.change_case_history import build_rule as build_case_history_rule
from arci.change_random_order import RandomOrderRule, RandomOrderState, build_rule
from arci.random_order_offers import Pair
from arci.schema import Verdict
from arci.suite_schedule import arm_order

LOST, WON, BOTH, NEITHER = (1, 0), (0, 1), (1, 1), (0, 0)
PASS, BLOCK, OPEN = Verdict.PASS, Verdict.BLOCK, Verdict.INCONCLUSIVE
LIMIT = Fraction(1, 40)

# The results of one round, from its number and from whether the old version runs first.
Results = Callable[[int, bool], Sequence[Pair]]


def rule_for(cases: int, cap: int, margin: str, seed: str = "0" * 64) -> RandomOrderRule:
    tasks = [f"t{i:03d}" for i in range(cases)]
    return build_rule("limits", tasks, cap, margin=margin, order_seed=seed)


@pytest.fixture
def chances(monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[..., dict[Verdict, Fraction]]]:
    """The exact chance of each verdict. In every round, each order has a chance of one half."""
    drawn = [True]

    def old_first(self: RandomOrderRule, round: int) -> bool:
        return drawn[0]

    monkeypatch.setattr(RandomOrderRule, "old_first", old_first)

    def count(cases: int, cap: int, margin: str, results: Results) -> dict[Verdict, Fraction]:
        rule = rule_for(cases, cap, margin)
        found: dict[Verdict, Fraction] = defaultdict(Fraction)
        waiting = [RandomOrderState(rule)]
        while waiting:
            state = waiting.pop()
            if state.verdict is not OPEN or state.round == cap:
                found[state.verdict] += Fraction(1, 2**state.round)
                continue
            for first in (True, False):
                after = deepcopy(state, {id(rule): rule})
                drawn[0] = first
                after.advance(results(state.round + 1, first))
                waiting.append(after)
        assert sum(found.values()) == 1
        return dict(found)

    yield count


def one_order(rule: RandomOrderRule, results: Results) -> Verdict:
    """The verdict with the order that this rule file gives to the launches."""
    state = RandomOrderState(rule)
    for r in range(1, rule.max_rounds + 1):
        first = arm_order(rule.digest(), 0, r) == ("baseline", "candidate")
        state.advance(results(r, first))
    return state.verdict


# --- one launch of each round has worse conditions -------------------------------------


def bad_first_launch(round: int, old_first: bool) -> Sequence[Pair]:
    """The new version always fails 2 of 40 cases. The margin is 5 points, so the loss is exactly
    the margin and both verdicts are wrong.

    From round 2 on, 24 other cases fail in the first launch of each round, whichever version it is.
    test_case_history_limits.py plays the same campaign.
    """
    if round == 1:
        return [LOST] * 2 + [BOTH] * 38
    if old_first:
        return [LOST] * 2 + [WON] * 24 + [BOTH] * 14
    return [LOST] * 26 + [BOTH] * 14


def test_the_loss_of_that_campaign_is_the_margin() -> None:
    for r in (1, 2, 12):
        both = [*bad_first_launch(r, True), *bad_first_launch(r, False)]
        assert len(both) == 80 and Fraction(both.count(LOST) - both.count(WON), 80) == Fraction(
            1, 20
        )


@pytest.mark.parametrize(
    ("cap", "passes", "blocks"),
    [(6, 0, 0), (12, Fraction(67, 4096), Fraction(1, 64))],
)
def test_a_bad_first_launch_stays_below_the_limit(
    chances: Callable[..., dict[Verdict, Fraction]], cap: int, passes: Fraction, blocks: Fraction
) -> None:
    found = chances(40, cap, "1/20", bad_first_launch)
    assert found.get(PASS, 0) == passes <= LIMIT
    assert found.get(BLOCK, 0) == blocks <= LIMIT


def test_the_same_with_the_orders_of_real_rule_files() -> None:
    """All 64 orders of 6 rounds, each from a rule file whose seed gives that order."""
    ours: dict[tuple[bool, ...], Verdict] = {}
    for i in range(2000):
        rule = rule_for(40, 6, "1/20", f"{i:064x}")
        order = tuple(rule.old_first(r) for r in range(1, 7))
        if order not in ours:
            ours[order] = one_order(rule, bad_first_launch)
        if len(ours) == 64:
            break
    assert len(ours) == 64 and set(ours.values()) == {OPEN}
    # The case-history rule does not know the order. It gives each wrong verdict in 1 of 32 cases.
    old = Counter[Verdict]()
    rule = build_case_history_rule("limits", [f"t{i:03d}" for i in range(40)], 6, margin="1/20")
    for order in ours:
        state = CaseHistoryState(rule)
        for r, first in enumerate(order, 1):
            state.advance(bad_first_launch(r, first))
        old[state.verdict] += 1
    assert old == {PASS: 2, BLOCK: 2, OPEN: 60} and Fraction(2, 64) > LIMIT


@pytest.mark.parametrize("hit", [3, 10, 38])
def test_a_bad_launch_from_the_first_round_on(
    chances: Callable[..., dict[Verdict, Fraction]], hit: int
) -> None:
    """As above, but in every round, and for few or for all other cases."""

    def results(round: int, old_first: bool) -> Sequence[Pair]:
        others = WON if old_first else LOST
        return [LOST] * 2 + [others] * hit + [BOTH] * (38 - hit)

    found = chances(40, 10, "1/20", results)
    assert found[PASS] + found[BLOCK] > 0
    assert found.get(PASS, 0) <= LIMIT and found.get(BLOCK, 0) <= LIMIT


# --- where the limit ends ----------------------------------------------------------------


def test_the_same_version_first_again_and_again_can_give_a_wrong_verdict(
    chances: Callable[..., dict[Verdict, Fraction]],
) -> None:
    """The new version loses every case in every round. The draw can still make PASS come out.

    That needs the same version to run first in 11 rounds in a row. This is a part of the 2.5%.
    """

    def results(round: int, old_first: bool) -> Sequence[Pair]:
        return [LOST] * 48

    assert chances(48, 40, "1/20", results) == {
        PASS: Fraction(2, 2**11),
        BLOCK: 1 - Fraction(2, 2**11),
    }


def test_launches_in_another_order_than_the_rule_file_gives_are_not_covered() -> None:
    """Both versions are equal, but the second launch of each round always fails 5 of 20 cases.

    The old version runs first in every round, whatever the rule file says. Then the new version
    always loses these cases, and BLOCK comes with every rule file.
    """
    in_order: list[Verdict] = []
    for i in range(30):
        rule = rule_for(20, 20, "1/10", f"{i:064x}")

        def results(round: int, old_first: bool) -> Sequence[Pair]:
            return [LOST if old_first else WON] * 5 + [BOTH] * 15

        assert one_order(rule, lambda r, _: results(r, True)) is BLOCK
        in_order.append(one_order(rule, results))
    assert BLOCK not in in_order


def test_an_outage_hides_a_loss() -> None:
    """The new version loses half of the cases, but in these rounds nothing works for either one."""
    rule = rule_for(20, 40, "1/10")
    assert one_order(rule, lambda r, _: [LOST] * 10 + [BOTH] * 10) is BLOCK
    assert one_order(rule, lambda r, _: [NEITHER] * 20) is PASS
    # If the results of that time are recorded as errors, there is no verdict.
    assert one_order(rule, lambda r, _: [None] * 20) is Verdict.ERROR


def test_an_outage_of_one_launch_hides_half_of_a_loss() -> None:
    """The new version always fails 3 of 20 cases, so the loss is 15 points, and 10 are allowed.

    If everything fails in the first launch of each round, a round shows 7.5 points on average over
    both orders. That is below the margin, so the limit for a wrong PASS does not hold.
    """

    def results(round: int, old_first: bool) -> Sequence[Pair]:
        return [NEITHER] * 3 + [WON] * 17 if old_first else [LOST] * 20

    shown = [*results(1, True), *results(1, False)]
    assert Fraction(shown.count(LOST) - shown.count(WON), 40) == Fraction(3, 40) < Fraction(1, 10)
    rules = [rule_for(20, 40, "1/10", f"{i:064x}") for i in range(20)]
    assert {one_order(rule, results) for rule in rules} == {PASS}
    # Without the outage, the loss shows.
    assert {one_order(rule, lambda r, _: [LOST] * 3 + [BOTH] * 17) for rule in rules} == {BLOCK}


def test_a_service_that_only_one_version_uses_can_give_both_wrong_verdicts() -> None:
    """If it is down in every second round, that version fails everything there in both orders."""
    rules = [rule_for(20, 40, "1/10", f"{i:064x}") for i in range(20)]

    def verdicts(usual: Sequence[Pair], down: Sequence[Pair]) -> set[Verdict]:
        return {one_order(rule, lambda r, _: usual if r % 2 else down) for rule in rules}

    # Nothing changed, and the service of the new version is down.
    assert verdicts([BOTH] * 20, [LOST] * 20) == {BLOCK}
    # The new version loses 6 of 20 cases, three times the margin. The old one's service is down.
    assert verdicts([LOST] * 6 + [BOTH] * 14, [NEITHER] * 6 + [WON] * 14) == {PASS}

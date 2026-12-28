"""The examples in docs/STATISTICS_CASE_HISTORY.md that show where the error limit ends.

Each one is played in full and counted exactly, without random draws.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Sequence
from fractions import Fraction
from itertools import product
from math import comb

import pytest

from arci import per_task
from arci.change_case_history import CaseHistoryLook, CaseHistoryState, Pair, build_rule
from arci.schema import Verdict
from arci.suite_stats import SuiteRule, default_max_errored_pairs, wealth

LOST, WON, BOTH, NEITHER = (1, 0), (0, 1), (1, 1), (0, 0)
PASS, BLOCK, OPEN = Verdict.PASS, Verdict.BLOCK, Verdict.INCONCLUSIVE


def played(margin: str, cap: int, rounds: Sequence[Sequence[Pair]]) -> list[CaseHistoryLook]:
    """The looks up to the verdict."""
    rule = build_rule("limits", [f"t{i:03d}" for i in range(len(rounds[0]))], cap, margin=margin)
    state, looks = CaseHistoryState(rule), list[CaseHistoryLook]()
    for pairs in rounds:
        looks.append(state.advance(pairs))
        if looks[-1].verdict is not OPEN:
            break
    return looks


def standard(margin: str, cap: int, rounds: Sequence[Sequence[Pair]]) -> Verdict:
    """The verdict of the standard rule, which looks only at the totals."""
    n = len(rounds[0])
    rule = SuiteRule(
        Fraction(1, 20),
        Fraction(margin),
        (Fraction(1, 4), Fraction(1, 2)),
        n,
        cap,
        default_max_errored_pairs(n, cap),
    )
    losses = gains = 0
    for t, pairs in enumerate(rounds, 1):
        losses += sum(pair == LOST for pair in pairs)
        gains += sum(pair == WON for pair in pairs)
        passing, blocking = wealth(losses, n * t - losses - gains, gains, rule)
        if blocking >= rule.threshold:
            return BLOCK
        if passing >= rule.threshold:
            return PASS
    return OPEN


def test_a_judge_that_grades_many_cases_by_one_random_scale() -> None:
    """100 cases always go to the old version and 68 to the new one. 32 follow the scale.

    In each round the scale favours the new version with a chance of 3/4. The loss is 8 points,
    so with a margin of 6 points PASS is wrong. Each launch pair has 200 passes in total, but the
    passes of each version move with the scale.
    """
    for_new = [LOST] * 100 + [WON] * 68 + [WON] * 32
    for_old = [LOST] * 100 + [WON] * 68 + [LOST] * 32
    swing = Fraction(for_old.count(LOST) - for_old.count(WON), 200)
    assert for_new.count(LOST) == for_new.count(WON) and swing / 4 == Fraction(2, 25)
    ours: dict[Verdict, Fraction] = defaultdict(Fraction)
    other: dict[Verdict, Fraction] = defaultdict(Fraction)
    for scales in product((for_new, for_old), repeat=6):
        chance = Fraction(3 ** scales.count(for_new), 4**6)
        ours[played("3/50", 6, scales)[-1].verdict] += chance
        other[standard("3/50", 6, scales)] += chance
    assert ours[PASS] == Fraction(729, 4096) and round(float(ours[PASS]), 4) == 0.1780
    assert other[PASS] == 0 and other[BLOCK] == Fraction(1234, 4096)
    assert ours[BLOCK] == Fraction(1, 4096)


def test_three_by_three_independent_is_not_enough() -> None:
    """In the first round, the old version wins a random 78, 99 or 120 of 198 cases.

    Any three cases look like separate fair coins, but all together they do not. Later rounds are
    fixed. The loss is 1 point in every round, exactly the margin, so both verdicts are wrong.
    """
    chances = {78: Fraction(11, 196), 99: Fraction(87, 98), 120: Fraction(11, 196)}
    assert sum(chances.values()) == 1
    for size in range(1, 5):
        same = sum(p * Fraction(comb(k, size), comb(198, size)) for k, p in chances.items())
        assert (same == Fraction(1, 2**size)) == (size <= 3)
    later = [[LOST] * 2 + [LOST if (i + j) % 2 else WON for i in range(198)] for j in range(15)]
    seen: dict[int, set[Verdict]] = {}
    for k in chances:
        # Only the number of wins in each of the two later groups matters. This is every number.
        for even in range(max(0, k - 99), min(99, k) + 1):
            wins = (even, k - even)
            first = [LOST] * 2 + [LOST if i // 2 < wins[i % 2] else WON for i in range(198)]
            looks = played("1/100", 16, [first, *later])
            seen.setdefault(k, set()).add(looks[-1].verdict)
            if even == k // 2:
                assert standard("1/100", 16, [first, *later]) is OPEN
    assert seen == {78: {PASS}, 99: {OPEN}, 120: {BLOCK}}
    assert round(float(chances[78]), 4) == 0.0561


def test_a_random_order_does_not_repair_moments_that_hit_one_launch() -> None:
    """The new version always fails 2 of 40 cases, exactly the margin of 5 points.

    From round 2 on, 24 other cases fail in the first launch of each round, whichever version it is.
    So each version gets the bad moment with a chance of one half, but the loss of a round moves.
    """
    quiet = [LOST] * 2 + [BOTH] * 38
    old_first = [LOST] * 2 + [WON] * 24 + [BOTH] * 14
    new_first = [LOST] * 26 + [BOTH] * 14
    losses = [pairs.count(LOST) - pairs.count(WON) for pairs in (quiet, old_first, new_first)]
    assert losses[0] == 2 and sum(losses[1:]) == 2 * 2 and Fraction(2, 40) == Fraction(1, 20)
    ours, other = Counter[Verdict](), Counter[Verdict]()
    for order in product((old_first, new_first), repeat=5):
        ours[played("1/20", 6, [quiet, *order])[-1].verdict] += 1
        other[standard("1/20", 6, [quiet, *order])] += 1
    assert ours == {PASS: 1, BLOCK: 1, OPEN: 30} and Fraction(1, 32) > Fraction(1, 40)
    assert other == {PASS: 16, BLOCK: 16}


def test_rounds_in_which_both_versions_fail_everything_show_no_loss() -> None:
    """The new version always loses 6 of 100 cases, and the margin is 5 points.

    In each round both versions fail all cases with a chance of 15%. The mean loss stays above the
    margin, so PASS is wrong.
    """
    usual, down = [LOST] * 6 + [BOTH] * 94, [NEITHER] * 100
    chance = Fraction(3, 20)
    assert (1 - chance) * Fraction(6, 100) == Fraction(51, 1000)
    ours, other = Fraction(0), Fraction(0)
    for rounds in product((usual, down), repeat=6):
        bad = rounds.count(down)
        weight = chance**bad * (1 - chance) ** (6 - bad)
        ours += weight * (played("1/20", 6, rounds)[-1].verdict is PASS)
        other += weight * (standard("1/20", 6, rounds) is PASS)
    assert (round(float(ours), 4), round(float(other), 4)) == (0.1178, 0.0404)

    # With up to 40 rounds. The standard rule sees only the totals, so it is enough to know how many
    # of the rounds so far were bad.
    rule = SuiteRule(Fraction(1, 20), Fraction(1, 20), (Fraction(1, 4), Fraction(1, 2)), 100, 40, 0)
    open_, passed = {0: Fraction(1)}, Fraction(0)  # the chance of each number of bad rounds so far
    for t in range(1, 41):
        chances: dict[int, Fraction] = {}
        for bad, weight in open_.items():
            for more, part in ((0, 1 - chance), (1, chance)):
                chances[bad + more] = chances.get(bad + more, Fraction(0)) + weight * part
        open_ = {}
        for bad, weight in chances.items():
            losses = 6 * (t - bad)
            passing, blocking = wealth(losses, 100 * t - losses, 0, rule)
            if blocking < rule.threshold <= passing:
                passed += weight
            elif blocking < rule.threshold:
                open_[bad] = weight
    assert round(float(passed), 4) == 0.0543


def test_a_lost_result_can_end_a_wait() -> None:
    """The lost pair makes the PASS wealth smaller. But the launches now look alike."""
    ties = [[BOTH, BOTH]] * 5
    full = played("1/3", 6, [*ties, [WON, WON]])[-1]
    lost = played("1/3", 6, [*ties, [None, WON]])[-1]
    assert (full.verdict, full.pass_hold, lost.verdict) == (OPEN, "spread", PASS)
    assert float(lost.pass_wealth) < float(full.pass_wealth)


def test_waiting_can_change_which_side_is_first() -> None:
    """BLOCK reaches 40 in round 4 and has to wait. From round 7 on its lead is gone. PASS wins."""
    looks = played("8/25", 16, [[LOST] * 3] * 4 + [[WON] * 3] * 12)
    crossed = [(look.block_crossed, look.pass_crossed) for look in looks]
    assert crossed.index((True, False)) == 3
    assert [look.block_hold for look in looks[3:]] == ["round"] * 2 + ["spread"] + ["lead"] * 10
    assert looks[-1].verdict is PASS and looks[-1].round == 16


@pytest.mark.parametrize("both", [BOTH, NEITHER])
def test_agreeing_versions_can_still_have_to_wait(both: Pair) -> None:
    """PASS comes in round 6 if nothing moves, and later if both versions swing together."""
    assert played("1/10", 16, [[both] * 32] * 16)[-1].round == 6
    swinging = played("1/10", 16, [[BOTH] * 32, [NEITHER] * 32] * 8)
    assert [look.pass_hold for look in swinging[5:]] == ["spread", "spread", None]
    assert swinging[-1].verdict is PASS and swinging[-1].round == 8


def test_a_launch_of_errors_ends_the_campaign_only_above_the_tolerance() -> None:
    errors: list[Pair] = [None]
    assert played("1/2", 16, [errors] + [[BOTH]] * 15)[-1].verdict is PASS
    looks = played("1/2", 16, [errors, errors])
    assert [look.verdict for look in looks] == [OPEN, Verdict.ERROR]


def test_lost_wins_put_a_task_in_the_list_of_worse_tasks() -> None:
    """One of 100 tasks wins or loses each round with the same chance, and each win gets lost."""
    listed = [
        losses
        for losses in range(41)
        if per_task.warning([("t", losses, 0), *((f"{i}", 0, 0) for i in range(99))], 40).flagged
    ]
    assert listed == list(range(15, 41))
    assert round(sum(comb(40, losses) for losses in listed) / 2**40, 2) == 0.96
    # The verdict stays open, whichever rounds the losses are in.
    for order in (
        [[LOST], [None]] * 20,
        [[LOST]] * 20 + [[None]] * 20,
        [[None]] * 20 + [[LOST]] * 20,
    ):
        looks = played("1/100", 40, [[*pair, *[BOTH] * 99] for pair in order])
        assert looks[-1].verdict is OPEN and looks[-1].errored_pairs == 20

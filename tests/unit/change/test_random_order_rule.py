"""Record 0052: the random-order rule, its rule file and the replay of a campaign."""

from __future__ import annotations

import json
from collections.abc import Sequence
from copy import deepcopy
from fractions import Fraction
from pathlib import Path
from random import Random
from time import process_time
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from arci import case_history_replay
from arci import change_random_order as ro
from arci.change_case_history import build_rule as build_case_history_rule
from arci.change_interval import build_rule as build_interval_rule
from arci.change_random_order import (
    InvalidRandomOrderRule,
    RandomOrderDecision,
    RandomOrderLook,
    RandomOrderRule,
    RandomOrderState,
    build_rule,
)
from arci.importers import OutcomeError
from arci.outcomes import decide_interval
from arci.random_order_bets import Play
from arci.random_order_offers import TARGET, UNIT, IllegalBet, Pair
from arci.random_order_replay import (
    decide_random_order,
    invalid_random_order_decision,
    load_registered_rule,
)
from arci.schema import EXIT_CODES, Verdict
from arci.suite_schedule import arm_order
from arci.suite_stats import SuitePlanError, wealth_text
from tests.unit.change.test_case_history_rule import draw, places, random_laws, spellings
from tests.unit.change.test_interval_replay import GAIN, LOSS, TIE, Cell, Round, rule_file, write

SEED = "0123456789abcdef" * 4
MARGINS = ("1/1000", "1/50", "1/20", "1/10", "1/3", "7/10", "999/1000")
# The old and the new result of one case.
LOST, WON, BOTH, NEITHER = (1, 0), (0, 1), (1, 1), (0, 0)
FAIL_TIE: Cell = ("fail", "fail")
PASS, BLOCK, OPEN, ERROR = Verdict.PASS, Verdict.BLOCK, Verdict.INCONCLUSIVE, Verdict.ERROR


def rule_for(tasks: int, rounds: int, margin: str = "1/10", **options: Any) -> RandomOrderRule:
    names = [f"t{i:04d}" for i in range(tasks)]
    return build_rule("suite", names, rounds, margin=margin, **({"order_seed": SEED} | options))


def order_of(rule: RandomOrderRule) -> list[bool]:
    """Whether the old version runs first, for every round, as check-change orders its launches."""
    return [
        arm_order(rule.digest(), 0, r) == ("baseline", "candidate")
        for r in range(1, rule.max_rounds + 1)
    ]


def played(rule: RandomOrderRule, rounds: Sequence[Sequence[Pair]]) -> list[RandomOrderLook]:
    state = RandomOrderState(rule)
    return [state.advance(pairs) for pairs in rounds]


def balances(monkeypatch: pytest.MonkeyPatch, passing: int, blocking: int) -> None:
    """Every round ends with these two balances, whatever happened in it."""

    def advance(self: Play, old_first: bool, pairs: Sequence[Pair]) -> None:
        self.wealth = [passing, blocking]
        self.round += 1

    monkeypatch.setattr(Play, "advance", advance)


# --- the draw ------------------------------------------------------------------------


def test_every_campaign_draws_its_own_order() -> None:
    def rule(**options: Any) -> RandomOrderRule:
        return build_rule("suite", ["a", "b"], 40, margin="1/10", **options)

    first, second = rule(), rule()
    assert first.order_seed != second.order_seed and first.digest() != second.digest()
    # Two equal orders of 40 rounds have a chance of 1 in 2**40.
    assert order_of(first) != order_of(second)
    assert first.model_copy(update={"order_seed": second.order_seed}) == second
    # A given seed is kept, and then everything is the same again.
    for seed in (SEED, "0" * 64, first.order_seed):
        assert rule(order_seed=seed).order_seed == seed
        assert rule(order_seed=seed) == rule(order_seed=seed)
    assert rule(order_seed=first.order_seed).digest() == first.digest()
    assert order_of(rule(order_seed=first.order_seed)) == order_of(first)


def test_the_seed_is_drawn_when_the_rule_is_built(monkeypatch: pytest.MonkeyPatch) -> None:
    sizes: list[int] = []

    def token_hex(size: int) -> str:
        sizes.append(size)
        return "ab" * size

    monkeypatch.setattr(ro.secrets, "token_hex", token_hex)
    drawn = build_rule("suite", ["a"], 40, margin="1/10")
    assert drawn.order_seed == "ab" * 32 and sizes == [32]
    drawn.floors()
    drawn.check_plan()
    RandomOrderState(drawn).advance([BOTH])
    build_rule("suite", ["a"], 40, margin="1/10", order_seed=SEED)
    assert sizes == [32]


def test_the_rule_and_the_launches_use_the_same_order() -> None:
    rule = rule_for(3, 40)
    order = order_of(rule)
    assert [rule.old_first(r) for r in range(1, 41)] == order and set(order) == {True, False}
    looks = played(rule, [[LOST, WON, BOTH]] * 40)
    assert [look.old_first for look in looks] == order
    with pytest.raises(ValueError):
        rule.old_first(0)


def test_the_draw_is_a_fair_coin_for_every_round() -> None:
    """400 fixed seeds. The limits are four standard deviations of a fair coin."""
    orders = [order_of(rule_for(1, 40, order_seed=f"{i:064x}")) for i in range(400)]
    assert len({tuple(order) for order in orders}) == 400
    for at in range(40):
        assert abs(sum(order[at] for order in orders) - 200) <= 40
    # Each round is as often like the round before as not.
    for at in range(1, 40):
        assert abs(sum(order[at] == order[at - 1] for order in orders) - 200) <= 40


# --- the two balances ------------------------------------------------------------------


def six_digits(balance: int) -> str:
    return wealth_text(Fraction(balance, UNIT)) if balance else "0.00000e+00"


def test_a_look_shows_what_the_two_balances_say() -> None:
    rng = Random(52)
    verdicts: set[Verdict] = set()
    for _ in range(300):
        cases, cap = rng.randint(1, 12), rng.choice([6, 7, 9, 12, 16])
        rule = rule_for(cases, cap, rng.choice(MARGINS), order_seed=f"{rng.getrandbits(256):064x}")
        laws, errored = random_laws(rng, cases), rng.choice([0, 0, 0.01, 0.2])
        state, play = RandomOrderState(rule), Play(cases, cap, Fraction(rule.margin))
        order, verdict, errors = order_of(rule), OPEN, 0
        for t in range(1, cap + 1):
            pairs = draw(rng, laws, errored)
            look = state.advance(pairs)
            if verdict is OPEN:
                play.advance(order[t - 1], pairs)
                errors += pairs.count(None)
                if errors > rule.max_errored_pairs:
                    verdict = ERROR
                elif play.wealth[1] >= 40 * UNIT:
                    verdict = BLOCK
                elif play.wealth[0] >= 40 * UNIT:
                    verdict = PASS
            assert look == RandomOrderLook(
                round=t,
                old_first=order[t - 1],
                errored_pairs=errors,
                pass_wealth=six_digits(play.wealth[0]),
                block_wealth=six_digits(play.wealth[1]),
                verdict=verdict,
            )
            assert state.wealth("pass") == Fraction(play.wealth[0], UNIT)
            assert state.wealth("block") == Fraction(play.wealth[1], UNIT)
        verdicts.add(verdict)
    assert verdicts == set(Verdict)


def test_no_verdict_comes_before_round_6() -> None:
    assert ro.THRESHOLD * UNIT == TARGET and 2 ** (ro.FIRST_VERDICT - 1) < ro.THRESHOLD
    first: dict[Verdict, set[int]] = {PASS: set(), BLOCK: set()}
    for margin in ("1/20", "1/3", "1/2", "9/10"):
        for i in range(30):
            rule = rule_for(400 if i % 2 else 50, 6 + i, margin, order_seed=f"{i:064x}")
            for pair in (WON, BOTH, LOST):
                looks = played(rule, [[pair] * len(rule.tasks)] * rule.max_rounds)
                verdicts = [look.verdict for look in looks]
                assert verdicts[:5] == [OPEN] * 5
                if verdicts[-1] is not OPEN:
                    first[verdicts[-1]].add(verdicts.index(verdicts[-1]) + 1)
    assert min(first[PASS]) == 6 and min(first[BLOCK]) >= 6


def test_a_wealth_of_exactly_40_is_enough(monkeypatch: pytest.MonkeyPatch) -> None:
    ties: list[Pair] = [BOTH] * 4
    for passing, blocking, verdict in (
        (TARGET, 0, PASS),
        (TARGET - 1, 0, OPEN),
        (0, TARGET, BLOCK),
        (0, TARGET - 1, OPEN),
    ):
        balances(monkeypatch, passing, blocking)
        look = RandomOrderState(rule_for(4, 6)).advance(ties)
        assert look.verdict is verdict
        shown = "4.00000e+01" if verdict is not OPEN else "3.99999e+01"
        assert sorted((look.pass_wealth, look.block_wealth)) == ["0.00000e+00", shown]


def test_the_order_is_error_then_block_then_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    # Both sides at once does not come up in a real campaign, so the balances are set by hand.
    rule = rule_for(50, 6)
    assert rule.max_errored_pairs == 3
    for errored in (3, 4):
        rounds: list[list[Pair]] = [[None] * errored + [BOTH] * (50 - errored)]
        for passing, blocking in ((90, 41), (41, 90), (40, 40)):
            balances(monkeypatch, passing * UNIT, blocking * UNIT)
            assert played(rule, rounds)[-1].verdict is (ERROR if errored == 4 else BLOCK)
        for passing, blocking, verdict in ((41, 1, PASS), (1, 41, BLOCK), (1, 1, OPEN)):
            balances(monkeypatch, passing * UNIT, blocking * UNIT)
            assert played(rule, rounds)[-1].verdict is (ERROR if errored == 4 else verdict)


def test_errors_above_the_cap_end_the_campaign() -> None:
    rule = rule_for(50, 20)
    assert rule.max_errored_pairs == 10
    quiet: list[Pair] = [BOTH] * 50
    for errored in (10, 11):
        some: list[Pair] = [None] * errored + [BOTH] * (50 - errored)
        looks = played(rule, [some, *[quiet] * 19])
        assert looks[0].errored_pairs == errored
        assert looks[0].verdict is (ERROR if errored == 11 else OPEN)
        # One pair more than the cap is enough, also if it comes in the last round before PASS.
        assert looks[-1].verdict is (ERROR if errored == 11 else PASS)
    at = next(look.round for look in played(rule, [quiet] * 20) if look.verdict is PASS)
    late: list[list[Pair]] = [[None, *quiet[1:]]] * (at - 1)
    late.append([None] * (12 - at) + quiet[12 - at :])
    last = played(rule, late)[-1]
    assert (last.errored_pairs, last.verdict) == (11, ERROR)


def test_an_errored_pair_never_raises_a_wealth_of_its_round() -> None:
    rng = Random(3)
    lower = 0
    for i in range(40):
        cases = rng.randint(1, 8)
        laws = random_laws(rng, cases)
        rule = rule_for(cases, 9, rng.choice(MARGINS), order_seed=f"{i:064x}")
        state = RandomOrderState(rule)
        for _ in range(rng.randint(0, 5)):
            state.advance(draw(rng, laws, 0.02))
        pairs = draw(rng, laws)
        clean = deepcopy(state)
        clean.advance(pairs)
        if clean.errors == rule.max_errored_pairs or state.verdict is not OPEN:
            continue
        for at in range(cases):
            dirty = deepcopy(state)
            dirty.advance([*pairs[:at], None, *pairs[at + 1 :]])
            assert dirty.errors == clean.errors + 1
            assert dirty.wealth("pass") <= clean.wealth("pass")
            assert dirty.wealth("block") <= clean.wealth("block")
            lower += dirty.wealth("pass") < clean.wealth("pass")
    assert lower > 20


def test_the_first_decision_stands() -> None:
    rule = rule_for(8, 40)
    state = RandomOrderState(rule)
    looks = [state.advance([WON] * 8) for _ in range(12)]
    first = next(look for look in looks if look.verdict is not OPEN)
    assert first.verdict is PASS and 6 <= first.round < 12
    at, money = first.round, list(state.play.wealth)
    # Nothing is played any more, not even a round of losses or of errors.
    later = [state.advance([LOST] * 8) for _ in range(12, 26)]
    later += [state.advance([None] * 8) for _ in range(26, 40)]
    assert state.play.round == at and state.play.wealth == money and state.round == 40
    order = order_of(rule)
    for look in [*looks[at:], *later]:
        here = {"round": look.round, "old_first": order[look.round - 1]}
        assert look == first.model_copy(update=here)
    with pytest.raises(ValueError, match="more rounds than max_rounds"):
        state.advance([WON] * 8)
    # An ERROR stands in the same way.
    looks = played(rule_for(8, 6), [[None] * 8, *[[WON] * 8] * 5])
    assert {(look.verdict, look.errored_pairs, look.pass_wealth) for look in looks} == {
        (ERROR, 8, looks[0].pass_wealth)
    }


@pytest.mark.parametrize("decided", [False, True])
def test_a_round_that_does_not_fit_is_refused(decided: bool) -> None:
    rule = rule_for(2, 6)
    before: list[list[Pair]] = [[None, None]] if decided else [[BOTH, LOST]]
    state = RandomOrderState(rule)
    looks = [state.advance(pairs) for pairs in before]
    assert (looks[-1].verdict is ERROR) == decided
    bad: list[Any] = [
        [BOTH],
        [BOTH] * 3,
        [BOTH, (0, 2)],
        [BOTH, (-1, 0)],
        [BOTH, (True, False)],
        [BOTH, (1.0, 0)],
        [BOTH, (1, 0, 0)],
        [BOTH, (1,)],
        [BOTH, [1, 0]],
        [BOTH, "10"],
        [BOTH, 0],
    ]
    for pairs in bad:
        with pytest.raises(ValueError):
            state.advance(pairs)
    # A refused round leaves no trace.
    ties: list[Pair] = [BOTH, BOTH]
    rest: list[list[Pair]] = [[BOTH, None], *[ties] * 4]
    assert [*looks, *(state.advance(pairs) for pairs in rest)] == played(rule, [*before, *rest])
    with pytest.raises(ValueError, match="more rounds than max_rounds"):
        state.advance([BOTH] * 2)


def test_every_prefix_equals_the_whole_campaign() -> None:
    rng = Random(9)
    for i in range(6):
        cases = rng.randint(2, 30)
        rule = rule_for(cases, 14, rng.choice(("1/20", "1/10")), order_seed=f"{i:064x}")
        laws = random_laws(rng, cases)
        rounds = [draw(rng, laws, 0.01) for _ in range(14)]
        whole = played(rule, rounds)
        for k in range(1, 15):
            assert played(rule, rounds[:k]) == whole[:k]


# --- the plan --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("cases", "rounds", "margin"),
    [(12, 40, "1/10"), (12, 20, "1/20"), (1, 40, "1/5"), (400, 6, "1/3"), (4, 6, "9/10")],
)
def test_the_plan_numbers_are_those_of_campaigns_that_never_vary(
    cases: int, rounds: int, margin: str
) -> None:
    names = ("all_lost_block_round", "never_differs_pass_round", "all_won_pass_round")
    found: set[tuple[int | None, ...]] = set()
    for i in range(12):
        rule = rule_for(cases, rounds, margin, order_seed=f"{i:064x}")
        floors = rule.floors()
        assert set(floors) == set(names) and accepted(rule)
        for pair, name, verdict in (
            (LOST, names[0], BLOCK),
            (BOTH, names[1], PASS),
            (NEITHER, names[1], PASS),
            (WON, names[2], PASS),
        ):
            looks = played(rule, [[pair] * cases] * rounds)
            first = next((look for look in looks if look.verdict is not OPEN), None)
            expected = first.round if first and first.verdict is verdict else None
            assert floors[name] == expected, name
        found.add(tuple(floors[name] for name in names))
    if (cases, rounds) == (12, 40):
        assert len(found) > 1  # they belong to the order of this rule


def test_a_verdict_can_come_before_the_numbers_of_the_plan() -> None:
    """So the plan must not call them the earliest rounds. The bets depend on the results."""
    for i in range(20):
        rule = rule_for(20, 40, "1/10", order_seed=f"{i:064x}")
        block = rule.floors()["all_lost_block_round"]
        looks = played(rule, [[LOST] * 10 + [BOTH] * 10] * 40)
        end = next(look.round for look in looks if look.verdict is BLOCK)
        if block is not None and end < block:
            return
    pytest.fail("no BLOCK before the round in the plan")


def test_a_plan_that_cannot_reach_pass_with_ties_is_refused(tmp_path: Path) -> None:
    rule = rule_for(12, 6, "1/20")
    assert rule.floors()["never_differs_pass_round"] is None
    with pytest.raises(SuitePlanError, match="never differs"):
        rule.check_plan()
    path = rule_file(tmp_path / "rule.yaml", rule.rule_fields())
    with pytest.raises(InvalidRandomOrderRule, match="never differs"):
        load_registered_rule(path)
    more = rule_for(12, 12, "1/20")
    more.check_plan()
    assert load_registered_rule(rule_file(path, more.rule_fields())) == more
    # That BLOCK cannot be reached is no reason to refuse.
    block = rule_for(1, 40, "999/1000")
    assert block.floors()["all_lost_block_round"] is None
    block.check_plan()


def accepted(rule: RandomOrderRule) -> bool:
    try:
        rule.check_plan()
    except SuitePlanError:
        return False
    return True


def test_the_plan_check_does_not_look_at_the_drawn_order() -> None:
    """Whoever draws again until a plan is taken would pick the order.

    With 16 tasks and 10 rounds, PASS is in reach with some orders and out of reach with others at
    these margins. The answer has to be the same for all of them.
    """
    answers: list[bool] = []
    mixed = 0
    for thousandths in range(28, 42):
        margin = str(Fraction(thousandths, 1000))
        rules = [rule_for(16, 10, margin, order_seed=f"{i:064x}") for i in range(40)]
        ends = [
            next((x.round for x in played(rule, [[BOTH] * 16] * 10) if x.verdict is PASS), None)
            for rule in rules
        ]
        mixed += None in ends and len(set(ends)) > 1
        (answer,) = {accepted(rule) for rule in rules}
        answers.append(answer)
        # The printed numbers never show a round for PASS next to a refusal.
        for rule, end in zip(rules, ends, strict=True):
            assert rule.floors()["never_differs_pass_round"] == (end if answer else None)
    assert mixed >= 2 and answers == sorted(answers) and set(answers) == {False, True}
    # Both fixed orders have to reach PASS: one by one, and two by two.
    for tasks, rounds, margin in ((10, 10, "27/500"), (16, 20, "13/1000"), (20, 20, "1/100")):
        ends = list[int | None]()
        for order in ((True, False), (True, True, False, False)):
            play, end = Play(tasks, rounds, Fraction(margin)), None
            while end is None and play.round < rounds:
                play.advance(order[play.round % len(order)], [BOTH] * tasks)
                end = play.round if play.wealth[0] >= TARGET else None
            ends.append(end)
        assert ends == [rounds, None] and not accepted(rule_for(tasks, rounds, margin))


def test_very_small_margins() -> None:
    # With 400 tasks this rule takes a margin of 1/1000. The standard rule could not reach PASS.
    for margin, one, many in (
        ("1/9999999", False, False),
        ("1/1000", False, True),
        ("1/5", True, True),
    ):
        assert (accepted(rule_for(1, 40, margin)), accepted(rule_for(400, 40, margin))) == (
            one,
            many,
        )
    # A margin that is refused can still be played.
    looks = played(rule_for(3, 40, "1/9999999"), [[LOST, BOTH, BOTH]] * 40)
    assert looks[-1].verdict is BLOCK
    looks = played(rule_for(3, 40, "1/9999999"), [[WON, BOTH, BOTH]] * 40)
    assert looks[-1].verdict is PASS


def test_the_largest_plan_is_fast() -> None:
    rng = Random(1)
    start = process_time()
    rule = rule_for(400, 40, "99991/1000003")
    rule.check_plan()
    rule.floors()
    # The loss is as large as the margin, so the campaign stays open to the end.
    rounds = [draw(rng, [(0.55, 0.45)] * 400) for _ in range(40)]
    for k in range(1, 41):  # check-change plays all rounds so far after every round
        looks = played(rule, rounds[:k])
        assert looks[-1].verdict is OPEN
    assert process_time() - start < 20  # about 1 second on a slow machine


# --- the rule and its file ---------------------------------------------------------


def test_build_rule_fixes_every_field() -> None:
    rule = build_rule(
        "suite", ["b", "a"], 40, margin="1/20", score="s", pass_at_least="1/2", order_seed=SEED
    )
    assert rule.rule_fields() == dict(
        schema_version="arci-change/10",
        suite_id="suite",
        tasks=["a", "b"],
        alpha="1/20",
        margin="1/20",
        order_seed=SEED,
        first_verdict_round=6,
        max_rounds=40,
        max_errored_pairs=1,
        score="s",
        pass_at_least="1/2",
        cluster="none",
        fixed_before_runs=True,
    )
    assert {"score", "pass_at_least"}.isdisjoint(rule_for(2, 40).rule_fields())


def test_the_limits_of_a_plan() -> None:
    for tasks, rounds, errored in ((400, 40, 160), (400, 6, 24), (1, 6, 1), (1, 40, 1)):
        rule = rule_for(tasks, rounds)
        assert (len(rule.tasks), rule.max_rounds) == (tasks, rounds)
        assert rule.max_errored_pairs == errored
        assert len(played(rule, [[BOTH] * tasks])) == 1


@pytest.mark.parametrize(
    ("tasks", "rounds", "margin", "message"),
    [
        (12, 0, "1/10", "--max-rounds must be between 6 and 40"),
        (12, 5, "1/10", "--max-rounds must be between 6 and 40"),
        (12, 41, "1/10", "--max-rounds must be between 6 and 40"),
        (12, True, "1/10", "--max-rounds must be between 6 and 40"),
        (12, 6.0, "1/10", "--max-rounds must be between 6 and 40"),
        (0, 40, "1/10", "tasks must be a non-empty list"),
        (401, 6, "1/10", "this rule takes at most 400 tasks, and there are 401"),
        (2501, 40, "1/10", "this rule takes at most 400 tasks, and there are 2501"),
        (12, 40, "0", "margin: expected a positive rational n/d"),
        (12, 40, "0/1", "margin: expected a positive rational n/d"),
        (12, 40, "1", "margin: expected a positive rational n/d"),
        (12, 40, "1/1", "margin must be in"),
        (12, 40, "3/2", "margin must be in"),
        (12, 40, "-1/10", "margin: expected a positive rational n/d"),
        (12, 40, "2/20", "margin: rational must be in lowest terms"),
        (12, 40, "0.1", "margin: expected a positive rational n/d"),
        (12, 40, "1/99999999", "margin: expected a positive rational n/d"),
    ],
)
def test_build_rule_refuses(tasks: int, rounds: int, margin: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        rule_for(tasks, rounds, margin)


BAD_SEEDS = ("", "0" * 63, "0" * 65, "A" * 64, "g" * 64, "0" * 64 + "\n", " " + "0" * 63)


@pytest.mark.parametrize("seed", BAD_SEEDS)
def test_a_wrong_seed_is_refused(tmp_path: Path, seed: str) -> None:
    message = "order_seed: must be 64 lower-case hex digits, as text"
    with pytest.raises(ValueError, match=message):
        rule_for(12, 40, order_seed=seed)
    path = rule_file(tmp_path / "rule.yaml", rule_for(12, 40).rule_fields() | {"order_seed": seed})
    with pytest.raises(InvalidRandomOrderRule, match=message):
        load_registered_rule(path)


def test_a_rule_file_loads_to_the_registered_rule(tmp_path: Path) -> None:
    path = tmp_path / "rule.yaml"
    for rule in (
        rule_for(12, 40),
        rule_for(20, 9, "1/9", score="s", pass_at_least="-1/2"),
        rule_for(400, 40),
        build_rule("suite", ["a", "b", "c"], 40, margin="1/3"),
        # YAML reads digits without quotes as a number.
        *(rule_for(3, 40, "1/3", order_seed=seed) for seed in ("0" * 64, "12345678" * 8)),
        *(rule_for(3, 40, "1/3", order_seed=seed) for seed in ("1e" + "5" * 62, "0" * 63 + "e")),
    ):
        loaded = load_registered_rule(rule_file(path, rule.rule_fields()))
        assert loaded == rule and isinstance(loaded, RandomOrderRule)
        assert loaded.digest() == rule.digest() and order_of(loaded) == order_of(rule)
        reordered = dict(reversed(list(rule.rule_fields().items())))
        assert load_registered_rule(rule_file(path, reordered)) == rule
        path.write_bytes(b"\xef\xbb\xbf" + path.read_bytes())
        assert load_registered_rule(path) == rule
    # Digits that somebody wrote without quotes are refused, and not guessed.
    text = rule_file(path, rule_for(3, 40, "1/3", order_seed="1" * 64).rule_fields()).read_text()
    path.write_text(text.replace("'" + "1" * 64 + "'", "1" * 64))
    assert text != path.read_text()
    with pytest.raises(InvalidRandomOrderRule, match="order_seed: must be 64"):
        load_registered_rule(path)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"max_errored_pairs": 4}, "max_errored_pairs must be 5 for 12 tasks and 40 rounds"),
        ({"max_errored_pairs": 6}, "max_errored_pairs must be 5"),
        ({"max_errored_pairs": 5.0}, "max_errored_pairs"),
        ({"max_rounds": 41}, "max_rounds"),
        ({"max_rounds": 5, "max_errored_pairs": 1}, "max_rounds"),
        ({"max_rounds": 0}, "max_rounds"),
        ({"max_rounds": 40.0}, "max_rounds"),
        ({"max_rounds": 30}, "max_errored_pairs must be 4"),
        ({"alpha": "1/10"}, "alpha"),
        ({"margin": "0"}, "margin: expected a positive rational n/d"),
        ({"margin": "1/1"}, "margin must be in"),
        ({"margin": "2/20"}, "margin: rational must be in lowest terms"),
        ({"margin": 0.1}, "margin"),
        ({"order_seed": 5}, "order_seed: must be 64 lower-case hex digits"),
        ({"order_seed": True}, "order_seed: must be 64 lower-case hex digits"),
        ({"order_seed": None}, "order_seed must not be null"),
        ({"order_seed": [SEED]}, "order_seed: must be 64 lower-case hex digits"),
        ({"first_verdict_round": 5}, "first_verdict_round"),
        ({"first_verdict_round": 7}, "first_verdict_round"),
        ({"first_verdict_round": True}, "first_verdict_round: must be a whole number"),
        ({"first_verdict_round": 6.0}, "first_verdict_round: must be a whole number"),
        ({"first_verdict_round": "6"}, "first_verdict_round: must be a whole number"),
        ({"cluster": "round"}, "cluster"),
        ({"fixed_before_runs": False}, "fixed_before_runs"),
        ({"fixed_before_runs": 1}, "fixed_before_runs"),
        ({"pass_at_least": "2/4"}, "pass_at_least must be in lowest terms"),
        ({"score": None}, "score must not be null"),
        ({"tasks": ["a", "a"]}, "tasks must be unique"),
        ({"tasks": []}, "tasks"),
        ({"suite_id": "no spaces"}, "suite_id"),
        ({"floor": "1/2"}, "unknown rule fields: floor"),
        (  # the fields of the case-history rule
            {"shares": ["1/4", "3/4"], "smallest_factors": ["3/10", "1/20"]},
            "unknown rule fields: shares, smallest_factors",
        ),
    ],
)
def test_a_changed_rule_file_is_refused(
    tmp_path: Path, change: dict[str, Any], message: str
) -> None:
    path = rule_file(tmp_path / "rule.yaml", rule_for(12, 40).rule_fields() | change)
    with pytest.raises(InvalidRandomOrderRule) as caught:
        load_registered_rule(path)
    assert caught.value.reason.startswith("the rule file is not a valid arci-change/10 rule: ")
    assert message in caught.value.reason


def test_a_rule_file_with_401_tasks_is_refused(tmp_path: Path) -> None:
    fields = rule_for(400, 40).rule_fields()
    path = rule_file(tmp_path / "rule.yaml", fields)
    assert load_registered_rule(path).tasks == tuple(fields["tasks"])
    rule_file(path, fields | {"tasks": [*fields["tasks"], "x"], "max_errored_pairs": 161})
    with pytest.raises(InvalidRandomOrderRule, match="at most 400 tasks, and there are 401"):
        load_registered_rule(path)


def test_a_rule_file_needs_every_field(tmp_path: Path) -> None:
    fields = rule_for(12, 40).rule_fields()
    assert "order_seed" in fields
    for name in fields:
        rest = {key: value for key, value in fields.items() if key != name}
        kind = OutcomeError if name == "schema_version" else InvalidRandomOrderRule
        with pytest.raises(kind, match=name):
            load_registered_rule(rule_file(tmp_path / "rule.yaml", rest))
    path = tmp_path / "twice.yaml"
    path.write_text(yaml.safe_dump(fields) + f"order_seed: '{SEED}'\n")
    with pytest.raises(OutcomeError, match="duplicate key: order_seed"):
        load_registered_rule(path)


def test_the_name_of_the_format_counts_and_not_its_spelling(tmp_path: Path) -> None:
    rule, path = rule_for(12, 40), tmp_path / "rule.yaml"
    plain = rule_file(path, rule.rule_fields()).read_text()
    assert plain.count("arci-change/10") == 1
    for spelling in (
        "'arci-change/10'",
        '"arci-change\\/10"',
        r'"\x61rci-change/10"',
        r'"arci-change/1\x30"',
        '"arci-change\\/10"  # arci-change/10',
    ):
        path.write_text(plain.replace("arci-change/10", spelling))
        assert load_registered_rule(path) == rule, spelling
        path.write_text(path.read_text().replace("max_rounds: 40", "max_rounds: 41"))
        with pytest.raises(InvalidRandomOrderRule, match=r"a valid arci-change/10 rule: max_ro"):
            load_registered_rule(path)
    # Another format stays with its own loader, also if this name stands in a comment.
    for other in ("arci-outcomes/1", "arci-change/9", "arci-change/1", "arci-change/100"):
        path.write_text(plain.replace("arci-change/10", f"{other}  # arci-change/10"))
        with pytest.raises(OutcomeError) as caught:
            load_registered_rule(path)
        assert not isinstance(caught.value, InvalidRandomOrderRule), other


def test_a_number_that_only_rounds_to_6_is_refused(tmp_path: Path) -> None:
    path = rule_file(tmp_path / "rule.yaml", rule_for(12, 40).rule_fields())
    text = path.read_text()
    path.write_text(text.replace("verdict_round: 6", "verdict_round: 6.0000000000000001"))
    assert text != path.read_text()
    with pytest.raises(InvalidRandomOrderRule, match="first_verdict_round: must be a whole number"):
        load_registered_rule(path)


def test_the_other_rules_load_as_before(tmp_path: Path) -> None:
    path = tmp_path / "rule.yaml"
    tasks = [f"t{i}" for i in range(12)]
    outcomes: dict[str, Any] = dict(
        schema_version="arci-outcomes/1", suite_id="suite", tasks=tasks, fixed_before_runs=True
    )
    change = outcomes | {"schema_version": "arci-change/2"}
    good = (
        build_case_history_rule("suite", tasks, 40, margin="1/10").rule_fields(),
        build_interval_rule("suite", tasks, 40).rule_fields(),
        outcomes,
    )
    for fields in good:
        rule_file(path, fields)
        assert load_registered_rule(path) == case_history_replay.load_registered_rule(path)
    texts = [rule_file(path, {**fields, "max_rounds": 0}).read_text() for fields in (*good, change)]
    for text in (*texts, "", "[]", "a: [", "arci-change/10", "schema_version: arci-change/11"):
        path.write_text(text)
        with pytest.raises(OutcomeError) as new:
            load_registered_rule(path)
        with pytest.raises(OutcomeError) as old:
            case_history_replay.load_registered_rule(path)
        assert (type(new.value), new.value.reason) == (type(old.value), old.value.reason), text
    with pytest.raises(OutcomeError) as new:
        load_registered_rule(tmp_path / "absent.yaml")
    assert "absent.yaml" in new.value.reason


def test_the_rule_file_is_read_once(tmp_path: Path) -> None:
    path, reads = tmp_path / "rule.yaml", list[Path]()

    def read(path: Path) -> bytes:
        reads.append(path)
        return path.read_bytes()

    case_history = build_case_history_rule("suite", ["a", "b", "c"], 40, margin="1/3")
    for rule in (rule_for(12, 40), case_history):
        reads.clear()
        rule_file(path, rule.rule_fields())
        assert load_registered_rule(path, read=read) == rule and reads == [path]


# --- replay ------------------------------------------------------------------------


def uniform(rule: RandomOrderRule, cell: Cell, **changes: Cell) -> Round:
    return dict.fromkeys(rule.tasks, cell) | changes


def replay(
    rule: RandomOrderRule, folder: Path, rounds: Sequence[Round], **options: Any
) -> RandomOrderDecision:
    baseline, candidate = write(folder, rounds)
    return decide_random_order(rule, baseline, candidate, **options)


def pairs_of(rule: RandomOrderRule, cells: Round) -> list[Pair]:
    """The results of one round, written out independently of src."""
    values = {LOSS: LOST, GAIN: WON, TIE: BOTH, FAIL_TIE: NEITHER}
    return [values.get(cells[task]) for task in rule.tasks]


def save(path: Path, decision: RandomOrderDecision) -> Path:
    path.write_text(decision.model_dump_json(indent=2) + "\n")
    return path


def resealed(decision: RandomOrderDecision, **changes: Any) -> RandomOrderDecision:
    fields = {name: getattr(decision, name) for name in RandomOrderDecision.model_fields}
    del fields["record_sha256"]
    return RandomOrderDecision.create(**(fields | changes))


def refused(decision: RandomOrderDecision, rule: RandomOrderRule) -> bool:
    """The sealed ERROR record of a refused replay: the rule and nothing inferred."""
    assert decision.validate_seal() and decision.exit_code == 3
    assert decision.rule == rule and decision.rule_sha256 == rule.digest()
    assert decision.history == () and decision.tasks == () and decision.inputs == ()
    return decision.verdict is ERROR and len(decision.reasons) == 1


def test_each_verdict_is_replayed(tmp_path: Path) -> None:
    rule = rule_for(50, 14)
    ties, losses = uniform(rule, TIE), uniform(rule, LOSS)
    near = uniform(rule, TIE, **dict.fromkeys(rule.tasks[:5], LOSS))
    broken = uniform(rule, TIE, t0000=("error", "pass"), t0001=("pass", None))
    cases: list[tuple[str, list[Round], Verdict, int]] = [
        ("pass", [ties] * 9, PASS, 7),
        ("block", [losses] * 9, BLOCK, 8),
        ("early", [ties] * 5, OPEN, 5),
        ("cap", [near] * 14, OPEN, 14),
        ("error", [broken] * 5, ERROR, 4),
    ]
    for name, rounds, verdict, last in cases:
        decision = replay(rule, tmp_path / name, rounds)
        assert decision.validate_seal() and decision.schema_version == "arci-change-decision/10"
        looks = tuple(played(rule, [pairs_of(rule, cells) for cells in rounds[:last]]))
        assert decision.history == looks and looks[-1].verdict is verdict, name
        assert [look.old_first for look in decision.history] == order_of(rule)[:last]
        assert (decision.verdict, decision.exit_code) == (verdict, EXIT_CODES[verdict])
        assert (decision.rounds_supplied, decision.last_round_evaluated) == (len(rounds), last)
        assert decision.rounds_registered == 14 and len(decision.round_digests) == len(rounds)
        assert decision.stopped_at_round == (0 if verdict is ERROR else last)
        assert decision.reasons == looks[-1].reasons(rule)
        assert [task.task_id for task in decision.tasks] == list(rule.tasks)
        assert all(task.pairs == last for task in decision.tasks)
        assert RandomOrderDecision.model_validate_json(decision.model_dump_json()) == decision


def random_campaign(rule: RandomOrderRule, rounds: int, seed: int) -> list[Round]:
    rng = Random(seed)
    laws = random_laws(rng, len(rule.tasks))
    cells: dict[Pair, tuple[Cell, ...]] = {
        LOST: (LOSS,),
        BOTH: (TIE,),
        NEITHER: (FAIL_TIE,),
        WON: (GAIN,),
        None: ((None, "pass"), ("error", "fail"), ("pass", "error"), (None, None)),
    }
    return [
        {
            task: rng.choice(cells[pair])
            for task, pair in zip(rule.tasks, draw(rng, laws, 0.01), strict=True)
        }
        for _ in range(rounds)
    ]


def test_replay_is_the_same_record_apart_from_seal_and_paths(tmp_path: Path) -> None:
    def content(decision: RandomOrderDecision) -> dict[str, Any]:
        raw = json.loads(decision.model_dump_json(exclude={"record_sha256"}))
        for item in raw["inputs"]:
            del item["path"]
        return raw

    for seed in range(6):
        rule = rule_for(12, 40, order_seed=f"{seed:064x}")
        rounds = random_campaign(rule, 9, seed)
        here = replay(rule, tmp_path / f"a{seed}", rounds)
        there = replay(rule, tmp_path / f"b{seed}", rounds)
        assert here.record_sha256 != there.record_sha256 and content(here) == content(there)
        looks = played(rule, [pairs_of(rule, cells) for cells in rounds])
        assert list(here.history) == looks[: here.last_round_evaluated]


def test_round_by_round_gives_the_same_inference_as_all_rounds(tmp_path: Path) -> None:
    rule = rule_for(12, 40, "1/7")
    rounds = [uniform(rule, TIE, t0001=LOSS, t0002=GAIN), uniform(rule, TIE, t0001=LOSS)] * 10
    baseline, candidate = write(tmp_path, rounds)
    whole = decide_random_order(rule, baseline, candidate)
    assert whole.verdict is PASS and 6 < whole.last_round_evaluated < 20
    previous: RandomOrderDecision | None = None
    for k in range(1, 21):
        path = save(tmp_path / "previous.json", previous) if previous else None
        decision = decide_random_order(rule, baseline[:k], candidate[:k], previous=path)
        assert decision.previous_sha256 == (previous.record_sha256 if previous else None)
        assert decision.history == whole.history[:k]
        previous = decision
    assert previous is not None
    assert (previous.tasks, previous.round_digests) == (whole.tasks, whole.round_digests)


def test_a_changed_predecessor_is_refused(tmp_path: Path) -> None:
    rule, other = rule_for(12, 40), rule_for(12, 40, order_seed="f" * 64)
    rounds = [uniform(rule, TIE, t0001=LOSS), uniform(rule, TIE, t0002=GAIN), uniform(rule, TIE)]
    b, c = write(tmp_path / "runs", rounds)
    good = decide_random_order(rule, b[:2], c[:2])
    path = save(tmp_path / "good.json", good)
    decision = decide_random_order(rule, b, c, previous=path)
    assert decision.previous_sha256 == good.record_sha256

    first, second = good.history
    wealth = (first, second.model_copy(update={"pass_wealth": second.block_wealth}))
    ab, ac = write(tmp_path / "alt", [uniform(rule, TIE, t0003=LOSS), rounds[1]])
    broken = dict.fromkeys(rule.tasks[:6], ("error", "pass"))
    eb, ec = write(tmp_path / "error", [uniform(rule, TIE) | broken])
    error = decide_random_order(rule, eb, ec)
    assert error.verdict is ERROR and error.last_round_evaluated == 1
    interval = decide_interval(build_interval_rule("suite", rule.tasks, 40), b[:2], c[:2])
    bad: dict[str, tuple[RandomOrderDecision | str, list[Path], list[Path]]] = {
        "another order": (decide_random_order(other, b[:2], c[:2]), b, c),
        "rule": (resealed(good, rule=other, rule_sha256=other.digest()), b, c),
        "rule alone": (resealed(good, rule=other), b, c),
        "no rule": (resealed(good, rule=None, rule_sha256=None), b, c),
        "digest": (resealed(good, rule_sha256=other.digest()), b, c),
        "wealth": (resealed(good, history=wealth), b, c),
        "history": (resealed(good, history=(first,)), b, c),
        "verdict": (resealed(good, verdict=PASS, exit_code=0), b, c),
        "exit code": (resealed(good, exit_code=0), b, c),
        "reasons": (resealed(good, reasons=("other",)), b, c),
        "stopped": (resealed(good, stopped_at_round=1), b, c),
        "evaluated": (resealed(good, last_round_evaluated=1), b, c),
        "registered": (resealed(good, rounds_registered=39), b, c),
        "supplied": (resealed(good, rounds_supplied=0), b, c),
        "tasks": (resealed(good, tasks=good.tasks[:-1]), b, c),
        "round digests": (resealed(good, round_digests=good.round_digests[::-1]), b, c),
        "inputs": (resealed(good, inputs=good.inputs[:1]), b, c),
        "seal": (good.model_copy(update={"record_sha256": "0" * 64}), b, c),
        "other results": (good, ab + b[2:], ac + c[2:]),
        "longer than the prefix": (good, b[:1], c[:1]),
        "an ERROR": (error, eb, ec),
        "not JSON": ("{", b, c),
        "an interval decision": (interval.model_dump_json(), b, c),
    }
    for name, (record, baseline, candidate) in bad.items():
        path = tmp_path / "bad.json"
        if isinstance(record, str):
            path.write_text(record)
        else:
            save(path, record)
        decision = decide_random_order(rule, baseline, candidate, previous=path)
        assert refused(decision, rule), name
        assert decision.reasons == (
            "the previous decision is not a usable decision of this rule: it must be the "
            "unchanged decision of an earlier round of this campaign",
        ), name


def test_every_field_of_an_earlier_look_is_checked(tmp_path: Path) -> None:
    rule = rule_for(50, 40)
    b, c = write(tmp_path / "runs", [uniform(rule, TIE)] * 7)
    good = decide_random_order(rule, b[:5], c[:5])
    last = good.history[-1]
    others: dict[str, Any] = dict(
        round=6,
        old_first=not last.old_first,
        errored_pairs=1,
        pass_wealth=last.block_wealth,
        block_wealth=last.pass_wealth,
        verdict=PASS,
    )
    assert set(others) == set(RandomOrderLook.model_fields)
    path = save(tmp_path / "previous.json", good)
    decision = decide_random_order(rule, b, c, previous=path)
    assert decision.verdict is PASS and decision.previous_sha256 == good.record_sha256
    for name, value in others.items():
        look = last.model_copy(update={name: value})
        assert look != last, name
        changed = good.model_copy(update={"history": (*good.history[:-1], look)})
        # Without a new seal the seal does not fit, and with one the numbers do not.
        assert not changed.validate_seal(), name
        for record in (changed, resealed(good, history=changed.history)):
            save(path, record)
            assert refused(decide_random_order(rule, b, c, previous=path), rule), name
        fields = last.model_dump(mode="json", exclude={name})
        with pytest.raises(ValidationError, match=name):
            RandomOrderLook.model_validate(fields)


def another(value: Any) -> Any:
    """A value of the same JSON type, or a text instead of null."""
    if isinstance(value, bool):
        return not value
    if isinstance(value, int):
        return value + 1
    return "0" * 64 if value in (None, "1" * 64) else "1" * 64


def test_every_changed_value_of_a_predecessor_breaks_its_seal(tmp_path: Path) -> None:
    rule = rule_for(2, 40, "1/2")
    b, c = write(tmp_path / "runs", [uniform(rule, TIE)] * 2)
    text = decide_random_order(rule, b[:1], c[:1]).model_dump_json()
    path, tried = tmp_path / "previous.json", set[str]()
    for place, value in places(json.loads(text)):
        record = json.loads(text)
        item = record
        for key in place[:-1]:
            item = item[key]
        item[place[-1]] = another(value)
        path.write_text(json.dumps(record))
        assert refused(decide_random_order(rule, b, c, previous=path), rule), place
        tried.add(str(place[0]))
    assert tried == set(RandomOrderDecision.model_fields)
    path.write_text(text)
    assert decide_random_order(rule, b, c, previous=path).previous_sha256


def test_a_predecessor_with_another_json_type_is_refused(tmp_path: Path) -> None:
    rule = rule_for(2, 40, "1/2")
    b, c = write(tmp_path / "runs", [uniform(rule, TIE)] * 2)
    text = decide_random_order(rule, b[:1], c[:1]).model_dump_json()
    path, tried = tmp_path / "previous.json", set[str]()
    for place, value in places(json.loads(text)):
        for other in spellings(value):
            record = json.loads(text)
            item = record
            for key in place[:-1]:
                item = item[key]
            item[place[-1]] = other
            path.write_text(json.dumps(record))
            assert refused(decide_random_order(rule, b, c, previous=path), rule), (place, other)
            tried.add(str([key for key in place if isinstance(key, str)][-1]))
    assert {"normalisation", "exit_code", "first_verdict_round", "old_first", "pairs"} <= tried
    path.write_text(text)
    assert decide_random_order(rule, b, c, previous=path).previous_sha256


def test_a_predecessor_that_cannot_be_read(tmp_path: Path) -> None:
    rule = rule_for(50, 40)
    b, c = write(tmp_path / "runs", [uniform(rule, TIE)] * 2)
    path = tmp_path / "missing.json"
    decision = decide_random_order(rule, b, c, previous=path)
    assert refused(decision, rule)
    (reason,) = decision.reasons
    assert reason.startswith("the previous decision cannot be read: ") and path.name in reason


def test_malformed_results_give_an_error_record(tmp_path: Path) -> None:
    rule = rule_for(12, 7)
    b, c = write(tmp_path / "runs", [uniform(rule, TIE)] * 8)
    stranger = tmp_path / "stranger.csv"
    stranger.write_text("round,task_id,outcome\n1,other,pass\n")
    for baseline, candidate in (
        (b[:2], c[:1]),
        (b[1:2], c[1:2]),
        (b, c),
        ([], []),
        ([stranger], c[:1]),
        ([tmp_path / "absent.csv"], c[:1]),
    ):
        assert refused(decide_random_order(rule, baseline, candidate), rule)
    decision = invalid_random_order_decision("the reason")
    assert decision.validate_seal() and decision.rule is None
    assert ro.render_replay(decision) == "VERDICT: ERROR (exit 3)\nthe reason"


def test_a_bet_that_must_not_be_paid_gives_no_verdict(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rule = rule_for(4, 6)
    state, honest = RandomOrderState(rule), Play.advance
    before = state.advance([None, BOTH, BOTH, BOTH])

    def illegal(self: Play, old_first: bool, pairs: Sequence[Pair]) -> None:
        if self.round:
            raise IllegalBet("this bet must not be paid")
        honest(self, old_first, pairs)

    monkeypatch.setattr(Play, "advance", illegal)
    with pytest.raises(IllegalBet):
        state.advance([None] * 4)
    assert (state.round, state.errors, state.verdict) == (1, 1, OPEN)
    assert before.errored_pairs == 1
    decision = replay(rule, tmp_path, [uniform(rule, TIE)] * 2)
    assert refused(decision, rule) and decision.reasons == ("this bet must not be paid",)


# --- text --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("cell", "verdict", "sentence"),
    [
        (
            TIE,
            "PASS (exit 0)",
            "PASS: on these 50 tasks the new version is not worse than the old one by more than "
            "the allowed loss of 1/10, 10 points. It does not say the new version is better.",
        ),
        (
            LOSS,
            "BLOCK (exit 1)",
            "BLOCK: on these 50 tasks the new version is worse than the old one by more than the "
            "allowed loss of 1/10, 10 points.",
        ),
    ],
)
def test_the_text_of_a_decision(tmp_path: Path, cell: Cell, verdict: str, sentence: str) -> None:
    rule = rule_for(50, 40)
    decision = replay(rule, tmp_path, [uniform(rule, cell)] * 7)
    last = decision.history[-1]
    wealths = (
        f"PASS wealth {ro.readable_wealth(last.pass_wealth)}, "
        f"BLOCK wealth {ro.readable_wealth(last.block_wealth)}"
    )
    lines = [
        f"VERDICT: {verdict}",
        "This covers the 50 tasks you gave. Behaviour that no task tests is not covered.",
        sentence,
        "Random-order rule (arci-change/10), experimental: margin 1/10, 10 points; "
        "no PASS or BLOCK before round 6; 50 tasks; 40 planned rounds.",
        *last.reasons(rule),
        f"Rule SHA-256: {rule.digest()}",
        f"Evaluated through round 7 of 40. {wealths}. "
        "Each wealth measures the evidence for one verdict. "
        "It starts at 1, and a verdict needs 40.",
    ]
    assert ro.render_random_order(decision).split("\n") == lines
    assert ro.render_random_order(decision, markdown=True).split("\n") == lines
    # arci verdict cannot see who ran first, and says so. check-change does not need the sentence.
    note = (
        "The result files do not say which version ran first. So this verdict holds only if every "
        "round was run in the order that the rule file gives. It also holds only if ARCI drew the "
        "order_seed in that file, the random digits behind the order, for this comparison alone. "
        "Do not edit or choose them, and do not use the file for a second comparison."
    )
    for markdown in (False, True):
        full = ro.render_replay(decision, markdown=markdown)
        assert full.startswith("\n".join(lines)) and full.endswith(f"{note}\n{ro.assumptions()}")
    assert note not in ro.render_random_order(decision) and note not in ro.assumptions()


def test_the_text_without_a_decision(tmp_path: Path) -> None:
    rule = rule_for(1, 40, "1/8")
    text = ro.render_random_order(replay(rule, tmp_path / "open", [uniform(rule, TIE)] * 3))
    assert (
        "INCONCLUSIVE: after 3 rounds the runs do not decide either way. That is an answer, not a "
        "failure: there is not enough evidence yet." in text.splitlines()
    )
    assert "margin 1/8; no PASS or BLOCK before round 6; 1 task; 40 planned rounds." in text
    assert (
        "No decision: there is not enough evidence for PASS or for BLOCK "
        "(neither wealth has reached 40)." in text.splitlines()
    )
    broken = [uniform(rule, ("error", "pass"))] * 2
    text = ro.render_random_order(replay(rule, tmp_path / "error", broken))
    assert text.startswith("VERDICT: ERROR (exit 3)\nERROR: the campaign could not be completed")
    assert "At round 2, 2 errored pairs exceeded the registered tolerance of 1." in text
    assert "This covers" not in text


def test_the_text_if_both_sides_have_reached_40(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rule = rule_for(4, 6)
    line = "The PASS wealth has reached 40 too, in the same round. Then the verdict is BLOCK."
    for passing, blocking, verdict in ((40, 41, BLOCK), (39, 41, BLOCK), (41, 39, PASS)):
        balances(monkeypatch, passing * UNIT, blocking * UNIT)
        decision = replay(rule, tmp_path / f"{passing}", [uniform(rule, TIE)])
        lines = ro.render_random_order(decision).splitlines()
        assert decision.verdict is verdict and (line in lines) == (passing == 40)


def test_text_from_outside_is_escaped(tmp_path: Path) -> None:
    rule = rule_for(1, 40)
    absent = tmp_path / "<b>\x1b[31m.csv"
    decision = decide_random_order(rule, [absent], [absent])
    assert refused(decision, rule)
    assert "\x1b" not in ro.render_random_order(decision)
    assert "<b>" not in ro.render_replay(decision, markdown=True)


def test_a_round_with_many_errored_pairs_is_named(tmp_path: Path) -> None:
    rule = rule_for(20, 40, "1/50")

    def broken(count: int) -> Round:
        return uniform(rule, TIE) | dict.fromkeys(rule.tasks[:count], ("error", "pass"))

    decision = replay(rule, tmp_path, [broken(0), broken(4), broken(0)])
    assert [look.errored_pairs for look in decision.history] == [0, 4, 4]
    flags = ro.errored_flags(decision.history)
    assert len(flags) == 1 and flags[0].startswith("Round 2 had 4 errored pairs, more than three ")
    assert "Lost results do not break the 2.5% limit on wrong verdicts" in flags[0]
    assert "for example by using up a rate limit, the 2.5% limit does not hold" in flags[0]
    assert ro.render_random_order(decision).endswith(flags[0])
    # Exactly three times the median is not more than that.
    for errors, named in ((3, 0), (4, 1)):
        history = replay(rule, tmp_path / str(errors), [broken(n) for n in (1, 1, errors)]).history
        assert len(ro.errored_flags(history)) == named


def test_errored_pairs_of_a_listed_task_are_named(tmp_path: Path) -> None:
    """A task whose wins all got lost looks worse. The list itself counts only graded pairs."""
    rule = rule_for(100, 40, "1/100")
    lost: Cell = ("error", "pass")
    rounds = [uniform(rule, TIE, t0000=(LOSS, lost)[r % 2]) for r in range(40)]
    decision = replay(rule, tmp_path / "a", rounds)
    assert decision.verdict is OPEN
    left_out = "The list of tasks that got worse on their own leaves out errored pairs."
    for text in (ro.render_replay(decision), ro.render_replay(decision, markdown=True)):
        assert "  t0000: 20 losses, 0 wins" in text.splitlines()
        assert left_out + " The tasks in it had 20. If wins get lost more often than" in text
    clean = replay(rule, tmp_path / "b", [uniform(rule, TIE, t0000=LOSS)] * 20)
    assert "t0000: 20 losses" in ro.render_replay(clean)
    assert left_out not in ro.render_replay(clean)


def test_the_markdown_has_every_task(tmp_path: Path) -> None:
    rule = build_rule("suite", ["a|b", "<b>", "steady"], 40, margin="1/2", order_seed=SEED)
    cells = [{"a|b": LOSS, "<b>": ("error", "pass"), "steady": TIE}, uniform(rule, GAIN)]
    text = ro.render_replay(replay(rule, tmp_path, cells), markdown=True)
    lines = text.splitlines()
    at = lines.index("Task counts through round 2")
    assert lines[at + 1] == "" and lines[at + 2].split(" | ")[0] == "| Task"
    assert lines[at + 3] == "| " + " | ".join(["---"] * 8) + " |"
    assert lines[at + 4 : at + 8] == [
        "| &#60;b&#62; | 2 | 0 | 2 | 0 | 0 | 1 | 1 |",
        "| a&#124;b | 2 | 1 | 1 | 1 | 0 | 1 | 0 |",
        "| steady | 2 | 1 | 2 | 0 | 1 | 1 | 0 |",
        "",
    ]


def test_the_conditions_name_what_is_not_covered() -> None:
    words = ro.assumptions()
    for part in (
        "before the first evaluated launch",
        "Use fresh answers in every round",
        "ARCI draws at random which version runs first in each round",
        "Nothing may react to that draw",
        "better or worse conditions than the other, also for many tasks at once",
        "the result of one task must not change the result of another task",
        "its average over both possible orders",
        "same side of the margin in every round, in good and in bad conditions",
        "a wrong PASS has probability at most 2.5%, and a wrong BLOCK",
        "an outage in which everything fails, in both launches of a round or in one, because it "
        "can hide a loss",
        "a failing service that only one version uses, because it can hide a loss or look like one",
        "moves across the margin during the campaign",
        "another campaign on the same tasks",
    ):
        assert part in words

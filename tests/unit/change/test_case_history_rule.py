"""Record 0049: the case-history rule, its rule file and the replay of a campaign."""

from __future__ import annotations

import json
from collections.abc import Sequence
from copy import deepcopy
from fractions import Fraction
from itertools import product
from math import floor, isqrt, prod
from pathlib import Path
from random import Random
from time import process_time
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from arci import change_case_history as ch
from arci.case_history_replay import (
    decide_case_history,
    invalid_case_history_decision,
    load_registered_rule,
)
from arci.change_case_history import (
    CaseHistoryDecision,
    CaseHistoryLook,
    CaseHistoryRule,
    CaseHistoryState,
    InvalidCaseHistoryRule,
    Pair,
    build_rule,
)
from arci.change_interval import build_rule as build_interval_rule
from arci.importers import OutcomeError
from arci.outcomes import decide_interval
from arci.schema import EXIT_CODES, Verdict
from arci.suite_stats import SuitePlanError, wealth_text
from tests.unit.change.test_interval_replay import GAIN, LOSS, TIE, Cell, Round, rule_file, write

SIDES: tuple[tuple[ch.Side, int], ...] = (("pass", 1), ("block", -1))
MARGINS = ("1/1000", "1/50", "1/20", "1/10", "1/3", "7/10", "999/1000")
UNIT = 10**120
# The old and the new result of one case.
LOST, WON, BOTH, NEITHER = (1, 0), (0, 1), (1, 1), (0, 0)
FAIL_TIE: Cell = ("fail", "fail")


def rule_for(tasks: int, rounds: int, margin: str = "1/10", **options: Any) -> CaseHistoryRule:
    return build_rule(
        "suite", [f"t{i:04d}" for i in range(tasks)], rounds, margin=margin, **options
    )


def played(rule: CaseHistoryRule, rounds: Sequence[Sequence[Pair]]) -> list[CaseHistoryLook]:
    state = CaseHistoryState(rule)
    return [state.advance(pairs) for pairs in rounds]


# --- the rule once more, in fractions ----------------------------------------------


class Written:
    """One side, written as in the sections "Notation" to "Waiting" of the contract.

    Everything but the two accounts is counted again from all results so far.
    """

    def __init__(self, s: int, rule: CaseHistoryRule) -> None:
        self.s, self.m, self.cap = s, Fraction(rule.margin), rule.max_rounds
        self.cases = len(rule.tasks)
        self.past: list[list[tuple[int, int]]] = []
        self.accounts = [Fraction(1), Fraction(1)]
        self.crossed = False

    @property
    def wealth(self) -> Fraction:
        return self.accounts[0] / 4 + 3 * self.accounts[1] / 4

    def sums(self) -> list[int]:
        return [sum(r[i][1] - r[i][0] for r in self.past) for i in range(self.cases)]

    def slopes(self, centres: Sequence[Fraction]) -> tuple[Fraction, Fraction]:
        n, t, sums = self.cases, len(self.past), self.sums()
        differ = Fraction(sum(old != new for r in self.past for old, new in r), n)
        if t < 2:
            v = (Fraction(1, 10) + differ) / (t + 1)
        else:
            v = (Fraction(1, 10) + differ - Fraction(sum(x * x for x in sums), n * t)) / t
        away = floor((40 / max(self.wealth, Fraction(1, 10**100))) ** 64)
        h = len(f"{away:b}") if away else 0
        square = Fraction(13 * h) / (600 * n * (self.cap - t) * v)
        w = 1 - self.s * self.m + max(self.s * c for c in centres)
        # floor(4096 x) for a root x is the whole part of the root of 4096^2 x^2
        a = min(floor(4096 / (20 * v)), floor(4096 * Fraction(7, 10) / w))
        b = min(isqrt(floor(4096**2 * square)), floor(4096 * Fraction(19, 20) / w))
        return Fraction(a, 4096), Fraction(b, 4096)

    def advance(self, pairs: Sequence[Pair]) -> None:
        t, sums = len(self.past), self.sums()
        centres = [(x - Fraction(sum(sums), self.cases)) / (t + 2) for x in sums]
        assert sum(centres) == 0
        seen = [(LOST if self.s == 1 else WON) if pair is None else pair for pair in pairs]
        for i, (q, least) in enumerate(
            zip(self.slopes(centres), (Fraction(3, 10), Fraction(1, 20)), strict=True)
        ):
            assert min(1 + self.s * q * (d + self.m - c) for c in centres for d in (-1, 1)) >= least
            grown = prod(
                1 + self.s * q * (new - old + self.m - c)
                for (old, new), c in zip(seen, centres, strict=True)
            )
            self.accounts[i] = Fraction(floor(self.accounts[i] * grown * UNIT), UNIT)
        self.past.append(seen)
        self.crossed |= self.wealth >= 40

    def hold(self) -> ch.Hold | None:
        n, t = self.cases, len(self.past)
        if not self.crossed:
            return None
        if t < 6:
            return "round"
        lead = self.s * (sum(self.sums()) + n * t * self.m)
        if lead <= 0:
            return "lead"
        x = [sum(old for old, _ in r) for r in self.past]
        y = [sum(new for _, new in r) for r in self.past]

        def q(z: Sequence[int]) -> int:
            return t * sum(value**2 for value in z) - sum(z) ** 2

        g = q([new - old for old, new in zip(x, y, strict=True)])
        if t < self.cap - t:
            g = max(g, q(x) + q(y))
        passes = [sum(r[i][version] for r in self.past) for i in range(n) for version in (0, 1)]
        alone = sum(k * (t - k) for k in passes)
        return "spread" if 3 * g > 4 * alone and lead**2 * (t - 3) < 10 * g else None


def six_digits(wealth: Fraction) -> str:
    return wealth_text(wealth) if wealth else "0.00000e+00"


def draw(rng: Random, laws: Sequence[tuple[float, float]], errored: float = 0) -> list[Pair]:
    """One round: a chance of a pass for the old and the new version of each case, and one chance
    of an errored pair."""
    return [
        None if rng.random() < errored else (int(rng.random() < old), int(rng.random() < new))
        for old, new in laws
    ]


def random_laws(rng: Random, cases: int) -> list[tuple[float, float]]:
    return [
        rng.choice([(1, 1), (1, 1), (0, 0), (1, 0), (0, 1), (0.8, 0.5), (0.4, 0.8), (0.5, 0.5)])
        for _ in range(cases)
    ]


def test_whole_numbers_equal_the_formula() -> None:
    rng = Random(49)
    verdicts: set[Verdict] = set()
    holds: set[tuple[ch.Side, ch.Hold | None]] = set()
    for _ in range(300):
        cases, cap = rng.randint(1, 12), rng.choice([6, 7, 9, 12, 16])
        rule = rule_for(cases, cap, rng.choice(MARGINS))
        laws, errored = random_laws(rng, cases), rng.choice([0, 0, 0.01, 0.2])
        # Some campaigns have bad launches, and some turn round after four rounds.
        bad_launches = rng.choice([0, 0, 0.3])
        turns = rng.choice([None, None, None, (BOTH, LOST), (LOST, WON)])
        state = CaseHistoryState(rule)
        written: dict[ch.Side, Written] = {side: Written(s, rule) for side, s in SIDES}
        verdict, errors = Verdict.INCONCLUSIVE, 0
        for t in range(1, cap + 1):
            pairs = [turns[t > 4]] * cases if turns else draw(rng, laws, errored)
            if rng.random() < bad_launches:
                dead = rng.randint(0, 1)  # the version for which nothing works in this round
                pairs = [p and ((0, p[1]) if dead == 0 else (p[0], 0)) for p in pairs]
            look = state.advance(pairs)
            errors += sum(pair is None for pair in pairs)
            hold: dict[ch.Side, ch.Hold | None] = {}
            for side, own in written.items():
                own.advance(pairs)
                hold[side] = own.hold()
                holds.add((side, hold[side]))
                assert state.wealth(side) == own.wealth
                assert [Fraction(x, UNIT) for x in state.sides[side].accounts] == own.accounts
            if verdict is Verdict.INCONCLUSIVE:
                if errors > rule.max_errored_pairs:
                    verdict = Verdict.ERROR
                elif written["block"].crossed and hold["block"] is None:
                    verdict = Verdict.BLOCK
                elif written["pass"].crossed and hold["pass"] is None:
                    verdict = Verdict.PASS
            assert look == CaseHistoryLook(
                round=t,
                errored_pairs=errors,
                pass_wealth=six_digits(written["pass"].wealth),
                pass_crossed=written["pass"].crossed,
                pass_hold=hold["pass"],
                block_wealth=six_digits(written["block"].wealth),
                block_crossed=written["block"].crossed,
                block_hold=hold["block"],
                verdict=verdict,
            )
        verdicts.add(verdict)
    assert verdicts == set(Verdict)
    assert holds == set(product(("pass", "block"), (None, "round", "lead", "spread")))


def test_a_very_small_wealth_equals_the_formula() -> None:
    # Below 10^-100 the goal of account B no longer grows, and the money has few digits left.
    rng = Random(5)
    rule = rule_for(400, 40)
    state, written = CaseHistoryState(rule), Written(-1, rule)
    small = 0
    while written.wealth:
        pairs = rng.choices((LOST, WON, BOTH), (3, 3, 14), k=400)
        state.advance(pairs)
        written.advance(pairs)
        assert state.wealth("block") == written.wealth
        small += 0 < written.wealth < Fraction(1, 10**100)
    assert small > 1


def test_every_limit_of_the_waiting_is_exact() -> None:
    # Small campaigns come out exactly at a limit now and then. The crossing is set by hand.
    rng = Random(8)
    for _ in range(400):
        rule = rule_for(rng.randint(1, 3), rng.randint(6, 16), rng.choice(("1/2", "1/3", "1/6")))
        state, laws = CaseHistoryState(rule), random_laws(rng, len(rule.tasks))
        written: dict[ch.Side, Written] = {side: Written(s, rule) for side, s in SIDES}
        for side, own in written.items():
            own.crossed = state.sides[side].crossed = True
        for _ in range(rule.max_rounds):
            pairs = draw(rng, laws)
            look = state.advance(pairs)
            for own in written.values():
                own.past.append([pair for pair in pairs if pair])
            assert look.pass_hold == written["pass"].hold()
            assert look.block_hold == written["block"].hold()


def test_the_first_round_by_hand() -> None:
    # All slopes of round 1 come from v = 1/10. Account A wants 1 / (20 v) = 1/2. For account B,
    # 40^64 has 341 binary digits, and sqrt(13 * 341 / (600 * 10 * 40 / 10)) is 1760.3 / 4096.
    state = CaseHistoryState(rule_for(10, 40))
    state.advance([BOTH] * 9 + [LOST])
    fast, goal = Fraction(1, 2), Fraction(1760, 4096)
    for side, s in SIDES:
        accounts = [
            Fraction(floor(UNIT * (1 + s * q / 10) ** 9 * (1 - s * q * 9 / 10)), UNIT)
            for q in (fast, goal)
        ]
        assert state.wealth(side) == accounts[0] / 4 + 3 * accounts[1] / 4


def test_the_expected_wealth_never_grows_while_the_claim_is_false() -> None:
    rng = Random(11)
    exact = 0
    while exact < 40:
        cases = rng.randint(1, 4)
        # the chances of a loss and of a gain, in tenths
        laws = [
            rng.choice([(0, 0), (10, 0), (0, 10), (rng.randint(0, 5), rng.randint(0, 5))])
            for _ in range(cases)
        ]
        loss = Fraction(sum(down - up for down, up in laws), 10 * cases)
        margin = rng.choice([loss, loss, loss + Fraction(1, 9), loss - Fraction(1, 9)])
        if not 0 < margin < 1:
            continue
        exact += margin == loss
        state = CaseHistoryState(rule_for(cases, 9, str(margin)))
        for _ in range(rng.randint(0, 8)):
            state.advance(draw(rng, random_laws(rng, cases), 0.1))
        after: dict[ch.Side, Fraction] = {side: Fraction(0) for side, _ in SIDES}
        for pairs in product((LOST, WON, BOTH), repeat=cases):
            chance = Fraction(1)
            for pair, (down, up) in zip(pairs, laws, strict=True):
                chance *= Fraction({LOST: down, WON: up, BOTH: 10 - down - up}[pair], 10)
            if chance:
                moved = deepcopy(state)
                moved.advance(pairs)
                for side in after:
                    after[side] += chance * moved.wealth(side)
        if loss >= margin:
            assert after["pass"] <= state.wealth("pass")
        if loss <= margin:
            assert after["block"] <= state.wealth("block")


# --- edges -----------------------------------------------------------------------


def test_a_wealth_of_exactly_40_has_crossed() -> None:
    # One case, a tie in round 1: account A of the BLOCK side is multiplied by 1 - 1/2 * 1/10.
    # So the smallest start that ends at 160 units of 10^-120 or more ends there exactly.
    start = -(-160 * UNIT * 20 // 19)
    for money, crossed in ((start, True), (start - 1, False)):
        state = CaseHistoryState(rule_for(1, 6))
        state.sides["block"].accounts = (money, 0)
        look = state.advance([BOTH])
        assert (state.wealth("block") == 40, look.block_crossed) == (crossed, crossed)
        assert look.block_wealth == ("4.00000e+01" if crossed else "3.99999e+01")
        assert look.block_hold == ("round" if crossed else None)


def test_an_account_that_lost_everything_stays_at_zero() -> None:
    looks = played(rule_for(1000, 40), [[BOTH] * 1000] * 9 + [[LOST] * 1000] * 31)
    assert Fraction(looks[0].block_wealth) > 0
    assert {look.block_wealth for look in looks[8:]} == {"0.00000e+00"}
    assert not any(look.block_crossed for look in looks)


def test_a_campaign_of_errored_pairs_only() -> None:
    for cases, rounds in ((1, 6), (12, 40)):
        looks = played(rule_for(cases, rounds), [[None] * cases] * rounds)
        errors = [look.errored_pairs for look in looks]
        assert errors == [cases * r for r in range(1, rounds + 1)]
        limit = rule_for(cases, rounds).max_errored_pairs
        for look in looks:
            verdict = Verdict.ERROR if look.errored_pairs > limit else Verdict.INCONCLUSIVE
            assert look.verdict is verdict
            assert not look.pass_crossed and not look.block_crossed
            assert Fraction(look.pass_wealth) < 1 and Fraction(look.block_wealth) < 1


def test_one_case_and_the_margins_at_both_ends() -> None:
    wins, ties, losses = ([[pair]] * 40 for pair in (WON, BOTH, LOST))
    small, large = rule_for(1, 40, "1/1000"), rule_for(1, 40, "999/1000")
    assert played(small, wins)[-1].verdict is Verdict.PASS
    assert played(small, ties)[-1].verdict is Verdict.INCONCLUSIVE
    assert played(small, losses)[-1].verdict is Verdict.BLOCK
    # A loss cannot be clearly above 999/1000, not even if every pair is lost.
    assert played(large, losses)[-1].verdict is Verdict.INCONCLUSIVE
    assert played(large, ties)[5].verdict is Verdict.PASS


def test_the_largest_plan_is_fast() -> None:
    rng = Random(1)
    start = process_time()
    rule = rule_for(2500, 40, "123457/1000003")
    rule.check_plan()
    rule.floors()
    laws = [(rng.random(), rng.random()) for _ in range(2500)]
    played(rule, [draw(rng, laws) for _ in range(40)])
    assert process_time() - start < 8  # about 1 second on a slow machine


# --- waiting ---------------------------------------------------------------------


def test_no_verdict_comes_before_round_6() -> None:
    for pair, verdict in ((BOTH, Verdict.PASS), (WON, Verdict.PASS), (LOST, Verdict.BLOCK)):
        looks = played(rule_for(50, 40), [[pair] * 50] * 7)
        own = [
            (look.pass_crossed, look.pass_hold)
            if verdict is Verdict.PASS
            else (look.block_crossed, look.block_hold)
            for look in looks
        ]
        assert own[1:] == [(True, "round")] * 4 + [(True, None)] * 2
        assert [look.verdict for look in looks] == [Verdict.INCONCLUSIVE] * 5 + [verdict] * 2


def test_a_side_without_a_lead_waits() -> None:
    # The PASS side crosses early. Then the new version loses everything.
    look = played(rule_for(50, 40), [[BOTH] * 50] * 5 + [[LOST] * 50])[-1]
    assert (look.pass_crossed, look.pass_hold) == (True, "lead")
    # With a margin of 1/6 the lead is exactly 0 now. That is no lead.
    look = played(rule_for(50, 40, "1/6"), [[BOTH] * 50] * 5 + [[LOST] * 50])[-1]
    assert (look.pass_crossed, look.pass_hold) == (True, "lead")
    look = played(rule_for(50, 40, "1/5"), [[BOTH] * 50] * 5 + [[LOST] * 50])[-1]
    assert (look.pass_crossed, look.pass_hold) == (True, "spread")


def test_whole_launches_that_differ_make_a_side_wait() -> None:
    # In every second round nothing works, for both versions. So no pair ever differs.
    rule = rule_for(50, 20)
    looks = played(rule, [[BOTH] * 50, [NEITHER] * 50] * 10)
    assert all(look.pass_crossed for look in looks[1:])
    # The two versions are looked at one by one only in the first half of the campaign.
    holds = [look.pass_hold for look in looks]
    assert holds == [None, *["round"] * 4, *["spread"] * 4, *[None] * 11]
    assert [look.round for look in looks if look.verdict is Verdict.PASS] == [*range(10, 21)]


# --- errored pairs and the order of the verdicts -----------------------------------


def test_an_errored_pair_is_the_worst_pair_for_each_side() -> None:
    rng = Random(3)
    for _ in range(40):
        cases = rng.randint(1, 8)
        rule, laws = rule_for(cases, 9, rng.choice(MARGINS)), random_laws(rng, cases)
        rounds = [draw(rng, laws, 0.2) for _ in range(9)]
        looks = played(rule, rounds)
        for worst, side in ((LOST, "pass"), (WON, "block")):
            graded = played(rule, [[pair or worst for pair in pairs] for pairs in rounds])
            for name in ("wealth", "crossed", "hold"):
                own = f"{side}_{name}"
                assert [getattr(a, own) for a in looks] == [getattr(b, own) for b in graded]


def test_an_errored_pair_never_raises_a_wealth_of_its_round() -> None:
    rng = Random(3)
    for _ in range(40):
        cases = rng.randint(1, 8)
        laws = random_laws(rng, cases)
        state = CaseHistoryState(rule_for(cases, 9, rng.choice(MARGINS)))
        for _ in range(rng.randint(0, 8)):
            state.advance(draw(rng, laws, 0.05))
        pairs = draw(rng, laws)
        clean = deepcopy(state)
        clean.advance(pairs)
        for i in range(cases):
            dirty = deepcopy(state)
            dirty.advance([*pairs[:i], None, *pairs[i + 1 :]])
            assert dirty.errors == clean.errors + 1
            for side, _ in SIDES:
                assert dirty.wealth(side) <= clean.wealth(side)


def no_hold(side: object) -> None:
    """In place of the method of a side."""


def test_the_order_is_error_then_block_then_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    rule = rule_for(50, 6)
    assert rule.max_errored_pairs == 3
    for errored, verdict in ((3, Verdict.BLOCK), (4, Verdict.ERROR)):
        rounds: list[list[Pair]] = [[LOST] * 50] * 5
        look = played(rule, [*rounds, [None] * errored + [LOST] * (50 - errored)])[-1]
        assert look.block_crossed and not look.block_hold and look.verdict is verdict
    # Both sides at once does not come up in a real campaign, so it is set by hand.
    state = CaseHistoryState(rule)
    monkeypatch.setattr(type(state.sides["pass"]), "hold", no_hold)
    for side in state.sides.values():
        side.crossed = True
    assert state.advance([BOTH] * 50).verdict is Verdict.BLOCK


def test_the_first_decision_stands_and_crossings_stay() -> None:
    looks = played(rule_for(8, 40), [[WON] * 8] * 6 + [[LOST] * 8] * 34)
    assert [look.verdict for look in looks] == [Verdict.INCONCLUSIVE] * 5 + [Verdict.PASS] * 35
    assert all(look.pass_crossed for look in looks[5:])
    last = looks[-1]
    assert Fraction(last.pass_wealth) < 40 and last.pass_hold == "lead"
    # On its own, the end of this campaign would be a BLOCK.
    assert last.block_crossed and last.block_hold is None


def test_a_round_that_does_not_fit_is_refused() -> None:
    state = CaseHistoryState(rule_for(2, 6))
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
    assert state.advance([BOTH, None]) == played(rule_for(2, 6), [[BOTH, None]])[0]
    for _ in range(5):
        state.advance([BOTH] * 2)
    with pytest.raises(ValueError, match="more rounds than max_rounds"):
        state.advance([BOTH] * 2)


# --- the plan --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("cases", "rounds", "margin", "expected"),
    [
        (12, 40, "1/10", (6, 6, 6)),
        (12, 20, "1/20", (6, 9, 6)),
        (1, 40, "1/5", (9, 19, 6)),
        (83, 40, "1/100", (6, 9, 6)),
        (2, 6, "9/10", (None, 6, 6)),
        (1, 40, "1/1000", (7, None, 7)),
        (1, 40, "999/1000", (None, 6, 6)),
    ],
)
def test_the_plan_numbers_are_those_of_campaigns_that_never_vary(
    cases: int, rounds: int, margin: str, expected: tuple[int | None, ...]
) -> None:
    rule = rule_for(cases, rounds, margin)
    names = ("earliest_block_round", "never_differs_pass_round", "earliest_pass_round")
    floors = rule.floors()
    assert floors == dict(zip(names, expected, strict=True))
    kinds = ((LOST, 0), (BOTH, 1), (NEITHER, 1), (WON, 2))
    for pair, which in kinds:
        first = None
        for look in played(rule, [[pair] * cases] * rounds):
            if look.verdict is not Verdict.INCONCLUSIVE:
                first = look.round
                break
        assert floors[names[which]] == first, names[which]


def test_a_plan_that_cannot_reach_pass_with_ties_is_refused(tmp_path: Path) -> None:
    rule = rule_for(12, 6, "1/20")
    assert rule.floors()["never_differs_pass_round"] is None
    with pytest.raises(SuitePlanError, match="never differs"):
        rule.check_plan()
    path = rule_file(tmp_path / "rule.yaml", rule.rule_fields())
    with pytest.raises(InvalidCaseHistoryRule, match="never differs"):
        load_registered_rule(path)
    # One round more is enough.
    more = rule_for(12, 7, "1/20")
    more.check_plan()
    assert load_registered_rule(rule_file(path, more.rule_fields())) == more
    # That BLOCK cannot be reached is no reason to refuse.
    block = rule_for(1, 40, "999/1000")
    assert block.floors()["earliest_block_round"] is None
    block.check_plan()


# --- the rule and its file ---------------------------------------------------------


def test_build_rule_fixes_every_field() -> None:
    rule = build_rule("suite", ["b", "a"], 40, margin="1/20", score="s", pass_at_least="1/2")
    assert rule.rule_fields() == dict(
        schema_version="arci-change/9",
        suite_id="suite",
        tasks=["a", "b"],
        alpha="1/20",
        margin="1/20",
        shares=["1/4", "3/4"],
        smallest_factors=["3/10", "1/20"],
        first_verdict_round=6,
        max_rounds=40,
        max_errored_pairs=1,
        score="s",
        pass_at_least="1/2",
        cluster="none",
        fixed_before_runs=True,
    )
    assert {"score", "pass_at_least"}.isdisjoint(rule_for(2, 40).rule_fields())
    assert rule_for(2500, 40).max_errored_pairs == 1000  # the largest plan


@pytest.mark.parametrize(
    ("tasks", "rounds", "margin", "message"),
    [
        (12, 0, "1/10", "--max-rounds must be between 6 and 40"),
        (12, 5, "1/10", "--max-rounds must be between 6 and 40"),
        (12, 41, "1/10", "--max-rounds must be between 6 and 40"),
        (12, True, "1/10", "--max-rounds must be between 6 and 40"),
        (2501, 40, "1/10", "registered pairs exceed 100000"),
        (0, 40, "1/10", "tasks must be a non-empty list"),
        (12, 40, "0/1", "margin"),
        (12, 40, "1/1", "margin must be in"),
        (12, 40, "2/20", "margin: rational must be in lowest terms"),
        (12, 40, "0.1", "margin: expected a positive rational n/d"),
        (12, 40, "1/99999999", "margin: expected a positive rational n/d"),
    ],
)
def test_build_rule_refuses(tasks: int, rounds: int, margin: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        rule_for(tasks, rounds, margin)


def test_a_rule_file_loads_to_the_registered_rule(tmp_path: Path) -> None:
    for rule in (rule_for(12, 40), rule_for(20, 9, "1/9", score="s", pass_at_least="-1/2")):
        path = rule_file(tmp_path / "rule.yaml", rule.rule_fields())
        loaded = load_registered_rule(path)
        assert loaded == rule and isinstance(loaded, CaseHistoryRule)
        assert loaded.digest() == rule.digest()


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"max_errored_pairs": 4}, "max_errored_pairs must be 5 for 12 tasks and 40 rounds"),
        ({"max_errored_pairs": 6}, "max_errored_pairs must be 5"),
        ({"max_rounds": 41}, "max_rounds"),
        ({"max_rounds": 5, "max_errored_pairs": 1}, "max_rounds"),
        ({"max_rounds": 0}, "max_rounds"),
        ({"max_rounds": 30}, "max_errored_pairs must be 4"),
        ({"alpha": "1/10"}, "alpha"),
        ({"margin": "1/1"}, "margin must be in"),
        ({"margin": 0.1}, "margin"),
        ({"shares": ["1/2", "1/2"]}, "shares"),
        ({"shares": ["3/4", "1/4"]}, "shares"),
        ({"shares": ["1/4"]}, "shares"),
        ({"smallest_factors": ["1/20", "1/20"]}, "smallest_factors"),
        ({"smallest_factors": ["3/10"]}, "smallest_factors"),
        ({"first_verdict_round": 5}, "first_verdict_round"),
        ({"first_verdict_round": 7}, "first_verdict_round"),
        ({"first_verdict_round": True}, "first_verdict_round"),
        ({"first_verdict_round": 6.0}, "first_verdict_round: must be a whole number"),
        ({"first_verdict_round": "6"}, "first_verdict_round: must be a whole number"),
        ({"cluster": "round"}, "cluster"),
        ({"fixed_before_runs": False}, "fixed_before_runs"),
        ({"fixed_before_runs": 1}, "fixed_before_runs"),
        ({"pass_at_least": "2/4"}, "pass_at_least must be in lowest terms"),
        ({"score": None}, "score must not be null"),
        ({"tasks": ["a", "a"]}, "tasks must be unique"),
        ({"suite_id": "no spaces"}, "suite_id"),
        ({"floor": "1/2"}, "unknown rule fields: floor"),
        (  # the first form of this rule, which was never released
            {"stakes": ["1/4", "1/2"], "smallest_factor": "1/2"},
            "unknown rule fields: smallest_factor, stakes",
        ),
        ({"grid": 200, "critical": []}, "unknown rule fields: critical, grid"),
    ],
)
def test_a_changed_rule_file_is_refused(
    tmp_path: Path, change: dict[str, Any], message: str
) -> None:
    path = rule_file(tmp_path / "rule.yaml", rule_for(12, 40).rule_fields() | change)
    with pytest.raises(InvalidCaseHistoryRule) as caught:
        load_registered_rule(path)
    assert caught.value.reason.startswith("the rule file is not a valid arci-change/9 rule: ")
    assert message in caught.value.reason


def test_the_name_of_the_format_counts_and_not_its_spelling(tmp_path: Path) -> None:
    rule, path = rule_for(12, 40), tmp_path / "rule.yaml"
    plain = rule_file(path, rule.rule_fields()).read_text()
    assert plain.count("arci-change/9") == 1
    for spelling in (
        '"arci-change\\/9"',
        r'"\x61rci-change/9"',
        '"arci-change\\/9"  # arci-change/9',
    ):
        path.write_text(plain.replace("arci-change/9", spelling))
        assert load_registered_rule(path) == rule, spelling
        path.write_text(path.read_text().replace("max_rounds: 40", "max_rounds: 41"))
        with pytest.raises(InvalidCaseHistoryRule, match=r"not a valid arci-change/9 rule: max_ro"):
            load_registered_rule(path)
    # Another format stays with its own loader, also if this name stands in a comment.
    path.write_text(plain.replace("arci-change/9", "arci-outcomes/1  # arci-change/9"))
    with pytest.raises(OutcomeError) as caught:
        load_registered_rule(path)
    assert not isinstance(caught.value, InvalidCaseHistoryRule)


def test_a_number_that_only_rounds_to_6_is_refused(tmp_path: Path) -> None:
    path = rule_file(tmp_path / "rule.yaml", rule_for(12, 40).rule_fields())
    text = path.read_text()
    path.write_text(text.replace("verdict_round: 6", "verdict_round: 6.0000000000000001"))
    assert text != path.read_text()
    with pytest.raises(InvalidCaseHistoryRule, match="first_verdict_round: must be a whole number"):
        load_registered_rule(path)


def test_a_rule_file_needs_every_field(tmp_path: Path) -> None:
    fields = rule_for(12, 40).rule_fields()
    for name in fields:
        rest = {key: value for key, value in fields.items() if key != name}
        kind = OutcomeError if name == "schema_version" else InvalidCaseHistoryRule
        with pytest.raises(kind, match=name):
            load_registered_rule(rule_file(tmp_path / "rule.yaml", rest))
    path = tmp_path / "twice.yaml"
    path.write_text(yaml.safe_dump(fields) + "max_rounds: 40\n")
    with pytest.raises(OutcomeError, match="duplicate key: max_rounds"):
        load_registered_rule(path)


# --- replay ------------------------------------------------------------------------


def uniform(rule: CaseHistoryRule, cell: Cell, **changes: Cell) -> Round:
    return dict.fromkeys(rule.tasks, cell) | changes


def replay(
    rule: CaseHistoryRule, folder: Path, rounds: Sequence[Round], **options: Any
) -> CaseHistoryDecision:
    baseline, candidate = write(folder, rounds)
    return decide_case_history(rule, baseline, candidate, **options)


def pairs_of(rule: CaseHistoryRule, cells: Round) -> list[Pair]:
    """The results of one round, written out independently of src."""
    values = {LOSS: LOST, GAIN: WON, TIE: BOTH, FAIL_TIE: NEITHER}
    return [values.get(cells[task]) for task in rule.tasks]


def save(path: Path, decision: CaseHistoryDecision) -> Path:
    path.write_text(decision.model_dump_json(indent=2) + "\n")
    return path


def resealed(decision: CaseHistoryDecision, **changes: Any) -> CaseHistoryDecision:
    fields = {name: getattr(decision, name) for name in CaseHistoryDecision.model_fields}
    del fields["record_sha256"]
    return CaseHistoryDecision.create(**(fields | changes))


def refused(decision: CaseHistoryDecision, rule: CaseHistoryRule) -> bool:
    """The sealed ERROR record of a refused replay: the rule and nothing inferred."""
    assert decision.validate_seal() and decision.exit_code == 3
    assert decision.rule == rule and decision.rule_sha256 == rule.digest()
    assert decision.history == () and decision.tasks == () and decision.inputs == ()
    return decision.verdict is Verdict.ERROR and len(decision.reasons) == 1


def test_each_verdict_is_replayed(tmp_path: Path) -> None:
    rule = rule_for(50, 14)
    ties, losses = uniform(rule, TIE), uniform(rule, LOSS)
    near = uniform(rule, TIE, **dict.fromkeys(rule.tasks[:5], LOSS))
    broken = uniform(rule, TIE, t0000=("error", "pass"), t0001=("pass", None))
    cases: list[tuple[str, list[Round], Verdict, int]] = [
        ("pass", [ties] * 7, Verdict.PASS, 6),
        ("block", [losses] * 8, Verdict.BLOCK, 6),
        ("early", [ties] * 5, Verdict.INCONCLUSIVE, 5),
        ("waits", [ties, uniform(rule, FAIL_TIE)] * 3, Verdict.INCONCLUSIVE, 6),
        ("cap", [near] * 14, Verdict.INCONCLUSIVE, 14),
        ("error", [broken] * 5, Verdict.ERROR, 4),
    ]
    for name, rounds, verdict, last in cases:
        decision = replay(rule, tmp_path / name, rounds)
        assert decision.validate_seal() and decision.schema_version == "arci-change-decision/9"
        looks = tuple(played(rule, [pairs_of(rule, cells) for cells in rounds[:last]]))
        assert decision.history == looks and looks[-1].verdict is verdict, name
        assert (decision.verdict, decision.exit_code) == (verdict, EXIT_CODES[verdict])
        assert (decision.rounds_supplied, decision.last_round_evaluated) == (len(rounds), last)
        assert decision.stopped_at_round == (0 if verdict is Verdict.ERROR else last)
        assert decision.reasons == looks[-1].reasons(rule)
        assert [task.task_id for task in decision.tasks] == list(rule.tasks)
        assert all(task.pairs == last for task in decision.tasks)
        assert CaseHistoryDecision.model_validate_json(decision.model_dump_json()) == decision


def random_campaign(rule: CaseHistoryRule, rounds: int, seed: int) -> list[Round]:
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
    def content(decision: CaseHistoryDecision) -> dict[str, Any]:
        raw = json.loads(decision.model_dump_json(exclude={"record_sha256"}))
        for item in raw["inputs"]:
            del item["path"]
        return raw

    for seed in range(6):
        rule = rule_for(12, 40)
        rounds = random_campaign(rule, 9, seed)
        here = replay(rule, tmp_path / f"a{seed}", rounds)
        there = replay(rule, tmp_path / f"b{seed}", rounds)
        assert here.record_sha256 != there.record_sha256 and content(here) == content(there)
        looks = played(rule, [pairs_of(rule, cells) for cells in rounds])
        assert list(here.history) == looks[: here.last_round_evaluated]


def test_round_by_round_gives_the_same_inference_as_all_rounds(tmp_path: Path) -> None:
    rule = rule_for(12, 40, "1/7")
    rounds = [uniform(rule, TIE, t0001=LOSS, t0002=GAIN), uniform(rule, TIE, t0001=LOSS)] * 6
    baseline, candidate = write(tmp_path, rounds)
    whole = decide_case_history(rule, baseline, candidate)
    assert whole.verdict is Verdict.PASS and 6 < whole.last_round_evaluated < 12
    previous: CaseHistoryDecision | None = None
    for k in range(1, 13):
        path = save(tmp_path / "previous.json", previous) if previous else None
        decision = decide_case_history(rule, baseline[:k], candidate[:k], previous=path)
        assert decision.previous_sha256 == (previous.record_sha256 if previous else None)
        assert decision.history == whole.history[:k]
        previous = decision
    assert previous is not None
    assert (previous.tasks, previous.round_digests) == (whole.tasks, whole.round_digests)


def test_a_changed_predecessor_is_refused(tmp_path: Path) -> None:
    rule, other = rule_for(12, 40), rule_for(12, 40, "1/9")
    rounds = [uniform(rule, TIE, t0001=LOSS), uniform(rule, TIE, t0002=GAIN), uniform(rule, TIE)]
    b, c = write(tmp_path / "runs", rounds)
    good = decide_case_history(rule, b[:2], c[:2])
    path = save(tmp_path / "good.json", good)
    decision = decide_case_history(rule, b, c, previous=path)
    assert decision.previous_sha256 == good.record_sha256

    first, second = good.history
    wealth = (first, second.model_copy(update={"pass_wealth": second.block_wealth}))
    ab, ac = write(tmp_path / "alt", [uniform(rule, TIE, t0003=LOSS), rounds[1]])
    broken = dict.fromkeys(rule.tasks[:6], ("error", "pass"))
    eb, ec = write(tmp_path / "error", [uniform(rule, TIE) | broken])
    error = decide_case_history(rule, eb, ec)
    assert error.verdict is Verdict.ERROR and error.last_round_evaluated == 1
    interval = decide_interval(build_interval_rule("suite", rule.tasks, 40), b[:2], c[:2])
    bad: dict[str, tuple[CaseHistoryDecision | str, list[Path], list[Path]]] = {
        "rule": (resealed(good, rule=other, rule_sha256=other.digest()), b, c),
        "no rule": (resealed(good, rule=None, rule_sha256=None), b, c),
        "digest": (resealed(good, rule_sha256=other.digest()), b, c),
        "wealth": (resealed(good, history=wealth), b, c),
        "history": (resealed(good, history=(first,)), b, c),
        "verdict": (resealed(good, verdict=Verdict.PASS, exit_code=0), b, c),
        "exit code": (resealed(good, exit_code=0), b, c),
        "reasons": (resealed(good, reasons=("other",)), b, c),
        "stopped": (resealed(good, stopped_at_round=1), b, c),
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
        decision = decide_case_history(rule, baseline, candidate, previous=path)
        assert refused(decision, rule), name
        assert decision.reasons == (
            "the previous decision is not a usable decision of this rule: it must be the "
            "unchanged decision of an earlier round of this campaign",
        ), name


def spellings(value: Any) -> list[Any]:
    """The same number or truth value as another JSON type."""
    if isinstance(value, bool):
        return [int(value), str(value).lower()]
    if isinstance(value, int):
        return [float(value), str(value), *([bool(value)] if value in (0, 1) else [])]
    return []


def places(value: Any, path: tuple[Any, ...] = ()) -> list[tuple[tuple[Any, ...], Any]]:
    """Every value of a JSON record that is not a list or an object, with its place."""
    if isinstance(value, dict | list):
        inside = value.items() if isinstance(value, dict) else enumerate(value)
        return [place for key, item in inside for place in places(item, (*path, key))]
    return [(path, value)]


def test_a_predecessor_with_another_json_type_is_refused(tmp_path: Path) -> None:
    rule = rule_for(2, 40, "1/2")
    b, c = write(tmp_path / "runs", [uniform(rule, TIE)] * 2)
    text = decide_case_history(rule, b[:1], c[:1]).model_dump_json()
    path, tried = tmp_path / "previous.json", set[str]()
    for place, value in places(json.loads(text)):
        for other in spellings(value):
            record = json.loads(text)
            item = record
            for key in place[:-1]:
                item = item[key]
            item[place[-1]] = other
            path.write_text(json.dumps(record))
            assert refused(decide_case_history(rule, b, c, previous=path), rule), (place, other)
            tried.add(str([key for key in place if isinstance(key, str)][-1]))
    assert {"normalisation", "exit_code", "first_verdict_round", "pass_crossed", "pairs"} <= tried
    path.write_text(text)
    assert decide_case_history(rule, b, c, previous=path).previous_sha256


def test_a_predecessor_that_cannot_be_read(tmp_path: Path) -> None:
    rule = rule_for(50, 40)
    b, c = write(tmp_path / "runs", [uniform(rule, TIE)] * 2)
    path = tmp_path / "missing.json"
    decision = decide_case_history(rule, b, c, previous=path)
    assert refused(decision, rule)
    (reason,) = decision.reasons
    assert reason.startswith("the previous decision cannot be read: ") and path.name in reason


def test_every_field_of_an_earlier_look_is_checked(tmp_path: Path) -> None:
    # The PASS side has crossed in round 5 and waits, because no PASS or BLOCK comes before round 6.
    rule = rule_for(50, 40)
    b, c = write(tmp_path / "runs", [uniform(rule, TIE)] * 6)
    good = decide_case_history(rule, b[:5], c[:5])
    first, last = good.history[0], good.history[-1]
    assert (last.pass_hold, last.block_hold) == ("round", None)
    others: dict[str, Any] = dict(
        round=6,
        errored_pairs=1,
        pass_wealth=last.block_wealth,
        pass_crossed=False,
        pass_hold=None,
        block_wealth=last.pass_wealth,
        block_crossed=True,
        block_hold="round",
        verdict=Verdict.PASS,
    )
    assert set(others) == set(CaseHistoryLook.model_fields)
    path = save(tmp_path / "previous.json", good)
    decision = decide_case_history(rule, b, c, previous=path)
    assert decision.verdict is Verdict.PASS and decision.previous_sha256 == good.record_sha256
    for name, value in [*others.items(), ("pass_hold", "lead"), ("pass_hold", "spread")]:
        look = last.model_copy(update={name: value})
        assert look != last, name
        changed = good.model_copy(update={"history": (*good.history[:-1], look)})
        assert not changed.validate_seal(), name
        save(path, resealed(good, history=changed.history))
        assert refused(decide_case_history(rule, b, c, previous=path), rule), name
    # A record of the first form of this rule has no holds. Every field has to be there.
    for name in others:
        fields = first.model_dump(mode="json", exclude={name})
        with pytest.raises(ValidationError, match=name):
            CaseHistoryLook.model_validate(fields)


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
        assert refused(decide_case_history(rule, baseline, candidate), rule)
    decision = invalid_case_history_decision("the reason")
    assert decision.validate_seal() and decision.rule is None
    assert ch.render_replay(decision) == "VERDICT: ERROR (exit 3)\nthe reason"


# --- text --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("cell", "verdict", "sentence", "wealths"),
    [
        (
            TIE,
            "PASS (exit 0)",
            "PASS: on these 50 tasks the new version is not worse than the old one by more than "
            "the allowed loss of 1/10, 10 points. It does not say the new version is better.",
            "PASS wealth 3.87077e+8, BLOCK wealth 1.67994e-7",
        ),
        (
            LOSS,
            "BLOCK (exit 1)",
            "BLOCK: on these 50 tasks the new version is worse than the old one by more than the "
            "allowed loss of 1/10, 10 points.",
            "PASS wealth 1.00000e-120, BLOCK wealth 3.13699e+48",
        ),
    ],
)
def test_the_text_of_a_decision(
    tmp_path: Path, cell: Cell, verdict: str, sentence: str, wealths: str
) -> None:
    rule = rule_for(50, 40)
    decision = replay(rule, tmp_path, [uniform(rule, cell)] * 6)
    last = decision.history[-1]
    lines = [
        f"VERDICT: {verdict}",
        "This covers the 50 tasks you gave. Behaviour that no task tests is not covered.",
        sentence,
        "Case-history rule (arci-change/9), experimental: margin 1/10, 10 points; "
        "no PASS or BLOCK before round 6; 50 tasks; 40 planned rounds.",
        *last.reasons(rule),
        f"Rule SHA-256: {rule.digest()}",
        f"Evaluated through round 6 of 40. {wealths}. "
        "Each wealth measures the evidence for one verdict. "
        "It starts at 1, and a verdict needs 40.",
    ]
    assert ch.render_case_history(decision).split("\n") == lines
    assert ch.render_case_history(decision, markdown=True).split("\n") == lines
    full = ch.render_replay(decision)
    assert full.startswith("\n".join(lines)) and full.endswith(ch.assumptions())


@pytest.mark.parametrize(
    ("record", "shown"),
    [
        ("4.41900e+01", "44.1900"),
        ("1.00000e+00", "1.00000"),
        ("7.15745e+04", "71574.5"),
        ("1.33060e-05", "0.0000133060"),
        ("2.97267e-17", "2.97267e-17"),
        ("0.00000e+00", "0.00000"),
    ],
)
def test_a_wealth_is_printed_for_a_reader(record: str, shown: str) -> None:
    assert ch.readable_wealth(record) == shown and Fraction(shown) == Fraction(record)


OPEN = "INCONCLUSIVE: after {} rounds the runs do not decide either way. "
STRONG = (
    "No decision: the evidence for {} has reached the needed strength (a wealth of 40, now or in "
    "an earlier round), but "
)
TOGETHER = (
    "whole launches went up and down together, more than we would expect if each task varied on "
    "its own. This can be chance. It can also mean that something touches many tasks at once, such "
    "as a service with good and bad minutes or a judge model that changes. The rule cannot tell "
    "the two apart, so it waits."
)


def test_the_text_without_a_decision(tmp_path: Path) -> None:
    rule = rule_for(1, 40, "1/8")
    text = ch.render_case_history(replay(rule, tmp_path / "open", [uniform(rule, TIE)] * 3))
    answer = "That is an answer, not a failure: there is not enough evidence yet."
    assert OPEN.format(3) + answer in text.splitlines()
    assert "margin 1/8; no PASS or BLOCK before round 6; 1 task; 40 planned rounds." in text
    assert (
        "No decision: there is not enough evidence for PASS or for BLOCK "
        "(neither wealth has reached 40)." in text.splitlines()
    )
    broken = [uniform(rule, ("error", "pass"))] * 2
    text = ch.render_case_history(replay(rule, tmp_path / "error", broken))
    assert text.startswith("VERDICT: ERROR (exit 3)\nERROR: the campaign could not be completed")
    assert "At round 2, 2 errored pairs exceeded the registered tolerance of 1." in text
    assert "This covers" not in text


@pytest.mark.parametrize(
    ("cells", "reasons"),
    [
        ([TIE] * 3, [STRONG.format("PASS") + "this rule gives no PASS or BLOCK before round 6."]),
        ([LOSS] * 5, [STRONG.format("BLOCK") + "this rule gives no PASS or BLOCK before round 6."]),
        ([TIE, FAIL_TIE] * 3, [STRONG.format("PASS") + TOGETHER]),
        (
            [TIE] * 5 + [LOSS],
            [
                STRONG.format("BLOCK") + TOGETHER,
                STRONG.format("PASS")
                + "all rounds together do not show a loss below the margin of 1/10.",
            ],
        ),
        (
            [LOSS] * 2 + [GAIN] * 4,
            [
                STRONG.format("BLOCK")
                + "all rounds together do not show a loss above the margin of 1/10.",
                STRONG.format("PASS") + TOGETHER,
            ],
        ),
    ],
)
def test_the_text_says_why_a_side_waits(
    tmp_path: Path, cells: list[Cell], reasons: list[str]
) -> None:
    rule = rule_for(50, 40)
    decision = replay(rule, tmp_path, [uniform(rule, cell) for cell in cells])
    assert decision.verdict is Verdict.INCONCLUSIVE and list(decision.reasons) == reasons
    for markdown in (False, True):
        lines = ch.render_replay(decision, markdown=markdown).splitlines()
        assert lines[2] == OPEN.format(len(cells)) + "That is an answer, not a failure."
        assert lines[4 : 4 + len(reasons)] == reasons


def test_text_from_outside_is_escaped(tmp_path: Path) -> None:
    rule = rule_for(1, 40)
    absent = tmp_path / "<b>\x1b[31m.csv"
    decision = decide_case_history(rule, [absent], [absent])
    assert refused(decision, rule)
    assert "\x1b" not in ch.render_case_history(decision)
    assert "<b>" not in ch.render_replay(decision, markdown=True)


def test_a_round_with_many_errored_pairs_is_named(tmp_path: Path) -> None:
    rule = rule_for(20, 40, "1/50")
    broken = uniform(rule, TIE) | dict.fromkeys(rule.tasks[:4], ("error", "pass"))
    rounds = [uniform(rule, TIE), broken, uniform(rule, TIE)]
    decision = replay(rule, tmp_path, rounds)
    assert [look.errored_pairs for look in decision.history] == [0, 4, 4]
    flags = ch.errored_flags(decision.history)
    assert len(flags) == 1 and flags[0].startswith("Round 2 had 4 errored pairs, more than three ")
    assert "Lost results alone do not break the 2.5% limit on wrong verdicts" in flags[0]
    assert ch.render_case_history(decision).endswith(flags[0])
    # Exactly three times the median is not more than that.
    for errors, named in ((3, 0), (4, 1)):
        some = [
            uniform(rule, TIE) | dict.fromkeys(rule.tasks[:n], ("error", "pass"))
            for n in (1, 1, errors)
        ]
        history = replay(rule, tmp_path / str(errors), some).history
        assert len(ch.errored_flags(history)) == named


LEFT_OUT = "The list of tasks that got worse on their own leaves out errored pairs."


def test_errored_pairs_of_a_listed_task_are_named(tmp_path: Path) -> None:
    """A task whose wins all got lost looks worse. The list itself counts only graded pairs."""
    rule = rule_for(100, 40, "1/100")
    lost: Cell = ("error", "pass")
    rounds = [uniform(rule, TIE, t0000=(LOSS, lost)[r % 2]) for r in range(40)]
    decision = replay(rule, tmp_path / "a", rounds)
    assert decision.verdict is Verdict.INCONCLUSIVE
    for text in (ch.render_replay(decision), ch.render_replay(decision, markdown=True)):
        assert "  t0000: 20 losses, 0 wins" in text.splitlines()
        assert LEFT_OUT + " The tasks in it had 20. If wins get lost more often than" in text
    # Not if the errors are in tasks that are not listed, and not without any.
    others = [uniform(rule, TIE, t0000=LOSS, t0001=lost if r < 20 else TIE) for r in range(40)]
    clean = [uniform(rule, TIE, t0000=LOSS)] * 20
    for name, runs in (("b", others), ("c", clean)):
        decision = replay(rule, tmp_path / name, runs)
        assert "t0000: " in ch.render_replay(decision) and decision.verdict is not Verdict.ERROR
        assert LEFT_OUT not in ch.render_replay(decision)
    # An ERROR has no list.
    many = uniform(rule, TIE) | dict.fromkeys(rule.tasks[:41], lost)
    error = replay(rule, tmp_path / "d", [*rounds[:31], many])
    assert error.verdict is Verdict.ERROR and "t0000: " not in ch.render_replay(error)
    assert LEFT_OUT not in ch.render_replay(error)


def test_an_earlier_crossing_is_named_if_the_wealth_fell_since(tmp_path: Path) -> None:
    rule = rule_for(1500, 40, "1/50")
    rounds = [TIE] + [LOSS] * 4 + [GAIN] * 16
    decision = replay(rule, tmp_path / "zero", [uniform(rule, cell) for cell in rounds])
    assert decision.verdict is Verdict.PASS and decision.last_round_evaluated == 21
    line = (
        "The PASS wealth first reached 40 in round 1. That still counts when the wealth falls "
        "later."
    )
    lines = ch.render_case_history(decision).splitlines()
    (at,) = [i for i, text in enumerate(lines) if "PASS wealth 0.00000, BLOCK wealth 6.2" in text]
    assert lines[at + 1] == line
    waiting = replay(rule, tmp_path / "open", [uniform(rule, cell) for cell in rounds[:20]])
    clear = replay(rule, tmp_path / "clear", [uniform(rule, TIE)] * 6)
    assert waiting.verdict is Verdict.INCONCLUSIVE and clear.verdict is Verdict.PASS
    # Next to a PASS, a BLOCK wealth that has reached 40 is explained too. In clear it has not.
    also = (
        "The BLOCK wealth has reached 40 too, now or in an earlier round. But all rounds together "
        "do not show a loss above the margin, so there is no BLOCK."
    )
    assert lines[at + 2] == also and also not in ch.render_case_history(clear)
    blocked = [uniform(rule, cell) for cell in [TIE] + [LOSS] * 5]
    text = ch.render_case_history(replay(rule, tmp_path / "blocked", blocked))
    assert text.startswith("VERDICT: BLOCK")
    assert also.replace("BLOCK", "PASS").replace("above", "below") in text.splitlines()
    for other in (waiting, clear):
        assert "first reached" not in ch.render_case_history(other)
    assert ch.past_crossing("BLOCK", [("1", False, "50", True), ("1", False, "39.9999", True)]) == [
        line.replace("PASS", "BLOCK")
    ]
    assert not ch.past_crossing("BLOCK", [("1", False, "9", False), ("0", False, "40.0000", True)])
    # Without a verdict there is nothing to explain, whatever the wealth did.
    fell = [("50", True, "50", True), ("1", True, "1", True)]
    assert ch.past_crossing("INCONCLUSIVE", fell) == ch.past_crossing("ERROR", fell) == []


def test_the_markdown_has_every_task(tmp_path: Path) -> None:
    rule = build_rule("suite", ["a|b", "<b>", "steady"], 40, margin="1/2")
    cells = [{"a|b": LOSS, "<b>": ("error", "pass"), "steady": TIE}, uniform(rule, GAIN)]
    text = ch.render_replay(replay(rule, tmp_path, cells), markdown=True)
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
    words = ch.assumptions()
    for part in (
        "before the first evaluated launch",
        "the result of one task must not depend on the results of the other tasks, given the "
        "earlier rounds",
        "same side of the margin in every round, whichever version runs first",
        "at most 2.5%",
        "this limit needs independent tasks",
        "If whole launches have good and bad moments of their own",
        "then waits with its verdict",
        "up to 4% of the campaigns",
        "cannot see a cause that was the same in every round so far",
        "a bad time that lasts for several rounds",
        "a slow drift",
        "a few bad launches that hit one version again and again",
        "down only while the new version runs looks like a loss",
        "down for the old version or for both, it hides a loss",
        "a wrong PASS can be much more frequent too, and waiting may not stop it",
        "moves across the margin during the campaign",
        "another campaign on the same tasks",
    ):
        assert part in words

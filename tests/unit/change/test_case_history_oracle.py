"""Record 0049, acceptance items 2 to 7: the case history rule against its contract.

- Items 2 and 6: random campaigns give the same wealths, crossings, holds and verdicts in the
  module and in the oracle, which is written from the contract alone, in exact fractions.
- Items 3, 4 and 7: no factor is too small, and the exact expected value of a round never grows
  while the claim of a side is false, whichever pairs an opponent loses after seeing the results.
- Item 5: 4,000 simulated campaigns for each setting, with a mean loss of exactly the margin.
  Results are drawn with exact chances in 256ths. A fast floating point version finds the
  campaigns that reach 40, and the module plays those again.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from copy import deepcopy
from dataclasses import dataclass
from fractions import Fraction
from itertools import islice, product
from math import ceil, log2, prod, sqrt
from random import Random
from typing import Literal

import pytest

from arci import change_case_history as ch
from arci.schema import Verdict
from arci.suite_stats import SuitePlanError
from tests.unit.change.case_history_oracle import (
    CLAIM,
    SIDES,
    SIGN,
    SMALLEST,
    STEP,
    UNIT,
    Graded,
    Hold,
    OracleLook,
    Pair,
    Side,
    after_round,
    campaign,
    centres,
    chance,
    factor,
    graded,
    missing,
    slopes,
    total,
    waits,
)

LOSS, GAIN = (1, 0), (0, 1)
RESULTS: tuple[Graded, ...] = (LOSS, (0, 0), (1, 1), GAIN)
Law = tuple[int, int, int, int]  # how often each of RESULTS comes up, in 20ths
MARGINS = tuple(Fraction(m) for m in ("1/50", "1/20", "1/10", "3/10", "1/2", "9/10"))


def random_law(rng: Random) -> Law:
    """A case that always does the same, or one that changes."""
    if rng.random() < 0.5:
        always = rng.choice((0, 1, 2, 2, 2, 3))
        return (20 * (always == 0), 20 * (always == 1), 20 * (always == 2), 20 * (always == 3))
    a, b, c = sorted(rng.randint(0, 20) for _ in range(3))
    return a, b - a, c - b, 20 - c


def random_laws(rng: Random, cases: int) -> list[Law]:
    """In some campaigns, half of the cases always lose, or always gain."""
    lean = rng.choice((None, None, (20, 0, 0, 0), (0, 0, 0, 20)))
    return [lean if lean and rng.random() < 0.5 else random_law(rng) for _ in range(cases)]


def random_round(rng: Random, laws: Sequence[Law], errored: float) -> list[Pair]:
    return [None if rng.random() < errored else rng.choices(RESULTS, law)[0] for law in laws]


def random_campaign(rng: Random, cases: int, rounds: int) -> list[list[Pair]]:
    """Separate cases. In some campaigns they change half way, or a whole launch fails."""
    laws = random_laws(rng, cases)
    turn = rng.randint(1, rounds) if rng.random() < 0.5 else rounds
    bad = rng.choice((0, 0, 0.1, 0.4))  # how often a launch fails as a whole
    errored = rng.choice((0, 0, 0.004, 0.02))
    drawn: list[list[Pair]] = []
    for r in range(rounds):
        if r == turn:
            laws = random_laws(rng, cases)
        old_up, new_up = rng.random() >= bad, rng.random() >= bad
        drawn.append(
            [
                pair and (pair[0] * old_up, pair[1] * new_up)
                for pair in random_round(rng, laws, errored)
            ]
        )
    return drawn


def state(cases: int, max_rounds: int, margin: Fraction) -> ch.CaseHistoryState:
    names = [f"case-{i:03}" for i in range(cases)]
    return ch.CaseHistoryState(ch.build_rule("oracle", names, max_rounds, margin=str(margin)))


# --- items 2 and 6: the same wealths, holds and verdicts --------------------------------------


def compare(
    margin: Fraction, max_rounds: int, rounds: Sequence[Sequence[Pair]]
) -> list[OracleLook]:
    """Advance the module and the oracle together. The looks of the oracle."""
    module = state(len(rounds[0]), max_rounds, margin)
    looks = campaign(margin, max_rounds, rounds)
    for expected, pairs in zip(looks, rounds, strict=True):
        look = module.advance(pairs)
        assert (look.round, look.errored_pairs) == (expected.round, expected.errored_pairs)
        crossed: dict[Side, bool] = {"pass": look.pass_crossed, "block": look.block_crossed}
        hold: dict[Side, Hold | None] = {"pass": look.pass_hold, "block": look.block_hold}
        shown: dict[Side, str] = {"pass": look.pass_wealth, "block": look.block_wealth}
        for side in SIDES:
            assert module.wealth(side) == expected.wealth[side]
            a, b = module.sides[side].accounts
            assert (a * UNIT, b * UNIT) == expected.accounts[side]
            cut = Fraction(shown[side])
            assert cut <= expected.wealth[side] <= cut * Fraction(100_001, 100_000)
        assert crossed == expected.crossed
        assert hold == expected.hold
        assert look.verdict is expected.verdict
    return looks


@pytest.mark.parametrize("seed", range(6))
def test_random_campaigns_agree_with_the_oracle(seed: int) -> None:
    rng = Random(49_000 + seed)
    verdicts: set[Verdict] = set()
    holds: set[tuple[Side, Hold | None]] = set()
    for _ in range(60):
        max_rounds = rng.randint(6, 40)
        rounds = random_campaign(rng, rng.randint(1, 12), max_rounds)
        looks = compare(rng.choice(MARGINS), max_rounds, rounds)
        verdicts.add(looks[-1].verdict)
        holds |= {(side, look.hold[side]) for look in looks for side in SIDES}
    assert verdicts == set(Verdict)
    assert holds >= set(product(SIDES, ("round", "spread", None)))


@pytest.mark.parametrize("margin", MARGINS)
def test_larger_campaigns_agree_with_the_oracle(margin: Fraction) -> None:
    rng = Random(f"49050 {margin}")
    for cases in (40, 60, 100):
        max_rounds = rng.randint(20, 40)
        compare(margin, max_rounds, random_campaign(rng, cases, max_rounds))


@pytest.mark.parametrize(
    ("side", "margin", "even"), [("pass", Fraction(1, 2), 24), ("block", Fraction(1, 5), 10)]
)
def test_a_side_that_loses_its_lead_waits(side: Side, margin: Fraction, even: int) -> None:
    """Six rounds on its side, then every pair is against it. The lead is 0 after round `even`."""
    good, bad = (GAIN, LOSS) if side == "pass" else (LOSS, GAIN)
    looks = compare(margin, 30, [*[[good] * 5] * 6, *[[bad] * 5] * 24])
    holds = [look.hold[side] for look in looks]
    assert holds[4:6] == ["round", None]
    assert holds[even - 2 : even + 1] == ["spread", "lead", "lead"]


def test_an_account_that_ends_at_0_agrees_with_the_oracle() -> None:
    rng = Random(49_060)
    law: Law = (15, 0, 0, 5)
    rounds = [random_round(rng, [law] * 200, 0) for _ in range(40)]
    looks = compare(Fraction(1, 50), 40, rounds)
    assert looks[-1].wealth["pass"] == 0


@pytest.mark.parametrize("side", SIDES)
def test_a_round_from_any_two_accounts_agrees_with_the_oracle(side: Side) -> None:
    """In real campaigns, B is 0 long before the wealth is below 10^-100. Here it is not."""
    rng = Random(49_065)
    changing: list[Law] = [(8, 2, 2, 8)] * 60
    small = 0
    for power in range(-119, 3, 2):
        module = state(60, 40, Fraction(1, 20))
        past: list[list[Graded]] = []
        for _ in range(rng.randint(2, 6)):
            past.append(graded(side, random_round(rng, changing, 0)))
            module.advance(past[-1])
        now = graded(side, random_round(rng, changing, 0.02))
        a, b = (rng.randrange(1, 100) * Fraction(10) ** power for _ in range(2))
        small += a + b < Fraction(1, 10**100)
        one = module.sides[side]
        one.accounts = int(a / UNIT), int(b / UNIT)
        module.advance(now)
        after = after_round(side, Fraction(1, 20), 40, past, (a, b), now)
        assert (one.accounts[0] * UNIT, one.accounts[1] * UNIT) == after
    assert small > 5


@pytest.mark.parametrize(("pair", "side"), [(GAIN, "pass"), (LOSS, "block")])
def test_too_many_errored_pairs_win_over_a_wealth_that_crosses(pair: Graded, side: Side) -> None:
    """Two errored pairs are allowed here. There are three, or two."""
    clear: list[Pair] = [pair] * 20
    for errored, verdict in ((3, Verdict.ERROR), (2, Verdict[side.upper()])):
        last: list[Pair] = [*clear[errored:], *[None] * errored]
        look = compare(Fraction(1, 10), 6, [*[clear] * 5, last])[-1]
        assert look.crossed[side]
        assert look.hold[side] is None
        assert look.verdict is verdict


def test_waiting_agrees_with_the_oracle_whether_a_side_has_crossed_or_not() -> None:
    """Few cases and rounds, so that every comparison also meets two equal numbers.

    The two leads add up to minus twice the errored pairs. So the sides never have a verdict at
    the same round end, and the order of BLOCK and PASS cannot matter.
    """
    rng = Random(49_070)
    for _ in range(800):
        max_rounds, cases = rng.randint(6, 16), rng.randint(1, 4)
        margin = rng.choice(MARGINS)
        module = state(cases, max_rounds, margin)
        past: dict[Side, list[list[Graded]]] = {side: [] for side in SIDES}
        for pairs in random_campaign(rng, cases, max_rounds):
            module.advance(pairs)
            holds: list[Hold | None] = []
            for side in SIDES:
                past[side].append(graded(side, pairs))
                one = module.sides[side]
                one.crossed = True
                holds.append(one.hold())
                assert holds[-1] == waits(side, margin, max_rounds, past[side])
            assert any(holds)


@pytest.mark.parametrize("side", SIDES)
def test_a_side_crosses_at_exactly_40_after_rounding(side: Side) -> None:
    """The accounts before a round are chosen so that it ends at 40, or one unit of A below."""
    rng = Random(49_080)
    margin, best = Fraction(1, 10), graded("block" if side == "pass" else "pass", [None] * 3)
    for goal in (Fraction(CLAIM), CLAIM - UNIT / 4) * 10:
        module = state(3, 40, margin)
        past = [rng.choices(RESULTS, k=3) for _ in range(rng.randint(0, 8))]
        for pairs in past:
            module.advance(pairs)
        a = b = Fraction(rng.randrange(20, 30))
        while (now := total(after := after_round(side, margin, 40, past, (a, b), best))) != goal:
            step = ceil(4 * (goal - now) * a / after[0] / UNIT)
            a += step * UNIT
            if abs(step) < 3:  # one unit more of A may jump over the goal, so take another B
                b += rng.randrange(1000) * UNIT
        one = module.sides[side]
        one.accounts = int(a / UNIT), int(b / UNIT)
        one.crossed = False
        module.advance(best)
        assert module.wealth(side) == goal
        assert one.crossed == (goal == CLAIM)


@pytest.mark.parametrize("margin", MARGINS)
def test_the_plan_agrees_with_the_oracle(margin: Fraction) -> None:
    """The first verdict of a campaign in which every pair is the same."""
    rng = Random(f"49090 {margin}")
    for _ in range(4):
        cases, max_rounds = rng.randint(1, 30), rng.randint(6, 40)
        first: dict[tuple[Graded, Verdict], int | None] = {}
        for pair in (LOSS, (1, 1), GAIN):
            looks = campaign(margin, max_rounds, [[pair] * cases] * max_rounds)
            for verdict in (Verdict.BLOCK, Verdict.PASS):
                ends = (look.round for look in looks if look.verdict is verdict)
                first[pair, verdict] = next(ends, None)
        rule = state(cases, max_rounds, margin).rule
        assert rule.floors() == {
            "earliest_block_round": first[LOSS, Verdict.BLOCK],
            "earliest_pass_round": first[GAIN, Verdict.PASS],
            "never_differs_pass_round": first[(1, 1), Verdict.PASS],
        }
        if first[(1, 1), Verdict.PASS] is None:
            with pytest.raises(SuitePlanError):
                rule.check_plan()
        else:
            rule.check_plan()


# --- items 3, 4 and 7: the expected value of one round ------------------------------------------


def false_claims(rng: Random, laws: Sequence[Law]) -> tuple[Fraction, list[Side]]:
    """A margin, mostly the mean loss itself, and the sides whose claim is then false."""
    loss = Fraction(sum(law[0] - law[3] for law in laws), 20 * len(laws))
    margin = loss if 0 < loss < 1 and rng.random() < 0.8 else rng.choice(MARGINS)
    return margin, [side for side in SIDES if SIGN[side] * (margin - loss) <= 0]


def test_no_round_of_the_oracle_is_expected_to_grow() -> None:
    """Any past, also one that these laws would never give, and any wealth."""
    rng = Random(49_100)
    at_most: dict[tuple[Side, int], Fraction] = {}
    for _ in range(3000):
        laws = [random_law(rng) for _ in range(rng.randint(1, 12))]
        margin, sides = false_claims(rng, laws)
        max_rounds = rng.randint(6, 40)
        complete = rng.randrange(max_rounds)
        wide = rng.random() < 0.5
        sums = [
            rng.choice((-complete, 0, complete)) if wide else rng.randint(-complete, complete)
            for _ in laws
        ]
        # A case with the sum S has |S| differing pairs, or two more for each loss with a gain.
        differing = sum(abs(own) + 2 * rng.randint(0, (complete - abs(own)) // 2) for own in sums)
        middle = centres(sums, complete)
        assert sum(middle) == 0
        v = chance(sums, differing, complete)
        assert v > 0
        h = missing(rng.randrange(1, 10**6) * Fraction(10) ** rng.randint(-120, -4))
        means = [Fraction(law[3] - law[0], 20) for law in laws]
        for side in sides:
            chosen = slopes(side, margin, middle, v, max_rounds - complete, h)
            for account, (q, smallest) in enumerate(zip(chosen, SMALLEST, strict=True)):
                factors = [factor(side, q, margin, d, c) for c in middle for d in (-1, 0, 1)]
                assert min(factors) >= smallest
                # Independent factors, each linear in d: the product of the factors at each mean.
                expected = prod(
                    factor(side, q, margin, mean, c) for mean, c in zip(means, middle, strict=True)
                )
                assert expected <= 1
                if q:
                    seen = at_most.get((side, account), Fraction(0))
                    at_most[side, account] = max(seen, Fraction(expected))
    # The bound is close for each side and account, so the check is not empty.
    assert len(at_most) == 4
    assert min(at_most.values()) > Fraction(99, 100)


@pytest.mark.parametrize("side", SIDES)
def test_a_slope_is_lowered_only_as_much_as_needed(side: Side) -> None:
    rng = Random(49_150)
    lowered = [0, 0]
    for _ in range(500):
        cases, complete, left = rng.randint(1, 12), rng.randint(0, 20), rng.randint(1, 20)
        middle = centres([rng.randint(-complete, complete) for _ in range(cases)], complete)
        margin, v = rng.choice(MARGINS), Fraction(rng.randint(1, 100), 200)
        h = rng.randrange(1, 2000)
        free = (1 / (20 * v), 13 * h / (600 * cases * left * v))  # q_A, and q_B squared
        for account, q in enumerate(slopes(side, margin, middle, v, left, h)):
            assert (q / STEP).denominator == 1
            assert q ** (1 + account) <= free[account]
            if (q + STEP) ** (1 + account) <= free[account]:  # so it was lowered
                lowered[account] += 1
                worst = -SIGN[side]
                factors = [factor(side, q + STEP, margin, worst, c) for c in middle]
                assert min(factors) < SMALLEST[account]
    assert min(lowered) > 50


def test_no_round_of_the_module_is_expected_to_grow() -> None:
    """An opponent sees all results of the round and then may lose any pairs. It never helps."""
    rng = Random(49_200)
    for _ in range(100):
        laws = [random_law(rng) for _ in range(rng.randint(1, 3))]
        margin, sides = false_claims(rng, laws)
        max_rounds = rng.randint(6, 40)
        past = state(len(laws), max_rounds, margin)
        for _ in range(rng.randrange(max_rounds)):
            past.advance(random_round(rng, laws, rng.choice((0, 0.05, 0.3))))
        after: dict[tuple[Pair, ...], dict[Side, tuple[int, int]]] = {}
        for pairs in product((*RESULTS, None), repeat=len(laws)):
            if (0, 0) in pairs:
                continue  # the wealths see no difference between (0, 0) and (1, 1)
            now = deepcopy(past)
            now.advance(pairs)
            after[pairs] = {side: now.sides[side].accounts for side in SIDES}
        chances = [
            {LOSS: Fraction(a, 20), (1, 1): Fraction(b + c, 20), GAIN: Fraction(d, 20)}
            for a, b, c, d in laws
        ]
        for side, account in product(sides, (0, 1)):
            expected = Fraction(0)
            for pairs in product((LOSS, (1, 1), GAIN), repeat=len(laws)):
                kept = after[pairs][side][account]
                lost = product(*((pair, None) for pair in pairs))
                assert kept == max(after[choice][side][account] for choice in lost)
                expected += kept * prod(
                    chance_of[pair] for chance_of, pair in zip(chances, pairs, strict=True)
                )
            assert expected <= past.sides[side].accounts[account]


@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize("margin", MARGINS)
def test_results_that_decide_which_pairs_fail_do_not_help(side: Side, margin: Fraction) -> None:
    """After each round of two cases an opponent sees both results and picks the failing pairs.

    The mean loss is exactly the margin. The best expected wealth after three rounds is still at
    most 1.
    """
    lean = min(Fraction(1, 5), (1 - margin) / 2)
    means = (-margin - lean, -margin + lean)
    laws = [{LOSS: (1 - mean) / 2, GAIN: (1 + mean) / 2} for mean in means]

    def best(now: ch.CaseHistoryState) -> Fraction:
        """The largest wealth that the opponent can expect after round 3."""
        if now.round == 3:
            return now.wealth(side)
        ends: dict[tuple[Pair, ...], Fraction] = {}
        for pairs in product((LOSS, GAIN, None), repeat=2):
            after = deepcopy(now)
            after.advance(pairs)
            ends[pairs] = best(after)
        return sum(
            (
                laws[0][a]
                * laws[1][b]
                * max(ends[pairs] for pairs in product((a, None), (b, None)))
                for a, b in product((LOSS, GAIN), repeat=2)
            ),
            Fraction(0),
        )

    assert Fraction(8, 10) < best(state(2, 6, margin)) <= 1


# --- item 5: how often a wrong verdict comes out ------------------------------------------------

CAMPAIGNS = 4000
CHECKED = 5  # campaigns of each setting in which the fast version is compared with the oracle
LIMIT = 0.025 + 3 * sqrt(0.025 * 0.975 / CAMPAIGNS)


@dataclass(frozen=True)
class Setting:
    """Cases as (losses, gains) in 256ths. Their mean loss is exactly the margin.

    With "turning", each case gets the chances of the next one in every round. With "against",
    the cases with the best past get the worst chances, so every centre is wrong.
    """

    name: str
    margin: Fraction
    rounds: int
    cases: tuple[tuple[int, int], ...]
    seed: int
    order: Literal["fixed", "turning", "against"] = "fixed"


HALF_8 = (
    *((256, 0), (230, 6), (200, 20), (190, 40)),
    *((120, 30), (100, 60), (80, 10), (14, 0)),
)
MIXED_12 = (
    *((20, 60), (30, 50), (40, 40), (18, 10), (46, 30), (44, 20)),
    *((76, 44), (45, 5), (88, 36), (92, 24), (100, 12), (166, 50)),
)
SETTLED_40 = (
    *((0, 0),) * 28,
    *((256, 0),) * 4,
    (0, 256),
    *((40, 140), (20, 100), (10, 70), (4, 40), (40, 60), (30, 20), (80, 50)),
)
MIXED_40 = tuple(
    (gain + 24 + 4 * (i * 37 % 41 - 20), gain) for i in range(40) for gain in (56 + i * 23 % 20,)
)
SETTINGS = (
    Setting("8-half", Fraction(1, 2), 12, HALF_8, 49_300),
    Setting("12-mixed", Fraction(1, 8), 40, MIXED_12, 49_301),
    Setting("12-against", Fraction(1, 8), 40, MIXED_12, 49_302, "against"),
    Setting("12-turning", Fraction(1, 8), 40, MIXED_12, 49_303, "turning"),
    Setting("40-settled", Fraction(1, 20), 40, SETTLED_40, 49_304),
    Setting("40-mixed", Fraction(1, 10), 20, MIXED_40, 49_305),
)


def drawn_campaigns(setting: Setting) -> Iterator[list[list[int]]]:
    """Every round of every campaign. A number is the place of a pair in RESULTS."""
    rng = Random(setting.seed)
    n = len(setting.cases)
    laws = sorted(setting.cases, key=lambda case: case[1] - case[0])  # the worst case first
    columns: list[bytes] = []
    for loss, gain in laws:
        table = bytes(
            0 if v < loss else 3 if v < loss + gain else 1 + (v % 4 > 0) for v in range(256)
        )
        columns.append(rng.randbytes(CAMPAIGNS * setting.rounds).translate(table))
    rows = zip(*columns, strict=True)
    for _ in range(CAMPAIGNS):
        rounds = [list(row) for row in islice(rows, setting.rounds)]
        if setting.order == "turning":
            rounds = [row[r % n :] + row[: r % n] for r, row in enumerate(rounds)]
        elif setting.order == "against":
            sums = [0] * n
            for r, row in enumerate(rounds):
                best_first = sorted(range(n), key=sums.__getitem__, reverse=True)
                rounds[r] = [row[best_first.index(i)] for i in range(n)]
                sums = [own + (d == 3) - (d == 0) for own, d in zip(sums, rounds[r], strict=True)]
        yield rounds


def fast_campaign(margin: float, rounds: Sequence[Sequence[int]]) -> list[tuple[float, float]]:
    """The wealths (PASS, BLOCK) at each round end, with the formulas of the contract."""
    n = len(rounds[0])
    sums, changed = [0] * n, 0
    accounts = [1.0] * 4
    looks: list[tuple[float, float]] = []
    even = 1e-9  # so that a whole number is not rounded down to the one before
    for t, row in enumerate(rounds):
        mean, first = sum(sums) / n, 0.1 + changed / n
        v = (first - sum(x * x for x in sums) / (n * t)) / t if t > 1 else first / (t + 1)
        now = [(k == 3) - (k == 0) for k in row]
        # d_i - S_i / (t + 2). Only this part of a factor differs from case to case.
        own = [d - x / (t + 2) for d, x in zip(now, sums, strict=True)]
        for k, (s, extreme) in enumerate(((1, max(sums)), (-1, min(sums)))):
            w = 1 - s * margin + s * (extreme - mean) / (t + 2)
            wealth = accounts[2 * k] / 4 + accounts[2 * k + 1] * 3 / 4
            h = int(64 * log2(40 / max(wealth, 1e-100))) + 1 if wealth <= 40 else 0
            free = 1 / (20 * v), sqrt(13 * h / (600 * n * (len(rounds) - t) * v))
            for j, q in enumerate((min(free[0], 0.7 / w), min(free[1], 0.95 / w))):
                slope = s * int(4096 * q + even) / 4096
                base = 1 + slope * (margin + mean / (t + 2))
                accounts[2 * k + j] *= prod([base + slope * x for x in own])
        sums = [x + d for x, d in zip(sums, now, strict=True)]
        changed += n - now.count(0)
        looks.append((accounts[0] / 4 + accounts[1] * 3 / 4, accounts[2] / 4 + accounts[3] * 3 / 4))
    return looks


def simulate(setting: Setting) -> tuple[dict[Side, int], dict[Verdict, int]]:
    """How many campaigns reach 40 on each side at any round end, and how many get each verdict."""
    reached = dict.fromkeys(SIDES, 0)
    verdicts = dict.fromkeys(Verdict, 0)
    for index, codes in enumerate(drawn_campaigns(setting)):
        looks = fast_campaign(float(setting.margin), codes)
        # A wealth within rounding of 40 is looked at as well.
        close = max(max(look) for look in looks) >= CLAIM * (1 - 1e-6)
        if index >= CHECKED and not close:
            continue
        rounds = [[RESULTS[code] for code in row] for row in codes]
        if index < CHECKED:
            for (passed, block), look in zip(
                looks, compare(setting.margin, setting.rounds, rounds), strict=True
            ):
                assert passed == pytest.approx(float(look.wealth["pass"]), rel=1e-9)
                assert block == pytest.approx(float(look.wealth["block"]), rel=1e-9)
        exact = state(len(setting.cases), setting.rounds, setting.margin)
        for pairs in rounds:
            exact.advance(pairs)
        for side in SIDES:
            reached[side] += exact.sides[side].crossed
        verdicts[exact.verdict] += 1
    return reached, verdicts


def test_the_settings_have_a_mean_loss_of_exactly_the_margin() -> None:
    for setting in SETTINGS:
        assert all(min(case) >= 0 and sum(case) <= 256 for case in setting.cases)
        lost = sum(loss - gain for loss, gain in setting.cases)
        assert Fraction(lost, 256 * len(setting.cases)) == setting.margin
        assert len(set(setting.cases)) >= 8  # unequal cases


@pytest.mark.parametrize("setting", SETTINGS, ids=[setting.name for setting in SETTINGS])
def test_wrong_verdicts_stay_within_the_limit(setting: Setting) -> None:
    """Both verdicts are wrong here. Reaching 40 at any round end is the harder count."""
    reached, verdicts = simulate(setting)
    for side in SIDES:
        assert 0 < reached[side] / CAMPAIGNS <= LIMIT
        assert 0 < verdicts[Verdict[side.upper()]] <= reached[side]

"""Record 0049, acceptance items 4, 5 and 6: the case history rule against its contract.

- Item 6: random campaigns give the same wealths, crossings and verdicts in the module and in
  the oracle, which is written from the contract alone.
- Item 4: the exact expected wealth of a round never grows while the claim of a side is false.
- Item 5: 4,000 simulated campaigns for each setting, with a mean loss of exactly the margin.
  Results are drawn with exact chances in 256ths. The wealths are floating point, for speed. The
  first campaigns of each setting are checked against the exact oracle.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from copy import deepcopy
from dataclasses import dataclass
from fractions import Fraction
from functools import cache
from itertools import islice, product
from math import prod, sqrt
from random import Random

import pytest

from arci import change_case_history as ch
from arci.schema import Verdict
from tests.unit.change.case_history_oracle import (
    CLAIM,
    SIDES,
    SIGN,
    SMALLEST,
    STARTS,
    OracleLook,
    Pair,
    Side,
    campaign,
    centres,
    factor,
    round_product,
    stake,
)

Law = tuple[int, int, int]  # how often a loss, a tie and a gain come up, as weights
MARGINS = (Fraction(1, 50), Fraction(1, 20), Fraction(1, 10), Fraction(3, 10))


def random_law(rng: Random) -> Law:
    """A case that always does the same, or one that changes."""
    if rng.random() < 0.5:
        return rng.choice(((0, 20, 0), (0, 20, 0), (20, 0, 0), (0, 0, 20)))
    loss, gain = sorted((rng.randint(0, 20), rng.randint(0, 20)))
    return loss, gain - loss, 20 - gain


def random_round(rng: Random, laws: Sequence[Law], errored: float) -> list[Pair]:
    return [None if rng.random() < errored else rng.choices((-1, 0, 1), law)[0] for law in laws]


def state(cases: int, max_rounds: int, margin: Fraction) -> ch.CaseHistoryState:
    names = [f"case-{i:02}" for i in range(cases)]
    return ch.CaseHistoryState(ch.build_rule("oracle", names, max_rounds, margin=str(margin)))


# --- item 6: the same wealths and verdicts ----------------------------------------------------


def compare(margin: Fraction, max_rounds: int, rounds: Sequence[Sequence[Pair]]) -> OracleLook:
    """Advance the module and the oracle together. The last look of the oracle."""
    module = state(len(rounds[0]), max_rounds, margin)
    looks = campaign(margin, max_rounds, rounds)
    for expected, pairs in zip(looks, rounds, strict=True):
        look = module.advance(pairs)
        assert (look.round, look.errored_pairs) == (expected.round, expected.errored_pairs)
        assert look.verdict is expected.verdict
        crossed: dict[Side, bool] = {"pass": look.pass_crossed, "block": look.block_crossed}
        shown: dict[Side, str] = {"pass": look.pass_wealth, "block": look.block_wealth}
        assert crossed == expected.crossed
        for side in SIDES:
            assert module.wealth(side) == expected.wealth[side]
            cut = Fraction(shown[side])
            assert cut <= expected.wealth[side] < cut * Fraction(100_001, 100_000)
    return looks[-1]


@pytest.mark.parametrize("seed", range(6))
def test_random_campaigns_agree_with_the_oracle(seed: int) -> None:
    rng = Random(49_000 + seed)
    verdicts: set[Verdict] = set()
    for _ in range(40):
        margin = rng.choice(MARGINS)
        max_rounds = rng.randint(1, 40)
        laws = [random_law(rng) for _ in range(rng.randint(1, 12))]
        errored = rng.choice((0, 0, 0.004, 0.02))
        rounds = [random_round(rng, laws, errored) for _ in range(max_rounds)]
        verdicts.add(compare(margin, max_rounds, rounds).verdict)
    assert verdicts == set(Verdict)


@pytest.mark.parametrize(("d", "side"), [(1, "pass"), (-1, "block")])
def test_too_many_errored_pairs_win_over_a_wealth_that_crosses(d: int, side: Side) -> None:
    """One errored pair is allowed here, and there are two."""
    look = compare(Fraction(1, 10), 1, [[d] * 18 + [None, None]])
    assert look.crossed[side]
    assert look.verdict is Verdict.ERROR


# --- item 4: the expected wealth of one round ---------------------------------------------------


def false_claims(rng: Random, laws: Sequence[Law]) -> tuple[Fraction, list[Side]]:
    """A margin, mostly the mean loss itself, and the sides whose claim is then false."""
    loss = Fraction(sum(law[0] - law[2] for law in laws), 20 * len(laws))
    margin = loss if 0 < loss < 1 and rng.random() < 0.8 else rng.choice(MARGINS)
    return margin, [side for side in SIDES if SIGN[side] * (margin - loss) <= 0]


def test_no_round_of_the_oracle_is_expected_to_grow() -> None:
    rng = Random(49_100)
    at_most = Fraction(0)
    for _ in range(1500):
        laws = [random_law(rng) for _ in range(rng.randint(1, 12))]
        margin, sides = false_claims(rng, laws)
        complete = rng.randint(0, 39)
        wide = rng.random() < 0.5
        sums = [
            rng.choice((-complete, 0, complete)) if wide else rng.randint(-complete, complete)
            for _ in laws
        ]
        middle = centres(sums, complete)
        assert sum(middle) == 0
        for side, start in product(sides, STARTS):
            q = stake(side, start, margin, middle)
            lowest = min(factor(side, q, margin, d, c) for c in middle for d in (-1, 0, 1))
            assert lowest >= SMALLEST
            assert q == start or lowest == SMALLEST  # never lowered more than needed
            # Independent factors, each linear in d: the product of the factors at each mean.
            means = [Fraction(law[2] - law[0], 20) for law in laws]
            expected = prod(
                factor(side, q, margin, mean, c) for mean, c in zip(means, middle, strict=True)
            )
            assert expected <= 1
            at_most = max(at_most, expected)
    assert at_most > Fraction(99, 100)  # the bound is close, so the check is not empty


def test_no_round_of_the_module_is_expected_to_grow() -> None:
    rng = Random(49_200)
    for _ in range(60):
        laws = [random_law(rng) for _ in range(rng.randint(1, 4))]
        margin, sides = false_claims(rng, laws)
        past = state(len(laws), 40, margin)
        for _ in range(rng.randint(0, 12)):
            past.advance(random_round(rng, laws, 0.05))
        expected = dict.fromkeys(SIDES, Fraction(0))
        for pairs in product((-1, 0, 1), repeat=len(laws)):
            chance = prod(Fraction(law[d + 1], 20) for law, d in zip(laws, pairs, strict=True))
            if chance:
                after = deepcopy(past)
                after.advance(pairs)
                for side in sides:
                    expected[side] += chance * after.wealth(side)
        for side in sides:
            assert expected[side] <= past.wealth(side)


@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize("margin", MARGINS)
def test_results_that_decide_which_pairs_fail_do_not_help(side: Side, margin: Fraction) -> None:
    """After each round of two cases an opponent sees both results and picks the failing pairs.

    The mean loss is exactly the margin. The best expected wealth after four rounds is still at
    most 1, for each start stake.
    """
    lean = Fraction(1, 5)
    means = (-margin - lean, -margin + lean)
    laws = [{-1: (1 - mean) / 2, 1: (1 + mean) / 2} for mean in means]

    @cache
    def best(start: Fraction, sums: tuple[int, int], complete: int) -> Fraction:
        """The most by which the opponent can expect the wealth to grow from here on."""
        if complete == 4:
            return Fraction(1)
        middle = centres(sums, complete)
        total = Fraction(0)
        for a, b in product(*laws):
            choices: list[tuple[Pair, Pair]] = [(a, b), (None, b), (a, None), (None, None)]
            total += (laws[0][a] * laws[1][b]) * max(
                round_product(side, start, margin, middle, pairs)
                * best(start, (sums[0] + (pairs[0] or 0), sums[1] + (pairs[1] or 0)), complete + 1)
                for pairs in choices
            )
        return total

    for start in STARTS:
        assert Fraction(9, 10) < best(start, (0, 0), 0) <= 1


# --- item 5: how often a wrong verdict comes out ------------------------------------------------

CAMPAIGNS = 4000
ROUNDS = 40
CHECKED = 6  # campaigns of each setting that are compared with the exact oracle
LIMIT = 0.025 + 3 * sqrt(0.025 * 0.975 / CAMPAIGNS)


@dataclass(frozen=True)
class Setting:
    """Cases as (losses, gains) in 256ths. Their mean loss is exactly the margin."""

    name: str
    margin: Fraction
    cases: tuple[tuple[int, int], ...]
    seed: int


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
SETTLED_80 = (
    *((0, 0),) * 62,
    *((256, 0),) * 5,
    *((0, 256),) * 2,
    *((30, 90), (30, 60), (20, 30), (64, 64), (30, 20), (32, 12)),
    *((70, 40), (76, 30), (66, 6), (130, 50), (150, 40)),
)
SETTINGS = (
    Setting("12-mixed", Fraction(1, 8), MIXED_12, 49_301),
    Setting("40-settled", Fraction(1, 20), SETTLED_40, 49_302),
    Setting("40-mixed", Fraction(1, 10), MIXED_40, 49_303),
    Setting("80-settled", Fraction(1, 20), SETTLED_80, 49_304),
)


def results(setting: Setting, campaigns: int) -> Iterator[tuple[int, ...]]:
    """Every round of every campaign: 0 for a loss, 1 for a tie, 2 for a gain."""
    rng = Random(setting.seed)
    columns: list[bytes] = []
    for loss, gain in setting.cases:
        table = bytes(0 if v < loss else 2 if v < loss + gain else 1 for v in range(256))
        columns.append(rng.randbytes(campaigns * ROUNDS).translate(table))
    return zip(*columns, strict=True)


def float_campaign(margin: float, rounds: Sequence[tuple[int, ...]]) -> list[tuple[float, float]]:
    """The wealths (PASS, BLOCK) at each round end, with the formulas of the contract."""
    n = len(rounds[0])
    sums = [0] * n
    wealths = [1.0] * 4
    looks: list[tuple[float, float]] = []
    for t, row in enumerate(rounds, start=2):  # t is the number of rounds before, plus 2
        mean = sum(sums) / n
        # d_i - S_i / t. Only this part of a factor differs from case to case.
        own = [d - 1 - total / t for d, total in zip(row, sums, strict=True)]
        for k, (s, extreme) in enumerate(((1, max(sums)), (-1, min(sums)))):
            room = 1 - s * margin
            lowered = room / (2 * (room + s * (extreme - mean) / t))
            for j, start in enumerate((0.25, 0.5)):
                slope = s * min(start, lowered) / room
                base = 1 + slope * (margin + mean / t)
                wealths[2 * k + j] *= prod([base + slope * x for x in own])
        sums = [total + d - 1 for d, total in zip(row, sums, strict=True)]
        looks.append(((wealths[0] + wealths[1]) / 2, (wealths[2] + wealths[3]) / 2))
    return looks


def simulate(setting: Setting, campaigns: int) -> tuple[int, int]:
    """In how many campaigns PASS and BLOCK reach 40 at any of the 40 round ends."""
    drawn = results(setting, campaigns)
    reached = [0, 0]
    for index in range(campaigns):
        rounds = list(islice(drawn, ROUNDS))
        looks = float_campaign(float(setting.margin), rounds)
        # A wealth within rounding of 40 counts as a wrong verdict.
        for side in range(2):
            reached[side] += max(look[side] for look in looks) >= CLAIM * (1 - 1e-9)
        if index < CHECKED:
            exact = campaign(setting.margin, ROUNDS, [[d - 1 for d in row] for row in rounds])
            for (passed, block), look in zip(looks, exact, strict=True):
                assert passed == pytest.approx(float(look.wealth["pass"]), rel=1e-9)
                assert block == pytest.approx(float(look.wealth["block"]), rel=1e-9)
    return reached[0], reached[1]


def test_the_settings_have_a_mean_loss_of_exactly_the_margin() -> None:
    assert [len(setting.cases) for setting in SETTINGS] == [12, 40, 40, 80]
    for setting in SETTINGS:
        assert all(min(case) >= 0 and sum(case) <= 256 for case in setting.cases)
        total = sum(loss - gain for loss, gain in setting.cases)
        assert Fraction(total, 256 * len(setting.cases)) == setting.margin
        assert len(set(setting.cases)) >= 10  # unequal cases


@pytest.mark.parametrize("setting", SETTINGS, ids=[setting.name for setting in SETTINGS])
def test_wrong_verdicts_stay_within_the_limit(setting: Setting) -> None:
    """Both verdicts are wrong here. A campaign goes on to the end, so this is the harder count."""
    passed, block = simulate(setting, CAMPAIGNS)
    assert 0 < passed / CAMPAIGNS <= LIMIT
    assert 0 < block / CAMPAIGNS <= LIMIT

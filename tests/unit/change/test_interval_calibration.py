"""Record 0030, acceptance item 7: Monte Carlo check of the 2.5% bounds.

Independent tasks with unequal pass rates, given as exact rationals over 1000, so that the
mean over tasks of P(old passes) - P(new passes) is exactly the stated loss in every round.
Old and new results of one task are independent of each other. No errored pairs. Every
outcome is drawn from `random.Random` with a fixed seed by exact integer comparison, so no
floating-point value decides an outcome.

Cases: (N, K) = (50, 5) and (115, 4), each with a share of disagreeing pairs near 0.3 and
near 0.5, each at true loss tau = 1/50 and at true loss delta = 1/20. That is eight runs of
C = 4,000 campaigns. Every campaign is run through all K rounds; the verdict of a campaign is
the first decision on the way.

This file checks the bound only. Agreement with exact arithmetic is test_interval_oracle.py.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from functools import cache
from random import Random

import pytest

from arci import change_interval as ci
from arci.schema import Verdict

CAMPAIGNS = 4000
DENOMINATOR = 1000
TAU = Fraction(1, 50)
DELTA = Fraction(1, 20)
TAU_J = 4
DELTA_J = 10
SE = math.sqrt(0.025 * 0.975 / CAMPAIGNS)
BOUND = 0.025 + 3 * SE


@dataclass(frozen=True)
class Case:
    tasks: int
    rounds: int
    centre: int  # mean pass rate of the old version, in thousandths
    disagreement: Fraction  # the share of disagreeing pairs the case aims at
    seed: int

    @property
    def name(self) -> str:
        return f"N{self.tasks}-K{self.rounds}-v{float(self.disagreement)}"


CASES = (
    Case(50, 5, 820, Fraction(3, 10), 30_701),
    Case(50, 5, 500, Fraction(1, 2), 30_702),
    Case(115, 4, 820, Fraction(3, 10), 30_703),
    Case(115, 4, 500, Fraction(1, 2), 30_704),
)
LOSSES = (TAU, DELTA)
RUNS = [(case, loss) for case in CASES for loss in LOSSES]
RUN_IDS = [f"{case.name}-L{loss.numerator}/{loss.denominator}" for case, loss in RUNS]


def rates(case: Case, loss: Fraction) -> list[tuple[int, int]]:
    """Per task (old, new) pass rates in thousandths. They differ from task to task.

    The old rate is the centre plus an offset from -120 to +120. The new rate is the old rate
    minus the loss, plus or minus 30 on alternate tasks (0 on the last task of an odd suite),
    so the mean difference is exactly the loss.
    """
    shift = loss * DENOMINATOR
    assert shift.denominator == 1
    out: list[tuple[int, int]] = []
    for i in range(case.tasks):
        old = case.centre + 6 * ((i * 37) % 41 - 20)
        paired = i < case.tasks - case.tasks % 2
        wobble = (30 if i % 2 == 0 else -30) if paired else 0
        out.append((old, old - int(shift) + wobble))
    return out


@dataclass(frozen=True)
class Tally:
    block: int  # campaigns whose first decision is BLOCK
    passed: int  # campaigns whose first decision is PASS
    undecided: int
    lo_at_or_above: int  # campaigns with lo_now >= L at any round end
    hi_at_or_below: int  # campaigns with hi_now <= L at any round end
    mean_disagreement: float  # observed share of disagreeing pairs
    mean_loss: float  # observed mean loss over all pairs


@cache
def simulate(case: Case, loss: Fraction) -> Tally:
    loss_j = loss * ci.GRID
    assert loss_j.denominator == 1
    truth = int(loss_j)
    task_rates = rates(case, loss)
    rule = ci.build_rule(
        "calibration",
        [f"t{i:03d}" for i in range(case.tasks)],
        case.rounds,
        block_above=str(TAU),
        pass_below=str(DELTA),
    )
    assert (rule.block_above_j, rule.pass_below_j) == (TAU_J, DELTA_J)
    rng = Random(case.seed * 10 + LOSSES.index(loss))
    square = DENOMINATOR * DENOMINATOR
    block = passed = undecided = above = below = 0
    all_losses = all_gains = 0
    for _ in range(CAMPAIGNS):
        state = ci.IntervalState(rule)
        first: Verdict | None = None
        best_lo, best_hi = ci.NO_LOWER, ci.NO_UPPER
        look = None
        for _ in range(case.rounds):
            losses = gains = 0
            for old_rate, new_rate in task_rates:
                draw = rng.randrange(square)  # two independent uniform draws below 1000
                old_passes = draw // DENOMINATOR < old_rate
                new_passes = draw % DENOMINATOR < new_rate
                if old_passes and not new_passes:
                    losses += 1
                elif new_passes and not old_passes:
                    gains += 1
            look = state.advance(losses, case.tasks - losses - gains, gains, 0)
            assert look.errored_pairs == 0
            best_lo, best_hi = max(best_lo, look.lo_now), min(best_hi, look.hi_now)
            if first is None and look.verdict is not Verdict.INCONCLUSIVE:
                first = look.verdict
        assert look is not None and look.round == case.rounds
        # The running limits of the record are what was just accumulated here.
        assert (look.lo, look.hi) == (best_lo, best_hi)
        assert first is not Verdict.ERROR
        block += first is Verdict.BLOCK
        passed += first is Verdict.PASS
        undecided += first is None
        above += best_lo >= truth
        below += best_hi <= truth
        all_losses += look.losses
        all_gains += look.gains
    pairs = CAMPAIGNS * case.tasks * case.rounds
    return Tally(
        block=block,
        passed=passed,
        undecided=undecided,
        lo_at_or_above=above,
        hi_at_or_below=below,
        mean_disagreement=(all_losses + all_gains) / pairs,
        mean_loss=(all_losses - all_gains) / pairs,
    )


def test_the_design_is_what_item_7_asks_for() -> None:
    assert CAMPAIGNS >= 4000
    assert {(case.tasks, case.rounds) for case in CASES} == {(50, 5), (115, 4)}
    assert (ci.stake_unit(50, 5), ci.stake_unit(115, 4)) == (24, 18)
    for case, loss in RUNS:
        task_rates = rates(case, loss)
        assert len(task_rates) == case.tasks
        assert all(0 < old < DENOMINATOR and 0 < new < DENOMINATOR for old, new in task_rates)
        # Unequal pass rates, and unequal losses from task to task.
        assert len({old for old, _ in task_rates}) >= 40
        assert len({old - new for old, new in task_rates}) >= 2
        # The mean loss is exactly the stated loss.
        total = sum(old - new for old, new in task_rates)
        assert Fraction(total, DENOMINATOR * case.tasks) == loss
        # The share of disagreeing pairs is near the stated one (old and new independent).
        differ = sum(
            old * (DENOMINATOR - new) + new * (DENOMINATOR - old) for old, new in task_rates
        )
        share = Fraction(differ, DENOMINATOR * DENOMINATOR * case.tasks)
        assert abs(share - case.disagreement) < Fraction(3, 100), (case, loss, float(share))


@pytest.mark.parametrize(("case", "loss"), RUNS, ids=RUN_IDS)
def test_the_simulation_draws_the_stated_design(case: Case, loss: Fraction) -> None:
    tally = simulate(case, loss)
    assert tally.block + tally.passed + tally.undecided == CAMPAIGNS
    pairs = CAMPAIGNS * case.tasks * case.rounds
    # Five standard errors of a mean of values in {-1, 0, 1}; the variance is below 1.
    assert abs(tally.mean_loss - float(loss)) < 5 / math.sqrt(pairs)
    assert abs(tally.mean_disagreement - float(case.disagreement)) < 0.04


@pytest.mark.parametrize("case", CASES, ids=[case.name for case in CASES])
def test_a_wrong_block_at_true_loss_tau(case: Case) -> None:
    """(a) True loss exactly tau: a BLOCK says the loss is above tau, which is wrong."""
    tally = simulate(case, TAU)
    assert tally.block / CAMPAIGNS <= BOUND, tally


@pytest.mark.parametrize("case", CASES, ids=[case.name for case in CASES])
def test_b_wrong_pass_at_true_loss_delta(case: Case) -> None:
    """(b) True loss exactly delta: a PASS says the loss is below delta, which is wrong."""
    tally = simulate(case, DELTA)
    assert tally.passed / CAMPAIGNS <= BOUND, tally


@pytest.mark.parametrize(("case", "loss"), RUNS, ids=RUN_IDS)
def test_c_wrong_interval_statements(case: Case, loss: Fraction) -> None:
    """(c) Through all K rounds: lo >= L at any round end, and hi <= L at any round end."""
    tally = simulate(case, loss)
    assert tally.lo_at_or_above / CAMPAIGNS <= BOUND, tally
    assert tally.hi_at_or_below / CAMPAIGNS <= BOUND, tally


@pytest.mark.parametrize(("case", "loss"), RUNS, ids=RUN_IDS)
def test_verdicts_and_interval_statements_are_consistent(case: Case, loss: Fraction) -> None:
    tally = simulate(case, loss)
    if loss == TAU:
        # BLOCK is lo >= tau at some round end, so every BLOCK is a wrong lower statement.
        assert tally.block <= tally.lo_at_or_above
    else:
        assert tally.passed <= tally.hi_at_or_below


def test_the_check_is_not_vacuous() -> None:
    """The rule does decide in these designs, so the shares above are shares of something."""
    for case in CASES:
        at_tau, at_delta = simulate(case, TAU), simulate(case, DELTA)
        assert at_tau.passed > 0 and at_delta.block > 0
        assert at_tau.passed > at_tau.block and at_delta.block > at_delta.passed

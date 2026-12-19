"""Independent rational checks for the tuned, single-margin change rule."""

from fractions import Fraction
from math import isqrt, prod

import pytest

from arci.change_interval import crossed
from arci.change_rule import Cluster
from arci.change_tuned import (
    BASELINE_FLAG,
    ERROR_FLAG,
    TunedRule,
    TunedState,
    build_rule,
    parse_margin,
)
from arci.schema import Verdict
from arci.suite_stats import SuitePlanError, wealth_text


def make(n: int = 20, cap: int = 20, margin: str = "1/10", cluster: Cluster = "none") -> TunedRule:
    return build_rule("suite", [f"t{i}" for i in range(n)], cap, margin=margin, cluster=cluster)


@pytest.mark.parametrize("margin", ["0", "-.02", "0.021", ".999", "1", "1/0", "0.02e0"])
def test_margin_grid(margin: str) -> None:
    with pytest.raises(ValueError):
        parse_margin(margin)


def test_rule_depends_on_the_registered_horizon() -> None:
    a, b = make(200, 10, ".03"), make(200, 20, "3/100")
    assert a.stake == "1/8" and b.stake == "3/32"
    assert a.margin == b.margin == "3/100"
    assert a.margin_j == b.margin_j == 6
    assert a.digest() != b.digest()
    assert a.digest() == make(200, 10, "3/100").digest()
    with pytest.raises(ValueError, match="100000"):
        make(100, 1001)
    with pytest.raises(ValueError, match="unique"):
        build_rule("dup", ["x", "x"], 20, margin=".10")


@pytest.mark.parametrize("cluster", ["none", "round"])
def test_floors_agree_with_the_first_crossing(cluster: Cluster) -> None:
    rule = make(cap=80, cluster=cluster)
    rule.check_plan()
    for field, losses, gains, expected in (
        ("earliest_pass_round", 0, 20, Verdict.PASS),
        ("earliest_block_round", 20, 0, Verdict.BLOCK),
        ("never_differs_pass_round", 0, 0, Verdict.PASS),
    ):
        state = TunedState(rule)
        floor = rule.floors()[field]
        assert floor is not None
        for _ in range(floor - 1):
            assert state.step(losses, gains) is Verdict.INCONCLUSIVE
        assert state.step(losses, gains) is expected
    with pytest.raises(SuitePlanError):
        make(cap=2, cluster=cluster).check_plan()
    if cluster == "round":
        assert rule.stake == "9/10"
        assert rule.floors()["never_differs_pass_round"] == 39


@pytest.mark.parametrize("cluster", ["none", "round"])
def test_partial_observations_use_extremal_completions(cluster: Cluster) -> None:
    # 100 attempts per arm per round. Errors on five arms, including one whole pair.
    rule = make(n=100, cap=40, cluster=cluster)
    state = TunedState(rule)
    pass_wealth = block_wealth = Fraction(1)
    stake = Fraction(rule.stake)
    margin = Fraction(rule.margin)
    for k in range(1, 5):
        look = state.advance(
            15,
            76,
            5,
            known_losses=2,
            known_gains=1,
            missing_both=1,
            baseline_successes=60,
        )
        known = [-1] * 15 + [0] * 76 + [1] * 5
        low = [Fraction(x) for x in [*known, -1, -1, 0, -1]]
        high = [Fraction(x) for x in [*known, 0, 0, 1, 1]]
        if cluster == "round":
            low, high = [sum(low, Fraction()) / 100], [sum(high, Fraction()) / 100]
        pass_wealth *= prod(1 + stake * (x + margin) / (1 - margin) for x in low)
        block_wealth *= prod(1 - stake * (x + margin) / (1 + margin) for x in high)
        assert look.pass_wealth == wealth_text(pass_wealth)
        assert look.block_wealth == wealth_text(block_wealth)
        assert state.wealths() == (pass_wealth, block_wealth)
        assert look.pass_crossed == (pass_wealth >= 40)
        assert look.block_crossed == (block_wealth >= 40)
        assert (look.errored_pairs, look.errored_arms) == (4 * k, 5 * k)


@pytest.mark.parametrize("margin", [".02", ".03", ".05", ".10"])
def test_pair_crossings_match_exact_grid_kernel(margin: str) -> None:
    rule = make(n=100, cap=20, margin=margin)
    rule.check_plan()
    q = int(Fraction(rule.stake) * 64)
    for losses in range(0, 100, 4):
        state = TunedState(rule)
        for k in range(1, 21):
            look = state.advance(losses, 96 - losses, 4)
            tally = losses * k, (96 - losses) * k, 4 * k
            assert look.pass_crossed == crossed("pass", rule.margin_j, q, *tally)
            assert look.block_crossed == crossed("block", rule.margin_j, q, *tally)
            if look.verdict is not Verdict.INCONCLUSIVE:
                break


def test_tolerance_is_inclusive_and_counts_arms() -> None:
    rule = make()
    assert TunedState(rule).step(0, 0, missing_both=1) is Verdict.INCONCLUSIVE
    assert TunedState(rule).step(0, 0, known_gains=2) is Verdict.INCONCLUSIVE
    assert TunedState(rule).step(0, 0, known_gains=3) is Verdict.ERROR
    assert TunedState(rule).step(0, 0, missing_both=2) is Verdict.ERROR
    state = TunedState(rule)
    assert state.step(0, 0) is Verdict.INCONCLUSIVE
    assert state.step(0, 0, known_gains=4) is Verdict.INCONCLUSIVE
    assert state.step(0, 0, known_gains=3) is Verdict.ERROR


def test_proven_block_precedes_tolerance_but_pass_does_not() -> None:
    rule = make(n=100, cap=4)
    loss = TunedState(rule).advance(80, 0, 0, known_losses=20)
    gain = TunedState(rule).advance(0, 0, 80, known_gains=20)
    assert loss.block_crossed and gain.pass_crossed
    assert loss.verdict is Verdict.BLOCK
    assert gain.verdict is Verdict.ERROR


def test_advisories_are_sticky_and_can_only_withhold_pass() -> None:
    rule = make()
    state = TunedState(rule)
    for baseline in (0, 0, 4, 4):
        assert state.step(0, 0, baseline_successes=baseline) is Verdict.INCONCLUSIVE
    assert state.flags == (BASELINE_FLAG,) and not state.held
    assert state.step(0, 20, baseline_successes=0) is Verdict.INCONCLUSIVE
    assert state.held
    with pytest.raises(ValueError, match="stopped"):
        state.step(0, 20)
    for gain in (False, True):
        state = TunedState(rule)
        state.step(0, 0)
        state.step(0, 0, known_gains=3)
        assert state.flags == (ERROR_FLAG,)
        if gain:
            assert state.step(0, 20) is Verdict.INCONCLUSIVE and state.held
        else:
            for _ in range(3):
                if state.step(20, 0) is Verdict.BLOCK:
                    break
            assert state.verdict is Verdict.BLOCK and not state.held


def test_malformed_round_cannot_override_a_block() -> None:
    state = TunedState(make(n=100, cap=4))
    for args in ((100, 1, 0), (100, -1, 1), (True, 99, 0)):
        with pytest.raises(ValueError):
            state.advance(*args)
    with pytest.raises(ValueError):
        state.step(100, 0, baseline_successes=12)
    assert state.round == 0
    assert state.step(100, 0, baseline_successes=100) is Verdict.BLOCK


def test_offline_challenger_uses_only_previous_exact_wealths() -> None:
    with pytest.raises(ValueError):
        TunedState(make(cluster="round"), challenger=True)
    state = TunedState(make(100, 10, ".03"), challenger=True)
    p = b = Fraction(1)
    m = Fraction(3, 100)
    for i, loss in enumerate([13, 14, 13, 9, 19, 10, 13, 12, 16, 11]):
        # Independent exact ceil(16 log2(...)) using integer quotient and bit_length.
        target = (40 / max(p, b)) ** 16
        h = ((target.numerator - 1) // target.denominator).bit_length()
        expected = isqrt(37 * 4096 * h // (86 * 100 * (10 - i)))
        q = Fraction(max(1, min(32, expected)), 64)
        look = state.advance(loss, 90 - loss, 10)
        assert Fraction(look.stake) == q
        for d in [-1] * loss + [0] * (90 - loss) + [1] * 10:
            p *= 1 + q * (d + m) / (1 - m)
            b *= 1 - q * (d + m) / (1 + m)
        assert (look.pass_wealth, look.block_wealth) == (wealth_text(p), wealth_text(b))

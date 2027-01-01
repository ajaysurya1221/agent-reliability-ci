"""The rule file of the random-cases rule, and the course of a campaign without any commands."""

from __future__ import annotations

from collections.abc import Callable
from fractions import Fraction
from random import Random
from typing import Any

import pytest

from arci.case_accounts import Pair
from arci.case_replay import load_random_cases, not_for_saved_results
from arci.case_text import plan_lines
from arci.change_random_cases import (
    CaseCampaign,
    Drawn,
    InvalidRandomCasesRule,
    RandomCasesRule,
    build_rule,
    usual_pairs,
)
from arci.schema import Verdict
from arci.suite_stats import SuitePlanError

SEED = "17" * 32
Result = Callable[[Drawn], Pair]


def rule(tasks: int = 20, old: tuple[int, int] = (1, 1), **options: Any) -> RandomCasesRule:
    options = {"margin": "1/10", "draw_seed": SEED} | options
    return build_rule("suite", {f"t{i:03d}": old for i in range(tasks)}, **options)


def play(state: CaseCampaign, result: Result) -> Verdict:
    while drawn := state.draw():
        state.settle([result(d) for d in drawn])
    return state.verdict


def both(value: int) -> Result:
    return lambda _: (value, value)


# --- the rule file


def test_the_rule_file_has_a_fixed_form() -> None:
    fields = rule(2, max_pairs=300, pairs_at_once=4).rule_fields()
    assert fields == {
        "schema_version": "arci-change/11",
        "suite_id": "suite",
        "tasks": ["t000", "t001"],
        "alpha": "1/20",
        "margin": "1/10",
        "draw_seed": SEED,
        "max_pairs": 300,
        "pairs_at_once": 4,
        "max_errored_pairs": 3,
        "old_passes": [1, 1],
        "old_runs": [1, 1],
        "cluster": "none",
        "fixed_before_runs": True,
    }
    digest = "141b8e610c755d14b2773c3c9512adedba49da4e5384ca69f2d32f6131ea0199"
    assert rule(2, max_pairs=300, pairs_at_once=4).digest() == digest


def test_each_rule_gets_its_own_seed() -> None:
    seeds = {rule(2, draw_seed=None).draw_seed for _ in range(20)}
    assert len(seeds) == 20
    assert all(len(seed) == 64 for seed in seeds)


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"draw_seed": "17" * 31}, "draw_seed"),
        ({"draw_seed": "17" * 31 + "AB"}, "draw_seed"),
        ({"draw_seed": 5}, "draw_seed"),
        ({"alpha": "1/10"}, "alpha"),
        ({"margin": "0"}, "margin"),
        ({"margin": "1"}, "margin"),
        ({"margin": "0.1"}, "margin"),
        ({"max_pairs": 0}, "max_pairs"),
        ({"max_pairs": 20_001}, "max_pairs"),
        ({"max_pairs": True}, "max_pairs"),
        ({"max_pairs": 301}, "max_errored_pairs must be 4"),
        ({"max_errored_pairs": 300}, "max_errored_pairs must be 3"),
        ({"pairs_at_once": 0}, "pairs_at_once"),
        ({"pairs_at_once": 65}, "pairs_at_once"),
        ({"old_passes": [1]}, "one number for each task"),
        ({"old_runs": [1, 1, 1]}, "one number for each task"),
        ({"old_passes": [2, 1]}, "more old passes"),
        ({"old_passes": [0, 0]}, "no task has a pass"),
        ({"tasks": ["b", "a"]}, "sorted"),
        ({"tasks": ["a", "a"]}, "sorted"),
        ({"tasks": []}, "tasks"),
        ({"cluster": "round"}, "cluster"),
        ({"fixed_before_runs": False}, "fixed_before_runs"),
        ({"margin": None}, "margin must not be null"),
        ({"stake": "1/2"}, "unknown rule fields: stake"),
    ],
)
def test_a_changed_rule_file_is_refused(change: dict[str, object], reason: str) -> None:
    fields = rule(2, max_pairs=300).rule_fields()
    RandomCasesRule.from_mapping(fields)
    with pytest.raises(InvalidRandomCasesRule, match=reason):
        RandomCasesRule.from_mapping(fields | change)


def test_a_file_of_this_kind_is_known_by_its_schema(tmp_path: Any) -> None:
    import yaml

    fields = rule(3).rule_fields()
    path = tmp_path / "rule.yaml"
    path.write_text(yaml.safe_dump(fields))
    assert load_random_cases(path.read_bytes()) == rule(3)
    assert "It cannot judge saved results" in str(not_for_saved_results(str(path)))
    path.write_text(yaml.safe_dump(fields | {"margin": "2"}))
    with pytest.raises(InvalidRandomCasesRule, match="not a valid arci-change/11 rule: margin"):
        load_random_cases(path.read_bytes())
    path.write_text("schema_version: arci-outcomes/1\n")
    assert load_random_cases(path.read_bytes()) is None
    assert not_for_saved_results(str(path)) is None
    assert load_random_cases(b"\xff") is None
    assert not_for_saved_results(str(tmp_path / "missing")) is None


def test_a_plan_that_cannot_give_pass_is_refused() -> None:
    rule(20).check_plan()
    with pytest.raises(SuitePlanError, match="cannot establish PASS"):
        rule(20, max_pairs=20).check_plan()


@pytest.mark.parametrize(
    ("margin", "pairs"),
    [("1/2", 500), ("1/5", 500), ("1/10", 1000), ("1/20", 2000), ("1/500", 20_000)],
)
def test_a_smaller_margin_may_use_more_pairs(margin: str, pairs: int) -> None:
    assert usual_pairs(margin) == pairs
    assert rule(5, margin=margin).max_pairs == pairs


def test_the_forecast_does_not_depend_on_the_seed_and_is_left_out_if_it_takes_long() -> None:
    found = rule(20).forecast()
    assert found is not None
    assert 20 < found.low <= found.high < 400
    assert found.passed == found.played == 12
    assert found.usually_passes
    assert rule(20, draw_seed="99" * 32).forecast() == found
    assert rule(20, margin="1/200").forecast() is None


@pytest.mark.parametrize(("pairs", "usually"), [(95, False), (1000, True)])
def test_the_plan_says_so_if_most_campaigns_would_end_without_a_verdict(
    pairs: int, usually: bool
) -> None:
    """25 of 40 tasks pass 60% of the time. The end of the pairs is not a PASS."""
    old = {f"t{i:02d}": (10, 10) if i < 15 else (6, 10) for i in range(40)}
    plan = build_rule("s", old, margin="1/10", max_pairs=pairs)
    found = plan.forecast()
    assert found is not None
    assert found.usually_passes is usually
    text = " ".join(plan_lines(plan))
    assert ("PASS usually comes after" in text) is usually
    few = f"95 pairs are probably too few: only {found.passed} of 12 made-up campaigns ended in"
    assert (few in text) is not usually


def test_the_plan_says_how_to_give_more_old_results() -> None:
    """Also if the margin is so small that the plan has no forecast. There they help most."""
    advice = (
        "More results of the old version can shorten the campaign. If you have some, give them to "
        "--old-results."
    )
    few, enough = ({f"t{i}": (k, k) for i in range(5)} for k in (1, 3))
    plans = [build_rule("s", old, margin="1/50", max_pairs=5000) for old in (few, enough)]
    assert plans[0].forecast() is None
    assert [advice in plan_lines(plan) for plan in plans] == [True, False]
    assert [plan.never_differs[1] for plan in plans] == [625, 267]  # as in the recipe


# --- the course of a campaign


def test_a_change_that_does_nothing_passes_and_a_broken_one_is_blocked() -> None:
    state = CaseCampaign(rule(20))
    assert play(state, both(1)) is Verdict.PASS
    assert 20 < state.pairs < 80
    state = CaseCampaign(rule(20))
    assert play(state, lambda _: (1, 0)) is Verdict.BLOCK
    assert state.pairs < 20
    assert state.draw() == ()  # a verdict stands


def test_the_draws_follow_from_the_rule() -> None:
    first, second, other = (
        CaseCampaign(rule(20)),
        CaseCampaign(rule(20)),
        CaseCampaign(rule(20, draw_seed="18" * 32)),
    )
    seen: list[list[Drawn]] = []
    for state in (first, second, other):
        drawn: list[Drawn] = []
        while group := state.draw():
            drawn += group
            state.settle([(1, 1)] * len(group))
        seen.append(drawn)
    assert seen[0] == seen[1] != seen[2]
    assert [d.pair for d in seen[0]] == list(range(1, len(seen[0]) + 1))
    assert {d.old_first for d in seen[0]} == {True, False}


def test_groups_start_with_one_pair_and_end_at_the_last_one() -> None:
    state = CaseCampaign(rule(20, max_pairs=60, pairs_at_once=8), outages=False)
    rng = Random(4)
    sizes: list[int] = []
    while drawn := state.draw():
        sizes.append(len(drawn))
        with pytest.raises(RuntimeError, match="no results yet"):
            state.draw()
        state.settle([rng.choice(((1, 0), (0, 1), (1, 1), (0, 0))) for _ in drawn])
        if state.verdict is not Verdict.INCONCLUSIVE:
            break
    else:
        assert sizes == [1, 8, 8, 8, 8, 8, 8, 8, 3]
    assert sizes[:2] == [1, 8]


def test_the_first_lost_pair_and_three_in_a_row_stop_the_campaign() -> None:
    state = CaseCampaign(rule(20))
    assert play(state, lambda _: None) is Verdict.ERROR
    assert state.pairs == 1
    assert "The first pair gave no usable result" in state.reasons()[0]
    state = CaseCampaign(rule(20))
    assert play(state, lambda d: None if d.pair in (5, 6, 8, 9, 10) else (1, 1)) is Verdict.ERROR
    assert state.pairs == 10
    assert "3 pairs in a row" in state.reasons()[0]


@pytest.mark.parametrize("at_once", [1, 2, 4, 8])
def test_lost_pairs_with_a_good_one_between_them_are_not_in_a_row(at_once: int) -> None:
    """Also if they lie in one group, or in the first group after the first pair."""
    for lost in ((2, 4, 5), (2, 10, 11), (3, 5, 6, 8)):
        state = CaseCampaign(rule(20, max_pairs=1000, pairs_at_once=at_once))
        assert play(state, lambda d, lost=lost: None if d.pair in lost else (1, 1)) is Verdict.PASS
        assert state.errored == len(lost)
    state = CaseCampaign(rule(20, max_pairs=1000, pairs_at_once=at_once))
    assert play(state, lambda d: None if d.pair in (3, 4, 5) else (1, 1)) is Verdict.ERROR
    assert "3 pairs in a row" in state.reasons()[0]


def test_too_many_lost_pairs_end_in_error_and_lost_pairs_count_against_both_sides() -> None:
    state = CaseCampaign(rule(20, max_pairs=300))
    assert play(state, lambda d: None if d.pair % 5 == 0 else (1, 1)) is Verdict.ERROR
    assert state.errored == 4
    assert "4 errored pairs exceeded the registered tolerance of 3" in state.reasons()[0]
    # One lost pair costs evidence on both sides, compared with a pair that got lost nowhere.
    lost, fine = CaseCampaign(rule(20)), CaseCampaign(rule(20))
    for state, second in ((lost, None), (fine, (1, 1))):
        for pair in ((1, 1), second):
            state.draw()
            state.settle([pair])
    assert lost.accounts.passing.wealth < fine.accounts.passing.wealth
    assert lost.accounts.blocking.wealth < 1


def test_block_comes_before_pass_and_error_before_both() -> None:
    for errored, wanted in ((0, Verdict.BLOCK), (100, Verdict.ERROR)):
        state = CaseCampaign(rule(20))
        state.draw()
        for side in (state.accounts.passing, state.accounts.blocking):
            side.values = [1000 * v for v in side.values]
        state.errored = errored
        assert state.settle([(1, 1)]) is wanted


def test_an_outage_gives_no_pass() -> None:
    """From one pair on, both versions fail everything. That looks like two equal versions."""
    for start in (1, 10, 40):
        state = CaseCampaign(rule(60, margin="1/20"))

        def result(drawn: Drawn, start: int = start) -> Pair:
            return both(int(drawn.pair < start))(drawn)

        verdict = play(state, result)
        assert verdict is Verdict.ERROR
        assert state.outage
        assert state.pairs < start + 25
        assert "An outage would look like" in state.reasons()[0]


def test_a_pass_waits_while_an_outage_is_possible() -> None:
    state = CaseCampaign(rule(20))
    for _ in range(6):
        state.draw()
        state.settle([(1, 1)])
    for _ in range(3):
        state.draw()
        state.settle([(0, 0)])
    assert state.waiting
    state.accounts.passing.values = [10**6 * v for v in state.accounts.passing.values]
    state.draw()
    assert state.settle([(0, 0)]) is Verdict.INCONCLUSIVE
    assert "A service may be down" in state.reasons()[0]
    while state.waiting:
        state.draw()
        state.settle([(1, 1)])
    assert state.verdict is Verdict.PASS


@pytest.mark.parametrize("rate", [0.2, 0.5, 0.9])
def test_a_suite_that_often_fails_is_no_outage(rate: float) -> None:
    rng = Random(int(100 * rate))
    for number in range(12):
        old = {f"t{i:03d}": (sum(rng.random() < rate for _ in range(5)), 5) for i in range(40)}
        plan = build_rule("s", old, margin="1/10", draw_seed=f"{number:064x}", max_pairs=600)
        state = CaseCampaign(plan)
        play(state, lambda _: (int(rng.random() < rate), int(rng.random() < rate)))
        assert not state.outage


def test_the_estimated_loss_weighs_each_task_the_same() -> None:
    """Broken tasks are drawn far more often, and still count once each."""
    total = 0.0
    for number in range(30):
        plan = rule(20, draw_seed=f"{number:064x}", margin="1/5", max_pairs=500)
        state = CaseCampaign(plan)
        play(state, lambda d: (1, int(d.case >= 3)))  # 3 of 20 tasks are broken
        assert state.loss is not None
        total += float(state.loss) / 30
    assert abs(total - 0.15) < 0.04


def test_the_estimated_loss_is_never_more_than_everything() -> None:
    found: list[Fraction] = []
    for number in range(30):
        for old, new in ((1, 0), (0, 1)):
            state = CaseCampaign(rule(40, draw_seed=f"{number:064x}"))
            play(state, lambda _, pair=(old, new): pair)
            assert state.loss is not None
            found.append(state.loss)
    assert max(found) == 1
    assert min(found) == -1


def test_the_counts_name_each_task_that_was_drawn() -> None:
    state = CaseCampaign(rule(4))
    script: list[Pair] = [(1, 1), (1, 0), (0, 1), None, (0, 0)]
    cases: list[int] = []
    for pair in script:
        (drawn,) = state.draw()
        cases.append(drawn.case)
        state.settle([pair])
    counts = {t.task_id: t for t in state.counts}
    assert set(counts) == {f"t{c:03d}" for c in cases}
    assert sum(t.pairs for t in counts.values()) == 5
    assert sum(t.baseline_successes for t in counts.values()) == 2
    assert sum(t.candidate_successes for t in counts.values()) == 2
    assert sum(t.counts.errored for t in counts.values()) == state.errored == 1


def test_results_must_fit_the_draw() -> None:
    state = CaseCampaign(rule(4))
    with pytest.raises(ValueError, match="no pair was drawn"):
        state.settle([(1, 1)])
    state.draw()
    with pytest.raises(ValueError, match="one result for each pair"):
        state.settle([(1, 1), (1, 1)])


@pytest.mark.parametrize(
    ("loss", "at_once", "wrong"),
    [(0.1, 1, Verdict.PASS), (0.1, 8, Verdict.PASS), (0.1, 1, Verdict.BLOCK)],
)
def test_wrong_verdicts_stay_rare_at_the_margin(loss: float, at_once: int, wrong: Verdict) -> None:
    """The loss is exactly the margin, spread over broken tasks. The limit is 2.5% for each side.

    300 campaigns with a limit of 2.5% have more than 18 wrong ones about once in 2,000 times.
    """
    rng = Random(at_once + 10 * (wrong is Verdict.PASS))
    count = 0
    for number in range(300):
        plan = rule(20, draw_seed=f"{number:064x}", max_pairs=150, pairs_at_once=at_once)
        state = CaseCampaign(plan, outages=False)
        broken = set(rng.sample(range(20), int(20 * loss)))
        count += play(state, lambda d, b=broken: (1, int(d.case not in b))) is wrong
    assert count <= 18


def test_an_estimate_is_an_exact_fraction() -> None:
    state = CaseCampaign(rule(1))
    assert state.loss is None
    state.draw()
    state.settle([(1, 0)])
    assert state.loss == Fraction(1)

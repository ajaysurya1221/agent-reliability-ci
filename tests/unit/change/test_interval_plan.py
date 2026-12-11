"""Record 0031: `arci plan change --rule interval`.

The planner decides every simulated round end with the kernel's exact test. The first test
pins that against `IntervalState.advance` on random paths with many stakes. The other tests
cover the sampler, the command, its refusals and the search for the smallest blocked loss.
Every seed is fixed, so each number here is the same on every run.
"""

from __future__ import annotations

import json
import re
import shlex
from fractions import Fraction
from math import comb
from pathlib import Path
from random import Random
from statistics import fmean, pvariance
from typing import Any

import pytest

from arci import change_interval as ci
from arci import plan_change
from arci import plan_change_interval as engine
from arci.cli import main
from arci.schema import Verdict
from arci.stats import wilson

Capture = pytest.CaptureFixture[str]
RECIPES = Path(__file__).resolve().parents[3] / "docs/recipes"
RECIPE = RECIPES / "plan-change.md"
BASE = ["--rule", "interval", "--tasks", "96", "--max-rounds", "5", "--differ", "1/10"]


def invoke(*args: str) -> int:
    return main(["plan", "change", *args])


def plan_json(capsys: Capture, *args: str) -> dict[str, Any]:
    assert invoke(*args, "--format", "json") == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    return json.loads(captured.out)


def rule_for(tasks: int, cap: int, block_j: int = 4, pass_j: int = 10) -> ci.IntervalRule:
    return ci.build_rule(
        "plan",
        [f"task-{i}" for i in range(tasks)],
        cap,
        block_above=str(Fraction(block_j, ci.GRID)),
        pass_below=str(Fraction(pass_j, ci.GRID)),
    )


def by_state(rule: ci.IntervalRule, rounds: list[tuple[int, int]]) -> tuple[Verdict, int]:
    """The campaign as check-change runs it: one advance for each round, first decision."""
    state = ci.IntervalState(rule)
    tasks = len(rule.tasks)
    for losses, gains in rounds:
        look = state.advance(losses, tasks - losses - gains, gains, 0)
        if look.verdict is not Verdict.INCONCLUSIVE:
            return look.verdict, look.round
    return Verdict.INCONCLUSIVE, state.round


# --- the decision is the kernel's ---------------------------------------------------


def test_round_ends_match_interval_state_on_random_paths() -> None:
    rng = Random(31)
    stakes: set[int] = set()
    ends: dict[Verdict, set[int]] = {v: set() for v in (Verdict.PASS, Verdict.BLOCK)}
    undecided = 0
    for _ in range(400):
        tasks, cap = rng.choice((1, 3, 12, 40, 96, 250, 500)), rng.randint(1, 12)
        block_j = rng.randint(0, 12)
        pass_j = rng.randint(block_j + 1, 30)
        rule = rule_for(tasks, cap, block_j, pass_j)
        stakes.add(rule.stake_64ths)
        # A mean loss near the margins, well above them, or a gain, so all verdicts occur.
        differ = rng.choice((0.0, 0.05, 0.2, 0.5))
        loss = rng.choice((-0.1, 0.0, 0.02, 0.05, 0.1, 0.3))
        p_loss, p_gain = differ / 2 + max(loss, 0.0), differ / 2 + max(-loss, 0.0)
        rounds: list[tuple[int, int]] = []
        for _ in range(cap):
            draws = [rng.random() for _ in range(tasks)]
            losses = sum(d < p_loss for d in draws)
            rounds.append((losses, sum(p_loss <= d < p_loss + p_gain for d in draws)))
        expected = by_state(rule, rounds)
        assert engine.RoundEnds(rule).campaign(rounds) == expected
        if expected[0] is Verdict.INCONCLUSIVE:
            assert expected[1] == cap
            undecided += 1
        else:
            ends[expected[0]].add(expected[1])
    assert len(stakes) >= 15 and min(stakes) <= 5 and max(stakes) == 32
    assert undecided >= 40
    # Both decisions occur, early and late.
    assert all(len(rounds_seen) >= 5 for rounds_seen in ends.values())


def test_round_ends_refuse_more_rounds_than_the_cap() -> None:
    ends = engine.RoundEnds(rule_for(3, 2))
    assert ends.campaign([(0, 0), (0, 0)]) == (Verdict.INCONCLUSIVE, 2)
    with pytest.raises(ValueError, match="more rounds than max_rounds"):
        ends.campaign([(0, 0)] * 3)


@pytest.mark.parametrize("tasks,cap", [(50, 5), (96, 5), (500, 5), (20, 8)])
def test_extreme_laws_stop_at_the_rounds_the_kernel_plans(tasks: int, cap: int) -> None:
    rule = rule_for(tasks, cap)
    floors = rule.floors()
    simulator = engine.Simulator(rule, 7, seed=3)
    zero, one = Fraction(0), Fraction(1)
    for law, verdict, key in (
        ((zero, one, zero), "passes", "never_differs_pass_round"),
        ((zero, zero, one), "passes", "earliest_pass_round"),
        ((one, zero, zero), "blocks", "earliest_block_round"),
    ):
        estimate = simulator.estimate(law)
        stop = floors[key]
        assert stop is not None
        assert getattr(estimate, verdict) == 7 and estimate.rounds == 7 * stop


# --- the sampler ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "n,p", [(0, 0.3), (7, 0.0), (7, 1.0), (7, 0.5), (96, 0.05), (500, 0.1), (400, 0.999)]
)
def test_binomial_weights_are_the_binomial_law(n: int, p: float) -> None:
    low, sums = engine.binomial_weights(n, p)
    exact = Fraction(p)
    before = 0.0
    for index, running in enumerate(sums):
        k = low + index
        mass = comb(n, k) * exact**k * (1 - exact) ** (n - k)
        assert (running - before) / sums[-1] == pytest.approx(float(mass), abs=1e-12)
        before = running
    # What the table leaves out is far below the resolution of a uniform draw.
    kept = sum(comb(n, k) * exact**k * (1 - exact) ** (n - k) for k in range(low, low + len(sums)))
    assert 1 - kept < Fraction(1, 10**14)


def test_pick_count_rises_with_the_uniform_and_with_p() -> None:
    rng = Random(5)
    tables = [engine.binomial_weights(96, p / 40) for p in range(41)]
    for _ in range(300):
        low, high = sorted((rng.random(), rng.random()))
        counts = [engine.pick_count(table, low) for table in tables]
        assert counts == sorted(counts) and counts[0] == 0 and counts[-1] == 96
        assert all(
            engine.pick_count(table, low) <= engine.pick_count(table, high) for table in tables
        )
    table = engine.binomial_weights(500, 0.1)
    draws = [engine.pick_count(table, rng.random()) for _ in range(20000)]
    # Mean 50, standard deviation 6.7: the mean of 20000 draws is within 0.15 of 50.
    assert abs(sum(draws) / len(draws) - 50) < 0.15


@pytest.mark.parametrize("loss,gain", [("3/10", "1/5"), ("1/10", "1/20"), ("1/20", "1/2")])
def test_a_drawn_round_follows_the_pair_law(loss: str, gain: str) -> None:
    p_loss, p_gain = Fraction(loss), Fraction(gain)
    tasks, drawn = 96, 4000
    rounds = engine.Rounds(tasks, (p_loss, 1 - p_loss - p_gain, p_gain))
    rng = Random(14)
    counts = [rounds.draw(rng.random(), rng.random()) for _ in range(drawn)]
    assert all(losses >= 0 and gains >= 0 and losses + gains <= tasks for losses, gains in counts)
    # The losses are drawn given the gains, with the share P(loss) / (1 - P(gain)). With the
    # share P(loss) the mean of the losses would be low by the factor 1 - P(gain).
    for index, share in enumerate((float(p_loss), float(p_gain))):
        column = [count[index] for count in counts]
        variance = tasks * share * (1 - share)
        assert abs(fmean(column) - tasks * share) < 4 * (variance / drawn) ** 0.5
        assert pvariance(column) == pytest.approx(variance, rel=0.1)
    # Losses and gains share the tasks, so they move against each other.
    mean_product = fmean(losses * gains for losses, gains in counts)
    covariance = mean_product - fmean(c[0] for c in counts) * fmean(c[1] for c in counts)
    expected = -tasks * float(p_loss * p_gain)
    assert covariance == pytest.approx(expected, abs=0.15 * abs(expected) + 0.1)


def test_pair_law_and_stream_seed() -> None:
    assert engine.pair_law(Fraction(1, 10), Fraction(1, 20)) == (
        Fraction(1, 10),
        Fraction(17, 20),
        Fraction(1, 20),
    )
    with pytest.raises(ValueError):
        engine.pair_law(Fraction(1, 2), Fraction(3, 5))
    seeds = {engine.stream_seed(s, n, k) for s in (0, 25) for n in (96, 500) for k in (3, 5)}
    assert len(seeds) == 8
    assert engine.stream_seed(25, 96, 5) == engine.stream_seed(25, 96, 5)


def test_smallest_reaching() -> None:
    asked: list[int] = []

    def from_seven(j: int) -> bool:
        asked.append(j)
        return j >= 7

    assert engine.smallest_reaching(from_seven, 5, 100) == 7
    assert asked[0] == 100 and len(asked) <= 8
    assert engine.smallest_reaching(from_seven, 7, 7) == 7
    assert engine.smallest_reaching(from_seven, 1, 6) is None
    assert engine.smallest_reaching(from_seven, 9, 8) is None


# --- monotone estimates on common draws -----------------------------------------------


def test_a_larger_loss_never_lowers_the_block_count() -> None:
    differ = Fraction(1, 5)
    for tasks, cap in ((96, 5), (20, 12), (500, 3)):
        simulator = engine.Simulator(rule_for(tasks, cap), 1500, seed=11)
        estimates = [
            simulator.estimate(engine.pair_law(differ, Fraction(j, 200))) for j in range(0, 41, 2)
        ]
        blocks = [e.blocks for e in estimates]
        passes = [e.passes for e in estimates]
        assert blocks == sorted(blocks) and blocks[0] < blocks[-1]
        assert passes == sorted(passes, reverse=True) and passes[0] > passes[-1]
        assert all(e.passes + e.blocks + e.inconclusive == 1500 for e in estimates)


def test_a_lower_block_margin_never_lowers_the_block_count() -> None:
    # The stream depends on the seed, the tasks and the cap only, so the paths are shared.
    law = engine.pair_law(Fraction(1, 10), Fraction(3, 50))
    blocks = [
        engine.Simulator(rule_for(96, 5, block_j, 20), 1500, seed=11).estimate(law).blocks
        for block_j in (0, 2, 4, 8, 12)
    ]
    assert blocks == sorted(blocks, reverse=True) and blocks[0] > blocks[-1]


@pytest.mark.parametrize("pass_rate,least_gap", [("3/10", 400), ("7/10", 120)])
def test_the_planner_law_is_the_cautious_one_for_block(pass_rate: str, least_gap: int) -> None:
    # Record 0031: two other laws with the same share of differing pairs and the same mean
    # loss. Both remove gains, so the pairs differ less and BLOCK is more likely.
    p, loss = Fraction(pass_rate), Fraction(1, 10)
    differ = 2 * p * (1 - p)

    def independent_arms(mean_loss: Fraction) -> engine.Law:
        lost, gained = p * (1 - p + mean_loss), (1 - p) * (p - mean_loss)
        return lost, 1 - lost - gained, gained

    def same_differing_share(mean_loss: Fraction) -> engine.Law:
        return (differ + mean_loss) / 2, 1 - differ, (differ - mean_loss) / 2

    calm = engine.pair_law(differ, Fraction(0))
    assert independent_arms(Fraction(0)) == calm == same_differing_share(Fraction(0))
    simulator = engine.Simulator(rule_for(96, 5), 4000, seed=11)
    planner, independent, same = (
        simulator.estimate(law).blocks
        for law in (
            engine.pair_law(differ, loss),
            independent_arms(loss),
            same_differing_share(loss),
        )
    )
    # 4000 campaigns: 400 is 10 points and 120 is 3 points. The measured gaps are about 20
    # and 7 points with 20000 campaigns.
    assert planner + least_gap < independent
    assert planner + 120 < same


def test_a_higher_target_never_lowers_the_smallest_blocked_loss(capsys: Capture) -> None:
    found: list[Fraction] = []
    for target in ("1/2", "4/5", "19/20"):
        plan = plan_json(capsys, *BASE, "--simulations", "1500", "--target-probability", target)
        (catch,) = plan["catch"]
        assert catch["status"] == "found"
        # The answer reaches the target and the loss half a point below it does not.
        assert Fraction(catch["block_at_loss"]) >= Fraction(target)
        assert Fraction(catch["block_half_a_point_below"]) < Fraction(target)
        found.append(Fraction(catch["loss"]))
    assert found == sorted(found) and found[0] < found[-1]


def test_more_tasks_catch_a_smaller_loss(capsys: Capture) -> None:
    small = plan_json(capsys, *BASE, "--simulations", "2000")
    large = plan_json(
        capsys,
        "--rule",
        "interval",
        "--tasks",
        "500",
        "--max-rounds",
        "5",
        "--differ",
        "1/10",
        "--simulations",
        "2000",
    )
    # About 9 points against about 5: the gap is far wider than the noise of 2000 campaigns.
    assert Fraction(small["catch"][0]["loss"]) >= Fraction(large["catch"][0]["loss"]) + Fraction(
        2, 100
    )
    assert Fraction(large["catch"][0]["pass_without_loss"]) > Fraction(
        small["catch"][0]["pass_without_loss"]
    )


# --- the command ----------------------------------------------------------------------


def test_same_inputs_give_the_same_bytes(capsys: Capture) -> None:
    args = [*BASE, "--loss", "1/20", "--simulations", "300"]
    for fmt in ("markdown", "json"):
        assert invoke(*args, "--format", fmt) == 0
        first = capsys.readouterr().out
        assert invoke(*args, "--format", fmt) == 0
        assert capsys.readouterr().out == first
        assert invoke(*args, "--format", fmt, "--seed", "25") == 0
        assert capsys.readouterr().out == first
        assert invoke(*args, "--format", fmt, "--seed", "26") == 0
        assert capsys.readouterr().out != first


def test_json_rows_are_counts_with_wilson_intervals(capsys: Capture) -> None:
    plan = plan_json(
        capsys,
        "--rule",
        "interval",
        "--tasks",
        "96",
        "--max-rounds",
        "3,5",
        "--differ",
        "0.1",
        "--loss",
        ".05",
        "--loss",
        "1/30",
        "--simulations",
        "250",
        "--seed",
        "17",
    )
    assert plan["schema"] == "arci.plan.change.v3" and plan["mode"] == "scenario"
    assert plan["assumptions"] == plan_change.INTERVAL_ASSUMPTIONS
    assert plan["rule"] == {
        "schema_version": "arci-change/3",
        "alpha": "1/20",
        "block_above": "1/50",
        "pass_below": "1/20",
        "block_above_j": 4,
        "pass_below_j": 10,
        "n_tasks": 96,
        "caps": [3, 5],
        "seed": 17,
        "simulations": 250,
    }
    assert plan["differ"] == "1/10" and plan["refused_caps"] == []
    assert plan["target"] == {"verdict": "BLOCK", "probability": "4/5"}
    assert plan["searched_losses"] == ["1/40", "1/2"]
    labels = [scenario["label"] for scenario in plan["scenarios"]]
    assert labels == ["No change", "Mean loss 5.0 points", "Mean loss 1/30 of all pairs"]
    assert plan["scenarios"][1]["law"] == ["1/10", "17/20", "1/20"]
    for scenario in plan["scenarios"]:
        assert [row["cap"] for row in scenario["rows"]] == [3, 5]
        for row in scenario["rows"]:
            rule = rule_for(96, row["cap"])
            assert row["stake_64ths"] == ci.stake_unit(96, row["cap"])
            assert row["floors"] == rule.floors()
            assert sum(Fraction(row[key]) for key in ("PASS", "BLOCK", "INCONCLUSIVE")) == 1
            for key in ("PASS", "BLOCK", "INCONCLUSIVE"):
                count = 250 * Fraction(row[key])
                assert count.denominator == 1
                lo, hi = wilson(int(count), 250)
                expected = [0.0 if count == 0 else lo, 1.0 if count == 250 else hi]
                assert row["wilson_95"][key] == expected
            rounds = Fraction(row["mean_rounds"])
            assert 1 <= rounds <= row["cap"] and (250 * rounds).denominator == 1
            assert Fraction(row["mean_task_runs"]) == 96 * (1 + 2 * rounds)
            assert row["max_task_runs"] == 96 * (1 + 2 * row["cap"])
    assert [catch["cap"] for catch in plan["catch"]] == [3, 5]


def test_no_change_mostly_passes_and_is_never_blocked(capsys: Capture) -> None:
    plan = plan_json(
        capsys,
        "--rule",
        "interval",
        "--tasks",
        "500",
        "--max-rounds",
        "5",
        "--differ",
        "1/10",
        "--simulations",
        "1000",
    )
    (row,) = plan["scenarios"][0]["rows"]
    # A wrong BLOCK has probability at most 2.5%; 5% leaves room for 1000 campaigns.
    assert Fraction(row["PASS"]) >= Fraction(19, 20) and Fraction(row["BLOCK"]) <= Fraction(1, 20)
    assert Fraction(row["mean_rounds"]) < 5
    (catch,) = plan["catch"]
    assert catch["pass_without_loss"] == row["PASS"]
    assert Fraction(1, 25) <= Fraction(catch["loss"]) <= Fraction(3, 50)


def test_no_differing_pair_passes_at_the_all_ties_round(capsys: Capture) -> None:
    plan = plan_json(
        capsys,
        "--rule",
        "interval",
        "--tasks",
        "50",
        "--max-rounds",
        "5",
        "--differ",
        "0",
        "--simulations",
        "20",
    )
    (row,) = plan["scenarios"][0]["rows"]
    assert row["floors"]["never_differs_pass_round"] == 4
    assert (row["PASS"], row["BLOCK"], row["INCONCLUSIVE"]) == ("1", "0", "0")
    assert row["mean_rounds"] == "4" and row["mean_task_runs"] == "450"
    assert row["wilson_95"]["PASS"][1] == 1.0 and row["wilson_95"]["BLOCK"][0] == 0.0
    assert "ends PASS in all of the simulated campaigns" in plan["catch"][0]["message"]


def test_a_large_loss_is_blocked_early(capsys: Capture) -> None:
    plan = plan_json(capsys, *BASE, "--loss", "3/10", "--simulations", "500")
    (row,) = plan["scenarios"][1]["rows"]
    assert row["BLOCK"] == "1" and row["PASS"] == "0"
    assert Fraction(row["mean_rounds"]) <= 2
    assert Fraction(row["mean_task_runs"]) < row["max_task_runs"]


def test_markdown_states_the_plan_in_plain_sentences(capsys: Capture) -> None:
    assert invoke(*BASE, "--loss", "0.05", "--simulations", "2000") == 0
    text = capsys.readouterr().out
    lines = text.splitlines()
    assert lines[0] == "# Change plan: interval rule"
    assert lines[2] == (
        "96 tasks. Experimental interval rule (arci-change/3): block above 2.0 points, "
        "pass below 5.0 points."
    )
    assert plan_change.INTERVAL_ASSUMPTIONS in lines
    for phrase in (
        "task pairs vary independently within a round",
        "rounds are independent of one another",
        "the mean loss is the same in every round",
        "If a real loss also removes gains, BLOCK is more likely than shown here.",
        "projection from the stated rates",
        "not a guarantee",
    ):
        assert phrase in plan_change.INTERVAL_ASSUMPTIONS
    assert "Estimated from 2000 campaigns for each row, seed 25." in text
    assert (
        "Task runs count one discovery launch and two launches for each round. "
        "Each launch runs 96 tasks."
    ) in lines
    assert (
        "Target: BLOCK with probability at least 4/5. Losses are searched in steps of half "
        "a point from 2.5 to 50.0 points."
    ) in lines
    (sentence,) = [line for line in lines if line.startswith("- With 96 tasks and 5 rounds")]
    assert " this plan blocks a loss of 9.0 points or more about 4 times in 5. " in sentence
    assert "A smaller loss is blocked less often." in sentence
    assert "With no loss it ends PASS in about 7" in sentence
    assert lines.count("## No change") == 1 and lines.count("## Mean loss 5.0 points") == 1
    assert "For each pair: loss 1/10, tie 17/20, gain 1/20." in lines
    rows = [line for line in lines if line.startswith("| 5 | 17/64 | ")]
    assert len(rows) == 2 and all(" estimated [" in row for row in rows)
    assert text.isascii()


def test_a_cap_the_kernel_refuses_is_listed_and_not_simulated(capsys: Capture) -> None:
    args = ["--rule", "interval", "--tasks", "50", "--differ", "1/10", "--simulations", "50"]
    plan = plan_json(capsys, *args, "--max-rounds", "2,5")
    with pytest.raises(ValueError) as refusal:
        ci.check_plan(50, 2, 10)
    assert plan["refused_caps"] == [{"cap": 2, "message": str(refusal.value)}]
    assert "the smallest --max-rounds that can is 3" in str(refusal.value)
    assert [row["cap"] for row in plan["scenarios"][0]["rows"]] == [5]
    assert [catch["cap"] for catch in plan["catch"]] == [5]
    assert invoke(*args, "--max-rounds", "2") == 0
    text = capsys.readouterr().out
    assert f"Refused cap 2: {refusal.value}" in text.splitlines()
    assert "## No change" not in text and "## What each cap can catch" not in text
    plan = plan_json(capsys, *args, "--max-rounds", "2000,2001,100001")
    assert plan["refused_caps"] == [
        {"cap": 2001, "message": "registered pairs exceed 100000"},
        {"cap": 100001, "message": "--max-rounds must be between 1 and 100000"},
    ]


def test_no_loss_within_the_search_reaches_the_target(capsys: Capture) -> None:
    args = ["--rule", "interval", "--tasks", "96", "--max-rounds", "5", "--simulations", "200"]
    plan = plan_json(capsys, *args, "--differ", "97/100")
    assert plan["searched_losses"] == ["1/40", "3/100"]
    (catch,) = plan["catch"]
    assert (catch["status"], catch["loss"], catch["block_at_loss"]) == ("not found", None, None)
    assert catch["message"].startswith(
        "With 96 tasks and 5 rounds no loss up to 3.0 points is blocked about 4 times in 5. "
    )


EMPTY_RANGES = [
    (
        ["--differ", "199/200"],
        "with a share 199/200 of differing pairs no loss above the block margin of 2.0 "
        "points is possible in steps of half a point",
        "about 3%",
    ),
    (
        ["--differ", "0.999", "--loss", "0.001"],
        "with a share 999/1000 of differing pairs no loss above the block margin of 2.0 "
        "points is possible in steps of half a point",
        "about 3%",
    ),
    (
        ["--differ", "1/10", "--block-above", "3/5", "--pass-below", "4/5"],
        "the block margin of 60.0 points is not below the 50.0 points where the search stops",
        "all",
    ),
]


@pytest.mark.parametrize("extra,reason,calm", EMPTY_RANGES, ids=["differ", "loss", "margin"])
def test_an_empty_search_range_is_not_reported_as_a_search(
    extra: list[str], reason: str, calm: str, capsys: Capture
) -> None:
    args = ["--rule", "interval", "--tasks", "96", "--max-rounds", "5", "--simulations", "200"]
    plan = plan_json(capsys, *args, *extra)
    assert plan["searched_losses"] is None
    (catch,) = plan["catch"]
    assert (catch["status"], catch["loss"], catch["block_at_loss"]) == ("not searched", None, None)
    assert catch["message"] == (
        f"With 96 tasks and 5 rounds no loss was searched: {reason}. "
        f"With no loss it ends PASS in {calm} of the simulated campaigns."
    )
    assert "is blocked" not in catch["message"] and "no loss up to" not in catch["message"]
    assert invoke(*args, *extra) == 0
    lines = capsys.readouterr().out.splitlines()
    # The target is still stated, without a range of searched losses.
    assert "Target: BLOCK with probability at least 4/5." in lines
    assert f"- {catch['message']}" in lines


def test_one_task_and_one_time_read_in_the_singular(capsys: Capture) -> None:
    args = ["--rule", "interval", "--tasks", "1", "--max-rounds", "200", "--differ", "1/10"]
    assert invoke(*args, "--simulations", "50", "--target-probability", "1/3") == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[2].startswith("1 task. Experimental interval rule (arci-change/3): ")
    assert (
        "Task runs count one discovery launch and two launches for each round. "
        "Each launch runs 1 task."
    ) in lines
    (sentence,) = [line for line in lines if line.startswith("- With 1 task and 200 rounds ")]
    assert " about 1 time in 3. " in sentence
    assert "1 tasks" not in "\n".join(lines) and "1 times" not in "\n".join(lines)


def test_target_wording(capsys: Capture) -> None:
    args = [*BASE, "--simulations", "200", "--target-verdict", "BLOCK", "--target-probability"]
    for target, wording in (
        ("1/2", "about 1 time in 2"),
        ("9/10", "about 9 times in 10"),
        ("0.801", "with an estimated probability of at least 801/1000"),
        ("1", "in every simulated campaign"),
    ):
        assert wording in plan_json(capsys, *args, target)["catch"][0]["message"]


REFUSALS = [
    (["--differ", "1/10"], "--differ requires --rule interval"),
    # Two names read as they do in check-change.
    (
        ["--block-above", "0", "--pass-below", "1/20"],
        "--block-above and --pass-below require --rule interval",
    ),
    (
        ["--block-above", "0", "--pass-below", "1/20", "--loss", "0"],
        "--block-above, --pass-below and --loss require --rule interval",
    ),
    (["--rule", "interval"], "--rule interval requires --tasks"),
    (["--rule", "interval", "--tasks", "96"], "--rule interval requires --max-rounds"),
    (
        ["--rule", "interval", "--tasks", "96", "--max-rounds", "5"],
        "--rule interval requires --differ",
    ),
    ([*BASE, "--pilot", "missing"], "pilot projection is not available for the interval rule"),
    ([*BASE, "--margin", "1/10"], "--rule interval cannot be combined with --margin"),
    (
        [*BASE, "--baseline-rate", ".9", "--candidate-rate", ".9", "--agreement", ".9"],
        "--rule interval cannot be combined with --baseline-rate, --candidate-rate, --agreement",
    ),
    (
        [*BASE, "--cluster", "round", "--floor", "1/2", "--critical", "t"],
        "--rule interval cannot be combined with --cluster, --floor, --critical",
    ),
    (
        [*BASE, "--target-verdict", "PASS"],
        "--rule interval cannot be combined with --target-verdict PASS",
    ),
    ([*BASE[:-2], "--differ", "1"], "--differ must be in [0, 1)"),
    ([*BASE[:-2], "--differ", "-1/2"], "--differ must be in [0, 1)"),
    ([*BASE[:-2], "--differ", "a tenth"], "--differ must be a rational or decimal"),
    ([*BASE[:-2], "--differ", "1/0"], "--differ has zero denominator"),
    (
        [*BASE[:-2], "--differ", "0.12345678"],
        "--differ needs a numerator and a denominator of at most 7 digits",
    ),
    ([*BASE, "--loss", "nan"], "--loss must be a rational or decimal"),
    ([*BASE, "--loss", "19/20"], "--differ plus --loss must be at most 1"),
    ([*BASE, *(["--loss", "1/20"] * 5)], "at most 4 losses are supported"),
    ([*BASE, "--block-above", "1/3"], "--block-above must be a whole multiple of 1/200"),
    (
        [*BASE, "--block-above", "1/10"],
        "--block-above must be below the default --pass-below 1/20",
    ),
    (
        [*BASE, "--pass-below", "1/100"],
        "--pass-below must be above the default --block-above 1/50",
    ),
    (
        [*BASE, "--block-above", "1/20", "--pass-below", "1/20"],
        "--block-above must be below --pass-below",
    ),
    ([*BASE, "--pass-below", "1"], "--pass-below must be in [0, 1)"),
    ([*BASE, "--tasks", "0"], "--tasks must be positive"),
    ([*BASE, "--tasks", "100001"], "registered pairs exceed 100000"),
    ([*BASE, "--max-rounds", "0"], "supply at most 8 caps, each at least 1"),
    ([*BASE, "--max-rounds", "1,2,3,4,5,6,7,8"], "supply at most 8 caps, each at least 1"),
    ([*BASE, "--simulations", "0"], "--simulations must be positive"),
    (
        [*BASE, "--max-rounds", "95", "--simulations", "20001"],
        "--simulations times the sum of the caps exceeds 2000000: "
        "lower --simulations or give fewer or smaller caps",
    ),
    # 20000 campaigns by default: the caps can sum to 100 and no more.
    (
        ["--rule", "interval", "--tasks", "20", "--max-rounds", "50,51", "--differ", "3/10"],
        "--simulations times the sum of the caps exceeds 2000000: "
        "lower --simulations or give fewer or smaller caps",
    ),
    ([*BASE, "--target-probability", "0"], "--target-probability must be in (0, 1]"),
    ([*BASE, "--target-probability", "3/2"], "probability outside [0, 1]: 3/2"),
    ([*BASE, "--differ", "1" * 4001], "rate spelling exceeds 4000 characters"),
]


@pytest.mark.parametrize("args,message", REFUSALS, ids=[message for _, message in REFUSALS])
def test_refusals(args: list[str], message: str, capsys: Capture) -> None:
    assert invoke(*args) == 3
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err == f"error: {message}\n"


def test_parser_errors_and_help(capsys: Capture) -> None:
    assert invoke("--rule", "other") == 2
    assert invoke(*BASE, "--max-rounds", "five") == 2
    capsys.readouterr()
    assert invoke("--rule", "interval", "--help") == 0
    extended = capsys.readouterr().out
    for option in plan_change.INTERVAL_OPTIONS:
        assert option in extended
    # Without one of the new options the planner keeps the parser it had. Its help gains
    # one closing line that points to the interval mode and lists none of its options.
    assert invoke("--help") == 0
    released = capsys.readouterr().out
    pointer = "Experimental interval rule: see `arci plan change --rule interval --help`.\n"
    assert released.endswith(pointer) and pointer not in extended
    body = released.removesuffix(pointer)
    assert not any(option in body for option in plan_change.INTERVAL_OPTIONS)
    assert "--pilot" in released and "--simulations" not in released


def test_the_recipe_shows_the_output_of_its_command(capsys: Capture) -> None:
    recipe = RECIPE.read_text("utf-8")
    section = recipe[recipe.index("\n## Plan for the interval rule\n") :]
    blocks = re.findall(r"^```(\w*)\n(.*?)^```$", section, re.MULTILINE | re.DOTALL)
    (command,) = [body for language, body in blocks if language == "sh"]
    (shown,) = [body for language, body in blocks if language == "text"]
    words = shlex.split(command)
    assert words[:5] == ["arci", "plan", "change", "--rule", "interval"]
    assert main(words[1:]) == 0
    assert capsys.readouterr().out == shown


def test_the_recipes_name_the_refused_options_and_point_to_this_mode() -> None:
    recipe = " ".join(RECIPE.read_text("utf-8").split())
    sentence = recipe[recipe.index("This mode cannot be combined with ") :]
    sentence = sentence[: sentence.index(".") + 1]
    # Every option that test_refusals shows to be refused with this mode.
    prefix = "--rule interval cannot be combined with "
    refused = {"--pilot"}
    for _, message in REFUSALS:
        if message.startswith(prefix):
            refused.update(message.removeprefix(prefix).split(", "))
    assert len(refused) == 9 and "--critical" in refused
    for option in refused:
        assert f"`{option}`" in sentence
    assert "`--seed`" in recipe and "the caps can sum to 100" in recipe
    check_change = " ".join((RECIPES / "check-change.md").read_text("utf-8").split())
    assert "There is no projection for it yet" not in check_change
    assert (
        "`arci plan change --pilot` is also refused for a campaign of this rule. A projection "
        "from a finished pilot is not available for it. To plan from stated rates, use "
        "`arci plan change --rule interval`: see "
        "[Plan for the interval rule](plan-change.md#plan-for-the-interval-rule)."
    ) in check_change

"""Planning uses the sealed rule's round decisions and its actual launch budget."""

from __future__ import annotations

import json
from collections import Counter
from fractions import Fraction
from random import Random
from typing import Any

import pytest

from arci.change_tuned import TunedState, build_rule
from arci.plan_change_interval import Rounds, pair_law, stream_seed
from arci.plan_change_tuned import ErrorRounds, estimate
from arci.schema import Verdict
from arci.stats import wilson
from bench.research import main

Capture = pytest.CaptureFixture[str]
BASE = ["--tasks", "50", "--margin", ".1", "--max-rounds", "8", "--differ", ".2"]


def invoke(*args: str) -> int:
    return main(["plan", "change", "--rule", "tuned", *args])


def plan(capsys: Capture, *args: str) -> dict[str, Any]:
    assert invoke(*args, "--format", "json") == 0
    captured = capsys.readouterr()
    assert not captured.err
    return json.loads(captured.out)


def test_tuned_help_is_specific(capsys: Capture) -> None:
    assert main(["plan", "change", "--rule=tuned", "--help"]) == 0
    help_text = capsys.readouterr().out
    for flag in ("--differ", "--loss", "--error-rate", "--margin", "--max-rounds"):
        assert flag in help_text
    for flag in ("--pass-below", "--block-above", "--floor", "--baseline-rate", "--pilot"):
        assert flag not in help_text


@pytest.mark.parametrize("cluster,cap", [("none", 20), ("round", 45)])
@pytest.mark.parametrize("errors", [Fraction(0), Fraction(1, 50)])
def test_matches_round_records(cluster: str, cap: int, errors: Fraction) -> None:
    tasks, simulations, seed = 20, 48, 53
    rule = build_rule(
        "plan",
        [str(i) for i in range(tasks)],
        cap,
        margin="1/10",
        cluster="round" if cluster == "round" else "none",
    )
    law = pair_law(Fraction(1, 8), Fraction(0))
    result = estimate(rule, law, errors, simulations, seed)
    clean = Rounds(tasks, law)
    noisy = ErrorRounds(tasks, law, errors)
    rng = Random(stream_seed(seed, tasks, cap))
    stops: list[int] = []
    counts: Counter[Verdict] = Counter()
    for _ in range(simulations):
        state = TunedState(rule)
        for _round in range(cap):
            if errors:
                losses, gains, low, high, both = noisy.draw(rng)
            else:
                losses, gains = clean.draw(rng.random(), rng.random())
                low = high = both = 0
            ties = tasks - losses - gains - low - high - both
            look = state.advance(
                losses, ties, gains, known_losses=low, known_gains=high, missing_both=both
            )
            if look.held or look.verdict is not Verdict.INCONCLUSIVE or look.round == cap:
                stops.append(look.round)
                counts[look.verdict] += 1
                break
    assert counts == Counter(result.counts)
    assert result.mean_rounds == Fraction(sum(stops), simulations)
    assert result.p95_rounds == sorted(stops)[45]  # 46th of 48, nearest rank


def test_mcar_counts_include_both_kinds_of_one_arm_loss() -> None:
    # Latent losses .3, gains .1. Single errors leave a possible loss in .6 of cases
    # and a possible gain in .4, whichever pass rate produced the ties.
    rng = Random(612)
    draw = ErrorRounds(100, pair_law(Fraction(1, 5), Fraction(1, 5)), Fraction(1, 10))
    samples = [draw.draw(rng) for _ in range(4000)]
    assert all(min(sample) >= 0 and sum(sample) <= 100 for sample in samples)
    means = [sum(column) / len(samples) for column in zip(*samples, strict=True)]
    assert means == pytest.approx([24.3, 8.1, 10.8, 7.2, 1], abs=0.3)


def test_each_cap_keeps_its_own_stake_and_smallest_qualifying_cap(capsys: Capture) -> None:
    args = [
        "--tasks",
        "100",
        "--margin",
        ".02",
        "--max-rounds",
        "20,1,10",
        "--differ",
        "0",
        "--simulations",
        "100",
    ]
    result = plan(capsys, *args)
    assert result["schema"] == "arci.plan.change.v4"
    assert result["rule"]["schema_version"] == "arci-change/4"
    assert result["rule"]["seed"] == 25 and result["rule"]["margin"] == "1/50"
    assert result["error_rate"] == "0"
    assert result["target"] == {"verdict": "PASS", "probability": "4/5"}
    assert [r["cap"] for r in result["refused_caps"]] == [1]
    (scenario,) = result["scenarios"]
    assert scenario["target"]["cap"] == 10
    long, short = scenario["rows"]
    assert long["stake"] != short["stake"]
    for row in scenario["rows"]:
        stop = row["floors"]["never_differs_pass_round"]
        assert row["PASS"] == "1" and row["ERROR"] == "0"
        assert int(row["mean_launches"]) == row["p95_launches"] == 1 + 2 * stop
        assert row["max_launches"] == 1 + 2 * row["cap"]
    assert invoke(*args) == 0
    text = capsys.readouterr().out
    assert "Refused cap 1" in text and "Cap 10 is the smallest listed cap" in text
    assert "Mean launches | p95 launches | Max launches" in text
    assert "95% Wilson" in text and "seed 25" in text


def test_all_outcomes_wilson_and_block_target(capsys: Capture) -> None:
    args = [
        *BASE,
        "--loss",
        ".1",
        "--loss",
        ".5",
        "--target-verdict",
        "BLOCK",
        "--error-rate",
        ".01",
        "--simulations",
        "250",
    ]
    result = plan(capsys, *args)
    assert plan(capsys, *args, "--seed", "25") == result
    assert plan(capsys, *args, "--seed", "26") != result
    unchanged, boundary, loss = result["scenarios"]
    assert unchanged["target"]["cap"] is None
    assert boundary["target"]["status"] == "not applicable"
    assert loss["target"]["cap"] == 8
    for scenario in result["scenarios"]:
        (row,) = scenario["rows"]
        assert sum(Fraction(row[v.value]) for v in Verdict) == 1
        for v in Verdict:
            count = Fraction(row[v.value]) * 250
            assert count.denominator == 1
            assert row["wilson_95"][v.value] == pytest.approx(wilson(int(count), 250))
        assert Fraction(row["mean_launches"]) == 1 + 2 * Fraction(row["mean_rounds"])
        assert 3 <= row["p95_launches"] <= row["max_launches"] == 17


def test_error_and_target_uncertainty(capsys: Capture) -> None:
    uncertain = plan(capsys, *BASE, "--differ", "0", "--simulations", "1")["scenarios"][0]
    assert uncertain["rows"][0]["PASS"] == "1"
    assert uncertain["target"]["status"] == "undetermined"
    assert uncertain["target"]["cap"] is None
    noisy = plan(capsys, *BASE, "--error-rate", ".99", "--simulations", "100")["scenarios"][0]
    assert noisy["rows"][0]["ERROR"] == "1"
    assert noisy["rows"][0]["p95_launches"] == 3
    assert noisy["target"]["status"] == "not met"


def test_round_units_and_refused_caps(capsys: Capture) -> None:
    result = plan(
        capsys,
        *BASE,
        "--max-rounds",
        "39",
        "--cluster",
        "round",
        "--differ",
        "0",
        "--simulations",
        "20",
    )
    assert result["refused_caps"][0]["cap"] == 8
    (row,) = result["scenarios"][0]["rows"]
    assert row["stake"] == "9/10" and row["mean_launches"] == "79"
    refused = plan(capsys, *BASE, "--cluster", "round")
    assert refused["scenarios"][0]["rows"] == []
    assert refused["scenarios"][0]["target"]["cap"] is None


@pytest.mark.parametrize(
    "args,problem",
    [
        (BASE[:2], "--margin"),
        (BASE[:4], "--max-rounds"),
        (BASE[:-2], "--differ"),
        ([*BASE, "--loss", ".9"], "--differ plus --loss"),
        ([*BASE, "--target-verdict", "BLOCK"], "--loss above --margin"),
        ([*BASE, "--pass-below", ".05"], "--pass-below"),
        ([*BASE, "--critical", "id"], "--critical"),
        ([*BASE, "--pilot", "unused"], "--pilot"),
        ([*BASE, "--floor", ".5"], "--floor"),
        ([*BASE, "--baseline-rate", ".5"], "--baseline-rate"),
        ([*BASE, "--error-rate", "-1/2"], "--error-rate"),
        ([*BASE, "--target-probability", "0"], "--target-probability"),
        ([*BASE, "--simulations", "250001"], "2000000"),
    ],
)
def test_refusals(args: list[str], problem: str, capsys: Capture) -> None:
    assert invoke(*args) == 3
    captured = capsys.readouterr()
    assert not captured.out and problem in captured.err

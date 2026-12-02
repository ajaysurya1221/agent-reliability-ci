"""The older planner projects with the same stake set as the registered campaign."""

from fractions import Fraction

import pytest

from arci.suite_stats import SuiteRule, default_max_errored_pairs, operating_characteristics
from tests.unit.change.test_stakes_option import DEFAULT_STAKES, MALFORMED_STAKES, THREE_STAKES
from tests.unit.planning.test_plan_change import Capture, document
from tests.unit.planning.test_plan_change_v2 import invoke

SCENARIO = [
    "--tasks",
    "12",
    "--margin",
    "1/10",
    "--baseline-rate",
    "1",
    "--candidate-rate",
    "1/2",
    "--max-rounds",
    "7",
]


def test_plan_explicit_default_stakes(capsys: Capture) -> None:
    implicit = document(capsys, *SCENARIO)
    explicit = document(capsys, *SCENARIO, "--stakes", "1/4,1/2")
    assert implicit["rule"]["stakes"] == explicit["rule"]["stakes"] == list(DEFAULT_STAKES)


def test_plan_three_stake_projection(capsys: Capture) -> None:
    default = document(capsys, *SCENARIO)
    options = [*SCENARIO, "--stakes", ",".join(THREE_STAKES)]
    custom = document(capsys, *options)
    assert custom["rule"]["stakes"] == list(THREE_STAKES)
    (row,) = custom["scenarios"][0]["rows"]
    assert row["floors"]["never_differs_pass_round"] == 5
    assert default["scenarios"][0]["rows"][0]["floors"]["never_differs_pass_round"] == 7

    # Baseline always passes; each candidate failure is a loss and each pass a tie.
    rule = SuiteRule(
        Fraction(1, 20),
        Fraction(1, 10),
        tuple(map(Fraction, THREE_STAKES)),
        12,
        7,
        default_max_errored_pairs(12, 7),
    )
    half = Fraction(1, 2)
    oc = operating_characteristics([(half, half, Fraction(0))] * 12, rule)
    assert Fraction(row["PASS"]) == oc.p_pass
    assert invoke(*options) == 0
    report = capsys.readouterr().out
    assert "stakes" in report.lower() and all(stake in report for stake in THREE_STAKES)


@pytest.mark.parametrize("value", MALFORMED_STAKES)
def test_plan_refuses_malformed_stakes(capsys: Capture, value: str) -> None:
    assert invoke(*SCENARIO, "--stakes", value) != 0
    captured = capsys.readouterr()
    assert "stakes" in (captured.out + captured.err).lower()


@pytest.mark.parametrize(
    "options",
    [
        ("--cluster", "none"),
        ("--cluster", "round"),
        ("--floor", "1/2"),
        ("--critical", "task-0"),
        ("--simulations", "3"),
        ("--seed", "17"),
    ],
    ids=lambda options: "=".join(options),
)
def test_plan_refuses_v2_with_stakes(capsys: Capture, options: tuple[str, ...]) -> None:
    assert invoke(*SCENARIO, *options, "--stakes", ",".join(THREE_STAKES)) != 0
    captured = capsys.readouterr()
    assert "stakes" in (captured.out + captured.err).lower()

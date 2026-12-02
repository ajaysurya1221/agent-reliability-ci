"""The older planner projects with the same stake set as the registered campaign."""

from fractions import Fraction

import pytest

from arci.suite_stats import SuiteRule, default_max_errored_pairs, operating_characteristics
from tests.unit.change.test_stakes_option import MALFORMED_STAKES, THREE_STAKES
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
    for fmt in ("json", "markdown"):
        args = [*SCENARIO, "--format", fmt]
        assert invoke(*args) == 0
        implicit = capsys.readouterr()
        assert invoke(*args, "--stakes", "1/4,1/2") == 0
        explicit = capsys.readouterr()
        assert implicit.err == explicit.err == ""
        if fmt == "json":
            assert implicit.out == explicit.out
        else:
            line = "Stakes: 1/4, 1/2.\n"
            assert "Stakes:" not in implicit.out
            assert explicit.out.count(line) == 1
            assert explicit.out.replace(line, "") == implicit.out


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


@pytest.mark.parametrize(("value", "reason"), MALFORMED_STAKES)
def test_plan_refuses_malformed_stakes(capsys: Capture, value: str, reason: str) -> None:
    assert invoke(*SCENARIO, "--stakes", value) == 2
    assert capsys.readouterr().err.rstrip().endswith(f"argument --stakes: {reason}")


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
    assert invoke(*SCENARIO, *options, "--stakes", ",".join(THREE_STAKES)) == 2
    assert (
        capsys.readouterr().err.rstrip().endswith(f"--stakes cannot be combined with {options[0]}")
    )


def test_plan_requires_full_spelling_and_last_stakes_win(capsys: Capture) -> None:
    for prefix in ("--s", "--st", "--sta", "--stak", "--stake"):
        short = f"{prefix}=2/3"
        for flags in [(short,), ("--stakes=1/3", short), (short, "--stakes=1/3")]:
            assert invoke(*SCENARIO, *flags) == 2
            assert capsys.readouterr().err.rstrip().endswith(f"unrecognized arguments: {short}")
    # The existing options still accept their established abbreviations.
    plan = document(capsys, *SCENARIO, "--mar", "1/5", "--stakes=1/3", "--stakes=2/3")
    assert plan["rule"]["margin"] == "1/5"
    assert plan["rule"]["stakes"] == ["2/3"]


@pytest.mark.parametrize(
    ("stake", "margin"), [("1/3012", "1/10"), ("1/9999", "1/10"), ("1/4,1/2", "1/99999")]
)
def test_plan_refuses_unreachable_automatic_cap(capsys: Capture, stake: str, margin: str) -> None:
    args = ["--tasks", "13", "--baseline-rate", "1", "--candidate-rate", "1", "--stakes", stake]
    assert invoke(*args, "--margin", margin) == 3
    message = capsys.readouterr().err
    assert (
        "no cap within 100000 pairs lets an all-ties candidate pass "
        f"with stakes {stake} at margin {margin}" in message
    )
    assert "last legal complete round is 7692 (99996 pairs)" in message
    if stake == "1/3012":
        assert "100000 pairs required" in message
        explicit = document(capsys, *args, "--max-rounds", "7693")
        assert explicit["refused_caps"] == [
            {"cap": 7693, "message": "registered pairs exceed 100000"}
        ]

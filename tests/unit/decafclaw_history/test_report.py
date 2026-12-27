"""The evaluation must count what it says it counts."""

from __future__ import annotations

import csv
import json
import random
from fractions import Fraction
from pathlib import Path

import pytest

from arci.outcomes import outcome_rule_from_mapping, rule_of
from arci.suite_stats import never_differs_pass_round
from bench.decafclaw_history import report
from bench.decafclaw_history.practice import changes
from bench.decafclaw_history.report import Loss, Run, decide, increment, judge, loss, replay


def run(old: str, new: str, cases: int = 40) -> Run:
    """Every case has the same letters."""
    names = [f"case-{n}" for n in range(cases)]
    return Run(dict.fromkeys(names, old), dict.fromkeys(names, new))


MIXED = Run({"a": "P" * 10, "b": "P" * 10}, {"a": "P" * 10, "b": "Pf" * 5})


def test_the_loss_and_its_interval() -> None:
    steady = Run({"a": "P" * 10, "b": "P" * 10}, {"a": "P" * 10, "b": "f" * 10})
    assert loss(steady) == Loss(50, 50, 50)
    found = loss(MIXED)
    assert (found.mean, report.exact_loss(MIXED)) == (25, Fraction(1, 4))
    # The new version's rounds are 100 and 50 in turn, so their standard deviation is 26.35.
    assert found.high - 25 == pytest.approx(2.262 * 26.352 / 10**0.5, abs=0.01)
    assert loss(MIXED.undone).mean == -25


def test_the_values_of_student_t() -> None:
    assert (min(report.T), max(report.T), len(report.T)) == (9, 29, 21)
    assert (report.T[9], report.T[19], report.T[29]) == (2.262, 2.093, 2.045)
    assert list(report.T.values()) == sorted(report.T.values(), reverse=True)


def test_the_spread_of_independent_cases_is_one() -> None:
    # Each case is right in half of the rounds, and all four mixtures come equally often.
    even = {"a": "PPff" * 5, "b": "PfPf" * 5}
    assert report.spread(Run(even, even), even) == pytest.approx(1)
    together = {"a": "Pf" * 10, "b": "Pf" * 10}
    assert report.spread(Run(together, together), together) == pytest.approx(2**0.5)


def test_an_error_is_no_answer() -> None:
    assert report.percent("PPfE") == pytest.approx(200 / 3)
    found = increment("PPfEf", "fPPPE")
    assert (found.minus, found.zero, found.plus, found.errored) == (1, 1, 1, 2)


def test_the_rule_is_the_one_of_compare_sh() -> None:
    script = (report.HERE / "compare.sh").read_text(encoding="utf-8")
    assert "margin=${4:-1/20}" in script
    assert "rounds=${5:-20}" in script
    for cases in {int(change["cases"]) for change in changes()}:
        rule = report.standard_rule(cases)
        assert (rule.delta, rule.max_rounds, rule.n_cells) == (report.MARGIN, report.ROUNDS, cases)
        plan = {
            "schema_version": "arci-outcomes/1",
            "suite_id": "imported-outcomes",
            "tasks": [f"case-{n:03}" for n in range(cases)],
            "alpha": "1/20",
            "margin": "1/20",
            "stakes": ["1/4", "1/2"],
            "max_rounds": 20,
            "max_errored_pairs": rule.max_errored_pairs,
            "fixed_before_runs": True,
        }
        assert rule == rule_of(outcome_rule_from_mapping(plan))


def test_the_verdict_and_when_it_comes() -> None:
    rule = report.standard_rule(40)
    assert decide(rule, [("P" * 40, "P" * 40)] * 20)[0] == "PASS"
    assert decide(rule, [("P" * 40, "f" * 40)] * 20) == ("BLOCK", 1)


def test_replays_of_answers_that_never_change() -> None:
    assert replay(run("P" * 10, "P" * 10), "x")[0] == {"PASS": 1.0}
    assert replay(run("P" * 10, "f" * 10), "x") == ({"BLOCK": 1.0}, 3.0)


def test_which_verdicts_are_wrong() -> None:
    shares = {"PASS": 0.5, "BLOCK": 0.25, "INCONCLUSIVE": 0.25}
    margin = report.MARGIN
    assert report.wrong(shares, margin - Fraction(1, 1000)) == 0.25
    assert report.wrong(shares, margin) == 0.75
    assert report.wrong(shares, margin + Fraction(1, 1000)) == 0.5


def test_the_hardest_point(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(report, "REPLAYS", 200)
    # A case in ten is lost in half of the rounds: a loss of 5 points, or a gain if it is undone.
    cases = {f"case-{n}": "P" * 10 for n in range(10)}
    lost = Run(cases, {**cases, "case-0": "Pf" * 5})
    # A loss of one point, with 20 of 40 cases that come out one way or the other. ARCI would not
    # start with this margin, but a new version that is lucky still gets a PASS.
    chance = random.Random(1)

    def side(last: str) -> dict[str, str]:
        mixed = {f"case-{n}": "".join(chance.sample("PPPPPfffff", 10)) for n in range(20)}
        return {**mixed, **{f"case-{n}": "P" * 10 for n in range(20, 39)}, "case-39": last}

    tiny = Run(side("P" * 10), side("PPPPPPffff"))
    assert never_differs_pass_round(report.standard_rule(40, Fraction(1, 100))) is None
    samples = {"x": lost, "y": lost.undone, "z": Run(cases, cases), "tiny": tiny}
    monkeypatch.setattr(report, "references", lambda: samples)
    monkeypatch.setattr(report, "providers", dict[str, Run])
    rows = [[cell.strip() for cell in line.split("|")[1:-1]] for line in report.margin_table()[2:]]
    assert [row[:2] for row in rows] == [
        ["`x`", "5.00"],
        ["`y undone`", "5.00"],
        ["`z`", "0"],
        ["`tiny`", "1.00"],
        ["Average of the plan", ""],
    ]
    assert rows[2][2:] == ["", ""]
    shown = [[float(cell.rstrip("%")) for cell in rows[n][2:]] for n in (0, 1, 3, 4)]
    assert shown[2][0] > 0
    for column in (0, 1):
        mean = sum(row[column] for row in shown[:3]) / 3
        assert shown[3][column] == pytest.approx(mean, abs=0.06)


def test_cases_that_change_together(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(report, "REPLAYS", 100)
    # The old version has the same 20 cases right in every launch. The new one loses eight of them
    # in half of its launches, and wins four in the others. On average that is a loss of two cases,
    # so 5 points.
    steady = {f"case-{n}": "Pf"[n % 2] * 10 for n in range(40)}
    lost = {f"case-{2 * n}": "Pf" * 5 for n in range(8)}
    won = {f"case-{2 * n + 1}": "Pf" * 5 for n in range(4)}
    jumps = Run(steady, {**steady, **lost, **won})
    assert report.exact_loss(jumps) == Fraction(1, 20)
    monkeypatch.setattr(report, "references", lambda: {"x": jumps, "y": jumps.undone})
    monkeypatch.setattr(report, "providers", dict[str, Run])
    lines = report.together_table(["x", "y"])[2:]
    rows = [[cell.strip() for cell in line.split("|")[1:-1]] for line in lines]
    assert [(row[0], row[3]) for row in rows] == [
        (name, drawn)
        for name in ("`x`", "`y undone`")
        for drawn in ("whole launches", "single cases")
    ]
    # `y` is undone, because its new version is the better one. So both have the same loss.
    assert rows[0][1:3] == rows[2][1:3]
    assert float(rows[0][1]) == 1  # nothing varies
    assert float(rows[0][2]) > 1.2
    whole, single = (sum(float(cell.rstrip("%")) for cell in row[4:]) for row in rows[:2])
    assert whole > single

    # With single cases, both versions are right as often as before, but not in the same launches.
    chance = random.Random(3)
    drawn = [report.apart(chance, jumps.new) for _ in range(2000)]
    assert sum(map(report.percent, drawn)) / 2000 == pytest.approx(45, abs=0.5)
    assert len(set(drawn)) > 500 > 2 == len(set(jumps.rounds(jumps.new)))


def test_one_launch_of_each_version() -> None:
    half = run("P" * 10, "Pf" * 5)
    assert (report.one_launch_each(half, 0), report.one_launch_each(half, 5)) == (0.5, 0.5)
    slightly = run("P" * 10, "P" * 10)
    slightly = Run(slightly.old, {**slightly.new, "case-0": "f" * 10})
    assert (report.one_launch_each(slightly, 0), report.one_launch_each(slightly, 5)) == (1, 0)


@pytest.mark.parametrize(
    ("low", "high", "passed", "blocked"),
    [
        (-1, 4.9, "right", "WRONG"),
        (-1, 5, "open", "WRONG"),
        (3, 7, "open", "open"),
        (5, 8, "WRONG", "open"),
        (5.1, 8, "WRONG", "right"),
    ],
)
def test_when_a_verdict_is_right(low: float, high: float, passed: str, blocked: str) -> None:
    true = Loss((low + high) / 2, low, high)
    assert (judge("PASS", true), judge("BLOCK", true)) == (passed, blocked)
    assert judge("INCONCLUSIVE", true) == "no verdict to check"


def _grades(path: Path, **outcomes: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        csv.writer(stream).writerows([("task_id", "outcome"), *outcomes.items()])


@pytest.fixture
def records(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(report, "RESULTS", tmp_path / "results")
    first = tmp_path / "runs" / "cb0e7dce"
    first.mkdir(parents=True)
    (first / "verdict.txt").write_text("VERDICT: ERROR (exit 3)\n")
    second = tmp_path / "runs" / "cb0e7dce.2"  # the machine stopped
    second.mkdir()
    (second / "verdict.txt").write_text("arci check-change verdict\n")
    again = tmp_path / "runs" / "cb0e7dce.3"
    _grades(again / "round-001" / "baseline.csv", a="pass", b="fail")
    _grades(again / "round-001" / "candidate.csv", a="fail", b="error")
    _grades(again / "round-002" / "baseline.csv", a="pass", b="pass")  # it ended here
    (again / "plan.json").write_text(json.dumps({"margin": "1/20", "max_rounds": 20}))
    (again / "verdict.txt").write_text("arci check-change verdict\nVERDICT: BLOCK (exit 1)\n")
    for sample, versions in (("cb0e7dce", ("old", "new")), ("999a09cd-sonnet", ("new",))):
        for number in range(1, 12):
            for version in versions:
                name = f"{number:03}-{version}.csv"
                if (number, version) != (11, "new"):  # the last round is not complete
                    b = "pass" if version == "old" else "fail"
                    _grades(tmp_path / "samples" / sample / name, a="pass", b=b)
    broken = tmp_path / "samples" / "cb0e7dce" / "003-old.broken-1766800000.stdout"
    broken.write_text("")
    return tmp_path


def test_collect_and_load(records: Path) -> None:
    report.collect(records / "runs", records / "samples")
    assert report.broken() == 1
    assert report.load("runs") == {"cb0e7dce.3": Run({"a": "P", "b": "f"}, {"a": "f", "b": "E"})}
    said = {name: (row["verdict"], row["rounds"]) for name, row in report.verdicts().items()}
    assert said == {
        "cb0e7dce": ("ERROR", "0"),
        "cb0e7dce.2": ("interrupted", "0"),
        "cb0e7dce.3": ("BLOCK", "1"),
    }
    # Only the rounds that both versions have, and nothing about the switch without both models.
    ten = Run({"a": "P" * 10, "b": "P" * 10}, {"a": "P" * 10, "b": "f" * 10})
    assert report.references() == {"cb0e7dce": ten}


def test_the_table_has_every_run(records: Path) -> None:
    report.collect(records / "runs", records / "samples")
    rows = [line.split(" | ") for line in report.verdict_table()[2:]]
    assert [(row[0], row[2], row[-1]) for row in rows] == [
        ("| `cb0e7dce`", "ERROR", "no verdict to check |"),
        ("| `cb0e7dce.2`", "interrupted", "no verdict to check |"),
        ("| `cb0e7dce.3`", "BLOCK", "right |"),
    ]
    assert rows[2][4:7] == ["100.0%", "50.0%", "+50.0 (+50.0 to +50.0) in 10 rounds"]
    assert len(report.other_table()) == 2
    # The run with a verdict has 1 of 2 right with the old version, and none with the new one.
    assert "-50.00 points" in report.conditions()[2]


def test_the_summary_counts_the_first_verdict(records: Path) -> None:
    second = records / "runs" / "cb0e7dce.2" / "verdict.txt"
    report.collect(records / "runs", records / "samples")
    lines = report.summary_table()
    head = "| 1 | the changes, Claude Haiku 5.5 |"
    assert lines[2] == f"{head} 1 | 0 | 1 | 0 | 1 | 0 | 0 |"  # an ERROR does not count
    assert all(line.endswith("| 0 | 0 | 0 | 0 |  |  |  |") for line in lines[3:])
    second.write_text("VERDICT: PASS (exit 0)\n")  # wrong, because the loss is 50 points
    report.collect(records / "runs", records / "samples")
    assert report.summary_table()[2] == f"{head} 1 | 1 | 0 | 0 | 0 | 1 | 0 |"


def test_a_run_and_its_sample_need_the_same_cases(records: Path) -> None:
    for version in ("baseline", "candidate"):
        file = records / "runs" / "cb0e7dce.3" / "round-001" / f"{version}.csv"
        _grades(file, a="pass", b="pass", c="pass")
    report.collect(records / "runs", records / "samples")
    with pytest.raises(SystemExit, match=r"cb0e7dce\.3 has other cases"):
        report.verdict_table()


def test_without_any_verdict(records: Path) -> None:
    (records / "runs" / "cb0e7dce.3" / "verdict.txt").unlink()
    report.collect(records / "runs", records / "samples")
    assert len(report.conditions()) == 2


def test_a_short_sample_says_nothing(records: Path) -> None:
    (records / "samples" / "cb0e7dce" / "010-old.csv").unlink()
    (records / "samples" / "cb0e7dce" / "011-old.csv").unlink()
    report.collect(records / "runs", records / "samples")
    assert report.references() == {}


def test_the_switch_takes_one_side_from_each_model(records: Path) -> None:
    for number in range(1, 11):
        name = f"{number:03}-new.csv"
        _grades(records / "samples" / "999a09cd" / name, a="fail", b="fail")
        old = f"{number:03}-old.csv"
        _grades(records / "samples" / "999a09cd" / old, a="pass", b="pass")
    report.collect(records / "runs", records / "samples")
    switch = report.references()["sonnet-to-haiku"]
    assert (switch.old["a"], switch.new["a"]) == ("P" * 10, "f" * 10)


def test_the_other_provider_and_the_judge(
    records: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    samples, commit = records / "samples", "38a7a7e8"
    cases = [f"{letter}{n}" for letter in "ab" for n in range(6)]
    for number in range(1, 11):
        for version, grade in (("old", "pass"), ("new", "fail")):
            name = f"{number:03}-{version}"
            _grades(samples / f"{commit}-luna" / f"{name}.csv", **dict.fromkeys(cases, grade))
            _grades(samples / commit / f"{name}.csv", **dict.fromkeys(cases, "pass"))
            # The opinion is always yes. The key is right about a, and never about b.
            lines = [f"{case},pass,{grade if case < 'b' else 'fail'}" for case in cases]
            judged = samples / f"{commit}-luna" / f"{name}.judged.csv"
            judged.write_text("\n".join(["task_id,opinion,key", *lines]))
        name = f"{number:03}-new.csv"
        _grades(samples / f"{commit}-terra" / name, **dict.fromkeys(cases, "pass"))
    report.collect(records / "runs", samples)
    found = report.references()
    assert list(found) == ["cb0e7dce", commit, f"{commit}-luna", f"{commit}-terra-to-luna"]
    both = Run(dict.fromkeys(cases, "P" * 10), dict.fromkeys(cases, "f" * 10))
    assert found[f"{commit}-luna"] == found[f"{commit}-terra-to-luna"] == both
    switch = f"{commit}-haiku-to-luna"
    assert report.providers() == {switch: both}
    assert report.later_table() == []  # a sample, but no run
    run = records / "runs" / switch
    for arm, grade in (("baseline", "pass"), ("candidate", "fail")):
        _grades(run / "round-001" / f"{arm}.csv", **dict.fromkeys(cases, grade))
    (run / "plan.json").write_text(json.dumps({"margin": "1/20", "max_rounds": 20}))
    (run / "verdict.txt").write_text("VERDICT: BLOCK (exit 1)\n")
    report.collect(records / "runs", samples)
    _, _, row, _, missing = report.later_table()
    assert row.startswith(f"| `{switch}` | 12 | BLOCK | 1 | 100.0% | 0.0% | +100.0 ")
    assert row.endswith("in 10 rounds | right |  |")  # and nothing after the first 10 rounds
    assert (missing.startswith("Not run: `b29df38f-"), missing.count("`")) == (True, 24)
    assert not any(switch in line for line in report.verdict_table() + report.other_table())
    table = report.judge_table()
    assert table[2] == (f"| `{commit}-luna` | +100.0 | +0.0 | +50.0 | BLOCK | too short | BLOCK |")
    assert "`opinion` calls 100.0% of the right picks right and 0.0% of the wrong" in table[4]
    assert "`key` calls 50.0% of the right picks right and 100.0% of the wrong" in table[6]
    others = ["cb0e7dce", commit, f"{commit}-terra-to-luna"]
    assert table[-1] == f"Not graded in full by the judge: {', '.join(others)}."
    apart = report.judge_table(report.providers)
    assert apart[2:] == ["", f"Not graded in full by the judge: {switch}."]
    assert capsys.readouterr().out == ""
    # If the judge broke off in one version, the grades of the other one say nothing.
    (samples / f"{commit}-luna" / "010-old.judged.csv").unlink()
    report.collect(records / "runs", samples)
    assert f"{commit}-luna: the judge did not finish" in capsys.readouterr().out
    assert len(report.judge_table()) == 4


def test_the_switch_that_came_later_has_its_own_check(records: Path) -> None:
    switch, samples = "9072e8e8-haiku-to-luna", records / "samples"
    for number in range(1, 22):
        # Luna loses 1 of 2 cases in the first 10 rounds, and none after them.
        luna = "fail" if number <= 10 else "pass"
        for name, grade in (("9072e8e8", "pass"), ("9072e8e8-luna", luna)):
            for version in ("old", "new"):
                _grades(samples / name / f"{number:03}-{version}.csv", a="pass", b=grade)
    (records / "runs" / switch).mkdir()  # it ended before its plan
    report.collect(records / "runs", samples)
    row = report.later_table()[2]
    assert row.startswith(f"| `{switch}` | 2 | interrupted | 0 | 100.0% | 76.2% | +23.8 ")
    assert row.endswith("| no verdict to check | +0.0 (+0.0 to +0.0) |")


def test_the_grades_of_a_pair_are_only_about_that_pair(monkeypatch: pytest.MonkeyPatch) -> None:
    ten = Run({"a": "P" * 10}, {"a": "f" * 10})
    names = ("9072e8e8", "9072e8e8-luna")
    graded = {f"{name} {way}": ten for name in names for way in ("pair", "older-key")}

    def load(name: str) -> dict[str, Run]:
        return graded if name == "judged-more" else dict.fromkeys(names, ten)

    monkeypatch.setattr(report, "load", load)
    assert set(report.references("pair", "judged-more")) == set(names)
    assert report.providers("pair", "judged-more") == {}
    assert list(report.providers("older-key", "judged-more")) == ["9072e8e8-haiku-to-luna"]


def test_the_table_of_other_runs(records: Path) -> None:
    (records / "runs" / "57728d8c-sonnet").mkdir()  # it ended before its plan
    report.collect(records / "runs", records / "samples")
    assert report.other_table()[2:] == ["| `57728d8c-sonnet` |  | interrupted | 0 |  |  |"]


def test_the_list_of_changes() -> None:
    listed = changes()
    assert (len(listed), sum(int(change["cases"]) for change in listed)) == (21, 1041)
    assert sum(len(change["skip"].split()) for change in listed) == 3
    few = [change for change in listed if int(change["tools"]) <= 128]
    assert (len(few), sum(int(change["cases"]) for change in few)) == (13, 470)
    assert {name[:8] for name in report.SWITCHES if "luna" in name} < {c["commit"][:8] for c in few}
    assert report.later() == [f"{change['commit'][:8]}-haiku-to-luna" for change in few]
    assert [change["commit"][:8] for change in listed if change["tests"] == "none"] == ["a4d0d42f"]
    assert [change["merged"] for change in listed] == sorted(change["merged"] for change in listed)

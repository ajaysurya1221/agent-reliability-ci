from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path

import pytest

from arci.cli import main
from arci.judge import (
    TaskLabels,
    _tail_at_least,  # pyright: ignore[reportPrivateUsage]  # the exact tails are the contract
    _tail_at_most,  # pyright: ignore[reportPrivateUsage]
    check_judge,
    decide,
    lower_bound,
    upper_bound,
)
from arci.schema import Verdict

ALPHA = Fraction(1, 20)


def _tasks(n: int, unstable: int, errored: int = 0, runs: int = 3) -> list[TaskLabels]:
    tasks: list[TaskLabels] = []
    for i in range(n):
        if i < unstable:
            labels = ("pass", "fail") + ("pass",) * (runs - 2)
        elif i < unstable + errored:
            labels = ("pass", "error") + ("pass",) * (runs - 2)
        else:
            labels = ("pass",) * runs
        tasks.append(TaskLabels(f"t{i:03d}", labels))  # type: ignore[arg-type]
    return tasks


def _write(tmp_path: Path, name: str, labels: dict[str, str]) -> str:
    path = tmp_path / name
    path.write_text(
        "".join(json.dumps({"task_id": t, "outcome": o}) + "\n" for t, o in labels.items()),
        encoding="utf-8",
    )
    return str(path)


def test_stable_judge_passes() -> None:
    # 0 of 60: P(X <= 0 | 60, 1/20) = 0.95**60 ~ 0.046 <= 1/20.
    decision = decide(_tasks(60, 0))
    assert decision.verdict is Verdict.PASS
    assert decision.exit_code == 0


def test_pass_boundary_is_exact() -> None:
    # 0 of 58: 0.95**58 ~ 0.051 > 1/20, so not PASS yet.
    assert decide(_tasks(58, 0)).verdict is Verdict.INCONCLUSIVE
    assert decide(_tasks(59, 0)).verdict is Verdict.PASS


def test_flaky_judge_blocks() -> None:
    decision = decide(_tasks(40, 8))
    assert decision.verdict is Verdict.BLOCK
    assert decision.exit_code == 1
    assert decision.unstable == 8


def test_middle_is_inconclusive() -> None:
    decision = decide(_tasks(40, 3))
    assert decision.verdict is Verdict.INCONCLUSIVE
    assert decision.exit_code == 2
    assert decision.lower is not None and decision.upper is not None
    assert decision.lower < 0.05 < decision.upper


def test_errors_never_help_a_pass() -> None:
    # 100 tasks, 0 unstable: PASS. Two errors count as unstable for PASS.
    assert decide(_tasks(100, 0)).verdict is Verdict.PASS
    with_errors = decide(_tasks(100, 0, errored=2), max_errored=2)
    assert with_errors.verdict is Verdict.INCONCLUSIVE


def test_too_many_errors_is_error() -> None:
    decision = decide(_tasks(20, 0, errored=2), max_errored=1)
    assert decision.verdict is Verdict.ERROR
    assert decision.exit_code == 3


def test_bounds_match_the_exact_tails() -> None:
    for x, n in ((0, 30), (3, 40), (10, 50), (49, 50)):
        upper = upper_bound(x, n, ALPHA)
        assert float(_tail_at_most(x, n, Fraction(upper))) == pytest.approx(0.05, abs=1e-6)
        if x > 0:
            lower = lower_bound(x, n, ALPHA)
            assert float(_tail_at_least(x, n, Fraction(lower))) == pytest.approx(0.05, abs=1e-6)
    assert lower_bound(0, 10, ALPHA) == 0.0
    assert upper_bound(10, 10, ALPHA) == 1.0


def test_files_must_cover_the_same_tasks(tmp_path: Path) -> None:
    a = _write(tmp_path, "a.jsonl", {"x": "pass", "y": "pass"})
    b = _write(tmp_path, "b.jsonl", {"x": "pass", "y": "pass"})
    c = _write(tmp_path, "c.jsonl", {"x": "pass"})
    decision = check_judge([a, b, c])
    assert decision.verdict is Verdict.ERROR
    assert "task ids differ" in decision.reasons[0]


def test_fewer_than_three_runs_is_refused(tmp_path: Path) -> None:
    a = _write(tmp_path, "a.jsonl", {"x": "pass"})
    b = _write(tmp_path, "b.jsonl", {"x": "pass"})
    decision = check_judge([a, b])
    assert decision.verdict is Verdict.ERROR
    assert "at least 3" in decision.reasons[0]


def test_same_file_twice_is_refused(tmp_path: Path) -> None:
    a = _write(tmp_path, "a.jsonl", {"x": "pass"})
    b = _write(tmp_path, "b.jsonl", {"x": "pass"})
    assert check_judge([a, b, a]).verdict is Verdict.ERROR


def test_bad_outcome_is_an_error(tmp_path: Path) -> None:
    files = [_write(tmp_path, f"{i}.jsonl", {"x": "maybe"}) for i in range(3)]
    assert check_judge(files).verdict is Verdict.ERROR


def test_cli_reports_and_exits(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    labels = {f"t{i}": "pass" for i in range(60)}
    files = [_write(tmp_path, f"run{i}.jsonl", labels) for i in range(3)]
    assert main(["check-judge", *files]) == 0
    assert "arci check-judge: PASS" in capsys.readouterr().out
    assert main(["check-judge", *files, "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["schema"] == "arci-judge-stability/1"
    assert payload["verdict"] == "PASS"
    assert main(["check-judge", *files, "--max-unstable", "2"]) == 3


def test_cli_flaky_labels_block(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    files: list[str] = []
    for run in range(3):
        labels = {f"t{i}": ("fail" if (i < 10 and run == 1) else "pass") for i in range(40)}
        files.append(_write(tmp_path, f"run{run}.jsonl", labels))
    assert main(["check-judge", *files]) == 1
    out = capsys.readouterr().out
    assert "BLOCK" in out
    assert "t0  2/1/0" in out


def test_check_change_does_not_start_with_an_unstable_judge(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    files: list[str] = []
    for run in range(3):
        labels = {f"t{i}": ("fail" if (i < 10 and run == 1) else "pass") for i in range(40)}
        files.append(_write(tmp_path, f"run{run}.jsonl", labels))
    marker = tmp_path / "launched"
    code = main(
        [
            "check-change",
            "--baseline",
            f"touch {marker} && false {{out}}",
            "--candidate",
            f"touch {marker} && false {{out}}",
            "--format",
            "jsonl",
            "--out-dir",
            str(tmp_path / "campaign"),
            "--judge-check",
            *files,
        ]
    )
    assert code == 2
    assert not marker.exists()
    assert not (tmp_path / "campaign").exists()
    assert "check-change did not start" in capsys.readouterr().err


def test_check_change_runs_when_the_judge_is_stable(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    labels = {f"t{i}": "pass" for i in range(60)}
    files = [_write(tmp_path, f"run{i}.jsonl", labels) for i in range(3)]
    monkeypatch.chdir(tmp_path)
    without = main(["check-change", "--example", "--out-dir", str(tmp_path / "a")])
    capsys.readouterr()
    with_judge = main(
        ["check-change", "--example", "--out-dir", str(tmp_path / "b"), "--judge-check", *files]
    )
    assert with_judge == without
    assert "arci check-judge: PASS" in capsys.readouterr().err


EXAMPLES = Path(__file__).resolve().parents[3] / "examples" / "judge_stability"


@pytest.mark.parametrize(
    ("folder", "verdict"), (("steady", Verdict.PASS), ("flaky", Verdict.BLOCK))
)
def test_bundled_examples(folder: str, verdict: Verdict) -> None:
    files = sorted(str(path) for path in (EXAMPLES / folder).glob("run*.jsonl"))
    assert len(files) == 3
    assert check_judge(files).verdict is verdict


def test_naive_gate_example(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    import runpy

    script = EXAMPLES.parent / "naive_gate" / "simulate.py"
    namespace = runpy.run_path(str(script))
    assert namespace["main"](tmp_path) == 0
    assert "ships in 906 of 1000" in capsys.readouterr().out
    rule = tmp_path / "rule.yaml"
    baseline, candidate = str(tmp_path / "baseline.csv"), str(tmp_path / "candidate.csv")
    assert (
        main(["verdict-rule", "--tasks", baseline, "--max-rounds", "12", "--out", str(rule)]) == 0
    )
    code = main(["verdict", str(rule), "--baseline", baseline, "--candidate", candidate])
    assert code == 1
    assert "VERDICT: BLOCK (exit 1)" in capsys.readouterr().out

from __future__ import annotations

import json
import time
from collections.abc import Callable
from fractions import Fraction
from pathlib import Path

import pytest

from arci.cli import main
from arci.importers import OutcomeValue
from arci.judge import (
    TaskLabels,
    check_judge,
    decide,
    lower_bound,
    tail_at_least,
    tail_at_most,
    upper_bound,
)
from arci.schema import Verdict

ALPHA = Fraction(1, 20)
LIMIT = Fraction(1, 20)
EXAMPLES = Path(__file__).resolve().parents[3] / "examples" / "judge_stability"


def _tasks(
    n: int, unstable: int, errored: int = 0, runs: int = 3, flipped_errors: int = 0
) -> list[TaskLabels]:
    """n tasks: `unstable` disagree, `errored` have one error, `flipped_errors` do both."""
    tasks: list[TaskLabels] = []
    for i in range(n):
        labels: tuple[OutcomeValue, ...]
        if i < unstable:
            labels = ("pass", "fail") + ("pass",) * (runs - 2)
        elif i < unstable + errored:
            labels = ("pass", "error") + ("pass",) * (runs - 2)
        elif i < unstable + errored + flipped_errors:
            labels = ("pass", "fail", "error") + ("pass",) * (runs - 3)
        else:
            labels = ("pass",) * runs
        tasks.append(TaskLabels(f"t{i:03d}", labels))
    return tasks


def _write(tmp_path: Path, name: str, labels: dict[str, str]) -> str:
    path = tmp_path / name
    path.write_text(
        "".join(json.dumps({"task_id": t, "outcome": o}) + "\n" for t, o in labels.items()),
        encoding="utf-8",
    )
    return str(path)


def _flaky_files(tmp_path: Path, n: int = 40, flipped: int = 10) -> list[str]:
    files: list[str] = []
    for run in range(3):
        labels = {f"t{i}": ("fail" if (i < flipped and run == 1) else "pass") for i in range(n)}
        files.append(_write(tmp_path, f"run{run}.jsonl", labels))
    return files


def _steady_files(tmp_path: Path, n: int = 60) -> list[str]:
    labels = {f"t{i}": "pass" for i in range(n)}
    return [_write(tmp_path, f"steady{i}.jsonl", labels) for i in range(3)]


# --- the decision -----------------------------------------------------------------------------


def test_stable_judge_passes() -> None:
    decision = decide(_tasks(60, 0))
    assert decision.verdict is Verdict.PASS
    assert decision.exit_code == 0


def test_pass_boundary_is_exact() -> None:
    # 0.95**58 ~ 0.0510 > 1/20 and 0.95**59 ~ 0.0485 <= 1/20.
    assert decide(_tasks(58, 0)).verdict is Verdict.INCONCLUSIVE
    assert decide(_tasks(59, 0)).verdict is Verdict.PASS


def test_pass_allows_a_few_unstable_tasks_in_a_larger_set() -> None:
    decision = decide(_tasks(200, 3))
    assert decision.verdict is Verdict.PASS
    assert decision.upper is not None
    assert f"{decision.upper * 100:.2f}" == "3.83"


@pytest.mark.parametrize("n", (20, 40, 100, 300))
def test_block_boundary_is_exact(n: int) -> None:
    # Find the smallest unstable count whose tail is within alpha; one fewer must not BLOCK.
    first = next(x for x in range(n + 1) if tail_at_least(x, n, LIMIT) <= ALPHA)
    assert decide(_tasks(n, first)).verdict is Verdict.BLOCK
    assert decide(_tasks(n, first - 1)).verdict is not Verdict.BLOCK


@pytest.mark.parametrize("n", (59, 100, 300))
def test_pass_boundary_tracks_the_exact_tail(n: int) -> None:
    last = max(x for x in range(n + 1) if tail_at_most(x, n, LIMIT) <= ALPHA)
    assert decide(_tasks(n, last)).verdict is Verdict.PASS
    assert decide(_tasks(n, last + 1)).verdict is not Verdict.PASS


def test_middle_is_inconclusive() -> None:
    decision = decide(_tasks(40, 3))
    assert decision.verdict is Verdict.INCONCLUSIVE
    assert decision.exit_code == 2
    assert decision.lower is not None and decision.upper is not None
    assert decision.lower < 0.05 < decision.upper


def test_errors_never_help_a_pass() -> None:
    assert decide(_tasks(100, 0)).verdict is Verdict.PASS
    assert decide(_tasks(100, 0, errored=2), max_errored=2).verdict is Verdict.INCONCLUSIVE


def test_errored_flips_never_help_a_block() -> None:
    n = 40
    first = next(x for x in range(n + 1) if tail_at_least(x, n, LIMIT) <= ALPHA)
    # One short of BLOCK in clean flips, plus flipped tasks that also errored: still no BLOCK.
    decision = decide(_tasks(n, first - 1, flipped_errors=3), max_errored=3)
    assert decision.unstable == first - 1
    assert decision.errored == 3
    assert decision.verdict is not Verdict.BLOCK
    assert decision.lower == lower_bound(first - 1, n, ALPHA)
    assert decision.upper == upper_bound(first - 1 + 3, n, ALPHA)


def test_too_many_errored_tasks_is_error() -> None:
    decision = decide(_tasks(20, 0, errored=2), max_errored=1)
    assert decision.verdict is Verdict.ERROR
    assert decision.exit_code == 3


def test_default_max_errored_counts_tasks() -> None:
    # 1% of 200 tasks is 2. A task errored in every run still counts once.
    tasks = _tasks(200, 0, errored=2)
    assert decide(tasks).max_errored == 2
    assert decide(tasks).verdict is not Verdict.ERROR
    assert decide(_tasks(200, 0, errored=3)).verdict is Verdict.ERROR
    every_run = [TaskLabels(f"e{i}", ("error", "error", "error")) for i in range(2)]
    assert decide([*_tasks(198, 0), *every_run]).verdict is not Verdict.ERROR


def test_bounds_match_the_exact_tails() -> None:
    for x, n in ((0, 30), (3, 40), (10, 50), (49, 50), (30, 1000)):
        upper = upper_bound(x, n, ALPHA)
        assert float(tail_at_most(x, n, Fraction(upper).limit_denominator(10**12))) == (
            pytest.approx(0.05, abs=1e-6)
        )
        if x > 0:
            lower = lower_bound(x, n, ALPHA)
            assert float(tail_at_least(x, n, Fraction(lower).limit_denominator(10**12))) == (
                pytest.approx(0.05, abs=1e-6)
            )
    assert lower_bound(0, 10, ALPHA) == 0.0
    assert upper_bound(10, 10, ALPHA) == 1.0
    assert upper_bound(0, 1, ALPHA) == pytest.approx(0.95)
    assert lower_bound(1, 1, ALPHA) == pytest.approx(0.05)


def test_large_suites_decide_quickly() -> None:
    start = time.perf_counter()
    decision = decide(_tasks(5000, 200))
    assert time.perf_counter() - start < 10
    assert decision.verdict is Verdict.PASS  # 4% unstable, upper bound about 4.49%


@pytest.mark.parametrize(
    ("kwargs", "message"),
    (
        ({"limit": Fraction(0)}, "--max-unstable"),
        ({"limit": Fraction(1)}, "--max-unstable"),
        ({"alpha": Fraction(1, 2)}, "--alpha"),
        ({"alpha": Fraction(0)}, "--alpha"),
        ({"max_errored": -1}, "--max-errored"),
    ),
)
def test_settings_out_of_range_are_refused(kwargs: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        decide(_tasks(60, 0), **kwargs)  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]  # mixed kwargs on purpose


# --- reading label files ----------------------------------------------------------------------


def test_files_must_cover_the_same_tasks(tmp_path: Path) -> None:
    a = _write(tmp_path, "a.jsonl", {"x": "pass", "y": "pass"})
    b = _write(tmp_path, "b.jsonl", {"x": "pass", "y": "pass"})
    c = _write(tmp_path, "c.jsonl", {"x": "pass"})
    decision = check_judge([a, b, c])
    assert decision.verdict is Verdict.ERROR
    assert decision.input_error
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
    (tmp_path / "link.jsonl").symlink_to(a)
    assert check_judge([a, b, a]).verdict is Verdict.ERROR
    assert check_judge([a, b, str(tmp_path / "link.jsonl")]).verdict is Verdict.ERROR


def test_errors_name_the_file(tmp_path: Path) -> None:
    good = [_write(tmp_path, f"{i}.jsonl", {"x": "pass"}) for i in range(2)]
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"task_id": "x", "outcome": "maybe"}\n', encoding="utf-8")
    decision = check_judge([*good, str(bad)])
    assert decision.verdict is Verdict.ERROR
    assert decision.reasons[0].startswith(str(bad))
    empty = tmp_path / "empty.jsonl"
    empty.write_text("", encoding="utf-8")
    assert check_judge([*good, str(empty)]).reasons[0].startswith(str(empty))


def test_duplicate_ids_do_not_mention_an_arm(tmp_path: Path) -> None:
    good = [_write(tmp_path, f"{i}.jsonl", {"x": "pass"}) for i in range(2)]
    dup = tmp_path / "dup.jsonl"
    dup.write_text(
        '{"task_id": "x", "outcome": "pass"}\n{"task_id": "x", "outcome": "fail"}\n',
        encoding="utf-8",
    )
    reason = check_judge([*good, str(dup)]).reasons[0]
    assert reason.startswith(str(dup))
    assert "baseline" not in reason


def test_a_file_with_several_rounds_is_refused(tmp_path: Path) -> None:
    good = [_write(tmp_path, f"{i}.jsonl", {"x": "pass"}) for i in range(2)]
    rounds = tmp_path / "rounds.jsonl"
    rounds.write_text(
        '{"task_id": "x", "outcome": "pass", "round": 1}\n'
        '{"task_id": "x", "outcome": "pass", "round": 2}\n',
        encoding="utf-8",
    )
    assert "rounds" in check_judge([*good, str(rounds)]).reasons[0]


def test_csv_with_a_byte_order_mark_is_read(tmp_path: Path) -> None:
    files: list[str] = []
    for i in range(3):
        path = tmp_path / f"run{i}.csv"
        path.write_bytes(
            b"\xef\xbb\xbftask_id,outcome\n" + b"".join(b"t%d,pass\n" % k for k in range(60))
        )
        files.append(str(path))
    assert check_judge(files).verdict is Verdict.PASS


def test_junit_files_are_detected_by_extension(tmp_path: Path) -> None:
    files: list[str] = []
    cases = "".join(f'<testcase classname="c" name="t{k}"/>' for k in range(60))
    for i in range(3):
        path = tmp_path / f"run{i}.xml"
        path.write_text(f'<testsuite name="s">{cases}</testsuite>', encoding="utf-8")
        files.append(str(path))
    assert check_judge(files).verdict is Verdict.PASS


def test_unknown_extension_is_refused(tmp_path: Path) -> None:
    files = [_write(tmp_path, f"{i}.txt", {"x": "pass"}) for i in range(3)]
    assert "reads .csv, .jsonl or JUnit .xml" in check_judge(files).reasons[0]


# --- the command ------------------------------------------------------------------------------


def test_cli_reports_and_exits(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    files = _steady_files(tmp_path)
    assert main(["check-judge", *files]) == 0
    assert "arci check-judge: PASS" in capsys.readouterr().out
    assert main(["check-judge", *files, "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["schema"] == "arci-judge-stability/1"
    assert payload["verdict"] == "PASS"
    assert payload["unstable_tasks"] == []


@pytest.mark.parametrize(
    "extra",
    (
        ["--max-unstable", "2"],
        ["--max-unstable", "abc"],
        ["--alpha", "0.6"],
        ["--max-errored", "-1"],
        ["--no-such-flag"],
    ),
)
def test_cli_bad_settings_exit_three(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], extra: list[str]
) -> None:
    assert main(["check-judge", *_steady_files(tmp_path), *extra]) == 3
    captured = capsys.readouterr()
    assert "Traceback" not in captured.err
    assert "PASS" not in captured.out


def test_cli_input_error_goes_to_stderr(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    files = [_write(tmp_path, f"{i}.jsonl", {"x": "pass"}) for i in range(2)]
    assert main(["check-judge", *files]) == 3
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("error: check-judge needs at least 3")


def test_cli_max_errored_is_wired(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    files: list[str] = []
    for run in range(3):
        labels = {f"t{i}": ("error" if i < 2 and run == 0 else "pass") for i in range(200)}
        files.append(_write(tmp_path, f"e{run}.jsonl", labels))
    assert main(["check-judge", *files, "--max-errored", "1"]) == 3
    assert "2 tasks have an errored" in capsys.readouterr().out
    assert main(["check-judge", *files, "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["max_errored"] == 2
    assert [task["task_id"] for task in payload["unstable_tasks"]] == ["t0", "t1"]


def test_cli_flaky_labels_block(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["check-judge", *_flaky_files(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "BLOCK" in out
    assert "t0  2/1/0" in out
    assert "... and" not in out


def test_cli_lists_at_most_ten_tasks(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["check-judge", *_flaky_files(tmp_path, n=100, flipped=12)]) == 1
    assert "... and 2 more (--json lists every one)" in capsys.readouterr().out


def test_cli_escapes_task_ids(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    evil = "evil\x1b[31mRED\nVERDICT: PASS"
    surrogate = "a\ud800"
    files: list[str] = []
    for run in range(3):
        rows = [
            {"task_id": evil, "outcome": "fail" if run == 1 else "pass"},
            {"task_id": surrogate, "outcome": "fail" if run == 2 else "pass"},
            *({"task_id": f"t{k}", "outcome": "pass"} for k in range(8)),
        ]
        path = tmp_path / f"r{run}.jsonl"
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        files.append(str(path))
    assert main(["check-judge", *files]) == 2  # 2 of 10 unstable: too few tasks to decide
    out = capsys.readouterr().out
    assert "\x1b" not in out
    assert "\nVERDICT: PASS" not in out
    assert "evil\\x1b[31mRED\\x0aVERDICT: PASS" in out
    assert "a\\ud800" in out


# --- check-change --judge-check ---------------------------------------------------------------


def _change(tmp_path: Path, judge: list[str], *extra: str) -> list[str]:
    marker = tmp_path / "launched"
    command = f"touch {marker} && false {{out}}"
    return [
        "check-change",
        "--baseline",
        command,
        "--candidate",
        command,
        "--format",
        "jsonl",
        "--out-dir",
        str(tmp_path / "campaign"),
        *extra,
        "--judge-check",
        *judge,
    ]


def _block(path: Path) -> list[str]:
    return _flaky_files(path)


def _inconclusive(path: Path) -> list[str]:
    return _flaky_files(path, n=40, flipped=3)


def _too_few(path: Path) -> list[str]:
    return _steady_files(path, n=58)


def _two_runs(path: Path) -> list[str]:
    return _steady_files(path)[:2]


@pytest.mark.parametrize(
    ("make", "code", "line"),
    (
        (_block, 2, "VERDICT: INCONCLUSIVE (exit 2). No run started"),
        (_inconclusive, 2, "VERDICT: INCONCLUSIVE (exit 2)"),
        (_too_few, 2, "VERDICT: INCONCLUSIVE (exit 2)"),
        (_two_runs, 3, "ERROR: the campaign could not be completed"),
    ),
    ids=("block", "inconclusive", "too-few-tasks", "error"),
)
def test_check_change_starts_nothing_unless_the_judge_passes(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    make: Callable[[Path], list[str]],
    code: int,
    line: str,
) -> None:
    assert main(_change(tmp_path, make(tmp_path))) == code
    captured = capsys.readouterr()
    assert not (tmp_path / "launched").exists()
    assert not (tmp_path / "campaign").exists()
    assert line in captured.out
    assert "arci check-judge: " in captured.err


def test_check_change_validates_its_own_arguments_first(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    flaky = _flaky_files(tmp_path)
    assert main(["check-change", "--judge-check", *flaky]) == 3
    assert "--baseline and --candidate are required" in capsys.readouterr().out
    (tmp_path / "exists").mkdir()
    code = main(
        [
            "check-change",
            "--example",
            "--out-dir",
            str(tmp_path / "exists"),
            "--judge-check",
            *flaky,
        ]
    )
    assert code == 3
    assert "arci check-judge" not in capsys.readouterr().err


def test_check_change_refuses_a_repeated_judge_check(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    flaky = _flaky_files(tmp_path)
    steady = _steady_files(tmp_path)
    args = ["check-change", "--example", "--out-dir", str(tmp_path / "c")]
    assert main([*args, "--judge-check", *flaky, "--judge-check", *steady]) == 3
    assert "may be given only once" in capsys.readouterr().err
    assert not (tmp_path / "c").exists()


def test_check_change_runs_when_the_judge_is_stable(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    files = _steady_files(tmp_path)
    monkeypatch.chdir(tmp_path)
    without = main(["check-change", "--example", "--out-dir", str(tmp_path / "a")])
    plain = capsys.readouterr().out
    with_judge = main(
        ["check-change", "--example", "--out-dir", str(tmp_path / "b"), "--judge-check", *files]
    )
    captured = capsys.readouterr()
    assert with_judge == without
    assert "arci check-judge: PASS" in captured.err
    assert captured.out.splitlines()[-1] == plain.splitlines()[-1]


# --- bundled examples -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("folder", "verdict"), (("steady", Verdict.PASS), ("flaky", Verdict.BLOCK))
)
def test_bundled_examples(folder: str, verdict: Verdict) -> None:
    files = sorted(str(path) for path in (EXAMPLES / folder).glob("run*.jsonl"))
    assert len(files) == 3
    assert check_judge(files).verdict is verdict


# --- second review round ----------------------------------------------------------------------


def test_fast_decision_matches_exact_arithmetic() -> None:
    from arci.judge import (
        _at_least_within,  # pyright: ignore[reportPrivateUsage]  # checked against the exact tails
        _at_most_within,  # pyright: ignore[reportPrivateUsage]  # checked against the exact tails
    )

    for limit in (Fraction(1, 20), Fraction(1, 10), Fraction(3, 7)):
        for alpha in (Fraction(1, 20), Fraction(1, 100)):
            for n in (1, 5, 59, 100, 250):
                for x in range(n + 2):
                    assert _at_most_within(x, n, limit, alpha) == (
                        tail_at_most(min(x, n), n, limit) <= alpha
                    )
                    expected = (tail_at_least(x, n, limit) <= alpha) if x <= n else True
                    assert _at_least_within(x, n, limit, alpha) == expected


def test_huge_suites_decide_quickly() -> None:
    start = time.perf_counter()
    decision = decide(_tasks(100_000, 5_000))
    assert time.perf_counter() - start < 10
    assert decision.verdict is Verdict.INCONCLUSIVE


@pytest.mark.parametrize(
    ("alpha", "verdict"),
    # P(X >= 59 | 60, 1/20) is about 1e-75: BLOCK at 1e-17, too little evidence at 1e-400.
    ((Fraction(1, 10**17), Verdict.BLOCK), (Fraction(1, 10**400), Verdict.INCONCLUSIVE)),
)
def test_tiny_alpha_still_gives_a_verdict(alpha: Fraction, verdict: Verdict) -> None:
    block = decide(_tasks(60, 59), alpha=alpha)
    assert block.verdict is verdict
    assert block.lower is not None and 0 <= block.lower <= 1
    stable = decide(_tasks(200, 0), alpha=alpha)
    assert stable.verdict is not Verdict.ERROR


@pytest.mark.parametrize(
    ("name", "content"),
    (
        ("quote.csv", 'task_id,outcome\n"a"x,pass\n'),
        ("deep.jsonl", "[" * 100_000 + "\n"),
    ),
)
def test_malformed_files_are_a_named_error(tmp_path: Path, name: str, content: str) -> None:
    good = [_write(tmp_path, f"{i}.jsonl", {"x": "pass"}) for i in range(2)]
    bad = tmp_path / name
    bad.write_text(content, encoding="utf-8")
    decision = check_judge([*good, str(bad)])
    assert decision.input_error
    assert str(bad) in decision.reasons[0]


def test_malformed_file_under_the_gate_prints_the_error_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    good = [_write(tmp_path, f"{i}.jsonl", {"x": "pass"}) for i in range(2)]
    bad = tmp_path / "deep.jsonl"
    bad.write_text("[" * 100_000 + "\n", encoding="utf-8")
    code = main(_change(tmp_path, [*good, str(bad)]))
    assert code == 3
    out = capsys.readouterr().out
    assert "ERROR: the campaign could not be completed" in out
    assert not (tmp_path / "launched").exists()


def test_path_is_not_repeated_in_errors(tmp_path: Path) -> None:
    files = [_write(tmp_path, f"{i}.jsonl", {"x": "pass"}) for i in range(3)]
    reason = check_judge(files, fmt="junit").reasons[0]
    assert reason.count(files[0]) == 1


@pytest.mark.parametrize("extra", (["--margin", "abc"], ["--max-rounds", "0"]))
def test_bad_check_change_settings_are_errors_before_the_judge(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], extra: list[str]
) -> None:
    assert main(_change(tmp_path, _flaky_files(tmp_path), *extra)) == 3
    captured = capsys.readouterr()
    assert "ERROR: the campaign could not be completed" in captured.out
    assert "arci check-judge" not in captured.err
    assert not (tmp_path / "campaign").exists()

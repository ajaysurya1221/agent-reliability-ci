"""What one run of one task says, and the log of a campaign."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence

import pytest

from arci.case_log import CaseLog, Copies, Lost, OtherTasks, Repeated, Run, read_rows
from arci.change_random_cases import CaseCampaign, Drawn, build_rule
from arci.hashing import hash_bytes
from arci.suite_schedule import Arm


def rows(*outcomes: str, header: str = "task_id,outcome") -> bytes:
    return "\n".join([header, *outcomes, ""]).encode()


def junit(*cases: tuple[str, str], stamp: str = "2026-12-31T10:00:00.123456") -> bytes:
    body = "".join(
        f'<testcase classname="t" name="{name}">{inner}</testcase>' for name, inner in cases
    )
    return f'<testsuites><testsuite timestamp="{stamp}">{body}</testsuite></testsuites>'.encode()


FAIL, ERROR, SKIPPED = '<failure message="x"/>', '<error message="x"/>', "<skipped/>"


# --- one run


@pytest.mark.parametrize(
    ("run", "found"),
    [
        (Run(0, False, rows("a,pass")), (1, "")),
        (Run(1, False, rows("a,fail")), (0, "")),
        # The row counts, not the exit code: some commands end with 0 after a failed task.
        (Run(0, False, rows("a,fail")), (0, "")),
        (Run(1, False, rows("a,pass")), (1, "")),
        (Run(0, False, rows("a,error")), (None, "the row is an error")),
        (Run(0, True, rows("a,pass")), (None, "time limit")),
        (Run(-9, False, rows("a,pass")), (None, "ended by signal 9")),
        (Run(2, False, rows("a,pass")), (None, "exit 2")),
        (Run(127, False, None), (None, "exit 127")),
        (Run(0, False, None), (None, "no result file")),
        (Run(0, False, b""), (None, "unreadable result file")),
        (Run(0, False, b"\xff\xfe"), (None, "unreadable result file")),
        (Run(0, False, rows("a,maybe")), (None, "unreadable result file")),
        (Run(0, False, rows("a,pass", "a,pass")), (None, "unreadable result file")),
        (Run(0, False, rows('a,"pass')), (None, "unreadable result file")),
        (Run(0, False, rows(f"a,{'x' * 200_000}")), (None, "unreadable result file")),
        (Run(0, False, rows("b,error")), (None, "no row for the task")),
        (Run(0, False, rows("a,pass", "b,error")), (1, "")),
        (
            Run(0, False, rows("a,3,pass", header="task_id,round,outcome")),
            (None, "a row for another round"),
        ),
        (Run(0, False, rows("a,7,pass", header="task_id,round,outcome")), (1, "")),
    ],
)
def test_the_result_of_a_run(run: Run, found: tuple[int | None, str]) -> None:
    assert run.result("a", "csv", "candidate", 7) == found


@pytest.mark.parametrize(
    ("cases", "found"),
    [
        ([("a", "")], (1, "")),
        ([("a", FAIL)], (0, "")),
        ([("a", ERROR)], (None, "the row is an error")),
        ([("a", SKIPPED)], (None, "the row is an error")),
        # A test that fails and whose clean-up then fails as well did fail.
        ([("a", FAIL), ("a", ERROR)], (0, "")),
        ([("a", ""), ("a", ERROR)], (None, "the row is an error")),
        ([("a", ""), ("b", SKIPPED)], (1, "")),
        ([("b", SKIPPED)], (None, "no row for the task")),
    ],
)
def test_the_result_of_a_junit_file(
    cases: list[tuple[str, str]], found: tuple[int | None, str]
) -> None:
    assert Run(1, False, junit(*cases)).result("t::a", "junit", "baseline", 1) == found


@pytest.mark.parametrize("other", ["pass", "fail"])
def test_a_run_of_other_tasks_ends_the_campaign(other: str) -> None:
    """Otherwise every pair would cost a whole suite, and nobody would see it."""
    run = Run(0, False, rows("a,pass", f"c,{other}", f"b,{other}"))
    with pytest.raises(OtherTasks) as raised:
        run.result("a", "csv", "candidate", 1)
    assert raised.value.tasks == ["b", "c"]


@pytest.mark.parametrize(
    "line", ["[" * 200_000, '{"task_id": "a", "outcome": "pass", "score": 1e9999999999999999999}']
)
def test_a_broken_jsonl_file_is_no_crash(line: str) -> None:
    with pytest.raises(ValueError, match=r"."):
        read_rows(line.encode(), "jsonl", "baseline", 1)


# --- copies of an earlier file


def test_a_junit_file_that_comes_again_is_found() -> None:
    copies = Copies()
    copies.add(junit(("a", "")), "junit", "pairs/00001/baseline.xml")
    copies.add(junit(("a", "")), "junit", "pairs/00001/baseline.xml")  # the same launch
    copies.add(junit(("a", ""), stamp="2026-12-31T10:00:00.123457"), "junit", "x")
    with pytest.raises(Repeated, match=r"00002/baseline\.xml is the same file as .*00001/"):
        copies.add(junit(("a", "")), "junit", "pairs/00002/baseline.xml")


@pytest.mark.parametrize(
    "raw",
    [
        junit(("a", ""), stamp="2026-12-31T10:00:00"),
        junit(("a", ""), stamp="2026-12-31T10:00:00.000"),
        b"<testsuite></testsuite>",
        b"<?xml version='1.0' encoding='foo'?>" + junit(("a", "")),
        b"not xml",
    ],
)
def test_files_that_can_be_equal_by_chance_are_not_compared(raw: bytes) -> None:
    copies = Copies()
    copies.add(raw, "junit", "first")
    copies.add(raw, "junit", "second")
    copies.add(rows("a,pass"), "csv", "first")
    copies.add(rows("a,pass"), "csv", "second")


def test_an_old_file_of_another_task_is_called_a_copy() -> None:
    """Both are true, but the advice for a command that runs other tasks would not help."""
    rule = build_rule("s", {"t::a": (1, 1), "t::b": (1, 1)}, margin="1/4", draw_seed="3c" * 32)
    log = CaseLog(CaseCampaign(rule), "junit", Copies())
    log.read(Drawn(1, 0, True), "baseline", Run(0, False, junit(("a", ""))))
    with pytest.raises(Repeated):
        log.read(Drawn(2, 1, True), "baseline", Run(0, False, junit(("a", ""))))


# --- the log


def test_the_log_holds_every_launch_and_its_digest() -> None:
    rule = build_rule("s", {"a": (1, 1), "b": (1, 1)}, margin="1/4", draw_seed="3c" * 32)
    log = CaseLog(CaseCampaign(rule), "csv", Copies())
    data = b""
    for _ in range(4):
        group = log.campaign.draw()
        runs: Mapping[tuple[int, Arm], Run] = {
            (drawn.pair, arm): _run(drawn, arm, rule.tasks) for drawn in group for arm in _ARMS
        }
        data += log.settle(group, runs)
    lines = [json.loads(line) for line in data.decode().splitlines()]
    assert [(line["pair"], line["group"]) for line in lines] == [(1, 1), (2, 2), (3, 3), (4, 4)]
    second = lines[1]["task"]
    good = {"exit": 0, "timed_out": False, "sha256": hash_bytes(rows(f"{second},pass"))}
    assert lines[1]["baseline"] == good | {"result": "pass"}
    # The file of a stopped launch is no result, so its digest is not in the log.
    late = {"exit": -15, "timed_out": True, "sha256": None, "result": "time limit"}
    assert lines[1]["candidate"] == late
    assert log.lost == [Lost(2, "candidate", second, "time limit")]
    assert log.digest == hash_bytes(data)
    assert log.campaign.errored == 1
    assert log.campaign.pairs == 4
    assert not log.over


_ARMS: tuple[Arm, Arm] = ("baseline", "candidate")


def _run(drawn: Drawn, arm: Arm, tasks: Sequence[str]) -> Run:
    raw = rows(f"{tasks[drawn.case]},pass")
    return Run(-15, True, raw) if (drawn.pair, arm) == (2, "candidate") else Run(0, False, raw)

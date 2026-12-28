"""Record 0041: crashes that were counted as wrong answers, and what a verdict owes to them."""

from __future__ import annotations

import json
import os
import random
import subprocess
import sys
import textwrap
import time
import traceback
from collections.abc import Iterator, Sequence
from itertools import product
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

import pytest

from arci.change_interval import build_rule as interval_rule
from arci.change_rule import from_mapping as change_rule
from arci.cli import main
from arci.convert import neutral_jsonl
from arci.crashes import (
    ADVICE,
    CAVEAT,
    UNCHECKED,
    CrashWarning,
    Reader,
    Rule,
    below_verdict,
    verdict_of,
)
from arci.hashing import hash_bytes
from arci.importers import OutcomeValue, promptfoo
from arci.importers.pytest_failure import DEEPEVAL, crash_name
from arci.low_launches import UNCHECKED as LOW_UNCHECKED
from arci.outcome_schema import OutcomeInput
from arci.outcomes import (
    decide_change,
    decide_interval,
    decide_outcomes,
    outcome_rule_from_mapping,
)
from arci.schema import Verdict

Capture = pytest.CaptureFixture[str]
REAL = Path(__file__).resolve().parents[1] / "integrations/real"
Table = dict[int, dict[str, OutcomeValue | None]]


# --- what ended a failed pytest test --------------------------------------------------

SUITE = '''
import asyncio
import json
import multiprocessing
from concurrent.futures import ProcessPoolExecutor

import pytest


class JudgeDown(RuntimeError):
    pass


class InvalidAssertionError(RuntimeError):
    """A crash whose name only sounds like a failed check."""


def in_a_worker(work):
    """What a process pool raises: the error, caused by one that quotes its whole traceback."""
    with ProcessPoolExecutor(1, multiprocessing.get_context("spawn")) as pool:
        pool.submit(work).result()


def crash_after_a_check():
    try:
        assert 1 == 2
    finally:
        raise RuntimeError("clean-up failed")


def crash():
    raise RuntimeError("offline")


def test_none_plain():
    assert 1 == 2


def test_none_message():
    assert not "TimeoutError: the judge is down", "TimeoutError: said the message"


def test_none_text():
    assert "x" == "RuntimeError: judge down"


def test_none_raised():
    raise AssertionError("ValueError: a check that quotes an error")


def test_none_fail():
    pytest.fail("the answer is wrong")


def test_none_did_not_raise():
    with pytest.raises(ValueError):
        pass


def test_none_check_then_crash():
    try:
        assert 1 == 2
    finally:
        raise RuntimeError("clean-up failed after the check said no")


def test_none_group_with_a_check():
    raise ExceptionGroup("soft", [AssertionError("a"), AssertionError("b")])


def test_none_fail_then_crash():
    try:
        pytest.fail("the answer is wrong")
    finally:
        raise RuntimeError("clean-up failed")


def test_none_group_of_fails():
    raise BaseExceptionGroup("soft", [pytest.fail.Exception("a"), pytest.fail.Exception("b")])


def test_none_group_of_one_fail():
    raise BaseExceptionGroup("soft", [pytest.fail.Exception("score(0.2) is too low")])


def test_JudgeDown_quotes_code():
    raise JudgeDown("cannot grade:\\nassert add(1, 2) == 3\\nAssertionError: quoted")


def test_JudgeDown_quotes_code_in_a_chain():
    try:
        raise JudgeDown("cannot grade:\\nassert add(1, 2) == 3\\nAssertionError: quoted")
    except JudgeDown as error:
        raise JudgeDown("gave up") from error


def test_JudgeDown_twice_in_a_task_group():
    async def ask():
        raise JudgeDown("503")

    async def both():
        async with asyncio.TaskGroup() as group:
            first, second = group.create_task(ask()), group.create_task(ask())
        assert await first == await second

    asyncio.run(both())


def test_RuntimeError():
    raise RuntimeError("judge returned 503")


def test_RuntimeError_note():
    error = RuntimeError("judge down")
    error.add_note("AssertionError: only a note")
    raise error


def test_JudgeDown():
    raise JudgeDown


def test_InvalidAssertionError():
    raise InvalidAssertionError("token refused")


def test_JSONDecodeError():
    json.loads("I think the answer is 4")


def test_JudgeDown_chained():
    try:
        json.loads("<html>")
    except ValueError as error:
        raise JudgeDown("bad reply") from error


def test_TimeoutError_group():
    raise ExceptionGroup("tasks", [TimeoutError("judge")])


def test_TimeoutError_first_of_a_group():
    raise ExceptionGroup("tasks", [TimeoutError("judge"), OSError("judge")])


def test_SyntaxError():
    compile("x = = 1", "answer.py", "exec")


def test_IndentationError():
    compile("  x = 1", "answer.py", "exec")


def test_none_group_with_a_check_that_quotes_a_traceback():
    quoted = AssertionError("Traceback (most recent call last):")
    raise ExceptionGroup("g", [quoted, RuntimeError("offline")])


def test_none_check_then_a_group_of_one():
    try:
        assert 1 == 2
    finally:
        raise ExceptionGroup("g", [RuntimeError("offline")])


def test_none_check_then_crash_in_a_worker():
    in_a_worker(crash_after_a_check)


def test_RuntimeError_in_a_worker():
    in_a_worker(crash)


def test_none_group_with_a_check_in_a_worker():
    try:
        in_a_worker(crash_after_a_check)
    except RuntimeError as error:
        late = error
    raise ExceptionGroup("batch", [late, RuntimeError("offline")])


def test_JudgeDown_member_with_a_cause():
    try:
        raise JudgeDown("gave up") from KeyError("score")
    except JudgeDown as error:
        late = error
    raise ExceptionGroup("batch", [late, JudgeDown("offline")])


def test_JudgeDown_member_after_a_group():
    try:
        try:
            raise ExceptionGroup("inner", [TimeoutError("a"), OSError("b")])
        finally:
            raise JudgeDown("gave up")
    except JudgeDown as error:
        late = error
    raise ExceptionGroup("batch", [late, JudgeDown("offline")])


def test_none_group_that_hides_a_check():
    """Python prints 15 members and hides the rest."""
    raise ExceptionGroup("batch", [*(TimeoutError("judge") for _ in range(15)), AssertionError()])


def test_none_group_with_a_check_then_crash():
    try:
        raise ExceptionGroup("batch", [AssertionError("wrong"), OSError("offline")])
    finally:
        raise RuntimeError("clean-up failed")


def test_none_check_then_a_group():
    try:
        assert 1 == 2
    finally:
        raise ExceptionGroup("g", [RuntimeError("a"), RuntimeError("b")])


def test_none_crash_from_a_group_that_was_never_raised():
    raise RuntimeError("gave up") from ExceptionGroup("batch", [AssertionError("wrong")])


def test_RuntimeError_after_a_group():
    try:
        raise ExceptionGroup("batch", [TimeoutError("judge"), OSError("offline")])
    finally:
        raise RuntimeError("clean-up failed")


def test_TimeoutError_group_after_a_crash():
    try:
        raise OSError("offline")
    finally:
        raise ExceptionGroup("batch", [TimeoutError("a"), TimeoutError("b")])


async def test_async():
    pass
'''


@pytest.fixture(scope="module", params=["auto", "line", "native", "no"])
def real_cases(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
) -> dict[str, str | None]:
    """The names that ARCI reads from a file the installed pytest has just written."""
    folder = tmp_path_factory.mktemp("suite")
    (folder / "test_suite.py").write_text(SUITE, encoding="utf-8")
    # Options of the outer run, such as its --basetemp, must not reach this one.
    clean = {name: value for name, value in os.environ.items() if not name.startswith("PYTEST_")}
    done = subprocess.run(
        [
            *(sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-p", "no:asyncio"),
            *("--rootdir", str(folder), f"--tb={request.param}", "--junitxml=out.xml", "."),
            f"--basetemp={folder / 'tmp'}",
        ],
        cwd=folder,
        capture_output=True,
        env={**clean, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"},
        timeout=120,
    )
    assert done.returncode == 1, done.stdout + done.stderr
    root = ElementTree.parse(folder / "out.xml").getroot()
    names = {str(case.get("name")): crash_name(case) for case in root.iter("testcase")}
    assert len(names) == SUITE.count("def test_")
    return names


def test_real_pytest_failures(real_cases: dict[str, str | None]) -> None:
    for name, crash in real_cases.items():
        want = name.removeprefix("test_").split("_")[0]
        if want == "none":
            assert crash is None, name
        elif want == "async":
            assert crash == "async test did not run"
        else:
            assert crash is not None and crash.rsplit(".", 1)[-1] == want, name


@pytest.mark.parametrize(
    ("attributes", "body"),
    [
        ({"type": "RuntimeError", "message": "RuntimeError: x"}, "RuntimeError: x"),
        ({"type": "", "message": "Failed"}, "a_test.go:10: got 5, want 4"),
        ({"message": "expected 5 to be 4"}, "Error: expected 5 to be 4"),
        ({"message": "FAILURE: check 1 == 2"}, "FAILURE: check 1 == 2"),
        ({"message": "answer.txt: missing"}, "answer.txt: missing"),
        ({"message": "Timeout"}, "Timeout"),
        (
            {"message": "TimeoutError: waiting for a selector"},
            "TimeoutError: waiting for a selector",
        ),
        ({"message": "Refund.Total: expected 5, got 4"}, "Refund.Total: expected 5, got 4"),
        ({"message": ""}, ""),
        ({}, "TypeError: Cannot read properties of undefined"),
    ],
)
def test_other_writers_stay_silent(attributes: dict[str, str], body: str) -> None:
    case = ElementTree.Element("testcase")
    ElementTree.SubElement(case, "failure", attributes).text = body
    assert crash_name(case) is None


def test_the_module_path_of_a_test_folder_can_have_a_hyphen() -> None:
    """--import-mode=importlib names a class after its folder, such as agent-evals."""
    assert crash_name(failure("agent-evals.test_refund.JudgeDown: 503")) == (
        "agent-evals.test_refund.JudgeDown"
    )
    assert crash_name(failure("agent-evals: 3 of 4 passed")) is None


def test_a_cause_that_was_never_raised_can_be_the_failed_check() -> None:
    chained = (
        "AssertionError: the answer is wrong\n\n"
        "The above exception was the direct cause of the following exception:\n\n"
        "E   judge.CloseError: could not close"
    )
    case = ElementTree.Element("testcase")
    ElementTree.SubElement(
        case, "failure", {"message": "judge.CloseError: could not close"}
    ).text = chained
    assert crash_name(case) is None


def failure(*messages: str, body: str = "") -> ElementTree.Element:
    """One test case whose failures pytest printed with these messages."""
    case = ElementTree.Element("testcase")
    for message in messages:
        shown = "\n".join(f"E   {line}" for line in message.split("\n"))
        ElementTree.SubElement(case, "failure", {"message": message}).text = shown + body
    return case


def test_one_failed_check_settles_a_test_with_several_failures() -> None:
    crash = "judge.client.JudgeDown: 503"
    assert crash_name(failure(crash)) == "judge.client.JudgeDown"
    assert crash_name(failure("contains 1 failed subtest", crash)) == "judge.client.JudgeDown"
    assert crash_name(failure(crash, "assert 1 == 2")) is None
    assert crash_name(failure("Failed: Timeout (>5.0s) from pytest-timeout.")) == "pytest-timeout"
    assert crash_name(failure("Failed: Timeout (>5.0s) is what the agent said")) is None


def metric(score: str, error: str) -> str:
    return f"Exact (score: {score}, threshold: 0.5, strict: False, error: {error}, reason: None)"


def test_a_deepeval_metric_that_raised_under_ignore_errors() -> None:
    dead = metric("None", "RuntimeError: judge call failed: 503")
    quoted = metric("None", "'choices'")
    secret = metric("None", "ghp_notARealToken was refused")
    wrong = metric("0.0", "None")
    said = "AssertionError: Metrics: "
    for broken in (dead, quoted, secret):
        # A fixed label: the error text is the user's and may be private.
        assert crash_name(failure(f"{said}{broken} failed.")) == DEEPEVAL
        assert crash_name(failure(f"{said}{wrong}, {broken} failed.")) is None
        # pytest shortens the message but not the body.
        cut = f"{said}{broken}, ...\n[truncated; full report in element text]"
        assert crash_name(failure(cut, body=f"\nE   {wrong} failed.")) is None
    assert crash_name(failure(f"{said}{wrong} failed.")) is None


@pytest.mark.parametrize("tool", ["deepeval", "opik"])
def test_the_real_fixtures_hold_one_crash_each(tool: str) -> None:
    root = ElementTree.parse(REAL / tool / "shapes.xml").getroot()
    names = [crash_name(case) for case in root.iter("testcase")]
    assert [name for name in names if name] == ["RuntimeError"]
    for path in (REAL / tool).glob("e2e-*.xml"):
        cases = ElementTree.parse(path).getroot().iter("testcase")
        assert not any(map(crash_name, cases)), path


# --- promptfoo ------------------------------------------------------------------------


def check(kind: str, passed: bool, **more: Any) -> dict[str, Any]:
    return {"pass": passed, "score": int(passed), "assertion": {"type": kind}, **more}


DEAD = {"graderError": True}


def promptfoo_export(rows: Sequence[tuple[bool, Sequence[dict[str, Any] | None]]]) -> bytes:
    """The fields ARCI reads, shaped like a promptfoo 0.128.0 export with a model judge."""
    results = [
        {
            "promptIdx": 0,
            "provider": {"id": "agent"},
            "success": passed,
            "failureReason": 0 if passed else 1,
            "gradingResult": {"pass": passed, "componentResults": parts},
            "testCase": {"description": f"t{i:03d}", "vars": {}},
        }
        for i, (passed, parts) in enumerate(rows)
    ]
    good = sum(passed for passed, _ in rows)
    stats = {"successes": good, "failures": len(rows) - good, "errors": 0}
    return json.dumps(
        {
            "evalId": "e",
            "runtimeOptions": {"cache": False, "repeat": 1},
            "metadata": {"promptfooVersion": "0.128.0"},
            "results": {"version": 3, "stats": stats, "results": results},
        }
    ).encode()


def test_promptfoo_rows_without_an_answer_from_their_checks() -> None:
    dead = check("llm-rubric", False, metadata=DEAD, reason="API error: 401")
    threw = check("javascript", False, reason="Custom function threw error: x is undefined")
    wrong = check("equals", False, reason="Expected output to equal 4")
    nested = {"pass": False, "componentResults": [dead], "assertion": {"type": "assert-set"}}
    rows: list[tuple[bool, list[dict[str, Any] | None], str | None]] = [
        (False, [dead], "promptfoo judge error"),
        (False, [dead, check("equals", True)], "promptfoo judge error"),
        (False, [nested], "promptfoo judge error"),
        (False, [threw], "promptfoo assertion threw"),
        (False, [dead, wrong], None),  # one check did say no
        (False, [check("llm-rubric", False, reason="Not polite", metadata={})], None),
        (False, [check("equals", False, reason="Custom function threw error: quoted")], None),
        (True, [check("llm-rubric", True, metadata=DEAD)], None),  # a judge with weight 0
        (False, [], None),
        (False, [None, dead], "promptfoo judge error"),  # 3.11.0 accepts a null child
        (False, [None], None),
        (False, [dead, {"pass": True, "componentResults": [wrong]}], "promptfoo judge error"),
    ]
    source = promptfoo_export([(passed, parts) for passed, parts, _ in rows])
    result = promptfoo.read(source)
    assert [row.crash for row in result.rows] == [name for _, _, name in rows]
    assert [row.outcome for row in result.rows] == ["pass" if ok else "fail" for ok, _, _ in rows]
    assert promptfoo.crashes(result) == {
        row.task_id: name for row, (_, _, name) in zip(result.rows, rows, strict=True) if name
    }
    # Record 0020: the converted bytes are fixed for a given export, so no row says it.
    assert b"crash" not in neutral_jsonl(result, "0" * 64)


def test_a_row_with_two_faults_names_the_same_one_as_before() -> None:
    export = json.loads(promptfoo_export([(True, [])]))
    export["results"]["results"][0].update(testCase=None, success="yes")
    with pytest.raises(promptfoo.PromptfooError, match="testCase must be a JSON object"):
        promptfoo.read(json.dumps(export))


def test_convert_says_how_many_fails_are_crashes(tmp_path: Path, capsys: Capture) -> None:
    dead = check("llm-rubric", False, metadata=DEAD)
    source = tmp_path / "export.json"
    source.write_bytes(promptfoo_export([(False, [dead]), (False, [dead]), (True, [])]))
    out = tmp_path / "out.jsonl"
    assert main(["convert", "--from", "promptfoo", str(source), "--out", str(out)]) == 0
    said = capsys.readouterr().out
    assert "Notice: 2 fails have no answer from promptfoo's judge or assertion" in said
    assert b"crash" not in out.read_bytes()
    source.write_bytes(promptfoo_export([(False, [check("equals", False)]), (True, [])]))
    clean = tmp_path / "clean.jsonl"
    assert main(["convert", "--from", "promptfoo", str(source), "--out", str(clean)]) == 0
    assert "no answer from" not in capsys.readouterr().out


# --- the question put to the rule -------------------------------------------------------


def rules(tasks: Sequence[str], rounds: int) -> Iterator[Rule]:
    names = list(tasks)
    yield outcome_rule_from_mapping(
        dict(
            schema_version="arci-outcomes/1",
            suite_id="s",
            tasks=names,
            margin="1/2",
            alpha="1/20",
            max_rounds=rounds,
            max_errored_pairs=1,
            fixed_before_runs=True,
        )
    )
    for cluster, critical, floor in (("none", [], None), ("round", names[:1], "1/10")):
        yield change_rule(
            dict(
                schema_version="arci-change/2",
                suite_id="s",
                tasks=names,
                margin="1/2",
                alpha="1/20",
                fixed_before_runs=True,
                max_rounds=rounds,
                cluster=cluster,
                critical=critical,
                floor=floor,
                critical_margin="0",
            )
        )
    yield interval_rule("s", names, rounds, block_above="1/10", pass_below="1/2")


def files(folder: Path, side: str, table: Table) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for number, outcomes in table.items():
        path = folder / f"{side}-{number}.csv"
        rows = "".join(f"{task},{outcome}\n" for task, outcome in outcomes.items() if outcome)
        path.write_text("task_id,outcome\n" + rows)
        paths.append(path)
    return paths


def decided(rule: Rule, folder: Path, old: Table, new: Table) -> tuple[Verdict, int]:
    a, b = files(folder, "old", old), files(folder, "new", new)
    if rule.schema_version == "arci-change/3":
        decision = decide_interval(rule, a, b)  # pyright: ignore[reportArgumentType]
    elif rule.schema_version == "arci-change/2":
        decision = decide_change(rule, a, b)  # pyright: ignore[reportArgumentType]
    else:
        decision = decide_outcomes(folder, a, b, registered=rule)  # pyright: ignore[reportArgumentType]
    assert decision.history, decision.reasons
    return decision.verdict, decision.last_round_evaluated


def test_verdict_of_agrees_with_the_released_decisions(tmp_path: Path) -> None:
    rng = random.Random(41)
    tasks = [f"t{i}" for i in range(12)]
    seen: set[tuple[int, Verdict]] = set()
    for case in range(24):
        worse = rng.choice((0.0, 0.1, 0.9))
        broken = rng.choice((0.0, 0.0, 0.05))

        def draw(good: float, broken: float = broken) -> Table:
            return {
                number: {
                    task: rng.choice(("error", None))
                    if rng.random() < broken
                    else "pass"
                    if rng.random() < good
                    else "fail"
                    for task in tasks
                }
                for number in range(1, 17)
            }

        old, new = draw(0.97), draw(0.97 - worse)
        for index, rule in enumerate(rules(tasks, 40)):
            verdict, last = decided(rule, tmp_path / f"{case}-{index}", old, new)
            assert verdict_of(rule, old, new, last) is verdict
            assert last == 1 or verdict_of(rule, old, new, last - 1) is Verdict.INCONCLUSIVE
            seen.add((index, verdict))
    assert {(i, v) for i in range(4) for v in (Verdict.PASS, Verdict.BLOCK)} <= seen


@pytest.mark.parametrize("index", range(4))
def test_one_replay_is_the_least_favourable_reading(index: int) -> None:
    """PASS (BLOCK) survives the replay exactly when it survives every hidden result."""
    rng = random.Random(index)
    tasks = [f"t{i:02d}" for i in range(12)]
    rounds = 16
    rule = list(rules(tasks, 40))[index]
    answers: set[tuple[Verdict, bool]] = set()
    for _ in range(400):
        tables: list[Table] = [
            {
                number: {task: "pass" if rng.random() < good else "fail" for task in tasks}
                for number in range(1, rounds + 1)
            }
            for good in rng.choice(((0.8, 0.95), (1.0, 0.9), (0.95, 0.3), (0.5, 0.7)))
        ]
        if index == 2 and rng.random() < 0.5:  # the critical task is lost in every round
            for number in tables[0]:
                tables[0][number]["t00"], tables[1][number]["t00"] = "pass", "fail"
        verdict = verdict_of(rule, tables[0], tables[1], rounds)
        if verdict not in (Verdict.PASS, Verdict.BLOCK):
            continue
        last = next(
            n for n in range(1, rounds + 1) if verdict_of(rule, tables[0], tables[1], n) is verdict
        )
        fails = [
            (side, number, task)
            for side in (0, 1)
            for number in range(1, last + 1)
            for task in tasks
            if tables[side][number][task] == "fail"
        ]
        crashed = rng.sample(fails, min(len(fails), rng.randint(1, 5)))
        if not crashed:
            continue
        results = set[Verdict]()
        for hidden in product(("pass", "fail"), repeat=len(crashed)):
            copy: list[Table] = [{n: dict(row) for n, row in table.items()} for table in tables]
            for (side, number, task), value in zip(crashed, hidden, strict=True):
                copy[side][number][task] = value  # pyright: ignore[reportArgumentType]
            results.add(verdict_of(rule, copy[0], copy[1], last))
        matters = 0 if verdict is Verdict.PASS else 1
        copy = [{n: dict(row) for n, row in table.items()} for table in tables]
        for side, number, task in crashed:
            if side == matters:
                copy[side][number][task] = "pass"
        holds = verdict_of(rule, copy[0], copy[1], last) is verdict
        assert holds == (results == {verdict})
        answers.add((verdict, holds))
    assert {(Verdict.PASS, True), (Verdict.PASS, False)} <= answers
    assert {(Verdict.BLOCK, True), (Verdict.BLOCK, False)} <= answers


# --- arci verdict -----------------------------------------------------------------------


def junit(path: Path, passed: int, crashed: int, tasks: int = 100, name: str = "stub.Down") -> Path:
    """The last crashed tasks of a suite whose first passed tasks pass, as pytest writes them."""
    cases = ""
    for i in range(tasks):
        shown = "assert False" if i < tasks - crashed else f"{name}: 503"
        inner = "" if i < passed else f'<failure message="{shown}">E   {shown}</failure>'
        cases += f'<testcase classname="t" name="q{i:03d}">{inner}</testcase>'
    path.write_text(f'<testsuites name="pytest tests"><testsuite>{cases}</testsuite></testsuites>')
    return path


def verdict(folder: Path, old: Sequence[Path], new: Sequence[Path], *extra: str) -> int:
    rule = folder / "rule.yaml"
    if not rule.exists():
        assert main(["verdict-rule", "--tasks", str(old[0]), "--out", str(rule)]) == 0
    sides = ["--baseline", *map(str, old), "--candidate", *map(str, new)]
    return main(["verdict", str(rule), *sides, *extra])


def tail(text: str) -> list[str]:
    lines = text.splitlines()
    at = [i for i, line in enumerate(lines) if line.startswith("Warning: ")]
    return lines[at[0] :] if at else []


def test_a_judge_down_on_both_sides_is_reported_next_to_the_pass(
    tmp_path: Path, capsys: Capture
) -> None:
    # The recorded case: 85 right against 66 right, with the judge down on 31 tasks for both.
    old = junit(tmp_path / "old.xml", 54, 31)
    new = junit(tmp_path / "new.xml", 66, 31)
    seen = tmp_path / "seen.json"
    text = tmp_path / "seen.md"
    assert verdict(tmp_path, [old], [new], "--json", str(seen), "--markdown", str(text)) == 0
    out = capsys.readouterr().out
    assert "VERDICT: PASS (exit 0)" in out
    assert tail(out) == [
        "Warning: 62 failures in the rounds used ended in an exception, not in a failed check: "
        "31 in the baseline, 31 in the candidate.",
        "ARCI read each one as a wrong answer. If those in the baseline hid right answers and "
        "those in the candidate did not, this would not be a PASS at round 1.",
        "What broke: stub.Down (62).",
        ADVICE,
        CAVEAT,
    ]
    lines = text.read_text().splitlines()
    at = lines.index("VERDICT: PASS (exit 0)")
    assert lines[at + 2].startswith("**Warning.** 62 failures in the rounds used ended in")
    assert "stub" not in lines[at + 2] and lines[at + 1] == lines[at + 3] == ""
    # The sealed record is the one the same outcomes give without any crash in the file.
    sealed = json.loads(seen.read_text())
    assert "crash" not in seen.read_text()
    plain = tmp_path / "plain"
    plain.mkdir()
    junit(plain / "old.xml", 54, 0)
    junit(plain / "new.xml", 66, 0)
    again = plain / "seen.json"
    assert verdict(plain, [plain / "old.xml"], [plain / "new.xml"], "--json", str(again)) == 0
    assert tail(capsys.readouterr().out) == []
    other = json.loads(again.read_text())
    for key in ("verdict", "exit_code", "history", "tasks", "round_digests", "rule_sha256"):
        assert sealed[key] == other[key]


@pytest.mark.parametrize(
    ("old", "new", "code", "sentence"),
    [
        ((60, 2), (90, 2), 0, "The PASS stands even if each of the 2 in the baseline hid a right"),
        ((95, 0), (95, 2), 0, "The PASS stands whether those answers were right or wrong."),
        (
            (100, 0),
            (30, 60),
            1,
            "If those in the candidate hid right answers, this would not be a BLOCK",
        ),
        ((100, 0), (20, 1), 1, "The BLOCK stands even if the one in the candidate hid a right"),
        ((90, 4), (85, 4), 2, "ARCI read each one as a wrong answer."),
    ],
)
def test_the_warning_says_whether_the_verdict_hangs_on_the_crashes(
    tmp_path: Path,
    capsys: Capture,
    old: tuple[int, int],
    new: tuple[int, int],
    code: int,
    sentence: str,
) -> None:
    a, b = junit(tmp_path / "old.xml", *old), junit(tmp_path / "new.xml", *new)
    assert verdict(tmp_path, [a], [b]) == code
    lines = tail(capsys.readouterr().out)
    assert sentence in lines[1]
    assert (code != 2) == (lines[1] != "ARCI read each one as a wrong answer.")


def test_one_failure_reads_as_one(tmp_path: Path, capsys: Capture) -> None:
    old = junit(tmp_path / "old.xml", 99, 1)
    assert verdict(tmp_path, [old], [junit(tmp_path / "new.xml", 100, 0)]) == 0
    lines = tail(capsys.readouterr().out)
    assert lines[0].startswith("Warning: 1 failure in the rounds used ended in an exception")
    assert lines[1] == (
        "ARCI read it as a wrong answer. The PASS stands even if the one in the baseline hid a "
        "right answer."
    )


def test_only_the_rounds_the_verdict_used_count(tmp_path: Path, capsys: Capture) -> None:
    clean = [junit(tmp_path / f"{side}.xml", 100, 0) for side in ("old", "new")]
    late = junit(tmp_path / "late.xml", 60, 40)
    assert verdict(tmp_path, [clean[0], late], [clean[1], late]) == 0
    out = capsys.readouterr().out
    assert "1 rounds after the stopping round" in out and tail(out) == []


def test_later_rounds_do_not_make_the_sentence_false(tmp_path: Path, capsys: Capture) -> None:
    """The rule would not have passed at round 1. With round 2 it could still pass, later."""
    old = [junit(tmp_path / "a1.xml", 90, 5), junit(tmp_path / "a2.xml", 100, 0)]
    new = [junit(tmp_path / "b1.xml", 95, 0), junit(tmp_path / "b2.xml", 100, 0)]
    assert verdict(tmp_path, old, new) == 0
    lines = tail(capsys.readouterr().out)
    assert lines[1].endswith("hid right answers, this would not be a PASS at round 1.")


def rule_files(folder: Path) -> dict[str, tuple[Path, list[Path], list[Path]]]:
    """One rule file of each kind, with ten rounds in which the new version is better."""
    tasks = [f"t::q{i:03d}" for i in range(100)]
    old = [junit(folder / f"o{i}.xml", 54, 31) for i in range(1, 11)]
    new = [junit(folder / f"n{i}.xml", 66, 31) for i in range(1, 11)]
    made: dict[str, tuple[Path, list[Path], list[Path]]] = {}
    for rule in rules(tasks, 20):
        path = folder / f"rule-{len(made)}.yaml"
        fields = rule.model_dump(mode="json", exclude_none=True)
        if rule.schema_version == "arci-change/2":
            fields.setdefault("floor", None)  # this format spells out an absent floor
        path.write_text(json.dumps(fields))
        made[path.stem] = path, old, new
    return made


def test_every_kind_of_rule_prints_the_warning_as_its_own_paragraph(
    tmp_path: Path, capsys: Capture
) -> None:
    for name, (rule, old, new) in rule_files(tmp_path).items():
        out = tmp_path / f"{name}.md"
        sides = ["--baseline", *map(str, old), "--candidate", *map(str, new)]
        assert main(["verdict", str(rule), *sides, "--markdown", str(out)]) == 0, name
        assert len(tail(capsys.readouterr().out)) == 5
        lines = out.read_text().splitlines()
        (at,) = [i for i, line in enumerate(lines) if line.startswith("**Warning.** ")]
        assert lines[at - 1] == lines[at + 1] == ""
        above = [line for line in lines[:at] if line]
        assert above[-1].startswith(("VERDICT: ", "This covers the ")), name


@pytest.mark.parametrize(("new_right", "code"), [(66, 0), (0, 1), (50, 2)])
def test_a_name_the_terminal_cannot_print_leaves_the_exit_status(
    tmp_path: Path, new_right: int, code: int
) -> None:
    name = "client.\u5224\u5b9aError"
    old, new = tmp_path / "old.xml", tmp_path / "new.xml"
    for path, right in ((old, 54), (new, new_right)):
        text = junit(path, right, 31, name=name).read_text(encoding=None)
        path.write_text(text, encoding="utf-8")
    rule = tmp_path / "rule.yaml"
    assert main(["verdict-rule", "--tasks", str(old), "--out", str(rule)]) == 0
    done = subprocess.run(
        [
            *(sys.executable, "-m", "arci", "verdict", str(rule)),
            *("--baseline", str(old), "--candidate", str(new)),
        ],
        capture_output=True,
        env={**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"},
        timeout=60,
    )
    assert done.returncode == code, done.stderr
    assert b"What broke: client.\\u5224\\u5b9aError (" in done.stdout


def test_the_verdict_reads_every_path_itself(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Capture
) -> None:
    """One path can give other bytes on each read, such as a pipe that both sides name."""
    good, bad = junit(tmp_path / "good.xml", 100, 0), junit(tmp_path / "bad.xml", 5, 0)
    rule = tmp_path / "rule.yaml"
    assert main(["verdict-rule", "--tasks", str(good), "--out", str(rule)]) == 0
    pipe = tmp_path / "pipe.xml"
    pipe.touch()
    streams = [good.read_bytes(), bad.read_bytes()]
    plain = Path.read_bytes

    def read(path: Path) -> bytes:
        return streams.pop(0) if path == pipe else plain(path)

    monkeypatch.setattr(Path, "read_bytes", read)
    capsys.readouterr()
    code = main(["verdict", str(rule), "--baseline", str(pipe), "--candidate", str(pipe)])
    assert code == 1 and not streams
    assert "VERDICT: BLOCK (exit 1)" in capsys.readouterr().out


def test_the_report_and_the_warning_are_one_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A second write fails when grep -q has closed the pipe, and would change the status."""
    old, new = junit(tmp_path / "old.xml", 54, 31), junit(tmp_path / "new.xml", 66, 31)
    rule = tmp_path / "rule.yaml"
    assert main(["verdict-rule", "--tasks", str(old), "--out", str(rule)]) == 0
    writes: list[str] = []

    def write(text: str) -> int:
        writes.append(text)
        return len(text)

    monkeypatch.setattr(sys.stdout, "write", write)
    assert main(["verdict", str(rule), "--baseline", str(old), "--candidate", str(new)]) == 0
    (report,) = [text for text in writes if text]
    assert "VERDICT: PASS (exit 0)" in report and report.endswith(CAVEAT + "\n")


def test_a_fault_in_the_warning_never_changes_the_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Capture
) -> None:
    import arci.crashes

    def broken(*_: object, **__: object) -> None:
        raise KeyError(2)

    old, new = junit(tmp_path / "old.xml", 54, 31), junit(tmp_path / "new.xml", 66, 31)
    seen, text = tmp_path / "seen.json", tmp_path / "seen.md"
    # Finding the crashes, keeping a copy of the files, and writing the text can each fail.
    for owner, name in (
        (arci.crashes, "crash_warning"),
        (arci.crashes, "hash_bytes"),
        (CrashWarning, "headline"),
    ):
        with monkeypatch.context() as patch:
            patch.setattr(owner, name, broken)
            sides = ["--json", str(seen), "--markdown", str(text)]
            assert verdict(tmp_path, [old], [new], *sides) == 0, name
        out = capsys.readouterr().out
        # Without a copy of the files, ARCI cannot look for low launches either (record 0050).
        lines = [UNCHECKED, LOW_UNCHECKED] if name == "hash_bytes" else [UNCHECKED]
        assert out.endswith("\n" + "\n".join(lines) + "\n") and seen.exists(), name
        assert "VERDICT: PASS (exit 0)" in text.read_text() and "Warning" not in text.read_text()
        seen.unlink()
        text.unlink()


def test_a_report_without_a_verdict_line_keeps_the_warning_at_its_end() -> None:
    assert below_verdict("one\ntwo", ["W", ""]) == "one\ntwo\n\nW"
    assert below_verdict("VERDICT: PASS\ntwo", ["W", ""]) == "VERDICT: PASS\n\nW\n\ntwo"


def test_a_round_after_the_verdict_is_not_read_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Capture
) -> None:
    """A later round that cannot be read twice must not hide the warning."""
    old = [junit(tmp_path / "a1.xml", 54, 31), junit(tmp_path / "a2.xml", 100, 0)]
    new = [junit(tmp_path / "b1.xml", 66, 31), junit(tmp_path / "b2.xml", 90, 0)]
    again, seen = Reader.again, list[str]()

    def watched(self: Reader, item: OutcomeInput) -> bytes:
        seen.append(Path(item.path).name)
        return again(self, item)

    monkeypatch.setattr(Reader, "again", watched)
    assert verdict(tmp_path, old, new) == 0
    assert "62 failures in the rounds used" in capsys.readouterr().out
    assert set(seen) == {"a1.xml", "b1.xml"}


def test_a_large_failure_text_does_not_delay_the_verdict(tmp_path: Path) -> None:
    """One pass over each text: 1 MB of blank lines or brackets takes well under a second."""
    group = "  + Exception Group Traceback (most recent call last):\n" + "  | \n" * 200_000
    group += "  +-+---------------- 1 ----------------\n    | judge.Down: 503\n"
    case = ElementTree.Element("testcase")
    failed = ElementTree.SubElement(case, "failure", {"message": "ExceptionGroup: x (2 sub)"})
    failed.text = group
    start = time.perf_counter()
    assert crash_name(case) == "judge.Down"
    dead = "AssertionError: Metrics: " + "A (score: None, " * 60_000
    assert crash_name(failure(dead)) is None
    assert crash_name(failure("a" * 1_000_000 + ".B: x")) is not None
    assert time.perf_counter() - start < 3


def test_a_long_name_is_cut(tmp_path: Path, capsys: Capture) -> None:
    old = junit(tmp_path / "old.xml", 54, 31, name="judge." + "Down" * 5_000)
    assert verdict(tmp_path, [old], [junit(tmp_path / "new.xml", 66, 0)]) == 0
    assert len(tail(capsys.readouterr().out)[2]) < 110


# --- the review before 3.12.0 ------------------------------------------------------------


def printed(message: str, body: str) -> ElementTree.Element:
    """One test case with exactly this message and this traceback."""
    case = ElementTree.Element("testcase")
    ElementTree.SubElement(case, "failure", {"message": message}).text = body
    return case


def test_a_failed_check_before_a_timeout_is_still_a_failed_check() -> None:
    late = "Failed: Timeout (>1.0s) from pytest-timeout."
    chain = "\n\nDuring handling of the above exception, another exception occurred:\n\n"
    assert crash_name(printed(late, f"E   {late}")) == "pytest-timeout"
    assert crash_name(printed(late, f"E   KeyError: 1{chain}E   {late}")) == "pytest-timeout"
    body = f"E   AssertionError: wrong answer{chain}E   {late}"
    assert crash_name(printed(late, body)) is None


def test_a_failed_check_in_a_group_can_end_like_a_group() -> None:
    body = (
        "  + Exception Group Traceback (most recent call last):\n"
        "  | ExceptionGroup: g (2 sub-exceptions)\n"
        "  +-+---------------- 1 ----------------\n"
        "    | {}\n"
        "    +---------------- 2 ----------------\n"
        "    | RuntimeError: offline\n"
        "    +------------------------------------\n"
    )
    group = "ExceptionGroup: g (2 sub-exceptions)"
    said_no = body.format("AssertionError: wrong (2 sub-exceptions)")
    assert crash_name(printed(group, said_no)) is None
    inner = (
        "ExceptionGroup: inner (1 sub-exception)\n"
        "    +-+---------------- 1 ----------------\n"
        "      | KeyError: 1\n"
        "      +------------------------------------"
    )
    assert crash_name(printed(group, body.format(inner))) == "KeyError"


def test_text_that_only_looks_like_a_groups_member_is_not_printed() -> None:
    end = " [single exception in ExceptionGroup]"
    assert crash_name(failure("RuntimeError('offline')" + end)) == "RuntimeError"
    assert crash_name(failure("customer.secret_48291()" + end)) is None


def test_a_grading_model_can_have_brackets_in_its_name() -> None:
    text = (
        "AssertionError: Metrics: M (score: None, evaluation model: GPT (Azure), error: {}) failed."
    )
    assert crash_name(failure(text.format("timeout"))) == "DeepEval metric error"
    assert crash_name(failure(text.format("None"))) is None


def test_only_the_texts_that_pytest_timeout_prints_are_a_timeout() -> None:
    """Up to 2.3.1 it printed the first form and 2.4.0 prints the second."""
    for text in ("Timeout >5.0s", "Timeout (>5.0s) from pytest-timeout.", "Timeout >1s"):
        assert crash_name(failure(f"Failed: {text}")) == "pytest-timeout"
    for text in (
        "Timeout >...s",
        "Timeout (>5.0s",
        "Timeout >5.0s)",
        "Timeout (>5.0s)",
        "Timeout >5.0s\nthe answer took 6.1s",
    ):
        assert crash_name(failure(f"Failed: {text}")) is None


def test_a_failed_check_with_more_lines_is_found_before_a_crash() -> None:
    chain = "\n\nDuring handling of the above exception, another exception occurred:\n\n"
    for mark in ("E", " "):  # with --tb=line pytest marks only the first line
        slow = f"E   Failed: Timeout >5.0s\n{mark}   the answer took 6.1s{chain}E   KeyError: 1"
        assert crash_name(printed("KeyError: 1", slow)) is None
    head = "Traceback (most recent call last):\n"
    quoted = f"{head}AssertionError: wrong\nE   details{chain}{head}KeyError: 1"
    assert crash_name(printed("KeyError: 1", quoted)) is None


def test_a_traceback_quoted_in_a_group_does_not_name_the_crash() -> None:
    quote = "\n".join(
        (
            "Traceback (most recent call last):",
            '  File "judge.py", line 1, in ask',
            "KeyError: 1",
            "",
            "During handling of the above exception, another exception occurred:",
            "",
            "Traceback (most recent call last):",
            '  File "judge.py", line 2, in ask',
            "ValueError: 2",
        )
    )
    for members, name in (
        ([RuntimeError(quote), OSError("offline")], "OSError"),
        ([RuntimeError(quote)], None),
        ([RuntimeError(quote.replace("KeyError: 1", "AssertionError: 1")), OSError()], None),
    ):
        body = "".join(traceback.format_exception(ExceptionGroup("g", members)))
        assert crash_name(printed("ExceptionGroup: g", body)) == name


def test_a_check_in_a_cause_that_was_never_raised_can_have_more_lines() -> None:
    error = RuntimeError("wrapper")
    error.__cause__ = AssertionError("wrong\nE   details")
    body = "".join(traceback.format_exception(error))
    assert crash_name(printed("RuntimeError: wrapper", body)) is None


def test_a_syntax_error_is_named_only_if_the_file_names_it() -> None:
    place = 'File "answer.py", line 1'
    assert crash_name(printed(place, f"E     {place}\nE   IndentationError: unexpected")) is None
    full = f"{place}\n    x = 1\nIndentationError: unexpected indent"
    body = f"E     {place}\nE       x = 1\nE   IndentationError: unexpected indent"
    assert crash_name(printed(full, body)) == "IndentationError"
    assert crash_name(printed(full, f"E     {place}\nE   SyntaxError: other")) is None
    assert crash_name(printed(f"{place}\nKeyError: 1", f"E   {place}\nE   KeyError: 1")) is None


def test_a_failed_check_before_any_crash_is_still_a_failed_check() -> None:
    chain = "\n\nDuring handling of the above exception, another exception occurred:\n\n"
    dead = f"AssertionError: Metrics: {metric('None', 'offline')} failed."
    alone = "RuntimeError('offline') [single exception in ExceptionGroup]"
    for late, name in ((dead, DEEPEVAL), (alone, "RuntimeError")):
        assert crash_name(printed(late, f"E   KeyError: 1{chain}E   {late}")) == name
        assert crash_name(printed(late, f"E   AssertionError: wrong{chain}E   {late}")) is None


def test_an_error_quoted_in_a_reason_is_not_the_metrics_error() -> None:
    broken = metric("None", "None is not a valid answer of the judge")
    assert crash_name(failure(f"AssertionError: Metrics: {broken} failed.")) == DEEPEVAL
    text = "M (score: None, threshold: 0.5, strict: False, error: {}, reason: API error: offline)"
    said = "AssertionError: Metrics: "
    assert crash_name(failure(f"{said}{text.format('None')} failed.")) is None
    assert crash_name(failure(f"{said}{text.format('503')} failed.")) == DEEPEVAL
    both = f"{said}{text.format('None')}, {text.format('503')} failed."
    assert crash_name(failure(both)) == DEEPEVAL


def nested(error: Exception, depth: int) -> Exception:
    return ExceptionGroup("g", [nested(error, depth - 1)]) if depth else error


def test_a_group_nested_too_deep_to_print_settles_nothing() -> None:
    for depth, error, name in (
        (1, KeyError(1), "KeyError"),
        (3, KeyError(1), "KeyError"),
        (1, AssertionError("wrong"), None),
        (12, AssertionError("wrong"), None),
        (12, KeyError(1), None),
    ):
        # Without a traceback of its own, as for a cause that was never raised.
        body = "".join(traceback.format_exception(nested(error, depth)))
        assert crash_name(printed("ExceptionGroup: g (1 sub-exception)", body)) == name


def test_two_long_names_stay_two_kinds() -> None:
    start = "judge." + "a" * 80
    names = {crash_name(failure(f"{start}{end}: x")) for end in "XY"}
    assert names == {start + "X", start + "Y"}


def test_a_promptfoo_check_without_an_answer_settles_nothing() -> None:
    down = check("llm-rubric", False, metadata={"graderError": True})
    unclear = {"assertion": {"type": "equals"}, "reason": "expected A, received B"}
    result = promptfoo.read(promptfoo_export([(False, [down]), (False, [down, unclear])]))
    assert [row.crash is not None for row in result.rows] == [True, False]
    group = {"assertion": {"type": "assert-set"}, "componentResults": [down]}
    rows: list[tuple[bool, list[dict[str, Any] | None]]] = [
        (False, [group]),
        (False, [{**group, "pass": False}]),
    ]
    result = promptfoo.read(promptfoo_export(rows))
    assert [row.crash is not None for row in result.rows] == [False, True]
    # The row itself says that it failed. Its grade as a whole does not have to.
    export = json.loads(promptfoo_export([(False, [down])]))
    del export["results"]["results"][0]["gradingResult"]["pass"]
    assert promptfoo.crashes(promptfoo.read(json.dumps(export))) != {}


def test_a_fault_while_looking_for_a_crash_never_stops_promptfoo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Capture
) -> None:
    def broken(_: object) -> None:
        raise RecursionError

    source = promptfoo_export([(False, [check("llm-rubric", False, metadata=DEAD)]), (True, [])])
    before = promptfoo.read(source)
    monkeypatch.setattr(promptfoo, "_crash", broken)
    result = promptfoo.read(source)
    assert neutral_jsonl(result, "0" * 64) == neutral_jsonl(before, "0" * 64)
    with pytest.raises(ValueError, match="could not be checked"):
        promptfoo.crashes(result)
    export, rows = tmp_path / "export.json", tmp_path / "rows.jsonl"
    export.write_bytes(source)
    assert main(["convert", "--from", "promptfoo", str(export), "--out", str(rows)]) == 0
    said = capsys.readouterr().out
    assert "Notice: ARCI could not look for fails" in said and "which broke" not in said


def test_the_reader_keeps_a_bounded_copy(tmp_path: Path) -> None:
    """Large logs are read again, and a file that changed since the verdict is refused."""
    small, large = tmp_path / "small.xml", tmp_path / "large.xml"
    small.write_bytes(b"s" * 10)
    large.write_bytes(b"l" * 100)
    reader = Reader(room=50)
    items = {
        path: OutcomeInput(
            path=str(path),
            sha256=hash_bytes(reader.read(path)),
            arm="baseline",
            format="junit",
            rounds=(1,),
        )
        for path in (small, large)
    }
    small.unlink()  # a pipe can be read once
    assert reader.again(items[small]) == b"s" * 10
    assert reader.again(items[large]) == b"l" * 100
    large.write_bytes(b"l" * 100_000)  # it grew, and no more than the first length is read
    with pytest.raises(ValueError, match="changed"):
        reader.again(items[large])
    large.unlink()
    with pytest.raises(FileNotFoundError):
        reader.again(items[large])


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="needs named pipes")
def test_the_reader_never_reads_a_pipe_twice(tmp_path: Path) -> None:
    pipe = tmp_path / "pipe.xml"
    os.mkfifo(pipe)
    writer = subprocess.Popen(
        [sys.executable, "-c", f"open({str(pipe)!r}, 'wb').write(b'p' * 100)"]
    )
    reader = Reader(room=50)
    digest = hash_bytes(reader.read(pipe))
    assert writer.wait(timeout=30) == 0
    item = OutcomeInput(path=str(pipe), sha256=digest, arm="baseline", format="junit", rounds=(1,))
    with pytest.raises(ValueError, match="cannot be read again"):
        reader.again(item)


def test_a_fault_while_looking_for_crashes_never_reaches_check_judge(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Capture
) -> None:
    import arci.judge

    def broken(_: str) -> dict[str, str]:
        raise KeyError(2)

    real, calls = arci.judge.crash_names, list[str]()

    def second(text: str) -> dict[str, str]:
        calls.append(text)
        return broken(text) if len(calls) == 2 else real(text)

    runs = [str(junit(tmp_path / f"r{i}.xml", 69, 31)) for i in range(3)]
    # With one run unread, a count of the other two would be wrong.
    for fault in (broken, second):
        monkeypatch.setattr(arci.judge, "crash_names", fault)
        assert main(["check-judge", *runs]) == 0
        assert "Warning" not in capsys.readouterr().out
    monkeypatch.setattr(arci.judge, "crash_names", real)
    assert main(["check-judge", *runs]) == 0
    assert "Warning: 93 fail labels are exceptions" in capsys.readouterr().out


def test_a_users_own_crash_key_is_ignored_as_before(tmp_path: Path, capsys: Capture) -> None:
    path = tmp_path / "a.jsonl"
    row = {"outcome": "fail", "crash": "POST https://api.example.com/?token=secret"}
    rows = [{"task_id": f"q{i}", **row} for i in range(100)]
    rows[0]["outcome"] = "pass"  # record 0050 has a warning for a version that never passes
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    assert verdict(tmp_path, [path], [path]) == 0
    out = capsys.readouterr().out
    assert "secret" not in out and tail(out) == []


def test_a_csv_column_with_that_name_means_nothing(tmp_path: Path, capsys: Capture) -> None:
    path = tmp_path / "a.csv"
    fails = "".join(f"q{i},fail,no\n" for i in range(1, 100))
    path.write_text("task_id,outcome,crash\nq0,pass,no\n" + fails)
    assert verdict(tmp_path, [path], [path]) == 0
    assert tail(capsys.readouterr().out) == []


def test_the_kinds_line_lists_the_three_most_common() -> None:
    names = (("a.A", 9), ("b.B", 5), ("c.C", 2), ("d.D", 1), ("e.E", 1))
    warning = CrashWarning(Verdict.INCONCLUSIVE, 1, 9, 9, names, None)
    assert warning.kinds() == "What broke: a.A (9), b.B (5), c.C (2) and 2 more kinds."


def test_a_round_without_rows_is_no_fault(tmp_path: Path) -> None:
    """A round can be declared and hold no row. The decision and the warning both accept it."""
    tasks = [f"t::q{i:03d}" for i in range(100)]
    rule = next(rules(tasks, 20))
    old = {1: dict.fromkeys(tasks, "pass"), 2: dict[str, OutcomeValue | None]()}
    new = {1: dict.fromkeys(tasks, "pass"), 2: dict.fromkeys(tasks, "pass")}
    assert verdict_of(rule, old, new, 2) in Verdict  # pyright: ignore[reportArgumentType]


# --- check-judge ------------------------------------------------------------------------


def test_a_judge_that_is_down_every_time_is_not_called_stable_in_silence(
    tmp_path: Path, capsys: Capture
) -> None:
    down = [str(junit(tmp_path / f"r{i}.xml", 69, 31)) for i in range(3)]
    assert main(["check-judge", *down]) == 0
    out = capsys.readouterr().out
    assert textwrap.dedent(out[out.index("  Warning:") :]).splitlines()[:4] == [
        "Warning: 93 fail labels are exceptions, not the judge's answer, on 31 tasks.",
        "A judge that is down in every run looks stable, and one that is down in some can look "
        "unstable.",
        "If the judge broke, make the test skip when that happens and run the judge again.",
        CAVEAT,
    ]
    once = [*down[:1], *(str(junit(tmp_path / f"u{i}.xml", 100, 0)) for i in range(2))]
    assert main(["check-judge", *once]) == 1
    assert "one that is down in some can look unstable." in capsys.readouterr().out
    honest = [str(junit(tmp_path / f"h{i}.xml", 69, 0)) for i in range(3)]
    assert main(["check-judge", *honest]) == 0
    assert "Warning" not in capsys.readouterr().out

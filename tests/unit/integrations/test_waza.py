"""arci convert --from waza: one Waza result file to neutral JSONL rows."""

from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from arci.cli import main
from arci.importers import waza
from arci.importers.detect import detect

REAL = Path(__file__).with_name("real") / "waza"
SENTENCE = (
    "These are existing results: use arci verdict-rule and arci verdict for a descriptive verdict; "
    "the error bound needs fresh runs (arci check-change)."
)
VERSION_NOTICE = (
    "Notice: this reader was checked against waza 0.42.9, 0.43.0 and waza main at commit b0f05ae1. "
    "The file does not name the waza version that wrote it."
)
SELECTED = "selected {}model: mock-model-1, skill: shelf-helper, engine: mock, tasks: {}, "
Change = Callable[[dict[str, Any]], None]


def convert(source: Path, out: Path, *extra: str) -> int:
    return main(["convert", "--from", "waza", str(source), "--out", str(out), *extra])


def rows(out: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in out.read_bytes().splitlines()]


def outcomes(out: Path) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for position, row in enumerate(rows(out)):
        found.setdefault(row["task_id"], []).append(row["outcome"])
        assert row["round"] == position % 2 + 1
    return found


def check(passed: bool, kind: str = "text", **details: Any) -> dict[str, Any]:
    return {"identifier": "says", "type": kind, "passed": passed, "details": details}


def a_run(status: str = "passed", number: int = 1, **extra: Any) -> dict[str, Any]:
    checks = {} if status in ("error", "skipped") else {"says": check(status == "passed")}
    return {
        "run_number": number,
        "attempts": 1,
        "prompt": "Do it",
        "status": status,
        "validations": checks,
        **extra,
    }


def result(*runs: dict[str, Any], planned: Any = 1) -> dict[str, Any]:
    """A result file with one task, trimmed to what the reader uses."""
    return {
        "schemaVersion": "1.9",
        "eval_id": "run-1",
        "skill": "helper",
        "config": {"runs_per_test": planned, "model_id": "model", "engine_type": "mock"},
        "tasks": [{"test_id": "a", "status": "passed", "runs": list(runs)}],
    }


def read(document: object, arm: str | None = None) -> waza.WazaResult:
    return waza.read(json.dumps(document).encode(), arm=arm)


def cause(run: dict[str, Any]) -> tuple[str, str | None]:
    found = read(result(run))
    return found.rows[0].outcome, found.causes[0]


# --- real files


def test_a_real_file_gives_these_bytes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source, out = REAL / "version-b.json", tmp_path / "out.jsonl"
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    assert detect(source) == "waza"
    assert convert(source, out) == 0
    assert out.read_text(encoding="utf-8") == "".join(
        f'{{"outcome":"{outcome}","reader":"waza/1","round":{number},'
        f'"source_sha256":"{digest}","task_id":"{task}"}}\n'
        for task, outcome in (("bird-atlas", "pass"), ("late-fee", "fail"), ("river-maps", "fail"))
        for number in (1, 2)
    )
    assert capsys.readouterr().out.splitlines() == [
        "reader: waza/1",
        "tool version: unknown",
        f"source_sha256: {digest}",
        SELECTED.format("", 3) + "runs per task: 2",
        "rows: 6, rounds: 2",
        "pass: 2, fail: 4, error: 0",
        VERSION_NOTICE,
        SENTENCE,
    ]


def test_a_baseline_file_of_the_released_version_holds_two_arms(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = REAL / "baseline-0.42.9.json"
    assert detect(source) == "waza"
    assert convert(source, tmp_path / "out.jsonl") == 3
    assert capsys.readouterr().err == (
        "convert: select --arm with or without: the file holds runs with the skill and runs "
        "without it\n"
    )
    assert list(tmp_path.iterdir()) == []
    for arm, river in (("with", "pass"), ("without", "fail")):
        out = tmp_path / f"{arm}.jsonl"
        assert convert(source, out, "--arm", arm) == 0
        assert SELECTED.format(f"arm: {arm}, ", 3) in capsys.readouterr().out
        assert outcomes(out) == {
            "bird-atlas": ["pass"] * 2,
            "late-fee": ["fail"] * 2,
            "river-maps": [river] * 2,
        }


def test_a_run_without_a_grade_is_never_a_fail(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "out.jsonl"
    assert convert(REAL / "shapes.json", out) == 0
    assert outcomes(out) == {
        "1-passes": ["pass"] * 2,
        # The hook before the task failed, so waza wrote the task as failed and with no run.
        "2-hook-fails": ["error"] * 2,
        "3-second-try": ["pass"] * 2,
        "4-agent-error": ["error"] * 2,
        "5-check-error": ["error"] * 2,
        # Waza wrote failed for these three. The answer of 7 has no number of books, and the check
        # raised an error on that. The checks of 6 and 8 could not run, whatever the answer was.
        "6-check-too-slow": ["error"] * 2,
        "7-check-raises": ["fail"] * 2,
        "8-pattern-broken": ["error"] * 2,
    }
    assert capsys.readouterr().out.splitlines()[-6:-1] == [
        VERSION_NOTICE,
        "Notice: 8 runs had more than one try (max_attempts). Each earlier try failed, and the "
        "file does not show it.",
        "Notice: 2 runs failed only because a check raised an error. A wrong answer can cause "
        "that, and so can a mistake in the check.",
        "Notice: 6 runs without a grade, so counted as error: skipped checks, no checks, or a "
        "check that could not run.",
        "Notice: 2 planned runs not in the file, so counted as error.",
    ]
    assert list(waza.read((REAL / "shapes.json").read_bytes()).causes[::2]) == [
        None,
        "absent",
        None,
        "crashed",
        "no grade",
        "no grade",
        None,
        "no grade",
    ]


def test_a_stopped_file_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    for arm in ("with", "without"):
        assert convert(REAL / "stopped.json", tmp_path / "out.jsonl", "--arm", arm) == 3
        assert "marked as incomplete" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []
    held = waza.arms((REAL / "stopped.json").read_bytes())
    assert {name: (len(arm.tasks), arm.incomplete) for name, arm in held.items()} == {
        "without": (2, waza.STOPPED),
        "with": (3, waza.STOPPED),
    }


@pytest.mark.parametrize("again", [1, 3])
def test_a_baseline_file_that_was_graded_again_is_refused(
    again: int, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # waza grade renews the side with the skill alone, for one task or all, and drops skill_impact.
    document = json.loads((REAL / "baseline-0.42.9.json").read_bytes())
    for task in document["tasks"][:again]:
        del task["skill_impact"]
    source = tmp_path / "source.json"
    source.write_text(json.dumps(document), encoding="utf-8")
    for arm in ("with", "without"):
        assert convert(source, tmp_path / "out.jsonl", "--arm", arm) == 3
        assert "graded only the side with the skill again" in capsys.readouterr().err
    assert main(["compare", str(source)]) == 3
    assert "graded only the side with the skill again" in capsys.readouterr().err


def test_both_versions_of_a_task_have_the_same_check() -> None:
    first, second = (waza.read((REAL / f"version-{name}.json").read_bytes()) for name in "ab")
    released = waza.arms((REAL / "baseline-0.42.9.json").read_bytes())
    assert first.checks == second.checks == released["with"].checks == released["without"].checks
    assert len(set(first.checks)) == 3 and None not in first.checks


def test_a_behavior_rule_that_one_waza_version_ignored(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # The same tasks and answers in both files. Waza 0.43.0 also checks the token limit of
    # river-maps, and that fails because no usage was recorded.
    old, new = REAL / "baseline-0.42.9.json", REAL / "behavior-0.43.0.json"
    out = tmp_path / "out.jsonl"
    assert convert(new, out) == 0
    assert outcomes(out) == {
        "bird-atlas": ["pass"] * 2,
        "late-fee": ["fail"] * 2,
        "river-maps": ["fail"] * 2,
    }
    first, second = waza.arms(old.read_bytes())["with"], waza.read(new.read_bytes())
    assert first.checks[:4] == second.checks[:4]
    assert set(first.checks[4:]).isdisjoint(second.checks[4:])
    # river-maps passed in the old file. It is left out, so it does not count as a loss.
    capsys.readouterr()
    assert main(["compare", str(old), str(new), "--old", "with", "--json", "-"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["lines"][1]["label"] == "Same 2 tests, graded in both"
    assert data["moved"] == {"up": 0, "down": 0}
    assert data["missing"] == [
        {"test": "river-maps", "side": side, "why": "different check", "runs": 2}
        for side in ("old", "new")
    ]


def test_round_trip_to_a_verdict(tmp_path: Path) -> None:
    old, new = tmp_path / "old.jsonl", tmp_path / "new.jsonl"
    assert convert(REAL / "version-a.json", old) == 0
    assert convert(REAL / "version-b.json", new) == 0
    rule, decision = tmp_path / "rule.yaml", tmp_path / "decision.json"
    assert main(["verdict-rule", "--tasks", str(old), str(new), "--out", str(rule)]) == 0
    sides = ["--baseline", str(old), "--candidate", str(new), "--json", str(decision)]
    assert main(["verdict", str(rule), *sides]) == 2
    # river-maps passed twice with the old notes and never with the new ones.
    history = json.loads(decision.read_bytes())["history"]
    counts = [look["counts"] for look in history]
    assert counts[-1] == {"minus": 2, "zero": 4, "plus": 0, "errored": 0}


def test_no_file_of_another_tool_is_taken_for_waza() -> None:
    # A Harbor trial and a skill-creator benchmark have some of the same top-level names.
    found: set[str] = set()
    for source in sorted(Path(__file__).parents[2].rglob("*.json")):
        try:
            if detect(source) == "waza":
                found.add(source.parent.relative_to(REAL.parent).as_posix())
        except (OSError, ValueError):
            continue
    assert found == {"waza"}


# --- what a run becomes


@pytest.mark.parametrize(
    ("run", "expected"),
    [
        (a_run("passed"), ("pass", None)),
        (a_run("failed"), ("fail", None)),
        (a_run("error"), ("error", "crashed")),
        (a_run("error", error_msg="the agent stopped"), ("error", "crashed")),
        (a_run("error", error_msg="running graders: no such file"), ("error", "no grade")),
        (a_run("error", error_msg="agent died; running graders: x"), ("error", "crashed")),
        # From waza grade.
        (a_run("error", error_msg="failed to run grader judge: x"), ("error", "no grade")),
        (a_run("error", error_msg="failed to create grader judge: x"), ("error", "no grade")),
        # From waza results import harbor.
        (a_run("error", error_msg="grading failed: x"), ("error", "no grade")),
        (
            a_run("error", error_msg="unsupported graders for Harbor import: says (prompt): x"),
            ("error", "no grade"),
        ),
        (
            a_run("error", error_msg="no verifier rewards or gradable graders for this trial"),
            ("error", "no grade"),
        ),
        (
            a_run("error", error_msg="Harbor trial failed: AgentTimeoutError; grading failed: x"),
            ("error", "crashed"),
        ),
        (
            a_run("error", error_msg="checkpoint after_turn=1 grader error: x"),
            ("error", "no grade"),
        ),
        # Waza calls a run an error when a check between two turns says stop.
        (
            a_run("error", error_msg="checkpoint after_turn=1 failed (on_failure: stop): says"),
            ("error", "crashed"),
        ),
        (a_run("skipped"), ("error", "no grade")),
        (a_run("passed", validations={}), ("error", "no grade")),
        (a_run("passed", validations=None), ("error", "no grade")),
        (
            a_run("passed", validations={}, checkpoints=[{"validations": {"says": check(True)}}]),
            ("pass", None),
        ),
        # A failed run without a failed check: a hook or a turn failed. Waza's word counts.
        (a_run("failed", validations={}), ("fail", None)),
    ],
)
def test_the_status_of_waza_decides(run: dict[str, Any], expected: tuple[str, str | None]) -> None:
    assert cause(run) == expected


@pytest.mark.parametrize(
    ("checks", "graded"),
    [
        ([check(False, operational_error="timeout")], False),
        ([check(False, operational_error="")], True),
        # A pattern that is not valid.
        ([check(False, evaluation_errors=["x"], failures=["x"])], False),
        # The same, and a word that the answer really missed.
        ([check(False, evaluation_errors=["x"], failures=["x", "y"])], True),
        ([check(False, evaluation_errors=["x"])], True),
        ([check(False, evaluation_errors=[], failures=[])], True),
        ([check(True), check(False, operational_error="canceled")], False),
        # One real failure is enough for a fail, whatever happened to the other checks.
        ([check(False), check(False, operational_error="timeout")], True),
    ],
)
def test_a_check_that_could_not_run_is_no_fail(checks: list[dict[str, Any]], graded: bool) -> None:
    held = {str(index): entry for index, entry in enumerate(checks)}
    expected = ("fail", None) if graded else ("error", "no grade")
    assert cause(a_run("failed", validations=held)) == expected
    between = [{"after_turn": 1, "validations": held}]
    assert cause(a_run("failed", validations={}, checkpoints=between)) == expected


@pytest.mark.parametrize(
    ("checks", "raised"),
    [
        ([check(False, "code", evaluation_errors=["x"], failures=["x"])], 1),
        ([check(False, "code", evaluation_errors={"0": "x"}, failures=["x"])], 1),
        # A kind of check that this reader does not know.
        ([check(False, "new", evaluation_errors=["x"], failures=["x"])], 1),
        ([check(False, "code", evaluation_errors=["x"], failures=["x"]), check(True)], 1),
        # Another assertion or another check failed too, so the error decides nothing.
        ([check(False, "code", evaluation_errors=["x"], failures=["x", "y"])], 0),
        ([check(False, "code", evaluation_errors=["x"], failures=["x"]), check(False)], 0),
    ],
)
def test_an_assertion_that_raised_is_a_fail_with_a_notice(
    checks: list[dict[str, Any]], raised: int
) -> None:
    # A wrong answer can raise it: re.search(...).group(1) on an answer without the number.
    held = {str(index): entry for index, entry in enumerate(checks)}
    found = read(result(a_run("failed", validations=held)))
    assert (found.rows[0].outcome, found.causes[0], found.raised) == ("fail", None, raised)
    assert any("a check raised an error" in line for line in found.remarks) == bool(raised)


@pytest.mark.parametrize("signal", ["interrupt", "terminated"])
def test_a_check_that_died_with_a_stopped_waza_is_no_fail(signal: str) -> None:
    # Ctrl-C reached the check program first, so the file holds no operational_error.
    def died(kind: str = "program", reason: str = f"signal: {signal}") -> dict[str, Any]:
        document = result(
            a_run("failed", validations={"slow": check(False, kind, exit_error=reason)})
        )
        document["metadata"] = {"incomplete": True}
        return document

    def cause_of(document: dict[str, Any]) -> tuple[str, str | None]:
        found = waza.arms(json.dumps(document).encode())[""]
        return found.rows[0].outcome, found.causes[0]

    assert cause_of(died()) == ("error", "no grade")
    assert cause_of(died("text")) == cause_of(died(reason="exit status 1")) == ("fail", None)
    # In a complete file the program ended itself, and waza counts that as a fail.
    complete = died()
    del complete["metadata"]
    assert cause_of(complete) == ("fail", None)
    assert "A check that ran at that moment can have failed" in " ".join(
        waza.arms(json.dumps(died()).encode())[""].remarks
    )


def test_a_harbor_import_with_missing_trials_is_incomplete() -> None:
    # Waza writes the mark one level deeper, and runs_per_test is the largest number it found.
    document = result(a_run(), planned=1)
    document["config"]["engine_type"] = "harbor"
    document["metadata"] = {"harbor": {"expected_trials": 6, "incomplete": True}}
    with pytest.raises(waza.WazaError, match="the Harbor job does not hold its planned number"):
        read(document)
    found = waza.arms(json.dumps(document).encode())[""]
    assert found.remarks == (
        "the Harbor job does not hold its planned number of trials, so runs and whole tasks may "
        "be missing.",
    )
    document["metadata"] = {"harbor": {"grader_source": "verifier_only", "trials": []}}
    assert read(document).rows[0].outcome == "pass"


def test_missing_runs_and_missing_tasks_are_errors() -> None:
    document = result(a_run("passed", 3), planned=3)
    document["tasks"].append({"test_id": "b", "runs": None})
    document["tasks"].append({"test_id": "c"})
    found = read(document)
    assert [(row.task_id, row.round, row.outcome) for row in found.rows] == [
        ("a", 1, "error"),
        ("a", 2, "error"),
        ("a", 3, "pass"),
        *((name, number, "error") for name in "bc" for number in (1, 2, 3)),
    ]
    assert found.causes.count("absent") == 8


def test_one_run_per_task_has_no_round_and_other_schemas_are_read() -> None:
    for version in (None, "", "1.0", "1.4", "1.10"):
        document = result(a_run())
        document["schemaVersion"] = version
        assert [(row.round, row.outcome) for row in read(document).rows] == [(None, "pass")]
    document = result(a_run())
    del document["schemaVersion"]
    assert read(document).rows[0].outcome == "pass"


def test_the_check_digest_covers_the_prompt_and_the_checks() -> None:
    def digest(**extra: Any) -> str | None:
        return read(result(a_run(**extra))).checks[0]

    same = digest()
    assert same == digest(validations={"says": {**check(True), "score": 0.5, "weight": 9}})
    assert digest(prompt="Do more") != same
    assert digest(validations={"writes": check(True)}) != same
    assert digest(validations={"says": check(True, "prompt")}) != same
    # Waza 0.42.9 leaves out an empty prompt, and later versions write it.
    without = a_run()
    del without["prompt"]
    assert read(result(without)).checks[0] == digest(prompt="")
    assert read(result(a_run("error"))).checks == (None,)


def test_cached_tasks_are_named() -> None:
    document = result(a_run())
    document["tasks"][0]["cached"] = True
    assert "Notice: the runs of 1 task come from waza's cache, so from an earlier command." in (
        read(document).notices
    )


# --- refusals


def _task(**extra: Any) -> Change:
    return lambda document: document["tasks"][0].update(extra)


def _run(**extra: Any) -> Change:
    return lambda document: document["tasks"][0]["runs"][0].update(extra)


def _top(**extra: Any) -> Change:
    return lambda document: document.update(extra)


def _again(document: dict[str, Any]) -> None:
    document["tasks"] *= 2


def _two_tasks_with_50_001_runs(document: dict[str, Any]) -> None:
    document["config"]["runs_per_test"] = 50_001
    document["tasks"].append({"test_id": "b"})


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (_top(schemaVersion="2.0"), "unsupported schemaVersion. This reader takes version 1.x"),
        (_top(schemaVersion=1), "unsupported schemaVersion"),
        (_top(schemaVersion="1.9\n1"), "unsupported schemaVersion"),
        (_top(config=None), "config must be an object"),
        (_top(config={}), "config.runs_per_test must be a whole number from 1"),
        (_top(config={"runs_per_test": 0}), "config.runs_per_test must be a whole number from 1"),
        (_top(config={"runs_per_test": True}), "config.runs_per_test must be a whole number"),
        (_top(config={"runs_per_test": 1.0}), "config.runs_per_test must be a whole number"),
        (_top(config={"runs_per_test": 100_001}), "the file plans more than 100,000 runs"),
        (_top(config={"runs_per_test": 10**30}), "the file plans more than 100,000 runs"),
        (_top(tasks=None), "tasks must be a list"),
        (_top(tasks=[]), "the file holds no task"),
        (_top(tasks=[1]), "a task must be an object"),
        (_top(metadata=[]), "metadata must be an object"),
        (_top(metadata={"incomplete": True}), "the file is marked as incomplete"),
        (_top(baseline_outcome=[]), "baseline_outcome must be an object"),
        (_top(baseline_outcome={}), "config must be an object"),
        (_top(is_baseline=True), "the file holds only runs without the skill"),
        (_again, 'task "a" is in the file twice, so its runs cannot be told apart'),
        (_task(test_id=" "), "every task needs a test_id that is not empty"),
        (_task(test_id=7), "every task needs a test_id that is not empty"),
        (_task(test_id="x" * 1_001), "a test_id is longer than 1,000 characters"),
        (_two_tasks_with_50_001_runs, "the file plans more than 100,000 runs"),
        (_task(runs={}), 'task "a": runs must be a list'),
        (_task(runs=[1]), 'task "a": a run must be an object'),
        (_task(runs=[a_run(), a_run()]), 'task "a": run 1 is in the file twice'),
        (_run(run_number=0), "run_number must be a whole number from 1 to"),
        (_run(run_number=2), "config.runs_per_test, which is 1"),
        (_run(run_number="1"), "run_number must be a whole number from 1 to"),
        (_run(run_number=True), "run_number must be a whole number from 1 to"),
        (_run(status="n/a"), 'task "a", run 1: status must be passed, failed, error or skipped'),
        (_run(status=None), "status must be passed, failed, error or skipped"),
        (_run(status=["passed"]), "status must be passed, failed, error or skipped"),
        (_run(prompt=1), "prompt must be a text"),
        (_run(validations=[]), "validations must be an object"),
        (_run(validations={"x": 1}), "a check must be an object"),
        (_run(validations={"x": {}}), "passed must be true or false in every check"),
        (_run(checkpoints={}), "checkpoints must be a list"),
        (_run(checkpoints=[1]), "a checkpoint must be an object"),
        # waza grade leaves this: it grades the last answer again, and no turn before it.
        (
            _run(checkpoints=[{"after_turn": 1, "validations": {"says": check(False)}}]),
            'task "a", run 1: the status is passed, but a check in it failed. waza grade does not',
        ),
        (_run(validations={"says": check(False)}), "the status is passed, but a check in it"),
    ],
)
def test_refusals_write_nothing(
    change: Change, reason: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    document = result(a_run())
    change(document)
    source, out = tmp_path / "source.json", tmp_path / "out.jsonl"
    source.write_text(json.dumps(document), encoding="utf-8")
    assert convert(source, out) == 3
    captured = capsys.readouterr()
    assert captured.err.startswith("convert: ") and captured.err.count("\n") == 1
    assert reason in captured.err
    assert not captured.out and not out.exists()


def test_the_other_arm_must_be_sound_too() -> None:
    document = result(a_run())
    document["is_baseline"] = True
    document["baseline_outcome"] = copy.deepcopy(document)
    document["tasks"][0]["skill_impact"] = {"delta": 0}
    assert read(document, "with").rows and read(document, "without").rows
    for arm in ("with", "without"):
        broken = copy.deepcopy(document)
        broken["baseline_outcome"]["tasks"] = []
        with pytest.raises(waza.WazaError, match="holds no task"):
            read(broken, arm)
    document["baseline_outcome"]["baseline_outcome"] = result(a_run())
    with pytest.raises(waza.WazaError, match="must not hold another"):
        read(document, "with")


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        (b"", "the file is not valid UTF-8 JSON"),
        (b"{", "the file is not valid UTF-8 JSON"),
        (b"\xff", "the file is not valid UTF-8 JSON"),
        (b'{"a": NaN}', "the file is not valid UTF-8 JSON"),
        (b'{"a": 1e99999999999999999999}', "the file is not valid UTF-8 JSON"),
        (b'{"a": 1, "a": 2}', "duplicate JSON key"),
        (b'{"a": "\\ud800"}', "lone surrogate in JSON string"),
        (b"[]", "the result file must be an object"),
        (b'{"a":' * 64 + b"1" + b"}" * 64, "config must be an object"),
        (b'{"a":' * 65 + b"1" + b"}" * 65, "JSON nesting is too deep"),
        (b"[" * 200_000, "JSON nesting is too deep|not valid UTF-8 JSON"),
    ],
)
def test_damaged_json_is_refused(raw: bytes, reason: str) -> None:
    with pytest.raises(waza.WazaError, match=f"^({reason})$"):
        waza.read(raw)


def test_a_huge_file_is_refused_before_it_is_parsed(monkeypatch: pytest.MonkeyPatch) -> None:
    raw = json.dumps(result(a_run())).encode()
    monkeypatch.setattr(waza, "MAX_BYTES", len(raw))
    assert waza.read(raw).rows
    with pytest.raises(waza.WazaError, match="larger than 64 MiB"):
        waza.read(raw + b" ")


@pytest.mark.parametrize(
    ("extra", "reason"),
    [
        (["--arm", "with"], "--arm is for a file from waza run --baseline"),
        (["--prompt", "0"], "--prompt and --provider are only available for promptfoo"),
        (["--provider", "p"], "--prompt and --provider are only available for promptfoo"),
        (["--score", "s"], "are only for inspect"),
    ],
)
def test_options_of_other_tools_are_refused(
    extra: list[str], reason: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert convert(REAL / "version-a.json", tmp_path / "out.jsonl", *extra) == 3
    assert reason in capsys.readouterr().err
    assert convert(tmp_path / "missing.json", tmp_path / "out.jsonl") == 3
    assert "convert: cannot read source file" in capsys.readouterr().err


def test_control_characters_never_reach_the_terminal(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = tmp_path / "source.json"
    document = result(a_run())
    document["skill"] = "\x1b[31mred"
    source.write_text(json.dumps(document), encoding="utf-8")
    assert convert(source, tmp_path / "out.jsonl") == 0
    document["tasks"][0]["test_id"] = "\x1b[31m" + "x" * 500
    document["tasks"] *= 2
    source.write_text(json.dumps(document), encoding="utf-8")
    assert convert(source, tmp_path / "other.jsonl") == 3
    captured = capsys.readouterr()
    assert "\x1b" not in captured.out + captured.err
    assert len(captured.err) < 250

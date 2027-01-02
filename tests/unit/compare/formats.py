"""The same marks written as each tool writes its files. See helpers for the marks."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

Marks = Mapping[str, str]


def dump(path: Path, document: object) -> Path:
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def skill_creator(
    sides: Mapping[str, Marks], checks: Mapping[str, list[str]] | None = None
) -> dict[str, Any]:
    """P is 4 of 4 checks, F none, H half. N and E leave no trace, as in the real script."""
    texts = checks or {}
    runs: list[dict[str, Any]] = []
    for configuration, tests in sides.items():
        for name, marks in tests.items():
            for number, mark in enumerate(marks, 1):
                if mark not in "PFH":
                    continue
                passed = {"P": 4, "F": 0, "H": 2}[mark]
                wanted = texts.get(f"{configuration}/{name}", [f"check {i}" for i in range(4)])
                runs.append(
                    {
                        "eval_id": name,
                        "configuration": configuration,
                        "run_number": number,
                        "result": {
                            "pass_rate": passed / 4,
                            "passed": passed,
                            "failed": 4 - passed,
                            "total": 4,
                            "errors": 0,
                        },
                        "expectations": [
                            {"text": text, "passed": index < passed, "evidence": "seen"}
                            for index, text in enumerate(wanted)
                        ],
                    }
                )
    return {"metadata": {"runs_per_configuration": 3}, "runs": runs, "run_summary": {}}


def skill_folder(path: Path, sides: Mapping[str, Marks]) -> Path:
    """An iteration folder. A run without a grade has its folder and no grading.json."""
    for configuration, tests in sides.items():
        for name, marks in tests.items():
            folder = path / f"eval-{name}"
            folder.mkdir(parents=True, exist_ok=True)
            dump(folder / "eval_metadata.json", {"eval_id": name})
            for number, mark in enumerate(marks, 1):
                run = folder / configuration / f"run-{number}"
                run.mkdir(parents=True)
                if mark in "PFH":
                    passed = {"P": 4, "F": 0, "H": 2}[mark]
                    dump(
                        run / "grading.json",
                        {
                            "expectations": [
                                {"text": f"check {i}", "passed": i < passed} for i in range(4)
                            ],
                            "summary": {
                                "passed": passed,
                                "failed": 4 - passed,
                                "total": 4,
                                "pass_rate": passed / 4,
                            },
                        },
                    )
                if mark == "E":
                    (run / "grading.json").write_text("{", encoding="utf-8")
    return path


def plugin_eval(
    arms: Mapping[str, Marks],
    *,
    prompt: str = "Do it",
    partial: bool = False,
    changed: frozenset[str] = frozenset(),
    beside: Mapping[str, Any] | None = None,
    left_out: bool = False,
) -> dict[str, Any]:
    """``beside`` is a second check, which always fails, and ``left_out`` says if it counts."""
    names = list(dict.fromkeys(name for tests in arms.values() for name in tests))
    clock = iter(range(100_000))

    def run(mark: str, arm: str) -> dict[str, Any]:
        second = next(clock)
        clock_time = f"{second // 3600:02d}:{second // 60 % 60:02d}:{second % 60:02d}"
        base = {
            "score": int(mark == "P"),
            "passed": mark == "P",
            "error": None,
            "skippedPaidGraders": False,
            "startedAt": f"2026-12-25T{clock_time}Z",
            "tracePath": f"trace://{second:016x}",
        }
        if mark == "E":
            return {**base, "error": "stopped", "tracePath": "", "graders": []}
        thrown = {"explanation": "grader threw: down"} if mark == "N" else {}
        grader = {"name": "says", "weight": 1, "passed": mark == "P", "scored": True, **thrown}
        if beside is None:
            return {**base, "graders": [grader]}
        second = {"name": "beside", "weight": 1, "passed": False, "scored": not left_out}
        results = [grader] if left_out and arm == "without" else [grader, second]
        return {**base, "passed": base["passed"] and left_out, "graders": results}

    cases = [
        {
            "name": name,
            "promptMarkdown": prompt,
            "timeoutSeconds": 60,
            "maxTurns": 5,
            "runsPerCase": 3,
            "graders": [
                {
                    "name": "says",
                    "type": "regex",
                    "weight": 1,
                    "config": {"pattern": "strict" if name in changed else "x"},
                },
                *([] if beside is None else [{"name": "beside", "weight": 1, **beside}]),
            ],
            "arms": {
                arm: [run(mark, arm) for mark in tests.get(name, "")] for arm, tests in arms.items()
            },
        }
        for name in names
    ]
    return {
        "schemaVersion": 1,
        "claudeVersion": "2.1.322",
        "startedAt": "2026-12-25T00:00:00Z",
        "partial": partial,
        "suite": {
            "ablation": "with-without" if "without" in arms else "none",
            "threshold": 0,
            "plugins": [{"name": "plugin", "version": "1"}],
        },
        "cases": cases,
        "aggregates": {"casesTotal": len(cases)},
    }


def swebench(tests: Marks, total: int | None = None) -> dict[str, Any]:
    """P resolved, F unresolved, E error, N submitted and nowhere else, a dot not submitted."""
    lists: dict[str, list[str]] = {
        "resolved": [name for name, mark in tests.items() if mark == "P"],
        "unresolved": [name for name, mark in tests.items() if mark == "F"],
        "empty_patch": [name for name, mark in tests.items() if mark == "0"],
        "error": [name for name, mark in tests.items() if mark == "E"],
        "incomplete": [name for name, mark in tests.items() if mark == "."],
    }
    lists["completed"] = lists["resolved"] + lists["unresolved"]
    lists["submitted"] = [name for name, mark in tests.items() if mark != "."]
    report: dict[str, Any] = {"total_instances": len(tests) if total is None else total}
    for key, ids in lists.items():
        report[f"{key}_instances"] = len(ids)
        report[f"{key}_ids"] = ids
    return {**report, "schema_version": 2}


def promptfoo(
    cells: Mapping[tuple[int, str], Marks],
    *,
    expected: str = "yes",
    changed: frozenset[str] = frozenset(),
) -> dict[str, Any]:
    """N is a judge that gave no grade, which promptfoo writes as a failed assertion."""
    rows: list[dict[str, Any]] = []
    for (prompt, provider), tests in cells.items():
        for name, marks in tests.items():
            for index, mark in enumerate(marks):
                grade: dict[str, Any] = {
                    "pass": mark == "P",
                    "score": int(mark == "P"),
                    "reason": "",
                }
                if mark == "N":
                    judge = {"pass": False, "reason": "down", "metadata": {"graderError": True}}
                    grade["componentResults"] = [{**judge, "assertion": {"type": "llm-rubric"}}]
                rows.append(
                    {
                        "promptIdx": prompt,
                        "provider": {"id": provider},
                        "repeatIndex": index,
                        "success": mark == "P",
                        "failureReason": {"P": 0, "E": 2}.get(mark, 1),
                        "gradingResult": None if mark == "E" else grade,
                        "testCase": {
                            "description": name,
                            "vars": {},
                            "assert": [
                                {"type": "equals", "value": "no" if name in changed else expected}
                            ],
                        },
                    }
                )
    count = {mark: sum(row["failureReason"] == mark for row in rows) for mark in (0, 1, 2)}
    repeat = max(len(marks) for tests in cells.values() for marks in tests.values())
    return {
        "results": {
            "version": 3,
            "stats": {"successes": count[0], "failures": count[1], "errors": count[2]},
            "results": rows,
        },
        "runtimeOptions": {"repeat": repeat},
        "metadata": {"promptfooVersion": "0.126.0"},
    }


def inspect_log(tests: Marks, *, status: str = "success", scorer: str = "match") -> dict[str, Any]:
    epochs = max(map(len, tests.values()))
    samples: list[dict[str, Any]] = []
    for name, marks in tests.items():
        for epoch, mark in enumerate(marks, 1):
            if mark == ".":
                continue
            entry: dict[str, Any] = {"id": name, "epoch": epoch, "scores": {}}
            if mark == "E":
                entry["error"] = {"message": "stopped"}
            elif mark != "N":
                entry["scores"] = {scorer: {"value": "C" if mark == "P" else "I"}}
            samples.append(entry)
    return {
        "version": 2,
        "status": status,
        "eval": {
            "task": "task",
            "model": "model",
            "config": {"epochs": epochs},
            "dataset": {"sample_ids": list(tests)},
            "scorers": [{"name": scorer}],
            "packages": {"inspect_ai": "0.3.289"},
        },
        "samples": samples,
    }


def waza(
    tests: Marks, without: Marks | None = None, *, changed: frozenset[str] = frozenset()
) -> dict[str, Any]:
    """N is a check that could not start, which waza writes as an errored run."""

    def runs(name: str, marks: str) -> list[dict[str, Any]]:
        found: list[dict[str, Any]] = []
        for number, mark in enumerate(marks, 1):
            entry: dict[str, Any] = {"run_number": number, "attempts": 1, "prompt": "Do it"}
            if mark in "PF":
                kind = "file" if name in changed else "text"
                check = {"identifier": "says", "type": kind, "passed": mark == "P", "details": {}}
                entry["status"] = "passed" if mark == "P" else "failed"
                entry["validations"] = {"says": check}
            elif mark in "EN":
                message = "stopped" if mark == "E" else "running graders: no such file"
                entry.update(status="error", error_msg=message, validations=None)
            else:
                continue
            found.append(entry)
        return found

    document: dict[str, Any] = {
        "schemaVersion": "1.9",
        "eval_id": "run-1",
        "config": {"runs_per_test": max(map(len, tests.values())), "model_id": "model"},
        "tasks": [{"test_id": name, "runs": runs(name, marks)} for name, marks in tests.items()],
    }
    if without is not None:
        document["is_baseline"] = True
        document["baseline_outcome"] = waza(without)
        for task in document["tasks"]:
            task["skill_impact"] = {"delta": 0}
    return document


def harbor_job(
    path: Path, tests: Marks, *, attempts: int | None = None, checksum: str = "one"
) -> Path:
    """H is a reward of one half, U a trial folder that never got a result."""
    path.mkdir(parents=True)
    if attempts is not None:
        dump(path / "config.json", {"n_attempts": attempts})
    for name, marks in tests.items():
        for index, mark in enumerate(marks):
            trial = path / f"{name}__{index:03d}"
            trial.mkdir()
            config = {"task": {"path": f"tasks/{name}"}, "job_id": "job"}
            dump(trial / "config.json", config)
            if mark == "U":
                continue
            document: dict[str, Any] = {
                "id": f"{path.name}-{name}-{index}",
                "task_name": name,
                "trial_name": trial.name,
                "task_checksum": checksum,
                "config": config,
                "started_at": f"2026-12-25T00:00:{index:02d}Z",
            }
            if mark in "PFH":
                reward = {"P": 1, "F": 0, "H": 0.5}[mark]
                document["verifier_result"] = {"rewards": {"reward": reward}}
            else:
                kind = "ApiError" if mark == "E" else "VerifierTimeoutError"
                document["exception_info"] = {"exception_type": kind}
            dump(trial / "result.json", document)
    return path

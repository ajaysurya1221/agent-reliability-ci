"""Small sides and files for the comparison tests."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from fractions import Fraction
from pathlib import Path
from typing import Any

from arci.cli import main
from arci.compare.grades import Run, Side

Mark = str
"""P pass, F fail, E crashed, N no grade, a dot for a run that is absent."""


def side(tests: Mapping[str, str], checks: Mapping[str, str] | None = None, **changes: Any) -> Side:
    """{"a": "PF."}: the test a has a pass, a fail and no third run.

    A letter per run in ``checks`` says which check graded it.
    """
    graded_by = checks or {}
    runs: list[Run] = []
    for name, marks in tests.items():
        for number, mark in enumerate(marks, 1):
            if mark == ".":
                continue
            grade = {"P": Fraction(1), "F": Fraction(0)}.get(mark)
            why = {"E": "crashed", "N": "no grade"}.get(mark)
            letters = graded_by.get(name, "")
            check = letters[number - 1] if len(letters) >= number else None
            runs.append(Run(name, number, grade, why, check))  # type: ignore[arg-type]
    return Side("test", "", "pass", "pass or fail", tuple(runs), **changes)


def named(marks: str) -> dict[str, str]:
    return {f"t{index:03d}": mark for index, mark in enumerate(marks)}


def write(path: Path, rows: Sequence[Mapping[str, object]]) -> Path:
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return path


def jsonl(path: Path, tests: Mapping[str, str]) -> Path:
    """The same marks as a JSONL file; a round is written when a test has several runs."""
    outcomes = {"P": "pass", "F": "fail", "E": "error", "N": None}
    several = any(len(marks) > 1 for marks in tests.values())
    return write(
        path,
        [
            {"task_id": name, "outcome": outcomes[mark], **({"round": number} if several else {})}
            for name, marks in tests.items()
            for number, mark in enumerate(marks, 1)
            if mark != "."
        ],
    )


def compare(*arguments: object) -> int:
    return main(["compare", *map(str, arguments)])


def answer(capsys: Any, *arguments: object) -> dict[str, Any]:
    """The whole answer as data; the command must end with 0."""
    assert compare(*arguments, "--json", "-") == 0
    return json.loads(capsys.readouterr().out)

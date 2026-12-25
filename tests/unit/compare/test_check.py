"""A short slice of the registered test in research/compare-check, so nothing breaks it later."""

from __future__ import annotations

import importlib.util
import json
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

ROOT = Path(__file__).parents[3]
FOLDER = ROOT / "research/compare-check"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("compare_check", FOLDER / "run.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["compare_check"] = module
    spec.loader.exec_module(module)
    return module


check = _load()


@pytest.mark.parametrize("situation", list(check.FORMATS))
def test_every_situation_is_read_as_made_in_every_format(situation: str, tmp_path: Path) -> None:
    """Eight comparisons per change reach every format that can hold it, Harbor once."""
    size = 3 if situation == "three tests" else 60
    for change in check.CHANGES:
        for number in range(4, 12):
            folder = tmp_path / change
            folder.mkdir(exist_ok=True)
            main, _, _, _, reading = check.compare_once(situation, size, change, number, folder)
            assert reading == "read"
            if situation == "failures rerun, no --runs":
                assert main == "cannot tell"


def test_every_public_file_gives_the_counted_numbers() -> None:
    for case in check.public():
        assert case["found"] == case["expected"], case["name"]


def test_a_wrong_reading_is_noticed(tmp_path: Path) -> None:
    """The same totals with other names, or with the rerun in place of the first run."""

    def made(prefix: str, marks: str) -> Any:
        names = [f"{prefix}-{index:03d}" for index in range(60)]
        old, new = dict.fromkeys(names, "F"), dict.fromkeys(names, marks)
        return check.Made(old, new, options=["--runs", "1"], extra=60)

    truth = made("case", "FP")
    longer = made("case", "FP")
    for tests in (longer.old, longer.new):
        for name in list(tests):
            tests[f"{name} #wrong"] = tests.pop(name)
    for number, (other, wrong) in enumerate(
        ((truth, False), (made("other", "FP"), True), (made("case", "PF"), True), (longer, True))
    ):
        folder = tmp_path / str(number)
        folder.mkdir()
        data = check.ask(check.write(folder, "jsonl", other))
        assert check.misread("failures rerun", "jsonl", truth, data) is wrong


def test_no_right_answer_on_either_side_meets_a_ratio() -> None:
    def none(results: dict[str, Any]) -> None:
        for method in ("main", "plain"):
            _cell(results, "complete", 60, "better")[method] = {"cannot tell": 100}

    assert all(met for *_, met in check.judge(_results(none)))


def _results(change: Callable[[dict[str, Any]], None] | None = None) -> dict[str, Any]:
    """Results that meet every limit, or with one change that must break one."""
    cells: list[dict[str, Any]] = []
    for situation, tests, truth in check.cells():
        moved = truth in ("better", "worse")
        right = 100 if tests == 300 else 60
        cell: dict[str, Any] = {
            "situation": situation,
            "tests": tests,
            "change": truth,
            "comparisons": 100,
            "main": {truth: right} if moved else {"better": 1},
            "second": {truth: right} if moved else {"better": 1},
            "plain": {truth: 100} if moved else {"better": 40},
            "strict": {"refused": 100},
            "reading": {"read": 100},
        }
        if situation == "failures rerun, no --runs":
            cell["main"] = {"cannot tell": 100}
        cells.append(cell)
    results: dict[str, Any] = {
        "cells": cells,
        "public": [{"name": "one", "expected": {"a": 1}, "found": {"a": 1}}],
        "hidden": {"pairs": 55, "cut files": 330, "contained": 330},
    }
    if change is not None:
        change(results)
    return results


def _cell(results: dict[str, Any], situation: str, tests: int, truth: str) -> dict[str, Any]:
    return next(
        cell
        for cell in results["cells"]
        if (cell["situation"], cell["tests"], cell["change"]) == (situation, tests, truth)
    )


def _all(results: dict[str, Any], method: str, words: dict[str, int], truths: str) -> None:
    for cell in results["cells"]:
        if cell["change"] in truths.split() and cell["situation"] != "failures rerun, no --runs":
            cell[method] = dict(words)


BREAKS: dict[str, Callable[[dict[str, Any]], None]] = {
    "Reading": lambda r: _cell(r, "crash", 60, "none")["reading"].update(misread=1),
    "False winners in the main answer": lambda r: _cell(r, "judge down", 300, "mixed")[
        "main"
    ].update(worse=5),
    "Reruns without --runs": lambda r: _cell(r, "failures rerun, no --runs", 60, "better")[
        "main"
    ].update(better=1),
    "Against the plain script": lambda r: _all(r, "plain", {"better": 10}, "none mixed"),
    "Against the strict script": lambda r: _all(r, "strict", {"better": 95}, "better"),
    "Complete files": lambda r: _cell(r, "complete", 300, "worse").update(main={"worse": 94}),
    "The second answer, a true loss": lambda r: _cell(r, "gone from NEW", 300, "worse").update(
        second={"worse": 89}
    ),
    "The second answer, no change": lambda r: _cell(r, "crash", 60, "mixed").update(
        second={"better": 6}
    ),
    "Public files": lambda r: r["public"][0].update(found={"a": 2}),
    "Hidden grades": lambda r: r["hidden"].update(contained=329),
}


def test_the_limits_can_be_met() -> None:
    verdicts = check.judge(_results())
    assert [name for name, _, met in verdicts if not met] == []
    assert [name for name, *_ in verdicts] == list(BREAKS)


def test_only_the_whole_registered_run_can_say_go() -> None:
    def whole() -> dict[str, Any]:
        cells = [
            {
                "situation": situation,
                "tests": tests,
                "change": change,
                "comparisons": 1000,
                **{name: {"cannot tell": 1000} for name in check.COUNTED},
            }
            for situation, tests, change in check.cells()
        ]
        cases = json.loads((check.HERE / "public" / "expected.json").read_text("utf-8"))
        return {
            "version": "compare-check/1",
            "cells": cells,
            "public": cases,
            "hidden": {"cut files": 330},
        }

    assert check.unregistered(whole()) == []
    cells = whole()["cells"]
    for change, reason in (
        ({"version": "other"}, "other seeds"),
        ({"cells": cells[:-1]}, "other cells than registered"),
        ({"cells": [*cells, cells[0]]}, "other cells than registered"),
        (
            {"cells": [{**cells[0], "main": {"cannot tell": 999}}, *cells[1:]]},
            "a cell without 1,000 comparisons",
        ),
        ({"public": whole()["public"][1:]}, "other public files"),
        ({"hidden": {"cut files": 0}}, "other hidden grades"),
    ):
        assert check.unregistered({**whole(), **change}) == [reason]


@pytest.mark.parametrize("limit", list(BREAKS))
def test_each_limit_can_be_missed(limit: str) -> None:
    missed = [name for name, _, met in check.judge(_results(BREAKS[limit])) if not met]
    assert missed == [limit]

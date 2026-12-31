"""The picture on arcievals.com/research/random-case-draw/ shows what ARCI's own code says."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from statistics import fmean
from types import ModuleType
from typing import Any

import pytest

HERE = Path(__file__).parents[3] / "compare/public-site/case-draw"


@pytest.fixture(scope="module")
def draws() -> ModuleType:
    spec = importlib.util.spec_from_file_location("case_draw_draws", HERE / "draws.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def saved() -> dict[str, Any]:
    return json.loads((HERE / "draws.json").read_text("utf-8"))


def test_the_saved_draws_are_what_the_script_finds(
    draws: ModuleType, saved: dict[str, Any]
) -> None:
    found = draws.everything()
    assert found == saved
    assert (HERE / "draws.json").read_text("utf-8") == draws.text(found)


def test_the_page_can_say_what_it_says(saved: dict[str, Any]) -> None:
    tasks, played = saved["tasks"], saved["draws"]
    assert (tasks, len(played), saved["limit"]) == (106, 100, "1/10")
    # Both versions passed equally often, so PASS is right. All three rules say so every time.
    assert saved["passed_of_4240"] == [2653, 2654]
    rules = ("random_cases", "default_rule", "random_order")
    assert {draw[rule][0] for draw in played for rule in rules} == {"PASS"}
    # Each rule first runs the old version once with all tasks. All numbers include that.
    cases = [tasks + 2 * draw["random_cases"][1] for draw in played]
    plain, order = ([tasks * (1 + 2 * draw[rule][1]) for draw in played] for rule in rules[1:])
    assert [round(fmean(runs)) for runs in (cases, plain, order)] == [339, 483, 1548]
    assert sum(mine < other for mine, other in zip(cases, plain, strict=True)) == 75
    # The page opens with draw 9, in which each rule is close to its average.
    assert (cases[8], plain[8], order[8]) == (338, 530, 1590)


def test_the_picture_shows_every_pair_once(saved: dict[str, Any]) -> None:
    for draw in saved["draws"]:
        columns = [int(one, 36) for one in draw["drawn"]]
        assert len(columns) == saved["tasks"]
        assert sum(columns) == draw["random_cases"][1]

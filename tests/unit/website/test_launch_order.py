"""The picture on arcievals.com/research/random-launch-order/ shows what ARCI's own code says."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

HERE = Path(__file__).parents[3] / "compare/public-site/launch-order"


@pytest.fixture(scope="module")
def draws() -> ModuleType:
    spec = importlib.util.spec_from_file_location("launch_order_draws", HERE / "draws.py")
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
    first, second = saved["passed_in_first_launch"], saved["passed_in_second_launch"]
    assert (len(first), saved["tasks"], saved["limit"]) == (40, 15, "1/10")
    assert set(first) == {14}
    assert (min(second), max(second)) == (6, 10)
    assert saved["old_version_always_first"] == {"default_rule": ["BLOCK", 4]}
    assert saved["totals"] == {
        "random_order": {"PASS": 397, "INCONCLUSIVE": 3, "BLOCK": 0},
        "default_rule": {"PASS": 303, "INCONCLUSIVE": 62, "BLOCK": 35},
    }
    # In the other campaign, the default rule is right more often. The page says so.
    assert saved["other_campaign"] == {
        "name": "T02",
        "totals": {
            "random_order": {"PASS": 314, "INCONCLUSIVE": 86, "BLOCK": 0},
            "default_rule": {"PASS": 363, "INCONCLUSIVE": 28, "BLOCK": 9},
        },
    }
    # Every drawn order is there, and none is there twice.
    assert len({draw["first"] for draw in saved["draws"]}) == len(saved["draws"]) == 400


def test_the_picture_shows_one_of_the_two_campaigns_of_its_kind(draws: ModuleType) -> None:
    """The second launch of every round had the hard conditions, by the plan of the test."""
    plan = json.loads((draws.LAUNCHES.parent / "plan.json").read_text("utf-8"))["fixed"]
    names = {one["name"] for one in plan["tracks"] if one["kind"] == "second"}
    assert names == {draws.CAMPAIGN, draws.OTHER}
    assert plan["kinds"]["second"] == "the second launch of every round is the hard one"
    # The live test adds planted tasks that the new version always fails. The picture has none.
    assert draws.READING.planted == 0

"""The results page says what the registered run found, and nothing else."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

HERE = Path(__file__).parents[3] / "research/compare-check"


@pytest.fixture(scope="module")
def page() -> ModuleType:
    spec = importlib.util.spec_from_file_location("compare_check_page", HERE / "page.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _read(name: str) -> Any:
    return json.loads((HERE / name).read_text("utf-8"))


def test_the_page_is_made_from_the_whole_registered_run(page: ModuleType) -> None:
    results = _read("results.json")
    assert page.run.unregistered(results) == []
    assert [name for name, _, met in page.run.judge(results) if not met] == []
    made = page.render(results, _read("terminal-bench.json"))
    assert page.PAGE.read_text("utf-8") == made
    assert "**Yes, by the limits set before the run.**" in made


def test_the_saved_counts_of_the_public_pairs_are_what_the_script_counts(page: ModuleType) -> None:
    assert page.everything() == _read("terminal-bench.json")


@pytest.mark.parametrize(
    ("exception", "outcome", "mark"),
    [
        ("", "pass", "P"),
        ("", "fail", "F"),
        ("AgentTimeoutError", "pass", "P"),
        ("AgentTimeoutError", "error", "F"),
        ("VerifierTimeoutError", "error", "F"),
        ("RuntimeError", "error", "E"),
        ("InfraBootstrapFailure", "fail", "E"),
    ],
)
def test_the_rule_of_the_leaderboard(
    page: ModuleType, exception: str, outcome: str, mark: str
) -> None:
    assert page.as_the_website({"exception": exception, "outcome": outcome}) == mark


def test_a_score_has_no_standard_error_when_a_test_ran_once(page: ModuleType) -> None:
    score, error = page._score([[True, False], [True, True]])
    assert score == 0.75
    assert error == pytest.approx(0.25)
    assert page._score([[True, False], [True]]) == (0.75, None)


@pytest.mark.parametrize("order", ["ab", "ba"])
def test_a_reversed_winner_would_be_seen(page: ModuleType, order: str) -> None:
    names = [str(test) for test in range(89)]
    winner, loser = dict.fromkeys(names, "PEEEE"), dict.fromkeys(names, "FEEEE")
    counts = page.count({order[0]: winner, order[1]: loser})
    assert counts["ignored, settled, could be undone"] == counts["undone, other winner"] == 1
    assert counts["undone, other side could be ahead"] == 1


# The range of these 89 tests ends 0.0000000009 above zero. The command says that it reaches zero.
TOUCHING = [
    ("PFFFF", "PFFFE"),
    ("PFFEE", "PPFFF"),
    ("PFEEE", "PPPFF"),
    ("PFFFE", "PPPFF"),
    ("FFFFF", "PFEEE"),
    *[("PFFFE", "PPPPF")] * 4,
    *[("FFFFF", "PPFEE")] * 2,
    *[("FFFFF", "FFFFF")] * 78,
]


@pytest.mark.parametrize("order", ["ab", "ba"])
def test_a_range_that_touches_zero_names_no_winner(page: ModuleType, order: str) -> None:
    sides = [{str(i): five for i, five in enumerate(side)} for side in zip(*TOUCHING, strict=True)]
    counts = page.count(dict(zip(order, sides, strict=True)))
    assert counts["pairs"] == 1
    assert counts["ignored, settled"] == 0


def test_the_complete_public_pairs_are_counted_again(page: ModuleType) -> None:
    whole = {
        name: marks
        for name, marks in page.run.terminal_bench().items()
        if "E" not in "".join(marks.values())
    }
    counts, saved = page.count(whole), _read("terminal-bench.json")
    assert counts["pairs"] == saved["complete pairs"] == 55
    assert counts["counted both ways, settled"] == saved["complete pairs, settled"]
    assert counts["ignored, settled, could be undone"] == 0

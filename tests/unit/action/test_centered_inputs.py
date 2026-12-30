"""Research policies must fail validation before the install or campaign steps."""

from pathlib import Path

import pytest

from tests.unit.action.test_change_mode import ACTION, run_step
from tests.unit.action.test_interval_inputs import VALIDATE


@pytest.mark.parametrize("rule", ["tuned", "bellman", "sparse", "centered", "centered-v2"])
def test_unreleased_rules_do_not_reach_install(tmp_path: Path, rule: str) -> None:
    assert rule not in ACTION["inputs"]["rule"]["description"].lower()
    summary = tmp_path / "summary"
    env = dict(MODE="check-change", MANIFEST="", BASELINE="old", CANDIDATE="new", OUT_DIR="new")
    env |= dict(
        RULE=rule,
        MARGIN=".02",
        MAX_ROUNDS="20",
        ALLOW_INCONCLUSIVE="true",
        GITHUB_STEP_SUMMARY="summary",
    )
    assert run_step(VALIDATE, tmp_path, env) == 3
    assert "rule must be interval, case-history, random-order or unset" in summary.read_text()
    assert not (tmp_path / "new").exists()

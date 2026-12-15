"""Validation and argument forwarding for the opt-in Centered rule."""

from pathlib import Path

import pytest

from tests.unit.action.test_change_mode import ACTION, run_step
from tests.unit.action.test_interval_inputs import VALIDATE

OPTIONS = {"RULE": "centered", "MARGIN": ".02", "MAX_ROUNDS": "20"}


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({}, ""),
        ({"MARGIN": ""}, "margin is required"),
        ({"MAX_ROUNDS": ""}, "max-rounds is required"),
        ({"MAX_ROUNDS": "21"}, "max-rounds must be 20"),
    ],
)
def test_centered_registration(tmp_path: Path, overrides: dict[str, str], message: str) -> None:
    assert "centered" in ACTION["inputs"]["rule"]["description"].lower()
    summary = tmp_path / "summary"
    env = dict(MODE="check-change", MANIFEST="", BASELINE="old", CANDIDATE="new", OUT_DIR="new")
    env |= OPTIONS | overrides | {"GITHUB_STEP_SUMMARY": str(summary)}
    assert run_step(VALIDATE, tmp_path, env) == (3 if message else 0)
    if message:
        assert message in summary.read_text() and "centered" in summary.read_text()
    else:
        assert not summary.exists()


def test_centered_arguments_reach_the_campaign(tmp_path: Path) -> None:
    # Use a shell function so the same test works with Git Bash on Windows.
    (tmp_path / "stub.sh").write_text("""arci() { printf '%s\\n' "$@" > argv; }\n""", newline="\n")
    env = dict(
        BASH_ENV="./stub.sh",
        BASELINE="old {out}",
        CANDIDATE="new {out}",
        GITHUB_OUTPUT="outputs",
        RUNNER_TEMP=".",
        FORMAT="csv",
        OUT_DIR="campaign",
    )
    assert run_step("campaign", tmp_path, env | OPTIONS) == 0
    args = (tmp_path / "argv").read_text().splitlines()
    assert args[-6:] == ["--margin", ".02", "--max-rounds", "20", "--rule", "centered"]

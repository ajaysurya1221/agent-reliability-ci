"""The v8 Action passes the explicit policy choice through to ARCI's release gate."""

import shlex
import sys
from pathlib import Path

import pytest

from tests.unit.action.test_change_mode import ACTION, run_step
from tests.unit.action.test_interval_inputs import VALIDATE

OPTIONS = {"RULE": "centered-v2", "MARGIN": ".03", "MAX_ROUNDS": "20"}


@pytest.mark.parametrize(
    ("overrides", "reason"),
    [
        ({}, ""),
        ({"MARGIN": ""}, "margin is required"),
        ({"MAX_ROUNDS": ""}, "max-rounds is required"),
        ({"MAX_ROUNDS": "19"}, "max-rounds must be 20"),
    ],
)
def test_v8_registration(tmp_path: Path, overrides: dict[str, str], reason: str) -> None:
    description = ACTION["inputs"]["rule"]["description"].lower()
    assert "centered-v2" in description and "preview" in description
    summary = tmp_path / "summary"
    env = dict(MODE="check-change", MANIFEST="", BASELINE="old", CANDIDATE="new", OUT_DIR="new")
    env |= OPTIONS | overrides | {"GITHUB_STEP_SUMMARY": str(summary)}
    assert run_step(VALIDATE, tmp_path, env) == (3 if reason else 0)
    if reason:
        assert reason in summary.read_text() and "centered-v2" in summary.read_text()
    else:
        assert not summary.exists()


def test_v8_preserves_explicit_choice_and_refusal(tmp_path: Path) -> None:
    (tmp_path / "stub.sh").write_text(
        """arci() { printf '%s\\n' "$@" > argv; return 3; }\n""", newline="\n"
    )
    env = dict(
        BASH_ENV="./stub.sh",
        BASELINE="old {out}",
        CANDIDATE="new {out}",
        GITHUB_OUTPUT="outputs",
        RUNNER_TEMP=".",
        FORMAT="csv",
        OUT_DIR="campaign",
    )
    # The campaign step records the status for the final Action gate.
    assert run_step("campaign", tmp_path, env | OPTIONS) == 0
    args = (tmp_path / "argv").read_text().splitlines()
    assert args[-6:] == ["--margin", ".03", "--max-rounds", "20", "--rule", "centered-v2"]
    assert (tmp_path / "outputs").read_text().strip() == "code=3"


def test_disabled_preview_stays_red_when_inconclusive_is_allowed(tmp_path: Path) -> None:
    # Test the actual command-line refusal, report fallback and Action status.
    code = (
        f"import sys; sys.path.insert(0, {Path('src').resolve().as_posix()!r}); "
        "from arci import centered_v2; centered_v2.PREVIEW=False; "
        "from arci.cli import main; raise SystemExit(main())"
    )
    command = shlex.join([Path(sys.executable).as_posix(), "-B", "-c", code])
    (tmp_path / "env.sh").write_text(
        f'arci() {{ {command} "$@"; }}\n', encoding="utf-8", newline="\n"
    )
    env = (
        dict(
            BASH_ENV="./env.sh",
            BASELINE="old {out}",
            CANDIDATE="new {out}",
            GITHUB_OUTPUT="outputs",
            GITHUB_STEP_SUMMARY="summary",
            RUNNER_TEMP=".",
            FORMAT="csv",
            OUT_DIR="campaign",
            REDACT="false",
        )
        | OPTIONS
    )
    assert run_step("campaign", tmp_path, env) == 0
    assert (tmp_path / "outputs").read_text().strip() == "code=3"
    assert not (tmp_path / "campaign").exists()
    env["CAMPAIGN_CODE"] = "3"
    assert run_step("change_report", tmp_path, env) == 0
    assert "--rule centered-v2 is research only" in (tmp_path / "summary").read_text()
    env |= {"ALLOW_INCONCLUSIVE": "true", "REPORT": ""}
    assert run_step("change_gate", tmp_path, env) == 3
    assert (tmp_path / "outputs").read_text().splitlines()[-1] == "verdict=ERROR"

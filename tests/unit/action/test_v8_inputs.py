"""Even a bypassed input check cannot turn refusal green."""

import shlex
import sys
from pathlib import Path

from tests.unit.action.test_change_mode import run_step

OPTIONS = {"RULE": "centered-v2", "MARGIN": ".03", "MAX_ROUNDS": "20"}


def test_disabled_preview_stays_red_when_inconclusive_is_allowed(tmp_path: Path) -> None:
    # Test the actual command-line refusal, report fallback and Action status.
    code = (
        f"import sys; sys.path.insert(0, {Path('src').resolve().as_posix()!r}); "
        "from arci import centered_v2; centered_v2.PREVIEW=True; "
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
    assert "VERDICT: PASS" not in (tmp_path / "summary").read_text()
    env |= {"ALLOW_INCONCLUSIVE": "true", "REPORT": ""}
    assert run_step("change_gate", tmp_path, env) == 3
    assert (tmp_path / "outputs").read_text().splitlines()[-1] == "verdict=ERROR"

import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from arci.change_manifest import stage_evidence
from tests.unit.examples.test_pr_comment import POST, FakeAPI, environment

ACTION = yaml.safe_load(Path("action.yml").read_text())
STEPS = {step.get("id", step["name"]): step for step in ACTION["runs"]["steps"]}


def run_step(step: str, cwd: Path, env: dict[str, str]) -> int:
    script = STEPS[step]["run"]
    assert "${{" not in script
    return subprocess.run(
        ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", script],
        cwd=cwd,
        env=os.environ | env,
        check=False,
    ).returncode


def outputs(path: Path) -> dict[str, str]:
    return dict(line.split("=", 1) for line in path.read_text().splitlines())


def test_mode_and_required_inputs(tmp_path: Path) -> None:
    env = dict(MODE="run", MANIFEST="", BASELINE="", CANDIDATE="", OUT_DIR="new")
    step = "Validate mode and required inputs"
    assert run_step(step, tmp_path, env) == 3
    assert run_step(step, tmp_path, env | {"MANIFEST": "experiment.json"}) == 0
    assert run_step(step, tmp_path, env | {"MODE": "unknown"}) == 3
    env.update(MODE="check-change", BASELINE="old")
    assert run_step(step, tmp_path, env) == 3
    env.update(CANDIDATE="new")
    assert run_step(step, tmp_path, env) == 0
    (tmp_path / "new").mkdir()
    assert run_step(step, tmp_path, env) == 3
    assert ACTION["inputs"]["upload-evidence"]["default"] == "false"
    assert ACTION["inputs"]["include-launch-output"]["default"] == "false"


def test_command_arguments_remain_literal(tmp_path: Path) -> None:
    stub = tmp_path / "arci"
    stub.write_text(
        f"#!{sys.executable}\nimport sys,json\n"
        "open('argv','w').write(json.dumps(sys.argv[1:]))\nsys.exit(1)\n"
    )
    stub.chmod(0o755)
    value = "s p a c e $x $(touch sentinel) `touch sentinel`; & | * ? ' \""
    env = {k: value for k in STEPS["campaign"]["env"]}
    env.update(
        CRITICAL=value + "\nsecond",
        PATH=str(tmp_path) + ":" + os.environ["PATH"],
        GITHUB_OUTPUT=str(tmp_path / "out"),
    )
    assert run_step("campaign", tmp_path, env) == 0
    assert outputs(tmp_path / "out") == {"code": "1"}
    argv = json.loads((tmp_path / "argv").read_text())
    assert argv[:2] == ["check-change", "--provenance"]
    opts = list(zip(argv[2::2], argv[3::2], strict=True))
    assert opts[-2:] == [("--critical", value), ("--critical", "second")]
    assert set(opts[:-2]) == {
        ("--" + k.lower().replace("_", "-"), value)
        for k in STEPS["campaign"]["env"]
        if k != "CRITICAL"
    }
    assert not (tmp_path / "sentinel").exists()


@pytest.mark.parametrize(
    ("candidate", "code", "verdict"), [("old", 0, "PASS"), ("new", 1, "BLOCK")]
)
def test_real_campaign_report_summary_and_exit(
    tmp_path: Path, candidate: str, code: int, verdict: str
) -> None:
    binary = Path(sys.executable)
    cmd = shlex.join([str(binary), "-m", "arci.examples.change_fixture"])
    env = dict(
        PATH=str(binary.parent) + ":" + os.environ["PATH"],
        BASELINE=cmd + " old {out}",
        CANDIDATE=cmd + " " + candidate + " {out}",
        OUT_DIR="spaced campaign",
        FORMAT="jsonl",
        GITHUB_OUTPUT=str(tmp_path / "outputs"),
        GITHUB_STEP_SUMMARY=str(tmp_path / "summary"),
        RUNNER_TEMP=str(tmp_path),
    )
    assert run_step("campaign", tmp_path, env) == 0
    assert outputs(tmp_path / "outputs") == {"code": str(code)}
    env.update(CAMPAIGN_CODE=str(code), REDACT="true")
    assert run_step("change_report", tmp_path, env) == 0
    report = outputs(tmp_path / "outputs")["report"]
    assert (tmp_path / "summary").read_bytes() == Path(report).read_bytes()
    assert (tmp_path / "summary").read_text().startswith(f"## VERDICT: {verdict} (exit {code})")
    env.update(REPORT=report, ALLOW_INCONCLUSIVE="true")
    assert run_step("change_gate", tmp_path, env) == code
    assert outputs(tmp_path / "outputs")["verdict"] == verdict


@pytest.mark.parametrize(
    ("code", "report", "allow", "expected"),
    [
        ("0", "", "true", 3),
        ("2", "verified", "true", 0),
        ("2", "verified", "false", 2),
        ("3", "", "true", 3),
    ],
)
def test_verification_and_inconclusive_policy(
    tmp_path: Path, code: str, report: str, allow: str, expected: int
) -> None:
    assert (
        run_step(
            "change_gate",
            tmp_path,
            dict(
                CAMPAIGN_CODE=code,
                REPORT=report,
                ALLOW_INCONCLUSIVE=allow,
                GITHUB_OUTPUT=str(tmp_path / "out"),
            ),
        )
        == expected
    )


def test_staging_never_follows_links(tmp_path: Path) -> None:
    root = tmp_path / "campaign"
    root.mkdir()
    secret = tmp_path / "outside"
    secret.write_text("private")
    (root / "plan.json").symlink_to(secret)
    with pytest.raises(OSError):
        stage_evidence(root, tmp_path / "artifact", include_launch_output=True)
    assert not (tmp_path / "artifact/plan.json").exists()
    (root / "plan.json").unlink()
    (root / "discovery").symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError):
        stage_evidence(root, tmp_path / "artifact2", include_launch_output=True)


def test_sticky_report_without_artifact(tmp_path: Path) -> None:
    env = environment(tmp_path) | {"ARCI_ARTIFACT_URL": "", "ARCI_MODE": "check-change"}
    Path(env["ARCI_SUMMARY"]).write_text("## VERDICT: BLOCK (exit 1)\n\nVerified change summary\n")
    api = FakeAPI()
    assert POST(env, api) == "ARCI comment created."
    assert "Verified change summary" in str(api.comments[-1]["body"])
    assert "Download" not in str(api.comments[-1]["body"])


def test_action_publishes_verified_error(tmp_path: Path) -> None:
    from tests.unit.blind.v35.cli_support import Campaign, status

    c = Campaign(tmp_path, ["EE"])
    status(c.run("--cluster", "none", "--margin", "1/2", "--max-rounds", "10"), 3)
    env = dict(
        PATH=str(Path(sys.executable).parent) + ":" + os.environ["PATH"],
        OUT_DIR=str(c.path),
        GITHUB_OUTPUT=str(tmp_path / "out"),
        GITHUB_STEP_SUMMARY=str(tmp_path / "summary"),
        RUNNER_TEMP=str(tmp_path),
        CAMPAIGN_CODE="3",
        REDACT="true",
    )
    assert run_step("change_report", tmp_path, env) == 0
    assert "2 errored pairs" in (tmp_path / "summary").read_text()
    assert Path(outputs(tmp_path / "out")["report"]).is_file()
    (c.path / "manifest.json").write_text("{}")
    (tmp_path / "out").write_text("")
    assert run_step("change_report", tmp_path, env) == 0
    assert "report" not in outputs(tmp_path / "out")


def test_missing_campaign_skips_artifact_and_publishes_error(tmp_path: Path) -> None:
    env = dict(
        PATH=str(Path(sys.executable).parent) + ":" + os.environ["PATH"],
        BASELINE="old {out}",
        CANDIDATE="new {out}",
        FORMAT="csv",
        MAX_COST_USD="1",
        OUT_DIR="absent",
        INCLUDE_OUTPUT="false",
        GITHUB_OUTPUT=str(tmp_path / "out"),
        RUNNER_TEMP=str(tmp_path),
    )
    assert run_step("campaign", tmp_path, env) == 0
    assert outputs(tmp_path / "out")["code"] == "3" and not (tmp_path / "absent").exists()
    assert run_step("stage", tmp_path, env) == 0
    assert "path" not in outputs(tmp_path / "out")
    assert "steps.stage.outputs.path != ''" in STEPS["change_artifact"]["if"]
    assert "always()" in STEPS["change_gate"]["if"]
    assert run_step("change_gate", tmp_path, env | {"CAMPAIGN_CODE": "3", "REPORT": ""}) == 3
    assert outputs(tmp_path / "out")["verdict"] == "ERROR"


def test_run_comment_requires_artifact_receipt(tmp_path: Path) -> None:
    env = environment(tmp_path) | {"ARCI_ARTIFACT_URL": "", "ARCI_MODE": "run"}
    api = FakeAPI()
    assert POST(env, api) == "ARCI comment created."
    assert "Report unavailable." in str(api.comments[-1]["body"])
    for step in ("Update pull request comment", "Update change report comment"):
        assert STEPS[step]["env"]["ARCI_MODE"] == "${{ inputs.mode }}"

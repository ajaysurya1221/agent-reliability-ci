"""The Action inputs for the opt-in interval rule (design records 0030 and 0033)."""

import json
import os
import shlex
import sys
from pathlib import Path

import pytest

from tests.unit.action.test_change_mode import ACTION, STEPS, outputs, run_step

NEW = {"rule": "RULE", "block-above": "BLOCK_ABOVE", "pass-below": "PASS_BELOW"}
VALIDATE = "Validate mode and required inputs"
BARE = "## VERDICT: ERROR (exit 3)\n"
PYTHON = Path(sys.executable)
FIXTURE = shlex.join([str(PYTHON), "-m", "arci.examples.change_fixture"])


def stub(tmp_path: Path, code: int = 1) -> dict[str, str]:
    """An `arci` that records its arguments, prints one line and exits with `code`."""
    binary = tmp_path / "bin" / "arci"
    binary.parent.mkdir()
    binary.write_text(
        f"#!{sys.executable}\nimport sys, json\n"
        "open('argv', 'w').write(json.dumps(sys.argv[1:]))\n"
        f"print('stub output')\nsys.exit({code})\n"
    )
    binary.chmod(0o755)
    return dict(
        PATH=f"{binary.parent}:{os.environ['PATH']}",
        GITHUB_OUTPUT=str(tmp_path / "out"),
        RUNNER_TEMP=str(tmp_path),
        BASELINE="old {out}",
        CANDIDATE="new {out}",
        FORMAT="csv",
        OUT_DIR="campaign",
    )


def real(tmp_path: Path, candidate: str = "old", **inputs: str) -> dict[str, str]:
    """The environment of a real campaign on the bundled 20-task fixture."""
    return dict(
        PATH=f"{PYTHON.parent}:{os.environ['PATH']}",
        BASELINE=FIXTURE + " old {out}",
        CANDIDATE=FIXTURE + " " + candidate + " {out}",
        OUT_DIR="campaign",
        FORMAT="jsonl",
        REDACT="false",
        GITHUB_OUTPUT=str(tmp_path / "outputs"),
        GITHUB_STEP_SUMMARY=str(tmp_path / "summary"),
        RUNNER_TEMP=str(tmp_path),
        **inputs,
    )


def campaign(tmp_path: Path, env: dict[str, str]) -> tuple[str, str]:
    """Run the campaign and summary steps. Return the campaign exit code and the summary."""
    assert run_step("campaign", tmp_path, env) == 0
    code = outputs(tmp_path / "outputs")["code"]
    assert run_step("change_report", tmp_path, env | {"CAMPAIGN_CODE": code}) == 0
    return code, (tmp_path / "summary").read_text()


def test_the_three_inputs_exist_and_are_optional_without_a_default() -> None:
    for name, key in NEW.items():
        entry = ACTION["inputs"][name]
        assert "default" not in entry and not entry.get("required", False)
        assert STEPS["campaign"]["env"][key] == "${{ inputs." + name + " }}"
        assert STEPS["change_report"]["env"][key] == "${{ inputs." + name + " }}"
    assert "xperimental" not in ACTION["inputs"]["rule"]["description"]
    assert "opt-in" in ACTION["inputs"]["rule"]["description"]
    assert "default" not in ACTION["inputs"]["max-rounds"]
    validate = STEPS[VALIDATE]["env"]
    assert validate["RULE"] == "${{ inputs.rule }}"
    assert validate["MAX_ROUNDS"] == "${{ inputs.max-rounds }}"


@pytest.mark.parametrize("unset", ["absent", "empty"])
def test_unset_inputs_add_no_argument_and_keep_no_output(tmp_path: Path, unset: str) -> None:
    env = stub(tmp_path)
    if unset == "empty":
        env |= dict.fromkeys(NEW.values(), "")
    assert run_step("campaign", tmp_path, env) == 0
    assert outputs(tmp_path / "out") == {"code": "1"}
    assert json.loads((tmp_path / "argv").read_text()) == [
        "check-change",
        "--provenance",
        *("--baseline", "old {out}", "--candidate", "new {out}"),
        *("--format", "csv", "--out-dir", "campaign"),
    ]
    assert not (tmp_path / "arci-check-change.log").exists()


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ({"RULE": "interval"}, ["--rule", "interval"]),
        (
            {"RULE": "bellman", "MAX_ROUNDS": "20", "MARGIN": ".02"},
            ["--margin", ".02", "--max-rounds", "20", "--rule", "bellman"],
        ),
        (
            {"RULE": "sparse", "MAX_ROUNDS": "20", "MARGIN": ".03"},
            ["--margin", ".03", "--max-rounds", "20", "--rule", "sparse"],
        ),
        ({"BLOCK_ABOVE": "1/100"}, ["--block-above", "1/100"]),
        ({"PASS_BELOW": "0.03"}, ["--pass-below", "0.03"]),
        ({"BLOCK_ABOVE": "-1/200"}, ["--block-above=-1/200"]),
        ({"PASS_BELOW": "--provenance x"}, ["--pass-below=--provenance x"]),
        (
            {"RULE": "interval", "MAX_ROUNDS": "5", "BLOCK_ABOVE": "0", "PASS_BELOW": "1/20"},
            [
                "--max-rounds",
                "5",
                "--rule",
                "interval",
                "--block-above",
                "0",
                "--pass-below",
                "1/20",
            ],
        ),
    ],
)
def test_each_input_is_passed_through_only_when_set(
    tmp_path: Path, given: dict[str, str], expected: list[str]
) -> None:
    assert run_step("campaign", tmp_path, stub(tmp_path) | given) == 0
    argv = json.loads((tmp_path / "argv").read_text())
    assert argv[10:] == expected
    assert outputs(tmp_path / "out") == {"code": "1"}
    kept = tmp_path / "arci-check-change.log"
    assert kept.read_text() == "stub output\n"
    assert kept.stat().st_mode & 0o077 == 0


def test_a_leading_dash_never_changes_the_form_of_an_older_option(tmp_path: Path) -> None:
    older = "MARGIN MAX_ROUNDS TIMEOUT_SECONDS CLUSTER FLOOR CRITICAL_MARGIN MAX_LAUNCHES"
    keys = [*older.split(), "MAX_MINUTES", "MAX_COST_USD", "RULE"]
    given = {key: f"-{index}" for index, key in enumerate(keys)}
    assert run_step("campaign", tmp_path, stub(tmp_path) | given | {"CRITICAL": "a\n-b"}) == 0
    argv = json.loads((tmp_path / "argv").read_text())
    expected: list[str] = []
    for key, value in given.items():
        expected += ["--" + key.lower().replace("_", "-"), value]
    assert argv[10:] == [*expected, "--critical=a", "--critical=-b"]


def test_keeping_the_output_leaves_the_mode_of_the_campaign_directory_alone(
    tmp_path: Path,
) -> None:
    modes: list[int] = []
    for name, given in (("plain", {}), ("interval", {"RULE": "interval", "MAX_ROUNDS": "8"})):
        work = tmp_path / name
        work.mkdir()
        assert run_step("campaign", work, real(work) | given) == 0
        modes.append((work / "campaign").stat().st_mode)
    assert modes[0] == modes[1]


def test_kept_output_replaces_an_earlier_file_and_follows_no_link(tmp_path: Path) -> None:
    target = tmp_path / "elsewhere"
    target.write_text("untouched")
    (tmp_path / "arci-check-change.log").symlink_to(target)
    assert run_step("campaign", tmp_path, stub(tmp_path) | {"RULE": "interval"}) == 0
    assert target.read_text() == "untouched"
    assert not (tmp_path / "arci-check-change.log").is_symlink()


@pytest.mark.parametrize(
    ("given", "code", "said"),
    [
        ({}, 0, ""),
        ({"RULE": "", "MAX_ROUNDS": ""}, 0, ""),
        ({"RULE": "interval", "MAX_ROUNDS": "8"}, 0, ""),
        ({"RULE": "interval"}, 3, "max-rounds is required with rule: interval"),
        ({"RULE": "interval", "MAX_ROUNDS": ""}, 3, "max-rounds is required with rule: interval"),
        (
            {"RULE": "v2", "MAX_ROUNDS": "8"},
            3,
            "rule must be interval, tuned, bellman, sparse or unset",
        ),
        ({"RULE": "tuned", "MARGIN": ".03"}, 3, "max-rounds is required with rule: tuned"),
        ({"RULE": "tuned", "MAX_ROUNDS": "10"}, 3, "margin is required with rule: tuned"),
        ({"RULE": "tuned", "MARGIN": ".03", "MAX_ROUNDS": "10"}, 0, ""),
        ({"RULE": "bellman", "MARGIN": ".03"}, 3, "max-rounds is required with rule: bellman"),
        ({"RULE": "bellman", "MAX_ROUNDS": "20"}, 3, "margin is required with rule: bellman"),
        (
            {"RULE": "bellman", "MARGIN": ".03", "MAX_ROUNDS": "10"},
            3,
            "max-rounds must be 20 with rule: bellman",
        ),
        ({"RULE": "bellman", "MARGIN": ".03", "MAX_ROUNDS": "20"}, 0, ""),
        ({"RULE": "sparse", "MARGIN": ".03"}, 3, "max-rounds is required with rule: sparse"),
        ({"RULE": "sparse", "MAX_ROUNDS": "20"}, 3, "margin is required with rule: sparse"),
        (
            {"RULE": "sparse", "MARGIN": ".02", "MAX_ROUNDS": "10"},
            3,
            "max-rounds must be 20 with rule: sparse",
        ),
        ({"RULE": "sparse", "MARGIN": ".03", "MAX_ROUNDS": "20"}, 0, ""),
    ],
)
def test_interval_requires_max_rounds_before_anything_runs(
    tmp_path: Path, given: dict[str, str], code: int, said: str
) -> None:
    summary = tmp_path / "summary"
    env = dict(MODE="check-change", MANIFEST="", BASELINE="old", CANDIDATE="new", OUT_DIR="new")
    env |= given | {"GITHUB_STEP_SUMMARY": str(summary)}
    assert run_step(VALIDATE, tmp_path, env) == code
    if code == 0:
        assert not summary.exists()
    else:
        text = summary.read_text()
        assert text.startswith(BARE) and said in text
    steps = ACTION["runs"]["steps"]
    assert steps[0]["name"] == VALIDATE and "Install" in steps[1]["name"]


def test_run_mode_ignores_the_rule_input(tmp_path: Path) -> None:
    env = dict(MODE="run", MANIFEST="experiment.json", BASELINE="", CANDIDATE="", OUT_DIR="new")
    assert run_step(VALIDATE, tmp_path, env | {"RULE": "interval"}) == 0


def test_plan_check_refusal_reaches_the_summary_with_the_smallest_cap(tmp_path: Path) -> None:
    code, summary = campaign(tmp_path, real(tmp_path, RULE="interval", MAX_ROUNDS="7"))
    assert code == "3"
    assert summary == (
        BARE + "\nRefused before any evaluated launch:\n\n```text\n"
        "--max-rounds 7 cannot establish PASS below 5.0 points when every pair ties on 20 tasks; "
        "the smallest --max-rounds that can is 8\n```\n"
    )
    assert "report" not in outputs(tmp_path / "outputs")
    env = {"CAMPAIGN_CODE": "3", "REPORT": "", "ALLOW_INCONCLUSIVE": "true"}
    assert run_step("change_gate", tmp_path, env | {"GITHUB_OUTPUT": str(tmp_path / "o")}) == 3


@pytest.mark.parametrize(
    ("inputs", "message"),
    [
        (
            {"RULE": "interval", "MAX_ROUNDS": "8", "MARGIN": "1/10"},
            "--rule interval cannot be combined with --margin",
        ),
        (
            {"RULE": "interval", "MAX_ROUNDS": "8", "PASS_BELOW": "0.033"},
            "--pass-below must be a whole multiple of 1/200",
        ),
        ({"BLOCK_ABOVE": "1/50", "PASS_BELOW": "1/20"}, "--rule interval"),
    ],
)
def test_refusal_before_discovery_reaches_the_summary(
    tmp_path: Path, inputs: dict[str, str], message: str
) -> None:
    code, summary = campaign(tmp_path, real(tmp_path, **inputs))
    assert code == "3" and not (tmp_path / "campaign").exists()
    assert summary.startswith(BARE + "\nRefused before any evaluated launch:\n\n```text\n--")
    assert message in summary and summary.endswith("\n```\n")


@pytest.mark.parametrize(
    ("inputs", "message"),
    [
        ({"BLOCK_ABOVE": "-1/200"}, "--block-above must be in [0, 1)"),
        ({"PASS_BELOW": "-1/200"}, "--pass-below must be in [0, 1)"),
        ({"PASS_BELOW": "--provenance"}, "--pass-below must be a rational or decimal"),
        ({"BLOCK_ABOVE": "--help ``` <b>\n# x"}, "--block-above must be a rational or decimal"),
    ],
)
def test_a_margin_that_starts_with_a_dash_gets_the_documented_refusal(
    tmp_path: Path, inputs: dict[str, str], message: str
) -> None:
    env = real(tmp_path, RULE="interval", MAX_ROUNDS="8", **inputs)
    code, summary = campaign(tmp_path, env)
    assert code == "3" and not (tmp_path / "campaign").exists()
    assert summary == (
        BARE + "\nRefused before any evaluated launch:\n\n```text\n" + message + "\n```\n"
    )


@pytest.mark.parametrize(
    ("inputs", "option"),
    [
        ({"MAX_ROUNDS": "eight"}, "--max-rounds"),
        ({"MAX_ROUNDS": "7\n--out-dir x ``` <b>"}, "--max-rounds"),
        ({"MAX_ROUNDS": "--help"}, "--max-rounds"),
        ({"MAX_ROUNDS": "8", "MAX_LAUNCHES": "<img src=x>"}, "--max-launches"),
    ],
)
def test_parser_refusal_names_the_option_and_never_the_value(
    tmp_path: Path, inputs: dict[str, str], option: str
) -> None:
    code, summary = campaign(tmp_path, real(tmp_path, RULE="interval", **inputs))
    assert code == "3" and not (tmp_path / "campaign").exists()
    assert summary == (
        BARE + "\nRefused before any evaluated launch:\n\n```text\n"
        f"the value given for {option} is not valid\n```\n"
    )


def test_parser_refusal_without_an_interval_input_keeps_the_bare_summary(tmp_path: Path) -> None:
    code, summary = campaign(tmp_path, real(tmp_path, MAX_ROUNDS="eight"))
    assert code == "3" and summary == BARE


@pytest.mark.parametrize(
    "first",
    [
        "error: CliError: argument --Max: bad",
        "error: CliError: argument --a b: bad",
        "error: CliError: argument -x: bad",
        "error: CliError: unrecognized arguments: --x: y",
        "note\nerror: CliError: argument --max-rounds: bad",
    ],
)
def test_only_a_parser_line_with_a_plain_option_name_is_shown(tmp_path: Path, first: str) -> None:
    (tmp_path / "arci-check-change.log").write_text(first + "\n")
    env = real(tmp_path, RULE="interval", MAX_ROUNDS="8") | {"CAMPAIGN_CODE": "3"}
    assert run_step("change_report", tmp_path, env) == 0
    assert (tmp_path / "summary").read_text() == BARE


def test_refusal_without_an_interval_input_keeps_the_bare_summary(tmp_path: Path) -> None:
    code, summary = campaign(tmp_path, real(tmp_path, MAX_ROUNDS="0"))
    assert code == "3" and summary == BARE
    assert not (tmp_path / "arci-check-change.log").exists()


def test_a_stale_kept_output_is_never_shown_without_an_interval_input(tmp_path: Path) -> None:
    (tmp_path / "arci-check-change.log").write_text(
        "ERROR: the campaign could not be completed, so there is no verdict.\n--stale\n"
    )
    code, summary = campaign(tmp_path, real(tmp_path, MAX_ROUNDS="0"))
    assert code == "3" and summary == BARE


@pytest.mark.parametrize(
    "line",
    [
        "task-7 has no result",
        "--x `<img src=x>` \x1b[31m",
        "--" + "x" * 499,
        "",
    ],
)
def test_only_a_plain_option_message_is_shown(tmp_path: Path, line: str) -> None:
    (tmp_path / "arci-check-change.log").write_text(
        "arci check-change verdict\n"
        "ERROR: the campaign could not be completed, so there is no verdict.\n"
        f"VERDICT: ERROR (exit 3)\n{line}\nLaunch record\n"
    )
    env = real(tmp_path, RULE="interval", MAX_ROUNDS="8") | {"CAMPAIGN_CODE": "3"}
    assert run_step("change_report", tmp_path, env) == 0
    assert (tmp_path / "summary").read_text() == BARE


def test_backticks_cannot_close_the_code_block(tmp_path: Path) -> None:
    (tmp_path / "arci-check-change.log").write_text(
        "ERROR: the campaign could not be completed, so there is no verdict.\n--a ``` b\n"
    )
    env = real(tmp_path, RULE="interval", MAX_ROUNDS="8") | {"CAMPAIGN_CODE": "3"}
    assert run_step("change_report", tmp_path, env) == 0
    assert (tmp_path / "summary").read_text().endswith("```text\n--a  b\n```\n")


@pytest.mark.parametrize("out_dir", ["campaign", "a[b]", "-d", "a b*", "?"])
@pytest.mark.parametrize(
    "kept",
    [
        "ERROR: the campaign could not be completed, so there is no verdict.\n--late\n",
        "error: CliError: argument --max-rounds: late\n",
    ],
)
def test_no_message_once_a_round_was_evaluated(tmp_path: Path, out_dir: str, kept: str) -> None:
    (tmp_path / out_dir / "round-001").mkdir(parents=True)
    (tmp_path / "arci-check-change.log").write_text(kept)
    env = real(tmp_path, RULE="interval", MAX_ROUNDS="8") | {"CAMPAIGN_CODE": "3"}
    assert run_step("change_report", tmp_path, env | {"OUT_DIR": out_dir}) == 0
    assert (tmp_path / "summary").read_text() == BARE


@pytest.mark.parametrize("out_dir", ["missing", "empty", "a[b]"])
def test_a_message_is_shown_when_no_round_directory_exists(tmp_path: Path, out_dir: str) -> None:
    if out_dir != "missing":
        (tmp_path / out_dir).mkdir()
    (tmp_path / "ab" / "round-001").mkdir(parents=True)
    (tmp_path / "arci-check-change.log").write_text(
        "ERROR: the campaign could not be completed, so there is no verdict.\n--early\n"
    )
    env = real(tmp_path, RULE="interval", MAX_ROUNDS="8") | {"CAMPAIGN_CODE": "3"}
    assert run_step("change_report", tmp_path, env | {"OUT_DIR": out_dir}) == 0
    assert (tmp_path / "summary").read_text().endswith("```text\n--early\n```\n")


@pytest.mark.parametrize(
    ("candidate", "code", "verdict", "rounds"),
    [("old", "0", "PASS", 8), ("new", "1", "BLOCK", 1)],
)
def test_real_interval_campaign_publishes_the_verified_report(
    tmp_path: Path, candidate: str, code: str, verdict: str, rounds: int
) -> None:
    env = real(tmp_path, candidate, RULE="interval", MAX_ROUNDS="8")
    assert campaign(tmp_path, env)[0] == code
    report = Path(outputs(tmp_path / "outputs")["report"])
    summary = (tmp_path / "summary").read_text()
    assert summary == report.read_text()
    assert summary.startswith(f"## VERDICT: {verdict} (exit {code})\n")
    assert "\n95% interval for the mean pass-rate loss (old minus new): " in summary
    assert "\nInterval rule (arci-change/3): block above 2.0 points" in summary
    assert f"| {rounds} / 8 | crossing |" in summary
    assert "Refused before" not in summary
    gate = {"CAMPAIGN_CODE": code, "REPORT": str(report), "ALLOW_INCONCLUSIVE": "false"}
    assert run_step("change_gate", tmp_path, env | gate) == int(code)


def test_real_tuned_campaign_publishes_verified_report(tmp_path: Path) -> None:
    env = real(tmp_path, "new", RULE="tuned", MARGIN="1/10", MAX_ROUNDS="8")
    code, summary = campaign(tmp_path, env)
    assert code == "1"
    assert summary.startswith("## VERDICT: BLOCK (exit 1)")
    assert "Tuned rule with margin 1/10" in summary
    assert summary == Path(outputs(tmp_path / "outputs")["report"]).read_text()


def test_no_message_unless_the_campaign_itself_exited_3(tmp_path: Path) -> None:
    (tmp_path / "arci-check-change.log").write_text(
        "ERROR: the campaign could not be completed, so there is no verdict.\n--other\n"
    )
    env = real(tmp_path, RULE="interval", MAX_ROUNDS="8") | {"CAMPAIGN_CODE": "1"}
    assert run_step("change_report", tmp_path, env) == 0
    assert (tmp_path / "summary").read_text() == BARE

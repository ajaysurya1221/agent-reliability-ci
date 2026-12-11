"""Record 0033: the interval rule lost a label and nothing else.

The rule sentence no longer starts with "Experimental". A campaign made before that change
has the old sentence in its transcript and must still verify. The default rule is untouched.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from arci import plan_change
from arci.change_interval import RULE_SCHEMA, IntervalDecision, build_rule, rule_line, rule_text
from arci.cli import main
from tests.unit.change.test_interval_campaign import arguments, looks, replay, run
from tests.unit.change.test_interval_report import copy, report_of, reseal, written

Capture = pytest.CaptureFixture[str]
NEW = f"Interval rule ({RULE_SCHEMA}): "
OLD = "Experimental interval rule (arci-change/3): "


@pytest.fixture(scope="module")
def made(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """One campaign of 50 tasks and 5 planned rounds for each ending, run once."""
    result: dict[str, Path] = {}
    for mode in ("lose10", "pass"):
        result[mode] = tmp_path_factory.mktemp(mode) / "campaign"
        run(result[mode], mode, "--max-rounds", "5")
    return result


def as_made_before_0033(root: Path) -> None:
    """Give a campaign the transcript an earlier build wrote, sealed as that build sealed it."""
    transcript = root / "verdict.txt"
    text = transcript.read_text()
    lines = text.splitlines(keepends=True)
    named = [line for line in lines if line.startswith(NEW)]
    # Once in the plan and once after the verdict.
    assert len(named) == 2
    transcript.write_text(
        "".join(OLD + line.removeprefix(NEW) if line in named else line for line in lines)
    )
    reseal(root)
    assert transcript.read_text().count(OLD) == 2


@pytest.mark.parametrize(("mode", "code"), [("lose10", 1), ("pass", 0)])
def test_a_campaign_with_the_old_rule_sentence_still_verifies(
    made: dict[str, Path], tmp_path: Path, mode: str, code: int
) -> None:
    new = made[mode]
    new_code, new_json, new_markdown = written(new, tmp_path)
    old = copy(new, tmp_path)
    as_made_before_0033(old)
    old_code, old_json, old_markdown = written(old, tmp_path)
    assert old_code == new_code == code
    assert report_of(old) == report_of(new)
    # The JSON report holds no rule sentence, so it is the same but for the campaign's place.
    assert OLD not in json.dumps(old_json) and NEW not in json.dumps(new_json)
    assert json.dumps(old_json).replace(str(old), str(new)) == json.dumps(new_json)
    # The Markdown report renders the sentence from the rule file, not from the transcript.
    assert old_markdown.replace(str(old), str(new)) == new_markdown
    assert OLD not in old_markdown and NEW in new_markdown
    # arci verdict replays the old campaign from its rule file and snapshots.
    # The copy has moved, so the paths of the inputs differ; the seals follow from them.
    sealed = looks(old)[-1]
    alone = tmp_path / "alone.json"
    assert replay(old, alone, len(looks(old))) == sealed.exit_code == code
    drop = {"record_sha256", "previous_sha256", "inputs"}
    assert IntervalDecision.model_validate_json(alone.read_bytes()).model_dump(
        exclude=drop
    ) == sealed.model_dump(exclude=drop)


def test_a_changed_old_transcript_is_still_refused(
    made: dict[str, Path], tmp_path: Path, capsys: Capture
) -> None:
    """The control: the old sentence passes because of its digest, not because nothing looks."""
    old = copy(made["lose10"], tmp_path)
    as_made_before_0033(old)
    transcript = old / "verdict.txt"
    transcript.write_text(transcript.read_text().replace(OLD, NEW, 1))
    capsys.readouterr()
    assert main(["change-report", str(old)]) == 3


def test_the_rule_sentence_and_the_help_carry_no_label(capsys: Capture) -> None:
    rule = build_rule("suite", [f"t{n}" for n in range(50)], 5)
    assert rule_line(rule).startswith(NEW)
    assert rule_text(4, 10, rule.stake_64ths, 50, 5) == rule_line(rule)
    for argv in (
        ["check-change", "--help"],
        ["plan", "change", "--help"],
        ["plan", "change", "--rule", "interval", "--help"],
    ):
        try:
            assert main(argv) == 0
        except SystemExit as stop:
            assert stop.code == 0
        text = " ".join(capsys.readouterr().out.split())
        assert "xperimental" not in text
        assert "opt-in: " in text or "Interval rule: see" in text


def test_the_planner_output_carries_no_label(capsys: Capture) -> None:
    argv = ["--rule", "interval", "--tasks", "20", "--max-rounds", "5", "--differ", "1/10"]
    assert plan_change.main([*argv, "--simulations", "50"]) == 0
    text = capsys.readouterr().out
    assert f"20 tasks. {NEW}" in text and "xperimental" not in text


def test_without_the_option_the_default_rule_is_not_the_interval_rule(
    tmp_path: Path, capsys: Capture
) -> None:
    root = tmp_path / "campaign"
    assert main(arguments(root, "pass", n=20)) == 0
    out = capsys.readouterr().out
    rule = yaml.safe_load((root / "rule.yaml").read_text())
    assert rule["schema_version"] == "arci-outcomes/1"
    assert "stake_64ths" not in rule and "block_above" not in rule
    transcript = (root / "verdict.txt").read_text()
    for text in (out, transcript):
        assert "nterval rule" not in text and RULE_SCHEMA not in text
    plan = json.loads((root / "plan.json").read_text())
    assert plan.get("rule") != "interval" and "margin" in plan

"""Human-readable audit diagnostics must keep source values private."""

from __future__ import annotations

import json
import os
import re
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

from arci.audit.diagnostics import FLAG
from arci.audit.inputs import Arm, Options, Trial, read_arm
from arci.audit.report import render
from arci.audit.summary import summarize
from arci.cli import main
from arci.importers import OutcomeValue

ROOT = Path(__file__).resolve().parents[3]
FIXTURE = ROOT / "examples/audit/attempt-drift.csv"


@pytest.mark.parametrize(
    ("suffix", "text", "hint"),
    [
        ("csv", "bad,header\nprivate,fail", "CSV column"),
        ("csv", "task_id,outcome\nprivate,pass\nprivate,fail", "Duplicate task/round"),
        ("csv", "task_id,outcome\nprivate,private-value", "pass, fail or error"),
        ("csv", "task_id,outcome,round\nprivate,pass,", "round on every row"),
        ("csv", "task_id,outcome,started_at\nprivate,pass,private-date", "UTC offset"),
        ("jsonl", '{"task_id":"private","outcome":"fail","round":true}', "integer round"),
        ("jsonl", '{"task_id":"private","outcome":"pass","task_checksum":3}', "task_checksum"),
        ("jsonl", '{"task_id":"private","task_id":"private2","outcome":"pass"}', "JSON key"),
        ("jsonl", "[private", "one JSON object per line"),
        ("json", "private", "--from"),
    ],
)
def test_bad_candidate_has_specific_clean_advice(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], suffix: str, text: str, hint: str
) -> None:
    source, output = tmp_path / f"private.{suffix}", tmp_path / "report.json"
    source.write_text(text, encoding="utf8")
    args = ["audit", "--baseline", str(FIXTURE), "--candidate", str(source), "--json", str(output)]
    assert main(args) == 3
    captured = capsys.readouterr()
    assert hint in captured.err and "candidate" in captured.err
    assert not captured.out and not output.exists()
    assert "private" not in captured.err and len(captured.err.splitlines()) == 1


def test_selection_and_path_redaction(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    inspect = ROOT / "tests/unit/outcomes/real/inspect/baseline.json"
    promptfoo = ROOT / "tests/unit/integrations/real/promptfoo/words-single.json"
    waza = ROOT / "tests/unit/integrations/real/waza"
    (tmp_path / "private.json").write_text('{"private": "message"}')
    again = json.loads((waza / "baseline-0.42.9.json").read_bytes())
    del again["tasks"][0]["skill_impact"]
    (tmp_path / "private-again.json").write_text(json.dumps(again))
    mixed = json.loads((waza / "version-a.json").read_bytes())
    mixed["metadata"] = {"incomplete": True}
    (tmp_path / "private-stopped.json").write_text(json.dumps(mixed))
    mixed["tasks"][1]["runs"][0]["status"] = "passed"
    (tmp_path / "private-mixed.json").write_text(json.dumps(mixed))
    secret = "private\nmessage"
    for args, hint in [
        (["--from", "inspect", str(inspect), "--score", secret], "--score"),
        (["--from", "inspect", str(inspect), "--pass-at-least", secret], "--pass-at-least"),
        (["--from", "promptfoo", str(promptfoo), "--provider", secret], "--provider"),
        (["--from", "harbor", str(tmp_path)], "result.json"),
        (["--from", "waza", str(waza / "baseline-0.42.9.json")], "convert --from waza --arm with"),
        (["--from", "waza", str(waza / "stopped.json"), "--score", secret], "--from inspect"),
        (
            ["--from", "waza", str(tmp_path / "private-stopped.json")],
            "marked the file as incomplete",
        ),
        (["--from", "waza", str(tmp_path / "private.json")], "one Waza result file"),
        (["--from", "waza", str(tmp_path / "private-again.json")], "the file from waza run"),
        (["--from", "waza", str(tmp_path / "private-mixed.json")], "the file from waza run"),
        ([str(tmp_path / "private.csv")], "not found"),
        (["--from", "csv", "-"], "regular file"),
        ([str(FIXTURE), "--margin", secret], "--margin"),
        ([str(FIXTURE), "--score", secret], "--from inspect"),
    ]:
        assert main(["audit", *args]) == 3
        captured = capsys.readouterr()
        assert hint in captured.err and not captured.out
        assert not any(
            x in captured.err for x in ("private", "message", "baseline.json", "words-single")
        )
        assert len(captured.err.splitlines()) == 1


def test_non_regular_file_has_recovery_advice(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["audit", "--from", "csv", os.devnull]) == 3
    error = capsys.readouterr().err
    assert "regular file" in error and "stdin" in error


def test_fixture_checks_all_slots_and_preserves_json(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out, page = tmp_path / "audit.json", tmp_path / "audit.html"
    assert (
        main(["audit", str(FIXTURE), "--margin", "1/10", "--json", str(out), "--html", str(page)])
        == 0
    )
    doc = json.loads(out.read_bytes())
    arm = doc["arms"]["input"]
    assert doc["schema"] == "arci-audit/1" and doc["diagnostic_only"] and "verdict" not in doc
    assert (arm["tasks"], arm["rows"], arm["errors"]) == (10, 30, 6)
    assert arm["timeouts"]["graded_as"] == {"pass": 1, "fail": 10, "error": 1}
    assert arm["integrity"]["varying_checksum_tasks"] == 1
    assert arm["noise"]["rate"] == 14 / 18
    assert [d["status"] for d in arm["diagnostics"]] == [FLAG] * 4
    assert arm["diagnostics"][0]["p"] != 0.000386
    for text in (capsys.readouterr().out, page.read_text(encoding="utf8")):
        assert "77.8%" in text and "76.5% to 80.0%" in text
        assert "p=0.000386, Holm=0.000772" in text
        assert "Advisory margin 1/10 (10%)" in text and "unreachable on all ties" in text
        assert "task-01" not in text


def test_exploratory_score_difference_and_reachability() -> None:
    root = ROOT / "examples/terminal_bench"
    arms = {
        "baseline": read_arm(root / "forge-opus-4.6.jsonl", Options(), "baseline"),
        "candidate": read_arm(root / "forge-gpt-5.4.jsonl", Options(), "candidate"),
    }
    result = summarize(arms, Fraction(1, 20))
    original = json.dumps(result)
    text, html = render(result)
    assert json.dumps(result) == original
    for content in (text, html.decode()):
        assert "Task scores differ by more than expected from repeat noise." in content
        assert "p=0.0682" in content and "p=1.54e-6" in content
        assert "reachable on all ties" in content and "Power remains unknown" in content
        assert "Noise floor" not in content and "Budget at margin" not in content


def test_render_positive_tail_that_underflows_float() -> None:
    def arm(outcome: OutcomeValue) -> Arm:
        return Arm(
            "csv", "", tuple(Trial(str(i), r, outcome) for i in range(40) for r in range(1, 51))
        )

    result = summarize({"baseline": arm("pass"), "candidate": arm("fail")}, None)
    noise = result["comparison"]["noise_floor"]
    assert noise["p_absolute"] is None
    text, html = render(result)
    for content in (text, html.decode()):
        match = re.search(r"with p=([1-9]\.\d{2}e-\d+)", content)
        assert match is not None
        value = Decimal(match.group(1))
        assert value > 0 and abs(value / Decimal(noise["p_absolute_text"]) - 1) < Decimal(".005")

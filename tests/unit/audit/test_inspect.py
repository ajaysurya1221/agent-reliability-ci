"""Paired audits must keep the same grading definition across selected exports."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from arci.audit.inputs import Options, read_arm
from arci.audit.summary import compare, summarize
from arci.cli import main
from arci.importers import promptfoo


def _inspect(path: Path, sample: int | str, score: str) -> None:
    log = {
        "status": "success",
        "eval": {
            "config": {"epochs": 2},
            "dataset": {"sample_ids": [sample]},
            "scorers": [{"name": score}],
        },
        "samples": [{"id": sample, "epoch": i, "scores": {score: {"value": "C"}}} for i in (1, 2)],
    }
    path.write_text(json.dumps(log), encoding="utf-8")


@pytest.mark.parametrize(
    ("sample", "score", "reason"),
    [("421317", "private-score", "sample ID"), (421317, "secret-score", "scorer")],
)
def test_paired_inspect_rejects_mismatch_privately(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], sample: int | str, score: str, reason: str
) -> None:
    old, new, report = (tmp_path / f"{name}.json" for name in ("old", "new", "report"))
    _inspect(old, 421317, "private-score")
    _inspect(new, sample, score)
    args = [
        "audit",
        "--from",
        "inspect",
        "--baseline",
        str(old),
        "--candidate",
        str(new),
        "--json",
        str(report),
    ]
    assert main(args) == 3
    captured = capsys.readouterr()
    assert reason in captured.err and not captured.out and not report.exists()
    assert all(name not in captured.err for name in ("421317", "private-score", "secret-score"))


def test_matching_inspect_selection_remains_private(tmp_path: Path) -> None:
    path = tmp_path / "log.json"
    _inspect(path, 421317, "private-score")
    left = read_arm(path, Options("inspect"), "baseline")
    right = read_arm(path, Options("inspect", score="private-score"), "candidate")
    data = summarize({"baseline": left, "candidate": right}, None)
    assert data["comparison"]["eligible_tasks"] == 1
    assert "private-score" not in json.dumps(data) and "421317" not in json.dumps(data)
    assert data["comparison"]["checksum_unknown"] == 1


def _promptfoo(path: Path, provider: str, cases: list[dict[str, object]]) -> None:
    records = [
        {
            "testCase": {"description": "same", **case},
            "repeatIndex": index,
            "promptIdx": 0,
            "provider": {"label": provider},
            "success": True,
            "failureReason": 0,
        }
        for index, case in enumerate(cases)
    ]
    export = {
        "results": {
            "version": 3,
            "stats": {"successes": len(cases), "failures": 0, "errors": 0},
            "results": records,
        },
        "runtimeOptions": {"repeat": len(cases)},
    }
    path.write_text(json.dumps(export), encoding="utf-8")


@pytest.mark.parametrize(
    "changed",
    [
        {},
        {"assert": []},
        {"assert": [{"type": "contains", "value": "other"}]},
        {"assert": [{"type": "contains", "value": "private"}], "threshold": 0.25},
    ],
)
def test_promptfoo_checks_every_shared_repeat(tmp_path: Path, changed: dict[str, object]) -> None:
    source = tmp_path / "result.json"
    case: dict[str, object] = {"assert": [{"type": "contains", "value": "private"}]}
    _promptfoo(source, "old", [case, case])
    assert promptfoo.read(source.read_bytes()).audit_grades == ()
    left = read_arm(source, Options("promptfoo"), "baseline")
    _promptfoo(source, "new", [case, case])
    right = read_arm(source, Options("promptfoo"), "candidate")
    assert compare(left, right)["eligible_tasks"] == 1
    _promptfoo(source, "new", [case, changed])
    mixed = read_arm(source, Options("promptfoo"), "candidate")
    with pytest.raises(ValueError, match="matching assertions"):
        compare(left, mixed)
    assert "private" not in json.dumps(summarize({"input": mixed}, None))

"""The research work cannot become a shipping statistical gate by flipping a flag."""

import json
from pathlib import Path

import pytest
import yaml

from arci import centered_v2
from arci.change import check_change
from arci.change_tuned import build_rule
from arci.cli import main as public
from arci.importers import OutcomeError
from arci.outcomes import load_registered_rule
from arci.schema import Verdict
from bench.research import Replay, main
from tests.unit.change.test_interval_campaign import arguments, calls
from tests.unit.change.test_interval_replay import GAIN, LOSS, TIE, Cell, write

RULES = ("tuned", "bellman", "sparse", "centered", "centered-v2")
TASKS = tuple(f"t{i:03d}" for i in range(100))


@pytest.mark.parametrize("name", RULES)
def test_refused_without_side_effects(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(centered_v2, "PREVIEW", True)
    root = tmp_path / "campaign"
    opts = ["--rule", name, "--margin", ".02", "--max-rounds", "20"]
    for planning in ([], ["--plan-only"]):
        assert public(arguments(root, "pass", *opts, *planning, n=100)) == 3
        assert (
            check_change(
                baseline="bad {out}",
                candidate="bad {out}",
                out_dir=str(root),
                fmt="csv",
                margin=".02",
                max_rounds=20,
                rule=name,
                plan_only=bool(planning),
                timeout_seconds=1,
            )
            == 3
        )
    assert public(["plan", "change", *opts, "--tasks", "100", "--differ", ".01"]) == 3
    assert not root.exists() and not calls(root)
    rule = build_rule(
        "suite",
        TASKS,
        20,
        margin=".02",
        bellman=name == "bellman",
        sparse=name == "sparse",
        centered=name == "centered",
        centered_v2=name == "centered-v2",
    )
    path = tmp_path / "rule.yml"
    path.write_text(yaml.safe_dump(rule.rule_fields()))
    with pytest.raises(OutcomeError):
        load_registered_rule(path)
    assert public(["verdict", str(path), "--baseline", "x", "--candidate", "y"]) == 3


def test_no_public_paired_runner(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    directory = tmp_path / "evidence"
    assert public(["paired-change", "run", "--out-dir", str(directory)]) == 3
    assert "invalid choice" in capsys.readouterr().err
    assert not directory.exists()


@pytest.mark.parametrize(
    ("cell", "verdict"), [(GAIN, Verdict.PASS), (LOSS, Verdict.BLOCK), (TIE, Verdict.INCONCLUSIVE)]
)
def test_all_research_verdicts_are_non_green(
    tmp_path: Path, cell: Cell, verdict: Verdict, capsys: pytest.CaptureFixture[str]
) -> None:
    rule = build_rule("suite", TASKS, 20, margin=".02", centered_v2=True)
    path = tmp_path / "rule.yml"
    path.write_text(yaml.safe_dump(rule.rule_fields()))
    a, b = write(tmp_path, [dict.fromkeys(TASKS, cell)])
    report, md = tmp_path / "out.json", tmp_path / "out.md"
    argv = ["verdict", str(path), "--baseline", str(a[0]), "--candidate", str(b[0])]
    assert main([*argv, "--json", str(report), "--markdown", str(md)]) == 2
    receipt = Replay.checked(report.read_bytes())
    assert receipt.effective_limit == 19
    assert receipt.statistical_verdict is verdict
    assert receipt.process_exit == 2 and not receipt.eligible_for_ci
    for output in [capsys.readouterr().out, md.read_text()]:
        assert receipt.heading() in output
        assert "exit 0" not in output and "exit 1" not in output
    bound = tmp_path / "next.json"
    assert main([*argv, "--previous", str(report), "--json", str(bound)]) == 2
    assert (
        Replay.checked(bound.read_bytes()).historical_decision.previous_sha256
        == receipt.historical_decision.record_sha256
    )
    # A freshly sealed outer object must still agree with the inner decision.
    fields = receipt.model_dump(exclude={"record_sha256"})
    forged = Replay.create(**(fields | {"process_exit": 0}))
    report.write_text(forged.model_dump_json())
    assert main([*argv, "--previous", str(report)]) == 3
    raw = json.loads(receipt.model_dump_json())
    for field in ("research_only", "eligible_for_ci", "schema_version"):
        missing = raw.copy()
        del missing[field]
        with pytest.raises(ValueError):
            Replay.checked(json.dumps(missing).encode())
    raw["historical_decision"]["exit_code"] = 42
    with pytest.raises(ValueError):
        Replay.checked(json.dumps(raw).encode())
    report.write_bytes(b"bad")
    assert main([*argv, "--previous", str(report)]) == 3
    assert main([*argv, "--json", str(a[0])]) == 3

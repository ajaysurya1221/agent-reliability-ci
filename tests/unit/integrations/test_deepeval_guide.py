"""Replay the public DeepEval comparison using only the two saved JUnit reports."""

import shutil
from pathlib import Path

import pytest

from arci.cli import main
from arci.outcome_schema import OutcomeDecision
from arci.schema import Verdict
from arci.suite_schema import SuiteCounts

REPORTS = Path(__file__).with_name("real") / "deepeval"


def test_saved_deepeval_comparison(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for arm in ("baseline", "candidate"):
        shutil.copyfile(REPORTS / f"e2e-r1-{arm}.xml", tmp_path / f"{arm}.xml")
    monkeypatch.chdir(tmp_path)
    assert main(["verdict-rule", "--tasks", "baseline.xml", "--out", "rule.yaml"]) == 0
    assert "does not establish that the rule preceded the data" in capsys.readouterr().out
    compare = [
        "verdict",
        "rule.yaml",
        "--baseline",
        "baseline.xml",
        "--candidate",
        "candidate.xml",
        "--json",
        "decision.json",
    ]
    assert main(compare) == 1
    assert capsys.readouterr().out.startswith(
        "Descriptive verdict: the rule file declares it was written after outcomes existed. "
        "The error bound is not claimed.\nVERDICT: BLOCK (exit 1)\n"
    )

    decision = OutcomeDecision.model_validate_json((tmp_path / "decision.json").read_bytes())
    assert decision.validate_seal()
    assert decision.rule is not None and not decision.rule.fixed_before_runs
    assert decision.rule.margin == "1/10"
    assert decision.verdict == Verdict.BLOCK and decision.exit_code == 1
    assert decision.rounds_supplied == decision.stopped_at_round == 1
    (look,) = decision.history
    assert look.pairs == 20
    assert look.counts == SuiteCounts(minus=20, zero=0, plus=0, errored=0)
    assert {task.task_id for task in decision.tasks} == {
        f"test_agent::test_agent[task-w{n:02d}]" for n in range(1, 21)
    }
    for task in decision.tasks:
        assert (task.pairs, task.baseline_successes, task.candidate_successes) == (1, 1, 0)

import json
import re
import shlex
from pathlib import Path

import pytest
from cli_support import PYTHON, Campaign, status


@pytest.mark.parametrize(("limit", "last", "outcome"), [(1, 0, 2), (2, 0, 2), (6, 2, 2), (9, 4, 0)])
def test_launch_admission(tmp_path: Path, limit: int, last: int, outcome: int) -> None:
    c = Campaign(tmp_path, ["T" * 20])
    result = c.run("--max-launches", str(limit))
    status(result, outcome)
    c.completed(last)
    plan = c.path / "plan.json"
    registered = plan.read_text()
    assert re.search(rf'"max[-_]launches"\s*:\s*"?{limit}\b', registered)
    if last:
        assert c.config.with_suffix(".first-plan").read_bytes() == plan.read_bytes()
    report = status(c.report(), outcome).lower()
    if outcome == 2:
        reason = "stopped by budget" if last else "stopped by budget before any evaluated round"
        assert reason in (result.stdout + report).lower()
        assert "launch" in report and str(limit) in report
    else:
        assert "crossing" in report
    if last:
        status(c.replay(last), outcome)


@pytest.mark.parametrize(("discovery_delay", "last"), [(True, 0), (False, 1)])
def test_time_admission(tmp_path: Path, discovery_delay: bool, last: int) -> None:
    # The discovery case spends the cap before admission. The other admits both
    # launches of round 1, even though the first one takes longer than the cap.
    c = Campaign(tmp_path, ["T" * 20], delays={0 if discovery_delay else 1: 1.5})
    result = c.run("--max-minutes", "0.02")  # 1.2 seconds
    status(result, 2)
    c.completed(last)
    report = status(c.report(), 2).lower()
    assert "stopped by budget" in report and "minute" in report
    if last:
        status(c.replay(last), 2)
    else:
        assert "before any evaluated round" in (result.stdout + report).lower()


def test_all_exhausted_budgets_named(tmp_path: Path) -> None:
    c = Campaign(tmp_path, ["T" * 20], delays={0: 0.4})
    status(c.run("--max-launches", "2", "--max-minutes", "0.002"), 2)
    c.completed(0)
    destination = tmp_path / "report.json"
    status(c.report("--json", destination), 2)
    details = json.loads(destination.read_text())
    assert details["rounds"] == 0
    assert "before any evaluated round" in details["stop_reason"].lower()
    reason = details["stop_reason"].lower() + json.dumps(details["budget"]).lower()
    assert "launch" in reason and "minute" in reason


def test_admitted_launch_failure_is_error(tmp_path: Path) -> None:
    c = Campaign(tmp_path, ["T" * 20], crash=1)
    result = c.run("--max-launches", "3")
    status(result, 3)
    assert c.config.with_suffix(".calls").exists(), result.stdout + result.stderr
    assert any(r == 1 for _, r, _ in c.calls())
    assert "17" in result.stdout + result.stderr


def test_money_budget_requires_cost_format(tmp_path: Path) -> None:
    result = Campaign(tmp_path, ["T" * 20]).run("--max-cost-usd", "1")
    status(result, 3)
    assert "results in this format do not report cost" in (result.stdout + result.stderr).lower()


def cost_campaign(work: Path, mode: str) -> Campaign:
    c = Campaign(work, ["T"])
    script = Path(__file__).with_name("cost_suite.py").resolve()
    c.templates = [shlex.join([str(PYTHON), "-S", str(script), "{out}", mode])] * 2
    return c


def test_cost_fixture_positive_control(tmp_path: Path) -> None:
    c = cost_campaign(tmp_path, "runs")
    output = status(
        c.run(
            "--cluster", "none", "--max-rounds", "5", "--margin", "9/10", fmt="claude-plugin-eval"
        ),
        0,
    )
    assert "VERDICT: PASS" in output
    status(c.replay(1), 2)


@pytest.mark.parametrize(
    ("mode", "limit", "last", "spent"),
    [
        ("runs", "2", 0, 1),
        ("top", "3", 1, 5),
        ("runs", "8", 1, 5),
        ("runs", "9", 2, 9),
    ],
)
def test_cost_admission(tmp_path: Path, mode: str, limit: str, last: int, spent: int) -> None:
    c = cost_campaign(tmp_path, mode)
    result = c.run("--max-cost-usd", limit, fmt="claude-plugin-eval")
    status(result, 2)
    assert len(list(c.path.glob("round-*/decision.json"))) == last
    target = tmp_path / "report.json"
    status(c.report("--json", target), 2)
    doc = json.loads(target.read_text())
    assert doc["rounds"] == last and "budget" in doc["stop_reason"].lower()
    budget = json.dumps(doc["budget"]).lower()
    for value in {limit, str(spent), "2", *(["4"] if last else [])}:
        assert re.search(rf"(?<![\d.]){value}(?:\.0+)?(?!\d)", budget)
    assert "costusd" in json.dumps(doc["cost_fields"]).lower()
    if last:
        status(c.replay(last), 2)
    else:
        assert "before any evaluated round" in (doc["stop_reason"] + result.stdout).lower()


def test_missing_launch_cost_is_error(tmp_path: Path) -> None:
    c = cost_campaign(tmp_path, "missing")
    result = c.run("--max-cost-usd", "10", fmt="claude-plugin-eval")
    status(result, 3)
    assert (c.path / "round-001").is_dir(), result.stdout + result.stderr
    assert "cost" in (result.stdout + result.stderr).lower()

"""Use the selected successor only for digest-bound offline research."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from bench import next_replay as replay
from bench.centered_round import Registration
from bench.tuned.archive import dump

REG = Registration(
    dependence="independent",
    fixed_before_runs=True,
    conditional_null_contract=True,
    tasks=tuple(f"id-{i}" for i in range(100)),
    points=2,
    horizon=20,
)


def row(pair: tuple[int, int], missing: int = 0) -> bytes:
    return dump(
        dict(round=1, tasks=REG.tasks, pairs=[pair] * (100 - missing) + [(None, None)] * missing)
    )


def test_replay_keeps_verdict_and_operational_status_separate() -> None:
    plan = replay.plan(REG)
    pin = plan["registration_sha256"]
    blocked = row((1, 0), 1)
    result = replay.replay(REG, pin, blocked)
    assert result["statistical_verdict"] == "BLOCK" and result["process_exit"] == 3
    assert result["block_crossed"] and result["launches"] == 3
    assert result["baseline_missing"] == result["candidate_missing"] == 1
    assert not result["eligible_for_ci"] and not result["live_authorized"]
    passed = replay.replay(REG, pin, row((0, 1)))
    assert passed["statistical_verdict"] == "PASS" and passed["process_exit"] == 2
    failed = replay.replay(REG, pin, row((0, 1), 6))
    assert failed["statistical_verdict"] == "ERROR"
    with pytest.raises(ValueError, match="terminal"):
        replay.replay(REG, pin, blocked + b"\n" + blocked)
    with pytest.raises(ValueError, match="registration"):
        replay.replay(REG.model_copy(update=dict(points=3)), pin, blocked)
    with pytest.raises(ValueError, match="order"):
        replay.replay(REG, pin, blocked.replace(b'"round":1', b'"round":2'))
    with pytest.raises(ValueError, match="independence"):
        replay.plan(REG.model_copy(update=dict(dependence="round")))


def test_refusal_is_private(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "bad.json"
    path.write_text('{"private":"do-not-print","private":"do-not-print"}', encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["replay", str(path)])
    assert replay.main() == 3
    captured = capsys.readouterr()
    assert not captured.out and "refused" in captured.err and "do-not-print" not in captured.err


@pytest.mark.parametrize(("n", "points"), [(100, 2), (100, 3), (200, 2), (200, 3)])
def test_combined_route_and_registration_isolation(n: int, points: int) -> None:
    from bench import combined_policy, edge_predict, next_best

    reg = REG.model_copy(update=dict(tasks=tuple(f"id-{i}" for i in range(n)), points=points))
    default = replay.plan(reg)
    study = replay.plan(reg, study="combined")
    replacement = (n, points) == (100, 2)
    expected = edge_predict if replacement else next_best
    assert "study" not in default
    assert default["selection"] == next_best.LOCK
    assert default["policy"] == next_best.chosen(n, points).__name__
    assert default["sources_sha256"] == replay.SOURCES
    assert default["registration_sha256"] == replay.digest(
        [reg.model_dump(), replay.SOURCES, default["replay_sha256"], default["policy_sha256"]]
    )
    assert study["study"] == "combined"
    assert study["policy"] == expected.__name__
    assert study["policy_sha256"] == expected.policy(n, points).digest
    assert (study["policy_sha256"] != default["policy_sha256"]) == replacement
    assert study["selection"] == replay.digest(combined_policy.decision())
    assert study["sources_sha256"] == replay.COMBINED_SOURCES != replay.SOURCES
    assert study["registration_sha256"] != default["registration_sha256"]
    raw = dump(dict(round=1, tasks=reg.tasks, pairs=[(0, 1)] * n))
    for destination, other in (("next", study), ("combined", default)):
        with pytest.raises(ValueError, match="registration"):
            replay.replay(reg, other["registration_sha256"], raw, study=destination)
    result = replay.replay(reg, study["registration_sha256"], raw, study="combined")
    assert (
        result["research_only"] and not result["live_authorized"] and not result["eligible_for_ci"]
    )
    assert result["statistical_verdict"] == "PASS" and result["process_exit"] == 2
    assert result["study"] == "combined" and result["stop_reason"] == "crossing"
    assert result["sha256"] == replay.digest({k: v for k, v in result.items() if k != "sha256"})


def test_refuse_changes_to_combined_inputs_and_dispatch(monkeypatch: pytest.MonkeyPatch) -> None:
    from bench import combined_policy, next_best

    combined = replay.plan(REG, study="combined")
    sources = combined_policy.sources()
    decision = combined_policy.decision()
    with monkeypatch.context() as m:
        m.setattr(combined_policy, "sources", lambda: sources | {"bench/edge_predict.py": "0" * 64})
        with pytest.raises(ValueError, match="source"):
            replay.plan(REG, study="combined")
        assert replay.plan(REG)["selection"] == next_best.LOCK
    with monkeypatch.context() as m:
        # Even a change to an unused design changes the four-design choice.
        m.setattr(combined_policy, "decision", lambda: decision | {"200:3": "0" * 64})
        with pytest.raises(ValueError, match="decision"):
            replay.plan(REG, study="combined")
    monkeypatch.setattr(combined_policy, "state", next_best.state)
    with pytest.raises(ValueError, match="state"):
        replay.replay(REG, combined["registration_sha256"], row((1, 0)), study="combined")
    with pytest.raises(ValueError, match="study"):
        replay.plan(REG, study="unregistered")


def test_combined_cli_requires_the_same_study_on_replay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    registration = tmp_path / "registration.json"
    registration.write_bytes(dump(REG.model_dump()))
    observations = tmp_path / "observations.jsonl"
    observations.write_bytes(row((1, 0), 1))
    argv = ["replay", str(registration)]
    combined = ["--study", "combined"]
    monkeypatch.setattr(sys, "argv", argv + combined)
    assert replay.main() == 0
    plan = json.loads(capsys.readouterr().out)
    inputs = [
        "--registered-sha256",
        plan["registration_sha256"],
        "--observations",
        str(observations),
    ]
    monkeypatch.setattr(sys, "argv", argv + inputs)
    assert replay.main() == 3
    refusal = capsys.readouterr()
    assert not refusal.out and "refused" in refusal.err
    monkeypatch.setattr(sys, "argv", argv + combined + inputs)
    assert replay.main() == 3
    report = json.loads(capsys.readouterr().out)
    assert report["statistical_verdict"] == "BLOCK" and report["operational_failure"]
    assert report["registration_sha256"] == plan["registration_sha256"]

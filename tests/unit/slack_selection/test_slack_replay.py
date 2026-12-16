"""Offline use must bind the observed evidence to the registered design."""

from __future__ import annotations

import json

import pytest

from bench import slack_replay as replay
from bench.centered_round import Registration
from bench.night_eval_stats import Row


def registration(n: int = 100, points: int = 2) -> Registration:
    return Registration.read_json(
        json.dumps(
            dict(
                dependence="independent",
                conditional_null_contract=True,
                fixed_before_runs=True,
                tasks=[f"task-{j}" for j in range(n)],
                points=points,
                horizon=20,
            )
        ).encode()
    )


def observed(reg: Registration, *, missing: bool = False) -> bytes:
    n = len(reg.tasks)
    pairs: list[tuple[int, int | None]] = [(1, 0)] * n
    if missing:
        pairs[-1] = (1, None)
    return json.dumps(dict(tasks=reg.tasks, round=1, pairs=pairs)).encode()


@pytest.mark.parametrize(("n", "m"), [(100, 2), (100, 3), (200, 2), (200, 3)])
def test_replay_has_no_ci_authority(n: int, m: int) -> None:
    reg = registration(n, m)
    rule, p = replay.selected(reg)
    assert rule.policy(n, m).digest == p["policy_sha256"]
    for missing in (False, True):
        data = observed(reg, missing=missing)
        output = replay.replay(reg, p["registration_sha256"], data)
        assert output["launches"] == 3
        assert output["process_exit"] == (3 if missing else 2)
        assert output["operational_failure"] is missing
        assert output["candidate_missing"] == int(missing)
        assert output["eligible_for_ci"] is False and output["live_authorized"] is False
        assert output["statistical_verdict"] == "BLOCK"
        assert output["stop_reason"] == "crossing"


def test_reject_changed_registration_and_trailing_data() -> None:
    reg = registration()
    pin = replay.selected(reg)[1]["registration_sha256"]
    data = observed(reg)
    with pytest.raises(ValueError, match="registration mismatch"):
        replay.replay(registration(points=3), pin, data)
    with pytest.raises(ValueError, match="after termination"):
        replay.replay(reg, pin, data + b"\n" + data)
    obj: Row = json.loads(data)
    obj["tasks"].reverse()
    with pytest.raises(ValueError, match="mismatch"):
        replay.replay(reg, pin, json.dumps(obj).encode())


def test_refuse_edited_selection(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(replay, "PIN", "0" * 64)
    with pytest.raises(ValueError, match="changed selection"):
        replay.selected(registration())

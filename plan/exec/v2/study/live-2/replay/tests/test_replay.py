from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from .. import replay
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import replay


@pytest.mark.parametrize(
    ("label", "released", "schema", "floor", "critical"),
    [
        ("G-CONTROL", False, "arci-change/2", None, []),
        ("G-MIXED-CRIT", False, "arci-change/2", None, ["live1-1010"]),
        ("Q9-FLOOR", False, "arci-change/2", "4/5", []),
        ("Q9-FLOOR", True, "arci-outcomes/1", None, []),
    ],
)
def test_package_rule(
    tmp_path: Path, label: str, released: bool, schema: str, floor: str | None, critical: list[str]
) -> None:
    tasks = [f"live1-{n}" for n in range(1001, 1017)]
    file = tmp_path / "rule.yaml"
    rule = replay.build_rule(replay.Replay(label, released), tasks, file)
    assert json.loads(file.read_text()) == rule
    assert rule["schema_version"] == schema
    assert rule["tasks"] == tasks
    assert rule["max_rounds"] == 80
    assert rule["max_errored_pairs"] == 13
    assert rule["margin"] == "1/10"
    assert rule["alpha"] == "1/20"
    if released:
        assert not {"cluster", "floor", "critical"}.intersection(rule)
    else:
        assert rule.get("cluster") == "round"
        assert rule.get("floor") == floor
        assert rule.get("critical") == critical
        assert rule.get("critical_margin") == "0"


@pytest.mark.parametrize("terminal", ["PASS", "BLOCK", "ERROR"])
def test_first_terminal_verdict(terminal: str) -> None:
    calls: list[int] = []

    def evaluate(number: int) -> str:
        calls.append(number)
        return ("INCONCLUSIVE", terminal, "PASS")[number - 1]

    assert replay.stop(3, evaluate) == (2, terminal)
    assert calls == [1, 2]


def synthetic_campaign(
    root: Path, spec: replay.Replay, count: int, baseline: list[str], candidate: list[str]
) -> None:
    directory = root / spec.campaign
    directory.mkdir(parents=True)
    tasks = [f"task-{i}" for i in range(len(baseline))]
    (directory / "plan.json").write_text(json.dumps({"tasks": tasks}))
    inputs: list[dict[str, object]] = []
    for number in range(1, count + 1):
        rd = directory / f"round-{number:03}"
        rd.mkdir()
        for arm, outcomes in [("baseline", baseline), ("candidate", candidate)]:
            content = "".join(
                json.dumps({"task_id": task, "outcome": outcome}) + "\n"
                for task, outcome in zip(tasks, outcomes, strict=True)
            ).encode()
            (rd / f"{arm}.snapshot.jsonl").write_bytes(content)
            inputs.append(
                {"arm": arm, "rounds": [number], "sha256": hashlib.sha256(content).hexdigest()}
            )
    original = {
        "inputs": inputs,
        "rule": {"tasks": tasks},
        "verdict": "INCONCLUSIVE",
        "stopped_at_round": count,
        "last_round_evaluated": count,
    }
    (directory / f"round-{count:03}/decision.json").write_text(json.dumps(original))


def test_record_ends_undecided(tmp_path: Path) -> None:
    spec = replay.Replay("Q9-FLOOR", released=True)
    synthetic_campaign(tmp_path, spec, 2, ["pass"], ["pass"])
    row = replay.run_replay(spec, tmp_path, tmp_path / "out")
    assert (row["round"], row["result"]) == (2, "undecided through round 2")
    assert row["crossed_components"] == []
    output = tmp_path / "out/Q9-FLOOR/3.0.0"
    first, second = [replay.read_decision(output / f"round-{n:03}.json") for n in (1, 2)]
    assert second["previous_sha256"] == first["record_sha256"]
    assert all(not Path(item["path"]).is_absolute() for item in second["inputs"])


def test_partial_crossing_through_the_cap(tmp_path: Path) -> None:
    spec = replay.Replay("Q9-FLOOR")
    # Mean improvement is 4/5. Candidate pass rate is exactly the floor in every round.
    synthetic_campaign(tmp_path, spec, 80, ["fail"] * 5, ["pass"] * 4 + ["fail"])
    row = replay.run_replay(spec, tmp_path, tmp_path / "out")
    assert (row["round"], row["result"]) == (80, "INCONCLUSIVE at the cap")
    assert row["crossed_components"] == ["main PASS"]
    final = replay.read_decision(tmp_path / "out/Q9-FLOOR/round-080.json")
    assert any("main PASS" in replay.crossings(look) for look in final["history"][:-1])
    assert len(final["history"]) == 80


@pytest.mark.parametrize("released", [False, True])
def test_error_budget_stops_before_last_record(tmp_path: Path, released: bool) -> None:
    spec = replay.Replay("Q9-FLOOR", released=released)
    synthetic_campaign(tmp_path, spec, 3, ["pass"] * 5, ["error"] * 4 + ["pass"])
    row = replay.run_replay(spec, tmp_path, tmp_path / "out")
    assert (row["round"], row["result"]) == (2, "ERROR")
    assert row["errored_pairs"] == 8
    assert row["rule"]["max_errored_pairs"] == 4
    assert not list((tmp_path / "out").rglob("round-003.json"))

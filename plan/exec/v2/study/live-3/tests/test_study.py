import json
import signal
import subprocess
from pathlib import Path
from unittest.mock import Mock

import pytest
import run_study
from env_record import MODELS

ENTRY = {"label": "first", "model": MODELS[0], "kind": "CONTROL", "cap": 5}


@pytest.mark.parametrize(
    "bad",
    [
        None,
        {},
        [None],
        [ENTRY, ENTRY],
        [ENTRY, {**ENTRY, "label": "FIRST"}],
        [{**ENTRY, "extra": 1}],
        [{"label": "missing-fields"}],
        *[[{**ENTRY, "label": label}] for label in ("", "../escape", "x" * 41, "é", 1)],
        *[[{**ENTRY, "cap": cap}] for cap in (4, 61, True, 5.0, "5")],
        [{**ENTRY, "model": "unknown"}],
        [{**ENTRY, "kind": "mixed"}],
    ],
)
def test_invalid_schedule(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bad: object) -> None:
    harness = tmp_path / "harness"
    harness.mkdir()
    (harness / "caps.json").write_text(json.dumps(bad))
    popen = Mock()
    monkeypatch.setattr(run_study.subprocess, "Popen", popen)
    assert run_study.campaigns(tmp_path) == 3
    popen.assert_not_called()
    assert not (tmp_path / "campaigns").exists()


def test_unreadable_schedule(tmp_path: Path) -> None:
    path = tmp_path / "caps.json"
    with pytest.raises(FileNotFoundError):
        run_study.load_schedule(path)
    for data in ("{", '[{"label":"x","label":"y"}]'):
        path.write_text(data)
        with pytest.raises(ValueError):
            run_study.load_schedule(path)


def test_campaign_clock(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    harness = tmp_path / "harness"
    harness.mkdir()
    entries = [
        ENTRY,
        {**ENTRY, "label": "second", "kind": "MIXED", "cap": 60},
        {**ENTRY, "label": "later", "kind": "SUBTLE"},
    ]
    (harness / "caps.json").write_text(json.dumps(entries))
    first, second = Mock(returncode=0), Mock(returncode=-15, pid=1234)
    timeout = subprocess.TimeoutExpired("fixture", 0)
    second.wait.side_effect = [timeout, timeout, -15]
    popen, kill = Mock(side_effect=[first, second]), Mock()
    monkeypatch.setattr(run_study.subprocess, "Popen", popen)
    monkeypatch.setattr(run_study.os, "killpg", kill)
    monkeypatch.setattr(run_study.time, "monotonic", Mock(side_effect=[0, 0, 1, 1000, 1002, 36300]))
    assert run_study.campaigns(tmp_path) == 0
    assert [c.args[0][3::2] for c in popen.call_args_list] == [["CONTROL", "5"], ["MIXED", "60"]]
    first.wait.assert_called_once_with(timeout=35999)
    assert [c.kwargs for c in second.wait.call_args_list] == [
        {"timeout": 34998},
        {"timeout": 300},
        {},
    ]
    assert [c.args for c in kill.call_args_list] == [(1234, signal.SIGINT), (1234, signal.SIGTERM)]
    assert not (tmp_path / "campaigns" / "later").exists()
    assert "not started" in (tmp_path / "study-log.jsonl").read_text().splitlines()[-1]


@pytest.mark.parametrize("q9", ["admitted", "capability_miss", "invalid", "interrupted"])
def test_warmup_slots(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, q9: str) -> None:
    launches: list[str] = []

    def run(argv: list[str], env: dict[str, str]) -> subprocess.CompletedProcess[str]:
        slot = env["LIVE1_CAMPAIGN"].removeprefix("warmup-")
        assert "ARCI_CHANGE_ROUND" not in env and "ARCI_CHANGE_ARM" not in env
        if Path(argv[1]).name == "env_record.py":
            Path(argv[2]).touch()
        else:
            folder = tmp_path / "warmup" / slot
            assert (folder / "environment.json").exists()
            launches.append(slot)
            assert argv[argv.index("--arm") + 1] == "base"
            assert argv[argv.index("--model") + 1] == MODELS[run_study.SLOTS.index(slot)]
            admission = q9 if slot == "Q9" else "admitted"
            if admission == "interrupted":
                receipts = folder / "receipts"
                receipts.mkdir()
                prefix = f"warmup-{slot}-rwarmup-none-base-live1-"
                (receipts / f"{prefix}2001.json").write_text('{"grade":"pass"}')
                (receipts / f"{prefix}2002.json").write_text('{"state":"incomplete"}')
                return subprocess.CompletedProcess(argv, -2, "", "")
            outcomes = {
                "admitted": ["pass"] * 6 + ["fail"] * 2,
                "capability_miss": ["pass"] * 5 + ["fail"] * 3,
                "invalid": ["pass"] * 7 + ["error"],
            }[admission]
            (folder / "base.jsonl").write_text(
                "".join(json.dumps({"outcome": o}) + "\n" for o in outcomes)
            )
            (folder / "receipts").mkdir()
            (folder / "receipts" / f"warmup-{slot}-rwarmup-none-launch.json").write_text(
                json.dumps({"terminal_state": "complete", "warmup_admission": admission})
            )
        return subprocess.CompletedProcess(argv, 0, "", "")

    monkeypatch.setattr(run_study, "run", run)
    monkeypatch.setattr(run_study.time, "monotonic", Mock(side_effect=[0, 16, 20, 36, 40, 56]))
    assert run_study.warmup(tmp_path) == 0
    assert launches == (["G", "Q9"] if q9 == "admitted" else ["G", "Q9", "Q4"])
    summary = json.loads((tmp_path / "warmup.json").read_bytes())
    assert list(summary) == launches
    if q9 == "interrupted":
        assert summary["Q9"]["admission"] == "invalid"
        assert summary["Q9"]["pass"] == 1 and summary["Q9"]["seconds_per_task"] == 16
    else:
        assert summary["Q9"]["admission"] == q9
    assert summary["G"] == {
        "admission": "admitted",
        "model": MODELS[0],
        "seconds": 16,
        "seconds_per_task": 2,
        "pass": 6,
        "fail": 2,
        "error": 0,
    }

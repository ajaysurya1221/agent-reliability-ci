import hashlib
import json
import signal
import subprocess
from pathlib import Path
from unittest.mock import Mock

import pytest
import run_study
from campaign_config import load_schedule
from conftest import pin_stage
from env_record import MODELS

ENTRY = {
    "label": "first",
    "model": MODELS[0],
    "kind": "CONTROL",
    "cap": 5,
    "arci": "3.0.0",
    "tasks": "study",
    "options": [],
}


@pytest.mark.parametrize(
    "bad",
    [
        [],
        None,
        {},
        [None],
        [ENTRY, ENTRY],
        [ENTRY, {**ENTRY, "label": "FIRST"}],
        [{**ENTRY, "extra": 1}],
        [{"label": "missing-fields"}],
        *[[{**ENTRY, "label": label}] for label in ("", "../escape", "x" * 41, "é", 1)],
        *[[{**ENTRY, "cap": cap}] for cap in (4, 81, True, 5.0, "5")],
        [{**ENTRY, "model": "unknown"}],
        [{**ENTRY, "kind": "mixed"}],
    ],
)
def test_invalid_schedule(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bad: object) -> None:
    harness = tmp_path / "harness"
    harness.mkdir()
    (harness / "caps.json").write_text(json.dumps(bad))
    pin_stage(harness, monkeypatch)
    popen = Mock()
    monkeypatch.setattr(run_study.subprocess, "Popen", popen)
    assert run_study.campaigns(tmp_path) == 3
    popen.assert_not_called()
    assert not (tmp_path / "campaigns").exists()


def test_unreadable_schedule(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "caps.json"
    with pytest.raises(FileNotFoundError):
        load_schedule(path)
    for data in ("{", '[{"label":"x","label":"y"}]'):
        path.write_text(data)
        pin_stage(tmp_path, monkeypatch)
        with pytest.raises(ValueError):
            load_schedule(path)


def test_campaign_clock(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    harness = tmp_path / "harness"
    harness.mkdir()
    entries = [
        ENTRY,
        {**ENTRY, "label": "second", "kind": "MIXED", "cap": 60},
        {**ENTRY, "label": "later", "kind": "PLANTED"},
    ]
    (harness / "caps.json").write_text(json.dumps(entries))
    pin_stage(harness, monkeypatch)
    first, second = Mock(returncode=0), Mock(returncode=-15, pid=1234)
    timeout = subprocess.TimeoutExpired("fixture", 0)
    second.wait.side_effect = [timeout, timeout, -15]
    popen, kill = Mock(side_effect=[first, second]), Mock()
    monkeypatch.setattr(run_study.subprocess, "Popen", popen)
    monkeypatch.setattr(run_study.os, "killpg", kill)
    monkeypatch.setattr(run_study.time, "monotonic", Mock(side_effect=[0, 0, 1, 1000, 1002, 36300]))
    assert run_study.campaigns(tmp_path) == 0
    assert [c.args[0][3:6:2] for c in popen.call_args_list] == [["CONTROL", "5"], ["MIXED", "60"]]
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
    (tmp_path / "harness").mkdir()
    pin_stage(tmp_path / "harness", monkeypatch)
    launches: list[str] = []

    def run(argv: list[str], env: dict[str, str]) -> subprocess.CompletedProcess[str]:
        slot = env["LIVE2_CAMPAIGN"].removeprefix("warmup-")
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


@pytest.mark.parametrize(
    "updates",
    [
        {"options": ["--floor=1/2"]},
        {"arci": "other"},
        {"tasks": "all"},
        {"arci": "rc", "options": "--cluster=round"},
        {"arci": "rc", "options": [1]},
        {"arci": "rc", "options": ["--quiet=yes"]},
        {"arci": "rc", "options": ["--floor", "0.8"]},
        {"arci": "rc", "options": ["--floor=1/0"]},
        {"arci": "rc", "options": ["--floor=0"]},
        {"arci": "rc", "options": ["--critical-margin=1/4"]},
        {"arci": "rc", "options": ["--critical=live1-1001", "--critical-margin=1"]},
        {"arci": "rc", "options": ["--floor=.8 --cluster=round"]},
        {"arci": "rc", "options": ["--cluster=none"]},
        {"arci": "rc", "options": ["--critical=live1-2001"]},
        {"arci": "rc", "tasks": "warmup", "options": ["--critical=live1-1001"]},
        {"kind": "SUBTLE"},
    ],
)
def test_invalid_later_entry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, updates: dict[str, object]
) -> None:
    harness = tmp_path / "harness"
    harness.mkdir()
    wheel = tmp_path / "test.whl"
    wheel.touch()
    monkeypatch.setenv("LIVE2_RC_WHEEL", str(wheel))
    (harness / "caps.json").write_text(json.dumps([ENTRY, {**ENTRY, "label": "second", **updates}]))
    pin_stage(harness, monkeypatch, wheel)
    popen = Mock()
    monkeypatch.setattr(run_study.subprocess, "Popen", popen)
    assert run_study.campaigns(tmp_path) == 3
    popen.assert_not_called()
    assert not (tmp_path / "campaigns").exists()


@pytest.mark.parametrize("field", ["arci", "tasks", "options"])
def test_missing_field(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, field: str) -> None:
    path = tmp_path / "caps.json"
    path.write_text(json.dumps([{k: v for k, v in ENTRY.items() if k != field}]))
    pin_stage(tmp_path, monkeypatch)
    with pytest.raises(ValueError):
        load_schedule(path)


@pytest.mark.parametrize("problem", ["outside", "symlink", "wrong hash", "relative", "missing"])
def test_bad_rc_wheel(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, problem: str) -> None:
    root = tmp_path / "study"
    harness = root / "harness"
    harness.mkdir(parents=True)
    wheel = (tmp_path if problem == "outside" else root) / "test.whl"
    if problem == "symlink":
        (tmp_path / "outside.whl").touch()
        wheel.symlink_to(tmp_path / "outside.whl")
    elif problem != "missing":
        wheel.touch()
    monkeypatch.setenv("LIVE2_RC_WHEEL", wheel.name if problem == "relative" else str(wheel))
    (harness / "caps.json").write_text(json.dumps([ENTRY, {**ENTRY, "label": "rc", "arci": "rc"}]))
    pin_stage(harness, monkeypatch)
    path = harness / "expected.json"
    expected = json.loads(path.read_bytes())
    expected["rc_wheel_sha256"] = "0" * 64
    path.write_text(json.dumps(expected))
    monkeypatch.setenv("LIVE2_EXPECTED_SHA256", hashlib.sha256(path.read_bytes()).hexdigest())
    popen = Mock()
    monkeypatch.setattr(run_study.subprocess, "Popen", popen)
    assert run_study.campaigns(root) == 3
    popen.assert_not_called()


def test_rc_replicate_folders(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    harness = tmp_path / "harness"
    harness.mkdir()
    wheel = tmp_path / "rc.whl"
    wheel.touch()
    monkeypatch.setenv("LIVE2_RC_WHEEL", str(wheel))
    labels = [f"Q4-NULL-{n:02d}" for n in range(1, 13)]
    options = ["--critical-margin=0", "--critical=live1-2001", "--floor=3/4"]
    entries = [
        {
            **ENTRY,
            "label": label,
            "model": MODELS[2],
            "tasks": "warmup",
            "arci": "rc",
            "options": options,
        }
        for label in labels
    ]
    (harness / "caps.json").write_text(json.dumps(entries))
    pin_stage(harness, monkeypatch, wheel)
    popen = Mock(return_value=Mock(returncode=0))
    monkeypatch.setattr(run_study.subprocess, "Popen", popen)
    assert run_study.campaigns(tmp_path) == 0
    assert sorted(p.name for p in (tmp_path / "campaigns").iterdir()) == labels
    for call, label in zip(popen.call_args_list, labels, strict=True):
        assert call.args[0][4:] == [
            str(tmp_path / "campaigns" / label),
            "5",
            "rc",
            "warmup",
            *options,
        ]
        assert call.kwargs["env"]["LIVE2_CAMPAIGN"] == label


@pytest.mark.parametrize(
    ("problem", "message"),
    [
        ("empty", "empty campaign schedule"),
        ("missing pin", "rc_wheel_sha256"),
        ("changed file", "README.md"),
        ("changed schedule", "caps.json"),
        ("missing file", "registered.py"),
    ],
)
def test_driver_refuses_before_first_launch(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    problem: str,
    message: str,
) -> None:
    harness = tmp_path / "harness"
    harness.mkdir()
    entries = [ENTRY, {**ENTRY, "label": "second", "arci": "rc"}]
    caps = harness / "caps.json"
    caps.write_text(json.dumps([] if problem == "empty" else entries))
    wheel = tmp_path / "candidate.whl"
    wheel.touch()
    monkeypatch.setenv("LIVE2_RC_WHEEL", str(wheel))
    (harness / "registered.py").touch()
    pin_stage(harness, monkeypatch, None if problem == "missing pin" else wheel)
    if problem == "changed file":
        (harness / "README.md").write_text("drift")
    if problem == "changed schedule":
        caps.write_text(caps.read_text() + "\n")
    if problem == "missing file":
        (harness / "registered.py").unlink()
    launch = Mock()
    monkeypatch.setattr(run_study.subprocess, "Popen", launch)
    assert run_study.campaigns(tmp_path) == 3
    assert message in capsys.readouterr().err
    launch.assert_not_called()
    assert not (tmp_path / "campaigns").exists()


@pytest.mark.parametrize("pin", [None, "A" * 64, "f" * 63, "0" * 64, "original"])
def test_external_pin_precedes_launch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pin: str | None
):
    harness = tmp_path / "harness"
    harness.mkdir()
    caps = harness / "caps.json"
    caps.write_text(json.dumps([ENTRY]))
    pin_stage(harness, monkeypatch)
    registered = hashlib.sha256((harness / "expected.json").read_bytes()).hexdigest()
    caps.write_text(json.dumps([{**ENTRY, "cap": 11}]))
    pin_stage(harness, monkeypatch)
    if pin is None:
        monkeypatch.delenv("LIVE2_EXPECTED_SHA256")
    else:
        monkeypatch.setenv("LIVE2_EXPECTED_SHA256", registered if pin == "original" else pin)
    assert run_study.campaigns(tmp_path) == 3
    assert not (tmp_path / "campaigns").exists()

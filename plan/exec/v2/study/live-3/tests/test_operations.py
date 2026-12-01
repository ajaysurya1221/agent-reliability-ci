import base64
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import env_record as environment
import pytest
from conftest import Reply, server
from env_record import MODELS
from env_record import main as env_record
from privacy_scan import main as scan

HARNESS = Path(__file__).resolve().parents[1]


def test_environment_metadata(tmp_path: Path) -> None:
    out = tmp_path / "environment.json"
    digests = dict(zip(MODELS, ("a" * 64, "b" * 64, "c" * 64), strict=True))
    tags = [{"name": name, "digest": digest} for name, digest in digests.items()]
    replies = [Reply(b'{"version":"test"}'), Reply(json.dumps({"models": tags}).encode())]
    with server(replies, get_paths=("/api/version", "/api/tags")) as (host, wire):
        # The fake server's version and digests differ from the registered ones: preflight
        # writes the record and refuses with status 3.
        assert env_record([str(out), "--host", host]) == 3
        assert len(wire) == 2
    record = json.loads(out.read_bytes())
    assert record["server_version"] == "test" and record["models"] == digests
    assert record["utc"].endswith("+00:00") and record["interpreter"] == sys.version.split()[0]
    files = set(
        (
            *HARNESS.glob("*.py"),
            *HARNESS.glob("*.sh"),
            HARNESS / "README.md",
            HARNESS / "tasks.json",
            *HARNESS.glob("caps.json"),
            *(HARNESS / "tests").glob("*.py"),
        )
    )
    assert record["harness_sha256"] == {
        str(p.relative_to(HARNESS)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files
    }


@pytest.mark.parametrize(
    ("schedule", "registered", "status"),
    [(None, True, 0), ("[]", False, 0), ("[]", True, 0), ("[ ]", True, 3)],
)
def test_optional_schedule_hash(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    schedule: str | None,
    registered: bool,
    status: int,
) -> None:
    # Stage an independent registration and script metadata responses in memory.
    monkeypatch.setattr(environment, "__file__", str(tmp_path / "env_record.py"))
    (tmp_path / "tasks.json").write_text("[]")
    (tmp_path / "README.md").write_text("fixture")
    hashes = environment.harness_hashes(tmp_path)
    if registered:
        hashes["caps.json"] = hashlib.sha256(b"[]").hexdigest()
    if schedule is not None:
        (tmp_path / "caps.json").write_text(schedule)
    models = dict.fromkeys(MODELS, "a" * 64)
    expected = {
        "interpreter": sys.version.split()[0],
        "server_version": "fixture",
        "models": models,
        "harness_sha256": hashes,
    }
    (tmp_path / "expected.json").write_text(json.dumps(expected))
    replies = [
        Reply(b'{"version":"fixture"}'),
        Reply(
            json.dumps({"models": [{"name": k, "digest": v} for k, v in models.items()]}).encode()
        ),
    ]
    out = tmp_path / "environment.json"
    with server(replies, get_paths=("/api/version", "/api/tags")) as (host, _):
        assert env_record([str(out), "--host", host]) == status
    actual = json.loads(out.read_bytes())["harness_sha256"]
    assert ("caps.json" in actual) == (schedule is not None)
    if schedule is not None:
        assert actual["caps.json"] == hashlib.sha256(schedule.encode()).hexdigest()


@pytest.mark.parametrize(
    "marker", [b"/" + b"Users/", b"-" + b"Users-", b"/" + b"home/", b"reader" + b"@example.test"]
)
@pytest.mark.parametrize("channel", ["raw", "request_b64", "response_b64", "zip"])
def test_privacy(tmp_path: Path, marker: bytes, channel: str) -> None:
    assert scan([str(tmp_path)]) == 0
    if channel == "raw":
        (tmp_path / "logs").write_bytes(marker)
    elif channel == "zip":
        with zipfile.ZipFile(tmp_path / "evidence.zip", "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("logs", marker)
    else:
        data = {"exchanges": [{channel: base64.b64encode(marker).decode()}]}
        (tmp_path / "receipt.json").write_text(json.dumps(data))
    assert scan([str(tmp_path)]) == 1


def test_bytecode(tmp_path: Path) -> None:
    (tmp_path / "module.pyc").touch()
    assert scan([str(tmp_path)]) == 1


@pytest.mark.parametrize(
    ("kind", "candidate"), [("CONTROL", "base"), ("SUBTLE", "subtle"), ("MIXED", "mixed")]
)
def test_wrapper(tmp_path: Path, kind: str, candidate: str) -> None:
    root = tmp_path / "neutral root"
    root.mkdir()
    wrapper = root / "run-campaign.sh"
    shutil.copy2(HARNESS / wrapper.name, wrapper)
    # Stand-ins keep the wrapper test offline and expose exactly what it launched.
    python = root / "python"
    python.write_text("#!/bin/sh\nexec " + shlex.quote(sys.executable) + ' "$@"\n')
    python.chmod(0o755)
    (root / "env_record.py").write_text(
        "import sys\nfrom pathlib import Path\np=Path(sys.argv[1])\n"
        "p.parent.mkdir(parents=True,exist_ok=True)\np.write_text('recorded')\n"
    )
    fake = root / "uvx"
    fake.write_text(
        "#!/bin/sh\n"
        '[ "$PYTHONDONTWRITEBYTECODE" = 1 ] && [ "$LIVE1_CAMPAIGN" = fixture ] || exit 99\n'
        'printf "%s\\n" "$@"\nexit "$TEST_STATUS"\n'
    )
    fake.chmod(0o755)
    out = root / "evidence"
    env = dict(
        os.environ,
        PYTHON=str(python),
        LIVE1_ROOT=str(root),
        LIVE1_CAMPAIGN="fixture",
        PATH=f"{root}:{os.environ['PATH']}",
        TEST_STATUS="0",
    )
    args = ["sh", str(wrapper), "fixture-model", kind, str(out), "60"]
    for status in (0, 1, 2, 3):
        result = subprocess.run(
            args,
            env={**env, "TEST_STATUS": str(status)},
            capture_output=True,
            text=True,
            check=True,
        )
        lines = result.stdout.splitlines()
        assert lines[-1] == str(status)
        assert lines[:8] == [
            "--offline",
            "--python",
            "3.14",
            "--from",
            "agent-reliability-ci==3.0.0",
            "arci",
            "check-change",
            "--format",
        ]
        assert lines[8] == "jsonl" and lines[9:11] == ["--margin", "1/20"] and "--alpha" not in lines
        assert lines[lines.index("--max-rounds") + 1] == "60"
        assert lines[lines.index("--timeout-seconds") + 1] == "7200"
        for flag, arm in (("--baseline", "base"), ("--candidate", candidate)):
            command = shlex.split(lines[lines.index(flag) + 1])
            assert command[0] == str(python) and command[command.index("--arm") + 1] == arm
            assert "--campaign=fixture" in command
        assert (out / "environment.json").read_text() == "recorded"
    for overrides in (
        {"PYTHON": "python"},
        {"LIVE1_ROOT": "."},
        {"LIVE1_ROOT": str(out)},
        {"LIVE1_CAMPAIGN": "bad/label"},
        {"LIVE1_ROOT": str(root / "home" / "user")},
    ):
        assert subprocess.run(args, env={**env, **overrides}, capture_output=True).returncode
    (out / "receipts").symlink_to(tmp_path, target_is_directory=True)
    assert subprocess.run(args, env=env, capture_output=True).returncode
    assert subprocess.run([*args[:-2], str(tmp_path), "5"], env=env, capture_output=True).returncode

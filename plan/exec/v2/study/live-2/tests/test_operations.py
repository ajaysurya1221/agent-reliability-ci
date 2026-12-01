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
from conftest import Reply, pin_stage, server
from env_record import MODELS
from env_record import main as env_record
from privacy_scan import main as scan

HARNESS = Path(__file__).resolve().parents[1]


def test_environment_metadata(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    out = tmp_path / "environment.json"
    digests = dict(zip(MODELS, ("a" * 64, "b" * 64, "c" * 64), strict=True))
    tags = [{"name": name, "digest": digest} for name, digest in digests.items()]
    replies = [Reply(b'{"version":"test"}'), Reply(json.dumps({"models": tags}).encode())]
    staged = tmp_path / "harness"
    staged.mkdir()
    for file in [
        *HARNESS.glob("*.py"),
        *HARNESS.glob("*.sh"),
        *HARNESS.glob("caps.json"),
        HARNESS / "tasks.json",
        HARNESS / "README.md",
    ]:
        shutil.copy2(file, staged)
    shutil.copytree(HARNESS / "tests", staged / "tests")
    monkeypatch.setattr(environment, "__file__", str(staged / "env_record.py"))
    expected = {
        "interpreter": sys.version.split()[0],
        "server_version": "registered",
        "models": dict.fromkeys(MODELS, "f" * 64),
        "harness_sha256": {},
    }
    (staged / "expected.json").write_text(json.dumps(expected))
    monkeypatch.setenv(
        "LIVE2_EXPECTED_SHA256", hashlib.sha256((staged / "expected.json").read_bytes()).hexdigest()
    )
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
    [(None, True, 3), ("[]", False, 3), ("[]", True, 0), ("[ ]", True, 3)],
)
def test_registered_schedule_hash(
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
    monkeypatch.setenv(
        "LIVE2_EXPECTED_SHA256",
        hashlib.sha256((tmp_path / "expected.json").read_bytes()).hexdigest(),
    )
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
    ("kind", "candidate"), [("CONTROL", "base"), ("PLANTED", "planted"), ("MIXED", "mixed")]
)
def test_wrapper(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str, candidate: str
) -> None:
    root = tmp_path / "neutral root"
    root.mkdir()
    wrapper = root / "run-campaign.sh"
    for name in (wrapper.name, "campaign_config.py", "tasks.py", "tasks.json", "world.py"):
        shutil.copy2(HARNESS / name, root / name)
    wheel = root / "candidate release.whl"
    wheel.write_bytes(b"RC fixture")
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
        '[ "$PYTHONDONTWRITEBYTECODE" = 1 ] && [ "$LIVE2_CAMPAIGN" = fixture ] || exit 99\n'
        'printf "%s\\n" "$@"\nexit "$TEST_STATUS"\n'
    )
    fake.chmod(0o755)
    out = root / "campaigns" / "fixture"
    env = dict(
        os.environ,
        PYTHON=str(python),
        LIVE2_ROOT=str(root),
        LIVE2_RC_WHEEL=str(wheel),
        LIVE2_CAMPAIGN="fixture",
        PATH=f"{root}:{os.environ['PATH']}",
        TEST_STATUS="0",
    )
    rc = kind == "PLANTED"
    tasks = "warmup" if rc else "study"
    options = (
        [
            "--critical=live1-2003",
            "--floor=.72",
            "--critical-margin=1/10",
            "--critical=live1-2001",
            "--cluster=round",
        ]
        if rc
        else []
    )
    args = [
        "sh",
        str(wrapper),
        MODELS[0],
        kind,
        str(out),
        "60",
        "rc" if rc else "3.0.0",
        tasks,
        *options,
    ]
    caps = root / "caps.json"
    row = dict(
        label="fixture",
        model=MODELS[0],
        kind=kind,
        cap=60,
        arci=args[6],
        tasks=tasks,
        options=options,
    )
    caps.write_text(json.dumps([row]))
    pin_stage(root, monkeypatch, wheel)
    env["LIVE2_EXPECTED_SHA256"] = os.environ["LIVE2_EXPECTED_SHA256"]
    if rc:
        for position, replacement in (
            (2, MODELS[1]),
            (3, "CONTROL"),
            (5, "61"),
            (6, "3.0.0"),
            (7, "study"),
            (8, "--critical=live1-2002"),
        ):
            other = args.copy()
            other[position] = replacement
            result = subprocess.run(other, env=env, capture_output=True, text=True)
            assert result.returncode and "wrapper arguments differ" in result.stderr
        for other in ([*args[:8], *reversed(options)], args[:-1], [*args, "--floor=.3"]):
            result = subprocess.run(other, env=env, capture_output=True, text=True)
            assert result.returncode and "wrapper arguments differ" in result.stderr
        result = subprocess.run(
            args, env={**env, "LIVE2_CAMPAIGN": "unknown"}, capture_output=True, text=True
        )
        assert result.returncode and "registered campaign directory" in result.stderr
        raw = caps.read_bytes()
        caps.write_bytes(raw + b" ")
        result = subprocess.run(args, env=env, capture_output=True, text=True)
        assert result.returncode and "caps.json SHA-256" in result.stderr
        assert not out.exists()
        caps.write_bytes(raw)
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
            str(wheel) if rc else "agent-reliability-ci==3.0.0",
            "arci",
            "check-change",
            "--format",
        ]
        assert lines[8] == "jsonl" and "--margin" not in lines and "--alpha" not in lines
        assert lines[lines.index("--max-rounds") + 1] == "60"
        assert lines[lines.index("--timeout-seconds") + 1] == "7200"
        assert lines[lines.index("--out-dir") + 2 : -1] == options
        for flag, arm in (("--baseline", "base"), ("--candidate", candidate)):
            command = shlex.split(lines[lines.index(flag) + 1])
            assert command[0] == str(python) and command[command.index("--arm") + 1] == arm
            assert "--campaign=fixture" in command
            assert command[command.index("--tasks") + 1] == tasks
        assert (out / "environment.json").read_text() == "recorded"
        assert json.loads((out / "command.json").read_bytes()) == lines[6:-1]
        (out / "command.json").unlink()
    for wrong in (root / "evidence", root / "campaigns" / "another-label"):
        result = subprocess.run([*args[:4], str(wrong), *args[5:]], env=env, capture_output=True)
        assert result.returncode and b"registered campaign directory" in result.stderr
    for overrides in (
        {"PYTHON": "python"},
        {"LIVE2_EXPECTED_SHA256": ""},
        {"LIVE2_EXPECTED_SHA256": "0" * 64},
        {"LIVE2_ROOT": "."},
        {"LIVE2_ROOT": str(out)},
        {"LIVE2_CAMPAIGN": "bad/label"},
        {"LIVE2_ROOT": str(root / "home" / "user")},
    ):
        assert subprocess.run(args, env={**env, **overrides}, capture_output=True).returncode
    (out / "receipts").symlink_to(tmp_path, target_is_directory=True)
    assert subprocess.run(args, env=env, capture_output=True).returncode
    assert subprocess.run(
        [*args[:4], str(tmp_path), *args[5:]], env=env, capture_output=True
    ).returncode


@pytest.mark.parametrize("pin", [None, "matching", "wrong"])
def test_rc_preflight_digest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pin: str | None
) -> None:
    harness = tmp_path / "harness"
    harness.mkdir()
    monkeypatch.setattr(environment, "__file__", str(harness / "env_record.py"))
    for file in ("tasks.json", "README.md"):
        (harness / file).touch()
    (harness / "caps.json").write_text("[]")
    wheel = tmp_path / "candidate.whl"
    wheel.write_bytes(b"candidate")
    digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
    monkeypatch.setenv("LIVE2_ROOT", str(tmp_path))
    monkeypatch.setenv("LIVE2_RC_WHEEL", str(wheel))
    models = dict.fromkeys(MODELS, "1" * 64)
    expected = {
        "interpreter": sys.version.split()[0],
        "server_version": "registered",
        "models": models,
        "harness_sha256": environment.harness_hashes(harness),
    }
    if pin is not None:
        expected["rc_wheel_sha256"] = digest if pin == "matching" else "0" * 64
    (harness / "expected.json").write_text(json.dumps(expected))
    monkeypatch.setenv(
        "LIVE2_EXPECTED_SHA256",
        hashlib.sha256((harness / "expected.json").read_bytes()).hexdigest(),
    )
    out = tmp_path / "env.json"
    replies = [
        Reply(b'{"version":"registered"}'),
        Reply(
            json.dumps({"models": [{"name": k, "digest": v} for k, v in models.items()]}).encode()
        ),
    ]
    with server(replies, get_paths=("/api/version", "/api/tags")) as (host, _):
        assert env_record([str(out), "--arci", "rc", "--host", host]) == (
            0 if pin == "matching" else 3
        )
    assert json.loads(out.read_bytes())["rc_wheel_sha256"] == digest


def test_standalone_rule_reader(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from campaign_config import RELEASE
    from recount import read_rule

    # The standalone interpreter uses PyYAML from ARCI's offline environment.
    # Substitute this test venv for the package launcher and execute the decoder.
    launcher = tmp_path / "uvx"
    launcher.write_text(
        "#!/bin/sh\n"
        '[ "$1" = --offline ] && [ "$2" = --python ] && [ "$3" = 3.14 ] && '
        f'[ "$4" = --from ] && [ "$5" = {shlex.quote(RELEASE)} ] && '
        '[ "$6" = python ] || exit 4\n'
        f'shift 6\nexec {shlex.quote(sys.executable)} "$@"\n'
    )
    launcher.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ["PATH"])
    monkeypatch.setitem(sys.modules, "yaml", None)
    path = tmp_path / "rule.yaml"
    path.write_text("schema_version: arci-outcomes/1\ntasks:\n- live1-1001\nmax_rounds: 30\n")
    assert read_rule(path, RELEASE) == {
        "schema_version": "arci-outcomes/1",
        "tasks": ["live1-1001"],
        "max_rounds": 30,
    }
    path.write_text("tasks: [")
    with pytest.raises(ValueError, match=r"could not read rule\.yaml"):
        read_rule(path, RELEASE)

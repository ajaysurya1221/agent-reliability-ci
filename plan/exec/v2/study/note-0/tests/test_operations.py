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

import pytest
from conftest import Reply, server
from env_record import MODELS
from env_record import main as env_record
from privacy_scan import main as scan

HARNESS = Path(__file__).resolve().parents[1]


def test_environment_metadata(tmp_path: Path) -> None:
    out = tmp_path / "environment.json"
    digests = dict(zip(MODELS, ("a" * 64, "b" * 64), strict=True))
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
            *(HARNESS / "tests").glob("*.py"),
        )
    )
    assert record["harness_sha256"] == {
        str(p.relative_to(HARNESS)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files
    }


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


def test_wrapper(tmp_path: Path) -> None:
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
        '[ "$PYTHONDONTWRITEBYTECODE" = 1 ] && [ "$NOTE0_CAMPAIGN" = fixture ] || exit 99\n'
        'printf "%s\\n" "$@"\nexit "$TEST_STATUS"\n'
    )
    fake.chmod(0o755)
    out = root / "evidence"
    env = dict(
        os.environ,
        PYTHON=str(python),
        NOTE0_ROOT=str(root),
        NOTE0_CAMPAIGN="fixture",
        PATH=f"{root}:{os.environ['PATH']}",
        TEST_STATUS="0",
    )
    args = [str(wrapper), "fixture-model", "NOTE", str(out), "5"]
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
        for flag, arm in (("--baseline", "keep"), ("--candidate", "drop")):
            command = shlex.split(lines[lines.index(flag) + 1])
            assert command[0] == str(python) and command[command.index("--arm") + 1] == arm
            assert "--campaign=fixture" in command
        assert (out / "environment.json").read_text() == "recorded"
    for overrides in (
        {"PYTHON": "python"},
        {"NOTE0_ROOT": "."},
        {"NOTE0_ROOT": str(out)},
        {"NOTE0_CAMPAIGN": "bad/label"},
        {"NOTE0_ROOT": str(root / "home" / "user")},
    ):
        assert subprocess.run(args, env={**env, **overrides}, capture_output=True).returncode
    (out / "receipts").symlink_to(tmp_path, target_is_directory=True)
    assert subprocess.run(args, env=env, capture_output=True).returncode
    assert subprocess.run([*args[:3], str(tmp_path), "5"], env=env, capture_output=True).returncode

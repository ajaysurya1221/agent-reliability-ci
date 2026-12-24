"""Replay registrations that include ARCI's literal 3.10.0 package initializer."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
INIT = Path("src/arci/__init__.py")
REGISTERED = "f543f84a05a2b6c8d5efbd2c79c2231b5792b1d8caceb82c7efc1a394f09b9e9"
# One inventory drives BOTH pytest invocations. These tests read historical source bytes.
HISTORICAL = (
    "tests/unit/combined/test_replication.py",
    "tests/unit/frontier/test_pilot.py",
    "tests/unit/next_choice/test_combined_qualification.py",
    "tests/unit/next_choice/test_research_replay.py",
    "tests/unit/slack_selection/test_slack_evidence.py",
    "tests/unit/slack_selection/test_slack_replay.py",
    "tests/unit/v4/test_pilot.py",
)


def historical_bytes(path: Path) -> bytes:
    """Refuse any difference beyond the approved version literal and CRLF."""
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing or redirected package initializer")
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    current = b'__version__ = "3.12.0"'
    old = raw.replace(current, b'__version__ = "3.10.0"')
    if raw.count(current) != 1 or sha256(old).hexdigest() != REGISTERED:
        raise ValueError("unexpected package initializer")
    return old


def stage(target: Path) -> None:
    """Copy the actual tree including extra study inputs. Never edit the worktree."""
    target = target.resolve()
    if target.is_relative_to(ROOT):
        raise ValueError("choose a new directory outside the checkout")
    old = historical_bytes(ROOT / INIT)
    target.mkdir()
    # Include unexpected study files so the original inventory checks still see them.
    for folder in ("bench", "src", "tests", "research", "examples"):
        shutil.copytree(
            ROOT / folder,
            target / folder,
            symlinks=True,
            ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", "node_modules", ".venv"),
        )
    for name in ("pyproject.toml", "FROZEN.sha256", "uv.lock", "README.md", "action.yml"):
        shutil.copyfile(ROOT / name, target / name)
    init = target / INIT
    if init.resolve() != init.absolute() or historical_bytes(init) != old:
        raise ValueError("changed replay path")
    init.write_bytes(old)
    # The publication checks walk HEAD back to the original registration. Keep
    # the actual commit and shallow boundaries, with no branch refs or remotes.
    # The historical initializer stays a visible local change to the temporary view.
    objects = subprocess.check_output(
        ["git", "rev-parse", "--path-format=absolute", "--git-path", "objects"], cwd=ROOT
    ).rstrip(b"\r\n")
    if b"\n" in objects or b"\r" in objects:
        raise ValueError("invalid object directory")
    clean = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    subprocess.run(["git", "init", "--quiet"], cwd=target, check=True, env=clean)
    (target / ".git/objects/info/alternates").write_bytes(objects + b"\n")
    head = subprocess.check_output(["git", "rev-parse", "--verify", "HEAD^{commit}"], cwd=ROOT)
    shallow = subprocess.check_output(
        ["git", "rev-parse", "--path-format=absolute", "--git-path", "shallow"], cwd=ROOT
    )
    boundary = Path(os.fsdecode(shallow.rstrip(b"\r\n")))
    if boundary.is_file():
        shutil.copyfile(boundary, target / ".git/shallow")
    subprocess.run(
        ["git", "update-ref", "--no-deref", "HEAD", head.decode("ascii").strip()],
        cwd=target,
        env=clean,
        check=True,
    )
    if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=target, env=clean) != head:
        raise ValueError("historical publication head differs")
    print(f"Historical source view, 3.10.0 initializer SHA-256 {REGISTERED}", flush=True)


def suite() -> None:
    """Run historical tests on their registered sources, every other test on the release."""
    test = [sys.executable, "-B", "-m", "pytest", "-p", "no:cacheprovider"]
    with TemporaryDirectory(prefix="arci-history-") as tmp:
        view = Path(tmp) / "registered"
        stage(view)
        env = os.environ.copy()
        env["PYTHONPATH"] = os.pathsep.join(
            ("src", ".", *env.get("PYTHONPATH", "").split(os.pathsep))
        )
        # Keep the two pytest stores distinct. Use normal pytest temp handling here.
        env.pop("PYTEST_ADDOPTS", None)
        subprocess.run([*test, *HISTORICAL], cwd=view, env=env, check=True)
    print("Running the rest of the suite on the release checkout", flush=True)
    subprocess.run([*test, *(f"--ignore={p}" for p in HISTORICAL)], cwd=ROOT, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--stage", type=Path)
    mode.add_argument("--suite", action="store_true")
    args = parser.parse_args()
    if args.suite:
        suite()
    else:
        stage(args.stage)


if __name__ == "__main__":
    main()

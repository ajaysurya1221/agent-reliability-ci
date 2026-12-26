"""A small agent repository for the tests of check-change --against (record 0047)."""

from __future__ import annotations

import hashlib
import json
import os
import shlex
import subprocess
import sys
import venv
from collections.abc import Mapping
from pathlib import Path

import pytest

from arci.change_manifest import verify_manifest
from arci.cli import main

TASKS = 20
GOOD = "0\n"  # the numbers that the agent gets wrong
WORSE = "0 1 2 3 4 5 6 7 8\n"
CORE = """\
from pathlib import Path

PROMPT = Path(__file__).resolve().parents[2] / "prompts" / "system.txt"


def answer(n):
    return n not in map(int, PROMPT.read_text().split())
"""
# The test command. It writes one row for each task, like any test runner.
CHECK = f"""\
import os
import sys

sys.path.append("src")  # last, so that an installed package wins, as in real projects
from shop.core import answer

rows = "".join(
    f"answer[{{n}}],{{'pass' if answer(n) else 'fail'}}\\n" for n in range(1, {TASKS} + 1)
)
with open(sys.argv[1], "x", encoding="utf-8", newline="") as out:
    out.write("task_id,outcome\\n" + rows)
"""
FILES = {
    "src/shop/__init__.py": "",
    "src/shop/core.py": CORE,
    "prompts/system.txt": GOOD,
    "check.py": CHECK,
    "pyproject.toml": '[project]\nname = "shop"\nversion = "1"\n',
    "README.md": "An agent.\n",
    ".gitignore": ".env\n.venv/\ndata/\n",
}


class Repo:
    """A repository on a branch that left main after its first commit."""

    def __init__(self, path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.path = path
        self.temp = path.parent / f"{path.name}-temp"
        self.temp.mkdir()
        for name in [n for n in os.environ if n.startswith("GIT_")]:
            monkeypatch.delenv(name)
        # CI sets the last one, with a --basetemp above the copies. pytest refuses that.
        for name in ("PYTHONPATH", "PYTHONDONTWRITEBYTECODE", "VIRTUAL_ENV", "PYTEST_ADDOPTS"):
            monkeypatch.delenv(name, raising=False)
        for name in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM"):
            monkeypatch.setenv(name, os.devnull)
        for name in ("TMPDIR", "TMP", "TEMP"):
            monkeypatch.setenv(name, str(self.temp))
        monkeypatch.setattr("tempfile.tempdir", str(self.temp))
        self.monkeypatch = monkeypatch
        path.mkdir()
        self.git("init", "-q", "-b", "main", ".")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "core.autocrlf", "false")
        self.git("config", "maintenance.auto", "false")  # it would write while a test looks
        self.write(FILES)
        self.commit("First version")
        self.git("checkout", "-q", "-b", "feature")
        monkeypatch.chdir(path)

    def git(self, *args: str) -> str:
        done = subprocess.run(["git", *args], cwd=self.path, capture_output=True, check=True)
        return done.stdout.decode()

    def write(self, files: Mapping[str, str]) -> None:
        for name, text in files.items():
            path = self.path / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")

    def commit(self, message: str) -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD").strip()

    def state(self) -> dict[str, str]:
        """Every file below the repository, also Git's own, with its content."""
        return {
            path.relative_to(self.path).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(self.path.rglob("*"))
            if path.is_file() and not path.is_symlink()
        }

    def python(self, search: str) -> str:
        """A virtual environment in the repository, with an editable install of search."""
        venv.create(self.path / ".venv", with_pip=False, symlinks=os.name != "nt")
        library = next((self.path / ".venv").glob("[Ll]ib*/**/site-packages"))
        (library / "_editable.pth").write_text(search + "\n", encoding="utf-8")
        return ".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python"


def run(root: Path, *options: str, command: str | None = None) -> int:
    if command is None:
        command = shlex.join([sys.executable, "check.py", "{out}"])
    arguments = ["check-change", "--against", "main", "--command", command]
    if "--format" not in options:
        arguments += ["--format", "csv"]
    if "--max-rounds" not in options:
        arguments += ["--max-rounds", "12"]
    return main([*arguments, "--out-dir", str(root), *options])


def record(root: Path, name: str) -> dict[str, object]:
    return json.loads((root / name).read_bytes())


def report(root: Path, capsys: pytest.CaptureFixture[str]) -> str:
    """Verify the stored campaign and return its report."""
    verify_manifest(root)
    capsys.readouterr()
    main(["change-report", str(root)])
    shown = capsys.readouterr()
    assert not shown.err
    return shown.out

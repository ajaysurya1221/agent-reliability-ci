"""Only the installed CLI and files it produces cross the test boundary."""

import hashlib
import json
import os
import shlex
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
CLI = ROOT / ".venv/bin/arci"
PYTHON = ROOT / ".venv/bin/python"
SCRIPT = Path(__file__).with_name("suite.py").resolve()
TOKEN = "sk-test-FAKE35-canary-7f53"
HOME_PATH = "/home/blind-canary/confidential"
CI = {
    "GITHUB_ACTIONS": "true",
    "GITHUB_REPOSITORY": "blind/campaign",
    "GITHUB_SHA": "abcdef0123" * 4,
    "GITHUB_RUN_ID": "73192",
    "GITHUB_RUN_ATTEMPT": "7",
    "UNRELATED_PRIVATE_VARIABLE": "environment-canary-6920",
}


def invoke(cwd: Path, *args: str | Path) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        [str(CLI), *map(str, args)],
        cwd=cwd,
        env={**os.environ, **CI, "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        timeout=75,
        check=False,
    )
    # Strict decoding preserves the bytes of valid UTF-8, including CRLF.
    # Subprocess text mode would normalize line endings in the v1 comparison.
    return subprocess.CompletedProcess(
        result.args, result.returncode, result.stdout.decode("utf-8"), result.stderr.decode("utf-8")
    )


def status(result: subprocess.CompletedProcess[str], expected: int) -> str:
    assert result.returncode == expected, (result.stdout + result.stderr)[-4000:]
    return result.stdout


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Campaign:
    def __init__(
        self,
        work: Path,
        rounds: list[str],
        name: str = "comparison",
        ids: list[str] | None = None,
        delays: dict[int, float] | None = None,
        crash: int | None = None,
        canary_export: bool = False,
    ) -> None:
        self.work = work
        self.path = work / name
        self.config = work / (name + ".json")
        self.ids = ids if ids is not None else [f"case-{i:03}" for i in range(len(rounds[0]))]
        assert all(len(row) == len(self.ids) for row in rounds)
        self.config.write_text(
            json.dumps(
                dict(
                    rounds=rounds,
                    ids=self.ids,
                    delays=delays or {},
                    crash=crash,
                    canary_export=canary_export,
                )
            )
        )
        self.templates = [
            shlex.join(
                [
                    str(PYTHON),
                    python_flags,
                    str(SCRIPT),
                    str(self.config),
                    "{out}",
                    TOKEN,
                    HOME_PATH,
                ]
            )
            for python_flags in ("-S", "-BS")
        ]

    def run(self, *options: str, fmt: str = "jsonl") -> subprocess.CompletedProcess[str]:
        return invoke(
            self.work,
            "check-change",
            "--out-dir",
            self.path,
            "--baseline",
            self.templates[0],
            "--candidate",
            self.templates[1],
            "--format",
            fmt,
            *options,
        )

    def calls(self) -> list[tuple[str, int, bool]]:
        calls = self.config.with_suffix(".calls")
        return [tuple(json.loads(row)) for row in calls.read_text().splitlines()]

    def completed(self, rounds: int) -> None:
        assert sorted((arm, r) for arm, r, _ in self.calls()) == sorted(
            [("baseline", 0)]
            + [(a, r) for r in range(1, rounds + 1) for a in ("baseline", "candidate")]
        )

    def report(self, *options: str | Path) -> subprocess.CompletedProcess[str]:
        return invoke(self.work, "change-report", self.path, *options)

    def replay(self, count: int, *options: str | Path) -> subprocess.CompletedProcess[str]:
        args: list[str | Path] = ["verdict", self.path / "rule.yaml"]
        for arm in ("baseline", "candidate"):
            args.append(f"--{arm}")
            for r in range(1, count + 1):
                args.append(self.path / f"round-{r:03}/{arm}.snapshot.jsonl")
        return invoke(self.work, *args, *options)

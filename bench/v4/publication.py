"""Check the public one-shot selection chain. No network, enrollment or draws."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from bench import ledger_study as ledger
from bench.frontier import selection
from bench.v4 import screen

LOCK = "bench/v4/evidence/registration.json"
RESULT = "bench/v4/evidence/result.json"
CAPTURES = ("activity.json", "api.drand.sh.json", "api2.drand.sh.json")


def history(path: str) -> list[str]:
    return subprocess.check_output(
        [
            "git",
            "--no-replace-objects",
            "rev-list",
            "--full-history",
            "--simplify-merges",
            "HEAD",
            "--",
            path,
        ],
        cwd=screen.HERE.parents[1],
        text=True,
        timeout=30,
    ).splitlines()


def audit(root: Path) -> str:
    """An immutable lock may precede the result. The latter must be replayed separately."""
    registrations, results = history(LOCK), history(RESULT)
    if not registrations and not results and not root.exists() and not root.is_symlink():
        return "development"
    if len(registrations) != 1 or len(results) > 1 or root.is_symlink():
        raise ValueError("changed registration or result history")
    lock = root / "registration.json"
    expected = {lock.name}
    if results:
        expected.update([*CAPTURES, "result.json"])
    if (root / "confirmation").exists() and results:
        expected.add("confirmation")
    if {p.name for p in root.iterdir()} != expected or any(
        p.is_symlink() or (not p.is_dir() if p.name == "confirmation" else not p.is_file())
        for p in root.iterdir()
    ):
        raise ValueError("incomplete selection publication")
    reg = selection.read(lock)
    number = reg["protocol"]["round"]
    if lock.read_bytes().replace(b"\r\n", b"\n") != ledger.encode(screen.make_lock(number)) + b"\n":
        raise ValueError("changed public lock")
    commit = registrations[0]
    if results:
        if screen.check_publication(root, number, reg) != commit:
            raise ValueError("wrong first publication")
        return "requires complete signed-beacon replay"
    if os.environ.get("GITHUB_EVENT_NAME") == "push" and os.environ.get("GITHUB_SHA") == commit:
        event = selection.read(Path(os.environ["GITHUB_EVENT_PATH"]))
        if (
            event["ref"] != screen.BRANCH
            or event["after"] != commit
            or event["forced"] is not False
        ):
            raise ValueError("unexpected first publication")
        screen.first_introduction(screen.HERE.parents[1], event, LOCK)
    return f"pending {commit} {reg['registration']} round {number} due {screen.scheduled(number)}"


if __name__ == "__main__":
    print(audit(screen.HERE / "evidence"))

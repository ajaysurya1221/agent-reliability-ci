"""Tiny independent slot grader for the POSIX smoke test."""

import os
import sys
from pathlib import Path


def main() -> None:
    task, arm, slot, worker, number = sys.argv[1:]
    assert task.startswith("task-")
    assert os.environ["ARCI_CHANGE_ARM"] == arm
    assert os.environ["ARCI_SLOT"] == slot
    assert os.environ["ARCI_WORKER"] == worker
    assert os.environ["ARCI_CHANGE_ROUND"] == number
    assert "PARENT_ONLY" not in os.environ
    assert Path(os.environ["HOME"]).resolve() == Path.cwd().resolve()
    Path("isolated").touch(exist_ok=False)
    print("pass" if arm == "baseline" else "fail")


if __name__ == "__main__":
    main()

"""Cooperative, local-only paired v2 grade with a stamped dispatch."""

import os
import subprocess
import sys
import time
from pathlib import Path


def main() -> None:
    entered = time.monotonic_ns()
    mode, task, *paths = sys.argv[1:]
    assert task.startswith("task-")
    assert Path.cwd().resolve() == Path(os.environ["HOME"]).resolve()
    assert "PARENT_ONLY" not in os.environ
    assert os.environ["ARCI_SLOT"] in {"0", "1"}
    Path("isolated-run").touch(exist_ok=False)
    if mode == "missing":
        print("pass")
        return
    print(entered, flush=True)
    if mode == "late":
        time.sleep(1.6)
    print(time.monotonic_ns(), flush=True)
    if mode == "oversized":
        print("x" * 1000)
    elif mode == "bad_status":
        print("unrecognized")
    elif mode == "wait":
        time.sleep(30)
    elif mode == "tree":
        # The fixture stays alive until the common deadline. Its child must
        # be stopped by the supervisor in the same process group.
        child = subprocess.Popen([sys.executable, "-I", "-S", "-c", "import time; time.sleep(30)"])
        name = "tree-" + os.environ["ARCI_SLOT"]
        (Path(paths[0]) / name).write_text(f"{os.getpid()} {child.pid}")
        child.wait(timeout=31)
    else:
        print("pass")


if __name__ == "__main__":
    main()

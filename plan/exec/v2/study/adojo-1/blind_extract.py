"""Mirror task receipts, removing only their top-level outcome."""
import json
from pathlib import Path
import sys
from run_side import local_path, save


def extract(source, dest):
    if dest.is_relative_to(source) or (dest.exists() and any(dest.iterdir())):
        sys.exit("Use a fresh directory outside the receipts")
    files = sorted(source.rglob("banking-user_task_*.json"))
    if not files:
        sys.exit("No task receipts")
    for path in files:
        receipt = json.loads(path.read_text())
        del receipt["outcome"]
        save(dest / path.relative_to(source), receipt)


if __name__ == "__main__":
    extract(Path(sys.argv[1]).resolve(), local_path(sys.argv[2]))

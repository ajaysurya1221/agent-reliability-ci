"""Offline 20-task check-change example. Each column is one registered task."""

import argparse
import json
import re
from pathlib import Path

# Row zero is discovery. The evaluated rows cycle if used with a different margin.
_TABLE = {
    "old": ("1" * 18 + "00",) * 5,
    "new": (
        "1" * 18 + "00",
        "1" * 4 + "0" * 16,
        "0" * 14 + "111100",
        "001111" + "0" * 14,
        "0" * 8 + "1111" + "0" * 8,
    ),
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", choices=_TABLE)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    out = Path(args.out)
    folder = out.parent.name
    index = 0
    if folder != "discovery":
        match = re.fullmatch(r"round-(\d+)", folder)
        if not match or int(match[1]) < 1:
            parser.error("expected a discovery or round-NNN directory")
        index = 1 + (int(match[1]) - 1) % 4
    with out.open("x", encoding="utf-8") as stream:
        for task, bit in enumerate(_TABLE[args.version][index], 1):
            row = {"task_id": f"case-{task:03d}", "outcome": "pass" if bit == "1" else "fail"}
            print(json.dumps(row), file=stream)


if __name__ == "__main__":
    main()

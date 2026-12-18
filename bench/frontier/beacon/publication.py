"""Verify the chain of published screening artifacts before reporting a decision."""

from __future__ import annotations

import argparse
import re
from datetime import UTC, datetime
from pathlib import Path

from bench import ledger_study
from bench.frontier import selection

REGISTRATION_COMMIT = "5f195b66c4c8288a6888bf955ec0195641d9f265"
REGISTRATION_DIGEST = "13f0d885f64b814c33bacb5f88b1760cf10181e2a6dfe39edaef2f4d853b5d4f"
ROUND = 6736682


def check(root: Path) -> str:
    files = [
        root / f"selection_{suffix}.json" for suffix in ("lock", "activity", "beacon", "result")
    ]
    if root.is_symlink() or any(f.is_symlink() or not f.is_file() for f in files):
        raise ValueError("missing or linked selection artifact")
    reg, event, beacon, saved = map(selection.read, files)
    if (
        reg["registration"] != REGISTRATION_DIGEST
        or reg["protocol"]["round"] != ROUND
        or event["after"] != REGISTRATION_COMMIT
        or event["ref"] != "refs/heads/codex/low-frontier"
        or event["activity_type"] != "branch_creation"
        or event["before"] != "0" * 40
        or type(event["id"]) is not int
        or event["id"] != 55227378223
        or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", event["timestamp"])
        or datetime.fromisoformat(event["timestamp"])
        >= datetime.fromtimestamp(1595431050 + (ROUND - 1) * 30, UTC)
    ):
        raise ValueError("wrong registration or publication record")
    token = selection.index(reg, beacon)
    expected = selection.decision(reg, token, saved["studies"])
    if ledger_study.encode(saved) != ledger_study.encode(expected):
        raise ValueError("result differs from registered decision")
    if expected["failures"]:
        return "REJECTED. No qualification or release. " + ", ".join(expected["failures"])
    return "Selected for independent confirmation only. No qualification or release."


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=selection.EVIDENCE)
    args = parser.parse_args()
    print(check(args.root))


if __name__ == "__main__":
    main()

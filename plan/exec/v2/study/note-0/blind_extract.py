"""Grade-blind copy of Note-0 receipts for recount B.

Removes every stored grade, terminal reason, final-text summary and key-presence inventory,
keeping the exchanges (exact request and response bytes), seeds, task ids and campaign,
round and side labels. Launch manifests, snapshots, decisions and transcripts are not copied.
"""

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

DROP = {"grade", "terminal_reason", "final_text", "final_request", "key_presence", "recovered"}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipts_dir", type=Path)
    parser.add_argument("out_dir", type=Path)
    args = parser.parse_args(argv)
    args.out_dir.mkdir(parents=True)
    count = 0
    for path in sorted(args.receipts_dir.glob("*.json")):
        if path.name.endswith("-launch.json"):
            continue
        receipt = json.loads(path.read_bytes())
        blind = {key: value for key, value in receipt.items() if key not in DROP}
        (args.out_dir / path.name).write_text(json.dumps(blind, sort_keys=True) + "\n")
        count += 1
    print(f"blind receipts written: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

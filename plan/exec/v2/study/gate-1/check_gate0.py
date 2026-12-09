"""Gate-1 check: the part K rows for the old gates equal Gate-0's published counts.

    python check_gate0.py GATE1_OUT GATE0_COUNTS

Compares, row by row, `shipped` with Gate-0's `arci_2_5` and `wide` with `arci_2_5_wide`
(gate counts and the interval's four sums), and `tost`, `tost_bonf` and `run_t`. Written
after the registration was frozen; it reads output files only.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

GATES = {"shipped": "arci_2_5", "wide": "arci_2_5_wide"}
SAME = ("tost", "tost_bonf", "run_t")
SUMS = ("claims_more", "claims_less", "lo_sum", "hi_sum")


def main(argv: list[str]) -> int:
    new = [json.loads(line) for line in Path(argv[1], "counts.jsonl").read_text().splitlines()]
    old = {}
    for line in Path(argv[2]).read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["version"] == "real" and row["class"] in ("A", "B") and row["old"] == row["new"]:
            old[(row["old"], row["loss"], row["set"], row["k"])] = row
    part_k = [row for row in new if row["part"] == "K"]
    bad = 0
    for row in part_k:
        ref = old.pop((row["setup"], row["loss"], row["set"], row["k"]), None)
        if ref is None or ref["splits"] != row["splits"] or ref["n"] != row["n"]:
            bad += 1
            continue
        for name, theirs in GATES.items():
            bad += row["gates"][name] != ref["gates"][theirs]
            bad += any(row["interval"][name][s] != ref["interval"][name][s] for s in SUMS)
        bad += any(row["gates"][name] != ref["gates"][name] for name in SAME)
    print(f"part K rows {len(part_k)}, differences {bad}, Gate-0 rows without a match {len(old)}")
    return 1 if bad or old else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

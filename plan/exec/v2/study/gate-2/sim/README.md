# Simulations behind "What the criteria can and cannot see"

A reviewer wrote and ran these scripts on 10 December 2026, before part 2 of the Gate-2
registration was frozen. They make up collections of 48 rounds in four cells and read no
record of the study. They are kept as they were run, apart from the import path in
`simlib.py` and formatting. They are not part of the registered count, and no second
program checks them.

| Script | What it measures | Output |
|---|---|---|
| `simA.py`, `simA2.py`, `simA3.py` | Shares of wrong statements, V1, V1-blocks and V3, with and without a shift per run. `simA3.py` counts both the strict event and the event the proof bounds (a limit equal to the true loss counts as wrong) | `A_*.jsonl`, `A3.jsonl` |
| `simB.py` | How often V2, D1 and D2 are flagged, and the "1 point not excluded" line | `B_*.json` |
| `simC.py`, `simC2.py` | The U1 `p` and bar | `C_*.jsonl` |
| `showA.py`, `showB.py`, `showC.py` | Print the outputs | |

Run from this folder with the repository's Python, for example
`python simA3.py 0.22 2000 0 0.5 1` (share of unstable tasks, collections, shifts in points).
The scripts use a floating-point copy of the kernel's limits, which the reviewer checked
against the kernel on 3,000 random counts.

Two readings to keep in mind. The page counts a wrong statement as the proof does, so the
fields ending in `_ge` and `_le` are the ones that match it. V2 is judged per size at 0.025
on the page; `simB.py` reports the pooled flag and the per-size flags at 0.05.

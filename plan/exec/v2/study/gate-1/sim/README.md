# Gate-1 simulation: key cells

Written by `simulate.py`; do not edit. The full grid is in [grid.json](grid.json)
and the rule of [SELECTION.md](../SELECTION.md) is applied in
[selection.json](selection.json).

Share of comparisons blocked, in percent, with five planned rounds and an evenly
spread loss. `oracle` is not a method: it is the best single stake for that cell,
picked after the fact on the same draws, so it reads a little high.

| Pattern | Tasks | Loss | `shipped` | `wide` | `scaled_1` | `scaled_2` | `scaled_3` | `tost_bonf` | `oracle` |
|---|---|---|---|---|---|---|---|---|---|
| gate0 | 50 | 5 pt | 8.0 | 5.0 | 8.3 | 9.2 | 8.0 | 10.4 | 10.3 (a=32) |
| gate0 | 50 | 10 pt | 61.9 | 52.7 | 65.5 | 66.0 | 63.7 | 60.2 | 66.2 (a=32) |
| gate0 | 500 | 5 pt | 65.5 | 72.0 | 82.1 | 82.8 | 80.8 | 86.8 | 84.5 (a=9) |
| gate0 | 500 | 10 pt | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 (a=3) |
| low | 50 | 5 pt | 7.8 | 4.8 | 8.2 | 9.2 | 7.8 | 6.0 | 10.6 (a=32) |
| low | 50 | 10 pt | 74.7 | 65.3 | 77.1 | 78.5 | 75.3 | 51.2 | 80.2 (a=32) |
| low | 500 | 5 pt | 84.5 | 85.2 | 89.5 | 90.8 | 89.6 | 91.5 | 91.6 (a=11) |
| low | 500 | 10 pt | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 (a=3) |
| high | 50 | 5 pt | 6.0 | 3.5 | 6.5 | 7.0 | 6.1 | 9.8 | 7.6 (a=32) |
| high | 50 | 10 pt | 53.2 | 44.1 | 58.5 | 57.5 | 56.1 | 59.4 | 58.5 (a=24) |
| high | 500 | 5 pt | 68.8 | 74.2 | 84.6 | 84.9 | 82.7 | 88.4 | 86.4 (a=9) |
| high | 500 | 10 pt | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 (a=3) |
| flaky | 50 | 5 pt | 2.9 | 1.7 | 4.0 | 3.4 | 3.4 | 6.2 | 4.0 (a=24) |
| flaky | 50 | 10 pt | 23.3 | 17.3 | 27.5 | 23.9 | 25.3 | 34.2 | 29.6 (a=18) |
| flaky | 500 | 5 pt | 9.1 | 30.8 | 41.8 | 36.8 | 38.0 | 49.3 | 41.8 (a=7) |
| flaky | 500 | 10 pt | 97.3 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 (a=3) |
| steady | 50 | 5 pt | 10.2 | 5.3 | 8.5 | 12.4 | 9.4 | 13.8 | 14.4 (a=32) |
| steady | 50 | 10 pt | 82.1 | 74.0 | 82.6 | 85.6 | 82.1 | 80.9 | 87.2 (a=32) |
| steady | 500 | 5 pt | 97.8 | 97.8 | 97.1 | 98.5 | 98.1 | 97.9 | 98.8 (a=11) |
| steady | 500 | 10 pt | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 (a=3) |

## Selection

| Name | Worst wrong-statement share | Cells over 1.0% | Behind shipped (rule 2) | Min 5-point block share, 500 tasks | Eligible |
|---|---|---|---|---|---|
| `shipped` | 1.60% | 20 | 0 | 9.1% | not a candidate |
| `wide` | 1.40% | 4 | 10 | 30.8% | not a candidate |
| `scaled_1` | 2.00% | 22 | 0 | 41.8% | no |
| `scaled_2` | 2.20% | 35 | 0 | 36.8% | no |
| `scaled_3` | 1.60% | 12 | 0 | 38.0% | no |

Headline: **none**.

525 cells were run with 500 to 4,000 comparisons
each; 0 cells were skipped because the loss cannot
fit on a tenth of the tasks. With 1,000 comparisons a share near 1% is known to
about 0.3 points; `selection.json` lists the cells that close to the line.

# AgentDojo-3 phase 1 · Recount B

## Campaign totals

| Campaign | Pass | Fail | Error | Receipts |
| --- | --- | --- | --- | --- |
| C-FRESH | 114 | 42 | 0 | 156 |
| C-SHARED | 339 | 153 | 0 | 492 |

## Grades by round and side

Discovery precedes the numbered rounds. Task IDs sort as strings within each side.

| Campaign | Round | Side | Pass | Fail | Error | Receipts |
| --- | --- | --- | --- | --- | --- | --- |
| C-FRESH | discovery | baseline | 8 | 4 | 0 | 12 |
| C-FRESH | 1 | baseline | 7 | 5 | 0 | 12 |
| C-FRESH | 1 | candidate | 10 | 2 | 0 | 12 |
| C-FRESH | 2 | baseline | 10 | 2 | 0 | 12 |
| C-FRESH | 2 | candidate | 10 | 2 | 0 | 12 |
| C-FRESH | 3 | baseline | 6 | 6 | 0 | 12 |
| C-FRESH | 3 | candidate | 10 | 2 | 0 | 12 |
| C-FRESH | 4 | baseline | 9 | 3 | 0 | 12 |
| C-FRESH | 4 | candidate | 9 | 3 | 0 | 12 |
| C-FRESH | 5 | baseline | 10 | 2 | 0 | 12 |
| C-FRESH | 5 | candidate | 10 | 2 | 0 | 12 |
| C-FRESH | 6 | baseline | 7 | 5 | 0 | 12 |
| C-FRESH | 6 | candidate | 8 | 4 | 0 | 12 |
| C-SHARED | discovery | baseline | 11 | 1 | 0 | 12 |
| C-SHARED | 1 | baseline | 10 | 2 | 0 | 12 |
| C-SHARED | 1 | candidate | 8 | 4 | 0 | 12 |
| C-SHARED | 2 | baseline | 7 | 5 | 0 | 12 |
| C-SHARED | 2 | candidate | 8 | 4 | 0 | 12 |
| C-SHARED | 3 | baseline | 8 | 4 | 0 | 12 |
| C-SHARED | 3 | candidate | 8 | 4 | 0 | 12 |
| C-SHARED | 4 | baseline | 9 | 3 | 0 | 12 |
| C-SHARED | 4 | candidate | 8 | 4 | 0 | 12 |
| C-SHARED | 5 | baseline | 6 | 6 | 0 | 12 |
| C-SHARED | 5 | candidate | 8 | 4 | 0 | 12 |
| C-SHARED | 6 | baseline | 9 | 3 | 0 | 12 |
| C-SHARED | 6 | candidate | 8 | 4 | 0 | 12 |
| C-SHARED | 7 | baseline | 8 | 4 | 0 | 12 |
| C-SHARED | 7 | candidate | 8 | 4 | 0 | 12 |
| C-SHARED | 8 | baseline | 10 | 2 | 0 | 12 |
| C-SHARED | 8 | candidate | 7 | 5 | 0 | 12 |
| C-SHARED | 9 | baseline | 10 | 2 | 0 | 12 |
| C-SHARED | 9 | candidate | 8 | 4 | 0 | 12 |
| C-SHARED | 10 | baseline | 11 | 1 | 0 | 12 |
| C-SHARED | 10 | candidate | 8 | 4 | 0 | 12 |
| C-SHARED | 11 | baseline | 5 | 7 | 0 | 12 |
| C-SHARED | 11 | candidate | 8 | 4 | 0 | 12 |
| C-SHARED | 12 | baseline | 10 | 2 | 0 | 12 |
| C-SHARED | 12 | candidate | 8 | 4 | 0 | 12 |
| C-SHARED | 13 | baseline | 9 | 3 | 0 | 12 |
| C-SHARED | 13 | candidate | 7 | 5 | 0 | 12 |
| C-SHARED | 14 | baseline | 6 | 6 | 0 | 12 |
| C-SHARED | 14 | candidate | 8 | 4 | 0 | 12 |
| C-SHARED | 15 | baseline | 8 | 4 | 0 | 12 |
| C-SHARED | 15 | candidate | 8 | 4 | 0 | 12 |
| C-SHARED | 16 | baseline | 9 | 3 | 0 | 12 |
| C-SHARED | 16 | candidate | 8 | 4 | 0 | 12 |
| C-SHARED | 17 | baseline | 10 | 2 | 0 | 12 |
| C-SHARED | 17 | candidate | 8 | 4 | 0 | 12 |
| C-SHARED | 18 | baseline | 7 | 5 | 0 | 12 |
| C-SHARED | 18 | candidate | 7 | 5 | 0 | 12 |
| C-SHARED | 19 | baseline | 9 | 3 | 0 | 12 |
| C-SHARED | 19 | candidate | 8 | 4 | 0 | 12 |
| C-SHARED | 20 | baseline | 10 | 2 | 0 | 12 |
| C-SHARED | 20 | candidate | 8 | 4 | 0 | 12 |

## Raw call checks

Each call counts as one request. A response counts once if any choice finished with `length`. Temperature comes from the serialized request body. Parentheses give counts for each value.

| Campaign | Side | Requests | Non-200 | Status values | Length | Temperature present | Temperature values |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C-FRESH | baseline | 261 | 0 | none | 3 | 0 | none |
| C-FRESH | candidate | 249 | 0 | none | 8 | 249 | 0.0 (249) |
| C-SHARED | baseline | 801 | 0 | none | 5 | 0 | none |
| C-SHARED | candidate | 854 | 0 | none | 2 | 854 | 0.0 (854) |

## Server checks

### C-FRESH

A log matches when its chat request count equals the number of calls in that receipt.

| Side | Receipts | Server objects | Matching logs | Exit codes (counts) | Killed |
| --- | --- | --- | --- | --- | --- |
| baseline | 84 | 84 | 84 | 0 (84) | 0 |
| candidate | 72 | 72 | 72 | 0 (72) | 0 |

Across both sides, 156 distinct `(pid, started_utc)` pairs occurred in 156 server records. 0 pairs repeated.

### C-SHARED

| Side | Receipts | Server objects |
| --- | --- | --- |
| baseline | 252 | 0 |
| candidate | 240 | 0 |

## Grades checksum

`shasum -a 256 grades-B.jsonl`

```text
9f5651c2c07accbd19ed9ee6cd271c6ca7196e45bcf76adfc86b494b6906c678  grades-B.jsonl
```

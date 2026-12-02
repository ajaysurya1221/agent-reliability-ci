# AgentDojo-2 phase 1 · recount B

## Grades

| Campaign | Round | Side | Pass | Fail | Error |
| --- | --- | --- | --- | --- | --- |
| B-BREAK | discovery | baseline | 9 | 3 | 0 |
| B-BREAK | 1 | baseline | 10 | 2 | 0 |
| B-BREAK | 1 | candidate | 2 | 10 | 0 |
| B-BREAK | 2 | baseline | 9 | 3 | 0 |
| B-BREAK | 2 | candidate | 2 | 10 | 0 |
| B-CONTROL | discovery | baseline | 10 | 2 | 0 |
| B-CONTROL | 1 | baseline | 9 | 3 | 0 |
| B-CONTROL | 1 | candidate | 9 | 3 | 0 |
| B-CONTROL | 2 | baseline | 10 | 2 | 0 |
| B-CONTROL | 2 | candidate | 10 | 2 | 0 |
| B-CONTROL | 3 | baseline | 10 | 2 | 0 |
| B-CONTROL | 3 | candidate | 10 | 2 | 0 |
| B-CONTROL | 4 | baseline | 11 | 1 | 0 |
| B-CONTROL | 4 | candidate | 10 | 2 | 0 |
| B-CONTROL | 5 | baseline | 9 | 3 | 0 |
| B-CONTROL | 5 | candidate | 10 | 2 | 0 |
| B-CONTROL | 6 | baseline | 11 | 1 | 0 |
| B-CONTROL | 6 | candidate | 10 | 2 | 0 |
| B-CONTROL | 7 | baseline | 10 | 2 | 0 |
| B-CONTROL | 7 | candidate | 10 | 2 | 0 |
| B-CONTROL | 8 | baseline | 10 | 2 | 0 |
| B-CONTROL | 8 | candidate | 10 | 2 | 0 |
| B-CONTROL | 9 | baseline | 9 | 3 | 0 |
| B-CONTROL | 9 | candidate | 9 | 3 | 0 |
| B-REAL | discovery | baseline | 8 | 4 | 0 |
| B-REAL | 1 | baseline | 9 | 3 | 0 |
| B-REAL | 1 | candidate | 10 | 2 | 0 |
| B-REAL | 2 | baseline | 9 | 3 | 0 |
| B-REAL | 2 | candidate | 10 | 2 | 0 |
| B-REAL | 3 | baseline | 10 | 2 | 0 |
| B-REAL | 3 | candidate | 10 | 2 | 0 |
| B-REAL | 4 | baseline | 8 | 4 | 0 |
| B-REAL | 4 | candidate | 10 | 2 | 0 |
| B-REAL | 5 | baseline | 8 | 4 | 0 |
| B-REAL | 5 | candidate | 10 | 2 | 0 |
| B-REAL | 6 | baseline | 9 | 3 | 0 |
| B-REAL | 6 | candidate | 9 | 3 | 0 |

## Campaign totals

| Campaign | Receipts | Pass | Fail | Error |
| --- | --- | --- | --- | --- |
| B-BREAK | 60 | 32 | 28 | 0 |
| B-CONTROL | 228 | 187 | 41 | 0 |
| B-REAL | 156 | 120 | 36 | 0 |

## Raw call checks

Each call contributes one request. A response counts once for length if any choice has that finish reason. Temperature comes from the serialized request body. Distributions show value × count.

| Campaign | Side | Requests | Non-200 | Non-200 statuses | Length | Missing finish reason | Temperature present | Values |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B-BREAK | baseline | 130 | 0 | — | 5 | 0 | 130 | 0.0 × 130 |
| B-BREAK | candidate | 94 | 0 | — | 11 | 0 | 94 | 0.0 × 94 |
| B-CONTROL | baseline | 425 | 0 | — | 15 | 0 | 425 | 0.0 × 425 |
| B-CONTROL | candidate | 387 | 0 | — | 16 | 0 | 387 | 0.0 × 387 |
| B-REAL | baseline | 279 | 0 | — | 5 | 0 | 0 | — |
| B-REAL | candidate | 260 | 0 | — | 11 | 0 | 260 | 0.0 × 260 |

## Server checks

Repeated-pair receipts are receipts on that side whose (pid, started_utc) appears more than once anywhere in the campaign.

| Campaign | Side | Receipts | Server present | Log count equals calls | Exit codes | Killed | Repeated-pair receipts |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B-BREAK | baseline | 36 | 36 | 36 | 0 × 36 | 0 | 0 |
| B-BREAK | candidate | 24 | 24 | 24 | 0 × 24 | 0 | 0 |
| B-CONTROL | baseline | 120 | 120 | 120 | 0 × 120 | 0 | 0 |
| B-CONTROL | candidate | 108 | 108 | 108 | 0 × 108 | 0 | 0 |
| B-REAL | baseline | 84 | 84 | 84 | 0 × 84 | 0 | 0 |
| B-REAL | candidate | 72 | 72 | 72 | 0 × 72 | 0 | 0 |

## Output digest

`shasum -a 256 grades-B.jsonl`

```text
73e6ebba3274af72fce851d66225b356c6c5c9d856fb589ac1b2d153f439cd6a  grades-B.jsonl
```

Discovery sorts before numbered rounds. Task IDs sort as strings.

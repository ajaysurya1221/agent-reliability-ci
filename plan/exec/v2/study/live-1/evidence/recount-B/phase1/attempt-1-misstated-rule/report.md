Verified one grade for each of the 2,192 receipts. Round `0` is labeled `discovery`, and side comes from `change_arm`.

| Campaign | Pass | Fail | Error |
| --- | ---: | ---: | ---: |
| G-CONTROL | 0 | 207 | 1 |
| G-MIXED | 0 | 1,614 | 2 |
| G-SUBTLE | 0 | 367 | 1 |
| **Total** | **0** | **2,188** | **4** |

I applied the two-field rule before phone normalization. All 2,182 final answers without tool calls contained four whitespace-separated fields, as in `O-95953 +44 7700 900577`. The other six failures ended with tool calls.

**SHA-256 of `grades-B.jsonl`**  
`599f71dae7736497b9bf44685bbca6c22bed1eba3a96fc4093b14d031536d39c`

[Full counts by round and side](/private/var/tmp/arci-live1/recountB/phase1.md) · [Sorted grades](/private/var/tmp/arci-live1/recountB/grades-B.jsonl) · [Grader](/private/var/tmp/arci-live1/recountB/grade_b.py)
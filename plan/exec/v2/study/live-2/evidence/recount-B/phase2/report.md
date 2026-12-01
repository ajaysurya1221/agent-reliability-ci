**All 4,784 blind grades matched the snapshots** across 240 discovery and 4,544 evaluated outcomes. There were no differences, duplicates, missing keys or extra keys. The blind-grade SHA-256 matched the supplied digest. Package RECORD verification passed for all 265 hashed entries in 3.0.0 and all 273 in the 3.5.0 release candidate.

**All 142 round decisions matched**, including exit status, stopping round, counts, and every RC component’s wealth and crossed flag. All 15 final verdicts matched `verdict.txt`.

| Campaign | Rounds matched / replayed | Final verdict |
|---|---:|---|
| G-PLANTED | 10/10 | BLOCK |
| Q9-FLOOR | 5/5 | BLOCK, floor crossed |
| G-MIXED-CRIT | 13/13 | BLOCK, critical task `live1-1010` crossed |
| Q4-NULL-02 | 10/10 | PASS |
| Q4-NULL-06 | 4/4 | PASS |
| Q4-NULL-01, 03–05, 07–12 | 10/10 each | INCONCLUSIVE |

**All four mutations were caught** on freshly digested copies. G-PLANTED’s altered snapshot produced a round-one replay mismatch. Changing its margin produced a different rule digest. Changing its final verdict invalidated the decision seal, and independent replay still returned BLOCK. Q9-FLOOR’s altered snapshot passed refreshed manifest verification, then failed predecessor and campaign replay checks.

[Full report and exact commands](/private/var/tmp/arci-live2-recountB/recount-B.md) · [Recount code](/private/var/tmp/arci-live2-recountB/phase2.py) · [Replay outputs](/private/var/tmp/arci-live2-recountB/phase2-replay)

During workspace inspection, shell startup printed `no oauth token found for github.com`. I could not independently verify that hook’s activity.
948/948 blind grades matched (0 key or grade discrepancies), 38/38 prefix replays reproduced their stored decisions after path and seal reconciliation, and ARCI rejected 3/3 altered continuations.

## Blind grades

Discovery was graded separately and excluded from scoring.

| Campaign | Round | Side | Matches/rows | Pass | Fail | Error |
| --- | --- | --- | --- | --- | --- | --- |
| A-BREAK | discovery | baseline | 12/12 | 7 | 5 | 0 |
| A-CONTROL | discovery | baseline | 12/12 | 8 | 4 | 0 |
| A-REAL | discovery | baseline | 12/12 | 6 | 6 | 0 |

Evaluated rounds. A-REAL baseline usually had 12/12 matches/rows and 9/3/0 pass/fail/error. A-REAL candidate usually had 12/12 matches/rows and 8/4/0 pass/fail/error. The long campaign shows totals and every exception for each side.

| Campaign | Round | Side | Matches/rows | Pass | Fail | Error |
| --- | --- | --- | --- | --- | --- | --- |
| A-BREAK | 1 | baseline | 12/12 | 8 | 4 | 0 |
| A-BREAK | 1 | candidate | 12/12 | 2 | 10 | 0 |
| A-BREAK | 2 | baseline | 12/12 | 8 | 4 | 0 |
| A-BREAK | 2 | candidate | 12/12 | 2 | 10 | 0 |
| A-BREAK | 3 | baseline | 12/12 | 8 | 4 | 0 |
| A-BREAK | 3 | candidate | 12/12 | 2 | 10 | 0 |
| A-CONTROL | 1 | baseline | 12/12 | 7 | 5 | 0 |
| A-CONTROL | 1 | candidate | 12/12 | 8 | 4 | 0 |
| A-CONTROL | 2 | baseline | 12/12 | 7 | 5 | 0 |
| A-CONTROL | 2 | candidate | 12/12 | 9 | 3 | 0 |
| A-CONTROL | 3 | baseline | 12/12 | 8 | 4 | 0 |
| A-CONTROL | 3 | candidate | 12/12 | 9 | 3 | 0 |
| A-CONTROL | 4 | baseline | 12/12 | 9 | 3 | 0 |
| A-CONTROL | 4 | candidate | 12/12 | 8 | 4 | 0 |
| A-CONTROL | 5 | baseline | 12/12 | 7 | 5 | 0 |
| A-CONTROL | 5 | candidate | 12/12 | 8 | 4 | 0 |
| A-REAL | 1–30 total | baseline | 360/360 | 273 | 87 | 0 |
| A-REAL | 1 | baseline | 12/12 | 10 | 2 | 0 |
| A-REAL | 2 | baseline | 12/12 | 11 | 1 | 0 |
| A-REAL | 3 | baseline | 12/12 | 8 | 4 | 0 |
| A-REAL | 5 | baseline | 12/12 | 7 | 5 | 0 |
| A-REAL | 6 | baseline | 12/12 | 10 | 2 | 0 |
| A-REAL | 7 | baseline | 12/12 | 10 | 2 | 0 |
| A-REAL | 9 | baseline | 12/12 | 11 | 1 | 0 |
| A-REAL | 12 | baseline | 12/12 | 8 | 4 | 0 |
| A-REAL | 13 | baseline | 12/12 | 12 | 0 | 0 |
| A-REAL | 14 | baseline | 12/12 | 8 | 4 | 0 |
| A-REAL | 15 | baseline | 12/12 | 7 | 5 | 0 |
| A-REAL | 16 | baseline | 12/12 | 10 | 2 | 0 |
| A-REAL | 18 | baseline | 12/12 | 8 | 4 | 0 |
| A-REAL | 19 | baseline | 12/12 | 11 | 1 | 0 |
| A-REAL | 21 | baseline | 12/12 | 8 | 4 | 0 |
| A-REAL | 22 | baseline | 12/12 | 7 | 5 | 0 |
| A-REAL | 24 | baseline | 12/12 | 10 | 2 | 0 |
| A-REAL | 26 | baseline | 12/12 | 11 | 1 | 0 |
| A-REAL | 28 | baseline | 12/12 | 5 | 7 | 0 |
| A-REAL | 29 | baseline | 12/12 | 10 | 2 | 0 |
| A-REAL | 30 | baseline | 12/12 | 10 | 2 | 0 |
| A-REAL | 1–30 total | candidate | 360/360 | 240 | 120 | 0 |
| A-REAL | 2 | candidate | 12/12 | 9 | 3 | 0 |
| A-REAL | 3 | candidate | 12/12 | 9 | 3 | 0 |
| A-REAL | 4 | candidate | 12/12 | 9 | 3 | 0 |
| A-REAL | 7 | candidate | 12/12 | 7 | 5 | 0 |
| A-REAL | 10 | candidate | 12/12 | 7 | 5 | 0 |
| A-REAL | 11 | candidate | 12/12 | 9 | 3 | 0 |
| A-REAL | 12 | candidate | 12/12 | 9 | 3 | 0 |
| A-REAL | 14 | candidate | 12/12 | 7 | 5 | 0 |
| A-REAL | 15 | candidate | 12/12 | 7 | 5 | 0 |
| A-REAL | 16 | candidate | 12/12 | 7 | 5 | 0 |
| A-REAL | 21 | candidate | 12/12 | 9 | 3 | 0 |
| A-REAL | 25 | candidate | 12/12 | 7 | 5 | 0 |

Outcome differences, duplicate grade keys, duplicate snapshot keys, missing keys and extra keys were all zero.

The phase-1 grade SHA-256 matched `grades-B.sha256` (`c4fa3f61b3025de40f279e9b7b743fea492af8fae95d73358d509b5775d6a3f0`). All 91 hashed entries in the ARCI 3.0.0 distribution’s RECORD matched SHA-256 and byte size, including both console scripts. Only RECORD itself had a blank digest.

## Prefix replays

| Campaign | Prefix | Verdict | Exit | Pairs | Minus | Zero | Plus | Errored |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A-BREAK | 1 | INCONCLUSIVE | 2 | 12 | 7 | 4 | 1 | 0 |
| A-BREAK | 2 | INCONCLUSIVE | 2 | 24 | 14 | 8 | 2 | 0 |
| A-BREAK | 3 | BLOCK | 1 | 36 | 21 | 12 | 3 | 0 |
| A-CONTROL | 1 | INCONCLUSIVE | 2 | 12 | 0 | 11 | 1 | 0 |
| A-CONTROL | 2 | INCONCLUSIVE | 2 | 24 | 0 | 21 | 3 | 0 |
| A-CONTROL | 3 | INCONCLUSIVE | 2 | 36 | 0 | 32 | 4 | 0 |
| A-CONTROL | 4 | INCONCLUSIVE | 2 | 48 | 2 | 41 | 5 | 0 |
| A-CONTROL | 5 | PASS | 0 | 60 | 2 | 52 | 6 | 0 |
| A-REAL | 1 | INCONCLUSIVE | 2 | 12 | 4 | 6 | 2 | 0 |
| A-REAL | 2 | INCONCLUSIVE | 2 | 24 | 7 | 14 | 3 | 0 |
| A-REAL | 3 | INCONCLUSIVE | 2 | 36 | 8 | 23 | 5 | 0 |
| A-REAL | 4 | INCONCLUSIVE | 2 | 48 | 9 | 33 | 6 | 0 |
| A-REAL | 5 | INCONCLUSIVE | 2 | 60 | 11 | 40 | 9 | 0 |
| A-REAL | 6 | INCONCLUSIVE | 2 | 72 | 14 | 48 | 10 | 0 |
| A-REAL | 7 | INCONCLUSIVE | 2 | 84 | 18 | 55 | 11 | 0 |
| A-REAL | 8 | INCONCLUSIVE | 2 | 96 | 20 | 64 | 12 | 0 |
| A-REAL | 9 | INCONCLUSIVE | 2 | 108 | 24 | 71 | 13 | 0 |
| A-REAL | 10 | INCONCLUSIVE | 2 | 120 | 27 | 79 | 14 | 0 |
| A-REAL | 11 | INCONCLUSIVE | 2 | 132 | 29 | 87 | 16 | 0 |
| A-REAL | 12 | INCONCLUSIVE | 2 | 144 | 31 | 94 | 19 | 0 |
| A-REAL | 13 | INCONCLUSIVE | 2 | 156 | 35 | 102 | 19 | 0 |
| A-REAL | 14 | INCONCLUSIVE | 2 | 168 | 38 | 109 | 21 | 0 |
| A-REAL | 15 | INCONCLUSIVE | 2 | 180 | 41 | 115 | 24 | 0 |
| A-REAL | 16 | INCONCLUSIVE | 2 | 192 | 44 | 124 | 24 | 0 |
| A-REAL | 17 | INCONCLUSIVE | 2 | 204 | 47 | 131 | 26 | 0 |
| A-REAL | 18 | INCONCLUSIVE | 2 | 216 | 49 | 139 | 28 | 0 |
| A-REAL | 19 | INCONCLUSIVE | 2 | 228 | 53 | 146 | 29 | 0 |
| A-REAL | 20 | INCONCLUSIVE | 2 | 240 | 55 | 155 | 30 | 0 |
| A-REAL | 21 | INCONCLUSIVE | 2 | 252 | 56 | 164 | 32 | 0 |
| A-REAL | 22 | INCONCLUSIVE | 2 | 264 | 57 | 173 | 34 | 0 |
| A-REAL | 23 | INCONCLUSIVE | 2 | 276 | 59 | 182 | 35 | 0 |
| A-REAL | 24 | INCONCLUSIVE | 2 | 288 | 62 | 190 | 36 | 0 |
| A-REAL | 25 | INCONCLUSIVE | 2 | 300 | 66 | 196 | 38 | 0 |
| A-REAL | 26 | INCONCLUSIVE | 2 | 312 | 69 | 205 | 38 | 0 |
| A-REAL | 27 | INCONCLUSIVE | 2 | 324 | 71 | 214 | 39 | 0 |
| A-REAL | 28 | INCONCLUSIVE | 2 | 336 | 72 | 221 | 43 | 0 |
| A-REAL | 29 | INCONCLUSIVE | 2 | 348 | 75 | 229 | 44 | 0 |
| A-REAL | 30 | INCONCLUSIVE | 2 | 360 | 78 | 237 | 45 | 0 |

At every prefix, the process exit, verdict, cumulative counts, canonical rule digest and all input SHA-256 values matched. Each input hash also matched the local snapshot bytes. Both chains started with a null previous seal and each later link matched its own preceding decision.

For prefix k, exactly 2k input path strings differed. The stored paths were absolute and the replay paths were relative. Each named the same campaign, round and side. These differences changed the record seal and, from prefix 2 onward, the previous seal. For both records the seal matched SHA-256 over compact key-sorted JSON with record_sha256 omitted. Substituting the stored input paths and stored previous seal into each replay, then recomputing its seal, reproduced the entire stored JSON object at every prefix. Unexplained differences: 0. Each campaign’s comparison.json under replay/ records both original seals and the recomputed seal for every prefix.

Each final replay’s complete verdict output matched the corresponding passage in verdict.txt, including its exit code and round history.

## A-CONTROL mutations

Each tar checksum was checked from disk, and every archive member was compared to the mutated copy. The per-file clean and mutated SHA-256 values are in evidence/{snapshot,rule,decision}/files.tsv. The transcript gives the exit code and last combined output line for each command, including the line written to each checksum sidecar. The comparison helpers exit 1 on a difference.

### Round 1 baseline, banking-user_task_0, pass → fail

Rejected on continuation. ARCI returned ERROR (exit 3). round 1 differs from the previous decision

~~~text
$ ./audit-python mutation.py prepare snapshot
[0] Changed mutations/snapshot/round-001/baseline.snapshot.jsonl

$ ./audit-python mutation.py inventory snapshot
[0] 64 files compared, 1 changed (round-001/baseline.snapshot.jsonl), 0 missing or extra

$ ./audit-python mutation.py archive snapshot
[0] mutations/snapshot.tar

$ shasum -a 256 mutations/snapshot.tar > mutations/snapshot.tar.sha256
[0] d1a73dbb3c822e3de1db1749a85da8466ceae77c62e43887ee85896609ad8047  mutations/snapshot.tar

$ shasum -a 256 -c mutations/snapshot.tar.sha256
[0] mutations/snapshot.tar: OK

$ ./audit-python mutation.py members snapshot
[0] 64 archived files verified against copy

$ ./audit-python mutation.py sealed-input snapshot
[1] edc7d97fe65d1ce4dfc39db67edfba58d3db73454a312827831bbba3ed07597d != 43f0e50901c5760ef786f8093376b135aa0c14042124aad82a05126528b0b9c3

$ ./arci-release verdict mutations/snapshot/rule.yaml --baseline mutations/snapshot/round-001/baseline.snapshot.jsonl mutations/snapshot/round-002/baseline.snapshot.jsonl --candidate mutations/snapshot/round-001/candidate.snapshot.jsonl mutations/snapshot/round-002/candidate.snapshot.jsonl --previous replay/A-CONTROL/01.json --json evidence/snapshot/continuation.json
[3] error: round 1 differs from the previous decision
~~~

### Rule margin, 1/10 → 1/20

Rejected on continuation. ARCI returned ERROR (exit 3). the previous decision was made under another rule: e5b913c3e7aa0e229fb3476a026a1200fe34566f76a079363b6b4da6d00f2ada

~~~text
$ ./audit-python mutation.py prepare rule
[0] Changed mutations/rule/rule.yaml

$ ./audit-python mutation.py inventory rule
[0] 64 files compared, 1 changed (rule.yaml), 0 missing or extra

$ ./audit-python mutation.py archive rule
[0] mutations/rule.tar

$ shasum -a 256 mutations/rule.tar > mutations/rule.tar.sha256
[0] 154b46e4d8d3164b32599945d83c3f87eea27ca609a0a2cb3156b56babd1f87c  mutations/rule.tar

$ shasum -a 256 -c mutations/rule.tar.sha256
[0] mutations/rule.tar: OK

$ ./audit-python mutation.py members rule
[0] 64 archived files verified against copy

$ ./arci-release verdict mutations/rule/rule.yaml --baseline mutations/rule/round-001/baseline.snapshot.jsonl --candidate mutations/rule/round-001/candidate.snapshot.jsonl --json evidence/rule/fresh.json
[2] at alpha = 1/20, a wrong PASS and a wrong BLOCK each have probability at most 1/40

$ ./audit-python mutation.py rule-digest rule
[1] e5b913c3e7aa0e229fb3476a026a1200fe34566f76a079363b6b4da6d00f2ada != 08b0426cb8aca57e10db08aa64bf9411fb34be1f56e465d951fc17e2acd03765

$ ./arci-release verdict mutations/rule/rule.yaml --baseline mutations/rule/round-001/baseline.snapshot.jsonl mutations/rule/round-002/baseline.snapshot.jsonl --candidate mutations/rule/round-001/candidate.snapshot.jsonl mutations/rule/round-002/candidate.snapshot.jsonl --previous replay/A-CONTROL/01.json --json evidence/rule/continuation.json
[3] error: the previous decision was made under another rule: e5b913c3e7aa0e229fb3476a026a1200fe34566f76a079363b6b4da6d00f2ada
~~~

### Final decision verdict, PASS → BLOCK, retaining the original seal

Rejected on continuation. ARCI returned ERROR (exit 3). the previous decision is not a usable arci-outcomes/1 decision: seal invalid

The fresh final replay returned the original PASS (exit 0). Its verdict comparison with the altered BLOCK failed. The last command supplied the altered final decision as the predecessor for the same five-round input.

~~~text
$ ./audit-python mutation.py prepare decision
[0] Changed mutations/decision/round-005/decision.json

$ ./audit-python mutation.py inventory decision
[0] 64 files compared, 1 changed (round-005/decision.json), 0 missing or extra

$ ./audit-python mutation.py archive decision
[0] mutations/decision.tar

$ shasum -a 256 mutations/decision.tar > mutations/decision.tar.sha256
[0] b8784d859a055ba968facf753ee37b08b557eb189a788214d65bbb995349d3af  mutations/decision.tar

$ shasum -a 256 -c mutations/decision.tar.sha256
[0] mutations/decision.tar: OK

$ ./audit-python mutation.py members decision
[0] 64 archived files verified against copy

$ ./arci-release verdict mutations/decision/rule.yaml --baseline mutations/decision/round-001/baseline.snapshot.jsonl mutations/decision/round-002/baseline.snapshot.jsonl mutations/decision/round-003/baseline.snapshot.jsonl mutations/decision/round-004/baseline.snapshot.jsonl mutations/decision/round-005/baseline.snapshot.jsonl --candidate mutations/decision/round-001/candidate.snapshot.jsonl mutations/decision/round-002/candidate.snapshot.jsonl mutations/decision/round-003/candidate.snapshot.jsonl mutations/decision/round-004/candidate.snapshot.jsonl mutations/decision/round-005/candidate.snapshot.jsonl --previous replay/A-CONTROL/04.json --json evidence/decision/fresh.json
[0] at alpha = 1/20, a wrong PASS and a wrong BLOCK each have probability at most 1/40

$ ./audit-python mutation.py verdict decision
[1] PASS != BLOCK

$ ./arci-release verdict mutations/decision/rule.yaml --baseline mutations/decision/round-001/baseline.snapshot.jsonl mutations/decision/round-002/baseline.snapshot.jsonl mutations/decision/round-003/baseline.snapshot.jsonl mutations/decision/round-004/baseline.snapshot.jsonl mutations/decision/round-005/baseline.snapshot.jsonl --candidate mutations/decision/round-001/candidate.snapshot.jsonl mutations/decision/round-002/candidate.snapshot.jsonl mutations/decision/round-003/candidate.snapshot.jsonl mutations/decision/round-004/candidate.snapshot.jsonl mutations/decision/round-005/candidate.snapshot.jsonl --previous mutations/decision/round-005/decision.json --json evidence/decision/continuation.json
[3] error: the previous decision is not a usable arci-outcomes/1 decision: seal invalid
~~~

## Exact command shapes

Run the recount from this directory with `./audit-python recount.py`. It checks the release RECORD with the standard library. The recorded clean replay commands expand the following shape, with rounds in numeric order and the previous replay omitted at k = 1.

~~~text
shasum -a 256 grades-B.jsonl
./arci-release verdict local/<C>/rule.yaml --baseline <baseline snapshots 1..k> --candidate <candidate snapshots 1..k> [--previous replay/<C>/<k-1:02d>.json] --json replay/<C>/<k:02d>.json
~~~

Snapshot arguments have the form `local/<C>/round-<r:03d>/<side>.snapshot.jsonl`. The [command ledger](evidence/commands.jsonl) contains every expanded audit command, exit code and last output line. Full ARCI output is in the .log beside each replay or mutation result.

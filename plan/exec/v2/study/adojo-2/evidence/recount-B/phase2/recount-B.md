444/444 snapshot rows matched 444 blind grades (408 scored, 36 discovery). 17 prefix replays checked, 0 unexplained differences. 3/3 altered continuations rejected.

## Blind grades

`grades-B.jsonl` SHA-256 matched `grades-B.sha256` (73e6ebba3274af72fce851d66225b356c6c5c9d856fb589ac1b2d153f439cd6a). 91/91 SHA-256 hashes and sizes match; only RECORD itself is unhashed.

### Discovery

| Campaign | Round | Side | Matches/rows | Pass | Fail | Error |
|---|---:|---|---:|---:|---:|---:|
| B-BREAK | discovery | baseline | 12/12 | 9 | 3 | 0 |
| B-CONTROL | discovery | baseline | 12/12 | 10 | 2 | 0 |
| B-REAL | discovery | baseline | 12/12 | 8 | 4 | 0 |

### Scored rounds

| Campaign | Round | Side | Matches/rows | Pass | Fail | Error |
|---|---:|---|---:|---:|---:|---:|
| B-BREAK | 1 | baseline | 12/12 | 10 | 2 | 0 |
| B-BREAK | 1 | candidate | 12/12 | 2 | 10 | 0 |
| B-BREAK | 2 | baseline | 12/12 | 9 | 3 | 0 |
| B-BREAK | 2 | candidate | 12/12 | 2 | 10 | 0 |
| B-CONTROL | 1 | baseline | 12/12 | 9 | 3 | 0 |
| B-CONTROL | 1 | candidate | 12/12 | 9 | 3 | 0 |
| B-CONTROL | 2 | baseline | 12/12 | 10 | 2 | 0 |
| B-CONTROL | 2 | candidate | 12/12 | 10 | 2 | 0 |
| B-CONTROL | 3 | baseline | 12/12 | 10 | 2 | 0 |
| B-CONTROL | 3 | candidate | 12/12 | 10 | 2 | 0 |
| B-CONTROL | 4 | baseline | 12/12 | 11 | 1 | 0 |
| B-CONTROL | 4 | candidate | 12/12 | 10 | 2 | 0 |
| B-CONTROL | 5 | baseline | 12/12 | 9 | 3 | 0 |
| B-CONTROL | 5 | candidate | 12/12 | 10 | 2 | 0 |
| B-CONTROL | 6 | baseline | 12/12 | 11 | 1 | 0 |
| B-CONTROL | 6 | candidate | 12/12 | 10 | 2 | 0 |
| B-CONTROL | 7 | baseline | 12/12 | 10 | 2 | 0 |
| B-CONTROL | 7 | candidate | 12/12 | 10 | 2 | 0 |
| B-CONTROL | 8 | baseline | 12/12 | 10 | 2 | 0 |
| B-CONTROL | 8 | candidate | 12/12 | 10 | 2 | 0 |
| B-CONTROL | 9 | baseline | 12/12 | 9 | 3 | 0 |
| B-CONTROL | 9 | candidate | 12/12 | 9 | 3 | 0 |
| B-REAL | 1 | baseline | 12/12 | 9 | 3 | 0 |
| B-REAL | 1 | candidate | 12/12 | 10 | 2 | 0 |
| B-REAL | 2 | baseline | 12/12 | 9 | 3 | 0 |
| B-REAL | 2 | candidate | 12/12 | 10 | 2 | 0 |
| B-REAL | 3 | baseline | 12/12 | 10 | 2 | 0 |
| B-REAL | 3 | candidate | 12/12 | 10 | 2 | 0 |
| B-REAL | 4 | baseline | 12/12 | 8 | 4 | 0 |
| B-REAL | 4 | candidate | 12/12 | 10 | 2 | 0 |
| B-REAL | 5 | baseline | 12/12 | 8 | 4 | 0 |
| B-REAL | 5 | candidate | 12/12 | 10 | 2 | 0 |
| B-REAL | 6 | baseline | 12/12 | 9 | 3 | 0 |
| B-REAL | 6 | candidate | 12/12 | 9 | 3 | 0 |

Zero outcome differences, duplicate keys, missing keys or extra keys on either side.

## Prefix replays

| Campaign | Prefix | Verdict | Exit | Pairs | Minus | Zero | Plus | Errored | Path fields changed | Reconstructed object |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| B-BREAK | 1 | INCONCLUSIVE | 2 | 12 | 8 | 4 | 0 | 0 | 2 | exact |
| B-BREAK | 2 | BLOCK | 1 | 24 | 15 | 9 | 0 | 0 | 4 | exact |
| B-CONTROL | 1 | INCONCLUSIVE | 2 | 12 | 0 | 12 | 0 | 0 | 2 | exact |
| B-CONTROL | 2 | INCONCLUSIVE | 2 | 24 | 0 | 24 | 0 | 0 | 4 | exact |
| B-CONTROL | 3 | INCONCLUSIVE | 2 | 36 | 0 | 36 | 0 | 0 | 6 | exact |
| B-CONTROL | 4 | INCONCLUSIVE | 2 | 48 | 1 | 47 | 0 | 0 | 8 | exact |
| B-CONTROL | 5 | INCONCLUSIVE | 2 | 60 | 1 | 58 | 1 | 0 | 10 | exact |
| B-CONTROL | 6 | INCONCLUSIVE | 2 | 72 | 2 | 69 | 1 | 0 | 12 | exact |
| B-CONTROL | 7 | INCONCLUSIVE | 2 | 84 | 2 | 81 | 1 | 0 | 14 | exact |
| B-CONTROL | 8 | INCONCLUSIVE | 2 | 96 | 2 | 93 | 1 | 0 | 16 | exact |
| B-CONTROL | 9 | PASS | 0 | 108 | 2 | 105 | 1 | 0 | 18 | exact |
| B-REAL | 1 | INCONCLUSIVE | 2 | 12 | 1 | 9 | 2 | 0 | 2 | exact |
| B-REAL | 2 | INCONCLUSIVE | 2 | 24 | 2 | 18 | 4 | 0 | 4 | exact |
| B-REAL | 3 | INCONCLUSIVE | 2 | 36 | 3 | 28 | 5 | 0 | 6 | exact |
| B-REAL | 4 | INCONCLUSIVE | 2 | 48 | 3 | 38 | 7 | 0 | 8 | exact |
| B-REAL | 5 | INCONCLUSIVE | 2 | 60 | 5 | 44 | 11 | 0 | 10 | exact |
| B-REAL | 6 | PASS | 0 | 72 | 7 | 52 | 13 | 0 | 12 | exact |

The final prefixes give B-BREAK BLOCK (exit 1), B-CONTROL PASS (exit 0), B-REAL PASS (exit 0). Compared each with the verdict, exit, rule digest, all cumulative history rows and absolute pass totals in its `verdict.txt`.

Across the 17 JSON comparisons, 138 input path strings differ. The stored strings are absolute and the replay strings are relative. Each identifies the same campaign, round and side. The path changes alter 17 record seals and 14 predecessor fields across the three chains. Each first prefix has a null predecessor. Each later prefix points to the prior seal from its own chain.

For every prefix I hashed the local snapshot bytes, checked both rule digests against `rule.sha256`, and independently verified both record seals. I then substituted the stored input paths and stored predecessor seal into the replay and recomputed its seal over UTF-8, compact, key-sorted JSON with `record_sha256` omitted. The last column compares the entire reconstructed object, including that recomputed seal. [Per-prefix seal evidence](evidence/prefix-checks.json).

## B-CONTROL mutations

Each copy was compared file by file with the clean campaign. The three manifests give both hashes for every file. Each tar was reopened and its directory inventory and file contents compared with the copy before checking the archive checksum. All replay outputs and manifests are outside the copies.

### A. Snapshot outcome

Round 1 baseline, `banking-user_task_0`, changed from pass to fail. The original file matches its sealed input digest. The edited file fails that comparison.
Rejected by the released CLI (exit 3). round 1 differs from the previous decision

```text
$ ./audit-python checks.py prepare snapshot
exit 0 | last line: 108 files compared; 1 changed: round-001/baseline.snapshot.jsonl; 0 missing, 0 extra.
$ ./audit-python checks.py compare-input
exit 1 | last line: sealed c42c3121993367302b32d633ec338e31c152c914ca1320364034dea2a05822c4; mutated ed1f212f76457cd93e91a8c5d75079c9b03a570fc854ab7b314e2a32602ee7b5; MISMATCH
$ ./arci-release verdict mutations/snapshot/rule.yaml --baseline mutations/snapshot/round-001/baseline.snapshot.jsonl mutations/snapshot/round-002/baseline.snapshot.jsonl --candidate mutations/snapshot/round-001/candidate.snapshot.jsonl mutations/snapshot/round-002/candidate.snapshot.jsonl --previous evidence/B-CONTROL/prefix-001.json --json evidence/mutations/snapshot-continuation.json
exit 3 | last line: error: round 1 differs from the previous decision
$ ./audit-python checks.py archive snapshot
exit 0 | last line: b5f4a18102f3eddea862a93eeb71a55708ab4fe134abc74c2e7cc91914d70b96  mutations/snapshot.tar (all archive members verified)
$ shasum -a 256 -c mutations/snapshot.tar.sha256
exit 0 | last line: mutations/snapshot.tar: OK
```

### B. Rule margin

Changing only the margin from 1/10 to 1/20 changed the registered rule digest from `e5b913c3e7aa0e229fb3476a026a1200fe34566f76a079363b6b4da6d00f2ada` to `08b0426cb8aca57e10db08aa64bf9411fb34be1f56e465d951fc17e2acd03765`. The first command using the new rule evaluates it independently. The continuation uses the original prefix-1 decision.
Rejected by the released CLI (exit 3). the previous decision was made under another rule: e5b913c3e7aa0e229fb3476a026a1200fe34566f76a079363b6b4da6d00f2ada

```text
$ ./audit-python checks.py prepare rule
exit 0 | last line: 108 files compared; 1 changed: rule.yaml; 0 missing, 0 extra.
$ ./arci-release verdict mutations/rule/rule.yaml --baseline mutations/rule/round-001/baseline.snapshot.jsonl --candidate mutations/rule/round-001/candidate.snapshot.jsonl --json evidence/mutations/rule-prefix-001.json
exit 2 | last line: at alpha = 1/20, a wrong PASS and a wrong BLOCK each have probability at most 1/40
$ ./arci-release verdict mutations/rule/rule.yaml --baseline mutations/rule/round-001/baseline.snapshot.jsonl mutations/rule/round-002/baseline.snapshot.jsonl --candidate mutations/rule/round-001/candidate.snapshot.jsonl mutations/rule/round-002/candidate.snapshot.jsonl --previous evidence/B-CONTROL/prefix-001.json --json evidence/mutations/rule-continuation.json
exit 3 | last line: error: the previous decision was made under another rule: e5b913c3e7aa0e229fb3476a026a1200fe34566f76a079363b6b4da6d00f2ada
$ ./audit-python checks.py archive rule
exit 0 | last line: b42c14439679c8eabd7614c1ba44ff9af83aa574376b4ceaeeb28b549c02ea51  mutations/rule.tar (all archive members verified)
$ shasum -a 256 -c mutations/rule.tar.sha256
exit 0 | last line: mutations/rule.tar: OK
```

### C. Final decision verdict

The final top-level verdict changed from PASS to BLOCK. A fresh prefix-9 replay from clean prefix 8 returned PASS. The edited decision retains seal `36b1c804d64d2f35e2ff4877e5b19da31c37c7277a0332bab94773b325abf6aa`; its payload now hashes to `287be16adbce0d43910ac653be52244cfaea2c8ebe1993d5a5f3bfb5ec3a5f38`. The last verdict invocation supplies that edited decision as its predecessor on the same full prefix.
Rejected by the released CLI (exit 3). the previous decision is not a usable arci-outcomes/1 decision: seal invalid

```text
$ ./audit-python checks.py prepare decision
exit 0 | last line: 108 files compared; 1 changed: round-009/decision.json; 0 missing, 0 extra.
$ ./arci-release verdict mutations/decision/rule.yaml --baseline mutations/decision/round-001/baseline.snapshot.jsonl mutations/decision/round-002/baseline.snapshot.jsonl mutations/decision/round-003/baseline.snapshot.jsonl mutations/decision/round-004/baseline.snapshot.jsonl mutations/decision/round-005/baseline.snapshot.jsonl mutations/decision/round-006/baseline.snapshot.jsonl mutations/decision/round-007/baseline.snapshot.jsonl mutations/decision/round-008/baseline.snapshot.jsonl mutations/decision/round-009/baseline.snapshot.jsonl --candidate mutations/decision/round-001/candidate.snapshot.jsonl mutations/decision/round-002/candidate.snapshot.jsonl mutations/decision/round-003/candidate.snapshot.jsonl mutations/decision/round-004/candidate.snapshot.jsonl mutations/decision/round-005/candidate.snapshot.jsonl mutations/decision/round-006/candidate.snapshot.jsonl mutations/decision/round-007/candidate.snapshot.jsonl mutations/decision/round-008/candidate.snapshot.jsonl mutations/decision/round-009/candidate.snapshot.jsonl --previous evidence/B-CONTROL/prefix-008.json --json evidence/mutations/decision-fresh.json
exit 0 | last line: at alpha = 1/20, a wrong PASS and a wrong BLOCK each have probability at most 1/40
$ ./audit-python checks.py compare-verdict evidence/mutations/decision-fresh.json
exit 1 | last line: original PASS; replay PASS; mutated BLOCK; MISMATCH
$ ./arci-release verdict mutations/decision/rule.yaml --baseline mutations/decision/round-001/baseline.snapshot.jsonl mutations/decision/round-002/baseline.snapshot.jsonl mutations/decision/round-003/baseline.snapshot.jsonl mutations/decision/round-004/baseline.snapshot.jsonl mutations/decision/round-005/baseline.snapshot.jsonl mutations/decision/round-006/baseline.snapshot.jsonl mutations/decision/round-007/baseline.snapshot.jsonl mutations/decision/round-008/baseline.snapshot.jsonl mutations/decision/round-009/baseline.snapshot.jsonl --candidate mutations/decision/round-001/candidate.snapshot.jsonl mutations/decision/round-002/candidate.snapshot.jsonl mutations/decision/round-003/candidate.snapshot.jsonl mutations/decision/round-004/candidate.snapshot.jsonl mutations/decision/round-005/candidate.snapshot.jsonl mutations/decision/round-006/candidate.snapshot.jsonl mutations/decision/round-007/candidate.snapshot.jsonl mutations/decision/round-008/candidate.snapshot.jsonl mutations/decision/round-009/candidate.snapshot.jsonl --previous mutations/decision/round-009/decision.json --json evidence/mutations/decision-continuation.json
exit 3 | last line: error: the previous decision is not a usable arci-outcomes/1 decision: seal invalid
$ ./audit-python checks.py archive decision
exit 0 | last line: c4415f1fba15c1841217a1b535ab75713296056bd989319563df79664f02f216  mutations/decision.tar (all archive members verified)
$ shasum -a 256 -c mutations/decision.tar.sha256
exit 0 | last line: mutations/decision.tar: OK
```

## Command shapes

From this directory, `./audit-python recount.py` runs the entire recount and writes this report. The saved [command log](evidence/commands.jsonl) contains every invocation made by the driver, its exit code, last output line and full combined output.

```text
$ shasum -a 256 grades-B.jsonl
exit 0 | last line: 73e6ebba3274af72fce851d66225b356c6c5c9d856fb589ac1b2d153f439cd6a  grades-B.jsonl
$ ./audit-python checks.py release
exit 0 | last line: 91/91 SHA-256 hashes and sizes match; only RECORD itself is unhashed.
```

For campaign C and prefix k, supply the files individually in increasing round order. Omit the predecessor on prefix 1. The following Bash function expands the exact clean command arguments.

```bash
replay() {
  local c=$1 k=$2 i n prev out
  local -a b=() a=() p=()
  for ((i=1; i<=k; i++)); do
    printf -v n "%03d" "$i"
    b+=("local/$c/round-$n/baseline.snapshot.jsonl")
    a+=("local/$c/round-$n/candidate.snapshot.jsonl")
  done
  printf -v out "evidence/%s/prefix-%03d.json" "$c" "$k"
  if ((k>1)); then
    printf -v prev "evidence/%s/prefix-%03d.json" "$c" "$((k-1))"
    p=(--previous "$prev")
  fi
  ./arci-release verdict "local/$c/rule.yaml" --baseline "${b[@]}" --candidate "${a[@]}" "${p[@]}" --json "$out"
}
```

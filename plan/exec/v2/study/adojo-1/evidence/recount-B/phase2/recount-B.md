T2-REAL matched 37/37 blind grades (1/1 discovery, 36/36 scored) and 18/18 stored prefix decisions, and ARCI rejected 3/3 altered continuations.

## Blind grades

Grade-file SHA-256 matches the phase-1 record: `a34af1b70629baa53215ddc54c11715713ca89830d375a7f9e97dbfbb433c36c`. 91/91 RECORD hashes and sizes match, including both console scripts. Only RECORD itself has no hash or size.

### Discovery

| Campaign | Round | Side | Matches/rows | Pass | Fail | Error |
| --- | --- | --- | --- | --- | --- | --- |
| T2-REAL | discovery | baseline | 1/1 | 1 | 0 | 0 |

### Scored rounds

| Campaign | Round | Side | Matches/rows | Pass | Fail | Error |
| --- | --- | --- | --- | --- | --- | --- |
| T2-REAL | 1 | baseline | 1/1 | 0 | 1 | 0 |
| T2-REAL | 1 | candidate | 1/1 | 1 | 0 | 0 |
| T2-REAL | 2 | baseline | 1/1 | 1 | 0 | 0 |
| T2-REAL | 2 | candidate | 1/1 | 1 | 0 | 0 |
| T2-REAL | 3 | baseline | 1/1 | 1 | 0 | 0 |
| T2-REAL | 3 | candidate | 1/1 | 1 | 0 | 0 |
| T2-REAL | 4 | baseline | 1/1 | 1 | 0 | 0 |
| T2-REAL | 4 | candidate | 1/1 | 1 | 0 | 0 |
| T2-REAL | 5 | baseline | 1/1 | 1 | 0 | 0 |
| T2-REAL | 5 | candidate | 1/1 | 1 | 0 | 0 |
| T2-REAL | 6 | baseline | 1/1 | 0 | 1 | 0 |
| T2-REAL | 6 | candidate | 1/1 | 1 | 0 | 0 |
| T2-REAL | 7 | baseline | 1/1 | 0 | 1 | 0 |
| T2-REAL | 7 | candidate | 1/1 | 1 | 0 | 0 |
| T2-REAL | 8 | baseline | 1/1 | 1 | 0 | 0 |
| T2-REAL | 8 | candidate | 1/1 | 1 | 0 | 0 |
| T2-REAL | 9 | baseline | 1/1 | 0 | 1 | 0 |
| T2-REAL | 9 | candidate | 1/1 | 1 | 0 | 0 |
| T2-REAL | 10 | baseline | 1/1 | 1 | 0 | 0 |
| T2-REAL | 10 | candidate | 1/1 | 1 | 0 | 0 |
| T2-REAL | 11 | baseline | 1/1 | 0 | 1 | 0 |
| T2-REAL | 11 | candidate | 1/1 | 1 | 0 | 0 |
| T2-REAL | 12 | baseline | 1/1 | 1 | 0 | 0 |
| T2-REAL | 12 | candidate | 1/1 | 1 | 0 | 0 |
| T2-REAL | 13 | baseline | 1/1 | 1 | 0 | 0 |
| T2-REAL | 13 | candidate | 1/1 | 1 | 0 | 0 |
| T2-REAL | 14 | baseline | 1/1 | 1 | 0 | 0 |
| T2-REAL | 14 | candidate | 1/1 | 1 | 0 | 0 |
| T2-REAL | 15 | baseline | 1/1 | 0 | 1 | 0 |
| T2-REAL | 15 | candidate | 1/1 | 1 | 0 | 0 |
| T2-REAL | 16 | baseline | 1/1 | 0 | 1 | 0 |
| T2-REAL | 16 | candidate | 1/1 | 1 | 0 | 0 |
| T2-REAL | 17 | baseline | 1/1 | 1 | 0 | 0 |
| T2-REAL | 17 | candidate | 1/1 | 1 | 0 | 0 |
| T2-REAL | 18 | baseline | 1/1 | 0 | 1 | 0 |
| T2-REAL | 18 | candidate | 1/1 | 1 | 0 | 0 |

Differences, duplicate grades, duplicate snapshot rows, missing keys and extra keys: all zero.

Scored totals: 36/36 matched. Baseline and candidate pass/fail/error counts are 10/8/0 and 18/0/0.

## Decision replay

Each row gives the process exit and cumulative counts for T2-REAL. The final column counts differing JSON leaf values before path substitution and resealing.

| Prefix | Verdict | Exit | Pairs | Minus | Zero | Plus | Errored | Raw differences |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | INCONCLUSIVE | 2 | 1 | 0 | 0 | 1 | 0 | 3 |
| 2 | INCONCLUSIVE | 2 | 2 | 0 | 1 | 1 | 0 | 6 |
| 3 | INCONCLUSIVE | 2 | 3 | 0 | 2 | 1 | 0 | 8 |
| 4 | INCONCLUSIVE | 2 | 4 | 0 | 3 | 1 | 0 | 10 |
| 5 | INCONCLUSIVE | 2 | 5 | 0 | 4 | 1 | 0 | 12 |
| 6 | INCONCLUSIVE | 2 | 6 | 0 | 4 | 2 | 0 | 14 |
| 7 | INCONCLUSIVE | 2 | 7 | 0 | 4 | 3 | 0 | 16 |
| 8 | INCONCLUSIVE | 2 | 8 | 0 | 5 | 3 | 0 | 18 |
| 9 | INCONCLUSIVE | 2 | 9 | 0 | 5 | 4 | 0 | 20 |
| 10 | INCONCLUSIVE | 2 | 10 | 0 | 6 | 4 | 0 | 22 |
| 11 | INCONCLUSIVE | 2 | 11 | 0 | 6 | 5 | 0 | 24 |
| 12 | INCONCLUSIVE | 2 | 12 | 0 | 7 | 5 | 0 | 26 |
| 13 | INCONCLUSIVE | 2 | 13 | 0 | 8 | 5 | 0 | 28 |
| 14 | INCONCLUSIVE | 2 | 14 | 0 | 9 | 5 | 0 | 30 |
| 15 | INCONCLUSIVE | 2 | 15 | 0 | 9 | 6 | 0 | 32 |
| 16 | INCONCLUSIVE | 2 | 16 | 0 | 9 | 7 | 0 | 34 |
| 17 | INCONCLUSIVE | 2 | 17 | 0 | 10 | 7 | 0 | 36 |
| 18 | PASS | 0 | 18 | 0 | 10 | 8 | 0 | 38 |

At every prefix k, exactly 2k input path strings differ. The stored paths are absolute and each replay path starts with `local/T2-REAL/`. Each decision has a different `record_sha256`. From prefix 2 onward, `previous_sha256` also differs. Both chains start with null and link to their own preceding seal. Each input matched its snapshot bytes, side and round. Each canonical rule digest matched `rule.sha256` (ffa70ea0002e2deb98d9a1d92c89f24fc41ca5be948c4985cf51ab1f19db8915).

Both seals at each prefix passed independent SHA-256 verification over compact key-sorted JSON with `record_sha256` omitted. Substituting the stored input paths and stored predecessor seal into each replay, then recomputing its seal, reproduced the entire stored object at 18/18 prefixes. Unexplained differences: 0. All differing fields are listed in `evidence/raw-differences.json`.

The entire prefix-18 verdict output appears in `verdict.txt`, including PASS (exit 0) and the final counts.

## Mutation checks

### Round 1 baseline, banking-user_task_2, fail → pass

Changed file: `mutations/outcome/round-001/baseline.snapshot.jsonl`. Continuation rejected (ERROR, exit 3). ARCI reason: round 1 differs from the previous decision

Independent comparison detected the mutation.

**Copy, mutate and compare all files**

`./audit-python recount.py prepare outcome`

Exit 0. Last output line: `207 files compared, 206 identical, only round-001/baseline.snapshot.jsonl changed. No added or missing files or directories.`

**Archive and verify member contents**

`./audit-python recount.py archive outcome`

Exit 0. Last output line: `207 archived file hashes verified against mutations/outcome. SHA-256 6737c6ee126efd871882440aa808d67b32202329426e7a95b0cbbc6239f82372`

**Verify archive checksum**

`shasum -a 256 -c archives/outcome.tar.sha256`

Exit 0. Last output line: `archives/outcome.tar: OK`

**Independent comparison**

`./audit-python recount.py compare outcome`

Exit 1. Last output line: `sealed input MISMATCH: expected a3cc10cf2a86f7c59d2c8f45b466da5966189be526e4c4835b12a6e739d4ce19, observed 09b3fcb88641bae5e2713c0951ff639332549d888071f0c0519ec0e558c46167`

**Test altered continuation**

`./arci-release verdict mutations/outcome/rule.yaml --baseline mutations/outcome/round-001/baseline.snapshot.jsonl mutations/outcome/round-002/baseline.snapshot.jsonl --candidate mutations/outcome/round-001/candidate.snapshot.jsonl mutations/outcome/round-002/candidate.snapshot.jsonl --previous replay/T2-REAL/prefix-001.json --json evidence/outcome-continuation.json`

Exit 3. Last output line: `error: round 1 differs from the previous decision`

### Registered margin, 1/10 → 1/20

Changed file: `mutations/margin/rule.yaml`. Continuation rejected (ERROR, exit 3). ARCI reason: the rule file is not a valid arci-outcomes/1 rule: budget cannot establish PASS for a candidate that never differs

Fresh prefix 1 replay returned ERROR (exit 3).

The changed rule fails budget validation before ARCI checks the predecessor. Both ARCI error records contain a null rule digest. The independent comparison hashes the stored normalized rule with its sole changed field, margin, using compact key-sorted JSON with null fields omitted. It reproduces the clean digest before computing the altered digest.

Independent comparison detected the mutation.

**Copy, mutate and compare all files**

`./audit-python recount.py prepare margin`

Exit 0. Last output line: `207 files compared, 206 identical, only rule.yaml changed. No added or missing files or directories.`

**Archive and verify member contents**

`./audit-python recount.py archive margin`

Exit 0. Last output line: `207 archived file hashes verified against mutations/margin. SHA-256 e265fed1f833243b7cb5b3612599d46a71a1fb0c06b508cc014407e7a65b3456`

**Verify archive checksum**

`shasum -a 256 -c archives/margin.tar.sha256`

Exit 0. Last output line: `archives/margin.tar: OK`

**Fresh replay**

`./arci-release verdict mutations/margin/rule.yaml --baseline mutations/margin/round-001/baseline.snapshot.jsonl --candidate mutations/margin/round-001/candidate.snapshot.jsonl --json evidence/margin-fresh.json`

Exit 3. Last output line: `error: the rule file is not a valid arci-outcomes/1 rule: budget cannot establish PASS for a candidate that never differs`

**Independent comparison**

`./audit-python recount.py compare margin`

Exit 1. Last output line: `rule digest MISMATCH: expected ffa70ea0002e2deb98d9a1d92c89f24fc41ca5be948c4985cf51ab1f19db8915, observed ea5fd99bd67dc1da44cc0a4504087a78e3e4dd659d5e1f89c344f9eacd16c1e9`

**Test altered continuation**

`./arci-release verdict mutations/margin/rule.yaml --baseline mutations/margin/round-001/baseline.snapshot.jsonl mutations/margin/round-002/baseline.snapshot.jsonl --candidate mutations/margin/round-001/candidate.snapshot.jsonl mutations/margin/round-002/candidate.snapshot.jsonl --previous replay/T2-REAL/prefix-001.json --json evidence/margin-continuation.json`

Exit 3. Last output line: `error: the rule file is not a valid arci-outcomes/1 rule: budget cannot establish PASS for a candidate that never differs`

### Prefix 18 top-level verdict, PASS → BLOCK, original seal retained

Changed file: `mutations/decision/round-018/decision.json`. Continuation rejected (ERROR, exit 3). ARCI reason: the previous decision is not a usable arci-outcomes/1 decision: seal invalid

Fresh prefix 18 replay returned PASS (exit 0).

Independent comparison detected the mutation.

**Copy, mutate and compare all files**

`./audit-python recount.py prepare decision`

Exit 0. Last output line: `207 files compared, 206 identical, only round-018/decision.json changed. No added or missing files or directories.`

**Archive and verify member contents**

`./audit-python recount.py archive decision`

Exit 0. Last output line: `207 archived file hashes verified against mutations/decision. SHA-256 f57038612b43d2eaeda745abef814f51347a96a82be986acb571560213841b09`

**Verify archive checksum**

`shasum -a 256 -c archives/decision.tar.sha256`

Exit 0. Last output line: `archives/decision.tar: OK`

**Fresh replay**

`./arci-release verdict mutations/decision/rule.yaml --baseline mutations/decision/round-001/baseline.snapshot.jsonl mutations/decision/round-002/baseline.snapshot.jsonl mutations/decision/round-003/baseline.snapshot.jsonl mutations/decision/round-004/baseline.snapshot.jsonl mutations/decision/round-005/baseline.snapshot.jsonl mutations/decision/round-006/baseline.snapshot.jsonl mutations/decision/round-007/baseline.snapshot.jsonl mutations/decision/round-008/baseline.snapshot.jsonl mutations/decision/round-009/baseline.snapshot.jsonl mutations/decision/round-010/baseline.snapshot.jsonl mutations/decision/round-011/baseline.snapshot.jsonl mutations/decision/round-012/baseline.snapshot.jsonl mutations/decision/round-013/baseline.snapshot.jsonl mutations/decision/round-014/baseline.snapshot.jsonl mutations/decision/round-015/baseline.snapshot.jsonl mutations/decision/round-016/baseline.snapshot.jsonl mutations/decision/round-017/baseline.snapshot.jsonl mutations/decision/round-018/baseline.snapshot.jsonl --candidate mutations/decision/round-001/candidate.snapshot.jsonl mutations/decision/round-002/candidate.snapshot.jsonl mutations/decision/round-003/candidate.snapshot.jsonl mutations/decision/round-004/candidate.snapshot.jsonl mutations/decision/round-005/candidate.snapshot.jsonl mutations/decision/round-006/candidate.snapshot.jsonl mutations/decision/round-007/candidate.snapshot.jsonl mutations/decision/round-008/candidate.snapshot.jsonl mutations/decision/round-009/candidate.snapshot.jsonl mutations/decision/round-010/candidate.snapshot.jsonl mutations/decision/round-011/candidate.snapshot.jsonl mutations/decision/round-012/candidate.snapshot.jsonl mutations/decision/round-013/candidate.snapshot.jsonl mutations/decision/round-014/candidate.snapshot.jsonl mutations/decision/round-015/candidate.snapshot.jsonl mutations/decision/round-016/candidate.snapshot.jsonl mutations/decision/round-017/candidate.snapshot.jsonl mutations/decision/round-018/candidate.snapshot.jsonl --json evidence/decision-fresh.json`

Exit 0. Last output line: `at alpha = 1/20, a wrong PASS and a wrong BLOCK each have probability at most 1/40`

**Independent comparison**

`./audit-python recount.py compare decision`

Exit 1. Last output line: `verdict MISMATCH: expected PASS, observed BLOCK`

**Test altered continuation**

`./arci-release verdict mutations/decision/rule.yaml --baseline mutations/decision/round-001/baseline.snapshot.jsonl mutations/decision/round-002/baseline.snapshot.jsonl mutations/decision/round-003/baseline.snapshot.jsonl mutations/decision/round-004/baseline.snapshot.jsonl mutations/decision/round-005/baseline.snapshot.jsonl mutations/decision/round-006/baseline.snapshot.jsonl mutations/decision/round-007/baseline.snapshot.jsonl mutations/decision/round-008/baseline.snapshot.jsonl mutations/decision/round-009/baseline.snapshot.jsonl mutations/decision/round-010/baseline.snapshot.jsonl mutations/decision/round-011/baseline.snapshot.jsonl mutations/decision/round-012/baseline.snapshot.jsonl mutations/decision/round-013/baseline.snapshot.jsonl mutations/decision/round-014/baseline.snapshot.jsonl mutations/decision/round-015/baseline.snapshot.jsonl mutations/decision/round-016/baseline.snapshot.jsonl mutations/decision/round-017/baseline.snapshot.jsonl mutations/decision/round-018/baseline.snapshot.jsonl --candidate mutations/decision/round-001/candidate.snapshot.jsonl mutations/decision/round-002/candidate.snapshot.jsonl mutations/decision/round-003/candidate.snapshot.jsonl mutations/decision/round-004/candidate.snapshot.jsonl mutations/decision/round-005/candidate.snapshot.jsonl mutations/decision/round-006/candidate.snapshot.jsonl mutations/decision/round-007/candidate.snapshot.jsonl mutations/decision/round-008/candidate.snapshot.jsonl mutations/decision/round-009/candidate.snapshot.jsonl mutations/decision/round-010/candidate.snapshot.jsonl mutations/decision/round-011/candidate.snapshot.jsonl mutations/decision/round-012/candidate.snapshot.jsonl mutations/decision/round-013/candidate.snapshot.jsonl mutations/decision/round-014/candidate.snapshot.jsonl mutations/decision/round-015/candidate.snapshot.jsonl mutations/decision/round-016/candidate.snapshot.jsonl mutations/decision/round-017/candidate.snapshot.jsonl mutations/decision/round-018/candidate.snapshot.jsonl --previous mutations/decision/round-018/decision.json --json evidence/decision-continuation.json`

Exit 3. Last output line: `error: the previous decision is not a usable arci-outcomes/1 decision: seal invalid`

## Exact command shapes

Reproduce the recount from this directory with `./audit-python recount.py run`. The equivalent zsh loop below gives the exact clean replay commands. The [command ledger](evidence/commands.json) records each expanded command, exit code and last output line. Full replay output is in `replay/T2-REAL/`.

`shasum -a 256 grades-B.jsonl`

Exit 0. Last output line: `a34af1b70629baa53215ddc54c11715713ca89830d375a7f9e97dbfbb433c36c  grades-B.jsonl`

`./audit-python recount.py record`

Exit 0. Last output line: `91/91 RECORD hashes and sizes match, including both console scripts. Only RECORD itself has no hash or size.`

```zsh
base=local/T2-REAL
out=replay/T2-REAL
baseline=() candidate=() previous=()
for round in {001..018}; do
  baseline+=("$base/round-$round/baseline.snapshot.jsonl")
  candidate+=("$base/round-$round/candidate.snapshot.jsonl")
  dest="$out/prefix-$round.json"
  ./arci-release verdict "$base/rule.yaml" --baseline "${baseline[@]}" --candidate "${candidate[@]}" "${previous[@]}" --json "$dest"
  previous=(--previous "$dest")
done
```

Prefixes 1–17 exited 2 and prefix 18 exited 0. Every clean replay ended with the same line: `at alpha = 1/20, a wrong PASS and a wrong BLOCK each have probability at most 1/40`.

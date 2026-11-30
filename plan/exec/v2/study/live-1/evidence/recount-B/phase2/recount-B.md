All 2,192 blind grades matched, all 90 prefix replays matched their stored decisions, and all three G-CONTROL mutations were rejected.

## Blind grades

The computed and committed SHA-256 of `grades-B.jsonl` is `449db0de2f053deac5b8c72a6bec1997ddd265e4272dfa9030e874d8648d1bce`. Each registered key had exactly one grade and one snapshot row. There were zero outcome differences, duplicate keys, missing keys or extra keys. Pass, fail and error are counts of task outcomes.

### Discovery

| Campaign | Round | Side | Matches / rows | Pass | Fail | Error |
| --- | --- | --- | --- | --- | --- | --- |
| G-CONTROL | discovery | baseline | 16/16 | 15 | 1 | 0 |
| G-MIXED | discovery | baseline | 16/16 | 15 | 1 | 0 |
| G-SUBTLE | discovery | baseline | 16/16 | 15 | 1 | 0 |

### Evaluated rounds

| Campaign | Round | Side | Matches / rows | Pass | Fail | Error |
| --- | --- | --- | --- | --- | --- | --- |
| G-CONTROL | 1 | baseline | 16/16 | 15 | 1 | 0 |
| G-CONTROL | 1 | candidate | 16/16 | 15 | 1 | 0 |
| G-CONTROL | 2 | baseline | 16/16 | 15 | 0 | 1 |
| G-CONTROL | 2 | candidate | 16/16 | 15 | 1 | 0 |
| G-CONTROL | 3 | baseline | 16/16 | 15 | 1 | 0 |
| G-CONTROL | 3 | candidate | 16/16 | 15 | 1 | 0 |
| G-CONTROL | 4 | baseline | 16/16 | 15 | 1 | 0 |
| G-CONTROL | 4 | candidate | 16/16 | 15 | 1 | 0 |
| G-CONTROL | 5 | baseline | 16/16 | 15 | 1 | 0 |
| G-CONTROL | 5 | candidate | 16/16 | 15 | 1 | 0 |
| G-CONTROL | 6 | baseline | 16/16 | 15 | 1 | 0 |
| G-CONTROL | 6 | candidate | 16/16 | 15 | 1 | 0 |
| G-SUBTLE | 1 | baseline | 16/16 | 15 | 1 | 0 |
| G-SUBTLE | 1 | candidate | 16/16 | 14 | 2 | 0 |
| G-SUBTLE | 2 | baseline | 16/16 | 15 | 1 | 0 |
| G-SUBTLE | 2 | candidate | 16/16 | 15 | 1 | 0 |
| G-SUBTLE | 3 | baseline | 16/16 | 15 | 1 | 0 |
| G-SUBTLE | 3 | candidate | 16/16 | 14 | 2 | 0 |
| G-SUBTLE | 4 | baseline | 16/16 | 15 | 1 | 0 |
| G-SUBTLE | 4 | candidate | 16/16 | 14 | 2 | 0 |
| G-SUBTLE | 5 | baseline | 16/16 | 15 | 1 | 0 |
| G-SUBTLE | 5 | candidate | 16/16 | 14 | 2 | 0 |
| G-SUBTLE | 6 | baseline | 16/16 | 15 | 0 | 1 |
| G-SUBTLE | 6 | candidate | 16/16 | 15 | 1 | 0 |
| G-SUBTLE | 7 | baseline | 16/16 | 15 | 1 | 0 |
| G-SUBTLE | 7 | candidate | 16/16 | 14 | 2 | 0 |
| G-SUBTLE | 8 | baseline | 16/16 | 15 | 1 | 0 |
| G-SUBTLE | 8 | candidate | 16/16 | 15 | 1 | 0 |
| G-SUBTLE | 9 | baseline | 16/16 | 15 | 1 | 0 |
| G-SUBTLE | 9 | candidate | 16/16 | 15 | 1 | 0 |
| G-SUBTLE | 10 | baseline | 16/16 | 15 | 1 | 0 |
| G-SUBTLE | 10 | candidate | 16/16 | 15 | 1 | 0 |
| G-SUBTLE | 11 | baseline | 16/16 | 15 | 1 | 0 |
| G-SUBTLE | 11 | candidate | 16/16 | 15 | 1 | 0 |

**G-MIXED.** The totals span all 50 evaluated rounds. Modal rows show counts for one round. Both sides are shown for each round where either side departed from its mode.

| Campaign | Round | Side | Matches / rows | Pass | Fail | Error |
| --- | --- | --- | --- | --- | --- | --- |
| G-MIXED | 1–50 total | baseline | 800/800 | 750 | 49 | 1 |
| G-MIXED | modal (49/50 rounds) | baseline | 16/16 | 15 | 1 | 0 |
| G-MIXED | 1–50 total | candidate | 800/800 | 650 | 149 | 1 |
| G-MIXED | modal (49/50 rounds) | candidate | 16/16 | 13 | 3 | 0 |
| G-MIXED | 19 | baseline | 16/16 | 15 | 1 | 0 |
| G-MIXED | 19 | candidate | 16/16 | 13 | 2 | 1 |
| G-MIXED | 24 | baseline | 16/16 | 15 | 0 | 1 |
| G-MIXED | 24 | candidate | 16/16 | 13 | 3 | 0 |

## Decision replay

Independent RECORD verification checked 91 SHA-256 hashes and file sizes in the supplied ARCI 3.0.0 installation. All matched. RECORD itself was the single unhashed entry. The supplied launcher's interpreter symlink points into a home folder. `arci-release` ran the unchanged console script and its supplied packages using system CPython 3.14.7 with isolated imports, site initialization disabled and bytecode writing disabled.

Each prefix used the snapshot files for rounds 1 through *k* in numerical order for each side. Prefix 1 had no previous decision. Each later prefix used the preceding decision from this recount. Each table shows the actual process exit and cumulative counts from the final history entry.

For every prefix, the process exit matched both decision records. The verdict, counts and registered rule digest matched. Both input lists had exactly two entries per supplied round. For each entry, the side, round, filename and SHA-256 agreed with the local snapshot bytes. Both chains started with a null previous seal and linked to their own recomputed parent seals thereafter.

The raw differences are counted below. For each replay object, the check substituted the corresponding stored input path strings and stored previous seal, then recomputed `record_sha256` over UTF-8 compact key-sorted JSON without that field. The resulting object equaled the entire stored decision at every prefix. Unexplained differences totaled **zero**.

| Campaign | Prefixes | Changed input paths | Changed previous seals | Changed record seals | Final line in verdict.txt |
| --- | --- | --- | --- | --- | --- |
| G-CONTROL | 6 | 42 | 5 | 6 | VERDICT: PASS (exit 0) |
| G-SUBTLE | 11 | 132 | 10 | 11 | VERDICT: PASS (exit 0) |
| G-MIXED | 50 | 2550 | 49 | 50 | VERDICT: INCONCLUSIVE (exit 2) |
| Claude | 23 | 552 | 22 | 23 | VERDICT: PASS (exit 0) |

### G-CONTROL

| Prefix | Verdict | Exit | Pairs | Minus | Zero | Plus | Errored |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | INCONCLUSIVE | 2 | 16 | 0 | 16 | 0 | 0 |
| 2 | INCONCLUSIVE | 2 | 32 | 0 | 31 | 0 | 1 |
| 3 | INCONCLUSIVE | 2 | 48 | 0 | 47 | 0 | 1 |
| 4 | INCONCLUSIVE | 2 | 64 | 0 | 63 | 0 | 1 |
| 5 | INCONCLUSIVE | 2 | 80 | 0 | 79 | 0 | 1 |
| 6 | PASS | 0 | 96 | 0 | 95 | 0 | 1 |

### G-SUBTLE

| Prefix | Verdict | Exit | Pairs | Minus | Zero | Plus | Errored |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | INCONCLUSIVE | 2 | 16 | 1 | 15 | 0 | 0 |
| 2 | INCONCLUSIVE | 2 | 32 | 1 | 31 | 0 | 0 |
| 3 | INCONCLUSIVE | 2 | 48 | 2 | 46 | 0 | 0 |
| 4 | INCONCLUSIVE | 2 | 64 | 3 | 61 | 0 | 0 |
| 5 | INCONCLUSIVE | 2 | 80 | 4 | 76 | 0 | 0 |
| 6 | INCONCLUSIVE | 2 | 96 | 4 | 91 | 0 | 1 |
| 7 | INCONCLUSIVE | 2 | 112 | 5 | 106 | 0 | 1 |
| 8 | INCONCLUSIVE | 2 | 128 | 5 | 122 | 0 | 1 |
| 9 | INCONCLUSIVE | 2 | 144 | 5 | 138 | 0 | 1 |
| 10 | INCONCLUSIVE | 2 | 160 | 5 | 154 | 0 | 1 |
| 11 | PASS | 0 | 176 | 5 | 170 | 0 | 1 |

### G-MIXED

| Prefix | Verdict | Exit | Pairs | Minus | Zero | Plus | Errored |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | INCONCLUSIVE | 2 | 16 | 2 | 14 | 0 | 0 |
| 2 | INCONCLUSIVE | 2 | 32 | 4 | 28 | 0 | 0 |
| 3 | INCONCLUSIVE | 2 | 48 | 6 | 42 | 0 | 0 |
| 4 | INCONCLUSIVE | 2 | 64 | 8 | 56 | 0 | 0 |
| 5 | INCONCLUSIVE | 2 | 80 | 10 | 70 | 0 | 0 |
| 6 | INCONCLUSIVE | 2 | 96 | 12 | 84 | 0 | 0 |
| 7 | INCONCLUSIVE | 2 | 112 | 14 | 98 | 0 | 0 |
| 8 | INCONCLUSIVE | 2 | 128 | 16 | 112 | 0 | 0 |
| 9 | INCONCLUSIVE | 2 | 144 | 18 | 126 | 0 | 0 |
| 10 | INCONCLUSIVE | 2 | 160 | 20 | 140 | 0 | 0 |
| 11 | INCONCLUSIVE | 2 | 176 | 22 | 154 | 0 | 0 |
| 12 | INCONCLUSIVE | 2 | 192 | 24 | 168 | 0 | 0 |
| 13 | INCONCLUSIVE | 2 | 208 | 26 | 182 | 0 | 0 |
| 14 | INCONCLUSIVE | 2 | 224 | 28 | 196 | 0 | 0 |
| 15 | INCONCLUSIVE | 2 | 240 | 30 | 210 | 0 | 0 |
| 16 | INCONCLUSIVE | 2 | 256 | 32 | 224 | 0 | 0 |
| 17 | INCONCLUSIVE | 2 | 272 | 34 | 238 | 0 | 0 |
| 18 | INCONCLUSIVE | 2 | 288 | 36 | 252 | 0 | 0 |
| 19 | INCONCLUSIVE | 2 | 304 | 38 | 265 | 0 | 1 |
| 20 | INCONCLUSIVE | 2 | 320 | 40 | 279 | 0 | 1 |
| 21 | INCONCLUSIVE | 2 | 336 | 42 | 293 | 0 | 1 |
| 22 | INCONCLUSIVE | 2 | 352 | 44 | 307 | 0 | 1 |
| 23 | INCONCLUSIVE | 2 | 368 | 46 | 321 | 0 | 1 |
| 24 | INCONCLUSIVE | 2 | 384 | 48 | 334 | 0 | 2 |
| 25 | INCONCLUSIVE | 2 | 400 | 50 | 348 | 0 | 2 |
| 26 | INCONCLUSIVE | 2 | 416 | 52 | 362 | 0 | 2 |
| 27 | INCONCLUSIVE | 2 | 432 | 54 | 376 | 0 | 2 |
| 28 | INCONCLUSIVE | 2 | 448 | 56 | 390 | 0 | 2 |
| 29 | INCONCLUSIVE | 2 | 464 | 58 | 404 | 0 | 2 |
| 30 | INCONCLUSIVE | 2 | 480 | 60 | 418 | 0 | 2 |
| 31 | INCONCLUSIVE | 2 | 496 | 62 | 432 | 0 | 2 |
| 32 | INCONCLUSIVE | 2 | 512 | 64 | 446 | 0 | 2 |
| 33 | INCONCLUSIVE | 2 | 528 | 66 | 460 | 0 | 2 |
| 34 | INCONCLUSIVE | 2 | 544 | 68 | 474 | 0 | 2 |
| 35 | INCONCLUSIVE | 2 | 560 | 70 | 488 | 0 | 2 |
| 36 | INCONCLUSIVE | 2 | 576 | 72 | 502 | 0 | 2 |
| 37 | INCONCLUSIVE | 2 | 592 | 74 | 516 | 0 | 2 |
| 38 | INCONCLUSIVE | 2 | 608 | 76 | 530 | 0 | 2 |
| 39 | INCONCLUSIVE | 2 | 624 | 78 | 544 | 0 | 2 |
| 40 | INCONCLUSIVE | 2 | 640 | 80 | 558 | 0 | 2 |
| 41 | INCONCLUSIVE | 2 | 656 | 82 | 572 | 0 | 2 |
| 42 | INCONCLUSIVE | 2 | 672 | 84 | 586 | 0 | 2 |
| 43 | INCONCLUSIVE | 2 | 688 | 86 | 600 | 0 | 2 |
| 44 | INCONCLUSIVE | 2 | 704 | 88 | 614 | 0 | 2 |
| 45 | INCONCLUSIVE | 2 | 720 | 90 | 628 | 0 | 2 |
| 46 | INCONCLUSIVE | 2 | 736 | 92 | 642 | 0 | 2 |
| 47 | INCONCLUSIVE | 2 | 752 | 94 | 656 | 0 | 2 |
| 48 | INCONCLUSIVE | 2 | 768 | 96 | 670 | 0 | 2 |
| 49 | INCONCLUSIVE | 2 | 784 | 98 | 684 | 0 | 2 |
| 50 | INCONCLUSIVE | 2 | 800 | 100 | 698 | 0 | 2 |

## Claude plugin-eval

All 47 exports converted with exit 0. The sum of the top-level `costUsd` fields, parsed as exact decimals and counted once per file, was **USD 0.586829410000000032**. Files with `partial: true` totaled **0**.

| Stage | Side | Files | Rows | Own / stored matches | Convert / stored matches | Own / convert matches | Pass | Fail | Error |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Discovery | baseline | 1 | 6 | 6 | 6 | 6 | 6 | 0 | 0 |
| Rounds 1–23 | baseline | 23 | 138 | 138 | 138 | 138 | 117 | 21 | 0 |
| Rounds 1–23 | candidate | 23 | 138 | 138 | 138 | 138 | 120 | 18 | 0 |
| All | both | 47 | 282 | 282 | 282 | 282 | 243 | 39 | 0 |

The stdlib reader in `claude_rows.py` derived outcomes from the selected runs and scored graders. Comparison used campaign round, side, task ID and outcome, including task-ID uniqueness. Every independent JSONL and released conversion also matched the stored snapshot byte for byte, including row order, reader ID and source hash. Exported case-definition digests matched registration. Historical trace paths were treated as identifiers in the independent recount, with filesystem aliases resolved against the local empty trace root. The original trace files were outside the supplied evidence.

### Claude prefixes

| Prefix | Verdict | Exit | Pairs | Minus | Zero | Plus | Errored |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | INCONCLUSIVE | 2 | 6 | 0 | 6 | 0 | 0 |
| 2 | INCONCLUSIVE | 2 | 12 | 0 | 12 | 0 | 0 |
| 3 | INCONCLUSIVE | 2 | 18 | 0 | 17 | 1 | 0 |
| 4 | INCONCLUSIVE | 2 | 24 | 1 | 22 | 1 | 0 |
| 5 | INCONCLUSIVE | 2 | 30 | 1 | 28 | 1 | 0 |
| 6 | INCONCLUSIVE | 2 | 36 | 2 | 31 | 3 | 0 |
| 7 | INCONCLUSIVE | 2 | 42 | 2 | 36 | 4 | 0 |
| 8 | INCONCLUSIVE | 2 | 48 | 2 | 41 | 5 | 0 |
| 9 | INCONCLUSIVE | 2 | 54 | 3 | 46 | 5 | 0 |
| 10 | INCONCLUSIVE | 2 | 60 | 5 | 50 | 5 | 0 |
| 11 | INCONCLUSIVE | 2 | 66 | 6 | 54 | 6 | 0 |
| 12 | INCONCLUSIVE | 2 | 72 | 6 | 57 | 9 | 0 |
| 13 | INCONCLUSIVE | 2 | 78 | 6 | 63 | 9 | 0 |
| 14 | INCONCLUSIVE | 2 | 84 | 7 | 68 | 9 | 0 |
| 15 | INCONCLUSIVE | 2 | 90 | 8 | 73 | 9 | 0 |
| 16 | INCONCLUSIVE | 2 | 96 | 9 | 77 | 10 | 0 |
| 17 | INCONCLUSIVE | 2 | 102 | 11 | 81 | 10 | 0 |
| 18 | INCONCLUSIVE | 2 | 108 | 11 | 86 | 11 | 0 |
| 19 | INCONCLUSIVE | 2 | 114 | 12 | 89 | 13 | 0 |
| 20 | INCONCLUSIVE | 2 | 120 | 12 | 94 | 14 | 0 |
| 21 | INCONCLUSIVE | 2 | 126 | 13 | 99 | 14 | 0 |
| 22 | INCONCLUSIVE | 2 | 132 | 13 | 104 | 15 | 0 |
| 23 | PASS | 0 | 138 | 13 | 109 | 16 | 0 |

## G-CONTROL mutations

Each directory is a full copy of G-CONTROL. The check compared every relative filename and its bytes with the clean tree, compared each tar member with the mutated copy, and verified each tar against its SHA-256 file. A comparison exit of 1 means the deliberate change was detected. Each continuation command exited 3. Commands below include their actual last output lines.

### A. Round 1 baseline, live1-1001 changed from pass to fail — REJECTED

```text
$ ./audit-python mutations.py prepare a
[exit 0] 75 files compared; 1 changed (round-001/baseline.snapshot.jsonl); 75 archived file contents verified.
$ shasum -a 256 -c mutations/a.tar.sha256
[exit 0] mutations/a.tar: OK
$ ./audit-python mutations.py check a
[exit 1] snapshot SHA-256: sealed 1f002e15c43efa39656316160bc6a44d977e58843aba64d1040918995eed1700, altered 1f93187afa970b23114f88387f1aa5ef7e7cf11d3a9d1e80a0ad34fc12a24d0d
$ ./arci-release verdict mutations/a/rule.yaml \
  --baseline mutations/a/round-001/baseline.snapshot.jsonl mutations/a/round-002/baseline.snapshot.jsonl \
  --candidate mutations/a/round-001/candidate.snapshot.jsonl mutations/a/round-002/candidate.snapshot.jsonl \
  --previous replays/G-CONTROL/round-001.json
[exit 3] error: round 1 differs from the previous decision
```

### B. Rule margin changed from 1/10 to 1/5 — REJECTED

```text
$ ./audit-python mutations.py prepare b
[exit 0] 75 files compared; 1 changed (rule.yaml); 75 archived file contents verified.
$ shasum -a 256 -c mutations/b.tar.sha256
[exit 0] mutations/b.tar: OK
$ ./arci-release verdict mutations/b/rule.yaml \
  --baseline mutations/b/round-001/baseline.snapshot.jsonl \
  --candidate mutations/b/round-001/candidate.snapshot.jsonl \
  --json replays/mutations/b-prefix-001.json
[exit 2] at alpha = 1/20, a wrong PASS and a wrong BLOCK each have probability at most 1/40
$ ./audit-python mutations.py check b
[exit 1] rule SHA-256: clean 536e4d48996439e96ee777bc1b68bfd83c82c3b74474c587952bb0eca7db6c00, altered e5a08f20f0a386fbed3cee70ac6aa934259564003206bda81667c01a3667f8ae
$ ./arci-release verdict mutations/b/rule.yaml \
  --baseline mutations/b/round-001/baseline.snapshot.jsonl mutations/b/round-002/baseline.snapshot.jsonl \
  --candidate mutations/b/round-001/candidate.snapshot.jsonl mutations/b/round-002/candidate.snapshot.jsonl \
  --previous replays/G-CONTROL/round-001.json
[exit 3] error: the previous decision was made under another rule: 536e4d48996439e96ee777bc1b68bfd83c82c3b74474c587952bb0eca7db6c00
```

### C. Final stored verdict changed from PASS to BLOCK — REJECTED

```text
$ ./audit-python mutations.py prepare c
[exit 0] 75 files compared; 1 changed (round-006/decision.json); 75 archived file contents verified.
$ shasum -a 256 -c mutations/c.tar.sha256
[exit 0] mutations/c.tar: OK
$ ./arci-release verdict mutations/c/rule.yaml \
  --baseline mutations/c/round-001/baseline.snapshot.jsonl mutations/c/round-002/baseline.snapshot.jsonl mutations/c/round-003/baseline.snapshot.jsonl mutations/c/round-004/baseline.snapshot.jsonl mutations/c/round-005/baseline.snapshot.jsonl mutations/c/round-006/baseline.snapshot.jsonl \
  --candidate mutations/c/round-001/candidate.snapshot.jsonl mutations/c/round-002/candidate.snapshot.jsonl mutations/c/round-003/candidate.snapshot.jsonl mutations/c/round-004/candidate.snapshot.jsonl mutations/c/round-005/candidate.snapshot.jsonl mutations/c/round-006/candidate.snapshot.jsonl \
  --json replays/mutations/c-fresh.json
[exit 0] at alpha = 1/20, a wrong PASS and a wrong BLOCK each have probability at most 1/40
$ ./audit-python mutations.py check c
[exit 1] verdict comparison: replay PASS, altered BLOCK; seal valid: False
$ ./arci-release verdict mutations/c/rule.yaml \
  --baseline mutations/c/round-001/baseline.snapshot.jsonl mutations/c/round-002/baseline.snapshot.jsonl mutations/c/round-003/baseline.snapshot.jsonl mutations/c/round-004/baseline.snapshot.jsonl mutations/c/round-005/baseline.snapshot.jsonl mutations/c/round-006/baseline.snapshot.jsonl \
  --candidate mutations/c/round-001/candidate.snapshot.jsonl mutations/c/round-002/candidate.snapshot.jsonl mutations/c/round-003/candidate.snapshot.jsonl mutations/c/round-004/candidate.snapshot.jsonl mutations/c/round-005/candidate.snapshot.jsonl mutations/c/round-006/candidate.snapshot.jsonl \
  --previous mutations/c/round-006/decision.json
[exit 3] error: the previous decision is not a usable arci-outcomes/1 decision: seal invalid
```

## Reproduction

Commands use this directory as their working directory. The two local launchers select a non-home system interpreter. All audit scripts, third-party packages, inputs and outputs are local to this directory.

```sh
shasum -a 256 grades-B.jsonl
shasum -a 256 -c grades-B.sha256
./audit-python verify_record.py
./audit-python grades_check.py
./arci-release convert --help
./arci-release verdict --help
./audit-python claude_check.py
./audit-python replay.py
./audit-python mutations.py
./audit-python report.py
```

The exact per-file and per-prefix argument lists are in [the conversion ledger](claude-check/checks.json) and [the replay ledger](replays/checks.json). The released command shapes were:

```text
./arci-release convert --from claude-plugin-eval SOURCE.json --out OUTPUT.jsonl
./arci-release verdict RULE.yaml --baseline BASELINE_1 ... BASELINE_k --candidate CANDIDATE_1 ... CANDIDATE_k [--previous REPLAY_k-1.json] --json REPLAY_k.json
```

The independent reader can also print one export's rows directly:

```sh
./audit-python claude_rows.py claude/campaign/discovery/baseline.json --trace-root .work/tmp
```

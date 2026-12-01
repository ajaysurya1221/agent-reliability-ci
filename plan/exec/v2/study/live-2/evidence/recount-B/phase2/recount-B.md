# Live-2 recount B, phase 2

## Integrity checks

Blind grades SHA-256: `71cd6676b36ce7ecd0a4420441dbe4dc4c861d8e93e4d465dd8e047a3e95de4d`. Expected `71cd6676b36ce7ecd0a4420441dbe4dc4c861d8e93e4d465dd8e047a3e95de4d`.

| Distribution | Released 3.0.0 hashes matched | 3.5.0 RC hashes matched |
|---|---:|---:|
| agent_reliability_ci-3.0.0 / agent_reliability_ci-3.5.0 | 91 | 99 |
| annotated_types-0.8.0 | 8 | 8 |
| pydantic-2.14.4 | 113 | 113 |
| pydantic_core-2.50.5 | 12 | 12 |
| pyyaml-6.0.4 | 25 | 25 |
| typing_extensions-4.16.0 | 6 | 6 |
| typing_inspection-0.4.5 | 10 | 10 |
| **Total** | **265** | **273** |

Unhashed RECORD entries omitted by design: 7 released, 7 RC. Every hashed entry was checked against its specified algorithm and listed size.

Integrity differences: none.

## Blind grades and verdict replays

**4,784 matching grades**, comprising 240 discovery grades and 4,544 evaluated grades. **142/142 matching round decisions**.

| Campaign | Discovery matches | Evaluated baseline matches | Evaluated candidate matches | Prefixes matched / replayed | Final verdict | Stop round | Exit |
|---|---:|---:|---:|---:|---|---:|---:|
| G-PLANTED | 16 | 160 | 160 | 10/10 | BLOCK | 10 | 1 |
| Q9-FLOOR | 16 | 80 | 80 | 5/5 | BLOCK | 5 | 1 |
| G-MIXED-CRIT | 16 | 208 | 208 | 13/13 | BLOCK | 13 | 1 |
| Q4-NULL-01 | 16 | 160 | 160 | 10/10 | INCONCLUSIVE | 10 | 2 |
| Q4-NULL-02 | 16 | 160 | 160 | 10/10 | PASS | 10 | 0 |
| Q4-NULL-03 | 16 | 160 | 160 | 10/10 | INCONCLUSIVE | 10 | 2 |
| Q4-NULL-04 | 16 | 160 | 160 | 10/10 | INCONCLUSIVE | 10 | 2 |
| Q4-NULL-05 | 16 | 160 | 160 | 10/10 | INCONCLUSIVE | 10 | 2 |
| Q4-NULL-06 | 16 | 64 | 64 | 4/4 | PASS | 4 | 0 |
| Q4-NULL-07 | 16 | 160 | 160 | 10/10 | INCONCLUSIVE | 10 | 2 |
| Q4-NULL-08 | 16 | 160 | 160 | 10/10 | INCONCLUSIVE | 10 | 2 |
| Q4-NULL-09 | 16 | 160 | 160 | 10/10 | INCONCLUSIVE | 10 | 2 |
| Q4-NULL-10 | 16 | 160 | 160 | 10/10 | INCONCLUSIVE | 10 | 2 |
| Q4-NULL-11 | 16 | 160 | 160 | 10/10 | INCONCLUSIVE | 10 | 2 |
| Q4-NULL-12 | 16 | 160 | 160 | 10/10 | INCONCLUSIVE | 10 | 2 |

Grade differences, duplicate keys, missing keys or extra keys: none.

Decision, process-status, chain, RC manifest/report or final transcript differences: none.

Discovery contributed only baseline grades. Each evaluated round contributed both sides. Keys include campaign, round, side and task ID. Both inputs were also checked against the 16-task roster, so a key absent from both could be detected.

## Replay commands and comparisons

Reproduce from the workspace root with `env/arci-3.0.0/bin/python -IB phase2.py`. The copied interpreters run their own arci entry points in isolated, bytecode-free mode. Exact commands, stdout, stderr and process exit codes for every look are in `phase2-replay/<campaign>/commands.jsonl`. Each sealed decision is in the same directory as `round-NNN.json`.

Each call used `arci verdict RULE --baseline B1 … Bk --candidate C1 … Ck [--previous PREV] --json OUT`, with numeric ordering and the newly produced predecessor from round two onward. Both packages accepted their registered rule. The two RC campaigns also ran `arci change-report CAMPAIGN --json OUT` for manifest verification.

Each prefix comparison covered all decision payload fields, including verdict, exit code, stopping and evaluated rounds, task counts, round history and, for RC, every component wealth string and crossed flag. Each process exit and printed verdict was checked. The single campaign-level VERDICT line was checked at the final prefix.

Stored input paths refer to the original campaign location. Their round, filename and arm were checked under a consistent original root, with each replay path checked under its local root. All input digests and other input fields were compared exactly. Each record seal was recomputed over its own payload and each predecessor link checked within its own chain. Physical path changes therefore do not count as decision differences.

## Mutation checks

Each trial used a fresh full campaign copy. After editing, a SHA-256 digest was computed over canonical JSON containing sorted relative filenames and their SHA-256 digests. It was checked again after replay. The RC trial also refreshed the manifest entry and transcript footer before verifying the manifest independently.

### G-PLANTED · snapshot

Edited round 1 baseline, live1-1001, pass → fail. Fresh copy digest `dd41641c721f726787e40b397153dcf52748d7b40bd3a7a0f69f2bc4e0a9246c`.

Independent replay compared `round_digests`. Stored `38b6a7663aef5daf47bd15e1b76d1c3e5bfe52f875b96c92369ddd7f692dfcc7`, replayed `3999b85240dc9aea8f4e911482d2cef639eac9bd4f9c6b73b9e430bcd4f0b82b`.

```sh
env/arci-3.0.0/bin/python -IB env/arci-3.0.0/bin/arci verdict phase2-replay/mutations-s3915lyd/G-PLANTED-snapshot/campaign/rule.yaml --baseline phase2-replay/mutations-s3915lyd/G-PLANTED-snapshot/campaign/round-001/baseline.snapshot.jsonl --candidate phase2-replay/mutations-s3915lyd/G-PLANTED-snapshot/campaign/round-001/candidate.snapshot.jsonl --json phase2-replay/mutations-s3915lyd/G-PLANTED-snapshot/fresh.json
```

Predecessor check (exit 3):

```text
$ env/arci-3.0.0/bin/python -IB env/arci-3.0.0/bin/arci verdict phase2-replay/mutations-s3915lyd/G-PLANTED-snapshot/campaign/rule.yaml --baseline phase2-replay/mutations-s3915lyd/G-PLANTED-snapshot/campaign/round-001/baseline.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-snapshot/campaign/round-002/baseline.snapshot.jsonl --candidate phase2-replay/mutations-s3915lyd/G-PLANTED-snapshot/campaign/round-001/candidate.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-snapshot/campaign/round-002/candidate.snapshot.jsonl --previous phase2-replay/mutations-s3915lyd/G-PLANTED-snapshot/campaign/round-001/decision.json --json phase2-replay/mutations-s3915lyd/G-PLANTED-snapshot/checked.json
error: round 1 differs from the previous decision
```

### G-PLANTED · margin

Edited rule.yaml margin, 1/10 → 1/5. Fresh copy digest `4b13a19633f82fc254433ec212c6b2792f6000b98d83df57308a1add509c14b3`.

Independent replay compared `rule_sha256`. Stored `b2d49b9452dfcecdcb5afb8eee8c972ee854e88d8f7642f096d47cdd517ca077`, replayed `3c19810f97faf74e65e331d1186f75635e83797ad084e923992a2bcf4a66cb62`.

```sh
env/arci-3.0.0/bin/python -IB env/arci-3.0.0/bin/arci verdict phase2-replay/mutations-s3915lyd/G-PLANTED-margin/campaign/rule.yaml --baseline phase2-replay/mutations-s3915lyd/G-PLANTED-margin/campaign/round-001/baseline.snapshot.jsonl --candidate phase2-replay/mutations-s3915lyd/G-PLANTED-margin/campaign/round-001/candidate.snapshot.jsonl --json phase2-replay/mutations-s3915lyd/G-PLANTED-margin/fresh.json
```

Predecessor check (exit 3):

```text
$ env/arci-3.0.0/bin/python -IB env/arci-3.0.0/bin/arci verdict phase2-replay/mutations-s3915lyd/G-PLANTED-margin/campaign/rule.yaml --baseline phase2-replay/mutations-s3915lyd/G-PLANTED-margin/campaign/round-001/baseline.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-margin/campaign/round-002/baseline.snapshot.jsonl --candidate phase2-replay/mutations-s3915lyd/G-PLANTED-margin/campaign/round-001/candidate.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-margin/campaign/round-002/candidate.snapshot.jsonl --previous phase2-replay/mutations-s3915lyd/G-PLANTED-margin/campaign/round-001/decision.json --json phase2-replay/mutations-s3915lyd/G-PLANTED-margin/checked.json
error: the previous decision was made under another rule: b2d49b9452dfcecdcb5afb8eee8c972ee854e88d8f7642f096d47cdd517ca077
```

### G-PLANTED · decision

Edited round 10 decision verdict, BLOCK → PASS. Fresh copy digest `130b903221b2603b32d5a5a905d2f2e0898dad18445158cf26b245b789272188`.

Independent replay compared `verdict`. Stored `PASS`, replayed `BLOCK`.

```sh
env/arci-3.0.0/bin/python -IB env/arci-3.0.0/bin/arci verdict phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/rule.yaml --baseline phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-001/baseline.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-002/baseline.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-003/baseline.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-004/baseline.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-005/baseline.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-006/baseline.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-007/baseline.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-008/baseline.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-009/baseline.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-010/baseline.snapshot.jsonl --candidate phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-001/candidate.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-002/candidate.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-003/candidate.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-004/candidate.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-005/candidate.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-006/candidate.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-007/candidate.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-008/candidate.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-009/candidate.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-010/candidate.snapshot.jsonl --previous phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-009/decision.json --json phase2-replay/mutations-s3915lyd/G-PLANTED-decision/fresh.json
```

Predecessor check (exit 3):

```text
$ env/arci-3.0.0/bin/python -IB env/arci-3.0.0/bin/arci verdict phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/rule.yaml --baseline phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-001/baseline.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-002/baseline.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-003/baseline.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-004/baseline.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-005/baseline.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-006/baseline.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-007/baseline.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-008/baseline.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-009/baseline.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-010/baseline.snapshot.jsonl --candidate phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-001/candidate.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-002/candidate.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-003/candidate.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-004/candidate.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-005/candidate.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-006/candidate.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-007/candidate.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-008/candidate.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-009/candidate.snapshot.jsonl phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-010/candidate.snapshot.jsonl --previous phase2-replay/mutations-s3915lyd/G-PLANTED-decision/campaign/round-010/decision.json --json phase2-replay/mutations-s3915lyd/G-PLANTED-decision/checked.json
error: the previous decision is not a usable arci-outcomes/1 decision: seal invalid
```

### Q9-FLOOR · snapshot

Edited round 1 baseline, live1-1001, fail → pass. Fresh copy digest `5f2cdd3737380e06de922a0c109b5cd8f867da3b132ced0ef3b198c7b27416b5`.

Independent replay compared `round_digests`. Stored `50cf0ef37e8dceb6cd96c500d1902c008fcb828518011357c4803c59a664be18`, replayed `d90967ec3a80f52db8d388dbb60cb91019a9d929120b0d88a5d9b1737eadeec2`.

```sh
env/arci-rc/bin/python -IB env/arci-rc/bin/arci verdict phase2-replay/mutations-s3915lyd/Q9-FLOOR-snapshot/campaign/rule.yaml --baseline phase2-replay/mutations-s3915lyd/Q9-FLOOR-snapshot/campaign/round-001/baseline.snapshot.jsonl --candidate phase2-replay/mutations-s3915lyd/Q9-FLOOR-snapshot/campaign/round-001/candidate.snapshot.jsonl --json phase2-replay/mutations-s3915lyd/Q9-FLOOR-snapshot/fresh.json
```

Predecessor check (exit 3):

```text
$ env/arci-rc/bin/python -IB env/arci-rc/bin/arci verdict phase2-replay/mutations-s3915lyd/Q9-FLOOR-snapshot/campaign/rule.yaml --baseline phase2-replay/mutations-s3915lyd/Q9-FLOOR-snapshot/campaign/round-001/baseline.snapshot.jsonl phase2-replay/mutations-s3915lyd/Q9-FLOOR-snapshot/campaign/round-002/baseline.snapshot.jsonl --candidate phase2-replay/mutations-s3915lyd/Q9-FLOOR-snapshot/campaign/round-001/candidate.snapshot.jsonl phase2-replay/mutations-s3915lyd/Q9-FLOOR-snapshot/campaign/round-002/candidate.snapshot.jsonl --previous phase2-replay/mutations-s3915lyd/Q9-FLOOR-snapshot/campaign/round-001/decision.json --json phase2-replay/mutations-s3915lyd/Q9-FLOOR-snapshot/checked.json
error: the previous decision is not a usable arci-outcomes/1 decision: invalid v2 predecessor
```

Additional package check (exit 0):

```text
$ env/arci-rc/bin/python -IBc 'from arci.change_manifest import verify_manifest; import sys; from pathlib import Path; verify_manifest(Path(sys.argv[1])); print('"'"'Manifest verified'"'"')' phase2-replay/mutations-s3915lyd/Q9-FLOOR-snapshot/campaign
Manifest verified
```

Additional package check (exit 3):

```text
$ env/arci-rc/bin/python -IB env/arci-rc/bin/arci change-report phase2-replay/mutations-s3915lyd/Q9-FLOOR-snapshot/campaign --json phase2-replay/mutations-s3915lyd/Q9-FLOOR-snapshot/report.json
change-report: verification failed or report destination is invalid
```

## Execution note

A shell startup hook printed `no oauth token found for github.com` during workspace inspection. Its activity was not independently verified. The recount script ran using local files and copied package entry points.

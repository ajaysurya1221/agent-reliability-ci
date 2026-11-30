# Note-0 · Recount B

All 256 blind grades matched their snapshots. Released ARCI 2.5.0 reproduced every verdict and exit status across seven complete prefixes. M2-NOTE stopped at round 1 with BLOCK. M2-CONTROL stopped at round 6 with PASS. Each of the three altered campaign copies failed the evidence check after its own archive checksum passed.

## Blind grades

```text
shasum -a 256 grades-B.jsonl
42565e2a06c3e47321b914d02a28c28a7380506266d2194869aba5fd652908d7  grades-B.jsonl
```

The SHA-256 matches the phase-1 commitment. Each comparison used the full key (campaign, round, side, task ID) and required one grade and one snapshot row. Every side covered its 16 planned task IDs. Discovery contributed 32 comparisons and was excluded from scoring. The seven evaluated rounds contributed 224 comparisons.

| Campaign | Round | Side | Matches / rows | Pass | Fail | Error |
| --- | --- | --- | --- | --- | --- | --- |
| M2-NOTE | Discovery | baseline | 16 / 16 | 15 | 1 | 0 |
| M2-NOTE | 1 | baseline | 16 / 16 | 15 | 1 | 0 |
| M2-NOTE | 1 | candidate | 16 / 16 | 0 | 15 | 1 |
| M2-CONTROL | Discovery | baseline | 16 / 16 | 15 | 1 | 0 |
| M2-CONTROL | 1 | baseline | 16 / 16 | 15 | 1 | 0 |
| M2-CONTROL | 1 | candidate | 16 / 16 | 15 | 1 | 0 |
| M2-CONTROL | 2 | baseline | 16 / 16 | 15 | 1 | 0 |
| M2-CONTROL | 2 | candidate | 16 / 16 | 15 | 0 | 1 |
| M2-CONTROL | 3 | baseline | 16 / 16 | 15 | 1 | 0 |
| M2-CONTROL | 3 | candidate | 16 / 16 | 15 | 1 | 0 |
| M2-CONTROL | 4 | baseline | 16 / 16 | 15 | 1 | 0 |
| M2-CONTROL | 4 | candidate | 16 / 16 | 15 | 1 | 0 |
| M2-CONTROL | 5 | baseline | 16 / 16 | 15 | 1 | 0 |
| M2-CONTROL | 5 | candidate | 16 / 16 | 15 | 1 | 0 |
| M2-CONTROL | 6 | baseline | 16 / 16 | 15 | 1 | 0 |
| M2-CONTROL | 6 | candidate | 16 / 16 | 15 | 1 | 0 |

Grade differences, duplicate keys, missing rows and extra rows: **none**.

## Released replay

Each row gives the observed process exit and the stopping round recorded for that prefix. Counts are cumulative paired outcomes through the indicated round. For each prefix, the stored decision and its transcript history row agreed. The per-round increments also agreed with counts computed directly from the snapshots.

| Campaign | Prefix | Verdict | Exit | Stopped at | Pairs | Minus | Zero | Plus | Errored |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| M2-NOTE | 1 | BLOCK | 1 | 1 | 16 | 15 | 0 | 0 | 1 |
| M2-CONTROL | 1 | INCONCLUSIVE | 2 | 1 | 16 | 0 | 16 | 0 | 0 |
| M2-CONTROL | 2 | INCONCLUSIVE | 2 | 2 | 32 | 0 | 31 | 0 | 1 |
| M2-CONTROL | 3 | INCONCLUSIVE | 2 | 3 | 48 | 0 | 47 | 0 | 1 |
| M2-CONTROL | 4 | INCONCLUSIVE | 2 | 4 | 64 | 0 | 63 | 0 | 1 |
| M2-CONTROL | 5 | INCONCLUSIVE | 2 | 5 | 80 | 0 | 79 | 0 | 1 |
| M2-CONTROL | 6 | PASS | 0 | 6 | 96 | 0 | 95 | 0 | 1 |

Each campaign has one final VERDICT line. Both matched the final replay, including its actual process exit.

```text
M2-NOTE  VERDICT: BLOCK (exit 1)
M2-CONTROL  VERDICT: PASS (exit 0)
```

Both plans, rule.sha256 files, transcripts and released replays agreed on the rule digest `9f89a1d3ed92c167fe58fb1f3789eb07165a117cf6eedaf3faf04e2545c74df3`. Both rules used margin 1/10, alpha 1/20 and a 25-round cap.

**Decision comparison.** All 14 native record seals verified by recomputing SHA-256 over compact, key-sorted JSON with the record_sha256 field omitted. Each chain pointed to its own preceding seal. Every input hash matched the local snapshot bytes. All task records, history records, round digests, stopping rounds, verdicts and exit codes matched.

The following raw JSON differences account for every difference between stored and replayed decisions.

| Records | Raw fields that differ | Reason |
| --- | --- | --- |
| M2-NOTE R1 and M2-CONTROL R1 | `inputs[*].path`, `record_sha256` | The stored paths use the original absolute campaign directory. Replay uses the relative phase2 directory. The seal covers those paths. |
| M2-CONTROL R2–R6 | `inputs[*].path`, `record_sha256`, `previous_sha256` | The paths and record seals differ as above. Each previous_sha256 points to the preceding record in its own chain. |

For every input, the stored suffix `C/campaign/round-NNN/side.snapshot.jsonl` matched the replay input `phase2/C/round-NNN/side.snapshot.jsonl` by campaign, round and side. Substituting the verified stored path strings and preceding stored seal into the in-memory replay record, then recalculating its seal, reproduced the entire stored JSON object at all seven prefixes. Unexplained differences: **none**.

## Replay commands

Run from the recount root in a POSIX shell. The default uv cache lock was read-only in this environment. The released package was installed offline from the existing uv package cache into the workspace tool directory. The following commands used that installation.

```sh
export UV_TOOL_DIR="$PWD/.recount-work/tools" UV_CACHE_DIR="$PWD/.recount-work/uv"
export TMPDIR="$PWD/.recount-work/tmp" UV_NO_CONFIG=1 PYTHONDONTWRITEBYTECODE=1
verdict() { uvx --offline --python 3.14 --from agent-reliability-ci==2.5.0 arci verdict "$@"; }
```

This shell function expands the exact round-ordered arguments used for each command below. The third argument is the output file and the optional fourth argument is the previous decision.

```sh
prefix() {
  campaign=$1
  k=$2
  out=$3
  prior=${4-}
  set -- "$campaign/rule.yaml"
  for side in baseline candidate; do
    set -- "$@" "--$side"
    j=1
    while [ "$j" -le "$k" ]; do
      round=$(printf 'round-%03d' "$j")
      set -- "$@" "$campaign/$round/$side.snapshot.jsonl"
      j=$((j+1))
    done
  done
  if [ -n "$prior" ]; then set -- "$@" --previous "$prior"; fi
  verdict "$@" --json "$out"
}
```

```sh
prefix phase2/M2-NOTE 1 replay-B/M2-NOTE/round-001.json
prefix phase2/M2-CONTROL 1 replay-B/M2-CONTROL/round-001.json
prefix phase2/M2-CONTROL 2 replay-B/M2-CONTROL/round-002.json replay-B/M2-CONTROL/round-001.json
prefix phase2/M2-CONTROL 3 replay-B/M2-CONTROL/round-003.json replay-B/M2-CONTROL/round-002.json
prefix phase2/M2-CONTROL 4 replay-B/M2-CONTROL/round-004.json replay-B/M2-CONTROL/round-003.json
prefix phase2/M2-CONTROL 5 replay-B/M2-CONTROL/round-005.json replay-B/M2-CONTROL/round-004.json
prefix phase2/M2-CONTROL 6 replay-B/M2-CONTROL/round-006.json replay-B/M2-CONTROL/round-005.json
```

## Mutation checks

Each test started from a separate full copy of M2-CONTROL. A file-by-file comparison confirmed exactly one changed file per copy. Each resulting copy was archived separately and its freshly computed SHA-256 was checked. The archived member names and content hashes were also matched back to the tested copy. Replay outputs were written beside the copies.

### One snapshot outcome

Round 1 baseline, note0-1001, changed from pass to fail. The snapshot bytes disagreed with the input hash in the sealed round-1 decision. ARCI also rejected the altered round when compared with the clean replay prefix.

```sh
shasum -a 256 -c replay-B/mutations/outcome/M2-CONTROL.tar.sha256
replay-B/mutations/outcome/M2-CONTROL.tar: OK
# SHA-256 89d7b1c3d201b2a1ba70721eda1aeb554435552ba72982a5e52bd88225d49454
```

```sh
python3 -I -c 'import hashlib,json,pathlib,sys; d,p=map(pathlib.Path,sys.argv[1:]); a=json.loads(d.read_bytes())["inputs"][0]["sha256"]; b=hashlib.sha256(p.read_bytes()).hexdigest(); print(f"sealed input SHA-256={a} observed={b}"); sys.exit(a != b)' \
  replay-B/mutations/outcome/M2-CONTROL/round-001/decision.json \
  replay-B/mutations/outcome/M2-CONTROL/round-001/baseline.snapshot.jsonl
# sealed input SHA-256=057e8199ef66bb48e17c93e773edc62f63d994ea94ad7774fe90086399f5776c observed=261be58278afb00664f7a34684e646dc4b7ace450d85fa31b629a227993a2d9a
# exit 1
```

```sh
prefix replay-B/mutations/outcome/M2-CONTROL 2 replay-B/mutations/outcome/check.json replay-B/M2-CONTROL/round-001.json
# error: round 1 differs from the previous decision
# exit 3
```

### Rule margin

The margin in rule.yaml changed from 1/10 to 1/5. Released ARCI computed the changed rule digest and rejected continuation from the prior decision under the original rule.

```sh
shasum -a 256 -c replay-B/mutations/margin/M2-CONTROL.tar.sha256
replay-B/mutations/margin/M2-CONTROL.tar: OK
# SHA-256 b13d5e642f7bd28069b6e0c3876edb4db957fc1ecb99647485da6dc8967bd885
```

```sh
prefix replay-B/mutations/margin/M2-CONTROL 1 replay-B/mutations/margin/rule-replay.json
# Rule SHA-256: 5203029e584a7de9ea80e47fc8af537a9084f7485e980cd18d2bf2913a1eafc7
```

```sh
prefix replay-B/mutations/margin/M2-CONTROL 2 replay-B/mutations/margin/check.json replay-B/M2-CONTROL/round-001.json
# error: the previous decision was made under another rule: 9f89a1d3ed92c167fe58fb1f3789eb07165a117cf6eedaf3faf04e2545c74df3
# exit 3
```

### Final stored verdict

The top-level verdict in round-006/decision.json changed from PASS to BLOCK. A fresh replay of the copied snapshots returned PASS. The verdict comparison failed, and released ARCI separately rejected the altered record seal.

```sh
shasum -a 256 -c replay-B/mutations/verdict/M2-CONTROL.tar.sha256
replay-B/mutations/verdict/M2-CONTROL.tar: OK
# SHA-256 813bda9eaa084696ac41bdf0c303cc01abe338de8b95e0633f7e192f934be82c
```

```sh
prefix replay-B/mutations/verdict/M2-CONTROL 6 replay-B/mutations/verdict/replay.json replay-B/M2-CONTROL/round-005.json
# VERDICT: PASS (exit 0)
# exit 0
```

```sh
python3 -I -c 'import json,sys; a,b=(json.load(open(p))["verdict"] for p in sys.argv[1:]); print(f"stored={a} replay={b}"); sys.exit(a != b)' replay-B/mutations/verdict/M2-CONTROL/round-006/decision.json replay-B/mutations/verdict/replay.json
# stored=BLOCK replay=PASS
# exit 1
```

```sh
prefix replay-B/mutations/verdict/M2-CONTROL 6 replay-B/mutations/verdict/seal-check.json replay-B/mutations/verdict/M2-CONTROL/round-006/decision.json
# error: the previous decision is not a usable arci-outcomes/1 decision: seal invalid
# exit 3
```

# Bellman with gate 5 · future confirmation replay

**Status remains research only.** The numerical verifier and disjoint smoke exercise are separate from the offline coordinator. There is no accepted registration, seed, scored draw, passing result, CI permission, independent qualification or API authorization here. The incumbent remains in place. See [the inherited study protocol](../LOW_PROTOCOL.md) and [the independent qualification protocol](QUALIFICATION.md).

## What a future operator must freeze

Close selection and verify its evidence before choosing a distinct, future public randomness round. Independently timestamp the signed protocol before that round. Bind the selected policy, full source tree, Gate 2 historical panels, frozen input tables, K10 calibration, [numeric environment](../frontier/validator-requirements.txt), roster, checkpoint layout, gate formulas and decision on a completed miss. Verify the signature, beacon provenance, ordering and nonreuse externally. Derive a lowercase 64-hex master seed from that witnessed registration and fresh entropy. A correctly formatted seed is insufficient evidence of its origin.

The sole proposed policy is deterministic Bellman with gate 5. Preserve exact pricing, capital limits, allocation, error precedence, guard and per-law cost requirements. The original combined roster SHA-256 is `f478e9f7e9894855ef5a8279f598329f1eb637a1caf31767c2ef02c012324dd9`. All widths and repetitions are checked before replay. This roster has no transport or selection cells.

| Cohort | Positions per stream | Independent streams | Campaigns |
|---|---:|---:|---:|
| Stress | 432 | 60,000 | 25,920,000 |
| Historical | 144 | 300,000 | 43,200,000 |
| Other | 508 | 60,000 | 30,480,000 |
| Outside | 236 | 20,000 | 4,720,000 |
| Low | 432 | 60,000 | 25,920,000 |
| Boundary | 16 | 200,000 | 3,200,000 |
| **Total** | | | **133,440,000** |

Each replicate is an independently permuted, empty-start chronological stream within one cohort. The 18 occurrences of each low law get separate draw keys. Pooled paired uncertainty uses stream totals, preserving within-stream dependence. The 3,200,000 boundary campaigns also supply a forced-direct counterfactual. This does not increase the independent sample count.

## Reproducible offline workflow

The [coordinator](coordinator.py) checks the signed-off evidence and writes checkpoints. The numerical library itself exposes only the smoke command. Keep receipts and logs outside the tape root. An independent witness must establish actual publication times, repository identity, integrity of packages and custody of the reviewed digests.

First anchor the complete successful screening receipt in a separate, prior push. Retain the independent replay digest as SELECTION_DIGEST. This is the SHA-256 of compact sorted ASCII JSON without a trailing LF. It differs from a raw file hash. Choose a later beacon with enough time to regenerate all nine selection panels, publish and independently verify the new lock. The registration command regenerates the selection before writing a fresh file. A changed result, missed gate or late lock stops the process.

```sh
python -B -m bench.v4.coordinator register --selection-digest "$SELECTION_DIGEST" --validator "$BLS_VALIDATOR" --round "$FUTURE_ROUND"
```

Publish `bench/v4/evidence/confirmation/registration.json` in a subsequent push to the same protected branch. Witness its registration value as LOCK. Follow [the screening capture procedure](SCREEN.md) under the new confirmation directory for the GitHub event and two new beacon replies. The operator must also authenticate the chronology externally. Only after checking those records and availability of the approved compute, use a dedicated absolute TAPE_ROOT outside the checkout.

```sh
python -B -m bench.v4.coordinator collect --selection-digest "$SELECTION_DIGEST" --validator "$BLS_VALIDATOR" --registration "$LOCK" --tapes "$TAPE_ROOT" --workers 4
```

Keep one writer and a separate independent observer. Before resuming, the coordinator checks every existing file against the job identity and checksum. It never replaces a shard. Stop on uncertainty or any unrecognized file. Before replay the independent observer must recompute and witness TAPE_DIGEST from immutable storage. Never accept an unwitnessed number supplied by the collector. Verification rechecks the screen, regenerates every shard and stores the result at `bench/v4/evidence/confirmation/result.json.gz`. A completed miss is retained with exit 4. Invalid evidence returns 3.

```sh
python -B -m bench.v4.coordinator verify --selection-digest "$SELECTION_DIGEST" --validator "$BLS_VALIDATOR" --registration "$LOCK" --tapes "$TAPE_ROOT" --tape-digest "$TAPE_DIGEST"
```

### Checkpoint and replay contract

1. Use `confirmation.jobs(root, seed)` in emitted order. It reuses the original roster and 10,000-stream sharding with a new domain, `arci-bellman-5/confirmation-tape/1`. Each job salt is the canonical SHA-256 of the array containing domain, seed, cohort, position and shard offset. In the future approved environment, `confirmation.checkpoint(job, seed=seed)` returns one deterministic byte string. Install it atomically at `job.path` without overwriting existing files. Resume only matching immutable checkpoints. Never replace draws or change policy in response to results.
2. Expect 13,344 files of 700,064 bytes each. Each contains a 32-byte salt, SHA-256 over salt and body, then 10,000 rows of the 70-byte v4 tape. Require an immutable canonical absolute root containing only the six cohort directories. Record `confirmation.storage_digest(root, seed)` under independent custody. It hashes the concatenated complete files in schedule order and checks file names, lengths, salt bindings and checksums. An adjacent unsigned checksum alone cannot establish authenticity.
3. In a clean pinned environment, invoke `confirmation.replay(root, seed, expected)` with that externally witnessed digest. It checks the complete store before simulation, regenerates **every** shard and rejects byte differences. It streams a cohort shard at a time. Budget for roughly 9.34 GB of checkpoint bytes and a second full computation. The largest in-memory tape alone is 355.6 MB before block projections, model tables and temporary arrays. No timing estimate from the smoke exercise can determine full capacity.
4. Compare the entire replay summary, checkpoint digest and order digest with a second independent record. The chronology key is the canonical SHA-256 of the domain and master seed as a two-element array. Every 2,000-stream block then uses the inherited `low-order/1` hash with this key, section and start offset, followed by PCG64 permutations. The order digest binds all permutations as row-major little-endian unsigned 32-bit indices. Audit result arithmetic again with `confirmation.audit(results)`. Aggregate checks cannot reconstruct a stream's second moments, pathwise debits or provenance without replay.
5. Publish the complete witnessed record whether gates pass or fail. Malformed inputs, inconsistent checks, missing files or regeneration differences invalidate evidence. A valid `simulation_pass=false` is a completed miss. Stop that proposal, preserve results and keep the incumbent. Even a successful simulation leaves `qualified`, `live_authorized` and `eligible_for_ci` false.

## Arms and accounting

Each tape carries uncapped natural Apex, raw K10, the six inherited K10 sensitivities, PR #95, both Bellman routes, released v2, its threshold-matched control and history metadata. All use common task identities and draws. Full package checks on the first draw of every flagged shard supplement the existing scalar and exceptional-case checks. The outside missingness cells retain the original natural Apex comparator semantics. The Bellman fallback gives a missing-budget error precedence at the same stop. No imputation or replacement draws are added.

In the report, `apex` means natural uncapped demand and `prior` means frozen Apex under its own launch ledger. The inherited frontier helper internally names the latter `apex`. Replay cross-checks this mapping against the separate ledger projection. The descriptive `matched` arm is v2 with matched decision thresholds. It is distinct from the six recalibrated K10 legs. None of the extra descriptive arms add a gate.

Every ledger starts empty with 60 credits of capacity, including the separately forced direct policy. Admission uses prior balance only. A campaign costs at most 41 and every prefix costs at most 20 per campaign. Every consecutive window of K campaigns costs at most 20K + 60. An error forfeits positive savings. The verifier checks the realized chronology and independently traverses the first stream of each block with the scalar router. Its route counts record assignment to local, direct or prior. A local assignment can still retain Apex. Candidate cuts count explicit truncation of frozen demand on the prior route. A deadline-aware branch ending inconclusively at its own planned horizon records an inconclusive decision.

The original PR #95 summary verifier assumes that a 16-position routed boundary always stays on Apex, or that the whole policy is unconditional. Bellman starts with local assignments and can switch to direct during those same 16 positions. The new audit reuses the original per-cell, group, paired-limit and unconditional-total arithmetic, checks both actual banks, and independently reconstructs the gate thresholds. It never substitutes a cold Apex result for the routed observation.

## Simultaneous decision

Keep the four inherited allocations over the six cohorts. Every gating inequality must pass.

| Family | Per-tail allocation | Required result |
|---|---:|---|
| Power | 0.015 / 162 | All 144 historical paired lower bounds versus K10 exceed −1 point. All 12 historical endpoints and pooled stress versus K10 exceed zero. Stress and low retention versus natural Apex exceed −1 point. Low versus ledger Apex exceeds zero. Both raw K10 tails determine the low comparison. |
| Cost | 0.015 / 1,084 | Every original stress, historical and other mean launch upper bound is at most 20, alongside the pathwise checks. |
| Directions | 0.015 / 712 | All 648 original, 32 routed boundary and 32 forced-direct boundary upper bounds meet their limits. At 100 tasks both limits are 1/40. At 200 tasks PASS uses 1/72 and BLOCK uses 1/50. |
| Diagnostics | 0.005 / 258 | Report 256 interval tails and two attribution lower bounds. These cannot rescue a miss or make K10 anytime-valid. |

For low versus raw K10, require the lower bound to exceed zero for superiority. Otherwise require both bounds strictly inside ±1 point for parity. Equality at either parity threshold fails. Report all raw K10 directions on the 16 boundary laws, plus all six calibrated comparators on the eight diffuse boundaries. The concentrated laws have raw K10 only. Replaying an unchanged reference on the forced bank does not double its tail allocation. Report both attribution checks alongside the observed comparison.

## Disjoint smoke only

Run these checks in the pinned numerical validator with the full Gate 2 history. Use one worker and single-threaded BLAS.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B -m pytest -q -o addopts= -p no:cacheprovider tests/unit/v4/test_confirmation.py
python -B -m bench.v4.confirmation
```

The smoke domain is `arci-bellman-5/non-scoring-smoke/1`. It uses three streams over 43 positions across all six cohorts, covering all 12 historical endpoint labels, each outside family and all 16 boundary laws. It emits counts and reproducibility hashes only. It cannot estimate power, establish release readiness or pass a confirmation gate. Separate synthetic tests exercise the full widths and explicitly reject the short stream counts as confirmation evidence.

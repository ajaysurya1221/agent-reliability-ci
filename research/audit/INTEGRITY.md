# Run integrity record v1

**Discussion draft for benchmark maintainers.** This is an offline interchange example for a future discussion with Harbor or Terminal-Bench. No integration, endorsement, public badge or signature exists. A verdict and the evidence about how trials were collected answer different questions.

## Try a synthetic record

From an ARCI source checkout with project dependencies installed, run

```sh
PYTHONPATH=src python -B -m research.audit.rehearsal
```

On PowerShell set `$env:PYTHONPATH="src;."` and run `python -B -m research.audit.rehearsal`. The command takes no data, starts no server, contacts no model and creates no files. It prints request counts, a synthetic endpoint when calculable and a redacted `record` object. The fixed fixture is deliberately public. Never use its schedule, IDs or outcomes for allocation or planning power.

The [rehearsal](rehearsal.py) checks whether an ordered log matches the 96-block [proposed design](SERVER_STUDY.md). It expects 192 slots of 32 single-attempt requests. Each persistent slot has one process. Each isolated slot needs 32. There are 3,168 distinct logical process instances and 6,144 fresh contexts. One instance refers to one startup, even if the OS recycles the PID.

| Control | What this example can check |
|---|---|
| Inventory | Every planned block, slot, intervention, repeat and task occurs with its intended multiplicity. |
| Order | Records appear in scheduled order, with identical task permutations in matched slots. |
| Versions | All requests declare the same fixture version. A real manifest needs separate hashes for model, agent, tasks, grader, sandbox and configuration. |
| Isolation | Declared contexts are fresh, resets are recorded, process identities obey the assigned reuse boundary. |
| Timing | Declared starts and ends are strictly ordered and nonoverlapping. |
| Retries | Each row has attempt number one. Duplicate rows also violate inventory. |
| Grading | Every scheduled outcome has a known category. Only a pass contributes to operational success. Retain failures, missing or invalid replies, timeouts and tool errors separately. |

A missing reply has a recorded row. A missing row breaks inventory. The latter suppresses inference. The fixture cannot detect a hidden retry, prove a reset occurred or authenticate a timestamp. Those require independent telemetry.

## Wire format and trust boundary

[The validator](integrity.py) accepts an exact JSON object with schema `arci.audit.integrity/v1` and scope `synthetic`. It rejects duplicate or extra fields. No free-text fields, vendor names, paths, task payloads or raw outputs are carried in this record. The surrounding rehearsal output is separate.

- `plan_sha256` and `log_sha256` bind ordered arrays of [Ticket and Event fields](rehearsal.py) in declaration order using compact ASCII JSON. The caller supplies the expected values independently.
- The seven `controls` each carry `verified`, `deviation` or `unavailable`. Any deviation determines `structural_status`. Otherwise any missing evidence makes it unavailable. Verification means consistency with these supplied records.
- `signal` records the prespecified two-sided test as `detected` or `not_detected`. Without complete controls it must be `unavailable`. A signal can occur even with a consistent log. The synthetic example demonstrates this. Neither outcome establishes independence or a real effect.
- `external_verification`, `authorship` and `signature` remain unavailable. `qualified` and `live_authorized` must remain false. `record_sha256` covers the other fields, sorted recursively by key in compact UTF-8 JSON. It detects accidental changes. Anyone able to rewrite the record can recompute the digest.
- To replay, recompute the controls and signal from trusted inputs with `analyze` and compare the entire record. `parse_record(raw, plan_sha256=..., log_sha256=...)` checks syntax, consistency and the digest. A successful parse alone cannot establish who supplied the inputs or whether any events happened.

## What a future implementation would need

A custodian would publish a signed, immutable manifest before enrollment. An independent observer would collect ordered scheduler admissions, start and reset receipts, completion and grade logs, interruptions, retry and billing totals. Both would sign the exact evidence digests with independently verifiable identities. A reviewer would check the signatures and manifest, reconcile inventories from both sources and replay the analysis before offering any attestation. Missing evidence stays explicit. Consequential changes need a new schema and separate approval.

A benchmark could link to the redacted protocol, provenance, scope, unresolved deviations and aggregate signals beside its score. Keep run-level material under the applicable data license and privacy controls. Seek operator review and a corrections channel before any external proposal. Do not issue a vendor rating or imply that a control validates a leaderboard ranking.

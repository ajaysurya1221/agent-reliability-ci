# ARCI 4.0 independent confirmation addendum

**Unsigned proposal.** The Bellman candidate passed selection. No fresh confirmation,
live call, release or public claim is authorized here. The builder cannot serve as
observer or operate the isolated scheduler. Review this addendum together with the
[locked protocol](../CONFIRMATION.md), [exact audit](EXACT.md),
[reporting plan](BREAKDOWN.md) and [qualification protocol](../QUALIFICATION.md).
Do not alter files covered by the selection registration.

## Decision before registration

The proposed signers accept an unchanged gate 5, a deterministic 41-launch maximum
including discovery, equal sampling, the existing exact prices and guard, and a single
persistent empty-start ledger with capacity 60. At 100 tasks the two limits are 1/40.
At 200 they are 1/72 PASS and 1/50 BLOCK. All 162 power, 1,084 cost and 712 directional
tests keep their original rules. The 258 diagnostic tails remain non-gating.
The independent exactness audit adds a veto.

Advance to independent operational review if every gate passes. A lower confidence
bound above zero licenses the pooled dedicated superiority label. Otherwise the
entire interval must be strictly inside ±1 percentage point for pooled parity.
Expect a deficit at 0.75×. Publish it, raw and frozen calibrated K10 side by side,
the achieved boundary rates, launch counts and upper bounds, and all descriptive
arms. The separate 114-tail simultaneous family cannot rescue a failed test.
No subgroup, anytime K10 or real-agent leadership claim follows from a pooled pass.

Keep the incumbent on a completed miss, publish a redacted account of the outcome
and close the proposal. A corrected rule requires a fresh selection. Never refit
using these results or request another beacon for the same code.

## Isolated operator procedure

Use the reviewed full repository history including Gate 2, the locked Linux numerical
validator and a matching immutable image on both machines. Keep the same CPU family,
single BLAS and OpenMP threads, Python executable, scientific libraries and installed
wheel hashes. Independently verify the actual image digest and the code tree.
Keep at least 30 GB free across the tape store, its read-only snapshot and scratch space.
Do not write credentials, private logs, customer data or private signing keys to this repo.

Use absolute paths and the private operator's own durable, externally backed custody
directory. The observer must independently obtain and pin both distinct Ed25519 public
keys, authenticate the humans and control the initial trust store. Do not accept trust
roots from the evidence bundle. The following commands use Bash arrays.

```bash
export MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
gate=(.venv/bin/python -B -m bench.v4.assurance97.gate)
common=(--custody "$CUSTODY" --owner-key "$OWNER_PUB" --observer-key "$OBSERVER_PUB"
        --validator "$BLS_VALIDATOR" --image-sha256 "$IMAGE_SHA256")
"${gate[@]}" preflight
```

Compare two separately produced preflight records byte for byte. They cover a
129-campaign non-scoring smoke and 30,816 terminal checks. Authenticate the original
screen push, captures, publication time, complete screen replay and Gate 2 history
separately. The screen digest must be
`7031f9e51d77b027de592ec4a5290ab2dae1c2dcb23a2bc1d4abd324355bb087`.
Use an independently reviewed, clean source commit. Only then choose a sufficiently
distant future default-chain round to allow two full screen replays and publication.

```bash
"${gate[@]}" prepare "${common[@]}" --round "$FUTURE_ROUND"
# Stop for the owner and observer to review and separately sign mandate.json.
"${gate[@]}" register "${common[@]}"
```

Each role signs exact canonical bytes, including the final newline, using OpenSSH
namespace `arci-bellman-5-assurance-v1`. For a document named `FILE`, the detached
signatures live at `FILE.owner.sig` and `FILE.observer.sig`. Keep private keys on
their respective signers' machines. A signature binds a decision, not a timestamp.

The orchestrator publishes only the new registration in one standalone single-parent
push on `codex/v4-research`. The exact parent is the signed source commit.
Independently authenticate GitHub push activity and timestamp the mandate, signatures,
registration and activity together before the beacon. Save the independent timestamp
proof as `timestamp.proof`. The observer verifies that timestamp externally, records
the event in the existing confirmation activity file and signs `witness.json` with
the following fields. JSON records use sorted compact ASCII plus LF. Object digests
use that encoding without LF. Byte digests include every byte.

| Field | Required value |
|---|---|
| domain | arci-bellman-5-assurance-v1/publication |
| mandate | Object digest of the signed mandate |
| activity | Object digest of the authenticated push activity |
| lock | Confirmation registration ID |
| round | Registered integer round |
| timestamp_proof_sha256 | Byte digest of the verified external proof |

The wrapper checks the binding and signatures. It cannot establish human independence,
actual publication time, machine ownership or validity of the external timestamp service.
Omit any step and stop. After the round, preserve both original endpoint responses
and authenticate their BLS signatures and the two altered-message negative controls.

```bash
"${gate[@]}" collect "${common[@]}" --tapes "$TAPES" --workers 4
# Stop. Seal the archive and obtain a separate digest using reports/archive.py.
"${gate[@]}" verify "${common[@]}" --tapes "$TAPES" --tape-sha256 "$DIGEST"
# On the observer's independent machine and immutable copy, including after a miss.
"${gate[@]}" observe "${common[@]}" --tapes "$SNAPSHOT" --tape-sha256 "$DIGEST"
# Only after review and both signatures on review.json.
"${gate[@]}" admit "${common[@]}"
```

The observer independently regenerates the entire confirmation, verifies all 13,344
shards, checks 106,752 rows at 24 route/deadline combinations each, and independently
reconstructs chronological intervals. Compare the complete review, exact and breakdown
records, including their digests. Archive both machines' logs and all adverse outcomes.
A valid review only advances to the [separate pilot procedure](../pilot/README.md).
The [operator rehearsal](operator/README.md) has no network dispatch authority.

## Incidents and receipts

Exit 4 is a gate miss or arithmetic veto. Preserve evidence and close the candidate.
Exit 3 or an unexpected process death requires quarantine. Preserve partial tapes,
the original seed, registration and full logs. No substitution or silent retry.
Only after independently proving infrastructure interruption may both signers bind
a recovery to the same proof. For a started attempt such as `collect-0001.start`,
retain the associated `.log` and sign a `.incident` object containing every field of
the start record plus `cause` equal to `infrastructure` and the byte digest
`log_sha256`. Rerun the identical operation. A finished attempt cannot be repeated.
Maintain an independent monotonic archive of attempts to detect deletion and rollback.
A code error, corruption, unexplained divergence or missed publication deadline
cannot be classified as an infrastructure retry.

The observer now records a start before regeneration and a completion bound
to the canonical review digest. Admission rechecks that record and every signed
infrastructure interruption. An explicit scalar or terminal disagreement records
a veto. A divergent tape or malformed result is invalid evidence. Never reclassify
either as infrastructure. When verification published a result but lost its final
receipt, retain the original file and both signatures on the incident. Verification
regenerates the entire result in isolation and compares the canonical plaintext
byte for byte before issuing a completion. An untracked file cannot be recovered.

Before any provider interaction require independent signed ledger evidence, green CI,
reviewed exact production equivalence, the frozen private rosters, a reviewed quote and
explicit owner approval. Live execution and public release are separate decisions.

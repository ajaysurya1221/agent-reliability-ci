# Bellman-5 generated shadow replay

This offline companion checks the private [generated 64 + 16 study](../QUALIFICATION.md)
from an empty launch ledger. It rejects an unregistered, failed or incomplete
candidate. It cannot run a campaign, grant permission, restore a ledger or qualify
a release. There is no production Bellman rule or decision verifier here.

## Before enrollment

The independent operator must first verify the signed [selection](../SCREEN.md)
and [confirmation](../CONFIRMATION.md) on their original evidence. Require both
successful, independently regenerated studies, full CI, the released-rule ledger
study and the remaining independent reviews in the qualification protocol.
Archive the trusted runner build, this entire pilot directory and its dependencies
under the private runner commitment. The earlier v4 source locks cover the v4
root files. The pilot subdirectory requires its own independent review and freeze.

Use the private [shadow configuration and archive](../../frontier/SHADOW.md)
on one trusted persistent POSIX runner. Never give agents the seed, identifiers,
grading logic or scheduler records. Freeze the following before collecting data.

| Commitment | Required value |
| --- | --- |
| `Config.policy_sha256` | The v4 **confirmation registration** value. A selection or hybrid registration fails. |
| `Config.runner_sha256` | Independent digest of the complete reviewed runner, wrappers and replay code |
| `Config.prices` | OpenAI only, exactly one request per task. Match the separately approved v4 quote's available balance, rates, per-request fee and generated token limits. |
| `REGISTRATION` | Private `shadow.quote(config).registration_sha256` for the full generated roster |
| `QUOTE` | Reviewed `budget.quote(funds)["sha256"]` for the entire trial, including prior spend, fees and tax checks |
| `Review.offline_qualification_sha256` | Reviewed canonical coordinator **report** digest printed after full verification. Hash the sorted compact ASCII JSON without a trailing LF, before gzip. |
| `REVIEW` | SHA-256 of the exact private `shadow.Review` bytes. Bind the private registration, ledger study, runner rehearsal and independent PASS. |
| `INDEX64`, `INDEX80` | SHA-256 of each immutable private index file, pinned outside the runner at its checkpoint |

These digests require independent custody and authenticated sign-off. Confirm
that the external pricing evidence binds this exact pilot before seeking owner
approval. No paid preflight or trial is authorized by this tool.

## What the scheduler must commit

Use the original generated roster, wrappers and arm order. Freeze and independently
archive every opening state and route **before discovery**. Require sorted task IDs,
JSONL, unclustered pairs, 20 registered rounds and a sole budget cap of
`{"max_launches": "<limit at admission>"}`. The sealed plan includes
`rule="low-disagreement"`, `policy_sha256`, `quote_sha256`, integer
`opening_credit`, `previous_receipt_sha256`, `opening_state_sha256` and
`route`. Require a timezone-aware `provenance.json` start timestamp and strictly
increasing campaign starts. Every round decision must record the integer
`last_round_evaluated`, `verdict` and integer `exit_code`. Every intermediate
verdict must be inconclusive. This is a minimum consistency check pending review
of the full sealed decision format.

`State.digest()` uses ARCI canonical JSON. Hash `protocol="arci-v4-bellman-5-history/1"`,
the private `registration_sha256`, `previous_receipt_sha256`, `completed`, `credit`,
`quiet` and `stable`. At genesis use the ledger genesis hash, zero counts and
empty vote arrays. Append votes from the observed first two pairs only. A
one-pair stop or an ineligible prefix contributes false to both arrays. Stable
requires eligibility and an unchanged baseline. Keep the last 16 quiet and
56 stable votes in chronological order. Use `online.route` with gate 5.

The replay checks the full discovery snapshot and excludes it from statistical
evidence. It matches outcomes by task ID and runs the exact scalar Bellman
controller with its **original admission deadline**. The final paid length,
verdict, receipt, credit and all consecutive launch windows must agree. There is
no suffix reconstruction, retries, replacement or continuation on failure.
Retain every failed attempt privately and stop on any discrepancy.

## Offline checkpoint commands

Run both the [independent campaign audit](../../frontier/SHADOW.md#audit) and
this replay on the same immutable index. The default study evidence root is
`bench/v4/evidence`. An independently preserved copy may be supplied with
`--evidence PATH`. It must include both `registration.json` and `result.json`
for selection plus `confirmation/registration.json` and
`confirmation/result.json.gz`. The checker validates source identities and
recomputes the published gate arithmetic. The operator must still verify
publication history, beacon signatures, numerical refits and regenerated tapes.

```sh
python -B -m bench.v4.pilot.replay CONFIG.json FUNDS.json REVIEW.json INDEX64.json \
  --registration-sha256 "$REGISTRATION" --quote-sha256 "$QUOTE" \
  --review-sha256 "$REVIEW" --index-sha256 "$INDEX64" \
  --closing-state-sha256 "$STATE64"

python -B -m bench.v4.pilot.replay CONFIG.json FUNDS.json REVIEW.json INDEX80.json \
  --registration-sha256 "$REGISTRATION" --quote-sha256 "$QUOTE" \
  --review-sha256 "$REVIEW" --index-sha256 "$INDEX80" \
  --closing-state-sha256 "$STATE80" --shadow-state-sha256 "$STATE64" \
  --shadow-checkpoint-sha256 "$CHECKPOINT64"
```

Use externally archived closing state digests for `STATE64` and `STATE80`.
Obtain `CHECKPOINT64` from the independent shadow audit's `checkpoint_sha256`
at 64. Require independent sign-off before any canary. The second invocation
rechecks all 80 campaigns from genesis and both commitments at 64.

Exit 3 indicates invalid evidence. Success returns counts, closing digest and
false authorization flags. The Python function `replay` returns genesis and each
verified closing state only on complete success. Keep exceptions and records
private. The CLI suppresses details on evidence failures.

## Limits

The ledger and aggregate metering checks cannot authenticate provider journals,
verify individual task predebits, grade outcomes or establish non-overlap.
Independently reconcile the durable [meter](../meter.py), provider charges,
token limits, proxy identities, grader snapshots, timestamps and external ledger
head. The full shadow audit still needs a reviewed production rule and
`verified_report` implementation to verify every decision seal, reason and
budget transcript. Until those exist a production audit cannot pass. The
separate external controls, natural agents, K10 and reference panels require
their own evidence. Synthetic tests confer no live or qualification credit.

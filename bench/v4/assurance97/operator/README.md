# Offline billing and grading rehearsal

This adapter exercises the [qualification protocol](../../QUALIFICATION.md)
on a fixed synthetic transcript. It has no network client, credentials, dynamic
plugin loading or live switch. A passing rehearsal cannot authorize any API
call or serve as independent qualification.

## Run the rehearsal

Run from the PR 97 checkout with the existing environment.

```sh
.venv/bin/pytest tests/unit/v4/test_operator_proxy.py tests/unit/v4/test_meter.py tests/unit/v4/test_budget.py
```

The [synthetic stub](../../../../tests/unit/v4/test_operator_proxy.py) checks
each predebit through a second SQLite connection before it returns a response.
The tests cover all five operator stages, all four generated task families,
lost acknowledgements, interruption, duplicate identities, model and price
drift, substituted billing or grading records and an altered journal.

## Synthetic adapter contract

1. Build an ordered, private batch of `Assignment` fixtures using only test
   data. One launch ordinal represents one arm, including the baseline
   discovery in the two ARCI stages. Use separate tasks for preflight. Keep
   the task key fixed across attempted retries. Freeze the input count
   including overhead and the output ceiling including reasoning. The adapter
   accepts counts measured by the operator and does not tokenize prompts.
2. Bind the independently reviewed `budget.quote(config)["sha256"]` and the
   synthetic revision digest in `Terms`. The registration digest and
   `commitment(roster)` complete `Review`. A quote includes fixed charges,
   tax reserve, prior costs, stage capacities and the whole-trial spending
   ceiling. The batch must fit even if no free usage applies.
3. Call `rehearse(path, config, review, roster, fixture, archive)` on a new
   private synthetic journal. Both callbacks are trusted local Python code.
   Require an isolated, network-disabled process. The adapter cannot sandbox
   an arbitrary callback or prove that an archive exists outside the runner.
4. The archive receives an opening `Head`, then an `Admission` and an
   `Entry` for every task, then the final `Head`. Acknowledge each event by
   returning `digest(event)` only after preserving the complete private record.
   The callback receives the reservation after the durable SQLite commit and
   before the synthetic provider stub runs. On any uncertainty, preserve
   the incomplete records and stop. No refund, retry, resume or replacement
   journal is supported for an interrupted batch.
5. The fixture's `terms()` must match the reviewed terms before each debit.
   Its `respond(call)` receives only an opaque binding and token limits.
   Independently retain each `Reply` with the binding, unique request digest,
   revision, timestamps in microseconds, token usage, synthetic charge and
   synthetic answer. A refusal or exhausted answer is a billed task failure.
   Provider or grader faults halt the run. Monetary values use integer
   micro-US dollars. `Head.paid` sums synthetic per-request charges only.
   The journal's reserved balance includes full fees and tax provisions.
6. Pin `digest(final_head)` externally. Call
   `reconcile(path, config, review, roster, events, replies, expected_head_sha256)`
   using the independent operator transcript and separate provider archive.
   It checks every stage ordinal, task identity, checkpoint, bill, response,
   snapshot and grade and audits the original debit journal. Keep the private
   events and responses out of public reports.

## One-action sandbox

The grader starts from a fresh in-memory sandbox. Inventory accepts a single
JSON object with exactly `src`, `dst` and positive integer `units` for an
affordable transfer between existing distinct keys. Repository edits accept
only `path` and `text` for a single existing in-memory file. No filesystem
operation is available to the agent. Planning and extraction accept one
strict JSON object. Duplicate keys, invalid answers and extra commands fail.
Only the trusted grader's final snapshot or parsed answer determines success.

## Remaining operator obligations

The real operator must independently enforce credentials, reviewed model
and rates, tokenization, provider response identity, durable archive custody,
real timestamps, access restrictions, and non-overlapping launches. Freeze
the runner and prospectively approved protocol separately. This fixed
synthetic walk does not enroll campaigns or infer future adaptive decisions.
The [Bellman replay](../../pilot/README.md) and the production ledger audit
remain required. Reject the study if the original reservation stream, the
provider's billing record or the verified paid prefix cannot be reconciled.

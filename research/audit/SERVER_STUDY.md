# Randomized server study proposal

**Unregistered, closed to live execution.** This study addresses a possible mechanism for timing effects. It cannot qualify a decision rule. The observational paper can be reviewed and released separately. No API key, scheduler, service or callback is part of this design.

## Intervention and scope

The historical [AgentDojo probes](CORRECTIONS.md) compared one session after a campaign with five fresh sessions. The proposed experiment assigns request handling to either a persistent server reused within a sequence or an isolated fresh process per request. Freeze a single open-source agent, two identical worker images, deterministic tool sandbox, one model snapshot, decoding parameters and a public licensed set of eight agent tool-use tasks with executable binary graders. No production tools, personal data or real external actions. Forks of a mutable environment must be reset to a signed snapshot before every request. Archive the task licenses and versions.

There are two different questions. A test of model-server reuse requires an independently supplied machine capable of hosting the frozen model server. No such machine has been provisioned. With a paid model endpoint, the experiment can instead vary **agent worker** reuse and measure that effect under the endpoint. Its backend sessions cannot be controlled or audited from the client. Freeze one intervention before registration and never pool or silently substitute the two.

## Proposed primary question

Prioritize the open-weight model-server experiment. Estimate whether reusing the model process changes within-slot absolute operational-success drift in this setup. Keep the agent and tool state fresh in both arms. Concurrency, retry rules, session history and timeout policy are controls, not additional interventions. A change in drift does not establish false regressions, a general independence failure or any effect on a release decision. A false-verdict study would need a separate known-null population and its own error and power design.

Before registration name the independent operator, agree on compute and storage limits and verify the open weights, agent, task and grader licenses. Pin the exact executable images, weights, tokenizer, task content and versions, prompts, seeds, decoding, tool environment, timeouts, washout intervals, reset evidence and clock resolution in a signed manifest. Publish the analysis revision, stopping policy, failure taxonomy, budget ceiling and data retention and disclosure rules together. All remain open gates. Do not use the public rehearsal sequence or any exposed holdout data.

## Preregistration and allocation

- A separate operator registers 96 independent matched blocks. Each has two predeclared time slots, each with the same eight tasks in four repeats. Use one identical, independently shuffled task order per repeat within both slots of a block. Give each request one fresh context and exactly one scored tool choice. No continuations. Pin cap, region, cache policy, load, concurrency one, inter-request delay and reset/warmup procedure. No uncounted inference in warmup.
- In each block assign persistent then isolated or the reverse by one independent fair bit. Use clean workers and a documented washout at both boundaries. Record process identifiers, reset attestations, actual timing and any interference. Run a synthetic no-model rehearsal to check slot accounting before enrollment. Blind the scorer to assignments.
- Before the first real request publish the signed protocol, inclusion list and digests, the hash of a secret held by the operator, and an explicit future public randomness round plus outage policy. After the round derive allocation from the secret, beacon randomness, protocol hash and distinct block domains. Release the secret and receipts after close. No reassignments, replacements, interim tests or seed shopping. External registration, beacon and live execution all require approval.
- Track 192 slots, 32 requests per slot and 6,144 requests in total. Log every attempt before sending. Disable retries. Count missing/invalid replies, tool errors and infrastructure timeouts as operational non-successes for this endpoint, with their reasons retained. A verifier may separately report whether a timeout completed an action. Never silently overwrite a result. If a block cannot start, an assignment leaks, washout fails, a cap trips or the contract changes, stop and publish incomplete status. No confirmatory test on a selected prefix.

## Offline rehearsal

Run `python -B -m research.audit.rehearsal` with the source path configured as in the [record specification](INTEGRITY.md). It checks synthetic inventory, order, version pins, process and context isolation, serialized timing, retry count and grading categories. No block is dropped for ties or missing replies. The signed primary direction is persistent minus isolated. Check the randomization tail conditional on nonzero differences. The rehearsal cannot validate the physical server, prove exchangeability, authenticate records or approve registration.

## Endpoint and precision

For each slot, compute the absolute difference between operational success fractions in repeats 1–2 and 3–4. Each half covers the same tasks twice. Compare persistent minus isolated drift within each block. Publish the full 96 paired differences, their mean, the number above and below zero, and the tie count. The primary two-sided sign randomization test under the sharp no-effect null removes ties and doubles the smaller binomial tail, capped at one. With zero informative blocks return one. Independent flips require no cross-slot interference. The effect includes startup and operating conditions in the registered configuration.

A two-sided .05 test with 96 informative blocks rejects at 59 or more positive or negative differences. If all are informative and independent and the probability of the predicted sign is .70, the probability of at least 59 positive differences is about .972. Ties reduce precision. This is an illustrative alternative, with no guarantee of that effect or that many informative blocks. Report timeout rate, action instability, graded-only drift, period effects, error strata, latency and accounting descriptively. The rehearsal uses [design.py](design.py) for the sign test. An external reviewer must independently reconstruct the paired differences and the exact randomization tail from the signed logs.

## Budget for review

| Item | Limit |
|---|---:|
| Offline design, audit, simulations and paper | $0 model spend |
| Owner-supplied model server | $0 external tokens, compute quote required |
| Optional hosted worker study | 6,144 requests, no retries |
| Per-request tokens including instructions and all generated tokens | 1,024 input / 256 output |
| Full study tokens | 6,291,456 input / 1,572,864 output |
| Illustrative standard API total before tax | $11.79648 |
| Proposed stop before any request that could exceed | $12.00 before tax |

The hosted example uses the [GPT-5.4 mini model card](https://developers.openai.com/api/docs/models/gpt-5.4-mini), snapshot gpt-5.4-mini-2026-03-17, at $0.75 and $4.50 per million input and output tokens. No free quota, cache savings or promotional credit is assumed. No billed tools. Verify exact serialized request lengths and provider limits before registration. If a task does not fit, revise the design before enrollment. The illustration excludes hosting, taxes and independent labor. It is not a quote for reproducing the original local model server. Recheck prices, sharing policy, licenses and availability before requesting approval. No top-up requested.

## Independence and publication

A custodian outside the development account holds keys, inputs, randomization and immutable logs. Supply redacted append-only receipts, signed raw hashes, cost reconciliation including partial failures, and a complete deviation log. Independent reviewers replay the primary test and verify the job and reset counts. Publish favorable, null, adverse and interrupted outcomes under the approved publication plan. Do not infer anything about other agents, service providers or environments from this one intervention.

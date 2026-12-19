# Low-disagreement confirmation protocol

Registered 2026-12-15 after development and a four-request connectivity
pilot. Freeze [sparse/1](sparse_lock.json) before either confirmation.
The LF lock digest is
`41405e7abd58dbb287324902591a47a3d2b44d2e3d1968a33a2ef1c9e8c4cbbf`.
No more changes to the policy on these draws. No retries after seeing
an outcome. The same policy applies for each task count and margin
regardless of source or condition.

## Primary comparison

Use the eight [archived designs](sparse_arrays.py) from Gate 2. Two
distinct tool setups, 100 or 200 tasks and 2- or 3-point margins. At
each design take 20,000 new confirmation resamples for zero loss and
20,000 for candidate-pass thinning with expected loss twice the margin.
Score unchanged PASS and regressed BLOCK against agentstats 0.14.0
curated no_regression at 10 runs per arm. Every inconclusive or error
counts as unsuccessful. Report the original Bellman on common draws too.

Average the eight designs equally per endpoint. Require both observed
gains positive with simultaneous one-sided 95% paired Hoeffding lower
bounds above zero, subtracting sqrt(2 ln(40)/160000). Require all 16
empirical mean power costs at most 20 launches and a hard cap of 41,
including discovery. Report all individual losses and ties. Use the
same fixed synthetic guardrail design as Bellman with its original
rule. Separately check independent sparse boundary laws with 1% or
6% reference disagreement. Exact validity requires the assumptions of
[the paired rule](../docs/STATISTICS_BELLMAN.md#statistical-contract).
Keep the earlier rules and defaults on other suites.

Check the first 20 archived rounds unperturbed in recorded order.
Report archive equality (10,000 draws) and shared incidents (5,000)
as diagnostics per design. The incident condition applies a common
20% shock chance per round with 40% thinning of candidate passes
on affected rounds. The historical bootstrap can retain within-round
dependence. No distribution-free inference to future providers.

## Independent live check

Use the [Banking77 test split](jev_calibration/data.py) and disjoint
pilot IDs from local collector protocol SHA-256
`220a9d235a1ad8c6c48932c27e05999e68bac4c620205f11a78609d2ceb3a262`.
Only public classification inputs and label choices go to the model.
Collect both identical arms on 200 tasks for 20 rounds, one request per
item, up to 14 workers at 30 requests per second, no retries, USD 6 cap
including the pilot. Use gpt-4.1-mini-2025-04-14, temperature 0.3,
six output tokens. Use the first 100 and all 200 registered IDs.
Score both margins, the unchanged arm and deterministic planted losses
of 2m, additionally m for diagnostics. For each round rank candidate
passes by SHA-256 of `sparse-live/1|ROUND|ITEM_ID` (round 1 through 20)
and flip the first n times the desired loss. Compare all registered
prefixes on the same data as the historical study. This fixes the loss
relative to the observed candidate. It provides no independent population
truth or power estimate. Do not pool these nested replays with the
primary comparison.

If collection stops, report the reason and all errors. Score any
contiguous fully observed prefix with at least ten full rounds for
both arms as exploratory only, truncating both methods to available
data. If shorter, report collection diagnostics only. Preserve all
receipts, including incomplete rounds.

# A single loss margin with complete-round decisions

**Opt-in in this checkout.** The default gate, the floor and critical-task
gate, and the interval gate keep their original rules. The new rule is
`arci-change/4`. A [development comparison](../bench/TUNED.md) found no
basis for switching the default or claiming a competitive win.

For 100 or 200 independent task pairs and a 2- or 3-point margin, see
the later [Bellman rule](STATISTICS_BELLMAN.md) and its separate
[confirmation study](../bench/BELLMAN.md).

## Running the gate

Choose the tasks, versions, grader, retry policy, acceptable loss, unit and
round cap before collecting evaluation data. The margin must be positive,
below one and a multiple of 1/200. Use fresh state and a common rubric.
For example, a two-point margin means an absolute change of 0.02 in the
average task pass probability. All registered tasks have equal weight.

```sh
arci plan change --rule tuned --tasks 100 --margin .02 --max-rounds 9,10,20 \
  --differ .20 --loss .04 --error-rate .005 --simulations 1000 --seed 25

arci check-change --rule tuned --margin .02 --max-rounds 10 --format csv \
  --baseline 'python evaluate.py old {out}' --candidate 'python evaluate.py new {out}' \
  --out-dir campaign

arci change-report campaign --redact-task-ids
```

Replace the example commands with your harness. Each writes one row per task
to its output file, with columns `task_id,outcome,round`. Discovery registers
the task IDs. It costs one launch and contributes no observations. Each
evaluated round costs two launches. Ten rounds therefore allow up to 21
launches. Set a hard limit with `--max-launches`. An unaffordable next round
leaves the campaign inconclusive. A planner estimate of mean cost cannot
enforce a hard limit.

The planner includes an unchanged scenario. Repeat `--loss` for other truths
and use `--target-verdict BLOCK` to plan regression detection. For disagreement
D and loss L, its probabilities of a loss and gain are D/2 + L and D/2.
It models independent, identically distributed task pairs and independent
per-arm errors, even in round mode. It cannot simulate a baseline rate
shift from differences alone. Inspect the estimated power, error frequency,
mean, 95th percentile and maximum launches. A recommendation requires the
lower endpoint of the per-estimate 95% Wilson interval to meet the target
(default 80%). This is a planning aid. Choosing among estimates can introduce
selection bias. The planner marks caps that cannot pass on all ties.

Use `--cluster round` on both commands for shared disturbances across tasks.
At margins of 10 and 2 points the all-ties minimum is 39 and 203 rounds
respectively. Suite size alone cannot compensate for a lack of fresh rounds.
The pair budget is at most 100,000. Incompatible options include interval
margins, floor and critical-task options, `--example` and `--same`.

The Action uses `mode: check-change`, `rule: tuned`, `margin: '0.02'` and
`max-rounds: '10'` with the usual commands, format and output directory.
The runner must install the version that includes this rule. Pin a reviewed
checkout before use. Existing published releases may lack the switch.

## What a decision means

Let A and B be the binary baseline and candidate labels. Put D = B − A.
For margin m, PASS asserts the mean loss E[A − B] is strictly below m.
BLOCK asserts it is strictly above m. At equality either assertion is wrong.
The scope is the registered tasks. PASS can occur when both versions fail
every task. It cannot establish absolute quality or superiority.

For a missing label, allow both binary completions and leave each observed
label unchanged. Let l and u be the smallest and largest possible D. Missing
both gives [−1,1]. A baseline pass alone or a candidate failure alone gives
[−1,0]. A baseline failure alone or a candidate pass alone gives [0,1].
This requires a meaningful latent outcome for every attempted arm. An absent
task row within a valid round counts as a missing arm. A missing launch,
malformed input, unidentified task or duplicate row is a structural error.

For N tasks and a registered cap K the pair stake is

```text
q = clamp(floor(sqrt(37 × 64² / (N × K))), 1, 32) / 64.
```

The round stake is 9/10. Starting each product at one, multiply by

```text
PASS factor     1 + q (l + m) / (1 − m)
BLOCK factor    1 − q (u + m) / (1 + m).
```

Pair mode uses one factor per task. Round mode uses just one factor per
round with l and u replaced by their averages. A crossing requires a product
of at least 40 at a complete round end. The kernel compares integer products
exactly. Rounded wealth in reports is for display only.

At each complete look, a BLOCK crossing takes precedence over the statistical
error tolerance. Otherwise more than 5% errored arms cumulatively yields
ERROR. Exactly 5% is allowed. A PASS crossing without a warning yields PASS.
With a warning it stops as INCONCLUSIVE. Otherwise continue to the next
affordable round, up to K. Structural failures invalidate the evaluation
before these statistical rules apply.

Two warnings persist once raised. A single round with over 5% of arms
errored raises one. From round four, compare baseline successes per
registered attempt in the first floor(r/2) rounds to the rest. An absolute
shift of at least 20 points raises the other. Both warnings can miss changes.
The separate per-task warning uses observed wins and losses and has its own
[conditional null](design/0038-per-task-warning.md). Selective missingness
can violate that condition even when the main gate is conservative.

## Why complete-round stopping preserves the error bound

Condition on the registration and everything observed through the preceding
round. Assume truthful observed labels, well-defined latent outcomes, fresh
rounds, no order effects and a stable conditional suite mean. Under the PASS
null the conditional mean of D averaged over tasks is at most −m every
round. Under the BLOCK null it is at least −m every round. An unconditional
average over a period of drift does not suffice.

Every factor is at least 1 − q > 0. Replacing a latent D with l for PASS or
u for BLOCK can only decrease the corresponding product, path by path.
Missingness may depend on the labels. The future conditional null must
still hold given that history.

In pair mode assume the complete latent differences across tasks are
conditionally independent given the past. The arms within a pair can be
coupled. For complete labels the conditional expectation of the product of
one round's factors equals the product of their conditional expectations.
By the arithmetic–geometric mean inequality this is bounded by their
arithmetic mean raised to N. That mean is at most one under the corresponding
null by linearity. This permits tasks with different pass probabilities.
In round mode the single factor is linear in the round mean. Its conditional
expectation is at most one without any independence assumption within the
round.

Thus each process is a nonnegative supermartingale at complete round ends
under its own null. Ville's inequality gives a probability at most 1/40
of ever crossing in that direction, including at a data-dependent stopping
round. At equality the union bound gives at most 1/20 for either wrong
assertion. These bounds cover one registered campaign. Restarting until
green, changing the cap after seeing outcomes or dropping bad rounds voids
the interpretation.

Both directions use the same stake. Since log(1 + x) ≤ x, the sum of
(1 − m) times the PASS log increment and (1 + m) times the BLOCK log
increment is at most q(l − u) ≤ 0. Summing over all factors rules out
simultaneous crossings. Vetoes only remove possible assertions. The same
argument permits a bounded stake selected from earlier complete rounds,
which is how the offline challengers are evaluated. The CLI always uses the
fixed registered stake.

## Evidence and rollout

The rule file commits to the ordered inventory, margin, unit, stake, K,
5% tolerance and grading fields. The campaign records the digest, arm
order and budget. Each sealed `arci-change-decision/4` records the complete
prefix, cumulative counts, warnings, wealth displays, exact crossing flags
and predecessor link. Use `arci verdict` with the rule and the baseline and
candidate snapshots in order, excluding discovery. Include `--previous`
with the immediately preceding decision to reproduce the campaign seal.

`arci change-report` checks the manifest, registration and decision chain
and recomputes the gate from local scored snapshots before emitting
`arci-change-report/3` or Markdown. Digests detect changes but do not
authenticate the producer. Never reuse a v4 prefix under a different rule.
For rollback, omit `--rule tuned` on future campaigns and retain a compatible
reader for archived evidence. Promotion would require a new reviewed release
decision after independent validation and the small-suite checks.

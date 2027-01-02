# ARCI reference

For saved trials, the [audit command](recipes/audit.md) reports timing, repeat disagreement, missing grades and timeouts. A completed audit exits 0 even when it finds issues. It never issues a verdict.

For the question whether an average really moved between two saved results, the [compare command](recipes/compare.md) answers better, worse or cannot tell, with a 95% range that covers missing grades. It is not a release gate.

This page began as the README of 30 November 2026 and has grown since. The short README is the [front page](../README.md).

ARCI runs your own test command on the old and the new version, pairs fresh results on the same tasks, and gives PASS, BLOCK or INCONCLUSIVE against the loss you agreed to tolerate before either was scored.

1. [`arci plan change`](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/plan-change.md) shows what your round budget can decide under the pass rates you assume.
2. Compare two plugin versions from [`examples/plugin_eval/`](https://github.com/ajaysurya1221/agent-reliability-ci/tree/main/examples/plugin_eval/). This [example](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/claude-plugin-eval.md) runs on your Claude account and incurs charges.

   ```sh
   eval_flags="--runs 1 --ablation none --threshold 0 --model haiku --judge-model haiku \
   --no-publish --trust-plugin --max-cost-usd 0.5 --json {out}"
   arci check-change --format claude-plugin-eval --max-rounds 67 --margin 1/10 \
     --baseline "claude plugin eval ./verdict-explainer-v1 $eval_flags" \
     --candidate "claude plugin eval ./verdict-explainer-v2 $eval_flags"
   ```

3. Compare recent Claude Code or Codex logs with earlier days using [`uvx --python 3.14 realornoise`](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/logs.md). Packaged example data:

```text
RESULT: REAL DROP
reasoning tokens per response 986 (42)      529 (14)     -46%    real drop
```

## New in 3.0

- `arci check-change --format claude-plugin-eval` compares two plugin versions on fresh rounds. Use `arci convert --from claude-plugin-eval` to read a saved export. [Plugin recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/claude-plugin-eval.md)
- `arci plan change` projects the chances of PASS, BLOCK and INCONCLUSIVE for a round budget. For six tasks with independent arms at 95% each, cap 20 gives about a 65% chance of PASS. Of caps 20 and 67, cap 67 reaches the 80% target. [Planner output](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/claude-plugin-eval.md#real-runs)

One maintainer ran each plugin comparison once on 30 Nov 2026 with Claude Code 2.1.322, `haiku` as model and judge, six cases and a cap of 20 rounds. These were individual runs of the example before its wording fix, not a study. [Archived plugins](https://github.com/ajaysurya1221/agent-reliability-ci/tree/main/tests/unit/integrations/real/claude_plugin_eval/plugins/)

| Change from v1 | Verdict | Baseline runs passed | Candidate runs passed | Approx. cost |
|---|---|---:|---:|---:|
| v3 deleted the INCONCLUSIVE rule | **BLOCK at round 11** | 64 of 66 | 43 of 66 | US$0.27 |
| v2 added one “under 15 words” line | **INCONCLUSIVE after 20 rounds** | 117 of 120 | 115 of 120 | US$0.49 |

In Study Note-0 on Gemma 4 12B, dropping the agent’s working note gave BLOCK at round 1, and an identical copy gave PASS at round 6. Qwen 3.5 4B passed 2 of 8 warm-up tasks and was not admitted, so the registered two-model showcase did not happen. [Study Note-0](https://github.com/ajaysurya1221/agent-reliability-ci/blob/3a63511d95a298be13745b72e740257b1135ee90/plan/exec/v2/study/RESULT-note-0.md)

## Optional launch ledger

**Experimental and off by default.** On one trusted, persistent POSIX runner,
initialize once with `arci ledger init --ledger PATH`. Enroll every campaign
in order with `arci check-change --ledger PATH --campaign-id ID`. Use one
serialized scheduler, one never-restored ledger and an independent archive of
its head and every receipt. Halt on any discrepancy. An ephemeral CI disk or
a restored database breaks the guarantee.

The empty-start budget permits at most 41 **outer command attempts** per
campaign, 20K on the first K admissions and 20K + 60 in any K consecutive
admissions. Count discovery and failures. Internal retries, API calls and
dollars fall outside this limit. Small suites may never accumulate enough
credit to PASS with all ties. See [operation, verification and recovery](recipes/launch-ledger.md).

## One command for two versions

In 3.14.0 and later. The
[recipe](recipes/check-change.md#check-your-branch-against-main) shows how to use it.
[Record 0047](design/0047-check-against-a-branch.md) gives the reasons.

| Option of `arci check-change` | Meaning |
|---|---|
| `--against REF` | Compare your files with the commit where your branch left `REF`: a branch, a tag or a commit. |
| `--command COMMAND` | The test command for both versions. It must contain `{out}`. It takes the place of `--baseline` and `--candidate`. |
| `--tests PATH` | Both versions use the new version of this file or folder. Can be repeated. `--tests none` says that changed tests are part of the change. |
| `--copy PATH` | Give both versions a copy of a file or folder that Git does not track. Can be repeated. |

Paths start at the folder you are in. `--ledger`, `--example`, `--same`, `--rule low-disagreement`,
`--pause-after` and `--resume` cannot be combined with `--against`. Every other option has its usual
meaning.

ARCI writes `against` to two files. In `plan.json` it holds `ref`, `command`, `tests` (`null` without
`--tests`, an empty list for `none`) and `copy`. In `provenance.json` it holds:

| Field | Content |
|---|---|
| `old_commit` | The commit where the branch left `REF`. |
| `head_commit` | The commit that is checked out. |
| `old_tree`, `new_tree` | The Git trees that ran. `old_tree` holds the new tests if `--tests` named some. |
| `uncommitted_files` | How many files in the new version differ from `head_commit`. |

## The check-change interval rule

**Status: opt-in.** `arci check-change --rule interval` selects this rule. It is never the default. It is in `agent-reliability-ci` 3.8.0 and later. The other values of `--rule` are [`case-history`](#the-check-change-case-history-rule), [`random-order`](#the-check-change-random-order-rule), [`random-cases`](#the-check-change-random-cases-rule) and `low-disagreement`, a [research shadow](recipes/low-disagreement-shadow.md) that is not for release decisions. Without `--rule`, `check-change`, `arci verdict` and `arci change-report` behave as before. [Recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md#interval-rule) · [Statistical contract](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STATISTICS_INTERVAL.md) · [Design record 0030](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/design/0030-interval-rule.md) · [Design record 0033](design/0033-interval-rule-after-gate-2.md)

```text
arci check-change ... --rule interval --max-rounds K [--block-above R] [--pass-below R]
```

### What the evidence allows

Words used here: a setup is one agent program with one model and one temperature. A wrong statement is an interval that lies entirely above or entirely below the true loss. A planted loss is made on purpose, by turning a random share of the new side's passes into fails. Registered means fixed in the study's plan before the count. Undecided means neither BLOCK nor PASS by the last round. The stake is one fixed number inside the rule's arithmetic, set by the number of tasks and planned rounds. The bound is the 2.5% limit the proof puts on each kind of wrong statement when its conditions hold. The proof is the mathematical argument in the statistical contract linked above.

- On 120 published reruns of 12 agent setups, the interval's sixteen registered wrong-statement shares were between 0.33% and 1.00%. The bound is 2.5%.
- On 500 tasks with five rounds it blocked 1,914 of 2,400 planted 5-point losses (79.75%). The released stakes, read the same way, blocked 1,522 (63.42%). **The rule missed the bar registered for it** (1,935), and the registered answer of the study is no.
- That comparison is on records an earlier study had already counted. The stake used on 500 tasks first met fresh records later, in Gate-2 (below).
- On fresh reruns of four setups, all 13 wrong statements (8 and 5 of 800) came from one setup. For that setup alone the shares were 8 and 5 of 200 (4.0% and 2.5%), against a bound of 2.5%. The other three setups decided almost nothing. Runs that differ from one another as a whole are outside the proof. This setup is a hint of that, chosen after the count. It is not a finding.
- On 50 tasks with five rounds the rule was undecided on 72.8% of comparisons of an agent with its own reruns.
- Planted losses are not real regressions. A real regression can be concentrated on a few tasks.
- Gate-2 collected fresh reruns of four hosted models from two providers: 96 agent tasks and 500 tool-calling tasks, 32 of 48 registered rounds, one span of rounds registered as about 16 hours. Two identical setups were compared in campaigns of five rounds. At each size 0 of 400 campaigns claimed a larger loss than the true one and 0 of 400 a smaller one, against a bound of 2.5% for each kind. The campaigns reuse the same 32 rounds. These counts use two of the four models, one for each provider.
- The study's registration says that this clean count does not show much by itself. No registered check flagged that rounds differ. The proof holds for tasks that vary independently within a round. The study says nothing about other models, other suites or other days.
- In Gate-2, with five rounds, the rule blocked a planted 5-point loss in 392 of 400 campaigns at 500 tasks. At 96 tasks it blocked 22.5% and 18.5% and was undecided in about 4 of 5. A paired test with one look blocked about 53% there, so the interval rule is the more cautious of the two on a small suite. [How large a suite](recipes/check-change.md#how-large-a-suite-and-why-this-rule)

Sources: [Gate-0 result](https://github.com/ajaysurya1221/agent-reliability-ci/blob/2d55b8e3524bebfc4562afd003dbeda1f7aa903f/plan/exec/v2/study/RESULT-gate-0.md) (commit `2d55b8e`) and [Gate-1 result](https://github.com/ajaysurya1221/agent-reliability-ci/blob/c9d0135b7c3e7939c4c1f874ff2f52f9249c5313/plan/exec/v2/study/RESULT-gate-1.md) (commit `c9d0135`) and [Gate-2 result](https://github.com/ajaysurya1221/agent-reliability-ci/blob/9b4f9a0/plan/exec/v2/study/RESULT-gate-2.md) (commit `9b4f9a0`).

### Options

| Option | Action input | Meaning |
|---|---|---|
| `--rule interval` | `rule: interval` | Select the interval rule. Requires `--max-rounds`. Refused with `--margin`, `--floor`, `--critical`, `--critical-margin`, `--cluster round`, `--example` and `--same`. |
| `--block-above R` | `block-above` | BLOCK when the lower limit of the mean loss reaches `R`. Default `1/50` (2 points). At least 0 and below `--pass-below`. |
| `--pass-below R` | `pass-below` | PASS when the upper limit of the mean loss reaches `R`. Default `1/20` (5 points). Below 1. |
| `--max-rounds K` | `max-rounds` | Required with this rule. The planned number of rounds, from 1 to 100000, with at most 100000 pairs (tasks times rounds). It is part of the rule: with the number of tasks it fixes the stake. |

`R` is a fraction or a decimal and a whole multiple of `1/200` (half a point). `--block-above` and `--pass-below` are refused without `--rule interval`. Every refusal exits 3 before any evaluated launch. Allowed with this rule, with their usual meaning: `--plan-only`, `--provenance`, `--pause-after`, `--max-launches`, `--max-minutes`, `--max-cost-usd`, `--judge-check`, `--format`, `--timeout-seconds` and `--out-dir`.

The mean loss is the old pass rate minus the new pass rate over the registered tasks. At each complete round end ARCI checks ERROR first, then BLOCK, then PASS, and stops at the first decision. If neither limit has reached its margin after round `K`, or a budget option stops the campaign earlier, the verdict is INCONCLUSIVE. Before any evaluated launch, a plan that cannot reach PASS when every pair ties is refused, and the message names the smallest `--max-rounds` that can, if one exists within 100000 pairs. The plan check does not look at budget options. At the default `--pass-below` that takes 143 pairs.

The Action passes each of the three inputs only when it is set. A margin that starts with a dash is passed in the form `--block-above=R` or `--pass-below=R`, so that a negative value reaches the range check instead of being read as an option. With `rule: interval` and no `max-rounds`, the Action stops in its first step. When a campaign with one of these inputs is refused before any evaluated launch, the job summary shows the refusal message under `## VERDICT: ERROR (exit 3)`. When the command-line parser refuses a value, for example `max-rounds: eight`, the summary names the option and never the value: `the value given for --max-rounds is not valid`. With one of these inputs the Action keeps the output of `arci check-change` in `$RUNNER_TEMP/arci-check-change.log` for the rest of the job; it is not uploaded.

### Rule file: `arci-change/3`

`rule.yaml` of a campaign with this rule. Unknown fields are refused. There is no `margin` and no `stakes` field.

| Field | Value |
|---|---|
| `schema_version` | `arci-change/3` |
| `suite_id` | Name of the suite. |
| `tasks` | The registered task IDs. Their number is `N`. |
| `alpha` | `"1/20"` |
| `block_above`, `pass_below` | The two margins as fractions in lowest terms, such as `1/50` and `1/20`. A block margin of zero is `0`. |
| `grid` | `200`. Margins and limits are whole multiples of `1/200`. |
| `stake_64ths` | The stake in 64ths, from 1 to 32. It is computed from `N` and `max_rounds`: 24 for 50 tasks and five rounds, 7 for 500 tasks and five rounds. A file with another value is refused. |
| `max_rounds` | The planned number of rounds `K`. |
| `max_errored_pairs` | `N * K / 100`, rounded up. More errored pairs than this end the campaign in ERROR. A file with another value is refused. |
| `score`, `pass_at_least` | Optional, as in the earlier rule formats. |
| `cluster` | `"none"` |
| `fixed_before_runs` | `true` |

`rule.sha256` holds the digest of the rule. `plan.json` of such a campaign has no `margin` key. It holds `rule: "interval"`, `block_above`, `pass_below` and `stake_64ths` next to the version-2 campaign keys, and `arci change-report` checks each against the rule. `arci verdict RULE --baseline ... --candidate ...` replays a rule file of this format. An ARCI from before this rule refuses the file with exit 3.

### Decision record: `arci-change-decision/3`

One sealed `decision.json` per complete evaluated round, and the `--json` output of `arci verdict` for a rule of this format. It holds `record_sha256`, `schema_version`, the full `rule`, `rule_sha256`, `normalisation`, `inputs`, `round_digests`, `rounds_registered`, `rounds_supplied`, `last_round_evaluated`, `stopped_at_round`, `history`, per-task counts in `tasks`, `verdict`, `exit_code`, `reasons` and `previous_sha256`.

Each entry of `history` is one round end:

| Field | Meaning |
|---|---|
| `round` | Round number, from 1. |
| `errored_pairs`, `losses`, `ties`, `gains` | Totals through this round, not per round. |
| `lo_now`, `hi_now` | Lower and upper limit from this round end alone. |
| `lo`, `hi` | Running limits: the largest `lo_now` and the smallest `hi_now` so far. These decide the verdict. |
| `verdict` | The verdict at this round end. |

**Units.** The four limits are whole numbers `j` on the grid. A limit `j` is a mean loss of `j/200`, so each step is half a percentage point: `8` is 4.0 points and `-34` is -17.0 points. `-200` in a lower limit and `200` in an upper limit mean **no limit yet**. They are not a loss of 100 points.

### JSON report: `arci-change-report/2`

`arci change-report DIR --json FILE` writes this schema for a campaign of this rule that was not continued. A report of any other campaign stays `arci-change-report/1`, except for [continued campaigns](#paused-and-continued-campaigns), the [case-history rule](#the-check-change-case-history-rule), the [random-order rule](#the-check-change-random-order-rule) and the [random-cases rule](#the-check-change-random-cases-rule). Version 2 has every field of version 1 in the same order, plus these after `margin`:

| Field | Meaning |
|---|---|
| `margin` | Always `null` for this rule. |
| `rule` | `"interval"` |
| `block_above`, `pass_below` | The two margins as fractions, such as `"1/50"` and `"1/20"`. |
| `grid` | `200` |
| `stake_64ths` | The stake in 64ths. |
| `tasks` | Number of registered tasks. |
| `interval` | The final interval as text in percentage points, such as `"4.0 to 23.0 points"`. A missing end reads `no lower limit yet` or `no upper limit yet`. `null` when no round was evaluated. |
| `limits_crossed` | `true` when the lower limit is at or above the upper limit. The conditions probably do not hold then. |

Each entry of `history` holds `round`, `pairs`, `losses`, `ties`, `gains`, `errored_pairs`, the four limits `lo_now`, `hi_now`, `lo`, `hi`, the four point strings `lower_points_now`, `upper_points_now`, `lower_points`, `upper_points`, and `verdict`, in that order. All counts are totals through the round.

| Field | Unit |
|---|---|
| `lo_now`, `hi_now`, `lo`, `hi` | Grid numbers `j` in half points, as in the decision record. `-200` and `200` mean no limit yet. Divide by 2 for percentage points. |
| `lower_points_now`, `upper_points_now`, `lower_points`, `upper_points` | The same four limits as strings in percentage points, such as `"4.0"`. `null` means no limit yet. |

To plot the limits, use the point strings, or halve the grid numbers and skip `-200` and `200`. The Markdown report prints the limits in points and writes `none yet` for a missing limit.

## The check-change case-history rule

**Status: experimental and opt-in.** `arci check-change --rule case-history` selects this rule. It is never the default, and ARCI does not recommend it yet. You need ARCI 3.15.0 or later. It decides more often than the standard rule when the real loss is a few points away from the margin, and it is slower when the loss is far from it. That was seen in [replays](../bench/case_history/TABLES.md) of the answers with which the rule was chosen, of other answers from the same study, of launches made up from the published answers of another project and of [whole launches of one more project](../bench/case_history/miro/TABLES.md). It is still open what the rule does if real launches go up and down together strongly. [Recipe, with the numbers and an example](recipes/check-change.md#case-history-rule) · [Statistical contract](STATISTICS_CASE_HISTORY.md) · [Design record 0049](design/0049-case-history-rule.md)

```text
arci check-change ... --rule case-history [--margin R] [--max-rounds K]
```

The rule asks the same question as the standard rule: is the mean loss above or below the margin? It compares each task with its own earlier rounds. At each complete round end ARCI checks ERROR first, then BLOCK, then PASS, and stops at the first verdict. PASS or BLOCK needs a wealth of 40, and [may have to wait](#why-a-side-has-to-wait) after that. If there is no verdict after round `K`, or a budget stops the campaign earlier, the verdict is INCONCLUSIVE.

### Options of the case-history rule

| Option | Action input | Meaning |
|---|---|---|
| `--rule case-history` | `rule: case-history` | Select the rule. |
| `--margin R` | `margin` | The allowed mean loss, as with the standard rule. Default `1/10`. |
| `--max-rounds K` | `max-rounds` | From 6 to 40, default 40. That is at most 81 launches. Tasks times rounds can be at most 100000, so at most 16666 tasks fit with 6 rounds. |

PASS or BLOCK comes at round 6 at the earliest, after 13 launches. ERROR can come earlier. A smaller `--max-launches` is not refused, but then neither PASS nor BLOCK comes, unless you [continue the campaign](#paused-and-continued-campaigns). The plan ends with a warning about it.

Refused with this rule: `--floor`, `--critical`, `--critical-margin`, `--cluster round`, `--block-above`, `--pass-below`, `--example`, `--same`, `--ledger` and `--campaign-id`. The message names every one that was given. ARCI also checks whether PASS is possible at all if no task ever differs, and refuses the plan if it is not. That check comes after the launch that lists the tasks. Every refusal exits 3 before any evaluated launch.

Allowed, with their usual meaning: `--plan-only`, `--provenance`, `--pause-after`, `--resume`, `--max-launches`, `--max-minutes`, `--max-cost-usd`, `--against` with its options, `--judge-check`, `--format`, `--timeout-seconds` and `--out-dir`.

### Rule file: `arci-change/9`

`rule.yaml` of a campaign with this rule. Unknown fields are refused.

| Field | Value |
|---|---|
| `schema_version` | `arci-change/9` |
| `suite_id` | Name of the suite. |
| `tasks` | The registered task IDs. |
| `alpha` | `"1/20"` |
| `margin` | The allowed mean loss as a fraction, such as `1/20`. |
| `shares` | `["1/4", "3/4"]`. Each side has two accounts, and this is how its money is split between them at the start. |
| `smallest_factors` | `["3/10", "1/20"]`. The rule bets less when one result could cut the first account to less than 3/10 or the second one to less than 1/20. |
| `first_verdict_round` | `6`. No PASS or BLOCK comes before this round. |
| `max_rounds` | The planned number of rounds, from 6 to 40. |
| `max_errored_pairs` | 1% of tasks times rounds, rounded up. More errored pairs than this end the campaign in ERROR. A file with another value is refused. |
| `score`, `pass_at_least` | Optional, as in the earlier rule formats. |
| `cluster` | `"none"` |
| `fixed_before_runs` | `true` |

`rule.sha256` holds the digest of the rule. `plan.json` of such a campaign holds `rule: "case-history"`, `margin` and `shares`, and `arci change-report` checks each against the rule. `arci verdict RULE --baseline ... --candidate ...` replays a rule file of this format. ARCI 3.14.0 and earlier refuse it with exit 3.

### Decision record: `arci-change-decision/9`

There is one sealed `decision.json` for each complete round. It has the same fields as the [record of the interval rule](#decision-record-arci-change-decision3). Each entry of `history` is one round end:

| Field | Meaning |
|---|---|
| `round` | Round number, from 1. |
| `errored_pairs` | Errored pairs through this round. Each side counts such a pair as the worst one for its own verdict. |
| `pass_wealth`, `block_wealth` | The score for each verdict at this round end, as text cut off to six digits, such as `"4.41900e+01"`. It starts at 1. `arci check-change` and `arci verdict` print this one as `44.1900`. |
| `pass_crossed`, `block_crossed` | `true` when that wealth has reached 40 at this or an earlier round end. |
| `pass_hold`, `block_hold` | Why a side that has crossed gets no verdict yet: `"round"`, `"lead"` or `"spread"`. `null` if it does not have to wait or has not crossed. |
| `verdict` | The verdict at this round end. |

#### Why a side has to wait

| Hold | Meaning |
|---|---|
| `round` | Fewer than 6 rounds are complete. |
| `lead` | All rounds together do not show a loss below the margin (for PASS) or above it (for BLOCK). |
| `spread` | Whole launches went up and down together: the number of passed tasks changed more from launch to launch than we would expect if each task varied on its own. This can be chance. It can also mean that something touches many tasks at once. The rule cannot tell the two apart. |

The record names the first reason that is true, in the order of this table. A side that waits can still get its verdict in a later round. The [recipe](recipes/check-change.md#when-a-side-has-to-wait) says what you can do, and the [contract](STATISTICS_CASE_HISTORY.md#waiting) has the exact rule.

### JSON report: `arci-change-report/10`

`arci change-report DIR --json FILE` writes this schema for a campaign of this rule, and `arci-change-report/11` for a [continued one](#paused-and-continued-campaigns). Version 10 has every field of version 1 in the same order, plus these at the end:

| Field | Meaning |
|---|---|
| `rule` | `"case-history"` |
| `shares` | `["1/4", "3/4"]` |
| `tasks` | Number of registered tasks. |
| `terms` | The line that names the rule in the output. |

Each entry of `history` also has these fields at the end:

| Field | Meaning |
|---|---|
| `errored_pairs` | As in the decision record. |
| `pass_hold`, `block_hold` | As in the decision record. |
| `baseline_passes_this_round`, `candidate_passes_this_round` | How many tasks passed with the old and with the new version in this round alone. An errored result counts as not passed. |

All other counts are totals through the round. `crossed` names the verdicts whose wealth has reached 40 so far. That is not a verdict: a side can still have to wait. In the Markdown report, the last two fields are the columns `Old passed, this round` and `New passed, this round`.

`pass_wealth` and `block_wealth` have the same six digits as the decision record, written as text such as `"44.1900"`, or with an exponent such as `"1.60360e-13"` when the number is very small or very large.

## The check-change random-order rule

**Status: opt-in.** `arci check-change --rule random-order` (Random Launch Order) selects this rule. It is never the default. You need ARCI 3.16.0 or later. The limit for wrong verdicts has a proof, but no outside specialist has checked it yet. [One live test](../bench/random_order/live/README.md) of the rule, with one model and one project, met all pass marks that we had fixed before. It cannot show the limit of 2.5% itself. Choose the rule if one launch of a round can have a bad moment. [Recipe, with an example](recipes/check-change.md#random-order-rule) · [Statistical contract](STATISTICS_RANDOM_ORDER.md) · [Design record 0052](design/0052-random-order-rule.md)

```text
arci check-change ... --rule random-order [--margin R] [--max-rounds K]
```

A random draw decides which version runs first in each round, and the rule uses that draw. ARCI does not shuffle the tasks. So a wrong PASS and a wrong BLOCK each stay at 2.5% at most, even if one launch of a round has better or worse conditions than the other one and many tasks change at once. This holds under conditions, which ARCI prints with each verdict:

- **The tasks must not influence each other,** for example by using up a rate limit together. [`--cluster round`](recipes/check-change.md#which-rule-to-use) of the standard rule allows that, under other conditions.
- **The real loss stays on the same side of the margin** in good and in bad conditions. An outage in which everything fails often breaks this. In both launches of a round, it hides a real loss. In one of them, it hides half of it. So a loss of up to twice the margin [can get a wrong PASS](recipes/check-change.md#if-the-service-was-down) if this happens in most rounds. The limit for a wrong BLOCK still holds then.
- **A bad moment can hit either version.** If a service fails that only one version uses, [the draw does not help](recipes/check-change.md#if-the-service-was-down). If it is the service of the old version, a PASS can hide a loss. If it is the one of the new version, a BLOCK can be wrong.
- **Nothing reacts to the draw,** and each comparison has a draw of its own.

On steady launches, other rules need fewer launches, as [replays](../bench/random_order/TABLES.md) show: the standard rule for big losses, and the [case-history rule](#the-check-change-case-history-rule), which is still experimental, for a loss close to the margin. For such a loss, the case-history rule also gives a verdict more often. With only a handful of tasks, the case-history rule finds a real loss more often than the random-order rule.

The rule asks the same question as the standard rule: is the mean loss above or below the margin? At each complete round end ARCI checks ERROR first, then BLOCK, then PASS, and stops at the first verdict. PASS or BLOCK needs a wealth of 40. If there is no verdict after round `K`, or a budget stops the campaign earlier, the verdict is INCONCLUSIVE.

### Options of the random-order rule

| Option | Action input | Meaning |
|---|---|---|
| `--rule random-order` | `rule: random-order` | Select the rule. |
| `--margin R` | `margin` | The allowed mean loss, as with the standard rule. Default `1/10`. |
| `--max-rounds K` | `max-rounds` | From 6 to 40, default 40. That is at most 81 launches. |

The rule takes at most 400 tasks. PASS or BLOCK comes at round 6 at the earliest, after 13 launches. ERROR can come earlier. A smaller `--max-launches` is not refused, but then neither PASS nor BLOCK comes, unless you [continue the campaign](#paused-and-continued-campaigns). The plan ends with a warning about it.

Refused with this rule: `--floor`, `--critical`, `--critical-margin`, `--cluster round`, `--block-above`, `--pass-below`, `--example`, `--same`, `--ledger` and `--campaign-id`. The message names every one that was given. ARCI refuses a margin that the standard rule refuses, before any launch. After the launch that lists the tasks, it also refuses more than 400 tasks, and a plan that can miss PASS even if no task ever differs. For this it plays the plan in two fixed orders, and both must end in PASS. Every refusal exits 3 before any evaluated launch.

The check for PASS does not look at the drawn order. So with a margin close to the smallest one that ARCI accepts, PASS can be out of reach in the drawn order, even for two versions that always pass. The plan says so, and the campaign starts all the same. [How to avoid it](recipes/check-change.md#options-of-the-random-order-rule).

Allowed, with their usual meaning: `--plan-only`, `--provenance`, `--pause-after`, `--resume`, `--max-launches`, `--max-minutes`, `--max-cost-usd`, `--against` with its options, `--judge-check`, `--format`, `--timeout-seconds` and `--out-dir`.

### Rule file: `arci-change/10`

`rule.yaml` of a campaign with this rule. Unknown fields are refused.

| Field | Value |
|---|---|
| `schema_version` | `arci-change/10` |
| `suite_id` | Name of the suite. |
| `tasks` | The registered task IDs, at most 400. |
| `alpha` | `"1/20"` |
| `margin` | The allowed mean loss as a fraction, such as `1/20`. |
| `order_seed` | 64 random hex digits. ARCI draws them for each campaign, after the launch that lists the tasks and before round 1. There is no option to set them. If somebody edits or chooses them, the 2.5% does not hold. |
| `first_verdict_round` | `6`. No PASS or BLOCK comes before this round. |
| `max_rounds` | The planned number of rounds, from 6 to 40. |
| `max_errored_pairs` | 1% of tasks times rounds, rounded up. More errored pairs than this end the campaign in ERROR. A file with another value is refused. |
| `score`, `pass_at_least` | Optional, as in the earlier rule formats. |
| `cluster` | `"none"` |
| `fixed_before_runs` | `true` |

`rule.sha256` holds the digest of the rule. The seed is a part of it, and the order of each round comes from it. So two campaigns with the same settings have different orders, and so do a run with `--plan-only` and the real run after it. A [continued campaign](#paused-and-continued-campaigns) keeps the order.

`plan.json` of such a campaign holds `rule: "random-order"`, `margin` and, as with every rule, the order of all rounds in `arm_order`. `arci change-report` checks each against the rule. `arci verdict RULE --baseline ... --candidate ...` replays a rule file of this format. Result files do not say which version ran first, so the verdict holds only if every round was run in the order that the rule file gives. Each comparison also needs [a rule file of its own](recipes/check-change.md#the-seed): with the same file again, there is no new draw. ARCI 3.15.0 and earlier refuse such a file with exit 3.

### Decision record: `arci-change-decision/10`

There is one sealed `decision.json` for each complete round. It has the same fields as the [record of the interval rule](#decision-record-arci-change-decision3). Each entry of `history` is one round end:

| Field | Meaning |
|---|---|
| `round` | Round number, from 1. |
| `old_first` | `true` if the old version ran first in this round. |
| `errored_pairs` | Errored pairs through this round. Each side counts such a pair as the worst one for its own verdict. |
| `pass_wealth`, `block_wealth` | The score for each verdict at this round end, as text cut off to six digits, such as `"4.29043e+01"`. It starts at 1. `arci check-change` and `arci verdict` print this one as `42.9043`. |
| `verdict` | The verdict at this round end. |

### JSON report: `arci-change-report/12`

`arci change-report DIR --json FILE` writes this schema for a campaign of this rule, and `arci-change-report/13` for a [continued one](#paused-and-continued-campaigns). Version 12 has every field of version 1 in the same order, plus these at the end:

| Field | Meaning |
|---|---|
| `rule` | `"random-order"` |
| `tasks` | Number of registered tasks. |
| `terms` | The line that names the rule in the output. |

Each entry of `history` also has these fields at the end:

| Field | Meaning |
|---|---|
| `errored_pairs`, `old_first` | As in the decision record. |
| `baseline_passes_this_round`, `candidate_passes_this_round` | How many tasks passed with the old and with the new version in this round alone. An errored result counts as not passed. |

All other counts are totals through the round. In the Markdown report, the column `Ran first` says `old` or `new`.

`pass_wealth` and `block_wealth` have the same six digits as the decision record, written as text such as `"42.9043"`, or with an exponent such as `"1.60360e-13"` when the number is very small or very large.

## The check-change random-cases rule

**Status: opt-in.** `arci check-change --rule random-cases` (Random Case Draw) selects this rule. It is never the default. You need ARCI 3.17.0 or later. The limit for wrong verdicts has a proof, and [a computer has checked it](../bench/random_cases/lean/README.md). No outside specialist has checked it yet. [One live test](../bench/random_cases/live/README.md) of the rule ran with fresh answers of four models on three open-source projects. All 84 planned campaigns gave the right verdict. The test met all 5 marks that we had fixed before. In 294 extra campaigns so far, ARCI gave one wrong verdict, and no verdict in 22. This test is too small to show the limit for wrong verdicts. Choose the rule if your runs are expensive or slow, each task can run alone, and you want to know about the average over all tasks. [Recipe, with examples](recipes/check-change.md#random-cases-rule) · [Statistical contract](STATISTICS_RANDOM_CASES.md) · [Design record 0054](design/0054-random-cases-rule.md)

```text
arci check-change ... --rule random-cases [--margin R] [--max-pairs K] [--pairs-at-once N] [--old-results FILE ...]
```

The rule has no rounds. ARCI draws one task at random and runs it once with each version. This is a pair, and a coin decides which version runs first. Some tasks get a better chance to be drawn than others, and each result is weighed so that all tasks count the same in the verdict. A wrong PASS and a wrong BLOCK each stay at 2.5% at most, also if the chances of the tasks change from run to run and if it matters which version runs second. This holds under conditions, which ARCI prints with each verdict:

- **The question is fixed before the first pair,** and nobody picks the draw.
- **Nothing reacts to the draw.** Your command runs the task and the version that ARCI names, and otherwise it behaves the same.
- **All answers are fresh, and every run counts.**
- **Pairs that run at the same time do not influence each other.**

The verdict is about the average loss over all tasks during the campaign. ARCI may never draw some of the tasks, so a PASS can hide a single broken task. An outage in which both versions fail can hide a loss. ARCI looks for one and stops, but [it does not find all of them](recipes/check-change.md#if-a-service-fails-during-the-campaign). If a service fails that only one version uses, a PASS or a BLOCK can be wrong.

The rule asks the same question as the standard rule: is the mean loss above or below the margin? After each pair, or after each group with `--pairs-at-once`, ARCI checks ERROR first, then BLOCK, then PASS, and stops at the first verdict. PASS or BLOCK needs a wealth of 40. If there is no verdict after `K` pairs, or `--max-minutes` stops the campaign earlier, the verdict is INCONCLUSIVE. Such a campaign cannot go on later.

### Options of the random-cases rule

| Option | Meaning |
|---|---|
| `--rule random-cases` | Select the rule. |
| `--margin R` | The allowed mean loss, as with the standard rule. Default `1/10`. |
| `--max-pairs K` | The most pairs, from 1 to 20,000. The default is 100 divided by the margin, but at least 500 and at most 20,000. That is 1,000 for the default margin. The campaign has at most `2 K + 3` launches: two for the set-up check, one for the first run and two for each pair. |
| `--pairs-at-once N` | How many pairs run at the same time, from 1 to 64. Default 1. The first pair always runs alone. |
| `--old-results FILE ...` | Earlier results of the old version, in the format of `--format`. Can be repeated. They help to choose the tasks and do not count for the verdict. ARCI leaves out a file that it cannot read, and names it. |

The last three options are refused with every other rule. The GitHub Action has no input for this rule yet.

Allowed, with their usual meaning: `--plan-only`, `--provenance`, `--max-minutes`, `--judge-check`, `--format` with `junit`, `csv` or `jsonl`, `--timeout-seconds` and `--out-dir`. The first run has all tasks and may take 24 times `--timeout-seconds`. Each launch of the set-up check may take `--timeout-seconds`, but at most 300 seconds.

Refused with this rule: `--against`, `--max-rounds`, `--max-launches`, `--max-cost-usd`, `--pause-after`, `--floor`, `--critical`, `--critical-margin`, `--cluster round`, `--block-above`, `--pass-below`, `--example`, `--same`, `--ledger`, `--campaign-id`, `--format promptfoo` and `--format claude-plugin-eval`. The message names every one that was given, and nothing is started. `--resume` refuses a campaign of this rule, and `arci plan change --pilot` does too.

These reasons end a campaign after the set-up check or the first run, before the first pair:

- a command runs tasks although ARCI asked for one that does not exist,
- more than 5,000 tasks, or a task ID that is longer than 4,096 bytes, is empty or contains a NUL character,
- more than 1 in 10 tasks without a pass or a fail in the first run, or no task with a pass,
- with ARCI's pytest plugin, a task of the first run that one of the two commands cannot run alone, or a test without a result in the first run, for example because `-x` ended it early,
- with `--format junit`, a command that writes no result file in the set-up check although the other one does,
- a plan in which PASS is not possible even if no task ever differs,
- `--old-results` in which no task of the suite has a pass or a fail.

Every refusal exits 3.

### Environment variables of the random-cases rule

| Variable | Content |
|---|---|
| `ARCI_CHANGE_CASE` | The ID of the task that must run alone. Not set in the first run, in which all tasks must run. In the set-up check it is `arci-set-up-check::no-such-task`. |
| `ARCI_CHANGE_ARM` | `baseline` or `candidate`. |
| `ARCI_CHANGE_ROUND` | The number of the pair, from 1. In the set-up check and in the first run it is `0`. An optional `round` field in a CSV or JSONL row must hold this number. |
| `ARCI_CHANGE_SLOT` | The place of the pair in its group, from 0 to `N` - 1. Set for the pairs alone. |
| `ARCI_CHANGE_LIST` | Set with `--format junit` in the set-up check alone. ARCI's plugin writes the names of all tests to this file, as a JSON list. Without the file, ARCI cannot compare the tests of the two versions before the first pair, and it says so. |
| `PYTEST_PLUGINS`, `PYTHONPATH` | With `--format junit`, ARCI adds its plugin `arci_change_case` and the folder of this plugin. The plugin picks the test. Before the tests run, it takes its own parts out of these variables again and removes `ARCI_CHANGE_CASE`. |

[How to use the first one](recipes/check-change.md#let-your-command-run-one-task) with pytest, a script, a tool, docker or tox.

### Files of a campaign with the random-cases rule

| File | Content |
|---|---|
| `check/` | Output and results of the set-up check. With pytest, `baseline.tasks.json` and `candidate.tasks.json` list the tests that each command can run. |
| `discovery/` | The first run of the old version, as with the other rules. |
| `old-results/001.xml`, ... | Copies of the files given with `--old-results`, with the ending of the format. |
| `rule.yaml`, `rule.sha256` | The [rule](#rule-file-arci-change11) and its digest. |
| `plan.json` | Both commands as `baseline` and `candidate`, `format`, `rule` (`"random-cases"`), `margin`, `max_pairs`, `pairs_at_once`, `timeout_seconds`, `tasks`, `rule_sha256` and `budget`. |
| `provenance.json` | As with the other rules. |
| `pairs/00001/`, ... | One folder for each pair, with the result file, the stdout and the stderr of both launches, such as `baseline.xml`, `baseline.stdout` and `baseline.stderr`. |
| `pairs.jsonl` | The log, with one line for each pair, in the order of the pairs. |
| `decision.json` | The [decision record](#decision-record-arci-change-decision11). There is one for the whole campaign. |
| `launch-failure.json` | Only if a command ran other tasks than ARCI asked for, or gave a copy of an earlier result file. It holds `pair`, `arm` and `reason` (`"other tasks"` or `"repeated results"`). There is no `decision.json` then. |
| `verdict.txt` | The printed output. The last line has the digest of the manifest. |
| `manifest.json` | `arci-change-manifest/1`, with the size and SHA-256 of every file. |

In the manifest, the files in `check/` and `pairs/` have the kind `launch-output`. `arci change-report` still needs the result files of all pairs, because it plays the campaign again from them. It compares every draw, every line of the log and the decision.

Each line of `pairs.jsonl` holds:

| Field | Meaning |
|---|---|
| `pair` | Number of the pair, from 1. |
| `group` | Number of the group of pairs that ran at the same time, from 1. |
| `task` | The ID of the drawn task. |
| `first` | The version that ran first: `baseline` or `candidate`. |
| `baseline`, `candidate` | One object for each launch: `exit` (exit code, or a negative number for a signal), `timed_out`, `sha256` of the result file (`null` without a usable file) and `result`. |

`result` is `pass` or `fail`, or the reason why the run is lost, such as `exit 7` or `time limit`.

### Rule file: `arci-change/11`

`rule.yaml` of a campaign with this rule. Unknown fields are refused.

| Field | Value |
|---|---|
| `schema_version` | `arci-change/11` |
| `suite_id` | Name of the suite. |
| `tasks` | The registered task IDs in sorted order, at most 5,000. |
| `alpha` | `"1/20"` |
| `margin` | The allowed mean loss as a fraction, such as `1/20`. |
| `draw_seed` | 64 random hex digits. ARCI draws them for each campaign, after the first run and before the first pair. They decide which tasks are drawn and which version runs first. There is no option to set them. If somebody edits or chooses them, the 2.5% does not hold. |
| `max_pairs` | The most pairs, from 1 to 20,000. |
| `pairs_at_once` | From 1 to 64. |
| `max_errored_pairs` | 1% of `max_pairs`, rounded up. More errored pairs than this end the campaign in ERROR. A file with another value is refused. |
| `old_passes`, `old_runs` | For each task, how many of the old results are passes, and how many old results there are: the first run plus `--old-results`. The rule uses them as hints. |
| `cluster` | `"none"` |
| `fixed_before_runs` | `true` |

`rule.sha256` holds the digest of the rule. The seed is a part of it. So a run with `--plan-only` and the real run after it have different draws. `arci verdict` refuses such a file with exit 3, because it cannot judge saved results with this rule. ARCI 3.16.0 and earlier refuse it too.

### Decision record: `arci-change-decision/11`

One sealed `decision.json` for the whole campaign:

| Field | Meaning |
|---|---|
| `record_sha256` | The seal of the record, as in the earlier formats. |
| `schema_version` | `arci-change-decision/11` |
| `rule_sha256` | The digest of the rule. |
| `pairs_sha256` | The SHA-256 of `pairs.jsonl`. |
| `pairs`, `errored_pairs` | Number of pairs, and how many of them were lost. Each side counts a lost pair as the worst one for its own verdict. |
| `pass_wealth`, `block_wealth` | The score for each verdict at the end, as text cut off to six digits, such as `"4.15403e+01"`. It starts at 1. |
| `tasks` | One entry for each drawn task: `task_id`, `pairs`, `baseline_successes`, `candidate_successes` and `counts` with `minus` (the old version alone passed), `zero`, `plus` (the new version alone passed) and `errored`. |
| `verdict`, `exit_code` | The verdict and its exit code. |
| `reasons` | The reason as text. |

### JSON report: `arci-change-report/14`

`arci change-report DIR --json FILE` writes this schema for a campaign of this rule. Its fields differ from those of version 1, because there are no rounds:

| Field | Meaning |
|---|---|
| `schema` | `"arci-change-report/14"` |
| `verdict`, `exit_code` | The verdict and its exit code. |
| `explanation` | The reason as text. |
| `stop_reason` | `"crossing"` for PASS and BLOCK, `"cap"` after the last pair, `"stopped by budget"` after `--max-minutes`, or `"error"`. |
| `rule` | `"random-cases"` |
| `rule_sha256` | The digest of the rule. |
| `margin` | The allowed mean loss, such as `"1/10"`. |
| `tasks`, `tasks_compared` | Number of registered tasks, and how many of them have at least one pair that was not lost. |
| `pairs`, `cap` | Number of pairs, and the most that were allowed. |
| `pairs_at_once` | How many pairs could run at the same time. |
| `errored_pairs` | Number of lost pairs. |
| `threshold`, `block_threshold` | `"40"`, the wealth that a verdict needs. |
| `pass_wealth`, `block_wealth` | As in the decision record. |
| `estimated_loss` | A rough estimate of the mean loss, such as `"0.22"` for 22 points. It has no error limit. |
| `results` | One entry for each drawn task: `task`, `pairs`, `errored`, `old_passed` and `new_passed`. These are no pass rates, because ARCI draws some tasks more often than others. |
| `always_failed` | Tasks that passed in at least half of the old results, but failed with both versions in every pair. A task needs at least two such pairs. |
| `lost_launches` | The lost runs, counted by version and reason: `version` (`"old"` or `"new"`), `reason` and `launches`. |
| `budget` | `launches`, `elapsed_minutes` as a fraction, `cost_usd`, `caps`, `admission_estimates_usd` and `reasons`, as in version 1. `cost_usd` is always `null`. |
| `assumptions` | The conditions of the 2.5%, as text. |
| `coverage` | What the report checked. |
| `provenance` | As in version 1. |
| `replay` | The command that checks the campaign. |

If a campaign ended in ERROR without a decision, `budget`, the wealth and the estimate are `null`, `results`, `always_failed` and `assumptions` are empty, and `coverage` names only the checks that were possible. If it ended before its plan, for example because the first run failed, `rule_sha256`, `margin`, `cap` and `pairs_at_once` are `null` too, and `tasks` is 0. With `--redact-task-ids`, tasks have names such as `task-0001`.

Exit codes are those of the other rules: 0 for PASS and for a finished `--plan-only`, 1 for BLOCK, 2 for INCONCLUSIVE, 3 for ERROR and every refusal, and 130 after Ctrl-C. `arci change-report` returns the code of the campaign, or 3 if the check fails. It does not take a folder of `--plan-only` or of a campaign that was cancelled.

## Paused and continued campaigns

In 3.14.0 and later. The
[recipe](recipes/check-change.md#pause-and-continue-a-campaign) shows how to use them.
[Record 0046](design/0046-continue-a-campaign.md) gives the reasons.

| Option of `arci check-change` | Meaning |
|---|---|
| `--pause-after N` | Stop after N rounds if there is no verdict. A new campaign needs a larger `--max-rounds`. With `--resume`, N counts only the new rounds, and `--max-rounds` is refused. It is recorded as `max_launches`: `1 + 2N` for a new campaign and `2N` for a continued one. Refused with `--max-launches` and `--ledger`. |
| `--resume DIR` | Run the next registered rounds of the campaign in `DIR` and write a new directory. Takes only `--out-dir`, `--pause-after`, `--max-launches`, `--max-minutes` and `--max-cost-usd`. |

Campaigns of the [random-cases rule](#the-check-change-random-cases-rule) cannot be paused or continued. A campaign that cannot be continued is refused with exit 3 and two lines on stderr. The first starts with `Not continued:` and gives the reason. The second says that no command was started.

The new directory holds everything a campaign holds, with the finished rounds, plus:

| File | Content |
|---|---|
| `continued.json` | `schema` (`arci-continuation/1`), `manifest_sha256` (the SHA-256 of the manifest that was continued), `rounds` (the number of rounds taken over) and `budget` (the budget of this part). |
| `earlier-001/`, `earlier-002/`, ... | `manifest.json`, `verdict.txt` and `provenance.json` of each earlier part, oldest first. From the second on also its `continued.json`. |

`plan.json` stays that of the first part, so its `budget` is the first part's.

### JSON reports: `arci-change-report/8` and `arci-change-report/9`

`arci change-report DIR --json FILE` writes `arci-change-report/8` for a continued campaign, and `arci-change-report/9` for a continued campaign of the interval rule. They have every field of version 1 or 2, plus `parts` at the end. In the same way, a continued campaign of the [case-history rule](#the-check-change-case-history-rule) has `arci-change-report/11`, and one of the [random-order rule](#the-check-change-random-order-rule) has `arci-change-report/13`. All other campaigns keep their schema.

`budget` covers the last part alone, and `cost_fields` counts the launches of all parts. Each entry of `parts` holds `rounds`, the number of evaluated rounds when that part ended, `budget`, with the same fields as the top-level one, and `manifest_sha256`, the digest of that part's manifest.

## New in 2.4: compare the setting you use now

`arci logs` compares the model and effort used most after the split, instead of the most used over the whole window.
`--keep` saves daily counts beyond vendor retention. Claude Code deletes session files after 30 days by default (`cleanupPeriodDays`; [settings reference](https://code.claude.com/docs/en/settings-reference), read 15 Nov 2026).
With a short history the usual answer is CANNOT TELL. When days are too few, the output names the earliest possible test date, conditional on daily usable counts and retained earlier days.
Packaged example data (`arci logs --example`), Claude Code:

```text
RESULT: REAL DROP
reasoning tokens per response 986 (42)      529 (14)     -46%    real drop
```

The output states the largest wrong-REAL-DROP rate of the rule as built, over all histories, in the [self-check](results/logs-selfcheck.md)'s correlation, weekly-cycle and regime cells: 18.1%, at 14/16 after/before days in regimes (362/2000 = 0.181000 [0.164743, 0.198480], Wilson 95% interval, seed 18112185).
For AR(1) correlation 0.5 and log SD 0.45, the rule as built measured wrong REAL DROP at 0.092500, 0.036000 and 0.005000 for 5/10, 7/21 and 14/42 days (2000 histories each).
Work in phases can break the bound; other patterns can give more. These logs cannot establish cause, answer quality or a model change.
Claude Code: `/plugin marketplace add ajaysurya1221/agent-reliability-ci`, `/plugin install realornoise@agent-reliability-ci`, then `/realornoise:realornoise`.
Codex: copy [`integrations/codex/skills/realornoise`](../integrations/codex/skills/realornoise/SKILL.md) into `~/.agents/skills/`. Both skills put the printed numbers into the conversation.
[Recipe](recipes/logs.md) · [Statistics and limits](STATISTICS_LOGS.md) · [Design record](design/0017-logs-2.md).

## New in 2.2: a verdict from results another tool produced

**Imported outcomes.** `arci verdict` decides a baseline against a candidate from pass/fail
results another tool already produced (Inspect AI, pytest, or CSV/JSONL), using ARCI's existing
decision rule; `arci verdict-rule` writes a rule file from those results' task ids. ARCI runs
nothing on this path: no fault injection, no fault accounting, no replay.

```bash
uvx --from agent-reliability-ci arci verdict --example
```

```text
Descriptive verdict: the rule file declares it was written after outcomes existed. The error bound is not claimed.
VERDICT: BLOCK (exit 1)

BLOCK threshold crossed
```

Once installed: `arci verdict --example` (drop the `uvx --from agent-reliability-ci` prefix).

A rule written from files that already exist is always labelled a **descriptive verdict** and
never claims the error bound; claiming the bound needs a rule written and declared
`fixed_before_runs: true` before either arm ran. See the
[verdict recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/verdict.md).

For attack cases that another tool ran and graded (for example prompt-injection cases from a
benchmark), given as CSV or JSONL with an explicit label per run, `arci check-attacks` judges the mean attack success rate against a limit you set and
lists every case that succeeded. It adds no statistics: it calls the same rule with a constant
reference in which every case is resisted. A PASS never means the agent is safe. See the
[check-attacks recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-attacks.md).

Before you gate on labels from a model judge, `arci check-judge RUN1 RUN2 RUN3 ...` checks that
the judge agrees with itself. Grade the same frozen outputs at least three times and give one
label file per run. It answers PASS, BLOCK or INCONCLUSIVE on the share of tasks whose labels
disagree, against `--max-unstable` (default 1/20), with exact binomial tests, and lists the
tasks that flipped. `arci check-change --judge-check RUN1 RUN2 RUN3` runs the same check, with its default
settings, on those labels before any run and starts none unless it answers PASS; it cannot verify that the labels came
from the judge the commands use. See the
[check-judge recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-judge.md).

## Controlled trials: arci run

**PASS means only this:** for this predeclared experiment, the evidence supports that any reliability
drop from baseline to candidate is smaller than the allowed drop. It is **not** a claim of absolute
reliability.

A small first run will often be **INCONCLUSIVE**. That is a valid result; use `arci plan` before
choosing a larger confirmatory run.

ARCI observes calls that cross its tool boundary. It is not a sandbox, it does not replay model
inference, and trace divergence shows where runs differ, not why.

A LangChain `create_agent` example, offline, no API key:

```bash
pip install 'agent-reliability-ci[langchain]'
mkdir try-arci && cd try-arci && arci init --langchain && arci run arci.yaml
```

```text
VERDICT: BLOCK (exit 1)
pairs: 96 (192 trials)
baseline 96/96 passed, candidate 48/96 passed
```

The candidate is the baseline with one retry removed. Next:
[swap the model](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/model-swap.md) ·
[your own agent](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/langchain.md) ·
[plain Python functions](#gate-your-own-agent) ·
no install: `uvx --from agent-reliability-ci arci demo`

`baseline + candidate → same predeclared tasks/faults → repeated trials → verdict`

For single-task experiments a failing trial can then be minimised and replayed; for suites those commands are not built yet.

## New in 2.0: many tasks, and LangChain agents

**Suites.** v1 gates one task under a few fault conditions. A suite registers many tasks by
fault conditions and gates the suite average, in rounds, stopping as soon as the evidence
decides. A PASS covers the average and can hide a regression in one task, so the per-task
table sits beside every verdict. Verdicts are given only at the end of complete rounds; when every
pair is a tie, a PASS needs 79 pairs at the default margin. The statistics and their assumptions are in
[docs/STATISTICS_SUITE.md](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STATISTICS_SUITE.md).

**LangChain.** If your agent is built with `create_agent`, ARCI can run it behind its tool
boundary: you supply your tools, two settings functions and a check.

```bash
pip install 'agent-reliability-ci[langchain]>=2.0.0'
mkdir try-arci && cd try-arci && arci init --langchain && arci run arci.yaml
```

That runs a 24-task example offline with a scripted model and ends in `BLOCK`, by
construction. To compare real models, see
[examples/langchain_quickstart](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/examples/langchain_quickstart/README.md) and the
[recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/langchain.md).

**Two recorded comparisons.** Both pre-registered, with the prediction written first, on two
local models (12B baseline, 4B candidate, temperature 0.7) and the 24-task example.

| | Run 1: a wrong tool call ends the trial | Run 2: the tool's error is returned to the model |
|---|---|---|
| Prediction | `PASS` (wrong) | `INCONCLUSIVE` (right) |
| Verdict | `BLOCK` after 1 round | `INCONCLUSIVE` after 5 rounds |
| Baseline passed | 96 of 96 | 480 of 480 |
| Candidate passed | 70 of 96 | 428 of 480 |

Run 1's write-up first called the gap a capability gap. A reader pointed out that the tool
raised an exception the model never saw, so one wrong call was fatal. The correction and
run 2 came from that comment. In run 2 the small model made the same wrong first call as
often and went on to pass in most of those trials; 77 of its passes came after a tool error
that would have ended the trial under run 1's set-up. Most of its remaining failures (41 of
52) had both an injected fault and a tool error of this kind in one trial. These are two runs on one suite and say nothing about the models elsewhere.
A third pre-registered run is a different comparison: the 4B model in both arms, with and without a message at the injected empty lookup, on 8 cells chosen after run 2. It is in the write-up and is not in this table.
Write-up: [docs/results/order-desk-study.md](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/results/order-desk-study.md). Reports:
[run 1](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/results/order-desk-study.html), [run 2](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/results/order-desk-study-run-2.html).

**Since 2.1.** Suite reports show, per arm, which tools were never called and how many trials
had a recorded tool failure without an injection marker, and how many of those passed. The
record does not show why a call failed. The quickstart
compares two different models with everything else equal
([model swap](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/model-swap.md)).

## Related tools

For harness changes, Anthropic’s skill-creator compares versions with a model judge, eval-bench compares revisions against a fixed score-change threshold, and MLflow offers a paired comparison of evaluation runs. [Neighbouring tools and dated sources](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/NEIGHBOURS.md)

As each project describes itself; read in November 2026, not tested here. Corrections are
welcome as issues.

- Tools about "did the model get worse", as they describe themselves, read 16 Nov 2026,
  not tested here: [is-it-nerfed](https://github.com/resitaydin/is-it-nerfed),
  "A Claude Code plugin that checks your own logs for proof". It asks Sonnet subagents
  whether you had to correct the model, for a sample of your prompts, and compares the
  last two weeks with an earlier window. [livenerf](https://github.com/ninjahawk/livenerf),
  "A long-running, deterministic-as-possible benchmark for detecting whether a frontier
  model gets quietly worse after launch".
- Fault injection for agent tool calls:
  [agentchaos-sdk](https://pypi.org/project/agentchaos-sdk/),
  [probe-ai](https://pypi.org/project/probe-ai/),
  [flakestorm](https://pypi.org/project/flakestorm/),
  [chaos-agents](https://pypi.org/project/chaos-agents/),
  [agentfuzz](https://pypi.org/project/agentfuzz/),
  [agentic-chaos](https://github.com/DeepAgentLabs/agentic-chaos), and the chaos testing in
  [Strands Evals](https://github.com/strands-agents/evals).
- Sequential tests with a bounded false-alarm rate for agent verifiers:
  [E-valuator](https://arxiv.org/abs/2512.03109).
- Three possible outcomes in a paper on agent regression testing:
  [AgentAssay](https://arxiv.org/abs/2603.02601).
- Paired comparisons on two Inspect AI logs, including McNemar’s test on binary scores:
  [inspect-mlflow](https://inspect-mlflow.readthedocs.io/en/latest/comparison.html).
- Repeated trials with confidence intervals:
  [agentrial](https://github.com/alepot55/agentrial). Repeated runs against a pass-rate
  threshold in pytest: [pytest-agent-eval](https://github.com/datarootsio/pytest-agent-eval).
- A reliability platform for tool-using agents with fault injection and statistical scoring:
  [agent-reliability](https://github.com/karthikrshet/agent-reliability).
- Evaluation platforms and frameworks (LangSmith, promptfoo, DeepEval, Inspect AI, Braintrust,
  Phoenix) score and compare runs; use them for that.

Tools that read the same local logs include [ccusage](https://github.com/ccusage/ccusage)
(`npx ccusage`, usage and cost from local logs). The following descriptions are quoted from
those projects: [kiyoakii/is-gpt-nerfed](https://github.com/kiyoakii/is-gpt-nerfed),
"Shrinkflation detector for Codex"; [NerfTrack/NerfTrack](https://github.com/NerfTrack/NerfTrack),
"Think Codex limits got nerfed by can't prove it? Prove it with NerfTrack!";
[One-Lyf/claude-nerf-watcher](https://github.com/One-Lyf/claude-nerf-watcher),
"Claude Code skill: is your plan quietly giving you less? Tracks work per 1% of the 5-hour limit vs your own baseline.";
[lucemia/claude-session-analyzer](https://github.com/lucemia/claude-session-analyzer),
"Quantitative analysis tool for Claude Code session logs — thinking depth, Read:Edit ratio, behavioral signals, sentiment, cost. Replicates methodology from anthropics/claude-code#42796";
[tendaigomo/NerfWatch](https://github.com/tendaigomo/NerfWatch),
"The Taravangian Test for AI: catch silent model degradation before your users do. SPC-based reasoning-quality monitoring for Claude, GPT, Gemini, and Grok."
[haowang02/codex-candy-eval](https://github.com/haowang02/codex-candy-eval) is a script that
re-runs one question against Codex; its own description is in Chinese.

ARCI joins injected tool faults, a baseline-against-candidate verdict from a rule fixed
before the run, a stated bound on each kind of wrong statistical verdict, and a count of
whether each fault fired. The local-log comparison is a separate observational method.

## Try the offline demo

Python 3.11+, POSIX and [uv](https://docs.astral.sh/uv/). Installation needs network; the fixture makes
no model calls.

```bash
uvx --from agent-reliability-ci arci demo
```

`arci demo` runs a packaged copy of the seeded inventory fixture (`arci.demo`): the same world, agents,
seeds and sample size as the recorded run below, so it computes **192/200** baseline successes and
**132/200** retry-removed successes fresh on your machine and says whether they matched the recorded
run. It is a reproduction, not the recorded evidence. The six steps go through the real CLI and the
Python API, each trial in a fresh process with a separate grader process. Runtime depends on the
machine and current load (measured: 38 s on a 15-core Apple Silicon Mac with 8 workers; 72 s through
`uvx` from a local wheel including environment creation; CI runners are slower). `just demo` runs the checkout script
`examples/retry_agent/hero_demo.py`, the same six steps. Lines from the recorded run:

```text
=== 2. The frozen experiment, N=200 per arm, fault: tool_timeout on reserve
  VERDICT: BLOCK (exit 1)   [A vs agent_b]
  VERDICT: PASS (exit 0)   [A vs agent_a]

=== 3. Where do a passing and a failing run part ways?
  left: tool_start tool="reserve" arguments={"order_id":"order-7","quantity":2,"sku":"widget"}
  right: tool_start tool="confirm" arguments={"order_id":"order-7","sku":"widget"}
  after_injection: tool_timeout

=== 4. Shrink the failing condition (3 injected faults)
  kept: tool_timeout
  removed: empty_result, tool_error_once
  minimality: 1-minimal

=== 5. Replay the reduced bundle offline
  REPRODUCED: failure reproduced
```

Copied from the unedited, committed log
[hero-demo-2026-10-05.txt](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/reports/ci-gate-2026-10-06/logs/hero-demo-2026-10-05.txt), without
the `ok` lines. Step 1 passes both agents on one clean run; step 6 passes the repaired agent C on
the exact reproducer and on its own frozen experiment; the run ends `All six steps held`, exit 0.
The experiment is also a frozen acceptance test ([test_hero.py](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/tests/acceptance/test_hero.py)).

Agent B is not rigged with dice. It is agent A with the retry around `reserve` removed, a plausible
refactoring slip: when `reserve` times out it carries on to `confirm` and still reports success. Its
failure rate comes from the environment. Reservations already exist with configured probability
65% (135 of the default 200 seeds, plus 8 scenarios with a naturally flaky `confirm`; shares set in
[world.py](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/src/arci/demo/world.py), counts asserted in
[test_retry_example.py](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/tests/unit/examples/test_retry_example.py)), and in those the missing retry
never matters. That is exactly why one run hides it.

### Recorded result and evidence

**Recorded fixture: 200 trials per arm; timeout on `reserve`.**
Baseline: **192/200**. Retry removed: **132/200**. Verdict: **BLOCK (exit 1)**.
[Recorded results](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/results/retry-demo-n200.md) · [Trace, reduction and replay](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/reports/ci-gate-2026-10-06/logs/hero-demo-2026-10-05.txt)

**Evidence:** [18 archived decisions re-derived](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/reports/ci-gate-2026-10-06/REPORT.md) · [Frozen contracts](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/FROZEN.sha256) · [Design records](https://github.com/ajaysurya1221/agent-reliability-ci/tree/main/docs/design) · [CI and macOS statistics checks](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/.github/workflows/ci.yml)

[Study results and registrations](STUDIES.md) · [Research on testing harness changes, 29 Nov 2026](research/2026-11-29-harness-change-needs.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/hero-dark.svg">
  <img src="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/hero-light.svg" alt="arci, agent-reliability-ci: Did this change make the agent less reliable, and what broke? A frozen experiment, an exact verdict with its uncertainty, and a failure case you can replay offline. Seeded retry demo, 200 trials per arm, timeout on the first reserve call: A 192/200, B 132/200; bounds on the difference minus 0.405 to minus 0.183 against a margin of minus 0.10; VERDICT BLOCK, exit 1; 3 injected faults reduced to 1, 1-minimal; offline replay REPRODUCED. B is A with one retry removed. Source: docs/results/retry-demo-n200.md.">
</picture>

Re-derived means each archived `decision.json` regenerates byte for byte from its committed
inputs, whatever its verdict: reproducing a BLOCK, INCONCLUSIVE or ERROR counts, and no archived
run is turned green ([reproduction recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/reports/ci-gate-2026-10-06/reproduction/README.md),
[CITATION.cff](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/CITATION.cff)).

> **Review a retry-policy change before merging**
>
> In the recorded inventory-reservation fixture, the candidate loses its retry after a timeout. ARCI reports BLOCK, locates the trace divergence, reduces three injected faults to one, and reproduces the failure offline. The repaired candidate passes the reproducer and its own separately frozen experiment.
>
> Scaffold your own experiment with `arci init` (below), or start from the example’s manifest builder. Define the oracle, fault conditions, margin and sample size before running. A small experiment may remain INCONCLUSIVE.

Manifest builder of the recorded run: [examples/retry_agent/experiment.py](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/examples/retry_agent/experiment.py).

## Verdicts and exit codes

Every gating command ends in a verdict and an exit code. Nothing else decides.

| Verdict | Exit | Meaning |
|---|---:|---|
| `PASS` | 0 | The candidate is non-inferior to the baseline within `delta`. Nothing about absolute reliability. |
| `BLOCK` | 1 | The candidate is worse by more than `delta`, or it broke a hard invariant. |
| `INCONCLUSIVE` | 2 | Not enough evidence either way. CI stays non-green. No regression is claimed. |
| `ERROR` | 3 | The experiment is invalid: a harness or grader fault, a missing, duplicated or foreign trial, a broken seal. It can never pass. |

An agent crash, timeout, blown budget or uncaught tool fault is a `FAIL`. A broken environment,
injector, grader or event sink is an `ERROR`, and it invalidates the experiment instead of quietly
leaving the denominator. `arci replay` uses its own codes: 0 reproduced, 1 not reproduced, 3 invalid.

## Diagnose failures and compare recorded runs

`arci triage RUN_DIR` finds up to three representative candidate failure groups,
selects their scheduled baseline partners and names the containing tool events at
the first recorded difference. It reads existing stores without executing agents
or writing evidence. Start with the packaged offline fixture:

```bash
arci demo --workers 4 --keep arci-triage-demo
arci triage arci-triage-demo/runs/arci-demo-agent_b-reserve-timeout-200
```

The second command returns the whole-run **BLOCK (exit 1)**. Use `--format json`
for coding agents or CI, or `--trial ID` to inspect a particular candidate trial.
Triage preserves the statistical exit; a diagnostic validation failure exits 3.
A selected trace can MATCH while its whole run is BLOCK or INCONCLUSIVE. The
[triage recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/triage.md)
explains selection, context and how to save a report without masking that exit.

`arci trace-check BASE_RUN BASE_TRIAL CAND_RUN CAND_TRIAL` compares selected recorded
tool behavior across compatible native stores and reports `MATCH` (0), `DRIFT` (1),
or `INVALID` (3). It reads sealed records without executing agents; `--format json`
includes source hashes, the re-derived statistical verdicts, and the first difference.

This is a diagnostic result: a match does not establish reliability or successful replay,
and drift does not prove a regression. The [offline recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/trace-check.md)
shows the missing-retry example and preserves both statistical and comparison exits in CI.
**New in v1.0.0:** `triage` and `trace-check` are absent from v0.8.0.
Independent agent QA is not human adoption or retention; both remain unmeasured.

Use this workflow to explain an ARCI experiment's decision from its recorded
evidence. Snapshot testing and general trace viewers already exist; ARCI keeps
diagnosis attached to its declared statistical design and scheduled trial pairs.
The [v1 compatibility contract](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/COMPATIBILITY.md)
covers documented commands, exit meanings and versioned evidence formats.

## How it works

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/where-dark.svg">
  <img src="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/where-light.svg" alt="Where arci sits. Before the run, a frozen manifest declares the baseline and candidate, oracle, faults, seeds, N and the decision rule. In CI, the recorded trials (seeded trials per arm, injected tool faults, sealed boundary records) feed the arci gate, which computes exact Clopper-Pearson bounds on the difference against a frozen margin and returns PASS, BLOCK, INCONCLUSIVE or ERROR with exit 0, 1, 2 or 3; merge on PASS, while BLOCK and ERROR fail the job and INCONCLUSIVE fails by default. A separate branch reads the same records for any verdict: trace comparison (the first divergent step between a passing and a failing trial), fault reduction (ddmin over injected faults, same failure fingerprint) and offline replay of the recorded boundary calls, not fresh model inference.">
</picture>

In words: the manifest (task, toolset, oracle, contract, both arms, fault conditions, `alpha`,
`delta`, `n_per_arm`, seeds) is sealed before the run. Each trial runs as a Python worker or a
command agent behind an MCP boundary, with a separate grader process; the tool boundary applies
budgets and seeded faults and records every call into sealed `trials.jsonl`. The gate is a pure
function of manifest and trials. Diagnosis reads the same records, whatever the verdict: `diff`
(first divergence), `minimize` (ddmin over injected faults, same failure fingerprint), `bundle`
and `replay` (re-serves recorded boundary calls: REPRODUCED, NOT_REPRODUCED or INVALID).

A Python agent is a plain function, `agent(task, tools, rng) -> dict`. It calls `tools.call("name", ...)`
and may annotate its reasoning with `tools.note_model_step(...)`. Success is decided by an oracle
over the environment's final state, never by what the agent says about itself.

**A gate that can say "I do not know".** The rule is fixed-sample and deliberately boring
([docs/STATISTICS.md](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STATISTICS.md)): per arm, an exact Clopper-Pearson interval at tail
`alpha / (4K)`; bounds on the difference by Bonferroni; `PASS` iff the lower bound is above
`-delta`, `BLOCK` iff the upper bound is below it. No peeking, no extending a run, no rerunning
until green. The decision rule is bound into every trial's identity, so a manifest resealed after
the run with a different rule no longer matches its trials and the gate returns `ERROR`: choosing
the rule after the data is detected, not merely forbidden. Earlier runs on the same candidate are
listed in `prior_runs` and printed in the decision and the Markdown report; `arci` does not
discover them or enforce a cross-run error budget for you. Wilson intervals are shown for
readability and never decide.

**Command agents.** An agent does not have to be a Python function: it can be any program
that speaks MCP over stdio. `arci` owns the one MCP server behind it, so every tool call is
recorded, budgeted, fault-injected and replayable from outside the agent's process.

```text
your agent (any argv) --> arci.mcp_shim --> arci.mcp_boundary --> MCP server (the environment)
                          byte relay        recorder, faults,     yours, or any python toolset via
                                            budgets, latches      python -m arci.mcp_toolset_server
```

[docs/REAL_AGENTS.md](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/REAL_AGENTS.md) has the recipe and the local-model worked example.

**Decision calls.** A command agent may call a System One decision endpoint (TypeSafe's Jev
API). The same boundary serves `POST /v1/systemone` on loopback, records each admitted request as
a tool call named `decision:systemone`, and applies budgets, perturbations, diff, minimisation,
bundles and exact replay to it. The agent is redirected with `TYPESAFE_BASE_URL` and a per-trial token
while any real key stays in the harness; the official Python and JavaScript SDKs are exercised
unchanged by the acceptance tests. `arci preflight` checks key, endpoint, pinned model and one
smoke decision before a live run.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/decision-dark.svg">
  <img src="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/decision-light.svg" alt="The agent process, any SDK unchanged, reads two environment variables that point at a loopback port and a per-trial token. The harness-owned boundary serves the MCP tools and the decision endpoint, records every request and answer, budgets them and injects decision_low_confidence or decision_unavailable on schedule. The upstream is a seeded fixture in CI or the real API with the key held by the harness. Sealed records keep the served answer and the raw upstream answer, never the key, and feed the same gate, replay, preflight and report.">
</picture>

**Run against Jev on 2026-10-03.** Built from documentation dated 2026-09-22, the boundary ran the
pre-registered [day one](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/design/0004-day-one.md) live. Four things did not survive contact
and are fixed: alias-only model lists (`arci preflight --allow-unlisted-model`), smoke questions
needing `instructions`, CONNECT-only egress (`ARCI_HTTPS_PROXY`), and the console script needing
the repository root on `PYTHONPATH`. Prices and provider limits are still as documented, not
measured, and the gateway route is still untested. See [docs/DECISIONS.md](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/DECISIONS.md).

## Where it has been run

All runs are the maintainer's own; no external users yet. Failed and invalid attempts stay in
the linked records.

- **Seeded retry demo** (2026-09-23): the result above; A against itself and the repaired C both
  PASS ([retry-demo-n200.md](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/results/retry-demo-n200.md)).
- **Support-triage agent, live Jev endpoint** (2026-10-03, `jev-1.13.0` pinned, Python and Node
  SDKs unchanged; planted regression, the harness caps confidence and B stops escalating): A vs B
  at N=200, 200/200 vs 0/200, bounds [-1.000, -0.957], BLOCK; one minimised failure replays
  REPRODUCED; 902 recorded decisions ([docs/results/jev](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/results/jev/README.md)). Offline
  against a seeded fixture: `.venv/bin/python examples/jev_triage_agent/hero_demo.py --n 50`.
- **The tool-call guard of the maintainer's other project, frontier-scout** (2026-10-05,
  `hook_runtime.py` verbatim at `58b0b17`, run through the harness boundary, not inside a
  coding-agent session; outages injected): fail-closed against fail-open under
  `decision_unavailable` at N=200, 200/200 vs 130/200, bounds [-0.4304, -0.2537], BLOCK; diffed,
  minimised (`reduced`) and replayed REPRODUCED ([docs/results/guardrail](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/results/guardrail/README.md)).
- **A local model, one sentence of prompt** (`qwen3.5:4b-mlx` through Ollama, one machine,
  exploratory): N=400, 376/400 vs 308/400, bounds [-0.2445, -0.0921], INCONCLUSIVE; BLOCK needed
  the upper bound below -0.10 and missed by 0.008. Not re-run until it blocks
  ([docs/results](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/results/README.md)).

**What went wrong and was kept.**

- Ollama run 1: a harness bug (tools advertised with no parameters), found from the failure
  clusters ([ollama-run1-n30-bridge-bug.md](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/results/ollama-run1-n30-bridge-bug.md)). Run 3:
  the model server died and one ERROR trial invalidated the run
  ([ollama-run3-n400-invalid.md](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/results/ollama-run3-n400-invalid.md)); hence
  `infra_exit_codes` (75 by default), which turns an agent's own infrastructure failure into ERROR.
- Jev attempt 1: every trial crashed on an import error, so equally broken arms "passed"; the
  invalid stores are kept in [attempt-1-invalid](https://github.com/ajaysurya1221/agent-reliability-ci/tree/main/docs/results/jev/2026-10-03/attempt-1-invalid/).
- Guardrail at N=50: 50/50 vs 38/50, bounds [-0.4016, -0.0348], INCONCLUSIVE against the
  pre-registered BLOCK, reported as is ([docs/results/guardrail](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/results/guardrail/README.md)).

**Is the model's confidence something you can gate on?** A separate, pre-registered audit of
`jev-1.13.0` on CLINC150 and Banking77 answers that for intent routing, not permission
calibration: zero-shot accuracy 0.921 with ECE 0.024 on CLINC150, and 0.801 with ECE 0.084 on
Banking77, where confidence is over-stated in the middle of the range. Write-up, full table and
limits: [docs/results/jev-calibration](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/results/jev-calibration/README.md); protocol and code:
[bench/jev_calibration](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/bench/jev_calibration/PROTOCOL.md).

## The gate, measured against itself

`just selfcheck` (or `.venv/bin/python bench/selfcheck.py`) computes the gate's own operating
characteristics by exact enumeration (`alpha` 0.05, `delta` 0.10, one condition). Probabilities of
PASS / BLOCK / INCONCLUSIVE:

| baseline -> candidate | N=20 | N=100 | N=200 | N=400 |
|---|---|---|---|---|
| 0.95 -> 0.95 | .000 / .000 / 1.000 | .443 / .000 / .557 | .889 / .000 / .111 | .999 / .000 / .001 |
| 0.95 -> 0.85 (the margin) | .000 / .000 / 1.000 | .001 / .000 / .999 | .001 / .000 / .999 | .001 / .001 / .999 |
| 0.95 -> 0.75 | .000 / .000 / 1.000 | .000 / .093 / .907 | .000 / .365 / .635 | .000 / .828 / .172 |
| 0.95 -> 0.65 | .000 / .008 / .992 | .000 / .685 / .315 | .000 / .985 / .015 | .000 / 1.000 / .000 |
| 0.80 -> 0.80 | .003 / .000 / .997 | .059 / .000 / .941 | .218 / .000 / .782 | .615 / .000 / .385 |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/gate-dark.svg">
  <img src="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/gate-light.svg" alt="Verdict probabilities by exact enumeration for the default gate: a 95 to 65 percent drop is INCONCLUSIVE 99.2 percent of the time at N=20 and BLOCK 98.5 percent at N=200; a 95 to 75 percent drop is BLOCK 36.5 percent at N=200; two equal 80 percent agents PASS 21.8 percent at N=200.">
</picture>

- False PASS at the margin and false BLOCK under no change are both far below `alpha` (worst
  0.004 and 0.001 over the boundary sweep). The price is conservatism: two equal agents at 80%
  reach PASS only 21.8% of the time at N=200.
- **Twenty runs decide almost nothing.** At N=20 a 95% -> 65% collapse is still INCONCLUSIVE 99.2%
  of the time, and showing a failure rate below 0.5% needs at least 598 clean trials. A
  twenty-point drop from 0.95 to 0.75 BLOCKs only 36.5% of the time at N=200.
- `interval_method: newcombe` (about twice the power, calibrated by exact enumeration rather than
  proved) and pre-registered `looks` must be frozen before the run; `arci plan` shows a design's
  verdict probabilities before you spend trials. Details: [docs/STATISTICS.md](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STATISTICS.md),
  [report section 3](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/reports/ci-gate-2026-10-06/REPORT.md#3-operating-characteristics).

## Gate your own agent

Scaffold one experiment from four references, then run it:

```bash
uv tool install agent-reliability-ci
arci init checkout-retry --baseline app.v1:run --candidate app.v2:run --toolset tests.world:make_world --oracle tests.world:passed --task '{"order_id": "order-7"}'
arci run arci.yaml
```

`arci init` imports the four references once (in a child process, as a trial would), checks that every
fault names a tool the toolset provides, and writes `arci.yaml`: a thin, schema-checked descriptor that
`arci run` seals into the same JSON manifest the Python builder produces. The scaffold is a **smoke
design** (8 trials per arm): under the default rule two perfect arms cannot PASS below N=42 and a
total collapse cannot BLOCK below N=8, so expect INCONCLUSIVE, then plan a confirmatory N with
`arci plan` before spending trials. Without `--fault` the scaffold writes one clean condition (no
injected fault); `--fault tool_timeout:reserve` adds a timeout on the first `reserve` call, and `--task '{...}'`
sets the task. `arci init` calls your toolset factory once with that task, so a factory that reads
task data needs `--task`: the sample project's `make_world`
([examples/recipes/python_agent](https://github.com/ajaysurya1221/agent-reliability-ci/tree/main/examples/recipes/python_agent))
reads `order_id`, which is why the command above passes `--task '{"order_id": "order-7"}'`; without
it `arci init` fails and the error message names the flag. A hand-written descriptor with one fault
looks like this:

```yaml
experiment_id: checkout-retry
task: {order_id: "order-7"}
toolset: tests.world:make_world
oracle: tests.world:passed
baseline: app.v1:run
candidate: app.v2:run
conditions:
  - id: reserve-timeout
    fault: {name: tool_timeout, tool: reserve, occurrence: 0}
alpha: 0.05
delta: 0.10
n_per_arm: 8
```

The descriptor expands documented shorthands (`id`, `fault`, `occurrence`, `oracle`) into a sealed
manifest; the key reference lists its defaults. `arci schema` prints the JSON Schema, and [docs/DESCRIPTOR.md](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/DESCRIPTOR.md)
has the key reference, command-agent experiments and the YAML quoting rule. The toolset is `(task, seed) -> object with .tools and .snapshot()`, the
oracle `(task, final_state) -> bool`, and each agent a plain function `agent(task, tools, rng) -> dict`.

### Advanced: the Python manifest builder

A manifest is a sealed JSON document built in Python. The retry example's builder,
[examples/retry_agent/experiment.py](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/examples/retry_agent/experiment.py), is the template; its shape:

```python
Manifest.create(
    experiment_id="retry-agent-agent_b-reserve-timeout-200",
    task_id="confirm-inventory-order",
    task={"order_id": "order-7", "sku": "widget", "quantity": 2, "stock": 10},
    toolset="examples.retry_agent.world:make_world",  # (task, seed) -> tools + snapshot
    contract=ContractSpec(
        oracle="examples.retry_agent.world:oracle"
    ),  # (task, final_state) -> bool
    baseline=ArmSpec(label="agent_a", agent="examples.retry_agent.agents:agent_a"),
    candidate=ArmSpec(label="agent_b", agent="examples.retry_agent.agents:agent_b"),
    conditions=(
        Condition(
            condition_id="reserve-timeout",
            faults=(
                FaultSpec(
                    name="tool_timeout", bucket=Bucket.FALSIFY, tool="reserve", at_occurrence=0
                ),
            ),
        ),
    ),
    n_per_arm=200,
    base_seed=12_000,
    budgets=Budgets(max_tool_calls=10, max_model_steps=10, max_seconds=15.0),
)
```

A behaviour contract names the oracle plus the invariants the tool boundary can observe
(`max_tool_calls`, `forbidden_tools`, `required_tools`, `max_calls_per_tool`). A contract that asks
for something the boundary cannot see is rejected, not silently skipped. Fault conditions are tagged
`falsify` (a robust agent should survive), `benign` (must not change the outcome) or `ceiling`
(known-unrecoverable: reported, never gated on rates). Built in: `tool_timeout`, `tool_error_once`
and `empty_result` at the tool boundary, plus `decision_low_confidence` and `decision_unavailable`
at the decision boundary; a `"module:function"` reference plugs in your own. For a command agent,
replace `toolset` with `mcp_server` and the arms' `agent` with `command`, as
[docs/REAL_AGENTS.md](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/REAL_AGENTS.md) shows.

```bash
arci init NAME --baseline M:F --candidate M:F --toolset M:F --oracle M:F   # write arci.yaml (smoke N=8)
arci schema                                        # the descriptor's JSON Schema, generated from code
arci demo                                          # the packaged six-step retry story, no clone
arci plan --help                                   # verdict probabilities of a design, before any trial
arci preflight manifest.json                       # live decision upstreams: key, model, smoke call
arci run arci.yaml --workers 8                     # run + gate; exit code is the verdict (--out defaults to runs)
arci gate runs/<experiment> --junit junit.xml --markdown report.md
arci report runs/<experiment>                      # gate, failure clusters, tokens, estimated cost
arci triage runs/<experiment>                      # representative failures + paired tool context; gate exit
arci diff runs/<experiment> <passing_trial> <failing_trial>    # --all-steps to include annotations
arci minimize runs/<experiment> <failing_trial> --out min.json
arci bundle runs/<experiment> <failing_trial> --out bundle.json --root . --include my_agent.py
arci replay bundle.json                            # 0 reproduced, 1 not reproduced, 3 invalid
```

A run store is one directory per experiment with the sealed manifest, `events.jsonl` and
`trials.jsonl`. Keep it with the evidence it supports; it can hold the agent's full task state and,
for decision calls, the full request state, so treat stores and bundles as sensitive data. Records
sealed by an earlier schema version are not readable after an upgrade (v0.2 and v0.5 changed the
schema); re-run the experiment rather than trust an unreadable store.

### GitHub Actions

This example pins `v3.17.0`, the current release (the Action installs that tag's source; the
same code is on PyPI as `agent-reliability-ci==3.17.0`). See
[CHANGELOG.md](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/CHANGELOG.md).

```yaml
- uses: actions/setup-python@v7
  with: { python-version: "3.12" }
- run: pip install -e .            # your agent, importable
- uses: ajaysurya1221/agent-reliability-ci@v3.17.0
  id: gate
  with:
    manifest: reliability/manifest.json
    workers: "4"                   # out: arci-runs by default
- run: echo "verdict=${{ steps.gate.outputs.verdict }}"
```

This assumes your agent's repository is checked out and installed, and that you pin action versions
you have verified. The report lands in the job summary (a start-up failure shows only in the step's
stderr). `BLOCK` and `ERROR` always fail the job; `INCONCLUSIVE` fails it unless you set
`allow-inconclusive: "true"`. The `verdict` output (`PASS`, `BLOCK`, `INCONCLUSIVE` or `ERROR`) is
there for steps that run after the gate. This repository's own CI runs the test suite,
re-derives the archived decisions, builds both distributions, smoke-tests their wheels on
Linux and macOS, and runs the Action on a committed fixture that must BLOCK.

Since v2.0.0 the Action has an opt-in `pr-comment: "true"`: it uploads the offline HTML
report and creates or updates a PR summary. Grant `pull-requests: write` and serialize runs for
each PR:

```yaml
permissions:
  contents: read
  pull-requests: write
concurrency:
  group: ${{ github.workflow }}-${{ github.event.pull_request.number || github.ref }}
  cancel-in-progress: false
```

Add `pr-comment: "true"` under the Action's `with`. The default comment identity includes the
workflow, job id and manifest path (in check-change mode, the output folder). Set `comment-id` to a stable experiment name to survive
workflow or manifest renames; it remains scoped to the job id. For matrix jobs, set `comment-id`
to include the matrix values (for example, `comment-id: reliability-${{ matrix.python }}`).
Renaming a job or changing an identity creates a new comment; old comments retain their recorded
head SHA and run id. Forks without write access skip comments softly. Upload or comment failures
never change the gate result. Racing duplicate comments are refreshed on the next run, not deleted.

## What it does not do

- **Logs cannot establish cause or answer quality.** `arci logs` reads recorded measures,
  not a controlled model comparison. Short histories and streaks often give CANNOT TELL;
  passing the streak check does not establish interchangeable days. The measured error
  rates under correlation can exceed the claimed bound's nominal level, as
  [the statistics](STATISTICS_LOGS.md) show. There is no scan over dates, comparison
  of two models, range for the change, cost or usage-limit measure, or reader for other
  agents. Days are kept only with `--keep`, and only when captured while their files
  still existed. Windows is untested for this command.
- One study describes how a reasoning measure and an attribution share line up in public Codex
  sessions (`docs/results/log-signals-study/`). It is a description. It does not validate these
  measures against any outcome.
- 2,799 of the 3,150 Claude Code pool sessions yield no countable response. That fits transcripts
  that record no `effort` setting, but it is not a count of them.
- **It is not a sandbox and not a security boundary.** Python agents share a process with their tool
  boundary. Command agents use a separate harness-owned MCP boundary, which is isolation from
  accident, not containment. Both assume buggy, non-hostile agent code; a hostile agent could still
  forge or bypass its record. See [docs/TRUST_MODEL.md](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/TRUST_MODEL.md).
- **Controlled trials only see the tool boundary.** Files, network and subprocesses the agent
  touches directly are invisible, as is any decision call that does not go through the injected base URL.
- **It replays the boundary, not the model.** Deterministic replay is guaranteed for seeded,
  fixture-backed agents. A live model will not repeat itself token for token, so replaying its
  bundle is usually INVALID; what survives is the recorded trace and the reduced fault condition.
- **INCONCLUSIVE is common at small N.** That is the honest answer, not a failure of the run: at
  N=20 even a 95% -> 65% collapse is INCONCLUSIVE 99.2% of the time, and one real 400-trial run
  missed BLOCK by 0.008 and stayed INCONCLUSIVE.
- **A bundle embeds code, and replaying it runs that code.** Hashes are integrity checks, not
  signatures. Replay bundles only from sources you trust. A bundle embeds only the files you
  `--include` (the minimiser's output embeds none), so portable replay needs the referenced code and
  a compatible environment.
- **A divergence is evidence, not proof of cause.** It shows where two runs part ways.
- **The decision boundary has been run against one vendor model, on one day, on three seeded
  tickets.** The live model answered every clean decision with confidence 1.0, so the runs in
  `docs/results/jev` show the harness, the pacing, both SDKs and the gate working end to end and the
  planted regression caught; they say nothing about the model's calibration or about ambiguous
  tickets. Live answers are sampled, so live minimisation is reported as `reduced`, never
  `1-minimal`, and a decision model's confidence never enters a verdict except through the agent's
  actions.
- **Reference validation executes user code.** `arci init` validates Python references by importing
  them, and calls the toolset factory once, in a child process; import-time code runs.
- **Declaring a fault does not guarantee injection.** A fault names a tool; if the agent never calls
  that tool at that occurrence, the condition runs clean. Since 2.0.0 the fault accounting section
  of a report counts, per arm, the trials each declared fault fired in, and marks a fault that
  never fired.
- Command agents get one stdio MCP server (revision 2026-07-28), serial tool calls, no HTTP
  transport, no concurrent decisions.
- **Since 2.2.0**, `arci verdict` reads pass/fail outcomes another tool already produced
  (Inspect AI JSON logs, JUnit XML, CSV, JSONL) and gives a verdict only; there are still no
  replay-capable trace importers (OTLP, Claude Code, Codex), and imported outcomes cannot be replayed,
  minimised or fault-accounted. POSIX only: on Windows the package installs and `arci --help`
  runs, but experiments are unsupported.

**Related work:** [Documentation comparison, checked 2026-10-05; not a matched benchmark.](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/reports/ci-gate-2026-10-06/REPORT.md#6-related-work-and-honest-positioning)

**Independence.** ARCI's job is preregistered stochastic regression testing. The manifest is a
prospective contract supplied by its author: it fixes the task, fault conditions, sample size and
decision rule before the trials run, and a rule changed after the fact is detected, not merely
forbidden. It does not independently authenticate when the manifest was written or that every earlier
run was disclosed; that discipline stays with the author. A `PASS` reports relative non-inferiority
against the baseline within the registered margin under those conditions, never absolute reliability
or a general quality score; `BLOCK`, `INCONCLUSIVE` and `ERROR` are defined above. ARCI is one of the
maintainer's independent projects alongside the earlier
[evalopt-graph](https://github.com/ajaysurya1221/evalopt-graph) experiment, whose standalone feature
development has ended. ARCI declares no package or runtime dependency on evalopt and imports nothing
from it, and it shares no runtime layer with the maintainer's sibling projects Actseal, Dorian and
Frontier Scout. [NOTICE](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/NOTICE) records two adaptations from evalopt under MIT with attribution: the
canonical JSON hashing helpers in `src/arci/hashing.py` and the self-sealing decision pattern in
`src/arci/schema.py`, both attributed source adaptation inside the frozen manifest, not a dependency.
It also names the four files of the `examples/guardrail_agent` example that were taken from
Frontier Scout under MIT; that example is in the repository and not in the PyPI package.
ARCI is not a successor to, conformance target for or drop-in replacement for evalopt, and nothing
here claims adoption, performance or superiority.

## Roadmap

Nothing is scheduled. Since v2.1.0, the maintainer takes up an item when someone who would use
it asks for it or a recorded run shows the need. In 2.5.0, the maintainer made an exception
and chose `check-change` and the five evaluation-tool routes before any outside request.
What is not in 3.0.0
(a scan over split dates, the Action's verdict mode, interrupts, async agents, a suite
example with several faults in one condition, a second framework adapter, the v1 commands that
do not yet accept suites) and the earlier candidate list (last revised for v0.8.0) are in
[docs/ROADMAP.md](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/ROADMAP.md).

## Development

**How it was built.** One maintainer, since September 2026, with Claude Code and Codex as
pair-programmers (recorded in the commit messages). Through v1.0.0 the experiment design, the
decision rule and its calibration, the trust model and the acceptance tests are the maintainer's
own. For 2.0.0 and 2.1.0 the design records were drafted by Claude as orchestrator and approved
by the maintainer; for 2.2.0 the maintainer approved the plan, and design record 0015 was drafted
by Claude and reviewed twice by Codex. For 2.3.0, record 0016 and the log statistics had
three read-only reviews before product code (13, 10 and 6 findings, all handled, with the
recorded differences in the maintainer's choices). An agent wrote acceptance tests from
the records alone without seeing the code. Implementation was by Codex from written
briefs (design records 0011 to 0016). The retry demo, the calibration table and the test suite reproduce from
a clean clone.
Issues and PRs welcome.
Where the code came from and who holds it: [docs/PROVENANCE.md](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/PROVENANCE.md).
Commercial and partnership questions: see the maintainer's GitHub profile.

```bash
uv sync
just check        # ruff format --check, ruff, basedpyright strict, pytest
just frozen       # the frozen contract files are unchanged
just selfcheck    # the calibration table above
just demo
npm ci --prefix examples/jev_triage_agent   # only for the Node agent and its test (Node 20+)
python docs/assets/src/make_figures.py --check   # the figures on this page match their generator
node --test compare/tests/front-page.test.mjs     # the README pictures match their recordings
```

The acceptance suite is hash-pinned in `FROZEN.sha256`. CI checks formatting, lint, strict typing
and tests on Python 3.11 and 3.14, with separate macOS statistics checks. See
[the workflow](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/.github/workflows/ci.yml) for coverage and
[the evidence report](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/reports/ci-gate-2026-10-06/REPORT.md) for measured results. Design
records live in [docs/design](https://github.com/ajaysurya1221/agent-reliability-ci/tree/main/docs/design/), the changelog in [CHANGELOG.md](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/CHANGELOG.md).

### Availability and project status

**Availability:** v3.17.0 is the current release. Install `agent-reliability-ci==3.17.0` from PyPI
(`agent-reliability-ci[langchain]==3.17.0` for the LangChain adapter), use `uvx realornoise`,
or use Action tag `v3.17.0`. The `realornoise` distribution pins the same main-package version.
The [release page](https://github.com/ajaysurya1221/agent-reliability-ci/releases/latest)
links the wheel, sdist, checksums and verification receipt. The release workflow
builds both distributions, tests their wheels on Ubuntu/macOS, and publishes the main
package before `realornoise` through trusted publishing with attestations. The timing
workflow is manually triggered and can time either packaged log example, `arci demo` or `arci check-change --example`.
The single-task gate, `triage`, `trace-check`, the packaged demo, descriptors, initialization, planner and opt-in pass^k reporting from earlier releases remain
available. Version 2.5.0 adds [`arci check-change`](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md)
for fresh paired runs and [`arci convert --from promptfoo`](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/eval-tools.md)
for saved promptfoo JSON. `arci convert --from` reads `promptfoo`, `claude-plugin-eval` and,
from 3.7.0, `harbor` job folders
(Terminal-Bench): see the [harbor recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/harbor.md).
It also reads `inspect` logs, from 3.8.0: see the
[Inspect recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/inspect.md).
It also reads `waza` results, from 3.17.0: see the
[Waza recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/waza.md).
**Boundary:** PASS means relative non-inferiority, not absolute reliability. This is not a sandbox.

[![CI](https://img.shields.io/github/actions/workflow/status/ajaysurya1221/agent-reliability-ci/ci.yml?branch=main&style=flat-square&label=CI&labelColor=57606A)](https://github.com/ajaysurya1221/agent-reliability-ci/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/ajaysurya1221/agent-reliability-ci?sort=semver&style=flat-square&labelColor=57606A&color=1F6FEB)](https://github.com/ajaysurya1221/agent-reliability-ci/releases/latest)
[![Evidence package](https://img.shields.io/badge/evidence_package-2026--10--06-10161D?style=flat-square&labelColor=57606A)](https://github.com/ajaysurya1221/agent-reliability-ci/releases/tag/evidence-2026-10-06)
[![License](https://img.shields.io/badge/license-Apache--2.0-1F6FEB?style=flat-square&labelColor=57606A)](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/python-3.11%2B-1F6FEB?style=flat-square&labelColor=57606A)](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/pyproject.toml)
[Security policy](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/SECURITY.md)

[Apache-2.0](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/LICENSE). See [NOTICE](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/NOTICE) for adapted code.

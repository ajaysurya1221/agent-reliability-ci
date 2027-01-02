# Compare two versions of a Claude Code plugin

Start in `examples/plugin_eval/`. The verdict-explainer plugin explains a pasted ARCI verdict. Its six cases cover PASS, BLOCK and INCONCLUSIVE twice each. Regex graders check required wording, and a model judge checks whether the explanation of PASS claims an improvement.

Plan your budget before running Claude. This example projects a scenario with six tasks, independent arm outcomes and a 10-point allowed loss. The rates are assumptions.

```sh
arci plan change --tasks 6 --baseline-rate 0.95 --candidate-rate 0.95 \
  --margin 1/10 --max-rounds 20,67 --target-verdict PASS --target-probability 4/5
```

Under this scenario, 20 rounds give about a 65% chance of PASS. Of the two caps, the planner selects 67 to reach the 80% target. Pass the selected cap to the campaign with `--max-rounds`.

```sh
eval_flags="--runs 1 --ablation none --threshold 0 --model haiku --judge-model haiku \
--no-publish --trust-plugin --max-cost-usd 0.5 --json {out}"
arci check-change --format claude-plugin-eval --max-rounds 67 --margin 1/10 \
  --baseline "claude plugin eval ./verdict-explainer-v1 $eval_flags" \
  --candidate "claude plugin eval ./verdict-explainer-v2 $eval_flags"
```

Every launch runs Claude on your own account and costs money. Six cases at the default cap allow one baseline discovery and up to 67 paired rounds, or 135 launches. Multiply the planner's largest launch count by one launch's exported `costUsd` to estimate spend. Cost varies. Claude Code checks `--max-cost-usd` separately before each run within a launch. A run already in flight can overrun the limit. Use `--trust-plugin` for plugins you wrote. Use `--no-publish` to keep the report off claude.ai.

Keep the cases and graders identical in both plugin folders. Discovery registers their names and definition digests before evaluation. Changing a prompt, grader, weight, criterion or limit under the same name stops the campaign. External reference files used by baseline graders cannot be verified from an export, so check-change refuses those graders. Keep the model and judge fixed. Pin dated model IDs in `--model` and `--judge-model` where you have them. Matching aliases such as `haiku` establish equal requests. A model-judged label depends on the judge, and the verdict covers the whole pipeline.

A check that Claude used your skill at all (`type: tool_used` with `tool: Skill`, called `skill-fired` in Claude Code's own guide) counts like any other check in `check-change`. ARCI 3.17.0 and earlier stop with `withOnly contradicts grader eligibility` when they meet one, so leave it out there. [Design record 0056](../design/0056-checks-left-out-of-the-score.md)

With `--threshold 0`, a launch can exit successfully and still contain genuine failed runs. ARCI uses the individual scored grader results. Each round needs fresh launches and answers. Bytes, start times or trace paths that repeat in another launch expose reuse. Regenerated metadata and answers served by an external cache can escape these checks.

Claude Code can run several cases at once with `-j`. ARCI 3.17.0 and earlier cannot read such results and stop with `repeated claude plugin eval startedAt within export`, so leave `-j` out there.

The saved runs used the earlier skill and grader wording preserved in [the fixture plugins](../../tests/unit/integrations/real/claude_plugin_eval/plugins/). Version 2 adds “Keep the whole reply under 15 words.” In three saved launches on 29 November 2026 it passed every case. To compare the trimmed skill, replace the candidate folder with `./verdict-explainer-v3` before starting a new campaign. Version 3 removes the INCONCLUSIVE instruction. It failed both INCONCLUSIVE cases in all three saved launches and also failed pass-equal in the third. These observations describe the saved runs. A fresh campaign decides on its own paired rounds.

## Real runs

On 30 Nov 2026, one maintainer ran each comparison once with Claude Code 2.1.322 and `haiku` as both model and judge. Both campaigns used six cases and a cap of 20 rounds. They used the [example plugin](../../examples/plugin_eval/) before its wording fix. The [archived plugin versions](../../tests/unit/integrations/real/claude_plugin_eval/plugins/) preserve that wording. These two runs were not a study.

| Change from v1 | Verdict | Baseline runs passed | Candidate runs passed | Approx. cost |
|---|---|---:|---:|---:|
| v3 deleted the INCONCLUSIVE instruction | **BLOCK at round 11** | 64 of 66 | 43 of 66 | US$0.27 |
| v2 added “Keep the whole reply under 15 words.” | **INCONCLUSIVE after 20 rounds** | 117 of 120 | 115 of 120 | US$0.49 |

What could that budget decide? Assuming independent arms with a 95% pass rate on each of the six tasks, cap 20 gives about a 65% chance of PASS. Of the two caps compared, 67 reaches the 80% target. This projection uses the assumed rates.

```sh
arci plan change --tasks 6 --baseline-rate 0.95 --candidate-rate 0.95 \
  --margin 1/10 --max-rounds 20,67 --target-verdict PASS --target-probability 4/5
```

```text
# Change plan

6 tasks, alpha 1/20, margin 1/10.

PASS under this rule supports a mean loss in pass probability strictly below 10 percentage points across the registered tasks, at the stated error rate. A loss of exactly 10 or more counts as a wrong PASS. A smaller loss can end in PASS.

Tasks and rounds are independent, each task has the same joint law in every round; no errors or hard violations. These are model projections, not measured live-agent behavior or a guarantee averaged over seeds.

Decimals are cut off after six places. Earliest and all-ties columns give a round: 4 means round 4.

## baseline 19/20, candidate 19/20

independent arms

| Cap | P(PASS) | P(BLOCK) | P(INCONCLUSIVE) | Expected launches | Max launches | Earliest PASS | Earliest BLOCK | All-ties PASS | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 20 | 0.650692 | <0.000001 (positive) | 0.349307 | 33.838567 | 41 | 2 | 3 | 14 | exact projection |
| 67 | 0.999573 | <0.000001 (positive) | 0.000426 | 39.504596 | 135 | 2 | 3 | 14 | exact projection |

Smallest listed cap reaching P(PASS) >= 4/5: 67.
```

## Inspect an existing export

```sh
arci convert --from claude-plugin-eval round-001/baseline.json --out check.jsonl
```

Run this inside the campaign directory to reproduce the scored snapshot. For a saved with-without ablation, convert twice with `--arm with` and `--arm without` and separate output paths. Pair by case and run position when `convert` prints its pairing notice. Both come from one Claude launch. Saved results support a descriptive verdict. To ask whether the average really moved, give the saved file to [`arci compare`](compare.md) as it is. One file with both arms is enough.

With two arms, Claude Code leaves the check that it used the skill out of the score, and ARCI does too. It counts only if its definition says `arm: both`, or if the case has no other check that would count. So a file with two arms and a file made with `--ablation none` can grade the same answers differently, and `arci compare` does not compare such cases.

A run that crashed before Claude answered becomes an `error` row. `check-change` refuses such a file, because a fresh round needs complete launches.

Claude Code reports a with-minus-without delta. Anthropic's skill-creator offers a model-judged version comparison, eval-bench compares a Git revision with the working tree using repeated samples and a fixed delta threshold, and MLflow 3.18 offers an experimental paired comparison of two runs.

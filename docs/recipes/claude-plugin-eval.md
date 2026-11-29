# Compare two versions of a Claude Code plugin

Start in `examples/plugin_eval/`. The verdict-explainer plugin explains a pasted ARCI verdict. Its six cases cover PASS, BLOCK and INCONCLUSIVE twice each. Regex graders check required wording, and a model judge checks whether the explanation of PASS claims an improvement.

Plan your budget before running Claude. This example projects a scenario with six tasks, independent arm outcomes and a 10-point allowed loss. The rates are assumptions.

```sh
arci plan change --tasks 6 --baseline-rate 0.95 --candidate-rate 0.95 \
  --margin 1/10 --max-rounds 20,67 --target-verdict PASS --target-probability 4/5
```

Under this scenario, 20 rounds give about a 65% chance of PASS. Of the two caps, the planner selects 67 to reach the 80% target. Pass the selected cap to the campaign with `--max-rounds`.

```sh
arci check-change --format claude-plugin-eval --max-rounds 67 --margin 1/10 \
  --baseline "claude plugin eval ./verdict-explainer-v1 --runs 1 --ablation none --threshold 0 --model haiku --judge-model haiku --no-publish --trust-plugin --max-cost-usd 0.5 --json {out}" \
  --candidate "claude plugin eval ./verdict-explainer-v2 --runs 1 --ablation none --threshold 0 --model haiku --judge-model haiku --no-publish --trust-plugin --max-cost-usd 0.5 --json {out}"
```

Every launch runs Claude on your own account and costs money. Six cases at the default cap allow one baseline discovery and up to 67 paired rounds, or 135 launches. Multiply the planner's largest launch count by one launch's exported `costUsd` to estimate spend. Cost varies. Claude Code checks `--max-cost-usd` separately before each run within a launch. A run already in flight can overrun the limit. Use `--trust-plugin` for plugins you wrote. Use `--no-publish` to keep the report off claude.ai.

Keep the cases and graders identical in both plugin folders. Discovery registers their names and definition digests before evaluation. Changing a prompt, grader, weight, criterion or limit under the same name stops the campaign. External reference files used by baseline graders cannot be verified from an export, so check-change refuses those graders. Keep the model and judge fixed. Pin dated model IDs in `--model` and `--judge-model` where you have them. Matching aliases such as `haiku` establish equal requests. A model-judged label depends on the judge, and the verdict covers the whole pipeline.

With `--threshold 0`, a launch can exit successfully and still contain genuine failed runs. ARCI uses the individual scored grader results. Each round needs fresh launches and answers. Repeated bytes, start times or trace paths expose reuse. Regenerated metadata and answers served by an external cache can escape these checks.

The saved runs used the earlier skill and grader wording preserved in [the fixture plugins](../../tests/unit/integrations/real/claude_plugin_eval/plugins/). Version 2 adds “Keep the whole reply under 15 words.” In three saved launches on 29 November 2026 it passed every case. To compare the trimmed skill, replace the candidate folder with `./verdict-explainer-v3` before starting a new campaign. Version 3 removes the INCONCLUSIVE instruction. It failed both INCONCLUSIVE cases in all three saved launches and also failed pass-equal in the third. These observations describe the saved runs. A fresh campaign decides on its own paired rounds.

## Inspect an existing export

```sh
arci convert --from claude-plugin-eval round-001/baseline.json --out check.jsonl
```

Run this inside the campaign directory to reproduce the scored snapshot. For a saved with-without ablation, convert twice with `--arm with` and `--arm without` and separate output paths. Pair those arms by case and run position. Both come from one Claude launch. Saved results support a descriptive verdict.

Claude Code reports a with-minus-without delta. Anthropic's skill-creator offers a model-judged version comparison, eval-bench compares plugin git refs with repeated samples and a fixed delta threshold, and MLflow 3.18 offers an experimental paired comparison of two runs.

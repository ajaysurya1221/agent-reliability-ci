# Two coding-agent runs scored 364/445. I compared every task and found 24 differences.

*13 December 2026 · I maintain ARCI. I used public results from Terminal-Bench 2.0. I didn't run the agents.*

If I picked a model for a coding assistant from the top line alone, these two ForgeCode submissions would be a tie. On `chess-best-move`, one solved **zero of five** trials and the other solved **all five**. On `regex-chess`, the first solved all five and the second solved two.

The interesting question for a release is which of those failures your users will encounter.

## Count the tasks first

I took the [two normalized result files](https://github.com/ajaysurya1221/agent-reliability-ci/tree/v3.10.0/examples/terminal_bench) and grouped each by task ID. Each file contains the same 89 tasks, with five trials per task. Both contain 364 passes and 81 failures. I treated Claude Opus 4.6 as the reference and GPT-5.4 as the candidate. The labels set the direction of the subtraction. The GPT job actually ran earlier.

**GPT-5.4 passed fewer times on 13 tasks, more times on 11 and the same number on 65.** Here are all 24 tasks where the pass count changed. Each count is out of five. The last column is GPT minus Opus.

| Task | Opus 4.6 | GPT-5.4 | Change |
|---|---:|---:|---:|
| `break-filter-js-from-html` | 5 | 2 | -3 |
| `install-windows-3.11` | 3 | 0 | -3 |
| `regex-chess` | 5 | 2 | -3 |
| `dna-insert` | 2 | 0 | -2 |
| `gcode-to-text` | 5 | 3 | -2 |
| `largest-eigenval` | 5 | 3 | -2 |
| `qemu-startup` | 5 | 3 | -2 |
| `raman-fitting` | 2 | 0 | -2 |
| `large-scale-text-editing` | 5 | 4 | -1 |
| `llm-inference-batching-scheduler` | 5 | 4 | -1 |
| `portfolio-optimization` | 5 | 4 | -1 |
| `qemu-alpine-ssh` | 5 | 4 | -1 |
| `rstan-to-pystan` | 5 | 4 | -1 |
| `cobol-modernization` | 4 | 5 | +1 |
| `mailman` | 0 | 1 | +1 |
| `model-extraction-relu-logits` | 0 | 1 | +1 |
| `query-optimize` | 4 | 5 | +1 |
| `schemelike-metacircular-eval` | 4 | 5 | +1 |
| `feal-linear-cryptanalysis` | 3 | 5 | +2 |
| `financial-document-processor` | 3 | 5 | +2 |
| `extract-moves-from-video` | 0 | 3 | +3 |
| `sam-cell-seg` | 0 | 3 | +3 |
| `torch-pipeline-parallelism` | 1 | 5 | +4 |
| `chess-best-move` | 0 | 5 | +5 |

The negative rows lose 24 passes. The positive rows gain 24. No choice of how to line up the five attempts within each task changes that table.

## Why you might count 54 differences instead

If I match each trial by task and round number, I get a different unit of comparison.

| All five rounds | GPT passed | GPT failed |
|---|---:|---:|
| Opus passed | 337 | 27 |
| Opus failed | 27 | 54 |

That's **27 losses, 27 wins and 391 ties**. The 54 ties where both failed matter too. A team looking for hard cases might start there.

Take `gpt2-codegolf`. Opus recorded fail, fail, pass, pass, pass. GPT recorded fail, pass, fail, pass, pass. Both solved it three times. Matching by round gives a win in round two and a loss in round three. The same thing happens in a different order on `make-mips-interpreter` and `mteb-leaderboard`. Together those three tasks explain the six extra disagreements beyond the 48 in the table of changed counts.

But these runs didn't share an attempt ID. The [Harbor converter](https://github.com/ajaysurya1221/agent-reliability-ci/blob/v3.10.0/docs/recipes/harbor.md#task-ids-and-rounds) sorts trials of each task by start time, breaking ties by trial name and ID. The order is reproducible and arbitrary. Calling two rows “round 3” doesn't make them a controlled pair.

Here's a check you can do without picking an order. If the runs have `a` and `b` passes on one task, matching as many passes as possible gives `abs(a - b)` disagreements. Matching passes to failures wherever possible gives `min(a + b, 10 - a - b)`. Summed over the 89 tasks, **any pairing gives between 48 and 56 disagreements**. That's why I'd lead with the 24 task counts.

## What the CLI answers

[Open the example in ARCI Compare](https://ajaysurya1221.github.io/agent-reliability-ci/compare/) to inspect all five rounds. To reproduce the separate CLI calculation with ARCI 3.10.0 installed, run this from a checkout of the repository.

```sh
cd examples/terminal_bench
arci verdict rule.yaml --baseline forge-opus-4.6.jsonl --candidate forge-gpt-5.4.jsonl --json verdict.json
```

The [supplied rule](https://github.com/ajaysurya1221/agent-reliability-ci/blob/v3.10.0/examples/terminal_bench/rule.yaml) asks whether the **average** loss is below ten percentage points. Its **descriptive PASS** first occurs after round two, with 11 losses, 10 wins and 157 ties. The CLI excludes the last three rounds from that calculation. The rule was written after the outcomes existed, so there's no statistical error guarantee. That PASS says nothing about a particular task.

Five attempts don't establish that any of the 24 differences will persist. The model names come from submission metadata. The jobs ran on different dates, and the files alone can't isolate the effect of the model. Harbor counted rewards even on 53 Opus and 45 GPT trials with agent timeouts. [Conversion notes and source hashes](https://github.com/ajaysurya1221/agent-reliability-ci/blob/v3.10.0/examples/terminal_bench/README.md#how-the-files-were-made) document those choices.

For my next model switch I'd pick the tasks my users can't afford to lose, agree on tolerable loss and a budget, then compare fresh attempts using the same grader and environment. If those cases aren't in the suite, I'd add them before spending money on more rounds.

*Data credit. The [Harbor leaderboard dataset](https://huggingface.co/datasets/harborframework/terminal-bench-2-leaderboard) at revision `572b2614be2c0cb2527e14f5b1e4026f1072e6c1` contains the ForgeCode jobs dated 7 and 11 March 2026. The counts above are a descriptive recount of the two derived JSONL files, distributed under [Apache-2.0 with attribution](https://github.com/ajaysurya1221/agent-reliability-ci/blob/v3.10.0/NOTICE).*

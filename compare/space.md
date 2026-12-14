---
title: ARCI
emoji: 🔬
colorFrom: blue
colorTo: indigo
sdk: static
app_file: index.html
license: apache-2.0
short_description: Compare agent runs, estimate costs and plan a fresh test.
datasets:
  - harborframework/terminal-bench-2-leaderboard
tags:
  - evaluation
  - agents
  - terminal-bench
---

# ARCI

Both ForgeCode submissions passed **364 of 445 Terminal-Bench trials (81.8%)**. On 24 of 89 tasks their scores differed. Would you switch models?

1. **Compare** the five rounds. Select a task to inspect every attempt. The separate recorded PASS used the first 178 pairs under a retrospective rule, with no error guarantee.
2. **Switch** to the cost worksheet. Choose **Terminal-Bench comparison** to price the same results with fictional traffic, costs and requirements. See why a required installation failure can outweigh a projected saving.
3. **Plan** a fresh test for all tasks, one workflow or a selection. Try **Plan a recheck** on the three tasks with no candidate passes. At the default cap the workload falls from 979 to 807 task executions, while command launches rise from 11 to 269. A subset result covers only that subset. For the interval rule, measure disagreement between repetitions of the same version.

Try the captured Promptfoo example to see how random results can change two task scores even when the scripted provider ignores the prompts. No model calls are needed.

Use two local ARCI JSONL files for an observed comparison or open an `arci-outcomes/1` record. The page has no upload or tracking endpoint. For sensitive data, download the standalone `index.html` and open it offline in a trusted browser, outside any host frame.

[Open ARCI](https://arci-switch.pages.dev/) · [Read the sample report](https://arci-switch.pages.dev/#memo) · [Advanced calculator](https://arci-switch.pages.dev/plan/calculator/) · [Source and instructions](https://github.com/ajaysurya1221/agent-reliability-ci/tree/main/compare) · [Data provenance and transformations](https://github.com/ajaysurya1221/agent-reliability-ci/tree/v3.10.0/examples/terminal_bench)

The ForgeCode runs are derived from [Harbor's Terminal-Bench 2.0 leaderboard](https://huggingface.co/datasets/harborframework/terminal-bench-2-leaderboard/tree/572b2614be2c0cb2527e14f5b1e4026f1072e6c1) under Apache-2.0. Each trial was reduced to a task ID, round and outcome. See LICENSE and NOTICE. The embedded Inter font retains its SIL Open Font License in the HTML.

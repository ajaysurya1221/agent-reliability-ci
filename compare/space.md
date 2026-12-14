---
title: ARCI Compare
emoji: 🔬
colorFrom: blue
colorTo: indigo
sdk: static
app_file: index.html
license: apache-2.0
short_description: Compare agent runs and price the cost of model failures.
datasets:
  - harborframework/terminal-bench-2-leaderboard
tags:
  - evaluation
  - agents
  - terminal-bench
---

# ARCI Compare

Both ForgeCode submissions solved 364 of 445 Terminal-Bench trials. Select a tile to inspect a task or explore all 24 changed task scores. The observations are descriptive. The recorded ARCI decision used the first 178 pairs under a retrospective rule, with no error guarantee.

Choose **Switch** to estimate whether a lower model price offsets the cost of failures. Try **Terminal-Bench comparison** to explore the same runs with fictional business assumptions. Edit traffic, prices and penalties, then download a decision brief locally. These scenarios cannot clear a release.

Use two local ARCI JSONL files for an observed comparison or open an `arci-outcomes/1` record. The page has no upload or tracking endpoint. For sensitive data, download the standalone `index.html` and open it offline in a trusted browser, outside any host frame.

[Source and instructions](https://github.com/ajaysurya1221/agent-reliability-ci/tree/main/compare) · [Data provenance and transformations](https://github.com/ajaysurya1221/agent-reliability-ci/tree/v3.10.0/examples/terminal_bench) · [Calculator](https://ajaysurya1221.github.io/agent-reliability-ci/)

The ForgeCode runs are derived from [Harbor's Terminal-Bench 2.0 leaderboard](https://huggingface.co/datasets/harborframework/terminal-bench-2-leaderboard/tree/572b2614be2c0cb2527e14f5b1e4026f1072e6c1) under Apache-2.0. Each trial was reduced to a task ID, round and outcome. See LICENSE and NOTICE. The embedded Inter font retains its SIL Open Font License in the HTML.

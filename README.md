<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/wordmark-dark.svg">
  <img src="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/wordmark-light.svg" alt="arci" width="280">
</picture>

### Know if a change made your AI agent worse, before you ship it.

ARCI runs your own tests on the old and the new version, pairs the results task by task, and stops at the first round where the evidence decides. The answer is an exit code your CI already understands.

[![PyPI](https://img.shields.io/pypi/v/agent-reliability-ci?label=pypi)](https://pypi.org/project/agent-reliability-ci/)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://pypi.org/project/agent-reliability-ci/)
[![CI](https://github.com/ajaysurya1221/agent-reliability-ci/actions/workflows/ci.yml/badge.svg)](https://github.com/ajaysurya1221/agent-reliability-ci/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue)](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/LICENSE)

**[Quickstart](#quickstart)** · **[Recipes](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md)** · **[Evidence](#see-the-evidence-build)** · **[Studies](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STUDIES.md)** · **[Neighbouring tools](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/NEIGHBOURS.md)** · **[Full reference](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/REFERENCE.md)**

</div>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/replay-dark.svg">
  <img src="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/replay-light.svg" alt="Replay of a real run: a Claude Code plugin with one rule deleted, six tasks, a cap of 20 rounds. In every round the new version did worse than the old on two or three tasks. The BLOCK score, the evidence that the mean loss is above the allowed margin, climbed past its bar of 40 at round 11, and ARCI answered BLOCK, exit 1. The old version passed 64 of 66 task runs and the new version 43 of 66." width="100%">
</picture>

## Quickstart

### 1 · Try it, with nothing to install

No account and no API keys. With [uv](https://docs.astral.sh/uv/) installed, the demo runs a seeded comparison on your machine and reports whether its counts match the recorded run.

```console
$ uvx --from agent-reliability-ci arci demo
All six steps held.
```

### 2 · Check your own change

Ask what your round budget can decide, then compare. Each side is the command you already use to test your agent. Here the tests read the prompt file named by `AGENT_PROMPT`, so that file is the one difference between the two sides; if your tests ignore the switch, both sides run the same thing.

```sh
pip install agent-reliability-ci
arci plan change --tasks 20 --baseline-rate .90 --candidate-rate .90 --max-rounds 10,20
arci check-change \
  --baseline  'env AGENT_PROMPT=prompts/old.txt python -m pytest tests/agent --junitxml={out}' \
  --candidate 'env AGENT_PROMPT=prompts/new.txt python -m pytest tests/agent --junitxml={out}' \
  --max-rounds 20 --out-dir prompt-comparison
```

### 3 · Gate it in CI

PASS exits 0: across these tasks, the mean loss is below the margin you allowed (10 points by default). BLOCK and INCONCLUSIVE exit non-zero, so the job fails.

```yaml
# One step in your job, after checkout and installing your test dependencies
- name: Did the new prompt make the agent worse?
  run: |
    pip install agent-reliability-ci==3.0.0
    arci check-change \
      --baseline  'env AGENT_PROMPT=prompts/old.txt python -m pytest tests/agent --junitxml={out}' \
      --candidate 'env AGENT_PROMPT=prompts/new.txt python -m pytest tests/agent --junitxml={out}' \
      --max-rounds 20 --out-dir prompt-comparison
```

## Why ARCI

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/features-dark.svg">
  <img src="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/features-light.svg" alt="Four features. Your tests, not a new framework: any test command that writes JUnit XML, CSV or JSONL rows with task_id and outcome, or a supported promptfoo JSON export. Sealed before scoring: after one discovery run, ARCI fingerprints the rule and the task list before round 1. Stops as soon as it can: it checks after every complete round and stops at the first one that decides. An answer CI understands: PASS exits 0, BLOCK 1, INCONCLUSIVE 2, and a finished round's verdict can be recomputed from its rule and saved snapshots." width="100%">
</picture>

Accepted result formats and what each needs: [check-change recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md).

## See the evidence build

After every complete round ARCI updates two running scores. The BLOCK score tracks evidence that the mean loss on these tasks is above the margin you allowed; the PASS score tracks evidence that it is below it. ARCI stops at the first round where one reaches its bar. This is the real run from the top of this page.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/evidence-dark.svg">
  <img src="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/evidence-light.svg" alt="Line chart on a log scale over rounds 1 to 20. The BLOCK score rises from 1 to 57.4 and crosses the decision bar of 40 at round 11. The PASS score falls from 1 to 0.0035. Rounds 12 to 20 were not needed." width="100%">
</picture>

The bar of 40 keeps a wrong BLOCK and a wrong PASS each at or below 1 in 40, under conditions that every verdict lists. [The printed report](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/results/plugin-eval-2026-11-30/v1-v3-report.txt) · [The statistics, in full](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STATISTICS_OUTCOMES.md)

## Works with what you have

`pytest / JUnit XML` · `CSV` · `JSONL` · `promptfoo` · `claude plugin eval` · `Inspect AI` · `Claude Code logs` · `Codex logs` · `GitHub Actions`

| You have | Run | You get |
|---|---|---|
| A test command for your agent | [`arci check-change`](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md) | PASS, BLOCK or INCONCLUSIVE on fresh paired rounds |
| A Claude Code plugin or skill with eval cases | [`--format claude-plugin-eval`](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/claude-plugin-eval.md) | The same verdict, version 1 against version 2 |
| Claude Code or Codex session logs | [`uvx --python 3.14 realornoise`](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/logs.md) | Whether a drop in a measure such as reasoning tokens is real |
| Pass and fail results from another tool | [`arci verdict`](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/REFERENCE.md) | A descriptive verdict, with no new runs |

In Claude Code, the log reader is also a plugin: `/plugin marketplace add ajaysurya1221/agent-reliability-ci`, then `/plugin install realornoise@agent-reliability-ci`.

## Real runs, misses included

| Change | Verdict | Old passed | New passed |
|---|---|---:|---:|
| Plugin: one rule deleted | **BLOCK** at round 11 | 64 of 66 | 43 of 66 |
| Plugin: one line added | **INCONCLUSIVE** after 20 rounds | 117 of 120 | 115 of 120 |
| Study Note-0, Gemma 4 12B: working note dropped | **BLOCK** at round 1 | 15 of 16 | 0 of 16 |
| Study Note-0, Gemma 4 12B: identical copy | **PASS** at round 6 | 15 of 16 each round | 15 of 16 each round |

The plugin rows are one maintainer run each on 30 Nov 2026 (Claude Code 2.1.322, `haiku`), not a study: [plugin recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/claude-plugin-eval.md#real-runs). Note-0 was registered before it ran; its second model, Qwen 3.5 4B, was not admitted, so the registered two-model test did not happen: [Note-0 result](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/plan/exec/v2/study/RESULT-note-0.md). More studies and their registrations: [docs/STUDIES.md](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STUDIES.md).

## What it does not tell you

- It answers for the tasks and the two versions you give it, nothing wider.
- Every verdict lists the conditions it cannot check, such as tasks being independent. The error bound holds only under them.
- On Windows, `check-change` installs and prints `--help` but does not run comparisons, and the log reader is untested.
- One maintainer builds it, and nobody outside the project has reported a run yet. [Tell us about yours](https://github.com/ajaysurya1221/agent-reliability-ci/issues).

## Learn more

- [Full reference](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/REFERENCE.md): everything this page used to hold, including controlled trials with `arci run`, the gate and its GitHub Action, LangChain agents, the log reader's limits, verdicts and exit codes, and development.
- [Recipes](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md) · [Statistics](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STATISTICS_OUTCOMES.md) · [Studies](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STUDIES.md) · [Neighbouring tools](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/NEIGHBOURS.md) · [Changelog](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/CHANGELOG.md)

## Community

[Contributing](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/CONTRIBUTING.md) · [Code of conduct](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/CODE_OF_CONDUCT.md) · [Security](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/SECURITY.md) · [Cite ARCI](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/CITATION.cff) · [Apache-2.0](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/LICENSE)

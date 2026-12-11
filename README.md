<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/wordmark-dark.svg">
  <img src="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/wordmark-light.svg" alt="arci" width="280">
</picture>

### Know if a change made your AI agent worse, before you ship it.

ARCI is the statistical regression gate for the evaluations you already have: it reruns your suite on the old and the new version and answers PASS, BLOCK or INCONCLUSIVE against the loss you fixed in advance.

[![PyPI](https://img.shields.io/pypi/v/agent-reliability-ci?label=pypi)](https://pypi.org/project/agent-reliability-ci/)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://pypi.org/project/agent-reliability-ci/)
[![CI](https://github.com/ajaysurya1221/agent-reliability-ci/actions/workflows/ci.yml/badge.svg)](https://github.com/ajaysurya1221/agent-reliability-ci/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue)](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/LICENSE)

**[Quickstart](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/README.md#quickstart)** · **[Recipes](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md)** · **[How it decides](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/README.md#how-it-decides)** · **[Studies](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STUDIES.md)** · **[Neighbouring tools](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/NEIGHBOURS.md)** · **[Full reference](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/REFERENCE.md)**

</div>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/replay-dark.svg">
  <img src="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/replay-light.svg" alt="Replay of a real run: a Claude Code plugin with one rule deleted, six tasks, a cap of 20 rounds. In every round the new version did worse than the old on two or three tasks. The BLOCK score, the evidence that the mean loss is above the allowed margin, climbed past its bar of 40 at round 11, and ARCI answered BLOCK, exit 1. The old version passed 64 of 66 task runs and the new version 43 of 66." width="100%">
</picture>

## Quickstart

Three questions. Each answer below is a copy-paste block and the output it printed.

### 1 · Did my change make the agent worse?

With [uv](https://docs.astral.sh/uv/) installed, run the bundled example: a scripted 20-task suite that stands in for your tests, run as an old and a new version. It runs offline, with no account or API key, and keeps its records in `./arci-changes/`.

```console
$ uvx --from agent-reliability-ci arci check-change --example
...
VERDICT: BLOCK (exit 1)
Mean loss exceeds the registered margin 1/10.
...
Old version passed 18 of 20 task runs. New version passed 4 of 20.
```

The margin is the loss in pass rate you accept, fixed before the run: 1/10, ten points, by default. BLOCK says the new version is worse by more than that, PASS that it is not, and INCONCLUSIVE that the rounds ran out before either was clear. For the six-step replay demo, run `uvx --from agent-reliability-ci arci demo` (about two minutes on a 4-core machine).

On your own change, each side is the command you already use to test your agent. Here the tests read the prompt file named by `AGENT_PROMPT`, so that file is the one difference between the two sides; if your tests ignore the switch, both sides run the same thing.

```sh
pip install agent-reliability-ci
arci check-change \
  --baseline  'env AGENT_PROMPT=prompts/old.txt python -m pytest tests/agent --junitxml={out}' \
  --candidate 'env AGENT_PROMPT=prompts/new.txt python -m pytest tests/agent --junitxml={out}' \
  --max-rounds 20 --out-dir prompt-comparison
```

It prints a `VERDICT:` line in the same way and keeps its records in `prompt-comparison/`. To see first what 20 rounds can decide for your suite, give the planner your task count and the pass rates you expect, for example `arci plan change --tasks 20 --baseline-rate .95 --candidate-rate .95 --max-rounds 20`, as in the [check-change recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md#a-pytest-example).

### 2 · Do two benchmark runs really differ?

The repository bundles two real Terminal-Bench 2.0 leaderboard runs of the ForgeCode agent, one with Claude Opus 4.6 and one with GPT-5.4: 89 tasks, 5 trials each, and both solved 364 of 445. Equal scores do not mean equal behaviour. ARCI pairs the runs task by task and says whether the new one is worse by the margin or more.

```sh
git clone https://github.com/ajaysurya1221/agent-reliability-ci
cd agent-reliability-ci
pip install .
arci verdict examples/terminal_bench/rule.yaml \
  --baseline examples/terminal_bench/forge-opus-4.6.jsonl \
  --candidate examples/terminal_bench/forge-gpt-5.4.jsonl
```

```text
Descriptive verdict: the rule file declares it was written after outcomes existed. The error bound is not claimed.
VERDICT: PASS (exit 0)
...
| Round | Pairs | Minus | Zero | Plus | Errored | PASS wealth | BLOCK wealth | PASS crossed | BLOCK crossed | Verdict |
| 1 | 89 | 6 | 78 | 5 | 0 | 8.61422e+00 | 6.35657e-02 | False | False | INCONCLUSIVE |
| 2 | 178 | 11 | 157 | 10 | 0 | 1.62201e+02 | 5.91786e-03 | True | False | PASS |
...
| regex-chess | 2 | 2 | 0 | 2 | 0 | 0 | 0 |
```

By round 2, GPT-5.4 had failed 11 task runs that Opus 4.6 passed (minus) and passed 10 that it failed (plus). The PASS score (`PASS wealth` in the output) then crossed its bar of 40: not worse by ten points or more on these tasks, so PASS, and the trials of rounds 3 to 5 were not used. PASS never means better. Equal totals say no more than that the two runs scored the same; the pairs count where they disagreed, and the verdict says whether that disagreement leaves room for a loss of the margin or more. Had the minus pairs outweighed the plus pairs by enough, the answer would have been BLOCK. The task list shows where GPT-5.4 did worse in rounds 1 and 2: `regex-chess` passed both times with Opus 4.6 and failed both times with GPT-5.4. As its first line says, the verdict is descriptive: the rule was written after these results existed, so the error bound is not claimed. Provenance, licence and the full output: [the example](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/examples/terminal_bench/README.md).

For your own harbor jobs, `arci convert --from harbor JOB --out FILE` turns each job folder into such a file ([harbor recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/harbor.md)). It is in agent-reliability-ci 3.7.0 and later: `pip install agent-reliability-ci`.

### 3 · Can I trust my LLM judge?

If a model judge grades your tasks, grade the same frozen answers three times and ask whether the judge agrees with itself. In the same clone, on bundled synthetic labels where 8 of 40 tasks got one disagreeing label:

```sh
arci check-judge examples/judge_stability/flaky/run1.jsonl examples/judge_stability/flaky/run2.jsonl examples/judge_stability/flaky/run3.jsonl
```

```text
arci check-judge: BLOCK
  the unstable share is above 5%: lower bound 10.36% at confidence 95%

  40 tasks x 3 judge runs: 8 unstable, 0 with an errored label (allowed 1); limit 5%, alpha 1/20

  Tasks whose labels disagreed or errored (pass/fail/error):
    case-00  1/2/0
    case-01  2/1/0
...
```

It exits 1: this judge flips too often to gate on, and the listed tasks are the rubric items to fix first. `arci check-judge` is in agent-reliability-ci 3.7.0 and later: `pip install agent-reliability-ci`. [check-judge recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-judge.md)

### Gate it in CI

PASS exits 0 when the evidence puts the mean loss below your margin on these tasks (10 points by default). BLOCK, INCONCLUSIVE and ERROR fail the check by default.

```yaml
# One step in your job, after checkout and installing your test dependencies
- name: Did the new prompt make the agent worse?
  uses: ajaysurya1221/agent-reliability-ci@v3.8.0
  with:
    mode: check-change
    baseline: env AGENT_PROMPT=prompts/old.txt python -m pytest tests/agent --junitxml={out}
    candidate: env AGENT_PROMPT=prompts/new.txt python -m pytest tests/agent --junitxml={out}
    max-rounds: '20'
    out-dir: prompt-comparison
```

The Action writes the verified report to the job summary. Evidence uploads are off by default. For a suite that needs credentials, see [Forks and secrets](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md#forks-and-secrets).

## A pass-rate threshold would have shipped it

In a synthetic regression where the new version loses 17 points but still passes 82% of tasks, an "80% or more on one run" gate ships it in 906 of 1,000 simulated runs. On paired rounds from the same model, ARCI answers BLOCK at round 4 of 12 and names the broken tasks. If a model judge grades your tasks, check that it agrees with itself first: a judge can give the same frozen answer different labels on different runs, even at temperature 0. [Run the example](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/examples/naive_gate/README.md) · [check-judge](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-judge.md)

## Works with what you have

`pytest / JUnit XML` · `CSV` · `JSONL` · `promptfoo` · `claude plugin eval` · `harbor` · `Inspect AI` · `Claude Code logs` · `Codex logs` · `GitHub Actions`

| You have | Run | You get |
|---|---|---|
| A test command for your agent | [`arci check-change`](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md) | PASS, BLOCK or INCONCLUSIVE on fresh paired rounds |
| A Claude Code plugin or skill with eval cases | [`--format claude-plugin-eval`](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/claude-plugin-eval.md) | The same verdict, version 1 against version 2 |
| Local Claude Code or Codex session logs | [`uvx --python 3.14 realornoise`](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/logs.md) | A separate diagnostic for changes in session measures such as reasoning tokens per response |
| harbor job folders (Terminal-Bench), one per agent | [`arci convert --from harbor`](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/harbor.md) (3.7.0 and later) | A descriptive verdict on the saved trials, with repeated trials as rounds |
| An Inspect AI task, or saved Inspect logs | [`arci.inspect_launch` and `arci convert --from inspect`](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/inspect.md) (3.8.0 and later) | The `check-change` verdict on fresh `inspect eval` runs, or a descriptive verdict on the saved logs |
| Pass and fail results from another tool | [`arci verdict`](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/REFERENCE.md) | A descriptive verdict, with no new runs |
| Labels from grading the same frozen outputs three or more times with a model judge | [`arci check-judge`](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-judge.md) | PASS, BLOCK or INCONCLUSIVE on whether the judge agrees with itself often enough to gate on, and the tasks it flipped on |

`arci check-attacks` (attack success on a fixed case list) stays available and tested, but it is frozen: no new features or studies. [Recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-attacks.md)

## What it does not tell you

- It answers for the tasks and the two versions you give it, nothing wider.
- Every verdict lists the conditions its error bound requires, including independence across rounds.
- On Windows, `check-change` installs and prints `--help` but does not run comparisons, and the log reader is untested.
- One maintainer builds it, and nobody outside the project has reported a run yet. [Tell us about yours](https://github.com/ajaysurya1221/agent-reliability-ci/issues).

## How it decides

Each round runs both versions once on every task. A task's two outcomes form a pair: a loss when the old version passed and the new one failed, a gain the other way, a tie otherwise. After every complete round ARCI updates two scores. The BLOCK score grows with evidence that the mean loss is above the margin, the PASS score with evidence that it is below. The first to cross its bar of 40 ends the run; if neither does by the round cap, the answer is INCONCLUSIVE.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/features-dark.svg">
  <img src="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/features-light.svg" alt="Four features. Your tests, not a new framework: any test command that writes JUnit XML, CSV or JSONL rows with task_id and outcome, or a supported promptfoo JSON export. Sealed before scoring: after one discovery run, ARCI fingerprints the rule and the task list before round 1. Stops as soon as it can: it checks after every complete round and stops at the first one that decides. An answer CI understands: PASS exits 0, BLOCK 1, INCONCLUSIVE 2, and a finished round's verdict can be recomputed from its rule and saved snapshots." width="100%">
</picture>

Accepted result formats and what each needs: [check-change recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md).

In the plugin run at the top of this page, the BLOCK score crossed 40 in round 11, ending the run.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/evidence-dark.svg">
  <img src="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/evidence-light.svg" alt="Line chart on a log scale over rounds 1 to 20. The BLOCK score rises from 1 to 57.4 and crosses the decision bar of 40 at round 11. The PASS score falls from 1 to 0.0035. Rounds 12 to 20 were not needed." width="100%">
</picture>

The bar of 40 keeps a wrong BLOCK and a wrong PASS each at or below 1 in 40, under conditions that every verdict lists. [The printed report](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/results/plugin-eval-2026-11-30/v1-v3-report.txt) · [The statistics, in full](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STATISTICS_OUTCOMES.md)

Stronger gates (3.5 and later):

- `--floor 0.8` makes PASS require evidence that the new version’s mean pass rate exceeds 80% as well as meeting the loss margin.
- `--critical TASK_ID` lets evidence of a loss on that task veto a suite PASS.
- `--cluster round` allows tasks in the same round to fail together, at the price of about 79 independent rounds for an all-ties PASS at a 10-point margin with no floor.
- `--judge-check RUN1 RUN2 RUN3` (3.7.0 and later) starts no campaign unless `arci check-judge`, with its default settings, answers PASS on the label files you give it: repeated grades of the same frozen outputs. A flaky judge can manufacture both losses and wins. [Judge check](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-judge.md)
- `--max-launches` or `--max-minutes` budget whole rounds. For Claude plugin eval, `--max-cost-usd` checks observed spend before starting another round; the final round can take spend over budget. [Thresholds and budgets](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md)

Opt-in, and never the default:

- `--rule interval --max-rounds K` (3.8.0 and later) prints a 95% interval for the mean loss and decides with two margins: block above 2 points, pass below 5 by default.
  In an earlier study it missed the bar fixed for it in advance. In the [Gate-2 study](https://github.com/ajaysurya1221/agent-reliability-ci/blob/9b4f9a0/plan/exec/v2/study/RESULT-gate-2.md), on fresh reruns of hosted models from two providers, 0 of 400 five-round campaigns drawn from the same 32 rounds made a wrong statement about an unchanged agent at 96 tasks, and 0 of 400 at 500 tasks. The bound is 2.5% on each side. A clean count like this does not show much by itself. Nothing is claimed for other models, suites or days. On small suites a 5-point loss mostly ends INCONCLUSIVE. [What the evidence allows](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md#what-the-evidence-allows)

## Real runs, misses included

| Change | Verdict | Old passed | New passed |
|---|---|---:|---:|
| Plugin: one rule deleted | **BLOCK** at round 11 | 64 of 66 | 43 of 66 |
| Plugin: one line added | **INCONCLUSIVE** after 20 rounds | 117 of 120 | 115 of 120 |
| Study Note-0, Gemma 4 12B: working note dropped | **BLOCK** at round 1 | 15 of 16 | 0 of 16 |
| Study Note-0, Gemma 4 12B: identical copy | **PASS** at round 6 | 15 of 16 each round | 15 of 16 each round |

Plugin rows: one maintainer run each, not a study ([plugin recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/claude-plugin-eval.md#real-runs)). Note-0 was registered before it ran, and its second model was not admitted ([Note-0 result](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/plan/exec/v2/study/RESULT-note-0.md)). All studies and their registrations: [docs/STUDIES.md](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STUDIES.md).

## Learn more

- [Full reference](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/REFERENCE.md): everything this page used to hold, including controlled trials with `arci run`, the gate and its GitHub Action, LangChain agents, the log reader's limits, verdicts and exit codes, and development.
- [Recipes](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md) · [Statistics](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STATISTICS_OUTCOMES.md) · [Studies](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STUDIES.md) · [Neighbouring tools](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/NEIGHBOURS.md) · [Changelog](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/CHANGELOG.md)

## Community

[Contributing](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/CONTRIBUTING.md) · [Code of conduct](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/CODE_OF_CONDUCT.md) · [Security](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/SECURITY.md) · [Cite ARCI](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/CITATION.cff) · [Apache-2.0](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/LICENSE)

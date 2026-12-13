<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/wordmark-dark.svg">
  <img src="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/wordmark-light.svg" alt="arci" width="280">
</picture>

### Know if a change made your AI agent worse, before you ship it.

You changed a prompt, a model or a tool. An AI agent can give a different result on every run, so one test run cannot tell you if it got worse.<br>
ARCI gives the old version and the new version the same tasks, several times each, and tells you in one word whether to ship.

[![PyPI](https://img.shields.io/pypi/v/agent-reliability-ci?label=pypi)](https://pypi.org/project/agent-reliability-ci/)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://pypi.org/project/agent-reliability-ci/)
[![CI](https://github.com/ajaysurya1221/agent-reliability-ci/actions/workflows/ci.yml/badge.svg)](https://github.com/ajaysurya1221/agent-reliability-ci/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue)](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/LICENSE)

</div>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/replay-dark.svg">
  <img src="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/replay-light.svg" alt="A real run on 30 Nov 2026: one instruction deleted from a Claude Code plugin. Did the agent get worse? Old version: 64 of 66 passed. New version: 43 of 66 passed. BLOCK, do not ship, at round 11 of 20. A grid shows one column per round with every task, run on the old and the new version. In each of the 11 rounds the new version did worse on two or three of the 6 tasks, and in two rounds it did better on one task. Rounds 12 to 20 were not needed." width="100%">
</picture>

A real run. One instruction was deleted from a Claude Code plugin. After that, two of its six test tasks failed in every round. ARCI answered BLOCK after 11 of the 20 rounds it was allowed. The run cost about US$0.27.

A **task** is one test case. A **round** runs every task once on the old version and once on the new one.

## Three possible answers

First you set a limit: how far the pass rate may fall. The default is 10 percentage points: 90% to 80% is a fall of 10 points. Then ARCI gives one of three answers.

| Answer | What it means |
|---|---|
| **PASS** | Enough evidence that the pass rate, averaged over your tasks, did not fall by your limit or more. |
| **BLOCK** | Enough evidence that it fell by more than your limit. Do not ship. |
| **INCONCLUSIVE** | Not enough evidence for PASS or BLOCK within your maximum number of rounds. |

## Try it in one minute

You need Python 3.11 or newer on macOS or Linux. The example runs offline, with no account and no API key.

```sh
pip install agent-reliability-ci
arci check-change --example
```

You will see, among other lines:

```text
VERDICT: BLOCK (exit 1)
This covers the 20 tasks you gave. Behaviour that no task tests is not covered.
...
Old version passed 18 of 20 task runs. New version passed 4 of 20.
```

The example is a made-up set of 20 tasks. The old version passed 18 and the new one 4. That fall is far past the limit, so the answer is BLOCK.

Without installing: `uvx --from agent-reliability-ci arci check-change --example`.

ARCI is new and built by one maintainer. No outside user has reported a run yet. What you can check today: [real runs with their misses](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/README.md#checked-on-real-runs-misses-included), [studies whose plans were published before they ran](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STUDIES.md) and [the proof behind the error limit](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STATISTICS_SUITE.md). If you try it, [tell us how it went](https://github.com/ajaysurya1221/agent-reliability-ci/issues).

## Why one test run is not enough

Many teams use a simple rule: ship if at least 80% of the tests pass. In a simulated example, the old version passes 99% of the tasks and a change drops it to 82%. That is 17 points worse, yet it still clears the rule most of the time. We tried the rule 1,000 times on the new version, one test run each time. It said "ship" 906 times. In the same example ARCI compared the old and new results task by task and said BLOCK at round 4 of 12. [Run that example](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/examples/naive_gate/README.md)

If you already repeat your tests and compare the averages, ARCI adds three things:

1. It pairs old and new on the same task in the same round, and it lists the tasks that got worse.
2. It checks after every round and stops when the answer is clear. Checking often does not add risk: a wrong PASS and a wrong BLOCK each happen at most 1 time in 40 for the whole run, under the conditions listed below.
3. You set the allowed fall before the run, and ARCI says INCONCLUSIVE when it cannot tell.

Keep promptfoo, Inspect AI and similar tools for scoring your runs. [How ARCI compares with its neighbours](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/NEIGHBOURS.md)

## Use it on your own agent

You need a list of tasks for your agent and a way to mark each one pass or fail. The agent can be written in any language.

- **You have tests** (pytest or similar): use the command below.
- **You built a Claude Code plugin or skill**: follow the [plugin recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/claude-plugin-eval.md).
- **You have no tests yet**: write one small script that tries each task on your agent and writes a CSV file like the one below. The outcome is `pass`, `fail` or `error`. Use the script as your test command, with `--format csv`.

  ```text
  task_id,outcome
  summarise-ticket,pass
  refuse-refund,fail
  book-meeting,pass
  ```

The command below says: run my tests with the old prompt, run them with the new prompt, and repeat up to 20 times.

```sh
arci check-change \
  --baseline  'env AGENT_PROMPT=prompts/old.txt python -m pytest tests/agent --junitxml={out}' \
  --candidate 'env AGENT_PROMPT=prompts/new.txt python -m pytest tests/agent --junitxml={out}' \
  --max-rounds 20 --out-dir prompt-comparison
```

- `--baseline` is the old version and `--candidate` the new one. `{out}` is where your tests write their results. ARCI fills it in.
- **Cost.** One round runs your whole test set twice, once per version. With `--max-rounds 20` the most it can run is 41 times. ARCI stops at the first round that settles the answer: the run at the top of this page stopped at round 11.

<details>
<summary>Planning the cost, a tighter limit, two checkouts</summary>

- **Why 41.** It is at most 41 runs for 20 rounds: 40 for the rounds, and one first run that lists the tasks.
- **Plan first.** `arci plan change --tasks 20 --baseline-rate .95 --candidate-rate .95 --max-rounds 20` projects what a budget can decide. For this case, a harmless change on 20 tasks that pass 95% of the time, it projects a PASS after about 14 runs on average.
- **Tighter limit.** `--margin 1/20` sets the limit to 5 points. A tighter limit needs more tasks or more rounds.
- **Two checkouts.** To compare a branch with `main`, wrap each side in a shell and put double quotes outside: `--baseline "sh -c 'cd ../main && python -m pytest tests/agent --junitxml={out}'"`. Use an output folder without spaces in its path.

</details>

ARCI prints a `VERDICT:` line, the number of tasks it covers, the pass counts and the tasks where the new version did worse. More in the [check-change recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md#a-pytest-example).

### Check every pull request

```yaml
# One step in your job, after checkout and installing your test dependencies
- name: Did the new prompt make the agent worse?
  uses: ajaysurya1221/agent-reliability-ci@v3.10.0
  with:
    mode: check-change
    baseline: env AGENT_PROMPT=prompts/old.txt python -m pytest tests/agent --junitxml={out}
    candidate: env AGENT_PROMPT=prompts/new.txt python -m pytest tests/agent --junitxml={out}
    max-rounds: '20'
    out-dir: prompt-comparison
```

PASS turns the check green. BLOCK fails it, and so does ERROR, which means the run could not finish. INCONCLUSIVE fails it too, unless you set `allow-inconclusive: 'true'`. The report goes to the job summary and lists the tasks lost in two or more rounds. For tests that need credentials, see [Forks and secrets](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md#forks-and-secrets).

## Works with what you have

`pytest` · `JUnit XML` · `CSV` · `JSONL` · `promptfoo` · `Inspect AI` · `Claude Code plugins` · `harbor` · `GitHub Actions`

| You have | Start here |
|---|---|
| A test command for your agent | [`arci check-change`](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md) |
| A Claude Code plugin or skill | [Plugin recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/claude-plugin-eval.md) |
| promptfoo or Inspect AI | [promptfoo](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/promptfoo.md) · [Inspect AI](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/inspect.md) |
| Pass and fail results you already saved | [`arci verdict`](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/verdict.md), with no new runs |
| Two saved benchmark runs | [Example](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/examples/terminal_bench/README.md): two Terminal-Bench runs that both passed 364 of 445 task runs |
| An AI model that grades your tasks | [`arci check-judge`](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-judge.md): does it agree with itself? |
| Local Claude Code or Codex logs | [`realornoise`](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/logs.md), a separate small tool from this project |

## How it decides

1. Before the run you set the limit: how far the pass rate may fall. The default is 10 percentage points.
2. Each round runs every task once on the old version and once on the new one. ARCI compares them task by task: new worse, new better, or the same.
3. After every round ARCI updates two scores. One grows when the new version looks worse than your limit allows, the other when it does not. The first score to reach 40 gives the answer and ends the run.
4. If neither score reaches 40 by your maximum number of rounds, the answer is INCONCLUSIVE.

A wrong PASS and a wrong BLOCK each happen at most 1 time in 40, under conditions that every report lists.

<details>
<summary>Why 40, the conditions, and the statistics</summary>

Why 40? A wrong PASS and a wrong BLOCK each happen at most 1 time in 40. This holds when everything is fixed before the run, every round really reruns the agent, no round is dropped or replaced, tasks and rounds do not affect each other, each task behaves the same in every round, and both versions are graded the same way. Every report lists the full conditions, and ARCI cannot check them for you.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/evidence-dark.svg">
  <img src="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/evidence-light.svg" alt="Line chart on a log scale over rounds 1 to 20. The BLOCK score climbs, with one dip, from 1 to 57.4 and crosses the decision bar of 40 at round 11. The PASS score falls from 1 to 0.0035. Rounds 12 to 20 were not needed." width="100%">
</picture>

This is the plugin run from the top of the page. Its BLOCK score passed 40 in round 11. [The printed report](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/results/plugin-eval-2026-11-30/v1-v3-report.txt)

Before round 1, ARCI writes down the limit and the task list with a fingerprint. A finished verdict can be recomputed from its saved files. Exit codes: PASS 0, BLOCK 1, INCONCLUSIVE 2, ERROR 3.

For sceptics: this is a sequential test for a tolerable loss. Two one-sided betting scores are read at the end of each round, and Ville's inequality limits each kind of wrong verdict to at most 2.5%. [The statistics](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STATISTICS_OUTCOMES.md) · [The proof](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STATISTICS_SUITE.md)

</details>

## Checked on real runs, misses included

| Change | Verdict | Old passed | New passed |
|---|---|---:|---:|
| Plugin: one instruction deleted | **BLOCK** at round 11 | 64 of 66 | 43 of 66 |
| Plugin: one line added | **INCONCLUSIVE** after 20 rounds | 117 of 120 | 115 of 120 |
| Study: working note dropped | **BLOCK** at round 1 | 15 of 16 | 0 of 16 |
| Study: identical copy | **PASS** at round 6 | 15 of 16 each round | 15 of 16 each round |

The plugin rows are single runs by the maintainer, not a study ([plugin recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/claude-plugin-eval.md#real-runs)). The study rows are from [Note-0](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/plan/exec/v2/study/RESULT-note-0.md), whose plan was published before it ran. Its second model failed the warm-up and ran no comparison, so the planned two-model result did not happen. All studies and their plans: [docs/STUDIES.md](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STUDIES.md).

## What it does not tell you

- It answers for the tasks and the two versions you give it, nothing wider. The line printed under the verdict says so.
- PASS never means better. It is about the average, so one task can break completely inside a PASS. Read the list of tasks, which now also warns about the tasks that got worse on their own when a run is long enough to show them, or protect a task with `--critical`.
- A small change on a small set of tasks can end INCONCLUSIVE, as the second row above did. Ask the planner first.
- Small losses need large sets of tasks. In the Gate-2 study, with 96 tasks and five rounds, the opt-in interval rule blocked a planted 5-point loss in 22.5% and 18.5% of campaigns, and a plain paired test in 52.5% and 53.0%. It blocked a planted 10-point loss in 100% and 99.5%. With 500 tasks it blocked the 5-point loss in 392 of 400. [The numbers](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md#how-large-a-suite-and-why-this-rule)
- The 1-in-40 limit depends on the conditions under How it decides.
- On Windows the package installs and `arci --help` works, but running `check-change` is unsupported, and the log reader is untested.

## Advanced options

<details>
<summary>Stronger checks, budgets and the interval rule</summary>

Stronger gates (3.5 and later):

- `--floor 0.8` makes PASS require evidence that the new version’s mean pass rate exceeds 80% as well as meeting the loss margin.
- `--critical TASK_ID` lets evidence of a loss on that task veto a suite PASS.
- `--cluster round` allows tasks in the same round to fail together, at the price of 79 independent rounds for an all-ties PASS at a 10-point margin with no floor.
- `--judge-check RUN1 RUN2 RUN3` (3.7.0 and later) starts no campaign unless `arci check-judge`, with its default settings, answers PASS on the label files you give it: repeated grades of the same frozen outputs. A flaky judge can manufacture both losses and wins. [Judge check](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-judge.md)
- `--max-launches` or `--max-minutes` budget whole rounds. For Claude plugin eval, `--max-cost-usd` checks observed spend before starting another round; the final round can take spend over budget. [Thresholds and budgets](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md)

Opt-in, and never the default:

- `--rule interval --max-rounds K` (3.8.0 and later) prints a 95% interval for the mean loss and decides with two margins: block above 2 points, pass below 5 by default.
  In an earlier study it missed the bar fixed for it in advance. In the [Gate-2 study](https://github.com/ajaysurya1221/agent-reliability-ci/blob/9b4f9a0/plan/exec/v2/study/RESULT-gate-2.md), on fresh reruns of hosted models from two providers, 0 of 400 five-round campaigns drawn from the same 32 rounds made a wrong statement about an unchanged agent at 96 tasks, and 0 of 400 at 500 tasks. The bound is 2.5% on each side. A clean count like this does not show much by itself. Nothing is claimed for other models, suites or days. On small suites a 5-point loss mostly ends INCONCLUSIVE. [What the evidence allows](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md#what-the-evidence-allows)

</details>

## Learn more

- [Full reference](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/REFERENCE.md): everything this page used to hold, including controlled trials with `arci run`, the gate and its GitHub Action, LangChain agents, the log reader's limits, verdicts and exit codes, and development.
- [Recipes](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md) · [Statistics](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STATISTICS_OUTCOMES.md) · [Studies](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STUDIES.md) · [Neighbouring tools](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/NEIGHBOURS.md) · [Changelog](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/CHANGELOG.md)
- `arci check-attacks` (attack success on a fixed case list) stays available and tested, but it is frozen: no new features or studies. [Recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-attacks.md)

## Community

[Contributing](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/CONTRIBUTING.md) · [Code of conduct](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/CODE_OF_CONDUCT.md) · [Security](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/SECURITY.md) · [Cite ARCI](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/CITATION.cff) · [Apache-2.0](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/LICENSE)

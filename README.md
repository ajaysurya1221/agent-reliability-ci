<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/front-dark.svg">
  <img src="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/front-light.svg" alt="Did that change make your AI agent worse? One real test, drawn as a line of evidence. The old version passed all 96 task runs. The new one passed 70. ARCI says stop." width="100%">
</picture>

# ARCI: AI agent regression testing for CI

**Know if your AI agent got worse before you ship it.** Changed the model, prompt or code? Set your limit. This open-source tool runs both versions on the same tasks and says ship, stop or can’t tell yet.

[Website](https://arcievals.com/) · [Compare two results](https://arcievals.com/compare/) · [Study](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/results/order-desk-study.md) · [Email](mailto:ajaysuryasenthilrajan@gmail.com) · [LinkedIn](https://www.linkedin.com/in/ajay-surya-senthilrajan/)

[![PyPI](https://img.shields.io/pypi/v/agent-reliability-ci?label=PyPI&style=flat-square&labelColor=0a2230&color=007a66)](https://pypi.org/project/agent-reliability-ci/)
[![CI](https://img.shields.io/github/actions/workflow/status/ajaysurya1221/agent-reliability-ci/ci.yml?branch=main&label=CI&style=flat-square&labelColor=0a2230)](https://github.com/ajaysurya1221/agent-reliability-ci/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/licence-Apache--2.0-007a66?style=flat-square&labelColor=0a2230)](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/LICENSE)

## Try it in one minute

Python 3.11+ on macOS or Linux. This offline example needs no key and deliberately returns **BLOCK (exit 1)**.

```sh
pip install agent-reliability-ci
arci check-change --example
```

```text
VERDICT: BLOCK (exit 1)
This covers the 20 tasks you gave. Behaviour that no task tests is not covered.
...
Old version passed 18 of 20 task runs. New version passed 4 of 20.
```

The example is a made-up set of 20 tasks. The old version passed 18 and the new one 4. That is a 70-point drop, far beyond the default 10-point limit, and enough evidence to say stop. The picture at the top is a different, real test with 96 checks per version.

<details>
<summary>What the picture at the top shows</summary>

It is a real run on one laptop, with made-up orders and tool faults added on purpose. A 12B model was swapped for a 4B one. The 12B model passed all 96 checks and the 4B model 70. In 23 of the 26 failures, a wrong product code ended the attempt. ARCI said BLOCK after one round.

In a separate follow-up with new seeds, both models could see a wrong call fail and try again. The 4B model passed 428 of 480 checks and the 12B model all 480. After five rounds the answer was INCONCLUSIVE. [Read the study](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/results/order-desk-study.md)

</details>

| I want to… | Start here |
|---|---|
| Know if a new score is really better | [Open your results](https://arcievals.com/compare/) in your browser, or run [`arci compare old.json new.json`](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/compare.md) |
| See which tasks changed | [Compare my results](https://arcievals.com/compare/) for pass or fail results with the same runs on both sides |
| Use my existing grades | [Inspect AI](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/verdict.md#inspect-ai) · [DeepEval](https://arcievals.com/guides/compare-deepeval-results/) · [pytest](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/verdict.md#pytest-junit-xml) · [Promptfoo](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/promptfoo.md) |
| Check a change before merging | [Run paired tests](#use-it-on-your-own-agent) · [GitHub Actions](#check-every-pull-request) |
| Test a new or cheaper model | [The steps, and what we saw in 17 switches](https://arcievals.com/guides/test-a-new-llm/) |
| Know how many runs I need | [Open the calculator](https://arcievals.com/plan/calculator/) · [Check repeat noise](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/audit.md#compare-two-recorded-evaluations) · [Plan a fresh run](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/plan-change.md#how-many-runs-do-i-need) |

**Need a CI decision?** Before testing, choose the largest drop in average pass rate you can tolerate. ARCI runs both versions on the same tasks in fresh paired rounds and returns **PASS**, **BLOCK** or **INCONCLUSIVE**. The default limit is 10 percentage points. The suite can PASS even with a smaller regression or a broken task.

To pin [version 3.17.0](https://pypi.org/project/agent-reliability-ci/3.17.0/), install with `python -m pip install agent-reliability-ci==3.17.0`. To try the latest package without a permanent install, run `uvx --from agent-reliability-ci arci check-change --example`.

## Three possible answers

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/answers-dark.svg">
  <img src="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/answers-light.svg" alt="The three answers. Ship is PASS, exit 0. Can’t tell yet is INCONCLUSIVE, exit 2. Stop is BLOCK, exit 1. In each picture a line of evidence leaves a start point and crosses into an answer, or stays between the dotted lines." width="100%">
</picture>

A **task** is one test case. A **round** runs every task once on the old version and once on the new one. Each ring is a round. The line is the evidence. Between the dotted lines, nothing is decided yet.

Before running `check-change`, choose how far the average pass rate may fall. The default is 10 percentage points, such as a fall from 90% to 80%.

| Answer | What it means |
|---|---|
| **PASS** (ship)<br>exit 0 | Enough evidence that the average drop is smaller than your limit. A smaller drop or one broken task can still be there. |
| **BLOCK** (stop)<br>exit 1 | Enough evidence that the average drop exceeds your limit. |
| **INCONCLUSIVE** (can’t tell yet)<br>exit 2 | The run ended without enough evidence for either decision. |
| **ERROR**<br>exit 3 | The run itself failed. Check the setup before reading any score. |

<details>
<summary>Why a pass-rate threshold is not enough</summary>

Would you ship if at least 80% of the tests pass? In a simulation, a change drops the pass rate from 99% to 82%. That is 17 points worse, but 82% is still above the bar, so the new version cleared it in 906 of 1,000 simulated runs. More runs would not help, because the threshold never looks at the old version. ARCI compared old and new task by task and, on one fixed seed, said BLOCK at round 4 of 12. The rule was written after that data existed, so this example carries no error bound. [Run that example](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/examples/naive_gate/README.md)

ARCI adds three things to a comparison of averages.

1. It pairs old and new on the same task in the same round, and it reports the losses task by task.
2. It checks after every round and stops when the answer is clear. Under the [stated conditions](#how-it-decides), the default rule limits the risk of each kind of wrong decision to 1 in 40 across the run.
3. You set the allowed fall before the run, and ARCI says INCONCLUSIVE when it cannot tell.

</details>

## Use it on your own agent

You need a list of tasks for your agent and a way to mark each one pass or fail. The agent can be written in any language.

- If you **already use pytest**, start with the command below.
- For a **Claude Code plugin or skill**, follow the [plugin recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/claude-plugin-eval.md).
- If you **have no tests yet**, write a script that tries each task on your agent and writes a CSV file like the one below. The outcome is `pass`, `fail` or `error`. Use the script as your test command, with `--format csv`.

  ```text
  task_id,outcome
  summarise-ticket,pass
  refuse-refund,fail
  book-meeting,pass
  ```

If your tests read `AGENT_PROMPT`, this command compares two prompt files for up to 20 rounds. Use the same test IDs on both sides and a fresh output directory.

```sh
arci check-change \
  --baseline  'env AGENT_PROMPT=prompts/old.txt python -m pytest tests/agent --junitxml={out}' \
  --candidate 'env AGENT_PROMPT=prompts/new.txt python -m pytest tests/agent --junitxml={out}' \
  --max-rounds 20 --out-dir prompt-comparison
```

- **Does an AI judge grade your tests?** [Skip a test when its judge breaks](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/verdict.md#if-the-judge-can-break). A judge that crashes inside a pytest test counts as a wrong answer, and that can let a worse version PASS. Since 3.12.0 ARCI warns you when it sees such a crash. The verdict and the exit code stay the same, so CI still goes green.
- `--baseline` is the old version and `--candidate` the new one. `{out}` is where your tests write their results. ARCI fills it in.
- **Compare your branch with `main`.** Since 3.14.0, one command does it: `arci check-change --against main --command 'python -m pytest tests/agent --junitxml={out}' --max-rounds 20`. ARCI makes a copy of each version and checks that each runs its own code. [How it works](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md#check-your-branch-against-main)
- **Cost.** One round runs your whole test set twice, once per version. With `--max-rounds 20` the most it can run is 41 times. ARCI stops at the first round that settles the answer. The [plugin example](#checked-on-real-runs-misses-included) stopped at round 11.

<details>
<summary>Planning the cost, a tighter limit, two checkouts</summary>

- **Why 41.** Budget at most 41 runs for 20 rounds. One run lists the tasks and the other 40 cover the paired rounds.
- **Plan first.** `arci plan change --tasks 20 --baseline-rate .95 --candidate-rate .95 --max-rounds 20` projects what a budget can decide. For this case, a harmless change on 20 tasks that pass 95% of the time, it projects a PASS almost every time, with about 14 runs on average.
- **Tighter limit.** `--margin 1/20` sets the limit to 5 points. A PASS then usually needs more tasks or more rounds.
- **Two checkouts.** To compare two folders that you prepared yourself, wrap each side in a shell and put double quotes outside: `--baseline "sh -c 'cd ../main && python -m pytest tests/agent --junitxml={out}'"`. Give each folder its own environment and start its own Python, such as `.venv/bin/python`. With one editable install, both sides run the same code.

</details>

ARCI prints a `VERDICT:` line, the number of tasks it covers, the pass counts and the tasks where the new version did worse. More in the [check-change recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md#a-pytest-example).

### Check every pull request

Start with the [GitHub Actions quickstart and its offline fixture](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/action-quickstart.md) before connecting your own agent. The fixture needs no model key. The step below runs the same pytest comparison as the local command.

If an AI judge grades your tests, first [skip a test when its judge breaks](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/verdict.md#if-the-judge-can-break). Otherwise a crashed judge counts as a wrong answer, and a worse version can PASS.

```yaml
# One step in your job, after checkout and installing your test dependencies
- name: Did the new prompt make the agent worse?
  uses: ajaysurya1221/agent-reliability-ci@v3.17.0
  with:
    mode: check-change
    baseline: env AGENT_PROMPT=prompts/old.txt python -m pytest tests/agent --junitxml={out}
    candidate: env AGENT_PROMPT=prompts/new.txt python -m pytest tests/agent --junitxml={out}
    max-rounds: '20'
    out-dir: prompt-comparison
```

PASS turns the check green. BLOCK fails it, and so does ERROR, which means the run could not finish or too many of its pairs had an error. INCONCLUSIVE fails it too, unless you set `allow-inconclusive: 'true'`. The report goes to the job summary and lists the tasks lost in two or more rounds. For tests that need credentials, see [Forks and secrets](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md#forks-and-secrets).

## How it decides

The default `check-change` rule uses a paired, anytime-valid test. You can inspect the results after each completed round under the same error bound.

1. Before the run, choose how far the pass rate may fall. The default is 10 percentage points.
2. Each round runs every task once on the old version and once on the new one. ARCI records which tasks got worse, improved or stayed the same.
3. After every round ARCI updates two scores, one for PASS and one for BLOCK. Both can rise or fall. The first to reach 40 gives the answer and ends the run.
4. If neither score reaches 40 by your maximum number of rounds, the answer is INCONCLUSIVE.

Under the conditions listed in every report, the risk of a wrong PASS is at most 1 in 40 across the run. The same bound applies separately to a wrong BLOCK.

<details>
<summary>Why 40, the conditions, and the statistics</summary>

Fix the protocol in advance and grade both versions the same way. Rerun the agent for each round without dropping or replacing results. The default test assumes independent tasks and rounds, with stable pass probabilities for each task and version. ARCI cannot verify these assumptions for you.

The [plugin run below](#checked-on-real-runs-misses-included) crossed 40 on the BLOCK score in round 11. [The printed report](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/results/plugin-eval-2026-11-30/v1-v3-report.txt)

Before round 1, ARCI records the limit and the task list with a fingerprint. A finished verdict can be recomputed from its saved files. The exit codes are 0 for PASS, 1 for BLOCK, 2 for INCONCLUSIVE and 3 for ERROR.

ARCI checks two one-sided betting scores at the end of each round. By Ville's inequality, the threshold of 40 limits each kind of wrong verdict to 1/40 (2.5%). [The statistics](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STATISTICS_OUTCOMES.md) · [The proof](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STATISTICS_SUITE.md)

</details>

## Checked on real runs, misses included

When the maintainer deleted one instruction from a Claude Code plugin, two of its six tasks failed in every round. ARCI answered BLOCK after 11 of the 20 rounds allowed. The run cost about US$0.27.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/runs-dark.svg">
  <img src="https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/docs/assets/runs-light.svg" alt="Two recorded edits of a Claude Code plugin with six tasks. With one instruction deleted, the evidence crosses the stop line at round 11 of 20. With one word limit added, it climbs towards ship and ends just short after 20 rounds, so ARCI can’t tell yet." width="100%">
</picture>

The line follows the two scores ARCI prints after each round. [How it decides](#how-it-decides) · [The round 11 report](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/results/plugin-eval-2026-11-30/v1-v3-report.txt)

| Change | Verdict | Old passed | New passed |
|---|---|---:|---:|
| Plugin: one instruction deleted | **BLOCK** at round 11 | 64 of 66 | 43 of 66 |
| Plugin: one line added | **INCONCLUSIVE** after 20 rounds | 117 of 120 | 115 of 120 |
| Study: working note dropped | **BLOCK** at round 1 | 15 of 16 | 0 of 16 |
| Study: identical copy | **PASS** at round 6 | 15 of 16 each round | 15 of 16 each round |

The two BLOCK rows are large losses. No row tests a drop close to the 10-point limit.

[Replay both recorded comparisons](https://arcievals.com/research/) or [watch the 11-round BLOCK decision (GIF)](https://arcievals.com/research/plugin-run.gif). The maintainer ran each plugin comparison once ([plugin recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/claude-plugin-eval.md#real-runs)). The study rows are from [Note-0](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/plan/exec/v2/study/RESULT-note-0.md), whose plan was published before it ran. It uses one agent built for the study, and the dropped note holds information the tasks need. Its second model failed the warm-up and ran no comparison, so the planned two-model result did not happen. See [all study plans and results](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STUDIES.md).

## What it does not tell you

- It answers for the tasks and the two versions you give it, nothing wider. The line printed under the verdict says so.
- PASS never means better. One task can break completely inside a suite PASS. With enough rounds, ARCI also checks each task by itself and can flag the tasks that got worse on their own. These warnings leave the verdict unchanged. A [`--critical` veto](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md#when-a-broken-task-can-still-pass) needs evidence and can arrive too late. Enforce any must-pass requirement with a separate assertion in CI.
- A small change on a small set of tasks can end INCONCLUSIVE, as the second row above did. Ask the planner first.
- A loss close to your limit needs more tasks or more rounds to settle. Under the default 10-point limit, a 5-point loss can PASS. The study below measures the optional interval rule.
- The 1-in-40 limit depends on the conditions under How it decides.
- On Windows `arci compare` works. Running `check-change` is unsupported there, and the log reader is untested.

<details>
<summary>How large a set of tasks</summary>

The Gate-2 study tested the opt-in interval rule, which blocks above 2 points, with models from two providers. Each pair of figures is one per provider. With 96 tasks and five rounds, the interval rule blocked a planted 5-point loss in 22.5% and 18.5% of campaigns. A plain paired test, read once at the end, blocked it in 52.5% and 53.0%. The interval rule blocked a planted 10-point loss in 100% and 99.5%. With 500 tasks it blocked the 5-point loss in 392 of 400 campaigns, and the paired test in all 400. [The numbers](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md#how-large-a-suite-and-why-this-rule)

</details>

## Works with what you have

Keep promptfoo, Inspect AI and similar tools for scoring your runs. ARCI reads the results in the formats below. [How ARCI compares with its neighbours](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/NEIGHBOURS.md)

Guides: [Regression test an AI agent in GitHub Actions](https://arcievals.com/guides/ai-agent-regression-testing/) · [Compare two LLM eval runs](https://arcievals.com/guides/compare-llm-evals/) · [Flaky LLM evals: a drop or luck?](https://arcievals.com/guides/flaky-llm-evals/) · [Will a cheaper LLM save money?](https://arcievals.com/guides/llm-switching-costs/) · [Test a new LLM before you switch](https://arcievals.com/guides/test-a-new-llm/)

| You have | Start here |
|---|---|
| A test command for your agent | [`arci check-change`](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md) |
| A Claude Code plugin or skill | [Test an edit to your skill](https://arcievals.com/guides/test-claude-code-skill/), or read the [plugin recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/claude-plugin-eval.md) |
| Skill-creator results or a SWE-bench report | [`arci compare`](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/compare.md): did the average really move? |
| Waza (3.17.0 and later) | [Compare the skill on and off, or two versions](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/waza.md) |
| DeepEval | [Compare saved DeepEval results](https://arcievals.com/guides/compare-deepeval-results/) or [run fresh checks through pytest JUnit XML](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/deepeval.md) |
| pytest | [Run the same tests twice per round](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md#a-pytest-example) or [read saved JUnit XML with the CLI](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/verdict.md#pytest-junit-xml) |
| Inspect AI | [Compare two JSON logs](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/verdict.md#inspect-ai) or [convert each log to JSONL](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/inspect.md) with `arci convert --from inspect` |
| Promptfoo | [Convert one prompt and provider at a time](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/promptfoo.md) with `arci convert --from promptfoo` |
| Langfuse, MLflow or Opik | [Add a small export to your Langfuse or MLflow script, or run Opik with pytest](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/eval-tools.md) |
| Harbor | [Compare two job folders](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/harbor.md) |
| A LangChain agent | [Test a change to it](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/langchain.md) |
| CSV or JSONL | [Open either in Compare](#compare-saved-results) or [read either format with `arci verdict`](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/verdict.md#csv-or-jsonl) |
| GitHub Actions | [Run fresh checks on pull requests](#check-every-pull-request) |
| Two saved benchmark runs | [Check how task coverage affects the score](https://arcievals.com/case-studies/evaluation-coverage/) with OpenHands on SWE-bench Verified |
| An AI model that grades your tasks | [`arci check-judge`](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-judge.md): does it agree with itself? |
| Local Claude Code or Codex logs | [`realornoise`](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/logs.md), a separate small tool from this project |

## Compare saved results

**Your new score may be up because tests crashed.** We compared 2,016 pairs of public Terminal-Bench submissions. Just 2.3% of the runs we counted had no grade. Leave those runs out, and 1,330 pairs have a clear winner. In 146 of them, 1 in 9, the missing grades could undo it. Three submissions hold almost half of the gaps. Without them it is 1 in 15. With the leaderboard's own rule for such runs it is 1 in 14, and with both 1 in 33. [Read the finding](https://arcievals.com/research/missing-grades/) or [how we counted](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/results/compare-check.md#real-results-public-terminal-bench-submissions)

`arci compare` reads one or two result files and says better, worse or cannot tell. It tries every missing grade both ways and gives a 95% range.

```sh
arci compare --example
```

```text
                                   OLD            NEW            change
Each file alone, graded runs       35/60  58.3%   28/30  93.3%   +35.0
...
Crashed or absent counts as fail   35/60  58.3%   28/60  46.7%   -11.7

Answer: cannot tell. 30 of 60 tests crashed in NEW. ...
```

The range needs tests that fail independently and files chosen before you saw the results. It is not a release gate. [Formats, rules and limits](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/compare.md)

**Does counting missing grades matter?** In [our test](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/results/compare-check.md) nothing had changed on average, but each failed test had a 70% chance to be missing from the new file. With 60 tests, a plain script that ignores the missing grades named a false winner in up to 60.5% of comparisons. `arci compare` did so in up to 0.4%. The price: on 60 complete tests it finds a true 20-point gain in 37% of comparisons, the plain script in 58%.

**Which tests changed?** Open [ARCI Compare](https://arcievals.com/compare/) and choose **Open your results**, or [work offline](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/compare/README.md). The browser reads your files locally: JSONL, CSV, SWE-bench, skill-creator or `claude plugin eval`. It gives the same answer as the command. If your results are pass or fail and both sides have the same runs, it also shows every task that changed. No signup, uploads or model calls. For other tools, open the file that `arci compare --json` writes, or [convert your export](#works-with-what-you-have).

In JSONL, use the same task IDs, grading criteria and round order on both sides. Each line looks like `{"task_id":"search","round":1,"outcome":"pass"}`. Use `pass`, `fail` or `error`. For repeated trials, number rounds from 1.

Compare can also display a decision recorded by `arci verdict`. If you chose the rule after either run, the verdict is **descriptive** and carries no error bound. For a [rule fixed in advance](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/verdict.md#to-claim-the-error-bound), keep the original rule and evidence of when it was set.

<details>
<summary>Example: where did 37 more resolved issues come from?</summary>

On SWE-bench Verified, OpenHands resolved 371 of 500 issues in [April](https://results.eval.all-hands.dev/swebench/litellm_proxy-anthropic-claude-opus-4-7/24583721908/output.report.json) and 408 in [June](https://results.eval.all-hands.dev/swebench/litellm_proxy-anthropic-claude-opus-4-7/26818006424/output.report.json).

- **452 issues had submissions in both runs.** Each run resolved 371. June gained 18 and lost 18.
- **48 had no April submission.** June resolved 37 of them. The other 11 were unresolved in June.

The [coverage table (CSV)](https://arcievals.com/case-studies/evaluation-coverage/coverage.csv) keeps missing submissions separate from failures. Both runs used Claude Opus 4.7, but the dates and agent versions differed. These observations cannot isolate a cause or support a release verdict.

Of the 452 shared submissions, 450 were marked complete in both reports. Empty patches count as submitted and unresolved in this table. [Rebuild the table from the two reports](https://arcievals.com/case-studies/evaluation-coverage/#data) or [cite the study](https://arcievals.com/case-studies/evaluation-coverage/#cite).

</details>

### Audit saved runs

<details>
<summary>Check repeats, timing and missing grades with <code>arci audit</code></summary>

Use [`arci audit`](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/audit.md) to check repeat disagreement, timing and missing grades in saved evaluations. Try the synthetic example with Python 3.11 or newer.

```sh
python -m pip install agent-reliability-ci==3.17.0
curl -fsSLO https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/v3.17.0/examples/audit/attempt-drift.csv
arci audit attempt-drift.csv --margin 1/10
```

The report shows six errors with no grade, one task whose checksum changed, and timeouts graded as pass, fail and error. The audit cannot clear a change. The [Terminal-Bench study](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/research/audit/PAPER.md) explains what five attempts can tell you.

</details>

<details>
<summary>Plan a recheck of the tasks that changed</summary>

**Which tasks need a closer look?** In the separate [synthetic support example](https://github.com/ajaysurya1221/agent-reliability-ci/tree/main/compare/fixture/support), both versions passed 388 of 445 attempts. Support B scored lower on 11 tasks and higher on nine. Three tasks lost all their passes, including account recovery. Nine of the 20 differences amount to a single pass each. Inspect the attempts, select tasks and choose **Plan a recheck**.

In [Plan](https://arcievals.com/plan/), compare **Selected tasks** with the full suite. Under the default ten-point rule, cutting 89 tasks to three reduces the maximum from 979 to 807 task runs but increases command launches from 11 to 269, including discovery. Enter launch costs to see which is cheaper. The run can stop early. Fix the subset before collecting fresh results. A verdict on three tasks cannot clear the whole suite.

Select [Switch](https://arcievals.com/switch/) to estimate costs from complete results. The OpenHands comparison lacks paired grades for 48 issues. In a separate [fictional support example](https://arcievals.com/compare/#experiment), both systems resolve 95.4% of requests. Their monthly costs differ by $98,000.

</details>

<details>
<summary>Get a recorded decision from two files with the CLI</summary>

With `agent-reliability-ci` installed, replace the filenames below with your own.

```sh
arci verdict-rule --tasks old.jsonl new.jsonl --out rule.yaml
arci verdict rule.yaml --baseline old.jsonl --candidate new.jsonl --json decision.json
```

Open `decision.json` in the viewer to inspect the rounds ARCI evaluated. In the [synthetic support record](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/compare/fixture/support/decision.json), the rule reached PASS after two rounds (178 pairs) with a ten-point margin. This descriptive PASS does not establish that the new model improved.

[CSV, JUnit XML and Inspect AI examples](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/verdict.md)

</details>

## Research

<details>
<summary>An experimental rule for agents that usually agree</summary>

Version 3.17.0 also carries an opt-in [shadow rule](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/low-disagreement-shadow.md) for agents that usually agree. It is research. Do not use it for live or release decisions. The confirmation study and an independent check on real agents have not been done. In the simulated screen that moved it forward, it decided correctly in 43.32% of campaigns across 24 settings, against 42.33% for a simpler rule. INCONCLUSIVE counts as not correct. With a two-point limit, a 1.5-point drop should PASS. In that case, on 200 tasks, it **trailed the simpler rule by about five points**. [All the numbers, losses included](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/results/low-disagreement-summary.md)

</details>

<details>
<summary>An experimental rule for losses close to your limit</summary>

The opt-in `--rule case-history` is made for a new version whose real loss may be close to your limit, a little above it or a little below it. It compares each task with its own earlier rounds. We played both rules many times on saved answers. When the real loss was 3 points away from the limit, this rule gave the right verdict in 94.5% of the runs and the default rule in 81.7%, both with up to 40 rounds ([all tables](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/bench/case_history/TABLES.md)). The rule was chosen with the help of the same answers. On other answers from the same study it was 91.1% against 71.0%, and on whole launches of another project, recorded after the rule was finished, [98.9% against 75.4%](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/bench/case_history/miro/TABLES.md). Most of those pairs are versions that do not follow each other. For the three real changes among them it was 97% against 92%. The launches hardly went up and down together, so it is still open what the rule does if real launches do that strongly, and ARCI does not recommend the rule yet. It needs at least 13 launches, and for big differences the default rule is quicker. One launch that failed completely hardly ever leads to a wrong verdict, but it can leave you without one. Rare outages, bad times that last for several launches and a slow drift can still lead to many wrong verdicts, with both rules. [When it helps, what it costs and an example](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md#case-history-rule)

</details>

<details>
<summary>A rule for launches with bad moments</summary>

The opt-in `--rule random-order` (Random Launch Order) needs ARCI 3.16.0 or later. A round has one launch of the old and one of the new version. If a service has a bad minute during one of them, many tasks fail at once, and that version looks worse than it is. With this rule, a random draw decides in each round which version runs first, and the rule uses that draw. Your tasks are not shuffled. So a wrong PASS and a wrong BLOCK each stay at 2.5% at most, even with such bad minutes, under two main conditions. The tasks must not influence each other, for example by using up a rate limit together. And the real loss has to stay on the same side of your limit in good and in bad minutes.

An outage in which everything fails can break the second condition. If it hits both launches of a round, it hides a real loss completely, with every rule. If it hits one of them, it hides half of the loss from this rule, so [a loss of up to twice your limit can get a wrong PASS](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md#if-the-service-was-down) if this happens in most rounds. Let your tests report an outage as an error and not as a fail. The draw does not help if a service fails that one of your two versions uses and the other one does not, for example because the change is a new model. Then a PASS or a BLOCK can be wrong.

The 2.5% has [a proof](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STATISTICS_RANDOM_ORDER.md). A computer (the program Lean) [has checked it](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/bench/random_order/lean/README.md), but no outside specialist has yet. [One live test](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/bench/random_order/live/README.md) with 14,880 fresh answers met all pass marks that we had fixed before. It had one model and one project, and we switched the good and bad moments ourselves. Four runs of the real command gave the right verdict. We also recorded 10 comparisons in which both sides were the same version, and a few made-up tasks always failed with the new one. Then we judged each of them with 2,000 newly drawn orders. With your limit exactly at the real loss, each wrong verdict came in less than 1% of these 20,000 comparisons. With the limit 10 points away, the right verdict came in 75.9%, and we had expected 83.5%. The rest mostly had no verdict after 40 rounds.

Choose this rule if one launch of a round can have a bad moment. If your launches are steady, other rules need fewer of them ([all tables](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/bench/random_order/TABLES.md)): the default rule for big losses, and the `case-history` rule above, which is still experimental, for losses close to your limit. For such a loss, `case-history` also gives a verdict more often. With just a handful of tasks, `case-history` finds a real loss more often than `random-order`. If your tasks influence each other, look at `--cluster round` below. The random-order rule needs 13 to 81 launches for a PASS or a BLOCK and takes at most 400 tasks. [Which rule to use, and an example](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md#which-rule-to-use)

</details>

<details>
<summary>A rule that runs single tasks</summary>

The opt-in `--rule random-cases` (Random Case Draw) is new in 3.17.0. The other rules run your whole set of tasks in every round. This one draws a single task at random and runs it once with the old and once with the new version. A coin decides which version goes first. Then ARCI looks if the evidence is enough, and if not, it draws again. It draws some tasks more often than others and corrects for that, so all tasks have the same weight. A wrong PASS and a wrong BLOCK each stay at 2.5% at most, even if a service has a bad moment during one of the two runs. For that, you fix the tasks and your limit before the start, every run gives a fresh answer and counts, and nobody picks the draw.

With pytest, your tests need no change. Any other command gets the name of the task in the environment variable `ARCI_CHANGE_CASE` and has to run that task alone. [An example to try, and how to do it with your command](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md#random-cases-rule)

Choose this rule if your runs are expensive or slow, each task can run alone, and you want to know about the average over all tasks. It saves most if most of your tasks always end the same way. We replayed recorded answers of another project with 106 tasks, and your limit would have been 3 points away from the real loss. The right verdict came in 93.9%, at the cost of 32.1 runs of the whole set. The default rule had 75.4% and 42.5, and `case-history` had 98.9% and 37.1 ([all tables](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/bench/random_cases/TABLES.md)).

Do not choose it if each task matters to you on its own. ARCI may never draw a task that broke, and then a PASS hides it. If a service that both versions use goes down, ARCI tries to notice that and stops, but [it does not see every outage](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md#if-a-service-fails-during-the-campaign). If a service fails that one of your two versions uses and the other one does not, a PASS or a BLOCK can be wrong.

The 2.5% has [a proof](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STATISTICS_RANDOM_CASES.md), and a computer (the program Lean) [has checked it](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/bench/random_cases/lean/README.md). No outside specialist has checked it yet. [One live test](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/bench/random_cases/live/README.md) ran with fresh answers of four models on three open-source projects. All 84 planned campaigns gave the right verdict. The test met all 5 marks that we had fixed before. In 294 extra campaigns so far, ARCI gave one wrong verdict, and no verdict in 22. This test is too small to show the 2.5%. What we know about how often the rule decides near your limit comes mostly from replays.

</details>

## Advanced options

<details>
<summary>Stronger checks, budgets and the interval rule</summary>

Stronger gates (3.5 and later):

- `--floor 0.8` makes PASS require evidence that the new version’s mean pass rate exceeds 80% as well as meeting the loss margin.
- `--critical TASK_ID` adds a statistical veto. With one critical task, zero critical margin and no floor, even a loss every round needs 13 rounds to trigger that veto. The suite can PASS sooner.
- `--cluster round` allows tasks in the same round to fail together, at the price of 79 independent rounds for an all-ties PASS at a 10-point margin with no floor.
- `--judge-check RUN1 RUN2 RUN3` (3.7.0 and later) starts no campaign unless `arci check-judge`, with its default settings, answers PASS on the label files you give it: repeated grades of the same frozen outputs. A flaky judge can manufacture both losses and wins. [Judge check](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-judge.md)
- `--max-launches` or `--max-minutes` budget whole rounds. For Claude plugin eval, `--max-cost-usd` checks observed spend before starting another round. The final round can take spend over budget. Since 3.14.0, `--pause-after N` pauses a comparison and `--resume DIR` goes on with it, [with the same error bound](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md#pause-and-continue-a-campaign). [Thresholds and budgets](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md)

Opt-in, and never the default:

- `--rule interval --max-rounds K` (3.8.0 and later) prints a 95% interval for the mean loss and decides with two margins: block above 2 points, pass below 5 by default.
  In an earlier study it missed the bar fixed for it in advance. In fresh reruns of four setups, one setup went over the 2.5% bound: its two shares of wrong statements were 4.0% and 2.5% with four runs per side, and 6.0% and 7.0% with two. It was picked out after the count, so this is a hint and not a finding. In the [Gate-2 study](https://github.com/ajaysurya1221/agent-reliability-ci/blob/9b4f9a0/plan/exec/v2/study/RESULT-gate-2.md), on fresh reruns of hosted models from two providers, 0 of 400 five-round campaigns drawn from the same 32 rounds made a wrong statement about an unchanged agent at 96 tasks, and 0 of 400 at 500 tasks. The bound is 2.5% on each side. A clean count like this does not show much by itself. Nothing is claimed for other models, suites or days. On small suites a 5-point loss mostly ends INCONCLUSIVE. [What the evidence allows](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md#what-the-evidence-allows)

</details>

## Learn more

[Verify the evidence](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/EVIDENCE.md) · Reproduction steps, assumptions, limitations and automated checks.

- [Full reference](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/REFERENCE.md): the details left out here, including controlled trials with `arci run`, the gate and its GitHub Action, LangChain agents, the log reader's limits, verdicts and exit codes, and development.
- [Recipes](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md) · [Statistics](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STATISTICS_OUTCOMES.md) · [Studies](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/STUDIES.md) · [Neighbouring tools](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/NEIGHBOURS.md) · [Changelog](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/CHANGELOG.md)
- `arci check-attacks` (attack success on a fixed case list) stays available and tested, but it is frozen: no new features or studies. [Recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-attacks.md)

## Community

Maintained by [Ajay Surya Senthilrajan](https://github.com/ajaysurya1221). [See the engineering behind ARCI](https://github.com/ajaysurya1221/ajaysurya1221/blob/main/showcase/EVIDENCE.md). If ARCI helps you, you can [buy me a coffee](https://buymeacoffee.com/ajaysuryasenthilrajan).

[Report an issue or share a run](https://github.com/ajaysurya1221/agent-reliability-ci/issues). For a reproducible example, include the ARCI version and a small, anonymized input. Keep credentials and private logs out of public issues.

[Contributing](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/CONTRIBUTING.md) · [Code of conduct](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/CODE_OF_CONDUCT.md) · [Security](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/SECURITY.md) · [Cite ARCI](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/CITATION.cff) · [Apache-2.0](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/LICENSE)

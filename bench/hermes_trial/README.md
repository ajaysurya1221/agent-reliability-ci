# A trial on a real change: hermes-agent's shorter tool descriptions

This trial asks one question about a change that another project has already merged: does the
agent still do its tasks as often as before? The change is not ours, and it was not made to suit
ARCI.

**Result of 2026-12-26: PASS with Claude Haiku 5.5 and PASS with Claude Sonnet 5.6.** On these 17
tasks, neither model does worse with the shorter descriptions by more than 5 points. These tasks are
easy for both models, so this says little about hard ones. [The numbers](#the-real-runs)

## The change

[hermes-agent](https://github.com/NousResearch/hermes-agent) is an open agent in Python. On
2026-11-10 it shortened the descriptions of six of its main tools, so that each rule stands there
once and not two or three times. That saves about 570 tokens in every call to the model.

| | Commit | |
|---|---|---|
| Old | `2b7a6ceca58d82f998fc9d2e5bcbaa7c7f5d60af` | the commit before the change |
| New | `c432013cca2e010f1ce6c231f97e6766d9917df8` | the change, four commits |

The authors compared both versions on 17 tasks, with Claude Fable 5.2 and with Qwen3.8 27B. Both
versions got the same number of tasks right: 57 of 57 with the first model, and 151 of 153 with the
second. They [write](https://github.com/NousResearch/hermes-agent/pull/152474) that both versions
are at or near the ceiling, "so the claim is **no regression in task success**, not 'the dedupe is
safe'". Two things are still open:

- **How large a loss could these runs have missed?** We gave their 153 published pairs of the second
  model to ARCI. With a margin of 10 points it says PASS after 5 of the 9 rounds. With 5 points, 9
  rounds are too few to say anything. This only describes their results, because the rule was chosen
  after the runs.
- **The merged version differs a little from the tested one.** The runs had seven shorter
  descriptions. The seventh, of the tool `memory`, was taken back before the merge, because the
  small model made some refused calls with it. Only the five tasks about memory and skills offer
  that tool. In the other 12, the tested descriptions are as long as the merged ones, down to the
  character. The authors report no side effect of the six that were merged.

## The test

hermes-agent brings its own test for this, in
[`evals/schema_dedupe`](https://github.com/NousResearch/hermes-agent/tree/c432013cca2e010f1ce6c231f97e6766d9917df8/evals/schema_dedupe).
Each task starts a real agent in a temporary folder and lets it work with its real tools. Only the
tool that connects accounts is a stand-in. The grade comes from what the agent did: its memory, its
files, its calls and its answer. No model judges.

| | |
|---|---|
| Tasks | all 17, with the new version's files for both sides. Half a point there is a fail here |
| Margin | 5 percentage points (`1/20`) |
| Rounds | at most 20 |
| Tasks to run | at most 697: 41 launches of 17, and the first one only lists the tasks |
| Verdict | PASS: the mean loss is below 5 points. BLOCK: it is above. INCONCLUSIVE: 20 rounds do not tell |
| Wrong verdicts | a wrong PASS and a wrong BLOCK each have a chance of at most 2.5%, if every answer is a new one and the model stays the same. See [when the bound applies](../../docs/recipes/check-change.md#when-the-error-bound-applies) |

`arci plan change --tasks 17 --max-rounds 20 --margin 1/20 --baseline-rate 0.99 --candidate-rate 0.99`
gives the first of these rows. The chances hold if the two versions pass and fail independently of
each other:

| Old does the task | New | PASS | BLOCK | INCONCLUSIVE | Launches on average |
|---:|---:|---:|---:|---:|---:|
| 99% | 99% | 99% | <1% | 1% | 24.1 |
| 98% | 98% | 91% | <1% | 9% | 26.9 |
| 95% | 95% | 59% | <1% | 41% | 32.3 |
| 98% | 95% | 10% | <1% | 90% | 39.9 |
| 98% | 90% | <1% | 18% | 82% | 38.9 |
| 98% | 85% | <1% | 92% | 8% | 23.9 |
| 98% | 80% | <1% | >99% | <1% | 14.2 |

## The practice run

This needs git, curl and [uv](https://docs.astral.sh/uv/), on Linux. It runs hermes-agent's code
with the rights of your account. In the folder of this repository:

```sh
uv sync --frozen
bench/hermes_trial/setup.sh ~/hermes-work
.venv/bin/python -m bench.hermes_trial.practice --work ~/hermes-work --out ~/hermes-practice
```

It takes about 20 minutes on four cores, because each task starts a real agent. If the setup
breaks off, delete `~/hermes-work` before you try again.

[The workflow](../../.github/workflows/hermes-trial.yml) does the same in GitHub Actions when these
files change. This part needs no key and calls no model provider.

`fake_model.py` answers on this machine in place of a provider. It knows the tool calls that solve
each task and makes them with a chance that we set for each version. So we know which verdict is
right:

| Run | Tasks right, old | Tasks right, new | Verdict | Launches |
|---|---:|---:|---|---:|
| No loss | 99% | 99% | PASS | 31 |
| A loss | 99% | 60% | BLOCK | 7 |
| The account runs out in round 1 | 99% | 99% | ERROR, no verdict | 2 |

The run also fails unless each version sends its own tool descriptions, every task runs once in each
launch, and every task that the fake model solves gets the grade for it.

One thing came out of it before any money was spent. If the provider refuses a call in the middle of
a task, hermes-agent stops there, and its test counts the task as done wrong, with no error. The
results do not show the difference. So `relay.py` stands between the two, and the trial keeps two
things apart:

- **The provider did not answer.** The relay asks again for up to ten minutes, also when a
  connection stays silent for almost five. A task that still got no answer is an error, and so is
  one that ran out of its 30 minutes after waiting more than five of them for nothing. ARCI allows
  four errors in the whole run, and each one counts against PASS and against BLOCK. A launch with
  five ends the run in ERROR. A refusal because of the key or the credit ends it at once.
- **The model answered, but with nothing that helps.** An empty answer, a broken tool call or
  endless text is a wrong answer. It is not asked again. hermes-agent sets no longest answer at
  first, and a longer one after each answer that was cut off. The relay allows at most 16,000 tokens
  in one call, with everything the model thinks, for both versions alike.

## The real runs

Both ran on 2026-12-26 and ended by themselves, because ARCI stops at the first round that settles
the answer:

| | Claude Haiku 5.5 | Claude Sonnet 5.6 |
|---|---:|---:|
| **Verdict** | **PASS after round 8** | **PASS after round 10** |
| Old version, tasks done right | 134 of 136 | 170 of 170 |
| New version, tasks done right | 136 of 136 | 170 of 170 |
| Tasks without a grade | 0 | 0 |
| Input tokens per call, old and new | 8,028 and 7,703 | 7,738 and 7,427 |
| Calls to the model | 815 | 846 |
| Launches | 17 | 21 |
| Cost | $0.73 | $13.89 |

- **What PASS says.** With this model, the mean loss over these 17 tasks is below 5 points. In each
  run, the chance of a wrong PASS is at most 2.5%.
- **The two misses.** Both are in the task `conn_switch_account`, with the old version. The user asks
  the agent to switch to the right Google account and does not say which one that is. Twice the agent
  asked first. The test wants it to start the switch at once. With the new version it did so in all
  8 rounds, but two misses are too few to say that the new version is better.
- **The tasks are easy for these models.** Sonnet did every one of them right, 340 times. So the
  tasks could show large damage, but not a loss that only appears in harder work.
- **What was saved.** A call had 4% fewer input tokens. The authors' 570 tokens are for all six
  tools together, and each of these tasks offers two or three of them.

The grades are in [`results/`](results/). ARCI gives the same verdict from them:

```sh
cd bench/hermes_trial/results
arci verdict rule.yaml --baseline haiku-5.5/old.csv --candidate haiku-5.5/new.csv
arci verdict rule.yaml --baseline sonnet-5.6/old.csv --candidate sonnet-5.6/new.csv
```

### The plan

[This plan](https://github.com/ajaysurya1221/agent-reliability-ci/blob/e266c1ace47f20beeda74d2bd30602a9eb4450f2/bench/hermes_trial/README.md#the-real-runs)
was public before the first call, and no rule changed after it:

1. Claude Haiku 5.5 (`claude-haiku-5-5`). A small model is the harder test: Fable 5.2 did all 17
   tasks with either version, so it can hardly tell them apart.
2. Claude Sonnet 5.6 (`claude-sonnet-5-6`), whatever the first run says.

Both use the margin and the rounds above, and both results are reported, whatever they say. The 2.5%
hold for each run by itself. A run that ended in ERROR for a reason that has nothing to do with the
two versions, such as an outage, could be repeated and would be reported too. There was none. Looks
at one task, to see the price, are not part of either run. There was one before each run. Together
they cost 3 cents.

Both ran on a cloud machine with four cores, as a user of their own without internet access. A small
program outside that user's reach held the key and passed the calls on to Anthropic's endpoint in
the OpenAI format. So the records name `127.0.0.1` as the address. Six tasks ran at a time
(`TASKS_AT_ONCE=6`). This program would have refused every call once both runs together had cost
$135, and such a run would have had no verdict.

**The cost.** This was the estimate before the runs. In the authors' runs a task took on average
17,000 to 27,000 input tokens and 300 to 1,100 output tokens. The largest single one took almost
600,000. At the prices of 2026-12-26 and with these averages, all 697 tasks cost:

| Model | Input and output, per million tokens | At most 697 tasks |
|---|---:|---:|
| Claude Haiku 5.5 | $0.10 and $0.50 | about $1 to $3 |
| Claude Sonnet 5.6 | $2 and $10 | about $26 to $57 |

The upper numbers allow for 30% more tokens than the authors had. It is an estimate and not a limit:
one task can take many calls, and Haiku costs five times as much in a call with more than 100,000
input tokens. The authors paid less per token than the list price, because most of
their input was read from the provider's cache. Behind `relay.py` hermes-agent does not ask for
that, and Anthropic's endpoint in the OpenAI format does not offer it.

### In GitHub Actions

[The workflow](../../.github/workflows/hermes-trial.yml) can do this too, but only if someone with
write access starts it by hand. It needs the repository secret `HERMES_TRIAL_KEY`, a key for the
Claude API. First choose "one task" to see the price, then "comparison".

**The model runs shell commands on the machine, with the rights of the account.** It is not given
the key, but it could look it up. So use a key that is only for this trial, with a spending limit,
and delete it afterwards.

### On a machine of your own

Use one that you can lose and that holds no other secret, such as a fresh virtual machine.
hermes-agent's test moves the home folder, but it does not lock the agent in. First look at one
task:

```sh
export LLM_URL=https://api.anthropic.com/v1 LLM_MODEL=claude-haiku-5-5 LLM_API_KEY=...
PATH="$PWD/.venv/bin:$PATH" bench/hermes_trial/compare.sh ~/hermes-work
```

`LLM_URL` is any endpoint that speaks the OpenAI chat format, up to `/v1`. The first line of the
output has the tokens of this task and the name of the model that answered. If a gateway sits in
between, turn off its response cache. It would send the answers of round 1 again, and a wrong
verdict would be far more likely than 2.5%. A provider's discount for repeated input is not such a
cache.

Then the comparison is the same script that the practice run uses. Start it inside `tmux` or
something like it, because a lost connection ends the run:

```sh
PATH="$PWD/.venv/bin:$PATH" bench/hermes_trial/compare.sh ~/hermes-work ~/hermes-run
```

For another margin, change `--margin` in `compare.sh` before the first call, not after. With 20
rounds ARCI refuses 2 points, and 3 points often stay INCONCLUSIVE.

### Reading the records

The first line of each `.stdout` file says which model answered and how many tokens that launch
took. The lines after it say what the agent did in each task. After an ERROR, the last line of the
`.stderr` file of the last launch has the reason. If that file is empty, too many tasks got no
answer: look for `"outcome": "error"` in the `.stdout` files. A run that ended or was stopped cannot
go on, and its calls are lost.

`failed_calls` in the first line should be close to 0. Some servers for local models answer with
status 500 if the model writes a broken tool call. The relay takes that for a server that is down
and asks again, which would hide the mistake.

## What it cannot tell

- PASS means a mean loss of less than 5 points over these 17 tasks with that model. It does not mean
  "no loss", and it says nothing about other models.
- Two of the six tools with new descriptions, `browser_exec` and `execute_code`, are not offered to
  the agent in any of these tasks. Each task offers two or three of the other four, as in the
  authors' own runs, so no task shows the agent the whole change at once.
- Four of the 17 tasks are about the tool `memory`, whose description did not change in the end. So
  a loss in the other 13 tasks looks smaller in the mean than it is: 6.5 points there are 5 here.
- It grades whether the task is done, and not how many calls that took.
- The relay runs on the same machine, so hermes-agent takes the endpoint for a local one. It then
  waits longer for an answer, for example. That is the same for both versions.
- Two versions that both fail most tasks would get PASS, so look at how many each did right. The run
  only ends in ERROR if the old version does fewer than 4 of 17 right in one launch.

hermes-agent is under the MIT license. `setup.sh` fetches it from its own repository, and none of
its files are copied here except the few words that `fake_model.py` uses to tell the versions and
the tasks apart.

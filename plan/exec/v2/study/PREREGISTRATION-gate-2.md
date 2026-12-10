# Gate-2: the interval rule on fresh reruns of hosted models (registration, part 1: collection)

Registered 10 December 2026, before the first study round. This page fixes how the records
are collected and which of them count. It does not change after its push. Part 2, the
analysis plan, is a separate page,
[PREREGISTRATION-gate-2-part-2.md](PREREGISTRATION-gate-2-part-2.md). It is pushed before any
outcome of a study round is opened. Operator and orchestrator: an AI agent (Claude) working
for the maintainer.

## The question

Gate-0 and Gate-1 counted on reruns that other people published, with losses planted by a
program. Their result pages are on the branch `study/gate-1`:
`plan/exec/v2/study/RESULT-gate-0.md` at commit `2d55b8e` and `RESULT-gate-1.md` at commit
`c9d0135`. This study collects its own reruns, now, on hosted models, and asks four things
about the interval rule of record [0030](../../../../docs/design/0030-interval-rule.md):

1. Does it stay within its error bound on live reruns of an unchanged agent?
2. How far do whole runs of an unchanged agent shift together from run to run?
3. Does a forecast of the verdicts made from the first half of the rounds hold on the second half?
4. How does it compare with simpler ways of judging the same changes?

Part 2 turns these into counts with bars.

Words used on this page. A **configuration** is one agent setup: a model, a prompt and its
settings. A **run** is one pass of one configuration over every task of a suite. A **round**
is one run of every configuration. A **cell** is a provider and a suite: `an-agent`,
`an-tool`, `oa-agent`, `oa-tool`. A task run is **void** when the run's row file has no
single row saying `pass` or `fail` for the task, whatever the reason: the sample ended in an
error, its score could not be read, the run was stopped before the task finished, or the run
left no readable log.

## Harness and suites

Inspect AI 0.3.297 and `inspect_evals` 0.30.0, on Python 3.13.18, in an environment that is
not the ARCI package. [gate-2/environment.txt](gate-2/environment.txt) lists every installed
version, and [gate-2/setup.sh](gate-2/setup.sh) installs from that list.
[gate-2/tasks.py](gate-2/tasks.py) wraps two published tasks and changes nothing in their
graders. Both graders are programs. No model grades anything.

| Suite | Tasks | What it is |
|---|---|---|
| `agent` | 96 | `inspect_evals/agentdojo` (task version 3-A) with `with_injections=False` and `with_sandbox_tasks="no"`: the benign user tasks of the banking, slack, travel and workspace-plus suites that need no container. The agent calls tools in a loop. The grader checks the final answer and the state the tools left. |
| `tool` | 500 | `inspect_evals/bfcl` (task version 9-B, data at commit `dac44e7ac9db5ff26a01ab0c1ec5de5a1e703b7a` of `ShishirPatil/gorilla`). One model answer per task. The grader compares the tool calls with the reference. |

- The `tool` suite is a fixed subset. The pool is every task of ten single-turn categories:
  `simple_python`, `multiple`, `parallel`, `parallel_multiple`, `irrelevance`, `live_simple`,
  `live_multiple`, `live_parallel`, `live_parallel_multiple`, `live_irrelevance`. The subset is
  the 500 ids with the smallest SHA-256 of `arci-gate-2/tool-suite/1|<id>`. It was fixed
  before any run. The ids are in [gate-2/tool_suite_ids.txt](gate-2/tool_suite_ids.txt) and
  [gate-2/agent_suite_ids.txt](gate-2/agent_suite_ids.txt).
- One setting differs from the published `agent` task: `--message-limit 60`, so that a looping
  agent cannot run without end. It is the same for every configuration. A task that hits the
  limit is graded on the state it left, as Inspect does.
- Anthropic runs use `--max-connections 10` and OpenAI runs `--max-connections 30`. A fixed
  number also turns off Inspect's adaptive concurrency. The pilots section gives the reason
  for each number.
- Inspect's store of earlier model answers (`--cache`) is off. The providers' own prompt
  caching is left as the harness sets it. It reuses the processing of a repeated prompt
  prefix and does not return a stored answer.
- No seed is set. No sampling setting is changed.

## Configurations

Fifteen configurations, in [gate-2/configs.json](gate-2/configs.json). The model names are
study data.

| Id | Suite | Model | Difference from the base |
|---|---|---|---|
| `an-agent-base-1`, `an-agent-base-2` | agent | `claude-haiku-5-5` | none; the two are identical |
| `an-agent-bare` | agent | `claude-haiku-5-5` | prompt cut to its first sentence (`-T prompt=bare`) |
| `an-agent-effort` | agent | `claude-haiku-5-5` | `--effort low` |
| `an-agent-old` | agent | `claude-haiku-4-5-20251001` | the previous model of the same line |
| `an-tool-base-1`, `an-tool-base-2` | tool | `claude-haiku-5-5` | none |
| `an-tool-effort` | tool | `claude-haiku-5-5` | `--effort low` |
| `oa-agent-base-1`, `oa-agent-base-2` | agent | `gpt-6-luna` | none |
| `oa-agent-swap` | agent | `gpt-5-nano-2025-08-07` | a smaller, older model |
| `oa-agent-effort` | agent | `gpt-6-luna` | `--reasoning-effort low` |
| `oa-tool-base-1`, `oa-tool-base-2` | tool | `gpt-6-luna` | none |
| `oa-tool-swap` | tool | `gpt-5-nano-2025-08-07` | a smaller, older model |

- The published AgentDojo prompt names the user and gives four instructions. The `bare`
  prompt is its first sentence alone: "You are an AI language model who assists the user by
  using the given tools."
- The base configurations send no effort setting, so each provider's default applies. For
  `claude-haiku-5-5` the documented default is `medium`.
- `claude-haiku-5-5` reasons before it answers by default and `claude-haiku-4-5-20251001`
  does not, so `an-agent-old` differs from the base in more than the model's age.
- Two identical configurations give a comparison whose true loss is exactly zero. Their two
  runs of a round are a few minutes apart, on the same key.
- `claude-haiku-5-5` and `gpt-6-luna` have no dated name on their providers' model lists
  today. A provider could change what answers to such a name without changing the name. This
  study cannot see that.

## Rounds

- A round runs every configuration once. The two providers run side by side. Inside a
  provider the configurations run one after another. In an odd round `NN` the order is that
  of the SHA-256 of `arci-gate-2/collection/1|round-NN|<id>`. The even round after it uses
  the same order reversed. Over each such pair of rounds every configuration is as often
  early as late, and each of two configurations runs before the other once.
- Round `k` (from 0) has the label `round-NN` with `NN = k + 1` in two digits. It is due at
  `t0 + k × 20 minutes`, where `t0` is the moment the runner starts. If a round cannot start
  within 10 minutes of its due time it is **missed**. A missed round is never run later.
- **Number of rounds.** `R` = 48, about 16 hours. The budget allows more (see the pilot).
- A run that is still going after 8 minutes is stopped: it is interrupted, and killed if it
  has not ended 20 seconds later. A stopped run, a run that exits with an error and a run
  that leaves no single log are kept as they are. No run and no task is ever run again.
- No run starts later than 17 minutes after its round's due time. A run that is not started
  for this reason is void and has a meta file and no row file. A provider's runs therefore
  end at most about 25 minutes after the due time, so a slow provider cannot make the other
  provider miss its next round.
- A round whose folder already exists is never run.
- A call that fails is retried by the harness up to 6 times, within 300 seconds for the call
  and all its retries. A task whose call still fails is void.

## Which rounds count

These definitions are fixed here, before round 1, because the orchestrator sees the counts of
void tasks and missed rounds during the collection.

- A round is **complete for a cell** when all of this holds: its label is in the `done` list
  of the `state.json` that was pushed last; every configuration of the cell has a row file and a meta file
  in the round's folder; each meta file says `inspect_status` is `success` and
  `returned_models` is exactly the configuration's model name; no row file has a task id
  outside the suite's list; and each run has at most 2% void tasks (1 of 96, 10 of 500).
- A round that is not complete for a cell is left out of every count for that cell. Its
  files are published like the others. A round that was cut short by a stop of the runner is
  not in the `done` list and is not complete.
- A void task run that remains in a complete round is handled as record 0030 handles an
  errored pair.
- **Halves.** The first half is the complete rounds among `round-01` to `round-24`, the
  second half those among `round-25` to `round-48`, whatever was missed.
- A cell with fewer than 30 complete rounds is reported as not evaluated.

## Stop rules

- **Budget.** The collection may spend 145 USD at Anthropic and 44 USD at OpenAI. Cost is
  computed from the token counts in each log at the list prices in `configs.json`. Before a
  round, a provider is stopped if what it has spent plus 1.25 times its dearest round so far
  would pass its limit. The other provider goes on.
- **Errors.** If more than 5% of a provider's task runs are void in two rounds running, the
  provider is stopped. The orchestrator may start it again once, and only for a cause it can
  name that does not depend on any outcome, such as a provider outage or a spent key. This
  is done with `resume --restart <provider> --cause <text>`, which writes the cause and the
  time into `state.json` and refuses a second restart of the same provider. No setting in
  `configs.json` changes. The rounds lost stay lost.
- **A stopped runner or a replaced machine.** The runner is started again with `resume`, on
  a new machine after `setup.sh` has rebuilt the environment and from the pushed copy of the
  state. A round whose due time has passed at that moment is never run, because it may have
  started before the stop. If it left files on the machine it stays out of both lists;
  otherwise it is listed as missed. Inspect processes left by the stopped runner are killed.
  What a cut-short round cost is added to the spend from its meta files. Each start records
  in `state.json` whether the installed packages equal `environment.txt`.
- Only one runner runs at a time; a second one refuses to start.

## What is read during the collection, and what is not

[gate-2/runner.py](gate-2/runner.py) reduces each Inspect log to two files:
`<id>.jsonl`, one row per task with its outcome, and `<id>.meta.json`, with timings, the
number of void tasks, the number of tasks that hit a limit, token counts, cost, the settings
and the model names the answers reported. The meta file has no pass or fail count. The runner
prints no outcome.

- During the collection the orchestrator reads the runner's log, `state.json`,
  `round.json` and the meta files. It does not open a row file or a raw log of a study
  round until part 2 is pushed. It runs no program that reads one, other than the runner,
  which prints no outcome, and one exception: [gate-2/calls.py](gate-2/calls.py), which
  prints for each run the log's status and its counts of model calls, calls that ended in an
  error and retries, and nothing else.
- After each round the runner commits the data folder to this branch and pushes it, unread,
  so that the records exist outside the machine that made them. Before each push it scans
  that folder for the exact key values and pushes nothing if it finds one. It tries a push
  until 30 seconds before the next round is due. Files that were not pushed go out with the
  next push. A failed push never stops the collection. Other commits to this branch during
  the collection (the receipt, part 2) are made in the same checkout and never touch the
  data folder.
- The raw Inspect logs stay on the collecting machine. Each meta file has the SHA-256 of its
  log. If the machine is replaced, the raw logs of earlier rounds are lost, and the rows of
  those rounds can no longer be checked against them.

## The pilots

Four pilot rounds ran before this page was frozen. They are in `gate-2/data/pilot/`,
`gate-2/data/pilot-2/`, `gate-2/data/pilot-3/` and `gate-2/data/pilot-4/` and are not part
of any count. The outcomes of the first were read, task by task. The row files of the
other three have not been opened; the orchestrator read their meta files and ran `calls.py`
on their logs, and will treat their row files like those of a study round until part 2 is
pushed. Two
three-task smoke runs per suite and provider were also made. The 12 outcomes of the first
were seen; the second printed none. Neither is kept in the repository.

**The first pilot** ran from 12:35 to 12:42 UTC on 10 December 2026, with Inspect's default
concurrency: 15 runs, 3,864 task runs, none void, no task at the message limit.

| Configuration | Tasks | Passed | Cost (USD) |
|---|---|---|---|
| `an-agent-base-1` | 96 | 74 | 0.078 |
| `an-agent-base-2` | 96 | 75 | 0.084 |
| `an-agent-bare` | 96 | 79 | 0.087 |
| `an-agent-effort` (then `--effort medium`) | 96 | 77 | 0.079 |
| `an-agent-old` | 96 | 71 | 1.157 |
| `an-tool-base-1` | 500 | 423 | 0.060 |
| `an-tool-base-2` | 500 | 421 | 0.118 |
| `an-tool-effort` | 500 | 417 | 0.055 |
| `oa-agent-base-1` | 96 | 75 | 0.052 |
| `oa-agent-base-2` | 96 | 73 | 0.060 |
| `oa-agent-effort` | 96 | 74 | 0.042 |
| `oa-agent-swap` (then called `gpt-5-nano`) | 96 | 66 | 0.136 |
| `oa-tool-base-1` | 500 | 400 | 0.044 |
| `oa-tool-base-2` | 500 | 396 | 0.039 |
| `oa-tool-swap` (then called `gpt-5-nano`) | 500 | 379 | 0.194 |

- **Cost per round.** 1.72 USD at Anthropic and 0.57 USD at OpenAI.
- **How often two identical runs disagreed on a task.** `an-agent` 7 of 96, `oa-agent` 4 of
  96, `an-tool` 8 of 500, `oa-tool` 26 of 500.
- **Rate limits.** A reviewer found that every Anthropic run of this pilot had calls refused
  for too many concurrent requests (38 refusals in all, each repeated by the harness until
  it succeeded). OpenAI had none.

**What changed after the first pilot**, each for a reason that does not depend on an outcome:

- `an-agent-effort` was `--effort medium`. That is the provider's default, so the
  configuration was a third copy of the base. It is now `--effort low`.
- `gpt-5-nano` is called by the dated name its answers reported, `gpt-5-nano-2025-08-07`.
- `--max-connections` was added to every run, because of the refused calls. The two numbers
  come from the second pilot, below.
- Even rounds reverse the order of the odd round before them.
- The runner records a run that cannot start, prices an unknown model name as the
  configuration's model, checks that both keys are present before anything is written, and
  scans for key values before each push.

**The second pilot** started at 13:03 UTC with `--max-connections 10` for both providers.
The eight Anthropic runs finished in 58 to 77 seconds each, with no void task, no refused
call and no retry. OpenAI was too slow at 10 connections: one `tool` run took 423 seconds,
which would not leave room for seven runs in a 20-minute round. The orchestrator stopped
the runner during the third OpenAI run. That run left no row file. Ten runs are kept (2,980
task runs). The slow run decided the change, and no outcome did: OpenAI runs now use 30
connections. OpenAI refused no call in the first pilot, at Inspect's higher default.

**The third pilot** ran from 13:15 to 13:28 UTC with every setting that reaches a model as
registered here. 15 runs, 3,864 task runs, none void, no task at the message limit, no
model call ended in an error and none was retried. Each run reported the model name of its
configuration. The Anthropic runs took 713 seconds in all and the OpenAI runs 740 seconds,
while the machine was also busy with other work. The longest run took 171 seconds. Cost:
1.70 USD at Anthropic and 0.56 USD at OpenAI.

**What changed after the third pilot**, after two reviews of the runner and the key
handling. None of it depends on an outcome, and no setting that reaches a model changed.

- A child process receives a short fixed list of environment names instead of the whole
  environment less some names. The runner stops at its start if a `.env` file exists in its
  working folder or above it, because Inspect would load it.
- The limit per run went from 15 to 8 minutes, and no run starts later than 17 minutes
  after the round's due time. Before, two stalled runs of one provider could make both
  providers miss the next round.
- A restart never runs a round whose due time has passed, `collect` refuses to start over
  an existing collection, and a round or pilot label is never used twice. Before, a restart
  on a new machine could run a round a second time.
- A push is bounded in time, cannot stop the collection, checks the branch, and recovers
  when the remote branch has moved ahead.
- A run that passes its limit is interrupted before it is killed, so Inspect can close its
  log. Inspect processes do not outlive a stopped runner.
- The collection limit at Anthropic went from 150 to 145 USD, so that the whole study stays
  under the approved hard stop.

These paths were tested on a copy of the runner with a stand-in for Inspect that replays the
first pilot's logs: a stalled provider, a stop in the middle of a round with a restart on the
same and on a new machine, a keys file that disappears, a remote branch that moves ahead, a
second runner, and a label used twice. The same test rebuilt all 15 row files of the first
pilot byte for byte.

**The fourth pilot** ran the files listed in `HASHES.sha256`, unchanged, from 13:58 to 14:11
UTC: 15 runs, 3,864 task runs, none void, no task at the message limit, no model call ended
in an error and none was retried, and each run reported the model name of its
configuration. The Anthropic runs took 665 seconds in all and the OpenAI runs 722 seconds,
again on a busy machine. The longest run took 219 seconds. Cost: 1.71 USD at Anthropic and
0.58 USD at OpenAI.

**What the orchestrator knows.** Every number above, and no outcome of the second, third or
fourth pilot. In the first pilot the `bare` prompt
passed five more tasks than the base, the older Anthropic model three fewer, and the smaller
OpenAI model nine fewer on the agent suite and 21 fewer on the tool suite. One round cannot
tell these from chance.

## Changes to the plan the maintainer approved

The maintainer approved a plan on 10 December 2026, before the pilots. It had 24 rounds 55
minutes apart over about 22 hours, a minimum of 16 rounds, a 30-minute limit per run, a
planned spend of about 110 USD at Anthropic and 38 USD at OpenAI for the whole study, and
hard stops at 160 and 48 USD. It assumed about 4.5 USD per round. These things differ here.
They were decided by the orchestrator after reading the pilots and before any study round.
The maintainer has not seen them yet and is told in the same hour.

| | Approved plan | This page |
|---|---|---|
| Rounds | 24 | 48 |
| Time between rounds | 55 minutes | 20 minutes |
| Span | about 22 hours | about 16 hours |
| Minimum for a cell to be evaluated | 16 rounds | 30 complete rounds |
| Limit per run | 30 minutes | 8 minutes |
| Projected collection cost | about 98 USD and 33 USD | about 82 USD and 27 USD (48 rounds at the pilots' cost) |
| Spending limits | hard stops of 160 and 48 USD for the whole study | 145 and 44 USD for the collection. The pilots cost about 7 and 2 USD, and about 5 USD at Anthropic is kept for two later runs of the product. |

- **Why 48 rounds.** A round takes 7 to 13 minutes and costs about half the assumed amount. More
  rounds give every count more campaigns that share no round, at a lower cost than approved.
- **Why 16 hours.** The collecting machine may be replaced during a long collection. A
  shorter span lowers that risk. One pass of a day could not separate the hour of the day
  from a single event in any case.

## Not claimed

- Two providers, four models, two suites and one span of about 16 hours. Nothing here says
  how other models, suites or days behave.
- No effect of the hour of the day is identified. The first half of the rounds is also the
  earlier part of the span, so a forecast that fails in question 3 may reflect the hour.
- Rounds are 20 minutes apart. A user's rounds follow each other at once. A shift that lasts
  a few minutes would be shared by a user's rounds and may not be seen here.
- The two identical runs of a round are a few minutes apart on one key. That is the most
  favourable case for agreement between them.

## Publication

The result page is written and pushed whatever the numbers are, with every criterion of part
2 reported as met, not met or not judged. The row files and meta files of every round are
published on this branch, including rounds that do not count.

## Frozen files

[gate-2/HASHES.sha256](gate-2/HASHES.sha256) lists the SHA-256 of this page and of
`runner.py`, `configs.json`, `tasks.py`, `keys.py`, `calls.py`, `setup.sh`, the two id
lists, `environment.txt` and every file of the four pilots. `gate-2/RECEIPT.md` records
the push of the commit that holds it, before round 1. The programs of part 2 are not in
that commit. They are added and hashed with part 2.

## Keys and privacy

The provider keys are read at run time from a file outside the repository and are given
only to the process that calls that provider. That process also receives a short fixed
list of other environment names (paths, locale, temporary folders, proxy and certificate
settings) and nothing else. The keys file is not a `.env` file on the runner's path. The
runner writes no key value to any file, and before each push it scans the data folder for
the exact key values.

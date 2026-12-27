# Twenty-one real changes: is ARCI's answer right?

ARCI compares two versions of an AI agent. Both get the same cases, round after round, until the answer
is clear. You say how large a loss you accept. That is the margin, here 5 points: from 80% right answers
down to 75%, for example.

| Verdict | It says |
|---|---|
| PASS | The new version loses less than the margin. |
| BLOCK | It loses more than the margin. |
| INCONCLUSIVE | The planned rounds were not enough to tell. |
| ERROR | The run broke off, so there is no verdict. |

The two earlier trials, on [hermes-agent](../hermes_trial/README.md) and on
[decafclaw](../decafclaw_trial/README.md), ended in PASS. Nobody could check that answer, because nobody
knew how large the loss really was.

So this study takes 21 changes that decafclaw made to the main text of its system prompt. Each one goes
to `arci check-change --against`. Then both versions answer every case 30 more times, whatever ARCI
said, and that shows how large the loss is. Now each of these verdicts can be checked.

On top of that, 13 of the changes go through the same test with a model of another provider. Four times
only the model changes. And another model grades the answers of the 30 extra rounds, to see whether
ARCI's rule would come to the same verdict with its grades.

**This page is the plan.** It was public before the first call of the eight runs below, and no rule
changes after that. Two parts came later, and both say so: [13 more runs of
ARCI](#added-later-thirteen-switches-from-haiku-to-luna) and [four more ways to
judge](#added-later-four-more-ways-to-judge). The numbers in the plan do not count them. The results
will be added too, and the history of this file shows what changed.

## The changes

[decafclaw](https://github.com/lmorchard/decafclaw) is an open agent in Python. `AGENT.md` and `SOUL.md`
hold the main text of its system prompt. [`changes.csv`](changes.csv) lists every commit on its main
branch that touches one of them, from the day the test below came in (2026-04-24) to 2026-12-26. There
are 21, and none was left out:

```sh
git log --first-parent --since=2026-04-25T01:10:34Z --until=2026-12-27T00:00:00Z --format=%h origin/main -- '*AGENT.md' '*SOUL.md'
```

Some only add a short paragraph. Others also change the tools. The new version is the commit, and the
old one is the commit before it on the main branch. The prompt also has lists of skills and agents, the
text of a few skills, and hints from the tools. Commits that change only those are not in the list.

One change, `57728d8c`, was in the earlier trial. It gets fresh answers here. The calls also go through
another format of Anthropic's API, so the numbers can differ a little.

## The test

decafclaw brings its own test: 12 to 83 cases in `evals/tool_choice`, depending on the date. Each is one
message from a user and the name of the tool that the agent should reach for first. decafclaw sends its
system prompt and all of its tools, 76 to 170 of them. No tool is run, so a case is one call, and the
grade needs no judge. The grading is the same as in the [earlier trial](../decafclaw_trial/README.md).

- **Both versions get the cases of the new version.** Three cases are left out, because they ask for a
  tool that the old version does not have yet. `changes.csv` names them.
- **One change also changed the test itself.** `a4d0d42f` moved rules from the prompt into the tools,
  and decafclaw's test had to build its prompt in the new way. ARCI stopped there in the practice run
  and asked whether this belongs to the change. It does, so this run has `--tests none`. The cases and
  the grading are the same on both sides.
- **The four oldest changes cannot tell a failed call from "no tool".** If a call gets no answer there,
  the run ends in ERROR.

## The runs

| | What | Model | Margin | Rounds |
|---|---|---|---:|---:|
| 1 | `compare.sh`: a verdict on each of the 21 changes | Claude Haiku 5.5 | 5 points | at most 20 |
| 2 | `switch.sh`: the newest version, where only the model changes | Claude Sonnet 5.6 against Claude Haiku 5.5 | 5 points | at most 20 |
| 3 | `sample.sh`: how large the loss is, for run 1 and 2 | the same as there | none | 30, always |
| 4 | `compare.sh` with the larger model, newest change first | Claude Sonnet 5.6 | 5 points | at most 6 |
| 5 | `compare.sh`: a verdict on each of 13 changes | GPT-6 Luna | 5 points | at most 20 |
| 6 | `switch.sh`: three versions, where only the model changes | GPT-6.1 Terra against GPT-6 Luna | 5 points | at most 20 |
| 7 | `sample.sh`: how large the loss is, for run 5 and 6 | the same as there | none | 30, always |
| 8 | `judge.py`: another model grades the answers of run 3 and 7 | Jev 1.16 | none | the same 30 |

When a version answers every case once, we call this a launch. A round is one launch of each version. So
20 rounds are 40 launches, and one more at the start lists the cases.

- **Run 2 and 6** ask a question that many teams have: can the agent do with a cheaper model? We expect
  larger losses here than from a change of the prompt. The new versions of `cb0e7dce`, `38a7a7e8` and
  `9072e8e8` are in run 6, with 33, 44 and 61 cases. For the smaller model, run 3 and 7 already have the
  answers of the same version, so we ask only the larger one again.
- **Run 4** has at most 6 rounds, because a call to Sonnet costs more than ten times as much. With so
  few, a run often ends in INCONCLUSIVE if the new version is a little worse. It leaves out the three
  tests with fewer than 30 cases, where 6 rounds are too few for a PASS even if both versions always do
  the same. Nothing checks these verdicts.
- **Run 5** has every change with at most 128 tools on both sides. OpenAI takes no more in one call.
  These are the 13 oldest ones, with 470 cases.
- **The models** (`claude-haiku-5-5`, `claude-sonnet-5-6`, `gpt-6-luna`, `gpt-6.1-terra`, `jev-1.16.0`)
  have their default settings. An answer can have at most 16,000 tokens.

**The money.** The runs with Claude stop at $124, the ones with GPT at $36.70, and the judge at $20.
That is all there is for them. Run 1 takes at most 42,681 calls, run 2 at most 3,403, and run 3 takes
64,950. We expect these three to cost about $85. If the larger model writes long answers it could be
$130, and then the money ends in run 3. Run 4 gets the rest. Before each comparison there we check that
the money covers the most it can cost, by the mean price of a call to Sonnet in this study up to then.
The first one that does not fit ends run 4. So it will reach only a few of the changes, or none. Run 5
to 7 take at most 57,268 calls and about $29. The judge costs about $3.

**The order.** Run 1, then 2, 3 and 4. At the same time run 5, then 6 and 7. Run 3 and 7 go in blocks of
10 rounds: first all changes in the order of `changes.csv`, then the larger model, then the next 10
rounds. If the money ends there, we use the rounds that both versions have, and say so. With fewer than
10, we give no loss. If it ends in another run, we name what is missing. Run 8 comes last. If the judge
does not finish, we show the samples that it graded in full and name the others.

**One change of the order.** On 27 December 2026 at 10:25 UTC, the judge started before runs 7 and 9
were over, with the answers that were already there. That saves time. No other run uses its grades, and
it grades the same answers in the same way.

**Every run is reported.** A run that ends without a verdict because the service, the account, the
machine or one of our scripts failed is made again in full, with the same command and `.2` at the end of
its name. That includes an ERROR because too many calls got no answer. If the second one fails too,
there is a third one, `.3`, and then no more. All of them are in the table, and the first one with a
verdict counts. If a call in run 3 or 7 gets no answer after several tries, that launch is made again,
and we say how many there were.

## How the verdicts are checked

Run 3 uses none of the answers of run 1 and 2, and run 7 none of run 5 and 6. The loss is the mean share
of right picks of the old version minus that of the new one. Thirty launches do not show it exactly, so
we also give its 95% interval. That is the range in which it probably lies: if we did all of this a
hundred times, about 95 of these ranges would have the real loss in them. It comes from how much the
launches of each version vary (Student's t for two separate samples, with 29 degrees of freedom).
[`report.py`](report.py) has all of the calculations.

| | PASS says "less than 5 points" | BLOCK says "more than 5 points" |
|---|---|---|
| **Right** | the whole interval is below 5 | the whole interval is above 5 |
| **Wrong** | the whole interval is at 5 or above | the whole interval is at 5 or below |
| **Open** | the interval has 5 in it | the interval has 5 in it |

INCONCLUSIVE and ERROR say nothing about the loss, so there is no verdict to check.

ARCI says that a wrong PASS and a wrong BLOCK each have a chance of at most 2.5% in one run, if every
answer is a new one, the answers do not depend on each other, and the model stays the same ([when this
holds](../../docs/recipes/check-change.md#when-the-error-bound-applies)). With exactly 2.5% in each of
the 38 runs that we check, one or more would be wrong with a chance of 62%, two or more with 25%, and
three or more with 7%. But the chance comes close to 2.5% only if the real loss is very close to 5
points. Then the interval nearly always has 5 in it, and the table says "open". So we expect no "wrong"
at all, and after the first one we look for a fault. No "wrong" does not prove the 2.5%.

If we find a fault in ARCI or in our scripts, the first results stay in the table, and the new ones
stand next to them.

**What this cannot show.** A PASS can only be wrong if the loss is 5 points or more. decafclaw had
already merged these changes, so perhaps none loses that much. Then the verdicts on them show only
whether ARCI lets good changes through, and not whether it catches bad ones. We will say how many had
such a loss, by the mean of the sample, and for how many the whole interval is above 5. Run 2, run 6 and
the replays below are there to test the other side.

**Replays.** `report.py` also plays 2,000 more runs of ARCI for each sample, without another call. For
13 versions it also has the answers of the small models of both providers, so it plays the switch from
Haiku to Luna too. It draws whole launches at random from the 30 of each version. So the loss in these
runs is known exactly.

1. **As it was, and undone.** We play each change, and also its opposite, as if somebody had taken it
   back. We count the wrong verdicts and the launches.
2. **At the hardest point.** We set the margin to the exact loss of the change. Then PASS and BLOCK are
   both wrong, and each should come out in at most 2.5% of the runs. If the new version was better, we
   take the change undone. Thirty launches are not many, so a single sample can lie a little above 2.5%
   by chance. Above 5% for one sample, or above 2.5% on average over all of them, for PASS or for BLOCK,
   we look for a fault. If the loss is 0, there is nothing to play. If it is very small, 20 rounds are
   seldom enough for a PASS, so the share of wrong PASSes is low there for that reason too.
3. **One launch each.** Many projects run their test once for each version and look whether the number
   went down. We count how often it goes down, and how often by more than 5 points. This is not a fair
   race: it takes 2 launches, and ARCI takes up to 41. If both versions are equally good, the number
   still goes down in about a fifth to two fifths of the tries, by chance alone. It shows how much one
   run can tell you.

**The conditions.** For each version we compare how much the launches vary with what independent cases
would give. We also compare the right picks of a run with those of its sample, because the model could
change in between. These numbers are only for information and change no verdict.

### Added later: thirteen switches from Haiku to Luna

We added this part on 27 December 2026 at 07:25 UTC, after runs 1 to 6 and the first 10 rounds of run 7.
Nothing in the plan above changes. None of the 45 comparisons so far ended in BLOCK, and in none of the
38 samples the mean loss was 5 points or more. So with answers of a real model, BLOCK had come up only
in replays. But the same samples show that Luna picks the right tool less often than Haiku, by 3.4 to
12.3 points, depending on the version. So we let ARCI look at this switch for real.

**Run 9** is `switch.sh` with Claude Haiku 5.5 against GPT-6 Luna, for the new versions of the 13
changes in run 5. We take all 13, not only the ones with a large loss. The margin is 5 points and there
are at most 20 rounds. By 2,000 replays of each with the first 10 rounds, we expect BLOCK in about 6 of
the 13, INCONCLUSIVE in the others, and hardly ever a PASS.

It asks both models again and uses no answer of run 3 or 7. Those samples then check each verdict, with
the same rules as above. Their first 10 rounds gave us the idea, so they may show the loss a little too
large. For that reason we also give each loss without these 10. With run 9, up to 51 verdicts are
checked. If each of them were wrong with a chance of exactly 2.5%, one or more would be wrong with a
chance of 73%.

The run starts after run 7, with the oldest change first. The calls to Haiku are paid from what the runs
with Claude have left, $4.31. The calls to Luna, at most about $2.30, come from the money for GPT.
Before each comparison we check that the $4.31 covers the most that its calls to Haiku can cost, by the
mean price of a launch in the sample, with a little to spare. With the first one that does not fit, run
9 is over.

At 07:50 UTC, still before the first call, $10 more came in for the runs with Claude. So all 13 fit,
even if each of them takes 20 rounds and some have to be made again. Nothing else changes.

The results get a table of their own, apart from the 38 of the plan, and we name the switches that did
not run. The judge's grades of the samples are used for this switch too, also in tables of their own,
and `pair` below gets questions about it.

## The judge

Most agents have no test with one right tool for each message. Many teams ask another model for a grade.
Here we know the right grades, so we can see what a judge does to the verdict. [`judge.py`](judge.py)
asks Jev, a small and cheap model that only answers questions. It knows the message and the tools of the
new version, but not which one is right. It works in two ways:

- **`opinion`** sees which tool the agent called first, and says whether that was the best one. It gets
  a new question for each answer, with the full description of every tool. A yes with a chance of 50% or
  more is a "right".
- **`key`** sees no answer. It picks a tool for each case itself, once for each change. An answer is
  right if it has the same tool. It gets only the first line of each description, up to 300 characters.

`report.py` shows how often each of them agrees with the exact grade, the loss that each of them sees,
and the verdict that ARCI's rule gives on the first 20 rounds of the sample with each kind of grades. A
different verdict is no fault of ARCI: it can only be as good as the grades.

We tried three wordings and two versions of Jev on the 432 answers of the earlier trial, and kept the
best one for each way. There `opinion` called 96% of the right picks right, but only 53% of the wrong
ones wrong. For `key` it was 95% and 71%. The loss was 2.8 points with the exact grades, 0.0 with
`opinion` and 3.2 with `key`. If a judge errs equally often with both versions, such numbers hide a part
of each loss: about half of it for `opinion`, and a third for `key`. That is what we expect. Nine in ten
cases of this study are also among the 72 of the earlier trial, so the judge can look a little better
here than on new cases. A "wrong" pick can be a good step too, for example to look something up first,
so not every difference is a mistake of the judge.

### Added later: four more ways to judge

We added this part on 27 December 2026 at 03:15 UTC. The runs with Claude and GPT had begun, but the
judge had not seen any of their answers. Nothing in the plan above changes. At 03:30 UTC, still before
the judge had seen any answer, we corrected how `pair` counts a tie. [`judge_more.py`](judge_more.py)
grades the same answers in four more ways, and has its own limit of $40. We expect about $4.

- **`pair`** sees what both versions did first with the same message, and says which one is better, or
  that they are equal. It gets each question twice, with the two in both orders. The chances of both
  orders are added. The better one counts as right and the other one as wrong. If they are equal, or if
  the old and the new version get the same chance, both count as right. An answer with nothing usable in
  it loses against any other.
- **`long-key`** is `key` with the full description of every tool.
- **`older-opinion`** and **`older-key`** are the two ways of the plan with Jev 1.14.

One more table shows for all six ways how far the loss is from the exact one, and how often the verdict
is the same. On the answers of the earlier trial, with an exact loss of 2.8 points, `pair` saw a loss of
-0.5 and `long-key` one of 0.0. So we do not expect them to be better. We want to know how much the
verdict depends on the way to ask.

## What we expect

This comes from the grades of the earlier trial, with 400 simulated runs in each line:

| Cases | No loss | The change of the earlier trial |
|---:|---|---|
| 12 | PASS 77%, else INCONCLUSIVE | PASS 37%, BLOCK 2% |
| 33 | PASS 99% | PASS 48% |
| 48 | PASS 100% | PASS 48% |
| 72 | PASS 100%, after 8 launches on average | PASS 80%, after 28 launches on average |

That change lost 2.8 points over all 72 cases. For the smaller tests we drew some of the 72 at random,
so there the loss is higher or lower. With 12 cases it is 5 points or more in a third of the draws.

Three answers for each case make the cases look steadier than they may be. If they vary more, PASS is
rarer. So a small test often ends in INCONCLUSIVE at 5 points. That is no fault: it says that the cases
cannot answer the question.

## The practice run

This needs git and [uv](https://docs.astral.sh/uv/), on Linux or on a Mac with Apple silicon and macOS
14 or later, about 1 GB of space, and a few minutes for each practice run. It runs decafclaw's code with
the rights of your account. In the folder of this repository:

```sh
uv sync --frozen
bench/decafclaw_history/setup.sh ~/history-work
.venv/bin/python -m bench.decafclaw_history.practice --work ~/history-work --out ~/history-practice
.venv/bin/python -m bench.decafclaw_history.practice --work ~/history-work --out ~/history-loss --loss 0.3
```

A stand-in answers in place of the model. In the first run both versions pick the right tool in 97% of
the answers, and ARCI has to say PASS. Only the three tests with fewer than 30 cases may end in
INCONCLUSIVE instead. With 12 cases, that happens in almost half of such runs. In the second one the new
version is right in 67%, and ARCI has to say BLOCK 21 times. Both also fail unless the two versions of a
change send different prompts. This practises run 1. We tried `sample.sh`, `switch.sh` and `judge.py`
with the same stand-in by hand.

If the setup breaks off, delete `~/history-work` before you try again.

## Why this is affordable

All calls of one version start with the same prompt and tools, about 20,000 to 65,000 tokens with
Claude. OpenAI counts about half as many for the same text. The providers' own formats can keep them for
some minutes. Keeping them costs a quarter more than normal input. Reading them again costs a tenth of
the normal price with the small models and a twentieth with the larger ones. [`relay.py`](relay.py)
translates decafclaw's calls into these formats and keeps every answer for the record. This saves only
the reading: every answer is still a new one.

Before this page was public, we made a few calls only to see whether this works and what it costs. They
are part of no run. Ten went to Haiku, with the newer prompt of `57728d8c`. A call cost $0.0007, and
$0.006 in the earlier trial. Five launches went to Luna and one to Terra, with the old version of
`9072e8e8`. A call cost $0.0003 and $0.0019. More than a thousand other calls got no answer, because
OpenAI limits the tokens in a minute, so the runs go slower now. A few single calls with made-up tools
showed what OpenAI accepts.

## A run of your own

It costs money. The first command costs up to about $2.50, the second about $3.50. The third asks Sonnet
too and can cost $25. Set a limit for the key first.

```sh
export LLM_URL=https://api.anthropic.com/v1 LLM_MODEL=claude-haiku-5-5 LLM_API_KEY=... CALLS_AT_ONCE=8
export PATH="$PWD/.venv/bin:$PATH"
cd bench/decafclaw_history
./compare.sh ~/history-work 57728d8c ~/history-runs/57728d8c
./sample.sh ~/history-work 57728d8c 30 ~/history-samples/57728d8c
./switch.sh ~/history-work 999a09cd claude-sonnet-5-6 claude-haiku-5-5 ~/history-runs/sonnet-to-haiku
```

For OpenAI, take a change with at most 128 tools, such as `9072e8e8`. `LLM_URL` is
`https://api.openai.com/v1` and `LLM_MODEL` is `gpt-6-luna`. The evaluation knows the runs by the names
of their folders. They are `COMMIT` for Haiku and `COMMIT-luna` for Luna, the same for the samples.
`SWITCHES` in `report.py` has the names of the four switches of the plan.

For the thirteen that came later, `LLM_URL` and `LLM_API_KEY` are those of Anthropic again. OpenAI gets
its own address and key, only for this command. It costs up to about $1.10:

```sh
OTHER_LLM_URL=https://api.openai.com/v1 OTHER_LLM_API_KEY=... \
  ./switch.sh ~/history-work 9072e8e8 claude-haiku-5-5 gpt-6-luna ~/history-runs/9072e8e8-haiku-to-luna
```

Then, back in the folder of this repository, this prints the tables. The first command is for the judge
and needs `TYPESAFE_API_KEY`. You can leave it out. The second one replaces the files in `results/`:

```sh
.venv/bin/python -m bench.decafclaw_history.judge ~/history-samples
.venv/bin/python -m bench.decafclaw_history.report collect ~/history-runs ~/history-samples
.venv/bin/python -m bench.decafclaw_history.report show
```

For the four ways that came later, run `judge_more` with a new folder for its grades, and give the same
folder to `collect`:

```sh
.venv/bin/python -m bench.decafclaw_history.judge_more ~/history-samples ~/history-more
.venv/bin/python -m bench.decafclaw_history.report collect ~/history-runs ~/history-samples ~/history-more
```

## What it cannot tell

- It is one project, one kind of test and four models from two providers. The 21 changes build on each
  other, so they are not 21 independent examples. The 13 verdicts of run 5 are about the same changes as
  those of run 1. The 13 switches of run 9 are all between the same two models, so they are closer to
  one example than to 13.
- It looks at the first tool only, and all tools are offered at once. In real use decafclaw sends a part
  of them and leaves the rest to a search.
- The author may have thrown away worse changes before.
- A case that the model always gets wrong cannot show a loss. In the earlier trial these were 20 of 72.
  So a loss of 5 points over all cases can be one of 7 points over the cases that the model can do. The
  earlier trial stopped if the old version got less than half of the cases right. This one goes on, and
  we mark such a change.
- The sample has errors of its own. Out of 38 intervals of 95%, about two miss the real loss by chance.
- It is one judge. Another model, or other words, can do better or worse.

decafclaw's README puts it under the MIT license. `setup.sh` fetches it from its own repository, and
none of its files are copied here.

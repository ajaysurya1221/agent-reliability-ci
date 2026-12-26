# A trial on a real change: decafclaw's shorter system prompt

This trial asks one question about a change that another project has already merged: does the
agent pick the right tool as often as before? The change is not ours, and it was not made to suit
ARCI.

**State on 2026-12-26: only the practice run with a fake model has run.** No real model was
called, so nothing here says whether decafclaw's change is good or bad. One
[real run](#the-real-run) is planned, and its result will be added here, whatever it says.

## The change

[decafclaw](https://github.com/lmorchard/decafclaw) is an open agent in Python. On 2026-12-10 it
merged a shorter system prompt.

| | Commit | |
|---|---|---|
| Old | `d7c317810434a81078763059a6070734b791be03` | the commit before the change |
| New | `57728d8c9b164f4382a254a2b611f950eeaa5342` | the change, one commit |

`AGENT.md` went from 318 to 278 lines. The largest cut is a section of 27 lines on how to find a
tool that is not in the list. The prompt also calls checklists optional now. Before, it told the
agent to track work of several steps with one. The description of the tool `checklist_create`
changed in the same way.

The author compared both versions on 31 cases with one local model. Each passed 26, and the
author's note says "no net regression". It also says that runs with larger models still have to
follow.

## The test

decafclaw brings its own test for this: 72 cases in `evals/tool_choice`. Each is one message from
a user and the name of the tool that the agent should reach for first. decafclaw sends its real
system prompt and all of its 160 tools. No tool is run. So a case is one call to the model, and
the grade needs no judge.

| | |
|---|---|
| Cases | all 72, with the new version's files for both sides. Only a note differs from the old ones |
| Margin | 10 percentage points (`1/10`), ARCI's default |
| Rounds | at most 6 |
| Answers | at most 936: 13 launches of 72, and the first one only lists the cases |
| Verdict | PASS: the mean loss is below 10 points. BLOCK: it is above. INCONCLUSIVE: 6 rounds do not tell |
| Wrong verdicts | a wrong PASS and a wrong BLOCK each have a chance of at most 2.5%, if every answer is a new one and the model stays the same. See [when the bound applies](../../docs/recipes/check-change.md#when-the-error-bound-applies) |

`arci plan change --tasks 72 --max-rounds 6 --baseline-rate 0.9 --candidate-rate 0.9` gives the
first of these rows. The chances hold if the two versions pass and fail independently of each other:

| Old picks the right tool | New | PASS | BLOCK | INCONCLUSIVE | Launches on average |
|---:|---:|---:|---:|---:|---:|
| 90% | 90% | 97% | <1% | 3% | 6.8 |
| 80% | 80% | 79% | <1% | 21% | 9.1 |
| 70% | 70% | 63% | <1% | 37% | 10.1 |
| 90% | 85% | 28% | <1% | 72% | 11.9 |
| 90% | 80% | 1% | 1% | 99% | 12.9 |
| 90% | 70% | <1% | 83% | 17% | 8.8 |
| 90% | 60% | <1% | >99% | <1% | 4.3 |

A smaller margin costs more. With 5 points, 6 rounds give PASS in only 36% of the cases in the
first row.

## The practice run

This needs git and [uv](https://docs.astral.sh/uv/), on Linux or on a Mac with Apple silicon and
macOS 14 or later. It runs decafclaw's code with the rights of your account. In the folder of this
repository:

```sh
uv sync --frozen
bench/decafclaw_trial/setup.sh ~/decafclaw-work
.venv/bin/python -m bench.decafclaw_trial.practice \
  --work ~/decafclaw-work --out ~/decafclaw-practice
```

If the setup breaks off, delete `~/decafclaw-work` before you try again.

[The workflow](../../.github/workflows/decafclaw-trial.yml) does the same in GitHub Actions. It
needs no key and calls no model provider.

`fake_model.py` answers on this machine in place of a provider. It knows the right tool for each
case and picks it with a chance that we set for each version. So we know which verdict is right:

| Run | Right tool, old | Right tool, new | Verdict | Launches |
|---|---:|---:|---|---:|
| No loss | 90% | 90% | PASS | 5 |
| A loss | 90% | 60% | BLOCK | 5 |
| The new version gives no answer in 40% of its replies | 90% | 90% | BLOCK | 3 |
| The account runs out in round 1 | 90% | 90% | ERROR, no verdict | 2 |

The picks come from a fixed seed, so every practice run ends the same way. The run also fails
unless each version sends its own prompt and tool descriptions, the same ones at every launch, and
exactly one call for each case.

Three things came out of it, and of a review of these scripts, before any money was spent:

- decafclaw loads its Tabstack tools only if `TABSTACK_API_KEY` is set. Without it, two cases want
  a tool that the model is never offered, and both versions would fail them every time.
  `compare.sh` sets a placeholder, which is never used because no tool runs.
- decafclaw counts a failed call as a wrong answer. `grade.py` asks again for up to ten minutes if
  the provider is down, is too busy or drops the connection. A case that still has no answer is an
  error. ARCI allows five of them in the whole run, so a launch with six ends it in ERROR. So
  does the first refusal, for example because of the key.
- decafclaw reads an empty reply as "no tool", and it fails on the `"tool_calls": null` that some
  providers send with an answer in words. `grade.py` counts an answer in words as "no tool". A reply
  that is empty, cut off or filtered is a wrong answer. Neither is asked again, because that would
  hide a version that answers badly.

## The real run

**The plan.** It was written before the first call:

- One run with Claude Haiku 5.5 (`claude-haiku-5-5`), with the cases, the margin and the rounds
  above. It has to end in PASS, BLOCK or INCONCLUSIVE, and that is the result. If it ends in ERROR
  for a reason that has nothing to do with the two versions, such as an outage, it can be repeated.
  Both are then reported.
- One look at two calls before it, to see the price. This is not part of the run.
- The model takes its default settings. Eight calls run at a time (`CALLS_AT_ONCE=8`).
- It runs on a cloud machine, as a user of its own without internet access. A small program outside
  that user's reach holds the key and passes the calls on to Anthropic's endpoint in the OpenAI
  format, so the records name `127.0.0.1` as the address. decafclaw sets no limit for the length of
  an answer. This program sets one of 16,000 tokens, which is far more than a tool call needs.
- The cost: at $0.10 for a million input tokens, all 936 answers take about $4 to read. What the
  model writes comes on top. Once the run has cost $10, the program refuses every call, and the run
  ends in ERROR.

## A run of your own

It costs money, or time on a local model, so first decide:

1. **The model.** It has to take 160 tools in one request. OpenAI's chat API, for one, documents a
   limit of 128. The author's note asks for larger models than the local one.
2. **The cost.** One call has about 180,000 characters, which is roughly 45,000 tokens at four
   characters each. 936 answers then take about 42 million input tokens, and the first row above
   takes about 22 million on average. That is $42 at most for each dollar that a million input
   tokens cost. What the model writes comes on top, with its reasoning if it has any. So does a call
   that decafclaw gives up after 5 minutes, because it is made a second time. All calls of one
   version start with the same prompt and tools, so a provider that charges less for repeated input
   will cost less. A key with a spending limit is the safest cap.
3. **The speed.** Four calls run at once. With 45,000 tokens each, that can go over an account's
   limit per minute. The run then waits, but a launch may take two hours at most. So the account
   needs a limit of at least one call a minute. A local model that works on one call at a time has
   to answer within 75 seconds, or within 100 seconds with `CALLS_AT_ONCE=1`.
4. **The margin**, if 10 points is too coarse. Set it before the first call, not after.

First look at two calls, one that wants a tool and one that wants none:

```sh
export LLM_URL=https://.../v1 LLM_MODEL=... LLM_API_KEY=...
PATH="$PWD/.venv/bin:$PATH" bench/decafclaw_trial/compare.sh ~/decafclaw-work
```

`LLM_URL` is any endpoint that speaks the OpenAI chat format, up to `/v1` or with the full
`/chat/completions`. The first line of the output has the tokens of both calls and the name of the
model that answered. If a gateway sits in between, turn off its response cache. It would send the
answers of round 1 again, and a wrong verdict would be far more likely than 2.5%. A provider's
discount for repeated input is not such a cache.

Then the comparison is the same script that the practice run uses:

```sh
PATH="$PWD/.venv/bin:$PATH" bench/decafclaw_trial/compare.sh ~/decafclaw-work ~/decafclaw-run
```

The first line of each `.stdout` file in `~/decafclaw-run` says which model answered, how many
tokens that launch took, and how many replies had nothing usable in them. After an ERROR, the last
line of the `.stderr` file of the last launch has the reason. A run that ended or was stopped cannot
go on, and its calls are lost.

The first run counts, whatever it says. If it ends in ERROR, say so next to any later one.

## What it cannot tell

- It looks at the first tool only. Whether the agent finishes long tasks as well without a
  checklist is a different question, and only one of the 72 cases is about checklists.
- All 160 tools are offered at once. In real use decafclaw sends a part of them and leaves the rest
  to be found with `tool_search`, which is what the largest cut was about. So PASS would say nothing
  about whether the agent still finds a tool that it was not sent.
- PASS would mean a mean loss of less than 10 points over these 72 cases with this model. It would
  not mean "no loss", and it says nothing about other models.
- Each version runs with the default settings of a fresh install: no user notes, no extra skills.
  `compare.sh` passes none of your other environment variables on.
- Two versions that both fail most cases would get PASS. So the run ends in ERROR if the old version
  picks the right tool in less than half of them.

decafclaw's README puts it under the MIT license. `setup.sh` fetches it from its own repository,
and none of its files are copied here except the few words that `fake_model.py` uses to tell the
versions apart.

# A trial on a real change: decafclaw's shorter system prompt

This trial asks one question about a change that another project has already merged: does the
agent pick the right tool as often as before? The change is not ours, and it was not made to suit
ARCI.

**State on 2026-12-26: only the practice run with a fake model has run.** No real model was
called, so nothing here says whether decafclaw's change is good or bad.

## The change

[decafclaw](https://github.com/lmorchard/decafclaw) is an open agent in Python. On 2026-12-10 it
merged a shorter system prompt.

| | Commit | |
|---|---|---|
| Old | `d7c317810434a81078763059a6070734b791be03` | the commit before the change |
| New | `57728d8c9b164f4382a254a2b611f950eeaa5342` | the change, one commit |

`AGENT.md` went from 318 to 278 lines. The prompt now calls checklists optional. Before, it told
the agent to track work of several steps with one. The description of the tool `checklist_create`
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
| Calls | at most 936: 13 launches of 72, and the first one only lists the cases |
| Verdict | PASS: the mean loss is below 10 points. BLOCK: it is above. INCONCLUSIVE: 6 rounds do not tell. A wrong PASS and a wrong BLOCK each have a chance of at most 2.5% |

`arci plan change --tasks 72 --max-rounds 6` gives these chances if the two versions pass and fail
independently of each other:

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

```sh
bench/decafclaw_trial/setup.sh work
.venv/bin/python -m bench.decafclaw_trial.practice --work work --out practice
```

[The workflow](../../.github/workflows/decafclaw-trial.yml) runs the same two commands in GitHub
Actions. It needs no key and calls no model provider.

`fake_model.py` answers on this machine in place of a provider. It knows the right tool for each
case and picks it with a chance that we set for each version. So we know which verdict is right:

| Run | Right tool, old | Right tool, new | Verdict | Launches |
|---|---:|---:|---|---:|
| No loss | 90% | 90% | PASS | 5 |
| A loss | 90% | 60% | BLOCK | 5 |
| The account runs out in round 1 | 90% | 90% | ERROR, no verdict | 3 |

The picks come from a fixed seed, so every practice run ends the same way. The run also fails
unless each version sends its own prompt and tool descriptions, the same ones at every launch, and
exactly one call for each case.

Two things came out of it before any money was spent:

- decafclaw loads its Tabstack tools only if `TABSTACK_API_KEY` is set. Without it, two cases want
  a tool that the model is never offered, and both versions would fail them every time.
  `compare.sh` sets a placeholder, which is never used because no tool runs.
- decafclaw counts a failed call as a wrong answer, and an empty reply as "no tool". `grade.py`
  makes such a call up to five times. If there is still no answer, the case is an error. Errors in
  more than 1% of the planned pairs end in ERROR and not in a verdict about the prompt.

## A real run

This has not been done. It costs money, or time on a local model, so these are still open:

1. **The model.** It has to take 160 tools in one request. OpenAI's chat API, for one, documents a
   limit of 128. The author's note asks for larger models than the local one.
2. **The cost.** One call has about 180,000 characters, which is roughly 45,000 tokens at four
   characters each. 936 calls are then about 42 million input tokens at most, and about 22 million
   on average in the first row above. That is $42 at most for each dollar that a million input
   tokens cost. All calls of one version start with the same prompt and tools, so a provider that
   charges less for repeated input will cost less. Check this with one call first.
3. **The margin**, if 10 points is too coarse. Set it before the first call, not after.

Then the comparison is the same script that the practice run uses:

```sh
export LLM_URL=... LLM_MODEL=... LLM_API_KEY=...   # any endpoint that speaks the OpenAI chat format
PATH="$PWD/.venv/bin:$PATH" bench/decafclaw_trial/compare.sh work real-run
```

The first run counts, whatever it says. If it ends in ERROR, say so next to any later one.

## What it cannot tell

- It looks at the first tool only. Whether the agent finishes long tasks as well without a
  checklist is a different question, and only one of the 72 cases is about checklists.
- PASS would mean a mean loss of less than 10 points over these 72 cases with this model. It would
  not mean "no loss", and it says nothing about other models.
- Each version runs with the default settings of a fresh install: no user notes, no extra skills.

decafclaw's README puts it under the MIT license. `setup.sh` fetches it from its own repository,
and none of its files are copied here except the few words that `fake_model.py` uses to tell the
versions apart.

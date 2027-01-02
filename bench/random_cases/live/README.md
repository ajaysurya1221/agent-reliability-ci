# A live test of Random Case Draw

`arci check-change` compares an old and a new version of an agent. With `--rule random-cases` (Random Case Draw),
ARCI draws one task at random, runs it once with each version, and repeats that until the evidence is enough. Such
a draw is a **pair**. PASS says that the new version passes at most 10 points fewer tasks than the old one, and
BLOCK says that it loses more. By [its proof](../../../docs/STATISTICS_RANDOM_CASES.md), a wrong PASS and a wrong
BLOCK each stay at 2.5% at most.

**The questions of this test:** does the rule give the right verdict with fresh answers of real models, on tasks
that other people wrote? And does it need fewer runs than ARCI's default rule?

**The answer: yes to both.** All 84 campaigns that decide the test gave the right verdict. On average, they needed
23% to 44% fewer runs than the default rule. All five marks of [the plan](PLAN.md) are reached.

**One of the 352 extra campaigns gave a wrong verdict:** a PASS for a version that had lost 13.8 points.
[Below](#the-wrong-verdict) is what happened. The rule allows such an error in up to 1 of 40 campaigns.

**These are the final numbers.** We first published this page on 2 January 2027 with the results of 08:15 UTC, when
58 of the 190 repeats with OpenAI's models still ran. [We had written that
down](PLAN.md#added-later-we-open-the-results-before-the-last-repeats) before we opened a result. The last repeat
ended at 16:53 UTC. The 58 repeats brought no further wrong verdict, and the answer comes from part 1 alone.

[The report](result/REPORT.md) has every number, and [the page on
arcievals.com](https://arcievals.com/research/live-test/) shows each campaign of part 1 as a dot that you can play.

## What ran

On 1 and 2 January 2027, four models worked on the tasks of three open-source projects:

| Project | Tasks | What its agent does | Models |
|---|---:|---|---|
| Apify MCP server | 84 | picks the right tool to collect data from websites | Haiku 5.5, Sonnet 5.6, GPT-6 Luna, GPT-6.1 Terra |
| Deep Agents | 120 | plans its work and handles files | Haiku 5.5, GPT-6 Luna |
| Mapbox MCP server | 58, 34, 29 and 17 | answers questions about maps | Haiku 5.5, GPT-6 Luna |

- **Part 1 decides.** It has 84 campaigns: 22 comparisons, each done 3 or 4 times. In 6 comparisons nothing was
  changed, in 8 the makers had changed something, and in 8 we made the new version worse. Another 224 full runs of
  all tasks say how big each loss really is.
- **Part 2 used the rest of the money**, in an order that was fixed before. It has 352 more campaigns: 60 of 16
  new comparisons, and 292 repeats. Another 80 full runs measured the new versions in it.

The makers of the projects have nothing to do with this test.

## The marks

The plan fixed them before the first campaign, in [its first
version](https://github.com/ajaysurya1221/agent-reliability-ci/blob/6f2e378e/bench/random_cases/live/PLAN.md). A campaign is **clear** if the measured loss is more than two
standard errors away from 10 points. Then we know which verdict is right.

| Mark | `anthropic` half alone | **Both halves, part 1: this decides** | With part 2 |
|---|---|---|---|
| 1. At most 1 wrong verdict in all clear campaigns | 0 of 42: reached | **0 of 84: reached** | 1 of 409: reached |
| 2. At least 85% of the clear campaigns right | 42 of 42: reached | **84 of 84: reached** | 408 of 409: reached |
| 3. Fewer runs than the default rule in at least 2 of 3 projects | in all 3: reached | **in all 3: reached** | in all 3: reached |
| 4. Every record gives its verdict again | 42 of 42: reached | **84 of 84: reached** | 436 of 436: reached |
| 5. One task alone passes as often as in a full run | in all 3: reached | **in all 3: reached** | in all 3: reached |

No campaign of part 1 ended without a verdict or in ERROR, and all 84 are clear.

These campaigns were not hard. We made the bad versions worse until they lost at least 15 points in one practice
run. The comparison `close` of part 2 was hard on purpose: its versions lose 8.3 and 8.6 points, too close to 10 to
say which verdict is right. There,
ARCI used all 1,000 pairs in 26 of 27 campaigns and gave no verdict, and it said PASS once.

## The wrong verdict

| Campaign | Verdict | Right verdict | Measured loss | Pairs |
|---|---|---|---:|---:|
| `campaign-mapbox-gpt-6-luna-worse-8` (part 2) | PASS | BLOCK | 13.8 points | 57 |

**What happened: bad luck in the draws.** The new version fails 4 of the 29 tasks every time, and the old one
passes them every time. The whole loss sits in these four tasks. In 57 draws, this campaign drew one of them once.
About 8 times were to be expected, and the chance of so few is about 0.15%. Without these tasks, the new version
looked as good as the old one, and ARCI said PASS. The records show no other cause: every draw is the one that the
rule had fixed, and each run had the right version and model.

**How often does this happen here?** We played this comparison 3,000 more times with the pass rates of the full
runs: 10 campaigns ended with a wrong PASS, which is 0.3%. The other 13 live campaigns of this comparison said BLOCK.
The rule promises at most 2.5%. [why_wrong.py](why_wrong.py) does this count again:

    .venv/bin/python -m bench.random_cases.live.why_wrong campaign-mapbox-gpt-6-luna-worse-8

It takes one to three minutes.

Every rule that stops before it has seen all there is can be unlucky like this. If a wrong PASS would be expensive for
you, run the command twice and take the new version if both say PASS, or set a smaller margin.

## Against the default rule

Runs of one task that a campaign of part 1 needs on average, with the first run of all tasks. Each comparison of a
project counts the same. The default rule did not run live: it plays 2,000 campaigns on the recorded full runs.

| Project | Random Case Draw, live | Default rule | Default rule, up to 40 rounds | Right: live | Right: default rule | Right: 40 rounds |
|---|---:|---:|---:|---:|---:|---:|
| Apify | 243 | 386 | 409 | 100% | 93.4% | 100% |
| Deep Agents | 214 | 380 | 378 | 100% | 100% | 100% |
| Mapbox | 303 | 396 | 558 | 100% | 81.7% | 96.0% |

- The default rule stops after a fixed number of rounds, also without a verdict. That keeps its runs low in hard
  cases, and there it is right less often. The column with 40 rounds shows what more patience costs.
- **Near the margin, our rule needs more runs, not fewer.** In `close`, it used 1,935 and 2,084 runs, and the default
  rule gave up after 924. So with part 2, Apify saves only 2%. Deep Agents and Mapbox save 43% and 30%.
- For `same`, both sides of the default rule come from the same recorded runs, so it looks up to about 7% quicker
  than it is.
- Fewer runs are not always less time. Random Case Draw runs one task after the other, and the default rule can run
  many at once.

## One task alone, or all tasks together

Random Case Draw runs single tasks, and people usually run the whole list. Does a task pass equally often in both?
In part 1 it does, up to chance:

| Project | Alone | In a full run | Difference | Standard error |
|---|---:|---:|---:|---:|
| Apify | 89.3% | 89.1% | +0.2 | 0.3 |
| Deep Agents | 83.2% | 83.6% | -0.3 | 0.5 |
| Mapbox | 82.0% | 83.0% | -1.0 | 0.7 |

In the `openai` half, full runs do one task after the other too. So there the mark is easier to reach, and it says
nothing about many tasks at the same time.

## A second count

[Four more programs](second_count) did the work of `report.py` and `record.py` again. They were written from the
plan, tried on made-up results, and public at 12:54 UTC on 1 January 2027, before anybody had read a verdict. They
come from the same project, so this is no check by somebody outside. We ran them before we opened the report, and
again on the final record:

- `recount.py`: all 2,812 numbers and words that must be equal are equal. Mark 5 is reached in its other reading of
  the plan too.
- `replay.py`: all 55,087 draws and all 436 verdicts are the same, in the record and in the raw files.
- `versions.py`: each campaign and each full run used the version and the model of the plan, in the drawn order.

## What was lost, and what started again

The `anthropic` half lost nothing in 76,384 runs of a task. In the `openai` half, 116 of 101,227 runs gave no result:

| Runs | Where | Why |
|---:|---|---|
| 82 | Deep Agents with Luna, always the task `test_task_calls_general_purpose_subagent` | OpenAI blocked the request (58), the answer took longer than 300 seconds (18), or the connection ended (6). This task had 226 runs |
| 31 | Apify with Terra, 1 January, 16:33 and 16:34 | three campaigns started at once and went over OpenAI's limit of tokens per minute. All were in the first run of all tasks |
| 2 | Apify with Luna, 2 January, 05:25, and Deep Agents with Luna, 2 January, 09:19 | OpenAI refused the question ("Invalid prompt") |
| 1 | Mapbox with Luna, 2 January, 13:57 | OpenAI did not find its own previous answer ("Previous response … not found") |

A full run with a lost task starts again, and so does a campaign that has no first pair yet. Nothing else does. So
[69 attempts started again](result/REPORT.md#jobs-that-started-again):

- 56 in the `openai` half, because of the lost runs above. None of them had a pair.
- 13 because the machine was started again three times, 6 in the `anthropic` half and 7 in the `openai` half. Eight of
  these campaigns had begun, with 3, 5, 7, 16, 16, 17, 53 and 94 pairs. This helps our rule a little: a stop hits long
  campaigns more often, and those are the ones near the margin.

In campaigns that had begun, 25 of 55,087 pairs were lost. They count as lost, and the campaign goes on.

**Every stop** (UTC):

| When | Half | Why |
|---|---|---|
| 1 January, 11:20 | `openai` | one job had no result for the third time, because of the blocked task |
| 1 January, 12:54 and 16:36 | both | the machine was started again |
| 2 January, 01:04 | `openai` | the blocked task again |
| 2 January, 02:24 | `anthropic` | the money was used. 102 of its 190 repeats had run |
| 2 January, 06:12 | `openai` | the blocked task again |
| 2 January, 12:31 | `openai` | the machine was started again |

[A small program](PLAN.md#added-later-one-task-that-openai-often-blocks) started the runner after the stops at 11:20
and 01:04. At 06:12 it did not, because of the one refused question. We looked at the cause, and started the
runner again at 06:13. It ended at 16:53 on 2 January, when all its jobs were done.

## What we changed after the start

[The plan](PLAN.md) promised to name every such change. None of them touches a job, a mark or the setup of a project.

| What | When (UTC) | Why |
|---|---|---|
| `PLAN.md`, `design.py`, `made_up.py`, `step_0.py`, and the runner `drive_openai.py` | 1 January, 07:57, before the first campaign of the `openai` half | the second half got its own step 0, part 2 and limits. The plan has [the whole list](PLAN.md#what-came-before-this-plan) |
| `PLAN.md` | 1 January, 08:29 and 12:54 | the words for the result, the task that OpenAI often blocks, and two details of mark 5 |
| `keep_openai.py` | 1 January, in the morning, and 2 January, 00:51 | new: starts the second runner again if nothing but the blocked task stopped it. Since 2 January it also knows the runs of this task in which the connection ended |
| `record.py`, `report.py`, `made_up.py` | 1 January, 10:26 | they now count the tasks without a result for each version |
| `curves.py` | 1 January, 10:26 and 11:57 | new: works out the line of each campaign for the website |
| `record.py` | 1 January, 11:57 | leaves out a file that was cut off when an attempt was interrupted, and prints its name |
| `drive_openai.py` | 1 January, 16:37, when one campaign of part 1 was left | one job with Terra at a time |
| `PLAN.md` | 2 January, 02:27 and 08:15 | names the last changes, and says that we open the results before the last repeats |
| `snapshot.py` | 2 January, 08:15, just before we opened the results | new: copies the jobs of the second half that have ended, for the first version of this page. The final record comes from the finished half, with its whole log |
| `record.py`, `report.py` | 2 January, after we had opened the results | the report says how many repeats have a result, and which half still runs |
| `why_wrong.py` | 2 January, after we had opened the results | new: looks at a campaign with a wrong verdict |
| `versions.py`, a program of the second count | 2 January, after we had opened the results | reported a fault that was none. [What happened](second_count/README.md) |

- **Without the change of 16:37:** one campaign of part 1 ended after it, `campaign-mapbox-gpt-6-luna-same-2`, a right
  PASS. Without this campaign, all five marks are still reached, with 83 of 83 clear campaigns right.
- **Without the other changes:** `report.py` as it was before the first campaign gives the same five marks.

The changes up to 11:57 were public at 12:10 UTC (commit
[0cfa4d0a](https://github.com/ajaysurya1221/agent-reliability-ci/commit/0cfa4d0a)), when both halves still ran and nobody had read
a verdict.

## What it cost

At the public prices:

| | `anthropic` half | `openai` half |
|---|---:|---:|
| Step 0: every version once | $4.23 | $1.39 |
| Campaigns of part 1 | $13.17 | $5.96 |
| Campaigns of part 2 | $39.99 | $27.92 |
| Full runs | $17.36 | $4.71 |
| Attempts that started again | $0.97 | $2.83 |
| **Sum** | **$75.72** | **$42.82** |

## What this test cannot show

- **That a verdict is wrong at most 1 time in 40.** One would need many thousand campaigns with a loss exactly at the
  margin. This test finds big mistakes, such as swapped versions. With a limit of 25% in place of 2.5%, 58 of 60
  made-up tests still reached marks 1 to 4. The limit rests on [the proof](../../../docs/STATISTICS_RANDOM_CASES.md).
  [A computer has checked it](../lean/README.md), and no outside expert has.
- **Other projects, other tasks, other models.** In all three projects, code checks the answers and no model grades
  anything.
- **What nobody outside can check:** that we show every attempt, that the recorded results are those of the real
  answers, and that nobody had seen a verdict when the plan changed. The answers are not in this repository, because
  they are large and hold texts of the three projects.

## Check it yourself

You need this repository and [uv](https://docs.astral.sh/uv/), and no key for an AI model. Run this in the main
folder of the repository:

    uv sync --frozen
    .venv/bin/python -m bench.random_cases.live.report --out my-report.md
    diff my-report.md bench/random_cases/live/result/REPORT.md

This works out every number of the report again. It takes about two minutes, and `diff` prints nothing if all
numbers are the same. The second count does not use ARCI's code. It makes every draw and every verdict again:

    cp bench/random_cases/live/second_count/replay.py.txt replay.py
    uv run --no-project --python 3.13 replay.py bench/random_cases/live/result/anthropic.json bench/random_cases/live/result/openai.json

`recount.py` starts in the same way and counts the marks.

## The files

- [PLAN.md](PLAN.md) and [design.py](design.py): what we wanted to do, and the list of all jobs
- [step_0.py](step_0.py) and [made_up.py](made_up.py): the runs before the test, and the tests with made-up answers
- [result/](result): the record of every pair and every full run, and the log of both runners
- [record.py](record.py), [report.py](report.py), [curves.py](curves.py), [why_wrong.py](why_wrong.py): from the raw
  files to the record, the report, the lines on the website and the count about the wrong verdict
- [second_count/](second_count): the programs of the second count
- [setup/](setup): the programs that ran the test, and [setup.sha256](setup.sha256): the checksums from before the start

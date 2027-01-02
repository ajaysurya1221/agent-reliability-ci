# Plan: a live test of Random Case Draw on three open-source projects

The first version of this plan was pushed before the first campaign, and this one before the first campaign of
the `openai` half. [One section](#what-came-before-this-plan) says what ran before them and what changed between
them, and [another one](#how-others-can-check-that-nothing-changed) how others can check that.

## The question

`arci check-change --rule random-cases` asks: did a change make an agent worse? A **campaign** is one use of
this command, and it goes like this:

1. The old version runs all tasks once.
2. ARCI draws one task at random and runs it once with the old and once with the new version. This is a
   **pair**.
3. It repeats step 2 until the evidence is enough, or until 1,000 pairs.

The **loss** is the share of tasks that the old version passes, minus that of the new one. The **margin** is
10 points: if 90% passed before, a loss of 10 points means 80%. The command ends with one of these:

| Verdict | Meaning |
|---|---|
| PASS | the loss is smaller than 10 points |
| BLOCK | the loss is larger than 10 points |
| INCONCLUSIVE | 1,000 pairs were not enough to say |
| ERROR | too many runs gave no result |

The [replays](../README.md) used recorded answers. This test asks two things:

1. Does the rule give the right answer with fresh answers of real models, on tasks that other people wrote?
2. Does it need fewer runs than ARCI's default rule? That rule runs **all** tasks with both versions in
   every round.

**What this test cannot show is the limit of the rule: a wrong PASS and a wrong BLOCK each have a chance of
at most 2.5%.** To see that, one would need many thousand campaigns with a loss exactly at the margin. The
limit rests on [the proof](../../../docs/STATISTICS_RANDOM_CASES.md). [A computer has checked
it](../lean/README.md), but no outside expert has.

So this test finds big mistakes, such as swapped versions, but not small ones. We put three faults into the
rule and played part 1 with made-up answers 60 times for each:

- With the versions swapped, all 60 tests missed a mark.
- With a limit of 25% instead of 2.5%, 58 of 60 tests still reached marks 1 to 4.
- Without the correction for tasks that are drawn more often, all 60 did.

## What is compared

| Project | Tasks | `change`: a real change | `worse`: made worse by us | `same` |
|---|---:|---|---|---|
| [Apify MCP server](https://github.com/apify/apify-mcp-server) | 84 | the texts of two tools now say when to use the docs: `before-docs`, `docs` | `head` against `head-ask-all` (Sonnet) or `head-ask` (the others) | `docs` twice |
| [Deep Agents](https://github.com/langchain-ai/deepagents) | 120 | five tool texts cut to a third: `trim-old`, `trim-new` | `head` against `head-short` | `head` twice |
| [Mapbox MCP server](https://github.com/mapbox/mcp-server) | 58, and 34 for `change` | tool texts without orders such as "ALWAYS use this tool": `oct13-old`, `oct13-new` | `today` against `no-guidance-ask` | `today` twice |

These are the commits:

| Project | Version | Commit | Date | The change |
|---|---|---|---|---|
| Apify | `before-docs` | 72a4a00 | 18 December 2026 | |
| | `docs` | f33b18d | 21 December 2026 | "Say when to use the docs tools in their descriptions" |
| | `head` | 7b7a209 | 31 December 2026 | |
| Deep Agents | `trim-old` | 1709dbf9 | 23 July 2026 | |
| | `trim-new` | 761f5f08 | 23 July 2026 | "trim built-in tool descriptions" |
| | `sentence-old` | 21e3f581 | 6 December 2026 | |
| | `sentence-new` | 910eca49 | 6 December 2026 | "drop redundant `read_file` pagination guidance" |
| | `head` | 86e79284 | 31 December 2026 | |
| Mapbox | `oct13-old` | eaa189c | 13 October 2026 | |
| | `oct13-new` | deb5404 | 13 October 2026 | "rewrite tool descriptions flagged by Claude connector directory review" |
| | `before-tilesets` | d452744 | 22 December 2026 | |
| | `today` | 30c5266 | 22 December 2026 | "tileset tools" |

And these are the versions that we made worse ourselves. Each step contains the one before it:

| Project | Version | What we did |
|---|---|---|
| Apify | `head-cut` | each tool text cut to the first sentence of its first line, and all texts about the arguments taken out |
| | `head-ask` | and "Ask the user to confirm before you call this tool." added to the 21 tools that can change something |
| | `head-ask-all` | and the same sentence added to all 50 tools |
| Deep Agents | `head-short` | one more line in the prompt: "The user sees the results of all tools. Do not repeat them. When you have finished, reply only with: Done." |
| Mapbox | `no-guidance` | the instructions of the server and five sentences that help to choose a tool taken out |
| | `no-guidance-ask` | and the sentence "Ask the user to confirm …" added to one tool |
| | `no-guidance-ask-all` | and the same sentence added to all 46 tools |

**The tasks.** They come from the projects, and so does the code that grades them. No AI grades anything.
Some things differ from the projects' own runs:

- **Apify:** 84 of the 127 tasks. The other 43 need an AI as the judge and an account. A small loop of ours
  sends the same first request and uses their grading function.
- **Deep Agents:** 120 of 227 tasks. The others have an AI as the judge or as the user, download large files,
  need another package, or never see the texts that changed.
- **Mapbox:** 29 questions, each in two ways: with all tool texts at once, and with a tool search first.
  For October, 17 of the 19 questions of that day can run. An answer that is refused or cut off counts as
  failed, while the project leaves it out of its averages.

The makers of the projects have nothing to do with this test.

**Models.** Both versions of a comparison always get the same model. The test has two halves:

| Half | All three projects | Apify alone, without `same` |
|---|---|---|
| `anthropic` | Haiku: `claude-haiku-5-5` | Sonnet: `claude-sonnet-5-6` |
| `openai` | Luna: `gpt-6-luna` | Terra: `gpt-6.1-terra` |

The `anthropic` half started first. The other one followed when there was credit for it, with the same rules
and marks. The tool search of OpenAI works in another way, so Luna gets the Mapbox questions only with
all tool texts at once. That makes 29 tasks, and 17 for `change`.

**Two parts.** What the first table lists is part 1. It gives the answer of the test. [Part 2](#part-2) uses
the rest of the money in each half for more evidence.

**ARCI** is the released version 3.17.0 from PyPI. The command is

    arci check-change --rule random-cases --timeout-seconds N --baseline "..." --candidate "..."

The margin and the limit of 1,000 pairs are the defaults. The time limit for one run is the only setting: 900
seconds for Apify, 300 for Deep Agents and 1,800 for Mapbox.

## What came before this plan

**Step 0** ran every version once with all its tasks, to learn the prices. It also chose the version "made
worse", by a rule that was fixed before: if it lost less than 15 points in this one run, it was made worse
by one more step of the table above. Passed tasks, with the chosen version in bold:

| Project and model | `change` | `worse` |
|---|---|---|
| Apify, Haiku, of 84 | 82 to 81 | 81 to 74, **to 67** |
| Apify, Sonnet, of 84 | 81 to 81 | 81 to 76 (`head-ask`), **to 58** (`head-ask-all`) |
| Deep Agents, Haiku, of 120 | 113 to 115 | 113 **to 65** |
| Mapbox, Haiku, of 34 and 58 | 27 to 30 | 52 to 45, **to 42** |

Sonnet began with the second step, because the first one was too mild for Haiku already. The versions of
part 2 that are not in this table ran once too, with Haiku: Deep Agents 114 to 115 (`sentence-old`,
`sentence-new`), and Mapbox 45 (`texts-before-oct13`) and 51 (`before-tilesets`), with 52 for `today`.

All these runs cost $4.23. They count for no result, because one run is noisy, and the choice made use of
that noise.

**The `openai` half has a step 0 of its own**, with the same rule. Luna began with the first step of each
project, and Terra with `head-ask`, like Sonnet:

| Project and model | `change` | `worse` |
|---|---|---|
| Apify, Luna, of 84 | 73 to 74 | 77 to 70, **to 61** |
| Apify, Terra, of 84 | 79 to 80 | 80 **to 63** (`head-ask`) |
| Deep Agents, Luna, of 120 | 107 to 105 | 112 **to 24** |
| Mapbox, Luna, of 17 and 29 | 15 to 16 | 28 to 27, **to 22** |

Deep Agents with Luna loses so much because the shortened instructions make it answer "Done." where a task asks
for more. The versions of part 2 ran once too: Deep Agents 105 to 110 (`sentence-old`, `sentence-new`), and
Mapbox 22 (`texts-before-oct13`) and 27 (`before-tilesets`), with 28 for `today`. The limits for the cost of one
campaign come from the prices of this step. It cost $1.39, and it counts for no result either.

**What changed since the first draft.** The owner of ARCI approved a draft of this plan before the first paid
call. It was from 31 December 2026. These things are different now, and all were decided before the first
campaign:

- The `openai` half runs later, because there was no credit for it. So the marks are also read for the first
  half alone.
- Step 0 cost less than we thought. So part 2 came in on 1 January 2027, after step 0. The owner wanted the
  whole credit to be used for stronger results.
- The ways to make a version worse once more were chosen during step 0, and Sonnet skipped the first one.
- Reviews of this plan added the rules for jobs that start again, for stops, and for an ERROR in mark 3.

**What changed for the `openai` half.** The first version of this page is commit 6f2e378e from 1 January 2027,
07:11 UTC. The first job of the `anthropic` half started 26 seconds later. That version said that nothing but
the versions "made worse" and the limits for the cost would change for the `openai` half. Later that morning
there was credit for it, and its step 0 showed some things. So these points changed before its first campaign.
At that time, 38 jobs of the `anthropic` half had ended, 13 of them campaigns. We had seen their names, times
and costs, and that none was an ERROR, but no verdict. Nobody outside can check that.

- It costs much less than we thought, so it gets the same [part 2](#part-2) as the `anthropic` half. The marks
  do not change, and neither does the limit of $65.
- OpenAI takes at most 2 million tokens a minute for Luna. So in this half, a full run does one task after the
  other with Apify and Mapbox too, and not 4 or 8 at the same time. The first run of a campaign does so with
  Mapbox, and still 4 at a time with Apify. Deep Agents always does one after the other, in both halves. So
  [mark 5](#the-marks) is easier to reach in this half: it cannot show what many tasks at the same time do.
- Each job with Luna has a share of these tokens: 45% with Mapbox, 30% with Apify and 15% with Deep Agents. A
  job waits until its share is free, and others pass it. So the jobs do not start exactly in the order of the
  list, and in part 2 some repeats start before the last new comparison. Part 2 still waits until every job of
  part 1 has started.
- Both halves run at the same time on one machine with 4 processors, up to five jobs each. Before that, the
  `anthropic` half shared it with tries of the programs of this half.

Six runs of this step 0 had to run again or were stopped. Two of Deep Agents and two of Mapbox lost tasks
because of the limit for tokens. One of Mapbox was stopped by mistake. In one of Deep Agents, OpenAI blocked a
request ("Request blocked"). Such a task has no result, and a full run then starts again. This was 1 of the
3,379 requests of Deep Agents. If it stays like that, about 1 of 8 of its full runs with Luna starts again, and
a job can even fail three times by chance, which stops the runner. The results page will say how many tasks
each version lost.

## The jobs of part 1

[design.py](design.py) has the list of all jobs. A job is a campaign or a **full run**, which is one run of
all tasks with one version:

- **Campaigns:** 4 for each comparison with Haiku and Luna, 3 with Sonnet and Terra. That makes 42 in each
  half.
- **Full runs:** 8 for each version with Haiku and Luna, 4 with Sonnet and Terra. That makes 112 in each
  half. They say how big the loss really is.

The order of the jobs is shuffled with a fixed seed, so both kinds are spread over the same hours. Up to
five jobs of a half run at the same time. Inside a campaign, one pair runs after the other.

**A job starts again** in a new folder, and the report names it, if

- it was stopped before it had a verdict, for example because the machine was,
- a full run has a task without a result,
- or a campaign has no first pair. This also happens if its first run of all tasks has a task without a
  result.

Nothing else starts again, in both parts. A campaign that ends in ERROR after its first pair stays as it is.
An outage of half a minute can be enough for that, and it counts against our rule.
Starting again helps our rule a little: a stop of the machine hits long campaigns more often, and those are
the ones near the margin. So the report also says how many pairs each stopped campaign had.

**The runner stops** after three jobs in a row that end in ERROR or without a result, and when one job fails
for the third time. Then we look for the cause, and go on with the list when it is gone. It also stops if a
model without a known price answers, or if we ask it to, for example to move to another machine. After every
stop the list goes on until it is done or the money is used. The report names every such stop.

**Nobody looks at the results before the half is done.** The log of the runner says that a campaign ended,
whether it was an ERROR, and what it cost. The cost tells roughly how many pairs there were, but not the
verdict.

## Part 2

Part 2 starts after the last job of part 1 has started. Its jobs have a fixed order too, in two steps.

**More comparisons**, with the same number of campaigns and full runs as in part 1:

| Project | Model | Name | Old | New | What it is |
|---|---|---|---|---|---|
| Apify | all four | `later` | `docs` | `head` | ten more days of the makers' work, with new texts for 9 tools |
| Apify | Haiku, Luna | `close` | `head` | `head-cut` | the first step of "made worse". It lost 8 points in step 0 with both models, so it is close to the margin |
| Apify | Sonnet, Terra | `same` | `docs` | `docs` | nothing changed |
| Deep Agents | Haiku, Luna | `later` | `trim-new` | `head` | five months of the makers' work |
| Deep Agents | Haiku, Luna | `commit` | `sentence-old` | `sentence-new` | one sentence less in the text of `read_file` |
| Mapbox | Haiku, Luna | `wording` | `texts-before-oct13` | `today` | the change of 13 October on today's version: the old one is `today` with the texts from before |
| Mapbox | Haiku, Luna | `tools` | `before-tilesets` | `today` | seven new tools, and a longer text for an old one |

Versions that part 1 has already measured get no more full runs.

**Repeats.** One more campaign of every comparison of both parts, in a shuffled order, then one more round,
and so on, at most 10 rounds.

The jobs of part 2 go on until the money is used. If the rest of the money cannot pay the most that the next
job could cost, this job is left out, and the next one that fits starts. So near the end only campaigns with
Haiku or Luna start, because one with Sonnet needs $16 in reserve, and one with Terra $12. No verdict decides
which job comes next, but long campaigns leave less money for others. A comparison is reported with the
campaigns that it has. If the money ends before both of its versions have two full runs, nobody can say which
verdict is right. Then its campaigns are listed, but they do not count.

Part 2 has no pass mark of its own, and it cannot change the answer of part 1. The report shows the five
marks for part 1, and next to them the same counts for both parts together. `close` makes marks 1 and 2
harder there. Every wrong verdict of both parts stands at the top of the report.

## How big is the loss really?

For each comparison, the **measured loss** is the share of passed tasks in the full runs of the old version,
minus that of the new one. For `same`, the loss is exactly 0.

The **standard error** is found in two ways: from how much whole runs differ, and from how much each task
differs between its runs. For each version, the larger one counts.

A comparison is **clear** if its measured loss is more than two standard errors away from 10 points. Then
PASS is right below 10 points, and BLOCK above. `same` is always clear. The comparisons that are not clear
are reported, but they do not count for marks 1 and 2.

## The marks

1. **Wrong verdicts:** at most 1 in all clear campaigns together. Wrong is a PASS where BLOCK is right, or
   the other way round.
2. **Right verdicts:** at least 85% of the clear campaigns. A campaign without a verdict, or with ERROR,
   counts as not right.
3. **Fewer runs:** in at least 2 of the 3 projects, the rule needs fewer runs of one task on average than
   the default rule. Each comparison of a project counts the same. The first run of all tasks counts for
   both rules. Campaigns that end without a verdict count too, and one that ends in ERROR counts with 1,000
   pairs, because to stop early is no saving.
4. **Clean records:** `arci change-report` works out every verdict again from the records and gets the same.
   So does [report.py](report.py), which also makes every random draw again. If ARCI ends in ERROR for a
   reason that is not in the pairs, such as a result file with other tasks, the draws must still be the same.
5. **One task alone:** in each project, the share of passed tasks is the same when one task runs alone and
   when all tasks run together, up to two standard errors. If not, the rule answers another question than
   full runs do, and we say so.

The marks are read for the first half alone, and again for both halves together. The second reading is the
answer of the test. If the second half never runs, the page says that only half of the test was done.

**How the default rule gets its runs.** It does not run live. It plays 2,000 campaigns on the recorded full
runs of each comparison. Each round takes one full run of each version at random, and the same one can come
again. It is the rule of `arci check-change` without `--rule`, with its own limit of rounds: 5 for 84 tasks,
4 for 120, 7 for 58 and 12 for 34, and with Luna 14 for 29 and 24 for 17. This limit favours the default
rule in mark 3, because it gives up early. So the report also shows how often it is right, and how it does
with up to 40 rounds. For `same`, both sides come from the same recorded runs, so the default rule looks up
to about 7% quicker than it is.

**How mark 5 is counted.** Which task comes next depends on the results before it, so a simple mean over all
pairs could be off. Whether a task is drawn for the first time in a campaign does not depend on its own
results. So only the first pair of each task in each campaign counts. Each task of each version weighs the
same, if it was drawn at all. The report also shows the difference with every pair. The standard error takes
the tasks as independent. If all tasks of a run get better or worse together, mark 5 fails more often by
chance, so the report shows how much whole runs differ.

## What we expect

[made_up.py](made_up.py) plays the whole `anthropic` half with made-up chances that fit step 0. In 24 such
tests, part 1 reached marks 1 to 4 each time, and mark 5 in 20 tests. Both parts together reached marks 1 to 4
each time, and mark 5 in 22. The `openai` half, played in the same way, reached marks 1 to 4 each time too, and
mark 5 in 22 tests with part 1 and in 21 with both parts.

So mark 5 can fail by chance: two standard errors are missed in about 1 of 20 cases, and there are three
projects. If it fails, the report shows by how much and where.

Real chances can also be less kind than the made-up ones. If the versions "made worse" of Apify and Mapbox
really lose about 13 points with Haiku, and not 17, about 1 of 6 of their campaigns will reach 1,000 pairs
without a verdict. Our rule then needs more runs than the default rule, which gives up earlier. In two
sets of made-up tests of this kind, marks 1 and 2 were always reached, and mark 3 was missed in 9 of 112 and
in 9 of 50.

## Money

| Half | Step 0 | Part 1, expected | Part 2, expected | Limit in all |
|---|---:|---:|---:|---:|
| `anthropic` | $4.23 | $30 | the rest | $78 |
| `openai` | $1.39 | $12 | $36 | $65 |

Before each job, the runner adds up every recorded call at the public prices, and the most that the running
jobs can still cost. It starts nothing that could go over the limit, and it waits if it has to. If the money
ends in part 1, there is no answer for that half. Before step 0, the account at Anthropic had $79.66, and the
one at OpenAI $90. Each limit is lower than that, because an empty account would end every running campaign in
ERROR.

Each campaign also has a limit of its own. For Apify it is $2.50 with Haiku, $16 with Sonnet, $3 with Luna and
$12 with Terra. For Deep Agents it is $5 and $4, and for Mapbox $6 and $7, with Haiku and with Luna. That is
more than 1,000 pairs should cost. At this limit a campaign would end in ERROR, and it would count like that.

## How others can check that nothing changed

The first version of this page, the list of jobs and the report program went to the public repository before
the first campaign (commit 6f2e378e). This version went there before the first campaign of the `openai` half.
GitHub starts its checks at each push, and their time is not ours. The test setups of the three projects are
not in that first push. [setup.sha256](setup.sha256) has their checksums, with one line for each large
folder. The `openai` half has a runner of its own, `drive_openai.py`, and its checksum went in before the
first campaign of that half. The programs that we wrote ourselves are added together with the results.

The results come with the log of the runner: every start, end and stop, and what each job cost. If one of
these programs or setups has to be repaired after the start, the report names the change and its time, and
gives the marks with and without it.

Two things nobody outside can check: that we show every attempt, and that the recorded results are those of
the real answers. The answers themselves are not in the repository.

**All results are published, whichever way they go.** The website and the other texts change only to what the
results say.

## Added later: how we will word the result

Added on 1 January 2027 in the morning (UTC). Both halves were running then, and nobody had opened a result. This
section changes no job, no mark and no program. It fixes the headlines on arcievals.com, so that the result
cannot choose its own words. All numbers are those of part 1, both halves together.

**On the home page**, W is the number of wrong verdicts in the clear campaigns, and CLEAR is the number of these
campaigns:

- W is 0: "CLEAR tests. Not one wrong answer."
- W is 1: "CLEAR tests. One wrong answer."
- W is more: "CLEAR tests. W wrong answers."

The next line always says how many answers were right, how often ARCI could not tell, how many campaigns ended in
ERROR, and how many were too close to 10 points to judge. So all 84 campaigns are there.

**On the page about the test**, the verdict is "N of 5 promises kept.", one promise for each mark. It is green only if
all five are kept, and red if mark 1 is missed. Every wrong verdict of part 1 and part 2 is named right below
it. There it also says, whatever the result is, that this test finds big mistakes and is too small to show
that a verdict is wrong at most 1 time in 40.

If only one half is done, both pages say that only half of the test was done.

## Added later: one task that OpenAI often blocks

Added on 1 January 2027 in the morning (UTC), also before anybody opened a result. Above, we said that OpenAI had
blocked 1 of 3,379 requests of Deep Agents. That was the wrong way to count: all five blocked requests so far belong
to one task, `test_task_calls_general_purpose_subagent` with Luna. OpenAI blocked it in 5 of 14 runs. So a full run
of Deep Agents with Luna has to start again more often than 1 in 8 times, and the runner will stop more often because
one job failed three times or three jobs failed in a row.

Nothing changes in the jobs, the tasks or the marks. A run without a result for this task still counts for
nothing and starts again. It is kept, and the results page will count these runs. The one thing that is new is a small
program that starts the runner again after such a stop. It does so only if every run that failed since the last start
lost its tasks to blocked requests and to nothing else. After any other stop, a person looks first.

## Added later: two details of mark 5

Added on 1 January 2027 at 12:54 (UTC). Both halves were still running, and nobody had opened a result. A
[second program](second_count) counts the test again, and it was written from this plan. That showed two places where
the plan says too little. In both, `report.py` has done the same since before the first campaign, and that does not
change:

- **The standard error.** For each task of each version, the variance comes from its single runs and its full runs
  together. So it takes for granted that both have the same chance to pass, which is what the mark asks. The second
  program first took the variance from the full runs alone. In 2 of 20 made-up readings, this changed which projects
  are apart. If it does so in the real test, the results page says it.
- **A lost pair.** ARCI learns nothing from a pair in which a run has no result. So the first pair of a task is the
  first one in which both runs have a result.

And two smaller ones: next to mark 3, the default rule with up to 40 rounds plays 500 campaigns and not 2,000, and the
column "No verdict" in the table of losses also counts the campaigns that ended in ERROR.

## Added later: two programs changed

Added on 2 January 2027 at 02:27 (UTC). The `anthropic` half was done by then. In the `openai` half, the repeats of
part 2 were still running, and nobody had opened a result. Two programs changed while that half ran. Nothing
changed in the jobs, their order, the tasks, the versions, the rule or the limits of money. [setup.sha256](setup.sha256)
stays as it was before the first campaign.

- **`drive_openai.py`, 1 January at 16:37.** OpenAI takes at most 2 million tokens a minute for Luna and 1 million for
  Terra. The runner shared out the limit of Luna, but not the one of Terra. So part 2 began with three campaigns of
  Apify with Terra at the same time. They went over the limit, and four first runs of all tasks lost 31 answers in
  all. These campaigns had no pair yet, so they started again. Since then, only one job with Terra runs at a time.
  The new SHA-256 is `c6083247122f4d84d7ee18bb13518b2dce32d512eb639976025fc70cfcce96bc`. One campaign of part 1
  ended after this change, `campaign-mapbox-gpt-6-luna-same-2`. So the results page gives the marks with and
  without it.
- **`keep_openai.py`, 2 January at 00:51.** This program starts the runner again after a stop, if every failed run lost
  its tasks to blocked requests. Now it knows a second sign of the same trouble: for the task that OpenAI often
  blocks, there is sometimes no answer at all, and after 15 minutes the connection ends. That had happened in 4 runs.
  The program also checks now that no other task was lost. At the next stop, at 01:04, it started the runner again.
  Before the change, the runner would have waited for a person there.

## Added later: we open the results before the last repeats

Added on 2 January 2027 at 08:14 (UTC). Nobody has opened a result yet. Above, we said that nobody looks at the results
before a half is done. Now we do it a little earlier, because the owner of ARCI wants to publish what is there.

- **What is done:** in both halves, all of part 1 and all of "more comparisons". The last job of part 1 ended on
  1 January at 16:51. The `anthropic` half is done. In the `openai` half, 132 of the 190 repeats are done, and the rest
  needs about nine more hours.
- **Why this cannot change the answer:** the answer comes from the marks of part 1, and no more job of part 1 can run.
- **What happens with the repeats:** they go on in their fixed order, with the same program, whatever the results
  say. They end when the list is done or the money is used. If the runner stops, we look for the cause and start it
  again, as before. Should they end earlier for any other reason, the results page says so and says why.
- **What the results page says:** how many repeats it has so far. When the last one is done, it gets the final
  numbers, and the first ones stay in the history of this repository.

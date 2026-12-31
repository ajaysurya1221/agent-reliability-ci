# Compare Waza results

[Waza](https://github.com/microsoft/waza) tests agent skills. `waza run` writes one JSON file per
model, with every run of every task. ARCI reads that file. ARCI 3.16.0 and earlier do not.

| You have | Command | You get |
|---|---|---|
| A file from `waza run --baseline` | `arci compare results.json` | Did the skill move the average? |
| Two files, one per version | `arci compare old.json new.json` | Did the average move between them? |
| An eval that you can run again | [`arci check-change`](#fresh-runs-in-turns) | PASS, BLOCK or INCONCLUSIVE on fresh runs in turns |

The first two read saved results. They cannot see [when each side ran](#when-each-side-ran).

## Results you already have

```sh
waza run eval.yaml --baseline -o results.json
arci compare results.json
```

OLD is the side without the skill, NEW the side with it. For two versions of a skill, run each once
and give both files:

```sh
arci compare old.json new.json
```

If such a file is from `--baseline`, choose its side, for example with `--old with --new with`.
[What the answer means](compare.md).

**Make both files with the same Waza version.** Two versions can grade the same answer differently. In a
made-up eval with the same answers in both files, the Waza version alone ended in BLOCK. No command of ARCI
notices every such case, and the files do not name their Waza version. So write it down
(`waza --version`). [What changed in 0.43.0](#limits).

To apply a loss limit that you set, turn each file into JSONL first. That is a plain text file with one
result per line. For a file from `--baseline`, add `--arm with` or `--arm without`:

```sh
arci convert --from waza old.json --out old.jsonl
arci convert --from waza new.json --out new.jsonl
arci verdict-rule --tasks old.jsonl new.jsonl --out rule.yaml
arci verdict rule.yaml --baseline old.jsonl --candidate new.jsonl
```

`arci audit --from waza results.json` looks for gaps and for tasks whose repeats disagree. It takes a
file with one side. For a file from `--baseline`, audit the JSONL of one side.

## When each side ran

With `--baseline`, Waza first runs everything with the skill and then everything without it. If the eval
uses a [judge that compares both answers](#what-the-outcomes-mean), it is the other way round. Two files
made one after the other have the same problem: all runs of one version come before all runs of the other.

So if the model service has a bad minute, it can hit one version alone. That version then looks worse, and
ARCI cannot tell this from a real loss. If it hits the old version, a real loss can stay hidden. More runs
per task do not solve this, because all runs of a version still lie together. The 95% range of
`arci compare` does not cover it either.

`arci verdict` pairs run 1 of the old file with run 1 of the new file, run 2 with run 2, and so on. The
number is all that these two runs have in common. They did not run at the same time.

**Random Launch Order does not help with such files.** With this rule of `arci check-change`, chance
decides in each round which version runs first. That works only if ARCI draws the order before the runs
and then starts the runs in that order. Here the runs are over, and one version ran completely before the
other. No later step can change that. So do not use the rule file of such a campaign (`arci-change/10`)
with saved Waza files. `arci verdict` would take it, because the files do not show which version ran
first, but its 2.5% limit for wrong verdicts would not hold.

## Fresh runs in turns

For a safer answer, let the two versions take turns. `arci check-change` starts both versions once per
round, one after the other. Which one goes first changes from round to round. Save this as `run-waza.sh`:

```sh
#!/bin/sh
# Usage: run-waza.sh EVAL OUT
waza run "$1" --trials 1 --no-cache -o "$2.json"
arci convert --from waza "$2.json" --out "$2"
```

Put the two versions into two folders, each with its eval file and its skill. Tasks and checks must be
the same in both, because ARCI does not compare them here. Then run:

```sh
arci check-change --format jsonl --max-rounds 20 \
  --baseline 'sh run-waza.sh old/eval.yaml {out}' \
  --candidate 'sh run-waza.sh new/eval.yaml {out}'
```

This starts `waza run` up to 41 times: once to list the tasks, then twice per round. Each start runs
every task once, so [check the cost first](plan-change.md). By default, ARCI stops a start after 600
seconds. Raise that with `--timeout-seconds` if your tasks need longer.

If both versions are in one Git repository, commit `run-waza.sh` too. Then one command is enough, and
ARCI [takes the old version from `main`](check-change.md#check-your-branch-against-main):

```sh
arci check-change --against main --format jsonl --max-rounds 20 \
  --command 'sh run-waza.sh eval.yaml {out}'
```

- `--trials 1` matters. Waza would otherwise do all repeats of one version in a row again.
- `--no-cache` matters. An answer from Waza's cache is not a fresh run.
- Leave `max_attempts` at 1. With more, Waza repeats a failed run and keeps the last try.
- Leave `fail_fast` off. With it, Waza stops at the first failed task. The later tasks are then not in
  ARCI's list, so a loss there can end in PASS. The line `arci check-change plan` has the number of tasks:
  check that it is yours.
- Waza ends with status 1 if a task failed and with 2 if a run ended in an error. The script goes on in
  both cases, because the file has the details. If Waza writes no file, `arci convert` fails, and ARCI
  stops with ERROR. That is neither PASS nor BLOCK.
- An errored run is neither a pass nor a fail. It makes PASS and BLOCK harder to reach. If more than 1 in
  100 planned pairs have one, rounded up, ARCI stops with ERROR.
- Turns make it less likely that a bad moment hits only the launches of one version. It can still hit one
  launch of a round. Random Launch Order is made for that: add `--rule random-order` to either command. It
  has [conditions of its own](check-change.md#random-order-rule), and with steady launches it mostly needs
  more rounds. [Which rule to use](check-change.md#which-rule-to-use) compares the rules.

These commands were tried with Waza's offline mock engine, the first one also with `--rule random-order`.
A version with worse notes got BLOCK, and a wrong path to the eval file ended in ERROR. They were not
tried with a real model.

Waza can also plan and collect fresh pairs itself. See its [controlled
comparisons](https://github.com/microsoft/waza/blob/main/docs/CONTROLLED-COMPARISONS.md) for what they
cover.

## What the outcomes mean

ARCI follows the status that Waza gave each run. It does not grade again.

| Run in the file | Outcome |
|---|---|
| `passed` | `pass` |
| `failed`, also if a check broke with an error | `fail` |
| `error` | `error` |
| `skipped`, from `--skip-graders` | `error`, no grade |
| `passed` without any check | `error`, no grade: nothing was checked |
| `failed`, only because of checks that could not run at all | `error`, no grade |
| planned, but not in the file | `error`, absent |

- **A check that breaks with an error counts as a `fail`, as in Waza.** A wrong answer can cause the error:
  `re.search('shelf ([0-9]+)', output).group(1) == '4'` raises one if the answer names no shelf. A mistake
  in the check can cause it too. `arci compare` and `arci convert` say how many runs failed for this
  reason alone.
- **The exception is a check that could not run at all.** That is a script that was too slow or could not
  start, or a text pattern that is not valid. Waza writes `failed` for these too, but the file also names
  the cause. ARCI then gives no grade, because the check came to no result. If another check really
  failed, the run stays a `fail`.
- **A script that is too slow because of the agent**, for example if the agent's code never ends, gets no
  grade either. A real loss can then end in "cannot tell" or ERROR. Let the script stop itself before
  Waza's limit, for example with `timeout 20`. That counts as a `fail`.
- **A limit on turns or tokens** under `expected.behavior` (`max_iterations`, `max_tokens`) also fails if
  Waza recorded no usage for the run, from Waza 0.43.0 on. ARCI counts that as a `fail`, as Waza does, even
  if the answer was right.
- **A check between two turns** with `on_failure: stop` ends the run as `error` in Waza, also when the
  answer was wrong. ARCI keeps that.
- **A judge that compares both answers** runs only on the side with the skill, so the two sides do not
  have the same checks. `arci compare` leaves such tasks out, and refuses the file if all tasks have such
  a judge. Do not use `arci convert` and `arci verdict` for them, because they do not look at this.
- **`waza grade`** grades saved answers again, but not everything. It does not repeat the checks between
  two turns. In a file from `--baseline` it grades only the side with the skill, so that side can have
  stricter checks than the other. ARCI refuses the file if one of the two shows. After `--skip-graders`,
  the checks between two turns never ran, and nothing shows that.
- **The planned number of runs** is `runs_per_test` in the file. A task without any run, for example after
  a failed `before_task` hook, counts with all its runs. In a file with results from Harbor, this is the
  largest number of runs that Waza found, not the plan. ARCI also reads the [Harbor job folder](harbor.md)
  itself.
- **`arci compare` knows more than two kinds.** Crashed and absent runs count as fails in its [second
  answer](compare.md#what-counts), and runs without a grade do not. `arci convert` writes `error` for all
  three and says how many there are.
- **A changed test.** If the prompt or the name or type of a check differs between two runs of a task,
  `arci compare` does not compare them. `arci audit` says how many such tasks there are. `arci convert`
  does not look at this. ARCI does not notice a change inside a check, such as another expected word.
- **Two cases that look changed.** A prompt from a table with `{{.Timestamp}}` or `{{.JobID}}` differs in
  every command, and with `{{.Timestamp}}` also between the two sides of `--baseline`. And if a simulated
  user ends the talk early in some runs, a later check between two turns is missing there. `arci compare`
  leaves such tasks out.

`arci compare` and `arci convert` also say so if runs had more than one try, or if tasks came from
Waza's cache.

## What is refused

`arci convert` writes nothing, and `arci compare` gives no answer, if

- the file is larger than 64 MiB, is not valid JSON, has a key twice or nests deeper than 64 levels;
- `schemaVersion` is not 1.x (a file without one is read);
- two tasks have the same id, or an id is longer than 1,000 characters;
- a run has no run number, or one that is there twice or is above the plan;
- a run has a status that is not in the table above, or is `passed` although a check in it failed;
- the file plans more than 100,000 runs;
- `waza grade` graded one side of a `--baseline` file again;
- it holds only the runs without the skill, because Waza ended before the runs with it.

If Waza is stopped, it leaves a file only with `--output-dir`, in the folder `.partial`. `arci compare`
reads it and says so. `arci convert` and `arci audit` refuse it. The same holds for an import from Harbor
that Waza marked as incomplete. If Ctrl-C ended the script of a check, the run has no grade. Other checks
that ran at that moment can be in the file as `failed`.

## Limits

- **Checked with** Waza 0.42.9, 0.43.0 and Waza's `main` at commit `b0f05ae1` (31 December 2026). All write
  `schemaVersion` 1.9. The test files come from Waza's mock engine, with a made-up library as the task.
  No file from a real model run was at hand. An import from Harbor was tried only with the small sample
  job in Waza's own tests.
- **Not read:** scores and weights, Waza's own summary, statistics and skill impact, trigger results,
  transcripts, times and tokens. ARCI knows pass or fail for a Waza run, and no score between them.
- **Waza 0.42.9 and 0.43.0 grade differently.** Waza 0.43.0 checks the rules under `expected.behavior` of a
  task and names this check `_behavior`. In `waza run`, 0.42.9 ignored them. `arci compare` notices the
  extra check and leaves such tasks out, or gives no answer if all tasks have such rules. `arci convert`
  and `arci verdict` do not notice it. In 0.43.0, `code` and `program` checks also see more of each tool
  call. No command notices that, because the check keeps its name. One file from `--baseline` and [fresh
  runs in turns](#fresh-runs-in-turns) do not have this problem: the same Waza makes both sides.
- **Waza's own summary can show other rates.** From 0.43.0 on, a file from `--baseline` has a
  `skill_impact_summary`. It counts a check that could not run, for example one that was too slow, as a
  fail, and ARCI gives that run no grade.
  It also uses only pairs in which both runs ended as `passed` or `failed`. ARCI uses every graded run.
- **The file does not name** the Waza version, tasks that a filter such as `--task` left out, or tasks
  that never started because of `fail_fast`. A task that is missing in both files leaves no trace, so
  give `arci compare` [your list of planned tests](compare.md#what-counts) with `--plan`.
- **Earlier tries are gone.** With `max_attempts`, the file has how many tries a run had, but not their
  results. If only one side was repeated more often, it looks better than it is.
- `waza run --reporter junit:FILE` writes one result per task, not per run. Use the JSON file.

# Does `arci compare` earn its place? Registration

Written on 25 December 2026, before the registered run. The rules under test are in
[design record 0044](../../docs/design/0044-compare-saved-results.md).

**The question.** Does the command stay within its error limit when grades are missing, and does it
say more than two simple scripts would?

**If it misses one limit below, the command does not ship.** The results are published either way, in
`docs/results/compare-check.md`.

## What was seen before

A rough copy of the rules went through a trial run on 25 December 2026: the same kinds of simulated
results, without real files, with 1,500 comparisons per cell at 60 tests and 300 at 300 tests. It met
the limits on simulated results. So these limits are no surprise, and this run is a check of the real
command on real files with new seeds. It is not a discovery. The Terminal-Bench counts in the
results page were seen before too.

`run.py` itself was tried out twice with other seeds and 40 comparisons per cell. The first trial met
every limit. The second missed one: on 60 complete tests that were truly worse, the command was right
8 times and the plain script 19 times, which is 42% and not half. On the four cells of that kind in
both trials together it was 59 against 102, or 58%. Reviews between the trials and after them found
faults in the command and in this script. All were fixed before the registered run, and no number in
a limit was changed. The Reading limit was reworded twice: it leaves out the faults that no file can
show, and it checks the tests by name and the grades test by test.

**There are two runs.** The first registered run (commit 023474b2) met every limit. More reviews
followed. They changed the advice, several refusals and one rule: a table without an `outcome` and
without a `score` column is refused. By the rule at the end of this text the whole run is repeated
with the same seeds, and the second run is the one that counts.

## Simulated results

Each comparison makes up two sets of results, writes them as files the way a real tool does, and runs
`arci compare` on the files.

- **Tests.** 60 or 300. The pass rate of each test in OLD is drawn evenly between 30% and 70%, so the
  tests differ from each other. Every test is run once per side.
- **True change.** Four cases: every test 20 points better, every test 20 points worse, no test
  changed, and half the tests 30 points better and half 30 points worse, which is no change on
  average.
- **1,000 comparisons per cell.** A cell is one situation, one size and one true change.

**Situations that a file can show**

| Name | What happens to the results |
| --- | --- |
| complete | nothing |
| crash | each failed run of NEW is recorded as a crash with chance 1/2 |
| gone from NEW | each test that NEW fails is missing from its file with chance 7/10 |
| judge down | each run of NEW has no grade with chance 1/4, whatever it did |
| gone from both | each test that NEW fails is missing from both files with chance 7/10; the list of planned tests is given with `--plan` |
| never graded twice | odd tests have no grade in OLD, even tests have none in NEW |
| check changed | each test of NEW is graded by another check with chance 3/10; that check turns a pass into a fail with chance 1/2; the file shows that the check differs |
| failures rerun | a failed run of NEW is repeated until it passes, at most three runs in all; the file keeps all of them; `--runs 1` is given |
| three tests | nothing; three tests instead of 60 or 300; in the mixed case one is better, one worse and one unchanged |

"Failures rerun" is also run without `--runs`. The command must then name no winner, ever.

**Faults that leave no mark.** These are run and published. They do not decide, because no reader of
the file can see them: a judge that is down and saves a zero (chance 1/4), a changed check without a
mark, a test gone from both files with no list, and a rerun that replaces the failed run.

**File formats.** They take turns within a cell, among those that can hold the situation: JSONL, CSV,
skill-creator, `claude plugin eval`, SWE-bench, promptfoo and Inspect AI. Harbor writes one folder per
run, so it takes only the first five comparisons of each cell with at most 60 tests. The exact list
is `FORMATS` in `run.py`.

**Seeds.** The text `compare-check/1/SITUATION/SIZE/CHANGE/NUMBER` seeds each comparison. The trial
run used other seeds.

## The two scripts it is compared with

Both get the rows of the same files, already read. Where a list of planned tests is given, the strict
script gets it too.

- **Plain:** match the tests by name, average the graded runs of each test, count how many went up
  and down, and use the exact two-sided sign test at 5%.
- **Strict:** refuse if any test does not have exactly one graded run on each side, or if its checks
  differ. Otherwise the same as plain.

## Limits

A **false winner** is "better" when the true average change is zero or less, or "worse" when it is
zero or more. "Cannot tell" and a refusal are neither right nor false. Points are percentage points of
the comparisons in a cell. A situation counts for a limit only if it meets it in every cell named.

| Check | Limit |
| --- | --- |
| Reading | for every simulated comparison of a situation that a file can show, with or without `--runs`: the tests by name, the planned runs, the grades that count for each test, the passes per file and every missing run with its cause are the ones that were made up; no refusal |
| False winners in the main answer | at most 5% in every cell of every situation a file can show |
| Reruns without `--runs` | no winner in any comparison |
| Against the plain script | at least 10 points fewer false winners, in at least 3 situations, at both sizes and in both cases without an average change |
| Against the strict script | at least 10 points more right answers when NEW is 20 points better, in at least 2 situations, at both sizes |
| Complete files | right answers when NEW is 20 points better and when it is 20 points worse: at least half as many as the plain script at 60 tests, and at least 95% as many at 300 |
| The second answer, a true loss | NEW 20 points worse, in "crash" and "gone from NEW", at both sizes: at least 90% as many right answers as in the same cell of "complete" |
| The second answer, no change | in "crash" and "gone from NEW", at both sizes and in both cases without an average change: at most 5% false winners |
| Public files | every count in `public/expected.json` |
| Hidden grades | every range from a cut file contains the range from the full file |

**Public files.** `public/` holds result files from public repositories, with their sources and
licences. `public/expected.json` says what each comparison must show. I counted those numbers from
the files without the command, before the first run on them in this folder.

**Hidden grades.** The public Terminal-Bench table in `research/independent-review-2026-12/data/`
holds 55 pairs of submissions with the same checks and at least five runs of every test, in which each
of the first five runs has a grade. For each pair, grades of the
second submission are hidden in three ways, twice each: every run with chance 1/10, every failed run
with chance 1/2, and whole tests with chance 1/5. The tests and the five planned runs are given.

## How it is run

```sh
python -B research/compare-check/run.py all --out research/compare-check/results.json
python -B research/compare-check/run.py judge research/compare-check/results.json
```

The first command writes the counts. The second applies the limits and exits 1 if one is missed, or if
the file is not the whole registered run. If a
fault in `run.py` itself shows up, I fix it, say so on the results page and run everything again. A
change to the command that can alter an answer repeats the whole run.

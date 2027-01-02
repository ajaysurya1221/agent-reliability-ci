# Compare two saved results

You have the results of an old and a new version, and the new score is higher. Is that real? `arci compare` reads the files your eval tool already wrote and answers **better**, **worse** or **cannot tell**. It counts missing grades instead of leaving them out. It needs `agent-reliability-ci` 3.13.0 or newer, runs nothing and sends nothing.

```sh
pip install agent-reliability-ci
arci compare --example
```

```text
Grade: pass or fail. 60 tests, each run once.

                                   OLD            NEW            change
Each file alone, graded runs       35/60  58.3%   28/30  93.3%   +35.0
Same 30 tests, graded in both      20/30  66.7%   28/30  93.3%   +26.7
Crashed or absent counts as fail   35/60  58.3%   28/60  46.7%   -11.7

Answer: cannot tell. 30 of 60 tests crashed in NEW. Depending on how those would have gone, NEW is anywhere from 11.7 points behind to 38.3 points ahead. With luck included: -32.7 to +55.5 (95%).
If the crashes count as fails: cannot tell either. Range -32.7 to +10.0 (95%).

Next: Find out why they crashed. If NEW caused it, use the second answer, which counts them as fails. If an outage hit them at random, rerun those 30 tests. If you cannot tell, run both versions again.
```

The command then lists the tests without a grade and the limits of the answer.

The results are made up. Half of the new version's tests crashed. Leave them out, and it looks 35 points better. Nobody can tell from these files whether that lead is real.

## Use your own files

```sh
arci compare old.jsonl new.jsonl
arci compare benchmark.json
```

One file is enough when it holds both sides. For a skill or plugin, OLD is the side without it and NEW the side with it. For two versions in one file, `old_skill` and `new_skill` are known too. For other names, ARCI lists the sides and asks for `--old NAME --new NAME`.

| Your tool | Give ARCI | Good to know |
|---|---|---|
| Your own script | JSONL or CSV with `task_id`, `outcome` (`pass`, `fail` or `error`) or `score` (0 to 1, empty if not graded), and `round` from 1 for repeats | `task_checksum` is optional. When it differs, the test counts as changed. |
| Anthropic's skill-creator | `benchmark.json`, or its iteration folder | The file leaves out runs without a grade. The folder shows them. |
| `claude plugin eval` | the `--json` file or `aggregate-result.json` | A crashed run is missing, although the file scores it 0. Make both files with the same `--ablation` and the same `--mocks`: they can change which checks count, or leave a check nothing to look at. |
| SWE-bench, OpenHands | the report with `resolved_ids` | An empty patch is a fail, as in the harness. |
| Harbor, Terminal-Bench | the job folder | Uses the reward. `--grade pass` counts reward 1 as solved. |
| Inspect AI | a log, JSON or `.eval` | Choose with `--score NAME` when a log has several scorers. Numbers need `--pass-at-least 1/2`. Zstandard `.eval` files need Python 3.14 or newer. A JSON log opens on every version. |
| promptfoo | the JSON export | Two prompts in one file: `--old 0 --new 1`. Every test needs the same number of repeats. Results from the cache are refused, so run it with `--no-cache`. |
| Waza | the JSON file of `waza run` | From 3.17.0. With `--baseline`, one file holds both sides. Waza runs one side after the other: [what this means](waza.md#when-each-side-ran). |

ARCI tells the formats apart by their content. `--from` names one yourself.

**In your browser.** [ARCI Compare](https://arcievals.com/compare/) gives the same answer without an installation. If your results are pass or fail and both sides have the same runs, it also shows every task that changed. It reads the first four kinds of files in the table, and your files stay on your computer. For folders and the other tools, let the command write its answer and open that file there:

```sh
arci compare jobs/old jobs/new --json answer.json
```

## What counts

**Tests.** Every test that is in either file, or in the list that a file carries. A test that is missing from both files leaves no trace, so give the planned tests when you have them:

```sh
arci compare old.jsonl new.jsonl --plan tests.txt
```

`tests.txt` has one name per line. It must be the list you planned with, not a list made from the results. Use the names that ARCI prints. For promptfoo that is the description with a code, such as `refund #e46d18bde888963a`.

**Runs.** Harbor, Inspect AI, promptfoo, SWE-bench and Waza files state the planned number themselves. Then that number counts, and `--runs` cannot change it. Otherwise, if every test has the same runs in both files, that is the plan. If not, some failures may have been run again, so ARCI names no winner until you say how many runs were planned: `--runs 3`, or `--runs 1,3` when OLD and NEW differ.

**Missing grades.** A run is missing if it crashed, was not graded, or is not in the file, or if the runs of its test had different tasks or checks. Each missing grade is tried as the best and as the worst result for NEW. The answer is better or worse only if it holds both times.

**The second answer** counts crashed and absent runs as fails. Use it when the new version caused the crashes. Do not use it when an outage did.

## What the 95% means

If nothing changed on average, at most 1 comparison in 20 names a winner by luck. This holds for any number of tests, for tests that differ from each other, and for scores as well as for pass and fail. It is a [published proof](https://arxiv.org/abs/2603.10329v4) from October 2026, still a preprint. [Design record 0044](../design/0044-compare-saved-results.md) explains it.

It asks for three things:

- **The files hold what happened.** In [our own test](../results/compare-check.md), ARCI named a false winner in 96% of comparisons with 60 tests when the last rerun had replaced each failed run. No reader can see that in a file.
- **Tests fail independently.** One outage, one bad judge or one shared bug that hits many tests breaks it.
- **Nothing was chosen after seeing the results:** not the files, the tests, the grade or the pass mark.

Grading saved outputs later and comparing again is fine. Adding tests until the answer changes is not.

**How many tests do I need?** At least 6, however often each is run. With 60 tests run once and a true gain of 20 points, ARCI names the winner about 1 time in 3. With 300 tests it nearly always does. When the failures of the new version crash or vanish, the first answer almost never says "worse", even for a true loss of 20 points. The second answer does, about as often as on complete files. [How it was tested](../results/compare-check.md)

## In CI

```sh
arci compare old.jsonl new.jsonl --plan tests.txt --require-complete --markdown - >> "$GITHUB_STEP_SUMMARY"
```

| Exit code | Meaning |
|---|---|
| 0 | A finished answer: better, worse or cannot tell |
| 1 | Only with `--require-complete`: a planned run has no grade |
| 3 | The files cannot be compared, an option does not fit, or an output file exists already. The message says why. |

`--markdown` writes a summary without test names, paths or digests. `--json` writes everything, with the name of every test that has no grade (`arci-compare/1`). `-` prints either on the screen.

This is not a release gate. To decide whether a change can ship, run both versions again with [`arci check-change`](check-change.md).

## Which command for which question

| Question | Command |
|---|---|
| Did the average really move between two saved results? | `arci compare` |
| Is a result file complete, and how much do repeats differ? | [`arci audit`](audit.md) |
| Do saved results pass a loss limit that I set? | [`arci verdict`](verdict.md) |
| Can I ship this change? | [`arci check-change`](check-change.md) |

## What it cannot see

Some faults leave no mark in a file: a crash saved as a plain zero, a check that changed without a version, a failed run that its rerun replaced, and a test missing from both files when you give no list. In [our own test](../results/compare-check.md) these fooled ARCI too.

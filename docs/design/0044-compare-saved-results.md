# 0044: say whether the average really moved between two saved results

Record of 2026-12-25. The maintainer made an exception to "nothing is scheduled" for it: no user
asked. It adds `arci compare` and changes no verdict, no rule, no stored record and no output of
another command. This record sets no version and authorizes no release.

## The question

People have two result files that some tool wrote, and ask whether the difference is real. Two
things hide the answer.

- **Missing grades.** A run crashes, a judge is down, a test is gone. Most tools leave such runs out
  without saying so, and what is left can point the wrong way.
- **Luck.** The same agent run twice does not give the same score.

`arci audit` describes a file and never decides. `arci verdict` applies a loss limit that somebody
set. `arci check-change` needs fresh runs. None of them answers the plain question.

`arci compare` reads one or two saved results and says **better**, **worse** or **cannot tell**. It
never says PASS or BLOCK and cannot approve a release.

## The rules

1. **What is measured.** The average change over the planned tests, each test counted once. The
   grade is the one the source tool averages: pass or fail, or a score from 0 to 1 (skill-creator's
   pass rate, Harbor's reward, a `score` column). Where a file holds both, `--grade` picks one. A
   JSONL or CSV file with both needs it. A file without the chosen grade is refused, and so is a
   table with neither column, because a grade under another name must not look like a missing one.
   ARCI never sets a pass mark of its own. Two tools bring one: Inspect logs take `--pass-at-least`,
   and Harbor counts a reward of exactly 1 as solved.
2. **Which tests.** The list given with `--plan`. Without it, every test that either file lists or
   contains. A test that one file lists and the other does not have is missing there. If neither
   file has a list of its own, the report says that a test missing from both files would not show.
   The list cannot be one of the two results, because a result cannot show what it lost. Tests
   outside it are left out, with their number and their averages.
3. **How many runs per test.** First the tool's own setting, which `--runs` cannot overrule. Then
   `--runs`. Then the number in the files, if every test in both files has the runs 1 to that number
   and no setting says otherwise. If nothing settles it, no winner is named. Reruns of failures
   could be hiding in uneven counts, and also in two regular files with different counts. What a
   tool states about its own file still holds for that file, even when nothing settles the other
   one. Runs are matched by their number: a gap is a missing run, and runs above the planned number
   are left out and counted.
   Settings that are not trusted: skill-creator always writes three, and `claude plugin eval` keeps
   the case's `runsPerCase` when `--runs` overrides it (record 0022).
4. **What is missing.** A run that crashed, has no grade or is not in the file. A crash is missing
   even when the tool scores it 0. A finished run that the tool scores as a fail stays a fail, such
   as an empty patch in SWE-bench. If the runs of a test that count differ in their task or their
   check, on one side or across both, its grades are missing on both sides, while a crash or a gap
   keeps its own cause. If that is so for every test in both files, the command refuses, because
   nothing is left to compare.
5. **One range covers missing grades and luck.** Each test is taken at its worst and at its best for
   NEW. The lower end of the range is computed from the worst values and the upper end from the
   best.
6. **The word.** Better if the range is above zero, worse if it is below, otherwise cannot tell. An
   end within 0.0000001 points of zero counts as touching it. The word is decided before rounding.
   The reason for "cannot tell" is the first that fits: fewer than six tests, planned runs unknown,
   no test changed, missing grades (filling them all for NEW or all against it would settle the
   answer), luck.
7. **The second answer.** When runs crashed or are absent, a second answer counts them as fails. It
   is the one to use when NEW caused the crashes. It misleads when an outage did. It is not printed
   when both answers say better or both say worse. A failed judge or a changed check stays missing
   there too.
8. **Exit codes.** 0 for any finished answer and 3 for input that cannot be compared.
   `--require-complete` adds 1 when a planned run has no grade. It needs a list of tests and a
   number of runs.
9. **One file with both sides.** OLD is the side without the skill or plugin and NEW the side with
   it, or `old_skill` and `new_skill`, the names that skill-creator uses for two versions. For any
   other names, or if a file holds more than one such pair, the command lists the names and asks.
   It never guesses.
10. **Privacy.** Nothing leaves the computer. Test names appear on the screen and in `--json`.
    `--markdown` holds no test name, side name, path or digest.

## The range

Move each test's change from between -1 and +1 to a value `x` between 0 and 1, `x = (1 + change) / 2`.
Let `A_k` be the average, over all groups of `k` tests, of the product of their values. The lower
end of the average change is

```text
2 * max over k of (0.025 * A_k) ^ (1 / k)  -  1
```

and the upper end is the same for the mirrored changes, with its sign turned.

This is Theorem 5.2 of Ming, Ramdas, Shen, Wang and Waudby-Smith,
[Combining e-values using demi-supermartingales](https://arxiv.org/abs/2603.10329v4) (version 4, 20
October 2026), in the form of its equations (74) to (77). It is a preprint.

Why it holds, in short. Let the values be independent and not negative, with averages `m_i` whose
mean is `m`. Divide each value by its own `m_i`, and weight it by `m_i / m`. The weighted averages of
products `B_0 = 1, B_1, ..., B_n` form what the paper calls a demi-supermartingale (Lemma 5.1), and
for those the chance that the largest one reaches `1 / a` is at most `a` (Lemma 2.3, which extends
Ville's inequality). Maclaurin's inequality gives `A_k / m^k <= B_k` for every `k`. So the chance that
some `0.025 * A_k` exceeds `m^k` is at most 0.025, and `m` lies above every
`(0.025 * A_k) ^ (1 / k)` in at least 97.5% of comparisons.

What this gives, and what it asks for:

- The tests may differ in every way. The number of tests may be small. No random numbers are used.
- The tests must be independent. One outage or a changed judge that hits many at once breaks it.
- `A_k` grows when any value grows. So taking a missing grade at its worst gives the lowest range,
  whatever the reason for the gap, and the word holds for every way of filling the gaps.
- A smaller set of group sizes still gives a valid end. The code tries at most 25,000,000 steps per
  end, which starts to matter above about 5,000 tests. For 10,000 tests of which five changed, the
  range is wider by less than 0.2 points.

I followed the paper's proof step by step, except for one lemma that it takes from another paper. An
exact search over two to eight unlike tests, at 2.5%, 10% and 50% per end, finds no end that misses
more often than it may. It is part of the test suite.

**What it costs.** The usual exact paired test flips the sign of each test's change at random. It
settles more: on 2,016 pairs of public Terminal-Bench results, with missing grades at their worst,
1,368 against 1,184 here. That test is exact for "nothing changed on any test". It is not proven for
"the average did not move", when some tests improve and others get worse. The narrower interval of
Gaffke is proven only when every test has the same true change; for unlike tests its lower end can
miss with a chance of 2.52% instead of 2.5%.

**What it cannot say.** When the failures of NEW crash, the first answer almost never says "worse",
because each missing grade could have been a pass. That is what the second answer is for.

## Limits

- The files, sides, tests, runs, grade and pass mark must be chosen without looking at the results.
- Grading saved outputs later and comparing again is fine. Replacing a lost run with a new one is
  fine only if the loss had nothing to do with the result. Adding tests until the answer changes
  breaks the 95%.
- Some faults leave no mark in a file, and no reader can see them: a crash that was saved as a plain
  zero, a check that changed without a version, a test gone from both files without a list, a failed
  run that its rerun overwrote.
- The answer is about these tests.

## The parts

`src/arci/compare/`: `inputs.py` turns each format into a side, `grades.py` aligns the two sides into
one table, `bounds.py` computes the range, `answer.py` decides and writes the answer, the next steps
and the limits, `report.py` writes the first line, the remarks, text, Markdown and `arci-compare/1`
JSON, `cli.py` is the command.

`compare/second-opinion.js` is the same engine for the Compare page, with readers for JSONL, CSV,
skill-creator, `claude plugin eval` and SWE-bench. Both must give the same words, and the same numbers
to 0.000000001, on the whole files in `tests/unit/compare/vectors.json`. A page cannot read a folder,
so skill-creator folders and Harbor jobs reach it through the command's `--json` file.

New readers: `importers/swebench.py` and `importers/skill_creator.py`. `importers/detect.py` tells the
formats apart by their content. Three existing readers accept incomplete files when the caller asks:
partial plugin evals and uneven runs, Inspect logs that were cancelled or ended with an error, and
Harbor jobs with unfinished trials. `arci convert`, `arci verdict` and `arci check-change` do not ask
and refuse such files as before. An unfinished Harbor trial comes first among the runs of its task,
because a later one may have replaced it. promptfoo files with uneven repeats stay refused.

The sentence that `arci convert` prints about the error bound stays. It speaks of the bound of the
release gate, which saved results still do not have.

## Earlier work

- [MLLMRiskBench](https://github.com/ctapnec/MLLMRiskBench) computes the worst and best case of a
  paired effect over missing outcomes for its own runs.
- [agentstats](https://github.com/sidreddy88/agentstats) reads Harbor and Inspect files, tests the
  paired difference and lists the cases that only one side has.
- [skill-eval-harness](https://github.com/adewale/skill-eval-harness) draws the line at six tests.
- [MLflow](https://mlflow.org/docs/latest/genai/eval-monitor/comparing-evaluation-runs) pairs two
  runs and reports errors per side.

These were read in their documentation and source on 25 December 2026. None was run.

## Before it ships

`research/compare-check/REGISTRATION.md` states a test with fixed limits. If the command misses one,
it does not ship, and the results are published all the same.

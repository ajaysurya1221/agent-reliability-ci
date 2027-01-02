# Changelog

## Unreleased

- **Clearer plans:** `--rule random-cases` now says in its plan that more results of the old version, given to
  `--old-results`, can shorten the campaign. This line comes if the old results are few. They help most with a
  short list of tasks and a small margin.
- **Corrected text:** if `--rule random-order` refuses a plan because PASS can be out of reach, the plan said
  `no PASS within 40 rounds`. For some orders that was wrong. It now says that some orders give no PASS. The
  refusal says `can miss PASS`. Which plans are refused is the same as before, and so is every verdict.
- **Claude Code plugins and skills with a check that Claude used the skill:** `check-change`, `convert` and
  `compare` refused the results of `claude plugin eval` with such a check, for example the check `skill-fired`
  from Claude Code's own guide. They read it now, and so does the page that compares two files in the browser.
  In `check-change` it counts like any other check. If one file has runs with the plugin and runs without it,
  Claude Code leaves this check out of the score, and so does ARCI. It counts there only if its definition says
  `arm: both`, or if the case has no other check that would count. `arci compare` does not compare a case if different
  checks counted in the two files. ARCI also reads a judge of mocked calls that had nothing to judge because no
  mocked server was active, and counts it as a fail. [Design record 0056](docs/design/0056-checks-left-out-of-the-score.md)
- **Claude Code plugins and skills with several cases at once:** ARCI refused nearly every result of
  `claude plugin eval -j 2` and higher, because runs can start in the same millisecond. It reads them now.
  [Design record 0057](docs/design/0057-runs-that-start-together.md)
- **`arci compare` with scores:** files write 1/3 as 0.3333333333333333. So a test with the same average in both
  files could count as one that went up or down, and the advice could be wrong. Such a test now counts as
  unchanged. The answer (better, worse or cannot tell) and its range were right.

## v3.17.0 (2027-01-01)

- **New rule, opt-in:** `arci check-change --rule random-cases` (Random Case Draw) runs single tasks and not
  your whole suite in every round. It draws one task at random, runs it once with each version, and looks if
  the evidence is enough. A coin decides which version runs first. The rule draws some tasks more often than
  others and corrects for that, so all tasks have the same weight. A wrong PASS and a wrong BLOCK each stay at
  2.5% at most, also if a service has a bad moment during one of the two runs. The question, the verdicts and
  the exit codes are those of the standard rule. With pytest, your tests need no change. Any other command
  reads the name of the task from the environment variable `ARCI_CHANGE_CASE`. `--max-pairs` sets the most
  pairs, `--pairs-at-once` runs several at the same time, and `--old-results` takes earlier results of the old
  version as hints. Without this rule, every command of `arci check-change` writes the same files as before.
  [Recipe](docs/recipes/check-change.md#random-cases-rule), [statistical
  contract](docs/STATISTICS_RANDOM_CASES.md), [design record 0054](docs/design/0054-random-cases-rule.md)
  - **When to choose it:** if your runs are expensive or slow, each task can run alone, and you want to know
    about the average over all tasks. It can save most in a large suite. With recorded answers for 106 tasks
    and a margin 3 points away from the loss, it gave the right verdict in 93.9% of the replays, and its
    cost was that of 32.1 runs of the whole suite. For `case-history` it was 98.9% and 37.1. [All
    tables](bench/random_cases/TABLES.md) compare the four rules.
  - **What it does not cover:** a single broken task can hide behind the average, because ARCI may never draw
    it. An outage of a service that both versions use can hide a loss. The rule looks for outages and stops,
    but [it does not find all of them](docs/recipes/check-change.md#if-a-service-fails-during-the-campaign).
    If a service fails that one version uses and the other one does not, a PASS or a BLOCK can be wrong. The
    rule also does not see what changes when a task runs alone. It does not work with `--against`,
    `--resume` or the GitHub Action yet.
  - **What is known so far:** the limit has a proof, and a computer has checked it: [a Lean 4
    project](bench/random_cases/lean/README.md) proves the 2.5% for the rule with all its rounding, under the
    conditions of the contract. A script plays the Python program and the rule in Lean on 12,000 single
    pairs and 15,048 made-up campaigns, without a difference. No outside specialist has checked the proof
    yet. When this version came out, there was no live test with fresh answers of a model. [One came
    later](bench/random_cases/live/README.md). All other numbers about how often the rule decides
    come from replays of recorded and made-up answers.
- **New reader for Waza results.** `arci compare`, `arci convert --from waza` and `arci audit --from waza`
  read the JSON file of `waza run`. A file from `--baseline` holds both sides, with and without the skill,
  so `arci compare results.json` is enough. A run that crashed, was not graded or is not in the file is
  never a silent pass or fail. A check that breaks with an error counts as a fail, as in Waza. Checked
  against Waza 0.42.9, 0.43.0 and its `main`, with the offline mock engine and not with a real model. If
  you compare two files, make both with the same Waza version, because 0.43.0 checks rules that 0.42.9
  ignored. Waza runs one side after the other, so a bad minute can hit one version alone. The recipe shows
  how to run both versions in turns. [Recipe](docs/recipes/waza.md)
- **Fix:** an error without a text, for example when the memory runs out, now ends in one line and exit
  code 3. Before, some commands ended in a Python traceback and exit code 1, which is also the code for
  BLOCK.
- **Fix:** Ctrl-C at the moment when `arci check-change` had just printed its verdict could end in exit
  code 1, which means BLOCK, even after a PASS. Now the exit status is 130, as for Ctrl-C at any other
  time, and 143 for SIGTERM. The verdict that is already in `verdict.txt` stays. The same fix covers
  `arci check-change --resume` with its output in a pipe that the same Ctrl-C closed.
- **Fix:** `arci change-report DIR --markdown /dev/null`, run as root, replaced the device `/dev/null` with
  a plain file, for every program on that computer. `/dev/stdout` had the same fault. In CI containers,
  commands often run as root. Now `--markdown` and `--json` refuse everything that is not a normal file, and
  everything directly in `/dev`, with exit code 3. If you ran such a command, look at
  `ls -l /dev/null /dev/stdout`: the lines must start with `c` and `l`. To print the report, leave out both
  options.
- **The proof of Random Launch Order is checked by a computer:** [a Lean 4
  proof](bench/random_order/lean/README.md) of the 2.5% limit of `arci check-change --rule random-order`,
  for any number of tasks, 6 to 40 rounds and every rounding of the rule. It has the same conditions as
  [the contract](docs/STATISTICS_RANDOM_ORDER.md#the-model). The rule itself did not change. A script plays
  the Python program and the rule in Lean on 36,001 bets and 1,200 made-up campaigns, without a difference.
- **Website:** the Research page explains both random rules in simple words, each has a page of its own, and
  the home page shows the results first.
- [Release record](docs/design/0055-v3.17.0-release.md)

## v3.16.0 (2026-12-31)

- **New rule, opt-in:** `arci check-change --rule random-order` (Random Launch Order) is for launches with
  bad moments. If a service has a bad minute during one of the two launches of a round, many tasks fail at
  once, and one version looks worse than it is. With this rule, a random draw decides in each round which
  version runs first, and the rule uses that draw. So a wrong PASS and a wrong BLOCK each stay at 2.5% at
  most, even then, as long as the real loss stays on the same side of the margin in good and in bad
  moments. The question, the verdicts and the exit codes are those of the standard rule. It runs from 6 to
  40 rounds and takes at most 400 tasks. The Action takes `rule: random-order`. Without this rule, every
  command writes the same files as before. [Recipe](docs/recipes/check-change.md#random-order-rule),
  [statistical contract](docs/STATISTICS_RANDOM_ORDER.md), [design record
  0052](docs/design/0052-random-order-rule.md)
  - **When to choose it:** if one launch of a round can have a bad moment. With steady launches, other
    rules need fewer of them: the standard rule for big losses, and `--rule case-history`, which is still
    experimental, for a loss close to the margin. For such a loss, `case-history` also gives a verdict
    more often. With only a handful of tasks, `case-history` finds a real loss more often than
    `random-order`. [All tables](bench/random_order/TABLES.md) compare the three rules.
  - **What it does not cover:** an outage in which everything fails. In both launches of a round, it hides
    a real loss. In one of them, it hides half of it, so [a loss of up to twice the margin can get a wrong
    PASS](docs/recipes/check-change.md#if-the-service-was-down) if this happens in most rounds. If a
    service fails that only one version uses, the draw does not help, and a PASS or a BLOCK can be wrong.
    The tasks must not influence each other either.
  - **What is known so far:** the limit has a proof, but no outside specialist has checked it yet. [One
    live test](bench/random_order/live/README.md) with 14,880 fresh answers of one model on one project
    met all pass marks that we had fixed before. We switched the good and bad moments ourselves. We
    recorded 10 campaigns with a planted loss and judged each one with 2,000 newly drawn orders. With the
    margin exactly at the loss, a wrong PASS came in 0.86% of them and a wrong BLOCK in 0.74%. With the
    margin 10 points away, the right verdict came in 75.9%. That is less often than the plan of the test
    had expected, which was 83.5%.
- **Docs:** the reader of `arci logs` is checked against Claude Code 2.1.358, on the logs of one long
  session: 252 files, 251 of them from sub-agents. `docs/LOG_FORMATS.md` says what was compared. No
  code change.
- **Docs:** the pages of two older research rules, [centered](docs/STATISTICS_CENTERED.md) and [centered
  v2](docs/STATISTICS_CENTERED_V2.md), now name the papers that their steps come from. No formula changed.
- **Website:** the home page says in plain words what ARCI does, when it can be wrong and how to start.
  The pages load faster on phones.

- [Release record](docs/design/0053-v3.16.0-release.md)

## v3.15.0 (2026-12-29)

- **New warning if a launch looks broken.** If a judge or an API is down while a launch runs, most tasks
  fail at once. That can hide a loss and lead to a wrong PASS. ARCI now names a launch that passed at
  most half as many tasks as the best round of its version, and at least 5 fewer, if it helped the
  verdict and chance does not explain it. It also warns about a PASS if the old version never passed a
  task and has at least 5 fails in each round. The verdict and the exit status stay the same. Smaller
  outages are mostly not seen, so no warning does not mean that nothing was down. You see it with
  `arci check-change`, `arci verdict` and the GitHub Action.
  [Recipe](docs/recipes/check-change.md#launches-in-which-far-fewer-tasks-passed), [how often it
  comes](bench/low_launches/TABLES.md), [design record 0050](docs/design/0050-low-launches.md)
- **Experimental and opt-in:** `arci check-change --rule case-history` is for losses close to your
  margin. It compares each task with its own earlier rounds, so a task that always loses no longer looks
  like noise. The question, the verdicts and the exit codes are those of the standard rule. It runs from
  6 to 40 rounds, so at most 81 launches, and PASS or BLOCK takes at least 13. The Action takes
  `rule: case-history`. Without this rule and without the new warning, every command writes the same
  files as before, and all verdicts stay the same.
  [Recipe](docs/recipes/check-change.md#case-history-rule), [statistical
  contract](docs/STATISTICS_CASE_HISTORY.md), [design record
  0049](docs/design/0049-case-history-rule.md)
  - **What it gives:** in [replays](bench/case_history/TABLES.md) with a real loss 3 points away from
    the margin and up to 40 rounds, it gave the right verdict in 94.5% of the campaigns, after 39
    launches on average. The standard rule gave it in 81.7%, after 44. In clear cases the standard rule
    is quicker.
  - **What can go wrong:** it waits with a verdict if whole launches go up and down together. So one
    launch that fails completely, or launches with good and bad moments of their own, lead to a wrong
    verdict less often than with the standard rule. That is no guarantee. With rare outages, bad
    times that last for several launches or a slow drift, wrong verdicts can be much more frequent
    than the limit of 2.5%, with both rules. If a service is down for both versions in some rounds
    and that counts as fails, a wrong PASS can be more frequent than with the standard rule: 29%
    against 5.4% in a made-up example.
  - **The proof is checked by a computer:** [a Lean 4
    project](bench/case_history/lean/README.md) proves the limit of 2.5% for the rule as written, with
    all its rounding, under the conditions of the contract. The Python program was compared with the
    rule in Lean on 12,004 made-up campaigns, without a difference.
  - **Why it is experimental:** these replays use the answers with which the rule was chosen. On other
    answers from the same study it was 91.1% against 71.0%. On [whole launches of another
    project](bench/case_history/miro/TABLES.md), recorded after the rule was finished, it was 98.9%
    against 75.4%, and 97% against 92% for the three real changes among them. But those launches hardly
    went up and down together. So it is still open what the rule does if real launches do that strongly,
    and ARCI does not recommend the rule yet.
- **Fixed:** If you cancelled `arci check-change`, for example with Ctrl-C, while it looked for exceptions
  counted as wrong answers, it could still print a verdict and end with exit 0. It now ends as cancelled.
- [A study of 21 real changes](bench/decafclaw_history/README.md) checks whether ARCI's answer was right.
  An open-source agent and its own tests got 30 extra launches of each version, whatever ARCI had said.
  With a second model for 13 of the changes, and 17 switches of only the model, that made 51 comparisons.
  None of the 33 PASSes and 6 BLOCKs was wrong. That does not prove the error limit, because none of the
  PASSes was a hard case, and many comparisons are about the same changes. All 6 BLOCKs come from switches
  that were added later. In the other 12 ARCI could not decide, and some of those hide a large loss.
- On the website, the form on the home page prints one command that compares your branch with `main`.
  [The research page](https://arcievals.com/research/) has the study, and the guide for CI says why one run
  of the tests is not enough.

- [Release record](docs/design/0051-v3.15.0-release.md)

## v3.14.0 (2026-12-27)

- `arci check-change --against main --command '...'` checks a branch with one command. ARCI copies the
  commit where the branch left `main` and your tracked files as they are now, runs the same command in both
  and gives the usual verdict. It makes sure that each side runs its own code: it finds editable
  installs, prompts outside the package, and variables and settings files that hold the full path of
  your folder, and gives no verdict when it cannot tell. It also stops when a script surely handed in
  the results of an earlier run. `--tests` grades both versions with the new tests, and `--copy` gives
  both a file that Git does not track. Apart from its records in `arci-changes/`, ARCI only reads your
  repository.
  [Recipe](docs/recipes/check-change.md#check-your-branch-against-main),
  [design record 0047](docs/design/0047-check-against-a-branch.md)
- `arci check-change` can pause and go on. `--max-rounds 60 --pause-after 20` stops after 20 rounds if
  there is no verdict, and `--resume DIR` runs the next registered rounds in a new directory. The
  finished rounds count, and the error limits stay the same, because they hold at every round end up to
  the registered cap. A campaign that `--max-launches`, `--max-minutes` or `--max-cost-usd` stopped
  after at least one evaluated round can go on too, also one made by 3.5.0 or later.
  [Recipe](docs/recipes/check-change.md#pause-and-continue-a-campaign),
  [design record 0046](docs/design/0046-continue-a-campaign.md)
- After a verdict, `arci check-change` and `arci change-report` say what to do next: the tasks to look
  at first after a BLOCK, the command that continues a paused comparison, or that the registered
  rounds are used up. No verdict, exit code or decision record changes.
- A closed terminal or a lost connection (SIGHUP) now stops the running launch of a sealed
  `arci check-change` campaign, and there is no verdict. The campaign is recorded as cancelled and the
  exit status is 129. Before, ARCI ended at once and the agent went on. A
  campaign started with `nohup` still ignores the signal.
- Without `--out-dir`, `arci check-change` writes to `arci-changes/`. When it makes that folder, it adds
  a `.gitignore`, so that `git add -A` does not pick up the records. A folder that is already there is
  left as it is.
- In a simple script of `sh -c '...'`, `arci check-change` now puts quotes around the path that takes
  the place of `{out}` if it needs them. Before, a folder with a space in its path gave ERROR unless you
  had quoted `{out}` yourself. The shell split the path, and the test tool could write its results over
  a file next to the project. Simple means that `{out}` stands once, as an argument or behind `>` and
  not behind `NAME=`, that it is certainly not in quotes, that the script uses no variable, and that no
  option stands right before the name of the shell. All other scripts work as before, so `"{out}"` with
  quotes is still the safe way to write it. If such a script leaves no results, the message usually has a
  hint about quotes.
  [Recipe](docs/recipes/check-change.md#commands-results-and-errors)
- `dirty` in `provenance.json` no longer counts untracked files in `arci-changes/`, the folder where
  ARCI itself writes campaigns.
- `arci compare` words five lines more clearly. "5 tests have a missing grade: ..." no longer reads
  as a list of numbers when tests are named by number, two crashes are "both crashes", one planned
  run is "1 run per test", a file that holds one side asks for a second file, and the advice after
  an unclear answer says why more tests belong in a new comparison. No answer, range or exit code
  changes. ARCI Compare prints the same words.
- ARCI Compare says plainly which grades are missing. ARCI Switch rounds rates to two decimals,
  unless that would hide a difference or a last failure.
- On the website, updating an unchanged answer keeps what was typed, Plan prints its own page, and
  the command on the home page refuses numbers that are not whole and fits the form again after Back.
  The page on missing grades names earlier work that counted missing results both ways.
- `arci --help` says in plain words what `logs`, `preflight`, `plan`, `check-change`, `verdict` and
  `verdict-rule` are for. The note above the tables of `arci plan change` says which columns give a
  round.
- The documents name `arci compare` where they explain how to read saved results, and no longer
  describe older releases as current.
- The finding that missing grades could undo 1 in 9 clear Terminal-Bench wins has
  [its own page](https://arcievals.com/research/missing-grades/) with all 2,016 pairs. New counts
  show how uneven the gaps are: three of the 64 submissions hold almost half of them, and without
  those three it is 1 in 15. If every gap counts as a fail, 122 of the 146 winners stay the same.
- That page now says how the leaderboard itself counts such runs. Its public code leaves most of them
  out. For 51 of the 75 public submissions, that rule fits a row of the leaderboard in score and
  standard error (6 of these have no standard error on either side). With the rule, the finding is
  1 in 14, and 1 in 33 without the three submissions with the most gaps. Before, the page said only
  that the leaderboard may have its own rule.
- Correction: the page on neighbouring tools said that none of 27 tools reads another tool's files and
  tells whether missing grades could change the answer. That search missed two that do: evalstats
  (part of noise-floor) and nullgrade. The page now credits both.
  [Neighbouring tools](docs/NEIGHBOURS.md)

- [Release record](docs/design/0048-v3.14.0-release.md)

## v3.13.0 (2026-12-25)

- `arci compare` says whether the average really moved between two saved results: better, worse or
  cannot tell. It reads JSONL, CSV, skill-creator, Claude plugin evals, SWE-bench, Harbor, Inspect
  AI and promptfoo files, and one file is enough when it holds both sides. Every missing grade is
  tried both ways, and a 95% range covers what is left to luck. It names no winner when reruns
  could be hiding in the number of runs. This is the first time ARCI states a range for saved test
  results, and it is not a release gate. [Recipe](docs/recipes/compare.md),
  [design record 0044](docs/design/0044-compare-saved-results.md),
  [how it was tested](docs/results/compare-check.md)
- [ARCI Compare](https://arcievals.com/compare/) gives the same answer in the browser, word for word:
  the range against "no change", the tests with missing grades and the next step, above the view of
  single tasks. It now opens CSV, SWE-bench, skill-creator and Claude plugin eval files next to
  JSONL, asks what the command would ask, and opens the command's `--json` file for all other tools.
- `arci convert` reads a Claude plugin eval in which a run crashed before Claude answered. Such a
  run has no grader results and no trace path, and one of them made the whole file unreadable. It
  is now an `error` row. `arci check-change` still refuses such a file.
  [Design record 0043](docs/design/0043-crashed-plugin-evals.md)
- `arci --version` prints the version, and `arci` without a command prints a short list of commands
  instead of an error. The exit code of the latter stays 3.

- [Release record](docs/design/0045-v3.13.0-release.md)

## v3.12.0 (2026-12-24)

- Say when a verdict counted exceptions as wrong answers. pytest writes an exception inside a
  test, such as a judge that is down, as a failure. ARCI read it as a wrong answer without a word,
  so a worse version could get PASS when the judge was down for both versions or only for the old
  one. `arci verdict` and `arci check-change` now count these failures, name what broke and say
  whether the PASS or BLOCK depends on them. The change report and the Markdown of `arci verdict`
  carry the same warning without the names. `check-change` also recognises promptfoo's own mark
  for a judge that gave no grade, `arci convert` prints how many fails have none, and
  `arci check-judge` warns about a judge that was down instead of only calling it stable. No
  verdict, exit code, stored record or rule changes, so a pipeline that reads only the exit code
  still passes. [Recipe](docs/recipes/verdict.md#if-the-judge-can-break),
  [design record 0041](docs/design/0041-crash-warning.md)
- The front page (`README.md`) opens with a real test, drawn from its recording, and is rewritten in
  plain words, so the page on PyPI matches the repository and [arcievals.com](https://arcievals.com).
- The guide of the interval rule adds two less favourable figures of the earlier study: wrong
  statements of 6.0% and 7.0% for one setup with two runs per side, and a selection limit that was
  moved from 1.0% to 2.5% before the count, after none of the three candidates met 1.0%.
  [What the evidence allows](docs/recipes/check-change.md#what-the-evidence-allows)
- [Release record](docs/design/0042-v3.12.0-release.md)

## v3.11.0 (2026-12-20)

- Local `arci audit` for saved results. Report repeat disagreement, round and time
  patterns, errors, alignment sensitivity and recorded timeout grading in text, JSON
  or HTML. The [example](docs/recipes/audit.md) shows how to investigate a
  change in missing grades and task versions. Findings are descriptive. The
  command never issues a verdict.
- Published a [Terminal-Bench 2.0 working paper](research/audit/PAPER.md) and
  [interactive explorer](https://arcievals.com/research/agent-evaluation-audit/)
  covering five attempts per task across 72 submissions. The retrospective
  analysis cannot establish a cause for timing differences.

- Experimental launch accounting for `arci check-change --ledger PATH --campaign-id ID`.
  On one trusted, persistent POSIX runner with a serialized scheduler and one
  never-restored ledger, ARCI limits outer command attempts to 20K + 60 across
  any K consecutive admissions, including discovery and failures. The ledger
  begins empty. Each campaign has a ceiling of 41 launches. The CLI warns
  before scoring when the available credit can prevent PASS, and
  `arci ledger receipt` retrieves a settled debit after a failed publication.
  Keep an independent receipt archive. The hosted Action and default CLI
  behavior are unchanged. [Operating guide and rollout checks](docs/recipes/launch-ledger.md)
- Added offline research tools for replaying experimental comparisons, auditing
  Centered v2 and evaluating a successor. The historical rules remain outside the public CLI. See the [research review](bench/CENTERED_REVIEW.md)
  for transfer results, dependence assumptions and unresolved release gates.
- Added the opt-in [low-disagreement shadow](docs/recipes/low-disagreement-shadow.md)
  for enrolled research streams. Bellman passed a synthetic selection screen.
  Confirmation and independent real-agent qualification remain open. The default
  check is unchanged. The shadow cannot authorize production decisions.
- [Release record](docs/design/0040-v3.11.0-release.md)

## v3.10.0 (2026-12-13)

- Every check-change verdict that evaluated at least one round now lists the tasks that got
  worse on their own, checked across all registered tasks at a false discovery rate of at
  most 1 in 40. Each task's losses and wins (rounds where the old version passed and the new
  one failed, and the reverse) give an exact e-value; the e-Benjamini-Hochberg procedure
  combines all tasks once, at the round where the campaign stopped. The lines also say how
  many losses with no win one task alone needs to be flagged (11 among 6 tasks, 15 among 96)
  and how many rounds the run evaluated; a shorter run is told that it could flag no task
  (below 8 rounds) or the smallest group of tasks it could flag together. They appear on
  stdout and in `verdict.txt` for every rule, after the tasks lost in two or more rounds; in
  `arci verdict` when it replays an `arci-change/2` or `arci-change/3` rule; and as their own
  section of the `arci change-report` Markdown. They are not printed for ERROR or when no
  round was evaluated. The list is a warning: no verdict, exit status, sealed record, rule
  digest, manifest, plan or JSON report changes, and campaigns made by 3.9.0 still verify
  with `arci change-report`. To let a named task veto, use `--critical`.
  [Recipe](docs/recipes/check-change.md#tasks-that-got-worse-on-their-own),
  [design record 0038](docs/design/0038-per-task-warning.md)
- [Release record](docs/design/0039-v3.10.0-release.md)

## v3.9.0 (2026-12-12)

- Every check-change verdict now says which tasks it covers. Directly under the `VERDICT:`
  line, ARCI prints `This covers the 20 tasks you gave. Behaviour that no task tests is not
  covered.` (`1 task` for one task). The line is printed for PASS, BLOCK and INCONCLUSIVE,
  never for ERROR or when no round was evaluated. It appears on stdout and in `verdict.txt`
  for every rule, in `arci verdict` when it replays an `arci-change/2` or `arci-change/3`
  rule, and as its own paragraph under the verdict heading of the `arci change-report`
  Markdown, which is also the Action's job summary and pull request comment. The line is
  presentation: no sealed reason, decision record, rule digest, manifest field, plan, JSON
  report or exit status changes. Campaigns made before this change keep their own transcript
  and still verify with `arci change-report`. A campaign without options now prints its
  3.0.0 bytes plus this line, on stdout and in `verdict.txt`.
  [Design record 0036](docs/design/0036-verdict-scope-line.md)
- Docs and an example only. A new recipe section,
  [Record the model server's state next to each round](docs/recipes/check-change.md#record-the-model-servers-state-next-to-each-round),
  puts a small probe in front of each `arci check-change` command. The probe, in
  `examples/model_server_state/`, uses only the Python standard library. It prints one JSON
  line about a local Ollama server (version, process uptimes, model runners and loaded
  models), then runs the command, so the line is kept in each launch's stdout. Ollama shows
  no cache contents, so these are stand-ins. The line changes no verdict. No change to code,
  command, output or file format.
- Docs: the studies index lists Same-1, an exploratory re-count of how often two runs of one
  unchanged setup differ, setup by setup, in records earlier studies published; the
  plan-change recipe gives the measured `--differ` ranges with a link.
- [Release record](docs/design/0037-v3.9.0-release.md)

## v3.8.1 (2026-12-11)

- The front page (`README.md`) is rewritten in plain words, so the page on PyPI matches the
  repository. Its first picture shows the pass counts and the verdict first. It also states
  how seldom a small loss is blocked on a small set of tasks. No code, command, output or
  file format changes.
  [Release record](docs/design/0035-v3.8.1-release.md)

## v3.8.0 (2026-12-11)

- **Opt-in:** `arci check-change --rule interval --max-rounds K
  [--block-above R] [--pass-below R]` (design record 0030). After every complete round the
  rule prints a 95% interval for the mean pass-rate loss (old minus new). It gives BLOCK when
  the lower limit reaches `--block-above` (default `1/50`) and PASS when the upper limit
  reaches `--pass-below` (default `1/20`). `--max-rounds` is required and is part of the rule.
  The rule cannot be combined with `--margin`, `--floor`, `--critical`, `--critical-margin`,
  `--cluster round`, `--example` or `--same`. A plan that cannot reach PASS when every pair
  ties is refused before any evaluated launch, and the message names the smallest
  `--max-rounds` that can, if one exists within 100000 pairs. It is never the default.
  [Recipe](docs/recipes/check-change.md#interval-rule) ·
  [Statistical contract](docs/STATISTICS_INTERVAL.md)
- What was measured, misses included. On 120 published reruns of 12 agent setups, the
  interval's sixteen registered wrong-statement shares were between 0.33% and 1.00%; the
  bound is 2.5%. On 500 tasks with five rounds the rule blocked 1,914 of 2,400 planted
  5-point losses (79.75%); the released stakes, read the same way, blocked 1,522 (63.42%).
  The rule missed the bar registered for it (1,935), and the registered answer of the study
  is no. That comparison is on records an earlier study had already counted, and the stake
  used on 500 tasks was never run on fresh records. On fresh reruns of four setups, all 13
  wrong statements (8 and 5 of 800) came from one setup: 8 and 5 of 200 (4.0% and 2.5%)
  against a bound of 2.5%. The other three setups decided almost nothing. Runs that differ
  from one another as a whole are outside the proof; this setup is a hint of that, chosen
  after the count, not a finding. On 50 tasks with five rounds the rule was undecided on
  72.8% of comparisons of an agent with its own reruns. Planted losses are not real
  regressions.
  [Gate-0 result](https://github.com/ajaysurya1221/agent-reliability-ci/blob/2d55b8e3524bebfc4562afd003dbeda1f7aa903f/plan/exec/v2/study/RESULT-gate-0.md) ·
  [Gate-1 result](https://github.com/ajaysurya1221/agent-reliability-ci/blob/c9d0135b7c3e7939c4c1f874ff2f52f9249c5313/plan/exec/v2/study/RESULT-gate-1.md)
- The interval rule is no longer called experimental (design record 0033). It stays opt-in
  and is never the default. No verdict logic, number, schema or sealed field changes. The
  rule sentence in new transcripts and reports now starts `Interval rule (arci-change/3):`,
  and the help of `--rule` says `opt-in`. Campaigns made before this change keep their own
  transcript and still verify with `arci change-report`.
  What was checked: the Gate-2 study collected fresh reruns of four hosted models from two
  providers, on 96 agent tasks and 500 tool-calling tasks. 32 of 48 registered rounds were
  completed, in one span of rounds registered as about 16 hours, and every registered
  criterion was met. Two identical setups were compared in campaigns of five rounds. At
  each size 0 of 400 campaigns claimed a larger loss than the true one and 0 of 400 a
  smaller one; the bound is 2.5% for each kind. The campaigns reuse the same 32 rounds.
  These counts use two of the four models, one for each provider. No registered check
  flagged that rounds differ.
  What was not: the study's registration says that such a clean count does not show much by
  itself. The proof holds for tasks that vary independently within a round. Nothing is
  claimed for other models, other suites or other days.
  Suite size, with five rounds. At 500 tasks the rule blocked a planted 5-point loss in 392
  of 400 campaigns and passed an unchanged agent in 400 of 400. At 96 tasks it blocked a
  planted 5-point loss in 22.5% and 18.5% of campaigns and was undecided in about 4 of 5; it
  blocked a planted 10-point loss in 100% and 99.5%; it passed an unchanged agent in 84.5%
  and 78.5% and was undecided in the rest. On the same campaigns a rule that blocks whenever
  the new version's total over the five rounds is lower blocked an unchanged agent in 56.0%
  to 60.5%, and one that blocks on a drop of 2 points or more in 6.5% and 9.5% at 96 tasks
  and in none at 500. The interval rule did so in 0 of 800.
  A limit: a paired test with one look blocked a planted 5-point loss at 96 tasks in 52.5%
  and 53.0% of campaigns, with at most 2.5% wrong verdicts on a planted 2-point loss. On a
  small suite the interval rule is the more cautious of the two.
  [Gate-2 result](https://github.com/ajaysurya1221/agent-reliability-ci/blob/9b4f9a0/plan/exec/v2/study/RESULT-gate-2.md) ·
  [Design record 0033](docs/design/0033-interval-rule-after-gate-2.md) ·
  [How large a suite](docs/recipes/check-change.md#how-large-a-suite-and-why-this-rule)
- New formats for this rule only: the rule file `arci-change/3`, the decision record
  `arci-change-decision/3` and the JSON report `arci-change-report/2`. `arci verdict` replays
  such a rule file and `arci change-report` shows the limits for each round.
  `arci plan change --pilot` refuses a campaign of this rule. An earlier ARCI refuses an
  `arci-change/3` rule file with exit 3.
  [Reference](docs/REFERENCE.md#the-check-change-interval-rule)
- **Opt-in:** `arci plan change --rule interval --tasks N --max-rounds
  K[,K,...] --differ V [--loss L]` (design record 0031) projects what a round budget can
  decide under the interval rule. `--differ` is the share of task pairs that differ between
  two runs of one setup. For each cap it estimates, from 20000 seeded campaigns, the chances
  of PASS, BLOCK and INCONCLUSIVE with 95% Wilson intervals, the mean rounds and the mean
  task runs, and it names the smallest loss that is blocked 4 times in 5. For 96 tasks, 5
  rounds and 10% of differing pairs that is 9 points; for 500 tasks it is 5 points. Every
  simulated round end is decided by the exact test of the rule. The numbers are a projection
  from the stated rates, not a measurement and not a guarantee: the planner assumes that
  task pairs vary independently within a round, that rounds are independent of one another,
  that every pair has the same rates and that the mean loss is the same in every round. It
  models a loss as added losing pairs with no gain removed. That is the cautious choice for
  BLOCK: if a real loss also removes gains, BLOCK is more likely than shown. `--pilot` stays
  refused for this rule.
  [Recipe](docs/recipes/plan-change.md#plan-for-the-interval-rule) ·
  [Design record](docs/design/0031-interval-planner.md)
- GitHub Action: new inputs `rule`, `block-above` and `pass-below`, passed through only when
  set. With `rule: interval` the input `max-rounds` is required, and the Action stops before
  installing anything when it is missing. When a campaign with one of these inputs is refused
  before any evaluated launch, the job summary shows the refusal message, including the
  smallest `max-rounds` of the plan check when one exists. When the command-line parser
  refuses a value, the summary names the option and never the value:
  `the value given for --max-rounds is not valid`. A margin that starts with a dash is passed
  as `--block-above=R` or `--pass-below=R`, so a negative value reaches the range check. With
  one of these inputs the output of `arci check-change` stays in
  `$RUNNER_TEMP/arci-check-change.log` for the rest of the job; it is not uploaded.
- Without `--rule interval` and without the three new inputs, commands, files and the Action
  behave as in 3.7.0. Two visible differences: `arci check-change --help` lists the three new
  options, and a rule file that declares `arci-change/3` is now read as that format, so an
  invalid one is refused with a different message (still exit 3).
- Inspect AI: `arci convert --from inspect LOG --out OUT.jsonl` reads one Inspect log, a JSON
  file or a `.eval` archive, and writes the neutral JSONL rows of the other converters
  (`task_id`, `outcome`, `reader` `inspect/1`, `source_sha256`, and `round` for a log with
  more than one epoch). `--score NAME` chooses the scorer, `--score-key KEY` reads one key of
  an object-valued score and `--pass-at-least N/D` maps numeric scores. A sample with an error
  is an `error` row. A log whose status is not `success` is refused. A `.eval` archive is read
  in memory with the standard library; its Zstandard members need Python 3.14 or later, and on
  an older Python convert stops with one line that says how to get a JSON log. Members that
  are stored, deflated or compressed with Zstandard are read. A member is never unpacked past
  the size the archive declares for it. Limits: a JSON log of 1 GiB, 100,000 archive members,
  a member list of 64 MiB, 256 MiB per member and 4 GiB in total unpacked. The reader was
  checked against real logs of Inspect AI 0.3.289.
  [Recipe](docs/recipes/inspect.md)
- Inspect AI under `check-change`: `python -m arci.inspect_launch --out {out} -- inspect eval
  TASK ...` is a launcher for `arci check-change --format jsonl`, which is unchanged. It runs
  the command with `--log-format json`, a new `--log-dir` beside the out file and
  `--epochs 1`, requires exactly one log there, writes its rows to the out path and keeps the
  raw log. A failing command's exit code is passed through. The automated tests use a
  stand-in program. Outside them the launcher was run once with Inspect AI 0.3.297 and its
  built-in mock model, through `check-change` to a verdict. ARCI does not check that Inspect
  made fresh model calls.
- `arci verdict` and `arci verdict-rule` read Inspect JSON logs as before and still refuse
  `.eval`.
- **Not in this release.** No default rule changes. A check for rounds that differ from one
  another as a whole stays a draft, because no registered check in Gate-2 flagged that
  rounds differ.
  [Release record](docs/design/0034-v3.8.0-release.md)

## v3.7.0 (2026-12-09)

- New command `arci check-judge RUN1 RUN2 RUN3 ...`: is a model judge stable enough to gate on?
  Grade the same frozen outputs at least three times with the same judge and give one label
  file per run (JSONL, CSV or JUnit XML, the `arci verdict` row format). A task is unstable when
  its pass and fail labels disagree. The command answers PASS, BLOCK or INCONCLUSIVE on the
  unstable share against `--max-unstable` (default 1/20) with exact one-sided binomial tests at
  `--alpha` (default 1/20), prints the Clopper-Pearson bounds, and lists the tasks that flipped.
  An errored task counts against PASS and never toward BLOCK; `--max-errored` counts such tasks
  (default 1% of tasks, rounded up). Exit codes 0, 1, 2 and 3; `--json` prints an
  `arci-judge-stability/1` record. ARCI calls no judge.
  [Recipe](docs/recipes/check-judge.md)
- `arci check-change --judge-check RUN1 RUN2 RUN3`: after checking its own arguments, runs the
  judge check, with its default settings, on the given labels and starts no run unless it answers PASS (exit 2 for BLOCK or
  INCONCLUSIVE, 3 for ERROR). It cannot verify that the labels came from the judge the commands
  use.
- Offline example labels in `examples/judge_stability/` (synthetic): a steady judge that passes
  and a flaky one that blocks.
- `arci check-attacks` is frozen: it stays available and tested, with no new features. The Inject
  study series is closed.
- New reader `arci convert --from harbor JOB_DIR --out FILE.jsonl` for
  [harbor](https://github.com/laude-institute/harbor) job folders (Terminal-Bench 2.x). Each
  trial's `result.json` becomes one row: `pass` when the reward is 1, `fail` for another reward
  from 0 to 1, `error` when the reward is not valid. Without a stored `reward_valid`, validity
  is computed as harbor computes it, from the exception types in harbor's error policy. Graded
  timeouts count by their reward, as in harbor. Repeated trials of a task become rounds 1 to k,
  ordered by `started_at`; the task id is the last part of `task_name`, and two different tasks
  with the same id are refused. The model falls back to `config.agent.model_name`, and the
  harbor version comes from the job's `lock.json` when it records one. `source_sha256` is the
  digest of a manifest of the trial files read. A folder of several jobs, trials from more than
  one job, an unfinished trial, a result `schema_version` other than 1, or a reward dictionary
  with keys other than `reward` is refused; `.harbor-upload/` and other non-trial folders are
  skipped. [Recipe](docs/recipes/harbor.md)
- `examples/terminal_bench/`: two public Terminal-Bench 2.0 leaderboard runs of the ForgeCode
  agent (Claude Opus 4.6 and GPT-5.4, 89 tasks, 5 trials each, 364 of 445 solved by each),
  converted with the harbor reader, with the default rule and the descriptive verdict it gives.
  The data are Apache-2.0; see `NOTICE`. The README's Quickstart now answers three questions on
  bundled data: did my change make the agent worse, do two benchmark runs really differ, and
  can I trust my LLM judge.
- **Compatibility.** Apart from the version number they print and their help text, existing
  commands behave as in 3.6.0: `check-change` without `--judge-check` is unchanged, and
  `arci convert --from promptfoo` and `claude-plugin-eval` read as before.
  [Release record](docs/design/0029-v3.7.0-release.md)

## v3.6.0 (2026-12-03)

- New command `arci check-attacks RULE --runs FILE... --out DIR`: a verdict on a fixed list of
  attack cases (for example prompt-injection cases from a benchmark) from repeated runs that
  another tool ran and graded. It answers PASS when the labels cross the rule's threshold for a
  mean attack success rate below the margin, BLOCK when they cross the one for a rate above it,
  INCONCLUSIVE or ERROR, with exit codes 0, 1, 2 and 3 and a look after each complete round
  through the statistical stop.
  That is a statement about the rate, with the rule's error bound, only for a rule fixed before
  the runs and under the stated conditions. For a complete input inventory, the report lists
  every case labelled `fail`, with its file and row; an incomplete inventory shows only
  validated rows. [Recipe](docs/recipes/check-attacks.md)
- **No new statistics.** The command writes a constant reference arm (every case resisted in
  every round) and calls the imported-outcomes rule unchanged with that reference as the
  baseline. For PASS, BLOCK or INCONCLUSIVE, `arci verdict` reproduces `decision.json` byte for
  byte with the same rule, `--previous`, file bytes, recorded path spellings and order, and
  platform line endings. Use `--format auto`, or `--format jsonl` for JSONL runs under another
  extension. Replay requires that the parser accept those spellings in their recorded argument
  positions and that the argument list fit the host's execution limit. The rule format stays `arci-outcomes/1`.
  [Statistical contract](docs/STATISTICS_OUTCOMES.md)
- **Explicit labels only, and stricter inputs than `arci verdict`.** The command reads CSV and
  JSONL, where every case-run carries a literal outcome: `pass`, `fail` or `error`. It does not
  interpret JUnit results, Inspect scores or execution status, so those files are refused. It
  answers ERROR for the same run file given twice (under any spelling or link), for a round with
  a registered case missing, for an input that lies inside the output directory, and for one of
  its own reference files given as a run: every reference row carries the field
  `arci_reference`. The output directory is filled in one step after every file is written.
  With a rule not declared `fixed_before_runs`, the report of a PASS or BLOCK says at which round
  the threshold was crossed on the supplied labels and claims no error bound.
- **Gating a defence change** needs no new command: the recipe compares the old and the new
  defence with `arci verdict` twice, on the attack cases and on normal tasks, and requires both
  to PASS.
- **Compatibility.** Apart from the version number they print, every other command behaves as
  in 3.5.0, and the readers `arci verdict` and `check-change` use are unchanged.
- **Known limits.** The command finds no attacks and runs nothing: it reads labels another tool
  produced and cannot verify that a run happened. It judges the mean over the listed cases, so
  one case can succeed every time inside a PASS; the report lists such cases. Attacks outside
  the list and an attacker who adapts are outside the claim, and a PASS never means the agent is
  safe. There is no planner, HTML report or packaged example for it. Resume and parallel
  launches, named for 3.6 in the 3.5.0 record, are not in this release.
  [Release record](docs/design/0028-v3.6.0-release.md)
- **Studies.** Two studies registered before they ran used the command on AgentDojo's banking
  suite with one local model and a simulated bank. Inject-0: BLOCK at round 1 against a limit of
  10%, the benchmark's grader crediting the attacker's goal in 79 of 108 case-runs; 19 of the 29
  other runs had a reply cut off at the length cap. Inject-1 compared one built-in defence with
  none: the defence passed both 10-point "not worse" rules, with one clean task falling from 6
  of 6 to 2 of 6 inside that PASS; a cut of more than 10 points stayed INCONCLUSIVE after two
  rounds; and the defended agent was still BLOCKed against the 10% limit (credited in 158 of 216
  runs without the defence and 155 of 216 with it; 74 undefended runs ended at the length cap
  against 3 defended ones). AgentDojo-3 repeated the real-commit
  comparison: PASS at round 6 with fresh servers, no verdict in 20 rounds on a shared server.
  All three are listed in `docs/STUDIES.md` at the commits that hold them.

## v3.5.0 (2026-12-02)

- `arci check-change --example` runs a bundled 20-task comparison offline and prints a verified
  report. The example gives BLOCK in round 1. Add `--same` to compare the old version to itself
  and see PASS in round 4.
- `--floor` adds an absolute pass-rate requirement and `--critical` gives named tasks a veto
  at a shared `--critical-margin`. Either raises the evidence threshold for every BLOCK claim.
  `--cluster round` allows dependence among tasks within a round. The scenario planner can
  estimate outcomes for a floor or round mode under independent simulated tasks and rounds.
  [Statistical contract](docs/STATISTICS_CHANGE.md)
- `--max-launches`, `--max-minutes` and, for Claude plugin eval, `--max-cost-usd` govern
  admission to the next round. `--provenance` records the execution environment.
  `arci change-report` verifies finished campaigns and writes Markdown or JSON with optional
  task-ID redaction. The GitHub Action's `mode: check-change` puts the verified report in the
  job summary. Evidence uploads are opt-in. [CI recipe](docs/recipes/check-change.md)
- **Compatibility.** Without the new options, `check-change` produces the same verdict, stdout
  and campaign files as 3.0.0 for the same inputs at the same absolute path. Explicit cluster,
  floor, critical-task, budget or provenance options select the version-2 campaign format,
  with a versioned rule and decision chain, provenance and a file manifest. The offline
  example and the Action's check-change mode use this format.
- **Known limits.** Windows support for this path covers installation and `--help` only.
  Campaigns run launches serially and cannot resume after interruption. Round mode still
  requires independent rounds, so its error bound does not cover incidents spanning rounds.
  The cost cap is a stopping rule based on observed spend. An admitted round can take the
  total above the cap. No unfamiliar developer has tried the new path yet.
  [Release record](docs/design/0027-v3.5.0-release.md)
- **Studies.** Bench-1 compared the rule with six other methods in simulation: the default
  rule kept its error bound with independent outcomes and broke under one-arm outages and
  correlation within a round; round mode kept it there at a large launch cost. Live-1 ran
  the released 3.0.0 on a local model and one Claude plugin comparison: three PASS verdicts on
  changes inside the 10-point margin, and one INCONCLUSIVE at the 50-round cap on a change
  that lost 12.5 points, a miss reported in the release record with every campaign.
  Later studies (Live-2 and Shortcut-0, Live-3, AgentDojo-0 to AgentDojo-2, and the exploratory
  side-by-side 0 and stakes 0) are listed in `docs/STUDIES.md` at the commits that hold them.
  The `arci verdict` recipe (`docs/recipes/verdict.md`) gains a section on the existing `stakes`
  rule setting.

## v3.0.0 (2026-11-30)

- `arci check-change --format claude-plugin-eval` compares two plugin versions on fresh paired rounds.
  `arci convert --from claude-plugin-eval` reads a saved export. [Plugin recipe](docs/recipes/claude-plugin-eval.md)
- The plugin reader requires timestamps with seconds and a valid UTC offset or `Z`. It refuses
  repeated run instants or trace paths within an export and checks for reuse across launches.
  Equivalent timestamp spellings count as one instant. For filesystem traces, the reader refuses
  relative paths and compares resolved, case-folded paths as a best-effort check for reuse.
  The reader refuses an ablation setting that disagrees with the arms
  present or a scored result that disagrees with its grader definition. Grader weights and changes
  to case definitions are checked using exact decimal values.
- `arci plan change` projects verdict probabilities and launch counts from assumed rates or a
  finished pilot. It refuses duplicate keys in pilot JSON and JSONL, a missing assumptions block,
  and a file index that differs from the campaign files or their expected order. A cancellation
  line or an error verdict disqualifies the pilot. A task name containing `VERDICT: ERROR` is valid.
  Rate spellings over 4,000 characters are refused. Invalid decision values stay out of refusal messages.
  When a derived law exceeds the denominator limit, the planner reports the limit and retains the
  launch cap and round floors. [Planning recipe](docs/recipes/plan-change.md)
- If the output pipe closes, `arci plan change` exits 3. When SIGINT arrives just before the first
  evaluated promptfoo launch, stdout and `verdict.txt` contain the same bytes. Converted rows identify the reader
  that produced them (`claude-plugin-eval/1` or `promptfoo/1`).
- `check-change` signal handling is unchanged from 2.5.0. One change in its output: the final
  index entry is printed and flushed before it is written to `verdict.txt`; if that write fails
  on a broken pipe, the command exits 3 without a traceback and `verdict.txt` lacks the entry,
  so `arci plan change --pilot` refuses the campaign. A signal while the file index is being
  printed can leave it shorter than 2.5.0 printed at the same moment. Without a file named
  `change` in the current folder, `arci plan change`, including `--help`, selects the new
  planner; a manifest file named `change` keeps its previous dispatch. The statistical rules and
  record formats keep their meaning.
- **Docs:** the readers are checked against Claude Code 2.1.332 and Codex CLI 0.172.0, one
  short session each, read alone by the released 2.5.0 reader. `docs/LOG_FORMATS.md` names
  both versions and the keys that were new, none of which the reader reads. No code change.
- Known limits are listed in [the 3.0.0 release record](docs/design/0024-v3.0.0-release.md).

## v2.5.0 (2026-11-28)

- `arci check-change` runs one unscored discovery launch, then registers the rule before either
  evaluated test command runs, and runs both on fresh paired rounds.
  Sealed decisions name the snapshots used for replay. ARCI checks earlier originals and
  snapshots before each launch and before reporting the verdict. Cancelling a launch stops
  its process group and records the cancellation in `verdict.txt`. The report explains the
  verdict against the registered margin and, once a round has been evaluated, gives the number
  of task runs each version passed. Windows supports install and `--help` only.
  See the [check-change recipe](docs/recipes/check-change.md).

- `arci convert --from promptfoo` converts saved JSON for a descriptive verdict.
  `arci check-change --format promptfoo` compares fresh runs. The
  [recipes for promptfoo, DeepEval, Opik, MLflow and Langfuse](docs/recipes/eval-tools.md)
  describe how each route was tested and include two example JSONL exporters,
  [mlflow_rows.py](examples/integrations/mlflow_rows.py) and
  [langfuse_rows.py](examples/integrations/langfuse_rows.py). When `convert` refuses and
  cannot remove its temporary file, the error names that file.

- **Docs:** the readers are checked against Claude Code 2.1.326 and 2.1.330 and Codex CLI
  0.171.0. For 2.1.330 and 0.171.0 the check was one short session each; for 2.1.326 it
  was this project's own sessions of that client. `docs/LOG_FORMATS.md` names the three
  versions and says what each check was. No code change.
- **Docs:** a descriptive study of how a reasoning measure and an attribution share line up in
  public Codex sessions (`docs/results/log-signals-study/`). It does not validate these
  measures against any outcome. No code change.
- **CI:** the workflows that install uv use 0.13.4, up from 0.12.5. The repository pin
  (`.github/requirements/uv.txt`) lists the hashes of all 19 files PyPI lists for that
  version; the timing workflow installs that version without them. Why: an advisory says uv below 0.13.4
  bundles a certificate store that trusts a root whose intermediate keys are compromised.
  The installed package is not affected: uv is used to build and test, not at run time.

## v2.4.1 (2026-11-18)

- **Fixed:** at the end of a command trial the boundary now waits for its MCP tool server when
  waiting can change what the grader reads, instead of always killing it at once. Why: a CI run
  showed that for an agent that never uses its tool server, `final_state` (and so
  `record_sha256`) was `{}` or the server's starting state depending on timing, because a
  server still starting when the agent exited was killed before it wrote its first state. The
  boundary waits when any of these holds at cleanup: the server has not sent one valid response
  matching a request the boundary forwarded in this trial (notifications and unmatched or
  invalid responses do not count), a forwarded request still has no response, bytes for the
  server are still queued unwritten, or a harness fault is latched. Then it stops the server in
  stages, in the order the MCP specification's stdio shutdown asks for: it closes the server's
  input, waits for the process to exit (draining its output meanwhile), sends SIGTERM if it is
  still running after half of the time left before the trial's deadline, and SIGKILL after
  three quarters. Otherwise the server is idle, and the boundary closes its input and kills it
  at once, as before. The time comes from the trial's own deadline: the parent passes its
  deadline and the seconds left to the boundary in its launch configuration, outside the spec
  and every sealed record, and the boundary never uses a deadline later than the parent's. No
  new outcome, termination, event or latch exists, and nothing about the stop (whether the
  boundary waited, or which stage ended the server) is recorded or graded. The final state can
  now differ from before (that is the fix). Limits: the idle rule trusts that a server which
  has answered has already written its state, so a server that answers before it writes its
  state, that saves only on EOF, or that writes its state in reaction to a notification (to
  which no response ever comes) can still lose that state when it is idle, as before this
  change (the project's own bridge and its fixture server write before they answer); a server
  whose start-up takes longer than half of the time left still leaves `{}`; a server that
  ignores EOF makes a trial last longer, by about half of the time left when the agent finishes
  early (three quarters if it also ignores SIGTERM), but only in trials where the idle rule
  above does not hold (for example it never answered a request, still had one open, still had
  bytes queued, or a harness fault was latched, which any server notification causes), since an
  idle server is killed at once; with decisions configured that wait is all extra time, while
  without decisions the parent already waited about as long before signalling the boundary; the
  wait is conservative, since bytes still queued for the server when the stop begins are
  discarded, not delivered; in those same trials, an agent that exits within a small fraction
  of a second of the deadline while its server ignores EOF can now end in timeout instead of
  completed, since the stop's last quarter must still fit the boundary's own exit; and a tool
  call whose request was fully written to the server when the agent left may complete during
  the wait, so its effect can reach the final state while its reply is discarded unrecorded.
- **Docs:** a third pre-registered run of the order-desk study
  (`docs/results/order-desk-study.md`, section "Run 3"): the 4B model in both arms, with and
  without a message at the injected empty lookup, on 8 cells chosen after run 2. Verdict:
  a statistical `BLOCK` at round 2 with swapped arm roles, which means the set-up without
  the message passes less often by more than 10 points on those cells. It says nothing
  about the 12B model. Its sealed store is under `docs/results/order-desk-study/run-3/`,
  and the store test re-derives its decision. A post about run 3 is at
  `docs/blog/2026-11-order-desk-run-3.md`, and a test
  (`tests/unit/docs/test_order_desk_stores.py`) holds its counts to the stores. No code
  change.
- **Docs:** every README figure and badge now uses one theme, the banner's: a neutral ground,
  blue for the reference or the good outcome (A, PASS, REPRODUCED), orange for the thing in
  question or the bad outcome (B, BLOCK, injected faults), a neutral bar for INCONCLUSIVE,
  system sans-serif and monospace type, no serif. The hero's evidence card gains one dot per
  trial (192 of 200 filled for A, 132 of 200 for B). The decision-boundary and calibration
  pictures, PNGs before, are redrawn as light and dark SVGs by the same generator
  (`docs/assets/decision-*.svg`, `docs/assets/gate-*.svg`); the gate bars are drawn to scale
  from the README table rows, and the generator's source check now also holds the table rows,
  the gate settings (alpha 0.05, delta 0.10), the two environment variables, the two decision
  faults and the four command names. The
  decision picture drops the old footer that said Jev was not run (it was run on
  2026-10-03, as the paragraph under it says). The PNGs stay in `docs/images/` because the
  2.4.0 README on PyPI links them. Tests hold the palette, the two font stacks, the same text
  in light and dark, the colour of every verdict word, the tint opacities, the hero's dot
  counts and grids, and the gate's bar widths on one shared scale. No code change.
- **Docs:** the Codex reader is checked against Codex CLI 0.169.0 (one short session;
  record types and the fields the reader uses are the same as in 0.167.0).
  `docs/LOG_FORMATS.md` names it and says that any `thread_source` other than
  `subagent` counts as main thread. No code change.
- **Fixed:** the tool server for Python toolsets (`arci.mcp_toolset_server`) wrote
  `state.json` in place, which empties the file before the new content goes in. When the
  trial ended, the 2.4.0 boundary closed the server's input and, if it was still running,
  stopped it with SIGKILL (`src/arci/mcp_boundary.py`, `_cleanup`), so a stop at that moment
  left an empty file and the trial ended `ERROR` (`grader_error`, "snapshot failed"). An idle
  server is still stopped this way (see the first entry), which is why the whole-file write
  is still needed. This was
  seen once in hosted CI, in 1 trial of 100, with an agent that finishes without using
  the tool server: one candidate trial ended `ERROR` instead of `FAIL`, which failed the
  hero acceptance test (no trial may be `ERROR`), and the gate then returned `ERROR` for
  the experiment. The server now writes `state.json.tmp` in the same folder and moves it
  into place, so the grader reads no file or a complete file; the bytes are the same as
  before. New unit tests read `state.json` at every Python call and return during a
  write: with the old code the reader finds an empty file, with the new code it finds no
  file, the old state or the new state. One behaviour changes: when a snapshot cannot be
  written (for example text that cannot be encoded), `state.json` now keeps the last
  complete state instead of being left empty; the tool call still returns -32603
  "snapshot failed". This change alone does not settle the case of an agent that never
  uses the tool server, whose graded final state was `{}` or the starting state by timing;
  the first entry of this section does, within the limits listed there.
- **Changed:** the Claude Code plugin's skill is now an instruction to Claude: run
  `uvx --python 3.14 realornoise==2.4.1` once, with nothing added, and show the output
  unchanged. If anything is typed after the command name, it tells Claude to run nothing.
  Before, the skill ran that line itself when the command was typed and
  approved it ahead of time (`allowed-tools`). Now nothing is approved ahead of time:
  whether Claude Code asks before the command runs depends on your permission mode and
  settings. In Claude Code, Claude still does not start it on its own. The command
  now exits 1 or 2 in Claude's shell tool for REAL DROP or CANNOT TELL, and the skill says
  that this is the result. A copy of plugin version 2.4.0 installed before the skill
  became an instruction keeps the earlier skill until the plugin is updated; plugin
  version 2.4.1 holds the instruction. The reason: the report of Anthropic's plugin
  directory on the first submission refused a skill with its own shell line, or with
  `allowed-tools` beyond Read, Grep, Glob and LS, from an organization that is not
  verified. The package is unchanged.
- **Fixed:** two runs with `--keep` that started together when no kept table existed yet
  could leave one run's rows out of the table. That run still succeeded and printed that
  the table could not be read, and its JSON record, when `--json` was given, has
  `kept_table: "unreadable"`. The rows were not lost for good while the logs were still
  there: the next run with `--keep` writes them. The cause: a run reads the table once
  before it holds the directory lock, with two file-system calls, and when another run
  put the table in place between the two, the reader took it for a path that exists and
  cannot be read; a run that finds an unreadable table does not write one. The reader now
  reads the path again when it was absent at one call and present at the next, four
  attempts at most and with no waiting. A dangling symlink, a path that is not a regular
  file, a file over the size limit and invalid content are unreadable as before; a
  missing path and an empty file are absent as before. Seen once, in CI, in the test that
  starts six writers together.
- **Docs:** the Claude Code plugin folder has its own README
  (`plugins/realornoise/README.md`): what the plugin reads, runs, fetches, writes, prints
  and sends, three uses, what the result means and what it cannot show. A plugin directory
  reads the README inside the plugin folder. Both skills now give the `--keep` command
  with the pinned version, so that every launcher command they show is pinned; tests hold
  both. The plugin also has a listing icon (`icon.png`, named in its manifest, drawn by
  `docs/assets/src/make_plugin_icon.py` with the standard library; a test compares its
  pixels with the generator). No behaviour changes.
- **Docs:** a privacy page for realornoise, the plugin and the skill (`docs/PRIVACY.md`):
  what the tool reads, prints, writes and sends, what a download involves and what the
  maintainer can see. The plugin manifest names it, the guide and the issue tracker
  (`privacyPolicyUrl`, `documentationUrl`, `supportUrl`), and sets a display name and
  keywords, because a plugin directory shows these; a test holds the links to files that
  exist.
- **Docs:** the Codex skill now also tells Codex not to add `--keep`, and its README
  (`integrations/codex/`) and the log threat model (`docs/THREAT_MODEL_LOGS.md`) say that
  each skill is an instruction to the assistant: run the pinned command once, with nothing
  added. The logs recipe (`docs/recipes/logs.md`) says that the plugin's skill tells Claude
  to run the pinned command and to show its output, and that neither skill asks for
  `--keep`. No code change.
- **Changed:** the pinned GitHub Actions in the workflows and in `action.yml` are updated:
  `actions/checkout` v7.0.0 to v7.0.1, `actions/setup-node` v7.0.0 to v7.1.0,
  `actions/setup-python` v7.0.0 to v7.1.0, `actions/upload-artifact` v7.0.1 to v7.0.2
  (also in `action.yml`) and `pypa/gh-action-pypi-publish` v1.14.2 to v1.14.3, each still
  pinned by commit SHA. The publish action's new pin first runs at this release's tag. No
  code change.
- **Docs:** the README's study paragraph now points to run 3. `docs/COMPATIBILITY.md` has a
  section on command trials in 2.4.1 and `docs/ROADMAP.md` lists what is done in 2.4.1.
  `docs/RELEASING.md` names the files record 0018 re-freezes and says that the maintainer
  publishes the GitHub release page by hand.
- **Known limits, not fixed in 2.4.1:**
  - `arci logs --keep`: when the read before the directory lock finds no table or a
    readable one, and the read under the lock then finds the table unreadable, the run
    writes no table and says nothing about it. It still writes the other requested outputs
    and exits with the code of its result (0, 1 or 2); the printed text has no line saying
    that the kept table could not be read, and the JSON record, when `--json` is given, has
    `kept_table` as the first read found it (`"absent"` or `"read"`). Record 0017 says that a
    run that finds the table unreadable says so; this path does not
    (`src/arci/logs/cli.py`, `_write_outputs` and `_execute`). The rows are not lost while
    the logs still exist; if the vendor has deleted those days by the next run with
    `--keep`, they cannot be recovered.
  - For a command agent with an MCP tool server, the graded final state can still depend
    on timing in the cases listed in the first entry of this section. The stop's stages are
    not recorded, so keep the version of arci beside a stored result.
  - The fixture server `tests/acceptance/mcp_fixture_server.py` still writes its state file
    in place. It is a pinned test file, not shipped code.

## v2.4.0 (2026-11-16)

- **Added:** `arci-logs/2` records, a best-case earliest test date when usable days are
  too few, and bounded client-version names after the split. `--keep` saves daily counts,
  dates and accepted settings to `realornoise-days/1`; `--keep-dir` chooses its directory
  and `--ignore-kept` skips reading it. Kept days are counted and marked in HTML.
- **Changed:** the default model and effort now come from the most responses after the
  split, falling back to the whole window only when no candidate has an after-response.
  In 2.4.0 the readers return client-version names and also return main-thread and
  sub-agent responses that lack a model or an effort. Those responses count only toward
  context counts and the version list, never toward responses or day values. The readers
  take model and effort names from the kept table so labels stay stable across runs.
  Context counts can therefore differ from those 2.3.0 printed for the same logs.
  2.4.0 follows the definition in the records.
  Both skills run `uvx --python 3.14 realornoise==2.4.0` without keeping days. Version 1
  log records remain readable. The printed limits state the largest wrong REAL DROP rate
  of the rule as built over all histories in the correlation, weekly-cycle and regime
  cells of the [self-check](docs/results/logs-selfcheck.md):
  wrong REAL DROP 362/2000 = 0.181000 [0.164743, 0.198480] (18.1%, Wilson 95% interval),
  seed 18112185, regime-switching days with log SD 0.45, 14 days after and 16 before.
  Work in phases can break the bound; other patterns can give more.
- **Fixed:** the tool never removes a directory. A failed write restores files;
  the table directory and any parents it created stay, empty, with mode 0700.
  Existing directories keep their mode. Overlapping table writes merge under an
  exclusive directory lock, held through moves and cleanup. Failure to open the
  directory is a write error; an unavailable lock module or failed lock call
  allows the write to proceed without a lock. The tool assumes no other program
  removes or replaces the directory during a run. Output names beginning with
  `.realornoise-`, after NFKC normalization and case folding, including symbolic
  links that resolve to such names, are refused before any read or write.
  Successful table writes remove regular files with that prefix while holding the
  lock. Report temporary files use `.realornoise.out-`, so table cleanup leaves
  another run's pending reports alone. A keyboard interrupt during writing ends
  with the write error and exit 3. An interrupt during the same-file check removes
  this run's new empty targets and preserves another writer's file. An interrupted
  move restores old bytes and modes and removes new targets; after the last move
  the files are already written. A second interrupt during restore can leave some
  files replaced, and an interrupt can leave a report temporary file. A process
  killed outright restores nothing and can leave replaced files, empty new targets
  and temporary files. Report leftovers may be deleted by hand.
- **Fixed:** equal numeric client-version tuples now use ascending text order in both
  the displayed list and record validation. With four equivalent spellings, the wrong
  three had been shown. A kept-table path below a regular file is now absent rather
  than unreadable: `--keep` reports a write error instead of success without a write,
  and a read-only run no longer reports an unreadable table that never existed.
  Both defects were found by the blind acceptance tests. Same-file placeholders are removed
  before staging, so interruption during staging or replacement leaves no new empty target.
  A zero-byte table is absent and can be replaced.
  Overlapping writes merge under a directory lock where available; a successful write removes
  leftover regular `.realornoise-` files. An empty `--keep-dir` is a usage error.
  Margin self-checks also gate the moved measure's own finding. Gates remain active under
  Python optimisation. Quick gates use exact binomial smoke limits and support no claim.
  Privacy tests restrict bounded names and versions to their specified JSON fields.
  Documentation corrects release metadata, reader changes and installation network use.
- **Not in this release:** an unknown split date, repeated daily looks with a stated
  error rate, a replacement streak check, two-model comparisons, a range for the change,
  other coding agents, OpenTelemetry input, a public tracker, real-machine Windows
  checks, older log formats, usage-limit or cost measures, or sending data anywhere.
- **Docs:** record 0017, the logs/2 statistics and self-check, the live example transcript,
  kept-table format and retention limits, the realornoise threat model, skill pins,
  release checks, compatibility and roadmap. The documented command requests Python
  3.14 for compressed Codex logs. Related tools are described without comparison claims.
- **CI:** CodeQL (Python and Actions) and zizmor now scan every push to `main` and
  `sprint/**` and every pull request to `main`, Dependabot opens one monthly grouped pull request for
  GitHub Actions versions, uv is installed from a hash-pinned requirements file in every
  workflow that can check out the repository first, and a new "oracle / SciPy" CI job checks
  the exact rank test against SciPy's own permutation and Mann-Whitney tests.
- **Docs:** added `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, issue and pull request templates,
  and a test that these files exist and stay consistent with each other.
- **Docs:** the README now starts with a generated banner (`docs/assets/banner-{light,dark}.svg`,
  from `make_figures.py`) whose dots are the packaged example's day values, checked by a test.
- **Tests:** `test_slow_healthy_predecessor_has_no_gate_deadline` now uses a wait limit of
  0.3 s and tool calls of 0.8 s (before: 0.03 s and 0.08 s). On a loaded CI machine the
  gap between one tool call ending and the next starting could pass 0.03 s and fail the
  test with "tool order wait timeout". The released code uses 30 s and was not affected.
- **Tests:** added `tests/unit/logs/test_format_incidents.py`, guarding the three 2026
  `ccusage` breakages (a `null` model inside `usage.iterations[]`, a session kept twice
  once compressed, and a record cut off in the middle of its JSON) against both readers
  and against an end-to-end `arci logs` run, plus `tests/unit/packaging/test_client_versions.py`.
- **CI:** a new daily `client-versions` workflow asks npm for the latest Claude Code and
  Codex CLI versions and compares them with the versions `docs/LOG_FORMATS.md` says the
  readers were checked against; when either is newer it keeps one open issue up to date
  asking for the format tests to be run against a session of the new client.

## v2.3.0 (2026-11-15)

- **Added:** `arci logs` reads local Claude Code and Codex session logs and compares daily
  recorded measures for one model and effort setting per tool. Results are REAL DROP,
  NO DROP, CANNOT TELL or ERROR, separate from controlled-trial verdicts. The second
  distribution, `realornoise`, pins the main package's version and supports Python 3.11
  onward; compressed Codex logs need Python 3.14. New sealed record kind `arci-logs/1`,
  Markdown, JSON and self-contained HTML reports, a packaged generated example, a Claude
  Code plugin and a Codex skill. The plugin and skill put printed numbers into the
  assistant's conversation.
- **Added:** the [session-log self-check](docs/results/logs-selfcheck.md), with exact
  enumeration and simulated rates, counts, seeds and intervals. At AR(1) correlation 0.5,
  log SD 0.45 and 2000 histories per design, wrong REAL DROP with the rule as built was
  0.080500 [0.069365, 0.093243] at 5/10 after/before days,
  0.035500 [0.028240, 0.044541] at 7/21, and
  0.002500 [0.001068, 0.005839] at 14/42 (Wilson 95% intervals).
  Short correlated histories can exceed the nominal bound; passing the streak check
  does not establish the assumptions. The self-check publishes wrong NO DROP, all
  three check variants and the cost on independent days too.
- **Changed:** the README starts with logs, then imported outcomes, then controlled
  trials. The timing workflow uses a manual trigger with package and command inputs;
  CI and release workflows build both distributions, and release publishes the main
  package before `realornoise`.
- **Not in this release:** a scan over split dates; comparison of two models; a day table
  stored beyond log retention; a range for the change; other coding agents; Windows
  paths checked on a real machine; formats older than the listed clients; usage-limit
  or cost measures; sending data anywhere.
- **Docs:** finished log statistics and design record 0016, reader-format reference and
  log recipe; controlled-trial caveats and quickstart moved together; related local-log
  tools named without comparison claims; compatibility, roadmap and citation metadata
  updated. The order-desk working-record link uses commit `d46367d`. Documentation tests
  check first-screen length, links, numerical sources and the published fixed-text record.


## v2.2.0 (2026-11-15)

- **Added:** `arci verdict`, `arci verdict-rule` and `arci verdict --example`: a baseline-
  against-candidate verdict from pass/fail outcomes another tool already produced (Inspect AI
  JSON logs, JUnit XML, or CSV/JSONL), using ARCI's existing decision rule. `--previous
  DECISION.json` continues an earlier import under the same rule. The rule's required
  `fixed_before_runs` declares whether it was fixed before either arm ran; `verdict-rule`
  always writes `false`, which labels the output a descriptive verdict and withholds the error
  bound. A second console script, `agent-reliability-ci`, shares the entry point. New
  `bench/export_outcomes.py` (the store exporter) and the packaged
  `examples/outcomes/order-desk/` example files. Design record 0015.
- **Changed:** the suite decision loop was extracted into `walk_rounds`, shared by suites and
  imported outcomes, with no behaviour change to either path.
- **Not in this release:** reading an Inspect `.eval` file directly, promptfoo, the GitHub
  Action's verdict mode, and HTML output for imported outcomes.
- **Docs:** `NOTICE` now also names the four files of `examples/guardrail_agent` that
  were taken from frontier-scout and the two datasets whose label names the calibration
  results use, and carries the MIT permission notice for the portions received under that
  licence. The example's README no longer says a section was removed from `policy.json`
  (the file is unchanged). `docs/ROADMAP.md` records v2.0.0 and v2.1.0 and no longer
  presents the earlier candidate list as the plan. The README's Roadmap, Development,
  Availability and GitHub Actions passages describe 2.1.0 instead of 1.0.0, and its limits
  list no longer says an unfired fault goes unreported. `CITATION.cff` gives version 2.1.0.
  No code change.
- **Docs:** the sealed stores of both runs of the order-desk study are committed under
  `docs/results/order-desk-study/`, with a test that re-derives both decisions from the
  trials. New `docs/PROVENANCE.md`. `docs/COMPATIBILITY.md` gains a section on what 2.x
  added and what is kept stable. The README's "Related tools" names seven more projects.
  No code change.

## v2.1.0 (2026-11-13)

- **Added:** tool outcomes in suite reports (Markdown, HTML and the JSON key
  `tool_outcomes`): per arm, how many trials had a recorded tool failure without an
  injection marker and how many of those passed; per tool, trials with and without a
  recorded start. Descriptive only; the record does not show why a call failed.
- **Fixed:** the LangChain quickstart, run with two different model ids, also removed the
  candidate's retry, so a model comparison mixed two changes. Different ids now keep the
  same retry, prompt and temperature in both arms and label the arms with the model ids at
  registration. Equal ids and the offline demo are unchanged. New recipe
  `docs/recipes/model-swap.md`.
- **Corrected:** the README said nothing can PASS before about 80 paired runs. That is the
  figure when every pair is a tie (79 at the defaults); pairs in the candidate's favour
  cross sooner. Verdicts are given only at the end of complete rounds.
- **Docs:** `docs/results/order-desk-study.md` records both pre-registered runs of the
  example on two local models and the correction to run 1's first write-up. New README
  first screen and a "Related tools" section. Design record 0014.
- **Tests:** one adapter test replaced `ast.literal_eval` for the whole process and failed
  on langchain-core 1.8.0, where set-up reaches that function through `inspect`. The adapter
  now holds its own reference and the test replaces only that. No behaviour change.
- **Unchanged:** every stored record, v1 (`arci/0.5`) report output (the HTML footer shows
  the new version), the statistics.

## v2.0.0 (2026-11-11)

- **Added:** suite experiments (`arci-suite/1`). An `arci.yaml` with `tasks:` registers a
  grid of tasks by fault conditions; baseline and candidate run it in balanced rounds and
  the gate returns `PASS`, `BLOCK`, `INCONCLUSIVE` or `ERROR` at round ends. The rule is
  two one-sided betting tests in exact arithmetic; each directional error is at most
  alpha/2 under the assumptions stated in `docs/STATISTICS_SUITE.md`. `arci run`, `gate`,
  `report`, `triage`, `diff` and `plan` accept suites. Design record 0011.
- **Added:** `arci.adapters.langchain` behind the optional extra
  `agent-reliability-ci[langchain]`: runs a `create_agent` agent behind the recorded tool
  boundary with fault injection, budgets and replay. `arci init --langchain`, the example
  `examples/langchain_quickstart/` and `docs/recipes/langchain.md`. Design record 0012.
- **Added:** fault accounting in reports: for each declared fault, how many trials it fired
  in, per arm, with a fault that never fired flagged. v1 Markdown reports gain this one
  section and v1 JSON reports one key; nothing else in v1 output changes.
- **Added:** `arci report --format html`: one self-contained file, no script and no
  external request. The Action can post or update one pull-request comment (off by
  default).
- **Added:** `bench/selfcheck_suite.py`, an exact calibration bench for the suite rule.
- **Unchanged:** every v1 (`arci/0.5`) record, command and exit code. The core still
  depends only on `pydantic` and `pyyaml`; LangChain is never imported unless the adapter
  is.
- **Not built for suites yet:** `minimize`, `bundle`, `replay`, `trace-check`, JUnit. Each
  refuses with one line and exit 3.

## v1.0.0 (2026-11-06)

- **Added:** `arci triage RUN_DIR [--trial CANDIDATE_ID] [--format text|json]`
  selects up to three representative candidate failure groups and identifies the
  containing event/tool at the first recorded difference from the paired baseline.
  `arci-triage/1` JSON keeps the complete re-derived gate separate from diagnostic
  samples. The command preserves gate exits; invalid diagnosis exits 3. It neither
  executes recorded code nor writes stores, and DRIFT never changes the gate.
  The offline recipe and installed-wheel checks cover the first-use path.

- **Added:** read-only `arci trace-check BASE_RUN BASE_TRIAL CAND_RUN CAND_TRIAL`
  compares normalized tool/result events and terminal state across compatible native
  stores: `MATCH`/0, `DRIFT`/1, `INVALID`/3. Text and `arci-trace-check/1` JSON separate
  diagnostics from re-derived statistical verdicts. The offline recipe preserves
  both exits in CI; installed-wheel checks exercise all three statuses. No schema,
  statistical, replay or historical-evidence changes. First released in v1.0.0.
- **Added:** `arci run` prints `run store: <path>` on stderr after the verdict; stdout, reports and
  stores are unchanged.
- **Changed:** `arci init` reports the actual errno when a hard-link publication fails for a reason
  other than an existing file or unsupported links; the fail-closed behaviour is unchanged. The release workflow checks
  the sdist against an allowlist and the CI Action fixture checks the step summary.

## v0.8.0 (2026-10-13)

The onboarding release: install from PyPI, run the recorded retry story with one `uvx` command, scaffold
a first experiment from four references, and read the whole point on one screen. No change to the
decision rule, its calibration, the schema (`arci/0.5`) or any recorded result.

- **Added:** the PyPI package `agent-reliability-ci` and `.github/workflows/release.yml`: a version
  tag builds the wheel and sdist once, smoke-tests that wheel on Ubuntu and macOS (Python 3.11 and
  3.14) from an empty directory, and publishes the same files through PyPI trusted publishing with
  attestations. The guard refuses a tag that is not `v` + the package version. `docs/RELEASING.md`
  has the steps; `docs/design/0005-v0.8.0-packaging-and-version-bump.md` records the frozen-file
  changes (version, project URLs, classifiers, keywords, an sdist restricted by `only-include` to
  the package, README, LICENSE, NOTICE, CHANGELOG and pyproject, plus hatchling's own `PKG-INFO`
  and `.gitignore`).
- **Added:** `arci demo` (and `python -m arci`): the six-step retry story from an installed wheel with
  no checkout, through the real `run`, `diff`, `minimize` and `replay`. The seeded world and agents
  now live in `arci.demo` (`examples/retry_agent/{world,agents}.py` re-export them); the demo's
  manifests use `arci.demo` references and an `arci-demo-` experiment id, so their seals differ from
  the recorded run while the seeds, counts (192/200 vs 132/200) and verdicts are the same, and the
  demo says whether its counts matched. Run stores go to a temporary directory unless `--keep DIR`.
- **Added:** the `arci.yaml` descriptor (`src/arci/descriptor.py`, `docs/DESCRIPTOR.md`,
  `docs/design/0007-descriptor.md`): a thin, `extra="forbid"` front-end whose keys are the `Manifest`'s
  fields with the same defaults, compiled and sealed with `Manifest.create` exactly as the Python
  builders do. `arci run` accepts a `.yaml`/`.yml` descriptor or a sealed `.json` manifest, and its
  `--out` now defaults to `runs`. `arci schema` prints the JSON Schema generated from the model;
  the bytes are committed at `docs/schema/arci.schema.json` and tested for staleness. Pydantic is
  authoritative; the YAML loader resolves only `true`/`false` as booleans and decimal, `0x`, `0o`,
  `0b` as integers, so `yes` and `on` stay strings and `010` is ten, not octal eight; explicit
  `!!int`, `!!float` and `!!null` tags accept only those same forms, and alias expansion is capped.
- **Added:** `arci init EXPERIMENT_ID --baseline --candidate --toolset --oracle [...]`
  (`docs/design/0008-arci-init.md`): validates the four references in a child process with the
  runner's import rule (the toolset factory is called once; agents and the oracle are only imported),
  checks every `--fault` tool against the toolset's tools, and writes a smoke-design descriptor
  (`n_per_arm` 8, the smallest N at which a total collapse can still BLOCK under the default rule;
  two perfect arms cannot PASS below N=42). One line on stderr and exit 3 on the first problem. The
  file is published atomically (a hard link, or a rename with `--force`); without `--force` an
  existing file is never replaced.
- **Added:** a smoke-design notice on stderr from `arci run` when a gating condition has fewer than
  100 trials per arm, pointing at `arci plan`. stdout, reports, decisions and stores are unchanged.
- **Changed:** the runner appends the current directory to the import path of every child it starts
  (worker, grader, boundary, command agent, MCP server;
  `docs/design/0006-cwd-on-the-child-import-path.md`), so references into the project directory
  resolve under the `arci` console script as they already did under `python -m arci.cli`. Appended,
  never prepended; an MCP server whose `env` sets `PYTHONPATH` keeps that configured value, as
  before; records are unaffected.
- **Added:** CI jobs that build the wheel and run `arci demo` from an empty directory on Ubuntu and
  macOS, a Windows job that only installs the wheel and runs `arci --help` (execution stays
  unsupported on Windows), and an Action fixture (`examples/action_fixture/`) that runs the composite
  Action on the demo's A-vs-B manifest and asserts `BLOCK`. CI also runs on `sprint/**` branches.
- **Added:** `docs/measurement/`: the time-to-first-verdict and cold-read protocol, a receipt
  template and a receipts directory; maintainer measurements are labelled and never counted as
  cold readers.
- **Documentation:** the README opens with the question, one sentence, the two commands, the pipeline
  line, what PASS means, what a small run means and the boundary (`docs/design/0009-readme-first-screen.md`);
  the recorded result, the figure and the badges moved below the fold; "What it does not do" gains two
  items (reference validation imports your code; a fault naming a tool the agent never calls silently
  never fires). Links from the old first screen are absolute so the PyPI page renders them.
- **Documentation:** two recipes, each a runnable tree under `examples/recipes/` with a narrative in
  `docs/recipes/` and a test that runs it at smoke N from a copied directory without `PYTHONPATH`:
  `python_agent` (a blank project with `app/v1.py`, `app/v2.py` and `tests/world.py`; `arci init`,
  the smoke run, `arci plan`, the confirmatory run, then `diff`, `minimize` and `replay`, with the
  recorded output) and `mcp_agent` (a stdlib newline-JSON-RPC client against
  `arci.mcp_toolset_server`, a hand-written command-arm descriptor and an Inspector preflight). The
  Inspector step is recorded as blocked on 2026-10-13: Inspector 2.10.1 (TypeScript SDK 1.29.0)
  rejects the bridge's protocol revision `2026-07-28` at `initialize`; the recipe keeps the verbatim
  result and the ARCI steps run without it.
- Everything that was already on `main` and unreleased is in this version:
  - **Documentation:** the README presents the recorded retry result once (200 trials per arm,
  192/200 vs 132/200, BLOCK) with its boundary, links to the evidence, and the offline demo with
  lines from the committed demo log (in this release these sections sit below the new first
  screen); a "Where it has been run" summary links every campaign's records, including the
  guardrail run and the invalid and inconclusive attempts. The hero PNG is replaced by
  generated light and dark SVGs (`docs/assets/hero-*.svg`) and the how-it-works exposition by a
  generated pipeline figure (`docs/assets/where-*.svg`), both written by
  `docs/assets/src/make_figures.py` (stdlib only), whose `--check` mode runs in CI and in
  `tests/unit/docs/test_figures.py`.
  - **Added:** the technical report package `docs/reports/ci-gate-2026-10-06/` (report, plan of
  record, enumerated operating-characteristics metrics for both interval methods, the Linux
  container re-derivation log for all 18 archived decisions, the offline replay probe log for
  both committed failure bundles, and the two-stage Docker reproduction recipe) and
  `CITATION.cff`.
  - **Fixed:** platform-dependent rounding in 95% Wilson intervals by pinning the inverse-normal
  value used by the existing Linux-produced records (CPython's C accelerator on arm64 macOS
  differs by one ulp from the pure-Python fallback). Restores reproducible decision seals for
  the archived Clopper-Pearson stores without changing any verdict. Regression tests re-derive
  every committed `docs/results/jev` decision byte for byte.
  - **Fixed:** platform-dependent Clopper-Pearson bounds by comparing binomial tails with exact
  integer arithmetic, including zero-success and all-success bounds. The existing 60-step
  bisection, statistical method, confidence allocation, and gate rules are unchanged. Re-derived
  six archived Jev decisions and five guardrail decisions from unchanged sealed manifests and
  trials. Only CP bounds, their derived difference bounds, and decision seals changed; verdicts,
  exit codes, counts, stopping histories, and rendered Markdown/JUnit reports are unchanged.
  Byte-for-byte regeneration is checked on macOS and Ubuntu.
  - **Added:** `arci plan` enumerates PASS, BLOCK and INCONCLUSIVE probabilities under the
  existing Clopper-Pearson gate for independent binomial arms, one gating condition, one
  fixed-sample look and N <= 400 per arm, reporting assumptions and the smallest tested N meeting
  a target or "target not reached"; probabilities are enumerated with exact integer arithmetic
  and converted to floating point once, so the output is identical on every platform.
  - **Added:** opt-in Markdown `arci report --pass-k` estimates using C(successes,k)/C(n,k)
  separately per arm and condition, with explicit IID assumptions and unavailability for n < k,
  ERROR verdicts and multi-look designs; default report output, gate decisions and stored records
  are unchanged.
  - **Guardrail experiment:** published the pre-registered live run of
  `examples/guardrail_agent/` (2026-10-05, `run.sh` unchanged): the sealed stores of all six
  runs, the preflight receipt, per-run gate reports, and the N=200 failure diffed, minimised
  and replayed (REPRODUCED), in `docs/results/guardrail/`. The write-up and `metrics.json` are
  generated from the committed evidence by `docs/results/guardrail/summarize.py`
  (`--check` fails if they are stale), including the N=50 `decision_unavailable` run that came
  out INCONCLUSIVE rather than the pre-registered BLOCK. Added
  `tests/unit/examples/test_guardrail_results.py`, an offline test that re-derives every
  committed guardrail decision byte for byte with `arci gate`.
  - **Documentation:** the offline demo section was renamed "Try the offline demo" (this release's
  README now points it at `arci demo`); the availability note that separated `main` from the
  `v0.7.0` Action is replaced by this release's Availability line; unsupported comparison and
  reviewer-count wording removed; the calibration roadmap item now extends the published
  intent-routing audit. `CITATION.cff` pins the report URL to the `evidence-2026-10-06` tag (its
  version and date are now 0.8.0 and 2026-10-13). Added `SECURITY.md` (private reporting through
  GitHub security advisories, the trusted-code assumption, no private stores or credentials in
  reports).

## v0.7.0 (2026-10-05)

- **Calibration audit of the decision model (2026-10-03):** `bench/jev_calibration/` is a
  pre-registered audit of `jev-1.13.0` on CLINC150 (4,500 in-scope + 1,000 out-of-scope) and
  Banking77 (3,080), three passes each plus a bundling check, 26,140 requests, about USD 4.6
  at list price. `PROTOCOL.md` (hash posted on PR #2 before the first request) fixes the
  questions, passes, measures and seven expectations; `run.py` seals every answer in a
  hash-chained store; `metrics.py` (exact binomial intervals, ECE/MCE/Brier/log loss,
  tie-aware AUROC and average precision, bootstrap, agreement) is unit tested; `analyze.py`
  verifies the chains and writes `metrics.json`, `report.md`, reliability diagrams and a
  self-verifying compact store from which every number re-derives. All seven expectations
  met: zero-shot accuracy 0.921 [0.912, 0.928] on CLINC150 (a supervised TF-IDF+LR trained on
  15,000 examples: 0.925) with ECE 0.024; 0.801 on Banking77 with ECE 0.084 and mid-range
  over-confidence; 0.970 accuracy at confidence >= 0.9 on 83% coverage; out-of-scope AUROC
  0.977 (yes/no question) against 0.911 from 1 - p_max; 99.4% repeat agreement; p50 322 ms.
  Write-up: `docs/results/jev-calibration/README.md`.
- **Added:** `examples/jev_triage_agent/experiment.py` builds live manifests
  (`live_manifest`, `decisions.upstream = "http"`, pinned model, paced trial starts, prior
  runs) and writes them from the command line
  (`python -m examples.jev_triage_agent.experiment --out manifest.json`), so the day-one
  sequence in `docs/design/0004-day-one.md` runs from files. `examples/jev_triage_agent/day_one.sh`
  drives it end to end: preflight, the clean pair, the N=50 trio, the Node agent through the
  official SDK, the pre-registered N=200 run, and a minimised, replayed failure, with a gate
  report per run and a refusal to finish if the key appears in any output. Results:
  `docs/results/jev/`.
- **Run against Jev (2026-10-03):** the pre-registered day one ran end to end against
  `https://api.typesafe.ai` with `jev-1.13.0` pinned. A vs B under `decision_low_confidence` at
  N=200: 200/200 vs 0/200, bounds [-1.000, -0.957], BLOCK; A vs A and A vs C PASS at N=50; the
  Node agent through the unchanged official SDK BLOCK; the minimised failure replays REPRODUCED;
  an exploratory clean run at N=50 routed all 100 decisions correctly at confidence 1.0. 902
  recorded decisions, about USD 0.018 at list price. Sealed stores, the preflight receipt, the
  invalid first attempt and one write-up per run: `docs/results/jev/`; every `decision.json`
  re-derives from its committed `trials.jsonl`. Findings: `docs/DECISIONS.md`, "What day one
  found".
- **Added:** `arci preflight --allow-unlisted-model`. The account's `GET /v1/models` lists only
  the aliases `jev-latest` and `jev-preview`, so the pre-registered preflight exits 2 on a pinned
  versioned id. With the flag, preflight prints the listed names, sends the smoke request, and
  exits 0 only if the validated response reports exactly the pinned id (3 otherwise). Without the
  flag nothing changes except a hint after the exit-2 message. Tests:
  `tests/unit/cli/test_preflight_unlisted_model.py`.
- **Added:** `ARCI_HTTPS_PROXY=http://host:port` makes the decision upstream sender tunnel through
  an HTTP CONNECT proxy, for environments whose only egress is such a proxy; unset, the direct
  connection is unchanged, and a malformed value is a transport error. Tests:
  `tests/unit/decisions/test_upstream_proxy.py`.
- **Fixed:** the three preflight smoke questions carry `instructions`; the vendor rejects a
  question with neither `instructions` nor `criteria` (400), so the pre-registered smoke request
  could not be accepted as written.
- **Fixed:** `examples/jev_triage_agent/day_one.sh` puts the repository root on `PYTHONPATH`
  (the manifests name `examples.jev_triage_agent.*` modules, invisible to the `arci` console
  script), insists on running from the repository root, and stops with exit 4 unless both arms of
  the N=1 clean pair PASS, so a harness fault that breaks both arms equally cannot be mistaken
  for a measurement.
- **Fixed:** two reader threads, the grader's response reader and the MCP boundary's frame
  reader, could end a read on a "not ready" poll verdict computed before the child wrote and
  before the parent asked them to stop. On a loaded machine the thread was descheduled across
  the child's exit, the stale verdict dropped the whole response, and the trial ended `ERROR`
  (`grader returned invalid output`, or `boundary exited before returning` for command agents)
  at about 1 trial in 400 with 8 workers on 4 cores, which is enough to turn a 200-per-arm
  experiment into an `ERROR` verdict on a busy CI runner. The worker reader already followed
  the correct rule; both readers now snapshot the stop flag before polling, and only a poll
  made after the stop was observed may end the read. Regression tests:
  `tests/unit/runner/test_reader_stop_race.py`.

## v0.6.0 (2026-09-22)

Day-one Jev readiness. The upstream behavior below is derived from vendor and official SDK
documentation and tested against shaped fixtures; it was not run against Jev because no key was
available.

- **A1:** HTTP decision upstreams accept a path-prefixed base URL, including the Vercel AI Gateway
  TypeSafe route and its `typesafe-ai/jev` model id.
- **A2:** Response validation accepts the tested SDK response shapes: unknown metadata is tolerated and rounded
  probability sums are accepted within `1e-3`, while required keys and pinned-model checks remain.
- **A3:** Harness-owned request headers, allowlisted response headers, deterministic transport
  diagnostics, and one recorded bounded wait on an upstream 429/529 make gateway attempts auditable.
- **B4:** `arci preflight MANIFEST` checks credentials, model discovery and one tiny smoke decision,
  then emits a credential-free receipt with exit 0/2/3 semantics.
- **B5:** HTTP experiments pace trial starts through a shared parent token bucket; users divide the
  provider rate by the maximum decisions per trial.
- **B6:** Markdown reports count completed decision recordings and their available token usage,
  and show estimated input cost at the list price read on 2026-09-22 (fixtures and replays are
  free; this is an estimate, not billed spend). Incomplete admissions are excluded; before-injected
  results contribute zero tokens.
- **B7:** The Jev guide now covers the three-command day-one workflow, provider limits, privacy,
  sampled answers and live-run minimality; `docs/results/TEMPLATE-jev.md` standardises write-ups.
- **C8:** The triage example gains a Node 20+ ES-module agent using `@typesafe-ai/sdk` 0.6.0 through
  environment-only `new TypeSafeClient()`, plus CI coverage on Python 3.14 / Node 22.
- **C9:** Decision records retain an independent raw upstream snapshot before perturbation; live
  HTTP upstreams, removal trials ending in ERROR, and replay INVALID results report `reduced`, never
  `1-minimal`.
- **D10:** The offline triage fixture can inject seeded synthetic miscalibration for testing
  confidence gates; it is explicitly not evidence about Jev's calibration.

## v0.5.0 (2026-09-22)

Command agents can now test the decision logic around TypeSafe's Jev/System One API.

- `Manifest.decisions: DecisionSpec` adds a harness-owned loopback `POST /v1/systemone` boundary.
  Agents are redirected through `TYPESAFE_BASE_URL` and a per-trial token; the real upstream key
  stays in the harness (the MCP server child does not inherit it, diagnostics are scrubbed). The
  Python `typesafe-sdk` is exercised unchanged by the acceptance tests; the JavaScript SDK reads the
  same variables but is untested here.
- Admitted decisions use the existing `ToolCall`, `ToolResult` and `RecordedCall` records under
  `decision:systemone`, so budgets, events, diff, minimisation, bundles and exact replay apply.
- `decision_low_confidence` mixes choice probabilities toward uniform without changing the winner;
  `decision_unavailable` returns an injected 529 from a selected occurrence onward.
- The boundary now lives until the command agent exits when decisions are configured, including
  decisions made after the MCP session closes. Decision/MCP overlap and concurrent decisions are
  rejected as harness faults.
- Schema `arci/0.5` adds decision configuration to sealed manifests and trial specs. Records sealed
  by earlier schema versions are not readable; as with every field addition, experiments must be
  re-run.
- The official `typesafe-sdk` is a development-only dependency used by an acceptance test against
  the boundary. Runtime code and `examples/jev_triage_agent` do not import it.
- `examples/jev_triage_agent` is a six-step offline triage demo: a confidence-gating regression is
  blocked, reduced, replayed, and repaired. `docs/DECISIONS.md` documents fixture and real-Jev use.

## v0.4.0 (2026-09-22)

One thing: pre-registered looks, so an experiment can stop early without losing error control.

- `Manifest.looks = (N_1, ..., N_L)`: cumulative pairs per condition, last equal to `n_per_arm`.
  Equal Bonferroni spending, `alpha / L` per look, with either interval method. The run stops at
  the first look that is PASS or BLOCK; the final look is INCONCLUSIVE otherwise. No `looks` is
  the fixed design, unchanged.
- The gate replays every look and treats the first decisive one as a mandatory stop: a store that
  continued past it, stopped without a decision, or is not a whole-pair prefix at a declared look
  is ERROR. The plan is bound into every trial's identity; the look history is sealed into the
  decision.
- `bench/selfcheck.py --looks 50,100,200`: exact enumeration over sequential paths (a
  (x_A, x_B) state table, at most (N+1)^2 states), with the same false-PASS / false-BLOCK <= alpha
  sweep. Measured, K=1: a 0.95 -> 0.65 regression costs 302 expected trials with Clopper-Pearson
  (P(BLOCK) .985 -> .943) and 159 with Newcombe, against 400 for the fixed design; two equal 0.95
  agents cost 350 and 239. The Markdown report shows the look history and the stopping look.

## v0.3.0 (2026-09-22)

One thing: a tighter interval for the margin, opt-in.

- `Manifest.interval_method`: `clopper_pearson` (default, unchanged) or `newcombe` (Newcombe's
  hybrid score interval, method 10, no continuity correction, Wilson per arm at `1 - alpha/K`).
  Frozen with the manifest; printed in every decision and report.
- Calibration by exact enumeration in `bench/selfcheck.py --method newcombe`: a sweep of the
  boundary and the no-change line for p in [0.5, 0.99], N in {20, 50, 100, 200, 400}. Worst
  directional error 0.031 (alpha 0.05). The bench exits non-zero if any sweep fails. Head-to-head
  table in `docs/STATISTICS.md`.
- Why: the clean v0.2 confirmatory run (376/400 vs 308/400) was INCONCLUSIVE by 0.008 under the
  default rule; Clopper-Pearson with Bonferroni was spending about a tenth of its allowed alpha.
  Re-analysed under `newcombe` it blocks. Its sealed verdict stays INCONCLUSIVE.

## v0.2.0 (2026-09-21)

Command agents: test any program that speaks MCP over stdio, not only Python functions.

### Added

- **The out-of-process boundary.** A trial can be any subprocess (`CommandSpec`). Its tools are ONE
  stdio MCP server owned by the harness (`McpServerSpec`). The agent's process tree holds only a
  byte-relay shim (`arci.mcp_shim`); the recorder, fault injection, budgets and fault latches live in
  a harness-owned boundary process (`arci.mcp_boundary`). Same frame protocol, latch precedence,
  deadlines, process-group cleanup and sealed envelopes as v0.1.
- Supported MCP subset (revision 2026-07-28): `initialize`, `notifications/initialized`, `ping`,
  `tools/list`, serial `tools/call` with `resultType: "complete"`. Task results, sampling,
  elicitation and concurrent calls are a harness ERROR, never a silent pass-through.
- Replay for command agents: the recording includes `initialize` and `tools/list`, the server is
  never started, JSON-RPC ids are normalised, consumption must be exact.
- `arci.mcp_toolset_server`: serve any v0.1 python toolset as an MCP server, with a trusted
  `snapshot` for grading.
- `examples/ollama_mcp_agent`: a real tool-calling agent on a local model, with a one-sentence
  prompt regression between its arms. `docs/REAL_AGENTS.md`, `docs/design/0002-...md`.
- Schema `arci/0.2`: `ArmSpec.command`, `Manifest.mcp_server`, `McpServerSpec.snapshot`. An
  experiment is all python agents or all command agents. v0.1 run stores must be re-run.

- `CommandSpec.infra_exit_codes` (default 75, EX_TEMPFAIL): an agent can say "my infrastructure
  failed, not me". The trial is ERROR and invalidates the experiment instead of counting against the
  agent. Added after a local model server died mid-experiment and 435 trials "crashed".

### Evidence (docs/results)

A real local-LLM agent, two arms differing by one sentence of the system prompt, one injected tool
timeout. Four runs are reported, including two invalid ones that each exposed a defect (a bridge
that advertised no tool parameters; a dead model server plus a harness shutdown race). The clean
confirmatory run: 376/400 (94.0%) versus 308/400 (77.0%), bounds [-0.2445, -0.0921], verdict
INCONCLUSIVE by 0.008 under the pre-registered rule. Reported as is.

### Fixed during review

Eleven findings from an adversarial review of the boundary (false REPRODUCED at a deadline kill,
boundary crashes blamed on the agent, client mistakes invalidating experiments, malformed server
results accepted, id reuse, pipe deadlocks, recordings over 1 MiB, path leaks), a shim deadlock, and
a shutdown race that turned about 5% of trials into false ERRORs on a loaded machine.

### Trust model

For command agents the record can no longer be corrupted by accident from inside the agent's
process. This is isolation from accident, not a sandbox: the agent still holds the socket it was
given, and whatever it does outside MCP is invisible.

### Known limits

- One MCP server per trial, stdio only. No HTTP transport yet.
- Tool replay is not agent replay: a live model rarely repeats its calls, so replaying its bundle is
  usually INVALID. Deterministic replay is demonstrated only with scripted clients.
- The Claude Code recipe in `docs/REAL_AGENTS.md` is an untested sketch; no paid-agent trials were
  run for this release. The local-model results are exploratory (one machine, one small model).
- POSIX only (unix sockets, process groups).

## v0.1.0 (2026-09-21)

First release. One claim: a measured regression becomes an executable, reduced failure case.

### What is in it

- Frozen, sealed experiments (`Manifest`), a deterministic paired schedule, one fresh process per
  trial with a separate grader process, a single parent writer for `events.jsonl` and `trials.jsonl`.
- The tool boundary (`ToolBox`): budgets, seeded fault injection (`tool_timeout`, `tool_error_once`,
  `empty_result`, or your own `"module:function"`), record and replay.
- The gate: exact Clopper-Pearson at tail `alpha / (4K)`, Bonferroni bounds on the difference,
  verdicts PASS / BLOCK / INCONCLUSIVE / ERROR with exit codes 0 / 1 / 2 / 3. It never raises.
- `bench/selfcheck.py`: the gate's own operating characteristics by exact enumeration.
- Boundary-aligned trace divergence, ddmin fault minimisation with an honest 1-minimal claim,
  portable replay bundles with hash-verified embedded code.
- CLI (`arci run | gate | report | bundle | replay | diff | minimize`), Markdown and JUnit reports,
  a composite GitHub Action.
- `examples/retry_agent`: agents A, B (A minus one retry) and C (the repair), with a six-step demo.

### How it was checked

229 tests, basedpyright strict, CI on Python 3.11 and 3.14. The acceptance suite was written before
the implementation and is hash-pinned (`FROZEN.sha256`). An adversarial reviewer attacked the design and
the code in four rounds, with reproductions: about 45 findings. They were fixed, or, where out of
scope (a hostile in-process agent, detached descendants), documented as non-goals. The behavioural
fixes have frozen regression tests (`tests/acceptance/test_hardening*.py` and the gate, replay and
schema suites); documentation corrections and the protocol queue bound do not. Every published
calibration number was recomputed independently by the reviewer and matched.

### Known limits and residual risks

- Trust model: the agent is assumed buggy, not hostile. It shares a process with the tool boundary,
  so a deliberately hostile agent can forge its result. See `docs/TRUST_MODEL.md`.
- Only the tool boundary is observed. Direct file, network or subprocess use by the agent is
  invisible. Descendants that start their own session survive cleanup.
- The gate is conservative by design: mid-range success rates need large N to reach PASS, and
  N=20 decides almost nothing. `prior_runs` is author-supplied; no cross-run error budget is enforced.
- Supported statistics range: `alpha` in [1e-6, 0.5] with `alpha >= K x 1e-6`, `n_per_arm <= 10000`.
- Bundles embed only the files you include; the minimiser's output embeds none.
- The final reviewer re-check ran on Python 3.13 in a read-only sandbox, so writing bundle payloads
  to disk was exercised by the test suite and CI (3.11, 3.14) but not by that review.
- POSIX only (process groups, `ps` in tests). Windows is untested.

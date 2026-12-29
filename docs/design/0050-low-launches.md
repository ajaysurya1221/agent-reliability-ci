# 0050: name launches in which far fewer tasks passed than usual

Record of 2026-12-28. It adds a printed warning. The warning changes no verdict, no rule, no stored record
and no exit status. This record sets no version and authorizes no release.

## The problem

If a service is down while a launch runs, most of its tasks fail at once. ARCI reads that as wrong
answers unless the command labels them as errors.

- If the service is down for the old version, or for both, the launch hides a loss. That helps PASS.
- If it is down for the new version only, it looks like a loss. That helps BLOCK.

[Record 0041](0041-crash-warning.md) finds such fails if the results file shows an exception. It cannot
see them in CSV or JSONL files, or behind a client that turns an error into `False`. The review of the
[case-history rule](0049-case-history-rule.md) showed how much this matters: in a made-up example, a
service that is down for both versions in 15% of the rounds gave a wrong PASS in 29% of the campaigns.

## The decision

1. A launch is **low** if all three hold. Only the rounds that the verdict used count, and each version is
   compared with itself:
   - It passed at most half as many tasks as the best round of its version.
   - That is at least 5 tasks fewer.
   - It is at least 6 standard deviations below what the same tasks did in the other rounds. The variance
     is that of independent tasks, with half a pass and half a fail added to each. ARCI computes this
     with fractions, so no rounding decides.

   A task without a result counts as passed in the first two and is left out of the third. So errors
   that are labelled as errors never cause the warning.
2. ARCI names only the low launches that could have helped the verdict:
   - for PASS, those of the old version;
   - for BLOCK, those of the new version, if the old one passed at least 5 tasks more in the same round.
     If the floor gave the BLOCK, the pass rate of the new version counts alone, so this second part is
     left out;
   - for INCONCLUSIVE, those of both versions.
3. ARCI also warns about a PASS if the old version passed no task in any round used, with 5 or more fails
   in each. There is no better round to compare with, and such a PASS says little. The standard rule can
   stop after the first round if the old version was down in it. There is no such warning for a BLOCK: a new
   version that fails everything is what a BLOCK is for, and ARCI prints "New version passed 0 of 100".
4. `arci check-change` prints the warning on stdout and in `verdict.txt`, below the one of record 0041.
   `arci verdict` prints it after its report and in its Markdown. The Markdown of `arci change-report` has
   it under the explanation, so the GitHub Action shows it too:

   ```text
   Warning: in at least 3 of the 20 rounds used, the baseline passed at most half as many tasks as in its best round.
     Baseline: round 4 (0 of 100), round 9 (0 of 100), round 17 (0 of 100). Its best round had 100.
   A task that the baseline fails cannot count as a loss, so the PASS can be wrong.
   The numbers do not show why, so look at the logs and the results.
   If a judge, an API or the test setup was down, repair it, let such results count as errors and not as fails (in CSV and JSONL, write error; in pytest, skip the test; with promptfoo, exit 1), and start one new comparison.
   If the agent itself failed, or many tasks depend on one thing that it got wrong, the results are right as they are. Each new comparison has its own chance of a wrong verdict, so do not start one because you dislike the result.
   This warning does not change the verdict or the exit status.
   ```

   "At least", because ARCI counts only the launches that it names. Others may be as low, but did not help
   the verdict or can be chance.

5. The warning holds round numbers and counts, and no name of a task. There is none for ERROR, before the
   first complete round, or for the research rules.
6. It is computed apart from the decision, from the same bytes. If that fails, `arci check-change` and
   `arci verdict` say so in one line, and `arci change-report` leaves the warning out.
7. A cancel during this step, such as Ctrl-C, was taken for a fault in the warning of record 0041. The
   campaign then still printed a verdict, and with the standard rule it could end with exit 0. It now ends as
   cancelled, as at any other moment.

## What was measured

[A program](../../bench/low_launches/replay.py) in the repository makes [the
tables](../../bench/low_launches/TABLES.md) with the module that ARCI uses.

- **No false alarm in our own launches.** These are the 17,642 launches of our studies and trials, whole
  and cut into 23,900 shorter campaigns. Most of them are different grades of the same answers.
- **Hardly any with tasks that pass or fail on their own:** one in 48,000 made-up campaigns.
- **A service that is down for both versions in 15% of the rounds** (table 4): the warning came with all
  1,166 wrong PASS verdicts of the case-history rule and with all 181 of the standard rule. It came with
  none of the 1,929 BLOCK verdicts, which are right.
- **A service that is down for the new version in 5% of the rounds** (table 4): the standard rule gave
  a wrong BLOCK in 3,481 of 4,000 campaigns. The warning came with 3,264 of them. In the other 217, the
  service was down in the first round, and the campaign stopped there.
- **One launch of the old version without a right answer**, on recorded answers (table 5): the standard
  rule gave a wrong PASS in 1,239 of 1,700 campaigns. The warning came with 1,237 of them.
- **Smaller outages are missed.** If that launch loses 60% of its right answers, the warning came with
  529 of 643 wrong PASS verdicts of the standard rule. With 40% it was 1 of 263, and with 20% none of 43.

## Why this test

- **The best round and not the usual one.** The standard rule can stop after a few rounds. If more than half
  of them were bad, the usual round is a bad one.
- **Half of the passes alone is not enough.** In a small suite, or one that passes rarely, a healthy launch
  often has half as many passes as the best one. So the third part looks at the noise.
- **Task by task.** One pass rate for the whole suite is simpler, but it expects far more chance than there
  is if most tasks always pass or always fail. In the review of this record, it found 338 of the 643 wrong
  PASS verdicts of table 5 with 60% lost, and this test 529. The program for that is not in the repository.
- **Only launches that helped the verdict.** The first design named all low launches with every verdict. It
  called many right BLOCK verdicts doubtful.
- **It is a warning and not an ERROR.** ARCI cannot see whether a service was down or the agent broke. An
  agent that breaks completely now and then is worse, and its results have to count. For the same reason
  the text says that a new comparison needs a cause outside the agent. If a new version breaks completely
  in 8% of its launches, and somebody starts again after every warning, the end was a wrong PASS in all 500
  campaigns with the case-history rule and in 450 of 500 with the standard rule (table 6).

## What it cannot see

- An outage that hits less than about half of the right answers, or bad times that build up slowly.
- An outage in many rounds of a small suite. If all other launches pass everything, ARCI can name one dead
  launch in 4 rounds with 10 tasks, two with 20 tasks and three with 100 tasks (table 3).
- A suite with fewer than 5 tasks. With two rounds it needs 7 tasks, even if all fail.
- An outage in every round, if a few tasks still pass.
- The new version being down in every round before a BLOCK, for example in round 1 if the campaign stopped
  there.
- The new version being down with a PASS, or both being down with a BLOCK. These did not help the verdict.
- The reason. If many tasks need the same thing, a healthy suite has low launches as well: with 100 tasks
  in 10 groups that pass or fail together, about 6 in 10 campaigns with 20 rounds would have one.

No warning does not mean that nothing was down.

We know one sure outage in saved results. In [the answers of another
project](../../bench/case_history/other_project.csv), the quota of one model was used up while one version
of the software was tested. The reports of that project show the message: all 196 answers in the set
`assist-mini` are this error, and 309 of 370 in `questions`. Most of them count as fails there. If that
version is the new one, ARCI cannot name the outage, because it was there in every round. If it is the old
one and the verdict is PASS, the warning comes for `assist-mini`, where that version never passed a case,
and not for `questions`.

## What this record supersedes

Earlier records are not edited, except that 0049 now names the source of its 29%. On the bytes of stdout,
`verdict.txt` and the Markdown of `arci verdict` and `arci change-report`, read 0019, 0025, 0026, 0030,
0036, 0038, 0041, 0046 and 0049 as unchanged without such a launch, and with this warning added where there
is one. Campaigns made before still verify with the same exit status and JSON report. Their Markdown gains
the warning if their files show such a launch.

## What is left open

The exit status stays 0 with a PASS, so a pipeline that reads only the exit status does not notice. Whether
ARCI should withhold such a PASS is the same open question as in record 0041.

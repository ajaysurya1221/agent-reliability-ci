# 0033: the interval rule after Gate-2: the label "experimental" goes, the rule stays opt-in

Record of 2026-12-11. It follows 0030 (the interval rule) and 0031 (its planner mode). The
maintainer asked for this step on 2026-12-11, after the Gate-2 study was counted. It changes
no statistic and no default. This record sets no version and authorizes no release.

## The decision

1. The interval rule and its planner mode are no longer called "experimental".
2. The rule stays **opt-in**. It is selected by `--rule interval` and by nothing else. It is
   never the default. Without `--rule`, `arci check-change`, `arci verdict`,
   `arci change-report` and `arci plan change` behave as before.
3. Where the label is removed, the page says what was checked and what was not. The words
   "proven", "validated", "safe" and "guaranteed" are not used for live behaviour.
4. The pages gain guidance on suite size, taken from the tables of Gate-2.

## What this record supersedes

- The words "experimental and opt-in" in 0030 (its first paragraph) and in 0031 (its first
  paragraph). Read them as "opt-in".
- The sentence in 0030, under "Output and records", that the line after the interval "names
  the rule as experimental". The line now starts `Interval rule (arci-change/3):`. The rest
  of the line is unchanged.

Records 0030 and 0031 are not edited. Everything else in them stands. In particular, the
statements of 0030 under "What the evidence allows" stay required on every user-facing page
about this rule. The Gate-0 and Gate-1 results are kept beside the Gate-2 result, misses
included.

## The evidence

The source is the
[Gate-2 result](https://github.com/ajaysurya1221/agent-reliability-ci/blob/9b4f9a0/plan/exec/v2/study/RESULT-gate-2.md)
(`plan/exec/v2/study/RESULT-gate-2.md` at commit `9b4f9a0`). Its collection and its analysis
were registered before any outcome of a study round was opened.

What was collected:

- Fresh reruns of four hosted models from two providers.
- Two suites: 96 agent tasks and 500 tool-calling tasks.
- 32 of the 48 registered rounds, in one span of rounds registered as about 16 hours.

What was counted, on campaigns of five rounds. A **draw** is one of 200 such campaigns for
each provider and suite, built from the collected rounds. A **wrong statement** is an
interval that lies entirely above or entirely below the true loss.

- **Every registered criterion was met.**
- **Unchanged agent.** Two identical setups were compared, so the true loss is zero. At 96
  tasks 0 of 400 draws claimed more and 0 of 400 claimed less. At 500 tasks the counts were
  the same. The bound is 2.5% on each side.
- **Planted losses of 2, 5 and 10 points.** All six lines were met. The largest count was 3
  of 400 draws (0.75%).
- **Rounds that differ.** Three registered checks looked for runs or rounds that move as a
  whole. None raised a flag.
- **500 tasks.** The rule blocked a planted 5-point loss in 392 of 400 draws (100% and
  96.0%). It passed an unchanged agent in 400 of 400.
- **96 tasks.** The rule blocked a planted 5-point loss in 22.5% and 18.5% of draws and was
  undecided in 77.5% and 81.5%. It blocked a planted 10-point loss in 100% and 99.5%. It
  passed an unchanged agent in 84.5% and 78.5% and was undecided in 15.5% and 21.5%.
- **Wrong verdicts.** In no draw did the rule block an unchanged agent, block a planted
  2-point loss, or pass a planted loss of 5 or 10 points.
- **A rule that blocks on any drop.** It adds up the passes of each version over the same
  five rounds and blocks when the new total is lower. It blocked an unchanged agent in 56.0%
  to 60.5% of draws. A rule that blocks on a drop of 2 points or more did so in 6.5% and 9.5%
  of draws at 96 tasks and in none at 500. The interval rule did so in 0 of 800.

## The limits

These are part of the decision. Pages that drop the label carry the main ones.

- **A clean count does not show much by itself.** The registration says this of the count
  on unchanged agents. It is the expected result when tasks vary independently within a
  round.
- **The proof has a condition.** It holds for tasks that vary independently within a round.
  Gate-2 does not change that.
- **One collection.** Two providers, four models, two suites, one span of rounds. Nothing
  is claimed for other models, other suites or other days.
- **Two models carry the counts.** The identical pairs and every planted loss use one base
  model for each provider. The other two models appear in comparisons of real changes,
  where the true loss is not known.
- **32 of 48 rounds.** Sixteen rounds were not done, so every count has less power than the
  registration assumed. The complete rounds fall in three stretches with gaps of about two
  and three hours.
- **Draws share rounds.** The 400 draws at one size reuse the same 32 rounds. A count over
  them is an estimate and not a test with a known error rate.
- **Five rounds.** The counts above are for campaigns of five rounds, which is what every
  criterion was judged on. Other campaigns made a few wrong statements. With three rounds 1
  of 400 draws did so for an unchanged agent at 96 tasks. With three and with ten rounds
  some draws did so for a planted loss, claiming more or claiming less: at most 4 of 200 in
  one provider and suite. Of the campaigns of five consecutive rounds that share no round,
  1 of 6 did so for a planted 10-point loss in one provider and suite. The result page has
  the tables.
- **The checks for rounds that differ can miss a small shift.** At 500 tasks a shift of 1
  point was not excluded in 1 of 8 series. A series is the round-by-round totals of one
  setup, or of one pair of identical setups. At 96 tasks the study could not exclude a shift
  of 1 point at all.
- **Rounds were 20 minutes apart.** A user's rounds follow each other at once. A shift that
  lasts a few minutes may not be seen in this study.
- **Planted losses are not real regressions.** A planted loss flips passes at random. A
  real regression can be concentrated on a few tasks.
- **The rule is cautious on small suites.** A paired test read once, after round five
  (`tost` in the result tables), blocked a planted 5-point loss at 96 tasks in 52.5% and
  53.0% of draws. The interval rule blocked 22.5% and 18.5%. The paired test blocked a
  planted 2-point loss, which is a wrong verdict, in at most 2.5% of draws. For one provider
  at 96 tasks it passed a planted 5-point loss in 0.5% of draws. At 500 tasks it blocked
  400 of 400 and the interval rule 392. So the interval rule is the more cautious of the
  two on a small suite. It can be read after every round; the paired test has one look.
- **The earlier misses stand.** In Gate-1 the rule missed the bar registered for it. On
  that study's fresh reruns one setup went over the bound; that reading was chosen after
  the count and is a hint, not a finding. Gate-2 does not undo either result.

## What stays unchanged

- The default rule of `arci check-change`.
- The verdict logic of every rule, and every number in the interval rule: the margins, the
  stake, the two wealths, the crossing test and the limit on errored pairs.
- The formats `arci-change/3`, `arci-change-decision/3`, `arci-change-report/2` and
  `arci.plan.change.v3`. No sealed field and no digest input changes.
- Every file in `FROZEN.sha256`, and the acceptance tests.
- The runtime dependencies.

## What changes

- **One rendered sentence.** The rule sentence in the transcript (`verdict.txt`), in the
  Markdown report and in the planner output loses its first word. It now starts
  `Interval rule (arci-change/3):`.
- **Help texts.** The help of `--rule` in `arci check-change` and `arci plan change` says
  `opt-in` where it said `experimental`. The closing line of `arci plan change --help` and
  the description of the Action input `rule` change in the same way.
- **Docs.** The README, the reference, the two recipes and the statistical contract drop
  the label, add the Gate-2 statements and link this record.

**Campaigns made before this change still verify.** The rule sentence is in no JSON record,
no rule file and no schema. A campaign's manifest holds the SHA-256 of that campaign's own
`verdict.txt`. `arci change-report` checks the stored bytes against that digest. It reads
the verdict lines and the budget lines from the transcript, and it does not render the
transcript again to compare. `arci verdict` replays from `rule.yaml` and the snapshots. So
a transcript with the old first word keeps its digest and still verifies. Its JSON report
is the same. Its Markdown report is rendered from the rule file, so it shows the new
sentence while the stored transcript keeps the old one. A unit test holds this:
`tests/unit/change/test_interval_status.py`.

A script outside this repository that searches a transcript for the old sentence will no
longer find it in new campaigns.

## Not in this record

- A version number or a release.
- Pinning `docs/STATISTICS_INTERVAL.md` in `FROZEN.sha256`.
- Any change to the default rule.

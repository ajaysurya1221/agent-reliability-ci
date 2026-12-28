# 0049: check-change rule with case history: smaller losses with at most 40 rounds

Record by the orchestrator, 2026-12-27. It extends 0019 (`arci check-change`) and 0025 (rule v2) in the
way 0030 did. The maintainer asked for it on 2026-12-27, after the study of 21 real changes. The rule is
**experimental and opt-in**. It is never the default under this record.

The rule got a better formula after the first draft of this record. The first form was never released.
[What changed](#what-changed-after-the-first-draft) has a section of its own, and everything else
describes the present form.

## Why

The study of 21 real changes ([results](../../bench/decafclaw_history/README.md#the-results)) found no
wrong verdict, but the standard rule stopped only 6 of 12 switches that lost 5 points or more. A loss of
6 to 7 points against a margin of 5 was hardly ever seen within 20 rounds.

Two things hold the rule back:

1. **It treats fixed differences between cases as noise.** In the study, 73% of the cases never changed
   in 30 launches of both versions. A few cases always lost or always won. The standard rule has to
   assume that such a pattern could be chance, in every round again.
2. **Twenty rounds are too few for a small loss.** That limit was ours, not one of the rule.

## What the replays show

[A program](../../bench/case_history/README.md) in the repository plays the rule on the answers of the
study: 51 comparisons with 12 to 83 cases, each also with the two versions swapped. It uses the same
module as ARCI. The numbers of this section are from [its tables](../../bench/case_history/TABLES.md),
apart from the runs that are named below. This table shows how often the right verdict came, and in
brackets the launches on average:

| The margin is | Standard, 20 rounds | Standard, 40 rounds | Case history, 20 rounds | Case history, 40 rounds |
|---|---:|---:|---:|---:|
| 2 points away from the loss | 25.1% (37.0) | 47.2% (62.5) | 42.4% (35.9) | 74.1% (56.6) |
| 3 points away from the loss | 53.3% (31.3) | 81.7% (43.7) | 72.6% (29.6) | 94.5% (39.2) |
| 4 points away from the loss | 76.9% (25.3) | 95.9% (29.8) | 89.8% (24.1) | 99.4% (28.4) |
| 10 points away from the loss | 100.0% (8.3) | 100.0% (8.3) | 100.0% (13.5) | 100.0% (13.6) |
| 5 points, nothing changed | 95.3% (16.7) | 99.8% (17.3) | 96.3% (19.6) | 99.9% (21.7) |

Most of these settings have PASS as the right verdict. Where BLOCK was right (18, 15 and 13 settings for
2, 3 and 4 points), 40 rounds gave it in 66.5%, 93.7% and 99.3% with case history and in 24.7%, 72.0%
and 95.6% with the standard rule.

With the margin at exactly the real loss, both verdicts are wrong. That could be tested in 34 of the 102
directions. With 40 rounds, PASS came in 0.86% of the campaigns on average and BLOCK in 1.16%. The
standard rule had 0.38% and 0.40%. The limit is 2.5% for each. No row was above it with PASS and three
with BLOCK. The highest had 2.9%. With the standard rule the highest row had 4.9%, and about 3.8% in a
longer run.

A longer run with another program, not in the repository, played each row 100,000 times. Two rows stay a
little above the limit for BLOCK, with 3.0% and 2.7%. The cases of one recorded launch are not fully
independent, so the limit has no proof there.

**The choice was made on the same answers.** We call them the samples. The idea was found on them, and
the formula was picked with their help. So the numbers above may look too good.

**Other answers of the study give the same picture.** The runs of ARCI in the study had answers of their
own. The formula was not chosen with them, but their verdicts were the reason to look for a new rule.
With 40 rounds, the right verdict came in 68.2%, 91.1% and 98.4% at 2, 3 and 4 points, and in 31.0%,
71.0% and 93.8% with the standard rule. These are only 30 of the 51 comparisons. Where the standard rule
had a quick verdict, there are too few launches. So the 30 are harder, above all for the standard rule.
The same 30 gave 66.4%, 92.0% and 99.0% on the samples, and 31.5%, 72.7% and 93.8% with the standard
rule. So nothing shows that the rule only fits the samples. With the margin at the real loss, a wrong
PASS came in 1.34% and a wrong BLOCK in 1.07% on average, and in 0.32% and 0.27% with the standard rule.
The highest row of this rule had 3.1% and 2.9%, with 750 campaigns for each row.

**In their real order,** 51 runs can be played once. ARCI ended each of them when the standard rule had
its verdict, so this is no fair race for either rule. In the 14 runs in which the standard rule had no
verdict before round 20, this rule had 5 and the standard rule 2. In the 37 others the standard rule was
done earlier. This rule had 15 verdicts by then. 16 of these runs ended before round 6, and this rule
gives no PASS or BLOCK that early. All verdicts of both rules were right.

**Launches made up from the answers of another project.** The project home-assistant-datasets publishes
the graded answers of many models. We use all pairs in three of its four sets of cases: 16 with two
versions of the software and one model, and 470 with two models and one version. With 40 rounds and the
margin 3 points away from the real loss, this rule gave the right verdict in 97.5% for two versions of
the software and in 99.0% for two models. The standard rule had 82.4% and 65.4%. At 2 points it was
84.4% and 92.1% against 52.1% and 37.9%. In two of the 16 pairs, the service failed and the loss was
more than 50 points, so only 14 count here. Other pairs could give quite different numbers.

That project asked each case mostly 4, 5 or 10 times, all in a row. So we had to estimate the pass
rates, and to make up the launches from them. In these launches, the cases do not depend on each other.
So they show nothing about launches that go up or down as a whole.

**Whole launches of another project.** This was the condition for any release that recommends the rule.
The rule was already finished. We recorded 40 rounds of eight versions of miro-mcp-server with its own
106 cases and `claude-haiku-5-5`, and [the plan](../../bench/case_history/miro/PLAN.md) was written
before the first call. With both launches of a round drawn together, the right verdict came in 85.3% and
98.9% at 2 and 3 points, and in 36.4% and 75.4% with the standard rule. Most of these pairs are versions
that do not follow each other. For the three real changes among them, it was 97% against 92% at 3
points, and 85% against 51% at 2. With the margin at the real loss, a wrong PASS came in 1.34% and a
wrong BLOCK in 1.41% on average, and in 0.29% and 0.58% with the standard rule ([all
tables](../../bench/case_history/miro/TABLES.md)).

By the plan, the rule is within its limit there and it helps. But we could not see that these launches
go up and down as a whole, so this check says nothing about such times. That meets the condition only in
part. ARCI does not recommend the rule yet, and it stays experimental.

We tested the estimate with the samples of the study. We made up launches with the pass rates of all 30
recorded launches, and with the rates that it gives if it sees only the first 5. At 2 points, this rule
had 77.7% with the estimate and 75.8% with the known rates, and the standard rule had 48.6% and 48.5%.
At 3 points it was 95.5% and 94.7%, and 81.5% and 81.8% with the standard rule. So the estimate looks
about 2 points too good for this rule at 2 points, and less than 1 at 3. With other choices of 5
launches, its lead was about 3 points too big with the margin 2 points away, and about 1 with 3 points,
in a run that is not in the repository. First we had compared the estimate with the 30 launches
themselves, with the answers of each case shuffled. There, in a run that is not in the repository, this
rule looked 5 points too good at 2 points. But in only 30 launches, some cases go up and down together
by chance. So now both sides have 100 made-up launches.

These launches are in table 7, and this is its second version. The first one had only a part of the
reports, and it estimated each side on its own. A review showed that this was unfair to the standard
rule. The rule itself was not changed after we saw the answers.

Two older programs, not in the repository, gave the same verdicts as the module on 102 campaigns. One
more, written from the contract alone, is part of the tests.

## What changed after the first draft

**A better way to bet.** The first form had two fixed stakes, 1/4 and 1/2. The present form estimates
how much the results vary and bets accordingly. Account A has a quarter of the money and is quick if the
loss is far from the margin. Account B has the rest. It looks at how much is missing to 40 and at the
rounds that are left, and bets just as much as it takes. In the table of the first draft, 40 rounds gave
the right verdict in 67% at 2 points and in 91% at 3 points. That table came from other programs, on the
same answers.

The first form was also worse than the standard rule when many cases change at random. We tried a few
settings of that kind again, and with 40 rounds the present form is better. With 6 to 10 rounds, the
standard rule can still find a clear loss more often. These tries are not in the repository.

**Waiting.** A side whose wealth has reached 40 may have to wait before it gets its verdict. The reason
is that whole launches can have good and bad moments, and then the limit of 2.5% has no proof. The
tables show what happened without waiting, with the margin at the real loss:

- With good and bad moments that many cases share, up to 49.2% of the campaigns ended with a wrong PASS
  and up to 50.8% with a wrong BLOCK.
- If one single launch in the first 20 rounds was graded as completely failed, 95.1% ended with a wrong
  PASS (old version failed) or 92.9% with a wrong BLOCK (new version failed).

The standard rule has the same fault, with up to 47.5% in the first case and 73% in the second. It stays
as it is.

**Smaller changes.**

- No PASS or BLOCK comes before round 6. So `--max-rounds` goes from 6 to 40 and no longer from 1. ERROR
  can come earlier.
- An errored pair counts as the worst pair for each side everywhere, also in the past of its case.
- The money of each account is rounded down to a multiple of `10^-120` after each round. So the numbers
  stay short, and every program gets the same ones.
- The plan check plays the rule itself.

## What waiting costs

All with at most 40 rounds, against the same rule without waiting:

- **Right verdicts:** 74.1% and not 76.3% with the margin 2 points away from the real loss, 94.5% and
  not 95.2% at 3 points. At 4 points both have 99.4%.
- **Launches:** about 2 more in these settings. With the margin 10 points away it is 13.6 and not 8.9,
  and if nothing changed 21.7 and not 19.1. PASS or BLOCK takes at least 13 launches: one that lists the
  cases and two for each of 6 rounds.
- **No verdict after a failed launch.** If nothing had changed, but one launch of the new version failed
  completely, 50.1% of the campaigns ended without a verdict and 49.9% with PASS. The standard rule gave
  PASS in 72.4% there, but a wrong BLOCK in 20.6%.

## What still goes wrong

The limit of 2.5% needs independent cases, and waiting does not replace that. The numbers are from
[tables 3, 5, 6 and 7](../../bench/case_history/TABLES.md), with the margin at the real loss and at most
40 rounds:

- **New moments in every launch.** Up to 3.7% wrong PASS and up to 3.0% wrong BLOCK. The 3.7% is for
  moments of the new version alone, with 80 cases that all vary.
- **Moments that last** for many launches. Waiting hardly helps: 15.4% to 28.1% for each wrong verdict.
  Without waiting it was 18.8% to 44.3%, and with the standard rule 17.9% to 40.6%. With weaker ones,
  only this rule was over the limit. In a simulation that is not in the repository, all launches of
  about 10 rounds in a row were better or worse together, typically by about 3 points. Each wrong
  verdict came in about 4% of the campaigns, and in about 1% with the standard rule.
- **Rare outages of one version.** Each launch of the new version had a chance of 1 in 10 to be a bad
  one, with about 40% of its right answers lost. A wrong PASS came in 20.86% of the campaigns on average
  and in 44.3% for the highest row. The standard rule had 31.11% and 59.0%, and also 25.92% wrong BLOCKs
  on average.
- **A service that is down for both versions,** or that is bad only during the first launch of each
  round. [The contract](../STATISTICS_CASE_HISTORY.md#what-is-not-covered) has an example of each. In the
  first one, a wrong PASS came in 11.8% of the campaigns with 6 rounds, and in 4.0% with the standard
  rule. With 40 rounds it was 29% against 5.4%. The 29% is from [table
  4](../../bench/low_launches/TABLES.md) of the program for record 0050, which adds a warning.
- **A slow drift.** The verdict is often wrong. The new version lost more and more of its right answers,
  up to 10% in the last round. A wrong PASS came in 34.34% of the campaigns on average and in 82.3% for
  the highest row. The standard rule had 44.39% and 93.7%.
- **One launch that failed in part.** A launch that failed completely is caught, but one in which about
  a fifth of the cases failed is not caught so well. A failed launch of the old version can cause a
  wrong PASS, and one of the new version a wrong BLOCK. Here it was one of the first 20 rounds. The
  result depends on the answers. On the samples of the study, this rule was better on average: 2.14%
  wrong PASS (old version) and 2.21% wrong BLOCK (new version) against 2.96% and 3.23% with the standard
  rule. But that lead comes from a few comparisons, above all from one with 83 cases. On the other
  answers of the same study, this rule was worse: 2.49% and 2.47% against 1.67% and 1.86%. On launches
  made up from the answers of another project, it was 1.94% and 2.36% against 3.33% and 3.01% for two
  versions of the software, and 0.66% and 0.80% against 3.97% and 3.97% for two models. The highest row
  had 6.3% on the samples, and 32.0% with the standard rule. In table 6 the highest row had 7.0% with
  this rule and 7.3% with the standard rule. If the bad launch came later, in rounds 21 to 40, the
  standard rule was better on average: about 0.8% against 1.8% on the samples, in a run that is not in
  the repository.

We do not know how often such things happen in practice, or how strong they are.

## What a break test found

After the rule was finished, an independent review tried to break it, with a program of its own that was
written from the contract. We ran the programs of this review again. The formula, the arithmetic and the
limit of 2.5% held. These things did not, and are fixed now:

- A rule file with `first_verdict_round: 6.0` was accepted, and so was a previous decision with `true` or
  `"2"` where a number belongs.
- A rule file was recognized by the plain text of its format name. So the same name with an escape was
  refused.
- The plan promised a round for PASS "if both versions always agree". That is only right if nothing
  varies.
- PASS could be printed next to a PASS wealth of 0, without a word about the earlier round in which it
  had reached 40.
- With this rule, `arci verdict --markdown` had no table of the tasks. The refusal of a very small margin
  gave a wrong reason. The notice about rounds with many errors said that the limit does not hold if the
  errors depend on each other across rounds, but lost results alone do not break it.

It also found examples in which the conditions do not hold and this rule does worse than the standard
one. They are in [the statistical contract](../STATISTICS_CASE_HISTORY.md#what-is-not-covered), and [a
test](../../tests/unit/change/test_case_history_limits.py) counts them.

Two texts that both rules print stay as they are, because a registered study pins their file. The list of
tasks that got worse gives a limit of 1 in 40, which holds only if errors do not hit wins more often than
losses. And it says that a task needs a number of losses "and no win" to be listed. A task with a win can
be listed too, but it needs more losses. [The recipe](../recipes/check-change.md) says both.

## Compatibility

- The rule is selected only by `--rule case-history`. Without it, every command writes the same files
  and the same bytes as before.
- It has its own format (`arci-change/9`), its own decision record (`arci-change-decision/9`), its own
  history and predecessor checks, in the new modules `src/arci/change_case_history.py` and
  `src/arci/case_history_replay.py`. `src/arci/outcomes.py` does not change, because the registered
  low-disagreement study pins it byte for byte. The numbers 4 to 8 are taken by the research rules.
  `check-change`, `arci verdict` and `arci change-report` choose by the rule's schema string.
- The report schema is `arci-change-report/10`, and `arci-change-report/11` for a continued campaign.
- These names stay the same for the present form, because the first one was never released. A rule file
  of the first form is refused.
- No frozen file changes. [The statistical contract](../STATISTICS_CASE_HISTORY.md) and this record are
  new and get pinned only at a release. This record sets no version and authorizes no release.
- An older ARCI refuses an `arci-change/9` rule with exit 3.

## Decision

### Command and rule file

```text
arci check-change ... --rule case-history [--margin R] [--max-rounds K]
```

- `--margin R` as with the standard rule, default `1/10`.
- `--max-rounds K` from 6 to 40, default 40. `N * K` is at most 100000.
- `arci-change/9` holds: `schema_version`, `suite_id`, `tasks`, `alpha` (`"1/20"`), `margin`, `shares`
  (`["1/4", "3/4"]`, how the money is split between the accounts A and B), `smallest_factors` (`["3/10",
  "1/20"]`, the smallest factor that one case can give in A and in B), `first_verdict_round` (`6`),
  `max_rounds`, `max_errored_pairs` (`ceil(N K / 100)`, other values are refused), `score`,
  `pass_at_least`, `cluster` (`"none"`) and `fixed_before_runs: true`. Unknown fields are refused.

### The rule

[The statistical contract](../STATISTICS_CASE_HISTORY.md) is the definition: the centre, the two
accounts and their slopes, errored pairs, waiting, the order of the verdicts and the whole-number
arithmetic. Whole numbers or fractions decide, never floating point.

A side that has reached 40 still has to wait in three cases. The records name the first one that is
true:

- `round`: fewer than 6 rounds are complete.
- `lead`: all rounds together do not show a mean loss on the side of this claim.
- `spread`: whole launches differ from each other more than independent cases with an unchanged chance to
  pass would, and the lead is not large compared with that.

A side that waits can still get its verdict at a later round end.

### Plan check

ARCI plays three campaigns with the rule itself before the first round: one in which the two versions
never differ, one with only losses and one with only gains. The plan prints the rounds in which they get
PASS, BLOCK and PASS. They are extremes, not estimates. We have not proved that no other campaign is
quicker. In the first one, every task passes with both versions in every round. If both versions agree
but go up and down together, PASS can come later.

This check refuses a plan only if a version that never differs could not get PASS within `K` rounds. The
plan also says that there is no PASS or BLOCK before round 6 (13 launches), and names the rule as
experimental.

### Refusals (exit 3, before any launch, also before discovery)

1. `--rule case-history` with `--floor`, `--critical`, `--critical-margin`, `--cluster round`,
   `--block-above`, `--pass-below`, `--example`, `--same` or a shared launch ledger. The message names
   every one of them that was given.
2. `--max-rounds` below 6 or above 40.
3. A margin that the standard rule refuses. That includes a margin so small that the standard rule could
   not give PASS within 100000 pairs if both versions always agree, even if this rule could. The message
   says so.

After discovery: `N * K` above 100000, and the plan check above. If not even 6 rounds fit, the message
gives the largest number of tasks that this rule can take.

Allowed, with their usual meaning: `--plan-only`, `--provenance`, the budgets, `--pause-after` and
`--resume`, `--against` with its options, `--judge-check`, `--format`, `--timeout-seconds` and
`--out-dir`.

A budget of fewer than 13 launches is not refused. It gives no PASS or BLOCK, unless the campaign is
continued. If `--max-launches` of a new campaign is that small, the plan ends with a warning.

### Output and records

- Each look holds the round, the errored pairs so far and the verdict. For each side it has the wealth
  (six digits), whether that has crossed 40 so far, and `pass_hold` or `block_hold`: `null`, `"round"`,
  `"lead"` or `"spread"`. A side that has not crossed has no hold. The decision holds the counts for
  each case, as with the other rules.
- If a side has to wait at the end, the output says that its evidence is strong enough and why there is
  still no verdict. After `spread` it says that this can be chance, or that something touches many tasks
  at once, and that the rule cannot tell the two apart. It also says to look for a launch where many
  tasks failed, passed or had an error at once, and that the report shows it. If no launch stands out,
  it can be chance, or many launches were each a little better or worse.
- `plan.json` has `rule: "case-history"`, `margin` and `shares`, and `arci change-report` checks each
  against the rule.
- `arci verdict` replays a rule file of this format to the same decision, apart from the seal and the
  paths. With `--markdown` it also writes a table of all tasks with their counts.
- If the wealth that decided has fallen below 40 again, the output names the round in which it first
  reached 40. If the other side has reached 40 too, the output says why it has no verdict.
- If tasks in the list of tasks that got worse had errored pairs, the output and the Markdown report say
  so, because that list leaves them out.
- Where a rule file or a previous decision holds a whole number, it has to be written as one. There ARCI
  refuses `6.0`, `"6"` and `true`, also where the value would be the same.
- `arci change-report` shows for each round how many cases each version passed in that round alone, and
  the wealths. So a launch that went wrong can be seen, also if both versions failed in the same round.
  Below the table are the rounds in which a side had to wait, with the reason. In the JSON report each
  round has the same two counts, `baseline_passes_this_round` and `candidate_passes_this_round`. An
  errored result counts as not passed.
- A campaign that was paused and continued gives the same rounds, wealths, holds and verdict as one that
  was not. The past of a case is always rebuilt from the saved results, never stored. A campaign that
  stops before round 6 says that this rule gives no PASS or BLOCK before that round.
- The next steps after INCONCLUSIVE never suggest more than 40 rounds.
- The warning about crashed runs prints only its counts, because a changed grade also changes what later
  rounds count.
- `arci plan change --pilot` refuses a campaign of this format.
- The GitHub Action passes `rule: case-history` through.

## Acceptance items

1. Without `--rule case-history`, every file and every line of output stays the same. The existing
   golden files and tests pass. Only tests that pin the list of allowed `--rule` values may change.
2. The whole-number form equals the formula of the contract in exact fractions.
3. No factor of account A is below 3/10 and none of account B below 1/20, for each value of `d`.
4. The exact expected value of the product of one round is at most 1 for each account whenever the mean
   loss is on the wrong side, for random laws and random pasts.
5. Simulated campaigns with independent cases and a loss of exactly the margin (at least 4,000 for each
   setting, fixed seeds, unequal cases): each wrong verdict in at most 2.5% plus three standard errors.
   The same holds for reaching 40 at all, without waiting.
6. An independent program, written from the contract alone, gives the same accounts, wealths, holds and
   verdicts.
7. An errored pair counts as the worst pair for each side, so it never gives a side more than the lost
   result would have given in that round. Order: ERROR, BLOCK, PASS.
8. Replay, predecessor checks, the report and a paused campaign work as above. A changed rule, digest,
   result, hold or history is refused.
9. Every refusal exits with 3 and names the options.
10. Waiting follows the contract, also exactly at its limits. It never gives a verdict to a side that
    has not crossed.
11. The tables of the replays come from a program in the repository that plays the module of ARCI.

If item 4 or 5 fails, the rule is not released.

## Not in this record

- **A check with real launches that go up and down together strongly.** In the launches of the other
  project we could not see it. Until there is such a check, the rule stays experimental.
- **A limit that also holds when cases fail together.** Waiting makes wrong verdicts rarer in some of
  these settings. It proves nothing, and it hardly helps against moments that last or a slow drift.
- **Leaving out settled cases.** That would save calls, but it needs random draws, a way to tell the
  command which cases to run, and a change to the command of each user. It gets a record of its own.
- A default, a floor, critical cases or round clustering with this rule.
- Projection in `arci plan change`.
- A version number, a release or any change to `FROZEN.sha256`.

# Plan: whole launches of another project

The first form of this plan was written before the first call to a model, on 28 December 2026. Its trial
run failed one of its own conditions. The second form was written after that and before the second trial
run. [The first trial run](#the-first-trial-run) says what we saw and what we changed. After the second
trial run and before the main run, we added its result, the program that counts, and a few details of
how it counts. Faults in that program are only fixed as long as nobody has looked at the passes of the
main run. A review found some while the main run was recorded, and [one
part](#what-changed-during-the-main-run) names the changes to this plan. [The last
part](#what-changed-after-the-result) names what we changed after we had seen the result. The dates in
git are our own. We published the plan together with the result, and after the main run we had moved its
commits onto a newer one. So nobody outside can check when it was written.

## The question

Does the case-history rule keep its promise on another project, also if whole launches go up or down
together? Table 7 cannot answer this, because its launches are made up case by case. So we record whole
launches ourselves.

## What is run

- **Project:** [miro-mcp-server](https://github.com/olgasafonova/miro-mcp-server) by Olga Safonova
  (MIT). It gives an agent 77 to 110 tools for a whiteboard. Its own cases ask for the right tool, and
  its grader compares the name of the tool.
- **Cases:** `evals/tool_selection.json` and `evals/confusion_pairs.json` at commit `1af8ae869`, the
  same ones for all versions. Four questions come twice and count once, so there are 107 cases. If a
  version has no right tool for a case, the case is left out for all versions of the run. In the main
  run this is one case, `create_text or create_sticky or create_doc 3`, because the versions of A have
  no tool `miro_create_doc`. So the main run has 106 cases. The third file of the project, about
  arguments, is not used, because it needs the parameters of the tools.
- **Versions:** the names and texts of the tools at each commit, in the order of the source.
- **The call:** the same as in a caller that this author wrote for a sister project,
  mediawiki-mcp-server. One call for each case, tools without parameters, and the instruction to pick
  exactly one tool. Six things differ: "Miro" in place of "MediaWiki" in the instruction, the model, up
  to 5 tries if the service fails, a call may take 120 seconds and not only 30, the model may think
  before it picks a tool, and its answer can be longer (4,096 tokens).
- **Model:** `claude-haiku-5-5` with its default settings.
- **Pass:** the first tool that the model picks is the right one. All else is a fail, also an answer
  without a tool, a refusal and an answer that never came. We show how many never came and how many had
  no tool ([times.csv](times.csv) has both for each launch).

| Change | Old | New | What changed |
|---|---|---|---|
| A | `3d33e09` | `d806f12` | all 77 texts, cut to about a third |
| B | `731acbb` | `9cabead` | "USE WHEN" added to 6 weak tools, and "NOT FOR" to one of them |
| C | `7f5dc25` | `1aa8b05` | "USE WHEN" added to 30 tools |
| D | `813af75` | `7fccc56` | lines cut from 72 texts, and one text got longer |

## The first trial run

It had 10 launches of `fc3baa8` with 107 cases each, on 28 December 2026. Of the answers, 8.9% were
wrong and none was missing. But only 2 cases were neither always right nor always wrong, and the plan
asked for at least 8. So the launches were nearly copies of each other, and there was nothing to learn
from them. The plan said that there is no main run then, and there was none.

The caller that we copied forces the model to pick a tool. With this model, a forced pick skips the
thinking, and we think that this is why the answers hardly changed. So two things are different now:

1. The model may think first, as it does with its default settings. The instruction still says that it
   has to pick exactly one tool.
2. Answers with thinking cost more. So the main run may be smaller, and its versions now start in
   another order (see below). The limit for all calls together is still $10, with both trial runs.

The conditions below are the same as before. There is no third trial run.

## The second trial run

10 launches of `fc3baa8` again, a version that is in none of these changes. We go on only if

1. at least 3% of its answers are wrong,
2. at least 8 cases are neither always right nor always wrong,
3. at most 1% of the answers never came, and
4. all calls together, with both trial runs, cost at most $10. For this, the main run needs at least the
   six versions of A, B and C.

If not, there is no main run, and the pages say that the question is still open. Another project or
model would need a new plan that names both trial runs.

**The result:** 39.9% of the answers were wrong, and 45 cases were neither always right nor always
wrong. No answer was missing. In 31.4% of the answers, the model answered without a tool, which counts
as a fail. Both trial runs cost $0.65 together. With the rule for the cost below, the six versions of A,
B and C need up to $8.83, and a seventh would be too much. So all four conditions hold for a main run
with these six versions. The grades of both trial runs are in [trials.csv](trials.csv).

## A last change before the main run

The main run was started with six versions and stopped after one launch. Nobody has looked at the
answers of that launch, and they are not used. It cost $0.04.

The reason is table 2 below. It needs at least 10 pairs of versions whose loss is at least 1 point, or
the main point stays open. Six versions make only 15 pairs. If versions differ by about 2 points, the
point would stay open with a chance of about 1 in 4, and with eight versions 1 in 100. There was more
money now, so the main run has the eight versions of A, B, C and D, up to $13.30, and the limit for all
calls together is $15.

## Main run

40 rounds. In each round every version has one launch, one after the other. The order is random in the
odd rounds, and each even round has the reverse order of the one before. So the versions see the same
good and bad times, and none is favoured by its place.

The main run has the eight versions of A, B, C and D, as in the first form of this plan. The second form
had only the six versions of A, B and C for sure, and more if the money allowed it.

To know what fits, the cost of a launch is worked out from the length of the texts of a version and from
the mean length of an answer in the second trial run, plus 10% to be safe.

During the run nobody looks at passes and fails, only at missing answers and at the money. The recorder
stops if the first answer of a launch or more than 5% of them never come. An interrupted round is
recorded again as a whole, and its first part is kept aside. If the run ends early, only complete rounds
count. In the end, the main run cost $11.05, and all calls together $11.74.

## What is counted

The rule is ARCI's own module, unchanged, whatever comes out. All numbers are for at most 40 rounds.
Each pair of an older and a newer version is played as it was and swapped. The numbers are first
averaged over the settings of a pair and then over the pairs.

**Drawing.** A campaign draws from the recorded rounds in three ways:

- **Rounds:** 40 round numbers at random. Each one gives the launches of both versions from that round.
  This is closest to a real run, where both versions are launched right after each other.
- **Apart:** each launch is drawn on its own, as in tables 1 and 2 of [TABLES.md](../TABLES.md).
- **Blocks:** 8 times 5 rounds in a row, both launches from the same round. After the last round comes
  the first one again, so that every round is equally likely. This keeps some of the good and bad times
  that last for more than one round. But 5 rounds in a row out of only 40 vary about a tenth less than 5
  single ones. So blocks give fewer wrong verdicts, even if nothing lasts.

**Tables.**

1. **Right verdicts,** with the margin 2, 3, 4 and 10 points above the recorded loss (PASS is right) or
   below it (BLOCK is right). 100 campaigns for each setting, drawn as rounds and apart.
2. **Wrong verdicts,** with the margin at the recorded loss, so both verdicts are wrong. 400 campaigns
   for each row, drawn in all three ways. Only margins from 1 to 30 points are possible in ARCI, so
   pairs with a smaller loss are missing here.
3. **The real changes** on their own, with the loss and its 95% interval.
4. **In their real order,** all rows once, with margins of 5 and 10 points: how often a verdict came,
   and when. We do not call it right or wrong by the loss of the same rounds. As a separate look, rounds
   1 to 20 are played with at most 20 rounds and compared with the loss in rounds 21 to 40, and the
   other way round.
5. **Do launches go up and down as a whole?** The spread of the passes for each launch, compared with
   cases on their own, and three tests with 10,000 shuffles each and a limit of 5%:
   - as a whole: shuffle the answers of each case over the launches of a version, and compare the
     variance of the passes for each launch, summed over the versions;
   - shared: shuffle the launches of each version, and compare the variance of the passes that all
     versions have together in a round;
   - lasting: shuffle the rounds, and compare how alike the launches of a version in neighbouring rounds
     are, summed over the versions.

If lasting finds something, shared can find something by chance more often than in 5%.

The rule without waiting is shown as a control.

## How we will read it

**1. Is it safe?** This is the main point. The case-history rule passes it if its wrong PASS and its
wrong BLOCK in table 2 are each at most 2.5% on average, drawn as rounds and drawn apart. With fewer
than 10 pairs in the table, the point stays open. If blocks give more than 2.5%, the pages say that the
rule is over its limit there. If the third test finds that good and bad times lasted, they say so, and
that the rule makes no promise for such times. At most 2.5% in blocks does not show that the rule is
safe if such times last.

**2. Does it help?** It passes if, 2 points away from the loss, it gives the right verdict more often
than the standard rule, drawn as rounds, also if any one version is left out. This counts only if both
rules have at most 2.5% wrong verdicts of each kind in table 2, drawn as rounds. A rule that has more
decides more often than it may, and then we show the numbers without a winner. If both rules have 99% or
more, it is a tie.

**3. Did we test what we wanted?** If the first test in table 5 finds something, the pages say how
strong it is, and that stronger ups and downs are still open. If it finds nothing, we could not see that
launches go up and down as a whole. Then the pages say that this question is still open, also if points
1 and 2 pass. If one of the other two tests finds something then, the pages say what it was, and that it
was weak.

Single rows can be above 2.5% by chance. We show the highest ones, but they do not decide. All versions
come from one project, with the same cases and one model. So the pairs are not independent, and another
project could give other numbers.

## What changed during the main run

All of this was changed before anybody looked at a pass or a fail of the main run:

- Point 1 said that the rule does not hold if good and bad times last, whatever the blocks show. That
  was too strong. If all versions share such times and the loss stays the same in them, the rule kept
  its limit in a small simulation. If the loss changed with them, it did not: a wrong BLOCK came in up
  to 15.5% of the campaigns. These simulations are not in the repository. So now the pages say what the
  blocks show, and that the rule makes no promise for such times.
- Point 1 did not say that blocks vary less than single rounds.
- Point 2 asked only the standard rule to stay within 2.5%. So a rule that leads because it decides too
  often could have won. Now it asks both rules.
- Point 3 said that launches did not go up and down as a whole if the first test finds nothing. No test
  can show that. It also did not say how strong the ups and downs were that we found. And the second and
  the third test each have their own sentence now.
- The means are compared with 2.5% and 99% as exact fractions.
- In table 4, a verdict does not agree with the other half if the loss there is exactly the margin. If
  the run ends early, the look at the two halves is left out, and the interval in table 3 uses the real
  number of rounds.
- The number of cases in the main run, the numbers of missing answers, the sentence about the second
  test, the sixth difference of the call and two entries in the table of the changes were added or
  corrected.
- The files of the rule in ARCI got fixes for wrong input and for texts at that time. The formula and
  the arithmetic did not change.

## What changed after the result

We had the result counted again twice, each time with a separate program, and all numbers were right.
But the page said too much in some places. No draw, no table and none of the planned numbers changed.
These things are new:

- Point 3 used to say that all versions had good and bad times in the same rounds. The planned test gave
  0.0490, just under its limit of 5%. But 10,000 shuffles are too few so close to the limit. With
  1,000,000 shuffles it is 0.0546. So this does not count as found, and the answer to point 3 is no. The
  page shows both numbers.
- The yes to point 1 now says for which launches it holds.
- The page says how much less 5 rounds in a row vary in these launches. It is 28%, and not about a tenth
  as this plan said. So the numbers for blocks look better than they should.
- The page shows the noise under tables 1 and 2, the lead for the real changes alone, which is much
  smaller at 3 points, and the launches 10 points away from the loss.
- The page says that most fails are answers without a tool, that we did not force a tool and the caller
  of the author does, that the numbers are no grade for the project, and what the change after the first
  trial run did.

# Plan: whole launches of another project

This plan was written before the first call to a model, on 28 December 2026. The programs next to it
were finished before the main run.

## The question

Does the case-history rule keep its promise on another project, also if whole launches go up or down
together? Table 7 cannot answer this, because its launches are made up case by case. So we record whole
launches ourselves.

## What is run

- **Project:** [miro-mcp-server](https://github.com/olgasafonova/miro-mcp-server) by Olga Safonova
  (MIT). It gives an agent 77 to 110 tools for a whiteboard. Its own cases ask for the right tool, and
  its grader compares the name of the tool.
- **Cases:** `evals/tool_selection.json` and `evals/confusion_pairs.json` at commit `1af8ae869`, the same
  ones for all versions. Four questions come twice and count once, so there are 107 cases. If a version
  has no right tool for a case, the case is left out for all versions of the run. Its third file, about
  arguments, is not used, because it needs the parameters of the tools.
- **Versions:** the names and texts of the tools at each commit, in the order of the source.
- **The call:** the same as in a caller that this author wrote for a sister project, mediawiki-mcp-server.
  One call for each case, tools without parameters, and the model has to pick a tool. Three things
  differ: "Miro" in place of "MediaWiki" in the instruction, the model, and up to 5 tries if the service
  fails.
- **Model:** `claude-haiku-5-5` with its default settings.
- **Pass:** the first tool that the model picks is the right one. All else is a fail, also a refusal and
  an answer that never came. We show how many never came.

| Change | Old | New | What changed |
|---|---|---|---|
| A | `3d33e09` | `d806f12` | all 77 texts, cut to about a third |
| B | `731acbb` | `9cabead` | "USE WHEN" and "NOT FOR" added to 6 weak tools |
| C | `7f5dc25` | `1aa8b05` | "USE WHEN" added to 30 tools |
| D | `813af75` | `7fccc56` | lines cut from 73 texts |

## Trial run

10 launches of `fc3baa8`, a version that is in none of these changes. We go on only if

1. at least 3% of its answers are wrong,
2. at least 8 cases are neither always right nor always wrong,
3. at most 1% of the answers never came, and
4. all calls together, with the trial run, cost at most $10.

If not, there is no main run, and the pages say so. Another project or model would need a new plan that
names this trial run.

## Main run

40 rounds. In each round every version has one launch, one after the other. The order is random in the
odd rounds, and each even round has the reverse order of the one before. So the versions see the same
good and bad times, and none is favoured by its place.

If the money allows it, versions are added before the start, in this order: `632370b`; `7b54c87` and
`3720970`; `7cf6bab` and `9933afe`; `3760590` and `26799f6`. Together with `7f5dc25`, that makes up to
four more changes. The last two groups have more tools than the others.

During the run nobody looks at passes and fails, only at missing answers and at the money. The recorder
stops if the first answer of a launch or more than 5% of them never come. An interrupted round is
recorded again as a whole, and its first part is kept aside. If the run ends early, only complete rounds
count.

## What is counted

The rule is ARCI's own module, unchanged, whatever comes out. All numbers are for at most 40 rounds.
Each pair of an older and a newer version is played as it was and swapped. The numbers are first averaged
over the settings of a pair and then over the pairs.

**Drawing.** A campaign draws from the recorded rounds in three ways:

- **Rounds:** 40 round numbers at random. Each one gives the launches of both versions from that round.
  This is closest to a real run, where both versions are launched right after each other.
- **Apart:** the two launches of a round come from different recorded rounds, as in tables 1 and 2.
- **Blocks:** 8 times 5 rounds in a row, both launches from the same round. This keeps some of the good
  and bad times that last for more than one round.

**Tables.**

1. **Right verdicts,** with the margin 2, 3, 4 and 10 points above the recorded loss (PASS is right) or
   below it (BLOCK is right). 100 campaigns for each setting, drawn as rounds and apart.
2. **Wrong verdicts,** with the margin at the recorded loss, so both verdicts are wrong. 400 campaigns for
   each row, drawn in all three ways. Only margins from 1 to 30 points are possible in ARCI, so pairs with
   a smaller loss are missing here.
3. **The real changes** on their own, with the loss and its 95% interval.
4. **In their real order,** all rows once, with margins of 5 and 10 points: how often a verdict came, and
   when. We do not call it right or wrong by the loss of the same rounds. As a separate look, rounds 1 to
   20 are played with at most 20 rounds and compared with the loss in rounds 21 to 40, and the other way
   round.
5. **Do launches go up and down as a whole?** The spread of the passes for each launch, compared with cases
   on their own, and three tests with 10,000 shuffles each and a limit of 5%:
   - as a whole: shuffle the answers of each case over the launches of a version, and compare the variance
     of the passes for each launch;
   - shared: shuffle the launches of each version, and compare the variance of the passes for each round;
   - lasting: shuffle the rounds, and compare how alike neighbouring rounds are.

The rule without waiting is shown as a control.

## How we will read it

**1. Is it safe?** This is the main point. The case-history rule passes it if its wrong PASS and its wrong
BLOCK in table 2 are each at most 2.5% on average, drawn as rounds and drawn apart. With fewer than 10 pairs
in the table, the point stays open. If blocks give more than 2.5%, or if good and bad times last, the pages
say that the rule does not hold for such times.

**2. Does it help?** It passes if, 2 points away from the loss, it gives the right verdict more often than the
standard rule, drawn as rounds, also if any one version is left out. This counts only if the standard rule
itself has at most 2.5% wrong verdicts of each kind. If it has more, it decides more often than it may, and
we show both numbers without a winner. If both rules have 99% or more, it is a tie.

**3. Did we test what we wanted?** If the first test in table 5 finds nothing, launches did not go up and down
as a whole here. Then the pages say that this question is still open, also if points 1 and 2 pass.

Single rows can be above 2.5% by chance. We show the highest ones, but they do not decide. All versions
come from one project, with the same cases and one model. So the pairs are not independent, and another
project could give other numbers.

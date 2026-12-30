# 0052: check-change rule with a random order: a limit that also holds when conditions change

Record by the orchestrator, 2026-12-30. It extends 0019 (`arci check-change`) in the way 0030 and 0049
did. The rule is **opt-in**. It is never the default under this record. The limit for wrong verdicts has a
proof, but no outside specialist has checked it yet. The first text of this record called the rule
experimental, because nobody had tried it on fresh launches. [One live test](#the-live-test) has done that
now, with one model and one project. It met all pass marks that we had fixed before.

## Why

Each wrong verdict of a rule in ARCI comes with a chance of at most 2.5%, but only under conditions. For
the two rules that a tester can choose for one margin, these conditions do not allow what a service with
bad minutes does:

- **The standard rule** needs each task to behave the same in every round, and no effect of the order.
- **The rule with case history** (record 0049) needs the loss to be on the same side of the margin in
  every round, in the order that the round really had. If a bad minute hits one of the two launches,
  many tasks fail at once in that launch alone. Then neither rule has a proven limit. Waiting makes a
  wrong verdict of the case-history rule rarer, but it is no guarantee, and record 0049 named this as an
  open point.

The option `--cluster round` of the standard rule allows tasks that fail together. It has a proven limit if
the rounds do not influence each other, the chances stay the same in every round and it does not matter
which version runs first. With a margin of 10 points, it needs 79 rounds for a PASS if nothing differs.

In ARCI, a hash of the rule has always decided which version runs first in a round. No rule has used it.
This one does, and it adds a real draw. If a draw decides which version gets the bad half, the bad half
helps and hurts each version equally often. What is left is the average of the loss in good conditions and
the loss in bad ones. The proof needs this average on the same side of the margin in every round, and tasks
that do not influence each other. Then it does not matter how bad the half was, how many tasks it hit or
whether somebody saw it.

Record 0051 mentioned an earlier formula with a similar limit that was not taken, because it needed many
more launches. This rule grew out of that one. The reason why its limit holds is the same. New are the
bets: they learn which results repeat, and which ones turn around with the order.

## What the replays show

[A program](../../bench/random_order/README.md) in the repository plays the three rules of ARCI on the
same campaigns, each with up to 40 rounds. It uses the modules of ARCI itself. All numbers of this
section are from [its tables](../../bench/random_order/TABLES.md). The real loss is known in all of
them.

**With steady launches, the rule with case history needs fewer of them.** This table shows how often the
right verdict came, and in brackets the launches on average:

| Launches | The margin is | Standard | Case history | Random order |
|---|---|---:|---:|---:|
| miro-mcp-server | 2 points away from the loss | 36.4% (65.8) | 85.3% (55.7) | 73.1% (62.9) |
| miro-mcp-server | 3 points away from the loss | 75.4% (42.5) | 98.9% (37.1) | 96.6% (43.9) |
| miro-mcp-server | 4 points away from the loss | 93.4% (24.9) | 100.0% (25.6) | 99.8% (32.9) |
| miro-mcp-server | 10 points away from the loss | 100.0% (5.2) | 100.0% (13.1) | 100.0% (16.9) |
| study of 21 changes | 2 points away from the loss | 47.2% (62.5) | 74.1% (56.6) | 62.0% (65.6) |
| study of 21 changes | 3 points away from the loss | 81.7% (43.7) | 94.5% (39.2) | 89.7% (48.9) |
| study of 21 changes | 4 points away from the loss | 95.9% (29.8) | 99.4% (28.4) | 97.6% (37.5) |
| study of 21 changes | 10 points away from the loss | 100.0% (8.3) | 100.0% (13.6) | 100.0% (17.5) |
| study of 21 changes | 5 points, nothing changed | 99.8% (17.3) | 99.9% (21.7) | 99.5% (28.0) |

The launches of miro-mcp-server are whole recorded rounds, in the order in which they ran. They hardly
go up and down together. The rule with case history was chosen with the answers of the study, so its
numbers may look too good there.

With the margin at exactly the real loss, both verdicts are wrong. On miro-mcp-server, the new rule said
PASS in 0.46% of the campaigns and BLOCK in 0.53% on average. The rule with case history had 1.34% and
1.41%, and the standard rule 0.29% and 0.58%.

**When the conditions change from launch to launch, the new rule has a limit that covers it, and the other
two rules of this table have none.** In made-up campaigns, good and bad moments make many tasks of a
launch easier or harder together. The margin is at the real loss in every round, so both verdicts are
wrong. This table has the highest share of one wrong verdict in a single setting, and how many of the
numbers are over 2.5%. Each number comes from a limited number of campaigns, so it can be a little over
the limit by chance:

| Rule | Highest | Over 2.5% | Of |
|---|---:|---:|---:|
| Standard | 49.93% | 57 | 84 |
| Case history | 4.03% | 19 | 84 |
| Random order | 1.83% | 0 | 84 |

**It still gives right verdicts then.** Here the good and bad moments are mild. In half of the campaigns
nothing had changed, so PASS was right. In the other half, the loss was twice the margin, so BLOCK was
right. This is the share of the right verdict, and in brackets are the rounds on average:

| Good and bad moments | Standard | Case history | Random order |
|---|---:|---:|---:|
| nothing moves | 82.8% (18.2) | 90.2% (20.5) | 88.5% (22.6) |
| the second launch of each round is harder | 82.9% (16.9) | 71.1% (25.3) | 84.3% (24.3) |
| good and bad stretches that last | 80.9% (18.2) | 82.2% (24.0) | 79.3% (26.1) |
| a new moment for each launch | 80.9% (16.4) | 55.0% (29.4) | 61.7% (30.4) |

Which of the last two rules is right more often depends on the kind of the moments. The many right
verdicts of the standard rule are no advantage here, because the table before shows how often it is wrong
with such moments. The bets of the new rule were tuned on campaigns like those of this last table, so its
numbers there may look too good.

**An example over all orders.** There are 40 tasks, and the margin is 5 points. The old version passes
all tasks and the new one all but two, so both verdicts are wrong. From round 2 on, 24 other tasks fail
in the first launch of each round. With 6 rounds, the rule with case history gives each wrong verdict in
1 of 32 orders, and the standard rule in half of them. The new rule gives none in any of the 64 orders.
With 12 rounds it says PASS in 67 of 4,096 orders and BLOCK in 64, so 1.6% each. [One
test](../../tests/unit/change/test_random_order_limits.py) counts this for the new rule and [another
one](../../tests/unit/change/test_case_history_limits.py) for the older two.

**So which rule is better depends on your launches.** If they are steady, the rule with case history costs
less. If you cannot rule out that one launch of a round has a bad moment, the new rule has a limit that
covers it, as long as the loss stays on the same side of the margin. If your tasks influence each other,
`--cluster round` is the option that allows it.

**The speed of the new rule comes from one condition: the tasks must not influence each other.** [A simple
known test](../../bench/random_order/KNOWN_TEST.md) uses the same draw, has the same limit and does not
need this condition. But it is slow. With recorded launches and a margin 2 to 4 points away from the loss,
it never had the right verdict in 40 rounds. The new rule had it in 62.0% to 99.8% of the campaigns. With
a margin 10 points away, the simple test had the right verdict in 53.3% of the campaigns on
miro-mcp-server and in 96.2% in the study of 21 changes, after 75.3 and 72.0 launches on average. The new
rule had it in all of them, after 16.9 and 17.5.

## The live test

[The test](../../bench/random_order/live/README.md) ran on 30 December 2026, after the rule was built and
before its first release. Its [plan](../../bench/random_order/live/PLAN.md) fixed all pass marks and was
public before the first call. There were 14,880 fresh answers of one model on one project. In part of the
launches, one setting made the tasks much easier, so good and bad moments were switched on purpose.

- **The real command:** four runs, and all four gave the right verdict.
- **Wrong verdicts:** 10 recorded campaigns were judged with 2,000 newly drawn orders each, with the
  margin at the loss. A wrong PASS came in 0.86% of them and a wrong BLOCK in 0.74%. The limit is 2.5% for
  each. The standard rule gave a wrong verdict in 35.64% of the same campaigns, both kinds together. Its
  limit does not cover conditions that change between the launches. The rule with case history had 1.82%
  and 1.88% over all campaigns, but in two of the five kinds of conditions both were above 2.5%, up to
  3.3%. Its limit does not cover such conditions either. The new rule had at most 1.6% in each kind.
- **Right verdicts:** with the margin 10 points away from the loss, the right one came in 75.92%, after
  23.4 rounds on average. The mark was at least 70%. The plan had expected 83.5%, and 80.0% to 86.9% in 99
  of 100 tests. So it decided less often than we had expected.

All marks were a yes. The plan said before the test what follows from that: the rule may lose the word
"experimental", it stays an option that somebody has to choose, and the default does not change. This
record follows it. The test cannot show the 2.5% itself. That rests on the proof. It also says nothing
about other models and projects, or about how often real services have such moments.

## What still goes wrong

- **An outage of both launches hides a loss.** If both launches of a round fail completely, this round
  shows no loss, whatever the order was. No rule in ARCI can see it. In the replays, the new version was
  worse by twice the margin, and an outage lasted for 20 rounds in a row, at a random time. On average
  over six made-up suites, a wrong PASS came in 24.9% of the campaigns with the new rule, in 55.5% with
  case history and in 34.3% with the standard rule. The advice stays: [let your tests report an outage as
  an error](../recipes/verdict.md#if-the-judge-can-break).
- **An outage of one launch hides half of a loss.** If one launch of a round fails completely, the round
  shows half of the real loss, on average over both orders. So a loss between one and two margins falls
  below the margin, and the limit for a wrong PASS does not hold. The limit for a wrong BLOCK still holds,
  because a round without any loss is below the margin. With 50 tasks, a real loss of 14 points and a
  margin of 10, a wrong PASS came in all of 10,000 campaigns if every task failed in the second launch of
  every round. With such an outage in 9 of 10 rounds it was 33.9%, in 8 of 10 it was 8.6%, and in 5 of 10
  it was 1.0%. The rest mostly ended without a verdict. In 1,000 campaigns like the first ones, the rule
  with case history gave a wrong PASS in 3.8%, and the standard rule in half of them. These runs are not in
  the repository. [The contract](../STATISTICS_RANDOM_ORDER.md#what-is-not-covered) has more of them.
- **A service that only one version uses.** If it is down, the same version is hit in both orders, and the
  draw does not help. An outage of the old version alone hides a loss of any size in its rounds, and one of
  the new version alone looks like a loss. With 50 tasks, a margin of 10 points and such an outage in about
  half of the rounds, a wrong PASS came in 66.0% of 10,000 campaigns with a real loss of 30 points. BLOCK
  came in 83.2% of 10,000 campaigns in which nothing else had changed. These runs are not in the
  repository.
- **Very small suites need more tasks, or more rounds if fewer than 40 are planned.** In made-up campaigns
  with 5 tasks and a margin of 20 points, the old version passed each task with a chance of 70% and the
  new one with 30%. That is a loss of twice the margin. With 40 rounds, the new rule said BLOCK in 88.7% of
  the campaigns when nothing moved. The rule with case history did so in 93.6%. With a harder second
  launch it was 77.4% against 86.0%, with stretches that last 74.7% against 85.2%, and with a new moment
  for each launch 64.8% against 74.5%. A good moment turned the 70% into 81% and a bad one into 56%, as in
  [table 3 of the replays](../../bench/random_order/TABLES.md). Neither rule gave a wrong verdict there.
  Each number comes from 2,000 campaigns in a run that is not in the repository, so it can be about 2
  points too high or too low by chance. We have no table that shows from how many tasks on this is over.
- **One lost result can cost much if only a few tasks vary,** see [lost pairs](#lost-pairs).
- **An unusual draw can give a PASS that looks absurd.** If the new version loses all of 48 tasks in every
  round and the same version runs first in the first 11 rounds, the rule says PASS. That is 0.1% of the
  draws, and [the contract](../STATISTICS_RANDOM_ORDER.md#how-close-the-rule-comes-to-the-limit) has the
  example.
- **Tasks that influence each other.** Bad moments from outside are allowed now, but the result of one
  task must not change the result of another one. If the first tasks use up a rate limit, the limit of
  2.5% has no proof.
- **A loss that crosses the margin during the campaign,** such as a slow drift of one version. Then
  there is no single right answer.
- **Another campaign after a look at the first one.** Each campaign has its own 2.5%.
- **A rule file that is used for a second comparison.** The 2.5% is a chance over the draws, and the file
  holds one draw. If its order is an unlucky one, the same wrong verdict can come each time.
- **Anything that reacts to the draw.** The order of all rounds is in `plan.json` from the start, and
  the command can see which version it runs.
- **Small margins need many rounds,** as with every rule.

[The statistical contract](../STATISTICS_RANDOM_ORDER.md#what-is-not-covered) has the full list with
examples.

We do not know how often one launch of a round is really much worse than the other. In the recorded
launches of miro-mcp-server we could hardly see any of it, and in the live test we made the bad moments
ourselves. So it is still open how often the new rule is worth its price.

## Compatibility

- The rule is selected only by `--rule random-order`. Without it, every command writes the same files
  and the same bytes as before. The texts that list the values of `--rule` have one more.
- It has its own formats: the rule file `arci-change/10`, the decision record `arci-change-decision/10`
  and the JSON report `arci-change-report/12`, or `arci-change-report/13` for a continued campaign.
- It lives in new modules: `src/arci/random_order_offers.py` (what a bet may pay, and the check),
  `src/arci/random_order_bets.py` (which bet is chosen), `src/arci/change_random_order.py` (rule file,
  looks, decision and text) and `src/arci/random_order_replay.py` (replay). `src/arci/history_rules.py`
  holds what the commands need to know about this rule and the one with case history. The module of the
  case-history rule does not change, because its proof is tied to the file.
- No frozen file changes. [The statistical contract](../STATISTICS_RANDOM_ORDER.md) and this record are
  new and get pinned only at a release. This record sets no version and authorizes no release.
- ARCI 3.15.0 and earlier refuse an `arci-change/10` rule and a campaign of this rule with exit 3.

## Decision

### Command and rule file

```text
arci check-change ... --rule random-order [--margin R] [--max-rounds K]
```

- `--margin R` as with the standard rule, default `1/10`.
- `--max-rounds K` from 6 to 40, default 40. At most 400 tasks.
- `arci-change/10` holds: `schema_version`, `suite_id`, `tasks`, `alpha` (`"1/20"`), `margin`,
  `order_seed`, `first_verdict_round` (`6`), `max_rounds`, `max_errored_pairs` (`ceil(N K / 100)`, other
  values are refused), `score`, `pass_at_least`, `cluster` (`"none"`) and `fixed_before_runs: true`.
  Unknown fields are refused.

### The draw

`order_seed` is new. It holds 64 lower-case hex digits, so 256 random bits from the operating system.
ARCI draws them when it builds the rule: after the launch that lists the tasks and before round 1. They
are a part of the digest of the rule, and the order of each round comes from that digest, with the same
formula as in every other campaign.

Without the seed, the digest would hold only the tasks, the margin and the number of rounds. Then the
same suite would have the same order in every campaign, for example in every pull request. A chance of
2.5% over draws means nothing if nobody draws again.

- Two campaigns with the same settings have different orders.
- `--plan-only` and the real run after it have different orders too, because each one builds its own
  rule. So the plan of one is not the plan of the other.
- A continued campaign, `arci verdict` and `arci change-report` take the order from the rule file.
- SHA-256 of a random seed stands in for coins. The contract says so.
- The check that PASS is possible at all plays two fixed orders. It must not refuse a drawn one, because
  then whoever tries again would pick the order.

### The rule

[The statistical contract](../STATISTICS_RANDOM_ORDER.md) defines what each bet may pay, with every
rounding, and has the full proof of the 2.5%. The module `src/arci/random_order_bets.py` defines which
bet is chosen. Whole numbers decide, never floating point.

**A check stands between choosing and paying.** Each bet is checked right before it is paid, and the
check works out all limits itself. A bet that the proof does not cover is never paid. Then the campaign
ends with ERROR. So a mistake in the choice can cost rounds, but not the limit.

**The first verdict stands.** After ERROR, BLOCK or PASS nothing is played any more.

**ERROR, BLOCK, PASS.** This is the order in which ARCI looks, as with the other rules. The program from
which the rule was taken over says PASS first if both sides reach 40 in the same round. The proof allows
either one: each verdict needs its own wealth at 40, and for a wrong verdict that alone has a chance of
at most 2.5%. The order only decides which of the two is said. Both can reach 40
in the same round. For example, if the new version loses all of 20 cases in every round, with the margin
3/20 and 10 rounds, 2 of the 1,024 possible draws do it. Then the output says so.

**No PASS or BLOCK before round 6.** A wealth can at most double in a round, and 2^5 is below 40.

### Lost pairs

A lost pair counts as the worst result for both verdicts. The cap on lost pairs is that of the other
rules.

**The one difference from the first program.** A review found that one lost pair could cost the right side
almost everything if only 1 to 7 tasks ever varied. There, nearly the whole bet said that no other task
changes, and a lost pair counts as a change. Now three eighths of the bet count all tasks, in every round.
The first program gave this part 1/4 in round 6 and half as much in each round after it, down to 1/256.
This changes only which bet is chosen. So the proof and the check of each bet stay as they are.

With 20 tasks, of which 3 vary, and the margin 1/20, one lost pair in a round without any other change
leaves 38% of the PASS wealth. With the first program that was about 1% from round 12 on.

**The weakness is smaller now, but it is not gone.** We played made-up campaigns with 12 tasks, the margin
1/20 and 40 rounds. 4 of the tasks passed with a chance of 50% in both versions, and the other 8 always
passed. No launch had a good or a bad moment. PASS is right here. Both programs played the same campaigns:

| Share of the bet that counts all tasks | Right verdict, nothing lost | Right verdict, one lost pair |
|---|---:|---:|
| as in the first program | 59.6% | 33% |
| three eighths | 58.0% | 42% |

There were 40,000 campaigns for each number in the first column of numbers and 10,000 for the second one,
in a run that is not in the repository. So the numbers can be about 0.5 points and 1 point too high or too
low by chance. One half would have given 44% after a lost pair, but only 57.3% without one.

### Plan check

Before round 1, ARCI plays three campaigns in the drawn order: one in which both versions always pass,
one with only losses and one with only gains. The plan prints the rounds in which they get PASS, BLOCK
and PASS. They are three examples and depend on the drawn order. They are not the earliest rounds that are
possible, because the bets learn from the results. With 20 tasks and the default margin, for example, a
new version that loses 10 tasks in every round got BLOCK earlier than one that loses all 20 in 56 of 200
draws, in a run that is not in the repository. But no PASS or BLOCK comes before round 6.

A plan is refused if a version that never differs could not get PASS within `K` rounds. This looks at
two fixed orders and not at the drawn one, see [the draw](#the-draw). So with a margin at the edge, PASS
can still be out of reach in the drawn order. With 5 tasks, a margin of 1/50 and 40 rounds, that was so in
126 of 1,000 draws, in a run that is not in the repository. The plan then says so and names what helps: a
larger margin, more tasks or more rounds. It is no refusal, because a refusal would let somebody draw
until the order fits.

### Refusals (exit 3)

Before any launch:

1. `--rule random-order` with `--floor`, `--critical`, `--critical-margin`, `--cluster round`,
   `--block-above`, `--pass-below`, `--example`, `--same` or a shared launch ledger. The message names
   every one of them that was given.
2. `--max-rounds` below 6 or above 40.
3. A margin that the standard rule refuses: one that is not a fraction in lowest terms between 0 and 1,
   or one that is too small for a PASS if no task ever differs. Such a small margin could not pass the plan
   check of this rule either, so the refusal comes before a launch is paid for.

After the launch that lists the tasks, and before round 1: more than 400 tasks, and the plan check. 400
is not a limit of the proof. The program was measured only up to there.

Allowed, with their usual meaning: `--plan-only`, `--provenance`, the budgets, `--pause-after` and
`--resume`, `--against` with its options, `--judge-check`, `--format`, `--timeout-seconds` and
`--out-dir`.

A budget of fewer than 13 launches is not refused. It gives no PASS or BLOCK, unless the campaign is
continued. The plan ends with a warning.

### Output and records

- Each look holds the round, whether the old version ran first, the errored pairs so far, both wealths
  (six digits) and the verdict.
- `plan.json` has `rule: "random-order"` and `margin`, and as before the order of all rounds.
  `arci change-report` checks each against the rule.
- The report has a column that says which version ran first in each round.
- `arci verdict` replays a rule file of this format to the same decision, apart from the seal and the
  paths. Result files do not say which version ran first. So the output adds that the verdict holds only
  if every round was run in the order that the rule file gives, and if ARCI drew the seed for this
  comparison alone.
- The conditions printed with a verdict are those of this rule. They say what may differ now and what is
  still not covered.
- The notice about a round with many errors says that lost results do not break the limit, but that
  their cause can.
- A campaign that was paused and continued gives the same rounds, wealths and verdict as one that was
  not.
- The warning about crashed runs prints only its counts, because a changed grade also changes later
  bets.
- The warning about launches in which far fewer tasks passed (record 0050) has other sentences with this
  rule. With a BLOCK, it names only launches that were bad for the new version alone, and it says that the
  limit still holds if a bad moment can hit the old version in the same way. With PASS and INCONCLUSIVE, it
  says that the rule allows one worse launch in a round, as long as the loss stays on the same side of the
  margin. In all three cases it adds that the draw does not help if bad moments can hit only one version.
  If both launches of a round were bad, it says the same as with the other rules.
- With PASS and INCONCLUSIVE, that warning also counts the rounds in which no task passed in one launch and
  enough tasks passed in the other one. Then it says that such a round shows about half of a real loss, if
  the outage can hit either version. Enough means 10 tasks, or half of them in a suite of fewer than 20.
  To ask for half of the tasks in every suite would be too much. In one run, the old version passed 20 of 50
  tasks and the new one 13 of them, the margin was 10 points, and the second launch of every round failed
  completely. A wrong PASS came in 996 of 1,000 campaigns, and 888 of these would have had no warning. As
  10 passed tasks are enough, all 996 have one. This run is not in the repository. The price is that the
  note comes a little more often by chance. If independent tasks all pass with the same chance and nothing
  is down, it comes in fewer than 2% of the campaigns with 40 rounds and more than 20 tasks.
- `arci plan change --pilot` refuses a campaign of this format.
- The GitHub Action passes `rule: random-order` through.

## Acceptance items

1. Without `--rule random-order`, every file and every line of output stays the same. The existing
   golden files and tests pass. Only tests that pin the list of allowed `--rule` values may change.
2. After each round of every campaign, both balances are equal to those of the independent program from
   which the rule was taken over, with the one change [above](#lost-pairs), bit for bit.
3. The payments equal those of a second program in exact fractions, written from the definitions.
4. For random legal bets and for bets of real campaigns, the exact mean payment over both orders is at
   most the stake for every simple law with a false claim, also if an opponent loses pairs after seeing
   the results.
5. A bet that the check does not allow is refused, and nothing is paid. No campaign of the tests is
   refused.
6. Counted over all orders, campaigns with a bad first launch and the margin at the loss give each wrong
   verdict in at most 2.5%.
7. The order is that of the rule file everywhere: in the campaign, after a pause, in `arci verdict` and
   in the report. Two campaigns with the same settings draw different seeds.
8. An errored pair counts as the worst pair for each side. Order: ERROR, BLOCK, PASS.
9. Replay, predecessor checks, the report and a paused campaign work as above. A changed rule, seed,
   digest, order, result or history is refused.
10. Every refusal exits with 3 and names the options or the limit.
11. The tables of the replays come from a program in the repository that plays the module of ARCI.

If item 2, 3, 4 or 6 fails, the rule is not released.

## Not in this record

- **A live test with other models, other projects or conditions that change by themselves.** Each one
  needs a plan of its own, with fixed pass marks before the first call.
- **A proof that a computer checks,** as for the rule with case history.
- **A rule that sees an outage,** of one launch or of both. The order alone cannot show one.
- A default, a floor, critical tasks or round clustering with this rule.
- Projection in `arci plan change`.
- More than 400 tasks.
- A version number, a release or any change to `FROZEN.sha256`.

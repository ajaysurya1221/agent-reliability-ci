# 0054: check-change rule that draws single tasks: fewer runs for a verdict about the average

Record by the orchestrator, 2026-12-31. It extends 0019 (`arci check-change`) in the way 0030, 0049 and
0052 did. The rule is **opt-in**. It is never the default under this record. The limit for wrong verdicts
has a proof, but no outside specialist has checked it yet, and there was no live test with fresh answers of
a model.

In texts about ARCI, the rule is called Random Case Draw. The option is `--rule random-cases`. A case is one
task of the list. This record says "task", like the output of the program. A **pair** is one task, run once
with the old and once with the new version.

## Why

Every rule of `arci check-change` so far runs the whole suite in every round. That has two costs:

- **Many runs tell nothing.** A task that always passes with both versions gives the same result in every
  round. In a suite with 200 tasks, one more round costs 400 runs, also if ten of the tasks decide the
  question.
- **The rules can stop only at the end of a round.** With a large suite, the first round alone can hold much
  more evidence than the verdict needs.

This rule draws one task at a time and looks after each pair. It draws the tasks more often that can tell it
more, and it corrects each payment for the chance of the draw. So all tasks have the same weight in the
verdict, however often they were drawn. A coin decides which version runs first, as in record 0052.

The number of pairs depends on the margin and on how much the tasks vary. It hardly depends on the number of
tasks. So the rule should save most in large suites.

**It also has a limit with fewer conditions.** The conditions of record 0052 are that the tasks do not
influence each other and that the loss stays on the same side of the margin in every round. This rule needs
neither. Only two runs belong to a pair, the chances may change from pair to pair in any way, and the verdict
is about the mean loss over the pairs of the campaign. What it needs instead is that a task can run alone,
and that pairs which run at the same time do not influence each other.

This rule does not replace the random-order rule. That one runs every task in every round, so it shows
what happened to each task, and it works with a command that can run only the whole suite.

## What the replays show

[A program](../../bench/random_cases/README.md) in the repository plays this rule on the settings on which
the three older rules were played before. It uses the modules of ARCI itself. All numbers of this section
are from [its tables](../../bench/random_cases/TABLES.md). The real loss is known in all of them. Each rule
may run each task at most 40 times with each version, on average over the tasks.

**With recorded answers,** this table shows how often the right verdict came. In brackets is the cost on
average, counted in runs of the whole suite. The new rule had one old result for each task, from the first
run:

| Answers | The margin is | Standard | Case history | Random order | Random cases |
|---|---|---:|---:|---:|---:|
| miro-mcp-server | 2 points away from the loss | 36.4% (65.8) | 85.3% (55.7) | 73.1% (62.9) | {{NUMBER: right share and launches, miro, 2 points away, Random cases}} |
| miro-mcp-server | 3 points away from the loss | 75.4% (42.5) | 98.9% (37.1) | 96.6% (43.9) | {{NUMBER: right share and launches, miro, 3 points away, Random cases}} |
| miro-mcp-server | 4 points away from the loss | 93.4% (24.9) | 100.0% (25.6) | 99.8% (32.9) | {{NUMBER: right share and launches, miro, 4 points away, Random cases}} |
| miro-mcp-server | 10 points away from the loss | 100.0% (5.2) | 100.0% (13.1) | 100.0% (16.9) | {{NUMBER: right share and launches, miro, 10 points away, Random cases}} |
| study of 21 changes | 2 points away from the loss | 47.2% (62.5) | 74.1% (56.6) | 62.0% (65.6) | {{NUMBER: right share and launches, decafclaw, 2 points away, Random cases}} |
| study of 21 changes | 3 points away from the loss | 81.7% (43.7) | 94.5% (39.2) | 89.7% (48.9) | {{NUMBER: right share and launches, decafclaw, 3 points away, Random cases}} |
| study of 21 changes | 4 points away from the loss | 95.9% (29.8) | 99.4% (28.4) | 97.6% (37.5) | {{NUMBER: right share and launches, decafclaw, 4 points away, Random cases}} |
| study of 21 changes | 10 points away from the loss | 100.0% (8.3) | 100.0% (13.6) | 100.0% (17.5) | {{NUMBER: right share and launches, decafclaw, 10 points away, Random cases}} |
| study of 21 changes | 5 points, nothing changed | 99.8% (17.3) | 99.9% (21.7) | 99.5% (28.0) | {{NUMBER: right share and launches, decafclaw, nothing changed, Random cases}} |

The answers were recorded in runs of the whole suite. They do not show what changes if a task runs alone.
The rule with case history was chosen with the answers of the study, so its numbers may look too good there.

**With the margin at exactly the real loss,** both verdicts are wrong. On miro-mcp-server, the new rule said
PASS in {{NUMBER: wrong PASS, mean, miro-margin, Random cases}} of the campaigns and BLOCK in {{NUMBER: wrong BLOCK, mean, miro-margin, Random cases}} on average. In all 12,600 made-up campaigns of this kind, with
and without good and bad moments, it said PASS in 1.93% and BLOCK in 1.71%. The highest share of one wrong verdict in a single setting was {{NUMBER: highest wrong share of a single setting, made-up margin table, Random cases}}. With so few campaigns for each setting, a number over 2.5% can come by chance. If the bad
stretches were long and strong, the rule often took them for an outage and ended in ERROR.

**Good and bad moments** move all tasks of a launch with the older rules, and one run with the new one. So
these numbers do not compare the rules on equal terms. In half of the campaigns nothing had changed, so PASS
was right. In the other half, the loss was twice the margin, so BLOCK was right. This is the share of the
right verdict:

| Good and bad moments | Standard | Case history | Random order | Random cases |
|---|---:|---:|---:|---:|
| nothing moves | 82.8% | 90.2% | 88.5% | {{NUMBER: right share, made-up, nothing moves, Random cases}} |
| the second launch of each round is harder | 82.9% | 71.1% | 84.3% | {{NUMBER: right share, made-up, second launch harder, Random cases}} |
| good and bad stretches that last | 80.9% | 82.2% | 79.3% | {{NUMBER: right share, made-up, stretches that last, Random cases}} |
| a new moment for each launch | 80.9% | 55.0% | 61.7% | {{NUMBER: right share, made-up, new moment for each launch, Random cases}} |

**Where it saves runs, and where it does not.** In {{NUMBER: how many of the 12 lines with 50 tasks need fewer runs with Random cases than with the cheapest older rule}} of 12 lines with 50 tasks, the new rule needed fewer runs than the cheapest of the older rules. In all 24 lines of table 4, it needed between {{NUMBER: smallest value of the last column of table 4, both parts, with the name of its line}} and {{NUMBER: largest value of the last column of table 4, both parts, with the name of its line}} for each run of the cheapest older rule.

**Outages.** If a service that both versions use goes down completely and stays down, a real loss of twice
the margin got a PASS in {{NUMBER: PASS share, outages, nothing works any more, loses twice the margin, Random cases}} of the campaigns. If 40% of the right answers still came, it was {{NUMBER: PASS share, outages, 40% of the right answers still come, loses twice the margin, Random cases}}. If nothing worked any more in one run of
each pair, it was {{NUMBER: PASS share, outages, nothing works any more in one run of each pair, loses twice the margin, Random cases}}.

## What still goes wrong

- **A single broken task can stay hidden.** Many tasks may never be drawn. A PASS is about the average. The
  output says how many tasks were compared, and with a PASS it points to the standard rule.
- **An outage of both versions hides a loss.** The rule looks for it and stops, but if about half of the
  right answers still come, it often sees nothing.
- **An outage of one run of each pair hides half of a loss.** So a loss between one and two margins can get
  PASS. The rule does not look for this.
- **A service that only one version uses.** If it is down for the old version, a loss of any size can get
  PASS. If it is down for the new version, BLOCK can come although nothing else got worse.
- **A task that behaves differently alone.** If it needs another task before it, it fails alone with both
  versions, and a loss there does not show. The output names tasks that the old version had passed before and
  that always failed in the pairs.
- **Many starts.** Each pair starts the command twice. With a command that needs a minute to get ready, the
  campaign can take longer than with whole launches, also if it needs fewer runs. `--pairs-at-once` helps.
- **A loss close to the margin.** The campaign can use all pairs and end without a verdict.
- **Small margins.** If many results vary, the number of pairs grows about like one divided by the square of
  the margin. If they hardly vary, it grows about like one divided by the margin.
- **Whoever stops a campaign at a bad moment and starts a new one** picks the draw, and the 2.5% is gone.
  ARCI cannot see that.
- **Another campaign after a look at the first one.** Each campaign has its own 2.5%.

[The statistical contract](../STATISTICS_RANDOM_CASES.md#what-is-not-covered) has the full list.

We do not know how well tasks of real suites run alone, and how often real services have bad moments. So it is
still open for which projects this rule is worth it.

## Compatibility

- The rule is selected only by `--rule random-cases`. Without it, every command writes the same files and
  the same bytes as before. The texts that list the values of `--rule` have one more, and the help of
  `arci check-change` has three more options.
- It has its own formats: the rule file `arci-change/11`, the decision record `arci-change-decision/11` and
  the JSON report `arci-change-report/14`. The campaign folder has `pairs/` and `pairs.jsonl` instead of
  the folders of rounds.
- It lives in new modules: `src/arci/case_accounts.py` (the draw and the payments, everything that the
  proof needs), `src/arci/case_bets.py` (which bets are proposed), `src/arci/case_numbers.py` (exponential
  and logarithm), `src/arci/change_random_cases.py` (rule file, course and decision),
  `src/arci/case_launches.py` (runs the pairs), `src/arci/case_log.py` (results and log),
  `src/arci/case_campaign.py` (the campaign), `src/arci/case_replay.py` (loads the rule file),
  `src/arci/case_report.py` (the report), `src/arci/case_text.py` (the words) and the pytest plugin
  `src/arci/pytest_plugin/arci_change_case.py`.
- **The older rules stay untouched.** The Lean proofs of the case-history rule and the random-order rule are
  tied to the files of these rules. So the bets of this rule have code of their own.
- No frozen file changes. [The statistical contract](../STATISTICS_RANDOM_CASES.md) and this record are new
  and get pinned only at a release. This record sets no version and authorizes no release.
- ARCI 3.16.0 and earlier refuse an `arci-change/11` rule and a campaign of this rule with exit 3.

## Decision

### Command and rule file

```text
arci check-change ... --rule random-cases [--margin R] [--max-pairs K] [--pairs-at-once N] [--old-results FILE ...]
```

- `--margin R` as with the standard rule, default `1/10`.
- `--max-pairs K` from 1 to 20,000. The default is 100 divided by the margin, but at least 500 and at most
  20,000. It grows with a smaller margin, because such a margin needs more pairs.
- `--pairs-at-once N` from 1 to 64, default 1.
- `--old-results FILE ...` takes earlier results of the old version, in the same format.
- `arci-change/11` holds: `schema_version`, `suite_id`, `tasks` (sorted, at most 5,000), `alpha` (`"1/20"`),
  `margin`, `draw_seed`, `max_pairs`, `pairs_at_once`, `max_errored_pairs` (1% of `max_pairs`, rounded up,
  other values are refused), `old_passes` and `old_runs` (one number for each task), `cluster` (`"none"`)
  and `fixed_before_runs: true`. Unknown fields are refused.

### The draw

`draw_seed` holds 64 lower-case hex digits, so 256 random bits from the operating system. ARCI draws them
after the first run and before the first pair. The digest of the rule contains them, and every draw and every
coin comes from that digest. The reasons are those of record 0052: without a seed, the same suite would have
the same draws in every campaign, and a chance of 2.5% over draws means nothing if nobody draws again. There
is no option to set the seed.

### The stakes stay fixed

Each side has three accounts with one stake each, and the stakes and weights stay the same for the whole
campaign. A rule that raises its stake when it learns something would be quicker. But the proof needs a fixed
stake. The verdict is about the mean loss over the campaign, and the loss may change. With one fixed stake,
the mean of the bounds of all pairs is the bound of the mean loss. If the stake can change from pair to pair,
this step fails. The contract has [an example with two
pairs](../STATISTICS_RANDOM_CASES.md#step-3-a-wrong-verdict-means-that-m-is-at-least-40): the mean loss is
exactly the margin, and the balance still grows on average.

**Only the choice of the tasks adapts.** The proof allows any choice there, because the chance of a task drops
out of the payment.

### Whole numbers where the proof needs them

`case_accounts.py` draws the tasks and pays the bets. It uses only whole numbers, and it cuts every payment
down. It forms all sums itself and refuses tickets that are not positive. So everything that the limit
depends on is in this one file, and every computer gets the same balances.

`case_bets.py` proposes which tasks to draw. It uses floating-point numbers, because it needs exponentials and
logarithms and must be quick. A mistake there can cost strength, so more pairs, but never the limit.

**The tickets depend only on the rule file without its seed, and on the results in the order of the pair
numbers.** If they could depend on the seed, the choice of the chances would know the draw, and the proof
would not hold. If they could depend on which run ended first, the report could not play them again.

**Its floats have fixed bits.** `arci change-report` chooses all tickets again, often on another computer, and
each one must be the same. The functions `exp` and `log` of the operating system can differ in the last digit
from computer to computer. So `case_numbers.py` has its own small versions. They use only operations whose
result the standard IEEE 754 fixes. ARCI checks before the campaign that the computer rounds like that.

### Plan check

Before the first pair, ARCI plays campaigns to fill the plan: one in which both versions always give the
usual result, one in which the new version always fails, and some in which the tasks vary as the old results
suggest.

**All of them use a fixed digest and never the drawn seed.** If the plan showed what the drawn seed does,
somebody could look at it and draw again until the plan looks good. Then nobody could say any more that the
draw was not picked.

So the plan is a forecast and no guarantee. It is refused if a version that never differs could not get PASS
within `K` pairs. If the forecast with varying tasks would take too long to compute, it is left out.

### Groups of pairs

- **The first group is a single pair.** So a wrong command shows after two launches, and not after a whole
  group with up to 128 of them. The campaign ends if this pair is lost.
- Then up to `N` pairs run at the same time. All tickets of a group are chosen before it starts, and ARCI
  looks at the balances when the whole group is done.
- The two runs of a pair never overlap, and a task that is drawn twice in a group does not run twice at the
  same time. Otherwise two runs could write to the same files of that task.
- The pairs are paid in the order of their numbers, not in the order in which they end.

### How the command learns the task

The name of the task comes in the environment variable `ARCI_CHANGE_CASE`. There is no placeholder `{case}`
next to `{out}`. Names of tasks come from result files. They can hold quotes, `$` and backticks, for example
in the parameters of a pytest test. In a command like `sh -c '... {case}'`, the shell would read them as
commands. In a variable, a name stays text.

With pytest, a small plugin picks the test, so the tests need no change. ARCI passes it in `PYTEST_PLUGINS`
and `PYTHONPATH`. The plugin takes these parts out again before the tests run, because an agent under test may
start pytest itself.

### Set-up check and first run

Before anything else, ARCI asks both commands for a task that does not exist. If a command ignores the
variable, it would run the whole suite in each pair. That would be expensive, and every result would be
wrong. The check finds this with one launch of each version, and it stops them after 5 minutes at the latest.
With ARCI's pytest plugin, each command also writes a list of its tests, and ARCI compares these lists with
the first run. So a first run that stopped early, for example with `-x`, is refused as well.

The first run gives the list of tasks and one old result for each. Its results do not count for the verdict.
It has all tasks, so it may take 24 times `--timeout-seconds`, which is the limit for one task in the pairs.

### Lost pairs

**A single failed launch makes a lost pair and does not end the campaign.** With the older rules it ends the
campaign, and mostly there are a few dozen launches. Here there can be hundreds or thousands. If each of them
could end the campaign, a rare timeout would make long campaigns impossible.

A lost pair counts as the worst result for both sides, and nothing is repeated. So a lost pair can cost a
verdict but never help one, whatever the reason was. The campaign ends in ERROR if the first pair is lost, if
three in a row are lost or if more than 1% of `K` are lost.

Two faults end the campaign at once, because they show that the results cannot be trusted: a run with results
of other tasks, and a JUnit file that is a copy of an earlier one.

### Outages

If a service is down and the tests write fails, both versions fail alike. That looks like two versions that
never differ, and so it speaks for PASS. The older rules only warn. Here the number of pairs is small enough
that a short outage can decide the campaign. So the rule keeps a suspicion, as [the
contract](../STATISTICS_RANDOM_CASES.md#outages) defines it. When it is high, a PASS waits. When it is very
high, the campaign ends in ERROR.

**The check can only take a verdict away.** So it needs no part in the proof, and its numbers can be chosen
for use alone. It is no promise that an outage is found.

### ERROR, BLOCK, PASS

This is the order in which ARCI looks after each group, as with the other rules. The proof allows either
order of BLOCK and PASS, because each verdict has its own limit. If both sides reach 40 at the same time, the
careful answer comes.

### Progress lines

A long campaign prints a line about every five minutes: the number of pairs, the time and the number of lost
pairs. **It says nothing about the results.** The 2.5% is a chance over the draws of a campaign that runs to
its end. Somebody who sees that it goes badly, stops it and starts again takes the best of several draws. The
line must not invite that.

### Refusals (exit 3)

Before any launch:

1. `--rule random-cases` with `--against`, `--max-rounds`, `--max-launches`, `--max-cost-usd`,
   `--pause-after`, `--floor`, `--critical`, `--critical-margin`, `--cluster round`, `--block-above`,
   `--pass-below`, `--example`, `--same`, `--ledger` or `--campaign-id`. The message names every one of them
   that was given.
2. The formats `promptfoo` and `claude-plugin-eval`.
3. `--max-pairs`, `--pairs-at-once` or `--old-results` with any other rule, and values outside their limits.
4. A margin that is not a fraction in lowest terms between 0 and 1.

After the set-up check or the first run, and before the first pair:

1. A command that runs tasks although ARCI asked for one that does not exist.
2. More than 5,000 tasks, or a task name that does not fit into an environment variable.
3. More than 1 in 10 tasks without a pass or a fail, or no task with a pass.
4. With ARCI's pytest plugin, a task that one of the two commands cannot run alone, or a test without a result
   in the first run.
5. With JUnit files, a command that writes no result file in the set-up check although the other one does.
6. Old results without any task of the suite.
7. A plan that cannot give PASS to a version that never differs.

`--resume`, `arci verdict` and `arci plan change --pilot` refuse a campaign or a rule file of this rule.

### Output and records

- `pairs.jsonl` has one line for each pair: the task, the order, and for each launch the exit code, whether
  the time limit ended it, the SHA-256 of the result file and the result.
- There is one sealed `decision.json` for the whole campaign, not one for each look.
- `arci change-report` plays the campaign again from the result files. It works out every draw and every
  payment again, and it compares the log and the decision. So it needs the result files of all pairs.
- The output gives a rough estimate of the loss. Each result is divided by the chance of its task, so that all
  tasks have the same weight. The estimate has no error limit, and the output says that it can be several
  points off.
- The counts of single tasks are printed with a warning that they are no pass rates.
- The conditions printed with a verdict are those of this rule.
- The warnings about crashed runs, about launches in which far fewer tasks passed and about tasks that got
  worse on their own need whole launches or the same number of runs for each task. This rule does not print
  them.

## Acceptance items

1. Without `--rule random-cases`, every file and every line of output stays the same. The existing golden
   files and tests pass. Only tests that pin the list of allowed `--rule` values may change.
2. The payments and draws equal those of the contract, also in its worked examples.
3. For random tickets and random laws, the exact mean payment of a pair is at most the bound of the proof.
   This also holds for whole small campaigns in which the laws follow from earlier results.
4. Tickets, stakes and margins that the proof does not cover are refused, and nothing is paid.
5. The tickets never depend on the seed or on the order in which runs end. They are the same, bit for bit, on
   every computer in the tests of the repository.
6. With the margin at the loss, each wrong verdict stays rare in made-up campaigns, one pair at a time and in
   groups.
7. Order: ERROR, BLOCK, PASS. A lost pair counts as the worst pair for each side. The first pair, three in a
   row and too many in all end the campaign.
8. A campaign with pytest works without a change to the tests, also for test names with spaces, brackets, `::`
   and letters outside ASCII. A command that drops the plugin is found before the first run.
9. The report gives the same verdict. A changed rule, seed, result file, log line, decision or number of
   pairs is refused.
10. Every refusal exits with 3 and names the options or the limit.
11. The tables of the replays come from a program in the repository that plays the module of ARCI.

If item 2, 3, 4 or 5 fails, the rule is not released.

## Not in this record

- **A live test with fresh answers of a model.** It needs a plan of its own, with fixed pass marks before the
  first call.
- **A proof that a computer checks,** as for the rules of records 0049 and 0052.
- Pausing and continuing a campaign (`--pause-after`, `--resume`), and `--against`.
- The GitHub Action.
- Projection in `arci plan change`.
- A floor or critical tasks with this rule. Both ask about more than the average.
- **A rule that sees an outage of one run in each pair,** or of a service that only one version uses.
- A default, a version number, a release or any change to `FROZEN.sha256`.

# A live test of the random-order rule

`arci check-change` compares an old and a new version of an agent in rounds. A round has one launch of
each version, and a launch is one run of all test cases. The margin is the loss that you allow. PASS says
that the real loss is smaller, and BLOCK says that it is larger. With `--rule random-order` (Random Launch
Order), a random draw decides in each round which version runs first, and the rule uses that draw. By [its
proof](../../../docs/STATISTICS_RANDOM_ORDER.md), a wrong PASS and a wrong BLOCK then each stay at 2.5% at
most, even if one launch of a round has a bad moment. The proof has two main conditions: the tasks must
not influence each other, and the real loss has to stay on the same side of the margin in good and in bad
moments.

**The question of this test:** does the rule stay below this limit, and does it still decide often enough,
if a real model gives fresh answers and we change the conditions between the launches on purpose?

**The answer: yes.** On 30 December 2026, we tested the rule with 14,880 fresh answers of a real model:
2,880 in four runs of the real command, and 12,000 in 10 recorded campaigns. [The plan](PLAN.md) fixed the
cases, the conditions and the pass marks before the first call, and all marks were a yes. By the plan,
this means: the rule may lose the word "experimental". It stays an option that somebody has to choose, and
the default does not change.

[The report](result/REPORT.md) has every number. The test had one model (`claude-haiku-5-5`) and one
project (miro-mcp-server), and it cost $4.51. No answer was lost.

## What came out

**The real command.** Four runs of `arci check-change --rule random-order` went from start to end. For
each one, the plan named the right verdict before. "Better" and "worse" are real changes. Their right
verdicts come from older launches, in which the new version passed 12.0 points more and 28.2 points less.
The other two compare a version with itself, and `with-fails` has 5 made-up cases that only the new
version fails.

| Run | Right verdict | Verdict | Rounds |
|---|---|---|---:|
| better | PASS | PASS | 8 |
| worse | BLOCK | BLOCK | 7 |
| no-change | PASS | PASS | 21 |
| with-fails | BLOCK | BLOCK | 18 |

**The tracks.** A track is a recorded campaign of 40 rounds in which both sides are the same version. We
switched the conditions with one setting of the API. In an easy launch, the model must pick a tool. In a
hard one, it may answer without a tool, and then fewer cases pass. To the 15 real cases of a track we
added one or three made-up ones, which always pass with the old version and always fail with the new one.
On average over both orders, the real cases lose nothing, so we know the loss exactly.

There were 10 tracks, and we judged each one with 2,000 newly drawn orders. That gives 20,000 campaigns.
We also judged each track with three margins. With the margin exactly at the loss, both verdicts are
wrong. In the other two readings, the margin is 10 points away from the loss, and one verdict is right. In
brackets is the range in which we expected 99 of 100 such tests to end:

| What is counted | Limit | Forecast | Found |
|---|---|---:|---:|
| wrong PASS, margin at the loss | at most 2.5% | 0.79% (0.62% to 0.99%) | 0.86% |
| wrong BLOCK, margin at the loss | at most 2.5% | 0.70% (0.57% to 0.86%) | 0.74% |
| wrong verdicts, other two readings | at most 0.5% | 0.09% (0.05% to 0.15%) | 0.08% |
| control: the standard rule is wrong | at least 10% | 34.64% (32.19% to 37.04%) | 35.64% |
| right verdicts, other two readings | at least 70% | 83.51% (80.03% to 86.94%) | 75.92% |
| rounds on average, other two readings | at most 28 | 22.6 (21.4 to 23.7) | 23.4 |

The control shows that the conditions were hard enough. Its 35.64% counts both wrong verdicts together.
The limit of the standard rule does not cover conditions that change between the launches, so this is no
fault in that rule.

The rule with case history gave a wrong PASS in 1.82% and a wrong BLOCK in 1.88%. That is below 2.5% only
on average over all tracks. In two of the five kinds of conditions both were above it: 3.3% and 3.0% if
the second launch of every round was hard, and 3.2% and 2.8% if the hard launch changed its place after
round 20. With stretches, a wrong BLOCK came in about 2.5%, so right at the limit. Its limit does not
cover such conditions either. The random-order rule had at most 1.6% in each kind.

Two more checks were a yes. In each run and in each track, the launches ran in the drawn order, one after
the other. Up to 4 tracks ran at the same time. And ARCI's replay (`arci verdict`) agreed with the module
of the rule about the 4 runs and the 10 tracks.

## What was lower than forecast

**The right verdict came in 75.92% of the campaigns, and we had expected 83.51%.** That is above the mark
of 70%, but below the range that we had expected. Nearly all other campaigns had no verdict after 40
rounds. The shortfall is not the same in all conditions. This table has the right verdicts of the
random-order rule:

| Conditions | Which launches are hard | Forecast | Found |
|---|---|---:|---:|
| same | all launches | 99.9% | 100.0% |
| second | the second launch of every round | 98.0% | 86.3% |
| turns | the second launch in rounds 1 to 20, and the first one in rounds 21 to 40 | 56.8% | 44.9% |
| stretches | each launch is like the one before it, with a chance of 9 in 10 | 97.0% | 93.6% |
| by chance | a coin for each launch | 65.7% | 54.7% |

### Why it was lower

*We looked for the reason after we knew the result. So this part is an explanation and not a part of the
test. It changed no number and no mark.*

- **Some cases passed more or less often than in the older launches.** The forecast was made from those.
  This explains about half of the gap. One case in one track matters most: `board-share-1` in T02. It
  passed 7 of 10 hard launches in the older trial runs, and 73 of 77 hard launches in this test.
- **There, it met a weak spot of the rule.** As long as only 1 to 7 cases have changed, the rule takes its
  bets from a small table, and that table does not know that the second launch is harder. In T02 this went
  on for many rounds, because the case hardly ever failed. So the right PASS came in 48% of the campaigns
  of this track, and the forecast had said 95%. Without the small table, the right verdict would come
  about 2 points more often over all tracks, but less often in T04. The error limit holds with and without
  it. We did not change the rule after the test, because that would be a new rule that needs its own test.
- **The rest of the gap fits chance.**
- **Our range was too narrow.** It took 20 older launches as if they showed exactly how often each case
  passes. By a rough estimate that we made afterwards, 75% to 91% would have been honest.

### How many cases passed

In these launches, 91.5% of the cases passed in easy launches and 57.8% in hard ones. The plan gives 92%
and 60% for the older trial runs. Both pairs of numbers count a case twice if two tracks use it. If each
of the 106 cases counts once, it was 91.0% and 60.6% in the older runs.

## What the test does not show

- **Other models and projects.** The test had one of each.
- **How often conditions change in practice, and how much.** We switched them ourselves, with one setting
  of the API. In easy launches the model must pick a tool, and in hard ones it may answer without one.
- **Real losses in the tracks.** There, both sides are the same version, and the loss is planted and
  always the same. The two runs with real changes had large differences.
- **What lost answers do,** because none was lost.
- **What happens if tasks influence each other,** or if an outage hits both versions. The rule does not
  cover that.
- **Much about two of the three kinds of bets.** Nearly all bets were the plain kind that counts wins.
  Bets on a forecast were rare, and bets that allow misses did not come up. [The
  contract](../../../docs/STATISTICS_RANDOM_ORDER.md#what-a-bet-may-pay) explains the kinds.
- **That the rule is as good as it can be.** A rule that is wrong two or three times as often could also
  have passed, and the plan says so.
- **The 2.5% itself.** That rests on [the proof](../../../docs/STATISTICS_RANDOM_ORDER.md), and no outside
  specialist has checked it yet. The rule is a new combination of known parts.

## How it was checked

- **The plan came first.** It was public in pull request #156, commit `1eea89d2`, before the first call.
  The sha256 of `plan.json` is `8adfbcac496ebc439631b40deb1afde46c18277bd592896d93fbbd570aa51bf9`.
- **One thing changed between the draw and the first call:** a unit test was corrected for Python 3.14.
  This was a part of #156. The plan, the drawn orders and the programs did not change.
- **A second program counted again.** It does not use ARCI's code. For the 4 runs and the 10 tracks it got
  the same verdicts and the same wealths, which are the scores behind the verdicts. It also got the same
  marks. It took only the choice of the bets from ARCI's module, because the contract names that module as
  the definition. This program is not in the repository.
- **What changed in ARCI after the test:** the version number, and the texts about this rule. They no
  longer say "experimental" or "not recommended yet". No formula, constant or verdict changed.

## Make the report again

The report says yes only with the programs of the commit with the plan. It compares 126 files with the
plan. Release 3.16.0 changed three of them: one has the version number, and two have texts about this
rule. So on this release or on `main` the report says "not valid", and that is intended. Take the commit
of the plan, and copy the result over the one there. All commands on this page start in the main folder of
the repository:

```bash
git worktree add ../arci-plan 1eea89d2
cp -r bench/random_order/live/result/. ../arci-plan/bench/random_order/live/result/
cd ../arci-plan
PYTHONPATH=src python -m bench.random_order.live.report --jobs 3
```

In place of the copy, you can also give the folder with the result as the first argument. The report
plays three rules on 20,000 new orders. That takes 4 to 7 minutes with 3 processes. It calls no model.

## The files

| File | What it is |
|---|---|
| [PLAN.md](PLAN.md) | the question, the design, the marks, the forecast and the cost, as before the first call |
| [result/REPORT.md](result/REPORT.md) | the answer and all numbers, made by `report.py` |
| [result/plan.json](result/plan.json), [result/rules](result/rules) | what was fixed, and the rule file of each track and of each run |
| [result/launches.csv](result/launches.csv) | each launch: its side, its times and its passes and fails |
| [result/answers.jsonl](result/answers.jsonl) | each answer: the case, the tool that the model picked, its id and its tokens, but not its text (4.8 MB) |
| [result/commands.csv](result/commands.csv), [result/run.json](result/run.json) | how the four runs ended, and the sums and the cost |
| [design.py](design.py) | the design and the marks for the programs |
| [forecast.py](forecast.py) | plays the design on launches that were recorded before |
| [marks](forecast-marks.md), [designs](forecast-designs.md), [commands](forecast-commands.md), [changed](forecast-changed.md) | what the forecast wrote, and the plan shows the same tables |
| [record.py](record.py) | draws the order and makes the calls |
| [stand_in.py](stand_in.py) | answers like the model, to practise |
| [report.py](report.py) | gives the answer |

The four commands of the forecast take about 40 minutes together, and they call no model:

```bash
python -m bench.random_order.live.forecast marks --jobs 3    # or designs, commands, changed
```

## Practise with the recorder

You can play the whole test with a stand-in for the model. It runs on the same machine and costs nothing.
You need Go for the texts of the tools, and a clone of the project that the questions come from:

```bash
git clone https://github.com/olgasafonova/miro-mcp-server
python -m bench.case_history.miro.record texts miro-mcp-server runs/practice \
  7f5dc25 1aa8b05 d806f12 3d33e09 fc3baa8
python -m bench.random_order.live.record draw runs/practice miro-mcp-server
python -m bench.random_order.live.stand_in runs/practice 8765 --trouble &
ANTHROPIC_API_KEY=made-up python -m bench.random_order.live.record run \
  runs/practice http://127.0.0.1:8765
python -m bench.random_order.live.record write runs/practice runs/practice/result
python -m bench.random_order.live.report runs/practice/result
```

`draw` lets ARCI build a rule file with its own seed for each track, and it writes `plan.json`. The
stand-in keeps the texts of the tools for five minutes, as the real service does. With `--trouble`, some
calls are refused, cut off or answered with nonsense. With `--wait`, each answer takes about as long as a
real one. With `--apart`, the texts are kept once for easy calls and once for hard ones. The report says
that this was only practice and gives no answer.

Always give `write` a folder of its own, as here. Without one, it writes over the published result.

**There is no second try of this test.** A new one needs a new plan that names this one, and whoever pays
has to agree first. With the address of the real service, `record run` costs money.

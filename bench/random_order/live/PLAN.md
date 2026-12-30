# Plan: a live test of the random-order rule

This plan was written before the first call, and [this part](#before-the-first-call) says how others can
check that. Whoever pays has to see [the cost](#cost) and say yes first.

## The question, and the answer that we expect

[The proof](../../../docs/STATISTICS_RANDOM_ORDER.md) says how often the rule can be wrong, and [the
replays](../README.md) say how often it decides. **Is this also so if a real model gives fresh answers,
and if we switch the conditions between the launches on purpose?**

**We expect a yes.** If the rule is as good as in the replays and the model answers as before, 99 of 100
such tests say yes. So a yes is no surprise. Compared with the replays, only the fresh answers and the
real command are new. The test looks for a fault in the draw, the order, the files, the program or the
proof.

What follows is fixed now:

- **Yes.** The rule may lose the word "experimental". It stays an option that somebody has to choose, and
  the default does not change.
- **No.** The rule is not released, or if it is released already, it is marked as not to be used, until
  the cause is found.
- **Open.** The rule is released as experimental, with a sentence that says what stayed open.
- **Not valid.** There is no answer. We publish the run and say why it is not valid.

## What is asked

- **The calls** are those of [the older test](../../case_history/miro/PLAN.md): the model
  `claude-haiku-5-5`, the tools of [miro-mcp-server](https://github.com/olgasafonova/miro-mcp-server) as
  names and texts, and one question for each call. A case passes if the first tool that the model picks
  is the right one. No model grades anything.
- **The cases** are the 106 of the older main run, sorted by the sha256 of their names and cut into
  groups. So nobody chose them, and no earlier answer had a say.
- **Hard launches** use the default settings of the model. It may think first, with medium effort, and
  it often answers without a tool.
- **Easy launches** use one more setting of the API: the model must pick a tool. Then it also skips the
  thinking, so these calls are cheaper.

In the older trial runs, 92% of the cases passed in easy launches and 60% in hard ones. No grade is
touched. But it is our own switch, not a service with good and bad hours.

## Part 1: the real command

Four runs of `arci check-change --rule random-order`, from start to end, with its own draw and up to 40
rounds. They run one after the other, before part 2.

| Run | Old | New | Cases | Conditions | Margin | Right verdict |
|---|---|---|---:|---|---:|---|
| better | `7f5dc25` | `1aa8b05` | 40 | all launches hard | 5 points | PASS |
| worse | `d806f12` | `3d33e09` | 40 | all launches hard | 5 points | BLOCK |
| no-change | `fc3baa8` | `fc3baa8` | 20 | the second launch of each round is hard | 10 points | PASS |
| with-fails | `fc3baa8` | `fc3baa8` | 20 and 5 planted | the second launch of each round is hard | 10 points | BLOCK |

The first run is a real change. With these 40 cases, the new version passed 12.0 points more in the
older launches. The second one takes a real improvement back, and that lost 28.2 points. The other two
compare a version with itself. In the last one, 5 planted cases always pass with the old version and
always fail with the new one, without a call. That is a loss of exactly 20 points.

## Part 2: 10 tracks

A track is a campaign of 40 rounds with 15 cases, and both sides use the texts of `fc3baa8`. ARCI builds
a rule file for each track, and its fresh seed decides which side runs first in each round. All 40
rounds are played, also after a verdict. The names of the tracks fix the conditions before the seeds are
drawn. Each kind comes twice, with other cases:

| Conditions | What is hard |
|---|---|
| same | all launches |
| second | the second launch of every round |
| turns | the second launch in rounds 1 to 20, and the first one in rounds 21 to 40 |
| stretches | each launch is like the one before it, with a chance of 9 in 10 |
| by chance | a coin for each launch |

**We know the loss exactly.** Both sides make the same calls, so a launch does not know its side. Only
the coin decides which side gets the good half of a round. So on average over both orders, the real
cases lose exactly 0. To them we add planted cases, and their share is the loss. Each track is read in
three ways:

| Reading | Planted | Loss | Margin | Right verdict |
|---|---:|---:|---:|---|
| margin at the loss | 1 | 1/16 | 1/16 | none, both verdicts are wrong |
| PASS is right | 1 | 1/16 | 1/16 + 10 points | PASS |
| BLOCK is right | 3 | 3/18 | 3/18 - 10 points | BLOCK |

**Then we draw the order again, 2,000 times for each track.** For the same reason, a recorded track with
a new order is as valid as the one that ran. So 10 tracks give 20,000 campaigns, and that costs nothing.
[design.py](design.py) names the seeds. ARCI's own modules play the rule, the standard rule and the rule
with case history on the same campaigns. The order that really ran is for marks 4 and 5.

**What a wrong share above the limit would mean.** Once a track is recorded, its results are fixed, and
only the order is random. Then the promise of the proof holds whatever the tasks did to each other. So
too many wrong verdicts would mean a fault in the program or in the proof. The report also checks ARCI's
draw, with 1,000 fixed seeds and without a call.

## The marks

The last column is what we expect from this rule, with the range of 99 of 100 tests.

| Mark | What is counted | Limit | Forecast |
|---|---|---|---:|
| Safe | wrong PASS, margin at the loss | at most 2.5% | 0.79% (0.62% to 0.99%) |
| Safe | wrong BLOCK, margin at the loss | at most 2.5% | 0.70% (0.57% to 0.86%) |
| Safe | wrong verdicts, other two readings | at most 0.5% | 0.09% (0.05% to 0.15%) |
| Safe | control: the standard rule is wrong | at least 10% | 34.64% (32.19% to 37.04%) |
| Helpful | right verdicts, other two readings | at least 70% | 83.51% (80.03% to 86.94%) |
| Launches | rounds on average, other two readings | at most 28 | 22.6 (21.4 to 23.7) |

1. **Safe.** With the margin at the loss, both verdicts are wrong, and the proof allows each of them in
   2.5% of the campaigns. A share that is more than three standard errors of the new orders above its
   limit is a no. In between, the mark is open. The standard rule is the control. If it is not wrong
   often enough, the conditions were too mild, and the mark is open and never a yes.
2. **Helpful.** This and the next mark are a yes or a no. A no stays a no. The page may add how many
   cases passed in easy and in hard launches, and nothing else.
3. **Launches.** A campaign without the right verdict counts as 40 rounds.
4. **Order.** Every round of the tracks and of the four runs had its launches in the drawn order, one
   after the other.
5. **Command.** All four runs give the right verdict. For them and for all tracks, ARCI's replay (`arci
   verdict`) says the same as the module, in the same round.

**The run is valid** only if everything is complete, easy launches passed at least 15 points more cases
than hard ones, and every answer has its own id, names the model `claude-haiku-5-5` and came from
`https://api.anthropic.com`. Neither the rule nor ARCI can break one of these.

**The whole answer** is one line of [report.py](report.py), and the first of these that fits. Not valid:
no answer. One mark is a no: no. All marks are a yes: yes. Everything else: open.

**If the test ends early,** so that launches of the tracks are missing for good, the answer is "not
valid". But if a run in part 1 had a wrong verdict before, the answer is no. If the tracks run to their
end after such a verdict and the test is not valid for another reason, "not valid" wins. The page then
names the wrong verdict directly below the answer, and what follows is the same as after a no.

## The forecast

`python -m bench.random_order.live.forecast marks` plays this test with the rule as it is now. It makes up
4 recordings of each track from whole launches of the older trial runs, 10 easy and 10 hard ones. Each
recording gets 2,000 new orders, as in the real test. "Wrong" is wrong PASS / wrong BLOCK with the
margin at the loss. "Right" is for the other two readings, with the rounds in brackets.

| Conditions | Random order, wrong | Case history, wrong | Standard, wrong | Random order, right | Case history, right | Standard, right |
|---|---:|---:|---:|---:|---:|---:|
| same | 0.2% / 0.2% | 0.9% / 0.9% | 0.0% / 0.1% | 99.9% (16.3) | 100.0% (12.3) | 99.8% (12.8) |
| second | 0.3% / 0.2% | 3.0% / 3.0% | 27.3% / 29.3% | 98.0% (23.6) | 27.1% (35.2) | 82.9% (15.9) |
| turns | 1.5% / 1.5% | 3.3% / 3.2% | 35.3% / 36.6% | 56.8% (28.7) | 20.3% (36.2) | 82.0% (15.1) |
| stretches | 0.3% / 0.1% | 3.4% / 3.4% | 0.4% / 1.1% | 97.0% (13.1) | 100.0% (7.0) | 100.0% (7.5) |
| by chance | 1.7% / 1.5% | 0.7% / 0.7% | 18.8% / 24.4% | 65.7% (31.2) | 54.7% (32.2) | 95.8% (12.5) |
| all | 0.8% / 0.7% | 2.3% / 2.2% | 16.4% / 18.3% | 83.5% (22.6) | 60.4% (24.6) | 92.1% (12.8) |

**Would a worse rule pass?** Each line below has 10,000 made-up tests, and each test takes one of the 4
recordings of every track. So 40 recordings are behind a line. The last five rules are ARCI's rule with
a fault that we put in on purpose.

| Rule | Wrong PASS / BLOCK | Right verdicts | Rounds | Mark 1: yes / open / no | Whole test: yes / open / no |
|---|---:|---:|---:|---:|---:|
| Random order | 0.8% / 0.7% | 84% | 22.6 | 100.0 / 0.0 / 0.0 | 99.5 / 0.0 / 0.5 |
| Case history | 2.3% / 2.2% | 60% | 24.6 | 1.8 / 41.1 / 57.1 | 0.0 / 0.0 / 100.0 |
| Standard | 16.4% / 18.3% | 92% | 12.8 | 0.0 / 0.0 / 100.0 | 0.0 / 0.0 / 100.0 |
| every win counts twice | 17.0% / 14.3% | 98% | 12.3 | 0.0 / 0.0 / 100.0 | 0.0 / 0.0 / 100.0 |
| always told that the old version ran first | 6.8% / 2.0% | 66% | 27.3 | 0.0 / 0.0 / 100.0 | 0.0 / 0.0 / 100.0 |
| told the order of the next round | 0.8% / 0.7% | 64% | 27.1 | 100.0 / 0.0 / 0.0 | 0.0 / 0.0 / 100.0 |
| verdict at a balance of 10, not 40 | 4.5% / 4.0% | 92% | 15.5 | 0.0 / 0.0 / 100.0 | 0.0 / 0.0 / 100.0 |
| verdict at a balance of 20, not 40 | 1.9% / 1.7% | 88% | 19.1 | 100.0 / 0.0 / 0.0 | 99.2 / 0.0 / 0.8 |

So the test finds big faults. But:

- If the rule is told the order of another round, mark 1 does not see it, but marks 2 and 4 do.
- A rule that gives its verdict at half of the balance promises only 1 in 20. Here it nearly always gets a
  yes. The good rule is wrong far less often than the limit allows. So even a rule that is wrong two or
  three times as often can pass.
- The rule with case history goes over its limit in some conditions, but over all tracks it stays just
  below. So mark 1 says no to it in only somewhat more than half of the tests. In calm conditions it is
  the faster rule. So a yes does not show that the new rule is always the better one.

**Does the model still answer as before?** `forecast changed` changes the answers in hard launches:

| Hard launches pass | Easy ones pass | Wrong PASS / BLOCK | Right verdicts | Rounds | Standard rule wrong | Marks 1 to 3: yes / open / no |
|---|---:|---:|---:|---:|---:|---:|
| 10 points fewer (50%) | 92% | 1.0% / 0.8% | 72% | 26.8 | 45% | 99.4 / 0.0 / 0.6 |
| 10 points more (70%) | 92% | 0.7% / 0.7% | 91% | 21.8 | 19% | 100.0 / 0.0 / 0.0 |
| 16 points more, so that the run is just valid (76%) | 92% | 0.7% / 0.6% | 94% | 20.1 | 12% | 90.0 / 10.0 / 0.0 |

## Why 10 tracks

`forecast designs` compares three sizes. "±" is one standard deviation from test to test.

| Tracks | Expected cost | Wrong PASS | Wrong BLOCK | Right verdicts | Yes: random order | Yes: verdict at a balance of 10, not 40 | Yes: verdict at a balance of 20, not 40 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 10 | $4.51 | ± 0.09 points | ± 0.07 points | ± 1.70 points | 99.5% | 0.0% | 99.2% |
| 15 | $6.38 | ± 0.07 points | ± 0.06 points | ± 1.38 points | 99.6% | 0.0% | 99.1% |
| 20 | $8.24 | ± 0.06 points | ± 0.05 points | ± 1.52 points | 99.4% | 0.0% | 99.0% |

More tracks make the shares only a little surer, and big faults hardly ever pass with 10. That is enough.

## Cost

`forecast commands` plays the four runs of the command and adds up the cost. The tokens are the means of
the recorded calls. The raw records are not in the repository.

| Run | Recorded difference | Right verdict | Wrong verdict | Rounds |
|---|---:|---:|---:|---:|
| better | +12.0 points | 100.00% | 0.00% | 7.6 |
| worse | -28.2 points | 100.00% | 0.00% | 7.0 |
| no-change | +0.0 points | 99.70% | 0.18% | 20.2 |
| with-fails | -20.0 points | 99.90% | 0.10% | 16.5 |

| Texts of the tools | Launch | New input | Kept input | Output | 1,000 calls | If the service does not keep the texts |
|---|---|---:|---:|---:|---:|---:|
| `fc3baa8` | easy | 302 | 20,090 | 30 | $0.25 | $2.56, 10.4 times as much |
| `fc3baa8` | hard | 182 | 20,090 | 265 | $0.35 | $2.66, 7.6 times as much |
| `7f5dc25` | hard | 182 | 16,633 | 255 | $0.31 | $2.22, 7.1 times as much |
| `1aa8b05` | hard | 182 | 17,772 | 242 | $0.32 | $2.36, 7.4 times as much |
| `d806f12` | hard | 182 | 8,716 | 197 | $0.20 | $1.21, 5.9 times as much |
| `3d33e09` | hard | 182 | 17,757 | 267 | $0.33 | $2.37, 7.2 times as much |

| | Calls | Expected cost | If every run takes all 40 rounds |
|---|---:|---:|---:|
| Part 1, four runs of the command | 2,756, at most 9,720 | $0.81 | $2.85 |
| Part 2, 10 tracks | 12,000 | $3.70 | $3.70 |
| Both | 14,756, at most 21,720 | $4.51 | $6.55 |

- **Prices** for a million tokens: $0.10 for new input, $0.125 for input that is kept for later calls,
  $0.01 for kept input and $0.50 for output.
- **The limit is $7.** By these prices, the program never goes over it. Before each call it puts the
  most that this call can cost aside. Longer answers and lost ones cost more than the forecast.
- **Time:** less than an hour, with 4 tracks at once and 15 calls at once in each.

## Before the first call

`plan.json` has all that decides: the marks, the readings, the conditions, the calls, the seeds, and the
sha256 of the rule files, of this page, of the programs and of each module of ARCI that the report or
the real command uses. We push it to the public repository as `result/plan.json`, with the rule files,
this page and the programs. GitHub then starts its check runs for this push, and their date is not ours.

The report compares all of it. If a rule file, a mark, a reading, a condition or a program that has a say
in the answer changed, the run is not valid. If only this page or the recorder changed, the report names
it directly below the answer. The sha256 of the questions and of the texts of the tools are in
`plan.json` too, and the recorder refuses to start if one changed.

## If something goes wrong

- **A stop.** After Ctrl-C or at the limit, no new call starts, and the open ones come in. The same
  command goes on from there. After a hard kill, open calls are made again, for at most $0.30.
- **A run of the command that was stopped or killed** is played again as a whole, with a new draw. The
  page names it, with its rounds and its balances for PASS and for BLOCK. A balance starts at 1, and a
  verdict needs 40. If its whole rounds already have a verdict, that run counts and the new one does not.
  Nobody looks at the balances of a run that still goes on. A run that came to its end is never played
  again, whatever it says.
- **An answer that does not come** gets 8 tries. A track needs all 15 answers of a launch, so the program
  stops if one is missing after that. In part 1, one answer in 20 may be missing, as a lost pair.
- **No yes is possible any more.** After a wrong verdict in part 1, or after an answer of another model,
  the program stops. Whoever pays decides if the rest still runs. We publish what there is.
- **Too little money.** Before the tracks, and at each new start of them, the program adds up what the
  missing launches should cost. If the limit leaves less, it stops and says so.
- **Dearer calls.** If the service does not keep the texts of the tools between the calls, each call costs
  5.9 to 10.4 times as much, and the program stops. Nobody knows yet if the service keeps them once for
  all calls, or apart for easy and hard ones. The program is ready for both.
- **Nobody looks at the tracks before the end.** The report shows no verdict of them as long as a launch
  is missing.
- **There is no second try.** A new test needs a new plan that names this one, whatever the answer was.

## What the test cannot show

- **What happens if tasks influence each other** while two different versions run. The proof needs that
  they do not. In the tracks, both sides are the same version.
- **Losses that vary.** Planted cases always lose. Only `better` and `worse` are real changes, and large.
- **What lost answers do**, because a track has none.
- **How often and how much conditions change in practice**, because we switch them ourselves.
- **Other models and projects.** All tracks share one model, one project and one text, and three groups
  of cases come twice.
- **An outage of both versions.** The rule does not cover that either.

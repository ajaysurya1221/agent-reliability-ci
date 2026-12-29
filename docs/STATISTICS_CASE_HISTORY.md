# Statistical contract for the check-change rule with case history

**Status: opt-in and experimental.** This rule is selected only by `--rule case-history`. It changes
nothing without that option, and it is never a default. ARCI does not recommend it yet. This page is
pinned in `FROZEN.sha256` from release 3.15.0. The design record is
[0049](design/0049-case-history-rule.md).

The rule asks the same question as the standard one: is the mean loss below or above one margin? It is
made for losses that are a few points away from the margin. It does three things:

- It compares each case with its own earlier rounds. So a case that always loses is no surprise any
  more.
- It bets more or less, depending on how much the results vary and how many rounds are left.
- It waits with a verdict if whole launches go up and down together.

## What the evidence allows

The numbers here come from the tables of [the replays](../bench/case_history/TABLES.md) and of [the
launches of another project](../bench/case_history/miro/TABLES.md), apart from a few longer runs and
simulations that are named below. They are for at most 40 rounds.

- **Most of these answers were also used to choose the rule.** It was found and chosen on answers from
  [21 real changes](../bench/decafclaw_history/README.md), and most numbers here come from the same
  answers, which we call the samples. So they may look too good. The main numbers of
  tables 6 and 7 do not come from them. Table 6 has other answers to the same cases. Table 7 has launches
  that we made up from the published answers of another project. The last check has whole launches of one
  more project, recorded after the rule was finished and with [a
  plan](../bench/case_history/miro/PLAN.md) that was written before.
- **It decides more often if the loss is close to the margin.** With the margin 3 points away from the
  real loss, the right verdict came in 94.5% of the campaigns, after 39.2 launches on average. The
  standard rule had 81.7%, after 43.7 launches. At 2 points it was 74.1% against 47.2%.
- **It does so on other answers too.** At 3 points, it was 91.1% against 71.0% on other answers from the
  same study. Those were only the 30 comparisons with enough launches, and they are harder than the
  rest. With the samples, the same 30 gave 92.0% against 72.7%. On launches that we made up from the
  published answers of another project, it was 97.5% against 82.4% for two versions of the software, and
  99.0% against 65.4% for two models. In these launches, the cases do not depend on each other.
- **It does so on whole launches of another project.** There, 40 launches of each of eight versions
  answered 106 cases. The right verdict came in 98.9% against 75.4% at 3 points, and in 85.3% against
  36.4% at 2 points. Most of these pairs are versions that do not follow each other. For the three real
  changes among them, it was 97% against 92% at 3 points, and 85% against 51% at 2. With the margin at
  the real loss, a wrong PASS came in 1.34% and a wrong BLOCK in 1.41% on average, and in 0.29% and
  0.58% with the standard rule. In a longer run that is not in the repository, one pair was a little
  above the limit, with a wrong PASS in 2.6% of the campaigns. With 5 rounds in a row, the highest one
  had a wrong BLOCK in 3.8%, or in 3.2% in the longer run. These launches hardly went up and down
  together. So it is still open what the rule does if real launches do that strongly.
- **It is slower in clear cases,** because no PASS or BLOCK comes before round 6. That is 13 launches
  with the one that lists the cases. With the margin 10 points away from the real loss, it took 13.6
  launches on average and the standard rule 8.3. If nothing had changed and the margin was 5 points, it
  was 21.7 against 17.3.
- **It uses more of the allowed error.** If the margin is exactly the real loss, PASS and BLOCK are both
  wrong. The limit is 2.5% for each. We played the 51 comparisons in both directions, which makes 102
  rows. In 34 of them the real loss was from 1 to 30 points, so it could be the margin. A wrong PASS
  came in 0.86% of the campaigns on average and a wrong BLOCK in 1.16%. The standard rule had 0.38% and
  0.40%. The highest single row of this rule had 1.9% for PASS and 2.9% for BLOCK. In table 6 the
  averages were 1.34% and 1.07% against 0.32% and 0.27%. There, this rule had three rows above 2.5% for
  PASS and one for BLOCK, with at most 3.1%. That is within the noise of a single row.
- **Two rows are a little above the limit for BLOCK.** A longer run with another program, not in the
  repository, played each row 100,000 times. In these two, a wrong BLOCK came in 3.0% and in 2.7% of the
  campaigns. In the saved launches, some cases failed together. The limit is only proven if, [given
  the past](#why-the-error-limit-holds), each case fails on its own.
- **It is weaker with few rounds.** With 6 to 10 rounds, the standard rule can find a clear loss more
  often. We saw that in tries that are not in the repository.

If many cases of one launch fail together, the limit of 2.5% has no proof. [What is not
covered](#what-is-not-covered) says what the replays show then.

## Notation

- Cases are `i = 1..N`. Rounds are `r = 1..K`, and `K` is from 6 to 40. In each round both versions
  answer every case once. A result is 1 (pass) or 0 (fail).
- `d_i` is the new result minus the old one: -1 (a loss), 0 (a tie) or +1 (a gain).
- The **loss** of a round is minus the mean of `E[d_i]` over the `N` cases, given [the
  past](#why-the-error-limit-holds) of that round.
- The **margin** is `m = a/b`, with `0 < m < 1`.
- `s` is +1 for the PASS side and -1 for the BLOCK side. Each side is computed on its own.
- `t` is the number of complete rounds before the current one, and `L = K - t` the number of rounds that
  are left, with the current one.
- `S_i` is the sum of `d_i` for case `i` in those `t` rounds, and `D` is the number of pairs in them
  with `d_i` other than 0, over all cases.

**Errored pairs.** If a result is missing or errored, the pair has no grade. Then each side counts the
worst pair for its own claim, everywhere: the PASS side counts old 1 and new 0, the BLOCK side counts
old 0 and new 1. So `S_i`, `D` and all that follows can differ between the two sides.

## The centre

Before each round, every case gets a centre from its own past:

```text
c_i = (S_i - (S_1 + ... + S_N) / N) / (t + 2)
```

The centres add up to exactly 0. In the first round all of them are 0. If the losses minus the gains of
a case are above the average, its centre is negative, so its next loss is no surprise.

## The two accounts

Each side has two accounts, `A` and `B`. Each starts with 1. In every round, each account is multiplied
by one factor for each case:

```text
F_i = 1 + s q (d_i + m - c_i)
```

The slope `q` is the same for all cases of a round, and it depends only on earlier rounds. It is a whole
multiple of 1/4096, rounded down. The **wealth** of a side is `W = A/4 + 3B/4`.

Both slopes use an estimate `v` of how much one difference varies by chance:

```text
t = 0     v = 1/10
t = 1     v = (1/10 + D/N) / 2
t >= 2    v = (1/10 + D/N - (S_1^2 + ... + S_N^2) / (N t)) / t
```

**Account A** has a fixed slope for this variance. It is quick if the loss is far from the margin:

```text
q_A = 1 / (20 v)
```

**Account B** bets just as much as it takes to reach 40 at round `K`:

```text
q_B = sqrt(13 h / (600 N L v))
```

`h` says how much is missing to 40. It is the number of binary digits of the whole number `floor((40 /
W)^64)`, or 0 if that number is 0. For this, a `W` below `10^-100` counts as `10^-100`. So `13 h / 600`
is close to `2 ln(40 / W)`, and `h` is at least 1 as long as `W` is below 40.

**No factor may get too small.** A slope is lowered, if needed, to the largest value with which no
factor can fall below 3/10 in account A and below 1/20 in account B, whatever the results are:

```text
q_A <= (7/10) / w        q_B <= (19/20) / w        w = 1 - s m + the largest s c_i
```

Only then a slope is rounded down to a multiple of 1/4096.

**Rounding.** After each round, `A` and `B` are rounded down to a multiple of `10^-120`.

A side has **crossed** when its wealth has reached 40 at this or an earlier round end.

## Waiting

A side that has crossed may still have to wait. After `t` complete rounds, now with the round that has
just ended, it has to wait if one of these is true. The name in brackets is the one in the records:

1. **Too early** (`round`): `t` is below 6.
2. **No lead** (`lead`): `s (S_1 + ... + S_N + N t m)` is 0 or less. So the mean loss up to now is not
   on the side of this claim. We call this number the lead `H`. It counts results.
3. **Whole launches differ too much** (`spread`): `3 G > 4 I` and `H^2 (t - 3) < 10 G`.

For the third point, `x_j` is the number of passes of the old version in round `j`, `y_j` that of the
new one, and

```text
Q(z) = t (z_1^2 + ... + z_t^2) - (z_1 + ... + z_t)^2
G    = Q(y - x)                          if t >= K - t
G    = max(Q(y - x), Q(x) + Q(y))        if t <  K - t
I    = the sum of k (t - k) over the N cases and both versions
```

`k` is the number of passes of that case with that version. `Q(z)` is `t (t - 1)` times the variance of
a launch total. `I` is a yardstick for it. It is what `Q(y - x)` and `Q(x) + Q(y)` would each be on
average if all results were independent and each case kept its chance to pass in every round, with each
version. So the side waits if the launches differ from each other by more than a third above that,
unless its lead is large even compared with the difference that we see. In the first half of the
campaign, the two versions are also looked at one by one.

The records name the reason as the **hold** of the side. If more than one is true, it is the first one
in this list. A side that has not crossed has no hold.

A side that waits can still get its verdict at a later round end.

## Verdicts

Only complete rounds count. At each round end the first of these applies:

1. **ERROR** if there are more than `ceil(N K / 100)` errored pairs.
2. **BLOCK** if the BLOCK side has crossed and does not have to wait: the loss is above the margin.
3. **PASS** if the PASS side has crossed and does not have to wait: the loss is below the margin.
4. **INCONCLUSIVE** after round `K`. Before that the campaign goes on.

The order of BLOCK and PASS does not matter, because both can never apply at the same round end. Each
needs a lead above 0, and the leads of the two sides add up to minus twice the number of errored pairs.

## Why the error limit holds

**Conditions.**

- **A1.** Given the past, the pairs of all cases of a round are independent all together, not only two
  by two. The old and the new result of one case may depend on each other.
- **A2.** Given the past, the mean loss is on the same side of the margin, in every round and for every
  past. A loss of exactly the margin counts for both sides. Single cases may change.
- **A3.** The cases, the margin, `K` and the rule are fixed before the first evaluated launch, rounds
  are whole, and the answers are fresh in every round.

A1 and A2 are about the results of all pairs, also of those that got lost. For a lost pair we mean the
result that it would have had. The results themselves may decide which pairs get lost.

**The past** of a round is all that the rule has seen in the earlier rounds: the results, and which
pairs were lost. A1 and A2 have to hold for every past that can happen before there is a verdict. You may
add more to the past, also something that nobody sees, such as the state of a service in this round. But
then add it for A1 and A2 alike.

So a good or bad moment is no problem in itself, if it covers both launches of a round. Add it to the
past. If the cases are independent in each such moment, and the mean loss stays on the same side of the
margin in each of them, the limit holds. But a moment in which both versions fail every case has no loss.
If the real loss is above the margin otherwise, A2 does not hold then, and a wrong PASS can come far more
often than in 2.5% of the campaigns. [What is not covered](#what-is-not-covered) has an example.

**Which version runs first** must not move the mean loss across the margin, because A2 is about the loss
of each round in the order that it had. ARCI takes the order of each round from the digest of the rule.
That works like the toss of a coin, but it only makes things even on average, not in every round. There
is an example for this too.

**One round.** Take one account of one side, and let the claim of that side be false. So `s (mean E[d_i]
+ m) <= 0`. Given the past, `q` and every `c_i` are fixed numbers. The mean of `E[F_i]` over the cases is

```text
1 + s q (mean E[d_i] + m - mean c_i)  =  1 + s q (mean E[d_i] + m)  <=  1
```

because the centres add up to 0 and `q` is the same for all cases. The factors are positive and
independent, so the expected value of their product is the product of their expected values. That is at
most the mean of the expected values to the power `N` (the geometric mean is at most the arithmetic
mean), and so at most 1.

It does not matter how `q` was chosen from the earlier rounds, or which numbers it was rounded to, as
long as it is not negative and no factor can fall below 0. Rounding an account down can only make it
smaller.

**All rounds.** If you added something to the past, take the average over it. Then the expected product
is still at most 1, given only what the rule has seen. So you need not carry what you added from one
round to the next. Given what the rule has seen, each account is at most a nonnegative supermartingale
that starts at 1, as long as there is no verdict, and so is the wealth. By Ville's inequality, the
chance that the wealth ever reaches 40 is at most 1/40 = 2.5%. This holds for each side, for every round
end and for every way to stop early.

**Waiting** takes verdicts away or gives them later. A side can only get a verdict if its own wealth has
reached 40. So its limit stays 2.5%, whatever the rule for waiting is. But waiting can change which side
gets the verdict. If a side has to wait until its lead is gone, the other one can still win.

The two limits add up: at a loss of exactly the margin both verdicts are wrong, and the chance of either
one is at most 5%.

**Errored pairs.** Go round by round. Given the past, `q` and the centres are fixed. The factor with the
worst pair is at most the factor with the lost result, whatever that was and whatever made it get lost.
So the expected product of the factors that we use is at most 1 as well, and the wealth that we see is
itself such a supermartingale.

So in its own round, an errored pair never gives a side a higher wealth than the lost result would have
given. But the spread of the launches and the later bets change with it too. It can even end a wait, and
then a verdict comes that would not have come with the lost result. The limit covers this.

**Checked by a computer.** The [folder with the Lean proof](../bench/case_history/lean/README.md) has the
same argument in Lean 4, a language in which a computer checks every step. Its theorem is about the rule
as written under [Arithmetic](#arithmetic), with each rounding, lost pairs, waiting and the order of the
verdicts. It does not cover the Python program itself. That was compared with the rule in Lean on 12,004
made-up campaigns, and every balance and every verdict was the same. And no proof can tell whether your
launches meet the conditions.

## Where the ideas come from

The parts of this rule are known. Equation numbers belong to the named arXiv version.

- **A prediction for each case, subtracted and added back on average:** Waudby-Smith, Wu, Ramdas,
  Karampatziakis and Mineiro (2024), "Anytime-valid off-policy inference for contextual bandits", [arXiv
  2210.10768v3](https://arxiv.org/abs/2210.10768v3), equation 10 and theorem 1.
- **Bets that multiply:** Waudby-Smith and Ramdas (2024), "Estimating means of bounded random variables
  by betting", [arXiv 2010.09686v7](https://arxiv.org/abs/2010.09686v7), equation 23.
- **A bet that looks at what is missing and at the rounds that are left (account B):** Voráček and
  Orabona (2025), "STaR-Bets: Sequential Target-Recalculating Bets for Tighter Confidence Intervals",
  [arXiv 2505.22422v2](https://arxiv.org/abs/2505.22422v2), algorithm 4. Their bet is
  `sqrt(2 ln(threshold / wealth) / (rounds left * v))`, but at most 1. They have one stream of results
  and estimate `v` as the mean square around the tested mean. Here `N L` results are left, and `v` is
  the estimated variance of one difference.
- **One common slope for cases with different means, and the step from the geometric to the arithmetic
  mean:** Hoeffding (1963), "Probability inequalities for sums of bounded random variables", equation
  4.5.
- **The same setting:** Gao and others (2026), BB-EDGE, [arXiv
  2609.32248v2](https://arxiv.org/abs/2609.32248v2). They also repeat a fixed set of cases, test only
  the average, allow a margin and predict each case from its earlier rounds. Their factor is an
  exponential with a penalty for the squared error of the prediction.

To compare the spread of whole launches with the spread of independent cases is an old idea too. The
limits that we use for [waiting](#waiting) were picked with simulations. No theorem stands behind them.
The error limit does not need one, because no side gets a verdict without a wealth that has reached 40.

We have not found this exact combination in print. Our search was not complete, and we do not claim that
the rule is new.

## What is not covered

Most numbers of this section are from [tables 3 to 7](../bench/case_history/TABLES.md), for at most 40
rounds and a margin of exactly the real loss, so both verdicts are wrong. The others are named below.
The standard rule needs independent cases too, and it does not wait.

**Cases that fail together.** If a service has a bad minute, many cases of one launch can go wrong at
once. Then A1 does not hold. If you add the bad minute to the past, A1 can hold. But the loss of that
round moves, and if it crosses the margin, A2 does not hold. Then the limit of 2.5% has no proof. Waiting
helps against some of this, but it is no guarantee:

- **Every launch has a new good or bad moment.** Up to 3.7% of the campaigns ended with a wrong PASS and
  up to 3.0% with a wrong BLOCK. The standard rule had up to 44.7% and 47.5%.
- **One launch failed completely.** A failed launch of the old version can cause a wrong PASS, and one
  of the new version a wrong BLOCK. If it was one of the first 20 rounds, that wrong verdict came in at
  most 0.08% of the campaigns, and in 73% with the standard rule.
- **One launch failed in part.** Here about a fifth of the cases failed in one of the first 20 rounds.
  The wrong verdicts are the same as above. The result depends on the answers. On the samples of the
  study, this rule was better on average: 2.14% wrong PASS (old version) and 2.21% wrong BLOCK (new
  version) against 2.96% and 3.23% with the standard rule. But that lead comes from a few comparisons,
  above all from one with 83 cases. On the other answers of the same study, this rule was worse: 2.49%
  and 2.47% against 1.67% and 1.86%. On launches made up from the answers of another project, it was
  1.94% and 2.36% against 3.33% and 3.01% for two versions of the software, and 0.66% and 0.80% against
  3.97% and 3.97% for two models. The highest single row had 6.3% on the samples, and 32.0% with the
  standard rule. In table 6 the highest row had 7.0% with this rule and 7.3% with the standard rule. If
  the bad launch came later, in rounds 21 to 40, the standard rule was better on average: about 0.8%
  against 1.8% on the samples, in a run that is not in the repository.
- **The moments last.** If a good or bad moment mostly stays for the next launches too, waiting hardly
  helps. Each wrong verdict came in 15.4% to 28.1% of the campaigns. The standard rule had 17.9% to
  40.6%. With weaker ups and downs, only this rule was over the limit. In a simulation with the pass
  rates of miro-mcp-server, which is not in the repository, all launches of about 10 rounds in a row
  were better or worse together, typically by about 3 points. Each wrong verdict came in about 4% of the
  campaigns, and in about 1% with the standard rule.
- **Rare outages of one version.** Each launch of the new version had a chance of 1 in 10 to be a bad
  one. In a bad launch, each right answer turned into a fail with a chance of 40%. A wrong PASS came in
  20.86% of the campaigns on average, and in 44.3% for the highest row. The standard rule had 31.11% and
  59.0%. An outage that has not happened yet leaves no trace in the results.

Two more examples are made up, to show wrong verdicts that waiting does not stop. [A test of the
rule](../tests/unit/change/test_case_history_limits.py) counts them exactly. In both, the standard rule
gave no wrong verdict:

- **A judge with a changing scale.** Say a judge model grades a whole launch pair by one of two scales,
  picked at random in each round. One scale is good for some cases of the new version, the other one for
  the same cases of the old version. Then these cases go right or wrong together. In the example it is
  32 of 200 cases. Of the others, the new version always loses 100 and always wins 68. In each round the
  scale that helps the new version comes with a chance of 3 in 4. The real loss is 8 points, the margin
  6 points, and there are 6 rounds. A wrong PASS came in 17.8% of the campaigns, because then all 6
  rounds had the same scale. The launches did not differ, so there was nothing to wait for.
- **Cases that only look independent.** In the other example there are 200 cases, and any three of them
  are independent, but not all together. With 16 rounds and a margin of exactly the real loss, each wrong
  verdict came in 5.6% of the campaigns. So a check of the cases two by two does not show that the limit
  holds.

**A moment that hits only one launch of a round.** Which version it hits depends on the order of the two
launches. That is even on average, but the loss of the single rounds moves. In a third made-up example,
which the same test counts, there are 40 cases, 6 rounds and a margin of 5 points. The old version passes
all cases and the new one all but two, so the real loss is exactly the margin. From round 2 on, the
service has a bad minute during the first launch of each round, and then 24 other cases fail too. Only
the order of these five rounds matters. PASS came in 1 of the 32 orders and BLOCK in 1 of 32. That is
3.1% each, above the limit. With the standard rule, each came in half of the orders. ARCI fixes the
order before the start. So the loss of these rounds is 65 or -55 points, and A2 does not hold. If you
see the order as chance, the mean loss is 5 points in each round. But then the 24 cases go right or
wrong together, and A1 does not hold.

**A service that is down for both versions.** Such a round shows no loss at all. In a fourth example of
the same test, there are 100 cases, 6 rounds and a margin of 5 points. The new version fails 6 cases
more than the old one. But each round has a chance of 15% that the service is down, and then both
versions fail all 100 cases. The mean loss is 5.1 points with these rounds counted in, so PASS is wrong.
It came in 11.8% of the campaigns, and in 4.0% with the standard rule. With 40 rounds it is 29% against
5.4%. The 29% is from [table 4 of another program](../bench/low_launches/TABLES.md). The same test counts
the 5.4% exactly, and the table has 4.5%, because it is a sample.

Waiting does not stop this. In the first half of a campaign, the rule sees that both versions go up and
down. After that, it looks only at the difference between the two launches of a round. That changes here
from 6 cases to 0. But the outage makes every case look as if it varies a lot, so the rule expects such
changes and does not wait.

So if a service was down, [record the results as errors](recipes/verdict.md#if-the-judge-can-break) and
not as fails, also if it is the service that your agent calls. Then the campaign usually ends with
ERROR, which is better than a wrong PASS. If the results were written as fails, ARCI often
[names the launches](recipes/check-change.md#launches-in-which-far-fewer-tasks-passed) in which far
fewer tasks passed than usual. That is only a warning, and it can be missing. It does not make a wrong
PASS less frequent.

**A slow drift.** If the new version slowly gets worse during the campaign, the verdict is often wrong.
The mean loss then moves from one side of the margin to the other, so A2 does not hold. In the replays,
each right answer of the new version turned into a fail with a chance that rose evenly, from 0 in the
first round to 10% in the last one. A wrong PASS came in 34.34% of the campaigns on average, and in
82.3% for the highest row. The standard rule had 44.39% and 93.7%. The first rounds look better than the
average of all rounds. A stronger drift is worse.

**The list of tasks that got worse on their own.** ARCI prints it below the verdict, with both rules. It
counts only pairs in which both results have a grade. If wins get lost more often than losses, a task
can be in the list without being worse, more often than the 1 in 40 that the list names. In an example
of the same test, none of 100 tasks had changed. 99 always passed, and one won or lost in each round
with the same chance, but each of its wins ended as an error. With a margin of 1 point the campaign
takes all 40 rounds, and then that task was in the list in 96% of the campaigns. With this rule, ARCI
says below the verdict if tasks in the list had errored pairs. PASS and BLOCK do not use the list.

Also not covered:

- A service that fails only while one version runs. For the new version that looks like a loss, and for
  the old one like a gain. No rule can tell such an outage from a real loss or gain.
- Any other change that moves the mean loss from one side of the margin to the other during the
  campaign.
- Another campaign on the same cases after a look at the first one.
- A minimum pass rate, critical cases and `--cluster round`. ARCI refuses them with this rule.

## Arithmetic

Only whole numbers decide. With `m = a/b`, `T = t + 2`, `Z = S_1 + ... + S_N`, `u = 10^120` and `A`, `B`
counted in units of `1/u`:

```text
C_i = b (N S_i - Z)
M   = (b - s a) N T + max(s C_1, ..., s C_N)
h   = binary digits of floor((160 u)^64 / max(A + 3 B, 4 * 10^20)^64), or 0 if that is 0
q_A = min( floor(4096 / (20 v)),  floor(4096 * 7 b N T / (10 M)) )
q_B = min( floor(sqrt(4096^2 * 13 h / (600 N L v))),  floor(4096 * 19 b N T / (20 M)) )
A   = floor(A * product of (V + q_A X_i) / V^N)     V = 4096 b N T,  X_i = s ((b d_i + a) N T - C_i)
```

and the same for `B` with `q_B`. Here `q_A` and `q_B` count 4096ths. `v` is a fraction of whole numbers.
The side has crossed when `A + 3 B` reaches `160 u`. Records show each wealth cut off to six digits,
which is only for reading.

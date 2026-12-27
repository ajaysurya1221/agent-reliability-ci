# Statistical contract for the check-change rule with case history

**Status: opt-in and experimental.** This rule is selected only by `--rule case-history`. Without it,
`arci check-change` behaves as before, and the rule is never a default. The design record is
[0049](design/0049-case-history-rule.md).

The rule asks the same question as the standard one: is the mean loss below or above one margin? It
needs fewer rounds for it when the cases of a test differ from each other but each one behaves alike in
every round. It gets there by comparing each case with its own earlier rounds.

## What the evidence allows

- The idea was found on the answers of [21 real changes](../bench/decafclaw_history/README.md) and then
  tried on the same answers. So the numbers below may look a little too good. A check on fresh answers
  has not been made yet.
- In replays of 51 comparisons with at most 40 rounds, where the real loss was 3 points away from the
  margin, the rule gave the right verdict in 91% of the runs, after 37 launches on average. The standard
  rule gave it in 82%, after 44 launches.
- With the margin at exactly the real loss, both verdicts are wrong. We could test that in 34 of the 102
  directions (51 comparisons, each both ways round), because the margin has to be from 1 to 30 points. A
  wrong PASS came out in 0.7% of the replays on average and a wrong BLOCK in 0.8%. Two of the 34 were
  above the limit of 2.5%. The worst had 4.3%, because its cases go up and down together a little (see
  "What is not covered"). The standard rule had 3.7% there.
- It is not better everywhere. If many cases change at random between two launches, it decides less
  often than the standard rule. In a simulation with 100 cases whose pass rate falls from 80% to 70%, a
  margin of 5 points and 40 rounds, it gave BLOCK in 66% of the campaigns and the standard rule in 75%.
  It can also be a little worse with few cases (12 in our replays), even if most of them never change.

## Notation

- Cases are `i = 1..N`. Rounds are `r = 1..K`, and `K` is at most 40. In each round both versions answer
  every case once.
- `d` is the new result minus the old one: -1 (a loss), 0 (a tie) or +1 (a gain).
- The **loss** of a round is minus the mean of `E[d]` over the `N` cases, given everything in earlier
  rounds.
- The **margin** is `m = a/b`, with `0 < m < 1`.
- `s` is +1 for the PASS side and -1 for the BLOCK side.
- `t` is the number of complete rounds before the current one.
- `S_i` is the sum of `d` for case `i` in those `t` rounds. A pair without a grade adds 0.

## The centre

Before each round, every case gets a centre from its own past:

```text
c_i = (S_i - (S_1 + ... + S_N) / N) / (t + 2)
```

The centres add up to exactly 0. In the first round all of them are 0. If the losses minus the gains of
a case are above the average, its centre is negative, so its next loss is no surprise.

## The two wealths

Each side has two wealths, one for each start stake, 1/4 and 1/2. Each starts at 1. In every round it is
multiplied by one factor for each case:

```text
F_i = 1 + s q (d_i + m - c_i) / (1 - s m)
```

`q` is the start stake, or less. In each round it is lowered, if needed, to the largest value with which
no factor can fall below 1/2, whatever the results are:

```text
q = min(start stake, (1 - s m) / (2 (1 - s m + M)))      M = the largest s c_i of all cases
```

So `q` is the same for all cases of a round, and it depends only on earlier rounds. The wealth of a side
is the mean of its two wealths. The side claims its verdict when that reaches 40.

If every `S_i` is the same, all centres are 0 and the round has the same factors as with the standard
rule.

## Errored pairs

If a result is missing or errored, the pair counts as `d = -1` in the factor of the PASS side and as `d
= +1` in that of the BLOCK side. Those are the worst values for each claim. `S_i` gets 0. More than
`ceil(N K / 100)` errored pairs end the campaign in ERROR.

## Verdicts

Only complete rounds count. At each round end the first of these applies:

1. **ERROR** if there are too many errored pairs.
2. **BLOCK** if the wealth of the BLOCK side has reached 40: the loss is above the margin.
3. **PASS** if the wealth of the PASS side has reached 40: the loss is below the margin.
4. **INCONCLUSIVE** after round `K`. Before that the campaign goes on.

## Why the error limit holds

**Conditions.**

- **A1.** Within a round, given the earlier ones, the pairs of all cases are independent all together,
  not only two by two. The old and the new result of one case may depend on each other.
- **A2.** The mean loss is on the same side of the margin in every round. Single cases may change.
- **A3.** The cases, the margin, `K` and the rule are fixed before the first evaluated launch, and
  rounds are whole.

A1 and A2 are about the results of all pairs, also of those that got lost. For a lost pair we mean the
result that it would have had. The results themselves may decide which pairs get lost.

**One round.** Take one side and one start stake, and let the claim of that side be false. So `s (mean
E[d_i] + m) <= 0`. Given the earlier rounds, `q` and every `c_i` are fixed numbers. The mean of `E[F_i]`
over the cases is

```text
1 + s q (mean E[d_i] + m - mean c_i) / (1 - s m)  =  1 + s q (mean E[d_i] + m) / (1 - s m)  <=  1
```

because the centres add up to 0 and `q` is the same for all cases. The factors are positive and
independent, so the expected value of their product is the product of their expected values. That is at
most the mean of the expected values to the power `N` (the geometric mean is at most the arithmetic
mean), and so at most 1.

**All rounds.** So each wealth is a nonnegative supermartingale that starts at 1, and so is the mean of
the two. By Ville's inequality, the chance that it ever reaches 40 is at most 1/40 = 2.5%. This holds
for each side, for every round end and for every way to stop early.

The two limits add up: at a loss of exactly the margin both verdicts are wrong, and the chance of either
one is at most 5%.

**Errored pairs.** Go round by round. Given the earlier rounds, `q` and the centres are fixed. The
factor with the worst value is at most the factor with the lost result. So the expected product of the
factors that we use is at most 1 as well, and the wealth that we see is itself such a supermartingale.

## Where the ideas come from

The parts of this rule are known. Equation numbers belong to the named arXiv version.

- **A prediction for each case, subtracted and added back on average:** Waudby-Smith, Wu, Ramdas,
  Karampatziakis and Mineiro (2024), "Anytime-valid off-policy inference for contextual bandits", [arXiv
  2210.10768v3](https://arxiv.org/abs/2210.10768v3), equation 10 and theorem 1.
- **Bets that multiply:** Waudby-Smith and Ramdas (2024), "Estimating means of bounded random variables
  by betting", [arXiv 2010.09686v7](https://arxiv.org/abs/2010.09686v7), equation 23.
- **One common stake for cases with different means, and the step from the geometric to the arithmetic
  mean:** Hoeffding (1963), "Probability inequalities for sums of bounded random variables", equation
  4.5.
- **The same setting:** Gao and others (2026), BB-EDGE, [arXiv
  2609.32248v2](https://arxiv.org/abs/2609.32248v2). They also repeat a fixed set of cases, test only
  the average, allow a margin and predict each case from its earlier rounds. Their factor is an
  exponential with a penalty for the squared error of the prediction.

We have not found this exact combination in print. Our search was not complete, and we do not claim that
the rule is new.

## What is not covered

- **Cases that fail together.** If a service has a bad minute, many cases of one launch can go wrong at
  once. Then A1 does not hold, and wrong verdicts can be much more frequent than 2.5%. In simulations
  with 40 cases that pass about half of the time, a correlation of 0.1 between the results of one launch
  gave about a third wrong verdicts for each side at a loss of exactly the margin. A correlation of 0.01
  gave about 3%, already a little above the limit. The standard rule has the same problem. A service
  that fails only while the new version runs looks like a loss.
- A mean loss that moves from one side of the margin to the other during the campaign.
- Another campaign on the same cases after a look at the first one.
- A minimum pass rate, critical cases and `--cluster round`. ARCI refuses them with this rule.

## Arithmetic

Only whole numbers decide. With `m = a/b`, `T = t + 2`, `G = S_1 + ... + S_N`:

```text
U   = (b - s a) N T
C_i = b (N S_i - G)
M   = max(0, s C_1, ..., s C_N)
X_i = s (d_i b + a) N T - s C_i
W   = max(k U, 2 (U + M))          k = 4 for the stake 1/4, k = 2 for the stake 1/2
F_i = (W + X_i) / W
```

`X_i` is never below `-(U + M)`, so every factor is at least 1/2. Numerators and denominators are
multiplied as whole numbers and compared with 40 exactly. Records show each wealth cut off to six
digits, which is only for reading.

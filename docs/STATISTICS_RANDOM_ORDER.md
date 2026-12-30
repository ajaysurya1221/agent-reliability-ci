# Statistical contract for the check-change rule with a random order

**Status: opt-in.** This rule is selected only by `--rule random-order`. It changes nothing without that
option, and it is never a default. This page is pinned in `FROZEN.sha256` from release 3.16.0. The design
record is [0052](design/0052-random-order-rule.md).

In texts about ARCI, the rule is called **Random Launch Order**. Only the order of the two launches is
random. ARCI does not shuffle the test cases inside a launch.

**What was known when this page was pinned:** the limit for wrong verdicts has a proof, but no outside
specialist had checked it yet. One live test with fresh answers of one model on one project met all pass
marks that we had fixed before. It cannot show the 2.5% itself. Choose the rule if one launch of a round
can have a bad moment. [Which rule to use](recipes/check-change.md#which-rule-to-use) compares it with the
others.

The rule asks the same question as the standard one: is the mean loss below or above one margin? In each
round, a random draw decides which version runs first. This rule uses that draw. So its error limit can
also hold if one launch of a round has better or worse conditions than the other one, even if this hits
many cases at once. A **case** is one task of your list.

An outage can break this limit. The loss has to stay on the same side of the margin in good and in bad
conditions. If a service is down and everything fails, that is often not so, even if only one launch of a
round is hit. The draw also does not help if a service fails that only one version uses. [What is not
covered](#what-is-not-covered) says why.

The price is that the rule needs more rounds than [the rule with case
history](STATISTICS_CASE_HISTORY.md), which is still experimental, when the conditions do not change. The
standard rule is quicker for big losses.

This page has three parts. [The model](#the-model) says when the limit holds. [What a bet may
pay](#what-a-bet-may-pay) has every formula with its rounding, so that you can write a program of your
own that checks and pays the bets. [Why the error limit holds](#why-the-error-limit-holds) is the full
proof.

## What the evidence allows

- **The limit of 2.5% has a proof, if the conditions of [the model](#the-model) hold.** It is on this
  page. It covers each wrong verdict on its own, every number of cases, lost pairs and the rounding of
  the program. It does not use an approximation. Every step was checked again for this page. We also
  wrote a second program for the payments, only from the formulas of this page. It got the bets that ARCI
  had chosen, and it paid each of them in the same way. So it came to the same balances. It is not in the
  repository. Before this page was pinned, the limit was also proved in Lean, a program that checks proofs,
  for 6 to 40 rounds and finitely many hidden states. Lean checks the result and the payments, not every
  sentence here. Those files are not part of release 3.16.0 and will be added after it.
- **The proof does not say how often the rule decides.** That is known only from
  [replays](../bench/random_order/TABLES.md), with recorded and with made-up launches, and from one live
  test. The bets were tuned on made-up campaigns.
- **With recorded launches that hardly go up and down, it needs more launches than the rule with case
  history.** We played whole launches of another project with a margin 3 points away from the real loss.
  The right verdict came in 96.6% of the campaigns, after 43.9 launches on average. The rule with case
  history had 98.9% after 37.1 launches, and the standard rule 75.4% after 42.5.
- **With very few cases, it finds a real loss less often than the rule with case history.** In made-up
  campaigns with 5 cases, a margin of 20 points and 40 rounds, BLOCK was right and came in this share of
  the campaigns:

  | What moves | Case history | Random order |
  |---|---:|---:|
  | nothing | 93.6% | 88.7% |
  | the second launch of each round is harder | 86.0% | 77.4% |
  | good and bad stretches last | 85.2% | 74.7% |
  | each launch has its own moment | 74.5% | 64.8% |

  If nothing moves, the old version passes each case with a chance of 70% and the new one with 30%. So
  the loss is 40 points, which is twice the margin. A good moment makes all cases of a launch easier: 70%
  turns into 81% and 30% into 44%. A bad one turns them into 56% and 19%. In the second line, every
  second launch is a bad moment and every first one is normal. In the third line, each launch keeps the
  moment of the launch before it with a chance of 90%. In the last line, a coin decides for each launch.

  Each number comes from 2,000 campaigns, so it can be about 2 points too high or too low by chance. The
  runs are not in the repository. There were no wrong verdicts in them. The rest of the campaigns had no
  verdict. If nothing had changed and each case passed with a chance of 50%, PASS came in 80% to 90% of
  the campaigns with this rule and in 79% to 93% with the case-history rule. So a very small suite needs
  more cases, or more rounds if you planned fewer than 40.
- **A lost pair can cost much if few cases vary.** [This section](#what-a-lost-pair-can-cost) says how
  much.
- **When the conditions change from launch to launch, this rule has a limit that is proven,** as long as
  the loss stays on the same side of the margin. The rule with case history and the standard rule without
  options have none then. With the option `--cluster round`, the standard rule has [another
  one](#another-rule-with-a-limit-for-bad-moments), which holds under other conditions.

  In made-up campaigns with the margin at the real loss, both verdicts are wrong. In no setting did one of
  them come in more than 1.83% of the campaigns with this rule. The highest number was 4.03% with case
  history and 49.93% with the standard rule.
- **An outage can hide a real loss, even if it hits only one launch of a round.** Then the limit for a
  wrong PASS does not hold. [What is not covered](#what-is-not-covered) has examples with numbers.
- **One live test with fresh answers of a real model met all pass marks that we had fixed before.** [Its
  page](../bench/random_order/live/README.md) has all numbers, and [its
  plan](../bench/random_order/live/PLAN.md) was public before the first call. Four runs of the real
  command gave the right verdict. Then 10 recorded campaigns with a planted loss were judged with 2,000
  newly drawn orders each. With the margin at the loss, a wrong PASS came in 0.86% of them and a wrong
  BLOCK in 0.74%. The standard rule gave a wrong verdict in 35.64%, both kinds together, because its limit
  does not cover conditions that change between the launches.
- **In the live test, the right verdict came less often than forecast.** With the margin 10 points away
  from the loss, it came in 75.92% of the campaigns, after 23.4 rounds on average. The plan had expected
  83.5%, and 80.0% to 86.9% in 99 of 100 tests.
- **The live test leaves much open.** It had one model and one project, and we switched the conditions
  ourselves. So we do not know how often real launches differ so much that this rule is worth its price.
  Nearly all bets in it counted wins (kind 1). Bets on a forecast (kind 2) were rare, and bets that allow
  misses (kind 3) did not come up. So the test says little about them. A rule that is wrong two or three
  times as often could also have passed it.

### Another rule with a limit for bad moments

[The standard rule with `--cluster round`](STATISTICS_CHANGE.md#conditions-and-error-probabilities)
counts each round as one observation. So it also has a proven limit if many cases of a launch fail
together. The conditions of the two limits are different:

| | `--cluster round` | `--rule random-order` |
|---|---|---|
| Cases of a round may influence each other | yes | no |
| It may matter which version runs first | no | yes |
| Bad times may last for several rounds | no | yes, if the loss stays on the same side of the margin |
| The chances of each case may change from round to round | no | yes, on the same condition |
| Rounds | 79 for a PASS, if nothing differs and the margin is 10 points | from 6 to 40 |

[A simple known test](../bench/random_order/KNOWN_TEST.md) stands between the two. It uses the draw like
the random-order rule, and it counts each round as one observation like `--cluster round`. So the cases
may influence each other, and the conditions may change as in the right column. With a margin of 10
points, it needs 36 rounds for a PASS if nothing differs. ARCI does not offer it. In our replays of
recorded launches with a margin 2 to 4 points away from the loss, it never had the right verdict in 40
rounds.

## The model

### In plain words

Each round has two launches of your whole test command, one after the other. A random draw decides which
version goes first.

The first launch can have other conditions than the second one. A service may be slow during the first
one, or a cache may be warm during the second one. Such a thing can hit many cases at once. Before the
draw, nobody knows which version will have the bad half. If the old version gets it, the new one looks
better than it is. If the new version gets it, it looks worse. Both are equally likely. So on average,
the bad half helps no version. What is left is the average of two fair comparisons: the loss in good
conditions and the loss in bad ones. The rule never has to see that there was a bad half.

**But this average has to be on the right side of the margin.** That is so if the loss is above the
margin in good and in bad conditions, or below it in both. A half in which everything fails can break
this. Then both versions fail alike, so there is no loss in that half, and the round shows only half of
the real one.

An example with 20 cases and a margin of 10 points: the old version passes all cases, and the new one
always fails 3. So the real loss is 15 points. In every round, everything fails in the first launch. If
the old version runs first, the new one looks 85 points better. If the new one runs first, it looks 100
points worse. On average that is a loss of 7.5 points, which is below the margin. In 2,000 campaigns like
this, PASS came every time, although the real loss is above the margin.
`tests/unit/change/test_random_order_limits.py` plays 20 of them.

**The bad half must not belong to one version.** If only one version uses the service that fails, the same
version has the bad launch in both orders. Then nothing cancels out, and the draw does not help.

### Exactly

There are `N` cases and up to `K` rounds. In each round, every case gives one pair: the result of the
old and the result of the new version. A result is 1 (pass) or 0 (fail). `diff` is the new result minus
the old one. A **law** says how likely every possible outcome of a round is, for all `N` pairs together.

- **C1, the draw.** In each round a fair coin decides which version runs first. It does not depend on
  anything that happened before, and not on the two laws of C2.
- **C2, two laws for each round.** Before the coin of a round is tossed, there are two fixed laws for
  the results of all `N` pairs: `L+` for the case that the old version runs first, and `L-` for the case
  that the new one does. Then the coin is tossed and the results come from the law that it picked.
- **C3, independence within an order.** In each of the two laws, the `N` pairs are independent of each
  other, all together and not only two by two.
- **C4, the loss.** Let `a+` and `a-` be the expected mean of `diff` over the cases under `L+` and `L-`.
  The **loss** of the round is `-(a+ + a-) / 2`. It is on the same side of the margin in every round,
  whatever happened before. A loss of exactly the margin counts for both sides.
- **C5, a fixed plan.** The cases, the margin, `K` and the rule are fixed before the first evaluated
  launch. Rounds are whole, and none is left out or replaced.

**What may differ.** `L+` and `L-` may have nothing in common. Each case may have its own chances. The
old and the new result of one case may depend on each other. Both laws may change from round to round,
and they may depend on all earlier rounds and also on something that nobody sees, such as the state of a
service. Then C1, C3 and C4 have to hold in each such state. They must not depend on the coin of this
round.

**What the loss means.** The loss is an average over both orders, also if you see only one of them. Say
that the conditions act alike on both versions, and that `D(x)` is the mean loss when both versions have
the conditions `x`. If the first launch has the conditions `x` and the second one has `y`, the loss of
the round is `(D(x) + D(y)) / 2`. This is so because each version meets `x` in one of the two orders and
`y` in the other one. So it is the average of two fair comparisons. If `D(x)` and `D(y)` are on the same
side of the margin, the loss of the round is on that side too, and it does not matter how far `x` and `y`
are apart. If all cases fail under `y`, `D(y)` is 0 and the loss of the round is `D(x) / 2`. If a version
is only worse when it runs second, half of that counts as loss.

**Fresh answers.** A cache that repeats old answers breaks C4. After round 1 the answers are known, so
the loss of the later rounds is that of these answers and no longer the loss of the versions. It can lie
on the other side of the margin. The rule also bets on results that repeat. So run the agent anew each
time.

**Lost pairs.** If a result is missing or errored, the pair is lost. In the model it still has a result
that nobody sees. C3 and C4 are about these results too. Which pairs get lost may depend on everything,
also on the order, on the hidden results and on all other pairs of the round.

### The draw in ARCI

ARCI does not toss a coin in each round. When it builds the rule, it takes 256 random bits from the
operating system and writes them into the rule file as `order_seed`. The order of round `r` is

```text
bit 0 of the first byte of SHA-256( "arci-suite/1 order" + digest of the rule + 0 as 4 bytes + r as 4 bytes )
```

The digest has 32 bytes. It is the SHA-256 that ARCI prints for the rule, and `order_seed` is a part of
it. Both numbers have their highest byte first. If the bit is 0, the old version runs first. The program
is in `src/arci/suite_schedule.py`.

So two campaigns with the same cases, margin and rounds have different orders. A campaign that is
continued or checked later has the same order again, because the seed is in its rule file.

**This stands in for coins.** The proof is about real coins. SHA-256 of random bits is not proven to be
as good as coins. We assume that nothing in your launches can tell the difference. All orders are fixed
before round 1, and you can read them in `plan.json`. That does no harm as long as nothing reacts to
them.

**No order is refused.** Before round 1, ARCI refuses a margin and a number of rounds with which even a
version that never differs could not get PASS. For this it plays two fixed orders and not the drawn one.
Otherwise, somebody who draws again after a refusal would pick the order.

So a plan at the edge can be accepted although PASS is out of reach in the drawn order. With 5 cases that
always pass with both versions, a margin of 2 points and 40 rounds, that was so in 126 of 1,000 draws. In
the others, PASS came in round 40, the last one. With a margin of 2.5 points, it came in round 35 in each
of 200 draws. These runs are not in the repository. The plan names the round, or it says that PASS is out
of reach. If you look at it with `--plan-only` first and then change the margin, the rounds or the
cases, you do not pick an order, because the real run draws its own.

## Notation

- `s` is +1 for the PASS side and -1 for the BLOCK side. Each side has its own account and is computed
  on its own.
- A case **wins** for a side if `s diff = 1` and **loses** if `s diff = -1`. It **ties** if `diff = 0`.
  So for PASS, a win is a case that only the new version passed. **A lost pair is a loss for both
  sides**, everywhere.
- `X_i` is +1 for a win of case `i`, 0 for a tie and -1 for a loss.
- `e` is the order of a round: `+` if the old version ran first, `-` if the new one did. `-e` is the
  other order. In formulas, `own` is the order that the round had, and `other` is the other one.
- `m` is the margin, with `0 < m < 1`.
- `S = 2^14`. Sums of cases are counted in **steps** of `1/S`.
- `P = 2^48`. Money is counted in **units** of `1/P`. All balances and payments are whole numbers of
  units.
- `floor` and `ceil` round down and up to a whole number, also for negative numbers. So `floor(-1/2)` is
  -1.
- `(u)+` is `u` if it is above 0, and else 0. `|M|` is the number of cases in the set `M`.
- `Bin(n, t)` is the number of heads in `n` independent tosses with the chance `t`.

The **offset** of a side is the margin as a sum over all cases, in steps. Each one is rounded down on
its own, so always against the claim of the side:

```text
r = floor(N m S)     for PASS
r = floor(-N m S)    for BLOCK
```

## The two accounts

Each side starts with a balance of `P`. Before a round, it chooses a **bet**, or it keeps its balance.
The bet says for both orders and for every possible result what the side gets back for each unit of its
stake. It is chosen only from the complete earlier rounds.

```text
pay      = what the bet pays, see below. At most 2P.
factor   = cash + floor( (P - cash) pay / P )
balance  = floor( balance * factor / P )
```

`cash` is the part of the balance that is not at risk, a whole number from 0 to `P`. A bet can also be
split in two. Then `share` is the part of the second bet, a whole number from 0 to `P`, and

```text
pay = floor( ( pay of the first bet * (P - share) + pay of the second bet * share ) / P )
```

The **wealth** that ARCI shows is `balance / P`. A side has **crossed** when its balance is at least
`40 P`.

## What a bet may pay

There are three kinds of bets. For each one, this section says when it is **legal** and what it pays.
ARCI checks every bet right before it pays, and it works out all sums and limits from the bet itself. If
a bet is not legal, nothing is paid and the campaign ends with an error. So the way of choosing a bet
can never change what is allowed.

### The payoff R

For whole numbers `a` and `b`:

```text
R(a, b) = 0                                          if b <= 0
R(a, b) = b - a                                      if b > 0 and a <= 0
R(a, b) = 2 E[(b - Z)+]   with  Z ~ Bin(a + b, 1/2)   if a > 0 and b > 0
```

`R(a, b)` is a fraction with a power of 2 below the line. It is large if `a` is small and `b` is large.

### Kind 1: a bet on the number of wins

This bet counts wins and losses in a set of cases. It holds:

- a set `C` of cases that are counted,
- for each order `e` two whole numbers `A_e` and `B_e`,
- and maybe **required wins**: for each order `e` a set `W_e` of cases that have to win in that order.

**It is legal if**

- every `A_e` is 0 or more, and every `B_e` is 1 or more;
- with required wins, `W+` and `W-` have no case in common with `C`, and `B_e - A_e` is 2 or more in
  both orders.

`W+` and `W-` may overlap, and each may be empty.

**Its numbers.** `omitted = N - |C|`.

```text
                          without required wins      with required wins
d                         1                          2
o_e                       omitted, in both orders    |W_e|
offset r'                 r                          r + S ( |W+| + |W-| - omitted )
```

So without required wins, no case outside `C` may lose. With them, the cases of `W_e` have to win, and
all other cases outside `C` are free to do anything.

**The bound of one order.** This is what the bet could bring in that order at most, if the sum of the
expected `X_i` is given. For a real number `y`, a group of `n` cases and the numbers `A`, `B` of one
order:

```text
h(y)  = E[ R(A, B - Z) ]               Z ~ Bin(n, min(-y, n) / n)     if y <= 0
h(y)  = B - A + y + E[ R(B, A - Z) ]   Z ~ Bin(n, min(y, n) / n)      if y > 0
h'(y) = E[ R(A, B - J) - R(A, B - J - 1) ]   J ~ Bin(n - 1, -y / n)   if -n <= y <= 0
```

For a whole number `x` of steps, the bound is enclosed by two whole numbers `LOW(x)` and `HIGH(x)`. They
depend on `|C|` and on `A`, `B`, `o` and `d` of that order:

```text
If o = 0:
    n = |C| without required wins,  n = max(|C|, B) with them
    LOW(x) = floor( P h(x/S) )      HIGH(x) = ceil( P h(x/S) )

If o > 0:
    n = max(|C|, B)      D = d o S
    (1)  x <= -n S - D:           LOW(x) = HIGH(x) = 0
    (2)  else, A = 0 and B = n:   w = B S + x
             w >= d S:            LOW(x) = HIGH(x) = w P / S
             w <  d S:            LOW(x) and HIGH(x) are the floor and the ceil of
                                  d P ( (D + w) / (D + d S) )^(o + 1)
    (3)  else, x >= -c:           LOW(x) = floor( P h(x/S) )      HIGH(x) = ceil( P h(x/S) )
    (4)  else:                    LOW(x)  = floor( floor( P h(-j/S) ) (D + x + i)^o / D^o )
                                  HIGH(x) = ceil(  ceil(  P h(-i/S) ) (D + x + j)^o / D^o )
```

Here `c`, `i` and `j` are whole numbers of steps:

- `c` is the largest `k` from 0 to `n S - 1` with `k = 0` or `d h'(-k/S) <= h(-k/S)`.
- `i` is the largest `k` from `k0 = max(0, -x - D)` to `min(-x, n S) - 1` with `k = k0` or
  `(D + x + k) h'(-k/S) <= o S h(-k/S)`. And `j = i + 1`.

Both conditions are true up to some `k` and false after it. So you can search by halving.

**What it pays.** Take a round with the order `own`. Let `p` be the number of wins and `l` the number of
losses in `C`. The function `offer` takes one more number `t`, which halves the payoff `t` times:

```text
g      = ( (B_own - A_own) - (B_other - A_other) ) S / 2
raw    = floor( P R(A_own - p, B_own - l) / 2^t )
low1   = LOW(-r' - g)  of the own order        high1 = HIGH(-r' - g)  of the own order
low2   = LOW(-r' + g)  of the other order      high2 = HIGH(-r' + g)  of the other order

1. If raw = 0, offer pays 0.
2. If low1 + low2 = 0, it pays P.
3. line = floor( 2 P raw / (high1 + high2) ).  If raw <= low1, it pays line.
4. z = 0. Up to ten times:
       step = floor( ( raw - HIGH(z - r' - g) of the own order ) S / P )
       if step <= 0, stop. Else z = z + step.
5. cap = the larger one of   floor( 2 P low1 / (high1 + high2) )
                     and     2 P - ceil( 2 P (HIGH(-z - r' + g) of the other order) / (low1 + low2) )
6. It pays the smaller one of line and cap.
```

**Without required wins:** if a case outside `C` lost, the bet pays 0. Else it pays `offer` with
`t = 0`.

**With required wins:** let `ties` be the number of ties in `W_own`, and `q` the number of ties in cases
of `W_own` that are not in `W_other`.

```text
1. paid = 0 if a case of W_own lost, else offer with t = ties + q.
2. If W_other has a case that is not in W_own:  paid = the smaller one of paid and 2P - P/4.
3. If q > 0:  paid = P/4 + floor( (paid - P/4) 2^q / 3^q ).
```

### Kind 2: a bet on a forecast for each order

This bet holds one forecast for each order, and for each order a whole number `u_e`: what it pays if the
forecast comes true. There are two forms of a forecast:

- **A list.** A set `U` of cases that must win and a set `F` of cases that are free. All other cases
  must not lose. Its target is `T = |U| - |F|`.
- **A total.** A set `H` of cases and a whole number `b`. The target for the wins minus the losses in
  `H` is `T = 2b - |H|`. All other cases must not lose.

The **gap** says by how much both orders together must miss their targets, if the claim of the side is
false:

```text
gap = 2 r + S (T+ + T-)     in steps
```

Each forecast has a **ceiling** `x_e` in units. For a list with `b = |U|` and `a = N - |U| - |F|`:

```text
x = 0                                                        if gap >= (a + 2b) S
x = ceil( P ( (2 b S - gap) / (2 b S) )^b )                  else, if gap <= b S
x = ceil( P ( ((a + 2b) S - gap) / ((a + b) S) )^(a+b) / 2^b )    else
```

For a total:

```text
x = the larger one of   P - floor( P gap / (2 b S) )   and   P - floor( P gap / (S + gap) )
```

**It is legal if**

- `U` and `F` of each list have no case in common, and `1 <= b <= |H|` for each total;
- `gap > 0`;
- `u+` and `u-` are 0 or more, and

```text
P u+  +  x- u-  <=  2 P^2        and        x+ u+  +  P u-  <=  2 P^2
```

**What it pays,** with the forecast, `u` and `x` of the own order:

- **A list** that comes true pays `u`: every case of `U` won, and no case outside `F` lost. If it does
  not come true, let `q` be the number of ties in `U`. Then it pays

```text
floor( u floor( max(0, x - 1) (2^q - 1) / 2^q ) / P )
```

- **A total** pays 0 if a case outside `H` lost. Else, with the wins and the losses in `H`:

```text
floor( u min( |H| + wins - losses, 2 b ) / (2 b) )
```

### Kind 3: a bet on two lists that allows misses

This bet holds a list for each order, as above, and nothing else. It is legal if `U` and `F` of each
list have no case in common and `gap > 0`. The allowed number of misses `v` and the payment `u` are the
same in both orders:

```text
v  = the largest whole number with  2^v ( 1 - 3 gap / (32 N S) )^N <= 1
x0 = ceil( P 2^v ( ( 1 - 9 gap / (32 N S) )+ )^N )
u  = floor( 2 P^2 / (P + x0) )
```

In the round, count the **misses** of the list of the own order: 1 for each case of `U` that tied, 2 for
each case of `U` that lost, and 1 for each case outside `U` and `F` that lost. The bet pays

```text
floor( u / 2^((misses - v)+) )
```

### The check

So a program that wants to be sure of the 2.5% has to check this, and nothing else:

1. The bet was chosen before the draw and before the results of this round are used.
2. `cash` and `share` are whole numbers from 0 to `P`.
3. The bet, or each of its two parts, is legal as said above.
4. It is paid as above, or less.

## How the bets are chosen

The choice decides how soon a verdict comes. It has no part in the error limit, so this page only
sketches it. The definition is the module `src/arci/random_order_bets.py`. Another way of choosing gives
another rule, with other balances and the same limit.

Before each round, each side looks at the complete earlier rounds:

- **It cannot win any more.** If the balance could not reach `40 P` even if it doubled in every round
  that is left, the side keeps it as it is.
- **The results repeat.** If every case did the same in each round with the same order, the side bets on
  a list for each order (kind 2). It plans backwards from the last round how much it needs for each
  order, and which chance of success it can still pay for. Sometimes it takes kind 3, which survives a
  few misses.
- **Only one order was seen so far, and it repeated.** Then it bets on a list for that order. For the
  other order, the PASS side bets on a list too, and the BLOCK side on a total or on a list.
- **Else** it counts wins (kind 1). It estimates how much the results vary, how much of the difference
  comes from the order, how much money is missing and how many rounds are left. From this it takes the
  four numbers `A_e` and `B_e`. Cases that always win, or that turn around with the order, can become
  required wins. If only 1 to 7 cases ever changed, a small table that is worked out backwards from the
  last round gives `A` and `B`. This bet has two parts, see [what a lost pair can
  cost](#what-a-lost-pair-can-cost).
- **It keeps some cash.** That is usually a small part, and more at the start. After a round in which
  more than half of the pairs were lost, it keeps up to 7/8 for the next round. It keeps none if one
  more round without a gain would be the end.

If many cases stop turning around with the order, the side forgets its forecasts once and learns anew.
Its balance stays.

### What a lost pair can cost

A lost pair is a loss for both sides. So it takes something from the side that is right, too. That never
breaks the limit, but the verdict can come later or not at all.

It costs most if only 1 to 7 cases ever changed. Then the bet from the small table has two parts:

- **The first part counts only the cases that have changed.** It is the stronger one, but it pays nothing
  if any other case loses. One lost pair of a case that never changed is enough for that.
- **The second part counts all cases.** It gets three eighths of the money that is at risk, so that
  something is left after a lost pair.

An example with the margin 1/20: 20 cases, of which 3 vary. In one round nothing changes, but the pair of
one other case is lost. Then 38% of the PASS wealth is left. Without the lost pair the wealth would have
grown by about a third, so this is 29% of what it would be.
`tests/unit/change/test_random_order_engine.py` checks this. The first version of the program put less
on the second part in each round, down to 1/256. There, only about 1% of the wealth was left from round
12 on.

**The weakness is smaller now, but it is not gone.** In made-up campaigns with 12 cases, the margin 1/20
and 40 rounds, 4 cases passed with a chance of 50% in both versions. The other 8 always passed. So
nothing had changed, and no launch had a good or a bad moment. PASS was right and came in this share of
the campaigns:

| Program | Nothing lost | One lost pair |
|---|---:|---:|
| first version | 59.6% | 33% |
| now, with three eighths | 58.0% | 42% |

There were 40,000 campaigns for each number without a lost pair and 10,000 for the others. So the numbers
can be about 0.5 points and 1 point too high or too low by chance. Both programs played the same
campaigns. The lost pair was that of a random case in one of the rounds 3 to 12. These runs are not in the
repository. A larger second part would help more after a lost pair, but then PASS comes less often when
nothing is lost.

## Verdicts

Only complete rounds count. At each round end the first of these applies:

1. **ERROR** if there are more than `ceil(N K / 100)` lost pairs.
2. **BLOCK** if the BLOCK side has crossed: the loss is above the margin.
3. **PASS** if the PASS side has crossed: the loss is below the margin.
4. **INCONCLUSIVE** after round `K`. Before that the campaign goes on.

After a verdict nothing is played any more.

No PASS or BLOCK comes before round 6. A bet pays at most `2 P` for `P`, so a balance can at most double
in a round. After 5 rounds it is at most `32 P`.

Both sides can cross in the same round. Say that the new version loses all of 20 cases in every round,
with the margin 3/20 and 10 rounds. If the same version runs first in all 10 rounds, both sides cross in
round 10. That is so for 2 of the 1,024 possible draws. If both cross, the verdict is BLOCK. That only
takes a PASS away, so the limits hold for both.

`N` goes from 1 to 400 and `K` from 6 to 40. The proof holds for every `N` and `K`. The 400 is there
because the time and the memory of the program were only checked up to it.

## Why the error limit holds

**The claim.** Let C1 to C5 hold. If the loss is at least the margin in every round, PASS comes with a
chance of at most 1/40 = 2.5%. If the loss is at most the margin in every round, BLOCK comes with a
chance of at most 1/40. This is so for every way of choosing legal bets from the earlier rounds.

**The plan.** Take one side whose claim is false, and one round. Fix all that happened before and also
the hidden state of this round. Then the bet is fixed, and so are the two laws. `E+` and `E-` are the
averages over the results under `L+` and `L-`. Steps 1 to 9 show for each kind of legal bet:

```text
(*)     E+[pay] + E-[pay] <= 2 P
```

if no pair is lost. One of the two may be far above `P`. Because the coin is fair, the average pay is
then at most `P`, so on average the balance does not grow. Step 10 adds lost pairs, and step 11 puts the
rounds together.

In steps 1 to 5 and 7 to 9, payments and sums are real numbers, with `P` as 1 unit of money and one case
as 1. The rounding follows in step 6 and at the end of the steps 7 to 9.

### Step 1: what the draw cancels

Let `M_e` be the sum of `E_e[X_i]` over all cases. Because `X_i` is `s diff` of the case, the sum
`M+ + M-` is `s N (a+ + a-)`, which is `-2 s N` times the loss. The claim of the side is false, so `s`
times the loss is at least `s m`. And `r / S` is at most `s N m`, because it was rounded down. Together:

```text
(1)     M+ + M- + 2 r / S  <=  0
```

This is the only thing that we know about the two laws, apart from the independence within each of them.

### Step 2: four facts about R

For all whole numbers `a` and `b`:

```text
(2a)    2 R(a, b) >= R(a - 1, b) + R(a, b - 1)       with "=" if a, b >= 1
(2b)      R(a, b) >= R(a - 1, b - 1)
(2c)      R(a - 1, b) >= R(a, b) >= R(a, b - 1)
(2d)      R(a, b) >= b - a                            if b >= 1
```

*Proof.* For `a, b >= 0`, let `T` be the sum of `a + b` independent fair signs, each +1 or -1. With `Z`
the number of minus signs, `b - a + T = 2 (b - Z)`. So `R(a, b) = E[(b - a + T)+]`. This is also right
if `a = 0`, where it gives `b`, and if `b = 0`, where it gives 0.

Let `a, b >= 1`. Take one sign out of `T`. If it is +1, the rest is `R(a - 1, b)`, and if it is -1, the
rest is `R(a, b - 1)`. That is "=" in (2a). Both use the same `a + b - 1` other signs, but the first one
starts 2 higher, so it is not smaller. `R(a, b)` is the average of the two, and (2c) follows. For (2b),
take two signs out. Their sum has mean 0 and is independent of the rest, and `(u)+` is convex. So
leaving them out cannot make the average larger (Jensen's inequality). (2d) is Jensen's inequality as
well.

If `b <= 0`, all terms in (2a) to (2c) are 0. Now let `a <= 0 < b`, and `z = b - a`. So `z >= 1`. Then
`R(a, b) = z` and `R(a - 1, b) = z + 1`. `R(a, b - 1)` is `z - 1`, or 0 if `b = 1`, so it is at most
`z - 1`. And `R(a - 1, b - 1)` is `z` or 0. All four facts follow. ∎

For a count bet with `A` and `B`, write `U(p, l) = R(A - p, B - l)` for `p` wins and `l` losses in `C`.
So `U` never falls with one more win and never grows with one more loss.

### Step 3: the best that independent cases can do

Take one order, a group of `n` independent cases with `n >= 1`, and let `x` be the sum of their
`E[X_i]`. So `-n <= x <= n`. We show

```text
(3)     E[U(p, l)]  <=  h(x)
```

and that `h` is never negative, never falls, is convex, and grows by at most as much as its argument.

**First make each case one-sided.** Say that case `i` can win and lose. Take the smaller one of the two
chances, and move that much from the win and as much from the loss to a tie. The mean of `X_i` stays. By
(2a), the average of `U` does not fall, whatever the other cases do. Now every case can only win or tie,
or only lose or tie.

**Then remove opposite cases.** Say that one case wins with the chance `u` and another one loses with
the chance `v`, and `u >= v`. Replace them by a case that wins with the chance `u - v` and a case that
always ties. The sum of the means stays. Fix the other cases. Let `G` be the payoff if both tie, `W` if
only the first one wins, `V` if only the second one loses, and `B2` if both happen. Then

```text
old average - new average  =  v ( (1 - u) (W + V - 2 G) + u (B2 - G) )  <=  0
```

because `W + V <= 2 G` by (2a) and `B2 <= G` by (2b). If `v > u`, do the same the other way round. Each
such step leaves one changing case less. So in the end all changing cases have the same direction: they
all lose if `x < 0`, and they all win if `x > 0`.

**The two sequences.** Let `v_j = R(A, B - j)` be the payoff with `j` losses and no win, and
`w_j = R(A - j, B)` the one with `j` wins and no loss. Both are convex in `j`, and two neighbours differ
by at most 1:

- *`v` is convex.* If `A = 0`, `v_j` is `(B - j)+`. Let `A >= 1`. For `j <= B - 2` put `b = B - j`, so
  `b >= 2`. Write all three terms of `v_j - 2 v_{j+1} + v_{j+2}` with the same `A + b - 2` signs, whose
  sum is `T`, and with 2, 1 and 0 more signs. With `c = b - A + T`, the average over the additional
  signs is one quarter of `(c + 2)+ - 2 (c)+ + (c - 2)+`. `c` is even, so this quarter is 1/2 if `c = 0`,
  and else it is 0. `c = 0` means that exactly `b - 1` of the `A + b - 2` signs are minus. So

  ```text
  (4)   v_j - 2 v_{j+1} + v_{j+2}  =  2^-(A + k) (A + k - 1 choose k),     k = B - 1 - j,  j = 0 .. B - 1
  ```

  For `j = B - 1` it is `v_{B-1} = R(A, 1) = 2^-A`, which fits too. From `j = B` on, everything is 0. So
  all second differences are 0 or more.
- *`w` is convex.* `T` and `-T` have the same law, and `(u)+ - (-u)+ = u`. So
  `R(a, b) - R(b, a) = b - a` for `a, b >= 0`, and

  ```text
  (5)   w_j = B - A + j + R(B, A - j)
  ```

  This is also right for `j >= A`, where the last term is 0. The last term is a sequence of the first
  kind with `A` and `B` exchanged, or it is 0 throughout if `A = 0`. So it is convex.
- *The differences.* If one fair sign is set to -1 in place of being tossed, `R` changes by at most 1,
  because the sum changes by 1 on average and `(u)+` changes by at most as much as `u`. On the axes, the
  formulas show it directly. So `v_j - v_{j+1}` is between 0 and 1, and by (5) so is `w_{j+1} - w_j`.
- *They fit together at 0.* `w_1 - w_0 = v_0 - v_1`, by the "=" in (2a), or directly if `A = 0`. This
  number is above 0. If `A = 0` it is 1. Else it is half of the average of `(y + 2)+ - (y)+`, where `y`
  is `B - A - 1` plus `A + B - 1` signs, and `y + 2` is `2 B > 0` if all signs are plus.

**Equal chances are the worst.** This part is a known theorem of Hoeffding (1956), see [where the ideas
come from](#where-the-ideas-come-from). Here is a proof for our case. Now `x <= 0`, say, and each case
loses with a chance `t_i`. The `t_i` add up to `-x`. Pick two cases and fix the others, with `j` losses
among them. The average payoff is

```text
v_j + (t_1 + t_2) (v_{j+1} - v_j) + t_1 t_2 (v_j - 2 v_{j+1} + v_{j+2})
```

If we make the two chances equal and keep their sum, the product grows, and the last bracket is 0 or
more. So the average does not fall. Among all ways to split `-x` that give the largest average, take the
one with the smallest sum of squares. It exists, because the set of splits is closed and bounded. All
its chances are equal, else the step above would make the sum of squares smaller. So the largest average
is that of `Bin(n, -x/n)` losses, which is `h(x)`. For `x >= 0` it is the same with `w`, and (5) gives
the second line of `h`. That is (3).

**The shape of h.** For any sequence `s_j`, the average of `s_Z` with `Z ~ Bin(n, t)` has the slope
`n E[s_{J+1} - s_J]` in `t`, with `J ~ Bin(n - 1, t)`. So for `x < 0` the slope of `h` is
`h'(x) = E[v_J - v_{J+1}]`, and for `x > 0` it is `E[w_{J+1} - w_J]`. Both are between 0 and 1. If you
take the slope again, the second differences appear, so `h` is convex on each side. At 0 the two slopes
are equal. So `h` is convex on `[-n, n]`, it never falls, and it grows by at most as much as its
argument. Between `-n` and `n`, `h'` is above 0, because `J = 0` has a chance above 0.

Outside of `[-n, n]`, the formulas of `h` go on with a constant on the left and with the slope 1 on the
right. This keeps all these properties.

### Step 4: cases that are not counted

Now a count bet that does not count all cases. Give each omitted case a **threshold** `t_i` and a
**weight**:

| Case | Threshold | Weight for win, tie, loss |
|---|---:|---|
| must not lose | 0 | 1, 1, 0 |
| required win in this order | 1 | 1, 1/2, 0 |
| free | -1 | 1, 1, 1 |

Let `U*` be `U(p, l)` times all these weights, and `T_e` the sum of the thresholds. So `T_e = 0` without
required wins, and `T_e = 2 |W_e| - omitted` with them. We look for a bound `H0` on the average of `U*`
that depends only on `y = M_e - T_e`.

Add cases that always tie to the group `C`, until it has `n` cases, with `n` as in [the
formulas](#kind-1-a-bet-on-the-number-of-wins). They change neither the payoff nor the sum of means. Let
`x` be the sum of the means in `C`, and `c` the sum of the means of all omitted cases. So
`y = x + c - T_e`.

**If `o = 0`,** all omitted cases are free or there are none. All weights are 1, and `c >= T_e`. So
`E[U*] <= h(x) <= h(y)`. Take `H0 = h`.

**Let `o >= 1`.** Then `n >= B`, so `h(-n) = v_n = 0`. For an omitted case that is not free, let
`1 - p_i` be the average of its weight. Then

```text
t_i - E[X_i]  <=  d p_i
```

For the threshold 0, the left side is at most the chance of a loss, which is `p_i`, and `d = 1`. For the
threshold 1, `1 - E[X_i]` is exactly `2 p_i`, and `d = 2`. For a free case, `t_i - E[X_i] <= 0`. So the
shortfall `f = (T_e - c)+` is at most `d` times the sum of the `p_i`, and at most `D0 = d o`. The cases
are independent, and a geometric mean is at most the arithmetic mean. So

```text
(6)     E[U*]  <=  h(x) * product of (1 - p_i)  <=  h(x) (1 - f / D0)^o
```

If `f > 0`, then `x = y + f`. So the bound we need is about the largest `h(y + u) (1 - u / D0)^o` over
all possible shortfalls `u`. It has to be convex in `y`, and for that we need one more fact.

**The cut.** Let `y*` be the smallest `y` in `(-n, 0]` with `d h'(y) <= h(y)`. We show that it exists,
that `d h' <= h` everywhere from `y*` to `n`, and that `h' / h` never grows from `-n` to 0.

- *`v_{j+1} / v_j` never grows with `j`,* as long as `v_j > 0`. If `A = 0` the ratio is
  `(B - j - 1) / (B - j)`. Let `A >= 1`. The second differences (4) have the ratios
  `(A + k) / (2 (k + 1))` from `k` to `k + 1`, and these never grow with `k`. So, read in the direction
  of `j`, the second differences `s_j` also have ratios `s_{j+1} / s_j` that never grow. Now sum from
  the right, `S_j = s_j + s_{j+1} + ...`. The number `S_j / s_j` is a sum of products of such ratios, so
  it never grows with `j`. Then `S_{j+1} / S_j = 1 - s_j / S_j` never grows either. Summing from the
  right once gives `v_j - v_{j+1}`, and twice gives `v_j`.
- *`h' / h` never grows.* Let `t = -y / n` be in `(0, 1)` and `J ~ Bin(n - 1, t)`. Let `rho` be
  `E[v_{J+1}] / E[v_J]`. This is an average of the ratios `v_{j+1} / v_j`, with weights in proportion to
  `v_j P(J = j)`. If `t` grows, the larger `j` get relatively more weight, so `rho` never grows with
  `t`. A binomial number with `n` tosses is `J` plus one more toss, so
  `h = (1 - t) E[v_J] + t E[v_{J+1}]`, and

  ```text
  h' / h  =  (1 - rho) / (1 - t (1 - rho))
  ```

  This never falls if `t` grows, so it never grows with `y`.
- *Near `-n` it is as large as you like,* because `h` is a polynomial there that is 0 at `-n` and
  positive right of it.
- *At 0, `d h'(0) <= h(0)`.* If `d = 1`, `h(0) - h'(0) = v_1 >= 0`. If `d = 2`,
  `h(0) = R(A, B) >= B - A >= 2` by (2d), and `h' <= 1`.
- *From 0 to `n`.* If `d = 2`, `h(y) >= h(0) >= 2`. If `d = 1`, (2a) gives `w_{j+1} <= 2 w_j`, so
  `h'(y) = E[w_{J+1} - w_J] <= E[w_J] <= h(y)`.

So `y*` exists, `y* > -n`, and `d h'(y*) <= h(y*)`.

**The bound.** Let `hl(y)` be `h(y)` up to `y*`, and from there on the straight line that touches `h` at
`y*`. So `hl <= h`, because `h` is convex. And `hl` is never negative, never falls, is convex, and grows
by at most as much as its argument. Put

```text
(7)     hm(y) = the largest  hl(y + u) (1 - u / D0)^o  over 0 <= u <= D0
        H0(y) = h(y)  if y >= y*,       H0(y) = hm(y)  if y < y*
```

For each fixed `u`, the term in (7) is a function of `y` with the four properties of `hl`, because the
bracket is between 0 and 1. The largest of such functions has them too. So `hm` has them.

From `y*` on, `d hl' <= hl`: the slope stays and `hl` does not fall. If `d hl'(z) <= hl(z)` at
`z = y + u`, then the term in (7) does not grow with `u`, because its slope in `u` is
`(1 - u / D0)^(o-1)` times

```text
hl'(z) (1 - u / D0) - hl(z) / d   <=   0
```

So if `y >= y*`, the largest term is the one with `u = 0`, and `hm(y) = hl(y) <= h(y)`. If `y < y*`, the
term with `u = 0` gives `hm(y) >= hl(y) = h(y)`. So `H0` is the larger one of `h` and `hm` everywhere,
and it has the four properties too: **it is never negative, never falls, is convex, and grows by at most
as much as its argument.**

**It is a bound.** If `f = 0`, then `x <= y`, and (6) gives `E[U*] <= h(x) <= h(y) <= H0(y)`. Let
`f > 0`, so `x = y + f`.

- If `x <= y*`, then `y < y*` and `h(x) = hl(x)`. So (6) is one of the terms of `hm(y)`.
- If `x > y*`, make `u` smaller, from `f` down to `(y* - y)+`. As above, but with `h` in place of `hl`,
  the term `h(y + u) (1 - u / D0)^o` does not fall on the way, because `d h' <= h` from `y*` to `n`. If
  we arrive at `u = 0`, the term is `h(y)`, and `y >= y*`. Else we arrive at `y + u = y*`, where
  `h = hl`, and the term is one of the terms of `hm(y)`, and `y < y*`.

So in all cases

```text
(8)     E_e[U*]  <=  H0_e(M_e - T_e)
```

### Step 5: put the two orders together

Now both orders. Let `T0 = (T+ + T-) / 2`. It is 0 without required wins, and `|W+| + |W-| - omitted`
with them. So `r' / S = r / S + T0`. Let `g_e` be half of `(B_e - A_e) - (B_-e - A_-e)`, so
`g+ + g- = 0`. Put

```text
H_e(z) = H0_e(z - r'/S - g_e)          z_e = M_e - T_e + r'/S + g_e
```

Then `E_e[U*] <= H_e(z_e)` by (8). And by (1)

```text
(9)     z+ + z-  =  M+ + M- - 2 T0 + 2 r'/S  =  M+ + M- + 2 r/S  <=  0
```

So if one order is good for the side, the other one is at least as bad. The numbers `g_e` cancel. Any
other choice would be allowed as well.

Let `C_e = H_e(0)` and `Q = C+ + C-`. First let `Q > 0`. The ideal payment for the raw payoff `u` in the
order `e` is

```text
(10)    G_e(u) = (2 / Q) u                                              if u <= C_e
        G_e(u) = (2 / Q) * the smaller one of  u  and  Q - H_-e(-z)     if u > C_e, where H_e(z) = u
```

For `u > C_e` there is exactly one such `z`, and it is above 0. This is because `H_e` is convex, never
falls and gets as large as you like, so it grows strictly wherever it is above its smallest value.

**`G_e` never falls, is concave, and is between 0 and 2.** The number `z` that belongs to `u` is an
increasing and concave function of `u`, because `H_e` is increasing and convex there. `Q - H_-e(-z)`
never falls and is concave in `z`. So it is a concave function of `u` that never falls, and so is the
smaller one of it and `u`. For `u > C_e`, the second line lies between `(2 / Q) C_e` and `(2 / Q) u`,
because `H_-e(-z) <= C_-e`. So it joins the first line at `C_e` without a jump. Its slope there is not
above `2 / Q`, which is the slope of the first line. So `G_e` is concave as a whole. It is at most 2,
because `H_-e` is not negative.

**The sum is at most 2.** By Jensen's inequality, `E_e[G_e(U*)] <= G_e(E_e[U*]) <= G_e(H_e(z_e))`. All
these functions never fall. So we may raise `z+` or `z-` until (9) is an equality. Then one order has
some `z >= 0`, and the other one has `-z`. Call the first one `e`. Then

```text
G_e(H_e(z))    <=  2 - 2 H_-e(-z) / Q
G_-e(H_-e(-z))  =      2 H_-e(-z) / Q
```

The first line is (10) if `H_e(z) > C_e`. If `H_e(z) = C_e`, the left side is
`2 C_e / Q = 2 - 2 C_-e / Q`, and `H_-e(-z) <= C_-e`. The second line is right because
`H_-e(-z) <= C_-e`. Together:

```text
(11)    E+[G+(U*)] + E-[G-(U*)]  <=  2
```

If `Q = 0`, `offer` pays at most 1 in both orders, as step 6 shows. So (11) holds then too.

**The idea behind (10).** Nobody knows how the limited sum in (9) splits between the two orders. A [known
way out](#where-the-ideas-come-from) is to keep one account for each possible split and to count the
smallest one. (10) does the same with the bets of a single round. Take the split with `z` in the order `e`
and `-z` in the other one. Draw a straight line that touches `G_e` at `H_e(z)`, and one that touches
`G_-e` at `H_-e(-z)`. Neither line falls, and neither is below 0. Together they are a fair bet for this
split, because their values at the two points add up to at most 2. `G_e` is concave, so it is the smallest
of all lines that touch it. So for every split, (10) pays at most what a fair bet for this split pays.

### Step 6: the whole numbers of `offer`

**`LOW` and `HIGH` enclose the bound:** `LOW(x) <= P H0(x/S) <= HIGH(x)`. If `o = 0`, or in the lines
(1) and (3) of the definition, this is clear: in line (1), `y + u <= -n` for all `u`, so `hm(y) = 0`. In
line (3), `x/S >= y*`, because the condition for `c` is `y* <= -k/S`.

*Line (4).* Here `x/S = y < y*` and `y > -n - D0`. The slope of the term in (7) has the same sign as

```text
(D0 + y - z) h'(z)  -  o h(z),         z = y + u
```

So it is positive as long as `h'/h` at `z` is larger than `o / (D0 + y - z)`. `h'/h` never grows with
`z`, and the other number grows strictly. At the left end, `z = max(y, -n)`, the first one is larger: at
`z = y < y*` it is above `1/d = o/D0`, and near `-n` it is as large as you like. At the right end,
`z = min(y*, y + D0)`, the second one is larger. So the largest term is at exactly one point `z` in
between, and the condition for `i` says that `-k/S` is at or right of this point. So
`-j/S <= z <= -i/S`. The largest term is

```text
h(z) ( (D0 + y - z) / D0 )^o
```

`h` never falls. So `h(-j/S) <= h(z) <= h(-i/S)`. And `D0 + y - z` lies between `(D + x + i) / S` and
`(D + x + j) / S`. That gives `LOW` and `HIGH`, with each factor rounded in the safe direction. The same
argument shows that the condition for `i` is true up to some `k` and false after it. For `c` it follows
from step 4.

*Line (2).* If `A = 0` and `n = B`, then `h(z) = B + z` for `z >= -B`. So `y* = d - B`. For `y < y*` the
point above solves `D0 + y - z = o (B + z)`, so `B + z = (D0 + B + y) / (o + 1)`. The bracket `1 - u/D0`
is then `(B + z) / d`. So the largest term is `d ((B + z) / d)^(o+1)`, and with `D0 + d = d (o + 1)`
this is the formula in line (2).

**`offer` pays at most `P G_e(U*)`.** Without required wins or with them, `raw / P` is at most `U*`: a
tie of a required win halves `U*` once. (`q` further halvings come in step 7.) Because `G_e` never
falls, it is enough to show that `offer` pays at most `P G_e(u)` for `u = raw / P`. Let `z` here be in
units of cases, so `z/S` for the `z` of the program. The arguments `-r' - g` and `-r' + g` belong to
`H_e(0)` and `H_-e(0)`, because `S g_-e = -g`. So `low1 <= P C_e <= high1`, and so on. If
`low1 + low2 > 0`, then `Q > 0`.

- *If `raw = 0`* it pays 0. *If `low1 + low2 = 0`* it pays `P` or 0. Both orders have the same two
  numbers in this test, only exchanged, so then both pay at most `P`, and (*) holds for this bet without
  (10).
- *`line`* is at most `P (2 / Q) u`, because `high1 + high2 >= P Q`. If `u <= C_e`, this is enough. That
  covers `raw <= low1`.
- *If `u > C_e`,* let `z*` be the point with `H_e(z*) = u`. `offer` pays at most `line`, so we only need
  that `cap` is at most `P (2 / Q) (Q - H_-e(-z*))`. The first number in `cap` is at most
  `P (2 / Q) C_e`, and `C_e <= Q - H_-e(-z*)`. For the second one, look at the search in line 4 of
  `offer`. It starts at `z = 0` with `H_e(0) = C_e < u`. Each step is at most `u - H_e(z)`, and `H_e`
  grows by at most as much as its argument. So `H_e(z) <= u` stays true, and `z <= z*`, also if the
  search stops after ten steps. Then `H_-e(-z) >= H_-e(-z*)`, and `Q` is at least `(low1 + low2) / P`.
  So the second number is at most `2 P - 2 P H_-e(-z*) / Q`. The quotient is rounded up before it is
  taken away, so this rounding is safe too.

So without required wins, (*) holds for kind 1.

### Step 7: required wins that turn into ties

A win can be required in one order alone, because the case has turned around with the order so far. If
the disturbance goes away, many such cases tie together. The bet pays something for that.

In the order `e`, call the cases that are in `W_e` and not in `W_-e` **marked**. Let `q` be the number
of marked cases that tie, and `beta = (2/3)^q`. Let `a_e` be 1/4 if there are marked cases in the order
`e`, and else 0. Let `V` be like `U*`, but a tie of a marked case has the weight 1/4 and not 1/2. That
is the additional halving for each marked tie. The bet pays, apart from rounding,

```text
(12)    beta * the smaller one of  G_e(V)  and  2 - a_-e,     plus    (1 - beta) a_e
```

**The averages.** For a marked case that wins with the chance `p` and ties with the chance `t`, the
average of its factor in `beta` is `1 - t/3`. The average of this factor times its weight in `V` is
`p + (2/3) (1/4) t = p + t/6`. In `U*` the average of its weight is `p + t/2`. And

```text
(1 - t/3) (p + t/2) - (p + t/6)  =  (t/3) (1 - p - t/2)  >=  0
```

All cases are independent, so the products can be averaged one by one, and
`E_e[beta V] <= E_e[beta] E_e[U*]`. Let `b_e = E_e[beta]`, which is above 0. Now weigh every result with
`beta / b_e`. This is a law too, and under it the average of `V` is at most `E_e[U*] <= H_e(z_e)`. The
smaller one of `G_e` and a constant is concave and never falls. So by Jensen's inequality under this
law, the average of (12) in the order `e` is at most

```text
b_e g_e + (1 - b_e) a_e         with  g_e = the smaller one of  G_e(H_e(z_e))  and  2 - a_-e
```

**The sum of both orders.** It is linear in `b+` for fixed `b-` and the other way round. So it is
largest if each of them is 0 or 1. If both are 1, it is `g+ + g- <= 2` by step 5. If one is 1 and the
other one is 0, it is `g_e + a_-e`, which is at most `2 - a_-e + a_-e = 2`. If both are 0, it is
`a+ + a- <= 1/2`. So the sum is at most 2. If `low1 + low2 = 0`, which is always so if
`Q = 0`, `offer` pays at most `P`. Then take `g_e <= 1` in place of (10), and the same four cases give
the same result.

**The program** does this with whole numbers. `offer` with `t = ties + q` pays at most `P G_e(V)`, by
step 6. The next two lines are (12) with `P a_e = P/4`. If a required win was lost, `V = 0` and only the
second part of (12) is left. The last division rounds down, also if the number is negative. If `q = 0`,
`beta` is 1. So (*) holds for all bets of kind 1.

### Step 8: forecasts

Let `T_e` be the target of the forecast in the order `e`, and `z_e = (T_e - M_e)+` by how much the true
sum of means misses it. Write `L = gap / S`. By (1), `T+ + T- - M+ - M- >= L`, so

```text
(13)    z+ + z-  >=  L  >  0
```

The forecast bets have a score between 0 and 1 for every result. We need a function `phi` with

```text
(14)    E_e[score]  <=  phi_e( the smaller one of z_e and L )
```

that is convex and never grows, with `phi_e(0) = 1`.

**A list: the chance that it comes true.** Let `b = |U|`, let `a` be the number of cases that must not
lose, and `c = a + 2b`. Then `c = N + T_e`, so `z_e <= c`. Put

```text
phi(z) = 1                                         if z = 0
phi(z) = (1 - z / (2b))^b                          if 0 < z <= b
phi(z) = 2^-b ( (c - z) / (a + b) )^(a+b)          if b < z < c
phi(z) = 0                                         if z >= c and z > 0
```

*Its shape.* The two powers are convex and never grow. At `z = b` both are `2^-b` with the slope
`-2^-b`. At `c` the last one ends at 0, and the slope can only get larger there. At 0, a convex function
may jump down. If `b = 0` or `a = 0`, one of the ranges is empty or both formulas are the same.

*It bounds the chance.* Let `q_i` be the chance that case `i` keeps its forecast, and `t_i` its
threshold: 1 in `U`, -1 in `F`, else 0. Because `X_i` is at least `t_i` with the chance `q_i` and else
at least -1, `E[X_i] >= (1 + t_i) q_i - 1`. Summed up,

```text
(15)    sum of (1 + t_i) (1 - q_i)  >=  z          over the a + b cases that are not free
```

The list comes true with the chance `product of q_i`. A free case has `q_i = 1`.

- If `0 < z <= b`, let `u = 1 - z / (2b)`, which is at least 1/2. Let `q*_i = 1` for the cases that must
  not lose and `q*_i = u` for those in `U`. Then `q_i / q*_i - 1` is at most
  `(1 + t_i) (q_i - q*_i) / (2u)`. In `U` this is an equality. For the others, `q_i - 1 <= 0` and
  `2u >= 1`. The sum of the right sides is at most 0, by (15) and because
  `sum of (1 + t_i) (1 - q*_i) = z`. So the mean of the ratios `q_i / q*_i` is at most 1, and so is
  their product. The product of the `q*_i` is `u^b = phi(z)`.
- If `b < z <= c`, the mean of `(1 + t_i) q_i` over the `a + b` cases is at most `(c - z) / (a + b)` by
  (15). The product of these numbers is `2^b` times the product of the `q_i`. The geometric mean is at
  most the arithmetic mean, and that gives `phi(z)`.

**A list: the score with ties.** Let `J` be the number of ties in `U`. The score is

```text
(16)    1 if the list comes true,  plus  phi(L) (1 - 2^-J)
```

If the list comes true, `J = 0`. So the score is at most 1. For a case of `U`, let `p` be the chance of
a win and `t` of a tie. Replace each tie in `U` by a fair sign. This keeps all means, and the cases stay
independent. So the chance that the list comes true is then still at most `phi(z)`, and in it the case
has the factor `p + t/2`. And

```text
(p + t/2) (1 - t/2) - p  =  (t/2) (1 - p - t/2)  >=  0
```

So the true chance is at most `phi(z) w`, where `w` is the product of the `1 - t/2`, which is `E[2^-J]`.
Together, `E[score] <= w phi(z) + (1 - w) phi(L)`. That is at most the larger one of `phi(z)` and
`phi(L)`, and (14) follows.

**A total.** The score is 0 if a case outside `H` loses, and else the smaller one of 1 and
`(|H| + wins - losses) / (2b)`. Take

```text
phi(z) = the larger one of  1 - z / (2b)  and  1 / (1 + z)
```

It is convex, never grows and is 1 at 0. Let `u` be by how much the sum of the means in `H` misses
`2b - |H|`, and `v` by how much the sum of the means outside is below 0. Neither is below 0,
`u + v >= z`, and `u <= 2b`. In `H`, the average of the score is at most `1 - u / (2b)`, because the
smaller one of two numbers is on average at most each of their averages. Outside, the chances of a loss
add up to at least `v`. The cases are independent, so the chance of no loss is at most
`exp(-v) <= 1 / (1 + v)`. The two parts are independent of each other. So

```text
E[score]  <=  (1 - u / (2b)) / (1 + v)
```

Make `u` and `v` smaller until `u + v = z`. That only makes the right side larger. With `v = z - u`, its
slope in `u` has the sign of `2b - 1 - z`, which does not change with `u`. So it is largest at an end:
`u = 0` gives `1 / (1 + z)`, `u = z` gives `1 - z / (2b)`, and `u = 2b` gives 0. So it is at most
`phi(z)`, and (14) follows because `phi` never grows.

**The payments.** The ceiling `x_e` is `phi_e(L)`, in units and rounded up. The bet pays at most `u_e`
times the score. For a total this is clear, also with the rounding. For a list that does not come true,
`max(0, x - 1) <= P phi(L)`, because `x` was rounded up. So the payment is at most
`u phi(L) (1 - 2^-J)`.

By (13) we can write `L = t + (L - t)`, with `t` at most `z+` and `L - t` at most `z-`, and both from 0
to `L`. By (14), and because `phi` never grows,

```text
E+[pay] + E-[pay]  <=  u+ phi+(t) + u- phi-(L - t)
```

The right side is convex in `t`, so it is largest at `t = 0` or `t = L`. There it is at most
`u+ + u- x- / P` and `u+ x+ / P + u-`. The bet is legal, so both are at most `2 P`. That is (*) for kind
2.

### Step 9: forecasts that allow misses

Let `m_i` be the misses of case `i`: `t_i - X_i` if that is above 0, and else 0. So it is 0, 1 or 2, and
the misses `Y` of the round are their sum. Then `E_e[Y] >= T_e - M_e`, so `E_e[Y] >= z_e`. For 0, 1 and
2 misses, `2^-m <= 1 - 3m/8`. The cases are independent, and the geometric mean is at most the
arithmetic mean. So

```text
(17)    E_e[2^-Y]  <=  product of (1 - 3 E[m_i] / 8)  <=  Phi(E_e[Y])  <=  Phi(z_e)
        with  Phi(t) = ( (1 - 3 t / (8 N))+ )^N
```

`Phi` is convex and never grows. `L` is below `4 N`, because no target is above `N` and `r / S` is below
`N`. So `Phi(L/4) > 0`. The number `v` is the largest whole number with `2^v Phi(L/4) <= 1`, and it is 0
or more. The score is the smaller one of 1 and `2^(v - Y)`. Its average is at most 1 and at most
`2^v Phi(z_e)`.

Write `L = t + (L - t)` as in step 8. If `t <= L/4`, the sum of the two averages is at most
`1 + 2^v Phi(L - t)`, which is at most `1 + 2^v Phi(3L/4)`. If `L - t <= L/4` it is the same. Otherwise
`t` is from `L/4` to `3L/4`, and the sum is at most `2^v (Phi(t) + Phi(L - t))`. That is convex in `t`,
so it is largest at the ends, where it is `2^v Phi(L/4) + 2^v Phi(3L/4)`. This is at most
`1 + 2^v Phi(3L/4)` too. So

```text
E+[score] + E-[score]  <=  1 + 2^v Phi(3L/4)  <=  1 + x0 / P
```

The bet pays at most `u` times the score, and `u (1 + x0 / P) <= 2 P`. That is (*) for kind 3.

### Step 10: lost pairs

A lost pair has a true result `X_i` that nobody sees. The rule counts it as -1. To count a missing result
as the worst one is a [known idea](#where-the-ideas-come-from). We compare what the bet pays for what we
see with the ideal payment for the true results of the same round. By the ideal payment we mean the one
before any rounding, for which steps 1 to 9 show (*). The first one is never larger,
whatever was lost:

- *Kind 1 without required wins.* `U*` never falls if an `X_i` grows, and neither does `G_e`.
- *Kind 1 with required wins.* If a case of `W_own` was lost, the first part of (12) is 0 for what we
  see. The second part is `(1 - beta) a_e`. With the true results there are at least as many marked
  ties, so this part is at least as large there. If no case of `W_own` was lost, `q` is the same, and
  `V` never falls if an `X_i` grows.
- *A list.* If it comes true with -1 for a lost pair, that case is free, and the list also comes true
  with the true result. If it does not come true, the ideal payment is `u` or `u phi(L) (1 - 2^-J)`, and
  `J` can only be larger with the true results.
- *A total, and kind 3.* The score never falls if an `X_i` grows.
- *If `low1 + low2 = 0`,* the ideal payment has 1 in place of `G_e`, for every result. `offer` pays `P`
  or 0 then, and the rest is as in the first two points.

This holds for every single result of a round. So it does not matter why a pair was lost. The averages
in (*) are over the true results, and so (*) is right for the payments of what we see. The later bets
may use what we see.

### Step 11: all rounds

**One round.** The parts `cash` and `share` are fixed before the draw. A mixture of payments with fixed
parts keeps (*), and cash pays `P` for `P` in both orders. All divisions round down. The coin is fair
and independent of the two laws. So the average factor is at most `P`, given all that happened before
and the hidden state. A side that keeps its balance has the factor `P`. So the new balance is on average
at most the old one. Now take the average over the hidden state. The balance is a whole number of 0 or
more that never grows on average, given what the rule has seen.

**All rounds.** When there is a verdict or an ERROR, both balances are frozen up to round `K`. This
keeps the last sentence true. So the average balance of the side after round `K` is at most `P`, its
start. If the campaign ended with the verdict of this side, its frozen balance is at least `40 P`. A
number that is never negative and has the average `P` is `40 P` or more with a chance of at most 1/40.
So

```text
chance of the wrong verdict  <=  P / (40 P)  =  1/40
```

It does not matter in which round the verdict came, how the campaign was stopped early, or which verdict
is looked at first. An ERROR or the other verdict can only take this verdict away. ∎

The two limits add up. At a loss of exactly the margin both verdicts are wrong, and the chance of either
one is at most 5%.

### Why the way of choosing cannot break the limit

Steps 1 to 10 use nothing about a bet but these two things: it was fixed before the draw and the results
of its round, and it is legal. They do not use that a forecast is likely, that an estimate is good, or
that a plan is the best one. In ARCI, `pay` in `src/arci/random_order_offers.py` checks each bet right
before it pays, and works out the gap, the ceilings and the allowed misses itself. The offset does not
come from the bet either: `Play` in `src/arci/random_order_bets.py` works it out once, before round 1,
from the number of cases and the margin. `advance` in the same file makes both choices before it looks
at the draw and at the results. So a mistake in the choice can cost rounds or a verdict, but not the
2.5%. A mistake in the offset, in the check or in the payment could. These are the formulas above.

## How close the rule comes to the limit

**The limit of 2.5% cannot be much smaller for this rule.** Take one case, 6 rounds and the margin
667/8192. In one order the old version always passes and the new one always fails. In the other order
this happens with a chance of 667/8192, and else it is the other way round. So the loss is exactly the
margin, and BLOCK is wrong. The rule says BLOCK exactly if the old version won all 6 rounds. The chance
of that is `(8859/16384)^6`, or 2.499%.

This is a law that was made to come close to the limit. In the replays, wrong verdicts were [mostly much
rarer](../bench/random_order/TABLES.md).

**An unusual draw can give a PASS that looks absurd.** A wrong verdict of this rule often needs the same
version first in many rounds. Say that the new version loses every one of 48 cases in every round, with
the margin 1/20 and 40 rounds. If the same version runs first in the first 11 rounds, the rule says PASS.
It cannot know whether the version or the place in the round is the reason, and it bets that the results
turn around in the order that it has not seen. That happens in 2 of 2,048 draws, or 0.1%. In all others,
BLOCK comes. This is a part of the 2.5%. It also shows why the order has to be drawn: with the same
version first in every round, this PASS would always come. `tests/unit/change/test_random_order_limits.py`
counts the example.

**A bad first launch, over all orders.** The [contract of the rule with case
history](STATISTICS_CASE_HISTORY.md#what-is-not-covered) has an example in which that rule goes above
its limit. There are 40 cases, and the margin is 5 points. The old version passes all cases and the new
one all but two, so the loss is exactly the margin and both verdicts are wrong. From round 2 on, 24
other cases fail in the first launch of each round, whichever version it is. With 6 rounds, the rule
with case history gives each wrong verdict in 1 of 32 orders, which is 3.1%. The random-order rule gives
none in any of the 64 orders. With 12 rounds, it says PASS in 67 of the 4,096 orders and BLOCK in 64.
That is 1.6% each. `tests/unit/change/test_random_order_limits.py` counts this.

**The payments, against every simple law.** `tests/unit/change/test_random_order_oracle.py` has a second
program for the payments, in exact fractions. For random legal bets on a few cases, it takes every law
whose chances are quarters, with the claim false, and lets an opponent lose pairs after the results are
known. No bet paid more than its stake on average.

## Where the ideas come from

The parts of this rule are known, or they are small steps from known work. This page builds on an earlier
proof for a slower rule, which is not in the repository. That proof names no paper for these steps, so we
looked for the papers afterwards. Numbers of equations and theorems belong to the named arXiv version.

**Known parts:**

- **A new random order in each round, because the conditions change:** Abedi and Brecht (2017),
  "Conducting Repeatable Experiments in Highly Variable Cloud Computing Environments", [doi
  10.1145/3030207.3030229](https://doi.org/10.1145/3030207.3030229), section 3.
- **A proof that rests on the draw, whatever the conditions do (step 1):** Ham, Lindon, Tingley and
  Bojinov (2026), "Design-Based Confidence Sequences", [arXiv
  2210.08639v4](https://arxiv.org/abs/2210.08639v4), theorem 3.2.
- **A fair coin for who goes first, and an account that bets:** Zhang, Zhang and Liu (2026), "Did You Get
  the Reasoning You Paid For?", [arXiv 2611.35912v1](https://arxiv.org/abs/2611.35912v1). They toss the
  coin for each pair of requests and not for a whole launch.
- **Bets that multiply, and a stop at any time (step 11):** Waudby-Smith and Ramdas (2024), "Estimating
  means of bounded random variables by betting", [arXiv 2010.09686v7](https://arxiv.org/abs/2010.09686v7),
  equation 23 and theorem 1.
- **Two opposite verdicts on a new version, with a margin:** Balachandran (2026), "Pay Only for
  Disagreement", [arXiv 2609.17560v2](https://arxiv.org/abs/2609.17560v2). There, the margin counts for
  one of the two verdicts only.
- **The payoff `R` (step 2):** McMahan (2013), "Minimax Optimal Algorithms for Unconstrained Linear
  Optimization", [arXiv 1302.2176v1](https://arxiv.org/abs/1302.2176v1), theorem 1. `R` is the average
  payment at the end if all steps that are left are fair coins. The paper uses such averages for a game
  against an opponent. The link to `R` is our reading.
- **Equal chances are the worst (the end of step 3):** Hoeffding (1956), "On the Distribution of the
  Number of Successes in Independent Trials", theorem 3. We could not open this paper. We read the theorem
  in Pelekis and Ramon (2015), "Hoeffding's inequality for sums of weakly dependent random variables",
  [arXiv 1507.06871v1](https://arxiv.org/abs/1507.06871v1), theorem 2.3.
- **The smallest account over every possible split (step 5):** Spertus, Sridhar and Stark (2024),
  "Sequential stratified inference for the mean", [arXiv
  2409.06680v5](https://arxiv.org/abs/2409.06680v5), equation 2 and section 3.2. They test an average over
  several groups. Nobody knows how it splits between them, so they keep one account for each split, and
  the smallest one counts.
- **A missing result counts as the worst one (step 10):** Bañuelos and Stark (2012), "Limiting Risk by
  Turning Manifest Phantoms into Evil Zombies", [arXiv 1207.3413v1](https://arxiv.org/abs/1207.3413v1).
  They do this with ballots that an audit cannot find.
- **Independent cases or groups of cases, a forecast for each, and a margin for the average only:** Gao
  and others (2026), "Anytime-Valid LLM Leaderboards via Benchmark-weighted and Block-Factorized
  e-Processes", [arXiv 2609.32248v2](https://arxiv.org/abs/2609.32248v2), assumption 1 and equations 4
  and 6. They have no random order, and all their runs must have the same law.
- **Nearly the same purpose:** Chettupalli and Dingari (2026), "Certifying That an Agent Skill Helps",
  [arXiv 2611.40028v1](https://arxiv.org/abs/2611.40028v1). They test if a skill helps an agent, with a
  random order, a margin and bets. Their section 3 shows that such bets can go wrong if one coin decides
  many results at once. Steps 3 to 5 deal with a problem of this kind.

**Small steps that we did not find in print:**

- in step 3, the way from cases that can win and lose to cases that change in one direction only;
- the bounds for cases that are not counted (step 4), and for lists and totals (steps 8 and 9). They use
  the inequality between the geometric and the arithmetic mean, like [the rule with case
  history](STATISTICS_CASE_HISTORY.md#where-the-ideas-come-from);
- in step 5, the smallest bet over every split inside a single round, although a round shows only one
  order. So the split may change from round to round;
- two forecasts for each case, one for each order.

**Where the gain comes from.** It comes from C3: the cases do not influence each other within an order. So
each result counts as evidence of its own. [A simple known test](../bench/random_order/KNOWN_TEST.md) has
the same draw and the same limit of 2.5%, and it does not need C3. It takes one number from each round,
the mean difference over all cases, and bets on it with equation 23 of Waudby-Smith and Ramdas. If the
cases do influence each other, that test still has its limit, and this rule has none.

But that test is slow. With a margin of 10 points and no difference in any round, it needs at least 36
rounds for a PASS. We played it with 40 rounds on recorded launches. This is the share of the right
verdict on miro-mcp-server:

| The margin is | Simple test | Any test without C3, at most | This rule |
|---|---:|---:|---:|
| 2 points away from the loss | 0.0% | 5.7% | 73.1% |
| 3 points away from the loss | 0.0% | 8.8% | 96.6% |
| 4 points away from the loss | 0.0% | 13.3% | 99.8% |
| 10 points away from the loss | 53.3% | 84.6% | 100.0% |

In the study of decafclaw, the simple test had no right verdict at 2 to 4 points either. At 10 points it
had it in 96.2% of the campaigns, after 72.0 launches on average. This rule had it in all of them, after
17.5.

The column in the middle is not played but calculated. There is [a short
proof](../bench/random_order/KNOWN_TEST.md#why-no-such-test-is-much-faster) that no test can do better in
40 rounds if it keeps the 2.5% however the cases of a round influence each other. For a bet on a single
round, theorem 3.1 of Larsson, Ramdas and Ruf (2025), "Testing hypotheses generated by constraints", [arXiv
2504.02974v5](https://arxiv.org/abs/2504.02974v5), shows the reason, as we read it. Without C3, a fair bet
pays at most a straight line in the mean difference, plus an amount that depends only on the order.

**What we claim.** As far as we know, this is a new combination of known parts. It is no new kind of test.
We searched until December 2026 and did not find the whole combination in print. But our search was not
complete, so we may have missed it. When this page was pinned, no outside specialist had checked the
proof.

## What is not covered

**An outage of both launches hides a loss.** An outage is a time in which everything fails. This part and
the next one are about a service that both versions use. If it is down during both launches of a round,
all cases fail with both versions, and the round shows no loss. This is no matter of chance or of the
order. If the real loss is above the margin, C4 does not hold in such a round, and a wrong PASS can come
far more often than in 2.5% of the campaigns. In a made-up example, there are 20 cases, 40 rounds and a
margin of 10 points. The new version always fails half of the cases that the old one passes. In every
second campaign, a service is down the whole time, and then both versions fail everything. Counted over
all campaigns, the loss is 25 points. But PASS comes in every second campaign, in round 8, whatever the
order is. In the others, BLOCK comes in round 7.

The replays have a milder example, with 40 rounds. The new version is worse by twice the margin, and
both versions fail everything in 20 rounds in a row, at a random time. On average over six made-up
suites, a wrong PASS came in 24.9% of the campaigns with this rule, in 55.5% with case history and in
34.3% with the standard rule.

**An outage of one launch hides half of a loss.** Say that one launch of a round fails completely and the
other one is normal. The round then shows a loss for one order and a gain for the other one. On average,
that is half of the real loss, see [what the loss means](#exactly). If the real loss is above the margin
but less than two margins, this half is below the margin. So C4 does not hold, and the limit for a wrong
PASS does not hold either. If the real loss is two margins or more, C4 holds.

We played campaigns with 50 cases, 40 rounds and a margin of 10 points. The old version passes all cases
and the new one always fails 7. So the real loss is 14 points, and BLOCK is right. Each round has the
outage with the chance in the first column, and then everything fails in its second launch:

| Rounds with the outage | Wrong PASS | BLOCK | No verdict |
|---|---:|---:|---:|
| none | 0.0% | 100.0% | 0.0% |
| 1 of 10 | 0.0% | 53.9% | 46.1% |
| 3 of 10 | 0.4% | 14.2% | 85.5% |
| 5 of 10 | 1.0% | 4.6% | 94.4% |
| 7 of 10 | 2.4% | 2.4% | 95.2% |
| 8 of 10 | 8.6% | 1.5% | 90.0% |
| 9 of 10 | 33.9% | 0.8% | 65.3% |
| all | 100.0% | 0.0% | 0.0% |

Each line has 10,000 campaigns, so a number can be up to 1 point too high or too low by chance. A rare
outage hardly ever gives a wrong PASS here, but it often costs the verdict. It is dangerous if the same
launch of the round fails in most rounds, because the rule then learns what to expect in each order.
Other runs, with 1,000 or 2,000 campaigns for each number, show what else matters:

- **How large the loss is** hardly matters here. With 12 points, and with 11 points and 100 cases, the
  numbers were about the same.
- **Which launch fails** matters much. If a coin decided that in each round, a wrong PASS came in at most
  1.8% of the campaigns, even with an outage in every round.
- **How much the results vary by chance** matters too. In the table, nothing varies but the outage. If 3
  of the other cases passed with a chance of 70% in both versions, a wrong PASS came in 99.6% of the
  campaigns with an outage in all rounds, and in 9.2% with one in 9 of 10. With 10 such cases it was
  47.0% and 2.5%. If every case also failed by chance in 1 of 50 runs, it was 0.1% and 0.8%.
- **The other rules** have trouble here too. In campaigns like those of the table, with the outage in 2 of
  10 rounds or more, the standard rule gave a wrong PASS in 44% to 53%. The rule with case history gave it
  in at most 3.8%. So with an outage in nearly every round, that rule is wrong less often than this one.

None of these runs is in the repository, and there is no proof for campaigns with such outages.

**What such outages do not change.** If an outage can hit either version, the limit for a wrong BLOCK
still holds, because a round without any loss is below the margin. BLOCK is wrong if the real loss is not
above the margin. Then half of it and no loss at all are not above it either.

**A service that only one version uses.** The change can be a switch to another model, for example. If one
of the two services is down, everything fails for the same version in both orders. No average over the two
orders can balance that, and C4 is often broken. If the old version is hit, the round shows no loss, and
a PASS can hide even a large one. If the new version is hit, the round shows a loss of everything that the
old version passes, and BLOCK can come although nothing else got worse. So this kind of outage can break
both limits. No rule can tell from the results alone whether the service or the agent failed.

We played campaigns with 50 cases, 40 rounds and a margin of 10 points. The old version passes all cases.
Each round has an outage of one version with the chance in the first column:

| Rounds with the outage | No loss, the new version is hit: BLOCK | A loss of 30 points, the old version is hit: PASS |
|---|---:|---:|
| 1 of 10 | 0.1% | 0.0% |
| 3 of 10 | 26.2% | 5.3% |
| 5 of 10 | 83.2% | 66.0% |
| 7 of 10 | 99.5% | 98.5% |
| 9 of 10 | 100.0% | 100.0% |

Each number comes from 10,000 campaigns in a run that is not in the repository, so it can be up to 1 point
too high or too low by chance. `tests/unit/change/test_random_order_limits.py` plays both cases with a
service that is down in every second round.

**What you can do.** If a service was down, [record the results as
errors](recipes/verdict.md#if-the-judge-can-break) and not as fails. Then the campaign usually ends with
ERROR. If the results were written as fails, ARCI often [names the
launches](recipes/check-change.md#launches-in-which-far-fewer-tasks-passed) in which far fewer tasks
passed. That is only a warning, and it can be missing. Then start one new campaign when the service works
again. A smaller margin does not help by itself. It moves the problem to losses between one and two of the
smaller margins, and an outage of both launches hides every loss.

**Tasks that influence each other.** C3 needs independent cases within each order. Good and bad moments
from outside are fine, because they can be seen as a hidden state that was there before the draw. But
the result of one case must not change the result of another one in the same launch or in the other
launch of the round. Examples are a rate limit that the first cases use up, files or a database that
several cases write to, and a judge that grades many cases in one call. If a hidden state explains why
cases go right or wrong together, C4 has to hold in each such state. [`--cluster
round`](#another-rule-with-a-limit-for-bad-moments) allows cases of one round that influence each other.

An example with 20 cases, 40 rounds and a margin of 10 points: both versions pass all cases, but in each
round the new version fails all of them at once with a chance of 10%. So the loss is exactly the margin,
and PASS is wrong. The rule says PASS in round 8 if none of the first 8 rounds failed. So a wrong PASS
comes in [at least 43.0% of the campaigns](../bench/random_order/KNOWN_TEST.md#cases-that-fail-together).

**A loss that crosses the margin.** If the new version slowly gets worse during the campaign, the loss
is on one side of the margin first and then on the other. The same is true if the loss is there only in
good or only in bad conditions. Then neither verdict counts as wrong in the model, and the limit says
nothing.

**Another campaign on the same cases.** Each campaign has its own 2.5%. If you start again after a look
at the first one, or until you like the answer, the chances add up. The same is true if you [continue
one paused campaign](recipes/check-change.md#pause-and-continue-a-campaign) twice and keep the better
result, or if you build several rule files and pick one by its order.

**A rule file that is used for a second comparison.** The 2.5% is a chance over the draws. A rule file
holds one draw. If you give the same file to `arci verdict` again for another change, the order is the
same again, and there is no new draw. If it is one of the rare orders that lead to a wrong verdict, the
same wrong verdict can come each time. So each comparison needs a rule file of its own, with a seed that
ARCI drew for it alone.

**Anything that reacts to the draw.** The order of all rounds is in `plan.json` from the start. Your
command can see the round and the version in `ARCI_CHANGE_ROUND`, `ARCI_CHANGE_ARM` and the path
`{out}`. If it behaves differently because of the order, or if somebody starts or pauses the campaign to
fit the order, C1 does not hold.

**A draw that is not a real coin.** The order comes from SHA-256 of random bits, see
[above](#the-draw-in-arci). If the operating system gives bad random bits, or if somebody edits or
chooses the seed, there is no limit. `arci verdict` alone cannot see that. It takes every seed that has
the right form.

**Launches that ran in another order.** `arci verdict` gets a rule file and result files. The files do
not say which version ran first. The limit holds only if every round ran in the order that belongs to
the rule file. For a campaign of `arci check-change` that is so.

Also not covered:

- The list of tasks that got worse on their own, which ARCI prints below the verdict. It has [its own
  limit](recipes/check-change.md#tasks-that-got-worse-on-their-own), and it does not look at the order.
- A minimum pass rate, critical cases and `--cluster round`. ARCI refuses them with this rule.
- More than 400 cases. ARCI refuses them before the first evaluated round.

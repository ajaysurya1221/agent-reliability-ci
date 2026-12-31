# Statistical contract for the check-change rule that draws single cases

**Status: opt-in.** This rule is selected only by `--rule random-cases`. It changes nothing without that
option, and it is never a default. This page is pinned in `FROZEN.sha256` from release 3.17.0. The design
record is [0054](design/0054-random-cases-rule.md).

In texts about ARCI, the rule is called **Random Case Draw**. A **case** is one task of your list. A
**pair** is one case, run once with the old and once with the new version.

**What was known when this page was pinned:** the limit for wrong verdicts has a proof, which is on this
page. The program Lean had checked [a proof of the same limit](../bench/random_cases/lean/README.md) step by step, for
the rule with all its rounding. It did not check the Python program or every sentence of this page. No
outside specialist had checked the proof yet, and there was no live test with fresh answers. How often the
rule decides, and after how many pairs, is known only from [replays](../bench/random_cases/TABLES.md).

The rule asks the same question as the standard one: is the mean loss below or above one margin? But it
does not run the whole list in every round. ARCI draws one case at random and tosses a coin for which
version runs it first. After each pair, or after each group of pairs that ran at the same time, it looks
whether the evidence is enough.

Three things make it save runs. It draws the cases more often that can tell it more. It corrects for that
exactly, so no case counts too much. And it uses earlier results of the old version as hints, which can be
wrong without any harm to the limit.

This page has three parts. [The model](#the-model) says when the limit holds. [What a pair
pays](#what-a-pair-pays) has every formula with its rounding, so that you can write a program of your own
that draws the cases and pays the bets. [Why the error limit holds](#why-the-error-limit-holds) is the
full proof.

## The model

### In plain words

A wrong PASS comes in at most 2.5% of the campaigns, and a wrong BLOCK in at most 2.5%, if these
conditions hold. ARCI cannot check them.

1. **The question is fixed before the first pair:** the cases, the margin, the most pairs, how many run at
   the same time, and the old results that you give.
2. **Nobody picks the draw.** ARCI draws a secret random number for each campaign, and all draws follow
   from it. Nobody may choose it, edit it or use it for a second comparison.
3. **Nothing reacts to the draw.** ARCI tells your command which case and which version to run. Apart from
   that, a run must not behave differently because of the draw.
4. **Every run counts.** No run is repeated, left out or replaced.
5. **Pairs that run at the same time do not influence each other.**

**What does not have to be steady.** The chance that a case passes may change from pair to pair, in any
way. It may depend on the time of day, on everything that happened before, and on which run of the pair
comes first. A service may have good and bad moments, also for one of the two runs of a pair. The coin
takes care of that.

**What a verdict then says.** Each moment has a loss of its own: the average over all cases and both
orders of (chance that the old version passes) minus (chance that the new version passes), in the
conditions of that moment. All cases weigh the same, however often ARCI draws them. A PASS is wrong if the
mean of these losses over the pairs of the campaign is the margin or more. A BLOCK is wrong if it is the
margin or less.

So a verdict is about the conditions during the campaign. If everything fails for some time because a
service is down, both versions fail alike, and the loss of that time is really 0 here.

### Exactly

There are `N` cases and a margin `m` with `0 < m < 1`. The campaign has at most `T` pairs. Write `x` for
the new result minus the old result, where a pass is 1 and a fail is 0.

For pair `t`, in this order:

1. ARCI fixes the chance `p(i) > 0` of each case `i`, with sum 1, and what each result would pay. Both
   depend only on the rule file without its seed, and on the results of earlier groups.
2. Nature fixes `2N` laws, one for each case and each order. Each is any law of the two results and of
   whether the pair gets lost. The laws may depend on everything that happened before, on step 1 and on
   hidden chance. They may not depend on step 3. If several pairs run at the same time, the laws of a pair
   may depend on the pairs with a lower number in its group, but not on those with a higher number.
3. The case is drawn with the chances `p`, and the order with a fair coin, independently of each other
   and of everything before.

The **loss of pair t** is

`l(t) = - (1/(2N)) * (the sum of E[x] over the 2N laws)`.

The two sides count a lost pair differently, each one against its own verdict. For the PASS side, `x` of a
lost pair is -1, and for the BLOCK side it is 1.

- PASS after pair `t` is wrong if `(l(1) + ... + l(t))/t >= m`, with lost pairs as the PASS side counts
  them.
- BLOCK after pair `t` is wrong if `(l(1) + ... + l(t))/t <= m`, with lost pairs as the BLOCK side counts
  them.

**Theorem.** Each of these two events has a chance of at most 1/40.

So both together have at most 1/20. If the conditions are steady and no pair can get lost, the loss is one
number. Then only one of the two verdicts can be wrong, unless the loss is exactly the margin.

Condition 3 of the plain list is step 2 here: the laws are fixed before the draw. Condition 5 is the last
sentence of step 2. Condition 4 is needed because a pair that is left out has no place in the sum.

### The draw in ARCI

The proof needs numbers that are drawn at random. ARCI makes them from a seed with SHA-256. So the limit
holds for ARCI as far as such numbers behave like random ones, which nobody has proved for SHA-256.

- `draw_seed` is 256 bits from the random source of the operating system. ARCI draws it after the run that
  lists the cases, and before the first pair. It is a part of the rule file, so the digest of the rule
  contains it.
- For pair `t` and attempt `a`, take the SHA-256 of these bytes: the text `arci-cases/1`, the 32 bytes of
  the rule digest, `t` as 4 bytes and `a` as 4 bytes, both with the highest byte first. Read the result as
  a whole number with the highest byte first.
- **Order:** take attempt 0. If its lowest bit is 0, the old version runs first.
- **Case:** let `R` be the number of all draw tickets. Take as many of the lowest bits as `R - 1` needs,
  first from attempt 1, then from attempt 2, and so on, until the number is below `R`. The case that has
  this ticket is drawn.

Tickets are numbered from 0, group by group. A group here means cases that had the same old results (as ARCI
counts them, at most ten) and the same numbers of pairs, old passes and new passes in this campaign when the
tickets were chosen. Lost pairs do not count. All cases of a group get the same numbers of tickets, but two
groups can have equal numbers too. The groups come in the order of their first case in the rule file. Within
a group, each case has its tickets in one piece, and the cases follow the order of the rule file. For example,
cases 1 and 3 had the same results, case 2 had others, and each of the three gets 2 tickets. Then tickets 0
and 1 belong to case 1, tickets 2 and 3 to case 3, and tickets 4 and 5 to case 2.

**Worked example.** Take 64 zeros as the digest. With 10 tickets, pair 1 draws ticket 0. Its first attempt
gives 13, which is not below 10, so the second one counts. Pair 2 draws ticket 1. With 1,000 tickets, pair
3 draws ticket 109. The new version runs first in pairs 1 to 6, and the old one in pairs 7 and 8.

## What a pair pays

### The accounts

Each side has three accounts. An account `h` has a stake `b(h)`, which is a whole number from 1 to
9,999,999. It says how many ten-millionths of the balance are at stake in each pair. The stakes and the
weights `w(h)`, which are 91, 7 and 2, stay the same for the whole campaign.

All balances are whole numbers. These constants are used:

| Name | Value | Meaning |
|---|---|---|
| `S` | 10,000,000 | unit of the stakes |
| `U` | 2^56 | balance of each account at the start |
| `D`, PASS side | `S - floor(m S)` | price of a stake |
| `D`, BLOCK side | `S + ceil(m S)` | price of a stake |

### The tickets

Before a group of pairs, each case `i` gets whole numbers of tickets, each at least 1:

- `r(i)` draw tickets. With `R` as their sum, the case is drawn with the chance `r(i)/R`.
- `c(h, i)` cash tickets for each account `h`, with the sum `C(h)`. They say how the part of the balance
  that is not at stake is spread over the cases.

The tickets may be any such numbers. ARCI forms the sums itself, so a mistake in the way they are chosen
cannot break the limit.

### The payment

Write `s = 1` for the PASS side and `s = -1` for the BLOCK side. After a pair of case `i` with the
difference `x`, let `X = 1 + s x`. So `X` is 2, 1 or 0. For a lost pair, `X = 0` for both sides. Each
account then changes like this, where `floor` cuts off to a whole number:

```text
kept = floor( U (S - b(h)) c(h, i) R / (S C(h) r(i)) )
won  = floor( U b(h) X R / (D N r(i)) )
V(h) = min( 2^30 U, floor( V(h) (kept + won) / U ) )
```

If several pairs ran at the same time, they are paid one after the other in the order of their numbers,
all with the tickets from before the group.

**Worked example.** Three cases and a margin of 1/10. The draw tickets are 4, 3 and 3, so `R = 10`. Take
one account for each side, with a stake of 5,000,000 for PASS and of 2,000,000 for BLOCK. The cash tickets
are 3, 1 and 1 for PASS, and 1 for each case for BLOCK. Both balances start at 72,057,594,037,927,936. This
is what one pair makes of them:

| The pair | PASS | BLOCK |
|---|---:|---:|
| case 1, both passed | 87,403,192,768,227,403 (1.2130 times) | 58,956,213,303,759,219 (0.8182 times) |
| case 3, the old version passed and the new one failed | 24,019,198,012,642,645 (0.3333 times) | 93,165,374,109,644,199 (1.2929 times) |
| case 2, the new version passed and the old one failed | 112,979,190,652,059,849 (1.5679 times) | 64,051,194,700,380,387 (0.8889 times) |
| case 2, lost | 24,019,198,012,642,645 (0.3333 times) | 64,051,194,700,380,387 (0.8889 times) |

### The verdict

ARCI looks at the end of each group. The **wealth** of a side is the weighted mean of its balances,
divided by `U`. It starts at 1. ARCI compares without a division: a side is there if the sum of
`w(h) V(h)` is at least `40 U` times the sum of the weights. In this order:

1. **ERROR** if the first pair was lost, or three pairs in a row, or more pairs in all than the rule
   allows. Also if almost everything failed for some time ([Outages](#outages)).
2. **BLOCK** if the wealth of the BLOCK side is at least 40.
3. **PASS** if the wealth of the PASS side is at least 40 and there is no suspicion of an outage.
4. Otherwise the campaign goes on. After the last pair, or if the time is over, it ends in
   **INCONCLUSIVE**.

### How the tickets are chosen

The proof does not need this part. It says why the rule is quick.

ARCI keeps six guesses about the change: nothing changed, some cases are broken now, or many cases became
a little worse. Each of them comes in two forms, one that trusts the old results and one that does not. The
results show which guess fits. For PASS, ARCI bets as if nothing had changed, and for BLOCK as if one of
the other guesses were true. A case whose result is uncertain gets more draw tickets, because only such a
case can move a balance by much.

This part uses floating-point numbers, but only operations that give the same bits on every computer. The
functions in `src/arci/case_bets.py` are a part of the format `arci-change/11`. Another way to choose the
tickets needs another format, because `arci change-report` chooses them again from the results.

- **The tickets follow from the rule file without its seed, and from the results in the order of the pair
  numbers.** The order in which runs finish does not matter.
- The first group is a single pair, so a wrong command shows at once. ARCI chooses new tickets at the
  start of a group. If fewer than 21 pairs were done when it chose the last ones, it waits for 3 more pairs
  before it chooses again, and otherwise for 8 more.
- A lost pair counts for this schedule, but ARCI learns nothing from it.

## Why the error limit holds

Take one side, with `s = 1` for PASS and `s = -1` for BLOCK. All chances below are given everything that
happened before the pair, and given the laws of step 2.

### Step 1: one pair

Write `B = b(h)` and `a = B/(S (1 - s m))`. Then one pair multiplies the balance of the account, on
average, by at most

`f = 1 + a s (m - l)`,

where `l` is the loss of the pair, as this side counts lost pairs.

**Proof.** Rounding down and the cap can only lower a balance. So the factor is at most
`(S - B)/S * c(i) R/(C r(i)) + (B/D) * X R/(N r(i))`. The case is drawn with the chance `r(i)/R`, which
cancels `R/r(i)`.

- The first part has the mean `(S - B)/S * (sum of c(i))/C = 1 - B/S`.
- The second part has the mean `(B/D) * (1/N) * (sum over i of the mean of X, over both orders)`. This is
  `(B/D) (1 - s l)`, by the definition of the loss. A lost pair has `X = 0`, which is `1 + s x` for the `x`
  that this side gives it.
- `D` is at least `S (1 - s m)`, because the margin is rounded down for PASS and up for BLOCK. And
  `1 - s l` is not negative. So the second part is at most `a (1 - s l)`.

With `B/S = a (1 - s m)`, the sum is at most `1 - a (1 - s m) + a (1 - s l) = 1 + a s (m - l)`. QED

Here `f` is always positive. The loss is between -1 and 1, so `s (m - l)` is at least `s m - 1`, and `f` is
at least `1 - a (1 - s m) = 1 - B/S`, which is above 0.

Two things are worth a look. The chances `r(i)/R` have dropped out completely: whichever cases ARCI
prefers, the average is over all cases alike. And the cash tickets have dropped out as well.

### Step 2: many pairs

Let `f(h, t)` be this bound for account `h` and pair `t`, and let `W` be the sum of the weights. Look at

`M(t) = (sum over h of w(h) V(h, t) / (U f(h, 1) ... f(h, t))) / W`.

It starts at 1. By step 1, no part of it rises on average, so neither does the sum. The payments inside a
group follow the same argument: they are frozen before the group, and the pairs are paid in the order of
their numbers, so a pair may depend on the ones before it.

`M` is never negative. So the chance that it ever reaches 40 is at most 1/40 (Ville's inequality).

### Step 3: a wrong verdict means that M is at least 40

Say that the verdict of this side is wrong after pair `t`. Then `s (m - mean loss) <= 0`, for the mean over
pairs 1 to `t`. For each account, the product of `f(h, 1)` to `f(h, t)` is at most the `t`-th power of
their mean, because the geometric mean of positive numbers is at most the arithmetic mean. Their mean is
`1 + a(h) s (m - mean loss)`, which is at most 1. So the product is at most 1.

So `M(t)` is at least the wealth of the side, and that is at least 40, because the verdict came. By step 2,
this has a chance of at most 1/40. QED

**This is the place where the stake must stay the same.** With one fixed `a(h)`, the mean of the bounds is
the bound of the mean. If the stake may change from pair to pair, this step fails, and so can the limit.
Take a margin of 1/10, one pair with a loss of 2/10 and then one with a loss of 0. The mean loss is 1/10,
so PASS is wrong. But stake a tenth of the balance in the first pair and nine tenths in the second one.
Then the average balance goes up to `(1 - 1/90) (1 + 1/10) = 979/900` times its start, and such pairs can
come again and again. So ARCI fixes three stakes at the start, and learns only which cases to draw.

### Step 4: what cannot do harm

- **Stopping early.** An ERROR, a time limit, Ctrl-C and the wait after a suspected outage can only take a
  verdict away. They may depend on anything.
- **BLOCK before PASS.** Each limit counts every group end at which its side has 40, also those at which
  the other verdict comes.
- **Bad hints.** The old results are fixed before the first pair, and they are used only to choose stakes,
  weights and tickets. Step 1 to 3 hold for all of these.
- **Learning.** The tickets may depend on all earlier results, because step 1 holds for all tickets.

## Outages

If a service is down, both versions fail, and such pairs look like two versions that never differ. That is
what a PASS looks like. The limit of 2.5% still holds then, in the words of [the model](#the-model): the
loss of that time is 0. But this is not what you want to know. So ARCI looks for outages.

It keeps a number, the suspicion, which starts at 1. A pair in which both versions failed multiplies it by
`1/4 + 3/(4 q)`. Here `q` is about the chance of that, from the earlier results of the case and of all
cases, and it is never taken to be below 1/8. A pair in which at least one version passed divides the
suspicion by 4, but never below 1. Above 16, a PASS waits. At 2^20, the campaign ends in ERROR.

This part can only take a verdict away. It does not find every outage. [The
tables](../bench/random_cases/TABLES.md) show how often it does in made-up suites.

- If nothing works any more, or nearly nothing, it mostly stops the campaign after some ten pairs.
- If about half of the right answers still come, it often sees nothing.
- If only one run of each pair fails, it does not see that. Then the campaign finds half of a real loss.
- If all your cases fail most of the time anyway, two failures are nothing special, and it needs longer.
- A long and strong bad time can look like an outage. Then the campaign ends in ERROR although the service
  still works.

## Where the ideas come from

Most parts of this rule are known. We looked for papers until December 2026. Numbers of sections, equations
and theorems belong to the named arXiv version.

**Known parts:**

- **Draw some cases more often, divide by the chance, and bet:** Shekhar, Xu, Lipton, Liang and Ramdas
  (2023), "Risk-limiting Financial Audits via Weighted Sampling without Replacement", [arXiv
  2305.06884v1](https://arxiv.org/abs/2305.06884v1), section 2. They check the amounts in a list of
  payments. Their proposition 1 says, as our step 1 does, that the way of drawing cannot break the limit.
  Hints that may be wrong are their section 4.
- **Nearly the same purpose:** Zhou, Xie and Liu (2026), "Optimal Labelling Designs for Sequential Decisions
  on Language Model Updates", [arXiv 2611.29416v2](https://arxiv.org/abs/2611.29416v2). They decide if a new
  version of a language model is better, worse or about the same, with a tolerance. They draw the prompts
  with unequal chances, chosen for the quickest growth of a bet, and use forecasts for all prompts. Our cash
  tickets do the work of their forecasts. There, each prompt has one answer of each version, which is made
  once, and a person labels it. So nothing changes with time, and no coin is needed.
- **A promise about an average that moves, for bets with fixed stakes (step 3):** Xu, Wang and Ramdas
  (2021), "A unified framework for bandit multiple testing", [arXiv
  2107.07322v2](https://arxiv.org/abs/2107.07322v2), appendix G, proposition 17. Theirs is for another kind
  of bet. Choe and Ramdas (2023), "Comparing Sequential Forecasters", [arXiv
  2110.00115v6](https://arxiv.org/abs/2110.00115v6), also make a promise about an average that moves.
- **Bets that multiply, and a stop at any time (step 2):** Waudby-Smith and Ramdas (2024), "Estimating
  means of bounded random variables by betting", [arXiv 2010.09686v7](https://arxiv.org/abs/2010.09686v7),
  theorem 1.
- **A fair coin for who goes first, and an account that bets:** Zhang, Zhang and Liu (2026), "Did You Get
  the Reasoning You Paid For?", [arXiv 2611.35912v1](https://arxiv.org/abs/2611.35912v1).
- **Two opposite verdicts on a new version, with a margin:** Balachandran (2026), "Pay Only for
  Disagreement", [arXiv 2609.17560v2](https://arxiv.org/abs/2609.17560v2). There, the margin counts for one
  of the two verdicts only.
- **A missing result counts as the worst one:** Bañuelos and Stark (2012), "Limiting Risk by Turning
  Manifest Phantoms into Evil Zombies", [arXiv 1207.3413v1](https://arxiv.org/abs/1207.3413v1).

**What we claim.** As far as we know, the combination is new: fresh runs of both versions in every pair,
unequal chances for the cases, a coin for the order, a promise about the mean loss when the conditions may
change in any way, two opposite verdicts about one margin, and whole numbers with every rounding inside the
proof. It is no new kind of test. Our search was not complete, so we may have missed it.

## What is not covered

- **A loss that an outage hides,** and a service that only one version uses. If the service of the old
  version is down, a real loss can get PASS. If the service of the new version is down, BLOCK can come
  although nothing else got worse. In the words of the model, both verdicts are right for that time.
- **A single broken case.** The verdict is about the average over all cases. Many cases may never be drawn,
  and one that broke can hide behind the others. The output says how many were compared.
- **Cases that behave differently when they run alone.** The rule runs one case at a time. If a case needs
  another one before it, or if cases disturb each other in your real use, the campaign does not show that.
- **Cases that are not on your list,** and other conditions than those during the campaign.
- **Several campaigns for one change.** Each one has its own limits. With `n` campaigns, a wrong PASS in at
  least one of them has a chance of at most `n` times 2.5%.
- **How long it takes.** The proof does not say that a verdict comes. If many results vary, the number of
  pairs grows about like one divided by the square of the margin. If they hardly vary, it grows about like
  one divided by the margin. So very small margins can need very many pairs. If the real loss is close to the
  margin, there is often no verdict.
- **The numbers of the plan.** `arci check-change --plan-only` says after how many pairs a PASS may come.
  That is a forecast.

# Statistical contract for the check-change interval rule

**Status: opt-in.** This rule is selected only by `--rule interval`. That is
the one further way to select a rule besides the options described in
[the rule v2 contract](STATISTICS_CHANGE.md). Without `--rule`, `arci check-change` behaves as
before. The rule is never a default. This page is not pinned in `FROZEN.sha256` until a
release pins it. The design record is [0030](design/0030-interval-rule.md). Record
[0033](design/0033-interval-rule-after-gate-2.md) says what changed after the Gate-2 study:
the rule was checked on fresh reruns of four hosted models, and it stays opt-in.

The rule reports a lower and an upper limit for the mean pass-rate loss after every complete
round. It blocks when the lower limit reaches one margin and passes when the upper limit
reaches another. It cannot be combined with a floor, critical tasks or `cluster: round`.

## What the evidence allows

Read these before relying on the rule. They are the statements the design record requires
every page about this rule to carry. The three result pages hold more, including limits that
are not repeated here.

Words used here: a **setup** is one agent program with one model and one temperature. A
**wrong statement** is an interval that lies entirely above or entirely below the true loss.
A **planted loss** is a loss made on purpose, by turning a random share of the new side's
passes into fails. **Registered** means fixed in the study's registration before the count.
**Undecided** means neither BLOCK nor PASS by the last round. A **draw** is a campaign of
five rounds built from the rounds a study collected.

- On 120 published reruns of 12 agent setups, the interval's sixteen registered
  wrong-statement shares were between 0.33% and 1.00%. The bound is 2.5%.
- On 500 tasks with five rounds it blocked 1,914 of 2,400 planted 5-point losses (79.75%).
  The released stakes, read the same way, blocked 1,522 (63.42%). **The rule missed the bar
  registered for it** (1,935), and the registered answer of the study is no.
- That comparison is on records an earlier study had already counted. The stake used on 500
  tasks was never run on fresh records.
- On fresh reruns of four setups, all 13 wrong statements (8 and 5 of 800) came from one
  setup. For that setup alone the shares were 8 and 5 of 200 (4.0% and 2.5%), against a bound
  of 2.5%. The other three setups decided almost nothing. Runs that differ from one another
  as a whole are outside the proof. This setup is a hint of that, chosen after the count. It
  is not a finding.
- On 50 tasks with five rounds the rule was undecided on 72.8% of comparisons of an agent
  with its own reruns.
- Planted losses are not real regressions.

The Gate-2 study collected its own reruns: four hosted models from two providers, 96 agent
tasks and 500 tool-calling tasks, 32 of 48 registered rounds, in one span of rounds
registered as about 16 hours. Every registered criterion was met.

- Two identical setups were compared, so the true loss is zero. A draw is a campaign of five
  rounds built from the collected rounds. At 96 tasks 0 of 400 draws claimed a larger loss
  than the true one and 0 of 400 a smaller one. At 500 tasks both counts were also 0 of 400.
  The bound is 2.5% for each kind. These counts use two of the four models, one for each
  provider.
- With planted losses of 2, 5 and 10 points, the largest count of wrong statements was 3 of
  400 draws (0.75%).
- The study's registration says that a clean count does not show much by itself. It is the
  expected result when tasks vary independently within a round. Draws reuse the same 32
  rounds, so a count is an estimate and not a test.
- Three registered checks looked for runs or rounds that move as a whole. None raised a
  flag. They can miss a small shift. A series is the round-by-round totals of one setup, or
  of one pair of identical setups. At 500 tasks a shift of 1 point was not excluded in 1 of
  8 series. At 96 tasks the study could not exclude a shift of 1 point at all.
- The proof holds for tasks that vary independently within a round. Gate-2 does not change
  that condition.
- The study says nothing about other models, other suites or other days.
- On 96 tasks with five rounds the rule blocked a planted 5-point loss in 22.5% and 18.5% of
  draws and was undecided in 77.5% and 81.5%. A paired test with one look blocked more. See
  [How large a suite, and why this rule](recipes/check-change.md#how-large-a-suite-and-why-this-rule).

Sources, on the branches `study/gate-1` and `study/gate-2`:

- [Gate-0 result](https://github.com/ajaysurya1221/agent-reliability-ci/blob/2d55b8e/plan/exec/v2/study/RESULT-gate-0.md)
  (`plan/exec/v2/study/RESULT-gate-0.md` at commit `2d55b8e`);
- [Gate-1 result](https://github.com/ajaysurya1221/agent-reliability-ci/blob/c9d0135/plan/exec/v2/study/RESULT-gate-1.md)
  (`plan/exec/v2/study/RESULT-gate-1.md` at commit `c9d0135`);
- [Gate-2 result](https://github.com/ajaysurya1221/agent-reliability-ci/blob/9b4f9a0/plan/exec/v2/study/RESULT-gate-2.md)
  (`plan/exec/v2/study/RESULT-gate-2.md` at commit `9b4f9a0`).

## Notation

- Tasks are `i = 1..N`. Rounds are `r = 1..K`. `K` is the planned number of rounds.
- In each round every task runs once on the old version and once on the new version. That is
  one **task pair**. `y_old` and `y_new` are 1 for a pass and 0 for a fail.
- `d = y_new - y_old` is -1, 0 or +1. A pair with `d = -1` is a **loss** (old passed, new
  failed). A pair with `d = 0` is a **tie**. A pair with `d = +1` is a **gain**.
- The **loss** of a round is the mean over the `N` tasks of
  `P(old passes) - P(new passes)`, with both probabilities taken given everything in earlier
  rounds. It equals `-mean E[d]`. It is positive when the new version passes less often. A
  loss of 0.05 is five points. Under A2 it is the same number `L` in every round.
- A **margin** is `m = j/200` for a whole number `j` from -199 to 199. The grid step is half
  a point. `tau` is the BLOCK margin (`--block-above`, default `1/50`). `delta` is the PASS
  margin (`--pass-below`, default `1/20`). Both are on the grid, with
  `0 <= tau < delta < 1`.
- The **threshold** is 40. It is `2/alpha` for `alpha = 1/20`.

## The stake

The rule has one stake `q = a/64`. The whole number `a` is

```text
a = max(1, min(32, isqrt(37 * 4096 // (N * K))))
```

So `a` is the largest whole number from 1 to 32 with `a^2 * N * K <= 37 * 4096`, or 1 if
there is none. Hence `1/64 <= q <= 1/2`. Examples: 24/64 for 50 tasks and five rounds, 7/64
for 500 tasks and five rounds, 17/64 for 500 tasks and one round.

The constant 37 stands for `2 ln 40 / v` with a guessed share `v = 1/5` of task pairs that
disagree. The guess affects how often the rule decides. It does not affect the error bound.

`N` and `K` are fixed before any evaluated launch (a run whose outcomes the rule counts), so
the stake is too. The rule file stores it as `stake_64ths`. A rule file whose stored value
differs from the value its `N` and `K` give is refused.

## The two wealths

For each margin `m` there are two wealths. Each starts at 1. Each is the product of one
factor per task pair, over every pair of every complete round so far.

| Wealth at margin `m` | Factor per task pair | Claim when it reaches 40 |
|---|---|---|
| BLOCK side | `1 - q (d + m) / (1 + m)` | the mean loss is above `m` |
| PASS side | `1 + q (d + m) / (1 - m)` | the mean loss is below `m` |

There is one stake, so there is no mixture over stakes. Wealths are read only at complete
round ends.

## Interval and verdict

At a round end:

- `lo_now` is the largest grid margin whose BLOCK-side wealth is at least 40.
- `hi_now` is the smallest grid margin whose PASS-side wealth is at least 40.
- If no grid margin qualifies, that round end has no limit on that side.

The reported limits are running limits. `lo` is the largest `lo_now` so far. `hi` is the
smallest `hi_now` so far. A limit never moves back: `lo` never falls and `hi` never rises. The
interval statement is "the mean loss is above `lo` and below `hi`". A side with no limit makes
no statement. In records the limits are the whole numbers `j`, and -200 and 200 mean "no limit
yet".

The text output gives the limits in points, for example `-6.0 to 5.0 points`. When one or
both limits are missing, the wording is exactly one of:

- `no lower limit yet, at most 6.0 points`;
- `at least 1.5 points, no upper limit yet`;
- `no lower limit yet, no upper limit yet`.

Each round end gives the first result that applies:

1. **ERROR** if the errored pairs so far exceed `max_errored_pairs`, which is
   `ceil(N * K / 100)`.
2. **BLOCK** if `lo >= tau`.
3. **PASS** if `hi <= delta`.
4. **INCONCLUSIVE** at round `K` if none of the above applied. Before round `K`, continue.

The first decision stands and the campaign stops there.

If `lo >= hi` the two limits have crossed. Then at least one of the two statements is false,
so the conditions below probably do not hold. The output says so. The verdict rule is
unchanged.

## Errored pairs

A pair is errored when either arm has an errored or missing result. An errored pair is
scored separately for each side, with the value least favourable to that side's claim:

- `d = +1` on the BLOCK side;
- `d = -1` on the PASS side.

The loss `L` is defined over all `N` pairs of every round, errored or not. For an errored
pair it uses the outcome the pair would have had. If a pair has no outcome at all (a task
that cannot run), `L` is the loss the suite would have if it ran. Lemma 6 shows that the
error bounds still hold and that errored pairs can only widen the interval.

## Assumptions

- **A1. Independent task pairs.** Within a round, and given everything in earlier rounds, the
  `N` values of `d` are jointly independent. The two arms of one pair may depend on each
  other.
- **A2. Steady loss.** The loss is the same number `L` in every round, given everything in
  earlier rounds. Tasks may differ from one another, and one task's pass rates may change
  between rounds, as long as the mean over tasks stays `L`.
- **A3. Whole rounds, fixed in advance.** Every round holds one pair for every task. The task
  list, the pairing, `K`, the stake and the threshold are fixed before any outcome is seen.

With errored pairs, A1 and A2 are read for the outcomes all pairs would have had. Lemma 6
states what that requires.

## Proof

The proof restates two pages for one stake and adds the step for errored pairs. Both are at
commit `c9d0135` on the branch `study/gate-1`:

- [Gate-0 proof](https://github.com/ajaysurya1221/agent-reliability-ci/blob/c9d0135/plan/exec/v2/study/gate-0/PROOF.md)
  (`plan/exec/v2/study/gate-0/PROOF.md`);
- [Gate-1 addendum](https://github.com/ajaysurya1221/agent-reliability-ci/blob/c9d0135/plan/exec/v2/study/gate-1/PROOF-addendum.md)
  (`plan/exec/v2/study/gate-1/PROOF-addendum.md`).

Lemmas 1 to 5 and the theorem assume there are no errored pairs. Lemma 6 removes that.

Throughout, `0 < q <= 1/2`, `d` is -1, 0 or +1, and `m` is any real number with
`-1 < m < 1`. A margin in the proof need not be on the grid. Write `b(d, m)` for the
BLOCK-side factor and `p(d, m)` for the PASS-side factor.

### Lemma 1: every factor is positive

| `d` | BLOCK side `b` | PASS side `p` |
|---|---|---|
| -1 | `1 + q (1 - m) / (1 + m)` | `1 - q` |
| 0 | `1 - q m / (1 + m)` | `1 + q m / (1 - m)` |
| +1 | `1 - q` | `1 + q (1 + m) / (1 - m)` |

- `1 - q >= 1/2`.
- The two entries with `(1 - m) / (1 + m)` or `(1 + m) / (1 - m)` add a positive number to 1.
- `1 - q m / (1 + m) = (1 + m (1 - q)) / (1 + m)`. Since `m > -1` and `1 - q > 0`, the
  numerator is above `1 - (1 - q) = q > 0`.
- `1 + q m / (1 - m) = (1 - m (1 - q)) / (1 - m)`. Since `m < 1`, the numerator is above
  `q > 0`.

So every factor is above 0, and every wealth is positive.

On the grid, over every `a` from 1 to 32, the smallest factors are `25537/25536` (`d = -1`
on the BLOCK side, at `a = 1`, `j = 199`), `599/798` (`d = 0`, at `a = 32`, `j = 199`) and
`1/2` (`d = +1`, at `a = 32`). The PASS side is the mirror image, because
`p(d, m) = b(-d, -m)`.

### Lemma 2: at the true loss, each wealth is a supermartingale

Assume A1 to A3 and let the true loss be `L` with `-1 < L < 1`. Take the margin `m = L`.

Fix a round. Let `mu_i = E[d_i | earlier rounds]` for task `i`. By A2 and A3 the mean of the
`mu_i` over the `N` tasks is `-L`. The `mu_i` may all differ.

BLOCK side:

1. The factor is linear in `d`. So its expected value for task `i`, given earlier rounds, is
   `e_i = 1 - q (mu_i + L) / (1 + L)`. It is the mean of positive numbers, so `e_i > 0`.
2. By A1 the expected value of the product over the `N` tasks is the product of the `e_i`.
3. The mean of the `e_i` is `1 - q (-L + L) / (1 + L) = 1`.
4. A product of `N` non-negative numbers is at most the `N`-th power of their mean (the
   inequality of arithmetic and geometric means). So the product of the `e_i` is at most 1.

So one round multiplies the BLOCK-side wealth at margin `L` by a positive number whose
expected value, given earlier rounds, is at most 1. The wealth starts at 1. It is a
non-negative supermartingale over round ends.

PASS side: the same four steps with `e_i = 1 + q (mu_i + L) / (1 - L)`. The mean is again 1.

Step 4 is an equality only when all `e_i` are equal, that is, when every task has the same
expected difference `mu_i`. When the `mu_i` differ, the product is below 1 and the wealth at
the true loss falls on average. The 2.5% bound holds in both cases.

### Lemma 3: each wealth is monotone in the margin

Fix the outcomes. For every `d`:

- `b` changes with `m` at the rate `-q (1 - d) / (1 + m)^2`, which is at most 0;
- `p` changes with `m` at the rate `+q (1 + d) / (1 - m)^2`, which is at least 0.

All factors are positive (Lemma 1). A product of positive factors that each do not rise does
not rise. So at every round end:

- the BLOCK-side wealth does not rise as `m` rises;
- the PASS-side wealth does not fall as `m` rises.

If the BLOCK side has reached 40 at a margin, it has reached 40 at every smaller margin. If
the PASS side has reached 40 at a margin, it has reached 40 at every larger margin.

### Lemma 4: Ville's inequality

A non-negative supermartingale that starts at 1 reaches 40 at some time, ever, with
probability at most 1/40.

Reason: stop the process at the first time it is at least 40, or at time `R` if that comes
first. The stopped value has expected value at most 1 and is at least 40 on the event that 40
was reached by time `R`. So that event has probability at most 1/40. Let `R` grow.

The bound covers every round end together. It does not depend on how many rounds are looked
at, or on when the campaign stops.

### Lemma 5: the stake is fixed in advance

`a` is a fixed function of `N` and `K`. `N` is the number of registered tasks. `K` is written
into the rule before any evaluated launch. So the stake is fixed before any outcome, as A3
requires. A1 and A2 do not mention the stake.

`K` enters the proof only through the stake. Once the stake is fixed, Lemmas 2 and 4 hold
over all round ends. So stopping before round `K` is covered. A badly guessed `K` can cost
decisions. It cannot cost validity.

### Theorem: the two limits

Assume A1 to A3 and no errored pairs. Let the true loss be `L` with `-1 < L < 1`. Then:

- the probability that, at any round end, a lower limit exists with `lo >= L` is at most
  1/40 = 2.5%;
- the probability that, at any round end, an upper limit exists with `hi <= L` is at most
  2.5%.

So the interval statement is ever false with probability at most 5%. `L` need not be a grid
margin.

Proof. Suppose `lo >= L` at some round end. Then at that or an earlier round end the
BLOCK-side wealth at some grid margin `m >= L` was at least 40. By Lemma 3 the BLOCK-side
wealth at margin `L` at that same round end was at least as large, so it was at least 40. By
Lemmas 2 and 4 this has probability at most 1/40. The PASS side is the same with the
inequalities reversed: `hi <= L` means the PASS-side wealth at some grid margin `m <= L`
reached 40, so the PASS-side wealth at margin `L` did. Add the two for the 5%.

The proof never adds up probabilities over grid margins. A finer grid would cost nothing.

**The ends `L = 1` and `L = -1`.** A mean of `1` over tasks is possible only if every task has
`P(old passes) = 1` and `P(new passes) = 0`. So at `L = 1` every pair is a loss with
probability 1. A lower limit is at most 199/200, so it is below `L` and cannot be wrong. Every
PASS-side factor is then `1 - q`, below 1, so the PASS-side wealth only falls at every margin
and no upper limit exists. At `L = -1` every pair is a gain with probability 1. An upper limit
is above `L`. Every BLOCK-side factor is `1 - q`, so no lower limit exists. So at either end a
wrong statement has probability 0.

### Corollary: the verdict

A BLOCK says the loss is above `tau`. It is wrong exactly when `L <= tau`. A PASS says the
loss is below `delta`. It is wrong exactly when `L >= delta`.

- If `L <= tau`: a BLOCK needs `lo >= tau >= L`. By the theorem that has probability at most
  2.5%. A PASS is not wrong, because `L <= tau < delta`.
- If `L >= delta`: a PASS needs `hi <= delta <= L`. That has probability at most 2.5%. A
  BLOCK is not wrong, because `L >= delta > tau`.
- If `tau < L < delta`: neither verdict is wrong.

Because `tau < delta`, at most one of the two verdicts can be wrong for a given `L`. So a
wrong verdict has probability at most 2.5% whatever the true loss is. This includes
`L = tau`, `L = delta`, `tau = 0`, a loss that is not on the grid, and `L = 1` or `L = -1`.
The order of the checks and the stop at the first decision only remove chances to decide, so
they do not raise the bound.

### Lemma 6: errored pairs

Assume every pair of every round has an outcome it would have had without the error, that a
pair that is not errored shows exactly that outcome, and that these outcomes satisfy A1 and A2
whatever the pattern of earlier errors. Assume A3. Let any mechanism decide which pairs are
errored. It may depend on anything, including the outcomes themselves. Then both 2.5% bounds
of the theorem hold for the observed limits, and so does the corollary.

These are conditions on outcomes that are partly never observed. A campaign's records cannot
check them. An error that changes the outcomes of later rounds is covered only if A1 and A2
still hold for those rounds.

Proof. Call the wealth computed from the outcomes all pairs would have had the *full* wealth.
Call the wealth the rule computes the *observed* wealth.

1. The BLOCK-side factor falls as `d` rises, because `q / (1 + m) > 0`. So at every margin it
   is smallest at `d = +1`. The PASS-side factor rises with `d`, because `q / (1 - m) > 0`.
   So it is smallest at `d = -1`.
2. The observed wealth replaces the factor of each errored pair by that smallest value and
   keeps every other factor. All factors are positive (Lemma 1). So on every path, at every
   round end, at every margin and on each side, the observed wealth is at most the full
   wealth.
3. So the observed wealth reaches 40 only where the full wealth does. The observed `lo_now`
   is at most the full `lo_now`, and the observed `hi_now` is at least the full `hi_now`. The
   same holds for the running limits.
4. So the event "observed `lo >= L` at some round end" is contained in the same event for the
   full limits. The theorem bounds that event by 2.5%. The same holds for `hi <= L`.

Step 2 compares two numbers on the same path. It uses no probability. That is why the error
mechanism is unrestricted. The interval only widens: `lo` can only be lower and `hi` only
higher than without the errors. At the ends `L = 1` and `L = -1` a wrong statement still has
probability 0, because the substituted value on the wrong side is the value every pair has
there anyway.

## Exact arithmetic

Exact whole numbers decide every crossing. No floating-point value decides.

For margin `j/200` and stake `a/64`, each factor is a numerator over a common denominator
`s`:

| Side | `s` | `d = -1` | `d = 0` | `d = +1` |
|---|---|---|---|---|
| BLOCK | `64 (200 + j)` | `s + a (200 - j)` | `s - a j` | `s - a (200 + j)` |
| PASS | `64 (200 - j)` | `s - a (200 - j)` | `s + a j` | `s + a (200 + j)` |

Every numerator and every `s` is positive for every `a` from 1 to 32 and every `j` from -199
to 199. A wealth reaches 40 exactly when `P >= 40 s^n`. Here `n` is the number of pairs and
`P` is the product of their numerators.

The kernel may first compute whole numbers with `P_lo <= P <= P_hi` and
`Q_lo <= 40 s^n <= Q_hi`. Every lower bound is rounded toward zero and every upper bound away
from zero at each shortened multiplication. It answers yes if `P_lo >= Q_hi` and no if
`P_hi < Q_lo`. Otherwise it compares the full whole numbers. So the answer always equals the
full comparison, and two implementations agree.

The limits are found by bisection over `j`. Lemma 3 allows that. A pair budget `N * K` above
100000 is refused.

## Plan check

Before any evaluated launch the plan prints:

- the stake;
- the earliest possible BLOCK round, with every pair a loss;
- the earliest possible PASS round, with every pair a gain;
- the PASS round when every pair ties;
- the largest number of errored pairs with which PASS is still reached by round `K`, when all
  other pairs tie.

These describe outcome patterns that can occur. They are not probabilities.

The campaign is refused if, after `K` rounds with all `N * K` pairs tied, the PASS-side
wealth at `delta` is below 40. With all ties and `delta = dj/200`, that wealth after `n`
pairs is `(1 + a dj / (64 (200 - dj)))^n`.

At the default `delta = 1/20` this is `(1 + a/1216)^n`. The check passes exactly when
`N * K >= 143`. So 12 tasks need `K >= 12`, 20 tasks need `K >= 8`, 50 tasks need `K >= 3`,
115 tasks need `K >= 2`, and 150 tasks or more pass with `K = 1`.

A smaller `delta` needs more pairs. The smallest pair budget that passes is 404 at 3 points,
892 at 2 points, 3,898 at 1 point and 15,663 at half a point. At these smaller margins a
larger budget does not always pass, because the stake steps down as the budget grows. For
example, at 3 points the budgets 420 to 425 fail. At the default `delta` there is no such
gap.

A rule file's `max_errored_pairs` must equal `ceil(N * K / 100)`. A rule file with any other
value is refused.

The errored-pair number is printed and does not refuse. It counts wealth only: it ignores the
ERROR check. A campaign with more than `max_errored_pairs` errored pairs ends in ERROR, so the
number that matters is the smaller of the two columns. It is small on small plans:

| Tasks, rounds | Stake | All-ties PASS round | PASS wealth survives | `max_errored_pairs` |
|---|---|---|---|---|
| 20, 8 | 30/64 | 8 | 0 | 2 |
| 50, 5 | 24/64 | 4 | 2 | 3 |
| 500, 5 | 7/64 | 2 | 87 | 25 |

On 50 tasks with five rounds, three errored pairs are within the tolerance and still rule out
a PASS when all other pairs tie. On 500 tasks with five rounds the wealth would survive 87, but
the campaign ends in ERROR at 26.

## Worked example

Take 50 tasks, five rounds and the default margins. Then `N * K = 250`,
`37 * 4096 // 250 = 606` and `isqrt(606) = 24`. The stake is 24/64 = 3/8. `tau` is `j = 4`
and `delta` is `j = 10`. `max_errored_pairs` is 3.

Cumulative counts and limits, as whole numbers `j`, with no errored pairs:

| Round | Losses | Ties | Gains | `lo` | `hi` | Verdict |
|---|---|---|---|---|---|---|
| 1 | 2 | 46 | 2 | -38 | 38 | continue |
| 2 | 3 | 93 | 4 | -23 | 20 | continue |
| 3 | 5 | 139 | 6 | -17 | 15 | continue |
| 4 | 7 | 186 | 7 | -13 | 13 | continue |
| 5 | 8 | 233 | 9 | -12 | 10 | PASS |

At round 5, on the PASS side at `j = 10`, `s = 64 * 190 = 12160`. The numerators are 7600,
12400 and 17200, so the factors are 5/8, 155/152 and 215/152. The wealth is
`(5/8)^8 * (155/152)^233 * (215/152)^9`, about 50.1. That is at least 40. At `j = 9` the
wealth is about 30.4. So `hi = 10`, and `hi <= delta` gives PASS.

On the BLOCK side the wealth is about 60.5 at `j = -12` and about 36.5 at `j = -11`. So
`lo = -12`, which is below `tau`. The text output reads `95% interval for the mean pass-rate
loss (old minus new): -6.0 to 5.0 points.`

Now let two of the ties be errored pairs instead, one in round 1 and one in round 3. The PASS
side counts them as losses. Its round-5 wealth at `j = 10` is
`(5/8)^10 * (155/152)^231 * (215/152)^9`, about 18.8. It is about 31.0 at `j = 11` and about
51.3 at `j = 12`. So `hi = 12`. The BLOCK side counts them as gains and gives `lo = -14`. The
interval widens to -7.0 to 6.0 points. The verdict is INCONCLUSIVE at the cap.

With all 250 pairs tied, the PASS-side wealth at `j = 10` is `(155/152)^n`. It is about 18.8
after round 3 and about 49.8 after round 4. So an all-ties campaign passes at round 4.

## Not covered

The bounds do not cover:

- runs that shift as a whole (a shared outcome within a round), which breaks A1;
- a mean loss that changes between rounds, which breaks A2;
- a `K` chosen or changed after looking, including a new campaign that reuses old runs;
- a subset of the suite, which is a different `N` and so a different stake;
- any combination with a floor, critical tasks or `cluster: round`.

The proof bounds wrong statements. It says nothing about how narrow the interval is or how
often the rule decides. That is measured, not proved, and the measurements are in "What the
evidence allows" above. A PASS makes no claim about tasks that are not registered.

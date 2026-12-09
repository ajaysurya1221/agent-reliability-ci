# Gate-0: why the interval is valid

This page proves the statement Gate-0 tests on real runs. It was written before any
registered data was replayed. It uses the arithmetic ARCI already ships; only the way
the result is read is new.

## Setting

- A suite has `n` tasks. In each round, every task is run once on the old version and
  once on the new version. Each run passes (1) or fails (0).
- For task `t` in round `r`, the pair difference is `D = new − old`, one of −1, 0, +1.
- The **loss** in round `r` is the mean over tasks of
  `P(old passes) − P(new passes)`, which is `−mean_t E[D]`. A loss of 0.05 is five points.
- A **stake** is a number `q` with `0 < q < 1`. ARCI ships `q = 1/4` and `q = 1/2`.
- For a **margin** `m` with `−1 < m < 1`, define two factors for one pair:
  - BLOCK side: `b(D, m, q) = 1 − q·(D + m)/(1 + m)`
  - PASS side: `p(D, m, q) = 1 + q·(D + m)/(1 − m)`
- The **wealth** on a side, at margin `m`, after `r` rounds, is the mean over the stakes
  of the product of that side's factors over every pair seen so far. It starts at 1.
- The **bar** is 40. A side **crosses** at margin `m` in round `r` when its wealth after
  round `r` is at least 40. Wealth is read only at the end of a round.

With `m = 1/10` these are exactly the main PASS and BLOCK tests of `arci check-change`
and `arci verdict`.

## Assumptions

- **A1. Independent tasks.** Within a round, and given everything seen in earlier rounds,
  the `n` pair differences are jointly independent.
- **A2. Steady loss.** The loss is the same number `L` in every round, whatever happened
  in earlier rounds. Tasks may differ from each other, and a task's pass rates may drift,
  as long as the mean over tasks stays `L`.
- **A3. Whole rounds, fixed in advance.** Every round holds one pair for every task. The
  pairing, the order of rounds, the stakes and the bar are fixed before any outcome is seen.

A1 is the assumption most at risk on real runs: a provider incident, a cache or a
harness fault can move many tasks of one run together. Gate-0's registered test exists
to find out whether that matters in practice.

## Lemma 1: each factor is positive

For `−1 < m < 1`, `0 < q < 1` and `D` in {−1, 0, +1}:

| D | BLOCK side `b` | PASS side `p` |
|---|---|---|
| −1 | `1 + q(1 − m)/(1 + m)` | `1 − q` |
| 0 | `1 − q·m/(1 + m)` | `1 + q·m/(1 − m)` |
| +1 | `1 − q` | `1 + q(1 + m)/(1 − m)` |

Each entry is above 0:

- `1 − q > 0` because `q < 1`.
- The entries with `(1 ∓ m)/(1 ± m)` add a positive number to 1.
- `1 − q·m/(1 + m) = (1 + m − q·m)/(1 + m)`, and `1 + m − q·m = 1 + m(1 − q) > 1 − (1 − q) = q > 0`.
- `1 + q·m/(1 − m) = (1 − m + q·m)/(1 − m)`, and `1 − m(1 − q) > 1 − (1 − q) = q > 0`.

## Lemma 2: under its null, each side's wealth is a supermartingale

**BLOCK side, null "L ≤ m".** Fix a stake `q` and a round `r`. Let `μ_t = E[D_t | past]`
for task `t`, so the loss is `L = −mean_t μ_t`.

- The factor is linear in `D`, so `E[b(D_t) | past] = 1 − q(μ_t + m)/(1 + m)`. Call this `a_t`.
  By Lemma 1, `a_t ≥ 0`.
- By A1, the expected product over tasks is the product of the `a_t`.
- By the inequality of arithmetic and geometric means, that product is at most
  `(mean_t a_t)^n = (1 − q(m − L)/(1 + m))^n`.
- Under the null, `m − L ≥ 0`, so this is at most 1.

So one round multiplies the stake's product by a non-negative number with conditional
expectation at most 1. The wealth is a mean of such products, so it is a non-negative
supermartingale that starts at 1.

**PASS side, null "L ≥ m".** The same steps give
`E[product | past] ≤ (1 + q(m − L)/(1 − m))^n ≤ 1`, because now `m − L ≤ 0`.

**Ville's inequality.** A non-negative supermartingale that starts at 1 reaches 40 at
some round, ever, with probability at most 1/40. So:

- if `L ≤ m`, the BLOCK side crosses at margin `m` with probability at most 2.5%;
- if `L ≥ m`, the PASS side crosses at margin `m` with probability at most 2.5%.

This holds for any number of rounds and any rule for when to stop looking.

## Lemma 3: wealth moves one way as the margin moves

Fix the outcomes. For every `D` and `q`:

- `∂b/∂m = −q(1 − D)/(1 + m)² ≤ 0`
- `∂p/∂m = +q(1 + D)/(1 − m)² ≥ 0`

Every factor is positive (Lemma 1), so a product of factors moves the same way, and so
does a mean of products. Therefore, at every round:

- BLOCK-side wealth never rises as `m` rises;
- PASS-side wealth never falls as `m` rises.

So if the BLOCK side crosses at margin `m`, it crosses at every smaller margin. If the
PASS side crosses at `m`, it crosses at every larger margin.

## Theorem: the interval

Fix a finite grid of margins. Gate-0 uses `j/200` for `j = −199 … 199`, half a point apart.
After each round define

- `lo` = the largest grid margin at which the BLOCK side has crossed in this or an earlier
  round. If it has crossed at none, there is no lower claim, written `lo = −1`.
- `hi` = the smallest grid margin at which the PASS side has crossed in this or an earlier
  round. If it has crossed at none, there is no upper claim, written `hi = +1`.

The interval statement after any round is: **"the loss is above `lo` and below `hi`"**.

**Claim.** Under A1–A3, for any true loss `L` with `−1 < L < 1`, the probability that this
statement is ever false, at any round, is at most 5%: at most 2.5% that `lo ≥ L` ever
happens, and at most 2.5% that `hi ≤ L` ever happens. (A loss of exactly −1 or +1 means one
version never passes and the other never fails; the margins do not reach those two points.)

**Proof.** Suppose `lo ≥ L` at some round. Since `L > −1`, a claim was made: the BLOCK side
crossed at a grid margin `m ≥ L` in some round. By Lemma 3 its wealth at margin `L` in that round was at least as
large, so the BLOCK side also crossed at margin `L`. The null "L ≤ L" is true, so by
Lemma 2 this has probability at most 2.5%. The same argument with the PASS side covers
`hi ≤ L`. Add the two.

The proof never sums over grid points, so a finer grid costs nothing.

## Corollary: verdicts are readings of the interval

Pick a tolerance `τ` and a margin `δ` on the grid with `τ ≤ δ`.

- **BLOCK** when `lo ≥ τ`: the loss is shown to be above the tolerance.
- **PASS** when `hi ≤ δ`: the loss is shown to be below the margin.
- **INCONCLUSIVE** otherwise, with the interval attached.

A BLOCK is wrong only when `L ≤ τ`. A PASS is wrong only when `L ≥ δ`. For any true loss:

- if `L ≤ τ`, a wrong BLOCK has probability at most 2.5%, and a PASS is not wrong when `τ < δ`;
- if `L ≥ δ`, a wrong PASS has probability at most 2.5%, and a BLOCK is not wrong when `τ < δ`;
- if `τ < L < δ`, neither verdict is wrong.

So with `τ < δ` the chance of a wrong verdict is at most 2.5% whatever the truth is, at
any number of looks. With `τ = δ = 1/10` this is the shipped rule. There the two cases meet:
at a true loss of exactly `δ` both a BLOCK and a PASS are wrong, so the bound at that one
point is 5%, and 2.5% everywhere else.

## What this proof does not cover

- **Dependent tasks within a round.** If A1 fails, the product step in Lemma 2 fails.
  `docs/STATISTICS_SUITE.md` already records how far the bound can move in the worst case.
  ARCI's `cluster: round` option avoids A1 by treating a round's mean as one observation.
- **A loss that changes between rounds.** If the loss is at most `m` in every round, the
  BLOCK-side bound at `m` still holds, and likewise for the PASS side. The two-sided
  interval needs one fixed `L`.
- **Errored pairs.** Gate-0 counts every task that is not resolved as a fail, whatever the
  report file calls it. So it has no errored pairs by construction, and it says nothing about
  how ARCI treats them.
- **Usefulness.** The proof bounds wrong statements. It says nothing about how narrow
  the interval is. Narrowness is measured, not proved.

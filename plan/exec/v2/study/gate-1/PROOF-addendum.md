# Gate-1: the interval theorem with stakes set from suite size

This page extends [the Gate-0 proof](../gate-0/PROOF.md). It uses the same notation: pair
difference `D`, loss `L`, margin `m`, stake `q`, factors `b` and `p`, wealth, bar 40,
assumptions A1–A3. It was written before any real data was replayed for Gate-1.

## Statement

Let `n` be the number of tasks and `K` a planned number of rounds. Both are fixed before any
outcome is seen. Let `S(n, K)` be a finite, non-empty set of stakes `q = a/64` with `a` a whole
number from 1 to 32, so `0 < q ≤ 1/2`. `S` is a fixed function: the same `(n, K)` always gives
the same set. The wealth on each side is the mean, with equal weights, over the stakes in
`S(n, K)` of the product of that side's factors.

The rule in [core.py](core.py) takes the largest `a` from 1 to 32 with
`(a/64)² · n · K · c ≤ 37` for a fixed multiple `c`. When `n · K` is so large that no such `a`
exists, the stake is `1/64`. That is still a fixed stake, so it is covered.

**Claim.** Under A1–A3, the Gate-0 interval theorem and its corollary hold with this stake set,
with the same proofs. Only two Gate-0 sentences do not carry over. They say that the rule is
the shipped ARCI test, which has stakes 1/4 and 1/2. So for any true loss `L` with
`−1 < L < 1`, `lo ≥ L` ever happens with probability at most 2.5%, and `hi ≤ L` ever happens
with probability at most 2.5%, at any number of looks.

## Proof

**1. Where the original proof used 1/4 and 1/2.** Nowhere in an argument. The two values are
written once, in the Setting line "ARCI ships `q = 1/4` and `q = 1/2`". Two more sentences
depend on them without naming them. The Setting says that with `m = 1/10` the tests "are
exactly the main PASS and BLOCK tests" of ARCI. The corollary says "With `τ = δ = 1/10` this
is the shipped rule". These are the two sentences that do not carry over: with other stakes
the rule is not the shipped one. No step of a proof uses them.

The Setting defines a stake as any `q` with `0 < q < 1` and the wealth as "the mean over the
stakes". Lemmas 1 and 3 are stated for every `0 < q < 1`. Lemma 2 fixes one stake `q` and
uses Lemma 1 and A1–A3 for that stake: A1 for the product over tasks, A2 for the steady loss,
and the whole rounds of A3 so that the mean over tasks is the loss. It then takes a mean of
the products. A mean with fixed weights of non-negative supermartingales that start at 1 is
again one, for any finite number of stakes. The theorem and the corollary use only Lemmas 2
and 3. Since `0 < a/64 ≤ 1/2 < 1`, every step applies.

**Positivity, checked at the extremes.** Lemma 1 needs every factor above 0. On the grid
`m = j/200`, `|j| ≤ 199`, the denominators `1 + m` and `1 − m` are at least `1/200`. For
`0 < q ≤ 1/2`:

| D | BLOCK side `b` | smallest value on the grid | reached at |
|---|---|---|---|
| −1 | `1 + q(1 − m)/(1 + m)` | `25537/25536` | `q = 1/64`, `m = 199/200` |
| 0 | `1 − q·m/(1 + m)` | `599/798` (above 3/4) | `q = 1/2`, `m = 199/200` |
| +1 | `1 − q` | `1/2` | `q = 1/2`, any `m` |

- `D = −1`: a positive number is added to 1, so the factor is above 1 everywhere.
- `D = 0`: for `m ≤ 0` the factor is at least 1. For `m > 0`, `m/(1 + m) < 1/2`, so the factor
  is above `1 − q/2 ≥ 3/4`.
- `D = +1`: `1 − q ≥ 1/2`.

The PASS side is the mirror image: `p(D, m, q) = b(−D, −m, q)`. So its smallest values are the
same three numbers, reached at `m = −199/200`, with `D = +1`, `0`, `−1` in that order.

**Numerical check.** The test `test_every_factor_is_positive_on_the_whole_grid` in
[tests/test_core.py](tests/test_core.py) goes over every `a` from 1 to 32, every `j` from −199
to 199 and both sides. It computes the whole-number numerators `lose`, `same`, `win` and the
common denominator `scale` as `crossed` in [core.py](core.py) does. It checks that all 76,608
numerators and every `scale` are above 0, and that the smallest factors are the six values
above. Because `scale > 0`, the whole-number comparison in `crossed` is the same statement as
"wealth ≥ 40". Outside the grid `crossed` raises an error.

**2. `K` is only an input to the stakes.** `K` enters the proof in one place: it picks the set
`S(n, K)`. Once the set is fixed, Lemma 2 gives a non-negative supermartingale that starts at 1,
and Ville's inequality bounds the chance that it ever reaches 40, over all rounds. So the claim
covers stopping before round `K`, at round `K`, or carrying on past it, and any rule for when to
stop looking. A badly guessed `K` can cost decisions. It cannot cost validity.

**3. No assumption changes.** A3 already requires that the stakes are fixed before any outcome
is seen. `n` is the size of the suite and `K` is a plan; both are known before the first round,
and `S` is a fixed function of them. So the stakes are fixed in the sense of A3. A1 and A2 do
not mention stakes. Two stakes that round to the same `a` are kept once; that is part of the
fixed function and changes nothing. ∎

## What this addendum does not cover

- **Stakes chosen after seeing outcomes.** If any outcome of the comparison influences the
  stake set, A3 fails and nothing here applies.
- **Per-task stakes.** Lemma 2 takes the mean over tasks of `E[b(D_t)]` with one `q` for all
  tasks. With a different stake per task, that mean no longer reduces to the loss `L`.
- **A suite whose size changes between rounds.** A3 asks for one pair for every task in every
  round, and the stakes are set from that one `n`.
- **Choosing `K` after looking.** `K` must be written down before the first outcome. Changing
  `K`, and so the stakes, in the light of early rounds is a stake chosen after seeing outcomes.
- **Picking the best of several stake sets afterwards.** Running several sets on the same data
  and reporting the one that decided can raise the chance of a wrong statement to as much as
  the sum of the separate bounds. The three
  candidate rules in [SELECTION.md](SELECTION.md) are compared by simulation on hand-made pass
  rates, before any real data is read, and exactly one is fixed in the registration.
- Everything listed under "What this proof does not cover" in the Gate-0 proof still stands.

## Remark (not part of the proof): why smaller stakes should help on large suites

This is a rough calculation to explain the design. Nothing above depends on it.

Take a loss a small distance `d` from the margin, and let `v` be the share of pairs that
differ. Over `N = n·K` pairs, the log of one stake's product is about `q·d·N − q²·v·N/2`. A
loss that the data can just tell apart from the margin has `d·N` of the order of `sqrt(v·N)`,
and the stake that then gives the most growth is about `sqrt(2·ln 40 / (v·N))`. So the best
stake near the boundary scales like `1/sqrt(n·K)`. With 500 tasks and five rounds that is far
below `1/4`: the shipped stakes bet too much per pair, and the squared term eats the gain.
`HORIZON = 37` in `core.py` is `2·ln 40 / v` with a guessed `v = 1/5`.

How much of the 2.5% is used depends on `q² · v · n · K`, not on `q` alone. With the stake
rule here, the wrong-statement share stays near 1% per side in simulation when the flip share
is near the guess of 1/5. It moves toward 2.5% when pairs disagree more often than guessed.
Under the assumptions it never exceeds 2.5%.

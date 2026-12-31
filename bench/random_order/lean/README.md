# The error limit of Random Launch Order, checked by a computer

`arci check-change --rule random-order` promises that a wrong PASS comes in at most 2.5% of the
campaigns, and a wrong BLOCK too, as long as some conditions hold.
[The contract](../../../docs/STATISTICS_RANDOM_ORDER.md) explains the rule, the conditions and the reason
for the limit. This folder has a proof of the limit in Lean 4, a language in which a computer checks
every step.

Lean checks the proofs, so you do not have to. What you may want to read are the statements of the
theorems, and the definitions that they use: [the rule](Arci/Rule.lean), [the bets](Arci/Bets.lean),
[chances](Arci/Law.lean) and [the conditions](Arci/Model.lean). [STATEMENTS.md](STATEMENTS.md) says for
each formula of the contract where it is.

## What is proved

**The limit.** [`random_order`](Arci/RandomOrder.lean) is about any number of cases, 6 to 40 rounds and
any fraction between 0 and 1 as the margin. The bets may be chosen in any way from what the rule has
seen. The conditions are those of the contract, for each round and given all that was known before it:

- The order of the two launches is a fair coin.
- Once the order is known, the pairs of all cases are independent, all together. The old and the new
  result of one case may depend on each other.
- The mean loss is on the wrong side: at least the margin for a wrong PASS, at most the margin for a
  wrong BLOCK. The mean counts both orders alike.

Then the wrong verdict has a chance of at most 1/40. At a loss of exactly the margin both verdicts are
wrong, and the chance of either one is at most 1/20 (`at_margin`).

The theorem is about the rule as the contract defines it: every kind of bet, every check of a bet and
every rounding. It covers lost pairs, too many lost pairs and the order of the verdicts. The results may
decide which pairs get lost. There is no condition on the bets. If one breaks a rule of the contract, the
verdict is ERROR.

**What was known before a round** may be more than the rule has seen, for example the hidden state of a
service. In Lean, there can be only finitely many different states and campaigns, with any chances.

**After a verdict nothing is needed.** `random_order_while_open` asks for the conditions only as long as
there is no verdict.

**No verdict before round 6.** `not_before_round_six` is about every possible list of results, without any
condition.

**The conditions can be met.** [`not_empty`](Arci/Example.lean) is an example with one case, 6 rounds and
a loss of exactly the margin. There a wrong BLOCK has a chance of exactly 1/64. So the theorem is not about
nothing.

**Both sides can cross in the same round.** [`simultaneous`](Arci/Double.lean) is an example in which this
has a chance of exactly 1/64. Then the verdict is BLOCK.

## What is not proved

- **The Python program.** The proof is about the rule written in Lean. [`compare.py`](compare.py) plays
  both, and they never differed: 36,001 made-up bets with 1 to 30 cases, allowed and forbidden ones, and
  1,200 whole campaigns in which ARCI chose the bets. After each round, both balances, the lost pairs and
  the verdict were equal. That is a test and no proof. [COMPARISON.md](COMPARISON.md) has the details.
- **Every sentence of the contract.** The proof in Lean takes another way in some places. It checks the
  formulas and the result, not each reason that the page gives.
- **The random draw.** ARCI draws the orders from a seed. The theorem is about a fair coin.
- **All that is around the rule:** the command line, how ARCI starts the launches and reads the results,
  and the records.
- **Your launches.** No proof can tell whether they meet the conditions. [What is not
  covered](../../../docs/STATISTICS_RANDOM_ORDER.md#what-is-not-covered) says when they do not.
- **How often the right verdict comes.** The theorems only limit the wrong ones.

There is one small difference. If a choice names a second bet but puts nothing on it, Lean checks this
second bet too, as the contract says. The program skips it. ARCI never makes such a choice.

## How the proof goes

1. A campaign comes from any finite set of possible campaigns, with any chances.
2. Before each round, the bets are fixed by what the rule has seen.
3. For each kind of bet there is a proof that its payment is at most two stakes, and that its mean is at
   most one stake if the claim of the side is wrong. The mean is taken over the coin and the results.
   Here the coin does the work: one order may be bad for a version if the other one is good for it.
4. A lost pair counts as the worst pair for the claim. So the payment is at most the one for the true
   result, no matter why the pair got lost.
5. Every rounding goes down, which can only make a balance smaller.
6. So the expected balance of a side does not grow from round to round. It starts at 1, and the chance
   that it ever reaches 40 is at most 1/40.
7. The balance can at most double in a round. So it needs 6 rounds to reach 40.

Most of the files in [Arci](Arci) are for step 3.

## How to run it

```bash
./check.sh
```

It needs Linux on x86-64, Python 3.11 or newer, git, curl and zstd. 15 GB of memory is enough, and
it takes about 3 GB of disk. The first run builds the packages from source. That took about 15 minutes
with 4 cores. Only ProofWidgets comes ready-built, with a fixed SHA-256. The script

1. downloads Lean and the packages in fixed versions,
2. builds all proofs, and stops at any warning,
3. gives every declaration of this proof to the kernel of Lean once more, because a file can switch that
   check off. The packages are trusted. Only the three usual axioms of Lean are allowed: `propext`,
   `Classical.choice` and `Quot.sound`. An unfinished proof would show up here,
4. lists the axioms behind each main theorem, and stops at a file that is not part of the proof,
5. checks many small cases with exact fractions,
6. compares the rule in Lean with the rule of this checkout.

Later runs take a few minutes, because the packages are already built.

**Versions:** [Lean 4.19.0](lean-toolchain) and
[mathlib](https://github.com/leanprover-community/mathlib4) at commit
`c44e0c8ee63ca166450922a373c7409c5d26b00b`. The commits of all packages are in
[`lake-manifest.json`](lake-manifest.json). These are the same versions as for [the proof of the rule with
case history](../../case_history/lean/README.md).

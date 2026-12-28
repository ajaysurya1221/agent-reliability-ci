# The error limit, checked by a computer

`arci check-change --rule case-history` promises that a wrong PASS comes in at most 2.5% of the
campaigns, and a wrong BLOCK too, as long as some conditions hold.
[The contract](../../../docs/STATISTICS_CASE_HISTORY.md) explains the rule, the conditions and the reason
for the limit. This folder has the proof in Lean 4, a language in which a computer checks every step.

Lean checks the proofs, so you do not have to. What you may want to read are the statements of the
theorems, and the definitions that they use: [the rule](Arci/Rule.lean), [the
verdicts](Arci/Campaign.lean), [chances](Arci/Law.lean), [the mean loss](Arci/Round.lean) and [the
conditions for each round](Arci/Sequential.lean).

## What is proved

**The limit.** [`case_history`](Arci.lean) is about any number of cases, 6 to 40 rounds and any fraction
between 0 and 1 as the margin. It has two conditions, for each round and given all earlier rounds, with
the true results of lost pairs:

- The pairs of all cases are independent, all together. The old and the new result of one case may
  depend on each other.
- The mean loss is on the wrong side: at least the margin for a wrong PASS, at most the margin for a
  wrong BLOCK.

Then the wrong verdict has a chance of at most 1/40. At a loss of exactly the margin both verdicts are
wrong, and the chance of either one is at most 1/20 (`at_margin`).

The theorem is about the rule as the contract defines it, with every rounding. It covers lost pairs,
waiting, too many errors and the order of the verdicts. The results may decide which pairs get lost.
Rounds may depend on each other, and each case may have its own chances.
[`contract_verdict`](Arci/Earliest.lean) says once more, in another way, when each verdict comes, and
proves that both ways agree.

**Choose what is known.** [`known_while_open`](Arci/Known.lean) needs the conditions only as long as
there is no verdict. And there you can choose what counts as known. It must be at least all that the rule
has seen, as in the contract. You may add more, also a hidden state of a service in the round itself. In
Lean, what you add can have only finitely many values. So a good or bad moment is no problem if it covers
both versions of a round, and if both conditions hold in each such moment.

**One coin for each case.** [`coin_for_each_case`](Arci/Coins.lean) is about a round with two halves.
A fair, independent coin for each case decides which version runs in the first half. Given these coins
and all that is known, the pairs of the cases must still be independent, and a half may act on a case only
through the coin of that case. Then the limit holds even if one half is much worse than the other. The
mean loss counts both halves alike.

**One coin for a whole round is not enough.** [`one_coin_for_all_cases`](Arci/OneCoin.lean) is an example
with 40 cases and 6 rounds. The coin of each round is fair and the mean loss is exactly the margin, but
PASS and BLOCK each have a chance of exactly 1/32, about 3.1%. In a bad half many cases fail together,
so the pairs are not independent.

## What is not proved

- **The Python program.** The proof is about the rule written in Lean. [`compare.py`](compare.py) plays
  12,000 made-up campaigns through both, with 1 to 200 cases and 6 to 40 rounds, and 4 more that hit a
  limit of the waiting rule exactly. It plays all rounds, also those after a verdict. After each round,
  all balances, bets, waits, error counts and verdicts were equal. That is a test and no proof. None of
  these campaigns ends a round with a wealth of exactly 40. A [unit
  test](../../../tests/unit/change/test_case_history_rule.py) looks at that in Python.
- **All that is around the rule:** the command line, how ARCI starts the launches and reads the results,
  and the records.
- **Your launches.** No proof can tell whether they meet the conditions. If they do not, wrong verdicts
  can be [much more frequent](../../../docs/STATISTICS_CASE_HISTORY.md#what-is-not-covered).
- **How often the right verdict comes.** The theorems only limit the wrong ones.

ARCI today uses one order for a whole round: all cases with one version, then all cases with the other
one. So the theorem about a coin for each case describes a design that ARCI does not offer. The example
with one coin is closer to what ARCI does. A design that runs both versions in the same moments is
covered by [`Arci/Known.lean`](Arci/Known.lean), under the conditions above.

## How the proof goes

1. A campaign comes from any finite set of possible campaigns, with any chances.
2. Before each round, the bets and the centres of the cases are fixed by what the rule has seen.
3. All cases have the same bet and the centres add up to 0. So if the claim of a side is wrong, the
   expected factors of the round are at most 1 on average.
4. The pairs are independent, so the expected product of the factors is the product of the expected
   factors. The geometric mean is at most the arithmetic mean, so this product is at most 1.
5. No bet is so high that a factor could fall below 0.
6. A lost pair counts as the worst pair for the claim. So its factor is at most the one of the lost
   result, no matter why it got lost.
7. Each balance is rounded down, which can only make it smaller.
8. So the expected wealth of a side does not grow from round to round. It starts at 1, and the chance
   that it ever reaches 40 is at most 1/40.
9. A side gets its verdict only if its own wealth has reached 40. Waiting cannot change that.
10. After a verdict nothing counts any more, so the conditions are needed only up to it.

The example with one coin is computed: Lean plays all 32 different campaigns inside the proof.

## How to run it

```bash
./check.sh
```

It needs Linux on x86-64, Python 3.11 or newer, git, curl and zstd. 15 GB of memory is enough. The first
run builds the packages from source. That took 12 minutes on GitHub and half an hour on a slower
computer, both with 4 cores. Only ProofWidgets comes ready-built, with a fixed SHA-256. The script

1. downloads Lean and the packages in fixed versions,
2. builds all proofs, and stops at any warning,
3. gives every declaration of this proof to the kernel of Lean once more, because a file can switch that
   check off. The packages are trusted. Only the three usual axioms of Lean are allowed: `propext`,
   `Classical.choice` and `Quot.sound`. An unfinished proof would show up here,
4. lists the axioms behind each main theorem, and stops at a file that is not part of the proof,
5. compares the rule in Lean with the rule of this checkout.

Later runs take a few minutes, because the packages are already built. While you change a proof, this shows
its errors. It does not replace the script:

```bash
export PATH="$PWD/.tools/bin:$PATH"
lake build Arci arci_rule
```

**Versions:** [Lean 4.19.0](lean-toolchain) and
[mathlib](https://github.com/leanprover-community/mathlib4) at commit
`c44e0c8ee63ca166450922a373c7409c5d26b00b`. The commits of all packages are in
[`lake-manifest.json`](lake-manifest.json).

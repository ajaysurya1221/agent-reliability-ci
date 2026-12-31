# The error limit of Random Case Draw, checked by a computer

`arci check-change --rule random-cases` promises that a wrong PASS comes in at most 2.5% of the
campaigns, and a wrong BLOCK too, as long as some conditions hold.
[The contract](../../../docs/STATISTICS_RANDOM_CASES.md) explains the rule, the conditions and the reason
for the limit. This folder has a proof of the limit in Lean 4, a language in which a computer checks
every step.

Lean checks the proofs, so you do not have to. What you may want to read are the statements of the
theorems, and the definitions that they use: [the rule](Cases/Rule.lean), [chances](Cases/Law.lean),
[the conditions, the loss and the wrong verdicts](Cases/Model.lean), and [the
theorems](Cases/Limit.lean). [STATEMENTS.md](STATEMENTS.md) says for each formula of the contract where
it is. No outside specialist has compared these definitions with the contract yet.

## What is proved

**The limit.** [`random_cases`](Cases/Limit.lean) is about any number of cases, any number of pairs and
any fraction between 0 and 1 as the margin. Each side may have any number of accounts, and their stakes
stay the same for the whole campaign. The tickets may be chosen in any way from what the rule has seen, as
long as each case has at least one draw ticket, and at least one cash ticket for each account. So it does
not matter how ARCI chooses them. The conditions are these, for each pair and given all that was known
before its draw:

- Each case is drawn with the chance that its draw tickets give it.
- The order of the two runs is a fair coin, and it does not depend on the case.
- What was known earlier is still known, and so are the results of all earlier pairs.

Everything else may be as it likes. For each case and each order, the results of the two versions may
follow any law, and the law also says how likely the pair gets lost. These laws may change from pair to
pair. They may depend on all that happened before and on hidden things, such as the state of a service.

So each pair has a loss of its own: the mean of the old result minus the new one over all cases and both
orders, which all count alike. A lost pair counts against the verdict in question. A PASS is wrong if the
mean of these losses, over all pairs up to the verdict, is the margin or more. A BLOCK is wrong if it is
the margin or less. Then this is proved:

- A wrong PASS has a chance of at most 1/40.
- A wrong BLOCK has a chance of at most 1/40.
- Both together have a chance of at most 1/20.

Note what is **not** needed: that each pair has a loss on the wrong side. Only the mean counts, and it may
be different in each course of the campaign, just like the number of pairs.

The theorem is about the rule as the contract defines it: every payment with every rounding, the cap, lost
pairs, groups of pairs, and the order of the verdicts. The search for outages may be any function of what
the rule has seen. It can only take a verdict away.

**After a verdict nothing is needed.** `random_cases_while_played` asks for the conditions only for the
pairs that are played.

**Stopping early does no harm.** In `cut_off`, somebody may end the campaign after any number of pairs and
for any reason. The limits stay.

**If the conditions are steady and no pair can get lost,** the loss is one number, and the theorem is
simple. `steady` says: if this number is the margin or more, PASS has a chance of at most 1/40. If it is the
margin or less, BLOCK has a chance of at most 1/40.

If pairs can get lost, each side has its own loss, because a lost pair counts against both verdicts. Then
`every_pair` says the same for each side: if its loss is on the wrong side in every pair that is played, its
verdict has a chance of at most 1/40.

**The conditions can be met.** [`not_empty`](Cases/Example.lean) is a campaign with two cases and at most 3
pairs. Its loss is exactly the margin, and a wrong PASS has a chance of exactly 1/64. In
[`uneven`](Cases/Example.lean) the loss changes from pair to pair, and only its mean is the margin. There a
wrong PASS has a chance of exactly 3/256. So the theorems are not about an empty case.

**The stakes must stay the same.** [`balance_rises`](Cases/Changing.lean) has the numbers of the contract:
if the stake may change, the mean balance can go up to 979/900 of its start although the mean loss is the
margin. In [`wrong_for_sure`](Cases/Changing.lean), a wrong PASS even comes for sure
within 12 pairs.

## What is not proved

- **The Python program.** The proof is about the rule written in Lean. [`compare.py`](compare.py) plays
  both with made-up results, and they never differed. In 1,600 whole campaigns, ARCI chose the stakes, the
  tickets and the draws itself. In the others, the stakes and tickets were made up too. In all, these were
  15,048 campaigns and 12,000 single payments, with 183,251 pairs and 936,469 bets. A bet is one account in
  one pair. After each pair of a campaign, all balances, the number of lost pairs and the verdict were
  equal. That is a test and no proof. [COMPARISON.md](COMPARISON.md) has the details.
- **The random draw.** ARCI makes its draws from a secret seed with SHA-256. The theorem is about exact
  chances and a fair coin.
- **Your runs.** No proof can tell whether they meet the conditions. Above all, a run must not behave
  differently because ARCI has drawn it. Lean cannot see that. If it happens, the theorem still holds, but
  then its loss is the loss of such runs and not the one that you want to know. [What is not
  covered](../../../docs/STATISTICS_RANDOM_CASES.md#what-is-not-covered) has more.
- **How the tickets are chosen.** They cannot break the limit. Whether they make the rule quick is another
  question, and so is whether ARCI finds an outage.
- **How often the right verdict comes,** and after how many pairs. The theorems only limit the wrong ones.
- **Endless possibilities.** In Lean, a campaign has only finitely many possible courses, with any chances.
  So a hidden state has only finitely many values.
- **Every sentence of the contract.** The proof in Lean is shorter in one place. It checks the formulas and
  the result, not each reason that the page gives.
- **All that is around the rule:** the command line, how ARCI starts the runs and reads the results, and
  the records.

## How the proof goes

Take one side and one of its accounts. Steps 1 to 3 have the same numbers as in the contract.

1. [One pair](Cases/OnePair.lean) multiplies the balance on average by at most a number `f`, which follows
   from the stake, the margin and the loss of this pair. The chances of the draw cancel the draw tickets,
   and the cash tickets drop out too. [Every rounding](Cases/Rounding.lean) and the cap can only make a
   balance smaller.
2. [Many pairs](Cases/ManyPairs.lean): divide each balance by the `f` of all pairs so far. The weighted sum
   of these numbers does not go up on average, whatever the tickets and the laws do.
3. [At a wrong verdict](Cases/WrongVerdict.lean) the mean loss is on the wrong side. Then the mean of the
   numbers `f` is at most 1, so [their product is at most 1 too](Cases/Geometric.lean). This needs a stake
   that stays the same. So the sum of step 2 is at least the wealth of the side, and that is at least 40.
4. A number that is never negative and has a mean of at most 1 is 40 or more with a chance of at most 1/40.

The contract has the limit of step 4 at the end of its step 2, from Ville's inequality. In Lean, Markov's
inequality is enough, because the campaign stops at its verdict and nothing changes after that.

## How to run it

```bash
./check.sh
```

It needs Linux on x86-64, Python 3.11 or newer, git, curl and zstd. 15 GB of memory is enough, and it takes
about 3 GB of disk. The first run builds the packages from source. That took 17 minutes with 4 cores, on a
computer that also did other work. Only ProofWidgets comes ready-built, with a fixed SHA-256. The script

1. downloads Lean and the packages in fixed versions,
2. builds all proofs, and stops at any warning,
3. gives every declaration of this proof to the kernel of Lean once more, because a file can switch that
   check off. The packages are trusted. Only the three usual axioms of Lean are allowed: `propext`,
   `Classical.choice` and `Quot.sound`. An unfinished proof would show up here,
4. lists the axioms behind each main theorem, and stops at a file that is not part of the proof,
5. searches for the largest chance of a wrong verdict in small campaigns, with exact fractions,
6. compares the rule in Lean with the rule of this checkout.

Later runs take 3 to 4 minutes, because the packages are already built.

Step 5 needs no Lean. You can run it alone from the root of the repository:

```bash
python -m bench.random_cases.lean.exact
```

It lets the conditions change in the worst way that it can find on a grid, and prints a table:

| Verdict | Tickets | Cases | Margin | Pairs | Largest chance of a wrong verdict |
| --- | --- | ---: | ---: | ---: | ---: |
| PASS | equal | 2 | 1/2 | 3 | 1/64 = 0.0156 |
| PASS | one case | 1 | 1/2 | 6 | 73/4096 = 0.0178 |
| PASS | uneven | 2 | 1/2 | 3 | 17/800 = 0.0213 |
| PASS | follow the last pair | 2 | 1/2 | 4 | 79/4608 = 0.0171 |
| PASS | the same, two pairs at once | 2 | 2/3 | 3 | 27/2048 = 0.0132 |
| BLOCK | one case | 1 | 1/20 | 6 | 5/256 = 0.0195 |
| BLOCK | uneven | 2 | 1/10 | 3 | 359/16000 = 0.0224 |
| BLOCK | follow the last pair | 2 | 1/10 | 4 | 11/768 = 0.0143 |

All are below 1/40 = 0.025. But a chance can come as near to 1/40 as you like. Take one pair, 4 cases, a
margin of 1/2 and a stake of 5,000,000. In one case only the new version passes, and in the other three only
the old one. So the loss is 1/2. For each whole number `k` from 1 on there are tickets with which a wrong
PASS has a chance of exactly `k/(40k + 3)`, and others with which a wrong BLOCK has this chance. For
`k = 1,000,000` this is 0.0249999981. So no limit below 1/40 would hold for every campaign.
[`exact.py`](exact.py) has these tickets and the reason, and it checks the powers of ten up to 10^60. This is
not a part of the proof in Lean.

**Versions:** [Lean 4.19.0](lean-toolchain) and
[mathlib](https://github.com/leanprover-community/mathlib4) at commit
`c44e0c8ee63ca166450922a373c7409c5d26b00b`. The commits of all packages are in
[`lake-manifest.json`](lake-manifest.json). These are the same versions as for [the proof of Random Launch
Order](../../random_order/lean/README.md).
